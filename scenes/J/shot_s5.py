"""S5 • Out of detent. A last input, then the work of checking.

Camera marks and lamp positions are in metres in the landed vehicle's axes.
Keep the pad patches seated in the pivot frame as the dorsal folds ease.
"""
from math import radians

import bpy
from mathutils import Matrix, Vector

import base as B
import filmlook


def _camera(s):
    cam = s.camera
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode = 'QUATERNION'
    data.lens = 45.
    data.sensor_width = 36.
    data.sensor_fit = 'HORIZONTAL'
    data.dof.focus_object = None
    data.dof.aperture_blades = 9
    # Hold the lens until the spring recentres, then let the grip move
    # left of the printed checks. Settle on the second beat of bar 70.
    eye = Vector((-.322, -1.635, 4.699))
    aim = Vector((.317, -1.650, 4.595))
    end_eye = Vector((-.323, -1.508, 4.717))
    end_aim = Vector((.323, -1.688, 4.602))
    roll = Matrix.Rotation(radians(-1.8), 4, 'Z')
    centre = Vector(B.ACA_POS)
    for f in range(-8, 226):
        t = min(1., max(0., (f - 42.) / 105.))
        t = t*t*t*(10. + t*(-15. + 6.*t))
        pos = eye.lerp(end_eye, t)
        axis = (aim.lerp(end_aim, t) - pos).normalized()
        view = axis.to_track_quat('-Z', 'Y').to_matrix().to_4x4()
        world = B.lm_matrix('S5', f) @ Matrix.Translation(pos) @ view @ roll
        cam.location = world.translation
        cam.rotation_quaternion = world.to_quaternion()
        # The visible knuckles stand proud of the controller datum.
        data.dof.focus_distance = axis.dot(centre - pos) - (.045 - .009*t)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_quaternion', frame=f)
        data.dof.keyframe_insert('focus_distance', frame=f)
    for owner in (cam, data):
        for curve in owner.animation_data.action.fcurves:
            for pt in curve.keyframe_points:
                pt.interpolation = 'LINEAR'
    s.frame_set(1)
    filmlook.dof(cam, 'close', fstop=11.)


def _trim(s, name, scale):
    ob = s.objects.get(name)
    if ob and ob.type == 'LIGHT':
        ob.data.energy *= scale


def _bounce(s, name, xyz, aim, width, height, spread, power, color, rotation=0.):
    name = 'S5_' + name
    lamp = bpy.data.lights.new(name, 'AREA')
    lamp.shape = 'RECTANGLE'
    lamp.size, lamp.size_y = width, height
    lamp.color = color
    lamp.spread = radians(spread)
    lamp.energy = power
    lamp.cycles.max_bounces = 1
    obj = bpy.data.objects.new(name, lamp)
    s.collection.objects.link(obj)
    view = (Vector(aim) - Vector(xyz)).to_track_quat('-Z', 'Y').to_matrix().to_4x4()
    mount = B.lm_matrix('S5', 1) @ Matrix.Translation(xyz)
    obj.matrix_world = mount @ view @ Matrix.Rotation(radians(rotation), 4, 'Z')


def _feather_panel(s):
    # Continue the panel fixture's existing screen on the switch-bank side.
    ob = s.objects.get('CHECK_LAMP_Panel')
    if not ob or ob.type != 'LIGHT' or not ob.data.use_nodes:
        return
    tree = ob.data.node_tree
    split = tree.nodes.get('LOOK_Across screen')
    emission = next((n for n in tree.nodes if n.type == 'EMISSION'), None)
    if not split or not emission or not emission.inputs['Strength'].is_linked:
        return
    inp = emission.inputs['Strength']
    gate = tree.nodes.new('ShaderNodeMapRange')
    gate.name = gate.label = 'S5_Right wing'
    gate.location = (split.location.x+200, split.location.y-350)
    gate.interpolation_type = 'SMOOTHSTEP'
    gate.clamp = True
    for socket, value in zip(list(gate.inputs)[1:5], (.032, .191, 1., .556)):
        socket.default_value = value
    scale = tree.nodes.new('ShaderNodeMath')
    scale.name = scale.label = 'S5_Penumbra'
    scale.location = (emission.location.x-110, emission.location.y-285)
    scale.operation = 'MULTIPLY'
    tree.links.new(split.outputs[0], gate.inputs[0])
    tree.links.new(gate.outputs[0], scale.inputs[0])
    tree.links.new(inp.links[0].from_socket, scale.inputs[1])
    tree.links.new(scale.outputs[0], inp)


def _light(s):
    _feather_panel(s)
    # Dim only the panel legends' backlight. The instrument faces retain their white paint.
    legend = bpy.data.materials.get('CAB_Core.Legend')
    if legend and legend.use_nodes:
        for shader in legend.node_tree.nodes:
            if shader.type == 'BSDF_PRINCIPLED':
                power = shader.inputs['Emission Strength']
                if not power.is_linked:
                    power.default_value *= .57

    knee = bpy.data.materials.get('CHECK_EMIT_Knee legend')
    if knee:
        power=knee.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
        if not power.is_linked:
            power.default_value *= 1.38

    _trim(s, 'PORT_LAMP_Reading', .425)
    _trim(s, 'CHECK_LAMP_Panel', .65)
    # Spill under the panel lamp's hood. Let it rake across the dog-ear.
    _bounce(s, 'Card spill', (.236,-1.659,4.804), (.418,-1.73,4.691),
            .136, .053, 23., .003, (.98,.963,.89), -26)
    # Keep a short reflection on the stem between little finger and bellows.
    _bounce(s, 'Base return', (.174,-1.742,4.475), (.30,-1.712,4.539),
            .117, .020, 56., .0027, (.94,.91,.84), -7)
    _bounce(s, 'Panel return', (.294,-1.791,4.573), (.32,-1.725,4.562),
            .018, .089, 89., .0039, (.72,.85,1.))
    # A warm line on the folded thumb and a wider reflection on the fingers.
    _bounce(s, 'Thumb rim', (.422,-1.627,4.758), (.34,-1.70,4.63),
            .105, .046, 58., .014, (1.,.71,.43), 20)
    _bounce(s, 'Reading edge', (.140,-1.73,4.823), (.306,-1.692,4.605),
            .117, .052, 43., .0067, (1.,.685,.41))
    _bounce(s, 'Sleeve bounce', (.034,-1.543,4.517), (.254,-1.545,4.575),
            .10, .062, 53., .0015, (1.,.79,.57), -7.)
    s.view_settings.exposure += .15


def _pose(s):
    """Maintain the spring's recorded timing and the gaiter's two end rings."""
    import numpy as np
    pivot = B.ob(B.ACA)
    boot = bpy.data.shape_keys['CHECK_Boot']
    factor = 5.35 / 3.80
    for fc in pivot.animation_data.action.fcurves:
        if fc.data_path == 'rotation_euler' and fc.array_index == 0:
            for pt in fc.keyframe_points:
                pt.co.y *= factor
            fc.update()
    # Same flex weights as the pivot, with slightly more throw fore and aft.
    boot.key_blocks['Fore and aft'].slider_max = 1.6
    for fc in boot.animation_data.action.fcurves:
        if 'Fore and aft' in fc.data_path:
            for pt in fc.keyframe_points:
                pt.co.y *= factor
            fc.update()

    # Wrist and cuff mounted as a unit. The compliance across the back of
    # the hand falls to zero before the buckle. The fingers stay on the ACA.
    wrist = B.ob('HAND_Glove.Wrist')
    anchor = Vector((0., -.117, 0.))
    parts = [o for o in wrist.children if o.type == 'MESH'
             and max((o.matrix_local @ Vector(v)).y for v in o.bound_box) > -.108
             and o.name != 'HAND_Glove.Palm']
    roll = B.lib._Kit('S5').empty('Forearm', anchor, parent=wrist)
    for ob in parts:
        ob.parent = roll
        ob.location -= anchor
    palm = B.ob('HAND_Glove.Palm')
    p = _points(palm.data.shape_keys.key_blocks[0].data)
    falloff = _ease((p[:,1]+.134)/.036)
    # The forearm continues to settle once the handle is in neutral.
    marks = ((-8,0,0),(6,0,0),(10,-.55,-1.8),(16,-2.2,-4.8),(20,-2.1,-5.2),
             (26,-1.0,-3.2),(34,.53,-.9),(42,.34,-.5),(53,-.03,.82),
             (73,-4.85,6.8),(86,-6.31,8.1),(102,-5.95,7.92),(225,-5.95,7.92))
    for idx,angle in enumerate((6.5,8.5)):
        key = palm.shape_key_add(name=('Wrist pitch','Wrist turn')[idx], from_mix=False)
        key.slider_min = -1
        turn = np.array(Matrix.Rotation(radians(angle if idx else -angle),3,'XY'[idx]))
        disp = (p - np.array(anchor)) @ (turn-np.eye(3)).T
        _set(key.data, p + disp*falloff[:,None])
        for f,rx,ry in marks:
            key.value = (-rx,ry)[idx]/angle
            key.keyframe_insert('value', frame=f)
    for f,rx,ry in marks:
        roll.rotation_euler = (radians(rx),radians(ry),0.)
        roll.keyframe_insert('rotation_euler',frame=f)
    s.frame_set(1)


def _points(vertices):
    import numpy as np
    p = np.empty((len(vertices),3),np.float32)
    vertices.foreach_get('co',p.ravel())
    return p


def _set(vertices,p):
    import numpy as np
    vertices.foreach_set('co',np.ascontiguousarray(p,dtype=np.float32).ravel())


def _ease(t):
    import numpy as np
    t = np.clip(t,0,1)
    return t*t*(3-2*t)


def _key_skin(o, correction, relax, f0, f1):
    # Carry the sculpt across all existing pressure states and their seams.
    for k in o.data.shape_keys.key_blocks:
        _set(k.data, _points(k.data) + correction*.001)
    _set(o.data.vertices, _points(o.data.vertices)+correction*.001)
    key = o.shape_key_add(name='Unweight',from_mix=False)
    _set(key.data, _points(o.data.shape_keys.key_blocks[0].data)+relax*.001)
    key.slider_max=1.1
    for f,v in ((-8,0.),(f0,0.),(f0+7,.09),(f1-9,.87),(f1,1.02),(f1+10,1.),(225,1.)):
        key.value=v
        key.keyframe_insert('value',frame=f)
    o.data.update()


def _digits():
    """Tune the silhouette of the moulded joints without moving a seated pad.
    Millimetres and arc distances match the digit builder, including the UV seam.
    """
    import region_hand as H
    import numpy as np
    from numpy import sin,cos,exp,pi
    grip = H.controller()
    for i,name in enumerate(H.FINGERS):
        parent=H.part(name)
        finger=H.members(parent,'Moulded finger')[0]
        edge=H.members(parent,'Vulcanised edge')[0]
        rows,marks=H.resample(H.DIGIT_ROUTES[i])
        n=H.FINGER_N[i]
        p=_points(finger.data.shape_keys.key_blocks[0].data)*1000
        p+=np.array(H.WR + parent.location*1000)
        # A measured band around the actual casting protects the pad and
        # the transition into the contact on the inside of each joint.
        dist=np.full(len(p),20.)
        for j,pt in enumerate(p):
            for solid in grip:
                q,normal,_,gap=solid.find_nearest(Vector(pt),15.)
                if q is not None:
                    dist[j]=min(dist[j],gap if (Vector(pt)-q).dot(normal)>0 else 0.)
        mobile=_ease((dist-1.5)/13.5)
        d=np.repeat([r[-1] for r in rows], n)
        a=np.tile(np.arange(n)*2*pi/n,len(rows))
        base=np.repeat(np.array([r[0] for r in rows]),n,axis=0)
        delta=p-base
        dorsal=np.maximum(sin(a),0)
        outward=delta/np.maximum(np.linalg.norm(delta,axis=1)[:,None],1.)
        live=mobile*_ease((d-24)/15)*_ease((marks[-1]-d)/16)
        # Two raised knuckles with unequal rolls. A short fold curls under
        # the web on the first joint and fans out along the second.
        j1=marks[3]+(-6.8,-.4,-4.7,-7.4)[i]
        j2=marks[5]+(-2.64,1.92,-3.19,-5.79)[i]
        relief=np.zeros_like(d)
        def bell(x):return exp(-x*x)
        # Rub against the strap tails and finger webs cuts across the fine
        # ribs. The existing grain breaks the crests of these short strokes.
        wear=finger.data.attributes['Dry rub']
        rub=np.empty(len(p),np.float32)
        wear.data.foreach_get('value',rub)
        u=d-j1
        mark=bell((u+14+2*i)/9.)*bell((a-1.89-.09*i+.035*u+.06*sin(2*u))/.13)
        mark+=.72*bell((u-9)/5.1)*bell((a-.91+.029*u-.16*i)/.23)
        mark+=.34*bell((u+3.8+1.7*cos(a*3))/4.7)*bell((a-1.85)/.4)
        wear.data.foreach_set('value',np.minimum(1.,rub*1.23+mark).astype(np.float32))

        for k,joint in enumerate((j1,j2)):
            x=d-joint+2.8*cos(a+.31*i)+1.24*sin(a*3+i*.79)
            g=bell((x+13)/10)
            relief-=g*(1.03,.85,1.20,1.24)[i]
            z=x+2.7*cos(a+.5*k)+sin(2*a+i)
            w=bell((a-1.94+.51*k)/.98)*(.93+.23*cos(4*a+i))
            relief+=w*(1.32*bell((z+5.4)/1.6)-1.14*bell((z+7.9)/1.52)
                       +.91*bell((z+10.2)/1.4)-.66*bell((z+12.1)/1.4)
                       +.77*bell((x-4.7)/1.5)-.72*bell((x-6.8)/1.4))
        corr=outward*relief[:,None]
        corr[:,2]-=delta[:,2]*((.074,.059,.079,.087)[i]+.045*bell((d-j1-15)/12))
        # Bring the visible arcs in to the post on the little finger side.
        wrap=_ease((-p[:,1]-20)/19)
        corr[:,1]+=wrap*(2.1,.3,3.65,6.9)[i]
        corr[:,2]+=wrap*(.8,.5,-.4,-1.15)[i]
        corr*=live[:,None]

        # Ease the tight bend on the outer rubber where successive
        # elliptical sections would otherwise double back on themselves.
        # Preserve the internal profile, the webs and the bonded edges.
        corr[:,2]+=(1.58,1.07,.46,.21)[i]*bell((d-j1)/12)*live
        corr[:,2]-=(1.12,.96,.36,.18)[i]*bell((d-j2)/18)*live
        weight=(live*_ease((d-j2+13)/11)*dorsal**.65)[:,None]
        rest=(p+corr).reshape((-1,n,3))
        for _ in range(18):
            avg=.5*(np.roll(rest,-1,0)+np.roll(rest,1,0))
            rest+=.77*weight.reshape((-1,n,1))*(avg-rest)
        corr=rest.reshape((-1,3))-p

        # The less loaded fingers ease apart and the skin pulls back over
        # the knuckle. The ventral surface remains stationary throughout.
        free=_ease((d-32)/37)*_ease((marks[-1]-d)/19)*live
        release=np.zeros_like(p)
        release[:,0]=-dorsal*(.6,1.2,2.8,3.9)[i]*bell((d-j1)/28)
        release[:,1]=-wrap*(1.5,.65,2.65,4.75)[i]
        release[:,2]=(.95,.16,-1.71,-4.35)[i]*(.62+.38*wrap)
        release*=free[:,None]
        f0,f1=((37,70),(47,77),(53,84),(46,78))[i]
        _key_skin(finger,corr,release,f0,f1)
        # Interpolate the changes onto the narrow bonded line beside it.
        from mathutils.kdtree import KDTree
        kd=KDTree(len(p))
        for ii,pt in enumerate(p):kd.insert(pt,ii)
        kd.balance()
        welt=_points(edge.data.shape_keys.key_blocks[0].data)*1000
        welt+=np.array(H.WR+parent.location*1000)
        data=np.column_stack([corr,release])
        moves=[]
        for v in welt:
            _,idx,ds=zip(*kd.find_n(v,5))
            moves.append(np.average(data[list(idx)],axis=0,weights=1/(.005+np.square(ds))))
        moves=np.array(moves)
        _key_skin(edge,moves[:,:3],moves[:,3:],f0,f1)
        print('S5',name,'contact vertices',int(sum(dist<.3)),'peak relief travel mm',
              round(float(np.linalg.norm(release,axis=1).max()),2))


def _rubber():
    """Use existing measured wear, scuffing and fine raised ribs."""
    import region_hand as H
    for name,rib in (('Ribbed rubber',True),('Hand bladder',False)):
        m=H.material(name)
        tree=m.node_tree
        p=tree.nodes.get('Principled BSDF').inputs
        def source(n):return p[n].links[0].from_socket
        def feed(n,out):tree.links.new(out,p[n])
        p['IOR'].default_value=1.49 if rib else 1.44
        p['Sheen Weight'].default_value=.016 if rib else .012
        tint=tree.nodes.new('ShaderNodeMixRGB')
        tint.blend_type='MULTIPLY'
        tint.inputs[0].default_value=1.
        tree.links.new(source('Base Color'),tint.inputs[1])
        tint.inputs[2].default_value=(.58,.65,.66,1.) if rib else (.73,.78,.8,1.)
        feed('Base Color',tint.outputs[0])
        if rib:
            high=next(n.outputs['Fac'] for n in tree.nodes if n.type=='ATTRIBUTE' and n.attribute_name=='Polish')
            feed('Roughness',H.maths(m,'ADD',source('Roughness'),H.ramp(m,high,.024,.124)))
            feed('Coat Roughness',H.maths(m,'ADD',source('Coat Roughness'),H.ramp(m,high,.037,.110)))
            feed('Coat Weight',H.maths(m,'MULTIPLY',source('Coat Weight'),.43))
        else:
            p['Coat Weight'].default_value=.048
            feed('Roughness',H.maths(m,'ADD',source('Roughness'),.026))



def _trim_panel():
    """Keep the illuminated legends clear of the low end of the wire guard."""
    import surface
    bank=B.ob('CAB_Core.Panel3')
    for ob in bank.children:
        if ob.type!='FONT' or not ob.name.startswith('CAB_Core.Label'):
            continue
        if ob.data.materials[0].name != 'CHECK_EMIT_Knee legend':
            continue
        ob.location.z=-.0646
        if ob.location.x<-.22:
            ob.location.x-=.0078
        ob.data.size=.00282/.71

    # Satin aluminium in the inscription with a little more of the black
    # nameplate given over to the lettering. The service plate stays put.
    for ob in B.ob('CHECK_CDR.Nomenclature').children:
        if ob.type=='FONT':
            ob.scale.x*=1.24
            ob.scale.y*=1.11
    for label,color in [('Cut legend','E7E4D5'),('Stencil','DCDACE'),
                        ('Grouping','CECCB5'),('Switch bush','864A32')]:
        mat=bpy.data.materials['CHECK_CDR.'+label]
        mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=B.lib._rgba(color)
    # Slightly different lots of ivory and more of the original grey-green
    # on the enamel in the spill from the warm reading practical.
    for label,rgb in (('CHECK_CDR.Switch ivory 1',(1.23,1.04,.76)),
                      ('CHECK_CDR.Switch ivory 0',(1.14,1.17,1.07)),
                      ('CHECK_CDR.Switch ivory 4',(.91,1.10,1.02)),
                      ('CHECK_CDR.Switch ivory 3',(1.24,1.11,.88)),
                      ('CAB_Core.Enamel',(1.09,1.08,.93)),
                      ('CAB_Core.CDR.Wall',(.65,.70,.75))):
        m=bpy.data.materials[label]
        bs=m.node_tree.nodes['Principled BSDF']
        surface._Finish(m,bs).recolor(1.,rgb,'S5 instrument finish')


def _pages(s):
    # The three displacement maps ran out of phase. The manila interleaf
    # could emerge through the printing. Give them the same air movement
    # with less travel down in the stack. Keep the page's keyed dog-ear.
    leaves=sorted((o for o in s.objects if o.name.startswith('CHECK_CDR.Leaf')),
                  key=lambda o:o.name)
    wind=[next((m for m in leaf.modifiers if m.type=='DISPLACE'),None) for leaf in leaves]
    if len(wind)==3 and all(wind):
        outer=wind[-1].texture_coords_object
        for modifier,strength in zip(wind,(.0008,.0025,.0102)):
            modifier.texture_coords_object=outer
            modifier.mid_level=.0
            modifier.strength=strength


def _loom():
    """The laced leads along the outboard wall, below the window return."""
    from math import sin, cos, pi
    k=B.lib._Kit('S5')
    parent=B.ob(B.CABIN)
    slate=k.mat('Recessed face','444B4C',.27,.57)
    dural=k.mat('Return','A3A5A1',.67,.41)
    binding=k.mat('Binding','BEB391',0,.76)
    rubber=k.mat('Channel','23262B',.03,.63)
    umber=k.mat('Lacquer','80442E',.24,.37)
    lead=k.mat('Braided jacket','827E70',.08,.58)
    k.box('Cover',(1.044,-1.339,4.56),(.016,.552,.268),slate,parent,bevel=.0048)
    k.box('Seam',(1.04,-1.354,4.699),(.024,.541,.009),rubber,parent,bevel=.002)
    k.box('Fold',(1.033,-1.354,4.69),(.012,.539,.009),slate,parent,bevel=.002)
    for y in (-1.201,-1.223,-1.428,-1.539):
        k.cyl('Dzus',(1.035,y,4.671),.0055,.003,dural,parent,(0,pi/2,0),n=12,bevel=.0007)
    k.box('Raceway',(1.016,-1.572,4.616),(.069,.09,.375),slate,parent,bevel=.012)
    k.box('Liner',(1.007,-1.529,4.63),(.052,.018,.075),rubber,parent,bevel=.007)
    # Broad bend into the strain relief with a slight corkscrew. The
    # return sags below the clips instead of tracing the panel seam.
    def run(t):
        u=t/.4
        return Vector((1.001-.017*sin(3.8*u)-.004*sin(11*u),-1.13-t,
                       4.606+.216*(1-u)**5+.018*u+.013*cos(6.8*u-1.26)))
    def frame(t):
        along=(run(t+.001)-run(t-.001)).normalized()
        up=Vector((1,0,0)).cross(-along).normalized()
        return up,up.cross(along),along
    for i,(radius,material) in enumerate(((.008,rubber),(.006,lead),(.006,lead),(.005,rubber),
                                          (.006,umber),(.005,lead),(.006,umber),(.005,rubber))):
        pts=[]
        for j in range(91):
            t=-.03+.456*j/90
            up,across,tangent=frame(t)
            a=.26+(i-1)*2*pi/7+.32*sin(7*t)+.22*cos(12*t)
            offset=0. if i==0 else .0131+.0017*sin(27*t+i)
            pts.append(run(t)+offset*(cos(a)*up+sin(a)*across))
        k.tube('Harness',pts,radius,material,parent,res=1)
    for t in (.104,.241,.371):
        up,across,tangent=frame(t)
        support=run(t)
        k.box('Boss',(.5*(1.048+support.x),support.y,support.z),
              (1.048-support.x,.024,.073),slate,parent,(tangent.z,0,0),.004)
        for v in (-1,1):
            k.cyl('Rivet',support+up*v*.029,.0047,.005,dural,parent,(0,pi/2,0),n=14,bevel=.0005)
        k.cyl('Insulated clamp',support,.0201,.021,rubber,parent,tangent.to_track_quat('Z','Y'),n=26,bevel=.0017)
        k.cyl('Clamp strap',support,.0206,.012,dural,parent,tangent.to_track_quat('Z','Y'),n=26,bevel=.00062)
    for t in (.051,.186,.196,.307,.323):
        up,across,tangent=frame(t)
        axis=(tangent+up*.05*sin(96*t)).normalized()
        k.cyl('Lacing',run(t),.01892,.004+sin(t*42)*.001,binding,parent,
              axis.to_track_quat('Z','Y'),n=20,bevel=.00061)


def apply():
    s = bpy.context.scene
    _trim_panel()
    _pages(s)
    _loom()
    _pose(s)
    _digits()
    _rubber()
    _camera(s)
    _light(s)
    filmlook.quality(s, 'close', threshold=.032)
    # Opaque enclosure. Two diffuse returns include both paper and sleeve.
    s.cycles.diffuse_bounces=2
    s.cycles.glossy_bounces=3
    filmlook.motion_blur(s)
