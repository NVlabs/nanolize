"""Still open. The last bowl."""
import sys
from math import sin, cos, radians
from mathutils import Vector
import bpy
import base
import filmlook

# Bearing east of north, depression, distance along axis and match point on gate.
LENS = 65.
START = (-2.55, 22.9, .486, .337, .247)
END = (-4., 18.9, .534, .33, .42)
STOP = 40.

def _move(scene):
    cam = scene.camera
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.data.lens = LENS
    gate = cam.data.sensor_width / LENS
    dof = cam.data.dof
    dof.focus_object = None
    focus = Vector((.19, -.306, .96))
    cut = Vector(base.WISP_CUT)
    # On the move at the cut in. Feather off the pressure on the geared head
    # over the last two seconds. The receiver clears as the camera comes to rest.
    for frame in range(0, 122, 2):
        t = min(1., (frame-1.)/107.)
        u = .70*t + 1.60*t**2 - 1.30*t**3
        phi, theta, depth, x, y = (a + (b-a)*u for a,b in zip(START,END))
        # Keep the foot until the tilt picks up the closing curl.
        y -= .066 * sin(3.14159265*u)
        phi = radians(phi) + (1-t)*.00055*sin(.125*frame)
        theta = radians(theta) + (1-t)*.00041*sin(.143*frame+.42)
        axis = Vector((sin(phi)*cos(theta),cos(phi)*cos(theta),-sin(theta)))
        right = Vector((cos(phi),-sin(phi),0))
        up = right.cross(axis)
        cam.location = cut - depth * (axis+gate*((x-.5)*right+(.5-y)*.5625*up))
        cam.rotation_euler = axis.to_track_quat('-Z','Y').to_euler()
        dof.focus_distance = (focus-cam.location).dot(axis)
        cam.keyframe_insert('location',frame=frame)
        cam.keyframe_insert('rotation_euler',frame=frame)
        dof.keyframe_insert('focus_distance',frame=frame)
    for owner in (cam,cam.data):
        for fc in owner.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation='LINEAR'
    scene.frame_set(1)
    # Set up the close lens, then stop down for macro. At this scale the
    # f/11 preset covers only a few centimetres. The measured plane depths
    # range from 0.40 m at the bead to 0.56 m at the last floating edge.
    filmlook.dof(cam, 'close', 11)
    dof.aperture_fstop = STOP

def _trim(name, factor):
    lamp = bpy.data.objects.get(name)
    if lamp and lamp.type == 'LIGHT':
        lamp.data.energy *= factor

def _slit(name, at, target, color, energy, size, spread, receivers=None, shine=False):
    if not receivers:
        return
    light = bpy.data.lights.new('S3_'+name,'AREA')
    light.shape = 'RECTANGLE'
    light.size, light.size_y = size
    light.spread = radians(spread)
    light.color = color
    light.energy = energy
    light.cycles.max_bounces = 1
    ob = bpy.data.objects.new(light.name,light)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = at
    ob.rotation_euler = (Vector(target)-Vector(at)).to_track_quat('-Z','Y').to_euler()
    if shine:
        ob.visible_diffuse=False
    group = bpy.data.collections.new('S3_'+name+' flag')
    for receiver in receivers:
        group.objects.link(receiver)
    ob.light_linking.receiver_collection = group
    return ob

def _light(scene):
    for ob in scene.objects:
        if ob.type == 'LIGHT' and 'filament' in ob.name and ob.name.startswith('STALL'):
            ob.data.energy *= .372
    _trim('LOOK_Shaded gold',1.12)
    _trim('LOOK_Broth silk',.05)
    _trim('LOOK_Rain line',1.18)
    _trim('LOOK_Dusk on china',1.12)
    scene.view_settings.exposure -= .21
    bowl = [o for o in scene.objects if o.name.startswith('BOWL_') and o.type=='MESH']
    # street reflected in curved droplets
    drops = [o for o in bowl if any(k in o.name for k in ('bead','drop','at lip','wake','caught stock','bubble','oil'))]
    _slit('White sky',(.37,-.486,1.10),(.222,-.354,.965),(.817,.92,1.),2.05,(.092,.14),95,drops,True)
    _slit('Cut of light',(.427,.056,1.161),(.18,-.29,.955),(.67,.87,1.),.26,(.023,.17),76,[o for o in bowl if "rinse" not in o.name],True)
    _slit('Tube in oil',(.203,-.007,1.085),(.192,-.294,.957),(.96,1.,.84),.072,(.134,.019),65,[o for o in drops if "oil" in o.name],True)
    china = [o for o in bowl if 'bead' in o.name or 'drop' in o.name or 'at lip' in o.name]
    _slit('West bead',(.106,-.568,.972),(.224,-.354,.956),(1.,.777,.52),1.16,(.10,.058),73,china,True)
    little = list(bpy.data.collections['S3_At the pass'].objects)
    _slit('Wood return',(.038,.185,1.197),(.289,-.064,.91),(.96,.843,.535),.39,(.07,.18),82,little)
    be = bpy.data.objects.get('BOWL_running bead')
    if be:
        be.delta_scale = (1.04,1.07,1.0)
    # The reflected underside of the west shade catches the thin boiled
    # skins first. Let the gold read through the filling and between folds.
    food = [o for o in bowl if any(k in o.name.lower() for k in
            ('fold','onion','scallion','oil','gold','pepper','shoot','stock'))]
    _slit('West shade',(.069,-.159,1.084),(.196,-.30,.959),
          (1.,.782,.371),.227,(.138,.048),99,food)

def _current():
    # Retain the two travelling wave components and their timing.
    gold = bpy.data.objects.get('BOWL_gold')
    if gold and gold.type=='MESH':
        keys=gold.data.shape_keys
        action=keys.animation_data.action if keys and keys.animation_data else None
        if action:
            for fc in action.fcurves:
                if 'Capillary wave' in fc.data_path:
                    for k in fc.keyframe_points:
                        k.co.y *= 1.31
                        k.handle_left.y *= 1.31
                        k.handle_right.y *= 1.31
                    fc.update()
    for i in range(8):
        eye = bpy.data.objects.get('BOWL_oil %02d'%i)
        if eye:
            eye.delta_scale=(1.06,1.06,1.24)

def _at_pass(scene):
    """Just the worn ends of two bamboo sticks behind the spoon."""
    import shared as s
    from math import tau
    col=bpy.data.collections.new('S3_At the pass')
    scene.collection.children.link(col)
    cane=s._mat('S3_Bamboo','#B37339',.37,grain=337,stretch=(.043,1.,1.),depth=.000065,coat=.17,var=.51,wear='#DBAA68')
    ends=s._mat('S3_Burnished tips','#754324',.27,grain=557,stretch=(.09,1.,1.),depth=.000084,coat=.29,var=.5,wear='#B68854')
    paint=s._mat('S3_Oxblood','#651D13',.29,grain=205,stretch=(.15,1.,1.),depth=.000038,coat=.32,var=.29,wear='#9A5C32')
    gold=s._mat('S3_Ochre band','#D39C4B',.39,grain=811,depth=.000042,coat=.2,metal=.23,var=.33,wear='#784525')
    # Shoulder, band and end-grain. Square section softens into a round tip.
    for i,(x,y,yaw) in enumerate(((.252,-.033,.618),(.266,-.043,.651))):
        v=[]; f=[]; ids=[]
        profile=[(0,.1,1),(.06,1.4,1),(.37,1.98,1),(.79,2.12,1),(4,2.19,1),
                 (18+i*3,2.28,1),(50,2.53,0),(68,2.75,0),(68.2,2.81,2),(70,2.83,2),
                 (70.2,2.84,3),(71.4,2.86,3),(71.6,2.86,2),(77,2.91,2),(77.1,2.91,3),
                 (77.86,2.92,3),(78,2.92,2),(96,3,2),(174,3.29,2),(228,3.44,2),(228.5,3.12,2),(228.7,.1,2)]
        count=48
        for j,(d,r,m) in enumerate(profile):
            e=2.+2.3*min(1.,max(0.,(d-47.)*.013))
            for k in range(count):
                a=k*tau/count
                c,sn=cos(a),sin(a)
                rr=r*(abs(c)**e+abs(sn)**e)**(-1./e)*(1+.009*sin(5*a+.17*d+i))
                v.append((.001*d,.001*rr*c,.001*(r+sn*rr-.051)))
                if j:
                    b=j*count+k
                    n=j*count+(k+1)%count
                    f.append((b-count,n-count,n,b))
                    ids.append(m)
        f.extend([tuple(reversed(range(count))),tuple(range(len(v)-count,len(v)))])
        ids.extend([1,2])
        o=s._mesh('S3_Pair %d'%i,v,f,cane,(x,y,base.SILL_Z),(0,0,yaw),col=col,smooth=True)
        for mat in (ends,paint,gold): o.data.materials.append(mat)
        o.data.polygons.foreach_set('material_index',ids)
    _fallen(col)

def _fallen(col):
    """Little cuts and a few cooling drops in the arc between stock and spoon."""
    import shared as s
    import random
    rng=random.Random(2073)
    z=base.SILL_Z
    mats = [s._mat('S3_'+label,rgb,.31,grain=595,stretch=(1,1,.26),depth=.00003,coat=.41,var=.31)
            for label,rgb in (('Leaf','#467927'),('Heart','#BCD16B'),('Shoot','#8EB73C'))]
    for i,(x,y,scale,a) in enumerate([(.287,-.095,.97,.14),(.337,-.273,.76,1.91)]):
        section=[(2.7,-.12,1),(3.55,-.08,1),(3.7,.05,0),(3.65,1.97,0),(3.53,2.1,2),
                 (3.26,2.17,1),(2.76,2.18,1),(2.68,2.05,2),(2.59,.11,1),(2.7,-.12,1)]
        def cut(r,h,t,j):
            return (r*(1+.115*cos(t*3+i)+.059*sin(5*t)+.016*sin(t*11+.43*j)),
                    h*(1+.34*cos(t+i)+.14*sin(t*5)+.077*sin(t*17+i)))
        o=s._turn('S3_Fallen green',[(r*.001,h*.001,k) for r,h,k in section],mats,
                  (x,y,z),(0,0,a),col=col,N=66,warp=cut)
        o.scale=(scale,scale*.71,scale)
        if i: continue
        v=[]; f=[]
        for j in range(23):
            t=j/22
            for k in range(9):
                u=k*.25-1
                p=len(v)
                v.append((.012*t,.00215*sin(4*t)+.0012*u*(.73+.22*cos(4*t)),.00016+.00082*u*u+.0007*sin(6*t)+.0031*t**3))
                if j and k:f.append((p-10,p-1,p,p-9))
        o=s._mesh('S3_Curl of leaf',v,f,mats[0],(x+.006,y-.002,z),(0,0,-a-.42),col=col,smooth=True)
        o.modifiers.new('leaf skin','SOLIDIFY').thickness=.00022
        o.scale=(scale,scale,scale)
    dew=s._mat('S3_Stock beads','#FFF1C8',.082,coat=.35)
    bsdf=dew.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Transmission Weight'].default_value=.92
    bsdf.inputs['IOR'].default_value=1.334
    # Discontinuous tracks on the wood. Flatten the footprint along the grain.
    for x,y,n in ((.282,-.096,13),(.348,-.277,10),(.099,-.345,8),(.345,-.062,4),(.253,-.047,8)):
        for j in range(n):
            r = (.0024 if j<2 else .0011)*rng.uniform(.34,1.)
            p = (x+rng.gauss(0,.011), y+rng.gauss(0,.0067), z)
            phase = rng.random()*6.28
            def warp(r,z,t,k):
                return (r*(1+.064*sin(4*t+phase)+.11*cos(3*t-phase)),z)
            o=s._turn('S3_Spilt stock',[(0,-.2*r),(.87*r,-.08*r),(r,.03*r),(.97*r,.17*r),
                      (.8*r,.35*r),(.45*r,.45*r),(0,.5*r)],[dew],p,(0,0,.34*sin(phase)),col=col,N=22,warp=warp)
            o.scale.x=rng.uniform(.86,1.79)

def apply():
    sc = bpy.context.scene
    samples = sc.cycles.samples
    filmlook.quality(sc,'close')
    sc.cycles.samples = samples
    filmlook.motion_blur(sc)
    _move(sc)
    _at_pass(sc)
    _light(sc)
    _current()

    _boiled(sc)
    _condensation(sc)
    _steam()
    _pass_detail(sc)
    _seasoning(sc)


def _single_film(m):
    # Keep the water coat, but take out the second, additive mirror image.
    nt=m.node_tree
    out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    last=out.inputs['Surface'].links[0].from_node
    if last.type=='ADD_SHADER':
        nt.links.new(last.inputs[0].links[0].from_socket,out.inputs['Surface'])
    return next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')


def _scale_socket(nt,socket,factor,offset=0.):
    if socket.is_linked:
        gain=nt.nodes.new('ShaderNodeMath')
        gain.operation='MULTIPLY_ADD'
        nt.links.new(socket.links[0].from_socket,gain.inputs[0])
        gain.inputs[1].default_value=factor
        gain.inputs[2].default_value=offset
        nt.links.new(gain.outputs[0],socket)
    else:
        socket.default_value=socket.default_value*factor+offset


def _boiled(sc):
    from math import exp
    def bend(pt):
        x,y,z=(pt-Vector((.18,-.29,base.SOUP_Z)))*1000
        # Roll the rear point over under its own weight. Pick up a single
        # pinch on the near piece, away from the filling and the onion.
        if z<9.: return Vector()
        if y>0.:
            a=min(1.,max(0.,(z-12.)/15.))
            a=a*a*(3.-2.*a)
            return Vector((-.0051*a*a,-.0032*a,-.0076*a))
        a=min(1.,(z-9.)/9.)
        a=a*a*(3.-2.*a)*exp(-((x+3.)/9.)**2-((y+17.)/10.)**2)
        return Vector((-.0048*a*a,-.0015*a,.0068*a))
    for i in range(6):
        o=bpy.data.objects.get('BOWL_fold%d_wonton'%i)
        if not o: continue
        mat=o.active_material
        p=_single_film(mat)
        nt=mat.node_tree
        p.inputs['Subsurface Scale'].default_value=.00124
        p.inputs['Subsurface Weight'].default_value=.94
        p.inputs['IOR'].default_value=1.397
        p.inputs['Coat IOR'].default_value=1.335
        _scale_socket(nt,p.inputs['Roughness'],.74,.131)
        _scale_socket(nt,p.inputs['Coat Roughness'],.70,.036)
        _scale_socket(nt,p.inputs['Transmission Weight'],1.28)
        p.inputs['Normal'].links[0].from_node.inputs['Distance'].default_value=.00077
        p.inputs['Coat Normal'].links[0].from_node.inputs['Distance'].default_value=.00049
        veil=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL').inputs['Surface'].links[0].from_node
        _scale_socket(nt,veil.inputs[0],1.34)
        # Ease the hard creases before the existing subdivision and shell.
        # Keep the soup contact line and the baked eddies in every key.
        me=o.data
        group=o.vertex_groups.new(name='S3_Free edges')
        bins=[[] for j in range(17)]
        M=o.matrix_world.copy()
        R=M.to_3x3().inverted()
        keys=me.shape_keys
        for v in me.vertices:
            pos=M@v.co
            w=min(1.,max(0.,(pos.z-base.SOUP_Z-.001)*128))
            if w:
                bins[round(16*w)].append(v.index)
                if i in (1,5):
                    d=R@bend(pos)
                    for k in keys.key_blocks:
                        k.data[v.index].co+=d
                    v.co+=d
        for j,indices in enumerate(bins):
            if indices: group.add(indices,j/16,'REPLACE')
        smooth=o.modifiers.new('S3_Hydrated folds','SMOOTH')
        smooth.factor=.58
        smooth.iterations=5
        smooth.vertex_group=group.name
        o.modifiers.move(len(o.modifiers)-1,0)
        o.modifiers[-1].thickness=.00060
        me.update()
    for o in sc.objects:
        if o.name.startswith(('BOWL_caught stock','BOWL_steam blister')):
            o.delta_location+=bend(o.location)


def _condensation(sc):
    from math import sqrt
    # Droplet meshes have their Z axes normal to the surface and their
    # equators close to the contact line. Stretch a 45 degree cap for a shallow convex meniscus
    # there. Keep the irregular footprints and the travelling wake.
    for o in sc.objects:
        if not o.name.startswith(('BOWL_cooling bead','BOWL_rinse drop','BOWL_running bead','BOWL_at lip')):
            continue
        runner=o.name.startswith('BOWL_running')
        rinse=o.name.startswith('BOWL_rinse')
        h=o.data.vertices[-1].co.z
        radius=h/(.93 if runner else .87 if rinse else .64 if 'at lip' in o.name else .86)
        sink= .00021 if runner else (.000116 if o.animation_data else radius*.031) if rinse else -radius*.07
        for v in o.data.vertices:
            t=v.co.z/h
            v.co.z=radius*((1.28*(sqrt(1+t*t)-1)) if t>0 else .24*t)-sink
        o.data.update()
    water=bpy.data.materials.get('BOWL_damp crystal')
    if water:
        # Retain small speculars on soup bubbles and wet wood.
        film=water.copy()
        film.name='S3_Condensation'
        glint=next(n for n in film.node_tree.nodes if n.bl_idname=='ShaderNodeBsdfAnisotropic')
        glint.inputs['Color'].default_value=(.091,.089,.087,1)
        glint.inputs['Roughness'].default_value=.079
        p=next(n for n in film.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        p.inputs['Roughness'].default_value=.077
        p.inputs['Coat Weight'].default_value=.08
        for o in sc.objects:
            if o.name.startswith(('BOWL_cooling bead','BOWL_rinse drop','BOWL_running bead','BOWL_at lip')):
                o.active_material=film
        spoon=bpy.data.objects.get('BOWL_last rinse')
        if spoon:
            m=film.copy()
            m.name='S3_Thin stock'
            spoon.active_material=m
            p=_single_film(m)
            p.inputs['Base Color'].default_value=(1.,.81,.43,1.)
            p.inputs['Roughness'].default_value=.046


def _steam():
    # Broaden the scattering in the thin filament without losing the
    # advected noise field or changing where the waist crosses the gate.
    for i in range(5):
        ob=bpy.data.objects.get('LIFE_soup %d'%i)
        if not ob: continue
        nt=ob.active_material.node_tree
        for n in nt.nodes:
            if n.type!='MATH': continue
            for socket in n.inputs:
                if socket.is_linked: continue
                v=socket.default_value
                if i==0:
                    for old,new in ((.27,.394),(.65,.91),(.617,.838),
                                    (.348,.137),(.439,.351),(-1/.131**2,-1/.183**2),
                                    (-1/.038**2,-1/.059**2),(.157,.174)):
                        if abs(v-old)<.0001:
                            socket.default_value=new
                            break
                elif n.operation=='MULTIPLY' and abs(v-(0,.057,.064,.052,.042)[i])<1e-6:
                    socket.default_value*=1.29


def _pass_detail(sc):
    # Compress all layers together, including the overcast edge and nap,
    # about the tabletop, retaining the animated hem and the metric weave.
    rag=bpy.data.objects.get('PASS_indigo')
    if rag:
        rag.scale.z*=.56
        rag.location.z=base.SILL_Z+(rag.location.z-base.SILL_Z)*.56
    sill=bpy.data.objects.get('STALL_Hatch_sill')
    if sill:
        # Pull damage on the house side towards its turned radius.
        from math import pi
        section=len(sill.data.polygons[-1].vertices)
        for v in sill.data.vertices:
            j=v.index%section
            if 25<=j<=30 and abs(v.co.x)<.55 and v.co.y>.34 and v.co.z>.012:
                a=(j-25)*pi/10
                v.co.y=.38*v.co.y+.62*(.354+.006*cos(a))
                v.co.z=.38*v.co.z+.62*(.024+.006*sin(a))
        sill.data.update()
        mat=sill.active_material
        p=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        _scale_socket(mat.node_tree,p.inputs['Coat Weight'],1.38,.018)
        _scale_socket(mat.node_tree,p.inputs['Coat Roughness'],.82)
    grain=sc.node_tree.nodes.get('FILM_lens_grain') if sc.use_nodes else None
    if grain:
        grain.inputs[0].default_value=.64
    sc.cycles.sample_clamp_indirect=3.4

def _seasoning(sc):
    """A pair of small dipping dishes and a shaker from the pass."""
    col=bpy.data.collections['S3_At the pass']
    def repeat(source,parent=None):
        new=source.copy()
        new.name='S3_'+source.name[5:]
        col.objects.link(new)
        new.parent=parent
        for child in source.children:
            repeat(child,new)
        return new
    for name,location,size,angle in (
            ('PASS_saucer',(.282,.102,.90994),.71,-.13),
            ('PASS_relish.002',(.285,.099,.9156),.81,-.85),
            ('PASS_white pepper',(.382,.128,.9099),.94,.56)):
        src=bpy.data.objects.get(name)
        if not src: continue
        item=repeat(src)
        item.location=location
        item.scale*=size
        item.rotation_euler.z+=angle
