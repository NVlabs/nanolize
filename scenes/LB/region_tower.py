"""ML-1, 16 July 1969. Finish for the shared launch umbilical tower.

Static work uses the Columns local axes (0 at deck, Y from tower centre).
Each flexible service line is in the local coordinates of its own arm.
The root, all kingpins, throw strokes, shell halves and lines are base's.
Keep POLY_CAP for extra geometry. No per-frame code runs on the farm.
"""
import math
import random
from math import pi, tau, sin, cos, sqrt
import bpy
from mathutils import Matrix, Vector as V
import sim
import craft
import base
import shared as s

SEED = 3901506
POLY_CAP = 41000
LEVEL = tuple(ft*.3048 for ft in s.LUT_LEVELS)
WIDTH = base.LUT_Y-base.LUT_FACE
RAKE = LEVEL[4]
# Bay numbers start at zero, from deck up.
CHALKED = (1, 3, 5, 9, 12, 15, 17)
REPLACED = (2, 10)
FOOT_MARKS = ((1,-1),(1,1),(-1,-1),(-1,1),(0,-1),(1,0),(-1,0),
              (0,1),(2,-1))
BRANCHES = (1.74, 3.32, 5.93, 8.10, 11.47, 15.07, 18.89)
REWRAPS = (0, 2, 3, 4, 6)
CLIPS = (1.01, 3.68, 5.46, 8.78, 10.05, 13.42, 16.53, 18.06)
ZINC_LAPS = (0, 2, 3, 4, 5, 7)
SCUFFS = (0, 2, 4)
# Bridge walk profile offsets from shared.tower. Numbers are from the bottom.
WALK = (-.18, -.41, -.11, -.53, -.36, -1.27, -.41, -.18, 0.)
HOSES = (1, 2, 4, 5, 6, 7, 8, 9)   # arm 3 is dry access
ACTIVE = tuple(sorted(base.PORTS))
X,Y,Z = V((1,0,0)),V((0,1,0)),V((0,0,1))


LANDINGS=((-8.16,-5.52,4.685,2.20,1.6,-4.28),
          ( 7.83,-5.49,4.685,2.06,1.57,-4.28),
          ( 7.12,-5.63,13.46,2.87,1.42,-4.36))


# Return jumpers. The upper arches remain as built in shared. Here the slack
# below the valve connectors is solved at constant length, in inertial space,
# with pinned ends sampled from those actual keys. Playback is shape keys.
SEGMENTS=18
SIDES=6
# Sag as a share of the straight span at rest. A second line follows on
# valves carrying multiple fluids. #9 has a short return to the room.
SAGS={1:(.30,.24),2:(.33,),4:(.44,.36),5:(.33,.28),6:(.42,.31),
      7:(.38,.26),8:(.31,.25),9:(.19,)}


def span(h):
    return tuple(WIDTH+(a-WIDTH)*max(0,1-h/RAKE) for a in s.LUT_FEET)


def curve_corners(points, r, steps=4):
    """Trim and round rigid pipe corners. Keep the landing faces unmoved."""
    p=list(map(V,points))
    result=[p[0]]
    for a,b,c in zip(p,p[1:],p[2:]):
        d=min(r,(a-b).length*.44,(c-b).length*.44)
        u=b+(a-b).normalized()*d
        v=b+(c-b).normalized()*d
        for j in range(steps+1):
            t=j/steps
            result.append(u*(1-t)**2+b*(2*t*(1-t))+v*t*t)
    result.append(p[-1])
    return result


def tube_rings(pts,r,n,hint=X):
    """Consistent tangent frame for the coupled bundle and its shape keys."""
    w=V(hint)
    last=len(pts)-1
    for i,p in enumerate(pts):
        t=(pts[min(last,i+1)]-pts[max(i-1,0)]).normalized()
        if abs(t.dot(w))>.999:
            w=Z if abs(t.z)<.86 else Y
        v=t.cross(w).normalized()
        w=v.cross(t).normalized()
        for j in range(n):
            a=tau*j/n
            yield p+(w*cos(a)+v*sin(a))*r


class Parts:
    """One mesh per assembly and transform, materials per island."""
    def __init__(self,job,label,parent=None):
        self.job=job
        self.parent=parent or job.mast
        self.label=label
        self.v,self.f,self.slot,self.smooth=[],[],[],[]
        self.keys=[]
        self.bevel=[]

    def face(self,indices,finish,smooth=False):
        if finish not in self.keys:
            self.keys.append(finish)
        self.f.append(indices)
        self.slot.append(self.keys.index(finish))
        self.smooth.append(smooth)

    def profile(self,verts,delta,mat):
        a=len(self.v)
        n=len(verts)
        if (verts[1]-verts[0]).cross(verts[2]-verts[1]).dot(delta)<0:
            verts=list(reversed(verts))
        if self.parent==self.job.mast and verts[0].z<20:
            dims=((verts[0]-verts[1]).length,(verts[1]-verts[2]).length,delta.length)
            if (min(dims)>.068 and max(dims)>.59 and sum(dims)>1.184
                    and verts[0].x>-.98 and verts[0].z>1.77 and
                    (verts[0].y<-4.998 or verts[0].x>9.31)):
                self.bevel.extend(range(a,a+2*n))
        if n in (6,8) and self.label.startswith(('Rolled chevrons','Corner shoes SE')):
            self.bevel.extend(range(a,a+2*n))
        self.v.extend(verts)
        self.v.extend(p+delta for p in verts)
        self.face(tuple(range(a+n-1,a-1,-1)),mat)
        self.face(tuple(range(a+n,a+n*2)),mat)
        for i in range(n):
            u=a+i
            v=a+(i+1)%n
            self.face((u,v,v+n,u+n),mat)

    def brick(self,p,dx,dy,dz,mat):
        a=V(p)-(dx+dy+dz)*.5
        self.profile([a,a+dx,a+dx+dy,a+dy],dz,mat)

    def box(self,p,size,mat):
        self.brick(p,X*size[0],Y*size[1],Z*size[2],mat)

    def beam(self,a,b,w,mat,d=None,axis=Z):
        a,b=V(a),V(b)
        u=(b-a).normalized()
        if abs(u.dot(axis))>.995:
            axis=X if abs(u.x)<.9 else Y
        e=u.cross(axis).normalized()
        self.brick((a+b)*.5,e*w,u.cross(e)*(d or w),b-a,mat)

    def round(self,a,b,r,mat,n=10,other=None,smooth=True,turn=0.):
        a,b=V(a),V(b)
        # A few pixels across in the metric lenses. Spend the sections
        # at outside corners and on larger pipes, never inside a nut.
        keep_sections=self.label=='East riser ties 1' or (self.label=='South header and gauge box' and n==16)
        if n>=8 and r<.092 and not keep_sections:
            n=6
        elif n>8 and not keep_sections and (r<.193 or a.z>20 or a.x<-.9):
            n=8
        t=(b-a).normalized()
        u=t.cross(X if abs(t.x)<.88 else Z).normalized()
        v=t.cross(u)
        l=len(self.v)
        for p,r0 in ((a,r),(b,r if other is None else other)):
            for j in range(n):
                angle=(j+.5)*tau/n+turn
                self.v.append(p+(cos(angle)*u+sin(angle)*v)*r0)
        self.face(tuple(range(l+n-1,l-1,-1)),mat)
        self.face(tuple(range(l+n,l+2*n)),mat)
        for i in range(n):
            j=(i+1)%n
            self.face((l+i,l+j,l+n+j,l+n+i),mat,smooth and (n>=8 or n==6 and r>.05))

    def pipe(self,pts,r,mat,n=8,bend=0,cap=True):
        # A reduced bend count on distant lines leaves their diameters
        # and contact faces intact. The lower rack keeps its rolled elbows.
        high=self.parent!=self.job.mast or V(pts[0]).z>24
        if high or r<.064: n=min(n,6)
        pts=curve_corners(pts,bend,2 if high else 3) if bend else list(map(V,pts))
        a=len(self.v)
        self.v.extend(tube_rings(pts,r,n))
        for j in range(len(pts)-1):
            for k in range(n):
                u=a+j*n+k
                v=a+j*n+(k+1)%n
                self.face((u,v,v+n,u+n),mat,True)
        if cap:
            a2=len(self.v)-n
            self.face(tuple(range(a+n-1,a-1,-1)),mat)
            self.face(tuple(range(a2,a2+n)),mat)

    def bolt(self,p,d,r=.043,mat='bolt',washer=True):
        if washer:
            self.round(p-d*.006,p+d*.012,r*1.37,'seat',8)
        self.round(p-d*.008,p+d*(.009+r*.71),r,mat,6,
                   turn=self.job.wrench.uniform(0,pi/3))

    def flush(self):
        if not self.v:
            return
        name='TOWER_'+self.label
        data=bpy.data.meshes.new(name)
        data.from_pydata(self.v,[],self.f)
        for key in self.keys:
            data.materials.append(self.job.paint[key])
        data.polygons.foreach_set('material_index',self.slot)
        data.polygons.foreach_set('use_smooth',self.smooth)
        data.update()
        ob=bpy.data.objects.new(name,data)
        self.job.collection.objects.link(ob)
        ob.parent=self.parent
        self.job.total+=len(self.f)
        rolled_lips(ob,self.bevel,.0075 if self.label.startswith('Rolled chevrons') else .009)
        return ob


class Job:
    def __init__(self,collection,lut):
        self.collection,self.lut=collection,lut
        self.mast=next(o for o in lut.children if o.name.endswith('.Columns'))
        self.crane=next(o for o in lut.children if o.name.endswith('.Hammerhead'))
        self.random=random.Random(SEED)
        self.wrench=random.Random(SEED+722)
        self.total=0
        self.prefix=self.mast.name[:-len('Columns')]
        self.paint={key:bpy.data.materials[self.prefix+name] for key,name in (
            ('red','Lead oxide'),('primer','Mill primer'),('iron','Iron'),
            ('zinc','Galvanized'),('rubber','Neoprene'),('white','Lagging'),
            ('brass','Crane paint'),('silver','Stainless'),('green','Elevator'),
            ('black','Lettering'),('window','Glazing'))}
        self.finish()

    def rig(self,part,num):
        return bpy.data.objects[self.lut['lut_'+part+str(num)]]

    def finish(self):
        kit=s._Kit('TOWER_Shop')
        for k,name,hex6,metal,rough,scale in (
            ('rose','Faded oxide','B35639',.16,.62,6.),
            ('flush','Chalk bloom','B56549',.13,.59,6.),
            ('lead','Red lead touchup','7B3D35',.15,.57,7.),
            ('slag','Fired column','494849',.27,.58,5.),
            ('ash','Cooled drain','68665F',.25,.57,5.),
            ('paper','Mill finish aluminium','999B94',.37,.54,9.),
            ('mastic','Sealed flange','493A32',.13,.55,8.),
            ('dull','Red primer patch','8D3D30',.18,.59,4.),
            ('carbon','Carbon streaks','383533',.19,.62,11.),
            ('edge','Scuffed red','935142',.36,.43,9.),
            ('seat','Annealed iron','423C35',.47,.60,15.),
            ('bolt','Old zinc','8A8377',.61,.44,13.),
            ('iron2','Heat shield grey','585C5F',.36,.49,9.),
            ('alloy','Dip repair','AAA694',.39,.55,9.),
            ('raked','Exposed lagging','646967',.19,.64,7.),
            ('jacket','Salt on insulation','B1AFA0',.41,.5,8.),
            ('wrap','Replaced cans','D7D4C9',.57,.35,11.),
            ('valve','Cast blue green','42605B',.37,.46,9.),
            ('weave','Braided flex','474948',.31,.52,18.),
            ('oil','Grease','302E2A',.31,.32,6.)):
            m=kit.mat(name,hex6,metal,rough,noise=scale,bump=.0016)
            s._lut_finish(m,1.14,.42 if k!='jacket' else .28)
            self.paint[k]=m


def frame_finishes(job):
    """Pick complete pieces at a time. Shared _Steel puts each end cap
    immediately before the next and the side quads after the pair."""
    ob=bpy.data.objects[job.prefix+'Headframe.Lead oxide']
    m=ob.data
    rng=random.Random(SEED+1556)
    for key in ('rose','dull','edge','flush','lead'):
        m.materials.append(job.paint[key])
    i=0
    while i<len(m.polygons):
        p=m.polygons[i]
        a,b=p.center,m.polygons[i+1].center
        n=len(p.vertices)+2
        delta=b-a
        z=(a.z+b.z)/2
        bay=sum(z>=q for q in LEVEL[1:])
        k=0
        if delta.length>1.2:
            # Fade in lots. The east channels bleach, the shaded wall
            # has smaller touch-ups. Keep a clear three-value structure.
            roll=rng.random()
            east=max(a.x,b.x)>3.65
            if bay in CHALKED and east and delta.length>3.:
                k=4 if roll<.34 and bay>2 else 1
            elif roll<.14:
                k=5 if east else 2
            elif roll<.33:
                k=3 if east or bay==0 else 1
        if bay in REPLACED and min(a.x,b.x)>5. and delta.z>4 and delta.y<-3.:
            k=2
        if k:
            for f in range(i,i+n):
                m.polygons[f].material_index=k
        i+=n
    m.update()


def pipe_finishes(job):
    """One colour per pipe run. Older lagging dulls to the colour of
    canvas, freshly capped returns remain bright. Follow each real hinge."""
    for i in range(1,10):
        arm=job.rig('Arm',i)
        sleeves=[o for o in arm.children if 'Insulated elbow' in o.name]
        for o in sleeves:
            outer=o.data.splines[0].points[2].co.x>0
            key=(('jacket','ash','iron','white','paper','white','jacket','iron2','white')
                 if outer else
                 ('paper','iron2','weave','jacket','zinc','paper','iron2','zinc','jacket'))[i-1]
            o.data.materials[0]=job.paint[key]
        # Primer in the webs, newer colour on the exposed top chords.
        ob=bpy.data.objects[job.prefix+'Arm %d.Lead oxide'%i]
        mesh=ob.data
        skin=('rose','dull','edge','red','rose','red','edge','red','rose')[i-1]
        mesh.materials.append(job.paint[skin])
        mesh.materials.append(job.paint['lead'])
        n=0
        while n<len(mesh.polygons):
            face=mesh.polygons[n]
            count=len(face.vertices)+2
            d=mesh.polygons[n+1].center-face.center
            k=1 if d.length>2. else (2 if d.z>1.6 and i in (2,5,8) else 0)
            if k:
                for j in range(n,n+count):
                    mesh.polygons[j].material_index=k
            n+=count
        mesh.update()


def feet(job):
    """Soot at the nine exposed deck transitions, before the morning burn."""
    g=Parts(job,'Heat shields and seats')
    for i,(sx,sy) in enumerate(FOOT_MARKS):
        a,b=span(0)
        x=sx*a if sx!=2 else WIDTH
        y=sy*(b if sx!=2 else WIDTH)
        w=1.11 if sx*sy and sx!=2 else .59
        # Leave the north guardrail clear and seat over the existing pads.
        depth=.839 if sy==1 and w>1 else w
        z=.268 if w>1 else .115
        if w<1:
            g.box((x,y,z*.5),(w+.25,w+.25,z),'iron')
        h=job.random.uniform(.48,.94)
        slope=V((-(a-WIDTH)*sx/RAKE,-(b-WIDTH)*sy/RAKE,1)) if sx!=2 else Z
        at=V((x,y,0))
        g.brick(at+slope*(z+h*.5),w*X,depth*Y,h*slope,'iron2')
        g.brick(at+slope*(z+.036),(w+.092)*X,(depth+.092)*Y,.074*slope,'carbon')
        for ax in (-.39,.11,.34):
            p=at+slope*(z+h*job.random.uniform(.51,.78))
            g.brick(p+V((ax*w,-depth*.5,0)),X*.087,Y*.012,slope*(h*.4),'carbon')
        for q in (-1,1):
            for v in (-1,1):
                g.bolt(at+V((q*w*.32,v*depth*.32,0))+slope*(z+h),Z,.063,'bolt',False)
    g.flush()


def landing(g,x,y,h,dx,dy,push,idx):
    """Grating, curb, two rail returns, triangular knees and brush repairs."""
    g.box((x,y,h-.074),(dx,dy,.148),'iron')
    for side in (-1,1):
        xx=x+side*(dx/2-.05)
        g.box((xx,y,h-.142),(.125,dy+.06,.21),'primer')
        g.beam((xx,y+dy*.46,h-1.14),(xx,y-dy*.43,h-.19),.109,'primer',.14)
    y0=y-dy*.5
    g.box((x,y0,h+.046),(dx,.064,.146),'dull')
    for side in (-1,1):
        xx=x+side*(dx*.5-.038)
        for z in (.53,1.054):
            if side==(-1 if idx==0 else 1):
                # Break the rail at the stair or fixed ladder, bend at the top.
                g.pipe([(x,y0,h+z),(xx,y0,h+z),(xx,y-.45,h+z)],.029,'iron2',6,.12)
                g.round((xx,y+.418,h+z),(xx,y+dy*.43,h+z),.029,'iron2',6)
            else:
                g.pipe([(x,y0,h+z),(xx,y0,h+z),(xx,y+dy*.46,h+z)],
                       .029,'iron2' if idx==0 else 'red',6,.135)
        for yy in (y0,y+dy*.38):
            g.round((xx,yy,h-.109),(xx,yy,h+1.056),.032,'iron',8)
            g.box((xx,yy,h+.071),(.109,.105,.207),'primer')
        if idx*2+(side>0) in SCUFFS:
            q=V((xx-side*.198,y0,h+1.054))
            g.round(q,q-X*side*.127,.0315,'alloy',8)
            g.round(q-X*side*.126,q-X*side*.24,.032,'edge',8)
    g.round((x,y0,h-.08),(x,y0,h+1.08),.031,'iron2')
    for side in (-1,1):
        xx=x+side*(dx*.5-.06)
        g.beam((xx,y+dy*.45,h-.14),(xx,push,h-.14),.13,'iron',.22)
        g.beam((xx,y+dy*.45,h-1.15),(xx,push,h-.16),.11,'iron',.12)
        g.beam((xx,y+dy*.45,h-1.15),(xx,y+dy*.45,h),.11,'iron')


def stations(job):
    for i,args in enumerate(LANDINGS):
        g=Parts(job,'Service landing %d'%(i+1))
        landing(g,*args,i)
        x,y,h,dx,dy,q=args
        # Bear on the gallery frames, or through-posts above the first floor.
        if i==2:
            for xx in (x-dx*.5+.06,x+dx*.5-.06):
                g.beam((xx,q,LEVEL[1]),(xx,q,LEVEL[2]-.35),.17,'primer',.18)
                g.beam((xx,q,h-1.48),(xx,y-.644,h-.21),.115,'red',.116)
        g.flush()


def valve_chests(job):
    """Handwheel, stem, cast body, paired flanges and inset switch gear."""
    for i,(x,y,h,dx,dy,q) in enumerate(LANDINGS):
        g=Parts(job,'Bypass station %d'%(i+1))
        x+=(-.24,.22,.07)[i]
        y+=.24
        z=h+(1.16,1.27,1.39)[i]
        g.pipe([(x-.67,y,h-.26),(x-.67,y,z),(x+.69,y,z),
                (x+.69,y,z+.84),(x+.69,q+.41,z+.84)],.117,'jacket',10,.215)
        p=V((x,y,z))
        g.round(p-X*.29,p+X*.29,.165,'valve',12)
        g.round(p-X*.208,p-X*.043,.17,'valve',12,.258)
        g.round(p-X*.045,p+X*.214,.257,'valve',12,.161)
        for sign in (-1,1):
            for offset in (.271,.342):
                a=p+sign*offset*X
                g.round(a,a+sign*.055*X,.211,'iron2' if offset>.28 else 'valve',12)
            for j in range(8):
                a=p+X*(.40*sign)+.173*(Y*cos(j*pi/4)+Z*sin(j*pi/4))
                g.bolt(a,X*sign,.029,'bolt',False)
        ax=V((.75,-.66,.17*i)).normalized()
        g.round(p+ax*.16,p+ax*.39,.136,'valve',12,.08)
        g.round(p+ax*.368,p+ax*.419,.133,'bolt',10)
        g.round(p+ax*.414,p+ax*.666,.041,'silver',8)
        hub=p+ax*.64
        u=ax.cross(Z).normalized()
        w=u.cross(ax)
        rim=[hub+.232*(u*cos(t*pi/8)+w*sin(t*pi/8)) for t in range(17)]
        g.pipe(rim,.024,'edge' if i else 'dull',6,cap=False)
        for t in range(0,16,4):
            g.beam(hub,rim[t],.031,'edge')
        g.box((x-.635,y+.188,h+.52),(.63,.34,.857),'green')
        g.box((x-.628,y+.019,h+.52),(.628,.033,.792),'iron2')
        g.box((x-.626,y-.01,h+.964),(.685,.491,.056),'zinc')
        for j in range(4):
            g.box((x-.635,y-.023,h+.36+j*.061),(.45,.069,.032),'seat')
        g.flush()


def east_feed(h,j=0):
    # Cant the lower bank south of the four DECK mains, then pick up
    # the existing 3rd to 5th risers at the 100 foot framing.
    return V((span(h)[0]+.61,-3.74+.363*(2+j)-1.52*(1-h/29.07),h))


def east_rack(job):
    """The insulated cluster that follows the lower rake (rollout L06).
    All three feeds turn into the existing staggered pipe bank."""
    g=Parts(job,'Raked service bank')
    u=(east_feed(1)-east_feed(0)).normalized()
    for j,(r,finish) in enumerate(((.164,'raked'),(.116,'slag'),(.142,'ash'))):
        h=29.07-.31*j
        p=east_feed(h,j)
        x=5.52 if j%2 else 5.13
        a=east_feed(.58,j)
        g.round((a.x,a.y,.028),a,.063+r,'iron',12,r+.022)
        g.round((a.x,a.y,-.002),(a.x,a.y,.171),r+.105,'seat',12)
        g.pipe([a-Z*.12,a,p,(x,p.y,h)],r,finish,12,.335)
        for z in (1.33,7.24,12.55,17.05,22.41,25.17,28.03):
            p=east_feed(z+.13*j,j)
            g.round(p,p+u*.079,r+.035,'iron',10)
            g.round(p+u*.076,p+u*.099,r+.047,'iron2' if j else 'bolt',10)
    for i,h in enumerate(BRANCHES):
        p=east_feed(h)
        if i in REWRAPS:
            # New cans stop short of some older collars.
            lower,upper,skin=((.28,.17,'jacket'),(.223,.168,'paper'),
                              (.284,.105,'raked'),(.287,.149,'paper'),
                              (.203,.155,'jacket'))[REWRAPS.index(i)]
            g.round(p-u*lower,p+u*upper,.174,skin,12)
            # Turned overlap of the replacement jacket between the bands.
            # The fold wanders a little depending on where it was closed.
            alpha=(.12,-.62,-.43,-.16,-.87)[REWRAPS.index(i)]
            t=Y.cross(u).normalized()
            n=t*cos(alpha)+Y*sin(alpha)
            v=u.cross(n).normalized()
            o=p+n*.172-u*.036
            g.brick(o,u*.326,v*.064,n*.024,'bolt' if i==3 else 'jacket')
            end=o+v*.026+n*.014
            g.brick(end,u*.329,v*.018,n*.012,'iron' if i==0 else 'raked')
            for off in (-.117,.022,.104):
                g.round(o+u*off+n*.005,o+u*off+n*.019,.012,'bolt',6)
        for d,r,t in ((-.295,.181,.038),(-.234,.175,.038),(.131,.176,.051),(.184,.188,.03)):
            skin=('iron2','zinc','ash','iron','mastic','raked','bolt')[i]
            g.round(p+u*d,p+u*(d+t),r,skin if d<.15 else 'iron2',12)
    for i,h in enumerate(CLIPS):
        p=east_feed(h)
        a=p+X*.234
        mat='alloy' if i in ZINC_LAPS else 'iron'
        g.beam(a-Y*.262,a+Y*.934,.074,mat,.099)
        for side in (-.242,.919):
            b=a+Y*side
            g.beam(b,b-X*.87,.108,'iron',.107)
            g.bolt(b,X,.041,'iron2')
        for j,r in enumerate((.164,.116,.142)):
            b=east_feed(h,j)
            g.round(b-u*.037,b+u*.043,r+.026,mat,10)
            g.beam(b+X*r*.68,b+X*.244,.094,'seat',.053)
        # As-installed strap tails were sheared with different stick-outs.
        k=job.random
        b=a-Y*.242
        tail=b-Y*k.uniform(.098,.261)+u*k.uniform(-.118,.043)
        g.beam(b,tail,.053,mat,.027)
        c=tail+X*.045-u*(.013+.009*(i%3))
        g.beam(tail,c,.046,'ash' if i%3 else 'bolt',.029)
        if i in (2,3,5):
            # Short wrap-back around the ear of the band.
            p1=a+Y*(.077+.063*i)
            g.brick(p1+X*.047,X*.033,Y*.092,u*.133,'iron2')
            g.bolt(p1+X*.059,X,.029,'bolt',False)
    g.flush()


def bights(job):
    """Four paired instrument looms. Two travel underneath the wireway
    and two pass over its apron where the bends clear the column webs."""
    g=Parts(job,'Control drops')
    for i,(x1,x2,h,sag) in enumerate((
            (-12.02,-8.91,LEVEL[1],.178),(-8.51,-6.49,LEVEL[1],.211),
            (5.19,9.97,LEVEL[1],.225),(4.36,8.18,LEVEL[2],.163))):
        apron=i>=2
        y=-span(h)[1]
        height=h-(.431 if apron else .84)
        reach=(-.536 if i==2 else -.418) if apron else .48
        a=V((x1,y+reach,height))
        b=V((x2,y+reach,height))
        for p in (a,b):
            if apron:
                # Boxes and shield caps sit against the structural web.
                depth=-reach-.112
                u=p+Z*.124+Y*(depth*.5-.102)
                g.box(u,(.363,depth,.394),'edge' if i==3 else 'ash')
                g.box(u+Z*.208,(.369,depth+.066,.036),'slag')
                g.box(p+Z*.134-Y*.097,(.299,.065,.339),'iron2')
                for sgn in (-1,1):
                    g.bolt(p+Z*(.131+.099*sgn)-Y*.124,-Y,.032,'bolt',False)
                g.box(u-Z*.167,(.406,depth+.042,.083),'iron')
                v=V((p.x,y-.223,h-.507))
                g.brick(v,X*.513,Y*.073,Z*.281,'dull' if i==3 else 'iron')
                for sgn in (-1,1):
                    g.bolt(v-Y*.039+X*.204*sgn,-Y,.036,'bolt',False)
            else:
                g.box(p+Z*.192,(.32,.246,.453),'iron2')
                g.box(p+Z*.070,(.38,.288,.111),'seat')
            for side in (-.063,.063):
                q=p+Y*side
                g.round(q-Z*.076,q+Z*.071,.06,'bolt',8)
                if apron:
                    g.round(q-Z*.115,q-Z*.068,.054,'oil',8)
        for j in (0,1):
            xa,xb=(p+Y*(j*2-1)*.063-Z*(.097 if apron else .011) for p in (a,b))
            drop=sag+(.091 if i==3 else -.063 if i==2 else .026)*j
            jacket=(('weave','raked'),('weave','rubber'),
                    ('paper','rubber'),('rubber','ash'))[i][j]
            line=sim.hang('TOWER_Control %d.%d'%(i,j),xa,xb,
                    sag=drop,radius=(.04 if apron else .034) if j==0 else .026,
                    kink=.005,seed=SEED+31*i+j,
                    material=job.paint[jacket],
                    collection=job.collection)
            line.parent=job.mast
            line.data.bevel_resolution=1 if apron else 0
            line.data.use_fill_caps=False
            line_response(line,i,j,drop,x2-x1)
    g.flush()


def shield_circuits(job):
    """Run behind the toe of the south gusset. The bend around the
    triangulated web keeps this corner in shadow from below the rim."""
    g=Parts(job,'South field terminations')
    h=LEVEL[1]
    u=(Z+Y*((s.LUT_FEET[1]-WIDTH)/RAKE))
    o=V((0,-span(h)[1]-.096,h))
    m=o-u*1.413
    g.brick(m-Y*.037,X*.285,Y*.128,u*.213,'iron')
    g.brick(m-Y*.104,X*.233,Y*.045,u*.161,'slag')
    for sign in (-1,1):
        g.bolt(m-Y*.129+sign*X*.072,-Y,.025,'bolt',False)
    for j,x in enumerate((-.059,.038)):
        a=m+X*x-Y*.083
        b=o-u*3.427+X*x-Y*.083
        g.pipe([a,b,b-Y*.077-u*.253,b-Y*.002-u*.61,
                b+Y*.166-u*.772,b+Y*.161-u*.981],.022 if j else .026,
                'raked' if j==0 else 'iron',8,.141)
        g.round(a-u*.221,a-u*.071,.042,'bolt',6)
    for t in (1.93,2.28,3.31):
        p=o-u*t
        g.brick(p-Y*.053,X*.231,Y*.111,u*.045,'iron2')
        g.brick(p-Y*.119,X*.248,Y*.031,u*.038,'ash' if t<2 else 'bolt')
    # The lead passes behind the gusset and back to a junction under
    # the platform. Its secondary service loop has a sealed steel ferrule.
    a=m+X*.096-Y*.058
    b=V((.563,-span(h)[1]-.044,h-.826))
    g.pipe([a,a+X*.167,a+X*.351+u*.092,b-u*.039-Y*.188,b-u*.036+Y*.092,b+u*.31+Y*.134],
           .023,'weave',6,.121)
    g.round(b-Y*.036-u*.042,b+Y*.065-u*.042,.051,'iron2',6)
    g.flush()


def elbows(job):
    """Five insulated recirculation returns entering south-side trunnions."""
    for j,num in enumerate(ACTIVE):
        g=Parts(job,'Service loop %d'%num)
        hinge=job.rig('Arm',num)
        x,y,z=hinge.location-job.mast.location
        z+=WALK[num-1]
        height=z+2.38
        # Fixed pipes end at one of the original upright connections.
        y0=-4.51+.27
        a=V((x,y0,z+.72))
        d=(2.68,2.94,1.01,1.16,.86)[j]
        b=V((x+d,y+.98,z+(1.82,1.48,1.86,1.4,1.491)[j]))
        r=(.17,.147,.184,.145,.105)[j]
        g.pipe([a,(b.x,y0,a.z),(b.x,y0,height),(b.x,b.y,height),
                b,(x,b.y,b.z),(x,y+.5,b.z)],r,('jacket','paper','white','jacket','zinc')[j],10,.32)
        for h in (a.z+.414,height-.37):
            p=V((b.x,y0,h))
            g.round(p,p+Z*.088,r+.049,'bolt',10)
            g.beam(p,p-Y*.482,.071,'primer')
        g.flush()


def hang_points(a,b,sag):
    delta=b-a
    line=V((delta.x,delta.y,0))
    # Convert excess length to points sampled at equal arc intervals.
    length=delta.length*(1+8*sag*sag/3)
    hv=line.normalized()
    knots=[a+x*hv+z*Z for x,z in sim._catenary(line.length,delta.z,length,80)]
    arc=[0.]
    for p,q in zip(knots,knots[1:]):
        arc.append(arc[-1]+(q-p).length)
    points=[a]
    j=1
    for i in range(1,SEGMENTS):
        d=arc[-1]*i/SEGMENTS
        while d>arc[j]:
            j+=1
        points.append(knots[j-1].lerp(knots[j],(d-arc[j-1])/(arc[j]-arc[j-1])))
    return points+[b]


def lag_cable(knots,poses):
    """Verlet integration, local slip limited by the guide on the east cheek.
    The same material length is used throughout the displacement."""
    _,R,tail=poses[0]
    p=[R@q for q in knots]
    old=[q.copy() for q in p]
    rest=[(a-b).length for a,b in zip(p,p[1:])]
    forward=range(SEGMENTS)
    backward=range(SEGMENTS-1,-1,-1)
    last=poses[0][0]
    for time,rot,vector in poses[1:]:
        dt=base.T(time)-base.T(last)
        last=time
        q=[2*a-b+(b-a)*(dt*2.45)-Z*(9.81*dt*dt) for a,b in zip(p,old)]
        q[0]=rot@knots[0]
        q[-1]=rot@(knots[-1]+vector-tail)
        step_x=rot@X
        # Guard the walkway side. The free cable cannot pass through it.
        for it in range(14):
            for i in (backward if it%2 else forward):
                d=q[i+1]-q[i]
                ds=d*(1-rest[i]/max(.0001,d.length))
                if i==0:
                    q[i+1]-=ds
                elif i==SEGMENTS-1:
                    q[i]+=ds
                else:
                    q[i]+=ds*.5
                    q[i+1]-=ds*.5
            if it%3==1:
                for t in q[1:-1]:
                    t+=step_x*max(0.,1.014-t.dot(step_x))
        old,p=p,q
        local=rot.transposed()
        yield time,[local@k for k in p]


def arm_poses(arm,carrier):
    a=next(q for q in craft.curves(arm) if q.array_index==2 and q.data_path=='rotation_euler')
    c=sorted((q for q in craft.curves(carrier) if q.data_path=='location'),key=lambda q:q.array_index)
    trip=base.frame_at(base.THROW)
    return [(f,Matrix.Rotation(a.evaluate(f),3,'Z'),V([q.evaluate(f) for q in c]))
            for f in [trip]+[i*.25 for i in range(round(trip*4)+1,(base.N+1)*4+1)]]


def key_flex(ob,chains,poses):
    first=ob.shape_key_add(name='TOWER_Hang',from_mix=False)
    sk=ob.data.shape_keys
    sk.name=ob.name+' travel'
    sk.use_relative=False
    first.interpolation='KEY_LINEAR'
    sk.eval_time=first.frame
    sk.keyframe_insert('eval_time',frame=poses[0][0])
    tracks=[lag_cable(p,poses) for p,r in chains]
    for sample in zip(*tracks):
        f=sample[0][0]
        # Keep every integration step during the fast stroke and first
        # rebound. This keeps the gland seated across the shutter interval.
        if f!=int(f) and base.T(f)>base.THROW+.194:
            continue
        key=ob.shape_key_add(name='TOWER_Pull %06.2f'%f,from_mix=False)
        key.interpolation='KEY_LINEAR'
        data=[]
        for (_,pts),(_,r) in zip(sample,chains):
            data.extend(coord for v in tube_rings(pts,r,SIDES) for coord in v)
        key.data.foreach_set('co',data)
        sk.eval_time=key.frame
        sk.keyframe_insert('eval_time',frame=f)
    for c in craft.curves(sk):
        for k in c.keyframe_points:
            k.interpolation='LINEAR'


def return_hoses(job):
    for num in HOSES:
        arm=job.rig('Arm',num)
        carrier=job.rig('Carrier',num) if num!=9 else arm
        dz=WALK[num-1]
        L=arm['length']
        moving=num in ACTIVE and base.SID=='S6'
        if moving:
            poses=arm_poses(arm,carrier)
        g=Parts(job,'Jumper hangers %d'%num,arm)
        h=Parts(job,'Throw ferrules %d'%num,carrier)
        cable=Parts(job,'Flex returns %d'%num,arm)
        chains=[]
        for j,sag in enumerate(SAGS[num]):
            r=.051 if j==0 and num in (1,4,6,7) else .034 if j==0 else .023
            # Arm end: small pressed yoke on the last lattice bay.
            mount=V((1.226+.168*j,-L+2.74+.15*j,dz-.66))
            top=mount+Z*.105
            b=V((1.318+.198*j,.101,-.047))
            if num==9:
                mount=V((1.536,-L+6.93,.27))
                top=mount+Z*.105
                b=V((1.572,-L+3.856,-.24))
                h.beam(b+Z*.073,b-Y*.39+Z*.073,.139,'primer')
                free=b
            else:
                # Offset the crossarm toward the missile to clear the gate
                # as the slide comes home. Tie both glands to one bracket.
                if j==0:
                    start=V((.49,.256,b.z+.14))
                    corner=V((.793,b.y,b.z+.14))
                    last=b+Z*.14+X*(.208 if len(SAGS[num])>1 else .021)
                    h.beam(start,corner,.126,'dull',.137)
                    h.beam(corner,last,.126,'edge',.14)
                loc=poses[0][2] if moving else carrier.location
                free=loc+carrier.rotation_euler.to_matrix()@b
            g.beam(V((.9 if num!=9 else 1.,top.y,top.z)),top,.165,'primer',.131)
            g.beam((.837,top.y,top.z-.32),top,.075,'red')
            for group,p in ((g,mount),(h,b)):
                group.round(p-Z*.022,p+Z*.177,r+.032,'bolt',8)
                group.round(p+Z*.018,p+Z*.064,r+.049,'silver',8)
            pts=hang_points(mount,free,sag)
            chains.append((pts,r))
            cable.pipe(pts,r,'weave' if j==0 else 'rubber',SIDES)
        g.flush()
        h.flush()
        ob=cable.flush()
        if moving:
            key_flex(ob,chains,poses)


def diagonal(g,p,q,face,metal,coat,idx):
    """Add the rolled edges and bolted end straps to an existing web."""
    d=(q-p).normalized()
    u=d.cross(Z).normalized()
    if u.dot(face)<0:
        u=-u
    v=u.cross(d)
    # Flanges should not quite bury the edge of the 246 mm bar.
    start=p+d*(.53 if p.z<.1 else .28)
    end=q-d*.22
    for side in (-1,1):
        off=side*v*.145
        g.brick((start+end)*.5+off,u*.337,v*.028,end-start,metal)
    for j,s in enumerate((.128,.882)):
        centre=p.lerp(q,s)
        half=(.255,.4)[j]
        a=centre+u*.13
        g.brick(a,d*(half*2),v*.261,u*.033,coat)
        for offset in (-half+.081,half-.081):
            for k in (-.064,.064):
                g.bolt(a+d*offset+u*.016+v*k,u,.036,'bolt' if idx==2 else metal,False)


def chevrons(job):
    # The near and south faces are the ones seen above the slab.
    for i in range(3):
        g=Parts(job,'Rolled chevrons %d'%i)
        a,b=span(LEVEL[i])
        w,d=span(LEVEL[i+1])
        primary='iron2' if i==0 else ('red' if i==1 else 'primer')
        patch='iron' if i==0 else ('dull' if i==1 else 'edge')
        h=LEVEL[i+1]
        for j,face in enumerate((-Y,X)):
            center=V((0,-d,h)) if j==0 else V((w,0,h))
            across=X if j==0 else Y
            corners=(V((-a,-b,LEVEL[i])), V((a,-b,LEVEL[i]))) if j==0 else (
                     V((a,-b,LEVEL[i])), V((a,b,LEVEL[i])))
            for k,p in enumerate(corners):
                skin=primary
                if i==1:
                    skin=('red','dull','rose','red')[j*2+k]
                if i==0 and k==0:
                    skin='slag'
                diagonal(g,p,center-Z*.35,face,skin,patch,j*2+k)
            if i==2 and j==1:
                continue
            # Spandrel gusset at the apex, raked back onto the centre post.
            up=V((0,0,1))-face*((a-w if j else b-d)/(h-LEVEL[i]))
            anchor=center+face*.153
            co=[(-.941,-.08),(-.947,-.56),(-.498,-1.019),(-.208,-1.139),
                (.208,-1.139),(.49,-1.019),(.936,-.56),(.941,-.08)]
            g.profile([anchor+x*across+z*up for x,z in co],face*.047,
                      'iron2' if i==0 and j==0 else patch)
            for side in (-1,1):
                for u,v in ((.79,.28),(.79,.478),(.56,.67),(.34,.848),(.141,1.01),(.102,.381)):
                    a1=anchor+side*u*across-v*up+face*.046
                    metal='bolt' if (u in (.141,.56) and side<0) else primary
                    g.bolt(a1,face,.045,metal,i<2 and j==1)
            # The flange feet on each side of this joint take the shear.
            for side in (-1,1):
                for k,frac in enumerate((.174,.51,.798,.939)):
                    if j==1 and k==3:
                        continue
                    p=center+across*(frac*(w if j==0 else d)*side)-Z*.352+face*.189
                    g.brick(p,across*.033,face*.099,Z*.501,primary)
                    if k==1 or k==3:
                        g.brick(p+across*.183,across*.031,face*.088,Z*.484,primary)
                    if k==2:
                        g.brick(p+across*.228-face*.018,across*.397,face*.058,Z*.498,patch)
                        for u in (.106,.355):
                            for v in (-.145,.146):
                                g.bolt(p+across*u+face*.012+Z*v,face,.039,primary,False)
        g.flush()


def column_splices(job):
    """Cover plates at the changes of section. The centre of every splice
    follows the original rake, including the two non-square bottom bays."""
    for sx in (-1,1):
        g=Parts(job,'Corner shoes '+('SE' if sx==1 else 'SW'))
        p=V((s.LUT_FEET[0]*sx,-s.LUT_FEET[1],0))
        d=(V((WIDTH*sx,-WIDTH,RAKE))-p).normalized()
        side=Y.cross(d).normalized()*sx
        front=side.cross(d)*sx
        for i in range(1,4):
            h=LEVEL[i]
            o=p+d*(h/d.z)
            col='iron' if i==1 else 'dull'
            mat='iron2' if i==1 else 'red'
            # Crop off the upper corners of the cover plate, leaving a ledge.
            for face,u,width,offset in ((side,front,.456,.558),(front,side,.545,.413)):
                outline=[(-width,-.796),(-width,.225),(-width+.162,.423),
                         (width-.144,.423),(width,.249),(width,-.796)]
                a=o+face*offset-d*.03
                g.profile([a+u*x+d*z for x,z in outline],face*.063,col)
                for v in (-1,1):
                    x=(width-.112)*v
                    for z in (-.658,-.467,-.291,.142,.286):
                        g.bolt(a+face*.062+u*x+d*z,face,.046,
                              'bolt' if i==1 and z>.0 else mat,sx==1 and i<=2)
                # Sharp lip below the contact, and an angle tying the two faces.
                g.brick(a-d*.803,u*(width*2+.048),face*.197,d*.049,mat)
                g.brick(a-d*.024,u*(width*2+.032),face*.174,d*.088,mat)
            g.brick(o+side*.584+front*.432-d*.211,d*1.124,side*.095,front*.128,mat)
            if sx>0 and i<=2:
                bond(g,o,d,side,front,i)
            # Edge stiffeners looking into the side of the built-up column.
            for v in (1.19,2.52,5.18,6.92):
                if v>=h-LEVEL[i-1]-.52:
                    break
                a=o-d*v
                # Clip the unladen west ribs to the outside flange. Only
                # the bracket carrying the bolted shoe extends past the web.
                bracket=i<3 and v==2.52
                offset,width=(.284,.198) if sx<0 and not bracket else (.36,.459)
                g.brick(a+side*offset,d*.035,side*width,front*.718,
                        'primer' if i>1 else 'iron')
                if bracket:
                    g.brick(a+side*.563+d*.216,d*.41,front*.345,side*.077,col)
                    for w in (-1,1):
                        g.bolt(a+side*.6+d*.263+front*(w*.094),side,.043,'bolt')
        g.flush()


def bond(g,centre,up,east,south,tier):
    """Flexible bonding jumper across the field splice, with crimp eyes."""
    a=centre+east*.63+south*(.216 if tier==1 else -.179)
    p=a+up*.221
    q=a-up*.573
    for end,d in ((p,-1),(q,1)):
        g.brick(end+up*(d*.044),up*.176,east*.039,south*.077,'bolt')
        g.bolt(end+east*.014,east,.034,'bolt',True)
        terminal=end+up*(d*.104)+east*.013
        g.round(terminal-up*.057,terminal+up*.047,.042,'seat',8)
        g.round(terminal-up*.018,terminal+up*.021,.047,'bolt',8)
    # Let the slack fall low at the return. Both tails enter the crimps.
    out=(east*.143+south*(.151 if tier==1 else -.127))
    g.pipe([p-up*.119+east*.014,p-up*.206+east*.018,p+out-up*.459,
            q+out*1.25+up*.101,q+east*.031+up*.161,q+east*.014+up*.116],
           .021,'weave' if tier==1 else 'rubber',6,.084)


def supports(job):
    """Unistrut carries the clamps down to the deck, with splice shoes
    and outriggers to the horizontal rim girders."""
    g=Parts(job,'Pipe rack outriggers')
    for delta in (-.242,.919):
        off=Y*delta-X*.275
        p=east_feed(.036)+off
        end=east_feed(30.456)+off
        g.beam(p,end,.143,'iron',.133,axis=Y)
        g.beam(p+X*.078,end+X*.078,.156,'iron2',.04,axis=Y)
        g.box((p.x,p.y,.149),(.401,.319,.298),'iron')
        for i,h in enumerate(LEVEL[1:5]):
            z=h-.325
            a=east_feed(z)+off
            g.beam(a,a-X*.472,.187,'dull' if i else 'iron',.234)
            g.beam(a-Z*.348+X*.127,a-X*.37+Z*.043,.128,'edge' if i else 'iron2')
            for r in (-.43,.28) if i!=3 else (-.43,-.13):
                q=east_feed(h+r)+off
                g.box(q,(.273,.181,.126),'oil' if i==0 else 'primer')
                g.bolt(q+X*.136,X,.045,'bolt',False)
    g.flush()


def weather_atlas():
    """Pack three masks for rolled steel. R holds dirt, G oxide and B the
    lighter substrate. Work in the local dimensions of each piece, including
    the two bolt patterns of the splice. Leave a black margin for bare UVs."""
    import numpy as np
    rng=np.random.default_rng(SEED+610)
    W,H=2048,1024
    atlas=np.zeros((H,W,4),np.float32)
    atlas[:,:,3]=1.
    rect={}
    def patch(name,x0,y0,n,m,w,h,bolts=(),web=False):
        rect[name]=((x0+3)/W,(y0+3)/H,(n-6)/W,(m-6)/H)
        xx=np.linspace(-w*.5,w*.5,n,dtype=np.float32)[None,:]
        zz=np.linspace(0,h,m,dtype=np.float32)[:,None]
        def field(s,t):
            # Interpolate a random grid at the local size of a chip.
            u,v=int(w/s)+2,int(h/t)+2
            g=rng.random((v,u),dtype=np.float32)-.5
            i=np.linspace(0,u-1.01,n,dtype=np.float32)
            j=np.linspace(0,v-1.01,m,dtype=np.float32)
            a,b=i.astype(np.int32),j.astype(np.int32)
            h1=g[:,a]+np.diff(g,axis=1)[:,a]*(i-a)[None,:].astype(np.float32)
            return h1[b]+np.diff(h1,axis=0)[b]*(j-b)[:,None].astype(np.float32)
        grain=field(.011,.014)*.54+field(.027,.048)*.75+field(.061,.117)*.46
        wash=field(.023,.36)*.53+field(.117,.65)*.79
        edge=np.minimum(w*.5-np.abs(xx),np.minimum(zz,h-zz))
        dirty=np.maximum(0,wash*.24+grain*.07+.09)
        # Dust on ledges, scuffed enamel on radiused edges.
        dirty+=np.maximum(0,.052-edge)*5.8
        bloom=np.clip((.028+grain*.106+wash*.039-edge)*36.,0,1)
        rust=bloom*.52
        chip=np.clip((.018+grain*.044-edge)*105.,0,1)*np.clip(grain*2.54+.33,0,1)
        def drip(x,z,ln,r,force):
            nonlocal dirty,rust
            # Only the immediate area of this ferrule. Feather and break
            # the stream below it. Oval edge of the rusty washer at the top.
            l=max(0,int((x-4*r+w*.5)*n/w))
            t=min(n,int((x+4*r+w*.5)*n/w)+1)
            a=max(0,int((z-ln-2*r)*m/h))
            b=min(m,int((z+3*r)*m/h)+1)
            box=np.s_[a:b,l:t]
            g=grain[box]
            dx=xx[:,l:t]-x
            dz=z-zz[a:b,:]
            trail=np.clip(1.-dz/ln,0,1)*np.clip(dz/r+.28,0,1)
            wiggle=dx+r*(g*.34+wash[box]*.56)
            line=trail*np.clip(1.19-np.abs(wiggle)/(r*(.44+trail*.69)),0,1)
            washer=np.clip(1.32-np.sqrt(dx*dx+dz*dz)/(r*2.32)+g*.42,0,1)
            rust[box]+=force*(.81*washer+line)*np.clip(.79+g*.74,0,1)
            dirty[box]+=force*(.73*washer+.72*line)
        for x,z in bolts:
            drip(x,z,rng.uniform(.145,.48),rng.uniform(.017,.031),rng.uniform(.54,1.08))
        if web:
            dirty+=np.clip((.19-zz+grain*.011)*5,0,1)*.53
            for i in range(23):
                drip(rng.uniform(-w*.5,w*.5),h-.065,
                     rng.uniform(.087,.72),rng.uniform(.012,.047),rng.uniform(.21,.77))
        if h>4:
            # Horizontal tabs cast a shelter line. Oxide drains from
            # the fillets at the edges, runs fade out with distance.
            for z in (h-.61,h-1.19,h-2.52,h-5.18,h-6.92):
                if z<0:continue
                dirty+=np.clip(1.-np.abs(zz-z)*16.8,0,1)*.54
                for sgn in (-1,1):
                    drip(sgn*(w*.5-rng.uniform(.01,.059)),z,
                         rng.uniform(.34,1.47),rng.uniform(.024,.064),rng.uniform(.52,1.16))
            # Narrow bands of recent primer brushed across the old finish.
            for j in range(rng.integers(1,4)):
                x=rng.uniform(-.5,.5)*w
                z=rng.uniform(.87,h-.4)
                band=np.maximum(abs(xx-x)-rng.uniform(.047,.132),abs(zz-z)-rng.uniform(.08,.327))
                fresh=np.clip((.013+grain*.052-band)*68.,0,1)
                rust+=fresh*rng.uniform(.13,.41)
                dirty+=fresh*rng.uniform(.04,.29)
                chip+=fresh*.086
            if w>.6:
                # Sleeve marks below the cleats on the front web.
                for i in range(3):
                    x=(-.173,.186,.062)[i]+rng.uniform(-.072,.072)
                    z=(2.06,4.38,7.164)[i]+rng.uniform(-.144,.082)
                    drip(x,z,rng.uniform(.36,.91),.052,rng.uniform(.5,.8))
        tile=atlas[y0:y0+m,x0:x0+n]
        tile[:,:,0]=np.clip(dirty,0,1)
        tile[:,:,1]=np.clip(rust*.89,0,1)
        tile[:,:,2]=np.clip(chip*.61,0,1)
    for i in range(10):
        patch('upright%d'%i,16+96*i,8,96,1008,.73 if i<5 else .394,9.84)
    for i in range(4):
        patch('beam%d'%i,1024,4+i*115,1016,115,10.8,.61,web=True)
    for i in range(2):
        bolts=[(s*x,1.139-z) for s in (-1,1) for x,z in
               ((.79,.28),(.79,.478),(.56,.67),(.34,.848),(.141,1.01),(.102,.381))]
        patch('plate%d'%i,1024+506*i,476,504,264,1.888,1.059,bolts)
    for i in range(4):
        w=.456 if i%2==0 else .545
        bolts=[(s*(w-.112),z+.796) for s in (-1,1)
               for z in (-.658,-.467,-.291,.142,.286)]
        patch('splice%d'%i,1024+252*i,747,249,272,w*2,1.219,bolts)
    image=bpy.data.images.new('TOWER_Weather on fabricated steel',width=W,height=H,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(atlas.ravel())
    image.update()
    image.pack()
    return rect,image


def mark_webs(job):
    """Use the actual projected edges of the end faces to register the bolt
    stains. Plates rake with their columns. No decals floating above steel."""
    regions,job.atlas=weather_atlas()
    rng=random.Random(SEED+856)
    for ob in job.collection.objects:
        if ob.type!='MESH' or ob.parent!=job.mast: continue
        gusset='Rolled chevrons' in ob.name
        splice='Corner shoes' in ob.name
        main='Headframe.' in ob.name and ob.name.endswith(('Iron','Lead oxide','Mill primer'))
        if not (main or splice or gusset):continue
        me=ob.data
        uv=me.uv_layers.new(name='TOWER_Fabrication').data
        for f in me.polygons:
            count=len(f.vertices)
            if count not in (4,6,8) or f.area<.21: continue
            c=f.center
            if c.y>5.5 or c.x<-1 and c.z>23: continue
            pts=[me.vertices[j].co for j in f.vertices]
            if gusset and count==8:
                kind='plate%d'%int(c.z>LEVEL[1])
                u=X if c.y<-5.1 else Y
                v=f.normal.cross(u).normalized()
            elif splice and count==6:
                i=int(abs(f.normal.x)<.6)
                kind='splice%d'%(i+2*int(c.z>LEVEL[1]+1))
                longest=max((pts[j]-pts[j-1] for j in range(count)),key=lambda p:abs(p.z))
                v=longest.normalized()
                u=f.normal.cross(v).normalized()
            elif count==4:
                # Long rolled web in its own coordinates.
                if abs(f.normal.z)>.962:continue
                v=max((pts[1]-pts[0],pts[2]-pts[1]),key=lambda p:p.length)
                length=v.length
                if length<3.23 or f.area/length<.142:continue
                v=v.normalized()
                u=f.normal.cross(v).normalized()
                if abs(v.z)<.16:
                    u,v=v,u
                    kind='beam%d'%rng.randrange(4)
                else:
                    kind='upright%d'%(rng.randrange(5)+(5 if f.area/length<.46 else 0))
            else: continue
            if v.z<0:v=-v
            x=[p.dot(u) for p in pts]
            y=[p.dot(v) for p in pts]
            w=max(x)-min(x)
            h=max(y)-min(y)
            if min(w,h)<.045:continue
            a,b,sx,sy=regions[kind]
            for j,q,r in zip(f.loop_indices,x,y):
                uv[j].uv=(a+sx*((q-min(x))/w),b+sy*((r-min(y))/h))
        me.update()


def wash_group(image):
    """Runoff from the deep girders and a residue tide low on the feet.
    Noise is in metres. Only the bottom 60 feet have these flood marks."""
    tree=bpy.data.node_groups.new('TOWER_Storm wash','ShaderNodeTree')
    for name,typ,way in (('Paint','Color','INPUT'),('Sheen','Float','INPUT'),
                          ('Exposed','Float','INPUT'),('Colour','Color','OUTPUT'),
                          ('Roughness','Float','OUTPUT')):
        tree.interface.new_socket(name=name,in_out=way,socket_type='NodeSocket'+typ)
    def make(typ,name,x,y):
        node=tree.nodes.new(typ)
        node.label=name
        node.location=(x,y)
        return node
    def put(src,dest):
        if isinstance(src,(float,int,tuple)):
            dest.default_value=src
        else:
            tree.links.new(src,dest)
    def op(operation,a,b,x,y,clamp=False):
        n=make('ShaderNodeMath','',x,y)
        n.operation=operation
        n.use_clamp=clamp
        put(a,n.inputs[0])
        put(b,n.inputs[1])
        return n.outputs[0]
    def ramp(a,lo,hi,x,y):
        n=make('ShaderNodeMapRange','',x,y)
        n.interpolation_type='SMOOTHSTEP'
        n.clamp=True
        put(a,n.inputs[0])
        n.inputs[1].default_value=lo
        n.inputs[2].default_value=hi
        return n.outputs[0]
    def colour(rgb,tex,fac,x,y,where):
        n=make('ShaderNodeMixRGB',where,x,y)
        n.blend_type='MULTIPLY'
        put(fac,n.inputs[0])
        put(rgb,n.inputs[1])
        put(tex,n.inputs[2])
        return n.outputs[0]
    gi=make('NodeGroupInput','',0,1010).outputs
    out=make('NodeGroupOutput','',1570,681).inputs
    geo=make('ShaderNodeNewGeometry','',-1710,622).outputs
    coord=make('ShaderNodeTexCoord','Mast coordinates',-1710,-390).outputs
    vec=make('ShaderNodeVectorMath','Gravity streaks',-1450,-390)
    vec.operation='MULTIPLY'
    put(coord['Object'],vec.inputs[0])
    vec.inputs[1].default_value=(7.51,7.51,.689)
    tex=make('ShaderNodeTexNoise','Down the web',-1220,-390)
    put(vec.outputs[0],tex.inputs['Vector'])
    tex.inputs['Scale'].default_value=1.
    tex.inputs['Detail'].default_value=3.5
    tex.inputs['Roughness'].default_value=.62
    noise=tex.outputs['Fac']
    spl=make('ShaderNodeSeparateXYZ','',-1450,514)
    put(geo['Position'],spl.inputs[0])
    z=op('SUBTRACT',spl.outputs[2],base.DECK_Z,-1200,508)
    first=ramp(z,20.,17.9,-863,943)
    below=op('SUBTRACT',LEVEL[1],op('FLOORED_MODULO',z,LEVEL[1],-940,342),-744,343)
    area=op('MULTIPLY',ramp(below,1.94,.46,-520,403),first,-281,435)
    tide=op('ADD',z,op('MULTIPLY',noise,-1.7,-930,97),-732,92)
    soot=ramp(tide,1.23,-.38,-510,105)
    runs=ramp(noise,.463,.631,-800,-336)
    broad=make('ShaderNodeTexNoise','Shelter',-1112,-918)
    put(coord['Object'],broad.inputs[0])
    broad.inputs['Scale'].default_value=.54
    broad.inputs['Detail'].default_value=2.
    shelter=ramp(broad.outputs[0],.376,.701,-668,-861)
    patches=op('MULTIPLY',area,shelter,-176,228)
    wetting=op('ADD',.216,patches,-73,407,True)
    stains=op('MULTIPLY',runs,wetting,157,404)
    light=op('MULTIPLY',stains,gi['Exposed'],373,373,True)
    # Different batches of paint. Never a new hue at each facet.
    per=op('ADD',.717,op('MULTIPLY',geo['Random Per Island'],.433,-912,1197),-693,1196)
    rgb=colour(gi['Paint'],per,1.,394,1117,'Age by length')
    rgb=colour(rgb,(.343,.302,.248,1.),light,675,975,'Grime below flange')
    # Heat has dulled the underside of reused steel at the bottom,
    # especially the side exposed to the throat. Leave the fire bounce.
    orient=make('ShaderNodeSeparateXYZ','Firing side',-434,-978)
    put(geo['True Normal'],orient.inputs[0])
    shadow=op('MAXIMUM',ramp(orient.outputs[2],-.17,-.76,-183,-852),
              op('MULTIPLY',.53,ramp(orient.outputs[1],-.23,-.81,-393,-1160),-192,-1071),53,-885)
    underside=op('MULTIPLY',shadow,ramp(z,26.,8.,33,-566),291,-587)
    rgb=colour(rgb,(.64,.59,.58,1.),underside,880,1021,'Baked enamel')
    rgb=colour(rgb,(.21,.185,.164,1.),soot,966,827,'Old firing residue')
    gloss=op('ADD',gi['Sheen'],op('MULTIPLY',light,.127,630,364),865,483,True)
    rough=op('SUBTRACT',gloss,op('MULTIPLY',soot,.195,841,127),1133,411,True)
    # Exposed edges reveal the dull iron below the oxide and the old
    # footprints of the bolts. Unmapped steel uses the neutral corner.
    uv=make('ShaderNodeUVMap','Fabrication',-1554,2080)
    uv.uv_map='TOWER_Fabrication'
    tex=make('ShaderNodeTexImage','Mill weather',-1248,2022)
    tex.image=image
    tex.extension='EXTEND'
    put(uv.outputs[0],tex.inputs['Vector'])
    sep=make('ShaderNodeSeparateColor','',-841,1978)
    put(tex.outputs[0],sep.inputs[0])
    dirt,rust,chips=[sep.outputs[j] for j in range(3)]
    rgb=colour(rgb,(.31,.266,.232,1.),dirt,1072,1411,'Fretting and wash')
    for i,(fac,finish) in enumerate(((rust,(.095,.036,.014,1.)),
                                       (chips,(.247,.217,.172,1.)))):
        n=make('ShaderNodeMixRGB','Oxidation' if not i else 'Bare edges',1322+i*206,1564)
        put(fac,n.inputs[0])
        put(rgb,n.inputs[1])
        put(finish,n.inputs[2])
        rgb=n.outputs[0]
    rough=op('ADD',rough,op('MULTIPLY',dirt,.18,1091,277),1348,312,True)
    out[0].node.location=(1790,863)
    put(rgb,out['Colour'])
    put(rough,out['Roughness'])
    return tree


def weather(job):
    mark_webs(job)
    streaks=wash_group(job.atlas)
    for name,factor in (('ash',.86),('paper',.77),('slag',.92),
                        ('lead',.85),('flush',.71),('red',.76),('dull',.78),('rose',.73),('edge',.75),
                        ('primer',.7),('iron',.73),('iron2',.79),('valve',.64),
                        ('raked',.94),('jacket',.75),('zinc',.72),('bolt',.82),
                        ('green',.59),('alloy',.75)):
        mat=job.paint[name]
        nt=mat.node_tree
        p=craft.principled(mat)
        group=nt.nodes.new('ShaderNodeGroup')
        group.node_tree=streaks
        group.inputs[2].default_value=factor
        group.location=(-168,477)
        for i,slot in enumerate(('Base Color','Roughness')):
            src=p.inputs[slot].links[0].from_socket
            nt.links.new(src,group.inputs[i])
            nt.links.new(group.outputs[i],p.inputs[slot])
        # The shell becomes chalkier on surfaces that drain to the east.
        if name in ('raked','jacket','iron','bolt','rose','red'):
            for n in nt.nodes:
                if n.type=='TEX_NOISE' and n.inputs['Scale'].default_value>4:
                    n.inputs['Scale'].default_value=4.7
    # Keep cylindrical highlights on long centre pipes without rounding
    # the girder flanges or hexagonal lock nuts.
    for slot in ('Iron','Galvanized','Lagging','Elevator','Mill primer'):
        data=bpy.data.objects[job.prefix+'Headframe.'+slot].data
        i=0
        while i<len(data.polygons):
            sides=len(data.polygons[i].vertices)
            if sides>=8 and (data.polygons[i].center-data.polygons[i+1].center).length>.4:
                for k in range(i+2,i+2+sides):
                    data.polygons[k].use_smooth=True
            i+=sides+2
        data.update()


def service_stairs(job):
    """Sloping open-grid steel stair behind the lower south chevron."""
    g=Parts(job,'Gallery stairs')
    x,y,h,dx,dy,_=LANDINGS[0]
    top=V((x-dx*.5,y,h))
    bottom=V((-14.42,y,-.011))
    count=23
    a=(top-bottom)/count
    for side in (-1,1):
        offset=Y*side*.533
        lo=bottom+offset
        hi=top+offset
        g.beam(lo+Z*.048,hi-Z*.055,.092,'iron',.194)
        for k in (0,5,11,17,23):
            p=lo.lerp(hi,k/count)
            g.round(p-Z*.06,p+Z*1.06,.027,'iron2',6)
            g.box(p+Z*.061,(.102,.078,.161),'iron')
        for hh in (.55,1.045):
            g.round(lo+Z*hh,hi+Z*hh,.029,'bolt',8)
            g.round(hi+Z*hh,V((hi.x,hi.y+side*.178,hi.z+hh)),.027,'iron2',6)
        g.box((lo.x,lo.y,.057),(.415,.231,.116),'iron2')
        g.bolt(lo-X*.129+Z*.124,Z,.033,'zinc',False)
    for i in range(count):
        p=bottom+a*(i+1)-X*a.x*.5
        g.box(p-Z*.027,(a.x+.018,1.024,.051),'bolt' if i!=16 else 'zinc')
        g.box(p-X*.106-Z*.038,(.033,1.05,.081),'iron')
    g.flush()


def service_ladders(job):
    """Fixed access from the deck and the 30 ft platform into the valve nests."""
    for j,(x,y,h,dx,dy,_) in enumerate(LANDINGS[1:]):
        g=Parts(job,'Service ladder %d'%j)
        foot=LEVEL[j]
        a=V((x+.5*dx+.328,y,foot))
        b=V((a.x,a.y,h))
        for side in (-1,1):
            p=Y*(side*.374)
            g.pipe([a+p,b+p+Z*1.019,b+p-X*.365+Z*1.019],
                   .036,'iron' if not j else 'primer',8,.17)
            g.beam(b+p,b+p-X*.418,.091,'iron2')
            g.box(a+p+Z*.046,(.326,.213,.092),'iron2')
        n=round((h-foot)/.295)
        for i in range(n):
            p=a.lerp(b,(i+.73)/n)
            g.round(p-Y*.38,p+Y*.38,.024,'bolt',6)
        centre=b+X*.336
        for hh in (1.043,.03,-.993,-1.97):
            trace=[b+Z*hh-Y*.422]
            trace+=[centre+Z*hh+X*(.398*cos(t*pi/8))+Y*(.422*sin(t*pi/8)) for t in range(-4,5)]
            trace.append(b+Z*hh+Y*.422)
            g.pipe(trace,.021,'iron2' if not j else 'red',6,cap=True)
            for side in (-1,1):
                g.box(b+Z*hh+Y*(side*.389),(.072,.102,.115),'iron')
        for t in (-3,0,3):
            p=centre+X*(.398*cos(t*pi/8))+Y*(.422*sin(t*pi/8))
            g.beam(p-Z*1.99,p+Z*1.072,.043,'iron2' if not j else 'red')
        g.flush()


def supply_bridges(job):
    """Arm-specific pipes outside the dark lattice. Clear of every socket.
    End bends and valve sizes are interpreted from FMT06-09 and L12, L16."""
    for i in (*ACTIVE,9):
        arm=job.rig('Arm',i)
        g=Parts(job,'Bridge service %d'%i,arm)
        L=arm['length']
        dz=WALK[i-1]
        top=dz+.82
        toe=dz-1.012
        w=1.088 if i==9 else .928
        face=-1. if i==9 else 1.
        x=face*(w+.253)
        # Return lines picked up in saddles on the outside of the walkway.
        # Clear the number plate and vary the rise across the valve chests.
        if i==9:
            x=-1.464
            dia=.266
            pts=[(0,.03,1.18),(-1.477,-.661,1.21),(x,-1.67,1.21),
                 (x,-3.08,.244),(x,-L+4.75,.244),(x,-L+4.15,.454),
                 (x,-L+3.574,.454)]
            col='white'
        elif i==4:
            dia=.246
            pts=[(.423,-.16,dz+.56),(x,-1.16,dz+.37),
                 (x,-2.6,dz+.36),(x,-3.1,toe-.257),(x,-L+5.12,toe-.257),
                 (x,-L+3.71,toe+.46),(.79,-L+3.47,toe+.47)]
            col='jacket'
        elif i==5:
            dia=.16
            pts=[(.27,0,top+.11),(.76,-.697,top+.816),(.73,-2.916,top+.816),
                 (.73,-3.55,top+.344),(.73,-7.22,top+.344),
                 (.79,-L+3.19,top+.82),(.415,-L+2.36,top+.44),
                 (.49,-L+2.141,top-.14)]
            col='zinc'
        elif i==6:
            dia=.295
            pts=[(.27,-.12,top+.17),(.847,-.77,top+1.12),
                 (.835,-2.845,top+1.12),(.833,-3.021,top+.38),
                 (.799,-L+4.85,top+.38),(.742,-L+4.85,top+1.51),
                 (.826,-L+2.77,top+1.51),(.626,-L+2.32,top+1.12),
                 (.561,-L+2.32,top-.26)]
            col='jacket'
        elif i==7:
            dia=.204
            pts=[(.21,-.145,top+.247),(x,-.973,top+.382),
                 (x,-1.87,top+.375),(x,-2.38,toe+.268),
                 (x,-3.523,toe-.254),(x,-L+6.071,toe-.254),
                 (x,-L+3.75,toe+.341),(.754,-L+3.49,toe+.341)]
            col='white'
        else:
            dia=.149
            pts=[(.266,-.024,top),(.788,-.79,top+.567),(.786,-2.21,top+.568),
                 (.779,-3.12,top+.238),(.723,-L+4.23,top+.237),
                 (.584,-L+3.09,top+.965),(.366,-L+2.456,top+.959),
                 (.318,-L+2.28,top-.179)]
            col='weave'
        g.pipe(pts,dia*.5,col,8,.254)
        # Saddles run along the level parts only, back onto the side chords.
        for a,b in zip(map(V,pts),map(V,pts[1:])):
            if abs(a.z-b.z)>.06 or (b-a).length<1.81:
                continue
            for j in range(1,math.ceil((a-b).length/2.05)+1):
                t=j/(math.ceil((a-b).length/2.05)+1)
                p=a.lerp(b,t)
                g.round(p-Y*.042,p+Y*.042,dia*.5+.025,'red' if j%2 else 'silver',8)
                q=V((face*w,p.y,top if p.z>=top else min(p.z,toe+.291)))
                if i==9:
                    q=V((-w,p.y,dz+.228))
                q.z=max(q.z,toe)
                g.beam(p,q,.079,'red')
        # One low side tray and lift mechanism, behind the mesh screens.
        if i!=9:
            end=-L+1.6
            shelf=(-1.05,-.79,-1.446,-.41,-.55)[i-4]
            p=V((.587,end+.16,shelf))
            g.brick(p,X*.336,Y*1.86,Z*.32,'primer' if i!=8 else 'iron')
            for k in range(3):
                g.brick(p+X*.18+Z*(k*.082-.078),X*.066,Y*1.59,Z*.044,
                        ('bolt','rubber','iron2')[k])
            for j in (-.554,.57):
                g.beam(p+Y*j+Z*.16,V((w,p.y+j,toe)),.116,'red')
            a=V((.26,-L+2.88,top+.164))
            b=V((.32,-L+1.08,top+(.628,.33,1.677,.845,.596)[i-4]))
            g.beam(a,b,.145,'dull',.201)
            g.beam((.313,b.y+.615,top-.012),b,.103,'edge')
            g.round(b-X*.237,b+X*.232,.124,'iron',10)
            g.round(b-X*.061,b+X*.092,.152,'bolt',10)
            g.beam((-.38,-L+2.81,top+.081),a,.147,'dull')
            if i in (4,6,7,8):
                # Round insulated service crossing up to the pullback saddle.
                g.pipe([a,b+Z*.18,b+Z*.172+Y*.832,
                        (.225,-L+2.816,top+.109)],.076,'iron2',8,.278)
        g.flush()


def fixed_cradles(job):
    # The tall white elbows are bolted to these fixed frames, outside
    # the westward arc. A termination box interrupts three of the repeats.
    for j,i in enumerate(ACTIVE):
        g=Parts(job,'Kingpin gallery %d'%i)
        x,y,z=job.rig('Arm',i).location-job.mast.location
        z+=WALK[i-1]
        for h in (z+1.134,z+2.01):
            a=V((x,-4.73,h))
            b=V((WIDTH,-4.73,h))
            g.beam(a,b,.111,'primer',.16)
            g.beam(b,(WIDTH,-WIDTH,h),.127,'red',.16)
            g.beam(a,(x,-WIDTH,h),.126,'primer',.15)
        g.beam((WIDTH,-4.73,z+1.128),(WIDTH,-4.73,z+2.093),.135,'red')
        g.beam((x,-4.73,z+1.137),(x,-4.73,z+2.075),.126,'primer')
        if i in (4,6,8):
            a=V((WIDTH+.106,-5.56,z+.41))
            g.box(a,(.642,.833,1.182),'green' if i==4 else 'iron')
            g.box(a+X*.349,(.073,.812,1.183),'iron2' if i==6 else 'zinc')
            g.box(a+Z*.644,(.789,.965,.118),'jacket')
            g.round(a-Z*.49,a-Z*1.44,.088,'weave',8)
            g.beam(a-Z*1.434,(WIDTH,-WIDTH,a.z-1.47),.113,'iron')
        # Lower stiffener back to the walkway. No new trunnion through the hinge.
        anchor=V((x+.77,y+1.069,z-.818))
        g.beam(anchor,(x+.77,-WIDTH,z-2.23),.148,'red',.186)
        g.beam((x+.77,-WIDTH,z-2.23),(WIDTH,-WIDTH,z-2.23),.157,'red',.197)
        g.beam((x+.77,-WIDTH,z-.82),(x+.77,-WIDTH,z-2.3),.217,'primer')
        g.flush()


def white_room(job):
    arm=job.rig('Arm',9)
    root=Parts(job,'White room hood',arm)
    L=arm['length']
    y=-L+1.46
    # Soft concertina seal and short projecting weather hood above the opening.
    root.box((-1.955,y,1.268),(.882,2.292,.138),'white')
    for j in (-1,1):
        a=V((-1.65,y+j*1.084,.884))
        root.beam(a,a-X*.691+Z*.347,.057,'zinc',.079)
        root.box((-2.121,a.y-.036,1.178),(.579,.063,.155),'jacket')
        root.box((-2.206,y+.968*j,.044),(.087,.099,2.073),'jacket')
    root.box((-1.237,y+.334,1.634),(.552,.826,.35),'jacket')
    root.box((-1.237,y+.334,1.834),(.602,.919,.067),'zinc')
    root.pipe([(-1.264,y+.234,1.717),(-1.888,y+.241,1.719),
               (-1.888,y+1.23,1.719),(-1.841,y+1.23,.272),(-1.568,y+1.23,.25)],.088,'white',8,.173)
    for i in (0,1):
        p=V((-.39-.36*i,y-.449,1.576))
        root.box(p,(.316,1.694,.203),'jacket')
        root.round(p-Y*.72,p-Y*1.59,.092,'iron2',8)
        root.box(p-Y*1.51,(.354,.231,.281),'white')
    root.flush()


def machinery(job):
    """Counterweight cover, end grille, skylight walk and traveling hoist."""
    g=Parts(job,'Slew house details',job.crane)
    z=base.CRANE-base.LUT_TOP
    p=V((11.637,.02,2.55))
    g.box(p,(.128,1.763,1.106),'dull')
    g.box(p+X*.062,(.064,1.646,.964),'iron')
    for j in range(8):
        q=p+X*.112+Z*(j*.114-.391)
        g.brick(q,X*.147+Z*.068,Y*1.65,Z*.049,'brass')
    g.box(p+Z*.63+X*.097,(.473,1.989,.14),'brass')
    for side in (-1,1):
        a=p+Y*(side*1.54)-Z*1.53-X*.074
        g.beam(a,a+Z*3.49,.081,'brass')
        for i in range(3):
            g.bolt(a+Z*(.537+1.22*i),X,.061,'bolt',False)
        g.box((8.64,side*2.822,.911),(5.374,.71,.151),'brass')
        for h in (1.328,1.906):
            g.beam((6.12,side*3.158,h),(11.22,side*3.158,h),.057,'brass')
        for j in range(5):
            a=V((6.118+1.27*j,side*3.158,.902))
            g.beam(a,a+Z*1.037,.058,'brass')
            g.beam(a,(a.x,side*2.02,.553),.124,'primer')
    # Thin lip protecting the curved roof seams, stays below 398'.
    for side in (-.914,.914):
        g.beam((1.81,side,z-.253),(11.45,side,z-.253),.052,'brass')
        for j in range(6):
            g.beam((1.904+j*1.895,side,z-.264),(1.904+j*1.895,side,z-.534),.053,'brass')
    g.box((5.324,-.07,z-.179),(2.072,1.265,.276),'brass')
    g.box((5.324,-.07,z-.072),(2.111,1.323,.104),'jacket')
    for j in (-1,1):
        y=j*.591
        g.box((-17.11,y,.557),(1.683,.553,.298),'dull')
        for x in (-17.69,-16.55):
            g.round((x,y-.215,.648),(x,y+.215,.648),.224,'iron',10)
        g.beam((-17.81,y,.582),(-16.41,y,.575),.222,'brass',.158)
        g.box((-17.11,j*.227,.267),(.91,.169,.352),'brass')
    g.box((-17.11,0,.422),(1.12,1.51,.153),'iron2')
    g.beam((-23.573,-1.904,.814),(-23.573,1.905,.814),.201,'red',.219)
    g.beam((-24.308,-1.904,.827),(-24.308,1.905,.827),.208,'red',.215)
    g.flush()


def line_response(line,i,j,sag,span):
    """A light bight rotates around its two glands. Integrate tangential
    drag and gravity through the short outward gust and inward entrainment.
    Pressure is an estimate, bounded by the support wall, with travel time
    from the throat. Start on the same clock before the transient in all shots.
    """
    arm=max(.18,sag*span*.79)
    def gate(t,start,duration):
        f=min(1.,max(0.,(t-start)/duration))
        return f*f*(3-2*f)
    onset=base.PUFF+(.08,.066,.061,.077)[i]
    # Outer aprons see more of the gust than the inner glands. The
    # slimmer lead follows a different arc but all four pairs stay clear.
    k=(.027 if j else .021)*(1.,.92,1.41,1.08)[i]
    wind=base.WIND[1]*.65
    angle=math.atan(k*wind**2/9.81)
    line.rotation_euler.x=angle
    if base.T(base.N+1)<onset:
        return
    speed=0.
    t=onset
    for frame,target in base.samples():
        while t<target-1.e-7:
            dt=min(1/240.,target-t)
            t+=dt
            out=gate(t,onset,.32)*(1-gate(t,base.DRAW-.237,.384))
            back=gate(t,base.DRAW-.089,.277)
            air=wind+(8.14 if i==2 else 7.56)*out-4.23*back-speed*arm
            torque=k*air*abs(air)*cos(angle)-9.81*sin(angle)
            speed+=dt*(torque/arm-1.55*speed)
            angle+=dt*speed
        line.rotation_euler.x=angle
        line.keyframe_insert('rotation_euler',index=0,frame=frame)
    for fc in craft.curves(line):
        for p in fc.keyframe_points:
            p.interpolation='LINEAR'


def plant_feeds(job):
    g=Parts(job,'Bypass feeders')
    for i,(x,y,h,dx,dy,q) in enumerate(LANDINGS):
        x+=(-.24,.22,.07)[i]
        y+=.24
        z=h+(1.16,1.27,1.39)[i]
        baseplate=V((x-.67,y,LEVEL[1] if i==2 else 0.))
        cap=V((x-.67,y,h-.212))
        g.round(baseplate,cap,.115,'iron2',12)
        for v in (baseplate,cap-Z*.149):
            g.round(v,v+Z*.158,.183,'seat',10)
            g.round(v+Z*.034,v+Z*.074,.189,'bolt',10)
        g.box(baseplate+Z*.038,(.533,.511,.076),'iron')
        start=V((x+.69,q+.38,z+.84))
        if i<2:
            end=V(((-7.624,7.941)[i],-3.86,6.317))
            g.pipe([start,start+Y*.209,V((end.x,-3.658,end.z)),end],.103,'iron2',10,.12)
        else:
            end=V((8.59,-1.19,z+.84))
            g.pipe([start,(start.x,end.y,end.z),end],.109,'iron2',10,.23)
        g.round(start-Y*.075,start+Y*.084,.159,'iron',10)
        g.round(end-Y*.075,end+Y*.088,.163,'bolt',10)
        for j in range(2):
            a=baseplate+Z*(1.12+j*2.05)
            g.round(a-Z*.035,a+Z*.036,.159,'iron',10)
            g.beam(a,(a.x,q,a.z),.078,'iron2',.071)
            g.beam((a.x,q,a.z),(a.x,q,a.z+.349),.096,'iron2')
        g.beam((baseplate.x,q,baseplate.z),(baseplate.x,q,h-.191),.124,'iron',.139)
    g.flush()


def control_runs(job):
    """Two parallel open trays in shadow under the landings."""
    g=Parts(job,'Wireway hangers')
    for i,h in enumerate(LEVEL[1:3]):
        x,d=span(h)
        y=-d+.48
        p=V((0,y,h-.514))
        for j in range(3):
            a=p+Y*(.092*j-.087)
            g.round(a-X*(x-.11),a+X*(x-.11),.045,'weave' if j else 'iron',8)
        for sign in (-1,1):
            a=p+Y*(sign*.173)
            g.beam(a-X*(x-.11),a+X*(x-.11),.051,'iron',.142)
        for j in range(-6,7):
            a=p+X*(x*.149*j)
            g.beam(a-Y*.197-Z*.092,a+Y*.197-Z*.092,.067,'iron',.079)
            for k in (-1,1):
                b=a+Y*.182*k
                g.beam(b-Z*.125,b+Z*.394,.056,'iron')
                g.box(b+Z*.308,(.158,.147,.163),'seat')
    g.flush()


def deck_rail(job):
    """The 30 ft guard has long spans between existing stanchions.
    Tie them to the floor beam, add toe plates and apron-side repairs."""
    for k in (1,2):
        g=Parts(job,'Curb and post irons %d'%k)
        h=LEVEL[k]
        w,d=span(h)
        for edge,u,r in ((V((0,-d,h)),X,w),(V((w,0,h)),Y,d)):
            outer=u.cross(Z)
            # A folded kick strip on the outboard edge with a slight return.
            for i in range(8):
                length=r*.25
                a=edge+u*(length*(i-4))
                x0=a+.033*u-outer*.102
                x1=a+(length-.034)*u-outer*.102
                mat='primer' if (i+k)%5 else 'edge'
                g.beam(x0+Z*.057,x1+Z*.057,.033,mat,.14)
                g.beam(x0+Z*.126,x1+Z*.126,.066,'red',.026)
                if k==1 and u==X:
                    # Existing posts are 3.5 m apart at this level.
                    step=a+u*(length*.5)
                    g.round(step,step+Z*1.069,.023,'iron2' if i==3 else 'dull',6)
                    g.box(step+Z*.074,(.083,.072,.169),'primer')
                if i in (0,4):
                    continue
                shoe=a+outer*.028
                g.brick(shoe+Z*.032,u*.211,outer*.149,Z*.088,'iron2' if k==1 else 'dull')
                g.round(a+Z*.018,a+Z*.207,.052,'primer',8)
                for z in (.565,1.07):
                    g.round(a-u*.063+Z*z,a+u*.063+Z*z,.037,'edge' if i!=3 else 'alloy',6)
                if i%3:
                    g.brick(shoe+Z*.084,u*.149,outer*.07,Z*.131,'edge')
                    g.bolt(shoe+Z*.107+outer*.039,outer,.033,'bolt',False)
                # Bond strap down to the beam. No dangling open end.
                if u==X and i in (2,6):
                    o=shoe+Z*.113
                    g.pipe([o,o+outer*.274,o+outer*.219-Z*.62,
                            o+outer*.107-Z*.62],.019,'weave',6,.166)
            # Field repairs on high-touch zones, including short exposed zinc.
            for j,x in enumerate((-.69,-.21,.31,.68)):
                a=edge+u*(x*r)+Z*1.071
                g.round(a,a+u*(.081+.055*j),.031,'edge' if j!=2 else 'bolt',8)
                if x>.6:
                    g.round(a+u*.235,a+u*.504,.033,'iron2',8)
        g.flush()


def gallery_clips(job):
    """Band the shadowed pipes individually. Some headers have been
    re-lagged up to the clamp and others still have a bare neck."""
    g=Parts(job,'South gallery saddles')
    for i,z in enumerate((2.31,6.47,11.59,15.02)):
        x0= -5.99 if i<3 else -3.67
        g.beam((x0,-5.295,z),(6.1,-5.295,z),.153,
               'primer' if i else 'iron',.177)
        g.beam((x0,-5.316,z+.101),(6.125,-5.316,z+.101),.219,'iron2',.036)
        for sign in (-1,1):
            g.beam((sign*6.102,-6.1,z),(sign*6.102,-4.22,z),.172,'primer',.214)
            if i==3 and sign<0:
                g.beam((x0,-5.295,z),(-6.105,-5.295,z),.105,'primer',.156)
            for j in range(11):
                x=sign*(.36+.435*j)
                y=-4.96 if j%2 else -4.31
                if x<x0 or (j%2==0 and j!=8):
                    continue
                rad=(.32,.173,.19,.436,.138)[j%5]/2
                a=V((x,y,z))
                g.round(a-Z*.082,a+Z*.069,rad+.033,'edge' if j==3 else 'iron2',8)
                g.beam(a,(x,-5.23,z),.078,'bolt',.114)
                if (i+j)%3!=1:
                    v=.43+job.random.uniform(.14,1.14)
                    q=a+Z*v
                    g.round(q-Z*.098,q+Z*.019,rad+.042,'bolt' if j%4 else 'iron',10)
                    g.round(q+Z*.023,q+Z*.073,rad+.049,'iron2',10)
                    g.round(q-Z*.142,q-Z*.101,rad+.031,'oil',8)
    g.flush()


def tray_fascia(job):
    """Nose channels, clamps, cable bends and termination covers on the east
    chase. Use the existing positions of the two-stage fan of conduits."""
    for k,xx in enumerate((10.51,8.02)):
        g=Parts(job,'East riser ties %d'%k)
        x=xx+1.63
        z=LEVEL[k]
        for j,y in enumerate((-2.576,-.298,.302,2.54)):
            p=V((x,y,z+.368))
            w=V((x,y,z+7.59-.192*j))
            g.beam(p,w,.104,'primer',.099)
            g.beam(p+X*.049,w+X*.049,.162,'red' if j in (1,2) else 'iron2',.033)
            # Return the end support to the cap beam above the elbows.
            g.beam(w,(x-.169,y,LEVEL[k+1]-.279),.083,'iron',.104)
            for h in (2.15,4.45,6.65):
                t=V((x+.073,y,z+h))
                g.box(t,(.043,.192,.236),'dull')
                g.bolt(t+X*.021,X,.047,'bolt',False)
            if j==3 and k==0:
                g.beam(w,w-Y*1.21,.077,'primer')
        for sign in (-1,1):
            for i in range(6):
                y=sign*(.43+.38*i)
                a=V((xx+i*.285,y,z))
                if sign==1 and i in (1,4):
                    continue
                for h in (2.236,4.554,6.751):
                    b=a+Z*h
                    g.beam(b,(x,y,z+h-.073),.061,'iron',.074)
                    g.round(b-Z*.022,b+Z*.016,.187,'bolt',10)
                    g.round(b+Z*.076,b+Z*.094,.191,'iron',10)
            a=V((x+.073,sign*(.94 if k else 1.67),z+(3.62 if sign==1 else 5.331)))
            termination_box(g,k,sign,a)
            for j in (-1,1):
                p=a+Y*(j*.179)-Z*.452
                g.round(p,p-Z*.129,.062,'bolt',8)
                g.pipe([p,p-Z*.449,p-Z*.73-X*.256,(x-.87,p.y,p.z-.728)],.032,'weave',6,.196)
            for j in (-1,1):
                p=a+Y*(j*.218)
                h=4.45 if sign==1 else 6.65
                g.beam(p-X*.095,(x,p.y,z+h),.072,'iron',.063)
        g.flush()


def outboard_fittings(job):
    """Pressure tappings and thermocouple wiring down the outboard run."""
    g=Parts(job,'East bank instruments')
    u=(east_feed(1)-east_feed(0)).normalized()
    across=Y.cross(u).normalized()
    for i,z in enumerate((2.539,7.349,13.684,17.662)):
        j=(2,0,0,2)[i]
        p=east_feed(z,j)
        side=1 if j==2 else -1
        normal=(across*.43+Y*side*.91).normalized()
        g.round(p-.113*u,p+.109*u,.183,'iron2' if j else 'bolt',12)
        a=p+normal*.136
        g.round(a,a+normal*.134,.087,'iron',10)
        g.round(a+normal*.136,a+normal*.217,.069,'valve',6)
        g.round(a+normal*.211,a+normal*.291,.059,'zinc',8)
        end=a+normal*.28
        toe=p+Y*side*.224-X*.192
        g.pipe([end,end+normal*.14,end+normal*.11-u*.31,
                toe+normal*.036-u*.681,toe-u*.924],.024,'weave',6,.172)
        g.box(toe-u*.933,(.186,.172,.27),'iron2')
        g.beam(toe-u*.933,toe-u*.944-X*.139,.081,'bolt')
    # A single thinner conduit runs up against the channel. Old zinc clips.
    p=east_feed(.73)+Y*.936+X*.139
    q=east_feed(18.414)+Y*.936+X*.139
    g.pipe([p-X*.373,p,q,q-X*.427],.038,'weave',8,.107)
    for h in CLIPS:
        a=east_feed(h)+Y*.936+X*.139
        g.round(a-u*.033,a+u*.037,.057,'zinc',8)
    g.flush()


def dial(g,p,normal,r,hand):
    """Hooded Bourdon gauge with a bronze crimp."""
    side=Z.cross(normal).normalized()
    g.round(p-normal*.149,p,r,'seat',16)
    g.round(p-normal*.018,p+normal*.043,r+.012,'bolt',16)
    g.round(p+normal*.041,p+normal*.052,r*.854,'black',16)
    g.round(p+normal*.051,p+normal*.055,r*.7,'jacket',16)
    hub=p+normal*.056
    g.beam(hub,hub+(side*cos(hand)+Z*sin(hand))*(.593*r),.014,'seat')
    g.round(hub-normal*.008,hub+normal*.014,r*.119,'iron',6)
    for k in range(5):
        a=pi*(k*.335-.175)
        n=side*cos(a)+Z*sin(a)
        g.brick(hub+n*(r*.576),n*(r*.162),n.cross(normal)*.008,
                normal*.006,'iron' if k else 'dull')


def bench(job):
    """Manifold by the south valve aisle, just inside the toe plate.
    Louvered pedestal, contrasting wheels and different line valves."""
    g=Parts(job,'South header and gauge box')
    z=LEVEL[1]
    y=-span(z)[1]+1.267
    x=3.97
    a=V((x,y,z))
    g.box(a+Z*.102,(2.18,.641,.193),'iron')
    g.box(a+Z*.471,(1.971,.453,.729),'green')
    for j in range(7):
        g.brick(a-Y*.238+Z*(.249+j*.084),X*1.571,Y*.079+Z*.031,Z*.024,'iron')
    g.box(a+Z*.845,(2.045,.57,.086),'iron2')
    g.round(a-X*1.108+Z*1.036,a+X*.996+Z*1.036,.122,'iron2',12)
    for i in range(3):
        p=a+X*(-.682+.602*i)+Z*1.034
        g.round(p-Z*.232,p+Z*.116,.145,'valve',10)
        for j in (-1,1):
            q=p+X*(j*.199)
            g.round(q-X*.027,q+X*.042,.161,'bolt',10)
        g.round(p,p+Z*.359,.061,'valve',10)
        g.round(p+Z*.204,p+Z*.245,.127,'iron',10)
        g.round(p+Z*.27,p+Z*.536,.031,'silver',8)
        q=p+Z*.499
        t=[q+.181*(cos(j*tau/12)*X+sin(j*tau/12)*Y) for j in range(13)]
        g.pipe(t,.023,'dull' if i else 'bolt',6,cap=False)
        for j in (0,4,8):
            g.beam(q,t[j],.032,'edge')
        v=p+Y*.128
        g.pipe([p,v+Y*.16,v+Y*.223+Z*(.519+.077*i),v+Y*.814+Z*(.519+.077*i),
                (x-.682+.602*i,-4.92,z+1.55+.077*i)],.067,'zinc',8,.127)
    # Gauge board facing southeast, striped underside from rain runoff.
    u=(X+Y*.65).normalized()
    face=u.cross(Z)
    p=a+X*.839+Z*1.904
    g.round(p-Z*1.089,p+Z*.153,.067,'bolt',10)
    g.brick(p,u*.689,face*.265,Z*.629,'iron2')
    g.brick(p+face*.127,u*.642,face*.063,Z*.59,'iron')
    for j in (-1,1):
        dial(g,p+u*(j*.149)+Z*.061+face*.241,face,.112,1.66+j*.782)
    g.brick(p+Z*.339+face*.066,u*.761,face*.541-Z*.062,Z*.061,'zinc')
    g.pipe([p-Z*.258,p-Z*.62,p-Z*.73+face*.241,a+X*.96+Z*1.034],.033,'rubber',6,.11)
    g.flush()


def termination_box(g,k,sign,a):
    if k==1 and sign==1:
        # Instrument bank with weather lid, two hinge barrels and latch bar.
        g.box(a,(.415,.835,.93),'green')
        g.box(a+X*.21,(.082,.89,.972),'oil')
        g.box(a+X*.253,(.075,.861,.927),'iron2')
        g.brick(a+Z*.527+X*.027,Y*1.043,X*.709-Z*.059,Z*.062,'bolt')
        for v in (-1,1):
            b=a+Z*(v*.283)+Y*.426+X*.244
            g.round(b-Z*.076,b+Z*.076,.047,'zinc',8)
            g.box(a+Z*(.309*v)+X*.331-Y*.329,(.095,.093,.174),'bolt')
        g.box(a+X*.314-Z*.24,(.074,.341,.173),'seat')
        g.box(a+X*.353-Z*.228,(.063,.231,.101),'iron2')
        dial(g,a+X*.363+Z*.126,X,.169,1.957)
    else:
        g.box(a,(.33,.708,.973),'green' if k else 'iron2')
        g.box(a+X*.178,(.074,.789,1.018),'iron2' if k else 'iron')
        g.box(a+Z*.514,(.529,.877,.078),'bolt')
        for j in range(5):
            g.brick(a+X*.227+Z*(-.19+.074*j),X*.097-Z*.034,Y*.486,Z*.031,'seat')
        for t in (-1,1):
            b=a+X*.212+Z*(.37*t)
            for d in (-1,1):
                g.bolt(b+Y*(.311*d),X,.032,'bolt',False)
            if t>0:
                g.box(b,(.044,.248,.089),'bolt')


def upper_gallery(job):
    """Small irregularities on the far profile. Dark trays under the first
    riser bend, pale loop above. Filmed at 11 pixels per metre."""
    g=Parts(job,'North riser and expansion bends')
    # Expansion offsets follow the north uprights, interrupted at the galleries.
    for i in range(2):
        x=5.287-.373*i
        y=6.667+.075*i
        lo=LEVEL[4]+.73+.321*i
        hi=LEVEL[16]-.975-.46*i
        pts=[(x,5.918,lo),(x,y,lo)]
        for k in ((6,11,14) if i==0 else (8,14)):
            h=LEVEL[k]+1.502+i*2.073
            d=(.991,.719)[i]
            pts+= [(x,y,h),(x,y+d,h),(x,y+d,h+1.66),(x,y,h+1.66)]
        pts.extend(((x,y,hi),(x,5.982,hi)))
        g.pipe(pts,.109 if not i else .072,'iron2' if i else 'zinc',8,.314)
        for h in LEVEL[5:16]:
            p=V((x,y,h-.331))
            g.round(p-Z*.102,p+Z*.034,.161 if not i else .127,'primer',8)
    for h in LEVEL[5:16]:
        p=V((5.897,6.987,h-.436))
        g.beam(p,p-X*1.23,.148,'red',.143)
        for j in (0,1.205):
            q=p-X*j
            g.beam(q,q-Y*.939,.126,'primer',.136)
            g.beam(q,q-Y*.937+Z*.34,.106,'red',.109)
    # Two different inspection landings with small closed instrument covers.
    for k,ex in ((9,1.524),(16,1.102)):
        z=LEVEL[k]
        y=5.256
        g.box((6.079+ex*.5,y,z-.161),(ex,1.716,.277),'primer')
        for side in (-1,1):
            p=V((6.063,y+.821*side,z))
            q=p+X*(ex-.048)
            g.beam(p-Z*1.416,q-Z*.268,.156,'red',.174)
            g.beam(q-Z*.048,q+Z*1.107,.069,'red')
            for dz in (.593,1.071):
                g.beam(p+Z*dz,q+Z*dz,.052,'red')
                if side<0:
                    g.beam(q+Z*dz,q+Y*1.642+Z*dz,.05,'red')
        p=V((6.063+ex*.48,y,z))
        g.box(p+Z*.551,(.537,.432,1.193),'iron')
        g.box(p+Z*1.163,(.61,.518,.063),'zinc')
    g.flush()


def crane_access(job):
    # Open stair to the walkway below the slew bearing. The outer rails read
    # through the two highest apertures. It starts at the 360 ft landing.
    g=Parts(job,'Slew bearing access')
    z0=LEVEL[-2]
    z1=LEVEL[-1]-2.523
    a=V((4.311,-4.58,z0))
    b=V((4.311,1.61,z1))
    c=V((4.311,2.74,z1))
    g.box(c-Z*.083,(1.527,2.327,.169),'primer')
    for side in (-1,1):
        v=X*.673*side
        g.beam(a+v,b+v,.106,'primer',.168)
        g.beam(b+v-Z*.089,b+v-Z*.089+Y*2.33,.108,'red',.178)
        for off in (.102,2.069):
            g.beam(b+v+Y*off,b+v+Y*off+Z*2.424,.119,'primer')
        for height in (.525,.953):
            g.beam(a+v+Z*height,b+v+Z*height,.049,'bolt')
            g.beam(b+v+Z*height,c+v+Y*.966+Z*height,.05,'red')
        for j in range(5):
            p=a.lerp(b,j*.25)+v
            g.beam(p,p+Z*.966,.064,'red')
    for i in range(25):
        p=a.lerp(b,(i+.74)/25)
        g.box(p,(1.331,.249,.069),'bolt')
    g.flush()


def rolled_lips(ob,indices,radius=.009):
    """Roll only visible long members. Keep the small fittings sharp."""
    if not indices:
        return
    group=ob.vertex_groups.new(name='TOWER_Rolled edges')
    group.add(indices,1.,'REPLACE')
    m=ob.modifiers.new('TOWER_Worn arris','BEVEL')
    m.width=radius
    m.segments=1
    m.limit_method='VGROUP'
    m.vertex_group=group.name
    m.harden_normals=True


def bevel_columns(job):
    for slot in ('Iron','Lead oxide','Mill primer'):
        ob=bpy.data.objects[job.prefix+'Headframe.'+slot]
        mesh=ob.data
        faces=mesh.polygons
        ix=[]
        i=0
        while i<len(faces):
            n=len(faces[i].vertices)
            if n==4:
                a,b=faces[i].center,faces[i+1].center
                c=(a+b)*.5
                if (c.z<19 and (c.y<-5.83 or c.x>8.69) and c.x>-9
                    and faces[i].area>.035 and (b-a).length>1.89):
                    ix.extend(faces[i].vertices)
                    ix.extend(faces[i+1].vertices)
            i+=2+n
        rolled_lips(ob,ix,.012)


def bracket_faces(job):
    """Rivet rows and cleats on the built-up east leg. Work in the
    section's axes. The centre web is set in from the splice angles."""
    g=Parts(job,'Field angles and bolting')
    p=V((s.LUT_FEET[0],-s.LUT_FEET[1],0))
    d=(V((WIDTH,-WIDTH,RAKE))-p).normalized()
    u=d.cross(Z).normalized()
    v=u.cross(d)
    for i in (1,2):
        h=LEVEL[i]
        q=p+d*(h/d.z)
        # The actual web behind the cleats is a little more raked.
        v2=u.cross((d*((h-LEVEL[i-1])/d.z)-Z*.56).normalized())
        origin=q-Z*.28
        def web(k):
            t=q-d*k
            return t+v*max(.297,(.288+(origin-t).dot(v2))/v.dot(v2))
        coat='lead' if i==2 else 'slag'
        metal='dull' if i==2 else 'iron2'
        for j,dz in enumerate((1.19,2.52,5.18,6.92)):
            # A welded L below the horizontal plate. Pick up a little
            # light on the free edge and set each head into a washer.
            a=web(dz+.094)-u*.148
            g.brick(a,u*.348,d*.146,v*.029,coat)
            g.brick(a+d*.063+v*.047,u*.349,d*.024,v*.136,metal)
            for t in (-.104,.103):
                g.bolt(a+u*t+v*.015,v,.036,'bolt' if j==2 and t<0 else metal,False)
            if j in (1,2):
                z=web(dz+.218)-u*.326
                g.brick(z,d*.364,u*.068,v*.109,coat)
                g.bolt(z-d*.119+v*.046,v,.028,'iron2',False)
        # Short repair doubler near the lower end of each rolled section.
        t=(6.075,7.871)[i-1]
        a=web(t)-u*.133
        length=(.443,.558)[i-1]
        g.brick(a,d*length,u*.338,v*.027,'ash' if i==1 else 'lead')
        for k in (-1,1):
            for j in (-1,1):
                w=a+d*(length*.5-.079)*k+u*.098*j
                g.bolt(w+v*.013,v,.034,'iron2' if i==1 else 'dull',False)
        # Short welded pads linking the exposed back edge to its flange.
        for j in range(3):
            z=web(t+.77+j*.18)-u*.29
            g.brick(z,d*.118,u*.041,v*.035,'dull' if i==2 else 'iron')
    g.flush()


def hose_station(job):
    """An idle wash hose on a bracket just inside the 30 foot rail.
    Curled black rubber behind a chipped rim, and a clipped brass nozzle.
    The reel, hinge clearances and cabinet are inferred fittings."""
    g=Parts(job,'Wash hose and isolator')
    z=LEVEL[1]
    p=V((7.76,-7.246,z))
    n=(X*.72-Y*.693).normalized()
    u=Z.cross(n).normalized()
    center=p+Z*1.226
    g.brick(p+Z*.068,u*1.075,n*.794,Z*.126,'slag')
    g.brick(p+Z*.126,u*1.12,n*.803,Z*.026,'iron2')
    for i in (-1,1):
        a=p+n*.269*i
        for j in (-1,1):
            top=center+n*.27*i
            low=a+u*(.429*j)+Z*.13
            g.beam(low,top,.069,'lead',.087)
            g.bolt(low,Z,.047,'bolt',False)
        g.brick(top-Z*.049,u*.274,n*.094,Z*.257,'iron')
    for j in range(6):
        a=center+n*(-.17+j*.067)
        g.round(a-n*.036,a+n*.034,.44-.01*abs(j-2),'rubber' if j%3 else 'seat',24)
    for i in (-1,1):
        a=center+n*.21*i
        g.round(a-n*.013,a+n*.016,.478,'iron' if i==1 else 'dull',28)
        rim=[a+.483*(Z*cos(j*pi/16)+u*sin(j*pi/16)) for j in range(33)]
        g.pipe(rim,.037,'rose' if i==1 else 'dull',6,cap=False)
        if i<0:continue
        for k in range(5):
            angle=tau*k/5+.33
            v=Z*cos(angle)+u*sin(angle)
            g.beam(a+n*.032,a+n*.029+v*.477,.057,'red',.042,axis=n)
            g.bolt(a+n*.053+v*.395,n,.027,'bolt',False)
        g.round(a,a+n*.148,.134,'lead',12)
        g.round(a+n*.103,a+n*.157,.076,'bolt',8)
        g.round(a+n*.143,a+n*.181,.048,'oil',6)
    # Stub and isolation cock rising through the floor at the inboard end.
    q=p-u*.648
    g.round(q-Z*.02,q+Z*.755,.076,'raked',10)
    g.round(q,q+Z*.171,.149,'ash',10)
    g.round(q+Z*.703,q+Z*.882,.117,'valve',10)
    g.pipe([q+Z*.868,q+Z*1.19,q+Z*1.19-n*.42,center-n*.42,center-n*.205],
           .053,'bolt',8,.116)
    g.round(q+Z*.77,q+Z*.77+n*.203,.043,'iron',8)
    a=q+Z*.77+n*.188
    g.beam(a-u*.057,a+u*.136+Z*.122,.057,'rose')
    # Run off the tangent to a fixed nozzle. No unsecured tails.
    a=center+Z*.102+u*.416+n*.037
    b=p+u*.57+n*.069+Z*.789
    g.pipe([a,a+u*.057-Z*.374,b-u*.132-Z*.279,
            p+u*.547+n*.106+Z*.281,b-Z*.221,b+Z*.08],
           .036,'weave',8,.137)
    g.round(b-Z*.012,b+Z*.178,.067,'bolt',10)
    g.round(b+Z*.16,b+Z*.53,.063,'ash',10,.049)
    g.round(b+Z*.43,b+Z*.57,.053,'bolt',8,.071)
    for h in (.01,.38):
        q=b+Z*h
        g.round(q-Z*.026,q+Z*.03,.087,'dull',8)
        g.beam(q-n*.034,q-n*.33,.051,'iron')
    g.beam(b-n*.317-Z*.69,b-n*.317+Z*.423,.093,'iron2')
    # Bolted switchbox on the protected side, separated from the valve bench.
    a=V((9.157,-7.21,z))
    g.box(a+Z*.011,(.689,.514,.125),'iron')
    for j in (-1,1):
        g.beam(a+X*.219*j,a+X*.219*j+Z*1.04,.096,'iron2')
    a+=Z*1.253
    g.box(a,(.668,.442,.861),'green')
    g.box(a+X*.339,(.046,.474,.898),'seat')
    g.box(a+X*.368,(.062,.462,.853),'raked')
    for j in (-1,1):
        q=a+X*.399+Y*.203+Z*j*.297
        g.round(q-Z*.071,q+Z*.072,.036,'bolt',8)
    for j in range(4):
        g.brick(a+X*.408+Z*(-.298+j*.058),X*.051-Z*.013,Y*.302,Z*.029,'slag')
    g.brick(a+Z*.49,X*.981-Z*.07,Y*.624,Z*.063,'raked')
    g.box(a+Z*.146+X*.41,(.035,.216,.187),'slag')
    g.round(a+X*.411+Z*.139,a+X*.482+Z*.139,.072,'oil',8)
    g.beam(a+X*.491+Z*.138,a+X*.491+Y*.072-Z*.022,.051,'bolt')
    for j in (-1,1):
        o=a+Y*.126*j-Z*.43
        g.round(o,o-Z*.137,.066,'bolt',8)
        g.pipe([o-Z*.111,o-Z*.47,o+Y*.264-Z*.695,o+Y*.257-Z*1.27],
               .032 if j<0 else .024,'rubber',6,.157)
    g.flush()


def chase_sleeves(job):
    """Unequal lengths of weathered tape and narrow spring straps on
    the visible headers. Keep most of the service core in silhouette."""
    g=Parts(job,'Riser jacket splices')
    for i,(j,h,length,mat) in enumerate((
            (8,13.04,1.52,'ash'),(5,16.21,.658,'jacket'),
            (3,14.35,1.02,'paper'),(6,10.64,.53,'raked'),
            (7,12.29,.83,'iron2'),(9,16.45,.892,'lead'))):
        r=(.32,.173,.19,.436,.138)[j%5]/2
        a=V((.36+.435*j,-4.96 if j%2 else -4.31,h))
        g.round(a,a+Z*length,r+.018,mat,12)
        for off in (.033,length-.068):
            p=a+Z*off
            g.round(p,p+Z*.047,r+.029,'bolt' if i!=1 else 'dull',10)
            g.box(p+X*(r+.018),(.054,.077,.083),'oil')
    # The three large pipes use independent seam spacing. Little flags
    # where the clamping band was sheared back alongside the insulation.
    u=(east_feed(1)-east_feed(0)).normalized()
    v=Y.cross(u).normalized()
    for i,(j,h,w,lag) in enumerate((
            (2,5.74,.69,'slag'),(1,7.71,.343,'ash'),(1,9.786,.53,'iron2'),
            (2,11.28,1.67,'raked'),(1,14.12,.876,'lead'),(2,15.46,.433,'paper'))):
        p=east_feed(h,j)
        r=(.164,.116,.142)[j]
        g.round(p,p+u*w,r+.008,lag,12)
        out=(v-Y*(.26+.247*(i%3))).normalized()
        a=p+out*(r+.011)
        g.brick(a+u*w*.5,u*w,u.cross(out)*.044,out*.023,'ash' if i!=3 else 'bolt')
        for off in (.03,w-.071):
            a=p+u*off
            g.round(a,a+u*.036,r+.027,'bolt' if i%2 else 'iron',10)
            g.brick(a+out*(r+.023),u*.055,u.cross(out)*.084,out*.04,'iron2')
    g.flush()


def bridge_looms(job):
    """Additional service runs on the five connected arms and the parked
    S-IC pair. Stop on the truss, clear of the withdrawing crosshead."""
    for i in (1,2,4,5,6,7,8):
        arm=job.rig('Arm',i)
        g=Parts(job,'Walkway fittings %d'%i,arm)
        dz=WALK[i-1]
        L=arm['length']
        h=dz+.82
        sill=dz-1.012
        # Real gate profiles vary widely. The service module has a raised
        # cage and dark folded umbilicals. Nothing extra on the heat shield.
        if i in (6,7,8):
            height={6:.619,7:.81,8:1.14}[i]
            gate='brass' if i!=7 else 'ash'
            for side in (-1,1):
                a=V((.91*side,-L+1.206,h))
                b=a+Y*(1.016 if i==8 else .817)
                g.beam(a,a+Z*height,.09,gate)
                g.beam(a+Z*height,b+Z*(height-.168),.084,gate)
                g.beam(b,b+Z*(height-.158),.077,gate)
                g.beam(a+Z*.269,b+Z*(height-.19),.065,'lead')
                if i==8:
                    g.beam(b+Z*(height-.183),b+Y*1.117,.117,'lead')
                    g.beam(b+Z*(height-.174),b+Y*.389+Z*.058,.093,'red')
            g.beam((-.91,a.y,h+height),(.91,a.y,h+height),.107,gate)
        if i in (1,2,5,6,8):
            # S-IC oxygen fill has a heavy insulated feed while pneumatic
            # work has narrower and darker lines. Hydrogen expands around
            # a dogleg below the walkway on the S-II forward bridge.
            x,r,skin={1:(1.239,.142,'jacket'),2:(1.162,.088,'ash'),
                      5:(1.176,.091,'white'),6:(1.194,.119,'paper'),
                      8:(1.152,.069,'zinc')}[i]
            # The parked first two are seen mostly from their south side.
            if i in (1,2):x=-x
            off={1:-.143,2:.213,5:-.318,6:-.217,8:.125}[i]
            z=sill+off
            start={1:2.33,2:1.26,5:3.14,6:1.34,8:2.11}[i]
            stop=L-{1:3.59,2:3.19,5:3.73,6:4.119,8:3.868}[i]
            a=V((x,-start,z))
            b=V((x,-stop,z))
            points=[(x*.77,-.23,h-.1),(x,-.617,h-.21),
                    (x,-start+.44,z+.316),a,b,(x,-stop-.513,z+.133),
                    (x*.79,-stop-.717,sill+.454)]
            g.pipe(points,r,skin,8,.218)
            for f in (.117,.44,.764,.943):
                t=a.lerp(b,f)
                g.round(t-Y*.045,t+Y*.046,r+.041,'red' if f!=.44 else 'ash',8)
                g.beam(t,(.928*(1 if x>0 else -1),t.y,sill),.091,'red')
        if i==2:
            # The air duct bulges over the pivot on the otherwise dry arm.
            g.pipe([(-.193,-.16,dz+1.41),(-.921,-.371,dz+1.736),
                    (-.87,-3.48,h+.477),(-.84,-4.18,h+.048)],.117,'raked',8,.201)
            g.box((-.611,-4.346,h+.19),(.606,1.076,.539),'green')
            g.box((-.621,-4.333,h+.466),(.644,1.156,.083),'paper')
        if i in (4,7):
            # Shielded cable tray rising to the transfer saddle.
            a=V((1.162,-L+3.2,h-.409))
            b=V((1.142,-L+5.46,h-.652))
            g.beam(a,b,.259,'slag',.318)
            for j in range(3):
                v=Z*(.099*j-.098)+X*.137
                g.beam(a+v,b+v,.056,'ash' if j else 'raked',.044)
            for p in (a,b):
                g.beam(p,(.93,p.y,sill+.765),.093,'lead')
        if i in (2,4,5,7,8):
            loc,span,sag,r,mat={2:(4.34,2.211,.186,.057,'iron2'),
                        4:(5.77,3.732,.242,.076,'ash'),
                        5:(2.327,2.729,.172,.056,'weave'),
                        7:(3.747,2.086,.314,.069,'jacket'),
                        8:(2.16,3.224,.126,.048,'weave')}[i]
            a=V((.49,-L+loc,sill-.377))
            b=a+Y*span
            for p in (a,b):
                g.beam(p+Z*.42,p+Z*.053,.151,'dull')
                g.round(p-Z*.029,p+Z*.159,r+.055,'raked',8)
                g.box(p+Z*.326,(.284,.283,.161),'iron')
            # A cable bight hangs clear beneath its own bridge. Angle is
            # integrated in the rotating frame. All end positions are fixed.
            cable=sim.hang('TOWER_Drain bight %d'%i,a,b,sag=sag,radius=r,
                           kink=.009,seed=SEED+173*i,material=job.paint[mat],
                           collection=job.collection)
            cable.parent=arm
            cable.data.bevel_resolution=1
            cable.data.use_fill_caps=False
            drain_response(cable,arm,i,span*sag,L-loc-span*.5)
        g.flush()


def drain_response(cable,arm,num,depth,radius):
    """Crosswind, then carrier acceleration felt at a hose support.
    A separate damped pendulum about each long axis. Integrate in real
    seconds and sample only the local shot. Motion on native curves."""
    wind=V(base.WIND)
    drag=.036 if num in (2,4,8) else .027
    fcurve=next(c for c in craft.curves(arm) if c.data_path=='rotation_euler' and c.array_index==2)
    heading=fcurve.evaluate(1.)
    cross=-wind.dot(V((cos(heading),sin(heading),0)))
    phi=math.atan(drag*cross*abs(cross)/9.81)
    rate=0.
    t=-3.48
    # No integration before gas arrives.
    cable.rotation_euler.x=phi
    if base.T(base.N+1)<t: return
    onset=-3.369+base.ARMS[num-1]/184.
    lengths=max(.28,depth*.82)
    def enter(t,d):
        u=max(0.,min(t/d,1.))
        return u*u*(3.-2.*u)
    for f,target in base.samples():
        while t<target-1.e-6:
            dt=min(target-t,.008)
            t+=dt
            flow=enter(t-onset,.41)*(1.-enter(t-onset-.759,.392))
            bias=cross-5.71*flow
            tangent=0.
            if t>base.THROW and num in ACTIVE:
                # Angular acceleration in a small window on the real keys.
                k=base.frame_at(t)
                v0,v1,v2=(fcurve.evaluate(k+j) for j in (-1.5,0.,1.5))
                tangent=radius*(v2-2*v1+v0)*(base.RATE/1.5)**2
            load=drag*bias*abs(bias)+tangent
            rate+=dt*((load*cos(phi)-9.81*sin(phi))/lengths-1.78*rate)
            phi+=dt*rate
        cable.rotation_euler.x=phi
        cable.keyframe_insert('rotation_euler',index=0,frame=f)
    for c in craft.curves(cable):
        for k in c.keyframe_points:k.interpolation='LINEAR'


def outlines(job):
    """Visible from the east, a few separated, shaded interruptions in
    the rim of the crane housing, the white room and the north return."""
    g=Parts(job,'Crane end covers',job.crane)
    # The motor grille has a drip hood and two stiff seams. Narrow door
    # in the south end of the rounded cap, opening onto a short landing.
    p=V((11.548,-1.65,2.033))
    g.box(p,(.092,1.181,2.134),'ash')
    g.box(p+X*.069,(.109,1.072,2.016),'brass')
    g.box(p+X*.141+Z*1.132,(.398,1.326,.077),'brass')
    g.box(p+X*.142+Z*.468,(.078,.676,.608),'dull')
    g.box(p+X*.192+Z*.468,(.056,.556,.498),'window')
    for z in (-.717,.818):
        g.box(p+X*.15-Y*.531+Z*z,(.167,.121,.257),'bolt')
    g.box(p+X*.184+Y*.415-Z*.158,(.116,.062,.412),'iron')
    for i in (-1,1):
        g.beam((11.56,i*2.415,.994),(11.56,i*2.415,3.32),.081,'brass')
        g.box((11.61,i*.955,1.683),(.082,.062,1.452),'brass')
    p=V((11.93,-1.678,.89))
    g.box(p,(.972,1.855,.126),'iron2')
    for dy in (-.84,.84):
        a=p+Y*dy+X*.411
        g.beam(a,a+Z*1.121,.073,'brass')
        g.beam(a,a-X*.813-Z*.492,.159,'lead')
    for z in (.639,1.132):
        g.beam(p+X*.426-Y*.863+Z*z,p+X*.426+Y*.863+Z*z,.058,'brass')
    # Gutter and a turned drain beside the machine-room louvres.
    g.beam((1.524,-2.711,2.25),(11.532,-2.711,2.21),.137,'brass',.107)
    g.pipe([(8.122,-2.717,2.251),(8.122,-2.824,2.212),
            (8.122,-2.824,1.538),(7.49,-2.837,1.355),(7.484,-2.821,.954)],
           .073,'ash',6,.133)
    g.flush()
    arm=job.rig('Arm',9)
    g=Parts(job,'White room vestibule',arm)
    L=arm['length']
    y=-L+1.46
    # Stowed folds of a weather apron on the shaded side of the jamb.
    # Stiffening laths stop at the sill and catch the sky at the creases.
    for k in range(4):
        x=-2.076+.102*(k%2)
        y0=y+.404+.103*k
        a=V((x,y0,.016))
        g.brick(a,Y*.106+X*(.127 if k%2==0 else -.127),X*.041,
                Z*(1.808-.027*k)+Y*.054,'paper' if k%2 else 'jacket')
    # Layered seal guards with a few reinforcing pads. The end is open
    # and shadowed, as seen from the near metric site.
    for side in (-1,1):
        g.box((-2.223,y+.865*side,.017),(.068,.086,1.743),'paper')
        for k in range(3):
            o=V((-2.226,y+side*.959,.714*k-.676))
            g.box(o,(.131,.194,.143),'ash' if side>0 else 'zinc')
        o=V((-2.13,y+side*1.126,-.904))
        g.beam(o,o+X*.569-Z*.31,.083,'ash',.129)
        g.box((-.89,y+side*.789,-.761),(1.442,.123,.233),'paper')
    g.box((-2.036,y,-1.087),(.712,1.973,.161),'zinc')
    g.box((-2.406,y,-1.092),(.081,1.977,.077),'slag')
    for i in range(3):
        a=V((-2.209,y,.755-i*.105))
        g.beam(a-Y*.826,a+Y*.827,.057,'paper' if i==0 else 'ash',.054)
    g.pipe([(-1.518,y+1.37,.52),(-1.89,y+1.37,.52),(-1.957,y+1.373,1.804),
            (-1.226,y+1.374,1.866),(-1.227,y+.217,1.86)],.064,'bolt',8,.15)
    g.box((-1.831,y-1.386,.271),(.499,.645,.921),'jacket')
    g.box((-2.12,y-1.386,.31),(.073,.511,.746),'paper')
    for i in range(4):
        g.box((-2.161,y-1.386,.118+i*.151),(.081,.461,.079),'iron2')
    g.flush()


def service_edges(job):
    """Staggered equipment in the east access recess. Keep the flights
    clear of the exterior vertical ladder and of the swinging arms."""
    for i,extent,span_y in ((6,1.47,2.71),(11,1.797,3.01),(15,1.219,2.12)):
        g=Parts(job,'Inspection rail %d'%i)
        z=LEVEL[i]
        o=V((6.063,-2.786,z))
        height=(1.659 if i==6 else 2.268 if i==11 else 1.137)
        a=o+Y*.112
        b=a+Y*(span_y-.224)
        w=extent-.079
        g.box(o+X*extent*.5+Y*span_y*.5-Z*.117,(extent,span_y,.218),'iron')
        g.beam(a+X*w-Z*.132,b+X*w-Z*.132,.194,'red',.317)
        g.beam(a+X*w+Z*.089,b+X*w+Z*.089,.073,'dull',.179)
        for j in (0,1):
            p=b if j else a
            g.beam(p-Z*.215,p+X*w-Z*.214,.122,'lead',.215)
            g.beam(p+X*w-Z*.266,p-Z*1.429,.143,'red')
            g.beam(p+X*w,p+X*w+Z*1.113,.088,'red')
            for dz in (.54,1.071):
                g.beam(p+Z*dz,p+X*w+Z*dz,.051,'red')
                if j:
                    g.beam(a+X*w+Z*dz,b+X*w+Z*dz,.061,'red')
        # Weather shields over equipment. The most exposed station has
        # an outboard pressure bottle and a short descent to the valve.
        p=o+X*.469+Y*(.583 if i!=11 else 1.53)
        g.box(p+Z*height*.5,(.783,.917,height),'green' if i!=15 else 'iron2')
        g.box(p+Z*height,(.891,1.005,.127),'paper')
        g.box(p+X*.399+Z*height*.498,(.099,.822,height*.838),'ash' if i!=11 else 'iron2')
        for t in (-.223,.077):
            q=p+Z*(height+.021)+Y*t
            g.pipe([q,q+Z*.354,q+Z*.411-X*.551,
                    q+Z*.446-X*.749,q-X*.703-Z*.122],.053,'ash',6,.109)
        if i==11:
            q=a+X*.931+Y*.36
            g.round(q,q+Z*1.634,.186,'dull',10)
            g.round(q+Z*1.607,q+Z*1.79,.182,'lead',10,.064)
            g.box(q+Z*1.84,(.17,.201,.185),'iron')
            for h in (.43,1.358):
                g.round(q+Z*h,q+Z*(h+.064),.211,'ash',10)
                g.beam(q+Z*h,p+Z*h,.056,'iron2')
            p1=o+X*(extent-.42)+Y*2.583-Z*2.369
            g.box(p1-Z*.056,(1.009,1.017,.122),'lead')
            for sgn in (-1,1):
                c=p1+Y*.364*sgn
                g.beam(c,c+Z*2.263,.088,'red')
                g.beam(c,c-X*1.473,.126,'primer',.176)
                g.beam(c,c+X*.431+Z*2.163,.079,'lead')
            for j in range(7):
                c=p1+(X*.431+Z*2.163)*((j+1)/8)
                g.beam(c-Y*.381,c+Y*.381,.062,'zinc')
        g.flush()
    # Short expansion joints and patchy lagging on the upright pipes.
    g=Parts(job,'Expansion returns and bundles')
    for i in (5,7,8,9,12,13,15):
        x=5.287
        y=6.667
        a=V((x,y,LEVEL[i]+.496))
        skin='jacket' if i in (5,13,16) else 'ash'
        collar=1.146 if i in (9,15) else .761
        g.round(a,a+Z*collar,.149,skin,8)
        for dz in (0.,collar-.143):
            g.round(a+Z*dz,a+Z*(dz+.159),.197,'iron2',8)
    for i,start,d,rise,radius,coat in (
            (5, .49,1.378,2.11,.083,'dull'),
            (8, .32,1.899,1.47,.096,'ash'),
            (12,.73,2.484,4.44,.137,'paper'),
            (13,1.42,1.178,1.92,.084,'lead')):
        z=LEVEL[i]
        p=V((5.287,6.667,z+start))
        # Expansion pipes return through swept elbows. Braced up to the
        # next floor on the tallest run, with a double sleeve at the bend.
        r=p+Y*d
        g.pipe([p-Y*.19,r-Y*.47,r+Z*.196,r+Z*(rise-.284),
                r-Y*.307+Z*rise,p+Z*rise,p+Z*rise-Y*.591],
               radius,coat,8,.193)
        for k,j in enumerate((0,rise)):
            q=p+Z*j
            reach=d*(.75 if k else .53)
            t=q+Y*reach
            g.beam(q-Y*.661-Z*.131,t-Z*.131,.085,'primer')
            g.beam(t-Z*.14,q-Y*.604+Z*(.636 if k else -.712),.096,'red')
            g.round(t-Y*.084,t+Y*.074,radius+.043,'iron2',8)
        if i==12:
            q=r+Z*.505
            g.round(q,q+Z*.648,.174,'ash',8)
            g.round(q+Z*.588,q+Z*.714,.207,'bolt',8)
            # Conduit and two half-round clamps share the elbow frames.
            a=r-X*.231-Y*.162
            g.pipe([p-X*.231-Z*.223,a-Z*.191,a+Z*(rise-.496),
                    p-X*.231+Z*(rise-.37)],.055,'iron2',6,.154)
            for u in (.984,3.461):
                g.beam(r+Z*u,a+Z*u,.072,'dull')
    g.flush()


def rail_touches(job):
    # The high rail is rubbed back near the gauges. Overlapping tubular
    # sleeves and a short isolation strap on the bottom two stairheads.
    g=Parts(job,'South rail sleeves')
    for i,(x,k) in enumerate(((3.11,1),(8.77,1),(-5.336,2))):
        z=LEVEL[k]
        y=-span(z)[1]
        p=V((x,y,z+1.069))
        q=p-X*(.292+.045*i)
        g.round(q,p+X*.419,.035,'ash' if i==1 else 'edge',8)
        for a,d,coat in ((q,.084,'lead'),(p,.171,'bolt'),(p+X*.336,.101,'red')):
            g.round(a,a+X*d,.04,coat,8)
        g.round(p-X*.099,p-X*.037,.045,'iron2',8)
        a=p-X*.129-Z*.44
        g.beam(a+Y*.076,a+Z*.438+Y*.038,.052,'iron2')
        g.beam(a+Y*.064,p-X*.128-Z*.51,.049,'bolt')
    # A closed junction, fed from under the outboard toe rail. The half
    # loop stays clipped to the post rather than dangling into the well.
    z=LEVEL[1]
    p=V((-6.993,-span(z)[1]+.159,z))
    g.box(p+Z*.523,(.106,.118,1.032),'iron2')
    g.box(p+Z*.193,(.274,.207,.391),'iron')
    g.box(p+Z*.79,(.553,.411,.733),'slag')
    g.box(p-Y*.211+Z*.788,(.526,.075,.679),'ash')
    g.brick(p+Z*1.184,X*.661,Y*.731+Z*.057,Z*.064,'iron')
    for j in (-1,1):
        q=p+X*.174*j+Z*.469
        g.round(q-Z*.141,q,.069,'iron2',8)
        g.pipe([q-Z*.073,q-Z*.227,q+Y*.212-Z*.321,
                q-X*j*.161+Y*.356-Z*.339,q-X*j*.088+Y*.371-Z*.456],
               .033,'raked' if j==1 else 'rubber',6,.164)
    # Grounding straps across the two far west joints. Small shims seat
    # the angled doubler against the existing slope of the leg.
    p=V((-s.LUT_FEET[0],-s.LUT_FEET[1],0))
    d=(V((-WIDTH,-WIDTH,RAKE))-p).normalized()
    u=Y.cross(d).normalized()
    n=u.cross(d)
    for h in LEVEL[1:3]:
        o=p+d*(h/d.z)
        p1=o+n*.496-u*.213+d*.228
        p2=o+n*.491-u*.051-d*.618
        for p0 in (p1,p2):
            g.brick(p0,d*.158,n*.044,u*.103,'raked')
            g.bolt(p0+n*.022,n,.048,'ash')
        g.pipe([p1,p1+n*.083-d*.121,p1+n*.134-d*.517,
                p2+n*.141+d*.073,p2],.032,'weave',6,.143)
    g.flush()


def build():
    c=base.package('TOWER')
    job=Job(c,base.LUT)
    frame_finishes(job)
    pipe_finishes(job)
    feet(job)
    stations(job)
    service_stairs(job)
    service_ladders(job)
    valve_chests(job)
    east_rack(job)
    supports(job)
    chevrons(job)
    column_splices(job)
    bights(job)
    shield_circuits(job)
    elbows(job)
    fixed_cradles(job)
    supply_bridges(job)
    white_room(job)
    machinery(job)
    outlines(job)
    bridge_looms(job)
    return_hoses(job)
    control_runs(job)
    plant_feeds(job)
    deck_rail(job)
    gallery_clips(job)
    tray_fascia(job)
    outboard_fittings(job)
    bench(job)
    bracket_faces(job)
    hose_station(job)
    chase_sleeves(job)
    upper_gallery(job)
    service_edges(job)
    rail_touches(job)
    crane_access(job)
    bevel_columns(job)
    weather(job)
    print('TOWER NEW',job.total,'mesh polygons, prior to bevels and curves')
