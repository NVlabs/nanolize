"""Still silver. Five seconds over the slot in the ice."""
from math import cos, sin, radians
import bpy
import base
import filmlook
import craft
from mathutils import Vector


def _camera(scene, target=(-.091,-.350,.954), az=21., pitch=22.8, span=.519,
            focal=37., dolly=.019, push=.009, bias=.008):
    """Set the working distance from the desired field across the catch."""
    cam=scene.camera
    data=cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    data.lens=focal
    data.dof.focus_object=None
    a,p=radians(az),radians(pitch)
    right=Vector((cos(a),-sin(a),0))
    front=Vector((sin(a)*cos(p),cos(a)*cos(p),-sin(p)))
    for frame,q in ((1,-.5),(120,.5)):
        ctr=Vector(target)+q*dolly*.23*right
        pos=Vector(target)-front*(focal*span/36.-q*push)+q*dolly*right
        look=(ctr-pos).normalized()
        cam.location=pos
        cam.rotation_euler=look.to_track_quat('-Z','Y').to_euler()
        data.dof.focus_distance=look.dot(Vector(base.EYE)-pos)+bias
        cam.keyframe_insert('location',frame=frame)
        cam.keyframe_insert('rotation_euler',frame=frame)
        data.dof.keyframe_insert('focus_distance',frame=frame)
    # Gentle give in the head of the tripod only. The dolly travels linearly.
    craft.sway(cam,'rotation_euler',0,.00083,46,3,frame=120)
    craft.sway(cam,'rotation_euler',2,.00070,32,31,frame=120)
    for block in (cam,data):
        for fc in block.animation_data.action.fcurves:
            for key in fc.keyframe_points:
                key.interpolation='LINEAR'
    filmlook.dof(cam,'close',fstop=11.)
    # Close-focus tabletop work. Stop down another 1 1/3 stops from the
    # filmlook preset to resolve the scales across the sloping far flank.
    data.dof.aperture_fstop=18.
    data.dof.aperture_blades=8
    scene.frame_set(scene.frame_current)


def apply():
    scene=bpy.context.scene
    # Move the optical axis 19 mm along the rim. Keep the whole near iris
    # clear of the left edge of the centre quarter of the negative.
    _camera(scene,target=(-.109,-.343,.952))
    _lighting(scene)
    _beads()
    if bpy.data.objects.get('CATCH_Upper batten') is not None:
        _stray(scene)
        _thaw()
        _gravel(scene)
        _faces()
        _runlets(scene)
    cap=scene.cycles.samples
    filmlook.quality(scene,'close')
    scene.cycles.samples=cap
    filmlook.motion_blur(scene,shutter=.4)


def _source(scene, tag, loc, target, watts, tint, size, spread=None):
    kind = 'SPOT' if isinstance(size, float) else 'AREA'
    name='S3_'+tag
    lamp=bpy.data.lights.new(name,kind)
    ob=bpy.data.objects.new(name,lamp)
    scene.collection.objects.link(ob)
    lamp.energy=watts
    lamp.color=tint
    lamp.cycles.max_bounces=1
    ob.location=loc
    ob.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    if kind=='SPOT':
        lamp.spot_blend=1.
        lamp.spot_size=radians(spread)
        lamp.shadow_soft_size=size
    else:
        lamp.shape='ELLIPSE'
        lamp.size,lamp.size_y=size
        if spread:
            lamp.spread=radians(spread)
    return ob


def _lighting(scene):
    for name, stops in [('RIG_LAMP_Bulb_00',-1.24),('LOOK_Enamel return',-1.63)]:
        ob = bpy.data.objects.get(name)
        if ob and ob.type=='LIGHT':
            ob.data.exposure+=stops

    # Keep the swinging filament in the cornea. A broader stationary
    # reflection from the left provides most of the warm light.
    for name in ('Break in cloud','Silver on the tide','Sea horizon'):
        light=bpy.data.objects.get('LOOK_'+name)
        if light:light.data.exposure-=.42
    _source(scene,'From the next shade',(-.492,-.550,1.536),
            (-.143,-.368,.999),29.,(1.,.591,.30),.048,32)
    bulb=bpy.data.objects.get('RIG_LAMP_Bulb_00')
    if bulb:
        ob=_source(scene,'Hot centre',(0,0,-.056),(-.054,-.117,-1.24),
                   13.,(1.,.632,.31),.062,22)
        ob.parent=bulb
        glint=_source(scene,'Wet glint',(-.07,-.084,-.749),(-.07,-.096,-1.255),.89,(1.,.71,.392),(.123,.042))
        glint.parent=bulb

    _source(scene,'Blue opening',(.23,.005,1.239),base.EYE,
            .21,(.32,.627,1.),(.382,.049))
    _source(scene,'Cold glass',(-.396,-.567,1.067),base.EYE,
            .124,(.49,.74,1.),(.025,.188),105)
    _source(scene,'Under the ledge',(.013,-.441,.911),(-.018,-.473,.90),
            .023,(.545,.862,1.),(.021,.012))
    _source(scene,'Off the scale',(-.37,.048,1.106),base.EYE,
            .082,(.61,.92,.905),(.217,.026),92)
    scene.view_settings.exposure-=.15


def _beads():
    # The little drops retain the duration and the pinch-off of their native keys.
    for name, size in [('Drop',(1.41,1.41,1.52)),('Cheek brine',(1.32,1.24,1.32)),
                       ('Gill pendant',(1.26,1.26,1.22)),('Crown of water',(1.25,1.25,1.42)),
                       ('Crown splash',(1.45,1.36,1.32)),('Rebound',(1.35,1.35,1.48))]:
        ob=bpy.data.objects.get('CATCH_'+name)
        if ob and ob.animation_data and ob.type=='MESH':
            ob.delta_scale=size


def _stray(scene):
    """A little brown shrimp in the notch where the wet paper folds over.
    The fan is trapped in the slush. Two loose feelers move in the wind.
    Build the overlapping plates and paired appendages in millimetres.
    """
    from math import pi, tau, exp
    from random import Random

    rnd=Random(731)
    origin=Vector((-.136,-.4743,.9113))
    x,y,z=Vector((1.,0.,0.)),Vector((0.,1.,0.)),Vector((0.,0.,1.))
    vs,faces,ids,weights=[],[],[],[]
    mats=[]
    def material(label, rgb, rough=.24, trans=.13, pattern=False):
        mat=bpy.data.materials.new('S3_'+label)
        p=craft.principled(mat)
        p.inputs['Base Color'].default_value=(*rgb,1.)
        p.inputs['Coat Weight'].default_value=.63
        p.inputs['Coat Roughness'].default_value=.096
        p.inputs['Roughness'].default_value=rough
        p.inputs['Transmission Weight'].default_value=trans
        p.inputs['IOR'].default_value=1.42
        if pattern:
            nt=mat.node_tree
            var=craft._noise(nt,416,3).outputs['Fac']
            sc=craft._noise(nt,2480,2).outputs['Fac']
            ramp=nt.nodes.new('ShaderNodeValToRGB')
            r=ramp.color_ramp
            r.elements[0].position=.29
            r.elements[0].color=(.074,.023,.014,1.)
            r.elements[1].position=.722
            r.elements[1].color=(.86,.735,.537,1.)
            r.elements.new(.44).color=(*rgb,1)
            r.elements.new(.56).color=(.46,.181,.09,1)
            nt.links.new(var,ramp.inputs[0])
            small=craft._math(nt,'GREATER_THAN',sc,.673)
            nt.links.new(craft._mix_color(nt,small,ramp.outputs[0],(.045,.014,.012)),
                         p.inputs['Base Color'])
            b=nt.nodes.new('ShaderNodeBump')
            b.inputs['Distance'].default_value=.000095
            b.inputs['Strength'].default_value=.48
            nt.links.new(sc,b.inputs['Height'])
            nt.links.new(b.outputs[0],p.inputs['Normal'])
            craft.vary(mat,.015,.44,.16,745,4)
        mats.append(mat)
        return len(mats)-1

    shell=material('Mottled shrimp shell',(.231,.179,.128),.20,.283,True)
    lip=material('Pale plate edges',(.67,.432,.216),.22,.35)
    ginger=material('Coral rostrum',(.405,.086,.028),.24,.19)
    joint=material('Oxblood joints',(.234,.095,.044),.31,.24)
    pupil=material('Jet eye',(.005,.004,.002),.082,.0)
    water=material('Sea spray',(.8,.93,.989),.069,.994)

    def sweep(path, radii, mat, steps=10, sway=0, plate=0):
        # The second radius, if present, is the height of a plate in profile.
        idx=len(vs)
        axis=y
        for k,c in enumerate(path):
            w=path[min(k+1,len(path)-1)]-path[max(0,k-1)]
            w.normalize()
            if abs(w.dot(axis))>.996:
                axis=x if abs(w.x)<.95 else z
            up=w.cross(axis).normalized()
            axis=up.cross(w)
            r=radii[k]
            a,b=r if isinstance(r,tuple) else (r,r)
            for j in range(steps):
                t=j*tau/steps
                p=c+axis*(cos(t)*a)+up*(sin(t)*b)
                if plate:
                    # Thin posterior rim laps farther along the flanks than at the spine.
                    flank=cos(t)**2
                    p+=w*(plate*(flank*.73-.52*sin(t)+.05*cos(5*t))*(k/(len(path)-1)))
                    p.z-=plate*.46*flank*(.5-.5*sin(t))
                vs.append(origin+p*.001)
                weights.append(sway*(k/(len(path)-1))**1.85)
            if k:
                first=idx+(k-1)*steps
                m=mat[k-1] if isinstance(mat,list) else mat
                for j in range(steps):
                    v=first+j
                    u=first+(j+1)%steps
                    faces.append((v,u,u+steps,v+steps))
                    ids.append(m)
        for k in [0,len(path)-1]:
            ring=tuple(range(idx+k*steps,idx+(k+1)*steps))
            faces.append(ring if k else ring[::-1])
            ids.append((mat[-1 if k else 0]) if isinstance(mat,list) else mat)

    def pearl(pt,r,m):
        angles=[pi*(.001+.998*j/10) for j in range(11)]
        sweep([pt-x*(r*cos(a)) for a in angles],[r*sin(a) for a in angles],m,16)

    # Cephalothorax. Amber serrations along the thin translucent rostrum.
    prof=[(-6.8,1.4,.08,.11),(-3.9,1.9,.4,.54),(.1,2.1,.76,.85),
          (2,.29,2.35,3.42),(4.1,.08,3.22,4.29),(7.8,.31,3.88,4.88),
          (11.2,.84,4.11,4.97),(15.4,1.42,3.76,4.62),
          (16.1,1.54,3.64,4.51),(16.38,1.6,3.38,4.3),(16.85,1.59,2.29,3.07)]
    sweep([Vector((u,0,h)) for u,h,a,b in prof],[(a,b) for u,h,a,b in prof],
          [ginger,lip,ginger,shell,shell,shell,shell,lip,joint,joint],32,plate=1.44)
    for j in range(7):
        p=Vector((-4.8+1.09*j,0,2.1+.158*j))
        sweep([p,p+z*.55-x*.32,p+z*(.84+.13*sin(j))-x*.72],[.19,.129,.018],ginger,6)
    for s in (-1,1):
        v=y*s
        eye=v*2.82+z*1.11+x*.43
        sweep([x*3,eye+x,eye],[.94,.74,.65],joint)
        pearl(eye,1.32,pupil)
        for j in range(5):
            # Walking legs and the short pincer, caught against the batten.
            p=x*(3.2+j*2.19)+v*1.6-z*2.4
            bend=x*((j-2)*.8+rnd.uniform(-.95,.92))+v*rnd.uniform(1.4,3.1)-z*rnd.uniform(.04,2.1)
            k=p+bend
            foot=k+v*rnd.uniform(.1,2.7)-x*rnd.uniform(-1.4,4.6)-z*rnd.uniform(1.41,3.76)
            end=foot-x*(4.-.82*j)+v*rnd.uniform(-.64,.81)-z*rnd.uniform(-.54,3.1)
            sweep([p,k,k.lerp(foot,.19),foot,foot.lerp(end,.21),end],
                  [.5,.39,.33,.305,.252,.057],[ginger,joint,lip,ginger,lip],8)
            if j<2:
                sweep([foot,foot-x*1.9,foot-x*3+z*.63],[.31,.25,.03],ginger,7)
        # Paired scales under the eyestalks and short, forked antennules.
        for j in range(3):
            p=x*3-z*(1.65+j*.31)+v*(1.59+.45*j)
            q=p-x*(6.4-j*.7)+v*1.84+z*(j*.78-.36)
            sweep([p,p.lerp(q,.64),q],[.71,(.58,.71),.117],lip if j==1 else ginger)
            sweep([q,q-x*3+v*1.47,q-x*8+v*3.49+z*(j-1.71)],[.18,.12,.023],ginger,6)
        # A pair of long ringed antennae. The wind lifts the ends only.
        a=[]
        for i in range(71):
            t=i/70
            a.append(Vector((1-t*(56+7*s),s*2.1-t*11+1.05*s*sin(6*t),
                             -1.25+(5.7-8.3*s)*sin(t*pi*.84)-(15+6*s)*t*t)))
        sweep(a,[.21-.157*(k/70) for k in range(71)],
              [lip if k%6==2 else ginger for k in range(70)],7,s)
        seam=[Vector((u,s*a*.967,h-.13*b)) for u,h,a,b in prof[3:9]]
        sweep(seam,[.035,.124,.156,.12,.075,.049],lip,6)

    # Six lapping tergites and swimmerets. Curve the last plates back into the ice.
    path=[(14,0,1.58),(18.7,.1,2.35),(23.5,-.19,3.31),(28.5,.18,3.26),
          (32.9,1.06,1.59),(36.12,2.1,-.68),(38.41,3.57,-3.32)]
    for j in range(6):
        a,b=Vector(path[j]),Vector(path[j+1])
        r=(4.06,4.22,4.11,3.56,2.83,2.16)[j]
        samples=[-.24,.022,.71,.92,.97,1.05,1.21]
        sweep([a.lerp(b,t) for t in samples],
              [(r*q*.802,r*q) for q in (.88,1.,1.074,1.043,1.031,.987,.81)],
              [shell,shell,shell,lip,ginger,joint],24,plate=1.35-.081*j)
        for s in (-1,1):
            foot=a-z*(r*.71)+y*(s*r*.34)
            sweep([foot,foot+x*1.54-z*2.52,foot+x*rnd.uniform(3.41,5.76)-z*rnd.uniform(2.6,4.02)],
                  [.53,(.39,.89),.044],[ginger,lip],8)

    p=Vector(path[-1])
    for j in range(-2,3):
        d=Vector((5.8-abs(j)*.73,3.5+j*2.24,1.43+1.28*j))
        sweep([p+d*t for t in (0,.37,.74,.954,1.)],
              [.33,(1.16,.36),(1.63,.27),(1.36,.16),.07],[joint,shell,ginger,lip])
    for j in range(9):
        t=rnd.random()
        p=Vector((1.6+.86*j,-3.6-t,-2.46+.65*sin(9*t)))
        sweep([p,p+Vector((-1,-1,-1.42)),p+Vector((-4*t,-1.2,-3.18))],
              [.15,.111,.021],lip,6)
    for j in range(24):
        u,h,a,b=rnd.choice(prof[4:9])
        t=rnd.uniform(1.,3.41)
        pearl(Vector((u+rnd.uniform(-1.3,.78),a*cos(t),h+b*sin(t))),rnd.uniform(.14,.49),water)

    # Trapped spray on the timber in the shadow of the wet belly.
    for j in range(48):
        r=rnd.uniform(.16,.88)
        pearl(Vector((rnd.uniform(-5.,48.2),rnd.uniform(1.37,5.9),-5.54)),r,water)
    # Fractured crumbs under the abdomen and over the tip of the tail fan.
    rime=material('Crumbs of ice',(.624,.741,.771),.114,.697)
    for j in range(88):
        if j<39:
            u,v=(rnd.gauss(42,2.42),rnd.uniform(1.19,5.63))
        elif j<65:
            u,v=(rnd.gauss(26,5.85),rnd.uniform(.77,4.3))
        else:
            u,v=(rnd.gauss(-17,6.2),rnd.uniform(.46,4.74))
        sz=rnd.uniform(.16,1.0)**2*(2.7 if j<39 else 1.52)
        a=Vector((u,v,-5.24))
        tilt=Vector((rnd.uniform(-.92,.88),rnd.uniform(-.69,.89),rnd.uniform(.59,1.71)))
        start=len(vs)
        sweep([a+tilt*(q*sz) for q in (-.26,.11,.66,.82)],
              [(.72*sz,.46*sz),(.81*sz,.69*sz),(.52*sz,.65*sz),(.35*sz,.27*sz)],rime,5)
        for i in range(start,len(vs)):
            vs[i]+=Vector([rnd.uniform(-.21,.21)*sz*.001 for _ in range(3)])
    mesh=bpy.data.meshes.new('S3_Shrimp')
    mesh.from_pydata(vs,[],faces)
    for mat in mats:
        mesh.materials.append(mat)
    for poly,m in zip(mesh.polygons,ids):
        poly.material_index=m
        poly.use_smooth=m!=rime
    ob=bpy.data.objects.new(mesh.name,mesh)
    scene.collection.objects.link(ob)
    ob.shape_key_add(name='Basis')
    keys=mesh.shape_keys
    keys.name='S3_Feelers'
    for s in (-1,1):
        key=ob.shape_key_add(name='Lee' if s<0 else 'Weather',from_mix=False)
        for i,w in enumerate(weights):
            if s*w>0:
                key.data[i].co=vs[i]+Vector((-.004,-.002,.009+.003*s))*abs(w)
        for f in range(-2,126,3):
            gust=sum(exp(-((f-t-1.8*s)/7.)**2) for t in (43,97))
            key.value=.16+.59*gust+.083*sin(.34*f+s)+.068*sin(.59*f+.2*s)
            key.keyframe_insert('value',frame=f)
    keys.animation_data.action.name='S3_Feeler drift'


def _thaw():
    """Soften the broken arrises, keeping the seating and the individual grains."""
    import numpy as np
    for obj in bpy.data.objects:
        if not obj.name.startswith(('CATCH_Spalls ', 'CATCH_Shards ', 'CATCH_Shale',
                                    'CATCH_Rime crumbs', 'CATCH_Frost grains ')):
            continue
        me=obj.data
        p=np.empty((len(me.vertices),3),'f')
        e=np.empty((len(me.edges),2),'i')
        me.vertices.foreach_get('co',p.ravel())
        me.edges.foreach_get('vertices',e.ravel())
        # A short, bounded melt. Each component has its own neighbourhood,
        # even where packed fragments happen to touch.
        a,b=np.concatenate((e,e[:,::-1])).T
        weight=np.bincount(a,minlength=len(p)).clip(1)[:,None]
        start=p.copy()
        for i in range(3):
            mean=np.stack([np.bincount(a,weights=p[b,k],minlength=len(p)) for k in range(3)],axis=1)/weight
            p+=.43*(mean-p)
        amount=np.linalg.norm(p-start,axis=1)
        limit=.00142 if 'Spalls' in obj.name else (.00021 if 'grains' in obj.name else .00077)
        p=start+(p-start)*np.minimum(1.,limit/np.maximum(amount,1e-7))[:,None]
        me.vertices.foreach_set('co',p.astype('f').ravel())
        me.update()
        # Preserve the change in slope at each fracture, softening the
        # shading only part way towards the averaged vertex normals.
        count=np.empty(len(me.polygons),'i')
        faces=np.empty((len(count),3),'f')
        smoothed=np.empty_like(start)
        ix=np.empty(len(me.loops),'i')
        me.polygons.foreach_get('loop_total',count)
        me.polygons.foreach_get('normal',faces.ravel())
        me.vertices.foreach_get('normal',smoothed.ravel())
        me.loops.foreach_get('vertex_index',ix)
        t=.84+.092*np.cos(ix[:,None]*.168)
        mix=(1-t)*np.repeat(faces,count,axis=0)+t*smoothed[ix]
        mix/=np.maximum(1.e-8,np.linalg.norm(mix,axis=1)[:,None])
        me.normals_split_custom_set(mix.tolist())
    # Opal inclusions under the skin, strongest at the exit face. Attenuate
    # the long chains of through-reflections in the packed bed.
    for name,through in [('Crystal',.963),('Rime',.845),('Vitreous',1.),('Newly crushed',.955)]:
        m=bpy.data.materials.get('CATCH_'+name)
        if not m:continue
        nt=m.node_tree
        p=craft.principled(m)
        p.inputs['IOR'].default_value=1.31
        p.inputs['Coat IOR'].default_value=1.333
        p.inputs['Coat Weight'].default_value=.72
        t=p.inputs['Transmission Weight']
        old=t.links[0].from_socket if t.is_linked else t.default_value
        back=nt.nodes.new('ShaderNodeNewGeometry').outputs['Backfacing']
        mult=craft._math(nt,'ADD',through,craft._math(nt,'MULTIPLY',back,-.118))
        nt.links.new(craft._math(nt,'MULTIPLY',old,mult),t)
        for node in nt.nodes:
            if node.type=='BUMP':
                node.inputs['Strength'].default_value*=.88
    # Ease the ledge back between its natural drip points. Preserve the
    # attachment under the pendant and the upright section at the back.
    ledge=bpy.data.objects.get('CATCH_Undercut flake')
    if ledge:
        from math import exp
        for v in ledge.data.vertices:
            x,y,z=v.co
            falloff=exp(-((y+.471)/.030)**2)
            v.co.z-=max(0,z-.946)*(.36*falloff)
            # Two small low points feed the thinner pendants on either
            # side. Taper them into the bottom of the shelf.
            if z<.95:
                v.co.z-=min(1.,(.95-z)/.008)*exp(-((y+.471)/.009)**2)*(
                    .0062*exp(-((x+.043)/.0068)**2)+.0047*exp(-((x-.0015)/.0059)**2))
            v.co.y+=.0037*falloff*(.5+.5*sin(313*x)) * min(1,abs(x+.018)/.009)
        ledge.data.update()


def _gravel(scene):
    """Loose wet breakage on the near bank. Cast from the open side of the
    crate to seat each grain in the packed bed with a little breathing room."""
    from mathutils import Euler
    from mathutils.bvhtree import BVHTree
    from random import Random
    from math import tau
    import bmesh
    rng=Random(1357)
    vertices=[];faces=[]
    for o in bpy.data.objects:
        if o.name.startswith(('CATCH_Spalls ','CATCH_Shards ','CATCH_Shale','CATCH_Rime crumbs',
                              'CATCH_Undercut flake','CATCH_Chilled slush')):
            offset=len(vertices)
            vertices.extend(v.co.copy() for v in o.data.vertices)
            faces.extend(tuple(i+offset for i in f.vertices) for f in o.data.polygons)
    if not faces:return
    tree=BVHTree.FromPolygons(vertices,faces)
    # Ragged cross sections with oblique shear planes, melted in from the corners.
    forms=[]
    for i in range(36):
        bm=bmesh.new()
        n=rng.randint(4,7)
        angle=[tau*(j+rng.uniform(-.23,.23))/n for j in range(n)]
        foot=[(cos(a)*rng.uniform(.78,1.15),sin(a)*rng.uniform(.75,1.14)) for a in angle]
        tilt=rng.uniform(-.42,.48)
        cap=rng.uniform(.56,1.13)
        for bottom in (True,False):
            for x,y in foot:
                scale=(1. if bottom else cap)*rng.uniform(.86,1.1)
                z=-.81 if bottom else .79+tilt*x
                bm.verts.new((x*scale,y*scale,z+rng.uniform(-.21,.18)))
        bmesh.ops.convex_hull(bm,input=list(bm.verts))
        bmesh.ops.dissolve_limit(bm,angle_limit=.24,verts=list(bm.verts),edges=list(bm.edges))
        bmesh.ops.bevel(bm,geom=list(bm.edges),offset=rng.uniform(.165,.38),
                        segments=3,affect='EDGES',clamp_overlap=True)
        bm.verts.index_update()
        forms.append(([v.co.copy() for v in bm.verts],[tuple(v.index for v in f.verts) for f in bm.faces]))
        bm.free()
    # The same wet skin covers both transparent and cloudy chips.
    mat=bpy.data.materials.new('S3_Melting ice')
    p=craft.principled(mat)
    nt=mat.node_tree
    p.inputs['Base Color'].default_value=(.76,.894,.95,1)
    p.inputs['Coat Weight'].default_value=.75
    p.inputs['Coat IOR'].default_value=1.333
    p.inputs['Coat Roughness'].default_value=.073
    p.inputs['IOR'].default_value=1.31
    wide=craft._noise(nt,157,3).outputs[0]
    flake=craft._noise(nt,934,2).outputs[0]
    opacity=nt.nodes.new('ShaderNodeAttribute')
    opacity.attribute_name='Occluded air'
    chalk=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',wide,.73),craft._math(nt,'MULTIPLY',flake,.27))
    patch=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',chalk,.38),3.8,clamp=True)
    nt.links.new(craft._math(nt,'ADD',.093,craft._math(nt,'MULTIPLY',patch,.173)),p.inputs['Roughness'])
    nt.links.new(craft._math(nt,'SUBTRACT',opacity.outputs['Fac'],craft._math(nt,'MULTIPLY',patch,.227)),p.inputs['Transmission Weight'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.42
    bump.inputs['Distance'].default_value=.00028
    nt.links.new(chalk,bump.inputs['Height'])
    for key in ('Normal','Coat Normal'):nt.links.new(bump.outputs[0],p.inputs[key])
    occupied=[]
    vs=[];fs=[];air=[]
    for i in range(1530):
        x=rng.uniform(-.34,.133)
        y=rng.uniform(-.47,-.365)
        z=rng.uniform(.905,.962)
        d=Vector((.29,.87,rng.uniform(-1.43,-.21))).normalized()
        pt,normal,_,_=tree.ray_cast(Vector((x,y,z))-d*.14,d,.19)
        if pt is None or pt.z<.908 or pt.y>-.365 or pt.z>.969:continue
        if abs(pt.x+.018)<.046 and pt.y<-.452 and pt.z<.956:continue
        if -.151<pt.x<-.081 and pt.y<-.437 and pt.z<.923:continue
        r=rng.uniform(.0067,.0158) if i<500 else rng.uniform(.0022,.0079)
        if any((pt-other).length < (size+r)*1.04 for other,size in occupied):continue
        if normal.dot(d)>0:normal=-normal
        occupied.append((pt,r))
        center=pt+normal*r*rng.uniform(.06,.32)
        rot=Euler([rng.random()*tau for j in range(3)]).to_matrix()
        shape,polys=rng.choice(forms)
        a,b,c=r*rng.uniform(.93,1.23),r*rng.uniform(.61,.99),r*rng.uniform(.49,.94)
        start=len(vs)
        vs.extend(center+rot@Vector((u*a,v*b,w*c)) for u,v,w in shape)
        fs.extend(tuple(start+k for k in poly) for poly in polys)
        air.extend([rng.uniform(.55,.78) if rng.random()<.4 else rng.uniform(.91,.995)]*len(shape))
    me=bpy.data.meshes.new('S3_Loose chips')
    me.from_pydata(vs,[],fs)
    me.materials.append(mat)
    me.polygons.foreach_set('use_smooth',[True]*len(fs))
    att=me.attributes.new('Occluded air','FLOAT','POINT')
    att.data.foreach_set('value',air)
    me.update()
    ob=bpy.data.objects.new(me.name,me)
    scene.collection.objects.link(ob)
    print('S3 seated',len(occupied),'ice chips',len(fs),'faces')


def _faces():
    """Vary the supporting fish in their own anatomical coordinates. Warp
    matching edges together, including the corneal cap, lids and teeth."""
    import numpy as np
    for name,eye,angle,roll,sign,orbit,jaw,cheek,tone in [
        ('Skipper',base.EYE,18,46,1,1.,1.,0.,(1.,.96,.84)),
        ('Cinder',(-.265,-.307,1.),122,46,-1,.86,1.15,.0031,(1.08,.79,.49)),
        ('Azure',(-.104,-.226,1.004),31,34,1,1.13,.85,-.0024,(.51,.71,.73)),
        ('Dredge',(.106,-.380,.983),190,42,-1,.97,1.,.0012,(.62,.78,1.))]:
        prefix='CATCH_'+name+' '
        iris=bpy.data.objects.get(prefix+'Iris')
        if not iris:continue
        cols=iris.data.color_attributes['Pigment'].data
        rgba=np.empty((len(cols),4),'f')
        cols.foreach_get('color',rgba.ravel())
        rgba[:,:3]*=np.array(tone)
        cols.foreach_set('color',rgba.ravel())
        if name=='Skipper':continue
        a,r=radians(angle),radians(roll)
        x=np.array((cos(a),sin(a),0))
        y=np.array((-sin(a)*sign*cos(r),cos(a)*sign*cos(r),sin(r)))
        gap=bpy.data.objects.get(prefix+'Gape')
        mid=np.array([tuple(v.co) for v in gap.data.vertices])[2::5]
        along=(mid-eye)@x
        for ob in bpy.data.objects:
            if not ob.name.startswith(prefix) or ob.type!='MESH' or ob.animation_data or ob.data.shape_keys:continue
            mesh=ob.data
            part=ob.name[len(prefix):]
            co=np.empty((len(mesh.vertices),3),'f')
            mesh.vertices.foreach_get('co',co.ravel())
            rel=co-eye
            u,v=rel@x,rel@y
            if part.startswith(('Iris','Cornea','Adipose lid','Eye fold')):
                w=np.clip((.017-np.linalg.norm(rel,axis=1))/.007,0,1)
                co+=rel*((orbit-1)*w[:,None])
            # Push the opercular margin into a different curve; taper to
            # nothing on the shoulder, clear of the animated branchlets.
            shift=cheek*np.exp(-((u-.039)/.014)**2)*np.cos(71*v+.7)
            co+=shift[:,None]*x
            # One snout droops and projects, the other turns slightly up.
            s=np.clip(-u/.036,0,1)**2
            co-=s[:,None]*cheek*(.96*x+.81*y)
            if part.startswith(('Gape','Lip','Teeth','Mouth','Maxilla','Dentary','Fold of jaw')):
                h=v-np.interp(u,along,(mid-eye)@y)
                co+=((jaw-1)*h*np.exp(-(h/.008)**2))[:,None]*y
            mesh.vertices.foreach_set('co',co.ravel())
            mesh.update()
    for mat in bpy.data.materials:
        if not mat.name.startswith('CATCH_'):continue
        if mat.name.endswith('nacre'):
            # Break up the broad pearly plates with fine pores, under the
            # existing coat. Keep the broad contour of the mouth soft.
            nt=mat.node_tree
            bs=craft.principled(mat)
            source=bs.inputs['Normal'].links[0].from_node
            source.inputs['Distance'].default_value=.00031
            fine=craft._noise(nt,1320,2).outputs[0]
            pore=craft._math(nt,'MAXIMUM',craft._math(nt,'SUBTRACT',.44,fine),0.)
            bump=nt.nodes.new('ShaderNodeBump')
            bump.inputs['Distance'].default_value=.00019
            bump.inputs['Strength'].default_value=.52
            bump.invert=True
            nt.links.new(pore,bump.inputs['Height'])
            nt.links.new(source.outputs[0],bump.inputs['Normal'])
            nt.links.new(bump.outputs[0],bs.inputs['Normal'])
            color=bs.inputs['Base Color']
            nt.links.new(craft._mix_color(nt,craft._math(nt,'MULTIPLY',pore,1.48),
                         color.links[0].from_socket,(.042,.031,.029)),color)
        if mat.name.endswith('pelagic'):
            for n in mat.node_tree.nodes:
                if n.type=='BUMP' and n.inputs['Normal'].is_linked:
                    n.inputs['Distance'].default_value=.00029
        if mat.name in ('CATCH_Cartilage','CATCH_Midnight','CATCH_Gill'):
            p=craft.principled(mat)
            p.inputs['Coat Weight'].default_value=.32
            p.inputs['Coat Roughness'].default_value=.21
            nt=mat.node_tree
            c=p.inputs['Base Color']
            tint={'CATCH_Cartilage':(.205,.114,.081),'CATCH_Midnight':(.128,.086,.071),
                  'CATCH_Gill':(.23,.051,.038)}[mat.name]
            mottling=craft._noise(nt,437,3).outputs[0]
            nt.links.new(craft._mix_color(nt,mottling,craft._source(nt,c),tint),c)


def _runlets(scene):
    """Add smaller, off-beat releases at the two shoulders of the lip.
    The main releases still land exactly at the sound cues on 39 and 91."""
    from mathutils.bvhtree import BVHTree
    from math import tau
    water=bpy.data.materials.get('CATCH_Brine')
    original=bpy.data.objects.get('CATCH_Drop')
    ledge=bpy.data.objects.get('CATCH_Undercut flake')
    if not original or not water or not ledge:return
    pool=bpy.data.objects.get('CATCH_Drainage channel')
    if pool:
        mat=water.copy()
        mat.name='S3_Rippled meniscus'
        p=craft.principled(mat)
        p.inputs['Roughness'].default_value=.126
        p.inputs['Coat Roughness'].default_value=.14
        pool.data.materials[0]=mat
    for o in bpy.data.objects:
        if o.name.startswith('CATCH_Lenslet '):
            o.delta_scale=(1.28,1.28,1.19)
        elif o.name.startswith('CATCH_Splash'):
            o.delta_scale=(1.26,1.26,1.29)
    v=[p.co.copy() for p in ledge.data.vertices]
    tree=BVHTree.FromPolygons(v,[list(f.vertices) for f in ledge.data.polygons])
    up=Vector((0,0,1))
    for index,(x,hits,size) in enumerate(((-.043,(9,49,101,144),1.10),(.0015,(30,68,118,159),.96))):
        points=[]
        for j in range(21):
            hit=tree.ray_cast((x,-.474+j*.00038,.882),up,.10)[0]
            if hit is not None:points.append(hit)
        if not points:continue
        anchor=min(points,key=lambda h:h.z+.75*(h.y+.474))+up*.0003
        land=Vector((anchor.x,anchor.y+.00043,.86556))
        ob=original.copy()
        ob.data=original.data.copy()
        ob.name=ob.data.name='S3_Runlet %d'%index
        scene.collection.objects.link(ob)
        ob.animation_data_clear()
        ob.delta_scale=(1,1,1)
        keys=ob.data.shape_keys
        keys.animation_data_clear()
        release=keys.key_blocks['Release']
        last=hits[0]-42
        for h in hits:
            for f,r,cz,fall in [(last+3,.12,.11,0),(last+10,.56,.48,0),
                    (h-16,.77,.64,0),(h-8,.94,.79,0),(h-5,1,.99,0),
                    (h-4,1.,1.29,0),(h-3,.93,1.21,.095),
                    (h-2,.88,1.34,.329),(h-1,.82,1.63,.612),
                    (h,1.32,.57,1),(h+1,1.56,.13,1),(h+2,.001,.001,1),
                    (h+2.5,.001,.001,0)]:
                ob.location=anchor.lerp(land,fall)
                ob.scale=(size*r,size*r,size*cz)
                ob.keyframe_insert('location',frame=f)
                ob.keyframe_insert('scale',frame=f)
            for f,w in [(h-4,0),(h-3,.36),(h-2,1),(h+2,1),(h+2.5,0)]:
                release.value=w
                release.keyframe_insert('value',frame=f)
            last=h
        # The shallow secondary splash barely clears the wetted rim.
        spray=bpy.data.objects.get('CATCH_Crown splash')
        if spray:
            crown=spray.copy()
            crown.name='S3_Spray %d'%index
            scene.collection.objects.link(crown)
            crown.animation_data_clear()
            crown.delta_scale=(1,1,1)
            crown.location=land
            for h in hits:
                for f,r,z in [(-1,.001,.001),(0,.46,.32),(1,.83,.91),(2,1.16,.44),(3,1.33,.05),(4,.001,.001)]:
                    crown.scale=(r,r*.76,z*size)
                    crown.keyframe_insert('scale',frame=h+f)
    # A ragged sheet drawn down the wood by the existing overflow. A
    # travelling swell catches the sky as it wraps over the batten.
    m,n=19,24
    def sheet(phase):
        verts=[]
        for j in range(n):
            t=j/(n-1)
            for k in range(m):
                u=2*k/(m-1)-1
                extent=.024+.0032*sin(6*u)+.003*sin(13*u+.47)+.0024*sin(3*u-phase)
                x=-.022+.0095*u*(1-.38*t)+.0016*sin(8*t+.4*u)+.00051*sin(4*t-phase)
                y=-.4738+.004*(1-t)**24
                y-=(1-u*u)**.48*(.00134+.00035*cos(12*t-phase+4*u)+.00026*sin(28*t+11*u-phase*2))
                z=.86531-t*extent
                verts.append((x,y,z))
        return verts
    me=bpy.data.meshes.new('S3_Overflow')
    fs=[(a,a+m,a+m+1,a+1) for a in range(m*(n-1)) if a%m!=m-1]
    me.from_pydata(sheet(0),[],fs)
    me.materials.append(water)
    for poly in me.polygons:poly.use_smooth=True
    ob=bpy.data.objects.new(me.name,me)
    scene.collection.objects.link(ob)
    ob.visible_shadow=False
    ob.shape_key_add(name='Basis')
    for i in range(1,6):
        key=ob.shape_key_add(name='Downwash %d'%i,from_mix=False)
        for v,p in zip(key.data,sheet(i*tau/6)):v.co=p
        for f in range(-12,134,2):
            key.value=1 if f%12==2*i else 0
            key.keyframe_insert('value',frame=f)
    ob.modifiers.new('Skin','SOLIDIFY').thickness=.00037
