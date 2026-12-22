"""Still open | The supper on the pass.

Local layouts are in mm relative to BOWL_POS in plan and SOUP_Z in elevation.
Angles are radians. Spoon stations are relative to SPOON_HEAD. The shared
recipes create the china and six thin sheets. Shape and animate those first,
then compute the liquid, then ray-cast into the finished surfaces for garnish.
All animation is stored in object, shape key or material actions.

For layout changes adjust FOLDS and SHAPING together, then check SCALLIONS,
OIL_PAIRS and BLISTERS against the silhouette. The highest crimp is FLAPS[5].
The moving garnish is SCALLIONS[0], with its arc in ROCK. DRIP controls the
run down the outer wall and triggers each section of its wake.
"""
import sys, random
from math import sin,cos,pi,tau,exp,hypot
import numpy as np
import bpy
from mathutils import Vector, Euler
import base, shared as s
import craft

P='BOWL_'
X,Y=base.BOWL_POS[:2]
Z=base.SOUP_Z

SPOON_SEED=773
SPOON_BEADS=[(-24,-10,.85),(-22,-12,.37),(-2,-18.8,.83),(2,-19,.51),
             (12,16.3,1.02),(14,16.8,.43),(30,1.4,1.74),(34,2.3,.85),
             (35,6,.56),(39,-6,.4),(52,-2,1.32),(55,-.5,.64),(69,1,.4),(87,-3.4,.71),(94,3,.43),
             (69,-3.8,1.13),(71,-4.1,.44),(76,2.78,1.2),(77.73,3,.45),(75.82,4.61,.38),
             (-18,12.9,.84),(-15.8,14,.48),(1.76,-18.27,.42),(11,-14.71,.81),(11.87,-14.85,.32),
             (56,-3.7,.36),(54,-3.55,.71),(60,-3.7,.44),(54.8,-3.8,.21),
             (24.,9.6,.71),(22.71,9.1,.46),(22.62,8.47,.24),(28,7.83,.21)]

# Slow eddy alongside the nearest right-hand fold. Offsets in millimetres,
# with roll, pitch and heading. Far edge alternately dips and rights itself.
ROCK=[
    (-16,-.6,-.7,.27,.04,-.71), (1,-1.28,.1,.61,.13,-.46),
    (16,-.3,1.18,.36,-.12,-.21), (29,1.7,.8,.15,-.27,.03),
    (42,2.1,-.33,.32,-.17,.27), (58,1.39,-1.12,.025,.05,.18),
    (71,-.57,-1.63,.21,.27,-.04), (89,-1.14,-.31,.51,.063,-.44),
    (106,-.12,.37,.29,-.13,-.93), (120,1.21,.86,.53,-.27,-1.17),
    (136,1.93,.51,.22,-.18,-1.06)]
# x,y,radius,compression,height,arc fraction,pith index,heading,tilt
SCALLIONS=[
 (20,-13.2,5.15,.84,1.86,1,3,-.51,.31),
 (40,12,3.72,.7,1.52,.74,1,.66,-.24),
 (-47,3,3.16,.93,1.22,1,0,-1.3,.21),
 (-42,-20,3.69,.73,1.42,.83,2,.28,.31),
 (-16,-24,3.61,.74,1.35,.63,1,1.56,.32),
 (-33,44,3.24,.82,1.82,1,1,.48,.5),
 (28.2,31.6,4.19,.84,1.63,1,1,2.1,-.21),
 (-55,6,2.9,.85,1.4,.7,2,-1.75,.31),
 (50,-15,3.2,.71,1.39,.87,2,.63,.57),
 (15,10,3.38,.83,1.64,.72,2,-.52,.19),
 (-12,28,3.13,.82,1.23,.72,1,1.03,.21)]
PERCHED={3,9,10,12}
SEGMENTS,RINGS=312,143
SLIVERS=[(-24,-18,7.2,.79,1.2),(-22,13,6.1,.96,1.86),(-51,14,10.2,.85,.76),
         (6,46,7.8,.95,.82),(25,33,9.1,.8,-2.1),(30.8,-18.1,8.05,.74,-.41),(-47,22,7.1,.83,.19)]

OIL_SEED,OIL_EYES=9428,128
# axis of separation and total displacement
OIL_PAIRS=[(25.8,-25.8,3.88,2.46,-.21,5.2),(-59,9,2.73,1.49,-1.29,4.6),
           (44,36,3.42,2.48,.36,5.2),(-16,3,2.78,1.73,-.24,4.9)]
PEPPER_SEED=292
PEPPER_PATCHES=[(-26,-18,14),(23,-16,11),(40,-6,10),(7,11,6),(-41,11,7),(-32,-18,13),(-6,-22,9),(6,10,8),(51,26,7),(-58,0,8)]
BUBBLE_SEED=348
BUBBLES=[(-48,10,7),(-14,-19,6),(13,-7,6),(30,-20,8),(52,-10,6),(-36,-29,4),(46,9,6),(-9,13,5),(36,-20,7),(57,-6,6),(-56,-22,5),(-29,4,5)]

# time, height above foot (mm), stretching of the pendant end
DRIP=[(-15,59.44,.76),(5,58.72,.88),(17,58.25,1.),(28,56.85,1.07),
      (36,53.23,1.25),(43,51.18,.96),(55,50.97,.87),(63,50.27,1.0),
      (72,46.2,1.34),(79,40.8,1.29),(88,38.6,.92),(102,37.9,.93),
      (114,35.67,1.1),(128,30.42,1.21),(139,28.8,.96)]

CHINA_SEED=7738
GLAZE_PINS,FRECKLES=29,8
WALL_DROPS=[(-2.42,55.4,.98),(-2.32,49,.45),(-2.38,58,.47),(-2.64,44,.71),
            (-2.12,37,1.15),(-2.09,38,.51),(-2.03,37,.35),(-1.7,57.8,.65),
            (-1.73,55.39,.4),(-1.60,57.3,.39),(-1.3,46,1.04),(-1.34,46,.41),
            (-1.08,58,1.23),(-1.05,55.5,.73),(-.63,53.55,.81),(-.55,53.3,.39),
            (-.66,43,1.33),(-.47,42.56,.39),(-.29,40.56,.57),(-2.9,54,.97)]
LIP_DROPS=[(-.85,1.02),(-.81,.55),(-1.49,.93),(-1.86,.42),(-1.90,.55),(-2.65,1.05),
           (.39,.93),(.465,.38),(.64,.56),(.87,.4),(1.32,.57),(2.51,1.12),(2.55,.61),(2.59,.38)]

SILL_SEED=3277
FOOT_MARKS=8
# Relative to bowl in mm. Spatter follows the reach from pot towards hatch.
SPLASHES=[(111,28,24,10.1,.46),(102,8,9.4,5.23,.12),(93,8,4.14,2.08,-.35),
          (69,-29,12.66,4.94,-.03),(72,-33,4.85,2.85,.34),(-77,24,10.31,5.22,-.19),
          (139,53,14.1,5.82,.14),(74,85,6.04,2.4,.1),(80,84,3.2,1.26,.4),
          (-43,73,6.17,2.12,.12),(95,12,8.6,4,-1.71)]
SPATTER=[(91,-17,8.3,6,14),(110,13,11,14,11),(71,79,13,7,16),
         (95,47,12,5,10),(-71,50,8,18,9),(60,-47,9,7,12),(112,97,14,6,9)]
CRUMBS=[(99,1,8,4),(126,55,7,4),(78,70,6,6),(-73,29,5,4),(86,36,4.2,5),(141,8,4.4,4)]
STARCH=[(77,-36,6.3,.67,.22),(88,-33,2.6,.57,.12),(91,-32,1.04,.55,.04),
        (95,7,1.1,.69,0),(138,58,1.4,.49,-.33),(132,60,2.4,.61,-.42),
        (-76,30,3.2,.36,.32),(74,83,6.4,.48,.28)]

# start/end of skin edge, sideways bias, half span, folded-back distance,
# height of roll, diagonal cut. Other two pieces left open or half submerged.
FLAPS={
    0:(18,46,2.9,10.2,-1.8,7.8,5.9),
    1:(10,43,4.1,11.9,-2.4,4.5,-4),
    2:(19,45,-3,10.2,-1.4,6.6,-5.3),
    5:(18,43,2.1,12.4,1.9,12.3,5.8)}
BLISTER_SEED=1039
# fold index, local target in bowl (from the front), spread and count
BLISTERS=[(0,-34,-20,8,4,7),(0,-48,-20,10,3,6),(1,-6,-22,11,5,11),
          (1,5,-29,6,5,7),(2,39,-11,5,4,6),(2,52,1,13,4,8),
          (3,-40,13,5,4,5),(4,-16,30,4,4,5),(5,11,14,15,6,13),(5,5,8,9,3,6),(1,6,-24,6,4,11),(0,-39,-20,6,3,7),(5,16,11,6,4,8),(2,42,-5,5,4,5)]
CURRENT_FOLDS=(0,1,2,4,5)
CUT_SEED=545
CUT_BEADS=(6,3,1,4,2,1,3,1,3,2,1)

# dx dy depth pitch roll heading seed
FOLDS=[
 (-33.6,-16,3.7,-.118,.14,3.62,7),
 (  6,-26.5,2.6,-.13,-.095,2.42,15),
 ( 36, -6,5.6,-.16,.07,.517,6),
 (-43, 15,4.85,-.21,-.12,2.19,22),
 (-15, 33,3.95,-.125,-.14,1.78,13),
 (  9.75, 10.2,2.2,-.239,-.102,1.455,11)]
# head proportions, curl of neck, spread of fan, loft and loss at tips
SHAPING=[
 (1.11,.97,.9, .77,.16, 2,6),
 (1.02,1.07,1.02,.93,.18,3,3.2),
 (.93,1.08,1.11, .71,.23,1.7,4),
 (1.15,.9,.91,-.73,.21, 1.6,8),
 (1.,1.1,1.04,-.81,.14,-2,7),
 (1.09,1.07,.95,-1.32,.21,6,8.2)]


# Mesh, contacts and material helpers


# Additional pale inner rings, a torn green end, two tiny cuts at the left.
SCALLIONS.extend([
 (-27,4,2.25,.77,1.37,.86,3,-1.04,.58),
 (-5,-10.2,2.04,.79,1.14,.51,2,-.62,.68),
 (24.3,-17.8,2.87,.58,1.31,.71,1,1.6,.29),
 (-54.5,24,2.04,.79,1.86,.66,0,2.7,.63),
 (45.3,21,2.63,.78,1.81,.56,3,1.36,.52),
 (-21,1,1.87,.94,1.26,1.,1,.91,-.94)])
CUT_BEADS+=(3,1,2,2,3,2)

def point(x,y,h=0):
    return Vector((X+x*.001,Y+y*.001,Z+h*.001))


def mesh(col,name,v,f,mat,pos=s.ZERO):
    return s._mesh(P+name,v,f,mat,pos,col=col,smooth=True)


def facet(o,*mats,indices):
    for mat in mats: o.data.materials.append(mat)
    o.data.polygons.foreach_set('material_index',indices)


def oval(col,label,pos,axes,m,normal=(0,0,1),twist=0,N=16,L=8,irregular=0,phase=0,taper=0):
    # Parametric lens oriented to a tangent plane, axes in mm. +Y is up on wall.
    rx,ry,h=(v*.001 for v in axes)
    verts=[(0,0,-h)]
    faces=[]
    for j in range(1,L):
        v=pi*(j/L-.5)
        for i in range(N):
            a=tau*i/N
            r=cos(v)*(1+irregular*(sin(4*a+phase+v)*.6+.62*cos(3*a-phase-v)+.4*sin(7*a+phase+2*v)))
            x,y=r*cos(a),r*sin(a)
            verts.append((rx*x*(1-taper*y),ry*y,h*sin(v)*(1-taper*y)))
    tip=len(verts)
    verts.append((0,0,h))
    for i in range(N):
        a=1+i
        b=1+(i+1)%N
        faces.append((0,b,a))
        for j in range(1,L-1):
            faces.append((a,b,b+N,a+N))
            a,b=a+N,b+N
        faces.append((a,b,tip))
    o=mesh(col,label,verts,faces,m,pos)
    o.rotation_euler=(Vector(normal).to_track_quat('Z','Y') @ Euler((0,0,twist)).to_quaternion()).to_euler()
    return o


def interpolate(values,i,t):
    p,q=values[i:i+2]
    a,b=values[max(0,i-1)],values[min(len(values)-1,i+2)]
    if not i: a=q.copy(); a[1]*=-1
    if i==len(values)-2: b=p.copy(); b[1]*=-1
    return p+(.5*t)*((q-a)+t*((2*a-5*p+4*q-b)+t*(3*(p-q)-a+b)))


class Surface:
    """World-space contact on this bowl. Rays start above the tallest fold."""
    def __init__(self,soup,folds):
        bpy.context.view_layer.update()
        self.stock=craft._world_tree(soup)
        self.folds=[craft._world_tree(o) for o in folds]
        self.taken=[]
    def top(self,x,y,food=True):
        result=self.stock.ray_cast(point(x,y,48),(0,0,-1))[:2]
        if food:
            for tree in self.folds:
                p,n=tree.ray_cast(point(x,y,48),(0,0,-1))[:2]
                if p and p.z>result[0].z: result=p,n
        return result
    def gap(self,x,y):
        p=self.top(x,y,False)[0]
        return min((t.find_nearest(p,.016)[3] or .016)*1000 for t in self.folds)
    def fits(self,x,y,r):
        if hypot(x,y)+r>69.5: return False
        if any(hypot(x-a,y-b)<r+c for a,b,c in self.taken): return False
        q,n=self.top(x,y)
        return q.z<Z+.00087 and self.gap(x,y)>.76*r


def glaze(name,hue=s.RICE,rough=.21,coat=.54,var=.078):
    m=s._mat(P+name,hue,rough,grain=142,depth=.000022,coat=coat,var=var)
    p=craft.principled(m)
    nt=m.node_tree
    n=craft._noise(nt,68,3,7.1).outputs['Fac']
    nt.links.new(craft._math(nt,'ADD',.035,craft._math(nt,'MULTIPLY',.168,n)),p.inputs['Coat Roughness'])
    return m


def film(name,hue,ior,tint,rough=.032):
    # A floating film is the *upper* interface only. Preserve the single
    # refraction by the broth and the light path into the bowl below it.
    m=s._mat(P+name,hue,rough)
    p=craft.principled(m)
    nt=m.node_tree
    p.inputs['Metallic'].default_value=.93
    reflection=nt.nodes.new('ShaderNodeFresnel')
    reflection.inputs['IOR'].default_value=ior
    transparent=nt.nodes.new('ShaderNodeBsdfTransparent')
    transparent.inputs['Color'].default_value=(*tint,1)
    mix=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(reflection.outputs[0],mix.inputs[0])
    nt.links.new(transparent.outputs[0],mix.inputs[1])
    nt.links.new(p.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs['Surface'])
    return m


def bead_mat():
    m=s._mat(P+'damp crystal','#FDFAF5',.044)
    p=craft.principled(m)
    p.inputs['IOR'].default_value=1.334
    p.inputs['Transmission Weight'].default_value=1.
    p.inputs['Coat Weight'].default_value=.29
    p.inputs['Coat Roughness'].default_value=.103
    p.inputs['Coat IOR'].default_value=1.333
    out=craft._shadow_through(m.node_tree,p,(.99,.98,.96),1.)
    nt=m.node_tree
    gloss=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    gloss.inputs['Roughness'].default_value=.047
    gloss.inputs['Color'].default_value=(.142,.14,.137,1)
    wet=nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(out.inputs['Surface'].links[0].from_socket,wet.inputs[0])
    nt.links.new(gloss.outputs[0],wet.inputs[1])
    nt.links.new(wet.outputs[0],out.inputs['Surface'])
    return m



# The turned bowl, its glaze and cooling drops


def glaze_age(m,amount):
    # A few islands of very fine crazing, scuffed glaze and throwing marks.
    # Base tones and pigment come from the common rice and cobalt swatches.
    nt=m.node_tree
    p=craft.principled(m)
    pos=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    def vec(op,a,b):
        n=nt.nodes.new('ShaderNodeVectorMath')
        n.operation=op
        nt.links.new(a,n.inputs[0])
        if isinstance(b,tuple): n.inputs[1].default_value=b
        else: nt.links.new(b,n.inputs[1])
        return n.outputs[0]
    def scale(v,x): return vec('MULTIPLY',v,(x,)*3)
    def mul(a,b,clamp=False):return craft._math(nt,'MULTIPLY',a,b,clamp)
    def sub(a,b):return craft._math(nt,'SUBTRACT',a,b)
    def add(a,b):return craft._math(nt,'ADD',a,b)
    cloud=craft._noise(nt,74,3.7,3.1)
    marble=craft._noise(nt,371,3.1,8.4)
    bend=vec('ADD',pos,scale(cloud.outputs['Color'],.004))
    bend=vec('ADD',bend,scale(marble.outputs['Color'],.00069))
    v=nt.nodes.new('ShaderNodeTexVoronoi')
    v.feature='DISTANCE_TO_EDGE'
    v.inputs['Scale'].default_value=183
    nt.links.new(bend,v.inputs[0])
    mask=mul(5.8,sub(cloud.outputs['Fac'],.555),True)
    crack=mul(mask,sub(1,mul(69.,v.outputs['Distance'],True)))
    pits=mul(10.,sub(marble.outputs['Fac'],.684),True)
    thrown=craft._noise(nt,76,3.1,0,vec('MULTIPLY',pos,(.43,.43,11))).outputs['Fac']
    color=craft._source(nt,p.inputs['Base Color'])
    nt.links.new(craft._mix_color(nt,mul(amount,add(mul(.35,crack),mul(.26,pits))),color,
                                  (.168,.094,.048)),p.inputs['Base Color'])
    h=add(add(mul(.55,thrown),mul(.42,cloud.outputs['Fac'])),mul(-.52,add(crack,pits)))
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000071
    bump.inputs['Strength'].default_value=.31
    nt.links.new(h,bump.inputs['Height'])
    nt.links.new(craft._source(nt,p.inputs['Normal']),bump.inputs['Normal'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    nt.links.new(bump.outputs[0],p.inputs['Coat Normal'])
    nt.links.new(add(.069,add(mul(.132,cloud.outputs['Fac']),mul(.133,mask))),p.inputs['Coat Roughness'])


def china(col):
    bowl=s.bowl(base.BOWL_POS,prefix=P+'canton_',collection=col)
    glaze_age(bowl.data.materials[0],.56)
    glaze_age(bowl.data.materials[1],.18)
    # Different strokes lose pigment independently. Keep the shared blue
    # in the body of each stroke and gather dark pigment at the overlaps.
    me=bowl.data
    wash=np.zeros(len(me.vertices),np.float32)
    for j in (21,22,23,24,34,35):
        for i in range(256):
            a=i*tau/256
            k=1+256*(j-1)+i
            v=me.vertices[k]
            band=j//2 if j>30 else (j-21)//2
            side=1 if j in (22,24,35) else -1
            fade=sum(exp(-((a-t+.007*side)/spread)**2) for t,spread in
                     ((4.41,.087),(5.085,.055),(4.972,.047),(3.89,.042),(1.13,.077),(2.09,.052)))
            seam=sum(exp(-((a-t-.013*side)/.036)**2) for t in (4.62,5.39,1.736))
            wash[k]=(.28+.15*cos(j*2.81))*fade-.63*seam+.015*sin(85*a+6*j)
            width=.00009 if j in (21,22) else .00016
            dz=.00013*sin(9*a+.34*j)+.000041*cos(33*a+j)+.000032*sin(59*a+j*.82)
            dz+=side*width*(sin(17*a+band)-.94*fade+.81*seam+.36*sin(41*a+j))
            v.co.z+=dz
            v.co.x+=.28*dz*cos(a)
            v.co.y+=.28*dz*sin(a)
    me.attributes.new('pigment','FLOAT','POINT').data.foreach_set('value',wash)
    nt=me.materials[1].node_tree
    p=craft.principled(me.materials[1])
    pigment=nt.nodes.new('ShaderNodeAttribute')
    pigment.attribute_name='pigment'
    v=pigment.outputs['Fac']
    current=craft._source(nt,p.inputs['Base Color'])
    faded=craft._mix_color(nt,craft._math(nt,'MULTIPLY',.42,v),current,(.623,.571,.429))
    nt.links.new(craft._mix_color(nt,craft._math(nt,'MULTIPLY',-1.,v),faded,(.003,.009,.057)),p.inputs['Base Color'])
    # Little knock at the front left corner. Two mm of missing glaze with
    # an irregular grey, silica-rich biscuit exposed on the inside of it.
    for j in (26,27,28,29,30,31):
        for i in (173,174,175):
            a=i*tau/256
            loss=(.14,.53,1,.73,.31,.02)[j-26]*(.16,1,.24)[i-173]
            v=me.vertices[1+256*(j-1)+i]
            v.co.z-=loss*.00064
            v.co.x-=loss*.00046*cos(a)
            v.co.y-=loss*.00046*sin(a)
    me.update()
    return bowl


def patina(col,tree,wall):
    rng=random.Random(9121)
    bare=s._mat(P+'kaolin','#ADA18F',.53,grain=1074,depth=.00015,var=.49)
    dark=s._mat(P+'kiln line','#BFAF96',.39,grain=632,depth=.00003,var=.28,coat=.15)
    tea=film('stock halo','#FFE5B3',1.36,(.969,.872,.693),.19)
    wash=film('drying stock','#FFF0D8',1.372,(.977,.938,.806),.193)
    trail=film('traces','#FDF2DD',1.35,(.976,.908,.772),.104)
    # Stains are mostly dried. The glaze remains visible through the film.
    for mat,level in ((wash,.17),(tea,.41),(trail,.23)):
        nt=mat.node_tree
        out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
        tr=nt.nodes.new('ShaderNodeBsdfTransparent')
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=level
        nt.links.new(tr.outputs[0],mix.inputs[1])
        nt.links.new(out.inputs['Surface'].links[0].from_socket,mix.inputs[2])
        nt.links.new(mix.outputs[0],out.inputs['Surface'])
    def inside(a,z):
        u=Vector((cos(a),sin(a),0))
        return tree.ray_cast(Vector(base.BOWL_POS)+Vector((0,0,z*.001)),u)[:2]
    # Ray cast along the diagonal so that the shell of exposed biscuit
    # conforms even where the porcelain curls over.
    def pit(u,w):
        a=174*tau/256+u/79.
        axis=Vector((cos(a),sin(a),0))
        normal=(axis+Vector((0,0,1.06))).normalized()
        q=Vector(base.BOWL_POS)+axis*((79.67-w)*.001)+Vector((0,0,(61.15+w)*.001))
        p,n=tree.ray_cast(q+.004*normal,-normal)[:2]
        return p+n*.000029
    v=[pit(0,0)]; f=[]; ids=[]
    for j,r in enumerate((.32,.58,.83,1.)):
        for i in range(40):
            a=i*tau/40
            d=r*(1+.14*sin(5*a)+.13*cos(3*a)+.084*sin(11*a)+rng.uniform(-.043,.043))
            v.append(pit(1.62*d*cos(a),.749*d*sin(a)+.113*d*cos(a)))
            m=1+j*40+i; b=1+j*40+(i+1)%40
            f.append((m-40,m,b,b-40) if j else (0,m,b))
            ids.append(int(j==3 and rng.random()<.67))
    chip=mesh(col,'scoop nick',v,f,bare)
    facet(chip,dark,indices=ids)
    # Hairline under the lip, another crossing the lower band. Small
    # secondary forks, fading gently as the crack gets finer.
    for a,z,dx,dz,w in [(-2.014,60.6,9,-20,.066),(-1.949,50.8,8,-4.8,.036),
                         (-1.134,58.4,-16,-16,.047),(-1.226,52.1,-9,1.7,.037)]:
        v=[]; f=[]
        for j in range(103):
            t=j/102
            angle=a+(dx*t+sin(14*t)*.73+.28*sin(37*t)+.064*cos(83*t)+rng.uniform(-.065,.065))/76
            h=z+dz*t+.49*sin(15*t+1.1)+.138*sin(39*t)
            for u in (-1,1):
                p,n=wall(angle+u*w/76*(.17+sin(pi*t)**.67)*rng.uniform(.67,1.13),h)
                v.append(p+n*.000014)
            k=len(v)-1
            if j:f.append((k-3,k-1,k,k-2))
        mesh(col,'glaze check',v,f,dark)
    # Tide of the ladle on the inside. Thin amber outline above a broader
    # drying wash. Break the edge where the stock ran back down.
    for idx,(start,length,hi) in enumerate([(.26,.67,1.38),(1.,.19,1.14),(1.24,.23,2.09),
            (1.53,.83,1.42),(2.39,.42,2.28),(2.86,.21,1.62)]):
        v=[]; f=[]; ids=[]
        N=int(length*350)
        for j in range(N+1):
            t=j/N; a=start+length*t
            top=47.49+sin(pi*t)**.42*(hi+.29*sin(27*a)+.17*sin(63*a)+.116*cos(147*a)+rng.uniform(-.079,.079))
            for k,h in enumerate((47.32,top-.167-.071*sin(91*a),top)):
                p,n=inside(a,h)
                v.append(p+n*.000026)
                b=len(v)-1
                if j and k:
                    f.append((b-3,b,b-1,b-4))
                    ids.append(int(k==2))
        o=mesh(col,'broth mark',v,f,wash)
        facet(o,tea,indices=ids)
    for a,z,w in [(1.06,50.1,.44),(.69,51.4,.58),(.722,50.4,.34),(1.91,50.4,.76),
                 (1.927,50.8,.29),(2.57,53.8,.71),(2.49,50,.39),(1.52,51.2,.46),(2.533,52.4,.21)]:
        p,n=inside(a,z)
        oval(col,'soup spat',p,(w,w*1.24,w*.39),tea,n,.24,N=18,L=8,irregular=.101,phase=a)
    for a,z,l,w in [(-2.33,60.72,11.7,.61),(-1.646,60.8,12.1,.662),(-.981,59.8,8.93,.37)]:
        v=[]; f=[]
        for j in range(84):
            t=j/83
            h=z-l*t
            r=(.57+.18*cos(18*t)+.06*sin(42*t)+.59*exp(-((t-.92)/.059)**2))*w*min(1,(1-t)**.5*3.6,t**.4*2.7)
            angle=a+.0029*sin(.74*h)+.006*sin(5*t)
            for k in range(9):
                u=k/4-1
                p,n=wall(angle+u*r/76,h)
                v.append(p+n*(.000019+.000235*(1-u*u)*r**1.6))
                b=len(v)-1
                if j and k:f.append((b-10,b-1,b,b-9))
        mesh(col,'ladle run',v,f,trail)


def vessel_wall(col,vessel,water):
    bpy.context.view_layer.update()
    tree=craft._world_tree(vessel)
    def wall(a,z):
        def location(a,z):
            u=Vector((cos(a),sin(a),0))
            p=Vector(base.BOWL_POS)+u*.11+Vector((0,0,z*.001))
            return tree.ray_cast(p,-u)[0]
        p=location(a,z)
        tangent=location(a+.019,z)-location(a-.019,z)
        slope=location(a,z+.72)-location(a,z-.72)
        return p,tangent.cross(slope).normalized()
    rng=random.Random(CHINA_SEED)
    umber=s._mat(P+'kiln freckles','#986749',.34,grain=473,depth=.000054,var=.62,coat=.33)
    pale=s._mat(P+'pinhole','#C9AA85',.42,grain=850,depth=.00008,var=.48,coat=.34)
    for i in range(GLAZE_PINS+FRECKLES):
        a=rng.uniform(-2.86,-.36)
        z=rng.uniform(29,60.46)
        p,n=wall(a,z)
        dark=i<FRECKLES
        r=rng.uniform(.093,.21) if dark else rng.uniform(.125,.29)
        oval(col,'fired fleck' if dark else 'pinprick',p-n*.000008,(r,.83*r,.029),umber if dark else pale,n,
             rng.uniform(-pi,pi),10,6,.17,i)
    for i,(a,z,r) in enumerate(WALL_DROPS):
        p,n=wall(a,z)
        oval(col,'cooling bead',p-n*r*.00007,(r,r*rng.uniform(.94,1.76),r*.86),water,n,
             rng.uniform(-.24,.24),22,11,.053,i,.21)
    # Condensation sat in the roll of the rim. A few drops join into
    # larger beads in the hollows left by the potter.
    mist=[(-2.24,.81),(-2.208,.48),(-2.187,.33),(-1.319,.71),(-1.287,.36),
          (-.702,.52),(-.723,.38),(1.93,.57),(1.961,.97),(1.995,.42)]
    for i,(a,r) in enumerate(LIP_DROPS+mist):
        p,n=tree.ray_cast(point(78.37*cos(a),78.37*sin(a),24),(0,0,-1))[:2]
        oval(col,'at lip',p-n*r*.00007,(r,r*rng.uniform(.72,.94),r*.64),water,n,a,22,10,.051,i)
    patina(col,tree,wall)
    runner(col,wall,water)


def runner(col,wall,water):
    # A rivulet sticks at two changes in curvature then lets go. The film
    # behind it grows in overlapping segments, never in advance of the bead.
    def heading(z): return -.955+.0052*sin(.54*z)+.00076*(z-54)+.00154*sin(z*1.27)
    o=oval(col,'running bead',point(0,0),(2.25,3.11,2.09),water,N=56,L=30,irregular=.022,taper=.283)
    for i,(fr,z,stretch) in enumerate(DRIP):
        p,n=wall(heading(z),z)
        o.location=p+n*.00021
        o.rotation_euler=(n.to_track_quat('Z','Y')@Euler((0,0,.1*sin(.54*z))).to_quaternion()).to_euler()
        o.scale=(stretch**(-.44),stretch,stretch**(-.37))
        for attr in ['location','scale','rotation_euler']: o.keyframe_insert(attr,frame=fr)
    wet=film('thread','#FDFAF8',1.335,(.967,.914,.798),.047)
    nt=wet.node_tree
    p=next(n for n in nt.nodes if n.type=='MIX_SHADER')
    lp=nt.nodes.new('ShaderNodeLightPath')
    gate=craft._math(nt,'SUBTRACT',1,lp.outputs['Is Shadow Ray'])
    nt.links.new(craft._math(nt,'MULTIPLY',gate,p.inputs[0].links[0].from_socket),p.inputs[0])
    v=[]; f=[]; d=[]
    U,V=163,13
    for i in range(U):
        z=60.25-32*i/(U-1)
        w=(.72+.16*sin(z*2)+.11*cos(z*4.3)+.045*sin(z*9))*(.86+.33*cos(z*1.25))
        w*=min(1,i*.4,(U-1-i)*.44)
        for j in range(V):
            u=2*j/(V-1)-1
            a=heading(z)+u*w/76
            p,n=wall(a,z)
            h=.000018+.000268*w*(1-u*u)**.72
            d.append((z,p+n*h))
            v.append(p-n*.000094)
            k=len(v)-1
            if i and j and not 47.8<z<48.49 and not 54.75<z<55.2:
                f.append((k-V-1,k-1,k,k-V))
    wake=mesh(col,'broken wake',v,f,wet)
    wake.shape_key_add(name='Dry')
    for i in range(1,len(DRIP)):
        before,high,_=DRIP[i-1]
        fr,lo,_=DRIP[i]
        key=wake.shape_key_add(from_mix=False,name='After %d'%fr)
        for k,(z,q) in enumerate(d):
            if lo<=z<(62 if i==1 else high): key.data[k].co=q
        for at,value in [(before-2,0),(fr+2,1)]:
            key.value=value
            key.keyframe_insert('value',frame=at)
    for z,side,r in [(59.8,.72,.31),(58.45,-.72,.42),(55.96,.68,.33),(52.7,-.57,.41),(48.17,.09,.31),
                     (45.6,-.81,.41),(41.79,.68,.36),(41.12,.73,.26),(37.81,-.7,.29)]:
        p,n=wall(heading(z)+side/76,z)
        drop=oval(col,'wake bead',p,(r,r*1.05,r*.68),water,n)
        frame=next(t for t,h,_ in DRIP if h<z)
        for at,size in [(frame-6,.001),(frame,.93),(frame+12,1)]:
            drop.scale=(size,)*3
            drop.keyframe_insert('scale',frame=at)



# The scoop and its shallow pool


def spoon(col,water):
    # Moulded in a continuous sheet with a flat underfoot. Cross sections of the
    # scoop, waist, and flared handle expressed as (station, radius, floor, lip).
    cream=glaze('ladle')
    glaze_age(cream,.68)
    ink=glaze('swept cobalt',s.INK,.207,.56,.46)
    faded=glaze('indigo wash','#4A74A2',.25,.49,.43)
    rub=glaze('sanded ledge','#DCCEB1',.41,.24,.13)
    head=Vector(base.SPOON_HEAD)
    axis=Euler((0,0,base.SPOON_HEADING)).to_matrix()
    end=(Vector(base.SPOON_TIP)-head)
    length=hypot(end.x,end.y)*1000
    start=length-base.SPOON_LENGTH*1000
    profile=[(start,0,15.6,15.6),(start+.6,4.8,14.8,15.55),(-30,9.5,12,15.5),
           (-26,14.3,7.4,15.57),(-21,17.6,4.35,15.75),(-14,20,2.86,15.9),
           (-6,21.25,2.51,16.24),(2,21.9,2.5,16.7),(10,21.3,2.67,17.2),
           (18,19.3,3.85,17.75),(25,16.45,6.8,18.5),(32,13,11.2,19.35),
           (39,9.7,15.8,20.7),(46,8.15,18.15,21.9),(58,7.7,20.6,24.2),
           (75,8.0,24.15,28.12),(90,8.73,27.75,32.1),(98,9.12,30.15,34.22),
           (103,8.32,32.21,35.02),(106.5,5.32,34.15,35.2),
           (length-.45,2.71,34.83,35.1),(length,0,end.z*1000,end.z*1000)]
    pr=[Vector(row) for row in profile]
    M,T=40,6
    rows=(len(pr)-1)*T
    def surf(i,v):
        k=min(len(pr)-2,int(i/T))
        x,w,z,r=interpolate(pr,k,i/T-k)
        # A shallow embossed gutter continues into the channel.
        return Vector((x,w*v,z+(r-z)*abs(v)**(2.5 if i<10*T else 2.5-.42*min(1,i/T-10))+.088*v*sin(x*.18)*min(w/6,1)))
    vv=[]; f=[]; ids=[]
    def idx(i,j): return 0 if i==0 else (rows-1)*(M+1)+1 if i==rows else (i-1)*(M+1)+j+1
    for i in range(rows+1):
        for j in range(1 if i==0 or i==rows else M+1):
            vv.append(surf(i,j*2/M-1))
        if not i: continue
        for j in range(M):
            f.append(tuple(dict.fromkeys((idx(i-1,j),idx(i,j),idx(i,j+1),idx(i-1,j+1)))))
            ids.append(0)
    # Smooth unit normals of the inner enamel.
    norm=[Vector() for v in vv]
    for q in f:
        n=(vv[q[1]]-vv[q[0]]).cross(vv[q[-1]]-vv[q[0]]).normalized()
        for k in q: norm[k]+=n
    norm=[n.normalized() for n in norm]
    K=len(vv)
    thick=[2.51+.61*max(0,min(1,(p.x-20)/32)) for p in vv]
    vv.extend([v-n*t for v,n,t in zip(vv,norm,thick)])
    f.extend([tuple(k+K for k in reversed(q)) for q in f])
    ids*=2
    rim=[idx(i,0) for i in range(rows)]+[idx(i,M) for i in range(rows,0,-1)]
    strips=[rim]
    for j in range(1,13):
        new=[]
        for b,k in enumerate(rim):
            side=(vv[rim[(b+1)%len(rim)]]-vv[rim[b-1]]).normalized().cross(norm[k]).normalized()
            a=pi*j/13
            new.append(len(vv))
            vv.append(vv[k]+.5*thick[k]*(side*sin(a)+norm[k]*(cos(a)-1)))
        strips.append(new)
    strips.append([k+K for k in rim])
    # Fair the little transitions into each pole of the rolled edge.
    for ring in strips:
        for pole in [0,rows]:
            for step in range(4):
                for delta in [-3,3,-2,2,-1,1,0]:
                    k=pole+delta
                    vv[ring[k]]=.48*vv[ring[k]]+.26*(vv[ring[k-1]]+vv[ring[k+1]])
    for j,(a,b) in enumerate(zip(strips,strips[1:])):
        for i,k in enumerate(rim):
            f.append((a[i-1],b[i-1],b[i],a[i]))
            x,y,z=vv[k]
            worn=(43<x<89 and y<0 or -25<x<-14 and y>0)
            patch=(57<x<65 or 83<x<85 or -24<x<-21)
            pigment=2 if patch and worn else 1
            ids.append(pigment if j in (2,3) else 3 if 4<=j<10 and worn else 0)
    # Rest the base in the wet timber, never below it by more than a hair.
    lift=-min(v.z for v in vv)-.014
    spoon=mesh(col,'porcelain spoon',[(v+Vector((0,0,lift)))*.001 for v in vv],f,cream,head)
    spoon.data.transform(axis.to_4x4())
    facet(spoon,ink,faded,rub,indices=ids)
    bpy.context.view_layer.update()
    tree=craft._world_tree(spoon)
    def sample(x,y):
        return tree.ray_cast(head+axis@Vector((x*.001,y*.001,.06)),(0,0,-1))[:2]
    # Fine brushwork echoes the leaf sprays of the larger piece.
    for q,(x,y,dx,dy,w,bend) in enumerate([
            (52,-2.5,43,4,.34,2.4),(58,-1,13,5.5,1.1,1.45),(62,-.5,15,-4.4,1.25,-1),
            (71,1.1,15,4.45,1.36,1.05),(76,1.5,15,-4,1.68,-1.2),(83,2.3,16,1,1.14,1.)]):
        v=[]; f=[]
        for i in range(64):
            t=i/63
            for j in range(7):
                r=(j/3-1)*(.025+w*sin(pi*t)**.76*(1.36-.9*t)*(.95+.052*cos(42*t+q)+.042*sin(71*t)))
                p,n=sample(x+t*dx-r*dy/dx,y+t*dy+bend*4*t*(1-t)+r)
                k=len(v); v.append(p+n*.000026)
                if i and j: f.append((k-8,k-1,k,k-7))
        mesh(col,'brushwork',v,f,ink if q%3!=2 else faded)
    pool=craft.liquid(P+'last rinse',spoon,head.z+.0064,water,center=head.xy,
                 segments=164,rings=37,rise=.00072,reach=.00182,collection=col)
    spoon_details(col,sample,ink,faded,water,pool)
    rng=random.Random(SPOON_SEED)
    for i,(x,y,r) in enumerate(SPOON_BEADS):
        p,n=sample(x,y)
        drop=oval(col,'rinse drop',p+n*r*.000031,(r,r*rng.uniform(.88,1.22),r*.87),water,n,rng.uniform(0,tau),20,10,.055,i)
        if i==6: spoon_drip(col,water,pool,drop,sample,axis)
    return spoon


def spoon_details(col,sample,ink,faded,water,pool):
    """A little submerged leaf bud and marks left by stacked utensils."""
    rng=random.Random(SPOON_SEED+9)
    patina=s._mat(P+'fired grain','#8D6943',.4,grain=672,depth=.000045,var=.32,coat=.38)
    cut=glaze('rubbed through','#BCAF9A',.41,.2,.24)
    # A separate branch has washed pale at the bottom of the scoop. The
    # broken stroke is seen through the tiny lens of rinse water left there.
    for i,(x,y,l,a,w,k) in enumerate([
            (-6.3,-1.9,14.7,.24,.163,1.35),(-4,-.63,6.35,-.56,.89,-.71),
            (-1.7,.32,7.13,.57,.83,.34),(2,1,6.32,-.29,.53,.63)]):
        v=[]; f=[]
        for j in range(48):
            t=j/47
            for h in range(6):
                d=(h/2.5-1)*(.019+w*sin(pi*t)**.68*(1.32-.88*t)*rng.uniform(.93,1.04))+k*4*t*(1-t)
                p,n=sample(x+t*l*cos(a)-d*sin(a),y+t*l*sin(a)+d*cos(a))
                b=len(v); v.append(p+n*.000017)
                if j and h: f.append((b-7,b-1,b,b-6))
        mesh(col,'underwater stroke',v,f,faded if i!=1 else ink)
    for x,y,r in [(6.9,3.95,.33),(8.37,4.18,.54),(9.25,3.01,.28),(-2.35,-2.88,.22)]:
        p,n=sample(x,y)
        oval(col,'bud',p+n*.000012,(r,r*.83,.016),faded,n,N=15,L=6,irregular=.08,phase=x)
    for x,y,r in [(45,6,.18),(55,5,.104),(-18,12,.26),(-21.7,9.6,.135),(73,-5,.16),
                  (98,1.6,.11),(17,-13,.175),(1,19,.24),(19.45,-8.2,.14)]:
        p,n=sample(x,y)
        oval(col,'iron speck',p,(r,r*.82,.032),patina,n,N=11,L=6,irregular=.21,phase=x)
    for x,y,l,dy in [(24,-6,6.4,-2.1),(23,-6.8,4.2,-1.6),(25,-7.9,5,-1.51),
            (-18,8,5.74,2.45),(-17,8.2,4.17,1.82),(66,4.6,13.1,.8),(72,5.1,11.1,.64)]:
        v=[]; f=[]
        for j in range(38):
            t=j/37
            for side in [-1,1]:
                w=.005+.066*sin(pi*t)**.6
                p,n=sample(x+t*l,y+t*dy+.22*sin(t*pi)+side*w)
                v.append(p+n*.000011)
            b=len(v)-1
            if j: f.append((b-3,b-1,b,b-2))
        mesh(col,'rub line',v,f,cut)
    tree=craft._world_tree(pool)
    axis=Euler((0,0,base.SPOON_HEADING)).to_matrix()
    for x,y,r in [(-12,9,.46),(-11,9.4,.25),(-10.37,9.27,.153),(17.7,-4,.32),(17.8,-3.4,.2)]:
        p,n=tree.ray_cast(Vector(base.SPOON_HEAD)+axis@Vector((.001*x,.001*y,.025)),(0,0,-1))[:2]
        if p: oval(col,'rinse bubble',p,(r,r,r*.77),water,n)



# The six skins and their fillings


def wrinkle(o,i,seed):
    """Squeeze the same skin and filling together, pleat radially, let the
    square sheet fan back out and roll off the filling. All dimensions in mm."""
    phase=seed*1.43
    sx,sy,sz,curl,fan,loft,droop=SHAPING[i]
    for ob in [o,*o.children]:
        verts=ob.data.vertices
        a=np.zeros(len(verts)*3,dtype=np.float32)
        verts.foreach_get('co',a)
        x,y,z=(a.reshape((-1,3)).T*1000)
        def smooth(t):
            t=np.clip(t,0,1)
            return t*t*(3-2*t)
        S,C=np.sin,np.cos
        t=smooth((x-7)/20)
        head=1-smooth((x-6)/7)
        # Pressed pockets of filling and uneven hydration of the thin skin.
        th=np.arctan2(z,y)
        lobe=.55*S(.38*x+.32*y+phase)+.44*S(.62*z-.23*y-.2*x)+.29*C(.6*x+.71*y+.83*z+phase)
        lobe+=.25*S(.77*x+1.23*y+1.17*z)*S(1.41*x-.94*z-.37*y)
        g=1+.071*head*lobe
        pleat=(S(th*7+.25*x+phase+.42*S(.56*x))+.41*S(th*11-.34*x+phase))
        press=head*(.38+.62*smooth((x+9)/12))*np.minimum(1,np.hypot(y,z)/7)
        g+=press*(.064*pleat-.078*np.exp(-3.8*(pleat+.53)**2))
        xx=x*sx*g+.45*head*S(phase+y*.55-z*.46)
        yy=y*sy*g
        zz=z*sz*g+.32*head*S(phase+x*.78-y*.33)
        # Loose fans dip at their far corners. Spine sags under its wet weight.
        u=np.maximum(x-9,0)
        bend=curl*u/18
        wave=S(.28*x+phase+.13*y)
        side=yy*(1+fan*t)
        xx+=18/curl*S(bend)-u-side*S(bend)*.57
        yy=side*(.47+.53*C(bend))+18/curl*(1-C(bend))
        zz+=t*(loft+3.6*wave+1.55*C(.55*y-.32*x+phase)+.17*y*S(phase)-droop*(u/21)**2)
        zz+=smooth((x-7)/14)*1.2*S(.96*y+.41*x+phase+.64*wave)
        xx+=t*(1.4*C(.33*x+.4*y)-.125*(zz-6))
        yy+=t*.73*C(.7*y-.54*x+.4*z)
        if i==1:
            # The free corner turns down under its own weight.
            hung=smooth((xx-25.)/20)
            zz-=hung*10.7
            yy+=hung*3.65
        coords=np.stack((xx,yy,zz),axis=1).astype(np.float32)
        verts.foreach_set('co',(coords*.001).ravel())
        ob.data.update()
    m=o.active_material
    p=craft.principled(m)
    nt=m.node_tree
    at=next(n for n in nt.nodes if n.type=='ATTRIBUTE').outputs['Fac']
    # Boiled starch speckles, little translucent windows of mince, fat marbling.
    def mottling(scale,contrast,offset):
        n=craft._noise(nt,scale,2.6,.11*seed+scale*.00014).outputs['Fac']
        return craft._math(nt,'MULTIPLY',contrast,craft._math(nt,'SUBTRACT',n,offset),clamp=True)
    # A wet sheet has amber thin patches and starchy white islands. Chopped
    # pork, chives and pale fat read through only where skin touches filling.
    def mul(a,b):return craft._math(nt,'MULTIPLY',a,b)
    def add(a,b):return craft._math(nt,'ADD',a,b)
    def mix(a,b,c):return craft._mix_color(nt,a,b,c)
    sesame=mottling(379,7.8,.434)
    patch=mottling(129,5.6,.417)
    vein=mottling(825,7,.49)
    under=mul(at,add(.42,mul(.37,patch)))
    p.inputs['Subsurface Scale'].default_value=.00084
    p.inputs['Subsurface Weight'].default_value=.68
    color=craft._source(nt,p.inputs['Base Color'])
    cream=mix(patch,(.59,.483,.219),(.991,.89,.595))
    color=mix((.66,.68,.75,.57,.72,.79)[i],color,cream)
    lean=mix(sesame,(.337,.178,.104),(.768,.497,.315))
    mince=mix(mottling(497,10,.557),lean,(.891,.668,.415))
    herbs=mottling(310,16,.648)
    marbled=mix(under,color,mix(herbs,mince,(.037,.089,.011)))
    starch=mul(.52,add(mul(vein,.28),mottling(258,8,.527)))
    nt.links.new(mix(starch,marbled,(.994,.918,.74)),p.inputs['Base Color'])
    nt.links.new(add(.067,mul(.128,sesame)),p.inputs['Coat Roughness'])
    nt.links.new(add(.53,mul(.45,patch)),p.inputs['Coat Weight'])
    p.inputs['Coat IOR'].default_value=1.43
    nt.links.new(add(.15,mul(.22,vein)),p.inputs['Roughness'])
    # Continuous film of broth across the wet side, broken by the little
    # crinkles in the starch. Looser corners transmit more than doubled folds.
    glaze=p.inputs['Coat Normal'].links[0].from_node
    glaze.inputs['Distance'].default_value=.00074
    # Stretch some of the surface texture in the direction of the pinch.
    uv=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    squeeze=nt.nodes.new('ShaderNodeVectorMath')
    squeeze.operation='MULTIPLY'
    nt.links.new(uv,squeeze.inputs[0])
    squeeze.inputs[1].default_value=(.4,1.58,1.23)
    cord=craft._noise(nt,421.,2.75,seed+10.6,squeeze.outputs[0]).outputs['Fac']
    h=craft._math(nt,'ADD',glaze.inputs['Height'].links[0].from_socket,craft._math(nt,'MULTIPLY',.39,cord))
    nt.links.new(h,glaze.inputs['Height'])
    base=p.inputs['Normal'].links[0].from_node
    base.inputs['Distance'].default_value=.00121
    nt.links.new(h,base.inputs['Height'])
    thin=mottling(113,6.5,.4)
    trans=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',.312,craft._math(nt,'MULTIPLY',.161,at)),
                      craft._math(nt,'ADD',.33,craft._math(nt,'MULTIPLY',.67,thin)))
    ghost=nt.nodes.new('ShaderNodeBsdfTransparent')
    ghost.inputs['Color'].default_value=(.977,.923,.746,1)
    out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    veil=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(trans,veil.inputs[0])
    nt.links.new(out.inputs['Surface'].links[0].from_socket,veil.inputs[1])
    nt.links.new(ghost.outputs[0],veil.inputs[2])
    # Unpinched parts scatter through less wet starch. Keep the amber pork
    # distinct from the return flap which curls above it.
    nt.links.new(add(.25,mul(.045,at)),p.inputs['Transmission Weight'])
    # Outer discontinuous water film on top of hydrated starch.
    gloss=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    sheen=nt.nodes.new('ShaderNodeBump')
    sheen.inputs['Strength'].default_value=.82
    sheen.inputs['Distance'].default_value=.00049
    nt.links.new(h,sheen.inputs['Height'])
    nt.links.new(sheen.outputs[0],gloss.inputs['Normal'])
    nt.links.new(add(.039,mul(.085,patch)),gloss.inputs['Roughness'])
    nt.links.new(add(.023,mul(.119,sesame)),gloss.inputs['Color'])
    wet=nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(veil.outputs[0],wet.inputs[0])
    nt.links.new(gloss.outputs[0],wet.inputs[1])
    nt.links.new(wet.outputs[0],out.inputs['Surface'])


def steep(o,i):
    """Small puckers left by boiling, running out across both sides of the pinch.
    Apply before solidification so the thickness is preserved at the crests."""
    verts=o.data.vertices
    a=np.empty(len(verts)*3,dtype=np.float32)
    verts.foreach_get('co',a)
    x,y,z=(a.reshape((-1,3)).T*1000)
    S,C=np.sin,np.cos
    wake=.5+.5*S(.43*x+.38*y+i)
    flap=np.clip((np.hypot(x,z)-9)/6,0,1)
    fold=(.24+.41*flap)*(.65+.48*wake)
    crease=.6*S(.98*x+.39*z+.73*y+.79*C(.53*x+i))+.38*C(1.49*z-.59*y+.49*x+i)
    xx=x+fold*(.79*C(1.13*y-.68*z+i)+.41*crease)
    yy=y+fold*(.84*crease+.45*S(1.79*z+.49*x+y+i))
    zz=z+fold*(.76*S(1.21*y+.66*x+i+.62*S(.78*x-.49*z))+.6*crease)
    # The wet film clings everywhere except some steep wrinkles pulled back
    # from the pinch. Meat stays stationary under the loose channels.
    under=o.data.attributes['under'].data
    cling=np.empty(len(under),np.float32)
    under.foreach_get('value',cling)
    angle=np.arctan2(y,z)
    phase=angle*5.7+.2*x+1.37*i+.63*S(x*.39+i)+.24*S(y*.97+z*.54)
    arch=np.exp(-3.3*(S(phase)-.84)**2)*np.clip((z+1)*.26,0,1)
    pull=arch*cling*(.59+.35*S(x*.31+angle*2+i)+.12*C(phase*2.15))
    radial=np.sqrt(x*x+y*y+z*z)+1.e-4
    amplitude=(1.08,1.96,1.45,.94,1.74,2.22)[i]
    xx+=pull*x/radial*amplitude
    yy+=pull*y/radial*amplitude
    zz+=pull*z/radial*amplitude
    under.foreach_set('value',np.clip(cling*(.91-.87*pull),0,1))
    # Curls along the unsupported cut margin. Ease in over three mesh rows.
    weight=np.zeros(len(verts),np.float32)
    weight[1:1+128*46]=np.repeat(np.clip((np.arange(46)-42.)/3.,0,1)**1.5,128)
    if i in FLAPS:
        k,l=FLAPS[i][:2]
        width=l-k+1
        weight[1+128*46:]=np.maximum(np.repeat(np.clip((np.arange(42)-34.)/7.,0,1)**1.5,width),
                                  np.tile(np.clip((np.abs(np.linspace(-1,1,width))-.72)/.28,0,1)**1.4,42))
        for j in range(3):
            weight[1+128*(45-j)+k:1+128*(45-j)+l+1]=0
    xx+=weight*(.64*S(.82*y+.93*z)+.65*C(.77*x-.57*y))
    yy+=weight*(.58*S(.71*z-.65*x+i)+.34*C(.99*y-.42*z))
    zz+=weight*(1.09*S(.99*y+.49*z+.41*x+i)+.38*C(1.44*x-.41*y))
    if i==5:
        top=np.clip((z-12)/10,0,1)**1.5
        xx-=top*(1.3+1.54*S(.48*y))
        yy+=top*(1.9+.12*x)
        zz-=top*(.45+1.76*C(.7*y+.36*x+i))
    if i==0:
        zz+=flap*(1.06*S(.8*y-.21*x)+.52*C(1.2*y+.64*x))
    verts.foreach_set('co',(np.stack((xx,yy,zz),axis=1)*.001).ravel())
    o.data.update()
    # Vary cooked thickness after smoothing the hand folds.
    o.modifiers[1].thickness=(.00058,.00066,.00052,.00061,.00071,.00055)[i]


def returning_flap(o,i):
    # Continue the upper edge of the same sheet over the heart. Start at the
    # 128-vertex open loop of craft.wonton, before its subdivision/solidify.
    if i not in FLAPS:return
    start,end,offset,width,reach,arch,skew=FLAPS[i]
    me=o.data
    boundary=len(me.vertices)-128
    v=[p.co.copy() for p in me.vertices]
    f=[tuple(q.vertices) for q in me.polygons]
    exposed=[p.value for p in me.attributes['under'].data]
    N=42
    row=list(range(boundary+start,boundary+end+1))
    roots=[v[k]*1000 for k in row]
    span=end-start
    for j in range(1,N+1):
        t=j/N
        new=[]
        for k,p in enumerate(roots):
            u=2*k/span-1
            a=i*3.7
            phase=6.1*u+a+.65*sin(5*t+a)+t*2
            shoulder=.72+.28*cos(pi*u*.75)
            glide=.5-.5*cos(t*pi)
            turn=sin(pi*t)**1.41
            # The corner sweeps back diagonally, the edge curls under.
            x=p.x*(1-glide)+(reach+skew*u+4.1*u*u+1.31*sin(4*u+a))*glide+2*sin(t*tau)
            y=p.y*(1-t)+t*(offset-width*u)+turn*(1.8*cos(phase*.49)+.91*sin(phase*1.5))
            crest=1.72*sin(phase)+.65*cos(2.43*phase+1.2*t)+.39*sin(3.2*phase)
            z1=11.4-((y*.86)**2+x**2)*.033
            z2=p.z+arch*shoulder+1.4*crest
            z=p.z*(1-glide)+z1*glide+turn*(z2-(p.z+z1)*.5)+t*(crest*.85-1.3*u*u)
            z+=1.3*sin(t*2.31*pi+a)*glide+.37*cos(15*t+u*3)*sin(pi*t)
            if x<12:
                z=max(z,12.4-(x*x+y*y*.81)*.049+.42*crest)
            # Fine diagonal gathering and an irregular cut along the trailing edge.
            scallop=.32*sin(17*u-9*t+a)+.18*sin(32*u+7*t)+.27*cos(11*u+13*t-.36*a)
            z+=t*scallop+.26*sin(x*1.7+y*.8)*sin(.83*x-y)*turn
            dx=.49*cos(17*t+u*6+phase)*turn+.51*sin(9*u+a)*t
            y+=.31*sin(t*21+u*5)+.28*sin(11.42*u+1.7*a)*t
            x+=dx+.92*sin(11*u+a)*t**4
            if i==1:
                x+=turn*1.32*cos(u*11.+t*4.8)
                z-=turn*(1.7+2.1*sin(4*u+t)+1.12*sin(11*u-3.48*t))
                y+=1.61*turn*cos(3*u+a+2*t)
            if i==0:
                z+=turn*(1.61*sin(u*9+3.1*t)+.6*cos(u*13-5*t))
                y+=turn*(1.15*cos(u*9+3.1*t))
                x-=turn*1.03*sin(u*9-6*t)
            if i==2:
                lip=max(0,min(1,(-y-8.)/5.))
                z-=3.38*lip**1.65*t
                x+=1.41*lip*t
            if i==5:
                # The cook pinched this side twice. One side hangs from
                # the neck and the top doubles back in a narrow tuck.
                seam=exp(-((u+.25+.12*sin(t*9))/.147)**2)
                x+=turn*(1.93*sin(u*4+7*t)-2.42*seam)
                y+=turn*(.96*sin(u*7+3*t)-1.92*seam)
                z+=turn*(1.27*cos(u*8+3*t)+1.85*seam)
                z+=1.13*sin(8*t+6*u)*turn
            new.append(len(v))
            v.append(Vector((x,y,z))*.001)
            exposed.append(.15*glide)
            if k: f.append((row[k-1],row[k],new[k],new[k-1]))
        row=new
    me.clear_geometry()
    me.from_pydata(v,[],f)
    me.update()
    att=me.attributes.get('under') or me.attributes.new('under','FLOAT','POINT')
    att.data.foreach_set('value',exposed)
    me.polygons.foreach_set('use_smooth',[True]*len(f))


def current_mode(i,x,y,mode):
    t=max(0,min(1,(x-8)/17))**1.65
    a=.13*y+.11*x+i+mode*pi/2
    return Vector((-.00102*sin(a+.22),.00159*cos(a+.6),.00182*sin(a)))*t


def current_weight(i,fr,mode):
    return .84*sin(fr*(.102-.005*i)+1.3*i+mode*pi/2)*(.85+.15*sin(fr*.045))


def undulate(o,i):
    o.shape_key_add(name='Rest')
    for mode in range(2):
        k=o.shape_key_add(from_mix=False,name='Soft current %d'%mode)
        k.slider_min=-1
        for v in k.data:
            x,y,z=v.co*1000
            v.co+=current_mode(i,x,y,mode)
        for fr in range(-17,149,9):
            k.value=current_weight(i,fr,mode)
            k.keyframe_insert('value',frame=fr)


def wontons(col,vessel):
    folds=[]
    for i,(x,y,d,p,r,a,seed) in enumerate(FOLDS):
        o=s.wonton(point(x,y,-d),(r,p,a),P+'fold%d_'%i,seed=seed,collection=col)
        wrinkle(o,i,seed)
        returning_flap(o,i)
        steep(o,i)
        folds.append(o)
    craft.tuck(folds,vessel)
    for i in CURRENT_FOLDS: undulate(folds[i],i)
    return folds


def blisters(col,surface,folds,water):
    # Patches of tiny steam pockets trapped in the boiled sheet. Cast towards
    # each skin, keeping the details tangent to the wet side of that fold.
    rng=random.Random(BLISTER_SEED)
    air=s._mat(P+'blistered wheat','#F4DFA9',.22,grain=870,depth=.000097,coat=.5,var=.24)
    p=craft.principled(air)
    p.inputs['Subsurface Weight'].default_value=.61
    p.inputs['Subsurface Scale'].default_value=.00058
    p.inputs['IOR'].default_value=1.38
    p.inputs['Transmission Weight'].default_value=.47
    p.inputs['Coat Roughness'].default_value=.088
    craft._shadow_through(air.node_tree,p,(1,.928,.81),.75)
    ray=Vector((-.075,.82,-.56)).normalized()
    used=[]
    for i,x,y,z,spread,count in BLISTERS:
        tree=surface.folds[i]
        fold=folds[i]
        inv=fold.matrix_world.inverted()
        for k in range(count):
            r=rng.uniform(.67,1.15) if k==0 else rng.uniform(.19,.588)
            for attempt in range(48):
                pin=point(rng.gauss(x,spread*.64),y,rng.gauss(z,spread*.48))
                q,n=tree.ray_cast(pin-ray*.052,ray)[:2]
                if q is None or q.z<Z+.00152 or n.dot(ray)>-.24: continue
                if any((q-other).length<.00095*(size+r) for other,size in used): continue
                break
            else: continue
            used.append((q,r))
            drop=k in (0,2,3) or rng.random()<.37
            shape=rng.uniform(.71,1.22)
            ob=oval(col,'caught stock' if drop else 'steam blister',q-n*r*.000072,
                    (r,r*shape,r*(.73 if drop else .54)),water if drop else air,n,
                    rng.uniform(0,tau),18,9,.061 if drop else .135,k,.089)
            if i in CURRENT_FOLDS:
                x0,y0,z0=(inv@q)*1000
                modes=[fold.matrix_world.to_3x3()@current_mode(i,x0,y0,j) for j in range(2)]
                if modes[0].length<.000022: continue
                anchor=ob.location.copy()
                for d,key in zip(modes,fold.data.shape_keys.key_blocks[1:]): anchor-=d*key.value
                for fr in range(-17,149,9):
                    ob.location=anchor+modes[0]*current_weight(i,fr,0)+modes[1]*current_weight(i,fr,1)
                    ob.keyframe_insert('location',frame=fr)



# Gold stock and fat


def stock(col,vessel,folds):
    # Dense at the pinning line under the blue band. The meniscus also lifts
    # around the onion walls where their cut ends sit in the stock.
    m=s.stock(P+'pass_')
    gold=craft.liquid(P+'gold',vessel,Z,m,touching=folds,segments=SEGMENTS,rings=RINGS,rise=.00112,reach=.00243,collection=col)
    me=gold.data
    size=3*len(me.vertices)
    raw=np.empty(size,dtype=np.float32)
    me.vertices.foreach_get('co',raw)
    n=1+RINGS*SEGMENTS
    a=raw.reshape((-1,3))[:n]
    x,y,z=a.T
    for i,(cx,cy,r,b,h,turn,shade,yaw,tilt) in enumerate(SCALLIONS):
        if i in PERCHED: continue
        dx=x*1000-cx; dy=y*1000-cy
        u=dx*cos(yaw)+dy*sin(yaw)
        v=(-dx*sin(yaw)+dy*cos(yaw))/b
        d=np.abs(np.hypot(u,v)-r+.41)
        contact=np.exp(-(d/(1.8 if i==0 else 1.21))**1.52)
        if turn<1: contact*=np.clip((turn*tau-np.mod(np.arctan2(v,u),tau))*2.,0,1)
        z+=.00046*contact*(1.-z*724)
    me.vertices.foreach_set('co',raw)
    me.update()
    gold.shape_key_add(name='Surface')
    # Broad coherent capillary ripples travelling out from the rocking cut.
    # Two channels in quadrature avoid mechanical back-and-forth scale.
    xx=x*1000; yy=y*1000
    rho=np.hypot(xx-18,yy+12)
    fade=np.clip(1-z*935,0,1)
    for mode in range(2):
        key=gold.shape_key_add(name='Capillary wave %d'%mode,from_mix=False)
        key.slider_min=-1.
        warped=raw.copy()
        wave=warped.reshape((-1,3))[:n]
        a1=mode*pi/2
        wave[:,2]+=.000083*fade*(np.sin(.69*rho+a1+.2*np.sin(.28*xx))*np.exp(-rho*.019)+
                              .49*np.sin(xx*.245+yy*.27+a1))
        key.data.foreach_set('co',warped)
        for frame in range(-21,144,6):
            key.value=.72*sin(frame*.19+a1+.4*sin(.05*frame))*(.74+.22*cos(frame*.076))
            key.keyframe_insert('value',frame=frame)
    # Fine mobile ripples catch the oblique hatch reflections between oil eyes.
    nt=m.node_tree
    p=craft.principled(m)
    n=craft._noise(nt,133.,2.8,2.8,dims='4D')
    craft.drift(n.inputs['W'],'default_value',None,.017)
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.45
    bump.inputs['Distance'].default_value=.00017
    nt.links.new(n.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    return gold


def oil_lens(col,mats,i,r,thickness,phase):
    N=46 if r>=1.1 else 22
    profile=[(.23,.98),(.54,.80),(.83,.54),(.928,.41),(.957,.41),(.99,.21),(1.027,-.6),(1.056,-1.55)]
    v=[(0,0,.001*thickness)]; f=[]; ids=[]
    for j,(a,h) in enumerate(profile):
        for k in range(N):
            t=tau*k/N
            radius=.001*a*r*(1+.024*sin(4*t+phase)+.031*cos(3*t-2*phase)+.009*sin(9*t+phase))
            v.append((radius*cos(t),radius*sin(t),(h+.05*sin(3*t+phase))*.001*thickness))
            n=1+j*N+k
            b=1+j*N+(k+1)%N
            f.append((n-N,n,b,b-N) if j else (0,n,b))
            ids.append(int(j>=4))
    o=mesh(col,'oil %02d'%i,v,f,mats[0])
    facet(o,mats[1],indices=ids)
    return o


def oil(col,surface):
    mats=[film('chicken fat','#FFEABE',1.475,(.994,.847,.523)),film('golden lip','#FFF8CA',1.47,(.815,.46,.13))]
    rng=random.Random(OIL_SEED)
    lenses=[]
    for x,y,a,b,t,d in OIL_PAIRS:
        for sign,r in [(-1,a),(1,b)]:
            dist=sign*(r-.26)
            lenses.append((x+dist*cos(t),y+dist*sin(t),r,d*.5*sign*cos(t),d*.5*sign*sin(t)))
            surface.taken.append((x+dist*cos(t),y+dist*sin(t),r+.6))
    for i in range(len(lenses),OIL_EYES):
        r=rng.uniform(.46,1.93) if i<35 else rng.uniform(.17,.72)
        for attempt in range(400):
            if i>=35 and attempt<40:
                x,y,d,dx,dy=rng.choice(lenses[:22])
                t=rng.random()*tau; gap=d+r+rng.uniform(.2,2.8)
                x+=gap*cos(t); y+=gap*sin(t)
                dx+=.6*sin(t); dy+=.6*cos(t)
            else:
                x,y=rng.uniform(-66,66),rng.uniform(-35,56)
                dx,dy=rng.uniform(-4.5,1.1),rng.uniform(-1.9,1.7)
            if surface.fits(x,y,r+.35) and surface.fits(x+dx,y+dy,r):
                lenses.append((x,y,r,dx,dy))
                surface.taken.append((x,y,r))
                break
    # Fine satellites stranded by the separating fat at the two shoulders.
    drift=random.Random(192)
    for sx,sy in [(-61,17),(42,42),(-31,46),(30,-30),(-19,-28)]:
        for k in range(9):
            r=drift.uniform(.43,1.06)
            for _ in range(42):
                x=sx+drift.gauss(0,3.36)
                y=sy+drift.gauss(0,2.23)
                if not surface.fits(x,y,r+.21):continue
                lenses.append((x,y,r,-1.43+.4*sin(k),.69*cos(k)))
                surface.taken.append((x,y,r))
                break
    for i,(x,y,r,dx,dy) in enumerate(lenses):
        phase=rng.uniform(-2.5,2.5)
        o=oil_lens(col,mats,i,r,min(.391,.209*r+.039),phase)
        for fr in range(-12,141,12):
            t=fr/120
            if i<8:
                u=min(1,max(0,(fr-5-5*(i//2))/103))
                t=.24*t+.76*u*u*(3-2*u)
            ang=fr*.049+phase
            xx=x+t*dx+.37*sin(ang*.82)
            yy=y+t*dy+.31*cos(ang*.72)
            p,n=surface.top(xx,yy,False)
            o.location=p
            o.rotation_euler=(Vector((0,0,1)).rotation_difference(n)@Euler((0,0,phase+.29*sin(ang))).to_quaternion()).to_euler()
            stretch=1+.037*cos(ang)+(.114*(1-t)**2 if i<8 else 0)
            o.scale=(stretch,1/stretch,.97+.1*sin(ang))
            for path in ['location','rotation_euler','scale']: o.keyframe_insert(path,frame=fr)


def foam(col,surface):
    """Packed bubbles stuck on the high side of the meniscus. A thin clear cap
    and an annulus where the surface curls back out into the stock."""
    cap=film('stock foam','#FFFFF3',1.62,(.973,.934,.888),.064)
    seam=film('bubble foot','#FFE4A2',1.38,(.803,.655,.36),.093)
    rng=random.Random(49113)
    def dome(x,y,r,i):
        p,n=surface.top(x,y,False)
        N=20 if r>.64 else 12
        h=rng.uniform(.66,.96)
        prof=[(.42,.924),(.72,.70),(.89,.48),(.99,.21),(1,.11),(1.045,.063),(1.10,-.12)]
        v=[(0,0,.001*r*h)];f=[];ids=[]
        for j,(width,z) in enumerate(prof):
            for k in range(N):
                a=tau*k/N
                rr=r*.001*width*(1+.035*cos(3*a+i)+.012*cos(5*a))
                v.append((rr*cos(a),rr*sin(a),.001*r*h*z))
                m=1+j*N+k
                b=1+j*N+(k+1)%N
                f.append((m-N,m,b,b-N) if j else (0,m,b))
                ids.append(int(j>=5))
        o=mesh(col,'froth',v,f,cap,p)
        facet(o,seam,indices=ids)
        o.rotation_euler=Vector((0,0,1)).rotation_difference(n).to_euler()
        if i%9==2 and r>.35:
            when=rng.randrange(21,109)
            for fr,size in [(1,1),(when-3,1.03),(when,1.12),(when+1,.001),(134,.001)]:
                o.scale=(size,size,size)
                o.keyframe_insert('scale',frame=fr)
    # As the ladle came away it left broken chains. A few packs also
    # catch in the folds out in the middle of the bowl.
    packed=[]
    for a,span,count in [(1.13,.16,29),(1.28,.04,6),(1.92,.15,17),(.44,.09,12),(2.6,.08,13),(1.47,.035,4)]:
        for k in range(count):
            r=rng.uniform(.54,1.19) if k<count*.25 else rng.uniform(.206,.61)
            for tries in range(46):
                t=rng.gauss(a,.42*span)
                radius=72.83-r-abs(rng.gauss(0,.44+tries*.061))
                x=radius*cos(t); y=radius*sin(t)
                if any(hypot(x-u,y-v)<(w+r)*.997 for u,v,w in packed):continue
                if surface.top(x,y)[0].z>Z+.00134:continue
                packed.append((x,y,r))
                break
    for x,y,count in [(21,-19,10),(42,-16.5,9),(-23,-24.2,10),(-10,1,6),(-35,32,7),(31.5,12,11),(10,-35.6,12)]:
        start=len(packed)
        for k in range(count):
            r=rng.uniform(.58,1.03) if k==0 else rng.uniform(.214,.596)
            for tries in range(32):
                if len(packed)>start:
                    u,v,w=rng.choice(packed[start:])
                    t=rng.uniform(0,tau)
                    a=u+(w+r)*cos(t); b=v+(w+r)*sin(t)
                else:a=x+rng.gauss(0,1.32); b=y+rng.gauss(0,1.27)
                if any(hypot(a-u,b-v)<(w+r)*.978 for u,v,w in packed[start:]):continue
                if surface.top(a,b)[0].z>Z+.00096:continue
                packed.append((a,b,r))
                break
    for i,(x,y,r) in enumerate(packed):
        dome(x,y,r,i)


def bubbles(col,surface,water):
    rng=random.Random(BUBBLE_SEED)
    for j,(x,y,num) in enumerate(BUBBLES):
        for k in range(num):
            r=rng.uniform(.55,.94) if k==0 else rng.uniform(.19,.47)
            for _ in range(240):
                a=rng.uniform(0,tau)
                l=rng.uniform(0,2.6+k*.62)
                xx,yy=x+l*cos(a),y+l*sin(a)
                if surface.fits(xx,yy,r): break
            p,n=surface.top(xx,yy,False)
            surface.taken.append((xx,yy,r))
            o=oval(col,'pin bubble',p-n*.000065,(r,r*.982,r*.91),water,n,0,16,9,.023,k)
            if k==0 or rng.random()<.26:
                # Some shrink to nothing, disappearing one at a time.
                when=rng.randrange(14,113)
                for frame,size in [(-11,1),(when-9,.92),(when-1,1.1),(when+1,.004),(144,.004)]:
                    o.scale=(size,size,size)
                    o.keyframe_insert('scale',frame=frame)



# Cut greens and seasoning


def onion_materials():
    def fresh(name,hue):
        m=s._mat(P+name,hue,.27,grain=634,depth=.000064,stretch=(1,1,.1),coat=.52,var=.32)
        p=craft.principled(m)
        p.inputs['Subsurface Weight'].default_value=.48
        p.inputs['Subsurface Scale'].default_value=.00064
        p.inputs['Transmission Weight'].default_value=.146
        p.inputs['Coat Weight'].default_value=.68
        p.inputs['Coat Roughness'].default_value=.10
        craft._shadow_through(m.node_tree,p,(.78,.88,.38),.19)
        p.inputs['Coat IOR'].default_value=1.35
        return m
    return [fresh('sprout%02d'%i,h) for i,h in enumerate(
            ('#367722','#68A52F',s.SHOOT,'#C5E56A','#E7EFA8','#F3F3C0','#205224','#47862C'))]


def ring(col,mats,r,b,h,turn,shade,phase,inner=False):
    # A knife leaves a sloping face, paler pith and thin, darker outer cuticle.
    # Rolling the narrow bevel into the section avoids subdividing torn ends.
    wall=min(1.28,r*.31)*(.70 if inner else .97)
    profile=[(.04,-.84,0),(0,-.58,0),(0,.66,0),(.058,.926,1),(.15,.99,2),
        (.39,1,2),(.48,.96,3),(.56,1,2),(.84,1,3),(.956,.89,2),(1,.7,1),
        (1,-.72,1),(.93,-.95,2),(.73,-1,2),(.16,-1,1)]
    n=72 if not inner else 46
    v=[]; f=[]; ids=[]
    closed=turn==1
    l=len(profile)
    for i in range(n if closed else n+1):
        a=i/n*turn*tau
        taper=1 if closed else .46+.54*min(1,i/4,(n-i)/3)
        crinkle=.046*cos(3*a+phase)+.024*sin(5*a+phase)+.011*sin(9*a-.4*phase)
        width=wall*(1+.14*sin(2*a+phase)+.08*cos(7*a))*taper
        for j,(t,z,k) in enumerate(profile):
            rad=r*(1+crinkle)-t*width
            dx=.31*sin(2*a+.37*phase)+.15*cos(5*a-phase)
            dz=.124*cos(3*a-.5*phase)+.067*sin(4*a+1)+.028*cos(13*a+phase)
            if not closed: dz+=.48*exp(-i*.24)-.45*exp((i-n)*.34)
            x=rad*cos(a)+.139*z+dx
            y=rad*sin(a)*b+.029*cos(17*a)*z
            v.append((x*.001,y*.001,(z*h*.5*taper*(1+.09*sin(a+phase))+dz)*.001))
            if i or closed:
                k1=i*l+j; k2=i*l+(j+1)%l
                back=(i-1)%n*l
                f.append((back+j,k1,k2,back+(j+1)%l)); ids.append(k)
    if not closed:
        f.extend((tuple(range(l)),tuple(range(n*l,(n+1)*l))[::-1]))
        ids.extend((3,3))
    selection=[mats[i] for i in ((6,0,1,2),(0,1,2,3),(1,2,3,4),(2,3,4,5))[shade]]
    o=mesh(col,'cut onion' if not inner else 'onion heart',v,f,selection[0])
    facet(o,*selection[1:],indices=ids)
    return o


def perch(o,surface,x,y,r,h,b,yaw):
    # Fit the flexible ring to the tangent plane of a folded wrapper, then
    # transfer remaining height variations only partway to its two cut faces.
    points=[]; heights=[]
    for j in range(32):
        a=j*tau/32
        dx=(r-.45)*cos(a); dy=(r-.45)*b*sin(a)
        u=dx*cos(yaw)-dy*sin(yaw); w=dx*sin(yaw)+dy*cos(yaw)
        points.append((u,w,1))
        heights.append((surface.top(x+u,y+w)[0].z-Z)*1000)
    gx,gy,height=np.linalg.lstsq(points,heights,rcond=None)[0]
    normal=Vector((-gx,-gy,1)).normalized()
    rotation=Vector((0,0,1)).rotation_difference(normal)@Euler((0,0,yaw)).to_quaternion()
    o.rotation_euler=rotation.to_euler()
    o.location=point(x,y,height+.357*h)
    for part in [o,*o.children]:
        for p in part.data.vertices:
            # Work on a copy so the projection retains the cut thickness.
            a=part.rotation_euler.to_matrix()@p.co+part.location if part!=o else p.co.copy()
            a.z=0
            dx,dy,dz=(rotation@a)*1000
            gap=surface.top(x+dx,y+dy)[0].z-Z-.001*(height+dz)
            p.co.z+=.79*max(-.0016,min(.0016,gap))
        part.data.update()


def cut_details(col,o,i,mats,water):
    # Small drops held by the stippled cut. The torn membranes stay attached
    # to their onions as they turn. Columns follow ring()'s cross section.
    rng=random.Random(CUT_SEED+i)
    verts=o.data.vertices
    for j in range(CUT_BEADS[i]):
        k=rng.randrange(1,71)
        p=verts[k*15+rng.randrange(4,8)].co
        r=rng.uniform(.158,.386)
        b=oval(col,'onion dew',p,(r,.92*r,.79*r),water,N=16,L=9,irregular=.047,phase=i+j)
        b.parent=o
    if i not in (0,1,4,7,9):return
    v=[]; f=[]
    # A strip still held by one end. It thins and twists away from the cut.
    start=21 if i==0 else 68
    for j in range(23):
        t=j/22
        k=min(start+j,72)
        a=verts[k*15+3].co
        if k==72 and start>60:
            a=a+(a-verts[71*15+3].co)*(.46*(j-4))
        radial=Vector((a.x,a.y,0)).normalized()
        reach=(.63*sin(2.8*t)+.12*t) if not i else (.34*t+.31*sin(4*t))
        loft=.42*sin(pi*t)+(.18 if not i else -.28)*t
        for side in (-1,0,1):
            q=a+radial*(.001*reach)
            q.z+=.001*loft
            w=(.22-.19*t)*side
            q+=radial*(.001*w*sin(t*4))
            q.z+=.001*w*cos(4*t)
            b=len(v)
            v.append(q)
            if j and side>-1:f.append((b-4,b-1,b,b-3))
    edge=mesh(col,'torn membrane',v,f,mats[2 if i==0 else 1])
    edge.parent=o
    mod=edge.modifiers.new(P+'onion fibre','SOLIDIFY')
    mod.thickness=.000093


def scallions(col,surface,mats,water):
    for i,(x,y,r,b,h,turn,shade,yaw,tilt) in enumerate(SCALLIONS):
        o=ring(col,mats,r,b,h,turn,shade,i+.4)
        if i in (0,3,6):
            small=ring(col,mats,r*.65,b+.023,h*.93,.85,min(3,shade+1),i+.55,True)
            small.parent=o
            small.rotation_euler.z=.32
            small.location=(.00024,0,.00018)
        p,n=surface.top(x,y)
        o.location=p+Vector((0,0,h*.00022))
        o.rotation_euler=(tilt,.14*sin(i*3.46),yaw)
        surface.taken.append((x,y,r))
        if i in PERCHED:
            perch(o,surface,x,y,r,h,b,yaw)
        cut_details(col,o,i,mats,water)
        if i in PERCHED: continue
        if i==0:
            o.name=P+'rocking scallion'
            for fr,dx,dy,roll,pitch,heading in ROCK:
                p,n=surface.top(x+dx,y+dy,False)
                o.location=p+Vector((0,0,.00036+.00089*hypot(roll,pitch)))
                o.rotation_euler=(roll,pitch,heading)
                o.keyframe_insert('location',frame=fr)
                o.keyframe_insert('rotation_euler',frame=fr)
            continue
        for frame in range(-18,146,8):
            a=frame*.10+i*1.828
            beat=sin(a+.46*sin(a*.52))+.23*cos(1.67*a)
            o.location=p+Vector((.00043*sin(a*.41),.00037*cos(a*.27),h*.000074+.00014*beat))
            o.rotation_euler=(tilt+.13*beat,.14*sin(i*3.46)+.08*cos(a),yaw+.12*sin(.43*a))
            o.keyframe_insert('location',frame=frame)
            o.keyframe_insert('rotation_euler',frame=frame)


def blade(col,mats,index,length,width):
    v=[]; f=[]; ids=[]
    for i in range(29):
        t=i/28
        for j in range(9):
            y=j/4-1
            h=.29*y*y+.22*exp(-y*y*34)+.48*sin(t*5+index)+.27*y*cos(t*6+2)
            k=len(v)
            v.append(((t-.5)*length*.001,(y*width*(.21+.79*sin(pi*t)**.7)+.98*sin(4*t+index))*.001,h*.001))
            if i and j:
                f.append((k-10,k-1,k,k-9))
                ids.append(int(j in (4,5)))
    o=mesh(col,'shoot',v,f,mats[6 if index%2 else 0])
    facet(o,mats[1],indices=ids)
    mod=o.modifiers.new(P+'skin','SOLIDIFY')
    mod.thickness=.000143
    return o


def slivers(col,surface,mats):
    for i,(x,y,l,w,theta) in enumerate(SLIVERS):
        o=blade(col,mats,i,l,w)
        p,n=surface.top(x,y)
        on_dough=p.z>Z+.001
        normal=n if on_dough else Vector((0,0,1))
        o.location=p+normal*.000092
        o.rotation_euler=(normal.to_track_quat('Z','Y')@Euler((0,0,theta)).to_quaternion()).to_euler()
        surface.taken.append((x,y,w*1.75))
        if not on_dough:
            for frame in range(-19,146,12):
                t=frame*.055+2*i
                o.location=p+Vector((.00068*sin(t),.00041*cos(t),.000064+.00009*sin(1.5*t)))
                o.rotation_euler.z=theta+.23*sin(t*.76)
                o.keyframe_insert('location',frame=frame)
                o.keyframe_insert('rotation_euler',frame=frame)


def fragments(col,surface,mats):
    # Small shrimp flakes, torn greens and rendered fat. Little islands
    # pinned in the meniscus, cut pieces on the water turning with the oil.
    rng=random.Random(5623)
    small=[]
    for i,hue in enumerate(('#B3471D','#E98242','#E3BC81','#84260D','#213F19','#213316','#436D20')):
        m=s._mat(P+'seasoning %d'%i,hue,.32,grain=716,depth=.000172,coat=.41,var=.42)
        p=craft.principled(m)
        p.inputs['Subsurface Weight'].default_value=.39
        p.inputs['Subsurface Scale'].default_value=.00042
        small.append(m)
    for l,(x,y,count) in enumerate([(-21,7,6),(31,-21,6),(5,44,5),(-53,-6,5),
                    (-26,-31,4),(48,33,5),(22,-10,5),(-6,3,5),(-54,29,3),(51,-17,4)]):
        for j in range(count):
            for _ in range(32):
                u=x+rng.gauss(0,3.47); v=y+rng.gauss(0,2.57)
                if not surface.fits(u,v,.47):continue
                break
            else: continue
            p,n=surface.top(u,v,False)
            a=rng.uniform(-pi,pi)
            if not j and l%3!=1:
                part=blade(col,[small[5],small[6],*mats[2:6],small[4]],l, rng.uniform(3.58,6.61),rng.uniform(.47,1.06))
                part.name=P+'torn green'
                part.scale.z=.62
            else:
                r=rng.uniform(.259,.89)*(1.31 if j==1 else .88)
                part=oval(col,'shrimp fleck',p,(r,r*rng.uniform(.38,.84),.43*r),
                      rng.choice(small),N=12,L=7,irregular=.31,phase=a,taper=.21)
            surface.taken.append((u,v,.68))
            for fr in range(-6,135,14):
                t=fr/120
                px=u-.92*t+.32*sin(4.7*t+a)
                py=v+.34*sin(6.5*t+l)
                hit,normal=surface.top(px,py,False)
                part.location=hit+normal*.000069
                part.rotation_euler=(.12*sin(8*t+a),.17*cos(4*t+l),a+.34*sin(5*t+a))
                part.keyframe_insert('location',frame=fr)
                part.keyframe_insert('rotation_euler',frame=fr)
    # The last clipped tip of green onion has stuck to the inner wall.
    # Project its back onto the slope and let one end curl off the glaze.
    bowl=craft._world_tree(bpy.data.objects[P+'canton_bowl'])
    q=ring(col,mats,2.83,.67,1.21,.49,1,.44)
    q.name=P+'caught at rim'
    for v in q.data.vertices:
        x,y,z=v.co
        a=.843+x/.074
        h=.0492+y+.00023*x*330
        d=Vector((cos(a),sin(a),0))
        p,n=bowl.ray_cast(Vector(base.BOWL_POS)+Vector((0,0,h)),d)[:2]
        v.co=p+n*(.00048+z+.0007*max(0.,x*380)**3)
    q.data.update()

def spoon_drip(col,water,pool,drop,sample,axis):
    # Residual rinse water unpins from the handle and slides down into
    # the scoop. Three short-lived wave crests leave the point of contact.
    for fr,x,stretch,size in [(-10,32,.87,1),(10,31.75,.91,1),(29,31.5,.94,1),
                        (39,30.76,1.14,1),(46,29.64,1.26,1),(59,29.1,1,1),
                        (66,28.06,1.19,1),(73,25.89,1.38,.88),(76,24.1,1.2,.58),
                        (79,22.,.79,.001),(134,22.,1,.001)]:
        p,n=sample(x,1.4+.38*sin(.69*x))
        drop.location=p+n*.000116
        drop.rotation_euler=(Vector((0,0,1)).rotation_difference(n)@axis.to_quaternion()).to_euler()
        drop.scale=(size*stretch,size/stretch**.5,size/stretch**.44)
        for path in ('location','rotation_euler','scale'):
            drop.keyframe_insert(path,frame=fr)
    pool.shape_key_add(name='Still')
    top=1+164*37
    pos=np.empty(len(pool.data.vertices)*3,np.float32)
    pool.data.vertices.foreach_get('co',pos)
    x,y,z=pos.reshape((-1,3))[:top].T
    origin=axis@Vector((.023,.001,0))
    d=1000*np.hypot(x-origin.x,y-origin.y)
    for i in range(8):
        key=pool.shape_key_add(name='Returning ripple %02d'%i,from_mix=False)
        buf=pos.copy()
        phase=d-4.1*i
        buf.reshape((-1,3))[:top,2]+=.000224*np.exp(-.19*i)*np.clip(1-z*1410,0,1)*np.cos(.86*phase)*np.exp(-.030*phase**2)
        key.data.foreach_set('co',buf)
        for f,v in ((72+2*i,0),(74+2*i,1),(76+2*i,0)):
            key.value=v
            key.keyframe_insert('value',frame=f)


def pepper(col,surface):
    rng=random.Random(PEPPER_SEED)
    mats=[s._mat(P+'milled'+str(i),h,.46,grain=1228,depth=.00017,coat=.28,var=.47)
          for i,h in enumerate(('#6C4123','#945629','#B68852','#CEAA6A','#49341C'))]
    for x,y,n in PEPPER_PATCHES:
        for j in range(n):
            a,b=rng.gauss(x,4.4),rng.gauss(y,2.85)
            p,normal=surface.top(a,b)
            r=rng.uniform(.123,.497)*(1.3 if j<2 else .88)
            o=oval(col,'white pepper',p,(r,r*rng.uniform(.47,.94),r*.64),rng.choice(mats),normal,
                   rng.uniform(-pi,pi),9,6,.26,j)
            if p.z<Z+.00072:
                dx=rng.uniform(-.0015,.00023)
                for fr in (-12,49,88,135):
                    o.location=p+Vector((fr*dx/120,.00031*sin(j+fr*.055),.000045))
                    o.keyframe_insert('location',frame=fr)



# Fresh traces on the pass


def wood(x,y,z=0):
    return Vector((X+x*.001,Y+y*.001,base.SILL_Z+.001*z))


def damp_sill(col,water,mats):
    rng=random.Random(SILL_SEED)
    wet=film('wet tea','#F7EEDF',1.42,(.58,.53,.48),.13)
    wet_pale=film('thin sheen','#F7EEDF',1.39,(.75,.73,.71),.19)
    # Thin discontinuous puddle in contact with the foot ring.
    for i in range(FOOT_MARKS):
        start=tau*i/FOOT_MARKS+rng.uniform(0,.18)
        size=rng.uniform(.33,.59)
        v=[]; f=[]
        for j in range(35):
            t=j/34
            a=start+t*size
            radius=32.84+.49*sin(19*a)+.21*cos(6*a)
            w=(1.22+1.02*sin(7*a)+.58*cos(23*a)+.22*sin(64*a))*sin(pi*t)**.62+.57
            for k in range(9):
                u=k/4-1
                r=radius+w*u
                v.append(wood(r*cos(a),r*sin(a),.039+.102*(1-u*u)))
                b=len(v)-1
                if j and k: f.append((b-10,b-9,b,b-1))
        mesh(col,'foot contact',v,f,wet)
    # The wetted edges pin to wood pores. A broad, still specular field in
    # a few places, with a thicker rolled perimeter and dry islands.
    for i,(x,y,l,w,a) in enumerate(SPLASHES):
        v=[wood(x,y,.11)]; f=[]; N=92
        for j,(r,h) in enumerate(((.18,.11),(.51,.1),(.76,.088),(.88,.094),(.94,.134),(.97,.12),(1,.021))):
            for k in range(N):
                u=tau*k/N
                rough=.16*sin(3*u+i)+.08*sin(6*u-i)+.09*sin(9*u+2*i)+.034*cos(21*u+i)+.021*sin(33*u+.6*i)
                dx=l*cos(u)*r*(1+rough)
                dy=w*sin(u)*r*(1+rough)
                v.append(wood(x+dx*cos(a)-dy*sin(a),y+dx*sin(a)+dy*cos(a),h*(1+.16*sin(6*u+i)*r)))
                b=len(v)-1; n=1+j*N+(k+1)%N
                f.append((0,b,n) if not j else (b-N,b,n,n-N))
        mesh(col,'last splash',v,f,wet if i%3!=2 else wet_pale)
    for x,y,dx,dy,num in SPATTER:
        for j in range(num):
            a=x+dx*rng.uniform(-1.33,1.33)
            b=y+dy*rng.uniform(-1.44,1.44)
            r=rng.uniform(1.3,2.6) if j<2 else rng.uniform(.21,1.09)
            o=oval(col,'spatter',wood(a,b,-.043),(r*rng.uniform(1,1.56),r,r*rng.uniform(.37,.68)),
                 water,twist=rng.uniform(-.57,.57),N=19,L=10,irregular=.093,phase=j)
            for v in o.data.vertices:
                if v.co.z<0: v.co.z*=.45
    # Two wet starchy smears dragged out between the bowl and spoon.
    # Broken bristle tips where they snag in the wood. A few crumbs remain
    # in the thinner end along with stray pieces of onion skin.
    milky=film('clouded starch','#FDE9BF',1.36,(.86,.79,.6),.32)
    nt=milky.node_tree
    bs=craft.principled(milky)
    bs.inputs['Metallic'].default_value=.07
    mix=next(n for n in nt.nodes if n.type=='MIX_SHADER')
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name='milk'
    nt.links.new(attr.outputs['Fac'],mix.inputs[0])
    for idx,(x,y,l,w,a) in enumerate([(88,37,10.5,.68,.36),(90,38.9,6.2,.58,.39),
                                      (143,9,7,.84,-.3),(142,7,11,1.19,-.31)]):
        v=[]; f=[]; color=[]
        for j in range(58):
            t=j/57
            for k in range(11):
                u=k/5-1
                xx=l*(t-.34)+sin(7*u)*.45+cos(3*u)*.57
                yy=w*u*(.83+.21*sin(19*t)+.13*cos(14*u+56*t))*sin(t*pi)**.54+.16*sin(11*t+idx)
                v.append(wood(x+xx*cos(a)-yy*sin(a),y+xx*sin(a)+yy*cos(a),.021+.076*(1-u*u)*sin(pi*t)))
                b=len(v)-1
                color.append(.015+(.3+.15*sin(17*u+idx)+.14*sin(t*19+u*3)+rng.uniform(-.073,.052))*sin(pi*t)**.48*(1-u*u))
                if j and k:f.append((b-12,b-1,b,b-11))
        smear=mesh(col,'milky stock',v,f,milky)
        smear.data.attributes.new('milk','FLOAT','POINT').data.foreach_set('value',color)
    # Short thin starch streaks, dry along the edges. A few scraps of onion.
    starch=film('rice haze','#F7E5BF',1.38,(.91,.8,.59),.32)
    craft.principled(starch).inputs['Metallic'].default_value=.12
    mix=next(n for n in starch.node_tree.nodes if n.type=='MIX_SHADER')
    starch.node_tree.links.new(craft._math(starch.node_tree,'ADD',mix.inputs[0].links[0].from_socket,.21),mix.inputs[0])
    for i,(x,y,r,w,a) in enumerate(STARCH):
        oval(col,'starch',wood(x,y,-.022),(r,w,.121),starch,twist=a,N=38,L=9,irregular=.22,phase=i)
    crumbs=[s._mat(P+'crumbs'+str(i),h,.52,grain=925,depth=.00038,coat=.16,var=.47)
            for i,h in enumerate(('#DAB585','#855126','#B97835','#D99A4C'))]
    for x,y,r,num in CRUMBS:
        for j in range(num):
            a=x+r*rng.uniform(-1,1)
            b=y+r*rng.uniform(-.47,.6)
            l=rng.uniform(.24,.92)
            oval(col,'crumb',wood(a,b,l*.16),(l,l*rng.uniform(.42,.91),l*.44),rng.choice(crumbs+mats[:1]),
                 twist=rng.uniform(0,tau),N=11,L=7,irregular=.22,phase=j)
    for i,(x,y,l,w,a) in enumerate([(82,-31,6.4,.91,2.86),(85,-29,2.9,.48,.83),(137,51,4.6,.58,1.31),(87.7,40,4.2,.71,.95),(87,41.3,1.8,.48,1.4)]):
        o=blade(col,mats,i,l,w)
        o.location=wood(x,y,.255); o.rotation_euler.z=a
        o.scale.z=.61



# Assembly


def batch_static(col):
    """Consolidate only disconnected, unparented small static parts. Coordinates
    remain in metres so procedural firing specks vary across the whole batch."""
    kinds={'pinprick','fired fleck','at lip','cooling bead','iron speck','rub line',
           'brushwork','underwater stroke','bud','rinse bubble','rinse drop',
           'steam blister','caught stock','pin bubble','white pepper','crumb',
           'foot contact','starch','last splash','spatter'}
    # Keep the individually visible beads and trapped bubbles as separate
    # optical surfaces. Only group pinpoints and flush ceramic details.
    kinds.difference_update({'cooling bead','at lip','rinse drop','pin bubble',
                             'steam blister','caught stock','last splash','spatter','crumb'})
    batches={}
    for ob in col.objects:
        label=ob.name[len(P):].split('.')[0]
        if label not in kinds or ob.parent or ob.animation_data or ob.modifiers: continue
        batches.setdefault((label,ob.active_material),[]).append(ob)
    retired=[]
    meshes=set()
    for (label,m),parts in batches.items():
        if len(parts)<3: continue
        v=[]; f=[]
        for ob in parts:
            xform=ob.matrix_basis.copy()
            me=ob.data
            start=len(v)
            v.extend(xform@p.co for p in me.vertices)
            f.extend(tuple(start+k for k in q.vertices) for q in me.polygons)
            retired.append(ob)
            meshes.add(me)
        group=mesh(col,label+' batch',v,f,m)
        group['piece_count']=len(parts)
    if retired: bpy.data.batch_remove(ids=retired)
    unused=[me for me in meshes if not me.users]
    if unused: bpy.data.batch_remove(ids=unused)


def build():
    with base.package('BOWL') as col:
        vessel=china(col)
        folds=wontons(col,vessel)
        soup=stock(col,vessel,folds)
        water=bead_mat()
        spoon(col,water)
        surface=Surface(soup,folds)
        mats=onion_materials()
        scallions(col,surface,mats,water)
        slivers(col,surface,mats)
        oil(col,surface)
        bubbles(col,surface,water)
        foam(col,surface)
        pepper(col,surface)
        fragments(col,surface,mats)
        vessel_wall(col,vessel,water)
        damp_sill(col,water,mats)
        blisters(col,surface,folds,water)
        batch_static(col)
