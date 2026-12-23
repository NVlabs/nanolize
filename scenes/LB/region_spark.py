"""B | Extension pyro grains, and the first light in each dark F-1.

World metres, time in range seconds. BELLS owns the metal fittings.
The stack is at rest in both shots. JETS owns the flow from GLOW onwards.

The five lamps are effective centres of light. Adjust S1 with percussion(),
S2 with chamber(), and the angular falloff with mask(). The shared grains
are transformed in filings(). Secondary pieces are generated separately
by split(), flake(), grit(), strip(), residue() and sweep(). No handlers,
cache or drivers.
"""
import math
import random

import bpy
from mathutils import Vector, Quaternion
import base
import shared

SEED = 506
ENGINES = len(base.F1_XY)
FIRST, SECOND = 88, 126       # per engine across the entire event
# Origin is the 38 mm flash hole, not the flange embedded in carbon.
# The same pitch and seat as BELLS.sockets, in canonical F-1 coordinates.
PORT_Z, PORT_R = .18, 1.62
PORT_SLOPE = .165/.15
POWER_Z = 4.08
GRADE = {'Hot':137., 'Amber':81., 'Cinder':38.}
SHAPES = 12
TABLETS = 5
LIMIT = base.RIM - .126
GRAVITY = Vector((0., 0., -9.80665))

# S2. Loose residue per firing packet, and daughters per parent grain.
# Rows are in engine number order. SHEAR is applied on both sides.
FLAKES=((13,22,11),(16,11),(9,18),(14,23,6),(25,29,16,10))
SHEAR=((5,1,4,2),(2,5,2,0),(3,1,2,6),(3,2,3,4),(7,5,4,6,2,5,1))

# S1. The indices below refer to the 440 primary grains, 44 per port.
# Ports count from 0 in engine number order. The grain index within
# each port increases with the release time from shared.igniters().
WHITES=(2,23,38,57,72,90,220,381)
REDS=(12,18,42,63,75,121,134,195,286,313,344,364,407)
CINDERS=(5,14,22,35,40,53,68,82,87,143,159,173,187,230,272,332,423)
OBLIQUES=(6,17,25,31,41,51,61,69,81,136,354)
SPLITS=(1,4,9,16,19,24,27,29,32,37,43,48,55,60,64,70,76,85,97,140,221,373,412)
FAN_DELAY=(.002,.004,.001,.003,.008,.004,.003,.002,.004,.006)
FAN_PITCH=(.55,.49,.87,.92,.69,.92,.75,.75,.92,.74)
LATE={0:.357,1:.312,3:.294,5:.328,7:.346,9:.288}
QUENCH=(0,1,2,4,5,6,8,9)
GRIT=(128,114,22,16,10,13,12,11,18,16)
# (port, index) to (velocity, drag, lifetime) in m/s, 1/s and seconds.
FLYING={(1,7):((13.8,-5.4,-4.7),1.58,.439),
        (1,17):((15.2,-7.25,-5.6),1.64,.386),
        (1,25):((13.6,-8.05,-6.35),1.49,.406),
        (1,31):((16.4,-5.12,-6.05),1.87,.412)}


def port_angle(engine,side=0):
    """Follow shared.igniters. Engine IDs are 1 to 5, side is zero or one."""
    return ((engine-1)*.5+.07+side)*math.pi


def marker(c, name, parent, xyz):
    o=bpy.data.objects.new('SPARK_'+name,None)
    c.objects.link(o)
    o.parent=parent
    o.location=xyz
    o.empty_display_size=.026
    return o


def sources(c, root, i, xy, meshes):
    """Extension sources oppose each other on the shared igniter diameter."""
    group=marker(c,'F1.'+str(i),root,(*xy,0.))
    group['command_T']=base.START[i-1]
    group['flow_T']=base.GLOW[i-1]
    for k in range(2):
        a=port_angle(i,k)
        p=marker(c,'Extension.%d.%d'%(i,k+1), group,(PORT_R*math.cos(a),PORT_R*math.sin(a),PORT_Z))
        p['fire_T']=base.CAP
        charge(c,p,meshes,False,i,k)
        b=math.atan2(xy[1],xy[0])+math.pi/2
        dx=.08*(-1)**k
        xyz=(.94*math.cos(b)+dx*math.sin(b),.94*math.sin(b)-dx*math.cos(b),POWER_Z)
        p=marker(c,'Generator.%d.%d'%(i,k+1),group,xyz)
        p['fire_T']=base.CAP
        p['start_T']=base.START[i-1]
        charge(c,p,meshes,True,i,k)
    return group


def mask(d,angle,width,limit,i):
    """Finite range even in Cycles. A side-biased pattern for the opposite
    openings in the extension, a little grazing spill around both sides.
    """
    d.use_nodes=True
    nt=d.node_tree
    node,link=nt.nodes.new,nt.links.new
    def fall(sock, left,right, low,high,x,y):
        n=node('ShaderNodeMapRange')
        n.location=x,y
        n.interpolation_type='SMOOTHERSTEP'
        link(sock,n.inputs[0])
        for idx,v in enumerate((left,right,low,high),1): n.inputs[idx].default_value=v
        return n.outputs[0]
    lp=node('ShaderNodeLightPath')
    lp.location=-990.,160.
    beam=fall(lp.outputs['Ray Length'],limit-.79,limit,1.,0.,-555.,130.)
    inc=node('ShaderNodeNewGeometry')
    inc.location=-1210.,-296.
    dot=node('ShaderNodeVectorMath')
    dot.operation='DOT_PRODUCT'
    dot.location=-997.,-282.
    dot.inputs[1].default_value=(math.cos(angle),math.sin(angle),.05)
    link(inc.outputs['Incoming'],dot.inputs[0])
    absolute=node('ShaderNodeMath')
    absolute.operation='ABSOLUTE'
    absolute.location=-780.,-270.
    link(dot.outputs['Value'],absolute.inputs[0])
    aperture=fall(absolute.outputs[0],width,.985,.61,1.,-555.,-210.)
    cut=node('ShaderNodeMath')
    cut.operation='MULTIPLY'
    cut.location=-342.,80.
    link(beam,cut.inputs[0])
    link(aperture,cut.inputs[1])
    link(cut.outputs[0],nt.nodes['Emission'].inputs['Strength'])

    # A slit between adjacent feed baffles gives a warm grazing reflection.
    # Modulate the incident irradiance, leaving camera and materials alone.
    cross=node('ShaderNodeVectorMath')
    cross.operation='DOT_PRODUCT'
    cross.location=(-905.,-574.)
    tilt=(.33,-.16,-.30,.45,-.21)[i-1]
    cross.inputs[1].default_value=(-tilt*math.sin(angle),tilt*math.cos(angle),
                                   math.sqrt(1.-tilt*tilt))
    link(inc.outputs['Incoming'],cross.inputs[0])
    bar=node('ShaderNodeMath')
    bar.operation='ABSOLUTE'
    bar.location=(-725.,-577.)
    link(cross.outputs['Value'],bar.inputs[0])
    slit=fall(bar.outputs[0],.016,(.34,.40,.46,.31,.51)[i-1],1.,0.,-536.,-572.)
    hues=node('ShaderNodeValToRGB')
    hues.location=(-310.,-425.)
    hues.color_ramp.elements[0].color=(.64,.39,.19,1.)
    hues.color_ramp.elements[1].color=(1.92,2.11,2.53,1.)
    # A slim lip eclipses part of the brightest strip. Let enough of
    # the cone through to catch a second, fainter line on the flutes.
    notch=hues.color_ramp.elements.new((.53,.69,.57,.46,.71)[i-1])
    notch.color=(.89,.74,.57,1.)
    edge=hues.color_ramp.elements.new(notch.position-.19)
    edge.color=(1.24,1.04,.86,1.)
    link(slit,hues.inputs[0])
    out=nt.nodes['Emission']
    out.location=(56.,68.)
    next(n for n in nt.nodes if n.type=='OUTPUT_LIGHT').location=(281.,68.)
    link(hues.outputs[0],out.inputs['Color'])
    return cross.inputs[1]


# Physical starts are from the stack's flight report. The light below a
# generator in the interval before gas rolls over the lip is inferred.
def chamber(i):
    dt=base.GLOW[i-1]-base.START[i-1]
    # delta time, power, radius off axis, z, angular travel, source radius
    return ((0.,0.,.81,1.90,-.17,.16),
            (.011,24.,.87,1.87,-.15,.16),
            (.042,42.,.96,1.80,-.12,.18),
            (.094,32.,1.01,1.75,-.10,.19),
            (.206,23.,1.02,1.63,-.056,.23),
            (.331,26.,1.03,1.54,-.02,.24),
            (.452,23.,1.06,1.46,.04,.25),
            (.608,30.,1.10,1.38,.056,.26),
            (.723,28.,1.08,1.32,.089,.24),
            (.784,32.,1.12,1.30,.096,.25),
            (.918,36.,1.12,1.21,.17,.28),
            (1.039,32.,1.075,1.13,.19,.26),
            (1.22,41.,1.17,.92,.27,.29),
            (dt-.058,48.,1.12,.57,.38,.35),
            (dt+.029,55.,.94,.34,.39,.36),
            (dt+.086,38.,.78,.18,.38,.42),
            (dt+.245,0.,.64,.18,.34,.45))


def percussion():
    return ((0.,0.,.93,.24,.015,.21),(.014,31.,1.02,.21,.06,.23),
            (.042,26.,.87,.184,.11,.28),(.067,16.,.56,.19,.13,.32),
            (.096,22.,.19,.32,.17,.32),(.127,17.,-.26,.29,.05,.30),
            (.154,29.,-.74,.24,-.08,.29),(.179,33.,-1.,.24,-.15,.27),
            (.211,25.,-.78,.22,-.21,.26),(.249,16.,-.58,.185,-.26,.30),
            (.312,12.,-.37,.14,-.22,.36),(.368,13.,.27,.12,-.17,.33),
            (.414,8.,.52,.11,-.04,.32),(.538,2.,.71,.11,.11,.22),
            (.758,0.,.72,.11,.11,.20))


def light(c,group,i):
    """Energy, spread and wander of one effective luminous centre per bore.
    Do not change exposure or move the common bounce rig here."""
    name='SPARK_LAMP_Extension.'+str(i)
    d=bpy.data.lights.new(name,'POINT')
    l=bpy.data.objects.new(name,d)
    c.objects.link(l)
    l.parent=group
    d.use_custom_distance=True
    d.cutoff_distance=2.84
    d.cycles.max_bounces=1
    rng=random.Random(SEED*3+i)
    a=port_angle(i)
    bang=base.SID=='S1'
    keys=percussion() if bang else chamber(i)
    start=base.CAP if bang else group['command_T']
    angle=a if bang else math.radians((202.,181.,154.,142.,173.)[i-1])
    sense=(-1)**i
    gain=(1.31,.81,.79,.90,.62)[i-1] if bang else (.93,1.,.94,.92,1.)[i-1]
    slot=mask(d,angle+rng.uniform(-.09,.09),rng.uniform(.32,.49),rng.uniform(2.66,2.83),i)
    if bang:
        # Vary the grazing angle as each discharge crosses the opening.
        # Irregularly spaced peaks follow the two bites in the charge.
        twitch=random.Random(SEED*17+i)
        for dt in (0.,.016,.034,.052,.079,.104,.134,.147,.162,.181,
                   .193,.211,.233,.267,.312,.347,.369,.395,.428,.519):
            tilt=twitch.uniform(-.24,.37)
            slot.default_value=(-tilt*math.sin(angle),tilt*math.cos(angle),
                                math.sqrt(1.-tilt*tilt))
            slot.keyframe_insert('default_value',frame=base.frame_at(start+dt))
    # The five incandescent centres do not travel in lockstep. Let the
    # smaller, deeper centre bell gather light on a wider arc at full flow.
    pulse=random.Random(SEED*49+i)
    previous=None
    for dt,power,radial,z,phi,size in keys:
        if bang:
            if dt>.034: dt+=rng.uniform(-.004,.004)
            # Start next to the near socket and let the returning flash
            # travel farther across the bore as the second front spits.
            radial*=.75 if radial<0. else 1.07
            z+=.058
        else:
            progress=min(1.,max(0.,(dt-.46)/.98))
            radial*=(1.029,.942,1.012,1.042,1.073)[i-1]
            z+=(.126,-.076,-.12,.205,-.096)[i-1]
            phi*=(-1.88,1.02,.66,.92,.89)[i-1]
            size*=(.84,1.025,.98,.92,.81)[i-1]
            if i==5:
                radial+=.125*progress
                z+=.093*progress
                size-=.048*progress
            # Keep the effective sphere inside the conical liner, even
            # where the high side narrows fast, allowing for its drift.
            radial=min(1.355,radial,1.85-.31*z-size-.056)
        if not bang and .12<dt<1.34: dt+=rng.uniform(-.031,.03)
        f=base.frame_at(start+dt)
        bearing=angle+phi*sense+rng.uniform(-.04,.04)
        radial*=rng.uniform(.975,1.025)
        pos=Vector((math.cos(bearing)*radial,math.sin(bearing)*radial,z))
        if not bang and previous is not None and .08<dt<1.49:
            # The first hot pocket shifts between feeds. Vary the
            # incidence on adjacent tubes without stroking the wattage.
            prev,fr=previous
            fraction=pulse.uniform(.41,.67)
            l.location=prev.lerp(pos,fraction)+Vector((
                pulse.uniform(-.049,.044),pulse.uniform(-.079,.088),
                pulse.uniform(-.074,.089)))
            l.keyframe_insert('location',frame=fr+(f-fr)*fraction)
        l.location=pos
        l.keyframe_insert('location',frame=f)
        previous=(pos,f)
        bias=1. if bang else (1.01,.81,1.02,.87,1.18)[i-1]
        d.energy=min(55.,power*gain*rng.uniform(.88,1.08)*bias)
        d.shadow_soft_size=size
        heat=(.215+.174*power/35. if bang else .114+.103*power/45.)*rng.uniform(.86,1.11)
        if not bang:
            heat*=(.85,1.03,.82,1.13,1.27)[i-1]
            heat*=.94+.11*progress
        d.color=(1.,heat,.56*heat**2.)
        for key in ('energy','shadow_soft_size','color'):
            d.keyframe_insert(key,frame=f)


def metal(m,tag):
    """Shared three temperature grades. Object RGB and alpha store cooling
    colour and normalized power. A newly broken face is brightest at the
    leading end, the thin part of the shaving chills almost immediately.
    """
    m.name='SPARK_EMIT_'+tag
    m.cycles.emission_sampling='NONE'
    nt=m.node_tree
    nt.nodes.clear()
    node,link=nt.nodes.new,nt.links.new
    tex=node('ShaderNodeAttribute')
    tex.attribute_name='SPARK_Heat'
    tex.location=(-1110.,400.)
    gradient=node('ShaderNodeValToRGB')
    gradient.location=(-700.,380.)
    ramp=gradient.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].color=(.004,.00015,.00003,1.)
    ramp.elements[1].color=(.39,.16,.045,1.)
    for x,r,g,b in ((.26,.037,.002,.0004),(.50,.215,.06,.005),
                    (.675,.59,.30,.083),(.84,1.,1.,1.),(.939,.94,.80,.48)):
        ramp.elements.new(x).color=(r,g,b,1.)
    link(tex.outputs['Fac'],gradient.inputs[0])
    info=node('ShaderNodeObjectInfo')
    info.location=(-670.,64.)
    product=node('ShaderNodeVectorMath')
    product.operation='MULTIPLY'
    product.location=(-360.,360.)
    link(info.outputs['Color'],product.inputs[0])
    link(gradient.outputs[0],product.inputs[1])
    power=node('ShaderNodeMath')
    power.operation='MULTIPLY'
    power.location=(-360.,84.)
    power.inputs[1].default_value=GRADE[tag]
    link(info.outputs['Alpha'],power.inputs[0])
    heat=node('ShaderNodeEmission')
    heat.location=(-116.,273.)
    link(product.outputs[0],heat.inputs[0])
    link(power.outputs[0],heat.inputs[1])
    out=node('ShaderNodeOutputMaterial')
    out.location=(92.,273.)
    link(heat.outputs[0],out.inputs['Surface'])
    return m


def shaving(m,j,tag):
    """Torn grain in local +Z flight, keyed and instanced without modifiers."""
    rng=random.Random(SEED*7+j)
    n=4+j%3
    twist=rng.uniform(-.42,.42)
    skew=rng.uniform(.05,.85)
    flatten=rng.uniform(.42,.97)
    # Different kinds of breakup. Angular flakes, an eroded neck left
    # by a split, narrow straight needles and more rounded molten heads.
    # Reduce the area of the hottest part on the very slender pieces.
    kind=j%4
    outline=((.63,.95,.57),(.78,.46,1.),(.53,.72,.44),(.43,.89,.82))[kind]
    if kind==0: flatten*=.68
    if kind==2: skew*=.43
    tip=(.11,.07,.18,.14)[kind]
    verts=[(skew*.92,-.21,tip-1.)]
    faces=[]
    for z,wide in zip((rng.uniform(-.65,-.44),rng.uniform(-.27,-.11),
                       rng.uniform(-.029,.042)),outline):
        for k in range(n):
            a=math.tau*k/n+twist*z+rng.uniform(-.1,.1)
            r=wide*rng.uniform(.72,1.16)
            verts.append((r*math.cos(a)-z*skew,
                          r*flatten*math.sin(a),z+rng.uniform(-.018,.018)))
    verts.append((-.28*skew,.16,tip))
    for k in range(n):
        i=k+1
        j2=(k+1)%n+1
        faces.extend([(0,j2,i),(i,j2,n+j2,n+i),
                      (n+i,n+j2,2*n+j2,2*n+i),(2*n+i,2*n+j2,len(verts)-1)])
    me=bpy.data.meshes.new('SPARK_Filing.'+tag+str(j+1))
    me.from_pydata(verts,[],faces)
    # Each cut has a different heat profile. The oxidized margin is
    # cooler on one side, the tip on the other may still be yellow.
    heat=me.attributes.new('SPARK_Heat','FLOAT','POINT')
    bias=rng.uniform(-.17,.16)
    slope=rng.uniform(.68,1.22)
    for k,((x,y,z),h) in enumerate(zip(verts,heat.data)):
        t=.848+slope*z+x*bias+rng.uniform(-.105,.088)
        if kind==1 and 1<=k<=n: t+=.176  # hot scale beyond the neck
        if kind==1 and n<k<=2*n: t-=.316
        if kind==0 and k>2*n and y>0.: t-=.142
        if kind==2 and k>2*n: t-=.087
        h.value=min(1.,max(0.,t))
    me.materials.append(m)
    me.update()
    return me


def tablet(m,j):
    """Plug of pyrotechnic compound in the 28 mm deep socket.
    Broken exposed face, with a few hot spots inside a cooling rind.
    """
    rng=random.Random(SEED*41+j)
    n=13
    verts=[]
    faces=[]
    mask=[]
    # +Z is the discharge axis. Anchor against the back of the cup.
    for h,(r,z,t) in enumerate(((.0156,-.0285,.04),(.0157,-.008,.13),
                                 (.014,-.003,.39),(.009,.001,.68),
                                 (.004,.002,.81))):
        for k in range(n):
            a=math.tau*k/n+rng.uniform(-.13,.13)
            radius=r*rng.uniform(.76,1.19)
            offset=rng.uniform(-.0032,.0032) if h>1 else 0.
            verts.append((radius*math.cos(a),.92*radius*math.sin(a),z+offset))
            mask.append(min(.96,max(.01,t+rng.uniform(-.35,.23))))
            if h:
                ix=(h-1)*n+k
                nxt=(h-1)*n+(k+1)%n
                faces.extend(((ix,nxt,nxt+n),(ix,nxt+n,ix+n)))
    faces.append(tuple(reversed(range(n))))
    verts.append((0.,0.,.00072))
    mask.append(.89)
    for k in range(n):
        faces.append((4*n+k,4*n+(k+1)%n,5*n))
    me=bpy.data.meshes.new('SPARK_Compound.'+str(j+1))
    me.from_pydata(verts,[],faces)
    heat=me.attributes.new('SPARK_Heat','FLOAT','POINT')
    heat.data.foreach_set('value',mask)
    me.materials.append(m)
    me.update()
    return me


def library(grains):
    """Replace only the generic ball meshes. Reuse the three shared materials."""
    raw={}
    for ob in grains:
        m=ob.data.materials[0]
        raw[m]=m.name.rsplit('.',1)[-1]
    meshes={}
    for m,tag in raw.items():
        metal(m,tag)
        meshes[tag]=[shaving(m,j,tag) for j in range(SHAPES)]
    contact=meshes['Hot'][0].materials[0].copy()
    contact.name='SPARK_EMIT_Contact'
    meshes['Contact']=[tablet(contact,j) for j in range(TABLETS)]
    return meshes


def curves(action,path,times,values):
    """Linear keys, in local capture frames. A grain has no simulation state."""
    for j,vs in enumerate(zip(*values)):
        f=action.fcurves.find(path,index=j)
        if f is None:
            f=action.fcurves.new(data_path=path,index=j)
        pts=f.keyframe_points
        pts.clear()
        pts.add(len(times))
        pts.foreach_set('co',[x for pair in zip(times,vs) for x in pair])
        pts.foreach_set('interpolation',[1]*len(times))
        f.update()


def charge(c,parent,meshes,generator,i,k):
    """Hot composition only. The generator pair stays *inside* the shared
    turbine case and influences the reflected-light cue, never a visible jet.
    The extension grain burns down to a few hot points at the lining.
    """
    tag='Amber' if generator else 'Contact'
    kind='Initiator' if generator else 'Tablet'
    mesh=meshes[tag][(i*2+k)%len(meshes[tag])]
    obj=bpy.data.objects.new('SPARK_'+kind+'.%d.%d'%(i,k+1),mesh)
    c.objects.link(obj)
    obj.parent=parent
    if generator:
        obj.scale=(.016,.017,.091)
        obj.rotation_euler=(0.,math.pi,0.)
    else:
        toward=Vector((-parent.location.x,-parent.location.y,-PORT_SLOPE*PORT_R))
        obj.rotation_euler=toward.to_track_quat('Z','Y').to_euler()
    obj.visible_shadow=False
    obj.visible_diffuse=not generator
    obj.visible_camera=not generator
    rng=random.Random(SEED*9+13*i+k)
    a=bpy.data.actions.new(obj.name+'.Burn')
    if base.SID=='S1':
        offsets=(0.,.005,.022,.053,.09,.129,.148,.164,.176,.19,.211,.25,.284,.35,.38,.42,.59)
        values=(.018,.83,1.,.34,.43,.16,.43,.77,.9,.35,.27,.042,.024,.009,.005,.001,0.)
        start=base.CAP
        offsets=(-.001,)+offsets
        values=(0.,)+values
    else:
        offsets=(0.,.03,.11,.31,.57,.93,1.33,1.50,1.60,1.76)
        values=(0.,.36,.18,.11,.15,.21,.59,.81,.14,0.) if generator else (0.,0.,0.,0.,0.,0.,0.,0.,.23,0.)
        start=base.START[i-1]
    level=.88 if generator or i==1 else .29
    if not generator and base.SID=='S1':
        # Ignition at the cap pull. Granules in the seat take in a series
        # of short bites. The last spit at six ports exposes a fresh face.
        fan=(i-1)*2+k
        late=LATE.get(fan,.22)+FAN_DELAY[fan]
        pulse=random.Random(3512+fan)
        def burn(dt):
            # Individual ignition fronts, followed by afterheat in the cup.
            peaks=((.008,.013,.88),(.060,.008,.38),(.135,.019,.60),
                   (.171,.012,.79),(late,.009,.43 if fan in LATE else .19))
            power=sum(a*math.exp(-((dt-t)/width)**2) for t,width,a in peaks)
            ash=.146*math.exp(-dt*8.6)+.028*max(0.,1.-dt/.35)
            return min(1.,(power+ash)*pulse.uniform(.52,1.28))
        offsets=(-.0006,0.)+tuple(.003+u*.0045 for u in range(110))
        values=(0.,.029)+tuple(burn(t) for t in offsets[2:])
        level*=.68
    colors=[(1.,.096+.34*v,.006+.149*v,min(1.,level*v*rng.uniform(.66,1.19))) for v in values]
    curves(a,'color',[base.frame_at(start+dt) for dt in offsets],colors)
    obj.animation_data_create().action=a
    return obj


def sample(obj):
    """Recover launch speed, drag and duration from the *shared* solution.
    Samples satisfy P(t) = p + gt/k + (v-g/k)(1-exp(-kt))/k. The ratios
    of successive horizontal steps give the damping exactly. Keep these
    particular grains, including their seed, mass, direction and grade.
    """
    fs=obj.animation_data.action.fcurves
    x,y,z=(fs.find('location',index=j).keyframe_points for j in range(3))
    p=Vector((x[0].co.y,y[0].co.y,z[0].co.y))
    u=Vector((x[1].co.y,y[1].co.y,z[1].co.y))-p
    w=Vector((x[2].co.y,y[2].co.y,z[2].co.y))-p-u
    dt=(x[1].co.x-x[0].co.x)/base.RATE
    drag=-math.log(w.xy.length/u.xy.length)/dt
    terminal=GRAVITY/drag
    v=terminal+(u-terminal*dt)*(drag/-math.expm1(-drag*dt))
    life=(x[-1].co.x-x[0].co.x)/base.RATE
    radius=max(k.co.y for k in fs.find('scale',index=0).keyframe_points)
    return p,v,drag,life,radius


def worldline(p,v,drag,t):
    terminal=GRAVITY/drag
    decay=math.exp(-drag*t)
    dv=v-terminal
    return p+terminal*t+dv*((1.-decay)/drag),terminal+dv*decay


def contact(pt):
    """Keep the very last cinders away from the liner, the ridge and adjacent
    blankets. Allow for the overlaps on the outside of the F-1 insulation.
    """
    if max(abs(pt.x),abs(pt.y))>LIMIT or pt.z<base.APRON_Z+.08 or pt.z>4.28:
        return True
    if pt.z>-.045:
        for x,y in base.F1_XY:
            if math.hypot(pt.x-x,pt.y-y) < 1.987-.172*pt.z: return True
    return False


def path(p,v,drag,life):
    out=[]
    steps=max(4,math.ceil(life*72.))
    for j in range(steps+1):
        dt=life*j/steps
        xyz,vel=worldline(p,v,drag,dt)
        if not out or (v.z<0. and xyz.z>-.045):
            # Inward/downward shots begin inside their own bell.
            pass
        elif contact(xyz):
            break
        out.append((dt,xyz,vel))
    return out


def cool(obj,tag,t0,life,white,red,cinder,quench,gain,rng,crack=None):
    """Bright exposed cuts self-oxidize briefly. Cooling is continuous
    through yellow, orange and red to black, even if a frame is skipped.
    """
    hot={'Hot':.56,'Amber':.305,'Cinder':.119}[tag]
    green=hot*rng.uniform(.68,1.2)
    amp=gain*rng.uniform(.38,.87)
    # Slow-burning grains spit lemon gold and flare briefly as scale
    # tears away. A separate draw leaves the flight seeds unchanged.
    variation=random.Random(SEED*19+round(t0*432180.))
    if tag=='Amber' and variation.random()<.44:
        green*=1.68
        amp*=.77
    if tag=='Cinder':
        amp*=.68
        green*=variation.uniform(.54,.94)
    rate=rng.uniform(1.,2.34)
    if white:
        green,amp,rate=.72,1.,1.4
    elif red:
        green,amp,rate=.041,.29,1.27
    elif cinder:
        green,amp,rate=.048,.103,1.58
    color=[]
    stops=(0.,.038,.108,.216,.356,.49,.635,.776,.896,1.)
    for u in stops:
        g=green*(1.-.89*u)**1.54
        b=g**2*(.95 if white else .57)
        glow=amp*(1.-u)**rate*rng.uniform(.76,1.18)
        if not white and not red and not cinder:
            if u==.356 and variation.random()<.24:
                glow*=1.59
                g*=1.37
            if u==.635 and variation.random()<.36:
                glow*=.35
        if quench and u>.49: glow*=(1.0-u)**3
        if u==0.: glow*=.33
        color.append((1.,g,b,min(1.,glow)))
    if crack:
        # Two large grains shed a skin just before they go cold. The
        # glowing interior is visible for milliseconds, then reddens.
        u0,brightness=crack
        pulse=[(u0-.025,(1.,.095,.005,.061)),(u0+.016,(1.,.38,.084,brightness)),
               (u0+.051,(1.,.21,.031,brightness*.69)),(u0+.112,(1.,.098,.006,brightness*.31))]
        stops,color=zip(*sorted([(u,c) for u,c in zip(stops,color)
                                if u<u0-.025 or u>u0+.112]+pulse))
    curves(obj.animation_data.action,'color',[base.frame_at(t0+u*life) for u in stops],color)


def animate(o,track,r0,length,t0,rng,spin=False):
    o['release_T']=t0
    o['death_T']=t0+track[-1][0]
    o.visible_diffuse=False
    o.visible_shadow=False
    o.rotation_mode='QUATERNION'
    a=o.animation_data.action if o.animation_data else bpy.data.actions.new(o.name+".Flight")
    roll=rng.uniform(-math.pi,math.pi)
    rate=rng.uniform(-49.,67.)
    turn=rng.uniform(25.,61.) if spin else 0.
    qts=[]
    times=[]
    sizes=[]
    for dt,pt,v in track:
        times.append(base.frame_at(t0+dt))
        q=v.to_track_quat('Z','Y') @ Quaternion((0,0,1),roll+rate*dt)
        if spin: q=q @ Quaternion((1,0,0),turn*dt)
        if qts and q.dot(qts[-1])<0: q.negate()
        qts.append(q)
        alive=min(1.,dt/.004,(track[-1][0]-dt)/.03)
        width=(1.-.25*dt/track[-1][0])*alive*r0
        sizes.append((width,width,length*alive*(.45+.55*v.length/track[0][2].length)))
    curves(a,'location',times,[x[1] for x in track])
    curves(a,'rotation_quaternion',times,qts)
    curves(a,'scale',times,sizes)
    if not o.animation_data: o.animation_data_create().action=a


def fragment(c,root,name,mesh,engine,side):
    """A linked mesh and a private flight action, in the shared world axes."""
    o=bpy.data.objects.new('SPARK_'+name,mesh)
    c.objects.link(o)
    o.parent=root
    o['engine']=engine
    o['source']=1+side
    return o


def split(c,root,meshes,t0,track,rng,radial_length,index):
    """A sliver separates in flight, inheriting the motion of the parent."""
    dt,pos,vel=track[int(rng.uniform(.16,.42)*(len(track)-1))]
    nev=vel*rng.uniform(.63,.91)+Vector((rng.uniform(-2,2),rng.uniform(-2,2),rng.uniform(-2,2)))
    part=path(pos,nev,rng.uniform(3.2,7.7),rng.uniform(.074,.21))
    if len(part)<3: return
    port=index//(FIRST//2)
    o=fragment(c,root,'Spall.%02d'%index,rng.choice(meshes['Amber']),port//2+1,port%2)
    animate(o,part,radial_length*.67,radial_length*6.,t0+dt,rng)
    cool(o,'Amber',t0+dt,part[-1][0],False,False,False,False,.85,rng)


def sort_sources(particles):
    """Two fans per nozzle, or later flecks entrained around the exit."""
    groups={}
    for o in particles:
        xy=o.location.xy
        i=min(range(ENGINES),key=lambda i:(xy-Vector(base.F1_XY[i])).length_squared)
        a=port_angle(i+1)
        radius=xy-Vector(base.F1_XY[i])
        side=int(radius.dot(Vector((math.cos(a),math.sin(a))))<0)
        groups.setdefault((i+1,side),[]).append(o)
    return {k:sorted(v,key=lambda x:x['release_T']) for k,v in groups.items()}


def discharge(i,side,idx,t0,p,v,drag,life,rng,slant):
    """The two firing trains do not burn uniformly. Resolve short packets
    within the initial discharge and the late spitting of six ports.
    """
    aim=p.xy-Vector(base.F1_XY[i-1])
    aim.normalize()
    # Shared grains already lie on the finished flash-hole plane. Across
    # its broken face the fine spray departs from several separate points.
    face=random.Random(SEED*151+(i*2+side)*97+idx)
    tangent=Vector((-aim.y,aim.x,0.))
    inward=Vector((-aim.x,-aim.y,-PORT_SLOPE)).normalized()
    p+=tangent*face.uniform(-.007,.007)+inward.cross(tangent)*face.uniform(-.006,.006)
    p+=.003*inward
    fan=(i-1)*2+side
    delay=FAN_DELAY[fan]
    x=(t0-base.CAP-.006)/.209
    dt=0.
    if idx<8:
        dt=.001+.038*x
    elif idx<16:
        dt=.051+.103*(x-.18)
    elif idx<33:
        dt=.109+.137*(x-.36)
    elif idx<39:
        dt=.168+.29*(x-.75)
    elif fan in LATE:
        dt=LATE[fan]+.135*(x-.90)
    else:
        dt=.225+.175*(x-.89)
    t0=base.CAP+max(.0005,dt+delay+rng.uniform(-.004,.004))
    # A radially canted discharge, with gravity acting at full strength.
    v.z*=FAN_PITCH[fan]*rng.uniform(.80,1.08)
    if slant:
        v.xy=-aim*rng.uniform(12.,17.)+Vector((-aim.y,aim.x))*rng.uniform(-4.,7.)
        v.z=rng.uniform(-5.5,-3.)
        life=max(life,.28)
        drag=max(drag,2.1)
    if fan==0 and idx==24: v.z*=1.175
    if idx>=39:
        v*=rng.uniform(.56,.86)
        life=max(life,.30)
    # A few scraps pitch through the foreground on the way to the
    # ridge. Trajectories in metres per second, unaffected by the lens.
    if (fan,idx) in FLYING:
        vel,drag,life=FLYING[fan,idx]
        v=Vector(vel)
    return t0,p,v,drag,life


def entrained(i,j,t0,p,v,drag,life,rng):
    """At first flow some flecks are pulled down. Most are thrown outward
    and up, on the shared trajectories, leaving clear air between clusters.
    """
    lag=t0-base.GLOW[i-1]
    if j%4==0 or (i==5 and j<7):
        lag*=.37 if j<8 else .68
        p.z=-.095
        center=Vector((*base.F1_XY[i-1],0.))
        p.xy=center.xy+(p.xy-center.xy)*.856
        v.z=-abs(v.z)*1.45-4.
        v.xy*=1.37
        if i==5 and j<5:
            # A stronger sideways impulse at the very first opening.
            v.xy+=((p.xy-center.xy).normalized()*3.1)
            v.z*=.87
            lag+=.012*j
        life=max(life,.28)
    else:
        # Escape the turn at the lip before being caught by the upwash.
        p.z=-.175-rng.uniform(.015,.26)
        if j<6: lag*=.57
        # Keep the particles entrained in the recirculation outside
        # the lower band. The turning point depends on their pitch.
        center=Vector(base.F1_XY[i-1])
        axis=p.xy-center
        clear=max(0.,2.015-axis.length)
        dt=clear/max(1.,v.xy.dot(axis.normalized()))
        p.z=min(p.z,-.08-v.z*dt*.78)
        v.z*=.78
    return base.GLOW[i-1]+lag,p,v,drag,life


def strip(c,root,meshes,i,side,j,t0,p,v,drag):
    """Fragments pulled from a larger grain in the first turbulent kick.
    The trajectory of the mother determines the point of separation.
    """
    rng=random.Random(SEED*127+19*i+71*j+side)
    for k in range(SHEAR[i-1][j]):
        dt=rng.uniform(.005,.034)
        at,vi=worldline(p,v,drag,dt)
        if contact(at):continue
        velocity=vi*rng.uniform(.52,.91)
        velocity+=Vector((rng.uniform(-4.,4.),rng.uniform(-4.,4.),rng.uniform(-3.,5.)))
        piece=path(at,velocity,rng.uniform(2.9,6.2),rng.uniform(.103,.278))
        if len(piece)<4: continue
        tag=rng.choices(('Hot','Amber','Cinder'),(.54,.38,.08))[0]
        name='Shear.%d.%d.%d.%d'%(i,side,j,k)
        o=fragment(c,root,name,rng.choice(meshes[tag]),i,side)
        r=rng.uniform(.0022,.0057)
        animate(o,piece,r,r*rng.uniform(3.9,11.4),t0+dt,rng)
        cool(o,tag,t0+dt,piece[-1][0],False,False,False,False,1.04,rng)


def filings(c,root,particles,meshes):
    bang=base.SID=='S1'
    groups=sort_sources(particles)
    for (i,side),obs in sorted(groups.items()):
        fan=2*(i-1)+side
        rng=random.Random(SEED*23+fan)
        for j,o in enumerate(obs):
            p,v,drag,life,r=sample(o)
            t=o['release_T']
            n=fan*(FIRST//2)+j
            o['packet_index']=j
            white=bang and n in WHITES
            red=bang and n in REDS
            cinder=bang and n in CINDERS
            slant=bang and n in OBLIQUES
            quench=bang and fan in QUENCH and 9<=j<=13
            grade=o.data.materials[0].name[len('SPARK_EMIT_'):]
            tag='Hot' if white else 'Cinder' if cinder or red else grade
            variant=rng.randrange(SHAPES)
            o.data=meshes[tag][variant]
            if bang:
                t,p,v,drag,life=discharge(i,side,j,t,p,v,drag,life,rng,slant)
            else:
                t,p,v,drag,life=entrained(i,j,t,p,v,drag,life,rng)
            steps=path(p,v,drag,life)
            if len(steps)<3:
                o.hide_render=True
                o.hide_viewport=True
                continue
            o['engine']=i
            o['source']=side+1
            rad=r*(.54 if bang else 1.)*rng.uniform(.60,1.16)
            span=rng.uniform(4.8,13.2)*r if bang else rng.uniform(5.3,14.6)*r
            if variant in (1,3,6,11): span*=.49
            if not bang and i==5 and j<7:
                span=max(.055,span*1.35)
                rad=max(.0045,rad)
            if variant in (0,2,4,10): rad*=.72
            if bang:
                # Overcrank resolves a luminous sliver at the head of
                # the streak. Do not turn grazing shavings into big drops.
                if variant in (0,2,3,5,9,11): span*=1.37
                if i==1 and side==1: span*=1.12
                if variant in (2,6): span*=.83
                if white: rad*=.88
            if bang and i==1 and variant in (2,6,10) and not slant:
                # Thinner chips have less thermal mass. They lose their
                # white faces early, even where their sister grains blaze.
                rad*=.93
            if cinder: span=r*2.75
            if red: span=r*5.6
            if slant: span=rng.uniform(.079,.117)
            if bang and n==24: span*=.45
            if bang and (fan,j) in FLYING:
                span=r*4.9
                rad=min(.0029,max(.00183,rad))
                if j in (17,25): tag='Hot'
                o.data=meshes[tag][variant]
            level=(1.,.43,.57,.58,.29)[i-1] if bang else 1.29
            if bang and i==1 and variant in (2,6,10) and not slant:
                level*=.39
            if i!=1 and bang:
                rad*=.76
                span*=.66
            crack=None
            if bang and n in (51,61):
                # Their initial directions are almost along the line of
                # sight. Excessively long shards would expose a streak
                # in the wrong direction when their bearings change.
                rad=.0036 if n==51 else .00425
                span=.032 if n==51 else .041
                crack=shell(c,root,meshes,t,steps,n)
            animate(o,steps,rad,span,t,rng,spin=cinder)
            cool(o,tag,t,steps[-1][0],white,red,cinder,quench,level,rng,crack)
            if not bang and j<len(SHEAR[i-1]):
                strip(c,root,meshes,i,side,j,t,p,v,drag)
            if bang and n in SPLITS:
                split(c,root,meshes,t,steps,rng,rad,n)
            if bang and i==1:
                flake(c,root,meshes,t,steps,rad,side,n)


def shell(c,root,meshes,t0,track,index):
    """A few short-lived pieces part company with an oxidised grain
    as it breaks. Fan around the velocity, retaining the axial motion.
    """
    rng=random.Random(11933+index)
    count,age,power=(7,.638,.32) if index==51 else (4,.72,.49)
    t,p,v=track[round(age*(len(track)-1))]
    basis=v.to_track_quat('Z','Y')
    for k in range(count):
        a=rng.uniform(0.,math.tau)
        side=basis @ Vector((math.cos(a),math.sin(a),0.))
        vel=v*rng.uniform(.79,.99)+side*rng.uniform(.39,1.44)
        tr=path(p,vel,rng.uniform(3.6,12.9),rng.uniform(.063,.156))
        if len(tr)<3: continue
        tag='Cinder' if k%3==0 else 'Amber'
        o=fragment(c,root,'Scale.%02d.%d'%(index,k+1),rng.choice(meshes[tag]),1,1)
        r=rng.uniform(.0009,.0019)
        animate(o,tr,r,r*rng.uniform(3.6,8.5),t0+t,rng,spin=(k%3==1))
        cool(o,tag,t0+t,tr[-1][0],False,False,False,False,.85,rng)
    return t/track[-1][0],power


def flake(c,root,meshes,t0,track,r,side,index):
    """A porous fragment crumbles in flight. Keep its heavier centre on
    the original track. Its little incandescent scales peel off the back,
    fan on the first crack and fall behind because they take more drag.
    """
    if index not in SPLITS+OBLIQUES+REDS+(7,21,23,28,33,36,38,39,52,71,77,86):
        return
    rng=random.Random(SEED*91+index)
    # A split sheds a short packet moving together, while a long fast
    # grain leaves a broken red trace with much smaller lateral motion.
    burst=index in SPLITS
    red=index in REDS
    lifetime=track[-1][0]
    begin=rng.uniform(.016,.08) if burst else .009
    speed=rng.uniform(.74,1.73) if burst else rng.uniform(.18,.46)
    count=rng.randint(4,8) if burst else rng.randint(3,7)
    for k in range(count):
        u=k/count
        dt=begin+u*(.013 if burst else .14)
        if dt>.78*lifetime: break
        t,p,v=track[min(len(track)-2,round(dt*(len(track)-1)/lifetime))]
        direction=v.normalized()
        a=rng.uniform(0.,math.tau)
        out=direction.to_track_quat('Z','Y') @ Vector((math.cos(a),math.sin(a),0.))
        v=v*rng.uniform(.88,.997)+out*speed*rng.uniform(.45,1.2)
        drag=rng.uniform(4.7,13.1)
        tr=path(p,v,drag,rng.uniform(.054,.147))
        if len(tr)<3: continue
        tag='Cinder' if red or rng.random()<.40 else 'Amber'
        name='Peel.%02d.%d'%(index,k+1)
        o=fragment(c,root,name,rng.choice(meshes[tag]),1,side)
        radius=min(.0021,max(.00091,r*rng.uniform(.34,.72)))
        animate(o,tr,radius,radius*rng.uniform(3.6,12.),t0+t,rng)
        cool(o,tag,t0+t,tr[-1][0],False,red,False,False,.84 if burst else .52,rng)


def grit(c,root,meshes):
    """The powdered margins of the tablets shatter ahead of the large
    fragments. Resolve just a few thin branches on the near pair. Linked
    grains are sub-mm to 3 mm across, shorter lived and slow rapidly.
    """
    for fan,total in enumerate(GRIT):
        i=fan//2
        side=fan%2
        rng=random.Random(SEED*37+fan)
        az=port_angle(i+1,side)
        radial=Vector((math.cos(az),math.sin(az),0.))
        center=Vector((*base.F1_XY[i],PORT_Z))
        for j in range(total):
            f=j/total
            if f<.11:
                t=rng.uniform(.002,.017)
                speed=rng.uniform(13.,23.)
            elif f<.23:
                t=rng.uniform(.051,.071)
                speed=rng.uniform(11.,19.)
            elif f<.56:
                t=rng.uniform(.105,.15)
                speed=rng.uniform(9.,23.)
            elif f<.90:
                t=rng.uniform(.147,.188)
                speed=rng.uniform(8.,15.)
            else:
                t=LATE.get(fan,.22)+rng.uniform(-.01,.013)
                speed=rng.uniform(4.,11.)
            t+=base.CAP+FAN_DELAY[fan]
            aim=az+math.pi+rng.gauss(.14*side-.08,.36)
            pitch=rng.uniform(.19,.96)
            v=Vector((math.cos(aim)*speed,math.sin(aim)*speed,-speed*pitch))
            pos=center+radial*(PORT_R-rng.uniform(.002,.014))
            pos.z+=rng.uniform(-.009,.002)
            tr=path(pos,v,rng.uniform(5.,14.),rng.uniform(.061,.212))
            tag=rng.choices(('Hot','Amber','Cinder'),(.29,.55,.16))[0]
            name='Grit.%d.%d.%03d'%(i+1,side+1,j+1)
            o=fragment(c,root,name,rng.choice(meshes[tag]),i+1,side)
            r=rng.uniform(.00057,.00173)
            animate(o,tr,r,r*rng.uniform(1.9,15.5),t,rng)
            cool(o,tag,t,tr[-1][0],False,False,False,False,.93 if i==0 else .55,rng)


def powder(c,root,meshes):
    """Short cracks in the tablet edge, throwing loose powder from
    the same point in a much narrower cone than the heavy shards.
    """
    for side,epoch,count,bearing,pitch in (
            (1,.142,21,-.22,.38),(0,.211,36,.23,.79),(0,.226,13,-.27,.61)):
        rng=random.Random(SEED*133+count)
        a=port_angle(1,side)
        axis=Vector((math.cos(a),math.sin(a),0.))
        at=Vector((*base.F1_XY[0],PORT_Z))+axis*(PORT_R-.008)
        at.z-=.005
        for k in range(count):
            phi=a+math.pi+rng.gauss(bearing,.086)
            t=base.CAP+epoch+rng.uniform(-.006,.007)
            v=Vector((math.cos(phi),math.sin(phi),-rng.gauss(pitch,.10)))
            tr=path(at,v*rng.uniform(6.,14.),rng.uniform(6.,19.),rng.uniform(.036,.107))
            tag=rng.choices(('Amber','Hot','Cinder'),(.53,.15,.32))[0]
            name='Powder.%d.%02d'%(count,k+1)
            ob=fragment(c,root,name,rng.choice(meshes[tag]),1,side)
            r=rng.uniform(.00053,.00152)
            animate(ob,tr,r,r*rng.uniform(2.,8.),t,rng)
            cool(ob,tag,t,tr[-1][0],False,False,False,False,.91,rng)


def upturn(p,v,drag,life,up):
    """Spend a few milliseconds clearing the lip. Under the annulus,
    residue has enough inertia to cross the mixing layer, then turns up.
    Drag acts on velocity relative to the recirculating air.
    """
    out=[]
    steps=math.ceil(life*100.)
    for j in range(steps+1):
        dt=life*j/steps
        rise=min(1.,max(0.,(-p.z-.16)*2.8))
        u=up*rise
        out.append((dt,p,v))
        p,v=worldline(p,v-u,drag,life/steps)
        p+=u*(life/steps)
        v+=u
        if contact(p): break
    return out


def residue(c,root,meshes):
    """Flash of particles leaving the lower film slot on the first flow.
    At each scar a tiny packet of partly burnt compound breaks up over a
    few hundredths of a second. Its grains cool in the air beside the jet.
    """
    for i,lugs in enumerate(FLAKES,1):
        rng=random.Random(SEED*56+i)
        origin=Vector((*base.F1_XY[i-1],0.))
        for k,count in enumerate(lugs):
            a=port_angle(i,k)+rng.uniform(-.88,.88)
            t0=base.GLOW[i-1]+rng.uniform(.007,.027)+.036*k
            tang=rng.uniform(-10.,10.)
            lift=rng.uniform(3.,8.)
            for j in range(count):
                phi=rng.gauss(a,.147)
                direction=Vector((math.cos(phi),math.sin(phi),0.))
                radial=direction*rng.uniform(9.,25.)
                axis=Vector((-direction.y,direction.x,0.))
                v=radial+axis*rng.gauss(tang,9.1)
                v.z=-rng.uniform(9.,19.)
                p=origin+direction*rng.uniform(1.696,1.78)
                p.z=-.083
                wind=direction*rng.uniform(.08,2.2)+axis*rng.uniform(-.6,.6)
                wind.z=lift*rng.uniform(.35,1.22)
                t=t0+.053*rng.random()**1.78
                # Oxidised porous crumbs turn earlier than dense fragments.
                porous=random.Random(SEED*79+i+7*k+17*j)
                mass=porous.random()**2
                v.z*=.42+.91*porous.random()+.24*mass
                drag=rng.uniform(6.4,11.6)+8.*(1.-mass)**4
                part=upturn(p,v,drag,rng.uniform(.174,.315),wind)
                if len(part)<5: continue
                tag=rng.choices(('Hot','Amber','Cinder'),(.68,.24,.08))[0]
                name='Residue.%d.%d.%02d'%(i,k+1,j)
                o=fragment(c,root,name,rng.choice(meshes[tag]),i,k%2)
                r=rng.uniform(.0045,.0092)*(.86+.4*mass)
                animate(o,part,r,r*rng.uniform(2.4,7.9),t,rng)
                cool(o,tag,t,part[-1][0],False,False,False,False,1.1+1.05*porous.random(),rng)


# Clusters released by the turn around the bottom edge. Angles in the
# engine plane run from +X toward +Y in degrees.
# (bearing, time after first flow, number carried off, tangential velocity)
SCATTER=(
    ((76,.036,28,-6.),(-58,.076,19,5.),(15,.123,24,7.)),
    ((-125,.074,18,3.),(84,.045,27,-7.)),
    ((-20,.031,39,-8.),(-101,.093,23,6.)),
    ((-62,.053,41,8.),(65,.081,20,1.),(-158,.126,22,6.)),
    ((-74,.006,53,-3.),(61,.025,43,8.),(-128,.043,24,1.),
     (147,.084,26,-7.),(-34,.112,37,5.),(86,.142,21,-4.)))


def sweep(c,root,meshes):
    """At first flow hot scales clear the lip in packets. The outside
    shear layer catches fine pieces and bends them up into the gap while
    the denser ones dive. No material added to the jet or the deck.
    """
    for i,packets in enumerate(SCATTER,1):
        for k,(bearing,lag,count,swirl) in enumerate(packets):
            rng=random.Random(11629+37*i+17*k)
            radius=rng.uniform(1.69,1.76)
            depth=rng.uniform(13.,22.)
            angle=math.radians(bearing)
            origin=Vector((*base.F1_XY[i-1],-.059))
            for j in range(count):
                # A compact scar throws a tangential spray with a much
                # wider angle than the eroded patch that produced it.
                a=rng.gauss(angle,.062)
                out=Vector((math.cos(a),math.sin(a),0.))
                side=Vector((-out.y,out.x,0.))
                p=origin+out*(radius+rng.uniform(-.036,.037))
                v=out*rng.uniform(8.,23.)+side*rng.gauss(swirl,5.6)
                dense=rng.random()**2
                v.z=-depth*rng.uniform(.61,1.43)-7.*dense
                lift=out*rng.uniform(1.,7.)+side*rng.gauss(swirl*.52,2.9)
                lift.z=rng.uniform(2.3,10.6)
                drag=rng.uniform(6.1,11.5)-3.6*dense
                tr=upturn(p,v,drag,rng.uniform(.22,.397),lift)
                if len(tr)<6: continue
                t=base.GLOW[i-1]+lag+.062*rng.random()**2
                if base.frame_at(t)>base.N+1: continue
                tag=rng.choices(('Hot','Amber','Cinder'),(.59,.34,.07))[0]
                name='Sweep.%d.%d.%02d'%(i,k+1,j)
                o=fragment(c,root,name,rng.choice(meshes[tag]),i,k%2)
                r=rng.uniform(.0027,.0067)*(1.+dense*.42)
                animate(o,tr,r,r*rng.uniform(2.2,6.1),t,rng,spin=rng.random()<.18)
                cool(o,tag,t,tr[-1][0],False,False,False,False,
                     rng.uniform(1.14,2.36),rng)


def build():
    c=base.package('SPARK')
    if base.SID not in ('S1','S2'):
        return
    root=shared.igniters('SPARK_Pyro',seed=SEED,**base.window())
    base.collect(root,'SPARK')
    root['initial']=ENGINES*FIRST
    root['late']=ENGINES*SECOND
    # The shared sampler has culled trajectories outside this shot and
    # contacts shorter than 64 ms. Do not repeat them beyond the cut.
    particles=list(root.children)
    root['primary_in_shot']=len(particles)
    meshes=library(particles)
    filings(c,root,particles,meshes)
    if base.SID=='S1':
        grit(c,root,meshes)
        powder(c,root,meshes)
    else:
        residue(c,root,meshes)
        sweep(c,root,meshes)
    for i,xy in enumerate(base.F1_XY,1):
        group=sources(c,root,i,xy,meshes)
        light(c,group,i)
