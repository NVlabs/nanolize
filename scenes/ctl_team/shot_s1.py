"""A light at the turning. Leftward dolly with a fluid head."""
import math
import bpy
from mathutils import Vector
import filmlook

LENS = 27.35
START = (5.42,-15.45,1.97)
END = (3.73,-14.95,2.01)
LOOK_A = (1.14,-1.16,2.25)
LOOK_B = (1.12,-1.18,2.22)

def _dolly(scene):
    cam = scene.camera
    cam.animation_data_clear()
    cam.data.lens = LENS
    cam.data.dof.focus_distance = 11.2
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 3.0
    for f in range(1,121):
        t = (f-1)/119
        pos = Vector(START).lerp(Vector(END),t)
        aim = Vector(LOOK_A).lerp(Vector(LOOK_B),t)
        r = (aim-pos).to_track_quat('-Z','Y').to_euler()
        # A fraction of a degree of drift as the operator follows the corner.
        r.x += .00048*math.sin(.096*f+.4)+.00018*math.sin(.173*f)
        r.z += .00065*math.sin(.086*f+1.4)+.00015*math.sin(.214*f+.8)
        cam.location = pos
        cam.rotation_euler = r
        for path in ('location','rotation_euler'):
            cam.keyframe_insert(data_path=path,frame=f)
    action = cam.animation_data.action
    action.name='S1_Around the corner'
    for fc in action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation='LINEAR'

def apply():
    sc=bpy.context.scene
    sample_cap=sc.cycles.samples
    filmlook.quality(sc,'wide')
    sc.cycles.samples=sample_cap
    filmlook.motion_blur(sc,.265)
    _dolly(sc)
    _gusts(sc)
    _light()
    _draft(sc)
    _cook(sc)
    glass=_banyan(sc)
    _handlebars(sc,glass)
    sc.view_settings.exposure += .20
    sc.frame_set(sc.frame_current)

def _area(name, p, target, color, energy, w,h,spread=160):
    la = bpy.data.lights.new("S1_"+name,'AREA')
    la.shape='RECTANGLE'
    la.size,la.size_y=w,h
    la.spread=math.radians(spread)
    la.energy=energy
    la.color=color
    la.cycles.max_bounces=1
    ob=bpy.data.objects.new(la.name, la)
    bpy.context.scene.collection.objects.link(ob)
    ob.location=p
    ob.rotation_euler=(Vector(target)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    return ob

def _light():
    # Exposure offsets leave the keyed energy of moving lights intact.
    offsets = (
        ('FRAME_LAMP_Pear',.68), ('HOUSE_LAMP_Kitchen',.49),
        ('LIFE_LAMP_Crossing',.96), ('WEST_LAMP_mender',.35),
        ('EAST_LAMP_tea_tube',.26), ('LOOK_lattice',1.76),
        ('LANE_LAMP_half_landing',.72), ('LOOK_East_ceramic',-.87), ('LIFE_LAMP_Paperglow',.93),
    )
    for name,ev in offsets:
        ob=bpy.data.objects.get(name)
        if ob and ob.type=='LIGHT':
            ob.data.exposure+=ev
    paper=bpy.data.materials.get('LIFE_EMIT_Lantern')
    if paper:
        bs=next(n for n in paper.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
        bs.inputs['Emission Strength'].default_value*=1.29
    # Use the left doorway opposite the stair to catch the wet flags further in.
    _area("Open kitchen", (2.88,10.47,1.95),(4.32,9.65,.53), (1,.46,.187),24,.75,1.38)
    _area("Sky shaft", (4.1,3.46,6.7),(4.2,4.7,1.15), (.42,.66,1),82,1.55,2.4,100)
    _area("Break in cloud", (-9.85,-5.52,6.6),(1.52,-.83,3.45), (1,.575,.348),90,2.6,1.35,81)
    _area("Wet bounce", (-.92,-5.72,.795),(.23,-2.76,.84), (1,.661,.414),6.3,2.18,.74,101)
    _area("Porcelain spill", (4.72,-2.58,4.44),(.92,-2.95,2.61),(.595,1.0,.841),46,1.02,.73,111)
    _area("Opposite doorway", (3.08,-14.33,2.54),(1.3,-12.3,1.96),(1,.653,.385),16,1.14,1.76,101)

# The low sprays of a street banyan over the track, on the camera bank.
# Positions measured from the middle of the move, then fixed in world space.
def _banyan(scene):
    import random
    from math import sin,cos,pi,exp,tau
    from mathutils import Quaternion
    rng=random.Random(4528)
    U=rng.uniform
    Z=Vector((0,0,1))
    col=bpy.data.collections.new("S1_Banyan")
    scene.collection.children.link(col)

    def mount(name,data,at,parent=None):
        ob=bpy.data.objects.new('S1_'+name,data)
        col.objects.link(ob)
        ob.parent=parent
        ob.location=at
        return ob

    mats=[]
    def surface(name,rgb,rough,film=.0,scatter=0):
        mat=bpy.data.materials.new('S1_'+name)
        mat.diffuse_color=(*rgb,1)
        mat.use_nodes=True
        nt=mat.node_tree
        n=nt.nodes.new
        link=nt.links.new
        bs=nt.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value=rough
        bs.inputs['Coat Weight'].default_value=film
        bs.inputs['Coat Roughness'].default_value=.135
        coord=n('ShaderNodeTexCoord')
        noise=n('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=68 if scatter else 36
        noise.inputs['Detail'].default_value=4.4
        link(coord.outputs['Object'],noise.inputs['Vector'])
        tint=n('ShaderNodeValToRGB')
        tint.color_ramp.elements[0].position=.21
        tint.color_ramp.elements[0].color=(*(a*.39 for a in rgb),1)
        tint.color_ramp.elements[1].position=.76
        tint.color_ramp.elements[1].color=(rgb[0]*1.84,rgb[1]*1.39,rgb[2]*1.23,1)
        link(noise.outputs['Fac'],tint.inputs[0])
        link(tint.outputs[0],bs.inputs['Base Color'])
        bump=n('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.00036 if scatter else .002
        bump.inputs['Strength'].default_value=.48
        link(noise.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs[0], bs.inputs['Normal'])
        if scatter:
            trans=n('ShaderNodeBsdfTranslucent')
            link(tint.outputs[0],trans.inputs[0])
            mix=n('ShaderNodeMixShader')
            mix.inputs[0].default_value=scatter
            link(bs.outputs[0],mix.inputs[1])
            link(trans.outputs[0],mix.inputs[2])
            link(mix.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
        mats.append(mat)
        return len(mats)-1
    wood=surface("Twigs",(.081,.043,.023),.54,.25)
    stem=surface("Petiole",(.18,.135,.038),.39,.18)
    rib=surface("Midrib",(.112,.17,.042),.36,.23,.2)
    leaves=[surface("Laurel",c,.34,.355,.26) for c in ((.024,.079,.02),(.052,.13,.025),
                (.014,.065,.033),(.061,.097,.014),(.094,.142,.034),(.241,.076,.024))]
    glass=bpy.data.materials.new('S1_Rain')
    glass.use_nodes=True
    bs=glass.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(.81,.91,1,1)
    bs.inputs['Roughness'].default_value=.035
    bs.inputs['Transmission Weight'].default_value=.94
    bs.inputs['IOR'].default_value=1.335
    water=len(mats)
    mats.append(glass)

    class Mesh:
        def __init__(self):
            self.v=[]; self.f=[]; self.m=[]
        def row(self,strip,last,material,closed=False):
            i=len(self.v)
            self.v.extend(strip)
            if last is not None:
                for j in range(len(strip) if closed else len(strip)-1):
                    k=(j+1)%len(strip)
                    self.f.append((last+j,last+k,i+k,i+j))
                    self.m.append(material)
            return i
        def stick(self,path,r0,r1,mat,steps=6):
            last=None
            for j,p in enumerate(path):
                d=(path[min(len(path)-1,j+1)]-path[max(j-1,0)]).normalized()
                a=d.orthogonal().normalized() if last is None else b.cross(d).normalized()
                b=d.cross(a)
                r=r0+(r1-r0)*j/(len(path)-1)
                last=self.row([p+(a*cos(tau*i/steps)+b*sin(tau*i/steps))*r for i in range(steps)],last,mat,True)
        def drop(self,p,r):
            last=None
            for h,w in ((-1.32,.03),(-1.2,.51),(-.9,.89),(-.45,1),(.1,.89),(.81,.55),(1.78,.14)):
                last=self.row([p+Vector((w*cos(i*tau/9),w*sin(i*tau/9),h))*r for i in range(9)],last,water,True)
        def finish(self,name,pos,parent=None):
            data=bpy.data.meshes.new('S1_'+name)
            data.from_pydata(self.v,[],self.f)
            for m in mats:data.materials.append(m)
            data.polygons.foreach_set('material_index',self.m)
            data.polygons.foreach_set('use_smooth',[True]*len(self.f))
            data.update()
            return mount(name,data,pos,parent)

    def blade(m,a,d,scale,autumn):
        d=d.normalized()
        end=a+d*.021
        m.stick([a,end],.00135,.00085,stem)
        side=d.cross(Vector((U(-.46,.46),U(-.6,.6),1))).normalized()
        side=Quaternion(d,U(-.97,.97))@side
        normal=side.cross(d)
        length=U(.109,.188)*scale
        half=length*U(.167,.224)
        bend=U(.087,.26)
        turn=U(-.77,.73)
        bias=U(-.081,.081)
        phase=U(0,tau)
        material=leaves[5] if autumn else rng.choice(leaves[:5])
        def point(t,u):
            b=side*cos(turn*t)+normal*sin(turn*t)
            n=b.cross(d)
            width=(.012+sin(pi*t)**.74*(.87+.175*sin(t*4.27)))*half
            drift=length*(d*t+side*bias*sin(pi*t)+Z*(.104*sin(pi*t)-bend*t**2))
            fold=abs(u)*.208+u*u*(.061*sin(13*t+phase)+.04*sin(23*t+phase))
            return end+drift+width*(b*u+n*fold)
        last=None
        for i in range(19):
            t=i/18.
            last=m.row([point(t,u) for u in (-1,-.66,-.315,-.052,0,.052,.315,.66,1)],last,material)
        m.stick([point(i/18,0) for i in range(18)],.00106,.00019,rib,4)
        for k in range(1,6):
            for s in (1,-1):
                t0=.014*s+.132*k
                path=[point(t0+.126*u+.029*u*u,u*s*.823) for u in (0,.29,.57,.81,1.)]
                m.stick(path,.00039,.00013,rib,3)
        if rng.random()<.31:
            m.drop(point(1,0)-Z*.004,U(.00205,.0041))
        for j in range(rng.randrange(5)):
            m.drop(point(U(.24,.85),U(-.94,.94)),U(.00083,.00231))

    def wind(ob,axis,gain,delay,phase):
        for f in range(-5,127,3):
            t=f-delay
            gust=exp(-((t-31)/11)**2)+.86*exp(-((t-93)/13)**2)-.26*exp(-((t-47)/10)**2)
            a=gain*(gust+.23*sin(t*.141+phase)+.13*cos(t*.26+phase)+.085*sin(t*.45+phase)*gust)
            ob.rotation_euler=Quaternion(axis,a).to_euler()
            ob.keyframe_insert(data_path='rotation_euler',frame=f)
        ob.animation_data.action.name='S1_Sway'

    def frond(start,end,size,index,parent):
        m=Mesh()
        direction=end-start
        side=direction.cross(Z).normalized()
        wobble=side*U(-.052,.052)+Z*U(.044,.103)
        pts=[direction*(j/12)+wobble*sin(pi*j/12)+side*(.013*sin(3*pi*j/12)) for j in range(13)]
        m.stick(pts,.0054,.0012,wood)
        phase=U(0,tau)
        for j in range(3,13):
            tip=(pts[j]-pts[j-1]).normalized()
            d=tip*U(.46,1.1)+side*((-1)**j)*U(.49,1.12)+Z*U(-.62,.71)
            blade(m,pts[j],d,size,j>10 and index%5==2)
        ob=m.finish('Spray',start,parent)
        wind(ob,direction.cross(Vector((1,-.22,.17))).normalized(),U(.125,.25),U(1,6)+index*.29,phase)

    def bough(points,count):
        m=Mesh()
        origin=Vector(points[0])
        p=[Vector(v)-origin for v in points]
        m.stick(p,.022,.005,wood,9)
        pivot=m.finish('Overhang',origin)
        wind(pivot,Vector((.16,-.85,.29)).normalized(),.029,U(-2,2),U(0,tau))
        for j in range(count):
            t=(j+.25)/count*(len(p)-1)
            i=int(t)
            start=p[i].lerp(p[i+1],t-i)
            sgn=1 if j%2 else -1
            d=Vector((U(-.07,.374),sgn*U(.097,.31),-U(.126,.385)))
            frond(start,start+d,U(.86,1.09),j,pivot)
    bough([(.13,-11.85,4.11),(.54,-11.78,3.923),(.834,-11.73,3.905),(1.06,-11.57,3.87),
           (1.38,-11.31,3.934),(1.568,-11.11,3.888),(1.786,-10.92,3.862)],18)
    bough([(-.16,-11.48,4.08),(.02,-11.29,3.93),(.135,-11.22,3.71),(.274,-11.18,3.632),
           (.393,-11.13,3.472)],9)
    bough([(.36,-11.56,4.1),(.55,-11.56,3.89),(.84,-11.55,3.74),(1.04,-11.47,3.71),
           (1.243,-11.45,3.774),(1.62,-11.37,3.737)],16)

    return glass

def _handlebars(scene,glass):
    """The top of a roadster parked on this bank. Real wicker weave, sprung
    thumb bell, fluted rubber, water on the chrome and a checked towel."""
    import random,craft
    from math import sin,cos,pi,tau,exp
    rng=random.Random(1986)
    U=rng.uniform
    X,Y,Z=(Vector(v) for v in [(1,0,0),(0,1,0),(0,0,1)])
    vs=[]; fs=[]; ms=[]; mats=[]
    def surface(name,color,rough,metal=0,coat=.25,relief=0):
        mat=bpy.data.materials.new('S1_'+name)
        mat.diffuse_color=(*color,1)
        bs=craft.principled(mat)
        bs.inputs['Base Color'].default_value=(*color,1)
        bs.inputs['Roughness'].default_value=rough
        bs.inputs['Metallic'].default_value=metal
        bs.inputs['Coat Weight'].default_value=coat
        bs.inputs['Coat Roughness'].default_value=.156
        craft.vary(mat,.006,.52,.19,41,len(mats))
        if relief:
            nt=mat.node_tree
            bump=nt.nodes.new('ShaderNodeBump')
            bump.inputs['Distance'].default_value=relief
            nt.links.new(craft._noise(nt,177,2).outputs['Fac'],bump.inputs['Height'])
            nt.links.new(bump.outputs[0],bs.inputs['Normal'])
        mats.append(mat)
        return len(mats)-1
    cr=surface('Bars',(.38,.353,.308),.202,.92,.202,.00012)
    nickel=surface('Chrome',(.64,.637,.581),.105,.96,.13,.00006)
    brass=surface('Brass',(.367,.202,.054),.261,.8,.32,.00017)
    enamel=surface('Lacquer',(.009,.023,.026),.296,.36,.52,.0002)
    gum=surface('Rubber',(.028,.019,.016),.4,0,.18,.00032)
    tyre=surface('Tread',(.014,.011,.012),.57,0,.12,.0007)
    wicker=[surface('Rush',c,.52,.0,.26,.00038) for c in ((.142,.066,.024),(.19,.104,.046),(.094,.044,.018),(.216,.133,.067))]
    cotton=surface('Cotton',(.041,.067,.129),.68,0,.09,.00048)
    thread=surface('Thread',(.291,.263,.191),.57,0,.09,.00029)
    water=len(mats)
    mats.append(glass)
    def row(r,last,mat,wrap=True):
        i=len(vs);vs.extend(r)
        if last is not None:
            for j in range(len(r) if wrap else len(r)-1):
                k=(j+1)%len(r)
                fs.append((last+j,last+k,i+k,i+j));ms.append(mat)
        return i
    def tube(path,r,mat,n=8):
        last=None
        for j,p in enumerate(path):
            d=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
            a=d.orthogonal().normalized() if last is None else b.cross(d).normalized()
            b=d.cross(a)
            rad=r[j] if isinstance(r,list) else r
            last=row([p+rad*(a*cos(tau*i/n)+b*sin(tau*i/n)) for i in range(n)],last,mat)
    def lathe(p,axis,profile,mat,n=20):
        d=axis.normalized()
        a=d.orthogonal().normalized();b=d.cross(a)
        circle=[a*cos(tau*i/n)+b*sin(tau*i/n) for i in range(n)]
        last=None
        for h,r in profile:
            last=row([p+d*h+q*r for q in circle],last,mat)
    def collar(p,axis,h,r,mat,n=18):
        b=min(.0011,h*.23,r*.15)
        lathe(p,axis,[(0,.0001),(0,r-b),(b,r),(h-b,r),(h,r-b),(h,.0001)],mat,n)
    def bez(p,q,r,s):
        return [p*(1-t)**3+q*(3*t*(1-t)**2)+r*(3*t*t*(1-t))+s*t**3 for t in (j/16 for j in range(17))]
    def drop(p,r,d=Z):
        lathe(p,d,[(z*r,w*r) for z,w in [(-.45,.33),(0,.97),(.32,.95),(.63,.69),(.82,.013)]],water,7)

    # Swept handlebar and bell
    centre=1.104*Z
    tube([centre-.215*Z-.04*Y,centre-.147*Z-.04*Y,centre-.076*Z-.068*Y,centre-.044*Z-.068*Y,centre],.0135,cr,16)
    collar(centre-X*.02,X,.04,.023,enamel)
    collar(centre+Z*.015,Z,.011,.0068,cr,6)
    for s in [-1,1]:
        bar=bez(centre+s*.019*X,centre+s*.16*X,centre+s*.142*X+.024*Y+.065*Z,centre+s*.202*X-.035*Y+.071*Z)
        d=(X*(s*.41)-Y*.91-Z*.075).normalized()
        base=bar[-1]+d*.111
        tube(bar+[base,base+d*.135],.0117,nickel,16)
        collar(centre+s*.023*X,s*X,.033,.0128,cr)
        collar(base,d,.129,.017,gum)
        for j in range(29):
            collar(base+d*(.004+j*.0042),d,.0017,.01835 if j%7 else .019,gum)
        collar(base+d*.125,d,.007,.0202,cr)
        collar(base+d*.13,d,.004,.014,gum)
        collar(base,d,.006,.0198,brass)
        # Brake pivot, chromed lever with rolled end, curled cable.
        collar(base-d*.025,d,.019,.0158,cr)
        joint=base+X*s*.037-d*.025-Z*.023
        tube([base-d*.015,joint],.009,enamel)
        collar(joint-Z*.006,Z,.017,.0075,nickel)
        lever=bez(joint,joint+X*s*.045,joint+X*s*.065-Y*.103,joint+X*s*.092-Y*.118)
        tube(lever,[.007-.003*j/16 for j in range(17)],cr)
        collar(lever[-1],d,.009,.007,cr)
        cable=bez(joint,joint+Y*.174-Z*.038,Y*.036-X*s*.073+Z*1.053,Z*.791-X*s*.023+Y*.041)
        tube(cable,.0037,tyre)
        tube(cable[:3],.005,brass)
        for i in range(40):
            p=rng.choice(bar)+Vector((U(-.004,.004),U(-.006,.006),.0108))
            drop(p,U(.00065,.0022))
        if s==1:
            b=base-.064*d-.011*X
            collar(b-d*.008,d,.021,.0148,brass)
            collar(b,Z,.028,.005,cr)
            b+=Z*.022
            collar(b,Z,.006,.034,enamel,36)
            lathe(b,Z,[(.006,.031),(.008,.035),(.009,.036),(.011,.036),(.012,.034),(.018,.033),(.024,.031),(.029,.025),(.032,.018),(.034,.004)],nickel,48)
            collar(b+Z*.034,Z,.003,.0052,brass,6)
            for j in range(43):
                a=U(0,tau);r=U(.005,.032)
                p=b+X*r*cos(a)+Y*r*sin(a)+Z*(.0345-.008*(r/.029)**2-.004*(r/.031)**6)
                drop(p,U(.00061,.00186))
            tube([b,b-X*.038-Y*.028,b-X*.034-Y*.044+Z*.008],.0042,brass)
            collar(b-X*.042-Y*.044+Z*.008,X,.016,.0068,gum)
    # Frame and the upper arc of the mudguard.
    crown=Vector((0,.063,.75))
    neck=Vector((0,-.042,.977))
    tube([crown,neck],.0198,enamel,18)
    for d in [.017,.024,.187,.199,.215]:
        collar(crown+(neck-crown).normalized()*d,neck-crown,.009,.0225,brass if d==.187 else cr)
    tube([neck-Z*.045,neck-Y*.65-Z*.107],.015,enamel,18)
    tube([crown+Z*.079,crown-Z*.45-Y*.472],.018,enamel,18)
    hub=Vector((0,.221,.344))
    p=[hub+Vector((0,.35*sin(a),.35*cos(a))) for a in (i*tau/144 for i in range(-72,73))]
    collar(hub-X*.067,X,.134,.0145,cr,16)
    for side in [-1,1]:
        collar(hub+X*side*.028,X*side,.008,.031,cr,24)
        collar(hub+X*side*.055,X*side,.013,.012,brass,6)
    tube(p,.022,tyre,12)
    tube([hub+(v-hub)*.928 for v in p],.009,cr,10)
    for j in range(-18,18):
        tube([hub+X*.033*(-1)**j,hub+(p[72+j*4]-hub)*.923],.0011,cr,5)
    last=None
    for a in (i*.045 for i in range(-36,21)):
        d=Vector((0,sin(a),cos(a)))
        last=row([hub+d*(.364+.021*cos(j*.21))+X*.03*sin(j*.21) for j in range(-7,8)],last,enamel,False)
    for s in [-1,1]:
        tube([crown,crown+X*s*.04-Z*.026,hub+X*s*.047],.012,enamel,12)
        tube([hub+X*s*.053,Vector((s*.126,.306,.777))],.004,cr)
        tube([neck+X*s*.022,Vector((s*.114,.098,.955))],.005,cr)

    # Tapered market basket. Sample its rounded corners by arc along rim.
    def rim(a,t,gap=0):
        i=int(a*4)%4
        u=(a*4)%1
        x = .133+.029*t
        y = .094+.022*t
        s = 1 if i<2 else -1
        if i%2==0:
            if u<.8:
                q=Vector((x,(2*u/.8-1)*y,0));out=X
            else:
                w=(u-.8)*2.5*pi
                q=Vector((x,y,0));out=X*cos(w)+Y*sin(w)
        else:
            if u<.8:
                q=Vector(((1-2*u/.8)*x,y,0));out=Y
            else:
                w=(u-.8)*2.5*pi
                q=Vector((-x,y,0));out=Y*cos(w)-X*sin(w)
        return s*(q+out*(.038+gap+.0013*sin(a*19*tau+t*3)))+Y*.242+Z*(.785+.255*t+.004*sin(3*tau*a)+.0017*sin(tau*a*8))
    for j in range(56):
        tube([rim(j/56,t/16) for t in range(17)],.0038,rng.choice(wicker))
    for j in range(38):
        t=j/38
        path=[rim(i/224,t,.0057*cos(i*pi/4+j*pi)) for i in range(225)]
        tube(path,.00323,rng.choice(wicker),6)
    for t in [0,.993,1.016]:
        tube([rim(i/224,t) for i in range(225)],.0067,wicker[2],8)
    for j in range(135):
        a=j/135
        p=rim(a,1)
        u=(rim(a,1,.01)-p).normalized()
        tube([p+.009*(u*cos(i*tau/11)+Z*1.15*sin(i*tau/11)) for i in range(12)],.0026,rng.choice(wicker),5)
        if j%2==0:drop(p+Z*.011,U(.0008,.0021))

    # Two unequal, curved leather straps lashed round the rear rods.
    leather=surface("Harness",(.078,.022,.011),.43,0,.23,.00057)
    russet=surface("Waxed linen",(.219,.084,.036),.49)
    for s in (-1,1):
        x=s*(.103 if s>0 else .119)
        last=None
        band=[(.117,.90),(.096,.985),(.08,1.023),(.073,1.041),(.078,1.053),(.093,1.059),(.11,1.051),(.116,1.03),(.114,.93)]
        for y,z in band:
            last=row([Vector((x+w,y,z)) for w in [-.013,.013]],last,leather,False)
        for w in [-.012,.012]:
            tube([Vector((x+w,y,z)) for y,z in band],.00225,leather)
            for j in range(9):
                t=(j+.52)/9
                a=Vector((x+w*.76,.115-.021*t,.90+.085*t))
                tube([a,a+Z*.005-Y*.001],.00076,russet,4)
        for z in [.933,.98,1.022]:
            collar(Vector((x,.115-(z-.90)*.273,z)),-Y,.006,.004,brass,12)
        q=Vector((x,.089,.989))
        tube([q+Vector((a,0,b)) for a,b in ((-.017,-.01),(-.017,.01),(.017,.01),(.017,-.01),(-.017,-.01))],.0021,brass)
        tube([q-Z*.011-Y*.002,q+Z*.011-Y*.002],.0016,cr)
    # Worn handlebar wrap and a few knots of red string by the clamp.
    string=surface("Cotton string",(.373,.026,.014),.63,0,.11)
    tube([centre+X*(.060+.015*i/130)+.0128*(Z*cos(i*.413)+Y*sin(i*.413)) for i in range(131)],.00112,string,5)
    for i in range(2):
        tube(bez(centre+X*.067-Z*.011,centre+X*.073-Y*.021-Z*.01,centre+X*.082-Z*.036,centre+X*(.073+.021*i)-Z*(.053+.012*i)),.00141,string,6)
    lathe(Y*.236,Z,[(.793,.001),(.793,.084),(.987,.112),(1.016,.1),(1.054,.082),(1.069,.052),(1.071,.0001)],cotton)
    def make(name):
        data=bpy.data.meshes.new('S1_'+name)
        data.from_pydata(vs,[],fs)
        for mat in mats:data.materials.append(mat)
        data.polygons.foreach_set('material_index',ms)
        data.polygons.foreach_set('use_smooth',[True]*len(fs))
        data.update()
        ob=bpy.data.objects.new('S1_'+name,data)
        scene.collection.objects.link(ob)
        vs.clear()
        fs.clear()
        ms.clear()
        return ob
    bike=make('Roadster')
    bike.location=(1.77,-12.24,.023)
    bike.rotation_euler=(.021,-.052,.166)
    # Patterned cotton over the parcel, one loose corner over the lip.
    last=None
    for j in range(65):
        t=j/64
        r=[]
        for k in range(49):
            a=k/48
            x= -.126+.587*t if t<.57 else .209+.012*sin((t-.57)*7)
            y=.233+.012*sin(5*t)+.192*(a-.5)*(1-.39*t)
            z=1.085-.48*(t-.26)**2 if t<.5 else 1.05735-.416*(t-.5)
            z-=.109*exp(-(t/.078)**2)
            z+=.012*sin(16*a+3*t)+.007*cos(29*a-2*t)+.009*sin(11*t+7*a)
            if t>.48:
                z+=.03*sin(min((t-.48)*17,pi))+.034*(a-.52)
                x+=.009*cos(16*a+3*t)+.006*sin(22*a-7*t)
            r.append(Vector((x,y,z)))
        last=row(r,last,thread if j in [6,17,18,35,38,55,57,60,61] else cotton,False)
        if j>0:
            for k in [2,6,7,24,26,41,42,46]:
                ms[-48+k]=thread
    for k in range(0,49):
        p=r[k]
        tube([p,p+Vector((.002,.002*sin(k),-.008)),p+Vector((.004,.004*cos(k),U(-.029,-.012)))],.00091,thread if k%4==0 else cotton,4)
    cloth=make("Checked towel")
    cloth.parent=bike
    cloth.shape_key_add(name="Damp cotton")
    cloth.data.shape_keys.name="S1_Towel"
    for j in range(3):
        key=cloth.shape_key_add(name="Swirl",from_mix=False)
        key.slider_min=-1.4
        key.slider_max=1.6
        for i,v in enumerate(cloth.data.vertices):
            x,y,z=v.co
            if x<.199:continue
            u=(y-.233)/.139
            r=min(1,max(0,(1.047-z)/.19))**1.43
            shift=Vector((.065,-.016,.022)) if j==0 else Vector((.029,-.009,.008))*sin(9*u+r*5+j*pi*.5)
            key.data[i].co=v.co+shift*r
        for f in range(-3,126,3):
            gust=exp(-((f-36)/12)**2)+.93*exp(-((f-93)/11)**2)
            key.value=.26+.83*gust+.104*cos(f*.149) if j==0 else (.32+.46*gust)*sin(.264*f+j*pi*.5)
            key.keyframe_insert(data_path='value',frame=f)
    cloth.data.shape_keys.animation_data.action.name="S1_Flutter"

def _gusts(scene):
    # Give just the free edges a little more travel in the long shot.
    # Keep the wind beats at 34 and 94 and the knot by the leak pinned.
    def gain(data,path,factor):
        anim=getattr(data,'animation_data',None)
        if not anim or not anim.action:return
        for fcu in anim.action.fcurves:
            if not fcu.data_path.endswith(path):continue
            for key in fcu.keyframe_points:
                key.co.y*=factor
                key.handle_left.y*=factor
                key.handle_right.y*=factor
            fcu.update()

    for key in bpy.data.shape_keys:
        if key.name.startswith('WIRE_Wash_sheet'):
            gain(key,'.value',1.42)
        if key.name.startswith('FRAME_WetHem'):
            for block in list(key.key_blocks)[1:]:
                block.slider_max=1.6
                block.slider_min=-1.6
            gain(key,'.value',1.31)
    for ob in scene.objects:
        if ob.name.startswith('WIRE_Whip'):
            gain(ob,'rotation_euler',1.26)
        elif ob.name=='LIFE_Wire eye':
            gain(ob,'rotation_euler',1.49)

def _draft(scene):
    import craft
    # Bend the existing advected steam, opening only the upper part.
    # Keep the footprint at the pot and feathered edges within the volume.
    plume=bpy.data.objects.get('LIFE_Hot convection')
    if plume:
        nt=plume.data.materials[0].node_tree
        tags={n.label:n for n in nt.nodes if n.label}
        split=next(n for n in nt.nodes if n.type=='SEPXYZ' and n.inputs[0].links[0].from_node.type=='TEX_COORD')
        x,y,z=split.outputs
        consumers=[l.to_socket for l in x.links]
        ramp=craft._math(nt,'MULTIPLY',z,1.38,True)
        width=craft._math(nt,'ADD',1,craft._math(nt,'MULTIPLY',ramp,.62))
        warped=craft._math(nt,'DIVIDE',x,width)
        for dst in consumers:nt.links.new(warped,dst)
        for v in plume.data.vertices:
            if v.co.z>0:v.co.x*=1.91
        plume.data.update()
        tags['Steam density'].inputs[0].default_value*=.335
        wind=tags['Wind from left']
        wind.inputs[0].default_value=.052
        wind.inputs[1].links[0].from_node.inputs[0].default_value=.337
        # Sharper separation between sheets from the two sides of the rim.
        tags['Twin rim sources'].inputs[1].links[0].from_node.inputs[0].default_value=15.8

    beam=bpy.data.objects.get('LIFE_LAMP_Crossing')
    if beam:
        # Delay recovery from the dip by 4.5 frames at 0.329 metres/frame.
        for fc in beam.animation_data.action.fcurves:
            if fc.data_path=='rotation_euler' and fc.array_index==0:
                for k in fc.keyframe_points:
                    k.co.x+=4.5*min(1,max(0,(k.co.x-48)/14))
                fc.update()
        for fc in beam.data.animation_data.action.fcurves:
            if fc.data_path=='energy':
                for k in fc.keyframe_points:
                    k.co.y*=1-.76*min(1,max(0,(k.co.x-66)/10))
                fc.update()

    # Bring the nearest drips into the strip of white reflection.
    drops=('LIFE_Capillary arc','LIFE_Dimple rim','LIFE_From the wires',
           'LIFE_Upturned splash','LIFE_Kicked up','LIFE_Returning wave','LIFE_Caught air')
    for ob in scene.objects:
        if not ob.name.startswith(drops): continue
        if ob.location.y < -8.3:
            ob.delta_location=(.125,2.04,0)
        if ob.name.startswith('LIFE_Capillary arc') and ob.location.x<3:
            ob.delta_scale=(1.74,1.74,1.85)


def _cook(scene):
    """An older cook in profile leaning over the boiler. All the acting
    is baked here: rigid head, weight shift, elbow solve and stirring arc."""
    import craft, random
    from math import sin,cos,pi,tau,sqrt,exp
    from mathutils import Vector as V
    if not bpy.data.collections.get('FIRE'):return
    col=bpy.data.collections.new('S1_Kitchen')
    scene.collection.children.link(col)
    mats=[]
    def fabric(name,c,rough):
        m=bpy.data.materials.new('S1_'+name)
        p=craft.principled(m)
        p.inputs['Base Color'].default_value=(*c,1)
        p.inputs['Roughness'].default_value=rough
        if rough>.6:p.inputs['Sheen Weight'].default_value=.25
        craft.vary(m,.007,.32,.1,68,len(mats))
        mats.append(m)
        return len(mats)-1
    skin=fabric('Copper',(.356,.147,.084),.54)
    blush=fabric('Sienna',(.263,.075,.041),.52)
    lip=fabric('Umber',(.111,.022,.016),.54)
    hair=fabric('Twist',(.013,.008,.006),.51)
    ash=fabric('Silver',(.086,.071,.061),.46)
    tie=fabric('Twine',(.38,.023,.017),.57)
    blue=fabric('Work cotton',(.021,.053,.112),.74)
    trim=fabric('Turned cuff',(.061,.103,.159),.73)
    ivory=fabric('Flour sack',(.426,.354,.259),.76)
    wood=fabric('Bamboo stirring sticks',(.42,.209,.064),.42)
    # Small resist-printed dots in the indigo, mapped in rest space.
    nt=mats[blue].node_tree
    dye=craft.principled(mats[blue]).inputs['Base Color']
    co=nt.nodes.new('ShaderNodeTexCoord')
    scale=nt.nodes.new('ShaderNodeVectorMath')
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(.8,.95,1.19)
    nt.links.new(co.outputs['Generated'],scale.inputs[0])
    dots=nt.nodes.new('ShaderNodeTexVoronoi')
    dots.inputs['Scale'].default_value=36
    dots.inputs['Randomness'].default_value=.52
    nt.links.new(scale.outputs[0],dots.inputs['Vector'])
    mask=craft._math(nt,'LESS_THAN',dots.outputs['Distance'],.203)
    nt.links.new(craft._mix_color(nt,mask,dye.links[0].from_socket,(.39,.38,.31)),dye)
    X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
    vs=[];fs=[];ms=[]
    def ring(points,mat,first=False):
        i=len(vs)
        n=len(points)
        vs.extend(points)
        if first:return
        for k in range(n):
            a,b=i+k,i+(k+1)%n
            fs.append((a-n,b-n,b,a))
            ms.append(mat)
    def oval(c,r,mat,n=16):
        for j in range(11):
            a=pi*(j/10-.5)*.999
            ring([V(c)+V((r[0]*cos(a)*cos(tau*i/n),r[1]*cos(a)*sin(tau*i/n),r[2]*sin(a))) for i in range(n)],mat,j==0)
    def tube(path,r,mat,n=8,pleats=0):
        for j,p in enumerate(path):
            d=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
            a=d.orthogonal().normalized() if j==0 else b.cross(d).normalized()
            b=d.cross(a)
            rad=r[j] if isinstance(r,list) else r
            ring([p+rad*(a*cos(t)+b*sin(t))*(1+pleats*(sin(6*t+j*.65)+.66*cos(3*t+j))) for t in (tau*i/n for i in range(n))],mat,j==0)
    def finish(name):
        me=bpy.data.meshes.new('S1_'+name)
        me.from_pydata(vs,[],fs)
        for m in mats:me.materials.append(m)
        me.polygons.foreach_set('material_index',ms)
        me.polygons.foreach_set('use_smooth',[True]*len(fs))
        me.update()
        ob=bpy.data.objects.new(me.name,me)
        col.objects.link(ob)
        return ob
    def reset():
        vs.clear();fs.clear();ms.clear()

    # Head in local profile, +X forward, +Y toward the street.
    for z,cx,rx,ry in [(-.117,.067,.006,.012),(-.112,.055,.029,.031),
              (-.102,.037,.051,.047),(-.079,.016,.069,.057),(-.061,.009,.077,.062),
              (-.036,.005,.082,.069),(-.023,.001,.088,.071),(-.006,-.004,.085,.071),
              (.009,-.004,.092,.073),(.041,-.006,.092,.075),(.076,-.009,.083,.071),
              (.094,-.012,.061,.059),(.111,-.014,.03,.028),(.115,-.014,.001,.001)]:
        ring([V((cx+rx*cos(i*tau/32),ry*sin(i*tau/32),z)) for i in range(32)],skin,z==-.117)
    for z,cx,rx,ry in [(-.054,.084,.004,.008),(-.046,.091,.012,.016),
                 (-.038,.093,.014,.012),(-.031,.092,.011,.009),(.008,.081,.004,.009)]:
        ring([V((cx+rx*cos(i*tau/14),ry*sin(i*tau/14),z)) for i in range(14)],skin,z==-.054)
    for sign in (-1,1):
        oval((.094,.009*sign,-.047),(.005,.004,.0028),lip)
        oval((-.01,.071*sign,-.025),(.018,.009,.03),skin)
        oval((-.008,.078*sign,-.024),(.009,.003,.017),blush)
        oval((-.004,.078*sign,-.048),(.005,.005,.005),ivory)
        tube([V((.082-.017*t**1.5,sign*(.013+.033*t),-.009-.004*sin(t*pi)-.001*t)) for t in (i/8 for i in range(9))],.002,hair)
        tube([V((.089-.024*t**1.4,sign*(.011+.039*t),.006+.007*sin(t*pi)-.003*t)) for t in (i/8 for i in range(9))],.003,hair)
    oval((.084,0,-.066),(.007,.02,.007),blush)
    oval((.086,0,-.065),(.006,.018,.0016),lip)
    def scalp(a,t):
        theta=t*(1.91-.76*cos(a)-.103*cos(2*a)+.16*exp(-((cos(a)-.27)/.13)**2))
        return V((-.012+.108*sin(theta)*cos(a),.086*sin(theta)*sin(a),.014+.119*cos(theta)))
    for j in range(21):
        ring([scalp(i*tau/52,1-.999*j/20) for i in range(52)],hair,j==0)
    oval((-.118,0,.083),(.059,.065,.059),hair,24)
    rng=random.Random(90)
    for k in range(65):
        a=rng.uniform(.05,2.9)
        path=[scalp(a+.41*(1-t),t)*1.018 for t in [1,.92,.84,.74,.62,.49,.4,.31]]
        tube(path,rng.uniform(.0005,.0017),ash if k%8==0 else hair,5)
    for k in range(20):
        a=k*.043
        path=[V((-.119+.055*cos(t),.061*sin(t)*sin(a+.98),.083+.054*sin(t)*cos(a+.98)+.013*cos(t+a))) for t in (tau*i/22 for i in range(23))]
        tube(path,.0035,ash if k in (3,12) else hair,6)
    tube([V((-.094+.024*cos(t),.058*sin(t),.059+.035*cos(t))) for t in (tau*i/28 for i in range(29))],.005,tie)
    for k in range(11):
        p=scalp(1.11+.025*k,.867)
        tube([p,p+V((.001,.004,-.031)),p+V((.006,.003,-.062)),p+V((.012,-.001,-.086+.003*k))],[.003,.002,.001,.0001],hair,5)
    head=finish('Chignon')
    reset()

    # Body turns into the pot. A second hand braces against the back counter.
    front=V((-.809,-.588,0))
    left=Z.cross(front)
    root=V((-.427,-1.354,0))
    def pose(f):
        reset()
        a=tau*(f-8)/96
        b=.085*cos(2*a)+a
        lift=exp(-((f-73)/15)**2)
        lean=.045*sin(b-.4)-.047*lift
        def body(u,v,z):
            return root+front*(u+lean*max(0,(z-.95)/.6))+left*v+Z*z
        head.location=body(.229,.016,1.681-.019*sin(b)+.011*lift)
        head.rotation_euler=(.07+.053*cos(b),.37+.096*sin(b)-.092*lift,-2.63+.15*sin(b+.56))
        for path in ('location','rotation_euler'):head.keyframe_insert(path,frame=f)
        tube([body(.093,0,1.443),body(.106,0,1.515),body(.118,0,1.581),head.location-front*.058-Z*.011],[.081,.061,.049,.048],skin,18)
        for j,(z,u,w,d) in enumerate([(.57,-.03,.18,.14),(.84,-.03,.19,.14),(1.034,-.016,.157,.112),
                (1.085,-.004,.174,.118),(1.121,.009,.166,.128),(1.158,.016,.174,.131),
                (1.206,.027,.176,.122),(1.31,.067,.182,.138),(1.392,.079,.193,.131),
                (1.457,.088,.206,.118),(1.487,.094,.205,.113),(1.516,.108,.183,.105),
                (1.535,.113,.139,.087),(1.553,.116,.088,.082),(1.574,.134,.076,.068)]):
            ring([body(u+d*cos(t)*(1.13+.078*sin(t*7+j*.74)),w*sin(t)*(1.07+.061*cos(t*9-j*.57)),
                       z+.006*sin(4*t+j*.87)-(.015*sin(t)**2 if z>1.466 else 0)) for t in (tau*i/36 for i in range(36))],trim if j>=13 else blue,j==0)
        for j in range(4):
            u=-.006+j*.004
            ring([body(u+.134*cos(t),.181*sin(t),1.103+j*.011+.009*sin(t*2)) for t in (tau*i/32 for i in range(32))],ivory,j==0)
        # Faded apron, crossed back straps, double rolled cotton sleeves.
        for sign in [-1,1]:
            strap=[body(u,v*sign,z) for u,v,z in [(.173,.12,1.155),(.195,.115,1.35),(.201,.1,1.463),
                (.161,.099,1.523),(.119,.09,1.548),(.054,.101,1.533),(-.017,.111,1.455),
                (-.069,.076,1.345),(-.104,-.062,1.228),(-.105,-.122,1.108)]]
            for i in range(-2,3):tube([p+i*.006*left for p in strap],.0039,ivory,6)
        for j in range(21):
            t=j/20
            row=[body(.123+t*.104-.038*v*v,.139*v,1.108+.319*t-.019*sin(t*pi)) for v in (i/9 for i in range(-9,10))]
            i=len(vs)
            vs.extend(row)
            if j:
                for k in range(i,i+18):
                    fs.append((k-19,k-18,k+1,k));ms.append(ivory)
        # Over the left shoulder a damp terry towel with woven red bands.
        points=[(.202,.125,1.32),(.198,.119,1.465),(.173,.128,1.519),(.105,.116,1.558),
                (.053,.103,1.556),(-.006,.125,1.501),(-.057,.115,1.399),
                (-.095,.101,1.302),(-.137,.116,1.193)]
        for j in range(41):
            section=min(7,j//5)
            u,v,z=V(points[section]).lerp(V(points[section+1]),j/5-section)
            i=len(vs)
            for k in range(15):
                a=k/14-.5
                fold=.013*sin(15*a+.19*j)+.008*sin(28*a-.04*j)
                vs.append(body(u+fold*cos(j*.109),v+a*.099+.008*sin(j*.3),z+fold*sin(j*.109)+.022*a))
            if j:
                for h in range(i,i+14):
                    fs.append((h-15,h-14,h+1,h))
                    ms.append(tie if j in (35,38) else trim if h-i in (1,12) else ivory)
        for side in (-1,1):
            shoulder=body(.095,side*.17,1.469+.012*lift)
            if side<0:
                elbow=body(.12,-.229,1.215)
                grip=V((-.722,-1.614,1.134))
            else:
                grip=V((-.701+.071*cos(b),-1.843+.05*sin(b),1.581+.034*sin(2*b)+.10*lift))
                axis=(grip-shoulder).normalized()
                out=V((.26,-.56,-1.34))
                out=(out-axis*axis.dot(out)).normalized()
                dist=(shoulder-grip).length
                run=(dist**2+.296**2-.339**2)/(2*dist)
                elbow=shoulder+axis*run+out*sqrt(max(.001,.296**2-run**2))
            upper=elbow-shoulder
            lower=grip-elbow
            sleeve=[(-.209,.013),(-.153,.061),(-.047,.085),(.086,.094),(.199,.093),(.289,.084),
                    (.352,.087),(.384,.092),(.427,.075),(.50,.088),(.559,.085),(.581,.081),
                    (.59,.088),(.617,.09),(.64,.085),(.687,.083),(.71,.086),(.745,.081),(.749,.065),(.722,.043)]
            tube([shoulder+upper*t for t,r in sleeve[:12]],[r for t,r in sleeve[:12]],blue,24,.092)
            tube([shoulder+upper*t for t,r in sleeve[11:]],[r for t,r in sleeve[11:]],trim,24,.062)
            tube([shoulder+upper*.66,elbow-.076*upper,elbow,elbow+.11*lower,elbow+.27*lower,
                  elbow+.43*lower,elbow+.68*lower,elbow+.807*lower,grip],
                  [.054,.05,.047,.046,.048,.043,.031,.026,.025],skin,18)
            oval(grip,(.044,.036,.044),skin)
            if side==1:
                base=V((-.93+.097*cos(b-.48),-2.077+.086*sin(b-.48),1.396))
                shaft=(grip-base).normalized()
                across=shaft.cross(Y).normalized()
                for sign in (-1,1):
                    tube([grip-.478*shaft+sign*across*.013,grip+sign*across*.007,grip+.072*shaft+sign*across*.006],[.004,.006,.006],wood)
                for j in range(4):
                    p=grip+(j-1.5)*.018*shaft
                    tube([p-.023*X-.01*Y,p-.028*X-.025*Y,p-.009*X-.033*Y,p+.009*X-.027*Y,p+.011*X-.015*Y],
                         [.012,.011,.01,.009,.008],skin)
                tube([grip+.032*X,grip+.032*X+.035*Z,grip-.003*X+.039*Z],[.02,.015,.012],skin)
    pose(0)
    cook=finish('Stirring')
    cook.shape_key_add(name='Rest')
    cook.data.shape_keys.name='S1_Stir'
    # Each sculpted pose blends to the following one over five frames.
    for f in range(5,126,5):
        pose(f)
        key=cook.shape_key_add(name='Stroke',from_mix=False)
        key.data.foreach_set('co',[c for v in vs for c in v])
        for t,w in ((f-5,0),(f,1),(f+5,0)):
            key.value=w
            key.keyframe_insert('value',frame=t)
    action=cook.data.shape_keys.animation_data.action
    action.name='S1_Stirring'
    for fc in action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
