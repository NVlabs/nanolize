"""GRIT • undisturbed bed and detached basalt at the fixed split stone.

The actors are the stone and its long shadow. All the detail here is static.
XY points in the layout are metre offsets from base.STONE_XY, positive east
and north. See region_grit_bed for the terrain and region_grit_materials for
the two rock shaders and the local mix back to the film's regolith.
"""
import random
from math import cos,sin,hypot,tau,floor
import bpy
import numpy as np
from mathutils.noise import noise
import base as B
import region_grit_bed as bed
from region_grit_materials import fragment_material

SX,SY=B.STONE_XY
SEED_TALUS, SEED_SHARDS, SEED_CLODS = 71528, 30268, 65138
SEED_COARSE, SEED_FINE, SEED_LOOSE = 472078, 861312, 46436
MAX_REFINED_CLODS = 42
SHARDS, CLODS, COARSE, FLECKS = 23,95,580,2700
PAIRS, WORN_NOSES = 7,9
# IDs in the measured, deterministic shared TALUS mesh. Keep the same
# silhouette landmarks all the way from the right pane into the insert.
RIGHT_OUTER,RIGHT_INNER,SLAB=1,10,72
RIDGE, REAR_FLAKE=65,73
NEAR=(0,1,3,5,7,9,10,11,12,13,62,65,72,73,90)
FRESH=(0,1,10,13,72,90)
# Groups vary in number, eccentricity, exposure, and mean size. Avoid an
# evenly peppered rectangle. The areas nearest the long shadow stay sparse.
LEE=((- .211,-.256,.039,.018,.16),(-.406,-.401,.059,.036,1.08),
     (- .038, .235,.075,.023,-.1))
CLUSTERS=((.136,-.24,.047,.035,.88),(.32,.21,.061,.021,.76),
          (.23,.125,.037,.025,.13),(.313,-.093,.063,.034,-.20),
          (-.26,-.54,.077,.023,.71),(.084,.338,.067,.035,-.7),
          (.02,-.312,.081,.032,.1),(.185,-.124,.031,.087,.11),
          (-.405,.579,.123,.073,.41))
BARE=((- .372,-.319,.131,.062),(.04,-.458,.12,.07),(-.164,.382,.11,.085))
PAIR_CENTRES=((.159,-.202),(.309,.157),(-.129,-.26),
              (.254,-.067),(-.228,-.49),(.026,.245),(.128,.336))
# Pairs of bearing and fractional radius on the broken inner lips.
RIM_CHIPS=((.63,1.07),(.96,.89),(1.47,1.03),
           (-.46,.94),(.13,.84),(.37,1.06),
           (.91,1.01),(1.14,.96),(1.45,1.1))

class Batch:
    """A single static mesh per size class, with independent islands."""
    def __init__(self):
        self.verts=[]
        self.faces=[]
        self.flour=[]
        self.breaks=[]
        self.slip=[]
        self.count=0
        self.refined=0

    def add(self,verts,faces,coating,broken=None,slip=None):
        offset=len(self.verts)
        self.verts.extend(verts)
        for f in faces:
            self.faces.append(tuple(q+offset for q in f))
        self.breaks.extend(broken if broken is not None else [0.]*len(verts))
        self.slip.extend(slip if slip is not None else [(0.,0.,0.)]*len(verts))
        self.flour.extend(coating)
        self.count+=1

    def finish(self,collection,name,mat,smooth=True):
        name='GRIT_'+name
        m=bpy.data.meshes.new(name)
        m.from_pydata(self.verts,[],self.faces,shade_flat=not smooth)
        m.materials.append(mat)
        if any(self.breaks):
            a=m.attributes.new('GRIT_Cortex','FLOAT','POINT')
            a.data.foreach_set('value',np.asarray(self.breaks,dtype='f'))
            a=m.attributes.new('GRIT_Step','FLOAT_VECTOR','POINT')
            a.data.foreach_set('vector',np.asarray(self.slip,dtype='f').ravel())
        a=m.attributes.new('GRIT_Flour','FLOAT','POINT')
        a.data.foreach_set('value',np.asarray(self.flour,dtype='f'))
        m.update()
        o=bpy.data.objects.new(name,m)
        collection.objects.link(o)
        o.parent=B.ob(B.GROUND)
        o['GRIT_count']=self.count
        return o

def original_islands(m):
    v=np.array([p.co[:] for p in m.vertices])
    e=np.array([p.vertices[:] for p in m.edges])
    idx=np.arange(len(v))
    reach=idx.copy()
    np.maximum.at(reach,e.min(axis=1),e.max(axis=1))
    ends=np.flatnonzero(np.maximum.accumulate(reach)==idx)+1
    f=[[] for _ in ends]
    starts=np.r_[0,ends[:-1]]
    for p in m.polygons:
        i=np.searchsorted(ends,p.vertices[0],side='right')
        f[i].append(tuple(q-int(starts[i]) for q in p.vertices))
    for i,(a,b) in enumerate(zip(starts,ends)):
        yield v[a:b],f[i]

def triangles(points,faces):
    """Leave the original base in place. Centre fans at the irregular caps."""
    v=points.tolist()
    f=[]
    for face in faces:
        if len(face)==3:f.append(face)
        elif len(face)==4:
            a,b,c,d=face
            f.extend(((a,b,c),(a,c,d)))
        else:
            c=len(v)
            v.append(np.mean(points[list(face)],axis=0).tolist())
            f.extend((j,k,c) for j,k in zip(face,face[1:]+face[:1]))
    return np.array(v),np.array(f,dtype=np.int32)

def split_shell(f,mid,keep):
    """Refine above grade. Each edge is shared, including across the threshold.
    The transition triangles leave the buried half of the shell closed.
    """
    result=[]
    for face,edge in zip(f.tolist(),mid.tolist()):
        a,b,c=face
        ab,bc,ca=edge
        left,top,right=keep[ab],keep[bc],keep[ca]
        if left and top and right:
            result.extend(((a,ab,ca),(b,bc,ab),(c,ca,bc),(ab,bc,ca)))
        elif not (left or top or right):result.append((a,b,c))
        else:
            # Rotate an unsplit edge to ca and a split edge to ab.
            if top and not left:a,b,c,ab,bc=b,c,a,bc,ca
            elif right and not top:a,b,c,ab,bc=c,a,b,ca,ab
            if keep[bc]:
                result.extend(((a,ab,c),(ab,bc,c),(ab,b,bc)))
            else:result.extend(((a,ab,c),(ab,b,c)))
    return np.asarray(result,dtype=np.int32)

def refine(points,faces,steps,seed,grade=None):
    """Split worn edges with partial Loop smoothing and multiscale fracture.
    The old long planes survive, but an edge no longer draws a razor.
    """
    rng=np.random.default_rng(seed)
    v,f=triangles(points,faces)
    old_low,old_high=v.min(axis=0),v.max(axis=0)
    centre=(old_low+old_high)*.5
    scale=old_high-old_low
    v=(v-centre)/scale
    phase=rng.uniform(-10.,10.,3)
    for k in range(steps):
        n=len(v)
        e=np.stack((f,np.roll(f,-1,axis=1)),axis=2).reshape(-1,2)
        other=np.roll(f,-2,axis=1).ravel()
        e.sort(axis=1)
        edges,inv=np.unique(e,axis=0,return_inverse=True)
        inv=inv.ravel()
        a,b=edges.T
        # neighbour averages at the old corners
        S=np.zeros_like(v)
        np.add.at(S,a,v[b]);np.add.at(S,b,v[a])
        cnt=np.bincount(edges.ravel(),minlength=n)[:,None]
        # opposite vertices of each shared edge
        T=np.zeros((len(edges),3));np.add.at(T,inv,v[other])
        w=(.048,.165,.12,.17)[k]
        corner=v+w*(S/np.maximum(1,cnt)-v)
        blend=rng.uniform(.02,.30,len(edges))[:,None]
        mid=(v[a]+v[b])*(.5-.125*blend)+.125*blend*T
        v=np.vstack((corner,mid))
        indices=n+inv.reshape(-1,3)
        if k>=2 and grade is not None:
            above=((np.maximum(v[a,2],v[b,2])*scale[2]+centre[2])>grade-.012)
            keep=np.r_[np.ones(n,dtype=bool),above]
            f=split_shell(f,indices,keep)
            f=np.cumsum(keep,dtype=np.int32)[f]-1
            v=v[keep]
        else:
            a,b,c=f.T
            ab,bc,ca=indices.T
            f=np.vstack((np.column_stack((a,ab,ca)),np.column_stack((b,bc,ab)),
                         np.column_stack((c,ca,bc)),np.column_stack((ab,bc,ca))))
        # Short sections of a break are eaten into, others survive as steps.
        strength=(.141,.075,.038,.023)[k]
        freq=(3.8,8.4,16.5,34.)[k]
        val=np.array([noise(p) for p in (v*freq+phase).tolist()])
        v*=1.+strength*val[:,None]
    v=(v-v.min(axis=0))/np.maximum(np.ptp(v,axis=0),1.e-9)
    return old_low+v*scale,f

# Normal of break, fraction of upper shell to chip away, freshness. One
# broad face and a number of small adjoining facets for each of the three
# foreground stones. Coordinates are relative to that stone's own extents.
PLANES={
    RIGHT_INNER: (((.82,-.55,.07),.201,1.), ((-.13,-.84,.61),.098,.38),
                  ((.29,.38,.91),.188,.24), ((.97,.45,-.16),.095,.43)),
    RIGHT_OUTER: (((.37,-.89,.22),.17,.89), ((.67,.24,.61),.218,.16),
                  ((-.16,-.49,.9),.081,.45), ((.43,-.81,-.46),.092,.25)),
    SLAB: (((.67,-.56,.31),.206,.83), ((.72,.06,.68),.128,.27),
           ((-.34,-.14,.91),.243,.09), ((.88,-.47,-.22),.086,.30)),
}
def break_planes(v,i,grade):
    # Cut along oblique planes, up to the old outline at the corners.
    # A few small steps break up the interior, especially at the leading edge.
    lo=v.min(axis=0);hi=v.max(axis=0)
    center=.5*(lo+hi);size=hi-lo
    s=(v-center)/size
    high=v[:,2]>grade-.003
    shift=np.random.default_rng(SEED_TALUS+2*i).uniform(-3.,3.,3)
    bulk=np.array([noise(p) for p in (s*4.7+shift).tolist()])
    micro=np.array([noise(p) for p in (s*14.3-shift).tolist()])
    edge=np.array([noise(p) for p in (s*28.4+shift).tolist()])
    exposure=np.zeros(len(v))
    planes=PLANES.get(i,(((.82,-.25,.32),.159,.8),))
    for j,(normal,frac,tone) in enumerate(planes):
        n=np.asarray(normal,dtype=float);n/=np.linalg.norm(n)
        t=s@n
        cutoff=max(.23,np.quantile(t[high],1.-frac))
        across=s@np.roll(n,1)+.056*bulk+.009*micro
        across+=.24*cos(i+j)
        tooth=.009*np.tanh(66.*across)-.012*np.exp(-(across/.029)**2)
        limit=cutoff+.013*bulk+.0048*micro+tooth
        k=t-limit
        s/=1.+np.maximum(0.,k/limit)[:,None]
        exposure=np.maximum(exposure,tone*bed.fade((k+.023)/.052))
    # Frangible, glassy parts lose more material. The two scales are tied
    # to the cut so the colour change is not a mask on a smooth hemisphere.
    width=.5*bulk+.22*micro
    pits=np.maximum(.0,abs(micro-.33*edge)-.53)
    erode=.021*bulk+.014*micro+.013*edge-.077*pits
    erode-=.018*np.exp(-((width-.03)/.025)**2)*bed.fade(2*edge+.37)
    s*=1.+erode[:,None]
    s=(s-s.min(axis=0))/np.ptp(s,axis=0)
    return lo+s*size,np.clip(exposure*(.86+.43*micro+.37*edge),0.,1.)

# Centre (XY from marker, site Z), transverse plane, length and bite. The
# broader spall carries a shallow, stepped break crossing the old upper face.
SCARS={
    SLAB: (((-.266,-.598,-.026),(.84,.51,.43),.052,.0061),
           ((-.249,-.567,-.031),(.86,.47,-.21),.032,.0043),
           ((-.323,-.612,-.014),(-.58,-.25,.81),.034,.0042),
           ((-.273,-.618,-.054),(.13,.22,-.91),.032,.0067),
           ((-.236,-.567,-.045),(.04,.41,.83),.016,.0041),
           ((-.218,-.537,-.051),(.62,.35,.58),.015,.0057)),
    RIGHT_INNER: (((.264,.147,.018),(.47,.19,.97),.018,.00265),
                  ((.249,.157,.042),(.22,-.67,.71),.012,.0032),
                  ((.270,.153,.042),(.64,.74,-.31),.011,.0043),
                  ((.276,.188,-.008),(.02,.52,-.83),.017,.0043),
                  ((.272,.195,.006),(.51,.32,.76),.012,.0028)),
    RIGHT_OUTER: (((.319,.239,.026),(.78,.08,-.48),.031,.0041),
                  ((.301,.230,.008),(-.54,.32,.77),.021,.00166),
                  ((.327,.246,.009),(.31,.73,.39),.012,.0036)),
}

def steps_and_nicks(v,i,exposed):
    slip=np.zeros_like(v)
    low,high=v.min(axis=0),v.max(axis=0)
    mid=.5*(low+high)
    radial=v-mid
    radial/=np.maximum(np.linalg.norm(radial,axis=1,keepdims=True),1.e-6)
    for j,((u,w,z),plane,length,bite) in enumerate(SCARS[i]):
        p=v-(u+SX,w+SY,z)
        r=np.linalg.norm(p,axis=1)/length
        valid=r<1.
        t=np.array([noise(q) for q in (p[valid]*152.).tolist()])
        x=np.sum(p[valid]*plane,axis=1)+bite*t*.59
        if j==0:
            slip[:,0]=np.sum(p*plane,axis=1)*1000.
            slip[valid,0]+=bite*t*590.
            slip[:,1]=bed.fade((1.-r)/.76)
            slip[valid,1]*=np.clip(.79+.92*t,.09,1.)
            slip[:,2]={SLAB:1.23,RIGHT_INNER:.86,RIGHT_OUTER:.7}[i]
        band=bed.fade((x+.18*bite)/(.39*bite))
        score=np.exp(-(x/(.38*bite))**2)
        taper=bed.fade((1.-r[valid])/.63)
        depth=bite*taper*(.85*band+.72*score)*(.93+.44*t)
        v[valid]-=depth[:,None]*radial[valid]
        exposed[valid]=np.maximum(exposed[valid],np.clip(.52*band+.82*score,0.,1.)*taper)
    return low+(high-low)*((v-v.min(axis=0))/np.ptp(v,axis=0)),exposed,slip

def contact_coat(talus):
    """Use the fine grid at the actual footprint. Keep the ray caster cached
    while sampling so scene size does not add a lookup per vertex."""
    m=talus.data
    a=m.attributes['GRIT_Flour']
    ground=B.ob(B.GROUND)
    v=np.empty(len(m.vertices)*3,'f')
    m.vertices.foreach_get('co',v)
    h=[ground.ray_cast((x,y,150.),(0,0,-1))[1].z for x,y,z in v.reshape(-1,3)]
    above=v.reshape(-1,3)[:,2]-np.array(h)
    x,y,z=v.reshape(-1,3).T.astype('d')
    drift=bed.field(x,y+z,.019,366)
    grain=bed.field(x,y-z,.0065,45)
    mantle=bed.fade(1.-above/(.011+.0058*drift+.0034*grain))
    a.data.foreach_set('value',mantle.astype('f'))

def tilted_edges(v,i):
    """Two thin shards on the old lip. Shear the upper face of one and
    flake the other on the bias. Both keep the original silhouette bounds.
    """
    low=v.min(axis=0)
    size=np.ptp(v,axis=0)
    s=(v-low)/size
    x,y,z=s.T
    if i==RIDGE:
        z-=.196*x+.063*y+.064*bed.fade((x+.29*y-.65)/.095)
        x-=.084*bed.fade((z-.39)/.41)
        z-=.67*np.maximum(z-(.69-.109*y),0.)
    else:
        x+=.24*bed.fade((z-.47)/.54)
        z+=.072*x-.132*y-.109*bed.fade((y-.24*x-.17)/.135)
        y+=.052*z
    s=np.stack((x,y,z),axis=1)
    return low+size*(s-s.min(axis=0))/np.ptp(s,axis=0)

def shared_spalls(col,basalt):
    orig=B.ob(B.TALUS)
    batch=Batch()
    distant=[]
    for i,(v,f) in enumerate(original_islands(orig.data)):
        x,y,_=v.mean(axis=0)
        grade=B.height(x,y)
        if i in NEAR:
            steps=4 if i in (RIGHT_OUTER,RIGHT_INNER,SLAB) else (2 if i in FRESH or i in (RIDGE,REAR_FLAKE) else 1)
            v,f=refine(v,f,steps,SEED_TALUS+i,grade)
            if i in (RIDGE,REAR_FLAKE):
                v=tilted_edges(v,i)
        elif hypot(x-SX,y-SY)<1.25:
            v,f=refine(v,f,1,SEED_TALUS+i)
        else:
            # Keep exactly the broad-field treatment at the splice.
            distant.extend(range(len(batch.faces),len(batch.faces)+len(f)))
        exposed=np.zeros(len(v))
        if i in FRESH:
            v,exposed=break_planes(v,i,grade)
        slip=None
        if i in SCARS:
            v,exposed,slip=steps_and_nicks(v,i,exposed)
        coat=np.zeros(len(v))
        batch.add(v.tolist(),f.tolist() if isinstance(f,np.ndarray) else f,coat,exposed,slip)
    ob=batch.finish(col,'Talus • shared positions',basalt)
    ob.data.materials.append(orig.data.materials[0])
    for k in distant:
        ob.data.polygons[k].material_index=1
        ob.data.polygons[k].use_smooth=False
    orig.hide_render=True
    orig.hide_set(True)
    return ob

class Patches:
    """Keep large fragments embedded, off the fracture and out of one another.
    The smallest flecks share the same shallow relief, including rim gaps.
    """
    def __init__(self,talus):
        self.rock=B.ob(B.ROCK)
        self.ground=B.ob(B.GROUND)
        self.talus=talus
        self.cells={}

    def point(self,rng,kind):
        p=rng.random()
        if p<.48:
            X,Y,a,b,t=rng.choice(CLUSTERS)
        elif p<.595:
            X,Y,a,b,t=rng.choice(LEE)
        elif p<.682 and kind>=2:
            X,Y=rng.choice(bed.FINE_HEAPS)
            a,b,t=.016,.008,.66
        else:
            u,v=rng.uniform(-.83,.73),rng.uniform(-.81,.90)
            return u,v
        a,b=rng.gauss(0.,a),rng.gauss(0.,b)
        return X+a*cos(t)-b*sin(t),Y+b*cos(t)+a*sin(t)

    def seat(self,rng,diam,kind,preferred=None):
        for j in range(350):
            if preferred and j<30:
                dx,dy=preferred
                radius=(j/30.)**1.7*.028
                x=dx+rng.uniform(-radius,radius)
                y=dy+rng.uniform(-radius,radius)
            else:
                x,y=self.point(rng,kind)
                if x<-.25 and -.306<y<.18:continue
                if any(((x-a)/w)**2+((y-b)/h)**2<1. and rng.random()>.07 for a,b,w,h in BARE):continue
            if x<.235 and x>-.06 and -.068<y<.037:continue
            if hypot(x,y)>B.TALUS_RAD-.15:continue
            i,k=floor(x*50),floor(y*50)
            busy=False
            for ix in range(i-1,i+2):
                for iy in range(k-1,k+2):
                    for a,b,d in self.cells.get((ix,iy),()):
                        if (x-a)**2+(y-b)**2<(.45*(diam+d))**2:
                            busy=True; break
            if busy:continue
            px,py=x+SX,y+SY
            if any(obj.ray_cast((px,py,.6),(0,0,-1))[0] for obj in (self.rock,self.talus)):continue
            z=self.ground.ray_cast((px,py,150.),(0,0,-1))[1].z
            self.cells.setdefault((i,k),[]).append((x,y,diam))
            return px,py,z
        raise ValueError('GRIT placement exhausted')

def speck(batch,rng,centre,width,height,kind,worn=False):
    """Closed, tilted, split grains with an oblique nose and a buried heel."""
    px,py,base=centre
    if kind in (1,2):
        # A few of the clumps sink further into the loose apron. Preserve
        # their buried heel and break the cadence of little parallel shadows.
        u,v=px-SX,py-SY
        for x,y,w,s in ((.114,-.252,.009,.48),(.142,-.229,.006,.47),
                        (.211,-.071,.012,.44),(.155,-.215,.007,.18)):
            height*=1.-s*max(0.,1.-((u-x)**2+(v-y)**2)/w**2)
    a=rng.uniform(0,tau);ca,sa=cos(a),sin(a)
    squash=rng.uniform(.29 if kind==0 else .37,.936)
    lean=rng.uniform(-.32,.30)
    grade=rng.uniform(-.42,.38)
    n=(8,6,5,4)[kind]
    verts=[]
    faces=[]
    flour=[]
    def point(x,y,h):
        u=width*x;v=width*y*squash
        verts.append((px+u*ca-v*sa,py+u*sa+v*ca,base+height*h))
        flour.append(min(1.,max(0.,.89-.79*h)))
    point(0,0,-1.26)
    angles=[tau*(i+rng.uniform(-.19,.19))/n for i in range(n)]
    radii=[rng.uniform(.297,.582) for _ in angles]
    rings=(((.74,-.87),(1.,-.1),(.9,.52),(.64,.77)),
           ((.92,-.29),(1.,.23),(.67,.71)),((1.,-.13),(.71,.52)),((1.,.0),))[kind]
    for j,(fac,h) in enumerate(rings):
        for i,(t,r) in enumerate(zip(angles,radii)):
            w=r*fac*rng.uniform(.84,1.13)
            height_at=h+grade*cos(t)+rng.uniform(-.215,.215)
            if worn and cos(t)>.37:height_at*=.79;w*=.81
            point(w*cos(t)+lean*h,w*sin(t),height_at)
            l=(i+1)%n
            s=1+j*n
            if j:faces.append((s+i-n,s+l-n,s+l,s+i))
            else:faces.append((0,s+l,s+i))
    cap=len(verts)
    point(lean+rng.uniform(-.12,.12),rng.uniform(-.13,.13),rng.uniform(.74,1.1))
    for i in range(n):faces.append((s+i,s+(i+1)%n,cap))
    if kind==0 or (kind==1 and width>.0109 and batch.refined<MAX_REFINED_CLODS):
        batch.refined+=1
        # Smooth only the sharpest macro facets on the angular small shards.
        v,f=refine(np.array(verts),faces,1,SEED_SHARDS+batch.count)
        coat=bed.fade(.82-(v[:,2]-base)/height)
        if kind==0:
            # Conchoidal flakes, blades and pieces lying almost flush.
            v,cut=break_planes(v,1000+batch.count,base)
            batch.add(v.tolist(),f.tolist(),coat,cut*.79)
        else:
            batch.add(v.tolist(),f.tolist(),coat)
    else:
        batch.add(verts,faces,flour)

def shards(col,site,mat):
    rng=random.Random(SEED_SHARDS);batch=Batch()
    for i in range(SHARDS):
        if i<2*PAIRS:
            if not i%2:
                w=rng.uniform(.019,.033)
                pt=PAIR_CENTRES[i//2]
            else:
                a=rng.uniform(0,tau)
                pt=(last[0]-SX+w*.94*cos(a),last[1]-SY+w*.94*sin(a))
                w*=rng.uniform(.31,.61)
        else:
            pt=None
            w=rng.uniform(.01,.024)
        last=site.seat(rng,w,0,pt)
        speck(batch,rng,last,w,w*rng.uniform(.106,.286),0)
    return batch.finish(col,'Spalls under half buried edges',mat)

def clods(col,site,mat):
    rng=random.Random(SEED_CLODS);batch=Batch()
    for i in range(CLODS):
        w=.0052+.0138*rng.random()**1.85
        pt=site.seat(rng,w,1)
        speck(batch,rng,pt,w,w*rng.uniform(.079,.265),1,i<WORN_NOSES)
    return batch.finish(col,'Friable clods',mat)

def coarse_grains(col,site,mat):
    rng=random.Random(SEED_COARSE);batch=Batch()
    for i in range(COARSE):
        w=.0021+.0055*rng.random()**1.95
        preferred=None
        if i<len(RIM_CHIPS):
            X,Y,r,s,h,t=bed.RIMS[i//3]
            a,d=RIM_CHIPS[i]
            u,v=r*d*cos(a),r*d*s*sin(a)
            t*=.7
            preferred=(X+u*cos(t)-v*sin(t),Y+v*cos(t)+u*sin(t))
        pt=site.seat(rng,w,2,preferred)
        speck(batch,rng,pt,w,w*rng.uniform(.075,.273),2)
    return batch.finish(col,'Coarse grains',mat)

def flecks(col,site,mat):
    rng=random.Random(SEED_FINE);batch=Batch()
    for i in range(FLECKS):
        w=.00079+.00249*rng.random()**2.1
        pt=site.seat(rng,w,3)
        speck(batch,rng,pt,w,w*rng.uniform(.099,.35),3)
    return batch.finish(col,'Flecks',mat,False)

# Low clusters which build up where fines shelter directly against an edge.
# Centre offset in site axes, scan angle, span along the base, width of apron.
# The rays below find the edge itself even when STONE has reworked it.
BANKS=(
    ((.157,-.184),-.21,.063,.014,53),
    ((.202,.084),-.92,.041,.012,35),
    ((-.043,-.242),-1.36,.071,.022,44),
    ((.036,-.249),-1.71,.029,.008,24),
    ((.258,.148),-1.12,.031,.012,40),
    ((.308,.231),-1.13,.052,.009,39),
    ((-.259,-.598),-.69,.078,.016,63),
    ((-.285,-.632),-.52,.027,.008,24),
    ((-.220,-.550),-.63,.029,.011,33),
)

def crumbles(col,site,mat):
    """Find toe lines on both the marker and neighbouring loose rock.
    Cast just above the silt from the open side. Each piece is seated in the
    height field independently. No geometry goes on the parent rock.
    """
    rng=random.Random(SEED_LOOSE)
    batch=Batch()
    for idx,((u,v),angle,length,width,count) in enumerate(BANKS):
        x=cos(angle);y=sin(angle)
        obj=site.rock if idx<4 else site.talus
        for i in range(count):
            t=length*rng.uniform(-.54,.51)
            px=SX+u+.044*x-t*y;py=SY+v+.044*y+t*x
            h=site.ground.ray_cast((px,py,150.),(0,0,-1))[1].z
            # The slab is set into a steep shoulder. Trace at the toe's
            # height there, correcting once for the rock's overhang.
            if idx>=6:
                h=site.ground.ray_cast((px-.044*x,py-.044*y,150.),(0,0,-1))[1].z
                ok,p,_,_=obj.ray_cast((px,py,h+.003),(-x,-y,0.),distance=.094)
                if ok:h=site.ground.ray_cast((p.x,p.y,150.),(0,0,-1))[1].z
            hit,pt,n,k=obj.ray_cast((px,py,h+.006),(-x,-y,0.),distance=.094)
            if not hit or n.x*x+n.y*y<.12:continue
            w=.00143+.0044*rng.random()**2.48
            dist=.14*w+width*rng.random()**2.7
            if idx>=6:dist+=.0013
            px=pt.x+x*dist;py=pt.y+y*dist
            pz=site.ground.ray_cast((px,py,150.),(0,0,-1))[1].z
            # Avoid pieces under a recession in the rock or out on the open bed.
            if obj.ray_cast((px,py,pz+.0001),(0.,0.,1.))[0]:continue
            speck(batch,rng,(px,py,pz),w,w*rng.uniform(.065,.164),2)
    return batch.finish(col,'Crumbled toes',mat)

def build():
    col=bpy.data.collections.new('GRIT')
    bpy.context.scene.collection.children.link(col)
    flour=fragment_material('Aggregated fines',True)
    rock=fragment_material('Loose basalt')
    talus=shared_spalls(col,rock)
    ground_added=bed.make_bed(talus)
    bpy.context.view_layer.update()
    contact_coat(talus)
    site=Patches(talus)
    shards(col,site,rock)
    clods(col,site,flour)
    coarse_grains(col,site,flour)
    flecks(col,site,flour)
    crumbles(col,site,flour)
    added=sum(len(o.data.polygons) for o in col.objects)
    print('GRIT local bed +%d, detached %d, total %d polygons'%(ground_added,added,ground_added+added))
