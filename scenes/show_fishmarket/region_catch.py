"""First Weighing | CATCH. Surface coordinates t nose→tail, a belly→dorsal.
All texture plates are generated here and packed. No runtime code.

Round two
    Fish.section and Fish.p define every feature on the flank. Keep the
    first eye on base.EYE. The local frame of the far-side fish flips y.
    plate stores the square root of linear RGB and height in A. skin and
    plate_material both read that image. The pigment alpha on the latter
    blends its shell back to the underlying flesh.
    Change bank or ice_height before changing strands. WRACK is
    draped with a BVH of the bed, ledge, large chunks and shards.
    Liquid paths conform to the skin parameterization and the collar of
    the operculum. Coordinate cheek and cover edits. Keep ICE_HITS fixed.

"""
import bpy, base, craft
import numpy as np
from mathutils import Vector as V, Euler
from math import sin,cos,pi,tau,radians,exp,asin,atan2
from random import Random

# Sub-seeds keep surface edits from changing placement and vice versa.
SEED=197610
VESSEL_SEED=185
OPER_SEED=642
RUNOFF_SEED=495
HERO_PLATE=(3264,1152)
SUPPORT_PLATE=(2560,912)
FINLETS_PER_SIDE=8
RAYS={'Caudal':21,'First dorsal':13,'Soft dorsal':10,'Anal':10,'Pectoral':14,'Pelvic':7}
TEETH=15
VEINS=11
GILL_SPECKS=17
CHEEK_BEADS=(48,19,19,19)
FROST_CLUSTERS=181
AIR_CRACKS=57
SPLASH_BEADS=13
TRAY_SLATS=8
ROOT_PACK=115
DRAIN_PACK=241
SHARD_STREAKS=145
WRACK_FORKS=3
# Counts are for the four fish in FISH order. Each phase of BARS is a
# dorsal bar before branching, blending, burial and occlusion.
BARS=(26,23,27,24)
CHUNKS,SHARDS,GRAINS=390,970,2300
FISH_BEADS=(117,54,48,42)
RUNS=(8,4,3,3)
BLOOD=(17,7,9,5)
CHIPS=(7,5,4,4)
NAILS=24
SCALES=36
FIBRES=15
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
L,R,F,B=base.CATCH_RECT
DECK=base.TOP_Z
ICE=base.ICE_Z
LX,LY,LZ=base.ICE_LIP
FISH=[ # eye, length, heading, roll, depth ratio, girth ratio, bend, vertical tail sag
    (base.EYE,.377,18,46,1.0,1.0,.027,-.013),
    ((-.265,-.307,1.000),.311,122,46,.88,.87,-.017,-.025),
    ((-.104,-.226,1.004),.356,31,34,.93,.95,.020,-.041),
    ((.106,-.380,.983),.344,190,42,.95,.86,-.006,-.040)]


def obj(name,data):
    o=bpy.data.objects.new('CATCH_'+name,data)
    coll.objects.link(o)
    return o


def mesh(name,verts,faces,mat,smooth=True,uv=None,cols=None):
    m=bpy.data.meshes.new('CATCH_'+name)
    m.from_pydata(verts,[],faces)
    if mat: m.materials.append(mat)
    if smooth: m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),bool))
    if uv is not None:
        layer=m.uv_layers.new()
        ix=np.empty(len(m.loops),np.int32)
        m.loops.foreach_get('vertex_index',ix)
        layer.data.foreach_set('uv',np.asarray(uv,dtype='f')[ix].ravel())
    if cols is not None:
        layer=m.color_attributes.new('Pigment','FLOAT_COLOR','POINT')
        layer.data.foreach_set('color',np.asarray(cols,dtype='f').ravel())
    m.update()
    return obj(name,m)


def grid(n,m,wrap=False,rev=False):
    fs=[(i*m+j,(i+1)*m+j,(i+1)*m+(j+1)%m,i*m+(j+1)%m) for i in range(n-1) for j in range(m if wrap else m-1)]
    return [f[::-1] for f in fs] if rev else fs


def solid(o,w):
    d=o.modifiers.new('Thickness','SOLIDIFY'); d.thickness=w;d.offset=-.5
    return o


def box(name,loc,dim,mat,b=.001):
    v=[V(loc)+V((i*dim[0],j*dim[1],k*dim[2]))*.5 for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    o=mesh(name,v,grid(2,4,True,True)+[(3,2,1,0),(4,5,6,7)],mat,False)
    if b:craft.bevel(o,b)
    return o


class Batch:
    def __init__(self):
        self.v=[];self.f=[];self.c=[]

    def add(self,vs,fs,col=None):
        start=len(self.v)
        self.v.extend(vs)
        self.f.extend([tuple(start+i for i in f) for f in fs])
        if col is not None:self.c.extend([(*col,1)]*len(vs))

    def put(self,name,mat,smooth=True):
        return mesh(name,self.v,self.f,mat,smooth,cols=self.c if self.c else None)

    def ell(self,p,r,axes=(X,Y,Z),n=10,k=6,col=None):
        a,b,c=(v*s for v,s in zip(axes,r))
        vs=[V(p)+c*sin(u)+(a*cos(tau*j/n)+b*sin(tau*j/n))*cos(u) for u in [pi*(i/k-.5) for i in range(1,k)] for j in range(n)]
        end=len(vs)
        vs += [V(p)-c,V(p)+c]
        fs=grid(k-1,n,True,True)
        fs.extend([(end,(j+1)%n,j) for j in range(n)])
        fs.extend([(end+1,end-n+j,end-n+(j+1)%n) for j in range(n)])
        self.add(vs,fs,col)

    def tube(self,path,r,n=6,col=None):
        vs=[]
        for i,p in enumerate(path):
            t=(path[min(len(path)-1,i+1)]-path[max(0,i-1)]).normalized()
            if not i: u=t.orthogonal().normalized()
            v=t.cross(u).normalized();u=v.cross(t).normalized()
            a=r[i] if isinstance(r,(list,tuple)) else r
            vs.extend([V(p)+(u*cos(tau*j/n)+v*sin(tau*j/n))*a for j in range(n)])
        m=len(path)
        self.add(vs,grid(m,n,True,True)+[tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))],col)


def ball(name,p,r,mat,axes=(X,Y,Z),n=24,k=14):
    b=Batch(); b.ell(p,r,axes,n,k)
    return b.put(name,mat)


def line(name,path,r,mat,n=8):
    b=Batch();b.tube(path,r,n)
    return b.put(name,mat)


def mat(name,rgb,rough=.32,metal=0,coat=.25,trans=0,bump=0,scale=620,var=0,sss=0):
    m=bpy.data.materials.new('CATCH_'+name)
    p=craft.principled(m)
    nt=m.node_tree
    for k,val in [('Base Color',(*rgb,1)),('Roughness',rough),('Metallic',metal),('Coat Weight',coat),('Coat Roughness',.119),('Transmission Weight',trans),('IOR',1.37),('Subsurface Weight',sss),('Subsurface Scale',.0012)]:
        p.inputs[k].default_value=val
    if bump:
        noise=craft._noise(nt,scale,3)
        bumpmap(m,noise.outputs[0],bump)
    if var:craft.vary(m,value=var,rough=.14,scale=68)
    return m


def bumpmap(m,height,dist,strength=.55):
    nt=m.node_tree;p=craft.principled(m)
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=strength
    b.inputs['Distance'].default_value=dist
    nt.links.new(height,b.inputs['Height'])
    for key in ('Normal','Coat Normal'):nt.links.new(b.outputs[0],p.inputs[key])


def pigment(m):
    nt=m.node_tree
    a=nt.nodes.new('ShaderNodeVertexColor');a.layer_name='Pigment'
    nt.links.new(a.outputs[0],craft.principled(m).inputs['Base Color'])
    return m


def materials():
    return dict(
      silver=mat('Guanine',(.55,.59,.57),.27,.54,.63,bump=.00010,var=.27),
      ink=mat('Midnight',(.032,.039,.041),.255,.133,.53,bump=.000154,var=.44,sss=.123),
      veil=pigment(mat('Fatty film',(.122,.126,.113),.188,.041,.5,.48,bump=.000058,sss=.061)),
      iris=pigment(mat('Tapetum',(.3,.2,.1),.39,.19,.008,bump=.000102,scale=2013)),
      veins=mat('Vascular',(.219,.067,.065),.28,.27,.55,bump=.000085,var=.23),
      speckle=mat('Chromatophore',(.063,.091,.088),.28,.41,.63,bump=.000087,var=.49),
      cornea=mat('Cornea',(.925,.972,.983),.048,0,.34,.998,bump=.000013,scale=521),
      cloud=mat('Adipose',(.687,.814,.784),.129,0,.34,.941,bump=.000035,scale=296),
      ivory=mat('Enamel',(.77,.63,.39),.31,.17,.54,sss=.11),
      cavity=mat('Recess',(.037,.006,.007),.39,.02,.249),
      red=mat('Gill',(.107,.008,.013),.29,0,.58,bump=.000211,var=.43,sss=.219),
      lip=mat('Cartilage',(.316,.178,.15),.30,.079,.56,bump=.000181,var=.33,sss=.245),
      water=mat('Brine',(.945,.993,1),.051,0,.27,.99),
      fin=mat('Membrane',(.117,.153,.136),.318,.057,.43,.371,.000136,var=.4,sss=.178),
      sail=pigment(mat('Pinna',(.051,.083,.086),.301,.031,.57,.21,.000162,684,sss=.22)),
      ray=mat('Spine',(.059,.079,.053),.332,.067,.38,.195,bump=.000133,var=.55,sss=.244),
      wood=mat('Pine',(.176,.091,.047),.48,0,.14,bump=.00045,scale=170,var=.44),
      paper=mat('Wax',(.44,.391,.28),.46,.04,.16,bump=.00011,var=.38),
      steel=mat('Nails',(.14,.112,.074),.36,.61,.23,bump=.00014,var=.46),
      frost=mat('Rime',(.58,.72,.77),.28,.03,.35,.25,.00041,313,.25),
      ice=mat('Crystal',(.55,.75,.82),.15,0,.47,.683,.00026,257,.19),
      snow=mat('Frazil',(.43,.53,.59),.39,.02,.32,.18,.0013,192,.36),
      weed=mat('Fucus',(.084,.086,.012),.29,.13,.58,.04,.00032,225,.56,.1))
# Physical dimensions in metres, smooth cubic silhouette. The eye pins the loft.
PROFILE=[(0,.002,.002,.000),(.012,.008,.006,.000),(.046,.016,.012,.000),(.108,.026,.020,.001),(.179,.035,.027,.001),(.235,.039,.030,0),(.32,.042,.033,-.002),(.405,.041,.031,-.002),(.56,.034,.024,0),(.73,.019,.014,.002),(.836,.008,.006,.003),(.878,.006,.004,.0035),(.904,.009,.003,.003)]


def interp(t):
    j=0
    while j<len(PROFILE)-2 and t>PROFILE[j+1][0]:j+=1
    w,a,b,d=PROFILE[max(j-1,0)],PROFILE[j],PROFILE[j+1],PROFILE[min(j+2,len(PROFILE)-1)]
    k=b[0]-a[0];u=(t-a[0])/k
    return [a[h]+(b[h]-a[h])*(3-2*u)*u*u +k*u*(1-u)*((1-u)*(b[h]-w[h])/(b[0]-w[0])-u*(d[h]-a[h])/(d[0]-a[0])) for h in (1,2,3)]


class Fish:
    et=.106;ea=.217
    def __init__(self,i):
        self.i=i
        self.eye,self.l,ang,roll,self.h,self.g,self.bend,self.sag=FISH[i]
        self.eye=V(self.eye)
        a,r=radians(ang),radians(roll)
        self.x=V((cos(a),sin(a),0))
        self.side=Z.cross(self.x)
        self.sign=1 if i%2==0 else -1
        self.y=self.side*(self.sign*cos(r))+Z*sin(r)
        self.n=self.x.cross(self.y)*self.sign
        self.o=V((0,0,0))
        self.o=self.eye-self.p(self.et,self.ea,.0015)
        self.name=['Skipper','Cinder','Azure','Dredge'][i]+' '

    def section(self,t):
        h,g,b=interp(t)
        c=self.o+self.x*(self.l*t)+self.y*b+self.side*(self.bend*t*t*sin(3*t)) + Z*(self.sag*t**1.6)
        return c,h*self.h,g*self.g

    def p(self,t,a,d=0):
        c,h,g=self.section(t)
        return c+self.y*((h+d)*sin(a))+self.n*((g+d)*cos(a))

    def frame(self,t,a):
        u=(self.p(t+.0005,a)-self.p(max(0,t-.0005),a)).normalized()
        v=self.p(t,a+.005)-self.p(t,a-.005)
        n=u.cross(v).normalized()*self.sign
        return u,n.cross(u),n

    def body(self):
        m=88 if not self.i else 58
        n=203 if not self.i else 127
        vs=[];uv=[]
        for i in range(n):
            t=.904*i/(n-1);c,h,g=self.section(t)
            for j in range(m):
                a=(j/m-.25)*tau
                vs.append(c+self.y*(h*sin(a))+self.n*(g*cos(a)))
                uv.append((t,asin(sin(a))/pi+.5))
        mesh(self.name+'skin',vs,grid(n,m,True,self.sign<0)+[tuple(range(m)),tuple(reversed(range((n-1)*m,n*m)))],skin(self),uv=uv)

    def head(self):
        orbit(self)
        gill_plates(self)
        mandible(self)
        gill_details(self)


def shade(*cols):
    return (*[max(0,v) for v in sum(cols,V((0,0,0)))],1)


def plate_material(f,image):
    # At every buried edge transfer the original skin chromatophores to the new surface.
    m=mat(f.name+' nacre',(.43,.42,.4),.28,.236,.57,sss=.217)
    nt=m.node_tree;bs=craft.principled(m)
    tex=nt.nodes.new('ShaderNodeTexImage');tex.image=image;tex.extension='EXTEND'
    sq=nt.nodes.new('ShaderNodeVectorMath');sq.operation='MULTIPLY'
    for k in (0,1):nt.links.new(tex.outputs[0],sq.inputs[k])
    vertex=nt.nodes.new('ShaderNodeVertexColor');vertex.layer_name='Pigment'
    n1=craft._noise(nt,238,5).outputs[0]
    n2=craft._noise(nt,2085,2).outputs[0]
    n3=craft._noise(nt,72,4).outputs[0]
    dark=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',n1,.931),craft._math(nt,'MULTIPLY',n2,.871))
    chrome=craft._mix_color(nt,craft._math(nt,'MULTIPLY',n3,.79),(.65,.875,1.),(.993,.845,.795))
    mix=nt.nodes.new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=1
    nt.links.new(chrome,mix.inputs[1]);nt.links.new(vertex.outputs['Color'],mix.inputs[2])
    tint=craft._mix_color(nt,vertex.outputs['Alpha'],sq.outputs[0],mix.outputs[0])
    mod=nt.nodes.new('ShaderNodeMixRGB');mod.blend_type='MULTIPLY'
    mod.inputs[0].default_value=1
    nt.links.new(tint,mod.inputs[1])
    nt.links.new(craft._math(nt,'ADD',dark,.022),mod.inputs[2])
    nt.links.new(mod.outputs[0],bs.inputs['Base Color'])
    height=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',n1,.24),craft._math(nt,'MULTIPLY',n2,.141))
    bumpmap(m,craft._math(nt,'ADD',height,tex.outputs[1]),.000246,.61)
    nt.links.new(craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',n3,.502),.091),bs.inputs['Roughness'])
    bs.inputs['Thin Film IOR'].default_value=1.389
    nt.links.new(craft._math(nt,'MULTIPLY',n1,760.),bs.inputs['Thin Film Thickness'])
    f.plate_mat=m


def facial(f,label,vs,fs,cs):
    uv=[]
    for p in vs:
        t=max(.0001,(p-f.o).dot(f.x)/f.l)
        c,h,g=f.section(t)
        a=atan2((p-c).dot(f.y)/h,(p-c).dot(f.n)/g)
        uv.append((min(.208,t),.5+a/pi))
    o=mesh(f.name+label,vs,fs,f.plate_mat,uv=uv,cols=cs)
    # Feather normals where the shell slips back into the skin. Keep
    # the free edge proud, especially at the aperture and mouth.
    normals=[]
    for vertex,(t,a),c in zip(o.data.vertices,uv,cs):
        n=vertex.normal.copy()
        if c[3]<.78:
            loft=f.frame(t,(a-.5)*pi)[2]
            if n.dot(loft)>.11:
                n=n.lerp(loft,smooth01((.78-c[3])/.68)*.948).normalized()
        normals.append(n)
    o.data.normals_split_custom_set_from_vertices(normals)
    return o


def gill_details(f):
    rng=Random(VESSEL_SEED+f.i*4)
    # hairlike blood vessels, pigmented pores and streaks in the nacre
    cap=Batch();flakes=Batch();blood=Batch();dew=Batch();pores=Batch()
    for k in range(VEINS):
        a=rng.uniform(.075,.32)
        b=rng.uniform(.017,.133)
        q=a
        mark=[]
        for j in range(11):
            q+=rng.uniform(-.008,.012)
            t,u,d=cover(f,0,q,b+.023*j)
            mark.append(f.p(t,u,d+.000023))
        rounded=[mark[0]]
        for a0,a1 in zip(mark[:-1],mark[1:]):
            rounded.extend([a0.lerp(a1,.25),a0.lerp(a1,.75)])
        rounded.append(mark[-1])
        r0=[.000113*(1-j/12)*rng.uniform(.64,1.18) for j in range(11)]
        cap.tube(rounded,[r0[j//2] for j in range(22)],5)
    for j in range(360 if not f.i else 146):
        q=rng.uniform(.06,.925);w=rng.uniform(.031,.84)
        t,a,d=cover(f,int(j%5==0),q,w)
        p=f.p(t,a,d+.000021)
        u,v,n=f.frame(t,a)
        r=.000061+rng.random()**3*.000173
        if j%3:pores.ell(p,(r*1.34,r,r*.31),(u,v,n),5,3)
        else:flakes.ell(p,(r*2.78,r*.82,r*.23),(u,v,n),5,3)
    for j in range(GILL_SPECKS):
        t,a,d=cover(f,0,rng.uniform(.13,.235),rng.uniform(.01,.12))
        r=.00012+.00061*rng.random()**3
        blood.ell(f.p(t,a,d+.0001),(r,r*.72,r*.53),f.frame(t,a),7,5)
    for j in range(CHEEK_BEADS[f.i]):
        q=rng.uniform(.102,.904)
        w=rng.uniform(.03,.78)
        t,a,d=cover(f,j%2,q,w)
        r=.00028+.00149*rng.random()**3
        dew.ell(f.p(t,a,d+.000092),(r,r*1.21,r*.896),f.frame(t,a),10,6)
    cap.put(f.name+'Capillaries',M['veins'])
    pores.put(f.name+'Gill pepper',M['speckle'])
    flakes.put(f.name+'Opalescent flecks',M['silver'])
    blood.put(f.name+'Gill stain',M['red'])
    dew.put(f.name+'Cheek dew',M['water']).visible_shadow=False


def orbit(f):
    """The circumorbital fold meets the eye tangent; iris lies just under
    a separate aspheric corneal surface. Pigment spokes are radial."""
    rng=Random(SEED+91*f.i)
    u,v,n=f.frame(f.et,f.ea)
    v*=f.sign
    e=f.eye
    s=f.h*(1.,.914,.867,1.023)[f.i]
    m=232 if f.i==0 else 142
    # Asymmetric vitreous surface and true limbus, with adipose lid wrapping to skull

    def point(t,r,d):
        return e+(u*(cos(t)*r)+v*(sin(t)*r*(.899,.846,.944,.913)[f.i])+n*d)*(.001*s)
    # A dark, not quite central lens and a broken rim of guanine.
    layers=[(.008,.69), (3.79,.69),(4.81,.62),(5.05,.66),(5.19,.693),
            (5.34,.694),(5.64,.72),(6.22,.704),(6.94,.63),(7.37,.52),
            (7.94,.426),(8.26,.34),(8.51,.16),(8.74,-.16),(9.13,-.35)]
    palette=[(.001,.002,.005),(.002,.004,.009),(.006,.011,.016),(.011,.025,.028),
             (.036,.037,.021),(.38,.283,.107),(.63,.556,.287),(.322,.292,.17),(.61,.665,.631),
             (.75,.768,.68),(.406,.477,.466),(.112,.18,.201),(.064,.075,.081),(.017,.02,.023),(.009,.009,.012)]
    vs=[];cols=[]
    def outline(t):
        return .22*sin(t*3+.4*f.i)+.16*cos(2*t+f.i)+.079*cos(7*t+f.i)+.049*sin(t*11)
    for i,(r,d) in enumerate(layers):
        for j in range(m):
            t=tau*j/m
            stria=.134*sin(21*t+f.i+.044*i)+.109*cos(39*t+.33*i+f.i)+.086*sin(63*t-1.7)
            fleck=.83+.12*sin(6*t+f.i)+stria+rng.uniform(-.29,.34)
            if sin(t*11+.42*f.i)+sin(t*19-.38*i)>.98:fleck*=.29
            c=V(palette[i])
            if i>=4:
                c*=max(.076,fleck)
                c=c.lerp(V((.122,.169,.147)),max(0,.18+.145*cos(4*t+f.i)))
                c=c.lerp(V((.026,.061,.087)),smooth01(.27+.79*sin(t-.26+.36*f.i)+.13*cos(t*5))*.948)
                c=c.lerp(V((.263,.142,.036)),max(0,cos(t*2+f.i)*.42))
                c=c.lerp(V((.092,.033,.015)),max(0,.67*cos(t*3.4+.7*i)*cos(t+f.i))*(i>9))
                if i in (6,7,8,9,10) and rng.random()<.085:c*=rng.uniform(.14,.47)
            else:
                c+=V((.001,.003,.005))*smooth01(r/5.)
            if i<4:c*=.38
            if f.i==3:c+=V((.01,.018,.019))
            x=r+outline(t)*(r/8.7)
            fade=smooth01(r/3.9)*smooth01((8.41-r)*.556)
            offset=((-.55,.31),(.74,-.53),(-.21,-.71),(.46,.32))[f.i]
            # Small anterior pear notch where the pigment stops.
            notch=max(0,-cos(t-.119+.083*f.i))**22
            x+=fade*((.79,.58,1.01,.46)[f.i]*notch+.16*sin(t*3-.55)+.099*sin(t*5+f.i)+.127*cos(t*2+f.i))
            x+=(.042*stria*smooth01(r/5.) if i<5 else stria*.264)
            x+=fade*((-.19,.09,-.43,.32)[f.i])
            vs.append(point(t,x,d+(.047 if i>4 else .002)*sin(6*t+.3*i)*min(1,r/4))+(offset[0]*u+offset[1]*v)*(.001*fade*s))
            cols.append(shade(c))
    mesh(f.name+'Iris',vs,grid(len(layers),m,True,f.sign<0),M['iris'],cols=cols)
    vs=[]
    for k in range(19):
        theta=(k+.01)/18*1.04
        r=10.36*sin(theta)
        for j in range(m//2):
            t=tau*j/(m//2)
            rr=r+.64*outline(t)*sin(theta)**3
            vs.append(point(t,rr,-.39+8.27*(cos(theta)-cos(1.04))+(.17*cos(2*t)-.08*sin(3*t))*sin(theta)**2))
    o=mesh(f.name+'Cornea',vs,grid(19,m//2,True,f.sign<0)+[tuple(range(m//2))],M['cornea' if f.i!=3 else 'cloud'])
    o.visible_shadow=False
    # Soft crescent of the fatty ocular membrane, asymmetric on the four eyes
    vs=[];cs=[]
    for i in range(8):
        q=i/7
        for j in range(m):
            t=tau*j/m
            fossa=1.37+.41*sin(t*3+f.i)+.117*cos(t*7+f.i)+.051*cos(t*17)+.38*cos(t+f.i)
            radius=8.887+.24*outline(t)-(.421+fossa*(1+.09*f.i)*cos(t+.13)**4+.21*sin(t*2+f.i))*q
            theta=asin(radius/10.36)
            vs.append(point(t,radius,-.14+8.27*(cos(theta)-cos(1.04))+(.169*cos(2*t)-.08*sin(3*t))*sin(theta)**2+.052*sin(t*11+q*4)))
            c=V((.174,.231,.226)).lerp(V((.459,.447,.342)),smooth01(-sin(t)*.74+.12*sin(t*6)))
            if sin(t)>.34:c*=.37
            if i==6:c*=.54
            cs.append((*shade(c*rng.uniform(.52,1.22))[:3],.98-.646*q+.058*sin(t*9)))
    mesh(f.name+'Adipose lid',vs,grid(8,m,True,f.sign>0),M['veil'],cols=cs).visible_shadow=False
    # A fleshy sleeve tapers back onto the actual loft, rounded shoulder above eye
    vs=[];cols=[]
    for k,q in enumerate((0,.13,.21,.26,.31,.43,.6,.82,1.)):
        for j in range(m):
            t=tau*j/m
            h=sin(t);w=cos(t)
            r=8.35+.76*outline(t)+.239*cos(t)+.05*sin(t*11)
            rim=point(t,r,.392+.211*sin(3*t+f.i)-.12*w)
            dest=f.p(f.et+(.045+.014*cos(t*2)+.003*sin(7*t))*w,.224+(.67-.032*cos(t*2)+.041*sin(t*5))*h,-.00103)
            thick=.48+.34*h+.19*sin(t*3+f.i)+.064*sin(t*9)+.178*cos(2*t+.71*f.i)
            vs.append(rim.lerp(dest,q)+n*(.00131*thick*sin(pi*q**.77)+.000119*sin(q*6*pi+.423*sin(6*t))))
            light=max(0,min(1,.34-1.32*h+.23*cos(t*4)))
            basec=V((.012,.026,.041)).lerp(V((.528,.529,.411)),light)
            if k<=2:
                basec=V((.011,.016,.023))*(1+light)
                basec=basec.lerp(V((.253,.225,.154)),smooth01(-.18-.55*h+.24*cos(t*5+f.i)+.42*sin(t*2)+.27*k))
                basec=basec.lerp(V((.151,.041,.028)),smooth01(.14-.42*h+.39*sin(t*7+.14*k)+.18*cos(t*3+.39*f.i))*.61)
            elif k in (3,4):basec=basec.lerp(V((.089,.071,.039)),.45+.28*sin(4*t+f.i))
            elif k==5:basec=basec.lerp(V((.36,.29,.17)),.33)
            cols.append((*shade(basec*rng.uniform(.68,1.21))[:3],1.-smooth01((q-.19)/.54)))
    facial(f,'Eye fold',vs,grid(9,m,True,f.sign<0),cols)


def cover(f,j,q,w):
    # w runs forward from the free edge toward the hinge
    a=(-1.34+2.39*q) if j==0 else (-.931+1.86*q)
    a+=w*(.081-.129*q)
    t0=(.235-.043*(a+.016)**2-.0029*cos(7*a)+.006*sin(3*a)) if j==0 else (.174-.037*(a-.013)**2+.003*sin(6*a))
    # A broad shoulder, inset hinge, then sweep under into the branchial opening.
    if not j:
        t0+=.0061*sin(q*11.6+f.i*.9)-.014*exp(-((q-.667)/.098)**2)+.0043*sin(q*24+1.14*f.i)
    else:t0-=.009*exp(-((q-.36)/.123)**2)+.0033*cos(15*q+.81*f.i)
    extent=(.079 if j==0 else .039)*(.7+.3*sin(q*pi))
    depth=(.00213 if j==0 else (.00184 if f.i==0 else .00128))*max(0,sin(pi*q))**.72
    depth*=.957+.186*cos(q*12+f.i)+.113*sin(17*q+f.i)
    if not j:depth+=.00111*exp(-((q-.296)/.194)**2)
    else:depth-=.000362*exp(-((q-.534)/.26)**2)
    d=depth*(1-w**1.43)-.00056*w+.00016*sin(a*27+w*4)*sin(pi*w)+.000097*cos(41*a+12*w)*sin(pi*w)
    d+=.00034*sin(14*q-3*w+f.i)*sin(pi*w)+.00023*cos(44*q+5*w)*sin(pi*w)
    if not j:d-=.000334*exp(-((q-.237-w*.171)/.027)**2)*max(0,1-w)
    d-=.00046*(1-w)**11
    # Blend the closed upper end of the gill back under the adjacent skin.
    if not j:d-=.00086*smooth01((q-.546)*3.37)*(1-w)**3
    return t0-w*extent+.00093*sin(q*29+w*4)+.00059*sin(q*73-w*2),a,d


def gill_plates(f):
    rng=Random(OPER_SEED+f.i)
    for j in range(2):
        n,m=(76,21) if not f.i else (44,15)
        vs=[];cs=[];rim=[];gill=[];width=[]
        for i in range(n):
            q=i/(n-1)
            t,a,d=cover(f,j,q,0)
            reveal=.00013+.00052*exp(-((q-.296)/.167)**2)
            gill.append(f.p(t+(.0031-.0043*smooth01((q-.44)*3.44) if not j else .0001),a,reveal if not j else .00003))
            width.append((.000036 if j else .000066)+(.00025 if j else .00123)*sin(q*pi)**.63*(1.06-.71*q)*(.83+.22*sin(q*43+f.i)+.146*sin(81*q+2*f.i)))
            rim.append(f.p(t,a,d-.00006))
            for k in range(m):
                w=k/(m-1)
                t,a,d=cover(f,j,q,w)
                vs.append(f.p(t,a,d))
                # fine brush in silver plate and flush of the underlying dark gills
                h=min(1,max(0,.364+a*1.69+.139*cos(w*6)+.067*sin(q*28+w*3)))
                c=V((.526,.573,.61)).lerp(V((.021,.087,.119)),h)
                c=c.lerp(V((.278,.092,.067)),max(0,(.35-q)*1.8)*(1-w))
                c=c.lerp(V((.071,.165,.204)),max(0,.27*cos(q*12-w*2+.5)))
                c=c.lerp(V((.39,.306,.15)),max(0,.23*cos(q*34+w*7)))
                if k==0:c*=.68+.21*sin(q*7.1)
                if k==1:c*=1.11+.21*sin(q*15.4)
                c=c.lerp(V((.135,.296,.371)),max(0,.21*sin(17*q+4*w)))
                c=c.lerp(V((.268,.038,.052)),max(0,.79-3.51*abs(q-.227)-1.79*w))
                c=c.lerp(V((.356,.181,.073)),max(0,.43*cos(38*q-4*w+.61*sin(w*5))+(.12 if j else .017)))
                # Soft auroral marks within the opercular bone, more pink at the margin.
                c=c.lerp(V((.281,.108,.123)),.58*exp(-((q-.244-w*.167)/.042)**2))
                c=c.lerp(V((.106,.146,.179)),.77*exp(-((q-.402+w*.119)/.028)**2))
                c=c.lerp(V((.523,.462,.305)),max(0,.43*cos(q*91-w*11+f.i*2.11))*(.34+.65*w))
                c*=1.+.069*sin(148*q+7*w)+.074*sin(85*q-12*w)
                blend=(1-smooth01((w-.32)*1.64))*(.93-.37*j)*(.89+.11*sin(14*q+w))
                cs.append((*shade(c*rng.uniform(.789,1.19))[:3],blend))
        facial(f,'Operculum',vs,grid(n,m,False,f.sign<0),cs)
        # Return edge; dark red slit and partial branchiostegal filaments
        edge=[p.lerp(gill[k],.91) for k,p in enumerate(rim)]
        o=mesh(f.name+'Bevel of gill',rim+edge,grid(2,n),M['red' if not j else 'speckle'])
        if not j:
            o.data.materials.append(M['speckle'])
            for k,face in enumerate(o.data.polygons):
                if k>n*(.488+.059*sin(f.i)):face.material_index=1
        line(f.name+'Gill arch',gill,[r*max(.121,1.-1.46*smooth01((k/n-.368)*4.79)) for k,r in enumerate(width)],M['ink' if j else 'red'])
        line(f.name+'Serration',rim,[w*.165 for w in width],M['silver'],6)
        # Blood sits just behind the translucent free edge where the slit opens.
        if not j:
            path=[];size=[]
            for k in range(37):
                q=.179+.234*k/36
                t,a,d=cover(f,0,q,0)
                path.append(f.p(t+.0031+.00046*cos(k*.54),a,.00064+.00019*sin(k*.669)))
                size.append((.00049+.000141*cos(k*.72)+.000116*sin(k*1.773))*sin(pi*k/36)+.000019)
            line(f.name+'Blood under gill',path,size,M['red'],7)

    # a crescent of exposed red filaments set in the lower aperture
    red=Batch()
    for h in range(21):
        q=.133+.0105*h
        t,a,d=cover(f,0,q,0)
        red.tube([f.p(t-.001,a,d*.5),f.p(t+.003,a+.016,.00073),f.p(t+.0079+.0031*sin(h*.831),a+.03+.009*sin(h*2.12),.00005)],[.00022,.00039,.0001],5)
    red.put(f.name+'Lamellae',M['red'])


def mandible(f):
    rng=Random(SEED+f.i*29)
    n=64
    opening=(.092,.195,.047,.075)[f.i]

    def lip(q,k,off=0):
        t=.001+q*(.132,.136,.121,.144)[f.i]
        bend=(.469,.548,.482,.413)[f.i]
        a=-.084-bend*q+.057*sin(pi*q)-(.051,.022,.035,.018)[f.i]*sin(pi*q*2.2)
        a+=.042*q**6+.011*sin(q*18+f.i)*q-.027*exp(-((q-.821)/.157)**2)
        a+=k*.007*sin(22*q+f.i)+.0036*sin(q*41+k*.67+f.i)
        gape=((.054,.066,.041,.059)[f.i]+opening*(1-q)**1.12)*max(0,1-q**9)
        a+=k*gape*.688
        set_in=.00087*smooth01((q-.81)/.19)
        p=f.p(t,a,.00138*(1-q**5)+.00016+off+.000124*sin(q*26+f.i)-set_in)
        if k<0:p-=f.x*((.0021,.0034,.001,.0014)[f.i]*(1-q)**3)
        return p
    top=[];bot=[];gape=[];w=[]
    for i in range(n):
        q=i/(n-1)
        top.append(lip(q,1));bot.append(lip(q,-1))
        gape+=[lip(q,k,-.00064) for k in (-1,-.5,0,.5,1)]
        w.append(.00106*(.75+.22*sin(q*14.8+.7*f.i)+.095*cos(q*71.5+f.i)+.039*cos(q*118.17))*(1-.83*q**6))
    mesh(f.name+'Gape',gape,grid(n,5),M['cavity'])
    for sg,key,track in ((1,'ink',top),(-1,'lip',bot)):
        line(f.name+'Lip',track,w,M[key],9)
        vs=[];cols=[]
        for i in range(n):
            q=i/(n-1)
            for j in range(9):
                h=j/8
                a=-.12-.51*q-.08*sin(q*6.3)
                a+=sg*(.342 if sg>0 else 1.44)
                t=.004+.149*q
                p=track[i].lerp(f.p(t,a,-.00084),h)
                bulge=.00153 if sg>0 else .0054+.0018*q
                p+=(f.n+f.y*(sg*.88))*bulge*(1-q**4)*sin(pi*h)*(.994+.084*sin(q*17+f.i))
                p+=f.x*.0034*h*q
                p-=f.n*(.00135*h*smooth01((q-.716)*3.53))
                vs.append(p)
                c=V((.39,.361,.282) if sg>0 else (.517,.507,.43))
                if sg>0:c=c.lerp(V((.045,.061,.071)),h)
                if j in (0,1):c=c.lerp(V((.239,.103,.077)),.58)
                if sg<0:c=c.lerp(V((.185,.097,.078)),max(0,.47*sin(27*q+3*h)+.08*sin(67*q)))
                if sg>0:c=c.lerp(V((.027,.043,.044)),.52*exp(-((q-.67)/.21)**2))
                c=c.lerp(V((.068,.047,.033)),.56*exp(-((h-.29)/.071)**2))
                alpha=(1-smooth01(h*1.26))*(1-smooth01((q-.57)*2.71))
                cols.append((*shade(c*(.92+.21*cos(h*13))*rng.uniform(.84,1.19))[:3],alpha))
        facial(f,'Maxilla' if sg>0 else 'Dentary',vs,grid(n,9,False,f.sign*sg<0),cols)
        line(f.name+'Lip water',[lip(i/(n-1),sg,.00091) for i in range(n)],[r*.273 for r in w],M['water'],5)
    # A pale folded hinge of the maxilla, sweeping back from the lips.
    vs=[];cols=[]
    for j in range(54):
        q=j/53
        t=.081+q*.079
        a=-.352-.27*q+.047*sin(q*5.3+f.i*.742)
        for k in range(10):
            h=k/9
            a0=a-h*(.246+.132*q+.044*sin(q*8))
            d=(-.00077+.00151*sin(pi*h)**.72)*sin(pi*q)**.6+.00058*sin(2*pi*h)*sin(pi*q)-.00019
            vs.append(f.p(t+.004*sin(pi*h),a0,d))
            c=V((.464,.394,.254)).lerp(V((.114,.088,.083)),.44+.34*sin(h*7.11+.25*cos(q*8)))
            c=c.lerp(V((.577,.563,.536)),.23+.194*sin(27*q+f.i))
            cols.append((*shade(c*rng.uniform(.79,1.11))[:3],.81*sin(pi*q)**.5*sin(pi*h)**.51))
    facial(f,'Fold of jaw',vs,grid(54,10,False,f.sign>0),cols)
    # Fine filaments of slime bridging the open part of the mouth
    slime=Batch()
    for j in range(4):
        q=(.19,.347,.721,.78)[j]+.031*sin(j*17+f.i)
        p=lip(q,1,.000308);b=lip(q+.009*cos(f.i+j),-1,.00028)
        path=[p.lerp(b,k/7)-f.x*(.000129*sin(pi*k/7)) for k in range(8)]
        slime.tube(path,[.000053+.000211*(abs(k/3.5-1))**3 for k in range(8)],6)
    slime.put(f.name+'Mouth threads',M['water']).visible_shadow=False
    # pointed little jaw denticles, nostrils and paired pores
    teeth=Batch()
    for j in range(TEETH):
        q=.127+j*.038
        p=lip(q,1,-.00022)
        teeth.tube([p,p.lerp(lip(q,-1,-.00031),rng.uniform(.32,.61))+f.x*.00038],[.000276,.000041],5)
    teeth.put(f.name+'Teeth',M['ivory'])
    for t,a,r in [(.053,.37,.00081),(.062,.412,.00058),(.038,.263,.00022),(.036,.512,.00029),(.147,-.44,.00033),(.146,-.39,.00025)]:
        p=f.p(t,a,.00028);u,v,w=f.frame(t,a)
        ball(f.name+'Pore',p,(1.23*r,r*.617,r*.233),M['cavity'],(u,v,w),14,6)
        path=[p+(1.24*u*cos(k*tau/20)+.617*v*sin(k*tau/20))*r for k in range(21)]
        line(f.name+'Narial fold',path,[.183*r*(1+.64*sin(tau*k/20)) for k in range(21)],M['speckle'],6)
    for j in range(2):
        t=.173+.271*j+.022*rng.random()
        a=-.874+.236*j
        line(f.name+'Nick',[f.p(t+i*.0015,a+.009*i+.012*sin(i*2),.00039) for i in range(6)],[.00004,.00027,.00035,.00018,.00011,.00003],M['red'],6)

# The paired chromatophore / microrelief maps are generated analytically in
# surface space. A small perturbed lattice of overlapping scallops follows the
# lateral line. Bulk of variations live at .15, 1, 6 and 32 mm.


def clamp(x):
    return np.clip(x,0.,1.)


def smooth(x):
    x=clamp(x)
    return x*x*(3-2*x)


def plate(f):
    w,h=HERO_PLATE if f.i==0 else SUPPORT_PLATE
    rng=np.random.default_rng(SEED+f.i*871)
    u=(np.arange(w,dtype='f')[None,:]+.5)/w
    v=(np.arange(h,dtype='f')[:,None]+.5)/h
    a=(v-.5)*pi

    def field(nx,ny):
        # value noise with smooth interpolation, normalized to ~ unit variance
        z=rng.standard_normal((ny+1,nx+1),dtype='f')
        x=u*nx;y=v*ny
        ix=x.astype(np.int32);iy=y.astype(np.int32)
        sx=smooth(x-ix.astype('f'));sy=smooth(y-iy.astype('f'))
        c=z[:,ix[0]]*(1-sx)+z[:,ix[0]+1]*sx
        return (c[iy[:,0]]*(1-sy)+c[iy[:,0]+1]*sy)*1.26

    def fade(im,b,q):
        f=q[:,:,None]
        if type(b)==tuple:b=np.array(b,dtype='f')
        return im+(b-im)*f
    broad=field(12,6);buff=field(43,13);fine=field(158,66)
    fleck=field(379,137);grain=rng.standard_normal((h,w),dtype='f')
    # thin longitudinal iridescence, blue-black crown, lead-grey shoulder
    sheen=field(9,53)
    y=a+.022*broad+.012*buff+.008*fine+.004*fleck
    head=smooth((.213-u-.034*a*a+.004*buff+.0014*fine)*200)
    body=1-head
    rgb=np.full((h,w,3),(.58,.536,.477),dtype='f')
    rgb=fade(rgb,(.551,.576,.613),smooth((y+.92)*2))
    rgb=fade(rgb,(.342,.334,.411),smooth((y+.51)*2.36))
    rgb=fade(rgb,(.521,.534,.523),smooth((y+.296)*5.2))
    rgb=fade(rgb,(.086,.211,.246),smooth((y+.047)*7.8))
    rgb=fade(rgb,(.019,.093,.14),smooth((y-.04)*4.0))
    rgb=fade(rgb,[(.031,.153,.115),(.089,.147,.06),(.021,.079,.128),(.053,.124,.154)][f.i],smooth((y-.187)*3.3))
    rgb=fade(rgb,(.013,.031,.052),smooth((y-.855)*1.37))
    # Strong-walled bands that fork and fade abruptly above the silver line
    phase=(u-.21)*BARS[f.i]/.665
    mod=(.192*np.sin(a*8.13+9*u+f.i)+.118*np.sin(a*14.1+32*u+f.i*1.64)+.31*a+
         .206*field(18,5)+.082*field(70,18)+.024*fine+.012*fleck)
    shape=np.cos(tau*(phase+mod))
    fork=np.cos(tau*(phase*1.08-mod*.68+.43+buff*.04))
    shape=np.maximum(shape,fork-smooth(.76+field(14,6)*.62)*1.7)
    foot=.132+.081*field(32,3)+.17*smooth(-.68+1.1*field(38,6))
    stripe=smooth((shape-.135-.247*buff-.156*fine-.066*fleck)*2.82)*smooth((y-foot)*27)*smooth((u-.203)*61)*smooth((.88-u)*25)
    rgb=fade(rgb,(.004,.009,.019),stripe*.962)
    # Broken fine lateral sensory ridge, low yellow/blue interference ribbons
    arch=.031+.046*np.cos(8.1*(u-.223))-.076*np.sin(u*5.6)+.013*np.sin(u*27)
    lat=a-arch+.005*buff+.002*fine
    sensory=np.exp(-np.square(lat*84))*body
    rgb=fade(rgb,(.022,.047,.051),sensory*.67)
    rgb+=np.exp(-np.square((lat+.020)*78))[:,:,None]*np.array((.178,.164,.084),'f')
    rgb=fade(rgb,(.38,.30,.124),np.exp(-np.square((lat+.055+.005*fine)*23))*.45*body)
    # Interference in the stacked reflective platelets. Sweeping pink and
    # yellow-green ribbons run lengthwise beneath the lateral canal.
    ribbon=lat+.127+.014*sheen+.04*broad+.005*fleck
    rgb=fade(rgb,(.495,.279,.318),.52*np.exp(-np.square(ribbon*13.4))*body)
    rgb=fade(rgb,(.187,.193,.345),.45*np.exp(-np.square((ribbon-.038)*20))*body)
    rgb=fade(rgb,(.439,.409,.193),.44*np.exp(-np.square((ribbon+.091)*17))*body)
    rgb=fade(rgb,(.344,.213,.279),smooth(.56*sheen+.17*fine+.17*broad)*smooth((-y-.173)*6)*.51*body)
    rgb=fade(rgb,(.032,.075,.159),.39*smooth(.67*buff+.35*sheen)*smooth((y-.1)*12))
    rgb=fade(rgb,(.093,.167,.065),.25*smooth(.45*broad-.531*buff)*smooth((y-.24)*8))
    # soft bruising behind the operculum
    bruise=np.exp(-np.square((u-.222+.011*buff)/.045)-np.square((a+.68+.072*fine)/.312))*(.76 if f.i!=1 else .33)
    rgb=fade(rgb,(.218,.036,.071),bruise)
    # Broad pearlescent cheek, black lacquered forehead. Do not run bars over the eye
    front=np.full((h,w,3),(.428,.455,.432),dtype='f')
    front=fade(front,(.501,.333,.295),smooth((-y-.44)*3))
    front=fade(front,(.667,.613,.554),smooth((-y-.85)*3))
    brow=y+.195*np.cos(u*20.25)+.083*buff+.031*fleck
    front=fade(front,(.071,.14,.148),smooth((brow+.192)*4.15))
    front=fade(front,(.024,.055,.059),smooth((brow-.11)*3.8))
    front=fade(front,(.008,.022,.035),smooth((brow-.45)*1.65))
    front=fade(front,(.166,.141,.053),smooth((.165-u)*17)*smooth((brow+.07)*6)*smooth((.54-brow)*4)*.5)
    # Cutaneous pigments, shot-silk over the skull and warm flush on the jaw.
    front=fade(front,(.044,.069,.114),.51*smooth(.37*broad-.14*buff+.31*sheen+.053*fine)*smooth(2.73*(brow+.51)))
    front=fade(front,(.246,.059,.071),.41*smooth(.5*buff-.38*sheen+.28*fine)*smooth((-y-.169)*3.56))
    front=fade(front,(.286,.198,.12),.56*np.exp(-np.square((brow+.125+.051*smooth(fine)) *7.1)))
    rgb=fade(rgb,front,head)
    # Pegged scale rows with offset centres, scored perimeter, brighter free margins
    q=(a+.031*broad+.012*buff+.003*fine-.038*np.sin(12*u)-.047*np.sin(4*u))*(31.5-2*f.i)
    j=np.floor(q+.5);dy=q-j
    xpos=u*f.l/(.001255+.000058*f.i)+.5*j+.176*broad+.102*buff+.031*fleck+.115*fine+.37*np.sin(24*u+.35*a)
    z=xpos+.87*dy*dy+.072*dy*buff
    dx=z-np.floor(z)
    sc=rng.uniform(-1,1,(128,512)).astype('f')[(j.astype('i')+64)%128,(np.floor(z).astype('i')+64)%512]
    seam=np.exp(-np.square((dx-.103)*9.2))
    rim=np.exp(-np.square((dx-.90)*8.3))
    # grazes stripped by haul net
    scrape=np.zeros_like(grain)
    for t0,a0 in [(.373+.021*f.i,-.31-.064*f.i),(.571-.032*f.i,.46-.2*f.i),(.685,-.514),(.453+.046*f.i,.235+.06*f.i),(.293+.039*f.i,-.555),(.322+.011*f.i,.763),(.512,-.74)]:
        r=(u-t0)*rng.uniform(42,112)
        s=(a-a0-rng.uniform(-.069,.126)*r)*rng.uniform(8,24)
        scrape+=smooth((1-r*r-s*s+.26*buff+.245*fine+.23*fleck+.33*sc)*1.7)
    # Abrasion exposes slate/violet tissue at the dark crown, salmon below.
    rgb=fade(rgb,(.417,.175,.172),scrape*.703)
    rgb=fade(rgb,(.126,.155,.198),scrape*smooth((y-.12)*6.1)*.82)
    rgb=fade(rgb,(.513,.588,.568),smooth(sc+fine*.29)*scrape*.82)
    # Shallow tow-net scores with a fine bright edge at the skin break.
    score=np.zeros_like(grain)
    for t0,a0 in ((.279,.542),(.451,-.461),(.551,.153),(.138,-.627)):
        t0+=rng.uniform(-.023,.024);a0+=rng.uniform(-.087,.087)
        region=np.s_[:,max(0,int((t0-.117)*w)):min(w,int((t0+.117)*w))]
        rv=(u[region]-t0)*rng.uniform(17,38)
        theta=rng.uniform(-.217,.243)
        for k in range(rng.integers(2,5)):
            st=(a-a0+theta*rv+(.019+.003*k)*rv*rv+.006*fine[region]+.004*fleck[region]+k*.032+rv*.009*k)*rng.uniform(82,166)
            edge=smooth((1-rv*rv*(1+.37*k)+.22*fine[region]+.26*buff[region]+.43*sc[region])*1.55)
            score[region]+=edge*(np.exp(-st*st)-.79*np.exp(-np.square(st-1.55)))
    rgb=fade(rgb,(.143,.048,.045),clamp(score)*.453)
    rgb=fade(rgb,(.751,.696,.515),clamp(-score)*.49)
    weight=smooth((u-.214+.026*a*a+.005*fine)*107)*smooth((.925-u)*22)*(1-.94*scrape)
    weight*=.16+.84*smooth((a+.912+.065*buff+.109*sheen+.058*fine)*1.55)
    weight*=clamp(.8+.117*broad+.149*buff+.17*fine+.14*sc)
    contrast=1+weight*(.257*sc+.118*rim-.19*seam+.062*dy)
    # Melanophores and mica flashes, with patches of stretched scales
    pepper=smooth((fleck+.39*grain+.3*fine-1.78)*2.2)
    contrast+=.069*broad+.083*buff+.093*fine+.099*fleck+.071*grain+.092*sheen-.671*pepper
    rgb*=np.maximum(.13,contrast[:,:,None])
    rgb[:,:,0]*=1+.105*buff+.062*sheen
    rgb[:,:,2]*=1-.07*buff-.058*broad
    rgb+=np.maximum(0,fleck+grain*.62-1.7)[:,:,None]*.062
    height=.49+weight*(.21*(dx-.5)+.119*rim-.132*seam+.089*sc)+.066*buff+.039*fine+.033*fleck+.022*grain+.088*sensory-.112*scrape-.074*score
    rgba=np.empty((h,w,4),dtype='f')
    rgba[:,:,:3]=np.sqrt(clamp(rgb))
    rgba[:,:,3]=clamp(height)
    im=bpy.data.images.new('CATCH_'+f.name+'chromatophores',width=w,height=h,alpha=True,float_buffer=False,is_data=True)
    im.alpha_mode='CHANNEL_PACKED'
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgba.ravel());im.update();im.pack()
    return im


def skin(f):
    m=mat(f.name+'pelagic',(.31,.42,.42),.273,.357,.74,sss=.071)
    nt=m.node_tree;nodes=nt.nodes;p=craft.principled(m)
    tex=nodes.new('ShaderNodeTexImage');tex.image=plate(f);tex.extension='EXTEND'
    sq=nodes.new('ShaderNodeVectorMath');sq.operation='MULTIPLY'
    for k in (0,1):nt.links.new(tex.outputs[0],sq.inputs[k])
    nt.links.new(sq.outputs[0],p.inputs['Base Color'])
    bumpmap(m,tex.outputs['Alpha'],.000254,.609)
    noise=craft._noise(nt,121,4)
    rough=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',noise.outputs[0],.52),.025)
    nt.links.new(rough,p.inputs['Roughness'])
    nt.links.new(craft._math(nt,'MULTIPLY',rough,.51),p.inputs['Coat Roughness'])
    p.inputs['Thin Film IOR'].default_value=1.305
    nt.links.new(craft._math(nt,'ADD',175,craft._math(nt,'MULTIPLY',noise.outputs[0],448)),p.inputs['Thin Film Thickness'])
    melt_film(m,.00039,f.i+1)
    plate_material(f,tex.image)
    melt_film(f.plate_mat,.000342,5+f.i)
    f.skin=m
    return m


def translucency():
    film=M['veil']
    nt=film.node_tree
    a=next(n for n in nt.nodes if n.type=='VERTEX_COLOR')
    nt.links.new(a.outputs['Alpha'],craft.principled(film).inputs['Alpha'])
    # The pupil beneath the dome has no second hard lamp image
    craft.principled(M['iris']).inputs['Specular IOR Level'].default_value=.046
    m=M['sail']
    nt=m.node_tree
    mix=nt.nodes.new('ShaderNodeMixShader')
    trans=nt.nodes.new('ShaderNodeBsdfTransparent')
    trans.inputs[0].default_value=(.84,.866,.814,1)
    patches=craft._noise(nt,159.0,4.0).outputs[0]
    fibers=craft._noise(nt,1405.0,3.0).outputs[0]
    nt.links.new(craft._math(nt,'ADD',.234,craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',patches,.642),craft._math(nt,'MULTIPLY',fibers,.245)),clamp=True),mix.inputs[0])
    nt.links.new(craft.principled(m).outputs[0],mix.inputs[1])
    nt.links.new(trans.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])


def planking(m):
    nt=m.node_tree;bs=craft.principled(m)
    mapping=nt.nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value=(.064,.521,1)
    nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],mapping.inputs[0])
    grain=craft._noise(nt,183,4,coords=mapping.outputs[0]).outputs[0]
    salt=craft._noise(nt,34,5).outputs[0]
    c=nt.nodes.new('ShaderNodeValToRGB')
    c.color_ramp.elements[0].position=.262;c.color_ramp.elements[0].color=(.023,.008,.006,1)
    c.color_ramp.elements[1].position=.695;c.color_ramp.elements[1].color=(.361,.204,.096,1)
    c.color_ramp.elements.new(.54).color=(.146,.069,.024,1)
    nt.links.new(grain,c.inputs[0])
    faded=craft._mix_color(nt,craft._math(nt,'MULTIPLY',salt,.51),c.outputs[0],(.264,.201,.129))
    nt.links.new(faded,bs.inputs['Base Color'])
    nt.links.new(craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',salt,.52),.094),bs.inputs['Roughness'])
    # Water darkens the upper batten and runs in vertical fingers across the grain.
    world=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(world,sep.inputs[0])
    down=nt.nodes.new('ShaderNodeVectorMath');down.operation='MULTIPLY'
    nt.links.new(world,down.inputs[0]);down.inputs[1].default_value=(1,.8,.126)
    streak=craft._noise(nt,65,3,coords=down.outputs[0]).outputs[0]
    h=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',sep.outputs['Z'],.888),26.)
    run=craft._math(nt,'ADD',h,craft._math(nt,'MULTIPLY',streak,3.76))
    patch=craft._math(nt,'ADD',run,craft._math(nt,'MULTIPLY',salt,1.61))
    wet=craft._math(nt,'SUBTRACT',patch,1.82,clamp=True)
    patina=nt.nodes.new('ShaderNodeMixRGB');patina.blend_type='MULTIPLY'
    nt.links.new(wet,patina.inputs[0]);nt.links.new(faded,patina.inputs[1])
    patina.inputs[2].default_value=(.291,.353,.434,1)
    nt.links.new(patina.outputs[0],bs.inputs['Base Color'])
    nt.links.new(craft._math(nt,'ADD',.074,craft._math(nt,'MULTIPLY',wet,.748)),bs.inputs['Coat Weight'])
    nt.links.new(craft._math(nt,'SUBTRACT',.29,craft._math(nt,'MULTIPLY',wet,.179)),bs.inputs['Coat Roughness'])
    grain2=craft._noise(nt,774,3,coords=mapping.outputs[0]).outputs[0]
    bumpmap(m,craft._math(nt,'ADD',grain,craft._math(nt,'MULTIPLY',grain2,.397)),.0011,.77)


def liner(rng):
    # Torn waxed paper with dipped scallops and pinched pleats
    box('Wax bottom',((L+R)/2,(B+F)/2,.846),(.672,.537,.004),M['paper'])
    n=277;m=15
    vs=[]
    for i in range(n):
        x=L+.021+.677*i/(n-1)
        ripple=.0017*sin(x*315)+.001*sin(x*416+3)+.0025*sin(x*97)
        tear=.014*sin(x*43)+.005*cos(x*146)+rng.uniform(-.0028,.0028)
        for j in range(m):
            q=j/(m-1)
            y=F+.033+.017*(1-q)**4+ripple-.022*smooth01((q-.5)*2)
            z=.848+q*(.077+tear)-.017*max(0,q-.8)*5
            if abs(x-LX)<.076:z=.848+q*.011;y+=.019
            vs.append((x,y,z))
    solid(mesh('Torn skirt',vs,grid(n,m,False,True),M['paper']),.00048)
    grain=Batch()
    for i in range(FIBRES):
        p=V(vs[(101+rng.randrange(38)) * m +m-1])
        path=[p+V((k*.0016,-.00055*k,.002*sin(k*1.5+i)+.00073*k)) for k in range(6)]
        grain.tube(path,[.00052,.00038,.00035,.00023,.00014,.000051],6)
    grain.put('Fibres',M['paper'])
    for tx in (-.352,-.192,.125):
        p=V((tx,F+.019,.903))
        line('Splinter',[p,p+V((.006,0,.006)),p+V((.017,-.002,.009))],[.00134,.00098,.00009],M['wood'])


def crate_stamp():
    """The end that faces the aisle carries a very worn return number."""
    rng=Random(SEED+419)
    chalk=mat('Old stencil paint',(.517,.478,.325),.69,.012,.037,bump=.00031,scale=920,var=.44)
    # Hand-cut stencil bridges. Lay down only surviving pigment.
    stencil=[
      '01110110  11110111',
      '11000011  11000011',
      '00000011  00000110',
      '00000110  00000110',
      '00001100  00000000',
      '00000000  00001100',
      '00110000  00001100',
      '01100000  00011000',
      '11000000  00011000',
      '11000000  00110000',
      '11110111  00110000']
    b=Batch();scale=.000845
    for j in range(33):
        for i in range(54):
            if stencil[j//3][i//3]!='1':continue
            if rng.random()<.13+.24*sin(j*.541+i*.113):continue
            x=L+.054+i*scale
            z=.901-j*scale-.000036*i
            w=scale*rng.uniform(.393,.737)
            h=scale*rng.uniform(.371,.745)
            b.add([(x+w*a,F+.00588,z+h*c+rng.uniform(-.00021,.00021)) for a,c in ((-1,-1),(1,-1),(1,1),(-1,1))],[(0,1,2,3)])
    b.put('Return mark 27',chalk,False)


def tray():
    rng=Random(SEED+327)
    planking(M['wood'])
    crate_stamp()
    craft.wet(M['paper'],puddles=.38)
    M['rust']=mat('Red oxide',(.131,.029,.008),.63,.29,.13,bump=.00046,scale=720,var=.56)
    M['paint']=mat('Sea green',(.035,.085,.073),.45,.11,.26,bump=.00027,scale=276,var=.45)
    M['fresh']=mat('Fresh split',(.382,.224,.109),.49,.03,.15,bump=.00029,var=.28)
    for i in range(TRAY_SLATS):
        box('Slat',((L+R)/2,F+.041+i*.0715,DECK+.007),(.707,.069,.014),M['wood'],.00073)
    for x in (L+.014,R-.014):
        box('Horn',(x,(F+B)/2,DECK+.05),(.017,.534,.092),M['wood'],.0016)
    for y,h in ((F+.015,.034),(B-.015,.087)):
        box('Rim',((L+R)/2,y,DECK+h/2),(.709,.018,h),M['wood'],.00121)
    for x,x1 in ((L+.006,LX-.057),(LX+.051,R-.006)):
        box('Upper batten',((x+x1)/2,F+.015,.885),(x1-x,.018,.042),M['wood'],.0017)
    # Rust stained cut nails and old iron corner repairs
    stains=Batch();nails=Batch();drips=Batch();scrapes=Batch();holes=Batch()
    for i in range(NAILS):
        if i<16:
            y=F+.0055
            x=L+.019+i%8*.0972+rng.uniform(-.013,.013) if i%8 not in (0,7) else L+.02+i%8*.0972+rng.uniform(-.001,.001)
            z=(.849 if i<8 or abs(x-LX)<.067 else .888)+rng.uniform(-.005,.004)
            if abs(x-LX)<.067 and i>=8:x=LX-.077
            if i%8 in (0,7):y-=.0013
        else:
            x=L+.017+(i-16)*.0974;y=B-.0055;z=.869
        sg=-1 if i<16 else 1
        p=V((x,y,z))
        raised=i in (10,14)
        r=rng.uniform(.00244,.0037)
        stains.ell(p,(r*1.39,.00064,r*1.43),n=12,k=7)
        nails.ell(p+Y*sg*(.00277 if raised else .00074),(r,.00091,r*.944),n=13,k=7)
        if raised:nails.tube([p,p+Y*sg*.00272],.00133,8)
        if i<16:
            for j in range(3):
                drips.tube([p+V((.0012*(j-1)+rng.uniform(-.00041,.00041),.00031,-.00135*k)) for k in range(9)],[.00153*(1-k/9) for k in range(9)],5)
    for x in (L+.021,R-.021):
        box('Corner strap',(x,F+.0058,.869),(.021,.0016,.067),M['paint'],.0007)
    for i in range(158):
        x=rng.uniform(L+.01,R-.044)
        z=rng.uniform(.835,.903 if abs(x-LX)>.089 else .862)
        p=V((x,F+.0061,z))
        r=rng.uniform(.00022,.00065)
        mark=scrapes if i%3 else holes
        mark.tube([p+V((k*.0032,rng.uniform(-.00014,.00008),.00016*k+.00026*sin(i+k*.7))) for k in range(10)],[r*sin(.12+.32*k) for k in range(10)],4)
    for detail,key,name in [(stains,'rust','Oxide halos'),(drips,'rust','Rust drips'),(nails,'steel','Tacks'),(scrapes,'fresh','Gouges'),(holes,'ink','Cracks')]:
        detail.put(name,M[key])
    liner(rng)
    # Wet, chipped edges and the thin opal scales stuck to the slats.
    wet=Batch(); chips=Batch();flesh=Batch()
    for j in range(108):
        x=rng.uniform(-.34,.183)
        if abs(x-LX)<.062:continue
        r=rng.uniform(.00047,.0019)
        p=V((x,F+.00598,rng.uniform(.869,.9035)))
        if j%4==0:
            a=rng.uniform(-1.52,1.5)
            flesh.ell(p,(r*1.21,r,.00015),(X*cos(a)+Z*sin(a),Z*cos(a)-X*sin(a),-Y),8,4)
        else:
            wet.ell(p,(r,.41*r,1.51*r),n=8,k=4)
        if j%7==0:
            p=V((x,F+.007,.9058))
            chips.add([p+V((a,b,c)) for a,b,c in ((0,0,.00061),(.013,.002,-.0012),(.003,-.002,-.0014),(.019,-.001,.0012),(.013,-.002,-.0023))],[(0,1,3),(0,2,1),(2,4,1),(1,4,3),(3,4,2,0)])
    wet.put('Wetted grain',M['water']).visible_shadow=False
    flesh.put('Adhering scales',M['silver'])
    chips.put('Split batten',M['fresh'],False)


def well():
    # A sheen over the gutter on the front batten. Taper its ragged contact edge.
    n=53;m=15
    vs=[]
    for i in range(n):
        t=2*i/(n-1)-1
        x=LX+.055*t
        start=F+.0053+.0012*sin(13*t)+.00035*sin(32*t)
        for j in range(m):
            q=j/(m-1)
            z=.8653+.00016*sin(16*t+q*5)+.00019*cos(27*q)
            z-=.00196*(1-q)**15+.0016*t**18
            y=start+q*(.048+.005*sin(t*12))
            vs.append((x,y,z))
    o=solid(mesh('Drainage channel',vs,grid(n,m),M['water']),.00136)
    o.visible_shadow=False
    # Dispersing wavelets under the drop. A few ripples curl past the
    # edge and continue into the spray. The paper can show through here.
    for k in range(4):
        new=[]
        for x,y,z in vs:
            dist=((x-LX)**2+(y-LY-.002)**2)**.5
            phase=dist-(k+1)*.009
            rise=.00128*cos(phase*382)*exp(-(phase/.0067)**2)
            new.append((x,y,z+rise+.00016*sin(323*y+114*x+k*2)))
        deformer(o,'Wavelet %d'%k,new,[(hit+dt+1.24*k,w) for hit in base.ICE_HITS for dt,w in [(-1,0),(1,1),(3,0)]])
    # glistening hairs of water over the front edge
    drip=Batch();rng=Random(SEED+111)
    for i in range(19):
        x=LX+rng.uniform(-.046,.045)
        width=rng.uniform(.00043,.00196)
        h=rng.uniform(.003,.021)
        p=V((x,F+.006,.8649))
        path=[p+V((.00036*sin(k*.78),-.00011*k,-k/9*h)) for k in range(10)]
        drip.tube(path,[width*(1-.52*k/9+.21*sin(i*3+k*.66)) for k in range(10)],7)
        drip.ell(path[-1],(width,width*.81,width*1.58),n=9,k=5)
    o=drip.put('Overflow',M['water']);o.visible_shadow=False
    for k in range(2):
        changed=[]
        for p in drip.v:
            q=smooth01((.865-p.z)/.018)
            changed.append(p+V((.00056*sin(619*p.x+k*3.14),-.00022,.00367*sin(1218*p.x+k*2.91)))*q)
        deformer(o,'Drain tremor %d'%k,changed,[(j,.5+.39*sin(.39*j+2.9*k)+.097*cos(j*.83)) for j in range(-3,125,2)])

# Fracture a small set of convex source stones. Assemble in batches and seat
# the next size down on the preceding layer with actual surface queries.
MELT=[(-.245,-.398,.028),(-.333,-.352,.034),(-.129,-.432,.021),(.096,-.429,.032),(-.191,-.264,.027),(-.34,-.18,.034),(.158,-.193,.031),(.082,-.032,.039)]


def slot(x,y):
    return y<-.383+.007*sin(x*181) and abs(x-LX+.006*sin(y*103))<.058


def ice_height(x,y):
    z=ICE-.016+.004*sin(45*x+25*y)+.006*sin(63*y-23*x)+.003*sin(73*y+96*x)
    # rise into the neighbouring fish, retreat from the long undercut
    z+=.022*exp(-((x+.264)/.142)**2-((y+.285)/.099)**2)+.013*exp(-((x+.11)/.145)**2-((y+.189)/.106)**2)
    z+=.01*exp(-((x-.126)/.163)**2-((y+.38)/.051)**2)
    for u,v,r in MELT:
        d=((x-u)**2+(y-v)**2)/r**2
        if d<4:z-=.022*exp(-d*1.7)
    if slot(x,y):z=.864+.006*cos(y*43+x*71)
    return z
# Wind and gravity advect a thin surface sheen, independent of the static
# chromatophore plate. The static normal below is never displaced.


def melt_film(m,amount,seed):
    nt=m.node_tree
    p=craft.principled(m)
    n=nt.nodes.new('ShaderNodeMapping')
    n.label='Melt along the brass lamp reflection'
    n.inputs['Scale'].default_value=(1.0,1.0,.537)
    nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],n.inputs[0])
    pos=n.inputs['Location']
    for frame in (1,15,32,49,68,81,93,112,120):
        pos.default_value=(.113*seed+.00056*sin(frame*.107+seed),.000586*frame,.000612*frame+.0015*cos(frame*.135))
        pos.keyframe_insert('default_value',frame=frame)
    nt.animation_data.action.name='CATCH_'+m.name[6:]+' moving coat'
    f=craft._noise(nt,211,2,coords=n.outputs[0]).outputs[0]
    contour=nt.nodes.new('ShaderNodeValToRGB')
    for i,t in enumerate((.397,.698)):contour.color_ramp.elements[i].position=t
    nt.links.new(f,contour.inputs[0])
    b=nt.nodes.new('ShaderNodeBump');b.inputs['Strength'].default_value=.54
    b.inputs['Distance'].default_value=amount
    nt.links.new(contour.outputs[0],b.inputs['Height'])
    norm=p.inputs['Normal']
    if norm.is_linked:nt.links.new(norm.links[0].from_socket,b.inputs['Normal'])
    nt.links.new(b.outputs[0],p.inputs['Coat Normal'])
    nt.links.new(craft._math(nt,'ADD',.052,craft._math(nt,'MULTIPLY',f,.142)),p.inputs['Coat Roughness'])


def frost_skin():
    """Clumped small fracture debris, adhering air bubbles and opal scales."""
    rng=Random(SEED+312)
    froth=Batch();glint=Batch();rime=Batch();flakes=Batch();dew=Batch();red=Batch()
    m=mat('Needle glaze',(.705,.848,.909),.145,.094,.53,.263,.000084,1327,.21)
    ground=ICE_TREE
    ice_forms=prisms(rng,25,7,0)
    for j in range(FROST_CLUSTERS):
        x=rng.uniform(-.345,.134)
        y=rng.uniform(-.46,-.249)
        center=V((x,y,1.072))
        face=j%4==0
        if face:center=V((x,-.486,rng.uniform(.912,.965)))
        ray=Y if face else -Z
        p,n,ix,d=ground.ray_cast(center,ray,.16)
        if p is None:continue
        # Branching fracture fallout, concentrated on the edge
        for k in range(rng.randrange(4,26)):
            orig=center+V([rng.gauss(0,.0046) for i in range(3)])
            q,v,_,_=ground.ray_cast(orig,ray,.163)
            if q is None or q.z<.904 or q.y<F+.006:continue
            r=.00019+.00148*rng.random()**2.4
            if k%6==0:
                froth.ell(q,(r*.59,r*.46,r*.62),n=5,k=3)
            else:deposit(glint if k%2 else rime,rng.choice(ice_forms),q,(1.21*r,r,.44*r),rng)
    for j in range(SHARD_STREAKS):
        x=rng.uniform(-.359,.141)
        y=rng.uniform(-.461,-.241)
        p,n,ix,d=ground.ray_cast((x,y,1.088),-Z,.191)
        if p is None or p.z<.91:continue
        u=n.orthogonal().normalized()
        v=n.cross(u)
        radius=rng.uniform(.00041,.00125)
        if j%4==0:
            flakes.ell(p+n*.00017,(radius*2.21,radius*1.66,.00013),(u,v,n),8,4)
        else:
            dew.ell(p+n*.00013,(radius*1.27,radius,.77*radius),(u,v,n),9,5)
    # small beads of blood on ice below the operculum
    for i in range(36):
        x=rng.gauss(-.137,.011);y=rng.gauss(-.395,.009)
        p,n,ix,d=ground.ray_cast((x,y,1.075),-Z,.17)
        if p is None:continue
        r=rng.uniform(.000091,.00049)
        red.ell(p,(r*.87,r*1.48,r*.37),(n.orthogonal().normalized(),n.cross(n.orthogonal()).normalized(),n),n=9,k=5)
    soft_chips(glint.put('Lodged splinters',m))
    soft_chips(rime.put('Crushed needles',M['frost']))
    froth.put('Salt pocks',M['bubble'])
    flakes.put('Windfall scales',M['silver'])
    dew.put('Ice dew',M['water']).visible_shadow=False
    red.put('Dilute stain',M['red'])



def soft_chips(o,blend=.69):
    """Leave the planes of fracture legible through softened wet arrises."""
    me=o.data
    me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
    nfaces=len(me.polygons)
    count=np.empty(nfaces,np.int32)
    face=np.empty((nfaces,3),'f')
    vertex=np.empty((len(me.vertices),3),'f')
    ix=np.empty(len(me.loops),np.int32)
    me.polygons.foreach_get('normal',face.ravel())
    me.polygons.foreach_get('loop_total',count)
    me.vertices.foreach_get('normal',vertex.ravel())
    me.loops.foreach_get('vertex_index',ix)
    # Blend more on the least prominent faces. Vary the amount of erosion.
    t=blend+.113*np.sin(ix[:,None]*.453)
    loops=np.repeat(face,count,axis=0)*(1-t)+vertex[ix]*t
    loops/=np.maximum(1.e-8,np.linalg.norm(loops,axis=1)[:,None])
    me.normals_split_custom_set(loops.tolist())
    return o


def scatter(name,variants,pts):
    """Seat one copy of each source and instance only the rest."""
    source=bpy.data.collections.new('CATCH_'+name+' sources')
    coll.children.link(source)
    for o,(p,r,s) in zip(variants,pts):
        coll.objects.unlink(o)
        source.objects.link(o)
        o.location=p;o.rotation_euler=r;o.scale=s
    pts=pts[len(variants):]
    positions,rots,sizes=zip(*pts)
    o=mesh(name,positions,[],None,False)
    tree=bpy.data.node_groups.new('CATCH_'+name,'GeometryNodeTree')
    tree.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    tree.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    new=tree.nodes.new;link=tree.links.new
    inst=new('GeometryNodeInstanceOnPoints')
    info=new('GeometryNodeCollectionInfo')
    info.inputs['Collection'].default_value=source
    for flag in ('Separate Children','Reset Children'):info.inputs[flag].default_value=True
    inst.inputs['Pick Instance'].default_value=True
    link(new('NodeGroupInput').outputs[0],inst.inputs['Points'])
    link(info.outputs[0],inst.inputs['Instance'])
    for key,values in [('Rotation',rots),('Scale',sizes)]:
        att=o.data.attributes.new(key,'FLOAT_VECTOR','POINT')
        att.data.foreach_set('vector',np.asarray(values,'f').ravel())
        rd=new('GeometryNodeInputNamedAttribute');rd.data_type='FLOAT_VECTOR'
        rd.inputs[0].default_value=key
        link(rd.outputs['Attribute'],inst.inputs[key])
    link(inst.outputs[0],new('NodeGroupOutput').inputs[0])
    o.modifiers.new('Scatter','NODES').node_group=tree
    print('CATCH',name,len(positions)+len(variants))
    return o


def alignment(n,yaw):
    from mathutils import Quaternion
    return (Z.rotation_difference(n)@Quaternion(Z,yaw)).to_euler()



def lens_dew():
    """Droplet skirts flare over the skin, flatter at the edges of a spreading rivulet."""
    rng=Random(SEED+719)
    drops=[]
    glass=craft.broth('CATCH_Surface melt',color=(.643,.901,.953),depth_tint=0,oil=0,ripple=0)
    bs=craft.principled(glass)
    bs.inputs['Base Color'].default_value=(.965,.987,.997,1)
    bs.inputs['Roughness'].default_value=.049
    bs.inputs['Coat Weight'].default_value=.61
    bs.inputs['Coat Roughness'].default_value=.083
    bs.inputs['Coat IOR'].default_value=1.353
    for i in range(10):
        n=15
        verts=[]
        rings=[(1.16,-.21),(1.18,.012),(1.,.116),(.954,.226),(.838,.49),(.643,.712),(.39,.839),(.152,.891)]
        h=rng.uniform(.72,1.41)
        for r,z in rings:
            for j in range(n):
                t=j*tau/n
                ri=.001*r*(1+.045*sin(3*t+i)+.024*cos(5*t-i)+.021*sin(i*4+t))
                verts.append((cos(t)*ri,(sin(t)*ri-.00031*z),.001*z*h))
        o=mesh('Dew lens %d'%i,verts,grid(len(rings),n,True,True)+[tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))],glass)
        o.visible_shadow=False
        drops.append(o)
    sites=[]
    def add(p,n,r):
        sites.append((p-n*r*.000061,alignment(n,rng.uniform(0,tau)),(r,r*rng.uniform(1.03,1.49),r*rng.uniform(.65,1.19))))
    for i in range(4):
        f=Fish(i)
        for j in range((78,31,43,37)[i]):
            k=j%8
            ta=rng.uniform(.237,.646);aa=rng.uniform(-.85,1.17)
            if k==2:ta=rng.uniform(.026,.077);aa=rng.uniform(-.21,.76)
            q=rng.uniform(.23,.855);w=rng.uniform(.097,.819)
            for h in range(rng.randint(1,4)):
                if k<2 or k==7:
                    t,a,d=cover(f,0,q+rng.gauss(0,.021),w+rng.gauss(0,.043))
                else:
                    t=ta+rng.gauss(0,.00583);a=aa+rng.gauss(0,.051);d=.000043
                r=rng.uniform(.49,1.63) if not h else rng.uniform(.204,.528)
                add(f.p(t,a,d),f.frame(t,a)[2],r)
    for j in range(790):
        direct=V((.01,.711,-.719)).normalized()
        start=V((rng.uniform(-.327,.101),rng.uniform(-.459,-.287),.947))-direct*.118
        p,n,_,_=ICE_TREE.ray_cast(start,direct,.178)
        if p is None or p.z<.916 or p.y<F+.0056:continue
        add(p,n if n.dot(direct)<0 else -n,.44+1.43*rng.random()**1.83)
    # Tray dribble caught at the upper edge of the slat.
    for i in range(111):
        x=rng.uniform(-.357,.19)
        if abs(x-LX)<.062:continue
        z=.9042-.0312*rng.random()**2.9
        add(V((x,F+.00596,z)),-Y,rng.uniform(.327,1.78))
    scatter('Saline beads',drops,sites)


def clinging():
    # Crumbly drifts in the cracks of the bed. Small lobes of ice in a common wet foot.
    rng=Random(SEED+818)
    shapes=prisms(rng,32,10,1)
    loose=[]
    glaze=mat('Newly crushed',(.81,.912,.968),.081,0,.89,.75,.000119,740,.1)
    craft.principled(glaze).inputs['IOR'].default_value=1.311
    # Powder surfaces let shadow light through without a stack of glass volumes.
    nt=glaze.node_tree
    path=nt.nodes.new('ShaderNodeLightPath')
    sun=nt.nodes.new('ShaderNodeBsdfTransparent')
    sun.inputs[0].default_value=(.79,.868,.919,1)
    mix=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(path.outputs['Is Shadow Ray'],mix.inputs[0])
    nt.links.new(craft.principled(glaze).outputs[0],mix.inputs[1])
    nt.links.new(sun.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    for i in range(14):
        b=Batch()
        for j in range(3+i%5):
            p=V((rng.uniform(-.0016,.0016),rng.uniform(-.0011,.0011),rng.uniform(-.00005,.00052))) if j else V((0,0,0))
            r=(rng.uniform(.00049,.00154) if j else .00202)
            rot=Euler([rng.random()*tau for k in range(3)]).to_matrix()
            vs,faces=rng.choice(shapes)
            b.add([p+rot@V((x*r*1.18,y*r,z*r*.6)) for x,y,z in vs],faces)
        loose.append(soft_chips(b.put('Concretion %02d'%i,(glaze,M['frost'],glaze,M['ice'])[i%4]),.88))
    positions=[]
    for j in range(762):
        x=rng.uniform(-.347,.148)
        y=rng.uniform(-.461,-.221)
        if j%3==0:y=rng.uniform(-.467,-.382)
        if j>=655:
            x=rng.uniform(-.224,-.063)
            y=rng.uniform(-.414,-.369)
        direction=V((0,.68,-.7348)).normalized()
        start=V((x,y,.949))-direction*.126
        size=rng.uniform(.51,1.62)
        for k in range(rng.randint(1,6)):
            p,n,_,_=ICE_TREE.ray_cast(start+X*rng.gauss(0,.0045)+Y*rng.gauss(0,.0059),direction,.182)
            if p is None or p.y<F+.009 or p.z<.905:continue
            if n.dot(direction)>0:n=-n
            d=(1.36 if j<655 else 1.219)*size*(rng.uniform(.27,.71) if k else 1)
            positions.append((p-n*(.00028*d),alignment(n,rng.random()*tau),(d,d*rng.uniform(.64,1.06),d*rng.uniform(.57,1.22))))
    for i in range(4):
        f=Fish(i)
        for k in range((15,6,11,11)[i]):
            if k<2:
                for h in range(3):
                    t,a,d=cover(f,0,.316+.416*k+rng.gauss(0,.035),.178+rng.gauss(0,.086))
                    sc=rng.uniform(.28,1.01)
                    positions.append((f.p(t,a,d),alignment(f.frame(t,a)[2],rng.random()*tau),(sc,.77*sc,.61*sc)))
            t=rng.uniform(.245,.742);a=rng.uniform(-.83,1.24)
            if k%3==0:t=rng.uniform(.23,.35);a=rng.uniform(-1.02,-.49)
            for h in range(rng.randint(1,5)):
                t1=t+rng.gauss(0,.0055);a1=a+rng.gauss(0,.039)
                n=f.frame(t1,a1)[2]
                d=rng.uniform(.297,.831) if h else rng.uniform(.75,1.49)
                positions.append((f.p(t1,a1,.000034),alignment(n,rng.random()*tau),(d,d*.81,d*rng.uniform(.55,.94))))
    # Finer powder on the higher bank behind the eyes, and under the tail roots.
    for j in range(398):
        x=rng.uniform(-.272,.142)
        y=rng.uniform(-.249,-.092)
        if j%2:x=rng.uniform(-.021,.116)
        direction=V((.21,.856,-.508)).normalized()
        p,n,_,_=ICE_TREE.ray_cast(V((x,y,.952))-direction*.076,direction,.14)
        if p is None or p.z<.924:continue
        if n.dot(direction)>0:n=-n
        d=rng.uniform(.44,2.91)
        positions.append((p-n*.00027*d,alignment(n,rng.random()*tau),(d,d*rng.uniform(.57,.94),d*rng.uniform(.67,1.21))))
    scatter('Crusher dust',loose,positions)


def ice_materials():
    # Shade clear fracture faces and bubbly frost independently. Transmit
    # partial light in shadow so that packed non-caustic ice doesn't go black.
    for name,colour,trans,rough in [('ice',(.653,.81,.885),.927,.071),('frost',(.651,.803,.864),.691,.13),('snow',(.39,.535,.606),.19,.34),('lens',(.747,.9,.963),.966,.064)]:
        m=M[name] if name in M else mat('Vitreous',colour)
        M[name]=m
        nt=m.node_tree;p=craft.principled(m)
        p.inputs['IOR'].default_value=1.309
        p.inputs['Coat Weight'].default_value=.27
        p.inputs['Coat Roughness'].default_value=.085
        big=craft._noise(nt,108,4).outputs[0]
        fine=craft._noise(nt,991,3).outputs[0]
        s=nt.nodes.new('ShaderNodeValToRGB')
        s.color_ramp.elements[0].position=.41
        s.color_ramp.elements[1].position=.73
        nt.links.new(craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',big,.735),craft._math(nt,'MULTIPLY',fine,.265)),s.inputs[0])
        chalk=s.outputs[0]
        col=craft._mix_color(nt,chalk,tuple(c*.996 for c in colour),(.831,.906,.943))
        # Dilute rose drain-back directly under the open gill.
        pos=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
        dst=nt.nodes.new('ShaderNodeVectorMath');dst.operation='DISTANCE'
        nt.links.new(pos,dst.inputs[0]);dst.inputs[1].default_value=(-.135,-.396,.968)
        bleed=craft._math(nt,'SUBTRACT',craft._math(nt,'MULTIPLY',big,1.86),craft._math(nt,'MULTIPLY',dst.outputs[1],26),clamp=True)
        col=craft._mix_color(nt,bleed,col,(.565,.168,.193))
        nt.links.new(col,p.inputs['Base Color'])
        slit=craft._math(nt,'ADD',trans+.021,craft._math(nt,'MULTIPLY',chalk,-.397 if name=='frost' else -.221))
        nt.links.new(slit,p.inputs['Transmission Weight'])
        nt.links.new(craft._math(nt,'ADD',rough*.66,craft._math(nt,'MULTIPLY',chalk,.167)),p.inputs['Roughness'])
        height=craft._math(nt,'ADD',big,craft._math(nt,'MULTIPLY',fine,.255))
        bumpmap(m,height,.000415 if name!='snow' else .0024,.65)
        if name!='snow':
            melt_film(m,.000382,13+len(name))
            p.inputs['Coat Weight'].default_value=.81
            p.inputs['Coat IOR'].default_value=1.421
            nt.links.new(craft._math(nt,'ADD',.034,craft._math(nt,'MULTIPLY',chalk,.131)),p.inputs['Coat Roughness'])
            sh=nt.nodes.new('ShaderNodeLightPath');b=nt.nodes.new('ShaderNodeBsdfTransparent')
            b.inputs[0].default_value=(.715,.771,.809,1)
            mix=nt.nodes.new('ShaderNodeMixShader')
            nt.links.new(sh.outputs['Is Shadow Ray'],mix.inputs[0]);nt.links.new(p.outputs[0],mix.inputs[1]);nt.links.new(b.outputs[0],mix.inputs[2])
            nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    M['bubble']=mat('Trapped air',(.78,.856,.899),.244,.13,.44,.16)
    M['vein']=mat('Hairline',(.684,.744,.792),.21,.06,.51,.44,bump=.00013)
    M['slush']=mat('Salt grey',(.054,.091,.12),.163,.159,.42,.29,.00036,176,.46)


def bank():
    # a rough, continuous, deeply recessed surface filled only to shale depth
    rng=Random(SEED+160)
    n=100;m=82
    vs=[]
    for i in range(n):
        for j in range(m):
            x=L+.023+.674*i/(n-1)+rng.uniform(-.002,.002)
            y=F+.022+.541*j/(m-1)+rng.uniform(-.002,.002)
            z=ice_height(x,y)-.009+rng.uniform(-.006,.006)
            if i*j==0 or i==n-1 or j==m-1:z=.852+rng.uniform(.000,.003)
            elif i==1 or j==1 or i==n-2 or j==m-2:z-=rng.uniform(.006,.023)
            vs.append(V((x,y,max(.85,z))))
    fs=grid(n,m)
    mesh('Chilled slush',vs,fs,M['snow'])
    for x,y,r in MELT:
        ball('Melt pool',(x,y,ice_height(x,y)+.0001),(r*.96,r*.77,.0032),M['slush'],n=17,k=7)
    return vs,fs


def prisms(rng,n,dim,bevel):
    import bmesh
    shapes=[]
    for k in range(n):
        bm=bmesh.new()
        ps=[]
        for i in range(dim):
            # skew corners of crushed oblongs, break off protruding points
            if i<8:
                v=V([(-1 if (i>>j)&1 else 1)*rng.uniform(.39,1.07) for j in range(3)])
            else:
                v=V([rng.uniform(-.97,.97) for j in range(3)])
            if k%4==3:
                v.z*=.574
                v.x*=.889+.276*v.y
            if k%4==2:
                v.x*=1.06-.36*v.z*v.y
                v.y*=.821
            ps.append(bm.verts.new(v))
        bmesh.ops.convex_hull(bm,input=ps)
        bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
        if bevel:
            bmesh.ops.bevel(bm,geom=list(bm.edges),offset=rng.uniform(.074,.149),segments=bevel,affect='EDGES',clamp_overlap=True)
        bm.verts.index_update()
        shapes.append(([v.co.copy() for v in bm.verts],[tuple(v.index for v in f.verts) for f in bm.faces]))
        bm.free()
    return shapes


def deposit(b,shape,p,r,rng):
    rot=Euler([rng.random()*tau for j in range(3)]).to_matrix()
    a,b1,c=[rot@v*k for v,k in zip((X,Y,Z),r)]
    vs=[p+a*x+b1*y+c*z for x,y,z in shape[0]]
    for v in vs:
        if v.x<L+.006:v.x=L+.006+abs(sin(v.y*431))*.001
        if v.x>R-.006:v.x=R-.006-abs(sin(v.y*431))*.001
        if v.y<F+.005:v.y=F+.005+abs(sin(v.x*431))*.001
        if v.y>B-.006:v.y=B-.006-abs(sin(v.x*431))*.001
    b.add(vs,shape[1])
    return a,b1,c


def ledge(rng):
    # One cantilevered flake, curled below the melt line. Side ridges extend
    # over the shoulders. Lowest point ties directly to the pendant neck.
    m=44;n=24
    vs=[]
    for i in range(n):
        q=i/(n-1)
        w=.037+.017*q+.007*sin(q*10)+.007*cos(q*3)
        for j in range(m):
            t=j*tau/m
            x=w*abs(cos(t))**.56*(1 if cos(t)>0 else -1)
            up=abs(sin(t))**.54*(1 if sin(t)>0 else -1)
            z=(.016+.006*q)*up-.009*q+.003*sin(t*9+4*q)+.002*sin(t*14-q*8)
            z-=.017*exp(-(x/.008)**2-(q/.17)**2)*max(0,-up)
            y=.095*q+.009*(x/w)**2+.0025*sin(6*t-q*10)
            if i==0:z*=.93
            if q<.27:z*=.83+.16*q/.27
            vs.append(V((LX+x+.006*sin(9*q),max(F+.004,LY+y),LZ-.009+z))+V([rng.uniform(-.00092,.00092) for k in range(3)]))
    fs=grid(n,m,True)
    # Rounded melt front. Support the drips with nested uneven ridges rather
    # than interpolating the highlights across the entire width of the ledge.
    for back in (0,1):
        p=V((LX,LY-.0002+.095*back,LZ-.012))
        prev=back*(n-1)*m
        for k in range(1,9):
            q=k/9
            new=len(vs)
            for j in range(m):
                v=vs[back*(n-1)*m+j].lerp(p,q)
                v.y+=(.00177*sin(6*j*tau/m+q*6)-.00071)*sin(q*pi)
                v.z+=.00064*sin(tau*j/m*7+q*6)*sin(q*pi)
                vs.append(v)
                quad=(prev+j,prev+(j+1)%m,new+(j+1)%m,new+j)
                fs.append(quad[::-1] if back else quad)
            prev=new
        fs.append(tuple(reversed(range(prev,prev+m))) if back else tuple(range(prev,prev+m)))
    mesh('Undercut flake',vs,fs,M['ice'])
    # White fracture planes with a few upright facets by lip
    return vs,fs


def trapped_air(entries,rng):
    veins=Batch();bubbles=Batch();flakes=Batch()
    for p,axes in entries:
        a,b,c=axes
        root=p+a*rng.uniform(-.35,.36)+c*.26
        path=[]
        for j in range(11):
            q=j/10
            path.append(root+a*(q-.54)+b*(q*.56-.29)+c*(rng.uniform(-.08,.06)+q*.38))
        veins.tube(path,[rng.uniform(.000071,.000254) for p in path],4)
        for j in (2,4,5,8):
            x=path[j]
            end=x+b*(rng.uniform(-.48,.54))+c*.19
            veins.tube([x,x.lerp(end,.58)+c*.058,end],[.00012,.000092,.000033],4)
            flakes.add([x,end,path[j+1]+a*.04],[(0,1,2)])
        for j in range(13):
            p0=rng.choice(path)+a*rng.gauss(0,.18)+b*rng.gauss(0,.14)+c*rng.gauss(0,.14)
            r=rng.uniform(.00012,.00055)
            bubbles.ell(p0,(r,r*.88,r*1.39),n=5,k=3)
    veins.put('Star cracks',M['vein'])
    flakes.put('Delamination',M['vein'],False)
    bubbles.put('Entrained bubbles',M['bubble'])


def ice():
    global ICE_TREE
    from mathutils.bvhtree import BVHTree
    rng=Random(SEED)
    ice_materials()
    ground=Batch();ground.add(*bank());ground.add(*ledge(rng))
    cracks=[(V((LX+x,LY+.012,LZ-.011)),(X*.022,Y*.017,Z*.011)) for x in (-.026,-.008,.014,.029)]
    for j,(count,rad,variants) in enumerate(((CHUNKS,.024,prisms(rng,48,15,2)),(SHARDS,.010,prisms(rng,36,9,1)),(GRAINS,.00286,prisms(rng,27,8,0)))):
        tree=BVHTree.FromPolygons(ground.v,ground.f)
        parts={k:Batch() for k in ('ice','frost','lens')}
        i=0
        while i<count:
            x=rng.uniform(L+.032,R-.032)
            y=rng.uniform(F+.034,B-.036)
            if rng.random()<.54:
                x=rng.uniform(-.363,.154)
                y=rng.uniform(F+.017,-.248)
            if slot(x,y) and (j==0 or rng.random()<.54):continue
            if j:
                hit,normal,index,d=tree.ray_cast((x,y,1.103),(0,0,-1),.24)
                if hit is None or hit.z<.9:continue
                z=hit.z
                if j==2 and rng.random()<.46:
                    # crystals also cling to the front face of the ice
                    pt,_,_,_=tree.ray_cast((x,F-.001,rng.uniform(.90,.96)),(0,1,0),.076)
                    if pt is not None:x,y,z=pt
            else:
                z=ice_height(x,y)+rng.uniform(-.009,.008)
                if z<.923:z-=.006
            r=rad*rng.uniform(.57,1.35)
            p=V((x,y,z))
            # Compress shards set under the cheeks instead of piercing the globes.
            r*=1-.43*exp(-((x+.263)/.047)**2-((y+.313)/.052)**2)
            if j==0 and -.307<x<-.224 and -.385<y<-.294:
                p.z=min(p.z,.980-r*.68)
            dims=(r*rng.uniform(.92,1.37),r*rng.uniform(.51,1.06),r*rng.uniform(.33,.91))
            # Open a few small areas for shards and meltwater under the mouth
            if -.296<x<-.234 and -.364<y<-.302 and j>0:
                p.z=min(p.z,.981-r*.68)
            if -.223<x<-.174 and -.385<y<-.328:
                p.z=min(p.z,.970-r*.681)
            k=rng.choice((['ice','lens','ice','frost'] if j==0 else ['ice','ice','lens','frost','frost']))
            axes=deposit(parts[k],rng.choice(variants),p,dims,rng)
            if not j and y<-.328 and len(cracks)<AIR_CRACKS and k!='frost':cracks.append((p,axes))
            i+=1
        for key,b in parts.items():
            soft_chips(b.put(['Spalls ','Shards ','Frost grains '][j]+key,M[key],True),(.71,.83,.82)[j])
            if j<2:ground.add(b.v,b.f)
    ICE_TREE=tree
    scree()
    frost_skin()
    clinging()
    trapped_air(cracks,rng)


def scree():
    # freshly dropped loose pack and dark pockets on either side of the melt channel
    rng=Random(SEED+707)
    b=Batch();a=Batch()
    shapes=prisms(rng,25,10,1)
    for i in range(DRAIN_PACK):
        if i<76:
            x=LX+rng.uniform(-.061,.06)
            y=rng.uniform(F+.011,F+.089)
            if abs(x-LX)<.041 and y<F+.079:continue
            p=V((x,y,rng.uniform(.858,.879)))
            r=rng.uniform(.003,.015)
        elif i<103:
            p=V((rng.uniform(-.28,-.231),rng.uniform(-.345,-.315),rng.uniform(.953,.973)))
            r=rng.uniform(.005,.015)
        elif i<157:
            p=V((rng.uniform(-.173,.064),rng.uniform(-.291,-.222),rng.uniform(.932,.953)))
            r=rng.uniform(.003,.015)
        else:
            x=rng.choice((rng.uniform(-.32,LX-.046),rng.uniform(LX+.053,.14)))
            p=V((x,rng.uniform(F+.011,F+.028),rng.uniform(.902,.926)))
            r=rng.uniform(.004,.015)
        deposit(a if i%3 else b,rng.choice(shapes),p,(r,.71*r,.81*r),rng)
    # Crusher debris banks up under the exposed tail roots
    rear,hero=Fish(2),Fish(0)
    for i in range(ROOT_PACK):
        f=rear if i%3 else hero
        t=rng.uniform(.564,.903)
        c,h,g=f.section(t)
        p=c+V((rng.uniform(-.019,.016),rng.uniform(-.021,.012),-.016-rng.uniform(.001,.009)))
        r=rng.uniform(.006,.017)
        deposit(a if i%4 else b,rng.choice(shapes),p,(r,r*.76,r*.84),rng)
    soft_chips(a.put('Shale',M['ice']))
    soft_chips(b.put('Rime crumbs',M['frost']))


def fin_patina(m):
    nt=m.node_tree
    p=craft.principled(m)
    a=p.inputs['Base Color'].links[0].from_socket
    n=craft._noise(nt,308,4).outputs[0]
    n2=craft._noise(nt,1294,3).outputs[0]
    hs=nt.nodes.new('ShaderNodeHueSaturation')
    nt.links.new(a,hs.inputs['Color'])
    tint=craft._math(nt,'ADD',n,craft._math(nt,'MULTIPLY',n2,.77))
    nt.links.new(tint,hs.inputs['Value'])
    nt.links.new(craft._math(nt,'ADD',.436,craft._math(nt,'MULTIPLY',n,.138)),hs.inputs['Hue'])
    nt.links.new(hs.outputs[0],p.inputs['Base Color'])
    nt.links.new(craft._math(nt,'ADD',.097,craft._math(nt,'MULTIPLY',n,.381)),p.inputs['Roughness'])
    bumpmap(m,tint,.000162,.49)


def fins(f):
    """Swept membranes, the rays as distinct tapered struts."""
    rng=Random(SEED+f.i)
    ray=Batch(); barb=Batch();forks=Batch()

    def fan(label,count,fn,split=True):
        vs=[];rows=12;m=count*2-1;cols=[]
        reach=rng.uniform(.93,1.01)
        torn=label in ('Pectoral','First dorsal')
        twist=(.321,.64,.83,.124)[f.i]
        for j in range(m):
            q=j/(m-1)
            if label=='Pectoral':q+=(.017*sin(q*21+f.i)+.007*sin(q*37))*sin(pi*q)
            length=reach-(rng.uniform(.012,.045) if j%2 else 0)+rng.uniform(-.041,.017)
            if torn:
                length-=.207*exp(-((q-twist)/.056)**2)+.118*exp(-((q-.578)/.078)**2)
                length+=.039*sin(q*13+f.i)+.031*cos(q*6.22-f.i)
            if j%2 and split and rng.random()<.13:length-=rng.uniform(.051,.184)
            u=[]
            tone=rng.uniform(.74,1.17)
            for i in range(rows):
                t=i/(rows-1)
                p=fn(q,t*length)
                if label=='Pectoral':
                    p+=f.y*(.00039*sin(17*t+q*5+f.i)+.000136*sin(29*t-q*4))*sin(t*pi)
                    fold=.00268*exp(-((q-.4-.231*t)/.16)**2)*sin(pi*t*.88)
                    p+=f.n*(fold+.00139*t*t*sin(q*10+f.i*3))
                    p+=f.n*(.00012*cos(q*17+t*21)*sin(t*pi))
                p+=f.n*((.000122 if not j%2 else -.000117)*sin(pi*t)+.00082*t*sin(pi*t*3+q*7))
                u.append(p)
                c=V((.041,.072,.082)).lerp(V((.21,.228,.171)),.64*t+.172*sin(q*6))
                if j%2==0:c=c.lerp(V((.193,.143,.083)),.29)
                c=c.lerp(V((.089,.044,.031)),.45*max(0,cos(q*19+.75*sin(4*t)+f.i)))
                c=c.lerp(V((.011,.022,.028)),.56*exp(-((q-.17-.17*t)/.164)**2))
                c*=.89+.28*sin(9*q+f.i)+.136*cos(11*t+4*q)
                if label=='Caudal':c=c.lerp(V((.019,.04,.047)),.46+.36*t)
                cols.append(shade(c*tone*rng.uniform(.86,1.29)))
            if j%2==0:
                r=rng.uniform(.000084,.000159) if j else .000235
                vec=f.n if label=='Pectoral' else f.y
                ray.tube([p+vec*(.000061+.000053*sin(k*2.44+q*24)) for k,p in enumerate(u)],[r*(1.14-.76*i/(rows-1))*(1+.23*sin(2.28*i+q*6)) for i in range(rows)],5)
                if label in ('Pectoral','First dorsal','Caudal') and j>0:
                    branch=[]
                    for k in range(5,rows):
                        growth=(k-5)/(rows-6)
                        branch.append(u[k].lerp(vs[-rows+k],.71*growth)+vec*.000083)
                    forks.tube(branch,[r*(.61-.076*i) for i in range(7)],4)
            vs+=u
        fs=grid(m,rows)
        if torn and (f.i==0 or (f.i==2 and label=='First dorsal') or (f.i==3 and label=='Pectoral')):
            # An actual gap between spines, exposing a few rays at the tip.
            rip=round(twist*(m-1))
            fs=[face for face in fs if not (face[0]//rows in (rip-1,rip) and face[0]%rows>=rows-(4 if f.i==3 else 3))]
        solid(mesh(f.name+label,vs,fs,M['sail'],cols=cols),.000143)

    # Tail. Central lunate notch sweeps forward, rays angled with changing section.
    c,h,g=f.section(.876)

    def tail(q,v):
        a=2*q-1
        u=.924+.088*abs(a)**2.18-.012*abs(a)**11
        tip=c+f.x*(f.l*(u-.876))+f.y*(.043*a*f.h)+f.n*(.007*sin(pi*q*3)-.002*a*a)+Z*(f.sag*.14)
        if not f.i:
            tip+=f.n*(.012-.008*cos(q*pi))+Z*.004
            tip-=f.side*(.006*a**2)
        return (c+f.y*(a*.006)).lerp(tip,v)+f.n*(.0026*sin(pi*v)*a)
    fan('Caudal',RAYS['Caudal'],tail)

    def dorsal(q,v,second=False,sg=1):
        t=(.549+.129*q if second else .253+.157*q)
        y=(.017*(1-q)**.65+.001 if second else .024*(1-q)**1.28+.001)*f.h
        p=f.p(t,sg*1.571,-.003)
        w=.0029*sin(4*q+f.i)*v+.0022*sin(8*q-2*v+f.i)*v
        return p+f.x*((.025 if second else .044)*v-.0035*sin(pi*v))+f.y*(sg*((y+.002+w)*v+.0022*sin(pi*v)*cos(7*q)))-f.n*(y*v*(.51+.3*q)+.002*v**2+v*w)
    fan('First dorsal',RAYS['First dorsal'],dorsal)
    fan('Soft dorsal',RAYS['Soft dorsal'],lambda q,v:dorsal(q,v,True))
    fan('Anal',RAYS['Anal'],lambda q,v:dorsal(q,v,True,-1))

    def pectoral(q,v):
        sweep=(.234,-.126,.439,.069)[f.i]
        a=.064-q*.298+v*(sweep-.176*q)+.156*sin(v*pi)*(.66-q)+.032*v*v*sin(q*6.5+f.i)
        a+=v*v*(.117*cos(4*v+f.i)-.082*sin(q*4))+.033*sin(pi*1.28*v)*cos(2*q+f.i)
        t=.219+q*.012+v*(.156-.079*q**1.58-.022*q+.016*sin(q*pi))
        return f.p(t,a,.00036+.00158*sin(pi*v)+v*v*(.0021+.0018*q))
    fan('Pectoral',RAYS['Pectoral'],pectoral)
    fan('Pelvic',RAYS['Pelvic'],lambda q,v:f.p(.31+.018*q+v*(.089-.052*q),-1.28-q*.19+v*.14,v*.0025))
    for sign in (-1,1):
        for k in range(FINLETS_PER_SIDE):
            t=.683+.022*k+.0027*sin(4.2*k+f.i+sign)
            a=sign*pi/2
            l=rng.uniform(.0035,.0064)*(1-k*.04)
            b=f.p(t,a,-.0007)
            sweep=rng.uniform(.0078,.0112)
            lean=rng.uniform(-.0023,.0013)
            tip=b+f.x*sweep+f.y*(sign*l)+f.n*lean
            end=f.p(t+.018,a,-.00052)
            # Trailing edge curls toward the flank. The split rays converge at the root.
            vs=[]
            for h in range(5):
                q=h/4
                blade=b.lerp(tip,q)+f.y*(sign*.00062*sin(pi*q))
                back=end.lerp(tip,q)+f.x*(.00139*sin(pi*q))
                vs.extend([blade,blade.lerp(back,.51)+f.n*(.00041*sin(pi*q)),back])
            barb.add(vs[:-2],grid(4,3)+[(9,12,10),(10,12,11)])
            ray.tube(vs[::3],[.000253,.00019,.000142,.000107,.000046],5)
    solid(barb.put(f.name+'Finlets',M['fin']),.00019)
    ray.put(f.name+'Rays',M['ray'])
    forks.put(f.name+'Branched rays',M['ray'])


def catch_details(f):
    rng=Random(SEED+116*f.i)
    drops=Batch();blood=Batch();chips=Batch();scales=Batch()
    for i in range(FISH_BEADS[f.i]):
        t=rng.uniform(.162,.731);a=rng.uniform(-1.28,1.35)
        if i%9==0:t=rng.uniform(.04,.086);a=rng.uniform(-.42,.09)
        r=.00035+.00176*rng.random()**3
        drops.ell(f.p(t,a,r*.16),(r,r*rng.uniform(.91,1.44),r*.68),f.frame(t,a),10,6)
    for i in range(BLOOD[f.i]):
        t=rng.gauss(.22,.018);a=rng.uniform(-1.1,-.38);r=rng.uniform(.00013,.00082)
        blood.ell(f.p(t,a,r*.06),(r*.87,r*1.39,r*.32),f.frame(t,a),8,4)
    for i in range(CHIPS[f.i]):
        t=rng.uniform(.275,.77);a=rng.uniform(-.45,1.34);r=rng.uniform(.001,.0039)
        chips.ell(f.p(t,a,.00045),(r*1.4,r,r*.71),f.frame(t,a),7,4)

    for i in range(SCALES//4):
        t=rng.uniform(.225,.73);a=rng.uniform(-1.18,1.24)
        scales.ell(f.p(t,a,.00042),(.00124,.00096,.00015),f.frame(t,a),8,4)
    for b,key,name in ((drops,'water','Saline dew'),(blood,'red','Specks'),(chips,'ice','Lodged rime'),(scales,'silver','Torn scales')):
        o=b.put(f.name+name,M[key],b!=chips)
        if b==chips:soft_chips(o,.73)
        if key=='water':o.visible_shadow=False
# Fucus vesiculosus: each cut frond has a prominent midrib, forked
# flattened blades, scattered paired floats and a ragged terminal.
WRACK=[
 [(-.321,-.389),(-.281,-.426),(-.241,-.421),(-.19,-.447),(-.157,-.434),(-.136,-.441),(-.106,-.444),(-.076,-.427)],
 [(-.249,-.208),(-.212,-.231),(-.184,-.218),(-.164,-.251),(-.148,-.276)],
 [(.085,-.144),(.118,-.146),(.135,-.131),(.183,-.108),(.202,-.051)],
 [(-.367,-.143),(-.317,-.139),(-.291,-.169),(-.246,-.129),(-.23,-.081)]]


def strand_path(points,n,free=False,base_z=None):
    ctrl=[V((x,y,0)) for x,y in points]
    ps=[]
    for i in range(n):
        f=(len(points)-1)*i/(n-1)
        j=min(len(points)-2,int(f));t=f-j
        a,b,c,d=ctrl[max(0,j-1)],ctrl[j],ctrl[j+1],ctrl[min(len(ctrl)-1,j+2)]
        p=b.lerp(c,t*t*(3-2*t))+.5*t*(1-t)*((1-t)*(c-a)-t*(d-b))
        p.x=max(L+.018,min(R-.018,p.x))
        p.y=max(F+.017,min(B-.017,p.y))
        surface=ICE_TREE.ray_cast((p.x,p.y,1.083),(0,0,-1),.17)[0]
        p.z=surface.z if surface else .935
        ps.append(p)
    if base_z is not None:ps[0].z=base_z
    # Limit slopes by bridging the holes. Blur the drape, then curl the edge.
    z=[max(p.z-.93*(V((p.x-p0.x,p.y-p0.y))).length for p in ps) for p0 in ps]
    for l in range(4):z=[.25*(z[max(0,i-1)]+2*z[i]+z[min(n-1,i+1)]) for i in range(n)]
    for i,p in enumerate(ps):
        p.z=z[i]+.0011
        if base_z is not None:p.z+=(base_z-z[0]-.0011)*max(0,1-i/8)**2
        if free:p.z+=.012*smooth01((i/n-.47)*2)
    return ps


def smooth01(q):
    q=max(0,min(1,q));return q*q*(3-2*q)


def sway_tip(o,weights,phase,strength):
    original=[v.co.copy() for v in o.data.vertices]
    for key,d in enumerate((V((-.017,.0061,.0065)),V((.01,-.003,-.002)),V((-.002,.004,.0067)))):
        vs=[p+d*(strength*w*(.84+.16*w)) for p,w in zip(original,weights)]
        marks=[]
        for t in range(-3,127,4):
            gain=exp(-((t-base.GUSTS[0]-phase)/9)**2)+.84*exp(-((t-base.GUSTS[1]-phase)/7)**2)
            angle=t*.228+phase
            val=(.093+.181*sin(angle)+gain,.275+.224*sin(angle+.972)-gain,.39+.32*sin(.33*t+phase)+.172*cos(.187*t))[key]
            marks.append((t,min(1,max(0,val))))
        deformer(o,'Wind %d'%key,vs,marks)


def winkles(p,u,v,n,size,seed):
    """A few rough periwinkles in the weed. The aperture is turned down."""
    rng=Random(seed)
    if n.z<0:n=-n
    radial=u*.67+v*.34+n*.72
    radial.normalize()
    e1=radial.cross(X).normalized()
    e2=radial.cross(e1)
    m=22;rows=155
    vs=[];cols=[]
    # logarithmic shell with alternating olive and blue-black growth bands
    origin=p+radial*(size*.52)
    for i in range(rows):
        q=i/(rows-1)
        angle=q*4.35*tau+1.02
        axis=e1*cos(angle)+e2*sin(angle)
        r=exp(-q*3.65)
        c=origin+axis*(r*.421*size)+radial*(size*(1-r)*1.31)
        for j in range(m):
            t=tau*j/m
            h=r*size*(.586+.043*sin(t*7+q*5)+.013*sin(angle*7))
            pt=c+axis*(h*cos(t))+radial*(h*sin(t)*1.21)
            vs.append(pt)
            c1=V((.023,.031,.043)).lerp(V((.214,.137,.067)),.42+.22*sin(9*t+q*3)+.283*sin(76*q+3*t))
            if i<3:c1=V((.38,.36,.26))*(1-.21*i)
            cols.append(shade(c1*rng.uniform(.71,1.11)))
    mesh('Rough periwinkle',vs,grid(rows,m,True),M['shell'],cols=cols)
    ball('Winkle aperture',origin+e1*size*.21,(size*.59,size*.43,size*.67),M['ink'],(e1,e2,radial),n=17,k=11)


def red_algae():
    # A few broken threads of dulse gathered in the dark wet holdfast
    rng=Random(SEED+193)
    M['wine']=mat('Dulse',(.093,.0092,.016),.239,.08,.482,.063,.00014,830,.48,sss=.13)
    batch=Batch();pores=Batch()
    for cx,cy,r in [(-.282,-.414,.043),(-.101,-.445,.017)]:
        ground=ICE_TREE.ray_cast((cx,cy,1.062),-Z,.171)[0]
        if ground is None:continue
        for j in range(7 if r>.02 else 3):
            phi=rng.uniform(-.83,2.92)
            d=X*cos(phi)+Y*sin(phi)
            rise=rng.uniform(.003,.016)
            reach=r*rng.uniform(.43,1.02)
            right=Z.cross(d)
            path=[]
            for h in range(19):
                q=h/18
                p=ground+d*(reach*q)+Z*(rise*sin(q*pi)-.003*q)+right*(.004*sin(q*7+j)*q)
                if p.y<F+.012:p.y=F+.012
                path.append(p)
            batch.tube(path,[.00084*(1-.79*h/18)*rng.uniform(.67,1.32) for h in range(19)],6)
            for h in (5,8,10,14):
                sg=1 if rng.random()<.5 else -1
                arc=[path[h]+(right*(sg*.011*t)+d*.008*t+Z*.0031*sin(pi*t))*reach/.041 for t in (.0,.3,.6,.91,1)]
                batch.tube(arc,[.00045,.00048,.00048,.00021,.00009],5)
                if j%2:pores.ell(arc[3],(.00057,.00039,.00053),n=5,k=3)
    batch.put('Dulse strands',M['wine'])
    pores.put('Dulse sacs',M['rust'])


def wrack():
    rng=Random(SEED+89)
    M['shell']=pigment(mat('Littorina',(.12,.11,.09),.287,.15,.53,bump=.00014,scale=781))
    red_algae()
    M['blade']=pigment(mat('Kelp blade',(.1,.09,.01),.279,.11,.64,.08,.00033,435,sss=.19))
    # Uneven pigment and colonies of tiny pale reproductive pits
    nt=M['blade'].node_tree;bs=craft.principled(M['blade'])
    primary=bs.inputs['Base Color'].links[0].from_socket
    n1=craft._noise(nt,245,4).outputs[0];n2=craft._noise(nt,1320,3).outputs[0]
    hue=nt.nodes.new('ShaderNodeHueSaturation')
    nt.links.new(primary,hue.inputs['Color'])
    nt.links.new(craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',n1,.182),.447),hue.inputs['Hue'])
    nt.links.new(craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',n2,1.14),.37),hue.inputs['Value'])
    speck=nt.nodes.new('ShaderNodeValToRGB')
    speck.color_ramp.elements[0].position=.657;speck.color_ramp.elements[1].position=.781
    nt.links.new(n2,speck.inputs[0])
    newcol=craft._mix_color(nt,speck.outputs[0],hue.outputs[0],(.43,.327,.078))
    nt.links.new(newcol,bs.inputs['Base Color'])
    nt.links.new(craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',n1,.339),.071),bs.inputs['Roughness'])
    bumpmap(M['blade'],craft._math(nt,'ADD',n1,craft._math(nt,'MULTIPLY',n2,.48)),.000276,.69)
    melt_film(M['blade'],.000327,29)
    M['stipe']=mat('Ochre rib',(.149,.129,.033),.231,.09,.55,bump=.00024,scale=394,var=.63,sss=.16)
    M['sacs']=mat('Gas cells',(.134,.106,.019),.204,.05,.53,bump=.00026,scale=633,var=.31,sss=.22)
    rng2=Random(SEED+550)
    drops=Batch();pits=Batch();ribs=Batch()

    def leaf(ctrl,width,phase,free=False,origin=None,float_count=0):
        n=101 if len(ctrl)>4 else 43
        ps=strand_path(ctrl,n,free,origin)
        vs=[];cs=[];rib=[];m=9
        bubbles=Batch();lions=Batch()
        for i,p in enumerate(ps):
            q=i/(n-1)
            u=(ps[min(n-1,i+1)]-ps[max(0,i-1)]).normalized()
            side=Z.cross(u).normalized();normal=u.cross(side)
            roll=.81*sin(11*q+phase)+.34*cos(q*16.72+phase*3)+.31*sin(q*27.3)
            v=side*cos(roll)+normal*sin(roll)
            w=u.cross(v)
            h=width*(.716+.217*sin(14*q+phase)+.168*cos(31*q+phase*3)+.054*sin(90*q+phase))
            h*=.62+.38*smooth01(q*9)
            if i>=n-4:h*=rng.uniform(.61,1.07)
            for j in range(m):
                t=2*j/(m-1)-1
                shift=h*t*(1+.086*sin(i*1.72+j)+.067*cos(i*.66+j*.6))
                depth=h*(.108*t*t+.091*sin(q*42+t*2)+.084*sin(7*t+q*22))+.00076*exp(-t*t*32)
                p0=p+v*shift+w*depth
                if i>=n-2:p0-=u*rng.uniform(0,.005)
                vs.append(p0)
                if not free and q<.606:
                    if j==4:rib.append(p0+w*.00025)
                    if abs(j-4) in (1,2,3) and rng2.random()<.127:
                        r=rng2.uniform(.000091,.00029)
                        pits.ell(p0+w*.00024,(r*1.14,r,r*.63),(u,v,w),5,3)
                    if j in (1,4,6) and rng2.random()<.066:
                        r=rng2.uniform(.00023,.00107)
                        drops.ell(p0+w*.00026,(r*1.17,r,r*.68),(u,v,w),8,5)
                shade0=V((.034,.059,.009)).lerp(V((.151,.111,.017)),.48+.46*sin(6*q+phase))
                if j==m//2:shade0=V((.218,.157,.041))
                if j in (0,m-1):shade0*=1.54
                cs.append(shade(shade0*rng.uniform(.55,1.22)*(.81+.23*sin(q*21+t))))
            if origin is None and phase<2 and i in (29,48):
                winkles(p+v*h*.21,u,v,w,.0047 if i==29 else .00325,SEED+109*i)
            if i in [int((.224+.246*b)*n) for b in range(float_count)]:
                for sg in (-1,1):
                    r=rng.uniform(.0024,.00373)
                    c=p+v*(sg*h*.58)+w*r*.24
                    bubbles.ell(c,(r*1.61,r*.87,r*.88),(u,v,w),16,10)
                    lions.ell(c+w*r*.839+u*r*.43,(r*.234,r*.167,r*.094),(u,v,w),8,5)
        if rib:ribs.tube(rib,[.00044*(1-.71*k/len(rib)) for k in range(len(rib))],5)
        o=solid(mesh('Bladder wrack',vs,grid(n,m),M['blade'],cols=cs),.00049)
        if free:sway_tip(o,[smooth01((i/(n-1)-.14)*1.32) for i in range(n) for j in range(m)],phase,1.05)
        elif n==101:
            sway_tip(o,[smooth01((i/(n-1)-.65)*2.84) for i in range(n) for j in range(m)],phase+.92,.63)
        if float_count:
            bubbles.put('Pneumatocysts',M['sacs']);lions.put('Frond flecks',M['stipe'])
        return ps
    for i,ctrl in enumerate(WRACK):
        w=rng.uniform(.0078,.0109)
        path=leaf(ctrl,w,.41+i*1.376,False,None,2)
        for j in range(WRACK_FORKS):
            idx=17+j*23
            start=path[idx]
            u=path[idx+1]-path[idx-1];u.z=0;u.normalize()
            v=Z.cross(u)*(-1 if j%2 else 1)
            length=rng.uniform(.04,.071)
            if not i and j==2:
                c=[start, V((-.111,-.427,0)),V((-.083,-.448,0)),V((-.059,-.458,0)),V((-.029,-.454,0))]
            else:
                c=[start,start+(u*.24+v*.31)*length,start+(u*.52+v*.57)*length,start+(u*.98+v*.51)*length]
            leaf([(p.x,p.y) for p in c],w*.728,rng.uniform(0,7),j==2,start.z,1 if j==0 else 0)

    pits.put('Conceptacles',M['stipe'])
    ribs.put('Paired midribs',M['stipe'])
    drops.put('Kelp dew',M['water']).visible_shadow=False
# Liquid motion. All three classes use independent timings. The surface motion
# is a radial pulse running through a string of overlapping shape keys.


def xyzkeys(o,items):
    for f,p,s in items:
        o.location=p
        o.scale=s
        o.keyframe_insert('location',frame=f)
        o.keyframe_insert('scale',frame=f)
    for fc in o.animation_data.action.fcurves:
        for pt in fc.keyframe_points:
            pt.handle_left_type='AUTO_CLAMPED';pt.handle_right_type='AUTO_CLAMPED'


def deformer(o,title,coords,keys):
    if o.data.shape_keys is None:
        o.shape_key_add(name='Basis')
        o.data.shape_keys.name='CATCH_'+o.name[6:]+' deformation'
    k=o.shape_key_add(name=title,from_mix=False)
    k.data.foreach_set('co',np.array(coords,dtype='f').ravel())
    for frame,value in keys:
        k.value=value;k.keyframe_insert('value',frame=frame)
    obj=o.data.shape_keys
    obj.animation_data.action.name='CATCH_'+o.name[6:]+' shape'
    return k


def flow(f,j,fn,length,rad,start,duration,amp=1.4):
    """Cross-section follows the fish; a filament wells and drains."""
    m=10;n=length
    path=[];axes=[]
    for k in range(n):
        q=k/(n-1)
        t,a,d=fn(q)
        p=f.p(t,a,d-.00012)
        x,y,z=f.frame(t,a)
        path.append(p);axes.append((x,z))

    def coords(center):
        vs=[]
        for i,(p,(x,z)) in enumerate(zip(path,axes)):
            q=i/(n-1)
            fade=min(1,(1.0-q)*19,q*17)
            r=rad*(.27+.10*sin(q*29+j)+.14*sin(q*57-j*121))
            pulse=exp(-((q-center)/.091)**2)
            trace=exp(-((q-center+.144)/.211)**2)
            r=(r+rad*(amp*pulse+.42*trace))*max(.013,fade)
            for h in range(m):
                a=h*tau/m
                vs.append(p+x*(cos(a)*r)+z*((sin(a)*.678+.216)*r))
        return vs
    o=mesh(f.name+'Flow %02d'%j,coords(-1),grid(n,m,True,False),M['water'])
    o.visible_shadow=False
    for i in range(12):
        tick=start+duration*i/11
        step=duration/11
        deformer(o,'Pulse%02d'%i,coords(i/11),[(tick-step,0),(tick,1),(tick+step,0)])
    for fc in o.data.shape_keys.animation_data.action.fcurves:
        for pt in fc.keyframe_points:pt.interpolation='LINEAR'


def cheek(f):

    def main(q):
        # down the widest part of the operculum
        return cover(f,0,.868-q*.766,.489-.212*q+.043*sin(14*q+.68)+.03*sin(24*q))

    def feeder(q):
        return cover(f,0,.832-q*(.832-(.868-.567*.766)),.12+(.489-.212*.567+.043*sin(14*.567+.68)+.03*sin(24*.567)-.12)*q+.042*sin(q*pi*4))
    flow(f,0,main,69,.00168,-4,115,1.346)
    flow(f,1,feeder,37,.00143,9,49,1.12)
    o=ball('Cheek brine',(0,0,0),(.00227,.00289,.00191),M['water'],n=24,k=14)
    o.visible_shadow=False
    # creeping and then accelerating as a tributary joins the first drop
    track=[]
    for frame in range(-1,122,2):
        q=.033+.00783*frame+.021*sin(frame*.136)
        t,a,d=main(q)
        pt=f.p(t,a,d+.00058)
        u,v,w=f.frame(t,a)
        from mathutils import Matrix
        o.rotation_euler=Matrix((u,v,w)).transposed().to_euler()
        o.keyframe_insert('rotation_euler',frame=frame)
        r=.697+.38*q+.173*(1+sin(frame*.162))*.5+.23/(1+exp((58-frame)*.67))
        track.append((frame,pt,(r,r*1.23,r)))
    xyzkeys(o,track)
    # beads escaping the lower arch
    bead=ball('Gill pendant',(0,0,0),(.0021,.002,.0023),M['water'],n=19,k=11)
    bead.visible_shadow=False
    x,y,z=f.p(*main(.985))
    xyzkeys(bead,[(frame,(x,y,z-dz),(r,r,k)) for frame,r,k,dz in [(1,.1,.12,0),(28,.72,.68,.0009),(62,1,1.45,.0026),(68,.87,2.23,.0047),(69,.97,1.46,.007),(70,.79,1.56,.018),(71,.44,.61,.027),(72,.01,.01,.03),(73,.1,.1,0),(120,.97,1.23,.002)]])


def runoff(f):
    rng=Random(RUNOFF_SEED+f.i)
    # tributaries converge in pairs
    for j in range(RUNS[f.i]):
        t=(.288,.448,.539,.658)[j//2]+(.033*sin(f.i))
        a=.87+.21*sin(j//2+361*f.i)
        def trace(q):
            q1=q if not j%2 else q*.637
            dt=.031*(1-q) if j%2 else 0
            return t+dt+.011*q1+.004*sin(q1*15+t*291)+.001*sin(q1*39),a-1.65*q1,.00013
        start=rng.uniform(-47,85)
        rad=rng.uniform(.00058,.00104)
        duration=rng.uniform(41,79)
        flow(f,j+2,trace,35 if not f.i else 24,rad,start,duration)
        if not j%2 and start+duration>3:
            # Breakaway water at the tip of the run, flattening into its wake.
            from mathutils import Matrix
            drop=ball(f.name+'Run bead %02d'%j,(0,0,0),(rad*1.86,rad*2.37,rad*1.4),M['water'],n=11,k=7)
            drop.visible_shadow=False
            keys=[]
            for step in range(23):
                q=step/22
                t1,a1,d1=trace(q)
                pt=f.p(t1,a1,d1+.00024)
                axes=f.frame(t1,a1)
                frame=start+duration*q
                drop.rotation_euler=Matrix(axes).transposed().to_euler('XYZ',drop.rotation_euler)
                drop.keyframe_insert('rotation_euler',frame=frame)
                r=.007+smooth01(q*11)*smooth01((1.-q)*12)*(.867+.153*sin(q*19+t1*12)+.297*smooth01((q-.52)*11))
                keys.append((frame,pt,(r,1.21*r,r)))
            xyzkeys(drop,keys)
    if not f.i:cheek(f)


def splash_crown(land):
    """Circumferential depression and short asymmetric Worthington jet."""
    rng=Random(SEED+42)
    vs=[];n=70
    for q in (0,.23,.59,.87,1):
        for j in range(n):
            a=tau*j/n
            spire=(.5+.5*sin(7*a+.41*sin(3*a)))**6
            r=(.0033+.00375*q+.00043*sin(a*4+q*2)+.00038*sin(a*9))*(1+.08*spire)
            z=.00019+q*(.0047+.00146*cos(a*4)+q*q*.00679*spire)+rng.uniform(-.00024,.00024)
            vs.append((r*cos(a),r*.77*sin(a),z))
    rim=solid(mesh('Crown splash',vs,grid(5,n,True,True),M['water']),.00032)
    rim.visible_shadow=False
    xyzkeys(rim,[(h+t,land,(r,r,k)) for h in base.ICE_HITS for t,r,k in [(-1,.001,.001),(0,.56,.43),(1,1,1.01),(2,1.214,.54),(3,1.36,.026),(4,.001,.001)]])
    jet=ball('Rebound',(0,0,0),(.00146,.00124,.00402),M['water'],n=18,k=11)
    jet.visible_shadow=False
    xyzkeys(jet,[(h+t,land+Z*dz,(r,r,k)) for h in base.ICE_HITS for t,r,k,dz in [(0,.001,.001,0),(1,.41,.35,.001),(2,1,1.38,.0041),(3,.66,.827,.0031),(4,.33,.4,.0014),(5,.001,.001,0)]])
    # A few flaked scales drift from the rear of the channel toward the cascade
    for i in range(7):
        x=LX+rng.choice((-1,1))*rng.uniform(.013,.043)
        y=F+rng.uniform(.019,.036)
        r=rng.uniform(.00087,.00161)
        o=ball('Drifting fleck',(0,0,0),(r,r*.82,.00014),M['silver'],n=13,k=6)
        for dt in range(0,129,8):
            o.location=(x+.0014*sin(dt*.082+i*97),y-.0095*dt/120,.86576+.00021*sin(dt*.39+i))
            o.rotation_euler=(.13*sin(dt*.17+i),.17*cos(dt*.12+2*i),.011*dt+i*71)
            o.keyframe_insert('location',frame=dt);o.keyframe_insert('rotation_euler',frame=dt)
    froth=Batch();groove=Batch();flecks=Batch()
    for i in range(47):
        x=LX+rng.uniform(-.046,.044)
        y=F+rng.choice((.012,.028))+rng.uniform(-.003,.003)
        if abs(x-LX)<.011:continue
        r=rng.uniform(.00029,.00112)
        froth.ell(V((x,y,.86591)),(r,r,r*.86),n=8,k=5)
    for i in range(28):
        start=V((LX+rng.uniform(-.051,.029),F+rng.uniform(.008,.021),.86396))
        reach=rng.uniform(.009,.023)
        path=[start+X*(reach*k/8)+Y*(.00023*k+.00026*sin(k/.91+i))+Z*rng.uniform(-.000055,.00012) for k in range(9)]
        groove.tube(path,[.000214*sin(k*pi/9+.046) for k in range(9)],4)
    for i in range(17):
        p=V((LX+rng.uniform(-.042,.044),F+rng.uniform(.011,.027),.86441))
        flecks.ell(p,(.00065,.00046,.00034),n=7,k=4)
    groove.put('Drain wear',M['rust'])
    froth.put('Gutter froth',M['water']).visible_shadow=False
    flecks.put('Tide flecks',M['weed'])


def pendant():
    """Actual release, neck recoil, and two timed impacts in the 60 mm hollow."""
    anchor=V((LX,LY+.00083,LZ-.0346))
    m=24
    rings=[(.0001,.23),(.42,.268),(.71,.393),(.94,.611),(1.,.881),(.926,1.22),(.709,1.58),(.386,1.949),(.274,2.33),(.322,2.79),(.56,3.43),(.84,3.89)]
    # local origin at the shoulder; negative Z downwards

    def points(roundness):
        pts=[]
        for i,(r,z) in enumerate(rings):
            phi=pi*i/(len(rings)-1)
            for j in range(m):
                a=tau*j/m
                rr=(r*(1-roundness)+max(.001,sin(phi))*roundness)*.00491
                zz=(z-3.46)*.00429*(1-roundness)+(-cos(phi)*.00429)*roundness
                pts.append((rr*cos(a)+.00031*(1-roundness)*sin(phi*3),rr*sin(a)*(1+.025*sin(3*a+phi)),zz))
        return pts
    o=mesh('Drop',points(0),grid(len(rings),m,True,True),M['water'])
    o.visible_shadow=False
    land=V((LX-.00076,LY+.0018,.8653))
    keys=[];forms=[]
    for h in (*base.ICE_HITS,145):
        for dt,r,k,dz in [(-49,.163,.163,0),(-37,.619,.513,0),(-22,.81,.68,0),(-8,.91,.677,0),(-5,1,.869,0),(-4,1.033,1.032,0),(-3,.937,1.09,.004),(-2,.98,1.24,.018),(-1,.859,1.73,.036)]:
            keys.append((h+dt,anchor+V((0,0,-dz)),(r,r,k)))
        keys.extend([(h,land+Z*.001,(1.26,1.1,.62)),(h+1,land,(1.67,1.22,.09)),(h+2,land,(.001,)*3),(h+2.7,anchor,(.001,)*3)])
        forms.extend([(h-4,0),(h-3,.34),(h-2,1),(h+2,1),(h+2.7,0)])
    xyzkeys(o,keys)
    deformer(o,'Release',points(1),forms)
    # A second short beard catches the light when the long one detaches
    trail=ball('Crown of water',(0,0,0),(.00197,.00182,.00442),M['water'],n=20,k=13)
    trail.visible_shadow=False
    xyzkeys(trail,[(h+t,anchor-Z*(k*.0041),(r,r,k)) for h in (*base.ICE_HITS,145) for t,r,k in [(-48,.49,.36),(-9,.86,.7),(-4,.78,.95),(-3,.51,1.53),(-2,.38,1.77),(-1,.36,.66),(0,.74,.42),(2,.62,.56)]])
    # narrow sunken well flush with top of rim
    well()
    splash_crown(land)
    rng=Random(SEED+917)
    for i in range(SPLASH_BEADS):
        dv=V((rng.uniform(-.016,.016),rng.uniform(-.0032,.011),rng.uniform(.006,.024)))
        r=rng.uniform(.00046,.00134)
        o=ball('Splash',(0,0,0),(r,r,r*1.22),M['water'],n=11,k=6)
        o.visible_shadow=False
        xyzkeys(o,[(h+t,land+dv*ratio+Z*add,(k,)*3) for h in base.ICE_HITS for t,ratio,add,k in [(-1,0,0,.001),(0,.12,.00051,.46),(1,.44,.0023,1),(2,.7,.00072,.88),(3,1,-dv.z,.42),(4,1,-dv.z,.001)]])
    for i in range(2):
        ring=line('Impact ring',[V((cos(tau*k/48),sin(tau*k/48),0))*.01 for k in range(49)],.0004,M['water'],6)
        ring.visible_shadow=False
        xyzkeys(ring,[(h+t+i*1.74,land,(r,r*.557,s)) for h in base.ICE_HITS for t,r,s in [(-1,.01,.001),(0,.26,.43),(2,.82,1.34),(5,1.35,.56),(8,1.61,.001)]])



def weeps():
    """Secondary beads wet the underside of the ice. Four earlier/later
    releases are small enough to lose themselves in the overflow."""
    rng=Random(SEED+1722)
    for j,dx in enumerate((-.0394,-.033,-.019,-.014,.014,.023,.029,.038)):
        x=LX+dx
        # Hang each drop at a low point on the underside of the rim.
        # A drop further back on the overhang disappears behind the edge.
        low=[]
        for k in range(18):
            y=F+.00512+k*.000494
            xx=x+.00094*cos(k*2.371+j)
            h,n,ii,d=ICE_TREE.ray_cast((xx,y,.872),Z,.102)
            if h is not None and h.z>.906:low.append((h.z+.8*(y-F),h))
        if not low:continue
        p=min(low,key=lambda item:item[0])[1]+Z*.00019
        r=rng.uniform(.00159,.00234)
        dome=ball('Pendant foot',p,(r,r*.93,r*1.18),M['water'],n=12,k=7)
        dome.visible_shadow=False
        o=ball('Lenslet %02d'%j,(0,0,0),(r,r*.87,r*1.07),M['water'],n=12,k=8)
        o.visible_shadow=False
        keys=[]
        if j%2:
            hit=(22,58,78,111)[j//2]
            down=p.z-.8656
            for dt,rad,length,h in [(-75,.35,.21,0),(-36,.69,.74,0),(-11,.93,1.26,0),(-5,.954,1.86,0),(-4,1,2.04,0),(-3,1.,1.61,.089),(-2,.91,1.82,.295),(-1,.847,2.14,.61),(0,1.36,.37,1),(1,2.16,.107,1),(2,.001,.001,1),(3,.001,.001,0),(6,.27,.22,0),(40,.66,.97,0),(105,.88,1.44,0)]:
                dz=r*length*(1-h)+h*down
                keys.append((hit+dt,p-Z*dz,(rad,rad,length)))
        else:
            for frame in range(-2,128,6):
                q=(frame+5)/135
                a=j*.046+.72+.256*q+.052*sin(frame*.16+j)
                b=1.16+.17*sin(.294*frame+j*11)+1.17*q
                keys.append((frame,p-Z*(r*b),(a,a,b)))
        xyzkeys(o,keys)


def animation():
    for i in range(len(FISH)):runoff(Fish(i))
    pendant()
    weeps()


def build():
    global coll,M
    coll=bpy.data.collections.new('CATCH')
    bpy.context.scene.collection.children.link(coll)
    M=materials()
    translucency()
    fin_patina(M['sail'])
    tray()
    ice()
    for i in range(len(FISH)):
        f=Fish(i)
        f.body();f.head();fins(f);catch_details(f)
    wrack()
    lens_dew()
    animation()
