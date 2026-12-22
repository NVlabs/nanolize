"""Sea shelter · 12 March. Static steel in tangent coordinates, +Y outboard.
Sector and float batches have their local origins on the water. Bridge batches
start on their first bearing, local X along the link. Constant beacon flashes and receding
splash marks are material animation. Geometry is in metres.
"""
import random
from math import cos, sin, radians, tau, pi, hypot, atan2
import bpy
from mathutils import Vector
import shared, base

PREFIX = "RING_"
SEED = 120306
VISIBLE_INSIDE = (0,20,40,80,100,120,300,320,340)
NEAR_FLOATS = (226,260)
WALL_NEAR = (225,235,245)
OUTER = base.WALL_R + base.WALL_W/2
INNER = base.WALL_R - base.WALL_W/2
PITCH = radians(10)*OUTER
SLOTS = 40
WALL_LADDERS = {225:3,235:-3,245:-2}
GRATE_GROUPS = {225:((-45.5,2),(-15.4,3),(18.28,1),(39.4,3)),
                235:((-44.9,1),(-16,3),(17.6,2),(42,2)),
                245:((-45.2,2),(-13.12,1),(19.72,2),(39.14,3))}
NEW_GRATES = {225:((3,2),),235:((1,1),(1,2),(3,0)),245:((0,0),(2,0))}
NEW_RAILS = ((235,3),(225,3),(235,0),(235,2),(245,1),(245,3))
SCUM = {225:(17,31,44),235:(-39,-28,15),245:(-35,-14)}
HOLES = ((1.9,.81),(4.00,1.055),(6.10,1.30))  # centre Z & diameter
BOARDS = (5,35,55,85,105,145,175,205,225,235,245,285)
NEW_COLLARS = {225:((1,36),),235:((2,7),(2,8),(1,31)),245:((2,29),)}
HULL_X, HULL_Y, HULL_H = base.HULL_SIZE
HALF = HULL_X/2
R = base.RING_R
D = base.RING_DECK
U = base.BRIDGE_Z
B = base.BRIDGE_W/2
STAIRS = (0,20,40,80,100,120,200,226,260,320)
SKINS = STAIRS+(340,)
DARK_BULBS = ((40,2),(160,0),(226,1),(300,0))
SUPPORTS = {40:(.32,.68),200:(.52,),226:(.25,.78),'E':(1/3,2/3)}
SIDES=(-1,1)
ZERO=(0,0,0)

# Counts tied to a location list so maintenance can move as a unit.
MARKER_BAYS=(.14,.49,.86)
PERIOD_SECONDS=15
SCUPPERS={az:((-29,22) if az in (20,40,100,200,226,260) else (8,)) for az in STAIRS}
WORN_JOINTS=(1,5,8)
SCAFFOLDS=(200,226)
STAINED_IDS=(205,235,245)
LENS_RADIUS=.175
LENS_POWER=60.
MARKER_POWER=2.

def painted(key, colour, metal=.24, rough=.42):
    m=bpy.data.materials.new(PREFIX+key)
    m.use_nodes=True
    m.diffuse_color=shared.linear(colour)
    m.metallic=metal
    m.roughness=rough
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    return m

def signal(key,k,level,flash=False):
    # Shared lens material keeps every beacon on one clock.
    m=painted('EMIT_'+key,'#889295',.04,.23)
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    temp=nt.nodes.new('ShaderNodeBlackbody')
    temp.location=(-350,-310)
    temp.inputs[0].default_value=k
    nt.links.new(temp.outputs[0],p.inputs['Emission Color'])
    power=p.inputs['Emission Strength']
    power.default_value=level
    m.cycles.emission_sampling='NONE'
    if flash:
        for a,b in base.MORSE_FRAMES:
            for f,v in ((a,level),(b,0.)):
                power.default_value=v
                power.keyframe_insert('default_value',frame=f)
        power.default_value=level
        power.keyframe_insert('default_value',frame=base.MORSE_FRAMES[0][0]+PERIOD_SECONDS*base.FPS)
        act=nt.animation_data.action
        act.name=PREFIX+'U • 15 seconds'
        for fc in act.fcurves:
            for kp in fc.keyframe_points: kp.interpolation='CONSTANT'
            fc.modifiers.new('CYCLES')
    return m

def mottling(mat,low,high,scales,wet=None,concrete=False,water=False,apron=False):
    """World-space so adjacent castings don't share the same drips.

    Calculate signed distance from rims on the developed cylindrical surface.
    Carry mineral traces down below the open holes. Spray and rain compete at
    the toe, depending on elevation. All lengths here are metres.
    """
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    nodes=nt.nodes
    wire=nt.links.new
    geo=nodes.new('ShaderNodeNewGeometry')
    xyz=nodes.new('ShaderNodeSeparateXYZ')
    wire(geo.outputs['Position'],xyz.inputs[0])
    z=xyz.outputs[2]
    def feed(sock,x):
        if isinstance(x,str):sock.default_value=shared.linear(x)
        elif isinstance(x,(tuple,float,int)):sock.default_value=x
        else:wire(x,sock)
    def mathfn(op,a,b=0,c=0,clamp=False):
        o=nodes.new('ShaderNodeMath')
        o.operation=op
        o.use_clamp=clamp
        for i,k in enumerate((a,b,c)):feed(o.inputs[i],k)
        return o.outputs[0]
    def mul(a,b):return mathfn('MULTIPLY',a,b)
    def add(a,b):return mathfn('ADD',a,b)
    def sub(a,b):return mathfn('SUBTRACT',a,b)
    def absolute(a):return mathfn('ABSOLUTE',a)
    def ramp(a,b,c=0,clip=False):return mathfn('MULTIPLY_ADD',a,b,c,clamp=clip)
    def noise(scale,detail=4,rough=.54):
        o=nodes.new('ShaderNodeTexNoise')
        o.inputs['Detail'].default_value=detail
        o.inputs['Roughness'].default_value=rough
        pos=geo.outputs['Position']
        if isinstance(scale,tuple):
            mapping=nodes.new('ShaderNodeVectorMath')
            mapping.operation='MULTIPLY'
            wire(pos,mapping.inputs[0])
            mapping.inputs[1].default_value=scale
            pos=mapping.outputs[0]
            scale=1.
        wire(pos,o.inputs['Vector'])
        o.inputs['Scale'].default_value=scale
        return o.outputs[0]
    def colour(f,a,b):
        o=nodes.new('ShaderNodeMixRGB')
        for i,v in enumerate((f,a,b)):feed(o.inputs[i],v)
        return o.outputs[0]
    grain=noise(scales[1],2,.62)
    cloud=noise(scales[0],5,.65)
    m=ramp(add(mul(cloud,.67),mul(grain,.33)),3.9,-1.45,True)
    rough=ramp(m,.34,mat.roughness-.17,True)
    tint=colour(m,low,high)
    bump=nodes.new('ShaderNodeBump')
    wire(grain,bump.inputs['Height'])
    bump.inputs['Strength'].default_value=.48
    bump.inputs['Distance'].default_value=.065 if concrete else .026
    if water or concrete:
        # High water mark cut through by ragged limestone flakes.
        # Three lengths of growth. The darker wet patches extend further
        # up the splash face than the rough broken shell line.
        reach=noise((.087,.089,.113),3,.53)
        tuft=noise((.55,.55,.41),4,.57)
        drift=add(ramp(reach,3.45,-1.725),ramp(tuft,1.6,-.80))
        z1=add(add(z,drift),ramp(grain,1.56,-.78))
        tide=ramp(z1,-4.,6.28,True)
        crust=ramp(absolute(sub(z1,1.22)),-4.7,1.69,True)
        kelp=colour(ramp(add(tuft,grain),3.7,-3.18,True),'#182426','#605838')
        tint=colour(tide,tint,kelp)
        crust=mul(crust,ramp(add(tuft,grain),4.85,-4.32,True))
        tint=colour(crust,tint,'#D2C5A5')
        rough=add(mul(rough,ramp(tide,-.52,1)),mul(crust,.33))
    if concrete:
        co=nodes.new('ShaderNodeTexCoord')
        loc=nodes.new('ShaderNodeSeparateXYZ')
        wire(co.outputs['Object'],loc.inputs[0])
        across=mul(mathfn('ARCTAN2',loc.outputs[0],add(loc.outputs[1],base.WALL_R)),OUTER)
        step=(PITCH-2.65)/SLOTS
        # The pour changes every four holes. Pigment variation follows the shutter.
        pour=mathfn('FLOOR',mul(across,.25/step))
        rand=nodes.new('ShaderNodeObjectInfo').outputs['Random']
        factor=mathfn('FRACT',mul(mathfn('SINE',add(pour,mul(rand,13.113))),96.42))
        tint=colour(mul(rand,.16),tint,'#2D3737')
        tint=colour(ramp(factor,.56,-.01,True),tint,'#1F2C30')
        tint=colour(ramp(factor,-.73,.175,True),tint,'#A79D88')
        ux=mul(sub(mathfn('FRACT',mul(across,1./step)),.5),step)
        uy=mul(sub(mathfn('FRACT',mul(sub(z,.85),1./2.1)),.5),2.1)
        radius=ramp(sub(z,uy),.245/4.2,.405-1.9*.245/4.2)
        dist=sub(mathfn('SQRT',add(mul(ux,ux),mul(uy,uy))),radius)
        top=ramp(z,-3.,21.72,True)
        streak=noise((3.8,3.8,.38),3,.63)
        # Salt picked out by the return flow. Clearer at a few openings,
        # lost entirely in a wet sheet under others. Keep the lip dark on top.
        runoff=noise((.64,.64,.13),5,.55)
        deposit=ramp(add(mul(cloud,.53),mul(runoff,.47)),7.1,-3.03,True)
        flecks=add(mul(streak,.56),mul(grain,.44))
        white=ramp(sub(flecks,.447),5.,0,True)
        edge=ramp(sub(dist,mul(sub(grain,.5),.55)),-5.2,1.05,True)
        vertical=ramp(sub(absolute(ux),radius),-3.7,.39,True)
        drawn=mul(ramp(uy,-3.,-.38,True),mul(vertical,ramp(streak,6.,-2.84,True)))
        drawn=mul(mul(drawn,ramp(cloud,4.,-1.59,True)),ramp(uy,4.1,4.37,True))
        worn=mul(top,mathfn('MAXIMUM',edge,drawn))
        tint=colour(ramp(streak,2.8,-1.53,True),tint,'#393630')
        crinkle=mul(noise((6.49,6.49,.388),4),drawn)
        tint=colour(ramp(crinkle,1.13,-.22,True),tint,'#988263')
        tint=colour(mul(mul(worn,white),deposit),tint,'#DAD1BB')
        # Long wet fans below the lower holes and the ties. The flow is
        # confined between pour seams, from the lip to the wrack.
        fan=ramp(sub(absolute(ux),radius),-2.7,.62,True)
        track=ramp(add(add(streak,runoff),mul(fan,.19)),3.36,-3.25,True)
        wash=mul(track,ramp(sub(z1,mul(runoff,2.1)),-.42,1.45,True))
        taper=mul(ramp(uy,-2.,-.25,True),ramp(uy,3.3,3.5,True))
        wash=mathfn('MAXIMUM',wash,mul(taper,mul(fan,track)))
        tint=colour(mul(wash,.76),tint,'#243339')
        rough=mul(rough,ramp(wash,-.59,.98))
        # Leaching follows the fasteners and cap plate joints, not the grain.
        halfbay=mul(absolute(sub(mathfn('FRACT',mul(across,.25/step)),.5)),4*step)
        seam=sub(2*step,halfbay)
        wetedge=ramp(sub(seam,mul(runoff,1.69)),-1.65,.38,True)
        stain=ramp(add(mul(runoff,.69),mul(streak,.31)),5.8,-2.75,True)
        tint=colour(mul(wetedge,.65),tint,'#212728')
        tint=colour(mul(mul(stain,wetedge),ramp(z,.24,-.16,True)),tint,'#A45426')
        # Bands of salt bloom rather than a continuous stripe.
        splash=mul(ramp(z1,-.75,2.23,True),ramp(z,1.8,-.92,True))
        tint=colour(mul(splash,mul(deposit,ramp(add(grain,tuft),4.4,-4.24,True))),tint,'#BBAF94')
        # Surface film left on the wall by the two local breakers. Heights
        # advance in a fraction of a second and drain more slowly in streaks.
        # Fixed impact sites share the LIFE reference timings. Independent
        # keys mean the ring also works alone, and on the farm.
        film=0.
        for az,x,start,height,width in ((235,-10.,17,5.4,7.2),(245,-24.,-13,4.8,6.1)):
            v=nodes.new('ShaderNodeValue')
            v.label='Run-up %d'%az
            peak=v.outputs[0]
            for f,h in ((0,.13),(5,.32),(14,.83),(21,1.),(31,.92),
                        (48,.66),(80,.36),(117,.22),(156,.13)):
                peak.default_value=height*h
                peak.keyframe_insert('default_value',frame=start+f)
            # Along the face, centred on the spray fan, no other sectors.
            target=base.polar(az,OUTER,0,x)
            planar=nodes.new('ShaderNodeCombineXYZ')
            for i in (0,1):wire(xyz.outputs[i],planar.inputs[i])
            dist2=nodes.new('ShaderNodeVectorMath')
            dist2.operation='DISTANCE'
            wire(planar.outputs[0],dist2.inputs[0])
            dist2.inputs[1].default_value=target
            crest=ramp(dist2.outputs['Value'],-.76/width,1.27,True)
            film=add(film,mul(peak,crest))
        action=nt.animation_data.action
        action.name=PREFIX+'Wave run-up on concrete'
        for fc in action.fcurves:
            for k in fc.keyframe_points:
                k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
            fc.modifiers.new('CYCLES')
        front=sub(film,add(z1,ramp(streak,2.8,-1.4)))
        sheet=mul(ramp(front,2.36,.23,True),ramp(z,1.68,-1.24,True))
        rough=add(mul(rough,sub(1,sheet)),mul(sheet,.21))
        tint=colour(mul(sheet,.62),tint,'#1B2C30')
    if wet:
        # Scattered sheen, smooth where a shallow film has collected.
        puddle=noise(wet,4,.52)
        norm=nodes.new('ShaderNodeSeparateXYZ')
        wire(geo.outputs['Normal'],norm.inputs[0])
        if apron:
            # Rolled steel, 4 x 14 m plates. A slight cup carries water
            # between the welds. Alternate courses break joint.
            loc=nodes.new('ShaderNodeSeparateXYZ')
            wire(nodes.new('ShaderNodeTexCoord').outputs['Object'],loc.inputs[0])
            cy=mul(loc.outputs[1],.25)
            cx=add(mul(loc.outputs[0],1/14),mul(mathfn('FLOOR',cy),.5))
            dx=mul(absolute(sub(mathfn('FRACT',cx),.5)),2.)
            dy=mul(absolute(sub(mathfn('FRACT',cy),.5)),2.)
            seam=mathfn('MAXIMUM',ramp(dx,58.,-56.99,True),ramp(dy,23.,-22.,True))
            cell=add(mathfn('FLOOR',cx),mul(mathfn('FLOOR',cy),37.51))
            amt=mathfn('FRACT',mul(mathfn('SINE',cell),336.7))
            # A broad sheen extending across the courses, interrupted by
            # the weld crowns. Small coherent pools, no stamped tiles.
            ripple=noise((.59,.47,.23),3,.57)
            pools=add(add(mul(puddle,.69),mul(ripple,.31)),mul(amt,.032))
            pools=sub(pools,mul(add(mul(dx,dx),mul(dy,dy)),.044))
            # Older, dished plates on the west return hold a deeper film.
            film=ramp(pools,12.8,-6.52,True) if apron=='west' else ramp(pools,11.,-5.87,True)
            tint=colour(mul(amt,.28),tint,'#182937')
            tint=colour(mul(seam,.8),tint,'#131F26')
            rough=ramp(add(m,amt),.185,.326,True)
        else:
            film=mul(ramp(puddle,8.8,-4.25,True),ramp(norm.outputs[2],2.,-.99,True))
        tint=colour(mul(film,.64),tint,'#13252C')
        rough=add(mul(rough,sub(1.,film)),mul(film,.121 if apron=='west' else .16))
        wire(ramp(film,-.50,.54),bump.inputs['Strength'])
        p.inputs['Specular IOR Level'].default_value=.29 if apron else .28
    wire(bump.outputs[0],p.inputs['Normal'])
    wire(tint,p.inputs['Base Color'])
    wire(rough,p.inputs['Roughness'])
    # Spread long graphs toward the left for the following material session.
    out=nodes.get("Material Output")
    depths={}
    def span(node,d):
        if depths.get(node,-1)>=d:return
        depths[node]=d
        for input_ in node.inputs:
            for link in input_.links:span(link.from_node,d+1)
    span(out,0)
    y={}
    for node,k in depths.items():
        node.location=(300-252*k,y.get(k,0))
        y[k]=node.location.y-((635 if node.type in ('TEX_NOISE','BSDF_PRINCIPLED') else 345))

def saltwater(m):
    mottling(m['throat'],'#344247','#A8A28E',(.54,4.01),water=True)
    mottling(m['wall'],'#505D5E','#8E9490',(.34,5.15),concrete=True)
    # A less reflective walkway keeps the back web legible against the basin.
    mottling(m['road'],'#2E3C42','#596265',(.51,5.2))
    m['road'].node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.18
    mottling(m['deck'],'#21303D','#73828A',(.21,2.36),wet=(.164,.325,.32))
    mottling(m['apron'],'#17242C','#62737D',(.124,2.97),wet=(.078,.094,.23),apron=True)
    mottling(m['west'],'#192633','#667681',(.105,2.68),wet=(.089,.132,.23),apron='west')
    m['undercoat'].node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.16
    mottling(m['cap'],'#3A464A','#929187',(.26,3.61),wet=(.15,.57,.26))
    mottling(m['cladding'],'#6B787B','#BFC1B4',((.53,.53,.22),3.44),water=True)
    mottling(m['boot'],'#131B23','#495357',(.33,5.4),water=True)
    mottling(m['upper'],'#899391','#D0CCBD',((1.1,1.1,.29),3.4),water=True)
    mottling(m['bleed'],'#5C4740','#965B35',((2.7,2.7,.74),3.81))
    mottling(m['salt'],'#514734','#B7B593',(.61,7.5))
    mottling(m['steel'],'#232C37','#596265',(.31,4.92))
    mottling(m['ochre'],'#72421F','#DDB355',(.89,6.75))
    mottling(m['yellow'],'#AE771B',shared.MARIGOLD,((2.,2.,.25),5.4))
    mottling(m['leak'],'#141D1D','#394337',((4.,4.,.97),3.3))
    mottling(m['grout'],'#525957','#ADA993',((1.3,1.3,.83),4.02))
    return m

def finishes():
    return saltwater(dict(ink=shared.material('ink',PREFIX), steel=shared.material('graphite',PREFIX),
        tin=shared.material('alloy',PREFIX), yellow=shared.material('yellow',PREFIX),
        ivory=shared.material('ivory',PREFIX), rubber=shared.material('rubber',PREFIX),
        beacon=signal('Marine white',shared.LAMP_K['navigation'],LENS_POWER,True),
        lamp=signal('Footlights',shared.LAMP_K['deck'],MARKER_POWER),
        cladding=painted('Salt blasted enamel','#879193'),
        orange=painted('Rescue orange','#BA562D',.05,.51),
        bleed=painted('Ferrous leachate','#735444',.05,.62),
        upper=painted('Faded topside paint','#ACB5B3',.08,.35),
        pipe=painted('Fire main','#814339',.16,.49),
        wrack=painted('Wrack','#58522D',.04,.81),
        cap=painted('Wave coping','#636866',.05,.55),
        wall=painted('Breakwater face','#626C70',.08,.61),
        throat=painted('Damp bore','#5E6766',.05,.5),
        leak=painted('Run back','#242B26',.08,.34),
        grout=painted('Grout repairs','#BCB39F',.05,.65),
        fill=painted('Sea chest','#252E34',.06,.5),
        salt=painted('Scale','#A29B84',.03,.72),
        road=painted('Non-skid mesh','#344149',.09,.635),
        west=painted('Older plate course','#46515B',.17,.53),
        undercoat=painted('Rough barrier coat','#222D33',.025,.68),
        tread=painted('Chalked nosing',shared.SALT_IVORY,.016,.58),
        apron=painted('Dished steel plates','#47575F',.19,.52),
        deck=painted('Wet chequer','#4E5C64',.32,.36),
        boot=painted('Ballast black','#232F35',.14,.42),
        alloy=painted('Zinc','#75888D',.67,.34),
        oxide=painted('Wash','#854B2D',.05,.6),
        ochre=painted('Faded safety','#C09241',.18,.44)))

class Batch:
    """One solid assembly per mesh, material slots only as used."""
    def __init__(self, ctx):
        self.col,self.mat=ctx
        self.v,self.f,self.mi,self.smooth=[],[],[],[]
        self.slots={}
    def verts(self,pts):
        i=len(self.v)
        self.v.extend(pts)
        return list(range(i,len(self.v)))
    def face(self,m,ids,s=False):
        self.f.append(tuple(ids))
        self.mi.append(self.slots.setdefault(m,len(self.slots)))
        self.smooth.append(s)
    def poly(self,m,pts): self.face(m,self.verts(pts))
    def box(self,m,c,size):
        x,y,z=c
        a,b,h=(v/2 for v in size)
        i=len(self.v)
        self.v.extend((x+s*a,y+t*b,z+u*h) for s,t,u in shared._SIGNS)
        for q in shared._BOX_FACES:
            self.face(m,[i+j for j in q])
    def rolled(self,m,c,size,edge=.043):
        # Welded long stock with radiused returns, local X along the run.
        x,y,z=c
        L,w,h=(u/2 for u in size)
        r=min(w*.85,h*.85,edge)
        profile=[]
        for k,(s,t) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for j in range(3):
                a=k*pi/2+j*pi/4
                profile.append((y+s*(w-r)+r*cos(a),z+t*(h-r)+r*sin(a)))
        u=self.verts([(x-L,v,H) for v,H in profile])
        v=self.verts([(x+L,v,H) for v,H in profile])
        self.face(m,reversed(u))
        self.band(m,u,v)
        self.face(m,v)
    def band(self,m,p,q,s=False):
        for i in range(len(p)): self.face(m,[p[i-1],p[i],q[i],q[i-1]],s)
    def tube(self,m,x,y,levels,n=16):
        # Concentric turns, (Z, radius, surface to next turn)
        ring=[(cos(tau*j/n),sin(tau*j/n)) for j in range(n)]
        for i,t in enumerate(levels):
            z,r=t[:2]
            q=self.verts([(x+r*u,y+r*v,z) for u,v in ring])
            if not i:self.face(m,reversed(q))
            else:self.band(paint,p,q,sm and z!=last)
            p=q
            last=z
            sm=True if len(t)<4 else t[3]
            paint=t[2] if len(t)>2 else m
        self.face(m,p)
    def cyl(self,m,x,y,z,r,h,n=12):
        self.tube(m,x,y,[(z-h/2,r),(z+h/2,r)],n)
    def bar(self,m,a,b,w,h=None,n=4):
        a=Vector(a);b=Vector(b)
        d=(b-a).normalized()
        u=Vector((-d.y,d.x,0.)).normalized() if abs(d.z)<.999999 else Vector((1.,0.,0.))
        v=d.cross(u)
        u*=w*.5
        v*=(w if h is None else h)*.5
        pts=[-u-v,u-v,u+v,-u+v] if n==4 else [u*cos(i*tau/n)+v*sin(i*tau/n) for i in range(n)]
        p=self.verts([a+t for t in pts])
        q=self.verts([b+t for t in pts])
        self.face(m,reversed(p))
        self.face(m,q)
        self.band(m,p,q,n>4)
    def save(self,label,loc=ZERO,yaw=0.,arc=False):
        if arc:
            R0=base.WALL_R
            self.v=[((R0+y)*sin(x/OUTER),(R0+y)*cos(x/OUTER)-R0,z) for x,y,z in self.v]
        me=bpy.data.meshes.new(PREFIX+label)
        me.from_pydata(self.v,[],self.f)
        for key in self.slots:me.materials.append(self.mat[key])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        o=bpy.data.objects.new(me.name,me)
        self.col.objects.link(o)
        o.location=loc
        o.rotation_euler.z=yaw
        return o

# Block lettering. 100 mm draft numerals use the same cutter as the metre boards.
GLYPHS={
 '0':[(.20,.06),(.105,.15),(.08,.33),(.08,.69),(.11,.85),(.216,.94),(.455,.94),(.55,.85),(.58,.70),(.58,.30),(.55,.15),(.46,.06),(.18,.06)],
 '1':[(.14,.75),(.37,.94),(.37,0)],
 '2':[(.06,.74),(.09,.85),(.20,.94),(.45,.94),(.555,.85),(.575,.72),(.54,.61),(.08,.14),(.08,.06),(.65,.06)],
 '3':[(.06,.94),(.555,.94),(.55,.85),(.312,.57),(.44,.57),(.56,.47),(.58,.25),(.54,.14),(.45,.06),(.18,.06),(.069,.16),(.058,.23)],
 '4':[(.40,.97),(.06,.36),(.06,.30),(.675,.30),None,(.49,.62),(.49,0)],
 '5':[(.59,.94),(.13,.94),(.10,.53),(.245,.596),(.455,.596),(.56,.493),(.58,.242),(.552,.16),(.445,.06),(.205,.06),(.085,.15),(.07,.22)],
 '6':[(.53,.97),(.133,.47),(.08,.33),(.09,.17),(.20,.06),(.445,.06),(.556,.16),(.576,.32),(.555,.435),(.46,.537),(.24,.537),(.128,.47)],
 '7':[(.04,.87),(.04,.94),(.58,.94),(.58,.87),(.2,.025)],
 '8':[(.24,.532),(.115,.64),(.10,.8),(.20,.94),(.46,.94),(.56,.80),(.55,.645),(.41,.535),(.24,.535),(.084,.41),(.077,.183),(.20,.06),(.46,.06),(.58,.18),(.57,.41),(.407,.535)],
 '9':[(.11,.04),(.49,.52),(.57,.65),(.57,.83),(.45,.94),(.211,.94),(.10,.84),(.08,.64),(.185,.505),(.403,.505),(.54,.59)]}

def stencil(b,m,label,x,y,z,height):
    """Mitered strokes facing the sea (+Y). Vertical datum at digit bottom."""
    for i,char in enumerate(label):
        x0=x+((len(label)-1)*.5-i)*.808*height+.33*height
        strokes=[[]]
        for v in GLYPHS[char]:
            if v is None: strokes.append([])
            else: strokes[-1].append(Vector(v))
        for points in strokes:
            pairs=[]
            for j,v in enumerate(points):
                a=(v-points[j-1]).normalized() if j else (points[1]-v).normalized()
                c=(points[j+1]-v).normalized() if j+1<len(points) else a
                offset=(a+c)*(.064/max(.25,1+a.dot(c)))
                normal=Vector((-offset.y,offset.x))
                pairs.append(b.verts([(x0-u*height,y,z+w*height) for u,w in (v+normal,v-normal)]))
            for u,v in zip(pairs,pairs[1:]):b.face(m,[u[0],u[1],v[1],v[0]])

def nameboard(b,az):
    x={225:-20,235:32,245:15}.get(az,(-1)**(az//10)*41.5)
    y=base.WALL_W/2-.87
    z=base.WALL_TOP+.36
    for s in SIDES:
        b.box('steel',(x+s*1.08,y-.092,z+.47),(.106,.115,1.68))
        b.bar('steel',(x+s*1.08,y-1.17,z-.35),(x+s*1.08,y-.10,z+.69),.076)
        b.box('alloy',(x+s*1.08,y-.092,z-.33),(.28,.28,.09))
    b.rolled('ink',(x,y,z+.5),(2.97,.12,1.46))
    b.box('yellow',(x,y+.065,z+.5),(2.873,.015,1.365))
    stencil(b,'ink','%03d'%az,x,y+.081,z,1.)
    for s in SIDES:
        for t in SIDES:
            b.cyl('tin',x+s*1.322,y+.073,z+.5+t*.581,.031,.069,6)
    if az in STAINED_IDS:
        for xi,L in [(-1.3,1.23),(-1.22,.71),(.63,.33),(1.29,.68)]:
            b.poly('oxide',[(x+xi+u,y+.077,z+1.16-w*L) for u,w in
                            ((-.073,0),(.082,0),(.054,.55),(.025,1),(-.029,.88))])

def draft(b,x,y):
    """Decimetres from bottom at -20. Shift onto a welded tangent flat."""
    b.box('steel',(x,y+8.02,1.45),(.78,.105,3.35))
    for j in range(16):
        z=.2*j
        col='ivory' if z>=.6 else 'salt'
        b.poly(col,[(x+dx,y+8.079,z+dz) for dx,dz in ((-.33,0),(-.33,.09),(.025 if j%5==0 else -.15,.09),(.025 if j%5==0 else -.15,0))])
        stencil(b,col,str(round((z+HULL_H-D)*10)),x+.176,y+8.079,z,.10)

def stains(b,x,y,z,width,height,seed):
    rng=random.Random(SEED+seed)
    for k in range(8):
        w=width*rng.uniform(.038,.21)
        u=x+rng.uniform(-.34,.34)*width
        h=height*(.95 if not k else rng.uniform(.18,.98))
        v=rng.uniform(-.1,.1)*width
        pts=[(-w,0),(-w*.62,.18),(-w*.3,.56),(.0,1.),(.12*w,.78),(.6*w,.37),(1.13*w,0)]
        b.poly('oxide' if k%3 else 'ochre',[(u+dx+dv*v,y+.002*k,z-dv*h) for dx,dv in pts])

def saddle(b,x,y):
    """Temporary working platform on a side-mounted bracket."""
    b.box('alloy',(x,y,4.5),(5.4,1.7,.16))
    for s in SIDES:
        b.bar('steel',(x+2.48*s,y-1.45,2.6),(x+2.48*s,y+.75,4.45),.15)
        b.box('ochre',(x,y+.81,5.24+s*.29),(5.39,.07,.064))
        b.box('steel',(x+s*2.65,y,5.55),(.08,1.69,.071))
    for i in range(5):
        b.box('steel',(x+(i-2)*1.32,y+.81,5.05),(.08,.09,1.34))

def access_stairs(b,x,y):
    """Two half-flights to a column landing, then a ladder to the deck lip."""
    yy=y+9.
    for i in range(3):
        u=x+(-4.5 if i!=1 else 4.5)
        b.box('cladding',(u,yy,1.35+2.99*i),(2.06,2.7,.24))
        b.box('yellow',(u,yy+1.35,1.53+2.99*i),(2.11,.078,.22))
        for s in SIDES:
            b.bar('steel',(u+s*.66,yy-3.8,-.58+2.99*i),(u+s*.66,yy+1.27,1.31+2.99*i),.17)
    for i in (0,1):
        z=1.47+i*2.99
        s=(-1)**i
        v=yy-.6*s
        low=x-3.48*s
        high=x+3.48*s
        for j in range(16):
            a=(j+.5)/16
            b.box('upper',(low+(high-low)*a,v,z+2.99*a),(.437,1.19,.081))
        for t in SIDES:
            w=v+t*.58
            b.bar('yellow' if t==1 else 'ochre',(low,w,z-.17),(high,w,z+2.82),.11,.27)
            for h in (.6,1.1):
                b.bar('yellow' if h>1 else 'ochre',(low,w,z+h),(high,w,z+2.99+h),.069)
            for j in range(5):
                a=j*.25
                b.box('yellow',(low+(high-low)*a,w,z+2.99*a+.45),(.07,.07,1.32))
    # Narrow end ladder to the upper service gantry, inside deck overhang.
    for s in SIDES:
        b.box('ochre',(x-4.5+s*.44,yy+.86,8.4),(.085,.085,2.1))
    for i in range(6):
        b.box('steel',(x-4.5,yy+.86,7.58+.29*i),(.91,.09,.056))

def salt_belt(b,az,x,y):
    """Layered old boot paint and detached crust, following actual facets."""
    rng=random.Random(SEED+az*17+x)
    n=40 if az in NEAR_FLOATS else 20
    if n==20:
        b.cyl('salt',x,y,.96,8.056,.32,n)
        return
    # Upper edges fracture and recede around the smooth radius at the stair.
    for k,(h,H,m) in enumerate(((.75,.43,'wrack'),(.82,.34,'salt'),(.95,.167,'cladding'))):
        old=None
        for i in range(n*5+1):
            a=i*(tau/n/5)
            radius=8.*cos(pi/n)/cos((i%5-2.5)*tau/n/5)+.04+k*.025+rng.uniform(-.02,.023)
            mean=h+.052*sin(7*a+.45)+.039*sin(13*a)+rng.uniform(-.063,.067)
            dh=H*(.62+.28*sin(12*a)+rng.uniform(-.17,.25))
            q=b.verts([(x+radius*cos(a),y+radius*sin(a),mean+f*dh) for f in SIDES])
            if old:b.face(m,[old[0],q[0],q[1],old[1]])
            old=q
    # Locally heavier at the gussets. Dark voids sit between crust islands.
    for nodule in range(9):
        a=rng.uniform(.14,pi-.1)
        x1=x+8.02*cos(a)
        y1=y+8.02*sin(a)
        for j in range(rng.randint(3,8)):
            t=rng.uniform(-.51,.51)
            r=rng.uniform(.06,.18)
            b.cyl('salt' if rng.random()<.5 else 'wrack',x1-t*sin(a),y1+t*cos(a),rng.uniform(.69,1.17),r,1.37*r,5)

def stair_return(b,x,y):
    # The ladder disappears through a sealed square access trunk in the overhang.
    w=y+9.86
    b.box('steel',(x-4.5,w,7.70),(1.86,1.72,.28))
    b.box('ink',(x-4.5,w,7.55),(1.36,1.32,.06))
    for sign in SIDES:
        u=x+sign*4.5
        h=4.47 if sign>0 else 1.48
        rail(b,(u-sign*.99,y+10.22,h),(u+sign*.99,y+10.22,h),.985,'ochre',1.16,.063,.097)
        rail(b,(u+sign*.99,y+10.22,h),(u+sign*.99,y+7.73,h),.985,'ochre',1.11,.063,.097)
        b.bar('steel',(u+.77*sign,y+7.3,h+.003),(u+.77*sign,y+7.3,7.99),.121)
        b.bar('alloy',(u-.96*sign,y+10.23,h-.15),(u+.98*sign,y+10.23,h-.15),.11)
    hanging(b,'rubber',(x-5.25,y+10.23,7.48),(x-4.49,y+10.12,3.02),.39,.085,9,.21)
    b.box('ochre',(x-4.5,y+10.098,2.911),(.42,.164,.44))
    b.box('steel',(x-4.5,y+10.098,2.72),(.37,.36,.12))
    b.box('alloy',(x-4.5,y+10.12,2.10),(.106,.096,1.39))

def stay_eye(b,x,y,s):
    """Twin short keepers at the fairlead, and lugs under the lifting eye."""
    for t in SIDES:
        p=Vector((x+1.11*t,y+.823,D-.59))
        q=Vector((x+1.11*t+.24*s,y+1.05,D-4.01))
        b.bar('oxide',(p.x,y+.6,p.z),(p.x,y+.97,p.z),.363,n=8)
        b.bar('alloy',(p.x,y+.91,p.z),(p.x,y+1.01,p.z),.201,n=8)
        for i in range(11):
            d=p.lerp(q,.061+i*.074)
            b.box('boot' if i%3 else 'oxide',d,(.244,.225,.113))
        # Leather lashings on a sling around each fender shoe.
        b.bar('steel',(x+1.52*t,y+.946,D-2.86),q,.143,n=6)
        b.bar('steel',p,(x+1.52*t,y+.946,D-2.86),.104,n=6)

def girder_stock(b,az):
    """Under the outside lip, recurring diaphragms plus two later weld patches."""
    y=HULL_Y*.5
    # Depth to the trim. Optical width 1-2 pixels from the long lens.
    b.box('steel',(0,y-2.87,D-2.63),(HULL_X-5.2,.341,.62))
    b.box('alloy',(0,y-2.85,D-2.926),(HULL_X-5.1,.594,.124))
    b.box('ink',(0,y-2.83,D-2.754),(HULL_X-5.6,.46,.139))
    for x in (-51.6,-45.7,-35.42,-31.9,-29.5,-25.5,-16.,-6.,7.,17.,27.,33.32,43.71,50.26):
        b.box('cladding',(x,y-2.73,D-2.57),(.261,.39,.699))
        b.box('steel',(x,y-2.85,D-2.97),(.413,.623,.11))
    for x in (-18.46,22.1,37.18):
        b.box('deck',(x,y-.16,D-1.02),(2.63,.231,.683))
        b.box('alloy',(x,y-.039,D-.83),(2.67,.036,.143))
        for dx in (-1.16,-.49,.49,1.16):b.box('steel',(x+dx,y-.01,D-.954),(.124,.063,.446))
    # End frames of the access hatch reveal through a cut-out between girders.
    x=36 if az==226 else -36
    stair_return(b,x,40)
    stay_eye(b,-41.56,y-.464,1)
    if az==260:stay_eye(b,39.71,y-.464,-1)
    # Grouped D-rings welded on the outside face. Worn tongues and oxide spots.
    for x in (-49.,-47.69,-15.3,8.73,15.17,45.11):
        for t in SIDES:
            b.box('deck',(x+.23*t,y+.003,D-.83),(.104,.57,.419))
        b.bar('alloy',(x-.29,y+.233,D-.73),(x+.29,y+.233,D-.73),.13,n=8)
        b.bar('oxide',(x-.138,y+.236,D-.73),(x+.138,y+.236,D-.73),.165,n=8)

def column_details(b,az):
    if az in SKINS:
        for x in (-36,36):
            salt_belt(b,az,x,40)
    if az in STAIRS:
        x=36 if az in (20,40,80,120,226,320) else -36
        access_stairs(b,x,40)
        draft(b,-x,40)
    if az in SCAFFOLDS:
        saddle(b,-36,48.94)
    if az in STAIRS:
        for x in SCUPPERS[az]:
            b.box('ink',(x,HULL_Y/2-.22,D-.82),(.85,.36,.4))
            b.box('rubber',(x,HULL_Y/2-.03,D-.83),(.69,.1,.24))
            stains(b,x,HULL_Y/2-.267,D-.9,1.02,.85,az+x)

# Slots closed to drain a surge compartment for service. Locations expressed
# as (row, bay) on the developed arc, each one retains the bore behind.
BLINDS={245:((2,8),(1,8),(2,9),(0,25),(1,33)),
        235:((1,3),(0,12),(1,13),(2,25),(2,37)),
        225:((2,38),)}
# Chipped ends of the precast copings. Sign denotes the broken end.
SPALLS={245:{0:1,1:-1,3:1,5:-1,6:1,9:-1},
        235:{0:-1,1:1,4:1,6:-1,8:1},225:{9:1}}
GROUT={245:((-.5,3.56,1.63),(3.5,5.24,2.67)),
       235:((-3.5,4.58,2.41),(1.5,2.02,1.24),(4.5,5.49,1.97))}
def coping(b,az,j,x,L):
    """Rounded upper edges, interrupted where the ends have been hit."""
    sign=SPALLS[az].get(j)
    if not sign:
        b.rolled('cap',(x,8.827,7.966),(L,.323,.18),.059)
        return
    rng=random.Random(858*az+j)
    d=rng.uniform(.53,1.85)
    profile=((.0,.76),(.09,.91),(.26,.49),(.3,.82),(.63,.51),(.77,.12),(.8,.27),(1.,0.))
    steps=[(-sign*L*.5,0.,0.)]
    steps.extend((sign*(L*.5-d*f),wear,rng.uniform(-.21,.22)) for f,wear in reversed(profile))
    if sign<0:steps.reverse()
    prev=None
    for u,w,k in steps:
        r=.051+w*.087
        section=[(8.666,7.876),(8.942,7.876),(8.987-w*.032,7.904),
                 (8.988-w*.021,8.056-r),(8.968-w*.078,8.041-w*(.066+k*.09)),
                 (8.988-r,8.056),(8.666,8.056)]
        p=b.verts([(x+u,y,z) for y,z in section])
        if not prev:b.face('cap',p[::-1])
        else:
            for t in range(7):
                m='salt' if t in (4,5) and w>.16 else 'cap'
                b.face(m,(prev[t-1],prev[t],p[t],p[t-1]))
        prev=p
    b.face('cap',p)

def blind(b,x,z,r,seed):
    """Flush bolted stop plate, two weld straps on the larger inspection covers."""
    rng=random.Random(seed)
    y=8.81
    m=rng.choice(('bleed','bleed','boot','steel'))
    a=rng.uniform(-.28,.24)
    for inset,t,extra,col in ((-.05,.14,.168,'oxide'),(.081,.073,.123,m)):
        b.bar(col,(x,y+inset,z),(x,y+inset+t,z),2*(r+extra),n=16)
    for j in range(8):
        u=a+j*tau/8
        b.box('alloy' if j%3 else 'oxide',(x+(r+.039)*cos(u),y+.155,z+(r+.039)*sin(u)),(.095,.071,.095))
    for s in SIDES:
        b.bar('steel',(x-r*.81,y+.168,z+s*.23*r-r*a),(x+.81*r,y+.168,z+s*.23*r+r*a),.099,.084)
    b.box('oxide',(x,y+.205,z),(.128,.165,.372))
    for dx in (-.52,.44):
        drip_patch(b,x+r*dx,z-r-.04,seed,.23,rng.uniform(.36,.86),int(20*dx))

def weep(b,x,z,r,seed):
    """Intermittent black fans from the bottom of actual sleeves."""
    rng=random.Random(seed)
    span=rng.uniform(.35,1.19) if z<5 else rng.uniform(.31,.89)
    offset=rng.uniform(-.19,.19)
    r0=r+rng.uniform(.055,.08)
    for i in range(2):
        w=r*rng.uniform(.16,.61) if not i else r*.144
        v=rng.uniform(.46,.96) if i else 1.
        u=x+offset+(0 if not i else rng.uniform(-.26,.21))
        last=None
        for j in range(7):
            f=j/6
            yy=8.817+i*.003
            c=u+f*offset*.56+rng.uniform(-.05,.05)
            width=w*(1.01-f)**.56
            p=b.verts([(c+width*s*rng.uniform(.59,1.41),yy,z-r0-span*v*f) for s in SIDES])
            if last:
                b.face('leak' if not i else 'bleed',[*last,*p[::-1]])
            last=p

def wall_repairs(b,az,L):
    """Silicate grout around a handful of plugged tie rods."""
    rng=random.Random(913*az)
    for a,z,h in GROUT.get(az,()):
        x=L*a/10
        width=rng.uniform(.36,.47)
        last=None
        for j in range(11):
            f=j*.1
            w=width*rng.uniform(.84,1.093)
            if j in (0,10):w*=.89
            p=b.verts([(x+s*w+rng.uniform(-.098,.091),8.819,z+h*(f-.5)+rng.uniform(-.045,.045)) for s in SIDES])
            if last:b.face('grout',(*last,*p[::-1]))
            last=p

def foam_lip(b,x,z,r,rng):
    """Dry mineral crescent inside a few of the more exposed throats.
    Follows the lower return around to one side. Broken around old chips.
    """
    start=rng.uniform(3.48,4.91)
    stop=min(6.07,start+rng.uniform(.55,2.06))
    n=max(5,round((stop-start)*7))
    a0=rng.uniform(.044,.124)
    yp=base.WALL_W/2-.19
    old=None
    for j in range(n+1):
        f=j/n
        a=start+(stop-start)*f
        w=.009+a0*max(0.,sin(pi*f))**.65*rng.uniform(.23,1.15)
        q=b.verts([(x+(r+dr)*cos(a),yp+h,z+(r+dr)*sin(a)) for dr,h in
                   ((.023,-.044),(.076,.017),(.076+w,.012))])
        if old:
            if rng.random()>.08:
                b.face('salt',[old[0],old[1],q[1],q[0]])
                b.face('salt' if rng.random()>.24 else 'throat',[old[1],old[2],q[2],q[1]])
        old=q


def hole(b,az,i,row,x,w,near):
    z,diam=HOLES[row]
    r=diam/2
    y=base.WALL_W/2-.19
    n=(20 if row<2 else 24) if near else 8
    # Four coplanar quadrants share the outer cell corners.
    edges=[(cos(tau*j/n+pi/4),sin(tau*j/n+pi/4)) for j in range(n)]
    def loop(radius,depth):
        return b.verts([(x+radius*u,y-depth,z+radius*v) for u,v in edges])
    patch=(row,i) in NEW_COLLARS.get(az,())
    p=loop(r+(.09 if patch else .078 if near else 0),0)
    corners=b.verts([(x+u*w*.5,y,z+v*1.05) for u,v in ((1,1),(-1,1),(-1,-1),(1,-1))])
    for j in range(4):
        b.face('wall',[corners[(j+1)%4],corners[j]]+[p[t%n] for t in range(j*n//4,(j+1)*n//4+1)])
    if near:
        if patch:
            # Split zinc re-sleeve standing proud on the scarf.
            q=loop(r+.209,-.04)
            b.band('ink',q,p)
            p=loop(r+.186,-.094)
            b.band('steel',p,q)
            q=loop(r+.054,-.095)
            b.band('upper' if i not in (8,36) else 'bleed',q,p)
            p=q
            for j in range(8):
                a=j*pi/4
                u=x+(r+.121)*cos(a)
                v=z+(r+.121)*sin(a)
                b.bar('steel',(u,y+.074,v),(u,y+.147,v),.081,n=6)
        q=loop(r,.08)
        b.band('tin' if patch else 'cap',q,p)
        p=q
    q=loop(r,1.12)
    b.band('throat',q,p,True)
    if near:
        seed=SEED+1000*az+100*row+i
        rng=random.Random(seed)
        if (row,i) in BLINDS[az]:
            blind(b,x,z,r,seed)
        else:
            if not patch and rng.random()<( .69,.40,.21 )[row]:foam_lip(b,x,z,r,rng)
            if random.Random(seed+805).random()<.237:weep(b,x,z,r+(.116 if patch else 0),seed)

def grate(b,x,y,L,W,new=False):
    """Openwork rain cover over a sea-chest inspection port."""
    z=base.WALL_TOP
    b.box('ink',(x,y,z+.027),(L+.14,W+.14,.075))
    mat='tin' if new else 'steel'
    for s in SIDES:
        b.box('alloy',(x+s*L*.5,y,z+.102),(.13,W+.04,.14))
        b.box(mat,(x,y+s*W*.5,z+.11),(L,.081,.1))
    n=round(L/.182)
    for j in range(n):
        b.box(mat,(x+((j+.5)/n-.5)*L,y,z+.106),(.08,W,.09))
    for j in range(3):
        b.box('alloy' if new else 'steel',(x+(j-1)*L*.375,y,z+.164),(.105,W+.2,.059))
    if new:
        b.rolled('upper',(x,y+.5*W,z+.116),(L-.015,.113,.166))
        for s in SIDES:b.box('ochre',(x+s*.96,y+.52*W,z+.172),(.328,.156,.091))

def rail(b,origin,end,length=1.15,mat='alloy',pitch=2.1,width=.068,foot=0.):
    p,q=Vector(origin),Vector(end)
    v=Vector((0,0,length))
    n=max(1,round((q-p).length/pitch))
    for i in range(n+1):
        c=p.lerp(q,i/n)
        b.bar(mat,c,c+v,width*1.2)
    for f in (.49,1):b.bar(mat,p+f*v,q+f*v,width)
    if foot:b.bar('steel',p+v*.08,q+v*.08,width*1.25,foot)

def rescue_ladder(b,x,age):
    """Two capped stiles, corroded boots below the old waterline."""
    z=base.WALL_TOP
    y=base.WALL_W/2-.067
    for s in SIDES:
        xx=x+.367*s
        mat='ochre' if age else 'alloy'
        b.box('steel',(xx,y,4.07),(.102,.105,7.84))
        b.box('oxide',(xx,y,1.06),(.129,.114,.729))
        b.box(mat,(xx,y,z+.444),(.108,.108,1.438))
        b.bar(mat,(xx,y,z+1.143),(xx,y-.13,z+1.272),.108)
        b.bar(mat,(xx,y-.13,z+1.272),(xx,y-.699,z+1.272),.108)
        b.bar(mat,(xx,y-.699,z+1.272),(xx,y-.828,z+1.16),.108)
        b.box(mat,(xx,y-.828,z+.58),(.108,.108,1.175))
        b.box('steel',(xx,y-.828,z+.044),(.265,.298,.091))
        for h in (1.59,3.04,4.78,6.63,7.89):
            b.box('steel',(xx,8.843,h),(.213,.181,.213))
            b.box('tin',(xx,y+.046,h),(.146,.021,.105))
        for i in range(5):
            xx=x+s*(.65+.33*i)
            b.poly('ochre' if age else 'cladding',[(xx+u,8.865,7.437+h) for u,h in
                         ((-.122,-.223),(.053,-.223),(.244,.217),(.069,.217))])
    for i in range(26):
        b.box('oxide' if i<4 else 'alloy',(x,y,.26+i*.309),(.736,.077,.082))

def drip_patch(b,x,z,az,width,height,seed):
    """A wash with an irregular lower margin, bleeding out of the inserts."""
    rng=random.Random(SEED+az*9+seed)
    y=base.WALL_W/2-.185
    drift=rng.uniform(-.11,.1)
    for k in range(3):
        w=width*(.56-.14*k)
        h=height*(1.-.213*k)
        m=rng.choice(('oxide','bleed','bleed')) if k else 'throat'
        prev=None
        v=x+rng.uniform(-.032,.032)
        for i in range(12):
            f=i/11
            run=(1-f)**.77
            v+=rng.uniform(-.016,.013)
            u=v+drift*f
            a,bx=[w*run*rng.uniform(.3,1.5) for _ in SIDES]
            yp=y+.002*k
            q=b.verts([(u-a-.005,yp,z-f*h),(u+bx+.012,yp,z-f*h)])
            if prev:b.face(m,[prev[0],prev[1],q[1],q[0]])
            prev=q

def wash_seams(b,az,L):
    """Pours are subdivided at gaskets, with pairs of recessed form-tie plugs."""
    rng=random.Random(az+SEED)
    a=L/10
    for j in range(10):
        x=a*(j-4.5)
        for y in (2.947,5.026):
            # A reveal at the top of the lower lift.
            b.poly('throat',[(x+dx,8.815,y+dh) for dx,dh in
                ((-a*.493,-.022),(a*.493,-.022),(a*.493,.016),(-a*.493,.016))])
            for k in (0,1,2):
                xx=x+a*.25*(k-1)
                b.bar('steel',(xx,8.804,y),(xx,8.834,y),.146,n=8)
                if rng.random()<.255:
                    drip_patch(b,xx,y-.024,az,rng.uniform(.081,.19),rng.uniform(.32,2.16),int(1000*y+100*j+k))
        if j%2==0:
            xx=x+.5*a
            for h in (2.2,4.48,6.05):
                b.box('ink',(xx,8.929,h),(.229,.071,.283))
                b.box('alloy',(xx,8.977,h),(.165,.041,.165))
        # Both ends of the painted code on the lintel are worn off.
        if (j+az//10)%5==0:
            b.box('throat',(x,8.86,7.412),(2.74,.033,.41))
            if az==235 and x>0:stains(b,x+.49,8.883,7.58,.73,.43,az)
            stencil(b,'cladding','%03d'%az,x+.67,8.891,7.267,.296)
            b.poly('salt',[(x+u,8.89,7.391+v) for u,v in
                     ((-.98,-.045),(-.049,-.045),(-.049,.044),(-.98,.044))])
    if az in WALL_LADDERS:rescue_ladder(b,a*WALL_LADDERS[az],az==235)

def cap_anchors(b,az,L):
    """Wear follows the bitts and the joints. The middle of the apron is clear."""
    z=base.WALL_TOP
    rng=random.Random(SEED+185*az)
    for i in range(10):
        a=L/10
        x=(i-4.5)*a
        b.box('ink',(x,-4.978,z+.071),(a-.071,.135,.053))
        for s in SIDES:
            b.box('deck',(x+a*.445*s,-4.92,z+.102),(.125,.669,.137))
            b.box('alloy',(x+a*.445*s,-4.92,z+.185),(.128,.306,.099))
        for j in range(5):
            # Embedded cover plates follow the pipe trench.
            xx=x+(j-2)*(a*.1992)
            b.box('steel',(xx,4.29,z+.037),(1.97,.46,.079))
            b.box('deck',(xx,4.29,z+.08),(1.758,.382,.029))
        for j in range(3):
            for t in SIDES:
                b.box('ink',(x+a*.486*t,-3.47+2.88*j,z+.01),(.245,.385,.044))
                b.box('alloy',(x+a*.486*t,-3.47+2.88*j,z+.055),(.19,.329,.069))
        if rng.random()<.36:
            b.box('steel',(x,1.67,z+.069),(3.27,.32,.144))
            for j in range(5):
                b.box('ink',(x+(j-2)*.594,1.67,z+.151),(.491,.186,.044))
    # Two hoses have been brought out of the trench, belayed and made fast.
    if az in (235,225):
        sign=1 if az==235 else -1
        x=sign*(L/2-1.55)
        a=x-4.61*sign
        for k in (0,1):
            t=.82*k
            path=[(a,-4.968,z+.111),(a,-4.353,z+.421),(a+sign*.35,-4.02+t,z+.521),
                  (a+sign*1.17,-3.11+t,z+.172),(a+sign*2.72,-2.34+t,z+.127),
                  (x-.31*sign,-1.93+t,z+.329),(x+.29*sign,-1.94+t,z+.451)]
            for p,q in zip(path,path[1:]):b.bar('rubber',p,q,.137,n=6)
            b.bar('alloy',path[0],path[1],.215,n=8)
            b.bar('oxide',path[5],path[6],.139,n=8)
        for sign2 in SIDES:
            b.box('steel',(a+sign2*.29,-4.71,z+.268),(.093,.61,.545))
        b.box('ochre',(a,-4.71,z+.563),(.673,.62,.095))

def service_wall(b,az,L):
    """At the two sides of the surge well - recessed ladders and deadmen."""
    rng=random.Random(SEED+az)
    z=base.WALL_TOP
    # Slotted covers in groups, with short stretches of rail at the hatches.
    for run,(start,count) in enumerate(GRATE_GROUPS[az]):
        for j in range(count):
            grate(b,start+j*3.6,6.27,3.32,1.95,(run,j) in NEW_GRATES.get(az,()))
        fresh=(az,run) in NEW_RAILS
        rail(b,(start-1.76,4.82,z),(start+(count-1)*3.6+1.74,4.82,z),1.07,
             'yellow' if fresh else 'steel',2.45,.079 if fresh else .062,.15)
        if fresh:
            for s in SIDES:
                v=start-1.76 if s<0 else start+(count-1)*3.6+1.74
                b.box('ochre',(v,4.82,z+.159),(.15,.15,.315))
                b.rolled('alloy',(v-.241*s,4.82,z+1.07),(.481,.094,.09))
    # Outer chamber ribs disappear down through the wash. Old coping spalls.
    a=L/10
    for i in range(11):
        x=(i-5)*a
        if i in (0,10):x*=.994
        b.box('fill',(x,8.817,4.12),(.18,.016,6.72))
        b.box('alloy' if i%3 else 'steel',(x,8.866,4.17),(.128,.118,6.50))
        if i%2==0:
            for t in SIDES:
                dx=t*.214
                b.box('cap',(x+dx,8.896,4.12),(.199,.188,6.51))
                for h in (2.80,5.01,7.19):
                    b.box('steel',(x+dx,8.984,h),(.15,.031,.17))
            b.box('steel',(x,8.78,7.54),(.66,.432,.38))
            stains(b,x-.1,8.815,7.45,.75,rng.uniform(1.45,3.9),i+az*100)
        if i in WORN_JOINTS:
            for k in range(13):
                u=x+rng.uniform(-1.84,1.69)
                h=rng.uniform(.039,.22)
                w=rng.uniform(.046,.45)
                b.poly(rng.choice(('salt','throat','oxide')),[(u+dx,8.854+k*.0008,7.697-dz)
                    for dx,dz in ((-w,0),(-.65*w,.22*h),(-.48*w,.19*h),(.12*w,h),(.35*w,h*.55),(w,0))])
        if i==10:continue
        xx=(i-4.5)*a
        # Narrow drain grilles and raised joints break down the grazing reflection.
        b.box('steel',(xx,-4.89,z+.028),(a-.085,.49,.073))
        b.box('alloy',(xx,-4.59,z+.064),(a-.07,.075,.11))
        b.rolled('cap',(xx,-8.46,z+.23),(a-.32,.71,.46))
        b.rolled('steel',(xx,-8.42,z+.476),(a-.24,.78,.044))
        for t in SIDES:
            b.box('ink',(xx+3.8*t,-8.47,z+.49),(.18,.75,.10))
        if i%4==1:
            grate(b,xx,-6.4,3.59,1.82)
        if i%3==1:
            rail(b,(xx-4.78,-8.33,z+.46),(xx+4.79,-8.33,z+.46),.86,'alloy',2.1,.057)
    # Each end has a shear key, a pair of bow shaped mooring cleats and access cover.
    for s in SIDES:
        xx=s*(L/2-1.55)
        b.box('deck',(xx,-1.24,z+.069),(2.5,4.36,.15))
        for j in (-2.34,.0):
            b.tube('boot',xx,j,[(z+.13,.54),(z+.29,.53),(z+.32,.38),(z+.91,.36),(z+.99,.58),(z+1.12,.56),(z+1.16,.51)],10)
            for t in SIDES:
                b.box('alloy',(xx+t*.81,j,z+.22),(.23,.25,.16))
        b.rolled('steel',(xx,-3.85,z+.25),(1.33,.45,.51),.07)
        b.box('alloy',(xx,-3.85,z+.51),(1.48,.49,.091))
        b.box('boot',(s*(L/2+.17),-.73,2.23),(.46,3.45,7.25))
        for t in SIDES:
            b.box('rubber',(s*(L/2+.28),t*4.86,3.91),(.62,1.48,7.58))
    # Skid plates for access and a few out-of-sequence, bolted-over vent blanks.
    seats=[]
    for j in range(6):
        x=rng.uniform(-42,44)
        y=rng.choice((-3.21,2.62))
        if abs(x)<2:x+=3.5
        if 3<abs(x)<5 and az==225:y=2.61
        # Prevent hatch dogs colliding when two blanks land in the same bay.
        direction=1 if x<0 else -1
        for k in range(7):
            candidate=x+3.35*k*direction
            if abs(candidate)<1.9:continue
            if all(abs(u-candidate)>=2.61 or abs(v-y)>=1.65 for u,v in seats):
                x=candidate
                break
        seats.append((x,y))
        b.box('steel',(x,y,z+.03),(1.53,1.36,.073))
        b.cyl('alloy',x,y,z+.106,.56,.086,12)
        b.cyl('deck',x,y,z+.15,.45,.036,12)
        b.box('steel',(x,y,z+.189),(.102,.55,.069))
    # Patches along the original tide mark, with irregular high edges around seams.
    for k,x in enumerate(SCUM.get(az,())):
        n=24
        w=rng.uniform(1.65,4.3)
        h=rng.uniform(.08,.41)
        for j in range(2):
            last=None
            for u in range(n+1):
                f=u/n
                xx=x+(f-.5)*w
                a=.91+.145*j+.076*sin(6*f)+rng.uniform(-.126,.084)
                v=sin(pi*f)*h*rng.uniform(.19,1.2)
                q=b.verts([(xx,8.84+j*.003,a-v),(xx,8.84+j*.003,a+v)])
                if last:b.face('salt' if j and rng.random()<.93 else 'wrack',[*last,*q[::-1]])
                last=q

def tyre(b,x,z,d,skew):
    """Retired loader tyres on two unequal lengths of pendant chain."""
    y=9.31
    profile=((.59,-.21),(.74,-.29),(.96,-.22),(1.,-.15),(1.,.16),(.93,.255),(.68,.30),(.58,.19))
    turns=[]
    for r,v in profile:
        turns.append(b.verts([(x+r*d*cos(a),y+d*v+(r*d)*skew*cos(a),z+r*d*sin(a))
                              for a in (tau*i/16 for i in range(16))]))
    for j,t in enumerate(turns):
        b.band('rubber' if j!=5 else 'boot',t,turns[j-1],True)
    for sign in SIDES:
        u=x+.51*sign-1.22*skew
        b.rolled('steel',(u,8.55,8.128),(.38,1.07,.184))
        b.box('alloy',(u,8.58,8.26),(.13,.551,.123))
        p=(u,9.031,8.154)
        q=(x+sign*.36*d,y+.16*sign*skew,z+d*.76)
        b.bar('bleed' if skew<0 else 'steel',p,q,.103)
        b.bar('oxide',q,(q[0]+.12*skew,y+d*.33,z+d*.54),.167)
        for f in (.08,.15,.20,.89):
            b.box('steel',Vector(p).lerp(Vector(q),f),(.14,.125,.135))

def coil(b,x,y,r,m,angle):
    """Hawser paid out by the warping heads. Oval turns in a slack pile."""
    prev=None
    for i in range(54):
        t=i/53
        a=angle+t*3.55*tau
        d=r*(.64+.48*t+.043*sin(3*a))
        p=b.verts([(x+(d+u)*cos(a)+.176*sin(a)+.09*t,y+(d+u)*.74*sin(a),
                    8.114+.061*t+v+.023*sin(2*a+.7)) for u,v in
                   ((-.078,0),(-.03,-.074),(.077,-.04),(.068,.051),(-.036,.078))])
        if prev:b.band(m,prev,p,True)
        else:b.face(m,p[::-1])
        prev=p
    b.face(m,p)

def line_tray(b,x,end,y,seed):
    """Raised bypass for a flooded duct. Cables dip between the cross ties."""
    rng=random.Random(seed)
    span=(end-x)/4
    for j in range(5):
        v=x+j*span
        b.box('steel',(v,y,8.31),(.168,.513,.617))
        b.box('alloy',(v,y,8.629),(.182,1.149,.105))
        b.box('ink',(v,y,8.096),(.57,.76,.15))
    for s in SIDES:
        b.rolled('deck',((x+end)*.5,y+.50*s,8.662),(end-x+.35,.092,.257))
    for i in range(4):
        a=y+(i-1.5)*.234
        col='rubber' if i<3 else 'pipe'
        for j in range(4):
            v=x+j*span
            hanging(b,col,(v,a,8.764),(v+span,a,8.764),rng.uniform(.122,.323),.176,4,.023*i)
        for s in SIDES:
            v=x if s==-1 else end
            b.bar(col,(v,a,8.764),(v+.67*s,a,8.522),.176)
            b.bar(col,(v+.67*s,a,8.522),(v+.81*s,a,8.163),.176)
    for s in SIDES:
        v=x if s==-1 else end
        b.rolled('steel',(v+s*.84,y,8.086),(.81,1.31,.176))
        b.box('ink',(v+s*.84,y,8.172),(.53,1.09,.049))

def work_stage(b):
    """Pipe staging where the bolted blind plates interrupt the upper row.
    Two saddles over the wall lip carry a suspended plank walkway.
    """
    x=-28.09
    for s in SIDES:
        u=x+s*2.43
        b.box('deck',(u,7.67,8.13),(.54,2.79,.184))
        b.box('steel',(u,6.385,8.29),(.34,.65,.24))
        b.bar('alloy',(u,6.41,8.43),(u,10.56,8.43),.178,.254)
        b.bar('steel',(u,8.92,7.45),(u,10.29,8.42),.118)
        b.bar('alloy',(u,9.08,3.01),(u,10.74,3.01),.139,.201)
        for v in (9.14,10.5):
            b.bar('alloy',(u,v,2.73),(u,v,8.776),.096)
            for h in (3.01,4.28,8.43):
                b.box('oxide' if h>7 else 'steel',(u,v,h),(.207,.226,.193))
        b.bar('ochre',(u,9.14,4.28),(u,10.51,4.28),.083)
        b.bar('steel',(u,9.14,3.09),(u,10.52,4.25),.072)
    for j in range(5):
        b.box('salt' if j%3 else 'bleed',(x+.093*sin(j*12),9.32+j*.244,3.18),(5.59,.229,.168))
    b.rolled('ochre',(x,10.566,3.28),(5.35,.12,.246))
    for z in (3.731,4.28):
        b.bar('alloy' if z<4 else 'ochre',(x-2.59,10.5,z),(x+2.53,10.5,z+.039),.083)
    b.box('steel',(x-.511,10.48,3.819),(.09,.087,1.26))
    b.bar('steel',(x-2.48,9.22,3.16),(x+2.58,9.22,3.16),.122)
    hanging(b,'rubber',(x-2.41,10.49,4.31),(x+1.91,10.48,4.27),1.59,.076,11,.143)
    for i in range(15):
        b.box('alloy',(x+2.43,9.81,3.579+i*.326),(.072,1.39,.055))

def service_trolley(b,x,y,yaw):
    """Tied down maintenance dolly and two differently sized paint drums."""
    def p(i,j,h):return (x+i*cos(yaw)-j*sin(yaw),y+i*sin(yaw)+j*cos(yaw),8+h)
    b.bar('deck',p(-1,0,.418),p(1,0,.418),1.164,.192)
    for j in (-.487,.487):
        for i in (-.766,.766):
            b.bar('rubber',p(i,j-.092,.192),p(i,j+.092,.192),.394,n=10)
            b.bar('alloy',p(i,j-.105,.192),p(i,j+.105,.192),.143,n=8)
        b.bar('ochre',p(1,j,.37),p(1.19,j,1.262),.067)
        b.bar('steel',p(-1,j,.53),p(1,j,.53),.09,.125)
    b.bar('ochre',p(1.19,-.51,1.262),p(1.19,.51,1.262),.082)
    for i,m,r,h in ((-.48,'bleed',.363,.96),(.301,'cladding',.294,.73)):
        u,v,z=p(i,-.04,.508)
        b.tube(m,u,v,[(z,r),(z+h*.55,r,'steel'),(z+h*.63,r,m),(z+h,r),(z+h+.038,r*.91)],12)
        b.cyl('ink',u+.083,v+.06,z+h+.069,.052,.064,8)
    for i in (-.52,.22):
        for s in SIDES:
            b.bar('boot',p(i,s*.51,.49),p(i-.02,s*.25,1.46 if i<0 else 1.23),.056)

def service_stock(b,x,y,angle,count):
    """Short stack of replacement floor grilles on dunnage, webbing tied."""
    def p(i,j,h):return (x+i*cos(angle)-j*sin(angle),y+i*sin(angle)+j*cos(angle),8+h)
    for s in SIDES:b.bar('bleed',p(s*1.12,-1.,.123),p(s*1.12,1.,.123),.24,.25)
    for k in range(count):
        for s in SIDES:
            b.bar('steel' if k%2 else 'alloy',p(-1.65+k*.08,s*.93,.326+.165*k),
                  p(1.65+k*.08,s*.93,.326+.165*k),.16,.162)
    h=.16+.165*count
    for j in range(14):
        dx=(count-1)*.08+j*.235-1.54
        b.bar('alloy',p(dx,-.93,h),p(dx,.93,h),.074,.138)
    for s in SIDES:
        b.bar('ochre',p(s*1.11,-1.07,h+.09),p(s*1.11,1.07,h+.09),.099,.038)
        for t in SIDES:b.bar('ochre',p(s*1.11,t*1.066,h+.09),p(s*1.11,t*1.122,.024),.099,.043)

def service_items(b,az):
    """Gear stays around repaired openings, accessible ladders and lifting points."""
    if az==245:
        work_stage(b)
        line_tray(b,19.22,31.1,-5.97,45)
        coil(b,45.42,.27,1.25,'salt',.7)
        coil(b,-45.58,-2.05,1.49,'bleed',.08)
        service_stock(b,-33.27,2.74,.185,3)
        service_trolley(b,-24.347,1.973,-.57)
        tyres=((-17.26,2.26,.85,-.14),(42.47,2.89,.93,.11))
        rings=(-22.26,37.15)
        vents=((8.52,6.29,2),(-41.29,-6.19,1))
    else:
        line_tray(b,-24.8,-10.24,-6.02,35)
        coil(b,-45.42,-.125,1.24,'wrack',.74)
        service_stock(b,38.2,-2.317,-.092,2)
        tyres=((-33.35,2.05,.81,.04),(-27.76,2.39,1.05,-.18))
        rings=(-34.95,44.06)
        vents=((-38.1,6.98,3),(14.27,-5.58,1))
    for x,z,r,s in tyres:tyre(b,x,z,r,s)
    for j,x in enumerate(rings):
        y=7.84 if not j else -7.55
        b.box('alloy',(x,y,8.83),(.129,.143,1.68))
        b.rolled('deck',(x,y,8.109),(.716,.657,.226))
        rescue_ring(b,x,y+.069,9.19)
    for x,y,n in vents:
        for j in range(n):
            v=x+1.145*j
            h=8.71+.13*j
            b.box('boot',(v,y,8.08),(.926,.943,.174))
            b.tube('cladding' if not j else 'deck',v,y,[(8.15,.264),(h,.248,'ink'),
                   (h+.09,.441),(h+.33,.424,'alloy'),(h+.38,.451),(h+.412,.401)],10)

def wall(ctx,az):
    b=Batch(ctx)
    near=az in WALL_NEAR
    top=base.WALL_TOP
    length=PITCH-2.65
    w=length/SLOTS
    for i in range(SLOTS):
        x=(i+.5-SLOTS/2)*w
        for j in range(len(HOLES)):hole(b,az,i,j,x,w,near)
    for j in range(10):
        a=length/10
        x=(j-4.5)*a
        b.box('fill',(x,-2.1,-.3),(a,13.8,16))
        b.box('boot',(x,6.79,-3.575),(a,4.06,8.85))
        b.box('cap',(x,-.066,top-.15),(a-.055,17.86,.30))
        b.box('wall',(x,6.8,7.425),(a,4.02,.55))
        if near:
            b.rolled('steel',(x,8.883,7.79),(a-.085,.182,.178))
            coping(b,az,j,x,a-.067)
            b.box('ink',(x,8.728,7.422),(a,.251,.518))
            b.rolled('alloy',(x,8.78,7.212),(a-.12,.163,.075))
            b.box('fill',(x,6.4,4.2),(.24,4.2,6.75))
    for s in SIDES:
        b.box('wall',(s*(length/2-.23),6.72,4.),(.46,4.12,6.54))
    if near:
        service_wall(b,az,length)
        wash_seams(b,az,length)
        wall_repairs(b,az,length)
        cap_anchors(b,az,length)
        if az in (235,245):service_items(b,az)
    elif 15<=az<=115 or 295<=az<=335:basin_face(b,az,length)
    if az in BOARDS:nameboard(b,az)
    b.save('Cassette %03d'%az,base.polar(az,base.WALL_R,0),-radians(az),True)


def hanging(b,m,a,c,drop,width,steps=10,drift=0.):
    a,c=Vector(a),Vector(c)
    p=a
    for j in range(1,steps+1):
        f=j/steps
        arc=4*f*(1-f)
        q=a.lerp(c,f)+Vector((0,drift*arc,-drop*arc))
        b.bar(m,p,q,width)
        p=q

def hoop(b,m,x,y,z,r,w,lo,hi,n):
    pts=[(x+r*cos(lo+(hi-lo)*i/n),y+r*sin(lo+(hi-lo)*i/n),z) for i in range(n+1)]
    for p,q in zip(pts,pts[1:]):b.bar(m,p,q,w)

def signal_ladder(b,s,z1,z2):
    x=s*.826
    for t in SIDES:
        b.box('alloy',(x,t*.305,(z1+z2)/2),(.084,.081,z2-z1))
    n=round((z2-z1)/.32)
    for i in range(n):
        b.box('alloy',(x,0,z1+(i+.5)*(z2-z1)/n),(.07,.635,.061))
    # Fall arrest cage on the upper run, stiffened outer straps.
    for h in (z1+.49,z1+2.42,z1+4.55,z1+6.85,z1+8.71):
        for t in SIDES:b.box('steel',(.486*s,.194*t,h),(.72,.086,.118))
    for j in range(5):
        z=z1+2.37+j*1.54
        hoop(b,'alloy',x+s*.246,0,z,.451,.061,-.69*pi+(s<0)*pi,.69*pi+(s<0)*pi,9)
    for a in (-1.23,0,1.23):
        b.box('alloy',(x+s*(.246+.451*cos(a)),.451*sin(a),z1+5.49),(.055,.055,6.32))

def beacon_station(b,az,z):
    s=1. if az==235 else -1.
    w=base.WALL_TOP
    # Fin plates and studded ring over a spreading plinth.
    b.rolled('deck',(0,0,w+.059),(2.63,2.65,.125))
    b.tube('boot',0,0,[(w+.11,1.03),(w+.23,.98),(w+.26,.79),(w+.51,.72),(w+.57,.68)],20)
    for j in range(10):
        a=tau*j/10
        x,y=cos(a),sin(a)
        b.cyl('alloy',x*.868,y*.868,w+.29,.077,.102,6)
        b.bar('steel',(.68*x,.68*y,w+.41),(.30*x,.30*y,w+1.35),.101,.19)
    # The cable box and the coiled tails make the two entrance lights distinct.
    x=-1.81*s
    y=.16
    b.box('steel',(x,y,w+.22),(.76,.88,.41))
    b.rolled('cladding',(x,y,w+.98),(1.0,.87,1.25))
    b.rolled('alloy',(x,y,w+1.651),(1.12,1,.091))
    b.box('ink',(x,y+.443,w+1.07),(.815,.02,.883))
    b.box('deck',(x,y+.457,w+1.07),(.763,.024,.828))
    for j in range(5):
        b.box('steel',(x,y+.483,w+.773+j*.061),(.53,.042,.032))
    b.box('ochre',(x,y+.503,w+1.281),(.35,.023,.17))
    b.box('tin',(x+.32,y+.51,w+1.12),(.056,.037,.191))
    for i in (0,1):
        hanging(b,'rubber',(x+.45*s,y+.27*i,w+.67+i*.19),(-.28*s,y+.196*i,w+1.22+i*.05),.47,.072,7,.13)
    signal_ladder(b,s,w+.15,z-1.75)
    for j,h in enumerate((w+1.59,w+1.87,w+4.6,w+7.53,z-1.72)):
        b.cyl('alloy' if j!=1 else 'ochre',0,0,h,.36-(h-w-1.6)*.014,.121 if j!=1 else .41,12)
    # Conduit carried on collars, no unsupported antennae over the lens.
    b.bar('rubber',(-s*.32,.11,w+1.01),(-s*.23,.10,z-1.67),.087)
    b.box('steel',(-s*.756,0,z-2.18),(.96,.23,.19))
    b.box('ink',(-s*1.169,0,z-1.98),(.27,.31,.58))
    b.cyl('alloy',-s*1.17,0,z-1.67,.174,.11,10)
    if az==235:
        b.box('steel',(-s*.864,.04,w+4.635),(1.54,.26,.19))
        b.bar('steel',(-s*.245,.04,w+3.78),(-s*1.44,.04,w+4.641),.124)
        b.box('steel',(-s*1.31,.04,w+5.175),(.11,.11,1.044))
        b.box('ochre',(-s*1.31,.04,w+5.69),(.59,.12,.107))
        hanging(b,'rubber',(-s*1.32,.04,w+4.55),(-s*.25,.04,w+4.571),.325,.056,7)
    # Double deck rim, bent pipe guard and a hinged boarding gap at the ladder.
    for h in (z-1.793,z-1.349,z-.896):
        hoop(b,'ochre' if h>z-1.5 else 'steel',0,0,h,1.037,.059 if h>z-1.5 else .129,
             pi*.12+(s<0)*pi,pi*1.88+(s<0)*pi,12)
    for i in range(7):
        a=pi*(.12+1.76*i/6)+(s<0)*pi
        x,y=1.037*cos(a),1.037*sin(a)
        b.box('alloy',(x,y,z-1.374),(.061,.063,1.02))
        if i%2==0:b.bar('steel',(0,0,z-3.12),(x,y,z-1.943),.086)
    b.cyl('steel',0,0,z-1.94,.981,.127,16)
    b.cyl('alloy',0,0,z-1.867,1.05,.081,16)
    b.cyl('cladding',0,0,z-.63,.232,.42,16)
    b.cyl('ink',0,0,z-.465,.252,.077,16)
    b.cyl('tin',0,0,z-.32,.198,.064,16)
    for h in (-.105,.103):b.cyl('alloy',0,0,z+h,.179,.015,16)

def mast(ctx,az,xyz):
    b=Batch(ctx)
    z=xyz[2]
    w=base.WALL_TOP
    b.tube('steel',0,0,[(w-.002,.497),(w+1.35,.37,'cladding'),(z-3.12,.213),(z-1.85,.206),(z-.18,.172)])
    if az in WALL_NEAR:
        # Rounded drum with recessed end prisms, keeping the rated diameter
        # and the same peak radiance as the lights beyond the entrance.
        r=LENS_RADIUS
        b.tube('beacon',0,0,[(z-r,.107),(z-r+.061,r),(z+r-.061,r),(z+r,.107)],24)
    else:b.cyl('beacon',0,0,z,LENS_RADIUS,2*LENS_RADIUS,24)
    b.tube('ink',0,0,[(z+.172,.233),(z+.234,.232),(z+.3,.12),(z+.35,.063)],16)
    b.cyl('tin',0,0,z-.207,.241,.066)
    if az in WALL_NEAR:
        beacon_station(b,az,z)
    else:
        b.box('deck',(0,0,17.0),(1.92,1.92,.18))
        for s in SIDES:
            for t in SIDES:
                b.bar('steel',(0,0,15.57),(.88*s,.88*t,16.98),.11)
                b.box('ochre',(.91*s,.91*t,17.62),(.06,.06,1.1))
            b.box('ochre',(.91*s,0,18.13),(.06,1.85,.06))
            b.box('ochre',(0,.91*s,18.13),(1.85,.06,.06))
    b.save('Marine U %03d'%az,(*xyz[:2],0),-radians(az))


def bearing_seat(b,x,y,sign,spur=False):
    """Sliding cradle, approach ramp and flared kerbs. x along the run."""
    def at(i,j,z):
        return (x+i*sign,y+j*sign,z) if not spur else (x-j*sign,y+i*sign,z)
    def plate(mat,i,j,z,l,w,h):
        b.box(mat,at(i,j,z),(l,w,h) if not spur else (w,l,h))
    plate('cladding',-1,0,D+.189,5.42,7.6,.382)
    plate('deck',-.42,0,U-.18,3.75,5.8,.35)
    for s in SIDES:
        plate('rubber',-.48,2.73*s,D+.445,2.94,1.02,.23)
        plate('steel',-.41,2.73*s,D+1.2,2.81,.86,1.32)
        b.bar('ochre',at(-.52,s*2.24,D+1.26),at(-.52,s*3.29,D+1.26),.76,n=10)
        b.bar('steel',at(-6.846,2.29*s,D+.06),at(-1.91,2.29*s,U-.32),.28,.4)
        b.bar('alloy',at(-6.846,2.25*s,D+1.1),at(-1.9,2.25*s,U+1.09),.09)
        for i in (-6.88,-4.44,-1.96):
            plate('alloy',i,2.25*s,D+(i+7)*.4+.55,.102,.097,1.18)
    b.bar('deck',at(-6.846,0,D-.128),at(-1.92,0,U-.12),4.56,.25)

def island_fittings(b,az):
    if az!=300:bearing_seat(b,-HALF,0,-1)
    if az!=260:bearing_seat(b,HALF,0,1)
    if az in (80,100):bearing_seat(b,0,-HULL_Y/2+3,-1,True)


def spar(b,az,x,y,outboard):
    """The old boot-topping continues behind the stair runs."""
    front=az in NEAR_FLOATS and outboard
    levels=[(D-HULL_H+7.92,8.),(1.5,8.),(1.5,8.02,'upper'),(6,8.02,'steel'),(7.8,9.7)]
    b.tube('boot',x,y,levels,40 if front else 20)
    if not front:return
    # Seam strakes and stiffening ring under the flared cap.
    for z,r,h,mat in [(1.612,8.1,.12,'ink'),(1.742,8.075,.131,'alloy'),(5.96,8.13,.155,'steel')]:
        b.cyl(mat,x,y,z,r,h,40)
    for j in range(12):
        angle=(j+.5)*pi/12
        u=cos(angle)
        v=sin(angle)
        b.bar('steel',(x+u*8.,y+v*8.,5.94),(x+u*10.31,y+v*10.31,D-2.25),.255,.53)
    for j in (2,9,12,16):
        angle=tau*j/40
        u=cos(angle)
        v=sin(angle)
        b.bar('steel',(x+u*8.02,y+v*8.02,1.54),(x+u*8.02,y+v*8.02,5.98),.074)
    # Parallel downcomers over rolling shoes, swept round to clear the shoulder.
    for i,(a,r) in enumerate(((.72,.195),(.775,.098))):
        ca,sa=cos(a),sin(a)
        path=[(x+ca*t,y+sa*t,h) for t,h in [(10.81,7.88),(10.81,6.34),(10.48,5.91),(8.83,5.48),(8.47,5.11),(8.47,1.14),(8.76,.89),(9.15,.81)]]
        for p,q in zip(path,path[1:]):b.bar('alloy' if not i else 'ochre',p,q,r*2,n=8)
        for p in (1.5,2.87,4.94):
            b.cyl('steel',x+ca*8.47,y+sa*8.47,p,r+.058,.156,8)
            b.bar('steel',(x+7.9*ca,y+7.9*sa,p),(x+8.51*ca,y+8.51*sa,p),.155)
    if x<0:
        # Discoloured steel around the old scaffolding foot.
        for a in (1.55,1.71):
            ca,sa=cos(a),sin(a)
            b.bar('oxide',(x+7.93*ca,y+7.93*sa,3.33),(x+8.32*ca,y+8.32*sa,3.33),.65,n=10)
            b.bar('ink',(x+8.25*ca,y+8.25*sa,3.33),(x+8.47*ca,y+8.47*sa,3.33),.395,n=8)

def pontoon(b,x,az):
    """Welded ballast boxes, clipped ends on both rakes."""
    dy=HULL_Y*.5-2.5
    profile=[(-10.5,-dy+5.),(-5.5,-dy),(5.5,-dy),(10.5,-dy+5.),(10.5,dy-5.),(5.5,dy),(-5.5,dy),(-10.5,dy-5.)]
    z=D-HULL_H
    for i,(scale,dz) in enumerate(((.877,0.),(1.,1.5),(1.,7.8),(.96,9.))):
        q=b.verts([(x+u*scale,v*scale,z+dz) for u,v in profile])
        if i:b.band('boot',p,q)
        else:b.face('boot',reversed(q))
        p=q
    b.face('boot',p)

def knee(b,x,y,front):
    # Two splayed stiffener plates pick up the overhanging deck rim.
    for t in SIDES:
        def pos(a,h):
            return (x+.32*t,y-a,h) if front else (x-a,y+.32*t,h)
        b.bar('steel',pos(4.,D-3.02),pos(.26,D-1.46),.125,.24)
        b.poly('deck',[pos(.4,D-1.59),pos(4.,D-3.015),pos(4.,D-1.55)])
    b.box('ink',(x,y,D-1.23),(.81,.22,.72) if front else (.22,.81,.72))

def catwalk_end(b,x,y,s,brace=True):
    """Pipe hoop and splash fender hanging below a rated roller fairlead."""
    b.box('steel',(x,y,D+.174),(3.65,.96,.352))
    for t in SIDES:
        b.cyl('boot',x+1.177*t,y,D+.704,.29,.82,10)
        b.cyl('tin',x+1.177*t,y,D+1.09,.346,.14,10)
    b.bar('alloy',(x-1.17,y,D+.678),(x+1.17,y,D+.678),.367,n=10)
    b.box('steel',(x,y+.61,D-.72),(3.24,.25,1.89))
    b.box('ink',(x,y+.754,D-.747),(2.83,.08,1.39))
    b.box('alloy',(x,y+.826,D-.347),(2.89,.08,.11))
    if brace:
        for t in SIDES:
            b.bar('steel',(x+1.15*t,y-3.55,D-2.66),(x+1.15*t,y+.81,D-1.58),.279)
            b.bar('boot',(x+1.11*t,y+.823,D-.59),(x+1.11*t+.24*s,y+1.05,D-4.01),.173,n=6)
        # Horizontal inflated fender, slightly out of trim on rusted chains.
        p=Vector((x-1.66+.19*s,y+1.03,D-4.21-.17*s))
        q=Vector((x+1.66+.19*s,y+1.03,D-4.21+.17*s))
        b.bar('rubber',p,q,1.56,n=12)
        for t in (.03,.29,.69,.96):
            b.bar('boot',p.lerp(q,t-.024),p.lerp(q,t+.024),1.673,n=12)
        for t in SIDES:
            a,c=(p,q) if t==-1 else (q,p)
            b.bar('rubber',a.lerp(c,-.1),a,1.19,n=12)
            b.bar('oxide',a.lerp(c,-.13),a.lerp(c,-.10),.47,n=8)

def rescue_ring(b,x,y,z):
    b.box('deck',(x,y,z),(.97,.15,1.05))
    n=16
    for i in range(n):
        p,q=[(x+.37*cos(tau*j/n),y+.16,z+.37*sin(tau*j/n)) for j in (i,i+1)]
        b.bar('ivory' if i%4==0 else 'orange',p,q,.156,.17)
    hanging(b,'salt',(x-.43,y+.19,z+.06),(x+.43,y+.19,z+.06),.61,.044,9)

def edge_services(b,az):
    rng=random.Random(SEED*9+az)
    y=HULL_Y/2
    # Stool knees and fascia on the two visible faces.
    b.rolled('ink',(0,y-.064,D-.394),(HULL_X,.203,.19))
    b.rolled('alloy',(0,y-.033,D-.188),(HULL_X,.213,.16))
    b.box('steel',(0,y-.148,D-1.67),(HULL_X-.19,.28,.167))
    b.box('alloy',(0,y-.094,D-1.497),(HULL_X-.28,.082,.068))
    for s in SIDES:
        b.box('deck',(s*(HALF-.21),0,D-.72),(.282,HULL_Y,.432))
        b.box('alloy',(s*(HALF-.21),0,D-1.611),(.34,HULL_Y,.156))
    for i in range(22):
        x=(i-10.5)*4.99
        b.box('steel',(x,y-.116,D-.94),(.192,.36,1.29))
        b.box('deck',(x,y+.061,D-.96),(.309,.085,1.33))
        for h in (D-.54,D-1.29):
            b.box('alloy',(x,y+.133,h),(.147,.078,.128))
        if i%2==0:knee(b,x,y-.15,True)
    for i in range(23):
        v=(i-11)*4.94
        b.box('steel',(HALF-.14,v,D-.953),(.36,.145,1.41))
        if i%3==0:knee(b,HALF-.14,v,False)
    for s in SIDES:
        b.box('steel',(s*36,0,D-2.59),(2.42,HULL_Y-6.81,.6))
        b.box('steel',(0,s*40,D-2.63),(HULL_X-7,2.82,.79))
    # Access for ballast hatches and the open service perimeter. Offset stair gates.
    for a,c in ((-55.59,-43.94),(-39.04,-6.51),(-4.07,12.92),(14.26,37.12),(42.19,55.41)):
        rail(b,(a,y-.29,D),(c,y-.29,D),1.123,
             'ochre' if a in (-55.59,14.26) else 'alloy',2.17,.062,.17)
    for s in SIDES:
        for v in (-1,1):
            rail(b,(s*(HALF-.26),v*5.1,D),(s*(HALF-.26),v*(y-.3),D),1.12,'alloy',2.19,.062,.18)
        rail(b,(s*(HALF-.22),-y+.24,D),(s*1.87,-y+.24,D),1.12,'alloy',2.47,.061,.12)
        for x0,x1,h in ((4,55,D+.007),(5.11,54.,D+.01)):
            xx=s*(HALF-(4.86 if x0==4 else 1.38))
            b.poly('ochre' if x0==4 else 'cladding',[(xx+dx,v,h) for dx,v in ((-.062,x0),(.062,x0),(.062,x1),(-.062,x1))])
    # Keep everything aft of r=519 at the PAD seats.
    catwalk_end(b,-41.56,y-.464,1,True)
    catwalk_end(b,39.71,y-.464,-1,az!=226)
    for x in ((-53.83,-52.34,52.32,53.88) if az==226 else (-40.07,-38.58,40.32,41.88)):
        b.cyl('ink',x,y-2.699,D+.46,.26,.92,12)
        b.cyl('alloy',x,y-2.699,D+.93,.34,.112,12)
        b.cyl('steel',x,y-2.699,D+.084,.56,.172,12)
    for x in (-15.36,49.12):
        rescue_ring(b,x,y-.19,D+.82)
    # Breather boxes reached from the clear edge path, single hard pipe and return.
    for y1,count in ((-39,2),(-12,1),(9,2),(43,3)):
        for j in range(count):
            yy=y1+j*1.77
            x=HALF-1.38
            b.cyl('cladding',x,yy,D+.61,.257,1.22,10)
            b.cyl('ink',x,yy,D+1.27,.451,.33,10)
            b.cyl('alloy',x,yy,D+1.484,.486,.121,10)
            b.box('steel',(x,yy,D+.13),(1.19,1.283,.27))
        b.box('deck',(x-2.66,y1,D+.072),(2.05,2.11,.161))
        b.box('alloy',(x-2.66,y1,D+.166),(1.78,1.93,.063))
        b.box('steel',(x-2.66,y1,D+.207),(1.69,1.869,.031))
    # Simple downward-pointing outfalls, visually separate from scuppers.
    for x in (-19.8,-18.71,-17.78,30.36):
        z=D-1.06
        b.bar('ink',(x,y-.42,z),(x,y+.36,z),.485,n=10)
        b.bar('alloy',(x,y+.24,z+.02),(x,y+.85,z-.46),.394,n=10)
        b.cyl('steel',x,y+.806,z-.707,.195,.648,10)
        b.cyl('ink',x,y+.806,z-1.027,.259,.1,10)
    for j,x in enumerate((-53.68,-45.57,-35.2,-12.07,-3.69,5.51,32.44,37.34,44.11)):
        b.box('ink',(x,y+.034,D-.91),(.84,.333,.44))
        b.box('steel',(x,y+.167,D-.808),(.982,.21,.154))
        if j in (0,2,4,7):
            c=(-45.57,-12.07,5.51,44.11)[(0,2,4,7).index(j)]
            for k in range(1+(j in (0,2))):
                hanging(b,'rubber' if not k else 'steel',(x,y+.207,D-.94),(c,y+.204,D-.89),
                        abs(x-c)*rng.uniform(.114,.174)+k*.64,.132-k*.017,16,.103)
    # Slotted closures, bypass feed around the stair access.
    for i in range(16):
        u=(i-7.5)*3.36
        b.box('steel',(HALF+.024,u,D-.827),(.106,.782,.32))
        if i in (1,10,13):
            span={1:6.72,10:10.08,13:6.72}[i]
            hanging(b,'rubber',(HALF+.098,u,D-.813),(HALF+.112,u+span,D-.81),
                    {1:1.315,10:1.731,13:1.18}[i],.129,11)
    for start,end in ((-50,-42),(-37,-23),(-10,3.61),(12.26,18.72),(34.66,38.11)):
        b.bar('pipe',(start,y+.233,D-1.47),(end,y+.233,D-1.47),.192,n=8)
        for j in range(round((end-start)/2.4)+1):
            xx=start+j*(end-start)/round((end-start)/2.4)
            b.box('steel',(xx,y-.07,D-1.47),(.114,.71,.19))
        for xx in (start,end):
            b.bar('alloy',(xx-.076,y+.233,D-1.47),(xx+.076,y+.233,D-1.47),.346,n=8)
            b.bar('pipe',(xx,y+.233,D-1.47),(xx,y-.46,D-1.47),.213,n=8)

def west_cheek(b):
    """The port return on 260 catches the copper break. Rolled flanges,
    overboard scuppers, a patched bilge line and a slack shore feed."""
    x=-HALF
    rng=random.Random(SEED+710)
    b.box('steel',(x+.015,0,D-.39),(.182,119.93,.17))
    b.box('ink',(x+.034,0,D-1.564),(.202,119.96,.224))
    for i in range(21):
        v=5.53*(i-10)
        b.box('deck',(x+.076,v,D-1),(.405,.248,1.372))
        b.box('alloy' if i%5 else 'bleed',(x-.14,v,D-.83),(.071,.395,.91))
        if i%3==1 or i in (9,11,15):
            for s in SIDES:
                u=v+s*.251
                b.bar('steel',(x+.026,u,D-1.53),(x+3.7,u,D-2.87),.234,.174)
                b.poly('boot',[(x+.018,u,D-1.57),(x+3.65,u,D-2.88),(x+3.65,u,D-1.57)])
        if i in (4,11,12,15,18):
            b.box('cladding',(x-.031,v-1.74,D-1.19),(.288,2.42,.54))
            b.box('steel',(x-.22,v-1.74,D-1.43),(.183,2.71,.14))
    for v,w in ((-18.12,1.27),(8.6,.85),(24.87,1.67),(47.7,1.1),(52.6,1.42)):
        # The face of the cladding is at -55.70.
        b.box('bleed',(x+.075,v,D-.54),(.473,w+.34,.432))
        b.box('ink',(x-.195,v,D-.53),(.18,w,.34))
        b.box('alloy',(x-.29,v,D-.348),(.26,w+.36,.107))
        b.box('steel',(x-.061,v,D-.858),(.383,.129,.467))
        for j in range(12):
            u=v+rng.uniform(-.72,.64)*w
            r=rng.uniform(.046,.185)
            h=rng.uniform(.23,.82)
            b.poly('bleed' if j%3 else 'oxide',[(x+.298-j*.001,u+dy,D-.81-dz*h) for dy,dz in
                    ((-r,.0),(-r*.87,.53),(-r*.41,1.),(.15*r,.96),(r*.78,.35),(r,.0))])
    for v,end in ((11.11,25.12),(31.43,38.39),(38.39,49.72),(-19.14,-8.56)):
        for u in (v,end):
            b.box('deck',(x-.191,u,D-.84),(.46,.739,.621))
            b.box('steel',(x-.479,u,D-.78),(.203,.587,.181))
        hanging(b,'boot',(x-.45,v,D-.87),(x-.45,end,D-.87),
                (end-v)*rng.uniform(.12,.22),.155,12)
        if v in (11.11,31.43):
            hanging(b,'steel',(x-.49,v,D-.92),(x-.49,end,D-.97),
                    (end-v)*.26,.098,12)
    for v,end in ((-25.39,-6.82),(13.59,31.7),(43.68,54.2)):
        b.bar('pipe',(x-.15,v,D-1.389),(x-.15,end,D-1.389),.194,n=8)
        for i in range(6):
            u=v+(end-v)*i/5
            b.box('steel' if i%2 else 'bleed',(x+.04,u,D-1.39),(.63,.118,.302))
        for u in (v,end):
            b.bar('alloy',(x-.15,u,D-1.389),(x+.47,u,D-1.39),.26,n=8)
            b.bar('steel',(x-.15,u-.107,D-1.389),(x-.15,u+.107,D-1.389),.34,n=8)
    # Port service edge, an open apron with the tank access covers kept clear.
    for u,v,n in ((-53.61,51.73,2),(-53.9,12.62,1),(-54.13,-22.79,3)):
        for j in range(n):
            h=rng.uniform(.78,1.33)
            y=v-1.47*j
            b.box('steel',(u,y,D+.097),(1.18,1.199,.201))
            b.tube('deck' if j else 'upper',u,y,[(D+.19,.27),(D+h,.259,'ink'),
                (D+h+.06,.436),(D+h+.29,.47,'alloy'),(D+h+.382,.397)],10)
    for u,v,w in ((-43.1,41.5,3.58),(-43.1,32.2,2.46),(-37.7,35.2,3.7),(-51.,-26.6,2.18)):
        b.rolled('steel',(u,v,D+.153),(w,2.19,.318))
        b.rolled('alloy',(u,v,D+.331),(w+.193,2.38,.092))
        b.rolled('deck',(u,v,D+.407),(w-.125,2.06,.113))
        for s in SIDES:
            b.box('ink',(u+s*(w*.5-.27),v,D+.482),(.106,2.26,.155))
    # Worn corner markings delineate the patch for a landed service frame.
    for u in (-32.3,3.4):
        for v in (5.08,24.29):
            for j in (0,1):
                a=1 if u<0 else -1
                c=1 if v<10 else -1
                step=rng.uniform(2.75,6.32)
                if not j:
                    c=0
                else:a=0
                for k in range(6):
                    f=k/6
                    l=(k+rng.uniform(.48,1.01))/6
                    b.poly('ochre' if k%4 else 'salt',[(u+a*step*t+c*w,v+c*step*t+a*w,D+.008+.003*j)
                          for t,w in ((f,-.12),(f,.099),(l,.112),(l,-.088))])
    for u in (-31.2,2.38):
        for v in (6.17,12.0,17.44,23.18):
            b.box('boot',(u,v,D+.049),(.83,.96,.112))
            b.cyl('alloy',u,v,D+.117,.293,.052,8)
            b.cyl('ink',u,v,D+.148,.209,.044,8)

def stair_weather(b,az):
    """Runoff from the deck cantilever down to the shell belt. Survey
    stripes at the stair returns let the launch crew read a rolling waterline."""
    x=36 if az==226 else -36
    rng=random.Random(az+171)
    a0=2.18 if az==260 else 1.16
    for a in (a0,a0+.132,a0+.169):
        # The original column has forty welded flats. Match their radius.
        for k in range(7):
            u=a+rng.uniform(-.074,.062)
            w=rng.uniform(.012,.042)
            h=rng.uniform(1.5,4.64)
            prev=None
            for j in range(9):
                f=j/8
                t=u+.005*sin(j)
                r=w*(1.-.74*f)*rng.uniform(.75,1.18)
                vec=[]
                for ang in (t-r,t+r):
                    radius=8.02*cos(pi/40)/cos((ang%(tau/40))-pi/40)+.009+.0008*k
                    vec.append((x+radius*cos(ang),40+radius*sin(ang),5.89-h*f))
                q=b.verts(vec)
                if prev:b.face('bleed' if k%4 else 'ochre',(*q,*prev[::-1]))
                prev=q
    a=2.52 if az==260 else .83
    for j in range(5):
        z=1.97+j*.579
        p,q=[(x+8.077*cos(a+delta),40+8.077*sin(a+delta),z) for delta in (-.09,.09 if j%2 else .155)]
        b.bar('ochre' if j<2 else 'upper',p,q,.066,.118)
    # Rail sections changed following a knock. Leave large faces behind in shade.
    for u,h in ((x+4.5,4.52),(x-4.5,1.53)):
        b.box('yellow',(u,50.24,h+.17),(2.07,.115,.218))
        b.box('salt',(u-.47,50.311,h+.166),(.518,.031,.142))
        b.bar('tread',(u-.98,50.251,h+.98),(u+.98,50.251,h+.98),.119)
    for k in (0,1):
        s=1 if not k else -1
        yy=49.651-.60*s
        b.bar('tread',(x-3.48*s,yy,2.576+k*2.99),
              (x+3.48*s,yy,5.566+k*2.99),.11)
        # Patch of pale anti-slip paint on the outer third of the flight.
        for step in (0,1,2,3,4,7,13,14,15):
            t=step/16.
            u=x+(2*t-1)*3.48*s
            z=1.47+2.99*(k+t)
            b.bar('tread' if step!=7 else 'yellow',(u,yy,z-.085),
                  (u+.427*s,yy,z+.103),.037,.145)

def inside_quay(b,az):
    """S2 sees the underside through the west cargo door.
    S1 sees these edges in perspective either side of the tower.
    """
    rng=random.Random(SEED+az)
    y=-HULL_Y/2
    b.box('steel',(0,y+.131,D-.49),(HULL_X,.372,.17))
    b.box('alloy',(0,y+.116,D-1.62),(HULL_X-.14,.398,.148))
    if az not in VISIBLE_INSIDE:return
    for s in SIDES:
        # Landings at 80 and 100 occupy a 7.6 m gate.
        start=4.67 if az in (80,100) else .0
        rail(b,(s*start,y+.42,D),(s*(HALF-.31),y+.42,D),1.19,
             'ochre' if (az+s)%7==0 else 'alloy',3.25,.087,.21)
        for i in range(6):
            x=s*(4.8+i*9.2)
            b.box('steel',(x,y+.135,D-1.02),(.292,.42,1.225))
            b.bar('steel',(x,y+.23,D-1.36),(x,y+5.01,D-2.91),.354,.415)
        for j in (0,1):
            x=(rng.choice((14.,19.,23.,27.)) if j==1 else 48.8)*s
            b.box('deck',(x,y+.358,D+.16),(2.7,1.22,.37))
            for t in SIDES:
                b.cyl('steel',x+.77*t,y+.49,D+.724,.327,1.012,8)
                b.cyl('ochre',x+.77*t,y+.49,D+1.24,.398,.142,8)
        x=36*s
        b.box('steel',(x,y+1.9,D-2.15),(14.61,4.61,.76))
        b.box('deck',(x,y+3.6,D-2.64),(14.33,3.95,.31))
        b.bar('steel',(x,y+8.47,6.66),(x,y+.655,D-2.015),1.35,.91)
        b.cyl('ink',x,-40,1.55,8.126,.23,20)
        b.cyl('cladding',x,-40,1.727,8.08,.11,20)
    # A guided hose bend outside the sheltered receiving station.
    side=1 if az%30==0 else -1
    x=.555*HALF*side
    hanging(b,'rubber',(x-10.73,y-.12,D-.824),(x+8.01,y-.073,D-.819),
            rng.uniform(2.28,4.86),.206,10,-.27)
    if az in (0,20,100,120,300):
        for s in SIDES:
            b.box('deck',(x+s*4.94,y-.12,D-1.44),(1.92,.81,1.69))
            b.box('ink',(x+s*4.94,y-.29,D-2.72),(1.59,.61,3.25))
        b.box('steel',(x,y-.72,D-.69),(12.1,1.86,.53))
        rail(b,(x-6.,y-1.54,D-.51),(x+6.,y-1.54,D-.51),1.16,'ochre',2.3,.074)
        for s in SIDES:
            b.bar('steel',(x+s*4.16,y-1.41,D-.76),(x+s*4.16,y+4.2,D-3.06),.31)

def basin_face(b,az,L):
    """Inside diaphragms of the surge chambers, facing the far gaps."""
    y=INNER-base.WALL_R
    for j in range(10):
        a=L/10
        x=(j-4.5)*a
        b.box('steel',(x,y+.22,base.WALL_TOP-.74),(a-.082,.48,.78))
        b.box('deck',(x,y+.225,base.WALL_TOP-4.98),(a-.027,.53,.62))
        b.box('boot',(x-.468*a,y+.26,4.),(.89,.55,7.58))
        if (j+az//10)%7==0:
            b.box('cladding',(x,y+1.6,base.WALL_TOP+.55),(3.12,2.71,1.16))
            b.box('deck',(x,y+1.58,base.WALL_TOP+1.141),(3.58,2.83,.15))

def elbow(b):
    b.box('cladding',(0,0,U-1),(16,14,2))
    b.box('deck',(0,0,U-.17),(16.17,14.16,.337))
    b.box('steel',(0,0,U-1.91),(16.12,14.1,.23))
    pier(b,0,U-.35)
    rail(b,(7.86,-6.88,U),(7.86,6.88,U),1.16,'ochre',2.13,.087,.27)
    for s in SIDES:
        for t in SIDES:
            rail(b,(s*3.136,t*6.88,U),(s*7.86,t*6.88,U),1.16,'alloy',1.78,.079,.21)
            b.bar('steel',(s*6.35,t*6.38,U-1.89),(s*1.96,t*3.19,U-4.04),.57)
            b.box('alloy',(s*4.49,t*6.79,U-.835),(.243,.811,1.334))
            b.box('alloy',(s*7.35,t*6.79,U-.835),(.243,.811,1.334))
        rail(b,(-7.84,s*3.15,U),(-7.84,s*6.88,U),1.16,'alloy',1.82,.084,.20)
        b.box('ink',(-7.93,s*2.89,U-1.045),(.63,.56,1.92))
        b.box('steel',(6.4,4.*s,U+.78),(1.73,1.91,1.58))
        b.box('cladding',(6.4,4.*s,U+1.611),(1.82,2.03,.16))
        b.box('alloy',(5.51,4.*s,U+.82),(.096,1.56,1.29))
        b.box('ochre',(5.45,4.*s,U+1.068),(.041,.83,.398))
    b.box('alloy',(6.41,0,U+.29),(1.16,4.8,.59))
    for s in SIDES:
        b.bar('pipe',(6.41+s*.25,-3.44,U+.616),(6.41+s*.25,3.44,U+.616),.247,n=8)

def hull(ctx,az):
    b=Batch(ctx)
    b.box('deck',(0,0,D-.24),(HULL_X,HULL_Y,.48))
    if az in NEAR_FLOATS:
        for i,face in enumerate(b.f):
            if all(b.v[k][2]>D-.01 for k in face):
                b.mi[i]=b.slots.setdefault('west' if az==260 else 'apron',len(b.slots))
    b.box('cladding',(0,0,D-1.1),(HULL_X-.6,HULL_Y-.56,1.25))
    b.box('steel',(0,0,D-2.04),(HULL_X-5,HULL_Y-5,.66))
    for s in SIDES:
        pontoon(b,s*36,az)
        for t in SIDES:
            spar(b,az,s*36,t*40,t>0)
            b.bar('boot',(s*36,t*37,-11.45),(s*36,t*5,7.9),2.,n=8)
            b.bar('steel',(s*36,t*38,-10.4),(s*7,t*38,8.1),1.75,n=8)
    column_details(b,az)
    island_fittings(b,az)
    if az in NEAR_FLOATS:
        edge_services(b,az)
        girder_stock(b,az)
        stair_weather(b,az)
        if az==260:west_cheek(b)
    else:inside_quay(b,az)
    b.save('Ballast %03d'%az,base.polar(az,R,0),-radians(az))


def pier(b,x,z,near=False,staging=False):
    """Raked legs on a submerged shoe. A single walkdown on the SW link."""
    b.rolled('cladding',(x,0,z-1.95),(5.81,7.58,.66))
    b.rolled('steel',(x,0,z-2.32),(5.92,7.76,.137))
    b.box('boot',(x,0,-4.8),(11,15,5))
    for s in SIDES:
        for t in SIDES:
            low=Vector((x+s*3,t*5,-2.6))
            high=Vector((x+s*1.81,t*3,z-2.18))
            b.bar('boot',low,high,1.04,n=12)
            if near and t==1 and s==(-1 if staging else 1):
                # Later repair strut runs to a saddle above the base splice.
                f=.23 if staging else .284
                foot=Vector((x-s*3,t*5,-2.6)).lerp(Vector((x-s*1.81,t*3,z-2.18)),f+.058)
                head=high.lerp(low,.094 if staging else .162)
                b.bar('cladding' if staging else 'bleed',foot,head,.471,n=10)
                for joint in (head,foot):
                    b.cyl('steel',*joint,.695,.488,10)
                    b.cyl('bleed',joint.x,joint.y,joint.z-.22,.709,.132,10)
            else:b.bar('steel',(x-s*2.74,t*4.56,.13),high,.38,n=8)
            b.bar('steel',(x+s*2.74,-t*4.56,.13),high,.35,n=8)
            # Round compression seats over tube tops. Same taper for the elbows.
            b.cyl('ink',*high[:2],high.z-.20,.74,.5,10)
            b.box('rubber',(x+s*1.72,t*2.82,z-1.565),(1.3,.69,.17))
            if near:
                for f,w,l,m in ((.24,1.139,.24,'oxide'),(.34,1.10,.37,'cladding'),(.92,1.185,.34,'steel')):
                    u=low.lerp(high,f)
                    v=(high-low).normalized()*l*.5
                    b.bar(m,u-v,u+v,w,n=12)
                if s>0:b.bar('alloy',(x+s*2.57,t*4.37,1.13),(x-s*2.57,t*4.37,1.13),.228)
                b.bar('steel',(x+s*1.83,t*2.82,z-2.74),(x+s*2.76,t*3.66,z-2.25),.25)
    if not near:return
    # A staggered pair of drain lines and weathered clamps visible through
    # the open trestle. One crosses to an infill lug on the older pipe.
    if not staging:
        for j in (0,1):
            a=(x-2.38+j*.38,3.77,z-2.05)
            c=(x-3.36+j*.38,5.12,1.17+j*.56)
            b.bar('pipe' if not j else 'alloy',a,c,.262-.088*j,n=8)
            for f in (.11,.67,.896):
                p=Vector(a).lerp(Vector(c),f)
                b.cyl('steel',*p,.202,.147,8)
                b.bar('steel',p,(p.x+.92,p.y-.31,p.z),.1)
    # Painted bearing cheeks and clipped horizontal lines for services.
    for t in SIDES:
        b.box('deck',(x,3.91*t,z-1.91),(5.98,.44,.29))
        b.box('steel',(x,4.14*t,z-1.93),(5.98,.1,.084))
        for j in range(6):
            b.box('alloy',(x+(j-2.5)*1.025,3.84*t,z-1.89),(.12,.29,.63))
        b.box('ochre',(x-1.962*t,4.197*t,z-1.91),(.82,.05,.24))
    if staging:
        # Short, guarded landing and ladder on the outboard face.
        b.box('steel',(x,4.42,z-1.968),(8.48,1.72,.30))
        for t in SIDES:
            b.bar('steel',(x+1.85*t,3.3,z-3.755),(x+4.05*t,5.18,z-2.089),.21)
            rail(b,(x+t*4.16,3.81,z-1.875),(x+t*4.16,5.24,z-1.875),1.14,'ochre')
        rail(b,(x-4.16,5.24,z-1.875),(x+4.16,5.24,z-1.875),1.14,'ochre',1.57,.071,.184)
        for t in SIDES:
            b.bar('steel',(x+1.72+t*.382,5.27,z-1.31),(x+2.74+t*.382,5.65,.41),.12)
        for i in range(22):
            f=i/22.
            b.box('alloy',(x+1.72+1.02*f,5.27+.38*f,z-1.48-(z-2)*f),(.86,.072,.072))
        b.box('boot',(x+2.55,4.75,1.225),(1.89,2.42,.28))
        b.box('alloy',(x-2.45,4.183,z-1.38),(1.49,.68,1.08))
        b.box('steel',(x-2.45,4.19,z-.807),(1.58,.77,.119))

def junction(b,x,y,z,high):
    """Pairs of cheek plates, one under each chord, capped with splice strips."""
    side=1 if y>0 else -1
    for up in SIDES:
        d=1.37 if up==1 else -1.45
        w=.56 if up==high else .255
        pt=[(x+u*w,y+side*.132,z+d-up*v) for u,v in
            ((-1,-.094),(-1,.108),(-.42,.374),(.42,.374),(1,.108),(1,-.094))]
        b.poly('steel',pt)
        if side==1:
            for t in SIDES:
                b.box('alloy',(x+t*.36*w,y+.146,z+d-.116*up),(.081,.04,.081))
    b.box('alloy',(x,y,z-.14),(.281,.295,.26))
    b.box('steel',(x,y,z-1.41),(.71,.373,.39))

def link_detail(b,count,bay,point):
    """Expansion bellows, slack feeder runs, field splices. Open centre span."""
    rng=random.Random(SEED+226)
    for s in SIDES:
        y=s*(B-.12)
        for j in range(count+1):
            x=j*bay
            junction(b,x,y,point(x,0,0)[2],1 if j%2 else -1)
            if j==count:break
            for k in (1/3,2/3):
                b.box('steel',point(x+bay*k,y,.68),(.065,.096,1.38))
            if not j%4:
                b.box('alloy',point(x,y,1.36),(.54,.294,.278))
                b.box('deck',point(x,y,.2),(.427,.31,.58))
        b.bar('ink',point(0,y,-.134),point(count*bay,y,-.134),.168,.232)
        b.bar('alloy',point(0,y,-1.345),point(count*bay,y,-1.345),.26,.081)
    # Small changes of section instead of a single continuous highlight.
    for a,bay_end,m in [(0,5,'ink'),(5,9,'alloy'),(9,17,'steel'),(17,count,'deck')]:
        b.bar(m,point(a*bay,B-.11,1.483),point(bay_end*bay,B-.11,1.483),.212,.039)
    for j in range(count):
        x=j*bay
        b.bar('steel',point(x,-B+.14,-1.45),point(x,B-.14,-1.45),.143,.185)
        b.bar('ink',point(x,(-1)**j*(B-.14),-1.45),point(x+bay,(-1)**(j+1)*(B-.14),-1.45),.096)
        # Utilities run below the road and kick over at expansion joints.
        if j%3==0:
            b.box('alloy',point(x,-B+.62,-.66),(.235,.786,.97))
        if j%2==0:
            end=min(x+2*bay,bay*count)
            drop=rng.uniform(.28,.57)
            hanging(b,'rubber',point(x,B-.22,-.27),point(end,B-.22,-.27),drop,.086,9)
            if j in (4,18,22,24):
                hanging(b,'steel',point(x,B-.18,-.29),point(end,B-.18,-.29),drop*1.32,.101,10,.07)
        if j in (0,6,20,25):
            b.box('steel',point(x+bay*.5,0,-.224),(.64,5.75,.33))
            b.box('rubber',point(x+bay*.5,.0,.018),(.14,5.26,.077))
            for s in SIDES:
                b.box('deck',point(x+bay*.5,s*2.72,.359),(.916,.637,.763))
                b.box('cladding',point(x+bay*.5,s*2.72,.754),(1.,.715,.09))
                b.box('ochre',point(x+bay*.5,s*3.043,.462),(.34,.029,.20))
                hanging(b,'rubber',point(x+.08,s*3,-1.45),point(x+bay-.08,s*3,-1.45),
                        rng.uniform(.56,.89),.092,10,.063)
    b.bar('steel',point(0,-B+.6,-.844),point(bay*count,-B+.6,-.844),.263,n=8)
    for j in (1,8,21,25):
        x=j*bay
        b.box('steel',point(x,B-.125,1.564),(.186,.211,.338))
        b.box('alloy',point(x,B-.105,1.755),(.375,.28,.15))

def conduit(b,count,bay,point):
    """Ballast data and two flexible water feeds under the western link.
    Shallow sag between clips and longer loops at the three field splices.
    """
    rng=random.Random(SEED+794)
    for j in range(count+1):
        x=j*bay
        z=point(x,0,0)[2]
        short=rng.uniform(.43,1.63)
        s=B+.034
        # Strip the paint at the top connection and follow the face of the web down.
        b.poly('bleed',[(x+dx,s-.089,z+1.15-short*f) for dx,f in
                       ((-.059,0),(.055,0),(.062,.27),(.039,.84),(.011,1),(-.031,.44))])
        if j==count:break
        # Stand-offs fixed to the splice strap.
        b.box('alloy' if j%3 else 'bleed',(x,s+.075,z-1.627),(.13,.49,.53))
        for k in range(2 if j<7 or 18<=j<23 else 1):
            y=s+.063+k*.164
            depth=-1.69-k*.13
            sag=rng.uniform(.117,.321)
            if j in (3,4,10,17,22,23):sag*=2.89
            mat='steel' if k else 'boot'
            hanging(b,mat,point(x,y,depth),point(x+bay,y,depth),sag,.139,5,.036)
        if j in (2,4,9,13,14,20,23):
            # Extra fasteners on the newer tie plates. A short return of oxide.
            b.box('deck',(x,s+.077,z-.31),(.532,.166,.693))
            b.box('ochre' if j%2 else 'steel',(x,s+.167,z-.31),(.247,.046,.296))
            b.bar('bleed',(x,s+.14,z-.656),(x+.025,s+.102,z-1.483),.083)
        elif j in (1,7,8,19):
            b.box('boot',(x,s+.12,z-1.51),(1.33,.17,.48))
            b.box('alloy',(x+.17,s+.248,z-1.51),(.51,.114,.31))
    # The end brackets carry the rising returns into the bridgehead.
    for x in (0,bay*count):
        b.box('deck',point(x,B+.10,-1.375),(.49,.51,1.18))


# The bulbs behind the extra storm lip still draw the same power.
SHIELDED={(0,2),(20,0),(20,1),(40,1),(80,2),(100,0),(100,1),(120,2),
          (200,2),(226,0),(300,2),(340,0)}
def marker(b,x,y,z,dark,hood):
    b.box('steel',(x,y,z+.256),(.53,.51,.19))
    b.cyl('ink',x,y,z+.161,.25,.106)
    b.cyl('ink' if dark else 'lamp',x,y,z,.145,.278)
    b.cyl('steel',x,y,z-.145,.162,.047)
    if hood:b.cyl('steel',x,y,z+.116,.171,.118,10)

def crossing(ctx,key,p,q):
    b=Batch(ctx)
    dx,dy,dz=Vector(q)-Vector(p)
    length=hypot(dx,dy)
    count=max(4,round(length/12)*2)
    bay=length/count
    z0=p[2]
    def height(x):return z0+dz*x/length
    def point(x,y,h):return (x,y,height(x)+h)
    def chord(m,y,h,w,depth):
        b.bar(m,point(0,y,h),point(length,y,h),w,depth)
    chord('road',0,-.115,2*B-.3,.23)
    for s in SIDES:
        y=s*(B-.12)
        chord('steel',y,1.37,.214,.207)
        chord('steel',y,-1.45,.31,.28)
        chord('alloy',y,.695,.061,.056)
        for j in range(count):
            x=j*bay
            low,high=(-1.45,1.37)[::(-1)**j]
            b.bar('steel',point(x,y,low),point(x+bay,y,high),.15,.194)
            b.box('steel',point(x,y,-.02),(.133,.125,2.82))
        b.box('steel',point(length,y,-.02),(.136,.123,2.82))
    for j in range(count+1):
        mat='steel'
        if key==226:
            if j in (2,3,7,9,10,11,15,18,20,23):mat='undercoat'
            elif j in (4,8,14,16,17,21,24):mat='boot'
        b.box(mat,point(j*bay,0,-.47),(.27,2*B,.52))
    for t in SUPPORTS.get(key,()):
        x=round(t*count)*bay
        pier(b,x,height(x),key==226,(key==226 and t<.5))
    if key==226:
        link_detail(b,count,bay,point)
        conduit(b,count,bay,point)
    if isinstance(key,int):
        for j,t in enumerate(MARKER_BAYS):
            # The lamps fasten to the lower chord, slightly off the splice.
            x=round((t+.044*sin(1.6*key+j*1.78))*count)*bay+.46
            marker(b,x,B,height(x)-1.74,(key,j) in DARK_BULBS,(key,j) in SHIELDED)
    b.save('Link '+str(key),(*p[:2],0),atan2(dy,dx))


def bridges(ctx):
    for a,az in enumerate(base.RING_AZ):
        if az==260:continue
        next_az=base.RING_AZ[(a+1)%len(base.RING_AZ)]
        crossing(ctx,az,base.polar(az,R,U,HALF),base.polar(next_az,R,U,-HALF))
    p,q=base.SPUR
    crossing(ctx,'E',p,(q[0]-8,q[1],q[2]))
    b=Batch(ctx)
    elbow(b)
    b.save('East elbow',(*q[:2],0))
    for az,s in ((80,1),(100,-1)):
        crossing(ctx,'E'+str(az),(q[0],s*7,q[2]),base.polar(az,R-HULL_Y/2+3,U))

def build():
    """Add the 75 RING meshes. No dependency on other trades or their proxies."""
    col=bpy.data.collections.new('RING')
    bpy.context.scene.collection.children.link(col)
    ctx=col,finishes()
    for az in base.WALL_AZ:wall(ctx,az)
    for az,xyz in zip(base.BEACON_AZ,base.BEACONS):mast(ctx,az,xyz)
    for az in base.RING_AZ:hull(ctx,az)
    bridges(ctx)
