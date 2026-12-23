"""Tranquility Base • the fixed landmark.

Sculpt the *existing* halves in mm relative to MARKER, with +Z still at site
datum. Bed.pinned protects the contact contour shared with GRIT.
The west side is very dark in S4. Most of the resolution is on the worn south crown,
the east break and the wall of the small, northern half that faces the gap.

Sculpting starts with sculpt() and the site tables STEPS, SPALLS, BITES,
PERCUSSION, RIFT and PORES. Points are E, N, height in millimetres. Change
the joint in terrace() and runout(). For tonal balance use mantle(),
weather() and rind(). Free fragments belong to GRIT. No animation,
camera dependence, displacement modifier or render-time Python.

"""
import math
import numpy as np
import bpy
import base as B
import region_stone_fabric as fabric
from mathutils.bvhtree import BVHTree

SEED = 19690721
SOUTH, NORTH = 0, 1
N_STEPS, N_FACETS, N_SPALLS, N_BITES = 3, 7, 14, 6
N_VESICLES, N_UNDERCUTS, N_SHELTER, N_PLUG = 36, 11, 7, 2
N_LIPS, N_INCLUSIONS, N_BASE_GRAINS = 8, 35, 80
N_BRANCHES, N_SEAMS, N_FLOUR, N_EXPOSURES = 4, 3, 8, 3
N_ROUNDED, N_TRANSITIONS = 4, 5
# First pass, extra contact triangles and final caps (including the original
# 10,856 faces). The three attached-detail meshes use another 7,736.
SURFACE_BUDGET = 176000
TOE_FACES = (10000, 4600)
LOBE_CAP = (173000, 69900)
SCALE = .495                        # metres per side on the frontal chart
BASE_Z = -10.
CENTRE = np.array([*B.STONE_XY, 0.])


def unit(v):
    v = np.asarray(v)
    return v / np.maximum(np.linalg.norm(v,axis=-1,keepdims=True), 1e-12)


def dot(p,d):
    return p[:,0]*d[0] + p[:,1]*d[1] + p[:,2]*d[2]


def smooth(a,b,t):
    x = np.clip((t-a)/(b-a),0,1)
    return x*x*(3.-2*x)


def ease(t,r):
    """Slightly worn arris, r is in mm."""
    return np.maximum(t,0.) + .25/r*np.maximum(0.,r-np.abs(t))**2


def course(p):
    return smooth(BASE_Z,25.,p[:,2])


def stain(p,c,scale):
    return np.exp(-np.sum(((p-c)/scale)**2,axis=-1))


def field(p,s,n,linear=False):
    """Continuous fractured stone grain. Rotated lattices in real units."""
    rng = np.random.default_rng(SEED+n)
    rot,_ = np.linalg.qr(rng.normal(size=(3,3)))
    q=(p@rot)/s+rng.uniform(-15,15,3)
    i=np.floor(q).astype(np.int32)
    f=q-i
    if not linear:
        f=f*f*(3.-2.*f)
    x,y,z=f.T
    a,b,c=i.T
    values=rng.normal(size=32768)
    def at(j,k,l):
        return values[((a+j)*1291+(b+k)*103+(c+l)) & 32767]
    def layer(l):
        return ((1.-x)*at(0,0,l)+x*at(1,0,l))*(1.-y)+((1.-x)*at(0,1,l)+x*at(1,1,l))*y
    return layer(0)*(1.-z)+layer(1)*z

# --- continuous mesh refinement. Each edge has just one midpoint, including
# at changes of density. The original coarse soil intersection is preserved.


def normal(p,t):
    a,b,c=p[t.T]
    n=np.cross(b-a,c-a)
    return unit(np.column_stack([sum(np.bincount(ii,weights=w,minlength=len(p))
                                      for ii in t.T) for w in n.T]))


def relax(p,t,passes,full=False):
    a=t.ravel()
    b=t[:,(1,2,0)].ravel()
    weights=np.maximum(1,np.bincount(a,minlength=len(p)))[:,None]
    for amount in passes:
        adjacent=np.column_stack([np.bincount(a,weights=w,minlength=len(p)) for w in p[b].T])/weights
        p+=(1. if full else course(p)[:,None])*amount*(adjacent-p)
    return p


def refine(p,t,threshold,maxfaces,bottom=BASE_Z+1):
    """Bisect long edges adaptively. Avoid point fans at the original poles."""
    for iteration in range(6):
        a=t.ravel()
        b=t[:,(1,2,0)].ravel()
        ids,reverse=np.unique(np.minimum(a,b).astype(np.int64)*len(p)+np.maximum(a,b),return_inverse=True)
        u,v=ids//len(p),ids%len(p)
        midpoint=(p[u]+p[v])*.5
        merit=np.linalg.norm(p[u,:3]-p[v,:3],axis=1)/threshold(midpoint[:,:3])
        merit[midpoint[:,2] < bottom]=0.
        split=merit>1.
        count=(maxfaces-len(t))//2
        if count<=0 or not split.any():
            break
        if split.sum()>count:
            split[:]=False
            split[np.argpartition(merit,-count)[-count:]]=True
        m=np.where(split,len(p)-1+np.cumsum(split),-1)[reverse].reshape(-1,3)
        p=np.vstack([p,midpoint[split]])
        mask=m>=0
        k=mask.sum(axis=1)
        parts=[t[k==0]]
        def tri(x,y,z):
            parts.append(np.stack([x,y,z],axis=1))
        all3=k==3
        i,j,l=t[all3].T
        ij,jl,li=m[all3].T
        tri(i,ij,li);tri(j,jl,ij);tri(l,li,jl);tri(ij,jl,li)
        for q in range(3):
            order=[q,(q+1)%3,(q+2)%3]
            one=(k==1)&mask[:,q]
            i,j,l=t[one][:,order].T
            ij=m[one,q]
            tri(i,ij,l);tri(ij,j,l)
            two=(k==2)&~mask[:,q]
            i,j,l=t[two][:,order].T
            _,jl,li=m[two][:,order].T
            tri(l,li,jl)
            choose=np.sum((p[jl,:3]-p[i,:3])**2,axis=1)<np.sum((p[li,:3]-p[j,:3])**2,axis=1)
            tri(i,j,np.where(choose,jl,li))
            tri(np.where(choose,i,j),jl,li)
        t=np.vstack(parts).astype(np.int32)
        if len(t)>=maxfaces-1:
            break
    return p,t


def spacing(p):
    x,y,z=p.T
    light=np.maximum(smooth(-54,85,x),smooth(154,237,z)*smooth(-146.,24.,x))
    return (9.2-5.8*light+6.*smooth(6.,-25.,z)+
            4.*smooth(50,135,y)*smooth(170,75,x)*smooth(160,30,z))


def source_mesh(mesh):
    p=np.empty(len(mesh.vertices)*3,np.float32)
    mesh.vertices.foreach_get('co',p)
    p=(p.reshape(-1,3)-CENTRE)*1000.
    t=np.empty(len(mesh.polygons)*3,np.int32)
    mesh.loops.foreach_get('vertex_index',t)
    t=t.reshape(-1,3)
    ids=np.arange(len(p))
    top=ids.copy()
    np.maximum.at(top,t.min(1),t.max(1))
    bounds=np.r_[0,1+np.where(np.maximum.accumulate(top)==ids)[0]]
    assert len(bounds)==3, "Expected the two original unmodified islands"
    lobes=[(p[i:j].copy(),t[(t[:,0]>=i)&(t[:,0]<j)]-i) for i,j in zip(bounds,bounds[1:])]
    return sorted(lobes,key=lambda pair: pair[0][:,1].mean())

# --- Broad shoulders and the joint between the two halves.


def planes(p,half):
    """Clip a few faces along the radial direction. No buried vertex moves."""
    q=p.copy()
    # Normal, point, rounding radius and amount. Different edge histories.
    if half==SOUTH:
        centre=(-58,-114,34)
        spec=[
            ((1,-.33,.118),(120,-155,135),4.,.95),
            ((1,-.98,.26),(98,-220,157),9.,.90),
            ((.72,.035,1),(116,-135,274),7.,.95),
            ((.39,-.79,.78),(71,-214,223),6.,.96),
            ((.63,.63,.98),(92,-98,282),3.4,.98),
            ((-.085,-.45,1),(29,-180,263),13.,.87),
            ((.31,-1,.065),(68,-238,170),6.,.94),
            ((-.19,-.08,1),(-135,-87,266),14.,.72)]
    else:
        centre=(57,79,25)
        spec=[
            ((.65,-1.,.16),(167,21,86),3.5,.96),
            ((1.,-.23,.32),(194,55,83),5.,.95),
            ((.44,-.4,1.),(139,68,130),6.,.98),
            ((-.13,-1.,.61),(90,35,113),5.,.97),
            ((.05,.18,1.),(84,95,171),10.,.94)]
    warp=field(p,32.,7)*1.4+field(p,9.,8)*.56
    for n,point,r,amount in spec:
        d=unit(n)
        ray=unit(q-centre)
        over=dot(q-point,d)-warp
        k=ease(over,r)/np.maximum(.48,dot(ray,d))
        q-=ray*(amount*course(p)*k)[:,None]
    q+=(p-q)*smooth(257.,301.,p[:,2:])*.9
    return q


def joint(p,half):
    """Seven tongues and corresponding sockets from the same broken plane."""
    x,y,z=p.T
    # Tilt of each piece left the top open. Bedding expresses the same
    # fracture profile on both sides, offset in height.
    s=z+.24*x+(.0 if half==SOUTH else 23.)
    a=np.interp(s,[-12,34,53,81,93,118,156,192],
                  [0,7,-10,-3,10,3,-12,6])
    a+=field(p,24,4,True)*3.25
    wall=(smooth(-112,-48,y) if half==SOUTH else smooth(76,26,y))
    weight=course(p)*wall*smooth(-65,30,x)
    p[:,1]+=a*weight
    return p,weight

# A small family of related cleavage planes, tapering into old rock.
# Centre, normal, long-axis hint, length and breadth radii, depth.
STEPS=(
    ((121,-93,168),(.91,.4,.03),(.25,-.6,1.),67.,24.,11.8),
    ((105,-200,89),(.78,-.62,.03),(.4,.74,.37),61.,22.,9.),
    ((159,16,86),(.35,-.87,.42),(.6,.23,-.7),44.,16.,8.4))
SPALLS=(
    ((112,-136,258),(.91,-.21,.48),(.6,.3,-1),26,10,6),
    ((112,-170,228),(1,-.2,.28),(.1,1,.6),22,12,5),
    ((120,-97,182),(.84,.5,.45),(.44,-.2,-1),20,17,6),
    ((140,-84,96),(1,-.1,0),(.2,-.55,.8),33,18,6.5),
    ((93,-74,229),(.5,.8,.48),(.7,-.5,.7),20,11,5.8),
    ((71,-208,236),(.36,-.7,.8),(.7,.29,.3),32,16,10),
    ((92,-228,160),(.62,-1,.2),(-.12,.37,1),24,20,8),
    ((74,-242,112),(.48,-.9,0),(1.,.5,.26),23,12,7),
    ((133,-133,43),(1,.02,.2),(-.2,.45,.55),16,15,4),
    ((53,-130,283),(.14,-.3,1),(.5,1,.2),28,14,8),
    ((146,42,112),(.44,-.65,.78),(.65,.35,-.8),23,18,7),
    ((196,29,61),(.63,-.74,.12),(.02,-.3,.65),25,13,7),
    ((103,60,151),(.36,-.60,.6),(.51,-.5,-1.),24,17,5.5),
    ((126,28,83),(.02,-1,.15),(.7,0,-.3),12,11,5.6))
BITES=(
    ((139,-80,105),(.89,.24,.11),(.19,-.9,.4),9,9,5),
    ((136,-76,116),(.94,.25,.1),(.11,-.81,.4),10,6,3.4),
    ((145,-82,85),(.91,.28,.1),(.1,-.6,.7),8,6,3.8),
    ((116,-98,192),(.9,.39,.21),(.4,-.6,-.32),10,6,4),
    ((121,-90,182),(.8,.4,.2),(.1,-.62,.5),8,6,4.4),
    ((129,-88,170),(.82,.45,.11),(.5,-.8,-.5),10,7,4.5))


def axes(d,r):
    v=unit(np.cross(d,r))
    return np.cross(v,d),v


def shelling(p,half):
    damage=np.zeros(len(p))
    grit=field(p,5.8,73,True)*.92+field(p,14.,74,True)*1.45
    for c,d,along,l,w,h in STEPS+SPALLS+BITES:
        if (c[1]>0)!=(half==NORTH):
            continue
        d=unit(d)
        a,b=axes(d,along)
        mask=np.sum((p-c)**2,axis=1)<(l+w+h*2)**2
        q=p[mask]-c
        u=dot(q,a)/l
        v=(dot(q,b)+grit[mask])/w
        fade=smooth(-3.9,-1.05,dot(q,d)/w)*smooth(2.65,.92,dot(q,d)/w)
        # A steep broken lip and a longer conchoidal side, interrupted
        # where the plane runs out at an angle.
        cut=np.minimum.reduce([1.-.54*v-.34*np.abs(u+.35),
                               1.+2.75*v+.19*u,
                               1.6-1.72*np.abs(u-.08)+.35*v,
                               2.3-1.72*v-.6*u])
        cut=ease(cut,.11)*fade
        damage[mask]=np.maximum(damage[mask],cut)
        p[mask]-=d*(h*cut)[:,None]
    return p,damage


def relief(p,half,joint_depth,damage):
    n=unit((p-(-45,-104,68)) * (.88,1.61,.92)) if half==SOUTH else unit((p-(60,79,25)) * (.73,1.65,1.04))
    quiet=stain(p,(120,-155,164),(30,48,74)) if half==SOUTH else 0.
    # The exposed mantle has several scales of roughness. Permit a few
    # extremely fine arrises to survive on the younger split.
    broken=course(p)*np.clip(.82+.33*joint_depth+.23*damage+
                             .42*field(p,44.,37)-.92*quiet,.14,1.3)
    depth=field(p,25.,10,True)*1.8+field(p,11.,11,True)*1.2
    depth+=field(p,6.,12,True)*.72+field(p,3.2,13)*.25
    depth-=np.maximum(0.,1.-np.abs(field(p,24.,14,True))*6.)**2*1.15
    p+=n*(depth*broken)[:,None]
    return p,broken,n

# --- E-W projection onto the broken face. Use the photographed material
# as greyscale relief and structure, never its terrestrial hue.


def diffusion(t,x,passes):
    """Low pass on the surface, independent of its parameterization."""
    a,b=t.ravel(),t[:,(1,2,0)].ravel()
    weights=np.maximum(1,np.bincount(a,minlength=len(x)))
    for i in range(passes):
        avg=np.bincount(a,weights=x[b],minlength=len(x))/weights
        x=.38*x+.62*avg
    return x


def projection_coverage(p,t):
    # Where the steep rise turns out of the frontal chart, box projection
    # takes over. Also attenuate any photo relief sampled near a fold.
    pole=unit(np.cross((.37,.92,.183),(-.35,.035,.914)))
    alignment=np.abs(dot(normal(p,t),pole))
    aspect=smooth(.21,.61,alignment)
    return np.minimum(diffusion(t,aspect,3),.72+.28*aspect)


def map_coord(p,half):
    # On the front: across the rock from SSW to NNE, then uphill.
    # The crown has an oblique runout as its normal rolls over toward +Z.
    x,y,z=p.T
    u=.37*x+.92*y+.183*z
    v=-.35*x+.035*y+.914*z
    uv=np.column_stack((u,v,np.zeros(len(x))))/(1000*SCALE)
    uv+=(.637,.29,0.) if half==SOUTH else (.02,.21,0.)
    return uv


def imprint(p,uv,direction,height,broken):
    """Sample the larger chips in relief. Lose the long slopes of the map."""
    sx,sy=height.shape
    X,Y=(uv[:,:2]*[sx,sy]).T
    def sample(xx,yy):
        return height[np.int32(np.floor(yy))%sy,np.int32(np.floor(xx))%sx]
    h=sample(X,Y)
    low=sum(sample(X+xx,Y+yy) for xx in (-32,-13,12,33) for yy in (-31,-12,14,32))*(1./16)
    depth=16.*(h-low)
    return p+direction*(depth*broken)[:,None]

FLOUR=(
    ((121,-157,243),(16,17,35)), ((73,-202,219),(19,37,30)),
    ((136,-119,39),(22,27,17)), ((67,-241,88),(18,26,17)),
    ((128,-98,158),(21,23,14)), ((156,54,129),(24,19,15)),
    ((107,36,139),(21,28,24)), ((193,22,11),(33,30,27)))
EXPOSURES=(
    ((129,-103,154),(46,24,56)),
    ((105,-183,74),(27,36,24)),
    ((160,28,99),(28,53,34)))


class Bed:
    """Read the existing ground in site space once. The current sample step is
    smaller than the base mesh cell at the rise. Leave the joint untouched.
    """
    def __init__(self):
        line=np.arange(-350.,351.,25.)
        self.z=np.array([[1000.*B.height(CENTRE[0]+i*.001,CENTRE[1]+j*.001)
                          for j in line] for i in line])
    def clearance(self,p):
        z=self.z
        u,v=(p[:,:2].T+350.)/25.
        i,j=u.astype(int),v.astype(int)
        u-=i
        v-=j
        bed=((1.-u)*z[i,j]+u*z[i+1,j])*(1.-v)+((1.-u)*z[i,j+1]+u*z[i+1,j+1])*v
        return p[:,2]-bed
    def contact(self,p):
        h=self.clearance(p)
        fade=h+field(p,14.,303)*6.+field(p,5.,304)*3.
        crust=smooth(35.,3.,fade)
        low=smooth(12.,-.5,h+field(p,8.,305)*1.7)
        return low,crust

    def pinned(self,p,t):
        # Every original face touched by the bed stays fixed through the
        # coarse sculpt. Relax the strip above it only after refinement.
        return np.unique(t[np.min(self.clearance(p)[t],axis=1)<1.].ravel())

    def refine_toe(self,p,t,half):
        """Finish the last narrow band of visible surface. No stone motion or
        displacement of original mesh vertices where they enter the bed.
        """
        def threshold(q):
            x,y,z=q.T
            step=3.0+1.8*smooth(72.,12.,x)
            if half==SOUTH:
                # Higher sampling on the narrow return catching the sun.
                step-=1.89*stain(q,(75.,-247.,-16.),(22.,16.,18.))
            # The older toe has long triangles whose midpoint is below the
            # bed even though most of one edge catches the light.
            reach=2.+14.*smooth(-175.,-218.,y)*smooth(8.,55.,x)*smooth(180.,128.,x)
            return np.where((x>3.)&(z<10.)&(self.clearance(q)>-reach),step,100.)
        p,t=refine(p,t,threshold,len(t)+TOE_FACES[half],-48.)
        delta=self.clearance(p)
        pins=self.pinned(p,t)
        fixed=p[pins].copy()
        strip=(smooth(2.,9.,delta)*smooth(27.,7.,p[:,2])*smooth(6.,58.,p[:,0]))
        # Give irregular triangles above the pinned contour space to turn.
        strip[pins]=0.
        strip*=diffusion(t,strip,5)
        if half==SOUTH:
            serration=stain(p,(75.,-246.,-19.),(24.,17.,12.))
            strip=np.maximum(strip,.82*serration*smooth(1.65,6.,delta))
            strip[pins]=0.
        candidate=relax(p.copy(),t,[.74,.66,.62,.59],full=True)
        p+=(candidate-p)*strip[:,None]
        mask=strip>0.
        q=p[mask]
        n=unit((q-(-50,-120,-20)) if half==SOUTH else (q-(43,91,-12)))
        grains=field(q,5.,61,True)*.66+field(q,13.,62,True)*1.16+field(q,3.,63)*.24
        p[mask]+=n*(strip[mask]*grains)[:,None]
        p[pins]=fixed
        return p,t


def mantle(p,t,half,joint_depth,damage,broken,bed):
    """Deposit ash at shoulders and in sheltered troughs. Dark exposed heart."""
    x,y,z=p.T
    tone=field(p,47.,52)
    grit=field(p,7.5,53)
    upward=smooth(-.15,.75,normal(p,t)[:,2])
    high=smooth(93,264,z)
    low,foot=bed.contact(p)
    fresh=sum(stain(p,*patch) for patch in EXPOSURES)
    fresh=smooth(.03,.96,fresh+.72*damage+joint_depth*.56+.074*grit)
    ash=np.maximum.reduce([stain(p,*patch) for patch in FLOUR])
    ash=smooth(.06,.9,ash*(.63+upward*.6)+.093*grit)
    ash=np.clip(ash+.61*foot,0,1)
    weathered=(1.-.61*fresh)
    # Slightly cooler core, reflected soil on the dry, grey-tan powder.
    base=(.043+.010*high+.010*upward+.0038*tone+.0017*grit)*weathered
    base+=.011*ash
    rgb=base[:,None]*np.array([1.049,1.,.954])
    rgb+=fresh[:,None]*[-.001,.0005,.0032]
    rgb+=ash[:,None]*[.004,.002,.000]
    strength=np.clip(.47+.44*broken+.21*damage+.13*grit-.34*ash,.27,1.14)
    rough=np.clip(.838+.042*tone+.057*grit+.08*ash-.18*fresh,.59,.96)
    rgb*=(1.-.40*low-.14*foot)[:,None]
    strength=np.clip(strength+.38*foot,.28,1.1)
    # Some tenacious fines survive at the toe. Allow a darker matrix to
    # show through the loose powder in short, interrupted patches. Follow
    # the actual buried edge. Avoid a level tide mark on the face.
    bands=field(p*(.64,.64,1.45),5.7,310,True)+.48*field(p,2.8,311)
    pale=smooth(-.52,.76,bands)
    toe=foot*(.31+.69*pale)
    salt=smooth(.16,.9,field(p,1.9,313,True)+.42*bands)
    rgb*=(1.-.245*foot+.238*toe-.37*low**2)[:,None]
    rgb+=np.column_stack((.026*salt,.024*salt,.022*salt))*(toe*(1.-low))[:,None]
    rough=np.clip(rough+toe*.091,.59,.96)
    ash=ash*(1.-foot)+toe*1.30
    return rgb,strength,rough,ash


def asset(key,file):
    import assets
    im=bpy.data.images.load(assets.path(key,file),check_existing=False)
    im.name='STONE_'+key+'.'+file
    im.colorspace_settings.name='Non-Color'
    im.pack()
    return im


def read_height(im):
    w,h=im.size
    data=np.empty(w*h*im.channels,dtype=np.float32)
    im.pixels.foreach_get(data)
    return data.reshape(h,w,-1)[:,:,0].copy()


def basalt(maps):
    """Vary the bare and dusted surfaces, with the shared mild opposition surge."""
    m=bpy.data.materials.new('STONE_Mare • shock surfaces')
    m.diffuse_color=(.048,.046,.044,1.)
    m.use_nodes=True
    nt=m.node_tree
    nt.nodes.clear()
    def put(node,key,v):
        if isinstance(v,bpy.types.NodeSocket):
            nt.links.new(v,node.inputs[key])
        else:node.inputs[key].default_value=v
    def node(kind,x,y,label):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        n.label=label
        return n
    def math_op(op,x,y,a,b,c=None,clamp=False):
        n=node('Math',x,y,'')
        n.operation=op
        n.use_clamp=clamp
        put(n,0,a);put(n,1,b)
        if c is not None:put(n,2,c)
        return n.outputs[0]
    def at(name,x,y,out='Fac'):
        n=node('Attribute',x,y,name)
        n.attribute_name='STONE_'+name
        return n.outputs[out]
    def photo(img,coord,x,y,box=False):
        n=node('TexImage',x,y,'Luminance')
        n.image=img
        if box:n.projection='BOX';n.projection_blend=.32
        put(n,0,coord)
        return n.outputs[0]
    def scaled(col,value,x,y):
        n=node('VectorMath',x,y,'')
        n.operation='SCALE'
        put(n,0,col);put(n,'Scale',value)
        return n.outputs[0]
    def multiply(a,b,x,y):
        return math_op('MULTIPLY',x,y,a,b)
    def bump(h,st,dist,x,y,prior=None):
        n=node('Bump',x,y,'')
        put(n,'Height',h);put(n,'Distance',dist);put(n,'Strength',st)
        if prior:put(n,'Normal',prior)
        return n.outputs[0]
    incoming=node('NewGeometry',-1930,970,'').outputs['Incoming']
    v=node('VectorMath',-1690,970,'Phase')
    v.operation='DOT_PRODUCT'
    put(v,0,incoming);put(v,1,B.LM_SUN)
    flat=math_op('MAXIMUM',-1480,970,v.outputs['Value'],0.)
    phase=math_op('POWER',-1270,970,flat,11.)
    surge=math_op('MULTIPLY_ADD',-1060,970,phase,.23,.74)
    local=at('Stone UV',-1900,355,'Vector')
    coord=node('TexCoord',-1930,-220,'').outputs['Object']
    dry=photo(maps[2],scaled(coord,1/.74,-1720,-220),-1480,-220,True)
    view=photo(maps[0],local,-1640,480)
    rolled=photo(maps[0],scaled(coord,1./.524,-2170,40),-1970,40,True)
    mix=node('MixRGB',-1280,590,'Project steep returns')
    aspect=at('Aspect',-1830,710)
    put(mix,0,aspect);put(mix,1,rolled);put(mix,2,view)
    fault=mix.outputs[0]
    large=photo(maps[1],local,-1600,110)
    grain=node('TexNoise',-1510,-595,'Grain')
    for key,val in (('Vector',coord),('Scale',785.),('Detail',2.4),('Roughness',.6)):put(grain,key,val)
    fleck=grain.outputs['Fac']
    # Mineral flecks and mottling are restrained on the broad south facet.
    band=math_op('MULTIPLY_ADD',-1180,410,fault,3.32,-1.47)
    band=math_op('MULTIPLY_ADD',-970,355,dry,.75,band)
    band=math_op('MULTIPLY_ADD',-740,375,fleck,.91,band)
    diff=math_op('SUBTRACT',-530,375,band,.781)
    soil=photo(maps[3],scaled(coord,1/.348,-1660,-1180),-1440,-1180,True)
    coat=at('Fines',-1060,-1280)
    gain=at('Break',-900,-50)
    contrast=math_op('MULTIPLY_ADD',-300,400,diff,gain,1.)
    contrast=math_op('MAXIMUM',-80,400,contrast,.18)
    value=multiply(contrast,surge,130,570)
    mineral=at('Seam',-310,1290)
    interrupted=math_op('MULTIPLY_ADD',-300,990,fleck,6.5,-2.95,True)
    laths=multiply(mineral,interrupted,70,990)
    vein=math_op('MULTIPLY_ADD',280,1020,laths,1.57,1.)
    rgb=scaled(at('Patina',-150,830,'Color'),multiply(value,vein,365,700),584,805)
    # Unresolved grey powder on weathered basalt returns a little extra
    # diffuse light down-Sun, in addition to bare rock backscatter. Keep
    # the opposition lobe of the underlying rock identical to the site.
    dust=scaled((.026,.0245,.023),phase,580,1060)
    coat_light=node('VectorMath',785,815,'Fine dust return')
    coat_light.operation='ADD'
    put(coat_light,0,rgb);put(coat_light,1,dust)
    rgb=coat_light.outputs[0]
    coarse=bump(large,multiply(multiply(gain,aspect,-910,-360),.64,-660,-100),.0125,-420,-110)
    med=bump(fault,multiply(gain,.51,-480,-390),.0018,-190,-190,coarse)
    fine=bump(dry,multiply(gain,.34,-255,-548),.002,55,-250,med)
    out=bump(fleck,multiply(gain,.41,-80,-783),.00072,315,-345,fine)
    # Steep edges collect only isolated islands of fines, subdued on
    # the worn plane. Let the larger clumps weather out in the low strip.
    chips=math_op('MULTIPLY_ADD',-1180,-1210,soil,3.45,-1.04,True)
    specks=math_op('MULTIPLY_ADD',-875,-985,chips,.64,.64)
    coarse_coat=multiply(specks,coat,-445,-970)
    out=bump(soil,multiply(coarse_coat,.79,-210,-1100),.0064,592,-581,out)
    out=bump(laths,.54,.00047,804,-565,out)
    # Broken grain boundaries and tiny vesicles on the fresh plane. Powder
    # suppresses the crystal response and collects in shallow depressions.
    micro=photo(fabric.matrix(),scaled(coord,1./fabric.SPAN,-450,-1530),-212,-1530,True)
    parts=node('SeparateXYZ',98,-1540,'Relief, mineral tone and polish')
    put(parts,0,micro)
    h,g,r=parts.outputs
    active=math_op('MULTIPLY_ADD',285,-1470,gain,.70,.37)
    active=math_op('MULTIPLY_ADD',497,-1310,coat,-.38,active,True)
    out=bump(h,active,.00199,1040,-611,out)
    # A little missing material below the jagged edge of an existing split.
    parts=node('SeparateXYZ',-122,1660,'Submillimetre fracture')
    put(parts,0,at('Cleavage',-331,1650,'Vector'))
    offset=math_op('MULTIPLY_ADD',105,1800,fleck,.79,-.395)
    coord=math_op('ADD',301,1720,parts.outputs[0],offset)
    gap=math_op('ABSOLUTE',513,1720,coord,0.)
    core=math_op('MULTIPLY_ADD',733,1720,gap,-2.62,1.31,True)
    seen=multiply(parts.outputs[1],core,940,1750)
    shade=math_op('MULTIPLY_ADD',1150,1750,seen,-.95,1.)
    out=bump(shade,.88,.00071,1340,-631,out)
    rgb=scaled(rgb,shade,950,1090)
    variation=math_op('MULTIPLY_ADD',775,-975,g,1.84,-.92)
    value=math_op('MULTIPLY_ADD',968,-920,variation,active,1.)
    rgb=scaled(rgb,value,1175,817)
    rough_change=math_op('MULTIPLY_ADD',779,-1210,r,.57,-.285)
    rough=math_op('MULTIPLY_ADD',1190,249,rough_change,active,
                  at('Roughness',812,230),True)
    p=node('BsdfPrincipled',1610,440,'Mare basalt')
    put(p,'Base Color',rgb)
    put(p,'Roughness',rough)
    put(p,'Normal',out)
    put(p,'Specular IOR Level',.096)
    put(node('OutputMaterial',1920,440,''),'Surface',p.outputs[0])
    return m

# Broken vesicles. Individual coordinates specify the areas of fresh exposure,
# not thin surface decals. The first two have partial plugs of compacted dust.
# Centres approximately at the exposed surface, major radii in mm.
PORES=(
    ((110,-169,232),5.4), ((172,52,109),4.2),
    ((90,-227,194),5.9), ((126,-143,54),4.2), ((102,-190,204),2.9),
    ((119,-141,220),3.8), ((135,57,128),3.7),
    ((111,-180,118),3.46), ((138,-98,85),3.8), ((85,-211,210),4.1),
    ((191,32,76),3.1), ((119,-95,115),1.9), ((130,-103,104),2.3),
    ((120,-176,143),2.0), ((103,-192,189),1.6), ((77,-220,207),1.1),
    ((106,-163,224),1.8), ((121,-147,228),1.2), ((115,-166,217),2.3),
    ((128,-134,40),1.6), ((138,-123,52),2.4), ((115,-162,39),3.1),
    ((144,-90,63),1.1), ((102,-208,57),3.6), ((106,-205,51),1.5),
    ((124,-154,114),1.4), ((97,-225,148),2.1), ((84,-151,268),4.2),
    ((107,45,133),2.3), ((124,42,126),1.4), ((109,52,145),1.5),
    ((176,34,102),2.1), ((192,36,65),1.45), ((170,29,85),1.1),
    ((180,28,46),3.3), ((169,26,52),2.1))

# A fork from the large split, a subsidiary break at the lip and one short
# fracture on the opposite side. The curves taper out into the matrix.
BRANCHES=(
    (1.20,((149,-52,112),(138,-77,117),(131,-91,125),(130,-106,120),
           (122,-120,125),(116,-134,123),(116,-144,126),(110,-153,123))),
    (.65,((131,-91,125),(127,-99,132),(126,-101,143),(124,-109,150),
          (120,-107,161))),
    (.85,((91,-214,217),(93,-205,209),(103,-190,197),(108,-186,183),
          (109,-173,177),(108,-170,168),(115,-163,163))),
    (.88,((156,17,95),(165,37,111),(175,45,104),(179,61,99),
          (185,68,90),(184,73,84))))


def cavity_sites(p,t,half):
    # Average the facet and vertex normals to follow the slope at the opening.
    tree=BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
    n=normal(p,t)
    rng=np.random.default_rng(SEED+33)
    sites=[]
    for index,(seed,r) in enumerate(PORES):
        if (seed[1]>0)!=(half==NORTH):continue
        v,w,i,dist=tree.find_nearest(seed)
        d=unit(np.asarray(w)+n[t[i]].mean(0)*2.)
        a,b=axes(d,rng.normal(size=3))
        sites.append((index,np.array(v),d,a,b,r,r*rng.uniform(.60,.95)))
    return sites


def plane_uv(p,half):
    x,y,z=p.T
    if half==SOUTH:
        return .27*x+.94*y,z-.09*x
    return x*.67+y*.71,z-.43*x+.16*y


def fissures(p,half,masking=False):
    """Wide angular trunk, then thin oblique runout. Millimetres."""
    signed=np.full(len(p),40.)
    span=np.zeros(len(p))
    u,v=plane_uv(p,half)
    if not masking:
        u+=field(p,7,92)*1.16+field(p,2,93)*.4
        v+=field(p,6,94)*.94+field(p,1.6,95)*.48
    for size,pts in BRANCHES:
        if (pts[0][1]>0)!=(half==NORTH):continue
        us,vs=plane_uv(np.array(pts),half)
        inside=((u>us.min()-10)&(u<us.max()+10)&(v>vs.min()-10)&
                (v<vs.max()+10)&(p[:,0]>(57 if half==SOUTH else 121)))
        pick=np.nonzero(inside)[0]
        a,b=u[pick],v[pick]
        for k in range(len(pts)-1):
            du,dv=us[k+1]-us[k],vs[k+1]-vs[k]
            l=np.hypot(du,dv)
            x,y=a-us[k],b-vs[k]
            rel=np.clip((du*x+dv*y)/(l*l),0.,1.)
            dist=np.hypot(x-du*rel,y-dv*rel)
            hit=dist<np.abs(signed[pick])
            near=pick[hit]
            signed[near]=dist[hit]*np.where((du*y-dv*x)[hit]<0.,-1.,1.)
            span[near]=size*(1.-.90*(k+rel[hit])/(len(pts)-1))
    return signed,span


def micro_spacing(p,sites,half):
    # Keep edges at the mouths much smaller than the void itself.
    near=np.maximum(.8,np.abs(fissures(p,half,True)[0])*.44-.44)
    near=np.where(near>=4.,100.,near)
    if half==SOUTH:
        d,amount=rift(p,False)
        along=np.maximum(.40,np.abs(d)*.40-.67)
        near=np.where(amount>.05,np.minimum(along,near),near)
    for i,v,d,a,b,r,w in sites:
        distance=np.sqrt((p[:,0]-v[0])**2+(p[:,1]-v[1])**2+(p[:,2]-v[2])**2)
        s=np.maximum(.35,r*.155)+np.maximum(0.,distance-1.48*r)*.70
        near=np.minimum(near,s)
    return near


def vesicles(p,sites,rgb,rough,strength):
    """Re-entrant edges on a few blown-open pockets, with dust on their floors."""
    rng=np.random.default_rng(SEED+81)
    for i,v,d,a,b,r,w in sites:
        select=np.sum((p-v)**2,axis=1)<(r*2.27)**2
        q=p[select]-v
        u,y,k=dot(q,a)/r,dot(q,b)/w,dot(q,d)/r
        rim=np.hypot(u,y)
        phi=np.arctan2(y,u)
        rim*=1.+.106*np.sin(3*phi+i)+.058*np.cos(7*phi+3*i)+.058*field(q,1.83,127)
        # Collapse a bulge onto a hole with a steep rim and off-centre floor.
        deep=i<N_UNDERCUTS
        opening=smooth(1.15,.71 if deep else .45,rim)*smooth(1.74,.5,np.abs(k))
        depth=(.91 if deep else .55)*rng.uniform(.78,1.26)*opening*(1.-.27*rim*rim)
        lip=smooth(.79,1.06,rim)*smooth(1.33,1.06,rim)*smooth(1.48,.43,np.abs(k))
        plug=np.zeros(len(q))
        if i<N_SHELTER:
            # +Z is up even on the steepest wall, so the lower half fills first.
            plug=opening*smooth(.31,-.45,q[:,2]/r-d[2]*depth)
            if i<N_PLUG:plug=np.minimum(1.,.42*opening+plug)
            depth*=1.-(.83 if i<N_PLUG else .36)*plug
        s=(depth*r-r*.042*lip)
        p[select]-=d*s[:,None]
        if deep:
            # Overhang. Increase the radius just behind the mouth.
            p[select]+=((q-dot(q,d)[:,None]*d)*(.16*depth)[:,None])
        factor=1.-.66*opening+.07*lip
        rgb[select]*=factor[:,None]
        floor=np.array((.078,.073,.066))
        rgb[select]=rgb[select]*(1.-plug[:,None])+floor*plug[:,None]
        rough[select]=np.clip(rough[select]+.14*plug-.087*opening,.59,.96)
        strength[select]*=1.-.41*plug


def fracture(p,half,rgb):
    d,w=fissures(p,half)
    q=field(p,2.4,86,True)
    amp=np.clip(1.+.47*q,.36,1.38)*w
    amp*=smooth(-32.,-58.,p[:,1]) if half==SOUTH else smooth(115.,141.,p[:,0])
    trough=amp*smooth(3.18,.21,np.abs(d))
    line=np.clip(amp*1.7,0.,1.)*smooth(.94,.08,np.abs(d))
    # Shear into the wall, away from the steep face.
    n=unit((1.,-.287234,.09) if half==SOUTH else (1.,-.94366,.581))
    p-=(trough*(1.41+.61*np.sign(d)))[:,None]*n
    # Leave a thin, intermittent sliver of fresh rock on the raised bank.
    rim=smooth(.46,1.1,d)*smooth(2.18,1.14,d)*np.clip(amp*(.98+.64*q),0.,1.)
    rgb*=(1.-.52*line+.33*rim)[:,None]
    # Carry the signed distance through the mesh, to resolve the part of
    # the hairline finer than the triangles. Suppress sign flips at a tip.
    weight=smooth(.04,.53,amp)*smooth(1.98,.74,np.abs(d))
    return np.column_stack((np.clip(d,-2.5,2.5),weight,amp))

# Thin mineral-rich bands are discontinuous. They fade before the soil line.
SEAMS=(
    ((125,-143,65),(.18,.39,.92),(28,69,51),1.15),
    ((97,-166,242),(.148,-.63,.69),(32,43,46),.84),
    ((172,36,90),(.37,.405,.59),(34,49,42),.98))


def veins(p,half,rgb,rough):
    jag=2.39*field(p,15,116,True)+.8*field(p,5.5,117,True)+.46*field(p,2.,118)
    pauses=field(p,7.,119)
    influence=np.zeros(len(p))
    for c,n,d,w in SEAMS:
        if (c[1]>0)!=(half==NORTH):continue
        r=np.abs(dot(p-c,unit(n))+jag)
        fine=smooth(2.45*w,.25*w,r)*smooth(-.60,.32,pauses)*stain(p,c,d)
        # Crystal-rich material weathers proud of the darker matrix.
        influence=np.maximum(influence,fine)
        rgb+=fine[:,None]*[.019,.019,.017]
        rough-=.118*fine
    return influence


def rind(p,rgb,rough,ash,strength):
    # Exposed bands of darker matrix. Keep small-scale contrasts subdued
    # on the quiet plane, with a softer response where the powder collects.
    d=field(p,31.,81,True)+.39*field(p,11.,84,True)+.275*field(p,2.,91,True)
    old=smooth(.7,.95,rough)
    bare=smooth(-.43,1.12,d)*(1.-.73*ash)*smooth(22.,90.,p[:,2])
    quiet=stain(p,(116,-154,153),(42.,31.,74.))
    rgb*=((1.-.18*bare)*(.955+.064*ash))[:,None]
    rgb+=(old*bare)[:,None]*(-.00032,.00006,.00096)
    rough[:]=np.clip(rough-.068*bare,.56,.96)
    strength[:]=np.clip(strength*(.95+.19*bare-.18*quiet),.20,1.34)


def detail(p,t,half,attrs):
    sites=cavity_sites(p,t,half)
    # Retain coordinates and attributes on both sides of all split edges.
    data=np.column_stack((p,attrs['Patina'],attrs['Stone UV'],attrs['Break'],
                          attrs['Roughness'],attrs['Fines'],attrs['Aspect']))
    data,t=refine(data,t,lambda q:micro_spacing(q,sites,half),LOBE_CAP[half])
    p,rgb,uv,strength,rough=data[:,:3],data[:,3:6],data[:,6:9],data[:,9],data[:,10]
    vesicles(p,sites,rgb,rough,strength)
    scar=fracture(p,half,rgb)
    if half==SOUTH:parting(p,rgb,rough,data[:,11])
    seam=veins(p,half,rgb,rough)
    rind(p,rgb,rough,data[:,11],strength)
    attrs={'Patina':rgb, 'Break':strength, 'Roughness':rough, 'Stone UV':uv,
           'Fines':data[:,11], 'Aspect':data[:,12], 'Seam':seam,'Cleavage':scar}
    return p,t,attrs,sites


def terrace(p,half):
    """Three terminating shears. A short steep riser and a slow cross slope
    carry the break into the opposite half. Steep faces are in the mesh.
    Distances below are measured in the surface plane, in mm.
    """
    x,y,z=p.T
    if half==SOUTH:
        along=np.interp(z,[29,64,73,101,114,131,152,178,189,215,245,268],
                           [-91,-97,-86,-114,-109,-117,-126,-113,-118,-97,-93,-85])
        skew=1.15*field(p,7.5,139,True)+2.75*field(p,21,141,True)
        u=y-along+skew
        mask=smooth(30.,102.,x)*smooth(35.,91.,z)*smooth(256.,206.,z)
        wall=smooth(-4.4,1.2,u)*smooth(65.,3.,u)*mask
        main=(15.0+3.8*field(p,32.,144))*wall
        ledge=np.interp(y,[-242,-208,-183,-152,-134,-111,-85],
                          [48,69,84,79,93,82,88])
        h=z-ledge+.67*skew
        mask=smooth(30.,86.,x)*smooth(-116.,-160.,y)*smooth(-258.,-212.,y)
        shelf=smooth(1.6,-3.2,h)*smooth(-42.,-5.,h)*mask
        dx=main+10.5*shelf
        p[:,0]-=dx
        dark=np.maximum(wall,shelf)
    else:
        # At the cleft on the north fragment, the same plane breaks across
        # the other face. The lower strip catches the grazing sunlight.
        u=z-np.interp(x,[77,106,125,134,164,183,194,218],
                        [109,112,91,98,72,68,61,77])
        u+=1.9*field(p,11.,155,True)+.73*field(p,4.,154,True)
        dark=smooth(63.,20.,y)*smooth(6.,45.,z)*smooth(55.,112.,x)*smooth(234.,176.,x)
        dark*=smooth(2.,-3.,u)*smooth(-29.,-10.,u)
        p[:,1]+=14.8*dark
    return dark


def runout(p,half):
    """A few ragged step endings where the cleft breaks out at the rim.
    Tangential distances follow the slant of the joint in each fragment.
    """
    x,y,z=p.T
    irregular=field(p,6.,439,True)*1.06+.53*field(p,3.3,440,True)
    if half==SOUTH:
        across=(x-y)*.707107
        along=z-.46*(across-112.)
        rise=(x+y)*.707107
        # Profile in millimetres along the diagonal split.
        trace=((14,0),(32,.6),(40,2.5),(44,0),(55,1.4),(69,1.2),
               (73,6.5),(76,5.1),(85,7.8),(91,.6),(132,0),(153,2.1),
               (158,.1),(164,5.5),(167,4.2),(178,1.3),(185,.2),
               (191,9.3),(196,8.75),(199,5.2),(208,5.45),(213,.9),
               (221,0),(242,3.4),(246,8.4),(249,7.9),(264,1.4),(285,0))
        support=smooth(32.,98.,across)*smooth(204.,148.,across)
        support*=smooth(-68.,-11.,rise)
        d=np.array([.707107,.707107,0])
    else:
        across=.55*x+.835*y
        along=z-.37*(across-97.)
        rise=.835*x-.55*y
        trace=((20,0),(40,2.),(54,1.),(62,4.),(65,6.),(73,2.3),
               (77,1.),(103,.7),(111,6.8),(121,2.),(131,1.6),(145,0))
        support=smooth(56.,92.,across)*smooth(174.,109.,across)
        support*=smooth(15.,80.,rise)
        d=np.array([.835,-.55,0])
    t,h=zip(*trace)
    shear=np.interp(along+irregular,t,h)
    depth=support*np.maximum(0,shear+.54*irregular)*course(p)
    p-=depth[:,None]*d
    return smooth(.45,8.,depth)


def ridges(p,t):
    # Tangential abrasion on the old shoulders; polish is local to the high
    # points. Newer fractures on the joint keep their narrower arrises.
    old=((-128,-135,249),(-59,-70,271),(61,-163,271),(66,126,165))
    slope=np.maximum.reduce([stain(p,c,(51.,45.,39.)) for c in old])
    moved=relax(p.copy(),t,[.56,.55,.55,.43])
    p+=(moved-p)*slope[:,None]


def weather(p,t,half,rgb,strength,rough,terrace_mask):
    # Narrow strip of almost unweathered rock inside the lip. Break up the
    # boundary of the old skin, brown-grey on top and cooler at the joint.
    d=field(p,5.,150)
    bare=smooth(.03,.83,terrace_mask+.125*d)
    rgb*=(1.-.44*bare)[:,None]
    rgb+=bare[:,None]*[.0015,.0017,.0020]
    rough-=bare*.066
    n=normal(p,t)
    average=relax(p.copy(),t,[.54,.49,.48,.47,.47])
    k=np.sum(n*(p-average),axis=1)
    valley=smooth(-.04,-.71,k)
    shoulder=smooth(.04,.75,k)
    strength[:]=np.clip(strength+.28*valley+.16*bare-.08*shoulder,.29,1.28)
    rgb*=(1.-.21*valley+.16*shoulder)[:,None]
    # There is a thin weathered rind on the broad plane. It has come
    # off in patches, showing darker rock here and there.
    if half==SOUTH:
        anchors=(
            ((112,-140,214),(22,29,21)),
            ((122,-169,130),(13,17,37)),
            ((127,-136,172),(19,13,28)),
            ((104,-197,111),(15,24,26)),
            ((121,-143,99),(11,31,16)))
        mantle=sum(stain(p,c,s) for c,s in anchors)
        mottled=field(p,11.5,163,True)
        worn=np.clip(mantle*(1.+.33*d+.36*mottled),0.,1.)
        show=smooth(.43,.87,worn)
        rgb*=(1.-show*.18)[:,None]
        strength*=1.-.21*show
        rough-=show*.065


# Planar fractures radiating out from the joint. Each run stops against
# an oblique break, with a narrower last lip, leaving the worn rind intact
# around it. Spans and depths are in mm on that particular facet.
PERCUSSION=(
    # centre, outward normal, tangent, half spans, cutback, tint
    ((92,-98,241),(.70,.23,.48),(.24,.1,-.32), 26,15,6.,.11),
    ((92,-123,279),(.36,-.23,.91),(-.62,.44,.33), 18,8,3.1,.15),
    ((70,-204,226),(.60,-.68,.18),(.44,.26,.51), 17,7,4.,.18),
    ((69,-68,244),(.39,.61,.25),(-.32,-.23,.77), 31,15,5.,.16),
    ((104,-63,171), (.90,.47,.21), (.03,.26,-1.), 42,21, 9., .22),
    ((118,-67,128), (.78,.55,-.27), (.01,.15,-1.), 32,19, 8., .27),
    ((125,-57,99), (.80,.65,.14), (0.,-.46,.9), 26,23, 10., .16),
    ((135,-47,70), (.83,.69,-.14), (.52,-.6,-.55), 26,17, 9., .24),
    ((129,-101,56),(.99,-.16,-.03),(.1,.87,-.5), 24,10,6., .15),
    ((108,-175,153),(.93,-.53,-.26),(.14,.9,.35), 42,9, 5., .19),
    ((91,-218,117),(.47,-.8,.05),(.2,-.3,.92), 37,14, 6., .13),
    ((97,-200,224),(.89,-.62,.014),(.11,.57,-.84), 22,13, 7., .06),
    ((108,-104,253),(.88,.17,.64),(.17,.69,-.45), 26,12, 7., .06),
    ((180,47,85),(.86,-.73,.24),(.3,.2,-.96), 28,15, 8., .26),
    ((196,76,59),(.95,-.15,-.16),(.28,.66,.6), 36,18, 10., .23),
    ((168,70,114),(.82,-.38,.64),(.38,1.,.12), 33,22, 6., .18),
    ((141,36,98),(.37,-.96,.03),(.73,.38,-.43), 27,14, 8., .16),
    ((176,37,35),(.45,-.83,-.07),(.67,.12,.51), 27,16, 6., .20),
    ((204,39,25),(.84,-.54,.14),(.45,.36,.85),27,16,8.,.18),
)


def percussion(p,half):
    # Taking the minimum of the floor and the side planes produces
    # quite a different reflection from a rounded dimple.
    freshly=np.zeros(len(p))
    grit=field(p,5.5,931,True)+.31*field(p,1.9,933,True)
    stutter=.93*field(p,12.,935,True)+.51*grit
    for i,(c,d,along,r,s,h,tint) in enumerate(PERCUSSION):
        if (c[1]>0)!=(half==NORTH):continue
        ids=np.flatnonzero(np.sum((p-c)**2,axis=1)<(r+s+30.)**2)
        q=p[ids]-c
        d=unit(d)
        a,b=axes(d,along)
        u=dot(q,a)+stutter[ids]
        v=dot(q,b)+.78*grit[ids]
        if i%2:v=-v
        h1=dot(q,d)-.43*grit[ids]-.37*stutter[ids]
        room=np.minimum.reduce([
            (s+v-.08*u)*1.75,
            (s-v+.12*u)*.61,
            (r-u-.32*v)*.78,
            (r+u+.41*v)*1.18,
            (r*.77+u-.78*v)*.75,
            (h+.84*stutter[ids]-.138*v)])
        cut=.89*ease(np.minimum(h1,room),.62)
        cut*=course(p[ids])*smooth(292.,277.,p[ids,2])
        p[ids]-=cut[:,None]*d
        freshly[ids]=np.maximum(freshly[ids],smooth(.14,3.,cut)*tint)
    return freshly


# A shear line running out from the upper end of the dark joint. It
# steps over hard inclusions, changes width and dies out toward the old side.
RIFT=((-207,96,.0),(-196,108,.15),(-188,122,.34),(-179,126,.50),
      (-175,133,.39),(-158,135,.64),(-153,139,.92),(-147,141,1.25),
      (-142,146,1.04),(-129,152,.71),(-122,151,.95),(-117,154,1.17),
      (-107,154,.86),(-103,159,1.39),(-94,161,1.28),(-87,160,.66),
      (-77,165,.87),(-74,169,.65),(-63,166,.69),(-50,168,.25),
      (-39,164,.08),(-32,165,.0))


def rift(p,noisy):
    x,y,z=p.T
    a,b,w=zip(*RIFT)
    u=.30*x+y
    v=z-.15*x
    delta=v-np.interp(u,a,b)
    strength=np.interp(u,a,w)*smooth(46.,91.,x)
    if noisy:
        # Keep distortion coherent in the direction of the shear.
        q=np.stack((u,v,np.zeros(len(u))),axis=1)
        delta+=1.39*field(q,6.8,750,True)+.65*field(q,1.91,751,True)
        delta+=.24*field(q,.89,774,True)
        strength*=np.clip(1.+.43*field(q,4.3,752,True),.38,1.57)
    return delta,strength


def parting(p,rgb,rough,ash):
    d,s=rift(p,True)
    # The crust on one bank stands proud. Flakes have taken out a narrow,
    # irregular wedge on its opposite side. Leave small steps inside.
    gap=np.abs(d)
    floor=smooth(1.56,.16,gap)
    fall=smooth(.96,-1.63,d)*smooth(-18.,-2.,d)
    inner=smooth(3.1,.77,gap)
    chipped=smooth(1.24,1.63,gap)*smooth(3.83,1.57,gap)
    depth=s*(2.64*floor+1.32*inner+3.8*fall)
    p-=depth[:,None]*unit((1.,-.30,.15))
    soak=np.clip(s*(.97*floor+.36*inner),0.,.89)
    factor=(1.-soak)*(1.-.23*fall*s+.12*chipped*s)
    rgb*=factor[:,None]
    rough[:]=np.clip(rough-.08*inner*s,.47,.97)
    ash[:]*=1.-.8*soak


def edges(p,bed,half):
    """Abrasion at the shoulder. Tight cuts at the broken toe run out a
    couple of millimetres above the contour preserved for the dresser."""
    h=bed.clearance(p)
    x,y,z=p.T
    # Recesses catch pale silt under the two shelves on the broken foot.
    if half==SOUTH:
        toe=smooth(-232.,-195.,y)*smooth(-83.,-134.,y)*smooth(88.,126.,x)
        front=smooth(56.,103.,x)*smooth(-63.,-171.,y)
        coast=smooth(3.,18.,h)*smooth(45.,19.,h)*front
        crown=smooth(229.,270.,z)*smooth(294.,284.,z)
        wing=smooth(-94.,-46.,y)*smooth(33.,112.,x)*smooth(53.,126.,z)
        up=unit((p-(-90.,-130.,75.))*(1.,1.12,1.23))
        out=unit((1.,-.31,.03))
        u=y+.31*x
        profile=(( -206.,0.),(-184.,.3),(-175.,1.1),(-172.,.3),(-160.,.6),
                 (-154.,1.6),(-143.,1.9),(-141.,.4),(-138.,.7),(-129.,.4),
                 (-122.,.1),(-108.,2.1),(-98.,2.5),(-93.,.3),(-78.,0.))
    else:
        toe=smooth(30.,9.,y)*smooth(144.,194.,x)
        front=smooth(110.,175.,x)
        coast=smooth(2.,10.,h)*smooth(37.,16.,h)*front
        wing=smooth(114.,168.,x)*smooth(68.,24.,y)*smooth(30.,60.,z)
        crown=smooth(134.,162.,z)*smooth(61.,120.,x)
        up=unit((p-(86.,84.,37.))*(.86,1.32,.91))
        out=unit((.58,-1.,.08))
        u=x+.58*y
        profile=((133.,0.),(153.,1.),(177.,2.2),(185.,.1),(192.,.9),
                 (196.,.7),(199.,2.6),(203.,3.8),(206.,.3),(213.,.4),(235.,0.))
    grit=field(p,4.8,349,True)+.66*field(p,2.7,350,True)
    coarse=field(p,9.1,348,True)
    high=course(p)*np.maximum(crown,wing*.59)*smooth(291.,278.,z)
    rough=high*np.clip(.67+.61*coarse,.21,1.04)
    slope=rough*(grit*.77-.19*coarse-.39)
    # Wind the worn profile around the contour of the upper face.
    run=np.interp(u+.32*h+1.01*grit,*zip(*profile))
    contact=smooth(2.,9.,h)*smooth(31.,14.,h)
    notch=run*contact*toe*(.59 if half==NORTH else .73)
    notch+=coast*(grit*.59+.45*coarse)
    p+=up*slope[:,None]-out*notch[:,None]
    return toe


def sculpt(p,t,half,height,bed):
    # Keep the coarse silhouette. Relax isolated needles from the original
    # random cap and resample in two stages, then cut the larger planes.
    onset=p.copy()
    pins=bed.pinned(p,t)
    relax(p,t,[.36,.32])
    p+=(onset-p)*smooth(245.,302.,onset[:,2:])*.98
    p[pins]=onset[pins]
    p,t=refine(p,t,spacing,int(SURFACE_BUDGET*(.67 if half==SOUTH else .33)))
    pins=bed.pinned(p,t)
    fixed=p[pins].copy()
    relax(p,t,[.50,.46,.40])
    p[pins]=fixed
    p,t=bed.refine_toe(p,t,half)
    pins=bed.pinned(p,t)
    fixed=p[pins].copy()
    p=planes(p,half)
    ridges(p,t)
    p,j=joint(p,half)
    p,damage=shelling(p,half)
    p,broken,n=relief(p,half,j,damage)
    uv=map_coord(p,half)
    coverage=projection_coverage(p,t)
    p=imprint(p,uv,n,height,broken*coverage)
    dark=terrace(p,half)
    damage=np.maximum(damage,runout(p,half))
    toe=edges(p,bed,half)
    cleaved=percussion(p,half)
    p[pins]=fixed
    rgb,strength,rough,ash=mantle(p,t,half,j,damage,broken,bed)
    weather(p,t,half,rgb,strength,rough,dark)
    rgb*=(1.-cleaved)[:,None]
    rough-=cleaved*.21
    h=bed.clearance(p)
    foot=smooth(23.,6.,h+field(p,7.,613)*4.2+field(p,2.3,615)*2.)
    # Diffuse earth-coloured fines interrupt the darker buried rind.
    rgb*=(1.-foot*(.27+.21*toe))[:,None]
    # Irregular grey crust just above the edge of the soil bank. The
    # friable residue peters out on convex faces. Keep the teeth of the
    # lower profile legible where the silt does not quite reach them.
    side=stain(p,(137,-176,-9),(64.,116.,35.)) if half==SOUTH else stain(p,(219,37,-8),(45.,53.,25.))
    shelf=field(p,7.,811,True)+.41*field(p,2.6,812,True)
    grain=field(p,1.87,813,True)
    band=side*smooth(30.,11.,h+4.1*shelf+2.*grain)
    crumbs=band*smooth(-.16,1.11,grain+.51*shelf)
    rgb*=(1.-.47*band)[:,None]
    rgb+=crumbs[:,None]*(.019,.018,.016)
    strength+=.11*foot+.29*band
    ash=np.maximum(ash,.76*foot+.24*band)
    attrs={'Patina':rgb, 'Stone UV':uv, 'Break':strength, 'Roughness':rough,'Fines':ash,'Aspect':coverage}
    return detail(p,t,half,attrs)


def mesh_write(m,p,t):
    m.clear_geometry()
    m.vertices.add(len(p))
    m.vertices.foreach_set("co",np.ascontiguousarray(CENTRE+.001*p,dtype=np.float32).ravel())
    m.loops.add(t.size)
    m.loops.foreach_set('vertex_index',np.ascontiguousarray(t,dtype=np.int32).ravel())
    m.polygons.add(len(t))
    m.polygons.foreach_set('loop_start',np.arange(0,t.size,3,dtype=np.int32))
    m.polygons.foreach_set('use_smooth',np.ones(len(t),dtype=np.bool_))
    m.update(calc_edges=True)


def attach_data(m,name,data):
    kind,field=('FLOAT_VECTOR','vector') if data.ndim>1 else ('FLOAT','value')
    a=m.attributes.new('STONE_'+name,kind,'POINT')
    a.data.foreach_set(field,np.ascontiguousarray(data,dtype=np.float32).ravel())

# --- All remaining grains, chips and laminae are inset into the two original
# halves. They share its material, parent, coordinates and period of rest.
INCLUSIONS=(
    (102,-174,215),(119,-96,141),(120,-135,188),(113,-89,164),
    (122,-134,73),(128,-128,68),(103,-189,67),(89,-225,159),
    (142,-98,50),(61,-224,199),(68,-199,242),(130,-86,192),
    (149,44,114),(158,22,93),(104,65,139),(189,21,51),(200,58,66))
LIPS=(
    # Root, edge tangent, approximate length and transverse width in mm.
    ((125,-85,135),(.20,-.73,.34),15.,7.4),
    ((126,-85,119),(.11,-.67,.25),8.,3.4),
    ((79,-212,217),(-.11,-.71,-.48),12.,4.9),
    ((111,-179,74),(.26,.74,.23),17.,6.4),
    ((115,-151,168),(-.04,.98,.21),13.,4.8),
    ((108,-183,155),(.34,.90,.47),7.,3.1),
    ((184,41,52),(.39,.27,-.74),12.,5.4),
    ((179,40,94),(.32,.78,-.5),9.,4.6))


class Surface:
    def __init__(self,p,t,tint):
        self.tint=tint
        self.tree=BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
        self.t=t
        self.n=normal(p,t)
    def albedo(self,point):
        v,d,i,r=self.tree.find_nearest(point)
        return self.tint[self.t[i]].mean(axis=0)
    def seat(self,point):
        v,d,i,r=self.tree.find_nearest(point)
        n=unit(self.n[self.t[i]].mean(axis=0)+np.array(d))
        return np.array(v),n


class Embeds:
    def __init__(self,col,rock,kind):
        self.col,self.rock,self.kind=col,rock,kind
        self.p,self.t,self.rgb,self.rough,self.bump=[],[],[],[],[]
    def vertex(self,v,albedo,rough,bump):
        idx=len(self.p)
        self.p.append(v)
        self.rgb.append(albedo)
        self.rough.append(rough)
        self.bump.append(bump)
        return idx
    def band(self,low,high):
        for j in range(len(low)):
            a,b=low[j-1],low[j]
            d,c=high[j-1],high[j]
            self.t.extend(((a,b,d),(b,c,d)))
    def cap(self,ring,index,top):
        for j in range(len(ring)):
            a,b=ring[j-1],ring[j]
            self.t.append((a,b,index) if top else (b,a,index))
    def commit(self):
        name='STONE_'+self.kind
        m=bpy.data.meshes.new(name)
        p=np.array(self.p)
        t=np.array(self.t,dtype=np.int32)
        mesh_write(m,p,t)
        uv=map_coord(p,SOUTH)
        north=p[:,1]>-12.
        uv[north]=map_coord(p[north],NORTH)
        attach_data(m,'Stone UV',uv)
        attach_data(m,'Patina',np.array(self.rgb))
        attach_data(m,'Break',np.array(self.bump))
        attach_data(m,'Roughness',np.array(self.rough))
        m.materials.append(self.rock.data.materials[0])
        m.set_sharp_from_angle(angle=math.radians(47.))
        ob=bpy.data.objects.new(name,m)
        self.col.objects.link(ob)
        ob.parent=self.rock
        return ob


def grain(batch,site,rng,centre,radii,colour,rough,crystal=False):
    # Cleaved feldspar laths alternate with darker glassy flecks.
    c,n=site.seat(centre)
    a,b=axes(n,rng.normal(size=3))
    l,w,h=radii
    count=int(rng.integers(5,10 if crystal else 8))
    angles=(np.arange(count)+rng.uniform(-.24,.24,count))*math.tau/count
    # A broken crystal has a few straighter edges on an oblique axis.
    X,Y=np.cos(angles),np.sin(angles)
    power=rng.uniform(2.3,5.3)
    scale=rng.uniform(.82,1.11,count)/((np.abs(X)**power+np.abs(Y)**power)**(1./power))
    xy=l*(X*scale)[:,None]*a+w*(Y*scale)[:,None]*b
    if crystal:c=c-.28*h*n
    mid=batch.vertex(c-n*h*1.35,colour*.74,rough,.49)
    def ring(radius,z,tint):
        indices=[]
        for i,delta in enumerate(xy):
            v=c+delta*radius*rng.uniform(.90,1.08)+n*h*(z+.19*X[i]+rng.uniform(-.18,.18))
            indices.append(batch.vertex(v,colour*tint*rng.uniform(.87,1.09),rough,.39))
        return indices
    foot=ring(.95,-.45,.73)
    batch.cap(foot,mid,False)
    if crystal:
        shoulder=ring(1.,.10,.88)
        batch.band(foot,shoulder)
        foot=shoulder
    top=ring(rng.uniform(.46,.89),rng.uniform(.41,.75),1.05)
    batch.band(foot,top)
    batch.cap(top,batch.vertex(c+n*h*.8,colour,rough,.43),True)


def inclusions(site,batch):
    rng=np.random.default_rng(SEED+225)
    for i,pos in enumerate(INCLUSIONS):
        r=rng.uniform(1.7,4.3)
        # Partial crystals emerge at the dark break. Only a corner of the
        # pale feldspar shows on the worn plane at its shoulder.
        r*={1:.74,2:.38,3:.79,4:.78,5:.56,15:.69}.get(i,1.)
        axes_length=(r,r*rng.uniform(.31,.76),r*rng.uniform(.24,.56))
        if i in (0,2,4,5,8,10,13,15):
            hue=np.array([.075,.073,.069])*rng.uniform(.72,1.31)
        else:
            hue=np.array([.024,.024,.025])*rng.uniform(.61,1.17)
        if pos[1]>0 and pos[2]>80:hue=.61*hue+.39*site.albedo(pos)
        grain(batch,site,rng,pos,axes_length,hue*.72+.28*site.albedo(pos),rng.uniform(.52,.71),True)
    siblings(site,batch,rng)
    batch.commit()


def grains(site,batch,sites):
    rng=np.random.default_rng(SEED+251)
    placed=[]
    for i in range(N_BASE_GRAINS):
        if i<25:
            # Seven pit floors collect a small group at the downhill side.
            j=i%N_SHELTER
            _,c,d,a,b,r,w=next(item for item in sites if item[0]==j)
            centre=c-.45*r*d+(.36*r)*rng.normal(size=3)
            centre[2]-=.32*w
            scale=rng.uniform(.35,.87)
        else:
            seed=FLOUR[rng.integers(N_FLOUR)][0]
            centre=np.asarray(seed)+rng.normal(size=3)*rng.uniform(3.,13.)
            scale=rng.uniform(.47,1.25)
        colour=site.albedo(centre)*.35+np.array([.053,.050,.047])*rng.uniform(.63,1.27)
        size=(scale,scale*rng.uniform(.49,.98),scale*rng.uniform(.52,.95))
        anchor,up=site.seat(centre)
        radial,tangent=axes(up,(.16,.44,.92))
        for trial in range(11):
            if not any(np.linalg.norm(point-anchor)<1.06*(scale+r) for point,r in placed):
                break
            theta=trial*2.399963
            anchor,up=site.seat(centre+(radial*math.cos(theta)+tangent*math.sin(theta))*scale*(1.65+.5*trial))
        placed.append((anchor,scale))
        grain(batch,site,rng,anchor,size,colour,rng.uniform(.79,.93))
    trapped(site,batch,rng,placed)
    print('STONE %d grains' % len(placed))
    batch.commit()


# Tiny broken crystals are embedded in the matrix. The long grains near the
# joint are interspersed with a few chips from their exposed ends.
BELTS=(
    ((122,-141,178),(.27,.85,.43),8.,.8,4),
    ((107,-208,81),(.33,.39,-.22),10.,1.2,4),
    ((124,-85,134),(.21,.12,-1),8.,1.35,3),
    ((172,51,116),(.2,.87,.62),11.,1.05,4),
    ((223,57,21),(.32,.31,-.94),9.,.91,3))


def siblings(site,batch,rng):
    already=[]
    for c,along,reach,scale,count in BELTS:
        for j in range(count):
            q=c+unit(along)*rng.uniform(-reach,reach)+rng.normal(size=3)*2.45
            l=scale*rng.uniform(.71,1.87)
            for attempt in range(11):
                v,n=site.seat(q)
                if not any(np.dot(v-w,v-w)<(1.12*(l+size))**2 for w,size in already):
                    break
                q=c+unit(along)*rng.uniform(-reach,reach)+rng.normal(size=3)*2.45
            already.append((v,l))
            hue=np.array((.085,.083,.077) if rng.random()<.60 else (.019,.018,.017))
            hue=.7*hue+.3*site.albedo(q)
            if q[1]>0 and q[2]>80:
                hue=.53*hue+.47*site.albedo(q)
            grain(batch,site,rng,q,(l,l*rng.uniform(.31,.72),l*.34),hue,
                  rng.uniform(.52,.69),True)


# Deposit small collections against discontinuities in the surface. All
# centres are snapped onto the actual stone. The toe line itself belongs
# to GRIT, so keep these little collections above it.
POCKETS=(
    ((113,-154,166),(3.,4.,2.),13,1.23),
    ((106,-183,148),(1.4,3.6,2.9),10,.81),
    ((117,-104,160),(2.,3.,1.3),11,.87),
    ((100,-190,202),(2.,3.,1.7),8,.63),
    ((126,-142,53),(2.,2.9,1.5),8,.62),
    ((182,41,92),(1.4,3.,3.1),6,.83),
    ((142,19,97),(3.,1.8,1.9),11,.99),
    ((159,27,59),(2.4,1.7,1.3),7,1.12),
    ((119,-210,-9),(4.,8.,3.),13,1.37),
    ((145,-167,-10),(3.,4.,2.9),10,1.06),
    ((157,-92,-5),(2.,6.,4.),9,.91),
    ((217,25,-4),(4.,5.4,2.2),11,1.22),
    ((109,-224,-11),(1.2,3.9,1.5),8,.97),
    ((125,-191,-11),(2.6,4.1,1.8),6,1.19),
    ((147,-151,-8),(1.,5.3,1.5),9,.95),
    ((216,22,-11),(2.6,1.7,1.7),7,.87),
    ((228,42,-8),(2.4,2.8,1.4),6,1.24))


def trapped(site,batch,rng,placed):
    for seed,spread,count,size in POCKETS:
        for j in range(count):
            r=size*rng.uniform(.37,1.07)
            for trial in range(11):
                q=np.asarray(seed)+rng.normal(size=3)*spread
                v,n=site.seat(q)
                if n[2]<-.18 or any(np.dot(v-w,v-w)<(r+a)**2 for w,a in placed):
                    continue
                break
            else:continue
            placed.append((v,r))
            hue=.39*site.albedo(v)+np.array([.054,.050,.045])*rng.uniform(.38,1.19)
            if v[1]>0. and v[2]>18.:
                hue=.57*site.albedo(v)+.43*hue
            if v[2]<2.:
                hue*=.84
            grain(batch,site,rng,v,(r,r*rng.uniform(.35,.89),r*rng.uniform(.33,.74)),hue,
                  rng.uniform(.78,.94))


def flaking_lips(site,batch):
    """Little conchoidal breaks at the ends of the exposed ledges.
    Some have a thick chipped sidewall, others still have an intact heel.
    Vary the curve of the upper face. Keep the roots in the solid.
    """
    rng=np.random.default_rng(SEED+307)
    for i,(root,tangent,length,width) in enumerate(LIPS):
        c,n=site.seat(root)
        a,b=axes(n,tangent)
        pts=[(-.48,-.08),(-.31,-.52),(.15,-.56),(.44,-.29),(.49,.12),
             (.36,.35),(.16,.31),(.04,.5),(-.14,.38),(-.20,.435),(-.39,.235)]
        raw=np.asarray(pts)+rng.uniform(-.043,.043,(len(pts),2))
        raw=raw[np.argsort(np.arctan2(raw[:,1],raw[:,0]))]
        # The outer facet rolls down to meet the bedrock at either end.
        colour=site.albedo(c)*rng.uniform(.90,1.12)+np.array([.003,.003,.003])
        mid=batch.vertex(c-n*width*.54,.46*colour,.84,.86)
        fall=rng.uniform(.49,.94)
        rise=rng.uniform(.07,.23)
        slant=rng.uniform(-.33,.35)
        last=None
        for z,r,tint in ((-.42,.85,.64),(-.09,1.,.78),(.053,.94,1.18),
                         (.088,.70,1.06)):
            ring=[]
            for u,v in raw:
                t=rng.uniform(-.024,.024)
                depth=(z+.34*r*v+slant*r*u+t-fall*(u*r)**2)*width
                q=c+(a*length*u+b*width*v)*r+n*depth
                ring.append(batch.vertex(q,tint*colour*rng.uniform(.78,1.25),.69,.93))
            if last is not None:batch.band(last,ring)
            else:batch.cap(ring,mid,False)
            last=ring
        batch.cap(ring,batch.vertex(c+n*rise*width,colour,.72,.9),True)
    batch.commit()


def build():
    """Finish B.ROCK in place, then attach three small batches beneath it."""
    rock=B.ob(B.ROCK)
    original_faces=len(rock.data.polygons)
    lobes=source_mesh(rock.data)
    maps=(asset('rock_face_03','color'),asset('rock_face_03','disp'),
          next(n.image for n in rock.data.materials[0].node_tree.nodes if n.type=='TEX_IMAGE'),
          bpy.data.images['SITE_Core.moon_macro_01.disp.png'])
    height=read_height(maps[1])
    bed=Bed()
    a,b=[sculpt(*pair,side,height,bed) for side,pair in enumerate(lobes)]
    p=np.vstack((a[0],b[0]))
    t=np.vstack((a[1],b[1]+len(a[0])))
    # Retain the original object, mesh name, parent, origin and two islands.
    col=bpy.data.collections.new('STONE')
    bpy.context.scene.collection.children.link(col)
    m=rock.data
    m.materials[0]=basalt(maps)
    mesh_write(m,p,t)
    for name in a[2]:
        attach_data(m,name,np.concatenate((a[2][name],b[2][name])))
    m.set_sharp_from_angle(angle=math.radians(46.))
    site=Surface(p,t,np.vstack((a[2]["Patina"],b[2]["Patina"])))
    inclusions(site,Embeds(col,rock,'Crystalline inclusions'))
    flaking_lips(site,Embeds(col,rock,'Fractured lips'))
    grains(site,Embeds(col,rock,'Compacted grit'),a[3]+b[3])
    extra=sum(len(o.data.polygons) for o in col.objects)
    print('STONE %d surface, %d inset, %+d polygons. Crown %.4f m.' %
          (len(t),extra,len(t)+extra-original_faces,p[:,2].max()*.001))
