"""S3. One voice circuit. Coordinates measured from the key centre on the shelf."""
import math
import bpy
from mathutils import Vector
import base
import filmlook
import shared

LENS = 85.
STOP = 17.5
# Frame width at the cap, azimuth from operator, elevation, image marks.
START = (.185, 19.4, 38.7, .521, .526)
END = (.152, 15.5, 36.5, .545, .470)


def _smooth(t):
    u = min(max(t, 0.), 1.)
    return u*u*(3-2*u)


def _interpolate(ob):
    for fc in ob.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'


def _detent():
    """One degree of freedom for the push bar, key, spring and pilot.
    Keep pressure on the stop. A fraction of a mm of felt rebound survives.
    """
    stroke = {14.:.039, 14.55:.116, 15.:.205, 16.:.46, 17.:.819}
    slide = bpy.data.objects.get('TALK_Carriage')
    spring = bpy.data.shape_keys.get('TALK_Travel')
    for data,up,travel in ((slide,base.ORIGIN[2],-base.KEY_THROW),(spring,0.,1.)):
        if data and data.animation_data:
            for fc in data.animation_data.action.fcurves:
                if data==slide and (fc.data_path!='location' or fc.array_index!=2):
                    continue
                fc.keyframe_points.insert(13.,up)
                for k in fc.keyframe_points:
                    f=round(k.co.x,2)
                    if f in stroke:
                        k.co.y=up+stroke[f]*travel
                    k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
                fc.update()
    # Close the circuit at the foot of the stroke. Don't mask the
    # downward travel with an early green flash on the side of the stem.
    mat=bpy.data.materials.get('TALK_EMIT_Opal')
    spill=bpy.data.lights.get('TALK_LAMP_Spill')
    for data in (mat.node_tree if mat else None, spill):
        if data and data.animation_data:
            for fc in data.animation_data.action.fcurves:
                if fc.data_path=='energy' or 'inputs[' in fc.data_path:
                    for k in fc.keyframe_points:
                        if k.co.x==17.:
                            k.co=(17.42,0.)
                    fc.update()


def _handles(point):
    """Arrive at the beginning of the drawn line, then hover after the cut.
    Leave the tangent at zero on the curve that writes the mark.
    """
    if point is None or not point.animation_data or not point.animation_data.action:
        return
    for fc in point.animation_data.action.fcurves:
        if not fc.keyframe_points:
            continue
        keys=fc.keyframe_points
        i=fc.array_index
        end,height=keys[-1].co
        if fc.data_path=='rotation_euler':
            if 87<=end<95:
                keys.insert(102,height+(.0009,-.0008,.00065)[i])
            if keys[0].co.x==0:
                keys.insert(-12,keys[0].co.y+(.011,-.004,-.019)[i])
            fc.update()
            continue
        if fc.data_path!='location':
            continue
        if 87<=end<95:
            keys.insert(102,height+(.00009,-.00009,.00011)[i])
        if keys[0].co.x==0:
            origin=keys[0].co.y
            for f,delta in [(-2,(-5.72,-.93,.83)),(-6,(-10.91,-3.3,4.8)),
                            (-12,(-12.72,-4.25,5.31))]:
                k=keys.insert(f,origin+.001*delta[i])
                k.interpolation='BEZIER'
                k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
        fc.update()


def _camera(s):
    cam=s.camera
    data=cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.constraints.clear()
    cam.rotation_mode='XYZ'
    data.lens=LENS
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36.
    data.shift_x=data.shift_y=0
    data.dof.focus_object=None
    data.dof.aperture_blades=8
    # Start with the kit's close lens. At nearly 1:4 a whole corner
    # of the moulded cover fell soft at the usual f/11 limit.
    filmlook.dof(cam,'close',fstop=11.)
    data.dof.aperture_fstop=STOP

    mark=Vector(base.SUBJECT['S3'])
    graphite=bpy.data.objects.get('NOTES_Point')
    _handles(graphite)
    slide=bpy.data.objects.get('TALK_Carriage')

    def pos_at(ob,f,fallback):
        if ob and ob.animation_data and ob.animation_data.action:
            p=ob.location.copy()
            for fc in ob.animation_data.action.fcurves:
                if fc.data_path=='location':
                    p[fc.array_index]=fc.evaluate(f)
            return p
        return fallback

    # Creep up to the writing, settle through contact, then ride in
    # on the closed circuit. The plate stays fixed while the bar drops.
    for f in range(-12,101):
        u=max(0.,(f-22)/86.)
        t=.13*_smooth((f+23)/35)+.87*u*u*(6.-8.*u+3.*u*u)
        w,az,el,x,y = (a+(b-a)*t for a,b in zip(START,END))
        a,b = math.radians(az),math.radians(el)
        axis=Vector((-math.sin(a)*math.cos(b),math.cos(a)*math.cos(b),-math.sin(b)))
        q=axis.to_track_quat('-Z','Y')
        cam.rotation_euler=q.to_euler()
        cam.location = mark - axis*(w*LENS/36.) + q @ Vector(((.5-x)*w,(y-.5)*w*9/16,0))
        cam.keyframe_insert(data_path='location',frame=f)
        cam.keyframe_insert(data_path='rotation_euler',frame=f)
        pencil=pos_at(graphite,f,Vector(base.cue(*base.PENCIL_TIP)))
        key=pos_at(slide,f,mark-Vector((0,0,base.KEY_Z))) + Vector((0,0,base.KEY_Z-.00065))
        # Focus follows the writing flat through frame six and reaches
        # the apparent plane of the buried ink before the switch moves.
        focus=pencil.lerp(key,_smooth((f-6.)/7.))
        data.dof.focus_distance=(focus-cam.location).dot(axis)
        data.dof.keyframe_insert(data_path='focus_distance',frame=f)
    for ob in (cam,data):
        _interpolate(ob)


def _trim(name,stops):
    ob=bpy.data.objects.get(name)
    if ob and ob.type=='LIGHT':
        ob.data.exposure+=stops


def _bounce(s,name,source,aim,size,power,colour,beam):
    # Narrow reflections of a lit surface under the console overhang.
    tag='S3_'+name
    light=bpy.data.lights.new(tag,'AREA')
    light.shape='RECTANGLE'
    light.size,light.size_y=size
    light.energy=power
    light.color=colour
    light.spread=math.radians(beam)
    light.cycles.max_bounces=1
    ob=bpy.data.objects.new(tag,light)
    s.collection.objects.link(ob)
    ob.location=base.cue(*source)
    ob.rotation_euler=(Vector(aim)-Vector(source)).to_track_quat('-Z','Y').to_euler()
    return light


def _light(s):
    s.view_settings.exposure-=.075
    # Let the hand and shoulder outside frame shade the desk, preserving
    # the light from the local practicals and the coloured pilot.
    seen=set()
    for ob in s.objects:
        if ob.name.startswith('RACKS_') and ob.name.endswith('_Wire_clip'):
            ob.hide_render=True
        if ob.type=='LIGHT' and not ob.name.startswith(('TALK_','LOOK_Pencil','LOOK_Filament','LOOK_SecondTube')):
            if ob.data not in seen:
                _trim(ob.name,-1.20)
                seen.add(ob.data)
    _trim('LOOK_Filament',-1.20)
    _trim('LOOK_SecondTube',.09)
    _trim('TALK_LAMP_Spill',1.30)
    _bounce(s,'Task return',(-.134,-.050,.057),(.006,-.008,.037),
            (.054,.013),.0076,(1.,.67,.39),55)
    _bounce(s,'Tube edge',(.075,.150,.146),(.046,-.015,.035),
            (.072,.012),.0032,(.35,.76,1.),39)
    _bounce(s,'Console rim',(-.108,.139,.165),(-.052,-.020,.026),
            (.083,.012),.0068,(.41,.75,1.),55)
    _bounce(s,'Cotton bounce',(.066,-.125,.109),(.01,-.01,.037),
            (.130,.068),.0092,(1.,.88,.73),60)
    _bounce(s,'Hood return',(-.026,.125,.180),(-.088,.090,.019),
            (.067,.017),.0030,(1.,.55,.285),52)
    _bounce(s,'Jack return',(-.028,-.099,.062),(.006,-.007,.033),
            (.045,.006),.0014,(1.,.79,.57),43)
    silk=bpy.data.materials.get('LIFE_EMIT_Silk')
    if silk and silk.use_nodes:
        for node in silk.node_tree.nodes:
            if node.type=='EMISSION':
                node.inputs['Strength'].default_value*=1.45
    lamp=bpy.data.objects.get('LOOK_Pencil')
    if lamp and lamp.type=='LIGHT':
        # The listener leans over the sheet. Preserve any new exposure
        # animation if a later pass takes over the same channel.
        d=lamp.data
        # Unmask a wider length of the task strip. A larger apparent
        # source softens both the edge of the pool and the shaft shadow.
        d.size,d.size_y=.083,.043
        d.spread=math.radians(22)
        d.energy=.0102
        lamp.rotation_euler=(Vector(base.cue(.027,.046,.014))-lamp.location).to_track_quat('-Z','Y').to_euler()
        if d.animation_data and d.animation_data.action:
            if any(fc.data_path=='exposure' for fc in d.animation_data.action.fcurves):
                return
        e=d.exposure
        for f,shift in [(-12,.86),(5,1.),(10,.64),(19,-1.48),(29,-2.18),(73,-2.35),(100,-2.09)]:
            d.exposure=e+shift
            d.keyframe_insert('exposure',frame=f)


def _wear_map(name, edit):
    """Finish the insert's own packed linear maps, in their original UVs."""
    import numpy as np
    im=bpy.data.images.get('TALK_'+name)
    if im is None:
        return
    w,h=im.size
    buf=np.empty((h,w,4),np.float32)
    im.pixels.foreach_get(buf.ravel())
    edit(buf)
    im.pixels.foreach_set(buf.ravel())
    im.update()
    im.pack()


def _ink(buf):
    # Diffusion under the printed edge, about .17 mm to either side.
    # The green channel holds the pinholes in the old screen ink.
    import numpy as np
    a=buf[:,:,0]
    for axis in (0,1):
        layer=a.copy()
        for i in (1,2,3):
            layer=(np.roll(layer,i,axis)+layer+np.roll(layer,-i,axis))/3.
        a[:]=layer
    a[:]=np.minimum(1.,a*1.78)
    buf[:,:,1]*=1.55


def _drags(buf):
    """Thin, broken scratches under the cord, away from the editorial line.
    Reuse the enamel map's relief, lifted paint and broad polish channels.
    """
    import numpy as np
    rng=np.random.default_rng(33853)
    # Trail ends in mm, bow, half-width and surviving fraction of the mark.
    x=np.arange(12*48,12*103)[None,:]
    y=np.arange(12*28,12*78)[:,None]
    patch=buf[12*28:12*78,12*48:12*103,:3]
    for ax,ay,bx,by,bow,r,strength in (
        (-89.,-32.,-51.,-20.4,1.77,.094,.28),
        (-79.,-27.,-66.,-22.5,.27,.058,.26),
        (-57.,-25.,-49.,-30.8,.42,.057,.39),
        (-57.,-24.4,-52.,-28.4,.31,.047,.24),
        (-56.,-15.,-49.,-8.7,-.31,.096,.28),
        (-70.,-41.,-62.,-32.4,-.36,.068,.21),
        (-91.,-11.,-64.,-4.4,.98,.073,.37)):
        dx,dy=bx-ax,by-ay
        length=math.hypot(dx,dy)
        a,b=(x+.5)/12-146-ax,(y+.5)/12-71-ay
        t=(a*dx+b*dy)/(length*length)
        def drift(n):
            return np.interp(t,np.linspace(0.,1.,n),rng.uniform(-1.,1.,n))
        k=(dx*b-dy*a)/length-4.*t*(1.-t)*bow-.041*drift(14)-.018*drift(71)
        pressure=np.clip(6.*t*(1.-t),0.,1.)*strength*(.89+.52*drift(11))
        drag=pressure*(.47+.53*drift(150))*(1.+.48*drift(42))
        patch[:,:,0]+=drag*np.exp(-(k/r)**2)
        patch[:,:,1]+=drag*.62*np.exp(-((k+.95*r)/r)**2)
        patch[:,:,2]+=pressure*np.exp(-(k/(6.*r))**2)


def _finish_insert():
    # The existing reflector model uses (h² / (h² + r²)) raised to a
    # cosine power. Bring its filament a little closer to the opal.
    mat=bpy.data.materials.get('TALK_EMIT_Opal')
    if mat:
        for n in mat.node_tree.nodes:
            if n.type=='MATH' and n.operation in {'ADD','DIVIDE'}:
                for v in n.inputs[:2]:
                    if not v.is_linked and abs(v.default_value-30.15)<.001:
                        v.default_value=21.6
            if n.type=='MIX_RGB' and not n.inputs[1].is_linked:
                if abs(n.inputs[1].default_value[1]-.067)<.0001:
                    n.inputs[1].default_value=(.001,.040,.010,1.)
                    n.inputs[2].default_value=(.592,2.19,.327,1.)
                elif abs(n.inputs[1].default_value[1]-.0356)<.0001:
                    # Unilluminated opal still scatters incident light.
                    n.inputs[1].default_value=shared._rgba('34513C')
                    n.inputs[2].default_value=shared._rgba('718361')
        _wear_map('Ink perimeter',_ink)
        _wear_map('Contact trails',_drags)
    tape=bpy.data.materials.get('LIFE_Friction_tape')
    if tape:
        for n in tape.node_tree.nodes:
            if n.type=='MIX_RGB':
                n.inputs[1].default_value=shared._rgba('8C4936')
                n.inputs[2].default_value=shared._rgba('BF835F')
    # Make the work of a polishing cloth legible at glancing angles.
    # Retain the same photographed wear and all of its surface relief.
    panel=bpy.data.materials.get('TALK_Wrinkle enamel')
    if panel:
        for n in panel.node_tree.nodes:
            if n.type=='MAP_RANGE':
                low,high=n.inputs[3:5]
                for original,start,end in ((.592,.536,.366),(.78,.644,1.30),(-.132,-.164,.168)):
                    if abs(low.default_value-original)<.001:
                        low.default_value,high.default_value=start,end
                        break


def apply():
    s=bpy.context.scene
    f=s.frame_current
    _detent()
    _camera(s)
    _light(s)
    _finish_insert()
    samples=s.cycles.samples
    filmlook.quality(s,'close')
    s.cycles.samples=samples
    # Keep paths through both sides of the acrylic and the tray.
    s.cycles.max_bounces=6
    s.cycles.glossy_bounces=3
    s.cycles.transmission_bounces=6
    s.cycles.diffuse_bounces=1
    s.cycles.denoising_input_passes='RGB_ALBEDO'
    filmlook.motion_blur(s)
    s.frame_set(f)
