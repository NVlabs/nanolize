"""SW receiver. All mechanisms modelled in the closed pose, then attached to
the deployed sled. X is the spindle axis. No animation depends on scene state.

For a surface pass start at metallize() and wear(). The jaw rotates on P,
the eye at R follows it, the cylinder rotates on A. Changing the stroke law
only requires editing tilt(). feeds() samples the same linkage into shape keys.
Test with --only HOOK --shot S3 --preview. Global frame labels here are
shifted to shot-local frames by base.timeline() and base.setup_shot().
"""
import math, random
from math import sin,cos,atan2,pi,tau,radians
import bpy
from mathutils import Vector,Matrix
import shared,base

PREFIX='HOOK_'
SEED=724
N_SEAT=158
N_STUD=8
N_PITS=6
N_HOSES=2
HOSE_STEPS=144
HOSE_SIDES=22
BRAID_STARTS=11
LINER_STUD_ANGLES=(48,88,128,165)
CLIP_GAPS=(149,53)
N_STAGES=4
X,Y,Z=base.SW
BY=base.REAR[0][1]
P=Vector((X,Y-.590,Z-.175))      # main trunnion
R=Vector((X-.244,P.y-.082,P.z-.272))  # wrist
A=Vector((R.x,base.ROOTS[0][1]+.09,R.z-.085)) # cylinder clevis
ANGLE=radians(57)
F_START=base.STOP+2
I=base.SEAT_D/2-.0004+.000014  # .1796 actual seat in shared._catch, 14 um radial clearance
O=.212
ZERO=(0.,0.,0.)

def arc(y,z,r,a,b,n):
    return [(y+r*cos(radians(a+(b-a)*i/n)),z+r*sin(radians(a+(b-a)*i/n))) for i in range(n+1)]

def smooth(u):
    u=min(max(u,0.),1.)
    return u*u*(3-2*u)

def tilt(f):
    u=max(0,min(1,(f-F_START)/(base.CATCH_S-F_START)))
    # Throttle, fast traverse, slow as the ground pad takes the load.
    return ANGLE*(1-smooth(u)**.88)

def wrist(f):
    return P+Matrix.Rotation(tilt(f),3,'X')@(R-P)

def pose(a,path,f,v):
    setattr(a,path,v)
    a.keyframe_insert(path,frame=f)

class Shop(shared._Build):
    def __init__(self,col):
        self.p=PREFIX
        self.collection=col
        self.root=base.stage_carriage(col,self.p,0)
        self.m={}
        self.cutlist={}
        self.marks={}

    def pivot(self,name,p):
        joint=self.empty(name,p)
        return joint,self.empty(name+' datum',-Vector(p),joint)

    def slab(self,name,x0,x1,yz,m,bev=0,parent=None):
        """Axial extrusion, CCW viewed from +X."""
        if sum(a*d-b*c for (a,b),(c,d) in zip(yz,yz[1:]+yz[:1]))<0: yz=yz[::-1]
        n=len(yz)
        faces=[tuple(reversed(range(n))),tuple(range(n,n*2))]
        for i in range(n):
            j=(i+1)%n
            faces.append((i,j,j+n,i+n))
        ob=self.mesh(name,[(x,y,z) for x in sorted((x0,x1)) for y,z in yz],faces,m,bev,parent)
        return ob

    def ring(self,name,p,r1,r2,h,m,par=None,n=48,bev=.001,axis='X',span=(0,360)):
        prof=[(-h/2,r2),(h/2,r2),(h/2,r1),(-h/2,r1)]
        return self.turn(name,p,prof,m,par,n,bev,axis,span)

    def turn(self,name,p,prof,m,par=None,n=48,bev=0,axis='X',span=(0,360)):
        """Closed lathe section (axial along outside first)."""
        k=len(prof)
        full=span==(0,360)
        v=[(x,r*cos(t),r*sin(t)) for t in [radians(span[0]+(span[1]-span[0])*i/n) for i in range(n+int(not full))] for x,r in prof]
        faces=[]
        for j in range(n):
            b=j*k
            c=(b+k)%len(v)
            for i in range(k):
                l=(i+1)%k
                faces.append((b+i,c+i,c+l,b+l))
        if not full: faces.extend([tuple(range(k)),tuple(reversed(range(len(v)-k,len(v))))])
        ob=self.mesh(name,v,faces,m,bev,par)
        ob.location=p
        ob.rotation_euler={'X':ZERO,'Y':(0,0,pi/2),'Z':(0,-pi/2,0)}[axis]
        for face in ob.data.polygons:
            i=face.index%k
            if face.index<n*k and prof[i][0]!=prof[(i+1)%k][0]: face.use_smooth=True
        return ob

    def mark(self,name,label,p,size,m,par=None,roll=0.,face=(-1,0,0),up=(0,0,1)):
        o=shared._type(self,label,p,face,up,size,m)
        if par: o.parent=par
        o.name=PREFIX+name
        o.data.size=size
        o.data.extrude=.00012
        o.rotation_euler=(o.rotation_euler.to_matrix()@Matrix.Rotation(roll,3,'Z')).to_euler()
        return o

    def stamp(self,body,text,p,size,parent,roll=0):
        """Punched flat-bottom die. Dark phosphate left below the sheared rim."""
        x,y,z=p
        # Leave the contact edge visible around the darkened bottom of the stamp.
        depth=size*.051
        dies=[]
        pitch=.704*size
        for j,g in enumerate(text):
            if g==' ': continue
            offset=(len(text)*.5-.5-j)*pitch
            a=roll+.0095*sin(j*4.73)
            center=y+offset*cos(roll),z-offset*sin(roll)+.017*size*sin(7.62*j)
            tool=self.mark('Die',g,(x,*center),size,self.m['oxide'],parent,roll=a)
            tool.data.extrude=depth
            tool.data.resolution_u=4
            self.mark('Stamp',g,(x+depth-.00008,*center),size,self.m['oxide'],parent,roll=a)
            dies.append(tool)
        import bmesh
        deps=bpy.context.evaluated_depsgraph_get()
        meshes=[bpy.data.meshes.new_from_object(t.evaluated_get(deps)) for t in dies]
        for t,mesh in zip(dies,meshes):
            bm=bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.000001)
            bmesh.ops.recalc_face_normals(bm,faces=bm.faces[:])
            bm.to_mesh(mesh)
            bm.free()
            punch=self._obj('Steel punch',mesh,t.location,t.parent)
            punch.rotation_euler=t.rotation_euler
            font=t.data
            bpy.data.objects.remove(t,do_unlink=True)
            bpy.data.curves.remove(font)
            self.cut(body,punch)

    def cut(self,ob,tool):
        """Group the die work for one evaluation. No cutters in the farm file."""
        md=ob.modifiers.new(PREFIX+'Bore','BOOLEAN')
        md.operation='DIFFERENCE'
        md.solver='EXACT'
        md.object=tool
        ob.modifiers.move(len(ob.modifiers)-1,0)
        if ob not in self.cutlist: self.cutlist[ob]=[]
        self.cutlist[ob].append(tool)

    def finish_cuts(self):
        # Freeze each boolean, leave any outer edge finishing live.
        pending={}
        for ob in self.cutlist:
            for md in ob.modifiers:
                if md.type!='BOOLEAN': md.show_viewport=False
        deps=bpy.context.evaluated_depsgraph_get()
        for ob in self.cutlist:
            x=ob.evaluated_get(deps)
            pending[ob]=bpy.data.meshes.new_from_object(x)
        for ob,tools in self.cutlist.items():
            for md in list(ob.modifiers):
                if md.type=='BOOLEAN': ob.modifiers.remove(md)
                else: md.show_viewport=True
            old=ob.data
            ob.data=pending[ob]
            ob.data.name=ob.name+' milled'
            if not old.users: bpy.data.meshes.remove(old)
            for t in tools:
                old=t.data
                bpy.data.objects.remove(t,do_unlink=True)
                if not old.users:
                    if isinstance(old,bpy.types.Mesh): bpy.data.meshes.remove(old)
                    else: bpy.data.curves.remove(old)

    def bore(self,ob,p,r,h,n=48):
        self.cut(ob,self.cyl('Drill',p,r,h,self.m['ink'],'X',0,n,ob.parent))

    def tube(self,name,points,r,m,par=None,n=12):
        verts,faces=sheath(points,r,n)
        ob=self.mesh(name,verts,faces,m,parent=par)
        ob.data.polygons.foreach_set('use_smooth',[True]*(len(faces)-2)+[False,False])
        return ob

def sheath(points,r,n=12):
    pts=[Vector(p) for p in points]
    verts=[]
    faces=[]
    a=Vector((1,0,0))
    for j,p in enumerate(pts):
        d=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
        if abs(a.dot(d))>.998: a=Vector((0,0,1)) if abs(d.z)<.95 else Vector((0,1,0))
        v=d.cross(a).normalized()
        a=v.cross(d)
        for i in range(n):
            t=tau*i/n
            h=r if isinstance(r,(int,float)) else r(j,t)
            verts.append(p+h*(cos(t)*a+sin(t)*v))
            if j:
                c=j*n+i
                l=j*n+(i+1)%n
                faces.append((c-n,l-n,l,c))
    faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    return verts,faces

def bez(points,n=16):
    a,b,c,d=map(Vector,points)
    return [tuple(a*(1-t)**3+3*b*t*(1-t)**2+3*c*t*t*(1-t)+d*t**3) for t in (i/n for i in range(n+1))]

def blendcorners(yz,amount=.014,n=6):
    p=list(map(Vector,yz))
    q=[]
    for a,b,c in zip(p[-1:]+p[:-1],p,p[1:]+p[:1]):
        x=a-b
        y=c-b
        d=min(amount,.485*x.length,.485*y.length)
        q+=bez([b+d*x.normalized(),b,b,b+d*y.normalized()],n)
    return q

def socket(b,p,r,par=None,finish='wash',angle=0):
    """Recessed socket with a real well, chamfer and flats. p is bottom seat."""
    x,y,z=p
    m=b.m
    b.ring('Counterbore',(x-.05*r,y,z),r*.81,r*1.20,.14*r,m['oxide'],par,32,.045*r)
    b.cyl('Socket base',(x-.10*r,y,z),r*.97,.30*r,m[finish],'X',r*.085,32,par)
    # a six-sided broach in a turned barrel
    v=[]
    f=[]
    for j,(rad,dist) in enumerate(((.97,.16),(1,.457),(.906,.55),(.512,.55),(.44,.493),(.44,.218))):
        for i in range(36):
            t=angle+i*tau/36
            rr=rad*r
            if j>=3: rr*=cos(pi/6)/cos((t-angle)%(pi/3)-pi/6)
            v.append((x-r*dist,y+rr*cos(t),z+rr*sin(t)))
            a=j*36+i
            c=j*36+(i+1)%36
            if j: f.append((a-36,a,c,c-36))
    o=b.mesh('Socket cap',v,f,m[finish],parent=par)
    o.data.materials.append(m['oxide'])
    for poly in o.data.polygons:
        if poly.index<72: poly.use_smooth=True
        if poly.index>=144: poly.material_index=1
    b.cyl('Black recess',(x-.252*r,y,z),r*.47,.012*r,m['ink'],'X',0,6,par)

def stud(b,p,r,j,angle):
    """Forged crown rolls into the flats. Through-studs finish with
    2-3 threads visible past their nuts. Others carry a die punch."""
    m=b.m
    x,u,v=p
    old=j in (2,4,5)
    nut=j in (1,3,5)
    rng=random.Random(398+j)
    ma=m[('wash','zinc','temper','wash','oxide','zinc','track','wash')[j]]
    land=m['bronze' if j==1 else 'turned' if j in (0,2,5) else 'wash']
    b.cyl('Land shadow',(x-.012*r,u,v),1.287*r,.09*r,m['oxide'],'X',.028*r,36)
    b.cyl('Cupped washer',(x-.123*r,u,v),1.242*r,.19*r,land,'X',.055*r,40)
    b.cyl('Underhead',(x-.252*r,u,v),.88*r,.1*r,m['oxide'],'X',.031*r,28)
    b.ring('Die line',(x-.211*r,u,v),1.094*r,1.145*r,.025*r,m['wash' if j!=3 else 'oxide'],None,38,0)
    # Forge a chamfered hex, chamfer disappearing at the centre of each flat.
    verts=[]; faces=[]
    n=36
    for k,(h,radius,a) in enumerate(((.27,.8,0),(.34,1.,1),(.727,1.,1),(.862,.854,0),(.89,.789,0))):
        for i in range(n):
            t=i*tau/n
            rr=radius*r
            if a: rr*=cos(pi/6)/cos(t%(pi/3)-pi/6)
            phi=t+angle-pi/6
            verts.append((x-h*r,u+rr*cos(phi),v+rr*sin(phi)))
            if k:
                ix=k*n+i
                l=k*n+(i+1)%n
                faces.append((ix-n,ix,l,l-n))
    faces.extend([tuple(range(n)),tuple(reversed(range(n*4,n*5)))])
    ob=b.mesh('Hex',verts,faces,ma)
    ob.data.materials.append(m['turned' if not old else 'wash'])
    for face in ob.data.polygons:
        if face.index in range(3*n,4*n):face.material_index=1
        if face.index in range(2*n,4*n):face.use_smooth=True
    if nut:
        h=(.317 if j!=3 else .232)*r
        b.cyl('Socket seat',(x-.893*r,u,v),.585*r,.033*r,m['oxide'],'X',.012*r,36)
        b.cyl('Stud end',(x-.888*r-h/2,u,v),.484*r,h,ma,'X',.048*r,36)
        steps=82 if j!=3 else 65
        line=[(x-.914*r-i/steps*(h-.088*r),u+.481*r*cos(i*tau/30),v+.481*r*sin(i*tau/30)) for i in range(steps)]
        b.tube('Thread runout',line,.037*r,m['turned'],n=6)
        b.ring('Stud face',(x-.888*r-h,u,v),.345*r,.385*r,.012*r,m['wash'],None,32,0)
        b.cyl('Lathe centre',(x-.897*r-h,u,v),.073*r,.022*r,m['oxide'],'X',.009*r,12)
        if j!=5:
            b.mark('Grade','10', (x-.899*r-h,u+.145*r,v+.02*r),.22*r,m['dull'],roll=angle*.7)
    else:
        b.ring('Punch die',(x-.89*r,u,v),.519*r,.655*r,.058*r,ma,None,32,.018*r)
        b.cyl('Drawn centre',(x-.89*r,u,v),.543*r,.014*r,m['track' if j!=2 else 'temper'],'X',.004*r,32)
        if j in (2,6,7):
            b.mark('Drop stamp','8.8',(x-.902*r,u,v),r*.385,m['oxide' if j!=6 else 'wash'],roll=angle-.87)
        else:
            for k in range(3):
                phi=angle+k*tau/3
                b.box('Forge pip',(x-.902*r,u+.31*r*cos(phi),v+.31*r*sin(phi)),
                    (.051*r,.263*r,.071*r),ma,.021*r,rot=(phi,0,0))
    if j in (0,1,3):
        t=angle+round((pi-angle)/(pi/3))*pi/3
        b.ring('Locktab',(x-r*.242,u,v),r*.87,r*1.2,.0014,m['bronze'],None,26,.00037,
                span=(math.degrees(t)-51,math.degrees(t)+58))
        b.box('Turned tab',(x-r*.49,u+r*.897*cos(t),v+r*.897*sin(t)),(r*.53,.0016,r*.606),m['bronze'],.00054,rot=(t,0,0))
    if j==0:
        for q in (1,-1):
            for k in range(4):
                scar(b,'Spanner scar','turned' if k in (0,2) else 'nick',None,
                    (x-r*.934-.000012*k,u+r*.501*q+.00046*k,v+r*.214*q-.00028*k),
                    rng.uniform(.005,.010),.00102,-.743+rng.uniform(-.08,.05),rng)
    # Broken-off torque lacquer beads. A pale second inspection beside the old one.
    for k,key in enumerate({0:['ochre','ivory'],2:['ivory'],3:['ochre'],5:['ochre']}.get(j,[])):
        phi={0:1.84,2:-.69,3:2.29,5:2.17}[j]-.261*k
        e=Vector((0,cos(phi),sin(phi)))
        t=Vector((0,-sin(phi),cos(phi)))
        start=.57 if nut else .28
        path=[]
        for a,h in [(start,.903),(.56,.921),(.67,.92),(.78,.895),(.858,.871),(.91,.79)]:
            if a>=start:
                path.append(Vector(p)-Vector((h*r,0,0))+e*a*r+t*rng.uniform(-.00049,.00049))
        def glue(i,a):
            return (.00182 if j!=0 else .00204)*(.91+.095*sin(a*3+i*1.5)+.14*cos(i*1.4))*(.62 if not i else 1)
        b.tube('Inspector paint',path,glue,m[key],n=10)
        for l in range(6):
            phi1=phi+rng.gauss(0,.058)
            w=r*rng.uniform(.98,1.235)
            scar(b,'Lacquer tail',key,None,(x-.28*r-l*.000024,u+w*cos(phi1),v+w*sin(phi1)),rng.uniform(.003,.0085),
                 .0023 if not j else .00153,phi1,rng)
    for i in range(5):
        phi=rng.uniform(-1,pi)
        swipe(b,'Socket skid',rng.choice(['turned','dull','wash']),None,x-.898*r-.000009*i,
              arc(u,v,r*rng.uniform(.65,.776),math.degrees(phi),math.degrees(phi)+rng.uniform(11,45),12),
              rng.uniform(.0002,.00091),rng)

class Finish:
    """Metre-space surface layers. Objects keep their own tool coordinates."""
    def __init__(self,mat):
        self.tree=mat.node_tree
        self.new=self.tree.nodes.new
        self.link=self.tree.links.new
        self.p=self.tree.nodes.get('Principled BSDF')
        self.coord=self.new('ShaderNodeTexCoord').outputs['Object']
        self.mat=mat

    def input(self,u,val):
        if isinstance(val,(tuple,list,int,float)): u.default_value=val
        else: self.link(val,u)

    def out(self,key,val):
        self.input(self.p.inputs[key],val)

    def scalar(self,op,*args):
        n=self.new('ShaderNodeMath')
        n.operation=op
        for u,v in zip(n.inputs,args): self.input(u,v)
        return n.outputs[0]

    def mix(self,amt,a,c):
        n=self.new('ShaderNodeMixRGB')
        for j,(u,v) in enumerate(zip(n.inputs,(amt,a,c))): self.input(u,(v,v,v,1) if j and isinstance(v,(float,int)) else v)
        return n.outputs[0]

    def remap(self,v,a,c,low=0.,high=1.):
        n=self.new('ShaderNodeMapRange')
        for u,w in zip(n.inputs,(v,a,c,low,high)): self.input(u,w)
        return n.outputs[0]

    def coordscale(self,fac):
        t=self.new('ShaderNodeVectorMath')
        t.operation='MULTIPLY'
        self.link(self.coord,t.inputs[0])
        t.inputs[1].default_value=fac
        return t.outputs[0]

    def noise(self,f,detail=3,co=None):
        n=self.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=f
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.64
        self.input(n.inputs['Vector'],self.coord if co is None else co)
        return n.outputs['Fac']

    def picture(self,img,size,offset=(0.,0.,0.)):
        n=self.new('ShaderNodeTexImage')
        n.image=img
        n.projection='BOX'
        n.projection_blend=.047
        n.interpolation='Linear'
        u=self.new('ShaderNodeVectorMath')
        u.operation='ADD'
        self.link(self.coordscale([1/size]*3),u.inputs[0])
        u.inputs[1].default_value=offset
        self.input(n.inputs['Vector'],u.outputs[0])
        return n.outputs[0]

    def bump(self,v,mm,w):
        n=self.new('ShaderNodeBump')
        n.inputs['Distance'].default_value=mm*.001
        n.inputs['Strength'].default_value=w
        self.input(n.inputs['Height'],v)
        self.out('Normal',n.outputs[0])

    def tone(self,f):
        return tuple(c*f for c in self.mat.diffuse_color[:3])+(1.,)

    def machine(self,brushed,scuff,fc,amount,distance,relief,cast=False):
        # The photographs supply only the measured variation. No colour or
        # baked illumination. Offset each family of prepared stock separately.
        field=self.picture(brushed,fc,(amount,relief,amount*.76))
        mask=self.remap(field,.303,.611)
        dents=self.noise(143 if cast else 63,2)
        macro=self.noise(6.9 if cast else 4.3)
        mix=self.mix(.32,mask,dents)
        low=self.mix(.44,macro,mix)
        base=self.mix(self.remap(low,.21,.8),self.tone(.53),self.tone(1.27))
        rough=self.mat.roughness
        gr=self.remap(mix,.099,.87,max(.13,rough-amount),rough+amount)
        height=self.mix(.66 if cast else .24,field,self.noise(508,2))
        if scuff:
            w=self.picture(scuff,fc*.862,(.24,.83,fc))
            mod=self.remap(macro,.4,.68,.18,1.)
            usage=self.scalar('MULTIPLY',self.remap(w,.105,.574),mod)
            base=self.mix(self.scalar('MULTIPLY',usage,.75),base,shared.linear('#BBBBB2'))
            gr=self.mix(usage,gr,(.22,.22,.22,1.))
            height=self.scalar('SUBTRACT',height,self.scalar('MULTIPLY',usage,.33))
        self.out('Base Color',base)
        self.out('Roughness',gr)
        self.bump(height,distance,relief)
        if not cast:
            self.out('Anisotropic' if 'Anisotropic' in self.p.inputs else 'Anisotropic IOR Level',.18)

    def lathe(self,patina):
        # Concentric fine cuts on end faces; long honing strokes running
        # round the journal. The whole pattern turns with each shaft.
        a=self.coordscale((0.,1.,1.))
        n=self.new('ShaderNodeVectorMath')
        n.operation='LENGTH'
        self.input(n.inputs[0],a)
        r=n.outputs[1]
        k=self.new('ShaderNodeSeparateXYZ')
        self.input(k.inputs[0],self.coord)
        phase=self.scalar('ADD',r,self.scalar('MULTIPLY',k.outputs[0],.7))
        wave=self.scalar('SINE',self.scalar('MULTIPLY',phase,tau/.00192))
        pat=self.picture(patina,.38)
        amount=self.remap(self.scalar('ADD',self.scalar('MULTIPLY',wave,.041),pat),.043,.293)
        self.out('Roughness',self.remap(amount,0,1,.173,.456))
        self.out('Base Color',self.mix(amount,self.tone(.87),self.tone(.37)))
        self.bump(self.mix(.24,pat,amount),.109,.26)

    def layout(self):
        # Keep the edit graph navigable for the next materials pass.
        end=self.tree.nodes.get('Material Output')
        depth={}
        def walk(n,d):
            if depth.get(n,-1)>=d: return
            depth[n]=d
            for so in n.inputs:
                for lk in so.links: walk(lk.from_node,d+1)
        walk(end,0)
        y={}
        for n,d in depth.items():
            n.location=(520-d*242,y.get(d,60))
            y[d]=n.location.y-(480 if n.type in ('TEX_IMAGE','TEX_NOISE') else 327)

class ContactMap:
    """One baked Y/Z chart per moving face. R: packed lubricant,
    G: tool damage, B: hard wiped metal. No world-locked textures."""
    def __init__(self,y0,z0,w,h):
        import numpy as np
        self.y0,self.z0=y0,z0
        self.scale=1800
        self.w,self.h=int(w*self.scale),int(h*self.scale)
        self.data=np.zeros((self.h,self.w,4),'f')
        self.data[:,:,3]=1
        self.data[:,:,1]=.028

    def dab(self,c,u,v,a,d,w,theta=0):
        import numpy as np
        s=self.scale
        x=(u-self.y0)*s
        y=(v-self.z0)*s
        a*=s
        d*=s
        m=max(a,d)+1
        lo,hi=max(0,int(x-m)),min(self.w,int(x+m+1))
        j,k=max(0,int(y-m)),min(self.h,int(y+m+1))
        if hi<=lo or k<=j: return
        dx=(np.arange(lo,hi,dtype='f')+.5-x)[None,:]
        dy=(np.arange(j,k,dtype='f')+.5-y)[:,None]
        q=((dx*cos(theta)+dy*sin(theta))/a)**2+((dy*cos(theta)-dx*sin(theta))/d)**2
        old=self.data[j:k,lo:hi,c]
        np.maximum(old,w*np.maximum(1-q,0)**1.8,out=old)

    def sweep(self,c,path,w,amp=1,fade=False):
        points=list(path)
        for j,(u,v) in enumerate(points):
            t=j/max(1,len(points)-1)
            self.dab(c,u,v,w,w,amp*((.08+.92*sin(pi*t))**.7 if fade else 1))

    def circle(self,u,v,r,w,a=0,z=360,amount=1):
        self.sweep(0,arc(u,v,r,a,z,int((z-a)*.055*r/w)+16),w,amount,z-a<350)

    def rim(self,u,v,w,h,r):
        for s in [-1,1]:
            self.dab(0,u+w*s,v,r,h*1.7,.87)
            self.dab(0,u,v+h*s,w*1.55,r,.92)

    def show(self,f,name):
        im=bpy.data.images.new(PREFIX+name+' bed',width=self.w,height=self.h,alpha=False)
        im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set(self.data.ravel())
        im.update()
        im.pack()
        scale=f.new('ShaderNodeVectorMath')
        scale.operation='ADD'
        f.input(scale.inputs[0],f.coord)
        scale.inputs[1].default_value=(0.,-self.y0,-self.z0)
        xyz=f.new('ShaderNodeSeparateXYZ')
        f.input(xyz.inputs[0],scale.outputs[0])
        uv=f.new('ShaderNodeCombineXYZ')
        for j,r in enumerate((self.w,self.h)):
            f.input(uv.inputs[j],f.scalar('MULTIPLY',xyz.outputs[j+1],self.scale/r))
        tx=f.new('ShaderNodeTexImage')
        tx.image=im
        tx.extension='CLIP'
        f.input(tx.inputs[0],uv.outputs[0])
        rgb=f.new('ShaderNodeSeparateXYZ')
        f.input(rgb.inputs[0],tx.outputs[0])
        return rgb.outputs

BOLTS=[(-2.282,-4.451,4.432),(-2.282,-4.556,4.526),
       (-2.307,-4.636,4.468),(-2.307,-4.658,4.265),
       (-2.307,-5.201,4.262),(-2.307,-5.236,4.484),
       (-2.282,-4.629,4.584),(-2.307,-5.123,4.144)]
RADII=(.023,.025,.019,.018,.022,.019,.015,.018)

def beds(mobile):
    if mobile:
        q=ContactMap(-4.61,4.,1.12,.88)
        q.circle(Y,Z,.303,.018,43,173,.95)
        q.circle(Y,Z,.303,.048,115,195,.5)
        q.circle(Y,Z,.229,.021)
        q.circle(P.y,P.z,.17,.04)
        for r in [.189,.197,.214,.222]:
            q.sweep(2,arc(P.y,P.z,r,-37,67,83),.009,.91,True)
        # Tools slip across the edge when extracting the sacrificial lining.
        for a,l in [(84,.06),(116,.099),(146,.088),(164,.036)]:
            u,v=arc(Y,Z,.306,a,a,1)[0]
            q.dab(1,u,v,l,.063,1,radians(a+74))
        q.dab(1,Y-.09,Z+.358,.133,.06,.75,.015)
        q.dab(2,Y-.102,Z+.358,.149,.035,.48,.015)
        q.dab(0,Y-.19,Z-.032,.102,.029,.81,.37)
        q.dab(0,Y-.272,Z-.047,.064,.010,.39,.3)
        return q
    q=ContactMap(-5.36,3.98,1.2,.82)
    for (_,u,v),r in zip(BOLTS,RADII):
        q.circle(u,v,r*1.24,.009,amount=.79)
        q.circle(u,v,r*1.22,.018,155,324,.42)
    q.rim(-4.855,4.402,.121,.155,.019)
    q.rim(-4.675,4.357,.073,.041,.015)
    q.rim(-4.588,4.357,.017,.032,.012)
    q.rim(-4.960,4.679,.27,.186,.024)
    q.circle(-5.092,4.393,.121,.024)
    q.circle(-5.092,4.393,.122,.04,178,295,.62)
    q.circle(-5.072,4.235,.031,.013)
    q.circle(P.y,P.z,.152,.019)
    q.circle(P.y,P.z,.153,.038,212,381,.79)
    for u in (-4.582,-4.898): q.rim(u,4.18,.025,.042,.018)
    for u in (-4.661,-4.755): q.rim(u,4.126,.029,.029,.019)
    for u,v,a,d,phi in [(-4.55,4.483,.203,.108,.27),(-4.604,4.254,.139,.062,-.62),(-5.156,4.31,.167,.095,.54)]:
        q.dab(1,u,v,a,d,1,phi)
    q.dab(2,-4.62,4.477,.134,.032,.54,-.94)
    # Displaced by wipes and jacking tools, without gravity streaks.
    for u,v,l,w,phi in [(-5.011,4.263,.046,.012,.79),(-5.025,4.249,.052,.006,.89),
                         (-5.179,4.291,.043,.01,-.41),(-4.925,4.233,.058,.008,-.63),
                         (-4.772,4.232,.043,.012,.4),(-4.55,4.204,.055,.009,.27),
                         (-4.54,4.194,.04,.0035,.16),(-4.578,4.341,.05,.009,-.22)]:
        q.dab(0,u,v,l,w,.67,phi)
        q.dab(0,u,v,l*1.24,w*2,.29,phi)
    return q

def surface_history(f,stock,scuff,relief):
    mobile=stock=='forging'
    oil,usage,wipe=beds(mobile).show(f,stock)
    def mul(x,y): return f.scalar('MULTIPLY',x,y)
    def add(x,y): return f.scalar('ADD',x,y)
    cut=f.picture(scuff,.543 if mobile else .693,(.154,.823,.243))
    coarse=f.noise(39,2)
    fine=f.noise(325,1)
    stain=f.picture(relief,.479,(.74,.15,.85))
    grain=f.remap(stain,.071,.26)
    wear=mul(usage,f.remap(cut,.088,.44))
    rub=mul(wipe,f.remap(stain,.044,.24,.26,1.))
    oil=f.remap(mul(oil,add(mul(grain,.82),f.remap(coarse,.29,.657,.47,1.18))),.045,1)
    heat=f.remap(add(mul(grain,.39),mul(coarse,.61)),.263,.81)
    c=f.mix(heat,f.tone(.53 if mobile else .67),f.tone(1.09))
    c=f.mix(mul(wear,.9),c,shared.linear('#C8C3B7'))
    c=f.mix(rub,c,shared.linear('#979892'))
    c=f.mix(mul(oil,.735 if not mobile else .82),c,shared.linear('#2F2721'))
    f.out('Base Color',c)
    rough=f.remap(heat,0,1,.255 if mobile else .313,.53)
    rough=f.mix(wear,rough,.19)
    rough=f.mix(rub,rough,.216)
    f.out('Roughness',f.mix(oil,rough,.235))
    relief=f.scalar('SUBTRACT',add(mul(fine,.61),mul(grain,.33)),mul(wear,.47))
    f.bump(relief,.41 if mobile else .51,.54)

def collar(b,par):
    """Stepped retaining sector. Black joint under bevel, slivers of
    alloy where the turning tool ran out on the lip. Two keying cuts."""
    m=b.m
    rng=random.Random(977)
    sec=[(-.135,.309),(-.1365,.309),(-.138,.306),(-.138,.303),
         (-.137,.301),(-.137,.300),(-.138,.299),(-.138,.227),(-.135,.227)]
    ob=b.turn('Keeper sector',base.SW,sec,m['track'],par,136,span=(43,166))
    ob.data.materials.append(m['turned'])
    ob.data.materials.append(m['oxide'])
    for p in ob.data.polygons:
        idx=p.index%len(sec)
        if idx in (1,2,5):p.material_index=1
        if idx in (0,3,4):p.material_index=2
    for rad,w,a,z,key in [(.307,.0016,52,147,'oil'),(.304,.001,83,135,'turned'),
                            (.3047,.0007,128,164,'nick'),(.292,.0012,98,159,'wash'),
                            (.302,.0012,112,159,'oil'),(.231,.0013,63,176,'oil')]:
        swipe(b,'Shoulder wipe',key,par,X-.13819,arc(Y,Z,rad,a,z,98),w,rng,.6)
    for i in range(33):
        r=rng.uniform(.287,.298)
        a=rng.uniform(48,159)
        swipe(b,'Facing tool',rng.choice(['wash','turned','oxide']),par,X-.13811-.000002*i,
             arc(Y,Z,r,a,min(165,a+rng.uniform(4,24)),19),rng.uniform(.00025,.00078),rng)
    # Lubricant pushed off the outside of the proud shoulder.
    for i in range(16):
        a=rng.gauss(149,11)
        r=rng.uniform(.306,.315)
        swipe(b,'Shoulder wipe',rng.choice(['oil','wash','oxide']),par,X-.13612-.000004*i,
               arc(Y,Z,r,a,min(181,a+rng.uniform(3,16)),20),rng.uniform(.00042,.0022),rng)
    for i,theta in enumerate([68,110,147]):
        y,z=arc(Y,Z,.254,theta,theta,1)[0]
        b.ring('Keyed socket',(X-.1385,y,z),.0048,.007,.00145,m['wash'],par,24,.0004)
        b.cyl('Press mark',(X-.13825,y,z),.0048,.0008,m['oxide'],'X',.00015,24,par)
    # Contact at the rear of the jaw follows a different centre to the lining.
    for j in range(18):
        r=rng.uniform(.188,.225)
        t=rng.uniform(-30,20)
        swipe(b,'Back rub',rng.choice(['rub','turned','wash','dull']),par,X-.13607-.000002*j,
              arc(P.y,P.z,r,t,t+rng.uniform(7,33),36),rng.uniform(.00025,.00145),rng,.89)

def metallize(b):
    import assets
    # These ID-specific datablocks may safely coexist with other packages
    # using their own interpretation of the same CC0 roughness channel.
    def plate(key):
        image=bpy.data.images.load(assets.path('acg_'+key,'rough'),check_existing=False)
        image.name=PREFIX+key+' tooling'
        image.colorspace_settings.name='Non-Color'
        return image
    satin=plate('metal011')
    brush=plate('metal009')
    scuff=plate('paintedmetal004')
    b.strike=plate('metal007')
    b.scuff=scuff
    b.brush=brush
    for k,im,wear,pitch,deviation,dist,w,cast in [
        ('forging',satin,scuff,.623,.20,.48,.62,True),
        ('cast',satin,scuff,.51,.193,.54,.56,True),
        ('track',brush,scuff,.55,.177,.19,.42,False),
        ('turned',brush,None,.47,.16,.118,.32,False),
        ('wash',satin,None,.353,.17,.224,.42,False),
        ('ground',brush,None,.389,.116,.09,.26,False)]:
        f=Finish(b.m[k])
        if cast: surface_history(f,k,scuff,b.strike)
        else: f.machine(im,wear,pitch,deviation,dist,w,cast)
        f.layout()
    b.m['nick']=b.mat('Revealed steel','#BBBFC0',.52,.35)
    b.m['dull']=b.mat('Dull rubbed phosphate','#56616A',.23,.56)
    b.m['face']=b.mat('Faced spindle','#A9B2B9',.79,.36)
    f=Finish(b.m['face'])
    f.lathe(b.strike)
    f.layout()

def stock(b):
    for key in ('ink','ivory','yellow','graphite','alloy','red','rubber','copper'):
        b.m[key]=shared.material(key,b.p)
    for key,h,metal,r in [
        ('cast','#626C79',.46,.43),('forging','#B4BCC0',.58,.353),
        ('turned','#B8C5CD',.83,.255),('ground','#D1CDBA',.83,.22),
        ('bronze','#BE925A',.72,.34),('oxide','#394147',.69,.32),
        ('wash','#76818A',.76,.34),('track','#737C80',.55,.41),
        ('oil','#332722',.38,.25),('ochre','#DCA140',.37,.39),
        ('rub','#B1A994',.57,.41)]:
        b.m[key]=b.mat(key,h,metal,r)
    for key in ('ink','ivory','yellow','graphite','ochre','oxide','bronze','rub'):
        shared._finish(b.m[key],(1,1,1),.3,
                       '#7D7770' if key in ('yellow','ink','ochre','cast') else None,.646)

    metallize(b)
    for key,color,r in [('zinc','#BBC3C2',.317),('temper','#876A52',.41),('case','#414B53',.46)]:
        b.m[key]=b.mat(key,color,.71,r)
        f=Finish(b.m[key])
        f.machine(b.strike,b.scuff if key!='case' else None,.38,.149,.27,.45,False)
        f.layout()

def slide(b):
    """Two outside tracks carry tongue-and-gib slides. Sled motion is shared.
    Fixed rail pockets remain outside the path of the signal and handrail."""
    m=b.m
    def fixed(o):
        o.parent=None
        return o
    fixed(b.box('Receiver flange',(X,BY+.0225,Z-.277),(1.403,.045,1.14),m['cast'],.012))
    for s in (-1,1):
        x=X+s*.581
        fixed(b.box('Track',(X+s*.667,BY+.656,Z-.596),(.068,1.235,.328),m['graphite'],.013))
        b.box('Gib',(X+.518*s,-5.289,Z-.596),(.07,.112,.304),m['oxide'],.008)
        b.box('Crosshead',(X+.435*s,-5.249,Z-.473),(.136,.162,.535),m['cast'],.015)
        b.box('Sill',(X+.327*s,-5.253,Z-.239),(.17,.146,.177),m['cast'],.012)
        for k in (-1,1):
            z=Z-.596+k*.111
            fixed(b.cyl('Way',(x,BY+.66,z),.026,1.254,m['turned'],'Y',.003))
            b.ring('Cartridge',(x,-5.29,z),.0263,.042,.109,m['wash'],n=36,bev=.002,axis='Y')
            for y in (-5.34,-5.239):
                b.ring('Excluder',(x,y,z),.0264,.043,.012,m['ink'],n=28,axis='Y')
            for y in (-6.452,-5.209):
                fixed(b.box('Rail socket',(x+.036*s,y,z),(.14,.035,.078),m['cast'],.005))
    # Four nested and bored stages. Front plunger is secured to gather plate.
    for i in range(N_STAGES):
        ob=fixed(b.ring('Traverse stage',(X,BY+.3,Z),.1175-.021*i,.137-.021*i,.51,
                  m['wash' if i else 'graphite'],n=52,bev=.004,axis='Y'))
        b.ring('V packing',(.245,0,0),.1175-.021*i,.145-.021*i,.016,m['oxide'],ob,40,.002)
        for f,d in ((base.SLIDE_START,0),(base.SLIDE_END,1)):
            ob.location.y=BY+.276+.012*i+base.STROKE/(N_STAGES-1)*i*d
            ob.keyframe_insert('location',index=1,frame=f)


def casting(b):
    m=b.m
    body=b.box('Bridge',(X,-5.115,4.382),(.598,.467,.66),m['graphite'],.028)
    b.cut(body,b.cyl('Actuator bore',(X,-5.112,Z),.153,.535,m['ink'],'Y',0,64))
    b.box('Gather plate',(X,-4.866,Z),(.338,.059,.384),m['cast'],.019)
    for s in (-1,1):
        a=X+s*.168
        rim=arc(P.y,P.z,.162,-88,44,24)
        yz=[(-5.28,4.052),(-4.96,4.052)]+rim+[(-4.69,4.735),(-5.257,4.735)]
        ob=b.slab('Cheek',a,a+s*.114,yz,m['cast'],.01)
        b.bore(ob,(a,P.y,P.z),.107,.35,72)
        b.ring('Line bore',(X+s*.236,P.y,P.z),.106,.157,.136,m['cast'],n=72,bev=.008)
        b.ring('Bush',(X+s*.233,P.y,P.z),.09526,.11,.148,m['bronze'],n=72,bev=.002)
    # A wiped forging under the signal. Limit paint losses to an exposed lip.
    # Broken oxide at the stepped shoulder of the upper abutment.
    upper=m['case'].copy()
    upper.name=PREFIX+'Shoulder black'
    f=Finish(upper)
    shade=f.picture(b.scuff,.598,(.35,.19,.76))
    base_color=f.p.inputs['Base Color'].links[0].from_socket
    f.out('Base Color',f.mix(f.remap(shade,.135,.61,0,.22),base_color,shared.linear('#878279')))
    f.layout()
    b.box('Upper abutment',(-2.249,-4.96,4.679),(.137,.546,.373),upper,.027)
    web=b.slab('Cutwater',-2.307,-2.23,[(-5.288,4.08),(-4.55,4.08),(-4.524,4.408),(-4.71,4.644),(-5.242,4.574),(-5.287,4.537)],m['cast'],.012)
    b.stamp(web,'C 402',(-2.307,-4.659,4.417),.0135,None,.014)
    plate=b.box('Signal plinth',base.PROOF,(.495,.125,.26),m['cast'],.015,rot=base.PROOF_ROT)
    plate.location+=plate.rotation_euler.to_matrix()@Vector((0,.061,0))
    for s in (-1,1):
        x=A.x+s*.104
        b.slab('Lower clevis lug',x-.024,x+.024,[(-5.326,4.098),(-5.326,3.839),(-5.277,3.79),(-5.194,3.816),(-5.173,4.088)],m['cast'],.012)
        b.ring('Clevis rim',(x,A.y,A.z),.052,.074,.057,m['wash'],n=48,bev=.003)

def loft(b,name,x,profile,yz,mats,par):
    """Axial interrupted chamfer, with different finishes on the flats.
    Each station gives offset from centre, edge setback and material index."""
    if sum(a*d-b*c for (a,b),(c,d) in zip(yz,yz[1:]+yz[:1]))<0: yz=yz[::-1]
    p=list(map(Vector,yz))
    normals=[]
    for a,u,c in zip(p[-1:]+p[:-1],p,p[1:]+p[:1]):
        t=(u-a).normalized()
        f=(c-u).normalized()
        normals.append(Vector((-t.y-f.y,t.x+f.x))/(1+t.dot(f)))
    v=[]
    faces=[]
    n=len(p)
    for j,(xx,d,idx) in enumerate(profile):
        for i,(a,u) in enumerate(zip(p,normals)):
            y,z=a+d*u
            v.append((x+xx,y,z))
            if j:
                k=(j-1)*n+i
                l=(j-1)*n+(i+1)%n
                faces.append((k,l,l+n,k+n))
    faces+=[tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))]
    ob=b.mesh(name,v,faces,mats[0],parent=par)
    for m in mats[1:]: ob.data.materials.append(m)
    for f in ob.data.polygons:
        if f.index>=len(faces)-2: break
        f.material_index=profile[f.index//n][2]
        # Interpolate along radiused sweeps, but retain the planar ground facet.
        f.use_smooth=True
    for e in ob.data.edges:
        if e.vertices[0]//n==e.vertices[1]//n: e.use_edge_sharp=True
        elif normals[e.vertices[0]%n].length>1.02: e.use_edge_sharp=True
    return ob

def bow_shape():
    # Thick web swept over the seat. Ground flats divide the overload section.
    p=bez([(-.741,-.163),(-.732,-.055),(-.584,.166),(-.481,.298)],15)
    p+=bez([p[-1],(-.399,.403),(-.26,.427),(-.082,.427)],20)[1:]
    p+=bez([p[-1],(.061,.427),(.202,.363),(.265,.235)],23)[1:]
    p+=bez([p[-1],(.279,.207),(.275,.16),(.252,.136)],9)[1:]
    p+=arc(0,0,O-.0008,32,190,N_SEAT)
    p+=bez([p[-1],(-.235,-.128),(-.428,-.282),(-.521,-.313)],18)[1:]
    p+=bez([p[-1],(-.651,-.356),(-.752,-.295),(-.741,-.163)],24)[1:-1]
    return [(Y+u,Z+v) for u,v in p]

def jaw(b):
    m=b.m
    hinge,par=b.pivot('Capture',P)
    for f in range(F_START,base.CATCH_S+1):
        pose(hinge,'rotation_euler',f,(tilt(f),0,0))
    # Liner clearance at every angle. q = pin - pivot in YZ, v points
    # from the closed pin to any liner point. Rotation by theta increases
    # squared radius by 2[(1-cos theta) q.(q+v) + sin theta det(q,v)].
    # Both terms are nonnegative for theta = 0..57 deg, v at 32..190 deg
    # and |v| <= .212. At 0 deg, facet apothem I cos(.5 deg) > .1796.
    # The toe stops 76 mm short of the car's 3.471 m shoe root.
    profile=[(-.136,.023,2),(-.134,.018,1),(-.117,.002,1),(-.112,0,0),
             (.112,0,1),(.117,.002,1),(.134,.018,2),(.136,.023,0)]
    ob=loft(b,'Forged bow',X,profile,bow_shape(),[m['forging'],m['turned'],m['wash']],par)
    b.bore(ob,P,.096,.38,88)
    # Bored relief between the two fields of stress. Chamfered mouth.
    window=[(-.534,.085),(-.412,.263),(-.345,.325),(-.198,.348),
            (-.185,.304),(-.29,.191),(-.354,.053),(-.40,-.006),(-.506,.012)]
    window=blendcorners([(Y+u,Z+v) for u,v in window],.045,6)
    b.cut(ob,b.slab('Core print',X-.23,X+.23,window,m['ink'],0,par))
    for s in (-1,1):
        # a narrow raised ring at the mouth of the cast relief
        p=[(.129,-.012,0),(.136,-.012,1),(.14,-.008,0),(.14,.0004,1),(.137,.003,0),(.129,.003,0)]
        # no caps across the opening
        lip=loft(b,'Core edge',X*s,p,window,[m['track'],m['turned']],par)
        import bmesh
        bm=bmesh.new()
        bm.from_mesh(lip.data)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm,geom=[bm.faces[-1],bm.faces[-2]],context='FACES_ONLY')
        bm.to_mesh(lip.data)
        bm.free()
        if s<0: lip.scale.x=-1
    b.stamp(ob,'D360 B',(X-.136,Y-.066,Z+.358),.030,par,.018)
    bearing(b,par)
    linkage(b,par)
    wear(b,par)

def bearing(b,par):
    m=b.m
    # Inner lining overstands forging, side shoulders fitted to dowelled face.
    sec=[(-.153,.199),(-.151,.209),(-.143,.212),(.143,.212),(.151,.209),(.153,.199),
         (.153,.185),(.148,I),(-.148,I),(-.153,.185)]
    ring=b.turn('Nickel insert',base.SW,sec,m['ground'],par,N_SEAT,span=(32,190))
    ring.data.materials.append(m['bronze'])
    ring.data.materials.append(m['wash'])
    for f in ring.data.polygons:
        if f.index%10 in (5,9): f.material_index=1
        if f.index%10 in (0,4): f.material_index=2
    for s in (-1,1):
        b.ring('Insert shoulder',(X+s*.141,Y,Z),.203,.226,.012,m['turned'],par,N_SEAT,.001,span=(33,189))
        b.ring('Lube channel',(X+s*.147,Y,Z),.214,.2163,.00055,m['oil'],par,N_SEAT,0,span=(33.7,188))
    b.ring('Relief at back',(X-.136,Y,Z),.227,.231,.0013,m['ink'],par,N_SEAT,0,span=(38,185))
    collar(b,par)
    for a,stop in [(45,64),(69,105),(111,144),(149,163)]:
        b.ring('Witness',(X-.13819,Y,Z),.260,.285,.00045,m['lug'],par,40,0,span=(a,stop))
    for i,a in enumerate(LINER_STUD_ANGLES):
        y,z=arc(Y,Z,.249,a,a,1)[0]
        b.cyl('Pad',(X-.139,y,z),.021,.003,m['oxide'],'X',.001,36,par)
        socket(b,(X-.1405,y,z),.0155,par,'turned' if i!=2 else 'wash',i*.38)
    for i,a in enumerate((49,94,131,171)):
        y,z=arc(Y,Z,.2198,a,a,1)[0]
        socket(b,(X-.147,y,z),.0041,par,'wash',a)
    y,z=arc(Y,Z,.297,51,51,1)[0]
    b.ring('Index transfer',(X-.138,y,z),.005,.009,.0014,m['ink'],par,24,0)
    b.slab('Shoulder key',X-.121,X+.121,
            [(Y+q,Z+w) for q,w in [(-.214,-.038),(-.183,-.032),(-.190,-.059),(-.220,-.07)]],
            m['track'],.003,par)

def swipe(b,name,mat,par,x,path,width,rng,breakup=.5):
    """Fretting along a contact path, tapered and ragged on both margins.
    An axial strip sits a few hundredths of a millimetre above a worked flat."""
    v=[];f=[]
    pts=list(map(Vector,path))
    for i,p in enumerate(pts):
        d=(pts[min(len(pts)-1,i+1)]-pts[max(i-1,0)]).normalized()
        n=Vector((-d.y,d.x))
        u=i/(len(pts)-1)
        for sign in (-1,1):
            w=width*sign*.5*max(.03,sin(pi*u))**.6
            w*=1+breakup*rng.uniform(-1,1)
            q=p+w*n
            v.append((x,q.x,q.y))
        if i: f.append((2*i-2,2*i-1,2*i+1,2*i))
    vs,fs=b.marks.setdefault((par,mat,name),([],[]))
    fs.extend(tuple(i+len(vs) for i in face) for face in f)
    vs.extend(v)

def scar(b,name,ma,par,p,h,w,angle,rng):
    x,y,z=p
    delta=Vector((cos(angle),sin(angle)))
    a,c=Vector((y,z))-h*delta*.5,Vector((y,z))+h*delta*.5
    return swipe(b,name,ma,par,x,[a.lerp(c,i/12) for i in range(13)],w,rng,.82)

def wear(b,par):
    m=b.m
    rng=random.Random(SEED+13)
    # A crescent of polished bronze is heaviest on the trailing shoulder.
    m['glaze']=shared._finish(b.mat('Burnished bronze','#CFA874',.66,.285),(1,1,3),.34)
    for a,c,r,w,key in [(79,177,.190,.0035,'glaze'),(119,157,.194,.0012,'rub'),
                         (128,170,.186,.00086,'turned'),(141,184,.193,.00079,'oil')]:
        swipe(b,'Load burnish',key,par,X-.15312,arc(Y,Z,r,a,c,92),w,rng,.45)
    # Score marks from changing the inserts. Small nicks along the outer paint edge.
    # Bronze smear thins out into a few bright broken lines by the pin.
    lines=random.Random(739)
    for j in range(27):
        a=lines.uniform(91,165)
        r=lines.uniform(.1857,.1962)
        swipe(b,'Bronze wipe',lines.choice(['rub','glaze','ground','wash','turned']),par,X-.15314-.000003*j,
             arc(Y,Z,r,a,min(187,a+lines.uniform(7,39)),29),lines.uniform(.00026,.00133),lines,.79)
    for angle,sense in [(97,-1),(138,1)]:
        for j in range(10):
            t=radians(angle+rng.uniform(-3.1,2.3))
            r=(.261 if sense==-1 else .284)+rng.uniform(-.002,.002)
            p=X-.13848-rng.random()*.00008,Y+r*cos(t),Z+r*sin(t)
            scar(b,'Flaked ochre','nick' if j%4 else 'wash',par,p,rng.uniform(.002,.019),
                   rng.uniform(.00052,.0065),t+pi*.47+rng.uniform(-.27,.24),rng)
    for j in range(5):
        p=X-.13621,Y-.118+.009*j,Z+.338-.003*j+rng.random()*.004
        scar(b,'Installer skid','nick' if j%2 else 'rub',par,p,rng.uniform(.009,.039),
             rng.uniform(.00034,.00096),.194+rng.uniform(-.06,.057),rng)
    for j in range(13):
        t=radians(136+rng.uniform(-6,6))
        r=.268+rng.uniform(-.011,.03)
        scar(b,'Tool skip','alloy' if j%3 else 'oxide',par,
             (X-.13861,Y+cos(t)*r,Z+sin(t)*r),rng.uniform(.006,.029),rng.uniform(.00018,.00059),
             -.43+rng.uniform(-.12,.08),rng)
    # Matched scratches let a fitter check whether the liner shifted.
    for a in (114,115):
        y,z=arc(Y,Z,.280,a,a,1)[0]
        b.box('Datum cut',(X-.13854,y,z),(.0004,.00115,.043),m['turned' if a==114 else 'oxide'],
              .00013,rot=(radians(a-90),0,0),parent=par)
    for i,a in enumerate(LINER_STUD_ANGLES):
        u,v=arc(Y,Z,.249,a,a,1)[0]
        for k in range(6):
            t=lines.uniform(0,332)
            swipe(b,'Pad wear',lines.choice(['dull','turned','oxide','oil']),par,X-.13852-k*.000009,
                  arc(u,v,.021+lines.random()*.0023,t,t+lines.uniform(9,54),12),lines.uniform(.00032,.00167),lines)
    for a in (103,133,159):
        y,z=arc(Y,Z,.297,a,a,1)[0]
        b.ring('Witness prick',(X-.13833,y,z),.0019,.0034,.0006,m['wash'],par,21,.00026)
        b.cyl('Punch',(X-.13846,y,z),.0019,.0006,m['oxide'],'X',.00012,20,par)
    # Edges polished by service gloves on the stationary cheek.
    for j in range(8):
        a=-4.551+rng.uniform(-.008,.008)
        path=bez(((a,4.34),(a-.001,4.393),(a-.092,4.489),(a-.119,4.545)),48)
        swipe(b,'Finger track','dull',None,-2.30708-j*.00001,path,rng.uniform(.00043,.0034),rng,.89)
    for j in range(8):
        u=-4.496+rng.uniform(-.017,.017)
        v=4.477-(u+4.496)*1.03+rng.uniform(-.008,.008)
        scar(b,'Slip','rub',None,(-2.28207,u,v),rng.uniform(.004,.02),rng.uniform(.00043,.0015),-.79,rng)

def pivot_detail(b,par,x,y,z,r,j):
    """Avoid the impression of a printed dial. Spanner seats have taken
    most of the blows. Grease gathers behind the rolled lip of the bush."""
    rng=random.Random(940+j)
    m=b.m
    for a in (204-12*j,24-12*j):
        u,v=arc(y,z,r*.642,a,a,1)[0]
        for k in range(11):
            t=rng.uniform(55,320)
            swipe(b,'Plug track',rng.choice(['dull','wash','oxide','rub']),par,x-.0002-k*.000005,
                arc(u,v,r*rng.uniform(.115,.159),t,t+rng.uniform(24,86),12),r*rng.uniform(.005,.015),rng)
        for k in range(5):
            t=radians(a+79+rng.uniform(-24,9))
            scar(b,'Spanner skip','dull' if k%3 else 'rub',par,
                (x-.00028-k*.00002,u+.174*r*cos(t),v+.174*r*sin(t)),
                r*rng.uniform(.062,.168),r*rng.uniform(.004,.014),t,rng)
    for k in range(19 if j==0 else 8):
        theta=rng.uniform(155,287)
        swipe(b,'Bush face',rng.choice(['wash','oil','oxide','turned','dull']),par,x-.00051-k*.000011,
             arc(y,z,r*rng.uniform(.367,.419),theta,theta+rng.uniform(5,75),22),r*rng.uniform(.005,.023),rng)
    # Snap ring polished by pliers. Witness paint is pressed into the
    # graduations and abraded along its exposed edge.
    for k in range(17 if j==0 else 5):
        theta=CLIP_GAPS[j]+rng.choice([-1,1])*rng.uniform(9,35)
        swipe(b,'Snap ring',rng.choice(['dull','wash','rub','turned']),par,x+.01238-k*.000004,
             arc(y,z,r+rng.uniform(.001,.009),theta,theta+rng.uniform(2,8),12),rng.uniform(.00045,.0014),rng)
    for k in range(13):
        v=z+.773*r+r*rng.gauss(0,.046)
        scar(b,'Witness wax',rng.choice(['rub','wash','dull']),par,
             (x-.00118-k*.000008,y+rng.gauss(-.0029,.0013),v),rng.uniform(.001,.0042),rng.uniform(.00038,.00123),-.27,rng)
    if j: return
    for k in range(30):
        a=rng.uniform(0,320)
        swipe(b,'Lathe streak',rng.choice(['rub','wash','ground','dull']),par,
             x-.00019-k*.000008,arc(y,z,r*rng.uniform(.823,.92),a,a+rng.uniform(9,46),21),rng.uniform(.00024,.00076),rng)
    for i in range(13):
        q=4.355+rng.gauss(0,.0035)
        scar(b,'Lock chatter',rng.choice(['nick','rub','wash','oxide']),par,(X-.34622-i*.00001,
            P.y-.039+rng.gauss(0,.006),q),rng.uniform(.004,.022),rng.uniform(.00033,.00124),-.036,rng)
    for j in range(3):
        u=P.y-.027-.004*j
        b.box('Engagement witness',(X-.34617,u,4.361),(.0006,.0021,.022),m['oxide' if j else 'wash'],.00021,parent=par)
    # Little remnants of lapping compound on the arm stop under the die.
    for k in range(23):
        u=-4.451+rng.gauss(0,.006)
        scar(b,'Pull arm wear',rng.choice(['nick','wash','oxide','rub']),par,
             (X-.35223-k*.000007,u,4.064+rng.gauss(0,.007)),rng.uniform(.003,.017),
             rng.uniform(.00037,.0011),.311+rng.uniform(-.09,.1),rng)

def journals(b,ob,x,y,z,r,par,j):
    m=b.m
    rng=random.Random(SEED+10+j)
    # Spanner pair drilled through the face, with a bright lip and visible dark
    # bottom. Countersinks different from the surrounding turned finish.
    for a in [204-12*j,24-12*j]:
        u,v=arc(y,z,r*.642,a,a,1)[0]
        b.bore(ob,(x+.003,u,v),r*.096,.026,32)
        b.ring('Lead in',(x-.0001,u,v),r*.093,r*.112,.00073,m['turned'],par,36,.00034)
        b.cyl('Blind well',(x+.0138,u,v),r*.094,.001,m['oxide'],'X',.00025,32,par)
    for i in range(5):
        b.ring('Extractor thread',(x+.014+i*.0032,y,z),r*.269,r*.31,.002,m['wash'],par,42,.0008)
    # Oil at the inside lip, bright where gauged
    for j2 in range(4):
        swipe(b,'Bright crescent','wash' if j2<3 else 'turned',par,x-.00009-j2*.00003,
              arc(y,z,r*(.396+j2*.016),-18+j2*18,80+j2*10,39),.0013,rng)
    b.ring('Drive graduation',(x,y,z),r*.71,r*.743,.0005,m['wash'],par,48,0,span=(84,167))
    for i in range(7):
        t=91+i*12
        a,c=arc(y,z,r*.741,t,t,1)[0]
        b.box('Tick',(x-.00031,a,c),(.00065,.011 if i%3==0 else .006,.00174),m['oxide'],.00024,
              rot=(radians(t),0,0),parent=par)
    for i in range(3 if j==0 else 1):
        scar(b,'Edge polish','rub' if i%2 else 'nick',par,
             (x-.00036,y-r*(.435-j*.814)+i*.0024,z-r*.417-i*.002),
             r*rng.uniform(.09,.225),.00066,rng.uniform(-.8,-.72)+j*.96,rng)
    if j==0:
        b.mark('Heat','14  /  S',(x-.00043,y+.004,z-.056),.012,m['oxide'],par,roll=.024)
        for i in range(3):
            scar(b,'Spent indicator','rub',par,(x-.00118,y+.005-i*.0017,z+r*.825),
                 r*.058,.00099,1.327,rng)

def linkage(b,par):
    m=b.m
    # Bell crank and wrist eye. The stroke is supplied at the short arm.
    front=arc(P.y,P.z,.111,165,-12,28)+arc(R.y,R.z,.073,-11,-193,28)
    arm=b.slab('Pull lever',X-.351,X-.309,front,m['wash'],.005,par)
    for p,r in ((P,.095),(R,.049)):
        b.bore(arm,(X-.33,p.y,p.z),r,.096,60)
    b.slab('Tooth',X-.346,X-.31,[(P.y-.056,P.z+.087),(P.y+.035,P.z+.092),
        (P.y+.007,P.z+.152),(P.y-.056,P.z+.152)],m['turned'],.003,par)
    for i,(x,p,rad,length) in enumerate(((X-.371,P,.095,.703),(X-.371,R,.049,.211))):
        y,z=p.y,p.z
        b.ring('Bearing cap',(X-.331,y,z),rad,rad+.016,.044,m['wash'],par,64,.003)
        b.cyl('Pivot seat',(x+length-.004,y,z),rad+.008,.014,m['oxide'],'X',.004,48,par)
        prof=[(0,.927*rad),(.005,rad),(.011,rad),(.012,rad-.004),(.018,rad-.004),
              (.019,rad),(length,rad),(length,.30*rad),(.006,.30*rad),(0,.369*rad)]
        ob=b.turn('Hollow gudgeon',(x,y,z),prof,m['face'],par,84)
        b.ring('Bore insert',(x+.01,y,z),.249*rad,.303*rad,.012,m['oxide'],par,56,.001)
        gap=CLIP_GAPS[i]
        b.ring('Circlip',(x+.015,y,z),rad-.004,rad+.012,.005,m['oxide'],par,72,.001,span=(gap+7,gap+353))
        for a in (gap+7,gap-7):
            u,v=arc(y,z,rad+.011,a,a,1)[0]
            b.ring('Clip eye',(x+.015,u,v),.0031,.0071,.005,m['wash'],par,24,.0005)
            b.cyl('Pliers seat',(x+.0174,u,v),.0031,.0011,m['ink'],'X',.0002,24,par)
        for r in (.49,.792):
            b.ring('Chase',(x,y,z),rad*r,rad*r+.001,.0005,m['wash'],par,56,0)
        journals(b,ob,x,y,z,rad,par,i)
        pivot_detail(b,par,x,y,z,rad,i)
        b.box('Moving index',(x-.0003,y+.001,z+rad*.801),(.0016,.009,.038 if i==0 else .018),m['ivory'],.0004,parent=par)
    b.slab('Grind on arm',X-.352,X-.35,blendcorners([(-4.49,4.145),(-4.435,4.127),(-4.447,4.041),(-4.515,4.061)],.016),m['track'],.0007,par)

def ram(b):
    axis=b.empty('Cylinder axis',A)
    tip=b.empty('Gland follower',(0,0,0),axis)
    for f in range(F_START,base.CATCH_S+1):
        d=wrist(f)-A
        pose(axis,'rotation_euler',f,(atan2(d.z,d.y),0,0))
        pose(tip,'location',f,(0,d.length,0))
    cylinder(b,axis,tip)
    feeds(b,axis)

def cylinder(b,axis,tip):
    m=b.m
    # The cylinder rides on a bushed cross trunnion below the carriage.
    b.cyl('Clevis pivot',A,.052,.266,m['wash'],'X',.004,48)
    b.ring('Rear eye',ZERO,.0523,.073,.144,m['oxide'],axis,60,.006)
    b.box('Trunnion bridge',(0,.086,0),(.14,.043,.112),m['cast'],.015,parent=axis)
    b.cyl('Pull cylinder',(0,.326,0),.092,.406,m['cast'],'Y',.009,64,axis)
    for i,s in enumerate((-1,1)):
        b.cyl('Actuator pivot cap',A+Vector((.134*s,0,0)),.061,.012,m['track'],'X',.004,44)
        for j in (-1,1):
            b.cyl('Tie bolt',(.079*s,.306,.060*j),.0065,.365,m['wash'],'Y',.001,18,axis)
            b.cyl('Tie nut',(.079*s,.498,.060*j),.012,.02,m['turned'],'Y',.001,6,axis)
    for t,r,h,ma in [(.128,.109,.040,'wash'),(.166,.093,.015,'oxide'),(.478,.11,.046,'oxide'),
                     (.51,.088,.03,'wash'),(.531,.082,.023,'turned'),(.548,.072,.024,'wash')]:
        b.cyl('Gland',(0,t,0),r,h,m[ma],'Y',.0021,72,axis)
    for j,t in enumerate((.543,.558,.566)):
        r=(.075,.069,.063)[j]
        b.cyl('Wiper groove',(0,t,0),r,.006,m['oxide'],'Y',.0013,72,axis)
        b.ring('Old oil',(0,t+.0032,0),r-.004,r+.0005,.0015,m['oil'],axis,54,.00043,'Y',span=(8+17*j,305+12*j))
    b.ring('Rod wiper',(0,.573,0),.0439,.060,.023,m['rubber'],axis,72,.002,'Y')
    b.ring('Wiper lock',(0,.574,0),.059,.065,.007,m['bronze'],axis,72,.001,'Y')
    b.cyl('Chrome ram',(0,-.321,0),.044,.518,m['ground'],'Y',.003,96,tip)
    b.cyl('Rod shoulder',(0,-.087,0),.056,.065,m['wash'],'Y',.006,56,tip)
    b.cyl('Clevis locknut',(0,-.122,0),.055,.024,m['track'],'Y',.0024,6,tip)
    for j in range(5):
        b.ring('Thread',(0,-.134-.0026*j,0),.0438,.0457,.0017,m['turned'],tip,48,.0006,'Y')
    b.ring('Wrist eye',ZERO,.0493,.076,.116,m['oxide'],tip,64,.006)
    for j in (-1,1):
        b.ring('Wrist washer',(.059*j,0,0),.0493,.067,.01,m['bronze'],tip,52,.0016)

def fitting(b,par,p,idx):
    m=b.m
    # Local X points into the actuator. Hose starts at the outside of the crimp.
    x,y,z=p
    for t,r,l,ma,n in ((-.004,.027,.019,'track',36),(-.018,.023,.016,'turned',6),
                       (-.03,.016,.017,'bronze',32),(-.043,.019,.016,'wash',6),
                       (-.058,.013,.024,'ink',32)):
        ob=b.cyl('Swivel',(x+t,y,z),r,l,m[ma],'X',.0015,n,par)
        if n==6:
            for f in ob.data.polygons: f.use_smooth=False
    b.turn('Swage',(x-.066,y,z),[(-.018,.013),(-.015,.015),(-.007,.015),(-.006,.014),
          (-.003,.014),(-.002,.015),(.003,.015),(.004,.014),(.007,.014),(.009,.015),(.015,.015),
          (.018,.013),(.018,.009),(-.018,.009)],m['turned'],par,36)
    b.cyl('Fluid band',(x-.081,y,z),.014,.006,m['ochre' if idx else 'oxide'],'X',.0006,36,par)
    return Vector((x-.081,y,z))

def feed_jacket(j,t):
    # Shallow angled weave ridges on a woven pressure jacket. Moulded strain
    # relief ribs at each crimp blend back into the free span.
    n=min(j,HOSE_STEPS-j)
    weave=.00017*cos(2.17*j+7*t)*cos(1.49*j-5*t)
    boot=.00155*(1-smooth((n-5)/18))*(.764+.236*cos(1.68*n))
    binding=.00154 if 105<=j<=123 else 0
    binding+=.00063 if j in (105,107,120,122) else 0
    return .01040+boot+weave+binding

def line_points(p0,p1,length,f):
    # A hose is almost inextensible. Solve for the two control arms at each
    # sampled pose and key the mesh, with a little lateral overrun at the stop.
    lo,hi=.015,.281
    u=max(0.,f-base.CATCH_S+3)
    overrun=.00421*sin(u*.743)*math.exp(-u*.193) if u<19 else 0
    for _ in range(15):
        a=(lo+hi)*.5
        q=p0+Vector((-a,.013+overrun,-.018))
        r=p1+Vector((-a*.85,-.012+overrun,-.018))
        pts=bez((p0,q,r,p1),21)
        s=sum(math.dist(x,y) for x,y in zip(pts,pts[1:]))
        if s<length: lo=a
        else: hi=a
    return bez((p0,q,r,p1),HOSE_STEPS)

def feeds(b,axis):
    m=b.m
    m['tape_boot']=shared._finish(b.mat('Jack boot','#AE995F',.22,.51),(1,1,3),.27)
    for idx in range(N_HOSES):
        u=.432-idx*.089
        dest=(-2.321,-4.661-.094*idx,4.126)
        b.box('Port block',(-.087,u,0),(.03,.059,.052),m['track'],.005,parent=axis)
        b.box('Manifold',(-2.308,dest[1],dest[2]),(.034,.058,.061),m['wash'],.005)
        start=fitting(b,axis,(-.101,u,0),idx)
        end=fitting(b,b.root,dest,idx)
        def route(f):
            d=wrist(f)-A
            p=A+Matrix.Rotation(atan2(d.z,d.y),3,'X')@start
            return line_points(p,end,.338+.026*idx,f)
        pts=route(F_START)
        hose=b.tube('Pressure hose' if idx else 'Return hose',pts,feed_jacket,m['oxide' if idx else 'track'],n=HOSE_SIDES)
        # Wrapped chafe guard and heat-fused circuit stripes at crimp.
        for key in ('case','wash','rub' if idx else 'tape_boot','ochre'): hose.data.materials.append(m[key])
        for poly in hose.data.polygons:
            j=poly.index//HOSE_SIDES
            if 104<=j<124:
                poly.material_index=1 if idx else 2
                if j in (106,107,120):poly.material_index=3
                if j in ((111,112,115,116) if idx else (116,117)):poly.material_index=4 if idx else 1
        # Neighbouring absolute poses crossfade linearly, so the service loops
        # still match their ferrules when motion blur samples between frames.
        hose.shape_key_add(name='Neutral')
        hose.data.shape_keys.name=PREFIX+'Flex'
        ff=list(range(F_START,base.CATCH_S+11))+[base.CATCH_S+16]
        for j,f in enumerate(ff[1:],1):
            k=hose.shape_key_add(name='Bow %d'%f,from_mix=False)
            verts,_=sheath(route(f),feed_jacket,HOSE_SIDES)
            k.data.foreach_set('co',[v for p in verts for v in p])
            for w,t in [(0,ff[j-1]),(1,f)]+([(0,ff[j+1])] if j+1<len(ff) else []):
                k.value=w
                k.keyframe_insert('value',frame=t)
        for fc in hose.data.shape_keys.animation_data.action.fcurves:
            for key in fc.keyframe_points:key.interpolation='LINEAR'

def pilot_detail(b,o,follower,y,flagframe):
    m=b.m
    rng=random.Random(1201)
    # Wear on the moving sleeve. Split compression collet, grease pushed up
    # along the lower stem, paired anti-rotation skids at the sides of the flag.
    for i in (-1,1):
        u=y+.069*i
        b.box('Guide slot',(-2.4074,u+.0037*i,4.406),(.00081,.00133,.18),m['oxide'],.00028)
        for j in range(21):
            w=rng.uniform(-.004,.004)
            z=rng.choice((4.327,4.44,4.469))+rng.uniform(-.012,.016)
            scar(b,'Pilot guide score',rng.choice(['oil','wash','nick']),None,
                 (-2.40759-j*.000004,u+w,z),rng.uniform(.009,.042),rng.uniform(.0004,.0014),
                 pi*.5+rng.uniform(-.008,.008),rng)
        b.box('Flag shoe',(-.003,i*.054,0),(.017,.009,.046),m['bronze' if i<0 else 'wash'],.002,parent=o)
        for j in (1,-1):
            b.box('Wear land',(-.0111,i*.054,j*.017),(.003,.0091,.006),m['ground'],.0007,parent=o)
        # Positive stop under each shoulder, gapped in the upper position.
        b.box('Bumper',(-2.39,u-.021*i,4.304),(.048,.017,.023),m['oxide'],.0032)
        b.box('Stop wafer',(-2.394,u-.021*i,4.314),(.029,.017,.0033),m['bronze'],.0008)
        socket(b,(-2.4205,y+.052*i,4.253+.003*i),.0085,finish='wash' if i>0 else 'turned',angle=i*.286)
        for k in (range(3) if i>0 else ()):
            b.ring('Pilot wiper',(-2.397,y,4.303+.003*k),.022,.0244,.002,m['oil' if k!=2 else 'wash'],None,28,0,'Z',span=(25+i*30,198+i*60))
        b.ring('Rivet set',(-.022,.036*i,.008),.0036,.00505,.00058,m['oxide'],flagframe,20,0)
        b.cyl('Peen',(-.023,.036*i,.008),.00158,.00032,m['turned'],'X',.0001,14,flagframe)
        b.ring('Upper collar',(0,0,-.037+i*.0016),.011,.0175,.0022,m['bronze' if i<0 else 'wash'],o,28,.0004,'Z')
    for k in range(4):
        b.ring('Stem shank',(0,0,.032-k*.0032),.0148,.01535,.0011,m['oil' if k!=2 else 'turned'],follower,30,0,'Z',span=(13+k*6,288))
    # Mortise seam in the base, cut from the left.
    for key,w,x in [('oil',.0014,-2.42063),('turned',.00059,-2.42072)]:
        b.box('Split gland',(x,y,4.277-.00048*(key=='turned')),(.00036,.127,w),m[key],.00014)
    # Flag has taken a tool to one corner. Small chatter nicks across transfer.
    for j in range(11):
        u=rng.uniform(.037,.046)
        scar(b,'Flag chip',rng.choice(['wash','dull','rub','nick']),flagframe,
             (-.02156-.00001*j,u,.028+(u-.042)*-.63+rng.gauss(0,.0017)),
             rng.uniform(.001,.006),rng.uniform(.00068,.0024),-.653,rng)
    for j in range(19):
        scar(b,'Flag edge',rng.choice(['rub','nick','ivory','wash']),flagframe,
             (-.02179-.000004*j,rng.choice([-.027,.029])+rng.gauss(0,.004),-.023+rng.gauss(0,.0024)),
             rng.uniform(.001,.005),rng.uniform(.0003,.0014),rng.uniform(-.3,.1),rng)
    for j in range(18):
        scar(b,'Gland grease','dull' if j%3 else 'wash',None,(-2.42069-j*.000007,
             y+rng.gauss(0,.008),4.29+rng.uniform(-.006,.002)),
             rng.uniform(.002,.012),rng.uniform(.001,.0026),1.61+rng.gauss(0,.19),rng)

def dog_detail(b,d,z):
    m=b.m
    rng=random.Random(8743)
    # The bright, exposed flag is sheared at the lip seal.
    for i in range(25):
        y=rng.gauss(.045,.004) if i<10 else rng.uniform(-.007,.05)
        scar(b,'Witness loss',rng.choice(['rub','turned','nick','wash']),d,(-.02096-i*.000004,y,
            rng.choice([.014,.010,-.009,-.015])+rng.uniform(-.002,.002)),
            rng.uniform(.0015,.012),rng.uniform(.00028,.0017),rng.uniform(-.045,.04),rng)
    for i in range(5):
        scar(b,'Worn dog','wash' if i%2 else 'turned',d,(-.02116-i*.00002,.022,-.006+.006*i),
            rng.uniform(.037,.068),rng.uniform(.00031,.00062),.012,rng)
    b.box('Travel line',(-.02103,.034,0),(.00038,.0027,.036),m['ink'],.00018,parent=d)
    # Flat shoe and two retained gibs at the ends of the cassette.
    for i in (-1,1):
        b.box('Gib',(-2.366,-4.676,z+.033*i),(.004,.113,.0043),m['wash'],.001)
        b.box('Dog seal',(-2.365,-4.578,z+.021*i),(.004,.018,.014),m['oxide'],.0015)
        b.cyl('Pin shoulder',(-2.367,-4.578,z+.021*i),.0046,.0028,m['turned'],'X',.0004,20)
        b.cyl('Pin centre',(-2.3685,-4.578,z+.021*i),.0019,.00091,m['oxide'],'X',.00027,12)
        for j in range(8):
            a=rng.uniform(96,278)
            swipe(b,'Service marks','oil' if j%3 else 'rub',None,-2.37615-j*.000008,
                arc(-4.676+.04*i,z,rng.uniform(.011,.015),a,a+rng.uniform(14,87),17),rng.uniform(.0004,.0015),rng)
    # A low contrast struck triangle follows the travel direction.
    b.slab('Lock direction',-2.37612,-2.3764,[(-4.667,z),(-4.682,z+.009),(-4.682,z-.009)],m['oxide'])
    for j in range(9):
        scar(b,'Tool drag',rng.choice(['turned','rub','wash']),None,
             (-2.37611-j*.00001,-4.672+rng.gauss(0,.005),z-.017+rng.gauss(0,.002)),
             rng.uniform(.009,.037),rng.uniform(.00028,.001),-.087+rng.uniform(-.13,.09),rng)

def pilot(b):
    m=b.m
    y=-4.855
    # Pilot frame stands proud on a pair of gauge shims.
    for j,theta in enumerate((.023,-.009)):
        b.box('Gauge shim',(-2.3085-j*.0036,y,4.402),(.0048,.243,.31),m['bronze' if j else 'track'],.0008,rot=(theta,0,0))
    plate=b.box('Interlock back',(-2.335,y,4.402),(.041,.24,.317),m['cast'],.014)
    b.cut(plate,b.cyl('Stop bore',(-2.331,-4.77,4.357),.0147,.19,m['cast'],'Y',0,40))
    for i in (-1,1):
        for k in (-1,1):
            u=y+.097*i
            z=4.402+.132*k
            b.bore(plate,(-2.351,u,z),.007,.033,24)
            b.ring('Tapped boss',(-2.356,u,z),.0068,.012,.006,m['wash'],n=32,bev=.0007)
            b.cyl('Thread root',(-2.337,u,z),.0069,.003,m['ink'],'X',.0006,28)
            for j in range(5):
                b.ring('Tap crest',(-2.356+j*.002,u,z),.0058,.007,.00095,m['turned'],n=20,bev=0)
    b.box('Pilot well',(-2.362,y,4.411),(.027,.146,.268),m['case'],.009)
    for i in (-1,1):
        u=y+i*.069
        b.box('Plunger guide',(-2.379,u,4.411),(.053,.023,.251),m['track'],.004)
        b.box('Glide rail',(-2.405,u,4.404),(.005,.012,.193),m['turned'],.002)
        for k in (-1,1):
            socket(b,(-2.405,u,4.41+.111*k),.0067,angle=i+k)
        for k in range(3):
            b.box('Stop index',(-2.408,u,4.468+.011*k),(.0006,.012,.002),m['ivory'],.0002)
    # The foot of the flag telescopes into the well. No shaft below the grip.
    boss=b.box('Plunger base',(-2.39,y,4.262),(.061,.142,.071),m['track'],.006)
    b.cut(boss,b.cyl('Stem bore',(-2.397,y,4.261),.016,.105,m['oxide'],'Z',0,44))
    b.ring('Stem bushing',(-2.397,y,4.3),.016,.024,.018,m['oxide'],n=40,bev=.002,axis='Z')
    b.ring('Felt',(-2.397,y,4.31),.016,.022,.005,m['bronze'],n=40,axis='Z')
    o=b.empty('N indicator',(-2.397,y,4.433))
    follower=b.empty('Pilot stage',(-2.397,y,4.433))
    b.cyl('Pilot stem',(0,0,-.068),.012,.074,m['turned'],'Z',.001,40,o)
    b.ring('Telescoping stem',ZERO,.0123,.015,.080,m['track'],follower,40,.001,'Z')
    b.ring('Packing',(0,0,.039),.0123,.01565,.007,m['alloy'],follower,40,.0007,'Z')
    b.box('Flag carrier',(.005,0,0),(.024,.112,.071),m['oxide'],.005,parent=o)
    flag=b.box('Semaphore',(-.01,0,0),(.023,.095,.071),m['ivory'],.004,parent=o)
    b.mark('North index','N',(-.0216,0,.004),.060,m['ink'],o)
    b.box('Pilot stripe',(-.0216,0,-.023),(.00025,.073,.0054),m['ochre'],.0001,parent=o)
    for k in (-1,1):
        b.cyl('Peened stud',(-.022,.036*k,.008),.0039,.002,m['wash'],'X',.0006,20,o)
    flagframe=b.empty('Flag rail',ZERO,o)
    flagframe.rotation_euler.x=radians(-1.28)
    for ob in list(o.children):
        if ob.name.split('.')[0][5:] in ('Semaphore','North index','Pilot stripe','Peened stud'):ob.parent=flagframe
    b.cut(flag,b.box('Shear',(-.018,.048,.035),(.018,.0067,.009),m['wash'],rot=(.63,0,0),parent=flagframe))
    pilot_detail(b,o,follower,y,flagframe)
    for f,h in ((base.CATCH_N-7,4.35),(base.CATCH_N-4,4.393),(base.CATCH_N,4.479)):
        o.location.z=h
        o.keyframe_insert('location',index=2,frame=f)
        follower.location.z=4.270+(h-4.35)*.5736
        follower.keyframe_insert('location',index=2,frame=f)
    dog(b)

def dog(b):
    m=b.m
    # A spring-loaded stop engages the square trailing face of the rotating tooth.
    x,z=-2.331,4.357
    d=b.empty('Safety dog',(x,-4.67,z))
    b.box('Locking bar',(0,0,0),(.041,.143,.044),m['turned'],.003,parent=d)
    b.box('Dog witness',(-.0206,.021,0),(.0006,.068,.036),m['ochre'],.0002,parent=d)
    b.box('Toe',(.0,.067,0),(.043,.009,.048),m['wash'],.0017,parent=d)
    b.cyl('Lock spring spindle',(0,-.129,0),.014,.171,m['ground'],'Y',.002,36,d)
    for f,y in ((base.CATCH_S,-4.646),(base.PROVED-2,-4.53761)):
        d.location.y=y
        d.keyframe_insert('location',index=1,frame=f)
    body=b.box('Bolt cassette',(-2.334,-4.676,z),(.068,.151,.083),m['graphite'],.008)
    b.box('Slide face',(-2.37,-4.676,z),(.012,.116,.063),m['track'],.003)
    for i in (-1,1):
        socket(b,(-2.376,-4.676+.04*i,z),.009,angle=.22*i)
    guide=b.box('Toe guide',(-2.334,-4.588,z),(.062,.035,.064),m['case'],.006)
    wiper=b.box('Bar wiper',(-2.332,-4.569,z),(.051,.007,.055),m['ink'],.002)

    dog_detail(b,d,z)
    for o in (body,guide,wiper):
        b.cut(o,b.box('Slide cut',(x,-4.645,z),(.044,.248,.049),m['graphite']))

def inspection(b):
    m=b.m
    # The back of the socket is bolted to a finished land on the die casting.
    y,z=-5.092,4.393
    b.cyl('Access seat',(-2.32,y,z),.125,.027,m['cast'],'X',.008,72)
    b.cyl('Seal',(-2.335,y,z),.104,.011,m['rubber'],'X',.002,72)
    b.cyl('Inspection cap',(-2.351,y,z),.099,.027,m['track'],'X',.006,84)
    b.ring('Knurl band',(-2.355,y,z),.098,.101,.012,m['turned'],n=84)
    b.ring('Gutter',(-2.365,y,z),.066,.069,.002,m['oxide'],n=72,bev=.0007)
    cap=b.cyl('Cap hex',(-2.373,y,z),.044,.027,m['case'],'X',.003,6)
    cap.rotation_euler=(Matrix.Rotation(.14,3,'X')@cap.rotation_euler.to_matrix()).to_euler()
    for f in cap.data.polygons:f.use_smooth=False
    b.ring('Plug recess',(-2.387,y,z),.019,.029,.003,m['oxide'],n=48)
    socket(b,(-2.387,y,z),.017)
    for i in range(3):
        u,v=arc(y,z,.081,24+i*120,24+i*120,1)[0]
        socket(b,(-2.364,u,v),.0095,finish='wash' if i==1 else 'oxide',angle=i*.36)
    port_wear(b,y,z)
    # bolt locations follow the edges of the webs, leaving room for a socket
    bolts=BOLTS
    for j,(x,u,v) in enumerate(bolts[:N_STUD]):
        r=RADII[j]
        angle=(.28,1.55,.43,.94,.21,.66,.89,.27)[j]
        stud(b,(x,u,v),r,j,angle)

def grip_finish(b):
    for key,c,pitch,offset in [('rail','#E3A433',.276,.029),('sunbleach','#D49946',.176,.87),
                               ('lug','#EBAB39',.242,.43)]:
        m=b.m[key]=b.mat(key,c,.33,.405)
        f=Finish(m)
        d=f.picture(b.scuff,pitch,(offset,.31,offset*.69))
        loss=f.remap(d,.147,.45)
        grime=f.picture(b.strike,.153,(.42,.97,offset))
        fv=f.remap(grime,.066,.347)
        paint=f.mix(fv,f.tone(1.02),f.tone(.47))
        f.out('Base Color',f.mix(loss,paint,shared.linear('#92877A')))
        f.out('Roughness',f.remap(fv,.07,.61,.299,.52))
        f.bump(f.scalar('SUBTRACT',f.noise(263,3),f.scalar('MULTIPLY',loss,.78)),.36,.43)
        f.layout()

def service_seal(b,p):
    """Inspection seal. An oval link is captive through the right eye.
    A close fitting soft ferrule allows only a few degrees of rotation."""
    m=b.m
    x,y,z=p
    ring=b.empty('Seal swivel',(x,y,z-.014))
    path=[]
    for i in range(43):
        t=tau*i/42
        path.append((.0137*sin(t),.0018*sin(t),-.005+.0135*cos(t)))
    b.tube('Tie link',path,.00117,m['wash'],ring,8)
    b.tube('Swage band',path[7:13],.00192,m['turned'],ring,8)
    tab=b.empty('Inspection tab',(0,0,-.018),ring)
    tab.rotation_euler.z=.174
    shape=shared._oct(-.010,-.028,.010,.006,.004)
    blank=b.slab('Brass seal',-.00091,.00091,shape,m['bronze'],.00043,tab)
    b.bore(blank,ZERO,.00268,.009,24)
    b.ring('Seal eye',(-.0009,0,0),.00249,.00399,.00071,m['ground'],tab,22,.00024)
    b.mark('Batch','18',(-.001,0,-.012),.00935,m['oxide'],tab,roll=.044)
    b.box('Bite',(-.00096,0,-.022),(.00042,.0165,.0028),m['wash'],.00021,parent=tab)
    for g,w in [(286,0),(288,.031),(290,-.018),(293,.006),(294,0),(297,.105),
                (301,-.057),(305,.025),(309,-.009),(312,0)]:
        ring.rotation_euler.x=.245+w
        ring.keyframe_insert('rotation_euler',index=0,frame=g)

def abrasion(b,x,y,z):
    rng=random.Random(9921)
    m=b.m
    # The cover's peened-over lip just conceals the hooked edges. Laid-in
    # protective strip about the split. Short rolled hinge knuckles below it.
    b.box('Clamp split',(x-.01704,y,z-.0127),(.00052,.092,.00126),m['ink'],.00024)
    b.box('Rolled lip',(x-.01714,y,z-.0142),(.00089,.091,.00179),m['turned'],.00039)
    for s in (-1,1):
        b.box('Shield catch',(x-.01716,y+.039*s,z-.0128),(.00107,.00946,.00772),m['track'],.00048)
        b.cyl('Catch head',(x-.01769,y+.039*s,z-.0128),.00207,.0008,m['turned'],'X',.00033,16)
        b.ring('Shield cup',(x-.0169,y+.033*s,z),.00621,.00765,.00092,m['wash'],None,24,.0003)
        b.box('Liner end',(x-.01694,y+.046*s,z+.0002),(.00052,.00132,.031),m['case'],.00026)
        for i in range(7):
            scar(b,'Screwdriver skid',rng.choice(['wash','nick','rub']),None,
                (x-.01728-i*.000019,y+.034*s+rng.gauss(0,.0024),z+.009+rng.gauss(0,.0012)),
                rng.uniform(.004,.013),rng.uniform(.0003,.0012),.46*s,rng)
        for j in range(19):
            a=rng.uniform(193,276)
            swipe(b,'Tether rub',rng.choice(['rub','nick','turned','dull','bronze']),None,
                  x-.00957-j*.000015,arc(y+s*.158,z-.041,rng.uniform(.014,.019),a,a+rng.uniform(17,88),14),
                  rng.uniform(.0004,.00231),rng)
        for j in range(7):
            a=rng.uniform(0,315)
            swipe(b,'Coupling rub',rng.choice(['rub','wash','dull']),None,x-.01412-j*.000016,
                arc(y+s*.158,z+.003,rng.uniform(.010,.0133),a,a+rng.uniform(8,53),12),rng.uniform(.00043,.0012),rng)
        for j in range(20):
            u=y+s*(.054+rng.uniform(0,.022))
            scar(b,'Glove skid',rng.choice(['nick','rub','sunbleach','ochre']),None,
                (x-.00813-j*.000008,u,z+rng.choice([-1,1])*.012+rng.gauss(0,.0012)),
                rng.uniform(.002,.018),rng.uniform(.00071,.0021),rng.gauss(0,.097),rng)
    # Ejected material at the two uncovered sites is a fleck, not a crater
    # scaled up for the lens. Aluminium is darker where the liner presses.
    for u,v in [(-.0541,.012),(.050,.0114)]:
        for j in range(14):
            t=rng.uniform(0,tau)
            scar(b,'Pit spray',rng.choice(['nick','wash','oxide','turned']),None,
                 (x-.00802-j*.000009,y+u+.00125*cos(t),z+v+.00125*sin(t)),
                 rng.uniform(.00034,.0021),rng.uniform(.00029,.00073),t,rng)
    for i in (-1,1):
        b.cyl('ID rivet',(x-.00925,y-.1126+.0164*i,z+.00057*i),.0014,.00073,m['case'],'X',.00034,12)
    service_seal(b,(x-.001,y-.158,z-.041))

def port_wear(b,y,z):
    m=b.m
    rng=random.Random(9572)
    # Two bright landings at the spanner flats, one crossed by the guard
    # over the fill plug. The surrounding metal has been spun clean.
    for k in range(44):
        t=rng.choice([13,45,127,159,227,301])+rng.gauss(0,9)
        r=rng.choice([.048,.063,.09])+rng.gauss(0,.0025)
        swipe(b,'Plug fretting',rng.choice(['wash','rub','dull','turned']),None,-2.36462-k*.000004,
             arc(y,z,r,t,t+rng.uniform(9,79),25),rng.uniform(.00031,.00141),rng,.75)
    b.ring('Plug packing',(-2.3648,y,z),.0414,.0457,.0024,m['oxide'],None,56,.0006)
    b.ring('Outer witness',(-2.3645,y,z),.0882,.0897,.00069,m['wash'],None,76,0)
    b.ring('Belleville',(-2.3867,y,z),.0275,.0326,.0012,m['track'],None,52,.00042)
    for i in range(3):
        u,v=arc(y,z,.081,24+i*120,24+i*120,1)[0]
        b.ring('Plug seat',(-2.36485,u,v),.0108,.0138,.0015,m['wash'],None,28,.00051)
        for j in range(8):
            t=rng.uniform(0,273)
            swipe(b,'Tool bruise','oxide' if j%3 else 'dull',None,-2.3647-j*.000008,
               arc(u,v,.014+rng.random()*.002,t,t+rng.uniform(13,88),13),rng.uniform(.0004,.0015),rng)
    for i in range(16):
        u=rng.gauss(-.019,.005)
        scar(b,'Plug slip',rng.choice(['rub','turned','oxide']),None,
             (-2.38674-i*.00001,y+u,z+.029+rng.gauss(0,.0016)),
             rng.uniform(.003,.014),rng.uniform(.0003,.0015),.533+rng.gauss(0,.079),rng)
    for t,rad,key in [(66,.033,'ochre'),(66,.052,'ochre'),(65,.056,'rub')]:
        u,v=arc(y,z,rad,t,t,1)[0]
        scar(b,'Cap check',key,None,(-2.38687 if rad<.04 else (-2.36493 if key=='rub' else -2.36488),u,v),.012,.0039,radians(t),rng)
    # Dull, broken grip sectors catch the raking lamp.
    for t in [33,118,209,277]:
        for i in range(6):
            u,v=arc(y,z,.09412,t+2.3*i,t+2.3*i,1)[0]
            b.box('Key slot',(-2.36419,u,v),(.00101,.005,.00138),m['oxide'],.00039,rot=(radians(t+2.3*i),0,0))

def rail_section(b,x,y,z):
    # EVA rail, 35 mm tall, 15.9 mm shoulders and 9.5 mm waist.
    m=b.m
    half=[(0,-.0175),(.0042,-.0175),(.0069,-.0162),(.00795,-.014),
          (.00795,-.0104),(.0055,-.0065),(.00475,-.0036)]
    edge=half+[(u,-v) for u,v in reversed(half)]
    xz=edge+[(-u,v) for u,v in reversed(edge[1:-1])]
    shared._panel(b,'EVA handhold',[(x+u,z+v) for u,v in xz],y-.21,y+.21,m['rail'],.0009)
    # Two narrow areas of polish, following the rounded shoulders.
    rng=random.Random(SEED+33)
    for k in (-1,1):
        for j in range(14):
            u=rng.uniform(.056,.129)
            if j>8: u=-u
            scar(b,'Glove polish','rub' if j%3==0 else 'ochre',None,
                 (x-.008008-j*.000012,y+u,z+k*rng.uniform(.0114,.0133)),
                 rng.uniform(.004,.031),rng.uniform(.00054,.002),rng.uniform(-.062,.062),rng)

def pits(b,x,y,z):
    # Raised sheared lips left by aluminium splash. One is just clear of the cover.
    rng=random.Random(SEED+6)
    for i,(u,v,d) in enumerate(((.050,.0114,.00185),(.0477,.0126,.0011),(.036,.014,.0009),
                              (-.044,.0108,.0014),(-.0464,.0125,.00115),(-.0541,.012,.0016))[:N_PITS]):
        vert=[]
        face=[]
        for j,(h,r) in enumerate(((0,1.47),(.00033,1),(.00018,.89),(.00003,.39))):
            for a in range(20):
                t=tau*a/20
                q=d*r*rng.uniform(.45,.55)
                vert.append((x-.00799-h*rng.uniform(.75,1.18),y+u+q*cos(t),z+v+q*sin(t)))
                if j:
                    l=j*20+a
                    k=j*20+(a+1)%20
                    face.append((l-20,l,k,k-20))
        face.append(tuple(reversed(range(60,80))))
        lip=b.mesh('Impact lip',vert,face,b.m['turned'])
        lip.data.materials.append(b.m['ink'])
        for poly in lip.data.polygons:
            if poly.index>=40: poly.material_index=1

def repair(b,x,y,z):
    m=b.m
    for s in (-1,1):
        # Two individual formed covers. Shorter than the edge seals.
        outer=[(.0004,-.023),(.011,-.023),(.015,-.021),(.017,-.017),(.017,.016),(.015,.021),(.010,.023),(.0004,.023)]
        inner=[(.0004,.0183),(.007,.0183),(.0092,.015),(.0092,-.015),(.007,-.0183),(.0004,-.0183)]
        q=[(x+s*u,z+v) for u,v in outer+inner]
        shell=shared._panel(b,'Split gauntlet',q if s==1 else q[::-1],y-.048,y+.048,m['zinc' if s<0 else 'track'],.00083)
        if s==-1:
            for k in (-1,1):
                b.bore(shell,(x-.017,y+.033*k,z),.0062,.0066,36)
        b.box('Rail gasket',(x,y+s*.045,z),(.020,.009,.038),m['rubber'],.0029)
        b.cyl('Fastener seat',(x-.0139,y+s*.033,z),.0062,.0008,m['oxide'],'X',.0002,36)
        socket(b,(x-.014,y+s*.033,z),.00445,angle=.04+s*.274)
        b.cyl('Hinge',(x,y+.029*s,z-.022),.0031,.033,m['turned'],'Y',.0005,28)
    for k in range(7):
        b.box('Roll bead',(x-.01703,y+.0056*(k-3),z+.0024),(.0012,.00195,.024-.00042*(k%3)),m['track' if k<6 else 'wash'],.00047)
    b.box('Liner seam',(x,y,z+.019),(.003,.092,.0068),m['oxide'],.0006)
    b.box('Rail ID',(x-.008,y-.1126,z),(.002,.038,.014),m['turned'],.00089,rot=(.034,0,0))
    b.mark('Inventory','0428',(x-.0091,y-.1126,z),.0127,m['ink'],roll=-.034)
    b.box('Crater datum',(x-.01702,y+.021,z+.008),(.00017,.0014,.014),m['ink'],.00007,rot=(.096,0,0))

def grip(b):
    m=b.m
    x,y,z=base.GRIP
    rail_section(b,x,y,z)
    abrasion(b,x,y,z)
    pits(b,x,y,z)
    repair(b,x,y,z)
    for i in (-1,1):
        u=y+i*.158
        b.box('Saddle',(x+.092,u,z),(.029,.052,.088),m['wash'],.006)
        for k in (-1,1): socket(b,(x+.079,u,z+k*.032),.008,finish='turned',angle=i-k)
        b.box('Rail standoff',(x+.038,u,z),(.083,.024,.045),m['ochre'],.005)
        b.box('Bearing collar',(x+.003,u,z),(.034,.033,.052),m['sunbleach' if i==1 else 'lug'],.006)
        # Peened rail eye projects below each foot. Through hole is clear.
        p=(x-.001,u,z-.041)
        b.ring('Tether eye',p,.011,.022,.017,m['sunbleach' if i==1 else 'rail'],n=48,bev=.0024)
        b.ring('Tether thimble',(x-.009,u,z-.041),.010,.014,.004,m['bronze'],n=44,bev=.0011)
        socket(b,(x-.014,u,z+.003),.009,finish='track',angle=.92*i)
        b.box('End cap',(x,y+.210*i,z),(.017,.005,.035),m['wash'],.002)

def glass_history(b,glass,sep,x,z,flute,power):
    import assets
    f=Finish(glass)
    mul=lambda a,c:f.scalar('MULTIPLY',a,c)
    add=lambda a,c:f.scalar('ADD',a,c)
    def sq(q):return mul(q,q)
    # The lamp is a small source behind a fluted lens. The rear pressing has
    # a finer transverse cut. Occlusion rises sharply at the lip of the seal.
    left=f.scalar('LESS_THAN',sep.outputs[0],0.)
    r=add(mul(sq(x),244.),mul(sq(z),290.))
    edge=f.remap(r,.73,1.61,1.,.37)
    hot=add(mul(sq(add(x,-.0048)),259.),mul(sq(add(z,add(.004,mul(-.011,left)))),311.))
    focus=f.remap(hot,0.,.66,1.43,.91)
    grooves=f.scalar('COSINE',mul(z,tau/.0042))
    mould=add(1.,mul(.082,grooves))
    lamp=add(.931,mul(left,.117))
    # Two little assembly smears left on the outer mineral glass.
    b.finger=bpy.data.images.load(assets.path('acg_fingerprints009','opacity'),check_existing=False)
    b.finger.name=PREFIX+'Assembly marks'
    b.finger.colorspace_settings.name='Non-Color'
    mask=add(sq(mul(add(x,-.022),34)),sq(mul(add(z,.018),31)))
    hand=mul(f.picture(b.finger,.135,(.051,.08,.62)),f.remap(mask,.11,1.2,1.,0.))
    haze=mul(f.remap(z,.013,.055),f.noise(73,3))
    scratches=f.remap(f.picture(b.strike,.292,(.38,.14,.71)),.162,.37)
    dust=add(add(mul(hand,.86),mul(.27,haze)),mul(scratches,.29))
    depth=mul(mul(power,focus),mul(edge,mul(mould,lamp)))
    # Keep the two common safety circuits synchronous. Film on the older
    # glass absorbs slightly more at the right, both above and below threshold.
    depth=mul(depth,f.remap(dust,0.,.83,1.,.76))
    dim=mul(mul(power,edge),mul(lamp,mould))
    off=f.mix(f.remap(dim,.13,1.33),shared.linear('#071F1C'),shared.linear('#275D4F'))
    f.out('Base Color',f.mix(mul(dust,.4),off,shared.linear('#8A8F84')))
    f.out('Roughness',f.remap(dust,.02,.81,.159,.46))
    f.bump(add(mul(flute,.71),mul(grooves,.037)),.95,.83)
    f.out('Coat Weight',.43)
    f.out('Coat Roughness',f.remap(dust,.02,.8,.093,.43))
    return depth

def box_dressing(b,root,face):
    m=b.m
    rng=random.Random(822)
    # Small seals in the two lens wells. The wire edge stands proud of
    # the retainer to keep metal tools away from the projecting rib crests.
    for s in (-1,1):
        q=s*.077
        for k in [0,1]:
            d=.0012+.0033*k
            octagon=shared._oct(q-.064-d,-.048-d,q+.064+d,.065+d,.013+.61*d)
            path=[(u,-.12721+.00018*k,v) for u,v in octagon]
            b.tube('Lens keeper' if k else 'Seal bed',path+[path[0]],.00084 if k else .00129,
                m[('track' if s==1 else 'wash') if k else 'ink'],root,n=8)
        for t in [-1,1]:
            b.ring('Captive cup',(.222*s,-.025,.087*t),.012,.016,.003,m['wash'],root,26,.00065,'Y')
            b.ring('Screw lip',(.169*s,-.1255,.06*t),.0056,.0067,.0013,m['wash'],root,22,.00043,'Y')
            b.ring('Eyelet',(.169*s,-.1194,.06*t),.0087,.0106,.0013,m['case'],root,22,.00027,'Y')
    # A sliver of old lacquer runs out to the visor corner in torn flecks.
    # A single local axis change lets scuff marks share the stroke batcher.
    lp=b.empty('Visor datum',ZERO,root)
    lp.rotation_euler.z=pi/2
    for j in range(71):
        x=rng.choice([-.153,-.129,-.093,.069,.132])+rng.gauss(0,.012)
        z=-.0869+rng.gauss(.00041,.00076)
        scar(b,'Rim fretting',rng.choice(['dull','wash','rub','nick']),lp,(-.11918-.000003*j,-x,z),
             rng.uniform(.0008,.011),rng.uniform(.0003,.00193),rng.gauss(0,.16),rng)
    for j in range(39):
        x=rng.choice([-.143,-.121,.079,.102])+rng.gauss(0,.013)
        scar(b,'Sunshade wear',rng.choice(['dull','wash','rub','turned']),lp,
             (-.18011-j*.000008,-x,.112+rng.gauss(0,.001)),rng.uniform(.002,.018),
             rng.uniform(.00023,.0018),rng.gauss(0,.079),rng)
    for k in (-1,1):
        for j in range(19):
            a=rng.uniform(0,324)
            q=(.169 if j%2 else -.169)
            swipe(b,'Driver slip',rng.choice(['dull','wash','rub']),lp,-.11913-j*.000019,
                  arc(q,.06*k,rng.uniform(.0105,.013),a,a+rng.uniform(13,64),12),rng.uniform(.00033,.001),rng)
    f=Finish(face)
    damage=f.picture(b.scuff,.277,(.257,.058,.75))
    value=f.remap(damage,.081,.52)
    streaks=f.picture(b.strike,.376,(.625,.179,.19))
    base=f.mix(f.remap(streaks,.05,.23),f.tone(.72),f.tone(1.68))
    f.out('Base Color',f.mix(f.scalar('MULTIPLY',value,.357),base,shared.linear('#81857C')))
    f.out('Roughness',f.remap(streaks,.07,.26,.321,.57))
    f.bump(f.mix(.6,streaks,value),.25,.47)
    f.layout()
    # Service date, scratched by hand on a curl of foil. It lives on the
    # removable cover, away from the stencil and proof field.
    tag=b.empty('Lens service',(-.117,-.11942,-.0704),root)
    tag.rotation_euler.y=radians(-4)
    b.box('Foil tab',ZERO,(.024,.0011,.011),m['rub'],.00046,parent=tag)
    for line in [
        [(-8,2),(-6,2.7),(-4,2.6),(-6,.35),(-4.7,.2),(-4,-.8),(-5,-2.4),(-8,-2.6)],
        [(-1.5,2.9),(-3,-2.5)],[(.2,.3),(2,.5),(3.2,1.7),(3,2.5),(1.6,2.7),(.1,2),(.1,1),(1,.4),(2.7,1.15),(2,-1.6),(1,-2.7)],
        [(6,2.65),(5,2.3),(4.5,.3),(4.7,-2.1),(6,-2.6),(7.7,-1.8),(8.15,.6),(7.7,2.2),(6,2.65)]]:
        b.tube('Pencil',[(x*.001,-.00064,z*.001) for x,z in line],.00044,m['ink'],tag,n=6)
    # Case gasket seam and its retaining screws on the accessible side.
    for i in (-1,1):
        b.box('Parting line',(i*.2079,-.058,0),(.0016,.0021,.15),m['rubber'],.0005,parent=root)
        for j in (-1,1):
            b.box('Case clip',(i*.208,-.054,.041*j),(.004,.036,.016),m['case'],.0016,parent=root)
            if i==-1:
                socket(b,(-.21,-.065,.041*j),.0047,root,angle=.19+j*.347)

def shake(b,parts):
    """Clamps arrest both ends. Two damped impulses share one mode.
    Weight vertices in deployed coordinates for continuous wrap and braid."""
    for ob in parts:
        if ob.type!='MESH': continue
        ob.shape_key_add(name='Rest')
        ob.data.shape_keys.name=PREFIX+'Splice flex'
        key=ob.shape_key_add(name='Braid recoil',from_mix=False)
        mat=ob.matrix_basis
        inv=mat.inverted().to_3x3()
        key.slider_min=-1.
        for p in key.data:
            world=mat@p.co
            t=min(1,max(0,(world.z-4.253)/.278))
            delta=Vector((-.0011,.00277,.00044))*sin(pi*t)**2
            p.co+=inv@delta
        for g,k in ((286,0.),(287,.28),(289,-.16),(292,.08),(294,0.),
                    (296,1.),(299,-.61),(302,.308),(305,-.16),(308,.071),(312,0.)):
            key.value=k
            key.keyframe_insert('value',frame=g)

def wrapping(b,path,pts):
    m=b.m
    # Bias-wound narrow tape. A dent under one turn and a raised margin
    # along every overlap. Not an even moulded cylinder.
    n=44
    def rr(j,t):
        u=j/(len(pts)-1)
        q=t-tau*4.29*u+sin(5*u+t)*.3
        return (.0118+.00063*cos(q)+.0004*cos(2*q)+.00069*sin(t*4+.22*j)+
                .00068*cos(9*t+sin(j*.61+t))+.00024*cos(.47*j+t*13))
    b.tube('Lapped tape',pts,rr,m['tape'],n=n)
    v,_=sheath(pts,rr,n)
    line=[]
    for i in range(176):
        u=i/175
        j=min(len(pts)-2,int(u*(len(pts)-1)))
        f=u*(len(pts)-1)-j
        a=round((u*4.29)*n)%n
        line.append(v[j*n+a].lerp(v[(j+1)*n+a],f))
    b.tube('Tape edge',line,.00041,m['rub'],n=6)
    # Three narrow banding tails, individually curled under their cut.
    for j,side,h in [(47,-1,.009),(79,1,.016),(114,-1,.011)]:
        r=.0129 if j!=114 else .01063
        b.tube('Loom tie',path[j:j+4],r,m['ink' if j!=114 else 'track'],n=20)
        p=Vector(path[j+1])
        q=p+Vector((-.82*r,side*.56*r,0))
        b.box('Tie buckle',q,(.008,.0076,.006),m['wash' if j==79 else 'case'],.00098,rot=(.14,.21,-.38*side))
        tail=[q+Vector((h*(-.49*t+.27*t*t),side*h*t,h*.37*t*t)) for t in [0,.3,.6,.83,1]]
        vs,fs=sheath(tail,lambda j,t:.00074+.00132*abs(sin(t)),8)
        b.mesh('Cut tie',vs,fs,m['case'])
    # One lifted strand returns under the repair.
    p=Vector(path[40])
    b.tube('Broken braid',bez([p+Vector((-.0081,0,.003)),p+Vector((-.013,.003,-.006)),
      p+Vector((-.012,.012,-.01)),p+Vector((-.007,.006,-.016))],14),.00055,m['turned'],n=6)

def prism(b,glass):
    # Retain the two common keyed emitters. Facet absorption and edge falloff
    # keep the flutes readable even when the bulb behind the glass is lit.
    t=glass.node_tree
    def new(name,x,y):
        n=t.nodes.new('ShaderNode'+name)
        n.location=(x,y)
        return n
    def op(kind,a,c,x,y):
        n=new('Math',x,y)
        n.operation=kind
        for sock,v in zip(n.inputs,(a,c)):
            if isinstance(v,(int,float)): sock.default_value=v
            else: t.links.new(v,sock)
        return n.outputs[0]
    vec=new('TexCoord',-1750,40)
    sep=new('SeparateXYZ',-1550,40)
    t.links.new(vec.outputs['Object'],sep.inputs[0])
    u=op('ABSOLUTE',sep.outputs[0],0,-1360,60)
    x=op('SUBTRACT',u,.077,-1180,60)
    theta=op('MULTIPLY',x,tau/.013,-990,360)
    fac=op('COSINE',theta,0,-810,360)
    fac=op('MULTIPLY',fac,.237,-630,360)
    fall=op('MULTIPLY',x,x,-990,80)
    z=op('SUBTRACT',sep.outputs['Z'],.0075,-1200,-190)
    fall=op('ADD',fall,op('MULTIPLY',z,z,-990,-190),-810,20)
    fall=op('MULTIPLY',fall,-113,-640,10)
    v=op('ADD',op('ADD',fall,1.062,-462,68),fac,-270,120)
    v=op('MAXIMUM',v,.21,-75,93)
    col=new('VectorMath',109,10)
    col.operation='SCALE'
    col.inputs[0].default_value=shared.linear(shared.SEA_MINT)[:3]
    v=glass_history(b,glass,sep,x,z,fac,v)
    t.links.new(v,col.inputs['Scale'])
    n=t.nodes.get('Principled BSDF')
    n.location=(315,130)
    t.nodes.get('Material Output').location=(670,120)
    t.links.new(col.outputs[0],n.inputs['Emission Color'])


def braid(b,pts):
    # Interleaved stainless shield over the black harness jacket, opposite lays.
    m=b.m
    b.tube('Harness',pts,.0087,m['rubber'],n=24)
    starts=BRAID_STARTS
    stations=[]
    pts=list(map(Vector,pts))
    normal=Vector((1,0,0))
    length=0.
    for j,p in enumerate(pts):
        d=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
        side=d.cross(normal).normalized()
        normal=side.cross(d)
        if j: length+=(p-pts[j-1]).length
        stations.append((p,normal,side,length))
    for k in (-1,1):
        v=[]; faces=[]
        for i in range(starts):
            path=[]
            for p,a,c,s in stations:
                t=i*tau/starts+k*s*tau/.076+.017*sin(i*5+s*84)
                r=.00917+.00051*k*cos(s*tau*starts/.076)+.00014*sin(i*3+s*191)
                path.append(p+r*(cos(t)*a+sin(t)*c))
            vs,fs=sheath(path,.00122,5)
            faces.extend(tuple(q+len(v) for q in face) for face in fs)
            v.extend(vs)
        ob=b.mesh('Screen',v,faces,m['wash' if k<0 else 'case'])
        ob.data.polygons.foreach_set('use_smooth',[True]*len(faces))

def lead(b,root):
    m=b.m
    mount=(.144,-.076,-.109)
    boot=b.empty('Pilot plug',mount,root)
    for z,h,r,key,n in ((-.003,.01,.029,'cast',32),(-.015,.018,.025,'turned',6),(-.026,.008,.022,'oxide',40),
                        (-.035,.016,.021,'track',32),(-.047,.008,.019,'turned',36),(-.057,.016,.014,'ink',32)):
        b.cyl('Connector',(0,0,z),r,h,m[key],'Z',.0014,n,boot)
    for j in range(4):
        b.cyl('Strain relief',(0,0,-.065-.005*j),.0136-.0008*j,.004,m['oxide'],'Z',.0008,28,boot)
    p=Vector(base.PROOF)+root.rotation_euler.to_matrix()@Vector(mount)
    end=Vector((-2.390,-5.072,4.235))
    a=p+Vector((0,0,-.06))
    path=bez([a,a+Vector((0,0,-.109)),(-2.522,-5.186,4.421),(-2.520,-5.163,4.329)],91)
    path+=bez([path[-1],(-2.518,-5.14,4.236),(-2.488,-5.072,4.235),end],85)[1:]
    rigid=set(b.collection.objects)
    braid(b,path)
    for j,(x,l,r,ma,n) in enumerate([(-2.325,.042,.031,'cast',32),(-2.348,.012,.027,'wash',6),
                                     (-2.363,.018,.019,'turned',32),(-2.373,.004,.021,'oxide',40),
                                     (-2.384,.018,.018,'bronze',36),(-2.397,.015,.0125,'ink',32)]):
        b.cyl('Signal jack',(x,end.y,end.z),r,l,m[ma],'X',.001,n)
    wrapping(b,path,path[49:81])
    shake(b,[o for o in b.collection.objects if o not in rigid and not o.name.startswith(PREFIX+'Signal jack')])

def signal(b):
    root=base.collect(shared.proof_light(base.PROOF,base.PROOF_ROT,PREFIX,on_frame=base.PROVED,strength=4),b.collection)
    root.parent=b.root
    glass=bpy.data.materials[PREFIX+'Prismatic glass']
    glass.name=PREFIX+'EMIT_Proof'
    glass.cycles.emission_sampling='NONE'
    prism(b,glass)
    Finish(glass).layout()
    # Retain the wear on the visor and taper it on the transfer field.
    for o in root.children:
        if o.name.startswith(PREFIX+'Face'):
            mask=o.data.materials[0].copy()
            mask.name=PREFIX+'Signal face'
            for n in mask.node_tree.nodes:
                if n.type=='VALTORGB' and n.color_ramp.elements[0].position>.61:
                    n.color_ramp.elements[1].position=.726
                    n.color_ramp.elements[0].position=.696
            o.data.materials[0]=mask
        if o.type=='FONT' and o.data.body=='P R O V E D':
            o.data.materials[0]=b.m['nick']
    box_dressing(b,root,mask)
    m=b.m
    m['tape']=b.mat('Old Kapton','#AE8957',.28,.377)
    fl=Finish(m['tape'])
    fl.machine(b.strike,b.scuff,.143,.19,.296,.69)
    fl.layout()
    lead(b,root)
    # Break the contact stripe at the raised corner of the sunshade.
    for i,(x,w,z) in enumerate(((-.038,.024,.111),(-.012,.013,.112),(.125,.021,.115),(.149,.008,.114))):
        b.box('Rub on visor',(x,-.18013,z),(w,.0006,.00154),m['track' if i%2 else 'alloy'],.00026,rot=(0,.041,0),parent=root)
    for i in (-1,1):
        b.box('Case seam',(i*.204,-.071,0),(.009,.004,.142),m['oxide'],.0017,parent=root)
        for k in (-1,1):
            b.ring('Bezel gasket',(.169*i,-.119,.06*k),.0074,.0094,.002,m['track'],root,32,.00045,'Y')

def build():
    col=bpy.data.collections.new('HOOK')
    bpy.context.scene.collection.children.link(col)
    with base.timeline():
        b=Shop(col)
        stock(b)
        grip_finish(b)
        slide(b)
        casting(b)
        jaw(b)
        ram(b)
        pilot(b)
        inspection(b)
        grip(b)
        signal(b)
        # Consolidate wear strokes by finish and motion space.
        for (parent,ma,name),(verts,faces) in b.marks.items():
            b.mesh(name,verts,faces,b.m[ma],parent=parent)
        b.finish_cuts()
