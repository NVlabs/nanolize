"""The light below | fixed 35 fps engineering camera, printed at 24."""
from math import radians, sin, cos, tan
import bpy
from mathutils import Vector
import base
import shared as s
import filmlook
import craft


def _mount(cam, xyz=(8.58,-.52,-11.14), elevation=35.5, bearing=4.86, mm=12.04, rise=.021):
    # Short post on the eastern abutment. Give the near rims room above.
    b = radians(bearing)
    axis = Vector((-cos(b),sin(b),tan(radians(elevation))))
    cam.location=xyz
    cam.rotation_euler=axis.to_track_quat('-Z','Y').to_euler()
    cam.data.lens=mm
    cam.data.shift_y=rise
    cam.data.dof.focus_object=None
    cam.data.dof.focus_distance=12.65
    filmlook.dof(cam,'medium',fstop=3.65)
    for f in (-7,1,88,96):
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_euler',frame=f)


def _light(scene):
    scene.view_settings.exposure=1.57
    # Optical density of the sky visible below the slab. The illumination
    # from the photographic environment stays the same.
    for n in scene.world.node_tree.nodes:
        if n.type=='BACKGROUND' and n.name!='Background':
            n.inputs['Strength'].default_value*=.48
        if n.type=='MIX_RGB' and n.inputs[0].is_linked:
            for socket in n.inputs[1:3]:
                for j,g in enumerate((1.24,1.04,.862)):
                    socket.default_value[j]*=g
    sun=bpy.data.objects.get('BASE_LAMP_Sun')
    if sun: sun.data.energy*=.75

    # Fine stock. Reduce only the amount added in the print, retaining
    # the original spatial scale, colour and frame dependence.
    for node in scene.node_tree.nodes:
        if node.name.endswith('FILM_lens_grain'):
            node.inputs[0].default_value=.58


def _multiply(nt, socket, gain):
    m=nt.nodes.new('ShaderNodeMath')
    m.operation='MULTIPLY'
    m.location=socket.node.location+Vector((-180,-200))
    nt.links.new(socket.links[0].from_socket,m.inputs[0])
    if isinstance(gain,(int,float)): m.inputs[1].default_value=gain
    else: nt.links.new(gain,m.inputs[1])
    nt.links.new(m.outputs[0],socket)


def _scale(fc, factor):
    for p in fc.keyframe_points:
        g=factor(p.co.x)
        p.co.y*=g
        p.handle_left.y*=g
        p.handle_right.y*=g
    fc.update()


def _disc(name,xyz,axis,dia,rgb,energy):
    lamp=bpy.data.lights.new("S2_"+name,'AREA')
    ob=bpy.data.objects.new(lamp.name,lamp)
    bpy.context.scene.collection.objects.link(ob)
    ob.location=xyz
    ob.rotation_euler=Vector(axis).to_track_quat('-Z','Y').to_euler()
    lamp.shape='DISK'
    lamp.size=dia
    lamp.color=rgb
    lamp.energy=energy
    lamp.cycles.max_bounces=1
    return lamp


def _kindle():
    # Deep light first. At the command there's a brief pilot flash.
    # The return from the extension grows slowly until combustion reaches
    # the larger radii. The SPARK clock, port sweep and flicker stay put.
    for i,(x,y) in enumerate(base.F1_XY,1):
        pilot=bpy.data.objects.get('SPARK_LAMP_Extension.'+str(i))
        if pilot is None: continue
        fc=next((c for c in craft.curves(pilot.data) if c.data_path=='energy'),None)
        if not fc: continue
        u,v=(.12,-.19,-.22,.15,-.22)[i-1],(-.29,.24,-.27,.23,.17)[i-1]
        col=(1.,(.23,.18,.245,.159,.38)[i-1],(.022,.015,.028,.008,.075)[i-1])
        lamp=_disc('Chamber '+str(i),(x+u*.72,y+v*.6,.63),(-.31,v*.72,1.),.64,col,0.)
        lamp.spread=radians(178)
        start=base.START[i-1]
        for p in fc.keyframe_points:
            f,e=p.co
            t=base.T(f)-start
            spread=s._ease((t-.54)/.72)
            if i==5:
                gain=1.33+2.0*s._ease((t-.31)/.91)
            else:
                gain=(.023+.54*s._ease((t-.57)/.42)**2+2.9*s._ease((t-.97)/.44))
            lamp.energy=e*gain
            lamp.keyframe_insert('energy',frame=f)
            lamp.size=.97+spread*.66
            lamp.keyframe_insert('size',frame=f)
        def pilot_gain(f):
            dt=base.T(f)-start
            if i==5:
                return 1.02+.41*s._ease(dt/1.27)
            level=(.81,.59,.73,.69)[i-1]
            return .018+.045*(1.-s._ease(dt/.16))+level*s._ease((dt-.57)/.63)
        _scale(fc,pilot_gain)
    # Patch of morning sky entering on the exposed south side.
    cold=_disc('South reveal',(.9,-5.23,-4.66),(-2.3,4.25,4.32),3.8,(.745,.85,1.),201.)
    cold.shape='RECTANGLE'
    cold.size=6.38
    cold.size_y=1.4
    cold.spread=radians(107.)


def _handles():
    """The shutter handles in the delivered grids are f0 and f89.
    Extend only the spare film outside those samples. Keep the nozzle end
    of the last gas field pinned at z=0 as the hot front drives down.
    """
    for grid,edge,end,axis,ratio in (
            ('CHANNEL_S2_deflector.VDB_',0,-8,1,.976),
            ('CHANNEL_S2_deflector.VDB_',89,97,1,1.037),
            ('CHANNEL_S2_trench.VDB_',89,97,1,1.057),
            ('JETS_S2.VDB_',89,97,2,1.062)):
        ob=bpy.data.objects.get(grid+('%04d'%edge))
        if ob is None or ob.type!='VOLUME': continue
        # Spare film uses the boundary solution, never two grids at once.
        for fc in craft.curves(ob):
            if fc.data_path not in ('hide_render','hide_viewport'): continue
            for k in fc.keyframe_points:
                if (k.co.x-edge)*(end-edge)>0: k.co.y=0.
            fc.update()
        for prop in ('location','scale'):
            v=getattr(ob,prop)
            start=v[axis]
            ob.keyframe_insert(prop,index=axis,frame=edge)
            v[axis]=start*ratio
            ob.keyframe_insert(prop,index=axis,frame=end)
            v[axis]=start
        for fc in craft.curves(ob):
            if fc.data_path in ('location','scale'):
                for k in fc.keyframe_points: k.interpolation='LINEAR'

    # Continue the existing speed and drag solutions where LIFE has
    # shutter-trimmed their visibility but supplied longer trajectories.
    layer=bpy.data.collections.get('LIFE')
    for ob in layer.objects if layer else ():
        curves=craft.curves(ob)
        track=next((fc for fc in curves if fc.data_path=='location'),None)
        if not track: continue
        a,b=track.range()
        for fc in curves:
            if fc.data_path!='scale': continue
            for edge,limit,sign in ((.49,a,-1),(88.51,b,1)):
                height=fc.evaluate(edge)
                if not height or sign*(limit-edge)<.51: continue
                for k in fc.keyframe_points:
                    if sign*(k.co.x-edge)>.001:
                        k.co.y=height*max(0.,min(1.,(limit-k.co.x)*sign))
                for u in (limit-sign,limit):
                    if sign*(u-edge)>.001:
                        k=fc.keyframe_points.insert(u,height if u!=limit else 0.)
                        k.interpolation='LINEAR'
                fc.update()

    # Continue the same range-time power curve beyond the last wash key.
    for name in ('Ridge','Lips'):
        ob=bpy.data.objects.get('BASE_LAMP_'+name)
        if ob is None: continue
        fc=next((c for c in craft.curves(ob.data) if c.data_path=='energy'),None)
        if not fc: continue
        strength=fc.evaluate(90)/s._ease((base.T(90)+4.9)/1.3)
        for f in range(91,98):
            ob.data.energy=strength*s._ease((base.T(f)+4.9)/1.3)
            ob.data.keyframe_insert('energy',frame=f)


def _well():
    # The red wash only begins when the jet leaves engine 5. At the
    # beginning of that interval illuminate the inside of the steel box
    # much more strongly than the distant ground.
    for name,extra in (('Lips',2820.),('Ridge',2210.)):
        ob=bpy.data.objects.get('BASE_LAMP_'+name)
        if not ob: continue
        fc=next(c for c in craft.curves(ob.data) if c.data_path=='energy')
        for p in fc.keyframe_points:
            f=p.co.x
            bump=extra*s._ease((f-54.8)/6.6)*(1.-.71*s._ease((f-62)/32.))
            p.co.y+=bump
            p.handle_left.y+=bump
            p.handle_right.y+=bump
        fc.update()
        ob.data.shadow_soft_size=2.27 if name=='Lips' else 3.58
        ob.data.specular_factor=1.32
    for name in ('DECK_Flash plate','DECK_Replaced'):
        mat=bpy.data.materials.get(name)
        if not mat: continue
        nt=mat.node_tree
        shader=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
        _multiply(nt,shader.inputs['Coat Weight'],1.38)
        _multiply(nt,shader.inputs['Roughness'],.84)

    # Separate the hot reaction layer from the darker, fuel-rich bow.
    # Only the actual reacting cells of the transported grid get this lift.
    mat=bpy.data.materials.get('JETS_EMIT_Turbine.close')
    if mat:
        nt=mat.node_tree
        emit=next(n for n in nt.nodes if n.type=='EMISSION')
        tint=emit.inputs['Color'].links[0].from_node
        tint.inputs[1].default_value=(1.,.067,.003,1.)
        tint.inputs[2].default_value=(1.,.472,.063,1.)
        field=next(n for n in nt.nodes if n.type=='ATTRIBUTE' and n.attribute_name=='flame')
        heat=nt.nodes.new('ShaderNodeMapRange')
        heat.label='Radiance of burning mixture'
        heat.location=emit.location+Vector((-560,-670))
        heat.interpolation_type='SMOOTHSTEP'
        for inp,v in zip(list(heat.inputs)[1:5],(.265,.92,.19,4.12)):
            inp.default_value=v
        nt.links.new(field.outputs['Fac'],heat.inputs[0])
        _multiply(nt,emit.inputs['Strength'],heat.outputs[0])
        # Unequal mixture at the near outlets. Keep the earlier NE
        # start ahead of the SE one without moving any simulated parcel.
        sides=nt.nodes.new('ShaderNodeMapRange')
        sides.location=heat.location+Vector((220,-120))
        sides.label='Across the well • SE to NE'
        sides.interpolation_type='SMOOTHSTEP'
        y=next(n for n in nt.nodes if n.type=='SEPXYZ' and n.name=='Separate XYZ').outputs[1]
        nt.links.new(y,sides.inputs[0])
        for i,v in enumerate((-2.9,3.7,.255,1.16),1): sides.inputs[i].default_value=v
        _multiply(nt,emit.inputs['Strength'],sides.outputs[0])
        # Along the early jets the fuel-rich sheath cools the first
        # metre below the rims. Preserve the falling hot fronts.
        collar=nt.nodes.new('ShaderNodeMapRange')
        collar.label='Film below lip'
        collar.location=heat.location+Vector((0,-350))
        nt.links.new(y.node.outputs[2],collar.inputs[0])
        collar.interpolation_type='SMOOTHSTEP'
        for i,v in enumerate((-.18,-1.96,.27,1.),1):
            collar.inputs[i].default_value=v
        _multiply(nt,emit.inputs['Strength'],collar.outputs[0])
        absorb=next(n for n in nt.nodes if n.type=='VOLUME_ABSORPTION')
        absorb.inputs[0].default_value=(.116,.068,.035,1.)


def _spray():
    # The lens is within a metre of the impact on the east shoulder.
    # Resolve small drops and leave larger masses to the deflector VDB.
    layer=bpy.data.collections.get('LIFE')
    for ob in layer.objects if layer else ():
        if ob.type=='MESH' and ob.data.name.startswith('LIFE_Bead_'):
            for fc in craft.curves(ob):
                if fc.data_path=='scale':
                    _scale(fc,lambda f: .33 if fc.array_index==2 else .24)
    mat=bpy.data.materials.get('CHANNEL_S2.deflector')
    if mat:
        nt=mat.node_tree
        fog=next(n for n in nt.nodes if n.type=='PRINCIPLED_VOLUME')
        clumps=next(n for n in nt.nodes if n.type=='MAP_RANGE' and abs(n.inputs[1].default_value-.315)<.001)
        clumps.inputs[1].default_value=.21
        clumps.inputs[3].default_value=.32
        clumps.inputs[4].default_value=3.14
        fog.inputs['Anisotropy'].default_value=.47
    # Keep the step well under the resolved width of the crossing streams.
    for ob in bpy.data.objects:
        if ob.type!='VOLUME': continue
        if ob.name.startswith('CHANNEL_S2_deflector.'): ob.data.render.step_size=.258
        if ob.name.startswith('JETS_S2.'): ob.data.render.step_size=.232


def _fine_splash():
    """Atomised fraction of the three glancing strikes on the wedge.
    Integrate at 140 Hz. One deforming mesh stores the small, short-lived
    drops, with positions at each exposure and both editing handles.
    """
    import numpy as np
    mat=bpy.data.materials.get('LIFE_Ridge water')
    if mat is None: return
    rng=np.random.default_rng(110706)
    # East lip strikes, then the windward and lee returns closer to axis.
    fields=[]
    for start,x,y,v,count in (
        (-6.59,7.24,-.23,(1.05,-1.45,4.1),360),
        (-5.64,7.04,.03,(1.5,1.29,4.67),394),
        (-5.56,7.25,-.17,(1.47,-2.06,4.42),286),
        (-5.46,7.26,-.18,(2.31,-2.15,5.14),206),
        (-4.737,7.34,-.20,(.81,-1.93,5.34),402),
        (-6.82,6.78,-.18,(-1.,-2.06,5.23),218),
        (-6.17,5.41,.14,(.7,1.22,5.9),157),
        (-5.87,6.89,-.15,(-.46,-1.78,5.07),228),
        (-5.21,5.24,.24,(.13,2.34,5.94),170),
        (-4.44,6.86,-.24,(-.35,-2.08,4.55),183)):
        # Coherent fingers separate into families of satellites.
        groups=rng.integers(0,17,count)
        birth=start+rng.uniform(-.016,.281,17)[groups]+rng.normal(0,.034,count)
        a=x+rng.normal(0,.127,count)
        b=y+rng.normal(0,.091,count)
        z=base.GRADE+np.interp(abs(b),*zip(*base.WEDGE_PROFILE))+.015
        d=.00071+.00128*rng.random(count)**.95
        kick=rng.normal(0,(.55,.67,.81),(17,3))[groups]+rng.normal(0,.48,(count,3))
        fields.append(np.column_stack((birth,a,b,z,d,kick+np.array(v))))
    drops=np.concatenate(fields)
    birth,pos,d,vel=drops[:,0],drops[:,1:4].copy(),drops[:,4],drops[:,5:8].copy()
    count=len(drops)
    # Relative air drag and gravitational return to sloping refractory.
    terminal=(2.18+2020*d)[:,None]
    lifetime=rng.uniform(.46,.89,count)
    dead=np.zeros(count,bool)
    size=(d*.5)[:,None]
    # Inscribed octahedra with smooth normals, stretched on velocity.
    tri=[(a,b,4) for a,b in ((0,2),(2,1),(1,3),(3,0))]
    tri += [(b,a,5) for a,b,c in tri]
    faces=(np.arange(count)[:,None,None]*6+np.array(tri)).reshape(-1,3)
    start,end=-8,97
    me=bpy.data.meshes.new('S2_Fine spray')
    ob=bpy.data.objects.new(me.name,me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    up=np.array([0.,0.,1.])
    def unit(vec):
        return vec/np.maximum(1e-7,np.linalg.norm(vec,axis=1,keepdims=True))
    t=base.T(start)-.86
    for f in range(start,end+1):
        now=base.T(f)
        while t<now-1.e-8:
            dt=min(.25/base.RATE,now-t)
            t+=dt
            h=np.clip(t-birth,0,dt)[:,None]
            down=s._ease((t+4.31)/.44)
            flow=np.array(base.WIND)*.33-up*down*4.7
            rel=flow-vel
            acc=9.81*(rel*np.linalg.norm(rel,axis=1,keepdims=True)/terminal**2-up)
            pos+=h*(vel+.5*h*acc)
            vel+=h*acc
            z=base.GRADE+np.interp(abs(pos[:,1]),*zip(*base.WEDGE_PROFILE))
            dead|=((pos[:,2]<z)&(abs(pos[:,0])<7.6))|(pos[:,0]>8.84)
        age=now-birth
        scale=np.clip(np.minimum(age,lifetime-age)*base.RATE,0,1)
        scale[dead]=0
        r=scale[:,None]*size
        axis=unit(vel)
        a=unit(np.cross(axis,up))*r
        b=np.cross(axis,a)
        c=axis*r*(1.+.093*np.linalg.norm(vel,axis=1,keepdims=True))
        verts=(pos[:,None,:]+np.stack((a,-a,b,-b,c,-c),axis=1)).astype('f').reshape(-1,3)
        if f==start:
            me.from_pydata(verts.tolist(),[],faces.tolist())
            me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
        key=ob.shape_key_add(name='S2_Impact %d'%f,from_mix=False)
        keys=me.shape_keys
        keys.use_relative=False
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',verts.ravel())
    for f,k in ((start,0),(end,-1)):
        keys.eval_time=keys.key_blocks[k].frame
        keys.keyframe_insert('eval_time',frame=f)
    for fc in craft.curves(keys):
        for point in fc.keyframe_points: point.interpolation='LINEAR'


def _injectors():
    # Direct return from the innermost baffles. Shared sleeves stay
    # instanced. Only a face looking straight into a bore sees these.
    seen=set()
    for i,bell in base.BELLS.items():
        for ob in bell.children:
            if ob.get('shared_name','').split('.')[1:2]!=['Injector']: continue
            for f,t in base.samples(-8,97):
                ob['S2_head']=_power(t,i-1)*84.
                ob.keyframe_insert(data_path='["S2_head"]',frame=f)
            if ob.data in seen: continue
            seen.add(ob.data)
            for j,source in enumerate(list(ob.data.materials)):
                m=source.copy()
                m.name='S2_Head '+source.name
                m.cycles.emission_sampling='NONE'
                ob.data.materials[j]=m
                nt=m.node_tree
                p=nt.nodes.get('Principled BSDF')
                a=nt.nodes.new('ShaderNodeAttribute')
                a.attribute_type='OBJECT'
                a.attribute_name='S2_head'
                # The first splash of light falls off across the baffles.
                # Keep their recesses, taper the field across the throat
                # and keep the illuminated face joined to the tube wall.
                a.location=(-1360,-1560)
                point=nt.nodes.new('ShaderNodeTexCoord')
                point.location=(-2050,-1200)
                dist=nt.nodes.new('ShaderNodeVectorMath')
                dist.location=(-1810,-1190)
                dist.operation='DISTANCE'
                dist.inputs[1].default_value=(-.046,.023,-.32)
                nt.links.new(point.outputs['Object'],dist.inputs[0])
                cone=nt.nodes.new('ShaderNodeMapRange')
                cone.location=(-1580,-1160)
                cone.interpolation_type='SMOOTHSTEP'
                profile=(0.,.391,6.8 if j!=1 else 5.2,.35)
                for k,w in enumerate(profile,1): cone.inputs[k].default_value=w
                nt.links.new(dist.outputs['Value'],cone.inputs[0])
                amount=nt.nodes.new('ShaderNodeMath')
                amount.operation='MULTIPLY'
                amount.location=(-1110,-1380)
                nt.links.new(a.outputs['Fac'],amount.inputs[0])
                nt.links.new(cone.outputs[0],amount.inputs[1])
                gain=amount.outputs[0]
                g=nt.nodes.new('ShaderNodeMapRange')
                g.location=(-422,-1440)
                g.inputs[2].default_value=3.1
                nt.links.new(gain,g.inputs[0])
                warmth=nt.nodes.new('ShaderNodeMixRGB')
                warmth.location=(-215,-1350)
                warmth.inputs[1].default_value=(1.,.101,.003,1.)
                warmth.inputs[2].default_value=(1.,.49,.09,1.)
                nt.links.new(g.outputs[0],warmth.inputs[0])
                nt.links.new(warmth.outputs[0],p.inputs['Emission Color'])
                nt.links.new(gain,p.inputs['Emission Strength'])


def _power(t,i):
    age=t-base.START[i]
    if i==4:
        a=.35*s._ease((age-.018)/1.28)**1.55
    else:
        a=(.18,.093,.41,.061)[i]*s._ease((age-.585)/.92)**2
    return a*(1.-s._ease((t-base.GLOW[i]-.04)/.32))


def _return_light():
    """Short-path return on the fluted liner. Use the same annular
    transport model as the jets, extending the feed history back to
    start. A hot patch crosses successive courses on its way to the lip.
    Nothing outside the existing engine surfaces or flows is added.
    """
    import numpy as np
    from region_jets_film import annulus, ROWS, SPOKES
    mat=bpy.data.materials.get('BELLS_Smoked liner')
    if not mat: return
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    mat.cycles.emission_sampling='NONE'
    first,last=base.T(-8)-.32,base.T(97)+.12
    ts=np.linspace(first,last,ROWS)
    flux=[]
    for i in range(5):
        history=annulus(i,ts)
        # The broad glow of the hot film and narrower returns between
        # neighbouring feeds. Smooth the incident field over a few tubes.
        def field(a,radius):
            k=2*np.pi*np.fft.rfftfreq(SPOKES)
            return np.fft.irfft(np.fft.rfft(a,axis=1)*np.exp(-.5*(radius*k)**2),axis=1)
        q=history[:,:,0]-.5
        g=field(q,2.2)+.42*field(q,15.)
        history[:,:,0]=np.clip(.46+1.34*g,0.,1.)
        history[:,:,1]=np.clip(.49+field(history[:,:,1]-.5,4.),0.,1.)
        flux.append(history)
        for ob in base.BELLS[i+1].children:
            if ob.type!='MESH' or not ob.data.materials or ob.data.materials[0]!=mat: continue
            ob['S2_feed']=float(i)
            for f,t in base.samples(-8,97):
                ob['S2_flux']=_power(t,i)
                ob.keyframe_insert(data_path='["S2_flux"]',frame=f)
    atlas=bpy.data.images.new('S2_Annular irradiance',SPOKES,ROWS*5,alpha=False,is_data=True)
    atlas.colorspace_settings.name='Non-Color'
    atlas.pixels.foreach_set(np.concatenate(flux).ravel())
    atlas.update()
    atlas.pack()
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x*202-2800,y*217-2110)
        return n
    def val(sock,v):
        if hasattr(v,'is_output'): nt.links.new(v,sock)
        else: sock.default_value=v
    def math(op,x,y,*args):
        n=node('Math',x,y)
        n.operation=op
        for sock,v in zip(n.inputs,args): val(sock,v)
        return n.outputs[0]
    def part(tag,x,y):
        a=node('Attribute',x,y)
        a.attribute_type='OBJECT'
        a.attribute_name='S2_'+tag
        return a.outputs['Fac']
    tc=node('TexCoord',0,0)
    sep=node('SeparateXYZ',1,0)
    val(sep.inputs[0],tc.outputs['Object'])
    x,y,z=sep.outputs
    arc=math('ARCTAN2',2,0,y,x)
    u=math('MULTIPLY_ADD',3,0,arc,1./6.283185,.5)
    now=node('Value',1,-2).outputs[0]
    for f in (-8,97):
        now.default_value=(base.T(f)-first-.262)/(last-first)
        now.keyframe_insert('default_value',frame=f)
    for fc in craft.curves(nt):
        if fc.data_path==now.path_from_id('default_value'):
            for p in fc.keyframe_points: p.interpolation='LINEAR'
    lag=math('MULTIPLY_ADD',2,-1,z,.063/(last-first),now)
    v=math('MULTIPLY',4,-1,math('ADD',3,-1,lag,part('feed',2,-2)),.2)
    uv=node('CombineXYZ',5,0)
    val(uv.inputs[0],u)
    val(uv.inputs[1],v)
    sample=node('TexImage',6,0)
    sample.image=atlas
    val(sample.inputs[0],uv.outputs[0])
    samples=node('SeparateXYZ',7.6,0)
    val(samples.inputs[0],sample.outputs[0])
    hot,width,_=samples.outputs
    broad=math('MULTIPLY_ADD',8.7,0,width,1.01,z)
    entrained=math('MULTIPLY_ADD',9.7,0,hot,1.32,broad)
    level=math('MULTIPLY_ADD',10.7,0,entrained,1.94,-6.31)
    raw=math('EXPONENT',11.7,0,level)
    power=math('MULTIPLY',12.7,0,raw,part('flux',11.5,-1))
    level=math('MINIMUM',13.7,0,power,19.)
    warmth=node('MixRGB',13.7,-1)
    val(warmth.inputs[0],math('MULTIPLY',12.7,-1,level,.25))
    warmth.inputs[1].default_value=(1.,.10,.006,1.)
    warmth.inputs[2].default_value=(1.,.41,.071,1.)
    val(bs.inputs['Emission Strength'],level)
    val(bs.inputs['Emission Color'],warmth.outputs[0])


def apply():
    scene=bpy.context.scene
    cam=scene.camera
    _mount(cam)
    s.pad_shiver(cam,104,base.T(-7),site='deck',first_frame=-7,slow=base.SLOW,seed=5067)
    _light(scene)
    _kindle()
    _handles()
    _well()
    _spray()
    _fine_splash()
    _return_light()
    _injectors()
    n=scene.cycles.samples
    filmlook.quality(scene,'medium',threshold=.045)
    scene.cycles.adaptive_min_samples=24
    scene.cycles.glossy_bounces=3
    scene.cycles.samples=n
    scene.cycles.volume_bounces=max(scene.cycles.volume_bounces,8)
    filmlook.motion_blur(scene,shutter=.45)
    scene.frame_set(1)
