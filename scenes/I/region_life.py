"""Fort-Lamy, 1973. The short grey breath when the rear truck takes the ground.

All distances are in level runway metres. +X is aft. Time on all objects and
material nodes is landing frame F, shifted by base.sync at assembly. No caches.
"""
from math import exp, sin, cos, pi, sqrt
import random

import bpy
from mathutils import Vector
import base

SEED = 376113
TRUCKS = ('S','P')
AXLES = ('A','F')
SLIP_FRAMES = {'A':7.2, 'F':6.8}          # shared rig's spin-up clock
REAR_DENSITY, FORE_DENSITY = 5.76, 3.22
SMOKE_TINT = (.86, .916, .994, 1.)
DRAG_TAU, PEEL_SPEED = .085, 7.8          # seconds, m/s behind heel
DISSIPATE = 26                             # frames after first slip
STEP_RATE = .70
FRONT_LIMIT = base.PITCH-.113
# The last of the weaker fore feed threads the gap, dying behind the
# rear wheels just over one frame after it leaves the front footprint.
FEED_END = base.FRONT-base.REAR+SLIP_FRAMES['F']+1.
# A trace follows the longer, recirculating path around the cheek of
# the aft tyre. Its source is the same brief fore slip, never a new burn.
CLEAR = FEED_END+2.22
ROLLERS = ((.085,.91,2.71,1.84,3.36), (-1.17,.738,2.1,1.68,3.95))
FLAKES = 24
LOW_SKIPS = 4
# A few crumbs shed from the very edge of the inboard tread with a
# component of the velocity of the turning rubber. Frame delays from slip.
SHOULDER_SHEDS = {4:1.52, 8:3.21, 9:3.62, 11:5.35, 12:1.46,
                  13:2.54, 16:4.43, 20:5.76}
# Three flecks knocked sideways off the wearing surface.
# Delay in frames, residual slip, lateral, vertical velocity, horizontal
# drag time. The others mostly vanish into the tyre shadow.
LOOSE_CHIPS = {7: (3.53, .84, 4.35, 2.26, .58),
               17: (4.12, 1.74, 9.54, 1.75, .47),
               19: (1.29, 6.33, 1.6, 2.85, .484)}
STREAMS = base.OUTLETS
SHEAR_LENGTH = 84.
MIX_START = 4.0
MIX_END = 11.5
AIR_STRENGTH = .00442
MIRAGE_STRENGTH = .0037
POCKETS = {'P':((14.5,.32,5.9),(29.,-.28,3.74)), 'S':((36.7,.56,7.1),)}
PHASE_SPEED = 33.             # motion of resolved large-scale structures in m/s
RIPPLE_PERIOD = {'P':22.7,'S':28.5}  # distance between crests in metres
FMAX = 386


def _mesh(name, verts, faces, mat, parent=None):
    me = bpy.data.meshes.new('LIFE_'+name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(me.name, me)
    bpy.data.collections['LIFE'].objects.link(ob)
    ob.parent = parent or base.level()
    if mat:
        me.materials.append(mat)
    return ob


def _animate(ob, prop, samples):
    """Key a 3-vector with linear segments. base._keys registers with sync."""
    for axis in range(3):
        base._keys(ob, prop, axis, [(f,v[axis]) for f,v in samples])


def _window(ob, first, last):
    for f, hide in ((first-1,True),(first,False),(last,False),(last+1,True)):
        ob.hide_render = hide
        ob.keyframe_insert(data_path='hide_render', frame=f)
    for fc in ob.animation_data.action.fcurves:
        if fc.data_path == 'hide_render':
            for k in fc.keyframe_points:
                k.interpolation = 'CONSTANT'
    base.sync(ob)


class Field:
    """Small helpers for constructing native shader math and keyed offsets."""
    def __init__(self, name):
        self.mat = bpy.data.materials.new('LIFE_'+name)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.cols = {}

    def wire(self, src, dst):
        if isinstance(src, bpy.types.NodeSocket):
            self.nt.links.new(src, dst)
        elif src is not None:
            dst.default_value = src

    def node(self, kind, *args, label='', **props):
        n = self.nt.nodes.new('ShaderNode'+kind)
        for k,v in props.items():
            setattr(n,k,v)
        if label:
            n.label = n.name = label
        x = max((int(a.node.location.x)+210 for a in args if isinstance(a,bpy.types.NodeSocket)), default=0)
        n.location = (x,self.cols.get(x,0))
        self.cols[x] = int(n.location.y) - (440 if kind=='TexNoise' else 250)
        for k,a in enumerate(args):
            self.wire(a,n.inputs[k])
        return n

    def v(self, op, *args):
        return self.node('VectorMath',*args,operation=op).outputs[0]

    def m(self, op, *args, clamp=False):
        return self.node('Math',*args,operation=op,use_clamp=clamp).outputs[0]

    def add(self,a,b): return self.m('ADD',a,b)
    def mul(self,a,b): return self.m('MULTIPLY',a,b)
    def sub(self,a,b): return self.m('SUBTRACT',a,b)
    def div(self,a,b): return self.m('DIVIDE',a,b)
    def mad(self,a,b,c): return self.m('MULTIPLY_ADD',a,b,c)
    def sq(self,a): return self.mul(a,a)
    def abs(self,a): return self.m('ABSOLUTE',a)
    def xyz(self,*a): return self.node('CombineXYZ',*a).outputs[0]
    def ease(self,v,a,b):
        return self.node('MapRange',v,a,b,0.,1.,interpolation_type='SMOOTHSTEP').outputs[0]

    def noise(self, v, scale, detail, rough=.55, label=''):
        n = self.node('TexNoise',v,label=label,noise_dimensions='3D')
        for k,a in (('Scale',scale),('Detail',detail),('Roughness',rough)):
            self.wire(a,n.inputs[k])
        return n.outputs

    def value(self, label, points):
        socket = self.node('Value',label=label).outputs[0]
        base._keys(self.nt,socket.path_from_id('default_value'),0,points)
        self.nt.animation_data.action.name = self.mat.name+"_Flow"
        return socket

    def output(self,socket, volume=False):
        self.node('OutputMaterial',None if volume else socket,socket if volume else None)
        return self.mat


# --- Rolling tyre wake -----------------------------------------------------

def _behind(f0, age):
    """Each hot packet is momentarily entrained by the tyre.
    Vrel(t) = Vair - (Vair-u) / (1+t/tau)^2. Ends up in the ambient wind."""
    V = base.speed(f0)+base.WIND[0]
    return age*(V*age+PEEL_SPEED*DRAG_TAU)/(age+DRAG_TAU)


def _age(g, x, stamp):
    """Invert the packet trajectory continuously inside the volume."""
    u = g.sub(x,PEEL_SPEED*DRAG_TAU)
    v = base.speed(stamp)+base.WIND[0]
    root = g.m('SQRT',g.mad(x,4*v*DRAG_TAU,g.sq(u)))
    return g.mul(g.add(u,root),.5/v)


def _bounds(f, wheel, start, duration):
    """Position of first and last parcels from actual contact stations.
    Keep the volume tight and travel WITH the air once slip stops."""
    def position(birth):
        t = max(0., (f-birth)/base.FPS)
        p = base.contact(birth, wheel)
        # Advance relative to the field. Recover ambient wind speed
        # once clear of the rapidly spinning heel.
        p.x += _behind(birth,t)-base.speed(birth)*t
        p.y += base.WIND[1]*t
        return p.x+base.travel(f)+base.drift(f), p.y
    a,b = position(min(f,start+duration))
    c,d = position(min(f,start))
    dt = max(0.,(f-start)/base.FPS)
    z = base.surface(f)
    heel = base.contact(f,wheel).x+base.travel(f)+base.drift(f)
    mid = base.MAINS[wheel[0]]
    y = mid + (b+d)*.5 - base.CONTACT_Y[wheel[0]+wheel[-1]]
    loc = (a-.065,y,z+base.RUBBER_Z+.0004)
    height = .41+1.13*(1.-exp(-dt/.152))+.88*dt
    size = (max(.12,c-a+.29),.93+.76*dt,height)
    if wheel.split('.')[1]=='F':
        # The rear pair breaks the thin ribbon into its own turbulent wake.
        loc = (heel-.045,mid,z+base.RUBBER_Z+.0004)
        size = (min(FRONT_LIMIT,size[0]),.963,.465)
    return loc, size, (loc[0]-heel,loc[1]-mid,loc[2]-z)


def _shedding_layer(g,x,z,edge,clock,beat,aft):
    """Fold a near-wall sheet into the low pressure behind the tyre.

    Two short-lived shear vortices pass over the squeezed layer as slip
    decays. Inverse-map their cross sections to follow the same wisps
    around the vortex, in metres, before sampling the thin sheet. Its
    small tilt across the tread softens the rolls through their depth.
    """
    # The spinning aft cheek starts to carry the still-hot sheet up,
    # whereas the forward one is deflected back down between the axles.
    slope = g.mad(g.ease(clock,1.27,6.11),.121,.193) if aft else .122
    # Distance above a sloping sheet. The free edge lifts before the rest.
    w = g.mad(x,.051 if aft else .033,.012)
    skin = g.sub(z,g.mad(x,slope,.011))
    skin = g.div(skin,w)
    skin = g.mad(edge,.47,skin)
    skin = g.mad(beat,1.16,skin)
    # A relatively slow boundary layer in the lee of the rolling tread.
    # The recirculation speed is less than that in the stream above it.
    rolls = ((.257,1.02,.33,.88,3.97),(.341,4.38,.26,.51,4.46)) if aft else (
             (.30,.93,.26,.68,3.68),(.39,3.60,.19,.28,2.77))
    for vel,delay,radius,lift,turn in rolls:
        centre = g.mad(clock,vel,-vel*delay)
        dx = g.div(g.sub(x,centre),radius)
        dz = g.mul(g.sub(skin,lift),.395)
        r2 = g.mad(dx,dx,g.sq(dz))
        fade = g.ease(centre,.07,.37)
        angle = g.mul(g.mul(turn,fade),g.ease(r2,1.,.0))
        swept = g.mad(dx,g.m('SINE',angle),g.mul(dz,g.m('COSINE',angle)))
        skin = g.mad(swept,1/.395,lift)
    crest = g.ease(g.abs(skin),.92,.09)
    # A striation above and one below the sheet, pulling apart in the roll.
    fine = g.ease(g.abs(g.mad(beat,.44,g.sub(skin,1.35))),.35,.04)
    lower = g.ease(g.abs(g.mad(beat,.88,g.add(skin,1.28))),.42,.09)
    return g.mad(crest,3.56,g.mad(fine,1.63,g.mul(lower,1.18)))


def _heel_filaments(g, x, y, z, h, clock, updraft, aft, right):
    """Release at the inboard shoulder and the squeezed layer on the bed."""
    k = g.sub(g.mul(x,3.14),g.mul(clock,.86))
    strip = g.noise(g.xyz(k,g.mul(y,2.2),g.mul(z,12.)),1.42,2.45,.6,
                    'Under the shoulder')
    wrinkle = g.mad(strip[0],2.17,-1.085)
    beat = g.add(wrinkle,g.mad(updraft,1.14,-.57))
    yy = g.mad(x,.202,g.add(y,base.SPACING*.5+.183))
    edge = g.div(yy,g.mad(x,.098,.057))
    extent = g.mul(g.ease(x,1.46,.72),g.ease(g.abs(edge),1.5,.35))
    if right:
        film = _shedding_layer(g,x,z,edge,clock,beat,aft)
        if aft:
            # Just inboard of the aft tread, the second roll peels
            # a loose filament off the shoulder. Turn the lifted edge
            # back into older smoke as the air sweeps it downstream.
            centre = g.mad(clock,.164,-.423)
            path = g.sub(x,centre)
            dx = g.div(g.mad(edge,-.026,path),.190)
            lip = g.mad(x,.351,.073)
            dz = g.div(g.mad(edge,.016,g.sub(z,lip)),.105)
            r2 = g.mad(dx,dx,g.sq(dz))
            windup = g.mul(g.ease(clock,3.14,7.58),3.63)
            angle = g.mul(windup,g.ease(r2,1.16,0.))
            dist = g.mad(dx,g.m('SINE',angle),g.mul(dz,g.m('COSINE',angle)))
            dist = g.mad(beat,.293,dist)
            fibre = g.ease(g.abs(g.add(dist,.113)),.16,.027)
            fibre = g.mul(fibre,g.ease(g.abs(path),.385,.073))
            fibre = g.mul(fibre,g.ease(centre,.021,.589))
            film = g.mad(fibre,3.84,film)
        else:
            film = g.mul(film,.66)
    else:
        zz = g.sub(g.sub(z,.008),g.mul(x,.225 if aft else .163))
        pull = g.add(g.div(zz,h),beat)
        film = g.mul(g.ease(g.abs(pull),.43,.028),1.66)
    # The thin, faster tongue just above the pavement is first to tear.
    zz = g.div(g.sub(z,.018),g.mad(h,.118,.007))
    skimming = g.ease(g.abs(g.mad(beat,.93,zz)),.93,.07)
    lip = g.ease(g.abs(g.mad(beat,1.55,g.sub(zz,1.26))),.454,.042)
    skimming = g.mad(lip,.74,skimming)
    gaps = g.mad(g.ease(strip[0],.402,.566),2.13,.067)
    return g.mul(extent,g.mad(skimming,gaps,film))


def _rolled_height(g, slip, age, t, height, lateral, aft, right):
    """Inverse flow through a pair of shear eddies shed at unequal times.
    The new smoke is wound over the denser lamina below. Spanwise tilt
    makes the two rollers break at different points along the footprint.
    The texture is pulled through this field as well as the density."""
    clock = g.mad(t,-.485,g.mad(age,14.8,slip))
    u = g.mad(lateral,.087 if right else -.126,clock)
    h = g.mad(lateral,.116,height)
    # Stagger the roll-up in the two wakes.
    phase = (0. if right else -.41)+(.14 if not aft else 0.)
    for x0,z0,ax,az,turn in ROLLERS:
        dx = g.mul(g.sub(u,x0+phase),ax)
        dz = g.mul(g.sub(h,z0),az)
        r2 = g.add(g.sq(dx),g.sq(dz))
        angle = g.mul(turn,g.ease(r2,1.02,.0))
        moved = g.mad(dx,g.m('SINE',angle),g.mul(dz,g.m('COSINE',angle)))
        h = g.mad(moved,1./az,z0)
    return g.mad(lateral,-.116,h)


def _smoke_field(side, end, samples, start, duration):
    """One continuous paired plume per axle, branching about the two ribs.
    Coordinates in metres behind the contact point. Sample along the stream to
    reconstruct the emission time. The rear and front feeds die independently.
    """
    aft = end=='A'
    right = side=='S'
    g = Field('Vulcanised_'+side+end)
    g.mat.cycles.volume_step_rate = STEP_RATE if aft and right else 1.34
    uv = g.node('TexCoord').outputs['Object']
    size, offset = [g.xyz(*(g.value(label+k,[(f,s[j][i]) for f,s in samples])
                         for i,k in enumerate('XYZ'))) for j,label in ((1,'Span '),(2,'Origin '))]
    pos = g.v('ADD',g.v('MULTIPLY',uv,size),offset)
    x,y,z = g.node('SeparateXYZ',pos).outputs
    x = g.m('MAXIMUM',x,0.)
    age = _age(g,x,start)
    clock = g.value('Slip time',[(start-1,-1.),(start+DISSIPATE+2,DISSIPATE+2.)])
    # Outboard rib catches a little later. Let the two release times
    # separate as the truck rolls over its forward patch.
    outer = g.ease(y if right else g.mul(y,-1.),-.145,.18)
    lag = (.31 if aft else .54) if right else (.19 if aft else .33)
    birth = g.sub(g.mad(outer,-lag,clock),g.mul(age,base.FPS))
    pulse = g.mul(g.ease(birth,.06,1.56 if aft else 1.09),g.ease(birth,duration,duration*.64))
    if aft:
        # A little of the front ribbon that survives through the rear axle.
        wake = g.mul(g.ease(birth,4.45,6.25),g.ease(birth,FEED_END-.65,7.17))
        pulse = g.mad(wake,.29,pulse)
    diffusion = g.div(1.,g.mad(age,3.9,1.))
    pulse = g.mul(pulse,g.ease(clock,DISSIPATE-1,11.))
    y = g.mad(age,-base.WIND[1],y)
    if not right:
        y = g.mul(y,-1.)
    # Antisymmetric spill from the two tyres. The skin grows quickly
    # at the heel then rolls over, leaving the lower fold close to the bed.
    h = g.add(.042,g.add(g.div(g.mul(.511,x),g.add(x,2.71)),g.mul(age,.48)))
    if not aft:
        h = g.mul(.703,h)
    w = g.mad(h,.535,.145)
    spread = g.mad(h,.41,base.SPACING/2)
    # Advected smoke tongues, a longer stream low down, shorter tufts aloft.
    salt = (1.71 if aft else 9.51)+(0 if right else 38.8)
    # Let near-tread eddies slip through the air, then lock all the
    # larger folds to the birth coordinate as the plume is left behind.
    slip = g.div(g.mul(x,2.99),g.add(x,2.8))
    sx = g.mad(birth,-.64,g.add(slip,salt))
    elevation = g.div(z,h)
    rolled = _rolled_height(g,slip,age,clock,elevation,y,aft,right)
    alt = g.mul(rolled,h)
    q = g.xyz(sx,g.mul(y,.64),g.mad(alt,5.4,g.mul(clock,-.056)))
    roll = g.noise(q,1.,1.8,.52,'Peel and roll')
    bend = g.v('MULTIPLY',g.v('SUBTRACT',roll['Color'],(.5,.5,.5)),(1.37,.23,1.81))
    fract = g.noise(g.v('ADD',q,bend),2.4,2.8,.57,'Folded filaments')
    across = g.mad(g.sub(roll[0],.5),1.15,g.div(g.sub(g.abs(y),spread),w))
    lateral = g.ease(g.abs(across),1.36,.26)
    # Fold the injected veil back on itself above its dense low edge.
    fold = g.mad(g.sub(roll[0],.5),1.64,g.sub(rolled,.47))
    fold = g.mad(g.sub(fract[0],.5),.83,fold)
    rim = g.ease(g.abs(g.sub(fold,.62)),.268,.012)
    belly = g.ease(g.abs(fold),.417,.029)
    # Gaps behind the pressure pulses show the moving bed through the cloud.
    floor = g.ease(g.mad(fract[0],.5,roll[0]),.62,.87)
    foot = g.mul(g.ease(elevation,.354,.096),g.mad(floor,.712,.022))
    core = g.add(foot,g.mad(belly,1.34,g.mul(rim,.95)))
    thread = g.noise(g.xyz(g.mul(sx,4.35),g.mul(y,.74),g.mad(fold,1.22,g.mul(alt,16.8))),
                     1.3,2.12,.63,'Strands')[0]
    ridge = g.abs(g.sub(thread,.478))
    veils = g.mad(g.ease(ridge,.084,.007),1.92,.15)
    ambient = g.mad(g.ease(roll[0],.398,.625),1.58,.078)
    stream = g.mul(g.mul(lateral,core),g.mul(veils,ambient))
    near = _heel_filaments(g,x,y,z,h,clock,roll[0],aft,right)
    near = g.mul(near,g.mad(g.ease(thread,.428,.582),1.44,.28))
    density = g.mul(g.mul(pulse,diffusion),g.add(near,stream))
    if aft:
        # A little of the arrested front plume escapes round the inside
        # of the rear wheel and rolls into the same downwind volume.
        span = g.div(g.add(y,.624),g.mad(h,.48,.147))
        push = g.div(x,g.add(x,1.65))
        lift = g.ease(clock,8.45,13.32)
        rise = g.mad(push,.49,g.mad(lift,.069,.079))
        height = g.div(g.sub(z,rise),g.mad(push,.071,.055))
        height = g.mad(g.sub(roll[0],.5),3.67,height)
        height = g.mad(g.sub(fract[0],.5),2.21,height)
        thin = g.ease(g.abs(height),1.14,.07)
        torn = g.mad(g.ease(thread,.396,.584),1.08,.11)
        sheet = g.mul(g.ease(g.abs(span),1.32,.19),g.mul(thin,torn))
        rebound = g.mul(g.mul(wake,g.ease(clock,DISSIPATE-1,11.)),diffusion)
        density = g.mad(g.mul(sheet,.637),rebound,density)
        # A longer residence time in the recirculating air behind the
        # cheek. Leave the actual footprint clear on the load beat.
        late = g.mul(g.ease(birth,7.85,10.05),g.ease(birth,CLEAR,10.24))
        # The low root of the tongue strips off and travels aft.
        root = g.mad(g.ease(clock,10.05,CLEAR),.567,.049)
        late = g.mul(late,g.mul(g.ease(x,root,g.add(root,.295)),g.ease(x,2.46,1.05)))
        late = g.mul(late,g.ease(clock,CLEAR+1.5,11.8))
        # The rolling lip unwinds into the last of the low stream.
        # It connects the transient curl to the patch of dark runway
        # behind it, and carries on when the high shoulder has cleared.
        ground = g.mul(g.ease(elevation,.892,.154),g.ease(birth,9.02,11.68))
        eddy = g.mad(near,.057,g.mul(sheet,.318))
        eddy = g.mad(g.mul(ground,stream),.381,eddy)
        density = g.mad(g.mul(eddy,late),diffusion,density)
    if right and aft:
        # A tear as the first roll is drawn inboard by the turning tyre.
        cut = g.abs(g.mad(roll[0],1.77,g.sub(birth,3.37)))
        exposed = g.mul(g.ease(cut,.892,.16),g.ease(y,.38,-.214))
        density = g.mul(density,g.mad(exposed,-.89,1.))
    density = g.mul(density,g.mul(g.ease(z,.001,.016),g.ease(x,.045,.184)))
    if not aft:
        # Air pulled through the open gap between the axles cuts slots
        # in the weaker veil. Break it up before it reaches the rear.
        hollow = g.xyz(g.mad(x,4.21,g.mul(clock,-.83)),g.mul(y,.84),g.mad(z,14.2,roll[0]))
        flutter = g.noise(hollow,.97,1.55,.57,'Entrained air')[0]
        gap = g.mad(g.ease(flutter,.456,.579),1.32,.391)
        slotted = g.mul(g.mul(density,gap),g.ease(x,FRONT_LIMIT-.085,.81))
        density = g.mul(slotted,g.ease(g.abs(y),.949,.81))
    density = g.mul(density, REAR_DENSITY if aft else FORE_DENSITY)
    vol = g.node('VolumePrincipled',label='Cool rubber aerosol')
    # Fresh hot rubber lifts a little warm road dust, confined below
    # four centimetres. The later, lofted veil catches the blue of the sky.
    dry = g.mul(g.ease(z,.054,.012),g.mad(roll[0],.79,.26))
    color = g.node('MixRGB',dry,SMOKE_TINT,(.742,.72,.692,1.),label='Paving dust')
    g.wire(color.outputs[0],vol.inputs['Color'])
    vol.inputs['Anisotropy'].default_value = .105
    vol.inputs['Density Attribute'].default_value = ''
    g.wire(density,vol.inputs['Density'])
    vol.location = (density.node.location.x+210,-100)
    return g.output(vol.outputs[0],True)


def _smoke():
    # Finite, tapering volume. As it comes free from the tyre the nose
    # expands to carry the tail of the drifting cloud.
    xs = (0.,.025,.078,.16,.27,.5,.75,1.)
    verts = [(x,y,z*(.14+.86*sqrt(x))) for x in xs
             for y,z in ((-1,0),(1,0),(1,1),(-1,1))]
    faces = [(3,2,1,0),tuple(range(len(verts)-4,len(verts)))]
    for i in range(0,len(verts)-4,4):
        for k in range(4):
            a,b = i+k,i+(k+1)%4
            faces.append((a,b,b+4,a+4))
    for side in TRUCKS:
        for end in AXLES:
            start = base.REAR if end=='A' else base.FRONT
            duration = SLIP_FRAMES[end]
            wheel = side+'.'+end+'.I'
            samples = [(f,_bounds(f,wheel,start,CLEAR if end=='A' else duration))
                       for f in range(start-1,start+DISSIPATE+2)]
            mat = _smoke_field(side,end,samples,start,duration)
            ob = _mesh(('Rear_' if end=='A' else 'Fore_')+side,verts,faces,mat)
            ob.display_type = 'WIRE'
            if end=='A':
                ob.shape_key_add(name='LIFE_Attached')
                ob.data.shape_keys.name = ob.name+'_Envelope'
                free = ob.shape_key_add(name='LIFE_Free')
                for k,p in enumerate(free.data):
                    if k%4 in (2,3): p.co.z=1.
                base._keys(ob.data.shape_keys,free.path_from_id('value'),0,
                           [(start+CLEAR,0.),(start+CLEAR+5,1.)])
            for i,prop in enumerate(('location','scale')):
                _animate(ob,prop,[(f,s[i]) for f,s in samples])
            _window(ob,start+1,start+(DISSIPATE-1 if end=='A' else 8))


# --- Small torn rubber curled back on itself -------------------------------

def _crumb(rng, idx, mat, bloom, size=None):
    half = rng.uniform(.0034,.0061)
    if idx in SHOULDER_SHEDS:
        half *= 1.52
    if size is not None:
        half = size*.5
    h = half*rng.uniform(.33,.58)
    w = half*rng.uniform(.36,.88)
    if size and size>.011:
        w = max(.65*half,w)
        h = max(.56*half,h)
    n = 7+(idx%4) if size is None else 5+(idx%3)
    ring=[]
    for j in range(n):
        t = j*2*pi/n
        r = rng.uniform(.74,1.21)
        ring.append((half*r*cos(t),w*r*sin(t),h*(rng.uniform(-.28,.28)+.5*cos(t)**2)))
    verts=[(x*b,y*b,z+dz*h*rng.uniform(.7,1.2)) for b,dz in
          ((.73,-.69),(1.,-.38),(.94,.33),(.68,.65)) for x,y,z in ring]
    faces = [tuple(reversed(range(n))),tuple(range(3*n,4*n))]
    for k in range(3):
        for j in range(n):
            i = k*n+j
            q = k*n+(j+1)%n
            faces.append((i,q,q+n,i+n))
    ob = _mesh('Scrub_%02d'%idx,verts,faces,mat,base.field())
    ob.cycles.motion_steps = 3 if idx in SHOULDER_SHEDS or size is not None else 2
    # A little pale picked-up grit and old asphalt still on the worn rib.
    ob.data.materials.append(bloom)
    ob.data.polygons[1].material_index=1
    for j in range(n):
        if (.6*sin(idx+j*2.6)+.4*cos(4.75*idx+.35*j))>-.05:
            ob.data.polygons[j+2+2*n].material_index=1
    return ob,h


def _hop(vz, drag):
    """Duration and height under linear drag. Keep gravity between bounces."""
    def height(t):
        return (vz+9.81*drag)*drag*(1.-exp(-t/drag))-9.81*drag*t
    lo,hi = 0.,2*vz/9.81
    for i in range(20):
        mid=.5*(lo+hi)
        if height(mid)>0: lo=mid
        else: hi=mid
    return hi,height


def _skippers():
    rng = random.Random(SEED)
    mat = bpy.data.materials.new('LIFE_Carbon')
    mat.use_nodes=True
    bs = mat.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=(.009,.008,.009,1.)
    bs.inputs['Roughness'].default_value=.67
    bloom = bpy.data.materials.new('LIFE_TarBloom')
    bloom.use_nodes=True
    dull = bloom.node_tree.nodes['Principled BSDF']
    dull.inputs['Base Color'].default_value=(.038,.034,.03,1.)
    dull.inputs['Roughness'].default_value=.83
    for i in range(FLAKES):
        side = 'S' if i%5 else 'P'
        end = 'A' if (i%7)<5 else 'F'
        edge = 'I' if (i%6)<5 else 'O'
        lip = i in SHOULDER_SHEDS
        if lip:
            side,edge = 'S','I'
        d = (1 if side=='S' else -1)*(-1 if edge=='I' else 1)
        f0 = (base.REAR if end=='A' else base.FRONT)+SHOULDER_SHEDS.get(i,rng.uniform(.53,5.88))
        if i in LOOSE_CHIPS:
            f0 = (base.REAR if end=='A' else base.FRONT)+LOOSE_CHIPS[i][0]
        p = base.contact(f0,side+'.'+end+'.'+edge)
        p.x += rng.uniform(.059,.156)
        p.y += d*rng.uniform(.163 if lip else .112,.19)
        ob,h = _crumb(rng,i,mat,bloom)
        vz = rng.uniform(.28,.56) if i<LOW_SKIPS else rng.uniform(.81,2.22)
        vy = d*rng.uniform(1.2,6.2)
        vx = -base.speed(f0)+rng.uniform(3.,30.)
        drag=.114
        carry=.108
        if lip:
            vz = rng.uniform(1.22,3.02)
            vy = d*rng.uniform(6.3,10.4)
            vx = -base.speed(f0)+rng.uniform(-.3,1.55)
            carry=rng.uniform(.38,.53)
            drag = rng.uniform(.05,.087)
        if i in LOOSE_CHIPS:
            _,relative,cross,vz,carry = LOOSE_CHIPS[i]
            vx = -base.speed(f0)+relative
            vy = d*cross
            drag = .125
        _scatter(rng,ob,p,h,f0,vx,vy,vz,drag,carry)
    _ejection(mat,bloom)


def _scatter(rng,ob,p,h,f0,vx,vy,vz,drag,carry):
    spin = Vector([rng.uniform(-85,85) for _ in range(3)])
    init = Vector([rng.uniform(-3.,3.) for _ in range(3)])
    pts=[]
    rot=[]
    # Short parabolic skips. Most of the forward speed is lost in
    # the first impact, then two much shorter hops close to the ground.
    t = 0.
    rest = h*.85 + base.RUBBER_Z+.00015
    for k in range(3):
        dur,lift = _hop(vz,drag)
        steps = max(4,int(7*base.FPS*dur))
        for j in range(steps+1):
            if j==0 and k: continue
            u = dur*j/steps
            f = f0+(t+u)*base.FPS
            r = .108*(1.-exp(-u/.108))
            pt = p+Vector((vx*carry*(1.-exp(-u/carry)),vy*r,rest+max(0.,lift(u))))
            pts.append((f,pt))
            rot.append((f,init+spin*r))
        p.x,p.y = pt.x,pt.y
        init = rot[-1][1].copy()
        t += dur
        vx *= .34*exp(-dur/carry)
        carry = .108
        vy *= -.22
        vz = .47*(9.81*drag-(vz+9.81*drag)*exp(-dur/drag))
        spin *= -.46
    _animate(ob,'location',pts)
    _animate(ob,'rotation_euler',rot)
    _animate(ob,'scale',[(f0-.06,(.001,)*3),(f0+.01,(1.,)*3)])
    _window(ob,int(f0),int(f0)+34)


def _ejection(carbon,tar):
    """Intermittent ejecta as the squeezed shoulder lets go. Within a
    cluster the larger pieces retain more of the tread's velocity. The
    light grains spread into short streaks ahead of them. No emitters."""
    # axle, frame after contact, count, residual slip, inward kick,
    # vertical speed, drag time, largest span (mm)
    tears = (
        ('A', .87,4, 3.3, 6.4,1.86,.44, 9),
        ('A',1.64,6,  .3,10.7,3.06,1.82,18),
        ('A',2.56,3, 1.2, 6.5, .74,1.73,14),
        ('A',3.24,7,  .7, 9.5,1.91,2.25,17),
        ('A',4.67,4, 1.7, 7.1,3.36,1.38,13),
        ('A',5.16,5,  .5, 9.3, .74,1.64,15),
        ('A',6.41,3, 4.5, 5.4,1.74,.61,11),
        ('F', .74,3, 8.2, 6.3, .58,.42,10),
        ('F',1.58,5, 3.3, 6.9,2.43,.85,13),
        ('F',2.79,4,  .7, 5.4,3.02,.57,11),
        ('F',4.32,4, 5.3, 7.4, .57,1.01,13),
        ('F',5.83,3, 4.8, 4.8,1.61,.47, 9))
    stone=bpy.data.materials.new('LIFE_Laterite')
    stone.use_nodes=True
    bs=stone.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=(.416,.302,.192,1.)
    bs.inputs['Roughness'].default_value=.54
    rng=random.Random(SEED+512)
    idx=FLAKES
    for end,delay,count,slip,cross,lift,retention,span in tears:
        start = base.REAR if end=='A' else base.FRONT
        for j in range(count):
            f0=start+delay+rng.uniform(-.114,.15)
            p=base.contact(f0,'S.'+end+'.I')
            p.x+=rng.uniform(.109,.224)
            p.y-=rng.uniform(.17,.204)
            size=1. if not j else rng.uniform(.32,.91)
            carry=retention*size*size*rng.uniform(.8,1.24)
            vx=-base.speed(f0)+slip+rng.uniform(-1.21,2.15)
            vy=-cross*rng.uniform(.71,1.33)
            vz=lift*rng.uniform(.68,1.41)
            drag=rng.uniform(.072,.151)
            bright = (j and rng.random()<.31) or (not j and idx in (34,44,64))
            ob,h=_crumb(rng,idx,tar if bright else carbon,
                        stone if bright else tar,.001*size*span)
            _scatter(rng,ob,p,h,f0,vx,vy,vz,drag,carry)
            idx+=1


# --- Heat. A thin cross-section of the phase gradient, visible only to
#     primary rays. Never a specular reflection, a light or a cast shadow. --

def _screen(name, mat, pts, faces, weights, first, last):
    ob = _mesh(name,pts,faces,mat)
    ob.display_type = 'WIRE'
    for kind in ('shadow','diffuse','glossy','transmission','volume_scatter'):
        setattr(ob, 'visible_'+kind,False)
    attr = ob.data.attributes.new('LIFE_heat','FLOAT','POINT')
    attr.data.foreach_set('value',weights)
    _window(ob,first,last)
    return ob


def _gradient(name, seed, strength, stretch, speed, jet=False, cross_strip=False):
    """Approximate the integrated gradient along primary rays only.

    The long turbulent structures convect aft. Smaller scales break up
    faster but deflect the image much less. Keep the lower, pavement-side
    boundary of the jet relatively quiet against the white edge stripe.
    """
    g = Field(name)
    p = g.node('TexCoord').outputs['Object']
    geo = g.node('NewGeometry')
    incoming = geo.outputs['Incoming']
    w = g.node('Attribute',attribute_name='LIFE_heat').outputs['Fac']
    drift = [(f,seed-speed*(f+.37*sin(f*.25+seed)+.29*cos(f*.36-seed)))
             for f in range(-1,FMAX+1,2)]
    t = g.value('Advection',drift)
    q = g.v('ADD',g.v('MULTIPLY',p,stretch),g.xyz(t,seed,g.mul(t,.062)))
    large = g.noise(q,1.,1.65,.44,'Carried cells')
    wav = g.v('SUBTRACT',large[1],(.5,)*3)
    shr = g.v('ADD',q,g.v('MULTIPLY',wav,(.67,.45,.62)))
    ripple = g.noise(shr,2.93,1.68,.487,'Breaking shear')
    curl = g.v('SUBTRACT',ripple[1],(.5,)*3)
    ior = 1.+strength
    if jet:
        z = g.node('SeparateXYZ',geo.outputs['Position']).outputs[2]
        open_air = g.ease(z,.42,2.58)
        w = g.mul(w,g.mad(open_air,.67,.33))
        primary, secondary = (.686,.783,1.194), (.39,.46,.685)
        rough = .211
    elif cross_strip:
        # Rays near the surface remain longer in the strong thermal
        # gradient. Recover the eye's height above the moving field.
        z = g.node('SeparateXYZ',p).outputs[2]
        slope = g.node('SeparateXYZ',incoming).outputs[2]
        length = g.node('LightPath').outputs['Ray Length']
        eye = g.mad(slope,length,z)
        skim = g.ease(eye,2.23,.31)
        ior = g.mad(skim,.0068,ior)
        # Lift only the grazing rays a fraction, in patches. This takes
        # its colour from the actual refracted verge, trees and horizon.
        lift = g.mul(g.ease(z,.49,.11),g.ease(large[0],.33,.64))
        bias = g.mad(lift,-.094,-.006)
        wav = g.v('ADD',wav,g.xyz(0.,0.,bias))
        primary, secondary = (.33,.47,1.29), (.23,.25,.472)
        rough = .132
    else:
        primary, secondary = (.69,.82,1.23), (.41,.43,.72)
        rough = .155
    perturb = g.v('ADD',g.v('MULTIPLY',wav,primary),
                       g.v('MULTIPLY',curl,secondary))
    gain = g.mul(w,g.mad(g.ease(large[0],.30,.71),.48,.748))
    angle = g.v('SCALE',perturb,None,None,gain)
    if jet:
        # The strongest shear, seen almost end-on, can curl the top
        # of a tree right over itself. Let the angular deflection
        # approach saturation continuously before the image folds up.
        slope2 = g.node('VectorMath',angle,angle,operation='DOT_PRODUCT').outputs['Value']
        limit = g.div(1.164,g.m('SQRT',g.mad(slope2,11.7,1.)))
        angle = g.v('SCALE',angle,None,None,limit)
    normal = g.v('NORMALIZE',g.v('ADD',incoming,angle))
    # Keep a minority of the paths undeviated to allow the two plumes
    # to merge softly. A ray already bent by hot gas sees no more screens.
    refr = g.node('BsdfRefraction',(1.,1.,1.,1.),rough,ior,normal)
    fill = g.mul(g.ease(w,.01,.735),.864 if jet else .928)
    empty = g.node('BsdfTransparent',(1.,1.,1.,1.))
    return g.output(g.node('MixShader',fill,empty.outputs[0],refr.outputs[0]).outputs[0])


def _lattice(xs, ys, profile):
    pts=[]
    values=[]
    faces=[]
    for i,x in enumerate(xs):
        for j,y in enumerate(ys):
            pt,w = profile(x,y)
            pts.append(pt)
            values.append(w)
            if i and j:
                k=len(pts)-1
                m=len(ys)
                faces.append((k-1-m,k-1,k,k-m))
    return pts,faces,values


def _mirages():
    # Sun-heated bed seen from above and through the low cross-strip view.
    # Both follow the falling ground. Keep the rays in front of the plane clear.
    g = _gradient('Ripple_over_paint',1.97,.039,(.54,1.94,1.),.47)
    def layer(x,y):
        fade = base.smooth((x-20)/15)*base.smooth((165-x)/35)
        fade *= base.smooth(min(y+10,17-y)/3.2)
        return (x,y,0),fade*(.83+.17*sin(.4*x+1.6*y))
    xs = [20+145*i/64 for i in range(65)]
    ob = _screen('Hot_strip',g,*_lattice(xs,range(-10,18),layer),1,base.OFFSET['S2'])
    _animate(ob,'location',[(f,(0,0,base.surface(f)+1.21))
                            for f in range(-1,base.OFFSET['S2']+2)])
    g = _gradient('Ripple_over_verge',3.71,MIRAGE_STRENGTH,(1.85,1.,11.2),.321,cross_strip=True)
    def band(x,z):
        w = base.smooth(min(x+49,165-x)/9.)*base.smooth(z/.088)*base.smooth((1.82-z)/1.33)
        streak = .949+.127*sin(.473*x+.6*z)+.139*cos(x*.144)+.098*sin(.623*x+6*z)
        return (x,0,z),w*streak
    xs = [-49+214*i/137 for i in range(138)]
    zs = [.002,.06,.12,.23,.38,.65,.83,1.14,1.47,1.82]
    ob = _screen('Edge_shimmer',g,*_lattice(xs,zs,band),base.OFFSET['S2']+1,FMAX)
    _animate(ob,'location',[(f,(0,13.8,base.surface(f)))
                            for f in range(base.OFFSET['S2']-1,base.FRONT+2)])


def _ground_roll(ob, start, tag=None):
    """As the pipe swings down its lower shear layer is turned by the
    strip. The far end spreads and turns back upwards in the ground roll.
    Animate the envelope as well as the index gradient within it."""
    ob.shape_key_add(name='LIFE_Straight')
    ob.data.shape_keys.name=ob.name+'_Profile'
    hot = ob.shape_key_add(name='LIFE_Ground_roll')
    angle = base.pitch(start)
    for p in hot.data:
        x,y,z = p.co
        turn = base.smooth((x-MIX_START)/37.) if tag else 0.
        # Within the first few widths the air still follows the nozzle.
        sink = -sin(angle)*5.6*(1-exp(-x/5.6))
        rise = turn*(1.53+.194*z+.12*sin(x*.34))
        p.co.z += sink+rise-.18*turn*base.smooth((z-.6)/1.6)
    base._keys(ob.data.shape_keys,hot.path_from_id('value'),0,
               [(f,base.pitch(f)/angle) for f in range(start,base.NOSE_LOADED+1)])
    if tag:
        # Sine and cosine weights advect the ragged outline and cold lane
        # too. The large billows at either side slip past one another.
        k = 2*pi/RIPPLE_PERIOD[tag]
        for n,trig in enumerate((cos,sin)):
            wave = ob.shape_key_add(name='LIFE_Shear_%d'%n,from_mix=False)
            wave.slider_min=-1.
            for p in wave.data:
                x,y,z=p.co
                env = base.smooth((x-MIX_START)/14.)*base.smooth((SHEAR_LENGTH-x)/33.)
                phase = k*x+.26*z+.18*sin(x*.32)
                p.co.z += trig(phase)*(.197-.024*z*z)*env
                p.co.y += trig(phase+.77)*.129*env
            phase0 = .76 if tag=='P' else 4.65
            base._keys(ob.data.shape_keys,wave.path_from_id('value'),0,
                       [(f,trig(k*PHASE_SPEED*f/base.FPS+phase0+.33*sin(f*.13)))
                        for f in range(start-1,FMAX+1)])


def _wakes():
    """Initial jet cores, feeding the two much longer ragged shear layers."""
    first = base.OFFSET['S3']+1
    def path(xyz):
        fpath=[]
        for f in range(first-2,FMAX+2):
            pt = base.air(f,*xyz)
            fpath.append((f,(pt.dot(base.rw(1,0,0)),xyz[1],pt.z)))
        return fpath
    rs = [j/16 for j in range(-16,17)]
    def wake(x,r):
        a = base.smooth((x-MIX_START)/(MIX_END-MIX_START))
        # Little lateral entrainment at the nozzle. Follow the crosswind
        # increasingly as the jet slows into the turbulent shear layer.
        y = base.WIND[1]*x*base.smooth(x/18.)/(base.V0+base.WIND[0])
        if core:
            radius = base.OUTLET_R*(1+x*.12)
            w = (.46 if outer else 1.03)*(1-a)*base.smooth(x/.74)
            h = -.09*base.smooth(x/6.)
            y += (mid_y-xyz[1])*a*.98
        else:
            radius = 1.02+1.174*(1.-exp(-x*.071))
            w = 1.05*a*base.smooth((SHEAR_LENGTH-x)/52.)
            h = -.09+.195*base.smooth((x-6.)/22.)
            # Colder air entrained in the mixing layer. Each wake has a
            # narrow, uneven lane through which light passes almost straight.
            lane = r+sign*(.28+.13*sin(.41*x)+.16*cos(.137*x))
            w *= .27+.73*base.smooth(abs(lane)/.235)
            for xx,rr,span in POCKETS[tag]:
                w *= 1.+.49*exp(-((x-xx)/span)**2-((r-rr)/.38)**2)
        if not core:
            # Buoyant upper folds curl across the crown silhouettes. The
            # lower layer mixes with much cooler air above the baked strip.
            w *= .716+.45*base.smooth((r+.32)/.91)
        w *= base.smooth((1.-abs(r))/(.309 if r>0. else .412))
        return (x,y,h+r*radius),w
    for i,xyz in enumerate(STREAMS):
        core=True
        mid_y = sum(p[1] for p in STREAMS if p[1]*xyz[1]>0.)*.5
        outer=abs(xyz[1])>abs(mid_y)
        g = _gradient('Hot_gas_%d'%i,2.25*i+.27,AIR_STRENGTH,(.359,1,2.69),.359*43./base.FPS,True)
        xs=[.05+(MIX_END-.05)*j/28 for j in range(29)]
        ob = _screen('Outlet_%d'%i,g,*_lattice(xs,rs,wake),first,FMAX)
        _animate(ob,'location',path(xyz))
        _ground_roll(ob,first)
    for sign,tag in ((-1,'P'),(1,'S')):
        core=False
        a,b = [Vector(xyz) for xyz in STREAMS if sign*xyz[1]>0.]
        g = _gradient('Long_shear_'+tag,sign*13.71,AIR_STRENGTH,(.244,.8,1.94),.244*PHASE_SPEED/base.FPS,True)
        xs=[MIX_START+(SHEAR_LENGTH-MIX_START)*j/161 for j in range(162)]
        ob = _screen('Merged_'+tag,g,*_lattice(xs,rs,wake),first,FMAX)
        _animate(ob,'location',path(a.lerp(b,.5)))
        _ground_roll(ob,first,tag)


def build():
    col = bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(col)
    _smoke()
    _skippers()
    _mirages()
    _wakes()
