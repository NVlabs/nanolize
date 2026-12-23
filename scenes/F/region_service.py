"""Columbia / CSM-107, service module.  Metres in BASE_SM (identity under
base.CSM).  Angles increase from the -Y hatch side towards +X.  No animation
here: the shared flight keys carry the entire assembly, including the jets.

The factory supplies the drum, 6 x 3 skins, radiator banks, quads and artwork.
Keep all pivots and put each set of fittings in its own parent frame.  S2
looks in at 126 degrees, S4 at 322-347 degrees in the selected camera paths.
References: S69-32370, AS11-37-5444/5, AS15-88-11963 (finish only).
Small fastenings, coating breaks and heat shields are reconstructions.
"""
import math
import random
import re
from math import cos, sin, tau, pi, radians as rad
import bmesh
from mathutils import Vector as V
import base
import shared

SEED = 69107
R = base.CM_RADIUS
AFT, DECK, JOINT = base.SM_Z
PLIES = 3                 # satin sheets per sector
SECTORS = (50, 70, 60) * 2
POWER = 8
FAIRINGS = 8
CELLS = 5                 # ridges per power radiator
BANKS = (rad(80), rad(260))
TUBES = 7                 # tubes per cabin bank
EDGE_SCREWS = 23          # per half edge
RING_STEPS = 288
QUADS = 'ABCD'
ENGINES = 4
RETAINERS = 3             # groups along each of the 8 taped borders
SEAL_WIDTHS = (.008, .010, .013, .009, .0115, .007)
GRAIN = {(1,0): 'satin', (2,2): 'drawn', (3,1): 'satin', (4,0): 'bright',
         (4,1): 'soft', (6,2): 'rolled'}
REPLACEMENTS = (2, 6)
MASKED_COVERS = (2, 7)          # partial strips at latch and hinge
TURNED_STOCK = {'clad': .175, 'etched': .057, 'drawn': .006,
                'rolled': -.032, 'bright': .235, 'satin': -.016,
                'soft': .135}   # turns from the drum axis
CAPS = ((0,1), (0,5), (1,6))
RIPPLE = (4, 5, 6)
LATCH_FIELDS = (2, 23, 30, 51)     # stiffener stations, out of 56
STIFFENER_STEP = tau/56
APRON_STEPS = 22
STAGGERED = 33                    # under each flag
HOT_COLLARS = (('B',0), ('D',1))
X, Y, Z = base.X, base.Y, base.Z


def point(a, r, z):
    return V((r*sin(a), -r*cos(a), z))


def out(a):
    return point(a, 1, 0)


def lookup(col):
    # Keep the order in which each family was made in shared.columbia().
    families = {}
    for ob in sorted(col.objects, key=lambda o: o.name):
        if 'factory' in ob:
            key = re.sub(r'\.\d+$', '', ob['factory'][4:])
            families.setdefault(key, []).append(ob)
    return families


def finish(ob, m):
    ob.data.materials[0] = m


def panels(k):
    """Rolling direction, shallow sheet waviness and varying anodize depth.
    Use physical object coordinates, all fields travel with the barrel."""
    stock = {}
    for label, color, metal, gloss, stretch, anis in (
        ('clad',   'BFCCCE', .745, .365, 1.0, .78),
        ('etched', '9AAAB1', .815, .431, .81, .59),
        ('drawn',  'BBC6CA', .81, .353, .46, .84),
        ('rolled', 'D6E1E5', .82, .358, 1.17, .64),
        ('bright', 'C8D5D8', .69, .390, .77, .72),
        ('satin',  'B8C8CB', .788, .398, .68, .78),
        ('soft',   'B0BABD', .725, .427, .93, .58),
    ):
        m = stock[label] = k.mat('Alclad' if label=='clad' else 'Alclad '+label, color, metal, gloss)
        tree = m.node_tree
        make, link = tree.nodes.new, tree.links.new
        p = tree.nodes['Principled BSDF']
        p.inputs['Anisotropic'].default_value = anis
        p.inputs['Anisotropic Rotation'].default_value = TURNED_STOCK[label] % 1.
        axial = make('ShaderNodeVectorTransform')
        axial.vector_type = 'VECTOR'
        axial.convert_from = 'OBJECT'
        axial.convert_to = 'WORLD'
        axial.inputs[0].default_value = (0, 0, 1)
        axial.location = (-390,-370)
        link(axial.outputs[0],p.inputs['Tangent'])
        tex = make('ShaderNodeTexCoord')
        tex.location = (-1260,180)

        # Align the faint draw marks with each sheet. The sector arcs
        # are in the same coordinate frame, so change the die angle at
        # the joints to keep the streaks from crossing an actual seam.
        sample = tex.outputs['Object']
        if label in ('etched','drawn','rolled','satin','soft'):
            die = make('ShaderNodeVectorRotate')
            die.rotation_type = 'Y_AXIS' if label in ('soft','rolled') else 'X_AXIS'
            die.inputs['Angle'].default_value = rad(
                {'etched': 12, 'drawn': -16, 'rolled': 18, 'satin': -9, 'soft': 14}[label])
            die.location = (-1275,730)
            link(sample,die.inputs['Vector'])
            sample = die.outputs['Vector']

        def streak(scale, zscale, y):
            stretch = make('ShaderNodeVectorMath')
            stretch.operation = 'MULTIPLY'
            stretch.inputs[1].default_value = (1,1,zscale)
            stretch.location = (-1040,y)
            link(sample,stretch.inputs[0])
            n = make('ShaderNodeTexNoise')
            n.inputs['Scale'].default_value = scale
            n.inputs['Detail'].default_value = 2.4
            n.inputs['Roughness'].default_value = .48
            n.location = (-835,y)
            link(stretch.outputs[0], n.inputs[0])
            return n.outputs[0]

        scour = streak(10.8, 6.15*stretch, 370)
        buckle = streak(2.0, .60*stretch, -20)
        temper = streak(5.2, 4.5*stretch, 770)
        # The long marks only lift or lower value with the grain. Keep
        # albedo almost fixed so the grazing light is doing the work.
        wash = make('ShaderNodeValToRGB')
        wash.location = (-446,639)
        # Broad, faint variations in the oxide under the brush marks.
        # Bring the dull side of each sheet back towards the show's Dural.
        for stop,value in zip(wash.color_ramp.elements, (.773,1.215)):
            col = m.diffuse_color if value>1. else tuple(
                .68*c+.32*d for c,d in zip(m.diffuse_color, shared._rgba(shared.DURAL)))
            stop.color = tuple(min(.94,c*value) for c in col[:3]) + (1.,)
        link(temper,wash.inputs[0])
        link(wash.outputs[0],p.inputs['Base Color'])
        shade = make('ShaderNodeMapRange')
        shade.inputs[3].default_value = gloss-(.054 if label=='rolled' else .078)
        shade.inputs[4].default_value = gloss+(.054 if label=='rolled' else .078)
        shade.location = (-510,390)
        link(scour,shade.inputs[0])
        # The cloth wiped an uneven narrow path around the bonded edges.
        edge = make('ShaderNodeAttribute')
        edge.attribute_name = 'SERVICE_edge_polish'
        edge.location = (-518,137)
        polish = make('ShaderNodeMath')
        polish.operation = 'SUBTRACT'
        polish.location = (-216,348)
        link(shade.outputs[0],polish.inputs[0])
        link(edge.outputs['Fac'],polish.inputs[1])
        link(polish.outputs[0],p.inputs['Roughness'])
        b = make('ShaderNodeBump')
        b.inputs['Strength'].default_value = .75
        b.inputs['Distance'].default_value = .0033
        b.location = (-420,-90)
        link(buckle,b.inputs['Height'])
        link(b.outputs[0],p.inputs['Normal'])
    return stock


def finishes(k):
    m = panels(k)
    m.update({
        'frost': k.mat('Silicate', 'EBEBE4', .075, .39, noise=27, bump=.00009),
        'tape': k.mat('Ceramic tape', shared.PORCELAIN, .19, .395, noise=92, bump=.00007),
        'cap': k.mat('Edge coating', 'B1BAB8', .48, .41, noise=24),
        'cold': k.mat('Refitted panel', '8DA2AC', .75, .382, noise=41, bump=.00015),
        'bracket': k.mat('Dull clip', '979D9C', .65, .44, noise=46),
        'brightEdge': k.mat('Bare edges', 'DDDCD4', .84, .25, noise=59),
        'scuff': k.mat('Burnished witness', 'C8C8BD', .87, .18, noise=36, bump=.00012),
        'seal': k.mat('Joint compound', '505458', .25, .48, noise=49),
        'dark': k.mat('Lock recess', '303237', .39, .45),
        'head': k.mat('Cadmium', 'B0ADA0', .72, .29),
        'heat': k.mat('Drawn columbium', 'C4BFB9', .81, .286, noise=32, bump=.000075),
        'rim': k.mat('Swaged rim','E3E0D5',.56,.298,noise=19,bump=.00011),
        'throat': k.mat('Inner flare','736862',.61,.453,noise=24,bump=.00019),
        'liner': k.mat('Heat shield flange','DFDBCC',.31,.427,noise=12,bump=.00024),
        'return': k.mat('Clamped skirt','696765',.72,.345,noise=17,bump=.00026),
        'oxide': k.mat('Conversion coating','636366',.837,.267,noise=16,bump=.00025),
        'screen': k.mat('Heat shield sheet','929698',.84,.338,noise=9,bump=.00064),
        'screen2': k.mat('Heat shield sheet warm','9B9991',.835,.36,noise=11,bump=.00046),
        'straw': k.mat('Oxide tint', '977455', .66, .36, noise=21, bump=.00018),
        'warm': k.mat('Chem film', 'C8BBA5', .71, .374, noise=8, bump=.00031),
        'tin': k.mat('Stamped skin', 'BDC4C8', .73, .34, noise=12, bump=.00031),
        'hinge': k.mat('Black oxide', '45454A', .57, .38, noise=46),
        'pack': k.mat('Pack enamel', shared.PORCELAIN, .045, .33, noise=24, bump=.00021),
        'boot': k.mat('Thermal boot', 'D5D3CC', .19, .52, noise=18, bump=.0014),
        'glaze': k.mat('Radiant face', 'E5E7E2', .17, .296, noise=26, bump=.00008),
        'fold': k.mat('Radiator fold', 'ABB4B5', .68, .316, noise=14, bump=.00022),
        'shoe': k.mat('Turned backing', '777F83', .77, .34, noise=25, bump=.00024),
        'ceramic': k.mat('Baked silicate', 'E3DFCF', .135, .395, noise=18, bump=.00012),
        'clip': k.mat('Anodized tabs', '878981', .67, .378, noise=27, bump=.00021),
        'flange': k.mat('Etched fin', 'CED4D3', .48, .33, noise=12, bump=.00015),
        'land': k.mat('Bright rolled land', 'E0E7E7', .88, .218, noise=26, bump=.00010),
        'nickel': k.mat('Lapped bands', 'CED2D3', .86, .254, noise=36, bump=.00008),
        'weld': k.mat('Weld shadow', '615951', .73, .33, noise=68),
    })
    for label in ('tin','cap','brightEdge','glaze','nickel','tape','fold','land','heat','rim'):
        mat = m[label]
        limits = next(n for n in mat.node_tree.nodes if n.type=='MAP_RANGE')
        limits.inputs[3].default_value = mat.roughness-.067
        limits.inputs[4].default_value = mat.roughness+.067
    # Two collars retain a small wash of colour from brazing.
    tint = m['straw'].node_tree
    color = tint.nodes.new('ShaderNodeValToRGB')
    color.location = (-330,455)
    ramp = color.color_ramp
    ramp.elements[0].position = .24
    ramp.elements[0].color = shared._rgba('595660')
    ramp.elements[1].position = .73
    ramp.elements[1].color = shared._rgba('B69C75')
    ramp.elements.new(.45).color = shared._rgba('886C58')
    tex = next(n for n in tint.nodes if n.type=='TEX_NOISE')
    tint.links.new(tex.outputs[0],color.inputs['Fac'])
    tint.links.new(color.outputs[0],tint.nodes['Principled BSDF'].inputs['Base Color'])
    return m


class Fittings:
    """One mesh batch per family. Coordinates in its parent frame.
    For a turned part, stations are (axial distance, radius), root to tip.
    Finish can be a material per interval. End faces are flat."""
    def __init__(self):
        self.verts, self.faces, self.index, self.smooth, self.mats = [], [], [], [], []

    def face(self, ids, mat, smooth=False):
        self.faces.append(tuple(ids))
        if mat not in self.mats:
            self.mats.append(mat)
        self.index.append(self.mats.index(mat))
        self.smooth.append(smooth)

    def turn(self, center, axis, profile, finish, n=12, cap=True, smooth=True):
        a = V(axis).normalized()
        left = a.cross(X if abs(a.x)<.82 else Y).normalized()
        up = a.cross(left)
        circle = [left*cos(i*tau/n) + up*sin(i*tau/n) for i in range(n)]
        start = len(self.verts)
        for j, (z, r) in enumerate(profile):
            c = V(center) + a*z
            self.verts.extend(c + d*r for d in circle)
            if not j:
                continue
            m = finish[j-1] if isinstance(finish,(list,tuple)) else finish
            b = start+(j-1)*n
            for i in range(n):
                v, w = b+i, b+(i+1)%n
                self.face((v,w,w+n,v+n),m,smooth and n>7)
        if cap:
            self.face(range(b+n,b+2*n),cap if cap is not True else m)

    def pin(self, center, axis, radius, metal, height=.004, n=6):
        self.turn(center, axis, ((-.002,radius),(height,radius*.87)), metal,n)

    def strip(self, a, width, z0, z1, bottom, top, mat, steps=None):
        # Open back, closed returns. width along the skin, in metres.
        n = steps or max(1, math.ceil(width/.049))
        b = len(self.verts)
        for z,r in ((z0,bottom),(z0,top),(z1,top),(z1,bottom)):
            self.verts.extend(point(a+(i/n-.5)*width/top,r,z) for i in range(n+1))
        for j in range(3):
            for i in range(n):
                s = b+j*(n+1)+i
                self.face((s,s+1,s+n+2,s+n+1),mat,j==1)
        self.face((b,b+n+1,b+2*n+2,b+3*n+3),mat)
        self.face((b+4*n+3,b+3*n+2,b+2*n+1,b+n),mat)

    def plate(self, origin, normal, xaxis, w, h, depth, corner, bevel, mat, steps=2):
        """Small stamped plate, rounded plan, bevel on the exposed side."""
        x, z = V(xaxis).normalized(), V(normal).normalized()
        y = z.cross(x).normalized()
        radius = min(corner,w*.49,h*.49)
        facets = 4*(steps+1)
        start = len(self.verts)
        bevel = min(radius*.91,depth*.9,bevel)
        for t, inset in ((0,0),(depth-bevel,0),(depth,bevel)):
            c = V(origin) + z*t
            for i,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                ct = c + x*(u*(w*.5-radius)) + y*(v*(h*.5-radius))
                for j in range(steps+1):
                    a = pi*.5*(i+j/steps)
                    self.verts.append(ct+(x*cos(a)+y*sin(a))*(radius-inset))
        self.face(range(start+facets-1,start-1,-1),mat)
        for i in range(facets):
            a, b = start+i, start+(i+1)%facets
            for j in range(2):
                self.face((a,b,b+facets,a+facets),mat,j==0)
                a,b = a+facets,b+facets
        self.face(range(start+2*facets,start+3*facets),mat)

    def patch(self, a, bottom, top, rows, mat):
        """Curved doubler with variable outline. Rows in drum order are
        (distance along the cylinder, bottom edge Z, top edge Z)."""
        b = len(self.verts)
        for x, z0, z1 in rows:
            angle = a + x/top
            self.verts.extend(point(angle,r,z) for r,z in
                              ((bottom,z0),(top,z0),(top,z1),(bottom,z1)))
        self.face(range(b,b+4),mat)
        for i in range(len(rows)-1):
            for j in range(3):
                v = b+4*i+j
                self.face((v,v+4,v+5,v+1),mat,j==1)
        self.face(range(len(self.verts)-1,len(self.verts)-5,-1),mat)

    def make(self,k,name,parent):
        ob = k.mesh(name,self.verts,self.faces,None,parent)
        me = ob.data
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',self.index)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.set_sharp_from_angle(angle=rad(28))
        return ob


def press_skin(ob, a, width, seed):
    """Shallow pull near the riveted long edges, slight panel bow.
    Clamp to the original surface at both rims. Rise below a millimetre.
    The short angular turns are retained even under the radiator trays."""
    rng = random.Random(seed)
    psi = rng.random()*tau
    buckle = rng.uniform(.00032,.00091)
    skew = rng.uniform(-1.2,1.2)
    n = math.ceil(width*55)
    span = [(i/n-.5)*width for i in range(n+1)]
    lo, hi = .034, DECK-.001
    levels = [lo,.309,1.46,1.513,1.533,1.56]
    levels += [1.596+2.236*j/28 for j in range(29)] + [3.853,3.883,hi]
    verts,faces,polish = [],[],[]
    for j,z in enumerate(levels):
        clamp = min(max(0.,(z-1.49)/.079),max(0.,(hi-z)/.068),1.)
        for i,u in enumerate(span):
            t = i/n
            rim = min(i,n-i)
            w = sin(pi*t)
            # A long shallow indentation under a join. At a couple of
            # millimetres of height this already looks damaged in grazing sun.
            draw = (.00044 if rim==1 else .00009 if rim==2 else 0.)
            draw *= (1+.53*cos(z*19+psi))
            bow = buckle*w*(.69*sin(z*4+psi)+.27*sin(z*7.25+t*3+psi))
            wave = .00029*w*sin(t*11+z*skew+psi)
            h = clamp*(bow+wave-draw)
            if z>3.16:
                h *= .48
            verts.append(point(a+u,R+h,z))
            # A hand's width of rolled stock around the edge. Skip the
            # section under the rear stiffeners and radiator pans.
            mark = (1 if rim==0 else .57 if rim==1 else .21 if rim==2 else 0)
            if 1.51<z<1.6 or 3.83<z<3.9:
                mark = max(mark, .82 if 1.53<z<1.57 or z>3.85 else .32)
            polish.append(mark*(.057+.024*sin(psi+z*12+t*21)) if z>1.48 else 0.)
            if i and j:
                q = len(verts)-n-3
                faces.append((q,q+1,q+n+2,q+n+1))
    smooth = len(faces)
    # Return into the original pressure bay at the open edges.
    row = n+1
    outline = list(range(row))
    outline += [j*row+n for j in range(1,len(levels))]
    outline += [(len(levels)-1)*row+i for i in range(n-1,-1,-1)]
    outline += [j*row for j in range(len(levels)-2,0,-1)]
    base_vertex = len(verts)
    for i,ix in enumerate(outline):
        verts.append(point(a+span[ix%row],R-.014,levels[ix//row]))
        j = (i+1)%len(outline)
        faces.append((ix,base_vertex+i,base_vertex+j,outline[j]))
    me = ob.data
    me.clear_geometry()
    me.from_pydata(verts,[],faces)
    me.update()
    edge = me.attributes.new('SERVICE_edge_polish','FLOAT','POINT')
    edge.data.foreach_set('value',polish+[0.]*len(outline))
    me.polygons.foreach_set('use_smooth',[True]*smooth+[False]*(len(faces)-smooth))
    me.set_sharp_from_angle(angle=rad(26))


def skins(k,sm,stock,m):
    joint = Fittings()
    a = -pi/4
    for i,degrees in enumerate(SECTORS):
        for j,ob in enumerate(stock['Sector %d'%(i+1)]):
            third = rad(degrees)/PLIES
            press_skin(ob,a+(j+.5)*third,third-.0014,SEED+14+i*PLIES+j)
            original = 'etched' if 'Anodized' in ob.data.materials[0].name else 'clad'
            finish(ob, m[GRAIN.get((i+1,j),original)])
        # Bead on the trailing side of each structural join.
        joint.strip(a+.0019,SEAL_WIDTHS[i],.067,DECK-.080,R+.002,R+.0052,m['seal'])
        a += rad(degrees)
    joint.make(k,'Bedding',sm)
    # A mirror of the lunar ground travels across these narrow bands alone.
    for i in (0,2,3,6,7):
        finish(stock['Circumferential splice'][i],m['land' if i in (3,6,7) else 'nickel'])


def form_rings(stock):
    """Replace only the open returns on the existing eight ring strips.
    Keep both edge planes and the OD, with a radius at each corner."""
    n = RING_STEPS
    for ob in stock['Circumferential splice']:
        me = ob.data
        lo = min(v.co.z for v in me.vertices)
        hi = max(v.co.z for v in me.vertices)
        r = max(math.hypot(v.co.x,v.co.y) for v in me.vertices)
        b = min(.0026,(hi-lo)*.11)
        bed = min(R-.003,r-.011) if hi<DECK else R+.004
        stations = ((lo,bed),(lo,r-b),(lo+b,r),(hi-b,r),(hi,r-b),(hi,bed))
        verts = [point(tau*i/n,rr,z) for z,rr in stations for i in range(n)]
        faces = [(j+i,j+(i+1)%n,j+(i+1)%n+n,j+i+n)
                 for j in range(0,len(verts)-n,n) for i in range(n)]
        me.clear_geometry()
        me.from_pydata(verts,[],faces)
        me.update()
        me.polygons.foreach_set('use_smooth',[True]*len(faces))
        me.set_sharp_from_angle(angle=rad(30))


def connect_turnbacks(stock):
    """Join the duplicated edge rows on factory arcs, but keep a sharp
    normal between the face of the panel and the right-angled fold."""
    for label in ('Aft splice','Foil border','Power radiator','Fairing sheet',
                  'Rear stiffener','Access door','Door face','Service hatch',
                  'Flush cover','Panel joint','Axial seam','Splice','Latch','White field'):
        for ob in stock[label]:
            me = ob.data
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.000002)
            bm.to_mesh(me)
            bm.free()
            me.update()
            me.set_sharp_from_angle(angle=rad(30))


def seats(k,sm,stock,m):
    """Root the inherited rivet skirts in the skin. The original stud meshes
    each contain two concentric hexagons per fastener."""
    for name,bed in (('Panel rivets',.006),('Panel fasteners',.009),('Rib ties',.004)):
        for ob in stock[name]:
            for v in ob.data.vertices:
                if v.index%12<6:
                    v.co -= V((v.co.x,v.co.y,0)).normalized()*bed
    # Turned returns under the existing ring flanges. The first closes the
    # open channel *above* the aft shield. The last dies under the CM seal.
    roll = Fittings()
    for z,profile in (
        (AFT,((.021,R-.017),(.004,R-.016),(.002,R-.008),(.003,R+.005),
              (.007,R+.010),(.014,R+.011))),
        (DECK,((-.016,R-.003),(-.009,R+.004),(-.006,R+.009),(.002,R+.019),
               (.029,R+.020),(.036,R+.016),(.044,R+.011),(.056,R+.012))),
        (JOINT,((-.065,R+.015),(-.054,R+.016),(-.042,R+.021),
                (-.017,R+.019),(-.012,R+.013),(-.012,R+.004)))):
        roll.turn((0,0,z),Z,profile,m['tin'],192,False)
    roll.make(k,'Flange returns',sm)


def transfers(k,sm,stock,m):
    """Wrap the shared 361 x 190 mm artwork onto its substrate. Do not
    change any design, spacing, colour, material or developed dimensions."""
    radius = R+.0011
    for ob in stock['National colors']:
        ob.location.y = -radius
    # The two flags are linked. Split the thirteen stripe spans and the
    # canton into short arcs. Keep the original fifty stars intact.
    def wrap(v):
        a = v.x/radius
        r = radius+v.z
        return (r*sin(a),v.y,r*cos(a)-radius)
    me = stock['National colors'][0].data
    verts,faces,slots = [],[],[]
    for face in me.polygons:
        vs = [me.vertices[i].co.copy() for i in face.vertices]
        b = len(verts)
        if len(vs)==4:
            count = max(2, math.ceil(abs(vs[0].x-vs[1].x)/.018))
            for j in range(count+1):
                verts.append(wrap(vs[0].lerp(vs[1],j/count)))
                verts.append(wrap(vs[3].lerp(vs[2],j/count)))
            for v in range(b,b+count*2,2):
                faces.append((v,v+2,v+3,v+1))
                slots.append(face.material_index)
        else:
            verts.extend(wrap(v) for v in vs)
            faces.append(tuple(range(b,b+len(vs))))
            slots.append(face.material_index)
    me.clear_geometry()
    me.from_pydata(verts,[],faces)
    me.polygons.foreach_set('material_index',slots)
    me.update()
    # The lettering is already laid out glyph by glyph on its white field.
    # Seat the field closer so it casts only a hairline at grazing angles.
    for ob in stock['White field']:
        for v in ob.data.vertices:
            v.co -= V((v.co.x,v.co.y,0)).normalized()*.0035
    for ob in stock['Drum letters']:
        ob.location -= V((ob.location.x,ob.location.y,0)).normalized()*.0044
    # Staggered rivets and scarf from the CSM-107 assembly photograph.
    web = Fittings()
    for ob in stock['Nationality']:
        a = ob.rotation_euler.z
        for i in range(STAGGERED):
            b = a + (.005 if i%2 else -.009)
            z = 1.57 + 1.605*i/(STAGGERED-1)
            web.pin(point(b,R,z),out(b),.009,m['bracket'])
        for side in (-1,1):
            c = a+side*.244
            # Shallow diagonal overlap cut with the grain. Ends run into the
            # forward band but clear both the flag and the VHF feed block.
            run = .36 if side>0 else .48
            rows = [(side*run*j/14,2.417+j*.086,3.877) for j in range(15)]
            web.patch(c,R-.002,R+.0016,rows[::side],m['drawn' if side>0 else 'etched'])
    web.make(k,'Scarf and staggered run',sm)


def closures(k,sm,stock,m):
    rings = Fittings()
    for i,ob in enumerate(stock['Flush socket']):
        n = V((ob.location.x,ob.location.y,0)).normalized()
        # Captive round cap seated into the turned shoulder.
        p = V(ob.location)-n*.012
        rings.turn(p,n, ((-.004,.112),(.002,.115),(.006,.115),(.011,.106),(.011,.101)),
                   [m['bracket'],m['tin'],m['brightEdge'],m['seal']],32,False)
        rings.turn(p,n, ((.014,.099),(.017,.099),(.0206,.095),(.019,.092)),
                   [m['seal'],m['cap'],m['brightEdge']],32,False)
        # These discs share a mesh. Use non-directional finishes on
        # their turned faces, which have their local Z along the normal.
        slot = stock['Face plate'][i].material_slots[0]
        slot.link = 'OBJECT'
        slot.material = m[('screen','tin','screen2')[i%3]]
        rings.turn(p,n,((.0195,.069),(.0215,.068),(.022,.062),(.0195,.060)),
                   [m['fold'],m['nickel'],m['head']],24,False)
        # Short strips at the three sockets and a second run of rivets
        # just outside the turned shoulders, visible in AS15-88-11963.
        a = math.atan2(n.x,-n.y)
        side = 1 if i%3==2 else -1
        length = (.115,.136,.104,.128)[i%4]
        z = p.z+side*.134
        tilt = (.04,-.088,.015,-.069,.051)[i%5]
        rings.patch(a,R-.001,R+.0035,
                    [(x,z-.021+x*tilt,z+.021+x*tilt)
                     for x in (-length/2,-length*.22,length*.1,length/2)],
                    m['ceramic' if i%3 else 'tape'])
        rings.strip(a+length*.153,.017,z-.020,z+.018,R+.002,R+.005,
                    m['warm' if i%2 else 'flange'])
        for j in range(12):
            u = (j+.5)*tau/12
            if side*sin(u)>.89:
                continue
            b = a+cos(u)*.132/R
            rivet = point(b,R,p.z+sin(u)*.132)
            key = 'flange' if (j+2*i)%5 else 'clip'
            rings.turn(rivet,out(b),((-.002,.0105),(.003,.011),(.006,.008)),
                       [m['bracket'],m['land']],6,cap=m[key])
    rings.make(k,'Socket shoulders',sm)

    hatches = Fittings()
    for i,ob in enumerate(stock['Service hatch']):
        a = (i+.5)*pi/4
        finish(ob,m['seal'])
        if i not in REPLACEMENTS:
            finish(stock['Flush cover'][i], m['etched' if i in MASKED_COVERS else 'tin'])
        for s in (-1,1):
            # Captive dogs on the right, screws on the opposite edge.
            d = a+.047
            z = 1.843+s*.114
            hatches.strip(d,.067,z-.016,z+.016,R+.004,R+.007,m['bracket'])
            hatches.pin(point(d,R+.008,z),out(d),.007,m['hinge'],.0025)
            for b in (-.057,-.006):
                hatches.pin(point(a+b,R+.006,z),out(a+b),.007,m['head'])
        # Slot and one turned stud.
        d = a-.051
        hatches.strip(d,.040,1.806,1.860,R+.005,R+.009,m['bracket'])
        hatches.pin(point(d,R+.009,1.833),out(d),.015,m['land'])
        hatches.strip(d,.021,1.828,1.837,R+.012,R+.0141,m['dark'])
        # Two short rolled hinge knuckles bridge the gasket. The opposite
        # edge remains flush at the two captive dogs. Leave room for tape.
        edge = a-.073
        for side in (-1,1):
            z = 1.839+side*(.079 if i in MASKED_COVERS else .092)
            hatches.strip(edge,.064,z-.033,z+.033,R-.002,R+.008,m['fold'])
            hatches.strip(edge+.010,.026,z-.025,z+.026,R+.006,R+.010,m['bracket'])
            hatches.turn(point(edge,R+.011,z),Z,
                         ((-.031,.009),(-.016,.011),(.016,.011),(.031,.009)),
                         [m['nickel'],m['clip'],m['brightEdge']],8,cap=m['head'])
        for corner in (-1,1):
            z = 1.834+corner*.107
            hatches.strip(a+.055,.045,z-.022,z+.023,R+.004,R+.009,m['warm'])
            hatches.turn(point(a+.055,R+.008,z),out(a+.055),
                         ((-.001,.014),(.004,.014),(.007,.011)),
                         [m['return'],m['nickel']],8,cap=m['bracket'])
        # Bonded edge flashing. Two hatches have a wider return over
        # the edge gasket, trimmed short to clear the captive hardware.
        if i in MASKED_COVERS:
            hatches.patch(a,R+.002,R+.007,[
                (-.162,1.716,1.998),(-.143,1.709,1.998),(-.126,1.713,1.996)],
                m['fold'])
            hatches.patch(a,R+.002,R+.0076,[
                (x,1.961-.009*x,1.991-.012*x) for x in
                (-.159,-.111,-.056,.0,.048,.092,.128)],m['tape'])
            hatches.strip(a+.073,.025,1.747,1.831,R+.003,R+.007,m['tape'])
        elif i%2:
            hatches.strip(a-.074,.015,1.688,1.966,R+.001,R+.0065,m['land'])
            hatches.strip(a+.02,.069,1.669,1.696,R-.001,R+.0068,m['cap'])
    hatches.make(k,'Quarter turn catches',sm)


def stiffeners(k,sm,stock,m):
    """The aft channels end in pairs of deployed lock plates. Keep the
    middle of each sandwich panel clear, as in the assembly photograph."""
    row = Fittings()
    rng = random.Random(SEED+4)
    for j,ob in enumerate(stock['Rear stiffener']):
        v = ob.data.vertices[1].co
        a = math.atan2(v.x,-v.y)
        if j%4:
            finish(ob,m['tin' if j%3 else 'cap'])
        # The rolled end pieces bridge the splice. The bare land of
        # metal below an adjustment shim catches a short glint.
        shim = j in (3,7,12,13,18,21,25)
        for z in (.355,1.408):
            wide = shim and ((j%2==1)==(z<1))
            if wide:
                row.strip(a,.078,z-.031,z+.031,R-.001,R+.009,m['land'])
            row.strip(a,.051,z-.024,z+.024,R-.002,R+.010,
                      m['fold' if j%3 else 'bracket'])
            row.pin(point(a,R+.010,z),out(a),.010,m['head'])
        if shim:
            z = .731 if j in (7,18) else 1.071
            row.strip(a,.034,z-.076,z+.072,R+.003,R+.011,m['nickel'])
            row.strip(a,.044,z-.036,z+.017,R+.007,R+.013,m['fold'])
            row.pin(point(a,R+.013,z),out(a),.009,m['clip'])
    for i,station in enumerate(LATCH_FIELDS):
        a = station*STIFFENER_STEP
        for s in (-1,1):
            b = a+s*STIFFENER_STEP/2
            row.strip(b,.187,.339,1.436,R-.002,R+.0037,m['etched' if s>0 else 'clad'])
            for t in (-1,1):
                z = .888+t*.433
                row.strip(b,.176,z-.053,z+.053,R+.002,R+.008,m['fold'])
                row.strip(b,.139,z-.037,z+.037,R+.006,R+.011,m['return'])
                row.strip(b,.115,z-.028,z+.023,R+.009,R+.012,m['dark'])
                row.strip(b,.106,z-.004,z+.019,R+.011,R+.020,m['land'])
                for side in (-1,1):
                    d = b+side*.04
                    row.pin(point(d,R+.008,z),out(d),.010,m['head'])
            if (i+(s==1))%3!=0:
                # One short, hand-cut piece of retained sealing tape.
                # The return creases over a different edge on each pair.
                z = rng.uniform(.986,1.166)
                slope = (.14,-.64,.31,.53)[i]*s
                row.patch(b,R+.002,R+.006,
                          [(x,z+x*slope,z+.035+x*slope) for x in (-.055,-.021,.018,.051)],
                          m['tape' if s<0 else 'warm'])
                row.strip(b+s*.021,.017,z+s*.040*slope,z+.034+s*.040*slope,
                          R+.004,R+.007,m['land'])
            if (i,s) in ((1,-1),(2,1),(3,1)):
                row.strip(b,.136,.63,.704,R+.002,R+.005,m['clip'])
                row.strip(b,.118,.636,.697,R+.004,R+.007,m['tin'])
                for side in (-1,1):
                    d=b+.022*side
                    row.pin(point(d,R+.007,.666),out(d),.009,m['head'])
    row.make(k,'Channel ends and paired latches',sm)


def tape_and_locks(k,sm,stock,m):
    clips = Fittings()
    for i in range(len(QUADS)):
        # Thin heat shield over the drum skin, snipped corners clear of
        # the hinge line. The centre is under the hardpoint. Small ears
        # extend either side of the jet base to the paired rivet strips.
        theta=i*pi/2
        clips.patch(theta,R-.002,R+.0026,
                    [(-.231,2.697,3.336),(-.204,2.647,3.392)] +
                    [(u*.047,2.647,3.392) for u in range(-4,5)] +
                    [(.204,2.647,3.392),(.231,2.697,3.336)],
                    m['screen2' if i in (1,3) else 'screen'])
        for st in (-1,1):
            z=3.020+st*.321
            # Folded tabs on the short edge. The strip is interrupted
            # where the foil has to turn to clear the pack.
            for sign in (-1,1):
                tab=theta+sign*.074
                clips.strip(tab,.052,z-.040,z+.043,R+.0016,R+.006,
                            m['warm' if st==1 and i==1 else 'fold'])
                clips.pin(point(tab,R+.006,z),out(tab),.012,m['head'])
        for side in (-1,1):
            a = i*pi/2 + side*.17
            clips.strip(a-side*.008, .049, 1.571, 3.874, R+.001, R+.0067, m['tape'])
            # The small pads under the manifold have an extra flange of
            # their own. Rivets come in short runs interrupted at the
            # bend and by the transfer of load into the wider splice.
            c = a-side*.044
            clips.strip(c,.059,2.695,3.346,R-.001,R+.0035,m['fold'])
            for h in (0,1,2,3,5,6,7,8,9,11,12,13,14):
                z = 2.721+.0426*h
                pad = 'warm' if (h+i)%7==0 else 'nickel' if h<8 else 'tin'
                clips.turn(point(c,R+.003,z),out(c),
                           ((-.001,.0135),(.002,.0135),(.005,.009)),
                           [m['bracket'],m[pad]],6,cap=m['head' if h%4 else 'clip'])
            # Three unequal pairs of fasteners interrupt each taped bed.
            for j in range(RETAINERS):
                z = (1.753,2.336,3.467)[j]+.014*sin(i*3+side+j)
                b = a-side*.019
                clips.strip(b,.045,z-.042,z+.042,R-.002,R+.008,m['clip'])
                for dz in (-.022,.022):
                    clips.pin(point(b,R+.008,z+dz),out(b),.011,m['brightEdge'])
        # The cut end of the tape doubles back over the forward trim.
        a = i*pi/2 + (1,1,-1,1)[i]*.162
        z0 = (3.795,3.772,3.82,3.789)[i]
        clips.patch(a,R+.003,R+.010,
                    [(-.028,z0,3.912),(-.020,z0-.009,3.914),
                     (.024,z0+.004,3.917),(.028,z0+.013,3.913)],m['tape'])
        clips.strip(a,.054,z0+.006,z0+.026,R+.008,R+.013,m['fold'])
    clips.make(k,'Insulating bands and clip pairs',sm)
    for i in REPLACEMENTS:
        finish(stock['Flush cover'][i],m['cold'])


def roll_section(ob,a,width,n,profile,closed=False):
    """Form a supplied circular strip to a shallow pressed section.
    Profile entries (Z, radial distance from drum) progress aft to forward."""
    me = ob.data
    step = n+1
    verts = [point(a+(i/n-.5)*width,R+h,z) for z,h in profile for i in range(step)]
    faces = []
    for j in range(len(profile) if closed else len(profile)-1):
        k = (j+1)%len(profile)
        for i in range(n):
            q, t = j*step+i, k*step+i
            faces.append((q,q+1,t+1,t))
    faces.extend((tuple(range(0,len(verts),step)),tuple(reversed(range(n,len(verts),step)))))
    me.clear_geometry()
    me.from_pydata(verts,[],faces)
    me.update()
    me.polygons.foreach_set('use_smooth',[True]*(len(faces)-2)+[False,False])
    me.set_sharp_from_angle(angle=rad(31))


def cabin_banks(k,sm,stock,m):
    """Thin air space between the cabin radiator and barrel. Two
    shadowed rails, rolled outer returns and seven rounded tubes per bank."""
    # The thin wrap over each pipe ends on the aft side. Across the
    # sunlit one, only the narrow strip of exposed metal below it reads.
    # Pitch follows the plumbing. Fold widths follow the applied wrap.
    folds = (.014, .017, .013, .020, .016, .0145, .017)
    beds = Fittings()
    for i,a in enumerate(BANKS):
        roll_section(stock['Cabin radiator'][i],a,1.49,84,(
            (.333,.0055),(.333,.009),(.335,.011),(1.447,.011),
            (1.449,.009),(1.449,.0055)),True)
        finish(stock['Cabin radiator'][i],m['glaze'])
        beds.strip(a,2.803,.359,1.415,R-.003,R+.007,m['seal'])
        for z in (.349,1.428):
            beds.strip(a,2.865,z-.009,z+.009,R-.002,R+.008,m['bracket'])
        for j in range(TUBES):
            z = .368+.151*j
            tube, lip = (stock[key][i*TUBES+j] for key in ('Heat tube','Tube edge'))
            d = folds[(j+3*i)%TUBES]
            roll_section(tube,a,1.477,84,(
                (z+d,.010),(z+d,.018),(z+d+.003,.0210),
                (z+d+.010,.022),(z+.049,.0224),(z+.063,.0213),
                (z+.071,.0174),(z+.075,.010)))
            roll_section(lip,a,1.472,84,(
                (z-.004,.010),(z-.004,.016),(z-.001,.0187),
                (z+d-.002,.0195),(z+d+.002,.016),(z+d+.002,.010)))
            finish(tube,m['ceramic' if (i,j) in ((0,1),(0,5),(1,4)) else 'frost'])
            finish(lip,m['fold' if j in (1,3,6) else 'shoe'])
            # Face of the flange polished where it returns beneath the pipe.
            lip.data.materials.append(m['brightEdge'])
            for face in list(lip.data.polygons)[84:168]:
                face.material_index = 1
    beds.make(k,'Radiator beds',sm)


def fairing(k,sm,stock,m):
    """Keep the eight interleaved aluminium sheets independent of the
    eight glazed radiators. Only small fittings close to the edges."""
    fast = Fittings()
    step = tau/(POWER+FAIRINGS)
    for i in range(POWER):
        a = (2*i+.5)*step
        finish(stock['Power radiator'][i],m['glaze'])
        for j in range(CELLS):
            cell = stock['Forward cell'][CELLS*i+j]
            finish(cell,m['frost'])
            z = 4.014+.113*j
            d = (.0105,.014,.011,.0135,.0115)[(j+2*i)%CELLS]
            roll_section(cell,a,step-.012,22,(
                (z+d-.002,.022),(z+d-.002,.027),(z+d+.002,.029),
                (z+.029,.029),(z+.037,.027),(z+.043,.022)))
            lip = stock['Cell shadow'][CELLS*i+j]
            finish(lip,m['shoe' if j in (0,3) else 'fold'])
            roll_section(lip,a,step-.014,22,(
                (z-.002,.022),(z-.002,.028),(z+d,.028),(z+d,.022)))
            for s in (-1,1):
                d = a+s*.1775
                fast.strip(d,.032,z+.007,z+.039,1.983,1.986,m['tape'])
                fast.pin(point(d,1.986,z+.022),out(d),.006,m['head'],.0025)
        # Small trapped metal inserts in the gaps between EPS panels.
        a += step
        finish(stock['Fairing sheet'][i],m['etched' if i%3==0 else 'tin'])
        finish(stock['Door face'][i],m['tin' if i%3==0 else 'cap'])
        finish(stock['Access door'][i],m['seal'])
        for b in (-.043,.043):
            for z in (4.21,4.294):
                fast.pin(point(a+b,1.984,z),out(a+b),.006,m['head'],.003)
        side = (-1 if i in (2,4,5) else 1)
        b = a+.058*side
        fast.strip(b,.027,4.215,4.29,1.978,1.9865,m['tin'])
        fast.strip(b,.013,4.222,4.282,1.983,1.99,m['brightEdge'])
        fast.strip(a-.033*side,.043,4.232,4.268,1.982,1.9855,m['bracket'])
        fast.strip(a-.033*side,.03,4.247,4.254,1.984,1.986,m['dark'])
        # Unequal removable trim around the perimeter of the cell bay.
        for s in (-1,1):
            for j in range(8):
                b = a+(j-3.5)*.047
                z = 4.262+s*.258
                fast.pin(point(b,1.979,z),out(b),.0062,m['head'],.002)
        if i in (0,2,5,6):
            fast.strip(a+.064*side,.089,4.412,4.449,1.977,1.981,m['tape'])
    fast.make(k,'Fairing dogs and clips',sm)


def foil_waves(k,sm,stock,m):
    # Three short puckers at the ends of applied foil tape. The two long
    # edges are still bonded to the sheet. Curve the ridge between them.
    rng = random.Random(SEED)
    foil = Fittings()
    for i in RIPPLE:
        a = (2*(i//2)+1.5)*pi/8 + (-.125 if i%2==0 else .125)
        z = 4.067+.27*rng.random()
        b = len(foil.verts)
        rows,cols = 24,6
        for u in range(rows+1):
            t = u/rows
            for j in range(cols+1):
                q = j/cols
                h = (.0020+.00176*sin(t*14+q*1.47+i))*sin(pi*t)*sin(pi*q)
                foil.verts.append(point(a+(q-.5)*.00995,1.98194+h,z+(.132+.014*(i-3))*t))
                if u and j:
                    ix = b+(u-1)*(cols+1)+j-1
                    foil.face((ix,ix+1,ix+cols+2,ix+cols+1),m['land'],True)
    foil.make(k,'Foil puckers',sm)


def vhf(k,sm,stock,m):
    for i,ob in enumerate(stock['Scimitar']):
        # Smooth the bends without moving the feed and trailing tip.
        # Both supplied profiles were wound inside out. Reverse the run.
        me = ob.data
        points = [v.co.copy() for v in list(me.vertices)[:len(me.vertices)//2]]
        path = []
        for j,p in enumerate(points):
            if j in (0,6,10):
                path.append(p)
                continue
            left, right = (p+points[j-1])*.5, (p+points[j+1])*.5
            for f in range(5):
                u = f*.2
                path.append((1-u)**2*left + 2*u*(1-u)*p + u*u*right)
            if j in (5,9):
                path.append(right)
        n = len(path)
        verts = [(x,p.y,p.z) for x in (-.018,.018) for p in reversed(path)]
        faces = [tuple(range(n)),tuple(reversed(range(n,2*n)))]
        faces += [(j,n+j,n+(j+1)%n,(j+1)%n) for j in range(n)]
        me.clear_geometry()
        me.from_pydata(verts,[],faces)
        me.update()
        me.polygons.foreach_set('use_smooth',[False,False]+[True]*n)
        me.set_sharp_from_angle(angle=rad(27))
        finish(ob,m['frost'])
        hold = Fittings()
        hold.plate((0,.010,.161),-Y,X,.132,.186,.016,.021,.0025,m['tin'])
        hold.plate((0,-.005,.161),-Y,X,.101,.151,.010,.012,.002,m['pack'])
        hold.plate((0,-.036,.162),-Y,X,.078,.113,.014,.010,.003,m['pack'])
        for sx in (-1,1):
            for z in (.09,.232):
                hold.pin((.054*sx,-.006,z),-Y,.008,m['head'])
            hold.plate((.016*sx,-.052,.145),sx*X,Y,.038,.083,.008,.006,.001,m['tin'])
            for z in (.122,.17):
                hold.pin((.023*sx,-.052,z),sx*X,.0055,m['bracket'])
        hold.make(k,'Blade base %d'%(i+1),ob.parent)


def radiator_edges(k,sm,stock,m):
    edge = Fittings()
    for i,a in enumerate(BANKS):
        # The short folded retainers along the centreline of the white
        # bank pick up the middle row of shared ties (profile in mm).
        for j in range(TUBES):
            z = .406+.151*j
            b = len(edge.verts)
            for u, r, width in ((-32,18,23),(-24,23,24),(-15,25,31),
                                (15,25,31),(23,24,30),(34,19,25),
                                (39,15,24),(55,14,24),(56,10,24)):
                for dx in (-1,1):
                    theta = a+dx*width*.0005/R
                    edge.verts.extend((point(theta,R+r*.001,z+u*.001),
                                       point(theta,R+.009,z+u*.001)))
            for v in range(8):
                q = b+4*v
                key = 'fold' if v in (1,3) else 'shoe' if v==2 else 'flange'
                edge.face((q,q+2,q+6,q+4),m[key],True)
                edge.face((q+1,q,q+4,q+5),m['fold'])
                edge.face((q+2,q+3,q+7,q+6),m['fold'])
        for s in (-1,1):
            b = a+s*.746
            edge.strip(b,.041,.342,1.435,R-.002,R+.017,m['cap'])
            for j in range(TUBES):
                z = .404+.151*j
                dark = (i,j) in CAPS and s==1
                reach = .063 if dark else .051
                edge.strip(b-s*.015,reach,z-.037,z+.037,R+.008,R+.024,
                           m['clip' if dark else 'flange'])
                edge.strip(b-s*.024,.017,z-.034,z+.032,R+.022,R+.025,
                           m['land' if dark else 'tape'])
                edge.pin(point(b-.011*s,R+.024,z),out(b),.010,m['brightEdge'])
            for z in (.354,1.406):
                for q in range(EDGE_SCREWS):
                    d = a+s*(.017+.031*q)
                    edge.pin(point(d,R+.011,z),out(d),.0068,m['head'],.0025)
        for sign in (-1,1):
            # The clamp has been moved a few millimetres on its bed.
            d = a+sign*.58
            z = .405+(.151*(1+i) if sign<0 else .151*(4+i))
            # Each mark shows the irregular margin outside the clamp,
            # slightly longer on the side towards which it was tightened.
            sl = .007+sign*.003
            edge.patch(d,R+.019,R+.023,[
                (-.026,z-.018,z+.016),(-.01,z-.024,z+.024),
                (.031,z-.022-sl,z+.018),(.063,z-.015,z+.015+sl),
                (.073,z-.008,z+.012)],m['scuff'])
            edge.strip(d,.030,z-.036,z+.037,R+.021,R+.025,m['fold'])
    edge.make(k,'Radiator shoes and perimeter screws',sm)

    rails = Fittings()
    for i in range(POWER+FAIRINGS):
        a = (i+.5)*tau/(POWER+FAIRINGS)
        for s in (-1,1):
            b = a+s*.190
            rails.strip(b,.015,DECK+.051,JOINT-.058,R+.011,1.981,m['cap'])
            for z in (4.004,4.107,4.318,4.522):
                rails.pin(point(b,1.981,z),out(b),.007,m['head'],.003)
    rails.make(k,'Forward cell edge screws',sm)


def jet_cuff(k, motor, letter, j, m, cache):
    """The radial saddle under a thruster is part of the mount.  Two
    slightly straw-coloured clamp bands.  Same four cold exits each pack."""
    tinted = (letter,j) in HOT_COLLARS
    name = 'Jet fittings '+letter+str(j+1)
    part = (tinted, j%2)
    if part in cache:
        k._obj(name, cache[part], (0,0,0), (0,0,0), motor)
        return
    trim = Fittings()
    # Flange seats the lateral motors (their roots are outside the manifold).
    trim.turn((0,0,0),Z,((-.048,.07),(-.024,.07),(-.017,.073),(-.009,.073),
                          (.004,.069),(.012,.058),(.014,.05)),
              [m['pack'],m['tin'],m['brightEdge'],m['pack'],m['land'],m['bracket']],24,False)
    collar = m['straw'] if tinted else m['bracket']
    trim.turn((0,0,0),Z,((.051,.051),(.055,.059),(.076,.059),(.086,.043),(.093,.034),(.096,.034)),
              [m['brightEdge'],collar,m['pack'],m['land'],m['weld']],24,False)
    trim.turn((0,0,0),Z,((.018,.051),(.019,.054),(.039,.054),(.040,.051)),
              m['tape'],24,False)
    # Fine stiffening runs and discoloured braze line, clear of the bore.
    for lo, rr, length, metal in ((.110,.03955,.006,'straw'),(.129,.04555,.0035,'weld'),
                                (.175,.06023,.0025,'brightEdge'),(.198,.066,.003,'weld'),
                                (.236,.07075,.003,'brightEdge')):
        rise = length*(.32 if lo<.19 else .125)
        trim.turn((0,0,0), Z, ((lo,rr-.0006),(lo+.0007,rr+.0014),
                  (lo+length,rr+.0014+rise),(lo+length+.0006,rr+rise-.0006)),
                  m[metal],16,False)
    # A burnished outer bevel can catch the Moon even when the exit
    # faces space. The dark inner bore goes all the way back to the seat.
    trim.turn((0,0,0),Z,((.240,.071),(.241,.073),(.245,.075),(.249,.0756),
                         (.253,.0760),(.258,.0736),(.259,.0715),(.257,.069),
                         (.254,.0696)),
              [m['weld'],m['heat'],m['rim'],m['liner'],m['land'],m['rim'],m['heat'],m['throat']],
              32,False,False)
    if j%2==0:
        # Thermal jacket round the fore/aft valve seats. Pressure from
        # the tie leaves the little folded facets below the metal collar.
        first=len(trim.verts)
        trim.turn((0,0,0),Z,((-.033,.087),(-.004,.103),(.026,.102),
                             (.038,.095),(.056,.076),(.061,.058)),
                  [m['boot'],m['boot'],m['fold'],m['liner'],m['nickel']],
                  16,False,False)
        for idx,v in enumerate(trim.verts[first:first+4*16]):
            v.x *= 1.07+.024*sin(3*idx*pi/8)
            v.y *= .971+.028*cos(5*idx*pi/8)
            v.z += .0029*sin(7*idx*pi/8)
    cache[part] = trim.make(k,name,motor).data


def pack_jackets(hood, m):
    """S69-32370. A white heater face set in metal, with two broad
    bindings folded over the shoulders. No red or white launch caps."""
    for s in (-1,1):
        # Drawn return over the hardpoint, under the insulated pack.
        # Follow the cast corners round onto the narrow forward face.
        for x in (-.111,.108):
            b = len(hood.verts)
            for y, z, half in (
                (.011,.225,.019), (.003,.231,.020), (-.042,.231,.020),
                (-.056,.230,.020), (-.067,.227,.020), (-.076,.223,.021),
                (-.086,.211,.022), (-.091,.209,.022), (-.139,.209,.022),
                (-.152,.205,.022), (-.164,.197,.021), (-.171,.183,.020),
                (-.166,.170,.019)):
                hood.verts.extend(((x-half,y,s*z),(x+half,y,s*z)))
            for j in range(12):
                q = b + j*2
                f = (q,q+2,q+3,q+1)
                hood.face(f if s>0 else f[::-1],m['land' if j in (3,4,5) else 'tape'],True)
        # Pale raised rectangular insert on the outer cover of the RCS.
        hood.plate((.118*s,-.198,0),s*X,Y,.192,.315,.005,.014,.0018,m['nickel'])
        hood.plate((.122*s,-.198,0),s*X,Y,.148,.267,.004,.010,.0018,m['boot'])
        for z in (-.116,.117):
            hood.plate((.126*s,-.198,z),s*X,Y,.141,.019,.004,.006,.001,m['tape'])
        # Half cuffs on either side of the fore/aft exit. Each flares
        # from the motor block up to a short, rolled, metal binding.
        b = len(hood.verts)
        for y,z,width in ((-.104,.203,.219),(-.149,.205,.217),
                          (-.165,.202,.210),(-.181,.195,.186),
                          (-.199,.186,.171),(-.224,.181,.157),
                          (-.266,.181,.164),(-.289,.177,.194),
                          (-.305,.165,.210),(-.311,.145,.203)):
            for v in (-.5,-.444,-.36,.36,.444,.5):
                drop = .017 if abs(v)==.5 else .004 if abs(v)==.444 else 0
                hood.verts.append((width*v,y,(z-drop)*s))
        for j in range(9):
            for u in range(5):
                q = b + 6*j + u
                f = (q,q+6,q+7,q+1)
                key = ('land' if j in (2,8) or u in (0,4) else
                       'liner' if u==2 and 2<j<7 else 'pack')
                hood.face(f if s>0 else f[::-1],m[key],True)
        # Two returns on the insulation wrap. A strip of aluminium
        # shows in the bends where the tape changes direction.
        for start, width, half, height in ((-.049,.019,.131,.231),(-.134,.024,.128,.206)):
            b = len(hood.verts)
            for v in (-1.,-.91,-.74,-.36,.32,.80,.92,1.):
                z = height+.002*cos(v*5)-(.016 if abs(v)==1. else 0.)
                for u,d in ((.4,-.006),(.36,.002),(.035,.008),(-.6,.008),
                            (-.88,.005),(-1,.001),(-1.04,-.014)):
                    hood.verts.append((half*v,start+width*u,z*s+d*s))
            for i in range(7):
                for j in range(6):
                    q = b+7*i+j
                    f = (q,q+1,q+8,q+7)
                    key = 'land' if j in (3,4,5) else ('tape' if i in (1,5) else 'tin')
                    hood.face(f if s>0 else f[::-1],m[key],True)


def quad_trim(k,sm,stock,m):
    cache = {}
    for lip in stock['Mouth']:
        # A 14-pixel exit needs far fewer sides than the shared 3.9 m
        # rings. Keep every third point of its circular centreline.
        pts = [p.co[:] for p in lip.data.splines[0].points][::3]
        lip.data.splines.clear()
        curve = lip.data.splines.new('POLY')
        curve.points.add(len(pts)-1)
        curve.points.foreach_set('co',[v for p in pts for v in p])
        curve.use_cyclic_u = True
        lip.data.bevel_depth = .0035
        lip.data.bevel_resolution = 2
        finish(lip,m['rim'])
    for jet, bore in zip(stock['Jet bell'],stock['Bore']):
        # The dissimilar metals above and below the weld catch quite
        # different returns from the Moon. The engine is cold throughout.
        finish(jet,m['heat'])
        jet.data.materials.append(m['nickel'])
        for face in list(jet.data.polygons)[64:]:
            face.material_index=1
        # Roll the bare niobium over the last few mm at the exit. The
        # wall follows the shared bore taper into the dark throat.
        me=bore.data
        profile = ((.071,.254),(.0695,.242),(.066,.214),
                   (.062,.190),(.040,.121),(.023,.073))
        ns=32
        verts=[(r*cos(tau*i/ns),r*sin(tau*i/ns),z)
               for r,z in profile for i in range(ns)]
        faces=[(j+i,j+(i+1)%ns,j+(i+1)%ns+ns,j+i+ns)
               for j in range(0,len(verts)-ns,ns) for i in range(ns)]
        me.clear_geometry()
        me.from_pydata(verts,[],faces)
        me.update()
        me.materials.append(m['throat'])
        me.materials.append(m['heat'])
        me.polygons.foreach_set('material_index',[2]*ns+[1]*ns+[0]*(len(faces)-2*ns))
        me.polygons.foreach_set('use_smooth',[True]*len(faces))
    for letter in QUADS:
        quad = stock['Quad '+letter][0]
        for body in quad.children:
            if body.name.startswith('SERVICE_Manifold'):
                finish(body,m['return'])
            elif body.name.startswith('SERVICE_Quilt'):
                finish(body,m['boot'])
            elif body.name.startswith('SERVICE_Hardpoint'):
                finish(body,m['tin'])
        hood = Fittings()
        # Insulated shoe against a satin doubler. RCS heating elements
        # sit within the four shoulders. No plume or damage to the SM.
        hood.plate((0,.013,0),-Y,X,.417,.566,.019,.062,.004,m['return'])
        hood.plate((0,-.004,0),-Y,X,.390,.548,.012,.055,.003,m['flange'])
        for side in (-1,1):
            for sign in (-1,1):
                hood.plate((.139*side,-.014,.225*sign),-Y,X,.079,.057,
                           .009,.009,.002,m['cap'])
                hood.pin((.154*side,-.022,.230*sign),-Y,.012,m['head'])
            hood.plate((.172*side,-.015,0),-Y,X,.024,.260,.008,.009,.002,m['tape'])
        # A shallow insulated boot and two flange plates, the outer one
        # tapered back to clear the four engine mounts.
        hood.plate((0,-.054,0),-Y,X,.322,.446,.026,.034,.004,m['pack'])
        hood.plate((0,-.075,0),-Y,X,.299,.418,.014,.025,.003,m['tin'])
        hood.plate((0,-.287,0),-Y,X,.233,.303,.024,.015,.003,m['pack'])
        hood.plate((0,-.308,0),-Y,X,.214,.286,.012,.015,.002,m['bracket'])
        hood.plate((0,-.340,0),-Y,X,.136,.190,.004,.013,.002,m['tin'])
        hood.plate((0,-.343,0),-Y,X,.119,.171,.004,.011,.002,m['pack'])
        for sx in (-1,1):
            for sz in (-1,1):
                # Bent white ears in the four valleys between motors.
                hood.plate((.089*sx,-.152,.129*sz),-Y,X,.061,.087,.138,.013,.003,m['pack'])
                hood.pin((.137*sx,-.079,.195*sz),-Y,.009,m['head'])
                hood.pin((.143*sx,-.077,.119*sz),-Y,.006,m['head'])
                hood.pin((.051*sx,-.347,.071*sz),-Y,.005,m['head'])
            hood.plate((.151*sx,-.048,0),sx*X,Y,.055,.29,.011,.009,.002,m['tin'])
            for off in (-.13,-.093,.089,.13):
                hood.pin((.161*sx,-.053,off),sx*X,.006,m['head'])
        pack_jackets(hood,m)
        hood.make(k,'Enclosure '+letter,quad)
        for j in range(ENGINES):
            motor = next(o for o in quad.children if o.name.startswith('SERVICE_Jet %d'%(j+1)))
            jet_cuff(k,motor,letter,j,m,cache)


def bridge(k,sm,stock,m):
    """The duct over the shoulder. One continuous fairing, a pair of
    rolled seams, inspection cover and the pad on the forward end.
    Work from the actual vertices supplied with the shared housing."""
    root = stock['Umbilical'][0]
    body = stock['Umbilical fairing'][0]
    finish(body,m['nickel'])
    # The darker finish returns round the nose of the fairing. A bright
    # rectangle here competes with the small hatch port, seen end-on.
    body.data.materials.append(m['oxide'])
    body.data.polygons[8].material_index = 1
    yz = [V((0,v.co.y,v.co.z)) for v in list(body.data.vertices)[:8]]
    for edge in stock['Folded border']:
        # Factory wire runs just outside the radius on the bent sheet.
        # Bed it into the radius. Keep the outer edge continuous.
        edge.scale.x = .957
        edge.location.y = .0035
        # Tuck both cut ends under the folded lip.
        ends = edge.data.splines[0].points
        ends[0].co.y += .005
        ends[0].co.z += .006
        ends[-1].co.y += .002
        ends[-1].co.z -= .012
    plate = Fittings()
    for s in (-1,1):
        for y,z in ((-2.033,4.074),(-2.089,4.161),(-2.111,4.262),(-2.093,4.404),
                    (-2.048,4.52),(-1.998,4.642),(-1.95,4.76),(-1.90,4.88),(-1.85,5.0)):
            plate.pin((s*.217,y,z),s*X,.010,m['brightEdge'])
        for y,z in ((-2.0,4.22),(-1.991,4.34),(-1.985,4.475),(-1.963,4.584),
                    (-1.91,4.697),(-1.838,4.819),(-1.749,4.959),(-1.685,5.083)):
            plate.pin((s*.217,y,z),s*X,.0075,m['head'])
    # A straight run between two knuckles. Two unequal skin joints.
    axis = (yz[5]-yz[4]).normalized()
    n = X.cross(axis)
    for start, end, metal in ((.023,.171,'warm'),(.176,.619,'tin'),(.625,.668,'head')):
        mid = yz[4] + axis*((start+end)*.5)
        plate.plate(mid-n*.001,n,X,.395,end-start,.004,.012,.0015,m[metal])
    for j in range(9):
        p = yz[4]+axis*(.055+.072*j)
        for s in (-1,1):
            plate.pin(p+s*.18*X+.003*n,n,.008,m['brightEdge'])
    p = yz[4]+axis*.469
    plate.plate(p-.001*n,n,X,.233,.184,.006,.021,.002,m['return'])
    plate.plate(p+.004*n,n,X,.212,.162,.005,.015,.002,m['etched'])
    # Two low quarter-turn locks. In the broadside view the front
    # flange and the narrow gap under the cover must survive together.
    for x in (-.076,.076):
        q = p+x*X+.008*n
        plate.turn(q,n, ((0,.025),(.004,.024),(.006,.020)),
                   [m['hinge'],m['land']],12,cap=m['clip'])
        plate.plate(q+.0055*n,n,X if x<0 else axis,.025,.008,.0025,
                    .003,.0007,m['dark'],1)
    for x in (-.081,0,.081):
        for z in (-.059,.059):
            plate.pin(p+x*X+axis*z+.009*n,n,.008,m['head'],.003)
    # Retaining tongue facing the nose (the part we see longest in S4).
    axis = (yz[7]-yz[6]).normalized()
    n = X.cross(axis)
    p = yz[6]+axis*.097
    plate.plate(p-.004*n,n,X,.386,.143,.0057,.023,.0015,m['hinge'])
    plate.plate(p+.0008*n,n,X,.362,.119,.0034,.019,.0015,m['oxide'])
    for x in (-.154,-.058,.058,.154):
        for z in (-.036,.036):
            plate.turn(p+x*X+z*axis+.004*n,n,((-.001,.009),(.002,.009),(.003,.0075)),
                       m['bracket'],8,cap=m['clip'])
    # The tongue is trapped between two bent stainless keepers.
    plate.plate(p+.003*n,n,X,.077,.103,.005,.008,.0018,m['bracket'])
    plate.plate(p+.007*n,n,X,.054,.084,.006,.006,.0015,m['clip'])
    plate.plate(p+.012*n,n,X,.026,.050,.002,.006,.001,m['hinge'])
    # Two narrow strips across the fillet. The clamp bed sinks into
    # the fairing at the ends. Roll the return with the corner.
    tangent = (yz[6]-yz[5]).normalized()
    for x in (-.130,.130):
        corner = yz[6]+X*x
        span = [(corner-tangent*d, X.cross(tangent), h)
                for d,h in ((.077,.0008),(.074,.002),(.032,.002))]
        for j in range(7):
            t = j/6
            center = corner+.026*(axis*t**2-tangent*(1-t)**2)
            normal = X.cross(tangent.lerp(axis,t)).normalized()
            span.append((center,normal,.0024+t*.0008))
        span += [(corner+axis*d,n,h) for d,h in
                 ((.034,.0052),(.042,.0072),(.073,.0072),(.081,.003))]
        for j,(path,normal,h) in enumerate(span):
            b = len(plate.verts)
            for dx,height in ((-.014,-.0025),(-.014,h),(.014,h),(.014,-.0025)):
                plate.verts.append(path+X*dx+normal*height)
            if j:
                for a in range(3):
                    q = b+a
                    plate.face((q-4,q-3,q+1,q),m['warm' if a==1 else 'return'],True)
    # Aft removable access cap. No ground protection or pull tags.
    p = V((0,-2.171,4.284))
    plate.plate(p,-Y,X,.299,.111,.006,.018,.001,m['cap'])
    for x in (-.13,-.064,.064,.13):
        for dz in (-.039,.039):
            plate.pin(p+x*X+Z*dz-Y*.006,-Y,.007,m['brightEdge'])
    plate.make(k,'Fairing joints',root)
    apron(k,root,m)


def apron(k,root,m):
    # The thin apron beneath the raised housing follows the CM cone for
    # a few centimetres. Inner portion is buried in the case.
    seat = Fittings()
    span = APRON_STEPS+1
    profile = ((-.004,0),(.007,.003),(.007,.011),(-.005,.015))
    for j,(radius,zoff) in enumerate(profile):
        z = 5.138+zoff
        radius += 1.920-math.tan(shared.CSM_HATCH_ANGLE)*(z-4.709)
        for i in range(span):
            seat.verts.append(point((i/APRON_STEPS-.5)*.266,radius,z))
            if i and j:
                q = len(seat.verts)-span-2
                seat.face((q,q+1,q+span+1,q+span),m['hinge' if j!=3 else 'cap'],True)
    for s in (-1,1):
        x = .219*s
        prev = None
        for z in (4.733,4.752,4.814,4.889,4.973,5.066,5.112,5.143):
            r = 1.920-math.tan(shared.CSM_HATCH_ANGLE)*(z-4.709)
            for d in (-.01,.01):
                seat.verts.extend((point((x+d)/r,r-.003,z),point((x+d)/r,r+.006,z)))
            i = len(seat.verts)-4
            if prev is not None:
                seat.face((prev+1,prev+3,i+3,i+1),m['head'],True)
                seat.face((prev,prev+1,i+1,i),m['hinge'])
                seat.face((prev+3,prev+2,i+2,i+3),m['hinge'])
            prev=i
    seat.make(k,'Apron under bridge',root)


def build():
    col = base.collection('SERVICE')
    k = base.kit('SERVICE')
    # This identity child of Columbia keeps additions in the exact frame
    # of the factory parts when the two ships separate or turn.
    sm = base.obj('BASE_SM')
    assert sm.parent == base.obj(base.CSM)
    stock = lookup(col)
    m = finishes(k)
    skins(k,sm,stock,m)
    form_rings(stock)
    seats(k,sm,stock,m)
    transfers(k,sm,stock,m)
    closures(k,sm,stock,m)
    stiffeners(k,sm,stock,m)
    tape_and_locks(k,sm,stock,m)
    cabin_banks(k,sm,stock,m)
    radiator_edges(k,sm,stock,m)
    fairing(k,sm,stock,m)
    foil_waves(k,sm,stock,m)
    vhf(k,sm,stock,m)
    quad_trim(k,sm,stock,m)
    bridge(k,sm,stock,m)
    connect_turnbacks(stock)
