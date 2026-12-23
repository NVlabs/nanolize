"""Secondary basalt ejecta carried through the left window during the descent.

Everything here is fixed in site metres. The two blocks, the pit, its central
pile and all the large landforms live in shared.tranquility, under MARE.
Inspection frames in the chosen S5 camera are 63 (v2), 72 (q1),
83 (shallow hollow) and 96-106 (Little West). Edit the RIM and GRAVEL
tables or the individual families below. Build big pieces first so smaller
chips can find free pockets around them.
"""
import math
import random
from math import sin, cos, pi, tau, radians, hypot, sqrt
import bpy
from mathutils import Vector
from mathutils.noise import noise

import base
import shared

# Independent layout and shape streams keep a change of tessellation from
# reseeding the field. Only local contact corrections depend on the shape.
SHAPE_SEED = 710409
Q_SEED, V_SEED, RAY_SEED = 137, 43, 2421
RIM_SEED, BED_SEED, TALUS_SEED = 88012, 71118, 72322
GRAVEL_SEED = 52428
SPILL_SEED, FOOT_SEED = 5123, 11572
N_Q, N_V, N_RAYS = 12, 20, 3
N_RAY_PIECES = (38, 19, 31)
N_SLIVERS = 2
N_RIM, N_LARGE, N_CHIPS, N_SHOULDER = 9, 24, 142, 7
N_CAPS, N_HALF, N_CREST, N_DARK, N_POCKETS = 5, 8, 4, 6, 7
N_TALUS = 105
N_GRAVEL = 320
N_SPILL = 18
N_FOOT = 20
Q1, V2 = base.EJECTA[:2]
Q1_LEAN_RADIUS = 2.284  # seats a projecting corner about 9 mm into the cone
LX, LY, LR = base.LITTLE_ZONE
HOLLOW = (194., -5.)  # existing small worn cup east of Little West
FINISH = 'PASS_Patina'
MAX_POLYGONS = 80000


def basalt():
    """The shared phase response with a fresh break under a dusty crown."""
    mat = shared.regolith('PASS_Lunar', rock=True)
    base.orient_fines(mat)
    nt = mat.node_tree
    node, link = nt.nodes.new, nt.links.new
    bsdf = nt.nodes.get('Principled BSDF')
    bc = bsdf.inputs['Base Color']
    scale = node('ShaderNodeVectorMath')
    scale.operation = 'SCALE'
    scale.location = (358, 475)
    patina = node('ShaderNodeAttribute')
    patina.attribute_name = FINISH
    patina.location = (100, 653)
    link(bc.links[0].from_socket, scale.inputs[0])
    # The sub-metre aggregate averages out through the glass. Resolve larger
    # mineral variations on the cleaved blocks with the same packed sample.
    tex = next(n for n in nt.nodes if n.type == 'TEX_COORD')
    patch = shared._detail_map(mat, 'PASS_Lunar', 'rock_boulder_dry',
                               'color.jpg', tex.outputs['Object'], 3.73,
                               (-1150, -1280), True)
    shade = node('ShaderNodeMath')
    shade.operation = 'MULTIPLY_ADD'
    shade.location = (-760, -1240)
    link(patch,shade.inputs[0])
    shade.inputs[1].default_value = 1.95
    shade.inputs[2].default_value = 1.-.617*1.95
    grade = node('ShaderNodeMath')
    grade.operation = 'MULTIPLY'
    grade.location = (142, 347)
    link(shade.outputs[0],grade.inputs[0])
    link(patina.outputs['Fac'],grade.inputs[1])
    link(grade.outputs[0], scale.inputs['Scale'])
    link(scale.outputs[0], bc)
    rough = node('ShaderNodeMapRange')
    rough.location = (344, -187)
    for pin, val in zip(list(rough.inputs)[1:5], (.52, 1.61, .74, .956)):
        pin.default_value = val
    link(patina.outputs['Fac'], rough.inputs['Value'])
    link(rough.outputs['Result'], bsdf.inputs['Roughness'])
    bsdf.location = (614, 362)
    nt.nodes['Material Output'].location = (946, 361)
    for n in nt.nodes:
        if n.type == 'TEX_IMAGE' and n.image and not n.image.packed_file:
            n.image.pack()
    return mat


def valid(x, y, margin=0):
    wx, wy, wr = base.WEST_ZONE
    return (45+margin < x < 308.9-margin and -228+margin < y < 213-margin
            and hypot(x, y) > base.CLEAR_RADIUS+margin
            and hypot(x-wx, y-wy) > wr+margin)


def bed(x, y, w):
    """One ray to peg the centre and a local tangent for the buried sole."""
    h = base.height
    d = .32*w
    limit = lambda v: min(.42, max(-.42, v/(2*d)))
    return h(x, y), limit(h(x+d, y)-h(x-d, y)), limit(h(x, y+d)-h(x, y-d))


# Test overlapping projections instead of filling the gaps around a narrow
# splinter with the entire disc described by its length.
AXES = tuple((cos(a*pi/8),sin(a*pi/8)) for a in range(8))


class Layout:
    """Find the closest pocket of soil for each fragment as it is placed."""
    def __init__(self, col, mat):
        self.col = col
        self.mat = mat
        self.occupied = []
        self.rocks = bpy.data.objects.get('MARE_G.Rays and fragments')
        self.primary = [(a,b,s,bpy.data.objects.get('MARE_G.'+name))
                        for (a,b,s,h),name in ((Q1,'q1'),(V2,'v2'))]

    def seat(self, x, y, w, points, seed, fixed):
        foot = []
        tips = {(0.,0.)}
        radius = max(hypot(u,v) for u,v in points)
        for a,b in AXES:
            ext = [u*a+v*b for u,v in points]
            foot.append((min(ext),max(ext)))
            tips.add(points[ext.index(foot[-1][0])])
            tips.add(points[ext.index(foot[-1][1])])

        def vacant(u,v):
            if not valid(u,v,max(radius,.92*w)):
                return False
            for px,py,pr,poly in self.occupied:
                if (u-px)**2+(v-py)**2 > (radius+pr)**2:
                    continue
                for (a,b),(l,r),(low,high) in zip(AXES,foot,poly):
                    f = (u-px)*a+(v-py)*b
                    if l+f>high or r+f<low:
                        break
                else:
                    return False
            if self.rocks:
                z = base.height(u,v)+.09*w
                if self.rocks.closest_point_on_mesh((u,v,z),distance=max(.53*w,radius))[0]:
                    return False
                # Also reject a point deep inside, or under, a split block.
                for dx,dy in tips:
                    ok,p,_,_ = self.rocks.ray_cast((u+dx,v+dy,32.),(0,0,-1))
                    if ok and p.z>base.height(u+dx,v+dy):
                        return False
                for x0,y0,size,ob in self.primary:
                    if ob and hypot(x0-u,y0-v)<size and ob.ray_cast((u,v,32.),(0,0,-1))[0]:
                        return False
            return True

        for j in range(128):
            a = seed+2.399963*j
            shift = .113*sqrt(j)*(w+.57)
            u,v = x+shift*cos(a), y+shift*sin(a)
            if fixed or vacant(u,v):
                break
        else:
            u,v = x,y
        self.occupied.append((u,v,radius,foot))
        return u,v


def fragment(seed, w, depth, height, tilt, lean, fresh, crown, detail=None):
    """Unequal cuts on a broken prism, abraded at the intersections.

    The cube sampling keeps the top of even a thin spall well resolved. A
    different family of joints shears off each end. The -Y face can expose
    the dark angular interior. All coordinates here are in the stone frame.
    """
    rng = random.Random(seed)
    r = rng.uniform
    k = rng.randrange(3, 7)
    planes = []
    for j in range(k):
        a = tau*(j+r(-.25,.25))/k
        planes.append((cos(a)*r(.81,1.19), sin(a)*r(.9,1.18), r(-.43,.78)))
    for j in range(3):
        a = r(-pi,pi)
        f = r(.52,.99)
        planes.append((cos(a)*f, sin(a)*f, r(.56,1.08)))
    planes.append((r(-.55,.55), r(-.33,.34), 1.03))
    cleave = (r(-.19,.19), -1.36, r(.12,.32))
    power = r(3.1,6.9)
    phase = Vector((r(-80,80),r(-80,80),r(-80,80)))
    shear = r(-.32,.31)
    bank = r(-.35,.4)
    n = 2 if w<.15 else 3 if w<.25 else 4 if w<.45 else 6 if w<.84 else 10 if w<1.35 else 14
    # A shallow step and a sloping joint where the weathered top has shed
    # a layer. Only the larger, resolved faces have a real cut.
    cut = random.Random(seed+1851).uniform
    slant, shift = cut(-.65,.65), cut(-.46,.39)
    depth_cut = cut(.10,.27) if fresh or crown else cut(.04,.17)
    slab = w>=.46 and (fresh or crown or seed%5<2)
    if slab:
        power = cut(10.,20.)
        side = 1 if seed%2 else -1
        # Two sets of oblique joints. Leave one intact end and shear away
        # the opposite corner, making a flake with a thin, splintered edge.
        planes = [(-.64,side*.68,-.14),(.36,-side*.81,.3),
                  (.88,side*cut(.48,.85),.24),(-.74,side*cut(-.8,.1),.54),
                  (cut(-.31,.22),cut(-.31,.49),1.08),
                  (.68,cut(-.32,.42),cut(.72,.93))]
        n += 3 if w>.85 else 1
        depth_cut *= 1.27
    if detail is not None:
        n = detail
    verts, faces, values = [], [], []
    cache = {}
    def vertex(key):
        if key in cache:
            return cache[key]
        index = len(verts)
        cache[key] = index
        x,y,z = (2*(i+(r(-.24,.24) if i not in (0,n) else 0))/n-1 for i in key)
        d = (abs(x)**power + abs(y)**power + abs(z)**power)**(1/power)
        d = max(d, max(x*a+y*b+z*c for a,b,c in planes))
        joint = x*cleave[0]+y*cleave[1]+z*cleave[2]
        if fresh:
            d = max(d, joint)
        pt = Vector((x/d,y/d,z/d))
        wear = .096*noise(phase+pt*1.61) + .046*noise(phase+pt*3.9)
        if n>5:
            wear += .041*noise(phase+pt*8.8)
        if slab:
            wear = .72*wear-.105*max(0.,1-5.6*abs(noise(phase+pt*1.95)))
        u,v,t = pt*(1.+wear)
        fold = 0.
        if n>5:
            edge = u+v*slant-shift+.089*noise(phase+pt*2.7)
            seam = min(1.,max(0.,.5+4.0*edge))
            fold = max(0.,1-4.7*abs(edge))*min(1.,max(0.,t+.28))
            t -= depth_cut*(seam*max(0.,t+.12)+.89*fold)
        # One notch across the long slab edges. Lose it towards the foot,
        # where the low joint is filled by silt. Keep the split cap intact.
        nick = 0.
        if w > 1.35 and fresh and not crown:
            line = u+.29*v-.32*t-shift+.085*noise(phase+pt*4.3)
            nick = max(0., 1.-abs(line)*4.15) * min(1., max(0., t+.76))
            v *= 1.-.28*nick
            t -= .23*nick*max(0.,t)
        verts.append((w*.5*(u+shear*t), depth*.5*(v+lean*t),
                      height*.5*(t+tilt*u+bank*v)))
        # A broken joint stays dark below the weathered bevel.
        patina = .99 + .19*t + .61*wear - .25*fold
        if n>=6:
            patina += .23*noise(phase*1.4+pt*3.42)
        if fresh:
            patina *= 1-.45*min(1.,max(0., (joint/d-.77)*5.))
        if crown:
            patina += 1.01*min(1.,max(0., (t-.14)*1.86))
        values.append(patina*(1.-.76*nick))
        return index

    for axis in range(3):
        for side in (0,n):
            def corner(i,j):
                co = [0,0,0]
                co[axis] = side
                co[(axis+1)%3], co[(axis+2)%3] = i,j
                return vertex(tuple(co))
            for i in range(n):
                for j in range(n):
                    ring = (corner(i,j),corner(i+1,j),corner(i+1,j+1),corner(i,j+1))
                    faces.append(ring if side else ring[::-1])
    return verts, faces, values


def split_cap(verts, faces, values):
    """A joint through the one exposed crest. The smaller half slipped down.

    Cut two matching faces before projecting the rock onto the slope. The
    normal is in east/north/up, so the opening also nicks the shadow.
    """
    import bmesh
    pos,loops,tones = [],[],[]
    n = Vector((.76,.73,-.21)).normalized()
    for side in (-1,1):
        bm = bmesh.new()
        tint = bm.verts.layers.float.new(FINISH)
        nodes = []
        for p,m in zip(verts,values):
            v = bm.verts.new(p)
            v[tint] = m
            nodes.append(v)
        for face in faces:
            bm.faces.new(tuple(nodes[k] for k in face))
        bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],
                               plane_co=(.11,-.09,0.),plane_no=n*side,dist=.00002,
                               clear_inner=True)
        boundary = [e for e in bm.edges if e.is_boundary]
        cap = bmesh.ops.holes_fill(bm,edges=boundary,sides=0)['faces']
        bmesh.ops.triangulate(bm,faces=cap)
        for e in boundary:
            for v in e.verts:
                v[tint] = .54
        bm.verts.index_update()
        start = len(pos)
        for v in bm.verts:
            x,y,z = v.co
            seam = .017*sin(8*x+2*z)+.007*sin(7*x+13*z)
            pos.append((x+.075*side,y+.092*side+seam,
                        z-(.305+.193*x if side<0 else 0.)))
            tones.append(v[tint])
        loops.extend(tuple(start+v.index for v in face.verts) for face in bm.faces)
        bm.free()
    return pos,loops,tones


class Family:
    """A mesh batch in metre space. No instancer transform and no local clock."""
    def __init__(self, package, label, seed):
        self.package = package
        self.label = 'PASS_'+label
        self.seed = SHAPE_SEED+seed*211
        self.v, self.f, self.values, self.centres = [], [], [], []
        self.breaks = 0

    def stone(self, x, y, w, width, rise, angle, buried=.39, *,
              tilt=0., lean=0., fresh=False, crown=False, tone=1., fixed=False,
              split_crest=False, detail=None):
        # width and rise are proportions of the long dimension.
        seed = self.seed+len(self.centres)
        vs, fs, color = fragment(seed, w, w*width, w*rise, tilt, lean, fresh, crown, detail)
        low = min(p[2] for p in vs)
        high = max(p[2] for p in vs)
        zero = low+(high-low)*buried
        ca, sa = cos(angle),sin(angle)
        rotated = [(ca*a-sa*b,sa*a+ca*b,t-zero) for a,b,t in vs]
        if split_crest:
            rotated,fs,color = split_cap(rotated,fs,color)
            self.breaks += 1
        x,y = self.package.seat(x,y,w,[(u,v) for u,v,t in rotated],seed,fixed)
        # Preserve the original seating envelope even for tiny pieces.
        # Through the selected glass 15-40 cm is about 3-7 px. Spend the
        # saved faces on broken stone in the abruptly shadowed transitions.
        if detail is None and .15 <= w < .40:
            uv,fs,color = fragment(seed,w,w*width,w*rise,tilt,lean,fresh,crown,
                                   2 if w < .25 else 3)
            lo, hi = min(t for _,_,t in uv), max(t for _,_,t in uv)
            rotated = [(ca*a-sa*b,sa*a+ca*b,(high-low)*((t-lo)/(hi-lo)-buried))
                       for a,b,t in uv]
        z, dx, dy = bed(x,y,w)
        level = tone*random.Random(4*seed).uniform(.89,1.16)
        start = len(self.v)
        for (u,v,t),m in zip(rotated,color):
            self.v.append((x+u,y+v,z+t+u*dx+v*dy))
            self.values.append(m*level)
        self.f.extend(tuple(start+i for i in face) for face in fs)
        self.centres.append((x,y,w,angle))

    def finish(self):
        col,mat = self.package.col,self.package.mat
        assert all(valid(x,y) for x,y,z in self.v), self.label
        me = bpy.data.meshes.new(self.label)
        me.from_pydata(self.v, [], self.f)
        me.materials.append(mat)
        me.polygons.foreach_set('use_smooth',[True]*len(self.f))
        attr = me.attributes.new(FINISH, 'FLOAT', 'POINT')
        attr.data.foreach_set('value',self.values)
        me.update()
        me.set_sharp_from_angle(angle=radians(49.))
        ob = bpy.data.objects.new(self.label,me)
        col.objects.link(ob)
        ob.parent = base.site()
        ob['fragments'] = len(self.centres)+self.breaks
        return ob


def cone(package):
    """A leaning cheek on the north and one flake cutting the sunward face."""
    x,y = Q1[:2]
    batch = Family(package,'q1.lean and spalls',Q_SEED)
    yaw = -.25
    batch.stone(x-sin(yaw)*Q1_LEAN_RADIUS,y+cos(yaw)*Q1_LEAN_RADIUS,1.77,.57,.84,yaw,.385,
                tilt=.36,lean=-.58,fresh=True,crown=True,fixed=True)
    layout = [(2.33,1.81,.57), (2.98,1.76,.39), (.08,2.26,.29),
              (2.23,.22,1.53), (1.11,-2.46,.50), (1.91,-2.14,.27),
              (2.82,-.28,.48), (3.4,-.84,.35), (-1.61,-2.91,.56),
              (-1.96,-2.79,.17),(-3.56,2.61,.47),(-3.91,2.75,.26)]
    assert len(layout)==N_Q
    r = random.Random(Q_SEED).uniform
    for i,(u,v,d) in enumerate(layout):
        width, rise, yaw, burial = r(.46,.92),r(.38,.84),r(-pi,pi),r(.29,.55)
        tilt,lean = r(-.6,.65),r(-.23,.23)
        if i==3:
            # Leave the measured narrow gap between flake and cone. The
            # shadow of its broken edge crosses the front as q1 clears the sill.
            width, rise, yaw, burial = .38,.91,1.16,.28
            tilt, lean = -.53, .41
        batch.stone(x+u,y+v,d,width,rise,yaw,burial,
                    tilt=tilt,lean=lean,fresh=i==3,fixed=i==3,tone=.86 if i==3 else 1.)
    batch.finish()


def split(package):
    """Follow the split away from the lower v2 half. Preserve the tall south half."""
    x,y = V2[:2]
    batch = Family(package,'v2.fan',V_SEED)
    batch.stone(x+2.48,y-.14,2.06,.356,.61,-1.16,.29,tilt=.34,fresh=True,tone=1.16,fixed=True)
    batch.stone(x+1.25,y-2.91,1.74,.39,.49,-.17,.33,tilt=-.27,fresh=True,tone=1.23)
    assert len(batch.centres)==N_SLIVERS
    r = random.Random(V_SEED).uniform
    for cx,cy,spread,n in [(2.54,-1.01,.64,5),(1.68,-3.54,.91,4),(-.41,-3.91,.8,3),
                           (4.97,-1.31,1.48,4),(-.16,2.89,.64,2)]:
        for j in range(n):
            a,d = r(0,tau),spread*r(.12,1.21)
            s = r(.69,.89) if j==0 else r(.16,.44)
            batch.stone(x+cx+d*cos(a),y+cy+d*sin(a),s,r(.51,.84),
                        r(.42,.78),r(-1.32,.32),r(.32,.54),tilt=r(-.46,.56))
    assert len(batch.centres)==N_V
    batch.finish()


# Ejecta travel roughly radially out from West. Each ray has only a few
# short remnants. Coords are (metres along, lateral offset, spread, count).
RAYS = (
    (Q1[:2], ((-35,-1,4.8,10),(-21,2,2.9,7),(-10,1.8,2.2,4),
               (8,2.2,1.3,7),(19,1.2,4.8,7),(41,-1,1.8,3))),
    (V2[:2], ((-9,1.6,1.9,5),(8,-4.1,3.5,6),(21,1,2.4,5),(41,-2,1.9,3))),
    (HOLLOW, ((-58,-2,3.2,8),(-46,-.7,2,3),(-20,1.1,3,5),
              (-3.9,-2,1.6,9),(5,-.6,1.5,3),(16,1.,1.,3))),
)


def rays(package):
    assert len(RAYS)==N_RAYS
    for i,((x,y),knots) in enumerate(RAYS):
        batch = Family(package,'ray.%02d'%(i+1),RAY_SEED+i)
        r = random.Random(RAY_SEED+i).uniform
        angle = math.atan2(y-base.WEST[1],x-base.WEST[0])
        def place(u,v,w,shape,rise,a,burial,fresh=False):
            batch.stone(x+u*cos(angle)-v*sin(angle),y+v*cos(angle)+u*sin(angle),
                        w,shape,rise,a,burial,tilt=r(-.51,.58),fresh=fresh)
        for k,(u,v,d,n) in enumerate(knots):
            main = r(.62,1.31) if i!=2 else r(.56,.89)
            if k==len(knots)-1:
                # The far end has snapped into two uneven, canted pieces.
                place(u,v,main,.60,.61,angle+.37,.44,True)
                place(u+.73*main,v+.09,main*.56,.72,.54,angle+.16,.48)
                n-=2
            for j in range(n):
                s = main if not j and k<len(knots)-1 else .16+.52*r(0,1)**2
                a,dist = r(-pi,pi),d*r(.13,1.39)
                place(u+dist*cos(a),v+dist*.52*sin(a),s,r(.35,.88),
                      r(.32,.81),angle+r(-1.38,1.34),r(.32,.63))
        assert len(batch.centres)==N_RAY_PIECES[i]
        batch.finish()


# Lopsided arcs leave clean silt to the west, NE and between SE and south.
# Azimuth CCW from east, metres from crater centre, (large,small), scale.
RIM = (
    (214,19.1,3,12,.49), (220,17.1,3,14,.72), (248,20.3,4,17,.97),
    (254,18.5,2,9,.48), (308,21.3,3,11,.83), (322,21.2,2,6,.59),
    (77,20.6,1,5,.67), (99,18.7,2,7,.65), (121,18.3,4,12,.83),
)


def rim_point(deg,radius):
    a = radians(deg)
    return LX+radius*cos(a),LY+radius*sin(a)


def shoulder(package):
    """A small local outcrop showing through the inside of the south lip."""
    batch = Family(package,'Little West.shoulder',RIM_SEED+40)
    cuts = [(224,16.9,.53), (230,15.27,1.96), (233.8,14.0,1.22),
            (234.1,16.45,1.45), (241.8,14.38,.64), (238.9,16.83,.77), (237.3,13.1,.56)]
    depths = (.69,.47,.49,.57,.71)
    exposed = (1,2,3,5)
    assert len(cuts)==N_SHOULDER and len(exposed)==N_CREST and len(depths)==N_CAPS
    r = random.Random(RIM_SEED+40).uniform
    for i,(a,d,w) in enumerate(cuts):
        x,y = rim_point(a,d)
        shape, rise, yaw = r(.46,.74), r(.55,.79), radians(a-90)+r(-.39,.31)
        if i==1:
            shape, rise, yaw = .73,.67,-.18
        elif i==2:
            shape, rise, yaw = .43,.56,-.92
        elif i==5:
            shape, rise, yaw = .39,.52,-1.11
        batch.stone(x,y,w,shape,rise,yaw,
                    depths[i] if i<N_CAPS else .43,tilt=r(-.69,.55),lean=r(-.32,.34),
                    fresh=i<N_DARK,crown=i in exposed,
                    tone=(1.31 if i==1 else 1.06 if i in exposed else .94),
                    split_crest=i==1)
    batch.finish()


def rim(package):
    """Loose slabs on rim remnants, with scale falling off along each lobe."""
    assert len(RIM)==N_RIM and sum(z[2] for z in RIM)==N_LARGE
    for i,(a,radius,n,nsmall,scale) in enumerate(RIM):
        batch = Family(package,'Little West.lip.%02d'%(i+1),RIM_SEED+i)
        r = random.Random(RIM_SEED+i).uniform
        for j in range(n):
            size = scale*(r(.96,1.36) if j==0 else r(.48,.93))
            x,y = rim_point(a+(0,3.7,-2.6,6.2)[j]+r(-1.3,1.8),radius+r(-1.31,1.41))
            yaw = radians(a-90)+r(-1.12,1.02)
            width, rise = r(.49,.99),r(.46,.82)
            sink = .5 if not j and i<N_HALF else r(.28,.63)
            if i==2 and j:
                # Lopsided group. The last two slices just breach the silt.
                azimuth, distance, sink = ((251,20.71,.44), (248,19.34,.68),
                                           (246,21.64,.74))[j-1]
                x,y = rim_point(azimuth, distance)
                width *= .74
            elif (i,j) in ((0,1),(1,2),(3,1)):
                sink = .72
            batch.stone(x,y,size,width,rise,yaw,sink,
                        tilt=r(-.46,.57),lean=r(-.23,.24),fresh=j==1)
        for j in range(nsmall):
            if i<N_POCKETS and j<3:
                # Close to the toe of the largest clast, one little patch.
                x,y,s,yaw = batch.centres[0]
                x += (.55+j*.13)*s*cos(yaw)+r(-.27,.27)
                y += (.55+j*.13)*s*sin(yaw)+r(-.27,.27)
            else:
                x,y = rim_point(a+r(-6.3,8.2),radius+r(-3.4,2.6))
            s = scale*(.115+.37*r(0,1)**1.66)
            batch.stone(x,y,s,r(.37,.91),r(.39,.82),r(-pi,pi),r(.31,.62),
                        tilt=r(-.63,.55))
        batch.finish()


def floor(package):
    """Short spill below the lip, without another pile in the centre."""
    batch = Family(package,'Little West.fall',BED_SEED)
    r = random.Random(BED_SEED).uniform
    nb = N_CHIPS-sum(z[3] for z in RIM)
    for j in range(nb):
        a,d = ((235,12.4),(223,10.1),(256,9.5),(137,11.1),(110,8.5))[j%5]
        x,y = rim_point(a+r(-13,12),d+r(-2.32,2.27))
        s = .145+.364*r(0,1)**1.4
        batch.stone(x,y,s,r(.46,.84),r(.38,.76),radians(a)+r(-1.3,1.3),
                    r(.25,.56),tilt=r(-.63,.55))
    batch.finish()


def talus(package):
    """Fans of worn-off pieces round the bases of the shared floor blocks.

    Offsets are measured from the centre of Little West. Concentrate these
    low broken bits on the lit side of the pile and downhill of the ledge.
    """
    deposits = (
        (-7.4,-5.4, 1.43,16), (-8.42,2.65,1.83,9), (-4.2,-3.34,1.5,11),
        (-1.7,-8.11,1.95,17), (.23,-6.02,1.64,10), (-1.55,7.8,1.6,7),
        (-10.6,-10.2,1.5,16), (-7.7,-10.7,1.35,11), (-12.1,-8.06,1.06,8),
    )
    assert sum(n for a,b,extent,n in deposits)==N_TALUS
    batch = Family(package,'Little West.toe chips',TALUS_SEED)
    r = random.Random(TALUS_SEED).uniform
    for u,v,extent,n in deposits:
        for i in range(n):
            a,d = r(-pi,pi),extent*r(.31,1.68)
            w = .08+.32*r(0,1)**2 if i else r(.44,.73)
            batch.stone(LX+u+d*cos(a),LY+v+d*sin(a)*.67,w,r(.37,.87),r(.38,.76),
                        a+r(-.44,.52),r(.33,.58),tilt=r(-.53,.51),tone=r(.86,1.1))
    batch.finish()


def broken_edges(package):
    """Low shards in the gaps along the west and south toes of the pile.

    The high faces in the existing rubble bed otherwise leave an abrupt row
    of triangular shadow tips. Keep some of those fully isolated.
    """
    sites = (
        (-.58,-9.28,.69),(-1.02,-9.64,.42),(-2.13,-8.51,.53),
        (-3.61,-7.07,.51),(-2.69,-6.29,.76),(-.14,-6.53,.52),
        (-8.71,-5.58,.65),(-7.81,-4.11,.58),(-7.38,-4.69,.48),
        (-5.41,-4.79,.59),(-4.81,-4.95,.37),(-4.32,-3.81,.67),
        (-5.18,-.69,.48),(-6.07,.41,.64),(-6.52,1.39,.41),
        (-8.54,2.26,.62),(-4.01,4.54,.78),(-4.57,4.87,.41),
    )
    assert len(sites)==N_SPILL
    batch = Family(package,'Little West.pile edge',SPILL_SEED)
    r = random.Random(SPILL_SEED).uniform
    for i,(x,y,w) in enumerate(sites):
        # Between the tall silhouettes a chip barely clears the powder.
        sink = .19 if i in (4,7,12) else 0.
        batch.stone(LX+x,LY+y,w,r(.54,.85),r(.46,.84),r(-1.02,2.53),
                    r(.21,.52)+sink,tilt=r(-.4,.55),fresh=i%3!=1,tone=r(.96,1.29))
    batch.finish()


def pile_foot(package):
    """Short wedges in the low light between the big blocks on the floor.

    The eastern rim shadows most of this slope. A few splinter tips still
    see the Sun. Leave long dark notches between them and the central pile.
    Offsets from Little West in m, length, thickness ratio, rise, yaw, burial.
    """
    shards = (
        (7.79,-4.21,.74,.74,.94,1.16,.24), (7.85,-3.47,.61,.62,1.12,1.51,.18),
        (7.35,-4.87,.51,.72,.7,.47,.3), (6.21,-4.56,.64,.5,.65,2.1,.27),
        (6.39,-5.34,.72,.66,.8,1.83,.19), (6.32,-5.94,.41,.54,.78,1.13,.23),
        (8.19,-1.12,.77,.48,1.18,1.02,.20), (7.94,-.56,.5,.48,1.19,1.25,.25),
        (4.36,-5.53,.46,.51,.68,-.83,.27), (3.28,-7.39,.41,.48,.62,1.78,.34),
        (3.92,-6.97,.81,.56,.76,1.78,.26), (3.87,-6.23,.52,.62,.53,1.03,.35),
        (1.76,-6.59,.68,.65,.71,2.18,.25), (1.34,-7.12,.39,.71,.67,-.74,.26),
        (-1.21,-6.97,.83,.6,.86,1.72,.31), (-1.16,-6.13,.49,.52,.76,1.32,.36),
        (-1.83,-5.71,.46,.46,.84,-.97,.26), (1.15,-5.31,.43,.62,.92,.49,.21),
        (-2.99,-3.83,.69,.66,.84,1.18,.22), (-6.79,-5.21,.67,.47,.87,1.83,.26),
    )
    assert len(shards)==N_FOOT

    batch = Family(package,'Little West.shadow edge',FOOT_SEED)
    r = random.Random(FOOT_SEED).uniform
    # The narrow wedge at index 6 fits against the east block. Its exact
    # gap is smaller than the conservative footprint check allows.
    for i,(x,y,w,depth,rise,az,bury) in enumerate(shards):
        batch.stone(LX+x, LY+y, w,depth,rise,az,bury,
                    tilt=r(-.44,.53), lean=r(-.42,.42), fresh=i%3!=2,
                    tone=r(.78,1.29), fixed=i==6, detail=7 if w>.62 else 5)
    batch.finish()


# Clusters of broken gravel at the feet of the larger fragments. Keep these
# close to the parent and leave most of the rim and the gaps in the rays bare.
# Each entry is (east, north, spread along and across, direction, count).
GRAVEL = (
    ('q1', Q1[:2], ((1.8,1.8,1.2,.41,-.53,18),(.4,2.87,.74,.28,-.23,9),
                    (1.51,-1.73,1.1,.42,1.04,13))),
    ('v2', V2[:2], ((2.77,-.65,1.76,.52,-1.11,21),
                    (.91,-3.45,1.47,.57,.31,14),(5.57,-1.31,.68,.29,1.,5))),
    ('Worn cup', HOLLOW, ((3.7,1.43,1.27,.46,2.01,19),
                          (-3.11,.14,1.21,.42,2.18,11))),
    ('Little West', (LX,LY), (
        (-9.92,-11.28,1.61,.81,-.91,30),(-8.43,-12.77,1.53,.92,.57,35),
        (-9.6,-14.51,.86,.61,2.36,14),(-7.32,-13.12,1.41,.67,2.84,21),
        (-12.75,-10.87,1.36,.97,1.09,23),(-7.73,-5.69,2.41,1.1,1.21,17),
        (-4.3,-8.81,1.18,.8,-.88,24),(-2.22,-8.65,2.8,1.1,.55,19),
        (11.7,-16.14,1.7,.64,1.51,10),(-7.54,15.2,.88,.71,1.41,17))),
)


def gravel(package):
    total = 0
    for j,(name,(x,y),fans) in enumerate(GRAVEL):
        batch = Family(package,name+'.gravel',GRAVEL_SEED+j)
        r = random.Random(GRAVEL_SEED+j).uniform
        for dx,dy,along,across,angle,n in fans:
            for _ in range(n):
                t,d = r(-pi,pi),r(.15,1.4)
                u,v = along*cos(t)*d,across*sin(t)*d
                width = .072+(.195 if name=='Little West' and dy<-10 else .125)*r(0.,1.)**2
                # The split shelf retains more silt on the sheltered side.
                # Bury the finer gravel in uneven pockets below the crest.
                cover = 0.
                if name=='Little West' and dy < -10:
                    cover = max(0., .24-.74*width)*(.65+.35*cos(3.7*u-1.8*v))
                batch.stone(x+dx+cos(angle)*u-sin(angle)*v,
                            y+dy+cos(angle)*v+sin(angle)*u,
                            width,r(.37,.92),r(.4,.79),angle+r(-1.39,1.21),
                            r(.31,.59)+cover,tilt=r(-.48,.52),tone=r(.84,1.22))
            total += n
        batch.finish()
    assert total==N_GRAVEL


# Offsets from the parent feature in metres, length, breadth and rise as
# fractions of length, yaw, buried fraction, cant, neighbouring splinters.
# Lying in the raking Sun, narrow exposed corners interrupt the long pointed
# shadows. Keep long strips of uninterrupted light wall on either side.
BREAKS = (
    ('Little West.floor seams', (LX,LY), 31418, (
        (-5.73,-7.02,1.03,.68,.68,1.25,.32, .53,4),
        (-5.14,-7.48,.56,.78,.68, .76,.37,-.3,1),
        (-3.81,-7.74,.73,.40,.67,-.29,.43, .55,2),
        (-4.24,-9.03,.68,.53,.46,1.72,.63,-.54,0),
        (-6.12,-2.57,1.12,.57,.79,-.81,.25, .33,5),
        (-5.39,-3.14,.69,.72,.86,-.64,.39,-.24,1),
        (-6.96,-2.29,.62,.71,.47, .36,.51, .39,2),
        (-7.81, .28,.91,.55,.68,1.24,.35,-.43,3),
        (-7.14,-.22,.48,.72,.56, .10,.54, .42,0),
        (-9.69,2.67,.82,.77,.72,-.97,.31, .48,2),
        (-9.83,3.21,.54,.63,.58, .74,.42,-.30,1),
        (-6.46,3.44,.65,.61,.54,-1.24,.53,.52,0),
        (-3.38,5.71,.77,.57,.69, .76,.35,-.30,2),
        ( 7.91,-2.33,.98,.65,1.02,1.15,.25,-.47,2),
        ( 7.32,-.06,.70,.66,.89,-.45,.27, .60,1),
        ( 4.61,-4.52,.87,.57,.81, .82,.31, .51,2),
        ( 3.18,-3.81,.78,.73,.95,-.55,.23,-.29,1),
    )),
    ('Little West.shedding ledge', (LX,LY), 67105, (
        (-8.93,-10.22,.95,.59,.74,-.99,.39, .51,4),
        (-8.14,-10.03,.54,.77,.39,-.53,.49,-.35,1),
        (-7.35,-9.37,.75,.64,.46, .13,.46, .38,3),
        (-6.97,-9.64,.44,.43,.72,-.28,.38,-.61,0),
        (-7.79,-7.42,.86,.52,.51,-.73,.59, .36,2),
        (-7.17,-7.94,.49,.52,.74, .48,.43,-.34,0),
    )),
    ('Worn cup.broken lip', HOLLOW, 82115, (
        (-3.52,-.28,.91,.67,.60,-.97,.55,-.19,3),
        (-3.22,-1.21,.49,.91,.64,-1.21,.53,.25,1),
        (-2.87,-1.56,.43,.47,.77,-.29,.61,-.5,0),
        ( 3.23,-.46,.77,.53,.61,1.44,.38, .64,2),
        ( 3.03,-1.11,.48,.71,.36, .93,.54, .38,0),
    )),
    ('q1.shed base', Q1[:2], 16519, (
        (-3.36,-1.72,.91,.74,.54,-.49,.38, .21,3),
        (-2.79,-1.95,.62,.61,.46,-.36,.55,-.51,1),
        (1.50,1.24,.73,.48,.89,-.82,.34,-.37,2),
        (2.99, .57,.61,.48,.48, .92,.56, .29,0),
    )),
    ('v2.fracture ends', V2[:2], 92017, (
        (2.27,-1.89,.97,.43,.67,-.77,.33,-.56,3),
        (2.80,-2.26,.65,.63,.56, .07,.53, .48,1),
        (3.03, .48,.76,.57,.81,1.25,.34, .44,1),
        (3.14,1.04,.51,.64,.64, .83,.44,-.49,0),
        (1.54,1.77,.62,.45,.68,-.51,.57,-.30,2),
    )),
)


def scatter_breaks(package):
    """Low flakes backing against older fragments, then chips in their lee."""
    for label,(x,y),seed,cuts in BREAKS:
        batch = Family(package,label,seed)
        r = random.Random(seed).uniform
        for i,(u,v,w,b,h,yaw,sink,tilt,n) in enumerate(cuts):
            batch.stone(x+u,y+v,w,b,h,yaw,sink,tilt=tilt,lean=r(-.40,.40),
                        fresh=i%3!=2, crown=(label.endswith('ledge') and i==0),
                        tone=r(.94,1.34)*(.72 if label.startswith('Worn') else 1.),
                        detail=6 if w>.8 else 5 if w>.60 else 4)
        for i,(*_,n) in enumerate(cuts):
            u,v,w,yaw = batch.centres[i]
            for j in range(n):
                a = yaw+r(-.89,.72)+pi*(i%2)
                d = (.39+r(.17,.66))*w
                length = .15+r(0,.33)**1.22
                batch.stone(u+d*cos(a),v+d*sin(a),length,r(.45,.89),r(.42,.86),
                            a+r(-.71,.48),r(.31,.55),tilt=r(-.5,.57),
                            detail=3 if length>.25 else 2)
        batch.finish()


def basal_flakes(package):
    """Upright slivers shed from the sunward ends of the old floor blocks.

    Tight gaps inside the pile admit only a thin edge. Place these by their
    surveyed soil contacts instead of reserving space for a complete disc.
    Long axes are oblique to the seams. Heights fall away from each block.
    """
    facets = (
        # East, north relative to Little West, length, breadth/length,
        # height/length, angle, burial, cant, lean towards the older rock.
        (1.33,-.73, 1.08,.47,1.04,1.34,.22,-.35, .29),
        (1.62,-.56, .73,.56, .79, .81,.37, .46, .27),
        (1.24,-1.27,.54,.46, .62,-.21,.38,-.36,-.52),
        ( .62, .63, .46,.62, .69,-.40,.22,-.43,-.24),
        (7.86,-1.69,.82,.61,1.58, .88,.16, .37, .12),
        (8.26,-1.64,.54,.47, .93,-.34,.34,-.23,-.32),
        (8.54,-1.91,.47,.73, .68, .46,.43, .43,-.47),
        ( .18,-3.38,.86,.55, .85,1.25,.33,-.45, .57),
        (-2.30,-2.57,.83,.46,.87,-1.25,.27, .64,-.57),
        (-2.43,-1.94,.42,.64,.73,-.76,.35,-.39,-.38),
        (-2.11,1.46,.74,.47, .86, .34,.26,-.36,-.23),
        (-.74,3.67, .81,.54, .95,1.45,.23, .52, .37),
        (-.52,4.01, .48,.52, .76,-1.19,.35, .31,-.18),
        (2.49,4.32, .88,.41,1.13,-1.15,.24,-.55,-.26),
    )
    batch = Family(package,'Little West.basal flakes',93587)
    r = random.Random(93587).uniform
    for i,(u,v,w,b,h,a,burial,tilt,lean) in enumerate(facets):
        batch.stone(LX+u,LY+v,w,b,h,a,burial,tilt=tilt,lean=lean,
                    fixed=True,fresh=i%3!=2,detail=7 if w>.79 else 5,
                    tone=r(.84,1.29))
    batch.finish()


def build():
    with base.collection('PASS') as col:
        package = Layout(col, basalt())
        cone(package)
        split(package)
        rays(package)
        shoulder(package)
        rim(package)
        broken_edges(package)
        pile_foot(package)
        floor(package)
        talus(package)
        gravel(package)
        basal_flakes(package)
        scatter_breaks(package)
        assert sum(len(ob.data.polygons) for ob in col.objects) <= MAX_POLYGONS
