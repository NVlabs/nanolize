"""S6 • What the house sees. Local time in frames."""
from math import asin, atan, atan2, cos, hypot, pi, sin, sqrt
import bpy
import filmlook
from mathutils import Vector

# The centre of the outside reveal. Compose from the aperture outwards.
PORT = (-.746, .176, 1.157)
LENS = 23.
START = ((2.355, 6.66, -1.556), .321, .416)
END   = ((2.121, 6.47, -1.458), .306, .428)


def angles(pos, lens, x, y):
    """Level horizon, no shift. x and y are fractions from top left."""
    X, Y, Z = pos[0]-PORT[0], pos[1]-PORT[1], PORT[2]-pos[2]
    px, py = (x-.5)*36/lens, (.5-y)*20.25/lens
    depth = sqrt((X*X + Y*Y + Z*Z)/(1 + px*px + py*py))
    yaw = atan2(X,Y) - asin(px*depth/hypot(X,Y))
    pitch = atan2(Z,X*sin(yaw) + Y*cos(yaw)) - atan(py)
    return (pi/2+pitch, 0., pi-yaw)


def camera(sc, start=START, end=END, lens=LENS, focus=5.16, stop=4.8):
    ob = sc.camera
    data = ob.data
    ob.animation_data_clear()
    data.animation_data_clear()
    ob.rotation_mode = 'XYZ'
    data.sensor_width = 36
    data.lens = lens
    data.dof.focus_object = None
    data.dof.focus_distance = focus
    print('S6 focus', filmlook.dof(ob,'medium',stop))
    for f, (pos, x, y) in ((1,start), (112,end)):
        ob.location = pos
        ob.rotation_euler = angles(pos,lens,x,y)
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_euler',frame=f)
    # Already creeping forward at the cut. Let the carriage coast nearly
    # to rest as the chair clears, with one or two pixels of tripod drift.
    for fc in ob.animation_data.action.fcurves:
        a, b = fc.keyframe_points
        travel = b.co.y - a.co.y
        for k in (a,b):
            k.interpolation = 'BEZIER'
            k.handle_left_type = k.handle_right_type = 'FREE'
        a.handle_right = (38, a.co.y + travel*.41)
        b.handle_left = (75, b.co.y - travel*.049)
        if fc.data_path == 'rotation_euler' and fc.array_index in (0,2):
            noise = fc.modifiers.new('NOISE')
            noise.strength = .00058
            noise.scale = 32 + 8*fc.array_index
            noise.phase = 28.45 + 7.7*fc.array_index
            noise.depth = 1
    sc.frame_set(sc.frame_current)


def area(sc, name, loc, aim, size, power, color):
    ld = bpy.data.lights.new('S6_'+name,'AREA')
    ld.shape = 'RECTANGLE'
    ld.size, ld.size_y = size
    ld.color = color
    ld.energy = power
    ld.cycles.max_bounces = 1
    ob = bpy.data.objects.new(ld.name,ld)
    sc.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    return ob


def trim(name, stops):
    ob = bpy.data.objects.get(name)
    if ob and ob.type == 'LIGHT':
        ob.data.exposure += stops


def light(sc):
    # The spill off the live glass catches the crowns of the last few rows.
    plate = area(sc, 'Plate scatter',(-.746,.169,1.18),(.32,3.46,-1.48),
                 (.21,.112),34.5,(.63,.79,1.))
    plate.data.spread = 2.02
    # Warm light from the work lamp on the splay of the lookout.
    area(sc, 'Lookout',(.036,.22,1.43),(-.029,.107,1.51),
         (.224,.232),.52,(1.,.516,.233))
    # Reflected light off the pane brings out the steel liner of I.
    area(sc, 'Reveal',(-.762,.486,1.187),(-.743,.18,1.25),
         (.35,.322),1.44,(.661,.816,1.))
    service = area(sc, 'Service',(.858,-.092,1.235),(.763,-.338,1.18),
                   (.14,.091),.122,(1.,.656,.488))
    service.visible_glossy = False
    # Low amber skim from the hooded guide on the far aisle.
    aisle = area(sc, 'Aisle',(-4.46,9.46,-1.62),(-6.21,1.95,1.12),
                 (1.12,.37),30.,(1.,.452,.199))
    aisle.data.spread = 1.20
    trim('PRINT_LAMP_return',.13)
    trim('MOTION_Dust return',.94)
    for node, strength in (('LOOK_emulsion',.218),('FILM_lens_halation',.169)):
        if sc.node_tree and node in sc.node_tree.nodes:
            sc.node_tree.nodes[node].inputs['Strength'].default_value = strength
    trim('LOOK_outer lip',-.93)
    sc.view_settings.exposure += .26


def moving_air(sc):
    """The house air moves across a stationary field of light.
    Gate and phase are in world space. Large folds travel with the air,
    smaller curls shear upwards through it. No picture modulation on S6.
    """
    import base as b
    import region_life as life
    ob = bpy.data.objects.get('LIFE_I_Glass_to_screen')
    if not ob:
        return
    # Limit the camera-only integration to the visible part of the throw.
    # Past 7.25 m even the bottom corner is off frame at both camera ends.
    # Allow lateral clearance for the cross-draught at the narrow end.
    y = 7.25
    w, h = b.beam_size(y)
    c = b.ray(0,y)
    for i, vtx in enumerate(ob.data.vertices):
        side = 1 if i%4 in (1,2) else -1
        if i>=12:
            vtx.co = c+Vector((side*(w*.5+.091),0,(h*.5+.005)*(1 if i%4>=2 else -1)))
        elif i>=8:
            vtx.co.x += side*.087
    # A local origin in the bank of smoke above the rear rows.
    origin = b.ray(0,3.38)
    for vtx in ob.data.vertices:
        vtx.co -= origin
    ob.data.update()
    for f,dx in ((-18,-.083),(13,-.047),(51,.017),(80,.043),(136,.080)):
        ob.location = origin+Vector((dx,0,0))
        ob.keyframe_insert('location',frame=f)

    q = life.Field('S6_clear_gate')
    p,u,v,d,_,phase = life.coordinates(q)
    # Film gone. Cut the light at the edges of the rectangular aperture.
    # Each optical edge falls to black in 2.6 percent of its span.
    shape = q.mul(q.fade(q.m('ABSOLUTE',u),1.,.948),
                  q.fade(q.m('ABSOLUTE',v),1.,.948))
    radial = q.mad(u,.705,v)
    field = q.mad(q.bell(radial,-.93,.173),.33,
               q.mad(q.bell(radial,-.37,.14),-.205,
               q.mad(q.bell(radial,.44,.273),.15,q.mad(v,-.115,.98))))
    field = q.mul(field,q.mad(q.bell(q.mad(u,.88,v),-.72,.121),.47,1.))
    colour = q.mix(q.mul(q.fade(radial,.61,1.47),.49),
                   (*life.AIR_RGB,1.),(.97,.627,.748,1))
    t = q.time('Seconds',[(i,i/b.FPS) for i in (-1,b.TOTAL+2)])
    local = q.node('TexCoord').outputs['Object']
    def roll(label, space, drift, stretch, tilt, wrinkle=None):
        co = q.vm('ADD',space,q.vm('SCALE',drift,t))
        z = q.vm('DOT_PRODUCT',co,tilt)
        if wrinkle is not None:
            z = q.mad(wrinkle,.19,z)
        co = q.vm('ADD',co,q.vm('SCALE',(0,0,1),z))
        n = q.node('TexNoise',label)
        q.plug(q.vm('MULTIPLY',co,stretch),n.inputs[0])
        for k,val in [('Scale',1.),('Detail',2.),('Roughness',.52)]:
            n.inputs[k].default_value=val
        return n.outputs[0]
    # Two crossing currents, with broad pools of thinner air between them.
    a = roll('Rising under the cornice',local,(-.023,.044,-.068),
             (1.63,1.92,3.83),(.17,.063,0.))
    c = roll('Fall from the ceiling',p,(.042,-.031,.053),
             (2.15,1.45,7.6),(.27,.174,0.),a)
    fold = q.bell(q.mad(a,.37,c),.703,.099)
    haze = q.mad(q.sub(a,.5),2.9,q.mad(fold,.62,.746))
    density = q.mad(q.fade(haze,.19,1.68),.985,.5125)
    # Give the port a short hot core, then let the architecture read.
    decay = q.m('DIVIDE',q.val('House air gain',5.84),q.sq(q.add(d,.13)))
    decay = q.mul(decay,q.mad(q.fade(d,2.05,5.9),.44,1.))
    scatter = q.mad(q.mul(shape,field),density,life.glass_halo(q,p))
    mat = q.finish(colour,q.mul(q.mul(phase,decay),scatter),True)
    # Field.finish registers story time. These keys already use shot time.
    mat.node_tree.animation_data.action['base_story_offset'] = b.OFFSETS['S6']
    mat.node_tree.nodes['Port halo gain'].outputs[0].default_value = .85
    mat.cycles.volume_step_rate = 1.55
    ob.data.materials[0] = mat


def atmosphere(sc):
    for mat in bpy.data.materials:
        if not mat.name.startswith('LIFE_EMIT_') or not mat.use_nodes:
            continue
        n = mat.node_tree.nodes.get('Fleck gain')
        if n:
            n.outputs[0].default_value = 26.
    for ob in sc.objects:
        if ob.name.startswith('LIFE_I_House_'):
            ob.scale *= .865
        elif ob.name.startswith('LIFE_I_Fibre_'):
            ob.scale *= .86
        elif ob.name.startswith('LIFE_I_Draught_'):
            ob.scale *= .78
    moving_air(sc)


def lift(sc):
    """Two thin eddies of fines. Linked to the grains in the house so the
    actual edge of the field lights each speck as it enters or leaves.
    """
    import random
    import base
    chips = {o.data.name:o.data for o in sc.objects
             if o.name.startswith('LIFE_I_House_') and o.type=='MESH'}
    if not chips:
        return
    grains = [chips[k] for k in sorted(chips)]
    rng = random.Random(19976)
    rr = rng.uniform
    col = bpy.data.collections.new('S6_Suspended dust')
    sc.collection.children.link(col)
    for i in range(136):
        rising = i < 82
        y0 = rng.triangular(.71,2.56,1.6) if rising else rng.gauss(4.59,.46)
        width,height = base.beam_size(y0)
        x0,_,z0 = base.ray(0,y0)
        if rising:
            u = rng.gauss(.24*cos(5.6*y0),.33)
            v = rng.gauss(-.05+.42*sin(4.1*y0),.245)
            speed = rr(.021,.043)
        else:
            u = rng.gauss(.41,.275)
            v = rng.gauss(.30-.24*cos(y0*4.8),.25)
            speed = -rr(.035,.066)
        x0 += u*.5*width
        z0 += v*.5*height
        ob = bpy.data.objects.new('S6_Fines_%03d'%i,rng.choice(grains))
        col.objects.link(ob)
        for flag in ('visible_diffuse','visible_glossy','visible_shadow','visible_volume_scatter'):
            setattr(ob,flag,False)
        radius = rr(.00044,.00091)
        ob.scale = (radius,radius*rr(.58,.95),radius*rr(.6,1.07))
        ob.color = (rr(.77,.94),rr(.78,.94),rr(.85,1.),rr(.13,.48))
        phase = rr(0,2*pi)
        speed_r = rr(-1.05,1.16)
        for f in range(-9,131,10):
            t = (f-56)/24
            swirl = 1.23*t-y0*2.4
            a = phase + .86*t
            ob.location = (x0+.024*sin(swirl)+.015*sin(a)+speed*t*.24,
                           y0+.024*cos(swirl)+.032*cos(a),
                           z0+speed*t+.021*cos(swirl+.92)+.009*sin(1.75*a))
            ob.rotation_euler = (a,phase+speed_r*t,.66*speed_r*t+sin(a))
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)


def eddies():
    """Finer dust tumbling in coherent little pockets of current. Each
    pocket shares an angular velocity. A few bigger tumblers pass through.
    """
    import random
    import base
    col = bpy.data.collections.get('LIFE')
    mat = bpy.data.materials.get('LIFE_EMIT_I_glints')
    if not col or not mat:
        return
    rng = random.Random(71427)
    rr = rng.uniform
    for i in range(86):
        y = rr(.71,2.73) if i<33 else rr(2.31,5.92)
        w,h = base.beam_size(y)
        center = base.ray(0,y)+Vector((w*rr(-.4,.39),0,h*rr(-.41,.36)))
        # Discontinuous strings of dust around the edge of an eddy.
        vs,fs = [],[]
        reach = rr(.042,.146)
        for j in range(rng.randrange(9,23)):
            t = rr(-1.,1.)
            p = Vector((reach*t,rr(-.074,.074),rng.gauss(.032*t*t,.031)))
            r = rr(.00034,.00089)*rr(.63,1.18)
            a = len(vs)
            vs.extend(p+Vector((x*r,z*r*.79,k*r*.67)) for x,z,k in
                      ((1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(.31,0,1),(-.09,0,-1)))
            for k in range(4):
                b,c = a+k,a+(k+1)%4
                fs.extend(((b,c,a+4),(c,b,a+5)))
        me = bpy.data.meshes.new('LIFE_S6_dust_%02d'%i)
        me.from_pydata(vs,[],fs)
        me.materials.append(mat)
        me.update()
        ob = bpy.data.objects.new(me.name,me)
        col.objects.link(ob)
        ob.color=(.88,.87,.95,.075+.675*rng.random()**1.8)
        for flag in ('visible_diffuse','visible_glossy','visible_shadow','visible_volume_scatter'):
            setattr(ob,flag,False)
        phase=rr(0,2*pi)
        roll=rr(-.47,.47)
        drift=rr(.017,.051) if i<33 else -rr(.029,.075)
        for f in range(-12,138,12):
            t=(f-56)/24
            a=phase+t*.73
            ob.location=center+Vector((.041*sin(a)+t*.026,.058*cos(a),t*drift+.025*sin(a*1.56)))
            ob.rotation_euler=(phase+t*roll,.44*cos(a)+roll*t,.77*a)
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)


def stalls():
    """Compress a few rolls of batting. Keep the feet and hinges planted."""
    import random
    from math import exp
    rng=random.Random(578)
    palette=[]
    for color in ((1.37,1.69,1.33,1),(.69,.69,.86,1),(.92,1.45,1.16,1)):
        m=bpy.data.materials.get('HALL_Moquette')
        if not m:
            return
        m=m.copy()
        m.name='S6_Faded pile'
        nt=m.node_tree
        tint=nt.nodes.new('ShaderNodeMixRGB')
        tint.blend_type='MULTIPLY'
        tint.inputs[0].default_value=1.
        tint.inputs[2].default_value=color
        base=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED').inputs['Base Color']
        nt.links.new(base.links[0].from_socket,tint.inputs[1])
        nt.links.new(tint.outputs[0],base)
        palette.append(m)
    seats=sorted((o for o in bpy.data.objects if o.name.startswith('HALL_Seat ') and o.location.y<6.38), key=lambda o:o.name)
    for ob in seats:
        if rng.random()>.26 or ob.name=='HALL_Seat 01.+0.10':
            continue
        # Keep each edited back independent from the linked rows.
        ob.data=ob.data.copy()
        ob.data.name='S6_Worn roll'
        dent,depth,lean=rng.uniform(-.14,.14),rng.uniform(.012,.024),rng.uniform(-.057,.051)
        for v in ob.data.vertices:
            x,y,z=v.co
            if z<.55 or y>.192:
                continue
            factor=max(0.,min(1.,(z-.66)/.29))
            press=depth*exp(-((x-dent)/.113)**2)
            v.co.z-=factor*(press+.004)
            v.co.y+=factor*(lean*.48-.33*press)
        ob.data.update()
        for slot in ob.material_slots:
            if slot.material and slot.material.name in ('HALL_Moquette','HALL_Rose stock'):
                slot.material=rng.choice(palette)


def reveal():
    """Widen the folded return outward, keeping the clear opening fixed."""
    import base as b
    ob=bpy.data.objects.get('PORT_I_House_trim')
    if not ob:
        return
    for v in ob.data.vertices:
        for i in (0,2):
            if abs(v.co[i])>b.PORT_W/2+b.WALL_SPLAY+.01:
                v.co[i] += .010 if v.co[i]>0 else -.010
        v.co.y+=.0021
    ob.data.update()


def plaster():
    """An old run of conduit came off the limewash under the ports.
    Bake the repair in metres, using the partition's existing UV projection.
    The other side of the wall and the photographic grain stay untouched.
    """
    import base as b
    import numpy as np
    mat=bpy.data.materials.get('PORT_smoke')
    if not mat:
        return
    nt=mat.node_tree
    plate=next((n for n in nt.nodes if n.type=='TEX_IMAGE' and n.image and
                'Contact_print' in n.image.name),None)
    if not plate:
        return
    nx,nz=plate.image.size[:]
    x=np.linspace(b.LEFT,b.RIGHT,nx,dtype='f')[None,:]
    z=np.linspace(0,b.H,nz,dtype='f')[:,None]
    rng=np.random.default_rng(2244)
    def wash(n,m):
        def weights(k,count):
            a=np.linspace(0,k-1.0001,count,dtype='f')
            i=a.astype('i')
            t=a-i.astype('f')
            return i,t*t*(3-2*t)
        a=rng.standard_normal((m,n),dtype='f')
        i,t=weights(n,nx)
        j,s=weights(m,nz)
        rows=a[:,i]*(1-t)+a[:,i+1]*t
        return rows[j]*(1-s[:,None])+rows[j+1]*s[:,None]
    def sat(a):
        return np.clip(a,0,1)
    coarse=wash(14,9)
    brush=wash(179,49)
    edge=.008*wash(58,39)+.004*brush+.002*wash(319,283)
    age=coarse*.057+.052*wash(30,17)+brush*.021
    # Bleaching and soot fall below the steel windows.
    for xc,_,h in (*b.PORTS,b.VIEW):
        d=h-z-.23
        age-=sat(1-abs(x-xc+edge)/.268)*sat(1-d/.75)*sat(d/.072)*(.26+.12*brush)
    repairs=sat((-coarse-.84+brush*.18+edge*13.)*1.1)*.68
    for xc,zc,w,h in ((-1.76,.54,.51,.16),(-.92,.422,1.29,.058),(.783,.458,.47,.068),
                       (.31,.95,.171,.233),(-2.58,1.54,.14,.9),(-.73,1.18,.32,.334)):
        gap=np.maximum(abs(x-xc)-w,abs(z-zc+.014*(x-xc))-h)+edge
        repairs=np.maximum(repairs,sat(.55-gap/.038)*sat(.68+.14*brush))
        age-=sat(1-abs(gap)/.013)*.084
    # Stained screw holes surviving a thin coat of filler.
    for xc in (-2.08,-1.545,-1.037,-.511,-.018,.552,1.06):
        zc=.419-.014*xc+rng.uniform(-.008,.008)
        hole=((x-xc)**2+(z-zc)**2)**.5
        age-=rng.uniform(.45,.83)*sat(1-hole/.011)+.22*sat(1-hole/.036)
    # A hairline at the corner of the jamb, fading in the skim.
    d=.929-z
    fillet=-.977-d*.4+edge*.42+wash(2,56)*.009
    age-=.48*sat(1-abs(x-fillet)/.0065)*sat(1-d/.677)*sat(d/.017)
    age=np.clip(1+age,.16,1.24)
    data=np.stack([age*(.94+.383*repairs),age*(.96+.327*repairs),
                   age*(1.01+.184*repairs),np.ones_like(age)],axis=2).astype('f')
    im=bpy.data.images.new('S6_Limewash repairs',width=nx,height=nz,alpha=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=im
    tex.extension='EXTEND'
    nt.links.new(plate.inputs[0].links[0].from_socket,tex.inputs[0])
    p=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    m=nt.nodes.new('ShaderNodeMixRGB')
    m.blend_type='MULTIPLY'
    m.inputs[0].default_value=1.
    nt.links.new(p.inputs['Base Color'].links[0].from_socket,m.inputs[1])
    nt.links.new(tex.outputs[0],m.inputs[2])
    nt.links.new(m.outputs[0],p.inputs['Base Color'])
    rough=nt.nodes.new('ShaderNodeMath')
    rough.operation='MULTIPLY_ADD'
    nt.links.new(tex.outputs[0],rough.inputs[0])
    rough.inputs[1].default_value=.085
    nt.links.new(p.inputs['Roughness'].links[0].from_socket,rough.inputs[2])
    nt.links.new(rough.outputs[0],p.inputs['Roughness'])
    print('S6 plaster touched fraction',round(float((repairs>.25).mean()),3))


def apply():
    sc = bpy.context.scene
    camera(sc)
    light(sc)
    atmosphere(sc)
    lift(sc)
    eddies()
    stalls()
    reveal()
    plaster()
    cap = sc.cycles.samples
    filmlook.quality(sc,'medium',threshold=.039)
    sc.cycles.samples = cap
    filmlook.motion_blur(sc,.5)
