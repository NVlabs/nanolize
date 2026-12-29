"""H  |  One valley on the Moon.  Flight 376, 30 June 1973.
Public shot, light, optical and aircraft anchors. Import is side-effect free.
H = frame within the whole scene. Build H curves with hkey, cameras in shot time.
"""
import math
from math import radians, sin, cos, tan, atan2, sqrt, pi
import bpy
from mathutils import Vector as V, Euler
import shared

# 1 unit = 1 m, true ENU in the translating frame of the white nose tip.
FPS = 24
RESOLUTION = (3840,2160)
FIRST_FILM = 3356
FRAMES = dict(S1=98,S2=126,S3=196,S4=112,S5=83)
START = dict(S1=1,S2=99,S3=225,S4=421,S5=533)
BARS = dict(zip(range(61,73),(1,57,113,169,225,281,337,393,449,505,561,616)))
CLOCK = (169,224)
C3 = 281
UT = (12,7,30)
FIX = (16.3,14.7)
HEADING, TRIM, ALTITUDE, TAS_MACH, SPEED = 104., 1.5, 17600., 2.05, 567.
GROUND_ASL, SILK_ASL, BANK_ASL = 425.,7500.,10500.
LAND_Z, SILK_Z, BANK_Z = GROUND_ASL-ALTITUDE,SILK_ASL-ALTITUDE,BANK_ASL-ALTITUDE
DUST_Z = -13700.
EARTH_R = shared.EARTH_RADIUS
LAND_FADE = (85000.,220000.)
SILK_RANGE = (24000.,135000.)
BANK_RANGE = (106000.,228000.)
# (true azimuth, horizontal range, crest ASL, transverse width, range depth).
# Keep a breach along 211-220 degrees. Main western lip should catch first.
BANKS = ((230.,135000.,10900.,29800.,14200.),
         (242.,163000.,10800.,17100.,9800.),
         (201.,183000.,10900.,25200.,18100.),
         (187.,202000.,11200.,35900.,16500.),
         (173.,198000.,10700.,21800.,18500.))
SUN_AZ, SUN_EL, NORTH, MOON = 297.,74.,112.,(-.045,.064)
AXIS_AZ, AXIS_RANGE, EDGE_SPEED = 150.,130000.,145.
SKY_D, SOLAR_R = 100000.,457.28
MOON_R = shared.MOON_RATIO            # in solar radii
RADIAL_ARCSEC_S = .081              # approximate C3 smooth-limb rate
WIND = dict(DUST=(6.,-4.,0.), SILK=(13.,-8.,0.), BANK=(17.,-4.,0.))
CORONA_GAIN, CONTACT_GAIN = .42, 2.8
BEAD_KEYS = ((1,0.),(280,0.),(281,.10),(309,.26),(354,.50),(450,1.),(615,1.))
PARTIAL_KEYS = ((1,0.),(57,.015),(113,.062),(168,.135),(225,.151),
                (281,.17),(354,.235),(421,.32),(505,.44),(561,.58),(615,.74))
GAIN_KEYS = ((1,1.62),(98,1.62),(99,1.26),(224,1.19),(225,1.),(615,1.))
DRIFT_KEYS = ((1,0.),(615,.046))
WORLD_RGB = (.042,.055,.087)
SUN_POWER = 85.
JET, AIR, CONE, SUN = 'H01','Hair','Hcone','Hsun'
JET_ROOT = JET+'.F-WTSS'
SOLAR_ROOT = SUN+'.totality'
RIM_MAT, CONTACT_MAT = AIR+'.rim', SUN+'.contact'
LENGTH, SPAN, TUBE_D = shared.LENGTH, shared.SPAN, shared.DIAMETER
WING_REG, WING_HINGE = shared._WING_REG, shared._WING_HINGE
PODS = shared._WING_PIPES
GLASS_X = (2.16,8.02)
BAND_X = (12.22,45.39)
# H contact order on metal and a later, broader change of reflection as
# the viewing angle changes in S4. P is always negative aircraft y.
FIRST_METAL = dict(tail=281,port=281,starboard=284,nose=287)
KEEL_PASS = ((51.,434),(43.,450),(35.,466),(26.,481),(17.,497),(10.,514))
BAND_Z, BAND_H = shared.WINDOW_Z, shared.STRIPE_H
WINDOW_X, PLUGS = shared.WINDOW_X, shared.PLUGS
CROWN_X = shared.CROWN_X
NOSE = V((0,0,0))
ROT = Euler((0,radians(TRIM),radians(-90-HEADING)), 'XYZ')
A = ROT.to_matrix()
def world(p):
    """Aircraft metres -> world metres. Also works for directions (origin is zero)."""
    return A @ V(p)
def local(p):
    return A.transposed() @ V(p)
def bearing(az,el=0):
    return shared._bearing(az,el)
def sag(r):
    return r*r/(2*EARTH_R)
def deck(az, r, asl):
    return bearing(az)*r+V((0,0,asl-ALTITUDE-sag(r)))
def side(x,z,sign=-1,d=0.):
    """On cruise fuselage, port by default. d = extra lateral clearance."""
    w,k,h = shared._hermite(shared._BODY,x)
    return V((x,sign*(d+w*sqrt(max(0,1-((2*z-k-h)/(h-k))**2))),z))
def wing(x,y,top=True,d=0.):
    return V((x,y,shared._wing_z(x,y,top)+d))
LE, TE = shared._wing_le, shared._wing_te
TAIL = world((LENGTH,0,.61))
GROUND_V = -SPEED*bearing(HEADING)
EDGE_V = EDGE_SPEED*bearing(AXIS_AZ)
AXIS = TAIL + AXIS_RANGE*bearing(AXIS_AZ)
def ground_offset(h):
    return GROUND_V*((h-C3)/FPS)
def deck_offset(h,layer):
    return ground_offset(h)+V(WIND.get(layer,(0.,0.,0.)))*((h-C3)/FPS)
def shadow_pos(h):
    return TAIL+EDGE_V*((h-C3)/FPS)
def hframe(sid,frame):
    return frame+START[sid]-1
def fshot(sid,h):
    return h-START[sid]+1
U = bearing(SUN_AZ,SUN_EL)
Q = (-U).to_track_quat('Z','Y')
X_SKY, Y_SKY = Q @ V((1,0,0)), Q @ V((0,1,0))
CONTACT_ANGLE = atan2(-MOON[1],-MOON[0])
CONTACT_UNIT = V((cos(CONTACT_ANGLE),sin(CONTACT_ANGLE),.012))
def solar_point(lens_pos,xyz=(0.,0.,0.)):
    """In solar radii, +x screen right, +y zenith, +z towards viewer."""
    return V(lens_pos)+SKY_D*U+Q @ (V(xyz)*SOLAR_R)
def solar_pixels(sid):
    """Projected radius in pixels on the 4K gate."""
    return SOLAR_R/SKY_D * LENS[sid]*RESOLUTION[0]/36.
def jet():
    return bpy.data.objects[JET_ROOT]
def solar():
    return bpy.data.objects[SOLAR_ROOT]
def cam(sid):
    return bpy.data.objects['CAM_'+sid]

# Curves on one Action live entirely in one timebase. Any builder may tag its
# own Action with htime(), or simply use hkey(). Shift once at assembly, no drivers.
def _curves(action,slot=None):
    # In Blender 4.5 a camera and its data can share one Action. The
    # action.fcurves would expose only the first slot.
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                if slot is None or bag.slot==slot:
                    yield from bag.fcurves

def htime(owner):
    a = owner.id_data.animation_data.action
    if 'H_offset' not in a:
        a['H_offset']=0
    return a
def hkey(target,path,keys,interpolation='LINEAR',index=-1):
    """E.g. hkey(node.outputs[0],'default_value',[(1,.2),(281,.3),(615,.5)]).
    Key ALL the curves on that ID in H frames. Only for use BEFORE setup_shot."""
    for h,value in keys:
        if index == -1:
            setattr(target,path,value)
        else:
            getattr(target,path)[index]=value
        target.keyframe_insert(data_path=path, index=index, frame=h)
    a=htime(target)
    p=target.path_from_id(path)
    for c in _curves(a,target.id_data.animation_data.action_slot):
        if c.data_path==p and (index<0 or c.array_index==index):
            for k in c.keyframe_points:
                k.interpolation=interpolation
    return a
def _shift(sid):
    off = START[sid]-1
    for act in bpy.data.actions:
        if 'H_offset' not in act: continue
        delta = act['H_offset']-off
        if delta:
            for fc in _curves(act):
                for k in fc.keyframe_points:
                    k.co.x+=delta
                    k.handle_left.x+=delta
                    k.handle_right.x+=delta
                fc.update()
            act['H_offset']=off

# Physical mounts / optical axes. All camera anim is LOCAL shot time.
MOUNT = shared.WING_MOUNT
MOUNT_AFT, MOUNT_DOWN = shared.WING_AFT_DEG, shared.WING_DOWN_DEG
# A virtual colour insert above the third port, borrowing the longer
# optic's scale. The historical 3000 mm plates were monochrome.
IAP = (CROWN_X[2],0,1.48)
SLANT = 2800.
THREAD = wing(40.823,8.416)
O = world((34,0,0))
# S4 (time, transverse lens offset, vertical offset, aim x, aim y) at 2.8 km.
# An eastbound tracking plate. The change in transverse velocity is only a
# few metres a second. No acceleration or pitch change on the jet.
CHASE = ((1,-28.,8.,-13.,6.),(47,-33.,8.9,-15.,6.2),(112,-41.8,10.,-18.8,6.8))
# S3 target = contact in fractions from left and top. One small correction.
GUIDE = ((1,.512,.657),(43,.494,.651),(66,.486,.647),
         (108,.464,.631),(145,.459,.628),(196,.4371,.6241))
# For S5, centre of the sliding side light's lower sill at the outgoing cut.
def sill(x):
    # At v=1.047 along the round alloy trim under the port SlidingLight.
    low=.196+.020*(x-6.294)
    high=.545+.072*(x-6.294)
    return side(x,low-.047*(high-low),-1,.0124)
FLECK = sill(6.805)
FLECK_PATH = ((510,7.025),(533,6.992),(555,6.957),
              (595,6.875),(615,6.805),(655,6.67))
# Reference pocket at C3, spanning Moon (.006) to optical core (.012).
# The notch has about 2 arcsec of relief within this patch.
VALLEY_UNIT=V((CONTACT_UNIT.x,CONTACT_UNIT.y,.009))
VALLEY_POINT=solar_point(world(IAP),VALLEY_UNIT)
VALLEY_SIZE=(.006,.009,.009)

BRIDGE = (.42,.56)
LAST_MOUNT = ((1,(1.88,-3.66,1.093),(.345,.598)),
              (42,(1.47,-3.422,1.265),(.382,.576)),
              (83,(1.05,-3.179,1.467),BRIDGE))
PATROL = ((1,(-55,-166,28.2),(27,0,4.35)),
          (68,(-60,-176,28.),(25.5,0,4.)),(126,(-64,-185,27.7),(24.1,0,3.7)))
LENS = dict(S1=shared.WING_LENS_MM,S2=76.,S3=3000.,S4=830.,S5=73.)
FSTOP = dict(S1=11.,S2=8.,S3=14.,S4=14.,S5=4.)
FOCUS = dict(S1=7.64,S2=192.,S3=SKY_D,S4=5600.,S5=5.78)
EXPOSURE = dict(S1=.3,S2=.16,S3=-1.38,S4=-.35,S5=-.305)
def frame_axis(q,dx,dy,d=1.):
    r = V((0,0,-1)).rotation_difference(V((dx,dy,-d)))
    return q @ r
def pin(p,point,uv,lens):
    q=(V(point)-V(p)).to_track_quat('-Z','Y')
    ray=V(((uv[0]-.5)*36/lens,(.5-uv[1])*20.25/lens,-1))
    return q @ ray.rotation_difference(V((0,0,-1)))
def shot_keys(sid):
    if sid=='S1':
        for f,da,dd in ((1,0,0),(31,.034,-.014),(71,.138,-.046),(98,.193,-.052)):
            a,d=map(radians,(MOUNT_AFT+da,MOUNT_DOWN+dd))
            yield f,world(MOUNT),world((sin(a),cos(a),-tan(d))).to_track_quat('-Z','Y')
    if sid=='S2':
        for f,p,look in PATROL:
            yield f,world(p),(world(look)-world(p)).to_track_quat('-Z','Y')
    if sid=='S3':
        p=world(IAP)
        # Centre on the same ray as S4 with no extra roll about the bead.
        point=CONTACT_UNIT*SOLAR_R-V((0,0,SKY_D))
        for f,x,y in GUIDE:
            ray=V(((x-.5)*36,(.5-y)*20.25,-LENS[sid]))
            yield f,p,Q @ ray.rotation_difference(point)
    if sid=='S4':
        for f,x,y,tx,ty in CHASE:
            yield f,O-SLANT*U+x*X_SKY+y*Y_SKY,frame_axis(Q,tx-x,ty-y,SLANT)
    if sid=='S5':
        for f,p,uv in LAST_MOUNT:
            yield f,world(p),pin(world(p),world(FLECK),uv,LENS[sid])

def _cameras(group):
    for sid in FRAMES:
        name='CAM_'+sid
        d=bpy.data.cameras.new(name)
        ob=bpy.data.objects.new(name,d)
        group.objects.link(ob)
        d.sensor_fit='HORIZONTAL'
        d.sensor_width=36.
        d.clip_start=.04 if sid not in ('S2','S4') else 1.
        d.clip_end=1200000.
        d.lens=LENS[sid]
        d.dof.use_dof=True
        d.dof.focus_distance=FOCUS[sid]
        d.dof.aperture_fstop=FSTOP[sid]
        d.dof.aperture_blades=9
        ob.rotation_mode='QUATERNION'
        for f,p,q in shot_keys(sid):
            ob.location=p
            ob.rotation_quaternion=q
            ob.keyframe_insert(data_path='location',frame=f)
            ob.keyframe_insert(data_path='rotation_quaternion',frame=f)
            if sid=='S5':
                d.dof.focus_distance=(world(FLECK)-p).dot(q @ V((0,0,-1)))
                d.dof.keyframe_insert(data_path='focus_distance',frame=f)
        curves=[c for id_ in (ob,d) if (ad:=id_.animation_data)
                for c in _curves(ad.action,ad.action_slot)]
        for c in curves:
            for k in c.keyframe_points:
                k.interpolation='BEZIER'
                k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
            # keep tracking past the cut
            c.extrapolation='LINEAR'
            c.update()
        ob['H_first']=START[sid]
        ob['H_stop']=START[sid]+FRAMES[sid]-1

def setup_shot(shot_id):
    sid=shot_id.upper()
    sc=bpy.context.scene
    sc.camera=cam(sid)
    sc.frame_start, sc.frame_end=1, FRAMES[sid]
    _shift(sid)
    # Optics follow the chosen lens even after camera replacement.
    solar().constraints['H_Lens'].target=sc.camera
    sc['H_first']=START[sid]
    sc['H_shot']=sid
    # Keep a look.py correction additive. Change EXPOSURE to change individual shots.
    sc.view_settings.exposure+=EXPOSURE[sid]-sc.get('H_EV',0.)
    sc['H_EV']=EXPOSURE[sid]
    sc.frame_set(1)
    bpy.context.view_layer.update()

def _group(name):
    c=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c

def _flash_falloff(tree):
    # Keep the atmospheric veil out at one solar radius below the high
    # air value. All other contact detail stays in the shared source mesh.
    # Object coords on Hsun.contact are centred on the returning point.
    new,link=tree.nodes.new,tree.links.new
    em=next(n for n in tree.nodes if n.type=='EMISSION')
    gain=em.inputs['Strength'].links[0].from_socket
    tex=new('ShaderNodeTexCoord')
    tex.location=(-600,640)
    r=new('ShaderNodeVectorMath')
    r.operation='LENGTH'
    r.location=(-390,640)
    link(tex.outputs['Object'],r.inputs[0])
    t=new('ShaderNodeMapRange')
    t.name=t.label='H_FarVeil'
    t.location=(-200,640)
    t.interpolation_type='SMOOTHSTEP'
    link(r.outputs['Value'],t.inputs[0])
    for i,v in enumerate((.08,1.15,1.,.20),1):
        t.inputs[i].default_value=v
    mul=new('ShaderNodeMath')
    mul.location=(30,470)
    mul.operation='MULTIPLY'
    link(t.outputs[0],mul.inputs[0])
    link(gain,mul.inputs[1])
    link(mul.outputs[0],em.inputs['Strength'])

def _common(group):
    shared.concorde(NOSE,ROT,JET,state='cruise')
    shared.horizon(prefix=AIR,phase='exit',partial=0.,gain=1.62)
    filt=shared.shadow(position=TAIL,prefix=CONE,phase='exit')
    hkey(filt,'location',[(h,shadow_pos(h)) for h in (1,C3,615)])
    root=shared.eclipse(SKY_D*U,Q.to_euler(),SUN,radius=SOLAR_R,north=NORTH,moon=MOON)
    # Expose for the flash spectrum at the long lens. The bead control
    # remains linear and untouched. Change relative radiance at the source.
    for tag,factor in (('corona',CORONA_GAIN),('contact',CONTACT_GAIN)):
        tree=bpy.data.materials[SUN+'.'+tag].node_tree
        sh=next(n for n in tree.nodes if n.type=='EMISSION')
        socket=sh.inputs['Strength']
        if socket.is_linked:
            socket=socket.links[0].from_node.inputs[1]
        socket.default_value=factor
    _flash_falloff(bpy.data.materials[CONTACT_MAT].node_tree)
    con=root.constraints.new('COPY_LOCATION')
    con.name='H_Lens'
    con.target=cam('S1')
    con.use_offset=True
    for mat,n,keys in ((RIM_MAT,'Partial',PARTIAL_KEYS),(RIM_MAT,'Gain',GAIN_KEYS),
                       (RIM_MAT,'Drift',DRIFT_KEYS),(CONTACT_MAT,'Bead',BEAD_KEYS)):
        hkey(bpy.data.materials[mat].node_tree.nodes[n].outputs[0],'default_value',keys)
    for o in list(bpy.context.scene.collection.objects):
        group.objects.link(o)
        bpy.context.scene.collection.objects.unlink(o)
    bpy.context.view_layer.update()

def _illumination(sc,group):
    sc.world=bpy.data.worlds.new('High scatter')
    sc.world.use_nodes=True
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(*WORLD_RGB,1.)
    hkey(bg.inputs[0],'default_value',[(1,(*WORLD_RGB,1.)),(98,(*WORLD_RGB,1.)),
                (180,(.053,.064,.096,1)),(281,(.051,.062,.098,1)),(421,(.042,.055,.087,1)),
                (532,(.056,.069,.098,1)),(560,(.078,.094,.111,1)),(615,(.111,.125,.138,1))])
    bg.inputs[1].default_value=1.
    name='H_LAMP_Sun'
    ld=bpy.data.lights.new(name,'SUN')
    sun=bpy.data.objects.new(name,ld)
    group.objects.link(sun)
    sun.location=U*65
    sun.rotation_euler=U.to_track_quat('Z','Y').to_euler()
    ld.angle=0.
    ld.energy=SUN_POWER
    ld.color=(1,.975,.93)
    # Two long strips of day beyond the footprint, reflected in the tube ONLY.
    receivers=_group('H_Tube')
    receivers.objects.link(bpy.data.objects[JET+'.Monocoque'])
    for tag,sz,h,p,t,power,c in (
      ('Cool',36,2,(42,36,-3),(36,0,-.6),4400,(.37,.68,1)),
      ('Warm',32,1.3,(10,-36,-3),(14,0,-.6),2500,(1,.62,.38))):
        name='H_LAMP_'+tag
        l=bpy.data.lights.new(name,'AREA')
        l.shape='RECTANGLE'
        l.size=sz
        l.size_y=h
        l.energy=power
        l.color=c
        l.diffuse_factor=0.
        o=bpy.data.objects.new(name,l)
        group.objects.link(o)
        o.location=world(p)
        o.rotation_euler=(world(t)-world(p)).to_track_quat('-Z','Y').to_euler()
        o.light_linking.receiver_collection=receivers

IDS = ('DUNES','DUST','SILK','BANK','RIM','FOIL','HULL','GLASS','CORONA','VALLEY','LIFE')
def _mesh(c,tag,v,f,mat=None):
    name=c.name+'_'+tag
    m=bpy.data.meshes.new(name)
    m.from_pydata(v,[],f)
    m.update()
    ob=bpy.data.objects.new(name,m)
    c.objects.link(ob)
    if mat: m.materials.append(mat)
    return ob
def _box(c,tag,center,size,mat=None,parent=None):
    verts=[(x*size[0]/2,y*size[1]/2,z*size[2]/2) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
    ob=_mesh(c,tag,verts,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)],mat)
    ob.parent=parent
    ob.location=center
    return ob
def _marker(c,pos,dims,parent=None):
    # Wire boxes describe extents. Shared subjects and simplified curved proxies
    # show up in renders so the cameras see the correct angles and occlusions.
    o=_box(c,'extent',pos,dims,parent=parent)
    o.display_type='WIRE'
    o.hide_viewport=True
    o.hide_render=True
    return o

def _camera_only(o):
    o.visible_diffuse=o.visible_glossy=o.visible_transmission=False
    o.visible_shadow=o.visible_volume_scatter=False

def _sheet(c,tag,x,y,z,rgb,alpha):
    """Small layout mesh, with sky response stored as premultiplied vertex data."""
    import numpy as np
    name=c.name+'_'+tag
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.cycles.emission_sampling='NONE'
    tree=m.node_tree
    tree.nodes.clear()
    node=tree.nodes.new
    link=tree.links.new
    att=node('ShaderNodeAttribute')
    att.attribute_name=name
    emit=node('ShaderNodeEmission')
    link(att.outputs['Color'],emit.inputs['Color'])
    trans=node('ShaderNodeBsdfTransparent')
    link(att.outputs['Alpha'],trans.inputs[0])
    add=node('ShaderNodeAddShader')
    link(emit.outputs[0],add.inputs[0])
    link(trans.outputs[0],add.inputs[1])
    link(add.outputs[0],node('ShaderNodeOutputMaterial').inputs['Surface'])
    ids=np.arange(x.size).reshape(x.shape)
    faces=np.stack((ids[:-1,:-1],ids[:-1,1:],ids[1:,1:],ids[1:,:-1]),-1)
    obj=_mesh(c,tag,np.stack((x,y,z),-1).reshape(-1,3).tolist(),faces.reshape(-1,4).tolist(),m)
    _camera_only(obj)
    data=obj.data.attributes.new(name,'FLOAT_COLOR','POINT').data
    a=np.clip(alpha,0.,1.)
    rgba=np.concatenate([rgb*a[...,None],(1.-a)[...,None]],axis=-1)
    data.foreach_set('color',rgba.astype('f').ravel())
    return obj,emit.inputs[1]

def _weather(p):
    # Layout shapes. The full-detail regions replace these four independent strata.
    import numpy as np
    clip=lambda x: np.clip(x,0.,1.)
    def mov(obj,layer='DUNES'):
        hkey(obj,'location',[(h,deck_offset(h,layer)) for h in (0,C3,840)])
    def shell(radius,n,ny):
        a,r=np.meshgrid(np.linspace(1.32,6.1,n),np.linspace(22000,radius,ny))
        x,y=np.sin(a)*r,np.cos(a)*r
        return a,r,x,y
    def colour(energy,ratio):
        return energy[...,None]*np.array(ratio)
    def turb(x,y):
        return (.31*np.sin(x*.83+1.7*np.cos(y*1.7))+.22*np.cos(2.4*x+2.1*np.sin(y*2.9))
                +.13*np.sin(6.3*x-4.7*y)+.22*np.sin(x*1.23-y*1.53)+.12*np.cos(11.3*y+x*9.7))
    _marker(p['DUNES'],(0,0,LAND_Z-2050),(440000,440000,4500))
    a,r,x,y=shell(LAND_FADE[1],356,132)
    folds=turb((x-y)/5800.,(y+.34*x)/13200.)
    right=clip((a-radians(209.))*2.2)
    folds+=.22*turb((x-y*.86)/1820.,(y+.74*x)/6400.)
    lit=(.0115+.010*right**1.3)*(.95+.51*folds)
    z=LAND_Z-sag(r)+120*folds
    land,level=_sheet(p['DUNES'],'flats',x,y,z,colour(lit,(1.15,.86,.84)),
                      clip((220000.-r)/135000.))
    mov(land)
    hkey(level,'default_value',[(1,.78),(170,1.27),(615,1.4)])
    _marker(p['DUST'],(0,0,DUST_Z-1200),(340000,340000,2500))
    a,r,x,y=shell(168000.,180,65)
    cover=turb((x-.5*y)/14400.,(y+.3*x)/6200.)
    dust,level=_sheet(p['DUST'],'suspension',x,y,DUST_Z-sag(r)+170*cover,
                colour(.028+.017*cover,(1.13,.80,.74)),clip((168000.-r)/64000.)*clip(.29+.44*cover))
    mov(dust,'DUST')
    _marker(p['SILK'],(0,0,SILK_Z-550),(270000,270000,2750))
    a,r,x,y=shell(SILK_RANGE[1],390,161)
    wave=turb((x*.86+y*.49)/9900.,(-x*.49+y*.86)/3400.)
    wave+=.48*turb(x/6300.,y/12800.)
    wave+=.25*turb((x-y)/2300.,(x+y)/1100.)
    field=clip((r-24000.)/18000.)*clip((135000.-r)/26000.)
    wave-=.25*np.exp(-((a-3.79)**2/.026+(r-78000.)**2/5.5e8))
    alpha=field*clip(.21+wave*.89)
    z=SILK_Z-sag(r)+260.*wave
    lift=clip((a-radians(207.))*1.91)
    val=(.020+.027*lift)*(.89+.4*wave)
    rgb=colour(val,(.89,.94,1.06))+colour(.012*lift,(1.,.48,.2))
    sheet,level=_sheet(p['SILK'],'ice',x,y,z,rgb,alpha)
    mov(sheet,'SILK')
    hkey(level,'default_value',[(1,.7),(168,1.04),(615,1.55)])
    for i,(a,r,asl,w,d) in enumerate(BANKS):
        origin=deck(a,r,asl)
        mark=_marker(p['BANK'],origin-V((0,0,850)),(w,d,1700))
        mark.rotation_euler.z=-radians(a)
        u,v=np.meshgrid(np.linspace(-1.,1.,120),np.linspace(-1.,1.,38))
        along=u*w*.5
        away=v*d*.5
        x=origin.x+along*cos(radians(a))+away*sin(radians(a))
        y=origin.y-along*sin(radians(a))+away*cos(radians(a))
        ridges=turb(u*8+i,v*2.5)+.42*turb(u*20+i,v*6)
        bank=clip(1-u**2-v**2+.28*ridges)
        z=origin.z-1920.+(1430+380*ridges)*bank
        key=clip((bank+.18*ridges-.37)*1.63)**2
        rgb=colour(.026+bank*.028,(1.,.77,.74))+colour(key*.34,(1.,.61,.29))
        soft=clip(bank*1.52)*clip(1-v**2)*(.53 if i==0 else .24)
        soft*=clip((origin.z-z+70)/720.)
        cloud,level=_sheet(p['BANK'],'top%d'%i,x,y,z,rgb,soft)
        mov(cloud,'BANK')
        if i==0:
            hkey(level,'default_value',[(1,.39),(48,.63),(99,1.14),(158,1.91),(224,2.),(615,2.8)])
        else:
            level.default_value=.6

def _glints(p):
    # Glint block-in. A very small silver return on the lower edge of the trim,
    # with one hot core. GLASS will model its actual profile and reflection.
    import numpy as np
    def additive(o):
        t=o.data.materials[0].node_tree
        tr=next(n for n in t.nodes if n.type=='BSDF_TRANSPARENT')
        t.links.remove(tr.inputs[0].links[0])
        tr.inputs[0].default_value=(1.,1.,1.,1.)
    c=p['GLASS']
    u,v=np.meshgrid(np.linspace(-1.,1.,63),np.linspace(-1.,1.,31))
    core=np.exp(-75*u**2-110*v**2)
    lip=np.exp(-6*u**2-19*v**2)
    glow=np.exp(-17*u**2-6*v**2)
    x=.134*u
    rgb=(core[...,None]*[1.,.93,.75]+lip[...,None]*[.044,.028,.019]+
         glow[...,None]*[.014,.008,.004])
    f,level=_sheet(c,'sill',x,-.085*x-.002+.04*v*v,.02*x+.019*v,rgb,0*x+1)
    f.parent=jet()
    additive(f)
    hkey(level,'default_value',[(1,0.),(522,0.),(533,47.),(571,26.),(600,43.),(615,74.),(651,0.)])
    hkey(f,'location',[(h,sill(x)) for h,x in FLECK_PATH])
    # S4, a sketch of the afterglint. Patches lie on the tapered underside.
    # The HULL builder will place the return on the real joints and panels.
    u,v=np.meshgrid(np.linspace(-1.,1.,49),np.linspace(-1.,1.,17))
    for i,(station,h) in enumerate(KEEL_PASS):
        x=station+(3.8 if i in (0,5) else 5.9)*u
        w,k,cap=np.array([shared._hermite(shared._BODY,t) for t in x[0]]).T
        t=pi+.43-.014*i+.20*v
        y=(w+.0039)*np.sin(t)
        z=.5*(k+cap)+(.5*(cap-k)+.0039)*np.cos(t)
        warm=i/5.
        col=np.array([.41+.59*warm,.76-.06*warm,1.-.47*warm])
        rad=np.exp(-4.8*u*u-8*v*v)+np.exp(-17*u*u-33*v*v)*.42
        light,level=_sheet(p['HULL'],'keel%d'%i,x,y,z,rad[...,None]*col,u*0+1.)
        light.parent=jet()
        additive(light)
        hkey(level,'default_value',[(h-32,0.),(h-14,.041),(h,.213),(h+14,.065),(h+43,0.)],'BEZIER')
    # Approximate where the internal reflection will lie. Telescope and
    # tracking lens have different pupils, so switch on the cut.
    c=p['LIFE']
    u,v=np.meshgrid(np.linspace(-1.,1.,33),np.linspace(-1.,1.,33))
    g=np.exp(-6*(u*u+v*v))
    gh,level=_sheet(c,'echo',u,v,u*0,g[...,None]*np.array([.84,1.,.92]),g*0+1.)
    # Full transparency plus additive radiance.
    additive(gh)
    gh.parent=solar()
    _marker(c,(0,0,0),(2.,2.,.005),gh)
    points=[]
    for sid in ('S3','S4'):
        for f,po,q in shot_keys(sid):
            hot=solar_point(po,CONTACT_UNIT)-po
            x,y,z=q.inverted() @ hot
            ratio=1.68 if sid=='S3' else .51
            reflected=q @ V((-ratio*x,-ratio*y,z))
            off=Q.inverted() @ (reflected-SKY_D*U)
            points.append((hframe(sid,f),(off.x/SOLAR_R,off.y/SOLAR_R,.04)))
    hkey(gh,'location',points)
    hkey(gh,'scale',[(225,(.12,.12,1.)),(420,(.12,.12,1.)),(421,(.32,.32,1.))])
    hkey(level,'default_value',[(1,0.),(313,0.),(354,.019),(420,.031),(421,.019),(532,.014),(533,0.)])

def _blockout():
    p={rid:_group('PROXY_'+rid) for rid in IDS}
    _marker(p['FOIL'],(39,7.18,-.8),(16,11.2,1.6),jet())
    _marker(p['HULL'],(32.13,0,0),(48.22,TUBE_D,TUBE_D),jet())
    _marker(p['HULL'],(33,0,-1.48),(28,SPAN,2.24),jet())
    _marker(p['GLASS'],(5.09,-.77,0),(5.86,1.54,2.8),jet())
    _marker(p['RIM'],(0,0,0),(shared.HORIZON_HALF*2,)*3)
    _marker(p['CORONA'],(0,0,0),(16,16,.003),solar())
    _marker(p['VALLEY'],VALLEY_UNIT,VALLEY_SIZE,solar())
    _weather(p)
    _glints(p)

def build_base():
    sc=bpy.context.scene
    r=sc.render
    r.engine='CYCLES'
    sc.cycles.device='GPU'
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    # With only these three sources, avoid sample selection bias on the tube.
    sc.cycles.use_light_tree=False
    sc.cycles.max_bounces=6
    sc.cycles.transparent_max_bounces=14
    sc.cycles.sample_clamp_direct=0
    sc.cycles.sample_clamp_indirect=8
    r.resolution_x,r.resolution_y=RESOLUTION
    r.resolution_percentage=100
    r.fps=FPS
    r.fps_base=1.
    r.compositor_device='CPU'
    r.use_motion_blur=True
    r.motion_blur_shutter=.5
    sc.cycles.motion_blur_position='CENTER'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.view_settings.exposure=0
    sc.frame_start,sc.frame_end=1,216
    _cameras(_group('H_Cameras'))
    sc.camera=cam('S1')
    _common(_group('H_SHARED'))
    _illumination(sc,_group('H_Light'))
    _blockout()
    sc.frame_set(1)
