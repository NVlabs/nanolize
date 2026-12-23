"""The first clearance between the east shoe and its two dies."""
import bpy
from mathutils import Vector
import base
import filmlook
import shared as s

def camera(sc,loc,target,mm,stop):
    # Neither a focus pull nor a pan on this engineering camera. The
    # left lip of the shoe climbs out of frame past the fixed dies.
    cam=sc.camera
    cam.animation_data_clear()
    dat=cam.data
    dat.animation_data_clear()
    cam.rotation_mode='XYZ'
    cam.delta_rotation_euler=(0.,0.,0.)
    cam.location=loc
    axis=(Vector(target)-Vector(loc)).normalized()
    cam.rotation_euler=axis.to_track_quat('-Z','Y').to_euler()
    dat.lens=mm
    dat.sensor_fit='HORIZONTAL'
    dat.sensor_width=36.
    dat.dof.focus_object=None
    dat.dof.focus_distance=(Vector((5.24,-.065,5.92))-Vector(loc)).dot(axis)
    print('SIX lens',filmlook.dof(cam,'close',fstop=stop))
    first=-7
    shake=s.pad_shiver(cam,104,base.T(first),slow=base.SLOW,site='deck',seed=5065,first_frame=first)
    print('SIX',shake['say'])
    sc.frame_set(1)

def apply():
    sc=bpy.context.scene
    camera(sc,(7.755,-3.114,6.156),(5.413,0.,6.014),55.,4.)
    light(sc)
    handles()
    flakes(sc)
    fracture()
    runoff()
    collar()
    sc.frame_set(1)

def trace(sc,name,p,q,colour,watts,size,reach,receiver='HOLD'):
    objname='S6_'+name
    light=bpy.data.lights.new(objname,'AREA')
    ob=bpy.data.objects.new(objname,light)
    sc.collection.objects.link(ob)
    ob.location=p
    ob.rotation_euler=(Vector(q)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    light.shape='RECTANGLE'
    light.size,light.size_y=size
    light.energy=watts
    light.color=colour
    light.cycles.max_bounces=1
    light.use_custom_distance=True
    light.cutoff_distance=reach
    hold=bpy.data.collections.get(receiver) if receiver else None
    if hold is not None:
        ob.light_linking.receiver_collection=hold
    if not name.startswith('Skylight'):
        # Small independent variations in hot reflections on opposite
        # sides. The sun and the magazine exposure stay fixed.
        import craft
        craft.flicker(ob,amount=.49,frames_per_change=2.6,
                      seed=693 if name=='Liner' else 710)
    return light

def light(sc):
    # The steel sees the slot underneath the fairing. Limit the angle
    # of its return to the clamp to keep a hot spot off the skirt.
    import look
    for name,scale in (('BASE_LAMP_Sun',.38),('LOOK_D fairing',.23),('LOOK_SE liner',.85)):
        ob=bpy.data.objects.get(name)
        if ob and ob.type=='LIGHT':
            look._scale(ob.data,'energy',scale)
    sc.view_settings.exposure=-.38
    trace(sc,'Liner',(5.194,-.812,5.77),(5.22,.04,5.83),(1.,.298,.038),21.,(.174,.156),1.35)
    trace(sc,'Skylight',(5.92,-1.22,7.29),(5.24,-.22,6.10),(.39,.647,1.),52.,(.81,.61),2.61)

    trace(sc,'Hood',(5.53,.54,5.833),(5.215,.18,5.84),(1.,.42,.106),13.,(.194,.18),1.12)
    # Aperture between the conical seats. A grazing return from the heel
    # reaches the turned surfaces as soon as they come clear of the land.
    heel=trace(sc,'Throat reflection',(5.146,.121,5.792),(5.076,.16,5.843),
          (1.,.31,.033),14.,(.208,.053),.355,None)
    trace(sc,'Skylight fairing',(6.82,1.10,7.31),(4.86,2.14,5.97),
          (.38,.626,1.),73.,(1.5,1.94),4.1,'STACK')
    import craft
    # The flat of the shoe only reflects down into the seat while close.
    # Bake the flutter into the changing intensity to let it fall to zero
    # without an additive noise modifier surviving the last reflection.
    curve=craft.curves(heel)[0]
    values=[(f,curve.evaluate(f)*(1.-s._ease((s.rise(t)-.214)/.205)))
            for f,t in base.samples(-8,97)]
    for modifier in list(curve.modifiers):
        curve.modifiers.remove(modifier)
    for f,value in values:
        heel.energy=value
        heel.keyframe_insert('energy',frame=f)
    # The angle seen by the bottom edge of the fairing changes rapidly.
    # The throat comes into view on the far side of the stationary steel.
    for name,lo,hi,seed in [('Throat',1.62,7.8,47),('SE liner',1.20,2.81,81)]:
        lamp=bpy.data.objects.get('LOOK_'+name)
        if not lamp: continue
        curve=next(fc for fc in craft.curves(lamp.data) if fc.data_path=='energy')
        power=curve.evaluate(1)
        for f,t in base.samples(-8,97):
            a=max(0.,min(1.,s.rise(t)/1.50))
            lamp.data.energy=power*(lo+(hi-lo)*a*a*(3.-2.*a))
            lamp.data.keyframe_insert('energy',frame=f)
        craft._noise_mod(curve,power*.99,2.76,seed,depth=2)
    # A wider solid angle of glowing steel below the heat shield becomes
    # visible as the bell rises in the well. Concentrate this on the
    # inboard face, preserving the bright cool reflection on the other side.
    bounce=trace(sc,'Refractory',(4.55,-.46,3.62),(3.88,1.06,5.37),
                 (1.,.264,.024),18.,(1.79,.57),4.66,None)
    for f,t in base.samples(-8,97):
        rise=min(1.,max(0.,(s.rise(t)-.15)/1.53))
        bounce.energy=19.+685.*rise**1.6
        bounce.keyframe_insert('energy',frame=f)
    if sc.node_tree:
        glare=sc.node_tree.nodes.get('LOOK_Print.Veil')
        if glare:
            for n,v in [('Threshold',1.23),('Size',.43),('Strength',.42)]:
                glare.inputs[n].default_value=v
    # Leave three specular hits for the socket and wet metal. The
    # second diffuse return is already represented in the liner lights.
    sc.cycles.diffuse_bounces=1
    sc.cycles.glossy_bounces=3


def handles():
    # Continue the same profile on both sides of the cut. Only the vehicle
    # still moves at the tail, and the four seats remain completely locked
    # in the head handle. Leave all the release keys exactly where they are.
    import craft
    vehicle=getattr(base,'STACK',None) or bpy.data.objects.get('STACK_SV.Stack')
    if vehicle:
        for f in range(base.N+3,base.N+10):
            s.set_stack(vehicle,base.T(f),frame=f)
    # Keep the late pieces flying past the gate. Their physical tracks
    # outlive the stock .51-frame shutter guard on their scale curves.
    for ob in bpy.data.objects:
        if not ob.name.startswith('LIFE_') or 'release_T' not in ob:
            continue
        fs=craft.curves(ob)
        z=next((fc for fc in fs if fc.data_path=='location' and fc.array_index==2),None)
        if not z or len(z.keyframe_points)<2: continue
        a=base.frame_at(ob['release_T'])
        b=z.keyframe_points[-1].co.x
        if 'tank' in ob and b>89: b=97.
        for fc in fs:
            if fc.data_path=='location' and 'tank' in ob:
                fc.extrapolation='LINEAR'
            if fc.data_path!='scale' or len(fc.keyframe_points)<4: continue
            pts=fc.keyframe_points
            if a<-.5 and pts[1].co.y>0 and abs(pts[1].co.x-.49)<.01:
                pts[0].co.x=max(a,-8.)
                pts[1].co.x=min(.49,pts[0].co.x+1.)
            if b>89. and pts[-2].co.y>0 and abs(pts[-2].co.x-88.51)<.01:
                pts[-1].co.x=min(b,97.)
                pts[-2].co.x=max(88.51,pts[-1].co.x-.75)
            fc.update()


def flakes(sc):
    # A few splinters well in front of the dark mast, with a smaller group
    # crossing the lower skirt as the vehicle gets clear. Link the set's
    # ice, integrate with its quadratic drag and rotating projected area.
    import random
    from mathutils import Quaternion
    import region_life as ice
    pieces=[o.data for o in bpy.data.objects
            if o.name.startswith('LIFE_Disconnect') and o.type=='MESH']
    if not pieces: return
    class Chips:
        def key(self,name,k,path,on,off,scale,snap):
            ob=bpy.data.objects.new('S6_'+name,pieces[k])
            sc.collection.objects.link(ob)
            ob.rotation_mode='QUATERNION'
            ob['release_T']=on
            s._ice_keys(ob,path,off,-7,96,base.RATE,base.T(-7),scale)

    bank=Chips()
    r=random.Random(295)
    for f,x,y,w,n in [(1.25,6.69,-.79,.026,6),(12,5.715,-1.37,.032,4),
                      (43.6,6.55,-.89,.023,5),(64,6.46,-.75,.059,8),
                      (74.6,5.97,-1.24,.029,4)]:
        for j in range(n):
            p=Vector((x,y,6.06))
            if j: p+=Vector((r.gauss(0,.077),r.gauss(0,.062),r.gauss(0,.43)))
            v=Vector((r.gauss(.22,.27),r.gauss(.23,.31),r.uniform(-24.,-16.)))
            size=w*(r.uniform(.17,.61) if j else 1)
            spin=Vector([r.uniform(-21,21) for k in range(3)])
            q=Quaternion(Vector([r.uniform(-1,1) for k in range(3)]),r.uniform(0,6.28))
            ice._moving(bank,'Crumbs %02d.%02d'%(f,j),r.randrange(len(pieces)),
                        size,base.T(f),p,v,spin,q,22.,(-.8,.65,-14.),.19,
                        before=.16,stop=lambda p,t:p.z<2.83)

    # Other pieces sheared off the edges of the fast plates. They travel
    # in small bursts across the outer south face of the arm, with space
    # between flights. Keep the bearing visible as the pins first draw.
    for k,(f,x,y,w,n) in enumerate((
            (-5.6,6.72,-.87,.025,8),(1.1,6.82,-1.24,.064,13),
            (5.8,6.49,-.87,.031,9),(9.2,6.04,-1.61,.022,7),
            (15.2,6.32,-.86,.046,11),(18.,5.61,-1.29,.027,5),
            (23.5,6.76,-1.01,.025,6),(29.5,5.58,-1.19,.045,7),
            (35.,6.42,-.85,.038,14),(41.7,5.72,-1.18,.028,11),
            (44.25,6.654,-.982,.112,15),(44.55,6.8,-1.18,.041,14),
            (49.4,5.67,-1.41,.057,8),(56.4,6.24,-.91,.047,12),
            (59.3,6.82,-1.21,.067,7),(66.,5.56,-1.16,.035,11),
            (70.3,6.26,-1.06,.085,19),(73.8,6.11,-1.93,.027,6),
            (81.6,6.48,-.91,.062,12),(86.9,5.84,-1.39,.064,15),
            (88.,6.59,-.77,.046,10),(92.8,5.84,-1.04,.034,9),
            (96.,6.69,-.97,.053,11),
            (43.85,5.81,-1.49,.036,10),(76.9,6.55,-.86,.056,12),
            (77.86,6.11,-1.26,.038,8),(89.1,6.13,-.8,.047,15))):
        for j in range(n):
            p=Vector((x,y,6.04))
            if j:
                p+=Vector((r.gauss(.01,.105),r.gauss(-.02,.11),r.gauss(.31,.52)))
            v=Vector((r.gauss(.38,.61),r.gauss(.44,.68),r.uniform(-28.,-18.)))
            frag=w*1.045 if not j else w*(.105+.70*r.random()**2.3)
            q=Quaternion(ice._unit(r),r.uniform(0,6.28))
            spin=ice._unit(r)*r.uniform(11,38)
            if not j and k in (1,10,16,19):
                q=ice.Euler((-.48,.66 if k==10 else -.73,.29)).to_quaternion()
            ice._moving(bank,'Sheared %02d.%02d'%(k,j),r.randrange(len(pieces)),
                        frag,base.T(f),p,v,spin,q,r.uniform(16.,27.),
                        (-.8,.65,-14.),.25,before=.23,stop=lambda p,t:p.z<2.83)

def fracture():
    # A thin core of ice between opaque islands of powder. Leave the
    # original bend, chips and spalled patches on each meshed plate.
    for surface,weight,rough in (('Granular frost',.45,.36),('Fresh break',.56,.22),
                                 ('Sodden rime',.52,.26),('Spalled powder',.15,.55)):
        m=bpy.data.materials.get('LIFE_'+surface)
        if not m:continue
        nt=m.node_tree
        p=nt.nodes['Principled BSDF']
        p.inputs['Transmission Weight'].default_value=weight
        r=p.inputs['Roughness']
        if r.is_linked:
            limits=r.links[0].from_node
            limits.inputs['To Min'].default_value=rough-.11
            limits.inputs['To Max'].default_value=rough+.11
        for n in nt.nodes:
            if n.type=='BUMP':n.inputs['Strength'].default_value*=.55
        if surface=='Granular frost':
            scatter=nt.nodes.new('ShaderNodeBsdfTranslucent')
            scatter.location=(130,-540)
            scatter.inputs[0].default_value=(.57,.815,.95,1.)
            mix=nt.nodes.new('ShaderNodeMixShader')
            mix.location=(460,150)
            mix.inputs[0].default_value=.19
            nt.links.new(p.outputs[0],mix.inputs[1])
            nt.links.new(scatter.outputs[0],mix.inputs[2])
            nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])

def runoff():
    # Develop the curved panels into mm coordinates. Runoff from higher up
    # has picked up chalk from the upper paint and dried along the edges.
    # This low on the warm fairing there's no continuous sheet of tank ice.
    import numpy as np
    from region_stack import Finish
    rng=np.random.default_rng(60211)
    N=1792
    marks=np.zeros((N,N,4),np.float32)
    marks[:,:,3]=1.
    def walk(length,step):
        xx=np.arange(0,length+step,step)
        return np.interp(np.arange(length),xx,rng.standard_normal(len(xx)))
    def track(centre,top,bottom,width,depth):
        a=max(0,int(bottom))
        b=min(N,int(top))
        if b<=a: return
        n=b-a
        h=np.arange(n)
        # Several little rivulets share the meander of a single wash.
        spine=centre+6.2*walk(n,181)+2.35*walk(n,37)+.63*walk(n,6)
        wet=np.clip(.65+.21*walk(n,51)+.17*walk(n,23)+.07*walk(n,4),.05,1.)
        for i in range(17):
            w=width if not i else rng.uniform(.59,5.2)
            start=0 if not i else rng.integers(0,max(1,int(.75*n)))
            end=n if not i else rng.integers(start+1,n+1)
            r=spine+rng.normal(0,width*.92 if i else .5)+1.61*walk(n,52)+.51*walk(n,5)
            rad=w*np.clip(1.+.16*walk(n,33)+.14*walk(n,8),.17,2.)
            gain=depth*(.49 if not i else rng.uniform(.25,.91))
            drips=gain*wet*np.clip((h-start)/max(3,w*1.95),0,1)*np.clip((end-h)/48,0,1)
            left=max(0,int(np.min(r)-3*w))
            right=min(N,int(np.max(r)+3*w+1))
            if left>=right:continue
            d=np.abs(np.arange(left,right)[None,:]-r[:,None])/rad[:,None]
            film=np.exp(-d*d)
            edge=np.exp(-14.*(d-.91)**2)
            marks[a:b,left:right,0]+=drips[:,None]*(.62*film+.9*edge)
            marks[a:b,left:right,1]+=drips[:,None]*film
            # Scraps left at turns and at the tips of the runs.
            for j in range(12):
                row=rng.integers(start,end)
                u=int(r[row]+rng.normal(0,w+2.5))
                v=row+a
                if 2<u<N-3 and 4<v<N-5:
                    marks[v-3:v+3,u-1:u+2,0]+=gain*rng.uniform(.17,.84)
    for args in ((201,1395,53,31,.65),(282,924,174,10,.40),
                 (612,1633,231,53,.47),(1092,1188,35,21,.77)):
        track(*args)
    marks[:,:,:2]*=rng.uniform(.55,1.49,(N,N,1)).astype('f')
    im=bpy.data.images.new('S6_Rain tracks after the wipe',width=N,height=N,alpha=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(marks,0,1).ravel())
    im.update()
    im.pack()
    for dark,label in ((True,'STACK_Formed cowling • black'),(False,'STACK_Pressed rib • white')):
        mat=bpy.data.materials.get(label)
        if not mat:continue
        g=Finish(mat)
        sep=g.node('SeparateXYZ',-1920,-5340)
        g.feed(sep.inputs[0],g.coords)
        x,y,z=sep.outputs
        if dark:
            r=g.math('SUBTRACT',x,s.SV_F1_RING)
            a=g.math('ARCTAN2',y,r,level=1)
            u=g.math('MULTIPLY_ADD',a,2050/N,3260/N,level=2)
        else:
            u=g.math('MULTIPLY_ADD',y,-1000/N,-60/N,level=1)
        coord=g.node('CombineXYZ',-1560,-5340)
        g.feed(coord.inputs[0],u)
        g.feed(coord.inputs[1],g.math('MULTIPLY_ADD',z,1000/N,-5450/N,level=3))
        tex=g.node('TexImage',-1350,-5340)
        tex.image=im
        tex.extension='CLIP'
        g.feed(tex.inputs[0],coord.outputs[0])
        chans=g.node('SeparateXYZ',-1020,-5340)
        g.feed(chans.inputs[0],tex.outputs[0])
        edge,water,_=chans.outputs
        colour=g.bs.inputs['Base Color']
        m=g.node('MixRGB',-187,-5060)
        g.feed(m.inputs[0],edge)
        g.feed(m.inputs[1],colour.links[0].from_socket)
        if dark:
            g.feed(m.inputs[2],(.131,.153,.168,1.))
        else:
            m.blend_type='MULTIPLY'
            g.feed(m.inputs[2],(.45,.51,.548,1.))
        g.feed(colour,m.outputs[0])
        g.rough(g.math('MULTIPLY',water,-.29,level=9))
        # Broken wet patches on the substrate, without extra bump nodes.
        coat=g.bs.inputs['Coat Weight']
        g.feed(coat,g.math('MULTIPLY_ADD',water,.42,coat.default_value,level=10))

def collar():
    # A crescent of used graphite grease about the near spanner flat. The
    # same coordinates continue out over the milled seat below the collar.
    from region_hold import Surface
    die=bpy.data.objects.get('HOLD_Draw die')
    bed=bpy.data.objects.get('HOLD_Die table')
    if not die or not bed: return
    for ob in (die,bed):
        for slot in ob.material_slots:
            if ob==die and slot.name not in ('HOLD_turned','HOLD_satin','HOLD_tool','HOLD_die seat'):
                continue
            mat=slot.material.copy()
            mat.name='S6_Wiped '+slot.name
            slot.material=mat
            u=Surface(mat)
            tc=u.add('TexCoord')
            tc.object=die
            p=tc.outputs['Object']
            uv=u.v('SUBTRACT',p,(.091,-.064,-.164))
            uv=u.v('MULTIPLY',uv,(12.,14.,19.))
            d=u.add('VectorMath',uv,op='LENGTH').outputs['Value']
            mottled=u.noise((36.,42.,39.),4.,p)
            edge=u.m('MULTIPLY_ADD',mottled,1.67,d)
            u.coat(u.ramp(edge,2.36,1.68,0.,.78),'513322',.24,.33)
            mask=u.ramp(edge,1.92,1.74,0.,.94)
            u.coat(mask,'1C1410',.154,.24)
    # Axial scores cut through the dark phosphate at the two pin ends.
    # Use the original grain's object coordinates so the scores travel
    # with the pin during drawing. The contact dimensions stay untouched.
    pin=bpy.data.materials.get('HOLD_pin')
    if pin:
        u=Surface(pin)
        z=u.add('SeparateXYZ',u.xyz).outputs[2]
        scratch=u.noise((165.,165.,10.),2.4)
        grip=u.noise((51.,51.,15.),2.)
        tip=u.ramp(u.m('MULTIPLY_ADD',grip,.063,z),-.042,-.093)
        u.coat(u.m('MULTIPLY',tip,u.ramp(scratch,.445,.274,0.,.87)),'392D24',.345)
        u.coat(u.m('MULTIPLY',tip,u.ramp(scratch,.58,.697,0.,.78)),'E1E6E5',.173)
