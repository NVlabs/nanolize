"""TERN • pressure modules, fixed adapter, navigation lamps and EVA hardware.
X points forward. Section angles on the pressure hull run from +Y toward +Z.
All dimensions are metres. d on docking station hardware is outward, i.e. -Y.
"""
import bpy, base, random
from math import sin,cos,pi,tau,radians,exp,hypot,atan2,sqrt
from mathutils import Vector as V

SEED = 40619
N_PODS, JETS_PER_POD = 4, 4
LINKS=24
N_HOOKS, N_GUIDES, N_CAMERAS = 12, 3, 2
N_TARGETS, N_POSTS = 8, 2
N_HOT_LIPS, N_WORN_RAILS = 2, 2
TABS_PER_HEM=8
SKIPPED_TABS = {(0,2), (3,5)}
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))
ROOT=V(base.HAB_ROOT)
PORT=V(base.PORT)
CAB=V((0,base.CAB_BASE,0))
CEN=V((0,base.Y0,0))
DRUMS=((ROOT.x+.74,-4.86,3.69),(-4.03,3.35,3.89))
N_DRUMS, N_BLANKETS = len(DRUMS), 3*len(DRUMS)
LOOM_ANGLES=(-.485,.034,.788)
LAP_PANELS=(0,3)
GRIP_ANCHORS=((-3.176,-.841,.879),(-5.74,.20,1.03),(-1.75,pi,.52),(1.73,pi+.048,.782))
MARKERS=((1,'port'),(-1,'starboard'))
N_TANGLES, N_OVERLAPS = len(LOOM_ANGLES), len(LAP_PANELS)
N_RAILS, N_MARKERS = len(GRIP_ANCHORS), len(MARKERS)
MATE=.88
LAMP_WATTS, MARKER_LEVEL=7.,8.
COL=None
M={}

def material(name, color, metal=0., rough=.47, emission=0.):
    m=bpy.data.materials.new('HAB_'+('EMIT_' if emission else '')+name)
    m.use_nodes=True
    p=m.node_tree.nodes['Principled BSDF']
    for k,v in [('Base Color',(*color,1)),('Metallic',metal),('Roughness',rough)]:
        p.inputs[k].default_value=v
    m.diffuse_color=(*color,1)
    if emission:
        p.inputs['Emission Color'].default_value=(*color,1)
        p.inputs['Emission Strength'].default_value=emission
        m.cycles.emission_sampling='NONE'
    M[name]=m

def palette():
    material('coat',(.45,.444,.41),.18,.42)
    material('nickel',(.51,.48,.412),.77,.30)
    material('tin',(.61,.625,.647),.89,.24)
    material('rim',(.65,.578,.405),.62,.34)
    material('graphite',(.047,.053,.062),.34,.49)
    material('seal',(.021,.023,.027),0,.63)
    material('iron',(.159,.168,.184),.67,.38)
    material('oxide',(.113,.077,.093),.74,.32)
    material('thermal',(.213,.205,.191),.06,.64)
    material('sunlit',(.185,.177,.165),.11,.56)
    material('alucloth',(.34,.33,.364),.57,.43)
    material('edge',(.401,.387,.352),.13,.46)
    material('patch',(.324,.333,.336),.07,.56)
    material('gold',(.568,.285,.052),.46,.37)
    material('bleached',(.489,.317,.124),.56,.44)
    material('tape',(.266,.124,.046),.62,.39)
    material('lens',(.026,.060,.081),.64,.093)
    material('white',(.815,.8,.767),.05,.47)
    material('port',(.87,.013,.004),0,.26,MARKER_LEVEL)
    material('starboard',(.008,.797,.221),0,.26,MARKER_LEVEL)
    material('amber',(1.,.40,.087),0,.29,4.)

    material('flax',(.245,.232,.201),.19,.53)
    material('monel',(.283,.251,.197),.71,.33)
    material('ash',(.104,.099,.087),.265,.58)
    material('dustcap',(.211,.209,.201),.47,.45)
    material('silverfilm',(.370,.353,.322),.69,.35)
    material('scrim',(.186,.181,.172),.12,.52)
    material('wax',(.163,.139,.113),.14,.51)
    material('ink',(.051,.055,.051),0,.60)
    material('potting',(.076,.068,.059),.23,.45)
    for name in ('sunlit','thermal','alucloth','patch','edge','flax','scrim','silverfilm'):
        condition(M[name],True)
    for name in ('nickel','iron','tin','coat','rim','monel','gold','bleached','graphite','dustcap','tape'):
        condition(M[name])

def condition(m,cloth=False):
    """Worn conversion coating, or a Beta-cloth outer cover with a broken 17 mm scrim.
    Texture coordinates in metres. Key and environment both work on the same normal.
    """
    tree=m.node_tree; N=tree.nodes; L=tree.links
    shader=N['Principled BSDF']
    rgba=shader.inputs['Base Color'].default_value[:3]
    rough=shader.inputs['Roughness'].default_value
    def feed(socket,a):
        if isinstance(a,(int,float,tuple)): socket.default_value=a
        else: L.new(a,socket)
    def number(op,a,b=0):
        n=N.new('ShaderNodeMath'); n.operation=op
        feed(n.inputs[0],a); feed(n.inputs[1],b)
        return n.outputs[0]
    def noise(coord,f,detail,roughness=.54,warp=.0):
        n=N.new('ShaderNodeTexNoise')
        feed(n.inputs['Vector'],coord)
        for k,v in [('Scale',f),('Detail',detail),('Roughness',roughness),('Distortion',warp)]:
            feed(n.inputs[k],v)
        return n.outputs['Fac']
    def gradient(a,low,high):
        n=N.new('ShaderNodeMixRGB')
        feed(n.inputs[0],a); feed(n.inputs[1],low); feed(n.inputs[2],high)
        return n.outputs[0]
    coord=N.new('ShaderNodeTexCoord').outputs['Object']
    broad=noise(coord,3.3 if cloth else 5.2,3)
    fine=noise(coord,92 if cloth else 177,2)
    L.new(number('ADD',rough-.19,number('MULTIPLY',fine,.38)),shader.inputs['Roughness'])
    col=gradient(broad,(*(c*(.81 if cloth else .68) for c in rgba),1),(*(c*(1.18 if cloth else 1.24) for c in rgba),1))
    height=fine
    if cloth:
        # Reinforcing grid. Follow the arc length of the drum around +Y.
        v=N.new('ShaderNodeSeparateXYZ'); feed(v.inputs[0],coord)
        phase=number('MULTIPLY',noise(coord,13,2),4.)
        theta=number('ARCTAN2',v.outputs[2],number('SUBTRACT',v.outputs[1],base.Y0))
        def scrim(p,rate):
            a=number('ADD',number('MULTIPLY',p,rate),phase)
            return number('POWER',number('ABSOLUTE',number('SINE',a)),6)
        grid=number('MAXIMUM',scrim(v.outputs[0],pi/.0175),scrim(theta,pi*3.75/.0175))
        strength=number('MULTIPLY',grid,.079)
        col=gradient(strength,col,(*(c*.23 for c in rgba),1))
        # Shallow irregular creases between tie points, plus fine nap.
        field=noise(coord,10.7,3,.46,.16)
        ridge=number('ABSOLUTE',number('SUBTRACT',field,.50))
        height=number('ADD',ridge,number('ADD',number('MULTIPLY',grid,.025),number('MULTIPLY',fine,.092)))
    L.new(col,shader.inputs['Base Color'])
    bump=N.new('ShaderNodeBump')
    feed(bump.inputs['Strength'],.69 if cloth else .35)
    feed(bump.inputs['Distance'],.017 if cloth else .00042)
    feed(bump.inputs['Height'],height)
    L.new(bump.outputs['Normal'],shader.inputs['Normal'])
    # Layout each graph so individual treatment is easy to edit.
    pos={}
    def place(node,x):
        if node.name in pos and pos[node.name]<=x: return
        pos[node.name]=x
        for sock in node.inputs:
            for link in sock.links: place(link.from_node,x-245)
    place(N['Material Output'],420)
    h={}
    for n in N:
        x=pos.get(n.name,0); n.location=(x,h.get(x,350))
        h[x]=n.location.y-(560 if n.type=='TEX_NOISE' else 335)


def cable_jacket():
    """Braided overwrap, along a metric UV unroll of the signal line."""
    material('braid',(.046,.045,.044),.17,.49)
    tree=M['braid'].node_tree
    nodes=tree.nodes
    link=tree.links.new
    shader=nodes['Principled BSDF']
    uv=nodes.new('ShaderNodeTexCoord')
    uv.location=(-1550,350)
    split=nodes.new('ShaderNodeSeparateXYZ')
    split.location=(-1300,280)
    link(uv.outputs['UV'],split.inputs[0])
    def calc(op,x,y,a,b=None):
        n=nodes.new('ShaderNodeMath'); n.operation=op; n.location=(x,y)
        link(a,n.inputs[0])
        if isinstance(b,(int,float)): n.inputs[1].default_value=b
        elif b is not None: link(b,n.inputs[1])
        return n.outputs[0]
    u=calc('MULTIPLY',-1090,320,split.outputs[0],tau/.006)
    v=calc('MULTIPLY',-1090,80,split.outputs[1],tau*11)
    warp=calc('SINE',-681,320,calc('ADD',-878,320,u,v))
    weft=calc('SINE',-681,80,calc('SUBTRACT',-878,80,u,v))
    h=calc('MAXIMUM',-493,200,warp,weft)
    bump=nodes.new('ShaderNodeBump'); bump.location=(-236,0)
    bump.inputs['Strength'].default_value=.5
    bump.inputs['Distance'].default_value=.00028
    link(h,bump.inputs['Height']); link(bump.outputs['Normal'],shader.inputs['Normal'])
    mix=nodes.new('ShaderNodeMixRGB'); mix.location=(-233,315)
    mix.inputs[1].default_value=(.032,.034,.037,1)
    mix.inputs[2].default_value=(.061,.060,.059,1)
    link(h,mix.inputs[0]); link(mix.outputs[0],shader.inputs['Base Color'])

def signal_line(p,path):
    # Record per-loop coordinates for the analytic overwrap. The two caps are inside plugs.
    start=len(p.f)
    n=14
    p.pipe(path,.014,'braid',n)
    u=0.
    for i in range(len(path)-1):
        end=u+(path[i+1]-path[i]).length
        for j in range(n):
            p.uv[start+1+n*i+j]=[(u,j/n),(u,(j+1)/n),(end,(j+1)/n),(end,j/n)]
        u=end


def basis(axis):
    w=V(axis).normalized()
    u=w.cross(Z).normalized() if abs(w.z)<.97 else X.copy()
    if abs(w.x)>.99: u=Y.copy()
    if w.y<-.99: u=X.copy()
    u=(u-w*u.dot(w)).normalized()
    return u,w.cross(u),w

def radial(a):
    return Y*cos(a)+Z*sin(a)

def spoke(a):
    return X*cos(a)+Z*sin(a)

def dock(x,d,z):
    return PORT+V((x,-d,z))

class Part:
    """One editable assembly. Batch independent pieces, retain per-face materials."""
    def __init__(self,name):
        self.name='HAB_'+name
        self.v=[]; self.f=[]; self.idx=[]; self.slots={}; self.sm=[]; self.uv={}
    def face(self,seq,m,smooth=False):
        self.f.append(tuple(seq))
        self.idx.append(self.slots.setdefault(m,len(self.slots)))
        self.sm.append(smooth)
    def line(self,points):
        first=len(self.v)
        self.v.extend(points)
        return list(range(first,len(self.v)))
    def bridge(self,a,b,m,loop=True,smooth=True,reverse=False):
        for i in range(len(a) if loop else len(a)-1):
            j=(i+1)%len(a)
            vs=(a[i],a[j],b[j],b[i])
            self.face(vs[::-1] if reverse else vs,m,smooth)
    def finish(self,origin=None):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v if origin is None else [V(p)-origin for p in self.v],[],self.f)
        for m in self.slots: me.materials.append(M[m])
        me.polygons.foreach_set("material_index",self.idx)
        me.polygons.foreach_set("use_smooth",self.sm)
        me.update()
        if self.uv:
            uv=me.uv_layers.new(name='HAB_harness_coordinates')
            for i,coords in self.uv.items():
                for loop,pair in zip(me.polygons[i].loop_indices,coords): uv.data[loop].uv=pair
        me.set_sharp_from_angle(angle=.59)
        ob=bpy.data.objects.new(self.name,me)
        COL.objects.link(ob)
        if origin is not None: ob.location=origin
        return ob
    def turn(self,p,w,profile,m,n=48,closed=True,caps=False):
        u,v,w=basis(w)
        rays=[u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
        rows=[self.line(p+w*t[0]+t[1]*ray for ray in rays) for t in profile]
        for i in range(len(rows) if closed else len(rows)-1):
            t=profile[i]
            self.bridge(rows[i],rows[(i+1)%len(rows)],t[2] if len(t)>2 else m,smooth=n>8)
        if caps:
            self.face(rows[0][::-1],m)
            self.face(rows[-1],m)
    def ring(self,p,w,lo,hi,ri,ro,m,n=48):
        self.turn(p,w,[(lo,ro),(hi,ro),(hi,ri),(lo,ri)],m,n)
    def rod(self,a,b,r,m,n=12,r2=None):
        self.turn(a,b-a,[(0,r),((b-a).length,r if r2 is None else r2)],m,n,False,True)
    def box(self,c,s,m,ax=(X,Y,Z),e=0):
        """Fully chamfered block, using a common cut size on all twelve edges."""
        d=[h*.5 for h in s]
        e=min(e,.88*min(d))
        indices={}
        for a in (-1,1):
            for b in (-1,1):
                for h in (-1,1):
                    key=(a,b,h)
                    indices[key]=self.line(c+sum((ax[j]*key[j]*(d[j]-(e if j!=k else 0)) for j in range(3)),V()) for k in range(3 if e else 1))
        def add(ids):
            x,y,z=(self.v[i] for i in ids[:3])
            if (y-x).cross(z-x).dot(x-c)<0: ids.reverse()
            self.face(ids,m)
        for k in range(3):
            l=(k+1)%3; t=(k+2)%3
            for a in (-1,1):
                q=[a]*3
                ids=[]
                for b,h in [(-1,-1),(-1,1),(1,1),(1,-1)]:
                    q[l]=b; q[t]=h
                    ids.append(indices[tuple(q)][k if e else 0])
                add(ids)
                if e:
                    for b in (-1,1):
                        q[l]=b; q[t]=-1; u=indices[tuple(q)]
                        q[t]=1; v=indices[tuple(q)]
                        add([u[k],u[l],v[l],v[k]])
        if e:
            for v in indices.values(): add(v)
    def pipe(self,pts,r,m,n=8):
        u=None
        for i,p in enumerate(pts):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            u=basis(t)[0] if u is None else (u-t*t.dot(u)).normalized()
            v=t.cross(u)
            cur=self.line(p+r*(cos(j*tau/n)*u+sin(j*tau/n)*v) for j in range(n))
            if i: self.bridge(prev,cur,m)
            else: self.face(cur[::-1],m)
            prev=cur
        self.face(cur,m)
    def plate(self,outline,offset,m):
        a=self.line(outline); b=self.line(p+offset for p in outline)
        if (outline[1]-outline[0]).cross(outline[2]-outline[1]).dot(offset)<0:
            a.reverse(); b.reverse()
        self.face(a[::-1],m); self.bridge(a,b,m,smooth=False); self.face(b,m)

def drums():
    a=Part('stern_coupling')
    a.rod(ROOT,ROOT+.7*X,2.23,'iron',48,2.9)
    for sy in (-1,1):
        for sz in (-1,1):
            pt=ROOT+sy*Y*(base.SPINE_W/2-.23)+sz*Z*(base.TOP-.22)
            a.box(pt+.1*X,(.2,.44,.42),'nickel',e=.025)
            a.rod(pt+.15*X,pt+X*1.13,.192,'iron',8,.31)
    a.finish()
    for k,(x0,x1,r) in enumerate(DRUMS):
        p=Part('drum_'+str(k+1))
        p.turn(CEN,X,[(x0-.34,r-.55),(x0-.25,r-.32),(x0-.12,r-.139),
                     (x0,r-.083),(x1,r-.083),(x1+.15,r-.143),(x1+.27,r-.37)],
                    'coat',96,False,True)
        for x in (x0,x1):
            p.turn(CEN,X,[(x-.082,r-.125),(x-.066,r+.011),(x-.039,r+.044),
                   (x+.039,r+.044),(x+.064,r+.011),(x+.082,r-.125)],'nickel',96)
        p.finish()

def curve_path(points,res=4):
    """Interpolate installed hose bends with pinned end tangents."""
    curve=[]
    for i in range(len(points)-1):
        p,q=points[i:i+2]
        t0=(q-points[max(0,i-1)])*.5
        t1=(points[min(i+2,len(points)-1)]-p)*.5
        for k in range(res):
            t=k/res
            curve.append(p.lerp(q,t*t*(3-2*t))+t0*t*(1-t)**2-t1*t*t*(1-t))
    return curve+[points[-1]]

def stud(p,q,w,size=.012,hot=False):
    """Captive socket bolt. Keep full rim chamfers only on the side facing S4."""
    if q.y<base.Y0+2.5 or q.z>.83 or q.z<-3.3 or q.x>-.5:
        p.rod(q-.003*w,q+size*.26*w,size*1.46,'potting' if hot else 'iron',10)
        p.rod(q+size*.18*w,q+size*.88*w,size,'rim' if hot else 'nickel',6,.92*size)
        p.rod(q+size*.84*w,q+size*.91*w,size*.43,'graphite',6)
        return
    s=size
    p.turn(q,w,[(-.005,1.42*s),(.16*s,1.43*s,'nickel'),(.26*s,1.35*s),
         (.26*s,.76*s),(-.004,.72*s)],'potting' if hot else 'iron',14)
    # Deep drawn hex recess with the corners clocked independently.
    u,v,w=basis(w)
    angle=.89*sin(q.x*142.7+q.z*72.6)
    section=[(.178,1),(.681,1),(.841,.888),(.841,.498),(.728,.404),(.331,.404)]
    outer='rim' if hot else 'nickel'
    for i,(h,r) in enumerate(section):
        row=p.line(q+w*(s*h)+s*r*(u*cos(j*pi/3+angle)+v*sin(j*pi/3+angle)) for j in range(6))
        if i: p.bridge(prev,row,[outer,outer,'tin',outer,'monel','graphite'][i],True,False)
        else: p.face(row[::-1],'iron')
        prev=row
    p.face(row,'seal')
    # Old torque seal trickles from one hex flat onto the washer.
    if q.z<-.3 and sin(q.x*73.56+q.z*8.57)>.2:
        ray=cos(angle+.46)*u+sin(angle+.46)*v
        a=q+ray*.45*s+w*.831*s
        b=q+ray*.741*s+w*.844*s
        c=q+ray*.888*s+w*.576*s
        d=q+ray*.887*s+w*.255*s
        p.pipe([a,b,c,d,q+ray*1.257*s+w*.252*s],s*.088,'tape',5)


def layer_band(p,center,a0,a1,profile,m,n):
    """Partial turn around the X axis. Profile goes from aft to bow along the outside."""
    for i in range(n+1):
        a=a0+(a1-a0)*i/n
        row=p.line(center+X*t[0]+radial(a)*t[1] for t in profile)
        if i:
            for j,t in enumerate(profile):
                jj=(j+1)%len(profile)
                p.face([prev[j],row[j],row[jj],prev[jj]],t[2] if len(t)>2 else m,True)
        else: p.face(row,m)
        prev=row
    p.face(row[::-1],m)

def pressure_joint():
    """Bridge the sealed heads with a short air passage and bolted tension links."""
    p=Part('waist_services')
    j0,j1=DRUMS[0][1],DRUMS[1][0]
    at=CEN+X*((j0+j1)/2)
    p.turn(at,X,[(-.23,3.23),(-.14,3.26),(-.125,3.29),(-.089,3.29,'seal'),
          (-.045,3.235),(.061,3.235),(.098,3.29),(.127,3.29),(.187,3.25),(.21,3.21)],
          'graphite',56,False,True)
    for i in range(LINKS):
        a=tau*(i+.41)/LINKS
        w=radial(a)
        t=radial(a+pi/2)
        near=abs((a+pi)%tau-pi)<1.13
        left=CEN+(j0+.04)*X+w*3.53
        right=CEN+(j1-.04)*X+w*3.69
        direction=(right-left).normalized()
        p.rod(left,right,.079,'iron',12)
        if near:
            p.rod(left.lerp(right,.21),left.lerp(right,.78),.089,'dustcap',18)
        for u,s in [(left,1),(right,-1)]:
            p.box(u-X*.027*s,(.202,.221,.187),'monel',(X,w,t),.021 if near else 0)
            if not near: continue
            p.rod(u+direction*s*.012,u+direction*s*.103,.111,'nickel',8)
            p.rod(u+direction*s*.10,u+direction*s*.162,.092,'potting',14,.084)
            p.rod(u+direction*s*.105,u+direction*s*.144,.095,'tin',14)
            # Pause in the thread at the transition to the unthreaded shank.
            if abs((a+pi)%tau-pi)<.84:
                q=u+direction*s*.178
                p.ring(q,direction,-.014,.014,.087,.093,'monel',18)
                p.ring(q+direction*s*.023,direction,-.0035,.0035,.085,.093,'iron',18)
            stud(p,u-X*.022*s+w*.11,w,.024)
    # Two hard lines protected inside the lip. Bend reliefs visible through the yokes.
    for x,r,mat in [(-.087,3.432,'ash'),(.012,3.466,'dustcap'),(.083,3.463,'monel')]:
        p.pipe([at+x*X+radial(-1.48+3.02*i/44)*r for i in range(45)],.038,mat,8)
    for a in [-1.44,-.937,-.589,.062,1.12,1.5]:
        w=radial(a)
        p.box(at+3.362*w,(.27,.224,.057),'iron',(X,w,radial(a+pi/2)),.009)
    p.finish()

    p=Part('split_retainer')
    for j,(x,r) in enumerate(((j0,3.69),(j1,3.89))):
        # Thermally isolated stainless retainer with six expansion cuts
        p.ring(CEN,X,x-.029,x+.029,r+.033,r+.063,'graphite',100)
        for i in range(6):
            a=(i-.42+.11*j)*pi/3
            b=a+pi/3
            n=27 if -.7<a<.7 or i==5 else 11
            layer_band(p,CEN,a+.011,b-.012,
                [(x-.039,r+.025),(x-.034,r+.068),(x-.026,r+.074),
                 (x+.024,r+.074),(x+.034,r+.066),(x+.039,r+.017)],
                  'dustcap' if i in (0,4) else 'nickel',n)
            for g in (a+.026,b-.026):
                w=radial(g)
                c=CEN+X*x+w*(r+.082)
                p.box(c,(.107,.062,.141),'monel',(X,w,radial(g+pi/2)),.008)
                p.rod(c-.09*radial(g+pi/2),c+.09*radial(g+pi/2),.022,'tin',6)
                if abs((g+pi)%tau-pi)<1.2: stud(p,c+w*.03,w,.021)
            if n==27:
                for u in range(1,7):
                    angle=a+u*(b-a)/7
                    w=radial(angle)
                    c=CEN+x*X+w*(r+.071)
                    stud(p,c,w,.015,u==3 and i==5)
    p.finish()

def taped_bridges():
    """Service loops take the set of their jackets between strain reliefs.
    Three different lengths of tape wrap around the service loom at the join.
    """
    rng=random.Random(SEED+21)
    j0,j1=DRUMS[0][1],DRUMS[1][0]
    for i,a in enumerate(LOOM_ANGLES):
        p=Part('loom_%d'%(i+1))
        w,t=radial(a),radial(a+pi/2)
        color=['flax','scrim','edge'][i]
        def local(x,r,z):
            return CEN+x*X+r*w+z*t
        z=.11 if i==1 else -.142
        ctl=[local(j0+.084,3.55,.02),local(j0+.108,3.744,.009),
             local(j0+.175,3.91,z*.7),local(j0+.425,3.98+.046*i,z),
             local(j1-.18,3.927+.092*i,.028),local(j1-.118,3.815,.122),
             local(j1-.08,3.652,.136)]
        pts=curve_path(ctl,8)
        # Set of the insulation. Diffuse the centreline curvature while keeping
        # the ferrule locations fixed, particularly inside the short upper return.
        for _ in range(14 if i==1 else 7):
            pts=[pts[0]]+[(pts[j-1]+2*pts[j]+pts[j+1])*.25 for j in range(1,len(pts)-1)]+[pts[-1]]
        p.pipe(pts,.037,color,18)
        # Sweep a local frame along the service line. The two smaller conductors
        # stay tangent to the main jacket even around the tight end bends.
        frames=[]
        for k,q in enumerate(pts):
            tangent=(pts[min(len(pts)-1,k+1)]-pts[max(0,k-1)]).normalized()
            u=(t-tangent*tangent.dot(t)).normalized()
            if frames:
                # Transport the jacket without a twist at the apex.
                prior=frames[-1][0].rotation_difference(tangent) @ untwisted
                u=prior.lerp(u,.29).normalized()
            untwisted=u
            angle=.19+.116*sin(k*.165+i*.41)
            axis=cos(angle)*u+sin(angle)*tangent.cross(u)
            frames.append((tangent,axis,tangent.cross(axis)))
        signal_line(p,[pt+.0505*frames[k][1] for k,pt in enumerate(pts)])
        if i==0:
            p.pipe([pt-.048*frames[k][1] for k,pt in enumerate(pts)],.012,'dustcap',10)
        def cross(k,a,r):
            tangent,u,v=frames[k]
            # Cross-section of a wrap tensioned around adjacent, unequal hoses.
            # Use each exposed circular arc and the common external tangent.
            c,s=abs(cos(a)),abs(sin(a))
            radius=.037
            if cos(a)>0 or i==0:
                d,small=(.0505,.014) if cos(a)>0 else (.048,.012)
                cx=(radius-small)/d
                sx=sqrt(1-cx*cx)
                if s*(d+small*cx)<c*small*sx:
                    radius=d*c+sqrt(max(0,small**2-(d*s)**2))
                elif c>cx:
                    radius/=c*cx+s*sx
            return pts[k]+(u*cos(a)+v*sin(a))*(radius+r)

        for j in (6,39):
            # Flattened worm-drive strain relief with a dark lining under its strap.
            axis,u,v=frames[j]
            section=[(-.029,.001,'potting'),(-.026,.004,'nickel'),(-.02,.005,'iron'),
                     (.020,.005,'nickel'),(.026,.004,'potting'),(.029,.001,'potting'),(.024,-.004,'potting'),(-.024,-.004,'potting')]
            for l,(d,r,mat) in enumerate(section):
                row=p.line(cross(j,tau*h/28,r+.0005)+d*axis for h in range(28))
                if l: p.bridge(prev,row,section[l-1][2])
                else: start=row
                prev=row
            p.bridge(row,start,mat)
            loc=cross(j,.26,.006)
            p.box(loc,(.036,.019,.033),'monel',(axis,u,v),.004)
            p.rod(loc-.026*v,loc+.026*v,.009,'nickel',8)
        for j in (0,-1):
            p.box(pts[j],(.116,.19,.202),'nickel',(X,w,t),.016)
            p.rod(pts[j]+w*.05,pts[j]+w*.13,.065,'iron',8,.055)
        # Overlapping cut turns of tape. Last few millimetres curl away from the loom.
        k=23+i
        turn=1.91+.21*i
        for j in range(91):
            frac=j/90
            a=turn*tau*frac+(2.27 if i==0 else 1.56*i-.38)
            row=[]
            for d in (-.022,-.018,-.003,.008,.019,.022):
                z=-.031+.065*frac+d+.0007*sin(5*a+34*d)
                f=k+z/.033
                n=int(f)
                r=.00185+.0017*frac+.0065*frac**22
                r+=rng.uniform(-.00037,.00037)+.00078*cos(a*3+73*d)
                row.append(cross(n,a,r).lerp(cross(n+1,a,r),f-n))
            cur=p.line(row)
            if j: p.bridge(prev,cur,'tape' if i!=1 else 'silverfilm',False,True,True)
            prev=cur
        if i==0:
            # A short slip of the inspection tape around the signal pair.
            for j in (12,13):
                sec=[cross(j,tau*l/40,.0027) for l in range(40)]
                cur=p.line(sec)
                if j==13: p.bridge(prev,cur,'scrim')
                prev=cur
        p.finish()


def bulkhead():
    x=DRUMS[1][1]
    p=Part('bow_head')
    p.turn(CEN+X*x,X,[(.14,3.6),(.33,3.55),(.63,3.31),(.97,2.89),(1.21,2.33),
                      (1.45,1.53),(1.49,1.22)],'sunlit',96,False,True)
    p.ring(CEN,X,x+.38,x+.44,3.41,3.57,'nickel',96)
    p.ring(CEN,X,x+1.41,x+1.55,1.13,1.48,'iron',72)
    p.rod(CEN+X*(x+1.48),CEN+X*(x+1.58),1.15,'graphite',72)
    p.finish()

def seam_angle(k,j):
    return -.69+.21*k+j*tau/3

def skin(x,k,a):
    """Fitted cloth radius. The axial pretension and fastener line gather at the seam.
    The same function is used to mount tape, new cloth, repair patches and brackets.
    """
    start,end,r=DRUMS[k]
    d=min(x-start,end-x)
    s=((a-seam_angle(k,0)+pi/3)%(tau/3)-pi/3)*r
    h=4*a  # periodic texture field, continues across the circular lap
    # Different long wrinkles take up excess in each skin.
    field=.013*cos(4*x+2*h+cos(h*4)+k)+.007*sin(6*h-2*x+.8*sin(4*x-h))
    pulled=exp(-d*2.9)+exp(-abs(s)*3.8)
    crush=.009*sin(x*15+h*5+1.3*cos(x*7-h*11))+.005*sin(x*6-h*23+cos(h*9))
    fold=1-abs(sin(5.4*x+3.5*h+.72*cos(x*9-h*2)))
    seam=exp(-abs(s)*4.1)
    # Creases splay away from the point where the hem is pinched down.
    gather=(.5+.5*cos(7.5*x+1.4*sin(h*2.1)))**4
    pinch=.019*seam*gather*sin(x*41+abs(s)*13)
    body=field+.016*(fold**3-.2)+min(1,pulled)*crush+pinch
    # Fabric gathers below the forward seam and around the rail sockets.
    if k==1 and DRUMS[k][0]<=x<-2 and -1.2<a-tau<-.48:
        t=(a-tau+.841)*r
        q=hypot(abs(x+3.176)-.4395,t)
        f=atan2(t,abs(x+3.176)-.4395)
        body+=exp(-q*6.)*(.018*sin(5*f+q*9)+.021*cos(7*f+q*3))
        body-=.014*exp(-((q-.102)*22)**2)

    restraint=.16+.84*(1-exp(-abs(s)*13))
    if k==1 and abs(x+3.3)<.58 and abs(s+.60)<.47:
        # backing plate installed under the repaired area
        edge=max(0,abs(x+3.3)-.33,abs(s+.60)-.25)
        restraint*=1-.86*exp(-150*edge**2)
    gather_weight=max(0.,1.-abs(s)*2.7)
    if gather_weight:
        pinch=sin(20*x+4*sin(14*s)+20*s)
        body+=.007*gather_weight**2*pinch
    return r+.007+restraint*body-.041*exp(-d*12)-.023*exp(-abs(s)*19)

def shell(k,x,a,q=0):
    return CEN+X*x+radial(a)*(skin(x,k,a)+q)

def blanket_mesh(k,j,b):
    x0,x1,r=DRUMS[k]
    body=('thermal','alucloth','sunlit','sunlit','alucloth','thermal')[b]
    part=Part('blanket_%02d'%(b+1))
    a=seam_angle(k,j)
    # Fine sampling at clamped edges on near panels. Profiles return below the seam.
    def knots(length,m,n,near,reverse):
        samples=[near*i/m for i in range(m)]+[near+(length-near)*i/n for i in range(n+1)]
        return [1-u/length for u in reversed(samples)] if reverse else [u/length for u in samples]
    if j==1:
        us=[i/16 for i in range(17)]
        vs=[i/30 for i in range(31)]
    else:
        us=knots(x1-x0,(53 if j==2 else 39) if k else 19,18,1.78 if k else 1.05,k==0)
        vs=knots(r*tau/3,(49 if j==2 else 36) if k else 17,30,1.62 if k else 1.,j==2)
    na=len(vs)-1
    for i,u in enumerate(us):
        x=x0+.041+(x1-x0-.082)*u
        row=[]
        for l,v in enumerate(vs):
            ang=a+v*tau/3
            stagger=(.006*cos(x*4+.61)+.004*sin(x*9+b))*(1-v)**8
            if b in LAP_PANELS: stagger-=.023*(1-v)**9
            ang+=stagger/r
            if l==na: ang+=.011/r
            pos=shell(k,x,ang,(-.052 if l==na or l==0 else 0))
            row.append(pos)
        now=part.line(row)
        if i: part.bridge(prev,now,body,False)
        prev=now
    # Rolled binding lies across the two outer cuts. The top strip is sun-bleached.
    n=133 if b in LAP_PANELS else 34
    for i in range(n+1):
        x=x0+.058+(x1-x0-.116)*i/n
        gather=.010*cos(12*x+b)+.004*sin(18*x+k)
        s=gather+(-.030 if b in LAP_PANELS else .003)
        ruffle=.006*sin(4.5*x+b)
        section=[(-.077,-.046),(-.071,.014),(-.055,.017),(-.030,.016),
                 (.012,.035+ruffle),(.056,.040+ruffle),(.081,.025),(.084,-.043)]
        cur=part.line(shell(k,x,a+(s+u)/r,v) for u,v in section)
        if i:
            for l in range(len(section)-1):
                color='scrim' if l==3 else 'edge' if l in (0,1,6) else 'flax'
                part.face([prev[l],prev[l+1],cur[l+1],cur[l]],color,True)
        prev=cur
    part.finish()

def double_fold(part,k,a,x,angle,wide,mat):
    """A webbing keeper, stitched along both sides, compressed under rolled eyelets.
    d is the distance along an unrolled seam crossing. The base cloth is sampled again
    here so this remains attached when a blanket is refitted.
    """
    r=DRUMS[k][2]
    def point(u,d,s):
        an=a+(d-.021)/r
        # Press down at the snap centres. Allow fluted edges and one twisted end.
        damp=exp(-((abs(d)-.117)/.031)**2)
        fold=.036*exp(-((d-.019)/.068)**4)
        crease=.0027*sin(64*d+angle*3+u*7)+.0017*cos(117*u+9*d)
        height=(.013+fold+crease-.005*damp*exp(-(u/.029)**2))
        if abs(d)>.133:
            height-=.018*min(1,(abs(d)-.133)/.018)
        return shell(k,x+u+d*angle+.003*sin(25*d+1.5),an,height+s)
    # A thin turn-under. The sides curl toward the mounting screws.
    for l in range(32):
        d=-.153+.306*l/31
        fl=wide+.002*sin(d*27)
        row=part.line(point(u,d,z) for u,z in [(-fl,-.004),(-fl+.0025,-.001),(-fl+.01,.0012),
                          (0,.0007),(fl-.011,.0011),(fl-.003,0),(fl,-.004),(fl-.003,-.01),(-fl+.003,-.01)])
        if l: part.bridge(prev,row,mat,True,True,True)
        else: part.face(row,'scrim')
        prev=row
    part.face(row[::-1],'scrim')
    for side in (-1,1):
        d=.116*side
        c=point(0,d,.001)
        w=radial(a+(d-.021)/r)
        # Narrow bead on a dark sealing washer and a recessed six-sided socket.
        part.turn(c,w,[(-.016,.019),(.002,.021),(.004,.02,'tin'),(.005,.017),
                      (.005,.012),(-.006,.011)],'monel',20)
        part.rod(c-.022*w,c+.006*w,.014,'nickel',12,.012)
        part.rod(c+.005*w,c+.007*w,.0056,'potting',6)
        for step in range(20):
            d=-.114+step*.0116
            u=(wide-.009)*side
            for dd,h in ((0,.0),(.001,.0021),(.0074,.0021),(.0084,.0)):
                cur=part.line(point(u+y,d+dd,h) for y in (-.0011,.0011))
                if dd: part.bridge(prev,cur,'wax',False,True,True)
                prev=cur


def cloth_tabs():
    rng=random.Random(SEED+19)
    for k,(x0,x1,r) in enumerate(DRUMS):
        part=Part('seam_ties_%d'%k)
        for j in range(3):
            b=k*3+j
            a=seam_angle(k,j)
            for i in range(TABS_PER_HEM):
                x=x0+(.52+i+rng.uniform(-.068,.068))*(x1-x0)/TABS_PER_HEM
                angle=rng.uniform(-.106,.115)
                wide=rng.uniform(.047,.062)
                if (b,i) in SKIPPED_TABS:
                    # Remains of the two weld lands.
                    for s in (-1,1):
                        ap=a+s*.103/r
                        part.box(shell(k,x,ap),(.113,.023,.065),'scrim',(X,radial(ap),radial(ap+pi/2)),.007)
                    continue
                if j==0 and (k==0 and i==7 or k==1 and i in (0,1)):
                    double_fold(part,k,a,x,angle,wide,'patch' if i==1 else 'edge')
                    continue

                # Webbing doubles under, with dark folded selvages and a shallow centre crease.
                section=[(-.152,-.018),(-.149,.010),(-.139,.016),(-.104,.020),(-.073,.032),
                         (-.052,.048),(-.023,.064),(.014,.054),(.053,.056),(.085,.044),
                         (.106,.028),(.129,.018),(.139,.015),(.143,-.019)]
                if b not in (0,3): section=section[:2]+section[4:11:2]+section[-2:]
                for l,(d,ht) in enumerate(section):
                    an=a+(d-.02)/r
                    ruffle=.0031*cos(25*d+angle*6)
                    row=part.line(shell(k,x+u+d*angle,an,ht+v+ruffle) for u,v in
                                  ((-wide,-.009),(-wide+.003,-.002),(.0,.001),(wide-.004,-.002),
                                   (wide,-.009),(wide-.006,-.017),(-wide+.006,-.017)))
                    if l: part.bridge(prev,row,'patch' if (b+i)%9==1 else 'edge',True,True,True)
                    else: part.face(row,'scrim')
                    prev=row
                part.face(row[::-1],'scrim')
                if b in LAP_PANELS:
                    for d in (-.123,.116):
                        an=a+(d-.02)/r
                        w=radial(an)
                        q=shell(k,x+d*angle,an)
                        part.rod(q-.018*w,q+.022*w,.019,'monel',12)
                        part.rod(q+.021*w,q+.026*w,.014,'nickel',12,.012)
                        part.rod(q+.025*w,q+.0266*w,.006,'potting',6)

        part.finish()

def repair():
    """Double taped field repair on the lower sunward skirt. Coordinates are in
    the installer's rotated frame. Lockstitch and stencil follow the folds.
    """
    part=Part('overpatch_29B')
    rng=random.Random(SEED+29)
    x0=-3.304
    a0=-.635
    r=DRUMS[1][2]
    def cloth(u,v):
        # Two pulled corners under the adhesive, a shallow trapped fold across the centre.
        d1=hypot(u+.212,v-.13)
        d2=hypot(u-.197,v+.13)
        wav=.0035*cos(v*31+13*u)*sin(u*27+.8)
        crease=.010*exp(-abs(.047+v+.52*u+.012*sin(u*23))*56)
        stretch=(.009*cos(86*d1+v*33)*exp(-8*d1)+.008*cos(107*d2+u*36)*exp(-9*d2))
        return wav+crease+stretch+.0015*cos(v*46-u*47+1.7*cos(v*71))
    def point(u,v,d=0):
        x=x0+u-.086*v
        a=a0+(v+.086*u)/r
        lip=max(0.,min(1.,max(abs(u)-.244,abs(v)-.168)*33))
        return shell(1,x,a,d+.009+cloth(u,v)*(.97-.71*lip)-lip*.007)
    for i in range(41):
        u=(i/40-.5)*.553
        row=[]
        for j in range(27):
            v=(j/26-.5)*.386
            pull=-.021 if j in (0,26) or i in (0,40) else 0
            row.append(point(u,v,pull))
        cur=part.line(row)
        if i: part.bridge(prev,cur,'patch',False)
        prev=cur
    # Tape is 51 mm wide. Fold both sides down to the skin, leave one doubled ear.
    for j in range(4):
        h=.188 if j<2 else .259
        s=(-1)**j
        L=(.577,.619,.406,.459)[j]
        err=rng.uniform(-.017,.017)
        for i in range(39):
            u=(i/38-.5)*L+err
            row=[]
            for dv,dz in ((-.027,-.025),(-.024,.004),(-.021,.006),(.005,.005),(.021,.006),(.024,.004),(.027,-.025)):
                v=s*h+dv+.003*sin(8*u+j)+.001*cos(i*1.4+j)
                w=dz+.0012*cos(u*61)+.001*j+.0012*cos(dv*110+u*70+j)
                # Feather onto the original blanket instead of a squared-off shelf.
                w-=.008*max(0,1-min(i,38-i)/3)**2
                if i in (0,38): w-=.013
                if j==2 and i>34: w+=.0015
                row.append(point(u,v,w) if j<2 else point(v,u,w))
            cur=part.line(row)
            if i: part.bridge(prev,cur,'silverfilm' if j==1 else 'edge',False,True,j>1)
            prev=cur
    # Very low-contrast running stitch through the perimeter. Not visible in the wide.
    for j in range(4):
        v=(.144 if j<2 else .211)*(-1)**j
        length=.409 if j<2 else .276
        n=round(length/.012)
        for k in range(n):
            u=(k/n-.5)*length
            if j==0 and k in (11,12): continue
            center=v+rng.uniform(-.0009,.0009)
            for off,d in ((0,-.001),(.0016,.0018),(.007,.0018),(.009,-.0005)):
                if j<2: cur=part.line(point(u+off,center+a,d) for a in (-.0012,.0012))
                else: cur=part.line(point(center+a,u+off,d) for a in (-.0012,.0012))
                if off: part.bridge(prev,cur,'wax',False,True,j>1)
                prev=cur
    # Small batch mark on cream tape. A transfer serial identifies the repair.
    def strip(x1,x2,z1,z2,d0,d1,m,nu,nv):
        for i in range(nu+1):
            u=x1+(x2-x1)*i/nu
            row=[]
            for k in range(nv+1):
                v=z1+(z2-z1)*k/nv
                down=d0 if i in (0,nu) or k in (0,nv) else d1
                row.append(point(u,v,down))
            now=part.line(row)
            if i: part.bridge(prev,now,m,False)
            prev=now
    strip(-.189,-.058,.041,.096,-.002,.0025,'flax',14,7)
    # Printed strokes laid down on the deformed transfer. Negative X reads rightward from outside.
    letters=[[(0,4),(3,4),(3,2),(0,2),(0,0),(3,0)],
             [(0,0),(3,0),(3,4),(0,4),(0,2),(3,2)],
             [(0,0),(0,4),(2.4,4),(3,3.5),(3,2.6),(2.3,2),(0,2),(2.4,2),(3,1.6),(3,.5),(2.4,0),(0,0)]]
    for k,letter in enumerate(letters):
        for (ax,ay),(bx,by) in zip(letter,letter[1:]):
            a=point(-.093-.026*k-.0051*ax,.057+.0058*ay,.0031)
            b=point(-.093-.026*k-.0051*bx,.057+.0058*by,.0031)
            part.rod(a,b,.00152,'ink',5)
    part.finish()


def blankets():
    for b in range(N_BLANKETS):
        blanket_mesh(b//3,b%3,b)
    cloth_tabs()
    repair()


def neck():
    p=Part('pressure_saddle')
    # Square saddle to capsule. Recess the annular face two mm between the exact
    # inner and outer lips, so a closed DOME skirt cannot share a face with it.
    for i,(y,r,shape) in enumerate([(-3.38,2.22,5),(-1.38,2.22,5),(-1.24,2.07,5),
               (-1.24,1.83,2),(-1.19,1.75,2),(-.77,1.508,2),(-.13,1.435,2),
               (0,base.OUT_R,2),(-.002,base.OUT_R-.006,2),(-.002,base.WALL_R+.007,2),
               (0,base.WALL_R,2),(-3.38,base.WALL_R,2)]):
        row=[]
        for j in range(128):
            a=tau*j/128
            rr=r/((abs(cos(a))**shape+abs(sin(a))**shape)**(1/shape))
            row.append(CAB+y*Y+rr*spoke(-a))
        cur=p.line(row)
        if i: p.bridge(prev,cur,['sunlit','iron','sunlit','nickel','iron','coat',
                               'iron','nickel','seal','nickel','graphite'][i-1])
        prev=cur
    p.ring(CAB,Y,-.23,-.13,1.399,1.51,'nickel',128)
    p.ring(CAB,Y,-.131,-.096,1.41,1.455,'seal',128)
    p.finish()

def neck_trim():
    """Thermal isolation of the short cupola branch below the DOME interface."""
    p=Part('branch_isolator')
    # Compressible sleeve under the mounting skirt. Stops well short of the clear bore.
    p.turn(CAB,Y,[(-1.247,1.866),(-1.187,1.868),(-1.167,1.83,'dustcap'),
              (-1.163,1.739,'potting'),(-1.139,1.724),(-1.11,1.707),
              (-1.10,1.686),(-1.24,1.658)],'nickel',112)
    p.ring(CAB,Y,-.799,-.748,1.458,1.551,'iron',96)
    p.ring(CAB,Y,-.736,-.707,1.459,1.533,'dustcap',96)
    p.turn(CAB,Y,[(-.261,1.435),(-.259,1.501),(-.242,1.513),
                    (-.231,1.511),(-.218,1.447)],'potting',96)
    # Standoff bushes in the square corners of the saddle casting.
    for i in range(4):
        a=pi*.25+i*pi*.5
        w=spoke(a); t=spoke(a+pi/2)
        c=CAB+w*2.128-Y*1.232
        p.box(c,(.326,.053,.443),'dustcap',(w,Y,t),.019)
        for side in (-1,1):
            q=c+t*.144*side
            p.rod(q,q+.033*Y,.053,'iron',16)
            stud(p,q+.033*Y,Y,.026,i==2)
        p.rod(c,c+Y*.038,.087,'iron',18)
        p.rod(c+.037*Y,c+Y*.054,.075,'monel',18,.07)
        p.rod(c+.053*Y,c+Y*.063,.043,'nickel',8)
        p.rod(c+.062*Y,c+Y*.066,.024,'graphite',6)
        for s in (-1,1):
            q=CAB+w*1.794-Y*1.163+t*s*.183
            stud(p,q,Y,.022)
    # Countersunk tensioners farther around the front flange.
    for j in range(16):
        a=tau*(j+.47)/16
        q=CAB+spoke(a)*1.798-Y*1.165
        p.rod(q-Y*.014,q+Y*.012,.028,'iron',10)
        p.rod(q+Y*.011,q+Y*.018,.019,'rim',6)
    p.finish()

def root_transition():
    """Load path between the square keel and the round aft pressure head.
    One longer cable channel and a shorter, offset channel keep the aft surface open.
    """
    p=Part('keel_transition')
    p.turn(ROOT,X,[(.127,2.262),(.165,2.402),(.233,2.429),(.267,2.571),(.295,2.673),
                    (.395,2.911),(.422,3.094),(.537,3.296),(.57,3.114),(.256,2.222)],
           'iron',64)
    p.ring(ROOT,X,.27,.305,2.289,2.666,'nickel',64)
    p.ring(ROOT,X,.384,.436,3.015,3.153,'scrim',72)
    for i in range(12):
        a=(i+.45)*tau/12
        w=radial(a); t=radial(a+pi/2)
        # Forged webs disappear into the shoulder ring.
        p.plate([ROOT+x*X+r*w-.061*t for x,r in [(.063,2.14),(.084,2.36),(.323,3.10),
                  (.492,3.331),(.639,3.428),(.623,3.169),(.274,2.11)]],.122*t,
                  'nickel' if i%3 else 'dustcap')
        q=ROOT+.393*X+w*3.062
        p.box(q,(.166,.217,.228),'iron',(X,w,t),.019)
        p.rod(q-.124*X,q-.073*X,.053,'nickel',8)
    p.finish()
    p=Part('cable_trough')
    # One tight cluster of maintenance hardware at the hot-side aft shoulder.
    x0,x1,r=DRUMS[0]
    for i,(a,length,width,cover) in enumerate([(.408,4.47,.415,'thermal'),(-.356,1.73,.31,'scrim')]):
        w=radial(a); t=radial(a+pi/2)
        u=(X,w,t)
        start=CEN+(x0+.128)*X+w*(r+.081)
        p.box(start+X*(length*.5), (length,.224,width),'iron',u,.056)
        for j in range(3-i):
            L=length/(3-i)
            q=start+(j+.5)*L*X
            p.box(q+.111*w,(L-.034,.154,width+.038),cover if j!=1 else 'sunlit',u,.043)
        q=start+.21*X+w*.11+t*(.156 if not i else -.063)
        p.box(q,(.688,.325,width+.271),'dustcap',u,.052)
        p.box(q+w*.151,(.583,.094,width+.204),'alucloth',u,.034)
        for s in (-1,1):
            p.box(q+w*.202+s*X*.238,(.044,.023,width+.126),'nickel',u,.007)
        for j in range(3):
            bend=curve_path([start+X*.13+t*(j-1)*.098,
                 start-X*.17+t*(j-1)*.135+w*.073,
                 start-X*.45+t*(j-1)*.149-w*.21,
                 start-X*.525+t*(j-1)*.114-w*.886],4)
            p.pipe(bend,.041,('monel','edge','graphite')[j],8)
    # Slender thermal expansion band. Short break at a service trench.
    x=x0+2.17
    for j in range(6):
        a0=.5+tau*j/6
        a1=a0+tau/6
        if j==5: a1-=.17
        layer_band(p,CEN,a0+.006,a1-.006,[(x-.046,r-.035),(x-.041,r+.043),(x-.031,r+.051),
                              (x+.031,r+.051),(x+.04,r+.043),(x+.046,r-.035)],'dustcap',15)
        q=CEN+x*X+radial(a0)*(r+.046)
        p.box(q,(.147,.135,.215),'nickel',(X,radial(a0),radial(a0+pi/2)),.018)
    p.finish()

def head_fittings():
    p=Part('blind_access_cap')
    x=DRUMS[1][1]
    p.ring(CEN,X,x+1.539,x+1.56,1.171,1.224,'nickel',64)
    p.ring(CEN,X,x+1.569,x+1.599,.705,.864,'dustcap',56)
    p.rod(CEN+X*(x+1.574),CEN+X*(x+1.596),.697,'iron',48)
    p.rod(CEN+X*(x+1.594),CEN+X*(x+1.611),.58,'monel',48)
    for i in range(12):
        a=i*tau/12
        q=CEN+X*(x+1.547)+radial(a)*1.345
        p.rod(q-X*.017,q+X*.025,.061,'dustcap',10)
        p.rod(q+X*.019,q+X*.04,.036,'nickel',6)
    p.finish()


def docking():
    """Passive side. The landing plane sits 880 mm outboard from the pressure head.
    Petal tips add 190 mm, giving the full 1070 mm envelope. No moving latch here.
    """
    p=Part('passive_port')
    p.turn(PORT,-Y,[(-.45,1.11),(-.231,1.04),(-.119,1.01,'iron'),(-.035,.91),
          (-.003,.811),(0,.794,'thermal'),(.704,.794),(.731,.79),(.758,.783),
          (.829,.783),(.833,.61,'iron'),(.728,.61,'thermal'),(.668,.571),(.55,.4),
          (-.45,.4)],'nickel',96)
    p.ring(PORT,-Y,.031,.057,.787,.800,'iron',72)
    p.ring(PORT,-Y,.668,.698,.786,.800,'dustcap',72)
    p.ring(PORT,-Y,.744,.829,.765,.791,'alucloth',96)
    # The working lands stay clear. Two elastomer compression seals inside the capture lip.
    p.turn(PORT,-Y,[(.822,.688),(.877,.688),(MATE,.685),(MATE,.628),
            (.879,.625,'iron'),(.875,.614),(.868,.611),(.824,.611)],'rim',96)
    p.turn(PORT,-Y,[(.822,.783),(.874,.783),(MATE,.776),(MATE,.741),(.878,.738),
                    (.822,.738)],'rim',96)
    p.ring(PORT,-Y,.819,.835,.678,.751,'seal',96)
    p.ring(PORT,-Y,.758,.872,.60,.614,'graphite',96)
    for r in (.628,.636):
        p.ring(PORT,-Y,.877,.881,r,r+.0036,'seal',96)
    for i in range(N_HOOKS):
        a=i*tau/N_HOOKS
        # Full-thickness machined webs between the hook slots.
        for j in range(7):
            b=a+(j-3)*.045
            w=spoke(b)
            row=p.line(PORT+w*r-Y*d for r,d in [(.686,.832),(.74,.832),(.74,.877),(.737,.88),(.689,.88),(.686,.877)])
            if j: p.bridge(prev,row,'rim',True,True,True)
            else: p.face(row,'iron')
            prev=row
        p.face(row[::-1],'iron')
        # Capture shoulders behind each rectangular recess. Paired shoulders share an axle.
        b=a+pi/N_HOOKS
        t=spoke(b+pi/2)
        c=PORT+.708*spoke(b)-.851*Y
        p.rod(c-.103*t,c+.103*t,.009,'iron',10)
        for s in (-1,1):
            q=c+s*.039*t
            p.rod(q-.016*t,q+.016*t,.017,'nickel',10)
            p.box(q+.008*Y,(.036,.022,.024),'dustcap',(spoke(b),Y,t))
        w=spoke(a)
        p.rod(PORT+w*.729-.877*Y,PORT+w*.729-.883*Y,.016,'iron',12)
        p.rod(PORT+w*.729-.88*Y,PORT+w*.729-.884*Y,.009,'tin',6)
        for s in (-1,1):
            q=PORT+.748*spoke(a+s*.084)
            p.rod(q-.878*Y,q-.8815*Y,.005,'graphite',8)
    p.finish()

def guide_petals():
    p=Part('capture_petals')
    for i in range(N_GUIDES):
        a=pi/6+i*tau/N_GUIDES
        # Parameterise the two conical skins together and bridge all four cut edges.
        def surf(u,f,offset=0):
            span=.517-.31*f-.027*f**8
            r=.6-.19*f+offset
            return PORT-Y*(MATE+.19*f)+r*spoke(a+u*span)
        layers=[]
        for side in (-1,1):
            rows=[]
            for k in range(7):
                row=p.line(surf(l/12-1,k/6,side*.009) for l in range(25))
                rows.append(row)
                if k:
                    p.bridge(rows[-2],row,'iron' if side<0 else 'nickel',False,True,side<0)
            layers.append(rows)
        a0,a1=layers
        p.bridge(a0[-1],a1[-1],'tin',False,True,True)
        p.bridge(a0[0],a1[0],'iron',False)
        for j in (0,24):
            p.bridge([a0[k][j] for k in range(7)],[a1[k][j] for k in range(7)],'monel',False,True,j==0)
        # Dark rolled protection at the free edges, plus numbered witness bars.
        p.pipe([surf(l/12-1,1,-.002)+.005*Y for l in range(25)],.0053,'graphite',6)
        for j in range(i+1):
            u=.078*(j-i*.5)
            p.plate([surf(u+du,f,.0096) for du,f in [(-.023,.76),(.023,.76),(.023,.90),(-.023,.90)]],
                    spoke(a)*.0006,'graphite')
        # Short alignment teeth in the three spaces between guides.
        w=spoke(a+pi); t=spoke(a+1.5*pi)
        q=PORT+.565*w-Y*.838
        p.box(q,(.08,.067,.166),'nickel',(w,Y,t),.009)
        p.box(q-.032*w-.012*Y,(.022,.052,.065),'iron',(w,Y,t),.004)
        for s in (-1,1):
            p.rod(q+s*t*.051-.029*Y,q+s*t*.051-.035*Y,.007,'graphite',8)
    p.finish()

def hatch():
    p=Part('closed_pressure_door')
    p.rod(dock(0,.325,0),dock(0,.552,0),.414,'thermal',72)
    p.ring(PORT,-Y,.54,.57,.381,.399,'seal',72)
    p.turn(PORT,-Y,[(.546,.383),(.56,.383),(.564,.38),(.564,.372),(.546,.37)],'nickel',72)
    # Laminate pad compressed at the centre and the handle shoes.
    for i in range(14):
        r=.011+.028*i
        row=[]
        for j in range(64):
            a=tau*j/64
            x,z=r*cos(a),r*sin(a)
            q=hypot(abs(x)-.076,z-.272)
            folds=.002*sin(x*64+4*sin(21*z))*sin(11*r)+.0025*sin(12*a+6*r)*r
            pinch=exp(-q*21)*(.012+.006*cos(12*atan2(z-.272,abs(x)-.076)))
            row.append(dock(x,.573-.017*(r/.368)**9+folds-pinch,z))
        cur=p.line(row)
        if i: p.bridge(prev,cur,'thermal',True,True,True)
        else: p.face(cur,'thermal')
        prev=cur
    # The operator's release, with a retaining cam and two unequal thumb stops.
    q=dock(-.214,.583,.157)
    p.rod(q+Y*.042,q,.061,'flax',24)
    p.rod(q+.001*Y,q-.028*Y,.031,'iron',16)
    p.rod(q-.025*Y,q-.033*Y,.019,'nickel',16)
    p.box(q-.029*Y,(.093,.015,.019),'monel',(spoke(.73),Y,spoke(.73+pi/2)),.005)
    for x in (-.076,.076):
        p.rod(dock(x,.544,.272),dock(x,.582,.272),.025,'nickel',16)
        p.rod(dock(x,.581,.272),dock(x,.631,.272),.013,'iron',12)
    p.rod(dock(-.089,.633,.272),dock(.089,.633,.272),.014,'nickel',16)
    p.rod(dock(-.065,.633,.272),dock(.061,.633,.272),.0153,'rim',16)
    # Interior equalisation valve parked shut.
    c=dock(.019,.576,-.258)
    p.rod(c+.03*Y,c-.017*Y,.057,'edge',24)
    p.rod(c-.009*Y,c-.031*Y,.026,'iron',16)
    p.rod(c-.026*Y,c-.036*Y,.021,'nickel',8)
    p.finish()

def target():
    # Surveyed optical field, 6 flush fiducials and 2 exactly 150 mm proud.
    p=Part('optical_target')
    coords=[(-1.164,-.321),(-1.116,-.348),(-.946,-.348),(-.905,-.325),
            (-.814,-.112),(-.799,.218),(-.832,.35),(-.916,.389),(-1.069,.389),
            (-1.127,.332),(-1.127,.206),(-1.108,.155),(-1.083,.127),(-1.082,.085),
            (-1.106,.043),(-1.164,.004),(-1.184,-.047),(-1.184,-.284)]
    p.plate([dock(x,.619,z) for x,z in coords],-.019*Y,'nickel')
    p.plate([dock(x,.637,z) for x,z in coords],-.004*Y,'white')
    for z in (-.144,.201):
        p.rod(dock(-.75,.556,z),dock(-1.06,.624,z),.027,'iron')
    points=[(-1.102,-.233),(-.961,-.236),(-.905,-.04),(-.868,.127),(-1.057,.298),(-.916,.298),
            (-1.045,-.095),(-.989,.166)]
    for i,(x,z) in enumerate(points):
        d=.642 if i<N_TARGETS-N_POSTS else .792
        if d>.7:
            p.rod(dock(x,.637,z),dock(x,.666,z),.026,'edge',16,.009)
            p.rod(dock(x,.665,z),dock(x,d,z),.009,'nickel')
            p.rod(dock(x,d-.013,z),dock(x,d,z),.039,'white',24)
            # Two axes parallax against the printed witness strokes on the plate.
            for s in (-1,1):
                p.box(dock(x+s*.065,.6414,z),(.05,.001,.013),'seal')
                p.box(dock(x,.6414,z+s*.065),(.013,.001,.05),'seal')
                p.box(dock(x+s*.045,d-.006,z),(.032,.007,.01),'seal',e=.001)
                p.box(dock(x,d-.006,z+s*.045),(.01,.007,.032),'seal',e=.001)
        p.rod(dock(x,d-.002,z),dock(x,d+.002,z),.0375,'seal',28)
        p.rod(dock(x,d+.001,z),dock(x,d+.004,z),.0125,'white',16)
        p.rod(dock(x,d+.003,z),dock(x,d+.0045,z),.008,'tin',16)
    p.box(dock(-1.097,.6415,-.319),(.076,.0017,.014),'tape')
    for x,z in ((-1.14,-.299),(-.942,-.299),(-.869,.327),(-1.1,.32)):
        p.rod(dock(x,.639,z),dock(x,.6435,z),.006,'nickel',8)
    p.finish()

def practicals():
    """Arm folds past the outside of the standoff plate. Beam stays within the port area."""
    p=Part('dock_hood')
    pt=dock(-1.267,1.752,.018)
    dest=dock(-.41,.71,.014)
    u,v,w=basis(dest-pt)
    base_pt=dock(-1.56,-.24,.375)
    pivot=dock(-1.435,.99,.28)
    top=pt-.109*w
    p.box(base_pt,(.254,.163,.26),'iron',e=.032)
    p.rod(base_pt,pivot,.047,'dustcap',10,.04)
    p.rod(base_pt+.07*Z,pivot+.037*Z,.027,'nickel',10)
    p.rod(pivot,top,.038,'monel',12)
    for q in (base_pt,pivot,top):
        p.rod(q-X*.078,q+X*.078,.072,'iron',16)
        p.rod(q-X*.087,q+X*.087,.039,'nickel',8)
    pts=curve_path([base_pt-.088*X,base_pt-.119*Y-.06*X,pivot+.05*Y-.057*X,
                    pivot-.17*Y-.141*X,top-.073*X],4)
    p.pipe(pts,.013,'graphite')
    p.turn(pt,w,[(-.144,.061),(-.066,.084),(-.044,.084),(.018,.095),
            (.018,.088,'seal'),(-.072,.071),(-.144,.047)],'iron',24)
    p.ring(pt,w,-.036,-.024,.081,.088,'nickel',24)
    p.rod(pt-.072*w,pt-.044*w,.07,'amber',24)
    p.finish()
    ld=bpy.data.lights.new('HAB_LAMP_dock','AREA')
    ld.shape='DISK'; ld.size=.118; ld.spread=radians(120)
    ld.energy=LAMP_WATTS
    ld.color=(1.,.461,.151)
    ld.cycles.max_bounces=2
    ob=bpy.data.objects.new(ld.name,ld)
    COL.objects.link(ob)
    ob.location=pt+.009*w
    ob.rotation_euler=w.to_track_quat('-Z','Y').to_euler()

def markers():
    for side,mat in MARKERS:
        p=Part('marker_'+mat)
        loc=CEN+X*3.107+Y*side*4.083+Z*.384
        w=Y*side
        p.box(loc-w*.213,(.311,.123,.24),'dustcap',e=.024)
        p.turn(loc,w,[(-.192,.106),(-.136,.117),(-.124,.116,'potting'),(-.108,.089),
                (-.037,.086,'tin'),(-.024,.097),(-.007,.097),(-.004,.081),(-.004,.069),
                (-.19,.059)],'iron',20)
        p.turn(loc,w,[(-.017,.078),(.014,.077),(.048,.068),(.069,.052),(.077,.026)],mat,24,False,True)
        for offset in (-.084,.084):
            p.rod(loc+w*.002+offset*Z,loc+w*.037+offset*Z,.010,'graphite',8)
        p.rod(loc-w*.151+X*.121,loc-w*.131+X*.121,.011,'nickel',6)
        p.finish()

def jets():
    """Four canted quads. All bells idle, heat tempering remains at two extremes."""
    for j in range(N_PODS):
        p=Part('quad_%d'%(j+1))
        ang=pi/4+j*tau/N_PODS
        w=radial(ang); t=radial(ang+pi/2)
        axes=(X,w,t)
        pt=CEN+X*2.74+4.112*w
        p.box(pt-w*.237,(.96,.19,.811),'monel',axes,.047)
        p.box(pt,(.82,.609,.74),'iron',axes,.082)
        p.box(pt+w*.28,(.65,.127,.58),'thermal' if j!=1 else 'alucloth',axes,.035)
        p.box(pt+w*.342,(.325,.027,.22),'dustcap',axes,.012)
        p.box(pt+w*.359,(.30,.014,.203),'iron',axes,.006)
        for s in (-1,1):
            q=pt+X*.255*s+t*.184
            p.rod(q+w*.336,q+w*.354,.031,'nickel',8)
            p.rod(q+w*.35,q+w*.357,.015,'graphite',6)
            # Paired local propellant pipes, secured behind the baseplate.
            end=pt-X*.844+t*s*.105-w*.301
            path=curve_path([pt-X*.376+t*s*.26-w*.045,pt-X*.527+t*s*.26-w*.039,
                             pt-X*.746+t*s*.129-w*.101,end],3)
            p.pipe(path,.029,'monel' if s==1 else 'nickel')
            p.rod(end,end+.146*w,.055,'iron',8)
            p.rod(end+.14*w,end+.168*w,.043,'rim' if s==1 else 'oxide',8)
        for i in range(JETS_PER_POD):
            d=[X,t,-X,-t][i]
            axis=(d+w*(.57 if i!=2 else .84)).normalized()
            q=pt+d*.323+w*.085
            lip='oxide' if (i==1 and j<N_HOT_LIPS) else 'nickel'
            p.turn(q,axis,[(0,.118),(.108,.118,'nickel'),(.112,.128,'tin'),(.134,.128),
                       (.143,.096),(.162,.069,'monel'),(.181,.07),(.218,.056),
                       (.264,.061),(.362,.1),(.459,.132,lip),(.511,.144,lip),(.521,.151,lip),
                       (.539,.151,lip),(.543,.144,'graphite'),(.542,.135,'seal'),
                       (.4,.1,'seal'),(.225,.038)],'iron',18)
            p.rod(q+.18*axis,q+.24*axis,.046,'seal',12)
        p.finish()


def rails():
    """Waisted hollow EVA rails. Mounted clear of the fabric for pressurised gloves."""
    # Only the two sun-facing rails have faded. The skirt rail is the hand-over point.
    anchors=GRIP_ANCHORS
    rng=random.Random(SEED+50)
    for j,(x,a,span) in enumerate(anchors):
        p=Part('glove_rail_%d'%(j+1))
        k=0 if x<-4.8 else 1
        w=radial(a)
        t=radial(a+pi/2)
        c=CEN+X*x+DRUMS[k][2]*w
        m='bleached' if j<N_WORN_RAILS else 'gold'
        grip=c+.159*w
        for side in (-1,1):
            foot=c+side*X*span*.5
            p.rod(foot-w*.059,foot+w*.032,.092,'scrim',20,.093)
            p.rod(foot+w*.031,foot+w*.038,.081,'graphite',16)
            p.rod(foot+w*.037,foot+w*.048,.077,'nickel',16,.067)
            for s in (-1,1):
                stud(p,foot+.048*w+s*.05*t,w,.012,j==1)
            p.plate([foot+x*X+y*w-.016*t for x,y in
                     [(-.047,.044),(.047,.044),(.047,.061),(.026,.139),
                      (.023,.166),(-.023,.166),(-.026,.139),(-.047,.061)]],.032*t,'monel')
            top=foot+.149*w
            p.box(top,(.062,.050,.058),'iron',(X,w,t),.009)
            p.rod(top-t*.038,top+t*.038,.012,'tin',8)
        # The bright strip is the rubbed centre of each grip, split asymmetrically.
        center=rng.uniform(-.1,.1)
        w0=span*.5
        rings=[(-w0-.049,.78,'monel'),(-w0-.044,1.08,'monel'),(-w0-.013,1.08,m),
               (-w0+.06,.99,m),(-w0+.088,.97,'rim'),(-w0+.099,.97,m),
               (center-.094,.96,m),(center+.077,.958,m),(w0-.061,1.0,m),
               (w0+.009,1.04,'monel'),(w0+.042,1.04,'nickel'),(w0+.046,.80,'nickel')]
        section=[(.013,0),(.012,.012),(.008,.017),(0,.018),(-.008,.017),
                 (-.011,.013),(-.008,0),(-.011,-.013),(-.008,-.017),(0,-.018),(.008,-.017),(.012,-.012)]
        for i,(d,scale,tag) in enumerate(rings):
            cur=p.line(grip+X*d+scale*(w*dr+t*dt) for dr,dt in section)
            if i:
                for l in range(12):
                    q=(l+1)%12
                    mat='rim' if (i==7 and l in (0,1,10,11)) else rings[i-1][2]
                    p.face([prev[l],prev[q],cur[q],cur[l]],mat,True)
            else: p.face(cur[::-1],'iron')
            prev=cur
        p.face(cur,'iron')
        if j==0:
            # Paint worn by the glove at the joint, short parallel chips along the grip.
            for n in range(19):
                d=rng.uniform(-.311,.32)
                length=rng.uniform(.005,.045)
                h=rng.uniform(-.012,.012)
                rad=.00115 if n%4 else .0017
                pos=grip+X*d+t*h+w*(.0121-.068*abs(h))
                p.rod(pos,pos+X*length+t*.0004,rad,'monel' if n%3 else 'tin',5,.00038)
            # Clevis side boss, double flat at the hinge, small cotter.
            for side in (-1,1):
                q=grip+side*w0*X-w*.012
                p.rod(q+.027*t,q+.034*t,.018,'nickel',14)
                p.rod(q+.034*t,q+.039*t,.012,'iron',6)
                p.rod(q+.038*t,q+.040*t,.004,'tin',6)
                foot=c+side*w0*X
                # Metal skirt beneath the heat barrier, hides the cut edge of the textile.
                p.turn(foot,w,[(-.013,.088),(.021,.095),(.024,.099),(.027,.099),
                               (.03,.092),(.03,.087),(-.01,.08)],'dustcap',32)
                p.turn(foot,w,[(.034,.083),(.038,.084),(.041,.08),
                               (.042,.073),(.039,.072)],'iron',32)
                for s in (-1,1):
                    stud(p,foot+.047*w+.034*s*X-.032*t,w,.010)
        p.finish()


def approach():
    for j in range(N_CAMERAS):
        p=Part('approach_mount_%d'%j)
        s=1-2*j
        a=dock(1.18,.394,s*.663)
        p.rod(a+Y*1.1,a+Y*.196,.114,'iron',12,.08)
        p.box(a+Y*.704,(.294,.214,.252),'scrim',e=.031)
        p.box(a+Y*.188,(.292,.055,.392),'monel',e=.022)
        for side in (-1,1):
            q=a+side*.176*Z
            p.box(q+Y*.066,(.104,.245,.027),'dustcap',e=.012)
            p.rod(q-.047*Z,q+.047*Z,.044,'iron',14)
            p.rod(q-.052*Z,q+.052*Z,.021,'nickel',8)
        p.pipe(curve_path([a-.118*X+.613*Y,a-.129*X+.254*Y,
                   a-.181*X+.179*Y,a-.101*X+.074*Y],3),.014,'ash')
        p.finish()
        p=Part('approach_hood_%d'%j)
        d=.321 if j else .208
        p.box(a,(.294,.20,.281),'coat',e=.032)
        p.box(a+Y*.072,(.275,.085,.217),'iron',e=.018)
        p.turn(a,-Y,[(.079,.112),(.109,.122),(.119,.111,'iron'),(.14,.108,'nickel'),
                  (.155,.107),(.173,.103),(d-.005,.113),(d,.11),(d,.102),
                  (.161,.085)],'graphite',24)
        p.rod(a-.117*Y,a-.151*Y,.092,'seal',24)
        p.rod(a-.149*Y,a-.166*Y,.062,'lens',24,.051)
        for h in (-1,1):
            p.rod(a+h*.106*X-Y*.093+.101*Z,a+h*.106*X-Y*.103+.101*Z,.009,'iron',6)
        ob=p.finish(a)
        if j==1:
            for f,angle in [(-31,3),(46,-3.8),(124,1.6),(191,1.0)]:
                ob.rotation_euler.z=radians(angle)
                ob.keyframe_insert(data_path='rotation_euler',frame=f)
            base.sync(ob,'S1')

def harnesses():
    """Two fold-back plugs and an added bonding strap, behind the docking keep-out plane."""
    p=Part('service_umbilicals')
    # Capped spare umbilicals folded against the adapter, below the contact face.
    for i in range(2):
        s=1-2*i
        d=.117+.09*i
        p.box(dock(.865,d,.021+s*.093),(.216,.071,.153),'iron',e=.014)
        bends=[(.826,-.32),(.96,-.43),(1.224,-.35),(1.301,.041),(1.194,.23),
               (1.05,.233),(.976,.063),(.967,-.031)]
        pts=curve_path([dock(x+.024*i,d+.017*sin(.82*j+1.1*i),z+.088*i) for j,(x,z) in enumerate(bends)],5)
        p.pipe(pts,.026,'graphite' if not i else 'scrim',10)
        p.rod(pts[0]+X*.044,pts[0]-X*.114,.047,'nickel',8,.063)
        p.rod(pts[-1]+Z*.008,pts[-1]-.086*Z,.045,'monel',10)
        p.rod(pts[-1]-.086*Z,pts[-1]-.105*Z,.047,'potting',12)
        for k in (8,21):
            p.rod(pts[k-1],pts[k],.032,'flax',10)
    p.box(dock(1.231,-.071,-.222),(.232,.58,.061),'iron',e=.018)
    p.box(dock(1.28,.182,-.213),(.113,.163,.149),'flax',e=.014)
    path=curve_path([dock(.677,-.075,.119),dock(.914,.21,.127),
                     dock(1.131,.282,.056),dock(1.13,.202,-.263),dock(1.18,.141,-.663)],5)
    for i,pt in enumerate(path):
        t=(path[min(len(path)-1,i+1)]-path[max(i-1,0)]).normalized()
        across=t.cross(Y).normalized()
        row=p.line(pt+across*x+Y*y for x,y in ((-.018,-.003),(.018,-.003),(.018,.003),(-.018,.003)))
        if i: p.bridge(prev,row,'nickel')
        prev=row
    p.finish()


def build():
    """Called once per set build. Mesh construction stays independent of the active layer."""
    global COL
    COL=bpy.data.collections.new('HAB')
    bpy.context.scene.collection.children.link(COL)
    palette()
    cable_jacket()
    drums()
    pressure_joint()
    taped_bridges()
    bulkhead()
    blankets()
    neck()
    neck_trim()
    root_transition()
    head_fittings()
    docking()
    guide_petals()
    hatch()
    target()
    practicals()
    markers()
    jets()
    rails()
    approach()
    harnesses()
