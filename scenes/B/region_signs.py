"""Gando, June 1973. Low airfield lights and two sleeves in the NE trades.

Field coordinates throughout. The lenses are luminous surfaces only. The wind
is sampled while building, then stored on the two pivots and in mesh keys.

The main assembly functions are edges(), thresholds(), covers(), vasis() and
windsocks(). Wear codes below refer to signed stations on base.LAMP_S. The
two windsocks use the order of base.SOCKS throughout, Sea then Inland.
For timing edits start with SHOT_PEAKS, for colour and brightness finishes().
The pressure field is a reconstruction. It is baked without a physics cache.
"""
from math import pi, tau, sin, cos, hypot, radians
from random import Random
import numpy as np
import bpy
from mathutils import Vector, Euler
import base
import shared
import craft

PREFIX = 'SIGNS_'
SEED = 376030
# Two profiles of the same lantern. The moving camera needs finer circular
# silhouettes just beyond both ends of the run. The distant bays share meshes.
LENS_STEPS = (9,18)
STEM_STEPS = (8,14)
POLY_LIMIT = 55000
RUN_END = sum(base.LENGTHS.values())
MOTION_START, MOTION_STOP = -3, RUN_END+5
TURNOUT_FLARE = 9.
SOCKET_SEGMENTS = 12
SLOPE_DEG = (2.75, 3.25)
SIDES = (-1, 1)
BOX_OFFSETS = (-2., 0., 2.)
LIDS = ((-1,1280),(1,1460),(-1,1760),(1,1940))
# Maintenance log. Signed stations distinguish the two edges, + is seaward.
OXIDE = {-200, 380, -680, 920, -1280, 1340, -1580, 1760, -2000, 2420, -2960}
NEW = {260, -1040, -1340, 1460, -1880, 2840}
LEAN = {-560:(2.,-2.5), 1400:(-2.2,-1.), -1700:(-3.,1.7), 2060:(1.8,2.)}
SAND = {-140, 500, 1100, 1280, -1400, -1640, 1820, -2360, 2780}
WEAK = {-800, 1520, -1760}
CHIPS = {-320, 860, -1280, -1520, 1940}
TOE_IN = {-1280:7.5, 1460:-5., -1820:6.}
# Sleeve construction
# The older seaward cloth has been turned back over the tapes and fly cord.
# Inland, two narrow pieces of undyed canvas flank a broad orange panel.
BAND_M = ((.56, .82, .83, .82, .62), (.735, .59, .98, .59, .755))
BANDS, STAYS, SECTORS, PANELS = len(BAND_M[0]), 6, 48, 14
GUST_PHASE = (2.35, 2.07)
RESPONSE = (1.12, .0)
TAIL_R, BRIDLE = (.214, .19), .58
KNOTS = ((1.07,1.39), (1.16,))
# Patch bounds in panel and gore indices. Shift a sector inland on number two.
REPAIRS = ((0,3,7,19,24),(2,5,10,2,8))
CLOTH_STEP = 1
SHOT_PEAKS = (base.beat_frame('S2',17), base.beat_frame('S4',57))


class Parts:
    """Batch stationary parts locally. Coordinates stay small on the long strip."""
    def __init__(self):
        self.verts, self.faces, self.tags, self.smooth = [], [], [], []

    def ring(self, points):
        i = len(self.verts)
        self.verts.extend(points)
        return list(range(i, len(self.verts)))

    def face(self, f, tag, smooth=False):
        self.faces.append(f)
        self.tags.append(tag)
        self.smooth.append(smooth)

    def bridge(self, a, b, tag, smooth=False):
        for i in range(len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]), tag, smooth)

    def turn(self, profile, n, xy=(0,0), start=0., smooth=True):
        """(z, radius, finish up to next row). Hard caps and rounded shoulders."""
        x,y = xy
        for j,(z,r,tag) in enumerate(profile):
            row = self.ring((x+r*cos(start+i*tau/n),y+r*sin(start+i*tau/n),z)
                            for i in range(n))
            if not j:
                self.face(row[::-1], tag)
            else:
                self.bridge(last,row,mat,smooth and z-prev_z > .0001)
            last, mat, prev_z = row,tag,z
        self.face(row, tag)

    def box(self, center, size, tag, bevel=0.):
        x,y,z = center
        a,b,h = (d*.5 for d in size)
        ring = ((-a,-b),(a,-b),(a,b),(-a,b))
        if bevel:
            d = min(bevel,a*.7,b*.7)
            ring = ((-a+d,-b),(a-d,-b),(a,-b+d),(a,b-d),
                    (a-d,b),(-a+d,b),(-a,b-d),(-a,-b+d))
        bottom = self.ring((x+u,y+v,z-h) for u,v in ring)
        top = self.ring((x+u,y+v,z+h) for u,v in ring)
        self.face(bottom[::-1],tag)
        self.bridge(bottom,top,tag)
        self.face(top,tag)

    def rod(self, p, q, r, tag, n=6):
        p,q = Vector(p),Vector(q)
        rot = (q-p).to_track_quat('Z','Y')
        offsets = [rot @ Vector((r*cos(tau*i/n),r*sin(tau*i/n),0)) for i in range(n)]
        a,b = (self.ring(u+d for d in offsets) for u in (p,q))
        self.face(a[::-1],tag)
        self.bridge(a,b,tag,n>4)
        self.face(b,tag)

    def mesh(self, name, mats):
        me = bpy.data.meshes.new(PREFIX+name)
        me.from_pydata(self.verts,[],self.faces)
        slots = list(dict.fromkeys(self.tags))
        for s in slots:
            me.materials.append(mats[s])
        me.polygons.foreach_set('material_index',[slots.index(s) for s in self.tags])
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        me.set_sharp_from_angle(angle=radians(49))
        return me


def sailcloth(m, faded, trans, open_weave=0.):
    """Undyed cloth passes more sunlight. Backlight and shadow through the two
    skins matter at FIN_POST. Use a sewn-in fade attribute, independent of pose.
    """
    nt = m.node_tree
    add,link = nt.nodes.new, nt.links.new
    p = craft.principled(m)
    p.inputs['Specular IOR Level'].default_value = .26
    p.inputs['Sheen Weight'].default_value = .08
    p.inputs['Sheen Roughness'].default_value = .68
    bleach = add('ShaderNodeAttribute')
    bleach.attribute_name = PREFIX+'SunFade'
    color = add('ShaderNodeMixRGB')
    color.inputs[1].default_value = m.diffuse_color
    color.inputs[2].default_value = shared._linear(faded)
    pattern = add('ShaderNodeAttribute')
    pattern.attribute_name = PREFIX+'Pattern'
    texture = add('ShaderNodeTexNoise')
    texture.inputs['Scale'].default_value=18.
    texture.inputs['Detail'].default_value=2.
    texture.inputs['Roughness'].default_value=.65
    link(pattern.outputs['Vector'],texture.inputs[0])
    wear = add('ShaderNodeMath')
    wear.operation = 'MULTIPLY_ADD'
    wear.inputs[1].default_value=.52
    wear.inputs[2].default_value=-.24
    link(texture.outputs['Fac'],wear.inputs[0])
    fade = add('ShaderNodeMath')
    fade.operation='ADD'
    fade.use_clamp=True
    link(bleach.outputs['Fac'],fade.inputs[0])
    link(wear.outputs[0],fade.inputs[1])
    link(fade.outputs[0],color.inputs[0])
    fibre=add('ShaderNodeBump')
    fibre.inputs['Strength'].default_value=.31
    fibre.inputs['Distance'].default_value=.0034
    link(texture.outputs['Fac'],fibre.inputs['Height'])
    link(fibre.outputs[0],p.inputs['Normal'])
    link(color.outputs[0],p.inputs['Base Color'])
    cloth = add('ShaderNodeBsdfTranslucent')
    link(color.outputs[0],cloth.inputs['Color'])
    link(fibre.outputs[0],cloth.inputs['Normal'])
    # A folded seam along each gore passes less light than the single cloth.
    # Its extra ply is most apparent when seen through the back of the tube.
    lap = add('ShaderNodeAttribute')
    lap.attribute_name = PREFIX+'Overlap'
    transmission = add('ShaderNodeMath')
    transmission.operation = 'MULTIPLY_ADD'
    transmission.inputs[1].default_value = -.81*trans
    transmission.inputs[2].default_value = trans
    link(lap.outputs['Fac'],transmission.inputs[0])
    scatter = add('ShaderNodeMixShader')
    link(transmission.outputs[0],scatter.inputs[0])
    link(p.outputs[0],scatter.inputs[1])
    link(cloth.outputs[0],scatter.inputs[2])
    # Thin-fabric shadow tint allows diffuse illumination across the bore.
    shadow = add('ShaderNodeBsdfTransparent')
    # A little unfiltered sun passes through the gaps in the weave. This
    # matters where a white panel is backlit through the opposite orange gore.
    tint = tuple(open_weave+(1-open_weave)*trans*1.32*k for k in m.diffuse_color[:3])
    ply = add('ShaderNodeMixRGB')
    ply.inputs[1].default_value = tint+(1.,)
    ply.inputs[2].default_value = tuple(.68*k*k for k in tint)+(1.,)
    link(lap.outputs['Fac'],ply.inputs[0])
    link(ply.outputs[0],shadow.inputs[0])
    mix = add('ShaderNodeMixShader')
    link(add('ShaderNodeLightPath').outputs['Is Shadow Ray'],mix.inputs[0])
    link(scatter.outputs[0],mix.inputs[1])
    link(shadow.outputs[0],mix.inputs[2])
    link(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])


def incoming_y(nt):
    incoming=nt.nodes.new('ShaderNodeNewGeometry').outputs['Incoming']
    local=nt.nodes.new('ShaderNodeVectorTransform')
    local.convert_from,local.convert_to='WORLD','OBJECT'
    local.vector_type='VECTOR'
    nt.links.new(incoming,local.inputs[0])
    split=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(local.outputs[0],split.inputs[0])
    return split.outputs['Y']


def end_prism(m, sign):
    # Approach sees green only, aeroplanes leaving the field see red only.
    nt=m.node_tree
    p=craft.principled(m)
    gain=nt.nodes.new('ShaderNodeMapRange')
    gain.interpolation_type='SMOOTHSTEP'
    gain.inputs[1].default_value=sign*.03
    gain.inputs[2].default_value=sign*.78
    nt.links.new(incoming_y(nt),gain.inputs[0])
    tint=nt.nodes.new('ShaderNodeMixRGB')
    tint.inputs[1].default_value=(0.,0.,0.,1.)
    tint.inputs[2].default_value=p.inputs['Emission Color'].default_value[:]
    nt.links.new(gain.outputs[0],tint.inputs[0])
    nt.links.new(tint.outputs[0],p.inputs['Emission Color'])


def focal_prism(m):
    """A pale core with a warmer fringe. The two small side lobes are much
    weaker than the preferred runway directions. All falloff lives in colour,
    leaving the rated strength on the Principled socket for the look pass.
    """
    nt = m.node_tree
    add,link = nt.nodes.new,nt.links.new
    p = craft.principled(m)
    info = add('ShaderNodeNewGeometry')
    def math(op,a,b):
        n = add('ShaderNodeMath')
        n.operation = op
        for i,v in enumerate((a,b)):
            if isinstance(v,(int,float)):
                n.inputs[i].default_value=v
            else:
                link(v,n.inputs[i])
        return n.outputs[0]

    # Directional gain in local coordinates, not tied to a particular view.
    along=math('ABSOLUTE',incoming_y(nt),0.)
    # In side view the housing and rib shoulders screen most of the source.
    # The pair of broad longitudinal lobes come up as the aircraft recedes.
    gain=math('ADD',.34,math('MULTIPLY',.66,math('POWER',along,3.05)))
    if m.name.endswith('Tired'):
        gain=math('MULTIPLY',gain,.85)

    # Round clear edges on the focusing band. Leave some amber at grazing
    # angles so the prismatic envelope still has volume.
    nr = add('ShaderNodeVectorMath')
    nr.operation = 'DOT_PRODUCT'
    link(info.outputs['Incoming'],nr.inputs[0])
    link(info.outputs['Normal'],nr.inputs[1])
    across = math('MAXIMUM',nr.outputs['Value'],0.)
    center = math('ADD',.19,math('MULTIPLY',.81,math('POWER',across,1.45)))
    obj = add('ShaderNodeObjectInfo')
    age = math('ADD',.68,math('MULTIPLY',.32,obj.outputs['Random']))
    # The incandescent image is brightest at the centre of the middle rib.
    # A lower-valued shoulder lets the even brighter oblique glass glints show.
    xyz = add('ShaderNodeSeparateXYZ')
    link(add('ShaderNodeTexCoord').outputs['Object'],xyz.inputs[0])
    dz = math('SUBTRACT',xyz.outputs['Z'],base.LAMP_H)
    band = add('ShaderNodeMapRange')
    link(math('ABSOLUTE',dz,0.),band.inputs[0])
    band.inputs[1].default_value = .005
    band.inputs[2].default_value = .023
    band.inputs[3].default_value = 1.
    band.inputs[4].default_value = .32
    factor = math('MULTIPLY',center,math('MULTIPLY',age,gain))
    factor = math('MULTIPLY',factor,band.outputs[0])
    spectrum = add('ShaderNodeMixRGB')
    spectrum.inputs[1].default_value = shared._linear('#442412')
    spectrum.inputs[2].default_value = p.inputs['Emission Color'].default_value[:]
    link(factor,spectrum.inputs[0])
    link(spectrum.outputs[0],p.inputs['Emission Color'])


def slope_prism(m,high):
    """Each VASIS projector is red below its cutoff and white above."""
    nt=m.node_tree
    add,link=nt.nodes.new,nt.links.new
    p=craft.principled(m)
    colour=add('ShaderNodeMixRGB')
    colour.inputs[1].default_value=(.35,.008,.004,1.)
    colour.inputs[2].default_value=shared._linear('#FFE4AD')
    direction=add('ShaderNodeSeparateXYZ')
    link(add('ShaderNodeNewGeometry').outputs['Incoming'],direction.inputs[0])
    slope=add('ShaderNodeMapRange')
    slope.interpolation_type='SMOOTHSTEP'
    elev=SLOPE_DEG[high]
    slope.inputs[1].default_value=sin(radians(elev-.055))
    slope.inputs[2].default_value=sin(radians(elev+.055))
    link(direction.outputs['Z'],slope.inputs[0])
    link(slope.outputs[0],colour.inputs[0])
    link(colour.outputs[0],p.inputs['Emission Color'])


def pitting(m, tint, amount, scale, height):
    """Wind abrasion and rough fracture. Use local coordinates on moving land."""
    nt=m.node_tree
    add,link=nt.nodes.new,nt.links.new
    p=craft.principled(m)
    tex=add('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value=scale
    tex.inputs['Detail'].default_value=3.
    tex.inputs['Roughness'].default_value=.64
    link(add('ShaderNodeTexCoord').outputs['Object'],tex.inputs['Vector'])
    ramp=add('ShaderNodeMapRange')
    ramp.inputs[1].default_value=.545
    ramp.inputs[2].default_value=.727
    ramp.inputs[4].default_value=amount
    link(tex.outputs[0],ramp.inputs[0])
    colour=add('ShaderNodeMixRGB')
    link(ramp.outputs[0],colour.inputs[0])
    colour.inputs[2].default_value=shared._linear(tint)
    link(p.inputs['Base Color'].links[0].from_socket,colour.inputs[1])
    link(colour.outputs[0],p.inputs['Base Color'])
    bump=add('ShaderNodeBump')
    bump.inputs['Distance'].default_value=height
    bump.inputs['Strength'].default_value=.38
    link(tex.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    return tex


def stained_heel(material, grain):
    # Sand and old oil settle above the breakaway joint. The upper bowl
    # stays yellow and sees more of the sun.
    nt = material.node_tree
    add,link = nt.nodes.new,nt.links.new
    xyz = add('ShaderNodeSeparateXYZ')
    link(grain.inputs['Vector'].links[0].from_socket,xyz.inputs[0])
    height = add('ShaderNodeMath')
    height.operation = 'MULTIPLY_ADD'
    link(grain.outputs['Fac'],height.inputs[0])
    height.inputs[1].default_value = .043
    link(xyz.outputs['Z'],height.inputs[2])
    band = add('ShaderNodeMapRange')
    band.interpolation_type='SMOOTHSTEP'
    link(height.outputs[0],band.inputs[0])
    band.inputs[1].default_value = .138
    band.inputs[2].default_value = .217
    paint = craft.principled(material).inputs['Base Color']
    soil = add('ShaderNodeMixRGB')
    soil.inputs[1].default_value = shared._linear('#4D392A')
    link(paint.links[0].from_socket,soil.inputs[2])
    link(band.outputs[0],soil.inputs[0])
    link(soil.outputs[0],paint)


def finishes():
    mats = {}
    def paint(key, color, rough=.55, metal=.0, variation=0):
        m = bpy.data.materials.new(PREFIX+key)
        mats[key] = m
        m.use_nodes = True
        m.diffuse_color = shared._linear(color)
        p = craft.principled(m)
        p.inputs['Base Color'].default_value = m.diffuse_color
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal
        if variation:
            craft.vary(m, hue=.009, value=variation, rough=.13, scale=12., seed=2.)
        return m
    def glass(key, tint, level, color):
        m = paint(key,color,.185,.23)
        m.name = PREFIX+'EMIT_'+key
        p = craft.principled(m)
        p.inputs['Coat Weight'].default_value = .36
        p.inputs['Coat Roughness'].default_value = .12
        p.inputs['Emission Color'].default_value = shared._linear(tint)
        p.inputs['Emission Strength'].default_value = level
        m.cycles.emission_sampling = 'NONE'
    paint('WeatheredCement','#AB9A84',.85,0,.24)
    paint('BuriedEdge','#776455',.94,0,.17)
    paint('Fracture','#837465',.90)
    paint('Breakaway','#DA9E19',.54,.12,.20)
    paint('Ochre','#BC8524',.58,.08,.16)
    paint('Oxide','#71472B',.70,.22,.36)
    paint('Collar','#665B4D',.48,.52,.18)
    paint('Zinc','#A6A6A1',.39,.64,.14)
    paint('Nut','#817867',.31,.8)
    paint('Packing','#353032',.68)
    paint('Cast','#7B7366',.61,.43)
    paint('PalePaint','#D0C7AF',.54,.09,.12)
    # Salt and windblown grit frost the exposed outer ribs. A few newer
    # caps still carry a sharper reflection of the sun above the filament.
    paint('Prism','#545D56',.345,.015,.16)
    paint('NewPrism','#95A9A6',.235,.03,.10)
    paint('Dust','#A08261',.56,.14,.18)
    paint('SaltBloom','#6E685A',.54,0.,.23)
    craft.principled(mats['SaltBloom']).inputs['Specular IOR Level'].default_value=.24
    paint('Bitumen','#453F3B',.76)
    glass('Filament','#FFD199',3.25,'#8E806D')
    glass('Replacement','#FFE2B6',3.8,'#A9A79A')
    glass('Tired','#FFB565',1.65,'#826346')
    glass('Inset','#FFCF96',1.95,'#806954')
    for name in ('Filament','Replacement','Tired'):
        focal_prism(mats[name])
    for high,key in enumerate(('NearBar','FarBar')):
        glass(key,'#FFDFAD',1.95,'#702D22')
        slope_prism(mats[key],high)
    pitting(mats['WeatheredCement'],'#665747',.57,86.,.006)
    pitting(mats['Oxide'],'#B86839',.88,63.,.002)
    stained_heel(mats['Breakaway'],pitting(mats['Breakaway'],'#684733',.26,54.,.001))
    stained_heel(mats['Ochre'],pitting(mats['Ochre'],'#774526',.37,50.,.0016))

    glass('Threshold','#40EA9E',1.85,'#225645')
    glass('Stop','#FA3028',.78,'#511F1D')
    end_prism(mats['Threshold'],-1.)
    end_prism(mats['Stop'],1.)
    paint('Mast','#6B6D68',.54,.28,.14)
    paint('OldPaint','#252427',.82,.11,.22)
    pitting(mats['Mast'],'#AA8D69',.15,16.,.0009)
    paint('Primer','#9C4933',.64,.06,.17)
    paint('Oil','#443931',.27,.53)
    paint('Tape','#BFA477',.72,.0)
    paint('Hemp','#9A8059',.88)
    paint('Scar','#745437',.84)
    sailcloth(paint('Orange','#C8340D',.73),'#EE651F',.31,.04)
    # Inland sleeve is the less weathered one. The seaward canvas has
    # had salt and direct sun on it for longer.
    sailcloth(paint('RedOrange','#DA2909',.79),'#F15411',.22)
    sailcloth(paint('Ivory','#EFEDE2',.78),'#F3F2E9',.21)
    sailcloth(paint('Bleached','#ECEBE3',.76),'#F2F2ED',.71,.13)
    sailcloth(paint('Gore','#AF3B20',.74),'#DA6935',.17)
    sailcloth(paint('Hem','#AE421F',.82),'#DF8950',.13)
    sailcloth(paint('Lap','#B48362',.77),'#D7A77F',.16)
    return mats


class Field:
    def __init__(self):
        self.collection = bpy.data.collections.new('SIGNS')
        bpy.context.scene.collection.children.link(self.collection)
        self.mats = finishes()
        self.library = {}

    def place(self, name, geometry, pos, parent=None):
        if isinstance(geometry,Parts):
            geometry = geometry.mesh(name, self.mats)
        ob = bpy.data.objects.new(PREFIX+name, geometry)
        self.collection.objects.link(ob)
        ob.parent = parent if parent is not None else base.field()
        ob.location = pos
        return ob

    def reuse(self, key, maker, name, pos):
        if key not in self.library:
            self.library[key] = maker().mesh(name,self.mats)
        return self.place(name,self.library[key],pos)


def crossing(signed):
    """Distance to the link on port, including the turnout flare at the edge."""
    if signed > 0:
        return False
    for s0,s1 in base.LINKS:
        slope = (s1-s0)/(base.TAXI_T+base.EDGE)
        delta = -signed-s0+slope*(base.LAMP_T-base.EDGE)
        if abs(delta)/hypot(1,slope) < .5*base.LINK_W+TURNOUT_FLARE:
            return True
    return False


def socket(p, chip, flush):
    z = base.SHOULDER_Z
    top = base.TAXI_Z+.001 if flush else z+.033
    start = len(p.verts)
    tag_start = len(p.tags)
    p.turn([(z-.100,.25,'BuriedEdge'),(top-.012,.25,'WeatheredCement'),
            (top,.235,'WeatheredCement')],SOCKET_SEGMENTS)
    if chip:
        # Bite taken out of the bevel, keeping the annular seat planar.
        for i,factor in ((3,.80),(4,.86)):
            k = start + 2*SOCKET_SEGMENTS + i
            x,y,h = p.verts[k]
            p.verts[k] = (x*factor,y*factor,h)
            p.tags[tag_start+1+SOCKET_SEGMENTS+i] = 'Fracture'
    if flush:
        p.turn([(top-.004,.208,'Cast'),(top+.002,.196,'Collar')],12)
    else:
        # Dark weather seal squeezes out under the clamping flange.
        p.turn([(top-.006,.181,'Bitumen'),(top+.009,.151,'Cast'),
                (top+.019,.126,'Collar')],10)
    for d in (-1,1):
        p.turn([(top+.001,.015,'Nut'),(top+(.006 if flush else .036),.014,'Nut')],
               6,(d*(.178 if flush else .105),0))


def inset(p, green, red, z):
    """Buried can. Local -Y approach. Only the shallow crown (11 mm) and
    ramped prismatic steps break the paving plane at z.
    """
    p.turn([(z-.075,.158,'Cast'),(z+.0032,.158,'Nut'),
            (z+.004,.139,'Cast')],16)
    for sign,g in ((-1,green),(1,red)):
        for i in range(3):
            y = sign*(.058+.011*i)
            p.box((0,y,z+.0069-.00085*i),(.107-.009*i,.011,.0062-.0017*i),g)
        for x in (-.063,.063):
            p.box((x,y*.7,z+.0066),(.025,.100,.006),'Nut',.01)
    p.box((0,0,z+.007),(.123,.096,.008),'Cast',.018)
    for i in range(6):
        a = i*pi/3
        p.turn([(z+.0035,.009,'Packing'),(z+.005,.009,'Nut')],6,
               (.117*cos(a),.117*sin(a)))


def edge_unit(signed,near):
    p = Parts()
    flush = crossing(signed)
    socket(p,signed in CHIPS, flush)
    lamp = 'Replacement' if signed in NEW else 'Tired' if signed in WEAK else 'Filament'
    if flush:
        inset(p,'Inset','Inset',base.TAXI_Z)
        return p
    enamel = 'Ochre' if signed in OXIDE else 'Breakaway'
    foot = 'Oxide' if signed in OXIDE else 'Collar'
    # Frangible union at grade, separate neck, shallow spun bowl and gasket.
    z = base.LAMP_H
    joint=.053 if signed in NEW else .064
    p.turn([(.025,.089,foot),(.062,.087,foot),(.068,.049,enamel),
            (.088,joint-.004,foot),(.098,joint,enamel),(z-.20,joint-.001,'Nut'),
            (z-.176,.068,enamel),(z-.140,.108,enamel),(z-.094,.114,'Collar'),
            (z-.076,.114,'Zinc'),(z-.071,.103,'Packing'),(z-.057,.099,'Packing')],STEM_STEPS[near])
    # Pressed glass. Short Fresnel steps, warm bright band at the optical centre.
    prism = 'NewPrism' if signed in NEW else 'Prism'
    dust = 'Dust' if signed in SAND else prism
    crown = prism if signed in NEW else 'SaltBloom'
    profile = [(z-.062,.083,dust),(z-.052,.093,dust),(z-.047,.083,dust),
               (z-.031,.091,dust),(z-.022,.081,lamp),(z-.014,.089,lamp),
               (z+.014,.086,lamp),(z+.022,.079,prism),(z+.032,.085,prism),
               (z+.048,.076,prism),(z+.054,.081,crown),(z+.067,.068,crown),
               (z+.078,.050,crown),(z+.082,.027,crown)]
    if near:
        profile.insert(6,(z-.002,.091,lamp))
        profile.insert(-1,(z+.081,.038,crown))
    p.turn(profile,LENS_STEPS[near])
    # Retaining springs and two brass catches on the rolled shoulder.
    for sign in SIDES:
        if near:
            p.rod((sign*.111,0,z-.102),(sign*.118,0,z-.073),.007,'Nut',5)
            p.rod((sign*.118,0,z-.073),(sign*.090,0,z-.044),.007,'Nut',5)
            p.rod((sign*.118,0,z-.073),(sign*.124,0,z-.073),.009,'Zinc',6)
        else:
            p.rod((sign*.100,0,z-.091),(sign*.090,0,z-.044),.008,'Nut',4)
        p.rod((sign*.09,-.016,z-.044),(sign*.09,.016,z-.044),.008,'Zinc',4)
    if signed in LEAN:
        ax,ay = (radians(v) for v in LEAN[signed])
        skew = Euler((ax,ay,0.)).to_matrix()
        pivot = Vector((0.,0.,.068))
        for i,point in enumerate(p.verts):
            if point[2]>.068:
                p.verts[i] = pivot + skew @ (Vector(point)-pivot)
    return p


def edges(site):
    rng = Random(SEED)
    for side in SIDES:
        for s in base.LAMP_S:
            i = side*s
            near = base.station(1)-30. < s < base.station(RUN_END)+75.
            key = ('unit',near,crossing(i),i in OXIDE,i in NEW,LEAN.get(i),i in SAND,i in WEAK,i in CHIPS)
            ob = site.reuse(key, lambda:edge_unit(i,near), 'Edge.%+05d'%i,
                            (side*base.LAMP_T,s,base.GRADE))
            ob.rotation_euler.z = radians(TOE_IN.get(i,0.)+rng.uniform(-1.3,1.3))
            ob.scale.x = ob.scale.y = rng.uniform(.979,1.018)


def thresholds(site):
    def group():
        p = Parts()
        inset(p,'Threshold','Stop',base.GRADE)
        # Datum is the approach lip. Recess the can into the asphalt so
        # neither housing extends past the field boundary.
        p.verts=[(x,y+.159,z) for x,y,z in p.verts]
        return p
    for t,s in base.END_LAMPS:
        reverse = s>base.RUNWAY_L/2
        ob = site.reuse('end',group,'End.%04d.%+03d'%(s,t),(t,s,0))
        ob.rotation_euler.z = pi if reverse else 0


def covers(site):
    for side,s in LIDS:
        p = Parts()
        z = base.SHOULDER_Z
        p.box((0,0,z-.048),(.53,.43,.105),'WeatheredCement',.026)
        p.box((0,0,z+.006),(.458,.364,.011),'Bitumen',.012)
        p.box((0,0,z+.010),(.43,.34,.006),'Cast',.02)
        for k in (-1,1):
            p.box((k*.161,0,z+.014),(.027,.09,.003),'Packing',.007)
            p.box((k*.161,0,z+.016),(.011,.09,.004),'Nut')
        ob = site.place('CablePit.%+05d'%(side*s),p,(side*(base.LAMP_T+.78),s+.31,0))
        ob.rotation_euler.z = radians(2.8*cos(s))


def vasis(site):
    def housing(high):
        p = Parts()
        p.box((0,0,-.048),(1.6,.67,.145),'WeatheredCement',.032)
        for a in (-1,1):
            for b in (-1,1):
                x,y = a*.533,b*.154
                p.turn([(.02,.065,'Collar'),(.063,.039,'Zinc'),(.27,.031,'Nut')],6,(x,y))
        p.box((0,0,.447),(1.46,.508,.386),'PalePaint',.023)
        p.box((0,-.05,.663),(1.5,.66,.05),'PalePaint',.027)
        p.box((0,-.26,.455),(1.37,.025,.294),'Packing')
        for k in (-1,0,1):
            x = k*.42
            p.box((x,-.276,.478),(.342,.018,.079),'FarBar' if high else 'NearBar',.009)
            p.box((x,-.303,.412),(.378,.105,.018),'Collar')
            p.box((x,-.301,.54),(.378,.104,.012),'Packing')
            for side in SIDES:
                p.box((x+.184*side,-.297,.476),(.014,.075,.142),'Collar')
        return p
    for t,s in base.VASIS:
        for j,dx in enumerate(BOX_OFFSETS):
            high = abs(s-base.RUNWAY_L*.5)<1200
            ob = site.reuse(('vasis',high),lambda:housing(high),'VASIS.%04d.%d'%(s,j+1),(t+dx,s,0))
            ob.rotation_euler.z = pi if t>0 else 0


def mast_hinge(p, height):
    """A pair of channels, one high pivot and a low pin to secure the inland
    staff upright. Pull the low pin to lower it for work on the swivel.
    """
    top = .64*height
    for sign in SIDES:
        y = .187*sign
        p.box((0,y,(top+.269)/2),(.194,.019,top-.085),'OldPaint',.007)
        for x in (-.090,.090):
            p.box((x,y-.029*sign,(top+.261)/2),(.015,.076,top-.079),'OldPaint')
            p.rod((x*1.24,y,.173),(x,y,.402),.016,'Oxide',4)
        for z in (.334,top):
            p.rod((0,sign*.19,z),(0,sign*.206,z),.052,'Collar',10)
            p.rod((0,sign*.204,z),(0,sign*.227,z),.033,'Nut')
    for z in (.334,top):
        p.rod((0,-.234,z),(0,.23,z),.022,'Zinc',8)
    p.rod((0,-.222,.303),(.007,-.222,.373),.007,'Oxide',4)


def mast(site,name,anchor,side):
    t,s,h = anchor
    p = Parts()
    z0 = base.SHOULDER_Z
    p.box((0,0,z0+.009),(.92,.88,.26),'WeatheredCement',.054)
    p.box((0,0,.138),(.59,.57,.035),'Collar',.054)
    p.box((0,0,.16),(.525,.52,.038),'Cast',.032)
    for x in (-.18,.18):
        for y in (-.18,.18):
            p.turn([(.179,.044,'Oxide'),(.185,.033,'Nut'),(.217,.033,'Nut'),
                    (.221,.018,'Zinc'),(.238,.017,'Zinc')],6,(x,y))
    if side:
        mast_hinge(p,h)
    else:
        for i in range(4):
            a=i*pi*.5
            p.rod((.194*cos(a),.194*sin(a),.169),(.077*cos(a),.077*sin(a),.411),.035,'Collar',4)
    # Sleeved steel sections, foot grime and a dull red lead primer repair.
    enamel='OldPaint' if side else 'Mast'
    gauge=.016 if side else 0.
    post_start = len(p.tags)
    p.turn([(.169,.125,'Collar'),(.228,.122,'Oxide'),(.271,.117,'Collar'),
            (.464,.112,'Primer'),(.538,.109,enamel),(h*.41,.092,'Collar'),
            (h*.41+.015,.11,'Zinc'),(h*.41+.12,.107,'Mast'),
            (h*.41+.141,.091+gauge,enamel),(.75*h,.081+gauge,'Cast'),(.75*h+.068,.088+gauge,'Primer'),
            (.75*h+.136,.079+gauge,enamel),(h-.708,.074+gauge,'Primer'),
            (h-.463,.072+gauge,'Collar'),(h-.405,.085+gauge,'Zinc'),
            (h-.217,.076,'Collar'),(h-.153,.066,'Oil'),(h-.113,.092,'Oil'),
            (h-.078,.092,'Oil')],16)
    if side:
        # Old bituminous paint carried over the raised section joints.
        for k in range(post_start,len(p.tags)):
            if p.tags[k] in ('Zinc','Mast','Cast','Collar'):
                p.tags[k]='OldPaint'
    # Stained arcs where the halyard has been wound round the post.
    for k,z in enumerate(KNOTS[side]):
        radius = .109-(z-.538)*.017/(h*.41-.538)+.001
        for j in range(2):
            points=[]
            for i in range(11):
                a = -1.41+.18*k+.27*i
                r = radius+.0018
                height = z+.021*sin(a+.69*k)+.006*sin(3*a+k)+(.023+.01*cos(6*a))*j
                points.append((r*cos(a),r*sin(a),height))
            new=p.ring(points)
            if j:
                for i in range(10):
                    p.face((row[i],row[i+1],new[i+1],new[i]),'Scar',True)
            row = new
    cleat(p,h)
    site.place(name+'.Post',p,(t,s,0))
    halyard(site,name,anchor,side)


def cleat(p,h):
    p.box((.122,0,1.32),(.071,.074,.221),'Cast',.009)
    p.box((.159,0,1.32),(.081,.044,.042),'Nut')
    p.rod((.196,-.137,1.28),(.196,.137,1.36),.014,'Zinc')
    p.rod((.035,0,h-.313),(.218,0,h-.313),.025,'Nut')
    p.rod((.18,0,h-.313),(.212,0,h-.313),.061,'Zinc',10)
    for x in (.176,.216):
        p.box((x,0,h-.319),(.009,.131,.109),'Cast',.017)
    # Two figure-eights and a short tucked end at the cleat.
    def tie(a):
        return (.196+.025*sin(2*a),.099*cos(a),1.32+.032*cos(a)+.024*sin(a))
    prev = tie(0)
    for i in range(1,25):
        q = tie(i*tau/24.)
        p.rod(prev,q,.011,'Hemp',4)
        prev = q
    p.rod((.196,.095,1.353),(.204,.062,1.206),.011,'Hemp',5)
    p.rod((.204,.062,1.206),(.185,.006,1.162),.011,'Scar',5)


def halyard(site,name,anchor,side):
    """The returning leg has a little more slack. Both ends stay attached."""
    t,s,h = anchor
    p = Parts()
    for sign in SIDES:
        for i in range(21):
            u = i/20.
            bow = 4*u*(1-u)
            dx = .196-.015*bow
            dy = sign*(.094-.039*u)-(.136+.042*sign)*bow
            dz = 1.32+sign*.031+u*(h-.313-1.32-sign*.031)
            row = p.ring((dx+.008*cos(j*pi/2),dy+.008*sin(j*pi/2),dz) for j in range(4))
            if i:
                p.bridge(last,row,'Hemp',True)
            last = row
    line = site.place(name+'.Fall',p,(t,s,0))
    line.shape_key_add(name='Anchored')
    keys=line.data.shape_keys
    keys.name=PREFIX+name+'.Halyard'
    for k in (0,1):
        key = line.shape_key_add(name=('Belly','Harmonic')[k],from_mix=False)
        key.slider_min = -1.
        for i,pt in enumerate(key.data):
            u = (i//4%21)/20.
            more = 1. if i<84 else .63
            w = sin((k+1)*pi*u)*more
            pt.co.x += (-.012 if not k else .019)*w
            pt.co.y -= (.056 if not k else .018)*w
        for b in range(MOTION_START,MOTION_STOP+1,2):
            q = b-SHOT_PEAKS[side]-RESPONSE[side]
            key.value = (.73*pressure(q-7,side)+.22*sin(.41*q+side) if not k
                         else .7*cos(.61*q+side)+.21*sin(.78*q))
            key.keyframe_insert('value',frame=b)
    base.master(keys)


def ring_y(p,y,R,r,mat,n=32):
    # Round section in the XZ plane. Winding points out.
    for j in range(7):
        b=tau*j/6
        row=p.ring(((R+r*cos(b))*cos(tau*i/n),y-r*sin(b),
                    (R+r*cos(b))*sin(tau*i/n)) for i in range(n))
        if j:
            p.bridge(last,row,mat,True)
        last=row


def tape(p,i):
    """Flattened cotton bridle, bunching at the throat of the swivel."""
    a=tau*i/STAYS
    radial=Vector((cos(a),0,sin(a)))
    across=Vector((-sin(a),0,cos(a)))
    front=Vector((0,-.175,0))+.114*radial
    back=Vector((0,-BRIDLE,0))+(.5*base.SOCK_D-.012)*radial
    n=(back-front).cross(across).normalized()
    for j,u in enumerate((0,.06,.16,.38,.58,.79,.89,.96,1.)):
        bow = 4*u*(1-u)
        wide = .016+.009*u
        mid = front.lerp(back,u)+Vector((-.003,-.005,-.009))*bow
        half = .003 if u>.1 and u<.94 else .005
        row=p.ring(mid+across*(k*wide)+n*(d*half+k*.004*bow*sin(a+u*2))
                   for k,d in ((-1,-1),(1,-1),(1,1),(-1,1)))
        if j:
            p.bridge(last,row,'Tape' if 1<j<8 else 'Scar')
        else:
            p.face(row[::-1],'Scar')
        last=row
    p.face(row,'Scar')


def tab(p,i):
    # Webbing is returned around the hoop, its double thickness dark in
    # transmitted light. Bend a short strap around the metal, then tuck it in.
    a=tau*i/STAYS
    radial=Vector((cos(a),0,sin(a)))
    tangent=Vector((-sin(a),0,cos(a)))
    center=Vector((0,-BRIDLE,0))+radial*(.5*base.SOCK_D-.011)
    for j in range(8):
        turn=pi*(1.1-j/6)
        normal=cos(turn)*radial+Vector((0,sin(turn),0))
        row=p.ring(center+.015*normal+x*.029*tangent+y*.002*normal
                   for x,y in ((-1,-1),(-1,1),(1,1),(1,-1)))
        if j:
            p.bridge(last,row,'Tape')
        else:
            p.face(row[::-1],'Scar')
        last=row
    p.face(row,'Scar')


def bridle(site,name,anchor):
    p=Parts()
    p.turn([(-.085,.082,'Oil'),(-.055,.089,'Cast'),(.034,.089,'Zinc'),
            (.055,.063,'Zinc'),(.084,.063,'Nut'),(.093,.042,'Zinc')],12)
    # Rotating bearing, pin and bail. The six webbing legs land on the bail.
    for sign in SIDES:
        p.rod((sign*.064,0,-.012),(sign*.116,-.177,0),.021,'Zinc')
    p.rod((-.12,0,-.012),(.12,0,-.012),.026,'Oil')
    ring_y(p,-.175,.114,.015,'Collar',24)
    for i in range(STAYS):
        tape(p,i)
        tab(p,i)
    ring_y(p,-BRIDLE,.5*base.SOCK_D-.011,.014,'Zinc',SECTORS)
    return site.place(name+'.Yoke',p,anchor)


def pulse(q, centre, half):
    return np.exp(-((q-centre)/half)**2)


def pressure(q, side):
    """Broad eddies plus one leading gust, evaluated in advected time."""
    s = 3.36*side
    broad = .19+.12*np.sin(.23*q+s)+.08*np.sin(.11*q-1.6+s)
    return broad+(1-broad)*pulse(q,-5.5,8.0)


def yaw(q, side):
    """Slow response of the swivel. Wind direction is true, field Y is 021."""
    s = side*2.4
    wander = 2.12*np.sin(.129*q+s+.61)+1.18*np.cos(.211*q+1.8*s)+.59*np.cos(.39*q+s)
    strike = 3.75*pulse(q,-4.,6.3) if not side else -1.4*pulse(q,-2.,6.2)
    return np.deg2rad(base.HEADING+180-base.WIND_TO+wander+strike)


def cloth_grid(side):
    """Fractional length, angle and panel index fraction, dense near seams."""
    cuts = [0.]
    for k in range(BANDS):
        # A folded strip at either end of every band forms the lap seam.
        cuts.extend((k+t)/BANDS for t in (.025, *np.linspace(.057,.949,PANELS-3), .979,1.))
    arc = np.array(cuts)[:,None]
    lengths = np.cumsum((0.,*BAND_M[side]))/sum(BAND_M[side])
    return np.interp(arc,np.linspace(0.,1.,BANDS+1),lengths), (tau/SECTORS)*np.arange(SECTORS)[None,:], arc


def tension(rings, r):
    """Keep the cloth circumference as the exit billows and flattens. First
    re-space the samples around each hoop by arc length. Then take up the
    extra width used by the folds, preserving the centre of each section.
    """
    count=rings.shape[0]
    step=np.roll(rings,-1,axis=1)-rings
    lengths=np.sqrt((step*step).sum(axis=-1))
    end=np.cumsum(lengths,axis=1)
    end/=end[:,-1:]
    start=end-lengths/lengths.sum(axis=1)[:,None]
    rows=np.arange(count)[:,None]
    # Flatten the search, with a gap of 1 between rows. The first panel
    # stays at the same point on each hoop, even when the cloth twists.
    fractions=np.arange(SECTORS)[None,:]/SECTORS
    which=np.searchsorted((end+2*rows).ravel(),fractions+2*rows)-SECTORS*rows
    left=start[rows,which]
    frac=(fractions-left)/(end[rows,which]-left)
    uniform=rings[rows,which]+frac[...,None]*step[rows,which]
    rim=np.roll(uniform,-1,axis=1)-uniform
    actual=np.sqrt((rim*rim).sum(axis=-1)).sum(axis=1)
    centre=uniform.mean(axis=1,keepdims=True)
    target=r[:,0]*(2*SECTORS*sin(pi/SECTORS))
    return centre+(uniform-centre)*(target/actual)[:,None,None]


def sleeve_points(b,side):
    """Integrate headings along a constant-length centreline. Wind loads the
    throat before the fly. Wrinkles convect down the weave. The throat stays
    fixed on its hoop, a stitched gore moves with its neighbours.
    """
    u,theta,sewn = cloth_grid(side)
    phase = GUST_PHASE[side]
    q = b-SHOT_PEAKS[side]-RESPONSE[side]
    length = base.SOCK_LENGTH
    # 6-9 frames for the air to reach the hem. Turbulence slides over the
    # leather cuff and grows as the pressure drops towards the open end.
    flow = base.WIND_SPEED + (base.GUST-base.WIND_SPEED)*pressure(q-3.,side)
    lag = length*base.FPS*u/flow
    t = q-lag
    g = pressure(t,side)
    bend = 1.-np.exp(-u*9.)
    roll = .69*t+.23*np.cos(.24*t)+phase
    second = 1.13*t+.61+2.3*phase
    az = yaw(q-.78*lag,side)-yaw(q,side)
    az += bend*(.053*np.sin(roll+.2)+.037*np.cos(.32*t+phase)+
                u**1.4*(.149*np.sin(second+.35)+.096*np.cos(.81*t+phase)))
    pitch = -(.061+.143*u)*(1.-.87*g)
    pitch += .056*np.sin(.30*t+phase)+.073*np.sin(roll+2.7)
    pitch += u**1.8*(.209*np.sin(second+1.67)+.136*np.sin(roll+.59))
    # The shoulder of the gust pushes the tube up, then the tip checks.
    pitch += (.155+.048*side)*(pulse(t,-3.7,2.4)-pulse(t,-7.2,2.65))
    if side==0:
        # A downward correction arrives after the main shove. Let the exit
        # dip as it reappears from behind the fin.
        pitch += u**1.25*(.071*pulse(t,1.8,1.55)-.49*pulse(t,-1.18,1.84))
        pitch -= .135*bend*pulse(t,2.25,1.66)
        pitch += .43*u**2*pulse(t,-6.4,1.15)
        # The next pressure ripple reaches the loose edge on the far side
        # of the crossing. Let the belly recover ahead of the tip.
        pitch += .42*u**1.45*(pulse(t,1.76,1.33)-.42*pulse(t,-.54,1.55))
        # The thinning tail is quick to respond to the lateral component.
        az += u**1.8*(.17*pulse(t,-7.8,1.8)-.095*pulse(t,-3.6,2.15))
    else:
        # The inland fly takes up the gust after the mouth has levelled.
        pitch += u**1.7*(.275*pulse(t,-5.7,1.65)-.23*pulse(t,-9.6,1.8))
        # A longer pressure trough checks the fly before it fills again.
        pitch += (.17*pulse(t,-4.55,1.96)-.22*pulse(t,-1.15,1.61)
                  +.18*pulse(t,1.8,1.6))*u**1.2
        pitch += .125*(1.-u)*pulse(t,-2.10,1.86)
    pitch *= bend
    c,s = np.cos(az),np.sin(az)
    cp,sp = np.cos(pitch),np.sin(pitch)
    def integrate(velocity):
        ds = np.diff(u,axis=0)*length
        return np.vstack(([[0.]],np.cumsum(ds*(velocity[1:]+velocity[:-1])*.5,axis=0)))
    x,y,z = integrate(s*cp), integrate(-c*cp), integrate(sp)
    R = base.SOCK_D*.5
    r = R+(TAIL_R[side]-R)*u
    # Six gores under the tapes, a twisting fold off each, short diagonal
    # puckers and a less circular, fluttering exit. Preserve the rim radius.
    a = theta+phase*.079*u+.113*u*np.sin(roll*.68)+.038*u*np.sin(second)
    wind = .5*(1.+np.cos(STAYS*theta+.51*np.sin(roll)+.8*u))
    crease = .026*(.27-wind**4)*bend*(1-.38*g)
    # Tension creases run away from the sewn tabs. They are deepest near
    # the cuff. Each panel has a different bias.
    pull = (.5+.5*np.cos(STAYS*theta + (.9+np.sin(3*theta))*u*3.65))
    crease -= .039*pull**4*pulse(u,.113,.14)*bend
    # A long fold rolls off the two side tapes. Under tension the ridge
    # holds while the hollow below it travels out toward the narrow end.
    bias = theta-.24*np.sin(.62*roll+1.5*u)-.28*u
    rib = (.5+.5*np.cos(2*bias))**12
    shoulder = (.5+.5*np.cos(2*bias+.66))**10
    crease += (.023*shoulder-.039*rib)*(1+.26*np.cos(roll+theta))*bend*(1.-.65*u)
    wrinkle = (.011*np.cos(3*theta-roll+2.1*u)+.008*np.sin(6*a+roll)+
               .007*np.sin(9*theta+1.66*roll-1.3*u)+.006*np.cos(13*a+u*7.3))
    wrinkle *= bend*(.91-.19*g)
    # A tucked crease runs out of two throat attachments at a bias.
    tucked = .5+.5*np.cos(2*theta-.57+3.5*u+.16*np.sin(roll))
    wrinkle -= .029*tucked**14*bend*np.exp(-2.8*u)
    wrinkle += .009*bend*np.sin(8*theta+16*u-.35*roll)*np.exp(-1.85*u)
    dent = np.cos(2*theta+.09*q+.83*np.sin(roll)+phase)
    fly = u**2*(.043*dent+.021*np.sin(3*theta+second)+.010*np.cos(7*a-1.25*roll))
    seam = np.exp(-(np.sin(sewn*BANDS*pi)/.109)**2)
    puckers = .004*np.sin(11*theta+BANDS*sewn)*(1-seam)
    radius = r + (crease+wrinkle+fly+puckers+.007*np.sin(2*a+1.27*roll)*u)*(1-.4*seam)
    radius += .004*seam*bend
    # Cross sections partly follow the bent centreline, keeping soft turns at
    # the seams. The end unrolls a little more each time the tip is checked.
    twist = (.008*np.sin(3*a+.91)+.007*np.cos(5*a+.71*roll))*bend
    twist += u**6*(.019*np.sin(5*a+roll)+.009*np.sin(7*a+second))
    vx,vz = radius*np.cos(a),radius*np.sin(a)
    # A rubbed spot takes a bite out of the free edge. Its neighbours
    # tighten a little as the local direction changes.
    wear = (.5+.5*np.cos(theta-1.92-.38*side))**62
    twist += .021*wear*u**20
    x = x+c*vx-.5*s*sp*vz
    y = y+.61*(s*vx+c*sp*vz)+twist
    z = z+cp*vz
    tube=tension(np.stack((x,y,z),axis=-1),r)
    # Fold back the free edge around its hem cord. Leave the end open.
    rim=tube[-1]
    inside=rim+(rim.mean(axis=0)-rim)*.022
    fold=inside+.68*(tube[-2]-rim)
    return np.concatenate((tube,inside[None],fold[None]),axis=0).reshape(-1,3)


def dye(side,i,j):
    """Workshop repairs follow the weave on the upper haunch and the belly."""
    band, panel = divmod(i,PANELS)
    if band>=BANDS:
        return 'Hem'
    for k,p0,p1,j0,j1 in REPAIRS:
        if k==band and p0<=panel<p1 and j0+side<=j<j1+side:
            return 'Gore'
    if (band==0 and panel<2) or (band==BANDS-1 and panel>=PANELS-2):
        return 'Hem'
    if panel==0:
        return 'Lap'
    if band%2:
        return 'Ivory' if side else 'Bleached'
    return 'RedOrange' if side else 'Orange'


def sleeve(site,name,pivot,side):
    p = Parts()
    p.verts = sleeve_points(MOTION_START,side).tolist()
    for i in range(BANDS*PANELS+2):
        for j in range(SECTORS):
            a = i*SECTORS+j
            c = i*SECTORS+(j+1)%SECTORS
            p.face((a,c,c+SECTORS,a+SECTORS),dye(side,i,j),True)
    ob = site.place(name+'.Sleeve',p,(0,-BRIDLE,0),pivot)
    u,a,_ = cloth_grid(side)
    rng = np.random.default_rng(SEED+side)
    fade = .045+.30*np.maximum(0,np.sin(a))**1.42+.072*(np.cos(6*a+5*u)+1)
    fade += rng.uniform(-.05,.05,fade.shape)
    fade += (.13 if side else .28)*u**10*(1+np.sin(a*5+side))
    fade = np.concatenate((fade,fade[-1:]*.58,fade[-1:]*.31))
    wear = ob.data.attributes.new(PREFIX+'SunFade','FLOAT','POINT')
    wear.data.foreach_set('value',np.clip(fade,0.,1.).astype(np.float32).ravel())
    # One sample across a flat-felled join. Vary the coverage with radius
    # to keep a nearly constant strip width on the tapered tube.
    seam = (.5+.5*np.cos(a*STAYS))**49
    overlap = seam*(.48+.24*u)*(.91+.15*np.sin(8*u+2*a))
    overlap = np.concatenate((overlap,overlap[-1:],overlap[-1:]))
    ply = ob.data.attributes.new(PREFIX+'Overlap','FLOAT','POINT')
    ply.data.foreach_set('value',overlap.astype(np.float32).ravel())
    # Stow a rest position so dye and weave remain on the same threads.
    rest=ob.data.attributes.new(PREFIX+'Pattern','FLOAT_VECTOR','POINT')
    r=(1.-u)*.5*base.SOCK_D+TAIL_R[side]*u
    along=np.broadcast_to(u*base.SOCK_LENGTH,(len(u),SECTORS))
    data=np.stack((along,r*np.cos(a),r*np.sin(a)),axis=-1)
    data=np.concatenate((data,data[-1:],data[-2:-1]))
    rest.data.foreach_set('vector',data.astype(np.float32).ravel())
    bake_sleeve(ob,name,side)


def bake_sleeve(ob,name,side):
    # Absolute keys, sampled every frame through the passage. Catmull-Rom
    # keeps velocities smooth at subframes, including at the cuts.
    first = ob.shape_key_add(name='B%03d'%MOTION_START)
    keys = ob.data.shape_keys
    keys.name = PREFIX+name+'.Wind'
    keys.use_relative = False
    first.interpolation = 'KEY_CATMULL_ROM'
    for b in range(MOTION_START+CLOTH_STEP,MOTION_STOP+1,CLOTH_STEP):
        key = ob.shape_key_add(name='B%03d'%b,from_mix=False)
        key.data.foreach_set('co',np.ascontiguousarray(sleeve_points(b,side),dtype=np.float32).ravel())
        key.interpolation = 'KEY_CATMULL_ROM'
    for f,k in ((MOTION_START,first),(b,key)):
        keys.eval_time = k.frame
        keys.keyframe_insert('eval_time',frame=f)
    base.master(keys,True)


def windsocks(site):
    for i,anchor in enumerate(base.SOCKS):
        name = 'Sea' if anchor[0]>0 else 'Inland'
        mast(site,name,anchor,i)
        pivot = bridle(site,name,anchor)
        for b in range(MOTION_START,MOTION_STOP+1,2):
            pivot.rotation_euler.z = yaw(b-SHOT_PEAKS[i]-RESPONSE[i],i)
            pivot.keyframe_insert('rotation_euler',index=2,frame=b)
        base.master(pivot)
        sleeve(site,name,pivot,i)


def build():
    """Add all fittings to SIGNS under the existing field, leaving time alone."""
    site = Field()
    edges(site)
    thresholds(site)
    covers(site)
    vasis(site)
    windsocks(site)
    # Count linked meshes per placement, as in build.py.
    count = sum(len(ob.data.polygons) for ob in site.collection.objects)
    site.collection['SIGNS_polygons'] = count
    site.collection['SIGNS_remaining'] = POLY_LIMIT-count
