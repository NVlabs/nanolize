"""Concentric flanges, velvet and twin bus strips for the LM forward windows.
Same clear paths and eyepoint projection as shared.lm_window. Distances in
a rim profile are mm from the glass edge (outward, then toward the cabin).
"""
from math import pi,sin,cos,exp
from mathutils import Matrix,Vector as V,Quaternion
from random import Random
import base, shared
from region_window_form import spindle,turn
import region_window_wear as wearpass
import region_window_metal as metalpass

CORNER_R=(.027,.027,.025)
ARC_DIVS=15
EDGE_DIVS=53
SCUFFS={-1:{(0,6):1.,(0,4):.76},1:{(0,4):.91}}

def finishes(k,m):
    m.update(shim=k.mat('Captured shim','57534D',.64,.39,noise=212,bump=.000028),
        seat=k.mat('Pressure pad','1C1E20',.07,.79,noise=270,bump=.00009),
        toe=k.mat('Blued recess','333739',.52,.51,noise=135,bump=.00003),
        bus=k.mat('Bus silver','ACABA0',.81,.342,noise=145,bump=.000028),
        foil=k.mat('Dark silver return','787C79',.69,.372,noise=202,bump=.000042),
        resin=k.mat('Phenolic cushion','553927',.19,.53,noise=115,bump=.000065),
        oxide=k.mat('Stained contact','78482C',.45,.485,noise=240,bump=.00005),
        scuff=k.mat('Wrench kiss','B6B1A9',.72,.37,noise=312,bump=.000027),
        nut=k.mat('Grey zinc','565958',.64,.51,noise=212,bump=.000039),
        brushed=k.mat('Dull lip','656760',.6,.405,noise=243,bump=.000043))
    bs=m['flock'].node_tree.nodes.get('Principled BSDF')
    bs.inputs['Sheen Weight'].default_value=.19
    bs.inputs['Sheen Roughness'].default_value=.65
    bs.inputs['Sheen Tint'].default_value=(.17,.16,.15,1)
    metalpass.mixes(k,m)

class Rim:
    """Each edge traverses inboard -> sill -> brow. u goes clockwise on CDR."""
    def __init__(self,s):
        self.sign=s
        self.v=list(map(V,base.PANE_L if s>0 else base.PANE_R))
        self.eye=V(base.LEFT_EYE if s>0 else base.RIGHT_EYE)
        a,b,c=self.v
        self.n=(b-a).cross(c-a).normalized()*(-s)
        self.d=[(self.v[(j+1)%3]-x).normalized() for j,x in enumerate(self.v)]
        self.out=[d.cross(self.n)*(-s) for d in self.d]
        self.line=[]
        # Tangency stations of the three round corners. Uniform offset keeps
        # the gasket thickness through the radii as well as the straight runs.
        centers=[]
        for j,pt in enumerate(self.v):
            p,q=self.out[j-1],self.out[j]
            centers.append(pt-(p+q)*(CORNER_R[j]/(1+p.dot(q))))
        for j,c0 in enumerate(centers):
            p,q=self.out[j-1],self.out[j]
            for l in range(ARC_DIVS):
                out=p.slerp(q,l/ARC_DIVS)
                self.line.append((c0+out*CORNER_R[j],out,j,0.))
            a=c0+q*CORNER_R[j]
            b=centers[(j+1)%3]+q*CORNER_R[(j+1)%3]
            for l in range(EDGE_DIVS):
                x=a.lerp(b,l/EDGE_DIVS)
                u=(x-self.v[j]).length/(self.v[(j+1)%3]-self.v[j]).length
                self.line.append((x,q,j,u))

    def point(self,j,u,w=0,h=0,layer=1):
        edge=self.v[j].lerp(self.v[(j+1)%3],u)
        return self.eye.lerp(edge,shared.LM_LPD_PANES[layer])+.001*(self.out[j]*w+self.n*h)

    def fit(self,k,m,win,name,profile,layer=1,deform=False,thin=False):
        """Sweep the section without a twist. Offset relative to *this* pane."""
        xyz,face,slots=[],[],[]
        palette=[]
        index=[]
        for _,_,tag in profile:
            if m[tag] not in palette:palette.append(m[tag])
            index.append(palette.index(m[tag]))
        line=self.line
        if thin:
            # straight bus strips do not need the denser compliance samples
            line=[pt for i,pt in enumerate(line) if i%(ARC_DIVS+EDGE_DIVS)<=ARC_DIVS]
        stride=len(profile)
        for j,(pt,out,e,u) in enumerate(line):
            edge=self.eye.lerp(pt,shared.LM_LPD_PANES[layer])
            if deform:
                # A shallow flattened section left by the retaining clip.
                c=.420 if self.sign<0 else .618
                flatten=exp(-((u-c)/.039)**2) if e==0 else 0.
                wav=.20*sin(33*u+e)+.126*cos(57*u+3*e)+.083*sin(72*u)
            for a,(r,h,tag) in enumerate(profile):
                if deform:
                    amp=exp(-((h-10.)/8.)**2)
                    r+=(1.23*flatten+wav)*amp
                    h-=(2.03*flatten+.81*wav)*amp
                xyz.append(edge+.001*(r*out+h*self.n))
                b=j*stride+a
                c=j*stride+(a+1)%stride
                f=(b,c,(c+stride)%(stride*len(line)),(b+stride)%(stride*len(line)))
                face.append(f if self.sign<0 else f[::-1])
                slots.append(index[a])
        o=k.mesh(('CDR.' if self.sign>0 else 'LMP.')+name,xyz,face,None,win,smooth=True)
        for mat in palette:o.data.materials.append(mat)
        o.data.polygons.foreach_set('material_index',slots)
        if name=='Frame':wearpass.attributes(self,line,profile,o.data)
        return o

def seals(k,m,win,rim):
    fit=lambda *a,**kw:rim.fit(k,m,win,*a,**kw)
    # In the vented gap the dark offset gives the two narrow silver strips
    # their separation. The lips overlap the very ends of the clear sheets.
    fit('Vent channel',[
        (-11,-5,'seat'),(-11,1,'seat'),(-10.8,1.5,'seat'),(-10.25,2,'resin'),
        (-9.8,2.1,'resin'),(-8.9,2.2,'seat'),(-8,3,'seat'),(-7.8,9.4,'seat'),
        (-7.4,10,'toe'),(-1,10,'toe'),(1,10,'toe'),(2,10.4,'toe'),
        (2,16.7,'toe'),(53,16.7,'toe'),(53,-6,'seat'),(28,-6,'seat'),
        (25,-15,'seat'),(5,-15,'seat'),(5,-5,'seat')],0,thin=True)
    fit('Seal',[
        (-5.1,-5.8,'rubber'),(-5.1,.24,'rubber'),(-4.6,.56,'rubber'),
        (-4.3,1.4,'rubber'),(-3.8,2.45,'rubber'),(-2.75,3.16,'rubber'),
        (-2.1,3.35,'rubber'),(-.3,3.65,'flock'),(-.53,4.22,'flock'),
        (-1.07,5.4,'flock'),(-1.49,8.5,'flock'),(-1.21,11.18,'flock'),
        (-.54,12.66,'flock'),(.15,13.32,'flock'),(1.08,13.77,'flock'),
        (3.3,13.95,'flock'),(6.76,13.5,'flock'),(7.7,12.64,'seat'),
        (8.3,10.84,'seat'),(8.6,4,'seat'),(13,3,'seat'),(13,-5.8,'seat')],deform=True)
    fit('Frame',[
        (7,-12,'toe'),(7,6,'toe'),(7,8.7,'toe'),
        (6.3,9.4,'frame'),(5.8,10.1,'frame'),(5.35,12.1,'frame'),
        (5.15,14.1,'frame'),(5.3,15.17,'brushed'),(5.81,15.68,'frame'),
        (6.3,15.92,'frame'),(8,16.25,'frame'),(9,16.39,'frame'),
        (9.7,16.52,'toe'),(10.5,17.14,'toe'),(10.6,17.89,'toe'),
        (10.65,21.48,'toe'),(10.61,21.85,'toe'),(10,22.55,'frame'),
        (9,23.32,'frame'),(8.38,24.3,'frame'),(8.13,25.52,'frame'),
        (8.06,26.46,'frame'),(8.02,28.5,'frame'),(8.35,37.86,'frame'),
        (8.68,40.7,'frame'),(9.2,42,'frame'),(10,43.11,'frame'),
        (11.52,43.84,'frame'),(14.55,44.24,'frame'),(34.8,44.52,'frame'),
        (41.6,44.45,'frame'),(44.9,44.08,'frame'),(46.5,43.29,'frame'),
        (47.52,42.3,'frame'),(48.5,35,'frame'),(49,27,'frame'),
        (50,25,'toe'),(50,22.3,'toe'),(50,22,'toe'),(60,22,'toe'),
        (60,11,'toe'),(59,-12,'toe')])
    fit('Wire',[(8.45,17.1,'foil'),(7.8,17.44,'foil'),(7.15,18.35,'foil'),
        (7.04,19.1,'foil'),(7.3,20.25,'foil'),(7.83,20.84,'foil'),
        (8.58,21.22,'foil'),(9.6,21.11,'foil'),(10.7,20.1,'toe'),(10.7,18.05,'toe')],thin=True)
    for i,x in enumerate((-18.35,-10.46)):
        metal='bus' if i else 'foil'
        fit('Heater '+str(i+1),[
            (x,-.03,metal),(x,.19,metal),(x+.12,.28,metal),
            (x+.46,.289,metal),(x+2.7,.289,metal),(x+2.85,.245,'shim'),
            (x+3.4,.245,'resin'),(x+3.86,.202,'resin'),(x+4.11,.12,'resin'),
            (x+4.11,-.03,'resin')],layer=i,thin=True)
    metalpass.bead(k,m,win,rim)
    metalpass.edge_scars(k,m,win,rim)

def captives(k,m,win,rim,count,seed):
    """Rolled flange, anti-rotation washer and blind nut. Keep shared objects."""
    rng=Random(seed+rim.sign)
    parts=sorted((o for o in win.children if '.Captive nut' in o.name),key=lambda o:o.name)
    common={}
    for idx,o in enumerate(parts):
        j,i=divmod(idx,count)
        wear=SCUFFS[rim.sign].get((j,i),0)
        if wear not in common:
            profile=[(-.55,7.05,'seat'),(.09,7.46,'seat'),(.58,7.42,'hardware'),
               (.92,7.17,'hardware'),(1.01,6.86,'hardware'),(1.01,5.35,'toe'),
               (1.18,5.05,'nut','hex'),(1.5,5.72,'nut','hex'),
               (4.27,5.72,'nut','hex'),(4.97,4.92,'nut','hex'),
               (5.11,4.42,'nut'),(5.11,3.22,'hardware'),(4.93,3.02,'toe'),
               (4.5,2.92,'black'),(4.45,2.55,'nut'),(5.49,2.54,'nut'),
               (5.81,2.33,'nut'),(5.84,2.12,'nut')]
            common[wear]=spindle(k,m,'Swage',profile,18,wear)
        o.data=common[wear]
        u=(i+.5+rng.uniform(-.041,.041))/count
        # The gusset over panel 2 steepens just outboard of the inboard
        # rebate. Keep the washer completely on this exposed land.
        w=18.54 if j==0 else 28.8
        w+=rng.uniform(-.24,.24)
        o.location=rim.point(j,u,w,44.38+rng.uniform(-.06,.1))
        if wear:wearpass.rings(k,m,rim,win,j,u,w,seed+idx+rim.sign)
        q=rim.n.to_track_quat('Z','Y')
        o.rotation_quaternion=q @ Quaternion((0,0,1),rng.uniform(-pi,pi)) @ Quaternion((1,0,0),rng.uniform(-.014,.014))
        metalpass.fastener(k,m,win,rim,o,j,i)

def returns(k,m,win,rim,seed):
    # Heat contact fingers on the inner pane. Keep clearance of the LPD ruler.
    rng=Random(seed+2*rim.sign)
    j=0
    out,n,d=rim.out[j],rim.n,rim.d[j]
    q=Matrix((d,out*rim.sign,n)).transposed().to_quaternion()
    u=.420 if rim.sign<0 else .618
    ctr=rim.point(j,u,-6.5,.344)
    k.box('Heater contact',ctr,(.023,.007,.00023),m['shim'],win,q,.0001)
    # Patches of reflow residue confined to the heater bus. Avoid a row of
    # squares like the sight ticks on the left glass. Keep the outer enamel clean.
    for distance in (-29.4,-27.7,-19.9,-13.6,-11.1,-4.1,2.3,5.8,11.4,16.3,25.3):
        span=rng.uniform(.75,3.24)
        width=rng.uniform(.22,.94)*(.65 if abs(distance)>20 else 1.)
        center=rng.uniform(-10.,-9.20)
        v=[];f=[];slots=[]
        height=rng.uniform(.326,.376)
        for l in range(10):
            t=l/9.
            along=distance+span*(2*t-1)
            w=width*(.093+.92*sin(pi*t)**.68)
            for step in (-1,0,1):
                a=min(-7.8,max(-10.38,center+w*(step+rng.uniform(-.2,.2))+.21*sin(6*t+distance)))
                v.append(rim.point(j,u,a,height+.028*(1-abs(step)))+d*(along*.001*rim.sign))
            if l:
                b=3*l
                for i in (b,b+1):
                    f.append((i-3,i,i+1,i-2))
                    slots.append(1 if rng.random()<.16 else 0)
        o=k.mesh('Flux trace',v,f,m['oxide'],win,smooth=True)
        o.data.materials.append(m['shim'])
        o.data.polygons.foreach_set('material_index',slots)
    # Stamped spring over the compressed velvet. A shallow pressed rib
    # runs up the arch and fades before the two rivets and the contact.
    profile=[(-10,.05),(-7,.07),(-6.4,.57),(-5.9,1.5),(-5.5,3.7),
             (-5.3,8.88),(-4.9,10.4),(-4.1,11.24),(-2.9,11.73),
             (-.6,11.93),(1.5,12.04),(2.9,12.33),(4.2,13.28),
             (5.19,15.16),(5.7,15.99),(6.48,16.35),(7.13,16.57),(8.42,16.66)]
    cuts=(-1.,-.89,-.47,-.335,-.274,-.208,-.117,0.,.117,.208,.274,.335,.47,.89,1.)
    stride=len(cuts)
    verts=[];faces=[]
    for i,(r,h) in enumerate(profile):
        width=5.8 if i>2 else 4.1
        if i in (0,len(profile)-1):width-=.57
        p0=profile[max(0,i-1)]
        p1=profile[min(len(profile)-1,i+1)]
        normal=(n*(p1[0]-p0[0])-out*(p1[1]-p0[1])).normalized()
        arch=base.smooth((i-2)/3)*base.smooth((14-i)/3)
        p=rim.point(j,u,r,h+.34)
        for a,t in enumerate(cuts):
            crease=.61*base.smooth((.33-abs(t))/.205)
            dent=arch*(crease+.071*sin(.43*i+3.2*t)+.131*t)
            verts.append(p+.001*((t*width+.088*sin(.613*i))*d+dent*normal))
            if i and a:
                b=i*stride+a
                face=(b-stride-1,b-stride,b,b-1)
                faces.append(face if rim.sign>0 else face[::-1])
    o=k.mesh('Contact spring',verts,faces,m['foil'],win,smooth=True)
    solid=o.modifiers.new('Leaf gauge','SOLIDIFY')
    solid.thickness=.00042
    solid.offset=0.
    bevel=k._bevel(o,.000106).modifiers[-1]
    bevel.segments=1
    bevel.angle_limit=.975
    for s in (-1,1):
        foot=rim.point(j,u,6.87,16.86)+d*(.00327*s)
        turn(k,m,'Spring rivet',foot,(n-.21*out).normalized(),[
            (-1.33,.764,'nut'),(.21,.768,'toe'),(.28,1.17,'toe'),
            (.42,1.24,'nut'),(.63,1.12,'brushed'),(.85,.73,'brushed'),
            (.91,.32,'toe'),(.82,.24,'toe')],win,14)

def fence(k,m,win,rim):
    """Folded anti-glare edge at the panel join. The small cutaway in the
    fold receives the inboard socket. It stops short of the lamp banks."""
    profile=[(26.45,40.),(26.45,48.),(26.55,49.1),(26.9,50.2),
             (27.48,51.4),(28.65,54.6),(29.63,58.7),(31.42,64.8),
             (32.1,66.6),(41.2,98.8),(41.6,101.),(42.1,101.92),
             (42.9,102.11),(43.74,101.84),(44.25,100.6),(44.01,99.51),(43.1,98.51)]
    sections=[(.066,.12),(.084,.36),(.11,.77),(.159,.94),
              (.204,.95),(.217,.48),(.224,.32),(.297,.32),(.305,.56),
              (.319,.96),(.4,1.),(.57,.992),(.683,.937),(.771,.901),
              (.836,.78),(.883,.49),(.931,.24)]
    verts,faces,slots=[],[],[]
    count=len(profile)
    for j,(u,a) in enumerate(sections):
        for l,(r,h) in enumerate(profile):
            rr=r if l<5 else 27.48+(r-27.48)*a
            hh=h if l<5 else 51.45+(h-51.45)*a
            verts.append(rim.point(0,u,rr,hh))
            if j and l:
                i=len(verts)-1
                faces.append((i-count-1,i-count,i,i-1))
                slots.append(0 if l<6 or l>=10 else 1)
    o=k.mesh('Glare fence',verts,faces,m['black'],win,smooth=True)
    o.data.materials.append(m['flock'])
    o.data.polygons.foreach_set('material_index',slots)
    solid=o.modifiers.new('Folded sheet','SOLIDIFY')
    solid.thickness=.00115
    k._bevel(o,.00041)
    metalpass.binding(k,m,win,rim,profile,sections)
    # Rivets clamp the fold. Use a subdued blued finish toward the eye.
    for i,u in enumerate((.142,.196,.365,.455,.551,.642,.735,.824)):
        center=rim.point(0,u,30.4,61.7)
        k.rod('Fence rivet',center+rim.out[0]*.00155,center-rim.out[0]*.0028,.00314,m['toe'],win,n=18,r2=.00264)
