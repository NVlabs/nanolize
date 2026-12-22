"""Still open • equipment left at the pass, 18:42.
Coordinates in metres. Turned sections are (radius mm, height mm, optional material index).
Local +Z is up on the counter. On hanging tools it points to the hook.

Assembly notes
  * build() is the assembly order. World positions use b (base), turned parts use s (shared).
  * Hook positions and the resting bowl of the skimmer are surveyed. pendulum()
    is used both for the keys and for sampling the inertial trajectory at release.
  * pot_history() projects the stains and three beaded wakes onto the actual dents.
  * folded_towel() uses an accordion section, metric UVs and a local drape function.
    Adjust the profile before generating the edging, stitching and nap.
  * batch_details() merges small parts within each prop before lift_hems()
    keys the sewn layers together and last_rinse() checks where the drops land.
    Inventory counts refer to pieces before batching.
"""
from math import sin, cos, pi, tau, sqrt, exp
from mathutils import Vector, Matrix
import random
import bpy
import base as b
import shared as s
import craft

# Deterministic variations. All poses are keyed at construction.
SEED=861842
BAMBOO_SEED=108
SAUCE_SEED=710
COTTON_SEED=8064
SCRAP_SEED=3987
GRAVITY=9.81
FPS=24
HOOK_LOW=Vector((0,-.002,-.045))
GRID_ROT=.52
DRIP_SEED=4344

# Local placements on the sill. The second hook is along the same lintel.
LADLE_HOOK_X=.788
WEST_TRAY=((-.875,-.179),-.089,.449,.203)
EAST_TRAY=((.731,-.075),.074,.333,.246)
JARS=((-.152,.024),(-.026,-.027),(.134,.027))
CRUETS=((-.063,-.004),(.056,.043))
SAUCERS=4
DISHES=((-1.379,-.351),(.747,-.338),(.61,-.27))
LOOSE_LIDS=((-.95,-.34,.045),(-.578,-.367,.053),(.875,-.279,.041))
GARNISH=(13,19,17)
SLIPS=((-.39,-.404,-.221),(-1.344,-.438,.27))

WIRES=21  # each way
TIES=11
N_TOOLS=15
BUBBLES=22
CONDENSATION=109
DRIPS=(-1,9,14,31,45,57,62,78,92,109,118,126)
LINT=48
FIBRES=1630
SCRAPS=25
RICE=21
MARKS=31
COINS=7
Z=b.SILL_Z
O=s.ZERO
P='PASS_'

def root(n,pos=O,rot=O,parent=None):
    return s._obj(P+n,None,pos,rot,parent,C)

def turn(n,pr,section,materials,pos=O,rot=O,N=36,warp=None):
    profile=[(.001*r,.001*z,*k) for r,z,*k in section]
    return s._turn(P+n,profile,[M[m] for m in materials.split()],pos,rot,pr,C,N,warp)

def wire(n,pr,m,points,r,loop=False,res=1):
    w=s._wire(P+n,pr,M[m],points,r,loop)
    w.data.bevel_resolution=res
    return w

def circle(n,pr,m,p,R,r,N=40,rot=O):
    w=wire(n,pr,m,[(R*cos(tau*i/N),R*sin(tau*i/N),0) for i in range(N)],r,True)
    w.location=p
    w.rotation_euler=rot
    return w

def disc(n,pr,m,p,r,h,rot=O,N=24):
    return s._disc(P+n,pr,M[m],p,r,h,rot,N)

def box(n,pr,m,p,size,bevel=.001,rot=O):
    return s._box(P+n,pr,M[m],p,size,bevel,rot)

def pearl(n,pr,m,p,a,y=None,z=None,rot=O):
    tiny=max(a,y or a,z or a)<.0055
    key=(m,tiny)
    if key not in BEADS:
        rings=2 if tiny else 3
        ob=turn(n,pr,[(1000*cos(j*pi/(2*rings)) if abs(j)<rings else 0,1000*sin(j*pi/(2*rings))) for j in range(-rings,rings+1)],m,p,rot,7 if tiny else 12)
        BEADS[key]=ob.data
    else:
        ob=s._obj(P+n,BEADS[key],p,rot,pr,C)
    ob.scale=(a,y or a,z or a)
    return ob

def finishes():
    def add(k,color,rough,metal=0,grain=54,depth=.00014,stretch=(1,1,1),wear=None,coat=0,var=.53):
        M[k]=s._mat(P+k,color,rough,metal,grain,depth,stretch,wear,coat,var)
    add('pewter','#AAA699',.31,.79,41,.00015,(1,1,5),'#63513B')
    add('steel','#CACBCC',.235,.89,74,.00009,(1,1,3),'#8C8473')
    add('iron','#504840',.46,.68,30,.00034,wear='#9D653A')
    add('brass','#BC9452',.34,.73,37,.00023,wear='#55513C')
    add('copper','#AC6440',.32,.71,43,.00022,wear='#4C3B30')
    add('twine','#D4BC86',.68,0,180,.00031,wear='#9F7642')
    add('elm','#95552D',.39,0,125,.00025,(1,1,.065),'#513624',.12)
    add('bamboo','#DAAE68',.47,0,112,.00023,(1,1,.13),'#917047')
    add('cane','#B47536',.44,0,143,.00025,(1,1,.11),'#694724')
    add('char','#432F23',.59,0,95,.00029,(1,1,.23),'#18191B')
    for k,h in [('ivory','#DFD8BA'),('celadon','#9BB8A7'),('rust','#8A4629'),('seal',s.SEAL),
                ('ink',s.INK),('jade',s.BOTTLE),('soy','#392219'),('ochre','#BD7835')]:
        add(k,h,.27,0,61,.000076,wear='#70523B' if k in ('jade','seal','rust') else None,coat=.43,var=.34)
    add('biscuit','#A8774F',.79,0,92,.0002)
    add('indigo','#354B63',.77,0,23,.00045)
    add('tea','#997454',.82,0,20,.00048)
    add('weft','#AFAE96',.76,0,64,.00035)
    add('blue yarn','#8391A7',.78,0,398,.00029)
    add('binding','#425671',.76,0,347,.00061,wear='#868578')
    add('rice',s.RICE,.31)
    add('sprout',s.SHOOT,.36)
    add('leaf','#376627',.38)
    add('pulp','#D5BD8A',.73)
    add('stain','#4F2B19',.25,grain=35,depth=.00009)
    M['drop']=craft.broth(P+'water beads',depth_tint=0,oil=0,ripple=0)
    craft.principled(M['drop']).inputs['Roughness'].default_value=.038

def repeat(ob):
    for fc in ob.animation_data.action.fcurves:
        fc.modifiers.new('CYCLES')

def cook_marks(pan):
    # Two sideways knocks below the waterline. Preserve the rolled mouth,
    # front lugs, contact plane and wall thickness on the shared vessel.
    from math import atan2
    for v in pan.data.vertices:
        x,y,z=v.co
        if z<.049 or z>.332: continue
        a=atan2(y,x)
        d=-.0104*exp(-((z-.197+.049*(a+1.869))/.049)**2-((a+1.869)/.179)**2)
        d-=.0087*exp(-((z-.136)/.046)**2-((a+2.749)/.141)**2)
        v.co.x+=d*cos(a)
        v.co.y+=d*sin(a)
    pan.data.update()
    # Deposits on aluminium follow the hot spots of the ring burner.
    silver=pan.data.materials[0]
    p=craft.principled(silver)
    nt=silver.node_tree
    link=nt.links.new
    coord=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    separate=nt.nodes.new('ShaderNodeSeparateXYZ')
    link(coord,separate.inputs[0])
    z=separate.outputs[2]
    def math(op,a,b):
        return craft._math(nt,op,a,b)
    def mix(f,a,b):
        return craft._mix_color(nt,f,a,b)
    def get(s):
        socket=p.inputs[s]
        return socket.links[0].from_socket if socket.is_linked else socket.default_value
    stretch=nt.nodes.new('ShaderNodeVectorMath')
    stretch.operation='MULTIPLY'
    link(coord,stretch.inputs[0])
    stretch.inputs[1].default_value=(1,1,.28)
    coarse=craft._noise(nt,11,3,coords=stretch.outputs[0]).outputs[0]
    mid=craft._noise(nt,43,3,coords=stretch.outputs[0]).outputs[0]
    powder=craft._noise(nt,158,2,coords=coord).outputs[0]
    height=math('ADD',math('MULTIPLY',coarse,.245),math('MULTIPLY',mid,.072))
    height=math('ADD',height,math('MULTIPLY',powder,.039))
    distance=math('SUBTRACT',height,z)
    soot=craft._math(nt,'MULTIPLY',math('SUBTRACT',distance,.060),51,clamp=True)
    flash=craft._math(nt,'MULTIPLY',math('SUBTRACT',distance,.025),25,clamp=True)
    burnt=mix(mid,s.linear('#2A211D'),s.linear('#6C5032'))
    oxidized=mix(powder,s.linear('#9A7454'),s.linear('#96817C'))
    link(mix(soot,mix(math('MULTIPLY',flash,.72),get('Base Color'),oxidized),burnt),p.inputs['Base Color'])
    link(math('ADD',get('Roughness'),math('MULTIPLY',soot,.25)),p.inputs['Roughness'])
    link(math('SUBTRACT',get('Metallic'),math('MULTIPLY',soot,.49)),p.inputs['Metallic'])

def blanch():
    pan=s.pot(b.SMALL_POS,small=True,prefix=P+'small_',collection=C)
    cook_marks(pan)
    water=s.stock(P+'clear_',blanch=True)
    top=craft.liquid(P+'trembling water',pan,b.WATER_Z,water,segments=96,rings=24,collection=C)
    top.shape_key_add(name='Rest')
    for j in range(3):
        key=top.shape_key_add(name='Seam %d'%j)
        key.slider_min=-1
        for v in key.data:
            x,y,z=v.co
            if z<-.001: continue
            d=sqrt((x+.094*cos(j*2))**2+(y+.094*sin(j*2))**2)
            v.co.z+=.00073*sin(d*197+j)*(1-min(1,(x*x+y*y)/.0126)**4)
        for i in range(5):
            key.value=sin(i*pi/2)
            key.keyframe_insert('value',frame=i*(2.5+j*.64)-j)
    repeat(top.data.shape_keys)
    x,y,z=b.SMALL_POS
    for j in range(BUBBLES):
        t=R.uniform(-pi,pi)
        d=.11-.036*R.random()**3
        r=R.uniform(.0013,.0042)
        ob=pearl('simmer',A,'drop',(x+d*cos(t),y+d*sin(t),b.WATER_Z),r)
        start=R.randrange(-22,0)
        span=R.randrange(8,27)
        for f,h in [(0,.03),(.65,.8),(.91,1),(1,.03)]:
            ob.scale=(h*r,h*r,h*r*.68)
            ob.keyframe_insert('scale',frame=start+f*span)
        repeat(ob)
    pot_history(pan)

def film_finish(key,hex_color,rough,opacity,metal=0,scale=110,stretch=(1,1,1)):
    """A thin deposit. The underlying substrate stays visible through its broken edges."""
    m=s._mat(P+key,hex_color,rough,metal,scale,.00012,stretch,var=.63)
    nt=m.node_tree
    p=craft.principled(m)
    tex=craft._noise(nt,scale*1.4,detail=2)
    variation=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',tex.outputs[0],.21),opacity*2.87,clamp=True)
    nt.links.new(variation,p.inputs['Alpha'])
    M[key]=m
    return m

def ribbon(pr,name,m,rows):
    # Narrow patch scribed on a vessel. Rows give the successive left and right points.
    v=[p for pair in rows for p in pair]
    f=[(i,i+1,i+3,i+2) for i in range(0,len(v)-2,2)]
    return s._mesh(P+name,v,f,M[m],parent=pr,col=C,smooth=True)

def pot_history(pan):
    # Ray cast onto the dented wall itself. Curves below are in angle / height coordinates.
    gen=random.Random(SEED+12)
    film_finish('starch','#DBCDA2',.59,.61,.08)
    film_finish('foamy lip','#DECFB6',.54,.72,.06,237,(1,1,.27))
    film_finish('bronze_stain','#654227',.36,.67,.49,52,(1,1,.36))
    film_finish('scoured','#D6D2C0',.24,.68,.78,142)
    film_finish('runnel','#677178',.13,.69,.59,45)
    m=s._mat(P+'dew','#B9D0D2',.042,.089,coat=.76)
    p=craft.principled(m)
    p.inputs['Transmission Weight'].default_value=.71
    p.inputs['IOR'].default_value=1.336
    M['dew']=m
    bvh=craft._world_tree(pan)
    ctr=Vector(b.SMALL_POS)
    def point(a,z,shift=.00011):
        n=Vector((cos(a),sin(a),0))
        start=ctr+Vector((0,0,z))+.14*n
        hit=bvh.ray_cast(start,-n,.044)[0]
        return hit+n*shift if hit is not None else start-.025*n
    def mark(a,top,run,width,m,seed,thickness=.00014):
        rows=[]
        for k in range(27):
            t=k/26
            z=top-t*run
            center=a+.013*sin(t*6+seed)+.006*cos(13*t+seed)+.002*sin(46*t)
            half=width/.115*(.46+.31*exp(-t*7)+.132*sin(21*t+.4*seed)+.09*sin(57*t+seed))
            if t>.96: half*=.37
            rows.append([point(center+d*half,z,thickness) for d in (-1,1)])
        ribbon(A,'spill',m,rows)
    for j,(a,length,width) in enumerate([(-2.46,.039,.011),(-2.38,.066,.018),(-2.30,.114,.0057),
            (-2.23,.028,.006),(-1.64,.074,.0036),(-1.04,.024,.0069),(-.963,.042,.004),(-.836,.029,.003)]):
        mark(a,.201,length,width,'starch' if j not in (0,4,7) else 'bronze_stain',j,.00013+j*.000013)
    # Dried cornflour in three little fans. Fuller at the lip, then
    # streaks taper out at different heights, piling up on the low side.
    crust=random.Random(97)
    for i,(a,span) in enumerate([(-2.443,.064),(-2.206,.029),(-1.478,.079)]):
        for k in range(7):
            start=a+.038*(k-3)
            run=span*crust.uniform(.35,1.24)*(1-.192*abs(k-3))
            mark(start,.2015,run,crust.uniform(.0033,.0081),'foamy lip' if k in (1,4,5) else 'starch',k+3,.00026+.00002*k)
            for l in range(4):
                z=.2015-run*(.25+.88*crust.random())
                p=point(start+crust.gauss(0,.015),z,.00022)
                r=crust.uniform(.00063,.0023)
                pearl('dry starch',A,'ivory' if l!=1 else 'biscuit',p,r*.42,r*.81,r*1.34,(0,0,start))
        # Curling skim stuck around the rolled rim.
        for k in range(3):
            pts=[]
            for l in range(17):
                angle=a-.17+.022*l
                r=.1182+.00093*sin(5*l+k)
                pts.append((ctr.x+r*cos(angle),ctr.y+r*sin(angle),ctr.z+.2057-.0021*k+crust.uniform(-.0008,.0008)))
            wire('skim on rim',A,'foamy lip' if k==0 else 'starch',pts,.00127,False,0)
    for j in range(17):
        a=gen.uniform(-2.9,-.35)
        mark(a,.043+gen.uniform(-.006,.02),.025,gen.uniform(.002,.015),'bronze_stain',j,.0001+j*.000015)
    # Scrub marks in small fans, short scratches on the rolled neck.
    for group in range(7):
        z0=gen.uniform(.057,.186)
        a0=gen.uniform(-2.84,-.53)
        for j in range(6):
            rows=[]
            h=z0+gen.uniform(-.008,.008)
            angle=a0+gen.uniform(-.25,.25)
            w=gen.uniform(.072,.426)
            scale=gen.uniform(.00024,.00084)
            slope=gen.uniform(-.007,.007)
            for k in range(17):
                t=k/16
                a=angle+t*w
                z=h+t*slope+.002*(t-.35)**2+.00037*cos(t*4.1)
                rows.append([point(a,z+scale*u*sin(t*pi),.00021+group*.000006) for u in (-.6,.6)])
            ribbon(A,'circular scour','scoured' if j%3 else 'bronze_stain',rows)
    # A minute ridge of cooked starch collects along the rolled lip.
    for j in range(62):
        a=gen.choice([-2.346,-.97,-1.63])+gen.gauss(0,.083)
        z=.198-.067*gen.random()**2
        r=gen.uniform(.00045,.0018)
        pearl('lime fleck',A,'biscuit' if j%5==0 else 'ivory',point(a,z,0),r*.33,r*.96,r*1.17,(0,0,a))
    for j in range(CONDENSATION):
        a=gen.uniform(-3.1,-.13)
        h=.198-.093*gen.random()**1.42
        r=.00066+.00248*gen.random()**2
        pearl('sweat',A,'dew',point(a,h,.00021),r*.74,r,r*gen.uniform(.98,1.7),(0,0,a))
    # Several trickles have already stalled halfway down the wall.
    for j,(a,z,run) in enumerate([(-2.563,.183,.069),(-1.873,.195,.124),(-1.735,.164,.065),(-.718,.184,.039)]):
        mark(a,z,run,.0047,'runnel',j,.0003)
        pearl('runoff bead',A,'dew',point(a+.013*sin(6+j)+.006*cos(13+j),z-run,.00027),.0024,.003,.0052,(0,0,a))
    # Mobile beads leave a short tapering wake. Shape keys store their paths.
    for j,(a,z,run) in enumerate([(-2.112,.194,.083),(-1.306,.172,.113),(-.693,.201,.064)]):
        def surface(t,da=0):
            return point(a+.016*sin(5*t)+.012*cos(12*t)+da,z-t*run,.00036)
        bead=pearl('slipping drop',A,'dew',surface(0),.0032,.00365,.0054,(0,0,a))
        def trail(t):
            return [[surface((k/24)*t,side*(.009+.019*(k/24)**4)) for side in (-1,1)] for k in range(25)]
        wake=ribbon(A,'drop wake','runnel',trail(.001))
        wake.shape_key_add(name='wet')
        poses=[(-13,.001),(16,.034),(35,.11),(44,.49),(57,.61),(86,.68),(96,.92),(131,1)]
        for k,(f,t) in enumerate(poses):
            f=f+j*13-13
            bead.location=surface(t)
            bead.keyframe_insert('location',frame=f)
            bead.scale=(.0032,.00385,.0056 if k not in (2,3,6) else .0084)
            bead.keyframe_insert('scale',frame=f)
            if k:
                key=wake.shape_key_add(name='trail%02d'%k)
                for pt,coord in zip(key.data,(p for row in trail(t) for p in row)):
                    pt.co=coord
                key.value=0
                key.keyframe_insert('value',frame=poses[k-1][0]+j*13-13)
                key.value=1
                key.keyframe_insert('value',frame=f)
                if k<len(poses)-1:
                    key.value=0
                    key.keyframe_insert('value',frame=poses[k+1][0]+j*13-13)
        for fc in wake.data.shape_keys.animation_data.action.fcurves:
            for pt in fc.keyframe_points: pt.interpolation='LINEAR'
    # Rubbed shiny edges on the two grip ears.
    for side in (-1,1):
        for y in (-.069,.069):
            wire('old brazing',pan,'brass',[(side*(.227+.002*sin(6*t)),y+.011*cos(t),.303+.011*sin(t)) for t in (tau*k/21 for k in range(21))],.0024,True)
            for z in (.278,.328):
                pearl('rivet cap',pan,'pewter',(side*.221,y,z),.005,.0075,.0075)

def hook(pos,double=False):
    h=root('hook anchor',pos)
    box('backplate',h,'iron',(0,0,-.008),(.060,.056,.007),.002)
    for i in (-1,1):
        disc('slot head',h,'brass',(.021*i,0,-.012),.0048,.003)
        box('driver slot',h,'char',(.021*i,0,-.0136),(.007,.001,.0004),.00013,(0,0,.67*i+.37))
    if double:
        pts=[(0,.020,0),(0,.020,-.036),(0,.017,-.045),(0,.011,-.049),
             (0,-.015,-.049),(0,-.023,-.046),(0,-.027,-.038),(0,-.029,-.026)]
    else:
        pts=[(0,.011,0),(0,.011,-.036)]+[(0,-.002+.013*cos(t*pi/16),-.036-.013*sin(t*pi/16)) for t in range(1,17)]+[(0,-.018,-.024)]
    wire('bent J',h,'iron',pts,.0038)
    disc('screw eye base',h,'pewter',(0,pts[0][1],-.014),.007,.007,N=18)
    pearl('blunt end',h,'pewter',pts[-1],.0044)
    return h

def pendulum(f):
    # Natural period near 1.6 s, yaw relaxes more slowly on the hemp eye.
    t=tau*f/38.7
    return (.018*cos(t+.64),.052*sin(t+.32)*(.85+.15*cos(.35*t)),.161*sin(t*.57-.2)+.016*cos(t*1.7))

def skimmer():
    hook(b.STRAINER_HOOK)
    hinge=Vector(b.STRAINER_HOOK)+HOOK_LOW
    vec=Vector(b.STRAINER_POS)-hinge
    d=vec.length
    h=root('skimmer pendulum',hinge)
    for f in range(-15,142,3):
        h.rotation_euler=pendulum(f)
        h.keyframe_insert('rotation_euler',frame=f)
    # Swing axis and yaw kept independent so cup faces street.
    rot=Vector((0,0,1)).rotation_difference(-vec.normalized()).to_matrix() @ Matrix.Rotation(-.278,3,'Z')
    p=root('basket',vec,rot.to_euler(),h)
    rad=b.STRAINER_D/2-.0036
    circle('rolled lip',p,'steel',O,rad,.00365,96,(pi/2,0,0))
    circle('keeper',p,'brass',(0,.0025,0),rad-.004,.00176,96,(pi/2,0,0))
    grid=root('bias weave',rot=(0,GRID_ROT,0),parent=p)
    pitch=rad/((WIRES+1)*.5)
    gen=random.Random(1077)
    M['tarnish']=s._mat(P+'sulphur blackening','#47423B',.344,.71,71,.00014,(1,1,2),'#886544',var=.58)
    M['meshwire']=s._mat(P+'galvanized mesh','#A3A69F',.206,.91,86,.00012,(1,1,2),'#735433',var=.47)
    # The grate goes over and under. Each cut end turns around the outer
    # hoop on the diagonal, leaving a row of dark hooks among the bindings.
    for axis in (0,1):
        for i in range(WIRES):
            j=i-WIRES//2
            x=j*pitch
            half=sqrt(rad**2-x*x)
            path=[]
            for k in range(61):
                z=(k/30-1)*half
                u=(z*z+x*x)/rad**2
                y=.056*(1-u**1.31)+.00087*(-1)**(axis+j)*cos(pi*z/pitch)
                bent=i in ((2,9,12,17) if axis else (4,7,14,16))
                w=x+(.0046 if bent else .00117)*sin(60*z+j+axis)*(1-u)
                if bent:
                    w+=.0023*exp(-((z+.027*sin(i))/.012)**2)*(1-u)
                y+=.0013*sin(z*79+x*128)*exp(-((x+.03)/.03)**2)*(1-u)
                path.append((w,y,z) if axis else (z,y,w))
            mat='meshwire' if axis else 'steel'
            if i in ((1,2,8,12,17,20) if axis else (0,6,8,16)): mat='tarnish'
            wire('weave',grid,mat,path,gen.uniform(.00092,.00124),False,0)
            for side in (0,-1):
                q=Vector(path[side])
                face=Vector((q.x,0,q.z)).normalized()
                edge=Vector((face.z,0,-face.x))
                cuff=[]
                for l in range(13):
                    t=l/12
                    a=.13+tau*t*.89
                    cuff.append(face*(rad-.00433*cos(a))+edge*(.0024*t)+Vector((0,-.00439*sin(a),0)))
                wire('selvage',grid,gen.choice(['tarnish','tarnish','pewter','meshwire']),cuff,.00097,False,0)
            if i in (7,12) and axis:
                # Crooked replacement wire spliced to the kink in the old run.
                for k0 in (18,32):
                    pts=[]
                    for l in range(29):
                        k=k0+l/8
                        p0=Vector(path[int(k)]).lerp(Vector(path[int(k)+1]),k%1)
                        pts.append(p0+Vector((.0021*cos(l*.64),.0021*sin(l*.64),0)))
                    wire('wire mend',grid,'copper',pts,.00093,False,0)
    for j in range(TIES):
        a=tau*(j+.16)/TIES+.031*sin(3*j)
        pts=[]
        for k in range(35):
            t=k*tau/11
            r=rad-.002+.0059*cos(t)
            g=a+.00091*(k-17)
            pts.append((r*cos(g),.001+.0046*sin(t),r*sin(g)))
        wire('lash',p,'copper' if j not in (1,2,7) else 'brass',pts,.00116,False,0)
    # Back brace cradles the dished screen, fastened just inside its rolled rim.
    for side in (-1,1):
        arc=[]
        for k in range(49):
            z=(k/24-1)*.119
            x=side*(.021+.045*sin(k*pi/48))
            y=.0588-.056*((x*x+z*z)/rad**2)**1.31
            arc.append((x,y,z))
        wire('basket brace',p,'pewter',arc,.00188)
        wire('socket',p,'pewter',[(side*.046,.001,.111),(side*.039,.001,.119),(side*.016,0,.15),(side*.01,0,.204)],.0044)
        wire('tied tang',p,'brass',[(side*(.0375-.021*k/49)+.0059*cos(k*.62),.0059*sin(k*.62),.122+.029*k/49) for k in range(50)],.0012,False,0)
    # A more recent pair of dark ties, twisted together and cut with pliers.
    for a in (-1.109,2.58):
        for side in (1,-1):
            tw=[]
            for i in range(52):
                t=tau*i/11
                r=rad-.002+.00649*cos(t)
                q=a+side*(.029+i*.0016)
                tw.append((r*cos(q),.00483*sin(t)-.0005,r*sin(q)))
            wire('reinforcement',p,'tarnish',tw,.00142,False,0)
    grip(p,d)
    for i in range(18):
        a=R.uniform(-2.58,-.71)
        r=R.uniform(.001,.0033)
        pearl('wet lip',p,'dew',(rad*cos(a),-.002,rad*sin(a)-.003),r,r,r*1.6)
    for j in range(-8,9):
        i=gen.randint(-5,4)
        x,z=j*pitch,i*pitch
        pearl('water in weave',grid,'dew',(x,.056*(1-((x*x+z*z)/rad**2)**1.31)-.00067,z-.002),.0026,.0025,gen.uniform(.0029,.0047))
    for j in range(6):
        a=-pi/2+gen.uniform(-.36,.35)
        r=rad+.0015
        bead=pearl('beading at low edge',p,'dew',(r*cos(a),-.003,r*sin(a)),.0028,.0026,.00436)
        for f in range(-10,142,4):
            size=.5+.3*sin(f*.176+j)+.166*cos(f*.353+j*.86)
            bead.scale=(.0025+.0006*size,.0022+.00085*size,.0025+.00485*size)
            bead.location.z=r*sin(a)-size*.0036
            bead.keyframe_insert('scale',frame=f)
            bead.keyframe_insert('location',frame=f)

    return p

def grip(p,d):
    length=(d-.055)*1000
    turn('long grip',p,[(0,156),(10,156),(13,167),(14,203),(13,239),(15,410),(17,length-54),(16,length-12),(15,length),(11,length+4),(0,length+4)],'elm',N=28)
    turn('ferrule',p,[(0,150),(15,150),(16,154),(16,203,1),(16,206),(14,208),(0,208)],'pewter brass',N=32)
    for z in (.158,.195,.511,.582):
        circle('crimp',p,'brass',(0,0,z),.0163,.0016)
    for z in (.524,.566):
        wire('splint wrap',p,'twine',[(.017*cos(k*.49),.017*sin(k*.49),z+k*.00023) for k in range(91)],.00165)
    box('splice',p,'bamboo',(0,-.015,.555),(.009,.003,.106),.001,(0,.032,0))
    for z in (.169,.187,.619):
        disc('pin',p,'brass',(0,0,z),.004,.035,(pi/2,0,0),14)
    wire('hemp eye',p,'twine',[(-.015,0,d-.085),(-.013,0,d-.033),(-.008,0,d-.005),(0,0,d+.002),(.009,0,d-.004),(.013,0,d-.035),(.015,0,d-.085)],.0033)
    # A knot and the narrow red whipping on the split.
    for a in (-1,1):
        wire('cross lace',p,'seal',[(.018*cos(k*.159*a),.018*sin(k*.159*a),.539+.029*k/49) for k in range(50)],.0014)
        wire('tie ends',p,'twine',[(.016,-.006,.529),(.023,-.009,.519),(.023+a*.004,-.009,.513),(.024+.005*a,-.008,.507-.004*a)],.0015)
    pearl('binding knot',p,'twine',(.016,-.006,.529),.005,.0065,.0055)
    # The tail of the knot is fraying. It catches different drafts from the
    # massive basket, which continues to swing under its own weight.
    for i in (0,1):
        tail=wire('fraying tie',p,'twine' if not i else 'cane',[(0,0,0),(.004,-.0008,-.009),(.005,-.002,-.013),(.008+i*.004,-.002,-.022),(.006+i*.008,-.003,-.043+i*.012)],.00157,False,1)
        tail.location=(.019,-.008,.526)
        for f in range(-10,141,4):
            strength=.18+.55*exp(-((f-36)/11)**2)+.32*exp(-((f-88)/15)**2)
            tail.rotation_euler=(.21*cos(f*.31+i),-strength*(.57+.59*sin(f*.228+i)),-.32*cos(.341*f+i))
            tail.keyframe_insert('rotation_euler',frame=f)
    wire('splinter',p,'char',[(.006,-.0154,.587),(.003,-.0164,.601),(.004,-.016,.621),(.007,-.014,.632)],.00118,False,0)
    for z,r in [(.214,.0138),(.222,.01375),(.502,.0162),(.594,.0171),(.639,.0161)]:
        circle('old lacquer',p,'char' if z<.57 else 'seal',(0,0,z),r,.00142,24)
    gen=random.Random(SEED+7)
    for k in range(16):
        a=gen.uniform(-2.78,-.55)
        z=gen.uniform(.249,.446)
        r=.013+.0115*(z-.239)
        length=gen.uniform(.009,.054)
        wire('wood gouge',p,'bamboo' if k%4==0 else 'char',[
            ((r+t*.0115)*cos(a+t*1.72),(r+t*.0115)*sin(a+t*1.72),z+t)
            for t in (0,length*.31,length*.78,length)],gen.uniform(.00029,.00074),False,0)
    box('fold seam',p,'iron',(.012,-.0103,.178),(.0025,.0031,.050),.0007,(0,0,.69))
    for z in (.169,.183,.195):
        pearl('spot weld',p,'steel',(.013,-.011,z),.0024)

def build():
    global C,A,R,M,BEADS
    with b.package('PASS') as C:
        R=random.Random(SEED)
        M,BEADS={},{}
        A=root('counter')
        finishes()
        blanch()
        basket=skimmer()
        ladles()
        bamboo_tools()
        tableware()
        towels()
        leftovers()
        service_spoons()
        kitchen_scraps()
        falling_water(basket)
        batch_details()
        lift_hems()
        last_rinse()

def ladle_pose(f,j):
    t=tau*f/(35-j*3)
    return (.021*cos(t+.9)+(-.051 if j else .032),
            (-.056,.166)[j]+.035*sin(t+j),
            (.32,-.71)[j]+.204*sin(.54*t+j))

def last_rinse():
    """A little rinse water still running off the hung scoops. Sample the
    curved flight against the actual condiment silhouettes at build time."""
    from mathutils import Euler
    from mathutils.bvhtree import BVHTree
    def world(o):
        return world(o.parent)@o.matrix_basis if o.parent else o.matrix_basis
    # The tray and the tops of the cruets lie directly below the hook.
    v=[];faces=[]
    for o in C.objects:
        if o.type!='MESH' or o.animation_data: continue
        m=world(o)
        if not (.52<m.translation.x<1.00 and -.23<m.translation.y<.16 and m.translation.z<1.24): continue
        off=len(v)
        v.extend(m@p.co for p in o.data.vertices)
        faces.extend([off+i for i in face.vertices] for face in o.data.polygons)
    tree=BVHTree.FromPolygons(v,faces)
    for j,f in ((0,13),(1,56),(0,98)):
        bowl=bpy.data.objects[P+('scoop.001' if j else 'scoop')]
        pivot=bowl.parent.parent
        r=(.069,.049)[j]
        a=(.023 if j else -.083)-pi*.5
        low=Vector((r*cos(a),r*sin(a),.79*r))
        arm=bowl.parent.matrix_basis@bowl.matrix_basis@low
        def touch(t):
            return pivot.location+Euler(ladle_pose(f+t,j)).to_matrix()@arm
        speed=(touch(.25)-touch(-.25))*(2*FPS)
        speed.z-=.07
        gravity=Vector((0,0,-GRAVITY))
        drop=pearl('rinse drop',A,'drip',touch(0),.0032)
        def key(frame,center,rad,length):
            drop.location=center
            drop.scale=(rad,rad,length)
            drop.keyframe_insert('location',frame=f+frame)
            drop.keyframe_insert('scale',frame=f+frame)
        for t,w,h in ((-21,0,0),(-11,.002,.0024),(-4,.0034,.0041),(-1,.0035,.0061),(0,.0033,.0067)):
            key(t,touch(t)-Vector((0,0,h*.86)),w,h)
        release=drop.location.copy()
        prev=release
        for t in range(1,16):
            dt=t/FPS
            p=release+speed*dt+.5*gravity*(dt**2)
            ray=p-prev
            hit=tree.ray_cast(prev,ray.normalized(),ray.length)[0]
            if hit is not None or p.z<=Z:
                if hit is None: hit=prev+ray*((Z-prev.z)/ray.z)
                impact=t-1+(hit-prev).length/ray.length
                key(impact,hit+Vector((0,0,.002)),.0042,.0038)
                key(impact+.32,hit,0,0)
                break
            key(t,p,.00321,.0038+t*.00092)
            prev=p

def ladles():
    _,y,lintel=b.STRAINER_HOOK
    pos=(LADLE_HOOK_X,y,lintel)
    hook(pos,True)
    for j in (0,1):
        length=[.566,.449][j]
        r=[.069,.049][j]
        m=['pewter','copper'][j]
        h=root('scoops',(pos[0],y+.011-j*.025,lintel-.043),(0,0,0))
        for f in range(-12,135,4):
            h.rotation_euler=ladle_pose(f,j)
            h.keyframe_insert('rotation_euler',frame=f)
        pr=root('soup ladle',(0,0,-length),parent=h)
        section=[(0,0),(.22,.014),(.42,.061),(.57,.124),(.71,.215),(.84,.356),(.93,.51),(.993,.72),(1,.78),(.994,.8),(.968,.8),(.916,.562),(.82,.38),(.694,.246),(.551,.15),(.36,.068),(0,.03)]
        def lip(radius,depth,ang,k):
            pour=(.015 if not j else .0038)*exp(-31*(1-cos(ang+.233)))*(depth/r)**3
            ridge=.00063*cos(6*ang+.4)+.00039*sin(13*ang+.715)
            return radius+pour*2.06+ridge*radius/r,depth-pour*.35+ridge*depth/r
        bowl=turn('scoop',pr,[(a*r*1000,d*r*1000) for a,d in section],m,(0,.6*r,0),(pi/2,0,0),72,lip)
        rim=[]
        for n in range(72):
            a=n*tau/72
            R0,z0=lip(.993*r,.79*r,a,n)
            rim.append((R0*cos(a),R0*sin(a),z0))
        wire('beaten edge',bowl,'steel',rim,.00184,True)
        gen=random.Random(SEED*2+j)
        for n in range(14 if j else 9):
            a=gen.uniform(-2.64,-.59)
            R0,z0=lip(.992*r,.788*r,a,0)
            size=gen.uniform(.00112,.0031)
            pearl('rim bead',bowl,'dew',(R0*cos(a),R0*sin(a)-.001,z0+.0012),size,size*1.4,size)
        # Short fan of rubbed tin just inside the bowl, where the serving spoon passes.
        for n in range(13):
            start=gen.uniform(-2.67,-.51)
            pts=[]
            rad=gen.uniform(.387,.857)
            delta=gen.uniform(.29,.84)
            for k in range(12):
                a=start+delta*k/11
                amt=rad+.025*sin(a*7+n)
                for row,row2 in zip(section[10:],section[11:]):
                    if row2[0]<=amt<=row[0]:
                        t0=(amt-row[0])/(row2[0]-row[0])
                        z=(row[1]+(row2[1]-row[1])*t0)*r
                        R0,z0=lip(amt*r,z,a,n)
                        pts.append((R0*cos(a),R0*sin(a),z0+.00017))
                        break
            wire('spoon scrape',bowl,'bronze_stain' if j else 'scoured',pts,.00038,False,0)
        wire('bent shank',pr,'copper' if j else 'steel',[(0,.019,r*.73),(0,.01,r*.925),(.001,0,.118),(-.0017,0,length*.456),(0,0,length-.071)],.0068)
        box('stamped tang',pr,m,(0,0,r+.011),(.024,.006,.062),.002,(.31,0,0))
        for k in range(2):
            disc('rivet',pr,'brass',(0,-.005+k*.006,r+.02-k*.018),.004,.011,(pi/2,0,0),12)
        turn('grip',pr,[(0,-178),(10,-178,1),(11,-172),(9,-138),(11,-41,1),(12,-34),(10,-26),(0,-24)],'elm brass' if j else 'char pewter',(0,0,length),N=22)
        wire('eye',pr,m,[(0,0,length-.037),(-.009,0,length-.019)]+[(.009*cos(t*pi/10),0,length-.012+.011*sin(t*pi/10)) for t in range(10,-1,-1)]+[(.009,0,length-.019),(0,0,length-.037)],.0026)
        for z0 in (-.168,-.052,-.156):
            circle('inset ring',pr,'iron' if j else 'brass',(0,0,length+z0),.01063,.00132,22)
        for z0 in (-.148,-.047):
            disc('grip pin',pr,'steel',(0,0,length+z0),.00272,.022,(pi/2,0,0),14)
        turn('heel',pr,[(0,0),(7,0),(9,4),(8,8),(8,17),(11,21),(11,26),(0,26)],'brass' if j else 'pewter',(0,0,length-.201),N=20)
        if j:
            wire('hemp wrap',pr,'twine',[(.0104*cos(k*.52),.0104*sin(k*.52),length-.093+.00018*k) for k in range(89)],.00147,False,0)
            wire('hangnail',pr,'twine',[(-.008,-.006,length-.09),(-.015,-.008,length-.084),(-.022,-.009,length-.105),(-.023,-.002,length-.129)],.00139)

def paddle(parent,L,m,i):
    # Kitchen paddles carved on the split. Vary shoulders, belly, bevel and working edge.
    if i==0:
        prof=[(0,0),(5,0),(7,24),(8,142),(10,227),(13,242),(21,265),(27,294),(26,320,1),(25,328,1),(23,331),(0,331)]
        def warp(x,y,z):
            return x+.063*max(0,z-.218),y*.21+.004*sin(z*21),z+x*max(0,z-.264)*3
    elif i==4:
        prof=[(0,0),(3,0),(5,12),(6,176),(5,240),(9,255),(19,273),(22,288),(20,299),(16,309),(10,313),(5,315),(0,316)]
        def warp(x,y,z):
            return x,y*.175+.011*max(0,1-(x/.022)**2-((z-.288)/.035)**2),z
    elif i==7:
        prof=[(0,0),(4,0),(6,166),(8,220),(15,239),(18,261),(16,277),(14,283),(0,283)]
        def warp(x,y,z): return x*1.13,y*.25+.012*sin(x*41)**2,z+.36*x
    else:
        prof=[(0,0),(3,0),(6,170),(7,225),(15,241),(21,274),(25,300,1),(26,311),(24,314),(0,314)]
        def warp(x,y,z): return x,y*.193+.003*sin(x*39)+max(0,z-.26)*.16,z-.21*x
    o=turn('split bamboo paddle',parent,prof,m+' '+('char' if i==10 else 'cane'),N=22)
    for v in o.data.vertices:
        x,y,z=v.co
        X,Y,Z=warp(x,y,z)
        q=min(1,max(0,(z-.208)/.03))
        v.co=(x+q*(X-x),y+q*(Y-y),z+q*(Z-z))
    o.scale.z=L/(prof[-1][1]*.001)
    o.rotation_euler.z={0:.23,4:-.67,7:1.01,10:-1.34}[i]
    if i==0:
        # A charred split along the wide paddle and a stain below its lip.
        for j in range(13):
            x=-.023+.00185*j
            path=[]
            for k in range(6):
                z=.323-.004*k*(.62+.32*sin(5*j))
                path.append(warp(x+.00043*sin(k*2),-sqrt(.026**2-x*x),z))
            wire('blackening',o,'char' if j%3 else 'cane',path,.00128,False,0)
        for j in range(6):
            p=warp(-.009-.002*j,-.022,.294+.012*cos(j*4))
            pearl('char pit',o,'char',p,.0014,.00145,.00275)
    if i in (0,10):
        for a in [-.014,-.009,-.001,.006,.014]:
            length=.022*(1+.53*sin(891*a))
            points=[]
            for k in range(7):
                t=k/6
                z=(prof[-1][1]*.001)-.005-t*length
                p=warp(a+.00058*sin(7*t),-sqrt(.025**2-a*a),z)
                points.append(p)
            wire('blade groove',o,'char' if i==10 else 'elm',points,.00064,False,0)
        for z0 in (.186,.196):
            circle('paddle collar',o,'char',(0,0,z0),.0071,.001,16)

def bamboo_tools():
    pr=root('tool quiver',(-1.199,-.285,Z-.0005))
    gen=random.Random(BAMBOO_SEED)
    def warp(r,z,a,j):
        q=sin(5*a+.28)+.45*sin(11*a+2)+.21*sin(32*a-z*.35)
        return r+.00067*q,z+.002*(z/.146)**5*(sin(5*a)+.7*cos(11*a))
    turn('bamboo crock',pr,[(0,2),(56,2),(60,0,1),(62,4),(63,13),(65,15),(65,19),(63,23),(63,92),(65,134,1),(66,142),(65,146,2),(59,146),(57,144,1),(57,14),(0,13)],'cane char bamboo',N=68,warp=warp)
    for h in (.022,.115):
        for j in range(4):
            radius=.064 if h<.05 else .065
            path=[(radius*cos(a),radius*sin(a),h+j*.0026+.0016*sin(a*3+7*h)+.00044*cos(11*a+j*.4)) for a in (tau*i/56 for i in range(56))]
            wire('split binding',pr,'iron' if j==1 else 'twine',path,.00165,True)
        box('binding staple',pr,'brass',(.021,-.062,h+.004),(.009,.006,.018),.001,(0,.04,.33))
        for z0 in (-.001,.01):
            pearl('stud',pr,'iron',(.022,-.065,h+z0),.00192)
    for a in [-2.87,-2.37,-2.28,-1.81,-.83,-.69,-.31]:
        start,end=gen.uniform(.0001,.055),gen.uniform(.076,.146)
        if a==-1.81: start,end=.009,.145
        path=[]
        for k in range(12):
            z=start+(end-start)*k/11
            ang=a+.012*sin(24*z)+gen.uniform(-.009,.009)
            dr=.0635+.0017*max(0,(z-.09)/.05)
            path.append((dr*cos(ang),dr*sin(ang),z))
        wire('split seam',pr,'char',path,gen.uniform(.00042,.00108),False,0)
    # Reed repair along the principal split. Strands disappear through paired holes.
    for j in range(5):
        z=.038+.013*j
        for x in (-.021,-.009):
            pearl('stitch hole',pr,'char',(x,-sqrt(.064**2-x*x),z),.00285,.00164,.0026)
        wire('repair stitch',pr,'bamboo',[(-.021,-.059,z),(-.02,-.062,z),(-.011,-.064,z+.003),(-.009,-.062,z)],.00115,False,0)
    # Separate slots at the foot. Lean against the opened lip at different inclinations.
    for i in range(N_TOOLS):
        outside=(0,8,3,6,1,9,4,7,2,5)
        a=(outside.index(i)+.053*sin(7*i))*tau/10 if i<10 else (i-10)*tau/5+.317+(.32 if i==10 else 0)
        wide=i in (0,4,7,10)
        L=R.uniform(.238,.323)+(.045 if wide else 0)
        if i in (6,9): L+=.044
        if i in (8,1,13): L-=.046
        dx,dy=cos(a),sin(a)
        base_dist=.0235 if i<10 else .0117
        if i in (6,9,1): base_dist=.006
        d=((.05 if wide else .0524) if i<10 else .029)-base_dist
        v=Vector((d*dx-dy*.0032*sin(5*i),d*dy+dx*.0032*sin(5*i),.132))
        rot=Vector((0,0,1)).rotation_difference(v.normalized()).to_euler()
        h=root('wand',(dx*base_dist,dy*base_dist,.012),rot,pr)
        m=R.choice(['cane','elm','bamboo','bamboo'])
        if wide:
            paddle(h,L,m,i)
            continue
        t=L*1000
        rad=gen.uniform(3.7,5.2)
        ob=turn('stirrer',h,[(0,0),(2.6,0),(rad-1,56),(rad,154),(rad,t-38,1),(rad+.23,t-17,1),(rad-.04,t-2,1),(rad-1.15,t),(0,t)],m+' '+('char' if i in (3,6,13) else m),N=10)
        if i in (3,6,13):
            for k in range(5):
                a=3.24+.492*k
                wire('fire lick',h,'char',[(rad*.001*cos(a),rad*.001*sin(a),L-.035),(rad*.001*cos(a+.056),rad*.001*sin(a+.056),L-.039-.018*sin(k*4)**2)],.00114,False,0)
        if i in (1,2,9,11):
            for j in range(2):
                disc('painted end',h,'seal' if i<10 else 'jade',(0,0,L-.018-j*.009),.00097*rad+.00066,.004,N=12)
        if i in (3,6):
            for j in range(3):
                wire('broken fibres',h,'char',[(.002*j-.002,0,L-.008),(.002*j-.002,.001,L),(.003*j-.003,.001,L+.004*sin(3*i+j))],.00084,False,0)

def tray(pos,angle,w,d):
    pr=root('tray',(*pos,Z-.0002),(0,0,angle))
    # stamped with a shallow flare and rolled corners
    outline=[]
    for i in range(4):
        a=(i+.5)*pi/2
        for k in range(7):
            t=(i+k/6)*pi/2
            outline.append(((w/2-.031)*sqrt(2)*cos(a),(d/2-.031)*sqrt(2)*sin(a),cos(t),sin(t)))
    N=len(outline)
    v=[];f=[]
    for j,(r,z) in enumerate([(.022,0),(.024,.001),(.029,.014),(.031,.015),(.031,.018),(.028,.018),(.023,.004),(.020,.0024)]):
        v.extend((x+r*nx,y+r*ny,z) for x,y,nx,ny in outline)
        if j:
            for i in range(N):
                a=N*(j-1)+i
                c=N*(j-1)+(i+1)%N
                f.append((a,c,c+N,a+N))
    f.extend([tuple(range(N-1,-1,-1)),tuple(range(len(v)-N,len(v)))])
    t=s._mesh(P+'stamped tin',v,f,M['pewter'],parent=pr,col=C,smooth=True)
    t.data.materials.append(M['iron'])
    for face in t.data.polygons[3*N:4*N]:
        face.material_index=1
    return pr

def lid(pr,p,r,odd=False,tilt=O,style=0):
    l=turn('tin lid',pr,[(0,5),(32,5),(33,3),(34,0),(36,0),(36,7,1),(37,9),(36,11),(33,12),(31,15),(15,17),(0,17)],
        'seal brass' if odd else 'pewter steel',p,tilt,40)
    l.scale=(r/.036,r/.036,1)
    if style==1:
        wire('lid bail',l,'pewter',[(-.016,0,.016),(-.013,0,.024),(-.009,0,.025),(.011,0,.024),(.016,0,.015)],.0024)
        for x in (-.017,.017):
            disc('rivet',l,'brass',(x,0,.017),.003,.003,N=12)
    else:
        turn('knob',l,[(0,16),(8,16),(6,21),(9,24),(8,27),(0,28)],'char' if odd or style==2 else 'brass',N=22)
    # Tin was hammered upward on the pouring side to clear the spoon handle.
    def notch(x,y,z):
        if pr==A or x<.022: return 0
        t=min(1,(x-.022)/.011)
        return (.0106-.37*z)*exp(-((y/.0055)**4))*t
    for v in l.data.vertices:
        v.co.z+=notch(*v.co)
    l.data.update()
    for k in range(2):
        radius=(.036,.029)[k]
        z=(.006,.015)[k]
        path=[]
        for a in (tau*i/40 for i in range(40)):
            x,y=radius*cos(a),radius*sin(a)
            path.append((x,y,z+notch(x,y,z)))
        wire('rolled bead',l,'iron' if k==0 else 'steel',path,.0009,True,0)
    for j in range(4):
        a=3.34+j*1.138
        pearl('lost tin',l,'iron',(.0364*cos(a),.0364*sin(a),.0054),.00063,.0031+.0017*sin(a*13),.0021,(0,0,a))
    return l

def ceramic_surface(profile):
    # Radius as a function of height in millimetres on the outer face.
    def point(a,z,offset=.29):
        for row1,row2 in zip(profile,profile[1:]):
            r1,z1=row1[:2]
            r2,z2=row2[:2]
            if z1<=z<z2:
                radius=.001*(offset+r1+(r2-r1)*(z-z1)/(z2-z1))
                return (radius*cos(a),radius*sin(a),z*.001)
        raise ValueError('ceramic profile does not reach %.1f mm' % z)
    return point

def brushwork(pr,section,center,low,ink,hilite,scale=1):
    # quick underglaze orchid motif, broken at the end of each brush stroke
    q=ceramic_surface(section)
    def stroke(a0,z0,da,dz,w,bend,mat):
        rows=[]
        for k in range(13):
            t=k/12
            a=center+scale*(a0+t*da+bend*t*(1-t))
            z=low+scale*(z0+dz*t)
            half=.018*w*scale*sin(pi*t)**.73*(1+.12*sin(9*t))
            off=.34+.21*abs(z0)/34
            rows.append([q(a+k*half,z-k*17*half*da,off) for k in (-1,1)])
        ribbon(pr,'brush',mat,rows)
    stroke(-.32,0,.65,37,1.4,.19,ink)
    stroke(-.22,7,-.22,25,2.6,-.48,ink)
    stroke(-.25,2,-.39,17,3.6,-.66,ink)
    stroke(-.13,8,.71,8,3.6,.52,ink)
    stroke(.06,18,.61,11,2.4,.19,ink)
    stroke(-.04,14,.01,23,2.2,-.24,ink)
    stroke(.31,35,.16,8,2.1,-.1,hilite)
    stroke(.304,35,-.12,10,2.2,-.34,hilite)
    stroke(.34,34,.11,-6,1.63,.22,hilite)

def sauce_track(pr,section,angle,top,length,m,width):
    q=ceramic_surface(section)
    rows=[]
    for j in range(24):
        t=j/23
        a=angle+.017*sin(8*t)+.009*cos(27*t)
        z=top-length*t
        r=width*(.77+.19*sin(17*t+angle)+.31*exp(-((t-.95)/.065)**2))
        rows.append([q(a+s*r,z,.59) for s in (-1,1)])
    ribbon(pr,'streak',m,rows)
    pearl('last drop',pr,m,q(a,z,.5),.0012,.0022,.0031,(0,0,a))

def jar_spoon(pr,j,a):
    m=('steel','bamboo','pewter')[j]
    p=root('sauce spoon',rot=(0,0,a),parent=pr)
    pearl('spoon bowl',p,m,(-.005,0,.067),.018,.0106,.0028,(0,-.4,0))
    end=.073 if j!=1 else .082
    height=(.104,.143,.119)[j]
    wire('spoon stem',p,m,[(0,0,.069),(.013,0,.074),(.033,0,.0855),(.046,0,.089),(end,0,height)],.0032)
    pearl('thumb pad',p,m,(end,0,height),.0112,.0065,.00267,(0,(-.52 if j!=1 else -.84),0))

def jar(pr,p,j):
    color=('ivory','rust','celadon')[j]
    h=root('sauce jar',(*p,.002),parent=pr)
    sections=[
        [(0,3),(32,3),(35,0,1),(41,0),(43,5,2),(44,8),(49,13),(54,27),(56,48),(55,56,2),(54,60),(52,64,2),(48,66),(42,70),(41,76,2),(43,77),(43,81),(41,83),(36,83),(36,65),(0,64)],
        [(0,3),(29,3),(33,0,1),(39,0),(41,5),(56,19),(61,31),(60,51),(57,59),(52,64,2),(50,66),(49,70),(52,74,2),(53,80),(51,84),(47,84),(46,62),(0,61)],
        [(0,4),(28,2),(30,0,1),(37,0),(38,6),(45,9),(49,15,2),(50,18),(53,57,2),(53,60),(50,65),(46,68),(42,70),(41,76,2),(43,77),(43,81),(41,83),(36,83),(36,65),(0,64)]]
    section=sections[j]
    def warp(r,z,a,k):
        return r+(.00131*cos(19*a)*exp(-((z-.036)/.023)**4) if j==2 else .00031*sin(7*a)),z+.00048*sin(5*a)*min(z*50,1)
    body=turn('glaze',h,section,color+' biscuit '+('ink','ochre','jade')[j],N=76 if j==2 else 48,warp=warp)
    h.scale=(1,1,(.976,.765,.93)[j])
    h.rotation_euler.z=(.21,-.41,-.43)[j]
    glaze_damage(h,section,j)
    disc('sauce',h,('rust','soy','ochre')[j],(0,0,.071),.046 if j==1 else .036,.002,N=40)
    angle=(-2.67,-.568,.264)[j]
    if j==0:
        lid(h,(-.004*cos(angle),-.004*sin(angle),.0819),.045,j==0,(.01,-.112,angle),j)
    elif j==2:
        # Its lid has been propped up on the rolled lip of the tray.
        l=lid(pr,(.145,-.064,.011),.045,False,(-.207,.015,.059),j)
        for v in l.data.vertices:
            v.co.z+=.00119*sin(154*v.co.x)*sin(121*v.co.y)
        disc('open mustard',h,'ochre',(0,0,.0782),.036,.0022,N=35)
    else:
        gen=random.Random(SAUCE_SEED)
        for k in range(35):
            a=gen.uniform(0,tau)
            r=gen.uniform(0,.041)
            pearl('chilli mash',h,gen.choice(['rust','seal','rust','ochre']),(r*cos(a),r*sin(a),.084-r*.23),
                  gen.uniform(.002,.006),.0042,gen.uniform(.002,.006),(0,.73,a))
    jar_spoon(h,j,angle)
    if j==0: brushwork(h,section,-1.93,12,'ink','rust',.936)
    if j==2:
        for side in (-1,1):
            wire('stoneware ear',h,'jade',[(side*.047,0,.061),(side*.062,0,.058),(side*.064,0,.048),(side*.05,0,.046)],.0044)
    streaks=([(-.94,29),(-1.16,48),(-2.6,23)],[(-2.21,31),(-1.32,62),(-1.16,24),(-1.49,34)],[(-1.73,17),(-.921,52),(-.72,39)])
    for a,l in streaks[j]:
        sauce_track(h,section,a,81,l,('stain','soy','ochre')[j],.041 if j!=1 else .074)
        q=ceramic_surface(section)
        for k in range(3):
            pearl('sticky mouth',h,'ochre' if j==2 else 'rust',q(a+.084*k,78+.85*k,.71),.00185,.0032,.00256,(0,0,a))

def cruet(pr,p,j):
    h=root('table cruet',(*p,.002),parent=pr)
    mat='soy ochre biscuit' if j else 'ivory ink biscuit'
    q=[(0,4),(28,3),(33,0,2),(40,0),(41,4),(43,9),(46,35),(44,85),(43,101,1),(42,104),(39,111),
       (32,119),(22,125),(17,132),(15,143),(15,174,1),(18,176),(18,183),(16,186),(12,186),(12,151),(0,149)] if j else [
       (0,4),(22,4),(24,0,2),(34,0),(35,6,1),(36,9),(39,14),(48,26),(52,48),(50,83),(47,95,1),(45,99),
       (44,102,1),(42,105),(35,113),(22,123),(16,133,1),(15,138),(15,156,1),(18,158),(19,165),(17,169),(12,169),(12,145),(0,143)]
    t=turn('vinegar' if j else 'oil',h,q,mat,N=56)
    h.scale=(1,1,1.17 if j else .94)
    top=.186 if j else .169
    disc('cork',h,'biscuit',(0,0,top+.002),.0126,.019,N=22)
    disc('collar',h,'pewter',(0,0,top+.011),.0129,.003,N=24)
    sign=-1 if j else 1
    wire('pourer',h,'pewter',[(0,0,top+.011),(0,0,top+.023),(-.003*sign,.001,top+.029),(-.012*sign,.002,top+.035),(-.038*sign,.009,top+.045)],.0048)
    disc('opening',h,'char',(-.038*sign,.009,top+.045),.0035,.0017,(.04,-1.227*sign,-.232*sign),N=16)
    wire('loop',h,'soy' if j else 'ivory',[(.015*sign,0,.146)]+[(sign*(.024+.048*sin(k*pi/17)),0,.117+.03*cos(k*pi/17)) for k in range(17)]+[(.042*sign,0,.088)],.0064)
    h.rotation_euler.z=(-.16,.36)[j]
    if not j:
        brushwork(h,q,-1.52,26,'ink','rust',1.40)
        circle('blue band',h,'ink',(0,0,.150),.0148,.0012,32)
        sauce_track(h,q,-2.37,164,94,'bronze_stain',.064)
        sauce_track(h,q,-1.16,161,108,'stain',.043)
        sauce_track(h,q,-1.34,159,64,'rust',.027)
    else:
        for k in range(4):
            circle('raised ridge',h,'soy',(0,0,.021+.015*k),.0446,.00197,38)
        for k in range(3):
            circle('twine on stopper',h,'twine',(0,0,.165+.003*k),.0156,.00175,24,(.032,.037*k,0))
        for k in range(2):
            wire('twine tails',h,'twine',[(0,-.016,.168),(-.004,-.019,.156),(-.013,-.023,.133),(-.015-.006*k,-.032,.118-.009*k)],.00137)
        old_label(h,q)
        sauce_track(h,q,-1.69,176,105,'stain',.091)
        sauce_track(h,q,-2.20,181,56,'stain',.046)
    for i in range(4):
        spill(pr,p[0]+R.uniform(-.024,.025),p[1]-.043-.007*i,.00248+i*.00003,R.uniform(.003,.01),.009,.25,'stain',R)

def enamel_mug():
    """Tea and the owner's bent teaspoon beside the saucers."""
    pr=root('tea break',(-.428,-.001,Z-.00034),(0,0,.24))
    M['cream']=s._mat(P+'old white enamel','#C7C5AD',.29,.08,grain=105,depth=.000062,wear='#918975',var=.22,coat=.38)
    M['oxblood']=s._mat(P+'painted flowers','#9F382C',.31,grain=72,depth=.000043,wear='#9B6749',coat=.28)
    M['tea water']=s._mat(P+'cold tea','#4A2207',.13,grain=28,depth=.00008,coat=.45)
    section=[(0,3),(30,2),(39,0,1),(42,1,1),(43,5),(42,7),(42,12),(43,72),(44,89,1),(45,91,1),(46,93,1),
             (45,95,1),(42,95,1),(41,93),(41,88),(40,64),(39,12),(38,9),(0,8)]
    turn('tea enamel',pr,section,'cream jade',N=56)
    wire('mug ear',pr,'jade',[(.041,0,.077),(.052,0,.082),(.065,0,.082),(.073,0,.076),(.077,0,.067),
          (.078,0,.05),(.074,0,.034),(.063,0,.025),(.051,0,.021),(.041,0,.023)],.0051)
    for z in (.023,.077):
        box('join',pr,'jade',(.043,0,z),(.005,.012,.015),.0021)
    circle('enamel stripe',pr,'jade',(0,0,.083),.04372,.00145,52)
    q=ceramic_surface(section)
    gen=random.Random(SEED+32)
    for j in range(18):
        a=gen.uniform(-pi,0)
        z=gen.choice([92,93,2,4])
        p=q(a,z,.23)
        pearl('rust on enamel',pr,'iron' if j%4 else 'rust',p,.00064,.0047*gen.uniform(.44,1.34),.0024,(0,0,a))
    # Painted spray and red buds. Individual strokes lie on the turned surface.
    for a0,z0,w in [(-1.66,59,1),(-2.14,47,.69),(-1.22,35,.51)]:
        for j in range(6):
            a=j*tau/6
            rows=[]
            for k in range(9):
                t=k/8
                x=.32*t*cos(a)
                y=13*t*sin(a)
                radius=.166*w*(.1+sin(pi*t**1.43))**.55
                rows.append([q(a0+w*x-side*radius*sin(a),z0+w*y+41*side*radius*cos(a),.39+j*.016) for side in (-1,1)])
            ribbon(pr,'paint petal','oxblood',rows)
        pearl('flower heart',pr,'ochre',q(a0,z0,.51),.00074,.0033*w,.0032*w,(0,0,a0))
    for side in (-1,1):
        rows=[]
        for k in range(12):
            t=k/11
            rows.append([q(-1.56+t*.56*side+.032*sin(pi*t)+edge*.11*sin(pi*t),17+t*14,.44) for edge in (-1,1)])
        ribbon(pr,'paint leaf','jade',rows)
    wire('stem',pr,'jade',[q(-1.576+.054*sin(t/13),t,.6) for t in range(14,52,3)],.001)
    sauce_track(pr,section,-2.52,92,47,'bronze_stain',.046)
    disc('stale tea',pr,'tea water',(0,0,.054),.0398,.002,N=48)
    # A pressed teaspoon, heel against the lower wall and stem against the rolled lip.
    spoon=root('teaspoon',(.021,0,.011),(.063,-.602,.06),pr)
    scoop=turn('tea spoon',spoon,[(0,0),(5,1),(8,2),(11,4),(12,6),(11,6),(9,4),(7,3),(0,1)],'steel',(0,0,.021),(pi/2,0,0),22)
    scoop.scale.y=1.62
    box('handle',spoon,'steel',(0,0,.098),(.0073,.0028,.123),.0013)
    pearl('widening end',spoon,'pewter',(0,0,.158),.008,.0017,.022)
    for z in (.151,.161,.172):
        pearl('stamp',spoon,'steel',(0,-.0014,z),.0019,.0005,.0021)

def pepper(pr):
    h=root('white pepper',(.113,-.051,.002),parent=pr)
    q=[(0,2),(22,2),(24,0,1),(27,0),(28,3),(28,8,1),(27,10),(28,39),(26,53),(24,56,1),
       (22,56),(22,59,1),(24,60,1),(24,64,1),(23,65),(21,66),(21,72),(0,72)]
    turn('shaker',h,q,'jade steel',N=32)
    turn('push cap',h,[(0,68),(21,68),(22,70),(22,82),(21,84),(18,86),(9,88),(0,88)],'pewter',N=36)
    for j in range(18):
        a=tau*j/18
        wire('knurl',h,'steel',[(.022*cos(a),.022*sin(a),z) for z in (.071,.081)],.00076,False,0)
    for j in range(9):
        a=tau*j/8
        r=.011 if j else 0
        pearl('perforation',h,'char',(r*cos(a),r*sin(a),.0883-.0004*bool(j)),.0019,.0019,.00042)
    for z in (.018,.047):
        circle('painted band',h,'ivory',(0,0,z),.0275 if z<.04 else .0266,.00119,28)
    for j in range(9):
        a=3.14+j*1.71
        pearl('chipped tin',h,'iron',(.02785*cos(a),.02785*sin(a),.031+.011*sin(j*4)),.001,.002,.003,(0,0,a))

def garnish(h,j):
    gen=random.Random(SEED+103+j)
    # Pickled ginger, chopped scallion, chili in oil. Each mound is modest.
    colors=[('ochre','bamboo','ochre'),('sprout','leaf','leaf'),('seal','rust','ochre')][j]
    for k in range(GARNISH[j]):
        a=gen.uniform(0,tau)
        r=.034*sqrt(gen.random())
        z=.0145+.006*(1-r/.034)
        center=(r*cos(a),r*sin(a),z)
        m=gen.choice(colors)
        rot=(gen.uniform(-.5,.5),gen.uniform(-.6,.6),gen.uniform(-pi,pi))
        if j==1:
            t=turn('green onion',h,[(2.6,0),(4.2,0),(4,6,1),(2.5,6),(2.6,0)],m+' sprout',center,rot,10)
            t.scale.y=gen.uniform(.6,1.23)
        elif j==2:
            pearl('fried chili',h,m,center,.0055,.0033,.0036,rot)
        else:
            box('ginger',h,m,center,(.016,.0023,.0034),.00071,rot)

def paper_bundle():
    # Folding takeaway wrap tied with cotton cord. One chit has slipped free.
    pr=root('wrapping papers',(-1.394,-.208,Z+.00021),(0,0,-.19))
    gen=random.Random(SEED+17)
    M['kraft']=s._mat(P+'straw paper','#AD8053',.81,grain=94,depth=.00012,var=.36)
    for i in range(7):
        o=box('paper leaves',pr,gen.choice(['kraft','kraft','pulp']),(gen.uniform(-.004,.005),gen.uniform(-.004,.004),.0022+i*.0042),
             (.173+gen.uniform(-.003,.008),.107+gen.uniform(-.006,.004),.00447),.00081,(0,0,gen.uniform(-.041,.035)))
        for v in o.data.vertices:
            v.co.z+=gen.uniform(-.0004,.00071)
    for j in range(2):
        x=-.028+j*.016
        wire('cotton tie',pr,'twine',[(x,-.056,.001),(x,-.058,.015),(x+.004,-.058,.03),(x+.004,-.054,.031),
            (x+.006,.049,.031),(x+.003,.056,.029),(x,.057,.002)],.0014,True)
    wire('knot',pr,'twine',[(-.022,-.031,.032),(-.011,-.039,.033),(-.007,-.026,.031),(.004,-.011,.041),(.017,-.009,.036),(.006,-.022,.032),(-.028,-.026,.032),(-.048,-.016,.033),(-.059,-.018,.032)],.00164)

def dish(pos,j,enamel=False,rotation=O):
    mat=['ivory','celadon','rust','ivory'][j] if not enamel else ['jade','ivory','ivory','ivory'][j]
    stripe=['ink','jade','ochre','ink'][j] if not enamel else ['ivory','seal','ink','jade'][j]
    h=turn('saucer' if enamel else 'relish',A,[(0,2),(24,2),(26,0,2),(32,0),(33,4),(43,7),(53,14,1),(55,16),(57,20,1),(56,22),(53,22),(50,17),(44,12),(36,8),(29,6),(0,6)],mat+' '+stripe+' biscuit',pos,rotation,N=44)
    if enamel:
        h.scale=(1.32,1.32,.81)
    else:
        h.scale=(1,1,1+j*.19)
        disc('dip',h,['soy','rust','stain'][j],(0,0,.009),.038,.003,N=36)
        garnish(h,j)
    for k in range(1+j%2):
        a=R.uniform(-2.82,-.45)
        pearl('chip',h,'biscuit',(.056*cos(a),.056*sin(a),.020),.0016,R.uniform(.002,.006),.0025,(0,0,a))

    return h

def seat(upper,lower):
    # Project the underside of the enamel onto the lower dish. A slight bite
    # keeps the tilted rims and feet in contact under render subdivision.
    from mathutils.bvhtree import BVHTree
    below=lower.matrix_basis
    surface=BVHTree.FromPolygons([below@v.co for v in lower.data.vertices],
                                 [tuple(p.vertices) for p in lower.data.polygons])
    lift=-.01
    m=upper.matrix_basis
    for v in upper.data.vertices:
        q=m@v.co
        hit=surface.ray_cast(q+Vector((0,0,.08)),Vector((0,0,-1)),.15)[0]
        if hit is not None: lift=max(lift,hit.z-q.z)
    upper.location.z+=lift-.00016

def tableware():
    west=tray(*WEST_TRAY)
    for j,p in enumerate(JARS):
        jar(west,p,j)
    east=tray(*EAST_TRAY)
    for j,p in enumerate(CRUETS):
        cruet(east,p,j)
    pepper(east)
    chilli_spills(west,east)
    enamel_mug()
    paper_bundle()
    for j in range(SAUCERS):
        top=dish((-.47+.0012*j,-.18+R.uniform(-.001,.001),Z-.0002+j*.0075),j,True,(.011*j,.007*j,R.uniform(-.33,.27)))
        if j: seat(top,last)
        last=top
    for j,(x,y) in enumerate(DISHES):
        dish((x,y,Z-.0003),j,False)
    for j,(x,y,r) in enumerate(LOOSE_LIDS):
        lid(A,(x,y,Z-.00025),r,False,(0,0,1.3-.41*j),[1,2,1][j])

def cotton(name,indigo=True):
    """Warp stripes and staggered slubs in metric UV space, including the returns."""
    m=bpy.data.materials.new(P+name)
    m.use_nodes=True
    nt=m.node_tree
    node=nt.nodes.new
    link=nt.links.new
    p=craft.principled(m)
    p.inputs['Sheen Weight'].default_value=.142
    p.inputs['Sheen Roughness'].default_value=.69
    p.inputs['Sheen Tint'].default_value=(*s.linear('#78899A' if indigo else '#B8906D'),1)
    uv=node('ShaderNodeTexCoord').outputs['UV']
    sep=node('ShaderNodeSeparateXYZ')
    link(uv,sep.inputs[0])
    u,v=sep.outputs[:2]
    def op(code,a,d=None):
        return craft._math(nt,code,a,d)
    def add(a,d): return op('ADD',a,d)
    def mul(a,d): return op('MULTIPLY',a,d)
    def noise(size,coord=uv,detail=3):
        n=node('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=size
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.64
        link(coord,n.inputs[0])
        return n.outputs[0]
    def mix(f,a,d):
        return craft._mix_color(nt,f,s.linear(a) if isinstance(a,str) else a,s.linear(d) if isinstance(d,str) else d)
    def ramp(a,rows):
        n=node('ShaderNodeValToRGB')
        e=n.color_ramp.elements
        for i,(x,c) in enumerate(rows):
            slot=e[i] if i<2 else e.new(x)
            slot.position=x
            slot.color=(c,c,c,1)
        link(a,n.inputs[0])
        return n.outputs[0]
    slubs=noise(498,detail=2)
    worn=noise(94)
    blot=noise(16)
    fuzz=noise(1940,detail=1)
    edge=add(u,mul(add(worn,-.5),.0022))
    rows=[(0,0),(.026,0),(.027,.61),(.030,.61),(.031,0),
          (.318,0),(.3185,.55),(.3198,.50),(.3203,0),(.3235,0),
          (.324,.78),(.3265,.80),(.327,0),(.332,0),(.3326,.36),
          (.342,.44),(.3426,0),(.345,0),(.3455,.86),(.347,.84),(.3476,0),
          (.379,0),(.38,.5),(.3815,.55),(.382,0)] if indigo else [
          (0,0),(.019,0),(.020,.72),(.023,.75),(.024,0),(.03,0),(.031,.8),(.039,.82),(.04,0),
          (.162,0),(.163,.89),(.166,.88),(.167,0),(.171,0),(.172,.79),(.173,.76),(.174,0)]
    # Scale the domain so a single yarn is represented by the ramp lookup.
    strip=ramp(mul(edge,2.47),[(x*2.47,t) for x,t in rows])
    if indigo:
        worn_band=ramp(mul(edge,2.47),[(0,0),(.581,0),(.585,.13),(.595,.12),
                         (.600,0),(.604,0),(.607,.27),(.611,.26),(.613,0),(.619,0),
                         (.622,.22),(.628,.21),(.63,0)])
        strip=op('MAXIMUM',strip,worn_band)
    fade=ramp(add(mul(worn,.46),mul(slubs,.54)),[(.23,.01),(.383,.26),(.51,.87),(.62,1)])
    stripes=mul(strip,add(.13,mul(fade,1.04)))
    warp=add(mul(u,tau/.000503),mul(slubs,2.8))
    weft=add(mul(v,tau/.000532),mul(slubs,2.36))
    yarn1=op('SINE',warp)
    yarn2=op('SINE',weft)
    over=mul(op('COSINE',mul(warp,.5)),op('COSINE',mul(weft,.5)))
    thread=op('MAXIMUM',add(yarn1,mul(.91,over)),add(yarn2,mul(-.91,over)))
    height=add(add(mul(thread,.34),mul(slubs,.56)),mul(fuzz,.71))
    bumpy=node('ShaderNodeBump')
    bumpy.inputs['Distance'].default_value=.000247
    bumpy.inputs['Strength'].default_value=.78
    link(height,bumpy.inputs['Height'])
    link(bumpy.outputs[0],p.inputs['Normal'])
    pale=add(mul(add(height,-.59),.76),mul(worn,.57))
    base=mix(pale,'#0E1E35' if indigo else '#593224','#5F81A2' if indigo else '#C59156')
    # Diffuse pigment from the rubbed-out weft and a warm tea coloured tide mark.
    white=mul(ramp(slubs,[(.36,.0),(.56,.04),(.66,.31),(.789,.43)]),op('MAXIMUM',0,yarn2))
    base=mix(white,base,'#A5AAAD' if indigo else '#D5AA7D')
    dyed=mix(stripes,base,mix(pale,'#848E89' if indigo else '#4C1D1B','#F5F4D9' if indigo else '#A94625'))
    damp=ramp(add(mul(blot,.74),mul(worn,.26)),[(.24,.97),(.376,.89),(.427,.53),(.443,.23),(.459,.056),(.51,0)])
    if indigo:
        # Fade the exposed folded return. Dye stays darkest underneath.
        grey=ramp(v,[(.12,0),(.263,.09),(.28,.28),(.318,.31),(.355,.0)])
        dyed=mix(grey,dyed,'#818174')
        dyed=mix(.16,dyed,'#0A1723')
        # Stains live in warp and weft coordinates. The tide clings to the
        # fibres at the boundary, in places leaving just an ochre outline.
        def spot(x,y,rx,ry):
            du=mul(add(u,-x),1/rx)
            dv=mul(add(v,-y),1/ry)
            d2=add(mul(du,du),mul(dv,dv))
            return add(mul(.44,d2),add(mul(.52,add(worn,-.5)),mul(.42,add(slubs,-.5))))
        bled=0
        for x,y,rx,ry in ((.206,.465,.019,.020),(.224,.45,.004,.005),
                           (.219,.452,.002,.003),(.299,.482,.016,.012),
                           (.308,.461,.004,.006),(.265,.291,.009,.007)):
            tint=ramp(spot(x,y,rx,ry),[(0,.78),(.22,.58),(.35,.61),(.4,.79),(.475,.12),(.61,0)])
            bled=op('MAXIMUM',bled,tint)
        dyed=mix(bled,dyed,'#442A1B')
        oil=ramp(spot(.246,.448,.017,.014),[(0,.15),(.28,.22),(.37,.58),(.44,.35),(.49,.03),(.57,0)])
        dyed=mix(oil,dyed,'#A57A38')
        soak=ramp(spot(.334,.464,.061,.041),[(0,.88),(.29,.73),(.435,.68),(.55,.13),(.71,0)])
        soaked=op('MAXIMUM',soak,mul(.54,bled))
        damp=op('MAXIMUM',soaked,damp)
        link(add(.114,mul(damp,-.083)),p.inputs['Sheen Weight'])
    wash=mix(mul(.79,damp),dyed,'#091B2F' if indigo else '#543726')
    tide=ramp(add(mul(noise(29),.74),mul(slubs,.26)),[(.24,.55),(.31,.35),(.34,.05),(.39,.0)])
    link(mix(tide,wash,'#604332'),p.inputs['Base Color'])
    link(add(.87,mul(damp,-.34)),p.inputs['Roughness'])
    # Arrange the procedural tree for the next department.
    depth={}
    def visit(n,i):
        if i<=depth.get(n,-1): return
        depth[n]=i
        for inp in n.inputs:
            if inp.is_linked: visit(inp.links[0].from_node,i+1)
    visit(p,0)
    counts={}
    for n,i in depth.items():
        if i:
            n.location=(-270*i,-370*counts.get(i,0))
            counts[i]=counts.get(i,0)+1
    return m

def folded_towel(indigo):
    if indigo:
        pos,size,yaw=b.RAG_POS,b.RAG_SIZE,b.RAG_YAW
        nx,ny=158,24
    else:
        pos,size,yaw=(1.388,-.368,Z+.068),(.211,.165,.030),-.196
        nx,ny=52,13
    parent=root('indigo' if indigo else 'kitchen wipe',pos,(0,0,yaw))
    w,d,h=size
    r=h*.106
    # Accordion path through the section. The last corner is folded back over the top.
    def path(u):
        result=[]
        edges=[.438,-.435,.406,-.366,.413,-.457]
        edges[1]+=.025*sin(u*17+2)+.038*cos(u*6)
        edges[2]+=.038*sin(u*11+2.71)
        edges[3]+=.054*sin(u*16.1)+.049*cos(u*4+1.8)
        edges[4]+=.028*sin(u*15+2)
        edges[5]+=.088*sin(1+u*9)-.045*sin(u*21)+.065*exp(-((u-.83)/.06)**2)
        if indigo:
            edges[1]-=.09*exp(-((u-.613)/.08)**2)
            edges[3]+=.11*exp(-((u-.44)/.068)**2)-.176*exp(-((u-.67)/.062)**2)
            edges[5]-=.43*exp(-((u-.96)/.073)**2)+.066*exp(-((u-.61)/.055)**2)
        for layer in range(5):
            t0=h*.057+2*layer*r
            for j in range(ny+1):
                t=j/ny
                y=d*(edges[layer]*(1-t)+edges[layer+1]*t)
                result.append((y,t0,layer*(d*.84+pi*r)+d*.84*t))
            # round return
            for j in range(1,9):
                a=pi*j/9
                result.append((y-(-1)**layer*r*sin(a),t0+r*(1-cos(a)),layer*(d*.84+pi*r)+d*.84+r*a))
        for j in range(4):
            result.append((y+d*.025*j,t0+r*2,5*(d*.84+pi*r)+d*.025*j))
        return result
    def drape(u,y,z):
        x=(u-.5)*w
        t=z/h
        a=y/d
        edge=u**10
        q=sin(15*u-3*a+1)
        # Side bias, compression wrinkles, two diagonal ridges.
        b1=exp(-((u-.694+.062*a+.018*sin(a*6))/.029)**2)
        b2=exp(-((u-.912-.095*a)/.051)**2)
        b3=exp(-((u-.381+.08*a)/.045)**2)
        xx=x+.003*sin(3*a+t*5)+.0028*sin(11*a+2*t)+edge*(.009*sin(7*a+1)-.014*t)
        yy=y+.0021*sin(58*u+1.3*t)+.004*sin(19*u+.38)+.002*q+.0014*sin(81*u-a*12)+.0012*sin(139*u+2*t)
        zz=z*(.814+.084*q+.068*cos(22*u+a*3))-.00045
        zz+=t*(.0021*sin(28*u+a*7)+.00145*sin(68*u-a*8)+.00054*cos(131*u+a*12)+.00039*sin(222*u-9*a))
        zz+=t*(.0068*b1+.0038*b2+.005*b3)+t**3*(.0013*sin(41*a+8*u)+.0012*sin(19*a-17*u))
        zz+=(t**2)*edge*(.004+.004*sin(a*7-.8))+.0027*(sin(u*41+t*7)*.5+.5)*edge
        if indigo:
            # The top corner sags over the shorter folds. A compressed pleat
            # buckles sideways above the mended part of the hem.
            length=max(0,-y-.060)
            bend=length/.032
            zz-=min(.019, .012*bend**1.55)
            yy+=.004*bend**2
            xx+=.004*bend
            zz+=.0022*exp(-((u-.545+.18*(a+.36))/.017)**2)*t**2
            yy+=.00175*sin(34*u+17*t)+.00054*cos(195*u+27*t)
            zz+=.0018*sin(51*u+21*t)*exp(-((t-.505)/.156)**2)
        if not indigo:
            # Slipping over the lunch tin at the front. Wrap the compressed returns
            # around the same axis, with larger bend radius for the upper layers.
            sy=sin(yaw)*xx+cos(yaw)*yy+pos[1]
            dist=-.431-sy
            if dist>0:
                angle=min(pi*.51,dist/.020)
                displacement=dist-(.017+zz)*sin(angle)
                xx+=sin(yaw)*displacement
                yy+=cos(yaw)*displacement
                zz=(.017+zz)*cos(angle)-.017-max(0,dist-.020*.51*pi)
            zz+=.053
        return (xx,yy,Z+zz-pos[2])
    v=[]; f=[]; coords=[]
    for i in range(nx+1):
        u=i/nx
        line=path(u)
        stride=len(line)
        for j,(y,z,v0) in enumerate(line):
            k=len(v)
            v.append(drape(u,y,z))
            coords.append((u*w,v0))
            if i and j:
                f.append((k-stride-1,k-stride,k,k-1))
    mat=cotton('washed cotton' if indigo else 'ochre cotton',indigo)
    ob=s._mesh(P+'dish cloth',v,f,mat,parent=parent,col=C,smooth=True)
    mesh=ob.data
    uv=mesh.uv_layers.new(name='warp weft')
    uv.data.foreach_set('uv',[c for face in f for i in face for c in coords[i]])
    solid=ob.modifiers.new('double cloth','SOLIDIFY')
    solid.thickness=.00298 if indigo else .00345
    solid.offset=0
    # Rolled ends with fine overcasting. The field of cotton hairs uses tapered ribbons.
    def pt(i,j):
        return Vector(v[i*stride+j%stride])
    def normal(i,j):
        j=j%stride
        a=pt(min(nx,i+1),j)-pt(max(i-1,0),j)
        d=pt(i,min(stride-1,j+1))-pt(i,max(0,j-1))
        return (a.cross(d) if indigo else d.cross(a)).normalized()
    gen=random.Random(COTTON_SEED)
    yarn='binding' if indigo else 'tea'
    for i in (0,nx):
        path=[pt(i,j)+Vector((gen.uniform(-.00041,.00041),0,0)) for j in range(stride)]
        wire('bound edge',parent,yarn,path,.00151)
    path=[pt(i,-1)+normal(i,-1)*.00157 for i in range(nx+1)]
    wire('rolled hem',parent,yarn,path,.00056)
    # Chain stitching along the turned-back lip.
    for i in range(1,nx,2):
        a=pt(i,-2)+normal(i,-2)*.00178
        d1=pt(i+1,-2)+normal(i+1,-2)*.00179
        wire('running stitch',parent,'weft' if i%7 else yarn,
             [a-Vector((0,0,.00042)),a,(a+d1)*.5+Vector((0,gen.uniform(-.00037,.00037),.00017)),d1,d1-Vector((0,0,.00042))],.000176,False,0)
    if indigo:
        # A blanket stitch has caught the layers at the right end.
        for j in range(stride-42,stride-1):
            n=normal(nx,j)
            a=pt(nx,j)
            d1=pt(nx,j+1)
            x=Vector((.002,0,0))
            x*=.95+.14*cos(2.71*j)
            corners=[a-n*.0015,a+x*.79-n*.0013,a+x*.89,d1+x*.72+n*.0015,d1+n*.00174,
                     pt(nx-1,j+1)+normal(nx-1,j+1)*.00176,pt(nx-1,j+1)]
            soft=[corners[0]]+[p.lerp(q,t) for p,q in zip(corners,corners[1:]) for t in (.24,.76)]+[corners[-1]]
            wire('overcast',parent,'weft' if j%9==0 else ('binding' if j%3==1 else 'blue yarn'),
                 soft,gen.uniform(.000111,.000182),False,0)
        # More broken loops right at the frayed corner and along the high points.
        fibres(parent,pt,normal,nx,ny,stride,gen)
        darn(parent,pt,normal,ny,stride)
        cotton_contact(parent,pt,ny)
    for k in range(LINT if indigo else 8):
        i=gen.randrange(nx*41//100,nx)
        j=gen.choice([ny+4,3*(ny+9)-5,-9,-7,-1])
        if k%8==0 and indigo:
            i=nx-gen.randrange(0,3)
            j=-gen.randrange(2,14)
        start=pt(i,j)
        dx=gen.uniform(.004,.016) if k%8==0 else gen.uniform(-.006,.006)
        dz=gen.uniform(-.012,-.002)
        dy=gen.uniform(-.008,-.003)
        if indigo:
            if k%5:
                dy*=.44
                dz*=gen.uniform(.31,.83)
            dx+=.0014
        pts=[]
        for l in range(24):
            t=l/23
            a=t*tau*(1+.37*sin(k))
            pts.append((dx*t+.0011*sin(a),dy*t-.0013*sin(pi*t)+.00061*sin(a*1.98),max(Z-pos[2]+.00018-start.z,dz*t+.0011*sin(a))))
        end=wire('loose end',parent,gen.choice([yarn,yarn,yarn,'blue yarn','weft' if k%6==0 else 'indigo']),pts,gen.uniform(.000057,.000128),False,0)
        end.location=start
        if indigo and k%4==0 and start.z>.001:
            for f in range(-8,137,5):
                wind=.14+.71*exp(-((f-33)/14)**2)+.38*exp(-((f-93)/11)**2)
                end.rotation_euler=(.32*wind*sin(f*.29+k),-.26*wind,.51*wind*sin(f*.4+k))
                end.keyframe_insert('rotation_euler',frame=f)
        for index,q in enumerate(end.data.splines[0].points):
            q.radius=1-.65*(index/23)**4

def fibres(parent,pt,normal,nx,ny,stride,gen):
    v=[]; f=[]; ids=[]
    for k in range(FIBRES):
        i=gen.randint(nx*46//100,nx-1)
        j=gen.choice([ny+4,3*(ny+9)-5,-9,-7,-1,-10,-11,-3,-8,-20,-23,-17,-29,-32,-35])
        if k%5==1:
            i=nx-1
            j=gen.randint(2,stride-4)
        q=gen.random()
        n=normal(i,j).lerp(normal(i+1,j),q).normalized()
        start=pt(i,j).lerp(pt(i+1,j),q)+n*.00136
        curl=gen.uniform(.4,1.4)
        lift=gen.uniform(.00056,.00186)
        w=gen.uniform(.000042,.000104)
        shade=gen.choice([0,0,1,1,1,1,2])
        dx=gen.uniform(-.0022,.0026)
        if i==nx-1: dx+=.0024
        for m in range(7):
            t=m/6
            a=t*tau*curl
            mid=start+n*lift*sin(t*pi*.86)+Vector((t*dx+.00037*sin(a),.00067*(cos(a)-1),.00051*sin(a)))
            dr=Vector((w*.83,w*.39,w*.58))*(1-.74*t)
            index=len(v)
            v.extend([mid-dr,mid+dr])
            if m:
                f.append((index-2,index-1,index+1,index))
                ids.append(shade)
    hair=s._mesh(P+'cotton nap',v,f,M['indigo'],parent=parent,col=C,smooth=True)
    hair.data.materials.append(M['blue yarn'])
    hair.data.materials.append(M['weft'])
    hair.data.polygons.foreach_set('material_index',ids)

def darn(parent,pt,normal,ny,stride):
    # A patch cut from a darker check, folded over the upper return.
    gen=random.Random(416)
    left,right=77,93
    j0,j1=stride-16,stride-2
    v=[];f=[];uv=[]
    def face(i,j,extra=0):
        return pt(i,j)+normal(i,j)*(.00193+extra)
    for i in range(left,right+1):
        dist=0
        for j in range(j0,j1+1):
            k=len(v)
            if j>j0: dist+=(pt(i,j)-pt(i,j-1)).length
            p=face(i,j,gen.uniform(-.00009,.00013))
            if i==left or i==right: p.x+=gen.uniform(-.00058,.00047)
            v.append(p)
            uv.append(((i-left)*.00254+.21*dist+.062,dist+.32))
            if i>left and j>j0:
                d=j1-j0+1
                f.append((k-d-1,k-1,k,k-d))
    patch=bpy.data.materials[P+'washed cotton']
    ob=s._mesh(P+'turned patch',v,f,patch,parent=parent,col=C,smooth=True)
    ob.modifiers.new('frayed edge','SOLIDIFY').thickness=.00054
    ob.data.uv_layers.new(name='reused cloth').data.foreach_set('uv',[n for poly in f for index in poly for n in uv[index]])
    for j in (j1-1,j1-4):
        line=[face(i,j,.00002) for i in range(left,right+1)]
        wire('worn seam',parent,'indigo',line,.00031,False,0)
        for i in range(left,right):
            if (i+j)%11 in (0,1): continue
            col='weft' if j==j1-4 else 'blue yarn'
            a,b=face(i,j,.00035),face(i+1,j,.00035)
            wire('darning',parent,col,[face(i,j,-.0005),a,a.lerp(b,.69)+Vector((0,0,gen.uniform(.00004,.00036))),a.lerp(b,.86),face(i+1,j,-.00042)],.000192,False,0)
    for i in (left,right):
        side=1 if i==left else -1
        for j in range(j0+2,j1-1):
            if gen.random()<.21: continue
            a,b=face(i,j,.0003),face(i+side,j+1,.00012)
            wire('tack',parent,gen.choice(['weft','blue yarn','binding']),
                 [face(i-side,j,-.00078),a,a.lerp(b,.5)+normal(i,j)*.00037,b,face(i+side,j+1,-.00064)],.000196,False,0)
    # Unravelled loops at the fold. Most of the ends still touch the surface.
    for k in range(88):
        i=gen.randrange(92,120)
        j=gen.randrange(j1-7,j1)
        a=face(i,j,-.00045)
        b=face(i+1,j+1,-.00056)
        lift=gen.uniform(.00041,.00163)
        pts=[a.lerp(b,t/8)+normal(i,j)*(sin(pi*t/8)*lift)+Vector((.00037*sin(.89*t),.00014*cos(1.17*t),.00017*sin(1.04*t))) for t in range(9)]
        wire('pulled loop',parent,gen.choice(['blue yarn','binding','binding','indigo','weft']),pts,gen.uniform(.000057,.00011),False,0)

def cotton_contact(parent,pt,ny):
    gen=random.Random(1696)
    film_finish('wicked moisture','#251A13',.246,.71,.09,126,(.72,1.8,1))
    rows=[]
    for i in range(63,157):
        p=pt(i,ny+4)
        p.z=Z-b.RAG_POS[2]+.000105
        w=.0073+.003*cos(i*.21)+.0029*sin(i*.69)+gen.uniform(-.0015,.0019)
        rows.append([p+Vector((-.002,.011,0)),p+Vector((.001,-w,0))])
    ribbon(parent,'wet under cotton','wicked moisture',rows)
    # A wipe carries water into the grain and leaves interrupted tails.
    for k in range(18):
        x=gen.uniform(-.007,.076)
        y=gen.uniform(.025,.052)
        spill(A,x,y,Z+gen.uniform(.00004,.00011),gen.uniform(.002,.014),gen.uniform(.00039,.0021),gen.uniform(-.19,.28),'wicked moisture',gen)
        if k%3:
            r=gen.uniform(.0004,.00193)
            pearl('capillary water',A,'dew',(x,y,Z+.00006),r,r*.8,r*.45)

def rounded_box(pr,n,profile,mats,w,d,rad):
    """Stamped sheet metal. Sections from bottom outward and up, with true rolled corners."""
    v=[]; f=[]; ids=[]
    count=32
    for j,(s0,z,slot) in enumerate(profile):
        for i in range(count):
            a=(i//8+.5)*pi/2
            t=(i//8+i%8/7)*pi/2
            v.append(((w/2-rad)*sqrt(2)*cos(a)+(rad+s0*.001)*cos(t),
                      (d/2-rad)*sqrt(2)*sin(a)+(rad+s0*.001)*sin(t),z*.001))
        if j:
            for i in range(count):
                a=(j-1)*count+i
                b0=(j-1)*count+(i+1)%count
                f.append((a,b0,b0+count,a+count))
                ids.append(slot)
    f.extend([tuple(range(count-1,-1,-1)),tuple(range(len(v)-count,len(v)))])
    ids.extend([0,0])
    ob=s._mesh(P+n,v,f,M[mats[0]],parent=pr,col=C,smooth=True)
    for m in mats[1:]:
        ob.data.materials.append(M[m])
    ob.data.polygons.foreach_set('material_index',ids)
    return ob

def tin():
    """Dented, closed aluminium lunch tin with an enamel lid and two spring clips."""
    pr=root('lunch tin',(1.389,-.360,Z-.0003))
    w,d=.236,.164
    rounded_box(pr,'storage',[
        (-10,0,0),(-6,0,0),(-3,1,2),(-1,4,2),(0,9,0),(0,29,0),(1,31,1),(1,32,0),
        (0,34,0),(0,38,0),(2,39,1),(2,40,2),(-1,41,2),(-1,42,2),
        (3,42,1),(4,43,1),(3,45,3),(3,50,3),(1,52,3),(-1,53,3),(-10,53,3)
    ],['pewter','steel','iron','jade'],w,d,.024)
    for side in (-1,1):
        x=.084*side
        box('spring plate',pr,'iron',(x,-.0825,.025),(.023,.003,.027),.001)
        disc('hinge',pr,'steel',(x,-.085,.031),.0037,.025,(0,pi/2,0),16)
        for a in (-1,1):
            disc('snap',pr,'brass',(x+a*.006,-.084,.017),.0026,.0023,(pi/2,0,0),12)
        wire('folded clip',pr,'steel',[(x-.01,-.086,.03),(x-.01,-.089,.041),(x-.007,-.089,.045),
                     (x+.007,-.089,.045),(x+.01,-.089,.041),(x+.01,-.086,.03)],.0016)
        box('thumb',pr,'steel',(x,-.0875,.023),(.014,.003,.016),.001,(-.21,0,0))
        wire('rib',pr,'steel',[(x-.006,-.091,.016),(x+.006,-.091,.016)],.00145)
    # Folded bail on its exposed side.
    wire('wire handle',pr,'iron',[(-.118,-.049,.038),(-.126,-.049,.036),(-.131,-.041,.006),(-.131,.036,.006),(-.122,.049,.038),(-.118,.049,.038)],.00234)
    for i in (-1,1):
        disc('handle stud',pr,'brass',(-.119,i*.049,.038),.005,.004,(0,pi/2,0),18)
    # Scrapes from being pushed into the stack.
    gen=random.Random(SEED+670)
    for i in range(11):
        x=gen.uniform(-.065,.023)
        z=gen.uniform(.011,.038)
        wire('abrasion',pr,'scoured' if i%3 else 'bronze_stain',[(x,-.08214,z),(x+.012,-.08214,z-.001),(x+.022,-.0821,z+.001)],gen.uniform(.00025,.00069),False,0)

def towels():
    folded_towel(True)
    tin()
    folded_towel(False)

def spill(pr,x,y,z,rx,ry,a,m,gen,n=19):
    """Thin splash with uneven surface tension along the outer lip."""
    v=[(x,y,z+.00033)]
    f=[]
    alpha=gen.uniform(0,tau)
    for i in range(n):
        t=tau*i/n
        p=1+.07*cos(3*t+alpha)+.17*sin(5*t-alpha)+.068*sin(7*t+alpha)+gen.uniform(-.11,.11)
        X,Y=rx*p*cos(t),ry*p*sin(t)
        for ratio,h in ((.9,.00031),(1,.000044)):
            v.append((x+ratio*(X*cos(a)-Y*sin(a)),y+ratio*(X*sin(a)+Y*cos(a)),z+h))
    for i in range(n):
        k,j=1+2*i,1+2*((i+1)%n)
        f.extend([(0,k,j),(k,k+1,j+1,j)])
    return s._mesh(P+'spatter',v,f,M[m],parent=pr,col=C,smooth=True)

def partial_ring(x,y,rx,ry,a,m,gen):
    # A dry break in each ring marks the point where the vessel lifted away.
    z=Z+gen.uniform(.00009,.00022)
    start=gen.random()*tau
    for i in range(3):
        pts=[]
        start+=gen.uniform(.15,.52)
        arc=gen.uniform(.81,1.64)
        for k in range(24):
            t=start+k*arc/23
            width=.064*sin(pi*k/23)**.34*(1+.47*sin(7*t)+.37*sin(21*t))+.004
            row=[]
            for dr in (-width,width):
                X=rx*(1+dr)*cos(t)
                Y=ry*(1+dr)*sin(t)
                row.append((x+X*cos(a)-Y*sin(a),y+X*sin(a)+Y*cos(a),z))
            pts.append(row)
        ribbon(A,'ring',m,pts)
        start+=arc

def stains(gen):
    film_finish('tea ring','#361803',.41,.76,.05,73)
    film_finish('darkened wood','#472418',.14,.54,.07,87,(.57,2.74,1))
    film_finish('splash','#503025',.074,.82,.14,55)
    # damp footprints left by the tools, with broken outlines
    for x,y,r in [(-1.19,-.285,.064),(-.46,-.18,.043),(.612,-.267,.042),
                  (1.10,-.22,.114),(-.709,-.375,.044),(-1.411,-.24,.041),(.928,-.388,.035)]:
        partial_ring(x,y,r*1.11,r*1.07,gen.random()*pi,'tea ring',gen)
    for x,y,a in [(-1.129,-.419,.22),(-.584,-.441,2.98),(.541,-.361,-.64)]:
        spill(A,x,y,Z+.0001,.026,.015,a,'darkened wood',gen,26)
        partial_ring(x,y,.027,.016,a,'splash',gen)
        for d in (.027,.064):
            spill(A,x+d*cos(a),y+d*sin(a),Z+.00004,.024,.0032,a,'darkened wood',gen,16)
    spill(A,1.093,-.217,Z+.00004,.126,.118,.05,'darkened wood',gen,43)
    for j in range(MARKS):
        x0,y0=gen.choice([(-1.263,-.345),(-.854,-.393),(-.527,-.041),(.782,-.385),(.615,-.403),(1.153,-.399)])
        x=x0+gen.uniform(-.09,.09)
        y=y0+gen.uniform(-.078,.074)
        r=gen.uniform(.002,.016)
        spill(A,x,y,Z+gen.uniform(.000021,.000092),r,gen.uniform(.34,.8)*r,gen.uniform(-.34,.34),
              gen.choice(['splash','tea ring','darkened wood']),gen)
        if j%2==0:
            pearl('splinter of water',A,'drop',(x+.011,y-.003,Z+.0002),.0029,.0015,.00095)

def receipt(x,y,a,i):
    """Dog-eared unprinted chit, a corner held down with the change."""
    gen=random.Random(SEED+i)
    p=root('order slip',(x,y,Z+.00011),(0,0,a))
    nx,ny=20,10
    v=[]; f=[]
    for l in range(ny+1):
        for k in range(nx+1):
            u,t=k/nx,l/ny
            crease=exp(-((u-.36+.18*t)/.052)**2)
            fold=exp(-((u-.77-.04*t)/.033)**2)
            dog=max(0,u+t-1.61)
            s0=.00033+.0029*crease+.0016*fold+.0031*(1-u)**9+.014*u**11*(1-t)**2
            s0+=.112*dog**2+.00083*sin(17*u+5*t+i)*sin(7*t+4*u)+gen.uniform(-.00023,.00027)
            vx=.121*(u-.5)-.042*dog**1.7
            vy=.061*(t-.5)-.033*dog**1.8
            if k in (0,nx): vx+=gen.uniform(-.002,.001)
            if l in (0,ny): vy+=gen.uniform(-.001,.001)
            index=len(v)
            v.append((vx,vy,max(.00008,s0)))
            if k and l: f.append((index-nx-2,index-nx-1,index,index-1))
    paper=s._mesh(P+'creased paper',v,f,M['pulp'],parent=p,col=C,smooth=False)
    paper.modifiers.new('paper edge','SOLIDIFY').thickness=.0004
    # torn red paper edge, no print
    paper.data.materials.append(M['rust'])
    for j in range(ny):
        if gen.random()>.16: paper.data.polygons[j*nx].material_index=1
    paper.shape_key_add(name='Rest')
    lift=paper.shape_key_add(name='Dog ear')
    for pt in lift.data:
        q=max(0,pt.co.x/.059)
        pt.co.z+=q**5*(.0102+.0068*sin(48*pt.co.y+i))
        pt.co.x-=q**5*.004
    for t in range(-22,147,4):
        f=t+i*21
        lift.value=(.5+.5*sin(.48*f))**2*(.12+.74*exp(-((f-56)/17)**2)+.54*exp(-((f-109)/11)**2))
        lift.keyframe_insert('value',frame=t)

def change():
    # Aluminium fen, rubbed brass and a two-coin stack on the chipped counter.
    places=[(-.476,-.378,0),(-.474,-.378,.00173),(-.487,-.405,0),(-.454,-.362,0),
            (-.396,-.391,.00085),(-.369,-.338,0),(-.519,-.325,0)]
    for j,(x,y,h) in enumerate(places[:COINS]):
        r=[.0112,.0105,.0091,.0096,.0115,.0102,.012][j]
        m='brass' if j in (3,6) else ('pewter' if j in (0,4) else 'steel')
        ob=turn('change',A,[(0,0),(r*1000-.4,0),(r*1000,.3),(r*1000,1.4),(r*1000-.35,1.8),(r*1000-1,1.8),(r*1000-1.5,1.39),(0,1.39)],m,(x,y,Z+h-.00006),(0,.014 if h else 0,j*1.49),24)
        if j in (1,4):
            pearl('rubbed relief',ob,'pewter',(.001,-.002,.00147),r*.69,r*.52,.00013)
        for side in (-1,1):
            pts=[(side*.73*r*cos(k*.2-1.37),.67*r*sin(k*.2-1.37),.00158) for k in range(14)]
            wire('wheat relief',ob,m,pts,.00025,False,0)
        for k in range(5):
            a=tau*k/5
            pearl('stamp',ob,m,(.0033*cos(a),.0033*sin(a),.00154),.0015,.0007,.00023,(0,0,a))

def bits():
    gen=random.Random(SCRAP_SEED)
    for j in range(SCRAPS+RICE):
        x,y=gen.choice([(-.778,-.388),(-1.152,-.426),(.838,-.407),(.626,-.378),(1.058,-.402)])
        x+=gen.uniform(-.09,.088)
        y+=gen.uniform(-.052,.059)
        a=gen.random()*pi
        if j>=SCRAPS:
            pearl('loose grain',A,'rice',(x,y,Z+.00077),.00117,gen.uniform(.0022,.0039),.00103,(0,0,a))
        elif j%3==1:
            # slanted cuts of spring onion, inner pale wall
            m='sprout' if j%2 else 'leaf'
            t=turn('scallion heel',A,[(2,0),(4,0),(4.1,3.4,1),(3.8,4,1),(2.2,4),(2,3.9),(2,0)],m+' sprout',
                   (x,y,Z-.00034),(0,.24,a),11)
            t.scale.y=gen.uniform(.57,1.22)
        else:
            length=gen.uniform(.007,.027)
            m=gen.choice(['leaf','sprout','leaf','ochre'])
            rows=[]
            for k in range(9):
                t=k/8
                row=[]
                for side in (-1,1):
                    dx=length*(t-.5)
                    dy=.003*sin(3*t)+side*.003*(.31+sin(t*pi)**.57)
                    row.append((x+dx*cos(a)-dy*sin(a),y+dx*sin(a)+dy*cos(a),
                        Z+.00087+.0007*sin(t*pi*2)+.003*t**6+.00083*side*cos(t*2)))
                rows.append(row)
            ob=ribbon(A,'chopping',m,rows)
            ob.modifiers.new('skin','SOLIDIFY').thickness=.00048

def wet_footprint():
    """Recent water on the work side, well behind the spoon and out of the
    last curl. A cup turned on a damp base leaves a broken, doubled lip."""
    gen=random.Random(931)
    cx,cy=.369,.077
    film_finish('wet grain','#4D2F19',.137,.62,.15,142,(.83,3.21,1))
    for j,(start,arc,rad,w) in enumerate([(1.87,2.94,.039,.0036),(-1.2,1.83,.039,.0017),
                                         (1.16,.48,.039,.0026),(2.89,1.08,.035,.0014)]):
        rows=[]; lip=[]
        for k in range(83):
            t=k/82
            a=start+arc*t
            r=rad+.00041*cos(14*a)+.00018*sin(43*a)
            width=w*sin(t*pi)**.65*(1+.39*cos(11*a)+.16*sin(49*a)+gen.uniform(-.13,.12))
            z=Z+.000072+j*.000008
            rows.append([(cx+(r+d)*cos(a),cy+(r+d)*sin(a),z) for d in (-width,width)])
            lip.append((cx+(r+width)*cos(a),cy+(r+width)*sin(a),z+.000026))
        ribbon(A,'damp foot','wet grain' if j!=3 else 'tea ring',rows)
        if j<2:
            for a,b in [(8,21),(24,39),(53,74)]:
                bead=wire('water at rim',A,'dew',lip[a:b],.00031 if j==0 else .00021,False,1)
                for k,pt in enumerate(bead.data.splines[0].points):
                    pt.radius=.12+sin(k*pi/(b-a-1))**.71*(.72+gen.random()*.42)
    for k in range(24):
        a=gen.uniform(2,4.26)
        r=gen.uniform(.039,.046)
        x,y=cx+r*cos(a),cy+r*sin(a)
        if k<8:
            x-=gen.uniform(.01,.071)
            y-=gen.uniform(.006,.028)
        rad=.00047+.00185*gen.random()**2
        pearl('splash speck',A,'dew',(x,y,Z+.00008),rad*1.18,rad,rad*.53,(0,0,a))
        if k%4==0:
            spill(A,x,y,Z+.000076,rad*4.73,rad*1.41,.157,'wet grain',gen,26)
    # Narrow strokes where a wet wipe parted around a raised grain.
    for k in range(8):
        x=.37+gen.uniform(-.032,.036)
        y=.023-.0022*k
        rows=[]
        for i in range(47):
            t=i/46
            w=gen.uniform(.00014,.00053)*sin(t*pi)**.48
            rows.append([(x+.073*t,y+.006*t-.003*t*t+d+.000072*sin(16*t+k),Z+.000061) for d in (-w,w)])
        ribbon(A,'wipe line','wicked moisture',rows)

def leftovers():
    stains(random.Random(SEED+538))
    wet_footprint()
    for i,args in enumerate(SLIPS): receipt(*args,i)
    change()
    bits()

def falling_water(pr):
    """Follow the moving rim until release, then inherit its horizontal velocity.
    Keys sample the ballistic path in world coordinates, no follow constraint in flight.
    """
    from mathutils import Euler
    # The pinched drops catch the kitchen and the dark wood in opposing
    # hemispheres. Clear cores, reflective skins and shaded refracted edge.
    m=M['dew'].copy()
    m.name=P+'silver drips'
    M['drip']=m
    bs=craft.principled(m)
    bs.inputs['Transmission Weight'].default_value=.51
    bs.inputs['Metallic'].default_value=.24
    bs.inputs['Coat Roughness'].default_value=.062
    nt=m.node_tree
    fres=nt.nodes.new('ShaderNodeLayerWeight')
    fres.inputs['Blend'].default_value=.52
    color=craft._mix_color(nt,fres.outputs['Facing'],s.linear('#F5E9C9'),s.linear('#343131'))
    nt.links.new(color,bs.inputs['Base Color'])
    gen=random.Random(DRIP_SEED)
    hinge=Vector(b.STRAINER_HOOK)+HOOK_LOW
    r=b.STRAINER_D/2
    for i,f in enumerate(DRIPS):
        a=-pi/2+gen.uniform(-.12,.175)
        local=Vector((r*cos(a),-.001,r*sin(a)))
        arm=pr.location+pr.rotation_euler.to_matrix() @ local
        def contact(t):
            return hinge+Euler(pendulum(f+t)).to_matrix() @ arm
        release=contact(0)-Vector((0,0,.0075))
        speed=(contact(.25)-contact(-.25))*(FPS*2)
        speed.z-=.063
        gravity=Vector((0,0,-GRAVITY))
        flight=(speed.z+sqrt(speed.z**2+2*GRAVITY*(release.z-Z)))/GRAVITY
        def point(t):
            return release+speed*t+gravity*(.5*t*t)
        impact=point(flight)
        span=gen.uniform(.00317,.00387)
        ob=turn('falling bead',A,[(0,-1.1),(.61,-.93),(.91,-.52),(1,-.17),(.95,.27),(.72,.63),(.28,.96),(0,1.38)],'drip',N=12)
        def record(t,loc,width,length):
            ob.location=loc
            ob.scale=(1000*span*width,1000*span*width,1000*span*length)
            ob.keyframe_insert('scale',frame=f+t)
            ob.keyframe_insert('location',frame=f+t)
        for t,w,l in [(-13,0,0),(-7,.48,.72),(-3,.94,1.42),(-1,1,1.89),(0,.86,1.71)]:
            record(t,contact(t)-Vector((0,0,l*.00436)),w,l)
        for t in (1,2,3,4,5,6,7):
            record(t,point(t/FPS),.93,1.16+t*.28)
        record(FPS*flight-.05,impact+Vector((0,0,.004)),1.24,1.14)
        record(FPS*flight+.38,impact,0,0)
        # Capillary neck on the lip grows with the drop, then snaps back.
        neck=turn('neck',pr,[(0,-6),(1.8,-5),(.99,-3),(1.21,-1),(2.6,0),(2.1,1),(0,1.45)],'dew',local,N=10)
        for t,width,length in [(-13,0,0),(-5,.76,.65),(-1,.86,1.01),(-.2,.56,1.23),
                               (.27,.49,1.33),(.8,.53,.37),(1.4,.61,.16),(5.1,0,0)]:
            neck.scale=(width,width,length)
            neck.keyframe_insert('scale',frame=f+t)
        if i in (1,3,5,6,8,10):
            pin=pearl('satellite',A,'dew',contact(.45),.00121)
            for t,fac in ((.47,0),(.86,.97),(2,1),(4,.92),(6,.87),(7.84,.83),(.48+flight*FPS,0)):
                dt=(t-.48)/FPS
                pin.location=contact(.47)+Vector((0,0,-.0064))+speed*dt+.5*gravity*dt*dt
                pin.scale=(fac*.00146,fac*.00146,fac*.0024*(1+.18*t))
                pin.keyframe_insert('scale',frame=f+t)
                pin.keyframe_insert('location',frame=f+t)
        # Secondary droplets limited to the nearby unoccupied counter.
        for j in range(3):
            v=Vector((gen.uniform(-.29,.29),gen.uniform(-.06,.29),gen.uniform(.33,.61)))
            ball=pearl('impact seed',A,'drop',impact,.001)
            for t,size in [(0,0),(.19,1),(.5,.91),(.9,.75),(1,0)]:
                dt=t*2*v.z/GRAVITY
                ball.location=impact+v*dt+.5*gravity*dt**2
                ball.scale=(size*.00123,size*.00123,size*.00177)
                ball.keyframe_insert('location',frame=f+(flight+dt)*FPS)
                ball.keyframe_insert('scale',frame=f+(flight+dt)*FPS)
        film=pearl('splat',A,'drop',impact+Vector((0,0,.00002+i*.000003)),.008)
        for t,sz in [(0,0),(.51,.79),(2,1),(8,.93),(21,.9)]:
            film.scale=(.0094*sz,.00815*sz,.00073*sz)
            film.keyframe_insert('scale',frame=f+flight*FPS+t)


def spare_spoon(pos,yaw,tilt,mat,band,number):
    """Porcelain tasting spoon built across the bowl and along the raised shank.
    The two rails along a section continue under the handle to close it."""
    section=[(-33,1,15,14),(-31,9,15,10),(-27,15,16,6),(-22,18,17,3),
             (-13,21,18,.8),(-8,21,18,.2),(0,20.6,18,0),(8,19,18.5,.2),
             (16,16,19,1.7),(22,13,19.5,4.1),(31,10.6,20,9.5),(38,9,22,14),
             (47,8,25,19.5),(62,8.4,31,25.6),(81,10,39,33),(88,11,41,35),
             (92,10.6,42,36.8),(96,8,41,37),(98,4.3,40,37),(99,.3,39,38)]
    v=[];f=[];ix=[]
    n=30
    for i,(x,w,lip,bottom) in enumerate(section):
        # Round keel, rolled rim, flute in the hollow stem.
        thick=min(3.1,(lip-bottom)*.71)
        p=[]
        for k in range(15):
            t=k/7-1
            p.append((t, bottom+(lip-bottom)*.936*abs(t)**2.85))
        p.append((.986,lip))
        for k in range(13):
            t=1-k/6
            p.append((t*.87,bottom+thick+(lip-bottom-thick)*abs(t)**2.65))
        p.append((-.986,lip))
        for k,(u,z) in enumerate(p):
            idx=len(v)
            v.append((x*.001,u*w*.001+.00048*sin(x*.063),z*.001))
            if i:
                next_k=i*n+(k+1)%n
                f.append((idx-n,next_k-n,next_k,idx))
                ix.append(int(k in (13,15,28,0) and (i+number*3)%16!=3))
    f.extend([tuple(range(n)),tuple(range(len(v)-1,len(v)-n-1,-1))])
    ix.extend([0,0])
    ob=s._mesh(P+'porcelain tasting spoon',v,f,M[mat],pos,tilt+(yaw,),A,C,True)
    ob.data.materials.append(M[band])
    ob.data.polygons.foreach_set('material_index',ix)
    b=pearl('spoon drip',ob,'stain' if number==0 else 'dew',(-.003,0,.00306),.009,.0062,.00117)
    for i in range(3):
        t=(.007+i*.003)
        pearl('blue dot',ob,band,(.08+t*.53,(i-1)*.003,.0371+t*.155),.00145,.00115,.00055)
    return ob

def service_spoons():
    last=None
    for k,(x,y,a,m,c) in enumerate([
        (-.678,-.39,-2.84,'celadon','jade'),(-.676,-.392,3.135,'rice','ink'),
        (-.678,-.396,-2.49,'ivory','rust'),(.99,-.423,-.168,'ivory','ink')]):
        cur=spare_spoon((x,y,Z-.0001),a,[(0,0),(.085,-.023),(-.125,-.064),(0,0)][k],m,c,k)
        if k in (1,2): seat(cur,last)
        last=cur
    # Worn chopsticks abandoned with the handles just past a spatter of sauce.
    for i,(x,y,ang) in enumerate([(-1.15,-.467,.172),(-1.126,-.486,.103)]):
        p=root('dropped chopstick',(x,y,Z+.0041),(0,pi/2-.009,ang),A)
        turn('strip of cane',p,[(0,0),(3,0,1),(3.1,29),(4.2,133),(4.95,226,2),(4.96,234),(4,235),(0,235)],('cane' if i else 'bamboo')+' stain char',N=9)
        for z0 in (.198,.209,.215):
            disc('lacquer',p,'seal' if z0!=.209 else 'rust',(0,0,z0),.00506,.0035,N=11)
    # A paste-board pile with an iron spike. Three corners have curled up.
    gen=random.Random(3399)
    h=root('chit spike',(-1.486,-.346,Z-.00021),(0,0,-.144),A)
    turn('cast foot',h,[(0,0),(31,0),(33,3),(33,6,1),(30,7),(17,9),(13,11,1),(6,12),(0,12)],'iron brass',N=24)
    turn('spike',h,[(0,10),(3.4,10),(2.24,34),(1.89,126),(0,140)],'pewter',N=14)
    for j in range(9):
        u=root('bill',(.004*sin(j),.006*cos(j),.012+.00131*j),(0,0,gen.uniform(-.6,.4)),h)
        v=[];f=[]
        for i in range(15):
            for k in range(8):
                x=i/14-.5
                y=k/7-.5
                idx=len(v)
                v.append((x*.105+gen.uniform(-.001,.001),y*.055,.0021*sin(9*x+.46*j+y*4)+.014*max(0,(x-y))**5+.00086*cos(k*1.7)))
                if i*k: f.append((idx-9,idx-1,idx,idx-8))
        paper=s._mesh(P+'torn slip',v,f,M['pulp' if j%3 else 'kraft'],parent=u,col=C,smooth=True)
        paper.modifiers.new('thick card','SOLIDIFY').thickness=.00074
        if j==8:
            paper.shape_key_add(name='flat')
            flap=paper.shape_key_add(name='draft')
            for q in flap.data:
                f=max(0,q.co.x/.052)**3
                q.co.z+=f*.014
                q.co.x-=f*.01
            for t in range(-15,145,3):
                flap.value=(.5+.5*cos(t*.35))*(.1+.86*exp(-((t-56)/21)**2)+.59*exp(-((t-106)/10)**2))
                flap.keyframe_insert('value',frame=t)
    # Bent nickel dish for change and a jumble of fen around its shallow foot.
    h=turn('cash saucer',A,[(0,1),(22,1),(25,0),(29,2),(39,15,1),(42,17),(42,19),(40,19),(36,14),(26,3),(0,3)],'pewter brass',
           (-.382,-.296,Z-.0002),(0,0,.31),N=36,warp=lambda r,z,a,j:(r+.00115*sin(6*a)*z/.019,z*(1+.075*cos(5*a))))
    for j,(x,y,z,m) in enumerate([(-.01,-.004,.004,'steel'),(.012,-.008,.004,'brass'),(.001,.009,.0054,'pewter'),(.005,-.003,.007,'steel'),(.002,-.001,.009,'brass')]):
        disc('cash',h,m,(x,y,z),.0108,.002,(.007*j,.012*j,j),20)
        circle('raised face',h,m,(x,y,z+.00087),.0094,.00029,20)
    # One coin slid down the dish and lodged on its edge.
    disc('slipping fen',h,'pewter',(.004,-.025,.0111),.011,.00196,(-.84,.014,0),24)

def kitchen_scraps():
    gen=random.Random(937)
    M['chilli']=s._mat(P+'fresh pepper','#AE2513',.227,.024,81,.000096,(1,2,2),'#B93A16',.32,.32)
    M['pith']=s._mat(P+'pith','#E8BE73',.58,.0,172,.00011)
    M['garlic']=s._mat(P+'peeled clove','#D5BA85',.395,.0,115,.00015,(2,2,.37),'#AA7655',.31)
    M['papery']=s._mat(P+'garlic skins','#9E6351',.71,.0,97,.00037,(2,1,.51),'#CCAA83')
    M['peppercorn']=s._mat(P+'cracked pepper','#B99669',.76,.0,308,.00022,wear='#644329')
    # Slant-cut half pepper, two rings, stray seeds.
    h=root('bird pepper',(.747,-.442,Z+.0091),(0,pi/2,.41),A)
    ob=turn('pepper half',h,[(0,0),(5,0,1),(8,1),(9,14),(8,34),(6,45),(4,54),(2.5,63),(0,65)],'chilli pith',N=20)
    for p in ob.data.vertices:
        t=p.co.z/.065
        p.co.y+=t*t*.023
        p.co.x+=.0066*t**2
        if t<.11: p.co.z+=p.co.y*.3
    disc('hollow',h,'rust',(0,0,-.00021),.0047,.00081,(.29,0,0),18)
    for x,y,rot in [(.72,-.429,.85),(.693,-.447,.29),(.712,-.462,.44)]:
        cut=turn('pepper ring',A,[(5,0,1),(9,0),(9,4,1),(8.5,5,1),(5,5),(5,0)],'chilli ochre',(x,y,Z+.00036),(.094,.05,rot),N=16)
        cut.scale.y=1.26
    for k in range(15):
        pearl('seed',A,'pith',(.713+gen.uniform(-.036,.04),-.44+gen.uniform(-.03,.018),Z+.00062),.00188,.00136,.00071,(.14,.1,k))
    # A crushed garlic clove with the loosened tunic curled beside it.
    for i,(x,y,r) in enumerate([(1.194,-.416,2.31),(1.175,-.436,2.88),(1.216,-.445,.257)]):
        pr=root('fresh garlic',(x,y,Z+.011),(0,pi/2,r),A)
        o=turn('clove',pr,[(0,0),(6,0,1),(10,5),(11,14),(10,22),(8,27),(5,33),(3,36),(1,42),(0,44)],'garlic biscuit' if i else 'papery biscuit',N=18)
        o.scale.y=1.28
        for p in o.data.vertices:
            t=p.co.z/.044
            p.co.x-=.009*t**3
            p.co.y+=.006*t**2
        for j in range(4):
            a=gen.uniform(0,tau)
            wire('root whisker',pr,'twine',[(.004*cos(a),.004*sin(a),.0004),(.005*cos(a),.006*sin(a),-.003),(.007*cos(a),.007*sin(a),gen.uniform(-.008,-.004))],.00054,False,0)
    for i in range(3):
        rows=[]
        for k in range(14):
            t=k/13
            x=1.192+.017*i+.038*t
            y=-.468-.007*i+.005*sin(t*4+i)
            w=.005*sin(t*pi)**.45
            z=Z+.00075+.017*t**5+.002*cos(t*7+i)**4
            rows.append([(x,y-w,z),(x,y+w,z+.004*sin(i+3*t)**2)])
        peel=ribbon(A,'peel','papery' if i==1 else 'pulp',rows)
        peel.modifiers.new('dry','SOLIDIFY').thickness=.00036
    # The holes on the cap clog. Knocking it out makes a loose fan of pepper.
    for i in range(90):
        r=gen.uniform(.00061,.00146)
        d=.029*gen.random()**2
        a=gen.uniform(0,tau)
        pearl('pepper',A,gen.choice(['peppercorn','peppercorn','pith','char']),(.844+1.62*d*cos(a),-.344+d*sin(a),Z+r*.52+.004*(1-d/.029)**3*gen.random()),r,r*1.22,r*.81,(.36,.38,a))

def glaze_damage(pr,section,j):
    q=ceramic_surface(section)
    gen=random.Random(870+j)
    # Breaks through the shoulder glaze. Darker fine cracks split in the clay.
    for k in range(4):
        a=-1.89+gen.uniform(-.89,1.09)
        z=gen.choice([57,63,78,80])
        w=gen.uniform(.0027,.0063)
        pearl('rim loss',pr,'biscuit',q(a,z,.16),.00142,w,.00273,(0,.21,a))
        for t in (-.11,.065):
            pearl('glaze speck',pr,'biscuit',q(a+t,z-2,.59),.00087,.00167,.00167,(0,0,a))
    start=-1.09 if j==0 else -1.94
    for i in range(2):
        z=69-i*17
        pts=[]
        for k in range(17):
            t=k/16
            a=start+.16*t+gen.uniform(-.036,.036)-i*.42*t
            pts.append(q(a,z-t*(41-12*i),.63 if j<2 else 1.16))
        wire('hairline',pr,'stain',pts,.00055,False,0)
    if j==2:
        # The clay is fluted. A scalloped wash only catches the raised edges.
        for k in range(7):
            a=-2.644+k*tau/19
            pts=[q(a+.006*sin(l),19+l*3,1.46) for l in range(11)]
            wire('flute',pr,'ivory',pts,.00109,False,0)

def old_label(pr,q):
    """A remnant of the red diamond paper, half stripped by repeated washing."""
    gen=random.Random(887)
    M['seal paper']=s._mat(P+'wetted seal paper','#96382A',.62,grain=119,depth=.00019,wear='#DAAE80',var=.45)
    M['old paste']=s._mat(P+'yellow paste','#BB9361',.73,grain=226,depth=.00016,wear='#654538',var=.55)
    v=[];f=[];idx=[]
    at=ceramic_surface(q)
    def lab(u,v):
        a=-1.825+u*.81
        z=61+32*v+3*u
        # Lift off the four raised rings of the stoneware bottle.
        base=at(a,z,.47)
        r=max(sqrt(base[0]**2+base[1]**2),.0475-.00052*min(1,abs(z-51)/15))
        return (r*cos(a),r*sin(a),z*.001)
    for i in range(23):
        t=i/11-1
        fade=(1-abs(t))**.87
        x0=-fade+gen.uniform(-.042,.025)
        x1=fade-gen.uniform(.01,.17)-.21*exp(-((t-.34)/.18)**2)
        for j in range(15):
            k=len(v)
            p=lab(x0+(x1-x0)*j/14,t+.021*sin(5*j+i))
            v.append(p)
            if j*i:
                f.append((k-16,k-1,k,k-15))
                idx.append(int(j==14 or gen.random()<.058))
    ob=s._mesh(P+'torn lozenge',v,f,M['seal paper'],parent=pr,col=C,smooth=True)
    ob.data.materials.append(M['old paste'])
    ob.data.polygons.foreach_set('material_index',idx)
    ob.modifiers.new('paper','SOLIDIFY').thickness=.00038
    for k in (-1,1):
        edge=[lab(-.79*(1-j/10),k*.825*j/10) for j in range(11)]
        wire('border',pr,'pulp',edge,.00124,False,0)
    # Blotted petals in a small chrysanthemum stamp. No words or branding.
    for k in range(8):
        a=tau*k/8
        pts=[]
        for l in range(7):
            t=l/6
            r=.27*t
            pts.append([lab(-.17+r*cos(a)+side*.069*sin(t*pi)*sin(a),r*sin(a)-side*.069*sin(t*pi)*cos(a)) for side in (-1,1)])
        obj=ribbon(pr,'stamp petal','old paste',pts)
        obj.scale=(1.011,1.011,1)
    for k in range(7):
        a=-1.79+gen.uniform(-.3,.48)
        z=gen.uniform(35,90)
        pearl('wet on paper',pr,'stain',(.0475*cos(a),.0475*sin(a),z*.001),.00078,.00163,.00375,(0,0,a))

def chilli_spills(west,east):
    gen=random.Random(5099)
    M['chilli_oil']=s._mat(P+'sticky lacquer','#812206',.117,.21,grain=81,depth=.00021,wear='#4A190B',var=.51,coat=.71)
    for x,y,w,d in [(-.867,-.34,.061,.028),(-1.221,-.415,.044,.016),(.60,-.397,.038,.015),(.913,-.341,.021,.014)]:
        spill(A,x,y,Z+.00012,w,d,.071,'chilli_oil' if x<-.79 and x>-1 else 'stain',gen,39)
        for k in range(8):
            a=gen.uniform(0,tau)
            r=gen.uniform(.0015,.0058)
            pearl('soy spots',A,gen.choice(['chilli_oil','soy','stain']),(x+w*cos(a)*1.28,y+d*sin(a)*1.47,Z+.00011),r*1.16,r,r*.26)
    for tray,x,y,m in [(west,.015,-.064,'chilli_oil'),(west,-.155,-.026,'stain'),(east,.045,-.016,'soy'),(east,-.078,-.056,'chilli_oil')]:
        spill(tray,x,y,.00263,.043,.017,-.21,m,gen)
        for j in range(6):
            k=x+gen.uniform(-.027,.024)
            dy=gen.uniform(-.013,.013)+y
            r=gen.uniform(.0014,.0034)
            pearl('clotted oil',tray,m,(k,dy,.0031),r,r*.8,r*.64)
    for x,y in [(-1.415,-.194),(-.798,-.202),(.706,-.439),(1.076,-.397),(-1.159,-.417)]:
        partial_ring(x,y,.058,.058,gen.random()*tau,'bronze_stain',gen)

def lift_hems():
    """A little air under the turned edges. Use exactly the same deformation
    for nap, overcasting and cloth. The weight on the wood stays fixed."""
    def smooth(t):
        t=min(1,max(0,t))
        return t*t*(3-2*t)
    def shift(p):
        x,y,z=p
        if indigo:
            # The dog ear juts out in front of all the other layers.
            a=smooth((x-.118)/.057)*smooth((-y-.058)/.048)
            return Vector((.0026,-.0028,.0047+.00097*sin(x*200)))*a
        # The edge slipping over the lunch tin is a loose flap.
        depth=-(x*sin(-.196)+y*cos(-.196))-.071
        a=smooth(depth/.044)*smooth((-z-.006)/.027)
        return Vector((.0032,-.0051,.0024))*a
    for indigo in (True,False):
        pr=bpy.data.objects[P+('indigo' if indigo else 'kitchen wipe')]
        for ob in pr.children:
            if ob.type not in ('CURVE','MESH') or 'wet under' in ob.name: continue
            mat=ob.matrix_basis
            rev=mat.to_3x3().inverted()
            if ob.type=='CURVE':
                pts=[p.co.xyz for s in ob.data.splines for p in s.points]
            else:
                pts=[p.co for p in ob.data.vertices]
            movement={}
            for i,p in enumerate(pts):
                q=shift(mat@p)
                if q.length_squared>1e-13: movement[i]=rev@q
            if not movement: continue
            ob.shape_key_add(name='Rest')
            gust=ob.shape_key_add(name='Breath under hem')
            for i,q in movement.items(): gust.data[i].co+=q
            for f in range(-12,142,3):
                t=f+(0 if indigo else 6)
                v=.098+.57*exp(-((t-39)/11)**2)+.34*exp(-((t-84)/6)**2)+.69*exp(-((t-99)/10)**2)
                gust.value=v*(.89+.26*sin(.355*t)+.098*cos(.517*t))
                gust.keyframe_insert('value',frame=f)

def batch_details():
    """Join the small static elements of each prop in its own coordinate system.
    The wire basket stays a set of editable poly splines. Shape keys, animation
    and objects with children keep their transforms.
    """
    from collections import defaultdict
    parts=list(C.objects)
    parents={ob.parent for ob in parts}
    meshes=defaultdict(list)
    curves=defaultdict(list)
    for ob in parts:
        if ob in parents or ob.animation_data or ob.modifiers or ob.type not in {'MESH','CURVE'}: continue
        label=ob.name.split('.')[0]
        if label.startswith(P+'small_') or ob.data.shape_keys: continue
        if ob.type=='MESH':
            if len(ob.data.polygons)>180 or len(ob.data.materials)!=1: continue
            meshes[ob.parent,label].append(ob)
        elif ob.type=='CURVE':
            data=ob.data
            if len(data.splines)!=1 or data.splines[0].type!='POLY': continue
            # Preserve radii on the knotted and tapered ends.
            if abs(ob.scale.length_squared-3)>.001: continue
            curves[ob.parent,label,data.bevel_resolution].append(ob)
    remove=[]
    for (pr,label),items in meshes.items():
        if len(items)<3: continue
        v=[]; f=[]; ms=[]; ix=[]; smooth=[]
        for ob in items:
            m=ob.data.materials[0]
            if m not in ms: ms.append(m)
            i=ms.index(m)
            off=len(v)
            mat=ob.matrix_basis
            v.extend(mat@pt.co for pt in ob.data.vertices)
            for q in ob.data.polygons:
                f.append(tuple(off+j for j in q.vertices))
                smooth.append(q.use_smooth)
                ix.append(i)
        out=s._mesh(label+' batch',v,f,ms[0],parent=pr,col=C)
        for m in ms[1:]: out.data.materials.append(m)
        out.data.polygons.foreach_set('material_index',ix)
        out.data.polygons.foreach_set('use_smooth',smooth)
        remove.extend(items)
    for (pr,label,res),items in curves.items():
        if len(items)<3: continue
        cd=bpy.data.curves.new(label+' lines','CURVE')
        cd.dimensions='3D'
        cd.bevel_depth=items[0].data.bevel_depth
        cd.bevel_resolution=res
        cd.use_fill_caps=True
        ms=[]
        for ob in items:
            old=ob.data
            m=old.materials[0]
            if m not in ms:
                ms.append(m)
                cd.materials.append(m)
            line=old.splines[0]
            mat=ob.matrix_basis
            path=cd.splines.new('POLY')
            path.material_index=ms.index(m)
            path.points.add(len(line.points)-1)
            path.use_cyclic_u=line.use_cyclic_u
            for pt,src in zip(path.points,line.points):
                pt.co=mat@src.co
                pt.radius=src.radius*old.bevel_depth/cd.bevel_depth
        s._obj(label+' lines',cd,O,O,pr,C)
        remove.extend(items)
    old={ob.data for ob in remove}
    bpy.data.batch_remove(ids=remove)
    unused=[d for d in old if not d.users]
    if unused: bpy.data.batch_remove(ids=unused)
