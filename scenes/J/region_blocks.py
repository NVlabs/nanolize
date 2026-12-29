"""J / BLOCKS. Two tied pairs of timber chocks on the Fort-Lamy apron.

The timber's x is measured from the toe away from the axle. Local y runs
along the grain, positive to starboard. Only the dry rope uses apron coordinates directly.
Nothing is attached to, or depends on finding, the aircraft in the scene.
"""
from math import cos, sin, pi, tau, sqrt, radians, ceil, exp
from random import Random

import bpy
from mathutils import Vector
import base
import shared

# Each four-item tuple is ordered nose fore, nose aft, port fore, port aft.
# The nose line is the lighter replacement. All distances are metres
# except the knot dimensions, which are given in local rope radii.
SEED = 3760617
PAIR_SIZE = 2
PREFIX = 'BLOCKS_'
BUDGET = 24000
ROPE_RADII = (.0120, .0118)
ROPE_SIDES = 12
KNOT_STEPS = 60
# Each knot seats differently against the rolled ferrule.
KNOT_ROLL = (-.31,.133,-.24,.031)
KNOT_TILT = (.075,-.084,.125,-.106)
KNOT_TURN = (.278,.173,.125,.191)
KNOT_DROP = (.857,.864,.919,1.004)  # minimum centreline height in rope radii
LANDINGS = ((-6.9,16.2),(-5.1,17.2),(-5.3,16.5),(-6.2,15.4))
BOLT_STATIONS = (.312, .795)
SOLE_CUTS = (-.257, .018, .135, -.092)   # worn back edge along the timber, m
TAGS = ('N_fore', 'N_aft', 'P_fore', 'P_aft')
SKEW = (.06, -.12, .09, 2.35)       # degrees about z
SIDE_SLIP = (-.031, .012, .008, -.024)
SET_IN = (.0022, .0026, .0036, .0019)
SPLITS = {0: 3, 1: 4, 3: 3}         # corner number, looking into the end grain
FADED = (1, 2)
PULLED = (0, 3)
CAKED = (1, 3)
MUSTARD = ('#C39E4C','#DBA949','#B78E3A','#D39D37')
HEEL_WIDTH = (1.07,1.24,1.12,1.29)
BROW_WIDTH = (.375,.473,.481,.61)
HEEL_HEIGHT = (.23,.31,.29,.37)
BROW_CHIP = (.085,.063,0.,.095)
END_CUT = ((.021,.032),(.029,.037),(.047,.060),(.055,.057))  # drop and run
BAND_PITCH = (.186,.179,.216,.198)
BAND_PHASE = (.283,.145,.164,.266)
# Centre, half-length and depth of a knock on the forward nose chock.
# Measure along the top edge of the heel, starting at the port end.
HEEL_CHIP = (.534,.104,.018)
CHIP_STATIONS = (-1,-.79,-.58,-.38,-.327,-.15,.01,.09,.27,.52,.66,.89,1.)
# Distance along the visible heel of a block where repeated blows have
# scuffed up the lower coat. Slightly eccentric to the tread centrelines.
HEEL_MARKS = ((.044,.064,.158),(-.164,.047,.105),(.028,.059,.153),(-.062,.061,.097))


class Stop:
    """The inner ramp is tangent to the compressed radius at working height."""
    def __init__(self, i):
        self.i, self.tag, self.group = i, TAGS[i], i // PAIR_SIZE
        u, v, span, h = base.CHOCK_SETS[self.group]
        self.span, self.h = span, h
        self.sign = s = 1 if i % 2 else -1
        self.angle = a = radians(SKEW[i])
        self.v = v + SIDE_SLIP[i]
        if self.group == 0:
            axle, self.radius = base.NOSE_AXLES[0], base.NOSE_R
            self.lanes = tuple(p[1] - self.v for p in base.NOSE_AXLES)
        else:
            outer = [p for p in base.MAIN_AXLES if abs(p[1]-v) < .001]
            axle = max(outer, key=lambda p:s*(p[0]-u))
            self.radius = base.MAIN_R
            self.lanes = (axle[1] - self.v,)
        self.pad = .010 if not self.group else .012
        self.toe = .153*h
        # A cross-section through the loaded wheel. At this height
        # the tread has left the contact flat and is circular again.
        self.hit = h*(.536 if not self.group else .554)
        dz = axle[2] - self.hit
        radial = sqrt((self.radius-SET_IN[i])**2 - dz**2)
        self.slope = dz/radial
        self.crest = (h-self.toe)*self.slope
        self.width = self.crest + HEEL_WIDTH[i]*h
        self.profile = [(0,self.pad),(self.width,self.pad),(self.width,HEEL_HEIGHT[i]*h),
                        (self.crest+BROW_WIDTH[i]*h,h),(self.crest,h),(0,self.toe)]
        self.u = axle[0]+s*(radial-(self.hit-self.toe)*self.slope)/cos(a)
        self.eye = (self.width*.510,-span*.5,(.552 if not self.group else .51)*h)

    def point(self, x, y, z):
        a = self.angle
        return Vector((self.u+self.sign*x*cos(a)-y*sin(a),
                       self.v+self.sign*x*sin(a)+y*cos(a), z))


class Part:
    """One static mesh per assembly. Face winding in the unmirrored space."""
    def __init__(self):
        self.verts, self.faces, self.ids, self.smooth, self.wear = [],[],[],[],[]

    def ring(self, pts, wear=None):
        i = len(self.verts)
        self.verts.extend(pts)
        self.wear.extend(wear if wear is not None else [0.]*len(pts))
        return list(range(i,i+len(pts)))

    def face(self, f, mat=0, smooth=False):
        self.faces.append(f)
        self.ids.append(mat)
        self.smooth.append(smooth)

    def join(self, a, b, mat=0, smooth=False, flip=False):
        for j in range(len(a)):
            k = (j+1)%len(a)
            f = (a[j],a[k],b[k],b[j])
            self.face(f[::-1] if flip else f, mat, smooth)

    def emit(self, collection, name, materials, stop=None, wood=False):
        nm = PREFIX+name
        me = bpy.data.meshes.new(nm)
        s = stop.sign if stop else 1
        me.from_pydata([(s*x,y,z) for x,y,z in self.verts],[],
                       [f[::-1] for f in self.faces] if s<0 else self.faces)
        for m in materials:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', self.ids)
        me.polygons.foreach_set('use_smooth', self.smooth)
        if wood:
            co = me.attributes.new(PREFIX+'stock','FLOAT_VECTOR','POINT')
            co.data.foreach_set('vector',[q for p in self.verts for q in p])
            wear = me.attributes.new(PREFIX+'bruises','FLOAT','POINT')
            wear.data.foreach_set('value',self.wear)
        me.update()
        ob = bpy.data.objects.new(nm,me)
        collection.objects.link(ob)
        if stop:
            ob.location = base.at(stop.u,stop.v,base.GROUND_Z)
            ob.rotation_euler = (0,0,base.YAW+stop.angle)
        else:
            ob.rotation_euler = base.ROT
        return ob


class Surface:
    """Local Cycles networks. Position is in metres, paint colours in sRGB."""
    def __init__(self,name,colour,roughness,metal=0):
        m = bpy.data.materials.new(PREFIX+name)
        m.diffuse_color = shared._linear(colour)
        m.use_nodes = True
        self.material, self.tree = m,m.node_tree
        self.bs = self.tree.nodes.get('Principled BSDF')
        self.bs.inputs['Base Color'].default_value = m.diffuse_color
        self.bs.inputs['Roughness'].default_value = roughness
        self.bs.inputs['Metallic'].default_value = metal
        self.bs.inputs['Specular IOR Level'].default_value = .31

    def put(self,a,n,i):
        if isinstance(a,bpy.types.NodeSocket):
            self.tree.links.new(a,n.inputs[i])
        else:
            n.inputs[i].default_value = shared._linear(a) if isinstance(a,str) else a

    def node(self,kind,*values,label=''):
        n = self.tree.nodes.new('ShaderNode'+kind)
        for i,v in enumerate(values):
            self.put(v,n,i)
        n.label = label
        return n

    def attr(self,name,out='Fac'):
        n = self.node('Attribute')
        n.attribute_name = PREFIX+name
        return n.outputs[out]

    def op(self,code,a,b=0.):
        n = self.node('Math',a,b)
        n.operation = code
        return n.outputs[0]

    def mul(self,a,b):
        return self.op('MULTIPLY',a,b)

    def add(self,a,b):
        return self.op('ADD',a,b)

    def vec(self,code,a,b):
        n = self.node('VectorMath',a,b)
        n.operation = code
        return n.outputs[1 if code in ('DOT_PRODUCT','DISTANCE') else 0]

    def noise(self,p,scale,detail=3.,label=''):
        n = self.node('TexNoise',p,label=label)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = .59
        return n.outputs['Fac']

    def mix(self,f,a,b):
        n = self.node('MixRGB',f,a,b)
        return n.outputs[0]

    def fit(self,a,x0,x1,y0=0.,y1=1.,label=''):
        n = self.node('MapRange',a,x0,x1,y0,y1,label=label)
        n.clamp = True
        return n.outputs[0]

    def done(self,colour,rough,relief,depth,strength=.30,powder=None):
        bump = self.node('Bump')
        self.put(relief,bump,'Height')
        bump.inputs['Strength'].default_value = strength
        bump.inputs['Distance'].default_value = depth
        self.put(bump.outputs['Normal'],self.bs,'Normal')
        self.put(colour,self.bs,'Base Color')
        self.put(rough,self.bs,'Roughness')
        if powder is not None:
            # Fine dry mineral dust embedded in oxidised enamel contributes
            # diffuse reflection even on the faces grazed by the low sun.
            coat = self.node('BsdfDiffuse',colour,.76,bump.outputs['Normal'])
            mix = self.node('MixShader',powder,self.bs.outputs[0],coat.outputs[0])
            self.put(mix.outputs[0],self.tree.nodes.get('Material Output'),'Surface')
        # Put inputs at left, keep the graph navigable on reopening.
        levels, upstream = {}, {}
        for link in self.tree.links:
            upstream.setdefault(link.to_node,[]).append(link.from_node)
        def place(n,col):
            if levels.get(n,-1)>=col:
                return
            levels[n] = col
            for source in upstream.get(n,()):
                place(source,col+1)
        place(self.tree.nodes.get('Material Output'),0)
        used = {}
        for n,j in levels.items():
            y = used.get(j,0)
            n.location = (430-250*j,-y)
            used[j] = y+(560 if n.type in ('TEX_NOISE','TEX_COORD') else 330)
        return self.material


def tread_scuff(g,d,x,y,z,dots):
    """Curved, broken carbon transfer, centred on each loaded patch."""
    add,mul,op = g.add,g.mul,g.op
    run = [op('ABSOLUTE',add(y,-ctr)) for ctr in d.lanes]
    nearest = op('MINIMUM',*run) if len(run)==2 else run[0]
    half = (.119,.168)[d.group]
    lateral = mul(nearest,1/half)
    arc = add(add(z,-d.hit),mul(.033,mul(lateral,lateral)))
    length = mul(op('ABSOLUTE',arc),1/(.375*d.h))
    patch = op('MAXIMUM',lateral,length)
    transfer = g.fit(add(patch,mul(dots,.69)),1.49,.86,label='Scuffed with the tread')
    inner = g.fit(x,d.crest+.008,d.crest-.02)
    # Less transfer under the two deep circumferential channels.
    groove = g.fit(op('ABSOLUTE',add(lateral,-.596)),.014,.066,.30,.91)
    return mul(mul(transfer,inner),groove)


def thumb(g,d,y,z,grain):
    """A short greasy sweep just below the grip on the forward nose block."""
    a = g.add(z,-d.h*.668)
    b = g.add(g.add(y,d.span*.5-.101),g.mul(.49,a))
    dz,dy = g.mul(a,61.),g.mul(b,19.)
    reach = g.add(g.mul(dz,dz),g.mul(dy,dy))
    return g.fit(g.add(reach,g.mul(grain,3.7)),2.90,1.56,0,.77,label='Thumb, dragged toward the end')


def paint(d):
    """One coat of yellow, black over it. Tread burns affect both layers."""
    g = Surface(d.tag+'_stripes',MUSTARD[d.i],.73)
    g.bs.inputs['Specular IOR Level'].default_value = (.245,.298,.221,.263)[d.i]
    add,mul,op = g.add,g.mul,g.op
    stock = g.attr('stock','Vector')
    x,y,z = g.node('SeparateXYZ',stock).outputs
    edge = g.attr('bruises')
    p = g.vec('ADD',stock,(4.18*d.i,1.98*d.i,2.37))
    cloud = g.noise(p,6.7,3.,'Old oil paint')
    dots = g.noise(p,72,4.,'Fractured edges')
    grain_pos = g.vec('MULTIPLY',p,(1,.102,1.18))
    grain = g.noise(grain_pos,372,3.,'Open grain')
    coarse = g.noise(grain_pos,91,4.,'Splits along the grain')
    weather = add(mul(.48,cloud),add(mul(.31,dots),mul(.21,coarse)))
    # A wandering brush edge. The fore main and aft nose are almost rubbed out.
    pitch = BAND_PITCH[d.i]
    diag = g.vec('DOT_PRODUCT',stock,(1/pitch,.94/pitch,-.80/pitch))
    phase = BAND_PHASE[d.i]
    shift = add(mul(.177,cloud),mul(.059,dots))
    gap = mul(.092,op('SINE',add(mul(y,13.),d.i+1.2)))
    band = op('FRACT',add(add(diag,phase+.29),add(shift,gap)))
    half_width = add(.209,mul(.054,op('SINE',add(mul(y,18.),d.i+1.4))))
    black = g.fit(op('ABSOLUTE',add(band,-.5)),add(half_width,.008),add(half_width,-.008))
    limit = .468 if d.i in FADED else (.565 if d.i==0 else .592)
    erosion = add(weather,mul(edge,.097))
    paint_left = g.fit(erosion,limit+.02,limit-.017,label='Black surviving the abrasion')
    sun = g.fit(add(z,mul(.086,add(cloud,-.5))),.72*d.h,1.01*d.h,0.,.54,label='Chalked upper shoulder')
    base_coat = g.mix(g.fit(cloud,.31,.68,.02,.54),MUSTARD[d.i],'#A66E26')
    coat = g.mix(mul(black,paint_left),base_coat,'#292723')
    faded = g.mix(sun,coat,'#E2C285')
    # A kick low on the back, where an operator drove the block tight.
    lateral, rise, length = HEEL_MARKS[d.i]
    across = mul(add(y,-lateral),1/length)
    delta = add(add(z,-rise),add(mul(across,.015),mul(.007,mul(across,across))))
    impact = add(mul(across,across),mul(51,op('ABSOLUTE',delta)))
    bark = add(mul(.33,dots),mul(.67,coarse))
    score = g.fit(add(impact,mul(4.56,bark)),3.41,2.64,label='Heel knocked in with a boot')
    score = mul(g.fit(x,d.width-.113,d.width-.061),score)
    faded = g.mix(mul(score,.87),faded,'#463428')
    # The heel drags a fan of cement dust up the timber along the impact.
    if d.i==0:
        heel = g.fit(x,d.crest+.022,d.width-.031)
        finger = add(add(delta,.022),mul(.045,add(coarse,-.5)))
        mark = add(mul(across,across),mul(69.,op('ABSOLUTE',finger)))
        powder_track = mul(heel,g.fit(add(mark,mul(.90,dots)),2.18,.99))
        faded = g.mix(mul(powder_track,.72),faded,'#C49D6A')
    # Bare wood where the bevel was crushed, long losses following the cut.
    splits = add(add(mul(coarse,.64),mul(grain,.36)),mul(edge,.30))
    gone = g.fit(splits,.642,.726,label='Paint worn through to timber')
    oak = g.mix(g.fit(grain,.27,.71),'#583C25','#B28150')
    timber = g.mix(gone,faded,oak)
    # Repeated handling scours the exposed end grain back to the old
    # chalky yellow coat. Keep the lost chips in the cut timber.
    end = g.fit(y,-d.span*.5+.050,-d.span*.5+.006)
    end_wear = g.fit(add(z,mul(.147,add(weather,-.5))),.016,d.h*.82,.36,.93)
    chalk = mul(end,mul(end_wear,g.fit(gone,.2,1.,1.,.047)))
    # Most of the last black band was scoured through on the end grain.
    black_end = mul(mul(black,paint_left),g.fit(add(coarse,mul(weather,.50)),.66,.87,.93,.24))
    undercoat = g.mix(black_end,'#F9CE76','#644D32')
    timber = g.mix(chalk,timber,undercoat)
    rub = tread_scuff(g,d,x,y,z,dots)
    timber = g.mix(rub,timber,'#2E2522')
    dirt = g.fit(add(z,mul(.043,weather)),.066,.031,0.,.83 if d.i in CAKED else .58,
                 label='Darkening at ground contact')
    timber = g.mix(dirt,timber,'#584537')
    rough = add(g.fit(weather,.34,.67,.643,.85),add(mul(dirt,.135),mul(rub,-.193)))
    rough = add(rough,mul(score,-.108))
    # Handling smooths the grain above the bored eye.
    rough = add(rough,mul(chalk,-.186))
    if d.i==0:
        grease = mul(g.fit(x,d.crest,d.crest+.036),thumb(g,d,y,z,coarse))
        timber = g.mix(grease,timber,'#3C3023')
        rough = add(rough,mul(grease,-.19))
    relief = add(add(mul(grain,.77),mul(coarse,.31)),add(mul(gone,-.47),mul(score,-.25)))
    powder = g.fit(weather,.33,.71,.29,.73) if d.i in FADED else g.fit(weather,.35,.64,.075,.46)
    if d.i==0:
        # The black paint has chalked first. The boot also grinds a
        # broader patch of dull dust into the sloping heel below the lip.
        powder = add(powder,mul(mul(paint_left,black),.31))
        matt = mul(heel,g.fit(add(z,mul(add(cloud,-.5),.085)),.136,.080,.20,.77))
        # A harder scrape exposes a glossier stroke under that film.
        matt = mul(matt,add(1.,mul(-.74,powder_track)))
        powder = add(powder,mul(matt,add(1.,mul(-1.,powder))))
    if d.i==2:
        powder = g.fit(weather,.32,.68,.55,.83)
    return g.done(timber,rough,relief,.0013,.41,powder)


def metal(name,dark,light,metallic):
    g = Surface(name,dark,.61,metallic)
    g.bs.inputs['Specular IOR Level'].default_value = .42
    p = g.node('NewGeometry').outputs['Position']
    spots = g.noise(p,131,4.,'Pitted, dark steel')
    rough = g.fit(spots,.21,.76,.33,.66)
    return g.done(g.mix(g.fit(spots,.29,.71),light,dark),rough,spots,.00054)


def sole(caked):
    g = Surface('red_clay' if caked else 'rubber','#332D28',.82)
    p = g.node('NewGeometry').outputs['Position']
    z = g.node('SeparateXYZ',p).outputs['Z']
    crumb = g.noise(p,272,3.5)
    rubbed = g.noise(p,41,3.5)
    dirt = g.add(g.add(g.mul(crumb,.36),g.mul(rubbed,.64)),g.mul(-13,z))
    powder = g.fit(dirt,.38 if caked else .535,.547 if caked else .666)
    tint = g.mix(powder,'#302B28','#80664B')
    return g.done(tint,g.fit(crumb,.21,.74,.71,.93),crumb,.00088,.39,.55)


def hemp(new):
    g = Surface('replacement' if new else 'hemp','#93744E',.82)
    p = g.node('NewGeometry').outputs['Position']
    fibre = g.noise(p,684,2.5,'Hemp fibre')
    cloud = g.noise(p,32,3.)
    phase = g.attr('lay')
    body = g.op('COSINE',phase)
    valley = g.fit(body,-.31,-.95,label='Groove between strands')
    yarn = g.op('COSINE',g.add(g.mul(phase,6.),g.mul(fibre,4.2)))
    relief = g.add(g.add(body,g.mul(yarn,.19)),g.mul(fibre,1.69))
    dust = g.fit(g.add(cloud,g.mul(fibre,.57)),.53,1.04)
    rope = g.mix(dust,'#C99E61' if new else '#68533C','#F2D9AF' if new else '#B69D7D')
    tint = g.mix(g.mul(valley,.69),rope,'#54432C' if new else '#3C2F25')
    if new:
        # Broad grubby lengths where the rope has dragged on the slab.
        drag = g.noise(p,3.46,2.,'Dirt ground into the fibres')
        grime = g.fit(drag,.50,.65,.0,.72)
        tint = g.mix(grime,tint,'#65422A')
    g.bs.inputs['Sheen Weight'].default_value = .33 if new else .23
    g.bs.inputs['Sheen Roughness'].default_value = .75
    g.bs.inputs['Sheen Tint'].default_value = shared._linear('#EDDCBA' if new else '#CEB89A')
    return g.done(tint,g.fit(fibre,.1,.86,.74,.93),relief,.0009,.49)


def contour(profile, corners):
    """Roundovers and a few stations either side of each arris."""
    edges = []
    for j,(x,z) in enumerate(profile):
        def approach(q):
            r = corners[j]/sqrt((x-q[0])**2+(z-q[1])**2)
            return x+r*(q[0]-x), z+r*(q[1]-z)
        edges.append((approach(profile[j-1]),approach(profile[(j+1)%len(profile)])))
    pts = []
    for j,(x,z) in enumerate(profile):
        l,r = edges[j]
        for t in (0,.33,.67,1.):
            pts.append(((1-t)**2*l[0]+2*t*(1-t)*x+t*t*r[0],
                        (1-t)**2*l[1]+2*t*(1-t)*z+t*t*r[1],j,.36+.24*sin(t*pi)))
        a,b = edges[(j+1)%len(edges)][0]
        dist = sqrt((a-r[0])**2+(b-r[1])**2)
        if dist>.045:
            cuts = (.014/dist,.5,1-.029/dist,1-.014/dist) if j==2 else (.014/dist,.5,1-.014/dist)
            for t in cuts:
                pts.append((r[0]+(a-r[0])*t,r[1]+(b-r[1])*t,-1,0.))
    return pts


def timber(col,d):
    m = Part()
    rng = Random(SEED+d.i)
    shape = contour(d.profile,(.003,.005,.010,.012,.009,.005))
    w,h,L = d.width,d.h,d.span
    prev = None
    # Along-grain losses stay continuous through successive sections.
    offsets = [rng.uniform(.48,1.13) for _ in shape]
    # Flat end faces continue to a narrow highlight past the battered arris.
    stations = [(0,.032),(0,.006),(.0015,.0028),(.005,.0006),(.012,0),
                (.019,0),(.031,0),(.044,0),(.066,0),(.108,0),
                (.265*L,0),(.47*L,0),(.718*L,0),(.86*L,0),
                (L-.047,0),(L-.012,0),
                (L-.005,.0005),(L-.001,.003),(L,.005),(L,.018)]
    mid,reach,depth = HEEL_CHIP
    if d.i == 0:
        stations.extend((mid+reach*t,0) for t in CHIP_STATIONS)
        stations.sort(key=lambda station: station[0])  # inner ring first at the near end
    for dist,trim in stations:
        pts, wear = [],[]
        for j,(x,z,corner,aged) in enumerate(shape):
            chip = 0.
            if corner==SPLITS.get(d.i) and trim<.011:
                chip = max(0,1-dist/(BROW_CHIP[d.i]*offsets[j]))
            loss = chip*(.017*offsets[j]+rng.uniform(-.001,.001))
            if corner==3 and trim==0.:
                # The crest gets knocked about. The face on the tyre stays true.
                loss += .0026*rng.random()
            X = x + (1-2*x/w)*(trim+.72*loss)
            Z = z + (1-2*z/h)*(trim+loss)
            # Cut the exposed top of the end back with an adze. The
            # ferrule still seats on a flat and the bearing stays true.
            if dist<.066:
                drop,run = END_CUT[d.i]
                plane = h-drop*(1.-dist/run)+(.5-x/w)*.018
                depth_out = max(0.,Z-plane)
                Z -= .91*depth_out*min(1.,(.066-dist)/.018)
            if d.i==0 and abs(dist-mid)<reach:
                # Cut only the exposed shoulder. Leave the tyre land intact.
                t = (dist-mid)/reach
                out = x-(d.crest+BROW_WIDTH[d.i]*h)
                bite = max(0.,1.-abs(t+.08))**.73
                bite *= .96+.10*sin(18*t+out*45)+.09*cos(43*t)
                plane = h-.28*out-depth*bite
                cut = max(0.,z-plane)
                Z -= .88*cut
                X -= .37*cut
                chip += cut/depth*1.2
            pts.append((X,dist-L*.5,Z))
            bruise = min(1.,max(trim*118,aged*rng.uniform(.47,1.26)) + chip*1.45)
            wear.append(bruise if trim<.011 else 0.)
        ring = m.ring(pts,wear)
        if prev is None:
            m.face(ring)
        else:
            m.join(prev,ring,flip=True)
        prev = ring
    m.face(prev[::-1])
    m.emit(col,d.tag+'_hardwood',[paint(d)],d,wood=True)


def tread(col,d,materials):
    """A compressed shoe with rolled edges. Strongest squeeze under the treads."""
    m = Part()
    w,h = d.width,d.pad
    a = d.span*.5-.008
    rng = Random(SEED+43+d.i)
    # At each long edge, give way where the sole has been dragged,
    # push out where there is load. The whole bottom sits just into the pad.
    wear = []
    for j in range(1,32):
        y = (a-.021)*(j/16-1.)
        nip = .008*exp(-((y-SOLE_CUTS[d.i])/.033)**2)
        spread = .004*sum(exp(-((y-t)/.107)**2) for t in d.lanes)
        wear.append((y,spread-nip+rng.uniform(-.0015,.0015)))
    prev = None
    for z,inset in ((-.001,.006),(.001,.003),(.0036,.0018),
                    (.006,.0026),(.008,.004),(h+.0008,.007)):
        b = a-.6*inset
        e = inset+.011
        pressure = sin(pi*(z+.001)/(h+.002))
        pts = [(inset,-b+.01,z),(e,-b,z)]
        for t in (.15,.37,.50,.74,.86):
            lip = pressure*(.0016*sin(11*t+d.i*4.1)+.0021)
            pts.append((w*t,-b-lip,z))
        pts.extend([(w-e,-b,z),(w-inset-.0018,-b+.01,z)])
        pts.extend((w-inset-.0018+pressure*.42*wear_x,y,z) for y,wear_x in wear)
        pts.extend([(w-inset-.0018,b-.01,z),(w-e,b,z),(e,b,z),(inset,b-.01,z)])
        pts.extend((inset-pressure*wear_x*.67,y,z) for y,wear_x in reversed(wear))
        ring = m.ring(pts)
        if prev is None:
            m.face(ring[::-1])
        else:
            m.join(prev,ring)
        prev = ring
    m.face(prev)
    material = materials['caked' if d.i in CAKED else 'rubber']
    m.emit(col,d.tag+'_sole',[material],d)


def lathe(m,x,y,z,sgn,section,mat,sides=16,clock=0.,solid=True,smooth=True):
    """Section of rolled steel: (radius, distance out from cheek)."""
    first = prev = None
    for r,t in section:
        ring = m.ring([(x+r*cos(clock+tau*j/sides),y+sgn*t,
                        z+r*sin(clock+tau*j/sides)) for j in range(sides)])
        if prev is None:
            first = ring
        else:
            m.join(prev,ring,mat,smooth,sgn>0)
        prev = ring
    if solid:
        m.face(first[::-1] if sgn<0 else first, mat)
        m.face(prev if sgn<0 else prev[::-1], mat)
    else:
        m.join(prev,first,mat,smooth,sgn>0)


def through_bolt(m,d,u,clock):
    x,z = d.width*u,d.h*.256
    length = d.span*.5+.0036
    lathe(m,x,0,z,-1,[(.006,-length),(.006,length)],1,8)
    for s in (-1,1):
        y = s*d.span/2
        lathe(m,x,y,z,s,[(.0178,-.0007),(.0178,.0024),(.0166,.0035),(.007,.0035),
                          (.007,-.0007)],0,14,solid=False)
        lathe(m,x,y,z,s,[(.010,.0031),(.0117,.0041),(.0117,.010),(.010,.0112)],
              1,6,clock,True,False)
        if s<0:
            lathe(m,x,y,z,s,[(.006,.011),(.006,.014),(.005,.015)],0,10)


def ferrule(m,d):
    x,y,z = d.eye
    r = ROPE_RADII[d.group]
    lathe(m,x,y,z,-1,[(2.13*r,-.001),(2.13*r,.003),(1.92*r,.006),
                      (1.46*r,.007),(1.22*r,.004),(1.21*r,-.001)],0,20,solid=False)
    lathe(m,x,y,z,-1,[(1.24*r,-.001),(1.24*r,.001)],2,16)


def fittings(col,d,materials):
    m = Part()
    rng = Random(SEED+120+d.i)
    for u in BOLT_STATIONS:
        through_bolt(m,d,u,rng.random()*pi)
    ferrule(m,d)
    m.emit(col,d.tag+'_fittings',[materials[k] for k in ('iron','bolt','rubber')],d)


def bezier(path, b, c, end, step=.009):
    a = path[-1]
    length = (b-a).length+(c-b).length+(end-c).length
    N = max(4,ceil(length/step))
    for j in range(1,N+1):
        t = j/N
        path.append(a*((1-t)**3)+b*(3*t*(1-t)**2)+c*(3*t*t*(1-t))+end*t**3)


def stopper(d, radius):
    """An open overhand bend, dropping from the mouth of the ferrule."""
    r = radius
    pulled = d.i in PULLED
    x,y,z = d.eye
    def local(a,b,c):
        return d.point(x+r*a,y-r*b,z+r*c)
    path = [local(0,-.35,0), local(0,1,0)]
    twist,tip = KNOT_ROLL[d.i],KNOT_TILT[d.i]
    shape = []
    gap = .55
    for j in range(KNOT_STEPS+1):
        t = pi+gap+(tau-2*gap)*j/KNOT_STEPS
        u = cos(t)-2*cos(2*t)
        v = sin(t)+2*sin(2*t)
        h = -sin(3*t)
        # Open a trefoil along its long return. Pull the first and last
        # knots tighter across the bend than along the rope.
        A = (1.34 if pulled else 1.44)*(u+3.55)
        B = -v*(1.70 if pulled else 1.56)
        C = 2.12*h+v*.20
        A,C = (A*cos(twist)-C*sin(twist),A*sin(twist)+C*cos(twist))
        B,C = (B*cos(tip)-C*sin(tip),B*sin(tip)+C*cos(tip))
        shape.append((A,B,C))
    drop = KNOT_DROP[d.i]-z/r-min(q[2] for q in shape)
    # Swing the bends about the eye to keep the nearest nut clear.
    ct,st = cos(KNOT_TURN[d.i]),sin(KNOT_TURN[d.i])
    knot = [local(a*ct-(b+6.55)*st,a*st+(b+6.55)*ct,c+drop) for a,b,c in shape]
    bezier(path,local(0,3.04,-.3),knot[0]-(knot[1]-knot[0])*3.79,knot[0],.004)
    path.extend(knot[1:])
    # Settle immediately after the knot. The tangent on landing is horizontal.
    landing = local(*LANDINGS[d.i],0)
    landing.z = .846*r
    elbow = path[-1]+(path[-1]-path[-2])*5.5
    elbow.z = max(landing.z,elbow.z)
    bezier(path,elbow,landing+Vector((d.sign*.028,.036,0)),landing,.0055)
    return path


def ride_over(line,turn,radius):
    """Support the returning part of the coil on the rope it crosses."""
    # The rope on the ground is compressed. Draw the upper part
    # over the crowns of its strands, settling back over about 15 cm.
    rise = 1.89*radius
    line[turn].z += rise
    for step in (-1,1):
        dist = 0.
        i = turn
        while 0 <= i+step < len(line):
            dist += (line[i+step]-line[i]).xy.length
            t = dist/(12.3*radius)
            if t>=1:
                break
            i += step
            line[i].z += .5*rise*(1+cos(pi*t))


def lay_line(a,b,group):
    """Lay of a thrown line around the port side. All handles in apron axes."""
    p,q = a[-1],b[-1]
    z = p.z
    def pt(t,out):
        return Vector((p.x+(q.x-p.x)*t,p.y+(q.y-p.y)*t-out,z))
    line = list(a)
    if not group:
        # The newer line still holds a single turn of its old coil.
        bezier(line,pt(.061,.054),pt(.118,.082),pt(.154,.131))
        bezier(line,pt(.296,.324),pt(.096,.460),pt(-.116,.396))
        bezier(line,pt(-.383,.315),pt(-.194,.126),pt(.154,.131))
        turn = len(line)-1
        bezier(line,pt(.464,.137),pt(.81,.261),q)
    else:
        bezier(line,pt(.033,.143),pt(.069,.237),pt(.132,.261))
        bezier(line,pt(.20,.288),pt(.286,.018),pt(.361,.089))
        bezier(line,pt(.453,.176),pt(.399,1.023),pt(.497,1.098))
        bezier(line,pt(.612,1.186),pt(.561,.595),pt(.724,.496))
        bezier(line,pt(.867,.409),pt(.943,.200),q)
    # Slight kinks left by coiling. Endpoints stay fixed at the bottom of
    # the hanging sections. No springs, cache or live solver on the farm.
    length = 0.
    route = line[len(a)-1:]
    for j in range(1,len(route)-1):
        v = route[j+1]-route[j-1]
        length += v.length*.5
        lateral = Vector((-v.y,v.x,0.)).normalized()
        grain = .0059*sin(14.1*length)+.0031*sin(26.5*length+1.7)+.0014*sin(44.7*length)
        line[j+len(a)-1] = route[j]+lateral*(grain*sin(pi*j/(len(route)-1)))
    if not group:
        ride_over(line,turn,ROPE_RADII[group])
    line.extend(b[-2::-1])
    return line


def line_mesh(path,r):
    """A lightly flattened three-strand cable, parallel-transported along path."""
    m = Part()
    prev, distance = None, 0.
    m.phase = []
    ex = Vector((1,0,0))
    for i,p in enumerate(path):
        tangent = (path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
        ex = (ex-tangent*ex.dot(tangent)).normalized()
        ey = tangent.cross(ex)
        if i:
            distance += (p-path[i-1]).length
        pts = []
        twist_rate = tau*distance/(4.80*r)+.37*sin(16.3*distance)+.155*sin(37.4*distance)
        size = r*(1+.023*cos(25.51*distance)-.017*sin(47.03*distance))
        for k in range(ROPE_SIDES):
            phi = k*tau/ROPE_SIDES
            twist = 3*phi-twist_rate
            m.phase.append(twist)
            rr = size*(.94+.105*cos(twist))
            v = p+(ex*cos(phi)+ey*sin(phi))*rr
            v.z = max(v.z,-.00065)
            pts.append(tuple(v))
        ring = m.ring(pts)
        if prev is None:
            m.face(ring[::-1])
        else:
            m.join(prev,ring,smooth=True)
        prev = ring
    m.face(prev)
    return m


def rope(col,pair,materials):
    g = pair[0].group
    r = ROPE_RADII[g]
    line = lay_line(*(stopper(d,r) for d in pair),g)
    m = line_mesh(line,r)
    ob = m.emit(col,('N_new_hemp','P_old_hemp')[g],[materials[('new','old')[g]]])

    # Continuous angular coordinate across the last quad of each ring.
    mesh = ob.data
    lay = mesh.attributes.new(PREFIX+'lay','FLOAT','CORNER')
    values = []
    for f in mesh.polygons:
        wraps = len(f.vertices)==4 and f.vertices[0]%ROPE_SIDES==ROPE_SIDES-1
        values.extend(m.phase[k]+(3*tau if wraps and k%ROPE_SIDES==0 else 0.) for k in f.vertices)
    lay.data.foreach_set('value',values)


def build():
    """Author both sets at rest. All geometry is static and independent of the jet."""
    col = bpy.data.collections.new('BLOCKS')
    bpy.context.scene.collection.children.link(col)
    materials = {
        'iron': metal('washer','#685546','#C8C3AE',.55),
        'bolt': metal('phosphated','#393332','#8A847C',.69),
        'rubber': sole(False),
        'caked': sole(True),
        'new': hemp(True),
        'old': hemp(False),
    }
    stops = [Stop(i) for i in range(len(TAGS))]
    for d in stops:
        timber(col,d)
        tread(col,d,materials)
        fittings(col,d,materials)
    for i in range(0,len(stops),PAIR_SIZE):
        rope(col,stops[i:i+PAIR_SIZE],materials)
    count = sum(len(o.data.polygons) for o in col.objects)
    if count>BUDGET:
        print('BLOCKS over budget:',count)
