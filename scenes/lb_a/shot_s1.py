"""Still open | The corner. Already rolling as we pass the front wheel."""
import sys
import math
import bpy
from mathutils import Vector

import filmlook

ENTRY = (-1.075, -7.45, .744)
EXIT = (-.18, -7.33, .713)
LOOK_IN = (.40, 0., 1.537)
LOOK_OUT = (.71, 0., 1.582)
PRIME = 19.4

def _dolly(cam):
    data = cam.data
    for ob in (cam, data):
        ob.animation_data_clear()
    data.lens = PRIME
    data.dof.focus_object = None
    data.dof.focus_distance = 6.65
    data.dof.aperture_blades = 8
    filmlook.dof(cam, 'wide', 4.5)
    # A shallow diagonal rail and a continuous small counter-pan. Keep
    # speed through both cuts, bleeding a little off after the wheel.
    for frame in [-2] + list(range(1,121,3)) + [120,123]:
        t = (frame-1)/119.
        u = t + .145*t*(1-t)
        cam.location = Vector(ENTRY).lerp(Vector(EXIT),u)
        at = Vector(LOOK_IN).lerp(Vector(LOOK_OUT),u)
        cam.rotation_euler = (at-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.keyframe_insert('location',frame=frame)
        cam.keyframe_insert('rotation_euler',frame=frame)
    for curve in cam.animation_data.action.fcurves:
        for k in curve.keyframe_points:
            k.interpolation = 'LINEAR'
        if curve.data_path=='rotation_euler' and curve.array_index in (0,2):
            pitch = curve.array_index==0
            drift = curve.modifiers.new('NOISE')
            drift.strength = .0013 if pitch else .00094
            drift.scale = 36 if pitch else 51
            drift.depth = 1
            drift.phase = 127.34 if pitch else 28.2


def _strip(name,pos,aim,size,watts,rgb,spread,packages):
    """Soft raking light, flagged off the rest of the set."""
    mask = bpy.data.collections.new('S1_flags '+name)
    for package in packages:
        collection = bpy.data.collections.get(package)
        if collection:
            mask.children.link(collection)
    if not mask.children:
        bpy.data.collections.remove(mask)
        return None
    light = bpy.data.lights.new('S1_'+name,'AREA')
    light.shape='RECTANGLE'
    light.size, light.size_y = size
    light.spread = math.radians(spread)
    light.energy,light.color = watts,rgb
    light.cycles.max_bounces = 1
    ob = bpy.data.objects.new(light.name,light)
    ob.location = pos
    ob.rotation_euler = (Vector(aim)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    bpy.context.scene.collection.objects.link(ob)
    ob.light_linking.receiver_collection = mask
    return ob

def _light(sc):
    sc.view_settings.exposure += .30
    sc.world.mist_settings.depth = 23.0
    # Return a little of each practical into the dark end of its pool.
    for label,factor in (('West return',1.6), ('East return',1.17),
                         ('West window',1.46),('Lane sky',2.16),
                         ('Steam edge',1.23), ('Reflected pendant',1.94),
                         ('TV across lane',1.66), ('Nickel line',1.2),
                         ('Bounce off flags',1.63), ('Enamel sky',1.32),
                         ('Opposite transom',1.16),('Tin bounce',1.38)):
        ob=bpy.data.objects.get('LOOK_'+label)
        if ob and ob.type=='LIGHT':
            ob.data.exposure += math.log2(factor)
    for label,factor in (('West', 1.38), ('East', 1.33)):
        ob=bpy.data.objects.get('STALL_LAMP_'+label+'_LAMP_filament')
        if ob and ob.type=='LIGHT':
            ob.data.exposure += math.log2(factor)
    # TV light and its reflected patch on the facing buildings follow the
    # programme changes in the glazing. Preserve the set's original timing.
    for name,low,high in (('UPPER_LAMP_TV',.88,2.32),('LOOK_TV across lane',.81,1.25)):
        ob=bpy.data.objects.get(name)
        if not ob or ob.type!='LIGHT': continue
        ld=ob.data
        if not ld.animation_data or not ld.animation_data.action: continue
        fc=next((f for f in ld.animation_data.action.fcurves if f.data_path=='energy'),None)
        if not fc: continue
        keys=[tuple(k.co) for k in fc.keyframe_points]
        if len(keys)<2: continue
        lo=min(v for t,v in keys)
        span=max(v for t,v in keys)-lo
        if not span: continue
        base=ld.exposure
        for frame,v in keys:
            ld.exposure=base+math.log2(low+(high-low)*(v-lo)/span)
            ld.keyframe_insert('exposure',frame=frame)
    # The slit along the alley skims the cart and the leaves.
    _strip('Lane rim',(2.48,4.68,2.92),(4.14,1.21,.75),(.52,1.8),
           31,(.65,.906,1.),99,('LANE','EAST'))
    # A high reflection of the warm window opposite reaches the jars and fern.
    _strip('Across the road',(4.16,-1.88,2.37),(5.98,-.20,1.03),(.44,.84),
           9.2,(1.,.515,.226),74,('EAST','ROAD'))
    # The red board in broken water between the stools and wheel.
    reflected=_strip('Seal return',(-1.44,-1.06,1.28),(-1.44,-4.78,0.),(.23,1.61),
                     0.72,(1.,.098,.036),99,('ROAD','LIFE'))
    if reflected:
        reflected.data.shape='ELLIPSE'
    # Light returned by a window across the street. Find the wet edges in the basket.
    _strip('Rim of basket',(.06,-4.72,1.97),(-1.48,-5.24,.63),(.37,1.24),
           8.3,(1.,.771,.573),98,('BIKE',))
    # The tube and gold bulb read much smaller in this lens.
    _strip('Back shelf',(-1.09,-.36,1.93),(-1.32,1.77,1.54),(.47,.54),
           6.9,(1.,.56,.245),92,('KITCHEN','FIRE','PASS'))

def _gutter():
    # Let the curled tips catch the light over the lip of the channel.
    for obj in bpy.data.objects:
        if obj.name.startswith('ROAD_Drifting leaf') and obj.type=='MESH':
            obj.delta_scale=(1.22,1.15,1.48)

def _rain():
    # Catch a little sky in the existing moving traces. Weight by height
    # so the slant shows up over the dark balcony but stays off the counter.
    for m in bpy.data.materials:
        if not m.name.startswith('LIFE_EMIT_') or not m.use_nodes: continue
        tag=m.name.lower()
        if 'drizzle' in tag: low,high = 1.10,1.88
        elif 'reflected sky' in tag: low,high = .51,.51
        elif 'stock ' in tag: low,high = 1.02,1.30
        else: continue
        nt=m.node_tree
        def node(kind,x,y):
            n=nt.nodes.new('ShaderNode'+kind)
            n.location=(x,y)
            return n
        if 'reflected sky' in tag:
            for n in nt.nodes:
                if n.type=='BSDF_PRINCIPLED':
                    n.inputs['Roughness'].default_value=.183
                if n.type=='MIX_SHADER' and not n.inputs[0].is_linked:
                    n.inputs[0].default_value=.29
        for emission in [n for n in nt.nodes if n.type=='EMISSION']:
            strength=emission.inputs['Strength']
            if not strength.is_linked: continue
            x,y=emission.location
            gain=node('Math',x-220,y-400)
            gain.operation='MULTIPLY'
            nt.links.new(strength.links[0].from_socket,gain.inputs[0])
            if high==low: gain.inputs[1].default_value=low
            else:
                pos=node('NewGeometry',x-850,y-710)
                sep=node('SeparateXYZ',x-640,y-710)
                ramp=node('MapRange',x-440,y-710)
                ramp.inputs['From Min'].default_value=.94
                ramp.inputs['From Max'].default_value=2.95 if 'drizzle' in tag else 1.98
                ramp.inputs['To Min'].default_value=low
                ramp.inputs['To Max'].default_value=high
                nt.links.new(pos.outputs['Position'],sep.inputs[0])
                nt.links.new(sep.outputs['Z'],ramp.inputs[0])
                nt.links.new(ramp.outputs[0],gain.inputs[1])
            signal=gain.outputs[0]
            if 'drizzle' in tag:
                glint=node('Attribute',x-420,y-1040)
                glint.attribute_name='S1_catch'
                bias=node('Math',x-190,y-1050)
                bias.operation='MULTIPLY'
                nt.links.new(signal,bias.inputs[0])
                nt.links.new(glint.outputs['Fac'],bias.inputs[1])
                signal=bias.outputs[0]
            nt.links.new(signal,strength)


# The other end of the windfall scattered along the gutter. One pliant
# branch of a Chinese banyan caught by the edge of the gate.
def _twig():
    import random
    from math import sin,cos,tau,pi,exp
    from mathutils import Euler
    import shared as sh
    rng=random.Random(1949)
    U=rng.uniform
    group=bpy.data.collections.new('S1_Banyan')
    bpy.context.scene.collection.children.link(group)
    zero=(0.,0.,0.)
    up=Vector((0,0,1))
    down=-up
    def surface(name,c,r,grain,depth,b,coat,var):
        return sh._mat('S1_'+name,'#'+c,r,0,grain,depth,wear='#'+b,coat=coat,var=var)
    bark=surface('Bark','514132',.49,39,.00064,'756B54',.24,.45)
    stipule=surface('Tips','86713A',.4,78,.00028,'40241A',.29,.43)
    blades=[surface('Laurel %d'%i,c,.354,39,.000128,b,.43,.48)
            for i,(c,b) in enumerate([('384622','273727'),('455B29','452D20'),('5E662D','643825'),
                                       ('334423','263417'),('627837','9E7439'),('775024','A6702B')])]
    ribs=surface('Rib','8B8B44',.43,33,.0002,'4B4D1B',.2,.42)
    for m in blades:
        nt=m.node_tree
        leaf=nt.nodes.get('Principled BSDF')
        thin=nt.nodes.new('ShaderNodeBsdfTranslucent')
        thin.location=(0,-570)
        nt.links.new(leaf.inputs['Base Color'].links[0].from_socket,thin.inputs['Color'])
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.location=(390,50)
        mix.inputs[0].default_value=.24
        nt.links.new(leaf.outputs[0],mix.inputs[1])
        nt.links.new(thin.outputs[0],mix.inputs[2])
        out=nt.nodes.get('Material Output')
        out.location=(650,50)
        nt.links.new(mix.outputs[0],out.inputs[0])
    # Reflective beads and a wet film over the waxy cuticle.
    water=sh._mat('S1_beads','#D7E3F3',.036)
    p=water.node_tree.nodes.get('Principled BSDF')
    p.inputs['IOR'].default_value=1.333
    p.inputs['Transmission Weight'].default_value=.965
    # Build tubes of varying thickness and small beads in local batches.
    def tube(v,f,pts,radii,segs):
        a=len(v)
        left=Vector((0,1,0))
        for i,(c,r) in enumerate(zip(pts,radii)):
            axis=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            side=axis.cross(left).normalized()
            left=side.cross(axis).normalized()
            for j in range(segs):
                t=tau*j/segs
                v.append(c+r*(cos(t)*left+sin(t)*side))
                if i:
                    k=a+(i-1)*segs+j
                    n=a+(i-1)*segs+(j+1)%segs
                    f.append((k,n,n+segs,k+segs))
        f.append(tuple(range(a+segs-1,a-1,-1)))
        f.append(tuple(range(len(v)-segs,len(v))))
    def bead(v,f,p,r,axis,aspect):
        pts=[p-axis*(r*aspect*cos(pi*t/6)) for t in range(7)]
        tube(v,f,pts,[r*max(.05,sin(pi*t/6)) for t in range(7)],8)
    def mesh(label,v,f,m,origin,parent):
        return sh._mesh('S1_'+label,v,f,m,origin,zero,parent,group,True)
    tracks={}
    def swing(o,amp,delay,phase):
        # Gust reaches each leaf with a small delay. The woody fork
        # responds to the long swell only, leaf stems recoil faster.
        def wind(frame):
            t=frame/24.-delay
            pulse=(.85*exp(-((t-.95)/.42)**2)+1.23*exp(-((t-3.48)/.51)**2)
                   +.43*exp(-((t-1.94)/.32)**2)+.23*sin(4*t+phase))
            flutter=sin(t*10.56+phase)+.41*cos(t*15.24-phase*.62)
            return Euler((amp*(.42*sin(t*4.41+phase)+.21*flutter),
                          -amp*(pulse+.122*flutter),amp*(.38*flutter+.2*sin(t*3.4+phase))))
        tracks[o]=wind
        for frame in range(-5,128,3):
            o.rotation_euler=wind(frame)
            o.keyframe_insert('rotation_euler',frame=frame)
        for curve in o.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'
    def world(o,p,fr):
        while o:
            p=o.location+tracks[o](fr).to_matrix()@p
            o=o.parent
        return p
    def shed(leaf,tip,frame):
        # The drop accumulates on the pointed leaf. On separation the
        # filmed bead inherits the horizontal velocity of the leaf tip.
        v,f=[],[]
        bead(v,f,Vector(zero),.00265,up,1.)
        drop=mesh('Runoff',v,f,water,zero,None)
        start=world(leaf,tip,frame)+down*.0048
        velocity=start-world(leaf,tip,frame-1)-down*.0048
        for k in range(-21,19):
            if k<=0:
                r=(k+21)/21.
                drop.location=world(leaf,tip,frame+k)+down*(.0048*r**3)
                drop.scale=(max(.001,r**.5),max(.001,r**.5),max(.001,r**1.39*(1.+.8*r**6)))
            else:
                t=k/24.
                drop.location=start+velocity*k+Vector((.17*t*t,.10*t*t,-.104*t-4.905*t*t))
                drop.scale=(.91,.91,1.+.09*cos(k*3.3)) if k<18 else (.001,)*3
            for field in ('location','scale'):
                drop.keyframe_insert(field,frame=frame+k)
    def blade(a,base,direction,length,index,new):
        phase=U(0,tau)
        roll=U(-1.22,1.22)
        d=direction.normalized()
        b=d.cross(up).normalized()
        n=b.cross(d).normalized()
        width=length*U(.167,.236)
        hook=length*U(.18,.41)
        arch=length*U(.034,.12)
        twist=U(-.73,.73)
        def surface(t,x):
            angle=roll+twist*(t-.45)
            across=cos(angle)*b+sin(angle)*n
            normal=cos(angle)*n-sin(angle)*b
            profile=max(.005,sin(pi*t)**(.64+.18*t)*(1+.19*cos(pi*t)))
            if phase<2.6 and x<-.75:
                x*=1-.28*exp(-((t-.25-.14*phase)/.035)**2)
            w=profile*width*(1-.10*sin(phase+t*7)+.032*sin(39*t+phase))
            # Adaxial ridge, curled margins and a downturned drip point.
            h=(.12*abs(x)**2-.23*abs(x)+.032*cos(t*46+phase)*x*x
               +.041*sin(t*39-2.4*abs(x))*abs(x))
            center=length*t*d+across*(.18*w*sin(phase+t*5)) + up*(arch*sin(pi*t)-hook*t**2.6)
            return center+w*(x*across+h*normal)
        v,f=[],[]
        for i in range(24):
            for j in range(9):
                v.append(surface(i/23,(j-4)/4))
                if i*j:
                    k=len(v)-1
                    f.append((k-10,k-1,k,k-9))
        m=blades[rng.choice([4,4,5,1] if new else [0,0,1,1,2,3])]
        o=mesh('Banyan',v,f,m,base,a)
        swing(o,U(.122,.245),U(.11,.36),phase)
        v,f=[],[]
        tube(v,f,[surface(j/18,0) for j in range(19)],
             [.00074*(1-.87*j/18) for j in range(19)],5)
        for sign in (-1,1):
            for j in range(5):
                t=.118+j*.124+U(-.029,.019)
                pts=[surface(t+.207*(k/5)**1.34,sign*.89*k/5) for k in range(6)]
                tube(v,f,pts,[.000168*(1-.81*k/5) for k in range(6)],3)
        mesh('Midrib',v,f,ribs,zero,o)
        v,f=[],[]
        for _ in range(rng.randint(2,7)):
            t=U(.2,.95)
            x=U(-.87,.87)
            normal=(surface(t,x+.01)-surface(t,x)).cross(surface(t+.005,x)-surface(t,x)).normalized()
            r=U(.00047,.00191)
            bead(v,f,surface(t,x),r,normal,.77)
        if index is not None:
            shed(o,surface(1,0),index)
        elif rng.random()<.67:
            bead(v,f,surface(1,0)-up*.00142,U(.001,.0024),up,1.19)
        mesh('Dew',v,f,water,zero,o)
    def shoot(path,thick,parent=None,count=0,phase=0,drop=None):
        v,f=[],[]
        pts=[Vector(pt) for pt in path]
        origin=pts[0]
        prev=Vector(zero)
        if parent:
            p=parent
            while p:
                prev+=p.location
                p=p.parent
        stem=[p-origin for p in pts]
        # Round the woody bends. Each node stays on the spline at its
        # authored joint so child branches remain attached throughout.
        rounded=[]
        for i in range(len(stem)-1):
            a,b=stem[i:i+2]
            ta=(b-stem[max(0,i-1)])*.39
            tb=(stem[min(i+2,len(stem)-1)]-a)*.39
            for t in (0.,.25,.5,.75):
                rounded.append(a.lerp(b,t*t*(3.-2*t))+ta*t*(1-t)**2-tb*t*t*(1-t))
        rounded.append(stem[-1])
        tube(v,f,rounded,[thick*(1-.86*i/(len(rounded)-1)) for i in range(len(rounded))],8)
        ob=mesh('Bough',v,f,bark if thick>.004 else stipule,origin-prev,parent)
        swing(ob,.067 if parent is None else .113,U(-.06,.13),phase)
        v,f=[],[]
        for j in range(count):
            t=(.24+.75*(j/count)**.81)*(len(pts)-1)
            k=int(t)
            h=int(t*4)
            q=rounded[h].lerp(rounded[h+1],4*t-h)
            d=(stem[k+1]-stem[k]).normalized()
            a=2.68*j+phase
            shoot_dir=(Vector((cos(a),sin(a),U(-.94,.58)))+d*.80).normalized()
            pos=q+shoot_dir*U(.009,.024)
            tube(v,f,[q,pos], [.00128,.0008],5)
            blade(ob,pos,shoot_dir,U(.082,.135),drop if j==count-1 else None,
                  j>count-3 and phase>2)
            if j%3==0:
                bead(v,f,q+shoot_dir*.006+Vector((0,.0034,0)),.0046,up,.95)
        if f: mesh('Petioles',v,f,stipule,zero,ob)
        return ob

    main=shoot([(1.82,-5.73,2.74),(1.71,-5.64,2.52),(1.585,-5.56,2.37),
                (1.40,-5.58,2.31),(1.28,-5.55,2.22)],.0128)
    shoot([(1.28,-5.55,2.22),(1.18,-5.51,2.17),(1.08,-5.51,2.11),
           (1.04,-5.53,2.03),(.946,-5.50,1.985)],.0049,main,10,1.2,37)
    shoot([(1.40,-5.58,2.31),(1.29,-5.43,2.27),(1.13,-5.32,2.20),
           (1.01,-5.31,2.15),(.971,-5.27,2.09)],.0046,main,9,3.5,86)
    shoot([(1.585,-5.56,2.37),(1.50,-5.62,2.235),(1.462,-5.66,2.16),
           (1.474,-5.65,2.06),(1.46,-5.57,1.95),(1.39,-5.57,1.88)],.0053,main,13,.3,96)
    shoot([(1.71,-5.64,2.52),(1.79,-5.55,2.37),(1.82,-5.52,2.25),
           (1.87,-5.50,2.13),(1.86,-5.51,1.96),(1.77,-5.52,1.84),
           (1.79,-5.53,1.74)],.0065,main,16,2.8,22)
    shoot([(1.585,-5.56,2.37),(1.52,-5.39,2.32),(1.48,-5.23,2.14),
           (1.44,-5.18,2.05)],.004,main,8,1.9)
    shoot([(1.40,-5.58,2.31),(1.39,-5.45,2.21),(1.31,-5.43,2.08),
           (1.26,-5.44,1.98),(1.29,-5.47,1.92)],.0037,main,10,3.3,62)
    shoot([(1.71,-5.64,2.52),(1.69,-5.39,2.24),(1.71,-5.34,2.20),
           (1.67,-5.32,2.0),(1.60,-5.31,1.88)],.0042,main,12,1.12)
    _strip('Leaves in rain',(1.77,-4.14,2.81),(1.27,-5.51,2.08),(.49,1.93),
           8.,(.92,1.,.85),113,('S1_Banyan',))


def _weather():
    # LIFE follows each rain trajectory all the way to an impact. Keep
    # those phases and velocities intact. Only a fraction of the shutter
    # catches a glint on each drop, even within a single shaft of light.
    import random
    rng=random.Random(1886)
    mesh=bpy.data.meshes.get('LIFE_slant')
    if mesh:
        catches=[]
        speeds=mesh.attributes['LIFE_speed'].data
        verts=mesh.vertices
        for i in range(0,len(verts),4):
            a,b,c,d=verts[i:i+4]
            foot=(a.co+b.co)*.5
            fall=(c.co+d.co)*.5-foot
            shutter=(.27+.73*rng.random()**1.22)/48
            length=speeds[i].value*7.2*shutter
            fall*=length/fall.z
            r=rng.random()
            half=Vector((.00030+.00053*r+.00054*r**10,0,0))
            a.co=foot-half
            b.co=foot+half
            c.co=foot+fall+half
            d.co=foot+fall-half
            catches.extend([(.41+1.27*rng.random()**1.7)*(.78+.46*r)]*4)
        mesh.attributes.new('S1_catch','FLOAT','POINT').data.foreach_set('value',catches)
        mesh.update()

    # Broaden the wave fronts in radial cross section, keeping the outer
    # boundary and impact times fixed. Attenuate height after animation,
    # leaving the existing two weaker inner crests and their fading masks.
    shaped=set()
    for ob in bpy.data.objects:
        if ob.type!='MESH': continue
        me=ob.data
        if me.name.startswith(('LIFE_capillary wave','LIFE_wash ')):
            ob.delta_scale.z=.40
            if me in shaped: continue
            shaped.add(me)
            for v in me.vertices:
                r=math.hypot(v.co.x,v.co.y)
                if r>.3:
                    factor=1.-.56*(1-r)/r
                    v.co.x*=factor
                    v.co.y*=factor
            me.update()
        elif ob.name.startswith('LIFE_stock '):
            # Keep the root over the pot and let the loose wisps open
            # higher up where they cross the dark shelf under the bulb.
            if 'peel' in ob.name:
                ob.delta_scale=(1.17,1.,1.16)
            else:
                ob.delta_scale=(1.26,1.,1.21)


def _washing():
    # A soaked shirt hangs closer through the elbows and body. Apply the
    # same rest-space correction to the cotton, stitches, pocket and buttons
    # at every baked wind pose, leaving the hanger in place.
    import numpy as np
    for ob in bpy.data.objects:
        if not ob.name.startswith('UPPER_Cotton shirt') or ob.type!='MESH': continue
        me=ob.data
        if not me.shape_keys: continue
        rest=np.empty((len(me.vertices),3),dtype=np.float32)
        me.attributes['UPPER_rest'].data.foreach_get('vector',rest.ravel())
        x,y,z=rest.T
        t=np.clip((4.31-z)/.86,0,1)
        free=np.clip(t*3.6,0,1)
        free=free*free*(3.-2.*free)
        dx=(x+.374)
        dy=y+1.10+.04*t
        shift=np.zeros_like(rest)
        shift[:,0]=-dx*free*(.114+.103*t)-.047*t**1.4
        shift[:,1]=free*(-.44*dy+.135*dx*t)
        shift[:,2]=-.018*free-.032*t*dx
        # Ease the scallops in the bottom seam back toward one hemline.
        shift[:,2]+=.41*np.maximum(3.54-z,0)
        vals=np.empty_like(rest)
        for key in me.shape_keys.key_blocks:
            key.data.foreach_get('co',vals.ravel())
            vals+=shift
            key.data.foreach_set('co',vals.ravel())
        me.update()

    # More lift at the loose corner of the bamboo blind when the gust
    # reaches it. The rail stays pinned and the bound slats move in unison.
    blind=bpy.data.objects.get('EAST_blind_7')
    if blind and blind.data.shape_keys:
        basis,lift,ripple=blind.data.shape_keys.key_blocks
        for neutral,raised in zip(basis.data,lift.data):
            p=neutral.co
            fall=min(1,max(0,-p.z/.69))
            raised.co.x+=.047*fall
            raised.co.y+=.064*fall
            raised.co.z+=fall*(.054+.105*p.x)

    # The two ladles answer different gusts. Leave the poses during
    # bead formation and release alone so the filmed drops stay attached.
    for name,start,end,rest in (('PASS_scoops',20,72,-.056),
                                ('PASS_scoops.001',64,133,.166)):
        pivot=bpy.data.objects.get(name)
        if not pivot or not pivot.animation_data: continue
        for fc in pivot.animation_data.action.fcurves:
            if fc.data_path!='rotation_euler' or fc.array_index!=1: continue
            for key in fc.keyframe_points:
                frame,value=key.co
                if start<frame<end:
                    weight=math.sin(math.pi*(frame-start)/(end-start))**2
                    key.co.y+=1.17*weight*(value-rest)
            fc.update()


def apply():
    sc = bpy.context.scene
    _dolly(sc.camera)
    keep = sc.cycles.samples
    filmlook.quality(sc,'wide',threshold=.044)
    sc.cycles.samples = keep
    filmlook.motion_blur(sc,.5)
    _light(sc)
    _rain()
    _weather()
    _washing()
    _gutter()
    _twig()
    sc.frame_set(sc.frame_start)
