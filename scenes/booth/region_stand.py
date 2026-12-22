"""The Last Reel / STAND. Metres. All meshes generated at build time.

Each Batch collects a mechanical assembly in one of two frames.
The bed follows base.MATS. The sole is level about the foot centre.
In both +X is the operator's side and +Y is towards the head.

For a change of casting, start at footing(), column(), or table().
PROFILE wear maps in the loft and turn calls weight the exposed edges.
The cable action lives on shape keys, and the cloth mesh is at EOF.
"""
import math
from math import pi, sin, cos, sqrt, atan2, radians, exp
import random
import bpy
from mathutils import Vector as V, Matrix as M
import base as b

SEED = 849172
OIL_SEED = 238
BRUSH_SEED = SEED+43
# Reuse the pattern-shop parts where the parts are fixed.
# Surface variation uses Object Info, so each still has its own wear.
SHARED_PARTS = {'Sole','Hollow_casting','Wiring_chase',
                'Cord_grip_red','Cord_grip_black'}
MACHINES = (0,1)
BOLTS = ((-1,-1),(1,-1),(-1,1),(1,1))
BRIGHT_NUTS = ((0,1),(0,3),(1,1))
TREADS = 9
VENT_SLOTS = 3
WHEEL_SPOKES = 3
JACK_SIDES = (-1,1)
CLIPS = (.292,.535)
STUBS = (.054,.065,.076,.059,.068,.079)
BOX_SCREWS = ((-.143,.038),(.143,.038),(0,-.038))
CAP_TOP = .796
BED_H = .048
HALF = pi/2
I3 = M.Identity(3)
def X(a): return M.Rotation(a,3,'X')
def Y(a): return M.Rotation(a,3,'Y')
def Z(a): return M.Rotation(a,3,'Z')
SIDE = Z(HALF) @ X(HALF) # horizontal coordinate -> +Y, up -> +Z, thickness -> +X
BACK = X(HALF)
def unit_name(i): return 'STAND_' + ('II_' if i else 'I_')

# Only data masks from the library. The paint, exposed iron, and oil are separate
# responses. STAND_burnish is assigned only to specific profiles in the modeller.
PHOTO_MASKS=True
def mask_image(name,key):
    import assets
    path=assets.path(name,key)
    # A private datablock avoids renaming a neighbour's image if they used this map.
    label='STAND_'+name+'_'+key
    im=bpy.data.images.get(label)
    if im is None:
        im=bpy.data.images.load(path,check_existing=False)
        im.name=label
        im.colorspace_settings.name='Non-Color'
    return im

def service_map():
    """One packed mask, drawn at a fixed scale on the actual working surfaces.
    Red is dry dirt, green is oil, blue is exposed metal. Coordinates in metres.
    """
    import numpy as np
    n=2048
    px=n/1.5
    data=np.zeros((n,n,4),dtype=np.float32)
    rng=random.Random(3071)
    noise=np.random.default_rng(64831)
    rand=rng.uniform
    ox=oy=0
    def spot(k,x,y,r,h,strength,angle=0,edge=.7):
        # Streaks taper at both ends. Use a small local pixel window.
        sx,cx=sin(angle),cos(angle)
        midx=(ox+x)*px; midy=(oy+y)*px
        a=px*(r*abs(cx)+h*abs(sx))+1; b0=px*(r*abs(sx)+h*abs(cx))+1
        l=max(0,int(midx-a)); r0=min(n,int(midx+a+1))
        d=max(0,int(midy-b0)); u=min(n,int(midy+b0+1))
        if l>=r0 or d>=u:return
        Y0,X0=np.ogrid[d:u,l:r0]
        dx=(X0-midx+.5)/px; dy=(Y0-midy+.5)/px
        rr=((cx*dx+sx*dy)/r)**2+((cx*dy-sx*dx)/h)**2
        d0=data[d:u,l:r0,k]
        v=np.clip((1-rr)/edge,0,1)*strength
        np.maximum(d0,v,out=d0)
    def run(x,y,length,w,k=1):
        # Gravity draws a narrow train under a wider collar. A half-dry
        # meniscus and a darker teardrop where the flow stopped.
        slope=rand(-.04,.045)
        pos=x
        for t in np.linspace(0,1,22):
            pos=x+length*(slope*t+.009*sin(t*9))
            size=(1.17-.8*t+.08*cos(17*t))*w
            spot(0,pos,y-length*t,size*2.2,.062*length,rand(.31,.54),edge=.94)
            spot(k,pos,y-length*t,size,.049*length,rand(.52,.95),edge=.6)
        spot(k,pos,y-length,w*.77,w*1.28,.83,edge=.45)
    def flake(x,y,span,angle=0):
        for i in range(rng.randrange(4,10)):
            along=rand(-span,span); side=rand(-.001,.001)
            spot(2,x+along*cos(angle)-side*sin(angle),y+along*sin(angle)+side*cos(angle),
                 rand(.00075,.0033),rand(.00065,.0022),rand(.42,.98),angle+rand(-.5,.5),.42)
    def scatter(k,x,y,w,h,count,r):
        for j in range(count):
            a=rand(.0006,r)
            spot(k,x+rand(-w,w),y+rand(-h,h),a,a*rand(.53,1.36),rand(.4,1.),rand(0,pi))
    def wipe(x,y,r,k=1):
        for j in range(33):
            t=.12*j
            spot(k,x+r*cos(t),y+r*sin(t),rand(.001,.0046),.006,rand(.31,.92),t)
    # Flat pedestal shelf. A dirty lip where a tool has been dragged, wiped
    # lubricant by the elevating screws, an old footprint from the oilcan.
    ox,oy=.29,.168
    for x,y in [(-.169,-.093),(-.169,.093),(.191,.096),(.191,-.096)]:
        spot(0,x,y,.099,.068,.77,edge=1.)
        scatter(1,x,y,.067,.047,28,.0048)
    wipe(-.041,.032,.035)
    scatter(1,-.038,.062,.068,.059,29,.0037)
    scatter(0,.141,.035,.062,.073,55,.0027)
    for j in range(15):
        spot(0,rand(-.11,.063),rand(-.045,.108),rand(.033,.088),rand(.001,.008),rand(.19,.52),-.28)
    for j in range(8):
        flake(rand(-.196,.208),.14,rand(.002,.014))
    for j in range(11):
        spot(2,rand(.029,.066),rand(.058,.117),rand(.013,.053),rand(.00042,.00115),rand(.23,.58),-.42+rand(-.045,.045))
    # Sloping lamp bed. Carbon dust and wiper strokes carried down the pitch.
    ox,oy=1.122,.589
    for y in (-.009,.074,.13):
        spot(0,-.682,y,.287,.099,.54,edge=.99)
        for j in range(9):
            spot(0,rand(-.819,-.544),y+rand(-.046,.046),rand(.052,.154),
                  rand(.0014,.0104),rand(.41,.84),rand(-.083,.046))
    for x in (-1.009,-.371):
        for y in (-.116,.116):
            spot(0,x,y,.064,.083,.78,edge=.91)
            scatter(0,x,y,.043,.071,27,.0037)
    scatter(0,-.478,.122,.085,.064,144,.003)
    scatter(1,-.962,.14,.059,.058,34,.0037)
    for x,y in ((-.962,.21),(-.899,.212),(-.685,.21),(-.594,.208),(-.43,.213)):
        flake(x,y,rand(.004,.014))
    for j in range(13):
        spot(2,rand(-.639,-.569),rand(.099,.173),rand(.015,.073),rand(.00042,.0013),rand(.34,.81),rand(-.17,-.09))
    # Clearances around the crank, selector, hatch catch and hinge pin.
    ox,oy=.3,.68
    spot(1,-.091,.676,.106,.107,.67,edge=.45)
    spot(1,.110,.691,.053,.053,.62,edge=.79)
    spot(0,.11,.691,.064,.062,.53,edge=.76)
    for x,y,l,w in [(-.114,.607,.106,.0042),(-.096,.595,.064,.0021),
                    (-.194,.543,.144,.0045),(-.192,.291,.071,.002),
                    (.195,.533,.097,.0029),(.165,.537,.066,.0022),(.135,.616,.068,.0036)]:
        run(x,y,l,w)
    for x,y in ((-.162,.569),(-.115,.572),(-.103,.572),(.158,.573),(.178,.557),
                (.182,.528),(-.181,.38),(-.181,.34),(.157,.259),(-.151,.255)):
        flake(x,y,.006,rand(-.5,.5))
    for j in range(8):
        flake(rand(.209,.224),rand(.287,.635),.003,rand(-1.2,.8))
    # Two rivulets carried down from the socket, on the far side of the radius.
    run(.237,.745,.182,.00172)
    run(.228,.703,.065,.00135)
    # Old seepage is thin where it was wiped off the rounded shoulder.
    data[int(1.16*px):int(1.47*px),int(.525*px):int(.558*px),:2]*=.50
    # Vent cover at the back. Heat soil above, streaks from the screws.
    ox,oy=.948,.68
    for x in (-.064,.064):
        run(x,.542,rand(.093,.183),.0031,0)
        for j in range(4):
            flake(x+rand(-.012,.014),rand(.486,.639),.0026)
    spot(0,.017,.65,.102,.09,.7,edge=1.)
    # Sole plate. A darker inside fillet and nicks at the toe, rust blooms
    # around the hold-down bolts and the leading corner of the packing.
    ox,oy=1.17,.445
    for x in (-.249,.249):
        for y in (-.35,.35):
            spot(0,x,y,.081,.072,.79,edge=.91)
            scatter(1,x,y,.042,.042,19,.0035)
    for j in range(16):
        if j%2: flake(rand(-.249,.249),-.394,rand(.003,.017))
        else: flake(.296,rand(-.33,.32),rand(.002,.016),HALF)
    for j in range(9):
        spot(0,rand(-.196,.204),rand(-.359,-.295),rand(.067,.129),rand(.004,.022),
             rand(.29,.66),rand(-.27,.33))
    # Abrasion and granular breaks in otherwise continuous strokes.
    data[:,:,:3]*=(.74+.41*noise.random((n,n,1),dtype=np.float32))
    data[:,:,3]=1
    im=bpy.data.images.new('STAND_Service_wear',width=n,height=n,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()

def service_coords(g,mesh):
    # Planar maps in the two local frames. The cap shares a mesh with
    # the column. Unfold the edge of each deck onto its flat top.
    if g.label not in ('Hollow_casting','Wiring_chase','Sole','Tilt_table',
                        'Service_hatch','Pilot_transformer','Fine_pitch_wheel'):
        return
    uv=[]
    for j,(x,y,z) in enumerate(g.v):
        if g.label=='Hollow_casting' and j>=g.cap_begin:
            s,t=.29+y,.168+x+(CAP_TOP-z)
        elif g.label=='Wiring_chase':
            s,t=.948+x,.68+z
        elif g.label=='Sole':
            s,t=1.17+x,.445+y
        elif g.label=='Tilt_table':
            s,t=1.122+y,.589+x+(b.TABLE_Z-z)
            if z<b.TABLE_Z-.051:s=t=0
        else:
            s,t=.30+y,.68+z
            if g.label=='Hollow_casting' and y>.20:
                # Unroll the nose of the pedestal so the last chips stop
                # at the bend instead of streaking all the way across it.
                s+=max(0.,.127-x)*.89
        uv.extend((s/1.5,t/1.5,0))
    attr=mesh.attributes.new('STAND_map','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',uv)


def cast_finish(mat,name,c,r,m,grain):
    t=mat.node_tree
    p=t.nodes.get('Principled BSDF')
    def node(typ,x,y):
        n=t.nodes.new('ShaderNode'+typ)
        n.location=(x,y)
        return n
    def set_value(socket,value):
        if isinstance(value,(float,int,tuple)):
            socket.default_value=value
        else:
            t.links.new(value,socket)
    def arith(op,a,b,x,y,d=None,clamp=False):
        n=node('Math',x,y)
        n.operation=op
        n.use_clamp=clamp
        for i,v in enumerate((a,b,d)):
            if v is not None: set_value(n.inputs[i],v)
        return n.outputs[0]
    def mix(f,a,b,x,y):
        n=node('MixRGB',x,y)
        for i,v in enumerate((f,a,b)): set_value(n.inputs[i],v)
        return n.outputs[0]
    co=node('NewGeometry',-2800,520).outputs['Position']
    if name=='armour':
        # Rest coordinates keep the wear patches fixed to the sheath as it flexes.
        rescale=node('VectorMath',-2630,540)
        rescale.operation='MULTIPLY'
        rescale.inputs[1].default_value=(.131,.266,.689)
        set_value(rescale.inputs[0],node('TexCoord',-2890,840).outputs['Generated'])
        co=rescale.outputs[0]
    def noise(scale,details,x,y):
        n=node('TexNoise',x,y)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=details
        n.inputs['Roughness'].default_value=.58
        set_value(n.inputs[0],co)
        return n.outputs[0]
    def photo(name,key,width,x,y):
        # Do not put the same scratch on two adjacent parts.
        variation=node('ObjectInfo',x-1170,y)
        move=node('VectorMath',x-920,y)
        move.operation='SCALE'
        move.inputs[0].default_value=(1.58,1.91,-.81)
        set_value(move.inputs['Scale'],variation.outputs['Random'])
        offset=node('VectorMath',x-690,y)
        offset.operation='ADD'
        set_value(offset.inputs[0],co)
        set_value(offset.inputs[1],move.outputs[0])
        turn=node('VectorRotate',x-455,y)
        turn.rotation_type='AXIS_ANGLE'
        turn.inputs['Axis'].default_value=(1,.04,-.03)
        set_value(turn.inputs['Vector'],offset.outputs[0])
        set_value(turn.inputs['Angle'],variation.outputs['Random'])
        sc=node('VectorMath',x-205,y)
        sc.operation='SCALE'
        sc.inputs['Scale'].default_value=1/width
        set_value(sc.inputs[0],turn.outputs[0])
        tex=node('TexImage',x,y)
        tex.image=mask_image(name,key)
        tex.projection='BOX'
        tex.projection_blend=.12
        set_value(tex.inputs[0],sc.outputs[0])
        return tex.outputs[0]
    # A little dust and rubbed-through points on high ridges. Shoulder radii are
    # weighted at build time so sheltered areas keep their original stove enamel.
    w=node('Attribute',-2280,600)
    w.attribute_name='STAND_burnish'
    high=w.outputs['Fac']
    mottled=noise(14,3,-2260,255)
    cast=noise(824 if name=='armour' else 548,2,-2250,-610)
    rubbed=noise(137,4,-2260,-170)
    wipe=photo('acg_surfaceimperfections003','opacity',.58,-1930,1030) if PHOTO_MASKS else .11
    scuff=photo('acg_paintedmetal004','metal',.531,-1840,1530) if PHOTO_MASKS else 0.
    fleck=arith('MULTIPLY_ADD',rubbed,.86,-1890,-150,-.36)
    flicker=arith('ADD',mottled,fleck,-1650,25)
    # Scratches cluster on the corners one brushes past, rarely on vertical fields.
    scratch=arith('MULTIPLY_ADD',high,.67,-1410,1280,.041)
    cut=arith('MULTIPLY',scuff,scratch,-1080,1230)
    buff=arith('MULTIPLY',flicker,high,-1420,320)
    chip=arith('MULTIPLY_ADD',buff,8,-1190,320,-5.59,True)
    reveal=arith('ADD',chip,cut,-905,380,clamp=True)
    color=mix(mottled,(*(i*.53 for i in c),1),(*(i*1.57 for i in c),1),-1450,670)
    wash=arith('MULTIPLY',wipe,.86,-1350,960)
    color=mix(wash,color,(.017,.015,.014,1),-1040,845)
    # Slight polish before the chips, dull exposed grey iron through to nickel here and there.
    color=mix(buff,color,(.094,.095,.085,1),-780,850)
    color=mix(reveal,color,(.29,.268,.215,1),-480,865)
    patina=name in ('iron','shoe','deck','door')
    if patina:
        chart=node('Attribute',-1780,1990)
        chart.attribute_name='STAND_map'
        tex=node('TexImage',-1500,1990)
        tex.image=bpy.data.images['STAND_Service_wear']
        tex.extension='CLIP'
        set_value(tex.inputs[0],chart.outputs['Vector'])
        bands=node('SeparateColor',-1190,1950)
        set_value(bands.inputs[0],tex.outputs['Color'])
        dirt,oil,abrade=bands.outputs
        color=mix(dirt,color,(.014,.012,.009,1),-920,1700)
        color=mix(oil,color,(.013,.009,.007,1),-650,1650)
        color=mix(abrade,color,(.34,.318,.267,1),-410,1500)
        reveal=arith('MAXIMUM',reveal,abrade,-759,1210)
    metal=arith('MULTIPLY_ADD',reveal,.52,-420,430,m,True)
    rough=arith('MULTIPLY_ADD',mottled,.37,-1780,-408,r-.22)
    rough=arith('MULTIPLY_ADD',wipe,.325,-1480,-400,rough)
    rough=arith('MULTIPLY_ADD',buff,-.085,-1150,-420,rough)
    rough=arith('MULTIPLY_ADD',reveal,-.049,-836,-365,rough)
    if name=='iron':
        # Old primer is duller than the black baked finish.
        rough=arith('MULTIPLY_ADD',reveal,.133,-657,-226,rough)
    if patina:
        rough=arith('MULTIPLY_ADD',dirt,.38,-1280,-1360,rough)
        rough=arith('MULTIPLY_ADD',oil,-.215,-960,-1360,rough)
    rough=arith('MAXIMUM',rough,.185,-455,-218)
    grainbase=arith('MULTIPLY_ADD',rubbed,.42,-1690,-770,cast)
    if name in ('iron','armour'):
        # As well as changing the colour, polishing flattens the grain in the paint.
        tooth=arith('MULTIPLY_ADD',buff,-.84,-1650,-1100,1.,True)
        grainbase=arith('MULTIPLY',tooth,grainbase,-1320,-915)
    if name=='deck':
        grainbase=arith('MULTIPLY_ADD',dirt,.62,-1020,-1170,grainbase)
        grainbase=arith('MULTIPLY_ADD',oil,.39,-740,-1160,grainbase)
    height=arith('MULTIPLY_ADD',reveal,-.48,-950,-756,grainbase)
    n=node('Bump',-450,-580)
    n.inputs['Distance'].default_value=grain
    n.inputs['Strength'].default_value=.65
    set_value(n.inputs['Height'],height)
    set_value(p.inputs['Normal'],n.outputs['Normal'])
    set_value(p.inputs['Base Color'],color)
    set_value(p.inputs['Roughness'],rough)
    set_value(p.inputs['Metallic'],metal)
    p.inputs['Coat Weight'].default_value=.05 if name=='armour' else .165
    if patina:
        set_value(p.inputs['Coat Roughness'],rough)
    else:
        p.inputs['Coat Roughness'].default_value=.31
    set_value(p.inputs['Coat Normal'],n.outputs['Normal'])

def finish(name,c,r,m,grain=0):
    mat=bpy.data.materials.new('STAND_'+name)
    mat.use_nodes=True
    mat.diffuse_color=(*c,1)
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*c,1)
    p.inputs['Roughness'].default_value=r
    p.inputs['Metallic'].default_value=m
    if name in ('iron','shoe','deck','door','rubbed','armour'):
        cast_finish(mat,name,c,r,m,grain)
    elif grain:
        n=nt.nodes.new
        L=nt.links.new
        co=n('ShaderNodeTexCoord')
        co.location=(-1040,50)
        def noise(f,y):
            tex=n('ShaderNodeTexNoise')
            tex.location=(-800,y)
            tex.inputs['Scale'].default_value=f
            tex.inputs['Detail'].default_value=3
            L(co.outputs['Object'],tex.inputs[0])
            return tex.outputs[0]
        v=noise(54 if name in ('cable','tape','phenolic','beech') else 14,360)
        color=n('ShaderNodeMixRGB')
        color.location=(-425,460)
        color.inputs[1].default_value=(*(a*.56 for a in c),1)
        color.inputs[2].default_value=(*(a*1.46 for a in c),1)
        if name=='beech':
            # Grain follows the shaft with an old dark stain at the ferrule.
            rot=n('ShaderNodeVectorRotate')
            rot.rotation_type='Z_AXIS'
            rot.inputs['Angle'].default_value=.46
            rot.location=(-1460,-70)
            co.location=(-1650,-80)
            L(co.outputs['Object'],rot.inputs['Vector'])
            scale=n('ShaderNodeVectorMath')
            scale.operation='MULTIPLY'
            scale.inputs[1].default_value=(8,.71,8)
            scale.location=(-1160,-130)
            L(rot.outputs[0],scale.inputs[0])
            L(scale.outputs[0],v.node.inputs[0])
            color.inputs[1].default_value=(.042,.011,.005,1)
            color.inputs[2].default_value=(.237,.076,.021,1)
        L(v,color.inputs[0])
        L(color.outputs[0],p.inputs['Base Color'])
        rough=n('ShaderNodeMapRange')
        rough.location=(-420,180)
        rough.inputs[1].default_value=.25
        rough.inputs[2].default_value=.75
        rough.inputs[3].default_value=r-(.185 if name in ("cable","tape") else .118)
        rough.inputs[4].default_value=r+(.21 if name in ("cable","tape") else .118)
        L(v,rough.inputs[0])
        L(rough.outputs[0],p.inputs['Roughness'])
        bump=n('ShaderNodeBump')
        bump.location=(-445,-220)
        bump.inputs['Distance'].default_value=grain
        bump.inputs['Strength'].default_value=.48
        L(noise(458,-125),bump.inputs['Height'])
        L(bump.outputs[0],p.inputs['Normal'])
    if name=='tar':
        p.inputs['Sheen Weight'].default_value=.082
        p.inputs['Sheen Roughness'].default_value=.58
        v.node.inputs['Scale'].default_value=172
    if name=='spent_oil':
        p.inputs['Specular IOR Level'].default_value=.22
    if name in ('rag','selvage'):
        dirt=noise(38,-510)
        wipe=nt.nodes.new('ShaderNodeValToRGB')
        wipe.location=(-410,-585)
        wipe.color_ramp.elements[0].position=.365
        wipe.color_ramp.elements[0].color=(.012,.011,.008,1)
        wipe.color_ramp.elements[1].position=.59
        wipe.color_ramp.elements[1].color=(*c,1)
        L(dirt,wipe.inputs[0])
        L(wipe.outputs[0],p.inputs['Base Color'])
        p.inputs['Sheen Weight'].default_value=.095
        p.inputs['Sheen Roughness'].default_value=.68
    return mat

def palette():
    return {name:finish(name,*values) for name,values in {
        'iron':((.061,.07,.072),.365,.22,.00041),
        'shoe':((.042,.044,.038),.41,.30,.00032),
        'deck':((.058,.066,.068),.398,.29,.00041),
        'armour':((.047,.043,.038),.438,.6,.000175),
        'door':((.044,.049,.05),.358,.25,.00036),
        'rubbed':((.116,.119,.117),.315,.61,.00026),
        'black':((.014,.013,.012),.57,.09),
        'gun':((.073,.067,.055),.32,.74,.00009),
        'fresh_zinc':((.43,.427,.403),.383,.655,.000082),
        'bright':((.42,.398,.337),.25,.86,.00004),
        'nickel':((.226,.226,.199),.32,.82,.00009),
        'brass':((.31,.19,.072),.35,.78,.00008),
        'porcelain':((.62,.512,.32),.35,.11,.00011),
        'phenolic':((.067,.028,.014),.237,.092,.000102),
        'ebonite':((.025,.018,.015),.27,.085,.00006),
        'cable':((.020,.019,.017),.476,.03,.00024),
        'tape':((.059,.050,.041),.365,.07,.00031),
        'foil':((.41,.333,.208),.38,.41,.00007),
        'fingermark':((.041,.041,.037),.271,.28,.00009),
        'smudge':((.025,.021,.018),.274,.23,.00006),
        'oil':((.014,.010,.007),.23,.10,.00013),
        'spent_oil':((.009,.006,.004),.32,.065,.00015),
        'braid':((.117,.064,.034),.604,.04,.00044),
        'sweep':((.061,.047,.034),.63,.08,.00024),
        'tag_red':((.211,.037,.014),.419,.055,.0002),
        'tar':((.072,.052,.035),.511,.055,.00041),
        'cotton_core':((.208,.161,.098),.66,.023,.00037),
        'tread':((.29,.258,.212),.50,.47,.00018),
        'beech':((.198,.052,.019),.343,.045,.00021),
        'rag':((.115,.023,.014),.81,.0,.00046),
        'selvage':((.072,.016,.009),.75,.0,.00031),
        'tin':((.239,.219,.180),.47,.75,.00012),
        'copper':((.374,.129,.047),.34,.79,.00012),
        'ash':((.185,.174,.14),.73,.08,.0001),
        'faded':((.25,.116,.028),.55,.26,.00023),
        'oxide':((.15,.049,.017),.47,.64,.00012),
        'touchup':((.064,.073,.076),.474,.19,.00019),
        'undercoat':((.091,.092,.082),.414,.21,.00013),
    }.items()}

class Unit:
    def __init__(self,i,collection,palette):
        self.i=i
        self.col=collection
        self.mat=palette
        self.rng=random.Random(SEED+114*i)
        self.name=unit_name(i)
        a=b.AXIS[i]
        p=b.M(i,0,b.PLINTH_Y,0)
        p.z=b.FLOOR
        self.floor=M.Translation(p) @ Z(atan2(-a.x,a.y)).to_4x4()
        self.bed=b.MATS[i]
        self.from_bed=self.floor.inverted() @ self.bed
    def q(self,*xyz):
        return self.from_bed @ V(xyz)
    def group(self,name,bed=False):
        return Batch(self,name,self.bed if bed else self.floor)

class Batch:
    """A small profile and sweep modeller. Each group creates one static mesh."""
    def __init__(self,u,label,xf):
        self.u=u
        self.label=label
        self.name=u.name+label
        self.xf=xf
        self.v=[]; self.f=[]; self.mi=[]; self.slots={}; self.w=[]
    def faces(self,mat,faces):
        ix=self.slots.setdefault(mat,len(self.slots))
        self.f.extend(faces)
        self.mi.extend([ix]*len(faces))
    def end(self,angle=35):
        if self.label in SHARED_PARTS and self.u.i:
            source=self.u.col.objects.get(unit_name(0)+self.label)
            if source is not None:
                ob=source.copy()
                ob.name=self.name
                self.u.col.objects.link(ob)
                ob.matrix_world=self.xf
                return ob
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for k in self.slots: me.materials.append(self.u.mat[k])
        if any(self.w):
            attr=me.attributes.new('STAND_burnish','FLOAT','POINT')
            attr.data.foreach_set('value',self.w)
        service_coords(self,me)
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',[True]*len(self.f))
        me.update()
        me.set_sharp_from_angle(angle=radians(angle))
        ob=bpy.data.objects.new(self.name,me)
        self.u.col.objects.link(ob)
        ob.matrix_world=self.xf
        wn=ob.modifiers.new('STAND_Cast_normals','WEIGHTED_NORMAL')
        wn.mode='FACE_AREA_WITH_ANGLE'
        wn.keep_sharp=True
        wn.weight=30
        return ob
    def join(self,loops,mat,cap=True,cyclic=False,trim=None,wear=None):
        n=len(loops[0])
        start=len(self.v)
        for i,loop in enumerate(loops):
            self.v.extend(loop)
            self.w.extend([wear.get(i,0.) if wear else 0.]*len(loop))
        for j in range(len(loops)-1+int(cyclic)):
            a=start+j*n; d=start+((j+1)%len(loops))*n
            self.faces(trim.get(j,mat) if trim else mat,[(a+k,a+(k+1)%n,d+(k+1)%n,d+k) for k in range(n)])
        if cap:
            self.faces(mat,[tuple(range(start+n-1,start-1,-1)),tuple(range(len(self.v)-n,len(self.v)))])
    def loft(self,mat,p,prof,R=I3,n=5,**opts):
        # prof entries: height, full width and depth, corner radius, optional x,y
        loops=[]
        for h,w,d,r,*offset in prof:
            c=V(p)+R@V((*offset,h) if offset else (0,0,h))
            loop=[]
            for k,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                x=sx*(w*.5-r); y=sy*(d*.5-r)
                for j in range(n+1):
                    a=HALF*(k+j/n)
                    loop.append(c+R@V((x+r*cos(a),y+r*sin(a),0)))
            loops.append(loop)
        self.join(loops,mat,**opts)
    def box(self,mat,p,size,r=.002,R=I3,n=3,bev=None,**opts):
        w,d,t=size
        r=min(r,w*.495,d*.495)
        a=min(r*.92,t*.44,bev if bev is not None else .0015)
        z=t*.5
        self.loft(mat,p,[(s,w-2*k,d-2*k,r-k) for s,k in
             [(-z,a),(-z+a*.32,a*.24),(-z+a,0),(z-a,0),(z-a*.32,a*.24),(z,a)]],R,n,**opts)
    def turn(self,mat,p,prof,R=I3,n=20,**opts):
        c=V(p)
        unit=[R@V((cos(2*pi*j/n),sin(2*pi*j/n),0)) for j in range(n)]
        ax=R.col[2]
        self.join([[c+ax*h+v*r for v in unit] for h,r in prof],mat,**opts)
    def cyl(self,mat,p,r,h,R=I3,n=16,bev=.0007,**opts):
        z=h/2; a=min(bev,h*.4,r*.42)
        prof=[(-z,r-a),(-z+a,r),(z-a,r),(z,r-a)] if a else [(-z,r),(z,r)]
        self.turn(mat,p,prof,R,n,**opts)
    def rod(self,mat,a,b,r,n=12,bev=.0006):
        v=V(b)-V(a)
        self.cyl(mat,(V(b)+V(a))*.5,r,v.length,v.to_track_quat('Z','Y').to_matrix(),n,bev)
    def tube(self,mat,pts,r,n=10,**opts):
        pts=list(map(V,pts))
        t=(pts[1]-pts[0]).normalized()
        x=t.orthogonal().normalized()
        loops=[]
        for k,c in enumerate(pts):
            t=(pts[min(k+1,len(pts)-1)]-pts[max(k-1,0)]).normalized()
            y=t.cross(x).normalized(); x=y.cross(t)
            rr=r if isinstance(r,(float,int)) else r[k]
            loops.append([c+rr*(x*cos(j*2*pi/n)+y*sin(j*2*pi/n)) for j in range(n)])
        self.join(loops,mat,**opts)

def slotted(g,p,R,r=.005,metal='nickel',phase=None,n=9):
    """Cut a slot in a low fillister screw. p is the panel face."""
    A=R@Z(g.u.rng.uniform(-pi,pi) if phase is None else phase)
    c=V(p)
    g.cyl('gun',c+A.col[2]*r*.09,r*1.24,r*.24,A,n*2,.00035)
    g.cyl('black',c+A.col[2]*r*.265,r*.99,r*.26,A,n*2,.00015)
    for s in (-1,1):
        loops=[]
        for z,rad,f in ((.31,1,.112),(.65,.995,.12),(.76,.91,.152),(.87,.60,.17)):
            start=math.asin(f/rad)
            aa=[start+(pi-2*start)*k/n for k in range(n+1)]
            loops.append([c+A@V((r*rad*cos(a)*s,r*rad*sin(a)*s,z*r)) for a in aa])
        g.join(loops,metal)
def hex_head(g,p,R,rad,h,mat,angle=None,bright=None):
    """Flat-sided with small shining chops on the six wrench edges."""
    c=V(p)
    phase=angle if angle is not None else g.u.rng.random()*pi/3
    T=R@Z(phase)
    path=[]
    for j in range(6):
        a=pi*j/3
        for k in (-.057,0,.057):
            v=V((cos(a),sin(a),0))
            q=V((cos(a+math.copysign(pi/3,k)),sin(a+math.copysign(pi/3,k)),0))
            path.append(v.lerp(q,abs(k))*(1.0 if k else .989))
    loops=[]
    for z,r in ((0,.90),(.11,1),(.84,1),(1,.88)):
        loops.append([c+T@(v*(rad*r)+V((0,0,h*z))) for v in path])
    g.join(loops,mat,trim={2:bright or mat})
    if bright:
        start=len(g.mi)-38
        for j in (0,2,3,4):
            g.mi[start+j*3]=g.slots[bright]

def thread(g,p,diam,pitch,h,mat='rubbed',n=24):
    """Trapezoidal helix, root extends into turned blank."""
    r=diam/2
    count=int(h/pitch*n)
    path=[(-.41,r-.40*pitch),(-.135,r),(.135,r),(.41,r-.40*pitch)]
    c=V(p)
    start=len(g.v)
    for i in range(count+1):
        a=2*pi*i/n
        for w,rad in path:
            g.v.append(c+V((rad*cos(a),rad*sin(a),pitch*(i/n+w))))
            g.w.append(0.)
    for j in range(3):
        g.faces(mat if j==1 else 'gun',[(a,a+4,a+5,a+1) for a in range(start+j,start+4*count+j,4)])

def stamped(g,p,mat,text,size,R,spacing=1.08,depth=.000035):
    """Type set flush on metal. Use native outlines without external fonts."""
    name=g.name+'_type'
    cu=bpy.data.curves.new(name,'FONT')
    cu.body=text
    cu.align_x='CENTER'
    cu.align_y='CENTER'
    cu.size=size
    cu.space_character=spacing
    cu.extrude=depth
    cu.resolution_u=3
    cu.materials.append(g.u.mat[mat])
    ob=bpy.data.objects.new(name,cu)
    g.u.col.objects.link(ob)
    ob.matrix_world=g.xf @ M.Translation(p) @ R.to_4x4()
    return ob

def face_mark(g,p,R,x,y,mat,seed,n=16,wobble=.14):
    """An uneven flattened spot lying directly on a panel."""
    rng=random.Random(seed)
    c=V(p)
    loops=[]
    for r,h in ((1.,-.00010),(.965,.000036),(.8,.000069)):
        loop=[]
        for j in range(n):
            a=2*pi*j/n
            f=r*(1+wobble*(.65*sin(seed+3*a)+.31*cos(7*a)+.4*rng.uniform(-1,1)))
            loop.append(c+R@V((x*f*cos(a),y*f*sin(a),h)))
        loops.append(loop)
    g.join(loops,mat)

def footing(u):
    g=u.group('Sole')
    w,d=b.PLINTH_W,b.PLINTH_D
    prof=[
        (-.001,w-.012,d-.012,.034),(.001,w-.002,d-.002,.037),(.004,w,d,.038),
        (.019,w,d,.038),(.023,w-.002,d-.002,.039),(.026,w-.009,d-.009,.04),
        (.027,w-.017,d-.017,.041),(.029,w-.073,d-.068,.061),
        (.035,w-.128,d-.127,.079),(.048,.413,.622,.073),
        (.07,.363,.577,.060),(.094,.326,.546,.045),
        (.125,.302,.526,.038),(.16,.296,.521,.032),(.174,.296,.521,.032)
    ]
    g.loft('shoe',(0,0,0),prof,n=9,wear={2:.29,3:.65,4:.98,5:.76,6:.35,11:.27,13:.32})
    g.end(42)
    for k,(sx,sy) in enumerate(BOLTS):
        anchor(u,k,sx*(w/2-.051),sy*(d/2-.05))
    if not u.i: oil_ring(u,prof)

def anchor(u,k,x,y):
    g=u.group('Anchor_%d'%(k+1))
    polished=(u.i,k) in BRIGHT_NUTS
    g.turn('shoe',(x,y,0),[(.021,.047),(.029,.046),(.032,.042),(.034,.036),
           (.039,.033),(.043,.032),(.045,.03)],n=24,wear={4:.46,5:.76})
    g.cyl('black',(x,y,.045),.027,.0011,n=20)
    g.cyl('gun',(x,y,.047),.0255,.004,n=24,bev=.0006)
    hex_head(g,(x,y,.049),I3,.020,.019,'gun',bright='bright' if polished else None)
    if polished or (u.i and k==0):
        g.cyl('nickel',(x,y,.0677),.016,.00094,n=18,bev=.00027)
    protrude=u.rng.uniform(.006,.013)
    g.cyl('gun',(x,y,.0675+protrude*.5),.0093,protrude+.003,n=16)
    thread(g,(x,y,.0678),.02,.0025,protrude-.0007,'nickel' if polished else 'gun',n=14)
    g.cyl('rubbed',(x,y,.068+protrude),.008,.0007,n=16,bev=.00023)
    if not u.i and k==1:
        # Old packing cut short under the corner, one end sawn at an angle.
        R=Z(-.21)
        g.box('brass',(x+.026,y-.022,.0013),(.092,.091,.0037),.004,R)
        g.box('gun',(x+.008,y-.021,.0034),(.112,.086,.0015),.002,Z(-.144))
    g.end()

def oil_ring(u,prof):
    """A half-wiped ring from an oil pot on the curved shoulder."""
    g=u.group('Oil_crescent')
    def shoe(x):
        for (z,w,*a),(zz,ww,*b0) in zip(prof[3:],prof[4:]):
            if w>=2*x>=ww:
                return z+(zz-z)*(w-2*x)/(w-ww)
        return .028
    def xyz(x,y,dh):
        return (x,y,shoe(x)+dh)
    rng=random.Random(OIL_SEED)
    for j in range(54):
        t=j/53
        a=-.76+4.39*t
        r=.034+.00055*sin(8*a)+.00031*rng.random()
        w=.00013+.0054*(sin(pi*t)**1.14)*rng.uniform(.67,1.18)
        i=len(g.v)
        for v,h in ((-1.45,.00005),(-1,.000125),(-.62,.00019),(.79,.00021),(1.51,.000047)):
            g.v.append(xyz(.243+(r+w*v)*cos(a),.127+(r+w*v)*sin(a),h))
            g.w.append(0.)
        if j:
            for k in range(4):
                g.faces('spent_oil' if k in (1,2) else 'smudge',[(i-5+k,i-4+k,i+1+k,i+k)])
    for j in range(14):
        x,y=.25+rng.uniform(-.024,.032),.138+rng.uniform(.008,.052)
        d=rng.uniform(.00065,.0036)
        T=Y(-math.atan2(shoe(x+.001)-shoe(x-.001),.002))
        face_mark(g,xyz(x,y,.00007),T,d,d*.82,'oil',j,n=8)
    g.end()

def column(u):
    g=u.group('Hollow_casting')
    # Four rounded sand-cast edges. At the nose the enamel has been
    # burnished by the operator reaching past it to change magazines.
    # A pair of old knocks on the shoulder expose the iron only locally.
    levels=[.194,.257,.312,.328,.353,.395,.438,.471,.478,.481,
            .486,.501,.521,.536,.567,.583,.589,.595,.611,.658,.724,.776]
    rings=[(.166,.298,.524,.03),(.184,.298,.524,.03)]
    for z in levels:
        f=(z-.194)/.582
        rings.append((z,.294-.054*f,.520-.058*f,.03+.004*f))
    rings.extend([(.786,.24,.462,.034),(.786,.211,.433,.026),(.174,.27,.496,.024),
                  (.166,.27,.496,.024)])
    g.loft('iron',(0,0,0),rings,n=9,cap=False,cyclic=True)
    for k,z in enumerate(levels):
        for j in range(1,9):
            ix=(k+2)*40+j
            a=j*HALF/9
            def mark(cx,cz,wx,wz):
                return exp(-((j-cx)/wx)**2-((z-cz)/wz)**2)
            glancing=mark(3.1,.54,3.9,.107)
            bruise=mark(4.9,.481,1.85,.005)+mark(3.5,.589,1.54,.009)
            g.w[ix]=.042+.36*glancing+.98*bruise+.52*mark(6.3,.329,1.8,.021)
            depth=.00026*bruise+.00013*mark(4.6,.52,2.1,.025)
            g.v[ix]-=V((cos(a),sin(a),0))*depth
    g.loft('iron',(0,0,0),[(.155,.296,.521,.03),(.157,.3,.525,.031),(.162,.306,.531,.032),
        (.172,.306,.531,.032),(.176,.303,.528,.031),(.179,.296,.521,.03)],n=7,wear={2:.55,3:.76,4:.7})
    # Slight widening of the rim where the concentrated load of the lamp
    # table passes through the jacking bosses and the two sides of the yoke.
    g.cap_begin=len(g.v)
    g.loft('deck',(0,0,CAP_TOP),[
        (-.046,.24,.462,.031),(-.041,.244,.466,.032),(-.034,.262,.481,.032),
        (-.031,.266,.49,.032),(-.031,.278,.513,.031),(-.027,.282,.52,.032),
        (-.017,.283,.522,.032),(-.006,.283,.522,.032),(-.002,.28,.519,.031),
        (0,.274,.514,.029)],n=8,wear={2:.43,5:.46,7:.36,8:.76,9:.45},
        trim={3:'gun'})
    g.end()

def panel(z): return .147-(z-.194)*.027/.582
PANEL_R=Y(atan2(-.027,.582))@SIDE

def louvers(u):
    # A short bank of three pressed lips at the back over the wiring chase.
    # Each dark recess curves up under a folded top edge.
    g=u.group('Wiring_chase')
    R=X(HALF-atan2(.029,.582))
    c=V((0,-.26+(.601-.194)*.029/.582,.601))
    def on(x,y,z): return c+R@V((x,y,z))
    g.box('black',on(0,0,.0003),(.17,.164,.004),.02,R,5)
    g.box('iron',on(0,0,.0025),(.165,.16,.0065),.016,R,6,wear={3:.52,4:.76})
    for i in range(VENT_SLOTS):
        y=.028-i*.025
        rake=(.093,-.017,-.059)[i]
        g.box('black',on(0,y,.006),(.124,.012,.002),.005,R,3)
        g.loft('deck',on(0,y,.006),[(-.005,.126,.017,.005,0,.004),
                (.002,.126,.017,.005,0,.004),(.006,.122,.012,.004,0,.001),
                (.01,.115,.005,.002,0,-.004),(.0105,.112,.003,.001,0,-.005)],
                R@X(rake)@Z((.004,-.018,.009)[i]),4,
                wear={2:.19,3:.85},trim={0:'gun',1:'iron' if i==0 else 'door'})
    for s in (-1,1):
        for y in (-.063,.063):
            g.cyl('gun',on(.064*s,y,.0065),.006,.004,R,n=12)
            g.cyl('rubbed',on(.064*s,y,.0085),.0047,.003,R@Z(.17),n=6)
    # Cast-in beads catch the sidelight and taper out short of the foot.
    for s in (-1,1):
        axis=R@Z(-s*.035)
        g.loft('iron',on(s*.1,-.114,-.0025),[(-.246,.008,.008,.003),
            (-.232,.018,.015,.006),(-.193,.02,.019,.008),(.179,.017,.015,.006),
            (.227,.014,.013,.006),(.244,.006,.007,.002)],axis@X(-HALF),n=4,
            wear={2:.22,3:.36})
    g.end()

def hatch(u):
    g=u.group('Service_hatch')
    R=PANEL_R
    c=V((panel(.414),-.003,.414))
    def on(x,y,z): return c+R@V((x,y,z))
    g.box('black',on(0,0,.001),(.384,.335,.009),.038,R,7)
    g.loft('door',on(0,0,.004),[(-.002,.379,.329,.035),(.005,.379,.329,.035),
        (.012,.376,.326,.034),(.016,.368,.318,.032),(.017,.36,.31,.03),
        (.017,.347,.297,.026),(.015,.342,.292,.024),(.01,.338,.288,.023),(.009,.332,.282,.022)],R,8,
        wear={2:.64,3:.86,4:.67,5:.48,6:.32})
    for z in CLIPS:
        y=z-.414
        g.box('iron',on(.19,y,.006),(.052,.047,.017),.01,R)
        g.cyl('rubbed',on(.207,y,.021),.009,.02,R)
        A=R@Z(u.rng.uniform(-.19,.2))
        clip=on(.207,y,.026)
        g.box('rubbed',clip-A.col[0]*.018,(.066,.021,.009),.008,A,4,wear={2:.53,3:.91,4:.86})
        g.cyl('gun',on(.207,y,.031),.011,.003,R,n=18)
        hex_head(g,on(.207,y,.032),R,.008,.006,'nickel')
        g.box('door',on(-.194,y,.009),(.061,.042,.014),.006,R)
        g.cyl('gun',on(-.194,y,.019),.009,.061,R@X(HALF))
        if not u.i and z==CLIPS[-1]:
            # The service hatch lost its taper pin. The zinc replacement
            # sticks proud of the upper knuckle and has a thin copper keeper.
            up=R@X(-HALF)
            g.cyl('fresh_zinc',on(-.194,y+.035,.019),.0068,.008,up,14,.0009)
            g.cyl('nickel',on(-.194,y+.04,.019),.009,.004,up,16,.00085)
            g.cyl('copper',on(-.194,y+.033,.019),.0085,.0016,up,14,.0004)
        for side in (-1,1):
            g.cyl('iron',on(-.194,y+side*.022,.019),.011,.016,R@X(HALF),n=20,bev=.0012)
            g.cyl('gun',on(-.194,y+side*.031,.019),.0065,.005,R@X(HALF),n=16)
        g.cyl('rubbed',on(-.194,y,.019),.010,.025,R@X(HALF),n=18,bev=.0012)
        for x in (-.214,-.173):
            g.cyl('gun',on(x,y,.016),.005,.005,R,n=12)
    if not u.i:
        overpaint(g,on,R)
    g.end()
def overpaint(g,on,R):
    """Two brushfuls over the old equipment number on I."""
    for j in range(3):
        A=R@Z(.054-.019*j)
        g.box('touchup',on(.004+j*.003,.013+.013*j,.0131+j*.00012),
              (.169-.008*j,.029,.00031),.004,A,n=3)
    # Last traces of the original stencil visible through the repair.
    stamped(g,on(.061,.026,.01354),'undercoat','6',.033,R@Z(.027),depth=.000032)
    rng=random.Random(BRUSH_SEED)
    for s in (-1,1):
        for j in range(13):
            y=rng.uniform(.004,.05)
            x=s*rng.uniform(.076,.088)
            g.box('touchup',on(x+.006,y,.01317),(.013,.0017,.00024),.0007,R@Z(.043),1)

def table(u):
    g=u.group('Tilt_table',True)
    y0,y1=b.TABLE_Y; yc=(y0+y1)/2; z=b.TABLE_Z
    w,d=b.TABLE_W,y1-y0
    # The deck casting rolls down at the back, milled flat along the top
    # and separated from its reinforcement underneath by a dark ledge.
    g.loft('deck',(0,yc,z),[
        (-BED_H,w-.023,d-.022,.029),(-BED_H+.0018,w-.014,d-.014,.033),
        (-BED_H+.0052,w-.008,d-.008,.036),(-BED_H+.009,w-.006,d-.006,.037),
        (-.033,w-.006,d-.006,.037),(-.028,w-.006,d-.006,.037),
        (-.015,w-.006,d-.006,.037),(-.012,w-.008,d-.008,.036),
        (-.011,w-.014,d-.014,.033),(-.009,w-.014,d-.014,.033),
        (-.009,w-.004,d-.004,.038),(-.007,w,d,.04),
        (-.003,w,d,.04),(-.0012,w-.0016,d-.0016,.0392),(0,w-.006,d-.006,.037)],
        n=10,wear={1:.51,2:.87,3:.7,7:.35,11:.32,12:.89,13:1.,14:.33},
        trim={7:'gun',8:'black',9:'gun',10:'rubbed'})
    # The sound unit is hung from an offset tongue below the table. The
    # +Y flange reaches one millimetre inside the back of its casting.
    g.box('iron',(-.111,y1-.081,z-.077),(.183,.156,.079),.019,n=6,bev=.006)
    g.box('deck',(-.125,y1-.008,z-.091),(.161,.018,.159),.015,n=6,bev=.003)
    g.box('black',(-.125,y1-.001,z-.091),(.151,.003,.147),.013,n=4)
    for x in (-.179,-.071):
        g.cyl('gun',(x,y1-.018,z-.148),.014,.004,BACK)
        hex_head(g,(x,y1-.019,z-.148),BACK,.011,.009,'nickel')
    # Cast stiffeners beneath the table leave the adjustment gap clear.
    for s in (-1,1):
        g.box('iron',(.153*s,yc-.05,z-BED_H-.004),(.019,.502,.013),.009,bev=.003)
    # Two keeper screws below the near rail. Leave the long edge quiet.
    for y in (-.789,-.516):
        ax=(w/2-.003,y,z-.025)
        g.cyl('black',ax,.0088,.001,SIDE,n=24,bev=.0002)
        slotted(g,ax,SIDE,.00575,'gun' if u.i else 'nickel')
    g.end()

def lock_handle(u):
    g=u.group('Bed_stop',True)
    R=SIDE@Z(-.91 if not u.i else -1.65)
    c=V((.203,-.641,b.TABLE_Z-.031))
    def on(x,y,z): return c+R@V((x,y,z))
    g.box('deck',(.184,c.y,c.z-.014),(.046,.067,.047),.012,bev=.004)
    g.turn('gun',c,[(0,.024),(.011,.023),(.013,.02),(.014,.017),(.028,.016),(.03,.014)],R,n=28,
           trim={2:'brass',3:'rubbed'})
    g.cyl('nickel',on(0,0,.03),.009,.005,R,22)
    slotted(g,on(0,0,.032),R,.0052,'gun')
    g.turn('nickel',on(0,0,.021),[(.012,.0065),(.02,.006),(.054,.004),(.061,.006)],R@Y(HALF),16,cap=False)
    g.turn('phenolic',on(0,0,.021),[(.052,.006),(.054,.008),(.067,.009),(.088,.0113),
              (.089,.0108),(.09,.0114),(.093,.0115),(.097,.0115),(.1,.01),
              (.102,.006),(.1025,.003)],R@Y(HALF),20,trim={4:'ebonite',7:'nickel',8:'gun'})
    g.cyl('bright',on(.102,0,.021),.0047,.0018,R@Y(HALF),n=14,bev=.00048)
    g.cyl('brass',on(.056,0,.021),.0086,.003,R@Y(HALF),n=18)
    g.end()

def trunnion(u):
    g=u.group('Front_trunnion')
    pivot=u.q(0,-.464,b.TABLE_Z-BED_H-.057)
    y,z=pivot.y,pivot.z
    for s in JACK_SIDES:
        R=SIDE if s==1 else Y(pi)@SIDE
        # Tapered yokes curve into a rolled bearing. Feet overlap the cap.
        g.loft('iron',(.096*s,y,CAP_TOP),[(-.002,.069,.119,.019),(.005,.069,.118,.019),
            (.011,.063,.113,.019),(.02,.055,.097,.017),(.042,.051,.088,.013),
            (.08,.048,.084,.012)],n=6,wear={1:.44,2:.38})
        c=V((s*.096,y,z))
        g.turn('iron',c,[(-.034,.039),(-.031,.044),(-.027,.045),(.025,.045),
              (.03,.044),(.033,.041),(.034,.038),(.034,.031)],R,44,
              wear={1:.55,3:.24,4:.73,5:.91,6:.44})
        def xface(h):return c+R.col[2]*h
        g.cyl('black',xface(.034),.033,.0018,R,36)
        g.cyl('gun',xface(.037),.030,.005,R,36)
        g.cyl('brass' if u.i else 'fresh_zinc',xface(.04),.025,.003,R,40,bev=.00115)
        hex_head(g,xface(.0415),R,.022,.013,'fresh_zinc' if not u.i else 'gun',
                 angle=.48+1.65*u.i,bright='bright' if not u.i else 'rubbed')
        g.cyl('gun',xface(.054),.011,.004,R,24)
        g.cyl('fresh_zinc' if not u.i else 'gun',xface(.058),.0095,.0075,R,28)
        g.cyl('gun',xface(.0617),.0055,.0005,R,n=24,bev=.00014)
        # A tiny cross-drill and spring split pin retain the replacement axle.
        if s==1:
            g.cyl('black',xface(.06198),.0023,.0007,R,n=14,bev=.0002)
            p=xface(.0585)
            axis=R@Z(1.06 if not u.i else -.17)
            pts=[(-.021,-.005),(-.015,-.003),(-.011,-.0011),(.0097,-.0011),
                 (.014,-.0037),(.0175,-.0027),(.0186,.0003),(.017,.0032),
                 (.013,.0038),(.0095,.0011),(-.0096,.0011),(-.012,.003),(-.013,.008)]
            g.tube('nickel' if u.i else 'fresh_zinc',fair([p+axis@V((x,y,0)) for x,y in pts],3),.00116,12)
            # A witness line split at the seam, just enough to tell if the nut shifts.
            H=R@Z(-1.914)
            for d,z0,w in ((.0266,.0396,.0048),(.0232,.04158,.0031)):
                g.box('oxide',xface(z0)+H.col[0]*d,(w,.0019,.00034),.00052,H,n=2)
        # The grease cup hides in the back of the casting, angled for a gun.
        G=X(.94)
        p=c+G.col[2]*.043
        g.cyl('gun',p,.009,.01,G,6)
        g.turn('brass',p,[(.003,.006),(.008,.0045),(.012,.0055),(.014,.0047),(.015,.0025)],G,12)
    g.cyl('gun',pivot,.024,.25,SIDE,28)
    g.cyl('iron',pivot,.043,.118,SIDE,36,.003)
    g.box('iron',(0,y,z+.032),(.119,.084,.061),.011)
    g.end()

def jacks(u):
    for s in JACK_SIDES:
        g=u.group('Elevating_screw_'+('near' if s>0 else 'far'))
        c=u.q(s*.093,-.841,b.TABLE_Z-BED_H)
        x,y,z=c
        def pos(h): return (x,y,CAP_TOP+h)
        g.turn('iron',pos(0),[(-.002,.045),(.003,.045),(.009,.042),(.012,.041),(.021,.04),(.025,.038),(.026,.035)],
               n=32,wear={4:.49,5:.79,6:.42})
        g.cyl('gun',pos(.026),.033,.003,n=28)
        g.cyl('nickel',pos(.029),.031,.003,n=28)
        hex_head(g,pos(.0305),I3,.028,.017,'nickel',bright='fresh_zinc')
        hex_head(g,pos(.048),I3,.026,.010,'gun',bright='bright')
        if s==1 and not u.i:
            # A line of ochre locking paint over both flats, interrupted
            # at the wrench bruises. Follow the actual six-sided contours.
            e=len(g.v)
            for start in (-144,-72):
                ring=g.v[e+start+18:e+start+36]
                k=max((2,5,8,11,14,17),key=lambda i:(ring[i]+ring[(i+1)%18]).x)
                left,right=ring[k],ring[(k+1)%18]
                up=V((0,0,1))
                n=(right-left).cross(up).normalized()
                f=max(.22,min(.78,(y+.003-left.y)/(right.y-left.y)))
                v0=left.lerp(right,f)
                depth=.0119 if start==-144 else .0068
                q=V((v0.x,v0.y,CAP_TOP+(.0324 if start==-144 else .0493)))
                pts=[q+up*h+n*.0001 for h in [0,depth*.2,depth*.7,depth]]
                g.tube('faded',pts,[.0014,.0017,.0013,.0010],7)
        g.cyl('gun',(x,y,(CAP_TOP+z)/2),.014,z-CAP_TOP,I3,28)
        thread(g,pos(.057),.030,.003175,.070,n=22)
        g.turn('gun',c,[(-.043,.019),(-.041,.023),(-.036,.024),(-.032,.023),
            (-.028,.02),(-.014,.02),(-.012,.021)],n=30,trim={1:'brass',2:'rubbed'})
        # Spherical seat in a tilted socket under the deck.
        p=c
        g.turn('deck',p,[(-.032,.021),(-.029,.028),(-.024,.032),(-.016,.034),
            (-.01,.035),(-.006,.042),(.002,.043)],u.from_bed.to_3x3(),n=32,wear={1:.64,2:.35})
        slotted(g,(x+s*.032,y,z-.019),SIDE if s>0 else Y(-HALF),.0041,'brass')
        if s>0:
            # The foot of the collar retains dark grease, wiped away in front.
            for j in range(7):
                a=.57+.171*j
                q=V(pos(.000052))+V((.045*cos(a),.045*sin(a),0))
                face_mark(g,q,Z(a),.003+.00055*j,.0057,'smudge',57+j,n=11)
            g.cyl('smudge',pos(.0581),.0166,.0014,n=24,bev=.0005)
        g.end()

def wheel(u):
    # A slow reduction, operated by a dished cast handwheel. Its crank is
    # intentionally at a different hour on each stand.
    g=u.group('Fine_pitch_wheel')
    R=PANEL_R
    c=V((panel(.676),-.091,.676))
    def on(x,y,z): return c+R@V((x,y,z))
    g.turn('door',c,[(-.003,.09),(.005,.089),(.011,.0875),(.018,.086),(.021,.0835),
        (.022,.081),(.021,.079),(.019,.078),(.006,.0767),(.003,.073),(.002,.062)],R,60,
        trim={8:'black',9:'black'},wear={2:.28,3:.7,4:1.,5:.85,6:.50})
    g.turn('gun',c,[(.001,.041),(.006,.037),(.007,.034),(.007,.024),(.014,.022)],R,36)
    g.turn('rubbed',c,[(.010,.016),(.012,.021),(.015,.022),(.033,.021),(.035,.02),(.039,.016)],R,32,
           wear={2:.48,4:.74})
    g.cyl('brass',on(0,0,.039),.014,.0034,R,n=32)
    hex_head(g,on(0,0,.0405),R,.012,.0085,'gun',bright='nickel')
    g.cyl('nickel',on(0,0,.049),.0057,.002,R,22,bev=.00035)
    g.cyl('black',on(0,0,.050),.0014,.0006,R,12,bev=.0002)
    # Oval rim, rolled bright on the exposed quadrant. Wider flat on the
    # inside of the rim than on the outer surface.
    prof=[(.028+.0105*sin(k*pi/9),.064+.009*cos(k*pi/9)) for k in range(18)]
    g.turn('rubbed',c,prof,R,72,cap=False,cyclic=True,
           wear={0:.82,1:.93,2:.93,3:1.,4:.98,5:.92,6:.87,7:.72,8:.33,17:.45})
    # Hand polish and chips occupy two arcs of the rim. The
    # operator grips it where the crank does not get in the way.
    phase=-.81 if not u.i else 2.59
    for j in range(72):
        a=2*pi*j/72-phase
        touch=exp(3.7*(cos(a-3.04)-1))+.93*exp(5.5*(cos(a+1.54)-1))
        for k in (0,1,2,3,4,5,6,7,8,17):
            ix=len(g.w)-18*72+72*k+j
            g.w[ix]*=.86+touch*(1.29+.27*sin(14*a)+.18*cos(k*4+a))
    for j in range(WHEEL_SPOKES):
        a=phase+2*pi*j/WHEEL_SPOKES
        A=R@Z(a)@Y(HALF)
        # Soft cradle-shaped spokes and a web that fattens into both castings.
        g.loft('iron',c,[(.015,.021,.027,.008,-.022,0),
            (.024,.016,.018,.006,-.023,0),(.039,.012,.014,.005,-.025,0),
            (.052,.013,.018,.006,-.027,0),(.059,.018,.032,.007,-.028,0),
            (.063,.018,.034,.007,-.028,0)],A,4,wear={1:.32,2:.47,3:.44})
        if j==0:
            q=on(.06*cos(a),.06*sin(a),.026)
            g.turn('rubbed',q,[(-.01,.012),(-.008,.014),(.009,.014),(.014,.011)],R,n=24,wear={2:.69})
            g.turn('nickel',q,[(.011,.01),(.015,.01),(.017,.008),(.019,.007),(.025,.007)],R,24)
            g.turn('phenolic',q,[(.021,.007),(.022,.009),(.024,.0095),(.03,.008),
                (.041,.0095),(.052,.012),(.06,.013),(.065,.012),(.069,.009),(.07,.006)],R,n=24,trim={1:'brass',7:'nickel',8:'rubbed'})
            slotted(g,q+R.col[2]*.07,R,.004,'nickel')
    g.end()

def thumb(g,p,R,seed):
    # The pooled edges of a grease mark broken into offset fingerprint arcs.
    rng=random.Random(seed)
    R=R@Z(rng.uniform(-1,1))
    face_mark(g,p,R,.0067,.0097,'fingermark',seed,n=23,wobble=.24)
    for j in range(4,19):
        a0=rng.uniform(-.32,.72)
        a1=rng.uniform(2.3,4.62)
        arc=[]
        for h in range(13):
            a=a0+(a1-a0)*h/12
            r=.000368*j+.00015*cos(a*3+.15*j)
            arc.append(V(p)+R@V((cos(a)*r,sin(a)*r*1.3+.00095,.000075)))
        g.tube('oil',arc,.00012,3,cap=False)

def rating(g,on,R):
    # Dark screened brass plate attached with a single rivet at each end.
    p=on(0,-.045,.0825)
    A=R@Z(.009 if g.u.i else -.018)
    def q(x,y,z): return p+A@V((x,y,z))
    g.box('brass',p,(.085,.024,.0014),.003,A,n=4,bev=.0003)
    g.box('ebonite',q(0,0,.00071),(.082,.021,.00035),.002,A,n=4,bev=.0001)
    g.box('brass',q(0,-.00032,.00091),(.059,.00045,.00014),.00018,A,1)
    stamped(g,q(0,.0044,.00099),'foil','LAMP  SUPPLY',.0089,A,spacing=1.21)
    stamped(g,q(0,-.0051,.00099),'foil','115 V    60 CY',.0075,A,spacing=1.13)
    for s in (-1,1):
        g.turn('nickel',q(.036*s,0,0),[(.0007,.0023),(.0016,.0023),(.0021,.0017),(.0024,.0008)],A,12)

def transformer(u):
    g=u.group('Pilot_transformer')
    R=PANEL_R
    c=V((panel(.68),.11,.68))
    def on(x,y,z): return c+R@V((x,y,z))
    g.box('deck',c,(.153,.163,.023),.014,R,n=4,bev=.003)
    # Stack of cooling ribs around the rear of the transformer case with the
    # enamel switch plate and Bakelite selector in front.
    g.box('gun',on(0,0,.028),(.132,.143,.04),.013,R,4,bev=.005)
    for j in range(4):
        g.box('door',on(0,0,.014+j*.0074),(.141,.151,.0042),.013,R,4,bev=.0013)
    g.box('door',on(0,0,.052),(.136,.15,.046),.016,R,n=6,bev=.007,wear={3:.44,4:.79,5:.33})
    g.box('black',on(0,0,.075),(.121,.138,.0035),.009,R,n=5)
    g.loft('deck',c,[(.075,.122,.14,.01),(.079,.122,.14,.01),(.081,.12,.138,.009),
           (.082,.116,.134,.007),(.082,.111,.129,.006),(.081,.109,.127,.006),
           (.0821,.106,.124,.004)],R,n=5,wear={1:.44,2:.96,3:.88,4:.5},trim={4:'gun'})
    rating(g,on,R)
    switch=on(0,.011,.082)
    a=.77 if u.i else -.77
    T=R@Z(a)
    g.turn('ebonite',switch,[(-.001,.034),(.001,.034),(.002,.033),(.002,.03),(.001,.029)],R,48)
    g.turn('brass',switch,[(.001,.03),(.0035,.03),(.0045,.028),(.0045,.026),(.004,.025)],R,48)
    g.turn('ebonite',switch,[(.002,.026),(.008,.026),(.009,.025),(.01,.025),(.011,.024),(.012,.021)],R,48)
    g.loft('phenolic',switch,[(.009,.026,.048,.009),(.013,.022,.048,.009),
        (.022,.016,.045,.007),(.032,.014,.04,.006),(.034,.012,.036,.005),(.035,.008,.032,.004)],T,n=6,trim={0:'gun'})
    g.box('brass',switch+T@V((0,.010,.035)),(.0036,.0106,.00049),.0016,T)
    g.box('porcelain',switch+T@V((0,.010,.0353)),(.0022,.0092,.00042),.001,T)
    for s,word in ((-1,'OFF'),(1,'ON')):
        stamped(g,on(.03*s,.042,.08222),'foil',word,.0088,R)
        g.box('foil',on(.025*s,.036,.08224),(.0012,.005,.00037),.0003,R@Z(-.77*s),n=2)
    for h in (-1,1):
        for v in (-1,1):
            m='brass' if (not u.i and v==-1 and h==1) else 'nickel'
            slotted(g,on(.048*h,.055*v,.08215),R,.0046,m)
    thumb(g,on(.042,-.005,.08215) if not u.i else on(-.043,.017,.08215),R,SEED+u.i)
    g.end()


def fair(points,sub=6):
    """Cubic interpolation with chord-length tangents between surveyed fittings."""
    p=list(map(V,points))
    p=[2*p[0]-p[1]]+p+[2*p[-1]-p[-2]]
    out=[]
    for a,b0,c,d in zip(p,p[1:],p[2:],p[3:]):
        ab,bc,cd=[(q-p0).length for p0,q in [(a,b0),(b0,c),(c,d)]]
        da=(c-a)*bc/(ab+bc); db=(d-b0)*bc/(bc+cd)
        for j in range(sub):
            t=j/sub
            out.append(b0*((1+2*t)*(1-t)**2)+da*(t*(1-t)**2)+c*((3-2*t)*t*t)-db*((1-t)*t*t))
    return out+[p[-2]]

def tremor(ob):
    ob.shape_key_add(name='STAND_Fixed_ends')
    k=ob.shape_key_add(name='STAND_Motor_tremor')
    sk=ob.data.shape_keys
    sk.name='STAND_I_Slack'
    k.slider_min=-1
    for vert in k.data:
        z=vert.co.z
        f=max(0,min(1,(z-.126)/.725))
        w=sin(pi*f)**2
        # Stiffer at the terminals. The high, worn splice transmits
        # the motor's motion across the unsupported length.
        vert.co.x+=.0028*w
        vert.co.y+=.00215*w*(.45+.55*sin(4*f))
    for frame in range(0,b.TOTAL+2):
        t=frame/b.FPS
        k.value=(.63+.13*cos(3.7*t))*sin(2*pi*4.1*t+.14*sin(5*t))+.21*sin(2*pi*6.9*t+1.7)
        k.keyframe_insert('value',frame=frame)
    sk.animation_data.action.name='STAND_I_Lead_flex'
    b.story(sk)

def sample_span(pts,step):
    points=[]
    run=0.
    target=0.
    for a,b0 in zip(pts,pts[1:]):
        d=(b0-a).length
        while run+d>=target:
            points.append(a.lerp(b0,(target-run)/max(d,.000001)))
            target+=step
        run+=d
    return points

def service(u):
    g=u.group('Floor_connection')
    g.box('door',(0,-.486,.043),(.332,.122,.089),.014,n=4,bev=.004)
    g.box('black',(0,-.486,.088),(.327,.119,.003),.013,n=4)
    g.box('iron',(0,-.486,.093),(.336,.126,.008),.014,n=4,wear={3:.81,4:.73})
    for x,y in BOX_SCREWS:
        slotted(g,(x,-.486+y,.097),I3,.0058,'nickel' if x>0 else 'gun')
    for s in (-1,1):
        c=V((s*.072,-.546,.053))
        g.cyl('black',c,.027,.007,BACK,n=20)
        hex_head(g,c+V((0,-.003,0)),BACK,.023,.013,'gun',bright='nickel')
        g.turn('cable',c,[(.014,.018),(.02,.017),(.023,.016),(.027,.013),(.028,.012)],BACK,20)
        g.cyl('gun',(s*.134,-.486,.001),.019,.005,n=16)
    g.cyl('rubbed',(.168,-.49,.035),.016,.019,SIDE,8)
    g.cyl('gun',(.181,-.49,.035),.011,.019,SIDE,12)
    g.end()

def cord_grip(u,s,terminal):
    """True pickup at ARC_TERMINALS, including the hidden through-bushing."""
    g=u.group('Cord_grip_'+('red' if s>0 else 'black'))
    T=u.from_bed.to_3x3()@X(pi)
    c=u.q(*terminal)
    along=T.col[2]
    g.cyl('gun',c+along*(BED_H/2),.016,BED_H,T,n=18)
    c+=along*BED_H
    g.cyl('door',c,.033,.009,T,32,.0015)
    g.cyl('gun',c+along*.005,.029,.004,T,24)
    hex_head(g,c+along*.007,T,.024,.012,'brass',bright='nickel')
    g.turn('gun',c,[(.018,.018),(.019,.02),(.025,.02),(.027,.017),(.032,.016),(.034,.014)],T,n=28)
    g.turn('cable',c,[(.028,.016),(.034,.017),(.043,.016),(.046,.014),(.049,.014),
           (.052,.015),(.062,.0145),(.068,.012),(.069,.0106)],T,n=24,
           trim={3:'oxide' if s==1 else 'black',4:'ebonite'})
    for k in range(3):
        g.cyl('ebonite',c+along*(.053+k*.004),.01595-.00045*k,.0022,T,n=20,bev=.00055)
    g.end()
    return c+along*.060

def wrapped(g,path,pitch,turns,profile,mats,n,uneven=0,offset=0):
    """Spiral armour, also the helix of ridges of overlapping friction tape.

    Interpolate along a sampled centreline in physical units. Use a transported
    frame, so curvature reversals do not flip the wrap. The rising seam closes
    onto its next turn rather than forming rings floating on a smooth tube.
    """
    step=.001
    q=sample_span(path,step)
    t=(q[1]-q[0]).normalized(); x=t.orthogonal().normalized()
    frames=[]
    for j,c in enumerate(q):
        t=(q[min(j+2,len(q)-1)]-q[max(0,j-2)]).normalized()
        y=t.cross(x).normalized()
        x=y.cross(t)
        frames.append((x,y))
    def vertex(a,d,r):
        index=max(0,min((d+offset)/step,len(q)-1.00001))
        k=int(index); f=index-k
        x=frames[k][0].lerp(frames[k+1][0],f)
        y=frames[k][1].lerp(frames[k+1][1],f)
        return q[k].lerp(q[k+1],f)+(x*cos(a)+y*sin(a))*r
    start=len(g.v)
    for turn in range(turns):
        for j,(h,r) in enumerate(profile):
            for i in range(n):
                f=i/n
                v=turn+h+f
                a=f*2*pi
                # An old splice is wrapped by hand, the ridges wander.
                z=v*pitch+uneven*.00135*(sin(v*2.18)+.61*cos(2*a+v*.61))
                # The old wrap folds over once near the end.
                z+=uneven*.00175*sin(v*1.24+.32)
                rr=r+uneven*.00031*(cos(a*3+.7*v)+sin(1.83*v)+.6*sin(v*6.4))
                if uneven: rr+=.0007*exp(-((v-6.2)**2)/.72)
                wear=0.
                if not uneven and not g.u.i:
                    # The armour is rolled flat stock with an interlocking lip.
                    # Rings close up on the inside of a bend. A tool has struck
                    # one short section through to the zinc on four high spots.
                    shoulder=(0.,.13,.76,1.,.74,.07)[j]
                    contact=exp(5.2*(cos(a-4.04)-1))
                    dent=exp(-((v-27.2)/1.77)**2)*contact
                    rub=exp(-((v-47)/4.1)**2+3.6*(cos(a-3.44)-1))
                    z+=.00030*sin(1.28*v+.42*cos(a))+.00017*cos(2.49*v+a)
                    z+=.00066*sin(.65*v+1.03*cos(a))*exp(-((v-56.)/6.)**2)
                    z+=.00109*dent-.00045*rub
                    rr+=.00013*sin(2*a-v*.4)+.00008*cos(3*a+2.11*v)-.00114*dent
                    wear=shoulder*(.30+.19*cos(1.05*v+sin(v*.82))+.36*contact+1.03*dent+.74*rub)
                    wear+=.88*shoulder*exp(-((v-54.)/1.74)**2+3.9*(cos(a-4.66)-1))
                g.v.append(vertex(a,z,rr))
                g.w.append(wear)
    m=len(profile)
    for layer in range(turns*m-1):
        a=start+layer*n
        faces=[(a+i,a+i+1,a+i+n+1,a+i+n) for i in range(n-1)]
        if layer+m+1<turns*m:
            faces.append((a+n-1,a+n*m,a+n*(m+1),a+2*n-1))
        g.faces(mats[layer%m],faces)
    if 'tar' in mats:
        # Torn bias-cut end of the repair on the sheath. The backing
        # stays bonded at one side, three fibres have pulled loose.
        def flap(s,t):
            a=3.16+1.39*t+.078*s*sin(4*pi*t)
            d=.027+.0097*s+.0022*t+.00057*sin(6*s-2*t)
            r=.01358+.00141*t+.00027*sin(12*s+3*t)+.00144*(s*t)**3
            return vertex(a,d,r)
        loops=[]
        for j in range(13):
            t=j/12
            f=flap(0,t)
            axis=(flap(1,t)-f).normalized()
            n0=(flap(.5,t+.01)-flap(.5,t-.01)).cross(axis).normalized()
            loops.append([flap(s,t)+n0*h for s,h in [
                (0,.00022),(.22,.00023),(.74,.00023),(1,.00023),
                (1,-.00015),(.74,-.00015),(.22,-.00015),(0,-.00015)]])
        g.join(loops,'tar')
        for j in (0,1,2):
            p=flap(.44+.255*j,.965)
            g.tube('cotton_core',fair([p,p+V((.00085,.001,-.00042)),
                p+V((.0012,.0029,-.0011*j)),p+V((.001,.0032+.0014*j,-.0042+.00083*j))],3),
                .000165,5)

def patched(g,pts,length):
    q=sample_span(pts,.005)
    j=int(length/.005)
    g.tube('tape',q[j:j+19],[.01043,.0116]+[.01167]*15+[.01165,.01045],16)
    wrapped(g,pts,.009,8,[(0.,.01152),(.13,.01255),(.31,.01242),(.77,.01207)],
            ('black','tape','tape','ebonite'),28,uneven=1,offset=length+.004)

def relay_flex(g,pts):
    """A later control wire in cloth insulation tied to the idle lamp feed.
    Droops independently between the three ties and has its own inlet gland.
    """
    q=sample_span(pts,.012)
    binds=(14,36,55)
    lengths=[(0,.046,-.008),(4,.033,-.016),
             (14,.0144,-.001),(24,.039,-.028),(30,.027,-.009),
             (36,.0144,-.001),(45,.021,.022),(55,.0144,-.001),(60,.026,.0)]
    trace=[q[i]+V((x,y,0)) for i,x,y in lengths]
    start=trace[0]+V((0,0,.064))
    end=V((-.062,-.51,.096))
    route=[start,trace[0],*trace[1:],(-.069,-.579,.217),(-.055,-.533,.18),
           (-.061,-.511,.148),end]
    g.tube('braid',fair(route,4),.00425,9)
    g.cyl('ebonite',start+V((0,0,-.007)),.011,.019,n=14)
    hex_head(g,end,I3,.011,.009,'nickel',angle=.62)
    g.cyl('ebonite',end+V((0,0,.012)),.007,.013,n=14)
    for k,j in enumerate(binds):
        t=(q[j+1]-q[j-1]).normalized()
        c=q[j]+V((.004,0,0))
        R=t.to_track_quat('Z','Y').to_matrix()@Y((.05,-.041,.108)[k])
        g.turn('tape',c,[(-.011,.014),(-.010,.0155),(-.007,.01545),(-.006,.016),
            (.004,.0162),(.005,.0157),(.009,.01555),(.010,.014)],R,14,trim={2:'ebonite',5:'cable'})

def floor_stains(u):
    """Deposits at the casting toe and the two screw-down cable saddles.
    Remain within the stand footprint and clear of the rug and traffic lane.
    """
    g=u.group('At_the_foot')
    rng=random.Random(827-49*u.i)
    for h in range(2):
        # The broom reaches the middle more often than the bolt corners.
        for j in range(44):
            f=j/43
            edge=.0023+rng.random()**2*.0056+.012*exp(-((f-.88)/.16)**2)
            def pos(x,z):
                if h==0:return (.30+x,-.347+.707*f,z)
                return (-.255+.514*f,-.40-x,z)
            i=len(g.v)
            g.v.extend((pos(-.009,.00016),pos(.38*edge,.00009),pos(edge,.000025)))
            g.w.extend([0.]*3)
            if j:
                g.faces('smudge',[(i-3,i-2,i+1,i)])
                g.faces('sweep',[(i-2,i-1,i+2,i+1)])
    for k in range(18 if u.i==0 else 9):
        x=.302+rng.random()**2*.058
        y=.102+rng.gauss(0,.041) if k<10 else -.15+rng.gauss(0,.05)
        r=rng.uniform(.0012,.0057)
        face_mark(g,(x,y,.00003),Z(rng.uniform(-pi,pi)),r,r*.88,
                  'sweep' if k%3 else 'smudge',100+k,7,.28)
    if not u.i:
        for j,y in enumerate((-.226,-.358)):
            A=Z(.055 if j else -.031)
            c=V((.3497,y,0))
            g.tube('gun', [c+A@V((x,0,z)) for x,z in [(-.023,.001),(-.009,.0015),
                (-.007,.006),(-.005,.011),(0,.013),(.005,.011),(.007,.0065),
                (.009,.0015),(.022,.0013)]],.0025,7)
            for s in (-1,1):
                p=c+A@V((s*.017,0,.0018))
                g.box('gun',p,(.015,.013,.0028),.002,A,n=1)
                g.cyl('nickel',p+V((0,0,.002)),.0038,.0028,A,n=9)
    g.end(42)

def cables(u):
    for s,terminal in zip((-1,1),b.ARC_TERMINALS):
        c=cord_grip(u,s,terminal)
        g=u.group(('Positive' if s>0 else 'Return')+'_lead')
        # A stiff boot then a long weighted slack loop into the box from
        # the rear. On I the feeds change sides and pass at different depths.
        if not u.i and s>0:
            route=[(.152,-.323,.806),(.185,-.437,.662),(.149,-.507,.478),
               (.038,-.557,.289),(-.04,-.635,.17),(-.071,-.664,.103),
               (-.072,-.643,.065)]
        elif not u.i:
            route=[(-.153,-.299,.846),(-.179,-.421,.746),(-.19,-.484,.608),(-.126,-.494,.389),
                (.031,-.477,.248),(.094,-.541,.167),(.094,-.621,.10),(.077,-.624,.066)]
        elif s>0:
            route=[(.155,-.295,.781),(.181,-.342,.605),(.152,-.406,.391),
               (.111,-.55,.179),(.08,-.617,.094),(.073,-.62,.066)]
        else:
            route=[(-.155,-.306,.802),(-.175,-.387,.622),(-.177,-.475,.385),
               (-.112,-.612,.195),(-.087,-.652,.108),(-.075,-.634,.068)]
        end=s*.072*(1 if u.i else -1)
        pts=fair([c,c+V((0,-.003,-.029)),*route,(end,-.598,.053),(end,-.56,.053)],sub=8)
        g.tube('cable',pts,.0105,14)
        if s>0:
            path=sample_span(pts,.003)
            k=47 if u.i else 72
            g.tube('tag_red',path[k-6:k],[.01026,.011,.01137,.011,.011,.01034],16,
                   trim={1:'tape',4:'ebonite'})
            if not u.i:
                patched(g,pts,.218)
        if s<0 and u.i:
            relay_flex(g,pts)
        ob=g.end()
        if s>0 and not u.i: tremor(ob)

def conduit(u):
    g=u.group('Flexible_drive')
    c=u.q(-.167,-.333,b.TABLE_Z-.115)
    pts=fair([c,c+V((-.003,0,-.045)),(-.185,.309,.721),(-.209,.272,.548),
              (-.248,.204,.347),(-.238,.119,.231),(-.205,.096,.219),(-.157,.096,.22)],sub=10)
    # Rounded interlocked sections of flexible metal conduit. A low-contrast
    # return run through shadow on the drive side of the machine.
    length=sum((a-b0).length for a,b0 in zip(pts,pts[1:]))
    pitch=.0068
    if u.i:
        wrapped(g,pts,pitch,int(length/pitch)-1,[(0,.01185),(.18,.01282),(.31,.01326),
                (.67,.01324),(.834,.01297)],('gun','gun','rubbed','gun','gun'),12)
    else:
        wrapped(g,pts,pitch,int(length/pitch)-1,
                [(0,.01197),(.14,.01231),(.21,.01311),(.34,.01335),(.707,.01317),(.84,.01208)],
                ('gun','armour','armour','armour','armour','gun'),20)
        # A few turns of blackened friction tape keep the split
        # seam from snagging. Dust has caught in its overlap.
        wrapped(g,pts,.0092,4,[(0,.01304),(.13,.01439),(.32,.01432),(.86,.01398)],
                ('cable','tar','tar','tape'),22,uneven=.57,offset=.239)
    g.cyl('gun',c+V((0,0,-.011)),.019,.027,I3,n=8)
    g.cyl('nickel',c+V((0,0,-.029)),.016,.014,I3,n=18)
    g.cyl('door',(-.149,.096,.22),.032,.015,SIDE,24,bev=.003)
    hex_head(g,(-.154,.096,.22),Y(-HALF),.024,.014,'gun',bright='nickel')
    g.cyl('rubbed',(-.175,.096,.22),.017,.018,SIDE,n=18)
    ob=g.end(54)
    if not u.i:
        # The casing stays still. A slight buzz in the long unsupported
        # return changes the glints on the metal without moving the sockets.
        ob.shape_key_add(name='STAND_Clamps')
        key=ob.shape_key_add(name='STAND_Flex')
        sk=ob.data.shape_keys
        sk.name='STAND_I_Sheath'
        key.slider_min=-1
        for pt in key.data:
            f=min(1,max(0,(pt.co.z-.259)/.539))
            w=sin(pi*f)**2
            pt.co.y+=.00081*w
            pt.co.x+=.00041*w*cos(pi*f)
        for fr in range(0,b.TOTAL+2):
            t=fr/b.FPS
            key.value=(.62+.17*cos(4.2*t))*sin(2*pi*4.1*t+1.16)+.20*sin(2*pi*6.95*t+.8)
            key.keyframe_insert('value',frame=fr)
        sk.animation_data.action.name='STAND_I_Sheath_response'
        b.story(sk)

def pedal(u):
    g=u.group('Changeover_treadle')
    c=u.q(*b.PEDAL,0); c.z=0
    R=Z(-.095 if u.i else .13)
    def on(x,y,z): return c+R@V((x,y,z))
    g.box('cable',on(0,0,.0017),(.151,.107,.0055),.019,R)
    g.box('iron',on(0,0,.009),(.147,.105,.012),.018,R,bev=.003,wear={3:.79,4:.62})
    g.box('door',on(-.024,0,.028),(.081,.096,.035),.014,R,bev=.007)
    g.cyl('gun',on(-.053,0,.048),.011,.11,R@BACK,n=20)
    for s in (-1,1):
        g.cyl('iron',on(-.053,.041*s,.048),.014,.016,R@BACK,n=22,bev=.0016)
        g.cyl('nickel',on(-.053,.056*s,.048),.008,.004,R@BACK,n=16)
        g.cyl('gun',on(-.053,.059*s,.048),.005,.003,R@BACK,n=6)
        g.cyl('black',on(.049,s*.037,.015),.007,.002,R,n=16)
        g.cyl('nickel',on(.049,s*.037,.016),.004,.002,R,n=12)
    # A short boot over the plunger, painted pivot ears, and a spring
    # between sole and tread. Both idle for the entire shot.
    g.turn('gun',on(.026,0,.015),[(-.001,.016),(.007,.016),(.01,.014),(.012,.01),
            (.041,.01),(.042,.012),(.054,.013)],R,n=20)
    spring=[on(.026+.014*cos(.4*j),.014*sin(.4*j),.024+.00045*j) for j in range(85)]
    g.tube('nickel',spring,.00175,7)
    A=R@Y(-.22)
    def top(x,y,z): return on(.002,0,.063)+A@V((x,y,z))
    g.box('rubbed',top(0,0,0),(.133,.089,.014),.013,A,bev=.003,wear={2:.37,3:.93,4:.87})
    g.box('gun',top(0,0,.007),(.115,.074,.005),.009,A)
    face_mark(g,top(.008,.002,.00952),A,.038,.028,'tread',SEED+u.i,n=22)
    for k in range(-(TREADS//2),TREADS//2+1):
        # Raised ridges, milled down in an oval by the operator's shoe.
        x=k*.0114
        d=.0325 if abs(k)==4 else .035
        prof=[]
        for j in range(9):
            y=d*(j/4-1)
            f=min(1,((x-.011)/.05)**2+((y-.002)/.032)**2)
            h=.0012+.0012*f+.00021*sin(3*k+j*4+u.i)
            w=.0026*(.78 if j in (0,8) else 1.)
            prof.append((y,w*2,h*2,.0011))
        g.loft('rubbed',top(x,0,.0098),prof,A@X(-HALF),n=2,
            trim={j:'tread' for j in range(1,7) if -2<=k<=3 and ((k-1.1)/3.4)**2+((j-3.1)/3.51)**2<1.09})
    hex_head(g,on(-.027,-.047,.029),R@BACK,.009,.011,'gun',bright='nickel')
    g.cyl('ebonite',on(-.027,-.064,.029),.0078,.019,R@BACK,n=12)
    g.tube('cable',fair([on(-.027,-.049,.029),on(-.027,-.076,.029),on(-.032,-.093,.026),
             (.351,-.179,.006),(.349,-.243,.0059),(.35,-.372,.006),
             (.313,-.452,.011),(.272,-.478,.021),(.213,-.489,.034),(.175,-.49,.035)]),.006,14)
    g.end()

TRAY_BASE=.197
TIN=(.209,-.154,TRAY_BASE)
PLIERS_C=(.228,-.043,TRAY_BASE+.006)
def tray(u):
    """An improvised drain pan on bent angle, by the foot of the door."""
    g=u.group('Catch_tray')
    g.loft('gun',(.211,-.052,.194),[
        (-.003,.144,.326,.013),(-.001,.148,.33,.014),(.003,.15,.334,.016),
        (.022,.152,.338,.016),(.023,.154,.34,.017),(.025,.154,.34,.017),
        (.026,.151,.337,.016),(.025,.149,.335,.016),(.006,.146,.331,.015),
        (.003,.141,.326,.013)],n=5,trim={4:'nickel',5:'rubbed',8:'smudge'})
    # Triangulated shelf brackets welded to a shallow back flange.
    for y in (-.171,.066):
        g.box('shoe',(.152,y,.168),(.013,.026,.065),.004)
        g.box('rubbed',(.211,y,.189),(.12,.024,.007))
        g.rod('iron',(.152,y,.138),(.258,y,.19),.005,10)
        hex_head(g,(.159,y,.164),SIDE,.008,.007,'gun')
    for j in range(13):
        x=u.rng.uniform(.171,.267); y=u.rng.uniform(-.102,.071)
        size=u.rng.uniform(.002,.007)
        face_mark(g,(x,y,TRAY_BASE+.00004),I3,size*.8,size,'oil',j+40,n=9)
    return g.end()

def carbon(g,p,q,r,j):
    """Copper jacket ending short of the pale broken carbon pencil."""
    T=(V(q)-V(p)).to_track_quat('Z','Y').to_matrix()
    l=(V(q)-V(p)).length
    g.turn('oxide',p,[(0,r*.79),(.0006,r),(.008,r),(.011,r*.951),(.013,r),
            (l-.016,r),(l-.014,r*.95),(l-.012,r),(l-.01,r*.98),(l-.009,r*.84)],T,n=12,
           trim={0:'tin',2:'gun',3:'gun',4:'copper' if j%3 else 'oxide',6:'gun',7:'gun',8:'black'})
    g.turn('black',p,[(l-.011,r*.87),(l-.006,r*.87),(l-.002,r*.71),(l-.001,r*.47),
         (l,r*.32)],T,12,trim={2:'ash',3:'ash'})
    g.cyl('black',p,r*.81,.0007,T,n=12,bev=.00015)

def stubs(u):
    g=u.group('Carbon_tin')
    p=V(TIN)
    # Beaten and rolled tin with a thumb-sized dent, blistered old ochre band
    # and one vertical folded seam. No trade dress.
    turns=48
    def tin_pt(h,r,a):
        pinch=exp(-((a-.55)/.33)**2)*max(0,h/.061)**4
        r+=.00032*sin(5*a)-.0105*pinch
        return p+V((r*cos(a),r*sin(a),h-.0068*pinch))
    levels=[(0,.038),(.001,.041),(.003,.042),(.004,.042),(.005,.0405),(.012,.0405),
            (.013,.041),(.015,.041),(.016,.0405),(.046,.0405),(.047,.041),(.049,.041),
            (.05,.0405),(.059,.0405),(.061,.041),(.061,.039),(.0045,.039)]
    g.join([[tin_pt(h,r,j*2*pi/turns) for j in range(turns)] for h,r in levels],
            'tin',trim={1:'gun',4:'gun',6:'rubbed',8:'faded',10:'rubbed',12:'oxide',15:'gun'})
    g.tube('tin',[tin_pt(.061,.0405,j*2*pi/turns) for j in range(turns+1)],.00165,8,cap=False)
    g.rod('nickel',tin_pt(.004,.0409,5.56),tin_pt(.06,.0409,5.56),.0013,8,0)
    for j,l in enumerate(STUBS):
        # Rest long ends on the rim, short ones against the wall.
        a=(.04,1.22,1.75,3.43,4.09,5.20)[j]
        d=(.016,.022,.009,.022,.012,.018)[j]
        side=(.21,-.18,.27,-.29,.06,-.27)[j]
        v=V((cos(a),sin(a),0))
        bottom=p+(Z(side)@v)*d+V((0,0,.005))
        delta=p+v*.0344+V((0,0,.060))-bottom
        if delta.length>l:
            delta.z=sqrt(l*l-delta.x**2-delta.y**2)
        top=bottom+delta.normalized()*l
        carbon(g,bottom,top,.004 if j%2==0 else .0035,j)
    # The butt is wedged against the tin, the ash tip over the tray lip.
    carbon(g,(.244,-.127,.201),(.295,-.091,.230),.00395,7)
    return g.end()

def pliers(u):
    g=u.group('Linesman')
    c=V(PLIERS_C)
    R=Z(.125)
    def p(x,y,z=0): return c+R@V((x,y,z))
    # Pivoted iron forgings with worn jaws, serrations and wrapped grips.
    for s in (-1,1):
        g.loft('rubbed',p(0,0),[(-.063,.007,.009,.001,-s*.0043,0),
               (-.049,.010,.011,.002,-s*.006,0),(-.042,.01,.011,.002,-s*.008,0),
               (-.033,.009,.01,.002,-s*.011,0),(-.023,.013,.01,.002,-s*.012,0),
               (-.011,.015,.011,.002,-s*.0074,0),(.003,.013,.012,.002,-s*.004,0)],
               R@X(-HALF),3,wear={0:1.,2:.71,4:.59})
        for j in range(6):
            g.rod('gun',p(-s*.0007,-.062+.002*j,-.004),p(-s*.0007,-.062+.002*j,.004),.00049,6,0)
        g.loft('gun',p(0,0),[(.002,.014,.011,.003,s*.004,0),(.014,.012,.01,.003,s*.009,0),
              (.026,.011,.011,.004,s*.012,0),(.048,.01,.01,.004,s*.018,0)],R@X(-HALF),3)
        g.tube('ebonite' if s<0 else 'tape',fair([p(x*s,y,z) for x,y,z in
               [(.014,.034,.0008),(.019,.05,.002),(.023,.079,.003),(.026,.097,.002),
                (.029,.113,.001)]],4),[.0066]+[.0075]*15+[.006],12)
        g.cyl('oxide',p(s*.014,.037,.001),.0077,.003,R@Z(-s*.32)@BACK,n=14)
    g.cyl('gun',c,.014,.012,R,n=26,bev=.001)
    g.cyl('rubbed',p(0,0,.0058),.012,.002,R,n=26)
    g.cyl('nickel',p(0,0,.007),.006,.0015,R,n=16,bev=.0005)
    return g.end()

def rag(u):
    """Mesh from the local cloth bake documented below. No runtime simulation."""
    g=u.group('Crushed_shop_rag')
    nx,ny=RAG_NX,RAG_NY
    for i in range(0,len(RAG_01MM),3):
        x,y,z=RAG_01MM[i:i+3]
        # Take up the collision margin at rest.
        g.v.append((.0001*x,.0001*y,.0001*z-.00335))
        g.w.append(0)
    for j in range(ny):
        for i in range(nx):
            k=i+j*(nx+1)
            mat='selvage' if i in (0,nx-1) or j in (0,ny-1) else 'rag'
            g.faces(mat,[(k,k+1,k+nx+2,k+nx+1)])
    ob=g.end(180)
    ob.modifiers.clear()
    sub=ob.modifiers.new('STAND_Folds','SUBSURF')
    sub.levels=sub.render_levels=1
    skin=ob.modifiers.new('STAND_Cotton','SOLIDIFY')
    skin.thickness=.00145
    skin.offset=0

def maintenance(u):
    """A short oiling job interrupted on the level surface between the jacks.
    Only the spent electrodes are on the sloping bed, against its downhill foot.
    """
    g=u.group('Oilcan')
    # Shallow steel thumb oiler, a folded edge, soldered joint, crimped neck
    # and the little pip of a stop valve at the end of its crooked brass spout.
    base=V((-.05,-.068,CAP_TOP-.00018))
    g.turn('rubbed',base,[(0,.035),(.0009,.0364),(.0027,.0366),(.0038,.0356),
        (.004,.0341),(.007,.0341),(.0085,.0349),(.010,.0345),(.0105,.0342),
        (.018,.0336),(.021,.032),(.025,.029),(.031,.021),(.034,.013),
        (.035,.0096),(.04,.0092)],n=32,wear={1:1.,3:.92,6:.71,10:.55,12:.72},
        trim={1:'tin',4:'gun',7:'tin',13:'gun'})
    def can(z): return base+V((0,0,z))
    g.turn('brass',can(.038),[(0,.010),(.001,.011),(.005,.011),(.006,.0095),
             (.0065,.007),(.009,.006),(.012,.0046)],n=20,trim={1:'nickel',3:'gun'})
    g.turn('brass',can(.05),[(-.002,.0045),(.006,.004),(.011,.0031),(.016,.003)],n=16)
    spout=[can(.064),can(.069),can(.074)+V((.003,.004,0)),
           can(.079)+V((.009,.016,0)),can(.081)+V((.03,.065,0))]
    g.tube('brass',fair(spout,3),[.003-.000105*j for j in range(13)],12)
    vec=(spout[-1]-spout[-2]).normalized()
    g.rod('nickel',spout[-1]-vec*.005,spout[-1]+vec*.001,.00222,12)
    g.rod('oil',spout[-1],spout[-1]+vec*.002,.00165,10)
    g.end(47)

    # A screwdriver lies with its blade and the widest part of the wooden
    # handle on the shelf. Slightly flattened shank under a split brass collar.
    g=u.group('Turnscrew')
    a=Z(-.46)@X(-HALF-.097)
    p=V((.044,-.074,CAP_TOP+.01673))
    def tool(z):return p+a.col[2]*z
    g.turn('beech',p,[(0,.007),(.0014,.011),(.004,.013),(.011,.0148),
        (.019,.015),(.034,.0138),(.047,.0107),(.058,.0091),(.067,.0103),
        (.071,.011),(.073,.0106),(.074,.009),(.080,.0082)],a,16,
        trim={0:'ebonite',2:'oxide',9:'oxide',10:'ebonite'})
    g.turn('brass',p,[(.073,.0084),(.074,.0095),(.075,.00925),(.076,.00872),
           (.085,.00862),(.086,.0079)],a,16,trim={2:'gun',4:'nickel'})
    g.cyl('gun',tool(.086),.005,.002,a,14)
    g.turn('nickel',p,[(.085,.0034),(.094,.0033),(.134,.0033),(.141,.0028)],a,12)
    g.loft('rubbed',p,[(.138,.006,.006,.0025),(.145,.0081,.004,.0014),
        (.156,.0083,.0018,.00056),(.159,.0083,.0013,.00044)],a,2,trim={2:'bright'})
    g.end(48)

    # A disused tobacco tin lid catches the small parts so they cannot roll.
    g=u.group('Lid_and_spares')
    cap=V((.028,.107,CAP_TOP-.00010))
    g.turn('tin',cap,[(0,.032),(.001,.0335),(.002,.034),(.008,.034),
         (.009,.0346),(.010,.0342),(.010,.033),(.002,.0322),(.0013,.031)],
         n=32,trim={2:'faded',3:'gun',5:'nickel',7:'smudge'})
    g.cyl('smudge',cap+V((0,0,.0013)),.0315,.00032,n=20)
    for x,y,r in ((-.012,-.012,.0085),(.013,-.009,.0066)):
        g.turn('nickel',cap+V((x,y,.00143)),[(0,r*.49),(0,r),(.001,r),(.0013,r*.93),
               (.0013,r*.49)],n=14,cap=False,cyclic=True)
    hex_head(g,cap+V((-.009,.011,.0014)),I3,.0075,.0065,'gun',bright='nickel')
    g.cyl('black',cap+V((-.009,.011,.008)),.0032,.0004,n=10)
    ax=Z(.76)@Y(HALF+.094)
    seat=cap+V((.0015,.006,.0058))
    slotted(g,seat,ax,.0045,'brass',n=7)
    g.rod('gun',seat,seat-ax.col[2]*.012,.0024,10)
    g.end()

    g=u.group('Discarded_tips',True)
    for i,(x,y,x1,y1,r) in enumerate(((.072,-.4044,.137,-.40345,.004),
                  (.16,-.4145,.108,-.41145,.0036),(.126,-.424,.067,-.4086,.0038))):
        carbon(g,(x,y,b.TABLE_Z+r*.97),(x1,y1,b.TABLE_Z+r*.97),r,i+1)
    rng=random.Random(375)
    for i in range(18):
        h=.0001+.0013*rng.random()**2
        p=(rng.uniform(.089,.166),rng.gauss(-.419,.010),b.TABLE_Z)
        g.turn('ash' if i%5==1 else 'black',p,[(-.0002,.0014),(.0002,.0016),(h+.0002,.0006)],Z(i),5)
    g.end(40)


def build():
    collection=bpy.data.collections.new('STAND')
    bpy.context.scene.collection.children.link(collection)
    service_map()
    mats=palette()
    for i in MACHINES:
        u=Unit(i,collection,mats)
        footing(u)
        column(u)
        louvers(u)
        hatch(u)
        table(u)
        lock_handle(u)
        trunnion(u)
        jacks(u)
        wheel(u)
        transformer(u)
        service(u)
        cables(u)
        conduit(u)
        pedal(u)
        floor_stains(u)
        if i==0:
            maintenance(u)
            tray(u)
            stubs(u)
            pliers(u)
            rag(u)

# Baked once at 5x, using kit/sim._cloth_sim in floor-local metres. Grid in
# tenths of a millimetre, row-major, first dimension along x. For a new fall:
#   collide against a tray proxy 151 x 338 mm (floor .197, raised lip
#   y=.116, thickness .011, top .221 and x=.286, thickness .010),
#   tin, pliers, x=.159 cabinet plane and base at z=.07
#   v, faces, uv = sim._grid(.205,.204,31,28)
#   for j,(x,y,_) in enumerate(v):
#       a,t=uv[j]
#       v[j]=(.215+.49*x+.012*sin(9*t+2*a)+.24*y,.105-.08*x+.94*y,
#             .31+.035*sin(11*a+1.75*t)+.009*cos(8*t+7*a)-.18*y)
#   cfg=dict(sim.CLOTH['cotton'],bend=.09,friction=16)
#   grid=sim._cloth_sim(v*5,faces,[],colliders,cfg,65,{65},dmin=.0075,quality=11)[65]/5
RAG_NX,RAG_NY=31,28
RAG_01MM=(
    1885,826,2126,1991,820,2195,1896,771,2204,1918,701,2231,1963,706,2216,2006,717,2221,1992,791,2234,2090,805,2187,1968,863,2189,1907,826,2061,1773,852,2104,1860,800,2172,1876,725,2223,1888,744,2172,1884,743,2133,1865,743,2070,1906,667,2123,2015,647,2057,2148,645,2005,2271,642,2074,2376,641,2140,2453,644,2196,2496,651,2236,2518,656,2262,2549,665,2303,2597,673,2373,2653,716,2457,2701,823,2493,2714,925,2433,2756,881,2349,2767,847,2282,2773,833,2240,
    1887,905,2166,1954,870,2257,1903,792,2289,1960,752,2291,2000,742,2292,2001,790,2283,2081,770,2271,2012,852,2230,2002,873,2095,1863,909,2093,1786,864,2196,1852,797,2262,1826,783,2187,1810,754,2157,1811,767,2117,1805,698,2086,1911,720,2066,2028,701,2000,2147,677,2078,2273,688,2138,2381,701,2188,2436,686,2254,2456,665,2294,2468,636,2307,2502,652,2353,2550,685,2426,2610,752,2504,2643,872,2503,2693,862,2393,2771,805,2357,2786,773,2292,2789,760,2254,
    1892,978,2210,1895,914,2301,1951,850,2331,2003,823,2322,2020,805,2354,2072,802,2342,2052,860,2280,2073,898,2171,1955,949,2126,1819,961,2156,1831,893,2266,1772,810,2244,1749,786,2185,1739,774,2150,1739,767,2104,1805,763,2050,1914,762,2002,2046,758,2048,2152,720,2142,2271,711,2211,2373,736,2252,2376,667,2287,2394,648,2318,2412,641,2347,2450,662,2400,2501,711,2474,2560,798,2544,2604,859,2437,2697,784,2415,2760,725,2358,2798,696,2308,2813,689,2276,
    1883,1030,2273,1961,960,2284,2005,912,2334,2038,885,2366,2071,875,2362,2117,875,2326,2117,912,2243,2003,932,2217,1905,1009,2168,1789,989,2231,1756,892,2295,1721,858,2216,1722,848,2160,1744,843,2137,1742,835,2082,1821,832,2031,1945,828,2017,2050,802,2111,2161,769,2200,2292,777,2185,2306,724,2274,2316,676,2320,2333,665,2346,2358,671,2379,2408,720,2415,2449,757,2511,2518,866,2523,2590,776,2455,2677,704,2400,2725,653,2330,2734,668,2267,2741,689,2243,
    1911,1076,2329,1995,1025,2311,2047,978,2339,2078,954,2362,2112,947,2357,2152,948,2307,2071,976,2275,1977,1011,2215,1856,1051,2218,1788,996,2310,1706,938,2264,1692,916,2187,1724,916,2155,1738,910,2128,1750,903,2065,1850,897,2048,1980,885,2054,2111,849,2102,2186,837,2223,2298,790,2257,2239,727,2297,2262,715,2343,2279,702,2369,2318,733,2379,2349,739,2463,2449,805,2446,2554,890,2446,2609,788,2370,2628,672,2335,2691,710,2275,2722,729,2323,2746,736,2306,
    1937,1124,2379,2017,1079,2357,2077,1047,2342,2107,1026,2359,2136,1021,2340,2147,1022,2284,2063,1054,2260,1953,1078,2248,1835,1100,2275,1754,1016,2248,1657,986,2243,1674,981,2175,1689,974,2143,1706,971,2112,1774,968,2089,1880,960,2076,2010,941,2097,2140,905,2146,2256,863,2208,2274,823,2318,2201,780,2325,2212,762,2362,2232,756,2386,2273,774,2427,2341,817,2487,2450,883,2485,2525,871,2365,2539,735,2346,2636,730,2273,2699,795,2275,2727,811,2315,2727,801,2343,
    1955,1194,2377,2033,1150,2362,2089,1119,2362,2118,1098,2350,2145,1094,2324,2108,1090,2277,2026,1084,2322,1920,1114,2303,1814,1071,2339,1721,1075,2276,1643,1054,2234,1663,1051,2176,1687,1043,2154,1723,1036,2138,1798,1033,2115,1909,1022,2109,2035,997,2144,2163,963,2191,2271,920,2253,2241,879,2349,2176,845,2341,2182,826,2372,2212,830,2388,2253,850,2447,2337,903,2494,2442,939,2419,2453,814,2351,2559,778,2267,2668,811,2267,2689,856,2332,2717,888,2313,2727,876,2339,
    1965,1261,2355,2039,1217,2337,2090,1189,2341,2124,1172,2344,2102,1152,2319,2070,1152,2272,2007,1157,2333,1899,1158,2359,1790,1140,2327,1685,1126,2314,1648,1123,2249,1686,1090,2228,1709,1073,2217,1750,1064,2201,1831,1054,2179,1939,1075,2149,2045,1031,2211,2157,975,2265,2277,979,2298,2213,944,2363,2161,915,2349,2159,896,2377,2196,906,2400,2249,932,2462,2352,989,2475,2375,900,2369,2481,859,2277,2605,842,2227,2694,892,2269,2672,934,2329,2697,949,2352,2732,948,2340,
    1970,1268,2284,2048,1286,2320,2093,1252,2305,2121,1234,2300,2107,1208,2277,2048,1222,2265,1982,1227,2323,1881,1197,2300,1773,1214,2322,1673,1195,2311,1689,1188,2244,1706,1146,2260,1732,1129,2256,1778,1111,2250,1862,1098,2230,1977,1075,2212,2101,1066,2180,2207,1017,2234,2268,1042,2329,2189,1001,2332,2151,984,2355,2148,972,2383,2184,983,2424,2251,1015,2483,2334,1005,2389,2456,942,2356,2531,922,2233,2660,905,2209,2708,971,2269,2669,1009,2310,2686,1019,2336,2727,1016,2358,
    1963,1312,2229,2036,1336,2269,2084,1311,2263,2115,1294,2260,2107,1271,2238,2051,1291,2264,1978,1247,2254,1874,1261,2265,1766,1265,2270,1671,1260,2272,1735,1230,2264,1737,1207,2235,1757,1198,2261,1804,1179,2244,1890,1158,2260,2002,1130,2254,2125,1093,2241,2247,1071,2224,2243,1107,2322,2176,1069,2328,2158,1055,2363,2156,1049,2395,2215,1059,2424,2309,1077,2462,2417,1038,2400,2471,980,2278,2586,983,2191,2711,965,2187,2708,1039,2248,2697,1071,2293,2691,1090,2322,2730,1089,2365,
    1930,1375,2218,2009,1344,2202,2060,1327,2195,2088,1342,2211,2122,1330,2202,2067,1292,2195,1975,1296,2201,1869,1295,2203,1764,1294,2205,1672,1293,2208,1711,1249,2201,1749,1266,2202,1772,1248,2215,1827,1244,2227,1914,1221,2238,2025,1196,2241,2143,1167,2236,2259,1136,2247,2180,1119,2299,2168,1127,2363,2206,1112,2379,2179,1126,2409,2252,1136,2421,2361,1126,2408,2460,1079,2331,2511,1024,2210,2649,1041,2203,2763,1033,2201,2772,1054,2289,2766,1098,2298,2762,1114,2331,2732,1166,2367,
    1910,1383,2150,1992,1360,2135,2047,1358,2133,2068,1374,2150,2106,1372,2149,2064,1320,2131,1971,1318,2134,1865,1318,2136,1761,1326,2142,1672,1309,2140,1715,1261,2133,1747,1245,2136,1781,1245,2144,1841,1253,2159,1930,1258,2183,2039,1256,2211,2156,1235,2232,2261,1207,2252,2173,1180,2271,2195,1180,2321,2181,1185,2359,2223,1190,2371,2305,1195,2383,2412,1172,2349,2444,1094,2243,2580,1072,2214,2697,1084,2265,2806,1088,2238,2834,1100,2308,2826,1135,2332,2808,1175,2348,2760,1240,2343,
    1897,1390,2081,1982,1381,2069,2022,1408,2090,2053,1412,2093,2095,1407,2091,2062,1346,2067,1966,1342,2069,1858,1344,2072,1754,1350,2076,1673,1312,2071,1725,1275,2068,1758,1260,2070,1794,1251,2076,1858,1254,2092,1948,1262,2115,2054,1277,2145,2165,1247,2162,2244,1273,2223,2170,1257,2262,2186,1258,2314,2217,1254,2333,2273,1251,2336,2360,1250,2336,2392,1167,2259,2518,1130,2287,2651,1109,2263,2770,1104,2231,2849,1154,2267,2886,1166,2312,2878,1197,2336,2855,1248,2343,2798,1312,2309,
    1895,1399,2011,1968,1438,2031,2015,1458,2043,2042,1442,2033,2089,1437,2030,2057,1371,2003,1957,1364,2003,1847,1369,2008,1741,1362,2008,1677,1302,2000,1737,1276,2000,1771,1259,2000,1810,1251,2006,1876,1254,2022,1967,1261,2045,2072,1273,2074,2181,1288,2103,2172,1288,2206,2229,1311,2256,2255,1265,2265,2266,1300,2279,2326,1298,2277,2409,1264,2257,2483,1178,2238,2588,1188,2314,2718,1170,2289,2825,1178,2239,2828,1224,2313,2869,1241,2275,2904,1260,2282,2899,1319,2312,2840,1382,2263,
    1909,1435,1952,1981,1473,1972,2017,1503,1990,2044,1487,1979,2090,1461,1964,2047,1393,1937,1942,1387,1937,1828,1391,1941,1725,1359,1935,1690,1275,1931,1749,1252,1929,1789,1250,1926,1832,1248,1932,1893,1277,1950,1985,1269,1969,2090,1284,1997,2113,1332,2094,2194,1346,2150,2247,1297,2174,2280,1322,2202,2319,1310,2205,2382,1308,2202,2441,1245,2168,2530,1259,2245,2646,1262,2299,2768,1243,2306,2826,1259,2224,2827,1308,2278,2873,1328,2263,2895,1327,2225,2946,1372,2255,2881,1430,2192,
    1937,1470,1893,1990,1525,1921,2030,1547,1934,2059,1529,1922,2086,1480,1893,2030,1412,1867,1919,1418,1871,1803,1395,1866,1709,1336,1860,1711,1246,1859,1774,1241,1852,1816,1244,1848,1861,1246,1854,1910,1296,1871,1991,1329,1910,2083,1360,1959,2163,1323,2024,2238,1355,2075,2298,1339,2113,2329,1306,2126,2369,1287,2129,2426,1321,2119,2514,1300,2148,2609,1247,2190,2702,1313,2243,2782,1254,2221,2768,1331,2211,2830,1362,2207,2867,1383,2197,2907,1401,2179,2985,1399,2177,2923,1478,2125,
    1969,1511,1836,2024,1558,1861,2053,1590,1875,2083,1563,1858,2047,1509,1832,2004,1428,1792,1899,1375,1803,1777,1377,1787,1699,1295,1783,1746,1216,1785,1808,1220,1774,1849,1228,1767,1892,1249,1772,1951,1291,1793,2029,1334,1831,2121,1319,1890,2208,1344,1949,2283,1324,2004,2343,1309,2039,2381,1286,2052,2425,1296,2054,2492,1299,2057,2567,1250,2089,2637,1322,2143,2747,1358,2177,2741,1254,2143,2809,1314,2135,2867,1340,2132,2882,1373,2114,2934,1371,2106,3006,1412,2092,2955,1506,2047,
    1971,1585,1799,2027,1625,1815,2058,1606,1796,2088,1572,1776,2025,1527,1753,1946,1455,1733,1869,1357,1720,1743,1350,1706,1708,1240,1708,1787,1195,1705,1847,1205,1691,1885,1219,1682,1931,1241,1690,1998,1273,1717,2077,1320,1757,2171,1329,1816,2256,1310,1881,2333,1297,1933,2392,1287,1967,2435,1287,1979,2478,1275,1984,2543,1258,1995,2614,1305,2036,2671,1384,2090,2783,1351,2098,2769,1251,2062,2844,1294,2062,2890,1324,2055,2902,1357,2037,2950,1381,2026,3026,1424,2013,2975,1519,1969,
    1981,1658,1753,2037,1642,1732,2068,1619,1713,2077,1568,1690,2028,1494,1671,1944,1413,1651,1830,1350,1634,1708,1303,1628,1743,1192,1631,1832,1179,1621,1887,1191,1605,1926,1207,1599,1970,1239,1607,2037,1276,1636,2126,1298,1685,2217,1287,1753,2307,1284,1815,2385,1285,1865,2444,1286,1897,2485,1285,1909,2529,1279,1915,2587,1307,1940,2609,1378,1996,2711,1408,2022,2807,1350,2020,2790,1256,1985,2865,1282,1987,2908,1306,1982,2929,1332,1969,2984,1350,1964,3029,1422,1936,2999,1527,1897,
    1995,1664,1666,2044,1647,1645,2065,1617,1624,2064,1554,1602,2006,1474,1582,1898,1413,1567,1772,1360,1556,1713,1240,1550,1791,1154,1553,1876,1163,1536,1926,1178,1519,1964,1192,1516,2009,1229,1527,2082,1263,1563,2172,1258,1624,2268,1267,1689,2359,1277,1751,2437,1279,1801,2492,1296,1831,2530,1302,1843,2567,1318,1856,2584,1372,1896,2628,1436,1946,2708,1365,1958,2816,1357,1944,2807,1266,1913,2880,1265,1917,2918,1288,1912,2950,1299,1908,2996,1334,1895,3010,1419,1867,3026,1526,1831,
    2001,1656,1578,2043,1645,1557,2059,1608,1536,2047,1535,1514,1968,1459,1496,1847,1407,1483,1745,1309,1474,1738,1175,1478,1841,1129,1472,1918,1150,1451,1966,1157,1439,1994,1185,1433,2048,1217,1452,2127,1245,1496,2220,1246,1561,2318,1260,1628,2409,1261,1693,2482,1290,1740,2529,1321,1769,2557,1340,1784,2567,1374,1807,2599,1423,1844,2673,1456,1891,2711,1357,1886,2816,1368,1873,2824,1280,1846,2885,1248,1849,2917,1272,1844,2938,1297,1839,2991,1324,1827,3031,1402,1803,3029,1507,1765,
    2004,1658,1490,2035,1638,1470,2046,1592,1449,2024,1510,1428,1921,1451,1413,1823,1353,1405,1728,1244,1399,1779,1121,1406,1887,1114,1390,1962,1115,1378,1993,1139,1359,2026,1164,1361,2086,1196,1386,2169,1225,1435,2266,1234,1503,2366,1239,1576,2458,1264,1637,2514,1319,1681,2552,1356,1710,2566,1382,1728,2587,1412,1751,2630,1453,1789,2712,1465,1834,2710,1360,1816,2814,1371,1803,2863,1296,1791,2880,1233,1782,2912,1251,1778,2939,1269,1777,2972,1318,1761,3036,1376,1740,3031,1478,1702,
    1988,1642,1409,2018,1628,1388,2025,1572,1366,1992,1483,1347,1907,1389,1343,1813,1282,1339,1722,1170,1336,1829,1095,1329,1931,1103,1311,1995,1084,1306,2031,1092,1306,2059,1130,1301,2122,1170,1329,2212,1195,1385,2314,1223,1452,2416,1226,1527,2485,1298,1582,2536,1356,1626,2578,1383,1651,2591,1405,1669,2622,1424,1694,2661,1475,1731,2747,1470,1775,2707,1373,1748,2810,1360,1734,2820,1272,1741,2875,1255,1715,2897,1229,1714,2928,1240,1714,2974,1278,1703,3031,1342,1679,3030,1442,1641,
    1968,1638,1331,1992,1614,1311,1994,1548,1289,1943,1456,1276,1843,1368,1278,1746,1259,1275,1754,1115,1266,1873,1078,1251,1968,1082,1236,2021,1060,1234,2050,1053,1245,2093,1078,1265,2163,1125,1295,2255,1187,1332,2358,1185,1412,2440,1265,1473,2512,1335,1527,2554,1396,1571,2601,1401,1588,2621,1414,1608,2640,1450,1632,2691,1493,1672,2780,1468,1713,2707,1392,1680,2801,1344,1665,2789,1257,1678,2843,1244,1652,2872,1235,1646,2903,1221,1650,2961,1242,1643,3021,1302,1620,3025,1400,1583,
    1938,1629,1261,1956,1597,1240,1958,1522,1216,1890,1432,1208,1789,1339,1209,1733,1203,1202,1793,1076,1194,1911,1069,1174,1995,1062,1162,2042,1055,1162,2065,1041,1177,2118,1066,1203,2190,1128,1232,2295,1142,1296,2385,1222,1358,2473,1299,1419,2537,1374,1473,2572,1436,1515,2614,1423,1522,2631,1441,1544,2672,1456,1570,2725,1507,1611,2810,1457,1648,2716,1407,1608,2784,1324,1596,2759,1240,1612,2811,1222,1589,2840,1231,1580,2873,1226,1583,2935,1213,1581,3009,1258,1563,3019,1355,1526,
    1900,1619,1195,1905,1572,1183,1918,1496,1145,1831,1414,1142,1771,1288,1135,1736,1146,1131,1832,1051,1119,1939,1064,1096,2011,1046,1089,2046,1037,1093,2079,1038,1109,2143,1061,1139,2233,1106,1180,2321,1183,1241,2409,1270,1306,2506,1338,1364,2563,1416,1416,2596,1472,1456,2624,1444,1455,2640,1462,1477,2683,1487,1507,2761,1512,1548,2835,1435,1582,2730,1409,1534,2718,1303,1562,2732,1217,1544,2783,1198,1522,2808,1214,1514,2839,1230,1517,2903,1212,1515,2993,1213,1508,3020,1307,1471,
    1858,1608,1131,1869,1558,1110,1875,1473,1073,1833,1357,1073,1763,1236,1062,1747,1094,1060,1861,1036,1041,1959,1046,1021,2020,1049,1014,2050,1053,1024,2088,1063,1044,2156,1098,1079,2246,1156,1128,2345,1231,1188,2438,1317,1253,2539,1379,1308,2572,1465,1360,2615,1507,1394,2639,1483,1396,2667,1467,1410,2712,1507,1444,2802,1508,1487,2852,1404,1514,2743,1367,1470,2673,1285,1500,2726,1222,1466,2759,1177,1452,2781,1196,1445,2803,1228,1452,2872,1216,1450,2964,1198,1444,3051,1257,1430,
    1837,1585,1058,1807,1531,1060,1815,1444,1016,1807,1321,995,1784,1184,992,1762,1048,988,1879,1070,968,1966,1092,960,2015,1089,952,2033,1104,977,2083,1113,994,2162,1152,1029,2261,1212,1078,2369,1284,1136,2475,1359,1198,2569,1425,1254,2589,1510,1302,2630,1542,1331,2657,1531,1348,2691,1516,1364,2746,1466,1394,2847,1491,1428,2861,1368,1445,2755,1299,1429,2648,1260,1428,2704,1202,1393,2739,1162,1378,2766,1175,1374,2768,1218,1388,2842,1209,1385,2938,1195,1379,3044,1223,1370,
    1822,1562,982,1790,1502,982,1746,1410,974,1737,1286,952,1724,1151,938,1797,1045,911,1889,1107,898,1964,1129,894,2003,1137,899,2029,1142,916,2085,1166,943,2172,1210,982,2278,1273,1032,2390,1344,1090,2501,1412,1147,2597,1471,1200,2605,1551,1244,2633,1515,1266,2653,1500,1285,2697,1479,1304,2784,1485,1332,2892,1459,1373,2838,1338,1374,2711,1310,1361,2629,1230,1354,2681,1167,1324,2727,1155,1301,2754,1168,1300,2792,1177,1333,2824,1252,1330,2915,1207,1313,3028,1211,1303,
)
