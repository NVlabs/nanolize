"""A1–109. Across the lagoon, before the count is heard.

The long axis stays plumb. Pressure, shallow water and a stand of
cordgrass by the instrument pier carry the movement of the shot.
"""
import math
import random
from math import sin, cos, tau
import bpy
from mathutils import Vector
import base
import craft
import filmlook


def _camera(cam, lens=(88.5, 94.5), frame_x=.613, height=1.26, axis=36.9, fstop=11.):
    cam.animation_data_clear()
    data=cam.data
    data.animation_data_clear()
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=base.GATE
    cam.location=(766.15,-642.67,base.SEA+height)
    cam.rotation_mode='XYZ'
    cam.rotation_euler=(Vector((0.,0.,cam.location.z))-cam.location).to_track_quat('-Z','Y').to_euler()
    data.shift_x=.5-frame_x
    # The optical push is centred just below the knot of white at the LOX vent.
    for f in (-12,122):
        data.lens=lens[0]+(lens[1]-lens[0])*(f-1)/108.
        data.shift_y=(axis-cam.location.z)/1000.*data.lens/data.sensor_width
        for prop in ('lens','shift_y'):
            data.keyframe_insert(prop,frame=f)
    data.animation_data.action.name='S1_Lagoon zoom'
    for fc in craft.curves(data):
        for p in fc.keyframe_points:
            p.interpolation='LINEAR'
    data.dof.focus_object=None
    data.dof.focus_distance=1004.
    data.dof.aperture_blades=8
    print('S1 checks',filmlook.dof(cam,'wide',fstop=fstop))


def _sunbreak(scene,sun):
    """At the 4570 m cloud level a thinner part lets more sun through.

    The distant cone supplies only the uncovered share of the same disc.
    Match the azimuth, diameter, spectrum and elevation of morning().
    """
    direction=sun.matrix_world.to_3x3()@Vector((0,0,1))
    target=Vector((0,7,66))
    distance=(4570.+base.SEA-target.z)/direction.z
    light=bpy.data.lights.new('S1_Through altocumulus','SPOT')
    light.energy=4*math.pi*distance**2*1.98
    light.color=sun.data.color
    light.shadow_soft_size=distance*math.tan(sun.data.angle*.5)
    light.spot_blend=1.
    light.spot_size=2.*math.atan(115./distance)
    light.cycles.max_bounces=2
    ob=bpy.data.objects.new(light.name,light)
    base.collection('S1_Daylight').objects.link(ob)
    ob.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
    for f in (-12,122):
        ob.location=target+direction*distance+Vector(base.WIND)*((f-55)/base.FPS)
        ob.keyframe_insert('location',frame=f)
    ob.animation_data.action.name='S1_Cloud track'
    for fc in craft.curves(ob):
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'


def _light(scene, mist=(.765,.535), sky=.934, fill=.937, ev=1.30):
    # Keep the one sun and common sky. Hold the sky and shore down a
    # fraction and time the negative for white against the high cloud.
    scene.view_settings.exposure=ev
    key=bpy.data.objects.get(base.SUN)
    if key and key.type=='LIGHT' and key.data.type=='SUN':
        key.data.energy=1.67
        _sunbreak(scene,key)
    if scene.world and scene.world.use_nodes:
        tree=scene.world.node_tree
        for name, gain in [('LOOK_Apparent brightness',sky),('LOOK_Illuminance',fill)]:
            node=tree.nodes.get(name)
            if node and node.type=='MATH' and node.operation=='MULTIPLY_ADD':
                for factor in (1,2):
                    node.inputs[factor].default_value*=gain
        # Hold the thin veil overhead. Bring back the warm tops on the
        # low photographed cumulus, keeping the underside in cool shade.
        low=tree.nodes.get('LOOK_Through the veil')
        if low:
            low.inputs[1].default_value=.26
            low.inputs[2].default_value=.86
            low.inputs[4].default_value=.475
            tree.nodes['LOOK_Distant cloud'].inputs[2].default_value=(.55,.552,.551,1.)
            tree.nodes['LOOK_Haze'].inputs[2].default_value=(.229,.273,.327,1.)
    # Re-time the one shared print. Reduce amplitude of the same
    # moving grain rather than blurring any of the engineering detail.
    if scene.use_nodes:
        for n in scene.node_tree.nodes:
            if n.label=='Low altitude scattering':
                n.inputs[2].default_value=(.033,.040,.056,1.)
            elif n.label=='FILM_grade_sat':
                n.inputs['Saturation'].default_value=1.043
            elif n.label=='FILM_lens_grain':
                n.inputs[0].default_value=.015/.027
    # Read further into the thin tail of each existing simulated jet.
    for name,exponent in zip(('LIFE_LOX.vent','LIFE_Relief.relief'),mist):
        mat=bpy.data.materials.get(name)
        if not mat or not mat.use_nodes: continue
        for n in mat.node_tree.nodes:
            if n.label=='Fraction of condensed water' and n.type=='MATH' and n.operation=='POWER':
                n.inputs[1].default_value=min(n.inputs[1].default_value,exponent)
                # Reduce core extinction as we admit more of the wake.
                for link in n.outputs[0].links:
                    if link.to_node.type=='MATH' and link.to_node.operation=='MULTIPLY':
                        link.to_node.inputs[1].default_value*=.65 if name.startswith('LIFE_LOX') else .77


def _pressure():
    """Follow the packet from the port to the second arm.

    At the measured transit time, mist born around 46 rolls across the
    gap on 76. A lull behind it lets the near end of the truss resolve
    before we cut inside. No change to the speed or direction of flow.
    """
    import sys
    timing=getattr(sys.modules.get('region_life'),'BOIL',None)
    m=bpy.data.materials.get('LIFE_LOX.vent')
    if not (timing and m and m.use_nodes):
        return
    for n in m.node_tree.nodes:
        if n.label=='Mixing time in the lee of the steel':
            n.inputs['Detail'].default_value=2.1
            n.inputs['Roughness'].default_value=.67
        if n.type!='VALTORGB' or n.label!='Condensed fraction at emission':
            continue
        first,last=timing[0][0],timing[-1][0]
        for e in n.color_ramp.elements:
            f=first+(last-first)*e.position
            gain=1.+.42*math.exp(-((f-47.)/13.)**2)
            fade=max(0.,min(1.,(f-73.)/13.))
            gain*=1.-.835*fade*fade*(3.-2.*fade)
            # Leave a translucent trail between pulses even in a lull.
            e.color=(*(min((.11+.83*x)*gain,2.45) for x in e.color[:3]),1.)


def _grass_paint():
    mat=bpy.data.materials.new('S1_Salt meadow')
    mat.use_nodes=True
    tree=mat.node_tree
    shader=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value=.43
    shader.inputs['Specular IOR Level'].default_value=.27
    color=tree.nodes.new('ShaderNodeVertexColor')
    color.layer_name='Stain'
    tree.links.new(color.outputs['Color'],shader.inputs['Base Color'])
    through=tree.nodes.new('ShaderNodeBsdfTranslucent')
    tree.links.new(color.outputs['Color'],through.inputs['Color'])
    mix=tree.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.24
    tree.links.new(shader.outputs[0],mix.inputs[1])
    tree.links.new(through.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL').inputs[0])
    return mat


def _gust(i,phase,damp):
    # Wind reaches each clump and pushes the loaded stems over after
    # the blade tips. Integrate at 120 Hz. Pre-run to forget rest pose.
    from math import exp
    u=random.Random(1331+i).uniform
    w=tau*damp
    x=v=drift=0.
    bursts=[(-.19,.36,.43),(.74,.24,.66),(1.63,.28,.25),
            (2.65,.41,.46),(3.02,.17,.75),(4.27,.37,.43),(5.3,.30,.64)]
    for tick in range(-350,620):
        t=tick/120.-phase
        drift=drift*.923+u(-.093,.093)
        force=drift+sum(h*exp(-((t-c)/r)**2) for c,r,h in bursts)
        v+=(w*w*(force-x)-.89*w*v)/120.
        x+=v/120.
        if tick%5==0 and tick>=-60: yield tick/5.,x


def _clump(scene,mat,i,right,depth,h,n,spread,phase):
    rng=random.Random(4850+12*i)
    u=rng.uniform
    z=Vector((0,0,1))
    cam=scene.camera
    fwd=-cam.location.copy(); fwd.z=0.; fwd.normalize()
    side=fwd.cross(z)
    wind=Vector(base.WIND).normalized()
    anchor=cam.location+fwd*depth+side*right
    anchor.z=base.SEA
    verts=[]; faces=[]; col=[]; flex=[]; flutter=[]
    def strip(points,axis,width,colours,flexibility,flutter_amt):
        start=len(verts)
        for j,(p,d,w,c) in enumerate(zip(points,axis,width,colours)):
            for a in (-.5,0.,.5):
                verts.append(p+d*(w*a)+z*(w*.14 if a==0 else 0))
                col.append((*c*(1. if a>=0 else .79),1.))
                flex.append(flexibility[j])
                flutter.append(flutter_amt[j])
            if j:
                k=start+3*j
                faces.extend([(k-3,k-2,k+1,k),(k-2,k-1,k+2,k+1)])
    for shoot in range(n):
        tall=shoot==0
        bloom=tall or rng.random()<.18
        top=h if tall else h*u(.62,.938)
        a=u(0,tau)
        p=(side*cos(a)+fwd*sin(a))*u(.035,spread) if shoot else Vector((0.,0.,0.))
        v=wind*u(.028,.12)+side*u(-.064,.075)+fwd*u(-.04,.04)
        if tall:
            v+=side*(-.067,.012,.034,-.101,-.008)[i]
        bend=u(.083,.164)
        leaf=Vector(rng.choice([(.097,.119,.032),(.062,.090,.029),(.104,.117,.035),(.145,.135,.036),(.145,.102,.046)]))*u(.68,1.22)
        def stem(t):
            tip=max(0.,(t-.78)/.22)**2
            bow=(.027 if i==3 else -.015)*tip if bloom else 0.
            return p+z*(t*top)+v*(top*t*t)+wind*(t**5*.063)+side*bow
        def mov(t): return (wind-z*.17)*(bend*max(t,0.)**1.94)
        sheath=.007 if bloom else .005
        # Match the curved centreline at the blade and flower joints.
        step=[-.8,0.,.3]+[j*.05 for j in range(7,18)]+[.86+j*.01 for j in range(15)]
        strip([stem(t) if t>=0 else p+z*(t*1.45) for t in step],[side]*len(step),
              [sheath*(1.32-.74*max(t,0.)) for t in step],
              [leaf*(.62+.41*t) for t in step],
              [mov(t) for t in step],[z*0]*len(step))
        if bloom:
            # Flattened, tapering spikelets. Leave uneven light between
            # the lower branches and cluster dry husks at their tips.
            straw=Vector(rng.choice([(.216,.161,.062),(.181,.121,.042),(.144,.134,.047)]))
            flower=random.Random(6591+100*i+shoot).uniform
            for k in range(17):
                t=.87+.126*k/16
                sideway=side*cos(k*2.42)+fwd*sin(k*2.42)
                stalk=stem(t)
                flag=stalk+z*u(.031,.057)+sideway*(1.55-.069*k)*u(.010,.034)+wind*.019
                elbow=stalk.lerp(flag,.41)+sideway*.0035
                w=u(.0045,.008)
                gold=straw*u(.73,1.45)
                strip([stalk,elbow,flag],[side]*3,[.0017,w*.6,.0003],
                      [leaf,gold,straw*1.08],[mov(t),mov(t+.011),mov(t+.022)],[z*0]*3)
                for j in range(3):
                    s=.25+j*.27
                    foot=elbow.lerp(flag,s)
                    end=foot+side*((-1)**(k+j)*flower(.004,.012))+z*flower(.012,.022)+wind*.008
                    m=mov(t+.011+.011*s)
                    u1=(side+sideway*.38).normalized()
                    strip([foot,foot.lerp(end,.42),end],[u1]*3,[w*.17,w*flower(.62,1.25),.00017],
                          [gold*.53,gold*flower(.91,1.56),straw*1.5],[m]*3,[z*0]*3)
        # Long, folded leaves. Broad bases roll edge-on before the hooked tip.
        for k in range(6 if bloom else 8):
            t=u(.38,.78)
            angle=a+k*2.72+u(-.53,.53)
            along=cos(angle)*side+sin(angle)*fwd
            normal=-sin(angle)*side+cos(angle)*fwd
            length=u(.31,.72)*(.7 if bloom else 1.)
            start=stem(t)
            arc=u(.74,2.79)
            tilt=u(.06,.6)
            twist=u(-1.9,1.9)
            w=u(.006,.014)
            color=leaf if u(0,1)<.85 else Vector((.213,.156,.063))*u(.56,.85)
            path=[]; tiltaxis=[]; widths=[]; pigment=[]; lean=[]; free=[]
            point=start.copy()
            for j in range(14):
                s=j/13
                theta=tilt+arc*s**1.42
                if j: point+=(along*sin(theta)+z*cos(theta)+wind*(s*.175))*(length/13)
                path.append(point.copy())
                tiltaxis.append(normal*cos(twist*s)+(z*sin(theta)-along*cos(theta))*sin(twist*s))
                widths.append(w*(1.-s**2.06)**.72)
                dry=min(1.,max(0.,(s-.79)*4.))
                pigment.append(color.lerp(Vector((.272,.166,.06)),dry)*(.56+.75*s))
                lean.append(mov(t)+(wind-z*wind.dot(along)*.72)*(.093*length*s**1.55))
                free.append(normal*(.043*s*s))
            strip(path,tiltaxis,widths,pigment,lean,free)
    name='S1_Tidal shoots %02d'%i
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    attr=mesh.color_attributes.new('Stain','FLOAT_COLOR','POINT')
    attr.data.foreach_set('color',[c for rgba in col for c in rgba])
    mesh.materials.append(mat)
    ob=bpy.data.objects.new(name,mesh)
    base.collection('S1_Marsh').objects.link(ob)
    ob.location=anchor
    ob.shape_key_add(name='Still air',from_mix=False)
    mesh.shape_keys.name=name+' flex'
    for k,(name,delta,frequency) in enumerate((('Stem',flex,u(1.11,1.89)),('Leaf',flutter,u(2.69,4.01)))):
        key=ob.shape_key_add(name=name,from_mix=False)
        key.slider_min=-1.5
        key.slider_max=2.
        key.data.foreach_set('co',[c for p,d in zip(verts,delta) for c in p+d])
        for frame,x in _gust(i*7+k,phase-.112*k,frequency):
            key.value=x
            key.keyframe_insert(data_path='value',frame=frame)
    mesh.shape_keys.animation_data.action.name=name+' gust'
    return ob


def _marsh(scene):
    mat=_grass_paint()
    # Across, distance, height above the tide, shoots, radius and wind lag.
    positions=[(.500,4.21,1.115,12,.21,-.16),
               (.635,4.83,1.035,12,.19,.16),
               (.755,6.27,1.247,11,.255,.18),
               (.913,7.09,1.401,9,.18,.42),
               (1.071,8.36,1.27,10,.29,.61)]
    for i,patch in enumerate(positions):
        _clump(scene,mat,i,*patch)


def _cloud_and_vapour(scene):
    # Do not stop the wind at the cut. Let the existing cloud map keep
    # travelling past both ends of the negative.
    if scene.world and scene.world.use_nodes:
        for fc in craft.curves(scene.world.node_tree):
            if 'LOOK_Cloud displacement' in fc.data_path:
                fc.extrapolation='LINEAR'
    # Complete any short wind handles with the velocity of the last two
    # frames damped by stem flexure. Don't change any in-shot positions.
    for keys in bpy.data.shape_keys:
        if not keys.name.startswith(('SHORE_', 'CAPE_')):
            continue
        for fc in craft.curves(keys):
            if fc.modifiers or len(fc.keyframe_points)<24:
                continue
            start,end=fc.range()
            for sign,edge,limit in ((-1,start,-9),(1,end,119)):
                left=round(sign*(limit-edge))
                if 0<left<=10:
                    y=fc.evaluate(edge)
                    speed=(y-fc.evaluate(edge-sign*2))*.5
                    for i in range(1,left+1):
                        y+=speed*math.exp(-i/4.)
                        fc.keyframe_points.insert(edge+sign*i,y,options={'FAST'})
                    fc.update()

    # Some LIFE versions provide one simulation grid per exposed frame
    # only. For the eight spare frames, advect the end field out from
    # the ports, with the existing travelling pressure modulation. For
    # the lower jet, the axis through BOTH injectors must stay fixed.
    for title,relief in (('LIFE_Vent.VDB',False),('LIFE_Relief.VDB',True)):
        parent=scene.objects.get(title)
        if parent is None or 'gas' not in parent: continue
        begin,end=parent['gas']['frames']
        for f,sign in ((begin,-1),(end,1)):
            if not (f==1 and sign<0 or f==109 and sign>0): continue
            v=scene.objects.get('%s_%04d'%(title,f))
            if not v or v.type!='VOLUME': continue
            loc=v.location.copy()
            for path in ('hide_viewport','hide_render'):
                setattr(v,path,False)
                v.keyframe_insert(path,frame=f+sign)
            for i in range(11):
                seconds=i*sign/24.
                if relief:
                    origin=Vector((.61,3.72,83.72))
                    angle=0.
                    scale=Vector((1.+.045*seconds,1.+.226*seconds,1.+.12*seconds))
                else:
                    origin=Vector((0.,0.,base.VENTS[0][2]))
                    x,y,_=base.VENTS[0]
                    angle=.092*seconds
                    c,s=math.cos(angle),math.sin(angle)
                    scale=Vector((c+s*y/x,c-s*x/y,1.+.158*seconds))
                v.rotation_euler.z=angle
                v.scale=scale
                v.location=origin+v.rotation_euler.to_matrix()@(scale*(loc-origin))
                for path in ('location','scale','rotation_euler'):
                    v.keyframe_insert(path,frame=f+sign*i)


def _shore_air(scene):
    """Break the convection into separate stretches of hot sand.
    The shaded intervals above the scrub are still. Feather both ends of
    each thermal in the existing refractive shader. Keep the air over the
    lagoon, the hut windows and the raised ribs of the pad clear.
    """
    ob=scene.objects.get('LIFE_Air.Bank shimmer')
    if ob is None: return
    eye=Vector(base.MOUNTS['S1'])
    right=Vector((-eye.y,eye.x,0.)).normalized()
    mid=(ob.data.vertices[0].co+ob.data.vertices[1].co)*.5
    mid.z=scene.camera.location.z
    sh=ob.active_material
    verts=[]; faces=[]; w=[]
    for centre,half in ((-26.,6.8),(-8.,5.8),(6.6,7.9),(29.,4.9)):
        for j in range(13):
            x=j/6.-1.
            p=mid+right*(centre+x*half)
            for h in (-1.25,1.55):
                verts.append(p+Vector((0.,0.,h)))
                w.append(min(1.,(1.-abs(x))*3.))
            a=len(w)-2
            if j: faces.append((a-2,a,a+1,a-1))
    ob.data.clear_geometry()
    ob.data.from_pydata(verts,[],faces)
    ob.data.update()
    attr=ob.data.attributes.new('LIFE_Warm sand','FLOAT','POINT')
    attr.data.foreach_set('value',w)
    nt=sh.node_tree
    edge=nt.nodes.new('ShaderNodeAttribute')
    edge.attribute_name=attr.name
    ref=next(n for n in nt.nodes if n.type=='BSDF_REFRACTION')
    # Cool smoothly back to IOR 1 at the edge of the warm run.
    air=nt.nodes.new('ShaderNodeMath')
    air.operation='MULTIPLY_ADD'
    air.inputs[1].default_value=.00177
    air.inputs[2].default_value=1.
    nt.links.new(edge.outputs['Fac'],air.inputs[0])
    nt.links.new(air.outputs[0],ref.inputs['IOR'])


def _fetch(scene):
    """Cut the water's free surface out of the shared, six-face ocean.
    Use the LAGOON spectrum and reflection model right up to the tide mark.
    Give the first 65 metres a real, weak cross-swell under those ripples.
    """
    import bmesh
    import numpy as np
    sea=scene.objects.get('BASE_C.Water')
    if sea is None or not sea.active_material.name.startswith('LAGOON_'): return
    mat=sea.active_material
    bm=bmesh.new()
    bm.from_mesh(sea.data)
    lid=max(bm.faces,key=lambda f:f.calc_center_median().z)
    corners=[tuple(v.co) for v in lid.verts]
    corners.sort(key=lambda v:math.atan2(v[1],v[0]))
    level=corners[0][2]
    # A regular inner patch and four flat aprons joining the same rim.
    n=160
    a=np.linspace(-1.,1.,n+1)
    u,v=np.meshgrid(a,a)
    x=740.+34.*u.ravel()
    y=-621.+34.*v.ravel()
    p=np.stack((x,y,np.full_like(x,level)),axis=1)
    coords=np.vstack((p,corners)).astype('f')
    idx=np.arange(len(p)).reshape(u.shape)
    quads=np.stack([q.ravel() for q in (idx[:-1,:-1],idx[:-1,1:],idx[1:,1:],idx[1:,:-1])],axis=1)
    faces=quads.tolist()
    for j,side in enumerate((idx[0],idx[:,-1],idx[-1,::-1],idx[::-1,0])):
        c=len(p)+j
        d=len(p)+(j+1)%4
        faces.append((c,d,int(side[-1])))
        faces.extend((c,int(q),int(r)) for q,r in zip(side[1:],side))
    mesh=bpy.data.meshes.new('LAGOON_Wind swell')
    mesh.from_pydata(coords.tolist(),[],faces)
    mesh.materials.append(mat)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    mesh.update()
    ob=bpy.data.objects.new(mesh.name,mesh)
    base.collection('LAGOON').objects.link(ob)
    ob.parent=sea
    bmesh.ops.delete(bm,geom=[lid],context='FACES_ONLY')
    bm.to_mesh(sea.data)
    bm.free()
    ob.shape_key_add(name='Flat tide')
    keys=mesh.shape_keys
    keys.name='LAGOON_Swell'
    rng=np.random.default_rng(390169)
    feather=np.clip(4.*(1.-np.maximum(abs(u),abs(v))),0.,1.).ravel()
    # Each band is a spread of travelling crests around the local wind.
    for j,(length,height,bearing) in enumerate(((3.14,.0047,1.69),(2.25,.0032,1.18),(4.46,.0038,1.96))):
        k=tau/length
        wave=0j
        for angle in rng.normal(bearing,.31,13):
            wave+=np.exp(1j*(k*(x*math.cos(angle)+y*math.sin(angle))+rng.uniform(0,tau)))
        wave*=height*feather/math.sqrt(13.)
        for i,h in enumerate((wave.real,wave.imag)):
            key=ob.shape_key_add(name='Wave %d.%d'%(j,i),from_mix=False)
            key.slider_min=-1.
            pose=coords.copy()
            pose[:len(p),2]+=h
            key.data.foreach_set('co',pose.ravel())
            for frame in range(-12,124,2):
                key.value=(cos,sin)[i](math.sqrt(9.81*k)*(frame-55.)/24.)
                key.keyframe_insert('value',frame=frame)
    keys.animation_data.action.name='LAGOON_Long waves'
    nt=mat.node_tree
    # The shader supplies the short waves in world axes. Add the
    # deviation of the actual surface from level to their existing slope.
    ref=next(n for n in nt.nodes if n.label=='Sky, beach and machinery')
    source=ref.inputs['Normal'].links[0].from_socket
    target=[l.to_socket for l in source.links]
    geo=next(n for n in nt.nodes if n.type=='NEW_GEOMETRY')
    def vec(op,a,b=None):
        n=nt.nodes.new('ShaderNodeVectorMath')
        n.operation=op
        nt.links.new(a,n.inputs[0])
        if isinstance(b,tuple):n.inputs[1].default_value=b
        elif b is not None:nt.links.new(b,n.inputs[1])
        return n.outputs[0]
    normal=vec('NORMALIZE',vec('ADD',source,vec('SUBTRACT',geo.outputs['Normal'],(0.,0.,1.))))
    for socket in target:
        nt.links.new(normal,socket)


def _cold_skin(scene):
    """Finish the two dressed cylinder surfaces as independent shells.
    Keep the actual STACK flutes and FROST's original thermal field, edge
    modifiers, mask and attachments. Neither wall gets a second layer.
    """
    import numpy as np

    def skin(source,title):
        ob=source.copy()
        ob.name=title
        ob.data=source.data.copy()
        ob.data.name=title
        base.collection(title.split('_')[0]).objects.link(ob)
        return ob

    raw=scene.objects.get('BASE_V.SIC.Ice')
    if raw and 'FROST_Thermal' in raw.data.attributes:
        ice=skin(raw,'FROST_Tank courses')
        field=ice.data.attributes['FROST_Thermal']
        xyz=np.empty((len(ice.data.vertices),3),'f')
        ice.data.vertices.foreach_get('co',xyz.ravel())
        cold=np.empty(len(xyz),'f')
        field.data.foreach_get('value',cold)
        x,y,z=xyz.T
        # Greater relief and a cooler shade on the wet weld courses.
        # Fade out before the separately built laps and vent pad.
        edge=np.clip(np.minimum(z-25.5,38.6-z),0,1)
        wet=np.clip((.4-cold)*2.,0.,1.)*edge
        radius=np.hypot(x,y)
        dr=np.clip((cold-.38)*.013*edge,-.004,.004)
        new=np.clip(radius+dr,base.RADIUS+.025,base.RADIUS+.045)
        xyz[:,:2]*=(new/radius)[:,None]
        ice.data.vertices.foreach_set('co',xyz.ravel())
        field.data.foreach_set('value',np.clip(cold+.28*(cold-.34)*edge-.17*wet,0,1).astype('f'))
        ice.data.update()
        cover=ice.active_material.copy()
        cover.name='FROST_Cold over aluminium'
        ice.active_material=cover
        mix=cover.node_tree.nodes.get('Mix (Legacy)')
        if mix:
            mix.inputs[1].default_value=(.595,.676,.719,1.)
            mix.inputs[2].default_value=(.92,.94,.94,1.)
        raw.hide_render=True
        raw.hide_set(True)

    raw=scene.objects.get('BASE_V.Intertank')
    if raw and raw.data.name.startswith('STACK_'):
        # Roll the outside corners and bring back the shadows in the
        # 216 narrow channels under the white tank.
        panel=skin(raw,'STACK_Formed intertank')
        mod=panel.modifiers.new('Rolled sheet bends','BEVEL')
        mod.width=.0045
        mod.segments=2
        mod.limit_method='ANGLE'
        mod.angle_limit=.24
        mod.harden_normals=True
        shade=panel.material_slots[1].material.copy()
        shade.name='STACK_Recessed sheet'
        nt=shade.node_tree
        color=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color']
        wash=nt.nodes.new('ShaderNodeMixRGB')
        wash.blend_type='MULTIPLY'
        wash.inputs[0].default_value=1.
        wash.inputs[2].default_value=(.83,.847,.884,1.)
        if color.is_linked: nt.links.new(color.links[0].from_socket,wash.inputs[1])
        else: wash.inputs[1].default_value=color.default_value
        nt.links.new(wash.outputs[0],color)
        panel.material_slots[1].material=shade
        raw.hide_render=True
        raw.hide_set(True)


def _lower_services(scene):
    """Fixed ends of SPAN's lower two service runs.

    Use the same shop as the tower feeds to 4 through 8. Rise along the
    splayed south-east shoe. Split the bank at the fill arm, take the
    smaller group up to the conditioning swivel. Leave the near column,
    hinge pivots and all the moving machinery in their original places.
    Inferred routes and jacket sizes, in metres.
    """
    import shared
    import region_tower as tower
    if not bpy.data.materials.get('SPAN_jacket'):return
    k=shared._Kit('SPAN_Supply')
    k.faces=0
    k.collection=base.collection('SPAN')
    g=tower.Fabrication(k,'Stationary runs',base.root(base.LUT),0.)
    def paint(name):
        return bpy.data.materials['SPAN_'+name]
    red,shoe,dark,cap=map(paint,('wine','weather','iron','zinc'))
    up=Vector((0,0,1))
    # Collared air lines, a control bundle, insulated fill and return.
    # The larger feed runs on the outside of the lower bank.
    lines=[(-1.64,.191,'tape',1),(-1.13,.102,'iron',1),
           (-.74,.144,'deck',1),(-.30,.097,'black',1),
           (.09,.161,'stain',2),(.59,.118,'tin',2),
           (.99,.115,'pitted',2),(1.37,.144,'iron',2),
           (1.84,.112,'deck',2)]
    def station(z,t):
        w,d=tower.span(z)
        return Vector((w+1.41+.49*t,tower.CY-d+t,z))
    for j,(offset,r,skin,arm) in enumerate(lines):
        mat=paint(skin)
        x,y,z=base.HINGES[arm-1]
        a=station(base.DECK+.37,offset)
        h=z+tower.PIVOT_SHIFT[arm-1]+2.38
        # Leave a saddle between the jacket and the bearing. The takeoffs
        # join the stationary riser stubs above each pair of bearings.
        index=j if arm==1 else j-4
        level=h+(index-(1.5 if arm==1 else 2.))*.41
        head=station(level,offset)
        c=Vector((x+1.91+.18*(j%3),y+.72,level))
        bend=Vector((head.x,y-1.1+.32*index,level))
        path=[a,station(4.31,offset)]
        if arm==2: path.append(station(base.DECK+base.FLARE,offset))
        path.extend([head,bend,(c.x,bend.y,level),c,(x+1.13,c.y,level)])
        g.pipe(path,r,mat,12,.51,4)
        g.box((a.x,a.y,base.DECK+.105),(2*r+.095,2*r+.088,.21),dark)
        g.cyl(a-up*.09,up,.31,r+.032,cap)
        g.cyl(a+up*.036,up,.079,r+.058,dark)
        for i,height in enumerate((5.1,9.83,14.74,19.13,22.68,28.69,32.80,36.07,40.01)):
            if height>level-1.:break
            q=station(height,offset)
            axis=(station(height+.1,offset)-station(height-.1,offset)).normalized()
            g.cyl(q,axis,.134,r+.029,red if (i+j)%3 else dark,10)
            g.cyl(q+axis*.099,axis,.063,r+.039,cap,10)
            if i not in (4,8):
                g.cyl(q+axis*(1.82+.1*(j%3)),axis,.052,r+.009,cap if j%2 else dark,10)
        # A pair of flanges where the flexible elbow meets the supply.
        v=Vector((c.x,bend.y,level))-bend
        axis=v.normalized()
        q=bend+v*.51
        g.cyl(q,axis,.166,r+.047,dark)
        g.cyl(q+axis*.057,axis,.048,r+.065,cap)
    for i in (0,1):
        x,y,z=base.HINGES[i]
        h=z+tower.PIVOT_SHIFT[i]+2.38
        trunk=Vector((x+1.13,y+.72,h))
        depth=1.75+.45*i
        g.cyl(trunk,up,depth,.215,dark,16)
        for sign in (-1,1):
            g.cyl(trunk+up*(sign*depth*.488),up,.084,.263,shoe,16)
            g.pipe([trunk,(x+.65,y+.67+.30*sign,h),
                    (x,y+.67+.30*sign,h)],.127 if i==0 else .08,cap,12,.24,4)
    for i,h in enumerate((5.1,9.83,14.74,19.13,22.68,28.69,32.80,36.07,40.01)):
        w,d=tower.span(h)
        post=Vector((w,tower.CY-d,h))
        lo=-1.97 if i<5 else -.21
        a,b=(station(h,t)+Vector((.154,-.22,0)) for t in (lo,2.12))
        g.beam(a,b,.136,.21,shoe if i%3 else red)
        for j,t in enumerate((lo+.27,1.84)):
            q=station(h,t)
            g.beam(post,q,.205,.157,red)
            g.beam(post-up*.87,q,.106,.127,dark)
            g.beam(q,q+Vector((.157,-.226,0)),.12,.147,shoe)
    g.finish()


def _coastal_flight(scene):
    """See a little more of the side of each bird on the crossing.
    Turn their air paths together, leaving the wind vector, airspeeds,
    shore clearance, glides and banks intact. Complete the pickup.
    """
    shade=scene.objects.get('MOTION_Low cloud attenuation')
    if shade:
        for fc in craft.curves(shade):
            fc.extrapolation='LINEAR'
    if not scene.objects.get('MOTION_Coastal flight 1'): return
    import motion
    from mathutils import Matrix
    bearing=math.radians(-13.)
    yaw=Matrix.Rotation(bearing,3,'Z')
    wind=Vector(base.WIND)*(.78/24.)
    pickups=((-15,(11.,11.9,11.2)),(-23,(10.9,11.4)),(-31,(11.7,12.6,11.9,11.1)))
    for i,phase in enumerate(pickups):
        bird=scene.objects.get('MOTION_Coastal flight %d'%(i+1))
        if bird is None: continue
        curves={(c.data_path,c.array_index):c for c in craft.curves(bird)}
        coords=[curves['location',j] for j in range(3)]
        def point(t):
            return Vector(tuple(c.evaluate(t) for c in coords))
        origin=point(1.)
        for j,k in enumerate(coords[0].keyframe_points):
            t=k.co.x
            centre=origin+wind*(t-1)
            xy=centre+yaw@(point(t)-centre)
            for c,x in zip(coords[:2],xy):
                c.keyframe_points[j].co.y=x
        for p in curves['rotation_euler',2].keyframe_points:
            p.co.y+=bearing
        for c in curves.values():
            c.update()
            c.extrapolation='LINEAR'
        # Continue the original strokes all the way through the head
        # handle. Recover the underlying glide from the keyed recoil.
        sk=bird.data.shape_keys
        def wing(t):
            weights=dict(motion._wing_cycle(t,(phase,)))
            bob=sum(motion._BEAT[k][-1]*v for k,v in weights.items())
            return weights,bob
        for path,factor in ((('location',2),1.),(('rotation_euler',1),.26)):
            c=curves[path]
            rest=c.evaluate(-3)-factor*wing(-3)[1]
            speed=c.evaluate(-2)-factor*wing(-2)[1]-rest
            for t in range(-12,-3):
                c.keyframe_points.insert(t,rest+(t+3)*speed+factor*wing(t)[1])
            for p in c.keyframe_points:p.interpolation='LINEAR'
        for t in range(-12,-2):
            pose=wing(t)[0]
            for j,key in enumerate(list(sk.key_blocks)[1:]):
                key.value=pose.get(j,0.)
                key.keyframe_insert('value',frame=t)
        motion._linear(sk)


def apply():
    scene=bpy.context.scene
    _camera(scene.camera)
    _light(scene)
    _pressure()
    _cold_skin(scene)
    _lower_services(scene)
    _shore_air(scene)
    _fetch(scene)
    _marsh(scene)
    _coastal_flight(scene)
    _cloud_and_vapour(scene)
    cap=scene.cycles.samples
    filmlook.quality(scene,'wide',threshold=.023)
    scene.cycles.adaptive_min_samples=24
    scene.cycles.samples=cap
    filmlook.motion_blur(scene,.5)
    scene.frame_set(scene.frame_current)
