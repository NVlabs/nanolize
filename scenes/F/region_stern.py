"""Columbia, aft of the SERVICE drum. All positions in factory carrier axes.

The antenna only *appears* to sweep. After deployment the boom stays pinned
and the entire assembly follows the root flight keys installed by base.
"""
import math
from math import sin, cos, tau, pi, radians as rad
from mathutils import Euler, Quaternion, Vector as V
import base
import shared


# Reconstruction choices at metre scale. No per-frame changes here.
DISH_COUNT = 4
RIB_COUNT = 8
RIB_INDEX = (.09, .55, -.06, .39)  # indexing of the four formed frames
# Clocking of the woven screens before trapping them under the hems.
WEAVE = (-14., 38., 5., -37.)
# Tension on the screens and effective reflectance of each weave. The
# differences belong to the wire, not to the common pointing of the horns.
DRAW = (.89, 1.11, 1.04, .96)
WIRE_RETURN = (1.06, .81, 1.16, .94)
DOME_COUNT = 6
QUILT_ROWS = 32
QUILT_COLS = 48
DRAWN = (0, 3)
# The two visible sockets have the binding rolled back, one firmly pulled
# down, one gathered in a double fold around the exposed foot.
RETURNS = (1, 2)
BOWL_R = shared.CSM_DISH_DIAMETER / 2
BOWL_RISE = .113
BOWL_ROWS = 14
BOWL_SEGMENTS = 96
BORE_R = shared.CSM_BELL_DIAMETER / 2
EXIT = shared.CSM_BELL_Z
JOINT = -1.478
HEAD_AIM = (36., -16., 4.)  # fixed XYZ pointing offset from deployed head
HEAD_ROLL = 15.  # clocking of the square about the boresight, degrees
CLIPS = (.517, .610, .826, .894, 1.044, 1.137)
FLATS = (.563, .748, .982)
DARK_CAPS = (1, 3)
SEED = 107
SHELL_STEPS = 192
# Angular origin and number of welded gores, in order from throat to lip.
FORMS = ((rad(5),16),(rad(-3),12))
# (radius, height, tangent) on the two outside skins. Nominal 16 mm return.
STATIONS = ((BORE_R+.016,EXIT,-.131),(1.225,-2.51,-.15),
            (1.158,-2.10,-.19),(1.104,-1.852,-.235),
            (1.008,JOINT,-.285),(.914,-1.16,-.329),
            (.8,-.84,-.388),(.684,-.565,-.468),(.467,-.161,-.582))
# Positions, widths, strength and linear tint of the heat-affected zones.
TEMPER = ((EXIT+.076,.097,.77,(.029,.011,-.009)),
          (JOINT-.098,.146,.90,(.023,-.003,-.026)),
          (JOINT+.094,.080,.92,(.020,.004,.019)))


def part(name):
    return base.obj('STERN_' + name)


def series(name, parent=None):
    return sorted((o for o in base.collection('STERN').objects
                   if o.name.split('.')[0] == 'STERN_' + name
                   and (parent is None or o.parent == parent)), key=lambda o: o.name)


def finishes(k):
    return dict(
        rim=k.mat('Rolled edge', '707475', .79, .33, noise=35),
        hem=k.mat('Passivated hem','7E7C76',.80,.406,noise=28),
        spline=k.mat('Clinched wire spline','716E67',.83,.413,noise=32),
        tie=k.mat('Tension clips','9A988D',.84,.35,noise=33),
        ferrule=k.mat('Satin horn collars','908E89',.76,.436,noise=31),
        brite=k.mat('Burnished horn collars','B7B9B4',.73,.36,noise=31),
        web=k.mat('Rim backing','282729',.47,.49,noise=29),
        face=k.mat('Central flat seal','342F2C',.41,.51,noise=39,bump=.00018),
        bezel=k.mat('Lid return','8F8877',.77,.354,noise=29),
        pale=k.mat('Feed shroud', 'EEECE3', .13, .29, noise=24),
        cap_satin=k.mat('Satin ceramic', 'ACA8A1', .24, .41, noise=28),
        spun=k.mat('Waveguide shoulder','D9D6C9',.82,.305,noise=37),
        bright=k.mat('Polished flange', 'D8DEDF', .94, .22, noise=28),
        rib=k.mat('Graphite finish', '282526', .58, .405, noise=28),
        strap=k.mat('Dress strip', 'B2ABA0', .82, .32, noise=37),
        al=k.mat('Machined dural', shared.DURAL, .8, .29, noise=42),
        ivory=k.mat('Coated guide', shared.PORCELAIN, .19, .35, noise=40),
        steel=k.mat('Retainers', '94999D', .87, .29, noise=39),
        black=k.mat('Heat shrink', '292A2C', .13, .57, noise=44),
        cap=k.mat('Satin fittings', '9F9B8F', .72, .43, noise=40),
        dark=k.mat('Rim insulation', '26252B', .29, .49, noise=21),
        jacket=k.mat('Silicone sheath', '515252', .17, .55, noise=32),
        braid=k.mat('Outer screen braid', 'B9B9AB', .62, .413, noise=45),
        tape=k.mat('Glass braid', 'E2CC9C', .20, .52, noise=44),
        shadow=k.mat('Joint heat', '766B65', .56, .51, noise=25),
        lap=k.mat('Lightly worked titanium','414549',.76,.582,noise=29),
        discolor=k.mat('Reheated lap','403B38',.68,.596,noise=35),
        weld=k.mat('Niobium weld','78716B',.55,.48,noise=36),
        clamp=k.mat('Oxidised band','211F20',.62,.45,noise=27),
        heel=k.mat('Brightened shoulder','9C9D9B',.84,.28,noise=24),
        copper=k.mat('Socket flange','935F53',.61,.456,noise=29),
        hood=k.mat('Silvered insulation','BEBAAC',.78,.369,noise=25,bump=.0018),
        foil_edge=k.mat('Foil binding','A09480',.78,.36,noise=26,bump=.0012),
        flashing=k.mat('Shield tape','D3C7AE',.79,.32,noise=24,bump=.0011),
        edge=k.mat('Rolled clinch bevel', '737D82', .58, .454, noise=29),
        bead=k.mat('Weld toe', '6D7377', .68, .37, noise=36),
    )


class Parts:
    """Batch static fittings on a single parent. Profiles run bottom to top on
    outside faces. Index changes at a shoulder give a separate surface finish.
    """
    def __init__(self):
        self.vertices, self.faces, self.index, self.mats = [], [], [], []

    def face(self, f, m):
        self.faces.append(f)
        if m not in self.mats:
            self.mats.append(m)
        self.index.append(self.mats.index(m))

    def row(self, pts):
        start = len(self.vertices)
        self.vertices.extend(pts)
        return range(start, len(self.vertices))

    def bridge(self, a, b, m, closed=True):
        n = len(a)
        for i in range(n if closed else n-1):
            j = (i+1)%n
            self.face((a[i], a[j], b[j], b[i]), m)

    def turn(self, profile, m, n=32, close=True, org=(0,0,0), rot=None):
        """Lathe a cross-section of (radius, height[, material of next face])."""
        circle = [(cos(tau*i/n), sin(tau*i/n)) for i in range(n)]
        rows, center = [], V(org)
        for r,z,*_ in profile:
            if rot is not None:
                rows.append(self.row(center + rot@V((r*x, r*y, z)) for x,y in circle))
            else:
                rows.append(self.row((r*x+center.x,r*y+center.y,z+center.z) for x,y in circle))
        for i,item in enumerate(profile if close else profile[:-1]):
            self.bridge(rows[i], rows[(i+1)%len(rows)], item[2] if len(item)>2 else m)
        return rows

    def stud(self, a, b, radius, m, n=8, end=None):
        axis = V(b)-V(a)
        ring = self.turn([(radius,0), (end if end is not None else radius, axis.length)],
                         m,n=n,close=False,org=a,rot=axis.to_track_quat('Z','Y'))
        self.face(tuple(reversed(ring[0])),m)
        self.face(tuple(ring[1]),m)

    def plate(self, poly, z1, z2, m, rot=None, org=(0,0,0)):
        # Counter-clockwise when looking down on the top.
        a,b = [self.row(V(org)+(rot@V((x,y,z)) if rot else V((x,y,z))) for x,y in poly)
               for z in (z1,z2)]
        self.face(tuple(reversed(a)), m)
        self.bridge(a,b,m)
        self.face(tuple(b),m)

    def solid(self, k, name, parent, *, existing=None, angle=27, bevel=0):
        data = k._geo(name, self.vertices, self.faces, None, bool(angle))
        for mat in self.mats:
            data.materials.append(mat)
        data.polygons.foreach_set('material_index', self.index)
        if angle:
            data.set_sharp_from_angle(angle=rad(angle))
        if existing is not None:
            existing.data = data
            return existing
        return k._bevel(k._obj(name,data,(0,0,0),(0,0,0),parent),bevel)


    def formed_tube(self, path, radius, m, n=10):
        """Sweep a tied harness with minimum twist along the sampled path."""
        vs = list(map(V,path))
        prev, x = None, V((0,1,0))
        for i,v in enumerate(vs):
            t = (vs[min(i+1,len(vs)-1)]-vs[max(i-1,0)]).normalized()
            if abs(t.dot(x))>.999:
                x = V((1,0,0)) if abs(t.x)<.9 else V((0,0,1))
            y = t.cross(x).normalized()
            x = y.cross(t).normalized()
            row = self.row(v+radius*(cos(j*tau/n)*x+sin(j*tau/n)*y) for j in range(n))
            if prev is None:
                self.face(tuple(reversed(row)),m)
            else:
                self.bridge(prev,row,m)
            prev = row
        self.face(tuple(prev),m)


def catmull(knots, steps=4):
    pts = list(map(V,knots))
    path = []
    for i,(p,q) in enumerate(zip(pts,pts[1:])):
        a = pts[max(0,i-1)]
        b = pts[min(i+2,len(pts)-1)]
        for j in range(steps):
            u=j/steps
            path.append(p+.5*u*(q-a+u*(2*a-5*p+4*q-b+u*(3*(p-q)+b-a))))
    return path+[pts[-1]]


def identity(ob):
    ob.location=(0,0,0)
    ob.rotation_mode='XYZ'
    ob.rotation_euler=(0,0,0)
    ob.scale=(1,1,1)


def repeat(k, source, parent):
    return k._obj(source.name.split('.',1)[1],source.data,source.location,
                  source.rotation_euler,parent)


def chamfered(w, h, s):
    x,y=w*.5,h*.5
    return [(-x+s,-y),(x-s,-y),(x,-y+s),(x,y-s),(x-s,y),(-x+s,y),(-x,y-s),(-x,-y+s)]


def screen_finish(k):
    """Area filter the two families of wires in lieu of aliasing individual
    strands. Oblique rays project more wire into an aperture than normal rays.
    The enclosing hems, ties, ribs and receivers are solid even in shadow.
    """
    mat=k.mat('S-band cloth', '717472', 1., .155, noise=19)
    tree=mat.node_tree
    new, link=tree.nodes.new, tree.links.new
    source=tree.nodes['Principled BSDF']
    finish=source.inputs['Roughness'].links[0].from_socket
    finish.node.inputs[3].default_value=.071
    finish.node.inputs[4].default_value=.239
    tree.nodes.remove(source)
    out=tree.nodes['Material Output']
    geom=new('ShaderNodeNewGeometry')
    geom.location=(-990,670)
    inc=new('ShaderNodeVectorMath')
    inc.operation='DOT_PRODUCT'
    inc.location=(-785,670)
    link(geom.outputs['Normal'],inc.inputs[0])
    link(geom.outputs['Incoming'],inc.inputs[1])
    cosine=new('ShaderNodeMath')
    cosine.operation='ABSOLUTE'
    cosine.location=(-600,670)
    link(inc.outputs['Value'],cosine.inputs[0])
    holes=new('ShaderNodeValToRGB')
    holes.label='Open area of crossed wire at incidence'
    holes.location=(-420,670)
    cr=holes.color_ramp
    # Project two crossing sets of round wires. Even on the rolled-over
    # side of the bowl, light from the ground passes between the strands.
    cr.elements[0].color=(.012,.012,.012,1.)
    cr.elements[1].color=(.49,.49,.49,1.)
    for x,y in [(.22,.044),(.44,.182),(.62,.312),(.81,.415)]:
        cr.elements.new(x).color=(y,y,y,1.)
    link(cosine.outputs[0],holes.inputs[0])
    clear=new('ShaderNodeBsdfTransparent')
    clear.location=(368,455)
    mix=new('ShaderNodeMixShader')
    mix.location=(630,330)
    out.location=(860,330)
    # Open area falls away where the fine mesh is doubled under a
    # retaining strip. Integrate those wires into the same surface.
    draw=new('ShaderNodeAttribute')
    draw.attribute_name='STERN_Aperture'
    draw.location=(-415,950)
    area=new('ShaderNodeMath')
    area.operation='MULTIPLY'
    area.location=(20,650)
    link(holes.outputs[0],area.inputs[0])
    link(draw.outputs['Fac'],area.inputs[1])
    link(area.outputs[0],mix.inputs[0])
    # The two families of metal wires scatter sunlight and the lunar
    # return across the bowl in different directions. Average both at
    # sub-pixel scale. The axes are fixed in each reflector's frame.
    # Use the integrated return of the round wires. A solid metal surface
    # with the parabola's grazing Fresnel response leaves a big white
    # crescent right across the holes. Only the real rim is solid there.
    screen=new('ShaderNodeBsdfAnisotropic')
    second=new('ShaderNodeBsdfAnisotropic')
    screen.location=(0,180)
    second.location=(0,-300)
    bias=new('ShaderNodeAttribute')
    bias.attribute_name='STERN_Weave'
    bias.location=(-570,-360)
    tint=new('ShaderNodeVertexColor')
    tint.layer_name='STERN_Anneal'
    tint.location=(-580,-660)
    for i,bsdf in enumerate((screen,second)):
        link(tint.outputs['Color'],bsdf.inputs['Color'])
        link(finish,bsdf.inputs['Roughness'])
        xform=new('ShaderNodeVectorTransform')
        xform.vector_type='VECTOR'
        xform.convert_from='OBJECT'
        xform.convert_to='WORLD'
        xform.location=(-295,-275-i*320)
        bsdf.label=('Warp','Weft')[i]
        xform.inputs[0].default_value=(1-i,i,0)
        link(xform.outputs[0],bsdf.inputs['Tangent'])
        bsdf.inputs['Anisotropy'].default_value=.54 if i==0 else .41
        link(bias.outputs['Fac'],bsdf.inputs['Rotation'])
    cloth=new('ShaderNodeMixShader')
    cloth.location=(368,-75)
    cloth.label='Average of warp and weft'
    cloth.inputs[0].default_value=.55
    link(screen.outputs[0],cloth.inputs[1])
    link(second.outputs[0],cloth.inputs[2])
    link(cloth.outputs[0],mix.inputs[1])
    link(clear.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs[0])
    return mat


def bowl_z(r):
    return .005 + BOWL_RISE * (r/BOWL_R)**2


def keeper(rails,m,i,j,ux,uy):
    """Short bare lengths of folded spline where the screen is tensioned
    against a radial member. The crown runs out into a round crimp.
    """
    exposed=({0,3,6},{2,5},{1,4,7},{0,4})
    if j not in exposed[i]:
        return
    outer=.299+.018*sin(j*3-i)
    start=.137+.012*sin(j+i) if (i+j)%3 else outer
    end=outer if start<.2 else .377
    prev=None
    for h in range(8):
        u=h/7
        r=start+(end-start)*u
        top=bowl_z(r)-.004
        radius=.0112*(1.35-.54*(r-.055)/(BOWL_R-.057))
        roll=.32*cos(i*3+j*1.3+u*2.1)
        rise=.15*sin(pi*u)-.12*cos(tau*u)
        row=rails.row((r*ux-y*uy*radius,r*uy+y*ux*radius,top+radius*(z+roll*y+rise))
                      for y,z in ((-.68,.04),(-.87,.72),(-.48,1.10),
                                  (.57,1.10),(.93,.64),(.68,.07)))
        if prev is not None:
            for n in range(5):
                finish='spline' if 0<n<4 and h!=6 else 'rib'
                rails.face((prev[n],row[n],row[n+1],prev[n+1]),m[finish])
        else:
            rails.face(tuple(row),m['rib'])
        prev=row
    rails.face(tuple(reversed(prev)),m['rib'])


def reflector(k, m, dish, i, screen):
    # Preserve the target and the common parabola. A slight draw along each
    # rib breaks up the reflected Sun, as on a preloaded mesh.
    ob = series('Reflector',dish)[0]
    clock = tau*RIB_INDEX[i]/RIB_COUNT
    sheet = Parts()
    grain = []
    tint = []
    aperture = []
    wire = V(screen.diffuse_color[:3])
    prev = None
    for j in range(BOWL_ROWS+1):
        r = BOWL_R - (BOWL_R-.056)*j/BOWL_ROWS
        z = bowl_z(r)
        def wire_point(t):
            u = r/BOWL_R
            v=(t-clock)*RIB_COUNT
            drape = (1-u)*u * (1-cos(v)) * (.0042*DRAW[i]+.0014*sin(3*t+i))
            # Screen bias follows tension at the rim and adjacent ribs.
            skew = 4.3*sin(RIB_COUNT*(t-clock)) * sin(u*pi) + 1.8*cos(3*t+i)
            grain.append(.5 + (WEAVE[i]+skew)/360.)
            # Slight darkening at each radial fold and at the receiver.
            # Unequal tension at the ties twists the highlights out of line.
            fold=(.5+.5*cos(v))**4
            base_tone=1.03+.19*sin(3*t+.7*i)+.086*cos(5*t+i+1.6*u)
            mask=base.smooth((u-.21)/.52)
            value=(base_tone-.43*fold)*(.15+.85*mask)
            # Wire bunched at the centre binding and in narrow strips
            # along the webs. The free spans open towards the perimeter.
            bias=.83+.118*cos(2*t+rad(WEAVE[i])*2)+.061*sin(5*t+i)
            cuff=base.smooth((u-.22)/.34)
            seam=base.smooth((u-.90)/.10)
            aperture.append(bias*(.23+.77*cuff)*(1-.46*fold)*(1-.38*seam))
            tint.append((*(wire*(WIRE_RETURN[i]*value)),1.))
            return (r*cos(t),r*sin(t),z-drape)
        row = sheet.row(wire_point(tau*h/BOWL_SEGMENTS) for h in range(BOWL_SEGMENTS))
        if prev is not None:
            sheet.bridge(prev,row,screen)
        prev=row
    sheet.solid(k,'Woven reflector',dish,existing=ob)

    attr = ob.data.attributes.new('STERN_Weave','FLOAT','POINT')
    attr.data.foreach_set('value',grain)
    attr = ob.data.attributes.new('STERN_Aperture','FLOAT','POINT')
    attr.data.foreach_set('value',aperture)
    color = ob.data.color_attributes.new(name='STERN_Anneal',domain='POINT',type='FLOAT_COLOR')
    color.data.foreach_set('color',[x for rgba in tint for x in rgba])

    hem = series('Wire rim', dish)[0]
    hem.data.bevel_depth = .0074
    hem.data.materials[0] = m['hem']
    # The swage is a little tighter on one side of a retaining tab.
    points = hem.data.splines[0].points
    for j,pt in enumerate(points):
        a=j*tau/len(points)
        pt.radius=1.+.038*sin(13*a+.68*i)+.042*cos(7*a+1.1*i)
    hem.location.z = -.001
    # A channel swages the wire and traps each tapered web at the rim.
    rails = Parts()
    rails.turn([(BOWL_R+.003,.103),(BOWL_R+.003,.115),(BOWL_R-.006,.117),
                (BOWL_R-.006,.106),(BOWL_R-.003,.103,m['steel'])],
               m['rib'],n=BOWL_SEGMENTS)
    # Wire doubled back under the swage. Narrow shadowed bevel is visible
    # where the near side of the polished hem reflects the Moon.
    rails.turn([(BOWL_R-.002,.104),(BOWL_R-.005,.115),
                (BOWL_R-.011,.112),(BOWL_R-.014,.108),
                (BOWL_R-.014,.105)],m['web'],n=BOWL_SEGMENTS)
    for j,rib in enumerate(series('Parabolic rib',dish)):
        t = clock - pi/2 + j*tau/RIB_COUNT
        ux,uy = cos(t),sin(t)
        rib.data.bevel_depth=.0112
        rib.data.materials[0]=m['rib']
        spline=rib.data.splines[0]
        for n,pt in enumerate(spline.points):
            f=n/(len(spline.points)-1)
            r=.055+(BOWL_R-.057)*f
            pt.co=(r*ux,r*uy,bowl_z(r)-.004,1.)
            pt.radius=1.35-.54*f
        keeper(rails,m,i,j,ux,uy)
        # The crimp sleeves interrupt a few of the narrow radial glints.
        for q,r in enumerate((.137+.012*sin(j+i),.299+.018*sin(j*3-i))):
            step=(.011 if q==0 else .009)+.003*sin(7*i-4.8*j+q)
            ends=[(x*ux,x*uy,bowl_z(x)-.003) for x in (r-step,r+step)]
            rails.stud(*ends,.0153 if q==0 else .0119,
                       m['tie'] if (i+j+q)%3==0 else m['rib'],n=10)
        # Rear flange of the spoke deepens towards the hub.
        prev=None
        for n in range(10):
            u=n/9
            r=.058+u*(BOWL_R-.060)
            top=bowl_z(r)-.005
            bottom=top-(.013+.026*(1-u)**1.55)
            row=rails.row((r*ux-s*uy,r*uy+s*ux,z)
                          for s,z in [(-.0045,bottom),(.0045,bottom),
                                      (.0045,top),(-.0045,top)])
            if prev is not None:
                rails.bridge(prev,row,m['rib'])
            prev=row
        # Offset crimps wrap the hem ends. Short areas stay bare at a join.
        for side in (-1,1):
            a=t+side*(.041+.009*sin(i*1.8+j*1.3))
            c=V((BOWL_R*cos(a),BOWL_R*sin(a),.116))
            tangent=V((-sin(a),cos(a),0))*(.009+.0018*sin(j+side*i))
            rails.stud(c-tangent,c+tangent,.0112,
                       m['steel'] if (i+j+side)%4==0 else m['rib'])
        # Exposed ends of the clinching strip. Only a few short lengths
        # are bright along the darker continuous hem.
        if (3*i+j)%5 in (1,2):
            sweep=.077+.041*sin(1.37*j+i)
            path=[]
            for u in (0,.3,.7,1.):
                a=t-.074-u*sweep
                path.append(((BOWL_R+.002)*cos(a),(BOWL_R+.002)*sin(a),.118))
            rails.formed_tube(path,.0102,m['bright'] if j%2 else m['strap'],n=9)
    # The flattened closure on the rolled edge sits between two clips.
    # This short lap is too wide to maintain the round section of the rest.
    seam=clock+tau*(.35+(3,6,2,5)[i])/RIB_COUNT
    old=None
    for j in range(7):
        a=seam+(j-3)*.035
        row=rails.row(((BOWL_R+r)*cos(a),(BOWL_R+r)*sin(a),z) for r,z in
                      ((.01,.124),(.011,.104),(-.008,.103),(-.015,.123),(-.013,.128),(.007,.128)))
        if old is not None:
            rails.bridge(old,row,m['strap'] if j==1 or j>=6 else m['rib'])
        else:
            rails.face(tuple(reversed(row)),m['steel'])
        old=row
    rails.face(tuple(old),m['steel'])
    rails.solid(k,'Channel and rib webs',dish)


def receiver(k, m, dish, i):
    cap = series('Horn cap',dish)[0]
    cap.material_slots[0].link = 'OBJECT'
    cap.active_material = m['ferrule'] if i in DARK_CAPS else m['brite']
    k._bevel(cap,.003)
    horn = series('Feed horn',dish)[0]
    horn.material_slots[0].link = 'OBJECT'
    horn.active_material = m['ivory'] if i in DARK_CAPS else m['pale']
    # The receiver under the cloth takes the four-way spider. The white
    # spindle passes through a black boot and a pair of locking flanges.
    collar=m['ferrule'] if i in DARK_CAPS else m['brite']
    stack=Parts()
    stack.turn([(.08,-.049),(.08,-.033,m['steel']),(.073,-.03),(.073,.028),
                (.065,.041),(.065,.053,m['steel']),(.058,.06),(.037,.06),
                (.035,.025),(.064,-.049)],m['rib'],n=32)
    stack.turn([(.055,.054),(.055,.064),(.043,.071),(.039,.077,m['black']),
                (.039,.084),(.032,.09),(.02,.09),(.02,.054)],collar,n=24)
    # Two-piece glare shield. The pale outer end and the annular gap
    # below it stand clear of the surrounding graphite.
    step=(.0,-.012,.007,-.004)[i]
    shroud=m['cap_satin'] if i in DARK_CAPS else m['pale']
    stack.turn([(.027,.186),(.039,.193),(.038,.201),(.033,.222+step,m['spun']),
                (.037,.224+step),(.037,.231+step,m['black']),(.033,.235+step,m['black']),
                (.033,.253+step),(.042,.256+step,shroud),(.041,.282,shroud),
                (.038,.295,collar),(.037,.302),(.028,.302),(.024,.186)],
               m['pale'],n=24)
    # Swage the end cap down over a small porcelain insert. The bevel,
    # instead of the whole stalk, picks up the broad reflection below.
    stack.turn([(.037,.310),(.039,.314),(.038,.318,collar),(.029,.324),
                (.019,.324),(.019,.315)],m['spun'],n=24)
    stack.stud((0,0,.318),(0,0,.325),.020,shroud,n=16)
    # Bright swaged collar on the exposed shank, staggered below the
    # overlap in the two-piece dielectric cover.
    z=.156+.68*step
    stack.turn([(.025,z-.021),(.037,z-.017),(.037,z-.006,m['spun']),
                (.031,z+.006),(.027,z+.018),(.022,z+.018),(.021,z-.021)],collar,n=16)
    # Clock each split clamp independently. A dark insulating gasket
    # behind the ferrule, then the short paired ears of the pinch screw.
    stack.turn([(.024,z-.036),(.032,z-.036),(.032,z-.014),(.023,z-.014)],
               m['black'],n=16)
    angle=rad((66,181,29,120)[i])
    q=Quaternion((0,0,1),angle)
    p=V((0,0,z-.01))
    for s in (-1,1):
        stack.plate(chamfered(.021,.009,.002),-.008,.008,collar,
                    rot=q,org=p+q@V((.041,s*.007,0)))
    stack.stud(p+q@V((.044,-.016,0)),p+q@V((.044,.016,0)),.006,m['steel'],n=6)
    # Four gussets at the base of each axial horn. Retain a single central
    # stalk above the boot, with no obstruction across the aperture.
    for j in range(4):
        a=tau*(j+.5)/4+tau*RIB_INDEX[i]/RIB_COUNT
        q=Euler((pi/2,0,a)).to_quaternion()
        stack.plate([(.022,.061),(.057,.061),(.054,.079),(.026,.134),(.021,.134)],
                    -.005,.005,m['rim'] if j%2 else collar,rot=q)
        x,y=.047*cos(a),.047*sin(a)
        stack.stud((x,y,.064),(x,y,.073),.0065,m['cap'],n=6)
    stack.solid(k,'Horn and waveguide couplings',dish)
    k._bevel(series('Receiver',dish)[0],.004)


def square_feed(k,m,head):
    # Clearance flats around the four hem channels, retaining the 28 cm face.
    shell=part('Central feed')
    housing=Parts()
    housing.plate(chamfered(.28,.28,.039),-.151,.151,m['ivory'])
    housing.solid(k,'Central feed shell',head,existing=shell,angle=0)
    shell.modifiers[0].width=.005
    part('Feed face').active_material=m['face']
    # Retaining land around the insulated square. A slight recess protects
    # the face and only the rolled bevels catch light at a grazing angle.
    lid=Parts()
    rims=[]
    for h,w,c in ((.287,.27,.015),(.298,.267,.015),(.302,.26,.013),
                  (.302,.232,.012),(.297,.226,.012),(.293,.226,.012)):
        rims.append(lid.row((x,y,h) for x,y in chamfered(w,w,c)))
    for j,mat in enumerate(('dark','bright','bezel','al','dark')):
        lid.bridge(rims[j],rims[j+1],m[mat])
    lid.solid(k,'Retaining land',head,angle=0)
    k._bevel(part('Feed face'), .003)
    # The square lid and the foot have separate tooling, fasteners and finish.
    detail=Parts()
    detail.plate(chamfered(.288,.288,.026),.266,.276,m['steel'])
    detail.plate(chamfered(.286,.286,.021),.276,.289,m['al'])
    detail.plate(chamfered(.293,.293,.032),-.038,.013,m['steel'])
    detail.plate(chamfered(.26,.26,.018),-.058,-.038,m['dark'])
    for i in range(4):
        a=i*pi/2
        for offset in (-.082,.082):
            x=.133*cos(a)-offset*sin(a)
            y=.133*sin(a)+offset*cos(a)
            detail.stud((x,y,.286),(x,y,.296),.005,m['steel'],n=6)
    detail.solid(k,'Feed flange and studs',head,angle=0,bevel=.0014)
    # Folding seams of the light shell. Keep the face and most of the
    # four sides plain, with shallow sockets only at the foot.
    seams=Parts()
    for j in range(4):
        a=(j+.5)*pi/2
        q=Euler((pi/2,0,a+pi/2)).to_quaternion()
        r=.1694
        c=V((r*cos(a),r*sin(a),.143))
        seams.plate(chamfered(.027,.222,.006),0,.0032,m['al'],rot=q,org=c)
        for offset in (-.104,.104):
            pin=c+V((0,0,offset))
            seams.stud(pin,pin+.006*V((cos(a),sin(a),0)),.006,m['rim'],n=6)
    for j in (1,3):
        a=j*pi/2
        q=Euler((pi/2,0,a+pi/2)).to_quaternion()
        c=V((.136*cos(a),.136*sin(a),.044))
        seams.plate(chamfered(.123,.048,.01),0,.0115,m['cap'],rot=q,org=c)
        seams.plate(chamfered(.097,.027,.006),.011,.0135,m['dark'],rot=q,org=c)
    seams.solid(k,'Corner folds and bases',head,angle=0,bevel=.0009)
    # Folded cover retained around the outside of the feed. The thin
    # presser strips end just short of the corner folds. Two separate
    # lengths of uncoated return stay visible along the edges of the lid.
    fold=Parts()
    for j in range(4):
        a=j*pi/2
        q=Euler((pi/2,0,a+pi/2)).to_quaternion()
        c=V((.139*cos(a),.139*sin(a),.249))
        fold.plate(chamfered(.21,.032,.007),0,.004,m['dark'],rot=q,org=c)
        fold.plate(chamfered(.186,.016,.006),.0035,.006,m['strap'],rot=q,org=c)
        for side in (-1,1):
            xy=V((.118*cos(a),.118*sin(a),.302))
            p=xy+V((-sin(a),cos(a),0))*(.069*side+.003*sin(j+side))
            fold.stud(p-V((0,0,.006)),p+V((0,0,.003)),.007,m['bright'],n=8)
        if j in (1,2):
            # One corner of the side cover is doubly folded.
            p=c+q@V((-.061 if j==1 else .044,-.014,0))
            fold.plate(chamfered(.034,.052,.005),0,.008,m['brite'],rot=q,org=p)
        if j in (1,3):
            # A thin cover sits just proud of the two broad side walls.
            # A shallow pressed fold reverses the light under the lid.
            # Leave the square aperture itself uninterrupted.
            path=[]
            for y,z in ((.139,.078),(.143,.083),(.144,.176),
                        (.151,.188),(.151,.206),(.144,.213),(.139,.217)):
                hw=.088 if z<.21 else .081
                path.append(fold.row((c+q@V((x,z-.249,y-.139))) for x in (-hw,hw)))
            for n,finish in enumerate(('rim','al','strap','steel','bright','strap')):
                fold.bridge(path[n],path[n+1],m[finish],closed=False)
            fold.bridge(path[-1],path[0],m['steel'],closed=False)
            for side in (0,1):
                edge=tuple(row[side] for row in path)
                fold.face(tuple(reversed(edge)) if side else edge,m['steel'])
            for side in (-1,1):
                p=c+q@V((.067*side,-.145,0))
                fold.stud(p,p+q@V((0,0,.009)),.009,m['rim'],n=8)
    fold.solid(k,'Feed cover bands',head,angle=0)


def high_gain(k,m):
    # Existing outer gimbal, held at one reconstructed pointing throughout.
    # The deployment pivot and mounting azimuth are unchanged.
    head=part('DishHead')
    q=head.rotation_euler.to_quaternion() @ Euler(tuple(map(rad,HEAD_AIM))).to_quaternion()
    head.rotation_euler=(q @ Quaternion((0,0,1),rad(HEAD_ROLL))).to_euler()
    square_feed(k,m,head)
    spider(k,m,head)
    screen=screen_finish(k)
    for i in range(DISH_COUNT):
        dish=part('Dish %d' % (i+1))
        reflector(k,m,dish,i,screen)
        receiver(k,m,dish,i)


def spider(k,m,head):
    """Formed channel flaring towards the square feed, with cable behind
    the load path. Leave a little of the pale insulation visible through
    the wire. The original tubular yokes pass up the centres.
    """
    frame,lines = Parts(),Parts()
    for i in range(DISH_COUNT):
        dish=part('Dish %d' % (i+1))
        u=dish.location.normalized()
        w=V((-u.y,u.x,0))
        def at(t,s,z):
            return t*u+s*w+V((0,0,z))
        rows=[]
        for t,a,z in [(.095,.069,.002),(.22,.055,-.015),(.488,.032,-.038),(.56,.03,-.041)]:
            rows.append(frame.row(at(t,s,z+d) for s,d in
                                 [(-a,-.019),(a,-.019),(a,.007),
                                  (a-.005,.007),(a-.005,-.012),
                                  (-a+.005,-.012),(-a+.005,.007),(-a,.007)]))
        frame.face(tuple(reversed(rows[0])),m['steel'])
        frame.face(tuple(rows[-1]),m['steel'])
        for j,(a,b) in enumerate(zip(rows,rows[1:])):
            frame.bridge(a,b,m['al'] if j==1 else m['steel'])
        # A retaining plate at the hub and two clamps on the coax.
        frame.stud(at(.548,0,-.066),at(.548,0,-.044),.032,m['cap'],n=12)
        s = 1 if i%2==0 else -1
        controls = [at(.24,s*.023,-.021),at(.267,s*.031,-.047),
                    at(.30,s*.032,-.057),at(.381,s*.030,-.058),
                    at(.49,s*.023,-.066),at(.55,s*.017,-.078),at(.585,0,-.05)]
        lines.formed_tube(catmull(controls),.008,m['black'],n=8)
        for t,y,z in ((.30,.032,-.057),(.49,.023,-.066)):
            lines.stud(at(t-.009,s*y,z),at(t+.009,s*y,z),.011,m['cap'])
    frame.solid(k,'Bracket channels',head,angle=0)
    lines.solid(k,'Coax under yokes',head)


def hinge(k,m,boom):
    part('Hinge').active_material=m['steel']
    k._bevel(part('Hinge'),.003)
    # Two fork ears run from the main bed out to the pin, above the
    # positive stop. In these axes +Y points aft and -Z down the boom.
    jaws,pins=Parts(),Parts()
    sideways=Euler((0,pi/2,0)).to_quaternion()
    for s in (-1,1):
        jaws.plate([(-.108,-.12),(.124,-.12),(.12,.025),(.073,.1),
                    (0,.124),(-.076,.095),(-.108,.033)],
                   .129*s-.024,.129*s+.024,m['steel'],rot=sideways)
        origin=V((.196*s,0,0))
        axis=Euler((0,s*pi/2,0)).to_quaternion()
        pins.turn([(.099,-.036),(.1,-.025,m['dark']),(.1,-.006),
                   (.108,0),(.108,.011,m['al']),(.102,.017),
                   (.087,.017),(.087,.031),(.073,.039),(.043,.039),
                   (.043,.008),(.081,-.034)],m['steel'],n=36,org=origin,rot=axis)
        pins.stud((s*.201,0,0),(s*.243,0,0),.047,m['al'],n=6)
        pins.stud((s*.242,0,0),(s*.248,0,0),.024,m['dark'],n=12)
        pins.stud((s*.128,-.049,-.145),(s*.142,-.049,-.145),.018,m['al'],n=6)
    jaws.solid(k,'Hinge clevis',boom,angle=0,bevel=.004)
    pins.solid(k,'Hinge bosses and pins',boom)
    k.box('Deployed stop',(0,-.073,-.14),(.266,.079,.083),m['steel'],boom,bevel=.008)
    k.box('Stop pad',(0,-.04,-.16),(.166,.023,.062),m['dark'],boom,bevel=.004)


def gimbal(k,m,boom):
    # End the box section at the base of the fork. Seat the transverse
    # bearing aft of the spider so the yokes clear it at this pointing.
    shaft=part('Boom')
    shaft.scale.z=1.254/1.424
    shaft.location.z=-.628
    shaft.modifiers[0].width=.014
    shaft.active_material=m['pale']
    # Bearing drum between the forks at the outboard end.
    bearings=Parts()
    bearings.stud((-.101,.122,-1.326),(.101,.122,-1.326),.081,m['steel'],n=28)
    for s in (-1,1):
        axis=Euler((0,s*pi/2,0)).to_quaternion()
        origin=V((.118*s,.122,-1.326))
        bearings.turn([(.085,-.042),(.085,-.033),(.076,-.026,m['cap']),
                       (.075,.028),(.072,.034,m['steel']),(.07,.05,m['al']),
                       (.054,.054),(.034,.054),(.032,.03),(.033,-.042)],
                       m['ivory'],n=32,org=origin,rot=axis)
        bearings.stud((s*.113,.122,-1.326),(s*.18,.122,-1.326),.036,m['steel'],n=16)
        bearings.stud((s*.177,.122,-1.326),(s*.186,.122,-1.326),.028,m['al'],n=6)
        bearings.stud((s*.16,.110,-1.316),(s*.16,.110,-1.238),.026,m['steel'],n=16)
        bearings.stud((s*.16,.110,-1.251),(s*.16,.110,-1.231),.03,m['cap'],n=8)
    bearings.solid(k,'Gimbal shaft and couplings',boom)
    frame=Parts()
    sideways=Euler((0,pi/2,0)).to_quaternion()
    for s in (-1,1):
        frame.plate([(1.22,-.045),(1.271,-.048),(1.353,.053),(1.384,.116),
                     (1.351,.182),(1.296,.177),(1.22,.034)],
                    .077*s-.015,.077*s+.015,m['al'],rot=sideways)
    frame.plate(chamfered(.173,.122,.018),-1.269,-1.231,m['al'])
    frame.solid(k,'Elevation trunnions',boom,angle=0,bevel=.004)
    # The pivot remains at the original factory datum. A stepped boss
    # seats the flange against the centre of the bearing.
    socket=Parts()
    socket.turn([(.052,-.127),(.064,-.121),(.064,-.101,m['black']),
                 (.068,-.096),(.068,-.084,m['al']),(.078,-.08),
                 (.082,-.073),(.082,-.052),(.042,-.052),(.042,-.125)],
                m['steel'],n=32)
    socket.solid(k,'Azimuth bearing',part('DishHead'))


def cable_run(k,m,boom):
    # Curved free lengths at each end give the connector bend radius.
    # Much less play in the clipped run than in a hanging cable.
    hardware=Parts()
    for s,wire in zip((-1,1),series('Feed cable')):
        # Pass around the exposed side of the pin. The inboard face of
        # the bed and the positive stop leave no room on the shield side.
        knots=[(.078*s,-.009,.142),(.078*s,.044,.142),(.081*s,.094,.114),
               (.083*s,.133,.05),(.081*s,.134,-.033),(.077*s,.1,-.101),
               (.073*s,.043,-.15),(.071*s,.008,-.167),
               (.070*s,-.016,-.236),(.084*s,-.018,-.382)]
        for j,z in enumerate(CLIPS):
            knots.append((s*.071,-.021,-z))
            if j+1<len(CLIPS):
                t=.47+.046*sin(5.3*j+s)
                # Give the splice room alongside the shaft. Bend it back
                # behind the box section at its midpoint. The second lead
                # bows the other way near the free end, ahead of the fork.
                if s<0 and j==1:
                    knots.extend([(-.085,-.015,-.646),(-.105,.012,-.691),
                                  (-.113,.022,-.752),(-.098,.011,-.788)])
                elif s>0 and j==3:
                    knots.extend([(.086,-.044,-.929),(.098,-.068,-.965),
                                  (.092,-.057,-1.003)])
                else:
                    knots.append((s*(.078+.004*sin(j+1.5*s)),-.025+.007*cos(1.9*j+s),
                                  -(z*(1-t)+CLIPS[j+1]*t)))
        knots.extend([(.103*s,-.029,-1.196),(.148*s,-.014,-1.204),
                      (.169*s,.032,-1.207),(.166*s,.085,-1.206),
                      (.16*s,.11,-1.224),(.16*s,.11,-1.241)])
        path=catmull(knots,steps=6)
        line=Parts()
        line.formed_tube(path,.012,m['jacket' if s<0 else 'braid'],n=12)
        identity(wire)
        line.solid(k,'Boom cable',boom,existing=wire)
        hardware.stud(knots[0],knots[1],.021,m['steel'],n=8)
        hardware.stud(knots[-1],knots[-2],.019,m['dark'],n=12)
        if s<0:
            splice=[v for v in path if -.794<v.z<-.648]
            hardware.formed_tube(splice,.017,m['tape'],n=12)
            for a,b in ((splice[0],splice[2]),(splice[-3],splice[-1])):
                hardware.stud(a,b,.018,m['black'],n=12)
            # The overlap and the crimp emerge near the outboard end.
            hardware.stud(splice[-6],splice[-3],.0185,m['strap'],n=10)
        else:
            for z in (.648,1.015):
                v=min(range(len(path)),key=lambda j:abs(-z-path[j].z))
                hardware.stud(path[v-1],path[v+1],.0148,m['black'],n=10)
    # Common strain relief at either end of the run.
    for z in (.237,1.161):
        hardware.plate(chamfered(.18,.116,.022),-z-.007,-z+.007,m['black'])
    # Keep the four inherited bands and stagger two extra narrow ones.
    clips=series('Boom band')
    straps=Parts()
    for i,z in enumerate(CLIPS):
        if i<len(clips):
            clip=clips[i]
            clip.active_material=m['steel' if i==2 else 'al']
            clip.scale=(1.095,.98,(.82,.54,.83,.71)[i])
        else:
            clip=k.box('Sleeve clip',(0,0,0),(.185,.142,.021),m['al'],boom,bevel=.003)
        clip.location.z=-z
        clip.rotation_euler.y=rad((1.2,-1.6,.75,1.8,-1.3,.32)[i])
        # A formed spring clip presses the jacket against the box section.
        # Turned ends catch the long reflection from beyond the head.
        if i in (0,2,3,5):
            q=clip.rotation_euler.to_quaternion()
            anchor=clip.location
            path=[]
            draw=.0018*sin(2*i+.7)
            for t,w,d in [(-.028,.155,.104),(-.021+draw,.181,.130),
                          (-.009,.204,.153),(.011,.204,.153),(.023,.158,.104)]:
                path.append(straps.row(anchor+q@V((x,y,t))
                            for x,y in chamfered(w,d,.024+draw)))
            for j in range(4):
                mat=m['bright'] if j==1 else (m['steel'] if i%2 else m['strap'])
                straps.bridge(path[j],path[j+1],mat)
        side=1 if i in (0,1,4) else -1
        hardware.stud((side*.066,-.066,-z),(side*.066,-.087,-z),.014,m['brite'],n=6)
        hardware.stud((side*.066,-.085,-z),(side*.066,-.091,-z),.008,m['dark'],n=8)
    straps.solid(k,'Spring returns',boom,angle=0)
    hardware.solid(k,'Cable fittings and glass splice',boom)


def arm(k,m):
    boom=part('HGA')
    hinge(k,m,boom)
    gimbal(k,m,boom)
    cable_run(k,m,boom)
    flats=Parts()
    for i,z in enumerate(FLATS):
        q=Euler((pi/2,0,0)).to_quaternion()
        p=((-1)**i*.004,0,-z)
        h=(.039,.069,.049)[i]
        flats.plate(chamfered(.054,h,.009),.052,.058,m['rim'],rot=q,org=p)
        flats.plate(chamfered(.045,h-.009,.006),.057,.061,m['strap' if i!=1 else 'web'],
                    rot=q,org=p)
    flats.solid(k,'Tooling flats',boom,angle=0,bevel=.0014)


def bell_radius(z):
    """Hermite fit through the shared section stations, in SM axes."""
    for (r1,z1,d1),(r2,z2,d2) in zip(STATIONS,STATIONS[1:]):
        if z<=z2+1e-6:
            t=(z-z1)/(z2-z1)
            return (r1*(1-t)**2*(1+2*t) + r2*t*t*(3-2*t)
                    + t*(1-t)*(z2-z1)*((1-t)*d1-t*d2))
    return STATIONS[-1][0]


def skirt_metal(k, name, color, metal, rough):
    """Broad draw along the extension, finer satin roll. Warmth is local to
    weld zones. Coordinate and temper fields travel with the engine.
    """
    mat=k.mat(name,color,metal,rough,noise=49,bump=.000119)
    nodes=mat.node_tree.nodes
    new,link=nodes.new,mat.node_tree.links.new
    metal_bsdf=nodes.get('Principled BSDF')
    metal_bsdf.inputs['IOR'].default_value=1.45
    pos=next(n for n in nodes if n.type=='TEX_COORD')
    grain=new('ShaderNodeVectorMath')
    grain.operation='MULTIPLY'
    grain.location=(-970,550)
    grain.inputs[1].default_value=(1,1,.36)
    link(pos.outputs['Object'],grain.inputs[0])
    rolled=new('ShaderNodeTexNoise')
    rolled.location=(-780,550)
    rolled.inputs['Scale'].default_value=5.7
    rolled.inputs['Detail'].default_value=3.4
    rolled.inputs['Roughness'].default_value=.63
    link(grain.outputs[0],rolled.inputs[0])
    value=new('ShaderNodeMapRange')
    value.location=(-550,550)
    value.inputs[3].default_value=.66
    value.inputs[4].default_value=1.34
    link(rolled.outputs[0],value.inputs[0])
    tint=new('ShaderNodeVertexColor')
    tint.location=(-485,735)
    tint.layer_name='STERN_Temper'
    mix=new('ShaderNodeMixRGB')
    mix.location=(-205,540)
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=1.
    link(tint.outputs['Color'],mix.inputs[1])
    link(value.outputs[0],mix.inputs[2])
    # Fainter circumferential work crosses the long draw. Keep the
    # modulation on the metal itself, with a softly variable roughness.
    grain2=new('ShaderNodeVectorMath')
    grain2.operation='MULTIPLY'
    grain2.location=(-960,1040)
    grain2.inputs[1].default_value=(.29,.29,3.65)
    link(pos.outputs['Object'],grain2.inputs[0])
    transverse=new('ShaderNodeTexNoise')
    transverse.location=(-730,1060)
    transverse.inputs['Scale'].default_value=9.
    transverse.inputs['Detail'].default_value=3.
    link(grain2.outputs[0],transverse.inputs[0])
    gain=new('ShaderNodeMapRange')
    gain.location=(-465,1050)
    gain.inputs[3].default_value=.90
    gain.inputs[4].default_value=1.10
    link(transverse.outputs[0],gain.inputs[0])
    trace=new('ShaderNodeMixRGB')
    trace.location=(-215,940)
    trace.blend_type='MULTIPLY'
    trace.inputs[0].default_value=1.
    link(mix.outputs[0],trace.inputs[1])
    link(gain.outputs[0],trace.inputs[2])
    link(trace.outputs[0],metal_bsdf.inputs['Base Color'])
    # Draw along the duct rather than across it. Supply the axis in world
    # space so the satin response turns with the vehicle.
    axis=new('ShaderNodeVectorTransform')
    axis.vector_type='VECTOR'
    axis.convert_from='OBJECT'
    axis.convert_to='WORLD'
    axis.location=(-420,-520)
    axis.inputs[0].default_value=(0,0,1)
    link(axis.outputs[0],metal_bsdf.inputs['Tangent'])
    metal_bsdf.inputs['Anisotropic'].default_value=.185
    return mat


def formed_radius(a,z,titanium):
    # The weld follows the same small departures from round as the
    # surrounding sheet. Both edges flatten into the retaining hoops.
    start,end = (EXIT,JOINT) if titanium else (JOINT,-.161)
    u = (z-start)/(end-start)
    t = sin(7*a+z*1.4)+.6*cos(5*a-.73*z)
    drum = .0011*t+.00053*sin(20*a+.23*z)
    phase,count=FORMS[titanium]
    sector=(a-phase)*count
    press = .00165*cos(sector)
    # A little local draw-down on either side of the clamped weld. Only
    # a fraction of the wall thickness, most visible along the terminator.
    press += .0016*sin(1.8*z+5*a)*cos(sector*2)+.0005*sin(50*a-1.9*z)
    return bell_radius(z) + sin(pi*u)*(drum+press)


def extension(k, m, *, titanium):
    """A cool, nearly clean rolled shell. Three changes of temper at the
    formed joints, with the largest exposure either side of the dark band.
    """
    if titanium:
        ob=part('Titanium extension')
        mat=skirt_metal(k,'Formed titanium','3D4348',.788,.66)
        bands=(EXIT,EXIT+.029,EXIT+.068,EXIT+.119,EXIT+.21,-2.51,-2.388,
               -2.25,-2.10,-1.988,-1.852,-1.746,-1.662,-1.598,-1.543,
               JOINT-.033,JOINT)
    else:
        ob=part('Niobium extension')
        mat=skirt_metal(k,'Aluminide on niobium','514E4D',.59,.53)
        bands=(JOINT,JOINT+.032,JOINT+.064,JOINT+.096,JOINT+.168,
               -1.22,-1.16,-1.07,-.99,-.886,-.84,-.783,-.70,
               -.625,-.596,-.565,-.532,-.493,-.427,-.355,-.277,-.215,-.161)
    rgb=V(mat.diffuse_color[:3])
    shell=Parts()
    temper=[]
    prev=None
    phase,count=FORMS[titanium]
    for z in bands:
        vs=[]
        for i in range(SHELL_STEPS):
            a=tau*i/SHELL_STEPS
            t=sin(7*a+z*1.4)+.6*cos(5*a-.73*z)
            radius=formed_radius(a,z,titanium)
            vs.append((radius*cos(a),radius*sin(a),z))
            level=.995+.014*t+.017*sin(19*a-.2*z)
            # A narrow heat-affected strip loses some of the blue cast
            # where each long weld was dressed down. Roll marks fade in
            # and out along it. The broader variation belongs to the gore.
            sector=(a-phase)*count/tau
            d=(sector-round(sector))*tau*radius/count
            trace=math.exp(-(d/.038)**2)
            scuff=.61+.25*sin(23.*z+5.*a)+.13*cos(39.*z+11*a)
            level += .085*sin(5*a+.17*z) + .078*cos(3*a+z)
            level += .055*cos(4*a+3.1*z) + .036*sin(10*a+.5*z)
            # Two different finishing tools went down the length of the
            # plate. One left a pale broken streak in the scuffed border.
            width=.065+.017*sin(8.*z+3.*a)
            heat=math.exp(-(d/width)**2)
            level -= heat*(.18-.08*sin(11*z+7*a))
            shade=rgb*level+V((.019,.014,.007))*trace*scuff
            for station,falloff,amount,delta in TEMPER:
                if (station<JOINT)!=titanium:
                    continue
                x=(z-station)/(falloff*(1+.11*cos(4*a+z)+.14*sin(7*a+1.2*z)))
                shade+=V(delta)*(amount*math.exp(-x*x)*(.88+.14*t))
            temper.append((*shade,1.))
        row=shell.row(vs)
        if prev is not None:
            shell.bridge(prev,row,mat)
        prev=row
    shell.solid(k,'Rolled outer sheet',ob.parent,existing=ob)
    data=ob.data
    color=data.color_attributes.new(name='STERN_Temper',domain='POINT',type='FLOAT_COLOR')
    color.data.foreach_set('color',[c for col in temper for c in col])


def bore(k,m):
    """Return the thin mouth edge to the factory 2.50 m bore exactly at EXIT."""
    shell=part('Dark divergent')
    mat=shell.active_material
    inner=Parts()
    heights=[-.161,-.214,-.304,-.44,-.565,-.68,-.84,-1.0,-1.16,-1.31,
             JOINT,-1.69,-1.852,-2.10,-2.306,-2.51,-2.66,EXIT+.035,EXIT]
    profile=[(bell_radius(z)-.016,z) for z in heights]
    profile[-1]=(BORE_R,EXIT,m['steel'])
    profile+=[(BORE_R+.013,EXIT,m['rim']),(BORE_R+.016,EXIT+.003)]
    inner.turn(profile,mat,n=144,close=False)
    inner.solid(k,'Diverging bore and mouth return',shell.parent,existing=shell)
    # Tuck the black throat's closing surface inside the boot.
    part('SPS throat').scale=(.991,.991,1.)


def nozzle_hoops(k,m,motor):
    # Keep all six factory hoops. The first two sit on the rolled end and
    # the next two clamp the dissimilar sections at the dark join.
    for ring,(r,z,thick,mat) in zip(series('SPS hoop'),[
            (BORE_R+.016,EXIT+.007,.0068,m['steel']),
            (BORE_R+.019,EXIT+.024,.014,m['dark']),
            (1.018,JOINT,.026,m['dark']),
            (1.001,JOINT+.041,.008,m['steel']),
            (.801,-.84,.005,m['bead']),
            (.684,-.565,.006,m['shadow'])]):
        ring.data.materials[0]=mat
        ring.data.bevel_depth=thick
        spline=ring.data.splines[0]
        for j,pt in enumerate(spline.points):
            a=j*tau/len(spline.points)
            pt.co=(r*cos(a),r*sin(a),z,1.)
            pt.radius=1.+.026*sin(6*a+z)
    bands=Parts()
    bands.turn([(BORE_R+.012,EXIT+.012),(BORE_R+.028,EXIT+.008,m['rim']),
                (BORE_R+.037,EXIT+.011),(BORE_R+.039,EXIT+.018),
                (BORE_R+.039,EXIT+.032),(BORE_R+.036,EXIT+.037,m['edge']),
                (BORE_R+.028,EXIT+.042),(BORE_R+.023,EXIT+.046),
                (BORE_R+.021,EXIT+.060),(BORE_R+.018,EXIT+.068,m['rim']),
                (BORE_R+.014,EXIT+.072,m['bead']),(BORE_R+.004,EXIT+.076)],
               m['clamp'],n=160)
    # The two metal shells end in separate returns under the expansion
    # ring. Keep a thin bright bearing edge against the interrupted shadow.
    bands.turn([(1.017,JOINT-.065,m['bead']),(1.032,JOINT-.058,m['edge']),
                (1.035,JOINT-.054),(1.034,JOINT-.042),
                (1.044,JOINT-.036),(1.048,JOINT-.029),
                (1.048,JOINT+.003),(1.043,JOINT+.016,m['rim']),
                (1.019,JOINT+.028,m['rim']),(1.014,JOINT+.036,m['heel']),
                (1.002,JOINT+.041),(.99,JOINT+.043),(.996,JOINT-.043)],
               m['clamp'],n=160)
    # Short overlapping shoes at the split in the dark hoop. The narrow
    # edges and the tie bolt break the highlight without ribbing the skirt.
    for a in (rad(8),rad(188)):
        q=Euler((pi/2,0,a+pi/2)).to_quaternion()
        org=V((1.042*cos(a),1.042*sin(a),JOINT-.014))
        def at(x,y,z):
            return org+q@V((x,y,z))
        for side in (-1,1):
            bands.plate(chamfered(.085,.051,.009),-.008,.012,m['clamp'],
                        rot=q,org=at(side*.055,.002,0))
            bands.plate(chamfered(.026,.041,.006),.01,.041,m['rim'],
                        rot=q,org=at(side*.032,.002,0))
            bands.stud(at(.078*side,0,.009),at(.078*side,0,.015),.009,m['bead'],n=8)
        bands.stud(at(-.066,0,.026),at(.071,0,.026),.008,m['steel'])
        bands.stud(at(.045,0,.026),at(.059,0,.026),.014,m['lap'],n=6)
        bands.stud(at(-.061,0,.026),at(-.045,0,.026),.013,m['bead'],n=6)
    bands.solid(k,'Clinch and expansion joint',motor)
    # The return catches a short, hand-burnished arc towards the Moon.
    # The polished part tapers back inside the oxidised edge at each end.
    arc=Parts()
    path=[]
    for j in range(58):
        a=rad(65+j*1.13)
        taper=base.smooth(min(j,57-j)/8.)
        r=BORE_R+.024+taper*(.0115+.0016*cos(a*28)+.0006*sin(a*52))
        path.append((r*cos(a),r*sin(a),EXIT+.034+.0019*sin(a*12)))
    arc.formed_tube(path,.0076,m['bright'],n=9)
    arc.solid(k,'Burnished upper lip',motor)


def welds(k,m,motor):
    # The width and polish of the almost flush bead vary along each joint.
    import random
    rng=random.Random(SEED)
    joints=Parts()
    def ridge(t,z,width,raise_by):
        row=[]
        base_r=formed_radius(t,z,z<JOINT)
        for side,h in [(-1,-.0017),(-.51,.74),(.18,1.),(.69,.54),(1.,-.0017)]:
            r=base_r+(h if h<0 else h*raise_by)
            a=t+side*width/r
            row.append((r*cos(a),r*sin(a),z))
        return joints.row(row)
    for titanium,(t0,n) in enumerate(FORMS):
        start,end,num = ((EXIT+.068,JOINT-.05,28) if titanium
                         else (JOINT+.049,-.333,19))
        for j in range(n):
            t=t0+j*tau/n
            strength=rng.uniform(.4,.78) if titanium else rng.uniform(.65,1.)
            prev=None
            for h in range(num+1):
                z=start+(end-start)*h/num
                a=t+.00055*sin(z*14+j)
                pressed=.72+.24*sin(16*z+3.7*j)+.12*sin(31*z+j)
                width=.0077*rng.uniform(.75,1.17)*(.73+.48*strength)
                lift=.0029*strength*rng.uniform(.50,1.14)*pressed
                if titanium:
                    # Where the welded sheet was dressed flush, the bead
                    # runs out into the temper mark and then picks up again.
                    keep=base.smooth(.62+.36*cos(z*11.7-4.8*j)+.20*sin(27*z+1.33*j))
                    width*=.48+.6*keep
                    lift=lift*keep-.00033*(1-keep)
                row=ridge(a,z,width,lift)
                if prev is not None:
                    if titanium:
                        finish=m['discolor'] if pressed<.55 else m['lap']
                    else:
                        finish=m['bead'] if rng.random()<.17 else m['weld']
                    for i in range(len(row)-1):
                        joints.face((prev[i],prev[i+1],row[i+1],row[i]),finish)
                prev=row
    joints.solid(k,'Rolled longitudinal welds',motor)
    # Two deeper, reworked sections of the girth weld. One is just beyond
    # the clamp, the other where the aft hem was closed up. The raised
    # bead is broken by dressing marks, with a darker heat-affected toe.
    for start,width,z in [(-.134,.639,JOINT-.072),(.963,.725,EXIT+.083)]:
        run=Parts()
        prev=None
        for j in range(65):
            a=start+width*j/64
            blend=base.smooth(min(j,64-j)/8.)
            span=.0133+.0017*sin(.77*j)+.0012*cos(1.55*j)
            vv=[]
            for lane,u in ((-1.5,0),(-.78,.39),(-.44,.89),(.12,1),(.63,.64),(1.24,0)):
                zz=z+span*lane+.0017*sin(.48*j)
                r=formed_radius(a,zz,True)-.0016+blend*u*(.0076+.0012*sin(1.91*j))
                vv.append((r*cos(a),r*sin(a),zz))
            row=run.row(vv)
            if prev is not None:
                polished='heel' if sin(.46*j)+cos(.79*j)>.4 else 'bead'
                for h,finish in enumerate(('discolor','shadow',polished,'bead','discolor')):
                    run.face((prev[h],row[h],row[h+1],prev[h+1]),m[finish])
            prev=row
        run.solid(k,'Raised weld arc',motor,angle=42)


def sps(k,m):
    motor=part('SPS')
    extension(k,m,titanium=True)
    extension(k,m,titanium=False)
    bore(k,m)
    nozzle_hoops(k,m,motor)
    welds(k,m,motor)


def socket_fairing(k,m,fitting):
    """Lug with a half-round toe, the flat end under the shield. Axes here
    are those of the socket. Open up the face to expose the inset pins.
    """
    layer=Parts()
    n=48
    arc=[]
    for i in range(n):
        a=i*tau/n
        x,y=cos(a),sin(a)
        r=.163 if y>=0 else min(.201,.168/max(abs(x),abs(y)))
        arc.append((r*x,r*y))
    rows=[]
    for z,outer in ((-.044,True),(.114,True),(.114,False),(-.044,False)):
        if outer:
            rows.append(layer.row((x,y,z) for x,y in arc))
        else:
            rows.append(layer.row((.12*cos(a*tau/n),.12*sin(a*tau/n),z) for a in range(n)))
    for j in range(4):
        layer.bridge(rows[j],rows[(j+1)%4],m['copper'] if j==3 else m['bead'])
    layer.turn([(.155,-.046),(.16,-.047),(.165,-.044),(.167,-.038),
                (.167,-.03),(.162,-.028),(.157,-.036)],m['copper'],n=48)
    layer.turn([(.127,-.054),(.127,-.041),(.117,-.038),(.105,-.049),
                (.105,-.054)],m['dark'],n=40)
    layer.turn([(.103,-.055),(.103,-.042),(.089,-.042),
                (.089,-.055),(.094,-.058)],m['brite'],n=40)
    for i in range(5):
        a=tau*i/5
        x,y=.054*sin(a),-.054*cos(a)
        layer.stud((x,y,-.056),(x,y,-.064),.024,m['al'],n=12)
        layer.stud((x,y,-.069),(x,y,-.076),.012,m['bright'],n=6)
    for x,y in ((-.128,-.129),(.128,-.129),(-.078,.12),(.078,.12)):
        layer.stud((x,y,-.042),(x,y,-.051),.011,m['bright'],n=6)
    return layer.solid(k,'Socket yoke',fitting,angle=30)


def socket_blanket(k,m,fitting,index):
    """Insulation turns up around the exposed round end of the socket.
    The two outer legs of the D terminate on the shield. Pinch the return
    into the main blanket behind the heel of the lug.
    """
    lining=Parts()
    rolled=index in RETURNS
    rows=24 if rolled else 17
    n=44 if rolled else 32
    prev=None
    for i in range(rows+1):
        u=i/rows
        s=base.smooth((u-.48)/.52)
        z=-.032+.327*u
        w=.168+.071*sin(1.7*u)**1.2
        h=.167+.016*sin(u*pi)
        y0=-.149*s
        curl=0
        if rolled:
            # Tuck the lip under the copper flange, curl it away from
            # the pin face, then draw the silvered folds back down the lug.
            curl=sin(min(1.,u/.38)*pi)**1.6
            z-=.007*(1-u)+(.044 if index==1 else .052)*curl
            seat=.005*max(0.,1-rows*u)
            w+=curl*(.041 if index==1 else .034)-seat
            h+=curl*(.031 if index==1 else .043)-seat
        def point(t):
            a=t*pi
            x=w*cos(a)
            y=y0+h*(1.-.89*s)*sin(a)
            # Short creases radiate back from the front clamp, offset
            # from the retaining pins on alternate panels.
            p=(index+.23)*2.51
            line=sin(13*a+p+u*1.1)+.5*sin(7*a+u*7.9+p)
            line+=.42*sin(4*a-11*u+1.3*p)
            dr=.0076*sin(pi*u)*line
            zz=z
            if rolled:
                fold=sin(9*a+u*5+1.27*p)+.71*sin(17*a-6*u+p)
                tuck=math.exp(-((a-(1.96 if index==1 else 1.18)+.81*u)/.12)**2)
                dr+=curl*(.0087*fold-.022*tuck)
                zz+=curl*(.0055*line+.009*tuck)
            return (x+dr*cos(a),y+dr*sin(a),zz)
        edge_a,edge_b=point(0),point(1)
        pts=[(edge_a[0]+.051,-.166,z),(edge_a[0]+.014,-.102-.053*s,z)]
        pts.extend(point(j/n) for j in range(n+1))
        pts.extend([(edge_b[0]-.014,-.102-.053*s,z),(edge_b[0]-.051,-.166,z)])
        row=lining.row(pts)
        if prev is not None:
            mat=m['foil_edge'] if i in (1,rows) else m['hood']
            if rolled and i<10:
                for j in range(len(row)-1):
                    seam=j in ((24,25,26) if index==1 else (12,13))
                    skin=m['flashing'] if seam else (m['foil_edge'] if i==3 else mat)
                    lining.face((prev[j],prev[j+1],row[j+1],row[j]),skin)
            else:
                lining.bridge(prev,row,mat,closed=False)
        prev=row
    return lining.solid(k,'Gathered socket insulation',fitting,angle=57)


def sockets(k,m):
    # The bed stays at its inherited clocking. Turn the pins out through
    # a relieved spot in the blanket, following the S69-32370 edge view.
    rot=Euler((-pi/2,0,0)).to_quaternion()
    offset=V((0,-.12,-.142))
    source=None
    for i,fitting in enumerate(series('Aft fitting')):
        for component in list(fitting.children):
            component.location=offset+rot@component.location
            component.rotation_euler=(rot@component.rotation_euler.to_quaternion()).to_euler()
        hood=socket_blanket(k,m,fitting,i)
        hood.rotation_euler=rot.to_euler()
        hood.location=offset
        if source is None:
            source=socket_fairing(k,m,fitting)
            source.rotation_euler=rot.to_euler()
            source.location=offset
        else:
            repeat(k,source,fitting)


def blanket_point(a,u,v,index):
    """Puffed sector tied down to the ring edges. Narrow the two adjacent
    flanks near the antenna bed, and draw folds in towards the socket.
    u in [0,1] from hub to rim, v in [-1,1] across the sector.
    """
    envelope = base.smooth((u-.385)/.208)
    a0 = -.509 + (.17*envelope if index==4 else 0.)
    a1 =  .509 - (.17*envelope if index==3 else 0.)
    phi=a0+(a1-a0)*(.5+.5*v)
    relief=base.smooth((abs(phi)-.101)/.136)
    r=.67+u*(.939+.24*relief)
    t=a+phi
    # Broad pulled folds and a second set confined to the lugs.
    puff = max(0.,sin(pi*u)*cos(v*pi*.5))**.5
    reach = math.exp(-((u-.82)/.227)**2-(phi/.28)**2)
    pinch = math.atan2(phi,.12+1-u)
    psi = .7*index+sin(index*2.06)
    crease = .0065*sin(15*u+v*9+psi)+.004*sin(v*26-5*u-2*psi)
    crease += .0031*sin(8*u+11*cos(4*v+u)+2.8*psi)
    crease += (.029 if index in DRAWN else .014)*sin(17*pinch+psi)*reach
    if index in DRAWN:
        crease += .012*math.exp(-((phi+.145-.1*u)/.037)**2)*sin(1.9*pi*u+.4*psi)
    crease *= (.77+.22*cos(tau*u))
    z=-.094-puff*(.206+.014*sin(psi+2.5*u)+crease+.014*sin(11*phi+psi))
    return V((r*sin(t),-r*cos(t),z))


def blankets(k,m):
    domes=series('Aft dome')
    assert len(domes)==DOME_COUNT
    for index,ob in enumerate(domes):
        a=math.atan2(ob.location.x,-ob.location.y)
        body=Parts()
        foil=ob.active_material
        prev=None
        for i in range(QUILT_ROWS+1):
            u=i/QUILT_ROWS
            row=body.row(blanket_point(a,u,2*j/QUILT_COLS-1,index)-ob.location
                         for j in range(QUILT_COLS+1))
            if prev is not None:
                for j in range(QUILT_COLS):
                    # Clockwise on the aft face. Bind the panel edges.
                    mat=foil
                    if i in (1,QUILT_ROWS) or j in (0,QUILT_COLS-1):
                        mat=m['foil_edge']
                    if j==QUILT_COLS//2+(5 if index in DRAWN else -3):
                        mat=m['flashing']
                    body.face((prev[j],prev[j+1],row[j+1],row[j]),mat)
            prev=row
        body.solid(k,'Dome blanket',ob.parent,existing=ob,angle=67)


def boot(k,m):
    sm=part('SPS boot').parent
    flex=Parts()
    # A shallow metal rim seats the six panels and carries the flexible skirt.
    flex.turn([(.605,-.237),(.65,-.218),(.666,-.23),(.671,-.22),
               (.68,-.164),(.699,-.152,m['steel']),(.709,-.135),
               (.709,-.101),(.65,-.09)],m['shadow'],n=96)
    flex.turn([(.577,-.34),(.586,-.322),(.6,-.33),(.61,-.325),
               (.611,-.301),(.625,-.289),(.647,-.294),(.65,-.28),
               (.639,-.263),(.652,-.249),(.673,-.249),(.673,-.228),
               (.659,-.211),(.622,-.199),(.562,-.238),(.558,-.346)],
              m['black'],n=96)
    flex.turn([(.561,-.348),(.578,-.358),(.59,-.351),(.594,-.333),
               (.585,-.328),(.574,-.328)],m['steel'],n=96)
    flex.solid(k,'Gimbal bellows and clamp',sm)


def shield(k,m):
    sm=part('Aft shield').parent
    rim=Parts()
    rim.turn([(1.861,-.109),(1.899,-.109),(1.905,-.102),
              (1.905,-.089),(1.89,-.077),(1.861,-.09)],m['steel'],n=144)
    for i in range(60):
        a=tau*(i+.5)/60
        x,y=1.878*cos(a),1.878*sin(a)
        rim.stud((x,y,-.103),(x,y,-.116),.009,m['al'],n=6)
    rim.solid(k,'Shield edge land',sm)
    blankets(k,m)
    sockets(k,m)
    boot(k,m)


def build():
    k = base.kit('STERN')
    m = finishes(k)
    high_gain(k, m)
    arm(k, m)
    sps(k, m)
    shield(k, m)
