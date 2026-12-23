"""MOCR-2 workstations. Origin of each bay is the upright projected onto floor.
The CAPCOM close shot sees Shelf between the ashtray, key plate and pad.
All machining, including radii, is baked once per distinct part. Meshes are
linked between bays with per-station material overrides.
"""
from math import radians, pi, tau, cos, sin, tan
import random

import bpy
import bmesh
from mathutils import Vector
import base
import shared
import craft

SEED = 6939601
BAYS = base.BAYS
W = base.BAY / 2
D = base.DEPTH
TOP = base.TOP
BOTTOM, UPPER = base.FACE_BOTTOM, base.FACE_TOP
DESK, BACK, FRONT = base.DESK, base.DESK_BACK, base.DESK_FRONT
UNDER = DESK - base.LEDGE_THICK
STILE = W - .020
PREFIX = 'RACKS_'

# Keep maintenance local. A replacement door doesn't mean a whole new cabinet.
REPAINT = (2, 5, 7, 9, 11, 15, 19, 22, 24, 32, 36, 41)
KICK_SCARS = (10, 22, 26, 32, 35, 37)
TOE_CONTACT = (-.394,.354,.428)
# Only racks with floor-mounted equipment have a low intake.
INTAKES = {2:(-.27,1),5:(.31,0),7:(-.274,1),9:(.321,2),13:(-.316,2),
           14:(.41,0),18:(.345,1),21:(-.335,0),23:(.364,2),25:(-.333,1),
           27:(-.315,0),29:(.294,2),31:(.312,0),33:(-.318,2),34:(-.30,1),
           36:(.317,2),38:(-.323,0),39:(-.290,1),42:(.352,2)}
BOWED = (3, 8, 10, 18, 24, 33, 38)
GHOSTS = {13:(.410,.257,-6.),23:(-.454,.158,2.),39:(.358,.183,-1.5)}
WORN_NOSE = {6:.27,20:-.402,35:.142}
POLISHED = (1, 3, 7, 9, 10, 13, 14, 16)      # end index, left then right
DULL = (1, 2, 6, 9, 12, 16)
# Remnants on the enamel where strips of paper tape were peeled away.
# End index, y and z on the side, length and tilt in degrees.
TAPE_ENDS = ((3,.154,1.043,.124,11.), (3,.197,1.059,.080,-3.),
             (8,.257,.996,.114,2.), (10,.332,1.086,.061,-7.),
             (13,.161,.987,.159,5.), (16,.309,1.073,.082,16.),
             (14,.167,1.121,.137,-8.), (14,.216,1.142,.094,9.))
ACTIVE = ('RETRO','FIDO','GUIDO','SURGEON','CAP_L','CAP_M','CAPCOM','EECOM',
          'GNC','CONTROL','INCO','AFLIGHT','FLIGHT','FAO','OPS','MGR')
# One slipped cover joint per wiring run. Numbers are displacements towards
# the right-hand end. They do not move the stiles, racks or centre lines.
JOINS = {3:-.007,9:.011,17:-.008,21:.009,25:.010,28:-.0085,31:.008,37:-.010,41:.006}
# x centre, radius along x, leading/trailing edge, rib bays, louvres below
GRILLES = ((0,.490,.091,D-.073,27,11), (0,.455,.122,D-.089,24,9),
           (0,.388,.149,D-.077,21,9), (0,.302,.115,D-.109,16,8),
           (-.245,.185,.218,D-.082,10,6), (.245,.185,.218,D-.082,10,6),
           (.167,.295,.268,D-.073,15,5), (-.156,.253,.197,D-.092,13,7),
           (-.034,.503,.107,D-.091,17,10), (.045,.447,.149,D-.083,12,7))
DIVIDERS = (9,12,7,8,5,5,5,13,8,6)
LID_STYLES = {4:0,5:8,11:1,14:2,18:9,24:0,27:9,32:0,34:8,37:1,38:8,41:7,42:5}
# Removable filter doors and ledges resurfaced during equipment refits.
REFITTED = (5,18,27,34,38)
RESURFACED = (3,16,21,27,31,36,39,42)
BRIDGED = (4,9,12,14,16,20,24,25,32,34,37,40)
RELAMPED = ('FIDO','SURGEON','GNC','OPS')
# Watts, lateral offset, tube length, aimed at centre of the writing shelf.
PRACTICALS = {'CAP_L':(.84,-.090,.625), 'CAPCOM':(.76,-.103,.59), 'FLIGHT':(.81,.071,.54)}

# Sites clear of the tray and live papers, x, y and radius in bay space.
OLD_CUPS = {7:(.314,-.328,.037),9:(.352,-.375,.036),
            13:(-.478,-.416,.032),18:(-.135,-.307,.031),
            23:(-.377,-.345,.036),27:(-.230,-.312,.041),
            33:(.179,-.336,.029),34:(.372,-.427,.042),
            38:(.124,-.309,.037),41:(.313,-.326,.038)}
TURN_BUTTONS = (0,7,9,16,18,23,27,29,33,36,39,42)
CLIPS = {0:.432, 5:.515, 8:-.513, 13:.497, 14:-.425, 19:.495, 22:.531,
         23:-.495, 29:.145, 31:-.515, 33:.517, 34:-.463, 39:.45, 41:-.286}
DOUBLE_JACKS = ('GUIDO','FLIGHT','EECOM','CAP_M','CONTROL','MGR','GNC')
CUFFS = ((-.226,-.512,-23.),(.232,-.479,18.),(.068,-.542,6.))
ROD_SEGMENTS = 12
TRIM_STEPS = 14
N_FLECKS = 138
# A slightly cooler mix of the survey enamel beneath the warm task sources.
ENAMEL = bytes(c+d for c,d in zip(bytes.fromhex(base.MINT),(-12,-1,-1))).hex()
# Insert map in millimetres from the centre of the key. The origin and plane
# are shared with TALK, LIFE and NOTES. Nothing here changes their heights.
TRACK_MM = (-243., -34., 320., 256.)
PIX_PER_MM = 7
# x, y, length, half width, bearing from X, stain. Just four stray lead bites.
NICKS = [(-166.,98.,6.8,.32,-22.,.85), (-171.,101.,1.8,.21,-29.,.73),
         (-26.,81.,5.7,.24, 38.,.71), (-16.2,114.1,4.3,.33, 61.,.70)]
# A heel sliding past the tray and a thumb turning the left edge of the pad.
RUBS = [(-175,88,.92,-.24),(-23,108,.64,.27)]
N_DRAGS = 30
# The glazed foot of a mug once set just beyond the tray. This is an old
# broken stain in the finish, separate from the moving glass and its shadow.
RING_MM = (-188.,131.,27.)
N_FIBRES = 3900
TRAY_SCORES = ((-42,6),(-35,19),(-36,-12))
N_CRUMBS = 32


def name(s):
    return PREFIX + s


class Part:
    """Build small, closed castings in bay space with eased edges throughout."""
    def __init__(self):
        self.bm = bmesh.new()
        self.slots = []
        self.rounded = []

    def face(self, points, mat):
        f = self.bm.faces.new(points)
        if mat not in self.slots:
            self.slots.append(mat)
        f.material_index = self.slots.index(mat)
        return f

    def prism(self, mat, lo, hi, profile, radius=0., axis=0, segments=2):
        """An extrusion along X, Y or Z. Sections are in YZ, ZX or XY."""
        if sum(x*t-y*s for (x,y),(s,t) in zip(profile,profile[1:]+profile[:1])) < 0:
            profile = profile[::-1]
        def vert(a,u,v):
            xyz=(a,u,v)
            return self.bm.verts.new(xyz[-axis:]+xyz[:-axis])
        p,q=([vert(a,u,v) for u,v in profile] for a in (lo,hi))
        self.face(p[::-1],mat)
        self.face(q,mat)
        for j in range(len(p)):
            self.face((p[j-1],p[j],q[j],q[j-1]),mat)
        if radius:
            edges=list(dict.fromkeys(e for v in p+q for e in v.link_edges))
            cut=bmesh.ops.bevel(self.bm, geom=edges, offset=radius, segments=segments,
                                profile=.50, affect='EDGES', clamp_overlap=True,
                                material=self.slots.index(mat), loop_slide=True)
            for f in cut['faces']:
                f.smooth=True
            self.rounded.extend(cut['verts'])

    def box(self, mat, x0,x1,y0,y1,z0,z1,r=0.,segments=2):
        self.prism(mat,x0,x1,[(y0,z0),(y1,z0),(y1,z1),(y0,z1)],r,segments=segments)


    def eyelet(self,mat,axis,a,b,u,v,r,n=12,inside=None):
        """Axis X takes YZ center, Y takes ZX, Z takes XY. Flush stamped head."""
        ring=[(u+r*cos(i*tau/n),v+r*sin(i*tau/n)) for i in range(n)]
        self.prism(mat,a,b,ring,axis=axis)
        if inside:
            start,end,color=inside
            r*=.66
            ring=[(u+r*cos(i*tau/n),v+r*sin(i*tau/n)) for i in range(n)]
            self.prism(color,start,end,ring,axis=axis)

    def opening(self,mat,outer,inner,z0,z1,radius=.0015):
        """Pressed rectangular cutout, no mitre lines across the face."""
        def loop(rect,z):
            x0,x1,y0,y1=rect
            return [self.bm.verts.new((x,y,z)) for x,y in
                    ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
        a,b,c,d=loop(outer,z0),loop(outer,z1),loop(inner,z1),loop(inner,z0)
        for u,v in [(a,b),(b,c),(c,d),(d,a)]:
            for i in range(4):
                self.face((u[i-1],u[i],v[i],v[i-1]),mat)
        fillets=[]
        for u in (a,b,c,d):
            fillets.extend(self.bm.edges.get((u[i-1],u[i])) for i in range(4))
        cut=bmesh.ops.bevel(self.bm,geom=fillets,offset=radius,segments=2,
                             profile=.5,material=self.slots.index(mat))
        for f in cut['faces']:
            f.smooth=True
        self.rounded.extend(cut['verts'])

    def lengthwise(self,mat,profile,start,end,bow=0.,groups=None,sleeve=0.):
        """Rolled extrusion. A deflected centre spans between rigid mounts."""
        rings=[]
        sections=TRIM_STEPS if bow else 1
        breaks=[start+(end-start)*i/sections for i in range(sections+1)]
        if sleeve:
            breaks[1:1]=[start+sleeve]
            breaks[-1:-1]=[end-sleeve]
        for x in breaks:
            t=(x-start)/(end-start)
            fraction=4*t*(1-t)
            yoff=bow*fraction
            zoff=-abs(bow)*fraction*.42
            rings.append([self.bm.verts.new((x,y+yoff,z+zoff)) for y,z in profile])
        self.face(rings[0][::-1],mat)
        self.face(rings[-1],mat)
        for j,(u,v) in enumerate(zip(rings,rings[1:])):
            cap=sleeve and (j==0 or j==len(rings)-2)
            for i in range(len(u)):
                finish=groups.get(i,mat) if groups else mat
                if cap and finish!='Seal':
                    finish='Satin'
                self.face((u[i-1],u[i],v[i],v[i-1]),finish)

    def finish(self, label):
        me=bpy.data.meshes.new(name(label))
        for key in self.slots:
            me.materials.append(_mats[key])
        bm=self.bm
        bm.normal_update()
        bm.verts.index_update()
        # Make the curved return tangent to the original planes instead of
        # softening the broad flat fronts and introducing gradients on the shelf.
        normals={}
        for v in self.rounded:
            flats=[tuple(f.normal) for f in v.link_faces if not f.smooth]
            if flats:
                normals[v.index]=flats
        bm.to_mesh(me)
        bm.free()
        if self.rounded:
            # Preserve split normals on sharp corners. A vertex shared by two
            # planes at a stamped corner can have more than one tangent.
            loops=[(0.,0.,0.)]*len(me.loops)
            for f in me.polygons:
                n=f.normal
                for index in f.loop_indices:
                    if f.use_smooth:
                        choices=normals.get(me.loops[index].vertex_index)
                        if choices:
                            loops[index]=max(choices,key=n.dot)
                    else:
                        loops[index]=tuple(n)
            me.normals_split_custom_set(loops)
        me.update()
        return me


def instance(b,label,make,variant='',overrides=None,x=0,y=0,z=0):
    token=(label,variant)
    if token not in _parts:
        p=Part()
        make(p)
        _parts[token]=(p.finish(label+str(variant)),p.slots)
    data,keys=_parts[token]
    obj=bpy.data.objects.new(name(b.id+'_'+label),data)
    _coll.objects.link(obj)
    obj.location=base.local(b,x,y,z)
    for src,dest in (overrides or {}).items():
        s=obj.material_slots[keys.index(src)]
        s.link='OBJECT'
        s.material=_mats[dest]
    return obj


def surface(key,code,rough,metal=0.,variation=0.,lit=0.):
    m=bpy.data.materials.new(name(('EMIT_' if lit else '')+key))
    _mats[key]=m
    m.use_nodes=True
    rgba=shared._rgba(code)
    m.diffuse_color=rgba
    m.metallic=metal
    m.roughness=rough
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=rgba
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if lit:
        p.inputs['Emission Color'].default_value=rgba
        p.inputs['Emission Strength'].default_value=lit
        m.cycles.emission_sampling='NONE'
    if variation:
        craft.vary(m,hue=.012,value=variation,rough=.105,scale=7.,seed=len(_mats)*.109)
    return m


def opal(key,tint,level):
    # The direct light is from lamp(). Here the tube loses light at the
    # sockets and shows a gentle longitudinal striation in reflections.
    mat=surface(key,'D6CCAC',.49,lit=level)
    tree=mat.node_tree
    new,link=tree.nodes.new,tree.links.new
    p=tree.nodes.get('Principled BSDF')
    xyz=new('ShaderNodeTexCoord').outputs['Object']
    wave=new('ShaderNodeTexWave')
    wave.bands_direction='Y'
    wave.inputs['Scale'].default_value=201.
    link(xyz,wave.inputs[0])
    sep=new('ShaderNodeSeparateXYZ')
    link(xyz,sep.inputs[0])
    ab=new('ShaderNodeMath')
    ab.operation='ABSOLUTE'
    link(sep.outputs['X'],ab.inputs[0])
    ends=new('ShaderNodeMapRange')
    ends.inputs[1].default_value=.41
    ends.inputs[2].default_value=.56
    ends.inputs[3].default_value=1.
    ends.inputs[4].default_value=.32
    link(ab.outputs[0],ends.inputs[0])
    grain=new('ShaderNodeMixRGB')
    grain.inputs[1].default_value=shared._rgba(tint)
    grain.inputs[2].default_value=tuple(c*.89 for c in shared._rgba(tint)[:3])+(1.,)
    link(wave.outputs[0],grain.inputs[0])
    mod=new('ShaderNodeVectorMath')
    mod.operation='SCALE'
    link(grain.outputs[0],mod.inputs[0])
    link(ends.outputs[0],mod.inputs['Scale'])
    link(mod.outputs[0],p.inputs['Emission Color'])


def materials():
    surface('Bottle',ENAMEL,.395,variation=.179)
    surface('Blue batch','78918E',.446,variation=.154)
    surface('Olive batch','ABAF92',.392,variation=.144)
    surface('Face','A3B5A9',.395,variation=.118)
    surface('Dark trim',base.LIP,.309,variation=.09)
    surface('Bumper',base.LIP,.395,variation=.129)
    surface('Seal','252829',.71)
    surface('Louvre paint','778378',.52,.14,.172)
    surface('Vent','363F3E',.68)
    surface('Cold rolled','666C69',.485,.31,.168)
    surface('Undercoat','68716A',.469)
    surface('Steel',shared.DURAL,.259,.77,.09)
    surface('Satin','ABADA1',.43,.65,.085)
    surface('Nickel','C7CBC5',.281,.57,.070)
    surface('Writing surface',base.LAMINATE,.387,variation=.093)
    surface('Tarnish','6B675A',.595,.47,.125)
    wear_finishes()
    laminate()
    surface('Channel','776E60',.48)
    surface('Lens','CABDA3',.48)
    opal('Opal','FFB16D',1.57)
    opal('Late batch','FFA55B',1.49)
    surface('Rolled alloy','A2AB9F',.382,.37,.092)
    orange_peel(surface('End enamel',base.MINT,.281,variation=.084))
    surface('Nose bead','8C8D80',.407,.28,.218)
    surface('Socket plate','B8BFB7',.336,.41,.11)
    surface('Adhesive backing','D9D6B9',.665,variation=.16)
    surface('Torn gum','B3AE83',.486,variation=.13)
    surface('Vent screen','8A9186',.49,.19,.168)
    surface('Grille frame','B3B7A7',.338,.38,.148)
    surface('Joint','303737',.68)
    trim_finishes()
    surface('Deep green','71887C',.428,variation=.142)
    surface('Tin grey','A2ABA5',.474,variation=.19)
    surface('Filter lid','81948A',.564,.055,.164)
    surface('Duct flange','697C73',.517,.18,.12)
    for key,paint in (('Old sheet','ABA992'),('Cool sheet','9DAAA1')):
        sheet=surface(key,paint,.54,variation=.129)
        handling(sheet,FRONT+.021,1,.079,'7F705A',.48,-.117,(.95,3.8,1.))
    # Separate clear enamel on the two removable sides. A small amount of
    # texture in the reflection keeps it from becoming a second sharp image.
    for key in ('End enamel','Worn corner'):
        mat=_mats[key]
        p=mat.node_tree.nodes.get('Principled BSDF')
        p.inputs['Coat Weight'].default_value=.68
        p.inputs['Coat Roughness'].default_value=.157
        mat.node_tree.links.new(p.inputs['Normal'].links[0].from_socket,p.inputs['Coat Normal'])



def handling(mat,edge,coord,width,colour,amount,polish,stretch):
    """Loss of finish close to an edge in local metres, broken by wear
    in world coordinates so no two adjoining doors carry the same mark."""
    tree=mat.node_tree
    p=craft.principled(mat)
    node,link=tree.nodes.new,tree.links.new
    uv=node('ShaderNodeTexCoord').outputs['Object']
    xyz=node('ShaderNodeSeparateXYZ')
    link(uv,xyz.inputs[0])
    space=node('ShaderNodeVectorMath')
    space.operation='MULTIPLY'
    link(node('ShaderNodeNewGeometry').outputs['Position'],space.inputs[0])
    space.inputs[1].default_value=stretch
    w=craft._noise(tree,6.7,detail=3.,coords=space.outputs[0]).outputs['Fac']
    mul=lambda a,b:craft._math(tree,'MULTIPLY',a,b)
    add=lambda a,b:craft._math(tree,'ADD',a,b)
    rel=add(xyz.outputs[coord],-edge)
    into=add(rel,mul(add(w,-.5),width*.53))
    fade=node('ShaderNodeMapRange')
    fade.interpolation_type='SMOOTHSTEP'
    link(into,fade.inputs[0])
    for ip,value in zip(fade.inputs[1:5],(0.,width,1.,0.)):
        ip.default_value=value
    weight=mul(fade.outputs[0],add(mul(w,1.58),.14))
    base_colour=craft._source(tree,p.inputs['Base Color'])
    base_rough=craft._source(tree,p.inputs['Roughness'],'VALUE')
    tint=craft._mix_color(tree,mul(weight,amount),base_colour,shared._rgba(colour))
    link(tint,p.inputs['Base Color'])
    link(add(base_rough,mul(weight,polish)),p.inputs['Roughness'])


def old_spill():
    """A few auxiliary ledges have caught the drips of cups set aside
    during shift changes. Use local geometry for a real radius, world
    coordinates to break up each ring differently. No baked lighting."""
    mat=_mats['Writing surface'].copy()
    _mats['Shift change']=mat
    mat.name=name('Shift change')
    nt=mat.node_tree
    p=craft.principled(mat)
    node,link=nt.nodes.new,nt.links.new
    center=node('ShaderNodeAttribute')
    center.attribute_type='OBJECT'
    center.attribute_name=name('Cup')
    local=node('ShaderNodeTexCoord').outputs['Object']
    dist=node('ShaderNodeVectorMath')
    dist.operation='DISTANCE'
    link(local,dist.inputs[0])
    link(center.outputs['Vector'],dist.inputs[1])
    pos=node('ShaderNodeNewGeometry').outputs['Position']
    spots=craft._noise(nt,61.,detail=3,coords=pos).outputs[0]
    drift=craft._noise(nt,14.,detail=2,coords=pos).outputs[0]
    mul=lambda a,b:craft._math(nt,'MULTIPLY',a,b)
    add=lambda a,b:craft._math(nt,'ADD',a,b)
    radius=node('ShaderNodeAttribute')
    radius.attribute_type='OBJECT'
    radius.attribute_name=name('Footprint')
    d=add(craft._math(nt,'SUBTRACT',dist.outputs[1],radius.outputs['Fac']),
          mul(add(spots,-.5),.015))
    outer=craft._math(nt,'ABSOLUTE',d)
    lip=craft._math(nt,'SUBTRACT',1.,mul(outer,175.),clamp=True)
    bleed=craft._math(nt,'SUBTRACT',1.,mul(outer,41.),clamp=True)
    edge=craft._math(nt,'MULTIPLY',add(drift,-.31),2.94,clamp=True)
    f=mul(edge,add(mul(lip,.93),mul(bleed,.22)))
    c0=craft._source(nt,p.inputs['Base Color'])
    r0=craft._source(nt,p.inputs['Roughness'],'VALUE')
    link(craft._mix_color(nt,f,c0,shared._rgba('775337')),p.inputs['Base Color'])
    link(add(r0,mul(f,.135)),p.inputs['Roughness'])


def trim_finishes():
    # Slightly yellowed high-pressure laminate and the dull edge of the
    # cold rolled service panels. Cuffs buff the outer edge of occupied bays.
    for label in ('Writing surface','Cuff 0','Cuff 1','Cuff 2'):
        used=label.startswith('Cuff')
        handling(_mats[label],FRONT+.020,1,.094 if used else .080,
                 '786E5A',.67 if used else .49,-.086 if used else -.039,(1.,3.8,1.))
    old_spill()
    door=surface('Access door','96A898',.405,variation=.205)
    handling(door,.205,2,.103,'514943',.43,.132,(1.3,1.,3.6))
    foot=surface('Dusted sill','393C3A',.604,.08,.212)
    handling(foot,.014,2,.045,'83796B',.39,.094,(.9,1.,4.2))
    surface('Latch rim','ACB6AE',.34,.38,.141)
    surface('Latch black','474D47',.67)
    surface('Foot tread','BEC1B5',.326,.39,.167)
    surface('Intake face','889288',.43,.27,.194)
    surface('Bright score','BCB49F',.328,.29,.17)
    surface('Shoe rubber','272928',.762)


def orange_peel(mat,scale=940.,depth=.000031):
    nt=mat.node_tree
    node=nt.nodes.new
    link=nt.links.new
    # A shallow die ripple under the sprayed finish keeps specular lines alive
    # even when the enamel's much finer texture is beyond the resolving limit.
    tex=node('ShaderNodeTexCoord')
    normal=None
    for freq,dist,weight in [(8.,.00092,.42),(scale,depth,.51)]:
        n=node('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=2.
        link(tex.outputs['Object'],n.inputs[0])
        b=node('ShaderNodeBump')
        link(n.outputs[0],b.inputs['Height'])
        b.inputs['Strength'].default_value=weight
        b.inputs['Distance'].default_value=dist
        if normal is not None:
            link(normal,b.inputs['Normal'])
        normal=b.outputs[0]
    link(normal,nt.nodes.get('Principled BSDF').inputs['Normal'])


def rubbed(key,code,change,center,span,base_finish,new_finish,angle=0.,label=False):
    """Spot wear in object coordinates. Handles reversed by mirroring still
    have their rub on the exposed side. Finish is (roughness, metallic)."""
    mat=surface(key,code,*base_finish)
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    link=nt.links.new
    node=nt.nodes.new
    coord=node('ShaderNodeTexCoord').outputs['Object']
    local=node('ShaderNodeMapping')
    local.vector_type='TEXTURE'
    local.inputs['Scale'].default_value=span
    local.inputs['Location'].default_value=center
    local.inputs['Rotation'].default_value=(0.,0.,radians(angle))
    link(coord,local.inputs[0])

    def calc(op,a,b):
        n=node('ShaderNodeMath')
        n.operation=op
        for o,v in zip(n.inputs,(a,b)):
            if isinstance(v,bpy.types.NodeSocket):
                link(v,o)
            else:
                o.default_value=v
        return n.outputs[0]
    # A rectangular glue ghost with broken edges, elliptical rubs on the
    # phenolic rail, a thin metallic streak on the kick plate.
    dist=node('ShaderNodeVectorMath')
    dist.operation='ABSOLUTE' if label else 'LENGTH'
    link(local.outputs[0],dist.inputs[0])
    if label:
        axes=node('ShaderNodeSeparateXYZ')
        link(dist.outputs[0],axes.inputs[0])
        dx,dy,dz=axes.outputs
        r=calc('MAXIMUM',calc('MAXIMUM',dx,dy),dz)
    else:
        r=dist.outputs[1]
    n=node('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value=167. if label else 84.
    n.inputs['Detail'].default_value=4.
    link(coord,n.inputs[0])
    tear=calc('SUBTRACT',n.outputs[0],.50)
    fray=.38 if label else .73 if key=='Worn corner' or key.startswith('Cuff') else 1.42
    r=calc('ADD',r,calc('MULTIPLY',tear,fray))
    mask=node('ShaderNodeMapRange')
    link(r,mask.inputs['Value'])
    mask.inputs[1].default_value=1.064
    mask.inputs[2].default_value=.93 if label else .19
    mask.inputs[4].default_value=.84
    f=mask.outputs[0]
    if label:
        f=calc('MULTIPLY',f,calc('ADD',.33,n.outputs[0]))
    shade=node('ShaderNodeMixRGB')
    link(f,shade.inputs[0])
    shade.inputs[1].default_value=shared._rgba(code)
    shade.inputs[2].default_value=shared._rgba(change)
    link(shade.outputs[0],p.inputs['Base Color'])
    for tag,start,end in zip(('Roughness','Metallic'),base_finish,new_finish):
        if start!=end:
            value=calc('ADD',start,calc('MULTIPLY',f,end-start))
            link(value,p.inputs[tag])
    craft.vary(mat,hue=.008,value=.081,rough=.104,scale=8.9,seed=2.05)
    return mat


def wear_finishes():
    corner=rubbed('Worn corner',base.MINT,'C4C4AE',
                  (W-.001,-.018,1.189),(.074,.131,.168),(.352,0.),(.150,.37))
    for j,(x,y,angle) in GHOSTS.items():
        rubbed('Adhesive '+str(j),base.MINT,'C9B679',(x,y,TOP),
               (.096,.027,.011),(.392,0.),(.59,.0),angle,label=True)
    for j,x in WORN_NOSE.items():
        rubbed('Smooth band '+str(j),base.LIP,'C4BEAF',(x,FRONT,DESK-.007),
               (.213,.029,.015),(.413,.05),(.181,.48))
    for j,x in enumerate(TOE_CONTACT):
        rubbed('Shoe scrape '+str(j),'656B66','B2AA9A',(x,.019,.158),
               (.204,.008,.042),(.46,.25),(.294,.31))
    for j,(x,y,a) in enumerate(CUFFS):
        rubbed('Cuff '+str(j),base.LAMINATE,'8E8C7E',(x,y,DESK),
               (.278,.146,.032),(.428,0.),(.237,0.),a)
    for m in (corner,_mats['Bottle'],_mats['Face'],_mats['Olive batch'],_mats['Blue batch']):
        orange_peel(m)


def tray_wear(stroke):
    """Short curved scores from rotating a heavy glass foot on grit.
    Earlier tray positions leave a broken sheen outside today's footprint.
    Positions in mm, relative to the key centre. No contact shading.
    """
    rng=random.Random(SEED+2)
    x,y,r,_=base.TRAY
    x=x*1000+15.5
    y=y*1000+11.
    for j,(first,last) in enumerate(TRAY_SCORES):
        radius=r*1000*.80+j*.66
        for a in range(first,last):
            t=radians(a)
            d=radius+.11*sin(11*t)+rng.gauss(0,.055)
            wt=sin(pi*(a-first)/(last-first))*rng.uniform(.09,.48)
            # The glass rides over the high points in the resin. Only one
            # of the three tracks takes a continuous cut at a time.
            wt*=.17 if -23+j<a<-17+j or -10<a<-7 else (.79 if j==1 else .36)
            if j==1:
                # Burnish across the line, leaving a little dirt at the cut.
                stroke(x+d*cos(t),y+d*sin(t),1.48,1.12,a+90,.36*wt,0)
                stroke(x+(d+.24)*cos(t),y+(d+.24)*sin(t),1.51,.26,a+90,.58*wt,1)
            stroke(x+d*cos(t),y+d*sin(t),1.41,.21,a+90,wt,2)
    # A sideways wipe through one of the four graphite bites. A smudge
    # catches in the tooth of the finish, only a few grains remain dark.
    x,y=NICKS[2][:2]
    for j in range(N_CRUMBS):
        dx=min(8,rng.expovariate(.46))
        dy=rng.gauss(0,.97+dx*.08)
        stroke(x+dx,y+dy,.41+dx*.42,.21+dx*.05,6,.054,1)
        if j%4==0:
            stroke(x+dx,y+dy,rng.uniform(.43,1.14),rng.uniform(.16,.29),
                   rng.gauss(24,28),rng.uniform(.38,.83),1)


def work_marks(stroke):
    """Old feet, line of a heel and oblique pencil drags left in the resin.
    Each mark has a broken centre and a wider margin of softened finish."""
    rng=random.Random(SEED+731)
    def arc(x,y,r,lo,hi,weight,width,channel):
        for a in range(lo,hi,1):
            t=radians(a)
            d=r+.18*sin(17*t)+rng.uniform(-.23,.23)
            edge=min(1.,(a-lo+1.)/5.,(hi-a+1.)/8.)
            w=weight*edge*rng.uniform(.36,1.1)*(.84+.5*cos(13*t))
            stroke(x+d*cos(t),y+d*sin(t),2.3,width*rng.uniform(.75,1.29),a+90,w,channel)
    # The glazed foot has skipped across a previous ring, leaving only
    # two sections of its edge. Some liquid crept past the outer lip.
    for lo,hi,wt in ((-126,-84,.3),(-76,-6,.30),(1,18,.25),(24,93,.32)):
        arc(-186.,126.,34.,lo,hi,wt*.81,.73,1)
        arc(-186.,126.,34.7,lo,hi,wt*.31,1.61,1)
        arc(-186.,126.,33.,lo,hi,wt*.35,.52,2)
    for cx,cy,r in ((-159.,94.2,1.5),(-162.,92.8,.6),(-157.4,96.4,.43),
                    (-151.5,104.,.93),(-147.,113.,1.1)):
        stroke(cx,cy,2.4*r,r*.93,22,.25,1)
    # Arc of a previously shifted glass. Scuff highlights run across and
    # through two of the graphite cuts. Let a few lands shine through.
    for x,y,start,end in ((-63,105,-51,36),(-103,109,178,239)):
        arc(x,y,41,start,end,.21,4.3,0)
        for j in range(7):
            radius=rng.uniform(38.4,43.8)
            lo=rng.randint(start,end-11)
            arc(x,y,radius,lo,min(end,lo+rng.randint(7,28)),rng.uniform(.12,.27),
                rng.uniform(.2,.6),2 if j%3 else 1)
    for x,y,l,a in [(-154.,85.,26.,-31),(-26.,85.,17.,-38),(-16.,128.,15.,-74),
                    (-146.,126.,37.,-21),(-28.,111.,17.,-27),(-37.,77.,11.,-81)]:
        stroke(x,y,l,.96,a,.085,1)
        stroke(x,y,l,.22,a,.23 if x>-40 else .38,1)
        stroke(x,y+.38,l*.93,.26,a,.25 if x>-40 else .41,2)
    for x,y,*_ in (NICKS[0], NICKS[2], NICKS[3]):
        stroke(x+1.7,y+.6,9.,1.7,17.,.17,1)
        stroke(x,y,4.6,.34,34.,.34,1)


def wear_image():
    """Three masks. R is polish, G dark marks, B pale fibres and abrasion.
    The edge of the image fades to unmarked material. No lighting in the map.
    """
    import numpy as np
    xmin,ymin,w,h=TRACK_MM
    nx,ny=int(w*PIX_PER_MM),int(h*PIX_PER_MM)
    x=xmin+(np.arange(nx,dtype='f')+.5)/PIX_PER_MM
    y=ymin+(np.arange(ny,dtype='f')[:,None]+.5)/PIX_PER_MM
    pixels=np.zeros((ny,nx,4),'f')
    pixels[:,:,3]=1
    rng=random.Random(SEED)
    for cx,cy,s,a in RUBS:
        u=( (x-cx)*cos(a)+(y-cy)*sin(a))/s
        v=(-(x-cx)*sin(a)+(y-cy)*cos(a))/s
        rub=pixels[:,:,0]
        for dx,dy,rx,ry,wt in [(-12,0,26,37,.76),(16,-11,16,28,.72),(23,22,23,14,.55),
                                (-11,41,14,20,.50),(6,47,9,17,.35)]:
            field=((u-dx)/rx)**2+((v-dy)/ry)**2
            rub+=wt*np.exp(-field)

    def stroke(cx,cy,length,width,angle,weight,channel):
        r=.56*length+3*width
        i,j=np.searchsorted(x,[cx-r,cx+r])
        k,l=np.searchsorted(y[:,0],[cy-r,cy+r])
        if i==j or k==l:
            return
        dx,dy=x[i:j]-cx,y[k:l]-cy
        c,s=cos(radians(angle)),sin(radians(angle))
        u=(c*dx+s*dy)*2/length
        v=(c*dy-s*dx)/width
        # slightly varying pressure and a skidding trail
        mask=np.maximum(0,1-u*u)*np.exp(-((v+.47*u*u)**2))
        pixels[k:l,i:j,channel]+=weight*mask
    for x0,y0,length,width,angle,wt in NICKS:
        stroke(x0,y0,length,width*3,angle,wt*.185,1)
        stroke(x0,y0,length,width,angle,wt,1)
        stroke(x0+width,y0+.27,length*1.14,width*.72,angle,wt*.77,2)
    for _ in range(N_DRAGS):
        cy=rng.uniform(23,194)
        cx=rng.uniform(-221,41)
        angle=rng.choice((12,-16,-4))+rng.gauss(0,5)
        # Let this group of cuts die out before the pad. Avoid an apparent
        # extension of a line of the ruling onto the desk in the early frames.
        if cx>-38 and cy>55:
            angle-=32.
            cx-=6.
        for j in range(rng.choice((1,1,2,4))):
            stroke(cx+rng.gauss(0,3),cy+rng.gauss(0,.65),
                   rng.uniform(6,17 if cx>-44 else 49),rng.uniform(.080,.19),angle+rng.random(),
                   rng.uniform(.18,.55),2)
    # A few specks embedded in resin near the working region.
    for _ in range(N_FLECKS):
        stroke(rng.uniform(-222,54),rng.uniform(15,180),rng.uniform(.21,1.4),
               rng.uniform(.092,.24),rng.uniform(0,178),rng.uniform(.12,.52),1)
    # Flecks impressed in the laminate. Occasional longer
    # slubs along the original paper grain, both buff and darker colours.
    rng=random.Random(SEED+1)
    for _ in range(N_FIBRES):
        dark=rng.random()<.47
        stroke(rng.uniform(-236,66),rng.uniform(0,193),
               min(5.6,.62+rng.expovariate(.94)),rng.uniform(.065,.265),
               rng.gauss(8,31),rng.uniform(.12,.43) if dark else rng.uniform(.26,.75),
               1 if dark else 2)
    # Interrupted arcs from the high points of the ceramic foot. Vary
    # pressure locally and let a few of the tiny beads dry off the line.
    cx,cy,radius=RING_MM
    for a0,a1,band,weight in [(153,188,.38,.19),(200,231,.81,.37),
                              (240,279,.64,.27),(284,302,.57,.19),(310,334,.95,.32),
                              (339,363,.52,.17),(409,442,.34,.24)]:
        for a in range(a0,a1,2):
            t=radians(a)
            d=radius+.26*sin(5*t)+rng.uniform(-.18,.18)
            pressure=rng.uniform(.42,1.28)*min(1,(a-a0+1)/5,(a1-a+1)/5)
            width=band*rng.uniform(.48,1.13)
            stroke(cx+d*cos(t),cy+d*sin(t),2.35,width,a+90,weight*pressure,1)
            if rng.random()<.32:
                d+=rng.uniform(-1.4,.8)
                stroke(cx+d*cos(t),cy+d*sin(t),rng.uniform(.5,1.62),width*.54,
                       a+90,weight*.7,1)
    tray_wear(stroke)
    work_marks(stroke)
    feather=np.minimum(np.minimum(x-xmin,xmin+w-x),np.minimum(y-ymin,ymin+h-y))
    pixels[:,:,:3]*=np.clip(feather/17,0,1)[:,:,None]
    im=bpy.data.images.new(name('CAPCOM contact and scuffs'),nx,ny,alpha=False,is_data=True)
    im.pixels.foreach_set(np.clip(pixels,0.,1.).ravel())
    im.update()
    im.pack()
    return im


def laminate():
    """Fine, printed high-pressure laminate worn through its satin finish."""
    import assets
    m=surface('CAPCOM laminate',base.LAMINATE,.405)
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.location=(920,100)
    nt.nodes.get('Material Output').location=(1240,100)

    def node(kind,x,y,title):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=x,y
        n.label=title
        return n

    def connect(v,socket):
        if isinstance(v,bpy.types.NodeSocket):
            nt.links.new(v,socket)
        else:
            socket.default_value=v

    def math_out(op,a,b,*args):
        c,x,y=args if len(args)==3 else (None,*args)
        n=node('Math',x,y,'')
        n.operation=op
        connect(a,n.inputs[0])
        connect(b,n.inputs[1])
        if c is not None:
            connect(c,n.inputs[2])
        return n.outputs[0]

    def mix(f,a,b,x,y,label):
        n=node('MixRGB',x,y,label)
        for idx,arg in enumerate((f,a,b)):
            connect(arg,n.inputs[idx])
        return n.outputs[0]

    uv=node('TexCoord',-2070,40,'Bay coordinates').outputs['Object']
    def field(label,scale,offset,pos_y,ang=0):
        n=node('Mapping',-1850,pos_y,label)
        n.inputs['Scale'].default_value=(*scale,1.)
        n.inputs['Location'].default_value=(*offset,0.)
        n.inputs['Rotation'].default_value=(0,0,ang)
        connect(uv,n.inputs['Vector'])
        return n.outputs[0]

    def noise(label,scale,detail,y):
        n=node('TexNoise',-1500,y,label)
        connect(uv,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        return n.outputs[0]

    def mapped(im,coord,y,clip):
        n=node('TexImage',-1540,y,im.name)
        n.image=im
        n.extension='CLIP' if clip else 'REPEAT'
        connect(coord,n.inputs[0])
        return n.outputs[0]

    x0,y0,w,h=TRACK_MM
    dx,dy=[(base.ORIGIN[j]-base.local(base.CAP)[j])*1000. for j in (0,1)]
    insert=field('Insert, no repeat',(1000./w,1000./h),(-(dx+x0)/w,-(dy+y0)/h),180)
    contact=mapped(wear_image(),insert,180,True)
    channels=node('SeparateXYZ',-1200,180,'Polish • lead • score')
    connect(contact,channels.inputs[0])
    hand,lead,scar=channels.outputs
    # Long, almost transverse wipe marks. Independent image datablock so a
    # different department can use the same map and change its colour space.
    mop=field('Damp rag', (3.26,3.26),(.39,.51),-300,radians(81.))
    pic=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'),check_existing=False)
    pic.name=name('Wipe marks')
    pic.colorspace_settings.name='Non-Color'
    pic.pack()
    wipe=mapped(pic,mop,-300,False)
    rubbed=field('Tool wear',(3.52,3.52),(.393,.537),1100,radians(-12))
    speck=bpy.data.images.load(assets.path('acg_plastic010','rough'),check_existing=False)
    speck.name=name('Aged resin')
    speck.colorspace_settings.name='Non-Color'
    speck.pack()
    scratches=mapped(speck,rubbed,1100,False)
    fleck=noise('Paper flecks',1190.,2.,640)
    dapple=math_out('MULTIPLY_ADD',scratches,.50,-.265,-1190,860)
    tint=math_out('ADD',dapple,fleck,-970,830)
    tooth=noise('Satin stipple',3120.,2.,-840)
    coat=math_out('MULTIPLY_ADD',wipe,3.9,.58,-1080,-180)
    touched=math_out('MULTIPLY',coat,hand,-860,150)
    # Laminate contains both fine paper slubs and wider flecks. Recognition
    # of this pattern falls off naturally as focus travels to the keycap.
    # Paper reinforcement has a short grain in the rolling direction.
    # Keep the coarser mottling mainly in the reflected tubes.
    grain=field('Sheet direction',(.53,1.65),(0.,0.),1440,radians(7.))
    pulp=node('TexNoise',-1500,1440,'Pulp islands')
    connect(grain,pulp.inputs['Vector'])
    pulp.inputs['Scale'].default_value=325.
    pulp.inputs['Detail'].default_value=2.
    swarf=math_out('MULTIPLY_ADD',pulp.outputs[0],.34,-.17,-1200,1440)
    tint=math_out('ADD',tint,swarf,-975,1120)
    base_color=mix(tint,shared._rgba('697571'),shared._rgba('D7D8C9'),-750,750,'Printed colour')
    worn=mix(touched,base_color,shared._rgba('807863'),-535,750,'Thumb polish')
    broken=mix(scar,worn,shared._rgba('E1DBC2'),-300,750,'Cut resin')
    dark=mix(lead,broken,shared._rgba('3C3229'),-70,750,'Ground-in marks')
    connect(dark,p.inputs['Base Color'])
    cured=math_out('MULTIPLY_ADD',tooth,.18,.105,-830,-130)
    cured=math_out('MULTIPLY_ADD',scratches,.448,cured,-615,-130)
    dirt=math_out('MULTIPLY_ADD',wipe,.47,cured,-355,-150)
    sheen=math_out('MULTIPLY_ADD',touched,-.154,dirt,-110,-150)
    rough=math_out('MULTIPLY_ADD',scar,.194,sheen,135,-150)
    residue=math_out('MULTIPLY_ADD',lead,.19,rough,355,-150)
    connect(residue,p.inputs['Roughness'])
    height=math_out('MULTIPLY_ADD',scar,-.67,tooth,-330,-515)
    grooves=math_out('MULTIPLY_ADD',lead,-.91,height,-85,-515)
    bump=node('Bump',410,-410,'Rolled texture')
    bump.inputs['Strength'].default_value=.48
    bump.inputs['Distance'].default_value=.000087
    connect(grooves,bump.inputs['Height'])
    connect(bump.outputs[0],p.inputs['Normal'])


def cabinet(p,split,turn):
    """Lower equipment trunk, with space for the seated operator's legs."""
    a=STILE
    p.prism('Bottle',-a,a,[(.04,.111),(D-.019,.111),(D-.019,TOP-.021),
                           (.013,TOP-.021),(.013,UNDER),(.04,.668)],.003)
    p.box('Seal',-a,a,D-.019,D-.014,.122,TOP-.023)
    p.box('Bottle',-a+.002,a-.002,D-.014,D,.127,TOP-.026,.004)
    p.box('Undercoat',-a+.001,a-.001,.026,.04,.198,.666,.003)
    # One low service panel at a seat. Auxiliary units have double doors.
    panels=((-a+.006,-.003),(.003,a-.006)) if split else ((-a+.006,a-.006),)
    for j,(left,right) in enumerate(panels):
        p.box('Access door',left,right,.015,.026,.208,.657,.0044)
        x=left+.043 if j else right-.043
        p.eyelet('Seal',1,.012,.0155,.574,x,.0145,12,(.010,.0125,'Satin'))
        p.box('Dark trim',x-.0015,x+.0015,.0096,.0102,.568,.58)
        # Pulls low enough to show below the shelf. A shut leaf sits
        # behind a nickel shoulder with a worn dark thumb recess.
        if turn:
            # Removable lower covers on the power units. Quarter turns
            # and a broad thumb wing instead of paired inset grips.
            x=left+.055 if j else right-.055
            p.eyelet('Undercoat',1,.010,.0152,.322,x,.026,14,
                     (.006,.0104,'Foot tread'))
            p.box('Latch rim',x-.019,x+.019,.001,.0063,.316,.328,.0022,1)
        else:
            x=left+.076 if j else right-.076
            z=.336 if split else .371
            p.box('Joint',x-.047,x+.047,.010,.0153,z-.035,z+.035,.0021,1)
            p.box('Latch rim',x-.043,x+.043,.0076,.011,z-.031,z+.032,.0012,1)
            p.box('Latch black',x-.036,x+.036,.0068,.008,z-.024,z+.022)
            p.box('Foot tread',x-.038,x+.038,.003,.0085,z+.009,z+.025,.0023)
        u=right-.017 if j else left+.017
        p.box('Undercoat',u-.017,u+.017,.010,.0153,.251,.317,.0018,1)
        p.box('Rolled alloy',u-.007,u+.007,.003,.011,.256,.313,.003,2)
    # Two short knuckles of the rear service hatch.
    for z in (.259,1.038):
        p.box('Satin',-a-.004,-a+.007,D-.011,D-.0004,z,z+.058,.002)


def intake(p,style):
    """Low pressed air inlets for the power units. A shadowed slot below
    each folded tab. The transverse plate is screwed down, not just a decal."""
    count=(6,4,5)[style]
    groups=(2,3,1)[style]
    span=(.124,.082,.182)[style]
    pitch=.024
    width=span*groups+.048
    height=pitch*count+.038
    a,h=width*.5,height*.5
    p.box('Undercoat',-a,a,.010,.0153,-h,h,.0023,1)
    p.box('Intake face',-a+.006,a-.006,.007,.011,-h+.005,h-.005,.0013,1)
    for i in range(groups):
        x=span*(i-(groups-1)/2)
        w=span*.5-.007
        for j in range(count):
            z=pitch*(j-(count-1)/2)
            p.prism('Latch black',x-w,x+w,[(.005,z-.006),(.0072,z-.006),
                    (.0072,z+.007),(.005,z+.007)])
            p.prism('Bottle',x-w-.002,x+w+.002,
                    [(.001,z+.001),(.002,z+.001),(.0072,z+.006),
                     (.0072,z+.012),(.002,z+.006),(.001,z+.004)])
    for x in (-a+.015,a-.015):
        p.eyelet('Seal',1,.0054,.0072,0,x,.007,8,(.005,.0055,'Satin'))


def heel_marks(p,style):
    """Paired sole transferred black and bright worn edges of the plate.
    The streaks break as the heel slides down and to one side."""
    rng=random.Random(SEED+111+style)
    ang=rng.uniform(-.061,.067)
    for j in range(4+style):
        x=rng.uniform(-.097,.083)
        z=.153+ang*x+rng.uniform(-.013,.013)
        w=rng.uniform(.019,.076)
        h=rng.uniform(.0012,.0045)
        lift=rng.uniform(-.004,.006)+ang*w
        mat='Shoe rubber' if j in (0,2,5) else 'Bright score'
        # ZX section, set into the plane of the steel.
        contour=[(-1,0),(-.5,-1),(.3,-.64),(1,0),(.60,.55),(-.18,.74)]
        p.prism(mat,.01878-.000049*j,.01907,
                [(z+lift*u+h*v,x+w*u) for u,v in contour],axis=1)


def upright(p):
    p.box('Face',-STILE,STILE,0,.013,BOTTOM,UPPER)


def ramp(p):
    # All three top facets lie on the exact survey slope, even the flush
    # separator at its foot. Nothing intrudes into the keyset envelope.
    z=lambda y:BOTTOM+tan(base.RAMP)*y
    p.lengthwise('Face',[(BACK,DESK),(BACK,UNDER),(.013,UNDER),
                          (.013,BOTTOM),(0,BOTTOM),(-.007,z(-.007)),
                          (BACK+.006,z(BACK+.006)),(BACK+.0033,z(BACK+.0033))],
                 -STILE,STILE,groups={5:'Undercoat',7:'Dark trim',0:'Satin'})


def shelf(p):
    a=W-.0015
    p.box('Undercoat',-a,a,FRONT+.021,BACK,UNDER,DESK-.0065,.0017)
    # Ease the side joints only. Both other edges are butt joins against
    # metal and must meet the surveyed planes all the way to the seam.
    p.prism('Writing surface',FRONT+.021,BACK,[
            (DESK-.0065,-a),(DESK-.0016,-a),(DESK-.00044,-a+.0005),
            (DESK,-a+.0016),(DESK,a-.0016),(DESK-.00044,a-.0005),
            (DESK-.0016,a),(DESK-.0065,a)],axis=1)
    # A dark resilient bumper with a rolled metal shoulder laid over the core.
    # Stop the roll at each end in a short curved sleeve at the butt joint.
    lip=[(FRONT+.004,UNDER+.002),(FRONT+.006,UNDER+.0006),
         (FRONT+.008,UNDER),(FRONT+.021,UNDER),(FRONT+.021,DESK),(FRONT+.016,DESK)]
    for j in range(1,7):
        a1=j*pi/12
        lip.append((FRONT+.016-.0135*sin(a1),DESK-.0135*(1-cos(a1))))
    lip.extend([(FRONT+.0025,DESK-.024),(FRONT+.0038,DESK-.025),
                (FRONT+.0038,DESK-.029),(FRONT+.0025,DESK-.030),(FRONT+.0025,UNDER+.004)])
    p.lengthwise('Bumper',lip,-a,a,sleeve=.019,
                 groups={6:'Nose bead',7:'Nose bead',8:'Nose bead',9:'Nose bead',14:'Seal'})
    p.prism('Dark trim',-a+.011,a-.011,[(FRONT+.032,UNDER),(FRONT+.047,UNDER-.019),
             (BACK+.153,UNDER-.019),(BACK+.166,UNDER)],.002)
    p.box('Undercoat',-a+.025,a-.025,BACK-.025,.014,UNDER-.043,UNDER-.019,.0035)


def outlets(p,pair):
    """The dark inset ferrules along the shelf face visible in LOOK 29."""
    y=FRONT
    x=-.458
    z=UNDER+.017
    a=.048 if pair else .029
    p.box('Socket plate',x-a,x+a,y+.0015,y+.005,z-.015,z+.015,.001)
    for u in (-.018,.018) if pair else (0.,):
        p.eyelet('Steel',1,y+.0005,y+.0016,z,x+u,.014,12,(y,y+.0006,'Seal'))


def stile(p,end):
    """Interlocking angles behind the face. A thinner flange at the aisle
    leaves room for an extra pressed finishing skin."""
    edge=W-(.0104 if end else .0013)
    p.prism('Bottle',STILE,edge,[(.038,.111),(D-.005,.111),(D-.005,TOP-.021),
             (.0,TOP-.021),(-.013,UPPER),(-.020,BOTTOM),(BACK,DESK),(BACK,UNDER),
             (-.548,UNDER),(-.548,UNDER-.030),(-.531,UNDER-.047),
             (-.098,.465),(-.037,.417),(.038,.334)],.0023)
    p.box('Seal',STILE,STILE+.0025,-.003,.005,BOTTOM+.004,UPPER-.004,.0006)
    # Shadow break and extruded track at the mating seam.
    p.box('Dark trim',edge-.0045,edge-.001,-.0203,-.011,BOTTOM+.005,UPPER-.007,.0011)
    for z in (BOTTOM+.026,UPPER-.035):
        p.eyelet('Steel',1,-.0205,-.011,z,STILE+.0050,.0031,8)


def kick(p):
    a=W-.005
    p.box('Cold rolled',-a,a,.052,.144,.025,.111,.002)
    p.box('Seal',-a,a,.028,.045,.114,.195,.0025)
    p.box('Cold rolled',-a+.003,a-.003,.019,.029,.121,.19,.0034)
    for x in (-a+.034,a-.034):
        p.eyelet('Dark trim',1,.0173,.0194,.157,x,.009,10,(.016,.018,'Steel'))


def service_skin(p):
    """Pressed lip, rolled into a shallow flat field. The raised steel
    shoulder protects the enamel when moving a chair into the aisle."""
    prev=None
    for inset,depth in ((0,.0074),(0,.0053),(.002,.0034),(.006,.0013),
                        (.009,.0008),(.016,.0008),(.023,.0022)):
        corners=[(.085+inset,.113+inset),(D-.030-inset,.113+inset),
                 (D-.030-inset,TOP-.027-inset),(.085+inset,TOP-.027-inset)]
        ring=[p.bm.verts.new((W-depth,y,z)) for y,z in corners]
        if prev is None:
            p.face(ring[::-1],'Bottle')
        else:
            for k in range(4):
                p.face((prev[k-1],prev[k],ring[k],ring[k-1]),'Bottle')
        prev=ring
    p.face(ring,'Bottle')


def tape_end(p,length,angle):
    """Old tape adhering to the removable panel. No floating paper."""
    c,s=cos(radians(angle)),sin(radians(angle))
    def piece(tag,back,depth,points):
        p.prism(tag,W-back,W-depth,[(c*y-s*z,s*y+c*z) for y,z in points])
    h=length/2.
    piece('Torn gum',.00234,.00206,[(-.012,-h),(.012,-h+.003),(.012,h),(-.012,h-.004)])
    piece('Adhesive backing',.00210,.00194,[(-.011,-h*.23),(-.004,-h*.38),
          (.0003,-h*.28),(.011,-h*.68),(.011,h-.002),(-.011,h-.005)])


def end_return(p):
    # A folded front cheek around the hand grip, and a separate removable
    # panel in a shallow gasketed seat. Everything fits inside the bay.
    p.prism('Bottle',W-.0104,W-.0022,[(.046,.104),(.079,.104),(.079,TOP-.021),
             (-.058,TOP-.021),(-.058,UPPER+.012),(-.022,UPPER+.010),
             (-.022,BOTTOM),(BACK+.001,DESK-.002),(BACK+.001,UNDER-.002),
             (-.541,UNDER-.002),(-.541,UNDER-.029),(-.527,UNDER-.042),
             (-.094,.469),(-.031,.421),(.046,.338)],.0022)
    p.box('Seal',W-.0104,W-.007,.078,D-.021,.105,TOP-.021,.001)
    service_skin(p)
    # The small bright returns of the folded vertical lip and lower seam.
    p.box('Rolled alloy',W-.006,W-.0006,.063,.078,.113,TOP-.023,.0025)
    p.box('Dark trim',W-.009,W-.001,.058,D-.029,.104,.115,.0024)
    p.box('Bottle',W-.0104,W-.0025,D-.026,D-.002,.110,TOP-.021,.003)
    p.box('Dark trim',W-.0104,W-.0024,.065,D-.029,.085,.104,.0024)
    # Two flush quarter-turn fasteners in the end cheek.
    for z,angle in ((.257,-.14),(1.162,.37)):
        p.eyelet('Dark trim',0,W-.0025,W-.0016,.237,z,.0162,16,
                 (W-.0016,W-.00048,'Socket plate'))
        c,s=cos(angle),sin(angle)
        p.prism('Seal',W-.00050,W-.0004,
                [(.237+c*u-s*v,z+c*v+s*u) for u,v in
                 ((-.008,-.0017),(.008,-.0017),(.008,.0017),(-.008,.0017))])
    # A rolled strip over the exposed core of the writing board. No overhang.
    p.box('Nose bead',W-.0016,W-.0003,FRONT+.015,BACK-.002,UNDER+.001,DESK-.001,.0005)
    p.box('Dark trim',W-.009,W-.0019,FRONT+.031,BACK-.007,UNDER-.007,UNDER,.001)
    # Fold around the lower edge of the diagonal knee bracket. The reveal
    # between the steel web and its protective shoe stays inside the bay.
    p.prism('Dark trim',W-.017,W-.0015,
            [(-.550,.689),(-.527,.663),(-.091,.455),(-.029,.406),(.045,.324),
             (.057,.340),(-.017,.424),(-.080,.477),(-.517,.684),(-.542,.702)],.003)
    for y,z in ((-.451,.668),(-.023,.524)):
        p.eyelet('Dark trim',0,W-.0024,W-.0014,y,z,.012,12,
                 (W-.0014,W-.0004,'Satin'))


def grip(p):
    """One length of nickel plated rod bent over at both ends."""
    x=W-.0104
    z0,z1=.919,1.125
    r=.021
    y0=-.074
    for z in (z0,z1):
        p.box('Satin',x-.0094,x+.0094,-.031,-.009,z-.022,z+.022,.0035)
        p.eyelet('Dark trim',1,-.034,-.029,z,x,.0092,12)
        p.eyelet('Satin',1,-.038,-.033,z,x,.009,12)
    # Sweep a round rod with curved shoulders through the two sockets.
    samples=[(-.037,z0,-pi/2)]
    for j in range(6):
        a=(j/5-1)*pi/2
        samples.append((y0+r-r*cos(a),z0+r+r*sin(a),a))
    for j in range(6):
        a=j*pi/10
        samples.append((y0+r-r*cos(a),z1-r+r*sin(a),a))
    samples.append((-.037,z1,pi/2))
    rings=[]
    for y,z,a in samples:
        rings.append([p.bm.verts.new((x+.0092*cos(i*tau/ROD_SEGMENTS),y+.0092*cos(a)*sin(i*tau/ROD_SEGMENTS),
                                     z-.0092*sin(a)*sin(i*tau/ROD_SEGMENTS))) for i in range(ROD_SEGMENTS)])
    p.face(rings[0][::-1],'Satin')
    p.face(rings[-1],'Satin')
    for k,(u,v) in enumerate(zip(rings,rings[1:])):
        mat='Satin' if k in (0,1,2,10,11,12) else 'Nickel'
        for j in range(len(u)):
            p.face((u[j-1],u[j],v[j],v[j-1]),mat).smooth=True


def top(p,style):
    """A rolled cover with a drop-in removable louvre cassette. The frame
    carries binder loads. Even the high points of its fasteners clear TOP."""
    a=W-.0036
    cx,half,lo,hi,count,blades=GRILLES[style]
    x0,x1=cx-half,cx+half
    p.box('Undercoat',-a,a,.002,D,TOP-.021,TOP-.011,.0022)
    p.opening('Bottle',(-a,a,.026,D-.028),(x0,x1,lo,hi),TOP-.011,TOP,.0038)
    p.box('Vent',x0,x1,lo,hi,TOP-.0108,TOP-.009)
    # Return strip closes over two concealed hinges. The washers read as
    # small dark dimples against the rim even from high up in the gallery.
    for y in (.014,D-.014):
        p.box('Rolled alloy',-a,a,y-.0118,y+.0118,TOP-.011,TOP-.0024,.002)
        for x in (-a+.067,a-.067):
            p.eyelet('Seal',2,TOP-.0025,TOP-.0013,x,y,.011,12,
                     (TOP-.0014,TOP-.0001,'Satin'))
    # Clearances around the cassette are dark. A return of 16 gauge sheet
    # and a broad rolled edge break up the unvented area either side.
    p.opening('Grille frame',(x0+.005,x1-.005,lo+.005,hi-.005),
              (x0+.026,x1-.026,lo+.021,hi-.021),TOP-.009,TOP-.0003,.0025)
    retainers=(x0+.015,x1-.015)
    if style in (8,9):
        # The unvented end of the cassette lifts off over the filter.
        # A recessed pull and two captive fasteners lie below the load plane.
        if style==8:
            a,b=x1-.337,x1-.027
            x1=a+.017
        else:
            a,b=x0+.027,x0+.386
            x0=b-.017
        yc=(lo+hi)*.5
        xc=a+.079 if style==8 else b-.079
        p.opening('Duct flange',(a,b,lo+.022,hi-.022),
                  (a+.014,b-.014,lo+.036,hi-.036),TOP-.009,TOP-.00075,.0017)
        p.opening('Filter lid',(a+.017,b-.017,lo+.039,hi-.039),
                  (xc-.024,xc+.024,yc-.056,yc+.056),TOP-.0088,TOP-.00025,.0021)
        p.box('Joint',xc-.024,xc+.024,yc-.056,yc+.056,TOP-.009,TOP-.0079)
        p.box('Satin',xc-.006,xc+.006,yc-.059,yc+.059,TOP-.006,TOP-.00007,.0015)
        for x in (a+.040,b-.040):
            p.eyelet('Seal',2,TOP-.0004,TOP-.00013,x,yc,.011,10,
                     (TOP-.00017,TOP-.00004,'Satin'))
    dy=(hi-lo-.042)/blades
    finish='Vent screen' if style in (0,3,6,7) else 'Louvre paint'
    for i in range(blades):
        y=lo+.021+dy*i
        width=dy*(.59 if style in (1,4,6) else .70)
        p.prism(finish,x0+.024,x1-.024,
                [(y+.001,TOP-.005),(y+width,TOP-.0086),
                 (y+width,TOP-.0042),(y+width*.63,TOP-.0027),
                 (y+.002,TOP-.0027),(y+.001,TOP-.0035)])
    step=(x1-x0-.052)/count
    for i in range(1,count):
        x=x0+.026+step*i
        brace=i%DIVIDERS[style]==0
        h=(.015 if style==1 else .0115) if brace else (.0053 if style in (0,3) else .0034)
        p.prism('Grille frame' if brace else 'Bottle',lo+.020,hi-.020,
                [(TOP-.0029,x-h),(TOP-.0029,x+h),
                 (TOP-.0014,x+h),(TOP-.00019,x+h-.0013),
                 (TOP-.00019,x-h+.0013),(TOP-.0014,x-h)],axis=1)
    for x in retainers:
        p.eyelet('Dark trim',2,TOP-.0007,TOP-.00018,x,(lo+hi)/2,.009,10,
                 (TOP-.0004,TOP-.00008,'Steel'))


def lid_joint(p,k):
    """Two pressed strips on a spring steel splice. Mostly hidden in the
    joint, with a small tongue lying in the lower return at either end."""
    for i,y in enumerate((.014,D-.014)):
        h=.031 if k==0 or i else .047
        p.box('Tarnish' if k else 'Grille frame',-h,h,y-.0114,y+.0114,TOP-.00255,TOP-.00052,.0008,1)
        for x in (-.019,.019):
            p.eyelet('Seal',2,TOP-.0012,TOP-.00031,x,y,.007,10,(TOP-.00037,TOP-.00002,'Satin'))
    p.box('Joint',-.003,.003,.026,D-.028,TOP-.019,TOP-.005,.0014)


def brow(p,bow):
    # High enough to see the upper status strip across the raked gallery.
    a=W-.0015
    p.box('Bottle',-a,a,-.061,.002,TOP-.009,TOP,.0039,3)
    p.box('Bottle',-STILE,STILE,-.013,.013,UPPER,TOP-.009,.0022)
    # Series of radiused folds, charcoal rebate and a narrow strip of satin.
    p.lengthwise('Dark trim',[
        (-.074,TOP-.021),(-.072,TOP-.023),(-.070,TOP-.024),
        (-.053,TOP-.024),(-.053,TOP-.0028),(-.064,TOP-.0028),
        (-.067,TOP-.0032),(-.070,TOP-.0044),(-.0726,TOP-.0064),
        (-.074,TOP-.009),(-.074,TOP-.010),(-.0724,TOP-.011),
        (-.0724,TOP-.018),(-.074,TOP-.019)],-a,a,bow,
        groups={6:'Bottle',7:'Rolled alloy',8:'Rolled alloy',9:'Satin',12:'Seal'})
    # End clips and cheek closures at each butt joint.
    for x in (-a+.020,a-.020):
        p.box('Bottle',x-.019,x+.019,-.062,.002,TOP-.021,TOP-.009,.002)
        p.box('Satin',x-.015,x+.015,-.075,-.071,TOP-.020,TOP-.006,.0012)
        p.eyelet('Cold rolled',1,-.076,-.0749,TOP-.013,x,.0045,8)


def card_channel(p):
    # Short unlettered card holder, riveted over the brow. Below TOP.
    z=TOP-.013
    p.box('Satin',-.051,.051,-.077,-.067,z-.009,z+.009,.0017)
    p.box('Dark trim',-.041,.041,-.078,-.0765,z-.006,z+.006,.0005)
    p.box('Face',-.012,.040,-.0784,-.0779,z-.004,z+.004)
    for x in (-.045,.045):
        p.eyelet('Steel',1,-.078,-.0768,z,x,.0027,8)


def channel(p):
    p.box('Channel',-.586,.586,-.061,-.013,TOP-.016,TOP-.009,.002)
    # A slightly convex, frosted shield set back from the lip.
    p.prism('Lens',-.554,.554,[(-.058,TOP-.016),(-.058,TOP-.018),
        (-.053,TOP-.020),(-.035,TOP-.021),(-.020,TOP-.020),
        (-.016,TOP-.019),(-.016,TOP-.016)],.0006)
    for x in (-.562,.562):
        p.box('Undercoat',x-.009,x+.009,-.060,-.015,TOP-.024,TOP-.016,.0015)
        p.eyelet('Satin',2,TOP-.0247,TOP-.023,x,-.038,.005,8)
    for x in (-.278,.278):
        p.box('Satin',x-.003,x+.003,-.057,-.017,TOP-.0216,TOP-.017,.0007)


def lamp(b):
    energy,x,length=PRACTICALS[b.role]
    label=name('LAMP_'+b.role)
    light=bpy.data.lights.new(label,'AREA')
    light.shape='RECTANGLE'
    light.size=length
    light.size_y=.042
    light.energy=energy
    light.color=(1.,.439,.153)
    light.cycles.max_bounces=1
    source=bpy.data.objects.new(label,light)
    _coll.objects.link(source)
    source.location=base.local(b,x,-.070,UPPER-.009)
    aim=base.local(b,x,-.461,DESK)
    source.rotation_euler=(Vector(aim)-source.location).to_track_quat('-Z','Y').to_euler()


def plinth(p,n):
    edge=n*W-.024
    p.box('Dusted sill',-edge,edge,.078,D-.029,0,.105,.005)
    p.box('Cold rolled',-edge,edge,D-.032,D-.012,.014,.103,.0035)


def foot_rail(p,n):
    edge=n*W-.05
    p.box('Dark trim',-edge,edge,-.080,-.034,.096,.131,.009)
    p.box('Foot tread',-edge+.005,edge-.005,-.081,-.035,.121,.134,.005)
    for y in (-.068,-.055,-.042):
        p.box('Bumper',-edge+.011,edge-.011,y-.003,y+.003,.133,.1355,.0007,1)
    for k in range(n+1):
        x=(k-n/2)*base.BAY
        x=max(-edge+.017,min(x,edge-.017))
        p.box('Cold rolled',x-.015,x+.015,-.056,.078,.082,.108,.003)


def bank(b,n,idx):
    center=(n-1)*W
    instance(b,'Wiring_run',lambda p:plinth(p,n),n,x=center)
    instance(b,'Rest',lambda p:foot_rail(p,n),n,x=center)
    for k,side in enumerate((-1,1)):
        end=b if k==0 else base.BY_ID[b.id[:3]+str(n)]
        polished={'Bottle':'Worn corner' if idx*2+k in POLISHED else 'End enamel'}
        dulled={'Satin':'Tarnish'} if idx*2+k in DULL else None
        instance(end,'Cheek',end_return,overrides=polished).scale.x=side
        instance(end,'Grab',grip,overrides=dulled).scale.x=side
        for j,(where,y,z,length,ang) in enumerate(TAPE_ENDS):
            if where==idx*2+k:
                instance(end,'Gum',lambda p:tape_end(p,length,ang),j,y=y,z=z).scale.x=side


def station(i,b):
    enamel={}
    if i in REPAINT:
        enamel['Bottle']='Blue batch' if i%2 else 'Olive batch'
    if i in (9,11,41):
        enamel['Bottle']='Deep green' if i!=9 else 'Tin grey'
    if i in GHOSTS:
        enamel['Bottle']='Adhesive '+str(i)
    split,turn=b.role=='-',i in TURN_BUTTONS
    doors={'Access door':'Tin grey' if i in (18,34) else 'Deep green'} if i in REFITTED else {}
    instance(b,'Trunk',lambda p:cabinet(p,split,turn),(split,turn),overrides=doors)
    instance(b,'Upright',upright)
    instance(b,'Incline',ramp)
    scuffs={'Cold rolled':'Shoe scrape '+str(KICK_SCARS.index(i)%3)} if i in KICK_SCARS else {}
    instance(b,'Toe',kick,overrides=scuffs)
    if i in KICK_SCARS:
        k=KICK_SCARS.index(i)%3
        instance(b,'Heel',lambda p:heel_marks(p,k),k,x=TOE_CONTACT[k])
    if i in INTAKES:
        x,k=INTAKES[i]
        instance(b,'Intake',lambda p:intake(p,k),k,x=x,z=.328 if k==0 else .306)
    writing={}
    if b==base.CAP:
        writing['Writing surface']='CAPCOM laminate'
    elif b.role!='-':
        writing['Writing surface']='Cuff '+str((i+b.row)%len(CUFFS))
    if i in WORN_NOSE:
        writing['Nose bead']=writing['Bumper']='Smooth band '+str(i)
    if i in OLD_CUPS:
        writing['Writing surface']='Shift change'
    elif i in RESURFACED:
        writing['Writing surface']='Old sheet' if i in (3,21,36,39) else 'Cool sheet'
    ledge=instance(b,'Shelf',shelf,overrides=writing)
    if i in OLD_CUPS:
        x,y,r=OLD_CUPS[i]
        ledge[name('Cup')]=[x,y,DESK]
        ledge[name('Footprint')]=r
    if b.role not in ('-', 'CAPCOM'):
        pair=b.role in DOUBLE_JACKS
        instance(b,'Jacks',lambda p:outlets(p,pair),pair)
    last=len(base.BANKS[b.row][b.bank][1])
    for s in (-1,1):
        end=int(b.id[-1])==(1 if s<0 else last)
        instance(b,'Stile',lambda p:stile(p,end),end).scale.x=s
    rng=random.Random(SEED+i)
    style=rng.choice((0,0,1,1,2) if len(b.crt)==2 else (2,3) if b.crt else (4,5,6,7))
    style=LID_STYLES.get(i,style)
    if i in REFITTED:
        enamel['Bottle']='Filter lid'
        enamel['Louvre paint']='Duct flange'
    left,right=JOINS.get(i-1,0.),JOINS.get(i,0.)
    lid=instance(b,'Louvre',lambda p:top(p,style),style,overrides=enamel,x=(left+right)/2)
    lid.scale.x=1+(right-left)/base.BAY
    if i in BRIDGED:
        k=i%2
        instance(b,'Lid_bridge',lambda p:lid_joint(p,k),k,x=W+right)
    bow=(.006 if i%2 else -.007) if i in BOWED else 0.
    instance(b,'Hood',lambda p:brow(p,bow),bow)
    if i in CLIPS:
        instance(b,'Card_channel',card_channel,x=CLIPS[i])
    light={}
    if b.role in ACTIVE:
        light['Lens']='Late batch' if b.role in RELAMPED else 'Opal'
    instance(b,'Task_light',channel,overrides=light)
    if b.role in PRACTICALS:
        lamp(b)


def clip(p):
    """Bent 0.77 mm nickel wire just beyond the edge of the tray."""
    # centre line in mm, tail slightly sprung against the table
    pts=[(-6.5,4.58,.47),(6.8,4.44,.61)]
    def bend(cx,cy,r,a,z0,z1):
        for j in range(25):
            u=j/24
            pts.append((cx+r*cos(a-u*pi),cy+r*sin(a-u*pi),
                        z0+(z1-z0)*u*u*(3-2*u)))
    bend(11.,0,4.4,pi/2,.61,.45)
    bend(-11.,-.87,3.53,-pi/2,.45,.45)
    bend(6.,.11,2.60,pi/2,.45,.63)
    pts.extend([(-3.3,-2.48,.94),(-5.91,-2.38,1.12)])
    pts=[Vector((x,y,z-.07))*.001 for x,y,z in pts]
    loops=[]
    for i,q in enumerate(pts):
        tangent=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        right=tangent.cross(Vector((0,0,1))).normalized()
        up=tangent.cross(right)
        section=[(q,.000385)]
        if i==0:
            section=[(q-tangent*.00006,.000335)]+section
        elif i==len(pts)-1:
            section.append((q+tangent*.00006,.000335))
        for center,r in section:
            loops.append([p.bm.verts.new(center+r*(right*cos(tau*j/12)+up*sin(tau*j/12)))
                          for j in range(12)])
    p.face(loops[0][::-1],'Dull cut')
    p.face(loops[-1],'Dull cut')
    for prev,nxt in zip(loops,loops[1:]):
        for j in range(12):
            p.face((prev[j-1],prev[j],nxt[j],nxt[j-1]),'Clip wire').smooth=True


def desk_flake(p,k):
    """Curl of light ash. Folded over a darker unburnt core."""
    rng=random.Random(SEED+100+k)
    n=13
    rim=[]
    for j in range(n):
        a=tau*(j+rng.uniform(-.24,.23))/n
        u=rng.uniform(.68,1.12)*cos(a)
        v=rng.uniform(.29,.69)*sin(a)
        rim.append((u,v,.37*u*u+.07*rng.random()))
    rings=[]
    for scale,lift in ((.88,-.04),(1,.085),(.73,.25),(.34,.32)):
        line=[]
        for x,y,z in rim:
            h=lift+z*scale**2
            if lift<0 and abs(x)<.45:
                h=-.008
            line.append(p.bm.verts.new((x*scale*.001,y*scale*.001,h*.001)))
        rings.append(line)
    foot=p.bm.verts.new((0,0,-.00001))
    peak=p.bm.verts.new((0,0,.00032))
    for j in range(n):
        p.face((rings[0][j],rings[0][j-1],foot),'Cinder')
        p.face((rings[-1][j-1],rings[-1][j],peak),'Paper ash' if k else 'Cinder')
    for i,(a,b) in enumerate(zip(rings,rings[1:])):
        for j in range(n):
            color=('Paper ash' if k!=0 and rng.random()<.65 else 'Cinder') if i else 'Cinder'
            p.face((a[j-1],a[j],b[j],b[j-1]),color)


def desk_residue():
    # Local to the switch in mm. The jig and the tray, paper and key all
    # retain their own uninterrupted plane. Nothing enters their footprints.
    surface('Cinder','51473E',.78)
    surface('Paper ash','ADAC9F',.88)
    rubbed('Clip wire','515658','90988F',(.011,-.001,.0005),
           (.004,.008,.002),(.385,.69),(.297,.84))
    surface('Dull cut','786A52',.49,.53)
    def place(x,y,angle,label,maker,variant=''):
        dx,dy,_=base.cue(x*.001,y*.001)
        ob=instance(base.CAP,label,maker,variant,x=dx-base.CAP.x,y=dy-base.CAP.y,z=DESK)
        ob.rotation_euler.z=radians(angle)
        return ob
    place(-170.,108.,-39.,'Wire_clip',clip)
    # Four linked grain shapes beyond the ashtray. A few large chips
    # and two fainter drifts. The right one is up against the old graphite marks.
    rng=random.Random(SEED+201)
    sites=[(-141.8,94.1,1.16,3),(-144.7,92.4,.56,0),(-138.6,101.2,.74,1),
           (-26.,132.,1.14,1),(-24.,134.7,.71,0),(-21.8,133.6,.41,2),
           (-21.,89.4,.48,0),(-22.6,90.2,.33,1),(-26.8,76.6,.51,0)]
    for x,y,num in ((-140.,94.,12),(-24.,133.,12),(-25.,90.,9)):
        for _ in range(num):
            u,v=x+rng.gauss(0,3.8),y+rng.gauss(0,3.4)
            if u>=-12 or -132<u<-28:
                continue
            if any((u-X)**2+(v-Y)**2<(r+.58)**2 for X,Y,r,k in sites):
                continue
            sites.append((u,v,rng.uniform(.16,.53),rng.randrange(4)))
    for i,(u,v,r,k) in enumerate(sites):
        ob=place(u,v,rng.uniform(0,180),'Flake',lambda p:desk_flake(p,k),k)
        ob.name=name(base.CAP.id+'_Flake_%02d'%i)
        ob.scale=(r,r,r)
    # The lightest curl skitters in a brief draught as the operator leans
    # in. The underside remains in contact with the laminate throughout.
    ob=place(-26.,107.,23.,'Loose_curl',lambda p:desk_flake(p,2),2)
    ob.scale=(1.24,1.46,1.13)
    for f,x,y,rot in ((4,-26.,107.,23),(8,-25.78,106.93,20),
                      (13,-22.32,105.51,-21),(17,-20.92,105.84,-37),
                      (21,-20.72,105.82,-35),(25,-20.7,105.8,-35)):
        ob.location=base.cue(.001*x,.001*y)
        ob.rotation_euler.z=radians(rot)
        ob.keyframe_insert('location',frame=base.insert_frame(f))
        ob.keyframe_insert('rotation_euler',index=2,frame=base.insert_frame(f))
    ob.animation_data.action.name=name('Draught')
    for fc in ob.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.handle_left_type=key.handle_right_type='AUTO_CLAMPED'


def build():
    global _coll,_mats,_parts
    _coll=bpy.data.collections.new('RACKS')
    bpy.context.scene.collection.children.link(_coll)
    _mats,_parts={},{}
    materials()
    runs=0
    for i,b in enumerate(BAYS):
        if b.id.endswith('1'):
            n=len(base.BANKS[b.row][b.bank][1])
            bank(b,n,runs)
            runs+=1
        station(i,b)
    desk_residue()
