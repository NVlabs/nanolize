"""The last low stream at the split stone, on S4's played clock.

Work in site metres. Short concentrations of unresolved fines use LIFE's
subframe flight solver and the same regolith and Sun as S3. Resolve the
coarse end as independently rotating bits of the bed, including the last
contacts, so both occlusion and the closing shadows are from Cycles.
"""
from math import ceil, cos, exp, pi, sin
import random

import bpy
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree
import base as B

CUT = 19                         # film 4638, J353
ROUTE = 'cleft'
FPS, G = B.FPS, B.GRAVITY_MOON
MARK = Vector((*B.STONE_XY, 0.))
UP = Vector((0.,0.,1.))


def continue_flight(scene):
    life = bpy.data.collections.get('LIFE')
    if not life or 'LIFE_West' not in scene.objects:
        return
    dg = bpy.context.evaluated_depsgraph_get()
    bed = BVHTree.FromObject(B.ob(B.GROUND),dg)
    rock = BVHTree.FromObject(B.ob(B.ROCK),dg)
    talus = next(o for o in scene.objects if o.name.startswith('GRIT_Talus'))
    chips = BVHTree.FromObject(talus,dg)
    _fines(scene,life,bed)
    _bank(life,bed)
    _skips(scene,life,bed,rock,chips)


def distribution(tree,skim,fast):
    """Optical depth of the unresolved tail on LIFE's low surface.

    At radius r only speeds v < r / (time since shutdown) are still
    present. Integrate a smooth distribution of inverse speeds in that
    interval. Reuse the local shelter and incidence factors, including
    the two gaps cast into the fan by the lobes. Never grade the image.
    """
    if not skim:
        return fast
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x*190,2350+y*220)
        return n
    def put(input_,v):
        if isinstance(v,bpy.types.NodeSocket):
            tree.links.new(v,input_)
        else:
            input_.default_value=v
    def op(name,v,w,x,y=0):
        n=node('Math',x,y)
        n.operation=name
        put(n.inputs[0],v)
        put(n.inputs[1],w)
        return n.outputs[0]
    def vec(name,v,w,x,y):
        n=node('VectorMath',x,y)
        n.operation=name
        put(n.inputs[0],v)
        if w is not None:
            put(n.inputs['Scale' if name=='SCALE' else 1],w)
        return n.outputs[int(name=='LENGTH')]
    xy=vec('MULTIPLY',node('TexCoord',-16,0).outputs['Object'],(1.,1.,0.),-15,0)
    radius=vec('LENGTH',xy,None,-14,0)
    front=op('ADD',tree.nodes['FLOW_Core.Clearance'].outputs[0],.5,-14,1)
    delay=op('DIVIDE',front,radius,-13)
    cdf=node('MapRange',-12,0)
    cdf.label='Unpassed grains at radius r'
    for i,v in enumerate((delay,1.,50.5/6.,1.,0.)):
        put(cdf.inputs[i],v)
    fraction=op('POWER',cdf.outputs[0],2.8,-11)
    # A short correlation across the lanes and a long one along them.
    # This structure is advected radially. Its support shrinks with the
    # number of grains remaining at each point of the bed.
    lane=vec('SCALE',vec('NORMALIZE',xy,None,-14,-2),227.,-13,-2)
    d=op('SUBTRACT',radius,op('MULTIPLY',front,13./50.5,-13,-4),-12,-4)
    coord=node('CombineXYZ',-11,-4)
    put(coord.inputs[2],d)
    pos=vec('ADD',lane,coord.outputs[0],-10,-2)
    noise=node('TexNoise',-9,-2)
    put(noise.inputs['Vector'],pos)
    noise.inputs['Scale'].default_value=1.7
    noise.inputs['Detail'].default_value=2.
    # Narrow, separated strands of varying optical thickness.
    strands=node('MapRange',-8,-2)
    for i,v in enumerate((noise.outputs[0],.32,.67,.055,1.)):
        put(strands.inputs[i],v)
    mass=op('MULTIPLY',strands.outputs[0],.028,-7,-2)
    remain=op('MULTIPLY',fraction,mass,-6)
    for k,key in enumerate(('Obstacles','Grazing attenuation')):
        amount=next(n for n in tree.nodes if n.label==key)
        remain=op('MULTIPLY',remain,amount.outputs[0],-5+k)
    remain=op('MULTIPLY',remain,skim.outputs['Fac'],-3)
    total=op('ADD',remain,fast,-2)
    total.node.label='S4 integrated flights'
    return total


def _fines(scene,life,bed):
    """Separate velocities progressively expose the wake from the east.

    A packet is a very thin concentration of subpixel grains. Given a
    crossing, solve backwards for its launch. No cut at the receiving end.
    The lowest trajectories are the flattest and the first to clear.
    """
    west = scene.objects['LIFE_West']
    rng = random.Random(4638)
    u = rng.uniform
    path = sorted([fc for fc in B.ob(B.DUST).animation_data.action.fcurves
                   if fc.data_path=='location'],key=lambda fc: fc.array_index)
    vs,fs,events,velocities,weights=[],[],[],[],[]
    profile=((-0.60,.03,0.),(-.34,.78,.43),(-.045,1.,1.),(.27,.69,.68),(.50,.05,0.))
    # The dark bank, the exposed ground ahead, the north passage, and
    # the far lip. Small groups and gaps in azimuth, never screen space.
    lanes=((-0.19,-.342,.091,.064,1.0),(.310,-.125,.062,.103,.79),
           (.137,.361,.098,.088,1.06),(-.435,.681,.23,.14,.49),
           (-.216,-.293,.059,.024,1.28))
    # Each band is already in flight by cutoff. These overlap LIFE's
    # skim and continue below it into the quiet of the last few skips.
    for low,high,rate in [(35.,52.,7.4),(23.,35.,5.4),(16.,23.,3.8),
                          (11.8,16.,2.3),(9.,11.8,1.3)]:
        for f in range(-10, int(CUT+19*FPS/low)+1):
            for group in range(int(rate*u(.65,1.32)+rng.random())):
                dx,dy,wx,wy,amp = rng.choices(lanes,weights=(3.,2.5,3.7,1.,2.25))[0]
                centre=MARK+Vector((rng.gauss(dx,wx),rng.gauss(dy,wy),0.))
                floor=bed.ray_cast(centre+UP,-UP)[0].z
                speed=u(low,high)
                launch=f-(centre-Vector(B.DUST_FINAL)).length*FPS/speed
                if launch>CUT:
                    continue
                origin=Vector(tuple(fc.evaluate(launch) for fc in path))
                origin.z -= .092
                direction = centre-origin
                direction.z=0.
                time=direction.length/speed
                launch=f-time*FPS
                if launch>CUT:
                    continue
                direction.normalize()
                side=Vector((direction.y,-direction.x,0.))
                # The lower envelope clips the ridges, with a few
                # fast concentrations lifted just above the crown.
                height=u(.024,.144) if speed>24 else u(.021,.094)
                if dy<-.1 and speed>31 and rng.random()<.19:
                    height+=u(.095,.228)
                if dy==-.293:
                    # Here, at the lit shoulder, see the sunlit flights
                    # across the umbra. These pass the south edge freely.
                    height=u(.087,.217)
                centre.z=floor+height
                slope=((centre.z-origin.z)/time - .5*G*time)/speed
                phase=(speed/50.)**.48
                gain=amp*u(.19,.57)
                count=rng.randrange(4,13)
                for i in range(count):
                    delta=rng.gauss(0,.11*phase)
                    across=rng.gauss(0,.012+.017*phase)
                    p=centre+side*across+direction*delta
                    p.z+=rng.gauss(0,.007)+delta*slope
                    axis=direction+side*(across/17.7)+UP*slope
                    vel=tuple(axis*(speed/FPS))
                    edge=side+UP*u(-.36,.28)
                    # Groups have finite extent even for a short test
                    # exposure. It is Cycles that integrates their travel.
                    extent=u(.030,.146)*phase**1.65
                    width=(.00055+.0037*rng.random()**2)*phase**.57
                    weight=gain*u(.3,1.32)*exp(-380*across*across)
                    if dy==-.293:
                        weight=min(.71,weight*(1.28 if speed>28. else 1.95))
                        width*=1.18
                    if width>.0025:
                        weight*=.59
                    first=len(vs)
                    for t,w,opacity in profile:
                        mid=p+axis*(t*extent)
                        for sign in (-1,0,1):
                            vs.append(tuple(mid+edge*(sign*w*width)))
                            events.append(float(f+B.CUTOFF-CUT))
                            velocities.append(vel)
                            weights.append(weight*opacity if not sign else 0.)
                    for j in range(first,first+12,3):
                        fs.extend(((j,j+3,j+4,j+1),(j+1,j+4,j+5,j+2)))
    mesh=bpy.data.meshes.new('LIFE_S4 trailing fines')
    mesh.from_pydata(vs,[],fs)
    mesh.materials.append(west.active_material)
    for name,values in [('LIFE_Crossing',events),('LIFE_Weight',weights),
                        ('LIFE_Skim',[1.]*len(vs))]:
        mesh.attributes.new(name,'FLOAT','POINT').data.foreach_set('value',values)
    mesh.attributes.new('LIFE_Velocity','FLOAT_VECTOR','POINT').data.foreach_set(
        'vector',[c for v in velocities for c in v])
    ob=bpy.data.objects.new(mesh.name,mesh)
    life.objects.link(ob)
    ob.parent=B.ob(B.STAGE)
    net=west.modifiers['LIFE_Flight'].node_group.copy()
    net.name='LIFE_S4 range of flights'
    # LIFE's master clock ends at J400. Let this last, slower group
    # continue to travel until the last packet has gone out of range.
    if net.animation_data and net.animation_data.action:
        net.animation_data.action=net.animation_data.action.copy()
        for clock in net.animation_data.action.fcurves:
            clock.extrapolation='LINEAR'
    for n in net.nodes:
        if n.type=='MATH' and n.operation=='GREATER_THAN' and n.inputs[1].default_value==2.5:
            # Keep even the slowest packet until it has left the view.
            n.inputs[1].default_value=5.5
    ob.modifiers.new('LIFE_Free trajectories','NODES').node_group=net
    ob.visible_diffuse=False
    ob.visible_glossy=False
    print('S4 ballistic packets',len(events)//15)


def _bank(life,bed):
    """Sifted flour catches against the south shoulder in the wind shadow.
    Seat the feathered margin below the surface, leave one little slip face.
    """
    rng=random.Random(6225)
    verts,faces,high=[],[],[]
    nx,ny=108,38
    def smooth(t):
        t=max(0.,min(1.,t))
        return t*t*(3.-2.*t)
    def waviness(m):
        data=[rng.uniform(-1.,1.) for i in range(m+2)]
        def val(t):
            j=int(t*m)
            return data[j]+(data[j+1]-data[j])*smooth(t*m-j)
        return val
    long,short,edge=waviness(6),waviness(16),waviness(45)
    for i in range(nx+1):
        u=i/nx
        x=.054-.223*u
        crest=-.268+.065*u*u+.0034*long(u)+.0017*short(u)+.00048*edge(u)
        rise=smooth(u/.25)*smooth((1.-u)/.47)
        height=rise*(.0082+.0013*long(u)+.00047*short(u))
        for j in range(ny+1):
            d=(j/ny-.68)*.089
            y=crest+d
            p=bed.ray_cast(MARK+Vector((x,y,1.)),-UP)[0]
            width=(.036 if d<0 else .0107)*(1.+.14*long(u))
            depth=height*max(0.,1.-abs(d/width)**1.18)**1.52
            p.z-=.0011
            h=depth*(1.+rng.uniform(-.028,.028))
            verts.append(tuple(p+UP*(h*.28)))
            high.append(tuple(p+UP*h))
            if i and j:
                k=len(verts)-1
                faces.append((k,k-1,k-ny-2,k-ny-1))
    mesh=bpy.data.meshes.new('LIFE_S4 trapped powder')
    mesh.from_pydata(verts,[],faces,shade_flat=False)
    mesh.materials.append(next(m for m in B.ob(B.GROUND).data.materials if m.name.startswith('GRIT_')))
    ob=bpy.data.objects.new(mesh.name,mesh)
    ob.parent=B.ob(B.STAGE)
    life.objects.link(ob)
    ob.shape_key_add(name='Shelter')
    end=ob.shape_key_add(name='Deposit')
    end.data.foreach_set('co',[c for v in high for c in v])
    for f,weight in [(-15,0.),(1,.29),(19,.53),(27,.71),(35,.86),(46,.95),(65,.994),(81,1.)]:
        end.value=weight
        end.keyframe_insert('value',frame=f)


def _spalls(shapes,steps=2):
    """Wear the coarse flakes with the same fracture model as GRIT.
    Use the actual local basalt, with a little adhered powder, on those
    last few stones for which even one facet spans several pixels.
    """
    import numpy as np
    import region_grit as grit
    dark=bpy.data.materials['GRIT_Loose basalt'].copy()
    dark.name='LIFE_S4 fresh chips'
    # Exposed cores carry less adhering flour than the stationary talus.
    base=next(n for n in dark.node_tree.nodes if n.label=='GRIT_Basalt')
    base.inputs[0].default_value=(.044,.042,.040)
    family=[]
    for i,source in enumerate(shapes):
        points=np.array([v.co[:] for v in source.vertices])
        faces=[p.vertices[:] for p in source.polygons]
        v,f=grit.refine(points,faces,steps,2070+i)
        me=bpy.data.meshes.new('LIFE_S4 spall %02d'%i)
        me.from_pydata(v.tolist(),[],f.tolist(),shade_flat=False)
        me.materials.append(dark)
        x,y,z=v.T
        skin=grit.bed.field(x+z,y,.0024,240+i)
        ash=grit.bed.field(x,y-z,.0013,700+i)
        for name,data in (('GRIT_Cortex',.35+.30*skin),('GRIT_Flour',.36+.30*ash)):
            me.attributes.new(name,'FLOAT','POINT').data.foreach_set('value',data.astype('f'))
        family.append(me)
    return family


def _skips(scene,life,bed,rock,chips):
    """Oblique rebounds in the last metre.

    Start each path upstream of the frame. The long flight into the first
    contact is followed by two progressively shorter bounds and a tip into
    the fines. Fitting the centres against all the vertices keeps a tilted
    chip from either floating or vanishing halfway through the bed.
    """
    shapes=sorted((m for m in bpy.data.meshes if m.name.startswith('LIFE_S4 coarse fraction')),
                  key=lambda m:m.name)
    if not shapes:
        return
    spalls=_spalls(shapes)
    used=[]
    def cast(p):
        return bed.ray_cast((p.x,p.y,1.),-UP)[0].z
    def path(tag,seed,x,y,mm,b,span,speed,bearing):
        rng=random.Random(seed)
        mesh=rng.choice(spalls if mm>8. else shapes)
        scale=mm/8.
        verts=[v.co*scale for v in mesh.vertices]
        radius=max(v.length for v in verts)
        direction=Vector((-cos(bearing),sin(bearing),0.))
        axis=Vector((-direction.y,direction.x,0.))
        spin=rng.uniform(.5,.95)*min(15.,speed/max(radius,.003))
        rot0=Quaternion(UP,rng.uniform(-pi,pi)) @ Quaternion((1,0,0),rng.uniform(-.9,.9))
        # b is the hard return of the most legible bound. A smaller,
        # shallower skip follows, losing speed only on contact.
        a=b-span
        after=max(2.1,.29*span)
        c=b+after
        finish=min(90.8,c+3.2)
        last=speed*rng.uniform(.29,.39)
        rolling=last*.51
        Bp=MARK+Vector((x,y,0.))
        Ap=Bp-direction*(speed*span/FPS)
        Cp=Bp+direction*(last*after/FPS)
        Dp=Cp+direction*(.5*rolling*(finish-c)/FPS)
        if any((other-Dp).length<radius+r for other,r in used):
            return False
        # Earlier strike just off the near side. A chip keeps its
        # horizontal velocity in flight, including through the apex.
        incoming=max(speed*2.04,.94)
        prior=span*1.37
        travel=incoming*prior/FPS
        n=max(1,ceil((.80-Ap.x+MARK.x)/travel))
        stations=[(a-i*prior,Ap-direction*(i*travel),-spin*i*prior*1.46/FPS)
                  for i in range(n,0,-1)]
        b_angle=span*spin/FPS
        c_angle=b_angle+after*spin*.56/FPS
        roll_angle=(Dp-Cp).length/(radius*.82)
        if mm>8.:
            # A broad facet, not a point, tends to be the resting side.
            # Test the attainable exit spins of the return collision.
            def cost(total):
                rot=Quaternion(axis,b_angle+total) @ rot0
                return -min((rot@v).z for v in verts)/radius+.032*total
            span_angle=min(2.2,spin*after/FPS+roll_angle)
            turn=min((roll_angle+i*(span_angle-roll_angle)/20 for i in range(21)), key=cost)
            c_angle=b_angle+turn-roll_angle
        stations.extend(((a,Ap,0.),(b,Bp,b_angle),(c,Cp,c_angle),
                         (finish,Dp,c_angle+roll_angle)))
        def support(p,angle):
            rot=Quaternion(axis,angle) @ rot0
            top=-5.
            for v in verts:
                d=rot @ v
                top=max(top,cast(p+d)-d.z)
            return top-radius*.058
        for t,p,angle in stations:
            p.z=support(p,angle)
        keys=[]
        for leg,((t0,p0,r0),(t1,p1,r1)) in enumerate(zip(stations,stations[1:])):
            roll=leg==len(stations)-2
            duration=(t1-t0)/FPS
            steps=ceil((t1-t0)*2)
            for i in range(steps+int(roll)):
                u=i/steps
                f=t0+u*(t1-t0)
                if f<-10.:
                    continue
                q=u*(2.-u) if roll else u
                angle=r0+(r1-r0)*q
                p=p0.lerp(p1,q)
                if roll:
                    p.z=support(p,angle)
                else:
                    p.z+=.5*G*duration*duration*u*(1.-u)
                    if p.z<cast(p)+radius+.001:
                        bound=support(p,angle)
                        if bound-p.z>max(.0015,radius*.23):
                            return False
                        p.z=max(bound,p.z)
                if any(surface.find_nearest(p,radius)[0] is not None or
                       surface.ray_cast(p,UP)[0] is not None
                       for surface in (rock,chips)):
                    return False
                if keys:
                    prev=keys[-1][1]
                    if chips.ray_cast(prev,p-prev,(p-prev).length)[0] is not None:
                        return False
                keys.append((f,p,Quaternion(axis,angle) @ rot0))
        ob=bpy.data.objects.new('LIFE_S4 '+tag,mesh)
        ob.parent=B.ob(B.STAGE)
        life.objects.link(ob)
        ob.scale=(scale,)*3
        ob.rotation_mode='QUATERNION'
        for f,p,r in keys:
            ob.location=p
            ob.rotation_quaternion=r
            ob.keyframe_insert('location',frame=f)
            ob.keyframe_insert('rotation_quaternion',frame=f)
        B._linear(ob)
        used.append((Vector((Dp.x,Dp.y,0.)),radius))
        if tag!='Skip':
            print('S4',tag,seed,'final strikes',round(b,2), round(c,2),
                  'rest',round(finish,2),'mm',mm,'local',x,y)
        return True

    # Two alternative routes across the same terrain. Only one is
    # baked into the scene. Keep the very last path free of the other
    # moving grains and close to the wedge between the fixed halves.
    def hero(tag,seed,x,y,size,hit,span,v,angle):
        rng=random.Random(seed)
        for attempt in range(44):
            dx=rng.uniform(-.012,.013) if attempt else 0.
            dy=rng.uniform(-.006,.007) if attempt else 0.
            if path(tag,seed+attempt,x+dx,y+dy,size,hit,span,v,angle):
                return
        print('S4 missed',tag)
    if ROUTE=='cleft':
        hero('Last flake',143,.123,-.009,19.7,83.0,15.9,.295,.216)
        hero('Chip in slipstream',401,.193,-.019,9.1,80.3,12.9,.394,.193)
        hero('Chip on north ripple',165,.026,.413,13.8,78.1,12.3,.418,.246)
    else:
        hero('Last flake',137,.109,.349,17.8,83.7,14.5,.312,.221)
        hero('Chip in slipstream',397,.026,.413,9.9,80.,12.3,.418,.246)
        hero('Chip in notch',165,.131,-.007,12.,72.,15.3,.40,.212)
    hero('Chip on south ripple',286,-.168,-.353,14.4,78.7,13.0,.413,.156)
    hero('Chip in lee',382,-.278,-.302,9.4,82.8,15.,.508,.178)
    hero('Chip on far ripple',646,-.389,.694,14.6,68.1,12.9,.613,.198)
    # Smaller, irregular families of companions. Most pass very early.
    # A few lighter grains are still resolving on the last approach.
    rng=random.Random(19690720)
    for x,y,wx,wy,count,early,late in (
            (-.295,-.297,.080,.024,14,33.,76.),
            (-.13,-.352,.074,.033,17,15.,62.),(-.249,-.329,.067,.032,9,31.,71.),
            (.273,-.036,.047,.046,18,12.,59.),(.154,-.218,.085,.024,10,23.,52.),
            (.061,.412,.115,.042,26,10.,62.),(-.046,.54,.078,.041,9,38.,70.),
            (-.46,.728,.124,.087,14,9.,60.)):
        for i in range(round(count*.56)):
            for attempt in range(9):
                t=rng.uniform(early,late)
                speed=rng.uniform(.40,.97)+max(0.,52.-t)*.026
                secs=rng.uniform(6.,11.6)
                if y==-.297:
                    secs=rng.uniform(12.,15.5)
                    speed*=1.45
                if path('Skip',rng.getrandbits(28),rng.gauss(x,wx),rng.gauss(y,wy),
                        rng.uniform(2.3,7.7),t,secs,speed,rng.gauss(.195,.046)):
                    break
    print('S4 strikes resolved',len(used),'route',ROUTE)
