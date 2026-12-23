"""Past the rim. One 36.5 mm lens in Eagle. All keys are shot-local."""
from math import sin, cos, radians

import bpy
from mathutils import Vector, Quaternion
import base
import filmlook


# Frame, eye (m), pan to port, tilt down, roll (degrees).
# Follow just the start of the block's drop. Move across the sight to
# uncover Little West. The short pull back finds the ball and the tapes
# before 58.3, then the lamp directly above them on 58.4.
PATH = (
    (-12,.565,-1.448,5.224, 16.4,35.3, -2.9),
    (  1,.554,-1.477,5.218, 19.8,38.6, -3.6),
    ( 12,.545,-1.504,5.229, 24.4,41.7, -3.9),
    ( 35,.554,-1.463,5.231, 20.5,34.9, -2.9),
    ( 53,.581,-1.445,5.234, 15.4,34.8, -1.8),
    ( 67,.616,-1.417,5.244,  9.2,39.5, -1.4),
    ( 88,.680,-1.410,5.267, -8.55,43.0, -2.2),
    (105,.676,-1.444,5.280, -9.3,45.2, -1.6),
    (113,.660,-1.448,5.282, -9.3,46.4, -1.4),
    (120,.634,-1.395,5.269,-13.6,37.4, -1.8),
    (130,.581,-1.249,5.224,-18.0,14.7, -2.5),
    (138,.557,-1.199,5.208,-17.1, 5.8, -2.8),
    (153,.532,-1.177,5.208,-14.1, 1.1, -2.8),
    (163,.518,-1.177,5.204,-13.3,  .5, -2.6),
    (187,.501,-1.206,5.192,-12.2, -.3, -2.2),
)
# Optical power (1 / focus distance), iris. Use the same deep focus
# convention as S3 until the last rim slips behind the sill.
PULL = ((-12,.18,48),(30,.22,51),(88,.27,64),(110,.29,57),
        (117,.48,43),(127,1.19,25),(140,1.24,16),
        (153,1.29,13),(163,1.32,12),(187,1.37,11))


def follow(keys, frame):
    """Hermite interpolation with tangents in units per frame."""
    i = next(k for k in range(1, len(keys)) if keys[k][0] >= frame)
    a,b,c,d = (keys[j] for j in (max(0,i-2),i-1,i,min(len(keys)-1,i+1)))
    dt = c[0]-b[0]
    u = (frame-b[0])/dt
    def value(j):
        v = (c[j]-a[j])/(c[0]-a[0])
        w = (d[j]-b[j])/(d[0]-b[0])
        return b[j]+(c[j]-b[j])*u*u*(3-2*u)+dt*u*(1-u)*(v*(1-u)-w*u)
    return tuple(value(j) for j in range(1,len(b)))


def damped(keys, frame):
    """Smooth the change of acceleration across each turn of the head."""
    weights = (1, 4, 6, 4, 1)
    poses = (follow(keys, frame+i) for i in range(-2,3))
    return tuple(sum(v*w for v,w in zip(axis,weights))/16. for axis in zip(*poses))


def camera_move(cam):
    data = cam.data
    cam.animation_data_clear()
    data.animation_data_clear()
    cam.rotation_mode='QUATERNION'
    data.lens=36.5
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36
    data.shift_x=data.shift_y=0
    dof=data.dof
    dof.focus_object=None
    dof.aperture_blades=9
    filmlook.dof(cam,'wide',11)
    last=None
    for f in range(-9,186):
        x,y,z,a,b,r=damped(PATH,f)
        a,b,r=map(radians,(a,b,r))
        sight=Vector((sin(a)*cos(b),-cos(a)*cos(b),-sin(b)))
        q=sight.to_track_quat('-Z','Y') @ Quaternion((0.,0.,1.),r)
        if last is not None and last.dot(q)<0:
            q.negate()
        last=q
        cam.location=x,y,z
        cam.rotation_quaternion=q
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_quaternion',frame=f)
        power,iris=damped(PULL,f)
        dof.focus_distance=1/power
        dof.aperture_fstop=iris
        dof.keyframe_insert('focus_distance',frame=f)
        dof.keyframe_insert('aperture_fstop',frame=f)
    base.linear(cam)
    base.linear(data)


def area(sc,name,position,aim,w,h,rgb,watts,spread):
    name='S5_'+name
    light=bpy.data.lights.new(name,'AREA')
    ob=bpy.data.objects.new(name,light)
    sc.collection.objects.link(ob)
    ob.location=position
    ob.rotation_euler=(Vector(aim)-Vector(position)).to_track_quat('-Z','Y').to_euler()
    light.shape='RECTANGLE'
    light.size=w
    light.size_y=h
    light.energy=watts
    light.spread=radians(spread)
    light.color=rgb
    light.cycles.max_bounces=1
    return light


def light(sc):
    for name,trim in (('LMP',.58),('Liner',.57),('CDR',.53)):
        lamp=bpy.data.lights.get('LOOK_'+name)
        if lamp:
            lamp.energy*=trim
    # Reflected line of lunar light across the instrument glass.
    area(sc,'Return',(-.21,-1.347,5.186),base.panel_pt(base.P1_RANGE),
         .291,.032,(.56,.77,1.),.0019,62.)
    # A little white return off the pressure suit, up towards the rulings.
    area(sc,'Cuff',(.752,-1.31,4.87),(.522,-1.822,5.067),
         .16,.105,(.88,.925,1.),.074,105.)
    tile=base.panel_pt(base.QUANTITY_TILE)
    if bpy.data.objects.get('PANEL_C.Caution.DES QTY'):
        # Light scattered back from the edge of the lamp cap.
        lamp=area(sc,'Red spill',tile+Vector((.007,.008,0)),tile,
                  .036,.008,(1.,.009,.003),0,155.)
        for f,power in [(157,0.),(158,.00045),(159,.00051),(161,.00048)]:
            lamp.energy=power
            lamp.keyframe_insert('energy',frame=f)
        for k in lamp.animation_data.action.fcurves[0].keyframe_points:
            k.interpolation='CONSTANT'


def coatings():
    # The sight is a pair of engraved grids. Let the mineral-green ticks
    # keep their parallax but use a thinner firing on the outer numerals.
    outer=bpy.data.materials.get('LEFT_W.Outer')
    if outer:
        fine=outer.copy()
        fine.name='S5_Outer figures'
        for ob in bpy.data.objects:
            if ob.name.startswith('LEFT_W.') and 'numeral' in ob and ob.active_material==outer:
                ob.active_material=fine
        for m,transmission in ((outer,.68),(fine,.135)):
            t=m.node_tree
            clear=next(n for n in t.nodes if n.type=='BSDF_TRANSPARENT')
            clear.inputs['Color'].default_value=(.994,.999,.996,1.)
            loading=next(n for n in t.nodes if n.type=='MIX_SHADER').inputs[0]
            v=t.nodes.new('ShaderNodeMath')
            v.operation='MULTIPLY'
            v.inputs[1].default_value=transmission
            t.links.new(loading.links[0].from_socket,v.inputs[0])
            t.links.new(v.outputs[0],loading)

    # Increase only the indirect return from the illuminated soil. Neither
    # the incident Sun nor the black sky changes when we look into the pit.
    bed=bpy.data.objects.get('MARE_G.Tranquility')
    if bed:
        t=bed.active_material.node_tree
        color=t.nodes['Principled BSDF'].inputs['Base Color']
        path=t.nodes.new('ShaderNodeLightPath')
        v=t.nodes.new('ShaderNodeMath')
        v.operation='MULTIPLY_ADD'
        t.links.new(path.outputs['Is Diffuse Ray'],v.inputs[0])
        v.inputs[1].default_value=4.65
        v.inputs[2].default_value=1.
        gain=t.nodes.new('ShaderNodeVectorMath')
        gain.operation='SCALE'
        t.links.new(color.links[0].from_socket,gain.inputs[0])
        t.links.new(v.outputs[0],gain.inputs['Scale'])
        t.links.new(gain.outputs[0],color)


def talus():
    """Settle the slivers in the bed of Little West into broader, broken
    slabs. Work on the existing contiguous mesh islands, in site metres.
    Keep the 35 degree block and the landing field untouched.
    """
    import numpy as np
    obj=bpy.data.objects.get('MARE_G.Rays and fragments')
    if not obj:
        return
    mesh=obj.data
    co=np.empty((len(mesh.vertices),3),np.float32)
    mesh.vertices.foreach_get('co',co.ravel())
    edges=np.empty((len(mesh.edges),2),np.int32)
    mesh.edges.foreach_get('vertices',edges.ravel())
    edges.sort(axis=1)
    crossing=np.bincount(edges[:,0],minlength=len(co))-np.bincount(edges[:,1],minlength=len(co))
    end=np.flatnonzero(np.cumsum(crossing)==0)+1
    start=np.r_[0,end[:-1]]
    lo=np.minimum.reduceat(co,start,axis=0)
    hi=np.maximum.reduceat(co,start,axis=0)
    centres=.5*(lo+hi)
    x,y,z=centres.T
    span=hi-lo
    width=span[:,:2].max(axis=1)
    rng=np.random.default_rng(31071969)
    little=(np.hypot(x-74,y-4)<11.) & (width>.28)
    for i in np.flatnonzero(little):
        pts=co[start[i]:end[i]]
        centre=centres[i]
        w=width[i]
        # Vary the attitude of the fracture faces independently of the
        # existing split edges. A rough block clipped by five planes.
        a=rng.uniform(-.64,.64)
        orient=np.array(((cos(a),-sin(a),0),(sin(a),cos(a),0),(0,0,1)))
        rays=(pts-centre)@orient
        rays/=np.maximum(span[i],.01)
        normals=rng.normal(size=(5,3))
        normals/=np.linalg.norm(normals,axis=1)[:,None]
        normals*=rng.uniform(.99,1.48,(5,1))
        power=rng.uniform(3.,5.)
        radius=np.maximum(np.linalg.norm(rays,ord=power,axis=1),(rays@normals.T).max(axis=1))
        unit=rays/np.maximum(.001,radius[:,None])
        scale=np.maximum(span[i],.65*w)
        scale[2]=rng.uniform(.65,.99)*w
        angular=.46*unit*scale
        angular[:,2]+=rng.uniform(-.17,.17)*angular[:,0]+rng.uniform(-.12,.12)*angular[:,1]
        pts[:]=centre+.84*angular@orient.T+.16*(pts-centre)
        # A buried lens and a much smaller group of proud crowns.
        pts[:,2]-=w*rng.uniform(-.06,.18)
    # Set the small independent wedges lower. Leave named outcrops,
    # the landing zone and the original contact marks untouched.
    phi=(x-74)**2+(y-4)**2
    small=(phi>=121.) & (x>55.) & (x<179.) & (width>.13)
    for i in np.flatnonzero(small):
        pts=co[start[i]:end[i]]
        pts[:,2]=z[i]+(pts[:,2]-z[i])*rng.uniform(.53,.93)-.035*width[i]
    mesh.vertices.foreach_set('co',co.ravel())
    mesh.update()



def windrow():
    """Compress the exposed portions of the leaning ejecta on West's
    shoulder. Work from a single surface for both core and fracture caps.
    Keep all silhouettes around the original aim, including the sight hit.
    """
    import numpy as np
    ground=bpy.data.objects.get('MARE_G.Tranquility')
    if not ground:
        return
    def coordinates(me):
        pts=np.empty((len(me.vertices),3),np.float32)
        me.vertices.foreach_get('co',pts.ravel())
        return pts
    bed=coordinates(ground.data)
    columns=np.flatnonzero(bed[:,1]!=bed[0,1])[0]
    grid=bed.reshape(-1,columns,3)
    xs,ys=grid[0,:,0],grid[:,0,1]
    for obj in bpy.data.objects:
        if obj.type!='MESH' or not (obj.name.startswith('WEST_') or
                                      obj.name=='MARE_G.Rays and fragments'):
            continue
        pts=coordinates(obj.data)
        u,v=pts[:,:2].T
        sel=(u>357)&(u<668)&(v>-121)&(v<92)&(np.hypot(u-588.71,v+11.45)>8.)
        if not sel.any():
            continue
        x,y=pts[sel,:2].T
        i,j=np.searchsorted(xs,x)-1,np.searchsorted(ys,y)-1
        a=(x-xs[i])/(xs[i+1]-xs[i])
        b=(y-ys[j])/(ys[j+1]-ys[j])
        z=grid[:,:,2]
        surface=((1-b)*((1-a)*z[j,i]+a*z[j,i+1])+
                     b*((1-a)*z[j+1,i]+a*z[j+1,i+1]))
        # Broad bands of settled debris break up the shadow lengths.
        band=np.sin(.34*x+.48*y)+.77*np.cos(.83*y-.29*x)+.38*np.sin(.77*x)
        amount=np.clip(.21+.21*band,.035,.48)
        rise=np.maximum(0.,pts[sel,2]-surface)
        pts[sel,2]-=amount*(rise+.12)
        obj.data.vertices.foreach_set('co',pts.ravel())
        obj.data.update()


def fines():
    # Reuse the same site-fixed derivatives for two scales of
    # low relief. Vary the compaction of the existing sheet, so the raking
    # sunlight breaks softly across the polished rims and intervening plain.
    import numpy as np
    image=bpy.data.images.get('I • Shallow spalls and old impacts')
    if not image:
        return
    w,h=image.size
    rng=np.random.default_rng(117811)
    def noise(n):
        grid=rng.standard_normal((n,n),dtype='f')
        ax=np.arange(w,dtype='f')*(n/w)
        i=ax.astype('i')
        j=(i+1)%n
        ax-=i
        ax*=ax*(3.-2.*ax)
        rows=grid[:,i]*(1-ax)+grid[:,j]*ax
        return rows[i,:]*(1-ax[:,None])+rows[j,:]*ax[:,None]
    data=np.empty((h,w,4),'f')
    image.pixels.foreach_get(data.ravel())
    neutral=128./255.
    # Old, increasingly broken sectors of the same rim.
    compaction=np.clip(1.51+.61*noise(13)+.38*noise(42),.49,2.48)
    powder=.41*noise(60)+.126*noise(172)+.054*noise(349)+.026*noise(812)
    # Cross-cut the old surfaces with short, tangential fans of spall.
    # Widths are in samples in the shared 96 and 433 m soil plates.
    for k in range(1100):
        radius=rng.uniform(5.,22.)
        extent=int(radius*1.92)
        x,y=rng.integers(extent,w-extent,2)
        t=rng.uniform(-3.14,3.14)
        d=np.arange(-extent,extent+1,dtype='f')/radius
        a=cos(t)*d[None,:]+sin(t)*d[:,None]
        b=(cos(t)*d[:,None]-sin(t)*d[None,:])*rng.uniform(1.07,2.25)
        r=np.hypot(a,b+.13*a*a+.059*np.sin(4*a+1.5*b))
        r*=1+.052*np.sin(5*b+2*a)*np.cos(4*a)
        shoulder=np.exp(-((r-1.02)/rng.uniform(.16,.31))**2)
        gap=np.clip(.63+.79*b+.22*a,0.,1.2)
        hollow=np.maximum(0.,1.-r**2)**1.47
        zone=np.s_[y-extent:y+extent+1,x-extent:x+extent+1]
        depth=rng.uniform(.018,.144)*radius
        powder[zone]+=depth*gap*(.175*shoulder-hollow)
        data[zone][:,:,2]+=.075*gap*(shoulder-.38*hollow)
    dy,dx=np.gradient(powder)
    for i,slope in enumerate((dx,dy)):
        data[:,:,i]=neutral+compaction*(data[:,:,i]-neutral-.87*slope)
    data[:,:,2]+=.036*noise(27)+.043*noise(109)+.026*noise(392)
    image.pixels.foreach_set(np.clip(data,0,1,out=data).ravel())
    image.update()
    image.pack()


def apply():
    sc=bpy.context.scene
    camera_move(sc.camera)
    samples=sc.cycles.samples
    filmlook.quality(sc,'wide',threshold=.04)
    sc.cycles.samples=samples
    filmlook.motion_blur(sc,.25)
    light(sc)
    coatings()
    talus()
    windrow()
    fines()
    sc.view_settings.exposure+=.27
    sc.frame_set(sc.frame_current)
