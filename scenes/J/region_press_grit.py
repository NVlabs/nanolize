"""Breccia breaks, friable clumps and millimetre-scale grit for PRESS.

All generated positions are in site coordinates. Each batch is a collection of
small distinct islands, so the colour and roughness vary from chip to chip.
"""
from functools import lru_cache
import numpy as np
from math import sin,cos,tau
from region_press_bed import mesh_object,key

def stone_material(source,title,lo,hi,relief):
    """Keep the shared opposition response and photographed mineral detail."""
    m=source.copy()
    m.name='PRESS_'+title
    tree=m.node_tree
    add=tree.nodes.new
    link=tree.links.new
    geo=next(n for n in tree.nodes if n.type=='NEW_GEOMETRY')
    bsdf=tree.nodes['Principled BSDF']
    for node in tree.nodes:
        if node.type=='BUMP':
            node.inputs['Strength'].default_value*=relief
    def variation(a,b,y):
        rng=add('ShaderNodeMapRange')
        rng.location=(85,y)
        rng.inputs['To Min'].default_value=a
        rng.inputs['To Max'].default_value=b
        link(geo.outputs['Random Per Island'],rng.inputs[0])
        return rng.outputs[0]
    c=add('ShaderNodeVectorMath')
    c.operation='SCALE'
    c.location=(308,472)
    link(bsdf.inputs['Base Color'].links[0].from_socket,c.inputs[0])
    link(variation(lo,hi,126),c.inputs['Scale'])
    link(c.outputs[0],bsdf.inputs['Base Color'])
    link(variation(.95,.77,-147),bsdf.inputs['Roughness'])
    bsdf.location=(565,292)
    tree.nodes['Material Output'].location=(874,292)
    return m


@lru_cache(None)
def sphere(level):
    # Subdivide once per resolution, then fracture each chip independently.
    a=(1+5**.5)/2
    verts=[(-1,a,0),(1,a,0),(-1,-a,0),(1,-a,0),(0,-1,a),(0,1,a),(0,-1,-a),
           (0,1,-a),(a,0,-1),(a,0,1),(-a,0,-1),(-a,0,1)]
    V=np.array(verts)/np.sqrt(a**2+1)
    f=[(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),
       (1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
       (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),
       (4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    for _ in range(level):
        cache={}
        v=V.tolist()
        new=[]
        def mid(i,j):
            pair=(min(i,j),max(i,j))
            if pair not in cache:
                p=(V[i]+V[j])*.5
                cache[pair]=len(v)
                v.append(p/np.linalg.norm(p))
            return cache[pair]
        for i,j,k in f:
            a=mid(i,j);b=mid(j,k);c=mid(i,k)
            new.extend(((i,a,c),(a,j,b),(c,b,k),(a,b,c)))
        f=new
        V=np.array(v)
    return V,np.array(f)


class Pieces:
    def __init__(self,seed):
        self.rng=np.random.default_rng(seed)
        self.verts=[]
        self.faces=[]
        self.shift=[]
        self.size=0

    def add(self,v,f,drift=None):
        self.verts.append(v)
        self.faces.extend((np.asarray(f)+self.size).tolist())
        if drift is not None:self.shift.append(np.broadcast_to(drift,v.shape))
        self.size+=len(v)

    def finish(self,coll,name,mat,smooth=True,poses=()):
        v=np.concatenate(self.verts)
        ob=mesh_object(coll,name,v.tolist(),self.faces,mat,smooth)
        if self.shift:
            d=np.concatenate(self.shift)
            key(ob,'Creep',v+d,poses)
        return ob

    def chip(self,xyz,width,thick,rise,angle,level=1,*,lean=.11,cleft=False,undercut=False,drift=None):
        """Convex parent bounded by a handful of cleavage planes. Uneven
        loss to impacts, a more rounded crown and a broken socket at the toe."""
        rng=self.rng
        vert,faces=sphere(level)
        n=len(vert)
        local=vert+.142/(2**level)*rng.normal(size=(n,3))
        local/=np.linalg.norm(local,axis=1)[:,None]
        # Cross fractures ground away at different angles. Darker facets
        # turn down near the notch and leave a sliver of actual cast shadow.
        planes=rng.normal(size=(rng.integers(5,11),3))
        planes/=np.linalg.norm(planes,axis=1)[:,None]
        planes*=rng.uniform(.97,1.49,size=(len(planes),1))
        planes=np.vstack((planes,[.25,-.07,1.27],[-.04,.1,-1.48]))
        p=rng.uniform(2.6,5.25)
        body=np.sum(abs(local)**p,axis=1)**(1./p)
        shape=np.maximum(body,np.max(local@planes.T,axis=1))
        x,y,z=local.T
        u,v,w=rng.uniform(0.,tau,3)
        wear=1.+.058*np.sin(x*4.+z*1.7+u)*np.cos(6.*y+2.*z+v)
        wear+=.028*np.cos(x*11.-y*7.+w)*np.sin(z*12.+u)
        if cleft:
            fracture=abs(x+.35*y+.16*z-.175+.032*np.sin(y*12.+w))
            wear-=.205*np.clip(1.-fracture*7.,0.,1.)*np.clip((z+.23)*2.,0.,1.)
        if undercut:
            wear-=.188*np.exp(-((z+.12+.19*x+.123*y)/.18)**2)*np.clip(.62*x+.76*y+.49,0.,1.)
        wear+=rng.uniform(-.013,.013,n)
        xyz0=local*(wear/shape)[:,None]
        a,b,c=xyz0.T
        a=(a+lean*c)*.5*width
        b=b*.5*thick
        c=(c+.21*x+.093*y)*rise
        X=a*cos(angle)-b*sin(angle)
        Y=a*sin(angle)+b*cos(angle)
        vtx=np.column_stack((X,Y,c-.073*X-.015*Y))+xyz
        self.add(vtx,faces,drift)

    def break_shoulder(self):
        """One broad plate with a spalled, cracked north face. The younger
        diagonal break cuts the weathered edge of an older, deeper split."""
        v=self.verts[-1]
        half=.5*np.ptp(v,axis=0)
        x,y,z=((v-np.min(v,axis=0))/half-1.).T
        flank=np.clip((y-.22)*1.55,0.,1.)
        seam=x-.51-.44*(z-.51)+.048*np.sin(y*14.+z*5.)
        shear=np.exp(-((x-.51)/.48)**2)
        v[:,0]+=.020*(z-.58)*flank*shear
        recess=.014*np.exp(-(seam/.092)**2)
        recess+=.0044*np.exp(-((seam-.233-.08*z)/.042)**2)
        flake=np.clip((z+.46*x-.61)*3.,0.,1.)*shear
        v[:,1]-=flank*(recess+.012*flake)
        v[:,2]-=flank*(.006*flake+.33*recess)

    def granules(self,xyz,sizes,stretch=1.,flakes=False):
        """Tiny angular grains. Caps vary from thin flakes to rounded knots.
        The bottom of each buried shard extends well below the local slope."""
        r=self.rng
        total=len(sizes)
        choose=r.choice((4,5,6),size=total,p=(.33,.53,.14))
        for n in (4,5,6):
            ids=np.flatnonzero(choose==n)
            m=len(ids)
            if not m:continue
            w=sizes[ids,None]
            yaw=r.uniform(0,tau,(m,1))
            a=(np.arange(n)[None,:]+r.uniform(-.255,.255,(m,n)))*(tau/n)
            radii=r.uniform(.69,1.22,(m,n))*w*.53
            rx=radii*np.cos(a)
            ry=radii*np.sin(a)*r.uniform(.37,.97,(m,1))
            dx=rx*np.cos(yaw)-ry*np.sin(yaw)
            dy=rx*np.sin(yaw)+ry*np.cos(yaw)
            h=r.uniform(.175,.61,(m,1))*w
            scale=r.uniform(.354,.954,(m,1))
            base=np.zeros((m,2*n+1,3),dtype='d')
            base[:,:n,0]=dx
            base[:,:n,1]=dy
            base[:,:n,2]=-w*r.uniform(.19,.59,(m,n))
            base[:,n:-1,0]=dx*scale+w*r.uniform(-.18,.2,(m,1))
            base[:,n:-1,1]=dy*scale+w*r.uniform(-.156,.18,(m,1))
            base[:,n:-1,2]=h*(.63+.26*np.sin(a)+r.uniform(-.28,.35,(m,n)))
            base[:,-1,:2]=base[:,n:-1,:2].mean(axis=1)
            base[:,-1,2]=h[:,0]
            if flakes:
                # Crushed plates sit at different rakes. Their upper faces
                # continue across the centre instead of meeting at a point.
                base[:,-1,2]=base[:,n:-1,2].mean(axis=1)+.11*h[:,0]
                scale_h=r.uniform(.48,1.,(m,1))
                base[:,n:,2]*=scale_h
                base[:,n:,2]+=r.uniform(-.29,.24,(m,1))*base[:,n:,1]
                base[:,n:,0]+=r.uniform(-.48,.48,(m,1))*base[:,n:,2]
            base[:,:,0]*=stretch
            base[:,:,2]-=.074*base[:,:,0]
            F=[]
            for i in range(n):
                b=(i+1)%n
                F.extend(((i,b,b+n,i+n),(i+n,b+n,n*2)))
            F.append(tuple(range(n-1,-1,-1)))
            for j in range(m):
                k=self.size+j*(n*2+1)
                self.faces.extend(tuple(u+k for u in f) for f in F)
            self.size+=m*(n*2+1)
            self.verts.append((base+xyz[ids,None,:]).reshape(-1,3))
