"""One more portion | slate setts in the rain, outside the pass. Metres, world XY.
The six quiet water levels are an interface with LIFE. Only shade ripples here.
Start with moving_bump and texture_setts for the S1 gold path. The film and
pool normals are independent. All scatter avoids the ring discs. Mesh batches
are grouped by material family and purpose, one shared road call at the origin.
"""
from math import pi, tau, sin, cos, sqrt
from random import Random
import bpy
from mathutils import Vector, Euler
from mathutils.bvhtree import BVHTree
import base
import shared as s
import craft

P = 'STREET_'
ROAD_SEED, WATER_SEED, SEAT_SEED, LITTER_SEED = 1327, 288, 513, 7421
RIDGES, JOINTS, CHIPS, REPLACED, CUTS, PLUGS, HEELS = 19,23,16,8,4,5,5
LEAVES, CRUSHED, STEMS, SCRAPS, NEWS, BUTTS, MATCHES = 51,7,28,16,7,12,9
GRIT, HEAPS, STRINGS, SILTS, OIL = 63,17,11,9,2
OFFCUTS, TIES, SEAMS = 6,4,42
REEDS, LANE_ROWS, LANE_COLUMNS = 46,17,5
LANE_END=5.48
# Stopcocks and surface defects are placed in the gaps between water patches.
ACCESS=((-2.168,-5.33,.163,.27),(.746,-5.605,.091,-.135))
FISSURES, BANKS, FROTH=24,36,11
# Small-pool index, phase, drift distance and starting angle.
FLOATERS=((0,1.244,.308,.43),(3,4.21,.244,-.70))
# Flag centre and the two vertices at which a fracture meets the top rim.
SPLITS=((-0.60,-4.96,4,12),(-3.60,-5.60,2,13),(-1.5,-6.56,3,14),
        (1.8,-6.24,5,13),(-3.9,-4.64,4,15),(-2.4,-4.32,4,13),(1.2,-4.96,3,13),
        (-.3,-7.2,2,12),(.6,-5.6,5,14),(-2.1,-5.28,2,14),(-.9,-4.64,4,15))
SPRIG=(1.205,-5.635,.255,.354)
GREENS=((-2.765,-5.275,.26,.159,4),(1.055,-5.92,2.67,.117,2))
PEELS=((.14,-6.56,-.62,.038),(-2.91,-5.8,.57,.031),(-2.843,-5.782,1.32,.016))
SHERDS=((.595,-4.845,.38,.090),(.536,-4.862,-.46,.037),(.49,-4.91,.17,.023))
CAPS=((-3.36,-5.265),(-3.405,-5.22),(-1.315,-6.46),(-3.755,-5.74))

# Keep these subordinate puddles disjoint from base.POOLS at the common Z.
SMALL = ((-.961,-6.91,.414,.34), (-.28,-6.62,.202,.11),
         (-4.64,-5.61,.46,.27), (-1.77,-4.79,.425,.216),
         (1.05,-5.05,.36,.20),(2.63,-4.40,.43,.16),
         (-.67,-3.39,.66,.13), (-2.81,-3.62,.52,.32),
         (1.43,-2.78,.70,.28), (-1.26,-2.24,.54,.24),
         (3.56,-6.43,.50,.16),(-4.77,-4.22,.30,.26))
# Smaller pools at the hollow joints outside the six storm patches.
HOLLOWS=((1.122,-6.147,.467,.185),(-2.487,-5.834,.259,.174),
         (-.686,-4.912,.342,.129),(-2.246,-4.316,.375,.116),
         (.559,-5.387,.231,.127))

# X, Y, seat height, pitch, yaw. The tipped stool rests against the SE table leg.
STOOLS = ((-1.325,-1.315,.323,-.412,.045), (-2.111,-.567,.302,0.,-.163),
          (-1.166,-.365,.334,0.,.237))
CRATE=(-1.695,-.332,0)
CRATE_ROT=(0,0,-.103)
PAIL=(-1.792,-1.308,0)

# Most debris hugs the steps, or is caught where water reaches a flag edge.
# Scatter centres are allowed near a pool lip but never on LIFE's central disc.
DRIFTS = ((-4.62,-6.06),(-3.49,-7.205),(-2.52,-6.10),(-2.25,-7.25),
          (-1.57,-5.00),(-.21,-6.421),(.58,-5.18),(.916,-7.26),
          (1.98,-6.37),(2.38,-4.66),(1.6,-4.92),(-3.85,-4.54),
          (-1.65,-4.17),(.32,-3.59),(1.07,-1.706),(-.36,-1.487),(-.82,-7.30))


# Joined mesh helpers in object-local metres. Scatter batches use the world origin.
class Batch:
    def __init__(self):
        self.v, self.f, self.slots, self.mats = [],[],[],[]

    def pts(self,coords):
        i=len(self.v)
        self.v.extend(tuple(pt) for pt in coords)
        return list(range(i,len(self.v)))

    def face(self,indices,m):
        if m not in self.mats: self.mats.append(m)
        self.slots.append(self.mats.index(m))
        self.f.append(tuple(indices))

    def join(self,a,b,m,close=True):
        for i in range(0 if close else 1,len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),m)

    def box(self,pt,sz,m,rot=s.ZERO):
        mat=Euler(rot).to_matrix()
        vv=self.pts(Vector(pt)+mat@Vector(p) for p in s._cuboid(s.ZERO,sz))
        for face in s._FACES: self.face([vv[k] for k in face],m)

    def tube(self,points,r,m,n=5):
        pts=list(map(Vector,points))
        v=Vector((0,0,1))
        for i,o in enumerate(pts):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            if abs(v.dot(t))>.98: v=Vector((1,0,0))
            u=v.cross(t).normalized()
            v=t.cross(u)
            r1=r[i] if isinstance(r,(list,tuple)) else r
            ring=self.pts(o+r1*(cos(k*tau/n)*u+sin(k*tau/n)*v) for k in range(n))
            if i: self.join(last,ring,m)
            else: self.face(ring[::-1],m)
            last=ring
        self.face(last,m)

    def object(self,col,name,pos=s.ZERO,rot=s.ZERO,bevel=0.,smooth=False,segments=1):
        if not self.f: return
        o=s._mesh(P+name,self.v,self.f,self.mats[0],pos,rot,col=col,smooth=smooth)
        for m in self.mats[1:]: o.data.materials.append(m)
        o.data.polygons.foreach_set('material_index',self.slots)
        if bevel:
            s._bevel(o,bevel)
            o.modifiers[0].segments=segments
        return o


def mat(n,h,rough=.41,grain=14,coat=.0,metal=.0,wear=None,depth=.0006,stretch=(1,1,1)):
    return s._mat(P+n,h,rough,metal,grain,depth,stretch,wear,coat,.48)


# Water surfaces and the moving film on the common slate.
def moving_bump(tree,flow=False):
    """Translate a pair of differently stretched, changing wave fields, in metres."""
    node,link=tree.nodes.new,tree.links.new
    world=node('ShaderNodeNewGeometry')
    world.location=(-1470,0)
    last=None
    waves = ((.33,.001,12.,.42,1.6,.003),(.29,.0,36.,.25,1.4,.00075)) if flow else (
             (.122,.052,4.5,1.22,1.67,.0205),(.077,-.041,16.8,.76,2.26,.00512))
    for i,(u,v,scale,dx,dy,h) in enumerate(waves):
        y=380-i*530
        mv=node('ShaderNodeVectorMath')
        mv.location=(-1250,y)
        mv.operation='SUBTRACT'
        link(world.outputs['Position'],mv.inputs[0])
        for j,speed in enumerate((u,v)):
            if speed: craft.drift(mv.inputs[1],'default_value',j,speed/24.)
        shape=node('ShaderNodeVectorMath')
        shape.operation='MULTIPLY'
        shape.location=(-1050,y)
        shape.inputs[1].default_value=(dx,dy,1.)
        link(mv.outputs[0],shape.inputs[0])
        n=node('ShaderNodeTexNoise')
        n.location=(-840,y)
        n.noise_dimensions='4D'
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=1.45
        n.inputs['Roughness'].default_value=.48
        craft.drift(n.inputs['W'],'default_value',None,(.30+i*.5)/24/scale)
        link(shape.outputs[0],n.inputs['Vector'])
        b=node('ShaderNodeBump')
        b.location=(-600+i*180,y)
        b.inputs['Distance'].default_value=h
        b.inputs['Strength'].default_value=.91
        if not flow:
            # The brisk phases bring sharp little transverse ripples in behind
            # the longer swell. Eases out again over 12 to 25 frames.
            gain=b.inputs['Strength']
            for frame,amp in [(-8,.69),(5,.76),(18,.99),(37,.67),(47,.84),
                              (61,.93),(73,.71),(84,1.),(92,.95),(113,.63),(129,.83)]:
                gain.default_value=amp if i==0 else max(.45,1.7*amp-.697)
                gain.keyframe_insert('default_value',frame=frame+2*i)
        link(n.outputs['Fac'],b.inputs['Height'])
        if last: link(last,b.inputs['Normal'])
        last=b.outputs[0]
    tree.animation_data.action.name=P+('run east' if flow else 'light wind')
    return last


def water():
    # Sheet approximation: straight through the millimetre-deep water to the actual
    # grout and flags, with a Fresnel reflection. No refraction caustics.
    m=bpy.data.materials.new(P+'rain standing on stone')
    m.use_nodes=True
    t=m.node_tree
    t.nodes.clear()
    node,link=t.nodes.new,t.links.new
    normal=moving_bump(t)
    mirror=node('ShaderNodeBsdfAnisotropic')
    mirror.location=(-185,40)
    mirror.inputs['Color'].default_value=(.98,.99,1.,1.)
    haze=node('ShaderNodeMapRange')
    haze.location=(-352,-513)
    haze.inputs['From Min'].default_value=.473
    haze.inputs['From Max'].default_value=.595
    haze.inputs['To Min'].default_value=.038
    haze.inputs['To Max'].default_value=.126
    link(next(n for n in t.nodes if n.type=='TEX_NOISE').outputs[0],haze.inputs[0])
    link(haze.outputs[0],mirror.inputs['Roughness'])
    link(normal,mirror.inputs['Normal'])
    fres=node('ShaderNodeFresnel')
    fres.location=(-150,410)
    fres.inputs['IOR'].default_value=1.333
    link(normal,fres.inputs['Normal'])
    back=node('ShaderNodeBsdfTransparent')
    back.location=(-150,240)
    back.inputs[0].default_value=(.719,.742,.751,1.)
    mix=node('ShaderNodeMixShader')
    mix.location=(70,180)
    tide=node('ShaderNodeAttribute')
    tide.attribute_name='STREET_tide'
    tide.location=(-559,642)
    width=craft._math(t,'SUBTRACT',1.,tide.outputs['Fac'])
    width.node.location=(-319,671)
    reflect=craft._math(t,'MULTIPLY',fres.outputs[0],width)
    reflect.node.location=(-68,688)
    # Boost only the thin reflected lobe. A second reflection from
    # the stone underneath otherwise masks the movement of the sheet.
    sheen=craft._math(t,'MULTIPLY',reflect,1.282,clamp=True)
    sheen.node.location=(122,661)
    link(sheen,mix.inputs[0])
    link(back.outputs[0],mix.inputs[1])
    link(mirror.outputs[0],mix.inputs[2])
    out=node('ShaderNodeOutputMaterial')
    out.location=(310,180)
    link(mix.outputs[0],out.inputs['Surface'])
    return m


def water_edge(o,values):
    attr=o.data.attributes.new('STREET_tide','FLOAT','POINT')
    attr.data.foreach_set('value',values)


def pools(col):
    rng=Random(WATER_SEED)
    mat=water()
    for num,(x,y,a,b) in enumerate(base.POOLS+SMALL+HOLLOWS):
        big=num<len(base.POOLS)
        hollow=num>=len(base.POOLS)+len(SMALL)
        count=176 if big else 49 if hollow else 60
        v=[(0,0,0)]
        edge=[0.]
        f=[]
        modes=[(k,w,rng.random()*tau) for k,w in [(3,.041),(5,.045),(9,.042),(15,.028),(29,.016)]]
        for i in range(count):
            t=i*tau/count
            r=.905+sum(w*cos(k*t+p) for k,w,p in modes)+rng.uniform(-.033,.033)
            r=max(.79,min(.998,r))
            if hollow:r=max(.536,min(.998,.757+2.37*(r-.874)))
            # Exactly horizontal through even the widest rain ring.
            # Wicking margin feathers into a thin film over the porous high spots.
            reach=.79+.21*cos(9*t)
            for scale,z,w in [(r*.50 if hollow else .757,0,0),(r-.016,0,.59*reach),(r,-.0006,.83),(r+.002,-.005,.95)]:
                v.append((a*cos(t)*scale,b*sin(t)*scale,z))
                edge.append(w)
            j=1+4*i
            k=1+4*((i+1)%count)
            f.append((0,j,k))
            for p in range(3): f.append((j+p,j+p+1,k+p+1,k+p))
        o=s._mesh(P+('pool ' if big else 'shallow ')+str(num),v,f,mat,(x,y,base.POOL_Z),col=col)
        water_edge(o,edge)
    return mat


def wet_seams(col,ground,m):
    """Shallow ribbons where drainage has followed mortar into the cracks."""
    rng=Random(WATER_SEED+5)
    q=Batch()
    edge=[]
    # Use actual flag pitch. Every ribbon has a shallow belly, interrupted lip and
    # an erratic width. No water above the protected surfaces.
    used=set()
    for i in range(SEAMS):
        for attempt in range(300):
            row=rng.randrange(12,24)
            column=rng.randrange(-7,5)
            horizontal=rng.random()<.73
            key=(column,row,horizontal)
            x=.60*(column-.5*(row%2)+(.5 if horizontal else 0))
            y=-.32*(row+(0 if horizontal else .5))
            if key in used or in_centres(x,y,.035): continue
            if horizontal or y> -7.28:
                used.add(key)
                break
        extent=rng.uniform(.124,.283) if horizontal else rng.uniform(.084,.155)
        w=rng.uniform(.014,.079)
        phase=rng.random()*pi
        ab=(1,0) if horizontal else (0,1)
        wet=rng.uniform(.08,.37)
        prev=None
        for j in range(17):
            u=j/16
            t=extent*(2*u-1)
            cx,cy=x+ab[0]*t,y+ab[1]*t
            if in_centres(cx,cy,w): prev=None; continue
            samples=[]
            for k in [-1,-.52,0,.5,1]:
                b=k*w*(.09+.91*sin(pi*u)**.45)*rng.uniform(.37,1.)*(.87+.15*cos(j+.21*k+phase))
                px,py=cx-b*ab[1],cy+b*ab[0]
                z=ground.cells.get(ground.key(px,py),0.)
                rise=(1-abs(k)**4)*.00065-.00023
                samples.append((px,py,min(.00194,z+rise)))
                edge.append(min(1.,wet+.57*abs(k)**2+.18*abs(2*u-1)**2))
            ring=q.pts(samples)
            if prev: q.join(ring,prev,m,False)
            prev=ring
    o=q.object(col,'seepage',smooth=True)
    water_edge(o,edge)


def wash_group():
    """The stone normals stay still. Let small films of draining water on the
    lowest parts of all the flags briefly pick up light in the same draught."""
    t=bpy.data.node_groups.new(P+'runback','ShaderNodeTree')
    t.interface.new_socket(name='Height',in_out='OUTPUT',socket_type='NodeSocketFloat')
    node,link=t.nodes.new,t.links.new
    geo=node('ShaderNodeNewGeometry')
    geo.location=(-925,0)
    offset=node('ShaderNodeVectorMath')
    offset.location=(-690,0)
    offset.operation='SUBTRACT'
    link(geo.outputs[0],offset.inputs[0])
    craft.drift(offset.inputs[1],'default_value',0,.073/24)
    craft.drift(offset.inputs[1],'default_value',1,.031/24)
    shape=node('ShaderNodeVectorMath')
    shape.location=(-485,0)
    shape.operation='MULTIPLY'
    shape.inputs[1].default_value=(.87,1.81,1.)
    link(offset.outputs[0],shape.inputs[0])
    n=node('ShaderNodeTexNoise')
    n.location=(-285,0)
    n.noise_dimensions='4D'
    n.inputs['Scale'].default_value=15.3
    n.inputs['Detail'].default_value=1.32
    n.inputs['Roughness'].default_value=.48
    link(shape.outputs[0],n.inputs['Vector'])
    craft.drift(n.inputs['W'],'default_value',None,.65/24/15.3)
    out=node('NodeGroupOutput')
    out.location=(26,0)
    link(n.outputs['Fac'],out.inputs[0])
    t.animation_data.action.name=P+'moving film'
    return t


def texture_setts(stones):
    """Let low patches hold a much clearer image than the foot-polished highs.
    Use the same stone, clouds and coating as the front view of the shop.
    """
    film=wash_group()
    for m in stones:
        t=m.node_tree
        p=craft.principled(m)
        link=t.links.new
        cloud,fine=sorted((n for n in t.nodes if n.type=='TEX_NOISE'),key=lambda n:n.inputs['Scale'].default_value)
        coarse=p.inputs['Coat Normal'].links[0].from_node
        coarse.inputs['Strength'].default_value=.79
        coarse.inputs['Distance'].default_value=.0129
        # Keep the outer surface smoother than the pores.
        speck=t.nodes.new('ShaderNodeBump')
        speck.location=(-80,-490)
        speck.inputs['Strength'].default_value=.62
        speck.inputs['Distance'].default_value=.00385
        link(fine.outputs[0],speck.inputs['Height'])
        link(coarse.outputs[0],speck.inputs['Normal'])
        wash=t.nodes.new('ShaderNodeGroup')
        wash.node_tree=film
        wash.location=(-148,-807)
        wet=t.nodes.new('ShaderNodeBump')
        wet.location=(94,-526)
        wet.inputs['Distance'].default_value=.0084
        link(speck.outputs[0],wet.inputs['Normal'])
        link(wash.outputs[0],wet.inputs['Height'])
        link(wet.outputs[0],p.inputs['Coat Normal'])
        # Variable grip of differently worn flags.
        g=t.nodes.new('ShaderNodeNewGeometry')
        g.location=(-1460,-660)
        island=craft._math(t,'MULTIPLY_ADD',g.outputs['Random Per Island'],.212)
        island.node.inputs[2].default_value=-.106
        # Break broad reflections on grain ridges. Crevices hold the
        # smooth continuous film. Drier raised grains are nearly matte.
        speckle=craft._math(t,'MULTIPLY_ADD',fine.outputs[0],.39)
        speckle.node.inputs[2].default_value=-.195
        relief=craft._math(t,'ADD',speckle,cloud.outputs[0])
        speckle.node.location=(-1280,-1030)
        relief.node.location=(-1020,-1030)
        glaze=craft._math(t,'ADD',island,relief)
        for i,n in enumerate((island.node,glaze.node)): n.location=(-1200+i*219,-693)
        r=p.inputs['Coat Roughness'].links[0].from_node
        r.inputs['From Min'].default_value=.451
        r.inputs['From Max'].default_value=.591
        r.inputs['To Min'].default_value=.032
        r.inputs['To Max'].default_value=.487
        link(glaze,r.inputs[0])
        weight=t.nodes.new('ShaderNodeMapRange')
        weight.location=(-491,-821)
        weight.inputs['From Min'].default_value=.404
        weight.inputs['From Max'].default_value=.585
        weight.inputs['To Min'].default_value=.985
        weight.inputs['To Max'].default_value=.271
        link(glaze,weight.inputs[0])
        link(weight.outputs[0],p.inputs['Coat Weight'])
        link(weight.outputs[0],wet.inputs['Strength'])
        p.inputs['Coat IOR'].default_value=1.333
        if 'cement plug' in m.name:
            # Sand aggregate drinks the water faster than the old granite.
            cloud.inputs['Scale'].default_value=10.3
            fine.inputs['Scale'].default_value=59.
            weight.inputs['To Min'].default_value=.63
            weight.inputs['To Max'].default_value=.23
            r.inputs['To Min'].default_value=.183
            r.inputs['To Max'].default_value=.573
            rr=p.inputs['Roughness'].links[0].from_node
            rr.inputs['To Min'].default_value=.34
            rr.inputs['To Max'].default_value=.73


# Shared setts, hand-dressed crowns in the S1 strip, patching and ironwork.
def lane(root,stone,bed):
    rng=Random(ROAD_SEED)
    v,f,slots=[],[],[]
    x0,x1=base.LANE_X
    dx,dy=s.PITCH
    for j in range(LANE_ROWS):
        rise=LANE_END-j*dy if j==LANE_ROWS-1 else dy
        for i in range(LANE_COLUMNS):
            a=max(x0,x0+i*dx-(.27 if j%2 else 0))
            b=min(x1,x0+(i+1)*dx-(.27 if j%2 else 0))
            k=len(v)
            v+=s._cuboid(((a+b)/2,j*dy+.5*rise,rng.uniform(-.034,-.031)),(b-a-.007,rise-.007,.065))
            f.extend([tuple(k+l for l in face) for face in s._FACES])
            slots.extend([rng.randrange(len(stone))]*6)
    o=s._mesh(P+'lane',v,f,stone[0],parent=root,col=root.users_collection[0])
    for m in stone[1:]: o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index',slots)
    s._bevel(o,.006).modifiers[0].segments=1
    s._box(P+'lane bed',root,bed,((x0+x1)/2,LANE_END*.5,-.067),(x1-x0,LANE_END,.09))


def paving(col):
    root=s.street(position=(sum(base.STREET_X)*.5,base.FRONT,base.ROAD_Z),prefix=P,collection=col)
    flags=next(o for o in root.children if o.name==P+'flags')
    flags.modifiers[0].segments=1
    bed=next(o for o in root.children if o.name==P+'bed')
    lane(root,list(flags.data.materials),bed.active_material)
    run=next(o for o in root.children if o.name==P+'runoff')
    channel=run.active_material
    normal=moving_bump(channel.node_tree,True)
    p=craft.principled(channel)
    for key in ['Normal','Coat Normal']:
        channel.node_tree.links.new(normal,p.inputs[key])
    return root,flags


def fracture(q,rim,a,b,stone,dark,seed,patch=None):
    """Split the crown across two points of its rim. The two slightly
    different inclines and the sunken seam are continuous with the flag."""
    rng=Random(seed)
    south,north=Vector(q.v[rim[a]]),Vector(q.v[rim[b]])
    span=rng.uniform(.0041,.0095)
    shear=rng.uniform(-.053,.069)
    chain=[]
    count=rng.randrange(14,23)
    for i in range(1,count):
        t=i/count
        c=south.lerp(north,t)
        c.x+=shear*sin(t*pi)+rng.uniform(-.02,.02)
        w=span*rng.uniform(.61,1.46)
        if i==count//2: w*=1.72
        row=q.pts(c+Vector((w*x,0,w*z)) for x,z in [
            (-1,0),(-.55,-.17),(-.26,-1),(.30,-1.1),(.52,-.28),(1,0)])
        if chain:
            for j in range(5):
                q.face((chain[-1][j],chain[-1][j+1],row[j+1],row[j]),dark if j==2 else stone)
        else:
            for j in range(5): q.face((rim[a],row[j+1],row[j]),stone)
        chain.append(row)
    for j in range(5): q.face((chain[-1][j],chain[-1][j+1],rim[b]),stone)
    q.face(rim[a:b+1]+[row[-1] for row in reversed(chain)],stone)
    q.face(rim[b:]+rim[:a+1]+[row[0] for row in chain],patch or stone)


def hand_cut(col,flags):
    """Retain the common survey, materials, stagger and crown levels.
    Give the camera-facing flags dressed sides and two sloping shoulders.
    No heavier bevel modifier needed on the other 3/4 of the street.
    """
    rng=Random(ROAD_SEED+5)
    q=Batch()
    v=flags.data.vertices
    f=flags.data.polygons
    old=list(flags.data.materials)
    new=[s.wet_stone(P+'repair '+str(i),h) for i,h in enumerate(('#918B7A','#36383D','#895F49'))]
    # Quick cement repairs sawed across the course. The remaining flag
    # is shorter but the shared survey, stone at the sides and courses stay put.
    patches={(1.2,-6.24):(2,14),(.6,-6.88):(4,12),
             (-1.2,-4.96):(3,14),(-1.8,-4.32):(4,12),(.9,-5.28):(2,14),
             (-.9,-7.2):(3,13),(-2.4,-5.6):(2,13)}
    cement=[s.wet_stone(P+'cement plug '+str(i),h) for i,h in enumerate(('#927D62','#76796F','#60574B'))]
    visible=[]
    for start in range(0,len(v),8):
        x,y,z=(v[start+4].co+v[start+6].co)*.5
        if -5.72<x<3.38 and -7.67<y<-3.20:
            visible.append(start)
    chosen=rng.sample(visible,REPLACED+CUTS)
    # The hatch crops the old missing corners and most of the later infill.
    # Pick the exposed strips between patches of standing water as well.
    missing={(.6,-6.24):1,(-2.1,-5.92):1,(-1.5,-4.64):1,(0.,-4.96):0}
    infill={(.9,-5.28):2,(-1.2,-4.96):1,(-2.4,-5.6):0,
            (-2.1,-7.2):1,(0.,-6.88):0,(-1.8,-4.32):2,
            (-.3,-6.56):1,(1.2,-6.24):0}
    outside_v,outside_f,outside_idx=[],[],[]
    damage=[]
    for start in range(0,len(v),8):
        index=f[start//8*6].material_index
        if start not in visible:
            k=len(outside_v)
            outside_v.extend(tuple(v[start+l].co) for l in range(8))
            outside_f.extend(tuple(k+l for l in face) for face in s._FACES)
            outside_idx.extend([index]*6)
            continue
        replacement=start in chosen[:REPLACED]
        broken=start in chosen[REPLACED:]
        stone=new[chosen.index(start)%len(new)] if replacement else old[index]
        corners=[v[start+4+l].co.copy() for l in range(4)]
        x,y,z=(corners[0]+corners[2])*.5
        address=(round(x,1),round(y,2))
        if address in infill:
            replacement=True
            stone=new[infill[address]]
        broken=broken or address in missing
        bevel=rng.uniform(.0055,.0157) if not replacement else .0041
        which=(rng.choice([2,3]) if y < -7.36 else rng.randrange(4)) if broken else -1
        if broken:
            safe=[k for k,p in enumerate(corners) if p.y>-7.49 and not in_centres(p.x,p.y,.19)]
            which=missing.get(address,safe[0] if safe else which)
        edge=[]
        # clip the corners and nibble one or two bites out of some long edges
        for j,b in enumerate(corners):
            a=corners[j-1]
            c=corners[(j+1)%4]
            left=(a-b).normalized()
            right=(c-b).normalized()
            d1,d2=rng.uniform(.003,.013),rng.uniform(.003,.013)
            if j==which:
                d1,d2=rng.uniform(.07,.148),rng.uniform(.072,.157)
                damage.append((b, left*d1, right*d2))
            edge.append(b+left*d1)
            if j==which:
                for f1,f2 in [(.63,.36),(.57,.52),(.31,.79)]:
                    edge.append(b+left*(f1*d1)+right*(f2*d2))
            edge.append(b+right*d2)
            n=5 if j%2==0 else 3
            for k in range(1,n):
                off=rng.uniform(-.0008,.0046)
                if not replacement and rng.random()<.223: off+=rng.uniform(.004,.023)
                # Shorten the lip along either side of a missing corner.
                u=(k+rng.uniform(-.29,.29))/n
                skip=.157/(c-b).length
                if j==which: u=skip+u*(1-skip)
                if (j+1)%4==which: u*=1-skip
                edge.append(b.lerp(c,u)+left*off)
        lip=[]
        for j,pt in enumerate(edge):
            # Bisector of adjacent segments points towards the centre.
            tang=(pt-edge[j-1]).normalized()+(edge[(j+1)%len(edge)]-pt).normalized()
            inset=Vector((-tang.y,tang.x,0)).normalized()
            room=min((pt-edge[j-1]).length,(edge[(j+1)%len(edge)]-pt).length)
            r=min(bevel*rng.uniform(.55,1.67),room*.412)
            jitter=rng.uniform(.74,1.12)
            lip.append((pt,inset*r,r*jitter))
        rings=[]
        for shift,raise_by in [(0,-1),(.25,-.43),(1,0)]:
            ring=q.pts(pt+shift*inset+Vector((0,0,raise_by*h)) for pt,inset,h in lip)
            if rings: q.join(rings[-1],ring,stone)
            else:
                low=q.pts(pt-Vector((0,0,.065)) for pt,_,_ in lip)
                q.face(low[::-1],stone)
                q.join(low,ring,stone)
            rings.append(ring)
        split=next(((a,b) for u,vv,a,b in SPLITS if abs(u-x)<.01 and abs(vv-y)<.01),None)
        if address in patches and not broken:
            fracture(q,rings[-1],*patches[address],stone,old[-1],ROAD_SEED+start,
                     cement[list(patches).index(address)%3])
        elif split and not broken:
            fracture(q,rings[-1],*split,stone,old[-1],ROAD_SEED+start)
        else:
            q.face(rings[-1],stone)
    # Reuse the original flag object and mesh ID for the surrounding setts
    me=flags.data
    me.clear_geometry()
    me.from_pydata(outside_v,[],outside_f)
    me.polygons.foreach_set('material_index',outside_idx)
    me.update()
    q.object(col,'dressed crowns')
    return old+new+cement,damage


def repairs(col,damage,ground):
    rng=Random(ROAD_SEED+6)
    binder=[mat('cement '+str(i),h,.46,32,.36,wear='#48463C',depth=.0019)
            for i,h in enumerate(('#756D57','#484640','#58514D','#434546'))]
    q=Batch()
    for o,l,r in damage:
        # Exposed bed with a few little angular pieces still partly attached.
        a=q.pts([o-Vector((0,0,.010)),o+l-Vector((0,0,.006)),o+r-Vector((0,0,.009))])
        q.face(a[::-1],binder[1])
        for j in range(11):
            u,v=rng.uniform(.05,.57),rng.uniform(.04,.47)
            pt=o+u*l+v*r
            pebble(q,rng,pt.x,pt.y,pt.z-.009,rng.uniform(.007,.017),.006 if in_centres(pt.x,pt.y,.03) else .011,rng.choice(binder))
    q.object(col,'crumbled corners')
    used=set()
    for kind,count in [('ridges',RIDGES),('grouted repairs',JOINTS),('mortar spalls',PLUGS)]:
        q=Batch()
        for j in range(count):
            for _ in range(128):
                row=rng.randrange(12,23)
                x=(rng.randrange(-7,4)-.5*(row%2))*.6
                y=-row*.32
                horiz=(rng.random()<.40)
                if horiz: x+=.294
                else: y-=.159
                if (x,y) in used or in_centres(x,y,.165): continue
                if any((x-a)**2+(y-b)**2<(r+.18)**2 for a,b,r,_ in ACCESS): continue
                used.add((x,y))
                break
            orient=Vector((1,0,0) if horiz else (0,1,0))
            side=Vector((-orient.y,orient.x,0))
            mid=Vector((x,y,0))
            half=rng.uniform(.042,.14)* (1.68 if horiz else 1.)
            tone=rng.choice(binder)
            ridge=kind=='ridges'
            plug=kind=='mortar spalls'
            if plug:
                half=max(.044,half*.505)
                if j==4:
                    mid=Vector((.0,-5.12,0))
                    orient=Vector((1,0,0))
                    side=Vector((0,1,0))
            if ridge: mid+=side*rng.choice([.012,-.012])
            h=rng.uniform(.002,.005) if ridge else rng.uniform(.0003,.003)
            if plug: h=.014
            w=rng.uniform(.004,.012) if ridge else rng.uniform(.009,.023)
            if plug:w=max(w,.019)
            n=10
            for k in range(n+1):
                u=k/n
                c=mid+orient*(2*u-1)*half+side*rng.uniform(-w*.21,w*.18)
                width=w*(.07+sin(u*pi)**.46)*rng.uniform(.68,1.21)
                z=h*(.2+sin(pi*u)**.8)+rng.uniform(-.0015,.0012)
                row=q.pts(c+side*(d*width)+Vector((0,0,z+dz)) for d,dz in [(-1,-.012),(-.61,-.001),(.28,0),(1,-.011)])
                if k: q.join(row,prev,tone,False)
                prev=row
        q.object(col,kind)
    # Mortar just below crowns. Interrupted by the existing channel at Y=-1.60.
    q=Batch()
    for a,b in [(-7.67,base.GUTTER_Y-.065),(base.GUTTER_Y+.065,-.005)]:
        q.box((0,(a+b)*.5,-.0163),(base.STREET_X[1]-base.STREET_X[0]-.002,b-a,.017),binder[2])
    q.object(col,'underfill')


def cracks(col,ground):
    rng=Random(ROAD_SEED+9)
    q=Batch()
    wetstone=mat('split in slate','#202022',.538,22,.081)
    edge=mat('fresh arris','#797566',.294,44,.31)
    for i in range(FISSURES):
        for _ in range(96):
            j=rng.randrange(12,23)
            k=rng.randrange(-8,4)
            x=(k+.5-.5*(j%2))*.6
            y=-(j+.5)*.32
            if not in_centres(x,y,.19): break
        z=ground.cells.get(ground.key(x,y),0)
        direction=rng.choice([-1,1])
        start=rng.uniform(-.19,.19)
        end=rng.uniform(-.11,.11)
        span=rng.uniform(.111,.3)
        width=rng.uniform(.003,.0082)
        for m in range(17):
            u=m/16
            a=x+start*(1-u)+end*u+.017*sin(u*5)+rng.uniform(-.014,.014)
            b=y+direction*(.151-u*span)
            w=width*(1-u*.81)
            ring=q.pts([(a-w,b,z+.0001),(a,b,z+.00056),(a+w,b,z+.0001)])
            if m:
                for id in (0,1):
                    face=(prev[id],ring[id],ring[id+1],prev[id+1])
                    q.face(face if direction>0 else face[::-1],edge if id and rng.random()<.23 else wetstone)
            if m==6:
                q.tube([(a,b,z),(a+.046,b-.013,z+.0002),(a+.088,b-.009,z),(a+.111,b-.027,z)],[.0025,.002,.0016,.0004],wetstone,3)
            prev=ring
    q.object(col,'old fractures')


def stopcocks(col,ground):
    rust=mat('ferrous','#584434',.392,19,.21,.58,wear='#39352E',depth=.0013)
    black=mat('key slot','#202322',.49,23,.15,.39)
    metal=mat('cast rim','#676461',.30,34,.38,.61,wear='#6D4933',depth=.0009)
    stone=mat('ground cement','#676459',.51,14,.32,depth=.0016)
    rng=Random(ROAD_SEED+8)
    for index,(x,y,r,angle) in enumerate(ACCESS):
        q=Batch()
        # Wet mortar chipped around the outer cast flange
        for k in range(2):
            loop=[]
            for i in range(48):
                t=i*pi/24
                rad=r*(rng.uniform(1.025,1.27) if k==0 else .95)
                z=rng.uniform(-.001,.0031) if k==0 else .0047
                loop+=q.pts([(rad*cos(t),rad*sin(t),z)])
            if k: q.join(prev,loop,stone)
            prev=loop
        q.object(col,'lime fillet',(x,y,0))
        profile=[(0,0),(r,0),(r,.004),(r-.003,.008,1),(.913*r,.008,2),
                 (.905*r,.005,2),(.87*r,.005),(.859*r,.009),(.82*r,.010),(.78*r,.007),(0,.007)]
        s._turn(P+'valve cover',profile,[rust,metal,black],(x,y,0),col=col,N=48 if not index else 32)
        # Staggered chevrons, recessed key slot and three intact dog bolts
        q=Batch()
        for j in range(4):
            t=(j+.49)*pi/2
            u,v=.704*r*cos(t),.704*r*sin(t)
            q.tube([(u,v,.005),(u,v,.0084)],.074*r,black,10)
            if j!=index:
                q.tube([(u,v,.008),(u,v,.011)],.059*r,metal,6)
        q.box((0,0,.008),(.44*r,.16*r,.003),black)
        if not index:
            for i in range(-3,4):
                for j in [-2,-1,1,2]:
                    if i*i+j*j>10: continue
                    q.box((i*.18*r,j*.242*r,.009),(.169*r,.052*r,.0048),
                          metal if rng.random()<.73 else rust,(0,0,(-.43 if i%2 else .43)))
        else:
            for j in (-1,1):
                q.box((0,.35*r*j,.009),(.98*r,.075*r,.005),metal)
        q.object(col,'valve treads',(x,y,0),(0,0,angle),bevel=.0008)


def flakes(q,rng,x,y,z,a,b,material,angle=0.,h=.0004,points=28):
    """Irregular, feathered patch at road level."""
    inner=[q.pts([(x,y,z+h)])[0]]
    rim=[]
    for i in range(points):
        t=tau*i/points
        r=rng.uniform(.58,1.12)
        u,v=a*cos(t)*r,b*sin(t)*r
        rim.extend(q.pts([(x+u*cos(angle)-v*sin(angle),y+v*cos(angle)+u*sin(angle),z+rng.uniform(-.00045,.00012))]))
    for j in range(points): q.face((inner[0],rim[j-1],rim[j]),material)


def road_marks(col,ground):
    rng=Random(ROAD_SEED+7)
    q=Batch()
    silt=mat('fines','#615644',.56,21,.32,depth=.0011)
    for i in range(SILTS):
        x,y=land(rng,.135,.45)
        z=ground(x,y)+.00037
        a=rng.uniform(.06,.16)
        b=rng.uniform(.036,.084)
        flakes(q,rng,x,y,z,a,b,silt)
        for j in range(17):
            theta=rng.random()*tau
            r=rng.uniform(.7,1.5)
            u=x+r*a*cos(theta)
            v=y+r*b*sin(theta)
            pebble(q,rng,u,v,ground(u,v),rng.uniform(.002,.009),.003,silt)
    q.object(col,'pockets of silt')
    q=Batch()
    heel=mat('ground-in coal','#292629',.53,22,.20,depth=.0015)
    for i in range(HEELS):
        x,y=land(rng,.24,.8)
        angle=rng.uniform(-.43,.43)
        ux,uy=cos(angle),sin(angle)
        # Interrupted heel and three dragged, fainter marks
        for k in range(4):
            u=x+ux*(.054*k)
            v=y+uy*(.054*k)
            flakes(q,rng,u,v,ground(u,v)+.00043,.075,.049-.011*k,heel,angle,.00031)
    q.object(col,'heel drags')


def oil_eyes(col):
    """An incomplete film of oil on two of the side puddles. Thickness moves
    with the water. Keep the reflection and grout visible through the film."""
    m=mat('cooking oil','#60564A',.142,6,.065,metal=.21,depth=.00027)
    t=m.node_tree
    p=craft.principled(m)
    node,link=t.nodes.new,t.links.new
    cloud=next(n for n in t.nodes if n.type=='TEX_NOISE')
    cloud.noise_dimensions='4D'
    cloud.inputs['Distortion'].default_value=.48
    craft.drift(cloud.inputs['W'],'default_value',None,.00052)
    t.animation_data.action.name=P+'thin oil'
    film=node('ShaderNodeMapRange')
    film.location=(-329,-598)
    film.inputs['From Min'].default_value=.25
    film.inputs['From Max'].default_value=.76
    film.inputs['To Min'].default_value=98
    film.inputs['To Max'].default_value=724
    link(cloud.outputs[0],film.inputs[0])
    p.inputs['IOR'].default_value=1.333
    p.inputs['Thin Film IOR'].default_value=1.552
    link(film.outputs[0],p.inputs['Thin Film Thickness'])
    attr=node('ShaderNodeAttribute')
    attr.attribute_name=P+'coverage'
    attr.location=(59,-690)
    transparent=node('ShaderNodeBsdfTransparent')
    transparent.location=(358,-267)
    mix=node('ShaderNodeMixShader')
    mix.location=(604,198)
    link(attr.outputs['Fac'],mix.inputs[0])
    link(transparent.outputs[0],mix.inputs[1])
    link(p.outputs[0],mix.inputs[2])
    out=next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL')
    out.location=(819,198)
    link(mix.outputs[0],out.inputs['Surface'])
    q=Batch()
    weight=[]
    rng=Random(WATER_SEED+141)
    for x,y,a,b in [SMALL[k] for k in (0,4)[:OIL]]:
        for i,(dx,dy) in enumerate(((.195,.403),(-.445,-.24),(-.302,-.292),(-.153,-.349),(.039,-.315))):
            s1,s2=(.421,.292) if not i else (rng.uniform(.029,.056),rng.uniform(.038,.091))
            cx,cy=x+a*dx,y+b*dy
            alpha=rng.random()*tau
            v=q.pts([(cx,cy,base.POOL_Z+.000136)])[0]
            weight.append(.67)
            outer=[]
            inner=[]
            for k in range(52):
                t0=k*tau/52.
                r=.89+.14*cos(t0*3+alpha)+.073*sin(7*t0)+.046*cos(12*t0+alpha)+rng.uniform(-.027,.026)
                u=r*a*s1*cos(t0)
                d=r*b*s2*sin(t0)+.16*u
                outer+=q.pts([(cx+u,cy+d,base.POOL_Z+.000083)])
                inner+=q.pts([(cx+.71*u,cy+.71*d,base.POOL_Z+.000116)])
                weight.extend([.0,.58+.22*sin(6*t0)])
            for j in range(len(inner)): q.face((v,inner[j-1],inner[j]),m)
            q.join(outer,inner,m)
    o=q.object(col,'oil eyes',smooth=True)
    attr=o.data.attributes.new(P+'coverage','FLOAT','POINT')
    attr.data.foreach_set('value',weight)


# The low table group tucked west of the opening.
def tea_table(col,wood,iron):
    x,y,z=base.TEA_TABLE_POS
    w,d,h=base.TEA_TABLE_SIZE
    a,b=w/2-.050,d/2-.056
    q=Batch()
    for i in range(5):
        q.box((0,(i-2)*d/5,h-.017-.0006*(i%2)),(w-.002*(i%3),d/5-.002,.034),wood[[0,1,0,3,2][i]])
    for sign in (-1,1):
        q.box((a*sign,0,h-.068),(.031,b*2-.04,.069),wood[2])
        q.box((a*sign,0,.14),(.021,b*2-.04,.028),wood[2])
        q.box((0,sign*b,h-.068),(a*2-.04,.029,.069),wood[0])
        q.box((0,sign*b,.108),(a*2-.04,.022,.029),wood[0])
        for side in (-1,1):
            # Split south leg sits on a packing wedge.
            short=.014 if sign<0 and side<0 else -.001
            q.box((sign*a,side*b,(h-.034+short)/2),(.046,.046,h-.034-short),wood[2])
            if short>0:
                q.box((-a-.006,-b,.006),(.083,.055,.016),wood[3],(0,0,.19))
            q.tube([(sign*a,side*b,h-.005),(sign*a,side*b,h+.0003)],.0044,iron,8)
    q.object(col,'tea table',(x,y,z-h/2),bevel=.0028,segments=2)


def seat_repairs(col,wood,iron,cane):
    """A splint, hammered tacks and a few paler plugs in the scrubbed timber."""
    q=Batch()
    x,y,z=base.TEA_TABLE_POS
    w,d,h=base.TEA_TABLE_SIZE
    a,b=w*.5-.05,d*.5-.056
    pos=(x,y,z-h/2)
    q.box((-a-.025,-b,.062),(.007,.036,.093),wood[3],(0,-.012,.02))
    for i in range(4):
        level=.045+i*.0051
        path=[(-a+u,-b+v,level+.00032*j) for j,(u,v) in enumerate([
            (-.021,-.025),(.02,-.025),(.025,-.022),(.025,.022),(.022,.025),
            (-.026,.025),(-.031,.019),(-.031,-.018),(-.027,-.024),(-.021,-.025)])]
        q.tube(path,.0022,cane,5)
    for side in (-1,1):
        for i in (-1,0,1):
            top=h-.0006*(i%2)
            q.tube([(side*a,i*d/5,top-.005),(side*a,i*d/5,top+.0002)],.0052,wood[2 if i else 3],9)
        q.tube([(side*a,-b-.019,h-.067),(side*a,-b-.024,h-.067)],.0048,iron,8)
    q.object(col,'lashings and pegs',pos)
    q=Batch()
    for i in range(6):
        u=-.28+i*.093
        q.tube([(u,-.257,h-.005),(u+.007,-.26,h-.004),(u+.071,-.258,h-.002)],[.001,.0027,.0004],wood[3],4)
    q.object(col,'worn table lip',pos)


def stools(col,wood,iron):
    for i,(x,y,h,angle,yaw) in enumerate(STOOLS):
        q=Batch()
        for sgn in (-1,1):
            q.box((0,.056*sgn,h-.014),(.258,.109,.028),wood[(i+int(sgn>0))%3])
            q.box((sgn*.085,0,h-.047),(.035,.207,.039),wood[1])
            q.box((sgn*.106,0,.105),(.019,.153,.018),wood[0])
            q.box((0,sgn*.074,.135),(.204,.018,.021),wood[2])
            for side in (-1,1):
                q.box((sgn*.098,side*.071,(h-.029)*.5),(.031,.030,h-.024),wood[2],(side*.068,sgn*-.085,0))
                q.tube([(sgn*.085,side*.065,h-.004),(sgn*.085,side*.065,h+.0002)],.0035,iron,7)
        mat=Euler((angle,0,yaw))
        zz=-min((mat.to_matrix()@Vector(pt)).z for pt in q.v)-.001
        q.object(col,'stool '+str(i),(x,y,zz),mat,.0025,segments=2)


def crate(col,rng,wood,iron,cane):
    q=Batch()
    for i in range(4):
        q.box((0,(i-1.5)*.069,.008),(.456,.067,.018),wood[3])
    for side in (-1,1):
        for end in (-1,1):
            q.box((side*.213,end*.121,.119),(.030,.026,.214),wood[1])
        for i,z in enumerate([.05,.122,.197]):
            q.box((side*.233,0,z),(.011,.270,.057),wood[3])
            if i==1 and side<0:
                # Open joint, splintered slat.
                q.box((-.143,-.142,z),(.176,.012,.056),wood[3])
                q.box((.126,-.142,z-.006),(.215,.012,.056),wood[3],(0,.073,0))
                for j in range(5):
                    q.tube([(-.067,-.142,z-.022+.01*j),(-rng.uniform(.013,.054),-.141,z-.025+.01*j)],[.005,.0006],cane,3)
            else: q.box((0,side*.142,z),(.474,.012,.057),wood[3])
            for end in (-1,1):
                q.tube([(end*.214,side*.145,z),(end*.214,side*.150,z)],.003,iron,6)
    for i in range(OFFCUTS):
        q.box((rng.uniform(-.024,.024),rng.uniform(-.048,.048),.0264+.01896*i),
              (rng.uniform(.205,.315),rng.uniform(.045,.082),.019),wood[i%4],(0,0,rng.uniform(-.30,.34)))
    lash=Batch()
    for i in range(TIES):
        m=1 if i%2 else -1
        n=1 if i//2 else -1
        path=[(.133,.179),(.133,.219),(.136,.227),(.144,.228),(.150,.224),
              (.151,.172),(.147,.166),(.138,.165),(.133,.170)]
        turns=[(m*(.168+j*.00063),n*y,z) for j,(y,z) in enumerate(path*2)]
        lash.tube(turns,.0026,cane)
        lash.tube([turns[-1],(m*.18,n*.125,.186),(m*.184,n*.106,.162)],[.0026,.0023,.0014],cane)
    lash.object(col,'crate ties',CRATE,CRATE_ROT,smooth=True)
    q.object(col,'broken crate',CRATE,CRATE_ROT,.0011)


def rag(col):
    q=Batch()
    cotton=mat('cotton','#90876B',.665,39)
    stripe=mat('turmeric border','#914F27',.55,46)
    # Cross-section follows the top slat down both faces
    folds=[(-.066,.128),(-.104,.179),(-.124,.225),(-.134,.234),(-.145,.235),
           (-.154,.229),(-.159,.206),(-.158,.163),(-.165,.125),(-.161,.084),(-.17,.066)]
    for j,(y,z) in enumerate(folds):
        row=[]
        for i in range(24):
            x=-.155+i*.0073
            g=sin(.77*i+.12*j)+.56*cos(1.43*i)
            row+=q.pts([(x-.012*sin(j*.31),y-.004*(g+1.67)*(j>3),z+.0035*(g+2)-.00012*i*max(j-5,0))])
        if j:
            for i in range(1,len(row)):
                q.face((prev[i-1],prev[i],row[i],row[i-1]),stripe if i in [2,4,5,20,22] else cotton)
        prev=row
    ends=Batch()
    for i,index in enumerate(prev):
        x,y,z=q.v[index]
        ends.tube([(x,y,z),(x+.002*sin(i),y-.0004,z-.006),(x+.004*cos(2*i),y+.002,z-.009-.003*cos(i*1.73))],
                  [.0018,.00136,.00053],cotton if i not in (2,4,5,20,22) else stripe,4)
    ends.object(col,'cotton fringe',CRATE,CRATE_ROT)
    o=q.object(col,'rag over slat',CRATE,CRATE_ROT,smooth=True)
    o.modifiers.new(P+'towel thickness','SOLIDIFY').thickness=.0023


def pail(col,rng,cane,iron):
    enamel=mat('flaking enamel','#54382E',.33,25,.32,.03,'#303635')
    zinc=mat('rolled rim','#696F67',.29,23,.22,.64)
    waterline=mat('wash water','#3E4845',.103,11,.52)
    profile=[(0,0),(.093,0),(.097,.006),(.099,.018),(.103,.02),(.105,.025),(.102,.029),
             (.124,.223),(.128,.237,1),(.133,.24,1),(.132,.245,1),(.126,.246,1),
             (.123,.239),(.098,.024),(.093,.007),(0,.006)]
    s._turn(P+'rinse pail',profile,[enamel,zinc],PAIL,col=col,N=32)
    s._turn(P+'water',[(0,.094),(.108,.094),(.108,.097),(.104,.096),(0,.096)],[waterline],PAIL,col=col,N=32)
    q=Batch()
    q.tube([(.13*cos(i*pi/20),.132*sin(i*pi/20),.212-.113*sin(i*pi/20)) for i in range(21)],.0035,zinc,7)
    for sign in [-1,1]: q.tube([(.12*sign,0,.212),(.136*sign,0,.212)],.012,iron,10)
    # End of a bundled bamboo pot scrubber left sticking out
    for i in range(REEDS):
        t=tau*rng.random()
        r=.029*sqrt(rng.random())
        a,b=cos(t)*r,sin(t)*r
        q.tube([(-.019+a*.64,.008+b*.64,.011),(.065+a,.011+b,.243),
                (.09+a*1.34,.013+1.4*b,rng.uniform(.299,.332))],[.002,.0024,.0018],cane,4)
    for i in range(3):
        q.tube([(.06+.03*cos(j*pi/9)+.002*i,.011+.03*sin(j*pi/9),.224-.011*cos(j*pi/9)+.006*i) for j in range(19)],.0029,iron)
    q.object(col,'bail and brush',PAIL)


def furnishings(col):
    rng=Random(SEAT_SEED)
    woods=[mat('elm '+str(i),h,.39,7,.18,wear='#80553B',stretch=((4,3,.55) if i==2 else (.58,7,6))) for i,h in enumerate([s.TEA,'#603825','#573628','#A78754'])]
    iron=mat('black pin','#403831',.44,27,.05,.68)
    cane=mat('reed','#C19859',.49,19,stretch=(6,5,1))
    for m in woods: craft.grime(m,amount=.45,height=.156,streaks=False,seed=SEAT_SEED)
    tea_table(col,woods,iron)
    seat_repairs(col,woods,iron,cane)
    stools(col,woods,iron)
    crate(col,rng,woods,iron,cane)
    rag(col)
    pail(col,rng,cane,iron)


# Surface contacts, litter clustered at the sides of pools, and two loose corners.
def in_centres(x,y,extra=0):
    return any(((x-a)/(.75*w+extra))**2+((y-b)/(.75*h+extra))**2 < 1.0 for a,b,w,h in base.POOLS)


class Surface:
    """Read the actual stagger and crown heights from the common road."""
    def __init__(self,flags):
        self.cells={}
        v=flags.data.vertices
        for i in range(0,len(v),8):
            x,y,z=(v[i+4].co+v[i+6].co)*.5
            self.cells[self.key(x,y)]=z

        self.water_tree=None

    def record_water(self,col):
        """Use actual irregular lips and seam heights when placing loose items."""
        verts,faces=[],[]
        for o in col.objects:
            if not o.name.startswith((P+'pool ',P+'shallow ',P+'seepage')): continue
            k=len(verts)
            verts.extend(v.co+o.location for v in o.data.vertices)
            faces.extend(tuple(k+i for i in poly.vertices) for poly in o.data.polygons)
        self.water_tree=BVHTree.FromPolygons(verts,faces)

    def key(self,x,y):
        j=int(-y//s.PITCH[1])
        return (j,int((x/s.PITCH[0]+.5*(j%2))//1))

    def __call__(self,x,y):
        if abs(y-base.GUTTER_Y)<.06: return -.012
        crown=self.cells.get(self.key(x,y),base.ROAD_Z)
        if self.water_tree:
            point=self.water_tree.ray_cast((x,y,.02),(0,0,-1),.03)[0]
            if point is not None: return max(crown,point.z)
        return crown


def land(rng,r=.04,loose=.28,near=None):
    for _ in range(128):
        if near is None and rng.random()<loose:
            x,y=rng.uniform(-4.9,2.63),rng.uniform(-7.36,-3.99)
        else:
            a,b=near or rng.choice(DRIFTS)
            x,y=rng.gauss(a,.185),rng.gauss(b,.080)
        if in_centres(x,y,r) or y-r < -7.48 or abs(y-base.GUTTER_Y)<.064+r: continue
        if y>-2.1 and (x<-.94 or min(abs(x-x1) for x1 in base.EAVE_X)<.075): continue
        if -.14>x>-1.29 and -6.2<y<-4.05: continue
        return x,y
    return land(rng,r,1.)


def leaves(col,ground,rng,colors,straw):
    q=Batch()
    for j in range(LEAVES):
        crushed=j<CRUSHED
        size=rng.uniform(.07,.182)
        width=size*rng.uniform(.133,.31)
        x,y=land(rng,size*.62,.41)
        z=ground(x,y)+.00065
        tone=rng.choice(colors)
        t=rng.uniform(-pi,pi)
        along=Vector((cos(t),sin(t),0))
        across=Vector((-sin(t),cos(t),0))
        origin=Vector((x,y,z))
        cup,twist=rng.uniform(.003,.022),rng.uniform(-1.2,1.2)
        offset,tip,profile=rng.uniform(-.5,.5),rng.uniform(.002,.032),rng.uniform(.55,1.25)
        vein=[]
        for i in range(9):
            f=i/8
            u=size*(f-.5)*(.66 if crushed else 1)
            w=width*(.035+sin(pi*f**profile)**.74)
            v=width*offset*sin(pi*f)
            h=(tip*f**4+.002*(1+cos(pi*3*f)) + (.012*(i%2) if crushed else 0))
            p=origin+u*along+v*across+Vector((0,0,h))
            vein.append(p+Vector((0,0,.0004)))
            row=[]
            for side in (-1,0,1):
                pt=p.copy()
                if side:
                    pt+=across*(side*w*rng.uniform(.35 if crushed else .87,1.09))
                    pt.z+=cup*(.6+.4*sin(i*1.5+side))*sin(pi*f)+max(0,side*twist)*w*.31
                    if crushed: pt.z+=rng.uniform(0,.009)
                row+=q.pts([pt])
            if i:
                for k in range(2):
                    q.face((prev[k],row[k],row[k+1],prev[k+1]),colors[1] if crushed and rng.random()<.29 else tone)
            prev=row
        q.tube([vein[0]-along*.016]+vein,[.0014]+[.0013-.00012*i for i in range(9)],straw,3)
    q.object(col,'fig and laurel',smooth=True)


def stems(col,ground,rng,straw,wood):
    q=Batch()
    for j in range(STEMS):
        x,y=land(rng,.104)
        a=rng.uniform(-pi,pi)
        length=rng.uniform(.066,.196)
        bend=rng.uniform(-.24,.34)
        r=rng.uniform(.0014,.0036)
        pts=[]
        for i in range(5):
            d=i/4-.5
            u=x+length*d*cos(a+d*bend)
            v=y+length*d*sin(a+d*bend)
            pts.append((u,v,ground(u,v)+r*.68+rng.uniform(0,.003)))
        q.tube(pts,[r*(1.3-i*.185) for i in range(5)],wood if j%3 else straw,5)
        if j%3==2: q.tube([pts[2],(x+.04*cos(a-.81),y+.04*sin(a-.81),pts[2][2]+.012)],[r,.0008],wood,4)
    q.object(col,'stripped stems')


def wind_keys(o,deflections):
    """Leave the soaked edge pasted down. Looser corners lift in short gusts."""
    o.shape_key_add(name=P+'stuck')
    o.data.shape_keys.name=P+'corners'
    for k,verts in enumerate(deflections):
        key=o.shape_key_add(name=P+'edge '+str(k))
        for i,delta in verts: key.data[i].co+=delta
        for f,amount in [[(-3,.28),(7,.18),(19,.87),(26,.17),(33,.40),(48,.08),
                           (70,.09),(84,1),(90,.29),(94,.43),(107,.04),(127,.33)],
                          [(-2,.06),(14,.14),(23,.97),(34,.13),(43,.28),(55,.04),
                           (74,.18),(85,.49),(91,.78),(104,.23),(117,.26),(128,.10)]][k]:
            key.value=amount
            key.keyframe_insert('value',frame=f)
    o.data.shape_keys.animation_data.action.name=P+'breeze in wet paper'


def papers(col,ground,rng):
    page=mat('wet newsprint','#BAAE92',.52,27,.22)
    ink=mat('soaked ink','#3B3937',.46,51,.17)
    wash=mat('type bleed','#746B59',.39,46,.20)
    paper=[mat('scrap '+str(i),c,.37,18,.32) for i,c in enumerate(('#A68B62','#956148','#484F4E','#657780','#C9B587'))]
    q=Batch()
    spec=Random(LITTER_SEED+14)
    deflections=[[],[]]
    # Torn from the same pages. Lighter spine, dark edges wicked
    # with water, a remnant of the red rule on two fragments.
    border=mat('diluted red ink','#9C4129',.421,26,.23)
    pinned=[(.005,-7.135,.184,.086,.29,.031),
            (-2.196,-7.241,.147,.086,-.45,.038),
            (-2.674,-4.329,.169,.114,2.947,.014),
            (.859,-6.311,.144,.073,-.143,.028),
            (-1.586,-4.452,.178,.097,.113,.022),
            (.151,-6.819,.188,.118,2.67,.052)]
    for j in range(SCRAPS+len(pinned)):
        if j==SCRAPS: rng=Random(LITTER_SEED+939)
        news=j<NEWS
        l=rng.uniform(.116,.237) if news else rng.uniform(.034,.084)
        w=l*rng.uniform(.43,.82)
        m=page if news else rng.choice(paper)
        x,y=land(rng,l*.59,.59)
        a=rng.uniform(-pi,pi)
        lift=rng.uniform(.017,.049) if news else rng.uniform(.006,.017)
        phase=rng.random()*pi
        if j==6: a=.538; w=.103; l=.211; lift=.029
        if j==1: a=2.89; lift=.041; w=.113
        if j>=SCRAPS:
            x,y,l,w,a,lift=pinned[j-SCRAPS]
            news=True
            m=page
        n,k=(14,8) if news else (5,4)
        fray=spec.uniform(.045,.21)
        cut=spec.randrange(1,n-1)
        last=spec.choice([2,3,4,5])
        tilt=spec.uniform(-.28,.23)
        for i in range(n+1):
            u=i/n
            row=[]
            for b in range(k+1):
                v=b/k
                du=(u-.5)*l+(.12*l*rng.random() if i==0 else 0.)
                dv=(v-.5)*w+(.24*w*rng.random() if not b else 0)
                # A diagonal rip and occasional missing corner
                dv+=w*(1-v)**3*(u*tilt+fray*abs(sin(3*pi*u+phase)))
                if b==0 and abs(i-cut)<2: dv+=w*.08
                du-=l*.25*(u*v)**4
                X,Y=x+du*cos(a)-dv*sin(a),y+du*sin(a)+dv*cos(a)
                z=ground(X,Y)+.0007+(.0026+.0025*sin(phase+v*12+u*2))*sin(pi*u)
                z+=lift*(u**4*(.39+.61*v)+.3*(1-u)**8*(1-v)**4)
                if news:
                    z+=sin(u*pi)*(.0051*(1+cos(v*7.+u*7+phase))+.006*abs(v-.42))
                    z+=.004*(1-u)*sin(pi*v)**2
                row+=q.pts([(X,Y,z)])
                if u>.53:
                    r=((u-.53)/.47)**2*(.68+.32*sin(v*pi))*lift
                    deflections[j%2].append((row[-1],r*Vector((-.34*cos(a),-.34*sin(a),.75))))
            if i:
                for b in range(1,k+1):
                    shade=m
                    if news and 1<i<n and b not in (1,k,last):
                        t=spec.random()
                        if i<4 and b>last: shade=ink
                        elif i==4: shade=page
                        elif i>=n-4 and j%3==1 and b<=3: shade=ink
                        else: shade=ink if t<.23 else wash if t<.79 else page
                    if j in (6,SCRAPS) and b==2 and 2<i<n-1:shade=border
                    if j==SCRAPS+1 and i<5 and b>2:shade=wash
                    # Retain the entire anchored part even where the corner has torn off.
                    if b==1 and (i in (cut,cut+1) or (i==1 and j%3)): continue
                    q.face((prev[b-1],row[b-1],row[b],prev[b]),shade)
            prev=row
    o=q.object(col,'torn papers',smooth=True)
    o.modifiers.new(P+'paper edges','SOLIDIFY').thickness=.00048
    wind_keys(o,deflections)


def smoking(col,ground,rng,straw,coal,white):
    q=Batch()
    plug=mat('filter cork','#AD6C30',.52,58,.12)
    for i in range(BUTTS+MATCHES):
        x,y=land(rng,.03,.19)
        a=rng.random()*tau
        butt=i<BUTTS
        h=.0035 if butt else .0015
        l=rng.uniform(.022,.043) if butt else rng.uniform(.031,.048)
        def at(t):
            return x+l*t*cos(a),y+l*t*sin(a),ground(x,y)+h
        if butt:
            q.tube([at(0),at(.54)],.0042,plug,6)
            q.tube([at(.53),at(.89)],.004,white,6)
            q.tube([at(.887),at(1)],[.0044,.0027],coal,6)
        else:
            q.tube([at(0),at(.86)],.0014,straw,4)
            q.tube([at(.84),at(1)],[.0017,.0027],coal)
    q.object(col,'butts and matches')


def string(col,ground,rng,straw):
    q=Batch()
    for i in range(STRINGS):
        x,y=land(rng,.15,.35)
        angle=rng.random()*tau
        l=rng.uniform(.124,.273)
        curl=rng.uniform(.020,.047)
        pts=[]
        for j in range(14):
            t=j/13
            u=l*(t-.5)+curl*cos(t*tau*1.6)
            v=curl*sin(t*tau*1.6)
            a,b=x+u*cos(angle)-v*sin(angle),y+u*sin(angle)+v*cos(angle)
            pts.append((a,b,ground(a,b)+.0018+.003*(1+cos(3*pi*t))))
        q.tube(pts,.002,straw,4)
    q.object(col,'discarded twine')


def pebble(q,rng,x,y,z,r,h,m,n=5):
    a=rng.uniform(.35,.98)
    t=rng.random()*pi
    poly=[]
    for j in range(n):
        dx=r*rng.uniform(.74,1.18)*cos(tau*j/n)
        dy=r*a*rng.uniform(.74,1.18)*sin(tau*j/n)
        poly.append((dx*cos(t)-dy*sin(t),dx*sin(t)+dy*cos(t)))
    low=q.pts((x+u,y+v,z-h*.43) for u,v in poly)
    top=q.pts((x+u*.55,y+v*.48,z+h*rng.uniform(.13,1.06)) for u,v in poly)
    q.join(low,top,m)
    q.face(top,m)


def shell(q,rng,x,y,z,outer,inside):
    """A wet split seed hull, narrow at one end, with a little pale lining."""
    t=rng.random()*tau
    length=rng.uniform(.011,.032)
    w=length*rng.uniform(.115,.24)
    flip=rng.choice((True,False))
    p=[]
    for i in range(7):
        u=i/6
        a=(u-.5)*length
        span=w*(.036+sin(pi*u**.72)**.7)
        row=[]
        for k in [-1,-.79,0,.79,1]:
            b=span*k
            height=w*((1-k*k)*.81+.07)*sin(pi*u)
            if not flip: height=w-height
            else: height+=.001*abs(k)
            row+=q.pts([(x+a*cos(t)-b*sin(t),y+a*sin(t)+b*cos(t),z+height)])
        if i:
            for j in range(4):
                q.face((p[j],row[j],row[j+1],p[j+1]),inside if (j in (1,2))!=flip else outer)
        p=row


def sweepings(col,ground,rng,colors,gravel):
    husks=Batch()
    seeds=Random(LITTER_SEED+63)
    q=Batch()
    for i in range(GRIT+HEAPS):
        heap=i<HEAPS
        x,y=land(rng,.088,.38,DRIFTS[i]) if heap else land(rng,.059,.56)
        if not heap:
            for j in range(1+i%3):
                a,b=x+seeds.uniform(-.039,.039),y+seeds.uniform(-.025,.025)
                shell(husks,seeds,a,b,ground(a,b),seeds.choice([gravel[4],colors[0]]),gravel[6])
        for j in range(rng.randint(17,27) if heap else rng.randint(4,9)):
            spread=.046 if heap else .028
            u,v=rng.gauss(0,spread),rng.gauss(0,spread*.52)
            a,b=x+u,y+v
            if in_centres(a,b,.02): continue
            r=(.003+.018*rng.random()**2)*(.62 if not heap else 1.23)
            h=r*(.72 if heap else .61)
            m=rng.choice(colors[:4] if heap and j%3==0 else gravel)
            pebble(q,rng,a,b,ground(a,b),r,h,m)
    q.object(col,'grit drifts')
    husks.object(col,'split seed hulls',smooth=True)
    q=Batch()
    for i in range(CHIPS):
        a,b=land(rng,.068,.73)
        pebble(q,rng,a,b,ground(a,b)-.002,rng.uniform(.022,.056),rng.uniform(.012,.027),rng.choice(gravel[:3]),7)
    q.object(col,'slate flakes',bevel=.0013)


def litter(col,ground):
    rng=Random(LITTER_SEED)
    colors=[mat('wet leaf '+str(i),h,.36,15,.44) for i,h in enumerate(('#73522E','#8D6430','#4D592C','#687031','#BA7F27','#79503B',s.SHOOT,'#3A5028'))]
    gravel=[mat('aggregate '+str(i),h,.44,31,.20) for i,h in enumerate(('#3E403E','#645F52','#4C5151','#786C59','#342F2A','#504434','#B9A482'))]
    straw=mat('pale fibre','#A7844F',.44,30,.23)
    leaves(col,ground,rng,colors,straw)
    stems(col,ground,rng,straw,gravel[5])
    papers(col,ground,rng)
    smoking(col,ground,rng,straw,gravel[4],gravel[6])
    string(col,ground,rng,straw)
    sweepings(col,ground,rng,colors,gravel)


# Remains of the evening market.
def cabbage(col,ground,rng):
    """Outer leaves knocked off a vegetable cart, fanned from a shared stump."""
    ribs=mat('white veins','#ACA975',.38,14,.45,depth=.00062)
    shades=[mat('torn greens '+str(i),h,.33,19,.46,depth=.00054)
            for i,h in enumerate(('#536331','#819236','#455635','#62753B'))]
    for n,(x,y,angle,size,count) in enumerate(GREENS):
        q=Batch()
        z=ground(x,y)
        q.tube([(-.032,0,.013),(.012,0,.014)],[.013,.016],ribs,8)
        for j in range(count):
            heading=(j-(count-1)*.5)*.454+rng.uniform(-.19,.19)
            scale=size*rng.uniform(.72,1)
            forward=Vector((cos(heading),sin(heading),0))
            cross=Vector((-sin(heading),cos(heading),0))
            tone=shades[(j+n)%4]
            bias=rng.uniform(-.018,.027)
            lift=rng.uniform(.008,.049)
            midrib=[]
            for i in range(15):
                f=i/14
                u=f*scale
                w=(.056+.164*sin(pi*f**1.63)**.54)*scale
                height=.002+.012*(1-f)**4+.003*j+lift*f**4
                c=u*forward+bias*sin(f*pi)*cross+Vector((0,0,height))
                midrib.append(c)
                row=[]
                for side in [-1,-.60,0,.60,1]:
                    offset=side*w*(.82+rng.uniform(0,.33))
                    if i==11 and side==1: offset*=.68
                    p=c+cross*offset
                    p.z+=abs(offset)*(.48+.43*sin(i*1.77+side*4)+.5*(i/14))
                    row+=q.pts([p])
                if i:
                    for k in range(4):
                        if i==14 and k==0 and j%2==1: continue
                        q.face((prev[k],row[k],row[k+1],prev[k+1]),tone if i>3 else ribs)
                prev=row
            q.tube(midrib,[.00046+.006*(1-i/14)**2 for i in range(15)],ribs,5)
        q.object(col,'market greens '+str(n),(x,y,z),(0,0,angle),smooth=True)


def citrus(col,ground,rng):
    peel=mat('peel','#B15E26',.359,64,.39,depth=.0005)
    pith=mat('pith','#C5A064',.57,31,.09,depth=.00067)
    q=Batch()
    for j,(x,y,a,r) in enumerate(PEELS):
        origin=Vector((x,y,ground(x,y)))
        axis=Vector((cos(a),sin(a),0))
        lateral=Vector((-sin(a),cos(a),0))
        for i in range(28):
            u=i/27
            theta=(u-.36)*(5.16+j*.58)
            t=.31+.93*u
            offset=axis*(sin(theta)*r*t)+lateral*(u-.42)*r*.69
            offset.z=(1-cos(theta))*r*t*.37+.0039+.004*sin(theta*1.2+.2)
            tangent=Vector((-axis.x*sin(theta),-axis.y*sin(theta),cos(theta)))
            w=r*(.15+.24*sin(pi*u)**.68)*rng.uniform(.82,1.14)
            mid=origin+offset
            loop=q.pts([mid-lateral*w,mid-tangent*.003,mid+lateral*w,mid+lateral*w+.003*tangent,mid+.00025*tangent,mid-lateral*w+.003*tangent])
            if i:
                for k in range(6):
                    q.face((prev[k-1],prev[k],loop[k],loop[k-1]),peel if k in [1,2] else pith)
            else: q.face(loop[::-1],peel)
            prev=loop
        q.face(prev,pith)
    q.object(col,'citrus curls',smooth=True)


def shards(col,ground,rng):
    clay=mat('porcelain break','#A3937D',.64,48)
    glaze=mat('porcelain glaze','#AEA894',.26,35,.61)
    blue=mat('porcelain line',s.INK,.24,31,.55)
    q=Batch()
    for x,y,a,l in SHERDS:
        h=ground(x,y)
        # A few fragments from one glazed saucer
        for i in range(10):
            u=i/9
            dx=l*(u-.5)
            row=[]
            for j,v in enumerate([-.28,-.18,.021,.048,.125,.168,.20]):
                dy=l*(v+.35*(u-.32)**2)
                if j==0: dy+=l*(.12*rng.random()+.14*u)
                dz=.004+.004*v+l*.49*(u-.52)**2
                row+=q.pts([(x+dx*cos(a)-dy*sin(a),y+dx*sin(a)+dy*cos(a),h+dz)])
            if i:
                for k in range(6):
                    q.face((prev[k],row[k],row[k+1],prev[k+1]),blue if k in [2,4] else clay if k==0 else glaze)
            prev=row
    o=q.object(col,'broken saucer')
    o.modifiers.new(P+'biscuit','SOLIDIFY').thickness=.0044


def corks(col,ground):
    q=Batch()
    tin=mat('cap teeth','#8E7656',.42,59,.27,.53)
    paint=mat('faded cap','#8C3824',.34,29,.43,.21,wear='#78644C')
    for j,(x,y) in enumerate(CAPS):
        h=ground(x,y)
        for k,(r,z) in enumerate([(.016,0),(.014,.005),(.0134,.0061)]):
            pts=[]
            for i in range(42):
                a=tau*i/42
                radius=r-(.002 if i%2==0 and k==0 else 0.)
                pts.append((x+radius*cos(a),y+radius*sin(a),h+z+.0006*sin(a)))
            ring=q.pts(pts)
            if k: q.join(last,ring,tin)
            last=ring
        q.face(ring,paint if j%2 else tin)
    q.object(col,'unmarked crown caps')


def market(col,ground):
    rng=Random(LITTER_SEED+122)
    cabbage(col,ground,rng)
    citrus(col,ground,rng)
    shards(col,ground,rng)
    corks(col,ground)


def sprig(col,ground):
    """One broken branch. A few blades pinned to the stones and others still
    catching the draught. Shape offsets grow from each fixed secondary rib."""
    x,y,heading,length=SPRIG
    rng=Random(LITTER_SEED+678)
    bark=mat('pith of twig','#674C2B',.445,26,.25)
    straw=mat('leaf veins','#AA9949',.408,20,.26)
    tones=[mat('russet laurel '+str(i),h,.33,21,.35,wear='#805823',depth=.00042)
           for i,h in enumerate(('#75772B','#435525','#384A2D','#716025','#727D36'))]
    q=Batch()
    ribs=Batch()
    vein=Batch()
    moves=[]
    def branch(u):
        return Vector(((u-.5)*length,.013*sin(5.23*u),.004+.018*sin(pi*u)**1.3))
    ribs.tube([branch(i/16) for i in range(17)],[.0043-.003*i/16 for i in range(17)],bark,6)
    for i,u in enumerate((.139,.268,.385,.464,.657,.712,.896,.934)):
        l=rng.uniform(.095,.151)
        w=rng.uniform(.017,.036)
        sign=1 if i%2==1 else -1
        tilt=rng.uniform(.49,1.27)*sign
        axis=Vector((cos(tilt),sin(tilt),0))
        side=Vector((-sin(tilt),cos(tilt),0))
        blade=tones[[2,0,3,1,2,4,1,0][i]]
        slip=branch(u)
        start=slip+.017*axis+Vector((0,0,.013))
        ribs.tube([slip,start],[.00152,.00107],bark,4)
        midrib=[]
        row=[]
        base=rng.uniform(.0014,.007)
        speed=rng.uniform(.005,.022)
        curl=.022 if i in (0,1,4,5) else -.04
        for j in range(15):
            t=j/14
            r=w*(.009+sin(pi*t**.842)**.78)
            p=start+axis*(l*t)+side*(w*.36*sin(pi*t))
            p.z=max(base,start.z*(1-t)+base*t+curl*sin(pi*t))
            if i in (0,4): p.z+=.031*t*t
            midrib.append(p+Vector((0,0,.00022)))
            line=[]
            for k in (-1,-.46,0,.46,1):
                b=r*k*rng.uniform(.89,1.13)
                if (i,j,k) in ((3,7,1),(2,4,-1),(7,12,-1)): b*=.52
                pt=p+b*side
                pt.z+=abs(b)*(.28+.21*sin(j*1.26+u))+b*sign*.33*sin(j*.3)
                pt.z=max(.00074,pt.z)
                line+=q.pts([pt])
                if i in (0,1,4,5) and k!=0:
                    moves.append((line[-1],Vector((.30,.14,1))*abs(k)*speed*sin(pi*t)))
            if j:
                for k in range(4):
                    a=blade if not (i in (2,3) and k==3 and j>10) else tones[3]
                    q.face((row[k],line[k],line[k+1],row[k+1]),a)
            row=line
        vein.tube(midrib,[.00083-j*.00005 for j in range(15)],straw,4)
    pos=(x,y,ground(x,y))
    angle=(0,0,heading)
    ribs.object(col,'split twig',pos,angle,smooth=True)
    vein.object(col,'laurel nerves',pos,angle,smooth=True)
    o=q.object(col,'fallen sprig',pos,angle,smooth=True)
    o.modifiers.new(P+'leaf thickness','SOLIDIFY').thickness=.00042
    o.shape_key_add(name=P+'settled')
    o.data.shape_keys.name=P+'sprig'
    leaf=o.shape_key_add(name=P+'windward')
    for i,delta in moves: leaf.data[i].co+=delta
    for f,amp in [(-7,.34),(9,.04),(24,.61),(35,.035),(54,.19),(63,.08),(80,.49),
                  (86,.92),(92,.31),(98,.56),(106,.13),(116,.18),(125,.39)]:
        leaf.value=amp
        leaf.keyframe_insert('value',frame=f)
    o.data.shape_keys.animation_data.action.name=P+'wet leaves'


# Wind and current, kept off the six rain-ring discs.
def adrift(col,rng,name,length,w,tone,vein):
    """A cup of curled leaf and the slender woody rib holding it up."""
    q=Batch()
    stem=[]
    for i in range(13):
        t=i/12
        radius=w*(.015+sin(t**.74*pi)**.82)
        x=length*(t-.5)
        y=(.43*sin(t*pi)+.12*cos(tau*t))*w
        z=.0006+.004*(1-t)**2+.009*t**4-.001*abs(sin(tau*t))
        row=[]
        for j in [-1,-.5,0,.5,1]:
            span=radius*j*(1+rng.uniform(-.17,.09))
            p=(x,y+span,z+abs(span)*(.36+.18*sin(9*t+2*j)))
            row+=q.pts([p])
            if not j: stem.append((x,y,z+.00039))
        if i:
            for k in range(4): q.face((prev[k],row[k],row[k+1],prev[k+1]),tone)
        prev=row
    q.tube([(-length*.69,w*.16,.002)]+stem,[.00136]+[.00134-i*.000086 for i in range(13)],vein,4)
    for i in (2,4,6,8):
        for side in (-1,1):
            x,y,z=stem[i]
            a,b,c=stem[i+2]
            q.tube([(x,y,z),(a,b+side*w*.62,c+w*.19)],[.00052,.00016],vein,3)
    return q.object(col,name,smooth=True)


def pose(o,f,x,y,z,yaw,roll):
    o.location=(x,y,z)
    o.rotation_euler=(roll,.012*sin(f*.27),yaw)
    for path in ['location','rotation_euler']:
        o.keyframe_insert(data_path=path,frame=f)


def drifting_leaves(col):
    rng=Random(WATER_SEED+43)
    chestnut=mat('chestnut','#8C571D',.33,31,.39)
    green=mat('olive','#646631',.34,23,.48)
    stem=mat('yellowing veins','#A57C43',.49,16,.19)
    # No passage across LIFE's ring patches. A breeze turns a leaf in a
    # satellite pool, alights, and later stirs a second one.
    for i,(pool,phi,d,a0) in enumerate(FLOATERS):
        x,y,_,_=SMALL[pool]
        o=adrift(col,rng,'drifting leaf '+str(i),.142-.016*i,.034-.003*i,green if i==0 else chestnut,stem)
        for f in range(-2,130,6):
            u=(f-1)/119
            t=f*.089+phi
            x1=x+d*(u-.58+.037*sin(t))-.067*i
            y1=y+.054*(u-.46)+.011*sin(t*.67)+.092*i
            z1=base.POOL_Z+.00045*cos(t*2.1)
            pose(o,f,x1,y1,z1,a0+.63*u+.16*sin(t*.71),.066*sin(t*1.7))
    # The fast stream arrests this one against the first iron bar.
    tip=adrift(col,rng,'caught at grate',.072,.015,chestnut,stem)
    for f in list(range(-3,72,3))+list(range(72,128)):
        k=min(1.,max(0.,(f-70)/16))
        y=base.GUTTER_Y+.010*sin(.139*f)-.019*(1-k)
        a=.15*sin(.17*f)+k*(.81+.11*sin(.29*f))
        roll=.095*sin(f*.32)
        tilt=Euler((roll,.012*sin(f*.27),a)).to_matrix()
        limit=1.18021-max((tilt@v.co).x for v in tip.data.vertices)
        x=min(limit,.058+.0136*f)
        pose(tip,f,x,y,-.012+.00079*sin(f*.44),a,roll)


def grate(col,root):
    rng=Random(ROAD_SEED+12)
    bars=sorted((o for o in root.children if o.name.startswith(P+'bar')),key=lambda o:o.location.x)
    rust=bars[0].active_material
    bolt=mat('worn pin','#797460',.29,27,.21,.64,wear='#47392D')
    moss=mat('mineral line','#42442C',.435,33,.25)
    # Two straps carrying the crossbars, the middle bar slightly depressed.
    q=Batch()
    y0=base.GUTTER_Y
    x0=bars[0].location.x
    x1=bars[-1].location.x
    for side in (-1,1):
        q.box(((x0+x1)*.5,y0+.056*side,-.0115),(x1-x0+.067,.013,.014),rust)
        for end in (x0-.021,x1+.021):
            q.tube([(end,y0+side*.056,-.009),(end,y0+side*.056,-.003)],.0078,bolt,7)
    for j,bar in enumerate(bars):
        bar.rotation_euler.z=rng.uniform(-.025,.026)
        bar.location.z-=rng.uniform(0,.001)
        if j==6: bar.rotation_euler.x=.061; bar.location.z-=.0035
    q.object(col,'grate straps',bevel=.0012)
    q=Batch()
    # A broken line of green scale and points of rust on the bank
    for _ in range(BANKS):
        x=rng.uniform(-2.4,3.2)
        side=rng.choice([-1,1])
        length=rng.uniform(.026,.126)
        pts=[(x+length*t/7, y0+side*rng.uniform(.060,.064),rng.uniform(-.011,-.006)) for t in range(8)]
        q.tube(pts,[rng.uniform(.001,.0047) for _ in pts],moss if rng.random()<.77 else rust,4)
    q.object(col,'bank scale')
    # Froth lines race with the material offset and sink under the grate.
    chalk=mat('caught air','#B3B6A2',.214,0,.38)
    clear=mat('skin of water','#4B5553',.14,0,.52)
    for j in range(FROTH):
        q=Batch()
        u=rng.uniform(-2.7,1.09)
        v=rng.uniform(-.04,.04)
        speed=rng.uniform(.24,.325)
        for _ in range(rng.randrange(5,14)):
            x=rng.uniform(-.049,.049)
            y=rng.gauss(0,.0054)
            h=rng.uniform(.0008,.0026)
            q.tube([(x,y,-.0003),(x,y,.0004),(x,y,h*.54)],[h,h*.86,h*.4],chalk if rng.random()<.21 else clear,6)
        foam=q.object(col,'flecks in current',smooth=True)
        for f in (0,20,39,60,80,96,122):
            x=u+f*speed/24
            foam.location=(x,y0+v+.005*cos(f*.12+j),-.012-.008*max(0,min(1,(x-x0+.10)*10)))
            foam.keyframe_insert('location',frame=f)
        for fc in foam.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'


# The two downpipes at the front of the shop lots end above the street.
# Narrow old drain shoes and the debris raked against them fit in the exposed
# strip before the rain rings. The dark bed starts just above the wet flags.
def catchpits(col,ground):
    rng=Random(4332)
    cast=mat('cast teeth','#534D46',.32,24,.4,.49,'#673F26',.001)
    polish=mat('scuffed cast edges','#B49771',.276,30,.24,.64,'#544337',.0006)
    hole=mat('flooded slot','#171D1D',.38,13,.09)
    lime=mat('aggregate under shoe','#786958',.6,33,.13,wear='#524F39',depth=.002)
    green=mat('old moss','#525526',.49,19,.27,wear='#3F3F20',depth=.001)
    for n,(x,y,w,d,a,bars) in enumerate(((.391,-7.267,.318,.085,-.017,8),(-2.486,-7.216,.399,.154,.047,9))):
        # Worn frame, one bar bent inward, silt against the bars
        q=Batch()
        q.box((0,0,-.0016),(w+.018,d+.012,.010),hole)
        for side in (-1,1):
            q.box((side*w*.5,0,.005),(.021,d+.028,.015),cast)
            q.box((0,side*d*.5,.004),(w,.016,.0155),polish if side<0 else cast)
            for end in (-1,1):
                v=Vector((w*side*.5,d*end*.41,.011))
                q.tube([v,v+Vector((0,0,.0045))],.007,polish,6)
        for i in range(bars):
            u=w*((i+1)/(bars+1)-.5)
            bow=.012 if n==1 and i==6 else rng.uniform(-.003,.002)
            q.tube([(u,-d*.5,.009),(u+bow,d*.17,.016-bow*.61),(u,d*.5,.009)],
                   [.008,.009,.008],cast if i%4!=1 else polish,6)
        q.object(col,'iron drain shoe '+str(n),(x,y,0),(0,0,a),bevel=.0011)
        q=Batch()
        for k in range(58 if n else 25):
            edge=rng.choice([1,-1])
            u=rng.uniform(-w*.66,w*.65)
            v=rng.uniform(.002,.022)+.51*d
            if k%3==0: u=edge*rng.uniform(w*.54,w*.68);v=rng.uniform(-d*.48,d*.65)
            X,Y=x+u,y+v
            if in_centres(X,Y,.024) or Y< -7.31: continue
            pebble(q,rng,X,Y,.001,rng.uniform(.005,.026),rng.uniform(.004,.019),rng.choice([green,lime,green,cast]))
        q.object(col,'trapped scale '+str(n))

    # Creeping oxalis and tall grass rooted in cracks. Blades lean into
    # the road. Their base stays pinned to the damp margin in the gusts.
    tints=[mat('ditch weed '+str(j),h,.4,19,.35,wear='#555129',depth=.0004)
           for j,h in enumerate(('#BBBC48','#588332','#869A36','#9C8733','#3E5A28'))]
    q=Batch()
    motion=[[],[]]
    for k,(x,y,h,count) in enumerate(((.145,-7.291,.139,17),(.076,-7.304,.077,8),
                            (-2.827,-7.301,.116,13),(-2.747,-7.29,.067,8),(-.108,-7.297,.037,5),
                            (-1.967,-7.298,.038,5),(1.944,-7.319,.06,7))):
        for j in range(count):
            base_x=x+rng.uniform(-.056,.045)
            base_y=y+rng.uniform(-.01,.01)
            span=rng.uniform(.43,1.24)*h
            angle=rng.uniform(.1,pi-.15)
            lean=rng.uniform(.17,1.04)
            color=rng.choice(tints)
            wide=rng.uniform(.006,.015)
            section=Vector((-sin(angle),cos(angle),.23))
            for l in range(8):
                t=l/7
                u=lean*span*(.3*t+.7*t*t)
                tip=Vector((base_x+u*cos(angle),base_y+u*sin(angle)*.29,
                            -.003+span*(t-.77*lean*t**3)))
                width=wide*(1.08-t**1.75)
                row=q.pts([tip+width*section,tip+Vector((0,0,width*.34)),tip-width*section])
                if l:q.join(prev,row,color,False)
                for idx in row:
                    motion[(j+k)%2].append((idx,span*t*t*Vector((.245,.044,-.067))))
                prev=row
    o=q.object(col,'grasses at spouts',smooth=True)
    wind_keys(o,motion)
    o.data.shape_keys.animation_data.action.name=P+'blades bow'


def dropped_peppers(col,ground):
    """The ends of a drying string, calyxes still turning on the torn end."""
    rng=Random(3667)
    tones=[mat('chilli skin '+str(j),h,.35,39,.48,wear='#773D1D',depth=.00067)
           for j,h in enumerate(('#BA3919','#892515','#B6511D','#AD2716','#626528'))]
    calyx=mat('capsicum stalk','#998848',.5,39,.12,wear='#65512B')
    reed=mat('faded straw','#CB9C61',.56,20,.19)
    q=Batch()
    # The five fruits lie outside the main pool and just short of the reflection.
    for j,(x,y,t,l,r) in enumerate(((-1.675,-6.274,-.29,.178,.017),
                       (-1.676,-6.288,-1.04,.127,.016),(-1.72,-6.275,-2.45,.15,.019),
                       (-1.721,-6.25,2.38,.169,.016),(-2.028,-6.207,-2.56,.128,.015))):
        axis=Vector((cos(t),sin(t),0))
        cross=Vector((-sin(t),cos(t),0))
        bend=rng.uniform(-.27,.31)
        center=Vector((x,y,ground(x,y)+r-.0004))
        tilt=rng.uniform(.011,.031)
        for k in range(15):
            f=k/14
            rad=r*(.02+sin(pi*f**.49)**.67)*rng.uniform(.94,1.08)
            pos=center+l*(axis*f+cross*(bend*f*f+.063*sin(pi*f*1.4)))
            pos.z+=tilt*f**5-.006*f*f+.008*(1-f)**6
            ring=[]
            for a in range(9):
                b=a*tau/9
                wid=rad*(1+.092*cos(3*b+f*2))
                ring+=q.pts([pos+wid*(cos(b)*cross+Vector((0,0,sin(b))))])
            if k: q.join(prev,ring,calyx if k==1 else tones[j])
            else:q.tube([pos-axis*.039+cross*.011,pos-axis*.015,pos],[.0014,.003,.005],calyx)
            prev=ring
        q.face(prev,tones[j])
    q.object(col,'lost chillies',smooth=True)
    q=Batch()
    for k in range(2):
        pts=[]
        for i in range(26):
            t=i/25
            a=3.9*pi*t
            X=-1.698+.026*cos(a)+.045*(t-.37)**2
            Y=-6.26+.019*sin(a)+.192*t**7
            pts.append((X,Y,ground(X,Y)+.002+(1-t**4)*(.011+.008*k+.014*sin(pi*t))))
        q.tube(pts,.0024-k*.0007,reed,4)
    q.object(col,'broken chilli string')


def split_scallions(col,ground):
    """Pale roots and bruised outer shoots on two crushed stalks."""
    rng=Random(1178)
    roots=mat('tangled rootlets','#CAAA6B',.47,21,.33)
    onion=mat('onion butt','#E6D39E',.37,13,.52,wear='#CEA265')
    pale=mat('yellowing sheath','#ADBC57',.412,18,.39)
    blade=[mat('bent greens '+str(i),h,.34,24,.43,wear='#557532') for i,h in
           enumerate(('#76872B','#365A21','#557C2B','#547E48'))]
    q=Batch()
    for j,(x,y,t,l,r) in enumerate(((.38,-6.087,.862,.315,.011),(.34,-6.082,.39,.243,.0095))):
        start=Vector((x,y,ground(x,y)+r-.001))
        axis=Vector((cos(t),sin(t),0)); side=Vector((-sin(t),cos(t),0))
        for k in range(9):
            off=side*rng.uniform(-.036,.027)
            run=rng.uniform(.022,.078)
            points=[]
            for m in range(6):
                f=m/5
                p=start-axis*run*f+off*f+side*rng.uniform(-.004,.005)
                p.z=ground(p.x,p.y)+.001+(1-f)*r+rng.uniform(0,.004)
                points.append(p)
            q.tube(points,[.00165-k*.00018 for k in range(6)],roots,3)
        mid=start+axis*.069
        q.tube([start, start+.014*axis, mid],[r*.84,r*1.27,r*.855],onion,9)
        fork=start+axis*.124+Vector((0,0,.011))
        q.tube([mid,fork],[r*.86,r],pale,8)
        for i in range(4):
            pts=[]
            spread=rng.uniform(-.047,.073)
            sag=rng.uniform(-.019,.021)
            length=(l-.124)*rng.uniform(.5,1.12)
            for k in range(9):
                f=k/8
                pt=fork+axis*length*f+side*(spread*f**1.67+(i-1.5)*.014*f)
                pt.z=max(ground(pt.x,pt.y)+.0026,fork.z+sag*sin(pi*f)+(.007*i-.023)*f)
                pts.append(pt)
            q.tube(pts,[.0064*(1-.74*(k/8)**2) for k in range(9)],blade[(j+i)%4],6)
    q.object(col,'trampled spring onions',smooth=True)


def wheel_track(col,ground):
    """A rice cart crossing the puddle wipes coal from the outer edge of one
    wheel. Two tapering scuffs pick up again on the next crown. The double
    edge breaks into just a few islands where mortar has come away."""
    rng=Random(38124)
    rubber=mat('rubbed ash','#2E302E',.386,36,.18,depth=.00067)
    slip=mat('dirty slurry','#48402F',.487,37,.29,depth=.0017)
    q=Batch()
    for x,y,l,a in ((-2.57,-4.369,.46,.169),(-1.973,-4.275,.396,.095),
              (-1.471,-4.237,.357,.06),(.560,-6.31,.34,-.337),(.015,-6.137,.178,-.326)):
        for side in [-1,1]:
            prev=None
            for j in range(25):
                t=j/24
                d=(t-.5)*l
                u=x+d*cos(a)
                v=y+d*sin(a)+.014*side+.023*sin(pi*t)
                if in_centres(u,v,.046) or rng.random()<.113:
                    prev=None
                    continue
                z=ground(u,v)+.00026
                r=rng.uniform(.006,.016)*sin(pi*t)**.516
                row=q.pts([(u,v-r,z),(u,v,z+.00042),(u,v+r,z-.00025)])
                if prev:q.join(row,prev,rubber if rng.random()>.22 else slip,False)
                prev=row
    q.object(col,'cart scuffs')

    # Scraped silt settling in voids and mounds behind the wheel.
    q=Batch()
    sand=mat('road fines','#856D4C',.49,25,.32,depth=.002)
    for x,y,a,b in [(1.115,-6.313,.138,.095),(.56,-5.404,.094,.051),
                    (-1.86,-6.076,.161,.072),(-2.35,-4.322,.147,.066),
                    (-.296,-5.094,.095,.063),(-2.184,-5.117,.130,.061)]:
        for i in range(12):
            X,Y=x+a*rng.uniform(-1,1),y+b*rng.uniform(-1,1)
            if in_centres(X,Y,.06): continue
            h=ground(X,Y)+.0002
            if i<4:
                flakes(q,rng,X,Y,h,a*rng.uniform(.28,.58),b*.63,
                       rng.choice([rubber,slip,sand]),.32,.00086,14)
            else:
                pebble(q,rng,X,Y,h,rng.uniform(.007,.026),rng.uniform(.003,.013),rng.choice([sand,slip,rubber]))
    q.object(col,'mud behind wheel')


def pressed_leaves(col,ground):
    """Split, laminated leaf blades at the edges of the wheel scuffs."""
    rng=Random(6364)
    dark=mat('wet tannin','#604021',.34,22,.28,wear='#724622')
    brass=mat('sodden ochre','#C78529',.36,18,.51,wear='#6E4D28')
    sage=mat('squashed sage','#778827',.33,23,.41,wear='#4E531D')
    q=Batch()
    for n,(x,y,l,a) in enumerate([(-1.811,-4.296,.164,.38),(-1.858,-4.374,.141,-.87),
            (.658,-6.339,.17,-.32),(1.08,-6.283,.13,-1.48),(-.13,-6.258,.172,.91),
            (-1.333,-4.228,.183,-2.45),(.062,-6.676,.159,.25)]):
        rows=[]
        tone=[brass,dark,sage,brass,sage,dark,brass][n]
        for i in range(14):
            t=i/13
            u=l*(t-.5)
            fold=.005+.007*cos(t*6*pi)**3
            ring=[]
            width=l*.235*sin(t**.85*pi)**.57
            for k in [-1,-.4,0,.5,1]:
                v=width*k*rng.uniform(.53,1.16)+l*.097*sin(t*pi)
                X,Y=x+u*cos(a)-v*sin(a),y+v*cos(a)+u*sin(a)
                z=ground(X,Y)+.00065+max(0,fold)*abs(k)*(.15+.6*t)
                ring+=q.pts([(X,Y,z+.019*t**5+.0033*(i%2))])
            if i:
                for k in range(4):
                    if k in (0,3) and rng.random()<.18:continue
                    q.face((rows[-1][k],ring[k],ring[k+1],rows[-1][k+1]),tone if rng.random()>.23 else dark)
            rows.append(ring)
        q.tube([q.v[row[2]] for row in rows],.0018,dark,3)
    q.object(col,'pressed wheel leaves',smooth=True)


def joints(col,ground):
    """Tufts squeezing through discontinuities in the mortar, most at the foot
    of the kerb. Only a few on the crowns where people walk."""
    rng=Random(11920)
    green=mat('soft moss','#698139',.518,42,.26,wear='#36381B')
    flower=mat('dry moss','#A69842',.431,26,.13)
    clay=mat('joint mud','#4A3F34',.56,37,.19,depth=.002)
    soot=mat('packed moss','#3D4323',.55,32,.31,depth=.0019)
    q=Batch()
    for i,(x,y,l,h) in enumerate(((-1.481,-7.207,.257,.028),(-1.51,-7.167,.063,.042),
                  (-.301,-7.311,.334,.037),(-2.784,-7.283,.282,.031),
                  (.262,-7.315,.193,.029),(-2.099,-7.218,.118,.026),
                  (.923,-6.397,.144,.011),(.616,-5.122,.146,.023),
                  (-2.438,-4.483,.188,.014),(-1.202,-5.098,.074,.013),
                  (-2.707,-5.462,.159,.017),(1.338,-6.398,.276,.016),
                  (-1.71,-6.402,.116,.011),(-2.947,-7.306,.183,.043))):
        for j in range(16):
            u=x+rng.uniform(-.5,.5)*l
            v=y+rng.uniform(-.018,.019)
            if in_centres(u,v,.041) or v< -7.311:continue
            r=rng.uniform(.009,.036)
            z=ground(u,v)
            b=rng.uniform(.25,1.07)*h
            if j%4==0:
                flakes(q,rng,u,v,z+.0003,r*1.72,r*.72,clay,.1,.0016,12)
            else:
                pebble(q,rng,u,v,z-.002,r,b,green if j%3 else soot,4)
                if j%4==1:
                    lean=rng.uniform(-.016,.02)
                    q.tube([(u,v,z),(u+lean,v+.004,z+b*1.31),(u+lean+.008,v+.004,z+b*1.48)],
                           [.003,.0036,.0016],flower,3)
    q.object(col,'moss in joints')


def tin_and_sticks(col,ground):
    """Squashed empty food tin with a double seam and torn paper band.
    A snapped bamboo chopstick and its splinter near the same dirty joint."""
    rng=Random(991)
    bright=mat('can bead','#BFB49A',.304,22,.34,.67,'#79492B')
    dull=mat('old tin','#70716A',.443,37,.47,.51,'#93512B',.00089)
    inner=mat('can inside','#393935',.38,18,.21,.315)
    flax=mat('old paper label','#AE915B',.5,25,.34,wear='#58462B')
    red=mat('printing on tin','#943124',.42,23,.36,wear='#864C27')
    q=Batch()
    n=24
    # Local +X runs through the mouth of the crumpled can.
    for i,(x,r) in enumerate([(-.06,.035),(-.062,.044),(-.059,.045),(-.056,.044),(-.056,.041),
                                 (-.046,.041),(-.042,.042),(-.037,.041),(-.027,.041),(.016,.038),
                                 (.032,.041),(.039,.043),(.044,.041),(.052,.041),(.054,.044),
                                 (.059,.044),(.060,.041),(.056,.039),(-.056,.038)]):
        pts=[]
        for j in range(n):
            t=tau*j/n
            z=r*sin(t)*(.84-.44*((x+.062)/.125))
            u=r*cos(t)*(1.07+.016*sin(j*1.4))
            dent=max(0.,1.-abs(x-.013)*29)*max(0.,sin(t))*rng.uniform(.014,.024)
            pts.append((x+.0014*sin(t*5),u,z-dent-.009*x/.062+.004*sin(t*3)))
        loop=q.pts(pts)
        if i:
            for j in range(n):
                m=bright if i in (1,2,3,14,15,16) else inner if i>16 else dull
                if i in (7,8,9) and j<17+int(cos(i)*4):m=red if i==8 else flax
                q.face((prev[j-1],prev[j],loop[j],loop[j-1]),m)
        else:q.face(loop[::-1],bright)
        prev=loop
    q.face(prev,inner)
    x,y=-1.838,-7.187
    q.object(col,'crushed tin',(x,y,ground(x,y)-min(p[2] for p in q.v)-.0009),(0,0,2.37))
    # A split pair kicked into a gap near the left reflection.
    m=mat('split bamboo','#C39851',.39,24,.32,wear='#826038')
    pulp=mat('exposed bamboo','#DEC38B',.434,36,.246)
    q=Batch()
    for i,(x,y,a,length) in enumerate(((.685,-5.293,.814,.201),(.686,-5.231,-.157,.146),
                                      (.857,-5.266,1.366,.058))):
        p=(x,y,ground(x,y)+.0038+i*.0017)
        X=x+cos(a)*length
        Y=y+sin(a)*length
        end=Vector((X,Y,ground(X,Y)+.0024))
        q.tube([p,end],[.0048,.0032],m,6)
        if i:
            q.tube([end,end+Vector((cos(a)*.024,sin(a)*.024,.004))],[.0027,.0004],pulp,4)
    q.object(col,'lost chopsticks')


def on_the_water(col):
    """Two curled leaves in shallow depressions. Their slow travel is interrupted
    by a half turn, then the near one catches the broken lip of the high stone."""
    rng=Random(5168)
    straw=mat('drifting fibres','#CAA352',.45,27,.31)
    ochre=mat('small sycamore','#CA872D',.31,22,.52,wear='#8F461D',depth=.00039)
    rust=mat('copper laurel','#854D20',.385,29,.43,wear='#562A17')
    for index,l,w,tone,poses in [
            (0,.15,.042,ochre,[(-12,-.239,-.021,-.4),(6,-.204,-.011,-.28),
                         (22,-.163,.017,.36),(44,-.126,.036,.192),(64,-.044,.022,.498),
                         (81,.027,.032,.576),(95,.124,.043,.084),(129,.203,.037,-.428)]),
            (2,.113,.028,rust,[(-7,-.138,-.021,2.695),(8,-.118,-.017,2.847),
                         (31,-.029,-.022,3.23),(53,-.004,-.011,3.14),
                         (71,.043,.008,3.58),(92,.118,.023,4.047),
                         (102,.131,.024,4.223),(124,.135,.026,4.115)])]:
        x,y,_,_=HOLLOWS[index]
        o=adrift(col,rng,'across the light '+str(index),l,w,tone,straw)
        for i,v in enumerate(o.data.vertices):
            u=(v.co.x/l+.5)
            v.co.z+=.032*max(0,u-.44)**2
            if i in (30,39,44): v.co.y*=.51
        for f,dx,dy,angle in poses:
            pose(o,f,x+dx,y+dy,base.POOL_Z-.00018+.00035*sin(f*.32),angle,
                 .075*cos(f*.609+index))
        # Short train of airy flecks tied to the trailing edge. No ring geometry.
        q=Batch()
        air=mat('surface air '+str(index),'#859599',.186,0,.70)
        for j in range(13):
            X=rng.uniform(-l*.58,-l*.2)
            Y=rng.uniform(-w*.5,w*.24)
            r=rng.uniform(.00095,.0049)
            q.tube([(X,Y,-.001),(X,Y,.0006),(X,Y,r*.55)],[r,r*.88,r*.47],air,5)
        film=q.object(col,'trailing flecks '+str(index),smooth=True)
        film.parent=o


def runnel(col):
    """The thin overflow at the shop steps runs east to the iron inlet.
    Keep it between the stepping stones and the first standing pools."""
    rng=Random(541)
    q=Batch()
    water=mat('stream by shops','#272A28',.084,0,.84)
    p=craft.principled(water)
    t=water.node_tree
    n=moving_bump(t,True)
    for field in ('Normal','Coat Normal'): t.links.new(n,p.inputs[field])
    p.inputs['Coat Roughness'].default_value=.053
    p.inputs['Coat IOR'].default_value=1.333
    def route(x):
        return -7.266+.014*cos(11*x+.5)+.008*sin(21*x)
    for a,b in [(-2.343,-1.116),(-.821,.267)]:
        for i in range(93):
            frac=i/92
            x=a+frac*(b-a)
            y=route(x)
            w=.039*(.62+.38*sin(frac*pi)**.64)*rng.uniform(.81,1.14)
            row=q.pts([(x,y+k*w,.00234+.00056*sin(x*17+3*k)-.0047*abs(k)**7)
                       for k in (-1,-.81,-.48,.26,.77,1)])
            if i:q.join(row,prev,water,False)
            prev=row
    q.object(col,'spill along shop step',smooth=True)
    fleck=mat('torn froth','#9DAFA7',.26,0,.56)
    # Air caught along the fastest strip only. Taper into the opening.
    for a,b,speed,phase in [(-1.674,-1.18,.187,11),(-1.588,-1.156,.22,34),
                                          (-.769,.21,.205,0),(-.714,.198,.231,29),
                                          (-.76,.219,.174,65),(-.685,.21,.211,88)]:
        q=Batch()
        for j in range(6):
            x=rng.gauss(0,.017)
            y=rng.gauss(0,.004)
            r=rng.uniform(.0014,.0051)
            q.tube([(x,y,-.001),(x,y,.001),(x,y,.76*r)],[r,r*.93,r*.45],fleck,5)
        o=q.object(col,'skimming east')
        duration=round(24*(b-a)/speed)
        for j in range(29):
            u=j/28
            x=a+u*(b-a)
            o.location=(x,route(x)+.005*sin(32*x+phase),.00261+.0003*cos(19*x-phase))
            o.scale=(min(1,8*u,10*(1-u)),)*3
            for path in ('location','scale'):
                o.keyframe_insert(path,frame=phase+u*duration)
        for fc in o.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
            fc.modifiers.new('CYCLES')

# Assembly. Read crown heights before reworking the shared mesh.
def build():
    col=bpy.data.collections.new('STREET')
    bpy.context.scene.collection.children.link(col)
    root,flags=paving(col)
    mat_water=pools(col)
    furnishings(col)
    ground=Surface(flags)
    wet_seams(col,ground,mat_water)
    ground.record_water(col)
    stones,damage=hand_cut(col,flags)
    texture_setts(stones)
    repairs(col,damage,ground)
    road_marks(col,ground)
    oil_eyes(col)
    stopcocks(col,ground)
    cracks(col,ground)
    litter(col,ground)
    market(col,ground)
    sprig(col,ground)
    drifting_leaves(col)
    grate(col,root)
    catchpits(col,ground)
    dropped_peppers(col,ground)
    split_scallions(col,ground)
    wheel_track(col,ground)
    pressed_leaves(col,ground)
    joints(col,ground)
    tin_and_sticks(col,ground)
    on_the_water(col)
    runnel(col)
