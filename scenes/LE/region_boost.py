"""S-IC, AS-506, seen through the tracking scopes.

All absolute stations use the S-IC datum (F-1 exit z=0). The four lettered
fairings and five engines each have their own local, radially aligned frames.
The retro heat marks and loose ice have their own keys. Separation, altitude,
attitude and frost loss continue to come from shared.set_stack.
"""
from math import atan2, cos, sin, pi, tau, radians, sqrt
import random
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import base as b
import shared as s

SEED = 50621
FIN_IDS = 'ABCD'
TIP_WEARS = (0, 2)
ROOT_STAINS = (0, 2)
RUN_ANGLES = tuple(radians(a) for a in (-25, 155))
FROST_EDGES = ((-102, .54, .24), (-55, .32, .76), (-5, .73, .41))
WEATHERED_BANDS = (18.71, 25.345, 39.14)
JOINT_STEPS = b.FLUTES
COWL_DIVS = 96
LAP_INTERVAL = 12
HEAT_LIPS = ('594843', '4F4741', '66524A', '443F3A', '392F2D')
RELIEF_STAINS = ('A58B72', '968777', '827567', '9A877D')
SEAL_PANELS = 18
SECTORS = 16  # between the factory seam cords
RETRO_BURN = .55
SIDES = (-1, 1)


# Construction and local surface masks


class Parts(s._Kit):
    """New and shared hardware use identical finish conventions."""
    def __init__(self):
        super().__init__('BOOST')
        self.collection = b.collection('BOOST')
        self.datum = b.anchor('SIC')
        self.stock = b.owned('BOOST')
        self.rng = random.Random(SEED)

    def _name(self, label):
        return 'BOOST_' + label

    def group(self, stem, parent=None):
        return [ob for ob in self.stock if ob.name.startswith('BOOST_' + stem)
                and (parent is None or ob.parent == parent)]

    def one(self, stem, parent=None):
        obj, = self.group(stem, parent)
        return obj

    def paint(self, name):
        return bpy.data.materials['BOOST_' + name]


def local_finish(obj, mat, slot=0):
    # Some service hardware shares the same casting. Finish per installation.
    if obj.data.users == 1:
        obj.data.materials[slot] = mat
        return
    s0 = obj.material_slots[slot]
    s0.link = 'OBJECT'
    s0.material = mat


def xyz(r, a, z):
    return (r*cos(a), r*sin(a), z)


def _profile(rows,z):
    for (za,ra), (zb,rb) in zip(rows,rows[1:]):
        if za <= z <= zb:
            return ra + (rb-ra)*(z-za)/(zb-za)
    raise ValueError('Station outside profile')


def _smooth(a, b0, v):
    x = max(0., min(1., (v-a)/(b0-a)))
    return x*x*(3.-2.*x)


def spun(k, name, section, mats, n, parent, closed=True, replace=None):
    """Turn a section given as (Z, radius, finish of following face)."""
    verts = [xyz(r, tau*i/n, z) for z, r, slot in section for i in range(n)]
    faces = []
    ids = []
    for j in range(len(section) - int(not closed)):
        start, end = j*n, (j+1) % len(section)*n
        for i in range(n):
            u = (i+1) % n
            faces.append((start+i, start+u, end+u, end+i))
            ids.append(section[j][2])
    if replace is None:
        obj = k.mesh(name, verts, faces, mats[0], parent)
    else:
        obj = replace
        obj.data = k._geo(name, verts, faces, mats[0], False)
    me = obj.data
    for mat in mats[1:]:
        me.materials.append(mat)
    me.polygons.foreach_set('material_index', ids)
    return obj


class Patina:
    """Local surface masks in metres, anchored to material-bearing parts."""
    def __init__(self, m):
        self.tree = m.node_tree
        self.p = self.tree.nodes['Principled BSDF']
        self.i = 0
        self.pos = self.node('TexCoord').outputs['Object']
        self.split = self.node('SeparateXYZ', self.pos).outputs

    def node(self, name, *values):
        n = self.tree.nodes.new('ShaderNode' + name)
        self.i += 1
        n.location = (-500 - 220*((self.i - 1) % 6), -810 - 310*((self.i-1)//6))
        for i, v in enumerate(values):
            if v is None:
                continue
            if isinstance(v, bpy.types.NodeSocket):
                self.tree.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n

    def math(self, op, *args):
        n = self.node('Math', *args)
        n.operation = op
        return n.outputs[0]

    def ramp(self, val, a, b, c=0., d=1.):
        n = self.node('MapRange', val, a, b, c, d)
        n.clamp = True
        return n.outputs[0]

    def product(self, *args):
        v = args[0]
        for term in args[1:]:
            v = self.math('MULTIPLY', v, term)
        return v

    def noise(self, scale=1., stretch=None):
        seed = self.pos
        if stretch:
            n = self.node('VectorMath', self.pos, stretch)
            n.operation = 'MULTIPLY'
            seed = n.outputs[0]
        n = self.node('TexNoise', seed)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = 3.
        return n.outputs['Fac']

    def stain(self, mask, colour, rough=None):
        for name, v in (('Base Color', s._rgba(colour)), ('Roughness', rough)):
            if v is None:
                continue
            plug = self.p.inputs[name]
            old = plug.links[0].from_socket if plug.is_linked else plug.default_value
            if name == 'Roughness':
                v = (v,v,v,1.)
                if not plug.is_linked:
                    old = (old,old,old,1.)
            mix = self.node('MixRGB', mask, old, v)
            self.tree.links.new(mix.outputs[0], plug)


# Roll checks, flight paint, LOX frost and intertank


def paint_marks(k):
    """Seat the shared type on the barrel. There is no raised lettering."""
    ink = k.group('Ink')
    tank = k.one('RP-1')
    for ob in ink:
        ob.data.offset = .033
        ob.visible_shadow = False
    # shared.print_column requests 1.40 x 1.092. Compensate for the variable
    # sidebearings of the Bfont "S", without changing station or line pitch.
    bpy.context.view_layer.update()
    for ob in ink:
        ob.scale.x *= 1.092 / ob.dimensions.x
        ob.scale.y *= 1.4 / ob.dimensions.y
        band = ob.modifiers.new('BOOST_Painted onto RP-1', 'SHRINKWRAP')
        band.target = tank
        band.wrap_method = 'PROJECT'
        band.use_project_z = True
        band.use_positive_direction = False
        band.use_negative_direction = True
        band.offset = .019  # Keep the paint clear of the two raised weld crowns.
    for ob in k.group('Flag')+k.group('Station')+k.group('Letter'):
        if ob.type == 'FONT' or ob.name.startswith('BOOST_Flag'):
            ob.visible_shadow = False
    for ob in k.group('Letter'):
        ob.data.offset = .018


def barrel(k):
    # White enamel is a diffuse substrate. Preserve shared hue and coverage.
    enamel = k.paint('Enamel')
    p = enamel.node_tree.nodes['Principled BSDF']
    p.inputs['Metallic'].default_value = .012
    p.inputs['Coat Weight'].default_value = .13
    p.inputs['Coat Roughness'].default_value = .32
    dull = k.mat('Chalked access cover', 'D0CFC6', .10, .61, noise=3., bump=.001)
    chase = max(k.group('Conduit'), key=lambda obj:obj.location.x)
    local_finish(k.one('Fairing',chase), dull)
    t = Patina(dull)
    t.stain(t.ramp(t.noise(1.3,(1.,5.,.5)),.3,.68,.02,.34),'969287',.69)
    for z, tint in zip(WEATHERED_BANDS, ('C6C2B7','D0CFC3','C3BFB1')):
        band = min(k.group('Strake', k.datum),
                   key=lambda o:abs(o.data.vertices[0].co.z-z))
        roll = k.mat('Dulled lap', tint, .31, .51, noise=2.5, bump=.001)
        t = Patina(roll)
        t.stain(t.ramp(t.noise(.69),.35,.68,0.,.77), '695642', .66)
        local_finish(band, roll)


def streaks(t, lo, hi, scale, minimum, maximum):
    """Feathered deposits drawn forward by base recirculation.

    Use the longitudinal coordinate as the slow direction. A wider field
    determines which runs reach past the rear of the fairing.
    """
    broad = t.noise(scale*.39, (1.,1.,.162))
    fine = t.noise(scale, (1.,1.,.113))
    height = t.math('ADD', t.split[2], t.ramp(broad,.25,.71,1.02,-1.19))
    extent = t.ramp(height,lo,hi,1.,0.)
    fingers = t.ramp(fine,.32,.67,minimum,maximum)
    return t.product(extent,fingers)


def checks(k):
    """Carbon blocks and their different batches of enamel."""
    roll = k.paint('Roll')
    t = Patina(roll)
    t.p.inputs['Metallic'].default_value = 0.
    t.p.inputs['Specular IOR Level'].default_value = .27
    # Each roll quadrant has a small value shift at its boundary. Preserve
    # the original low value at the dark end of the range.
    a = t.node('Attribute')
    a.attribute_name = 'BOOST_EnamelBatch'
    t.stain(a.outputs['Fac'], '353333', .67)
    t.stain(t.ramp(t.noise(.68,(1.,1.,.52)),.22,.70,.01,.12),'3B3B3B', .68)
    dry = t.ramp(t.noise(3.3),.26,.74,.58,.74)
    t.tree.links.new(dry,t.p.inputs['Roughness'])
    for i,stem in enumerate(('Thrust skirt','RP-1','Forward skirt')):
        obj = k.one(stem)
        me=obj.data
        attr=me.attributes.new('BOOST_EnamelBatch','FLOAT','FACE')
        values=(.246,.081,.157,.115)
        for face in me.polygons:
            x,y,_=face.center
            quadrant=int((atan2(y,x)%tau)*4/tau)
            attr.data[face.index].value = values[(quadrant+i)%4]
        # Narrow rubbed areas, on the loaded edge of the thermal paint.
        # No patina on the central area of the tank lettering.
        if i==1:
            continue
        for mindex in range(2):
            base = obj.data.materials[mindex]
            m = base.copy()
            m.name = 'BOOST_'+stem+(' carbon' if not mindex else ' porcelain')
            u = Patina(m)
            z = u.split[2]
            if i==0:
                u.stain(streaks(u,5.73,10.5,3.95,.16,.85),
                        '32251E' if not mindex else '665047',.68)
            if i==2:
                # Shock and heat at the open shear web leave a trace at
                # the flange. The outward turned, polished lip stays bare.
                seat=u.ramp(z,b.FACTORY+.11,b.CUT-.073)
                dust=u.node('Value')
                dust.name='BOOST_Split deposit'
                for dt,power in ((0.,0.),(.06,.63),(.3,1.)):
                    dust.outputs[0].default_value=power
                    dust.outputs[0].keyframe_insert('default_value',frame=b.frame_at(b.FIRST_SPLIT+dt))
                m.node_tree.animation_data.action.name=m.name+' separation'
                mottled=u.ramp(u.noise(2.5,(1.,1.,.48)),.28,.67,.075,.59)
                u.stain(u.product(dust.outputs[0],seat,mottled),
                        '605145' if not mindex else '65523D',.68)
            if mindex==0:
                h = 11.95 if i==0 else b.FACTORY
                near = u.ramp(u.math('ABSOLUTE',u.math('SUBTRACT',z,h)),.039,.181,1.,0.)
                wear = u.product(near,u.ramp(u.noise(4.2,(1.,1.,.4)),.55,.74,0.,.60))
                u.stain(wear, '826F5B',.56)
            local_finish(obj,m,mindex)
    # The skirt angles the high sun into the scope. Exposed metal should
    # flare, but the broad lap to either side is heat-oxidised steel.
    heat = k.paint('HeatShield')
    t = Patina(heat)
    t.stain(t.ramp(t.noise(1.65,(1.,1.,.36)),.27,.76,.20,.77),'332621',.51)
    for i,label in enumerate(FIN_IDS):
        fair = k.one('Fairing.'+label)
        skirt = min(k.group('Engine cowl',fair),key=lambda ob:len(ob.data.polygons))
        m=heat.copy()
        m.name='BOOST_Gimbal shield '+label
        u=Patina(m)
        u.stain(streaks(u,4.4,5.65,4.2+i*.26,.11,.81),'241B17',.63)
        # The cooler forward edge has blued beside the rolled strip.
        u.stain(u.product(u.ramp(u.split[2],4.85,5.42),u.ramp(u.noise(2.7),.29,.71,.1,.57)),
                '797178',.40)
        local_finish(skirt,m)


def girth_welds(k):
    """Roll the small transverse welds directly into the two pressure skins.

    A second sheet 8 mm above the first gives broken, flickering white lines
    at the range of the tracker. Keep the same crown and pitch with shared
    vertices and a feather into the parent plate either side of each weld.
    """
    laps = k.group('Strake', k.datum)
    for name, heights in (('RP-1', (13.56,16.89)), ('Oxygen',(28.38,31.71,35.04,38.37))):
        body = k.one(name)
        m = list(body.data.materials)
        start, end = body.data.vertices[0].co.z,body.data.vertices[-1].co.z
        section = [(start, b.RADIUS, 0)]
        for h in heights:
            for dz,dr in ((-.083,0),(-.048,0),(-.016,.002),(-.007,.0036),
                          (.007,.0036),(.016,.002),(.048,0),(.083,0)):
                section.append((h+dz, b.RADIUS+dr, 0))
            band = min(laps,key=lambda ob:abs(ob.data.vertices[0].co.z-h))
            # Integrated in the parent mesh, at the original station.
            band.hide_render = True
        section.append((end,b.RADIUS,0))
        spun(k, name+' plate',section,m,192,k.datum,False,replace=body)
        for face in body.data.polygons:
            face.use_smooth = True
            if len(m)>1:
                face.material_index = (face.index%192)//24 % 2


def powder_shadow(mat, transmission):
    """Diffuse light leaks through thin rime, especially at fractured edges.

    Macroscopic shadow transmittance only. Primary rays still see opaque ice
    over the stage markings, and the physical wall at each fracture.
    """
    t = Patina(mat)
    out = t.tree.nodes['Material Output'].inputs[0]
    old = out.links[0].from_socket
    path = t.node('LightPath')
    air = t.node('BsdfTransparent',(transmission*.97,transmission,transmission,1.))
    mix = t.node('MixShader',path.outputs['Is Shadow Ray'],old,air.outputs[0])
    t.tree.links.new(mix.outputs[0],out)


def oxygen(k):
    """Preserve every adhesion rank, the threshold keys and all four flags."""
    ice = k.one('SIC.Ice')
    me = ice.data
    co = np.empty(3*len(me.vertices), dtype=np.float32)
    me.vertices.foreach_get('co', co)
    x, y, z = co.reshape(-1, 3).T
    a = np.arctan2(y, x)
    r = np.hypot(x, y)
    z0, z1 = s.FROST_BELT
    # Narrow, wind-ragged margins at the three longest runs of fractured ice.
    for degrees, low, high in FROST_EDGES:
        near = np.exp(17*(np.cos(a-radians(degrees))-1))
        edge = near*(.64 + .16*np.sin(31*a+z) + .09*np.cos(163*a) + .11*np.sin(97*a+1.1*z))
        z += edge*(low*np.exp(-.91*(z-z0)) - high*np.exp(-.91*(z1-z)))
    # A thin remnant seated against the paint.
    h = .016 + .19*(r-b.RADIUS-.037) + .00085*np.cos(13*a+z)
    ratio = (b.RADIUS+h) / r
    x *= ratio
    y *= ratio
    me.vertices.foreach_set('co', co)
    me.update()
    # The enamel closes the back. Keep actual edge walls on the live mask.
    solid = next(m for m in ice.modifiers if m.type == 'SOLIDIFY')
    solid.use_rim_only = True
    solid.thickness = s.PLATE_SIZE[2]
    # Light through the air-filled broken edge softens the shadow on the
    # enamel. Leave the top of every keyed platelet opaque.
    wall = k.mat('Crumbled ice',s.RIME,0.,.79)
    tree = wall.node_tree
    snow = tree.nodes['Principled BSDF']
    snow.inputs['Specular IOR Level'].default_value=.17
    air = tree.nodes.new('ShaderNodeBsdfTransparent')
    air.location=(0,-340)
    mix = tree.nodes.new('ShaderNodeMixShader')
    mix.location=(310,110)
    mix.inputs[0].default_value=.52
    tree.links.new(snow.outputs[0],mix.inputs[1])
    tree.links.new(air.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],tree.nodes['Material Output'].inputs[0])
    me.materials.append(wall)
    solid.material_offset_rim=1
    powder_shadow(wall,.77)
    rime = k.paint('Rime')
    # The late thin crust is porous, especially on the broken perimeter.
    p = rime.node_tree.nodes['Principled BSDF']
    # The pressure tank closes the back of the ice mesh. A random walk
    # in this open sheet produced pinholes just inside the fracture walls.
    p.inputs['Subsurface Weight'].default_value = 0.
    p.inputs['Subsurface Scale'].default_value = .014
    p.inputs['Specular IOR Level'].default_value = .28
    for bump in rime.node_tree.nodes:
        if bump.type == 'BUMP':
            bump.inputs['Strength'].default_value *= .18
    powder_shadow(rime,.62)
    # The low parts of the plates are glassier and pick up grey from the
    # substrate. The high parts scatter almost white. Work on the original
    # adhesion field, so the bruising ends at a real moving margin.
    attr = me.attributes.new('BOOST_Bond','FLOAT','POINT')
    bond = np.array([v.groups[0].weight for v in me.vertices],dtype=np.float32)
    attr.data.foreach_set('value', bond)
    t = Patina(rime)
    field = t.node('Attribute')
    field.attribute_name = attr.name
    frost = field.outputs['Fac']
    weak = t.ramp(frost,.45,.694,.57,0.)
    t.stain(t.product(weak,t.ramp(t.noise(1.41),.31,.65,.16,.82)), 'BEC9CC', .54)
    t.stain(t.ramp(frost,.68,.96,0.,.61), 'F7F7F2', .82)
    # The two GOX outlets leave pale runnels through the top of the frost.
    skin = k.one('Oxygen')
    m = k.mat('LOX enamel', s.PORCELAIN, .015, .43, noise=3, bump=.0005)
    local_finish(skin, m)
    for mat, intensity in ((m,.50), (rime,.31)):
        t = Patina(mat)
        x, y, z = t.split
        streak = t.noise(1.8, (3., 3., .32))
        contour = t.noise(1.2, (1., 1., .26))
        # Diametrically opposed ports. Distance to their common radial plane.
        u = t.math('ADD', t.product(-sin(RUN_ANGLES[0]), x),
                   t.product(cos(RUN_ANGLES[0]), y))
        w = t.math('ADD', u, t.ramp(contour,.24,.71,-.18,.23))
        width = t.ramp(t.math('ABSOLUTE', w), .035, .78)
        mask = t.product(t.math('SUBTRACT', 1., width), t.ramp(z,32.1,38.76),
                         t.ramp(streak,.29,.70,.24,1.), intensity)
        t.stain(mask, '8B9495', .59)
        if mat==m:
            # Faint dried condensate at the breaks in the cold surface.
            t.stain(t.product(t.ramp(contour,.36,.69),t.ramp(streak,.33,.66,.05,.23)),
                    'AEB4B0',.52)


def ice_chips(k):
    """A few splinters of the remaining crust, between 4 and 27 cm.

    Use cells from the actual moving margin, not the positions of the paint
    underneath. There are two clocks. During the climb the fragments are
    swept back promptly. After staging the much thinner flow peels the loose
    edge more slowly. Chip speeds and erosion are reconstructions. S2 and S3
    sample the same trajectories through the change of telescope.
    """
    ice = k.one('SIC.Ice').data
    n = len(ice.vertices)
    pos = np.empty(3*n, dtype=np.float32)
    bond = np.empty(n,dtype=np.float32)
    ice.vertices.foreach_get('co',pos)
    ice.attributes['BOOST_Bond'].data.foreach_get('value',bond)
    pos = pos.reshape(-1,3)
    angles = np.arctan2(pos[:,1],pos[:,0])
    clear = ((abs(np.sin(angles-radians(2.8)))>.105) &
             (pos[:,2]>25.65) & (pos[:,2]<38.92))
    climb = b.SID=='S1'
    rng = random.Random(68801 if climb else 68802)
    records=[]
    # Small groups of chips from the same tear in a plate.
    for j in range(16 if climb else 31):
        t = (131.84+.295*j if climb else 163.03+.136*j)+rng.uniform(-.10,.09)
        candidates=np.flatnonzero(clear & (abs(bond-s.frost_loss(t))<.006))
        v = rng.choice(candidates)
        a,z = float(angles[v]),float(pos[v,2])
        q = rng.uniform(.147,.268)
        va = rng.uniform(-.54,.54)
        for h in range(rng.choice((2,2,3,4))):
            edge = q if not h else q*rng.uniform(.31,.71)
            yaw = a + rng.uniform(-.028,.028)
            alt = z+rng.uniform(-.09,.09)
            speed = rng.uniform(1.14,2.83)
            drift = va+rng.uniform(-.39,.39)
            spin = (rng.choice((-1,1))*rng.uniform(3.,9.6),
                    rng.uniform(-4.,4.),rng.uniform(-5.,5.))
            start = t+rng.uniform(-.035,.102)
            # Relative travel integrates the local apparent acceleration
            # of the plate. Erosion in the hot boundary flow consumes it
            # before it reaches the shoulder of a loaded fairing.
            g = rng.uniform(90.,159.) if climb else rng.uniform(7.,14.8)
            life = min(sqrt(2.*(alt-15.)/g),(.47 if climb else 1.12)*rng.uniform(.79,1.42))
            records.append((yaw,alt,start,life,edge,speed,drift,g,spin))
    # Only make the small mesh library for this camera's shutter window.
    plates={}
    coat=k.mat('Loose rime',s.RIME,0.,.79,noise=11.,bump=.002)
    for j,(a,z,start,life,edge,radial,drift,accel,spin) in enumerate(records):
        if start>b.T(b.N+1) or start+life<b.T(0):
            continue
        key=j%12
        if key not in plates:
            # Follow shared.frost_plate's two faces and maintain the bent
            # edge, with just four profile rings for a 2–7 px splinter.
            obj=s.frost_plate('BOOST',seed=key+5100,size=(.194,.127,.016),material=coat)
            obj.name='BOOST_Rime fragment'
            obj.data.name='BOOST_Broken plate'
            b.put(obj,'BOOST')
            me = obj.data
            n = 11+key%4
            sides = (len(me.vertices)-2)//6
            indices=[round(v*sides/n) for v in range(n)]
            vertices=[tuple(me.vertices[0].co)]
            vertices.extend(tuple(me.vertices[1+ring*sides+q].co)
                            for ring in (1,2,3,5) for q in indices)
            vertices.append(tuple(me.vertices[-1].co))
            faces=[]
            for v in range(n):
                left,right=1+v,1+(v+1)%n
                faces.append((0,left,right))
                for ring in range(3):
                    faces.append((left,left+n,right+n,right))
                    left+=n
                    right+=n
                faces.append((right,left,4*n+1))
            me.clear_geometry()
            me.from_pydata(vertices,[],faces)
            me.update()
            plates[key]=me
            obj.parent=k.datum
        else:
            obj=k._obj('Rime fragment',plates[key],(0,0,0),(0,0,0),k.datum)
        obj['release_T']=start
        obj['source_rank']=j
        # Native keys. No per-frame random numbers and no visibility cuts.
        # Rotation is about the individual chip, never the stage.
        dur=life*b.FPS
        first=b.frame_at(start)
        for h in (0.,.55,*range(1,int(dur)+1),dur):
            dt=h/b.FPS
            ratio=dt/life
            radius=b.RADIUS+.017+radial*dt
            turn=a+drift*dt/radius
            obj.location = xyz(radius,turn,z-.5*accel*dt*dt)
            obj.rotation_euler=(spin[0]*dt,spin[1]*dt,a+pi*.5+spin[2]*dt)
            area=_smooth(0.,.7,h)*(1.-_smooth(.29,1.,ratio))
            size=.0001+(edge/.194)*area
            obj.scale=(size,size,size*(.71+.16*(j%5)))
            for prop in ('location','rotation_euler','scale'):
                obj.keyframe_insert(prop,frame=first+h)
        anim=obj.animation_data.action
        anim.name='BOOST_Loose ice'
        for curve in anim.fcurves:
            for point in curve.keyframe_points:
                point.interpolation='LINEAR'


def intertank(k):
    """Folded sheet joins and tapering stringer ends on the unpainted edge.

    Keep the inherited pitch and flute relief. The spacing of the broad lap
    seams is inferred, the little teeth along the two edges follow L10.
    """
    sheet = k.one('Intertank').data
    count = len(sheet.polygons)//4
    zmin = min(p.co.z for p in sheet.vertices)
    zmax = max(p.co.z for p in sheet.vertices)
    rmax = max(sqrt(p.co.x**2+p.co.y**2) for p in sheet.vertices)
    pitch = tau/count
    folded = k.mat('Pressed flange','E0DED3',.11,.45,noise=3.5,bump=.0007)
    joins = k.mat('Stringer foot','C9C6BC',.24,.48,noise=2.5,bump=.0007)
    ends = k.mat('Pinned join','938D83',.43,.55,noise=4.3,bump=.0008)
    # Shallow shifts between rolls of sheet. The fluting is not a screen
    # pattern. Break its specular return on both sides of the larger laps.
    batches=(('D8D7D0',.52), ('E2E1DC',.39), ('EBE8DA',.47))
    press = [k.mat('Sheet '+str(j),c,.05,r,noise=3.,bump=.0008)
             for j,(c,r) in enumerate(batches)]
    # Water streaks at the lower end of a cold seam. The varying lengths
    # fade out well before the kerosene tank.
    white=sheet.materials[0].copy()
    white.name='BOOST_Pressed enamel'
    sheet.materials[0]=white
    for m in (white,*press,folded):
        u=Patina(m)
        seam=u.ramp(u.split[2],zmax-.97,zmax-.06)
        base=u.ramp(u.split[2],zmin+.09,zmin+.54,.75,0.)
        stain=u.product(u.math('MAXIMUM',seam,base),
                        u.ramp(u.noise(3.0,(1.,1.,.29)),.33,.68,.06,.41))
        u.stain(stain,'8D8170',.63)
    batches = (0,4,3,0,5,0,4,0,0,3,5,0,4,3,0,5,0,4)
    # Small value changes at sheet joins. Machining stays on its true pitch.
    sheet.materials.append(folded)
    sheet.materials.append(joins)
    for m in press:
        sheet.materials.append(m)
    for p in sheet.polygons:
        j=p.index//4
        if j%LAP_INTERVAL==0:
            p.material_index = 1
        elif j%LAP_INTERVAL==1 and p.index%4==0:
            p.material_index = 2
        else:
            p.material_index = batches[(j//LAP_INTERVAL)%len(batches)]
    verts, faces, slots = [], [], []
    def strip(a, levels, flip):
        for row,(z,dr,span,slot) in enumerate(levels):
            for d in (-1,1):
                verts.append(xyz(rmax+dr, a+pitch*d*span, z))
            if row:
                start = len(verts)-4
                face = (start,start+1,start+3,start+2)
                faces.append(face[::-1] if flip else face)
                slots.append(slot)
    for i in range(count):
        a = pitch*(i+.225)
        if i%LAP_INTERVAL==0:
            strip(a,[(zmin,-.006,.48,0),(zmin+.19,.008,.26,0),
                     (zmax-.18,.008,.26,0),(zmax,-.002,.48,0)],False)
        for z,sign in ((zmin,1),(zmax,-1)):
            drop = .191 if sign==1 else .222
            if i%LAP_INTERVAL==0:
                drop += .076
            strip(a, [(z,-.005,.31,0),(z+.045*sign,.021,.305,1),
                      (z+.099*sign,.026,.283,2),(z+drop*sign,.008,.172,1),
                      (z+(drop+.033)*sign,-.004,.102,0)],sign<0)
    m = k.mesh('Stringer end plates',verts,faces,folded,k.datum)
    m.data.materials.append(joins)
    m.data.materials.append(ends)
    m.data.polygons.foreach_set('material_index',slots)


# S-IC forward skirt and cut plane


def skirt_fittings(k):
    """Aerials read as a pair, with unequal apertures and a common ground shoe."""
    ceramic = k.mat('Insulator','9C988A',.12,.58,noise=6.,bump=.0009)
    frame = k.mat('Ground plane','6D6A65',.23,.59,noise=4.,bump=.0006)
    dark = k.mat('Range window','252427',.065,.40,noise=4.)
    for aerial in k.group('Aerial'):
        # shared.saturn mounts two panels on either side of each meridian.
        a = aerial.rotation_euler.z
        command = sin(4*a)>0
        z = aerial.location.z
        if command:
            local_finish(aerial, dark)
            aerial.scale.z *= .83
        else:
            aerial.scale.y *= .79
            aerial.scale.z *= 1.14
            k.box('Telemetry sill', xyz(5.105,a,z-.246),(.068,.316,.137),
                  ceramic,k.datum,(0,0,a),bevel=.015)
        k.box('Plate seal',xyz(5.047,a,z),(.049,.456,.462),frame,
              k.datum,(0,0,a),bevel=.009)
    # Dull exposed mounting metal. No perfect white spark on the black check.
    for mount in k.group('Telemetry'):
        local_finish(mount,frame)
    # Shoulder and louvres in the two angled LOX vent grilles.
    for vent in k.group('LOX vent'):
        x,y,z = vent.location
        a = atan2(y,x)
        k.rod('Vent flange',xyz(5.027,a,z),xyz(5.138,a,z),.292,
              k.paint('Stringers'),k.datum,n=28,r2=.225)
        for dz in (-.076,0.,.076):
            k.box('Vent slot',xyz(5.322,a,z+dz),(.018,.237,.019),frame,
                  k.datum,(0,0,a))
    # Exposed ends of the raceways, restrained at the actual splice planes.
    saddle = k.mat('Conduit saddle','ADA79A',.58,.47,noise=3.,bump=.0008)
    for c in k.group('Conduit'):
        skin = k.one('Fairing',c)
        width = max(abs(v.co.y) for v in skin.data.vertices)*2
        splices = sorted(k.group('Splice',c),key=lambda o:o.location.z)
        latch=k.mat('Chase latch','6B6053',.54,.43,noise=3,bump=.002)
        enamel=k.mat('Chase cleat','D6D3C5',.23,.41,noise=3,bump=.0008)
        for j in (0,2,6,10,16,len(splices)-1):
            h = splices[j].location.z
            k.box('Splice clamp',(.083,0,h),(.171,width+.046,.091),saddle,
                  c,bevel=.012)
            # Wide saddles straddle the raceway at the ends of each tank.
            # The connector faces the side the cover was installed from.
            sign=1. if c.location.x<0 else -1.
            k.box('Clamp jaw',(.111,sign*(width*.5+.023),h),(.132,.083,.154),
                  latch,c,bevel=.015)
            if j in (0,6,10,len(splices)-1):
                k.box('Saddle doubler',(.009,0,h+.008),(.078,width+.166,.242),
                      enamel,c,bevel=.016)
        k.box('Raceway disconnect',(.051,0,b.FACTORY+.079),(.116,width+.04,.121),
              frame,c,bevel=.014)


def circumferential_seam(k):
    """The 23-inch section just below the cut is still bolted to S-IC."""
    z = b.FACTORY
    strakes = k.group('Strake',k.datum)
    base = min(strakes,key=lambda o:abs(o.data.vertices[0].co.z-z))
    # Dress the original seam into a pair of subtle flanges. Keep black and
    # white sectors in register, up to the step in the top joint.
    brass = k.mat('Sealing compound','67584B',.35,.52,noise=4,bump=.001)
    # Allow the thin unpainted web of the joint to show under the checks.
    trim = k.mat('Factory join','C1BEB3',.53,.39,noise=4,bump=.001)
    t = Patina(trim)
    t.stain(t.ramp(t.noise(2.17),.34,.69,.06,.42),'795741',.48)
    spun(k,'Factory seat',[(z-.052,5.033,0),(z-.042,5.069,0),
         (z+.011,5.074,2),(z+.032,5.073,0),(z+.069,5.069,3),(z+.078,5.022,1)],
         [k.paint('Enamel'),k.paint('Roll'),brass,trim],JOINT_STEPS,
         k.datum,False,replace=base)
    for face in base.data.polygons:
        row,x = divmod(face.index, JOINT_STEPS)
        if row in (0,1):
            face.material_index = int((x*8//JOINT_STEPS)%2 == 0)
        elif row==3:
            face.material_index=3 if x%28 not in (0,1) else 2
    top = max(strakes,key=lambda o:o.data.vertices[0].co.z)
    top.location.z -= .041
    # Fasteners straddle the factory joint, just clear of the cut.
    rivets = max(k.group('Studs',k.datum),key=lambda o:o.data.vertices[0].co.z)
    rivets.location.z -= .022


def forward_joint(k):
    """Factory collar stays with the booster through CUT, above the tank dome."""
    z = b.CUT
    # Use the existing upper channel itself. The pressed skin seats into the
    # extrusion below the cut plane. No overlap with the retaining drum.
    channel = max(k.group('Channel', k.datum), key=lambda o:o.data.vertices[0].co.z)
    skirt = k.one('Forward skirt')
    for v in skirt.data.vertices:
        v.co.z = min(v.co.z, z-.068)
    skirt.data.update()
    liner = k.one('Top liner')
    for v in liner.data.vertices:
        v.co.z = min(v.co.z, z-.052)
    liner.data.update()
    exposed = k.mat('Shear alloy','D6C9AB',.77,.276,noise=4.1,bump=.0005)
    web = k.mat('Cut web','8A7762',.54,.45,noise=2.8,bump=.0013)
    scarf = k.mat('Split bevel','DFD5C6',.81,.331,noise=3.7,bump=.00046)
    spun(k, 'Lower separation section',
         [(z-.092,4.84,1), (z-.092,5.033,1), (z-.077,5.081,0),
          (z-.054,5.082,2), (z-.041,5.074,2), (z-.011,5.049,2),
          # Leave a 3 mm relief under the return of RING's 4.955 m hoop.
          (z-.004,5.040,2), (z,5.028,0), (z,4.965,1), (z-.003,4.959,0),
          (z-.003,4.885,1), (z-.008,4.877,0), (z-.008,4.84,1)],
         [exposed,web,scarf], JOINT_STEPS, k.datum, replace=channel)
    # Warm, matte insulation. Keep the original 39.02 m tank centre, valve
    # and all four pressurant pipes well clear of the five J-2 bells.
    t = Patina(k.paint('LOX dome'))
    t.stain(t.ramp(t.noise(.94),.26,.68,.03,.35), '82523A', .69)


def pressure_fittings(k):
    """Seat the four factory pressurant lines where they meet the skirt."""
    insulation = k.mat('Valve boot','6A4C39',.25,.62,noise=4.,bump=.001)
    alloy = k.paint('Titanium')
    above = k.paint('Inboard')
    for line in k.group('LOX pressurant'):
        pt = line.data.splines[0].points[-1].co
        a = atan2(pt.y,pt.x)
        z = pt.z
        k.rod('Skin union',xyz(4.728,a,z),xyz(4.955,a,z),.115,above,k.datum,
              n=12,r2=.16)
        k.rod('Compression nut',xyz(4.684,a,z),xyz(4.79,a,z),.135,alloy,k.datum,n=8)
        # Short slip support at the last bend, seated on the ellipse.
        k.cyl('Pressure support',xyz(4.22,a,40.332),.115,.182,insulation,k.datum,n=12)
    for bottle in k.group('Tank'):
        x,y,z=bottle.location
        a=atan2(y,x)
        k.rod('Bottle saddle', xyz(4.51,a,z),xyz(4.958,a,z),.176, above,
              k.datum,n=12,r2=.217)
    k.cyl('Manifold insulation',(0,0,41.567),.50,.118,insulation,k.datum,
          n=56,r2=.417,bevel=.014)


# Heat shield, fins, fairings and eight retro exits


def heat_shield(k):
    """Inner half of each outboard fairing, between flat deck and gimbal seal.

    The factory skin describes the OUTBOARD 180 degrees only. Without its
    sloped inner return a tracker sees daylight right through the mechanism.
    """
    heat = k.paint('HeatShield')
    dull = k.mat('Shield oxide','403838',.62,.52,noise=3.5,bump=.002)
    seam = k.mat('Slip joint','928B7D',.66,.39,noise=4.1,bump=.001)
    n = 72
    contour = ((4.107,2.379), (4.13,2.424), (4.21,2.422), (4.25,2.386),
               (4.37,2.325), (4.83,2.194), (5.072,2.13), (5.18,2.128))
    rows = [1,2,1,0,0,0,1]
    v, f, ids = [], [], []
    for j,(z,r) in enumerate(contour):
        for h in range(n+1):
            a = pi*(.5 + h/n)
            v.append((r*cos(a),r*sin(a),z))
            if h and j:
                u = (j-1)*(n+1)+h-1
                f.append((u,u+1,u+n+2,u+n+1))
                ids.append(1 if j in (4,5,6) and h%8 == 1 else rows[j-1])
    panel = k._geo('Aft return',v,f,heat,False)
    panel.materials.append(dull)
    panel.materials.append(seam)
    panel.polygons.foreach_set('material_index',ids)
    for label in FIN_IDS:
        fair = k.one('Fairing.'+label)
        k._obj('Aft return',panel,(s.SV_F1_RING,0,0),(0,0,0),fair)
    # Centre #5 does not gimbal. A shorter stepped seal around the fixed bell.
    spun(k,'Fixed seal', [(4.06,.69,1),(4.06,1.52,0),(4.10,1.59,1),
                           (4.26,1.615,2),(4.31,1.64,1),(5.09,1.79,0)],
         [heat,dull,seam],96,k.datum,False)


def fin_root(k, fair, i):
    """Tapering fillet and chordwise doublers following the actual cowl."""
    # Read the radius of the painted housing and flared foot from their
    # centre generator, in the quadrant's local X,Z plane.
    sections = sorted(k.group('Engine cowl',fair),key=lambda o:len(o.data.polygons))
    cowl = sorted([(v.co.z,v.co.x-s.SV_F1_RING)
                   for o in (sections[0],sections[-1]) for v in o.data.vertices
                   if abs(v.co.y)<1e-6])
    def rr(z):
        return _profile(cowl,z)

    root = k.mat('Fin root cleat','8E847A',.69,.386,noise=5.,bump=.002)
    contact = k.mat('Bond line','403932',.39,.58,noise=3.,bump=.002)
    trim = k.mat('Worn fastener','B1A38E',.79,.30,noise=2.,bump=.0005)
    skin = k.mat('Back spar','80756A',.64,.44,noise=3.6,bump=.001)
    if i in ROOT_STAINS:
        root = k.mat('Heated cleat','746256',.57,.48,noise=3.2,bump=.0016)
    # The flanges feather out before the leading spar.
    chord = ((4.93,1.), (5.04,1.), (5.48,.97), (6.76,.86),
             (7.52,.65), (8.12,.44), (8.44,.086))
    shape = ((-.074,.262,1),(-.006,.254,2),(.004,.219,0),(.031,.161,0),
             (.117,.072,0), (.191,.048,2),(.205,.036,1),(.207,-.039,2))
    for sign in SIDES:
        verts, faces, ids = [], [], []
        for row,(z,taper) in enumerate(chord):
            thick = .105-(z-4.9)*.018
            for col, (dx,dy,_) in enumerate(shape):
                r = rr(z)
                y0 = thick+dy*taper
                x = s.SV_F1_RING+sqrt(r*r-y0*y0)+dx*taper
                verts.append((x,sign*y0,z))
                if row and col:
                    u=(row-1)*len(shape)+col-1
                    quad = (u,u+1,u+1+len(shape),u+len(shape))
                    faces.append(quad[::-1] if sign==1 else quad)
                    ids.append(shape[col-1][2])
        part = k.mesh('Spar root fillet',verts,faces,root,fair)
        part.data.materials.append(contact)
        part.data.materials.append(skin)
        part.data.polygons.foreach_set('material_index',ids)
        # Two small groups of seats on either side of the spar.
        for h in (5.18,5.44,6.34,6.57,7.40):
            y=sign*(.29-.052*(h-5.18))
            x=s.SV_F1_RING+sqrt(rr(h)**2-y*y)
            k.rod('Fin lug',(x-.021,y,h),(x+.051,y,h+.014),.042,trim,fair,n=8)
        # Pale folded seam across the darker rear strip. Stops at the fillet.
        edge = b.FIN_SPAN*.5
        v=[(6.82,sign*.107,5.16),(edge-.018,sign*.074,5.16),
           (edge-.018,sign*.067,5.395),(6.82,sign*.105,5.395)]
        k.mesh('Rear spar doubler',v,[(0,1,2,3) if sign<0 else (3,2,1,0)],skin,fair)

    # The plate is mounted flat to the titanium sheet. Remove the factory
    # air gap and follow the taper of the flight surface under the sign.
    for plate in k.group('ID patch',fair) + k.group('Letter',fair):
        sign = 1 if plate.location.y>0 else -1
        # Plane of the fin through points near x8.29, z6.22.
        if plate.type == 'MESH':
            plate.scale.y = 1.60
        plate.location.y = sign*(.055 if plate.type=='MESH' else .088)
        plate.rotation_euler.x += (-.022 if plate.type=='FONT' else sign*.022)
        plate.rotation_euler.z -= sign*.017


def _cant(sign):
    """Local version of shared.staging's two outward cants."""
    slope = 1.12 if sign < 0 else 1.45
    az = sign*b.RETRO_OFFSET*.85
    return Vector((slope*cos(az),slope*sin(az),1.)).normalized()


def cowl_pressing(k, fair):
    """Raised covers behind retro ports and the relief under each ferrule.

    Replace only the painted sheet and two plain cylinder blisters. Read
    stations directly from shared.saturn's cowl. No change to fin span, skirt,
    fairing shoulders or nozzle centre lines.
    """
    shell = max(k.group('Engine cowl',fair),key=lambda o:len(o.data.polygons))
    profile = [(v.co.z,v.co.x-s.SV_F1_RING) for v in shell.data.vertices
               if abs(v.co.y)<1e-6]
    panels = list(shell.data.materials)
    height = b.RETRO_Z
    cants = {_sign:_cant(_sign) for _sign in SIDES}

    def at(y,z):
        radius = _profile(profile,z)
        x = s.SV_F1_RING + sqrt(max(0.,radius*radius-y*y))
        # Embossed, tapered lands above the motors.
        side = 1 if y>=0. else -1
        dy,dz = y-side*b.RETRO_OFFSET,z-height
        width = .244 * (.75+.25*_smooth(-2.62,-1.60,dz))
        height_gain = _smooth(-2.65,-1.91,dz)*_smooth(-.10,-.42,dz)
        x += .115 * height_gain * _smooth(width,.054,abs(dy))
        # Recess the narrow seat below the rim, normal to the outward jet.
        axis = cants[side]
        depth = .061
        dx = -(axis.y*dy + axis.z*dz + depth)/axis.x
        d = sqrt(max(0., dx*dx + dy*dy + dz*dz - depth*depth))
        contact = b.RETRO_R + dx
        return x + (contact-x)*_smooth(.324,.215,d)

    zrows = sorted(set([z for z,r in profile] +
        [height+d for d in (-2.65,-2.27,-1.86,-1.29,-.51,-.32,-.245,-.2,
                            -.153,-.105,-.06,-.018,.031,.079,.125,.175,
                            .225,.29,.38,.56)]))
    v, faces, ids = [], [], []
    for h,z in enumerate(zrows):
        r = _profile(profile,z)
        for j in range(COWL_DIVS+1):
            a = (j/COWL_DIVS-.5)*pi
            y = r*sin(a)
            v.append((at(y,z),y,z))
            if h and j:
                u = (h-1)*(COWL_DIVS+1)+j-1
                faces.append((u,u+1,u+COWL_DIVS+2,u+COWL_DIVS+1))
                ids.append(int(j>COWL_DIVS//2))
    # Dress the pressed strap round both raised lands at station 9.19.
    rings = [o for o in k.group('Engine cowl',fair) if o != shell]
    hoop = max(rings,key=lambda o:o.data.vertices[0].co.z)
    for pt in hoop.data.vertices:
        _, y, z = pt.co
        if abs(y) <= .65:
            nominal = s.SV_F1_RING + sqrt(_profile(profile,z)**2-y*y)
            pt.co.x += at(y,z)-nominal
    hoop.data.update()
    shell.data = k._geo('Formed fairing skin',v,faces,panels[0],True)
    shell.data.materials.append(panels[1])
    shell.data.polygons.foreach_set('material_index',ids)
    weld_strips(k, fair, BVHTree.FromPolygons(v,faces))


def weld_strips(k, fair, shell):
    """Lap the welds on the pressed skin and tuck both ends underneath."""
    # Seat on the actual triangles. Evaluating the smooth section again here
    # can leave slivers of sheet visible through the end of the strip.
    stations = (-2.50,-2.47,-2.33,-2.27,-2.15,-1.98,-1.86,-1.66,-1.48,
                -1.29,-1.11,-.98,-.81,-.65,-.51,-.43,-.37,-.32,-.29,-.27)
    fold = ((-1,-.006),(-.87,.007),(0,.012),(.87,.007),(1,-.006))
    for cover in k.group('Retro',fair):
        hand = 1 if cover.location.y>0 else -1
        v, f = [], []
        for j, dz in enumerate(stations):
            z = b.RETRO_Z+dz
            width = .039 + .037*_smooth(-2.53,-1.53,dz)
            for lateral, raised in fold:
                y = hand*b.RETRO_OFFSET+width*lateral
                skin = shell.ray_cast((7.,y,z),(-1.,0.,0.))[0]
                tuck = -.006 if dz in (stations[0],stations[-1]) else raised
                v.append((skin.x+tuck,y,z))
            if j:
                start = len(fold)*(j-1)
                for u in range(start,start+len(fold)-1):
                    f.append((u,u+1,u+1+len(fold),u+len(fold)))
        sheet = k.mat('Ablative strip','BFBDB0' if hand>0 else '373431',
                      .34,.53,noise=3.6,bump=.0013)
        cover.data=k._geo('Lapped motor cover',v,f,sheet,True)
        cover.rotation_mode='XYZ'
        cover.rotation_euler=(0,0,0)
        cover.location=(0,0,0)


def cowl_wear(k, fair, label):
    """Burn-through of each pair on the fairing, local to the port seats."""
    body = max(k.group('Engine cowl',fair),key=lambda obj:len(obj.data.polygons))
    for slot, sign in enumerate(SIDES):
        original = body.material_slots[slot].material
        mat = original.copy()
        mat.name = 'BOOST_Retro wash '+label+(' port' if sign==-1 else ' stbd')
        t = Patina(mat)
        _,y,z = t.split
        # Cone walls rise behind the canted openings. Heat darkens the
        # ceramic only in their immediate vicinity, slightly more on exit.
        jitter = t.noise(3.+.14*FIN_IDS.index(label),(1.,1.,.48))
        dy = t.math('SUBTRACT',y,sign*b.RETRO_OFFSET)
        dz = t.math('SUBTRACT',z,b.RETRO_Z+.153)
        dist = t.math('ADD', t.product(dy,dy,7.5),t.product(dz,dz,2.1))
        fire = t.node('Value')
        fire.label = 'Local burn-through'
        for dt,amount in ((0.,0.),(.13,.64),(RETRO_BURN,.89)):
            plug = fire.outputs[0]
            plug.default_value = amount
            plug.keyframe_insert('default_value',frame=b.frame_at(b.FIRST_SPLIT+dt))
        mat.node_tree.animation_data.action.name = mat.name+' darkening'
        local = t.product(t.ramp(dist,.07,1.8,1.,0.),t.ramp(jitter,.28,.72,.78,1.))
        # The exhaust goes out at a strong cant. The immediately adjacent
        # land takes the worst of it. The apron of ash thins rapidly up the
        # shoulder and does not extend over the clean lettering.
        tail = t.ramp(dz,-.06,1.89,1.,0.)
        splay = t.ramp(dz,-.12,1.6,.41,.88)
        part = t.math('DIVIDE',t.math('ABSOLUTE',dy),splay)
        wash = t.product(t.ramp(part,.12,1.,1.,0.),t.ramp(dz,-.52,.05),
                         tail,t.ramp(jitter,.3,.67,.45,.98))
        t.stain(t.product(t.math('MAXIMUM',local,wash),fire.outputs[0]),
                '674D3B' if sign<0 else '48362B',.72)
        edge = streaks(t,5.72,9.66+.25*FIN_IDS.index(label),
                       3.37+.23*FIN_IDS.index(label),.16,.83)
        t.stain(edge,'392E2A' if slot==0 else '604A38',.66)
        local_finish(body,mat,slot)


def fins(k):
    for i, label in enumerate(FIN_IDS):
        cowl = k.one('Fairing.'+label)
        fin_root(k, cowl, i)
        cowl_pressing(k, cowl)
        cowl_wear(k, cowl, label)
        fin = k.one('Fin.'+label, cowl)
        shade = ('91877C','A9A59F','A2988D','B3ACA1')[i]
        mat = k.mat('Clad titanium '+label,shade,.65,.37,noise=4.,bump=.00065)
        local_finish(fin, mat)
        t = Patina(mat)
        x, _, z = t.split
        wash = t.noise(1.39+.19*i,(1., 1., .52))
        if i in ROOT_STAINS:
            under = t.product(t.ramp(x,8.63-.13*i,6.67), t.ramp(z,8.17-.24*i,5.57),
                              t.ramp(wash,.29,.71,.51,1.))
            t.stain(under, '473632' if i==0 else '61483B', .61)
        # Trailing heat band across the titanium, cooler along the spar.
        t.stain(streaks(t,5.01,6.14,3.6+.18*i,.18,.73), '543D30', .60)
        # The hot edge of the titanium cladding laps over the leading
        # spar. Use its two actual end stations to follow the tapered wing.
        d = t.math('SUBTRACT',t.math('ADD',8.62,t.product(2.27/3.56,
                     t.math('SUBTRACT',6.04,x))),z)
        seam = t.ramp(t.math('ABSOLUTE',t.math('SUBTRACT',d,.207)),.008,.052,.82,0.)
        t.stain(seam,'493931',.52)
        t.stain(t.product(t.ramp(d,.205,.083),t.ramp(wash,.33,.64,.23,.75)),
                'C8B9A7',.34)
        # A cool strip of handling wear on the two most exposed end caps.
        if i in TIP_WEARS:
            edge = b.FIN_SPAN*.5
            rub = t.product(t.ramp(x,edge-.58+.044*i,edge-.13), t.ramp(wash,.31,.59,.26,.93))
            t.stain(rub, 'E6DACC' if i==0 else 'DFDBCE', .29)
        lip = k.mat('Trailing heat shield '+label,
                    ('806C5E','716761','897562','625B54')[i], .52, .47,noise=3.,bump=.0015)
        local_finish(k.one('Trailing strip', cowl),lip)
        u=Patina(lip)
        u.stain(u.ramp(u.noise(3.8,(1.,1.,.6)),.32,.67,.13,.69),'2C2426',.62)
        shield = k.mat('Leading spar','B7A995',.71,.38,noise=3.6,bump=.0017)
        for spar in k.group('Spar',cowl):
            local_finish(spar,shield)


def retrorockets(k):
    """Seat and black bore on each of the eight existing exhaust datums."""
    rim = k.mat('Retro socket','807055',.52,.56,noise=6,bump=.002)
    throat = k.paint('Throat')
    for label in FIN_IDS:
        parent = k.one('Fairing.'+label)
        lips = sorted(k.group('Lip',parent),key=lambda o:o.location.y)
        ports = sorted(k.group('Port',parent),key=lambda o:o.location.y)
        for sign, lip, port in zip(SIDES,lips,ports):
            c = Vector((b.RETRO_R, sign*b.RETRO_OFFSET, b.RETRO_Z))
            axis = _cant(sign)
            m = k.mat('Scorched seat '+label+str(sign),'82715D',.33,.55,
                      noise=4.,bump=.002)
            p = m.node_tree.nodes['Principled BSDF'].inputs['Base Color']
            for dt,col in ((0.,'82715D'),(.11,'604937'),(RETRO_BURN,'302521')):
                p.default_value = s._rgba(col)
                p.keyframe_insert('default_value',frame=b.frame_at(b.FIRST_SPLIT+dt))
            m.node_tree.animation_data.action.name = m.name+' darkening'
            spun(k,'Socket ferrule',[(-.122,.16,0),(-.065,.222,0),(-.031,.211,0),
                 (-.012,.162,1),(0.,.147,1),(0.,.106,2),(-.102,.106,2)],
                 [m,rim,throat],32,parent,replace=lip)
            lip.rotation_quaternion = port.rotation_quaternion = axis.to_track_quat('Z','Y')
            lip.location = c
            port.location = c-axis*.042


# Five F-1s, station zero at the exit plane


def f1_contour(k, f):
    # First vertex of each circular ring on the shared F-1 chamber.
    return sorted((v.co.z,v.co.x) for v in k.one('Chamber',f).data.vertices
                  if abs(v.co.y)<1e-5 and v.co.x>0)


def quilting(k, f, index):
    """Sixteen lapped insulation gores. Preserve the shared welt alignments."""
    quilt = k.one('Quilt',f)
    # Small variations in foil roughness and scorching from gore to gore.
    foil = (('D6D2C9',.29), ('B0A897',.42), ('E0DBCE',.33), ('A99382',.52))
    for name,(color,rough) in enumerate(foil):
        m = k.mat('F1 blanket %d'%(name+1),color,.69,rough+.033,noise=4.4,bump=.0082)
        if index == 0:  # the five engines share all four grades of foil
            t = Patina(m)
            # The outer blanket is cooler above the return. The apron at
            # the base is almost graphite in L23. Individual insulation sets
            # have different annealing temperatures and different scuffs.
            obj = t.node('ObjectInfo')
            finger = t.noise(1.1,(4.6,4.6,1.07))
            fold = t.noise(2.,(1.3,1.3,.61))
            height = t.math('ADD', t.split[2],t.ramp(fold,.28,.69,-.16,.22))
            z = t.math('ADD',height,t.ramp(obj.outputs['Random'],0.,1.,-.17,.16))
            t.stain(t.ramp(finger,.41,.65,.03,.53),'7D746A',.55)
            straw = t.product(t.ramp(z,1.30,.67),t.ramp(finger,.33,.70,.46,.97))
            t.stain(straw,'AB774D',.46)
            t.stain(t.ramp(z,.90,.54,0.,.90),'565567',.42)
            mix = t.node('MixRGB',t.ramp(z,.70,.29),
                         t.p.inputs['Base Color'].links[0].from_socket,obj.outputs['Color'])
            t.tree.links.new(mix.outputs[0],t.p.inputs['Base Color'])
            t.stain(t.product(t.ramp(z,.98,.19),t.ramp(finger,.30,.66,.05,.67)),
                    '2B2221',.62)
            t.tree.links.new(t.ramp(z,.24,.94,.42,.71),t.p.inputs['Metallic'])
            # The last spans of blanket catch products from the turbine
            # exhaust. The matt deposit breaks up the return at the shadow
            # of the cowl. Keep the folded metal binding independent.
            load = t.node('Attribute')
            load.attribute_type = 'OBJECT'
            load.attribute_name = 'BOOST_Deposit'
            haze = t.product(t.ramp(t.split[2],1.06,.27),load.outputs['Fac'],
                             t.ramp(fold,.29,.68,.30,.99))
            t.stain(haze,'28232B',.75)
        if name == 0:
            quilt.data.materials[0] = m
        else:
            quilt.data.materials.append(m)
    # Keep the supplied 128 x 80 mesh. Pinched beside a seam, puffed between
    # the chords. Inclination changes create broad broken sky reflections.
    quilt.color = s._rgba(('6F574A','584C4B','735447','504542','413531')[index])
    quilt['BOOST_Deposit'] = (.30,.59,.18,.85,.64)[index]
    fabric = quilt.data
    drape = random.Random(39274+index)
    creases = [(drape.uniform(.62,1.14),drape.uniform(0,tau),drape.uniform(1.9,4.8))
               for _ in range(SECTORS)]
    n = 128
    segment = n//SECTORS
    layer = []
    for band in range(3):
        layer.append(k.rng.choices([0,1,2,3], weights=[5.,2.,4.,.55], k=SECTORS))
    for v in fabric.vertices:
        z = v.co.z
        row, idx = divmod(v.index,n)
        d = (idx%segment)/segment
        if z < 3.5:
            hem = min(1., row/3, abs(z-1.55)*6, abs(z-2.5)*5)
            strength,phase,lean = creases[idx//segment]
            across = sin(pi*d)**.5
            # Unequal bias cuts buckle where the strap pulls the foil in.
            fold = .010*sin(phase+z*lean+4.9*d) + .009*sin(phase+.88*z*lean-9.6*d)
            rise = ((.037*strength+fold)*across-.015)*hem
            rise += .005*sin(phase+22.*z+3.*d)*across*hem
            v.co.x += rise*cos(tau*idx/n)
            v.co.y += rise*sin(tau*idx/n)
    for p in fabric.polygons:
        row, idx = divmod(p.index,n)
        zone = 0 if row < 28 else (1 if row < 47 else 2)
        p.material_index = layer[zone][idx//segment]
    fabric.update()


def engine_seal(k, f, index):
    """Insulated flexible closure between heat shield and thrust chamber.

    FMT 14, t=94, shows a full, puckered cuff under the outboard thermal
    shields. Dimensions inside the outer lip are reconstructed. Clip pitch
    follows the gimbal seal on the shared housing. No emitter inside.
    """
    static = index == len(b.F1_XY)-1
    cuff = k.mat('Engine boot','B6B1A5',.67,.33,noise=5.,bump=.004)
    foil = k.mat('Spun foil','DDDBD1',.81,.24,noise=3.,bump=.004)
    under = k.mat('Heat fold','544D47',.48,.48,noise=4.,bump=.006)
    rim = k.mat('Nozzle coupling','847968',.71,.36,noise=1.8,bump=.002)
    # z, radius, mean material, permissible crinkle. The fixed centre takes
    # the shorter, narrower cap with less pleating.
    profile = ((3.035,.70,2,0.), (3.134,.848,3,.016),
               (3.239,.887,2,.008), (3.261,.957,3,.014),
               (3.284,.963,0,.015), (3.381,1.183,0,.039),
               (3.492,1.334,1,.057), (3.595,1.391,0,.045),
               (3.683,1.377,2,.026), (3.725,1.343,0,.052),
               (3.803,1.37,1,.065), (3.964,1.425,0,.037),
               (4.057,1.422,3,.006), (4.081,1.505,1,.004),
               (4.135,1.504,1,0.))
    v, faces, ids, smooth = [], [], [], []
    n = SEAL_PANELS*6
    phase = k.rng.uniform(0.,tau)
    crimp = [k.rng.uniform(.52,.99) for _ in range(SEAL_PANELS)]
    # Each pleat crosses the same number of fasteners. The draw of the
    # stitch and the stain at the fold differ slightly between blankets.
    creases = random.Random(1873 + index)
    folds = [(creases.choice((1,2,2,3)), creases.randint(6,8),
              creases.choice((0,0,1,3))) for _ in range(SEAL_PANELS)]
    for row,(z,r,_,play) in enumerate(profile):
        for j in range(n):
            a = tau*j/n
            lobe = .8*cos(a*SEAL_PANELS) + .52*sin(3*a+phase+row*.48)
            wrinkle = play*crimp[j//6] * (lobe+k.rng.uniform(-.49,.49))
            rad = r + wrinkle
            h = z+play*.51*sin(11*a + .55*row + phase)
            if static:
                rad = r*(1.-.144*_smooth(3.23,3.69,z)) + wrinkle*.4
                h = z + .14*_smooth(3.10,3.44,z)*(1.-_smooth(3.44,4.05,z))
            v.append(xyz(rad,a,h))
            if row>0:
                start = (row-1)*n
                end = start+n
                i = (j+1)%n
                faces.append((start+j,start+i,end+i,end+j))
                mat = profile[row-1][2]
                seam,turn,finish = folds[j//6]
                if 5<=row<=11:
                    if j%6 == seam + int(row>turn):
                        mat = 2 if row<turn else 3
                    elif row in (7,11) and j%6>seam:
                        mat = finish
                    elif row==9 and finish!=3 and j%6<seam:
                        mat = 0
                ids.append(mat)
                smooth.append(row in (5,6,7,8,10,11,12))
    wrap = k.mesh('Fixed blanket' if static else 'Gimbal blanket',v,faces,cuff,f)
    for m in (foil,under,rim):
        wrap.data.materials.append(m)
    wrap.data.polygons.foreach_set('material_index',ids)
    wrap.data.polygons.foreach_set('use_smooth',smooth)


def relief_band(k, f, index, annealed, lip):
    """Interrupted lower jacket termination and the vent recess at the waist."""
    profile = f1_contour(k,f)
    cloth = k.paint('Blanket')
    seal = k.mat('Flexible graphite','292420',.31,.72,noise=5,bump=.001)
    edge = k.mat('Stainless rebound','CBC6B9',.76,.30,noise=4,bump=.002)
    # The rolled edge returns to the exact F-1 exit plane. Dark inside.
    r = b.F1_D/2
    hem = spun(k,'Carbonised nozzle hem',
         [(0,r-.030,0), (0,r+.003,0), (.031,r+.018,1),
          (.071,r+.077,0), (.161,r+.068,0), (.185,r+.044,2),
          (.185,r-.008,0), (.055,r-.020,0)],
         [lip,edge,seal],112,f,replace=k.one('Channel',f))
    for face in hem.data.polygons:
        row, j = divmod(face.index,112)
        if row==2 and (j+3*index)%14 in (0,1,2,3,4,11):
            face.material_index=0
        elif row==3 and (j+2*index)%7==0:
            face.material_index=2
    # The folded return of the lower jacket covers the hot hem. A thin
    # broken line of sky on the outside edge separates the overlapping
    # bells even with the tracker running through a half-frame shutter.
    closure=min(k.group('Strake',f),key=lambda o: abs(.15-o.data.vertices[0].co.z))
    temper = ('A28470','796864','AE998D','B69D7C','8F7772')[index]
    nickel = k.mat('Annealed return '+str(index+1),temper,.39,.43,noise=3.4,bump=.0029)
    t = Patina(nickel)
    t.stain(t.ramp(t.noise(4.,(1.,1.,.42)),.37,.66,.02,.56),'484047',.54)
    fold = spun(k,'Lower jacket binding',
                [(.137,1.883,0),(.155,1.904,1),(.171,1.914,2),
                 (.202,1.914,1),(.240,1.905,1),(.259,1.891,0),(.280,1.861,0)],
                [lip,nickel,edge,seal],112,f,False,replace=closure)
    for face in fold.data.polygons:
        row,j=divmod(face.index,112)
        panel=j//7
        gap=(panel+index*3)%11
        if row in (2,3,4):
            if j%7==0:
                face.material_index=3
            elif gap in (2,3,7) or (gap==8 and row==4):
                face.material_index=0
            elif row==3 and j%7 in (1,6):
                face.material_index=2
    # Two raised, seamed welts with a dark slotted reveal between them.
    rows = [(1.34,.039,0), (1.405,.101,2), (1.454,.113,3),
            (1.48,.094,1), (1.579,.093,1), (1.602,.115,2),
            (1.697,.106,3), (1.728,.048,0)]
    foil = spun(k,'Relief skirt',[(z,_profile(profile,z)+dr,i) for z,dr,i in rows],
                [cloth,seal,annealed,edge],SECTORS*6,f,False)
    for face in foil.data.polygons:
        row, j = divmod(face.index,SECTORS*6)
        if row == 3 and j%6 in (0,5):
            face.material_index = 2
    # The tension clips and ends of the insulation interrupt the dark line.
    yoke = k.mat('Jacket straps','E2DBCA',.65,.31,noise=6,bump=.002)
    v, faces, ids = [], [], []
    for j in range(SECTORS):
        a0 = j*tau/SECTORS
        half = k.rng.uniform(.045,.060)
        phase = k.rng.uniform(-.018,.018)
        base = len(v)
        for row, (h,d) in enumerate(((1.328,.046),(1.45,.13),(1.52,.151),
                                     (1.69,.119),(1.753,.054))):
            r = _profile(profile,h)+d
            for step in (-1,1):
                v.append(xyz(r,a0+step*half,h+phase))
            if row:
                u = base + (row-1)*2
                faces.append((u,u+1,u+3,u+2))
                ids.append(int(row==2 and (j+index)%3!=0))
    straps = k.mesh('Overlap buckles', v,faces,yoke,f)
    straps.data.materials.append(annealed)
    straps.data.polygons.foreach_set('material_index', ids)


def insulated_ducts(k, f):
    """Two insulated downcomers end at the circumferential manifold.

    Swaged metal ends over a dark slip joint, with narrower bands where
    the runs cross the edge of the engine boot. These take the sky return
    above the lower hem. Indices follow the supplied polyline elbows.
    """
    wrap=k.mat('Manifold foil','BEB19D',.67,.36,noise=6.7,bump=.012)
    dark=k.mat('Flexible coupler','4F433C',.54,.49,noise=4.2,bump=.004)
    bright=k.mat('Clamp','C4BAA6',.66,.31,noise=5.3,bump=.003)
    for line in k.group('Duct',f):
        local_finish(line,wrap)
        pts=[Vector(point.co[:3]) for point in line.data.splines[0].points]
        # No loose ends where the direction changes.
        for seg,u,half,r,mat in ((1,.18,.091,.234,dark),
                                  (1,.32,.028,.244,bright),
                                  (1,.82,.051,.240,bright),
                                  (2,.46,.100,.236,dark),
                                  (2,.32,.021,.243,bright),
                                  (2,.63,.025,.247,bright)):
            a, c = pts[seg:seg+2]
            axis=(c-a).normalized()
            centre=a.lerp(c,u)
            k.rod('Duct collar',centre-axis*half,centre+axis*half,r,mat,f,n=20)
        # The outside of the polyline bend terminates above the throat.
        # Return the last insulated turn into the jacket rather than into air.
        sign = 1 if pts[-1].y > 0 else -1
        a=pts[-1]
        c=Vector((a.x+.037,sign*1.35,1.574))
        k.rod('Manifold entry',a+(pts[-2]-a)*.66,c,.233,dark,f,n=24,r2=.273)
        k.rod('Folded cuff',a.lerp(c,.26),a.lerp(c,.55),.269,bright,f,n=24,r2=.279)


def bore(k):
    """Dark inner film-cooling flutes. Only the last few decimetres show."""
    t = Patina(k.paint('Throat'))
    x,y,z = t.split
    angle = t.math('ARCTAN2',y,x)
    fine = t.math('FRACT',t.product(angle,104/tau))
    relief = t.ramp(t.math('ABSOLUTE',t.math('SUBTRACT',fine,.5)),.24,.46,.0,.77)
    t.stain(t.product(t.ramp(z,.75,.06),relief),'48444A',.41)
    t.stain(t.ramp(t.noise(1.6,(1.,1.,.31)),.31,.62,.09,.62),'1D1817',.69)


def engines(k):
    bore(k)
    for i, at in enumerate(b.F1_XY):
        f = k.one('F1.'+str(i+1))
        assert (f.location - Vector((*at,0.))).length < .001
        lip = k.mat('Exit patina '+str(i+1),HEAT_LIPS[i],.57,.39,noise=3.,bump=.0017)
        tint = Patina(lip)
        # Blotchy annealing in the interrupted band outside the dark bore.
        heat = tint.ramp(tint.noise(1.65+i*.17, (1.,1.,1.3)),.38,.66,.03,.62)
        tint.stain(heat,'272423' if i==4 else '8F7768',.49)
        relief = k.paint('BrightMetal')
        bands = sorted(k.group('Strake',f),key=lambda ob:ob.data.vertices[0].co.z)
        for band in bands:
            z = band.data.vertices[0].co.z
            if z<.16:
                local_finish(band,lip)
            if i<len(RELIEF_STAINS) and 1.52 < z < 1.62:
                relief = k.mat('Heated strap '+str(i+1),RELIEF_STAINS[i],
                               .63,.43,noise=3.6,bump=.0009)
                local_finish(band,relief)
        quilting(k, f, i)
        engine_seal(k, f, i)
        insulated_ducts(k, f)
        relief_band(k, f, i, relief, lip)


def build():
    if b.AFT:
        return
    k = Parts()
    girth_welds(k)
    paint_marks(k)
    barrel(k)
    oxygen(k)
    ice_chips(k)
    intertank(k)
    skirt_fittings(k)
    circumferential_seam(k)
    forward_joint(k)
    pressure_fittings(k)
    checks(k)
    fins(k)
    retrorockets(k)
    heat_shield(k)
    engines(k)
