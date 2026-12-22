"""The First Weighing / FLEET. Shipwright coordinates: +X stem, +Y port, Z from water.
The first digit of a mesh name indexes base.BOATS. Number 0 is Morven, 1 the
red lugger behind it and 2 the open tender. Across the frame from S1 the
near side of Morven is positive Y and the bow is at screen left.

Search build() at the foot of this file for the assembly list. Each Batch
makes a local mesh with a material per face. The seven tide roots supply
motion and the mooring lines alone use world-space geometry. All motion is
stored in the file. No context operators, simulations or drivers.
"""
import bpy, base, random
from math import pi, tau, sin, cos, sqrt, exp, radians
from mathutils import Vector as V, Euler, Matrix

SEED=761102
PREFIX='FLEET_'
SIDES=(-1,1)
BOXES=(7,4,0,4,5,3,4)
# Independent stack bases clear the hatch coamings, mast feet and engine housing.
STACK_BASES=(
    ((-3.38,1.034),(-2.57,.974),(-3.168,-1.04)),
    ((-3.102,.778),(-3.364,-.79)),(),
    ((3.415,1.042),(3.373,-1.121)),((-3.862,.869),(-3.548,-1.046)),
    ((-2.658,.664),),((2.656,.951),(2.746,-1.064)))
AFTER_NET=((-2.465,-.153),(-3.727,.0),None,(3.448,-.179),(-4.458,.149),(-2.676,-.38),(2.876,-.029))
MIZZEN={0:-4.366,3:5.599,4:-3.492,6:5.16}
COILS=(3,2,2,3,2,2,2)
NETS=(2,2,1,2,2,2,2)
HATCHES=(2,1,0,2,1,1,2)
TYRES=(((.369,1),(-.168,1),(-.61,1),(-.225,-1)),
       ((.631,-1),(-.18,-1),(-.81,-1),(.515,1)),
       ((.248,-1),(-.671,1)),
       ((-.72,-1),(.18,1),(.643,1)),((-.78,-1),(.01,-1),(.512,-1)),
       ((-.482,1),(.381,1)),((-.612,1),(.31,-1),(.538,1)))
# station, side, bollard, depth of catenary
LINES={0:((.924,1,3,.311),(.686,1,2,.467),(.973,-1,4,.31)),
       1:((.87,-1,4,.226),(-.165,-1,5,.198),(-.834,-1,5,.223),(.29,-1,4,.266)),
       2:((.76,1,1,.17),(-.79,1,0,.08),(-.4,1,0,.09),(.946,-1,2,.35))}
REG=('LK 281','BF 37','K 9','WK 160','FR 84','OB 19','PD 422')
# main paint / freeboard / deck / house centre L / house length L / roof / mast station L / height
PLANS=(
 ('midnight',1.47,.94,-.066,.246,3.18,.239,7.68),
 ('oxide',1.26,.80,-.161,.244,2.92,.135,6.57),
 ('jade',.54,.125,0,0,0,0,0),
 ('jade',1.72,1.08,.099,.223,3.65,-.18,8.66),
 ('dark',1.36,.91,-.136,.261,3.08,.19,7.52),
 ('slate',1.09,.71,-.146,.282,2.70,.14,5.68),
 ('rust',1.58,1.03,.062,.22,3.38,-.194,7.88))
WINDOWS=(4,3,0,4,3,3,4)
GLASS_HEIGHT=(.864,.721,0,.99,.754,.618,.861)
STACKS=(.924,.817,0,1.335,.774,.572,1.151)
WHIPS=(3,2,0,3,2,2,3)
RAKE=(-.39,.08,0,-.54,-.125,-.235,-.43)
CABINS=('ochre','cream',None,'pale','cork','bone','slate')
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
def link(name,data=None,parent=None):
    ob=bpy.data.objects.new(PREFIX+name,data)
    collection.objects.link(ob)
    ob.parent=parent
    return ob

def palette():
    global mats
    mats={}
    def material(name,c,r=.42,metal=0,light=0):
        m=bpy.data.materials.new(PREFIX+('EMIT_' if light else '')+name)
        m.use_nodes=True
        b=m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value=(*c,1)
        b.inputs['Roughness'].default_value=r
        b.inputs['Metallic'].default_value=metal
        if light:
            b.inputs['Emission Color'].default_value=(*c,1)
            b.inputs['Emission Strength'].default_value=light
            m.cycles.emission_sampling='NONE'
        mats[name]=m
    for name,c in dict(midnight=(.043,.128,.207),slate=(.072,.196,.29),jade=(.032,.168,.124),
            oxide=(.412,.068,.034),rust=(.21,.061,.024),ochre=(.79,.383,.047),cream=(.63,.55,.397),
            bone=(.72,.721,.633),pale=(.351,.448,.418),dark=(.024,.031,.034),rubber=(.015,.019,.023),
            pitch=(.011,.015,.014),red=(.71,.074,.023),cork=(.51,.175,.046),wood=(.246,.128,.058),
            grain=(.146,.071,.029),silver=(.385,.416,.4),iron=(.092,.111,.112),brass=(.459,.244,.071),
            rope=(.367,.272,.15),hemp=(.194,.158,.091),glass=(.071,.138,.148),algae=(.097,.123,.053),
            tar=(.026,.082,.079),canvas=(.169,.245,.185),blue=(.054,.135,.289)).items():
        mt=name in ('silver','brass','iron')
        material(name,c,.245 if mt else .14 if name=='glass' else .36,.69 if mt else .0)
    material('plank',(.072,.174,.195),.32)
    material('refit',(.063,.179,.291),.281)
    material('slipway',(.037,.088,.154),.371)
    material('putty',(.609,.601,.491),.45)
    material('lime',(.758,.728,.581),.36)
    material('pickle',(.14,.169,.052),.343)
    material('shell',(.409,.37,.232),.553)
    material('plimsoll',(.695,.673,.581),.45)
    material('oilskin',(.701,.261,.035),.298)
    material('wool',(.137,.173,.221),.71)
    material('sage',(.248,.388,.291),.39)
    material('primrose',(.849,.589,.208),.26)
    material('sand',(.625,.435,.245),.546)
    material('teak',(.329,.152,.059),.44)
    material('sienna',(.396,.11,.032),.547)
    material('carmine',(.548,.057,.041),.318)
    material('tarnish',(.124,.265,.214),.35,.461)
    material('enamel',(.826,.759,.623),.277,.131)
    material('seal',(.043,.048,.057),.354)
    material('twine',(.301,.167,.076),.514)
    material('pine',(.395,.212,.095),.336)
    for name,m in mats.items():
        if name!='glass':weather(m,name)
    material('water',(.113,.174,.162),.064)
    wet=mats['water'].node_tree.nodes['Principled BSDF']
    wet.inputs['Coat Weight'].default_value=.813
    wet.inputs['Transmission Weight'].default_value=.648
    wet.inputs['IOR'].default_value=1.333
    material('warm',(1,.448,.13),.18,0,1.8)
    material('dim',(.752,.391,.177),.15,0,.55)
    material('lamp',(1,.586,.26),.18,0,15)
    material('port',(.98,.035,.012),.18,0,4.1)
    material('starboard',(.039,.88,.449),.18,0,3.1)

class Batch:
    def __init__(self,b,title):
        self.b=b
        self.name=b.tag+title
        self.v=[];self.f=[];self.colors=[];self.sm=[];self.laid=[]
    def face(self,idx,c,smooth=False):
        self.f.append(tuple(idx)); self.colors.append(c); self.sm.append(smooth)
    def quad(self,pts,c):
        n=len(self.v)
        self.v.extend(pts)
        self.face(range(n,len(self.v)),c)
    def loft(self,rows,c,smooth=False,caps=True):
        n=len(self.v); k=len(rows[0])
        for i,row in enumerate(rows):
            self.v.extend(row)
            if i:
                for j in range(k):
                    t=(j+1)%k
                    self.face((n+j,n+t,n+t+k,n+j+k),c if type(c)==str else c[i-1],smooth)
                n+=k
        if caps:
            self.face(range(n-k*(len(rows)-2)-1,n-k*(len(rows)-1)-1,-1),c if type(c)==str else c[0])
            self.face(range(n,n+k),c if type(c)==str else c[-1])
    def box(self,p,d,c,ang=0,bev=0):
        p=V(p); a,b,h=(v*.5 for v in d)
        rot=Euler((0,0,ang)).to_matrix() if isinstance(ang,(float,int)) else ang
        if bev:
            r=min(bev,a*.8,b*.8,h*.8)
            rows=[]
            for z,w in ((-h,.97*r),(-h+r,0),(h-r,0),(h,.97*r)):
                rows.append([p+rot@V((x,y,z)) for x,y in [(a-w,b-r),(a-r,b-w),(r-a,b-w),(w-a,b-r),(w-a,r-b),(r-a,w-b),(a-r,w-b),(a-w,r-b)]])
        else:
            rows=[[p+rot@V((x,y,z)) for x,y in ((a,b),(-a,b),(-a,-b),(a,-b))] for z in (-h,h)]
        self.loft(rows,c)
    def rod(self,p,q,r,c,k=8,end=None):
        if self.b.j>=3:
            k=min(k,5 if r<.045 else 7 if r<.1 else 10)
        p,q=V(p),V(q)
        rot=(q-p).to_track_quat('Z','Y')
        vs=[rot@V((cos(tau*i/k),sin(tau*i/k),0)) for i in range(k)]
        self.loft([[p+v*r for v in vs],[q+v*(end if end!=None else r) for v in vs]],c,True)
    def tube(self,pts,r,c,k=5):
        if self.b.j>=3:k=min(4 if r<.065 else 5,k)
        pts=list(map(V,pts)); rows=[]; u=None
        for i,p in enumerate(pts):
            a=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            if u is None: u=a.orthogonal().normalized()
            v=a.cross(u).normalized(); u=v.cross(a)
            rows.append([p+r*(cos(tau*j/k)*u+sin(tau*j/k)*v) for j in range(k)])
        if c in ('rope','hemp','twine'):
            # Store axial distance and circumferential phase at corners. A three-strand lay
            # then stays locked to the rope while it bends in its shape keys.
            first=len(self.f)
            step=0
            for i in range(1,len(pts)):
                nxt=step+(pts[i]-pts[i-1]).length/(r*2.36)
                for j in range(k):
                    a=j*3/k
                    self.laid.append((first+(i-1)*k+j,(a+step,a+step+3/k,a+nxt+3/k,a+nxt)))
                step=nxt
        self.loft(rows,c,True)
    def ring(self,p,r,s,c,axis=Y,n=24,k=7,ratio=1):
        if self.b.j>=3:n=min(n,10 if r<.08 else 14)
        rot=axis.to_track_quat('Z','Y')
        self.tube([V(p)+rot@V((r*cos(tau*i/n),r*ratio*sin(tau*i/n),0)) for i in range(n+1)],s,c,k)
    def ball(self,p,d,c,n=10,k=6):
        if self.b.j>=3:n,k=min(n,8),min(k,4)
        self.loft([[V(p)+V((d[0]*cos(t)*cos(tau*i/n),d[1]*cos(t)*sin(tau*i/n),d[2]*sin(t))) for i in range(n)]
                 for t in [-1.54+3.08*j/k for j in range(k+1)]],c,True)
    def done(self,parent=True):
        if not self.f:return
        me=bpy.data.meshes.new(PREFIX+self.name)
        me.from_pydata(self.v,[],self.f)
        ids={v:i for i,v in enumerate(dict.fromkeys(self.colors))}
        for c in ids:me.materials.append(mats[c])
        me.polygons.foreach_set('material_index',[ids[c] for c in self.colors])
        me.polygons.foreach_set('use_smooth',self.sm)
        if self.laid:
            attr=me.attributes.new(name='FLEET_lay',type='FLOAT',domain='CORNER')
            data=[0.]*len(me.loops)
            for ix,values in self.laid:
                start=me.polygons[ix].loop_start
                data[start:start+4]=values
            attr.data.foreach_set('value',data)
        me.update()
        return link(self.name,me,self.b.root if parent else None)

def tide(b,f):
    j=b.j; t=f*tau/(84+5*j if j!=2 else 53)+j*2.4
    surge=.051*sin(t*.68+.53)
    lift=.061*sin(1.36*t+.8)+.025*sin(2*t-j*.7)
    slop=.038*sin(t)+.012*sin(1.78*t-1)
    return V((b.x+surge,b.y+.038*cos(t*.75),base.SEA_Z+lift)), Euler((slop,.011*cos(t*1.19+.25)+.004*sin(t*1.64),b.a+.009*sin(t*.75)))
class Boat:
    def __init__(self,j):
        self.j=j
        self.x,self.y,self.L,self.B,angle=base.BOATS[j]
        self.a=radians(angle)
        self.wind=(Matrix.Rotation(-self.a,3,'Z')@V(base.WIND)).normalized()
        self.color,self.F,self.D,c,l,self.R,m,self.H=PLANS[j]
        self.C=c*self.L;self.U=l*self.L*.5;self.W=self.B*(.344 if j!=1 else .303)
        self.M=m*self.L
        self.trim=CABINS[j]; self.sk=j==2; self.hero=j==0; self.near=j in (0,1,2,4)
        self.tag=str(j)+'_'
        self.root=link(self.tag+'Tide')
        self.r=random.Random(SEED+j*157)
        for f in range(-3,127,4):
            self.root.location,self.root.rotation_euler=tide(self,f)
            self.root.keyframe_insert('location',frame=f)
            self.root.keyframe_insert('rotation_euler',frame=f)
    def sheer(self,t):
        return self.F*(1+.198*t*t+.101*t**3+.103*t**6+.018*t)
    def hull(self,t,s=1,drop=0,off=0):
        # t from -1 transom to 1 stem, drop below cap rail.
        h=self.sheer(t)
        u=max(0,min(1.05,drop/h))
        a=max(0,t); e=max(0,-t)
        x=self.L*(.5*t-u*(.047*a**3-.018*e**2))
        y=self.B*.5*(1-(.788*a**2+.212*a**4)*.985-(.249*e**3+.238*e**8))*(1-.043*u-.093*u*u-.084*u*(a**3+e**3))
        return V((x,s*(y+off),h-drop))
    def top(self,t,s=1):
        return self.hull(t,s)

def hull(b):
    h=Batch(b,'Carvel')
    n=44 if b.hero or b.sk else 24 if b.j==1 else 20
    T=[-1+2*i/n for i in range(n+1)]
    for s in SIDES:
        def skin(a,d,off,c,repairs=None):
            section=((a,off-.044),(a,off),(d,off),(d,off-.044))
            if b.near and b.j!=4 and c!='grain' and not (b.hero and s<0):
                # A planed arris on each working edge catches the light as the boat rolls.
                r=.0034 if b.hero or b.sk else .0029
                dh=r/b.F
                section=((a,off-.044),(a,off-r),(a+dh,off),(d-dh,off),(d,off-r),(d,off-.044))
            colors=c
            if repairs:
                colors=[c]*n
                for lo,hi,paint in repairs:
                    for j in range(n):
                        if lo<=T[j]<hi:colors[j]=paint
            def edge(t,t0):
                if b.hero and c=='putty':
                    return t0+.0037*sin(37*t+59*t0)+.0019*cos(12*t)
                return t0
            h.loft([[b.hull(t,s,edge(t,t0)*b.sheer(t),z) for t0,z in section][::-s] for t in T],colors)
        skin(0,1.0,-.012,'grain')
        count=10 if not b.sk else 6
        repairs={2:[(.541,.796,'refit'),(-.374,-.173,'slipway')],
                 3:[(-.063,.219,'slipway')],5:[(-.287,-.111,'plank'),(.744,.923,'refit')],
                 6:[(.255,.493,'refit')],7:[(.068,.232,'slipway')]} if b.hero and s==1 else {}
        for j in range(count):
            skin(j/count+.001,(j+1)/count-.002,b.r.uniform(-.002,.003),('plank' if j==2 and not b.sk else b.color) if j<count-1 else 'oxide',repairs.get(j))
        for a,d,off,c in ((.79,.831,.009,'putty' if b.hero else 'cream'),(.105,.178,.037,'wood'),(.137,.162,.046,'dark'),(-.029,.036,.054,'bone')):
            skin(a,d,off,c)
        h.loft([[b.hull(t,s,d,off) for d,off in ((-.026,-.122),(-.026,.041),(.028,.041),(.028,-.122))][::-s] for t in T],'wood')
        # Continue the bilge below the antifouling to the keel. Waves may expose these boards.
        draft=.386 if b.sk else .876
        for u,t in zip(T,T[1:]):
            a=b.hull(t,s,b.sheer(t),.002); z=b.hull(u,s,b.sheer(u),.002)
            def keel(p,f):
                return V((p.x*(1-.146*f*f),p.y*(1-f*f*.962),-draft*f))
            for j in range(4):
                h.quad([keel(a,j/4),keel(z,j/4),keel(z,(j+1)/4),keel(a,(j+1)/4)],'oxide')
        for i,k in enumerate((-.018,.031,.117,.169)):
            h.tube([b.hull(t,s,k*b.sheer(t),.054 if i<2 else .038) for t in T],.009,'wood' if i in (0,2) else 'silver',5)

    for t in (-1,1):
        p,q=[b.top(t,s) for s in SIDES]
        h.quad([p,q,b.hull(t,1,q.z),b.hull(t,-1,p.z)],b.color)
        h.rod(p,q,.057,'wood')

    h.loft([[V((t*b.L*.477,b.hull(t,s,0).y*.957,z)) for s,z in ((-1,b.D-.086),(1,b.D-.086),(1,b.D),(-1,b.D))] for t in T],'wood')
    h.done()

def light(b,name,p,w,color):
    data=bpy.data.lights.new(PREFIX+'LAMP_'+name,'POINT')
    data.energy=w; data.color=color; data.shadow_soft_size=.095
    o=link('LAMP_'+name,data,b.root);o.location=p
    return o

def suspension(b,p,parts,phase,period,amplitude,title):
    pivot=link(b.tag+title,None,b.root)
    pendulum(pivot,p,phase,period,amplitude,.69)
    for ob in parts:
        ob.parent=pivot
        ob.location-=p
    return pivot

def glazing():
    # Light scatters differently in the panes over the stove and the wiper-cleared pane.
    for i in range(4):
        m=bpy.data.materials.new(PREFIX+'EMIT_Saltglass'+str(i))
        mats['pane'+str(i)]=m
        m.use_nodes=True
        m.cycles.emission_sampling='NONE'
        nt=m.node_tree
        N=nt.nodes.new; L=nt.links.new
        b=nt.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value=(.089,.142,.154,1)
        b.inputs['Metallic'].default_value=.49
        b.inputs['Emission Color'].default_value=(1,.426,.147,1)
        tex=N('ShaderNodeTexCoord')
        stretch=N('ShaderNodeVectorMath')
        stretch.operation='MULTIPLY'
        stretch.inputs[1].default_value=(1,1,.36)
        L(tex.outputs['Object'],stretch.inputs[0])
        dirt=N('ShaderNodeTexNoise')
        L(stretch.outputs[0],dirt.inputs['Vector'])
        dirt.inputs['Scale'].default_value=9.7
        dirt.inputs['Detail'].default_value=5
        irregular=N('ShaderNodeMapRange')
        L(dirt.outputs[0],irregular.inputs[0])
        irregular.inputs[1].default_value=.27
        irregular.inputs[2].default_value=.729
        irregular.inputs[3].default_value=.054
        irregular.inputs[4].default_value=.362
        z=N('ShaderNodeSeparateXYZ')
        L(tex.outputs['Object'],z.inputs[0])
        rim=N('ShaderNodeMapRange')
        L(z.outputs['Z'],rim.inputs[0])
        for k,v in enumerate((2.204,2.5,1.,0.)):rim.inputs[k+1].default_value=v
        salt=N('ShaderNodeTexNoise')
        L(stretch.outputs[0],salt.inputs[0])
        salt.inputs['Scale'].default_value=72
        salt.inputs['Detail'].default_value=2
        mk=N('ShaderNodeMath');mk.operation='MULTIPLY'
        L(salt.outputs[0],mk.inputs[0]);L(rim.outputs[0],mk.inputs[1])
        haze=N('ShaderNodeMapRange')
        L(mk.outputs[0],haze.inputs[0])
        for k,v in enumerate((.13,.61,0.,.304)):haze.inputs[k+1].default_value=v
        rough=N('ShaderNodeMath');rough.operation='ADD'
        L(haze.outputs[0],rough.inputs[0]);L(irregular.outputs[0],rough.inputs[1])
        L(rough.outputs[0],b.inputs['Roughness'])
        bump=N('ShaderNodeBump');bump.inputs['Distance'].default_value=.0014
        bump.inputs['Strength'].default_value=.174
        L(mk.outputs[0],bump.inputs['Height']);L(bump.outputs[0],b.inputs['Normal'])
        emission=N('ShaderNodeMath')
        emission.operation='MULTIPLY'
        emission.inputs[1].default_value=(.72,1.31,1.986,.353)[i]
        L(dirt.outputs[0],emission.inputs[0])
        L(emission.outputs[0],b.inputs['Emission Strength'])
        clear=N('ShaderNodeBsdfTransparent')
        clear.inputs[0].default_value=(.92,.891,.814,1)
        mixed=N('ShaderNodeMixShader')
        alpha=N('ShaderNodeMath');alpha.operation='SUBTRACT'
        alpha.inputs[0].default_value=(.752,.81,.601,.851)[i]
        L(haze.outputs[0],alpha.inputs[1]);L(alpha.outputs[0],mixed.inputs[0])
        L(b.outputs[0],mixed.inputs[1]);L(clear.outputs[0],mixed.inputs[2])
        L(mixed.outputs[0],nt.nodes['Material Output'].inputs[0])

def rounded(p,u,w,h,r,n=3):
    return [p+u*((w*.5-r)*sx+r*cos(t))+Z*((h*.5-r)*sy+r*sin(t))
            for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for t in [pi*.5*(i+j/n) for j in range(n+1)]]

def window(b,g,glass,p,normal,width,height,colour,tape=False):
    u=Z.cross(normal)
    def rim(recess,inset):
        return rounded(p+normal*recess,u,width-2*inset,height-2*inset,max(.022,.069-inset*.4),3 if b.j in (0,1) else 1)
    if b.j in (0,1):
        g.loft([rim(off,rad) for off,rad in ((-.038,0),(.016,.008),(.028,.023),(.022,.043),(.031,.053),(.006,.061))],
               ['grain','brass','rubber','rubber','dark'],False,False)
        glass.quad(rim(.009,.054),colour)
        # Small round common fasteners at the frame corners.
        for a in SIDES:
            for t in SIDES:
                pt=p+normal*.026+u*a*(width*.5-.043)+Z*t*(height*.5-.046)
                g.rod(pt,pt+normal*.008,.009,'silver',6)
    else:
        g.loft([rim(-.015,0),rim(.014,.012),rim(.021,.034)],'rubber',False,False)
        glass.quad(rim(.016,.029),colour)
    if tape:
        # Yellowing tape at a patched corner.
        for i in range(2):
            a=p+u*(-width*.5+.062+i*.046)+Z*(height*.5-.279+i*.04)+normal*.033
            d=u*.194+Z*.183
            t=Z*.016-u*.015
            g.quad([a-t,a+d-t,a+d+t,a+t],'rope' if not i else 'cream')
        if b.hero:
            # The brass quadrant frame ends clear of the patched corner.
            def hair(x,h):return p+x*u+h*Z+normal*.014
            for profile in (((-.225,.218),(-.121,.246),(-.075,.188),(-.031,.179),(.051,.037),(.223,-.018)),
                            ((-.075,.188),(-.066,.124),(-.126,.003),(-.104,-.13)),
                            ((-.121,.246),(-.036,.269),(-.019,.374))):
                path=[hair(x,h) for x,h in profile]
                g.tube(path,.0028,'grain',4)
                g.tube([q+u*.004 for q in path],.0022,'cream',4)

def door(b,g,p,s,w,h):
    # bottom panel at foot of aft window
    n=Y*s
    g.box(p,(w-.026,.116,h),'grain',bev=.011)
    g.box(p+n*.051,(w-.087,.043,h-.074),b.trim,bev=.009)
    g.box(p+n*.069,(w-.149,.022,h-.238),'wood')
    for i in range(4):
        q=p+X*(i-1.5)*(w-.159)/4+n*.08
        g.box(q,((w-.166)/4-.003,.025,h-.251),b.trim)
    for dz in (.296,-.284):
        q=p-X*(w*.5-.105)+Z*dz+n*.109
        g.box(q,(.231,.023,.051),'iron')
        g.rod(q-X*.107-Z*.049,q-X*.107+Z*.049,.019,'brass')
    q=p+X*(w*.5-.123)+Z*(h*.5-.092)+n*.099
    g.rod(q,q+n*.056,.038,'brass')
    g.rod(q+n*.056,q+n*.056-X*.126-Z*.018,.016,'silver')

def cabin(b):
    g=Batch(b,'Pilothouse'); glass=Batch(b,'Wet_glazing')
    x,l,w,z=b.C,b.U,b.W,b.R
    height=GLASS_HEIGHT[b.j]
    sill=z-height-.134
    core=(b.D+sill)/2
    g.box((x,0,core),(2*l,2*w,sill-b.D),b.trim,bev=.026)
    g.box((x,0,z-.081),(2*l+.015,w*2+.022,.125),b.trim,bev=.012)
    count=WINDOWS[b.j]
    thick=2*l/count
    for s in SIDES:
        # Wide timber battens and older varnish below sill.
        y=w*s
        for i in range(17 if b.hero else 11):
            N=17 if b.hero else 11
            g.box((x+l*((2*i+1)/N-1),y+s*.011,core),
                  (l*2/N-.004,.028,sill-b.D-.017),b.trim if i!=6 or not b.hero else 'cork')
        g.box((x,y+s*.036,sill-.019),(2*l+.101,.125,.067),'wood',bev=.012)
        g.box((x,y+s*.087,sill-.015),(2*l+.114,.022,.026),'brass')
        g.box((x,y+s*.063,z-.135),(2*l+.058,.052,.046),'grain')
        for i in range(count+1):
            a=x-l+thick*i
            g.box((a,y,z-.134-height*.5),(.096,.127,height+.042),b.trim,bev=.009)
        for i in range(count):
            a=x-l+thick*(i+.5)
            centre=V((a,y+s*.047,sill+height*.5))
            frame_colour='pane'+str((0,2,1,3)[i]) if b.hero else b.r.choice(('glass','glass','dim','glass','warm'))
            if b.hero and s==1 and i==1:frame_colour='pane3'
            if b.hero and s==1 and i==0:frame_colour='pane3'
            if b.j==1:frame_colour=('pane3','pane0','pane3')[i]
            if b.j>2:frame_colour=far_pane(b,i)
            is_door=(i==0)
            if is_door:
                door(b,g,V((a,y+s*.045,core+.019)),s,thick,sill-b.D-.043)
                g.box(centre-Z*.393*height,(thick-.05,.119,height*.236),b.trim)
                centre+=Z*.101*height
            window(b,g,glass,centre,Y*s,thick-.064,height*(.794 if is_door else 1),frame_colour,i==1 and s==1 and b.j in (0,1,4))
            if b.hero and s==1:
                # Sliding aluminium channel, latch, a narrow vent catch.
                g.box(centre+Z*(height*.5-.052-(.09 if is_door else 0))+Y*.041,(thick-.149,.016,.022),'silver')
                g.box(centre-Z*(height*.5-.065-(.09 if is_door else 0))+Y*.04,(.121,.046,.023),'iron',bev=.006)
        # Three panes in front and two portholes aft.
        crest=V((x+s*l,0,sill+.5*height))
        if s==1:
            span=2*w/3
            for i in (-1,0,1):
                p=crest+Y*span*i+X*.051
                window(b,g,glass,p,X,span-.055,height,'pane3' if b.hero else ('pane0','pane3','pane1')[i+1] if b.j==1 else far_pane(b,i+1))
                if i!=1:
                    g.box(p+Y*span*.5-X*.043,(.134,.079,height+.02),b.trim)
                g.rod(p+X*.043-Z*.34*height,p+X*.078+Y*.273*span+Z*.18*height,.013,'dark')
                g.rod(p+X*.079+Y*.21*span-Z*.155*height,p+X*.079+Y*.352*span+Z*.36*height,.014,'rubber')
            g.box((x+l+.037,0,sill-.025),(.175,2*w+.019,.073),'wood')
        else:
            g.box(crest,(.132,w*2,height+.046),b.trim)
            for a in SIDES:
                p=crest-X*.074+Y*w*.525*a
                g.ring(p,.204,.034,'iron',X,16,6)
                g.rod(p,p-X*.016,.191,'glass',16)
        for a in SIDES:
            g.box((x+l*s,y*a,core+.04),(.121,.144,sill-b.D+.091),'wood',bev=.013)
        # Sliding hand rail cast over vertical cladding, short drain pipe.
        q=V((x+thick*.48,y+s*.129,sill-.184))
        g.rod(q-X*l*.614,q+X*l*.59,.021,'silver')
        for a in (-.605,-.041,.58):
            g.rod(q+X*l*a,q+X*l*a-s*.124*Y,.021,'iron')
        g.rod((x-l-.072,y,z-.052),(x-l-.072,y,b.D),.035,'iron')
    # A raised cambered roof with a dark tar band, white drip edge and visor.
    half=w+.146; aft=x-l-.14; front=x+l+(.29 if b.hero else .171)
    def camber(y):
        return z+.097*(1-(y/half)**2)
    for dz,h,c,o in ((-.078,.093,'cream',0),(.013,.037,'dark',.009),(.05,.033,'pale',-.022)):
        g.loft([[(u,y,camber(y)+v) for u,v in ((front+o,dz),(aft-o,dz),(aft-o,dz+h),(front+o,dz+h))]
            for y in [(-half-o)*(1-i/9) for i in range(19)]],c)
    for s in SIDES:
        g.rod((aft,half*s,z+.023),(front,half*s,z+.023),.029,'iron')
        for i in range(6):
            a=aft+.084+i*(front-aft-.181)/5
            g.box((a,half*s,z-.023),(.027,.1,.11),'brass')
    g.done()
    o=glass.done()
    if o:o.visible_shadow=False
    if b.hero:
        interior(b,sill)
        night_watch(b,sill)
        slicker(b)
        port_light_box(b)
    roof_gear(b)
    electrics(b)

def interior(b,sill):
    g=Batch(b,'Bridge')
    x,l,w,z=b.C,b.U,b.W,b.R
    # Oil-lamp glow and shade hang under the crown between the lamp and wheel.
    p=V((x+.191,.191,z-.312))
    g.rod(p,p+Z*.374,.012,'dark')
    g.rod(p,p+Z*.094,.193,'cream',20,.068)
    g.rod(p+Z*.091,p+Z*.151,.054,'iron',12)
    source=light(b,'cabin',p-Z*.119,38,(1,.535,.238))
    hot=Batch(b,'Filament')
    hot.ball(p-Z*.068,(.067,.067,.083),'lamp',14,8)
    bulb=hot.done()
    bulb.visible_shadow=False
    suspension(b,p+Z*.359,[source,bulb,g.done()],.19,32,.061,'Pendant')
    g=Batch(b,'Wheel')
    # Binnacle and radio rack in front of the wheel.
    g.box((x+l-.261,-.201,sill+.043),(.4,1.53,.124),'grain',bev=.016)
    q=V((x+l-.26,.411,sill+.09))
    g.rod(q,q+Z*.165,.112,'brass',14,.082)
    g.ball(q+Z*.164,(.096,.096,.086),'dark',12,6)
    g.box((x+l-.308,-.371,sill+.226),(.33,.51,.239),'iron',bev=.015)
    for i in range(8):
        g.box((x+l-.488,-.372,sill+.113+i*.028),(.023,.352,.012),'rubber')
    for a in (-.76,.72):
        g.rod((x+l-.452,a,sill),(x+l-.541,a,sill+.254),.015,'brass')
        g.ball((x+l-.541,a,sill+.254),(.032,.032,.032),'dark')
    # Curtains gathered behind the aft pane. Rolled chart, wiper motor and flex.
    curtain=V((x-l+.31,w-.366,z-.141))
    g.rod(curtain-X*.32,curtain+X*.36,.015,'brass')
    for i in range(12):
        pt=curtain+X*(i-6)*.042
        g.tube([pt+V((.04*cos(i*6.2),.026*cos(2.3*i),0)),pt+V((-.115,.028*sin(i*2.3),-.39)),
               pt+V((-.21+.015*cos(i),.027*sin(i*2.7),-.66))],.038,'canvas' if i%4 else 'rope',7)
    for i in range(4):
        q=V((x+.247,w-.095,sill+.043+i*.035))
        g.rod(q-.122*X,q+.142*X+.028*Y,.026,'cream')
    g.box((x-.234,w-.135,z-.216),(.226,.19,.149),'dark',bev=.013)
    g.tube([V((x-.159,w-.072,z-.237)),V((x-.021,w-.075,z-.371)),V((x+.062,w-.084,z-.355)),V((x+.194,w-.094,z-.137))],.011,'dark')
    g.done()


def pendulum(ob,p,phase,period,amount,side=.45):
    # Forks are in pivot space. Lag behind a roll, then recover.
    ob.location=p
    for f in range(-3,128,3):
        t=tau*f/period+phase
        wind=1+.58*gust(f-2)
        ob.rotation_euler=(amount*side*cos(t+.47)*wind,amount*(sin(t)+.25*sin(.44*t))*wind,
                           amount*.8*sin(.64*t+.5))
        ob.keyframe_insert('rotation_euler',frame=f)

def night_watch(b,sill):
    """At the chart shelf, looking through the port windows. Leave the bulb clear."""
    x,l,w,z=b.C,b.U,b.W,b.R
    g=Batch(b,'Chart_shelf')
    # Recessed chart ledge, thermos with red Bakelite cup and wire bale.
    g.box((x+.013,w-.163,sill-.007),(1.479,.323,.052),'pine',bev=.008)
    # Gooseneck reading lamp just in front of the wheel.
    q=V((x+.768,w-.219,sill+.012))
    g.rod(q,q+Z*.041,.078,'iron',13,.058)
    g.tube([q+V((.067*sin(pi*t)-.147*t**3,0,.502*sin(t*1.862))) for t in [i/16 for i in range(17)]],.012,'brass',7)
    q+=V((-.147,0,.481))
    g.rod(q+Z*.018,q-.077*Z,.04,'jade',16,.092)
    g.rod(q-.077*Z,q-.088*Z,.093,'dim',16,.088)
    g.ball(q-.089*Z,(.037,.034,.026),'warm',10,5)
    p=V((x+.465,w-.21,sill+.022))
    for lo,hi,r,c in ((0,.03,.071,'iron'),(.029,.282,.067,'sage'),(.276,.323,.069,'silver'),
                      (.321,.349,.05,'dark'),(.334,.415,.059,'carmine'),(.395,.408,.061,'iron')):
        g.rod(p+lo*Z,p+hi*Z,r,c,16)
    for i in range(3):
        g.rod(p+Z*(.048+i*.023),p+Z*(.055+i*.023),.069,'silver',13)
    g.tube([p-X*.058+Z*.286,p-X*.086+Z*.271,p-X*.101+Z*.114,p-X*.061+Z*.086],.01,'brass',6)
    p=V((x+.25,w-.093,sill+.18))
    g.rod(p,p+Z*.119,.052,'bone',14,.058)
    g.rod(p+Z*.114,p+Z*.124,.06,'blue',14)
    g.rod(p+Z*.121,p+Z*.126,.053,'grain',14)
    g.tube([p-X*.05+Z*.097,p-X*.086+Z*.104,p-X*.108+Z*.093,p-X*.105+Z*.05,p-X*.058+Z*.031],.01,'bone')
    # Small chart box and pencils against the after light.
    p=V((x-.489,w-.153,sill+.025))
    g.box(p+Z*.062,(.201,.158,.124),'wood',bev=.009)
    for j in range(5):
        q=p-X*(.077-j*.038)
        k=q+V((.071*cos(2.5*j),.042*sin(j*3.87),.203+.096*sin(j*1.31)**2))
        c=('red','dark','primrose','pale','dark')[j]
        g.rod(q+Z*.092,k,.008 if j else .016,c)
        g.rod(k,k+Z*.016,.009,'cream',6,.002)
    # Permit behind the glass with faded district stamp and a few broken type lines.
    p=V((x-.469,w+.019,sill+.191))
    rot=Euler((0,-.102,0)).to_matrix()
    g.box(p,(.164,.006,.171),'sand',rot)
    g.box(p+Y*.005,(.141,.005,.154),'bone',rot)
    for j in range(5):
        a=p+Y*.009+rot@V((.004,0,.051-j*.017))
        g.box(a,(.103-.039*(j%2),.003,.005 if j else .012),'hemp',rot)
    a=p+V((.037,.012,-.042))
    g.rod(a,a+Y*.004,.021,'oxide',12)
    a=p+Z*.091
    g.box(a,(.072,.009,.03),'rope',Euler((0,.224,0)).to_matrix())
    # Two blackout-blind brackets, one half unrolled.
    for h in (0,1):
        p=V((x-(.56 if h else .09),w-.081,z-.183))
        g.rod(p,p+X*.152,.023,'iron',9)
        g.rod(p+X*.01,p+X*.018,.026,'brass',7)
    g.done()
    # Hand mic hooked over the window post on a spring lead.
    g=Batch(b,'Receiver')
    p=V((x-.134,w-.123,z-.167))
    a=V((-.071,0,-.064))
    flex=[V((0,0,.026)),V((-.046,0,-.029))]
    for j in range(81):
        t=j/80
        flex.append(a+V((.021*cos(t*20*pi)-.036*sin(pi*t),.02*sin(t*20*pi),-.252*t)))
    g.tube(flex+[a-.288*Z],.0063,'pitch',5)
    q=a-Z*.327
    g.box(q,(.074,.058,.122),'dark',Euler((.11,.246,-.39)).to_matrix(),.014)
    g.box(q+X*.037,(.014,.042,.059),'red',bev=.004)
    for j in range(4):
        g.rod(q+Y*.038+X*.022-Z*(.011*j),q+Y*.027-X*.023-Z*(.011*j),.003,'iron',4)
    pendulum(g.done(),p,.231,31,.139,.41)


def slicker(b):
    # Sou'wester folded into the collar. Under the after hook the sleeve bunches.
    g=Batch(b,'Sea_coat')
    origin=V((b.C-.938,b.W-.137,b.R-.226))
    g.tube([V((0,0,.111)),V((0,-.012,.007)),V((.035,-.013,-.02)),V((.053,0,.023))],.011,'brass')
    def pt(t,a):
        h=.107*sin(4*t)
        w=.082+.073*t+.057*exp(-((t-.26)/.123)**2)
        w*=1+.188*sin(4*a+h*3)+.122*cos(7*a-4*t)+.076*sin(11*a+7*t)
        return V((.021+w*cos(a)+.071*t,.53*w*sin(a)-.03*t,-.829*t-.016*sin(3*a+.4)*sin(t*pi)-.035))
    g.loft([[pt(i/16,tau*j/32) for j in range(32)] for i in range(16,-1,-1)],'oilskin',True)
    for i in range(2):
        a=1.51+.21*i
        g.tube([pt(t/16,a+.27*sin(t*.23))+.003*Y for t in range(2,17)],.006,'wood' if i else 'sand',5)
    for j in range(6):
        q=pt(.193+j*.131,1.553+.224*sin((j+1)*.39))+.003*Y
        g.rod(q,q+Y*.012,.011,'brass',7)
    for side in SIDES:
        arm=[]
        for j in range(11):
            t=j*.1
            o=V((side*(.119+.077*sin(t*pi))+.019+.073*t,.033*sin(pi*t),-.161-t*(.606 if side==1 else .536)))
            arm.append([o+V((cos(a)*r,sin(a)*.82*r,.016*cos(3*a+.15*j))) for k in range(14)
                     for a in (tau*k/14,) for r in (.066+.013*sin(a*4+1.29*j)+.008*cos(a*7+j)+.009*sin(j*.73),)])
        g.loft(arm[::-1],['wool','sand']+['oilskin']*8,True)
    # Hood rolled outwards, dark cloth lining.
    g.loft([[V((.032+.85*r*cos(a),.6*r*sin(a),z+.035*cos(a)+.018*sin(4*a))) for i in range(21)
             for a in [tau*i/21]] for z,r in ((-.202,.109),(-.084,.143),(-.047,.16),(-.052,.122),(-.124,.083))],
             ['oilskin','primrose','wood','wool'],True)
    pendulum(g.done(),origin,.411,53,.051,.24)


def port_light_box(b):
    g=Batch(b,'Eaves')
    x,w,l,z=b.C,b.W,b.U,b.R
    # Rain lip has been soldered up, with fresh clips and patches of bare timber showing.
    a=V((x+l+.279,w+.174,z+.023))
    end=x-l-.142
    r=random.Random(484)
    for j in range(81):
        p=a-X*r.uniform(.019,3.052)-Z*r.uniform(.008,.086)-Y*.026
        u=X*r.uniform(.006,.042)
        v=Z*r.uniform(.003,.009)
        g.quad((p-u,p-v*.764,p+u+v,p+v),r.choice(('grain','pine','rope','sand')))
    for k in (.183,.242,1.389,2.69):
        p=a-X*k-Y*.028
        g.rod(p,p-X*.021,.034,'tarnish',9)
        g.rod(p-Z*.058,p-Z*.058+Y*.016,.013,'brass',7)
        trail=p-Z*.074+Y*.008
        g.quad([trail+X*.007,trail-X*.004,trail-Z*.038],'rust')
    # Bakelite isolator with conduit and old hand-lettered red tab.
    p=V((x-l+.261,w+.166,z-1.404))
    g.box(p,(.173,.093,.207),'wool',bev=.016)
    g.box(p+Y*.047,(.164,.017,.186),'tarnish',bev=.007)
    for a in SIDES:
        for c in SIDES:
            q=p+X*.059*a+Z*c*.072+Y*.056
            g.rod(q,q+Y*.008,.009,'brass',7)
    g.rod(p+Y*.055,p+Y*.081,.053,'rubber',13)
    g.rod(p+Y*.081,p+Y*.099,.039,'cream',13,.029)
    g.box(p+Y*.103,(.022,.031,.095),'red',Euler((0,.37,0)).to_matrix(),.006)
    # Exposed loom laced up the wall beside the door, with just the end of a cloth sleeve.
    # Kept on the door with a flexible loop over to the jamb.
    g.tube([p+Z*.098,p+Z*.172,p-X*.076+Z*.217,p-X*.227+Z*.197-Y*.022,p-X*.267+Z*.162-Y*.036,
            p-X*.297+Z*.131-Y*.098,p-X*.333+Z*.273-Y*.139,p-X*.333+Z*.913-Y*.139,
            p-X*.326+Z*1.242-Y*.074,p-X*.286+Z*1.318-Y*.028],.013,'pitch')
    for i in range(4):
        q=p-X*.333+Z*(.362+i*.167)-Y*.139
        g.rod(q,q+Z*.033,.02,'silver',9)
        g.rod(q,q+X*.067,.009,'iron')
    g.tube([p-Z*.07,p-Z*.163,p+X*.074-Z*.202,p+X*.14-Z*.216,p+X*.164-Z*.167,p+X*.17-Z*.101-Y*.05],.012,'rubber')
    a=V((x-l+.49,w+.149,z-1.218))
    g.box(a,(.132,.013,.079),'oxide',bev=.004)
    for i in range(3):
        g.box(a+Y*.009+Z*(.019-i*.019),(.094-i*.012,.005,.006),'cream')
    # Old stripes worn through on the life belt, short string bound to the beckets.
    p=V((x-.286,w+.255,z-1.462))
    for k in range(28):
        t=r.uniform(.5,2.701)
        u=X*sin(t)-Z*cos(t)
        n=X*cos(t)+Z*sin(t)
        a=p+n*r.uniform(.235,.287)+Y*.065
        d=u*r.uniform(.005,.013)
        g.quad((a-d,a+n*.006,a+d,a-.004*n),r.choice(('cork','oxide','rope')))
    for k in range(3):
        g.tube([p+V((.19,.025,.179)),p+V((.205,.041,.265)),p+V((.226,.013,.298)),
                p+V((.253,.036,.226)),p+V((.239,.083,.114)),p+V((.246+.011*k,.064,-.026))],.006,'twine',4)
    # Clips holding the spare gaff stowed aft.
    for k in (.26,.718):
        a=V((-1.995,1.391,b.D)).lerp(V((-2.141,1.34,3.452)),k)
        g.rod(a,a+Z*.047,.032,'brass')
        g.rod(a+Z*.012,V((end+.141,w,a.z)),.015,'iron')
    g.done()

def lantern(g,p,c):
    g.rod(p,p+Z*.062,.116,'iron',10)
    g.rod(p+Z*.053,p+Z*.203,.091,c,14)
    for a in (0,.5,1,1.5):
        u=p+.096*(X*cos(pi*a)+Y*sin(pi*a))
        g.rod(u,u+Z*.228,.008,'iron',5)
    g.rod(p+Z*.192,p+Z*.244,.112,'dark',12,.076)
    g.rod(p+Z*.242,p+Z*.278,.049,'brass',8)
    for t in (.08,.136,.169):
        g.ring(p+Z*t,.092,.006,'iron',Z,12,4)

def electrics(b):
    g=Batch(b,'Lanterns')
    x,l,w,z=b.C,b.U,b.W,b.R
    for s in SIDES:
        pt=V((x+l*.43,s*(w-.066),z+.106))
        g.box(pt-Z*.022,(.483,.317,.061),'wood',bev=.016)
        g.box(pt-Y*s*.132+Z*.131,(.471,.021,.268),'dark')
        g.box(pt-X*.208+Z*.132,(.031,.298,.268),'jade' if s==-1 else 'oxide')
        lantern(g,pt,'port' if s==1 else 'starboard')
        # Enamel spun work light on a pipe outrigger.
        start=V((x+s*(l-.114),s*(w+.058),z-.021))
        tip=start+V((s*.439,.621*s,.093))
        q=tip-Z*.257
        g.tube([start-Z*.146,start,tip-X*.087*s,tip,tip-Z*.184],.029,'iron',8)
        g.tube([start-Z*.144,start+Y*.276*s-Z*.076,tip-Z*.019],.014,'dark',6)
        free=b.j in (0,1)
        if free:
            g.rod(q+Z*.151,q+Z*.177,.053,'brass',10)
            g.tube([tip-X*.064,tip-.117*X-.084*Z,q-.106*X+Z*.153,q+Z*.084],.012,'rubber',5)
            bracket=g
            g=Batch(b,'Work_shade')
        g.rod(q+Z*.046,q+Z*.149,.063,'brass',10)
        g.rod(q-Z*.014,q+Z*.073,.218,'jade' if b.j%2==0 else 'rust',18,.086)
        g.rod(q-Z*.027,q-Z*.012,.219,'cream',18)
        g.rod(q-Z*.082,q-Z*.022,.043,'dark',9)
        hot=Batch(b,'Work_lamp')
        hot.ball(q-Z*.127,(.061,.061,.088),'lamp' if b.hero or b.j==1 and s==-1 else 'dim',12,7)
        bulb=hot.done()
        bulb.visible_shadow=False
        for i in range(5):
            v=.085*(cos(i*tau/5)*X+sin(i*tau/5)*Y)
            g.tube([q+v,q+v-Z*.169,q-Z*.224],.006,'iron',4)
        if free:
            g.ring(q-Z*.153,.082,.007,'silver',Z,14,5)
            g.ring(q-Z*.014,.218,.006,'silver',Z,20,5)
            swinging=[bulb,g.done()]
            if b.hero and s==1:swinging.append(light(b,'rail',q-Z*.162,24,(1,.67,.33)))
            suspension(b,q+Z*.142,swinging,1.54*s+b.j,26+3*s,.067,'Gimbal')
            g=bracket
    g.done()

def roof_gear(b):
    g=Batch(b,'Funnel')
    x,l,w,z=b.C,b.U,b.W,b.R
    # Curved stack with rain hood and heat shield, ventilator cowls, paired whips.
    p=V((x-.519*l,-w*.629,z+.097))
    a=p+Z*STACKS[b.j]-X*.064
    g.rod(p-Z*.113,p+Z*.162,.213,'dark',12,.182)
    g.rod(p,a,.132,'iron',16)
    for h in (.187,.314,.475):
        q=p.lerp(a,h)
        g.rod(q,q+Z*.041,.149,'silver',12)
    g.rod(a-Z*.273,a,.146,'pitch',16)
    g.rod(a,a+Z*.066-X*.108,.113,'dark',12)
    g.rod(a-X*.153+Z*.063,a-X*.153+Z*.119,.178,'iron',14,.113)
    for s in SIDES:
        q=V((x+l*.663,(.708 if b.hero else .582)*s,z+.142))
        g.rod(q-Z*.064,q+Z*.31,.079,'cream')
        g.rod(q+Z*.282,q+Z*.282+X*.16,.114,'cream',10,.127)
        g.rod(q+Z*.282+X*.158,q+Z*.282+X*.168,.106,'oxide',10)
        g.rod(q+Z*.282+X*.166,q+Z*.282+X*.171,.083,'dark',10)
    for i in range(WHIPS[b.j]):
        q=V((x+l*(-.862+.596*i),w*(-.849 if i==1 else .882),z+.116))
        delta=V((b.r.uniform(-.324,.088),b.r.uniform(-.353,.292),b.r.uniform(1.59,2.844)))
        g.rod(q-Z*.071,q+Z*.103,.049,'cream')
        g.rod(q+Z*.103,q+.16*delta,.028,'iron')
        if b.j in (0,1):
            # Flexible aerial with an insulating collar, pinned below the first free section.
            whip=Batch(b,'Whip')
            frames=range(-3,126,4)
            def antenna(f):
                arc=[]
                for j in range(12):
                    u=j/11
                    t=f*(.235+i*.023)+i*3.22+2*b.j-u*.76
                    a=q+delta*(.16+.84*u)+u*u*(b.wind*(.032*sin(t)+.066*gust(f-3))+.026*Y*cos(t*.88))
                    r=.014-.008*u
                    arc.append([a+r*(X*cos(k*tau/6)+Y*sin(k*tau/6)) for k in range(6)])
                return arc
            whip.loft(antenna(frames[0]),['dark']*8+['iron','cream','dark'],True)
            morph(whip.done(),frames,lambda f:[p for row in antenna(f) for p in row])
            g.rod(q+delta*.191,q+delta*.218,.026,'tarnish',9)
            g.tube([q+Z*.08,q-X*.087+Z*.104,q-X*.119+Z*.014,q-X*.198-Z*.041,q-X*.287-Z*.033],.011,'rubber')
        else:g.rod(q+.16*delta,q+delta,.014,'dark',6,.0055)
        for k in range(4):g.rod(q+delta*(.147+.014*k),q+delta*(.155+.014*k),.029,'silver')
    g.done()

def halyard(b,g,p,q,r,c,sag=.083,swing=0,wave=0):
    # Bend with gravity and inland wind. Sway roughly against roll.
    n=18 if b.hero else 11
    pts=[p.lerp(q,i/n)+sin(pi*i/n)*(-Z*sag+b.wind*(wave*.22+.019)) for i in range(n+1)]
    if swing:
        cable=Batch(b,'Fall')
        cable.tube(pts,r,c,6 if b.hero else 4)
        ob=cable.done()
        ob.shape_key_add(name='Basis')
        keys=ob.data.shape_keys
        keys.name=ob.name+'_motion'
        phase=b.r.random()*tau
        for mode in (0,1):
            key=ob.shape_key_add(name='Lateral' if mode==0 else 'Tension')
            key.slider_min=-2;key.slider_max=2
            direction=Y if mode==0 else b.wind+Z*.42
            for j,v in enumerate(key.data):
                u=(j//(6 if b.hero else 4))/n
                v.co+=direction*sin(pi*u*(1+mode))*swing
            for f in range(-5,129,4):
                v=-tide(b,f-7)[1].x*13+.24*sin(f*.149+phase)
                key.value=v if not mode else .35*sin(f*.188+phase)*(1+gust(f))+.18*cos(f*.147)
                key.keyframe_insert('value',frame=f)
        keys.animation_data.action.name=ob.name+'_Swing'
    else:g.tube(pts,r,c,5)
    if b.near:
        for origin,d in [(q,(pts[-2]-q).normalized()),(p,(pts[1]-p).normalized())]:
            g.rod(origin+d*.039,origin+d*.186,r*1.86,'silver',6)
            g.rod(origin+d*.178,origin+d*.22,r*2.13,'dark',6)

def pennant(b,a,length,height,label,colors):
    # Travelling fabric samples fixed to the luff. Tattered ends follow the gust.
    along=b.wind
    off=Z.cross(along)
    n,v=18 if b.near else 12,7 if b.near else 4
    phase=b.r.uniform(0,tau)
    cut=(0,1,1,2,3,0,2)[b.j] if label=='Mast' else (b.j+2)%4
    speed=(.273+.037*b.j) if label=='Mast' else (.397-.014*b.j)
    rag=[b.r.uniform(.016,.137) if j!=2 else .243 for j in range(v+1)]
    if cut==1:
        rag=[r+.303*(1-abs(2*j/v-1)) for j,r in enumerate(rag)]
    elif cut==2:
        rag=[.062 if j%3 else .176 for j in range(v+1)]
    def flag(f):
        m=Batch(b,'Streamer_'+label)
        for i in range(n+1):
            for j in range(v+1):
                u=i/n; t=j/v
                w=u*(1-rag[j]*u**8)
                h=height*(t-.5)*(1-(.71,.324,.175,.912)[cut]*w)
                if cut==1:h+=.043*w
                if cut==3:h-=.088*w
                k=gust(f-3*w)
                arg=w*(11.4-.31*b.j)-f*speed+phase+t*.796+.388*sin(.183*f)+.336*k
                extra=(.026+.084*u)*sin(arg)+u*.137*sin(f*.117+phase)
                pos=a+Z*(h+w*height*(-.58+.41*k+.331*sin(arg*.731)+.071*sin(2.41*arg)+.127*sin(.135*f+phase)))
                pos+=along*length*w*(.94+.033*k)+off*(extra*sqrt(w)+.021*w*cos(arg*2.1))
                m.v.append(pos)
                if i*j:
                    ix=i*(1+v)+j
                    m.face([ix-v-2,ix-v-1,ix,ix-1],colors[0 if i<=1 else 1 if 4<=i<=6 else 2],True)
        if b.j in (0,1) and label=='Mast':
            # Narrow turned hems and split yarns at the fly follow the same samples as the canvas.
            for side in (0,v):
                for i in range(n):
                    t=side+(1 if side==0 else -1)
                    first=i*(v+1)
                    last=first+(v+1)
                    p0=m.v[first+side];p1=m.v[last+side]
                    a0=p0.lerp(m.v[first+t],.226)
                    a1=p1.lerp(m.v[last+t],.226)
                    m.quad([p0+off*.0024,p1+off*.0024,a1+off*.0024,a0+off*.0024],
                           'sand' if i in (3,4,5) else 'oxide' if b.hero else 'slate')
            for j in range(6):
                p0=m.v[n*(v+1)+(0,1,2,3,6,7)[j]]
                for i in range(4):
                    u=(i+1)/4
                    t=.43*f+j*1.45-u*.676
                    p1=m.v[n*(v+1)+(0,1,2,3,6,7)[j]]+along*(.054+.043*sin(j*1.72))*u+Z*u*(.028*cos(t)+.013*sin(j))+off*u*.032*sin(t)
                    m.quad([p0-Z*.0036,p1-Z*.0029,p1+Z*.0029,p0+Z*.0036],'twine' if j==2 else colors[2])
                    p0=p1
        return m
    frames=range(-1,124,2)
    m=flag(frames[0]);o=m.done()
    g=Batch(b,'Luff')
    for s in SIDES:
        p=a+s*Z*height*.467
        g.rod(p-along*.077,p+along*.053,.014,'hemp')
        g.ring(p,.029,.009,'brass',off,10,5)
    g.rod(a-Z*height*.5,a+Z*height*.5,.016,'hemp')
    g.done()
    morph(o,frames,lambda f:flag(f).v)
    o.modifiers.new('Canvas','SOLIDIFY').thickness=.002

def block(g,p,axis=Y):
    g.rod(p-axis*.062,p+axis*.062,.094,'grain',12)
    g.rod(p-axis*.087,p+axis*.087,.026,'silver')
    g.tube([p-axis*.067,p-axis*.067+Z*.106,p+Z*.191,p+axis*.067+Z*.106,p+axis*.067],.017,'dark',6)
    g.ring(p-Z*.112,.048,.013,'iron',axis,12,5)

def boom(b,g,P,Q,head):
    g.rod(P,Q,.085,'cream' if b.j%2==0 else 'wood',12,.056)
    direction=(Q-P).normalized()
    if b.hero:
        # Brass collars, a return line and a painted capacity band on the loading derrick.
        across=direction.cross(Y).normalized()
        for i,t in enumerate((.158,.173,.341,.663,.831,.852,.919)):
            a=P.lerp(Q,t)
            r=.09-t*.027
            g.rod(a,a+direction*(.036 if i!=2 else .067),r,('red','oxide','iron','silver','rust','red','dark')[i],12)
            g.rod(a+Y*r,a+Y*(r+.024),.024,'brass',7)
        for off in (.026,.063):
            g.tube([P.lerp(Q,t)+across*off+Y*(.118-.028*t)-Z*(.037*sin(3*pi*t)**2+.013) for t in [i/26 for i in range(27)]],.011,'rubber',6)
        for t in (.022,.167,.34,.659,.839,.971):
            a=P.lerp(Q,t)
            g.rod(a+Y*(.103-.028*t),a+Y*(.103-.028*t)+across*.09-Z*.02,.013,'silver')
        g.tube([P+Y*.125,P+Y*.225-X*.127,P+Y*.195-X*.193-Z*.284,P+Y*.171-X*.198-Z*.379,
                P+Y*.147-X*.087-Z*.417,P+Y*.059-Z*.395],.019,'rubber',6)
    for u,m in ((0,.097),(.104,.094),(.879,.069),(.963,.069)):
        p=P.lerp(Q,u)
        g.rod(p,p+.095*direction,m,'iron',10)
    g.rod(Q-.081*Y,Q+.081*Y,.043,'silver')
    g.rod(P-.143*Y,P+.143*Y,.057,'dark')
    g.rod(P+.128*Y,P+.165*Y,.039,'brass')
    halyard(b,g,head,Q,.015,'iron',.037)
    halyard(b,g,head-Z*.134,Q-.21*direction,.009,'hemp',.106,.051)
    block(g,Q-Z*.185)
    block(g,P+.163*Z)
    halyard(b,g,Q-.223*Z,P+.169*Z,.012,'dark',.173,.069,.113)
    dest=b.top(.723 if b.M>0 else -.756,1)-Y*.06
    halyard(b,g,Q-Z*.241,dest,.012,'rope',.104,.112,.68)

def rig(b):
    g=Batch(b,'Standing')
    a=V((b.M,0,b.D))
    p=V((b.M+RAKE[b.j],0,b.H))
    d=(p-a).normalized()
    c=('wood','cream',None,'iron','grain','rust','bone')[b.j]
    g.rod(a,p,.111,c,12,.041)
    g.rod(a,a+.81*d,.129,'iron',12,.123)
    for h in (.75,.904,1.21,2.36,b.H-b.D-1.14,b.H-b.D-.24):
        r=.127-.061*h/(b.H-b.D)
        g.rod(a+d*h,a+d*(h+.076),r,'dark',10)
    g.rod(p-d*.79,p,.052,'cream',10,.041)
    g.rod(p-d*.055,p+.066*d,.073,'iron')
    g.rod(p+.066*d,p+.178*d,.043,'lamp' if b.j in (0,4) else 'cream')
    g.ball(p+.178*d,(.055,.055,.039),'iron',8,4)
    h=p-d*(1.18 if b.j%2==0 else 1.49)
    # Centre the yard on the rake, brace at the heels and truck.
    extent=b.B*(.441 if b.j!=4 else .285)
    cross=Y*extent
    g.rod(h-cross,h+cross,.051,'iron',10)
    for s in SIDES:
        q=h+s*cross
        g.rod(q-s*Y*.159,q+s*Y*.042,.056,'cream')
        g.rod(h-.607*d,q-.714*s*Y,.027,'iron')
        halyard(b,g,q,p-.226*d,.009,'dark',.042)
        if b.j!=5:block(g,q-Z*.179)
        foot=b.top(.307 if b.M>0 else -.303,s)
        halyard(b,g,q-Z*.201,foot,.011,'hemp',.036,.129,.25)
        halyard(b,g,p-.104*d,b.top(.163 if b.M>0 else -.146,s),.013,'iron',.087)
        # Lead the backstay around the aft wheelhouse of the short boats.
        if b.j in (1,5):
            fair=V((b.C-b.U-.105,s*(b.W+.158),b.R+.036))
            g.rod(fair,fair-Y*s*.251,.017,'iron')
            halyard(b,g,p-.243*d,fair,.013,'dark',.085,.04 if s==1 else 0)
            halyard(b,g,fair,b.top(-.849,s),.013,'iron',.038)
        else:halyard(b,g,p-.243*d,b.top(-.847 if b.M>0 else .861,s),.013,'dark',.138,.04 if s==1 else 0)
        if b.hero or b.j in (3,4):
            halyard(b,g,q-Z*.197,h-d*2.46,.008,'dark',.192,.044)
    for t in (.956,.59) if b.M>0 else (-.95,-.61):
        halyard(b,g,p-.155*d,b.top(t,-1),.012,'iron',.097)
    # Two spreaders on the larger seine boat.
    if b.j in (3,6):
        g.rod(h-Z*1.22-cross*1.11,h-Z*1.22+cross*1.11,.05,'dark')
        for s in SIDES:
            g.rod(a+Y*1.23*s,p-d*1.83,.071,'iron')
            halyard(b,g,h-Z*1.22+cross*s*1.11,b.top(-.672,s),.014,'dark',.113)
    if b.j in (0,1,4):
        for i in range(10 if b.hero else 7):
            pt=a+(1.04+i*.323)*d
            g.rod(pt+Y*.043,pt+Y*.364,.016,'silver')
        for y in (.083,.349):
            g.rod(a+Y*y+Z*.76,a+d*(4.28 if b.hero else 3.35)+Y*y,.021,'dark')
    tip=V((b.L*.401*(1 if b.M>0 else -1),.455,b.H*(.587 if b.j!=1 else .698)))
    boom(b,g,a+d*1.48,tip,p-d*.386)
    masthead(b,a,p,d,h,cross)
    hook(b,tip-Z*.298)
    pennant(b,p-.364*d+.046*b.wind,1.025 if b.hero else .749,.397 if b.hero else .283,'Mast',
            ('cream','bone' if b.j in (0,1,3) else 'red','red' if b.j in (0,4,5) else 'blue'))
    if b.j in MIZZEN:
        # Short mizzen or aft derrick with flying burgee.
        x=MIZZEN[b.j]
        foot=V((x,-.227,b.D))
        head=foot+V((-.23,0,b.H*.638))
        g.rod(foot,head,.079,'wood' if b.j!=3 else 'iron',10,.043)
        g.rod(head-Z*.12,head+Z*.096,.063,'dark')
        for s in SIDES:
            halyard(b,g,head,b.top(x*2/b.L+.126,s),.011,'iron',.134)
        halyard(b,g,head,p-Z*.84,.011,'iron',.293,.118)
        pennant(b,head-Z*.265+.041*b.wind,.68,.243,'Aft',('cream','ochre','ochre' if b.j!=4 else 'dark'))
        if b.j in (0,3):
            end=V((x*1.065,.662,b.R+.629))
            g.rod(foot+Z*1.343,end,.072,'iron')
            halyard(b,g,head-Z*.128,end,.015,'dark',.056)
            block(g,end-Z*.184)
    g.done()

def gust(f):
    return sum(exp(-((f-t)/9)**2) for t in base.GUSTS)

def morph(ob,frames,shape):
    """Interpolated absolute shape samples. shape() returns positions in mesh space."""
    ob.shape_key_add(name='Basis')
    keys=ob.data.shape_keys
    keys.name=ob.name+'_motion'
    keys.use_relative=False
    for i,f in enumerate(frames):
        if i:
            key=ob.shape_key_add(name='T%03d'%f,from_mix=False)
            key.data.foreach_set('co',[x for p in shape(f) for x in p])
        else:key=keys.key_blocks[0]
        key.interpolation='KEY_LINEAR'
    for f in [frames[0],frames[-1]]:
        keys.eval_time=10*(f-frames[0])/(frames[1]-frames[0])
        keys.keyframe_insert('eval_time',frame=f)
    for fc in keys.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    keys.animation_data.action.name=ob.name+'_morph'

def cleat(g,p,q=1):
    g.box(p,(.254*q,.096*q,.032*q),'iron',bev=.006)
    for s in SIDES:
        a=p+X*s*.076*q
        g.rod(a,a+Z*.099*q,.028*q,'iron')
    g.rod(p+(-X*.178+Z*.095)*q,p+(X*.178+Z*.095)*q,.029*q,'silver')
    for s in SIDES:
        g.rod(p+(X*s*.132+Z*.095)*q,p+(X*s*.208+Z*.116)*q,.029*q,'iron',7,.022*q)

def moor(b):
    if b.j not in LINES:return
    gear=Batch(b,'Fairleads')
    for j,(t,s,idx,sag) in enumerate(LINES[b.j]):
        q=b.top(t,s)+Z*.068
        rope='hemp' if j%2 else 'rope'
        r=.018 if b.sk else .024 if j else .031
        eye=q-s*Y*.056
        cleat(gear,eye,.69 if b.sk else 1)
        for m in range(3):
            gear.ring(eye+Z*(.024+.021*m),.098,.013,rope,Z,14,4,.57)
        A=V(base.MOORINGS[idx])
        B=eye+Z*.062
        frames=range(-3,126,4)
        def fairlead(f):
            pos,rot=tide(b,f)
            return pos+rot.to_matrix()@B
        origin=A+(fairlead(60)-A).normalized()*.046
        spans=[(fairlead(f)-origin).length for f in frames]
        length=max(spans)+.453*sag*sag/max(spans)
        # Fix a sample at the corner. A falling rope can bear on the edge of
        # the coping, but it may never slice through the stone between samples.
        edge=base.EDGE_X+.043
        notch=round(32*(edge-origin.x)/(fairlead(60).x-origin.x))
        notch=max(3,min(19,notch))
        def line(f):
            g=Batch(b,'Moor_%02d'%j)
            P=fairlead(f)
            lip=(edge-origin.x)/(P.x-origin.x)
            wind=.021*sin(f*.068+j)
            def path(u):
                a=origin.lerp(P,u)
                a.y+=wind*sin(u*pi)
                a.z-=4*depth*u*(1-u)
                a.z+=raise_at_lip*(u/lip if u<lip else (1-u)/(1-lip))
                return a
            us=[i*lip/notch if i<=notch else lip+(i-notch)*(1-lip)/(32-notch) for i in range(33)]
            # Select the catenary depth for an inextensible warp, with a little
            # give at the outer limit of travel. Samples are baked, no solver on farm.
            lo,hi=.39*sag,1.12
            for _ in range(10):
                depth=(lo+hi)*.5
                raise_at_lip=0
                raise_at_lip=max(0,.052-path(lip).z)
                pts=[path(u) for u in us]
                size=sum((a-z).length for a,z in zip(pts,pts[1:]))
                if size>length:hi=depth
                else:lo=depth
            g.tube(pts,r,rope,8)
            if b.hero and j in (0,1):
                # An eye splice under a sailcloth guard. The loose end springs with the warp.
                u=.716 if j==0 else .849
                for i in range(11):
                    k=u+i*.0039
                    c='sand' if j else 'canvas'
                    g.rod(path(k),path(k+.0042),r*(1.19+.18*cos(.41*i)),c if i not in (1,2,8,10) else 'tar',8)
                root=path(u+.021)
                for i in range(4):
                    k=.037*cos(i*5.72+f*.216)
                    g.tube([root,root+V((-.012,-.053,.009)),root+V((.041*i-.112,-.074,-.041+k*.35)),
                         root+V((.056*i-.143,-.096,-.056-.015*i+k))],.0039,'rope',4)
            if j!=1:
                for i in range(6):
                    a=.865+.006*i
                    g.rod(path(a),path(a+.0054),r*1.39,'dark' if i not in (1,3) else 'cork',8)
            return g
        g=line(frames[0])
        ob=g.done(False)
        morph(ob,frames,lambda f:line(f).v)
    gear.done()


def fishing_rail(b,pts,s):
    # The creel floats ride outboard. Pivot the hanging lead about its own hitch.
    g=Batch(b,'Rail_ties')
    def at(u):
        i=min(3,int(u))
        return pts[i].lerp(pts[i+1],u-i)
    def axes(u):
        tangent=(at(u+.004)-at(u-.004)).normalized()
        return tangent,s*Z.cross(tangent).normalized()
    for u,r,drop,lean,c,band in (
        [(3.12,.141,.379,.031,'carmine','bone'),(2.58,.121,.562,-.016,'sand','carmine'),
         (2.18,.099,.257,-.059,'primrose','sage')] if b.hero else
        [(.11,.171,.609,-.063,'enamel','blue'),(.821,.138,.394,.013,'oilskin','bone'),
         (1.82,.096,.596,.088,'carmine','primrose')]):
        a=at(u)
        d,n=axes(u)
        # Two turns and the bight at the rail.
        for k in (-1,0,1):
            g.ring(a+d*k*.021,.033,.012,'hemp' if k==1 else 'rope',d,10,5)
        a+=n*.031
        float_mesh=Batch(b,'Dan_float')
        # The forward float clears the turn of the stem on the inward swing.
        neck=n*(r+(.166 if b.hero and u>3 else .086))+d*lean-Z*(drop-1.49*r)
        center=neck-1.49*r*Z
        # Slightly asymmetric pear, overpainted band and reinforced lifting eye.
        profile=[(-1.01,.083),(-.98,.294),(-.87,.534),(-.65,.797),(-.39,.942),(-.037,1),
            (.148,.99),(.236,.978),(.581,.854),(.878,.643),(1.02,.502),(1.172,.356),(1.314,.269)]
        count=16
        rows=[]
        for h,rad in profile:
            row=[]
            for i in range(count):
                t=tau*i/count
                worn=rad*(1+.012*sin(5*t+h)-.042*exp(-9*(h+.28)**2)*cos(2*t+.46))
                tilt=.24*sin(7.1*u)
                slim=.888 if c in ('sand','oilskin') else 1
                row.append(center+r*(X*(worn*cos(t)*slim+h*.047)+Y*(worn*sin(t)*slim+.013*sin(t*3))+Z*(h+tilt*sin(t+.76)*rad+.037*sin(t*3))))
            rows.append(row)
        col=[c]*10+['midnight','seal']
        if c not in ('oilskin','primrose'):
            col[7 if c=='sand' else 5]=band
        float_mesh.loft(rows,col,True)
        if c in ('sand','red','carmine'):
            for k in range(2,10):
                u0=k if c=='sand' else k+2
                angle=tau*u0/count
                p1=rows[k][u0]+.003*V((cos(angle),sin(angle),0))
                p2=rows[k+1][u0]+.003*V((cos(angle),sin(angle),0))
                float_mesh.rod(p1,p2,.004,'hemp',4)
        float_mesh.ring(neck,.213*r,.111*r,'midnight',n,12,6)
        float_mesh.rod(neck-Z*r*.297,neck-Z*r*.183,.371*r,'dark',12,.297*r)
        float_mesh.rod(center-Z*r*1.047,center-Z*r*.966,r*.133,'iron',8)
        eye=neck+r*.087*Z
        float_mesh.tube([V((0,0,0)),n*.057-Z*.026,eye+n*.012,eye-n*.043,eye.lerp(n*.041,.414)-n*.022],.014,'rope',6)
        delta=eye.normalized()
        for i in range(3):
            k=eye-delta*(.039+.013*i)
            float_mesh.rod(k,k-.017*delta,.024,'twine' if i==1 else 'hemp',7)
        pendulum(float_mesh.done(),a,u*2.41,28+u*2,.094,.48)
    # Seizing and replacing old joins along the dented stanchions.
    for i in range(1,4):
        p=pts[i]
        g.rod(p-Z*.064,p,.032,'tarnish')
        for k in range(4 if i!=3 else 7):
            u=i+(k-2)*.025
            g.rod(at(u),at(u+.019),.028,'cream' if i==2 else ('grain','iron','rust')[k%3],7)
    if b.hero:tarpaulin(b,at,axes,.681,1.411)
    else:tarpaulin(b,at,axes,2.26,3.61)
    if b.hero:
        # Sagging tether between the floats, two gear tags and small corks.
        def path(t):
            u=.15+1.784*t
            d,n=axes(u)
            return at(u)+n*(.05+.036*sin(pi*t))-Z*(.264*sin(pi*t)+.053*sin(2*pi*t))
        rope=[at(.148)]+[path(i/28) for i in range(29)]+[at(1.931)]
        g.tube(rope,.013,'rope',6)
        for k in range(9):
            u=(k+.61)/9+.016*sin(k*9.33)
            pt=path(u)
            if k!=5:
                cork(g,pt,path(u+.02)-path(u-.02),.043+.012*sin(k*8.721),('red','sand','bone','cork','hemp')[k%5],True)
        p=at(.371)
        # A broken loop of plaited rope, most tucked within bulwark.
        for j in range(4):
            d,n=axes(.371)
            loc=p-d*(.029*j)
            g.tube([loc+n*(.029+.206*t+.022*sin(3*ang+j))+Z*(.051-t*(.493+.024*j))
                    +d*(.119+.009*j)*sin(ang)+d*t*.077 for i in range(25)
                    for ang in (tau*i/24,) for t in ((1-cos(ang))*.5,)],.017,'rope' if j!=1 else 'hemp',6)
        g.tube([p,p-n*.036,p-n*.056-Z*.031,p+n*.015-Z*.074,p+n*.073-Z*.031,p+n*.052+Z*.05,p+Z*.062],.016,'tar')
    g.done()


def tarpaulin(b,at,axes,start,end):
    g=Batch(b,'Drying_canvas')
    m,n=25,18
    col='sage' if b.hero else 'oilskin'
    def pt(x,y):
        k=start+(end-start)*x
        a=at(k)
        d,o=axes(k)
        u=max(0,(y-.278)/.722)
        wobble=.022*sin(19*x+u*3)+.012*cos(34*x-3*u)+.004*cos(79*x)
        if y<=.167:
            return a-o*(.048+.063*(.167-y)*5)+Z*(.029-1.041*(.167-y))
        if y<=.278:
            return a+o*(y-.218)*1.146+Z*(.055-.022*abs(y-.221)*17+.008*sin(24*x))
        return a+o*(.065+.12*u+.055*sin(u*3.1)+wobble*(1+u))+d*(.042*sin(4*x+u*5)*u)+Z*(
             .03-u*(.457+.07*sin(x*6)+.032*cos(x*16)+.094*x if b.hero else .357+.083*cos(4*x))-.025*u*sin(14*x+5*u))
    for i in range(m+1):
        for j in range(n+1):
            g.v.append(pt(i/m,j/n))
            if i*j:
                k=i*(n+1)+j
                c='canvas' if j in (16,18) or i in (1,25) else 'pale' if j==15 else col
                if i in (6,7,8,9,10,11,12) and j in (8,9,10,11):c='wool' if b.hero else 'sage'
                g.face((k-n-2,k-1,k,k-n-1),c,True)
    for i in (0,1):
        g.tube([pt(i,j/n) for j in range(n+1)],.006,'hemp')
    for j in (.872,1):
        g.tube([pt(i/m,j) for i in range(m+1)],.005,'rope')
    for i in (.11,.82):
        p=pt(i,.956)
        d,o=axes(start+(end-start)*i)
        g.rod(p-o*.007,p+o*.013,.019,'brass',9)
        g.rod(p+o*.013,p+o*.016,.011,'dark',7)
        a=pt(i,.233)
        g.tube([a-o*.086-Z*.073,a-o*.053,a+Z*.021,a+o*.062-Z*.018,a+o*.079-Z*.069],.011,'twine')
    ob=g.done()
    ob.modifiers.new('Double_felled','SOLIDIFY').thickness=.003
    ob.shape_key_add(name='Basis')
    for mode in (0,1):
        key=ob.shape_key_add(name='Hem' if mode else 'Billow')
        key.slider_min=-1.45;key.slider_max=1.45
        for p in key.data:
            f=max(0,min(1,(at(.5*(start+end)).z-p.co.z-.104)/.388))
            d,o=axes((start+end)/2)
            phase=p.co.x*8.35+2.4*mode
            p.co+=f*(o*(.029*sin(phase)+.051*(mode==0))+Z*.036*sin(phase+1.13)+d*.036*cos(phase*.59))
        for frame in range(-3,127,3):
            key.value=.42*sin(frame*.247+.64*b.j+mode*1.54)+gust(frame-4)*.79
            key.keyframe_insert('value',frame=frame)
    ob.data.shape_keys.name=ob.name+'_Wind'
    ob.data.shape_keys.animation_data.action.name=ob.name+'_Waves'

def rails(b):
    g=Batch(b,'Rails')
    for s in SIDES:
        for a,c,n in ((-.946,-.461,4),(.506,.94,4)):
            h=(.048 if b.sk else b.r.uniform(.303,.465))
            def end(i):
                return b.top(a+(c-a)*i/n,s)-s*Y*.058+Z*.039
            pts=[]
            for i in range(n+1):
                p=end(i)
                kink=V((-.019,.063*s,-.06)) if i==2 and s==1 else V((.018*b.r.random(),0,0))
                target=p+Z*h+kink*(.1 if b.sk else 1)
                g.rod(p,target,.019,'iron')
                g.rod(p-Z*.025,p+Z*.033,.037,'silver')
                pts.append(target)
            g.tube(pts,.022,'wood' if b.sk else 'silver',7)
            if a>0 and ((s==1 and b.hero) or (s==-1 and b.j==1)):
                fishing_rail(b,pts,s)
            if not b.sk:
                for j in range(n):
                    g.tube([end(j).lerp(pts[j],.46),pts[j].lerp(pts[j+1],.5)-Z*(.57*h+.024),end(j+1).lerp(pts[j+1],.46)],.009,'dark',5)
            station=a if a<0 else c-.05
            if any(side==s and abs(t-station)<.113 for t,side,_,_ in LINES.get(b.j,())):
                station=station-.173*(1 if station>0 else -1)
                if b.sk:station*=.61
            cleat(g,b.top(station,s)-s*Y*.052+Z*.045,.73 if b.sk else 1)
        for t in (-.85,-.418,.137,.529):
            p=b.hull(t,s,.136,.038)
            g.ring(p,.052,.012,'iron',Y,12,5,1.34)
            g.rod(p-X*.05+Z*.035,p+X*.05+Z*.035,.014,'silver',6)
    g.done()

def tyre_wall(g,pt,r,axis,n):
    """Cross-section of a used cross-ply tyre, open at the beads."""
    profile=((.738,-.212),(.728,-.244),(.747,-.279),(.791,-.284),(.81,-.263),(.87,-.288),
             (1.014,-.329),(1.117,-.324),(1.234,-.266),(1.286,-.238),
             (1.302,-.164),(1.29,-.092),(1.304,0),(1.29,.093),(1.304,.169),(1.288,.224),
             (1.239,.279),(1.163,.311),(1.113,.32),(1.095,.317),(1.074,.328),(1.027,.336),
             (.931,.318),(.852,.297),(.819,.268),(.79,.284),(.741,.272),(.721,.243),
             (.731,.202),(.976,.232),(1.151,.171),(1.174,0),(1.151,-.176),(.969,-.231))
    # Sectional contours in a single mesh, avoiding a visible UV seam.
    g.loft([[pt(j*tau/n,r*a,r*w) for a,w in profile] for j in range(n+1)],'rubber',True,False)
    for k in range(38):
        a=(k+.2)*tau/38
        for s in SIDES:
            verts=[pt(a+u,r*1.303,w*s*r) for u,w in ((-.053,.035),(.039,.036),(.087,.239),(-.017,.239))]
            g.loft([verts,[pt(a+u,r*1.328,w*s*r) for u,w in ((-.049,.038),(.033,.041),(.079,.224),(-.016,.224))]],'dark')
        p=pt(a,r*1.189,r*.31)
        g.rod(p-axis*r*.031,p+axis*r*.005,.006,'pitch',4)
    for t,w in ((.788,.284),(.994,.335),(1.124,.323)):
        g.tube([pt(k*tau/n,r*t,r*w) for k in range(n+1)],r*.017,'dark',5)
    # Scuffed carcass on the dock side. A couple of chalk slashes, no maker's mark.
    for j in range(6):
        a=3.59+j*.041
        g.tube([pt(a,.868*r,.299*r),pt(a+.024,.961*r,.332*r),pt(a+.034,1.027*r,.337*r)],.006,'dark' if j<5 else 'grain',4)

def fenders(b):
    g=Batch(b,'Fenders')
    for j,(t,s) in enumerate(TYRES[b.j]):
        r=b.r.uniform(.218,.302) if not b.sk else .145
        hang=b.r.uniform(.32,.61)
        if b.hero and j==1:hang=.601
        if b.hero and j==0:hang=.393
        p=b.hull(t,s,b.sheer(t)*hang,.16 if not b.sk else .111)
        axis=V((-(b.hull(t+.01,s).y-b.hull(t-.01,s).y)/(.01*b.L)*s,s,-.142)).normalized()
        k=axis.to_track_quat('Z','Y')
        u,v=k@X,k@Y
        flat=.786 if j==0 else b.r.uniform(.936,1.048)
        if v.z<0:v=-v
        detail=b.hero and j in (0,1)
        N=48 if detail else 22 if b.sk else 17
        def pt(a,rad=r,offset=0):
            return p+rad*(u*cos(a)+v*sin(a)*flat)+offset*axis
        if detail:
            first=len(g.f)
            if j==0:
                flat=.744
                u=(u+Z*.23).normalized()
            tyre_wall(g,pt,r,axis,N)
            if j==0:
                for index in range(first,len(g.f)):
                    if g.colors[index]=='rubber':g.colors[index]='seal'
            # Worn canvas binding at the split, a patch of paint, two slipped yarns.
            for k in range(6 if j==0 else 2):
                angle=(3.554 if j==0 else .187)+.083*k
                g.tube([pt(angle+.041*width,rad*r,width*r) for rad,width in
                    ((.721,-.28),(.703,-.066),(.712,.226),(.793,.315),(1,.362),(1.151,.35),(1.303,.243),(1.336,0),(1.3,-.229),(1.083,-.332),(.733,-.28))],
                    .012 if j==0 else .008,'hemp' if k%3 else 'rope',5)
            for k in range(8):
                a=(4.618 if j==0 else 2.214)+.031*k
                g.tube([pt(a,.935*r,.326*r),pt(a+.062,1.044*r,.342*r),pt(a+.084,1.09*r,.344*r)],
                       .0055,'sand' if k%3 else 'seal',4)
        else:
            g.ring(p,r,r*.302,'rubber',axis,N,10 if b.near else 6,flat)
            if b.near:
                for off in (-.068,.068):
                    g.tube([pt(i*tau/N,r*1.276,r*off*2) for i in range(N+1)],r*.04,'pitch',5)
                for rad in (.83,1.11):
                    g.tube([pt(i*tau/N,r*rad,r*.279) for i in range(N+1)],r*.027,'dark',4)
        for m in SIDES:
            a=pi/2+m*.318+(.213 if j==1 and detail else -.048 if detail else 0)
            A=pt(a,r*.684,r*.18)
            top=b.top(t+.029*m,s)+Z*.061
            if detail:
                # Loaded side of the warp passes down the outside of the sidewall.
                top-=Y*.018*s
                start=top-Y*s*.149
                g.rod(start-Z*.084,start+Z*.034,.027,'iron')
                g.rod(start+X*.074+Z*.022,start-X*.073+Z*.022,.021,'iron')
                c='rope' if j==1 else 'hemp'
                path=[start-X*.061-Z*.011,start-Y*.033+X*.013,start-Y*.022+X*.039,start,top,top+Y*.12*s,
                       pt(a,r*1.323,r*.346),pt(a,r*1.03,r*.407),pt(a,r*.773,r*.333),
                       pt(a,r*.635,r*.221),pt(a,r*.651,-r*.193),pt(a,r*.814,-r*.341),
                       pt(a,r*1.113,-r*.351),pt(a,r*1.378,-r*.191),pt(a,r*1.419,r*.131),
                       pt(a,r*1.352,r*.346)]
                g.tube(path,.019,c,8)
                if j==1 and m==1:
                    g.tube([q+X*.028 for q in path],.014,'jade',6)
                for k in range(4):
                    pos=path[5].lerp(path[6],.233+.029*k)
                    g.rod(pos,pos+Z*.014,.024,'sage' if j else 'cork',8)
                for kk in range(4):
                    M=top.lerp(path[5],.79)+Z*.006*kk
                    g.ring(M+X*.009*kk,.024,.007,'hemp',Y,11,5,.901)
                    a0=pt(a,r*1.362,r*.301)+Z*.013*kk
                    g.rod(a0,a0+Z*.015,.028,'grain' if kk==0 else 'twine',9)
                q=pt(a,r*1.443,r*.357)
                g.tube([q,q+V((-.021,.012,.036)),q+V((-.034,.027,-.014)),q+V((-.068,.043,-.128 if j==0 else -.086))],.014,c,6)
                g.rod(top-Y*.111,top+Y*.132*s,.023,c,9)
            else:
                g.tube([top-Y*s*.072,top,top+Y*s*.116,A+axis*.053,A,A-axis*.077,pt(a,r*1.34,-.026),pt(a,r*1.32,.058),A],.016 if not b.sk else .012,'hemp',6)
                g.rod(top-Y*s*.045,top+Y*s*.077,.024,'rope')
    g.done()


def manilla(b,t,s,r,h,index):
    # Rope fenders braided over a cork core, with narrow unravelling foot.
    g=Batch(b,'Pudding')
    p=b.top(t,s)+Z*.048
    g.rod(p-Y*s*.132-Z*.092,p-Y*s*.132+Z*.061,.027,'iron')
    g.rod(p-Y*s*.132+Z*.041-X*.073,p-Y*s*.132+Z*.041+X*.073,.021,'iron')
    ring=p+Y*s*(r+.076)
    for side in SIDES:
        g.tube([p-Y*s*.191+side*X*.058,p-Y*s*.113+side*.039*X,p+side*X*.018+Z*.02,ring+side*.018*X],.019,'rope')
    g.done()
    g=Batch(b,'Rope_fender')
    c='hemp' if index==0 else 'rope'
    rows=[(-.012,.176),(-h*.217,.239),(-h*.281,.712),(-h*.398,.904),(-h*.659,.946),(-h*.819,.871),(-h*.917,.693),(-h,.216)]
    def point(i,a,r0=0):
        z,u=rows[i]
        v=r*(u+r0)
        return V((v*cos(a),v*sin(a),z))
    g.loft([[point(k,i*tau/12) for i in range(12)] for k in range(len(rows)-1,-1,-1)],'hemp' if index!=1 else 'tar',True)
    n=10
    for i in range(n):
        a=i*tau/n
        for sign in SIDES:
            path=[point(j,a+sign*(.344*j+.12),.04*(-1)**(j+sign)) for j in range(1,8)]
            g.tube(path,r*.144,c if (i+index)%3 else ('sand' if index==0 else 'twine'),5)
    for k in range(3):
        q=Z*(-h*.159-.022*k)
        g.rod(q,q-Z*.019,r*.506,'tar' if index else 'jade')
    for i in range(7):
        a=i*tau/7
        q=point(7,a)
        g.tube([q,q+V((.012*cos(a),.012*sin(a),-.031)),q+V((.024*cos(a),.026*sin(a),-.074-.031*cos(i*7.1)))],.009,c)
    pendulum(g.done(),ring,1+index,39+6*index,.082,.203)

def lifering(g,p,axis,r=.29):
    rot=axis.to_track_quat('Z','Y')
    def arc(a,r):
        return p+rot@V((cos(a)*r,sin(a)*r,0))
    g.ring(p,r,.064,'red',axis,26,7)
    for j in range(4):
        a=tau*j/4+.544
        g.tube([arc(a-.138+.092*i,r) for i in range(4)],.067,'cream',8)
        g.tube([arc(a+i*pi/12,r+.063+.046*sin(i*pi/6)) for i in range(7)],.009,'hemp',5)
        g.rod(arc(a,r),arc(a,r)-axis*.104,.019,'iron')
def rescue(b):
    g=Batch(b,'Rescue')
    for s in SIDES:
        p=b.top(-.658,s)+Y*s*.082+Z*.098
        lifering(g,p,Y*s,.251)
    lifering(g,V((b.C-b.U-.093,-b.W*.456,b.R-1.254)),-X,.254)
    g.done()

def steering(b):
    g=Batch(b,'Tiller')
    p=b.top(-1,1); p.y=0
    g.box((p.x-.06,0,-.13),(.176,.071,.81),'wood',bev=.009)
    g.rod((p.x-.091,0,-.3),p-X*.092+Z*.067,.032,'iron')
    for z in (.22,.59):
        g.rod((p.x-.09,0,z*p.z),(p.x+.127,0,z*p.z),.057,'brass')
    if b.sk:
        g.rod(p-X*.092+Z*.044,p+X*.92+Y*.2-Z*.046,.045,'wood',9,.027)
        for t in (-.66,-.084,.535):
            g.box((t*.5*b.L,0,b.F-.104),(.253,2*abs(b.hull(t).y)-.081,.057),'wood',bev=.009)
    else:
        ctr=V((b.C+b.U-.53,.13,b.R-.983))
        g.rod(ctr,ctr+.43*X,.038,'iron')
        g.ring(ctr,.213,.026,'grain',X)
        for i in range(6):
            g.rod(ctr,ctr+.27*(Y*cos(i*pi/3)+Z*sin(i*pi/3)),.012,'brass')
    g.done()

def hatches(b):
    g=Batch(b,'Hatches')
    d=1 if b.M>0 else -1
    for j in range(HATCHES[b.j]):
        x=b.L*(.313 if j==0 else -.337)*d
        w=b.B*(.373 if j==0 or d==1 else .338); l=b.L*.108
        g.box((x,0,b.D+.159),(l,w,.322),'iron',bev=.023)
        for i in range(6):
            g.box((x,(i-2.5)*w/6,b.D+.357),(l+.068,w/6-.006,.075),'grain' if i==2 else 'wood')
        for s in SIDES:
            g.box((x+s*l*.356,0,b.D+.399),(.074,w+.033,.014),'iron')
            g.ring(V((x,s*w*.416,b.D+.407)),.067,.012,'brass',Z,10,4)
    g.done()


def deck_load(b):
    """Above the gunwale, between the winch and the mast stays."""
    g=Batch(b,'Returning_gear')
    rng=random.Random(SEED+864*b.j)
    def stack(p,n):
        for i in range(n):
            a=rng.uniform(-.091,.104)
            p+=V((rng.uniform(-.02,.024),rng.uniform(-.01,.014),0))
            rot=Euler((0,0,a)).to_matrix()
            c=('wood','sand','pine','sage','pale','cream')[rng.randrange(6)]
            def cut(x,y,z,d,m):
                g.box(p+rot@V((x,y,z)),d,m,rot)
            cut(0,0,.016,(.591,.36,.032),'wood')
            for s in SIDES:
                for j in range(3):
                    cut(0,.187*s,.073+j*.076,(.629,.025,.065),c if j or i!=1 else 'wood')
                    cut(.299*s,0,.073+j*.076,(.026,.356,.067),'pine')
                cut(-.233,s*.203,.151,(.041,.018,.21),'tarnish')
                cut(.245,s*.203,.151,(.064,.02,.215),'grain')
                cut(-.124,s*.205,.196,(.111,.006,.09),'bone' if i!=2 else 'oilskin')
                for j in range(2):
                    cut(-.117,s*.209,.201-j*.023,(.084,.003,.011),'wood')
            p+=Z*.257
        return p
    def can(p,c):
        # Folded seam near the bung, rolled chimes and a dirty white identifying stripe.
        g.rod(p,p+.854*Z,.251,c,18)
        for j,t in enumerate((0,.231,.307,.558,.809)):
            a=p+t*Z
            g.rod(a,a+(.079 if j==2 else .032)*Z,.257 if j==2 else .264,'putty' if j==2 else 'iron',16)
        g.ring(p+Z*.852,.248,.012,'silver',Z,18,5)
        g.rod(p+Z*.85+X*.143,p+Z*.884+X*.143,.042,'brass')
        g.rod(p+Z*.85-X*.187,p+Z*.877-X*.187,.029,'iron')
        g.box(p+Y*.251+Z*.669,(.168,.013,.124),'sand')
        g.box(p+Y*.259+Z*.694,(.136,.005,.026),'pitch')
        g.box(p+Y*.26+Z*.66,(.078,.007,.016),'oxide')
        return p+.868*Z
    def bucket(p,c,a=0):
        rot=Euler((.027,-.045,a)).to_matrix()
        g.loft([[p+rot@V((r*cos(i*tau/16),r*sin(i*tau/16),h)) for i in range(16)]
                for r,h in ((.118,0),(.121,.033),(.149,.241),(.149,.267),(.141,.268),(.11,.011))],
                ['iron',c,c,'silver','wool'],True)
        g.ring(p+rot@V((0,0,.26)),.15,.01,'silver',Z,16,5)
        for s in SIDES:
            q=p+rot@V((.147*s,0,.229))
            g.rod(q-X*.017,q+.014*X,.023,'silver')
        g.tube([p+rot@V((.159*cos(t),.13*sin(t),.232-.118*sin(t))) for t in [pi*i/15 for i in range(16)]],.008,'iron')
        g.rod(p+rot@V((-.05,.13,.116)),p+rot@V((.05,.13,.116)),.017,'pine')
    def hose(p,d):
        # Faded green rubber wash hose tied to an eye, with nozzle and Jubilee clips.
        axis=Z.cross(d)
        g.rod(p-d*.153,p+d*.125,.021,'iron',7)
        pts=[]
        for i in range(101):
            a=i*tau/21
            pts.append(p+axis*(.204*cos(a)+.014*sin(2*a))+
                       Z*(-.262+.279*sin(a)+.012*sin(a*4+i*.1))+d*(.055+i*.00072+.021*sin(a*.49)))
        pts.extend([p+Z*.038+d*.119,p+axis*.172+d*.111,p+axis*.257+d*.104-.229*Z,
                    p+axis*.331+d*.136-.381*Z])
        g.tube(pts,.022,'jade',6)
        g.rod(pts[-1],pts[-1]-.084*Z,.031,'brass',8,.016)
        for j in range(2):g.rod(pts[-1]+Z*(.012+j*.024),pts[-1]+Z*(.023+j*.024),.026,'silver')
        g.tube([p-d*.04+Z*.018,p+d*.102+Z*.049,p+d*.151,p+d*.134-Z*.052,p-d*.071-Z*.042],.012,'hemp',6)
    def hook(p,q):
        up=(q-p).normalized()
        g.rod(p,q,.024,'pine',10,.018)
        for i in range(3):
            g.rod(q-(.108+.043*i)*up,q-(.137+.043*i)*up,.023,'carmine' if i!=1 else 'cream',7)
        g.rod(q-up*.099,q+up*.047,.025,'iron',8,.02)
        g.tube([q+up*.025,q+up*.099,q+up*.137+X*.029,q+up*.124+X*.084,q+up*.054+X*.103],.012,'silver')
        g.rod(q+up*.054+X*.103,q+X*.102,.012,'silver',7,.002)
    def tin(p):
        g.box(p+Z*.067,(.231,.174,.134),'sage',-.139,bev=.013)
        g.box(p+Z*.14,(.243,.18,.044),'iron',-.139,bev=.009)
        g.tube([p+Z*.153-X*.046,p+Z*.189-X*.044,p+Z*.191+X*.051,p+Z*.153+X*.059],.009,'silver')
        g.box(p+Z*.114+Y*.091,(.034,.012,.073),'brass')
    if b.hero:
        a=stack(V((2.31,1.155,b.D)),3)
        bucket(a+X*.134,'blue',.256)
        tin(a-X*.162)
        p=can(V((1.276,.794,b.D)),'oxide')
        # The winch box levers are behind the helmsman's wash hose.
        pipe=V((1.255,1.201,2.012))
        g.rod(pipe-Z*.983,pipe+Z*.039,.027,'iron')
        g.rod(pipe-Z*.211,pipe-Z*.113,.036,'brass')
        g.rod(pipe-.1*Z,pipe-.23*Z-.223*Y,.014,'iron')
        hose(pipe,Y)
        # Oars and a long gaff jammed into the lugs at the port side of the mast.
        hook(V((2.68,.539,b.D)),V((2.177,.407,3.138)))
        hook(V((2.607,.498,b.D)),V((2.313,.392,2.926)))
        g.rod((2.394,0,2.42),(2.394,.431,2.42),.017,'iron')
        g.tube([(2.418,.316,2.434),(2.221,.371,2.425),(2.274,.493,2.422),(2.447,.446,2.417),(2.418,.312,2.403)],.019,'rope')
        # Spare coil on the drum, one end spilling over the chime.
        g.tube([p+V((.171*cos(i*.387),.164*sin(i*.387),.019+.00199*i)) for i in range(62)]+[p+V((.257,-.083,.037)),p+V((.274,-.101,-.218))],.017,'rope',5)
        q=stack(V((4.183,-.133,b.D)),4)
        bucket(q+Y*.021,'cork',-.38)
        # Manilla on the after edge of the wheelhouse door.
        hook(V((-1.995,1.391,b.D)),V((-2.141,1.34,3.452)))
    else:
        a=stack(V((.373,-1.206,b.D)),3)
        bucket(a-X*.141,'carmine',.052)
        tin(a+.145*X)
        p=can(V((1.653,-1.032,b.D)),'slate')
        q=can(V((2.16,-.794,b.D)),'rust')
        # Enamel water can on the starboard drum.
        g.rod(p,p+.248*Z,.117,'sage',14,.109)
        g.rod(p+.241*Z,p+.277*Z,.111,'cream',12,.062)
        g.rod(p+.27*Z,p+.33*Z,.058,'iron',10)
        g.tube([p-.114*Y+Z*.18,p-.151*Y+Z*.198,p-.149*Y+Z*.324,p-.065*Y+.333*Z],.014,'cream')
        a=stack(V((.19,.731,b.D)),3)
        bucket(a,'wood')
        hook(V((.782,-1.291,b.D)),V((.825,-1.093,2.527)))
        hook(V((.869,-1.293,b.D)),V((.651,-1.086,2.379)))
        g.rod((.734,-1.355,1.48),(.753,-1.132,1.48),.021,'silver')
        g.rod((.735,-1.318,1.223),(.734,-1.351,1.515),.022,'iron')
        hose(V((b.C+.042,-b.W-.052,1.936)),-Y)
    g.done()

def winch(b):
    g=Batch(b,'Windlass')
    side=1 if b.M>0 else -1
    x=b.M-side*.063*b.L
    z=b.D+.564
    g.box((x,0,b.D+.121),(.615,1.31,.246),'iron',bev=.025)
    g.rod((x,-.956,z),(x,.956,z),.115,'silver',12)
    for s in SIDES:
        g.box((x,.544*s,z-.158),(.471,.093,.63),'oxide',bev=.016)
        for y in (.223,.467,.67,.85):
            g.rod((x,s*y,z),(x,s*(y+.051),z),.334 if y<.5 else .181,'rust',14)
        g.rod((x,.269*s,z),(x,.501*s,z),.228,'hemp',14)
        if b.j in (0,1):
            for i in range(7):g.ring(V((x,(.279+i*.027)*s,z)),.232,.014,'rope',Y,16,5)
        else:
            for i in range(4):g.ring(V((x,(.286+i*.061)*s,z)),.232,.019,'rope',Y,10,4)
        g.rod((x,.65*s,z),(x-.151,.71*s,z+.53),.019,'iron')
        g.ball((x-.151,.71*s,z+.53),(.041,.034,.044),'dark',7,4)
    g.rod((x,-.213,z),(x,.213,z),.308,'jade',12)
    g.done()

def boxes(b):
    g=Batch(b,'Boxes')
    for i in range(BOXES[b.j]):
        j,k=divmod(i,3)
        yaw=b.r.uniform(-.216,.216)
        x,y=STACK_BASES[b.j][j]
        centre=V((x+b.r.uniform(-.028,.028),y+b.r.uniform(-.024,.024),b.D-.001+.266*k))
        rot=Euler((0,0,yaw)).to_matrix()
        c=b.r.choice(('wood','cream','cork','pale','slate'))
        def cut(o,d,c):
            g.box(centre+rot@V(o),d,c,yaw)
        cut((0,0,.024),(.664,.441,.048),'wood')
        for s in SIDES:
            cut((s*.314,0,.15),(.037,.444,.233),c)
            for j in range(2):
                cut((0,s*.211,.093+.115*j),(.642,.024,.094),c)
            for a in SIDES:cut((a*.253,s*.224,.148),(.057,.014,.242),'grain')
    g.done()
def coil(g,p,r,hang=False):
    n=82 if g.b.near else 43
    q=g.b.r.random()
    pts=[]
    for i in range(n):
        t=i/(n-1)
        a=t*tau*4.32
        u=r*(.673+.3*t)
        if hang:pts.append(p+V((u*cos(a),.174*r*sin(a)+t*.072,1.47*u*sin(a))))
        else:pts.append(p+V((u*cos(a),1.24*u*sin(a)+.041*cos(3*a+q),.015+.079*t+.013*sin(1.62*a))))
    g.tube(pts,.023,'rope' if q>.39 else 'hemp',6)
def coils(b):
    g=Batch(b,'Cordage')
    for j in range(COILS[b.j]):
        if b.sk:p=V(((-1.721,-.181)[j],.043,b.F-.077))
        elif j==0:
            t=.466 if b.hero else .199 if b.j==5 else .346 if b.M>0 else -.356
            p=b.top(t,1)+V((0,.072,-.166 if b.hero else -.243))
            if b.hero:
                high=p+Z*.309
                g.rod(high-Z*.271-Y*.074,high+.026*Z-Y*.074,.023,'iron',9)
                g.rod(high-Z*.033-Y*.078,high-Z*.034+Y*.161,.021,'silver',10)
                g.rod(high-Z*.054+Y*.158,high+Z*.032+Y*.158,.018,'iron')
                for k in range(4):
                    q=p+Z*(.115+k*.022)+X*.13
                    g.ring(q,.069,.012,'twine',Z,14,5,.916)
                g.tube([p+V((.087,.047,.145)),p+V((.035,.106,.213)),p+V((-.047,.077,.268)),
                        p+V((-.153,.072,.014)),p+V((-.19,.079,-.157)),p+V((-.227,.107,-.287))],.014,'twine',7)
        elif j==1:
            p=V((b.C-b.U*.353,-b.W-.226,b.R-1.43))
            g.rod(p+Y*.194+Z*.221,p-Y*.047+Z*.221,.028,'brass')
            g.rod(p-Y*.047+Z*.221,p-Y*.047+Z*.319,.021,'iron')
        else:p=b.top(-.455,1)+V((0,.135,.01))
        coil(g,p,.162 if b.sk else .218,j==0 and not b.sk or j==1 and not b.sk or j==2)
    g.done()

def cork(g,p,u,r,c,high=False):
    # Drilled cork float, exposed end grain and a dark counterbore at both ends.
    n=12 if high else 8
    u=u.normalized()
    x=u.orthogonal().normalized()
    y=u.cross(x)
    section=[(-1.17,.233),(-1.14,.543),(-.892,.822),(.0,1),(.89,.829),(1.114,.551),(1.14,.224)]
    if not high:section=section[1:-1]
    g.loft([[p+u*h*r+r*rad*(cos(i*tau/n)*x+sin(i*tau/n)*y) for i in range(n)] for h,rad in section],
           ['grain',c,c,c,c,'grain'] if high else c,True)
    if high:g.rod(p-r*1.187*u,p+r*1.167*u,r*.271,'grain',7)

def slung(b):
    """A panel of net web drying over a temporary rack on the near rail."""
    if not b.hero:return
    r=random.Random(SEED+39)
    g=Batch(b,'Net_rack')
    l,rgt=.481,1.586
    A=V((l,1.656,1.862))
    B=V((rgt,1.547,2.126))
    for p in (A,B):
        g.tube([p-Z*.876-Y*.121,p-Z*.398,p+Z*.12],.033,'iron',8)
        g.rod(p-Z*.144,p+Z*.062,.042,'silver')
        g.rod(p+Z*.068,p+Z*.13,.044,'dark')
        g.ring(p,.047,.014,'brass',X,14,5)
        q=b.top(p.x*2/b.L)
        g.rod(q-Z*.041,p-Z*.385,.029,'iron')
        g.rod(q-Z*.034,q+Z*.063,.053,'rust')
    g.rod(A,B,.034,'wood')
    g.done()
    g=Batch(b,'Loose_web')
    m,n=19,19
    def shape(u,v):
        # Loose from the drying rack, turning over the cap rail.
        k=sin(pi*u)
        p=A.lerp(B,u)
        top=p.z-.127*k
        bottom=1.189-.313*k+.124*cos(11*u+.627)
        z=top*(1-v)+bottom*v+.016*sin(14*v+6*u)
        x=p.x+.092*sin(4*v+.39)*sin(12*u)*v+.269*v*(.6-u)
        c=b.hull(2*x/b.L,1,max(0,b.F-z),.086)
        y=c.y+.104*sin(v*pi)-.165*exp(-15*v)+.064*sin(24*u+3*v)+.038*cos(17*u-8*v)
        return V((x,y,z))
    for row in range(n):
        for i in range(m+1):
            if not (i+row)%2:
                p=shape(i/m,row/n)
                for s in SIDES:
                    if 0<=i+s<=m:
                        if row in (14,15,16) and i==5:continue
                        q=shape((i+s)/m,(row+1)/n)
                        g.rod(p,q,r.uniform(.0048,.0079),r.choice(('tar','jade','canvas','tar','jade','jade')),5)
                if row%2==0:
                    g.rod(p-.009*Y,p+.011*Y,.011,'dark',5)
    for i in (0,1,2,3):
        pts=[]
        for j in range(36):
            u=j/35
            pt=shape(u,i) if i<2 else shape(i-2,u)
            pts.append(pt)
        g.tube(pts,.014 if i!=1 else .011,'hemp' if i<2 else 'tar',6)
    for i in range(8):
        u=.039+.129*i
        p=shape(u,0)
        pt=A.lerp(B,u)
        g.tube([p,pt+Z*.048,pt-Z*.034,p+Z*.031],.012,'rope',6)
        if i!=4:cork(g,p,(shape(u+.021,0)-p).normalized(),r.uniform(.042,.066),('cork','cork','cream','red')[i%4],True)
    for i in range(8):
        u=r.uniform(.126,.871)
        a=shape(u,.003);z=shape(u,.61)
        offset=V((0,.071,0))
        g.tube([a,shape(u,.161)+offset,shape(u,.43)+offset,z+offset,shape(u+.046,.761)+offset,
                shape(u+.101,.611)+offset,shape(u+.081,.343)+offset,shape(u+.085,.103),shape(u+.083,.002)],.009,'tar' if i%2 else 'algae',5)
    for i in range(7):
        u=i/7+.064
        p=shape(u,1)
        g.rod(p-Z*.026,p+.029*Z,.023,'iron',7)
    for j in range(4):
        u=r.choice((.063,.34,.906))
        start=shape(u,.921)
        g.tube([start+V((.021*sin(i*.73+j),.037+.011*cos(i*.7),-.022*i)) for i in range(9+j)],.006,'tar',5)
    ob=g.done()
    ob.shape_key_add(name='Basis')
    k=ob.shape_key_add(name='Breathe')
    k.slider_min=-1.65; k.slider_max=1.65
    for v in k.data:
        pt=v.co
        a=min(1,max(0,(1.49-pt.z)/.61))
        v.co+=V((.058*a,.032*a,.025*a*sin(pt.x*6)))
    keys=ob.data.shape_keys
    keys.name=ob.name+'_motion'
    for f in range(-3,125,4):
        k.value=.61*sin(f*.137+2.41)+.37*sin(.068*f)+.561*gust(f-3)
        k.keyframe_insert('value',frame=f)
    keys.animation_data.action.name=ob.name+'_Gust'

def creel(b):
    # Wood laths over steam-bent lobster pot hoops, diamond mesh and a funnel entrance.
    if b.j not in (0,1):return
    g=Batch(b,'Willow_pot')
    hero=b.hero
    p=V((3.302,.046,b.D+.594)) if hero else V((2.748,-.005,b.D+.396))
    rot=Euler((.023,-.047,-.293 if hero else .25)).to_matrix()
    scale=1 if hero else .795
    def pt(x,y,z):return p+rot@V((x*scale,y*scale,z*scale))
    for s in SIDES:
        g.box(pt(.477*s,0,.04),(.065*scale,.933*scale,.087*scale),'grain',rot,.008)
        g.box(pt(0,.407*s,.069),(1.091*scale,.076*scale,.093*scale),'wood',rot,.012)
    for i in range(7):
        g.box(pt(0,(i-3)*.115,.022),(1.01*scale,.097*scale,.037*scale),'pine' if i==2 else 'grain',rot)
    def hoop(u,t):
        return pt(u,.412*cos(pi*t),.052+.588*sin(pi*t))
    for u in (-.47,-.269,.052,.286,.464):
        g.tube([hoop(u,i/18) for i in range(19)],.023*scale,'wood',7)
    U=13 if hero else 8
    N=25 if hero else 14
    for i in range(U):
        for j in range(N):
            a=hoop((i/U-.5)*.941,j/N)
            b1=hoop(((i+1)/U-.5)*.941,(j+1)/N)
            if (i+j)%2==0:
                g.rod(a,b1,.007,'tar',4)
            else:
                g.rod(hoop((i/U-.5)*.941,(j+1)/N),hoop(((i+1)/U-.5)*.941,j/N),.007,'algae',4)
    for i in range(10):
        t=.058+i*.094
        for j in range(4):
            g.rod(hoop(-.485+j*.244,t),hoop(-.24+j*.244,t),.014,'hemp' if i%3 else 'wood',6)
    for s in SIDES:
        v=rot@X
        g.ring(pt(.451*s,0,.343),.163*scale,.023,'rope',v,18,6)
        g.ring(pt(.167*s,0,.323),.117*scale,.017,'tar',v,16,5)
        for j in range(14):
            theta=j*tau/14
            a=pt(.451*s,.148*cos(theta),.343+.148*sin(theta))
            g.rod(a,pt(.167*s,.117*cos(theta),.323+.117*sin(theta)),.009,'hemp',5)
            g.rod(a,hoop(s*.467,min(1,j/7)) if j<=7 else pt(s*.46,.402*cos(theta),.066),.014,'grain',5)
    g.tube([pt(-.477,.421,.077),pt(-.434,.389,.4),pt(-.271,.212,.61),pt(.082,.044,.693),pt(.241,.223,.588),pt(.321,.402,.387),pt(.48,.403,.046)],.021,'rope',7)
    g.done()

def cover_net(g,o,rad,k):
    """Stretched seine diamonds following the top of a bundle."""
    high=g.b.sk
    def pt(a,v):
        u=pi*.5*v
        f=cos(u)
        return o+V((rad.x*f*cos(a),rad.y*f*sin(a),rad.z*sin(u)+.006*sin(6*a)*f))
    n=26 if high else 19
    for i in range(n):
        for s in SIDES:
            a=i*tau/n
            g.tube([pt(a+s*.151*j,j*.082) for j in range(12)],.006 if high else .007,'jade' if i%4 else 'hemp',4)
    g.tube([pt(tau*j/n,.021) for j in range(n+1)],.016,'hemp',5)

def netting(b):
    g=Batch(b,'Seine')
    r=random.Random(SEED+73*b.j)
    for j in range(NETS[b.j]):
        scale=1
        if b.sk:p=V((.709,.082,b.D+.058))
        elif j==1:
            x,y=AFTER_NET[b.j]
            p=V((x,y,b.D+.113));scale=.775
        elif b.j==1:
            p=V((1.826,.039,b.D+.109));scale=.719
        else:
            p=V(((.313 if b.M>0 else -.313)*b.L,0,b.D+.526))
            if not b.hero:scale=.873
        layers=3 if b.j==1 and j==0 else 4
        if b.hero and j==0:layers=1;p.z=b.D+.399
        for n in range(layers):
            o=p+scale*V((r.uniform(-.074,.074),r.uniform(-.081,.081),.082+.114*n))
            h=.127 if b.hero and j==0 else .234
            g.ball(o,(.48*scale,.394*scale,h*scale),'tar' if n%2 else 'algae',16 if b.sk else 12,8 if b.sk else 5)
            g.ring(o,.391*scale,.037*scale,'jade',Z,16,5,1.21)
        if b.sk or b.hero and j==0:cover_net(g,o,V((.496,.409,h+.014)),j)
        pts=[]
        for i in range(23):
            a=i*pi/11
            pos=o+scale*V((.443*cos(a),.372*sin(a),(.011 if b.hero else .112)+.053*sin(3*a)))
            pts.append(pos)
            if i%2==0 and i<22:cork(g,pos,V((-.431*sin(a),.363*cos(a),.225*cos(3*a))),r.uniform(.049,.071),'cork' if i%6 else 'cream',b.sk)
        g.tube(pts,.016,'hemp',5)
    g.done()

def weather(m,name):
    # All shaders use vessel coordinates so grain and wet patches move with the vessel.
    nt=m.node_tree; N=nt.nodes.new; L=nt.links.new
    bs=nt.nodes['Principled BSDF']
    basecol=tuple(bs.inputs['Base Color'].default_value)[:3]
    coat=tuple(min(.86,max(.018,a*.38)) for a in basecol)
    rough=bs.inputs['Roughness'].default_value
    def plug(x,i):
        if isinstance(x,(tuple,float,int)):i.default_value=x
        else:L(x,i)
    def mathnode(op,a,b):
        n=N('ShaderNodeMath');n.operation=op
        plug(a,n.inputs[0]);plug(b,n.inputs[1]);return n.outputs[0]
    def mix(f,a,b):
        n=N('ShaderNodeMixRGB')
        plug(f,n.inputs[0]);plug((*a,1.) if type(a)==tuple else a,n.inputs[1]);plug((*b,1.) if type(b)==tuple else b,n.inputs[2])
        return n.outputs[0]
    def remap(source,x1,x2,y1,y2):
        n=N('ShaderNodeMapRange')
        for i,k in enumerate((source,x1,x2,y1,y2)):plug(k,n.inputs[i])
        return n.outputs[0]
    tc=N('ShaderNodeTexCoord').outputs['Object']
    def noise(scale,detail,stretch=None):
        n=N('ShaderNodeTexNoise')
        coords=tc
        if stretch:
            mat=N('ShaderNodeVectorMath');mat.operation='MULTIPLY'
            L(tc,mat.inputs[0]);plug(stretch,mat.inputs[1])
            coords=mat.outputs[0]
        L(coords,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.645
        return n.outputs[0]
    wood=name in ('wood','grain','plank','pine')
    vertical=name in ('ochre','cork','cream','rope','hemp','silver','brass','iron','red')
    steel=name in ('iron','silver','brass')
    varnish=name in ('ochre','cream','bone','midnight','jade','oxide','slate','blue','plank','wood','pine','red')
    fibre=name in ('tar','canvas','rope','hemp','algae')
    if wood:stretch=(.105,.854,1.41)
    elif vertical:stretch=(1,1,.224)
    else:stretch=(.413,.885,1.26)
    bottom=name in ('midnight','plank','refit','slipway','putty','lime','oxide')
    if bottom:stretch=(.133,.794,1.67)
    coarse=noise(2.59,5)
    run=noise(15.5,4,stretch)
    pores=noise(91 if wood or fibre else 63,2,stretch)
    island=N('ShaderNodeNewGeometry').outputs['Random Per Island']
    def brightness(v):
        return tuple(min(.89,a*v) for a in basecol)
    tint=mix(remap(run,.237,.755,.04,.944),brightness(.434),brightness(1.32))
    tone=mix(remap(island,0,1,0,.35),tint,brightness(1.42))
    tone=mix(remap(coarse,.233,.717,.643,0),tone,coat)
    blend=mathnode('ADD',pores,mathnode('ADD',run,coarse))
    chips=remap(blend,1.081 if varnish else 1.035,1.162 if varnish else 1.122,1,0)
    if not fibre:
        substrate=(.176,.061,.021) if steel else (.296,.174,.081) if varnish else (.085,.053,.039)
        tone=mix(chips,tone,substrate)
    salt=remap(blend,1.739,2.12,0,.263 if not steel else .138)
    tone=mix(salt,tone,(.572,.501,.393) if wood else (.449,.444,.367))
    if bottom or name in ('ochre','bone','seal','primrose','carmine','oilskin','sand','enamel'):
        worn=noise(31,4,(.214,.65,2.76) if bottom else (1.61,1.3,.81))
        var=mathnode('ADD',mathnode('ADD',coarse,pores),mathnode('MULTIPLY',worn,1.36))
        if name in ('lime','putty'):
            # Brushy ragged edge where old top coat shows through lettering.
            chips=remap(var,1.52 if name=='lime' else 1.414,1.617 if name=='lime' else 1.49,1,0)
            primer=mix(remap(run,.29,.66,0,1),(.026,.056,.102),(.11,.191,.249))
            tone=mix(chips,tone,primer)
        else:
            chips=remap(var,1.297 if bottom else 1.261,1.371 if bottom else 1.327,1,0)
            tone=mix(chips,tone,(.396,.238,.107) if bottom else (.165,.078,.026))
        if bottom:
            salt2=remap(mathnode('ADD',run,worn),1.159,1.44,0,.4 if name!='lime' else .18)
            tone=mix(salt2,tone,(.592,.521,.408))
        pores=mathnode('ADD',pores,mathnode('MULTIPLY',worn,.85))
    relief=mathnode('SUBTRACT',mathnode('ADD',pores,run),chips)
    if name in ('rope','hemp','twine'):
        tex=N('ShaderNodeAttribute'); tex.attribute_name='FLEET_lay'
        phase=mathnode('MULTIPLY',tex.outputs['Fac'],tau)
        ridges=mathnode('COSINE',phase,0.)
        lay=remap(ridges,-1.,.18,.66,.0)
        tone=mix(lay,tone,brightness(.156))
        relief=mathnode('SUBTRACT',relief,mathnode('MULTIPLY',lay,1.48))
    L(tone,bs.inputs['Base Color'])
    damp=remap(mathnode('ADD',coarse,run),.713,1.327,max(.093,rough-.25),min(.792,rough+.217))
    L(mathnode('ADD',damp,mathnode('MULTIPLY',chips,.179)),bs.inputs['Roughness'])
    bump=N('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.386 if not steel else .261
    bump.inputs['Distance'].default_value=.009 if wood else .0093 if bottom else .0053 if not fibre else .011
    L(relief,bump.inputs['Height'])
    L(bump.outputs[0],bs.inputs['Normal'])
    if varnish or bottom:
        bs.inputs['Coat Weight'].default_value=.256
        bs.inputs['Coat Roughness'].default_value=.247
        L(bump.outputs[0],bs.inputs['Coat Normal'])
    # Arrange generated nodes in a readable upstream graph.
    depths={}
    def visit(node,depth):
        if depths.get(node,-1)>=depth:return
        depths[node]=depth
        for s in node.inputs:
            for l in s.links:visit(l.from_node,depth+1)
    visit(nt.nodes['Material Output'],0)
    y={}
    for k,d in depths.items():
        k.location=(510-d*264,y.get(d,0))
        y[d]=k.location.y-(341 if k.type!='BSDF_PRINCIPLED' else 977)

# Hand-painted block letters. Each stroke follows the sheer and turn at the bow.
STROKES={
    'L':'090060', 'K':'0009 0369 2460', 'B':'00095968655404 5463615000',
    'F':'000969 0454', 'W':'0910345069', 'R':'00095968655404 2460',
    'O':'011050616859190801', 'P':'00095968655404','D':'00094967624000',
    '0':'011050616859190801', '1':'183930 1050', '2':'0719596865030060',
    '3':'095968665424 5463615000', '4':'5059 592263',
    '6':'6959190801105061635404', '7':'096920',
    '8':'105061635414030110 145465675919070514', '9':'10506168591908061464'
}

def numbers(b):
    g=Batch(b,'District')
    letters=REG[b.j]
    height=.398 if b.hero else min(.374,b.F*.271)
    pitch=height*.768
    total=pitch*len(letters)
    for s in SIDES:
        for j,ch in enumerate(letters):
            if ch==' ':continue
            origin=pitch*(j+.5)-total*.5
            for stroke in STROKES[ch].split():
                path=[V((float(u)*.094,float(v)*.097)) for u,v in zip(stroke[::2],stroke[1::2])]
                for a,c in zip(path,path[1:]):
                    if (c-a).length<.002:continue
                    along=(c-a).normalized()
                    ortho=V((-along.y,along.x))*.066
                    def loc(v):
                        shift=origin+height*(v.x-.279)
                        t=(.705 if b.hero else .683)-s*shift*2/b.L
                        dz=.474*b.sheer(t)-height*(v.y-.44)
                        return b.hull(t,s,dz,.007)
                    n=4 if b.near else 2
                    for i in range(n):
                        q=a.lerp(c,i/n)-.041*along*(i==0)
                        r=a.lerp(c,(i+1)/n)+.041*along*(i==n-1)
                        g.quad([loc(q-ortho),loc(r-ortho),loc(r+ortho),loc(q+ortho)],'lime' if b.hero else 'bone')
    g.done()

def fouling(b):
    g=Batch(b,'Tide_mark')
    rnd=random.Random(SEED+439*b.j)
    for s in SIDES:
        n=274 if b.hero and s==1 else 90 if b.hero else 67
        slime=b.hero and s==1 or b.j==1 and s==-1
        edge=[(.131 if slime else .079)+.023*sin(i*.19)+.014*cos(i*.55)+rnd.uniform(-.024,.024) for i in range(n+1)]
        for i in range(n):
            u,v=-1+2*i/n,-1+2*(i+1)/n
            def pt(t,z,off):
                return b.hull(t,s,b.sheer(t)-z,off)
            g.quad([pt(u,edge[i],.009),pt(v,edge[i+1],.009),pt(v,-.03,.009),pt(u,-.03,.009)],'algae')
            if slime:
                def sea(t,h):return pt(t,h,.013)
                g.quad([sea(u,edge[i]),sea(v,edge[i+1]),sea(v,edge[i+1]-.026-.021*sin(i*.83)),
                       sea(u,edge[i]-.026-.021*sin((i-1)*.83))],'pickle' if i%7 else 'hemp')
            if slime or b.sk or i%3==0:
                for j in range(2 if b.hero and s==1 else 1):
                    t=rnd.uniform(u,v)
                    p=pt(t,rnd.uniform(.064,.177) if slime else rnd.uniform(.017,.116),.014)
                    r=rnd.uniform(.005,.019)
                    g.rod(p-Y*.01*s,p+Y*r*s,r,rnd.choice(('hemp','iron','pickle','algae','grain','shell' if slime else 'algae')),5,r*.526)
    g.done()

def oxide_wash():
    """Thin broken iron stain for the wet side of the bulwark."""
    for j,c in enumerate(((.527,.15,.036),(.048,.031,.02),(.666,.341,.093))):
        name='wash'+str(j)
        m=bpy.data.materials.new(PREFIX+name)
        mats[name]=m
        m.use_nodes=True
        nt=m.node_tree
        N,L=nt.nodes.new,nt.links.new
        b=nt.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value=(*c,1)
        b.inputs['Roughness'].default_value=.469
        coords=N('ShaderNodeTexCoord')
        mult=N('ShaderNodeVectorMath');mult.operation='MULTIPLY'
        L(coords.outputs['Object'],mult.inputs[0])
        mult.inputs[1].default_value=(1,1,.21)
        n=N('ShaderNodeTexNoise')
        L(mult.outputs[0],n.inputs[0])
        n.inputs['Scale'].default_value=59.
        n.inputs['Detail'].default_value=3.7
        n.inputs['Roughness'].default_value=.691
        fade=N('ShaderNodeMapRange')
        L(n.outputs['Fac'],fade.inputs[0])
        for i,k in enumerate((.326,.693,.042,.696 if j==0 else .622)):
            fade.inputs[i+1].default_value=k
        mix=N('ShaderNodeMixShader')
        L(fade.outputs[0],mix.inputs[0]); L(N('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1]); L(b.outputs[0],mix.inputs[2])
        L(mix.outputs[0],nt.nodes['Material Output'].inputs[0])


def scupper_water(b,p,n):
    """Continuous runnel and intermittent spray. All trajectory samples baked as shapes."""
    frames=range(-2,125,2)
    def profile(f):
        x,e=tide(b,f)
        q=e.to_matrix().transposed()
        def fall(age):
            dt=age/24
            t=f-age
            offset,ang=tide(b,t)
            rot=ang.to_matrix()
            v=.534+.138*sin(.173*t)+.12*sin(.512*t)+.126*gust(t)
            # Inherit horizontal velocity of the outlet as it moves with the ship.
            a,ar=tide(b,t+.1)
            speed=(a+ar.to_matrix()@p-offset-rot@p)*240.
            start=offset+rot@p
            return q@(start-x+dt*(rot@(n*v+X*(.074*sin(t*.59)))+speed)-Z*(4.905*dt*dt))
        g=Batch(b,'Drain')
        rows=[]
        for i in range(30):
            age=i*.442
            t=f-age
            pt=fall(age)
            r=(.014+.007*sin(t*.16)+.0042*cos(t*.67))*(1+.31*sin(t*1.139))/(1.+age*.126)
            r*=max(.098,1.-max(0,age-3)*.142*(.69+.46*sin(t*.84)))
            rows.append([pt+r*(X*(1.37*cos(a))+(-Y*sin(.16*age)+Z*cos(.16*age))*sin(a)) for a in [tau*j/7 for j in range(7)]])
        g.loft(rows,'water',True)
        # Short beads down the edge of the stream. Keep the sequence topology stable through cuts.
        for i in range(23):
            age=i*.524+.39
            t=f-age
            pt=fall(age)+X*(.006+.0034*age)*sin(1.21*t)+Y*.018*sin(.628*t)
            rad=.0058+.0028*cos(1.38*t)
            g.ball(pt,(rad,rad,rad*(1.22+.18*age)),'water',5,3)
        return g
    ob=profile(frames[0]).done()
    morph(ob,frames,lambda f:profile(f).v)

def traces(b):
    g=Batch(b,'Scuppers')
    patch=Batch(b,'Staining')
    r=random.Random(SEED+301*b.j)
    for s in SIDES:
        def pt(t,h,o=.009):return b.hull(t,s,h*b.sheer(t),o)
        def drip(t,a,width,depth,offset,col):
            t+=r.uniform(-.002,.002)
            station=r.uniform(-.003,.002)
            sections=[]
            for i in range(11):
                u=i/10
                x=t+station*u+r.uniform(-.0009,.0009)
                y=a+u*depth
                if i and int(y*10)!=int((a+(i-1)*depth/10)*10):
                    station+=r.uniform(-.003,.003)
                w=width*r.uniform(.45,1.31)*(1-u)**.57
                sections.append((pt(x-w,y,offset),pt(x+w,y,offset)))
            for a0,a1 in zip(sections,sections[1:]):
                patch.quad([*a0,*reversed(a1)],col)
        for i,t in enumerate((-.781,-.296,.019,.481)):
            t+=r.uniform(-.026,.023)
            a=r.uniform(.316,.378) if not b.sk else .46
            p=pt(t,a,.009)
            right=(pt(t-.004*s,a)-pt(t+.004*s,a)).normalized()
            upwards=(pt(t,a-.033)-pt(t,a+.033)).normalized()
            normal=right.cross(upwards).normalized()
            right=upwards.cross(normal)
            size=.68 if b.sk else r.uniform(.83,1.11)
            rx=(.128 if i%3==0 else .098)*size
            ry=.049*size
            def flange(rad,extrusion):
                return [p+right*(sign*(rx-ry)+cos(ang)*rad*ry)+upwards*(sin(ang)*rad*ry)+normal*extrusion
                    for sign in SIDES for ang in [k*pi/6+(pi/2 if sign==-1 else -pi/2) for k in range(7)]]
            g.loft([flange(1.33,-.016),flange(1.33,.009),flange(1.217,.021),flange(.955,.024),flange(.87,.015),flange(.87,.004)],
                   ['grain','rust','iron','iron','dark'],False,False)
            g.quad(flange(.916,.006),'pitch')
            if b.hero and s==1 and i==1:
                scupper_water(b,p+normal*.022-upwards*.032,normal)
            if b.hero and s==1:
                for k in (-1,0,1):
                    q=p+right*k*.041+normal*.021
                    g.rod(q-upwards*.044,q+upwards*.044,.007,'iron',6)
                for k in SIDES:
                    q=p+upwards*ry*1.121*k+normal*.026
                    g.rod(q,q+normal*.011,.009,'silver',7)
            for sign in SIDES:
                stud=p+right*(rx+.003)*sign+normal*.022
                g.rod(stud,stud+normal*.008,.011,'brass',6)
            if b.hero and s==1 or b.j==1 and s==-1:
                # Secondary bloom and narrow irregular tails, each with a source at the rim.
                for sign in SIDES:
                    q=t+sign*rx*1.86/b.L
                    stain=r.uniform(.42,1.23)
                    drip(q,a-.019,.081/b.L,.24*stain,.006,'wash0')
                    drip(q,a+.025,.034/b.L,.318*stain,.009,'wash2')
                    drip(q+.004,a+.035,.013/b.L,.337*stain,.0094,'wash0')
            # Rust starts just above the slot, spreads behind its rim and bleeds at bolt heads.
            drip(t,a-.034,.271/b.L,r.uniform(.102,.16),.0052,'wash1')
            for j in range(2 if not b.hero else 4):
                k=t+(-1)**j*(rx*2/b.L)*(1 if j<2 else r.uniform(.26,.75))
                depth=r.uniform(.075,.329)
                drip(k,a+.004,.079/b.L,depth*.77,.006+j*.00036,'wash0')
                drip(k,a+.02,.018/b.L,depth,.0084+j*.00032,'wash'+str(r.randint(0,2)))
        # Flaked paint follows the plank seams. Polish of bare timber on rubbing strips.
        n=204 if b.hero and s==1 else 80 if b.sk else 29
        for i in range(n):
            t=r.uniform(-.915,.914)
            if i%5==0:
                h=r.uniform(-.011,.022); o=.056; w=.021
            elif i%3==0:
                h=r.uniform(.133,.162);o=.049;w=.023
            else:
                h=r.choice((.212,.383,.501,.595,.685,.715,.813,.854))+r.uniform(-.019,.019)
                o=.012 if .782<h<.846 else .008;w=.0145
            length=r.uniform(.04,.392)*2/b.L
            if t+length>.99:continue
            col=r.choice(('wood','grain','hemp','dark','plank','teak','midnight'))
            last=None
            for k in range(7):
                a=t+length*k/6
                y=w*r.uniform(.22,1)*sin(k*pi/6)
                now=(pt(a,h-y*r.random(),o),pt(a,h+y,o))
                if k:g.quad([*last,*reversed(now)],col)
                last=now
        if b.near:
            # Fastenings of the strakes, copper heads and blackened bungs.
            for j in range(38 if b.hero else 21):
                t=-.953+j*(.051 if b.hero else .091)+r.uniform(-.002,.002)
                for h in (.006,.149,.222 if j%3!=0 else .548):
                    o=.049 if h<.18 else .006
                    p=pt(t,h,o)
                    g.rod(p-s*Y*.012,p+s*Y*.012,.012,'iron' if j%4 else 'brass',6)
                if j%4==0:
                    drip(t,.177,.056/b.L,r.uniform(.064,.217),.0052,'wash0')
            if b.hero and s==1:
                for t in (-.216,-.111,.319,.434,.525,.562,.822,.876,.912,.924):
                    drip(t,.17,.072/b.L,r.uniform(.113,.325),.011,'wash0')
                    drip(t+.002,.16,.025/b.L,r.uniform(.18,.366),.012,'wash2')
                    for k in range(4):
                        drip(t+r.uniform(-.017,.017),.179,.064/b.L,r.uniform(.123,.457),.0047+.00069*k,'wash1')
    g.done()
    patch.done().visible_shadow=False

def stem(b):
    g=Batch(b,'Cutwater')
    # A sacrificial shoe, rounded stem, bronze banding and towing eye.
    q=b.top(1);q.y=0
    p=b.hull(1,1,q.z);p.y=0
    d=(q-p).normalized()
    w=.137 if not b.sk else .104
    g.rod(p-Z*.053,q+d*.096,w*.71,'grain',12,w*.619)
    g.rod(p+X*.061,q+X*.063+Z*.083,.041,'iron',9)
    g.rod(q+Z*.066,q+Z*.115,w*.673,'iron',12,w*.623)
    for i,v in enumerate((.26,.58,.871,.992)):
        a=p.lerp(q,v)
        g.rod(a-d*.031,a+d*.021,w*.768,('rust','iron','brass','dark')[i],12)
        for s in SIDES:
            g.rod(a+Y*s*w*.71,a+Y*s*w*.826,.019,'iron',6)
    if not b.sk:
        a=p.lerp(q,.735)
        g.rod(a,a+X*.171,.051,'iron')
        g.ring(a+X*.171,.083,.023,'silver',Y,18,7)
        g.rod(a+X*.171-Y*.069,a+X*.171+Y*.069,.021,'silver')
    g.done()

def tarps(b):
    # Tied folds cover one of the after hatches on the two larger vessels.
    if b.j not in (0,3):return
    g=Batch(b,'Oilcloth')
    p=V(((-.337 if b.hero else .337)*b.L,0,b.D+.396))
    n=34
    def row(j):
        row=[]
        for i in range(n):
            a=i*tau/n
            k=(.583,.674,.641,.52,.334,.106)[j]+.027*cos(11*a-1.48*j)+.031*sin(7*a+.49*j)
            row.append(p+V((cos(a)*k*.821,.945*sin(a)*k,.114*j+.046*sin(6*a+.34*j)+.034*sin(a*3))))
        return row
    g.loft([row(j) for j in range(6)],'canvas',True)
    for a in (-.43,.12,.741):
        g.tube([row(j)[round(n*a)%n] for j in range(6)]+[row(j)[round(n*(a+.5))%n] for j in reversed(range(6))],.023,'hemp',6)
    g.done()

def skiff(b):
    """Fitted breasthook and bent timbers of the tender in the S1 near corner."""
    g=Batch(b,'Breasthook')
    r=random.Random(SEED+422)
    # Ash ribs bent over the strakes. Riveted through the laminated gunwale.
    for s in SIDES:
        for t in (-.82,-.674,-.531,-.397,-.246,-.102,.081,.214,.378,.517,.642,.746,.841,.903):
            h=b.sheer(t)
            g.loft([[b.hull(t+a,s,k*h,o) for a,o in ((-.014,-.052),(.014,-.052),(.014,-.095),(-.014,-.095))] for k in (.031,.275,.52,.845)],'wood')
            p=b.hull(t,s,.011,-.031)
            g.rod(p,p+Z*.043,.014,'brass',9)
            g.rod(p+Z*.043,p+Z*.046,.009,'iron',6)
            for h in (.068,.213,.319):
                p=b.hull(t,s,h,-.094)
                g.rod(p,p-Y*s*.008,.012,'brass',7)
        for i in range(5):
            # Inside of the glued-up sheer, dark plugs and narrow caulking seams.
            pts=[b.hull(t,s,.096+.091*i,-.059) for t in [-.949+j*1.899/35 for j in range(36)]]
            g.tube(pts,.0068,'grain',5)
        pts=[b.hull(t,s,-.026,-.104) for t in [-.946+j*1.886/32 for j in range(33)]]
        g.tube(pts,.009,'pine',6)
        for j in range(15):
            a=r.uniform(.574,.889)
            p=b.hull(a,s,-.027,r.uniform(-.109,.023))
            q=b.hull(a+r.uniform(.009,.067),s,-.027,p.y*s-b.hull(a,s,-.027).y*s)
            g.tube([p,p.lerp(q,.45)+Y*s*.006,q],r.uniform(.0014,.004),'grain' if j%3 else 'pine',5)
    for k in range(4):
        # Knees fitted directly into the narrowing bow rather than a rectangular seat.
        def bridge(t):
            p=b.hull(t,1,.099,-.067)
            return [(p.x,s*p.y,p.z+dz) for s,dz in [(-1,-.054),(1,-.054),(1,0),(-1,0)]]
        g.loft([bridge(.739+.046*k),bridge(.783+.046*k)],'wood' if k!=1 else 'pine')
        for s in SIDES:
            p=b.hull(.76+.046*k,s,.103,-.123)
            g.rod(p,p+Z*.011,.012,'iron',8)
    # Painter post and iron pin. Rough turns pulled hard around the bitt.
    p=V((2.128,0,.583))
    g.box(p-Z*.081,(.111,.111,.46),'grain',.031,bev=.012)
    g.box(p+Z*.159,(.122,.122,.055),'iron',.031,bev=.009)
    g.rod(p-Y*.162+Z*.079,p+Y*.162+Z*.079,.021,'brass',12)
    g.rod(p-Y*.166+Z*.079,p-Y*.174+Z*.079,.015,'dark',9)
    loop=[]
    for i in range(90):
        a=i*tau/22
        loop.append(p+V((.083*cos(a),.083*sin(a),-.092+.001805*i)))
    g.tube(loop,.021,'twine',8)
    g.tube([loop[0],p-X*.113-Z*.121,p-X*.421-Z*.186,p-X*.519-Z*.138,p-X*.595-Y*.162-Z*.062],.019,'twine',8)
    # A bight of wet line and a fiddle block, dropped on the foredeck.
    o=V((1.78,-.086,.466))
    for j in range(4):
        theta=r.uniform(-.398,.36)
        rotation=Euler((0,.115,theta)).to_matrix()
        g.tube([o+rotation@V(((.163+.023*j)*cos(i*pi/17),.143*sin(i*pi/17),.033*j+.013*sin(i*pi/8)))
                for i in range(36)],.018,'rope' if j==2 else 'twine',8)
    snatch_block(g,V((1.821,-.245,.579)))
    # Old pot marker with iron thimble, grubby bands and an obligatory knot.
    basepoint=V((1.288,-.299,.584))
    rot=Euler((-.49,-.364,.2)).to_matrix()
    ring_sizes=[(-.213,.033),(-.186,.091),(-.135,.16),(-.074,.193),(-.02,.207),(.041,.204),(.078,.198),(.119,.183),(.158,.15),(.222,.097),(.26,.054),(.272,.043)]
    g.loft([[basepoint+rot@V((cos(i*pi/14)*r,sin(i*pi/14)*r,z)) for i in range(28)] for z,r in ring_sizes],
           ['oxide']*3+['red']*3+['cream','red','red','midnight','midnight'],True)
    p=basepoint+rot@Z*.274
    g.ring(p,.049,.022,'midnight',rot@X,18,8,1.34)
    g.ring(p,.029,.009,'silver',rot@X,18,6,1.35)
    g.tube([p+rot@X*.071,p,p-rot@X*.046,p+rot@Z*.081,p+rot@(X*.048+Z*.029),p+rot@X*.05,
           p+V((.091,.037,-.156)),o-X*.179+Z*.049],.012,'hemp',7)
    # Spare oar and leather, stowed starboard.
    a=V((1.51,-.46,.504)); q=V((-.98,-.58,.486))
    g.rod(a,q,.031,'pine',12,.041)
    g.rod(a,a-X*.157,.038,'wood',12)
    g.rod(a.lerp(q,.14),a.lerp(q,.315),.037,'grain',12)
    for i in range(7):
        v=.149+.011*i
        g.rod(a.lerp(q,v),a.lerp(q,v+.004),.039,'hemp',12)
    g.box(q-X*.345,(.736,.167,.043),'pine',-.013,bev=.019)
    g.done()

def nameplate(b,g):
    # Raised ship's name carved through the varnish. Lettering faces port.
    p=V((b.C+.551,b.W+.058,b.R-1.448))
    g.box(p,(.891,.038,.232),'grain',bev=.017)
    g.box(p+Y*.018,(.861,.021,.202),'brass',bev=.011)
    g.box(p+Y*.026,(.842,.017,.181),'midnight',bev=.009)
    for s in SIDES:
        for d in SIDES:
            q=p+Y*.035+X*.397*s+Z*.067*d
            g.rod(q,q+Y*.007,.011,'brass',6)
    title=bpy.data.curves.new(PREFIX+'Lettering','FONT')
    title.body='MORVEN';title.size=.161;title.space_character=1.066
    title.align_x='CENTER'; title.align_y='CENTER'
    title.extrude=.0023;title.bevel_depth=.0012;title.bevel_resolution=0
    title.resolution_u=3
    title.materials.append(mats['cream'])
    ob=link(b.tag+'Carved_name',title,b.root)
    ob.rotation_euler=(pi*.5,0,pi)
    ob.location=p+Y*.036

def locker(b):
    if not b.hero:return
    g=Batch(b,'Bridge_fittings')
    x,l,w,z=b.C,b.U,b.W,b.R
    nameplate(b,g)
    # Cork lifebelt hangs against a pair of padded brackets. Tarred throwing line.
    p=V((x-.286,w+.255,z-1.462))
    lifering(g,p,Y,.26)
    for s in SIDES:
        q=p+s*.178*X-Z*.223
        g.tube([q-Y*.223+Z*.341,q-Y*.125+Z*.271,q-Y*.106-Z*.037,q-Y*.072-Z*.056,q+Y*.069-Z*.056,q+Y*.097+Z*.009],.018,'silver',7)
        g.rod(q-Y*.128+Z*.189,q-Y*.211+Z*.19,.024,'iron')
    for i in range(3):
        a=p+X*.233+Y*(.029+i*.011)
        g.tube([a+V((.083*cos(t),.027*cos(t*3),.129*sin(t)-.153)) for t in [j*tau/18+i*.148 for j in range(20)]],.009,'hemp',6)
    # Handrail screws, two vent grilles, dark threshold strip and a weathered electric conduit.
    sill=z-.998
    for j in range(17):
        a=x+l*((2*j+1)/17-1)
        for h in (sill-.093,1.626):
            q=V((a,w+.021,h))
            g.rod(q,q+Y*.007,.008,'grain',7)
    for a in (x+.79,x+.413):
        p=V((a,w+.044,z-1.663))
        g.box(p,(.291,.042,.121),'iron',bev=.009)
        for i in range(3):
            g.box(p+Z*(.034*(i-1))+Y*.027,(.261,.023,.014),'brass',Euler((.412,0,0)).to_matrix())
    # A downcomer patched with white tape and two clips.
    a=V((x+l+.035,w+.115,z-.072))
    g.tube([a+Y*.071,a-Z*.086,a-Z*.994,a-X*.068-Z*1.12,a-X*.068-Z*1.737],.021,'iron',8)
    for h in (.269,.34,.377,.823,1.279):
        p=a-Z*h-X*(.068 if h>1 else 0)
        g.rod(p,p-Z*.034,.031,'cream' if h in (.34,.377) else 'brass',9)
    # Recessed door hinges, key escutcheon, polished grab bar and its fixing plates.
    p=V((x-l*.51,w+.17,z-1.047))
    for j in range(2):
        q=p+Z*.161-Z*.543*j
        g.box(q,(.083,.033,.117),'brass',bev=.009)
        g.rod(q,q+Y*.108,.019,'silver')
        for s in SIDES:g.rod(q+Z*.039*s,q+Z*.039*s+Y*.026,.008,'dark',5)
    g.rod(p+Z*.161+Y*.108,p-Z*.382+Y*.108,.021,'silver',9)
    p=V((x-l+.25,w+.159,z-1.064))
    g.rod(p,p+Y*.02,.034,'brass',10)
    g.rod(p+Y*.015,p+Y*.024,.011,'pitch',6)
    for i in range(3):
        a=V((x-l+.086+i*.065,w+.169,1.849))
        g.rod(a,a+Y*.018,.012,'brass',6)
    # Half-open portlight upper latch, side wiper and a spool of black cable under the eave.
    p=V((x+l*.75,w+.126,z-.162))
    g.box(p,(.189,.082,.103),'dark',bev=.016)
    g.rod(p,p+Y*.068,.027,'silver',10)
    a=p+Y*.06; q=a+X*.132-Z*.462
    g.rod(a,q,.011,'iron',7)
    g.rod(q-X*.108+Z*.238,q+X*.106-Z*.247,.016,'rubber',8)
    g.rod(q-Y*.013-X*.102+Z*.229,q-Y*.013+X*.123-Z*.25,.007,'silver',6)
    for t in (-.006,.024):
        start=V((x+l+.16,w+.081,z-.079+t))
        g.tube([start+V((-u*1.529,-.006,.012-.068*sin(u*pi)+.014*sin(7.55*u))) for u in [j/18 for j in range(19)]],.009,'rubber',6)
    # Chipped timber at the sill, marks running down from the fittings.
    rnd=random.Random(SEED)
    for j in range(48):
        q=V((rnd.uniform(x-l*.396,x+l-.084),w+.026,sill-rnd.uniform(.098,.607)))
        h=rnd.uniform(.018,.116)
        u=X*rnd.uniform(.003,.011)
        g.quad([q-u,q-Z*h-u*.31,q+u*.39-Z*.016,q+u*.41+Z*.013],rnd.choice(('wood','cork','grain')))
    g.done()

def bridge_roof(b):
    if b.j not in (0,1,3,4):return
    g=Batch(b,'Radio')
    x,l,w,z=b.C,b.U,b.W,b.R
    # Caged compressed-air horn, two tones in unequal flared trumpets.
    if b.hero:
        for i in range(2):
            p=V((x+l*.779,w*(.081-.299*i),z+.321))
            g.rod(p-Z*.214,p,.054,'iron',9)
            g.rod(p-X*.114,p+X*.101,.071,'brass',10,.044)
            mouth=p+X*(.442+.067*i)
            g.rod(p+X*.096,mouth-X*.115,.043,'cream',12,.081)
            g.rod(mouth-X*.121,mouth,.081,'brass',16,.147)
            g.ring(mouth,.143,.012,'cream',X,22,6)
            g.rod(mouth,mouth+X*.007,.133,'dark',16)
            g.tube([p-X*.112,p-X*.169-Z*.021,p-X*.26-Z*.139,p-X*.421-Z*.161],.012,'rubber',6)
    # Ship's direction finder. Port-dominant view of the two crossed loops.
    if b.j in (0,4):
        p=V((x-.117*l,.443*w,z+.158))
        g.box(p,(.314,.293,.101),'iron',bev=.013)
        g.rod(p,p+.424*Z,.049,'cream',12)
        for k in range(3):
            g.rod(p+Z*(.19+.068*k),p+Z*(.228+.068*k),.061,'dark',10)
        p+=Z*.679
        for axis in (V((.23,1,0)),V((1,-.23,0))):
            g.ring(p,.297,.016,'iron',axis,35,7)
            g.ring(p,.274,.007,'silver',axis,35,5)
            off=axis.cross(Z).normalized()
            g.rod(p-.279*off,p+.279*off,.008,'iron')
        g.rod(p-Z*.313,p+Z*.299,.014,'dark')
        g.rod(p+Z*.277,p+Z*.327,.036,'brass')
        if b.hero:
            g.tube([p+Y*.025-Z*.411,p+Y*.114-Z*.459,p+Y*.16-Z*.598,p+Y*.214-Z*.676,p+Y*.318-Z*.744],.009,'rubber')
            for t in (.173,.285):
                g.rod(p-Z*t,p-Z*(t+.028),.033,'brass',8)
            g.rod(p-Y*.028+Z*.318,p+Y*.026+Z*.319,.014,'iron',6)
    if b.j in (1,3):
        p=V((x+.463,0,z+.116))
        g.box(p,(.427,.347,.164),'slate',bev=.022)
        g.rod(p,p+Z*.518,.106,'iron',12,.081)
        g.rod(p+Z*.483,p+Z*.643,.148,'cream',14)
        ar=Batch(b,'Radar')
        ar.box((0,0,0),(.149,1.581,.139),'cream',bev=.033)
        ar.box((.063,0,0),(.029,1.52,.101),'pale',bev=.011)
        ar.box((0,0,-.076),(.227,.294,.139),'iron',bev=.019)
        ob=ar.done()
        ob.location=p+Z*.734
        for f in (0,121):
            ob.rotation_euler.z=.144+b.j+tau*f/(66 if b.j==3 else 72)
            ob.keyframe_insert('rotation_euler',index=2,frame=f)
        for k in ob.animation_data.action.fcurves[0].keyframe_points:k.interpolation='LINEAR'
    # Low life-raft drum strapped to a cradle on the after roof.
    if b.hero or b.j==1:
        a=V((x-l*.783,.237,z+.396))
        for s in SIDES:
            p=a+s*Y*.381-Z*.229
            g.box(p,(.524,.071,.112),'wood',bev=.013)
            g.rod(p-X*.24-Z*.047,p-X*.24+Z*.103,.022,'iron')
            g.rod(p+X*.24-Z*.047,p+X*.24+Z*.103,.022,'iron')
        shape=((-1,.151),(-.956,.204),(-.836,.249),(-.718,.254),(.718,.254),(.836,.249),(.956,.204),(1,.15))
        g.loft([[a+Y*y*.663+X*(r*cos(tau*i/20))-Z*(r*sin(tau*i/20)) for i in range(20)] for y,r in shape],'cream',True)
        for s in SIDES:
            g.rod(a+s*Y*.341,a+s*Y*.399,.261,'dark',20)
            g.rod(a+s*Y*.357,a+s*Y*.379,.262,'canvas',20)
            g.rod(a+s*Y*.521,a+s*Y*.568,.252,'red',20)
        g.rod(a+Y*.663,a+Y*.675,.082,'silver',14)
        g.rod(a+Y*.676,a+Y*.682,.059,'cork',14)
        if b.hero:
            for k in range(8):
                p=a+Y*.664+.116*(X*cos(k*pi*.25)+Z*sin(k*pi*.25))
                g.rod(p,p+Y*.013,.009,'iron')
            p=a+Y*.574
            g.tube([p-X*.193+Z*.163,p-X*.259+Z*.051,p-X*.261-Z*.088,p-X*.215-Z*.183,p-X*.144-Z*.237],.014,'rope',6)
            g.box(p-X*.241-Z*.096,(.072,.084,.091),'rust',bev=.01)
    g.done()

def dim_bridge(b):
    """A second skipper's wheelhouse, chiefly seen beyond the tap in S2.
    Glow is from the small rear lights and frost on the panes, no lamps added.
    """
    if b.j!=1:return
    g=Batch(b,'Skipper')
    x,l,w,z=b.C,b.U,b.W,b.R; sill=z-.855
    # Recessed amber transom, patterned curtains and a louver panel.
    for j in range(4):
        y=w*(j-1.5)*.44
        g.box((x-l+.103,y,z-.498),(.023,.388,.678),'dim' if j in (1,3) else 'glass' if j==0 else 'warm')
        g.box((x-l+.131,y+.191,z-.498),(.053,.029,.677),'wood')
        if j==0:
            for i in range(9):
                g.box((x-l+.14,y,sill+i*.064+.041),(.072,.373,.028),'wood',Euler((0,-.431,0)).to_matrix())
    p=V((x-.364,-w+.342,z-.167))
    g.rod(p-X*.539,p+X*.496,.016,'brass')
    for j in range(9):
        q=p+.282*X+.049*j*X
        g.tube([q,q+V((.146,.053*sin(j*3),-.282)),q+V((.139,.051*cos(j*1.5),-.619))],.041,'blue' if j%4 else 'cream',6)
    p=V((x+.337,.023,z-.231))
    g.rod(p,p+Z*.226,.013,'iron')
    g.rod(p,p+Z*.084,.192,'dark',13,.076)
    g.ball(p-Z*.059,(.068,.068,.081),'warm',11,7)
    g.box((x+.816,-.481,sill+.068),(.31,.468,.15),'iron',bev=.011)
    g.rod((x+.822,-.507,sill+.128),(x+.8,-.51,sill+.37),.071,'dark',9)
    g.rod((x+.838,-.51,sill+.423),(x+.929,-.51,sill+.423),.113,'brass',16)
    g.rod((x+.926,-.51,sill+.423),(x+.932,-.51,sill+.423),.089,'cream',16)
    g.rod((x+.933,-.511,sill+.427),(x+.934,-.462,sill+.493),.008,'dark')
    for y in (-.2,.07):
        g.rod((x+l-.192,y,sill),(x+l-.303,y+.041,sill+.311),.016,'brass')
        g.ball((x+l-.303,y+.041,sill+.311),(.038,.044,.039),'dark',7,5)
    # Divided front panes with brass catches and wipe arcs, lifted blind on one.
    for j in (-1,0,1):
        a=V((x+l+.075,w*2*j/3,z-.134))
        f=.164 if j==-1 else .112 if not j else .131
        g.box(a-Z*f,(.028,2*w/3-.069,.026),'cream',bev=.005)
        g.box(a-Z*f+X*.02,(.024,.096,.036),'brass')
        if j==-1:
            for k in range(3):
                g.box(a-Z*(.061+.031*k),(.03,.488,.025),'grain')
    # Dangling pulley cord, brass oil gauge and a teapot in the little warm window.
    a=V((x+l-.115,.456,sill+.039))
    g.box(a-Z*.043,(.217,.766,.07),'grain')
    g.ball(a+Z*.079,(.086,.093,.105),'jade')
    g.rod(a+Z*.165,a+Z*.192,.074,'iron',12,.03)
    g.rod(a+Z*.192,a+Z*.213,.024,'dark')
    g.tube([a+.071*Y+Z*.076,a+.13*Y+Z*.108,a+.151*Y+Z*.168,a+.177*Y+Z*.171],.022,'iron')
    g.ring(a-Y*.089+Z*.111,.061,.014,'iron',X,12,5)
    a=V((x+l-.12,-.2,z-.135))
    g.tube([a,a-.371*Z,a-.387*Z+Y*.021,a-.367*Z+Y*.043,a+.047*Y],.009,'rope')
    g.ball(a-.392*Z+Y*.024,(.022,.023,.042),'grain',8,5)
    a=V((x+.913,-.5,sill+.424))
    g.ring(a+X*.026,.103,.011,'iron',X,18,5)
    for i in range(9):
        d=Z*cos((i-4)*.471)+Y*sin((i-4)*.471)
        g.rod(a+.074*d+X*.029,a+.093*d+X*.029,.007,'pitch',5)
    # Stall-side bridge wing and hood supported by sloping knees.
    for s in SIDES:
        q=V((x+l+.099,s*w,z-.137))
        g.rod(q-Z*.334-X*.073,q+X*.189+Z*.041,.022,'iron',7)
        g.box(q+X*.044,(.317,.074,.067),'wood')
        g.box(q-Z*.358-X*.025,(.07,.066,.77),'grain')
    p=V((x+l+.089,0,z-.134))
    g.box(p+X*.061,(.431,2*w+.211,.059),'oxide',bev=.012)
    g.box(p+X*.279,(.028,2*w+.205,.066),'wood')
    g.box(p+X*.298,(.026,2*w+.203,.022),'silver')
    p=V((x+l+.244,-.381,sill-.352))
    lifering(g,p,X,.235)
    for s in SIDES:
        q=p+Y*.166*s-Z*.153
        g.tube([q-X*.246,q+X*.074-Z*.058,q+X*.091+Z*.052],.019,'iron',6)
    for i in range(4):
        p=V((x+l+.019,.467,sill-.221-.061*i))
        g.box(p,(.092,.484,.033),'grain',Euler((0,.46,0)).to_matrix())
    # Handgrabs and exposed horn switch conduit.
    for s in SIDES:
        p=V((x+l+.112,w*.865*s,z-.214))
        g.tube([p-X*.068,p,p-Z*.976,p-Z*1.265+.173*Y,p-Z*1.624+.173*Y],.017,'silver',7)
        for h in (.194,.741,.944):
            q=p-Z*h
            g.rod(q,q-X*.131,.023,'iron')
    g.done()

def glazing_details(b):
    if b.j not in (0,1):return
    # Runoff accumulating at the dirty rubber channels, tiny residual droplets
    # and collected salt. Kept just outside the pane.
    g=Batch(b,'Pane_stains')
    rnd=random.Random(SEED+236*b.j)
    z=b.R
    if b.hero:
        n=Y;u=X; h=.864; w=2*b.U/4
        centres=[V((b.C+(i-1.5)*w,b.W+.057,z-.134-h*.5)) for i in range(4)]
    else:
        n=X;u=Y; h=.721;w=2*b.W/3
        centres=[V((b.C+b.U+.061,(i-1)*w,z-.134-h*.5)) for i in range(3)]
    for i,p in enumerate(centres):
        hh=h*.5-.072
        hw=w*.5-.109
        if i==0 and b.hero:hh-=.09;p+=Z*.09
        for j in range(13 if b.hero else 9):
            a=rnd.uniform(-hw,hw)
            if i==3 and b.hero and abs(a)<.127:continue
            q=p+u*a+Z*(hh-.004)
            length=rnd.uniform(.062,.543)
            if j%3: length*=.44
            q=q-Z*rnd.uniform(0,hh*.32)
            g.quad([q-u*.004,q-Z*length-u*.002,q-Z*length+u*.002,q+u*.006],'haze')
            for k in range(3):
                pos=q-Z*length*rnd.random()+u*rnd.uniform(-.013,.013)+n*.002
                g.rod(pos,pos+n*.002,rnd.uniform(.0018,.0054),'mist',5)
        # Evaporated spray, salt caught in the lower seals and capillary streaks.
        for j in range(59 if b.hero else 31):
            t=rnd.uniform(-hw,hw)
            a=p+u*t-Z*(hh+rnd.uniform(-.021,.009))+n*.003
            h=(rnd.random()**2*.103+.017)*(.62+.4*(abs(t)/hw)**3)
            w0=rnd.uniform(.002,.014)
            d=rnd.uniform(-.01,.01)
            g.quad([a-u*w0,a+u*w0,a+u*(d+w0*.4)+Z*h,a+u*d+Z*h*1.03],('scum','haze','scum','mist')[j%4])
        for j in range(12):
            q=p+Z*(rnd.choice((-1,1))*hh*rnd.uniform(.76,.99))+u*rnd.uniform(-hw,hw)
            g.rod(q,q+n*.003,rnd.uniform(.002,.008),'mist',6)
    g.done().visible_shadow=False

def haze_materials():
    for name,f in [('haze',.159),('mist',.281),('scum',.196)]:
        m=bpy.data.materials.new(PREFIX+name)
        mats[name]=m;m.use_nodes=True
        nt=m.node_tree; N=nt.nodes.new;L=nt.links.new
        p=nt.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value=(.121,.158,.143,1) if name!='scum' else (.62,.562,.484,1)
        p.inputs['Roughness'].default_value=.106
        p.inputs['Metallic'].default_value=.216
        mix=N('ShaderNodeMixShader')
        mix.inputs[0].default_value=f
        L(N('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
        L(p.outputs[0],mix.inputs[2])
        L(mix.outputs[0],nt.nodes['Material Output'].inputs[0])

def masthead(b,foot,p,d,h,cross):
    if not b.hero:return
    g=Batch(b,'Mast_truck')
    # Conduit and split bands up a scarfed mast, plus shackles and halyard cleats.
    conduit=[foot+d*u+Y*(.127-u*.01)+X*.049 for u in (.136,1.612,3.41,4.98,5.51,6.317,6.697)]
    g.tube(conduit,.013,'rubber',7)
    for i,u in enumerate((.527,1.204,1.886,2.514,3.78,4.37,4.436,4.91,5.53,5.835,6.201,6.435)):
        o=foot+d*u
        radius=.128-u*.0093
        g.rod(o-d*.02,o+d*.026,radius,'silver' if i%4 else 'rust',12)
        g.box(o+Y*radius,(.147,.034,.045),'iron')
        for s in SIDES:
            q=o+Y*radius+X*.054*s
            g.rod(q,q+Y*.031,.014,'brass',6)
    for s in SIDES:
        t=foot+d*1.511+X*s*.117
        g.rod(t,t+X*s*.061,.037,'iron')
        g.rod(t+X*s*.059-Z*.187,t+X*s*.059+Z*.201,.022,'silver')
    # Shielded anchor light with service loop and two insulators.
    for i in range(4):
        q=p+.059*(X*sin(i*pi*.5)+Y*cos(i*pi*.5))
        g.rod(q+Z*.043,q+Z*.193,.008,'iron',6)
    g.ring(p+Z*.186,.063,.011,'brass',Z,14,5)
    g.rod(p+Z*.192,p+Z*.241,.057,'dark',10,.026)
    g.tube([p+Y*.061,p+Y*.162-Z*.04,p+Y*.141-Z*.227,p+Y*.067-Z*.283],.009,'rubber',5)
    for s in SIDES:
        o=h+s*cross
        g.rod(o-d*.053,o-d*.142,.022,'iron')
        g.ring(o-d*.083,.049,.013,'brass',Y,14,6)
        g.ring(o-Z*.166,.087,.011,'iron',Y,19,5)
        g.rod(o-Y*.104-Z*.168,o+Y*.108-Z*.168,.017,'silver')
        for k in range(5):
            q=o-Y*s*(.12+.018*k)
            g.rod(q,q-Y*s*.014,.067,'hemp',10)
    # Small pulpit lamp units on the yard. The off-duty reflectors catch the sky.
    for s in SIDES:
        p0=h+s*cross*.491
        q=p0-Z*.187
        direction=(X*s*.394+Y*.773-Z*.793).normalized()
        g.tube([p0-Y*.108,p0-Y*.108-Z*.213,p0+Y*.073-Z*.216,p0+Y*.081],.013,'iron',6)
        g.rod(q-direction*.096,q+.113*direction,.098,'dark',12,.145)
        g.rod(q+direction*.093,q+direction*.144,.153,'iron',14)
        g.rod(q+direction*.139,q+direction*.147,.125,'glass',14)
        g.rod(q+direction*.146,q+direction*.15,.083,'silver',12)
        g.tube([q-direction*.087,p0-Y*.088-Z*.066,p0-Z*.019,h-Z*.081],.01,'rubber')
    # Stay turnbuckles, barrels and eye pins.
    for t in (.163,.307,.589):
        q=b.top(t)
        a=p-d*.143 if t!=.307 else h+cross-Z*.186
        axis=(a-q).normalized()
        g.rod(q,q+Z*.091,.049,'iron')
        g.ring(q+Z*.087,.053,.017,'rust',X,12,6)
        o=q+axis*.192
        for i in (-1,1):g.rod(o+X*.028*i,o+axis*.242+X*.028*i,.012,'silver',6)
        for f in (0,.191):
            g.rod(o+axis*f,o+axis*(f+.058),.037,'iron',8)
        g.rod(o+axis*.24,o+axis*.384,.019,'silver')
    g.done()

def hook(b,tip):
    """Swing on the short upper purchase. Everything here pivots on the shackle."""
    if b.j not in (0,1,3):return
    g=Batch(b,'Running_block')
    p=V((0,0,0));dist=.738 if b.hero else .546
    for s in SIDES:
        q=p+s*X*.046
        g.rod(q,q-Z*dist,.014,'hemp' if s==1 else 'iron')
        g.rod(q-Z*(dist-.069),q-Z*(dist-.01),.023,'dark')
    p+=-Z*dist
    g.rod(p-Y*.104,p+Y*.104,.068,'iron',10)
    for s in SIDES:
        g.rod(p+Y*s*.074,p+Y*s*.104,.087,'rust',14)
        g.rod(p+Y*s*.103,p+Y*s*.111,.033,'brass')
    g.rod(p-Z*.031,p-Z*.174,.031,'silver')
    g.rod(p-Z*.131,p-Z*.17,.052,'iron',10)
    g.ring(p-Z*.2,.047,.015,'iron',Y,14,5)
    g.tube([p-Z*.216,p-Z*.233-X*.035,p-Z*.27-X*.042,p-Z*.338-X*.042,p-Z*.372-X*.009,p-Z*.378+X*.068,p-Z*.333+X*.104,p-Z*.299+X*.093],.023,'silver',8)
    g.rod(p-Z*.287-X*.017,p-Z*.327+X*.102,.008,'brass')
    ob=g.done();ob.location=tip
    for f in range(-3,126,3):
        phase=f*.142+2.17*b.j
        ob.rotation_euler=(.077*sin(phase+.83)-tide(b,f-4)[1].x,.139*sin(phase)+.065*cos(phase*1.716)+.142*gust(f-3),.44*cos(phase*.56))
        ob.keyframe_insert('rotation_euler',frame=f)

def snatch_block(g,p):
    # Stropped wooden block lying at the foot of the bitt. Open throat for the painter.
    axis=V((-.49,.786,-.249)).normalized()
    u=axis.cross(Z).normalized()
    v=u.cross(axis).normalized()
    def two(t,d=0,r=.087):
        return p+u*cos(t)*r+v*sin(t)*r*1.22+axis*d
    g.rod(p-axis*.041,p+axis*.041,.077,'brass',22)
    for s in SIDES:
        for gap in (.018,.026):
            g.rod(p+axis*gap*s,p+axis*(gap+.008)*s,.084,'grain',20)
        g.loft([[two(j*pi/12,d*s,r) for j in range(24)] for d,r in ((.037,.082),(.047,.093),(.074,.09),(.084,.078))][::s],'wood',True)
        g.rod(p+axis*.077*s,p+axis*.086*s,.038,'brass',14)
        g.rod(p+axis*.086*s,p+axis*.093*s,.024,'iron',6)
        g.rod(p+axis*.093*s,p+axis*.098*s,.014,'silver',9)
        for k in (.541,2.479,3.956,5.56):
            a=two(k,.082*s,.061)
            g.rod(a,a+axis*s*.008,.008,'brass',7)
    # Forged horseshoe strap and swivel ring.
    g.tube([p+axis*(.076*cos(t))+v*(.121*sin(t)) for t in [j*pi/17 for j in range(18)]],.013,'iron',8)
    g.rod(p+v*.105,p+v*.139,.021,'iron',10)
    g.ring(p+v*.16,.038,.01,'silver',axis,20,7)
    o=p+v*.176
    g.ring(o+v*.015,.034,.009,'iron',u,18,6,1.332)
    q=p+axis*.035
    g.tube([p-u*.084-Z*.041,p-u*.081,p-u*.058+Z*.046,p+Z*.077,p+u*.057+Z*.047,
            p+u*.087,p+u*.09-Z*.061,p+u*.04-Z*.117],.016,'hemp',8)

def spray(b):
    # Rain still sitting in the join between cap and inwale. Wet old copper fastenings.
    r=random.Random(SEED+47)
    g=Batch(b,'Wet_ash')
    for s in SIDES:
        for j in range(28):
            t=r.uniform(.486,.89)
            p=b.hull(t,s,-.027,r.uniform(-.118,.034))
            k=r.uniform(.002,.008)
            g.ball(p,(k,k*r.uniform(.79,1.41),k*r.uniform(.43,.86)),'water',7,4)
        for j in range(11):
            t=.515+.036*j
            p=b.hull(t,s,-.027,r.uniform(-.085,-.046))
            g.rod(p-Z*.004,p+Z*.003,.011,'grain',11)
            g.rod(p+Z*.002,p+Z*.0045,.007,'brass',10)
            g.box(p+Z*.0045,(.013,.002,.001),'dark',r.random()*pi)
        for j in range(4):
            t=.506+.1085*j
            p=b.hull(t,s,-.027,-.097)
            a=p+Z*.056
            g.rod(a,a+Y*s*.092,.016,'brass',8)
            g.rod(a+Y*s*.082,a+Y*s*.095,.02,'iron',8)
            g.rod(a+Y*s*.094,a+Y*s*.103,.011,'silver',6)
    # Whipped outer eye, frayed end and short taper of a used length of twine.
    p=V((2.128,0,.583))
    tail=[p-X*.075+Z*.042,p-X*.164+Z*.066-Y*.048,p-X*.23-Z*.015-Y*.052,p-X*.227-Z*.061+Y*.016]
    g.tube(tail,.018,'twine',7)
    for i in range(7):
        a=tail[0].lerp(tail[1],i/11)
        g.rod(a,a-X*.009-Y*.005+Z*.002,.021,'rope',8)
    q=tail[-1]
    for j in range(12):
        g.tube([q,q+V((r.uniform(-.04,.005),.021,-.006)),q+V((r.uniform(-.048,.004),r.uniform(.027,.064),-.029))],.0022,'hemp' if j%3 else 'rope',4)
    # A length of black wrack caught on a pot and a torn scrap of line.
    p=V((1.318,-.318,.584))
    for i in range(3):
        a=p+V((.012,.03*i,.203))
        g.tube([a+V((.014*j,.015*cos(j*1.43+i),-.00085*j*j)) for j in range(19)],.004,'algae' if i else 'tar',5)
    g.done()

def far_bridge(b):
    if b.j not in (3,4,5,6):return
    # Look through salt glazing at slatted roller blinds, a table lamp,
    # shelving, folding chart boards and different wheel shelters.
    g=Batch(b,'Distant_bridge')
    r=random.Random(SEED+228*b.j)
    x,l,w,z=b.C,b.U,b.W,b.R; ht=GLASS_HEIGHT[b.j]
    sill=z-.134-ht
    for s in SIDES:
        if s==1:
            for i in range(3):
                p=V((x+l-.243,w*(i-1)*.624,sill))
                g.box(p+Z*.062,(.396,.463,.124),'iron')
                if i==2:
                    g.rod(p,p+Z*.462,.077,'wood')
                    g.ball(p+Z*.458,(.106,.106,.067),'dark',8,4)
            continue
        for i in range(4):
            a=x-l+.178
            p=V((a,(i-1.5)*w*.437,sill+.494*ht))
            g.box(p,(.032,w*.404,.914*ht),('dim','glass','warm','dim')[i] if b.j!=6 else 'glass')
            if i in (0,3):
                for k in range(4):
                    g.box(p+X*.046+Z*(.36-.078*k)*ht,(.036,w*.414,.028),'grain')
    # Small housing-specific silhouette details.
    if b.j==3:
        for sign in SIDES:
            p=V((x,sign*(w+.103),z-.136))
            g.box(p,(2*l+.334,.167,.093),'jade',bev=.017)
            g.rod(p+l*X+Z*.134,p+l*X-Z*.893,.038,'iron')
            for k in range(6):
                q=p-X*(.47*l)+Z*(-.034-.064*k)
                g.box(q,(.601,.094,.043),'iron')
            q=V((x+.197,w*sign+.085,sill+.096))
            g.rod(q-X*.763,q+X*.924,.026,'silver')
            g.rod(q+Z*.32-X*.752,q-Z*.156-X*.752,.026,'silver')
        # Accordion of charts and a jacket on a cabin hook.
        for j in range(8):
            g.box((x+l*.571,-w+.194,sill+j*.031),(.431,.186,.031),'cream' if j%2 else 'wood',r.uniform(-.32,.23))
        p=V((x-.469,-w+.324,z-.164))
        g.rod(p-X*.297,p+X*.391,.018,'brass')
        for j in range(10):
            q=p+X*.024*j
            g.tube([q,q+V((-.194,.031*sin(j*4),-.314)),q+V((-.15-.133*cos(j*.49),.061*sin(j*1.7),-.927))],.06,'canvas' if j%4 else 'rope',6)
    if b.j==4:
        # Elm lobster boat with a rear opening under the timber visor.
        p=V((x-l-.22,0,z-.111))
        g.box(p,(.363,2*w+.234,.089),'grain',bev=.023)
        for s in SIDES:
            q=p+Y*s*(w-.073)
            g.rod(q,q-Z*.726+X*.181,.036,'wood')
            a=q-Z*.753
            g.rod(a,a-Y*s*.634,.024,'iron')
        g.box((x-l-.104,0,z-1.084),(.031,.487,1.76),'grain')
        g.box((x-l-.129,0,z-.624),(.027,.394,.595),'dim')
        for j in range(4):
            g.box((x-l-.156,0,z-.416-j*.17),(.029,.416,.02),'wood')
        g.rod((x-l-.166,-.188,z-1.073),(x-l-.166,-.188,z-1.372),.024,'brass')
    if b.j==6:
        p=V((x+.54,0,z+.174))
        g.box(p,(.642,w*1.36,.259),'iron',bev=.034)
        for t in (-.63,-.34,0,.34,.63):
            q=p+Y*t*w
            g.rod(q+X*.323+Z*.079,q+X*.323-Z*.088,.019,'rust')
        for s in SIDES:
            g.box((x-l*.57,s*(w+.095),z-.452),(.716,.065,.842),'wood')
            g.rod((x+l,s*(w+.125),z-.211),(x-l,s*(w+.125),z-.211),.026,'silver')
    # Rig shadows on the rear panes provide depth without extra scene lights.
    for j in range(3):
        q=V((x+r.uniform(-.52,.49)*l,w*.83,sill))
        g.rod(q,q+Z*ht,.028,'wood')
    g.done()

def far_pane(b,i):
    return {3:('pane3','pane1','pane0','pane3'),
            4:('glass','pane0','pane3'),5:('pane0','glass','pane1'),
            6:('glass','glass','pane3','pane0')}[b.j][i]

def chain(g,curve,n,r):
    # Alternating galvanised links. The long axes follow the chain, not world vertical.
    last=None
    for i in range(n):
        u=(i+.5)/n
        p=curve(u)
        d=(curve(u+.01)-curve(u-.01)).normalized()
        side=(Y.cross(d)).normalized() if last is None else d.cross(last.cross(d)).normalized()
        last=side
        v=side if i%2==0 else side.cross(d).normalized()
        c='iron' if i%4 else 'rust'
        g.tube([p+d*cos(tau*j/12)*r*2.657+v*sin(tau*j/12)*r*1.634 for j in range(13)],r*.492,c,5)

def anchor(b):
    if b.j not in (0,1):return
    g=Batch(b,'Kedge')
    s=1 if b.hero else -1
    t=.904 if b.hero else .915
    q=b.hull(t,s,.251,.084)
    r=(b.hull(t-.017,s,.25)-b.hull(t+.017,s,.25)).normalized()
    n=(Z.cross(r)*-s).normalized()
    # Forelock pin, hawse collar and partly housed stockless anchor.
    g.rod(q-n*.107,q+n*.044,.135,'iron',18)
    g.rod(q+n*.039,q+n*.053,.109,'pitch',18)
    g.ring(q+n*.058,.126,.021,'rust',n,23,6)
    p=q+n*.145
    g.rod(q,p,.024,'dark')
    g.ring(p,.056,.019,'silver',n,16,6,1.27)
    foot=p-Z*.491+r*.047
    d=(p-foot).normalized()
    g.rod(p-Z*.042,foot,.035,'iron',8,.047)
    g.rod(foot-r*.19,foot+r*.19,.049,'iron')
    g.rod(foot-r*.21,foot+r*.21,.022,'silver')
    g.rod(foot-d*.066,foot+d*.057,.074,'rust')
    for a in SIDES:
        heel=foot+r*a*.128
        g.rod(heel,heel+d*.223+r*.063*a-n*.084,.046,'iron',7,.019)
        tip=heel+d*.303+r*.078*a-n*.119
        basept=heel+d*.138+r*.051*a-n*.058
        v=r*.076
        g.loft([[basept+v+n*t,tip+n*t,basept-v+n*t] for t in (-.013,.013)],'iron')
        g.rod(heel-n*.071,heel+n*.063,.027,'silver')
    ring=b.top(.891,s)+Z*.069
    def curve(u):
        return p.lerp(ring,u)+n*.091*sin(u*pi)-Z*.117*sin(pi*u)
    chain(g,curve,10,.012)
    g.rod(ring-Z*.066,ring+Z*.09,.033,'iron')
    g.rod(ring-Z*.008,ring+Z*.014,.071,'rust',12)
    # Bitter end tied off; no chain running into the basin.
    g.tube([foot+r*.157,foot+r*.161+n*.062,foot+r*.111+n*.054,q+r*.183+n*.144,ring+n*.087,ring-n*.061],.014,'hemp',6)
    g.done()

def watchbell(b):
    if not b.hero:return
    g=Batch(b,'Watch_bell')
    wall=V((b.C+b.U+.063,b.W-.121,b.R-.146))
    end=wall+X*.742-Z*.199
    g.box(wall-Z*.111,(.051,.14,.321),'iron',bev=.014)
    g.tube([wall,wall+X*.294,end+Z*.103,end],.023,'iron',8)
    g.tube([wall-Z*.234,wall+X*.171-Z*.095,end-Z*.016],.016,'iron')
    g.rod(wall+X*.064,wall+X*.282,.029,'brass')
    g.rod(wall+X*.228,wall+X*.228-Z*.106,.013,'dark')
    q=end-Z*.104
    g.rod(end-Z*.026,q,.019,'brass',9)
    g.ring(q+Z*.029,.049,.012,'brass',Y,18,6)
    g.done()
    g=Batch(b,'Bronze_bell')
    # Turned metal bell with raised fillets and a rolled lip.
    section=((0,.026),(-.026,.086),(-.046,.098),(-.062,.096),(-.096,.102),(-.186,.132),
             (-.229,.171),(-.238,.185),(-.259,.186),(-.268,.171),(-.252,.154),(-.13,.101),(-.058,.072))
    g.loft([[q+V((r*cos(i*tau/24),r*sin(i*tau/24),z)) for i in range(24)] for z,r in section][::-1],'brass',True)
    for z,r,c in ((-.06,.094,'iron'),(-.187,.132,'brass'),(-.195,.139,'brass'),(-.247,.184,'brass')):
        g.ring(q+Z*z,r,.006,c,Z,24,5)
    suspension(b,q,[g.done()],1.26,27,.064,'Shackle')
    g=Batch(b,'Bell_pull')
    g.rod((0,0,-.051),(0,0,-.347),.013,'iron')
    g.ball((0,0,-.296),(.036,.036,.051),'dark',10,7)
    g.tube([(0,0,-.326),(.021,0,-.342),(.015,0,-.411),(-.021,0,-.47),(-.025,0,-.361),(0,0,-.331)],.014,'rope',7)
    for i in range(3):
        g.ring(V((-.01,0,-.459-.014*i)),.017,.011,'hemp',Z,10,5)
    for t in range(7):
        a=t*tau/7
        g.rod((-.01,0,-.475),(-.01+.031*cos(a),.031*sin(a),-.549-.006*t),.007,'rope',5)
    pull=g.done()
    pull.location=q
    for f in range(-3,126,4):
        pull.rotation_euler=(.047*cos(f*.14),.098*sin(f*.177)+.104*gust(f-5),.37*cos(f*.091))
        pull.keyframe_insert('rotation_euler',frame=f)


def chafe(b):
    g=Batch(b,'Groundings')
    r=random.Random(SEED+1122)
    def loc(t,h,o=.01):
        return b.hull(t,1,h*b.sheer(t),o)
    # Foot graduations on an old imperial draught scale in the bow. An odd one is rubbed off.
    for j in range(13):
        t=.926+.002*j
        h=1-(.142+.0508*j)/b.sheer(t)
        if j==5:continue
        w=.017 if not j%3 else .023
        g.quad([loc(t-w,h-.004,.014),loc(t,h-.004,.014),loc(t,h+.005,.014),loc(t-w,h+.005,.014)],
               'plimsoll' if j%3==0 else 'sand')
    # A dented zinc doubler with coach bolts where the anchor flukes used to bite.
    for a in range(6):
        t=.843+a*.017
        g.quad([loc(t,.178,.019),loc(t+.017,.178,.019),loc(t+.017,.3,.019),loc(t,.3,.019)],'tarnish' if a!=1 else 'iron')
        for h in (.19,.286):
            p=loc(t+.005,h,.021)
            g.rod(p,p+Y*.017,.015,'silver' if a!=3 else 'rust',7)
    # Rough-edged patches flake to wood and undercoat along seams, not uniform random dashes.
    for t,h,breadth in ((.946,.454,.034),(.774,.296,.054),(.871,.629,.047),(.492,.796,.098),
             (.813,.768,.062),(.159,.594,.087),(.353,.263,.069),(-.217,.557,.029),(-.142,.681,.045),
             (-.242,.117,.041),(.481,.013,.06),(.319,.018,.054),(.76,.144,.087),(.881,.002,.031)):
        y=.059 if h<.04 else .052 if h<.17 else .014
        for i in range(r.randint(6,12)):
            u0=t+breadth*r.uniform(-.64,.016)
            v=h+r.uniform(-.029,.035)
            pts=[]
            w=breadth*r.uniform(.15,.91)
            k=r.uniform(.003,.009)
            c=r.choice(('sienna','dark','midnight','wood','teak','grain','hemp'))
            for j in range(6):
                u=u0+w*j/5
                v+=r.uniform(-.002,.002)
                dy=min(j+1,2,6-j)*k*.47
                pts.append((loc(u,v-dy,y+.00021*i),loc(u,v+dy*r.uniform(.31,1.5),y+.00021*i)))
            for a,q in zip(pts,pts[1:]):
                g.quad([*a,*reversed(q)],c)
    # Barnacles collect on a few rough spots just above the lowest coats.
    for t0 in (-.266,-.119,.12,.216,.481,.494,.748,.769,.821,.834):
        for i in range(11):
            t=t0+r.uniform(-.023,.023)
            h=1-(.14+.031*sin(4*i)+r.uniform(-.034,.056))/b.sheer(t)
            p=loc(t,h,.014)
            d=V((.48*t,.882,-.216))
            rad=r.uniform(.007,.021)
            g.rod(p-d*.009,p+d*rad,rad,r.choice(('shell','hemp','shell','algae','grain')),6,rad*.623)
            if i%3==1:g.rod(p+d*rad,p+d*(rad+.004),rad*.415,'pitch',5)
    g.done()

def plank_ends(b):
    """Short repair lengths, pegged scarfs and rivets through the lower rubbing strip."""
    if not (b.hero or b.sk or b.j==1):return
    g=Batch(b,'Scarfs')
    r=random.Random(SEED*3+b.j)
    count=6 if b.sk else 10
    for s in SIDES:
        for i in range(2,count-1):
            for j in range(2):
                t=r.uniform(-.71,-.047) if j==0 else r.uniform(.113,.819)
                if s==1 and b.hero and t>.47 and 3<=i<=6:t-=.337
                def pt(v,off):
                    return b.hull(t+.004*v+off,s,b.sheer(t)*(i+.017+.963*v)/count,.004)
                g.quad([pt(0,-.00046),pt(0,.00046),pt(1,.00046),pt(1,-.00046)],'pitch')
                for side in SIDES:
                    a=pt(.52+.221*side,.008*side)
                    g.rod(a-Y*s*.009,a+Y*s*.006,.012,'grain' if j==0 else 'iron',7)
                    g.rod(a+Y*s*.006,a+Y*s*.009,.006,'brass' if i%3==1 else 'dark',6)
        if b.hero:
            # Small run of nail heads in the replaced king plank.
            for j in range(42):
                t=j*.031-.344
                for k in (.228,.273):
                    h=b.sheer(t)*k
                    p=b.hull(t,s,h,.001)
                    g.rod(p-Y*s*.005,p+Y*s*.006,r.uniform(.005,.009),'iron',6)
    g.done()

def old_lines(b):
    if not (b.hero or b.sk):return
    g=Batch(b,'Whiskers')
    r=random.Random(SEED+51+b.j)
    for j,(t,s,idx,_) in enumerate(LINES[b.j]):
        p=b.top(t,s)+Z*.068-s*Y*.056
        # Bitter end tucked back through the turns around the cleat.
        tail=[p+V((cos(a)*.105,sin(a)*.058,.075-.006*i)) for i,a in enumerate([i*.38 for i in range(11)])]
        tail.extend([p+V((-.116,-s*.055,.044)),p+V((-.154,-s*.083,.021)),p+V((-.21,-s*.109,-.037))])
        g.tube(tail,.013 if b.sk else .018,'hemp',7)
        for a in range(11):
            q=tail[-1]
            g.tube([q,q+V((-.024,-s*.011,r.uniform(-.038,.012))),
                    q+V((r.uniform(-.067,-.021),r.uniform(-.018,.026),r.uniform(-.061,-.027)))],
                   r.uniform(.0008,.0027),'rope' if a%2 else 'hemp',4)
        if s==1:
            for a in range(21):
                angle=r.random()*tau
                q=p+V((cos(angle)*.109,sin(angle)*.066,r.uniform(.041,.082)))
                d=V((r.uniform(-.017,.017),r.uniform(-.009,.009),r.uniform(.011,.032)))
                g.tube([q,q+d*.57+Y*.008,q+d],.0014,'twine',4)
    g.done()

def build():
    global collection
    collection=bpy.data.collections.new('FLEET')
    bpy.context.scene.collection.children.link(collection)
    palette()
    glazing()
    oxide_wash()
    haze_materials()
    for j in range(len(base.BOATS)):
        b=Boat(j)
        hull(b)
        fouling(b)
        traces(b)
        stem(b)
        numbers(b)
        plank_ends(b)
        if b.hero:chafe(b)
        old_lines(b)
        tarps(b)
        steering(b)
        if b.sk:
            skiff(b)
            spray(b)
        rails(b)
        fenders(b)
        if b.hero:
            manilla(b,.074,1,.091,.529,0)
            manilla(b,-.363,1,.12,.706,1)
        if b.j==1:manilla(b,.381,-1,.121,.561,2)
        moor(b)
        boxes(b)
        coils(b)
        netting(b)
        slung(b)
        creel(b)
        if b.j in (0,1):deck_load(b)
        if not b.sk:
            cabin(b)
            anchor(b)
            watchbell(b)
            locker(b)
            bridge_roof(b)
            dim_bridge(b)
            far_bridge(b)
            glazing_details(b)
            rescue(b)
            winch(b)
            hatches(b)
            rig(b)
