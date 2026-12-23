"""The question keeps falling. A short rise in the rear aisle.

From the sharp amber seconds down to the height return. Keep both time
banks, altitude records and plotters live through the cut handles.
"""
import math
import sys
import numpy as np
import bpy
from mathutils import Vector

import base
import filmlook


# Track marks at 1 and 61. Extend on both sides of the cut.
A = Vector((-4.453, -16.496, 1.375))
B = Vector((-4.557, -16.265, 1.507))
HIGH = Vector((-2.361, 0., 4.115))
LOW = Vector((-2.308, 0., 3.594))
LENS = 108.
STOP = 4.6


def _track(camera):
    data = camera.data
    camera.animation_data_clear()
    camera.constraints.clear()
    camera.rotation_mode = 'XYZ'
    data.animation_data_clear()
    data.sensor_fit = 'HORIZONTAL'
    data.sensor_width = 36.
    data.shift_x = data.shift_y = 0
    data.lens = LENS
    data.dof.focus_object = None
    data.dof.aperture_blades = 8
    for f in range(-10, 74):
        t = (f-1)/60.
        # Keep a corner of the fourth rank just below the data. The
        # head settles later than the rise, with travel through both cuts.
        u = .38*t + .62*(1.-max(0.,1.-t)**1.65)
        pos = A.lerp(B,u)
        point = HIGH.lerp(LOW,t + .32*t*(1.-t))
        axis = (point-pos).normalized()
        camera.location = pos
        camera.rotation_euler = axis.to_track_quat('-Z','Y').to_euler()
        camera.keyframe_insert(data_path='location',frame=f)
        camera.keyframe_insert(data_path='rotation_euler',frame=f)
        # Bias from the changing mask towards the arriving sample.
        s = min(1.,max(0.,(f-12.)/36.))
        mark = Vector((-1.72,-.008,4.693)).lerp(Vector(base.pen(f,'S1')),s*s*(3.-2.*s)*.8)
        data.dof.focus_distance = (mark-pos).dot(axis)
        data.dof.keyframe_insert(data_path='focus_distance',frame=f)
    filmlook.dof(camera,'medium',fstop=STOP)
    for owner in (camera, data):
        for curve in owner.animation_data.action.fcurves:
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'


def _trim(name, gain):
    # Scene lamps and projection bulbs. Preserve the original keyed signals.
    obj = bpy.data.objects.get(name)
    if obj and obj.type == 'LIGHT':
        obj.data.exposure += math.log2(gain)
        return
    for m in bpy.data.materials:
        if not (m.name.startswith(name) and m.use_nodes):
            continue
        for node in m.node_tree.nodes:
            if node.type in ('BSDF_PRINCIPLED','EMISSION'):
                socket = node.inputs['Strength' if node.type=='EMISSION' else 'Emission Strength']
                if not socket.is_linked:
                    socket.default_value *= gain


def _gate(texture, first, scale=(1.,1.,1.)):
    """Add a short leader to an existing projection. Its regular keys still
    control the slides from frame 1. All gates switch between exposures."""
    nt = texture.id_data
    uv = texture.inputs['Vector']
    link = uv.links[0].from_socket
    node = nt.nodes.new('ShaderNodeVectorMath')
    node.label = 'S1 | before the incoming call'
    node.operation = 'MULTIPLY_ADD'
    node.location = (texture.location.x-165,texture.location.y-270)
    node.inputs[1].default_value = scale
    nt.links.new(link,node.inputs[0])
    nt.links.new(node.outputs[0],uv)
    gate = node.inputs[2]
    for f, uvw in first + [(1,(0.,0.,0.))]:
        gate.default_value = uvw
        gate.keyframe_insert(data_path='default_value',frame=f-.5)
    path = gate.path_from_id('default_value')
    for fc in nt.animation_data.action.fcurves:
        if fc.data_path == path:
            for key in fc.keyframe_points:
                key.interpolation='CONSTANT'


def _clocks():
    # The two regular banks both start with a 30 slide. Their last digit
    # is live, the tens digit is normally a fixed mask for these 61 frames.
    board = sys.modules.get('region_board')
    if not board or not hasattr(board,'address'):
        return
    for bank in ('GET','GMT'):
        cells = sorted((ob for ob in bpy.data.objects
                        if ob.name.startswith(('BOARD_'+bank+'_Digits_', 'BOARD_'+bank+'_Step'))),
                       key=lambda ob:ob.location.x)
        if len(cells)<2 or '_Digits_3' not in cells[-2].name:
            continue
        for ob,previous,current in zip(cells[-2:],'29','30'):
            slot = ob.material_slots[0]
            if current=='3':
                mat=slot.material.copy()
                mat.name='S1_'+bank+'_tens'
                slot.link='OBJECT'
                slot.material=mat
            tex=next((n for n in slot.material.node_tree.nodes if n.type=='TEX_IMAGE'
                      and n.image and n.image.name.startswith('BOARD_Monogram')),None)
            if tex:
                delta=Vector(board.address(previous))-Vector(board.address(current))
                _gate(tex,[(-23,delta)])


def _leader(material, name, first):
    # Append one row of earlier samples in the same packed format. Keep all
    # in-shot texels intact and rescale the reader to the longer strip.
    m = bpy.data.materials.get(material)
    if not m:
        return
    tex = next((n for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image
                and n.image.name==name),None)
    if not tex:
        return
    w,h=tex.image.size
    dh,dw=first[0][1].shape[:2]
    if w < dw*len(first) or w%dw or h%dh:
        return
    rgba=np.ones((h+dh,w,4),dtype=np.float32)
    tex.image.pixels.foreach_get(rgba[:h].ravel())
    keys=[]
    for i,(f,frame) in enumerate(first):
        rgba[h:,dw*i:dw*(i+1),:3]=frame
        keys.append((f,(i*dw/w,h/(h+dh),0.)))
    im=bpy.data.images.new('S1_'+name,w,h+dh,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    tex.image=im
    _gate(tex,keys,(1.,h/(h+dh),1.))


def _table():
    # One continuous half-second record on the adjacent projection. Slide
    # the aperture over one strip of figures so even the oldest count seen
    # through the lens descends on the same beat as the newest.
    w = sys.modules.get('region_wings')
    if not w or not bpy.data.objects.get('WINGS_Descent'):
        return
    nt=bpy.data.materials['WINGS_EMIT_Descent'].node_tree
    tex={node.image.name.split('_')[-1]:node for node in nt.nodes
         if node.type=='TEX_IMAGE' and node.image}
    x,y=w.OFFSET[1]
    n=w.SIZE[1]
    g=w.Film(n,(.585,0,.96,.082+y),plate=1)
    g.text(w.LABELS[1][3][-1]+x+.018,y+.047,'GET '+base.clock(-7,'S1'),.0139,.638,'R',.918,.146)
    data=1.-w.spectral_ink(w.projected_ink(g),g)
    _leader('WINGS_EMIT_Descent','WINGS_Descent_GET',[(-23,data)])
    tex['GET'].outputs[0].links[0].to_node.inputs[0].default_value=.99

    # Keep the same frosted screen, arc light, optics, letterforms and
    # heading. Space the program number clear of the title at the cut edge.
    form=w.Film(n,plate=1)
    w.format_strip(form,1)
    form.a[:round(n*.079)]=0.
    form.text(x+.062,y+.045,'LM POWERED DESCENT',.0162,.89,pitch=.87,weight=.16)
    form.text(x+.48,y+.045,'P63',.0188,.87,pitch=.89,weight=.16)
    w.light_rule(form,.412,.87,.194,.285,.05)
    ink=w.spectral_ink(w.projected_ink(form),form)
    paper=w.blank(1)
    u=(np.arange(n,dtype='f')+.5)/n
    paper*=1.+.157*np.exp(-((u-.727)/.21)**2-((u[:,None]-.176)/.10)**2)
    rgb=paper[:,:,None]*(1.-.98*ink)*np.array((.59,.665,.626),'f')
    tex['Slide'].image=w.packed('S1_plate', w.pinhole(w.light_leak(rgb,1),1))

    # The idiosyncrasies of each impression follow its line over the
    # plate. Integer offsets keep the lines from going soft as they step.
    ticks=list(range(-23,w.LAST+1,12))
    rows=20
    pitch=round(n*w.ROW_STEP[1])
    top=round(n*(y+.162))-14
    h=pitch*(rows+len(ticks)-1)
    film=w.Film(n,(0,0,1,h/n),plate=1)
    for j in range(rows+len(ticks)-1):
        f=ticks[-1]-j*12
        yy=(14+j*pitch)/n
        w.print_vector(film,1,f,yy,.905+.033*math.sin(j*2.63))
    ink=w.spectral_ink(w.projected_ink(film),film)
    tex['Current'].image=w.packed('S1_register',1.-ink)

    # Repurpose the original crop and exposure nodes, omitting the
    # redundant second read. The projector's own lamp drift stays live.
    current=tex['Current'].outputs[0].links[0].to_node
    retained=tex['Retained'].outputs[0].links[0].to_node
    for connection in list(retained.outputs[0].links):
        nt.links.new(current.outputs[0],connection.to_socket)
    gate=tex['Current'].inputs[0].links[0].from_node
    cap=gate.inputs[0].links[0].from_node
    origin=cap.inputs[0].links[0].from_node.inputs[0].links[0].from_node
    origin.inputs[1].default_value=(0.,top/n,0.)
    cap.inputs[1].default_value=(1.,(pitch*rows-1)/n,0.)
    gate.inputs[1].default_value=(1.,n/h,0.)
    offset=gate.inputs[2]
    density=current.inputs[0]
    act=nt.animation_data.action
    path={s.path_from_id('default_value') for s in (offset,density)}
    for fc in list(act.fcurves):
        if fc.data_path in path:
            act.fcurves.remove(fc)
    for j,f in enumerate(ticks):
        offset.default_value[1]=(len(ticks)-1-j)*pitch/h
        offset.keyframe_insert(data_path='default_value',index=1,frame=f-.5)
        for dt,d in ((0,.992),(1,.97),(3,.941)):
            density.default_value=d
            density.keyframe_insert(data_path='default_value',frame=f-.5+dt)
    for fc in act.fcurves:
        if fc.data_path in path:
            for key in fc.keyframe_points:
                key.interpolation='CONSTANT'


def _retrace(p,tail,frames):
    """Refresh a row of old contacts in the light of the travelling pen.

    A 300 ft fall would vanish under the wire itself at 5,000 ft/div.
    Re-expose the *history* behind the current point, one small strike at
    a time. Neither the full-size tracking wire nor the continuously
    extending end of the yellow curve is displaced from its actual fix.
    """
    times=(169,182,197,215,234,251,269,286,302,315)
    pts=[p._point(0,t) for t in times]
    gates=frames+p._schedule()
    seam=p.START-8
    track=[p._point(0,base.seconds(f,'S1')+base.PDI_BACK) for f in gates]
    x=min(u for u,v in pts)-.105
    z=min(v for u,v in track)-.045
    width=max(u for u,v in track)-x+.055
    height=max(v for u,v in pts)-z+.09
    w,h=math.ceil(width*864),math.ceil(height*864)
    size=math.ceil(math.sqrt(len(gates)))
    dims=(x,z,width,height,w,h)
    fixed=p.Plate(*dims)
    field=p._transmission(fixed)
    p._trace(fixed,0,seam,p.START)
    film=p.Plate(x,z,width*size,height*size,w*size,h*size)
    keys=[]
    for k,f in enumerate(gates):
        tile=p.Plate(*dims)
        end=base.seconds(f,'S1')+base.PDI_BACK
        p._trace(tile,0,seam,end)
        tile.plate-=fixed.plate
        p._receipts(tile,0,end)
        # Pale second impressions track the already exposed yellow line.
        # Their light decays to a fine blue-white registration mark.
        for j,(u,v) in enumerate(pts[:k+1]):
            age=k-j
            q=math.exp(-1.32*age)
            # Bias to the clear, high side of the line, closing the
            # separation as the old track meets the live return.
            dx=(.027+.004*math.sin(1.7*j))*(1.-.43*(j/9.)**3)
            dz=.012+.004*math.cos(2.3*j)
            tile.mark(u+dx,v+dz,.025+.038*q,.245+1.85*q,.0046+.0024*q,
                      .062*math.cos(j*1.8),.74,.10)
            if age<3:
                tile.line((u+dx,v+dz),(u+dx,v+dz),.052,.193*q)
        tile.expose('92DEFF',p.SCALE)
        if k<len(times):
            for j in range(times[k]-17,times[k]+1):
                gain=math.exp((j-times[k])*.165)
                tile.line(p._point(0,j-1,1),p._point(0,j,1),.008,1.35*gain,.145)
            tile.expose('FFE390',p.SCALE)
        r,c=divmod(k,size)
        film.plate[h*r:h*(r+1),w*c:w*(c+1)]=tile.plate*field[:,:,None]
        keys.append((f-.5,(c/size,r/size,0.)))
    nt=tail.active_material.node_tree
    tex=next(n for n in nt.nodes if n.type=='TEX_IMAGE')
    tex.image=film.image('S1_history')
    gate=tex.inputs[0].links[0].from_node
    nt.animation_data_clear()
    p._key(nt,gate.inputs[1],'default_value',keys)
    for v,loop,(a,b) in zip(tail.data.vertices,tail.data.uv_layers.active.data,
                            ((0,0),(1,0),(1,1),(0,1))):
        v.co.x=x+a*width
        v.co.z=z+b*height
        loop.uv=(a/size,b/size)
    tail.data.update()


def _projection():
    # Less even transmission at the corners. Open the red and yellow
    # records a little against the colder ruling. Work in the packed
    # square-root exposure so the shutter and lamp curves stay untouched.
    mat=bpy.data.materials.get('PLOT_EMIT_Diffuser')
    if not mat:
        return
    tex=next(n for n in mat.node_tree.nodes if n.type=='TEX_IMAGE')
    w,h=tex.image.size
    buf=np.empty((h,w,4),'f')
    tex.image.pixels.foreach_get(buf.ravel())
    x=np.linspace(-1.,1.,w,dtype='f')[None,:]
    y=np.linspace(-1.,1.,h,dtype='f')[:,None]
    for j in range(0,h,64):
        v=y[j:j+64]
        row=buf[j:j+64,:,:3]
        # Each half has a separate projector centred slightly off-axis.
        r2=((x+.51)*2.)**2+(v-.096)**2
        red=np.clip(6.*(row[:,:,0]-row[:,:,2]-.05),0.,1.)
        gain=np.clip(1.034-.048*r2,.78,1.034)
        row[:]*=np.sqrt(gain+.43*red)[:,:,None]
    np.minimum(buf,1.,out=buf)
    plate=bpy.data.images.new('S1_LP0317',w,h,alpha=False)
    plate.colorspace_settings.name='Non-Color'
    plate.pixels.foreach_set(buf.ravel())
    plate.update()
    plate.pack()
    tex.image=plate


def _traces():
    # Continue the seven-frame sampling on the two previous gates. Heights
    # and velocities come from the same timebase as the builder's reticles.
    p = sys.modules.get('region_plot')
    if not p or not bpy.data.objects.get('PLOT_Cross') or p._schedule()[0]<1:
        return
    frames = [1-2*p.PERIOD,1-p.PERIOD]
    for i,names in enumerate((('Cross','HeightScatter','HeightTail'),
                              ('Velocity','SpeedScatter','VelocityTail'))):
        for halo,name in enumerate(names[:2]):
            ob = bpy.data.objects.get('PLOT_'+name)
            if not ob:
                continue
            for f in frames:
                ob.location=p.TIP[i](f)
                ob.keyframe_insert(data_path='location',frame=f-.5)
            for fc in ob.animation_data.action.fcurves:
                if fc.data_path=='location':
                    for k in fc.keyframe_points:
                        if k.co.x<0: k.interpolation='CONSTANT'
            nt=ob.active_material.node_tree
            gate=next((n for n in nt.nodes if n.label=='Fresh return'),None)
            if gate:
                light=gate.inputs['Scale']
                for f,v in p._energy(i,frames+[1],halo):
                    if f<7:
                        light.default_value=v
                        light.keyframe_insert(data_path='default_value',frame=f)
        tail=bpy.data.objects.get('PLOT_'+names[-1])
        if not tail:
            continue
        if i==0:
            _retrace(p,tail,frames)
            continue
        x,_,z=tail.data.vertices[0].co
        dx,_,dz=tail.data.vertices[2].co-tail.data.vertices[0].co
        m=math.ceil(math.sqrt(len(p._schedule())))
        atlas=bpy.data.images.get(tail.name)
        if not atlas:
            continue
        w,h=atlas.size
        dims=x,z,dx,dz,w//m,h//m
        fixed=p.Plate(*dims)
        field=p._transmission(fixed)
        p._trace(fixed,i,p.START-8,p.START)
        tiles=[]
        for f in frames:
            tile=p.Plate(*dims)
            end=base.seconds(f,'S1')+base.PDI_BACK
            p._trace(tile,i,p.START-8,end)
            tile.plate-=fixed.plate
            p._receipts(tile,i,end)
            tiles.append((f,np.sqrt(np.clip(tile.plate*field[:,:,None]/p.SCALE,0.,1.))))
        _leader(tail.active_material.name,tail.name,tiles)


def _covers():
    # The retainers already have a little play. Turn the rim and fibre
    # shoe with the spring about the fixed slotted screw in each rail.
    board=sys.modules.get('region_board')
    if not board:
        return
    for i,delta in enumerate((-.85,1.92,-1.79,1.95,-1.82),4):
        bank=i//2
        pitch=base.BOARD_SIDE/3 if bank==2 else base.CLOCK_PITCH
        u=base.CLOCK_U[bank]+(-1 if i%2==0 else 1)*((pitch-.128)/2-.058)
        u+=board.SHIFTED.get(bank,0.)
        pivot=Vector(base.wall(u,base.CLOCK_Z-base.CLOCK_H/2-.011,-.05))
        for name in ('Cork pad','Retaining clip','Turned lip'):
            ob=bpy.data.objects.get('BOARD_%s.%03d'%(name,i))
            if ob and (ob.location-pivot).length < .08:
                old=ob.rotation_euler.to_matrix()
                ob.rotation_euler.y+=math.radians(delta)
                ob.location=pivot+ob.rotation_euler.to_matrix() @ old.transposed() @ (ob.location-pivot)

    # Work in the original packed wipe map. Leave the clean line of sight
    # through the centre, let the residue catch the fluorescent reflection.
    mat=bpy.data.materials.get('BOARD_Safety glass')
    if not mat:
        return
    nodes=mat.node_tree.nodes
    tex=next(n for n in nodes if n.type=='TEX_IMAGE' and n.image)
    w,h=tex.image.size
    data=np.empty((h,w,4),'f')
    tex.image.pixels.foreach_get(data.ravel())
    data[:,:,0]*=2.05
    data[:,:,1]*=1.56
    # An interrupted wipe on the GET cover, running out to a return of
    # the rag at the upper channel. Same grain scale as the original map.
    pane=data[h//3:2*h//3]
    x=np.linspace(-.96,.96,w,dtype='f')[None,:]
    z=np.linspace(-.308,.308,h//3,dtype='f')[:,None]
    q=z-.211+.305*(x-.77)**2+.0013*np.sin(x*63+z*4.)
    film=np.exp(-((x-.59)/.29)**2-(q/.046)**2)
    film*=.48+.27*np.cos(742*q)+.17*np.cos(1297*q+5*x)+.08*np.sin(x*137)
    rng=np.random.default_rng(1202)
    film*=rng.uniform(.38,1.62,size=film.shape).astype('f')
    pane[:,:,0]+=.117*film
    pane[:,:,1]+=.129*film
    np.minimum(data[:,:,:2],.45,out=data[:,:,:2])
    im=bpy.data.images.new('S1_ClockGlass',w,h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    tex.image=im
    for node in nodes:
        if node.type=='TEX_NOISE':
            node.inputs['Detail'].default_value=3.
        elif node.bl_idname=='ShaderNodeBsdfAnisotropic':
            node.inputs['Color'].default_value=(.284,.335,.406,1.)


def _light(sc):
    # Preserve all native filament and projector variation under these gains.
    for name,gain in (
        ('BOARD_EMIT_TBS_', .47),
        ('BOARD_EMIT_GMT_', .52),
        ('BOARD_EMIT_GET_Scale', .70),
        ('BOARD_EMIT_GET_Digits', 1.16),
        ('BOARD_EMIT_GET_Step', 1.31),
        ('BOARD_EMIT_GET_Dots', .90),
        ('WINGS_EMIT_Descent', .97),
        ('PLOT_EMIT_Diffuser', .634),
        ('PLOT_EMIT_HeightScatter', 1.36),
        ('PLOT_EMIT_Cross', 1.08),
        ('PLOT_EMIT_SpeedScatter', 1.36),
        ('LOOK_Brow', .34), ('LOOK_Fascia', .28),
        ('ROOM_LAMP_Strip_1', .46),
        ('ROOM_LAMP_Strip_2', .56),
        ('ROOM_LAMP_Strip_3', .78),
        ('ROOM_LAMP_Strip_4', .50),
        ('LOOK_StripRear', .80),
        ('LOOK_GlassReturn', .60),
    ):
        _trim(name,gain)

    def lamp(name,pos,target,dims,power,color,spread):
        light=bpy.data.lights.new('S1_'+name,'AREA')
        light.shape='RECTANGLE'
        light.size, light.size_y=dims
        light.color = color
        light.energy=power
        light.spread=math.radians(spread)
        light.cycles.max_bounces=1
        ob=bpy.data.objects.new(light.name,light)
        sc.collection.objects.link(ob)
        ob.location=pos
        ob.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        return ob

    # Front trough in the upper glass, grazes the painted reveal. White
    # balance is the same as the equipment in look.py. Separate warm bounce
    # along the chrome lip from the seconds bank just behind the cover.
    lamp('Header',(-2.854,-.69,5.56),(-1.87,-.04,4.78),(1.26,.073),
         .344,(.84,1.,.86),76)
    lamp('Reflection',(-.914,-3.64,5.832),(-2.3,-.01,4.7),(.94,.034),
         .46,(.71,.95,1.),145)
    lamp('Louvre',(.18,-1.155,5.21),(-1.37,-.05,4.65),(1.72,.25),
         1.50,(1.,.875,.72),76)
    lamp('Bounce',(-1.835,-.082,4.544),(-1.835,-.039,4.435),(.865,.065),
         .115,(1.,.26,.035),110)
    # The narrower numeral 1 passes less amber through the mask. The
    # reflected sliver on the sill follows the change and thermal rise.
    spill = lamp('Seconds',(-1.324,-.068,4.584),(-1.332,-.036,4.440),
                 (.115,.058),.05,(1.,.259,.042),90).data
    for second,power in ((29,.052),(30,.065),(31,.033),(32,.055),(33,.051)):
        f = base.at_second(second,'S1')
        for offset,gain in ((0,.77),(1,.95),(3,1.),(23,1.)):
            spill.energy = power*gain
            spill.keyframe_insert(data_path='energy',frame=f+offset)
    for fc in spill.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
    sc.view_settings.exposure+=.085


def apply():
    sc=bpy.context.scene
    _track(sc.camera)
    _light(sc)
    _clocks()
    _table()
    _traces()
    _projection()
    _covers()
    filmlook.motion_blur(sc)
    sc.frame_set(sc.frame_current)
