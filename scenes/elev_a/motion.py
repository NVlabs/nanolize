"""Ambient action on the sea anchor. Positions in metres, local clock 24 fps.
The installation clock, ship movements and all departure cues belong to the set.
"""
import bpy
import math
import random
from math import pi, sin, cos, tau
from mathutils import Vector
import base
import shared

_STEP = 24.0

def _static(ob):
    if not ob or ob.animation_data or ob.constraints or ob.hide_render:
        return False
    if ob.data and (ob.data.animation_data or getattr(ob.data,'shape_keys',None)):
        return False
    return not ob.parent or _static(ob.parent)

def _linear(owner):
    ad=owner.animation_data
    if ad and ad.action:
        for curve in ad.action.fcurves:
            for k in curve.keyframe_points:
                k.interpolation='LINEAR'
            curve.extrapolation='LINEAR'

def _put(label,data=None,parent=None,p=(0,0,0)):
    o=bpy.data.objects.new('MO_'+label,data)
    bpy.data.collections['MO'].objects.link(o)
    o.parent=parent
    o.location=p
    return o

def _spot(label,pos,rgb,power,angle,soft,parent=None):
    d=bpy.data.lights.new('MO_'+label,'SPOT')
    d.spot_size=math.radians(angle)
    d.spot_blend=.82
    d.color=rgb
    d.energy=power
    d.shadow_soft_size=soft
    d.cycles.max_bounces=1
    return _put(label,d,parent,pos)

def _aim(ob,direction):
    ob.rotation_euler=Vector(direction).to_track_quat('-Z','Y').to_euler()

def _bulb(m,colour,level):
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Emission Color'].default_value=(*colour,1.)
    p.inputs['Emission Strength'].default_value=level
    m.cycles.emission_sampling='NONE'
    return p.inputs['Emission Strength']

def _axle(b,x,r,y,tyre,steel,hub,seed):
    """Mount paired wheel meshes, keeping radial marks on the wheel."""
    parent=b.empty('Axle',(x,0,r-.006),b.root)
    parts=shared._Fittings(b)
    for side in (-1,1):
        def rim(u,v,rad,mat,n=24):
            parts.rod(mat,(0,(y+u*r)*side,0),(0,(y+v*r)*side,0),rad*r,n)
        rim(-.82,-.074,1.,tyre)
        rim(-.08,-.026,.953,tyre)
        rim(-.035,0.,.627,steel)
        rim(-.001,.023,.466,hub)
        rim(.021,.085,.237,steel)
        for j in range(6):
            a=tau*j/6+seed
            u,v=.352*r*cos(a),.352*r*sin(a)
            parts.rod(steel,(u,(y+.022*r)*side,v),(u,(y+.064*r)*side,v),.062*r,6)
    for m,(v,f,s) in parts.groups.items():
        obj=b.mesh('Rim',v,f,m,parent=parent)
        obj.data.polygons.foreach_set('use_smooth',s)
    return parent

def _crossing():
    """Low electric service lorry. The far rail intermittently hides its lights."""
    bridge=bpy.data.objects.get('RING_Link 226')
    if not _static(bridge) or bridge.type!='MESH' or max(p[0] for p in bridge.bound_box)<137:
        return 0
    b=shared._Build('MO_Link ','Night maintenance',(0,0,0),(0,0,pi))
    b.collection=bpy.data.collections['MO']
    b.root.parent=bridge
    # Outboard lane, travelling southeast. Local +X points down the road.
    for f in range(-3,222,2):
        t=(f-1)/_STEP
        x=115.-6.35*t+.035*t*t
        d=x-110.4
        bump=math.exp(-.7*d*d)*sin(2.4*d)
        b.root.location=(x,1.12+.055*sin(1.2*t),base.BRIDGE_Z+.008+.016*bump)
        b.root.rotation_euler.y=.0037*sin(4.1*t)+.007*bump
        b.root.keyframe_insert('location',frame=f)
        b.root.keyframe_insert('rotation_euler',index=1,frame=f)
    g=shared._Fittings(b)
    steel=b.mat('Worn frame','#54565A',.52)
    tyre=b.mat('Rubber','#16191C',.03,.59)
    ivory=b.mat('Cab paint','#D6CDB7',.17,.27)
    ochre=b.mat('Bed','#C58235',.2,.35)
    glass=b.mat('Smoked blue glass','#203141',.38,.18)
    cargo=b.mat('Oiled canvas','#505F5B',.08,.46)
    _bulb(glass,(1.,.51,.242),.101)
    rear=b.mat('Tail lamps','#B62D13')
    _bulb(rear,(1.,.036,.009),1.6)
    beam=b.mat('Beam','#E3E8DB')
    _bulb(beam,(1.,.843,.688),4.)
    amber=b.mat('Roof amber','#C8761D')
    a=_bulb(amber,(1.,.376,.048),1.)
    for f in range(-3,222,2):
        a.default_value=.44+4.7*((1+cos(.382*f+.57))*.5)**4
        a.keyframe_insert('default_value',frame=f)
    g.block(tyre,(0,0,.68),(7.5,1.91,.51))
    g.block(steel,(-1.27,0,1.01),(5.1,2.3,.19))
    g.block(ochre,(-1.21,0,1.33),(5.,2.3,.49))
    g.block(cargo,(-1.34,0,1.72),(4.53,2.11,1.14))
    g.block(cargo,(-1.34,0,2.34),(4.42,1.72,.13))
    for x in (-3.11,-1.45,.38):
        g.block(tyre,(x,0,1.91),(.08,2.135,1.03))
    g.block(ivory,(2.48,0,1.32),(2.1,2.23,1.23))
    g.block(steel,(2.53,0,.81),(2.2,2.31,.24))
    g.block(glass,(2.39,0,2.29),(1.98,2.18,.93))
    g.block(ivory,(2.36,0,2.82),(2.15,2.29,.17))
    g.block(steel,(2.02,0,2.97),(.3,1.48,.17))
    g.block(amber,(2.02,0,3.12),(.28,1.15,.18))
    wheels=[_axle(b,x,.484,1.127,tyre,steel,ochre,x) for x in (-2.98,-1.76,2.55)]
    for f in (-2,42,86,130,174,222):
        t=(f-1)/_STEP
        for axle in wheels:
            axle.rotation_euler.y=(6.35*t-.035*t*t)/.484
            axle.keyframe_insert('rotation_euler',index=1,frame=f)
    for sign in (-1,1):
        y=sign*1.1
        for x in (1.46,3.28):
            g.block(ivory,(x,y,2.33),(.15,.1,.91))
        # Narrow quarter light, sill, seat back and half-drawn cab visor.
        g.block(tyre,(1.895,y,2.33),(.078,.053,.81))
        g.block(tyre,(2.40,y,1.957),(1.717,.06,.062))
        g.block(steel,(2.33,y,2.682),(1.56,.054,.108))
        g.block(tyre,(2.165,.995*y,2.13),(.273,.032,.423),(0,-.22,0))
        g.block(tyre,(2.117,.995*y,2.402),(.167,.032,.187))
        g.block(steel,(1.759,1.023*y,1.805),(.226,.023,.072))
        for k in range(4):
            g.block(steel,(1.6+.096*k,1.02*y,1.278),(.041,.023,.212))
        g.rod(steel,(1.89,y,2.82),(1.74,y,3.39),.015,6)
        g.block(ochre,(2.45,y,1.62),(2.13,.066,.21))
        g.block(rear,(-3.8,y,1.1),(.22,.22,.21))
        g.block(beam,(3.533,y*.88,1.19),(.11,.43,.27))
        g.block(beam,(3.31,y,2.81),(.24,.18,.11))
        g.rod(steel,(3.205,y,2.64),(3.205,1.24*y,2.34),.047)
        g.block(tyre,(3.205,1.24*y,2.22),(.155,.128,.407))
        g.block(steel,(-1.26,1.06*y,1.58),(5.,.068,.075))
        for x in (-3.38,-1.74,-.31,.985):
            g.block(ivory,(x,1.056*y,1.406),(.508,.028,.121))
    g.done()
    light=_spot('Dipped beams',(3.69,.0,1.29),(1,.8,.62),316,52,.25,b.root)
    _aim(light,(1,-.21,-.117))
    base.collect(b.root,b.collection)
    return 1

def _leads():
    """Each suspended feeder's X axis passes through both glands."""
    n=0
    for o in bpy.context.scene.objects:
        if not o.name.startswith('HALL_Feeder ') or o.type!='CURVE' or not _static(o):
            continue
        pts=o.data.splines[0].points
        if len(pts)<3 or max(abs(p.co[i]) for p in (pts[0],pts[-1]) for i in (1,2))>.003:
            continue
        length=abs(pts[-1].co.x-pts[0].co.x)
        phase=(1.2+n*1.49)
        rest=o.rotation_euler.x
        for f in range(-4,225,4):
            t=f/_STEP
            angle=.092*sin(t*6.55/math.sqrt(length)+phase)+.046*sin(4.45*t+phase*.45)
            o.rotation_euler.x=rest+.043+angle*(.77+.23*cos(1.49*t-1.))
            o.keyframe_insert('rotation_euler',index=0,frame=f)
        n+=1
    return n

def _shuttle():
    """A loaded, driverless pallet carrier rolls down the transfer lane,
    heads in through the open west door and brakes short of the lift."""
    if not bpy.data.collections.get('HALL') or not bpy.data.collections.get('PORT'):
        return 0
    b=shared._Build('MO_Cart ','Apron carrier',(0,0,0),(0,0,0))
    b.collection=bpy.data.collections['MO']
    pad=b.mat('Rubber buffer','#1D2022',.04,.62)
    deck=b.mat('Side bumper','#875634',.28,.43)
    alum=b.mat('Machined lip','#89959B',.66,.276)
    enamel=b.mat('Steel hood','#434F58',.47,.284)
    lid=b.mat('Transit lid','#9CA29A',.31,.44)
    band=b.mat('Webbing strap','#493A2B',.03,.63)
    window=b.mat('Shield','#172128',.5,.18)
    reflector=b.mat('Reflective strip','#CCB580',.17,.35)
    bulb=b.mat('Opal headlamps','#F2DBCA',.035,.23)
    light=b.mat('Amber flash','#ED8A15',.037,.226)
    _bulb(bulb,(1,.69,.47),2.15)
    flash=_bulb(light,(1,.28,.029),.72)
    body=shared._Fittings(b)
    body.block(pad,(0,0,.288),(3.75,1.71,.297))
    b.box('Battery tray',(0,0,.594),(4.02,1.94,.39),deck,.064)
    b.box('Scale',(0,0,.843),(3.69,1.84,.102),enamel,.034)
    b.box('Spring guard',(2.,0,.46),(.268,2.,.233),pad,.07)
    body.block(alum,(2.135,0,.482),(.017,1.91,.067))
    b.box('Hood',(1.546,0,.936),(.811,1.847,.444),enamel,.046)
    b.box('Glazing',(1.559,0,1.246),(.683,1.746,.219),window,.052)
    b.box('Weather strip',(1.548,0,1.401),(.769,1.836,.106),deck,.024)
    b.box('Case',(-.481,0,1.471),(2.74,1.678,1.172),lid,.036)
    # Dented lip, closing dogs, hand slot, a few waybill remnants.
    import craft
    for idx,m in enumerate((enamel,deck,lid)):
        craft.vary(m,hue=.012,value=.28,rough=.18,scale=2.1,seed=21+idx)
    paper=b.mat('Consignment docket','#CABFA1',.02,.58)
    body.block(paper,(.896,-.476,1.735),(.015,.268,.2),(.07,0,0))
    body.block(paper,(-.473,-.847,1.586),(.306,.012,.227),(0,-.09,0))
    for j in range(7):
        body.block(enamel,(.905,-.56+j*.018,1.726),(.004,.006,.115),(.06,0,0))
    for j in range(3):
        for z in (1.122,1.878):
            body.block(alum,(.914,-.732+j*.732,z),(.053,.103,.207))
            body.block(enamel,(.946,-.732+j*.732,z),(.035,.056,.116))
    body.block(window,(.905,0,1.632),(.046,.338,.134))
    body.rod(alum,(.94,-.19,1.66),(.94,.19,1.66),.026,10)
    rng=random.Random(473)
    for _ in range(28):
        body.block(alum,(2.14,rng.uniform(-.897,.897),rng.uniform(.406,.54)),
                   (.004,rng.uniform(.012,.056),.009),(.16,0,0))
    body.block(enamel,(-.481,0,1.969),(2.764,1.698,.062))
    body.block(pad,(-.48,0,1.005),(2.776,1.701,.085))
    body.block(enamel,(-.48,0,2.056),(2.78,1.695,.039))
    body.block(alum,(-.48,0,2.082),(2.677,1.65,.024))
    for x in (-1.38,.516):
        body.block(band,(x,0,2.108),(.095,1.73,.024))
        for s in (-1,1):
            body.block(band,(x,.86*s,1.484),(.095,.026,1.238))
            body.block(alum,(x,.88*s,1.312),(.128,.027,.166))
    wheels=[_axle(b,x,.305,.977,pad,alum,enamel,x) for x in (-1.29,1.334)]
    for s in (-1,1):
        for j in range(6):
            body.block(enamel,(-1.75+j*.503,.84*s,1.465),(.044,.035,.972))
        for j in range(3):
            body.block(enamel,(1.993,s*.658-.118+j*.118,.959),(.01,.011,.126))
        body.block(reflector,(1.97,.943*s,.589),(.14,.035,.064))
        body.block(window,(1.947,s*.658,.949),(.052,.474,.21))
        body.block(bulb,(1.981,s*.658,.958),(.027,.334,.116))
        body.block(reflector,(1.588,.939*s,.965),(.415,.014,.065))
        for x in (-1.686,-.646,.394,1.434):
            body.block(reflector,(x,.97*s,.662),(.337,.018,.058))
    for j in range(9):
        body.block(pad,(1.961,-.345+j*.086,.93),(.034,.04,.19))
    body.rod(pad,(1.6,.564,1.437),(1.6,.564,2.261),.051)
    body.rod(enamel,(1.6,.564,2.191),(1.6,.564,2.258),.14,18)
    body.rod(light,(1.6,.564,2.258),(1.6,.564,2.418),.106,18)
    body.rod(enamel,(1.6,.564,2.419),(1.6,.564,2.44),.117,18)
    body.done()
    lamp=_spot('Low beams',(2.12,0,1.01),(1,.633,.343),126,51,.29,b.root)
    _aim(lamp,(1,-.115,-.178))
    for f in range(-4,221,2):
        t=f/_STEP
        # Smooth braking on the approach, then creep.
        travel=3.23*t-1.477*math.log1p(math.exp(2*(t-4.36)))
        for axle in wheels:
            axle.rotation_euler.y=travel*1.0024/.305
            axle.keyframe_insert('rotation_euler',index=1,frame=f)
        b.root.location=(-41.12+travel,7.52-.069*travel,base.DECK_Z+.006+.0025*sin(10.1*t))
        b.root.rotation_euler.z=-.069
        b.root.rotation_euler.y=.0025*sin(t*9.74)+.009*math.exp(-(t-4.43)**2*1.6)
        b.root.keyframe_insert('location',frame=f)
        b.root.keyframe_insert('rotation_euler',index=1,frame=f)
        flash.default_value=.145+1.7*(.5+.5*cos(8.412*t-3.2))**3
        flash.keyframe_insert('default_value',frame=f)
    base.collect(b.root,b.collection)
    return 1

def _festoon():
    """A loop of the travelling stage feed hanging in the outer edge of
    the west worklight. Its shadow falls softly on the side of the load."""
    import sim
    west=bpy.data.objects.get('HALL_LAMP_Inspect_West')
    if not west or (west.location-Vector((-8,-8,21))).length>.2:
        return 0
    col=bpy.data.collections['MO']
    jacket=shared._surface('MO_Canvas rubber','#2D2F30',.085,.412)
    for j in range(2):
        a=Vector((-6.53-.122*j,-8.,22.42))
        b=Vector((-6.46-.113*j,-1.79,21.59))
        o=sim.hang('MO_Travelling stage lead',a,b,sag=.358+.032*j,
                   radius=.048-.014*j,kink=.002,material=jacket,collection=col,seed=206+j)
        rest=o.rotation_euler.x
        for f in range(-4,223,3):
            t=f/_STEP
            phase=1.675*t+j*.215
            o.rotation_euler.x=rest-.051+.168*cos(phase+.34)+.046*sin(2.643*t-.66+j*.203)
            o.keyframe_insert('rotation_euler',index=0,frame=f)
    return 2

def _lanyard():
    """The captive snap on the fold-down rail. Calculate a forced pendulum
    offline so it rides the brake impulse and carries on swinging after the cut."""
    ledge=bpy.data.objects.get('CRADLE_Withdraw platform')
    if not ledge or ledge.type!='EMPTY' or not ledge.animation_data:
        return 0
    path=ledge.animation_data.action
    x=next((c for c in path.fcurves if c.data_path=='location' and c.array_index==0),None)
    if x is None or abs(x.evaluate(61)+6.45)>.06:
        return 0
    col=bpy.data.collections['MO']
    b=shared._Build('MO_Captive ','Ferrule',(.369,-.510,1.193),(0,0,0))
    b.collection=col
    b.root.parent=ledge
    black=b.mat('Vulcanised rubber','#1C282D',.12,.51)
    brass=b.mat('Bronze','#907053',.68,.35)
    zinc=b.mat('Old plating','#AEABA0',.76,.27)
    web=b.mat('Dirty linen','#B6975F',.07,.73)
    weave=b.mat('Dark warp','#524231',.18,.61)
    # Clamp seats on the old rubber band. Eye lies on the near cheek.
    b.cyl('Protection',(0,0,0),.0338,.06,black,'X',.001)
    b.cyl('Collar',(0,0,0),.0357,.039,zinc,'X',.001)
    b.box('Lug',(0,-.042,-.017),(.034,.029,.038),brass,.003)
    b.cyl('Axle',(0,-.06,-.026),.009,.04,zinc,'Y',.001,16)
    link=b.empty('Swing',(0,-.061,-.026),b.root)
    b.cyl('Rivet',(0,-.013,0),.014,.006,zinc,'Y',.0008,16,link)
    b.cyl('Ring',(0,0,0),.017,.01,black,'Y',.001,24,link)
    strap=b.empty('Twist',(0,0,-.018),link)
    b.box('Swivel',(0,0,-.001),(.029,.012,.037),brass,.004,parent=link)
    b.box('Fastener',(0,0,-.012),(.051,.016,.022),zinc,.003,parent=strap)
    # Slightly hollow woven tape, sewn back on itself. Stitches and edge warp.
    g=shared._Fittings(b)
    def center(t):
        return Vector((.003*sin(pi*t*2.2),.008*sin(pi*t)+.003*sin(9*t),-.018-t*.209))
    def pt(t,u,dy=0.):
        return center(t)+Vector((u,dy+u*.22*sin(t*4.2)+u*u*4.5,0))
    for u,v,m in [(-.021,-.0175,weave),(-.0175,-.015,web),(-.015,-.013,weave),
                  (-.013,0,web),(0,.013,web),(.013,.015,weave),(.015,.0175,web),(.0175,.021,weave)]:
        g.add(m,[pt(i/24,k) for i in range(25) for k in (u,v)],[(j,j+2,j+3,j+1) for j in range(0,48,2)])
    for u in (-.02,.02):
        g.tube(weave,[pt(i/24,u) for i in range(25)],.0015,6)
    for v in (-1,1):
        for i in range(7):
            t=.75+i*.033
            g.rod(black,pt(t,v*.009,-.001),pt(t+.018,v*.009,-.001),.0008,5)
    g.rod(zinc,(-.025,0,-.226),(.025,0,-.226),.005)
    g.tube(brass,[(-.023,0,-.224),(-.022,0,-.24),(-.011,0,-.248),
                   (.011,0,-.248),(.022,0,-.24),(.023,0,-.224)],.0045)
    g.rod(black,(0,0,-.246),(0,0,-.27),.013,16)
    g.rod(zinc,(0,0,-.252),(0,0,-.259),.014,18)
    g.tube(zinc,[(-.003,0,-.264),(-.024,0,-.285),(-.027,0,-.313),
                 (-.019,0,-.329),(-.009,0,-.335),(.009,0,-.335),(.022,0,-.326),
                 (.027,0,-.315),(.026,0,-.303),(.014,0,-.302)],.006)
    g.rod(brass,(.019,0,-.302),(0,0,-.269),.0052,10)
    g.rod(black,(.019,-.007,-.305),(.019,.007,-.305),.004)
    for m,(v,faces,smooth) in g.groups.items():
        part=b.mesh('Clip',v,faces,m,parent=strap)
        part.data.polygons.foreach_set('use_smooth',smooth)
    base.collect(b.root,col)
    ang=.112
    vel=-.24
    # Integrate in four substeps per frame from the actual slide acceleration.
    for f in range(-104,310):
        t=f/_STEP
        acc=(x.evaluate(f+1)-2*x.evaluate(f)+x.evaluate(f-1))*_STEP**2
        force=.54+.48*sin(2.41*t)+.37*cos(5.73*t)+.08*sin(13*t)
        if f in (85,93):
            vel+=.46 if f==85 else -.19
        for k in range(4):
            vel+=((acc+force)*cos(ang)/.284-9.81*sin(ang)/.284-1.25*vel)/96
            ang+=vel/96
        link.rotation_euler=(.076+.046*sin(5.9*t+.78),ang,0)
        link.keyframe_insert('rotation_euler',frame=f)
        strap.rotation_euler.z=.13+.51*sin(3.667*t+.9)+.24*sin(t*8.4)-vel*.056
        strap.keyframe_insert('rotation_euler',index=2,frame=f)
    for owner in (link,strap):
        _linear(owner)
        for fc in owner.animation_data.action.fcurves:
            fc.extrapolation='CONSTANT'
        base.cue(owner,'S2')
    return 1

def _scud():
    """Broken upper edge of low scud in the east. As on the horizon bank,
    only shadow rays see this. Moves across the solar limb in front of the
    gallery while the head remains in sunlight. No camera or world edits."""
    if not (bpy.data.collections.get('TOWER') and bpy.data.collections.get('GALLERY')):
        return 0
    import sky
    mesh=bpy.data.meshes.new('MO_Grazing cloud edge')
    mesh.from_pydata([(0,y,z) for y,z in ((-96,-68),(96,-68),(96,41),(-96,41))],[],[(0,1,2,3)])
    mat=bpy.data.materials.new(mesh.name)
    mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.clear()
    g=sky._T(tree,'MO_Veil ')
    coord=g.new('ShaderNodeTexCoord').outputs['Object']
    _,y,z=g.sep(coord)
    world_z=g.sep(g.new('ShaderNodeNewGeometry').outputs['Position'])[2]
    noise=g.noise(coord,.071,4,.49).outputs[0]
    slope=g.math('MULTIPLY_ADD',y,.37,z)
    edge=g.math('ADD',slope,g.math('MULTIPLY_ADD',noise,26.,-13.))
    opacity=g.ramp(edge,-8,6,.705,0)
    opacity=g.math('MULTIPLY',opacity,g.ramp(world_z,188,197,1.,0.))
    opacity=g.math('MULTIPLY',opacity,g.ramp(z,-67,-46))
    opacity=g.math('MULTIPLY',opacity,g.ramp(g.math('ABSOLUTE',y),49.,95.,1.,0.))
    tr=g.new('ShaderNodeBsdfTransparent')
    g.link(g.math('SUBTRACT',1.,opacity),tr.inputs[0])
    g.link(tr.outputs[0],g.new('ShaderNodeOutputMaterial').inputs[0])
    mesh.materials.append(mat)
    o=_put('Grazing cloud edge',mesh)
    o.display_type='WIRE'
    o.visible_camera=o.visible_diffuse=o.visible_glossy=False
    o.visible_transmission=o.visible_volume_scatter=False
    # Airspeed follows the same ENU vector as the overhead layers. The
    # ragged cloud edge builds at about 3 m/s, in the wake of the shower.
    for f,h in ((-26,159),(1,163),(69,173),(135,182.9),(196,186.9),(253,189.5)):
        t=(f-1)/_STEP
        o.location=(608+t*base.WIND_XY[0],-41+t*base.WIND_XY[1],h)
        o.keyframe_insert('location',frame=f)
    return 1

def _ease(v):
    v=max(0.,min(1.,v))
    return v*v*(3-2*v)

def _water():
    """Two advancing contact lines on the new sleeve, another on the
    peeling return. A bead creeps round and draws out under its own weight."""
    sleeve=bpy.data.objects.get('GALLERY_New field splice')
    water=bpy.data.materials.get('GALLERY_Pinned rainwater')
    if not (_static(sleeve) and water and (sleeve.location-Vector(base.RAIL_END)).length<.015):
        return 0
    # Surface of revolution, asymmetric downhill meniscus. The capillary
    # skirt penetrates the tube by about a third of a millimetre.
    n=22
    for j,(station,angle,r) in enumerate(((.249,-.29,.00289),(.193,-.56,.00181),(-.214,.727,.00262))):
        verts=[]
        faces=[]
        for i,(w,h) in enumerate(((.77,-.17),(.85,.024),(.91,.24),(.922,.45),
                                (.88,.68),(.74,.862),(.56,1.),(.32,1.079),(.12,1.111))):
            for k in range(n):
                a=tau*k/n
                verts.append((w*cos(a)*(1-.16*sin(a)),1.33*w*sin(a)-h*.209,h))
                if i:
                    x=(i-1)*n+k
                    y=(i-1)*n+(k+1)%n
                    faces.append((x,y,y+n,x+n))
        faces.extend([tuple(range(n-1,-1,-1)),tuple(range(len(verts)-n,len(verts)))])
        mesh=bpy.data.meshes.new('MO_Rain cap')
        mesh.from_pydata(verts,[],faces)
        mesh.materials.append(water)
        mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
        ob=_put('Creeping rain',mesh,sleeve)
        ob.visible_shadow=False
        for f in range(-2,221):
            t=f/_STEP
            slip=.5+.5*sin(6.75*t+j)
            if j==2:
                # A second track on the vertical post between the clips.
                s=station-.014*_ease((f+17)/38)-.039*_ease((f-35)/37)-.011*_ease((f-99)/53)
                u=angle-.08*_ease(f/59)+.093*sin(51*s)
                ob.location=(.03014*sin(u),-.03014*cos(u),s)
                ob.rotation_euler=(pi/2,0,u)
                h=1.+.2*sin(t*2.04)
            else:
                if j==0:
                    u=angle-.23*_ease((f+17)/38)-.856*_ease((f-27)/27)-.151*_ease((f-81)/28)
                    s=station+.008*_ease((f-41)/57)
                else:
                    u=angle-.522*_ease((f-54)/39)-.138*_ease((f-154)/29)
                    s=station+.004*_ease((f+10)/68)
                ob.rotation_euler=(pi/2-u,0,0)
                ob.location=(-s,-.03551*cos(u),.03551*sin(u))
                h=1.12+.25*abs(sin(u))+.093*sin(15.83*t+j)
                if j==0:
                    dt=max(f-108,0.)/_STEP
                    h+=.62*_ease((f-87)/22)-.85*_ease((f-108)/3)
                    ob.location+=Vector((-.075*dt-1.26*dt*dt,0,-4.905*dt*dt))
                    if f>108:
                        ob.rotation_euler.x+=.85*dt
                    if f>114:
                        r=.00001
            b=r*(1+.05*slip)
            ob.scale=(b,b*(1+.095*sin(t*9.7+j))/math.sqrt(h),b*h)
            for prop in ('location','rotation_euler','scale'):
                ob.keyframe_insert(prop,frame=f)
            if j==0 and f==115:
                break
        _linear(ob)
        if j==0:
            for fc in ob.animation_data.action.fcurves:
                fc.extrapolation='CONSTANT'
    return 3

def _air():
    """A few loose flecks of packing fibre in the sidelights either side
    of the western jaw. Each turns in the draught, flashing intermittently."""
    if not (bpy.data.collections.get('CRADLE') and bpy.data.collections.get('HALL')):
        return 0
    rng=random.Random(6052)
    # A small bent, ragged flake. Real turn at a fraction of a revolution
    # per second, a little scatter compensation for subpixel light capture.
    mesh=bpy.data.meshes.new('MO_Lint')
    mesh.from_pydata([(-.24,-.05,-1.),(.29,0,-.89),(.61,.074,-.18),(.42,-.05,.75),
                      (-.073,.116,1.),(-.48,0,.19),(0,.27,.05)],[],
                     [(i,(i+1)%6,6) for i in range(6)])
    m=shared._surface('MO_Fibre','#B5AA94',.06,.47)
    _bulb(m,(1,.821,.65),.122)
    mesh.materials.append(m)
    count=48
    for j in range(count):
        y=rng.uniform(-9.24,-5.32)
        x=-6.17+(.76 if j<29 else 1.12*(y+12.2))+rng.gauss(0.,.64)
        z=rng.uniform(12.41,17.54)
        o=_put('Airborne fibre',mesh)
        o.visible_shadow=o.visible_glossy=o.visible_diffuse=False
        size=.0024+.0036*rng.random()**2.1
        o.scale=(size,size,size)
        a,b,c=[rng.random()*tau for i in range(3)]
        speed=rng.uniform(.17,.37)
        fall=rng.uniform(.12,.43)
        for f in range(-6,227,5):
            t=f/24-1.6
            o.location=(x-speed*t+.077*sin(2.6*t+b)+.104*sin(1.41*t-a),
                        y+.076*t+.11*sin(2.3*t+c),
                        z-fall*t+.201*cos(1.69*t+a)+.052*cos(3.3*t+c))
            o.rotation_euler=(a+t*b*.72,b+.76*sin(3.26*t+c),c+.61*t*a)
            o.keyframe_insert('location',frame=f)
            o.keyframe_insert('rotation_euler',frame=f)
    return count


def apply():
    """Make the set that is in the scene move."""
    if bpy.data.collections.get('MO'):
        return
    bpy.context.scene.collection.children.link(bpy.data.collections.new('MO'))
    passes=(('bridge lorry',_crossing),
            ('gallery feeders',_leads),
            ('apron cart',_shuttle),
            ('stage feed',_festoon),
            ('safety snap',_lanyard),
            ('airborne fibres',_air),
            ('low scud',_scud),
            ('rail water',_water))
    for label,fn in passes:
        try:
            count=fn()
            print('MOTION',label,count)
        except Exception as e:
            print('MOTION',label,'skipped',type(e).__name__,str(e))
