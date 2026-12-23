"""H, July. A sealed room, exposed for the working lights.

One installation for every lens. Coordinates in metres from base.py. The blue
source on the writing shelf is its tube, the amber one the lamp under the lip.
"""
import math
import random

import bpy
from mathutils import Vector

import base as B
import filmlook

EXPOSURE = .46
AIR = .09                   # fraction of distant light scattered over 34 m
LENS = True


def _age(tag):
    # Deterministic even as practicals come and go between builds.
    r = random.Random("S69-40021/" + tag)
    return r.uniform(-300.,300.), r.uniform(.70,1.30), r.uniform(-.07,.07)


def _colour(d, kelvin, filter_rgb, cast=0.):
    # Balance the incident light for 4000 K stock. The luminous artwork in
    # the instrument faces is already balanced by the instrument builders.
    if not kelvin:
        return
    d.use_temperature = True
    d.temperature = kelvin
    t = d.temperature_color[:]
    gels = (filter_rgb[0]/1.43, filter_rgb[1]*(1.+cast)/.92, filter_rgb[2]/.53)
    peak = max(a*b for a,b in zip(t,gels))
    d.color = tuple(c/peak for c in gels)


def _practicals(scene):
    done = set()
    existing = set()
    for obj in scene.objects:
        if obj.type != 'LIGHT':
            continue
        tag = obj.name.removeprefix('PROXY_')
        pack,sep,kind = tag.partition('_LAMP_')
        if not sep:
            continue
        existing.add(tag.upper())
        if obj.data in done:
            continue
        d = obj.data
        done.add(d)
        kind = kind.upper()
        delta,level,cast = _age(tag)
        k,gel,gain = None,(1,1,1),1.
        # The colours at the voice switch and on individual indicator lamps
        # come from their filters. Keep any new coloured telltale that way too.
        if pack == 'TALK':
            level = .53
        elif pack == 'KEYSETS' or any(token in kind for token in
                                      ('INDICATOR','PILOT','TELLTALE','SIGNAL')):
            gain = .82
        elif pack == 'ROOM':
            k = 4100.
            if 'POOL' in kind or 'CAP' in kind:
                # Keep the pool on the cotton. Feather at the end of the bench.
                gain,gel = .20,(1.07,1.,.82)
            elif 'VEST' in kind or 'FLIGHT' in kind:
                gain,gel = .29,(.83,1,.86)
            elif 'TRENCH' in kind or 'GUIDO' in kind:
                gain,gel = .59,(.89,.90,1.1)
            elif 'STRIP' in kind:
                idx = min(range(4), key=lambda j: abs(B.STRIP_Y[j]-obj.location.y))
                gain = (.18,.27,.205,.14)[idx]
                gel = ((.63,.94,1.18),(.84,1.,.95),(1.10,.73,.74),(.72,1.,1.19))[idx]
            else:
                gain = .67
        elif pack == 'GALLERY':
            k = 3100 if 'HEAD' not in kind else 3740
            gain = .28 if 'AISLE' in kind else 1.13
        elif pack == 'RACKS':
            k,gel,gain = 2900,(1,.74,.68),1.83
            if 'CAPCOM' in kind:
                gain = .08
        elif pack == 'SCOPES':
            k,gel,gain = 7600,(.76,1.11,1),2.60
            if 'CAPCOM' in kind:
                gain = .115
        elif pack in ('PLOT','WINGS','BOARD'):
            k = 2100 if pack == 'BOARD' else 6400
            gain = .72
        elif 'CRT' in kind or 'SCOPE' in kind:
            k,gel,gain = 7600,(.76,1.11,1.),.95
        elif pack in ('NOTES','LIFE','DESKS') or 'TASK' in kind:
            k,gain = 2900,.82
        elif d.type == 'AREA':
            k,gain = 4100,.8
        elif d.type in ('POINT','SPOT'):
            k,gain = 2900,.7
        if k:
            _colour(d,k+delta,gel,cast)
        # A trim in stops preserves all switches and keyed changes in power.
        d.exposure += math.log2(gain*level)
        if d.energy < 4:
            d.cycles.max_bounces = 1
    return existing


def _emissive():
    # Apply the trim on colour, leaving timed strength curves, textures,
    # differences between filaments and dark circuits intact.
    gains = dict(BOARD=(1.15,1.075,.98), PLOT=(.78,.84,.94),
                 WINGS=(.84,.94,1.04), ROOM=(.9,.94,.98), GALLERY=(.8,.74,.66),
                 RACKS=(.96,.85,.75), KEYSETS=(4.32,2.91,1.9),
                 SCOPES=(.61,1.94,2.57), TALK=(1.08,1.,1.07),
                 LIFE=(1.,1.,1.))
    for mat in bpy.data.materials:
        tag = mat.name.removeprefix('PROXY_')
        pack,sep,kind = tag.partition('_EMIT_')
        if not sep or not mat.users or not mat.use_nodes:
            continue
        trim = gains.get(pack,(1.,1.,1.))
        if pack == 'LIFE' and kind == 'Silk':
            trim = (2.7,2.2,1.95)
        if pack == 'KEYSETS' and kind.startswith('Green'):
            trim = (1.65,3.5,3.38)
        if pack == 'SCOPES' and kind.endswith(('_L','_R')):
            # The three operating loops have their brightness turned up.
            # Hold the outlying banks down so the cotton reads against them.
            trim = ((.47,1.84,2.34) if kind.startswith(('CAP','FLIGHT','GUIDO'))
                    else (.34,1.47,1.82))
        if pack == 'SCOPES' and kind in ('Numeral','Lip','Diffusion'):
            # Channel selectors and the hood return have their own gels.
            trim = (.97,1.,1.08)
        if pack == 'WINGS':
            trim = {'State': (.73,.87,.79), 'Trajectory': (.82,.88,.84),
                    'Descent': (.7,.87,.97)}.get(kind,trim)
        if pack == 'BOARD' and 'GMT' in kind:
            trim = (.72,.63,.51)
        if pack == 'BOARD' and 'GET' in kind and 'Scale' in kind:
            trim = (1.36,1.25,1.09)
        mat.cycles.emission_sampling = 'NONE'
        if pack in ('RACKS','ROOM','GALLERY','KEYSETS','SCOPES'):
            dt,lv,cast = _age(tag)
            trim = tuple(c*g*lv for c,g in zip(trim,(1-dt/5000,1+cast,1+dt/2200)))
        if trim == (1.,1.,1.):
            continue
        nt = mat.node_tree
        for n in list(nt.nodes):
            if n.type == 'EMISSION':
                sock = n.inputs['Color']
            elif n.type == 'BSDF_PRINCIPLED':
                sock = n.inputs['Emission Color']
            else:
                continue
            if sock.is_linked:
                prev = sock.links[0].from_socket
                mix = nt.nodes.new('ShaderNodeVectorMath')
                mix.name = 'LOOK_LampFilm'
                mix.operation = 'MULTIPLY'
                mix.inputs[1].default_value = trim
                mix.location = (n.location.x-175,n.location.y-300)
                nt.links.new(prev,mix.inputs[0])
                nt.links.new(mix.outputs[0],sock)
            else:
                col = sock.default_value[:]
                sock.default_value = (*(a*b for a,b in zip(col,trim)),col[3])


def _area(group, name, pos, target, size, watts, kelvin, tint=(1,1,1),
          spread=158, depth=1, spec=True):
    key = 'LOOK_'+name
    d = bpy.data.lights.new(key,'AREA')
    d.shape = 'RECTANGLE'
    d.size,d.size_y = size
    d.energy = watts
    d.spread = math.radians(spread)
    d.cycles.max_bounces = depth
    _colour(d,kelvin,tint)
    ob = bpy.data.objects.new(key,d)
    group.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    ob.visible_glossy = spec
    return ob


def _desk_pools(lamp,existing):
    # Only supplement channels which really are lit, never BOOSTER.
    # A replacement practical in a later pass takes priority.
    def provided(pack,role):
        return any(n.startswith(pack+'_LAMP_'+role) for n in existing)

    def active(ob):
        return any(slot.material and '_EMIT_' in slot.material.name
                   for slot in ob.material_slots)

    for station,power in (('FAO',.73),('OPS',1.02),('DIR',.60),
                          ('RETRO',.70),('EECOM',1.37),('PROCED',.73),
                          ('PAO',.91),('NETWORK',1.05)):
        if provided('SCOPES',station):
            continue
        for side,x in zip(('R','L'),reversed(B.CRT_CENTRES)):
            tube = bpy.data.objects.get('SCOPES_CRT_'+station+'_'+side)
            if tube is None or tube.get('channel') == 'OFF' or not active(tube):
                continue
            dt,level,cast = _age('CRT'+station)
            lamp('CRT_'+station, B.local(station,x,-.076,1.039),
                 B.local(station,x,-.65,.90),(.29,.164),power*level*1.06,
                 7600+dt,(.49,1.3+cast,1),142)
            break

    for station,mult in (('FIDO',.96),('GNC',1.12),('SURGEON',.61),
                         ('CONTROL',.79),('INCO',.67),('AFLIGHT',.57),
                         ('FAO',.9),('OPS',1.27),('MGR',.63)):
        if provided('RACKS',station):
            continue
        hood = bpy.data.objects.get('RACKS_'+B.STATIONS[station].id+'_Task_light')
        if hood is None or not active(hood):
            continue
        delta,level,cast = _age(station)
        lamp('Cowl_'+station,B.local(station,-.08,-.079,1.195),
             B.local(station,.007,-.45,.775),(.52,.084),3.68*mult*level,
             2900+delta,(1.,.72+cast,.60),116)


def _rig(scene,existing):
    coll = bpy.data.collections.new('LOOK_Houston')
    scene.collection.children.link(coll)
    def lamp(*args,**kw):
        return _area(coll,*args,**kw)

    # Rear projection lights the trench. Only the actual plot surfaces should
    # appear in the reflections in the monitoring windows and instrument glass.
    for i,power,cct,hue in ((0,22,5700,(.8,1.1,1)),(1,21,6200,(.84,1.03,1)),
                             (4,29,6600,(.72,1.18,1))):
        u = B.SCREEN_U[i]
        lamp('Screen%d'%i, B.wall(u,2.82,-.052),B.wall(u,2.6,-4.2),
             (2.99,2.99),power,cct,hue,spec=False)
    lamp('Grid', (0,-.052,2.82),(0,-5.,2.54),(5.95,2.97),13,7100,(.94,.99,1),
         spec=False)

    # Side troughs rake the woodwork, reflect off the curved side of the
    # headset. One bank has fresh, cooler tubes. Another has yellowed.
    for end,y,power,cct,tint in ((-1,-6.3,60,3830,(1,.714,.55)),
                                (1,-9.4,86,4370,(.68,1.,1.13))):
        lamp('Cove%d'%end,(10.99*end,y,3.817),(4*end,y-.36,1.54),
             (6.2,.16),power,cct,tint,139)
    # Interrupted banks. Keep sources just clear of the two service piers.
    for end, slots in ((-1,(3,5,7)),(1,(1,3,6,8))):
        for slot in slots:
            y = B.FRONT_Y-(slot+.5)*(B.FRONT_Y-B.GLASS_Y)/12.
            dt,lv,cast = _age('sconce%d.%d'%(end,slot))
            tint = (1.,.84+cast,.64) if end<0 else (.71,1+cast,1.19)
            lamp('Wash%d.%d'%(end,slot),(end*11.32,y,3.79),(end*11.59,y,2.69),
                 (1.16,.121),lv*1.97,4100+dt,tint,126)
    lamp('WallReturn', (8.75,-3.6,4.79), (9.7,-2.1,1.56),
         (1.72,.24),9.,4320,(.93,1.,1.),71)
    lamp('Brow',(-.26,-2.95,5.56),(-2.19,.0,4.49),
         (3.11,.29),6.4,3950,(1,.94,.88),105,spec=False)
    lamp('Fascia',(-.41,-2.38,5.60),(-2.22,0.,4.77),
         (1.68,.062),.85,4310,(.72,1.,1.17),143)
    # A lateral shaft from the upper left, across the pinstripes. Its
    # diagonal breaks the symmetry of the bays and clips the standing man.
    lamp('Crosslight',(-10.84,-9.32,3.79),(-3.86,-7.67,1.18),
         (2.40,.28),42.,3890,(1.02,.90,.62),23,2)
    lamp('Backs',(-3.83,-3.69,5.81),(-3.33,-7.45,1.28),
         (3.75,.32),47.,4360,(.46,.92,1.34),34,2)
    # Light returned by the observation glass, clipping the tops of the chairs.
    lamp('GlassReturn',(.32,-16.84,4.52),(0,-9.89,1.1),
         (12.8,2.33),85.,4320,(.84,.98,1.03),142,spec=False)
    lamp('SillBounce',(0,-21.58,5.17),(-1,-18.4,2.14),
         (8.6,.51),20.,3560,(1.,.87,.82),109)
    lamp('Landing',(-.6,-26.20,7.14),(0.,-18.,3.),
         (13.13,1.43),80.,4140,(.68,.95,1.13),127)
    # Recently replaced tubes rake the tops and shoulders in the rear ranks.
    lamp('StripRear',(-1.5,-10.48,6.59),(2.,-14.14,1.48),
         (3.43,.23),30.,4370,(.60,.97,1.20),44)
    lamp('StripSouth',(7.28,-7.04,6.42),(5.77,-10.65,1.36),
         (3.14,.31),20.,4280,(.56,.97,1.24),46)
    _desk_pools(lamp,existing)

    # The small unmasked end of a writing lamp grazes the graphite point.
    lamp('Pencil', B.cue(.145,.301,.248), B.cue(.036,.059,.014),
         (.057,.010),.0086,2920,(1.,.80,.66),16)
    # A shadow-only flag, as on a set, to keep the bright ceiling strips
    # off the insert. The low lights on the pencil and cap pass below it.
    flag = bpy.data.meshes.new('LOOK_Cutter')
    corners = [B.cue(x,y,.301) for x,y in
               ((-1.04,-.216),(-.39,-.157),(.28,-.349),(.34,.392),(-1.01,.408))]
    flag.from_pydata(corners,[],[tuple(range(len(corners)))])
    cut = bpy.data.objects.new('LOOK_Cutter',flag)
    coll.objects.link(cut)
    cut.visible_camera = cut.visible_diffuse = cut.visible_glossy = False
    cut.visible_transmission = cut.visible_volume_scatter = False
    cut.display_type = 'WIRE'
    # The low end of a task light, slit from under the projecting lip.
    lamp('Filament', B.cue(-.55,.18,.14),B.cue(.04,-.004,.034),
         (.143,.017),.16,2700,(1,.68,.48),50)
    lamp('SecondTube', B.cue(.015,.318,.215),B.cue(-.027,-.04,.038),
         (.25,.141),.010,7680,(.68,1.14,1.),141)


def _finish(sc):
    sc.render.compositor_device = 'CPU'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = EXPOSURE
    if AIR:
        # Single-scattering approximation for the faint veil in the gallery.
        # Use coverage-sampled distance, never the hard silhouette of a Z pass.
        sc.view_layers[0].use_pass_mist = True
        mist = sc.world.mist_settings
        mist.start, mist.depth, mist.falloff = 2.,34.,'LINEAR'
        nt,out,src = filmlook._tree(sc)
        rl = next(n for n in nt.nodes if n.type == 'R_LAYERS')
        fac = filmlook._math(nt,'LOOK_FlightPath','MULTIPLY',rl.outputs['Mist'],AIR,
                             x=0,y=-420)
        veil = filmlook._new(nt,'MixRGB','LOOK_Air',220)
        veil.inputs[2].default_value = (.031,.05,.080,1)
        nt.links.new(fac,veil.inputs[0])
        nt.links.new(src,veil.inputs[1])
        nt.links.new(veil.outputs[0],out.inputs[0])
        out.location.x = 480
    if LENS:
        filmlook.grade(sc, saturation=1.04, look=None)
        # Veiling glare in the cover glass and lens from the brightest whites.
        nt,out,src = filmlook._tree(sc)
        n = filmlook._new(nt,'Glare','LOOK_Diffusion',out.location.x)
        n.glare_type = 'BLOOM'
        n.quality = 'HIGH'
        n.inputs['Threshold'].default_value = .28
        n.inputs['Smoothness'].default_value = .38
        n.inputs['Strength'].default_value = .195
        n.inputs['Size'].default_value = .68
        nt.links.new(src,n.inputs[0])
        nt.links.new(n.outputs[0],out.inputs[0])
        out.location.x += 215
        filmlook.lens(sc,grain=.032,grain_size=1.4,chroma=.24,
                      chromatic=.0024,distortion=-.0035,halation=.148,vignette=.30)


def apply():
    sc = bpy.context.scene
    sc.world = bpy.data.worlds.new('LOOK_Sealed')
    sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0
    sc.world.color = (0.,0.,0.)
    c = sc.cycles
    # Keep the assembler's sampling budget while taking the kit's denoising,
    # light tree, adaptive sampling and caustics settings.
    samples = c.samples
    filmlook.quality(sc,'medium')
    c.samples = samples
    # Normals from the layers behind the smoked cover can leave a stippled
    # patch in the fluorescent reflection. Albedo guides keep the masks clean.
    c.denoising_input_passes = 'RGB_ALBEDO'
    c.max_bounces,c.diffuse_bounces,c.glossy_bounces,c.transmission_bounces = 7,2,4,6
    c.sample_clamp_direct,c.sample_clamp_indirect = 34.,4.5
    filmlook.motion_blur(sc)
    existing = _practicals(sc)
    _emissive()
    _rig(sc,existing)
    _finish(sc)
