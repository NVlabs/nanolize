"""SLA, AS-506. The four moving segments above the fixed lower adapter.

Coordinates are local to each shared Honeycomb empty, origin on the stack
axis at the hinge station. Z points at Columbia, a=0 looks out along -Y,
u is measured around a section in metres and d is radial relief (+out).
The parent Door empties own the entire large motion. No changes to the rig.
The new mesh names start PANELS_Q1 through PANELS_Q4. The four factory
targets retain their PANELS_SLA panel prefix. Only their cut edges move in
modelling. The outer surface and taper stay on the shared stations.
The hardware below is a reconstruction. Keep HINGES aligned with the
S-IVB clamp castings, and keep the forward relief on the inside of the rim.
"""
from math import cos, sin, pi, tau, atan2, exp
from random import Random
from mathutils import Vector, Quaternion
import bpy
import shared
import base

# Single set, 4 quadrants. Count a bisected tape as one run per joint.
SEED = 5060716
NQUADS = 4
SIDES = (-1, 1)
ARC = pi / NQUADS
SPAN = base.SM - base.HINGE
R0, R1 = base.R_STAGE, base.R_SM
TAPER = (R0 - R1) / SPAN
SKIN = .044
KERF = .0044  # half cut under seal
CHAMFER = .021  # inner edge relief at pressure bay
N_ARC = 64
N_UPPER_DOGS = 8
N_SILL_BAYS = 29
HINGES = (-.24, .24)
STIFFENERS = (-.636, -.322, 0., .322, .636)
EDGE_SETS = (.35, 2.12, 5.97)
PATCH_Z = (.66, 1.06, 4.78, 6.05)
SPLICES = (2.58, 2.12, 2.76, 2.344)
LINERS = ('ADA898','A69D8A','AE9F88','B6AA93')
BAY_EDGES = (6,19,32,45,58)
INSERTS = ((.147,1.134),(-.147,1.134),(.503,2.68),(-.503,2.68),
           (.174,3.565),(-.174,3.565),(.42,5.57),(-.42,5.57))
HARNESS = (1,-1,-1,1)
BOND_CLIP_Z = 1.206
BLANKS = ((2,7),(3,4,6),(3,6),(1,2,5))
LAP_Z = 4.275   # painted face sheet lap, RECONSTRUCTION
WRINKLES = ((1.34,5.2), (4.34,), (1.89,), (3.1,))
CORE_CELLS = 376  # apparent openings along a longitudinal shear
CUT_GLINTS = (((1.55,.216),(3.48,.141)), ((4.54,.17),None),
              (None,(1.32,.228)), ((3.67,.109),(5.37,.264)))
# Local failures of the tape bond as (centre, half-length), indexed by hand.
PEELS = (
    (((1.61,.101),(3.77,.284),(5.665,.062)), ((1.76,.166),(4.57,.09))),
    (((2.54,.095),(4.24,.171)), ((.38,.067),(5.51,.16))),
    (((1.65,.13),(3.44,.107)), ((2.36,.078),(4.29,.206))),
    (((1.77,.102),(4.11,.179)), ((2.22,.258),(5.51,.084))),
)
# One or two longer remnants still held in each quadrant.
# Hand, index into PEELS, free length, direction and angle of recoil.
TABS = (((-1,1,.242,1,1.03),), ((-1,1,.183,-1,1.33),(1,1,.096,1,.86)),
        ((-1,1,.156,1,1.18),(1,1,.107,-1,1.04)), ((1,0,.190,-1,1.21),))
DULL = ((-.365,4.255), None, (.195,1.17), (.022,4.292))
OFFSET_TAILS = ((0,1), (3,-1))  # zero-based quadrant and side
COVERS = (((-.552,.407,.222,.158),), (), ((.542,.422,.222,.158),), ((.313,.312,.168,.126),))
PREFIX = 'PANELS_'


def radius(z):
    return R0 - TAPER*z


def skin(a, z, d=0., u=0.):
    a += u / radius(z)
    r = radius(z) + d
    return Vector((r*sin(a), -r*cos(a), z))


def side_vec(a):
    return Vector((cos(a), sin(a), 0.))


def outward(a):
    return Vector((sin(a), -cos(a), 0.))


def rolled_sheet(mat, inside, seed=0):
    """A bonded face sheet, drawn axially. Frequencies in cycles per metre.

    Very little relief in the core-backed skin. The strongest unevenness is
    in the width and colour of the reflection. Use panel angle and axial
    distance so that the mill marks follow the taper as it rolls away.
    """
    nt = mat.node_tree
    link = nt.links.new
    p = nt.nodes.get('Principled BSDF')

    def node(kind, x, y, title):
        n = nt.nodes.new('ShaderNode'+kind)
        n.label = title
        n.location=(x,y)
        return n

    def math(op,a,b,c,x,y,title):
        n=node('Math',x,y,title)
        n.operation=op
        for j,src in enumerate((a,b,c)):
            if src is None:
                continue
            if isinstance(src,(int,float)):
                n.inputs[j].default_value=src
            else:
                link(src, n.inputs[j])
        return n.outputs[0]

    coords = node('TexCoord',-2500,400,'Quadrant axes')
    xyz = node('SeparateXYZ',-2310,400,'Station')
    link(coords.outputs['Object'],xyz.inputs[0])
    xx,yy,zz=xyz.outputs
    neg=math('MULTIPLY',yy,-1,None,-2120,540,'Outward')
    angle=math('ARCTAN2',xx,neg,None,-1930,650,'Arc')
    arc=math('MULTIPLY_ADD',angle,2.65,7.732*seed,-1750,650,'Developed width')
    # Shared paint recipe but independent passes on four skins.
    obj = node('ObjectInfo',-2140,140,'Spray lot')
    drift=math('MULTIPLY_ADD',obj.outputs['Random'],4.12,zz,-1910,170,'Axial offset')
    uv=node('CombineXYZ',-1540,500,'Mill axes')
    link(arc,uv.inputs[0])
    link(drift,uv.inputs[1])

    def grain(y,sx,sy,title,detail):
        mult=node('VectorMath',-1340,y,title)
        mult.operation='MULTIPLY'
        link(uv.outputs[0],mult.inputs[0])
        mult.inputs[1].default_value=(sx,sy,1.)
        noise=node('TexNoise',-1140,y,title)
        noise.inputs['Scale'].default_value=1.
        noise.inputs['Detail'].default_value=detail
        noise.inputs['Roughness'].default_value=.55
        link(mult.outputs[0],noise.inputs['Vector'])
        return noise.outputs['Fac']

    broad=grain(900,3.75 if inside else 4.1,3.15 if inside else 2.3,'Pressure variations',2.4)
    draw=grain(535,47 if inside else 26,4.65 if inside else 3.5,'Draw marks' if inside else 'Overlap of spray passes',2.)
    micro=grain(145,61,58,'Etched grain' if inside else 'Paint stipple',2.25)
    marks=math('MULTIPLY_ADD',draw,.67 if inside else .42,micro,-898,730,'Finish grain')
    tone=math('MULTIPLY_ADD',broad,1.46 if inside else 1.25,marks,-703,870,'Bond to sheet')
    gain=.263 if inside else .368
    rel=math('MULTIPLY_ADD',tone,gain,-(1.565 if inside else 1.335)*gain,-520,940,'Lot variation')
    lot=node('Attribute',-518,1150,'Bonded sheet stock')
    lot.attribute_name='PANELS_sheet'
    value=math('ADD',rel,lot.outputs['Fac'],None,-316,995,'Reflectance')
    if inside:
        # The mill grain is subdued. The wider variation follows the
        # clamped bond lines and patches of satin left by the final wipe.
        wash=grain(-335,3.85,1.23,'Conversion coating',2.7)
        variation=math('MULTIPLY_ADD',wash,.49,-.245,-903,-301,'Unpolished patches')
        station=math('PINGPONG',angle,.159,None,-1650,1260,'Distance to nearest web')
        w=math('MULTIPLY_ADD',broad,.011,.029,-1060,1260,'Bond track')
        margin=math('SUBTRACT',w,station,None,-835,1260,'Bond shoulder')
        mask=math('MULTIPLY',margin,135.,None,-640,1390,'Pressure print')
        mask.node.use_clamp=True
        # Two dull lines of squeeze-out beside each hat section and a
        # strip where the primed face was wiped before the jig was lifted.
        skirt=math('SUBTRACT',station,w,None,-866,1635,'Edge of pressure bar')
        clean=math('MULTIPLY_ADD',skirt,-86.,1.,-664,1635,'Wiped alloy')
        clean.node.use_clamp=True
        edge=math('SUBTRACT',clean,mask,None,-461,1635,'Outer strip')
        coat=math('MULTIPLY_ADD',mask,-.284,variation,-421,1380,'Primer margin')
        film=math('MULTIPLY_ADD',edge,.142,coat,-242,1380,'Clean margin')
        value=math('ADD',value,film,None,-112,1140,'Inner sheet')
    else:
        # Two bonded sheets sprayed separately, then a narrow hand pass
        # across the join. Keep both near the factory white.
        ahead=math('GREATER_THAN',zz,LAP_Z,None,-868,1350,'Forward sheet')
        gain=math('MULTIPLY_ADD',ahead,-.096,.951,-660,1350,'Paint pickup')
        # Roller pickup and the small overlap left by the pressure shoe
        # either side of the split. The broad clean topcoat stays continuous.
        passline=grain(-340,2.85,.75,'Spray overlap',2.15)
        coat=math('MULTIPLY_ADD',passline,.281,-.1405,-890,-345,'Spray lot')
        face=math('ADD',value,coat,None,-495,1340,'Spray direction')
        az=math('ABSOLUTE',angle,None,None,-1520,1580,'Seam station')
        margin=math('MULTIPLY_ADD',broad,-.018,ARC-.030,-1240,1580,'Primer edge')
        bleed=math('SUBTRACT',az,margin,None,-994,1560,'Jig track')
        wipe=math('MULTIPLY',bleed,87.,None,-709,1590,'Final touch-up')
        wipe.node.use_clamp=True
        pickup=math('MULTIPLY_ADD',wipe,-.139,gain,-435,1540,'Gasket margin')
        value=math('MULTIPLY',face,pickup,None,-112,1140,'Enamel')
    clr=node('VectorMath',-106,890,'Finish tint')
    clr.operation='SCALE'
    clr.inputs[0].default_value=tuple(mat.diffuse_color)[:3]
    link(value,clr.inputs['Scale'])
    tint=clr.outputs[0]
    if inside:
        # A narrow, broken margin of pigmented adhesive on the exposed
        # inner face. Mask by developed distance to the two cuts and sills.
        aa=math('ABSOLUTE',angle,None,None,-1650,1990,'Unsigned arc')
        gap=math('SUBTRACT',ARC,aa,None,-1450,1990,'Seam angle')
        rad=math('MULTIPLY_ADD',zz,-TAPER,R0,-1450,1810,'Cone radius')
        u=math('MULTIPLY',gap,rad,None,-1230,1990,'Joint distance')
        remain=math('SUBTRACT',SPAN,zz,None,-1670,2190,'Forward end')
        heel=math('MINIMUM',remain,zz,None,-1460,2190,'End distance')
        near=math('MINIMUM',heel,u,None,-1030,2150,'Nearest return')
        wide=math('MULTIPLY_ADD',broad,.217,.093,-1060,1880,'Binder wipe')
        tail=math('SUBTRACT',wide,near,None,-821,2110,'Bond bed')
        bound=math('MULTIPLY',tail,10.4,None,-629,2020,'Wiped fringe')
        bound.node.use_clamp=True
        stain=math('MULTIPLY',bound,marks,None,-401,1930,'Discoloured primer')
        smear=node('MixRGB',-100,1840,'Return residue')
        smear.blend_type='MULTIPLY'
        link(stain,smear.inputs[0])
        link(tint,smear.inputs[1])
        smear.inputs[2].default_value=(.478,.387,.315,1.)
        tint=smear.outputs[0]
    link(tint,p.inputs['Base Color'])
    rough=math('MULTIPLY_ADD',marks,.148 if inside else .316,mat.roughness-(.114 if inside else .232),-400,480,'Local polish')
    if inside:
        # Each bay is a length of cut stock. Preserve the longer strokes
        # of the wipe even when the light runs across a butt strap.
        streaks=grain(-732,11.,1.73,'Axial wipe',2.25)
        rub=math('MULTIPLY_ADD',streaks,.205,-.1025,-865,-670,'Wipe pressure')
        polish=math('MULTIPLY_ADD',film,-.424,rub,-656,-669,'Pressed liner gloss')
        spread=math('ADD',polish,rough,None,-464,-662,'Mill finish')
        floor=math('MAXIMUM',spread,.226,None,-272,-660,'Satin lower bound')
        rough=math('MINIMUM',floor,.59,None,-90,-665,'Dull upper bound')
    link(rough,p.inputs['Roughness'])
    relief=math('MULTIPLY_ADD',marks,.059 if inside else .095,broad,-615,155,'Lapped skin')
    bump=node('Bump',-375,134,'Restrained deformation')
    bump.inputs['Strength'].default_value=.68
    bump.inputs['Distance'].default_value=.0057 if inside else .0049
    if inside:
        # Shallow telegraphing at the web. The metal remains bonded and
        # the long central part of each bay stays smooth.
        relief=math('MULTIPLY_ADD',mask,-.21,relief,-620,-130,'Clamp impression')
    link(relief,bump.inputs['Height'])
    link(bump.outputs['Normal'],p.inputs['Normal'])
    if inside:
        p.inputs['Anisotropic'].default_value=.415
        tangent=node('Tangent',-380,-75,'Turned strip')
        tangent.direction_type='RADIAL'
        tangent.axis='Z'
        link(tangent.outputs[0],p.inputs['Tangent'])
    p.location=(228,640)
    nt.nodes['Material Output'].location=(594,640)


def finishes():
    # The topcoat and four liner shaders expect the face attribute on
    # the shared meshes. Use fairing for enamel on any new hardware.
    k = shared._Kit('PANELS_Finish')
    m = k.mat
    result = dict(
        enamel=m('Porcelain topcoat',shared.PORCELAIN,.059,.425),
        fairing=m('Fairing lacquer',shared.PORCELAIN,.10,.416,noise=16,bump=.00048),
        chalk=m('Matte touchup','DBDAD0',.095,.53,noise=12,bump=.0005),
        lap=m('Painted overlap','DEDCCF',.095,.49,noise=15,bump=.0005),
        score=m('Seal crease','878271',.325,.46,noise=46,bump=.0008),
        dustcoat=m('Chalked primer','C7C4B5',.13,.537,noise=24,bump=.00065),
        washer=m('Sealed heads','908C80',.41,.431,noise=29,bump=.00034),
        residue=m('Bond wipe','9D9787',.68,.445,noise=30,bump=.00024),
        liner=[m('Alclad %d'%(i+1),tone,(.783,.795,.738,.712)[i],(.335,.361,.365,.337)[i]) for i,tone in enumerate(LINERS)],
        rail=m('Formed channel','B4AC99',.72,.363,noise=18,bump=.0005),
        heel=m('Alclad straps','ADA490',.57,.402,noise=28,bump=.00035),
        shoulder=m('Rolled bead','BFC0B7',.68,.306,noise=19,bump=.00052),
        collar=m('Cold rolled return','867C6A',.60,.416,noise=24,bump=.0006),
        web=m('Anodized web','625846',.61,.481,noise=17,bump=.00029),
        tape=m('Heat seal','CECBBD',.18,.465,noise=26,bump=.00076),
        base=m('Lapped strip','C8C5B9',.39,.415,noise=13,bump=.0004),
        silver=m('Dural',shared.DURAL,.78,.355,noise=30,bump=.00028),
        dull=m('Cold pressed','777876',.75,.43,noise=11,bump=.00046),
        bright=m('Shear','D6D6CC',.81,.29,noise=40,bump=.0006),
        core=m('Honeycomb','393431',.47,.514,noise=78,bump=.0016),
        scorch=m('Spent joint compound','59493B',.21,.61,noise=21,bump=.0021),
        char=m('Split elastomer','38322D',.13,.532,noise=33,bump=.0018),
        sleeve=m('Cable sheath','A3A29B',.22,.408,noise=39,bump=.00045),
        torn=m('Bare shear foil','B3A78C',.76,.326,noise=39,bump=.0016),
        shadow=m('Parkerized','343433',.59,.45),
        copper=m('Harness wrap','9C6B40',.48,.43),
        flex=m('Line',shared.CARBON,.2,.48),
    )
    rolled_sheet(result['enamel'],False)
    for i,sheet in enumerate(result['liner']):
        rolled_sheet(sheet,True,i+1)
    return result


class Batch:
    """One local, multi-finish mesh per group of related parts."""
    def __init__(self, parent, title):
        self.parent = parent
        self.name = PREFIX + parent['quadrant'] + '.' + title
        self.v, self.f, self.indices, self.mats = [], [], [], []

    def face(self, face, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        self.f.append(tuple(face))
        self.indices.append(self.mats.index(mat))

    def loft(self, rings, mat, close=True):
        """Connect a series of sections. Winding as seen looking upstream."""
        start = len(self.v)
        n = len(rings[0])
        for row,ring in enumerate(rings):
            self.v.extend(ring)
            if row==0:
                continue
            k = start+n*(row-1)
            for i in range(n if close else n-1):
                a = k+i
                b = k+(i+1)%n
                self.face((a,b,b+n,a+n), mat[i] if isinstance(mat,list) else mat)
        if close:
            self.face(range(start+n-1,start-1,-1),mat[0] if isinstance(mat,list) else mat)
            self.face(range(len(self.v)-n,len(self.v)),mat[0] if isinstance(mat,list) else mat)

    def along(self, a, z0, z1, section, mat, n=1):
        # clock-wise in (u,d), from the foot toward the narrow end
        rings=[]
        for i in range(n+1):
            z = z0+(z1-z0)*i/n
            rings.append([skin(a,z,d,u) for u,d in section])
        self.loft(rings,mat)

    def around(self, a0, a1, section, mat, n=N_ARC):
        # counter-clockwise in (z,d), starting from the -X edge
        self.loft([[skin(a0+(a1-a0)*i/n,z,d) for z,d in section] for i in range(n+1)],mat)

    def patch(self, a, u, z, w, h, bottom, top, mat, n=2):
        sec = [(z-h/2,bottom),(z+h/2,bottom),(z+h/2,top),(z-h/2,top)]
        self.around(a+(u-w/2)/radius(z), a+(u+w/2)/radius(z), sec,mat,n)

    def pin(self, p, axis, dims, mat, n=10, phase=0.):
        v = Vector(axis).normalized()
        x = v.orthogonal().normalized()
        y = v.cross(x)
        spokes = [cos(tau*j/n+phase)*x+sin(tau*j/n+phase)*y for j in range(n)]
        rings = [[Vector(p)+d*v+r*t for t in spokes] for d,r in dims]
        self.loft(rings,mat)

    def plate(self, a, u, z, width, height, d0, d1, mat, mitre=.009, bevel=.002):
        """Clipped pressed plate with a folded return at the exposed face."""
        direction = 1 if d1>d0 else -1
        if bevel > abs(d1-d0)*.8:
            bevel=abs(d1-d0)*.8
        rings=[]
        for depth,b in ((d0,0.),(d1-direction*bevel,0.),(d1,bevel)):
            x,y=width*.5-b,height*.5-b
            r=min(mitre-.53*b,.91*x,.91*y)
            poly=[(-x+r,-y),(x-r,-y),(x,-y+r),(x,y-r),(x-r,y),(-x+r,y),(-x,y-r),(-x,-y+r)]
            rings.append([skin(a,z+dv,depth,u+du) for du,dv in poly[::direction]])
        self.loft(rings,mat)

    def line(self,points,r,mat,n=7):
        """Transport sections around a restrained wire or bead."""
        axis = (points[1]-points[0]).normalized()
        x = axis.orthogonal().normalized()
        rings=[]
        for j,p in enumerate(points):
            v = (points[min(j+1,len(points)-1)]-points[max(0,j-1)]).normalized()
            x = (x-x.dot(v)*v).normalized()
            y = v.cross(x)
            rad = r[j] if type(r) in (tuple,list) else r
            rings.append([p+rad*(cos(tau*i/n)*x+sin(tau*i/n)*y) for i in range(n)])
        self.loft(rings,mat)

    def screw(self,p,v,rad,mat,phase=0.):
        self.pin(p,v,[(-.002,rad),(.0025,rad),(.006,rad*.63)],mat,8,phase=phase)

    def finish(self, sharp=.28):
        if not self.f:
            return
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',self.indices)
        me.polygons.foreach_set('use_smooth',[True]*len(self.f))
        me.update()
        me.set_sharp_from_angle(angle=sharp)
        o = bpy.data.objects.new(self.name,me)
        base.collection('PANELS').objects.link(o)
        o.parent = self.parent
        return o


class Panel:
    def __init__(self,i,m):
        self.i, self.m = i,m
        self.root = base.part('Panel%d'%(i+1))
        self.root['quadrant'] = 'Q%d'%(i+1)
        self.liner = self.m['liner'][i]

    def batch(self, label):
        return Batch(self.root,label)

    def shell(self):
        # Keep the four original target meshes and all pivots. Substitute
        # actual formed profiles for the kit's round rods and conical blocks.
        for obj in self.root.children:
            if obj.name.startswith(('PANELS_Hoop','PANELS_Internal rail',
                                    'PANELS_Joint','PANELS_Spring cap')):
                obj.hide_render = True
                obj.hide_set(True)
            if obj.name.startswith('PANELS_SLA panel'):
                me = obj.data
                me.materials[0] = self.m['enamel']
                me.materials[1] = self.liner
                me.materials[2] = self.m['silver']
                me.materials.append(self.m['core'])
                # The first two runs of 64 polygons are the outer and inner
                # faces of the factory part. Give the sheet runs a small
                # pickup from adjacent batches of coating.
                attr = me.attributes.new('PANELS_sheet','FLOAT','FACE')
                r = Random(SEED+19*self.i)
                inner_gain = [r.uniform(.884,1.096) for j in range(6)]
                outer_gain = [r.uniform(.948,1.016) for j in range(4)]
                for f in me.polygons:
                    j = f.index%N_ARC
                    bay = sum(j>=k for k in BAY_EDGES)
                    gain = (outer_gain[j//16] if f.index<N_ARC else inner_gain[bay])
                    attr.data[f.index].value=gain
                for f in me.polygons[-2:]:
                    f.material_index=3
                # Retreat the score line under the seal, scallop the seat
                # under each fixed barrel and relieve the INSIDE corner
                # of the SM rim. During the first half-frame of opening
                # the inboard corner moves forward as it swings clear.
                # Leave the white outer mould line at the factory datum.
                for v in me.vertices:
                    j = v.index%(N_ARC+1)
                    a = ARC*(2*j/N_ARC-1)
                    inside = v.index>=2*(N_ARC+1)
                    z=v.co.z
                    if z<.1:
                        z=.0081 if min(abs(a-ang) for ang in HINGES)<.052 else .0003
                    elif inside:
                        z=SPAN-CHAMFER
                    u=KERF if j==0 else (-KERF if j==N_ARC else 0.)
                    v.co=skin(a,z,-SKIN if inside else 0.,u)
                me.update()
                # With these very long quads, blending the two end returns
                # into the axial faces pulls the terminator across metres of
                # skin. Preserve the cone normal right to both cut edges.
                normals=[]
                for f in me.polygons:
                    for vi in f.vertices:
                        p=me.vertices[vi].co
                        n=Vector((p.x,p.y,0)).normalized()
                        n.z=TAPER
                        if f.index>=N_ARC:
                            n.negate()
                        normals.append(n.normalized() if f.use_smooth else f.normal.copy())
                me.normals_split_custom_set(normals)
                me.update()

    def painted_lap(self):
        """Low transverse joint under the final coat. Follow the original
        64 chords exactly so that a shallow step holds across the shadow."""
        g,m = self.batch('Bond line'),self.m
        r = Random(SEED+33*self.i)
        rings=[]
        for j in range(1,N_ARC):
            a = ARC*(2*j/N_ARC-1)
            z = LAP_Z + r.uniform(-.0012,.0012)
            lip = r.uniform(.0023,.0036)
            rings.append([skin(a,z+dz,d) for dz,d in
                          ((-.029,-.0006),(.026,-.0006),(.024,.00086),(.004,lip),
                           (-.005,.0005),(-.009,.0013),(-.028,.0006))])
        g.loft(rings,[m[k] for k in ('lap','lap','lap','washer','chalk','lap','lap')])
        g.finish(.22)

    def end_sills(self):
        g,m = self.batch('End sills'),self.m
        # Return section on the inside, shallower at the SM shield. Keep
        # the outer arc of the lower return above the fixed hinge barrels.
        for z,w,h in ((.084,.073,.041),(SPAN-.073,.046,.014)):
            b = -SKIN+.0015
            sec = [(-w,b),(-w,b-.008),(-w+.018,b-.009),
                   (-w+.026,b-h),(-w+.030,b-h-.003),(w-.024,b-h-.003),
                   (w-.020,b-h),(w-.012,b-.007),(w,b-.005),(w,b)]
            profile=[(z+dz,d) for dz,d in sec]
            mats=[m['rail']]*len(sec)
            mats[1]=m['scorch']
            mats[2]=m['web']
            mats[3]=m['collar']
            mats[4]=m['shoulder']
            mats[5]=m['silver']
            mats[6]=m['web']
            mats[7]=m['collar']
            g.around(-ARC+.017, ARC-.017, profile,mats)
        g.around(-ARC+.001,ARC-.001, [(.0082,-.017),(.053,-.004),(.053,.006),
                      (.047,.009),(.046,.013),(.042,.017),(.015,.017),(.0082,.009)],m['base'])
        # Compression lands. Interrupt the softer seal at the jaws.
        for a0,a1 in ((-ARC+.018,-.29),(-.19,.19),(.29,ARC-.018)):
            g.around(a0,a1,[(.0013,-.036),(.0013,-.009),(.0001,.008),
                            (.012,.008),(.016,-.036)][::-1],[m['web'],m['char'],m['dull'],m['scorch'],m['char']],n=21)
        g.around(-ARC+.007,ARC-.007,[(.040,-.081),(.045,-.092),(.059,-.092),
                       (.063,-.084),(.061,-.08)],m['scorch'])
        # Three spliced segments which back the aft rim.
        for a0,a1 in ((-.755,-.323),(-.318,.305),(.311,.755)):
            g.around(a0,a1,[(.121,-.081),(.125,-.087),(.137,-.087),(.140,-.071),
                  (.128,-.063)],m['rail'],n=23)
        for j in range(N_SILL_BAYS):
            a=ARC*((j+.5)*2/N_SILL_BAYS-1)
            if min(abs(a-h) for h in HINGES)<.055:
                continue
            # Roll the countersinks into the flanges rather than laying
            # down another course of high-contrast rivets across the paint.
            axis=outward(a)+Vector((0,0,TAPER))
            g.screw(skin(a,.029,.016),axis,.010,m['base'])
            g.screw(skin(a,.094,-.086),-axis,.011,m['silver'])
        for a in (-.50,.48):
            g.plate(a,0,.087,.134,.063,-.083,-.092,m['rail'],.012)
            for s in SIDES:
                g.screw(skin(a,.085,-.092,s*.048),-outward(a),.012,m['bright'])
        g.finish()

    def locking_band(self):
        """Low-profile SM restraint shoe tapes and lapped inboard hoop."""
        g,m = self.batch('Locking band'),self.m
        sec = [(-.112,-.002),(-.006,-.002),(-.006,.01),(-.013,.016),
               (-.029,.016),(-.034,.009),(-.093,.008),(-.098,.013),(-.106,.013),(-.112,.007)]
        g.around(-ARC+.002,ARC-.002,[(SPAN+z,d) for z,d in sec],m['base'])
        g.around(-ARC+.003,ARC-.003,[(SPAN+z,d) for z,d in
                       [(-.028,.006),(-.008,.006),(-.008,.017),(-.027,.017)]],m['silver'])
        # Recessed inner ring. A narrow shadow separates the two steps.
        g.around(-ARC+.012,ARC-.012,[(SPAN+z,d) for z,d in
                       [(-.041,-.044),(-.041,-.056),(-.031,-.060),(-.024,-.055),(-.022,-.040)]],
                 m['dull'])
        for j in range(N_UPPER_DOGS):
            a=ARC*((j+.5)*2/N_UPPER_DOGS-1)
            g.plate(a,0,SPAN-.072,.117,.102,.003,.015,m['tape'],.016)
            g.plate(a,0,SPAN-.070,.077,.058,.013,.020,m['base'],.009)
            g.plate(a,0,SPAN-.074,.136,.063,-.057,-.065,m['collar'] if j%3 else m['dull'],.011)
            for s in SIDES:
                axis=outward(a)+Vector((0,0,TAPER))
                g.screw(skin(a,SPAN-.068,.019,.023*s),axis,.011,m['dull'])
                g.screw(skin(a,SPAN-.074,-.064,.045*s),-axis,.010,m['silver'])
            if j in (0,2,5,7):
                # A few keepers wrap the cut face. Inner edge set back on
                # the clearance chamfer, out of the SM's departure path.
                land=[(SPAN+z,d) for z,d in ((-.045,-.04),(-.026,-.06),(-.021,-.044),
                                                   (-.003,-.003),(-.005,.009),(-.027,.009))]
                g.around(a-.017,a+.017,land,m['base'],n=3)
        g.finish()

    def stiffeners(self):
        g,m = self.batch('Stiffeners'),self.m
        for j,a in enumerate(STIFFENERS):
            w = (.039,.047,.061,.047,.039)[j]
            h = (.020,.027,.035,.027,.020)[j]
            d = -SKIN+.001
            # Bent feet sandwich the bonded line. The flanges run out
            # diagonally at each end under the two curved sill members.
            prof = [(-w,d),(w,d),(w,d-.005),(.63*w,d-.006),
                    (.44*w,d-h),(.35*w,d-h-.003),(-.35*w,d-h-.003),
                    (-.44*w,d-h),(-.63*w,d-.006),(-w,d-.005)]
            rings=[]
            for z,scale in ((.133,.62),(.206,1.),(.914,1.),(2.6,1.),
                            (4.603,1.),(SPAN-.232,1.),(SPAN-.100,.305)):
                rings.append([skin(a,z,d+(v-d)*scale,u*(1.26-.26*scale)) for u,v in prof])
            face=[m['rail']]*len(prof)
            face[3]=face[7]=m['web']
            face[4]=face[6]=m['shoulder']
            face[2]=face[8]=m['collar']
            face[5]=m['heel'] if j in (0,4) else m['rail']
            g.loft(rings,face)
            if j!=2:
                self.rail_saddle(g,j,a,w,h)
            # Thin backing straps at the end fittings. The widest pair
            # nest under the main stringer, others are small and flush.
            for z in (.233,SPAN-.183):
                g.plate(a,0,z,2*w+.043,.218,-.042,-.048,m['rail'],.017)
                for s in SIDES:
                    g.screw(skin(a,z,-.048,s*(w+.009)),-outward(a),.009,m['silver'])
            if j==2:
                self.splice(g,a,d-h,SPLICES[self.i])
        g.finish()

    def rail_saddle(self,g,j,a,w,h):
        """Folded splice clips. The wiped centre of the bend catches
        the reflection, leaving the two crimped ends in the primer."""
        m=self.m
        r=Random(SEED+23*self.i+37*j)
        z=LAP_Z+r.uniform(-.003,.003)
        crown=-SKIN-h-.010
        def band(t,foot,d):
            # The centre of each pressing arches slightly over the rib.
            section=[(-foot,-.046),(foot,-.046),(foot,d),(.81*w,d-.002),
                     (.50*w,crown+.004),(.39*w,crown),(-.39*w,crown),
                     (-.50*w,crown+.004),(-.81*w,d-.002),(-foot,d)]
            return [skin(a,z+t,q,u) for u,q in section]
        rings=[band(t,foot,d) for t,foot,d in
               ((-.049,.057,-.052),(-.033,.103,-.054),(.031,.103,-.054),(.047,.060,-.052))]
        mats=[m['collar']]*10
        mats[2]=mats[8]=m['heel']
        mats[4]=mats[6]=m['silver']
        mats[5]=m['shoulder'] if r.random()>.23 else m['heel']
        g.loft(rings,mats)
        # Return under two flanks of the laminated butt joint. Keep
        # the narrow contact shadow, no rivet rows across the liner.
        for s in SIDES:
            offset=.126 if j in (1,3) else .097
            u=.52*w
            section=[(-u,-.047),(u,-.047),(u,-.052),(.76*u,crown+.002),
                     (-.76*u,crown+.002),(-u,-.052)]
            t0,t1=sorted((z+.045*s,z+offset*s))
            g.along(a,t0,t1,section,m['heel'])

    def splice(self, g, a, d, z):
        """Staggered cold formed saddle bolted across the primary join."""
        m=self.m
        g.plate(a,0,z,.224,.369,-.042,-.048,m['collar'],.035)
        # Thin sleeve follows the crown and flares outward at the feet.
        crown=[(-.085,-.047),(.085,-.047),(.085,-.056),(.042,-.057),
               (.029,d-.008),(.024,d-.012),(-.024,d-.012),
               (-.029,d-.008),(-.042,-.057),(-.085,-.056)]
        g.along(a,z-.110,z+.110,crown,[m[k] for k in
                ('dull','web','silver','dull','silver','shoulder','silver','dull','silver','web')])
        for s in SIDES:
            for dz in (-.071,.071):
                g.screw(skin(a,z+dz,-.056,s*.063),-outward(a),.016,m['shadow'])
        for dz in (-.065,0,.065):
            g.screw(skin(a,z+dz,d-.012),-outward(a),.010,m['bright'])

    def doubler(self):
        """Flush Alclad strap under the stringers backing the sheet join.
        The centre track at the harness stays uninterrupted."""
        g,m=self.batch('Doubler'),self.m
        r=Random(SEED+315*self.i)
        prof=((-.054,-.043),(-.053,-.046),(-.047,-.046),(-.044,-.0475),
              (.040,-.0475),(.045,-.046),(.051,-.046),(.052,-.043))
        mats=[m[k] for k in ('web','shoulder','silver','heel','web','rail','web','rail')]
        angle=ARC*(1.-2./N_ARC)
        g.around(-angle,angle,[(LAP_Z+z,d) for z,d in prof],mats,n=N_ARC-2)
        for a in STIFFENERS:
            for side in SIDES:
                # Both sides of each web transfer the shear into the strap.
                for u in ((.158,.213) if not a else (.077,.137)):
                    z=LAP_Z+r.uniform(-.004,.004)
                    p=skin(a,z,-.054 if a and u<.09 else -.047,side*u)
                    axis=-outward(a)-Vector((0,0,TAPER))
                    mat=m['silver'] if r.random()<.82 else m['dull']
                    g.pin(p,axis,[(-.002,.015),(.003,.014),(.007,.010)],mat,8)
        g.finish()

    def liner_inserts(self):
        """Potted inserts in the inboard sheet. One pair takes the
        handling fixture, the aft socket beside the harness takes a bond."""
        m,g=self.m,self.batch('Tooling inserts')
        r=Random(SEED+27*self.i)
        for j,(a,z) in enumerate(INSERTS):
            s=1 if a>0 else -1
            if j in (2,3) and s!=HARNESS[self.i]:
                continue
            if j in (4,5) and s==HARNESS[self.i]:
                continue
            axis=-outward(a)-Vector((0,0,TAPER))
            p=skin(a,z,-SKIN)
            theta=r.uniform(-.32,.32)
            live=j<2 and s==HARNESS[self.i]
            blank=j in BLANKS[self.i] or live
            if j in (0,3,5,6):
                # A short wipe ends on one side of the insert.
                arc=[]
                length=r.uniform(.066,.084)
                clock=r.uniform(-.44,.48)
                for k in range(12):
                    y=k/6.-.68
                    du=r.uniform(.037,.056)*(1.-.6*y*y)
                    mid=.005*sin(2.7*y)+y*length*clock
                    dz=y*length
                    arc.append([skin(a,z+dz,-SKIN+d,u+mid) for u,d in
                                ((-du,.0016),(du,.0016),(du,-.00045),(-du,-.00045))])
                g.loft(arc,m['residue'])
            # Different diameters on the handling and indexing holes.
            w=.038 if j<2 else (.036 if j<6 else .025)
            if j in (2,3,4,5):
                # Load spreader under a removable tie-down. A scuffed end
                # of bare sheet marks which way the tang was extracted.
                g.plate(a,0,z,.139,.211,-.043,-.049,m['collar'],.035)
                g.plate(a,0,z,.120,.196,-.048,-.053,m['heel'],.032)
                p=skin(a,z,-.052)
                for k in SIDES:
                    anchor=skin(a,z+k*.069,-.053,k*s*.019)
                    g.screw(anchor,axis,.014,m['silver'] if k==s else m['dull'])
                g.plate(a,-s*.041,z-.003,.020,.082,-.052,-.056,m['silver'],.007,.001)
            g.pin(p,axis,[(-.001,w),(.0026,w),(.0032,.91*w)],m['web'],16)
            g.pin(p,axis,[(.002,.81*w),(.005,.80*w),(.007,.63*w)],
                  m['silver'] if blank else m['rail'],16)
            if blank:
                g.pin(p,axis,[(.005,.49*w),(.011,.48*w),(.013,.38*w)],m['silver'],6,theta)
                g.pin(p,axis,[(.012,.21*w),(.0136,.21*w)],m['web'],6,theta)
            else:
                g.pin(p,axis,[(.006,.47*w),(.0075,.43*w)],m['shadow'],12)
            if j==0:
                for v in (-.033,.033):
                    q=skin(a,z+v,-SKIN,s*.057)
                    g.pin(q,axis,[(-.001,.012),(.0025,.012),(.004,.009)],m['dull'],9)
        g.finish(.24)

    def ground_braid(self):
        """Short bonding braid trapped under a line clip and an insert nut.
        The rolled edge lifts clear of the liner between the two crimps."""
        g,m=self.batch('Bonding jumper'),self.m
        s=HARNESS[self.i]
        r=Random(SEED+41*self.i)
        a,z=INSERTS[0 if s==1 else 1]
        rings=[]
        rise=r.uniform(.045,.069)
        bow=r.uniform(-.052,-.014)
        for j in range(25):
            t=j/24
            arc=sin(pi*t)**2
            u=s*.115*(1-t)+t*a*radius(z)
            zz=BOND_CLIP_Z*(1.-t)+z*t+arc*(bow+.015*sin(6*t))
            d=-.055*(1.-t)-.052*t-arc*(rise+.006*cos(8*t))
            roll=.56*sin(2*pi*t)+r.uniform(-.09,.09)
            w=.0147 if 2<j<22 else .015
            path=[]
            for x,y in ((-w,-.0016),(w,-.0016),(w,.0016),(-w,.0016)):
                path.append(skin(0,zz+x*cos(roll)-y*sin(roll),d+y*cos(roll)+x*sin(roll),u))
            rings.append(path[::s])
        g.loft(rings,[m['dull'],m['silver'],m['dull'],m['silver']])
        for k in (2,21):
            pts=[sum(row,Vector())*.25 for row in rings[k:k+2]]
            g.pin(pts[0],pts[1]-pts[0],[(-.007,.009),(-.004,.012),(.014,.012),(.017,.009)],m['base'],10)
        g.finish(.4)

    def clipped_line(self):
        """One thin, laced run tucked against the main channel. Local elbows
        take up the slight difference in length around the join."""
        g,m = self.batch('Clipped line'),self.m
        s=HARNESS[self.i]
        r=Random(SEED+97*self.i)
        z_splice=SPLICES[self.i]
        path=[(.106,.292,-.087),(.136,.260,-.08),(.160,.233,-.076),
              (.175,.202,-.070),(.199,.103,-.065),(.215,.079,-.063),(.248,.067,-.059)]
        clips=(.31,BOND_CLIP_Z,z_splice-.19,z_splice+.195,4.13,5.486,SPAN-.277)
        for l,h in zip(clips[:-1],clips[1:]):
            path.append((l,.067,-.057))
            bridge=(l<z_splice<h)
            for k in range(1,6):
                t=k/6
                lift=.048 if bridge else r.uniform(.013,.022)
                path.append((l+(h-l)*t,.067+lift*sin(t*pi)**2,-.058-r.uniform(.007,.014)*sin(t*pi)))
        path.extend([(clips[-1],.067,-.057),(SPAN-.216,.069,-.058),(SPAN-.18,.082,-.06),
                     (SPAN-.169,.103,-.063),(SPAN-.156,.202,-.065),(SPAN-.134,.226,-.067)])
        points=[skin(0,z,d,s*u) for z,u,d in path]
        g.line(points,.0092,m['flex'],8)
        # Crimped, two-tone strain relief where the bundle turns round
        # the splice. One clamp at the top is left unpainted.
        for k in (2,17,22,37):
            start,stop=points[k],points[k+1]
            axis=(stop-start).normalized()
            length=min(.064,(stop-start).length)
            g.pin(start,axis,[(0,.010),(.007,.013),(length,.013)],
                  m['copper'] if k in (17,22) else m['base'],8)
        g.pin(points[0],points[1]-points[0],[(-.037,.019),(-.008,.020),(.012,.013)],m['dull'],10)
        g.pin(points[-1],points[-1]-points[-2],[(-.032,.014),(-.014,.018),(.025,.017)],m['silver'],10)
        for z in clips:
            g.plate(0,s*.094,z,.102,.051,-.043,-.055,m['collar'],.008)
            g.plate(0,s*.073,z,.052,.031,-.05,-.073,m['silver'],.007)
            g.screw(skin(0,z,-.055,s*.115),Vector((0,1,-TAPER)),.01,m['silver'])
        g.finish(.49)

    def seam_rails(self):
        """Shoulder of the longitudinal parting plane, stiffener and seal."""
        g,m = self.batch('Seam rails'),self.m
        for s in SIDES:
            prof = [(.012,-.042),(.117,-.042),(.117,-.049),
                    (.062,-.052),(.043,-.073),(.018,-.073),(.012,-.068)]
            sec = [(s*-u,d) for u,d in prof]
            if s==1:
                sec.reverse()
            tones=[m[k] for k in ('rail','web','collar','dull','scorch','char','web')]
            if s>0:
                tones=tones[:-1][::-1]+tones[-1:]
            g.along(s*ARC,.022,SPAN-.13,sec,tones,10)
            for z0,z1 in ((.156,1.9),(1.93,SPLICES[self.i]),(SPLICES[self.i]+.014,6.26)):
                g.along(s*ARC,z0,z1,[(-s*.05-.006,-.05),(-s*.05+.006,-.05),
                  (-s*.05+.006,-.073),(-s*.05-.006,-.073)],m['dull'],3)
            # Faint extruded strip between the shear lip and the line of
            # clamps. A few interruptions leave the core visible on edge.
            for lo,hi in ((.063,1.84),(1.871,3.977),(4.011,6.391)):
                u=-s*.009
                g.along(s*ARC,lo,hi,[(u-.005,-.040),(u+.005,-.040),(u+.005,-.057),
                        (u+.003,-.062),(u-.005,-.057)],m['web'],4)
            for z in (.146,1.896,3.976,6.247):
                g.plate(s*ARC,-s*.065,z,.102,.041,-.048,-.076,m['web'],.008)
                g.screw(skin(s*ARC,z,-.075,-s*.093),-outward(s*ARC),.011,m['silver'])
        g.finish()

    def joint_residue(self):
        """Crimped flange along the inside of each separation rail.

        Stop at the potted studs. The dark rubber facing between catches
        breaks in patches, revealing the turned foil under its split lip.
        """
        g,m=self.batch('Shear returns'),self.m
        r=Random(SEED+1327+self.i)
        for s in SIDES:
            a=s*ARC
            for low,high in ((.175,.234),(.465,1.858),(1.939,2.003),
                             (2.242,3.947),(4.019,5.842),(6.079,6.201)):
                length=high-low
                n=max(2,round(length/.083))
                # Bias the dark and light breaks towards a burr or tear.
                mill=Random(SEED+round(high*1e4)+48*s+95*self.i)
                last=None
                start=0
                for j in range(n+1):
                    z=low+length*j/n
                    if 0<j<n:
                        z+=r.uniform(-.014,.014)
                    if j>=start:
                        start=j+mill.randint(2,10)
                        strip=mill.choice(('char','scorch','scorch','collar','char'))
                        burr=mill.uniform(.0005,.0045)
                    hot=CUT_GLINTS[self.i][(s+1)//2]
                    raw=hot and hot[0]-.023 < z < hot[0]+hot[1]+.035
                    top=r.uniform(.043,.063)
                    shoulder=.011+r.uniform(-.007,.007)
                    d=-.0735-burr*r.uniform(.73,1.52)
                    if j==0 or j==n:
                        top*=.81
                        d+=.003
                    profile=[(.007,-.055),(top,-.052),(top-.004,d+.002),
                             (shoulder,d),(.0017,d+.007)]
                    for k,(x,v) in enumerate(profile[::(-s)]):
                        g.v.append(skin(a,z+r.uniform(-.005,.005),v,-s*x))
                    row=len(g.v)-5
                    tone='torn' if raw else strip
                    shine='bright' if raw else ('torn' if r.random()<.20 else 'dull')
                    mats=[m[t] for t in ('web','collar',tone,shine,'char')]
                    if s>0:
                        mats=mats[:-1][::-1]+mats[-1:]
                    if last is None:
                        g.face(range(row+4,row-1,-1),m['char'])
                    else:
                        for k in range(5):
                            k1=(k+1)%5
                            g.face((last+k,last+k1,row+k1,row+k),mats[k])
                    last=row
                g.face(range(last,last+5),m['scorch'])
        g.finish(.31)

    def split_tab(self,g,peeled,fold,tab):
        """Free one end of a narrow buried backing strip at the split.
        Lay out two equal-length paths, then fold the foil about the second."""
        m=self.m
        s,j,length,direction,recoil=tab
        a=s*ARC
        center,extent,peak,depth,angle=fold
        z0=center+extent*peak
        u,d,z=-.033,.0008,z0
        rest=[]
        r=Random(SEED+83*self.i)
        width=r.uniform(.049,.057)
        segments=14
        for k in range(segments+1):
            t=k/segments
            flat_z=z0+direction*length*t
            if k:
                yaw=recoil*(.38+.69*sin(pi*t))+.21*sin(23*t)
                pitch=.66*t*t+.178*sin(15*t)
                ds=length/segments
                u+=ds*sin(yaw)*cos(pitch)
                z+=direction*ds*cos(yaw)*cos(pitch)
                d+=ds*sin(pitch)
            roll=(1.86+.44*sin(15*t))*t**1.1
            ring=[]
            for e,b in ((-.5,-1.),(-.16,-1.),(.50,-1.),(.50,1.),(-.16,1.),(-.5,1.)):
                x=width*(e+r.uniform(-.043,.043))*(1-.295*t**6)
                y=.00052*b
                fray=(x*.47 + .006*(e<-.4))*t**5
                ring.append(skin(a,flat_z+fray,.002+y,s*(x-.033)))
                y+=.004*sin(11*t+3*e)*t+.0033*t*(e<-.4)
                du=x*cos(roll)-y*sin(roll)
                dy=x*sin(roll)+y*cos(roll)
                peeled.append(skin(a,z+fray,d+dy,s*(u+du)))
            rest.append(ring[::s*direction])
            if s*direction<0:
                peeled[-len(ring):]=peeled[-len(ring):][::-1]
        g.loft(rest,[m['silver'],m['base'],m['tape'],m['base'],m['silver'],m['tape']])

    def thermal_tape(self):
        """Two halves of a scored heat seal. Each debond starts at a crease,
        runs along the score and ends in a crumple. Radius the bend where
        the tape is still stuck, let the remaining tab spring almost flat."""
        g,m = self.batch('Seal tape'),self.m
        peeled = []
        tabs=[]
        for s in SIDES:
            a=s*ARC
            run = self.i if s<0 else (self.i+1)%NQUADS
            r=Random(SEED+255*self.i+s)
            failures=PEELS[self.i][(s+1)//2]
            zs = [ .035+(SPAN-.097)*j/46 for j in range(47) ]
            for center in WRINKLES[run]:
                zs.extend(center+.0085*j for j in range(-12,13))
            # Randomise how far the bond pulls back, and which end
            # lets go. The long free lips turn through a sharper angle.
            folds=[]
            for j,(center,length) in enumerate(failures):
                peak=r.choice(SIDES)*r.uniform(.27,.74)
                long=(j+self.i+(s+1)//2)%2
                depth=r.uniform(.056,.061) if long else r.uniform(.034,.049)
                angle=r.uniform(1.42,1.58) if long else r.uniform(.74,1.12)
                folds.append((center,length,peak,depth,angle))
                zs.extend(center+length*t for t in
                          (-1,-.915,-.75,-.60,-.48,-.36,-.25,-.12,0,.12,.25,.36,.48,.60,.75,.915,1,
                           peak-.04,peak,peak+.04))
            face = [m[k] for k in ('score','base','tape','tape','tape','tape','base',
                                    'base','web','base','silver','base')]
            if s>0:
                face=face[:-1][::-1]+face[-1:]
            rings=[]
            prev=-1
            for z in sorted(set(zs)):
                if z-prev<.002:
                    continue
                prev=z
                bend=.023+r.uniform(.012,.037)
                width=.027
                shear=r.uniform(.0001,.0019)
                for center,extent,peak,depth,angle in folds:
                    t=(z-center)/extent
                    if abs(t)<1:
                        # Unequal decay either side of a folded corner,
                        # and a shallow secondary ridge beside it.
                        u=(t-peak)/(1.-peak if t>peak else 1.+peak)
                        lift=(1.-abs(u))**.7
                        ridge=exp(-((t+.5*peak)/.135)**2)
                        bend+=angle*(lift+.23*ridge)*r.uniform(.90,1.05)
                        width+=lift*(depth-.027)
                        shear+=r.uniform(.001,.006)*lift
                bare=r.uniform(-.0015,.0015)
                score=.00009
                profile=[(score,.0036),(.0062-s*.0008,.0090),(.012,.0103),(.026,.0089),
                         (.039,.0061),(.051,.0048),(.061+bare,.0032),(.063+bare,-.0003),
                         (.046,-.0002),(.032,.00016),(.015,.0006),(score,.0006)]
                if s>0:
                    profile.reverse()
                ring=[]
                for x,d in profile:
                    amt=0.
                    for center in WRINKLES[run]:
                        delta=z-center+s*.286*x
                        amt+=(.0082*exp(-((delta+.028)/.013)**2)+
                              .0061*exp(-((delta-.017)/.012)**2))*exp(-(x/.046)**2)
                    if d>0.001:
                        d+=amt+r.uniform(-.00037,.00037)
                    ring.append(skin(a,z,d,-s*x))
                    # Circular bend flows into a tangent. Turn the section
                    # with the tape to keep the bright top and dull reverse
                    # separate even at the tips of the tall folds.
                    free=max(0.,width-x)
                    elbow=.46*width
                    radius=elbow/bend
                    angle=min(1.,free/elbow)*bend
                    straight=max(0.,free-elbow)
                    h=d-.003
                    dx=free-radius*sin(angle)-straight*cos(angle)+h*sin(angle)
                    dy=radius*(1.-cos(angle))+straight*sin(angle)+h*(cos(angle)-1.)
                    cut=shear*(free/width)**3
                    peeled.append(skin(a,z+cut*sin(86*z),d+dy,-s*(x+dx+cut)))
                rings.append(ring)
            g.loft(rings,face)
            for tab in TABS[self.i]:
                if s!=tab[0]:
                    continue
                start=len(peeled)
                self.split_tab(g,peeled,folds[tab[1]],tab)
                tabs.append((start,len(peeled),s))
        ob=g.finish(.55)
        ob.shape_key_add(name='Bonded')
        key=ob.shape_key_add(name='Sheared')
        key.slider_max=1.35
        key.data.foreach_set('co',[v for p in peeled for v in p])
        key.id_data.name=g.name
        index=self.i
        # The second impulse bends only the last few centimetres of the
        # free foil back across the line of sight. No wind in the shot.
        whip=ob.shape_key_add(name='Foil recoil',from_mix=False)
        whip.relative_key=key
        whip.slider_min=-1.
        flex=list(peeled)
        for start,end,s in tabs:
            p=sum(peeled[start:start+6],Vector())/6.
            axis=Vector((0,0,1))+outward(s*ARC)*.41
            for j in range(start,end):
                t=((j-start)//6)/((end-start)//6-1)
                q=Quaternion(axis,s*.51*t**1.7)
                flex[j]=p+q@(peeled[j]-p)
        whip.data.foreach_set('co',[v for p in flex for v in p])

        @base.on_shot
        def open_seal(sid):
            data=key.id_data
            data.animation_data_clear()
            key.value=1. if sid not in ('S1','S2') else 0.
            whip.value=0.
            if sid!='S2':
                return
            # Elastic release, then rapid loss into the adhesive backing.
            for f in (0,*range(base.SEPARATE,base.SEPARATE+16),217):
                t=max(0.,(f-base.SEPARATE)/base.FPS)
                key.value=1. if f>=base.SEPARATE+15 else 1.-exp(-17.8*t)*cos((22+1.72*index)*t)
                key.keyframe_insert('value',frame=f)
            for f in (0,*range(base.SEPARATE,base.THROW+41),217):
                t=max(0.,(f-base.THROW)/base.FPS)
                b=max(0.,(f-base.SEPARATE-2)/base.FPS)
                rate=(18.2,23.3,19.8,21.2)[index]
                whip.value=(.61*exp(-6.1*b)*sin(rate*b)+exp(-3.6*t)*sin(rate*t))
                whip.keyframe_insert('value',frame=f)
            base.linear(data)

    def fracture_edges(self):
        """Cut through a core between two skins. Never cross the mating plane."""
        g,m = self.batch('Fracture edges'),self.m
        r=Random(SEED+127*self.i)
        for j,s in enumerate(SIDES):
            a=s*ARC
            # Split cells between bonded face sheets. The inserts around
            # through-fasteners are potted. Along the few peeled sections the
            # cell walls locally concertina instead of repeating like slats.
            fold=PEELS[self.i][j]
            potted=[(z+r.uniform(-.017,.017),r.uniform(.105,.148)) for z in EDGE_SETS]
            pinch=[(z,extent*.71) for z,extent in fold]+potted
            station=None
            # An occasional fold of both walls closes a cell. The fracture
            # tends to run obliquely along several cells before breaking
            # across their flats, leaving stretches of exposed bright foil.
            crimp=Random(SEED+689*self.i+53*j)
            fracture=0.
            tilt=0.
            run=0
            for k in range(2*CORE_CELLS+1):
                z=.009+(SPAN-.038)*k/(2*CORE_CELLS)+r.uniform(-.00155,.00155)
                if k>=run:
                    run=k+crimp.randint(4,23)
                    fracture=crimp.random()**2
                    tilt=crimp.uniform(-.008,.008)
                crush=max(0.,max(1.-((z-c)/half)**2 for c,half in pinch))
                x=r.uniform(.0035,.00465) if k%2 else r.uniform(.0004,.00185)
                x=x*(1.-crush)+.0034*crush
                x+=fracture*(.0035-x)*.85
                lean=.70*lean+.30*tilt if k else tilt
                lean+=.00046*sin(z*14)+r.uniform(-.00085,.00085)
                row=[skin(a,z+lean,-.040,-s*x),skin(a,z,.0005,-s*x)]
                if s>0:
                    row.reverse()
                g.v.extend(row)
                if station is not None:
                    core=m['core'] if r.random()>.075 else m['web']
                    if fracture>.76:
                        core=m['dull'] if crimp.random()>.12 else m['silver']
                    if crush>.51:
                        core=m['web'] if r.random()<crush else m['core']
                    g.face((station,station+1,station+3,station+2),core)
                station=len(g.v)-2
            # Crimped, clipped return of the shear rail where the bolts
            # pass through. Nothing bridges the actual parting plane.
            for c,half in potted:
                rings=[]
                for k in range(8):
                    t=k/7
                    z=c+half*(t-.5)*1.69
                    inset=r.uniform(.00018,.00045)
                    front=-.003-r.uniform(.001,.005)
                    back=-.039+r.uniform(-.001,.003)
                    if k in (0,7):
                        front-=r.uniform(.002,.008)
                        back+=r.uniform(.001,.006)
                    sec=[(inset,front),(inset+.00064,back),(.005,back-.002),(.005,front+.002)]
                    rings.append([skin(a,z+.004*idx,d,-s*u) for idx,(u,d) in enumerate(sec)][::s])
                g.loft(rings,m['dull'])
            # Nicks through the two thin returns are deliberately staggered.
            for h,face in ((-.041,'dull'),(-.004,'silver')):
                z0=.015
                for stop in (.83,1.78,3.58,4.2,5.71,SPAN-.046):
                    z1=stop+r.uniform(-.119,.103) if stop<6 else stop
                    w=r.uniform(.005,.008)
                    # Rolled lip with a 3 mm bevel into the folded face sheet.
                    prof=[(.0002,h+.21*w),(.003,h+w*.59),(.012,h+w*.59),
                          (.013,h-w/2),(.001,h-w/2)]
                    sec=[(-s*u,d) for u,d in prof]
                    if s>0:
                        sec.reverse()
                    rings=[]
                    for pos in (z0,z1):
                        rings.append([skin(a,pos+r.uniform(-.007,.007),d,u) for u,d in sec])
                    g.loft(rings,m[face])
                    z0=z1+r.uniform(.011,.056)
            # Aluminium exposed where fragments of the lip folded over.
            glint=CUT_GLINTS[self.i][j]
            if glint:
                z0,length=glint
                blade=[]
                for k in range(11):
                    t=k/10
                    z=z0+length*t
                    d=-.007-(.007+.025*sin(pi*t))*r.uniform(.4,1.)
                    blade.append([skin(a,z,d,-s*r.uniform(.00008,.00048)),
                                  skin(a,z+r.uniform(-.004,.004),-.004,-s*.0018)][::-s])
                g.loft(blade,m['bright'],close=False)
        g.finish(.235)

    def seam_patches(self):
        """Short laps of dead-soft aluminium. A little crown at the loose end."""
        g,m = self.batch('Splices'), self.m
        r=Random(SEED+153*self.i)
        for j,z in enumerate(PATCH_Z):
            s = SIDES[(j+self.i)%2]
            a=s*ARC
            z+=r.uniform(-.056,.056)
            width=r.uniform(.075,.100)
            h=r.uniform(.036,.077)
            tilt=r.uniform(-.138,.128)
            mat=m['base'] if j in (0,2) else m['silver']
            rings=[]
            for k in range(8):
                t=k/7
                zz=z+h*(t-.5)
                ring=[]
                for xi in (.011,.026,.048,.064,.075,.011+width):
                    x=xi+r.uniform(-.001,.001)
                    d=.0013+.0073*min(1.,max(0.,(.073-x)/.055))
                    d+=(.0007+r.uniform(0.,.0019))*(1+sin(75*x+7*t))
                    if xi>.080 and k>4:
                        d+=.005*((k-4)/3)**2
                    ring.append(skin(a,zz+tilt*(xi-.011)+r.uniform(-.0015,.0015),d,-s*x))
                # Fold the edge over and let the adhesive meet the painted face.
                for x,d in ((.011+width,-.00046),(.058,-.00046),(.011,.004)):
                    ring.append(skin(a,zz+tilt*(x-.011),d,-s*x))
                rings.append(ring if s<0 else ring[::-1])
            g.loft(rings,mat)
        if DULL[self.i]:
            a,z=DULL[self.i]
            # Matte overpaint inside the corner of a masking line.
            lap=[]
            for k in range(11):
                x=(k-5)*.023
                cut=.009 if k in (0,10) else 0.
                lo=z-.063+cut+r.uniform(-.002,.002)+.043*x
                hi=z+.063-cut+r.uniform(-.002,.002)+.043*x
                lap.append([skin(a,lo,-.0007,x),skin(a,hi,-.0007,x),
                            skin(a,hi,.00234,x),skin(a,lo,.0023,x)])
            g.loft(lap,m['dustcoat'])
            g.patch(a,-.019,z+.042,.229,.024,-.001,.0034,m['tape'],8)
        # Small irregular tail to the sealing compound on each hinge end.
        u=r.uniform(.021,.033)
        path=[skin(-ARC,z,.007+r.uniform(-.001,.001),u+r.uniform(-.002,.002)) for
              z in (.066,.083,.091,.116,.124,.133,.157,.162+r.uniform(.001,.018))]
        g.line(path,[.005,.007,.009,.006,.008,.011,.008,.002],m['base'],6)
        g.finish(.42)

    def access_covers(self):
        """Small sealed access plates close to the heel mechanism."""
        m=self.m
        g=self.batch('Access covers')
        for a,z,w,h in COVERS[self.i]:
            # Recessed dark break, the painted rim, then the pressed closure.
            g.plate(a,0,z,w+.017,h+.016,-.003,.003,m['score'],.024,.001)
            g.plate(a,0,z,w,h,.001,.009,m['chalk'],.021,.003)
            g.plate(a,0,z,w-.023,h-.023,.007,.012,m['fairing'],.015,.002)
            axis=outward(a)+Vector((0,0,TAPER))
            # Shallow inspection socket with a raised insulating collar.
            p=skin(a,z-.006,.011,-.019)
            g.pin(p,axis,[(-.002,.031),(.006,.029),(.009,.022)],m['base'],18)
            g.pin(p,axis,[(.007,.017),(.010,.017)],m['dull'],16)
            g.pin(p,axis,[(.008,.011),(.011,.010)],m['shadow'],12)
            for sign in SIDES:
                for end in SIDES:
                    p=skin(a,z+sign*(h/2-.027),.011,end*(w/2-.027))
                    g.screw(p,axis,.010,m['washer'])
            g.plate(a,w*.39,z+.025,.013,.059,.010,.014,m['base'],.004,.001)
            # Washer and the matching blanking plug on the inboard face.
            g.plate(a,0,z,w*.91,h*.9,-.042,-.048,m['rail'],.024,.001)
            q=skin(a,z-.006,-.048,-.019)
            g.pin(q,-axis,[(-.002,.046),(.005,.046),(.007,.040)],m['web'],16)
            g.pin(q,-axis,[(.004,.031),(.017,.031),(.020,.027)],m['dull'],6,.25)
            g.pin(q,-axis,[(.018,.019),(.025,.019)],m['silver'],14)
            for sign in SIDES:
                g.screw(skin(a,z+sign*h*.287,-.047,w*.299),-axis,.010,m['silver'])
        g.finish()

    def fasteners(self):
        g,m = self.batch('Edge fasteners'),self.m
        for s in SIDES:
            a=s*ARC
            for j,z in enumerate(EDGE_SETS):
                # The potted breaks either side of the explosive joint
                # are paired across it, but covered one at a time by hand.
                r=Random(SEED+19*self.i+311*j+5*s)
                u=-s*(.089+r.uniform(-.002,.002))
                h=(.249,.199,.221)[j]
                g.plate(a,u,z,.071,h,-.001,.004,m['lap'],.012,.0016)
                g.plate(a,u+.002*s,z,.054,h-.019,.003,.006,
                        m['dustcoat'] if (j+self.i)%4==0 else m['chalk'],.01,.001)
                axis=outward(a)+Vector((0,0,TAPER))
                for dz in (-h*.318,h*.318):
                    p=skin(a,z+dz,.006,u)
                    g.pin(p,axis,[(-.002,.013),(.001,.013),(.0035,.009)],
                          m['washer'] if r.random()<.62 else m['base'],8)
                for dz in (-.092,-.042,.042,.092):
                    p=skin(a,z+dz,-.073,-s*.032)
                    axis=-outward(a)-Vector((0,0,TAPER))
                    g.pin(p,axis,[(-.001,.013),(.004,.013),(.006,.01)],m['silver'],8)
                    g.pin(p,axis,[(.005,.007),(.009,.007)],m['dull'],6,phase=z)
        g.finish()

    def spring_caps(self):
        """Shallow formed fairing, going from half-round into a flat hem."""
        g,m = self.batch('Spring caps'),self.m
        for a in HINGES:
            rings=[]
            for z,w,h in ((.072,.092,.052),(.092,.104,.064),(.122,.103,.067),(.170,.094,.067),
                          (.28,.073,.049),(.39,.046,.028),(.427,.033,.018),(.447,.020,.008),(.451,.009,.004)):
                rings.append([skin(a,z,h*sin(pi*j/12)-.002,-w*cos(pi*j/12)) for j in range(13)])
            g.loft(rings,m['fairing'])
            # Fold and the dull edges of the two spot faces.
            for s in SIDES:
                points=[skin(a,z,.001,u*s) for z,u in ((.077,.095),(.1,.108),(.169,.099),
                                                       (.28,.077),(.390,.05),(.431,.036),(.447,.017))]
                g.line(points,.009,m['washer'],6)
                for j in (1,3,4):
                    g.screw(points[j]+.006*outward(a), outward(a),.012, m['silver'])
            # Reinforcement beneath the crown.
            g.plate(a,0,.249,.098,.423,-.002,.005,m['tape'],mitre=.034)
        g.finish(.5)

    def hinge_tongues(self):
        """Pair of cast tongues tangent to the two carried hinge barrels."""
        g,m = self.batch('Hinge tongues'),self.m
        r=Random(SEED+17*self.i)
        for a in HINGES:
            g.plate(a,0,.086,.249,.140,-.002,.011,m['chalk'],.031)
            g.plate(a,0,.060,.196,.102,.003,.038,m['silver'],.013,.005)
            for s in SIDES:
                u=.059*s
                # The fixed barrel crown is seven mm above the hinge plane.
                sec=[(-.024,.047),(.024,.047),(.024,.012),(-.024,.012)]
                rings=[]
                for z,shift,t,d in ((.00713,.00,.94,-.006),(.018,.00,1.,0),(.072,.00,1.,.006),
                                    (.114,.007,.81,.002),(.141,.014,.61,-.008)):
                    rings.append([skin(a,z,v+d,u+shift*s+x*t) for x,v in sec])
                g.loft(rings,m['dull'])
                g.pin(skin(a,.05,.048,u),outward(a),[(-.003,.018),(.006,.018),(.01,.013)],m['bright'],10)
                g.pin(skin(a,.05,.057,u),outward(a),[(0,.0078),(.0018,.0078)],m['shadow'],6,a)
            # A short crescent of bright metal on each release path.
            u0=r.uniform(-.016,.016)
            z0=r.uniform(.015,.023)
            strokes=[]
            for k in range(6):
                t=k/5
                u=u0+.013*sin(2.6*t)-.005
                z=z0+.048*t
                w=.004+.007*sin(pi*t+r.uniform(-.35,.35))
                # Plate top is a chord across the cone. Sink the ends of
                # the polished streak below it rather than the ideal arc.
                d=.03635 if k in (0,5) else .03725
                strokes.append([skin(a,z,d,u-w),skin(a,z,d,u+w)])
            g.loft(strokes,m['bright'],close=False)
        g.finish(.39)

    def shoes(self):
        """Open-cheeked actuator shoe, bronze insert, split collar and axle."""
        g,m = self.batch('Shoes'),self.m
        for j,a in enumerate(HINGES):
            g.plate(a,0,.252,.249,.314,-.0415,-.054,m['web'],.041,.003)
            g.plate(a,0,.297,.105,.208,-.052,-.061,m['dull'],.023)
            g.plate(a,0,.248,.065,.107,-.060,-.064,m['shadow'],.016)
            # Low fork. The aperture between cheeks remains open.
            section=[(.022,-.045),(.022,-.120),(.042,-.154),(.063,-.166),
                     (.133,-.166),(.151,-.161),(.289,-.093),(.355,-.067),(.361,-.047)]
            axle=skin(a,.105,-.123)
            axis=side_vec(a)
            for s in SIDES:
                g.around(a+(s*.073-.012)/R0,a+(s*.073+.012)/R0,section,
                         [m[k] for k in ('web','heel','silver','shoulder','bright','silver','rail','heel','web')],n=1)
                g.pin(axle,s*axis,[(.079,.036),(.093,.036),(.096,.028)],m['copper'],12)
                g.pin(axle,s*axis,[(.094,.018),(.105,.018),(.109,.014)],m['bright'],6,.2+j)
                for z in (.183,.266,.36):
                    p=skin(a,z,-.053,.100*s)
                    g.screw(p,-outward(a),.013,m['silver'])
                g.pin(axle,s*axis,[(.031,.039),(.064,.039)],m['dull'],16)
            g.pin(axle,axis,[(-.046,.034),(-.036,.044),(.036,.044),(.046,.034)],m['shadow'],18)
            g.pin(axle,axis,[(-.021,.045),(.018,.045)],m['torn'],18)
            # Burnish on the working face of one roller per quadrant.
            if j==self.i%2:
                roll=[]
                x=axis.orthogonal().normalized()
                y=axis.cross(x)
                step=tau/18
                v=-outward(a)
                idx=round(atan2(y.dot(v),x.dot(v))/step)
                for k in range(6):
                    t=k/5
                    b=step*(idx+k-3)
                    radius=.0446 if k in (0,5) else .0453
                    center=axle+radius*(x*cos(b)+y*sin(b))
                    roll.append([center+axis*(-.016+.003*sin(11*t)),center+axis*(.014+.002*cos(22*t))])
                g.loft(roll,m['silver'],close=False)
            # Heel plate and guide screws.
            g.plate(a,0,.355,.093,.065,-.055,-.078,m['rail'],.011)
            for s in SIDES:
                g.screw(skin(a,.359,-.077,.026*s),-outward(a),.011,m['bright'])
        g.finish(.41)

    def load_plates(self):
        """Two flared doublers distribute a shoe load into the nearer
        longitudinal. The free flange tapers off beyond the fork."""
        g,m=self.batch('Heel reinforcements'),self.m
        r=Random(SEED+419*self.i)
        for s,a in zip(SIDES,HINGES):
            z1=.666+r.uniform(-.022,.023)
            rings=[]
            for z,left,right in ((.131,.008,.222),(.158,-.045,.254),
                                 (.347,-.059,.252),(.412,-.021,.241),
                                 (z1-.028,.148,.221),(z1,.18,.206)):
                rings.append([skin(a,z,d,s*x) for x,d in (
                    (left,-.042),(right,-.042),(right,-.048),
                    (right-.007,-.051),(left+.007,-.051),(left,-.048))][::s])
            g.loft(rings,[m[k] for k in ('web','collar','shoulder','heel','collar','web')])
            # Stamped ridge at one side of the sloping load path.
            rings=[]
            for z,u,w,h in ((.163,.114,.029,.012),(.23,.11,.032,.029),
                              (.36,.115,.031,.025),(.469,.151,.026,.017),
                              (z1-.091,.187,.019,.009),(z1-.063,.192,.009,.005)):
                prof=[(-w,0),(w,0),(.72*w,h),(.54*w,h+.004),
                      (-.54*w,h+.004),(-.72*w,h)]
                rings.append([skin(a,z,-.049-d,s*(u+x)) for x,d in prof][::s])
            g.loft(rings,[m[k] for k in ('heel','web','silver','rail','shoulder','collar')])
            for z,u in ((.196,.188),(.289,.187),(.393,.19),(z1-.046,.188)):
                axis=-outward(a)-Vector((0,0,TAPER))
                g.screw(skin(a,z,-.051,u*s),axis,.014,m['dull'] if z==.289 else m['silver'])
            # Irregular polished tracks left by seating the shoe.
            for side in SIDES:
                foot=side*.039
                stripe=[]
                for j in range(9):
                    u=j/8
                    z=.234+.144*u
                    width=r.uniform(.004,.009)*sin(.2+2.8*u)
                    x=foot+.003*sin(4.7*u)+r.uniform(-.002,.002)
                    stripe.append([skin(a,z,d,x+v*width) for v,d in
                                   ((-1,-.059),(1,-.059),(1,-.062),(-1,-.062))])
                g.loft(stripe,m['torn'] if side==s else m['collar'])
        g.finish(.4)

    def lead_tip(self,s,anchor,a,offset):
        """A severed end still held by the crimp. Tip and insulated end
        fitting rotate together at the ferrule, conserving wire length."""
        g,m=self.batch('Cut lead '+('A' if s<0 else 'B')),self.m
        i=self.i
        r=Random(SEED+229*i+5*s)
        axis=outward(a)
        tangent=-s*side_vec(a)
        zaxis=Vector((0,0,1))
        reach=r.uniform(.31,.352) if offset else r.uniform(.141,.203)
        bend=r.uniform(.059,.086)
        lift=r.uniform(.042,.085)
        if i==0 and s==1:
            # This elbow breaks near the sleeve. Keep the unlatched end
            # visible in the gap against the receding collar.
            reach,bend,lift=.154,.039,.044
        points=[]
        for j in range(15):
            t=j/14
            u=reach*t
            z=bend*sin(pi*t)**2-.036*t+.020*sin(7*t+1.3*i)*t
            d=.016*t+lift*sin(2.15*t)**2
            points.append(u*tangent+z*zaxis-d*axis)
        sheath=m['sleeve'] if s==1 else m['base']
        g.line(points,.0102 if offset else .0088,sheath,8)
        # Insulation stops short of the crimp. Nickel sleeve and dark
        # strain relief leave a small exposed copper end.
        for j,k in ((3,'flex'),(10,'copper')):
            v=points[j+1]-points[j]
            g.pin(points[j],v,[(-.001,.0125),(v.length+.004,.0125)],m[k],8)
        v=points[-1]-points[-2]
        g.pin(points[-1],v,[(-.028,.010),(-.018,.014),(.003,.014),(.01,.011)],m['dull'],8)
        g.pin(points[-1],v,[(.009,.008),(.022,.006)],m['copper'],7)
        ob=g.finish(.49)
        ob.location=anchor
        ob.rotation_mode='QUATERNION'
        rate=r.uniform(14.,18.) if offset else r.uniform(19.,24.)
        spring=r.uniform(.87,1.10) if offset else r.uniform(.30,.65)
        if i==0 and s==1:
            spring=1.24
        elif i==3 and s==1:
            # The shorter pigtail stays bent towards its retaining clip.
            # Its cut end clears the white latch in projection.
            spring=-.47
        delay=r.uniform(.0,.57)

        @base.on_shot
        def release_lead(sid):
            ob.animation_data_clear()
            ob.rotation_quaternion=Quaternion()
            if sid!='S2':
                return
            for f in (0,base.SEPARATE,*range(base.SEPARATE+1,base.THROW+42),217):
                dt=max(0.,(f-base.THROW-delay)/base.FPS)
                shock=max(0.,(f-base.SEPARATE)/base.FPS)
                ring=exp(-3.88*dt)
                # Mild vibration at the explosive cut. The heel impulse
                # releases the longer bow as the panel clears the collar.
                kick=.105*exp(-7.*shock)*sin(rate*1.25*shock)
                turn=kick+spring*(1.-ring*(cos(rate*dt)+3.88/rate*sin(rate*dt)))
                twist=.22*ring*sin(.77*rate*dt)
                ob.rotation_quaternion=Quaternion(axis,s*turn)@Quaternion(zaxis,s*twist)
                ob.keyframe_insert('rotation_quaternion',frame=f)
            base.linear(ob)

    def firing_branch(self,s,z0):
        """Short feeder between the aft terminal and a potted shear
        insert. Tuck the lacing against the joint except at the last bend.
        """
        m=self.m
        g=self.batch('Edge feeder')
        r=Random(SEED+5369+self.i)
        a=s*ARC
        def wire(u,z,d):
            return skin(a,z,-d,-s*u)
        start=z0+.026
        z1=EDGE_SETS[1]
        seats=(start+.19,1.18+r.uniform(-.067,.034),1.52+r.uniform(-.037,.091),1.833)
        run=[wire(.081,start,.079),wire(.091,start+.060,.091),
             wire(.118,start+.105,.093)]
        # Tool-clearance side differs on the two harness installations.
        travel=.149 if self.i in (0,3) else .179
        for j,z in enumerate(seats):
            u=travel+r.uniform(-.008,.009)
            if j:
                span=z-last
                bulge=r.uniform(.010,.029)
                slack=r.uniform(.009,.041)
                for k in range(1,5):
                    t=k/5.
                    du=bulge*sin(t*pi)*(.48+t)
                    run.append(wire(up*(1-t)+u*t+du,last+span*t,.064+slack*sin(pi*t)))
            run.append(wire(u,z,.064))
            last,up=z,u
            # Small retaining feet and a folded tab, with screw on
            # the accessible side of the bundle.
            g.plate(a,-s*(u+.026),z,.096,.058,-.043,-.055,m['collar'],.013)
            g.plate(a,-s*u,z,.047,.037,-.053,-.079,m['silver'] if j!=2 else m['heel'],.009)
            g.screw(wire(u+.048,z,.055),-outward(a),.012,m['shoulder'])
        flare=r.uniform(.018,.046)
        for u,z,d in ((travel+.011,z1-.209,.086),(travel+.015,z1-.147,.096+flare),
                      (travel,z1-.084,.111+flare),(.121,z1-.033,.116),
                      (.093,z1-.010,.102),(.043,z1,.071)):
            run.append(wire(u,z,d))
        g.line(run,.0112,m['flex'] if self.i in (0,2) else m['sleeve'],8)
        g.pin(run[0],run[1]-run[0],[(-.004,.017),(.006,.021),(.042,.017),(.053,.013)],m['dull'],8)
        g.pin(run[-1],run[-2]-run[-1],[(-.010,.021),(.017,.021),(.048,.015)],m['shoulder'],10)
        for j in (1,10,len(run)-5):
            d=(run[j+1]-run[j]).normalized()
            g.pin(run[j],d,[(-.008,.013),(.024,.013)],m['copper'] if j!=10 else m['base'],8)
        g.finish(.48)

    def wiring_ends(self):
        """Short clipped firing leads. The pinched loop holds its set."""
        g,m = self.batch('Wiring ends'),self.m
        r=Random(SEED+47*self.i)
        for s in SIDES:
            a=s*ARC
            offset=.071 if (self.i,s) in OFFSET_TAILS else 0.
            z0=.675+r.uniform(-.022,.026)
            g.plate(a,-s*.074,z0,.111,.135,-.048,-.079,m['dull'],.016)
            g.plate(a,-s*.083,z0+.017,.072,.061,-.074,-.085,m['silver'])
            pts=[]
            # Small service loop between two clips, pinched near the lug.
            for j in range(17):
                t=j/16
                z=z0-.036-(z0-.176)*(.5*t+.5*sin(t*pi/2))
                u=.078+.235*t*t+offset*t
                d=-.081-(.105+offset*.39)*sin(pi*t)**2-.016*t
                pts.append(skin(a,z,d,-s*u))
            g.line(pts,.0123,m['flex'],8)
            for j in (0,9):
                start,stop=pts[j],pts[j+2]
                g.pin(start,stop-start,[(0,.015),((stop-start).length,.0155)],m['copper'],8)
            u=-s*(.312+offset)
            g.plate(a,u,.105,.124,.108,-.081,-.101,m['web'],.013)
            g.plate(a,u,.105,.095,.067,-.097,-.111,m['silver'],.009)
            axis=(pts[-1]-pts[-2]).normalized()
            g.pin(pts[-1],axis,[(-.072,.015),(-.056,.021),(-.010,.021),(.006,.016)],m['silver'],10)
            g.pin(pts[-1],axis,[(-.042,.023),(-.033,.023)],m['shadow'],8)
            # Split ferrule at the outboard corner of the terminal block.
            pivot=skin(a,.104,-.124,u-.026*s)
            g.pin(pivot,-outward(a),[(-.025,.020),(-.008,.025),(.004,.025),
                     (.007,.020)],m['dull'],10)
            g.pin(pivot,-outward(a),[(.006,.014),(.012,.011)],m['silver'],8)
            self.lead_tip(s,pivot,a+u/radius(.105),offset)
            if s==(1 if self.i%2==0 else -1):
                self.firing_branch(s,z0)
        g.finish(.52)

    def build(self):
        self.shell()
        self.painted_lap()
        self.end_sills()
        self.locking_band()
        self.stiffeners()
        self.doubler()
        self.liner_inserts()
        self.clipped_line()
        self.ground_braid()
        self.seam_rails()
        self.joint_residue()
        self.thermal_tape()
        self.fracture_edges()
        self.seam_patches()
        self.fasteners()
        self.access_covers()
        self.spring_caps()
        self.hinge_tongues()
        self.shoes()
        self.load_plates()
        self.wiring_ends()


def build():
    mats=finishes()
    for i in range(NQUADS):
        Panel(i,mats).build()
