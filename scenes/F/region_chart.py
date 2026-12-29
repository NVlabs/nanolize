"""CHART  |  Ink monitor, London experiment.  June 1973.

Shop coordinates below are mm (right, out towards aisle, up) from the
bottom left fixing face.  All data in Blender are in metres. F = film
sequence frame within scene F, including the handles in contracts.json.
The nib and the plotted record share one displacement function. A single
piece of stock with holes, ink and ruling wraps around both rollers.
"""
import math as m
from math import sin, cos, tau, pi, exp
import random
import bpy
import numpy as np
from mathutils import Vector
import base
import shared

SEED = 376061
SIDES = (-1,1)
N_FIBRES = 1650
ORIGIN = (base.PLOT_X[0], base.FRONT, base.PLOT_Z[0])
W = round((base.PLOT_X[1] - base.PLOT_X[0])*1000)
H = round((base.PLOT_Z[1] - base.PLOT_Z[0])*1000)
X, D, Z = [round((v-o)*k, 6) for v,o,k in zip(base.INK, ORIGIN, (1000,-1000,1000))]
STEP = 1000*base.CHART_SPEED/base.FPS
FSTART, FEND = -4, 880
ROLL_R = 10.5
AXLES = (20., 182.)
PITCH = 12.  # two seconds between transport holes
# Remove complete 60 mm lengths of unused stock across the edit. This
# preserves the phase of the printed timing, grid and feed punches.
CUT = base.CUT
LOST_MM = round(1000*base.CHART_SPEED*(base.ut_seconds(CUT)-base.ut_seconds(CUT-1)-1/base.FPS),5)
SPLICE = 60 + LOST_MM % 60
PHASE_SKIP = (LOST_MM/ROLL_R) % tau
KEYS = (FSTART, CUT-.7, CUT-.3, FEND)
N_SUB = 4
BLEEDS = (188.25, 259.)
CREASES = (46.2,44.65)
WHORL_AT, NICK_AT = 41., 50.3
WIDTH = 124.
PAPER_THICK = .166
PUNCH_R, RIM_R, N_HALF = 1.49, 2.18, 10
N_TEETH, N_BOLTS, N_LEADS, N_CAP_FLUTES = 60, 12, 6, 48
CLAMPS = ((.243,2.21),(.726,3.1))
# Distance along axle, fraction of tooth height and crown of the rim.
WHEEL_SHOULDER = ((4.88,.08,-.036),(5.14,.63,.03),(5.66,.9,.082),
                  (6.54,.98,.18),(8.17,1.,.25),(11.39,1.,.22),
                  (12.91,.99,.12),(13.62,.91,.088),(13.94,.67,.025),(14.16,.12,-.017))
GRID_PPM, INK_PPM = 16, 22
INK_W, INK_MIN, INK_MAX = 28., -103., 240.+m.ceil(SPLICE)
PAPER_COL = '#E8DCBF'
GRID_COL = '#AD503F'
INK_COL = '#132F58'
WET_COL = '#07122D'


def shop(p):
    return (.001*p[0], -.001*p[1], .001*p[2])


def animate(owner):
    base.sequence(owner)
    action=owner.animation_data.action
    if not action.name.startswith('CHART_'):
        action.name='CHART_'+owner.name.replace('CHART_', '')+'.F'
    for fc in base.action_curves(action):
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'
        fc.extrapolation='LINEAR'


class Recorder(shared._Build):
    def __init__(self):
        self.coll=bpy.data.collections.new('CHART')
        bpy.context.scene.collection.children.link(self.coll)
        self.rng=random.Random(SEED)
        super().__init__('CHART_R', ORIGIN, (0,0,0), 'London', lights=False)

    def _add(self, name, data, parent):
        o=bpy.data.objects.new('CHART_'+name,data)
        self.coll.objects.link(o)
        o.parent=parent or self.root
        return o

    def cube(self,name,centre,size,mat,b=.0,parent=None,seg=3):
        o=self.box(name,shop(centre),tuple(.001*t for t in size),mat,b*.001,parent)
        if b:
            o.modifiers[0].segments=seg
        return o

    def shaft(self,name,a,b,r,mat,n=24,r2=None,parent=None,edge=0):
        o=self.rod(name,shop(a),shop(b),r*.001,mat,n,
                   None if r2 is None else r2*.001,parent)
        if edge:
            mod=o.modifiers.new('CHART_Break','BEVEL')
            mod.width=edge*.001
            mod.segments=2
            mod.limit_method='ANGLE'
            mod.harden_normals=True
        return o

    def front(self,name,x,d,z,r,length,mat,n=32,r2=None,parent=None,edge=0):
        return self.shaft(name,(x,d,z),(x,d+length,z),r,mat,n,r2,parent,edge)

    def wire(self,name,points,r,mat,parent=None,loop=False,res=1):
        obj=self.line(name,[shop(pt) for pt in points],r*.001,mat,loop,parent)
        obj.data.bevel_resolution=res
        return obj

    def surface(self,name,verts,faces,mat,parent=None,smooth=False,b=0):
        return self.mesh(name,[shop(p) for p in verts],faces,mat,smooth,b*.001,parent)

    def plate(self,name,poly,d,t,mat,parent=None,b=0):
        # x,z polygon in counter-clockwise order, extruded towards the lens
        n=len(poly)
        if sum(u*v1-v*u1 for (u,v),(u1,v1) in zip(poly,poly[1:]+poly[:1]))<0:
            poly=poly[::-1]
        verts=[(x,y,z) for y in (d,d+t) for x,z in poly]
        faces=[tuple(range(n))[::-1], tuple(range(n,2*n))]
        faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
        return self.surface(name,verts,faces,mat,parent,b=b)

    def turn(self,name,origin,axis,profile,mat,parent=None,n=32,caps=True):
        """Turn a part through an axial (length, radius) profile."""
        verts=[(.001*rad*cos(i*tau/n),.001*rad*sin(i*tau/n),.001*h)
               for h,rad in profile for i in range(n)]
        faces=[]
        for a in range(0,len(verts)-n,n):
            for i in range(n):
                b=(i+1)%n
                faces.append((a+i,a+b,a+b+n,a+i+n))
        if caps:
            faces+=[tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))]
        o=self.mesh(name,verts,faces,mat,True,parent=parent)
        o.location=shop(origin)
        o.rotation_euler=Vector(shop(axis)).to_track_quat('Z','Y').to_euler()
        if caps:
            for i in (-2,-1):
                o.data.polygons[i].use_smooth=False
        return o


def bez(ctrl,n=12):
    a,b,c,d=map(Vector,ctrl)
    return [a*(1-t)**3+b*(3*t*(1-t)**2)+c*(3*t*t*(1-t))+d*t**3
            for t in (j/n for j in range(n+1))]


def slotted(r,name,at,radius,theta,mat='dull',parent=None,n=14):
    """Two radiused cheeks machined down to a real screwdriver slot."""
    x,d,z=at
    def pt(a,b,y):
        return (x+radius*(cos(theta)*a-sin(theta)*b),d+radius*y,
                z+radius*(cos(theta)*b+sin(theta)*a))
    v,ff=[],[]
    for side in SIDES:
        start=len(v)
        profile=[(.975,.11,.14),(1.,.155,.14),(.99,.305,.14),(.94,.415,.14),
                 (.866,.474,.14),(.77,.51,.16),(.55,.55,.165)]
        for rho,y,gap in profile:
            amin=m.asin(gap/rho)
            k=len(v)
            for j in range(n+1):
                a=amin+(pi-2*amin)*j/n
                v.append(pt(side*cos(a)*rho,side*sin(a)*rho,y))
                if k>start and j:
                    i=k+j
                    ff.append((i-n-2,i-n-1,i,i-1))
        ff.append(tuple(range(k,k+n+1)))
        ff.append(tuple(start+i*(n+1) for i in range(len(profile)))+
                  tuple(start+i*(n+1)+n for i in reversed(range(len(profile)))))
    r.front(name+'_Slot',x,d-.05,z,.991*radius,.202*radius+.05,
            'steelD' if mat=='blued' else 'liner',n*2,parent=parent)
    o=r.surface(name,v,ff,mat,parent,True)
    for idx in (-1,-2,len(ff)//2-1,len(ff)//2-2):
        o.data.polygons[idx].use_smooth=False
    if mat=='blued':
        o.data.materials.append(r.mat('dull'))
        o.data.materials.append(r.mat('steelD'))
        # A screwdriver has cut through the blue on opposite lips.
        for half in (0,len(ff)//2):
            for k in (3*n,4*n,5*n,6*n-1):
                o.data.polygons[half+k].material_index=1
            for k in (2*n,2*n+1,3*n+1,4*n+1,3*n-1,5*n-1):
                o.data.polygons[half+k].material_index=2
    return o


def finishes(r):
    r.materials['rack']=shared.finish('rack','CHART_case')
    for name,rgb,metal,rough in [
            ('stove','#616B68',.21,.46),('lip','#818581',.28,.39),('blued','#2E2E30',.47,.263),
            ('liner','#292D2E',.27,.43),('steelD','#4E5455',.82,.37),
            ('dull','#B6B5AA',.78,.34),('nickel','#C4C3B6',.88,.27),
            ('phosphor','#E5B466',.72,.254),('polished','#DFDAC9',.84,.19),
            ('satin','#D3D2C1',.62,.33),('argent','#EAE5D8',.64,.21),('ebony','#242421',.12,.39),
            ('ceramic','#D7CBAF',.08,.34),('gilt','#ECC378',.76,.185),
            ('bakelite','#912B27',.091,.288),('stain','#131B35',.02,.36),
            ('platen','#95877C',.23,.5),('decal','#C1B28D',.04,.6),('rule','#33322D',.04,.59),
            ('neoprene','#262423',0,.68),('vinyl','#323336',0,.44),
            ('earth','#6C5240',.0,.4),('fibre','#523A31',.06,.52),
            ('chip','#BDB8AC',.475,.375),('sealred','#A64429',.08,.31),
            ('shellac','#7E5639',.05,.56),('bare','#D7CDBC',.68,.287),
            ('swage','#B5B7AE',.85,.305),('bright','#F5F4EA',.78,.153),('wet_ink','#0C1831',0,.158),
            ('porcelain','#F4E9D8',.035,.26),('inkwell','#18212E',.16,.16)]:
        r.materials[name]=base._mat('CHART_'+name,rgb,metal,rough)


def millimetres(f):
    return STEP*f + (SPLICE if f>CUT-.5 else 0.)


def nib_offset(f,late=None):
    """Reconstructed signal, with a variable response to each scan and
    the short two-second dips. A weak signal can
    nearly disappear into the tremor. Let it recover under the hand.
    """
    if late is None:
        late=f>CUT-.5

    def response(t):
        a=(base.scan_phase(CUT)+tau*(t-CUT)/base.SCAN_PERIOD[1]
           if late else tau*(t-1)/base.SCAN_PERIOD[0])
        # A wandering null, late swing of the galvanometer and a weak
        # second harmonic. On the early run, two groups are nearly lost.
        slow=1.56*sin(.064*t+.2)+1.48*sin(.031*t+1.06)+.71*sin(.139*t)
        amp=4.05+1.07*sin(.108*t)+1.15*sin(.053*t-.6)
        if not late:
            amp*=1.-.69*exp(-((t-98)/17.)**2)-.76*exp(-((t-229)/15.)**2)
            amp+=2.74*exp(-((t-299)/21.)**2)
        a+=-.83+.39*cos(.14*t)+.29*sin(.077*t)
        wave=amp*(sin(a)+.29*cos(2*a-.67*sin(.071*t))+.12*sin(3*a-.6))
        chatter=(.58*sin(.773*t+1.1*sin(.239*t))+.47*sin(1.287*t+.4)
                 +.34*cos(1.914*t+.6)+.73*cos(.442*t+1.8))
        chatter*=1.05+.51*sin(.217*t)+.55*sin(.093*t)+.18*sin(.157*t+.8)
        dip=-4.75*exp(-((t%48.-16.)/2.36)**2)
        return 9.35*m.tanh((slow+wave+chatter+dip)/8.7)

    # The pen has inertia. Round off the short kicks but retain their
    # uneven spacing. The focus pull arrives on a broad reversal.
    offset=(.38*response(f)+.24*(response(f-.7)+response(f+.7))
            +.07*(response(f-1.4)+response(f+1.4)))
    if not late:
        # Let the pen recover from the dip on a full outward stroke
        # under the passing hand. The small second kick near the top
        # lingers through the first glimpse of the writing point.
        hand=f-(base.START['S3']+73)
        rebound=(1.76+4.*sin(.424*hand+.465)+.37*sin(1.04*hand+.4)
                 +.22*sin(1.53*hand))
        offset+=(rebound-offset)*exp(-(hand/5.3)**4)
        u=f-(base.START['S3']+103)
        swing=7.08*cos(.245*u)+.37*sin(.89*u-.5)+.071*cos(1.75*u)-.21
        offset+=(swing-offset)*exp(-(u/9.6)**4)
    # A little more throw away from the centre, where the instrument
    # is slowing already. Preserve the quick changes near zero.
    return offset*(1.+.158*offset*offset/(offset*offset+11.)) if not late else offset


class Math:
    def __init__(self,tree):
        self.nodes=tree.nodes
        self.links=tree.links

    def new(self,kind,x=0,y=0):
        n=self.nodes.new(kind)
        n.location=(x,y)
        return n

    def feed(self,v,socket):
        if isinstance(v,bpy.types.NodeSocket):
            self.links.new(v,socket)
        else:
            socket.default_value=v

    def op(self,kind,*vs):
        n=self.new('ShaderNodeMath')
        n.operation=kind
        for v,s in zip(vs,n.inputs):
            self.feed(v,s)
        return n.outputs[0]

    def mix(self,fac,a,b):
        n=self.new('ShaderNodeMixRGB')
        for v,s in zip([fac,a,b],n.inputs):
            self.feed(v,s)
        return n.outputs[0]

    def separate(self,v):
        n=self.new('ShaderNodeSeparateXYZ')
        self.feed(v,n.inputs[0])
        return n.outputs

    def combine(self,x,y,z):
        n=self.new('ShaderNodeCombineXYZ')
        for v,s in zip([x,y,z],n.inputs):
            self.feed(v,s)
        return n.outputs[0]

    def value(self,name,keys):
        n=self.new('ShaderNodeValue')
        n.name=n.label=name
        for f,v in keys:
            n.outputs[0].default_value=v
            n.outputs[0].keyframe_insert('default_value',frame=f)
        return n.outputs[0]

    def noise(self,uv,scale,detail=3.,rough=.55):
        n=self.new('ShaderNodeTexNoise')
        self.feed(uv,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs[0]

    def tint(self,c,fac):
        n=self.new('ShaderNodeVectorMath')
        n.operation='SCALE'
        self.feed(c,n.inputs[0])
        self.feed(fac,n.inputs['Scale'])
        return n.outputs[0]

    def bump(self,shader,height,distance,strength):
        b=self.new('ShaderNodeBump')
        self.feed(height,b.inputs['Height'])
        b.inputs['Distance'].default_value=distance
        b.inputs['Strength'].default_value=strength
        self.feed(b.outputs[0],shader.inputs['Normal'])

    def map(self,img,uv,size,offset):
        n=self.new('ShaderNodeVectorMath')
        n.operation='MULTIPLY_ADD'
        self.feed(uv,n.inputs[0])
        self.feed((1000/size[0],1000/size[1],1),n.inputs[1])
        self.feed((*offset,0),n.inputs[2])
        t=self.new('ShaderNodeTexImage')
        t.image=img
        self.feed(n.outputs[0],t.inputs[0])
        return t.outputs[0]

    def layout(self,output):
        depths={}
        def place(node,level):
            if node in depths and depths[node]>=level: return
            depths[node]=level
            for s in node.inputs:
                for l in s.links:
                    place(l.from_node,level+1)
        place(output,0)
        y={}
        for n,d in depths.items():
            n.location=(700-305*d,y.get(d,400))
            y[d]=n.location.y-(480 if n.type in ('TEX_IMAGE','TEX_COORD','MAPPING') else 280)


def material_texture(r):
    """Tooling grain, stippled stove paint and finger polish on the two
    returns. Handle wear is anchored to the panel. Turn marks remain
    in the part's frame on the rollers and the pen."""
    lathed={'nickel','phosphor','polished','dull','steelD'}
    paint={'lip','stove'}
    for name in ('nickel','phosphor','polished','dull','satin','steelD',
                 'lip','stove','ebony','neoprene','bakelite','decal','fibre','inkwell','platen','chip','blued','bare','porcelain'):
        mat=r.mat(name)
        g=Math(mat.node_tree)
        p=g.nodes.get('Principled BSDF')
        ref=g.new('ShaderNodeTexCoord')
        if name in paint:
            ref.object=r.root
        co=ref.outputs['Object']
        patch=g.noise(co,151. if name in lathed else 104.,3.1)
        rough=p.inputs['Roughness'].default_value
        base_color=p.inputs['Base Color'].default_value[:3]
        if name in lathed or name=='satin':
            # Longitudinal on the drawn blade. Across the turning axis
            # on the ferrules and screws. Enough tooth to break a glint.
            scale=g.new('ShaderNodeVectorMath')
            scale.operation='MULTIPLY'
            g.feed(co,scale.inputs[0])
            g.feed((.048,1.,1.) if name=='satin' else (.133,.11,1.),scale.inputs[1])
            grain=g.noise(scale.outputs[0],6900.,2.5)
            p.inputs['Anisotropic'].default_value=.38 if name=='satin' else .22
            cr=g.op('MULTIPLY_ADD',grain,.24,.78)
            gain=g.op('MULTIPLY_ADD',patch,.19,cr)
            roughness=g.op('MULTIPLY_ADD',patch,.28,g.op('MULTIPLY_ADD',grain,.2,rough-.24))
            g.bump(p,grain,.000023,.18 if name=='polished' else .32)
        else:
            grain=g.noise(co,2230. if name in paint else 4300.,2)
            gain=g.op('MULTIPLY_ADD',grain,.19,g.op('MULTIPLY_ADD',patch,.27,.755))
            roughness=g.op('MULTIPLY_ADD',patch,.3,g.op('MULTIPLY_ADD',grain,.22,rough-.26))
            if name in paint:
                def finger(x,d,z,extent):
                    dist=g.new('ShaderNodeVectorMath')
                    dist.operation='DISTANCE'
                    g.feed(co,dist.inputs[0])
                    g.feed(shop((x,d,z)),dist.inputs[1])
                    return g.op('MAXIMUM',0,g.op('MULTIPLY_ADD',dist.outputs['Value'],-1000/extent,1))
                rubbed=g.op('MAXIMUM',finger(11,35,27,44),finger(15,35,171,25))
                rubbed=g.op('MAXIMUM',rubbed,finger(228,37,67,25))
                pressure=g.op('MULTIPLY',rubbed,patch)
                roughness=g.op('MULTIPLY_ADD',pressure,-.34,roughness)
                gain=g.op('MULTIPLY_ADD',pressure,.39,gain)
                g.bump(p,grain,.000092,.37)
            elif name in ('fibre','ebony','neoprene','decal'):
                g.bump(p,grain,.000042,.24)
            elif name in ('bakelite','inkwell'):
                p.inputs['Coat Weight'].default_value=.37
                p.inputs['Coat Roughness'].default_value=.14
        colour=g.tint(base_color,gain)
        if name=='porcelain':
            # Dried blue-black ink wicked up from the seam where
            # the ceramic insulating sleeve seats on the fountain.
            x,y,z=g.separate(co)
            wick=g.noise(co,867.,2.4)
            flood=g.op('MULTIPLY_ADD',z,-1250.,10.39)
            stain=g.op('MULTIPLY_ADD',wick,.94,g.op('MULTIPLY_ADD',patch,3.4,-1.24))
            stain=g.op('MAXIMUM',0.,g.op('MINIMUM',1.,g.op('ADD',stain,flood)))
            colour=g.mix(stain,colour,shared._linear('#122243'))
            roughness=g.op('MULTIPLY_ADD',stain,.12,roughness)
            g.bump(p,stain,.000085,.31)
        if name=='decal':
            # Two oily touches at the ends of the paper gauge. The
            # lower edge was already worn when the upper corner tore.
            x,y,z=g.separate(co)
            dust=g.noise(co,419.,3.3)
            old=g.op('MULTIPLY_ADD',dust,.42,g.op('MULTIPLY_ADD',patch,.74,-.09))
            def rub(cx,cz,rx,rz):
                a=g.op('MULTIPLY_ADD',x,1000./rx,-cx/rx)
                b=g.op('MULTIPLY_ADD',z,1000./rz,-cz/rz)
                return g.op('MAXIMUM',0.,g.op('SUBTRACT',1.,
                        g.op('MULTIPLY_ADD',a,a,g.op('MULTIPLY',b,b))))
            touch=g.op('MAXIMUM',rub(26.,189.,11.,7.3),rub(132.3,183.7,10.,5.6))
            stain=g.op('MULTIPLY',touch,old)
            colour=g.mix(stain,colour,shared._linear('#624431'))
            roughness=g.op('MULTIPLY_ADD',stain,-.29,roughness)
        if name=='stove':
            # The paint at the roller housings has worn through along
            # one radius, with most wear where fingers start each roll.
            x,y,z=g.separate(co)
            xx=g.op('MULTIPLY',x,1000.)
            zz=g.op('MULTIPLY',z,1000.)
            def near(distance,centre,rate):
                return g.op('ABSOLUTE',g.op('MULTIPLY_ADD',distance,rate,-centre*rate))
            edge=g.op('MINIMUM',near(xx,2.21,1.65),near(xx,13.67,1.37))
            lane=g.op('MINIMUM',near(zz,46.,.049),near(zz,149.,.051))
            lane=g.op('MINIMUM',lane,near(zz,88.,.094))
            wear=g.op('MULTIPLY_ADD',patch,3.92,g.op('MULTIPLY_ADD',grain,3.12,-2.81))
            wear=g.op('SUBTRACT',wear,g.op('ADD',edge,lane))
            wear=g.op('MINIMUM',1.,g.op('MAXIMUM',0.,g.op('MULTIPLY',wear,2.59)))
            colour=g.mix(wear,colour,shared._linear('#C7BEB0'))
            roughness=g.op('MULTIPLY_ADD',wear,-.198,roughness)
            g.feed(g.op('MULTIPLY_ADD',wear,.38,.21),p.inputs['Metallic'])
        if name=='lip':
            # A thumb and a steel guide have worn the lower return.
            # Catch bare metal on the radius, graphite in the hollows.
            x,y,z=g.separate(co)
            h=g.op('MULTIPLY_ADD',z,1000.,-7.1)
            t=g.op('MULTIPLY_ADD',x,49.,-1.49)
            end=g.op('MULTIPLY_ADD',t,t,g.op('MULTIPLY',h,h))
            d=g.op('MULTIPLY_ADD',patch,3.6,g.op('MULTIPLY_ADD',grain,2.8,-2.35))
            chips=g.op('MAXIMUM',0.,g.op('MINIMUM',1.,g.op('SUBTRACT',d,end)))
            colour=g.mix(chips,colour,shared._linear('#D3CBB8'))
            roughness=g.op('MULTIPLY_ADD',chips,-.14,roughness)
            pitting=g.op('MAXIMUM',0.,g.op('SUBTRACT',chips,.69))
            colour=g.mix(pitting,colour,shared._linear('#543D30'))
        g.feed(colour,p.inputs['Base Color'])
        g.feed(roughness,p.inputs['Roughness'])
        g.layout(g.nodes['Material Output'])


def blemishes(r):
    """Short scrapes across the lip and along the guide rail."""
    rng=random.Random(SEED+8)
    def scar(x,d,z,length,width,slope,side=False):
        verts,faces=[],[]
        count=14
        for i in range(count+1):
            t=i/count
            w=width*(.065+sin(pi*t)**.75)*rng.uniform(.37,1.4)
            c=length*t*slope+width*rng.uniform(-.32,.32)
            for b in (-w,w):
                if side:
                    verts.append((x+c+b,d,z+length*t))
                else:
                    verts.append((x+length*t,d,z+c+b))
            k=i*2
            if i>0: faces.append((k-2,k,k+1,k-1))
        return verts,faces
    vs,fs=[],[]
    def add(*args):
        v,f=scar(*args)
        k=len(vs)
        vs.extend(v)
        fs.extend(tuple(j+k for j in face) for face in f)
    for x,z in [(19.45,6.31),(32.2,6.64),(35.14,6.47),(63.4,2.34),
                (122.5,6.66),(119.54,6.61),(24.,195.43),(95.,195.61)]:
        add(x,35.533,z,rng.uniform(1.5,8.8),rng.uniform(.10,.26),rng.uniform(-.08,.12))
    for x,z in [(2.97,38.4),(3.18,43.07),(3.42,53.16),(12.91,61),
                (12.64,148),(2.98,129.26),(12.74,39.62),(12.95,136.7),
                (12.86,128.3),(12.21,143.5),(3.26,159.9)]:
        add(x,33.924,z,rng.uniform(1.44,7.2),rng.uniform(.085,.36),rng.uniform(-.029,.018),True)
    r.surface('Edge_wear',vs,fs,'chip')
    # Ink transferred to the inside of the lip during a roll change.
    # The beads flatten where they dried. Keep the chipped edge free.
    vs.clear()
    fs.clear()
    for x,z in ((83.1,6.45),(85.7,6.34),(88.54,6.52),(87.29,6.1),
                (43.58,6.3),(47.72,6.19),(46.8,6.36)):
        add(x,35.552,z,rng.uniform(.58,3.25),rng.uniform(.084,.38),rng.uniform(-.198,.09))
    r.surface('Dried_ink',vs,fs,'stain')
    # One paint check at zero.
    r.plate('Seal',[(256.1,59.1),(256.62,57.25),(257.71,57.29),
                    (257.04,58.91),(256.45,59.43)],37.47,.23,'bakelite')


def writing_index(r):
    """The metal witness slides on the lip of the channel. Its point
    lines up with the nib so a timing tick can be read at the edge."""
    r.cube('Shoe',(5.88,34.29,Z+.12),(5.8,1.12,8.22),'steelD',.47)
    # One press tool folds up a stiffening rib. The nose rises
    # to approach the plane of the paper, leaving the edge free.
    path=[(3.46,34.6,2.04),(3.69,34.6,2.53),(4.07,34.6,2.71),
          (6.55,34.6,2.75),(8.38,34.6,2.54),(9.11,34.68,2.36),
          (10.58,35.47,1.94),(11.14,35.79,1.76),(11.82,35.94,1.59),
          (15.78,36.19,.41),(16.1,36.2,.26),(16.2,36.18,.15)]
    v,ff=[],[]
    for i,(x,d,w) in enumerate(path):
        arch=.165*w*min(1.,max(0.,(x-7.2)/3.))
        section=[(-.015,-.93),(.01,.95),(.13,1.),(.45,.99),(.63,.81),
                 (.68+arch,.12),(.68+arch,-.12),(.62,-.84),(.39,-1.),(.1,-.99)]
        n=len(section)
        k=len(v)
        v.extend((x,d+y,Z+w*z) for y,z in section)
        if i:
            for a in range(n):
                b=(a+1)%n
                ff.append((k+a-n,k+b-n,k+b,k+a))
    ff.extend([tuple(reversed(range(n))),tuple(range(k,k+n))])
    blade=r.surface('Pointer',v,ff,'satin',smooth=True)
    blade.data.materials.append(r.mat('polished'))
    blade.data.polygons[-1].use_smooth=blade.data.polygons[-2].use_smooth=False
    for i,p in enumerate(blade.data.polygons):
        if i%n in (3,5,7): p.material_index=1
    r.turn('Index_rivet',(6.18,35.21,Z+.04),(0,1,0),
           [(-.09,1.34),(.12,1.46),(.41,1.29),(.6,1.07),(.69,.88),(.71,.62),(.55,.4)],
           'nickel',n=22)
    r.front('Index_punch',6.18,35.73,Z+.04,.48,.09,'liner',20)


def packed_mask(name,arr):
    h,w=arr.shape[:2]
    image=bpy.data.images.new('CHART_'+name,width=w,height=h,alpha=False,float_buffer=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(arr.ravel())
    image.update()
    image.pack()
    return image


def engraving():
    """Ruling, buff fibre density and surface tooth. One press repeat.
    Opacity thins near the edge of the forme and breaks at tiny voids."""
    n=GRID_PPM
    h,w=120*n,128*n
    rng=np.random.default_rng(SEED)
    def grain(sx,sy):
        # Coherent small-scale mottle. Periodic boundary in feed direction.
        data=rng.standard_normal((h//sy,w//sx),dtype=np.float32)
        def indices(num,total):
            f=np.arange(total,dtype='f')*(num/total)
            j=f.astype('i')
            return j,(j+1)%num,f-j.astype('f')
        a,b,q=indices(w//sx,w)
        band=data[:,a]*(1.-q)+data[:,b]*q
        a,b,q=indices(h//sy,h)
        return band[a]*(1-q[:,None])+band[b]*q[:,None]
    grain1=rng.standard_normal((h,w),dtype=np.float32)
    tooth=grain(3,5)*.16 + grain1*.159 + grain(2,15)*.081
    # Close, hot-pressed face. Leave the centre smooth enough to
    # distinguish the hairlines across the grain of the roll.
    rag=grain(17,31)*.046+grain(53,111)*.039+grain(4,11)*.072+tooth*.33
    u=(np.arange(w,dtype=np.float32)+.5)/n-64.
    v=(np.arange(h,dtype=np.float32)[:,None]+.5)/n
    # Uneven ink uptake and a minute misregister between press colours.
    du=u+.029*tooth+.039*grain(150,160)
    dv=v+.033*tooth+.032*grain(200,150)-.0039*u
    def comb(x,period,width):
        return np.clip(.5+n*(width*.5-abs((x+period*.5)%period-period*.5)),0,1)
    mask=np.maximum(comb(du,2,.098),comb(dv,2,.101))*.473
    mask=np.maximum(mask,np.maximum(comb(du,10,.17),comb(dv,10,.171))*.79)
    mask*=abs(du)<50.14
    # Second ticks from the left register. The long tick falls every
    # five seconds. Time zero on the drum is aligned to 10 53 36.
    sec=v-STEP+.036*tooth+.043*grain(75,122)
    mask=np.maximum(mask,comb(sec,6,.319)*((du<-50)&(du>-53.95))*.95)
    mask=np.maximum(mask,comb(sec-24.,30,.482)*((du<-50)&(du>-55.2)))
    mask=np.maximum(mask,(abs(du)<.119)*.886)
    mask*=np.clip(.969+.42*tooth+.52*rag+.162*grain(153,53),.27,1.16)
    # Slightly discoloured edge and the dry lines left by the keepers.
    edge=np.exp((abs(u)-62.)/3.2)
    squeeze=np.exp(-((abs(u)-55.64)/.68)**2)
    rag-=.37*edge+.323*squeeze*(.91+.6*grain(6,192))
    # A loaded spring leaves two uneven tracks. A little ink has rubbed
    # off the longest timing strokes on the inside shoulder of the left one.
    nip=grain(3,432)
    drag=(np.exp(-((du+54.31)/.37)**2)+.67*np.exp(-((du+57.42)/.24)**2))
    rub=np.clip(drag*(.5+.28*nip+.46*rag),0,1)
    rag-=.48*rub
    mask*=1.-.59*rub
    tooth+=.14*nip*squeeze
    # Faint striations at the edge of the pressure pad and rounded
    # tails of buff stock visible through the thin press ink.
    rag+=.072*grain(16,440)*np.exp(-((abs(u)-47.)/10.)**2)
    rag+=.038*grain(116,258)
    # The punch presses the edge of each hole before shearing.
    rim=np.sqrt((abs(u)-58.)**2+((v+PITCH/2)%PITCH-PITCH/2)**2)
    tooth+=.35*np.exp(-((rim-1.8)/.16)**2)-.31*np.exp(-((rim-1.58)/.175)**2)
    rag-=.235*np.exp(-((rim-1.76)/.28)**2)
    # Pulp darkened at the edge by travelling through the pressure
    # shoe. Unequal clouds of lint along its fine polished track.
    scuff=np.clip(.47+.32*grain(20,178)+.28*rag,0,1)
    rag-=scuff*np.exp(-((du+55.05+.082*grain(9,31))/.18)**2)*.65
    rag-=.14*scuff*np.exp(-((du+53.63)/3.62)**2)
    rag+=.085*grain(32,76)*np.exp(-((du+43.)/12.7)**2)
    # A little dust trapped on one edge of the keeper. The paired
    # polished grooves run through the colour at the left register.
    dry=grain(3,129)+.38*grain(6,50)
    line=du+54.18+.087*grain(191,163)
    scrape=np.exp(-(line/.43)**2)
    track=np.exp(-((line-.28)/.143)**2)+.54*np.exp(-((line+.19)/.105)**2)
    load=np.clip(.54+.86*dry,.0,1.)
    tooth+=.54*scrape*load-.66*track
    rag+=.39*scrape-.81*track*load
    mask*=1-.67*scrape*load
    # Occasional strands of unbleached stock on the cut edges. Keep
    # the centre sparsely flecked and let the fibres trail with the feed.
    for j in range(N_FIBRES):
        x,y=rng.integers(16,w-16),rng.integers(16,h-16)
        a=rng.normal(.35,.86)
        length=rng.uniform(.2,1.1)*n
        t=np.linspace(-.5,.5,round(length))
        xx=(x+sin(a)*length*t).astype(int)
        yy=(y+cos(a)*length*t).astype(int)
        rag[yy,xx]-=rng.uniform(-.37,.95)
    for j in range(185):
        x=int(rng.choice((-1,1))*rng.uniform(45,61)*n+64*n)
        y=rng.integers(38,h-38)
        a=rng.normal(.22,.44)
        length=rng.uniform(.46,2.74)*n
        t=np.linspace(-.5,.5,round(length))
        xx=(x+sin(a)*length*t+1.77*np.sin(t*3.83)).astype(int)
        yy=(y+cos(a)*length*t).astype(int)
        k=rng.choice((.59,-.39,.82))
        rag[yy,xx]-=k
        rag[yy,xx+1]-=k*.75
        rag[yy,xx-1]-=k*.43
        tooth[yy,xx]+=k*.79
    arr=np.ones((h,w,4),np.float32)
    arr[:,:,0]=np.clip(mask,0,1)
    arr[:,:,1]=np.clip(.5+rag,.0,1)
    arr[:,:,2]=np.clip(.5+tooth,0,1)
    return packed_mask('Letterpress',arr)


def time_check():
    """An earlier check beside the five-second line. One soft pencil
    note '40' in the margin at 10 53 40. No repeat up the roll."""
    n=32
    x=(np.arange(8*n,dtype=np.float32)+.5)/n-4
    y=x[:,None]
    rng=np.random.default_rng(SEED+366)
    out=np.zeros((len(x),len(x),4),np.float32)
    trace=np.zeros_like(out[:,:,0])
    smudge=trace.copy()
    def lead(path,width,charge):
        for i,((u,v),(a,b)) in enumerate(zip(path,path[1:])):
            # Minute rolls of the lead, and pressure relieved at the end.
            dx,dy=a-u,b-v
            f=np.clip(((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy),0.,1.)
            d2=((x-u-f*dx)**2+(y-v-f*dy)**2)
            radius=width*(.84+.14*np.sin(16*(i+f)/len(path))+.16*f)
            opacity=charge*(.75+.24*np.cos(.6*i+f))
            np.maximum(trace,opacity*np.clip(.54+n*(radius-np.sqrt(d2)),0.,1.),out=trace)
            np.maximum(smudge,np.exp(-d2/.218),out=smudge)
    lead([(-1.04,1.96),(-1.53,1.19),(-2.6,.13),(-2.82,-.106),(-2.61,-.157),(-.49,.145)],.141,.985)
    lead([(-1.09,.982),(-1.42,-.41),(-1.61,-1.3)],.129,1.)
    oval=[(.93+.902*cos(a)+.4*sin(a),.44+1.365*sin(a)+.091*cos(a))
          for a in (1.046+6.94*j/20 for j in range(21))]
    lead(oval,.139,1.26)
    # A backward slash below it just grazes the timing stroke.
    lead([(-2.67,-2.67),(-2.39,-2.41),(-1.35,-2.),(.34,-1.63),
          (1.64,-1.424),(2.82,-1.3)],.086,.76)
    tooth=rng.normal(.88,.24,size=trace.shape)
    out[:,:,0]=np.clip(tooth*trace+smudge*.094,0.,1.)
    out[:,:,3]=1.
    return packed_mask('Pencil',out)


def recorded_signal():
    """Lay an ink stroke along the same piecewise linear path as the keys.
    Red is ink density. Green records where each wet pixel sat relative
    to the point at contact. This keeps the far edge of a fast transverse
    stroke from becoming visible ahead of the nib.
    """
    n=INK_PPM
    h,w=int((INK_MAX-INK_MIN)*n),int(INK_W*n)
    arr=np.zeros((h,w,4),np.float32)
    arr[:,:,3]=1.
    nearest=np.full((h,w),1.e5,dtype=np.float32)
    px=np.arange(w,dtype=np.float32)
    py=np.arange(h,dtype=np.float32)[:,None]
    join=STEP*CUT+4.
    for late,lo,hi in ((False,INK_MIN+1.,join),(True,join,INK_MAX-1.)):
        offset=SPLICE if late else 0.
        fs=np.arange((lo-offset)/STEP,(hi-offset)/STEP,1./N_SUB)
        xx=np.array([nib_offset(float(f),late) for f in fs])
        speed=np.abs(np.gradient(xx)*N_SUB)
        # The ink supply at the writing end takes a few tens of ms
        # to respond to speed. At a turnaround it replenishes the foot.
        # The return stroke starts out darker than the incoming stroke.
        pull=speed**2/(speed**2+1.04**2)
        lag=np.convolve(np.pad(pull,(8,0),mode='edge'),
                        (.04,.12,.21,.22,.18,.11,.06,.04,.02),'valid')
        pressure=.017*np.cos(fs*.57)+.011*np.sin(.133*fs+.74)
        radius=.244+.116*np.exp(-speed/.363)+pressure-.09*pull+.051*(pull-lag)
        charge=1.122-.121*pull-.11*lag+.039*np.cos(.33*fs-.8)
        if not late:
            for f,spread in zip(BLEEDS,(.274,.178)):
                radius+=spread*np.exp(-((fs-f)/1.71)**2)
        x=(xx+INK_W/2)*n-.5
        y=(fs*STEP+offset-INK_MIN)*n-.5
        r=radius*n
        for i in range(len(fs)-1):
            # Signed distance from a short tapered segment, evaluated
            # only over its bounding rectangle. No gaps at the reversals.
            dx,dy=x[i+1]-x[i],y[i+1]-y[i]
            width=max(r[i],r[i+1])+5.5
            a,b=int(min(x[i:i+2])-width),int(max(x[i:i+2])+width+1)
            c,d=int(y[i]-width),int(y[i+1]+width+1)
            u,v=px[a:b]-x[i],py[c:d]-y[i]
            t=np.clip((u*dx+v*dy)/(dx*dx+dy*dy),0.,1.)
            height=v-dy*t
            d2=(u-dx*t)**2+height**2
            falloff=r[i]+t*(r[i+1]-r[i])-np.sqrt(d2)
            # A light fringe soaked in along the grain of the paper.
            a0=np.clip(.5+.41*falloff,0,1)
            fringe=np.clip(.24+.047*falloff,0,.24)*.74
            alpha=(a0+fringe*(1-a0))*(charge[i]+t*(charge[i+1]-charge[i]))
            best=nearest[c:d,a:b]
            window=arr[c:d,a:b]
            np.maximum(window[:,:,0],alpha,out=window[:,:,0])
            np.copyto(window[:,:,1],.5+height/(2*n),where=d2<best)
            np.minimum(best,d2,out=best)
    rng=np.random.default_rng(SEED+412)
    tooth=rng.standard_normal((h,w),dtype=np.float32)
    # Capillary fringe in the compressed stock. Most of the film is
    # unbroken. The feathering is greater at the two reversals where
    # the dye had time to run out along an occasional paper fibre.
    # Resist and absorbent patches span a few fibres, even across
    # neighbouring strokes. Leave the centre of the line unbroken.
    def pulp(sx,sy):
        f=rng.standard_normal((1+h//sy,1+w//sx),dtype=np.float32)
        f=f.repeat(sy,axis=0)[:h].repeat(sx,axis=1)[:,:w]
        return (f+np.roll(f,sy//2,axis=0)+np.roll(f,sx//2,axis=1))*.52
    grain=.49*pulp(4,11)+.36*pulp(13,21)+.31*tooth
    stain=arr[:,:,0]
    edge=np.clip(1.-np.abs(2.*stain-1.),0.,1.)
    stain+=edge*(grain*.318+tooth*.046)
    stain[:]=np.clip(stain*(1.024-.054*np.abs(tooth)+.045*grain),0,1)
    for f,rx,ry in zip(BLEEDS,(1.19,.96),(.97,1.14)):
        cx=(nib_offset(f)+INK_W/2)*n-.5
        cy=(STEP*f-INK_MIN)*n-.5
        # The traces of wicking along the long fibres stay with the
        # older paper. Store their density in the unused blue channel.
        yy=slice(int(cy-3*n),int(cy+3*n))
        xx=slice(int(cx-4*n),int(cx+3*n))
        u=(px[xx]-cx)/n
        v=(py[yy]-cy)/n
        dist2=(u/rx)**2+(v/ry)**2
        fibres=rng.normal(1.,.42,(1,u.size))
        bloom=.51*np.exp(-1.2*dist2)*fibres
        # The lower pool has caught a loose fibre in the sheet.
        # A darker hook and a finer companion run off at an angle.
        if f==BLEEDS[0]:
            strand=v+.27*u-.14*np.sin(u*3.)
            bloom+=.82*np.exp(-((u+1.02)/.96)**2-((strand-.24)/.197)**2)
            bloom+=.48*np.exp(-((u+1.52)/.93)**2-((strand-.61)/.098)**2)
            bloom+=.56*np.exp(-((u+.72)/.51)**2-((v-.066)/.41)**2)
        else:
            # A small sideways pull from the instant the pen stalls.
            bleed=u+.314+.23*v-.11*np.sin(v*4.36+.21)
            bloom+=.62*np.exp(-(bleed/.272)**2-((v+.582)/1.09)**2)
            bloom+=.74*np.exp(-((bleed-.76*v+.133)/.243)**2-((v+.31)/.66)**2)
            bloom+=.31*np.exp(-((bleed+.36)/.164)**2-((v-.26)/.81)**2)
        for i in range(15):
            t=rng.uniform(-pi,pi)
            dx=u-rx*cos(t)*.82
            dy=v-ry*sin(t)*.82
            bloom+=.294*np.exp(-((dx+.09*dy)/.074)**2-(dy/.36)**2)
        arr[yy,xx,2]=np.clip(bloom*(1+.19*tooth[yy,xx]+.41*grain[yy,xx]),0,1)
    return packed_mask('Scan',arr)


def stock_finish():
    ma=base._mat('CHART_Cream_stock',PAPER_COL,0,.74)
    tree=ma.node_tree
    g=Math(tree)
    p=tree.nodes.get('Principled BSDF')
    uv=g.new('ShaderNodeTexCoord').outputs['UV']
    ruling,rag,tooth=g.separate(g.map(engraving(),uv,(128,120),(.5,0)))
    ink=g.separate(g.map(recorded_signal(),uv,(INK_W,INK_MAX-INK_MIN),
                         (.5,-INK_MIN/(INK_MAX-INK_MIN))))
    u,v,_=g.separate(uv)
    z=g.separate(g.new('ShaderNodeNewGeometry').outputs['Position'])[2]
    dist=g.op('MULTIPLY',g.op('SUBTRACT',z,base.INK[2]),1000.)
    tip=g.op('MULTIPLY',g.op('SUBTRACT',ink[1],.5),2.)
    cover=g.op('LESS_THAN',dist,tip)
    cover=g.op('MULTIPLY',cover,g.op('LESS_THAN',g.op('ABSOLUTE',u),.013))
    draw=g.op('MULTIPLY',cover,ink[0])
    # A timing mark half rubbed out, next to the nick.
    erased=g.op('LESS_THAN',g.op('ABSOLUTE',g.op('SUBTRACT',v,.04825)),.00079)
    erased=g.op('MULTIPLY',erased,g.op('LESS_THAN',u,-.04993))
    erased=g.op('MULTIPLY',erased,g.op('GREATER_THAN',u,-.05364))
    scuff=g.op('SUBTRACT',1.,g.op('MULTIPLY',erased,g.op('ADD',.222,g.op('MULTIPLY',rag,.61))))
    mark=g.op('MULTIPLY',ruling,scuff)
    cloud=g.noise(uv,97.,3,.6)
    fleck=g.op('MULTIPLY_ADD',rag,.441,.649)
    gain=g.op('MULTIPLY_ADD',cloud,.238,fleck)
    gain=g.op('MULTIPLY_ADD',erased,g.op('MULTIPLY',tooth,.17),gain)
    # Warm only the softer uncoated margins of the roll.
    margin=g.op('MAXIMUM',0.,g.op('MULTIPLY_ADD',g.op('ABSOLUTE',u),80.,-3.84))
    stock=g.mix(margin,shared._linear(PAPER_COL),shared._linear('#DCC49D'))
    colour=g.mix(mark,stock,shared._linear(GRID_COL))
    # Keep this note on the old paper and below the writing point.
    # Centre 2.66 mm above the 40-second tick and inside the margin.
    stamp=g.map(time_check(),uv,(8.,8.),(.5+51.72/8.,.5-26.91/8.))
    stamp.node.extension='CLIP'
    graphite=g.op('MULTIPLY',g.separate(stamp)[0],g.op('LESS_THAN',dist,0.))
    colour=g.mix(graphite,colour,shared._linear('#252523'))
    # The top few mm carry undried blue-black ink. The excess water
    # soaks out from a stalled point as the roll moves beyond it.
    wet=g.op('POWER',2.,g.op('MINIMUM',0.,g.op('MULTIPLY',dist,.193)))
    wick=g.op('MULTIPLY',ink[2],g.op('MAXIMUM',0.,g.op('MINIMUM',1.,
                  g.op('MULTIPLY_ADD',dist,-.79,-.32))))
    wick=g.op('MULTIPLY',wick,g.op('LESS_THAN',g.op('ABSOLUTE',u),.013))
    colour=g.mix(wick,colour,shared._linear('#1A2752'))
    # An evaporating film initially holds the pigment very close
    # to the surface. Let the buff pulp show through the older line.
    uptake=g.op('MULTIPLY_ADD',rag,.103,.879)
    draw=g.op('MULTIPLY',draw,g.op('MULTIPLY_ADD',wet,g.op('SUBTRACT',1.044,uptake),uptake))
    dye=g.mix(wet,shared._linear(INK_COL),shared._linear(WET_COL))
    g.feed(g.tint(g.mix(draw,colour,dye),gain),p.inputs['Base Color'])
    gloss=g.op('MULTIPLY_ADD',wet,.398,.146)
    rough=g.op('MULTIPLY_ADD',tooth,.23,.625)
    g.feed(g.op('SUBTRACT',rough,g.op('MULTIPLY',draw,gloss)),p.inputs['Roughness'])
    relief=g.op('MULTIPLY_ADD',rag,.68,tooth)
    relief=g.op('MULTIPLY_ADD',draw,g.op('MULTIPLY_ADD',wet,.37,-.095),relief)
    g.bump(p,relief,.000073,.262)
    g.layout(tree.nodes['Material Output'])
    return ma


def feed_path(obj):
    """Bend around fixed rubber drums, close the two hidden tails inside.
    Keep topology invariant for Cycles motion blur and random access."""
    ng=bpy.data.node_groups.new('CHART_Bend_stock','GeometryNodeTree')
    ng.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    g=Math(ng)
    start=g.new('NodeGroupInput')
    output=g.new('NodeGroupOutput')
    bend=g.new('GeometryNodeSetPosition')
    pos=g.new('GeometryNodeInputPosition').outputs[0]
    x,y,z=g.separate(pos)
    travel=g.value('CHART_Travel',[(f,-.001*millimetres(f)) for f in KEYS])
    z=g.op('ADD',z,travel)
    clamp=g.op('MINIMUM',g.op('MAXIMUM',z,AXLES[0]*.001),AXLES[1]*.001)
    arc=g.op('DIVIDE',g.op('SUBTRACT',z,clamp),ROLL_R*.001)
    turn=g.op('MINIMUM',g.op('MAXIMUM',arc,-pi/2),pi/2)
    over=g.op('MAXIMUM',0,g.op('SUBTRACT',g.op('ABSOLUTE',arc),pi/2))
    tail=g.op('DIVIDE',over,g.op('ADD',over,1))
    # Pull the two rippled margins taut around each drum and where
    # the two spring clips depress them. Lift is preserved in the span.
    clear=g.op('MINIMUM',g.op('SUBTRACT',z,AXLES[0]*.001),
               g.op('SUBTRACT',AXLES[1]*.001,z))
    clip=g.op('ABSOLUTE',g.op('SUBTRACT',z,.001*(Z+39)))
    def ease(x,edge,span):
        fac=g.op('DIVIDE',g.op('SUBTRACT',x,edge),span)
        return g.op('MINIMUM',1.,g.op('MAXIMUM',0.,fac))
    # The shoes press only on the perforations. Through the middle
    # keep the sheet hard against the platen along the writing line.
    across=g.op('ABSOLUTE',g.op('SUBTRACT',x,.001*X))
    free=g.op('MAXIMUM',ease(clip,.008,.010),
              g.op('SUBTRACT',1.,ease(across,.038,.015)))
    height=g.op('SUBTRACT',clamp,.001*Z)
    flat=g.op('MAXIMUM',ease(g.op('ABSOLUTE',height),.0014,.006),
              ease(across,.012,.014))
    taut=g.op('MINIMUM',ease(clear,.003,.011),g.op('MINIMUM',free,flat))
    taut=g.op('MULTIPLY',g.op('MULTIPLY',taut,taut),g.op('MULTIPLY_ADD',taut,-2.,3.))
    # One edge of the supply was wound just over a millimetre proud
    # of the take-up. The slightly skewed web still crosses INK at u=0.
    x=g.op('MULTIPLY_ADD',height,.00639,x)
    lift=g.op('SUBTRACT',-.001*D,y)
    radius=g.op('MULTIPLY_ADD',lift,taut,.001*ROLL_R)
    outz=g.op('ADD',clamp,g.op('MULTIPLY',radius,g.op('SINE',turn)))
    outy=g.op('SUBTRACT',g.op('ADD',-.001*(D-ROLL_R),g.op('MULTIPLY',tail,.012)),
              g.op('MULTIPLY',radius,g.op('COSINE',turn)))
    g.feed(start.outputs[0],bend.inputs['Geometry'])
    g.feed(g.combine(x,outy,outz),bend.inputs['Position'])
    g.feed(bend.outputs[0],output.inputs[0])
    g.layout(output)
    animate(ng)
    obj.modifiers.new('CHART_Feed','NODES').node_group=ng


def paper_lift(u,t):
    """Millimetres of lift in the free span. The contact is pressed flat."""
    lobe=(.69+2.61*exp(-((t-WHORL_AT)/7.32)**2)) if u<0 else (
          .54+1.64*exp(-((t-84.)/22.)**2))
    curl=lobe*max(0,(abs(u)-54)/8)**2*(.73+.31*sin(.17*t)+.11*cos(.38*t))
    wrinkle=0.
    # Two low folds fan out from the stretched punch, feathering
    # towards the flat writing band. The longer one has gone soft.
    if u < -16:
        a=u+57.
        d=t-CREASES[0]+.223*a-.26*sin(.31*a)
        f=t-CREASES[1]+.53*a-.61*sin(.21*a)
        wrinkle=.85*exp(-(d/1.04)**2-((a-14)/18)**2)
        wrinkle+=.724*exp(-(f/1.13)**2-((a-11)/13.5)**2)
        wrinkle+=.43*exp(-((d+.9)/4.4)**2-((a-22)/10.5)**2)
        wrinkle*=min(1.,(-u-16.)/8.)*min(1.,(u+63.)/6.)
    bow=max(0.,min(1.,(abs(u)-14)/26))
    bow*=max(0.,min(1.,(61-abs(u))/16))
    loose=.61+.35*sin(.099*t+.13*u)+.23*cos(.175*t+.069*u)
    bow*=1.+.4*cos(.35*u+.064*t+.22*sin(.123*t))
    # Soft set in the stock as it feeds off the roll. The two
    # diagonal ripples die out underneath the stronger pressure line.
    a=t-119.2-.18*u+.59*sin(.103*u)
    b=t-62.8+.108*u-.87*cos(.133*u)
    ripple=.68*exp(-((u-28.)/25)**2-(a/3.71)**2)
    ripple+=.51*exp(-((u-41.)/18)**2-(b/2.37)**2)
    ripple+=.32*exp(-((u+27.)/18)**2-((t-92.3+.137*u)/2.97)**2)
    bow*=1.+.14*cos(.49*u+.156*t)
    # A shallow set just unwinding from the upper drum. The crown
    # softens across the span and dies away before the keepers.
    bend=t-137.7-.267*u-1.51*sin(.147*u)
    ripple+=1.19*exp(-((u+22.)/23.)**2-(bend/3.44)**2)
    ripple+=.46*exp(-((u+39.)/16.)**2-((bend+4.-.18*u)/2.85)**2)
    ripple+=.61*exp(-((u-24.)/22.)**2-(a/4.46)**2)
    # The leading edge pulled tighter while the roll was threaded.
    # A narrow pair of nips near the shoe ends at a tugged hole.
    if u < -36.:
        a=(u+58)
        wrinkle+=.8*exp(-((t-119.21+.38*a+.023*a*a)/1.24)**2-((a-6.2)/8.7)**2)
        wrinkle+=.53*exp(-((t-118.2+.176*a)/1.68)**2-((a-7.)/7.7)**2)
    return curl+wrinkle+bow*loose+ripple+.121*cos(.37*t+.063*u)*max(0,(abs(u)-16)/46)


def punched_rims(v,faces,uv,rings):
    """A sheared, dusty recess and a rolled lip. Three oblong holes
    and two pulled out toward the edge, one beside the nick."""
    rng=random.Random(SEED+39)
    for k,side,outer in rings:
        lean=rng.uniform(-.053,.053)
        stretch=rng.uniform(.024,.154)
        split=(side,k) in ((-1,4),(1,7))
        stretched=(side,k) in ((-1,10),(-1,6),(1,2))
        if stretched:
            stretch=.54
        roll=rng.uniform(.10,.205)
        starts=outer
        angles=[m.atan2(v[i][2]-Z-k*PITCH,v[i][0]-X-side*58.) for i in outer]
        for radius,height,drag in [(RIM_R,0.,0.),(1.835,-.074,.5),(PUNCH_R,roll,1.)]:
            ends=[]
            for index,a in zip(outer,angles):
                h=max(0.,-sin(a))
                pulled=h**3*stretch
                rad=radius+drag*rng.uniform(-.057,.039)
                torn=0.
                if split:
                    if side<0:
                        torn=max(0.,-cos(a)*.839-sin(a)*.544)**52
                        rad+=torn*(.667+.392*drag)
                    else:
                        torn=max(0.,cos(a)*.9589-sin(a)*.2838)**31
                        rad+=torn*(.429+.265*drag)
                u=58.*side+rad*cos(a)+drag*lean
                t=k*PITCH+rad*sin(a)-(.389+.611*drag)*pulled
                curl=height*(.79+.63*h+.3*cos(a+k)+rng.uniform(-.34,.33))
                if split:
                    curl+=drag*(.23*h**3+.52*torn)
                if stretched:
                    curl+=drag*.217*h**4
                pt=(X+u,D+paper_lift(u,t)+curl,Z+t)
                if not drag:
                    # Carry a little of the pull out through the dimple.
                    v[index]=pt
                    uv[index]=(u*.001,t*.001)
                    continue
                ends.append(len(v))
                v.append(pt)
                uv.append((u*.001,t*.001))
            if not drag:
                continue
            faces.extend((starts[i-1],starts[i],ends[i],ends[i-1]) for i in range(len(outer)))
            starts=ends


def chart_stock(r):
    v,faces,uv=[],[],[]
    rng=random.Random(SEED+10)
    rings=[]
    # Leave round openings for the two strips of perforations. Build
    # the pressed rings separately to preserve the regular ruling.
    for k in range(-9,1+m.ceil((millimetres(FEND)+116)/PITCH)):
        hole={s:[] for s in SIDES}
        end=RIM_R*cos(.132)
        for j in range(N_HALF+10):
            if j<=N_HALF:
                phase=-pi/2+.132+(pi-.264)*j/N_HALF
                a=RIM_R*sin(phase)
                half=RIM_R*cos(phase)
            else:
                a=end+(PITCH-2*end)*(j-N_HALF)/10
                half=RIM_R
            t=k*PITCH+a
            row=len(v)
            cols=[-WIDTH/2,-60.75,-58-half,-58+half,-55,-52,-50,-48,-45.5,-43,
                  -40.5,-38,-35,-32,-27,-21,-16,-12,0,12,16,21,30,39,45,50,55,58-half,58+half,60.75,WIDTH/2]
            if j<=N_HALF:
                for side,i in ((-1,3),(1,len(cols)-3)):
                    hole[side].append((row+i-1,row+i))
            for i,u in enumerate(cols):
                edge=abs(u)>WIDTH*.5-.05
                lift=paper_lift(u,t)
                if edge:
                    u+=rng.uniform(-.096,.096)+.11*sin(.33*t+.46*int(u>0))
                    if u>0:
                        u-=.52*exp(-((t-80.5)/9.7)**2)
                    if u<0:
                        u+=1.29*exp(-((t-NICK_AT)/.58)**2)
                        lift+=1.48*exp(-((t-NICK_AT-.66)/1.41)**2)
                        # The dog-eared lip rolls back onto itself. Carry
                        # enough width under it to show the reverse.
                        lift+=.77*exp(-((t-WHORL_AT+.87)/1.83)**2)
                        u+=1.07*exp(-((t-WHORL_AT)/3.4)**2)
                v.append((X+u,D+lift,Z+t))
                uv.append((u*.001,t*.001))
                if row and i and not (i in (3,len(cols)-3) and 1<=j<=N_HALF):
                    q=row+i
                    faces.append((q-len(cols)-1,q-len(cols),q,q-1))
        for side in SIDES:
            left,right=zip(*hole[side])
            rings.append((k,side,right+left[::-1]))
    punched_rims(v,faces,uv,rings)
    ob=r.surface('Continuous_strip',v,faces,stock_finish(),smooth=True)
    lay=ob.data.uv_layers.new(name='CHART_Sheet')
    loop_indices=np.empty(len(ob.data.loops),dtype=np.int32)
    ob.data.loops.foreach_get('vertex_index',loop_indices)
    lay.data.foreach_set('uv',np.asarray(uv,dtype=np.float32)[loop_indices].ravel())
    # Keep torn/perforated edges hard through Solidify. Otherwise it
    # rounds the last quad into the hole and makes a square dimple.
    edge_users=np.bincount([l.edge_index for l in ob.data.loops],minlength=len(ob.data.edges))
    ob.data.edges.foreach_set('use_edge_sharp',np.asarray(edge_users==1,dtype=bool))
    feed_path(ob)
    thick=ob.modifiers.new('CHART_Caliper','SOLIDIFY')
    thick.thickness=PAPER_THICK*.001
    thick.offset=-1
    return ob


def housing(r):
    r.cube('Insulating_bed',(W/2,2.5,H/2),(W-4,5,H-4),'liner',1.7)
    r.cube('Folded_case',(W/2,7.35,H/2),(W-1,8.2,H-1),'rack',2.2)
    r.cube('Throat',(X,11.49,H/2),(148,1.5,H-11),'liner',.65)
    r.cube('Platen',(X,24.5,Z+11),(112.2,23.9,138),'steelD',1.35)
    for sign in SIDES:
        r.cube('Punch_clearance',(X+58.25*sign,24.21,Z+11),
               (7.22,23.72,138.1),'platen',.53)
    r.cube('Blotter',(X,36.50,Z+11),(111.4,.38,136),'fibre',.16)
    r.cube('Shaft_housing',(8,22.9,H/2),(13.6,22,130),'stove',1.4)
    r.cube('End_wall',(148,22,H/2),(11.2,20.5,H-15),'stove',1.1)
    r.cube('Servo_box',((W+153)/2,23,H/2),(W-155,24,H-4),'lip',2.2)
    r.cube('Control_skin',((W+153)/2,35,H/2),(W-157,2,H-7.5),'stove',.85)
    for z in (4.4,H-4.4):
        r.cube('Return',(84.2,22,z),(137.1,20.4,7.8),'stove',1.25)
        r.cube('Lip_bedding',(84.2,31.7,z),(137.3,1.9,6.2),'liner',.72)
        r.cube('Return_edge',(84.2,34,z),(137.3,3,6.4),'lip',.85)
        r.cube('Fold_return',(2.29,21.1,z),(3.1,22.2,7.7),'stove',.92)
    for z in AXLES:
        r.cube('Journal',(8,11.4,z),(12,1.1,24.5),'liner',.23)
        r.cube('Support',(2.24,21.55,z),(2.96,22.9,25),'stove',.7)
        r.cube('Drive_shoe',(9.4,11.18,z),(11.9,2.1,13),'liner',.67)
        r.shaft('Axle_retainer',(.79,26.5,z),(1.4,26.5,z),5.,'steelD',24,edge=.17)
    r.cube('Channel_fold',(5.,33.97,98),(1.42,.54,77),'lip',.22)
    r.cube('Wax_seam',(145.8,32.22,67),(1.65,.51,64.5),'liner',.22)


def drum(r,z,index):
    pivot=r.empty('Drive' if not index else 'Payoff',shop((0,D-ROLL_R,z)))
    roll=ROLL_R-PAPER_THICK-.019
    along=(1,0,0)
    r.shaft('Rubber',(15,0,0),(143,0,0),roll,'neoprene',64,parent=pivot,edge=.34)
    r.shaft('Spindle',(2.3,0,0),(149,0,0),4.15,'dull',32,parent=pivot)
    r.turn('Flange',(15.,0,0),along,
           [(0,10),(.09,11.1),(.24,11.44),(.76,11.6),(1.1,11.2),(1.25,10.)],
           'nickel',pivot,48)
    r.turn('Thumbwheel',(0,0,0),along,[(4.1,12.11),(4.5,12.83),(5.12,13.11),
           (5.23,13.14),(13.7,13.14),(14.33,13.05),(14.75,12.6)],'ebony',pivot,72)
    # A small flat is milled on each tooth, with steeper flanks below.
    # Rest the index on a different ridge on each drum.
    verts,faces=[],[]
    index_tooth=(10,17)[index]
    for j in range(N_TEETH):
        a=tau*j/N_TEETH
        wear=r.rng.uniform(.03,.18)
        if j in (12,33,51):
            wear+=.24
        section=[(13.,-.043),(13.24,-.036),(13.78-wear,-.018),
                 (13.84-wear,-.009),(13.84-wear,.012),(13.78-wear,.017),
                 (13.25,.035),(13.,.043)]
        if j==index_tooth and not index:
            # Single tooth filed flat and painted to index the feed.
            # Let the lacquer stop short of the worn ends.
            section=[(13.,-.047),(13.23,-.045),(13.46,-.042),
                     (13.58,-.036),(13.58,.035),(13.49,.042),
                     (13.2,.044),(13.,.047)]
        k=len(verts)
        slip=.0017*sin(j*3.74)
        for dx,factor,crown in WHEEL_SHOULDER:
            for rad,da in section:
                radius=13.+(rad-13)*factor+crown
                angle=a+da+(.0055+slip)*(dx-5)
                verts.append((dx,radius*cos(angle),radius*sin(angle)))
        n=len(section)
        spans=len(WHEEL_SHOULDER)-1
        for i in range(spans):
            for l in range(n-1):
                t=k+i*n+l
                faces.append((t,t+n,t+n+1,t+1))
    o=r.surface('Serrations',verts,faces,'steelD',pivot,True)
    for key in ('dull','polished','ceramic','nickel','bare','chip','stain'):
        o.data.materials.append(r.mat(key))
    rng=random.Random(SEED+index+490)
    for j in range(N_TEETH):
        bright=rng.choice((1,1,2,4,4))
        for i in range(spans):
            for l in range(7):
                f=o.data.polygons[(j*spans+i)*7+l]
                if j==index_tooth and 2<=i<=6 and l in (2,3,4):
                    f.material_index=3
                # The operator often turns the wheel with one finger.
                # Wear runs in short groups along the high lands.
                elif j in (1,2,3,12,14,15,23,24,25,28,41,42,50,56,57) and 2<=l<=4:
                    f.material_index=5 if (j+i)%5 or i<4 else 6
                elif j in (4,5,7,18,26,32,34,43,44,54) and 3<i<8 and l in (2,3,4):
                    f.material_index=7
                elif i in (1,7) and l in (1,2,3,4,5) and rng.random()<.78:
                    f.material_index=bright
                elif 1<i<7 and l in (2,3,4) and j%7 and not index:
                    f.material_index=bright if l==3 else (1 if rng.random()<.76 else 0)
    r.turn('Rubbed_edge',(14.,0,0),along,
           [(0.,12.6),(.07,13.47),(.23,13.58),(.54,13.74),(.74,13.76),(.89,13.62),
            (1.02,13.28),(1.04,12.44)],
           'bare' if index else 'polished',pivot,64)
    for f in KEYS:
        pivot.rotation_euler.x=.7*index+f*STEP/ROLL_R+(PHASE_SKIP if f>CUT-.5 else 0)
        pivot.keyframe_insert(data_path='rotation_euler',index=0,frame=f)
    animate(pivot)


def edge_clips(r):
    """Unequal pair of stamped spring hold-downs, with a rolled ski over
    the holes. Only the small working end is polished bright."""
    for side in SIDES:
        x=X+side*67
        z=Z+37+(4 if side>0 else 0)
        r.cube('Pad',(x+1.6*side,34.8,z),(8.9,7.6,16.8),'liner',1.3)
        r.cube('Shim',(x+1.5*side,38.35,z),(8.2,1.3,13.86),'steelD',.46)
        v,ff=[],[]
        path=[(-4.8,39.5,3.9),(-4.4,39.5,5.0),(-3.29,39.5,5.65),
              (-.2,39.5,5.67),(1.67,39.5,5.65),(3.08,39.8,5.55),
              (4.4,40.65,5.24),(5.33,41.18,4.91),(6.1,41.24,4.69),
              (7.19,40.75,4.29),(8.32,39.06,4.16),(9.8,37.94,4.26),
              (10.84,37.47,4.69),(11.83,37.43,4.79),(12.64,37.73,4.51),
              (13.3,38.29,4.15),(13.81,39.1,3.21),(13.91,39.35,2.54)]
        for j,(a,d,w) in enumerate(path):
            if side>0:
                w*=.94
            section=[(-.44,-w+.25),(-.44,w-.26),(-.37,w-.05),(-.14,w+.06),
                     (.19,w),(.368,w-.18),(.459,w-.41),(.49,-w+.5),
                     (.41,-w+.26),(.21,-w+.02),(-.16,-w-.05),(-.37,-w+.049)]
            if side<0:
                # A narrow bead pressed into the left spring stiffens
                # the long bend. The other clip is a plain later part.
                height=.413*exp(-((a-6.84)/3.08)**4)
                ridge=[(-1.28,.0),(-1.01,.04),(-.68,.32),(-.4,.85),
                       (.03,.996),(.36,.87),(.71,.36),(1.13,.04),(1.29,.0)]
                section[7:7]=[(.474+height*b,zz) for zz,b in reversed(ridge)]
                section[1:1]=[(-.44+height*b,zz) for zz,b in ridge]
            n=len(section)
            k=len(v)
            for y,zz in section:
                # Twist left in the spring after the bead was pressed.
                # The very end of the ski still makes a square landing.
                warp=.0 if side>0 else (.053*zz*(1.-exp(-((a-11.)/3.)**2))
                                        *exp(-((a-6.9)/3.6)**2))
                v.append((x-a*side,d+y+warp,z+zz+a*(.027 if side>0 else -.019)))
            if k:
                for i in range(n):
                    l=(i+1)%n
                    ff.append((k+i-n,k+l-n,k+l,k+i))
        ff.extend([tuple(range(n))[::-1],tuple(range(k,k+n))])
        if side>0: ff=[f[::-1] for f in ff]
        clip=r.surface('Spring_clip',v,ff,'dull' if side>0 else 'satin',smooth=True)
        clip.data.materials.append(r.mat('polished'))
        clip.data.materials.append(r.mat('bare'))
        for i,p in enumerate(clip.data.polygons):
            if i//n>11 or i%n in ((4,8) if side>0 else (13,26)):
                p.material_index=1
            if side<0 and 5<=i//n<=9 and i%n in (17,18,21,22):
                p.material_index=2
        clip.data.polygons[-1].use_smooth=clip.data.polygons[-2].use_smooth=False
        if side<0:
            # Short scores in the turned nose from lifting this shoe
            # with a steel rule. Work directly on its curved front.
            vs,fs=[],[]
            rng=random.Random(SEED+963)
            for i,level,start,span,width in [(9,23,.61,2.98,.043),(10,23,.31,1.81,.026),
                                             (6,16,.67,2.24,.041),(5,24,.06,2.17,.029)]:
                for q in range(17):
                    t=q/16
                    a=span*t
                    c=(i+int(a))*n+level
                    first=Vector(v[c]).lerp(Vector(v[c+n]),a%1.)
                    last=Vector(v[c+1]).lerp(Vector(v[c+n+1]),a%1.)
                    for sign in SIDES:
                        h=start+.208*t+sign*width*rng.uniform(.32,1.47)*sin(pi*t)**.49
                        p=first.lerp(last,h)
                        p.y+=.042
                        vs.append(p)
                    k=len(vs)
                    if q: fs.append((k-4,k-2,k-1,k-3))
            r.surface('Shoe_scores',vs,fs,'bare')
            # The turned-up corner of the lock washer sits against
            # the exposed edge. Its underside has gone brown.
            r.plate('Keeper',[(8.63,z-2.83),(10.86,z-3.44),(13.17,z-2.73),
                              (14.54,z-.33),(13.74,z+2.6),(10.9,z+3.32),
                              (8.18,z+2.12),(7.77,z+1.66),(7.77,z-1.76)],
                    39.955,.264,'steelD',b=.076)
            r.cube('Folded_tab',(7.92,39.74,z-.04),(.352,1.,3.58),'nickel',.154)
            # A couple of parallel scuffs where a blade pried the tab.
            r.plate('Score',[(8.21,z-1.47),(9.49,z-2.14),(10.01,z-2.08),
                             (8.43,z-1.18)],40.211,.052,'bare')
            r.plate('Score',[(8.48,z+.22),(8.46,z+.42),(10.3,z-.61),
                             (10.4,z-.82)],40.214,.035,'dull')


def scale_strip(r):
    z=H-15.7
    r.cube('Index_rail',(X+2,41.6,z),(130,6.8,12.8),'stove',1.2)
    for x in (19.45,141.):
        r.cube('Bar_tab',(x,40.,z+6.4),(6.51,3.6,14.8),'dull',.8)
        r.cube('Bar_seat',(x,36.,z+11.2),(6.51,7.2,5.3),'steelD',.85)
    r.plate('Old_glue',[(22.41,z-2.1),(28.2,z-2.1),(28.23,z+4.69),
                         (25.74,z+4.59),(24.12,z+3.93),(23.83,z+4.62),
                         (22.74,z+4.37),(22.52,z+2.87),(21.94,z+1.99)],44.98,.063,'shellac')
    r.plate('Adhesive',[(22.58,z+2.12),(24.,z+2.78),(24.69,z+3.6),(23.41,z+3.48),
                        (23.53,z+3.19),(22.51,z+2.92)],45.045,.068,'fibre')
    r.plate('Scalemask',[(22,z-4.62),(134.6,z-4.78),(134.6,z+4.63),(26,z+4.76),
                         (25.51,z+4.48),(25.15,z+3.4),(24.39,z+3.5),
                         (23.8,z+2.38),(23.21,z+2.19),(22.82,z+1.64),(22,z+1.2)],45.,.14,'decal')
    r.plate('Loose_ply',[(23.79,z+2.38),(24.43,z+3.66),(25.05,z+3.84),
                         (25.23,z+3.44),(24.98,z+3.14)],45.126,.106,'ceramic')
    v=[]; ff=[]
    for i in range(51):
        x=X+(i-25)*2
        h=4.2 if i%5==0 else 1.98
        w=.125 if i%5 else .202
        k=len(v)
        v.extend([(x-w,45.17,z-4.4),(x+w,45.17,z-4.4),(x+w,45.17,z-4.4+h),(x-w,45.17,z-4.4+h)])
        ff.append(tuple(range(k,k+4)))
    r.surface('Ticks',v,ff,'rule')
    # Hand-drawn engraved numerals on the gauge, leaving the stock free.
    marks=[(str(abs(i)),X+10*i,45.185,z+.73,2.57) for i in range(-5,6)]
    marks.extend([('-',X-53.,45.185,z+.73,2.57),('+',X+47.2,45.185,z+.73,2.57)])
    penprint(r,'Graduations',marks,'rule')
    r.plate('Factory_zero',[(X-.93,z+.04),(X+.93,z+.04),(X,z-2.6)],
            45.185,.036,'bakelite')


def penprint(r,name,marks,mat):
    # Single-stroke painted arabics. Each mark is (character,x,d,z,height).
    alphabet={
      '0':[[((.326-.051*cos(2*a))*sin(a),.5+.5*cos(a)) for a in
             (tau*i/28 for i in range(29))]],
      '1':[[(-.24,.76),(.022,.99),(.022,.024)],[(-.232,.021),(.267,.021)]],
      '2':[[(-.31,.74),(-.255,.893),(-.113,.984),(.082,.996),(.246,.909),
            (.292,.769),(.277,.645),(.21,.544),(-.067,.345),(-.24,.181),(-.292,.0),(.304,.0)]],
      '3':[[(-.272,.804),(-.21,.915),(-.07,.992),(.079,.99),(.235,.897),(.262,.782),
            (.221,.632),(.14,.558),(-.03,.532),(.143,.51),(.265,.402),(.296,.246),
            (.235,.103),(.068,.012),(-.123,.017),(-.281,.126),(-.31,.245)]],
      '4':[[(.143,-.026),(.143,1.),(.091,.991),(-.334,.306),(.33,.306)]],
      '5':[[(.279,.984),(-.201,.984),(-.256,.532),(-.109,.637),(.11,.629),
            (.262,.512),(.31,.31),(.282,.15),(.14,.016),(-.016,0),(-.20,.036),(-.289,.189)]],
      '-':[[(-.32,.49),(.32,.49)]], '+':[[(-.308,.49),(.308,.49)],[(0,.177),(0,.806)]],
      'I':[[(0,.02),(0,.97)]]
    }
    v,ff=[],[]
    for char,x,d,z,h in marks:
        width=.056*h
        for k,poly in enumerate(alphabet[char]):
            for j,(u,w) in enumerate(poly):
                before=poly[max(0,j-1)]
                after=poly[min(len(poly)-1,j+1)]
                dx=after[0]-before[0]
                dz=after[1]-before[1]
                a=width/max(1.e-5,m.hypot(dx,dz))
                idx=len(v)
                v.extend((x+u*h+b*dz*a,d+k*.003,z+w*h-b*dx*a) for b in (-1,1))
                if j:
                    ff.append((idx-2,idx-1,idx+1,idx))
    return r.surface(name,v,ff,mat)


def fasteners(r):
    holes=[(8.,33.9,47),(8.,33.9,155),(147.,32.25,18),(147.,32.25,171),
           (163.,36.,12),(272.,36.,13),(163.,36.,189),(272.,36.,189),
           (12.,39.97,Z+37),(146.,39.97,Z+41),(19.45,45.,H-15.7),(141.,45.,H-15.7)]
    assert len(holes)==N_BOLTS
    for j,(x,d,z) in enumerate(holes):
        a=2.66 if j<8 else 2.05
        if j==8:
            d+=.219
        colour='blued' if j==0 else ('dull','nickel','satin','dull')[j%4]
        if j==0:
            r.turn('Escutcheon',(x,d,z),(0,1,0),
                   [(-.18,3.32),(.13,3.78),(.34,3.73),(.48,3.55),(.56,3.26),
                    (.53,3.19),(.57,3.14),(.61,2.98),(.46,2.66),(.3,2.45)],'satin',n=36)
        else:
            r.turn('Escutcheon',(x,d,z),(0,1,0),[(-.18,a*1.24),(.14,a*1.39),
                (.32,a*1.32),(.46,a*1.25),(.51,a*1.08),(.39,a*.96)],'steelD',n=24)
        angle=r.rng.uniform(-2,2)
        slotted(r,'Screw',(x,d+.33,z),a,angle,colour)
        if j==1:
            witness(r,x,d,z,a,angle+2.47)
        if j in (0,1):
            socket_scuffs(r,x,d,z,a)


def witness(r,x,d,z,a,angle):
    """A cracked torque witness follows the cheek of the upper bolt,
    its washer and a short streak across the paint outside."""
    for part,section in enumerate((
            ((.48,1.84,.39),(.61,1.82,.69),(.81,1.703,.65),(.93,1.55,.62),
             (.98,1.29,.60),(1.,1.06,.48),(1.,.56,.36)),
            ((1.04,.53,.58),(1.19,.525,.69),(1.33,.315,.58),(1.4,.083,.56),
             (1.54,.072,.47),(1.68,.061,.39),(1.72,.053,.13)))):
        verts,faces=[],[]
        for i,(radius,step,width) in enumerate(section):
            k=len(verts)
            for dx in (-1.,-.76,.27,.8,1.):
                w=dx*width+.1*sin(1.67*i)+.079*part
                y=d+step+.09*(1.-dx*dx)
                verts.append((x+radius*a*cos(angle)-w*sin(angle),y,
                              z+radius*a*sin(angle)+w*cos(angle)))
            if i:
                faces.extend((j-5,j,j+1,j-4) for j in range(k,k+4))
        r.surface('Torque_paint',verts,faces,'sealred',smooth=True)


def socket_scuffs(r,x,d,z,a):
    # Arc of the slipped driver and shorter stress marks. The two nicks
    # are on the surface at which the screw is actually seated.
    v,ff=[],[]
    for j in range(5):
        t0=r.rng.uniform(0,2*pi)
        length=r.rng.uniform(.21,1.21)
        radius=a*r.rng.uniform(1.43,1.67)
        w=r.rng.uniform(.123,.316)
        for i in range(13):
            t=t0+length*i/12
            rad=radius+.12*sin(7*t)+r.rng.uniform(-.023,.023)
            k=len(v)
            for r0 in (rad,rad+w*(.14+sin(pi*i/12))):
                v.append((x+r0*cos(t),d+.024+.003*j,z+r0*sin(t)))
            if i: ff.append((k-2,k-1,k+1,k))
    r.surface('Tool_slip',v,ff,'chip')


def pen_keys():
    for i in range(FSTART*N_SUB,FEND*N_SUB+1):
        f=i/N_SUB
        if not CUT-.75<f<CUT-.25:
            yield f


def drag(mm):
    """Finite response of the light pen parts to lateral travel. Filter
    each side separately so the cut imparts no jerk to the mechanism."""
    parts=[]
    cut=round((CUT-FSTART-.75)*N_SUB)+1
    for side in (mm[:cut],mm[cut:]):
        speed=np.gradient(side)*N_SUB
        speed=np.convolve(np.pad(speed,(5,3),mode='edge'),
                          (.025,.06,.111,.176,.256,.176,.111,.06,.025),'valid')
        parts.append(np.tanh(speed*.83))
    return np.concatenate(parts)


def sample_stroke(owner,components):
    """Fill existing single-key F-curves in bulk. The whole pen, ink
    feed and spring use the same subframes as the deposited line."""
    frames=np.array(list(pen_keys()),dtype=np.float32)
    stroke=np.array([nib_offset(float(f)) for f in frames],dtype=np.float32)
    for fc in base.action_curves(owner.animation_data.action):
        values=components[fc.data_path](stroke)
        fc.keyframe_points.add(len(frames)-1)
        fc.keyframe_points.foreach_set('co',np.column_stack((frames,values)).ravel())
        fc.update()
    animate(owner)


def slide(r):
    # A rectilinear slide. The pin hinges to release pen pressure when
    # threading a roll. Only the small slide and sprung arm travel.
    r.cube('Channel',(174,37.8,122),(45,5.4,29.5),'liner',.9)
    for x in (154.4,194):
        r.cube('Bearing',(x,43,122),(5.7,15.7,28.5),'dull',.81)
    for z in (113,131):
        r.shaft('Guide',(154,46,z),(194,46,z),1.78,'nickel',24)
        for x in (154.4,194):
            r.front('Oil_port',x,50.66,z,1.76,.4,'steelD',16,1.6)
            r.front('Wick',x,51.,z,1.24,.38,'ebony',16,1.02)
    car=r.empty('Crossfeed')
    r.cube('Moving_coil',(174,45.9,122),(12.8,10.,25.6),'steelD',.9,car)
    for z in (113,131):
        r.turn('Plain_bearing',(166.5,46,z),(1,0,0),
               [(0,2.43),(.18,2.87),(.45,2.97),(14.5,2.97),(14.82,2.83),(15,2.4)],
               'phosphor',car,24)
    r.front('Shoulder',174,50,122,8.5,4,'ebony',40,parent=car,edge=.87)
    r.turn('Hinge',(174,53,122),(0,1,0),
           [(0,6.4),(.8,7.),(1.33,7.),(1.6,5.2),(7.2,5.2),(7.35,5.5),(8.1,5.45),(8.5,4.7)],
           'dull',car)
    slotted(r,'Pin',(174,61.23,122),4.,-.62,'phosphor',car)
    turns=3.75
    wire=[(174+6.4*cos(a),56.4+3.86*t,122+6.4*sin(a))
          for t in (j/152 for j in range(153)) for a in (turns*tau*t+1.23,)]
    wire=[(181.5,53.,124.8),(181.,56.,126.6)]+wire+[(180.8,58.5,126.5),(179.7,57,131)]
    r.wire('Torsion',wire,.493,'polished',car)
    car.keyframe_insert(data_path='location',index=0,frame=FSTART)
    sample_stroke(car,{'location':lambda mm:mm*.001})
    return car


def arm_coord(t,d=0,z=0):
    # The light channel is bowed out under the writing load. Leave the
    # two seats fixed, including the service loop anchor at the pivot.
    arch=2.31*sin(pi*max(0.,min(1.,(t-.067)/.79)))**2
    return (88.+86*t-.246*z,47.68+7.4*t+arch+d+6.67*max(0.,1.-t/.82),99.05+23*t+z)


def capillary_clamps(r,car):
    """Folded saddles over the feed, rolled tight to the channel and
    staked on the lower flange. Sections are transverse to the blade."""
    for j,(t,h) in enumerate(CLAMPS):
        path=[(1.22,-h-.61),(1.4,-h-.9),(1.61,-h-.79),(1.66,-h-.34),
              (1.58,-1.32),(1.68,-1.09),(1.94,-1.),(2.39,-.95),
              (2.81,-.71),(3.07,-.39),(3.14,.02),(3.08,.37),
              (2.85,.7),(2.44,.97),(1.93,1.03),(.89,1.04),(.41,.92),(.33,.42)]
        v,ff=[],[]
        for i,(y,z) in enumerate(path):
            dy,dz=Vector(path[min(i+1,len(path)-1)])-Vector(path[max(0,i-1)])
            length=m.hypot(dy,dz)
            q=1.27-.16*j-.26*exp(-((i-.2)/.95)**2)
            section=((-q,-.095),(-q+.14,-.173),(q-.16,-.173),(q,-.103),
                     (q,.105),(q-.16,.173),(-q+.15,.173),(-q,.087))
            n=len(section)
            k=len(v)
            for a,b in section:
                v.append(arm_coord(t+(a-.035*z)/86,y-b*dz/length,h+z+b*dy/length))
            if i:
                for a in range(n):
                    b=(a+1)%n
                    ff.append((k+a-n,k+b-n,k+b,k+a))
        ff.extend([tuple(reversed(range(n))),tuple(range(k,k+n))])
        o=r.surface('Saddle',v,ff,'polished' if j==0 else 'nickel',car,True)
        o.data.polygons[-1].use_smooth=o.data.polygons[-2].use_smooth=False
        x,d,z=arm_coord(t,1.27,-.022)
        r.turn('Tube_stake',(x,d,z),(0,1,0),
               [(0.,.77),(.55,.79),(.73,.69),(.81,.53),(.8,.34),(.71,.24)],
               'satin',car,20)
        r.front('Dimple',x,d+.66,z,.26,.07,'steelD',14,.22,car)


def rubs(r,car,blade,stride):
    rng=random.Random(SEED+150)
    def mark(segment,side,centre,length,width):
        a,b,c,d=[Vector(blade[i*stride+j]) for i in (segment,segment+1)
                 for j in (side,side+1)]
        verts,faces=[],[]
        t0=rng.uniform(.01,.9-length)
        for i in range(13):
            t=i/12.
            u=t0+t*length
            w=width*(.11+sin(pi*t)**.6)*rng.uniform(.51,1.3)
            for h in (-1,1):
                height=centre+w*h+.063*t
                point=a.lerp(c,u).lerp(b.lerp(d,u),height)
                point.y+=.034
                verts.append(point)
            k=i*2
            if i: faces.append((k-2,k,k+1,k-1))
        return verts,faces
    for mat,lines in [('steelD',[(4,10,.42,.74,.116),(5,10,.25,.6,.082),(6,10,.4,.39,.058),
                                   (12,10,.35,.58,.058),(12,10,.45,.29,.034)]),
                      ('bare',[(5,12,.32,.68,.28),(8,10,.72,.5,.06),(9,10,.42,.68,.04),
                               (10,10,.52,.74,.057),(12,12,.64,.57,.16)])]:
        vs,fs=[],[]
        for line in lines:
            v,f=mark(*line)
            n=len(vs)
            vs.extend(v)
            fs.extend(tuple(j+n for j in face) for face in f)
        r.surface('File_marks',vs,fs,mat,car)


def spring_arm(r,car):
    # Roll-formed spring aluminium. The lip creases back along each edge.
    v,ff=[],[]
    for i,t in enumerate((-.014,.002,.055,.093,.16,.243,.31,.37,.43,.52,.6,.68,.726,.81,.89,.96,1.024)):
        w=2.12+t*2.25+.32*sin(3.*pi*t)
        section=[(-1.18,-w+.5),(-1.18,w-.46),(-.98,w-.12),(.03,w+.12),
                 (1.19,w+.1),(1.42,w-.2),(1.39,w-.55),(.93,w-.94),
                 (.87,w-1.19),(1.16,.17),(1.13,-.26),(.84,-w+1.2),
                 (1.14,-w+.97),(1.54,-w+.47),(1.57,-w+.22),(1.21,-w-.06),
                 (-.31,-w-.13),(-1.04,-w+.22)]
        k=len(v)
        n=len(section)
        for y,z in section:
            v.append(arm_coord(t,y,z))
        if i:
            for j in range(n):
                jj=(j+1)%n
                ff.append((k+j-n,k+jj-n,k+jj,k+j))
    ff+=[tuple(range(n))[::-1],tuple(range(k,k+n))]
    o=r.surface('Tapered_stylus',v,ff,'satin',car,True)
    o.data.polygons[-1].use_smooth=o.data.polygons[-2].use_smooth=False
    o.data.materials.append(r.mat('polished'))
    for i in (5,6,7,12,13,14,15):
        for j in range(i,len(ff)-2,n):
            o.data.polygons[j].material_index=1
    # Small clusters of filing lines on the flanges beside the
    # saddles, and the wipe left by a soiled cloth at the fork.
    rubs(r,car,v,n)
    # Stamping at the root, stop and a captured rivet.
    r.plate('Heel_of_arm',[(161,114.85),(167,115.4),(173.5,117.4),(173.,126.95),
                         (164.2,124.3),(161,122.6)],53.45,2.9,'steelD',car,.63)
    r.front('Lift_stop',165.1,55.89,120.12,2.24,1.03,'dull',24,1.82,car,.19)
    r.front('Staked_centre',165.1,56.87,120.12,.61,.14,'steelD',16,.49,car)
    # Folded tabs hold the black feed tube. The capillary actually enters
    # the back of the fountain and has a compliant loop to the stationary jar.
    # The two rounded fingers are punched and sprung onto the pen
    # channel. Keep a dark reveal where it passes beneath the fork.
    r.plate('Tongue',[(88.03,98.34),(93.12,98.61),(95.91,99.93),
                      (95.51,102.79),(90.2,102.56)],55.17,.62,'dull',car,.21)
    r.plate('Split_fork',[(85.31,99.96),(86.11,98.81),(87.58,98.02),
                         (89.98,97.6),(92.68,97.98),(94.64,98.46),
                         (96.35,99.22),(96.81,99.77),(96.62,100.35),
                         (96.04,100.72),(92.34,99.96),(91.67,100.22),
                         (91.58,100.67),(91.97,101.23),(95.88,102.35),
                         (96.15,102.97),(95.83,103.62),(94.92,103.87),
                         (92.08,103.8),(90.83,104.39),(89.49,104.99),
                         (87.77,105.04),(86.17,104.27),(85.21,102.82),
                         (85.01,101.53)],54.53,2.44,'nickel',car,.344)
    r.turn('Socket',(88.55,56.74,101.5),(0,1,0),
           [(-.28,2.59),(.32,2.82),(.53,2.73),(.65,2.61),(.68,2.48),(.61,2.43),
            (.65,2.37),(.74,2.17),(.65,1.87)],'polished',car,48)
    r.front('Packing',88.55,57.26,101.5,2.09,.39,'ebony',32,1.92,car)
    slotted(r,'Lock',(88.55,57.56,101.5),1.79,.62,'gilt',car)
    capillary_clamps(r,car)
    (t0,h0),(t1,h1)=CLAMPS
    path=bez([(88.64,51.33,100.66),(92.2,57.61,106.75),(96.7,56.74,105.9),
             arm_coord(t0,2.12,h0)])
    path+=bez([path[-1],arm_coord(.38,2.54,2.07),arm_coord(.48,2.72,1.13),
                arm_coord(t1,2.1,h1)],18)[1:]
    path+=bez([path[-1],(157.5,56.64,121.6),(157.8,58.1,122.2),(161.4,58.1,125.8)])[1:]
    tube=r.wire('Ink_line',path,.744,'stain',car,res=2)
    # This short unrestrained span has a little play. The two saddles
    # and the seat at each end stay fixed to the metal.
    tube.shape_key_add(name='CHART_Seated')
    bend=tube.shape_key_add(name='CHART_Breathe')
    keys=tube.data.shape_keys
    keys.name='CHART_Feedline'
    bend.slider_min=-1.
    for j in range(13,30):
        t=(j-12)/18.
        gain=sin(pi*t)**2
        bend.data[j].co+=Vector(shop((-.05*gain,.137*gain,.238*gain)))
    bend.keyframe_insert('value',frame=FSTART)
    sample_stroke(keys,{bend.path_from_id('value'):drag})
    capillary(r,path[-1])


def capillary(r,anchor):
    # Spline coordinates from a family of equal-length bends. Shape
    # keys leave the spigot in place when the moving end follows the nib.
    def bend(dx):
        pt=Vector(anchor)+Vector((dx,0,0))
        end=Vector((196.,52.,158.))
        def loop(up):
            return bez([pt,pt+Vector((12,2,13)),(145+dx*.35,47,up),(169+dx*.4,50,up)],26)+bez(
                          [(169+dx*.4,50,up),(185+dx*.4,52,up),(177,52,158),end],24)[1:]
        lo,hi=145.,193.
        for _ in range(14):
            mid=(lo+hi)/2
            pts=loop(mid)
            if sum((b-a).length for a,b in zip(pts,pts[1:]))<72.3: lo=mid
            else: hi=mid
        return pts
    line=r.wire('Service_loop',bend(0),.744,'stain',res=2)
    basis=line.shape_key_add(name='CHART_Rest')
    key=line.shape_key_add(name='CHART_Flex')
    keys=line.data.shape_keys
    keys.name='CHART_Capillary'
    key.slider_min=-1.
    a,b=bend(-10.),bend(10.)
    for p,q,u,w in zip(key.data,basis.data,a,b):
        p.co=Vector(q.co)+.5*Vector(shop(w-u))
    # Mid-sweep correction for the nonlinear part of the bend.
    bow=line.shape_key_add(name='CHART_Bow',from_mix=False)
    for p,u,w in zip(bow.data,a,b):
        p.co=shop(.5*(u+w))
    key.keyframe_insert('value',frame=FSTART)
    bow.keyframe_insert('value',frame=FSTART)
    sample_stroke(keys,{key.path_from_id('value'):lambda mm:mm*.1,
                        bow.path_from_id('value'):lambda mm:(mm*.1)**2})


def nib(r,car):
    """Swaged steel capillary with a bent, ink-blackened foot. The
    conical contact and the ink datum stay on the writing plane. The
    longer flat on the underside clears the sheet by about 1 mm."""
    # A drop of blue-black ink bridges the last fraction of a millimetre
    # to the paper. A fine dark line of dried dye above the jewel.
    at=(X,D,Z)
    for name,mat,profile in [
      ('Ink_bead','wet_ink',[(-.036,.268),(.01,.296),(.068,.246),(.201,.213),(.27,.265)]),
      ('Point','wet_ink',[(.15,.217),(.25,.288),(.48,.316),(.69,.347),(.83,.41)]),
      ('Jewel','steelD',[(.49,.298),(.565,.378),(.71,.436),(.89,.44),(1.11,.35),(1.17,.27)])]:
        r.turn(name,at,(.11,1,.04),profile,mat,car,24)
    # The lip is rolled down around the foot. It catches the meter
    # reflection along its curved shoulder as the pen comes back.
    # With each reversal the reed tips over in its compliant socket.
    # Pivot at the ink datum. The rear end can give by a quarter mm.
    reed=r.empty('Spring_foot',shop(at),car)
    reed.keyframe_insert('rotation_euler',index=2,frame=FSTART)
    sample_stroke(reed,{'rotation_euler':lambda mm:.048*drag(mm)})
    at=Vector((.088,.824,.055))
    point=Vector((.157,.565,.81)).normalized()
    # A long narrow neck leaves the last 1.4 mm of the nib in
    # silhouette. Two rings crimp the sleeve where it enters the foot.
    for name,mat,profile in [
      ('Spun_tip','argent',[(-.266,.156),(-.184,.254),(-.041,.298),(.26,.342),
                 (1.74,.375),(1.92,.43),(2.18,.456),(3.71,.46),(4.35,.438)]),
      ('Tip_sleeve','steelD',[(1.34,.349),(1.42,.549),(1.54,.701),(1.69,.714),
                 (2.37,.742),(2.54,.722),(2.61,.609),(2.68,.477)]),
      ('Wick_stain','wet_ink',[(2.51,.49),(2.64,.618),(3.28,.664),(3.53,.51)]),
      ('Tip_socket','polished',[(3.08,.533),(3.19,.802),(3.31,.934),(3.48,.96),
                 (3.66,.849),(4.15,.911),(4.37,1.04),(4.56,1.095),(4.73,1.03),
                 (5.26,.761),(5.72,.415)])]:
        r.turn(name,at,point,profile,mat,reed,28)
    # The crimp die leaves a slightly crowned flat on the collar.
    # A narrow strip of the rim takes the reflection as the reed turns.
    normal=Vector((.324,.861,.405)).normalized()
    h=point.cross(normal).normalized()
    w=h.cross(normal).normalized()
    centre=at+point*1.77-.91*point.cross(h).normalized()+.114*h+.17*normal
    flat=[(-.29,-.61),(-.06,-.76),(.19,-.68),(.25,-.51),
          (.19,.64),(.14,.836),(-.168,.846),(-.24,.623)]
    corners=[centre+u*w+v*h+t*normal for t in (-.721,.0) for u,v in flat]
    n=len(flat)
    wall=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    shell=[tuple(reversed(range(n))),tuple(range(n,n*2)),*wall]
    r.surface('Swage',corners,[f[::-1] for f in shell],'swage',reed,b=.085)
    elbow=at+point*5.44
    to_seat=Vector((10.449,15.21,11.30))-elbow
    length=to_seat.length/13.11
    at=Vector((X,D,Z))+elbow
    direction=to_seat.normalized()
    for name,mat,profile in [
      ('Ferrule','gilt',[(-.66,.534),(-.44,.969),(.04,1.078),(.88,1.04),
                            (1.17,1.49),(1.45,1.72),(1.59,1.78),(1.9,1.75),
                            (2.37,1.41),(2.55,1.3),(2.59,1.47),(2.72,1.48),(2.97,1.19)]),
      ('Felt','stain',[(2.65,1.17),(2.93,1.54),(3.58,1.61),(3.86,1.36)]),
      ('Fountain','bakelite',[(3.35,1.3),(3.54,1.89),(3.76,2.15),(4.12,2.33),
                              (7.29,2.38),(7.52,2.33),(8.,2.09),(9.,2.04)]),
      ('Keyline','dull',[(4.34,2.26),(4.49,2.49),(4.74,2.54),(5.18,2.3)]),
      ('Insulator','porcelain',[(6.34,2.32),(6.54,2.52),(8.37,2.49),(8.86,2.37)]),
      ('Collet','satin',[(8.6,2.31),(8.71,2.57),(9.18,2.78),(9.4,2.77),
                         (9.57,2.64),(9.79,2.65),(10.11,2.79),(11.43,2.75),
                         (11.98,2.5),(12.6,2.15),(13.11,1.79)]),
      ('Tail','phosphor',[(12.64,1.82),(13.87,1.68),(14.3,1.41),(14.92,.85)])]:
        r.turn(name,at,direction,[(length*h,rho) for h,rho in profile],mat,car,32)


def reservoir(r):
    """Dark flooded ink ampoule with rubber seat and a strap."""
    zaxis=(0,0,1)
    at=(216,53,138)
    r.cube('Well_clamp',(216,40.3,155),(26,11.5,38),'liner',2.82)
    r.cube('Well_seat',(216,47.2,137.9),(21.51,20.58,3.8),'ebony',1.65)
    r.turn('Ink_well',at,zaxis,[(.9,7.),(1.29,8.8),(1.94,9.84),(2.65,10.),
             (23.8,10.),(24.74,9.75),(25.5,8.91),(26.1,7.66),(26.4,7.),(29.91,7.)],
             'inkwell',n=48)
    r.turn('Collar',at,zaxis,[(26.3,7.2),(26.61,8.4),(26.85,9.1),(27.3,9.38),
             (32.4,9.38),(33.,9.),(33.4,8.5),(33.77,7.92),(33.78,7.2),(33.41,6.9)],
             'ebony',n=48)
    # Fine axial flutes on the moulded phenolic cap.
    verts,faces=[],[]
    for j in range(N_CAP_FLUTES):
        a=tau*j/N_CAP_FLUTES
        k=len(verts)
        for z in (165.56,170.14):
            for da,rad in ((-.045,9.3),(-.019,9.73),(.019,9.73),(.045,9.3)):
                verts.append((216+rad*cos(a+da),53-rad*sin(a+da),z))
        faces.extend([(k,k+1,k+5,k+4),(k+1,k+2,k+6,k+5),(k+2,k+3,k+7,k+6),
                      (k+3,k+2,k+1,k),(k+4,k+5,k+6,k+7)])
    r.surface('Flutes',verts,faces,'ebony')
    r.turn('Draw',(195.31,52,158),(1,0,0),
            [(.13,1.16),(.61,1.54),(1.22,1.64),(4.57,1.63),
             (5.4,1.97),(8.4,1.97),(9.,2.42),(11.3,2.42)],'stain',n=22)
    r.shaft('Gland',(202.,52,158),(207.4,52,158),3.29,'phosphor',6,edge=.22)
    r.shaft('Seal_ring',(201.46,52,158),(202.62,52,158),2.29,'nickel',24,edge=.19)
    r.turn('Band',at,zaxis,[(6.7,9.94),(6.99,10.28),(7.28,10.35),(10.58,10.35),
                           (10.94,10.26),(11.,9.94)],'dull',n=48)
    for sign in SIDES:
        r.cube('Strap_end',(216+10*sign,48.4,146.9),(.78,10.,4.18),'dull',.27)
    # Subdued ceramic dots for the fill. No lettering on the vial.
    for z in (152.,160.):
        r.front('Fill_mark',216,62.91,z,.63,.12,'decal',16)


def controls(r):
    a=221
    z=63
    axis=(0,1,0)
    r.plate('Legend',[(213,45),(229,45),(229,81),(213,81)],35.95,.52,'liner',b=.24)
    r.turn('Switch_base',(a,36.35,z),axis,
           [(-.49,9.5),(.16,9.8),(.82,9.6),(1.,8.8),(1.03,8.3),(1.42,7.8)],
           'steelD',n=40)
    nut=r.front('Feed',a,37.42,z,7.73,4.55,'dull',6,edge=.36)
    nut.rotation_euler.rotate_axis('Z',.22)
    r.turn('Bushing',(a,41.89,z),axis,[(0.,5.46),(.63,5.55),(1.1,5.41),(1.21,4.79),
             (3.5,4.81),(4.27,4.6),(5.,4.14),(5.31,3.87),(5.07,3.39)],'nickel')
    r.front('Seal',a,46.85,z,3.61,.72,'ebony',24,3.25,edge=.23)
    r.turn('Toggle',(a,46.79,z),(0,1,.355),[(0.,2.67),(1.03,2.52),(2.6,2.1),
           (11.19,2.06),(14.,2.42),(15.5,2.76),(16.48,2.5)],'polished')
    r.turn('Toggle_tip',(a,60.9,68.),(0,1,.355),
           [(-.28,2.74),(-.17,3.41),(.36,3.52),(7.51,3.34),(8.09,3.12),(8.48,2.78),(8.57,2.53)],
           'ceramic')
    r.front('Zero',254,35.8,z,7,1.65,'liner',36,edge=.65)
    r.turn('Zero_bezel',(254,37.21,z),axis,
           [(-.9,5.91),(.25,6.1),(.92,5.7),(1.01,5.5),(.99,4.61),(.86,4.56)],'dull')
    slotted(r,'Calibration',(254.,37.63,z),4.39,.38,'nickel',n=20)
    r.wire('Range',[(254+8.9*cos(a),36.035,63+8.9*sin(a)) for a in
                   (pi*(.15+.7*j/40) for j in range(41))],.164,'decal',res=0)
    penprint(r,'Engraving',[('-',244.78,36.029,62,3.25),('+',263.2,36.029,62,3.25),
                            ('I',221,36.49,74.6,4.42),('0',221,36.49,47.21,3.74)],'decal')


def terminals(r):
    r.cube('Terminal_bed',(251,36.3,116),(29.2,2.4,39.6),'liner',1.08)
    r.cube('Terminal_strip',(251,39.5,116),(27.61,4.3,37.5),'fibre',1.02)
    for j in range(N_LEADS):
        x=244+14*(j%2)
        z=105+11*(j//2)
        r.front('Lug',x,41.2,z,4.26,1.6,'steelD',24,edge=.31)
        crimp=r.front('Crimp',x,42.33,z,3.57,4.84,'dull',6,edge=.26)
        crimp.rotation_euler.rotate_axis('Z',r.rng.uniform(-.38,.38))
        r.front('Cu_end',x,47.,z,2.39,1.55,'phosphor',20,edge=.18)
        sleeve=('bakelite','ebony','earth')[j//2]
        r.turn('Sheath',(x,47.84,z),(0,1,0),[(0,2.49),(.45,2.87),(1.23,2.87),
               (1.34,2.48),(2.04,2.47),(2.34,2.83),(2.99,2.85),(5.17,2.61),(5.94,1.96)],
               sleeve,n=20)
    for j in range(N_LEADS//2):
        z=105+11*j
        r.wire('Bridge',[(251-7*cos(pi*t/24)+(-1.21+j)*sin(pi*t/12),
                          52+(10.,14.71,12.08)[j]*sin(pi*t/24),
                          z-(2.9,5.1,2.4)[j]*sin(pi*t/24)) for t in range(25)],
               1.32,'vinyl' if j!=2 else 'earth',res=2)


def build():
    """Install one independent, fully keyed recorder in base's London bay."""
    r=Recorder()
    finishes(r)
    material_texture(r)
    blemishes(r)
    housing(r)
    writing_index(r)
    for i,z in enumerate(AXLES):
        drum(r,z,i)
    chart_stock(r)
    edge_clips(r)
    scale_strip(r)
    fasteners(r)
    car=slide(r)
    spring_arm(r,car)
    nib(r,car)
    reservoir(r)
    controls(r)
    terminals(r)
