"""Eagle and Columbia, F. Small responses of the flight hardware.

These are elastic and thermal *estimates*, measured in metres. No motors
are turning loose in free fall. Keep all four gear downlocks pinned.

build.py sets the epoch after this layer. Read its requested cut now, so
the pressure release and valve transients cannot recur at the same local
frame number in a different cut. All output is ordinary Blender animation.
"""
import math
from math import sin, cos, exp, tau, pi
import sys

import bpy
import numpy as np
from mathutils import Vector as V, Quaternion
import base


def _cut():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for i, arg in enumerate(args[:-1]):
        if arg == '--shot':
            return args[i+1].upper()
    # No specific release or thruster load in a generic set build.
    return None


def _parts(name):
    c = bpy.data.collections.get(name)
    return tuple(c.objects) if c else ()


def _free(o):
    return (o and not o.animation_data and not o.constraints and
            not any(m.type=='NODES' for m in o.modifiers) and
            o.data and not o.data.animation_data and
            not getattr(o.data, 'shape_keys', None) and not o.hide_render)


def _mesh(o):
    return o.type == 'MESH' and _free(o) and o.data.users == 1


def _points(o):
    co = np.empty(3*len(o.data.vertices), dtype='f')
    o.data.vertices.foreach_get('co', co)
    return co.reshape(-1, 3).astype(float)


def _ease(x):
    u = np.clip(x, 0., 1.)
    return u*u*(3.-2.*u)


def _samples(func, step=2, start=0, end=218):
    return [(f, func(f)) for f in sorted({-1, 218, *range(start, end+1, step)})]


def _linear(data, name):
    if data.animation_data and data.animation_data.action:
        act = data.animation_data.action
        act.name = name
        for curve in act.fcurves:
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'


def _shape(o, co, *modes):
    """Small deflections. All nodes on a fastening line keep their rest coordinates."""
    modes = [(name, delta, keys) for name, delta, keys in modes
             if delta.shape == co.shape and np.isfinite(delta).all()
             and 1.e-6 < np.max(abs(delta)) < .02 and keys]
    if not modes:
        return 0
    o.shape_key_add(name='Basis', from_mix=False)
    for name, delta, keys in modes:
        k = o.shape_key_add(name=name, from_mix=False)
        k.data.foreach_set('co', np.ascontiguousarray(co+delta, dtype='f').ravel())
        k.slider_min = -2.
        k.slider_max = 2.
        for f, w in keys:
            k.value = float(w)
            k.keyframe_insert('value', frame=f)
    o.data.shape_keys.name = o.name+' skin'
    _linear(o.data.shape_keys, o.name+' response')
    return 1


def _after(f):
    return max(0., (f-base.RELEASE)/base.FPS)


def _whips(sid):
    """Common root deflection per aerial at the insulating boot. The two
    pearl tips exposed in the crack have very different effective masses.
    Keep the cage, return wires and terminations exactly in register.
    """
    if sid != 'S1':
        return 0
    roof = _parts('ROOF')
    count = 0
    for omni in (True, False):
        prefixes = (('ROOF_Omni stem', 'ROOF_Omni loop', 'ROOF_Omni wire',
                     'ROOF_Omni tip', 'ROOF_F.Cone lashings ', 'ROOF_F.Omni head ')
                    if omni else
                    ('ROOF_VHF crossed rod', 'ROOF_Aerial tip', 'ROOF_VHF boom',
                     'ROOF_F.VHF tails ', 'ROOF_F.VHF fittings '))
        for sign in (-1, 1):
            group = [o for o in roof if o.name.startswith(prefixes) and o.parent
                     and o.parent.name == 'BASE_Ascent' and
                     sum(p[0] for p in o.bound_box)*sign > 0]
            if len(group) < (11 if omni else 9):
                continue
            if any(not any(o.name.startswith(prefix) for o in group) for prefix in prefixes):
                continue
            if any(not _free(o) or not o.matrix_basis.is_identity
                   or o.rotation_mode != 'XYZ' for o in group):
                continue
            if omni:
                foot = V((sign*.68,.93,5.936))
                ray = V((sign*1.685,1.241,6.595))-foot
                station = .248
                freq, decay = 2.16+.075*sign, 1.56
            else:
                foot = V((sign*.85,.71,5.844))
                ray = V((sign*.68,0,.73)).normalized()*.656
                station = .398
                freq, decay = 3.81-.187*sign, .87
            axis = ray.cross(base.Z).normalized()
            pivot = foot+ray.normalized()*station
            # v(t=0) is the transverse component of the separation step.
            kick = base.KICK*.57*axis.cross(ray.normalized()).z
            amp = kick/(tau*freq*(ray.length-station))
            motion = []
            for f in range(base.RELEASE, 219):
                t = _after(f)
                q = Quaternion(axis, amp*sin(tau*freq*t)*exp(-t/decay))
                motion.append((f, q.to_euler(), pivot-q@pivot))
            for o in group:
                for f, rot, move in motion:
                    o.location = move
                    o.rotation_euler = rot
                    o.keyframe_insert('location', frame=f)
                    o.keyframe_insert('rotation_euler', frame=f)
                _linear(o, o.name+' spring')
                count += 1
    return count


def _release(sid):
    """One fast response of thin sheet metal. The foil turned over the
    nose has a little more play than the rolled metal on the other ship.
    Both of these skins are behind the contact planes.
    """
    if sid != 'S1':
        return 0
    count = 0
    for o in _parts('SEAL'):
        copper = o.type == 'MESH' and o.name.startswith('SEAL_CSM_Tunnel seal') and any(
            m and 'Copper witness' in m.name for m in o.data.materials)
        if not (copper or o.name == 'SEAL_LM_Tunnel sleeve') or not _mesh(o):
            continue
        co = _points(o)
        x,y,z = co.T
        r = np.hypot(x,y)
        if r.min() < .47 or z.max() > -.06:
            continue
        a = np.arctan2(y,x)
        radial = np.array([x/r,y/r,0*z]).T
        if copper:
            # Bonded along both edges. The rolled-over overlap and the
            # metal behind it see exactly the same displacement field.
            release = _ease((z+.1085)/.005)*_ease((-.0947-z)/.005)
            dr = .000475*release*(.58+.34*np.sin(51*a+245*z)+.27*np.cos(99*a-166*z))
            def recover(f):
                t = _after(f)
                return (1-exp(-8*t))*(.45+.55*exp(-t/2.7)) + .34*exp(-t/.37)*sin(26*t)
            keys = _samples(recover,1,base.RELEASE)
        else:
            # Leave a margin at the four bolt feet and both rivet lines.
            free = _ease((z+.197)/.032)*_ease((-.094-z)/.029)
            for phi in (math.radians(30),math.radians(-126.5)):
                free *= _ease((np.abs(np.sin(2*(a-phi)))-.27)/.155)
            # The bonding strap has its own response. Leave a seat
            # around its two lugs even if their stations are revised.
            for lug in _parts('SEAL'):
                if (lug.name.startswith('SEAL_LM_Bond terminals') and
                        lug.type=='MESH' and lug.parent==o.parent):
                    pin = _points(lug)
                    dist = np.maximum(np.maximum(pin.min(axis=0)-co,co-pin.max(axis=0)),0.)
                    free *= _ease((np.linalg.norm(dist,axis=1)-.008)/.024)
            dr = .00091*free*(.50+.40*np.sin(25*a+65*z)+.24*np.cos(48*a-34*z))
            def unload(f):
                t = _after(f)
                return .72*(1-exp(-t*6)) + .53*sin(22*t)*exp(-t/.43)
            keys = _samples(unload,1,base.RELEASE)
        count += _shape(o,co,('Release', radial*dr[:,None], keys))
    return count


def _laminate(sid):
    """The free strips just aft of the ferrule take up some pre-load on
    separation. Fit the bend around the actual overlaid patches. The same
    displacement function on both sides of every lap preserves its edge.
    """
    if sid != 'S1':
        return 0
    from mathutils.kdtree import KDTree
    cone = _parts('CONE')
    strips = [o for o in cone if o.name.startswith('CONE_Kapton strips') and _mesh(o)
              and o.parent and o.parent.name=='BASE_CM' and o.matrix_basis.is_identity
              and o.data.attributes.get('CONE_tension') and o.bound_box[6][2] > 6.8
              and o.bound_box[0][2] > 6.25]
    if len(strips) != 1:
        return 0
    o = strips[0]
    co = _points(o)
    x,y,z = co.T
    r = np.hypot(x,y)
    if r.min()<.48 or r.max()>1.0:
        return 0
    a = np.arctan2(x,-y)
    d = z.max()-z
    free = _ease((d-.040)/.034)*_ease((.245-d)/.09)
    # Don't pull against the burnished retape, keeper, or splice ends.
    others = [obj for obj in cone if obj is not o and obj.type=='MESH'
              and obj.parent==o.parent and obj.matrix_basis.is_identity
              and obj.bound_box[6][2] > z.max()-.30]
    if not others:
        return 0
    verts = np.vstack([_points(obj) for obj in others])
    tree = KDTree(len(verts))
    for j,p in enumerate(verts):
        tree.insert(p,j)
    tree.balance()
    idx = np.flatnonzero(free>.0001)
    unique, rev = np.unique(co[idx],axis=0,return_inverse=True)
    gap = np.array([tree.find(v)[2] for v in unique])
    free[idx] *= _ease((gap[rev]-.019)/.026)
    pressure = np.empty(len(co),dtype='f')
    o.data.attributes['CONE_tension'].data.foreach_get('value',pressure)
    # Independent face corners carry different grain UVs. Use the most
    # tightly pressed side at all coincident points to keep the film shut.
    pmax = np.zeros(len(unique))
    np.maximum.at(pmax,rev,pressure[idx])
    free[idx] *= np.clip(1.07-.65*pmax[rev],.15,1.)
    radial = np.stack([x/r,y/r,z*0],axis=1)
    # A slightly oblique ridge in some lengths of tape. Use only one
    # change of set, with a different delay in the neighboring widths.
    depth = .00042*free*(.62+.29*np.cos(104*a+22*d+.8*np.sin(9*a))
                           +.17*np.sin(159*a-39*d))
    early = .49+.48*np.sin(12*a+6.3*d)
    def response(f):
        t = _after(f)
        return (1-exp(-11*t))*(.35+.61*exp(-t/2.8))+.18*sin(19.3*t)*exp(-t/.34)
    def delayed(f):
        t = _after(f)
        return (1-exp(-4.5*t))**2*(.33+.8*exp(-t/3.2))
    return _shape(o,co,('Fold relief',radial*(depth*early)[:,None],
                        _samples(response,1,base.RELEASE)),
                   ('Film recovery',radial*(depth*(1.-early))[:,None],
                        _samples(delayed,1,base.RELEASE)))


def _guard_response(sid):
    """A pulse loads the thin wall between the guard channels. The loose
    outer backing settles more slowly. Keep both faces on the same mode.
    """
    if sid != 'S2':
        return 0
    count = 0
    for o in _parts('JETS'):
        if not (o.name.startswith('JETS_Plume guard') and _mesh(o)
                and o.parent and o.parent.name.startswith('JETS_Deflector')):
            continue
        co = _points(o)
        x,y,z = co.T
        if z.max()<.8 or z.min()<-.1 or x.max()>.4:
            continue
        p = o.parent.location
        i = min(range(4),key=lambda j:(p.xy-V(base.QUADS[j]).xy).length)
        # Read the regular row length of the two independently sampled
        # surfaces. Exclude the four clamped edges by their grid address.
        nvtx = len(co)
        cols = next((k for k in range(14, min(145,nvtx//8))
                     if nvtx%k == 0 and (k-1)*(nvtx//k-1)==len(o.data.polygons)
                     and abs(y[k-1]-y[0])>.58), 0)
        if not cols:
            continue
        j,k = np.divmod(np.arange(nvtx),cols)
        u = 2*k/(cols-1)-1
        v = j/(nvtx//cols-1)
        # Leave the rivet pitch and the 24 mm channel lips rigid too.
        height = z.max()-z.min()
        arc = .41*(.282+height*(1-v)*.718)
        rim = (_ease(((1-np.abs(u))*arc-.027)/(.40*arc))*
               _ease((v-.027)/.27)*_ease((.97-v)/.30))
        load = rim*np.exp(-.8*u*u-4.4*(v-.655)**2)
        # Normal of the generator has a small upward component.
        n = np.stack([np.ones_like(u)*.982,.31*u,.175+.05*u*u],axis=1)
        def step(t):
            if t<=0.:
                return 0.
            return 1-exp(-t*11.8)*(cos((21.1+i)*t)+.50*sin((21.1+i)*t))
        def response(f):
            return sum((step((f-a+.34)/base.FPS)-step((f-b-.32)/base.FPS))*w
                       for (a,b),w in zip(base.CHECK,(1.,.974,.87)))
        modes = [('Check pressure', n*(.0058*load[:,None]), _samples(response,1,12,110))]
        if nvtx//cols > 20:
            def relax(f):
                def heat(t):
                    return (1-exp(-12*t))*exp(-1.3*t)
                return sum(heat(max(0.,(f-a)/base.FPS)) for a,b in base.CHECK)
            ripple = rim*np.cos(14.3*v+5*u+i*1.23)*(.56+.39*np.cos(10.6*u-2*v))
            modes.append(('Outer facing', n*(.0025*ripple[:,None]), _samples(relax,1,14)))
            if i == 0:
                # One rolled crease across the near silver facing goes
                # taut. Give the slack a shallow camber, never a flat mirror.
                dz = z-.562
                strip = _ease((.048-np.abs(dz+.021*y))/.026)*_ease((.155-np.abs(y))/.069)
                crown = .223+.315*dz-.007*y-.52*y*y+.0007*np.sin(35*y+48*dz)
                pull = np.clip(crown-x,-.005,.0094)*strip
                modes.append(('Cross crimp', np.stack([pull,0*y,0*z],axis=1),
                              _samples(response,1,12,110)))
        count += _shape(o,co,*modes)
    return count


def _jackets(sid):
    """The struts and probes are rigid. Between the hoops, the unsupported
    outer film changes crown slightly as the Sun moves around the outriggers.
    Bind the doubled seams to the same displacement field as the jacket.
    """
    if sid == 'S1':
        return 0
    count = 0
    for i, name in enumerate(base.LEGS):
        leg = bpy.data.objects.get('LEGS_'+name+' primary')
        if not leg:
            continue
        group = [o for o in leg.children if o.name.startswith(('LEGS_Thermal sleeve',
                                                               'LEGS_Amber sleeve'))]
        if not group or not all(_mesh(o) for o in group):
            continue
        fixed = [o for o in leg.children if o.name.startswith(('LEGS_Leg tape',
                                             'LEGS_Strut gold line')) and o.type=='MESH']
        if len(fixed)<6:
            continue
        # Measurements in the piston frame. No displacement under a
        # single winding of tape. Include the overlap in the pinned band.
        belts = [tuple(np.percentile(_points(o)[:,2],[0,100])) for o in fixed]
        spans = []
        for o in group:
            if not o.name.startswith('LEGS_Thermal sleeve'):
                continue
            z = _points(o)[:,2]
            if np.ptp(z) > .38:
                spans.append((z.min()+.019,z.max()-.019))
        if not spans:
            continue
        phase = .71+2.25*i
        # Drive the two small folds from the real direction of the Sun
        # in the lander frame. Bias the angle slightly into the past for
        # heat uptake. The cast shadows of hardware travel over each sleeve
        # at a different rate as viewed in the plane of its wrinkles.
        def incidence(f):
            shot = sid if sid in base.FRAMES else 'S3'
            delay = (11.,7.,15.,9.)[i]
            q = base.pose(shot,f-delay)[1]
            v = q.inverted() @ V(base.SUN_DIR)
            return math.atan2(v.y,v.x)
        density = (15,18,12,21)[i]
        def takeup(f):
            a = incidence(f)
            return .72*sin(density*a+phase)+.28*sin(8*a-1.23*i+.47)
        def fold(f):
            a = incidence(f)
            return .77*cos(density*a+phase)+.23*sin(9*a-.27*i)
        def settle(f):
            # Two creases have particularly deep slack. As nearby
            # structure uncovers them, a narrow strip takes up tension.
            a = incidence(f)
            angles = (-120.7,-74.2) if i==1 else (-116.,-71.)
            width = .051 if i==1 else .071
            return .575+.385*sum(exp(-((a-math.radians(s))/width)**2) for s in angles)
        first = _samples(takeup,4)
        second = _samples(fold,4)
        tension = _samples(settle,3)
        for o in group:
            co = _points(o)
            x,y,z = co.T
            if np.ptp(z)<.38:
                continue
            r = np.hypot(x,y)
            if r.min()<.041 or r.max()>.15:
                continue
            a = np.arctan2(y,x)
            free = np.zeros_like(z)
            for lo,hi in spans:
                free += _ease(np.minimum(z-lo,hi-z)/.034)
            for lo,hi in belts:
                free *= _ease((np.maximum(lo-z,z-hi)-.004)/.031)
            dr = .00215*free*(.74+.26*np.cos(9*z+phase))
            rhat = np.array([x/r,y/r,0*z]).T
            blade = 6*a + 17.5*z + phase + .39*np.cos(4*a-12*z)
            flute = 4*a - 21*z - phase*.83
            h = dr*(.69*np.sin(blade)+.31*np.cos(flute))
            w = dr*(.61*np.cos(blade)-.39*np.sin(2*a+11*z+phase))
            modes = [
                ('Long fold', rhat*h[:,None], first),
                ('Cross fold',rhat*w[:,None], second)]
            # One rolled gather just above the outer tape on two of
            # the boots. At maximum extension a small facet takes the Sun.
            # The lap receives the same radial change as the film.
            if i in (1,3):
                angle, tilt, level = {1:(2.85,.31,-2.437),
                                      3:(-.038,.138,-2.437)}[i]
                da = (a-angle+pi)%tau-pi
                dz = z-level
                across = .106*da
                patch = free*_ease((.74-np.abs(da))/.4)*_ease((.064-np.abs(dz+.17*across))/.033)
                target = (.106-tilt*dz-.38*across**2)/np.maximum(.62,np.cos(da))
                bend = np.clip(target-r,-.0045,.008)*patch
                modes.append(('Tension', rhat*bend[:,None],tension))
            count += _shape(o,co,*modes)
    return count


def _turnback(sid):
    """One free return of silver tape, entirely on the cabin side of the
    CM/SM step. It closes on the seal, within its metal rim. A few tenths
    of a millimetre of take-up changes which part catches direct sunlight.
    """
    seam = bpy.data.objects.get('CONE_CM separation seam')
    film = bpy.data.materials.get('CONE_F.Burnished chamfer')
    if (not seam or not film or not _mesh(seam) or not seam.parent or
        seam.parent.name != 'BASE_CM' or not seam.matrix_basis.is_identity or
        bpy.data.objects.get('CONE_F.Foil turnback')):
        return 0
    r0, z0 = base.CM_RADIUS, base.SM_Z[-1]
    co = _points(seam)
    if (abs(np.max(np.hypot(*co.T[:2]))-r0-.022)>.0003 or
            abs(co[:,2].max()-z0-.011)>.0003):
        return 0
    # Meridian profile in mm. Both ends turn down into the shoulder.
    profile = [(12.,.7),(15.8,1.4),(16.4,2.9),(16.,4.6),(15.,6.1)]
    profile += [(14.-j,6.51+.304*j-.0011*(j-7.5)**2) for j in range(18)]
    profile += [(-4.5,11.2),(-5.5,9.3),(-6.5,5.)]
    cols = len(profile)
    verts, delta, faces = [],[],[]
    for i in range(49):
        t = i/24.-1.
        a = .644+.055*t
        e = float(_ease((1.-abs(t))/.13))
        for j,(x,h) in enumerate(profile):
            # Take care of the narrow returns on both sides too.
            radius = r0+.001*(x-(1-e)*2.1)
            theta = a+.000071*(h-5.)
            p = float(_ease((j-3)/3)*_ease((cols-j-2)/3))*e
            z = z0 + .001*(h - (1.-e)*1.97 + p*(
                    .12*sin(9*t-.11*x)+.031*cos(35*t+.37*x)+.43*t))
            verts.append((radius*cos(theta),radius*sin(theta),z))
            delta.append((0.,0.,p*.00039*sin(.23*(x-5)+1.4*t)))
            if i*j:
                k = i*cols+j
                faces.append((k-cols-1,k-1,k,k-cols))
    mesh = bpy.data.meshes.new('CONE_F.Foil turnback')
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(film)
    mesh.update()
    ob = bpy.data.objects.new(mesh.name,mesh)
    seam.users_collection[0].objects.link(ob)
    ob.parent = seam.parent
    def draw(f):
        # Long thermal relaxation about the turning point in insolation.
        return .80*math.tanh((f-58.)/45.) if sid=='S4' else .2*math.tanh((f+14.)/64.)
    return _shape(ob,np.array(verts),('Fold tension',np.array(delta),_samples(draw,4)))


def apply():
    """Make the set that is in the scene move."""
    sid = _cut()
    for label, job in (('Aerial recoil', _whips), ('Release skins', _release),
                       ('Nose laminate', _laminate), ('Deflector skins', _guard_response),
                       ('Insulated struts', _jackets),
                       ('CM return', _turnback)):
        try:
            n = job(sid)
            print('MOTION', label, n, 'objects')
        except Exception as err:
            print('MOTION', label, 0, 'objects, skipped', str(err))
