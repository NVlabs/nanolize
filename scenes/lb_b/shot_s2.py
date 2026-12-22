"""Closing time | Along the pass, from the wet footprint to the receiver."""
from math import radians,log2
from mathutils import Vector,Quaternion
import bpy
import filmlook, craft


def _camera(sc):
    cam=sc.camera
    d=cam.data
    cam.animation_data_clear()
    d.animation_data_clear()
    d.lens=29.
    cam.rotation_mode='XYZ'
    # Keys outside the cut keep the dolly rolling through both edits.
    # Azimuth is measured east of +Y. Pause the pan slightly for the drip.
    for frame,position,az,el in (
        (-13,(.48,-1.708,1.758),-16.45,-16.25),
        (1, (.509,-1.695,1.753),-15.92,-15.75),
        (27,(.603,-1.655,1.711),-13.67,-14.23),
        (52,(.69,-1.61,1.567),-11.1,-11.29),
        (68,(.714,-1.576,1.508),-10.41,-10.23),
        (107,(.763,-1.414,1.344),-6.93,-5.92),
        (133,(.776,-1.361,1.304),-5.95,-5.07),
    ):
        cam.location=position
        cam.rotation_euler=(radians(90+el),0,radians(-az))
        cam.keyframe_insert('location',frame=frame)
        cam.keyframe_insert('rotation_euler',frame=frame)
    for frame,dist in ((1,1.81),(28,2.1),(60,2.34),(106,2.58),(120,2.65)):
        d.dof.focus_distance=dist
        d.dof.keyframe_insert('focus_distance',frame=frame)
    for fc in cam.animation_data.action.fcurves:
        if fc.data_path=='rotation_euler' and fc.array_index!=1:
            craft._noise_mod(fc,.00125,39+fc.array_index*5,345+fc.array_index)
    # The wide prime at f/11 holds approximately 1.35–8.8 m at the drop.
    for f,n in ((1,8),(38,11),(120,11)):
        filmlook.dof(cam,'wide',n)
        d.dof.keyframe_insert('aperture_fstop',frame=f)


def _light(sc):
    def card(name,pos,target,size,watts,color,spread=95,roll=0):
        name='S2_'+name
        lt=bpy.data.lights.new(name,'AREA')
        lt.shape='RECTANGLE'
        lt.size,lt.size_y=size
        lt.energy,lt.color,lt.spread=watts,color,radians(spread)
        lt.cycles.max_bounces=1
        ob=bpy.data.objects.new(name,lt)
        sc.collection.objects.link(ob)
        ob.location=pos
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y') @ Quaternion((0,0,1),radians(roll))
        return ob
    for name,gain in {
        'HATCH_LAMP_East':.42,'HATCH_LAMP_West':.42,'LOOK_Aisle':.62,
        'LOOK_Sill':.09,'LOOK_Passage':5.65,'LOOK_Scullery':1.47,
        'LOOK_Wireless':1.12,'LOOK_Blanch':.7,'LOOK_Floor bounce':1.8,
        'LOOK_Steam':1.95,'LOOK_Copper':1.2,
        'LOOK_Rain':.51,'LOOK_Cold return':.94,'LOOK_Greens':.73,
        'LOOK_Fascia':.41,'LOOK_Starch':.66,
    }.items():
        ob=bpy.data.objects.get(name)
        if ob and ob.type=='LIGHT':
            ob.data.exposure+=log2(gain)
    card('Opal',(-.265,.322,1.36),(.18,-.29,.91),(.031,.32),.089,(1,.81,.53),48,-18)
    card('Mirror',(.411,.52,1.55),(.18,-.29,.91),(.059,.49),.235,(.59,.8,1),54,8)
    card('Brass',(-1.288,2.086,1.791),(-.66,1.53,1.23),(.13,.42),3.05,(1,.76,.47),66)
    card('Shelf',(-.245,3.64,2.07),(-1.12,4.94,1.61),(.21,.6),1.78,(.816,.94,1),75)
    card('Splash',(.474,-.163,1.588),(.22,-.29,.91),(.52,.125),.59,(1,.765,.51),22,41)
    # Low rolling reflection of a passing light outside in the rain.
    wash=card('Rain return',(-3.82,-3.41,1.39),(-3.68,.9,.987),(.48,.122),4.46,(1,.634,.321),36,4)
    for f,x in ((-8,-4.01),(131,4.7)):
        wash.location.x=x
        wash.keyframe_insert('location',index=0,frame=f)
    for k in wash.animation_data.action.fcurves[0].keyframe_points:
        k.interpolation='LINEAR'


def _garnish(sc):
    """One cut sprig left on the wet pass. Work in mm about the cut end.
    Two bending modes let the tip flex after the heavier stem has settled.
    The veins and the beads share the same deformation field as the blades.
    """
    import random, shared
    from math import sin, cos, pi, tau, exp
    rng=random.Random(18986)
    def surface(label,color,rough,relief=0.,coat=.07):
        return shared._mat('S2_'+label,color,rough,grain=285 if relief else 0,
                           depth=relief,coat=coat,var=.65)
    mats=[surface('Cut stalk','#889642',.36,.000042),
          surface('Cellulose','#D1C982',.43),
          surface('Low shoots','#466D23',.39,.000033,.13),
          surface('Curled shoots','#54802B',.37,.00004,.18),
          surface('Bruised tip','#446926',.41,.000038),
          surface('Branch veins','#809A43',.39),
          surface('Green rinse','#D1ECBB',.068)]
    p=mats[-1].node_tree.nodes.get('Principled BSDF')
    p.inputs['Transmission Weight'].default_value=.94
    p.inputs['IOR'].default_value=1.333
    for m in mats[2:5]:
        nt=m.node_tree
        p=nt.nodes.get('Principled BSDF')
        tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
        tr.inputs[0].default_value=(.23,.39,.047,1)
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.106
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(tr.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    v=[]
    faces=[]
    indices=[]
    def face(ix,m):
        faces.append(ix)
        indices.append(m)
    def stem(points,radii,m=0,sides=8):
        pts=list(map(Vector,points))
        for i,(a,r) in enumerate(zip(pts,radii)):
            d=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            u=d.cross(Vector((0,0,1))).normalized()
            w=d.cross(u)
            n=len(v)
            for j in range(sides):
                theta=tau*j/sides
                v.append(a+(u*cos(theta)+w*sin(theta)*.87)*r)
            if not i:
                face(tuple(reversed(range(n,n+sides))),1 if m==0 else m)
            else:
                for j in range(sides):
                    b=n+j
                    c=n+(j+1)%sides
                    face((b-sides,c-sides,c,b),m)
        face(tuple(range(n,n+sides)),m)

    def water(pt,r):
        n=10
        for k in range(6):
            h=-.21+k*.34
            q=r*cos(h)
            a=len(v)
            for j in range(n):
                t=j*tau/n
                v.append(pt+Vector((cos(t)*q,sin(t)*q*.8,r*sin(h)*.83)))
            if k:
                for j in range(n):
                    b=a+j
                    c=a+(j+1)%n
                    face((b-n,c-n,c,b),6)
        face(tuple(range(a,a+n)),6)

    def leaflet(root,angle,length,width,lift,mat):
        # Individual fan-shaped leaflets with a cupped midline, incised
        # lobes, rolled margins and a narrower shaded side.
        skew=rng.uniform(-.19,.19)
        phase=rng.random()*tau
        acu=rng.uniform(.04,.16)
        def at(t,y):
            s=1 if y>0 else -1
            bend=sin(pi*t)
            radius=(.045+sin(pi*(t**1.38))**.61)*width
            radius*=1-.43*exp(-((t-.56-.038*s)/.048)**2)-.29*exp(-((t-.8+.028*s)/.054)**2)
            radius*=1+.068*sin(t*43+s*3+phase)+s*acu
            dy=radius*y+skew*length*t*t
            dx=t*length-.21*abs(y)*radius
            z=root[2]*(1-t)+lift*t+1.8*bend
            z+=radius*(.236*abs(y)**1.7+.282*y*sin(5*t+phase)+.077*y*y*sin(24*t+phase))
            z+=.86*sin(pi*t*2.6+phase)*bend
            return Vector((root[0]+dx*cos(angle)-dy*sin(angle),
                           root[1]+dy*cos(angle)+dx*sin(angle),max(.22,z)))
        for i in range(37):
            for j in range(11):
                v.append(at(i/36,j/5-1))
                k=len(v)-1
                if i*j:
                    face((k-12,k-1,k,k-11),mat)
        stem([at(i/36,0) for i in range(34)],[.28-.0078*i for i in range(34)],5,6)
        for k in range(3):
            for s in (-1,1):
                t=.13+.22*k+(.04 if s>0 else 0)
                stem([at(t+.24*i/8,s*.1*i) for i in range(9)],[.125-.013*i for i in range(9)],5,4)
        if rng.random()<.67:
            water(at(.42,rng.choice([-.35,.38])),rng.uniform(.61,1.48))

    stem([(0,0,1.26),(12,.38,1.22),(23,1,1.4),(38,3,1.75),(54,5,2.7),
          (67,4.8,3.1),(77,3.5,4.5),(86,1,6.1)],[1.47,1.36,1.2,1.1,1.,.81,.7,.53],sides=13)
    stem([(38,3,1.75),(49,10,3),(58,18,4.5),(63,24,4.6)],[.85,.68,.61,.44])
    stem([(54,5,2.7),(62,-2,2.3),(68,-11,2.1),(71,-17,3.3)],[.87,.75,.57,.42])
    for root,angle,L,rise,index in (
            ((86,1,6.1),-.16,1.,6.,3),
            ((63,24,4.6),1.18,.91,.55,2),
            ((71,-17,3.3),-1.27,.86,1.15,4)):
        for i,a in enumerate((-.93,.07,1.07)):
            leaflet(root,angle+a+rng.uniform(-.13,.13),L*(28.7 if i==1 else 21.6),
                    L*rng.uniform(7.9,9.4),rise+rng.uniform(-.26,3.6),index)
    adhered=len(v)
    for x,y,r in ((29,-1,1.4),(104,3,2.2),(112,-2,.8),(46,17,1.2),(68,32,1.8)):
        water(Vector((x,y,.05)),r)
    mesh=bpy.data.meshes.new('S2_Coriander')
    mesh.from_pydata([p*.001 for p in v],[],faces)
    for m in mats:
        mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index',indices)
    mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    sprig=bpy.data.objects.new('S2_Coriander',mesh)
    sc.collection.objects.link(sprig)
    sprig.location=(.528,-.253,.91)
    sprig.rotation_euler.z=.78
    sprig.shape_key_add(name='Wet stalk')
    for j in range(2):
        key=sprig.shape_key_add(name=('Lift','Luff')[j])
        for i,p in enumerate(key.data):
            if i>=adhered: break
            x,y,z=p.co*1000
            u=max(0,(x-49)/64)
            lateral=max(0,(y-17)/36)
            # Water on the counter and the cut end stay put.
            if j==0:
                p.co+=Vector((-.003*u*u,.005*u*u,.016*u**2.4))
            else:
                p.co+=Vector((.003*lateral**2,-.004*lateral**2,.009*lateral**2))
        for f,w in ((-2,.12),(13,.04),(21,.34),(28,.08),(48,.22),
                    (58,.89),(62,.52),(67,.76),(76,.02),(85,.1),(98,.53),
                    (102,.22),(105,.47),(117,.06),(125,.12)):
            key.value=w
            key.keyframe_insert('value',frame=f-3*j)
    mesh.shape_keys.name='S2_Wind on wet leaves'


def apply():
    sc=bpy.context.scene
    _camera(sc)
    _light(sc)
    _garnish(sc)
    # Keep the release times, gravity and contact intact. Give the drop a
    # little more width to hold its glint during the moving exposure.
    for ob in sc.objects:
        if ob.name.startswith('LIFE_ladle ') and ' bead' in ob.name:
            ob.delta_scale.x*=1.18
            ob.delta_scale.y*=1.18
    cap=sc.cycles.samples
    filmlook.quality(sc,'medium')
    sc.cycles.samples=cap
    filmlook.motion_blur(sc)
    sc.view_settings.exposure-=.04
    sc.frame_set(1)
