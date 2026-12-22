"""Service floats and waterlogged drift. X/Y are mooring or launch
points. Free fragments collect in a couple of convergence lines. All
transforms are baked samples of the swell plus a short local response."""
from math import sin,cos,tau,radians
import random
import numpy as np
import bpy
import base as B
import shared

# Kind, position, scale, initial yaw, finish. The two unlit daymarks
# describe the turn from the western approach toward the berth.
STATIONS=(
    ('Can',-204,132,.94,-42,'407E5D'),
    ('Cone',-231,0,1.,-11,'AB4934'),
    ('Pick-up',-353,-133,.94,15,'CF9848'),
    ('Pick-up',-363,-153,.77,66,'AB552E'),
    ('Pick-up',-331,-254,1.02,137,'A26C32'),
    ('Pick-up',-386,-279,.82,-23,'C59B42'),
    ('Pick-up',-448,-163,.91,64,'BF5C2E'),
    ('Fender',-431,-193,1.04,28,'48535B'),
    ('Fender',-384,-179,.89,48,'948879'),
    ('Timber',-379,-280,1.1,14,'886142'),
    ('Timber',-426,-192,.77,-11,'A18866'),
    ('Timber',-382,-179,.65,37,'6A5745'),
    ('Wrack',-383,-284,1.31,7,'5B5129'),
    ('Wrack',-380,-280,.75,157,'77673E'),
    ('Wrack',-431,-204,.86,-11,'666036'),
    ('Wrack',-425,-222,1.05,172,'505538'),
    ('Wrack',-446,-175,.83,24,'656038'),
    ('Wrack',-427,-193,1.16,-12,'705636'))
DARK='262A30'
PALE='D8CEB2'
STEEL='827F70'

def paint():
    m=bpy.data.materials.new('SEA_Chalk and salt')
    m.use_nodes=True
    n,l=m.node_tree.nodes,m.node_tree.links
    b=n.get('Principled BSDF')
    b.inputs['Metallic'].default_value=.09
    attr=n.new('ShaderNodeVertexColor')
    attr.layer_name='SEA_Paint'
    attr.location=(-700,350)
    loc=n.new('ShaderNodeTexCoord')
    loc.location=(-1210,40)
    noise=n.new('ShaderNodeTexNoise')
    noise.location=(-964,30)
    l.new(loc.outputs['Object'],noise.inputs['Vector'])
    noise.inputs['Scale'].default_value=6.5
    noise.inputs['Detail'].default_value=2.
    mix=n.new('ShaderNodeMixRGB')
    mix.location=(-365,353)
    mix.inputs[2].default_value=shared.linear('3B3633')
    cut=n.new('ShaderNodeMapRange')
    cut.location=(-632,45)
    cut.inputs[1].default_value=.49
    cut.inputs[2].default_value=.706
    l.new(noise.outputs[0],cut.inputs[0])
    l.new(cut.outputs[0],mix.inputs[0])
    l.new(attr.outputs[0],mix.inputs[1])
    l.new(mix.outputs[0],b.inputs['Base Color'])
    l.new(noise.outputs[0],b.inputs['Roughness'])
    for node in n: node.name='SEA_'+node.name
    return m

class Body:
    def __init__(self):
        self.v,self.f,self.colors=[],[],[]
    def face(self,ids,color):
        self.f.append(tuple(ids))
        self.colors.extend([shared.linear(color)]*len(ids))
    def shell(self,rows,steps,side=False):
        # Each station gives elevation, radius and finish from below.
        last=None
        for h,r,col in rows:
            ids=[]
            for k in range(steps):
                a=tau*k/steps
                x,y=r*cos(a),r*sin(a)
                ids.append(len(self.v))
                self.v.append((h,y,-x) if side else (x,y,h))
            if last is None:
                self.face(ids[::-1],col)
            else:
                for i in range(steps):
                    self.face((last[i-1],last[i],ids[i],ids[i-1]),col)
            last=ids
        self.face(ids,col)
    def eye(self,x,z,r):
        # Rolled mooring eye with a full bore. Axis local Y.
        last=None
        for j in range(11):
            ids=[]
            a=tau*j/10
            for k in range(5):
                b=tau*k/5
                t=r*(1+.32*cos(b))
                ids.append(len(self.v))
                self.v.append((x+t*cos(a),.32*r*sin(b),z+t*sin(a)))
            if last:
                for k in range(5):
                    self.face((last[k-1],last[k],ids[k],ids[k-1]),STEEL)
            last=ids
    def lump(self,x,y,z,l,w,h,tilt,col):
        b=len(self.v)
        for t in (-1,1):
            for i in range(5):
                a=i*tau/5
                self.v.append((x+t*l,y+cos(a)*w,z+sin(a)*h+tilt*t))
        for i in range(5):
            a=(i+1)%5
            self.face((b+i,b+a,b+5+a,b+5+i),col)
        self.face([b+i for i in range(4,-1,-1)],col)
        self.face([b+5+i for i in range(5)],col)
    def object(self,col,m,name):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.f)
        mesh.materials.append(m)
        attr=mesh.color_attributes.new('SEA_Paint','FLOAT_COLOR','CORNER')
        attr.data.foreach_set('color',np.float32(self.colors).ravel())
        mesh.update()
        ob=bpy.data.objects.new(name,mesh)
        col.objects.link(ob)
        return ob

def profile(kind,c,rng):
    b=Body()
    if kind=='Pick-up':
        h=rng.uniform(.55,.79)
        b.shell([(-.62,.53,DARK),(-.21,.96,DARK),(.13,.96,'574233'),
                 (.27,.975,c),(.36,.992,DARK),(.41,.975,PALE),
                 (h,.96,c),(h+.06,.895,c),(h+.115,.34,c),
                 (h+.146,.24,STEEL)],14)
        b.eye(0,h+.265,.18)
    elif kind in ('Cone','Can'):
        b.shell([(-.89,.45,DARK),(-.27,1.07,DARK),(.21,1.08,'553D31'),
                 (.31,1.10,DARK),(.54,1.04,c),(.68,.925,c),
                 (.77,.49,c),(.94,.315,c),(1.21,.28,c),
                 (1.64,.26,PALE),(1.93,.25,c),(2.02,.55,STEEL),
                 (2.55,.055 if kind=='Cone' else .55,c)],14)
        b.eye(.72,.77,.11)
    elif kind=='Fender':
        b.shell([(-1.,.08,DARK),(-.81,.32,c),(-.73,.34,'3B342F'),
                 (-.63,.35,PALE),(-.56,.36,DARK),(.52,.36,c),
                 (.61,.36,DARK),(.79,.312,c),(1.,.073,DARK)],10,True)
    elif kind=='Timber':
        b.lump(0,0,0,1.15,.12,.16,.055,c)
        b.lump(.71,.02,.12,.25,.065,.116,.13,'74614C')
    else:
        for i in range(9):
            b.lump(rng.uniform(-.87,.86),rng.uniform(-.47,.39),
                   rng.uniform(-.087,.034),rng.uniform(.11,.64),
                   rng.uniform(.11,.32),rng.uniform(.085,.16),
                   rng.uniform(-.07,.07),c if i%3 else '83734A')
    return b

def tide(ob,points,bands,spec,rng):
    kind,x,y,size,yaw,paint=spec
    loose=kind in ('Fender','Wrack','Timber')
    # Interpolate the local complex amplitudes once. The drift in a
    # shot is just a few metres against a 66 or 239 metre wave.
    ds=(points[:,0]-x)**2+(points[:,1]-y)**2
    idx=np.argpartition(ds,7)[:7]
    weights=1./(.19+ds[idx])
    sea=[(tau/T,np.average(a[idx],axis=0,weights=weights)) for T,a in bands]
    p,q,k=[rng.random()*tau for _ in range(3)]
    dx,dy=B.bearing(B.WIND_AZ+rng.uniform(-17,17),rng.uniform(.23,.49) if loose else 0.)
    lean=radians(rng.uniform(3,6) if kind in ('Cone','Can') else rng.uniform(-3,3))
    ob.scale=(size,)*3
    for f in range(-7,230,4):
        t=(f-1)/B.FPS
        u,v,w=sum((a*np.exp(-1j*omega*t)).real for omega,a in sea)
        s=sin(3.21*t+p)
        h=sin(5.28*t+k)
        ob.location=(x+u+t*dx+.062*s,y+v+t*dy+.05*h,w+.037*s+.02*h)
        ob.rotation_euler=(.074*cos(3.21*t+p)+.025*h,lean+.048*sin(2.4*t+q),
                           radians(yaw)+.089*sin(1.41*t+p)+(.078*t if loose else 0))
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_euler',frame=f)
    ob.animation_data.action.name=ob.name+' drift'

def build(col,points,bands):
    rng=random.Random(70318)
    m=paint()
    for j,spec in enumerate(STATIONS):
        kind,x,y,size,yaw,c=spec
        b=profile(kind,c,rng)
        ob=b.object(col,m,'SEA_%s %02d'%(kind,j+1))
        tide(ob,points,bands,spec,rng)
