"""G, bars 56–57.2. Eight screws. The last light in the bevel."""
from math import radians, hypot, tan, pi, cos, sin, atan2
import bpy
import numpy as np
from mathutils import Vector, Matrix

import base
import shared
import filmlook
import craft


def service_skin():
    """Finish the close stretch of skin in the same paint as the wing.

    Reconstruct the short visible run of flush heads over the stiffener,
    and the filled joint ahead of the opening. Work on the actual triangles
    here, as the lacquer is thinner than the error in the analytic loft.
    """
    from mathutils.bvhtree import BVHTree
    from region_skin import Pressings
    wing = bpy.data.objects[base.JET + '.Starboard.Ogive']
    surface = BVHTree.FromObject(wing, bpy.context.evaluated_depsgraph_get())
    skin = base.skin_material('SKIN')
    joint = shared.finish('seam', 'SKIN_Fairing')
    p = joint.node_tree.nodes['Principled BSDF'].inputs
    p['Base Color'].default_value = shared._linear('#ABA69D')
    p['Coat Weight'].default_value = .24
    paint = [skin, joint, bpy.data.materials['SKIN_Satin.white'],
             bpy.data.materials['SKIN_Flange.alloy']]
    b = Pressings()
    blend = []

    def on_wing(x,y,h):
        x,y = base.COVER_XY[0]+.001*x, base.COVER_XY[1]+.001*y
        z = surface.ray_cast((x,y,0.),(0.,0.,-1.))[0].z
        return (x,y,z+.001*h)

    # Flush paint over a squeezed rivet. A hairline of grey compound
    # interrupts the film where it has pulled at the edge of the head.
    def rivet(x,y,i):
        last = None
        for r,h,k in ((1.80,.089,0),(4.15,.073,0),(4.51,.069,0),(4.68,.049,2),
                      (4.79,.021,1),(4.93,.044,1),(5.06,.072,2),(5.41,.082,0),
                      (6.05,.057,0),(7.36,.032,0),(9.7,.01,0),(11.7,-.009,0)):
            pts = []
            for j in range(48):
                a = j*pi/24
                d = r*(1.+.006*sin(3*a+i)+.003*cos(7*a-2*i))
                z = h*(.87+.19*sin(i*3.1-a)+.09*cos(a*6+3*i)+.21*sin(1.81*i))
                pts.append(on_wing(x+d*cos(a), y+d*sin(a),z))
            row = b.row(pts)
            blend.extend([min(1.,max(0.,(r-5.5)/3.6))]*len(row))
            if last is None:
                b.faces.append(tuple(row))
                b.ids.append(2 if i in (2,4) else 0)
            else:
                b.strip(last+[last[0]],row+[row[0]],k)
                # A few segments on the windward shoulder have lost
                # their enamel. The next fastener still has its paint.
                if i in (2,3,5,8) and 4.51<=r<=5.06:
                    for j in range(48):
                        q = j*pi/24+i*.84
                        if cos(q)+.25*sin(4*q+i)+.114*sin(11*q-r*22)>1.04:
                            b.ids[-48+j] = 3
            last = row

    for i in range(6):
        rivet(-195.+64.*i, 344.+.24*cos(i*5.1), i)
    for i in range(4):
        rivet(-234.+.14*sin(4.31*i), -30.+64.*i, i+6)
    # Insufficient compound to hold a continuous bright edge. The
    # shoulders are still lacquer, slightly shrunk back on one side.
    last = None
    for j in range(207):
        y = -118.+j*2.5
        z = .75+.13*cos(.15*y)+.08*sin(.47*y)+.11*sin(.081*y)
        w = .82+.13*sin(.23*y)+.049*cos(y*2.1)
        row = b.row([on_wing(-217.+dx*w, y, h*z) for dx,h in
                     ((-5.,-.012),(-3.2,.027),(-1.22,.061),(-.65,.084),
                      (-.44,.069),(-.32,.036),(.24,.041),(.45,.076),
                      (.77,.095),(1.74,.072),(3.5,.033),(5.6,-.01))])
        blend.extend((1.,1.,.24,0.,0.,0.,0.,0.,0.,.18,1.,1.))
        if last is not None:
            b.strip(last,row,0,True)
            b.ids[-7:-4] = [2,1 if sin(.064*y)+.5*sin(y*.24)<1.12 else 2,2]
        last = row
    mesh = b.mesh('Service joint',base.collection('SKIN'),paint).data
    # The exposed centre of each head has a definite shoulder, but the
    # last few mm of film on the countersink flow into the wing tangent.
    normals = []
    for v,amount in zip(mesh.vertices,blend):
        if amount:
            x,y,z = v.co
            n = Vector((base.Z(x-.001,y)-base.Z(x+.001,y),
                        base.Z(x,y-.001)-base.Z(x,y+.001),.002)).normalized()
            normals.append(v.normal.lerp(n,amount).normalized())
        else:
            normals.append(v.normal.copy())
    mesh.normals_split_custom_set_from_vertices(normals)


def working_surface():
    """Continue the rag strokes into the shoulder of the reflection.
    Bake into the original data maps, keeping their submillimetre scale.
    """
    import region_skin as skin
    m = skin.Patina('Service',0.,0.,*skin.APRON_SIZE,skin.APRON_MM)
    m.y += skin.APRON_DY
    im = bpy.data.images['SKIN_Service']
    im.pixels.foreach_get(m.data.ravel())
    rng = np.random.default_rng(1883)
    # A pass of the rag well outside the tool scrapes. Compound gathers
    # at the edge and one harder grain makes a broken hairline in it.
    for x,y,az,span,width,r,total in (
        (-.133,.218,201.,.081,.016,.361,68),
        (-.059,.247,187.,.062,.012,.409,34),
        (-.180,.180,225.,.043,.009,.279,19)):
        a = radians(az)
        for j in range(total):
            u,v = rng.normal(0.,(.45*span,.52*width))
            v += .5*u*u/r
            px, py = x+u*cos(a)-v*sin(a),y+v*cos(a)+u*sin(a)
            length = span*rng.uniform(.073,.48)
            w = rng.uniform(.00019,.00083)
            p,t,q = m.stroke(px,py,az+u*57.3/r+rng.normal(0,2.1),length,w,r)
            fade = skin.smooth((.268-py-t*length*sin(a))/.012)
            pressure = skin.smooth((1.-q*q-t*t)*1.4)*fade
            pressure *= np.clip(.72+.36*skin.fibres(rng,t,.091),0.,1.)
            rough = rng.uniform(-.066,.152)
            skin.lay(p,pressure,1.32*rough,rough,rng.uniform(.027,.245))
    # Keep a feathered border on the EXTEND texture.
    data = m.data
    f = skin.smooth((.273-m.y[:,None])/.009)*skin.smooth((m.x[None,:]+.27)/.01)
    for i in range(3):
        rest = skin.NEUTRAL if i<2 else 0.
        data[:,:,i] = rest+f*(data[:,:,i]-rest)
    im.pixels.foreach_set(np.clip(data,0.,1.).ravel())
    im.update()
    im.pack()
    del data,m

    # The index is only 4.6 mm high. Keep the missing chips in the ink.
    from region_cover_wear import SIZE, STEP
    im = bpy.data.images['COVER_Service']
    data = np.empty((SIZE,SIZE,4),dtype='f')
    im.pixels.foreach_get(data.ravel())
    xy = (np.arange(SIZE,dtype='f')+.5-SIZE/2)*STEP
    i,j = np.searchsorted(xy,(-99.5,-77.9))
    k,l = np.searchsorted(xy,(-9.3,-2.6))
    red = data[k:l,i:j,0]
    red += .55*red*skin.smooth((red-.06)/.2)
    np.minimum(red,.994,out=red)
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()


def fasteners():
    """Reduce the upsets of the three most heavily worked slot banks.
    Preserve their original milling depths and their individual clocking.
    """
    import region_cover as cover
    mats = bpy.data.materials
    datum = cover.Datum()
    for i in range(8):
        if i == cover.REPLACEMENT:
            continue
        obj = bpy.data.objects['COVER_Head %02d'%(i+1)]
        x,y = cover.bolt(i)
        a = radians(cover.CLOCK[i])
        l,w,r,_ = cover.DRIVER[i]
        top = datum.paint(x,y)+cover.HEAD_RISE[i]-cover.COUNTERBORE
        gx = .5*(datum.height(x+1.,y)-datum.height(x-1.,y))+cover.SEATING[i][0]
        gy = .5*(datum.height(x,y+1.)-datum.height(x,y-1.))+cover.SEATING[i][1]
        # Follow the 11 rings of the head down into the cut. Ease the
        # rolled lip back towards its machined profile in the seat plane.
        offsets = (.85,.692,.564,.49,.36,.278,.21,.146,.10,.039,0.)
        heights = (0.,.006,.016,.018,.013,.008,.004,-.011,-.039,-.095,-.178)
        for j,(offset,h) in enumerate(zip(offsets,heights),11):
            path = cover.key_outline(l+offset,w+offset,r+.58*offset)
            for k,(u,v) in enumerate(path):
                vert = obj.data.vertices[j*cover.DRIVE+k]
                px = .001*(x+u*cos(a)-v*sin(a))
                py = .001*(y+v*cos(a)+u*sin(a))
                pz = .001*(top+h+gx*(1000.*px-x)+gy*(1000.*py-y))
                vert.co = vert.co.lerp(Vector((px,py,pz)),.90 if i in cover.BRUISED else .52)
        obj.data.update()

    def patina(m,stops):
        ramp = m.node_tree.nodes['Cut to patina'].color_ramp
        for elem,color in zip(ramp.elements,stops):
            elem.color = shared._linear(color)

    zinc = mats['COVER_Old passivation']
    patina(zinc,('#F1E6BA','#D2A960','#8A5F3F'))
    head = bpy.data.objects['COVER_Head 07']
    head.data.materials[head.data.materials.find('COVER_Fastener')] = zinc
    collar = bpy.data.objects['COVER_Countersinks'].data
    rubbed = mats['COVER_Rolled collar'].copy()
    rubbed.name = 'COVER_Oxide in collar'
    patina(rubbed,('#EACFAD','#C17C49','#784537'))
    collar.materials.append(rubbed)
    slot = collar.materials.find('COVER_Rolled collar')
    for face in collar.polygons:
        if face.material_index == slot:
            x,y,z = face.center
            i = round(atan2(y,x)*4./pi)%8
            if i in cover.BRUISED:
                face.material_index = len(collar.materials)-1


LENS = 60.
STOP = 32.
CANT = -19.5
# The rail is measured from the centre of the hatch in aircraft axes.
# Leave enough run at both ends for a cut into a moving shot.
RAIL = (
    (-14, (-.3702, -.5988, .4271), .598, .458),
    (  1, (-.3438, -.5958, .4368), .591, .459),
    ( 29, (-.2965, -.5863, .4619), .575, .461),
    ( 57, (-.2570, -.5764, .4689), .562, .455),
    ( 84, (-.2290, -.5665, .4730), .550, .451),
    ( 97, (-.2179, -.5628, .4746), .545, .450),
)


def seat():
    x,y = base.COVER_XY
    # In the tangent plane, Y points across the starboard surface.
    normal = (base.wing_point(x+.001,y)-base.wing_point(x-.001,y)).cross(
        base.wing_point(x,y+.001)-base.wing_point(x,y-.001)).normalized()
    return Vector((0,0,1)).rotation_difference(normal).to_matrix()


def frame_cover(cam):
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.constraints.clear()
    cam.parent = base.jet()
    cam.rotation_mode = 'XYZ'
    glass = cam.data
    glass.lens = LENS
    glass.sensor_fit = 'HORIZONTAL'
    glass.sensor_width = 36.
    glass.shift_x = glass.shift_y = 0.
    glass.dof.focus_object = None
    filmlook.dof(cam, 'close')
    # Stop this 60 mm macro past the kit's f/11 portrait
    # preset to keep the near and far screws in the same sharp zone.
    glass.dof.aperture_fstop = STOP
    A = seat()
    centre = Vector(base.COVER) + A @ Vector((0,0,.00253))
    for f, pos, u, v in RAIL:
        cam.location = Vector(base.COVER) + Vector(pos)
        square = base.rider_rot(cam.location, centre) @ Matrix.Rotation(radians(CANT),3,'Z')
        target = Vector(((u-.5)*36., (.5-v)*20.25, -LENS))
        R = square @ target.rotation_difference(Vector((0.,0.,-1.))).to_matrix()
        cam.rotation_euler = R.to_euler('XYZ',cam.rotation_euler)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        # Split focus between the small station mark and the silver.
        back = R.col[2]
        mid = (cam.location-centre).dot(back)
        spread = base.COVER_RADIUS * hypot(back.dot(A.col[0]), back.dot(A.col[1]))
        glass.dof.focus_distance = mid - spread**2/mid - .006
        glass.dof.keyframe_insert('focus_distance',frame=f)
    for owner in (cam,glass):
        for curve in owner.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.handle_left_type = key.handle_right_type = 'AUTO_CLAMPED'
    # A trace of movement in the mount itself. The airframe already
    # supplies the pitch and roll. No second track of the aircraft.
    craft.sway(cam,'delta_rotation_euler',0,.00067,24.,76)
    craft.sway(cam,'delta_rotation_euler',2,.00079,35.,103)


def receivers(sc):
    # Light linking follows the metal through the bank. No set transforms.
    rec = bpy.data.collections.new("S3_Starboard return")
    for ob in sc.objects:
        if ob.type == 'MESH' and (ob.name.startswith(("COVER_", "SKIN_")) or
                                  ob.name == base.JET+".Starboard.Ogive"):
            rec.objects.link(ob)
    return rec


def reflection(sc, rec, name, az, el, width, height, power, rgb, envelope):
    """A long opening in the southern arc. True bearings, angular extents."""
    distance = 25.
    d = bpy.data.lights.new("S3_"+name, 'AREA')
    ob = bpy.data.objects.new(d.name, d)
    sc.collection.objects.link(ob)
    d.shape = 'ELLIPSE'
    d.size = 2 * distance * tan(radians(width/2))
    d.size_y = 2 * distance * tan(radians(height/2))
    d.color = rgb
    d.diffuse_factor = 0.
    d.cycles.max_bounces = 1
    ob.visible_diffuse = False
    ray = shared._bearing(az, el)
    ob.location = base.world(base.COVER) + distance*ray
    ob.rotation_euler = ray.to_track_quat('Z','Y').to_euler()
    ob.light_linking.receiver_collection = rec
    # Small changes in the exposed length of each colour in the broken
    # rim. The camera and 001's own bank carry them across the surfaces.
    for f, portion in envelope:
        d.energy = pi*d.size*d.size_y*power*portion
        d.keyframe_insert('energy',frame=f)


def returns(sc):
    rec = receivers(sc)
    if not rec.objects:
        return
    # Reduce the vertical spread of the bright SW opening in the actual
    # sky as well as in the narrow linked return. Soft blue runs on
    # beyond the copper and fades towards the near edge of the plate.
    air = base.air_mat()
    if air and 'LOOK_SW skylight' in air.node_tree.nodes:
        ramp = air.node_tree.nodes['LOOK_SW skylight'].color_ramp
        stops = ((.305,(.005,.006,.009)),(.392,(.184,.172,.189)),
                 (.448,(.263,.164,.071)),(.457,(3.60,3.20,2.74)),
                 (.467,(.126,.48,.69)),(.533,(.072,.16,.355)),(.707,(0.,0.,0.)))
        for elem, (z,rgb) in zip(list(ramp.elements),stops):
            elem.position = z
            elem.color = (*rgb,1.)
    fill = sc.world.node_tree.nodes.get('LOOK_Diffuse sky')
    if fill:
        fill.inputs['Strength'].default_value *= 2.**.43
    sky = bpy.data.objects.get('COVER_LAMP_Sky')
    if sky and sky.type == 'LIGHT':
        sky.data.energy *= .41
    # The slot's filed land sees 216.4 degrees true, 3 degrees below
    # horizontal at f57. The broader light first finds the collar at f29.
    reflection(sc, rec, 'Low cream', 217.9, -3., 5.3, .39, 42.,
               (1.,.738,.42), ((-7,.13),(8,.35),(29,1.),(42,.42),(57,.032),(89,.04)))
    reflection(sc, rec, 'Slot', 216.12, -2.877, 1.705, .43, 14.75,
               (1.,.95,.855), ((-5,.02),(35,.04),(48,.15),(57,1.),(65,.33),(91,.03)))
    # Soft, high scatter above the rim. Cross the joint in the same
    # reflection to describe the different histories of the two paints.
    reflection(sc, rec, 'Dust', 212.6, 27.22, 26., .55, 10.55,
               (1.,.522,.221), ((-9,.65),(23,.95),(39,.89),(70,.58),(97,.48)))
    reflection(sc, rec, 'High blue', 219., 28.72, 25., 1.57, 1.70,
               (.11,.484,.851), ((-9,.61),(17,.82),(38,1.),(66,.78),(94,.58)))
    reflection(sc, rec, 'Rolled return', 219., 64., 43., 9., .63,
               (.367,.661,1.), ((-4,.32),(25,.53),(51,.77),(71,1.),(98,1.02)))


def apply():
    sc = bpy.context.scene
    frame_cover(sc.camera)
    if 'SKIN_Satin.white' in bpy.data.materials:
        service_skin()
    if 'SKIN_Service' in bpy.data.images and 'COVER_Service' in bpy.data.images:
        working_surface()
    if 'COVER_Pressed inspection plate' in bpy.data.objects:
        fasteners()
        enamel = bpy.data.materials['COVER_RR58 enamel'].node_tree.nodes
        enamel['Aged clear coat'].inputs['To Max'].default_value = .104
        enamel['Buff'].inputs['To Max'].default_value = .197
        inputs = enamel['Principled BSDF'].inputs
        inputs['Coat IOR'].default_value = 1.61
        inputs['Specular IOR Level'].default_value = .51
        # Narrow the highest polish, retaining the roughness at the seats.
        coat = inputs['Coat Roughness'].links[0].from_node
        if getattr(coat,'operation',None) == 'MAXIMUM':
            coat.inputs[1].default_value = .041
    returns(sc)
    sc.view_settings.exposure = .15
    filmlook.motion_blur(sc)
    sc.frame_set(1)
