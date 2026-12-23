"""Nose to nose | elastic response and inertial drift, metres and seconds.

Registered at assembly. The only state carried into a render is ordinary
keyed transforms and relative shapes. No additional light sources.
"""
from math import sin, cos, exp, pi, radians
from mathutils import Vector as V, Quaternion as Q
import bpy
import base
import shared

END = 217

# A normal farm build selects one cut. For assembly previews the lead may
# instead call setup_shot several times on exactly the same scene.
# Only restore actions, parents and data made by this module.
_restore = []


def _reset():
    while _restore:
        fn = _restore.pop()
        try:
            fn()
        except (ReferenceError, RuntimeError):
            pass


def _remember_delta(ob):
    loc, rot = ob.delta_location.copy(), ob.delta_rotation_euler.copy()
    def reset():
        if ob.animation_data:
            a = ob.animation_data.action
            if not a or not a.name.startswith('MOTION_'):
                return
            ob.animation_data_clear()
        ob.delta_location = loc
        ob.delta_rotation_euler = rot
    _restore.append(reset)


def _parts(region, token):
    col = bpy.data.collections.get(region)
    if col and not bpy.data.collections.get("PROXY_"+region):
        for ob in sorted(col.objects, key=lambda ob: ob.name):
            if token in ob.name and not ob.hide_render:
                yield ob


def _free(ob,mesh=True):
    if ob is None or ob.animation_data or ob.constraints or ob.library:
        return False
    if mesh and ob.type == 'MESH':
        d = ob.data
        if d.shape_keys or d.animation_data or d.users != 1 or d.library:
            return False
    return True


def _curve(ob, title):
    base.linear(ob)
    if ob.animation_data and ob.animation_data.action:
        ob.animation_data.action.name = "MOTION_" + title


def _hinge(sid):
    """Centre the terminal steering correction at the universal joint.
    The fixed socket, which sits in the stage receiver, stays on its seat.
    Gas, jacket and exit all share the existing engine axis.
    """
    jet = next((o for o in _parts("JET", "J2.1") if o.type == 'EMPTY'
                and o.name.endswith("_J2.1")), None)
    if not _free(jet) or jet.rotation_mode != 'XYZ' or jet.rotation_euler.to_matrix().to_quaternion().angle > 1e-5:
        return 0
    _remember_delta(jet)
    pivot = V((0, 0, 70.135 - base.J2))
    # These upper pieces share the stack datum. Keep their exact rest
    # coordinates instead of carrying them along with the nozzle.
    still = [o for o in jet.children if o.name.startswith('JET_Head.')
             and o.name.split('.')[1] in ('Gimbal block', 'Bearing foot', 'Retainer',
               'Socket', 'Socket case', 'Keeper') and _free(o,mesh=False)]
    if still:
        stand = bpy.data.objects.new('MOTION_Thrust bearing', None)
        base.collection('JET').objects.link(stand)
        stand.parent = jet.parent
        stand.matrix_parent_inverse = jet.matrix_parent_inverse
        stand.matrix_basis = jet.matrix_basis
        def restore_seat():
            for o in still:
                if o.parent == stand:
                    o.parent = jet
            bpy.data.objects.remove(stand,do_unlink=True)
        _restore.append(restore_seat)
        for o in still:
            o.parent = stand
    for f in (*range(-1, 83), END):
        t = (f-base.CUTOFF) / base.FPS
        # Sub-degree trim, then a small underdamped mechanical unload.
        live = 1-base.ease((t+.018)/.20)
        u = max(0., t-.015)
        x = live*(.38-.73*base.ease((t+1.89)/1.96)
                  +.024*sin(26*t+.71)+.013*cos(42*t))
        y = live*(-.46+.68*base.ease((t+1.52)/1.96)
                  +.021*sin(33*t+1.8)+.019*sin(47*t))
        x -= .156*sin(23*u)*exp(-5.4*u)
        y += .081*sin(31*u)*exp(-5.9*u)
        jet.delta_rotation_euler = (radians(x),radians(y),0.)
        jet.delta_location = pivot - jet.delta_rotation_euler.to_matrix() @ pivot
        for path in ('delta_rotation_euler','delta_location'):
            jet.keyframe_insert(path,frame=f)
    _curve(jet, "J-2 trim and ringdown")
    return 1


def _mast(sid):
    """The light is off. Its long standoff is sprung at the shoe."""
    mast = next((o for o in _parts('MIRROR','CSM.EVA light')
                 if o.type == 'EMPTY'), None)
    if not _free(mast) or mast.rotation_mode != 'XYZ':
        return 0
    _remember_delta(mast)
    impulses = {
        'S2': ((base.SEPARATE,.56),(base.RCS_OFF,-.24)),
        'S3': ((48.,-.285),(53.3,.215)),
    }
    for f in (*range(-1, 124), END):
        a = b = 0.
        for start,amount in impulses[sid]:
            t = max(0., (f-start-.35)/base.FPS)
            a += amount*exp(-2.25*t)*sin(15.3*t)
            b += amount*exp(-2.78*t)*sin(19.8*t)
        mast.delta_rotation_euler=(radians(a),radians(.47*b),radians(-.69*a))
        mast.keyframe_insert('delta_rotation_euler',frame=f)
    _curve(mast, 'EVA mast')
    return 1


def _shape(ob, displacements, title, values):
    """Only virgin, single-user meshes. Both ends of a span are clamped."""
    if not _free(ob) or ob.type != 'MESH':
        return 0
    if not displacements:
        return 0
    ob.shape_key_add(name='Basis',from_mix=False)
    key = ob.shape_key_add(name='MOTION_'+title,from_mix=False)
    def reset():
        keys=ob.data.shape_keys
        if keys and len(keys.key_blocks)==2 and keys.key_blocks[1]==key:
            ob.shape_key_clear()
    _restore.append(reset)
    key.slider_min, key.slider_max = -1.5, 1.5
    for i,d in displacements:
        key.data[i].co += d
    for frame,v in values:
        key.value = v
        key.keyframe_insert('value',frame=frame)
    _curve(key.id_data, title)
    return 1


def _blankets(sid):
    """The centres of the descent stage blankets can oil-can slightly
    between the fixed tapes. Preserve the silhouette and every return.
    An impulse on opening. Much later a residual, slower change in tension
    in the foil about half a minute into the coast away from the stage.
    """
    n = 0
    for j,ob in enumerate(_parts('FOIL', 'Kapton fan')):
        if ob.type != 'MESH' or not _free(ob):
            continue
        points=[]
        for v in ob.data.vertices:
            x,y,z = v.co
            if -2.22 < y < -1.93 and abs(x)<.675 and 1.79<z<2.715:
                a = cos(.5*pi*x/.675)**2 * sin(pi*(z-1.79)/.925)**2
                w = a*(.7*sin(15*x+6*z+j*4.3)+.3*sin(16*z-9*x+j))
                points.append((v.index,V((0,.008*w,0))))
        def response(f):
            if sid == 'S2':
                t=max(0., (f-base.SEPARATE-.5-.18*j)/base.FPS)
                t2=max(0., (f-base.THROW-.2*j)/base.FPS)
                return (sin((11.72+.71*j)*t)*exp(-1.5*t)
                        +.67*sin((9.62+.88*j)*t2)*exp(-1.49*t2))
            t=(f-1)/base.FPS
            return (.35*sin(2.03*j+.38+t*(1.43+.167*j))
                    +.153*cos(3.2*j+2.4*t))*exp(-.16*t)
        n+=_shape(ob,points,'Thermal foil',((f,response(f)) for f in range(-1,END+1,2)))
    return n


def _roof(sid):
    """Very shallow bow between the folded seams, no moving fittings."""
    n=0
    for j,ob in enumerate(_parts('EAGLE','Removable cover')):
        if ob.type!='MESH' or not _free(ob) or len(ob.data.vertices)<1600:
            continue
        # Only the two near facets of the cabin shoulder.
        verts=ob.data.vertices
        y0=min(v.co.y for v in verts)
        y1=max(v.co.y for v in verts)
        if not -.70<y1<0 or not .49<y1-y0<.65 or verts[0].co.x<.69:
            continue
        points=[]
        normal = V((.565,0,.499)).normalized()
        for v in verts:
            u=(v.co.x-.763)/.499
            w=(v.co.y-y0)/(y1-y0)
            if .14<u<.885 and .16<w<.81:
                m=sin(pi*(u-.14)/.745)**2*sin(pi*(w-.16)/.65)**2
                points.append((v.index,normal*(.0016*m*(.84+.28*cos(17*u+9*w)))))
        def response(f):
            t=(f-1)/base.FPS
            return sin(1.93*j-1.1+1.09*t)*.79+.14*cos(2.55*t+.33*j)
        n+=_shape(ob,points,'Roof shield',((f,response(f)) for f in range(-1,END+1,2)))
    return n


def _jumpers(sid):
    n=0
    for j,ob in enumerate(_parts('PANELS','Bonding jumper')):
        if not _free(ob) or ob.type!='MESH' or len(ob.data.vertices)<100:
            continue
        # Twenty-five closed sections. Leave the tails under both
        # crimps, including their retainers, precisely where they are.
        verts = ob.data.vertices
        if not all(1.01 < verts[i].co.z < 1.28 for i in range(100)):
            continue
        points=[]
        for i in range(16,84):
            m=sin(pi*(i//4-3)/18.)**2
            points.append((i,V((.0008,.0061,.0038))*m))
        def response(f):
            t=max(0.,(f-base.SEPARATE)/base.FPS)
            t2=max(0.,(f-base.THROW)/base.FPS)
            return (sin((28.85+1.21*j)*t)*exp(-2.44*t)
                    -.8*sin((26.3+1.71*j)*t2)*exp(-2.34*t2))
        n+=_shape(ob,points,'Bonding strap',((f,response(f)) for f in (*range(-1,121),END)))
    return n


def _kit():
    k=shared._Kit('MOTION_Foil')
    k.collection=base.collection('LIFE')
    return k


def _strip(k, name, length, width, bias, depth=.18):
    """Torn backing of a lengthwise seal. A tight return along one
    edge, diagonal kink, small notches and a dark adhesive reverse.
    """
    import random
    rng=random.Random(7941+bias)
    foil=k.mat('Rolled aluminium','BDC4C5',.68,.43)
    side=k.mat('Peeled backing','8A816C',.36,.53)
    rolled=k.mat('Turned selvage','D9D4C9',.42,.38)
    rows=[(-.5,.28),(-.477,.77),(-.405,1.),(-.19,.89),
          (-.135,.97),(-.102,.94),(.13,.96),(.32,.87),(.42,.92),(.5,.62)]
    xyz=[]
    for u,w in rows:
        for v in (-.50,-.35,.09,.445,.5):
            x=u+rng.uniform(-.014,.014)
            y=v*w+.06*sin(12*x+bias)+rng.uniform(-.018,.018)
            z=depth*(abs(x+.107+.092*v)-.24-.21*x+.33*abs(x-.32))
            z+=width/length*(.18*(v+.1)*sin(x*5+bias)+.086*(v<-.47)+.046*(v>.45))
            xyz.append(V((length*x,width*y,length*z)))
    # Mass-centre the thin sheet by area. X is the long principal
    # axis so free spin about it has no artificial orbit or precession.
    import numpy as np
    points=np.array([v[:] for v in xyz])
    pieces=[]
    for i in range(len(rows)-1):
        for j in range(4):
            m=5*i+j
            pieces.extend(((m,m+5,m+6),(m,m+6,m+1)))
    tri=points[pieces]
    a,b,c=tri.transpose(1,0,2)
    area=np.linalg.norm(np.cross(b-a,c-a),axis=1)
    q=area/area.sum()
    centre=q@tri.mean(axis=1)
    tri-=centre
    sums=tri.sum(axis=1)
    second=sums.T @ (q[:,None]*sums) + np.einsum('i,ijk,ijl->kl',q,tri,tri)
    axis=np.linalg.eigh(second)[1][:,-1]
    principal=V(axis if axis[0]>0 else -axis)
    align=principal.rotation_difference(V((1,0,0)))
    xyz=[align @ V(p) for p in points-centre]
    n=len(xyz)
    xyz += [p-V((0,0,.000109)) for p in xyz]
    faces=[]
    mat=[]
    for i in range(len(rows)-1):
        for j in range(4):
            a=i*5+j
            face=(a,a+5,a+6,a+1)
            faces.extend([face,tuple(v+n for v in reversed(face))])
            mat.extend((2 if j in (0,3) else 0,1))
    boundary=list(range(0,n,5))+list(range(n-4,n))+list(range(n-6,0,-5))+[3,2,1]
    for a,b in zip(boundary,boundary[1:]+boundary[:1]):
        faces.append((b,a,a+n,b+n))
        mat.append(2)
    ob=k.mesh(name,xyz,faces,foil,None)
    def remove_strip():
        mesh=ob.data
        bpy.data.objects.remove(ob,do_unlink=True)
        if not mesh.users:
            bpy.data.meshes.remove(mesh)
    _restore.append(remove_strip)
    for m in (side,rolled):
        ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',mat)
    return ob


def _coast(ob,p,v,att,spin,offset):
    # Centres of mass move in straight lines. Spin is in body coordinates,
    # principally about the long fold. Use adjacent quaternions for blur.
    p,v=V(p),V(v)
    for f in (-1,END):
        t = offset + (f-1)/base.FPS
        base.keypose(ob,f,p+t*v)
    for f in range(-1,END+1,2):
        t = offset + (f-1)/base.FPS
        base.keypose(ob, f, rot=att @ Q((1,0,0),spin*t))
    _curve(ob,'Coast')


def _shadow(sid):
    """One narrow shred well sunward of the vehicles. The close views
    see only its penumbra. The clock runs across the eleven-second cut.
    """
    if not any(_parts('DROGUE','Dock rim')) or not any(_parts('LIFE','Crossing' if sid=='S4' else 'Sliver')):
        return 0
    k=_kit()
    strip=_strip(k,'Ribbon beyond roof',.115,.021,3,.21)
    sun=V(base.SUN_DIR)
    p=V((.335,-.405,-.089))+3.65*sun
    v=V((-.029,.004,.021))
    # Broadside to the beam over the first few turns, narrowing as
    # the sliver of daylight vanishes. No visibility or opacity keys.
    turn=sun.to_track_quat('Z','Y') @ base.rz(33) @ Q((1,0,0),-.75)
    offset=(-15.9 if sid=='S4' else -2.0)
    _coast(strip,p,v,turn,.409,offset)
    return 1


def _parting(sid):
    """A few longer remnants from the two nearest cut edges. Release
    lengthwise along the joint, then continue on the separation impulse.
    These are backing strips, considerably duller than the shell paint.
    """
    if not any(_parts('PANELS','SLA panel')) or not any(_parts('LIFE','Sheared tab')):
        return 0
    k=_kit()
    start=base.SEPARATE
    for i,(az,h,speed,dz,skew,l,w,spin) in enumerate([
        (-45,4.76,1.64,.36,2.4,.118,.032,3.73),
        (-45,4.61,1.32,.24,-2.9,.074,.027,-2.19),
        (45,2.28,1.28,-.37,4.35,.096,.034,-3.08)]):
        r=base.R_STAGE+(base.R_SM-base.R_STAGE)*h/(base.SM-base.HINGE)
        p=base.polar(r+.032,az,base.HINGE-base.ZERO+h)
        v=base.polar(speed,az+skew,dz)
        ob=_strip(k,'Split heat seal',l,w,i+16,.21)
        # The roll axis follows the 1:4.8 slope of the adapter seam.
        att=base.rz(az) @ base.ry(-101.75)
        _coast(ob,p,v,att,spin,(1-start)/base.FPS)
        for f,b in ((start-1,True),(start,False)):
            ob.hide_render=b
            ob.keyframe_insert('hide_render',frame=f)
    return 3


def _turn(sid):
    """Two scales of seam material, seen in depth around the open stage.
    One curl nearer Columbia, a loose pair over the roof."""
    if not any(_parts('LIFE','Distant')):
        return 0
    k=_kit()
    paths=[
        ((-.627,-3.683,27.792),(-.021,-.018,.259),.074,.026,1.08,1.45),
        ((.543,-4.484,29.474),(.014,-.025,.274),.043,.022,2.71,.23),
        ((-3.75,-3.05,9.60),(-.033,-.012,.079),.067,.042,.91,2.8),
        ((-3.11,-2.76,9.92),(-.029,-.011,.084),.04,.023,1.81,2.31),
        ((1.,1.32,6.53),(.004,.007,.059),.061,.023,1.73,1.85)]
    for i,(p,v,l,w,s,phase) in enumerate(paths):
        ob=_strip(k,'Loose seam',l,w,11+i,.30)
        att=V(base.SUN_DIR).to_track_quat('Z','Y') @ base.rz(48+43*i)
        _coast(ob,p,v,att @ Q((1,0,0),-s*phase),s,0.)
    return len(paths)


def _shed(sid):
    """A pair of light insulating curls out of the four-point release.
    Thirty-one seconds of travel have already elapsed at the head."""
    if not any(_parts('LIFE','Lead curl')):
        return 0
    k=_kit()
    for i,(deg,v,l,w,phase) in enumerate([
        (-90,(.045,-.006,.118),.083,.035,.59),
        (0,(.027,-.012,.136),.065,.028,.19)]):
        origin=base.polar(base.SHOE_R,deg,base.SHOE_Z-base.ZERO+.052)
        p=origin+V(v)*((1-base.EJECT)/base.FPS)
        ob=_strip(k,'Release curl',l,w,29+i,.42)
        att=V(base.SUN_DIR).to_track_quat('Z','Y') @ base.rz(21+87*i)
        _coast(ob,p,v,att @ Q((1,0,0),phase),1.29+.6*i,0.)
    return 2


def apply():
    """Make the set that is in the scene move."""
    _restore.clear()
    @base.on_shot
    def bake(sid):
        _reset()
        kinds=(
            ('gimbal',('S1',),_hinge),
            ('mast',('S2','S3'),_mast),
            ('split backing',('S2',),_parting),
            ('bonding straps',('S2',),_jumpers),
            ('thermal blankets',('S2','S6'),_blankets),
            ('shoulder panels',('S4',),_roof),
            ('shadow',('S4','S5'),_shadow),
            ('turn fragments',('S3',),_turn),
            ('spring release',('S6',),_shed))
        for name,shots,fn in kinds:
            if sid not in shots:
                continue
            try:
                count=fn(sid)
                print('MOTION',sid,name,count)
            except Exception as why:
                print('MOTION',sid,name,'0, skipped',str(why))
