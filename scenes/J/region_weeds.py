"""J · Grass through a saw cut.

Drawn in millimetres from each survey peg in apron axes. Heights in the
drawings are relative to the concrete lip. The actual object origins sit
in the seal. Only the baked shapes and ordinary material nodes travel.

Adjust OUTER / BASAL / SMALL for the silhouettes. Reed inherits the
third collar's motion, and the three awns inherit individual ear stations.
The low ends of Across and Drought sweep the paint in the grazing light.
Check those ends through the strongest frames, 53–58, if editing BREEZE.
CRUSH and SCARS mark individual leaves. SPLITS locates torn edges on
their parent guides. Loose edges and empty glumes use the Ruffle keys.
"""
from math import pi, sin, cos, sqrt, exp
from random import Random
from functools import lru_cache

import bpy
import numpy as np
from mathutils import Vector as V, Matrix
import base
import shared

PREFIX = 'WEEDS_'
SEED = 31776
GUST_SEED = SEED+50
EAR_SEED = SEED+815
LIGULE_SEED = SEED+340
DUST_SEED = SEED+433
FIBRE_SEED = SEED+47
LEAF_SEED_STEP = 73
STEM_SEED_STEP = 139

# Each call to stalk() makes one ear on a single culm. There are two
# smaller root groups and one bent, spent stalk in the main group.
N_ROOTS = 3
N_OUTER = 7
N_SMALL = (5, 3)
N_NEW = 2
N_SHEATHS = 3
N_FIBRES = 5
N_SCRAPS = 4
N_DUST = 3
N_CLUMPS_PER_NODE = 7
N_LIGULE_THREADS = 9
N_SITES = 17
BARBS = (1, 11, 16)
# Empty seed sites have one or both husk valves left.
# Valve lengths and maximum widths in mm.
HULLS = {3:((4.05,1.16),),4:((2.94,1.09),),7:((4.71,1.45),(2.29,.79)),
         10:((3.12,1.21),),15:((4.1,1.26),)}
EMPTY_SITES = tuple(HULLS)
# Unevenly ripened spikelets in the surviving ear. Lateral reach,
# length and fullness relative to the neighbours at this height.
RIPENESS = {0:(1.23,.83,1.14),1:(.56,.81,1.21),2:(1.27,1.18,1.16),
            5:(1.6,.84,.95),6:(1.51,1.08,1.26),8:(1.66,1.02,1.11),
            9:(1.59,.86,1.19),11:(.94,.87,1.1),12:(1.33,.9,1.25),
            13:(1.84,1.26,.86),14:(1.27,1.13,.94),16:(1.15,1.04,1.12)}
TORN = ('Frost', 'Stubble', 'Nick')
CREASED = ('Spent', 'Across')
BLEACHED = ('Frost', 'Reed', 'Across')
BRUISED = ('Frost', 'Stubble')
STRIPPED = 'Spent'
FRESH = 'Heart'
FRAYS = {'Frost':4,'Stubble':2,'Nick':2}
# Distance up from the root, side, depth and length of small edge losses.
BITES = {'Reed':((.49,1,.36,.017),(.534,1,.25,.009)),
         'Drought':((.81,-1,.42,.021),(.842,-1,.25,.012)),
         'Frost':((.71,1,.43,.025),),
         'Near':((.54,-1,.17,.012),(.62,-1,.27,.014))}


# Remains of the cuticle. Each tuple marks the course of a crease
# (distance up the leaf, length of the crush, angle of twist) or a
# patch of necrotic tissue (centre along and across, length, spread).
# Broad, oblique changes carry through the rack past the grass at f31.
CRUSH = {'Frost':(.79,.027,-1.17), 'Reed':(.557,.022,.33),
         'Near':(.77,.034,.71), 'Drought':(.61,.021,-.68),
         'Spent':(.475,.04,1.17), 'Across':(.38,.027,-.81)}
SCARS = {
    'Frost':((.596,.61,.031,.58),(.75,-.41,.064,.78),(.855,-.49,.017,.5)),
    'Near':((.472,.46,.038,.83),(.552,.53,.012,.56),(.693,-.61,.035,.8)),
    'Drought':((.337,.78,.024,.57),(.497,-.18,.034,.95),(.532,-.54,.035,.67),
               (.57,-.47,.012,.6),(.818,.43,.039,.77)),
    'Reed':((.301,-.48,.049,.8),(.375,-.81,.018,.6),(.73,.38,.064,.63)),
    'Heart':((.58,.82,.04,.46),(.705,.62,.015,.5),(.778,-.66,.032,.61)),
    'Across':((.52,.28,.029,.86),(.81,-.53,.056,.77)),
}
END_DRY = {'Frost':(.84,'6A4933'), 'Near':(.795,'B89265'), 'Haze':(.755,'825038'),
           'Drought':(.914,'905136'), 'Reed':(.765,'81503A'), 'Heart':(.865,'A79160'),
           'Spent':(.58,'D9BD84'), 'Bud':(.807,'835536'), 'Drop':(.75,'735244')}


# Pressure, not displacement. The crest reaches the rooted stems first.
# The after-motion is all within the same lull.
BREEZE = ((-25,.08),(-10,.14),(-3,.09),(5,.19),(12,.12),(18,.15),
          (26,.036),(31,.047),(37,.25),(43,.60),(46,.63),(52,1.),
          (55,.945),(59,.719),(63,.405),(67,.184),(72,.362),(77,.251),
          (82,.286),(86,.248),(95,.30),(104,.18),(115,.209),
          (122,.174),(127,.216),(134,.17),(145,.223),(150,.187),
          (161,.219),(167,.163),(176,.202),(185,.152),(199,.225),
          (206,.168),(212,.196),(220,.166),(233,.19))
FRAMES = tuple(range(-2,220))
Z = V((0,0,1))
WIND = V(base.WIND_UV).normalized()
BEND_AXIS = Z.cross(WIND)
MM = .001
ROOTS = base.ROOTS[:N_ROOTS]
SEAL = tuple((r[2]-base.GROUND_Z)/MM for r in ROOTS)
# All drawings share the 12 mm recess. Allow a change of seal depth
# to carry the embedded part without moving the tips above the paving.
DRAWING_DEPTH = 12.


def local_points(xyz, root):
    points = np.array(xyz, dtype=float)
    z = points[:, 2]
    buried = np.clip(-z/DRAWING_DEPTH, 0., 1.)
    z += (DRAWING_DEPTH+SEAL[root])*buried
    z -= SEAL[root]
    return (points*MM).astype('f')


@lru_cache(None)
def pigment(code):
    return V(shared._linear('#'+code)[:3])


def ease(a,b,x):
    s = max(0.,min(1.,(x-a)/(b-a)))
    return s*s*(3.-2.*s)


def sample(points, t):
    """Cubic, length-parameterised through the stations of a blade."""
    d = [(v-u).length for u,v in zip(points,points[1:])]
    k = 0
    rest = sum(d)*t
    while k < len(d)-1 and rest > d[k]:
        rest -= d[k]
        k += 1
    f = rest/d[k]
    a,b = points[k],points[k+1]
    v = b-a if k==0 else (b-points[k-1])*(d[k]/(d[k]+d[k-1]))
    w = b-a if k==len(d)-1 else (points[k+2]-a)*(d[k]/(d[k]+d[k+1]))
    return a.lerp(b,f*f*(3.-2.*f)) + f*(1.-f)*((1.-f)*v-f*w)


def path(pts,n):
    points = [V(p) for p in pts]
    return [sample(points,i/n) for i in range(n+1)]


def frames(guide,roll=0.,twist=0.):
    """Parallel transport a section, then let the blade roll about its rib."""
    side = V((1.,0.,0.))
    for i,p in enumerate(guide):
        t = i/(len(guide)-1)
        d = (guide[min(i+1,len(guide)-1)]-guide[max(i-1,0)]).normalized()
        if abs(d.dot(side))>.98:
            side = V((0.,1.,0.))
        side = (side-side.dot(d)*d).normalized()
        u = Matrix.Rotation(roll+twist*t,3,d) @ side
        yield d,u,d.cross(u)


def response(index,lag):
    """Forced damped bend with a second, lighter tip. Pre-roll before f1."""
    rng = Random(SEED + STEM_SEED_STEP*index)
    gust = Random(GUST_SEED)
    pressure = BREEZE[0][1]
    stem = tip = pressure
    turn = speed = vtip = vturn = buff = drift = 0.
    freq = rng.uniform(.55,.81)
    # Equal wind field, different local compliance and torsion.
    for f in range(-20,FRAMES[-1]+1):
        x = f-lag
        for (a,h),(b,k) in zip(BREEZE,BREEZE[1:]):
            if x <= b:
                pressure = h + (k-h)*ease(a,b,x)
                break
        buff = .65*buff + gust.uniform(-.038,.038)
        drift = .70*drift + rng.uniform(-.033,.033)
        force = pressure + (buff+drift)*(.46+.63*abs(pressure))
        torque = (rng.uniform(-1,1)+6.*buff)*(.29+.4*pressure)
        for _ in range(4):
            speed += .25*(freq**2*(force-stem)-1.18*freq*speed)
            stem += .25*speed
            vtip += .25*(.48*(stem-tip)-.65*vtip)
            tip += .25*vtip
            vturn += .25*(.96*(torque-turn)-.63*vturn)
            turn += .25*vturn
        if f>=FRAMES[0]:
            yield stem,4.*stem*(1.-stem),tip-stem,turn


def drive(key,values):
    key.slider_min=-3.
    key.slider_max=3.
    for f,v in zip(FRAMES,values):
        key.value = v
        key.keyframe_insert(data_path='value',frame=f)
    key.value = 0.


def bow(ob,part,idx,angle,lag,swivel=0.,twist=.27):
    """Integrate rotations of *segments*. Pin the buried stock, let the last
    third carry through, keep the open end from telescoping in a strong gust.
    Four scalar tracks describe each guide. A blade or awn growing from the
    culm also carries the four tracks of the ring it grew out of. The
    hanging flag also opens at the fold as its free end catches wind.
    Free margins get a separate response on top of their attachment.
    """
    guide = part.guide
    n = len(guide)-1
    tangents = [d for d,_,_ in frames(guide)]
    buried = next((i for i,p in enumerate(guide) if p.z>=-3.),0)
    rest = np.asarray(part.verts,dtype=float)
    bind = np.asarray(part.bind)
    centre = np.asarray(guide,dtype=float)
    off = rest - centre[bind]

    def form(q,carry,roll,lift=0.):
        turns = []
        for i,d in enumerate(tangents):
            t = max(0., (i-buried)/(n-buried))
            a = q*t*(2.-t)+carry*t**2.4
            tilt = angle*a
            if lift:
                tilt -= lift*ease(.53,.69,t)
            m = Matrix.Rotation(swivel*a,3,Z) @ Matrix.Rotation(tilt,3,BEND_AXIS)
            m = m @ Matrix.Rotation(t**1.7*roll*twist,3,d)
            turns.append(m)
        rot = np.asarray(turns)
        step = centre[1:]-centre[:-1]
        step = np.einsum('ijk,ik->ij',.5*(rot[1:]+rot[:-1]),step)
        c = np.vstack((centre[0],centre[0]+step.cumsum(axis=0)))
        return rot-np.eye(3), c-centre

    # Unit pressure and half pressure fix the arc. Central differences give
    # the extra carry and the twist at the most frequent amount of lean.
    def diff(a,b,scale=1.,weight=1.):
        return tuple((p-weight*q)*scale for p,q in zip(a,b))
    full = form(1,0,0)
    half = form(.5,0,0)
    modes = (full, diff(half,full,weight=.5),
             diff(form(.4,.1,0),form(.4,-.1,0),5.),
             diff(form(.4,0,.12),form(.4,0,-.12),1./.24))
    names = ('Bow','Arc','Follow','Turn')
    wave = tuple(response(idx,lag))
    if part.name.startswith(PREFIX+'Awn_'):
        # Each awn carries the lag and twist of its own valve.
        # Small rotary buffets arrive while its heavier support rebounds.
        wave = tuple((bow,arc,tail*1.63+.36*roll,roll)
                     for bow,arc,tail,roll in wave)
    part.modes = tuple(zip(names,modes,zip(*wave)))
    if part.name==PREFIX+'Reed':
        # The breeze opens the dried fold a fraction later than it pushes
        # the upright section. Follow the *tip* of a second damped response.
        # A second pose at half pressure keeps the unsupported length
        # from shrinking as the hanging end lifts into the wind.
        weights = tuple(q+carry for q,_,carry,_ in response(38,lag+1.6))
        arc = tuple(4*w*(1.-w) for w in weights)
        # The stalk has already begun to recoil at maximum lift. Sample
        # the same opening on a relaxed and a fully bent guide so the
        # two motions compose correctly even on the return stroke.
        lift = form(0,0,0,.84)
        bow_fold = diff(form(0,0,0,.42),lift,weight=.5)
        bent_lift = diff(form(1,0,0,.84),full)
        bent_arc = diff(diff(form(1,0,0,.42),full),bent_lift,weight=.5)
        def loaded(values):
            return tuple(v*q[0] for v,q in zip(values,wave))
        part.modes += (('Unfold',lift,weights),('FoldArc',bow_fold,arc),
                       ('LiftBend',diff(bent_lift,lift),loaded(weights)),
                       ('ArcBend',diff(bent_arc,bow_fold),loaded(arc)))
    ob.shape_key_add(name=PREFIX+'Still',from_mix=False)
    keys = ob.data.shape_keys
    keys.name = ob.name+'_Breeze'

    def track(name,delta,weights):
        key = ob.shape_key_add(name=PREFIX+name,from_mix=False)
        key.data.foreach_set('co',local_points(rest+delta,part.root).ravel())
        drive(key,weights)

    if part.anchor:
        parent,ix = part.anchor
        relative = rest-np.asarray(parent.guide[ix])
        for name,(rotation,move),weights in parent.modes:
            track('Base'+name,relative@rotation[ix].T+move[ix],weights)
    for name,(rotation,move),weights in part.modes:
        delta = np.einsum('ijk,ik->ij',rotation[bind],off)+move[bind]
        if part.anchor:
            # Carry the larger deflections through the parent's actual
            # inclination. A fixed average here stretches the flag tip.
            _,(swing,_),pressure = parent.modes[0]
            carried = delta@swing[ix].T
            if name in ('Bow','Unfold','FoldArc'):
                track('Carry'+name,carried,(p*w for p,w in zip(pressure,weights)))
            else:
                delta += carried*.42
        track(name,delta,weights)
    # An attachment fixed to one ring may still flutter beyond that ring.
    # Apply this *after* the ring motion. Three responses suffice for six
    # empty valves. The five loose pieces on the leaves each get their own.
    for j in range(min(3,len(part.free))):
        delta = np.zeros_like(rest)
        for start,sides,line,ix,amp in part.free[j::3]:
            # Rotate each span from the pinned edge towards the air. The
            # signed part of amp is which way the torn strip rolls.
            end = start+sides*len(line)
            pts = rest[start:end].reshape(len(line),sides,3)
            curl = loose_edge(pts,line,amp)
            mid = np.eye(3)+.56*part.modes[0][1][0][ix]
            if part.anchor:
                parent,k = part.anchor
                mid = (np.eye(3)+.56*parent.modes[0][1][0][k])@mid
            delta[start:end] = curl.reshape(-1,3)@mid.T
        weights = (.81*q+.58*turn+.93*carry
                   for q,_,carry,turn in response(82+idx*4+j,lag+1.87+1.15*j))
        track('Ruffle%d'%(j+1),delta,weights)
    keys.animation_data.action.name = ob.name+'_Wind'
    for curve in keys.animation_data.action.fcurves:
        for pt in curve.keyframe_points:
            pt.interpolation = 'LINEAR'


def loose_edge(pts,line,amp):
    """Bend a short open strip by integrating its rotated tangent."""
    rots = []
    for k,(d,_,_) in enumerate(frames(line)):
        s = k/(len(line)-1)
        axis = d.cross(WIND)
        bend = Matrix.Rotation(abs(amp)*axis.length*ease(.07,.91,s),3,axis) if axis.length>.0001 else Matrix.Identity(3)
        rots.append(bend@Matrix.Rotation(amp*1.36*s**1.5,3,d))
    rots = np.array(rots)-np.eye(3)
    centres = np.asarray(line)
    change = np.einsum('ijk,ik->ij',.5*(rots[1:]+rots[:-1]),np.diff(centres,axis=0))
    moved = np.vstack((np.zeros(3),change.cumsum(axis=0)))
    return moved[:,None,:]+np.einsum('ijk,ilk->ilj',rots,pts-centres[:,None,:])


def tissue(name,translucence,rough):
    """Pigments vary along and across each leaf. On closed hulls ignore the
    exit wall from inside, so the same thin tissue only filters the sun once.
    """
    m = bpy.data.materials.new(PREFIX+name)
    display = {'Living':'#879A48','Spent':'#71573B','Straw':'#A6955F',
               'Chaff':'#AC905F','Dry':'#998862'}
    m.diffuse_color = shared._linear(display[name])
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    link = nt.links.new

    def node(typ,x,y):
        n = nt.nodes.new('ShaderNode'+typ)
        n.location = x,y
        return n

    col = node('Attribute',-980,200)
    col.attribute_name = PREFIX+'Pigment'
    uv = node('Attribute',-1170,-20)
    uv.attribute_name = PREFIX+'Fibres'
    noise = node('TexNoise',-950,-70)
    link(uv.outputs['Vector'],noise.inputs['Vector'])
    noise.inputs['Scale'].default_value = 4.1
    noise.inputs['Detail'].default_value = 2.2
    noise.inputs['Roughness'].default_value = .53
    shade = node('MapRange',-680,80)
    link(noise.outputs[0],shade.inputs[0])
    for i,v in enumerate((.30,.69,.58,1.34),1):
        shade.inputs[i].default_value = v
    tone = node('MixRGB',-430,270)
    tone.blend_type = 'MULTIPLY'
    tone.inputs[0].default_value = 1.
    link(col.outputs['Color'],tone.inputs[1])
    link(shade.outputs[0],tone.inputs[2])
    finish = node('MapRange',-660,-220)
    link(noise.outputs[0],finish.inputs[0])
    for i,v in enumerate((.28,.72,rough+.136,rough-.111),1):
        finish.inputs[i].default_value = v
    # A second, wider scale runs across the veins where tissue has died.
    magnitude = node('VectorMath',-1150,-485)
    magnitude.operation = 'MULTIPLY'
    link(uv.outputs['Vector'],magnitude.inputs[0])
    magnitude.inputs[1].default_value = (.76,9.8,1.2)
    age = node('TexNoise',-933,-480)
    link(magnitude.outputs[0],age.inputs[0])
    age.inputs['Scale'].default_value = 1.46
    age.inputs['Detail'].default_value = 2.
    mark = node('MapRange',-665,-530)
    link(age.outputs[0],mark.inputs[0])
    for i,v in enumerate((.56,.72,0.,.53),1):
        mark.inputs[i].default_value = v
    blemish = node('MixRGB',-209,274)
    blemish.blend_type = 'MULTIPLY'
    link(mark.outputs[0],blemish.inputs[0])
    link(tone.outputs[0],blemish.inputs[1])
    blemish.inputs[2].default_value = (.45,.23,.155,1.)
    ridge = node('Bump',-214,-160)
    link(noise.outputs[0],ridge.inputs['Height'])
    ridge.inputs['Distance'].default_value = .000038
    ridge.inputs['Strength'].default_value = .71
    face = node('BsdfPrincipled',50,94)
    face.inputs['Specular IOR Level'].default_value = {'Spent':.056,'Dry':.083}.get(name,.153)
    link(blemish.outputs[0],face.inputs['Base Color'])
    link(finish.outputs[0],face.inputs['Roughness'])
    link(ridge.outputs[0],face.inputs['Normal'])
    paper = node('BsdfTranslucent',52,324)
    link(blemish.outputs[0],paper.inputs['Color'])
    blend = node('MixShader',320,145)
    blend.inputs[0].default_value = translucence
    if name in ('Dry','Chaff'):
        # A dull fibrous surface with only a remnant of the waxy cuticle.
        # Even very rough GGX turns into a mirror when viewed edge on.
        pulp = node('BsdfDiffuse',50,-330)
        link(blemish.outputs[0],pulp.inputs['Color'])
        link(finish.outputs[0],pulp.inputs['Roughness'])
        link(ridge.outputs[0],pulp.inputs['Normal'])
        dry = node('MixShader',273,-219)
        dry.inputs[0].default_value = .76 if name=='Dry' else .48
        link(face.outputs[0],dry.inputs[1])
        link(pulp.outputs[0],dry.inputs[2])
        link(dry.outputs[0],blend.inputs[1])
    else:
        link(face.outputs[0],blend.inputs[1])
    link(paper.outputs[0],blend.inputs[2])
    # Weak warm forward transmission leaves a trace of light even
    # where one blade casts its shadow across a second one.
    front = blend.outputs[0]
    if name in ('Straw','Living','Dry'):
        wax = node('BsdfTransparent',322,-110)
        wax.inputs[0].default_value = (.89,.79,.58,1.)
        mix = node('MixShader',537,112)
        mix.inputs[0].default_value = {'Living':.045,'Dry':.089}.get(name,.068)
        link(front,mix.inputs[1])
        link(wax.outputs[0],mix.inputs[2])
        front = mix.outputs[0]
    elif name=='Chaff':
        # Pigment alpha is the opaque fraction. Only the thin empty
        # margins pass the low warm sky, leaving the grains silhouetted.
        husk = node('BsdfTransparent',310,-104)
        husk.inputs[0].default_value = (.91,.658,.378,1.)
        mix = node('MixShader',535,112)
        link(col.outputs['Alpha'],mix.inputs[0])
        link(husk.outputs[0],mix.inputs[1])
        link(front,mix.inputs[2])
        front = mix.outputs[0]
    back = node('NewGeometry',524,620)
    clear = node('BsdfTransparent',527,-112)
    side = node('MixShader',768,155)
    link(back.outputs['Backfacing'],side.inputs[0])
    link(front,side.inputs[1])
    link(clear.outputs[0],side.inputs[2])
    link(side.outputs[0],node('OutputMaterial',1010,155).inputs['Surface'])
    return m


class Piece:
    """A botanical part and its attachments share one deformation guide."""
    def __init__(self,name,root,guide=None,anchor=None):
        self.name = PREFIX+name
        self.root = root
        self.guide = guide
        self.anchor = anchor
        self.free = []
        self.verts,self.faces,self.colours,self.uv,self.bind = [],[],[],[],[]

    def vertex(self,v,c,uv,index,opacity=1.):
        self.verts.append(tuple(v))
        self.colours.append((*c,opacity))
        self.uv.append(uv)
        self.bind.append(index)

    def join(self,start,sides,rows,ribbon=False):
        for j in range(rows-1):
            a = start+j*sides
            for i in range(sides):
                k = (i+1)%sides
                self.faces.append((a+i,a+k,a+k+sides,a+i+sides))
        end = start+sides*(rows-1)
        if ribbon:
            # On a ragged cut an n-gon would bridge the tears.
            for k in range(sides//2-1):
                edge = (k,k+1,sides-2-k,sides-1-k)
                self.faces.append(tuple(start+j for j in reversed(edge)))
                self.faces.append(tuple(end+j for j in edge))
        else:
            self.faces.append(tuple(reversed(range(start,start+sides))))
            self.faces.append(tuple(range(end,end+sides)))

    def mesh(self,world,kind,motion=None):
        collection,mats = world
        me = bpy.data.meshes.new(self.name)
        verts = local_points(self.verts,self.root)
        me.from_pydata(verts.tolist(),[],self.faces)
        me.polygons.foreach_set('use_smooth', np.ones(len(self.faces),dtype=bool))
        me.materials.append(mats[kind])
        col = me.color_attributes.new(name=PREFIX+'Pigment',type='FLOAT_COLOR',domain='POINT')
        col.data.foreach_set('color',np.array(self.colours,dtype='f').ravel())
        uv = me.attributes.new(PREFIX+'Fibres','FLOAT_VECTOR','POINT')
        uv.data.foreach_set('vector',np.array(self.uv,dtype='f').ravel())
        me.update()
        ob = bpy.data.objects.new(self.name,me)
        collection.objects.link(ob)
        ob.location = base.at(*ROOTS[self.root])
        ob.rotation_euler = base.ROT
        if motion:
            bow(ob,self,*motion)
        return ob


def tube(part,guide,radius,colour,sides=9,bind=None,flatten=1.,roll=0.):
    start = len(part.verts)
    for i,(p,(d,u,v)) in enumerate(zip(guide,frames(guide,roll))):
        t = i/(len(guide)-1)
        r = radius(t)
        c = colour(t)
        for k in range(sides):
            a = 2*pi*k/sides
            x,y = cos(a),sin(a)
            pos = p+r*(x*u+y*flatten*v)
            part.vertex(pos,c*(.93+.07*sin(3*a+.18*t)),(r*x,r*y,p.z*.046),i if bind is None else bind)
    part.join(start,sides,len(guide))


def split_skin(part,ix,offsets,width,roll,twist,shade,n=14,rag=.25):
    """A narrow lengthwise strip still held by a fibre. The section closes
    around both edges. Curls inherit the pose of their exact point of failure.
    """
    p = part.guide[ix]
    line = path([p]+[p+V(a) for a in offsets],n)
    start = len(part.verts)
    for j,(b,(d,u,v)) in enumerate(zip(line,frames(line,roll,twist))):
        t = j/n
        w = .5*width*(.69+.31*ease(.0,.27,t))*(1.-(1.-rag)*t**1.8)
        w *= 1.+.12*sin(11.*t+roll)
        keel = pigment(shade).lerp(pigment('D6B77D'),.58*ease(.23,.72,t))
        keel = keel.lerp(pigment('8A5432'),.81*ease(.8,1.,t))
        # Staggered fibrils at the cut. Fine exposed edge on one side.
        for x,s in ((-1,-1),(-.13,-1),(0,-1),(.79,-1),(1,-1),
                    (1,1),(.79,1),(0,1),(-.13,1),(-1,1)):
            h = (.26+.38*ease(.17,.52,t))*abs(x)**1.5+.083*x
            q = b+w*(x*u+h*v)+v*(s*min(.039,w*.28)*(1.-.48*abs(x)))
            q -= d*(.265+.21*sin(5*x+roll))*t**6
            c = keel*(.86+.19*x+.27*(x==0)+.24*abs(x)**4)
            part.vertex(q,c,(x*w,.5*t,twist),ix,.86-.29*abs(x))
    part.join(start,10,len(line),ribbon=True)
    if part.name[len(PREFIX):] in SPLITS:
        part.free.append((start,10,line,ix,.43 if twist>0 else -.51))


# Peels from a stressed midrib. All coordinates are relative to the wound,
# leaving the original stalk and all the leaf guides as the load carriers.
SPLITS = {
    'Frost':(.85,[(-1.2,.73,.24),(-3.8,1.84,.12),(-6.12,2.23,-.52),
                  (-8.48,1.85,-.75)],.94,-.56,1.47,'846651',.70),
    'Reed':(.565,[(.37,-.12,-1.24),(.01,-.38,-3.51),(-1.36,-.12,-6.23),
                  (-1.77,.74,-7.86),(-1.49,1.16,-9.62)],
            .96,-.71,2.26,'87613B',.16),
    'Near':(.704,[(.25,-1.32,.31),(.62,-2.28,.4),(1.59,-3.98,.17),
                  (2.69,-5.74,-1.58),(3.65,-6.74,-2.05),(4.34,-7.3,-1.78)],
            .97,-.37,1.57,'B79768',.21),
    'Drought':(.578,[(1.66,.69,.32),(3.31,.72,.22),(4.22,1.45,1.38),
                     (5.1,1.77,1.85)],.79,-.54,1.68,'9D8147',.4),
    'Across':(.326,[(1.5,.74,-.6),(4.7,1.2,-2.55),(6.1,1.1,-2.32),
                    (8.7,.55,-3.8)],.84,1.76,-1.96,'A97E57',.58),
}


def leaf_skin(part,guide,width,roll,twist,shade,index,attach=None,new=False,scrap=False):
    """Two skins forming a shallow folded trough, thinned margins over a keel."""
    name = part.name[len(PREFIX):]
    rng = Random(SEED+LEAF_SEED_STEP*index)
    phase = rng.random()*6.28
    orig = len(part.verts)
    n = len(guide)-1
    length = sum((v-u).length for u,v in zip(guide,guide[1:]))
    edge = [-1.,-.945,-.7,-.37,-.12,-.058,0.,.058,.12,.37,.7,.945,1.]
    if part.root or scrap or name in ('Bud','Haze','Spent'):
        edge = [-1.,-.68,-.12,0.,.12,.68,1.]
    # The ring runs from the underside left to right, then over the lip.
    rim = [(x,-1) for x in edge]+[(x,1) for x in reversed(edge)]
    frays = []
    crush = CRUSH.get(name)
    end_dry = END_DRY.get(name)
    scars = SCARS.get(name,())
    # Roll is concentrated where the blade folds and dries obliquely.
    for i,(p,(d,u,v)) in enumerate(zip(guide,frames(guide,roll,twist))):
        t = i/n
        q = t**1.48
        rolloff = .132*sin(10.3*t+phase)+.043*sin(27.3*t+.32*phase)
        if name=='Near':
            # The near margin is rolled inward, then splits. Show the
            # exposed inner surface between the tear and the dry point.
            rolloff += 1.40*ease(.34,.54,t)-1.23*ease(.75,.94,t)
        if name=='Drought':
            # A turn at the kink exposes the very end at grazing incidence.
            rolloff -= .92*ease(.672,.778,t)-.53*ease(.798,.935,t)
        if name=='Reed':
            # The last span hangs by a cracked fold. Turn the narrow
            # edge into the light just past it, then expose the underside.
            rolloff += 1.51*ease(.39,.575,t)-.86*ease(.62,.83,t)
        if crush:
            hinge,fade,curl = crush
            rolloff += curl*(ease(hinge-1.7*fade,hinge+fade,t)-.72*ease(hinge+fade,hinge+.18,t))
        u,v = cos(rolloff)*u+sin(rolloff)*v, cos(rolloff)*v-sin(rolloff)*u
        bites = BITES.get(name,())
        wrinkle = exp(-((t-hinge)/fade)**2) if crush else 0.
        if name in TORN:
            taper = 1.-.44*q
        elif name==STRIPPED:
            taper = 1.-.39*t-.516*ease(.54,.67,t)
        elif scrap:
            taper = .88-.25*t+.08*sin(t*12.)
        else:
            taper = max(.026,1.-t**1.9)**.78
            if name=='Drought':
                taper = max(.032,1.-t**2.87)**.73
            elif name=='Across':
                taper = max(.026,1.-t**2.48)**.75
        if name=='Reed':
            taper *= (1.+.36*ease(.41,.69,t))*(1.-.28*wrinkle)
        w = width*.5*taper*(.57+.43*ease(0,.27,t))*(1.+.041*sin(13*t+phase))
        fold = (.97 if new else .4)+.19*sin(9*t+phase)+.43*(1-ease(.16,.42,t))
        if crush:
            w *= 1.-.13*wrinkle
        fold += .69*wrinkle + .15*ease(.7,.92,t)
        if name=='Near':
            fold += .25*ease(.59,.67,t)-.41*ease(.7,.82,t)
        elif name=='Frost':
            fold += .51*ease(.53,.75,t)
        elif name=='Heart':
            fold -= .38*ease(.42,.65,t)
        scale = 1./sqrt(1.+fold*fold)
        dry = ease(.69 if new else .45,.954,t)
        core = pigment(shade).lerp(pigment('CEB78A'),(.57 if not new else .27)*dry)
        # Iron-red stains at the older margins, duller and darker by the tar.
        if not scrap:
            old = pigment('63402C').lerp(pigment('786642'),ease(-9.,4.,p.z))
            if part.root==0:
                old = old.lerp(pigment('B49975'),.46*ease(-12.,-6.,p.z))
            core = old.lerp(core,ease(-7.,9.,p.z))
            core *= .73+.27*ease(-5.,12.,p.z)
        # Dehydration leaves a faint ash-coloured line above the crease.
        if crush:
            core = core.lerp(pigment('E7C788'),.6*exp(-((t-hinge-.043)/.036)**2))
        core = core.lerp(pigment('5C3526'),.87*wrinkle)
        core *= 1.+.095*sin(phase+21*t)+.048*sin(phase*3.1+59*t)
        for x,sgn in rim:
            X = abs(x)
            bruise = sum(depth*exp(-((t-mid)/l)**2) for mid,sign,depth,l in bites if x*sign>0)
            side = x*(1.-bruise*X+.07*sin(t*17+phase+2*x)+.03*sin(t*49+x))
            if name==STRIPPED and x>0:
                side *= 1.-.78*ease(.43,.62,t)
            # Slightly unequal halves. Touch the central fold with a raised ridge.
            z = fold*(X**1.21-.14)+.11*sin(t*8+phase)*x+.026*sin(11*X)
            z += X**4*(.12*sin(20*t+phase+x)-.7*bruise)+.15*wrinkle*sin(3.8*x)
            thickness = min(.092,.15*w)*(.84+.51*exp(-58*x*x)-.52*X**4)
            b = p+scale*w*(side*u+z*v)+sgn*thickness*v
            c = core*(1.+.25*x+.094*sin(x*27+phase))
            if name=='Trapped':
                c = c.lerp(pigment('AC9975'),.44)
                c *= .78+.22*ease(-7.,1.,p.z)
            if end_dry:
                st,tint = end_dry
                c = c.lerp(pigment(tint),.93*ease(st,st+.086,t+.023*x+.018*sin(7*x+phase)))
            # Spots start from rubbed edges. The ragged boundary follows fibres.
            for centre,xc,span,radius in scars:
                if abs(t-centre)<2.8*span:
                    r = ((t-centre+.009*sin(8*x+phase)+.012*x)/span)**2 + ((x-xc)/radius)**2
                    c = c.lerp(pigment('613A27'),.87*exp(-r*r))
            c = c.lerp(pigment('744632'),min(.88,bruise*2.)*X**2)
            if name in ('Drought','Frost','Near','Reed'):
                k = (.71+.103*sin(phase),-.59 if name=='Reed' else .64)
                brown = exp(-((t-k[0])/.039)**2-((x-k[1])/.37)**2)
                c = c.lerp(pigment('703E2B'),.73*brown)
            if name=='Drought':
                c = c.lerp(pigment('D2B777'),.56*ease(.78,.87,t)*(1.-ease(.875,.97,t)))
            if name=='Near':
                exposed = ease(.55,.66,t)*(1.-ease(.75,.9,t))
                c = c.lerp(pigment('D8C995'),exposed*(.53+.32*x))
            if name=='Heart':
                # Keep one lime heart with a dusty outer fold and a pale keel.
                c = c.lerp(pigment('8EA544'),ease(.45,.64,t)*.23)
                c = c.lerp(pigment('B1AA6A'),ease(.06,.94,x)*.53)
                c = c.lerp(pigment('9C9456'),.47*ease(.66,.91,t))
            if name in BLEACHED:
                strip = exp(-10.*(x-.33-.08*sin(9*t+phase))**2)
                strip *= ease(.24,.41,t)*(1.-ease(.69,.94,t))
                c = c.lerp(pigment('E9D39D'),.79*strip)
            if X<.01:
                c = c*1.7
            if .054<X<.065:
                c = c*.64
            if X>.94:
                c = c.lerp(pigment('CBB073'),.41*ease(-4.,7.,p.z))
            if name in TORN or scrap:
                cut = .69+.46*sin(8*x+phase)+.35*sin(4*x+2*phase)+.25*x
                b -= d*cut*(t**7)*min(2.,.044*length)
                if name in BRUISED:
                    c = c.lerp(pigment('4F2A20'),ease(.855,.958,t+.016*x)*(.81+.18*x))
                if name in TORN and i==n and sgn<0:
                    frays.append((b,x))
            part.vertex(b,c,(.53*width*x,t*length*.061,phase),i if attach is None else attach)
    part.join(orig,len(rim),len(guide),ribbon=True)
    if name in SPLITS:
        site,offsets,width,rot,tw,tint,rag = SPLITS[name]
        split_skin(part,round(n*site),offsets,width,rot,tw,tint,n=16,rag=rag)
    if frays:
        # A few pale vascular threads survive the torn end of the blade.
        for a,x in rng.sample(frays,FRAYS[name]):
            l = rng.uniform(1.16,5.48)*(1. if not part.root else .63)
            tip = a+d*l+(u*x+rng.uniform(-.86,.7)*v)*l*.48
            curl = a.lerp(tip,.62)+rng.uniform(-.33,.48)*v
            thread = path([a-d*.16+v*.042,curl,tip],6)
            tube(part,thread,lambda q:.129-.102*q,
                 lambda q:pigment('78503C').lerp(pigment('D4B47D'),q),5,n,.63)
    if name==STRIPPED:
        i = round(.56*n)
        a = guide[i]
        remnant = path([a,a+V((-1,-1.8,.6)),a+V((-1.5,-4,2.7)),a+V((-.2,-5,3.3))],9)
        tube(part,remnant,lambda q:.224-.196*q,
             lambda q:pigment('BE915F').lerp(pigment('95704E'),q),6,i,.46)


# Guides through the midribs. The irregularities in these drawings are shared
# by all their poses. (label, tint, width, initial roll, twist, bend, lag, yaw, stations)
OUTER = (
    # A flag leaf folding over itself at the third node.
    ('Reed','8C7751',2.76,-.79,3.17,.137,3.35,-.148,
     [(0,0,31),(.51,.6,35.1),(2.7,-.21,40.3),(5.3,-1.4,45.5),(8.1,-2.2,50.9),
      (11.1,-3.4,54.55),(12.8,-5.4,55.18),(15.1,-7.1,56.3),
      (17.4,-8.3,56.72),(18.87,-8.6,55.4),(19.85,-9.6,52.48),
      (22.84,-11.8,49.3),(26.61,-14.4,47.25),(28.63,-15.89,45.3),
      (29.6,-19.5,41.36),(29.33,-21.4,38.7)]),
    # Bow away from the lens. At peak load the last centimetre of the
    # blade casts a narrow shadow across the far bank of the stripe.
    ('Drought','8D7A59',2.44,1.68,-4.18,.134,1.59,-.135,
     [(3,2,-14),(5,3,1),(10,6,10.5),(18,8,16.7),(27,9,20.1),(38,13,22.4),
      (44,15.6,22.8),(53.8,19.6,22.24),(56.,21.6,22.65),(58.1,23.,19.76),
      (62,24.6,17.9),(68,30.3,13.7),
      (74,36.8,10.85),(79.8,42.5,10.24),(86.3,48.8,10.45),(92.4,51.,12.9)]),
    ('Frost','9D9070',2.39,-.71,2.44,.209,.36,.052,
     [(-1,-1,-14),(-1.7,-2,0),(-4,-3,17),(-7.6,-3.6,30),(-10.2,-3.1,38),
      (-10.54,-2.4,41.9),(-11.2,-1.6,43.7),(-14.3,.2,44.4),(-16.7,3,46.7),(-20.8,6,47.4)]),
    ('Haze','7F764A',1.72,1.92,-.71,.175,1.43,-.031,
     [(-1,3,-14),(-2,6,3),(-6,12,7),(-9,19,8.4),(-12,26,9.4),(-12.6,32,10.95)]),
    ('Near','8C855F',2.52,.65,-3.38,.242,2.34,.074,
     [(1,-4,-14),(1.6,-6,1),(1.4,-12,15),(.6,-21,23.6),(-.2,-28,28.8),
      (-.85,-36.8,31.6),(-2.3,-40.9,32.3),(-2.89,-44.7,33.7),
      (-2.74,-49.2,34.37),(-3.53,-55.8,36.46),
      (-5.1,-59.8,37.25),(-6.8,-62.9,38.1)]),
    # Kink, not a uniform arch. The last centimetre just clears the paint.
    ('Across','AD885C',2.25,.62,2.14,.025,1.2,.093,
     [(4,-2,-14),(5,-1,1),(8,-2,7),(10,-1,8.2),(14,1,6.4),
      (24,8,6.8),(38,18,5.6),(48,22,3.61),(62,24,2.72)]),
    ('Spent','897454',2.16,.56,-2.2,.075,.6,.12,
     [(-3,-5,-14),(-4,-8,1),(-6,-10,7),(-10,-12,10.8),(-17,-16,7),
      (-22,-21,4.2),(-28,-28,5),(-33,-30,9)]),
)

BASAL = (
    ('Heart','879A48',3.22,-.82,1.67,.31,.85,-.04,
     [(-1,-5,-14),(-2.5,-7,1),(-8,-12,10.3),(-12,-15,13.8),(-21,-18,18.1),
      (-26,-21,19.9),(-30.1,-23,20.8)]),
    ('Bud','75704D',1.44,.85,-1.9,.32,.6,.10,
     [(2,-1,-14),(3,-2,1),(6,-5,8),(10,-10,13),(12,-14,14.7),(13,-16,15.1)]),
)

SMALL = (
  (
    ('Stubble','998A65',1.85,-.11,1.29,.24,1.45,.01,
     [(-1,0,-14),(-1,-1,2),(-.5,-2,5),(-1.3,-3.5,9.),(-3.6,-4.9,11.1)]),
    ('Drop','88724D',1.54,-.36,-1.3,.18,2.1,-.06,
     [(1,2,-14),(2,4,3),(6,8,9.2),(7,14,12.5),(6.2,18,13.8),(4.5,19.8,14.7)]),
    ('Fan','8A8043',1.95,-.56,-1.25,.21,2.3,-.11,
     [(-2,-1,-14),(-3,-2,0),(-5,1,3.7),(-5.8,3.,5.7),(-6.6,3.5,6.),(-8,5,5.8)]),
    ('Tuft','908555',1.45,-.11,-1.63,.34,1.6,.04,
     [(1,-2,-14),(1.4,-3,0),(4,-4,6.),(10.7,-6,12.),(13.3,-7,16.6),(14.,-8,20.1),(17.1,-8.4,22.2)]),
    ('Burr','746638',2.06,.19,-1.31,.09,2.45,.26,
     [(2,0,-14),(3,0,2),(6,-2,3.5),(8,-5,4.1),(9.4,-11,3.),(11.1,-13,2.9)]),
  ),(
    ('Nick','7F633F',1.54,.22,-1.75,.126,2.,.1,
     [(-1,-1,-14),(-2,-3,2),(-1,-4,10),(2,-6,14)]),
    ('Wick','896D46',1.15,.32,.98,.12,2.25,-.03,
     [(0,0,-14),(3,1,0),(7,1,5),(10,4,6.1)]),
    ('Thread','604B36',.97,-1.4,2.3,.095,3.,0.,
     [(-3,0,-14),(-4,3,1),(-4.5,7,6.8)]),
  )
)


def leaves(world,stem):
    # Keep one mesh per blade so each tip can have its own wind response.
    groups = (OUTER,BASAL,*SMALL)
    idx = 0
    for k,(root,items,count) in enumerate(zip((0,0,1,2),groups,(N_OUTER,N_NEW,*N_SMALL))):
        for name,colour,w,r,tw,theta,lag,yaw,pts in items[:count]:
            idx += 1
            anchor = None
            if name=='Reed':
                ix = next(i for i,p in enumerate(stem.guide) if p.z>=pts[0][2])
                anchor = (stem,ix)
                pts = [stem.guide[ix],*pts[1:]]
            rows = (58,33,21,14)[k]
            if name in ('Haze','Bud'):
                rows -= 12
            if name in ('Across','Spent'):
                rows -= 12
            if name=='Drought':
                rows += 15
            if name in TORN or name in CREASED or name=='Reed':
                rows += 10
            guide = path(pts,rows)
            part = Piece(name,root,guide,anchor)
            leaf_skin(part,guide,w,r,tw,colour,idx,new=(items is BASAL))
            mat = 'Living' if name==FRESH else 'Straw'
            if name in ('Near','Frost','Drop'):
                mat = 'Dry'
            part.mesh(world,mat,(idx,theta,lag,yaw,.29 if root==0 else .18))


def glume(stem,ix,points,out,width,shade,scale,ragged=False):
    """Concave translucent boat of chaff, with a raised central vein.
    Width in this drawing is the open width, measured lip to lip.
    """
    start = len(stem.verts)
    p,_,r = points
    side = (r-p).normalized().cross(out).normalized()
    outer = side.cross((r-p).normalized())
    guide = path(points,9)
    ring = ((-1,-1),(-.65,-1),(-.1,-1),(0,-1),(.1,-1),(.65,-1),(1,-1),
            (1,1),(.67,1),(0,1),(-.67,1),(-1,1))
    for i,loc in enumerate(guide):
        t = i/(len(guide)-1)
        w = width*.5*(.064+sin(pi*t**.75)**.77)
        keel = pigment('724832').lerp(shade,t**.64)
        for x,sgn in ring:
            lip = abs(x)**1.55
            h = (.18+.65*t)*lip + .07*abs(x)
            v = loc+w*(x*side+h*outer)-sgn*min(.032,.21*w)*outer
            colour = keel.lerp(pigment('EBD7A6'),.41*lip+.13*scale)
            # The chaff at the exposed tip is bleached almost through.
            pale = ease(.61,.947,scale)*ease(.23,.87,t)
            colour = colour.lerp(pigment('E9D5A4'),.56*pale)
            if ragged:
                # Empty papery boats turn back along a lengthwise seam.
                # Stagger the break across the edge, leaving the rib intact.
                v += (outer*.33*x+side*.27*x*x)*t**3
                v -= (r-p)*.19*lip*t**4*(1.+.72*x)
                colour = colour.lerp(pigment('D6B885'),.56*t)
            if x==0:
                colour *= .74
            thin = (.13+.21*t+.24*lip)*(.63 if not ragged else 1.)
            stem.vertex(v,colour,(x*.95,t*.27,scale),ix,1.-thin)
    stem.join(start,len(ring),len(guide))
    if ragged:
        amp = .31 if scale>.53 else -.46
        stem.free.append((start,len(ring),guide,ix,amp))
    return guide[-2]


def seed_ear(stem):
    """Uneven spikelets up a jointed rachis. Even the five empty sites
    keep the broken pedicel and a fragment of glume."""
    rng = Random(EAR_SEED)
    awns = []
    late = len(stem.guide)-1
    first = next(i for i,p in enumerate(stem.guide) if p.z>=66.)
    for k in range(N_SITES):
        t = k/(N_SITES-1)
        ix = round(first+(late-first-3)*t**.88)
        p = stem.guide[ix]
        along = (stem.guide[ix+1]-stem.guide[ix-1]).normalized()
        a = 2.79*k+.31+rng.uniform(-.46,.69)
        a += {5:.55,9:.21,13:-.16}.get(k,0.)
        out = V((cos(a),sin(a),0.))
        out = (out-along*out.dot(along)).normalized()
        flare = rng.uniform(2.72,5.12)*(1.15-.68*t)
        height = rng.uniform(4.64,7.35)*(1.13-.34*t)
        spread,length,fullness = RIPENESS.get(k,(1.,1.,1.))
        flare *= spread
        height *= length
        twig = p+along*(.11*height)+out*(.274*flare)
        if k in EMPTY_SITES:
            twig = p.lerp(twig,.67)
        # Flared pedicels at the outer and most exposed spikelets.
        neck = .38 if k in (1,8,9,12) else .273
        tube(stem,[p,(p+twig)*.5+out*.12,twig],lambda s:neck-.04*s,
             lambda s:pigment('775037').lerp(pigment('926745'),s),7,ix)
        if k in EMPTY_SITES:
            for j,(extent,width) in enumerate(HULLS[k]):
                reach = out*(1.-.95*j)+along.cross(out)*(.48 if k in (4,7,15) else -.22)
                # Empty cases have lost the stiffening grain. The middle
                # one opens towards the light and the next one hangs back.
                if k==7 and not j:
                    reach = V((-.88,-.72,-.15))
                elif k==10:
                    reach = V((-.79,.48,-.06))
                elif k==15:
                    reach = V((.51,.52,-.52))
                sag = {3:-.24,4:-.07,7:1.17,10:.68,15:1.10}[k]
                fold = reach*(.79 if k!=7 else 1.52)+along*(.46*extent)
                tip = twig+along*extent+reach*(.76*extent)-Z*sag
                if k==7 and not j:
                    tip += V((-2.51,.74,-.25))
                glume(stem,ix,[twig,twig+fold,tip],out if j==0 else -out,
                      width,pigment('CCA778'),t,ragged=True)
            continue
        if k in (0,1,2,8,9,13):
            glume(stem,ix,[p,twig,twig+along*2.45+out*.33],out,1.18,pigment('A27D50'),t)
        if k==0:
            bract = path([twig,twig+out*1.28+along*1.3,twig+out*3.3+along*1.7,
                          twig+out*4.3+along*.28],23)
            leaf_skin(stem,bract,1.29,a-1.,2.3,'B79B71',57,attach=ix,scrap=True)
        tip = p+along*height+out*flare
        if k==9:
            tip += V((1.18,-.46,-1.17))
        elif k==13:
            tip += V((.74,-.12,-1.24))
        bowl = twig.lerp(tip,.38) + out*.26
        seed = path([twig,bowl,twig.lerp(tip,.83)],8)
        r = rng.uniform(.445,.686)*fullness
        coat = pigment(rng.choice(('967652','A47649','886645','C29C65','A3794C')))
        tube(stem,seed,lambda s:r*(.085+sin(pi*s**.78)**.8),
             lambda s:coat.lerp(pigment('BD975D'),s*.6),8,ix,.82,a)
        # The papery valves part by unequal amounts.
        split = {0:2.3,6:1.34,8:1.6,12:1.21,13:1.91}.get(k,.41)
        windward = twig.lerp(tip,.47)-out*(r-.18)
        glume(stem,ix,[twig,windward,tip-out*split],out,r*1.97,pigment('BB9462'),t)
        rim = tip+out*.34+along*.43
        if k in (0,2,8,14):
            rim += out*(1.03 if k==2 else .54)+along*(.41 if k==14 else 1.23)
        seat = glume(stem,ix,[twig,bowl+out*r,rim],-out,
                     r*1.76,pigment('C9A871'),t)
        if k in BARBS:
            awns.append((ix,rim,along,out,seat))
    return awns


def seed_barbs(world,stem,awns):
    """A little independent flex past each valve and a longer response lag."""
    for j,(ix,p,d,out,foot) in enumerate(awns):
        s = (.92,1.02,.99)[j]
        end = p+s*(d*(8.1,6.8,9.1)[j]+out*(4.15,6.4,3.1)[j])
        # Seat the butt inside the last valve, including after its swivel.
        shoulder = p.lerp(end,.66)+out*(.47,.51,-.32)[j]
        kink = p.lerp(end,.85)+out*(.14,-.16,.33)[j]
        guide = path([foot,p,p+d*2.6+out*1.18,shoulder,kink,end],14)
        cord = Piece('Awn_%02d'%(j+1),0,guide,(stem,ix))
        tube(cord,guide,lambda t:.224-.175*t**1.26,
             lambda t:pigment('AE905E').lerp(pigment('E7D49D'),ease(.09,.83,t)),6)
        cord.mesh(world,'Chaff',(53+j,(.39,.25,.44)[j],(2.15,3.22,4.68)[j],
                                 (.27,-.17,-.085)[j],.06))


def sheaths(stem):
    """Overlapping papery stock ending at three different collars."""
    for j,(level,a) in enumerate(((9,.64),(18,3.7),(31,-1.14))[:N_SHEATHS]):
        ix = next(i for i,p in enumerate(stem.guide) if p.z>=level)
        first = 1 if j==0 else next(i for i,p in enumerate(stem.guide) if p.z>=level-15)
        guide = stem.guide[first:ix+1]
        start = len(stem.verts)
        sides = 14
        for i,(p,(d,u,v)) in enumerate(zip(guide,frames(guide))):
            t = i/(len(guide)-1)
            radius = .875-.057*j+.25*t**3
            for k in range(sides):
                b = k*2.*pi/sides
                s = u*cos(b+a)+v*sin(b+a)
                q = p+s*(radius+.09*cos(3*b)+.16*sin(2*b+.4*j)*t*t)
                if not j:
                    q += s*(1.34*(1.-ease(-10.5,3.7,p.z)))
                q += (s*.45+d*2.1)*max(cos(b),0.)**4*t**6
                q += (s*.26+d*.46)*sin(5*b+2*j)*t**5
                col = pigment('644131').lerp(pigment('B9996A'),.5*t+.17*sin(2*b)+.16)
                col *= .53+.47*ease(-7.,7.,p.z)
                # Hollow sheaths can overlap three times. Transmit the
                # raking sun through the thin dry lips into this shadow.
                whitening = ease(.24,.88,t)*(.52+.39*cos(b+.85*j))
                col = col.lerp(pigment('D0B080'),.81*whitening)
                opacity = .69-.21*whitening-.085*ease(.7,1.,t)
                stem.vertex(q,col,(s.x,s.y,p.z*.06),i+first,opacity)
        stem.join(start,sides,len(guide))
        # The thin split lip of an older sheath catches one edge of sun.
        iv = max(0,ix-3)
        d = V((cos(a+.69),sin(a+.69),0.))
        p = stem.guide[iv]+d*(.71+.08*j)
        q = p+Z*3.1+d*.86
        outer = p+Z*(4.56+.72*j)+d*(1.32+j*.14)
        tube(stem,path([p,q,outer],11),lambda t:.29-.24*t,
             lambda t:pigment('916438').lerp(pigment('E3CB90'),t),7,iv,.52,a)
        # A loose shaving, or a fringe sticking out above the rolled rim.
        peel = (
            [(.27,-1.19,.17),(1.62,-1.67,2.15),(3.12,-2.51,3.67),(3.6,-3.1,5.21)],
            [(-.72,-.92,1.1),(-1.6,-1.05,3.71),(-1.43,-2.48,5.9),(-2.54,-2.8,6.5)],
            [(.63,-.74,1.7),(1.31,-1.28,4.84),(2.53,-1.54,6.65),
             (4.43,-2.09,7.93),(5.43,-2.49,7.34)])[j]
        split_skin(stem,max(0,ix-6),peel,(1.44,1.12,1.24)[j],a*.7,1.2-j,
                   ('8B6547','AD8958','BC9B66')[j],rag=.49)
        if j==2:  # the large folded flag leaf starts here
            continue
        spur = stem.guide[ix]
        out = V((cos(a),sin(a),0.))
        end = spur+out*(3.+j)+Z*(3+j)
        husk = path([spur,spur+out*1.3+Z*2.,end,end+out*3.3-Z*(.7+j)],16)
        leaf_skin(stem,husk,1.46,a,.81,'B79868',64+j,attach=ix,scrap=True)


def skirt(stem):
    # Old sheath splits around the new growth. The first millimetres are
    # held by the silt, and the far skirt catches the western light.
    neck = next(i for i,p in enumerate(stem.guide) if p.z>=-3.2)
    split_skin(stem,neck, [(-1.,-.74,1.59),(-2.7,-1.62,5.9),(-4.7,-1.58,6.2),
                          (-5.73,.54,4.31),(-8.51,1.64,2.87),(-10.95,2.88,2.16)],
               1.87,-.13,2.28,'C1A276',21,.57)
    split_skin(stem,neck,[(1.23,-1.79,.65),(2.41,-2.83,3.27),(5.06,-4.4,6.24),
                         (8.93,-6.27,4.64),(11.8,-7.6,4.31),(12.97,-6.61,3.64)],
               1.50,1.45,-2.86,'997551',22,.28)
    # Bleached low strip doubles back against the joint under the green leaf.
    split_skin(stem,neck,[(-1.65,-1.2,-.24),(-2.96,-2.46,-1.59),(-2.54,-5.64,-2.45),
                          (-.36,-7.43,-2.1),(2.4,-8.16,-2.61),(4.79,-10.64,-3.78),
                          (6.94,-11.5,-6.68),(7.1,-11.32,-10.45)],
               2.12,.73,2.22,'CCA674',22,.48)
    split_skin(stem,neck,[(.38,-1.15,.37),(.65,-3.18,3.12),
                          (.56,-6.64,5.07),(1.13,-8.86,4.5),
                          (1.96,-10.72,2.2),(1.42,-14.82,1.35),(.86,-15.9,1.76)],
               1.36,1.93,-2.76,'A38763',18,.43)


def ligule(stem):
    """Ragged filaments around the knot where a leaf has come away."""
    rng = Random(LIGULE_SEED)
    k = next(i for i,p in enumerate(stem.guide) if p.z>=47.)
    p = stem.guide[k]
    d = (stem.guide[k+1]-stem.guide[k-1]).normalized()
    split_skin(stem,k,[(-.63,-.42,.58),(-1.45,-.68,1.47),
                      (-2.81,-.48,1.87),(-3.49,-.31,1.53)],.82,-.19,1.33,'986C3D',10,.48)
    for _ in range(N_LIGULE_THREADS):
        a = -2.84+rng.uniform(-1.36,1.04)
        out = V((cos(a),sin(a),0.))
        base_pt = p+out*.49
        first = base_pt+d*.76+out*rng.uniform(.36,.66)
        tip = base_pt+d*rng.uniform(1.1,2.46)+out*rng.uniform(.64,1.34)
        tube(stem,path([base_pt,first,tip],6),lambda t:.105-.079*t,
             lambda t:pigment('937347').lerp(pigment('CFBF95'),t),5,k,.69,a)


def dust_at_nodes(stem):
    rng = Random(DUST_SEED)
    for z,angle,rad in ((9.,-1.1,1.),(31.,-2.3,.87),(47.,-1.87,.68))[:N_DUST]:
        i = next(i for i,p in enumerate(stem.guide) if p.z>=z)
        p = stem.guide[i]
        for _ in range(N_CLUMPS_PER_NODE):
            a = angle+rng.uniform(-.87,.59)
            w = rng.uniform(.20,.48)
            u = p+V((rad*cos(a),rad*sin(a),rng.uniform(-.49,.18)))
            colour = pigment(rng.choice(('82533C','BD936B','916248')))
            tube(stem,[u-Z*w*.84,u+V((.07,0,0)),u+Z*w],
                 lambda t:w*(.43+.62*sin(pi*t)),lambda t:colour,5,i,.89)


def stalk(world):
    curve = path([(0,0,-15),(0,0,-2),(-.75,0,11),(-1.76,.2,18),(-1.8,.61,29),
                  (-1.45,.84,32),(.45,1.,47.5),(.42,.97,50.),(2.4,.11,65),
                  (6.2,-.32,76),(11.,-.4,85.5),(12.8,-.8,89.),(16.7,-2.,94.4)],143)
    main = Piece('Culm',0,curve)

    knots = [next(i for i,p in enumerate(curve) if p.z>=z)/(len(curve)-1)
             for z in (9.,18.,31.,47.,66.)]

    def r(t):
        collar = sum(exp(-((t-q)/.0091)**2) for q in knots)
        return .699-.225*t-.264*ease(.795,1.,t)+.209*collar

    def col(t):
        straw = pigment('7E723D').lerp(pigment('C2A56E'),t)
        collar = sum(exp(-((t-q+.0054)/.0085)**2) for q in knots)
        pale = sum(exp(-((t-q-.009)/.0083)**2) for q in knots)
        straw = straw.lerp(pigment('693D2A'),.75*collar).lerp(pigment('CCAE77'),.88*pale)
        return pigment('60472C').lerp(straw,ease(0.,.19,t))

    tube(main,curve,r,col,13)
    sheaths(main)
    skirt(main)
    ligule(main)
    dust_at_nodes(main)
    awns = seed_ear(main)
    main.mesh(world,'Chaff',(0,.369,0.,0.,.12))
    seed_barbs(world,main,awns)
    return main


def spent_stalk(world):
    curve = path([(3,6,-15),(3,9,0),(8,15,14),(10,20,19.1),(12,22,21.3),
                  (17,23,18),(28,29,12.5),(39,31,11.8)],38)
    spent = Piece('BentStalk',0,curve)
    tube(spent,curve,lambda t:.46-.29*t,lambda t:pigment('84643E'),8)
    tip = curve[-1]
    tube(spent,path([tip,tip+V((1.3,-1,-.32)),tip+V((3.6,-2,-.26))],6),
         lambda t:.068+.4*sin(pi*t),lambda t:pigment('AF825B'),8,len(curve)-1,.52)
    spent.mesh(world,'Chaff',(25,.21,1.9,-.07,.38))


def fibres(world):
    rng = Random(FIBRE_SEED)
    part = Piece('Fibres',0)
    for j in range(N_FIBRES):
        sgn = 1 if j%2==0 else -1
        a = V((sgn*rng.uniform(0.2,3),rng.uniform(-4,4),-15.))
        b = V((sgn*rng.uniform(5,8),rng.uniform(-12,12),-11.))
        c = V((sgn*rng.uniform(6,9),rng.uniform(-12,12),-14.5))
        if j==3:
            guide = path([a,(-2.6,-4.4,-5.3),(-4.3,-9.8,-3.62),
                          (-6.8,-10.42,-4.53),(-9.,-9.23,-7.71),c],18)
        elif j==4:
            guide = path([a,(1.92,-5.78,-9.56),(2.21,-8.49,-8.11),
                          (4.24,-8.54,-6.77),(4.94,-8.05,-7.69),
                          (5.82,-8.71,-9.32),(6.44,-9.27,-12.69),c],20)
        else:
            guide = path([a,a+Z*(6.+j*1.55),b,c],12)
        tube(part,guide,lambda t:(.278 if j>2 else .201)-.115*t,
             lambda t:pigment('644D30').lerp(pigment('CFAD75'),sin(pi*t)**.82),5)
    part.mesh(world,'Spent')


def litter(world):
    # A split scrap pinched against the seal crosses the upright stems.
    # The last collapsed sheath is bleached on its exposed outer face.
    # It doubles back across the stem with both ends buried in the silt.
    scraps = Piece('Trapped',0)
    for j,pts in enumerate((
        [(-3,-6,-14),(-5.1,-9.3,-7.6),(-6.6,-14.6,-4.3),(-8.5,-17.,-3.19),
         (-9.1,-18.7,-.78),(-9.44,-20.74,.56),(-9.18,-22.5,1.39),(-8.7,-25.,.61)],
        [(-5.,-8.,-14),(-5.,-9.2,-5.5),(-4.1,-11.7,-1.),(-2.4,-13.,1.2),
         (-.2,-13.5,2.3),(2.6,-13.,3.6),(3.5,-12.8,4.8),(5.2,-13.5,5.47),
         (7.1,-15.4,5.1)],
        [(-2,6,-14),(-4,11,-6),(0,16,-5),(3,22,-9)],
        [(-7,-6,-14),(-9.02,-9.14,-10.21),(-9.53,-12.2,-8.75),
         (-8.12,-14.32,-8.24),(-6.49,-15.62,-7.41),(-3.76,-16.52,-5.63),
         (-1.33,-17.09,-5.28),(-.62,-17.92,-5.44),(.79,-18.48,-7.29),
         (1.43,-20.07,-7.69),(3.35,-22.81,-8.75),(3.88,-23.61,-12.56)],
    )[:N_SCRAPS]):
        scraps.guide = path(pts,(23,26,13,21)[j])
        leaf_skin(scraps,scraps.guide,(2.47,2.8,2.77,3.36)[j],
                  (1.5,-.91,.8,-1.14)[j],(-3.9,2.51,-.7,3.68)[j],
                  ('BDA26E','AA9256','695133','E4B77F')[j],80+j,scrap=True)
        if j==1:
            # One loose end still pinched at a fold in the trapped scrap.
            ix = min(range(len(scraps.guide)),key=lambda i:(scraps.guide[i]-V(pts[3])).length)
            split_skin(scraps,ix,[(2.22,-2.22,.9),(3.32,-4.18,1.36),
                                  (3.38,-5.4,.81),(4.28,-6.31,-.98),
                                  (6.79,-6.67,-1.36),(7.6,-7.2,-2.08)],
                       1.94,-.76,1.37,'A08562',19,.55)
    scraps.mesh(world,'Dry')


def build():
    collection = bpy.data.collections.new('WEEDS')
    bpy.context.scene.collection.children.link(collection)
    materials = {
        'Straw':tissue('Straw',.222,.615),
        'Living':tissue('Living',.219,.59),
        'Chaff':tissue('Chaff',.177,.65),
        'Spent':tissue('Spent',.104,.798),
        'Dry':tissue('Dry',.22,.724),
    }
    world = collection,materials
    stem = stalk(world)
    leaves(world,stem)
    spent_stalk(world)
    fibres(world)
    litter(world)
