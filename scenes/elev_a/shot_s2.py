"""First row. Follow the last step of the night watch into the release."""
import math
import bpy
from mathutils import Vector
import filmlook
import craft


def _camera(sc):
    cam = sc.camera
    cam.animation_data_clear()
    cam.data.animation_data_clear()
    cam.data.lens = 26
    cam.data.sensor_width = 36
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.dof.focus_object = None
    cam.data.dof.focus_distance = 18.3
    cam.data.dof.aperture_blades = 9
    filmlook.dof(cam, 'medium', fstop=3.2)
    cam.rotation_mode = 'XYZ'
    for f, pos, west, up in (
        (1, (14.12, -20.45, 9.84), 30.02, 5.15),
        (68, (13.54, -20.10, 9.79), 28.87, 5.64),
    ):
        cam.location = pos
        cam.rotation_euler = (math.radians(90+up), 0, math.radians(west))
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_euler',frame=f)
    # A move already in progress when we cut into the hall.
    craft.sway(cam,'rotation_euler',0,.00078,39,77,frame=68)
    craft.sway(cam,'rotation_euler',2,.00064,48,39,frame=68)
    for fc in cam.animation_data.action.fcurves:
        fc.extrapolation = 'LINEAR'
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'


def _area(sc, name, pos, target, rgb, watts, width, height, spread):
    light = bpy.data.lights.new('S2_'+name, 'AREA')
    ob = bpy.data.objects.new(light.name, light)
    sc.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    light.color = rgb
    light.energy = watts
    light.shape = 'RECTANGLE'
    light.size, light.size_y = width,height
    light.spread = math.radians(spread)
    light.cycles.max_bounces = 1
    return ob


def _balance(sc):
    sc.view_settings.exposure += .15
    for name, stops in (
        ('HALL_LAMP_Inspect_West', .39),
        ('LOOK_Inspection reflection', -.65),
        ('HALL_LAMP_Inspect_East', -.34),
        ('LOOK_Return from wet apron', -.17),
        ('LOOK_Apron scatter', -.36),
        ('LOOK_Open west bay', -1.48),
        ('LOOK_Warm return', -.67),
        ('LOOK_Shaft reflection', .25),
        ('LOOK_Roof opening', .17),
        ('HALL_LAMP_Quay', -.80),
        ('HALL_LAMP_Walk', -.42),
        ('DESK_LAMP_Watch 1', .16),
        ('DESK_LAMP_Watch 2', .10),
    ):
        o = bpy.data.objects.get(name)
        if o and o.type == 'LIGHT':
            o.data.exposure += stops
    # Daylight scattered back into the rear louvres.
    _area(sc,'Extractor throat',(-29.18,8.32,23.8),(-30.4,8.66,24.3),
          (.52,.74,1.),69,3.39,3.59,121)
    # Service tube on the slide. Let the knuckles on the return catch.
    _area(sc,'Slide inspection',(-6.53,-8.26,12.10),(-6.27,-4.91,12.31),
          (1,.85,.66),22,1.18,.23,49)
    dial = _area(sc,'Gauge return',(5.2,-6.91,16.2),(3.5,-3.2,14.81),
          (1,.79,.581),14,.72,.25,41)
    dial.visible_glossy = False
    _area(sc,'Door sill spill',(-13.5,-1.1,11),(-13,0,6.03),
          (1,.67,.31),214,10,.41,23)
    _area(sc,'Western skylight',(-10.61,-3.52,25.22),(-4.85,-2.,13.07),
          (.62,.82,1),728,3,.76,53)
    _area(sc,'Inner lintel',(13.19,-21.8,10.71),(12.08,-19.28,10.04),
          (.56,.76,1.),17.1,1.49,.74,114)
    # South service gallery. Catch a sliver of the work strip in the
    # receiver coating as the lens tracks past it.
    strip = _area(sc,'South return',(-10.7,-20.6,11.98),(1.5,-3.31,10.89),
                  (1,.53,.235),2.2,2.9,.52,34)
    strip.visible_diffuse = strip.visible_transmission = False
    for name in ('DESK_LAMP_Watch 1','DESK_LAMP_Watch 2','HALL_LAMP_Walk',
                 'LOOK_Warm return','LOOK_Lower platform','LOOK_Watch window'):
        ob=bpy.data.objects.get(name)
        if ob:
            col=ob.data.color
            grey=.2126*col[0]+.7152*col[1]+.0722*col[2]
            ob.data.color=tuple(.85*c+.15*grey for c in col)


def _strop(sc):
    """Stowed lifting strop, with an eye sewn around a captive pin."""
    import shared
    from math import sin, cos, pi, radians
    rig = shared._Build('S2_', 'Idle strop', (11.98, -19.412, 12.597), (0,0,0))
    metal = shared._finish(rig.mat('Drop forged', '#52565A', .77, .39),
                           (2.1,1.3,1.), .49, '#875941',.6)
    pin = shared._finish(rig.mat('Pin head', '#8F622C', .48, .39),
                         (2.,3.1,1.5), .39, '#736C59',.57)
    web = shared._finish(rig.mat('Tarred polyester', '#303941', .01, .72),
                         (13.,6.,.4), .42)
    edge = shared._finish(rig.mat('Cover binding', '#596064', .05, .57),
                          (5.2,4.1,1.3), .53, '#282B26',.59)
    sleeve = shared._finish(rig.mat('Chafe sleeve', '#403E32', .04, .58),
                            (4.,2.,.56), .52, '#262728',.65)
    thread = rig.mat('Lockstitch', '#756344', .06,.69)
    f = shared._Fittings(rig)
    drop = 2.46
    # Pin axis X. Fold the web through a half turn under it and stitch its
    # return into the standing part. The dark sleeve takes the rubbing.
    r = .0415
    def warp(t, x, d=0):
        l = max(t,0)
        a = max(-pi,min(0,t/r))
        y = -(r-.0322*min(1,l/.245))*cos(a)
        z = -drop + l + r*sin(a)
        if t < -pi*r:
            q = -t-pi*r
            y -= .0322*min(1,q/.245)
            z += q
            l = q
        # slight twist and belly where there is no stitched reinforcement
        theta = -.25*sin(l*2.9)+.136*sin(l*3.7)
        y += d*cos(a) + (.005*sin(14*l)+.003*sin(27*l))*(1-(x/.114)**2)
        # Curl and a ridge beside the hem. The contact under the pin is flat.
        weight = min(1.,l*4)
        y += weight*(.0047*cos(65*x+1.6*sin(5.4*l)+.4)*sin(9*l)
                     +.0089*cos(38*x+.35)*cos(7*l+.7)
                     -.0073*math.exp(-((x-.088)/.021)**2)*(1+.47*sin(19*l)))
        z -= d*sin(a)
        x += weight*(x/.12)*.00186*sin(l*52+.6*sin(l*37))
        return x*cos(theta)-y*sin(theta), y*cos(theta)+x*sin(theta),z
    def ribbon(mat,t0,t1,x0,x1,deep,front,steps,n=5):
        v=[];faces=[]
        for i in range(steps+1):
            t=t0+(t1-t0)*i/steps
            for d in (deep,front):
                v.extend(warp(t,x0+(x1-x0)*j/n,d) for j in range(n+1))
        row=2*(n+1)
        for i in range(steps):
            j=row*i
            for k in range(n):
                q=j+k
                faces.append((q,q+1,q+row+1,q+row))
                q+=n+1
                faces.append((q,q+row,q+row+1,q+1))
            for q,sgn in ((j,1),(j+n,-1)):
                faces.append((q,q+row,q+row+n+1,q+n+1)[::sgn])
        for j,order in ((0,-1),(steps*row,1)):
            for k in range(n):
                q=j+k
                faces.append((q,q+1,q+n+2,q+n+1)[::order])
        f.add(mat,v,faces,[True]*len(faces))
    ribbon(web,-.798,drop,-.098,.098,-.009,.009,300,16)
    ribbon(sleeve,-.448,.305,-.102,.102,-.014,-.0086,112,14)
    for s in (-1,1):
        ribbon(edge,-.444,.305,s*.093,s*.104,-.016,.009,112,3)
        ribbon(edge,.305,drop,s*.089,s*.098,-.011,.008,125,3)
        for j in range(42):
            t=.311+j*.0133
            f.rod(thread,warp(t,s*.079,-.0096),warp(t+.009,s*.079,-.0096),.0014,7)
    for t in (.285,.303,.654):
        ribbon(edge,t,t+.009,-.098,.098,-.017,-.009,2,12)
    # Box-X stitching, irregular faded crowns, chafed ends.
    import random
    rng = random.Random(7247)
    for s in (-1,1):
        for i in range(36):
            t=.329+i*.0087
            for offset in (.0,.005):
                x=s*(.067-(t-.329)*.438+offset)
                f.rod(thread,warp(t,x,-.0106),warp(t+.006,x-s*.00273,-.0106),.00119,6)
    for i in range(21):
        t=.065+rng.random()*.348
        lip=warp(t,.102,-.01)
        x,y,z=lip
        f.tube(thread if i%3==1 else edge,[lip,(x+.0035,y-.002,z-.005),
             (x+rng.uniform(.003,.014),y-.0012,z-rng.uniform(.009,.025))],.00093,5)
    # Captive, cross-drilled shackle pin and the bowed forging below it.
    def at(x,z,y=0):
        return (x,y,z-drop)
    rig.cyl('Spindle',at(0,0),.032,.364,metal,'X',.003)
    for s in (-1,1):
        x=s*.143
        rig.cyl('Shoulder',at(x,0),.057,.072,metal,'X',.007)
        rig.cyl('Collar',at(x+s*.038,0),.038,.009,pin,'X',.0015)
    rig.cyl('Screw',at(.197,0),.044,.024,pin,'X',.003,6)
    rig.cyl('Button',at(.214,0),.024,.016,metal,'X',.003,24)
    for j in range(4):
        rig.cyl('Thread crown',at(.21+j*.005,0),.026,.003,metal,'X',.0008)
    # Mousing on the shackle loops through the pin and around the leg.
    wire = rig.mat('Seizing wire','#978977',.64,.46)
    f.tube(wire,[at(.216,0,.01),at(.238,.006,.004),at(.24,0,-.012),
                at(.212,-.046,-.031),at(.189,-.073,-.044),at(.161,-.086,-.038)],.0027,8)
    f.tube(wire,[at(.143+.034*sin(a),-.086-.00096*a,-.034*cos(a))
                 for a in [i*.18 for i in range(86)]],.0028,8)
    path=[at(-.143,0),at(-.143,-.161)]
    path.extend(at(-.143*cos(j*pi/28),-.161-.143*sin(j*pi/28)) for j in range(1,29))
    path.append(at(.143,0))
    f.tube(metal,path,.0315,20)
    f.done()
    # Roughly one pendulum period in three seconds. A separate, slower
    # torsional return lets the turned pin catch a little of the bay.
    for fr in range(-3,74,2):
        t=(fr-1)/24
        tip=-.043*cos(math.sqrt(9.81/drop)*t-1.77)*math.exp(-.076*t)
        rig.root.rotation_euler=(.021*sin(t*2.06+.16),tip,radians(47)+.158*sin(t*1.27-.66))
        rig.root.keyframe_insert('rotation_euler',frame=fr)
    return rig.root


def _cover(sc):
    """The folded weather sheet on an outbound pallet just below the lens."""
    import shared
    from math import pi,sin,cos,exp,radians
    b=shared._Build('S2_','Dunnage',(11.59,-16.78,8.568),(0,0,radians(4)))
    fabric=shared._finish(b.mat('Waxed cotton','#353830',.02,.62),
                          (1.5,1.5,1.3),.61,'#525346',.689)
    cord=shared._finish(b.mat('Lashing','#897352',.08,.68),(4,.7,2),.39)
    hem=shared._finish(b.mat('Canvas welt','#544B37',.03,.62),(3,1,2),.46)
    lash=(.84,2.46,3.96)
    def slack(v):
        return .08*exp(-((v-.86)/.46)**2)*cos(5.1*(v-.86))
    def pt(u,v,time):
        # Loose crowns between three tight lashings. The outer edge is rolled.
        r=.139
        def roll(q):
            a=min(1.570796,max(0,-q/r))
            return (max(0,q)-r*sin(a),r*(cos(a)-1)+min(0,q+1.570796*r))
        x,xx=roll(u)
        y,yy=roll(v)
        e=min(abs(u-lash[0]),abs(u-lash[1]-slack(v)),abs(u-lash[2]))
        pin=1-exp(-9.1*e*e)
        skin=max(0,min(1,1+min(u,v)*2.8))
        q=u+.14*sin(4*v+u)
        t=time
        crest=.066+.014*sin(3.27*q+.24*v+.71*sin(v*2.5))
        # Wrinkles fan out from the turn of the tied cloth. The wind lifts
        # the unsupported middle. The edges stay pressed beneath the straps.
        fold=v+.122*sin(u*2.72+.818)+.038*cos(6.8*u+.27*sin(2.2*t))
        ridge=.017*sin(16*fold+.65*sin(4.47*q)-.48*t) + .011*sin(32*fold-.31*t+.5*sin(15*v))
        fine=.0036*cos(62*v+15*q+1.5*sin(10*u)+.44*t)+.003*sin(36*q-8*v)
        lift=.028*sin(3.67*q+1.25*v-2.44*t+.73*cos(4.6*v+1.47*t))
        z=xx+yy+skin*((crest+lift+ridge+fine)*pin+.006*pin*cos(22*v-4*u)
                         -.007*exp(-e*e*460)+.008*pin*sin(9*v+.6*u))
        z+=skin*.024*exp(-((e-.123)/.121)**2)*(1-exp(-e*e*850))*(
            sin(53*e-10*v+sin(18*v+u))+.71*cos(85*e+17*v+cos(14*v)))
        return -x,-y,z
    n,m=216,92
    grid=[(-.788+i*6.11/n,-.714+j*2.87/m) for j in range(m+1) for i in range(n+1)]
    faces=[(k,k+1,k+n+2,k+n+1) for j in range(m) for k in range(j*(n+1),j*(n+1)+n)]
    obj=b.mesh('Storm cover',[pt(u,v,0) for u,v in grid],faces,fabric)
    obj.data.polygons.foreach_set('use_smooth',[True]*len(faces))
    textile = fabric.node_tree.nodes.get('Principled BSDF')
    textile.inputs['Specular IOR Level'].default_value=.22
    obj.shape_key_add(name='At rest')
    obj.data.shape_keys.name = 'S2_Canvas gusts'
    for f in range(-4,79,7):
        key=obj.shape_key_add(name='Gust %03d'%f,from_mix=False)
        key.data.foreach_set('co',[c for u,v in grid for c in pt(u,v,(f-1)/24)])
        for t,val in [(-7,0.),(0,1.),(7,0.)]:
            key.value=val
            key.keyframe_insert('value',frame=f+t)
    fittings=shared._Fittings(b)
    # Three strands, pulled tight over the folded edge. Lashings stay
    # planted even as the wind comes under the loose parts of the cover.
    for i,u in enumerate(lash):
        radius=(.0103,.0115,.009)[i]
        for k in range(3):
            p=[]
            for j in range(326):
                v=-.6+j*.0084
                x,y,z=pt(u+(slack(v) if i==1 else 0),v,0)
                a=min(pi/2,max(0,-v/.139))
                spin=k*2*pi/3+v*(53+3*i)
                reach=radius*(1.96+.98*cos(spin))
                p.append((x+radius*1.08*sin(spin),y+sin(a)*reach,z+cos(a)*reach))
            fittings.tube(cord if k!=1 else hem,p,radius,8)
    fittings.done()


def _refits():
    """Different paint histories for the booth, access steel and tower."""
    import shared
    for name, rgb in (
        ('CRADLE_ironwork', (1.87,1.24,.52)),
        ('CRADLE_rib', (1.48,1.23,.81)),
        ('CRADLE_clad', (1.96,.89,.55)),
        ('HALL_stringer', (1.57,.87,.53)),
        ('HALL_web', (1.25,1.18,.95)),
        ('DESK_Storm enamel', (1.03,1.17,.73)),
        ('DESK_kick', (1.16,1.36,.65)),
        ('DESK_Coaming', (1.21,1.25,.74)),
        ('DESK_Faded order', (2.08,.82,.78)),
        ('HALL_Latitude', (1.61,1.23,.69)),
    ):
        mat=bpy.data.materials.get(name)
        if not mat:
            continue
        nt=mat.node_tree
        p=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
        c=p.inputs['Base Color']
        mix=nt.nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1.
        if c.is_linked:
            nt.links.new(c.links[0].from_socket,mix.inputs[1])
        else:
            mix.inputs[1].default_value=c.default_value
        mix.inputs[2].default_value=(*rgb,1.)
        nt.links.new(mix.outputs[0],c)
    # Existing rolled insert has a dark border and two 28 mm shoulders.
    # Polish both without moving its engraved centre or screw rows.
    strip=bpy.data.objects.get('HALL_Brass equator')
    if strip:
        m=shared._finish(shared._surface('S2_Rubbed brass','#E7B54D',.71,.246),
                         (1.8,21.,1.),.32,'#806339',.6)
        slots=strip.data.materials
        slots.append(m)
        for face in strip.data.polygons:
            if slots[face.material_index].name=='HALL_Latitude' and abs(face.center.y)>.07:
                face.material_index=len(slots)-1
        # Guard the two sides with replaceable brass keys in the existing
        # 345 mm rebate. Preserve the 240 mm milled centre at latitude zero.
        edging=shared._Build('S2_','Edge keys',(0,0,6.),(0,0,0))
        for side in (-1,1):
            for j in range(10):
                edging.box('Shoulder',(-6.25-j*2.5,side*.146,.005),
                            (2.491,.042,.008),m,.002)
    # Keep the real crystal array and conductor fillets. Reduce contrast
    # between the 640 mm coating lots, let roughness follow single cells.
    for index in (0,6,7):
        m=bpy.data.materials.get('CAR_AR '+str(index))
        if not m:
            continue
        nt=m.node_tree
        p=nt.nodes.get('Principled BSDF')
        for socket,lo,hi in [('Coat Roughness',.124,.186),('Coat Weight',.41,.52)]:
            a=p.inputs[socket].links[0].from_node
            a.inputs['To Min'].default_value=lo
            a.inputs['To Max'].default_value=hi
            if socket=='Coat Roughness':
                src=next(n for n in nt.nodes if n.type=='NEW_GEOMETRY')
                nt.links.new(src.outputs['Random Per Island'],a.inputs[0])
        for node in nt.nodes:
            if node.type=='VALTORGB' and node.inputs[0].is_linked and node.inputs[0].links[0].from_node.type=='NEW_GEOMETRY':
                base=shared.linear(('#192B41' if not index else '#1B2843' if index==6 else '#1B2E43'))
                for stop,gain in zip(node.color_ramp.elements,(.88,1.08)):
                    stop.color=tuple(v*gain for v in base[:3])+(1.,)
        p.inputs['Base Color'].links[0].from_node.inputs[2].default_value=(.86,.87,.93,1.)


def _shift_change():
    """Servicing at the feet, out of the aisle. All heights above deck."""
    import shared, random
    from math import sin,cos,tau,pi
    rng=random.Random(3412)
    b=shared._Build('S2_','Shift gear',(0,0,6.),(0,0,0))
    f=shared._Fittings(b)
    def worn(name,c,metal,rough,chip='#554A3E',loss=.585):
        return shared._finish(b.mat(name,c,metal,rough),(4,3,2),.44,chip,loss)
    rubber=worn('Vulcanised soles','#272322',.04,.66,'#3C3C35')
    mustard=worn('Former yellow','#E4AD50',.08,.48,'#554432',.54)
    red=worn('Oxide','#A44932',.16,.47,'#48352B',.54)
    zinc=worn('Trunk corners','#B6B7A8',.72,.32)
    bronze=worn('Socket brass','#C49C5A',.64,.34)
    pale=worn('Old ivory','#DECFAC',.06,.5,'#847561')
    green=worn('Field enamel','#476F57',.33,.41,'#8B7251',.59)
    # Rubber-bottomed cast wedges. Reflective bars are let into their
    # flanks, with a lifting bail at the blunt end.
    for x,y,a,scale,m in ((-7.23,-3.13,.24,1.,mustard),(-7.85,-3.01,-.36,.9,red),
                           (-9.14,-3.59,2.74,1.18,mustard)):
        ob=b.empty('Chock',(x,y,.002))
        ob.scale=(scale,)*3
        ob.rotation_euler.z=a
        profile=[(-.234,.034),(.234,.034),(.234,.264),(.135,.264),
                 (.074,.197),(-.067,.108),(-.207,.071)]
        n=len(profile)
        v=[(u,t,z) for t in (-.159,.159) for u,z in profile]
        faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
        faces.extend((i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n))
        b.mesh('Tyre stop',v,faces,m,.012,ob)
        b.box('Sole',(0,0,.021),(.48,.324,.041),rubber,.008,parent=ob)
        for s in (-1,1):
            b.box('Glass tape',(.14,s*.16,.151),(.06,.003,.178),pale,.001,(0,.24,0),ob)
            b.cyl('Eye',(.021,s*.16,.088),.027,.005,rubber,'Y',.002,12,ob)
            b.cyl('Bail foot',(.259,s*.09,.145),.017,.071,zinc,'X',.002,12,ob)
        b.cyl('Grip',(.292,0,.145),.021,.211,rubber,'Y',.004,12,ob)
        for j in range(3):
            b.box('Tread',(-.05+.048*j,0,.124+.03*j),(.018,.302,.009),
                  rubber,.003,(0,-.56,0),ob)
    # One loose length of air line. The outer turn rides over the first
    # tail and flattens again, its braid stripped back at each ferrule.
    hose=worn('Faded wine air line','#863C30',.01,.4,'#432D28')
    path=[]
    for j in range(120):
        t=j/119
        a=1.16+t*9.48
        r=.248+.164*t+.023*sin(4*a+.27)+.016*cos(7*a)
        path.append(Vector((-7.92+1.095*r*cos(a),-4.08+.9*r*sin(a),
                          .032+.065*math.exp(-((t-.607)/.066)**2))))
    for end in (False,True):
        if end: path.reverse()
        p=path[0]
        d=(p-path[1]).normalized()
        for i in range(1,17):
            k=i/16
            path.insert(0,p+d*(.34*k)+Vector((.04*k*k,.108*k*k,.002*sin(pi*k))))
        if end: path.reverse()
    f.tube(hose,path,.031,12)
    for p,q in ((path[0],path[1]),(path[-1],path[-2])):
        d=(p-q).normalized()
        for a,c,r,m,n in ((-.12,0,.034,rubber,14),(-.047,-.023,.035,mustard,14),
                         (0,.065,.033,zinc,12),(.065,.116,.038,bronze,6),(.116,.163,.023,zinc,14),
                         (.162,.164,.016,rubber,14)):
            f.rod(m,p+a*d,p+c*d,r,n)
        for j in range(3):
            f.rod(zinc,p-d*(.082+j*.011),p-d*(.087+j*.011),.035,12)
    # The pair of drawers that came off the service trolley.
    trunk=b.empty('Fitters chest',(8.41,-3.39,0))
    trunk.rotation_euler.z=-.214
    def box(pos,size,mat,bev=.004):
        return b.box('Tool chest',pos,size,mat,bev,parent=trunk)
    box((0,0,.275),(1.08,.568,.485),green,.027)
    box((0,0,.498),(1.087,.573,.042),rubber,.01)
    box((0,0,.557),(1.101,.59,.094),green,.02)
    for x in (-.47,.47):
        box((x,0,.029),(.079,.538,.058),rubber,.008)
        for y in (-.262,.262):
            box((x,y,.11),(.141,.059,.148),zinc,.012)
    for i in range(2):
        z=.17+.192*i
        slide=.068*i
        box((0,-.29,z),(.807,.045,.181),rubber,.009)
        box((0,-.307-slide,z),(.791,.044,.159),green,.009)
        if slide:
            box((0,-.316,z),(.78,.104,.133),rubber,.006)
            box((0,-.316,z+.067),(.68,.104,.008),zinc)
        box((0,-.347-slide,z+.034),(.478,.048,.033),zinc,.007)
        box((.311,-.33-slide,z),(.137,.008,.059),zinc)
        box((.311,-.336-slide,z),(.114,.005,.042),pale)
        for j in range(4):
            box((.275+.016*j,-.339-slide,z+.005),(.012,.001,rng.uniform(.005,.016)),rubber,0)
        for s in (-1,1):
            b.cyl('Drawer rivet',(s*.357,-.331-slide,z+.048),.01,.009,zinc,'Y',.001,8,trunk)
    box((.541,0,.298),(.018,.341,.147),rubber,.008)
    for y in (-.121,.121):
        box((.564,y,.317),(.064,.034,.047),zinc,.006)
    b.cyl('Carry bar',(.593,0,.318),.024,.28,zinc,'Y',.005,16,trunk)
    for x in (-.485,.485):
        box((x,-.298,.476),(.065,.024,.114),zinc)
        box((x,-.318,.457),(.04,.022,.078),rubber)
        box((x,-.333,.448),(.036,.007,.043),bronze)
    # Hard hat on the lid, with rolled brim and a stiffening rib.
    cap=worn('ABS shell','#EDE5D0',.025,.32,'#857B67',.63)
    helmet=b.empty('Borrowed hat',(-.205,-.042,.606),trunk)
    helmet.rotation_euler.z=-.706
    profile=[(.84,.004),(1.,.012),(1.,.019),(.856,.029),(.824,.085),
             (.75,.119),(.57,.152),(.32,.17),(.1,.177)]
    n=36
    v=[]
    for r,z in profile:
        for j in range(n):
            a=tau*j/n
            v.append((.178*r*cos(a),.153*r*sin(a)-.054*max(0,-sin(a))**4*max(0,(r-.87)/.13),z))
    quads=[(k+j,k+(j+1)%n,k+n+(j+1)%n,k+n+j)
           for k in range(0,len(v)-n,n) for j in range(n)]
    quads.append(tuple(range(len(v)-n,len(v))))
    shell=b.mesh('Helmet',v,quads,cap,parent=helmet)
    shell.data.polygons.foreach_set('use_smooth',[True]*len(quads))
    for s in (-1,1):
        b.box('Ear slot',(s*.149,0,.052),(.017,.076,.032),cap,.006,parent=helmet)
        b.box('Recess',(s*.157,0,.051),(.004,.043,.012),rubber,.002,parent=helmet)
    b.box('Ridge',(0,0,.176),(.048,.109,.019),cap,.009,parent=helmet)
    # One socket, ratchet and driver on the other end.
    for i in range(2):
        tool=b.empty('Hand tool',(.184+.036*i,-.152+.16*i,.624),trunk)
        tool.rotation_euler.z=.31-i*.49
        b.cyl('Shank',(0,0,0),.011 if i else .015,.287,zinc,'X',.002,12,tool)
        b.cyl('Grip',(.104,0,0),.024,.164,red if i else rubber,'X',.005,20,tool)
        for j in range(3):
            b.cyl('Grip ribs',(.05+j*.041,0,0),.025,.007,rubber,'X',.001,16,tool)
        if not i:
            b.cyl('Ratchet',(-.153,0,0),.037,.042,zinc,'Z',.005,20,tool)
            b.cyl('Turn',(-.153,0,.023),.018,.008,rubber,'Z',.001,12,tool)
    b.cyl('Socket',(.392,.142,.656),.049,.104,zinc,'Z',.006,16,trunk)
    b.cyl('Drive',(.392,.142,.708),.026,.002,rubber,'Z',0,6,trunk)
    # Rain squeegee left against the door jamb. Scuffed rubber edge,
    # locking ferrule and two braces riveted into the crosspiece.
    head=Vector((7.117,-3.221,.096))
    tip=Vector((7.796,-2.724,1.711))
    axis=(tip-head).normalized()
    blade=Vector((cos(.24),-sin(.24),0))
    for h,w,d,th,m in [(.038,.824,.026,.074,rubber),(.09,.8,.054,.047,zinc),
                         (.117,.74,.027,.01,red)]:
        b.box('Squeegee',(head.x,head.y,h),(w,d,th),m,.003,(0,0,-.24))
    f.rod(pale,head,tip,.021,16)
    f.rod(zinc,head,head+axis*.259,.03,16)
    f.rod(red,tip-axis*.26,tip,.025,16)
    for s in (-1,1):
        f.rod(zinc,head+blade*(.25*s),head+axis*.212,.009)
    # A wall clip and the old dry powder bottle below the field phone.
    x,y=13.657,-2.941
    bottle=worn('Oxide fire enamel','#BC3727',.26,.33,'#644938',.615)
    b.box('Bottle support',(x,y+.158,.488),(.198,.127,.58),rubber,.012)
    for z,r,h,m in [(.102,.143,.076,rubber),(.442,.136,.648,bottle),
                     (.774,.062,.064,bronze),(.841,.027,.08,zinc),
                     (.283,.14,.037,rubber),(.599,.14,.049,rubber),(.645,.138,.019,pale)]:
        b.cyl('Fire bottle',(x,y,z),r,h,m,'Z',min(.079,h*.175),32)
    def print_band(a0,a1,z,h,m,d):
        pts=[(x+d*sin(a),y-d*cos(a),zz) for zz in (z-h/2,z+h/2)
             for a in (a0+(a1-a0)*j/14 for j in range(15))]
        f.add(m,pts,[(i,i+1,i+16,i+15) for i in range(14)])
    print_band(-.94,.66,.447,.204,pale,.137)
    print_band(-.9,.63,.522,.031,red,.1375)
    for i in range(3):
        a=-.79+i*.46
        print_band(a,a+.34,.468,.044,rubber,.1376)
        print_band(a+.06,a+.26,.47,.024,pale,.138)
    for j in range(7):
        print_band(-.73,rng.uniform(.04,.49),.427-.009*j,.003,rubber,.1376)
    b.cyl('Gauge stem',(x,y-.037,.828),.019,.097,bronze,'Y',.003,12)
    b.cyl('Dial',(x,y-.088,.828),.041,.044,zinc,'Y',.004,20)
    b.cyl('Gauge',(x,y-.112,.828),.034,.006,pale,'Y',.001,20)
    f.rod(red,(x,y-.116,.828),(x+.011,y-.116,.851),.003)
    for j in range(2):
        f.block(rubber,(x+.062,y,.836+j*.048),(.23,.046,.021),(0,.062-j*.17,0))
    f.tube(rubber,[(x-.022,y,.84),(x-.152,y,.85),(x-.204,y,.81),
                  (x-.228,y,.731),(x-.191,y-.043,.51),(x-.178,y-.051,.34)],.017)
    f.rod(rubber,(x-.178,y-.051,.356),(x-.173,y-.051,.219),.032)
    # Leaked oil under the valve and the ferrules. Dark irregular wet
    # islands, sharp at this scale, with tiny satellite drops.
    oil=b.mat('Spent oil','#25231E',.22,.163)
    for x,y,r in [(-8.7,-4.1,.13),(-7.19,-3.57,.235),(5.681,-3.231,.222),
                  (5.62,-3.713,.063),(7.616,-3.28,.082),(8.807,-3.776,.167)]:
        for j in range(12):
            h=.0031+.000048*j
            xc=x+r*rng.uniform(-1.91,1.91) if j else x
            yc=y+r*rng.uniform(-1.43,1.43) if j else y
            radius=r*rng.uniform(.035,.21) if j else r
            n=12 if j else 48
            verts=[(xc,yc,h)]
            for i in range(n):
                a=tau*i/n
                d=radius*(1+.14*sin(4*a+y)+.099*cos(11*a+x)+rng.uniform(-.1,.1))
                verts.append((xc+1.21*d*cos(a),yc+.78*d*sin(a),h))
            f.add(oil,verts,[(0,i+1,(i+1)%n+1) for i in range(n)])
    f.done()


def apply():
    sc = bpy.context.scene
    _camera(sc)
    _balance(sc)
    _refits()
    _shift_change()
    _strop(sc)
    _cover(sc)
    filmlook.motion_blur(sc, .5)
    filmlook.quality(sc, 'medium')
    sc.frame_set(sc.frame_start)
