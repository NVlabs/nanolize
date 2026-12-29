"""Four windows in the roof. The service run and intermittent airborne salt.

All distances in apron coordinates. Truck origin is halfway between axles on
the lane. Positive s is both its direction of travel and the prevailing wind.
The dust paths are sampled at build time and saved in the meshes.
"""
from math import sin, cos, pi, exp, sqrt, radians, tau
import bpy
import numpy as np
from mathutils import Vector, Matrix
import base, shared, craft

PREFIX = 'LIFE_'
FIRST, LAST = -3, 221
AXLES = (-1.077, 1.077)
REAR, FRONT = AXLES
TYRE_R, TRACK = .292, 1.327
ROAD_W = 90.
ROAD_RGB = (1., .484, .202)  # 3200 K in the show's linear working colours
ROAD_CONE, ROAD_WIDTH = 95., 5.6
BEACON_PERIOD = 28.4
BEACON_MIN, BEACON_MAX = 3., 6.3

# Each count is sample clumps per moving filament. Radii in metres refer to
# those clumps. Use them to tune visibility at 4K, especially if shutter
# or focal length changes. Salt is lit entirely by the practicals and sky.
SEED = 730630
N_NOSE, NOSE_PEAK, NOSE_R = 238, 33, .00696
NOSE_ALPHA = .42
N_LOW, LOW_PEAKS, LOW_R = (2020, 1370), (39, 88), .0163
LOW_ALPHA = .134
LOW_SOFT = .038
N_RAKE = (57, 43, 64)
RAKE_PEAKS = (17, 47, 94)
RAKE_R = (.0086, .00594, .00835)
RAKE_ALPHA = .464
WING_HALF_WIDTH = 11.85  # frames on either side of the densest part of the gust
WAKE_JOINTS = (2, 3, 5)
N_WAKE = (145, 202, 101)
# Fine salt mixed with the brighter grains. Count and optical weight at
# each of the two closer sites. These use the same wind as the parent gust.
NOSE_FINES = (429, .094)
WING_FINES = (169, .043)


def obj(coll, name, data, parent, origin=(0,0,0)):
    ob = bpy.data.objects.new(PREFIX+name, data)
    coll.objects.link(ob)
    ob.parent = parent
    ob.location = origin
    return ob


def linear(id_block):
    for fc in id_block.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation = 'LINEAR'


def road_film(m):
    """Apron grit rises on the lower pan and fades below the moulding.
    Texture coordinates ride with the panel, including the spring travel.
    """
    tree = m.node_tree
    n,link = tree.nodes.new,tree.links.new
    pos = n('ShaderNodeTexCoord')
    xyz = n('ShaderNodeSeparateXYZ')
    link(pos.outputs['Object'],xyz.inputs[0])
    splash = n('ShaderNodeTexNoise')
    link(pos.outputs['Object'],splash.inputs['Vector'])
    splash.inputs['Scale'].default_value=7.4
    splash.inputs['Detail'].default_value=4.
    splash.inputs['Roughness'].default_value=.615
    def op(code,a,b,clamp=False):
        q = n('ShaderNodeMath')
        q.operation=code
        q.use_clamp=clamp
        for i,v in enumerate((a,b)):
            if isinstance(v,float):
                q.inputs[i].default_value=v
            else:
                link(v,q.inputs[i])
        return q.outputs[0]
    varied = op('MULTIPLY',op('SUBTRACT',splash.outputs[0],.5),.69)
    tide = op('ADD',op('SUBTRACT',.69,xyz.outputs['Z']),varied)
    mask = op('MULTIPLY',tide,2.84,True)
    p=craft.principled(m)
    mix=n('ShaderNodeMixRGB')
    link(mask,mix.inputs[0])
    link(p.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    mix.inputs[2].default_value=shared._linear('#6C5946')
    link(mix.outputs[0],p.inputs['Base Color'])
    rough = p.inputs['Roughness']
    link(op('ADD',rough.links[0].from_socket,op('MULTIPLY',mask,.25)),rough)


def palette():
    mats = {}
    def enamel(tag, hexcode, rough=.43, metal=.09, coat=.12, glow=0.):
        m = bpy.data.materials.new(PREFIX+('EMIT_' if glow else '')+tag)
        m.diffuse_color = shared._linear('#'+hexcode)
        p = craft.principled(m)
        p.inputs['Base Color'].default_value = m.diffuse_color
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal
        p.inputs['Coat Weight'].default_value = coat
        p.inputs['Coat Roughness'].default_value = .18
        if glow:
            p.inputs['Emission Color'].default_value = m.diffuse_color
            p.inputs['Emission Strength'].default_value = glow
            m.cycles.emission_sampling = 'NONE'
        else:
            craft.vary(m, hue=.011, value=.16, rough=.14, scale=3.6, seed=len(mats)+1)
        mats[tag] = m

    for key in ('steel', 'rubber', 'dark', 'alloy', 'gasket'):
        mats[key] = shared.finish(key, PREFIX+'Utility')
    enamel('Stone', 'B9A583',.45,.065,.14)
    enamel('Steelwheel', 'A59C8E', .34, .53)
    enamel('Oxide', '843325', .51, .18)
    enamel('Selvage', 'E9CC9F', .85, 0., 0.)
    enamel('Spare', 'E4DCC3', .37)
    enamel('Rack', '886D53', .52, .39)
    enamel('Sill', '746353', .54)
    enamel('Graphite', '353237', .61, .30)
    enamel('Glass', '343F43', .172, .18, .44)
    enamel('Clouded', 'A7ABA2', .39, .17, .15)
    enamel('Rubbed', '706154', .74, .01, 0)
    enamel('Cloth', 'E6A878', .88, 0., 0.)
    enamel('RoadNear', 'FFC583', .24, .1, .3, 6.7)
    enamel('RoadFar', 'FEC083', .32, .1, .3, 4.1)
    enamel('Tail', 'A92313', .23, .08, .3, 3.)
    enamel('Honey', 'E76B0F', .27, .05, .27, BEACON_MIN)
    enamel('Hubcap','D4CAAC',.3,.18)
    for key in ('Stone','Spare'):
        road_film(mats[key])
    tinted_panes(mats['Glass'])
    return mats


def tinted_panes(m):
    """Thin smoked glass on each side of the cab. A sliver of the far
    windscreen is visible through the door, above the dash and below the visor.
    """
    tree = m.node_tree
    n,link = tree.nodes.new,tree.links.new
    clear = n('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value = (.84,.91,.94,1.)
    mix = n('ShaderNodeMixShader')
    mix.inputs[0].default_value = .31
    link(craft.principled(m).outputs[0],mix.inputs[1])
    link(clear.outputs[0],mix.inputs[2])
    link(mix.outputs[0],next(q for q in tree.nodes if q.type=='OUTPUT_MATERIAL').inputs[0])


class Parts:
    """Batch disconnected pieces that share a rigid transform and edge radius."""
    def __init__(self):
        self.verts, self.faces, self.surfaces = [], [], []

    def face(self, key, *indices):
        self.faces.append(indices)
        self.surfaces.append(key)

    def loft(self, key, rings, cap=True):
        n, start = len(rings[0]), len(self.verts)
        if cap:
            self.face(key, *reversed(range(start,start+n)))
        for i, ring in enumerate(rings):
            a = len(self.verts)
            self.verts.extend(ring)
            if i:
                for j in range(n):
                    u, v = a+j, a+(j+1)%n
                    self.face(key, u-n,v-n,v,u)
        if cap:
            self.face(key, *range(a,a+n))

    def box(self, key, xyz, dims, rot=None):
        c, sz = Vector(xyz), Vector(dims)*.5
        matrix = rot if rot is not None else Matrix.Identity(3)
        self.loft(key, [[c+matrix @ Vector((i*sz.x,j*sz.y,k*sz.z))
                        for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
                        for k in (-1,1)])

    def profile(self, key, xz, y, width):
        # Counterclockwise outline in the port elevation.
        self.loft(key, [[(x,y+side*width/2,z) for x,z in xz] for side in (1,-1)])

    def rod(self, key, start, end, r, n=10):
        a, b = Vector(start), Vector(end)
        mat = (b-a).to_track_quat('Z','Y').to_matrix()
        self.loft(key, [[p+mat @ Vector((r*cos(j*tau/n), r*sin(j*tau/n), 0.))
                         for j in range(n)] for p in (a,b)])

    def link(self, coll, mats, parent, name, bevel=0., origin=(0,0,0), smooth=False):
        mesh = bpy.data.meshes.new(PREFIX+name)
        mesh.from_pydata(self.verts, [], self.faces)
        keys = list(dict.fromkeys(self.surfaces))
        for key in keys:
            mesh.materials.append(mats[key])
        mesh.polygons.foreach_set('material_index', [keys.index(k) for k in self.surfaces])
        ob = obj(coll, name, mesh, parent, origin)
        if bevel:
            craft.bevel(ob, width=bevel, segments=2)
            for mod in ob.modifiers:
                mod.name = PREFIX+mod.name
        elif smooth:
            mesh.polygons.foreach_set('use_smooth',[True]*len(mesh.polygons))
        return ob


def running_gear(coll, root, mats):
    frame = obj(coll, 'Run', None, root)
    s, speed = base.PASS
    for f in (FIRST,LAST):
        frame.location = (s+(f-1)*speed/base.FPS,base.LANE_T,0.)
        frame.keyframe_insert(data_path='location',frame=f)
    linear(frame)
    p = Parts()
    p.box('dark', (0,0,.345), (3.22,1.08,.21))
    for axle in AXLES:
        p.rod('dark',(axle,-.68,.29),(axle,.68,.29),.066)
    p.link(coll,mats,frame,'Rails',.025)
    # At the low angle through the arches the sky used to show straight
    # across the axle. A lined arch closes each opening behind the tyre.
    wells=Parts()
    for x in AXLES:
        for side in (-1,1):
            outline=[(x-.361,.274),(x+.361,.274)]
            outline += [(x+.361*cos(j*pi/12.),.29+.348*sin(j*pi/12.))
                        for j in range(13)]
            wells.profile('Graphite',outline,side*.552,.028)
    wells.link(coll,mats,frame,'Inner_arch')
    body = obj(coll,'Springs',None,frame)
    # Damped response to the front and then the rear tyre meeting each joint.
    def kick(station):
        d = (station-base.GRID[0])%base.BAY
        return .006*sin(5.8*d)*exp(-1.32*d)
    for f in range(FIRST,LAST+1):
        x = s+(f-1)*speed/base.FPS
        a,b = kick(x+REAR),kick(x+FRONT)
        body.location.z = (a+b)*.5 + .0017*sin(f*.237)
        body.rotation_euler.y = (a-b)/(FRONT-REAR)
        body.rotation_euler.x = -.007 + .0016*sin(f*.29)
        body.keyframe_insert(data_path='location',index=2,frame=f)
        body.keyframe_insert(data_path='rotation_euler',frame=f)
    return frame, body


def wheels(coll, frame, mats):
    # All four bear load. Two long kerb scuffs, one along each port tyre.
    # Spin on local +Y so contact velocity is zero at the foot of the tyre.
    profile = ((-.073,.156),(-.086,.18),(-.092,.213),(-.093,.234),
               (-.091,.244),(-.086,.265),(-.075,.281),(-.059,.29),
               (-.03,TYRE_R),(-.026,TYRE_R-.006),(-.018,TYRE_R-.006),
               (-.015,TYRE_R),(.015,TYRE_R),(.018,TYRE_R-.006),
               (.026,TYRE_R-.006),(.03,TYRE_R),(.059,.29),(.075,.281),
               (.086,.265),(.092,.234),(.091,.206),(.075,.157))
    def ring(y,r):
        return [(cos(j*tau/40)*r,y,-sin(j*tau/40)*r) for j in range(40)]

    for x in AXLES:
        for side in (-1,1):
            p = Parts()
            p.loft('rubber',[ring(y,r) for y,r in profile],False)
            if side<0:
                for j in range(40):
                    if sin(j*.157+x*2.55)+.4*sin(j*1.02) > -.14:
                        if cos(j*.45+x) > .23:
                            p.surfaces[40+j]='Rubbed'
                        p.surfaces[2*40+j]='Rubbed'
                        if sin(j*.74)>-.4:
                            p.surfaces[3*40+j]='Rubbed'
            # Pressed steel rim, returned lip and recessed centre.
            p.loft('Sill',[ring(y,r) for y,r in ((-.05,.16),(.05,.16))])
            hub= ((.046,.159),(.068,.169),(.078,.171),(.083,.168),
                  (.082,.151),(.068,.143),(.048,.128),(.068,.089),(.074,.067))
            p.loft('Steelwheel',[ring(side*y,r) for y,r in hub[::side]])
            if x==REAR and side<0:
                cap = ((.042,.092),(.078,.127),(.085,.132),(.095,.13),
                       (.1,.099),(.114,.08),(.118,.057),(.12,.02))
                p.loft('Hubcap',[ring(-y,r) for y,r in reversed(cap)])
            else:
                p.rod('steel',(0,side*.072,0),(0,side*.108,0),.054,20)
                for j in range(5):
                    a = j*tau/5
                    u,w = .078*cos(a),.078*sin(a)
                    p.rod('alloy',(u,.068*side,w),(u,.089*side,w),.012,6)
                    u,w = .117*cos(a),.117*sin(a)
                    p.rod('dark',(u,.05*side,w),(u,.062*side,w),.018,10)
            wheel = p.link(coll,mats,frame,'Wheel',0.,(x,side*TRACK/2,TYRE_R-.002),True)
            initial = 1.34*x+side*.91
            for f in (FIRST,LAST):
                wheel.rotation_euler.y = initial+(f-1)*base.PASS[1]/(TYRE_R*base.FPS)
                wheel.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
            linear(wheel)


def bodywork(coll, parent, mats):
    tub = Parts()
    tub.box('Stone',(.704,0,.737),(1.876,1.406,.264))
    tub.box('Sill',(-.94,0,.634),(1.385,1.401,.055))
    tub.box('Stone',(-.29,0,.745),(.202,1.41,.336))
    tub.box('Stone',(-1.628,0,.607),(.084,1.474,.547))
    tub.box('Stone',(1.551,0,.582),(.228,1.384,.39))
    tub.box('Stone',(.193,0,.498),(1.002,1.357,.38))
    tub.link(coll,mats,parent,'Pressed_panels',.029)
    sides = Parts()
    flare = [(-1.667,.314)]
    for x in AXLES:
        flare.extend([(x-.373,.314),(x-.337,.498),(x-.3,.566),
                      (x-.262,.607),(x-.19,.624),(x+.184,.624),
                      (x+.242,.61),(x+.308,.54),(x+.372,.314)])
    flare += [(1.649,.314),(1.649,.753),(1.63,.807),(1.577,.844),
              (1.513,.854),(.967,.874),(.853,.901),
              (-.227,.901),(-.227,.864),(-1.666,.864)]
    for i in (-1,1):
        sides.profile('Stone',flare,i*.679,.164)
        sides.box('Sill',(-1.019,i*.7,.874),(1.31,.144,.048))
        sides.box('dark',(.213,i*.762,.631),(.974,.008,.544))
        if i>0:
            sides.box('Stone',(.213,i*.772,.631),(.943,.02,.512))
        sides.box('Graphite',(-1.491,i*.644,.228),(.026,.211,.30),
                  Matrix.Rotation(-.086,3,'Y'))
    sides.profile('Sill',[(-.71,.294),(-.393,.293),(-.218,.351),(.066,.287),
                           (.7,.284),(.7,.356),(-.71,.356)],-.728,.105)
    sides.box('Graphite',(-1.699,0,.319),(.144,1.553,.14))
    sides.link(coll,mats,parent,'Wings_and_rocker',.012)
    spare_door(coll,parent,mats)


def spare_door(coll,parent,mats):
    """Replacement pressing without the painted stripe. The lower rear edge
    is pushed in over the ding in the sill. A little sky rolls over the swage.
    """
    skin = Parts()
    profile = ((.372,.771),(.383,.779),(.444,.783),(.565,.785),
               (.654,.786),(.681,.801),(.706,.799),(.732,.782),
               (.775,.780),(.863,.778),(.889,.772))
    divisions = 14
    for z,y in profile:
        row = []
        for j in range(divisions+1):
            u=j/divisions
            x=-.256+.94*u
            dent=(.023*exp(-((x+.115)/.148)**2-((z-.453-.16*x)/.068)**2)
                  -.005*exp(-((x+.133)/.176)**2-((z-.542-.13*x)/.071)**2))
            bow=.004*sin(pi*u) - .006*(2*u-1)**28
            row.append((x,-max(.763,y+bow-dent),z))
        skin.verts.extend(row)
    for k in range(len(profile)-1):
        for j in range(divisions):
            a=k*(divisions+1)+j
            skin.face('Spare',a,a+1,a+divisions+2,a+divisions+1)
    ob=skin.link(coll,mats,parent,'Replacement_door',smooth=True)
    ob.modifiers.new(PREFIX+'Folded_edges','SOLIDIFY').thickness=.012


def fittings(coll, parent, mats):
    """A pressed ridge, flaking coach line, battered sill and bed latch."""
    p = Parts()
    for i in (-1,1):
        y=i*.766
        p.box('Stone',(-1.,y,.673),(1.288,.03,.046))
        p.box('Stone',(1.119,y,.687),(.786,.028,.041))
        for a,b in ((-1.661,-1.23),(-1.22,-.926),(-.904,-.288),(.709,1.61)):
            p.box('Oxide',((a+b)/2,y,.796),(b-a,.013,.063))
        if i==1:
            p.box('Oxide',(.209,.784,.796),(.944,.008,.047))
        p.box('dark',(-.112,i*.786,.805),(.201,.012,.081))
        p.box('Steelwheel',(-.109,i*.804,.826),(.183,.043,.043))
        # A dark rubber tread on the cab step and a polished outer edge.
        p.box('Graphite',(.11,i*.812,.285),(.887,.19,.052))
        p.box('Steelwheel',(.202,i*.907,.282),(.59,.024,.027))
        for x in (-1.59,-.432):
            p.box('Sill',(x,i*.778,.721),(.044,.024,.284))
            p.box('Rack',(x,i*.788,.791),(.062,.028,.048))
        for h in (.439,.756):
            p.box('Sill',(.699,i*.784,h),(.066,.019,.083))
            p.rod('Steelwheel',(.693,i*.795,h-.038),(.693,i*.795,h+.047),.012)
        # The front edge gets a lot of stone chips.
        p.box('Steelwheel',(1.458,i*.764,.553),(.049,.009,.073))
        p.box('Sill',(-1.685,i*.459,.428),(.044,.18,.082))
        p.rod('Rack',(-1.707,i*.354,.408),(-1.707,i*.58,.408),.025)
        p.box('Sill',(-1.677,i*.545,.789),(.032,.065,.164))
        p.box('Steelwheel',(-1.704,i*.545,.798),(.041,.081,.041))
    p.box('Sill',(-1.673,0,.766),(.017,1.396,.039))
    p.box('Oxide',(-1.673,0,.806),(.014,1.427,.044))
    for z in (.535,.666):
        p.box('Stone',(-1.671,0,z),(.027,.896,.05))
    # Paint folded up as the rocker scraped over a concrete kerb.
    p.profile('Rack',[(-.462,.293),(-.221,.343),(-.061,.315),(.151,.303),
                      (-.176,.386),(-.421,.337)],-.784,.011)
    p.profile('Steelwheel',[(-.428,.306),(-.220,.346),(-.098,.332),
                           (-.201,.373),(-.327,.34)],-.79,.006)
    p.link(coll,mats,parent,'Bed_latches',.005)
    # Metal exposed at the top of the flares. The short wheel arches are
    # picked out by different lengths of worn beading, interrupted at the step.
    lip = Parts()
    for x in AXLES:
        y=-.772
        a,b = ((-.33,.239) if x==REAR else (-.22,.327))
        curve=[(x+dx,y-.004*sin(dx*11),.632-.061*(dx/.33)**4)
               for dx in np.linspace(a,b,7)]
        for j,(v,w) in enumerate(zip(curve,curve[1:])):
            lip.rod('Sill' if (j==2 and x==REAR) else 'Steelwheel', v,w,.014,8)
    # Reinforcing patch on the rear quarter where the latch has torn the enamel.
    lip.profile('Sill',[(-.671,.66),(-.417,.657),(-.406,.813),(-.638,.817)],-.782,.011)
    lip.box('Rack',(-.536,-.794,.741),(.178,.015,.107),Matrix.Rotation(.048,3,'Y'))
    lip.link(coll,mats,parent,'Used_rockers',smooth=True)


def interior(coll,parent,mats):
    # In deep shade only the break in the transmitted sky should register.
    p = Parts()
    p.box('Graphite',(.672,0,.931),(.271,1.332,.131))
    p.box('Graphite',(-.191,0,1.04),(.144,1.272,.395),Matrix.Rotation(-.13,3,'Y'))
    p.box('dark',(.541,-.307,1.372),(.058,.568,.11),Matrix.Rotation(-.354,3,'Y'))
    p.box('dark',(.513,.008,1.30),(.054,.223,.078))
    p.rod('steel',(.498,0,1.30),(.535,0,1.447),.012)
    p.rod('Graphite',(.633,-.361,.923),(.376,-.361,1.068),.026)
    center = Vector((.376,-.361,1.068))
    tilt = Matrix.Rotation(-.88,3,'Y')
    for angle in (0., pi, pi*1.5):
        p.rod('Graphite',center,center+tilt@Vector((.189*cos(angle),.189*sin(angle),0.)),.011)
    p.loft('Graphite',[[center + tilt @ Vector(((.188+.014*cos(a))*cos(b),
                       (.188+.014*cos(a))*sin(b), .014*sin(a)))
                       for a in np.arange(8)*tau/8] for b in np.arange(25)*tau/24],False)
    p.link(coll,mats,parent,'Bench_and_dash',.009)


def cabin(coll, parent, mats):
    # Angle in slightly at the eaves, like the short split screen in look_gando_prep.
    interior(coll,parent,mats)
    cab = Parts()
    cab.loft('Glass',[[(-.365,-.724,.849),(.889,-.724,.849),
                       (.889,.724,.849),(-.365,.724,.849)],
                      [(-.306,-.666,1.475),(.637,-.666,1.475),
                       (.637,.666,1.475),(-.306,.666,1.475)]])
    cab.link(coll,mats,parent,'Cab',.038)
    # The sheet rolls down at the gutters, with a short lip over the screen.
    roof=Parts()
    rings=[]
    for z,a,b,r in ((1.425,.575,.769,.068),(1.452,.59,.777,.065),
                    (1.484,.574,.761,.078),(1.511,.538,.735,.114),
                    (1.532,.412,.561,.172),(1.544,.261,.326,.15)):
        row=[]
        for j,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for k in range(5):
                angle=(j+k/4.)*pi/2
                row.append((.18+sx*(a-r)+r*cos(angle),sy*(b-r)+r*sin(angle),z))
        rings.append(row)
    roof.loft('Stone',rings)
    roof.link(coll,mats,parent,'Drip_edge',smooth=True)
    posts = Parts()
    posts.box('Graphite',(.168,0,1.422),(1.122,1.556,.034))
    posts.box('Steelwheel',(.169,0,1.441),(1.14,1.556,.009))
    posts.box('Rack',(.157,-.115,1.543),(.354,.332,.036))
    posts.box('Steelwheel',(.152,-.114,1.556),(.314,.313,.025))
    posts.box('gasket',(.866,0,.905),(.068,1.424,.046))
    posts.box('Stone',(.898,0,.875),(.099,1.45,.055))
    for i in (-1,1):
        y = i*.695
        posts.profile('Stone',[(-.401,.873),(-.313,.873),(-.24,1.446),(-.342,1.446)],y,.109)
        posts.profile('Stone',[(.792,.873),(.899,.873),(.669,1.448),(.566,1.448)],y,.112)
        slope = Matrix.Rotation(.092*i,3,'X')
        posts.box('Stone',(-.038,i*.706,1.17),(.048,.053,.526),slope)
        posts.box('gasket',(.59,i*.701,1.162),(.022,.05,.504),slope)
        posts.box('Steelwheel',(.572,i*.705,1.162),(.013,.053,.508),slope)
        posts.box('Stone',(.255,i*.727,.906),(1.233,.084,.052))
        posts.box('gasket',(.201,i*.722,.942),(1.,.047,.024))
        posts.box('Steelwheel',(.274,i*.77,.897),(1.147,.035,.028))
        posts.box('Graphite',(.224,i*.705,1.401),(1.008,.072,.031))
    posts.box('Clouded',(-.184,-.711,1.168),(.226,.018,.478),
              Matrix.Rotation(-.092,3,'X'))
    posts.profile('Stone',[(.826,.874),(.895,.874),(.661,1.424),(.6,1.424)],0.,.061)
    posts.profile('Stone',[(-.389,.879),(-.342,.879),(-.283,1.427),(-.34,1.427)],0.,.055)
    posts.box('gasket',(-.36,0,.934),(.044,1.326,.047))
    posts.link(coll,mats,parent,'Division_pillars',.007)
    # A narrow gutter returns the light along the side of the bonnet and
    # cab. The crimp stops short at the back where the lip has been bent.
    trim=Parts()
    trim.profile('Spare',[(-.397,1.437),(-.299,1.43),(.734,1.436),
                       (.757,1.476),(-.292,1.473),(-.398,1.484)],-.772,.039)
    trim.profile('Stone',[(.892,.837),(1.605,.817),(1.558,.862),
                       (.97,.9),(.9,.89)],-.691,.115)
    trim.box('Spare',(.436,-.757,.914),(.712,.04,.041))
    trim.link(coll,mats,parent,'Rolled_gutter',.009)
    mirror(coll,parent,mats)


def mirror(coll, parent, mats):
    p = Parts()
    p.box('Graphite',(.718,-.771,.923),(.092,.054,.105))
    p.rod('Steelwheel',(.722,-.784,.936),(.776,-.914,1.086),.014)
    angle = Matrix.Rotation(.37,3,'Z')
    p.box('Graphite',(.777,-.918,1.137),(.052,.143,.161),angle)
    p.box('alloy',(.754,-.927,1.137),(.016,.123,.141),angle)
    p.link(coll,mats,parent,'Wing_mirror',.014)


def rack(coll, parent, mats):
    p = Parts()
    for x in (-1.532,-.54):
        for y in (-.664,.479):
            p.rod('Rack',(x,y,.644),(x,y,1.034),.027)
            p.box('Sill',(x,y,.889),(.11,.077,.04))
        p.rod('Rack',(x,-.664,1.03),(x,.479,1.03),.022)
    for y in (-.664,.479):
        p.rod('Rack',(-1.56,y,1.018),(-1.18,y,1.031),.024)
        p.rod('Rack',(-1.18,y,1.031),(-.51,y,1.031),.024)
        p.rod('Rack',(-.542,y,.804),(-.75,y,1.029),.016)
    p.rod('Sill',(-.937,-.664,1.022),(-.931,.479,1.022),.017)
    p.link(coll,mats,parent,'One_sided_rack',.005)
    rag(coll,parent,mats)


def rag(coll,parent,mats):
    """Washed-out cotton tied around the lower rail. The truck is travelling
    with the wind but considerably slower. A free tail slips over the lip.
    """
    anchor=(-1.405,-.664,1.031)
    tie=Parts()
    tie.loft('Cloth', [[(x+.014*cos(a),r*sin(a),r*cos(a)) for a in
                        (np.arange(14)*tau/14)[::-1]] for x,r in
                       ((-.068,.031),(-.042,.047),(-.02,.04),(.012,.052),(.041,.041),(.064,.034))])
    tie.link(coll,mats,parent,'Knot',origin=anchor,smooth=True)
    # The first eight rows drape over the rolled return of the bed.
    # Beyond that point integrate tangent angles, never scale the strip.
    pinned = ((0,-.009,.038),(.004,-.038,.025),(.011,-.063,.008),
              (.018,-.085,-.021),(.024,-.099,-.052),(.034,-.11,-.082),
              (.043,-.118,-.111),(.055,-.123,-.136))
    n_free,cols=19,8
    spans = len(pinned)-1+n_free
    def folded(f):
        vertices=[]
        flutter = .69+.31*sin(.197*f+.67)
        for j in range(spans+1):
            u=j/spans
            free=max(0.,(j+1-len(pinned))/n_free)
            wave = flutter*sin(10.*free-.523*f)+.43*sin(15*free-.739*f)
            if j<len(pinned):
                x,y,z=pinned[j]
                angle = j*.058
            else:
                angle = (.494+.813*sin(free*2.13)+sqrt(free)*(
                         .31*sin(.312*f-.8*free)+.477*wave))
                out = .165+.102*sin(f*.38-6.78*free)+free*.148*sin(7.1*free-.34*f)
                advance=.022*cos(out)
                x+=advance*sin(angle)
                y-=.022*sin(out)
                z-=advance*cos(angle)
            for i in range(cols):
                t = 2.*i/(cols-1)-1.
                fold = (.004+.007*u)*sin(t*6.8+2*u-.68*wave*free)*abs(t)**.48
                edge = .007*u**6*(sin(i*1.94)+cos(i*3.7))
                w=t*(.053+.031*free**.55+.007*sin(5.*u-.21))
                vertices.append((x+w*cos(angle)+edge,y+fold+.009*t*wave*free,
                                 z+w*sin(angle)+edge+.39*fold))
        return vertices
    p = Parts()
    p.verts=folded(FIRST)
    for j in range(spans):
        for i in range(cols-1):
            a=j*cols+i
            p.face('Cloth' if i>1 else 'Selvage',a,a+cols,a+cols+1,a+1)
    cloth=p.link(coll,mats,parent,'Rack_tie',origin=anchor,smooth=True)
    bake(cloth,folded,range(FIRST,LAST+1,2))
    cloth.modifiers.new(PREFIX+'Hem','SOLIDIFY').thickness=.0014


def guard(coll, parent, mats):
    p = Parts()
    p.box('Graphite',(1.686,0,.36),(.148,1.589,.164))
    p.box('dark',(1.669,0,.622),(.055,.85,.292))
    for i in range(5):
        p.box('steel',(1.699,0,.509+i*.053),(.032,.811,.021))
    for i in (-1,1):
        p.profile('Graphite',[(1.712,.279),(1.783,.282),(1.783,.622),
                               (1.765,.69),(1.727,.693)],.364*i,.065)
        p.box('Rubbed',(1.756,.587*i,.362),(.032,.301,.09))
        # A bent return on either end picks up the spill below the lamp.
        p.rod('Graphite',(1.758,.35*i,.463),(1.833,.74*i,.454),.026,12)
        p.rod('Graphite',(1.833,.74*i,.454),(1.786,.776*i,.327),.026,12)
        p.rod('Graphite',(1.786,.776*i,.327),(1.734,.776*i,.327),.026)
    p.box('Sill',(1.425,0,.299),(.493,.526,.074))
    p.link(coll,mats,parent,'Guard',.012)
    chips = Parts()
    chips.profile('Rack',[(1.63,.34),(1.69,.327),(1.72,.341),(1.747,.338),
                           (1.749,.391),(1.711,.413),(1.674,.382),(1.658,.384)],-.796,.005)
    chips.profile('alloy',[(1.64,.347),(1.692,.335),(1.733,.355),(1.749,.344),
                            (1.748,.385),(1.727,.393),(1.691,.372)],-.799,.003)
    chips.box('Steelwheel',(1.761,-.744,.372),(.004,.078,.049),Matrix.Rotation(.184,3,'X'))
    # Bent and polished below the nearest sealed beam. The outside of
    # this return sees the apron, the inner lip catches the dipped lamp.
    chips.rod('Steelwheel',(1.834,-.74,.454),(1.786,-.776,.327),.0278,12)
    chips.rod('dark',(1.82,-.681,.448),(1.875,-.747,.429),.021,12)
    chips.rod('steel',(1.875,-.747,.429),(1.880,-.763,.422),.019,12)
    chips.rod('dark',(1.880,-.763,.422),(1.795,-.776,.333),.021,12)
    chips.link(coll,mats,parent,'Bare_corner',.001)


def practical_glass(coll,parent,mats):
    housing, glass = Parts(),Parts()
    for side in (-1,1):
        y=side*.625
        housing.rod('Graphite',(1.586,y,.67),(1.682,y,.67),.122,24)
        housing.rod('Steelwheel',(1.667,y,.67),(1.697,y,.67),.11,24)
        # Slightly dished, fluted edge visible even from aft.
        rings=[[(x,y+r*cos(j*tau/28),.67+r*sin(j*tau/28)) for j in range(28)]
               for x,r in ((1.688,.096),(1.706,.096),(1.72,.087),(1.735,.064),(1.743,.029))]
        tag = 'RoadNear' if side<0 else 'RoadFar'
        glass.loft(tag,rings)
        # The sealed beam is brightest behind its central belt of prisms.
        # Keep colour at the rolled lip, seen grazing from behind.
        m = mats[tag]
        tree=m.node_tree
        n,link=tree.nodes.new,tree.links.new
        co=n('ShaderNodeTexCoord')
        z=n('ShaderNodeSeparateXYZ')
        ramp=n('ShaderNodeValToRGB')
        cr=ramp.color_ramp
        cr.elements[0].color=cr.elements[1].color=shared._linear('#984114')
        cr.elements.new(.39).color=m.diffuse_color
        cr.elements.new(.64).color=m.diffuse_color
        link(co.outputs['Generated'],z.inputs[0])
        link(z.outputs['Z'],ramp.inputs[0])
        link(ramp.outputs[0],craft.principled(m).inputs['Emission Color'])
        housing.box('Graphite',(-1.672,side*.676,.589),(.066,.17,.146))
        housing.box('Steelwheel',(-1.695,side*.678,.595),(.029,.159,.106))
        housing.box('Tail',(-1.717,side*.687,.591),(.041,.117,.081))
        if side>0:
            # The top of the starboard glass has been obscured by a bent hood.
            housing.box('Sill',(-1.735,side*.687,.616),(.022,.13,.038),
                        Matrix.Rotation(.18,3,'X'))
    glass.link(coll,mats,parent,'Prisms',smooth=True)
    housing.link(coll,mats,parent,'Sealed_beams',.014)


def road_light(coll,parent):
    light = bpy.data.lights.new(PREFIX+'LAMP_Road', 'SPOT')
    light.energy, light.color = ROAD_W, ROAD_RGB
    # Wide horizontal throw, kept below the horizon. No animated gain.
    light.spot_size, light.spot_blend = radians(ROAD_CONE), 1.
    light.shadow_soft_size = .114
    light.cycles.max_bounces = 1
    source = obj(coll,'LAMP_Road',light,parent,(1.792,-.658,.668))
    # A fluted dipped reflector spills across the lane but favours the
    # shallow rays. Feather the hot patch immediately below the bumper.
    light.use_nodes=True
    tree=light.node_tree
    ray=tree.nodes.new('ShaderNodeNewGeometry')
    axis=tree.nodes.new('ShaderNodeSeparateXYZ')
    lobe=tree.nodes.new('ShaderNodeMapRange')
    lobe.interpolation_type='SMOOTHERSTEP'
    for v,x in zip(lobe.inputs[1:5],(-.84,-.205,.068,1.30)):
        v.default_value=x
    tree.links.new(ray.outputs['Incoming'],axis.inputs[0])
    tree.links.new(axis.outputs['Z'],lobe.inputs[0])
    emission=next(q for q in tree.nodes if q.type=='EMISSION')
    # Stop the upper edge just short of horizontal.
    top=tree.nodes.new('ShaderNodeMapRange')
    top.interpolation_type='SMOOTHERSTEP'
    for v,x in zip(top.inputs[1:5],(-.107,-.011,1.,0.)):
        v.default_value=x
    top.location=(emission.location.x-200,emission.location.y-310)
    tree.links.new(axis.outputs['Z'],top.inputs[0])
    mask=tree.nodes.new('ShaderNodeMath')
    mask.operation='MULTIPLY'
    tree.links.new(lobe.outputs[0],mask.inputs[0])
    tree.links.new(top.outputs[0],mask.inputs[1])
    mask.location=emission.location.copy()
    emission.location.x+=210
    emission.outputs[0].links[0].to_node.location.x+=210
    tree.links.new(mask.outputs[0],emission.inputs['Strength'])
    for i,node in enumerate((ray,axis,lobe)):
        node.location=(mask.location.x-200*(3-i),mask.location.y)
    source.scale.x = ROAD_WIDTH
    source.rotation_euler = Vector((1.,-.142,-.803)).to_track_quat('-Z','Y').to_euler()


def beacon(coll, parent, mats):
    p = Parts()
    p.rod('Graphite',(0,0,-.016),(0,0,.049),.115,24)
    p.rod('Rack',(0,0,.177),(0,0,.193),.117,24)
    p.rod('Graphite',(0,0,.191),(0,0,.205),.093,24)
    for i in range(5):
        x,y = .101*cos(i*tau/5), .101*sin(i*tau/5)
        p.rod('Rack',(x,y,0.),(x,y,.188),.01,6)
    cage = p.link(coll,mats,parent,'Beacon_shade',.004,(.159,-.112,1.559))
    cage.rotation_euler = (radians(4),radians(-9),.14)
    lens = Parts()
    lens.loft('Honey',[[(r*cos(j*tau/32),r*sin(j*tau/32),z) for j in range(32)]
              for r,z in ((.078,.048),(.088,.064),(.09,.101),(.079,.145),(.068,.167),(.051,.179))])
    rotor = lens.link(coll,mats,cage,'Rotator',smooth=True)
    # Frosted lens. One lobe passes smoothly from 3 to 6.3. No hard cut
    # from a blinking lamp, just the slow turn of the reflector.
    honey = mats['Honey']
    tree = honey.node_tree
    split = tree.nodes.new('ShaderNodeSeparateXYZ')
    co = tree.nodes.new('ShaderNodeTexCoord')
    arc = tree.nodes.new('ShaderNodeMath')
    arc.operation='POWER'
    arc.inputs[1].default_value=3.18
    fac = tree.nodes.new('ShaderNodeMath')
    fac.operation='MULTIPLY_ADD'
    fac.inputs[1].default_value = BEACON_MAX-BEACON_MIN
    fac.inputs[2].default_value = BEACON_MIN
    tree.links.new(co.outputs['Generated'],split.inputs[0])
    tree.links.new(split.outputs[0],arc.inputs[0])
    tree.links.new(arc.outputs[0],fac.inputs[0])
    # The heated centre of the Fresnel belt is yellower than the amber
    # side that faces away. Smooth gradients survive the short shutter.
    prism=tree.nodes.new('ShaderNodeValToRGB')
    prism.color_ramp.elements[0].color=shared._linear('#923C08')
    prism.color_ramp.elements[1].color=shared._linear('#F8902A')
    prism.color_ramp.elements.new(.49).color=shared._linear('#CD5B09')
    tree.links.new(arc.outputs[0],prism.inputs[0])
    belt=tree.nodes.new('ShaderNodeValToRGB')
    belt.color_ramp.elements[0].color=(.084,.053,.025,1.)
    belt.color_ramp.elements[1].color=(.205,.18,.084,1.)
    belt.color_ramp.elements.new(.38).color=(1.,1.,1.,1.)
    belt.color_ramp.elements.new(.645).color=(1.,1.,1.,1.)
    hue=tree.nodes.new('ShaderNodeMixRGB')
    hue.blend_type='MULTIPLY'
    hue.inputs[0].default_value=1.
    tree.links.new(split.outputs[2],belt.inputs[0])
    tree.links.new(prism.outputs[0],hue.inputs[1])
    tree.links.new(belt.outputs[0],hue.inputs[2])
    tree.links.new(hue.outputs[0],craft.principled(honey).inputs['Emission Color'])
    tree.links.new(fac.outputs[0],craft.principled(honey).inputs['Emission Strength'])
    for f in (FIRST,LAST):
        rotor.rotation_euler.z=-1.99+tau*(f-base.BEATS['S2'][1])/BEACON_PERIOD
        rotor.keyframe_insert(data_path='rotation_euler',index=2,frame=f)
    linear(rotor)


def utility(coll, root):
    mats = palette()
    chassis, body = running_gear(coll, root, mats)
    wheels(coll,chassis,mats)
    bodywork(coll,body,mats)
    fittings(coll,body,mats)
    cabin(coll,body,mats)
    rack(coll,body,mats)
    guard(coll,body,mats)
    practical_glass(coll,body,mats)
    road_light(coll,body)
    beacon(coll,body,mats)
    return chassis


# Dust. A sparse handful of scattering grains in the pass of the light,
# travelling on slightly different paths through the same gust.
def salt(name='Salt',opacity=1.,feather=False):
    mat = bpy.data.materials.new(PREFIX+name)
    p = craft.principled(mat)
    p.inputs['Base Color'].default_value=(.742,.736,.669,1.)
    p.inputs['Roughness'].default_value=.7
    p.inputs['IOR'].default_value=1.31
    if opacity<1.:
        tree=mat.node_tree
        n,link=tree.nodes.new,tree.links.new
        scatter=n('ShaderNodeBsdfTranslucent')
        scatter.inputs[0].default_value=(.773,.783,.776,1.)
        mix=n('ShaderNodeMixShader')
        mix.inputs[0].default_value=.38
        link(p.outputs[0],mix.inputs[1])
        link(scatter.outputs[0],mix.inputs[2])
        air=n('ShaderNodeMixShader')
        if feather:
            # Thin paths at the edge of each knot scatter less. Weight by
            # chord length to keep the grazing edges from drawing two lines.
            geom = n('ShaderNodeNewGeometry')
            dot = n('ShaderNodeVectorMath')
            dot.operation='DOT_PRODUCT'
            link(geom.outputs['Normal'],dot.inputs[0])
            link(geom.outputs['Incoming'],dot.inputs[1])
            fac=n('ShaderNodeMath')
            fac.operation='MULTIPLY'
            fac.inputs[1].default_value=opacity
            link(dot.outputs['Value'],fac.inputs[0])
            link(fac.outputs[0],air.inputs[0])
        else:
            air.inputs[0].default_value=opacity
        link(n('ShaderNodeBsdfTransparent').outputs[0],air.inputs[1])
        link(mix.outputs[0],air.inputs[2])
        link(air.outputs[0],next(q for q in tree.nodes if q.type=='OUTPUT_MATERIAL').inputs[0])
    return mat


def bake(ob, coords, frames):
    """Stable topology and absolute time. Arbitrary frame order on the farm."""
    for f in frames:
        key = ob.shape_key_add(name=PREFIX+'At%03d'%f,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co', np.asarray(coords(f),dtype=np.float32).ravel())
    keys = ob.data.shape_keys
    keys.name = ob.name+'_Positions'
    keys.use_relative = False
    for f,k in ((frames[0],keys.key_blocks[0]),(frames[-1],keys.key_blocks[-1])):
        keys.eval_time=k.frame
        keys.keyframe_insert(data_path='eval_time',frame=f)
    linear(keys)


def flakes(coll, parent, name, material, count, frames, coords, origin, fines=None):
    me = bpy.data.meshes.new(PREFIX+name)
    inds = np.asarray([(i,1+j,1+(j+1)%4) if i==5 else (i,1+(j+1)%4,1+j)
                       for i in (0,5) for j in range(4)])
    faces=(np.arange(count)[:,None,None]*6+inds).reshape(-1,3)
    def local(f):
        return (coords(f)-origin).reshape(-1,3)
    me.from_pydata(local(frames[0]).tolist(), [], faces.tolist())
    me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    me.materials.append(material)
    if fines:
        knots, powder=fines
        me.materials.append(powder)
        me.polygons.foreach_set('material_index',[0]*(8*knots)+[1]*(8*(count-knots)))
    grain = obj(coll,name,me,parent,origin)
    for ray in ('shadow','glossy','transmission','diffuse','volume_scatter'):
        setattr(grain,'visible_'+ray,False)
    bake(grain,local,frames)


SHARD = np.asarray([(-1,0,0),(-.07,1,0),(.15,0,1),(.09,-1,0),(-.06,0,-1),(1,0,0)])


def train(coll, root, mat, name, count, seed, bounds, peak, centre, spread,
          speed, radius, cutoff, elongation=1., burst=None):
    """Torn filaments. Small groups move together in the air spilling around
    the fuselage. The action is sampled in 3D and the shutter supplies the blur.
    """
    rng = np.random.default_rng(SEED+seed)
    lo,hi = (np.array(p,dtype=float) for p in bounds)
    lo[0],hi[0]=cutoff
    # Keep the near wisp in the slice of light just under the forebody.
    fore = bounds==base.NOSE_DUST
    if fore:
        lo[2] = 3.20
    wind = np.asarray(base.WIND)
    near = fore or burst is not None
    # One close core, a broken tail and a thin front. Correlated eddies
    # advect these packets, with a little extra jitter at the edges.
    group = rng.choice(4,size=count,p=[.42,.32,.19,.07])
    u = rng.normal(np.take((.46,-.63,1.22,-1.83),group),
                   np.take((.31,.24,.52,.35),group))
    shear = rng.normal(size=(count,3))
    phase = rng.random((count,3))*tau
    drift = 1.+np.clip(.129*shear[:,0]+.113*np.sin(3*u),-.39,.34)
    vel = speed*base.WIND_SPEED*drift
    d0 = spread[0]*u
    t0 = (shear[:,1]*.68+np.sin(1.71*u)) * spread[1]
    h0 = (shear[:,2]*.66+np.cos(1.45*u+.7)) * spread[2]
    ang = u*2.23+group*.61
    # A narrow stream is torn off the leading edge, racing past a slower
    # patch in its lee. Avoid a single velocity or a regular row of dots.
    twist = 1.19*u + group*1.53
    flutter = rng.uniform(.78,1.12,count)
    # Fine dust shares streamlines with the larger grains nearby.
    # The packets open in the gust as their speeds start to differ.
    strands, weight = (NOSE_FINES if fore else WING_FINES) if near else (0,0.)
    if strands:
        extra=np.random.default_rng(SEED+130+seed)
        source=extra.integers(0,count,strands)
        a=extra.uniform(0.,tau,strands)
        spacing=extra.uniform(.36,1.3,strands)
        offset=extra.normal(size=(strands,3))*(.136,.083,.041)
        offset[:,2]+=.009*np.sin(a)
        slip=extra.normal(size=(strands,3))*(.124,.052,.039)
        extra_size=extra.uniform(.87,3.31,strands)

    def flow(f):
        age = (f-peak)/base.FPS
        gust = np.sin(age*flutter[:,None]*np.asarray((7.,10.9,10.5))+phase)
        x = centre[0]+d0+wind[0]*vel*age+.037*gust[:,0]+.20*np.sin(age*3.05+ang)
        t = centre[1]+t0+wind[1]*vel*age+.049*gust[:,1]+spread[1]*np.cos(age*5.05+twist)
        roll = np.sin(age*6.85+ang)
        h = centre[2]+h0+spread[2]*roll+.022*gust[:,2]+.039*np.sin(age*8.8+twist)
        if fore:
            # Part of the trailing filament rolls down around the first tag.
            h -= .129*np.exp(-((u+.77+.58*age)/.45)**2)
        points=np.stack((x,t,h),axis=1)
        if not strands:
            return points
        opening=spacing*(1.+.50*np.tanh(age*3.7))
        curl=age*6.4+a
        arc=np.stack((.013*np.sin(curl),.016*np.cos(curl),.009*np.sin(curl)),axis=1)
        second=points[source]+offset*opening[:,None]+slip*age+arc
        return np.concatenate((points,second))

    r = radius*(.36+.78*rng.random(count)**2.22)
    if fore:
        # Let just a few bright grains resolve against a veil of fines.
        # The shutter supplies the streak, even with a very small core.
        r *= .64+.38*(flutter>1.074)
    length = rng.uniform(.91,2.81,count)*elongation
    # A few flecks lying in the light turn broadside briefly. Give them
    # different phases so they cannot all peak on the same frame.
    angular = rng.uniform(3.5,8.,count)
    flat = rng.random(count)**3.7
    form = r[:,None,None]*SHARD[None,:,:]
    form[:,:,0] *= length[:,None]
    if strands:
        # Finer salt surrounding the larger flecks. Spread the catch over
        # a loose knot of particles at considerably lower optical density.
        fragments=SHARD[None,:,:]*(radius*extra_size[:,None,None]*(.974 if fore else 1.226))
        fragments[:,:,0]*=extra.uniform(1.16,2.72,strands)[:,None]
        form=np.concatenate((form,fragments))
        angular=np.r_[angular,angular[source]*1.19]
        flat=np.r_[flat,flat[source]*.8]
        turn_phase=np.r_[phase[:,1],a]
    else:
        turn_phase=phase[:,1]
    duration = int(base.FPS*(hi[0]-lo[0])/(speed*base.WIND_SPEED))+15
    margin = np.array((1.66,.19,.105))
    def coords(f):
        p = flow(f)
        p0 = flow(f-.5)
        # Tilt and stretch each clump along its local tangent.
        tangent = (p-p0)/np.maximum(.024,(p-p0)[:,0:1])
        amp = np.clip((np.minimum(hi-p,p-lo)/margin).min(1),0.,1.)
        time_edge = min(peak+duration-2-f, f-peak+duration)
        amp *= max(0.,min(1.,time_edge/8.))
        if burst is not None:
            # A short eddy rolls through the inboard strip of light. Its
            # leading knots disperse before the lee side finishes lifting.
            dt = f-peak+1.65*np.tanh(u)+.66*np.cos(phase[:,2])
            dt=np.r_[dt,dt[source]+.54*np.cos(a)]
            amp *= np.clip((burst-abs(dt)) / (burst*.59), 0., 1.)
        amp = amp*amp*(3.-2.*amp)
        if fore:
            # The lower fringe slips out of the warm return under the hull.
            amp *= .48+.52*np.clip((p[:,2]-3.30)/.195,0.,1.)
        shape = form.copy()
        turn = turn_phase+(f-peak)*angular/base.FPS
        shape[:,:,2] *= (1.+flat*.46*np.sin(turn))[:,None]
        shape[:,:,1] *= (1.-flat*.44*np.sin(turn))[:,None]
        shape[:,:,1:] += form[:,:,0:1]*tangent[:,None,1:]
        return np.clip(p,lo,hi)[:,None,:]+shape*amp[:,None,None]

    frames = range(max(FIRST,peak-duration),min(LAST,peak+duration),1 if near else 2)
    fines=None
    if strands:
        fines=(count,salt(name+'_powder',weight,feather=True))
    flakes(coll,root,name,mat,count+strands,frames,coords,(lo+hi)*.5,fines)


def nose_drift(coll,root):
    mat = salt('Forebody_dust',NOSE_ALPHA,feather=True)
    train(coll,root,mat,'Under_sill',N_NOSE,1,base.NOSE_DUST,NOSE_PEAK,
          (4.32,-1.828,3.568),(1.067,.135,.072),.645,NOSE_R,cutoff=(1.75,7.81))


def low_train(coll,root,mat,i,count,peak):
    """Distinct strips lifted off the slab. Heavy grit skips, finer material
    rises with the gust, accelerates and gradually pulls clear of the rest.
    Each sample stands for a small translucent knot of grains.
    """
    rng = np.random.default_rng(SEED+2+i)
    lo,hi = map(np.asarray,base.LOW_DUST)
    wind = np.asarray(base.WIND)
    group = rng.choice(5,size=count,p=[.067,.163,.29,.365,.115])
    pos = np.take((-3.05,-1.77,-.61,1.21,2.31),group)
    u = rng.normal(pos,np.take((.32,.44,.64,.29,.47),group))
    if i:
        u = -1.15*u
    phase = rng.random(count)*tau
    zeta = rng.random(count)**1.31
    height = np.take((.43,1.,.46,.88,.33),group)
    lift = zeta * height
    speed = base.WIND_SPEED*(.418+.039*i+.31*lift+.045*np.sin(2.3*u)
                              +rng.uniform(-.063,.063,count))
    x0 = (34.4 if i==0 else 34.72)+u
    y0 = (-8.36 if i==0 else -9.04)+.235*np.sin(2.1*u)+rng.normal(0,.132,count)
    swing = rng.uniform(.72,1.16,count)
    r = LOW_R*(.46+.79*rng.random(count)**1.43)
    form = r[:,None,None]*SHARD[None,:,:]
    form[:,:,0] *= rng.uniform(.74,1.91,count)[:,None]
    # Falling grains stretch along the wind. The diffuse tails
    # consist of much finer grains with a lower optical density.
    split = int(.61*count)
    form[:split,:,0] *= 1.41
    form[:split,:,2] *= .77
    form[split:,:,0] *= 3.27
    form[split:,:,1] *= 1.33
    form[split:,:,2] *= 1.69
    # A thinner, taller tongue strips off to leeward. It rides above
    # the rolling lines of grit and gets ahead of them as the wind picks up.
    leeward=rng.random(count)<.127
    form[leeward,:,0]*=1.62
    form[leeward,:,1:]*=.84
    speed[leeward]+=1.18
    speed[split:]+=.53
    # The gust unrolls unevenly across the joints. Two scales of vertical
    # travel share a phase inside a knot but separate along the tail.
    def coords(f):
        t = (f-peak)/base.FPS
        phi = t*5.1 + u*1.89 + i*1.34
        ripple = np.sin(t*9.*swing+phase)
        travel = speed*t + .168*np.sin(3.26*t+u*.9)+.041*ripple
        x = x0 + wind[0]*travel
        y = y0 + wind[1]*travel + .162*np.cos(phi*.7)+.074*ripple
        roll = (.5+.5*np.sin(phi+.39*ripple))**1.4
        hop = np.abs(np.sin(t*(14.-6.4*lift)*swing+phase))
        z = .032+.034*hop+lift*(.137+(.37+.09*i)*roll+.058*ripple)
        z[split:] += .069*roll[split:]+.033*ripple[split:]
        z[leeward] += (.082+.206*roll[leeward])*(1.-lift[leeward]*.76)
        y[leeward] += .13*np.sin(phi[leeward]+.7)
        p = np.stack((x,y,z),axis=1)
        amp = np.clip((np.minimum(hi-p,p-lo)/[2.33,.237,.045]).min(1),0.,1.)
        amp *= min(1.,max(0.,(2.15-abs(t))/.67))
        amp = amp*amp*(3.-2.*amp)
        # Drag the tails through the same eddy as the grains. The slope
        # changes sign as each small swell passes over a concrete joint.
        shape = form.copy()
        shape[:,:,2] += form[:,:,0]*(.21*lift*np.cos(phi)+.069*ripple)[:,None]
        return np.clip(p,lo,hi)[:,None,:]+shape*amp[:,None,None]
    frames = range(max(FIRST,peak-54),peak+55,2)
    flakes(coll,root,'Under_mains_%d'%i,mat[0],count,frames,coords,(lo+hi)*.5,(split,mat[1]))


def scud(coll,root):
    mat = (salt('Skimming_grit',LOW_ALPHA,feather=True),salt('Lofted_fines',LOW_SOFT,feather=True))
    for i,(n,peak) in enumerate(zip(N_LOW,LOW_PEAKS)):
        low_train(coll,root,mat,i,n,peak)


def rake(coll,root,mat):
    # The middle filament passes the lens in S3, oblique to the wing.
    # Keep the other two out of the patch of sky above the fin root.
    wing = salt('Wing_dust',RAKE_ALPHA,feather=True)
    for i,(n,peak,ctr) in enumerate(zip(N_RAKE,RAKE_PEAKS,
            ((35.5,-7.13,5.112),(37.58,-2.565,5.831),(35.38,-8.755,5.034)))):
        train(coll,root,wing if i==1 else mat,'Salt_%d'%i,n,8+i,base.RAKE_DUST,peak,ctr,
              (1.012,.236 if i==1 else .172,.133),.65+i*.047,RAKE_R[i],
              cutoff=(30.14,42.94 if i==1 else 40.6),elongation=1.22 if i==1 else 1.,
              burst=WING_HALF_WIDTH if i==1 else None)


def wake(coll,chassis,mat):
    """The port rear tyre hits sand in three different expansion joints.
    Heavy specks initially lag in the boundary layer by the ground, moving
    forward more slowly than the truck. Fine dust is blown flat, then away.
    """
    rng = np.random.default_rng(SEED+21)
    s, speed = base.PASS
    packet, birth = [],[]
    for j,(bay,n) in enumerate(zip(WAKE_JOINTS,N_WAKE)):
        through = 1+(base.GRID[0]+base.BAY*bay-s-REAR)*base.FPS/speed
        birth.extend(through+rng.uniform(-.55,1.26,n))
        packet.extend([j]*n)
    birth = np.asarray(birth)
    count = sum(N_WAKE)
    lag = rng.uniform(.59,.93,count)*speed
    life = rng.uniform(.54,.93,count)*np.take((.78,1.,.84),packet)
    h = rng.uniform(.026,.191,count)*np.take((1.,1.34,.91),packet)
    y = rng.normal(-TRACK/2,.074,count)
    kick = rng.uniform(-.61,.33,count)
    size = rng.uniform(.005,.0165,count)
    swirl=rng.random(count)*tau
    def coords(f):
        age = np.clip((f-birth)/(life*base.FPS),0,1)
        x = REAR-.158-lag*age*life*(1-.29*age)
        t = y+kick*age+.1*np.sin(6.*age)*kick
        # Roll off the tyre in small packets. The last, light grains
        # slide away in the direction of the joint before they settle.
        t += .058*age*np.cos(10*age+swirl)
        z = .035+4*h*age*(1-age)*(1.+.21*np.sin(8.6*age+swirl))
        pos = np.stack((x,t,z),axis=1)
        r = size*np.sin(pi*age)**.86
        return pos[:,None,:]+r[:,None,None]*(SHARD*(2.35,1.,1.))
    frames = range(FIRST,int(max(birth)+max(life)*base.FPS)+5,2)
    flakes(coll,chassis,'After_tyre',mat,count,frames,coords,(-2.,-.82,0.))


def build():
    coll,root = base.package('LIFE')
    chassis=utility(coll,root)
    mat=salt()
    nose_drift(coll,root)
    scud(coll,root)
    rake(coll,root,mat)
    wake(coll,chassis,salt('Tyre_dust',.33))
