"""Fabrication in metre units. One joined mesh per fabrication step.
X is across the bridge, +Y goes *back* to the kingpin, Z up.
All objects use the same origin, on the last full-depth truss upright.
"""
from math import cos, sin, pi, tau
from mathutils import Vector
import bpy
import shared as s

X, Y, Z = Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))

def basis(z):
    a = X if abs(z.x)<.95 else Y
    y = z.cross(a).normalized()
    return y.cross(z),y

def rounded(path, r, n=7):
    """Pipe centreline with straight tangents and constant-radius bends."""
    path=list(map(Vector,path))
    result=[path[0]]
    for j,(a,b,c) in enumerate(zip(path,path[1:],path[2:])):
        u,v=(a-b).normalized(),(c-b).normalized()
        h=(u+v).normalized()
        if h.length<.001:
            continue
        half=u.angle(v)*.5
        cut=min((r[j] if isinstance(r,tuple) else r)*cos(half)/sin(half),
                .49*min((a-b).length,(b-c).length))
        centre=b+h*(cut/cos(half))
        r0=b+u*cut-centre
        r1=b+v*cut-centre
        for i in range(n+1):
            result.append(centre+r0.length*r0.slerp(r1,i/n))
    result.append(path[-1])
    return result

class Part:
    def __init__(self, job, name, bevel, segments):
        self.job=job
        self.name='SPAN_'+name
        self.bevel=bevel
        self.segments=segments
        self.verts=[]
        self.faces=[]
        self.slots={}
        self.indices=[]
        self.smooth=[]

    def face(self, idx, mat, smooth=False):
        self.faces.append(idx)
        self.indices.append(self.slots.setdefault(mat,len(self.slots)))
        self.smooth.append(smooth)

    def rings(self, rows, mat, smooth=False, caps=True, loop=False):
        v=len(self.verts)
        n=len(rows[0])
        for p in rows:
            self.verts.extend(p)
        if caps and not loop:
            self.face(tuple(reversed(range(v,v+n))),mat)
        for i in range(len(rows) if loop else len(rows)-1):
            a,b=v+i*n,v+((i+1)%len(rows))*n
            sm=smooth if isinstance(smooth,bool) else smooth[i]
            for j in range(n):
                k=(j+1)%n
                self.face((a+j,a+k,b+k,b+j),mat,sm)
        if caps and not loop:
            i=len(self.verts)
            self.face(tuple(range(i-n,i)),mat)

    def prism(self, p, u, v, poly, depth, mat):
        """Extrude a 2d profile in orthonormal u,v plane."""
        n=u.cross(v)*(.5*depth)
        if sum(x*y1-x1*y for (x,y),(x1,y1) in zip(poly,poly[1:]+poly[:1]))<0:
            poly=poly[::-1]
        points=[Vector(p)+u*x+v*y for x,y in poly]
        self.rings([[p+h for p in points] for h in (-n,n)],mat)

    def box(self, p, size, m, u=X, v=Y):
        x,y,z=[t*.5 for t in size]
        self.prism(p,u,v,[(-x,-y),(x,-y),(x,y),(-x,y)],2*z,m)

    def bar(self,a,b,w,d,m,normal=None):
        a,b=Vector(a),Vector(b)
        z=(b-a).normalized()
        if normal is not None:
            y=z.cross(normal).normalized()
            x=y.cross(z)
        else:
            x,y=basis(z)
        self.box((a+b)*.5,(w,d,(b-a).length),m,x,y)

    def lathe(self, p, direction, profile, m, n=16, roll=0., closed=False, smooth=True):
        d=Vector(direction).normalized()
        x,y=basis(d)
        unit=[cos(tau*i/n+roll)*x+sin(tau*i/n+roll)*y for i in range(n)]
        rows=[[Vector(p)+z*d+r*u for u in unit] for z,r in profile]
        self.rings(rows,m,smooth,loop=closed)

    def rod(self, a, b, radius, m, n=12, roll=0., bevel=0., smooth=True):
        a,b=Vector(a),Vector(b)
        d=(b-a).length
        k=min(d*.39,radius*.46,bevel)
        seq=[(0,radius),(d,radius)] if not k else [
            (0,radius-k),(k,radius),(d-k,radius),(d,radius-k)]
        self.lathe(a,b-a,seq,m,n,roll,smooth=smooth)

    def tube(self, path, radius, m, n=12):
        path=list(map(Vector,path))
        rows=[]
        for i,pt in enumerate(path):
            d=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
            if i==0:
                x,y=basis(d)
            else:
                y=d.cross(x).normalized()
                x=y.cross(d)
            r=radius[i] if isinstance(radius,list) else radius
            rows.append([pt+r*(cos(tau*j/n)*x+sin(tau*j/n)*y) for j in range(n)])
        self.rings(rows,m,smooth=True)

    def commit(self):
        if not self.faces:
            return
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.verts,[],self.faces)
        for name in self.slots:
            me.materials.append(self.job.mats[name])
        me.polygons.foreach_set('material_index', self.indices)
        me.polygons.foreach_set('use_smooth', self.smooth)
        me.update()
        obj=bpy.data.objects.new(self.name,me)
        self.job.coll.objects.link(obj)
        obj.parent=self.job.arm
        obj.location.y=-self.job.end
        if self.bevel:
            mod=obj.modifiers.new('SPAN_Mill radius','BEVEL')
            mod.width=self.bevel
            mod.limit_method='ANGLE'
            mod.angle_limit=.55
            mod.segments=self.segments
            mod.harden_normals=True
        return obj

def work_paint(name, color, metal, rough, noise=26, depth=.00032,
               stains=.0, chips=0., photo=None):
    """Salt chalk, wet streaks and work scars. All maps travel with the steel."""
    mat=bpy.data.materials.new('SPAN_'+name)
    mat.use_nodes=True
    mat.diffuse_color=s._rgba(color)
    mat.metallic,mat.roughness=metal,rough
    nt=mat.node_tree
    link=nt.links.new
    p=nt.nodes['Principled BSDF']
    p.inputs['Metallic'].default_value=metal
    def node(kind,x,y):
        ob=nt.nodes.new('ShaderNode'+kind)
        ob.location=(x,y)
        return ob
    def arg(t,inp):
        if isinstance(t,bpy.types.NodeSocket):
            link(t,inp)
        else:
            inp.default_value=t
    def calc(op,x,y,a,b):
        k=node('Math',x,y)
        k.operation=op
        arg(a,k.inputs[0])
        arg(b,k.inputs[1])
        return k.outputs[0]
    def rampk(x,y,inp,lo,hi,out1,out2):
        k=node('MapRange',x,y)
        for i,val in enumerate([inp,lo,hi,out1,out2]):
            arg(val,k.inputs[i])
        return k.outputs[0]
    def tint(x,y,f,a,b):
        k=node('MixRGB',x,y)
        arg(f,k.inputs[0])
        arg(a,k.inputs[1])
        arg(b,k.inputs[2])
        return k.outputs[0]
    def vec(x,y,src,scale,op='MULTIPLY'):
        v=node('VectorMath',x,y)
        v.operation=op
        link(src,v.inputs[0])
        v.inputs[1].default_value=scale
        return v.outputs[0]
    def tex(x,y,coord,scale,detail=3.5):
        k=node('TexNoise',x,y)
        link(coord,k.inputs[0])
        k.inputs['Scale'].default_value=scale
        k.inputs['Detail'].default_value=detail
        k.inputs['Roughness'].default_value=.64
        return k.outputs[0]
    def pic(x,y,src,key,scale):
        uv=vec(x,y,src,scale)
        k=node('TexImage',x+190,y)
        k.image=photo[key]
        k.projection='BOX'
        k.projection_blend=.19
        link(uv,k.inputs[0])
        return k.outputs[0]
    coord=node('TexCoord',-2450,0).outputs['Object']
    grain=tex(-1970,-100,coord,noise)
    patch=tex(-1970,410,vec(-2200,410,coord,(2.4,2.4,1.15)),1.,4.5)
    random=node('NewGeometry',-1980,700).outputs['Random Per Island']
    fac=calc('ADD',-1530,575,calc('MULTIPLY',-1740,740,random,.32),
             calc('MULTIPLY',-1740,450,patch,.68))
    f=rampk(-1250,550,fac,.21,.78,0.,1.)
    def lit(x):
        return tuple(x*c for c in mat.diffuse_color[:3])+(1.,)
    base=tint(-1030,500,f,lit(.62),lit(1.265))
    gloss=rampk(-1470,-60,grain,.33,.67,max(.105,rough-.105),rough+.1)
    height=grain
    if stains:
        smear=pic(-2010,-530,coord,'damp',(.68,.68,.48))
        damp=rampk(-1470,-470,smear,.038,.26,0.,stains)
        base=tint(-805,490,damp,base,lit(.39))
        gloss=calc('SUBTRACT',-920,-30,gloss,calc('MULTIPLY',-1210,-285,damp,.21))
    if chips:
        shift=node('VectorMath',-2540,-1090)
        shift.operation='SCALE'
        shift.inputs[0].default_value=(3.04,1.702,2.31)
        link(random,shift.inputs['Scale'])
        loc=node('VectorMath',-2280,-1020)
        loc.operation='ADD'
        link(shift.outputs[0],loc.inputs[0])
        link(coord,loc.inputs[1])
        scratches=pic(-2010,-1010,loc.outputs[0],'scrape',(.735,.758,.69))
        chips=calc('MULTIPLY',-1070,-825,scratches,chips)
        base=tint(-440,450,chips,base,s._rgba('787367'))
        gloss=calc('SUBTRACT',-570,20,gloss,calc('MULTIPLY',-785,-560,chips,.08))
        height=calc('SUBTRACT',-570,-450,height,calc('MULTIPLY',-800,-850,chips,.45))
        link(rampk(-410,-830,chips,0,1,metal,.79),p.inputs['Metallic'])
    bump=node('Bump',-300,-300)
    bump.inputs['Distance'].default_value=depth
    bump.inputs['Strength'].default_value=.67
    link(height,bump.inputs['Height'])
    link(bump.outputs['Normal'],p.inputs['Normal'])
    link(gloss,p.inputs['Roughness'])
    link(base,p.inputs['Base Color'])
    return mat

def palette():
    from pathlib import Path
    photo={}
    for key,path in (('scrape','acg_paintedmetal004/metal.jpg'),
                     ('damp','acg_surfaceimperfections003/opacity.jpg')):
        im=bpy.data.images.load(str(Path(__import__('os').environ['C2V_ASSETS'])/'pbr'/path),check_existing=False)
        im.name='SPAN_'+key
        im.colorspace_settings.name='Non-Color'
        im.pack()
        photo[key]=im
    result={}
    for k,row in {
        'red': (s.OXIDE,.18,.426,64,.00048,.58,.30),
        'rolled': ('B14B32',.15,.509,83,.00034,.32,.23),
        'weather': ('C76A4F',.135,.525,82,.00043,.46,.34),
        'flush': ('AB4D3D',.168,.417,68,.00041,.55,.26),
        'pitted': ('713E2A',.39,.54,98,.00062,.47,.29),
        'edge': ('CE6943',.23,.38,81,.00038,.48,.61),
        'wine': ('883D30',.174,.49,58,.00048,.55,.27),
        'repair': ('97341C',.16,.377,69,.00031,.29,.15),
        'oxide': ('673428',.22,.51,79,.00061),
        'iron': ('494A4A',.53,.44,48,.00041,.36,.34),
        'deck': ('6B6D69',.69,.43,80,.00053,.49,.53),
        'dural': (s.DURAL,.81,.285,62,.00015,.36),
        'zinc': ('96968F',.72,.337,92,.0002,.43),
        'jacket': ('989388',.67,.398,106,.00027,.46),
        'cold': ('A8B5B9',.73,.293,103,.00019),
        'warm': ('ABA28C',.69,.4,73,.00025),
        'tin': ('787C79',.68,.41,65,.0002),
        'lagging': ('D8D5C6',.13,.55,106,.00074,.5),
        'tape': ('B9B299',.12,.48,118,.00052),
        'black': ('2B2A29',.02,.56,121,.00032),
        'seal': ('232426',.09,.35,81,.00023),
        'damp': ('813926',.19,.286,107,.00029,.64),
        'grease': ('443325',.34,.24,76,.00021),
        'plaquette': (s.PORCELAIN,.09,.285,107,.00018,.29,.076),
        'ivory': ('DDD7C6',.15,.22,101,.00015,.24),
        'salt': ('B7AE9E',.20,.37,80,.00019),
        'stain': ('94836D',.12,.25,71,.00015),
        'wear': ('92705A',.53,.44,94,.00036),
    }.items():
        result[k]=work_paint(k,*row,photo=photo)
    return result
