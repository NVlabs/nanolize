"""G | 11:30 UT. Blender 4.5. Distances in metres, angles in degrees unless noted.
Coordinates in contracts and regions are world. Skin stations below are aircraft-local.
The moving frame has its origin at the white nose at trim.
"""
from math import radians as rad, sin, cos, tan, pi, sqrt
import bpy
from mathutils import Vector, Euler, Matrix
import shared

SHOT_FRAMES = {'S1':196, 'S2':140, 'S3':84, 'S4':84, 'S5':111}
FILM_START = {'S1':2741, 'S2':2937, 'S3':3077, 'S4':3161, 'S5':3245}
FPS, LAST = 24, 216
LAT, LON, ALT, TRACK, PITCH, MACH, SPEED = 18.8, 2.8, 17000., 100., 1.5, 2.05, 567.
SUN_AZ, SUN_EL, NORTH, MOON = 49., 83., 231., (-.030,-.041)
U = shared._bearing(SUN_AZ,SUN_EL)
Q = (-U).to_track_quat('Z','Y').to_matrix()
SUN_DISTANCE = 100000.
SOLAR_RADIUS = SUN_DISTANCE*tan(rad(shared.SUN_DEG/2))
SLANT = 660.
DISC = 2*SLANT*tan(rad(shared.SUN_DEG/2))*shared.MOON_RATIO
AXIS = shared._bearing(22)*82000.
R_UMBRA, AXIS_SPEED = 128500., 2165/3.6
GROUND_AXIS = AXIS - (ALT/U.z)*Vector((U.x,U.y,0))
EARTH_R, HORIZON_M, DIP = shared.EARTH_RADIUS, 466000., 4.18
ROCK_MSL, LAND_R, FADE_START, FADE_END = 545., 230000., 85000., 220000.
DUST_R = (115000.,310000.)
# Approximate shell intersections, useful for framing terrain at the baseline lenses.
S4_LAND_XY = ((-4500.,-127000.),(104000.,-10000.))
S5_BEARINGS = (193.,233.)
S5_LAND_R = (100000.,220000.)
# Azimuth, range, height MSL, width and depth of two trial dust shelves.
SHELVES = ((200.,183000.,7010.,42000.,1930.), (221.,236000.,5650.,62800.,2300.))

AFT = -shared._bearing(TRACK)
V_LAND = SPEED*AFT
TRIM = (0.,rad(PITCH),rad(-90-TRACK))
R = Euler(TRIM,'XYZ').to_matrix()
JET = 'G_001'
JET_ROOT = JET+'.F-WTSS'
LENGTH, SPAN, TUBE, PROBE = shared.LENGTH,shared.SPAN,shared.DIAMETER,shared.PROBE
LE, TE, Z = shared._wing_le,shared._wing_te,shared._wing_z
HINGE_X, PIPES, REG = shared._WING_HINGE,shared._WING_PIPES,shared._WING_REG
CTRL_SPANS = ((.70,4.182),(7.018,9.59),(9.61,11.703))
COVER_XY, COVER_RADIUS, COVER_BOLT_R = (37.85,5.07), .147,.124
# Sampled (radius, local normal offset) from outer seal to inner rim. A reference
# for the COVER builder, tested with the real horizon reflection at DETAIL_POS.
BEVEL_SAMPLE = ((.1448,.0012),(.1443,.00235),(.1438,.00275),(.1431,.00296),
                (.1404,.00362),(.1397,.00378),(.139,.00385))
# Screw on the 45 degree radial. Slot wall test in cover tangent coordinates,
# degrees CCW from +x toward +y. Returns the southern band near frame 57.
SLOT_RADIAL, SLOT_NORMAL, SLOT_SLOPE = 45., 70., 14.47
COVER = (*COVER_XY, Z(*COVER_XY))
COVER_CLEAR = .195
ROOT_END, TIP_START, LIP_WIDTH = .70+110*11.011/188, 11.72, .60
LAMP_Y = 12.28
LAMP_X = LE(LAMP_Y)
LAMP_Z = Z(LAMP_X,LAMP_Y)
MOUNT = shared.WING_MOUNT
MOUNT_AFT, MOUNT_DOWN, MOUNT_MM = shared.WING_AFT_DEG,shared.WING_DOWN_DEG,shared.WING_LENS_MM
AIR_PREFIXES = ('AIR_EMIT_G','P_Air')
SUN_PREFIXES = ('CORONA_EMIT_G','P_Sun')
WORLD_RGB = (.042,.055,.087)
# Additional clear air near zenith. Stops are (sine of elevation, linear RGBA).
HIGH_AIR = ((.60,(.004,.006,.024,0.)),(.975,(.020,.046,.124,1.)),
            (1.,(.025,.022,.073,1.)))
# Lamp rectangles represent the clear southern and northern bands reflected in the tube.
# (source, aim, width, height, W, linear RGB)
STRIPS = (((42,36,-3),(36,0,-.6),36.,2.,4400.,(.37,.68,1.)),
          ((10,-36,-3),(14,0,-.6),32.,1.3,2500.,(1.,.62,.38)))
# Migration of the southern reflection, in metres aft of its nominal station.
# Translate the strip and its aim together, keeping it parallel to the horizon.
COOL_SHIFT = ((-24,15.), (1,13.), (51,6.), (113,-8.), (165,-12.5), (216,-10.))
# Local frame, bank, pitch departure. S5 returns to exactly the common trim before the cut.
ATTITUDE = ((-22,-.16,.015),(1,-.09,.0),(27,.063,-.027),(57,.242,-.043),
            (74,.145,-.013),(97,0.,0.),(112,0.,0.),(134,-.037,.012),
            (158,-.264,.049),(186,-.151,.025),(196,-.09,.0),(226,.08,-.024))
# Long lenses. The axis passes through an EMPTY point at wing height.
# SUN_GATE is local to the aircraft at trim. Lens tuple = mm, f-stop, focus m.
SUN_GATE = (31.,17.75,0.)
LENSES = {'S1':(300.,8.,1320.), 'S2':(640.,22.,1320.), 'S3':(48.,16.,.898),
          'S4':(39.,8.,13.2), 'S5':(MOUNT_MM,11.,10.)}
# keys = (local frame, displacement right/up perpendicular to sun ray in unrolled Q,
#         solar centre u,v from top left, camera roll). Movement is a slow slip in formation.
CHASER = {
'S1': ((1,-.59,-.39,.507,.286,-25.1),(57,-.24,-.27,.503,.281,-25.03),
       (126,.41,.075,.491,.282,-24.92),(196,.74,.30,.482,.289,-24.88)),
'S2': ((1,.74,.30,.580,.466,-24.88),(43,.52,.22,.585,.463,-24.91),
       (100,-.28,-.055,.594,.460,-24.97),(140,-.49,-.21,.598,.463,-25.01))}
# Skin mounts. Coordinates and aims in aircraft space. Aim values are points.
MOUNT_RAY = Vector((sin(rad(MOUNT_AFT)), cos(rad(MOUNT_AFT)), -tan(rad(MOUNT_DOWN))))
def offset(p,v):
    return tuple(Vector(p)+Vector(v))
DETAIL_POS = offset(COVER,(-.282,-.587,.463))
FIN_POS = (49.88,.51,5.50)
RIDERS = {
'S3': ((1,offset(DETAIL_POS,(-.056,.031,-.034)),offset(COVER,(-.059,-.009,.015))),
       (36,offset(DETAIL_POS,(-.008,.004,.001)),offset(COVER,(-.048,-.008,.005))),
       (63,offset(DETAIL_POS,(.026,-.012,.022)),offset(COVER,(-.035,-.005,.001))),
       (84,offset(DETAIL_POS,(.041,-.017,.033)),offset(COVER,(-.032,-.002,.002)))),
'S4': ((1,FIN_POS,(41.80,10.49,-.39)), (45,FIN_POS,(41.56,10.36,-.44)),
       (84,FIN_POS,(41.33,10.19,-.49))),
'S5': ((1,MOUNT,offset(MOUNT, MOUNT_RAY*9+Vector((.14,0,-.033)))),
       (48,MOUNT,offset(MOUNT,MOUNT_RAY*9+Vector((.078,0,-.014)))),
       (92,MOUNT,offset(MOUNT,MOUNT_RAY*9)),(111,MOUNT,offset(MOUNT,MOUNT_RAY*9)))}

def world(p):
    """Trim only. Parent skin details to jet() with object.location in local coordinates."""
    return R @ Vector(p)

def jet():
    return bpy.data.objects[JET_ROOT]

def wing_point(x,y,dz=0.,top=True):
    return Vector((x,y,Z(x,y,top)+dz))

def ground_z(x,y,msl=ROCK_MSL):
    return sqrt((EARTH_R+msl)**2-x*x-y*y)-EARTH_R-ALT

def collection(name):
    c=bpy.data.collections.get(name)
    if not c:
        c=bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c

def _move_since(old,col):
    for o in set(bpy.data.objects)-old:
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)

def air_mat():
    # build.py deletes objects on a failed build. Skip orphaned materials.
    for pre in AIR_PREFIXES:
        mat=bpy.data.materials.get(pre+'.rim')
        if mat and bpy.data.objects.get(pre+'.Atmosphere'):
            return mat
    return None

def solar_root():
    return next((bpy.data.objects[p+'.totality'] for p in SUN_PREFIXES if bpy.data.objects.get(p+'.totality')),None)

def make_air(proxy=False):
    """Call ONCE from AIR.build(). P_Air is removed by build.py after success."""
    pre=AIR_PREFIXES[int(proxy)]
    before=set(bpy.data.objects)
    root=shared.horizon(prefix=pre,phase='middle',gain=1.,partial=0.)
    # Use the same directional sky for camera and reflection. The alpha fade
    # confines this change well above the G/H rim and its image in the wing.
    t=bpy.data.materials[pre+'.rim'].node_tree
    t.nodes['Afterglow'].color_ramp.elements[-1].color=(.022,.03,.085,1.)
    z=next(n for n in t.nodes if n.bl_idname=='ShaderNodeSeparateXYZ').outputs[2]
    ramp=t.nodes.new('ShaderNodeValToRGB')
    ramp.name=ramp.label='High air'
    ramp.location=(2340,510)
    stops=ramp.color_ramp.elements
    for i,(s,col) in enumerate(HIGH_AIR):
        el=stops[i] if i<2 else stops.new(s)
        el.position=s
        el.color=col
    t.links.new(z,ramp.inputs[0])
    m=t.nodes.new('ShaderNodeMixRGB')
    m.name=m.label='Zenith'
    m.location=(2600,390)
    t.links.new(ramp.outputs[1],m.inputs[0])
    t.links.new(t.nodes['Afterglow'].outputs[0],m.inputs[1])
    t.links.new(ramp.outputs[0],m.inputs[2])
    t.links.new(m.outputs[0],t.nodes['Air'].inputs[1])
    if proxy:
        # Outer dust is 400+ km away. The camera translates east, the
        # corresponding unnormalised viewing coordinate increases in x.
        drift=t.nodes['Drift'].outputs[0]
        for f in (1,216):
            drift.default_value=-V_LAND.x*(f-1)/(FPS*HORIZON_M)
            _keys(drift,f,'default_value')
        for fc in t.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'
    _move_since(before,collection('PROXY_AIR' if proxy else 'AIR'))
    return root

def make_eclipse(proxy=False):
    """Call ONCE from CORONA.build(). Keep the constraint and prefix for camera replacement."""
    pre=SUN_PREFIXES[int(proxy)]
    before=set(bpy.data.objects)
    root=shared.eclipse(SUN_DISTANCE*U,Q.to_euler(),pre,radius=SOLAR_RADIUS,
                        north=NORTH,moon=MOON,bead=0)
    # Combined radiance is zero on the C3 layer in this scene. Preserve its data.
    bpy.data.objects[pre+'.contact'].hide_render=True
    con=root.constraints.new('COPY_LOCATION')
    con.name='Follow lens only'
    con.use_offset=True
    con.target=bpy.context.scene.camera
    _move_since(before,collection('PROXY_CORONA' if proxy else 'CORONA'))
    return root

def chase_pose(dx,dy,u,v,roll,mm):
    """World position & orientation. Map the physical solar ray to gate coordinates u,v."""
    pos=world(SUN_GATE)-U*SLANT+Q@Vector((dx,dy,0))
    local=Vector(((u-.5)*36/mm,(.5-v)*20.25/mm,-1)).normalized()
    orient=Q@Matrix.Rotation(rad(roll),3,'Z')@local.rotation_difference(Vector((0,0,-1))).to_matrix()
    return pos,orient

def clear_gap(cam=None):
    """Build-time framing aid for S1/2. Visible angular gap in lunar diameters.
    Call after scene.frame_set(f). Assumes the Sun remains outside the starboard
    wing and above x30-40. A value over 1 clears a Moon. Allow a few percent
    margin for the finite edge, final surface details and optical effects.
    """
    cam=cam or bpy.context.scene.camera
    eye=cam.matrix_world.translation
    axis=(U*SUN_DISTANCE+Q@Vector((*MOON,.006))*SOLAR_RADIUS).normalized()
    basis=jet().matrix_world
    best=1.
    for j in range(605):
        y=.70+.02*j
        ray=(basis@wing_point(LE(y),y)-eye).normalized()
        if ray.dot(axis)>0:
            best=min(best,axis.cross(ray).length)
    radius=SOLAR_RADIUS*shared.MOON_RATIO/(SUN_DISTANCE-.006*SOLAR_RADIUS)
    return .5*(best/radius-1.)

def rider_rot(loc,aim):
    """Camera orientation LOCAL to aircraft. World vertical at trim."""
    w=(world(aim)-world(loc)).to_track_quat('-Z','Y').to_matrix()
    return R.transposed()@w

def _keys(ob,f,*paths):
    for path in paths:
        ob.keyframe_insert(data_path=path,frame=f)

def _cameras():
    col=collection('G_Cameras')
    for sid,(mm,stop,focus) in LENSES.items():
        name='CAM_'+sid
        d=bpy.data.cameras.new(name)
        o=bpy.data.objects.new(name,d)
        col.objects.link(o)
        d.lens=mm
        d.sensor_fit='HORIZONTAL'
        d.sensor_width=36.
        d.clip_start=.008 if sid in RIDERS else 1.
        d.clip_end=1200000.
        d.dof.use_dof=True
        d.dof.aperture_fstop=stop
        d.dof.aperture_blades=8
        d.dof.focus_distance=focus
        if sid in RIDERS:
            o.parent=jet()
            poses=[(f,loc,rider_rot(loc,aim)) for f,loc,aim in RIDERS[sid]]
        else:
            poses=[(key[0],*chase_pose(*key[1:],mm)) for key in CHASER[sid]]
        for f,loc,orient in poses:
            o.location=loc
            o.rotation_euler=orient.to_euler('XYZ',o.rotation_euler)
            _keys(o,f,'location','rotation_euler')
    bpy.context.scene.camera=bpy.data.objects['CAM_S1']

def skin_material(region):
    """Dedicated, single-user-by-region white RR58 enamel. Safe to modify in place."""
    return bpy.data.materials['G_Enamel.'+region]

def _isolate_paint():
    # Isolate the upper panels from the lower surface, without a single new
    # vertex or break in normals. Boundary follows shared.py row 110 of 188.
    for part in ('KEEL','BLADE','SKIN','INK','TRIM','PODS'):
        m=bpy.data.materials[JET+'.white'].copy()
        m.name='G_Enamel.'+part
    def replace(name,part):
        mesh=bpy.data.objects[JET+'.'+name].data
        mesh.materials[0]=skin_material(part)
        return mesh
    replace('Monocoque','KEEL')
    # Split the shading at the control returns. Interpolating across a corner
    # paints a spurious reflection of the horizon across the whole hinge.
    inside=shared.finish('gasket','G_Control')
    def returns(mesh):
        mesh.set_sharp_from_angle(angle=rad(48))
        slot=len(mesh.materials)
        mesh.materials.append(inside)
        for poly in mesh.polygons:
            if not poly.use_smooth:
                poly.material_index=slot
    for side in ('Starboard.','Port.'):
        replace(side+'OlympusPair','PODS')
        returns(replace(side+'Tip','TRIM'))
        for i in (1,2,3):
            returns(replace(side+'Elevon'+str(i),'TRIM'))
        ob=bpy.data.objects[JET+'.'+side+'Ogive'].data
        ob.materials.append(skin_material('BLADE'))
        if side=='Starboard.':
            ob.materials.append(skin_material('SKIN'))
            ob.materials.append(skin_material('INK'))
        indices=[0]*len(ob.polygons)
        for j in range(189):
            k=j*161
            if side=='Starboard.':
                indices[k:k+80]=[2 if j<110 else 3]*80
            indices[k+80:k+161]=[1]*81
        ob.polygons.foreach_set('material_index',indices)
        returns(ob)
        ob.update()

# Baseline cues on the shared hardware. TRIM may tune or replace both.
NAV_GRAZE = (.06837,-.991684,.109032)
TRIM_CUE = ((1,0.),(14,0.),(29,1.),(40,.83),(68,.0),(216,.0))
def _controls():
    for side in ('Port','Starboard'):
        for i,angle in ((2,-.17),(3,-.36)):
            o=bpy.data.objects[JET+'.'+side+'.Elevon'+str(i)]
            for f,k in TRIM_CUE:
                o.rotation_euler.y=rad(angle*k)
                o.keyframe_insert('rotation_euler',index=1,frame=f)
    # Optical cutoff of the recessed fitting seen from below. The green source
    # stays powered at 7. Its spill can still be seen beneath the masked lens.
    t=bpy.data.materials['G_EMIT_001.greenlight'].node_tree
    p=t.nodes.get('Principled BSDF')
    def node(kind,name,x,y):
        n=t.nodes.new('ShaderNode'+kind)
        n.name=n.label=name
        n.location=(x,y)
        return n
    geo=node('NewGeometry','View ray',-1340,560)
    view=node('VectorTransform','In lamp axes',-1110,560)
    view.vector_type='VECTOR'
    view.convert_from='WORLD'
    view.convert_to='OBJECT'
    t.links.new(geo.outputs['Incoming'],view.inputs[0])
    d=node('VectorMath','Grazing angle',-900,560)
    d.operation='DISTANCE'
    t.links.new(view.outputs[0],d.inputs[0])
    d.inputs[1].default_value=NAV_GRAZE
    cut=node('MapRange','Lens hood',-675,560)
    cut.interpolation_type='SMOOTHERSTEP'
    cut.inputs[1].default_value=.00024
    cut.inputs[2].default_value=.00069
    t.links.new(d.outputs[1],cut.inputs[0])
    # Only the outgoing emission colour is gated. Keep the lacquer response.
    tint=node('MixRGB','Transmission',-435,560)
    tint.inputs[1].default_value=(0.,0.,0.,1.)
    tint.inputs[2].default_value=p.inputs['Emission Color'].default_value[:]
    t.links.new(cut.outputs[0],tint.inputs[0])
    t.links.new(tint.outputs[0],p.inputs['Emission Color'])

def _aircraft():
    before=set(bpy.data.objects)
    root=shared.concorde((0,0,0),TRIM,JET,state='cruise')
    _move_since(before,collection('G_Prototype'))
    _isolate_paint()
    for f,bank,pitch_delta in ATTITUDE:
        root.rotation_euler=(rad(bank),rad(PITCH+pitch_delta),TRIM[2])
        _keys(root,f,'rotation_euler')
    # Clear just the shared, flat stencil rings and heads under the hero cover.
    import bmesh
    for key in ('seam','alloy','steel'):
        ob=bpy.data.objects[JET+'.Starboard.Skin.'+key]
        bm=bmesh.new()
        bm.from_mesh(ob.data)
        p=Vector(COVER)
        toss=[v for v in bm.verts if (v.co-p).length<.159 and v.co.z>p.z-.035]
        bmesh.ops.delete(bm,geom=toss,context='VERTS')
        bm.to_mesh(ob.data)
        ob.data.update()
        bm.free()
    for key in ('redlight','greenlight','whitelight'):
        m=bpy.data.materials.get(JET+'.'+key)
        if m:
            m.name='G_EMIT_001.'+key

def _lighting(sc):
    w=bpy.data.worlds.new('G_BlueFill')
    w.use_nodes=True
    w.node_tree.nodes.get('Background').inputs[0].default_value=(*WORLD_RGB,1.)
    sc.world=w
    col=collection('G_Light')
    before=set(bpy.data.objects)
    shared.shadow(prefix='G_Shadow',phase='middle')
    _move_since(before,col)
    def light(name,typ,location,direction,energy,rgb):
        name='G_LAMP_'+name
        d=bpy.data.lights.new(name,typ)
        d.color=rgb
        d.energy=energy
        o=bpy.data.objects.new(name,d)
        col.objects.link(o)
        o.location=location
        o.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
        return o
    sun=light('Sun','SUN',U*1000,-U,85.,(1,.969,.918))
    sun.data.angle=0.
    link=collection('G_BellyReceivers')
    link.objects.link(bpy.data.objects[JET+'.Monocoque'])
    for k,(src,tgt,sx,sy,power,color) in enumerate(STRIPS):
        ob=light(('Cool','Warm')[k],'AREA',world(src),world(tgt)-world(src),power,color)
        ob.data.shape='RECTANGLE'
        ob.data.size=sx
        ob.data.size_y=sy
        ob.data.diffuse_factor=0.
        ob.light_linking.receiver_collection=link
        if k==0:
            for f,dx in COOL_SHIFT:
                ob.location=world(offset(src,(dx,0,0)))
                _keys(ob,f,'location')

# ----- Simple solids. Shared flight hardware stays in the set as the attachment surface. -----
def _box(c,name,lo,hi,parent=None,mat=None):
    b=shared._Build(c.name,(0,0,0),(0,0,0),name+'.origin',parent=parent)
    b.root.users_collection[0].objects.unlink(b.root)
    c.objects.link(b.root)
    ob=b.box(name,(Vector(lo)+Vector(hi))*.5,Vector(hi)-Vector(lo),mat)
    ob.users_collection[0].objects.unlink(ob)
    c.objects.link(ob)
    if mat is None:
        ob.display_type='WIRE'
        ob.hide_render=True  # the shared exterior already fills this block
    return ob

# In aircraft space, boxes for the detail passes. Hardware beneath them is permanent.
BLOCKS = {
 'KEEL': [((-PROBE,-TUBE/2,-1.46),(LENGTH,TUBE/2,TUBE/2))],
 'PODS': [((35.03,y-1.418,-2.41),(47.63,y+1.418,-.63)) for y in (-5.6,5.6)],
 'BLADE': [((LE(.7),a,-1.35),(44.63,b,-.48)) for a,b in ((-11.72,-.7),(.7,11.72))],
 'TRIM': [((LE(TIP_START),a,-1.48),(46.64,b,-1.18)) for a,b in
          ((-SPAN/2,-TIP_START),(TIP_START,SPAN/2))]+
         [((44.619,a,-1.29),(TE(a),b,-.59)) for lo,hi in CTRL_SPANS
          for a,b in ((lo,hi),(-hi,-lo))],
 'SKIN': [((LE(.7),.70,-.76),(44.63,ROOT_END,-.12))],
 'INK': [((LE(ROOT_END),ROOT_END,-1.34),(44.63,TIP_START,-.62))],
 'COVER': [((37.655,4.875,-.49),(38.045,5.265,-.425))]}

def _earth_motion(ob):
    origin=ob.location.copy()
    for f in (1,LAST):
        ob.location=origin+V_LAND*((f-1)/FPS)
        _keys(ob,f,'location')
    for curve in ob.animation_data.action.fcurves:
        for key in curve.keyframe_points: key.interpolation='LINEAR'

def _dust_proxy():
    c=collection('PROXY_LIFE')
    g=shared._Graph('P_Suspended')
    g.mat.cycles.emission_sampling='NONE'
    uv=g.node('TexCoord',-5).outputs['Generated']
    v=g.vec('SUBTRACT',uv,(.5,.5,.5),-4)
    v=g.vec('MULTIPLY',v,(2.,0.,2.),-3)
    d=g.vec('LENGTH',v,None,-2)
    n=g.bind(g.node('TexNoise',-2),[(0,v),('Scale',4.5),('Detail',3.)])
    x=g.math('ADD',d,g.math('MULTIPLY',n,.70,-1),0)
    mask=g.bind(g.node('MapRange',1),[(0,x),(1,.3),(2,1.07),(3,.43),(4,0.)])
    tr=g.node('BsdfTransparent',2).outputs[0]
    em=g.bind(g.node('Emission',2),[(0,(.052,.031,.022,1))])
    g.to_surface(g.bind(g.node('MixShader',3),[(0,mask),(1,tr),(2,em)]),4)
    for az,r,h,width,height in SHELVES:
        x,y,_=shared._bearing(az)*r
        o=_box(c,'Suspended dust',(-width/2,-1,-height/2),(width/2,1,height/2),mat=g.mat)
        o.data.clear_geometry()
        o.data.from_pydata([(u*width/2,0,v*height/2) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))],[],[(0,1,2,3)])
        o.data.update()
        o.location=(x,y,ground_z(x,y,h))
        o.rotation_euler.z=-rad(az)
        o.visible_glossy=o.visible_shadow=o.visible_diffuse=False
        _earth_motion(o)

def _standins():
    for code,blocks in BLOCKS.items():
        for a,b in blocks:
            _box(collection('PROXY_'+code),code,a,b,jet())
    before=set(bpy.data.objects)
    b=shared._Build('P_Cover',COVER,(0,0,0),'Seat',parent=jet())
    normal=(wing_point(COVER[0]+.01,COVER[1])-wing_point(COVER[0]-.01,COVER[1])).cross(
        wing_point(COVER[0],COVER[1]+.01)-wing_point(COVER[0],COVER[1]-.01)).normalized()
    b.root.rotation_euler=Vector((0,0,1)).rotation_difference(normal).to_euler()
    b.rod('Seal',(0,0,-.005),(0,0,.0017),.147,'gasket',96)
    b.rod('Cap',(0,0,.0017),(0,0,.0036),.139,'white',96,.138)
    # Rounded polished bevel catches the true far horizon, even in the blockout.
    lip=b.mat('chrome')
    p=lip.node_tree.nodes.get('Principled BSDF')
    p.inputs['Roughness'].default_value=.073
    n=384
    radii=BEVEL_SAMPLE
    b.mesh('Lip',[(r*cos(i*2*pi/n),r*sin(i*2*pi/n),z) for r,z in radii for i in range(n)],
           [(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(radii)-1) for i in range(n)],lip,True)
    # The proxy is a reflection and focus test for the two close surface passes.
    # A cloth swept across the cap changes gloss along arcs, strongest near the edge.
    g=shared._Graph('P_Cover.Enamel')
    uv=g.node('TexCoord',-7).outputs['Object']
    arc=g.vec('LENGTH',g.vec('ADD',uv,(-.018,.042,0),-6),None,-5)
    n=g.node('TexNoise',-4)
    n.noise_dimensions='1D'
    wipe=g.bind(n,[('W',arc),('Scale',610.),('Detail',2.)])
    fleck=g.bind(g.node('TexNoise',-4),[(0,uv),('Scale',64.),('Detail',5.),('Roughness',.68)])
    coat=g.math('ADD',g.math('MULTIPLY',wipe,.35,-3),g.math('MULTIPLY',fleck,.65,-3),-2)
    rough=g.bind(g.node('MapRange',-1),[(0,coat),(1,.28),(2,.72),(3,.148),(4,.233)])
    paint=g.ramp(fleck,[(.26,(.49,.52,.55)),(.55,(.57,.61,.64)),(.72,(.66,.68,.68))],-1,'Lacquer')
    shader=g.bind(g.node('BsdfPrincipled',1),[('Base Color',paint),('Roughness',rough),
                    ('Metallic',.17),('Coat Weight',.19),('Coat Roughness',rough)])
    g.to_surface(shader,2)
    b.rod('Disc',(0,0,.00365),(0,0,.00385),.140,g.mat,256)
    def rolled(name,x,y,profile,metal):
        count=96
        verts=[(x+r*cos(i*2*pi/count),y+r*sin(i*2*pi/count),z) for r,z in profile for i in range(count)]
        faces=[(k+i,k+(i+1)%count,k+count+(i+1)%count,k+i+count)
               for k in range(0,len(verts)-count,count) for i in range(count)]
        return b.mesh(name,verts,faces,metal,True)
    b.rod('Centre',(0,0,.00378),(0,0,.0042),.015,'steel',96)
    rolled('Boss',0,0,[(.0156,.00383),(.0152,.00407),(.0148,.00424),(.014,.00428)],'alloy')
    b.box('Key',(0,0,.00421),(.024,.0048,.00032),'alloy',.00014).rotation_euler.z=-.48
    for i in range(8):
        x,y=COVER_BOLT_R*cos(i*pi/4),COVER_BOLT_R*sin(i*pi/4)
        b.rod('Seat',(x,y,.00380),(x,y,.00394),.0076,'rubber',72)
        rolled('Return',x,y,[(.0081,.00383),(.00788,.00396),(.00757,.00401),(.00730,.00392)],'alloy')
        rolled('Shoulder',x,y,[(.007,.00388),(.00686,.00406),(.00658,.00418),(.00611,.00424),
                               (.0058,.00423)],lip if i==1 else 'alloy')
        b.rod('Screw',(x,y,.00388),(x,y,.00422),.0061,'alloy',72)
        slot=b.box('Slot',(x,y,.00422),(.0098,.0016,.00014),'dark',.000055)
        slot.rotation_euler.z=(.25,-.35,.67,-.23,1.25,-.84,.02,.79)[i]
        if i*45==SLOT_RADIAL:
            a=rad(SLOT_NORMAL)
            slot.rotation_euler.z=a-pi/2
            edge=Vector((x,y,.00446))-Vector((cos(a),sin(a),0))*.00125
            facet=b.box('Facet',edge,(.00130,.0085,.0001),lip,.00004)
            facet.rotation_euler=(0,rad(SLOT_SLOPE),a)
    # Soft reflected blue sky. Constrain it entirely to the replaceable test cap.
    d=bpy.data.lights.new('P_Cover.Sky','AREA')
    d.shape='RECTANGLE'
    d.size,d.size_y,d.energy=3.5,.76,4.6
    d.color=(.42,.70,1.)
    d.diffuse_factor=0.
    o=b._add('Sky',d,None)
    o.location=(1.62,4.21,2.19)
    o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
    _move_since(before,collection('PROXY_COVER'))
    o.light_linking.receiver_collection=collection('PROXY_COVER')
    # Proxy ground slab with a feathered far edge and a hint of eroded folds.
    c=collection('PROXY_LAND')
    g=shared._Graph('P_Reg')
    g.mat.cycles.emission_sampling='NONE'
    co=g.node('TexCoord',-3).outputs['Object']
    # Bedding oblique to the track. Separate the slow change in substrate
    # from the shorter broken outcrops, grading the distant ones into dust.
    p=g.vec('MULTIPLY',co,(.000119,.000065,.00008),-2)
    n=g.bind(g.node('TexNoise',-1),[(0,p),('Scale',.73),('Detail',6.),('Roughness',.52),('Distortion',.19)])
    ledge=g.ramp(n,[(.20,(.024,.015,.012)),(.425,(.021,.013,.011)),(.462,(.014,.009,.007)),
                 (.48,(.008,.006,.006)),(.487,(.019,.012,.009)),(.52,(.009,.006,.006)),
                 (.549,(.013,.008,.006)),(.562,(.026,.016,.011)),(.582,(.015,.009,.007)),
                 (.62,(.012,.008,.008)),(.71,(.025,.015,.012))],0,'Low scarps')
    flats=g.bind(g.node('TexNoise',-1),[(0,co),('Scale',.000082),('Detail',5.),('Roughness',.63)])
    fill=g.bind(g.node('MapRange',0),[(0,flats),(1,.43),(2,.68),(3,.02),(4,.82)])
    a=g.bind(g.node('MixRGB',1),[(0,fill),(1,ledge),(2,(.025,.014,.011,1.))])
    # Fade on horizontal range. Dust fills the view above the true umbral edge.
    v=g.node('NewGeometry',-3).outputs['Position']
    d=g.vec('LENGTH',g.vec('MULTIPLY',v,(1,1,0),-2),None,-2)
    fog=g.bind(g.node('MapRange',-1),[(0,d),(1,25000.),(2,98000.),(4,.86)])
    tone=g.bind(g.node('MixRGB',0),[(0,fog),(1,a),(2,(.023,.015,.013,1.))])
    em=g.bind(g.node('Emission',1),[(0,tone)])
    fade=g.bind(g.node('MapRange',-1),[(0,d),(1,FADE_START),(2,FADE_END)])
    tr=g.node('BsdfTransparent',1).outputs[0]
    # Approximate low blue scatter under the wing by retaining some diffuse world fill.
    scatter=g.math('MULTIPLY',g.node('LightPath',-1).outputs['Is Diffuse Ray'],.23,0)
    transparency=g.math('MAXIMUM',fade,scatter,1)
    mixed=g.bind(g.node('MixShader',2),[(0,transparency),(1,em),(2,tr)])
    g.to_surface(mixed,3)
    ob=_box(c,'Reg',(-LAND_R,-LAND_R,-16600),(LAND_R,LAND_R,ROCK_MSL-ALT),mat=g.mat)
    # One curved interface to avoid a double fade. 5 km cells.
    ob.data.clear_geometry()
    n=96
    vs=[(0,0,0)]
    fs=[(0,i+1,(i+1)%n+1) for i in range(n)]
    for j in range(1,47):
        r=j*LAND_R/46
        h=ground_z(r,0)+ALT-ROCK_MSL
        k=len(vs)
        vs.extend((r*cos(2*pi*i/n),r*sin(2*pi*i/n),h) for i in range(n))
        if j>1:
            fs.extend((k+i-n,k+i,k+(i+1)%n,k+(i+1)%n-n) for i in range(n))
    ob.data.from_pydata(vs,[],fs)
    ob.data.update()
    ob.location=(0,0,ROCK_MSL-ALT)
    _earth_motion(ob)
    _dust_proxy()

def build_base():
    sc=bpy.context.scene
    import cuda_setup
    cuda_setup.enable_cuda(sc)
    r=sc.render
    r.resolution_x,r.resolution_y,r.resolution_percentage,r.fps=3840,2160,100,FPS
    r.fps_base=1.
    r.compositor_device='CPU'
    r.use_motion_blur=True
    r.motion_blur_shutter=.5
    sc.cycles.samples=128
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=5
    sc.cycles.diffuse_bounces=2
    sc.cycles.glossy_bounces=3
    sc.cycles.transparent_max_bounces=12
    sc.cycles.caustics_reflective=sc.cycles.caustics_refractive=False
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    _aircraft()
    _controls()
    _cameras()
    _lighting(sc)
    make_air(True)
    make_eclipse(True)
    _standins()
    setup_shot('S1')

def setup_shot(shot_id):
    sc=bpy.context.scene
    sc.camera=bpy.data.objects['CAM_'+shot_id]
    sc.frame_start,sc.frame_end=1,SHOT_FRAMES[shot_id]
    solar_root().constraints['Follow lens only'].target=sc.camera
    sc.frame_set(1)
