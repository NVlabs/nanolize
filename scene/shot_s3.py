"""North Spur 17 | through the lower corner of the inspection glass."""
import bpy
from mathutils import Vector, Quaternion
from math import radians, sin, cos, pi
from random import Random
import base, filmlook, craft

LENS=40.
PATH=(
    ((.388,-.697,1.483),(.548,-.045,1.271)),
    ((.428,-.676,1.468),(.56,-.045,1.272))
)

def _camera(cam):
    cam.animation_data_clear()
    cam.data.lens=LENS
    dof=cam.data.dof
    dof.focus_object=None
    dof.aperture_blades=9
    for f,(pos,aim) in zip(base.FRAMES,PATH):
        axis=(Vector(aim)-Vector(pos)).normalized()
        cam.location=pos
        cam.rotation_euler=(axis.to_track_quat('-Z','Y') @ Quaternion((0,0,1),radians(-1.12))).to_euler()
        for k in ('location','rotation_euler'):
            cam.keyframe_insert(k,frame=f)
        # Balance the two planes in reciprocal distance, slightly favouring type.
        near=(Vector((.484,-.046,1.231))-Vector(pos)).dot(axis)
        far=(Vector(base.METER)-Vector(pos)).dot(axis)
        dof.focus_distance=1/(.455/near+.545/far)
        dof.keyframe_insert('focus_distance',frame=f)
    filmlook.dof(cam,'close',11)
    # At less than a metre, the rime and instrument are separated by well
    # over the 2.5 px depth at f/11. Close down two more stops for the insert.
    dof.aperture_fstop=22.
    for ob in (cam,cam.data):
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
    for i,amp,period in ((0,.00113,37),(2,.00132,46)):
        craft.sway(cam,'rotation_euler',i,amplitude=amp,frames_per_swing=period,seed=79+i,frame=120)

def apply():
    sc=bpy.context.scene
    _camera(sc.camera)
    filmlook.quality(sc,'close')
    filmlook.motion_blur(sc,.32)
    sc.view_settings.exposure+=.17
    _lighting(sc)
    _drift(sc)
    sc.frame_set(1)

def _strip(name,pos,target,color,watts,w,h,receiver,power=0.,spread=145,bounces=0):
    name='S3_'+name
    light=bpy.data.lights.new(name, 'AREA')
    ob=bpy.data.objects.new(name,light)
    bpy.context.scene.collection.objects.link(ob)
    ob.location=pos
    ob.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    light.color=color
    light.shape='RECTANGLE'
    light.size=w
    light.size_y=h
    light.spread=radians(spread)
    light.energy=watts
    light.cycles.max_bounces=bounces
    if power:
        for f,e in base.POWER_KEYS:
            light.energy=watts*(1.-power+power*e)
            light.keyframe_insert('energy',frame=f)
    if isinstance(receiver,str):
        receiver=bpy.data.collections.get(receiver)
    if receiver:
        ob.light_linking.receiver_collection=receiver
    else:
        ob.hide_render=True
    return ob

def _lighting(sc):
    def trim(name,stops):
        ob=bpy.data.objects.get(name)
        if ob and ob.type=='LIGHT': ob.data.exposure+=stops
    edge=bpy.data.objects.get('LOOK_Edge spill')
    if edge: edge.visible_glossy=False
    trim('LOOK_Hoar',.22)
    trim('LOOK_Casing bounce',1.18)
    trim('LOOK_Ledge',-.53)
    trim('LOOK_Ladder',.83)
    trim('LOOK_Traffic',1.23)
    trim('LOOK_Contact strip',-.15)
    trim('LOOK_Dial return',.38)

    # Two narrow reflections off the water, representing the sodium
    # reflector above the door and the long edge of the sky beyond the hood.
    wet=bpy.data.collections.new('S3_Condensation')
    for ob in sc.objects:
        if ob.name.startswith(('GLASS_Runoff_', 'GLASS_Film_', 'GLASS_Merger_', 'GLASS_Wake_')):
            wet.objects.link(ob)
    _strip('Reflected sodium',(.126,-.385,1.437),(.579,-.045,1.27),
           (1.,.47,.134),32.,.046,.333,wet,1.,bounces=1)
    _strip('Sky slit',(.982,-.327,1.42),(.541,-.045,1.25),
           (.54,.79,1.),24.,.086,.312,wet,bounces=1)
    # Light reflected off the snow on the sill reaches the toggle guards.
    _strip('Sill return',(.574,-.084,1.062),(.588,.132,1.091),
           (.61,.74,1.),.365,.506,.041,'RACK',.34,91)
    _strip('Instrument spill',(.643,.03,1.158),(.602,.143,1.076),
           (1.,.48,.198),.059,.188,.018,'RACK',1.,89)
    _strip('Cabinet return',(1.184,.082,1.235),(1.152,.31,1.151),
           (.63,.881,1.),.135,.08,.238,'FRAME',.84,144)

    # A narrow sky return picks out high facets against the base ice.
    facets=bpy.data.collections.new('S3_Rime facets')
    for ob in sc.objects:
        if ob.name.startswith(('GLASS_Hoar_fern', 'GLASS_Fragmented', 'GLASS_Raised',
                               'GLASS_Colony', 'GLASS_New_growth', 'GLASS_Sector',
                               'GLASS_Cleft', 'GLASS_Plume')):
            facets.objects.link(ob)
    rim=_strip('Edge of rime',(.573,-.08,1.342),(.355,-.045,1.227),
               (.41,.755,1.),2.95,.041,.021,facets,spread=71,bounces=1)
    _glints(rim)


def _glints(rim):
    # A gust carries a veil of powder through the light beyond the hood.
    # The cool reflection travels from the jamb down to the sill.
    for f,x,z,watts in (
        (1,.363,1.236,2.46),(16,.317,1.291,1.89),(25,.343,1.256,3.65),
        (32,.421,1.118,3.24),(42,.399,1.164,1.68),(60,.355,1.227,2.95),
        (69,.322,1.276,2.01),(77,.36,1.223,4.05),(84,.43,1.121,3.41),
        (95,.367,1.254,1.87),(105,.339,1.241,3.49),(112,.412,1.157,2.91),
        (120,.401,1.178,2.43)):
        rim.rotation_euler=(Vector((x,base.GLASS_Y,z))-rim.location).to_track_quat('-Z','Y').to_euler()
        rim.keyframe_insert('rotation_euler',frame=f)
        rim.data.energy=watts
        rim.data.keyframe_insert('energy',frame=f)


def _drift(sc):
    """Sparse grains lifted under the eave by the three gusts."""
    r=Random(48304)
    u=r.uniform
    coll=bpy.data.collections.new('S3_Lee of window')
    sc.collection.children.link(coll)
    mat=bpy.data.materials.new('S3_Silver grains')
    mat.use_nodes=True
    b=mat.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(.75,.91,1,1)
    b.inputs['Roughness'].default_value=.52
    b.inputs['Emission Color'].default_value=(.62,.79,1.,1)
    b.inputs['Emission Strength'].default_value=.32
    b.inputs['Alpha'].default_value=.8
    mat.cycles.emission_sampling='NONE'
    variants=[]
    for k in range(8):
        v,faces=[],[]
        for j in range(r.randint(2,6)):
            ph=u(0,pi)
            s=1 if not j else u(.24,.62)
            x,y,z=(0,0,0) if j==0 else (u(-1.35,1.3),u(-.35,.35),u(-.79,.79))
            a=len(v)
            v.extend([(x+s*1.56,y,z),(x-s*1.56,y,z)])
            for i in range(5):
                phi=ph+i*2*pi/5
                v.append((x+s*u(-.46,.46),y+s*sin(phi)*.72,z+s*cos(phi)*u(.72,1)))
                faces.extend([(a,a+i+2,a+(i+1)%5+2),(a+1,a+(i+1)%5+2,a+i+2)])
        m=bpy.data.meshes.new('S3_Powder_%02d'%k)
        m.from_pydata(v,[],faces)
        m.materials.append(mat)
        variants.append(m)
    def stream(j,t,z,y,speed,up,size):
        ob=bpy.data.objects.new('S3_Drift_%03d'%j,r.choice(variants))
        coll.objects.link(ob)
        ob.visible_shadow=ob.visible_diffuse=ob.visible_glossy=ob.visible_transmission=False
        ph=u(-pi,pi)
        wave=u(4,10)
        curl=u(.006,.027)
        spin=u(-9,9)
        ob.scale=(size*u(1,1.9),size,size)
        for k in range(-5,6):
            dt=k*.132/speed
            f=t+dt*base.FPS
            zig=ph+dt*wave
            ob.location=(.54+dt*speed+.018*sin(zig), y+.044*dt+.026*cos(zig*.8),
                         z+up*dt-.14*dt*dt+curl*sin(zig))
            ob.rotation_euler=(ph+spin*dt,-up/speed+.17*sin(zig),.057)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points: kp.interpolation='LINEAR'
    j=0
    for gust,n in zip((*base.GUSTS,60),(18,26,17,11)):
        for _ in range(n):
            t=r.gauss(gust,4.9) if gust!=60 else u(0,120)
            y=u(-.484,-.148)
            z=u(1.048,1.475)-y*.21
            speed=u(.55,1.25)-y*2.05
            up=u(-.47,.127) if z>1.18 else u(.02,.38)
            size=u(.00048,.00148)
            stream(j,t,z,y,speed,up,size)
            j+=1
