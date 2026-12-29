"""Starboard main • gland, dust seal and ram.

Profile tables are in mm. Fixed parts measured UP from base.WIPER on Gear.S,
moving parts from the pin on Oleo.S. Azimuth zero looks inboard (toward -Y),
positive aft. Main action follows the shared parents. The oil bead shape
has a small secondary deflection keyed and registered on the landing clock.

region_oleo_wear packs two cylindrical charts. The castings share the
first. The second travels with the wipes on the polished ram. The ram
and the surface of its previous load print receive the reflected strip.
"""
import math
from math import cos, sin, pi, tau, radians, sqrt, atan
from random import Random

import bpy
from mathutils.bvhtree import BVHTree
from mathutils import Vector
import base
import shared
import craft
import region_oleo_wear as wear

N_RETAINERS = 10
N_GRIT, N_RED = 48, 4
N_BEADS = 7
N_FINES = 471
FILLET_MIN = 2.11     # mm of nominal chip size
N_WIPES = 8
N_NICKS = 3
N_DUST = 2
N_OIL_LINES = 2
N_NOTCHES = 2
N_PIN_HOLES = 2
PIN_CLOCK = -.621
PORT = -.478
SEED = 731376
CLOCK = -.087    # azimuth of the inboard socket screw
PITCH = tau / N_RETAINERS
# Leave two wider lands under the torque-link ears at azimuths -1.01,
# -2.13. The two C-spanner slots remain exactly opposite each other.
SPLIT=.145
STATIONS={i:CLOCK+i*PITCH for i in range(N_RETAINERS)}
STATIONS.update({6:-2.816,7:-pi+.689,8:-pi/2,9:-.689})
R = base.PISTON_R * 1000
TOP = (base.SLEEVE_TOP - base.WIPER) * 1000
STOP = base.CLEVIS_Z * 1000
PREFIX = 'OLEO_'


def xyz(angle, radius, h, side=0.):
    """Point at this azimuth, with optional tangential offset."""
    return (radius*sin(angle) + side*cos(angle), side*sin(angle) - radius*cos(angle), h)


class Part:
    """Batch pieces with common parenting. No dependency on context or mode."""
    def __init__(self, name, slides=False):
        self.name = PREFIX + name
        self.slides = slides
        self.v, self.f, self.mi, self.keys = [], [], [], []

    def vert(self, p):
        self.v.append(tuple(x*.001 for x in p))
        return len(self.v)-1

    def face(self, ids, mat):
        if mat not in self.keys:
            self.keys.append(mat)
        self.mi.append(self.keys.index(mat))
        self.f.append(tuple(ids))

    def join(self, a, b, mat, closed=True):
        for i in range(len(a) if closed else len(a)-1):
            j = (i+1) % len(a)
            self.face((a[i], a[j], b[j], b[i]),mat)

    def turn(self, section, n=144, start=0, end=None, deform=None, close=True, caps=False):
        """Section runs from foot up the outside, then down bore.
        Third field of a point is finish from that point onward."""
        circ = end is None
        angles = [start+tau*i/n for i in range(n)] if circ else [
            start+(end-start)*i/n for i in range(n+1)]
        rows = []
        for row in section:
            r,z = row[:2]
            rows.append([self.vert(deform(a,r,z) if deform else xyz(a,r,z)) for a in angles])
        for i in range(len(section) if close else len(section)-1):
            if len(section[i])>2:
                mat = section[i][2]
            self.join(rows[i],rows[(i+1)%len(rows)],mat,circ)
        if caps:
            if circ:
                self.face(reversed(rows[0]), section[0][2])
                self.face(rows[-1], mat)
            else:
                self.face([row[0] for row in rows],mat)
                self.face([row[-1] for row in reversed(rows)],mat)
        return rows

    def make(self, sharp=34., smooth=True):
        mesh = bpy.data.meshes.new(self.name)
        # Omit vertices skipped inside drilled and chipped regions.
        used = set(i for face in self.f for i in face)
        if len(used) != len(self.v):
            index = {k:i for i,k in enumerate(sorted(used))}
            self.v = [self.v[k] for k in index]
            self.f = [tuple(index[k] for k in face) for face in self.f]
        mesh.from_pydata(self.v, [], self.f)
        for k in self.keys:
            mesh.materials.append(MAT[k])
        mesh.polygons.foreach_set('material_index', self.mi)
        if smooth:
            mesh.polygons.foreach_set('use_smooth',[True]*len(self.f))
            mesh.set_sharp_from_angle(angle=radians(sharp))
        if any(k in WORN for k in self.keys):
            wear.uv(mesh, self.slides, STOP)
        mesh.update()
        ob = bpy.data.objects.new(self.name,mesh)
        COLL.objects.link(ob)
        ob.parent = base.part('Oleo.S' if self.slides else 'Gear.S')
        if not self.slides:
            ob.location.z = base.WIPER
        return ob


def shade(key, code, metal, rough, spread=.08, graining=(90,90,90),
          relief=.000055, coat=0., base_finish='steel'):
    # Object-space roughness travels with the parent, including on the ram.
    m = shared.finish(base_finish,PREFIX+key)
    m.name = PREFIX+key
    MAT[key] = m
    m.diffuse_color = shared._linear('#'+code)
    t = m.node_tree
    p = t.nodes.get('Principled BSDF')
    for node in list(t.nodes):
        if node.type not in {'BSDF_PRINCIPLED','OUTPUT_MATERIAL'}:
            t.nodes.remove(node)
    p.inputs['Base Color'].default_value = m.diffuse_color
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = .116
    coord = t.nodes.new('ShaderNodeTexCoord')
    coord.location = (-1240,0)
    scale = t.nodes.new('ShaderNodeVectorMath')
    scale.location = (-1020,0)
    scale.operation = 'MULTIPLY'
    scale.inputs[1].default_value = graining
    t.links.new(coord.outputs['Object'], scale.inputs[0])
    grain = t.nodes.new('ShaderNodeTexNoise')
    grain.location = (-800,0)
    grain.inputs['Scale'].default_value = 1.
    grain.inputs['Detail'].default_value = 3.4
    grain.inputs['Roughness'].default_value = .61
    t.links.new(scale.outputs[0],grain.inputs[0])
    r = t.nodes.new('ShaderNodeMapRange')
    r.location = (-420,0)
    for s,val in enumerate([.24,.76,rough-spread,rough+spread],1):
        r.inputs[s].default_value = val
    t.links.new(grain.outputs['Fac'],r.inputs[0])
    t.links.new(r.outputs[0],p.inputs['Roughness'])
    if relief:
        b = t.nodes.new('ShaderNodeBump')
        b.location = (-420,-320)
        b.inputs['Strength'].default_value = .37
        b.inputs['Distance'].default_value = relief
        t.links.new(grain.outputs['Fac'],b.inputs['Height'])
        t.links.new(b.outputs[0],p.inputs['Normal'])
        if coat:
            t.links.new(b.outputs[0],p.inputs['Coat Normal'])
    return m


WORN = {'Forged':1., 'Gunmetal':1., 'Tempered':.83, 'Shoulder':.85, 'Lapped':.68,
        'Bright':.42, 'Parkerised':.51, 'Rubbed':.72, 'Bronze':.48, 'Plated':.34}


def materials():
    shade('Forged', '868A8A', .655,.413,.103,(173,173,161),.000218)
    shade('Shoulder', 'ADB1AE',.78,.353,.094,(52,52,380),.000064,base_finish='alloy')
    shade('Gunmetal', '5D5E61', .72,.383,.106,(105,105,224),.000074)
    shade('Tempered', '74747B', .82,.331,.1,(61,61,495),.000045)
    shade('Lapped', 'B6B8B6',.88,.258,.074,(80,80,716),.000031)
    shade('Bright', 'CFCEC3',.88,.205,.051,(370,370,450),.000023)
    # The one service replacement has dull silver plating intact over
    # the face, lapped down to a narrow bright edge under the socket key.
    shade('Plated','D4D0BE',.65,.304,.057,(260,260,490),.000036)
    shade('Bronze', '9A8061',.78,.32,.089,(160,160,440))
    shade('Parkerised','393537',.55,.47,.094,(127,127,182))
    shade('Relief', '242225', .36,.55)
    shade('Rubber','302C2A',.035,.49,.086,(365,365,441),.000108,base_finish='rubber')
    shade('Dusted','584E45',.035,.535,.11,(715,715,515),.000116,base_finish='rubber')
    shade('Handled','3E3936',.035,.311,.086,(454,454,715),.000071,.076,'rubber')
    shade('HardChrome','CCD4DA',.96,.083,.032,(1180,1180,14.),.000008,.05,'chrome')
    shade('Stain','594432',.4,.36,.14,(175,175,370),.000122,.31)
    for key,col,trans,rough,relief in [('Oil','85633D',.47,.144,.000049),
                                      ('Film','DAAE6F',.88,.139,.000018),
                                      ('Trace','D9B996',.86,.162,.000011)]:
        m=shade(key,col,.02,rough,.046,(320,320,206),relief,.39)
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Transmission Weight'].default_value=trans
        p.inputs['IOR'].default_value=1.473
        p.inputs['Coat Roughness'].default_value=.094 if key=='Oil' else .078
    # Only the seven closed, pendant lenses are thick enough to show
    # colour with depth. Keep volume absorption out of the thin annuli.
    m=MAT['Honey']=craft.fluid(PREFIX+'Honey',color=(.955,.75,.41),depth_tint=285.,
                                ior=1.473,oil=0.,ripple=0.,drift_mm_s=0.)
    p=craft.principled(m)
    p.inputs['Roughness'].default_value=.08
    p.inputs['Coat Weight'].default_value=.24
    p.inputs['Coat Roughness'].default_value=.054
    p.inputs['Base Color'].default_value=(.99,.95,.84,1.)
    p.inputs['Transmission Weight'].default_value=.96
    # Surface of the tiny meniscus where the old film ran together.
    m=shade('Crown_oil','F3E4CA',.0,.058,.014,(110,110,184),.000004,.08)
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Transmission Weight'].default_value=.946
    p.inputs['IOR'].default_value=1.477
    p.inputs['Coat Roughness'].default_value=.052
    # The skirt is no longer a continuous liquid. Break coverage without
    # fading the polished central crown of the meniscus.
    t=m.node_tree
    transparent=t.nodes.new('ShaderNodeBsdfTransparent')
    transparent.location=(65,-385)
    mix=t.nodes.new('ShaderNodeMixShader')
    mix.location=(480,215)
    breakup=t.nodes.new('ShaderNodeMapRange')
    breakup.location=(-352,440)
    t.links.new(t.nodes.get('Noise Texture').outputs[0],breakup.inputs[0])
    for i,v in enumerate([.31,.71,.73,1.],1):
        breakup.inputs[i].default_value=v
    t.links.new(breakup.outputs[0],mix.inputs[0])
    t.links.new(transparent.outputs[0],mix.inputs[1])
    t.links.new(p.outputs[0],mix.inputs[2])
    t.nodes.get('Material Output').location=(710,215)
    t.links.new(mix.outputs[0],t.nodes.get('Material Output').inputs[0])
    # The older thin deposit is partly wiped off.
    t=MAT['Trace'].node_tree
    tr=t.nodes.new('ShaderNodeBsdfTransparent')
    tr.location=(228,-440)
    mix=t.nodes.new('ShaderNodeMixShader')
    mix.location=(520,130)
    grain=t.nodes.get('Noise Texture')
    coverage=t.nodes.new('ShaderNodeMapRange')
    coverage.location=(-95,520)
    for i,v in enumerate([.33,.69,.16,.64],1):
        coverage.inputs[i].default_value=v
    t.links.new(grain.outputs[0],coverage.inputs[0])
    t.links.new(coverage.outputs[0],mix.inputs[0])
    t.links.new(tr.outputs[0],mix.inputs[1])
    t.links.new(t.nodes.get('Principled BSDF').outputs[0],mix.inputs[2])
    t.nodes.get('Material Output').location=(730,130)
    t.links.new(mix.outputs[0],t.nodes.get('Material Output').inputs[0])
    m=shade('Ochre','D5A536',.025,.421,.084,(1215,1051,237),.000187,.22)
    t=m.node_tree
    p=t.nodes.get('Principled BSDF')
    ramp=t.nodes.new('ShaderNodeValToRGB')
    ramp.location=(-428,376)
    for element,pos,colour in zip(ramp.color_ramp.elements,(.271,.734),('#AA7328','#F2C56A')):
        element.position=pos
        element.color=shared._linear(colour)
    t.links.new(t.nodes.get('Noise Texture').outputs[0],ramp.inputs[0])
    t.links.new(ramp.outputs[0],p.inputs['Base Color'])
    shade('Waxed_edge','9C6C2E',.11,.498,.165,(715,741,481),.000271,.13)
    shade('Dry_chip','B98A42',.048,.55,.218,(680,482,417),.000293,.16)
    shade('Rubbed','9E9787',.61,.29,.09,(110,113,485),.000078)
    shade('Quartz','DCCCAC',.085,.471,.17,(522,550,810),.000206,.69)
    shade('Gneiss','9F9683',.06,.55,.165,(540,740,740),.00032,.45)
    shade('Silt','AF875B',.08,.69,.11,(510,510,790),.00036)
    shade('Sand','DCBD92',.036,.71,.16,(683,683,493),.000273)
    shade('Laterite','C96A43',.035,.55,.13,(730,730,480),.00021,.46)
    shade('Ochre_stone','AE6544',.05,.39,.11,(818,761,576),.00019,.55)
    shade('Flint','514441',.088,.481,.147,(688,612,744),.00024,.21)
    for key in ('Sand','Gneiss','Silt','Flint'):
        m=MAT[key]
        t=m.node_tree
        p=craft.principled(m)
        geo=t.nodes.new('ShaderNodeNewGeometry')
        geo.location=(-1130,616)
        # A single batch has many mineral fragments. The dark and light
        # facets of a given stone must still belong to the same material.
        shade0=t.nodes.new('ShaderNodeMixRGB')
        shade0.location=(-512,533)
        shade0.inputs[1].default_value=tuple(m.diffuse_color)
        shade0.inputs[2].default_value=shared._linear('#514237')
        t.links.new(geo.outputs['Random Per Island'],shade0.inputs[0])
        t.links.new(shade0.outputs[0],p.inputs['Base Color'])


def ferrule_section(a,r,z):
    # Shallow relieved land for the hard pipes on the aft-inboard quarter.
    plane = 159.7+.09*(r-174)
    # Leave a full seat where the 162 mm post laps into the mouth.
    plane += base.smooth((z-(TOP-26))/8.)*(162.76+.031*(r-173)-plane)
    reach = blend_min(r,plane/max(.5,cos(a-.203)),7.)
    return xyz(a,r+(reach-r)*base.smooth((z-102.)/18.),z)


def ferrule():
    b = Part('Stepped_ferrule')
    b.turn([(122,65,'Relief'),(160,65),(161,67,'Shoulder'),(168,67),
            (169.4,68.4),(169.8,69.7),(169.8,76),(169,77,'Stain'),
            (169,78.4,'Lapped'),(169.8,79.2,'Shoulder'),(169.8,112),
            (170.1,114),(171.1,116),(173.8,118),(179.8,119.9,'Gunmetal'),
            (185,121),(189.7,125,'Lapped'),(190.7,126.8,'Forged'),
            (190.7,133.2),(190,135),(187,138),(186.5,139.5),(186.5,219.5),
            (187,221.5),(189.5,225.7),(189.5,231.2,'Lapped'),
            (188.4,233,'Forged'),(178,TOP-2),(173,TOP-1),(166,TOP-1,'Parkerised'),
            (165.5,TOP),(121.5,TOP,'Relief')],176,deform=ferrule_section)
    b.make()


# Detail on radial faces. Section is (radius, axial distance, outgoing material).
def radial(a,h,offset=0.):
    def point(u,r,t):
        return xyz(a,t,h+r*cos(u),offset-r*sin(u))
    return point


def blend_min(x,y,k=2.):
    v = max(0.,1-abs(x-y)/k)
    return min(x,y)-v*v*k*.25


FLAT = 172.
HEAD_H = 40.5
# Counterbore and swept profile of both halves.
PERIM = 17.
CHAMFER = [(122,16,'Relief'),(154,16,'Parkerised'),(158,16),
           (159,16.4),(160.2,17.9,'Tempered'),(166.3,17.9),
           (167.6,18.6),(171.1,19),(173.6,21.3,'Lapped'),(174.6,22.4,'Gunmetal')]
CROWN = [(174.7,59.3,'Tempered'), (174.5,60.1), (173.6,61.2),
         (171,63.4,'Lapped'),(169.5,64,'Tempered'), (164.8,64,'Parkerised'),
         (164.3,64.5), (164.3,67.3), (122,67.3,'Relief')]
# Key the jaw slots and all ten counterbores into the same two solids.
LEVELS = [23.5,27.,30.6,31.2,32.1,32.9,39.,45.,50.,54.,57.5]
MID_SECTION = [(174.7,z,'Gunmetal') for z in LEVELS]
PROFILE = CHAMFER + MID_SECTION + CROWN


def bore(b, sector, edge):
    """Bridge a square window to an eased counterbore and a dark seating face."""
    rim = edge
    a = STATIONS[sector%N_RETAINERS]
    f = radial(a,HEAD_H)
    angles=[]
    for j in rim:
        x,y,z=b.v[j]
        angles.append(math.atan2(-x*cos(a)-y*sin(a), z-.001*HEAD_H))
    for r,t,material in [(15.48,FLAT,'Gunmetal'),(15.13,FLAT-.09,'Tempered'),
                         (14.04,FLAT-.96,'Lapped'),(13.7,FLAT-1.53,'Tempered'),
                         (13.7,164.7,'Parkerised'),(13.31,164.1,'Parkerised'),
                         (12.8,163.9,'Stain'),(6,163.9,'Relief')]:
        new = [b.vert(f(phi,r,t)) for phi in angles]
        b.join(rim,new,material)
        rim = new
    b.face(rim,'Relief')


def gland():
    """Two split bushes. Ten milled flats, two opposed radial tool slots."""
    b = Part('Gland_halves')
    hole = [atan((2*i/10-1)*PERIM/FLAT) for i in range(11)]
    flank = [.115,.135,.158,.168,.175,.18,.19,.205,.236,.258,.282,.302]
    # Three chisel bites. The cold bright facet lies on just one wall.
    scar = [(0,-.149,22.5,.012,.82),(0,-.126,22.4,.007,.46),(-1,.185,60.,.016,.71)]
    jaw = (-.288,-.202)
    for half in range(2):
        previous = None
        for panel in range(5):
            sector = half*5-4+panel
            a = STATIONS[sector%N_RETAINERS]
            left = (.5*(STATIONS[(sector-1)%N_RETAINERS]-a) if panel else
                    SPLIT+(half-1)*pi+.0049-a)
            right = (.5*(STATIONS[(sector+1)%N_RETAINERS]-a) if panel<4 else
                     SPLIT+half*pi-.0049-a)
            cuts = [left,right] + hole
            cuts += [u for v in flank for u in (-v,v) if left+.002<u<right-.002]
            for end in (left,right):
                if abs(end)>.324:
                    steps=math.ceil((abs(end)-.302)/.031)
                    cuts += [math.copysign(.302+j*(abs(end)-.302)/steps,end)
                             for j in range(1,steps)]
            if panel==0:
                cuts += [left+.0035,left+.006]
            if panel==4:
                cuts += [right-.0035,right-.006]
            notch = sector in (0,5)[:N_NOTCHES]
            if notch:
                cuts += [p+d for p in jaw for d in (-.006,-.003,.001,.004,.008)]
            marks = [s for s in scar[:N_NICKS] if s[0]==sector]
            for _,x,_,w,_ in marks:
                cuts += [x+w*k for k in (-1,-.66,-.24,.2,.4,.72,1)]
            cuts = sorted(set(round(u,8) for u in cuts))
            cols = []
            for n,u in enumerate(cuts):
                if previous is not None and n==0:
                    cols.append(previous)
                    continue
                col=[]
                for r,h,*_ in PROFILE:
                    # The turned wall runs into a 60 mm flat centred on each screw.
                    rr=blend_min(r,FLAT/cos(u),.38)
                    if notch and h<33 and r>=166:
                        side=min((u-jaw[0])/.007,(jaw[1]-u)/.007)
                        cut=blend_min(side,(32.33-h)/1.7,2.57)
                        rr = blend_min(rr,165.3,.5)+(rr-blend_min(rr,165.3,.5))*(1-base.smooth(cut+.4))
                    if r>166.3:
                        lap = min(u-left if panel==0 else 1,right-u if panel==4 else 1)
                        rr -= max(0.,.77-lap*184)
                        for _,x,z,w,d in marks:
                            rake=.41 if x<0 else -.59
                            dy=(h-z)/2.77
                            dx=(u-x)/w-rake*dy
                            pit=max(0.,1.-abs(dx)*.92-abs(dy)**1.46)
                            rr-=d*pit**.67
                    col.append(b.vert(xyz(a+u,rr,h)))
                cols.append(col)
            # Connect around, leaving the flat open for the counterbore.
            i0=cuts.index(round(hole[0],8))
            i1=cuts.index(round(hole[-1],8))
            j0=len(CHAMFER)
            j1=j0+len(LEVELS)-1
            for i,(c,d) in enumerate(zip(cols,cols[1:])):
                u=.5*(cuts[i]+cuts[i+1])
                for j,pt in enumerate(PROFILE):
                    if len(pt)==3:
                        mat=pt[2]
                    if i0<=i<i1 and j0<=j<j1:
                        continue
                    m=mat
                    k=(j+1)%len(c)
                    z=.5*(pt[1]+PROFILE[k][1])
                    if notch and jaw[0]-.002<u<jaw[1]+.002 and z<32.9 and pt[0]>165:
                        m='Lapped' if z>32 or u<jaw[0]+.004 else 'Parkerised'
                    for _,x,h,w,depth in marks:
                        if abs(z-h)<2.26:
                            dy=(z-h)/2.77
                            dx=(u-x)/w-(.41 if x<0 else -.59)*dy
                            if abs(dx+.32)+.73*abs(dy)<.56:
                                m='Lapped' if dx<-.18 else 'Tempered'
                    b.face([c[j],d[j],d[k],c[k]],m)
            rim = ([cols[i][j1] for i in range(i1,i0,-1)] +
                   [cols[i0][j] for j in range(j1,j0,-1)] +
                   [cols[i][j0] for i in range(i0,i1)] +
                   [cols[i1][j] for j in range(j0,j1)])
            bore(b,sector,rim)
            if panel==0:
                b.face(cols[0],'Parkerised')
            if panel==4:
                b.face(reversed(cols[-1]),'Parkerised')
            previous=cols[-1]
    b.make(29)


def retainers():
    """Captive ring, dark ledge behind the head and a six-sided recess."""
    plate = Part('Seating_washers')
    screws = Part('Hex_socket_retainers')
    rng = Random(SEED+1)
    for i in range(N_RETAINERS):
        a = STATIONS[i]
        f = radial(a,HEAD_H)
        plating = 'Plated' if i==1 else rng.choice(['Tempered','Tempered','Gunmetal','Rubbed'])
        if i==9: plating='Parkerised'
        lip = 'Bright' if i==1 else 'Lapped'
        plate.turn([(5.8,163.8,'Relief'),(12.04,163.8),(12.16,164.34,'Tempered'),
                    (12.16,165.42,lip),(11.72,165.77,'Rubbed'),
                    (10.48,165.77,'Parkerised'),(10.24,165.92),(9,165.92,'Relief'),
                    (5.8,165.06)],32,deform=f)
        u = rng.uniform(0,pi/3)
        # A few tenths variation in standing height above each captured washer.
        k = rng.uniform(-.22,.34)
        def head(phi,r,t):
            # Cold-raised burrs and a pair of dents on the edge that
            # catches the spanner. The replacement on the right is clean.
            psi=phi-u
            burr=0. if i==1 else (.22*max(0.,cos(psi+.43*i-1.16))**96
                       -.27*max(0.,cos(psi+.43*i-1.42))**65
                       +.12*max(0.,cos(psi-2.57))**60)
            return f(phi,r,t+base.smooth((t-169.5)/1.5)*burr)
        rows=screws.turn([(5.73,163.6,'Parkerised'),(5.73,165.42),(9.25,165.46),(9.44,166.11,plating),
                           (9.44,170.03+k),(9.24,170.61+k,lip),(8.59,171.19+k),
                           (7.91,171.4+k,plating),(7.22,171.4+k),
                           (7.07,171.26+k,'Tempered'),(6.89,171.27+k,lip),
                           (6.74,171.39+k,plating),(6.01,171.39+k)],
                         36,start=u,deform=head,close=False)
        screws.face(reversed(rows[0]),'Parkerised')
        ring=rows[-1]
        for r,t,m in [(5.39,171.37+k,plating),(4.93,170.93+k,lip),
                      (4.91,170.43+k,'Tempered'),(4.93,166.17,'Parkerised'),
                      (4.58,165.87,'Relief')]:
            loop=[]
            for j in range(36):
                phi = u+j*tau/36
                d = r*cos(pi/6)/cos((j%6-3)*tau/36)
                if j%6==0 and i!=1:
                    d+=.14*base.smooth((t-169.)/2.)
                if i==0 and j==4 and t>170.5:
                    d+=.29
                    t0=t-.17
                else:
                    t0=t
                loop.append(screws.vert(head(phi,d,t0)))
            for j in range(36):
                n=(j+1)%36
                finish=m
                if m=='Tempered' and (j//6-i)%6 in (0,2) and j%6<4:
                    finish='Rubbed'
                if m==lip and j in (3,4,5,6,16,17,18) and i!=1:
                    finish='Bright'
                screws.face((ring[j],ring[n],loop[n],loop[j]),finish)
            ring = loop
        screws.face(ring,'Relief')
    plate.make()
    screws.make(32)


def scraper():
    b=Part('Annular_scraper')
    b.turn([(134.3,7,'Relief'),(136,4.7,'Stain'),(139,3.9,'Tempered'),
            (141.6,4.5,'Lapped'),(142.1,5.2,'Parkerised'),(143.4,5.5,'Tempered'),
            (150.2,5.5,'Stain'),(152,6.2,'Lapped'),(155,8),(156,9.5,'Tempered'),
            (156,12.8,'Lapped'),(155,14,'Parkerised'),(153.4,14),(153.4,16.6),
            (135,16.6,'Relief')],192)
    b.make()
    b=Part('Nitrile_lip')
    b.turn([(R-.12,1,'Rubber'),(R+.88,0),(122,0,'Stain'),(124,.43),
           (125,1.3,'Rubber'),(126,1.45),(126.7,.4),(129,0),(132,.52),
           (133.6,1.86,'Parkerised'),(134,3.45,'Rubber'),(134.5,5.6),
           (137,7.2),(137,14),(R+.6,14)],192)
    b.make()


def lower_stop():
    """Loaded shoulder with blind holes for a tommy bar on opposite sides."""
    b=Part('Lower_stop',True)
    z=276.
    foot=[(120,237,'Parkerised'),(149,237),(152,237.2,'Tempered'),
          (158,241.2),(160.3,243.6,'Lapped'),(161,245,'Gunmetal'),
          (161,251.6),(160.1,252.5,'Stain'),(160.1,253.2,'Tempered'),
          (161,254.1,'Gunmetal'),(161,260)]
    head=[(161,292,'Gunmetal'),(161,298),(160.3,299.3,'Tempered'),
          (158,300.9),(157.6,302.8),(157.6,308,'Lapped'),(155,311),
          (147,STOP,'Tempered'),(133,STOP,'Parkerised'),(132,STOP-1.2),
          (130,STOP-1.2,'Lapped'),(129,STOP),(123,STOP,'Stain'),(118,STOP-1.1),
          (117,307,'Relief')]
    def ring(angles,r,h):
        return [b.vert(xyz(a,r,h)) for a in angles]
    res=10
    half=math.asin(16./161)
    around=[]
    for k in range(N_PIN_HOLES):
        a=PIN_CLOCK+k*tau/N_PIN_HOLES
        extra=[(j*(tau/N_PIN_HOLES-2*half)/84+half) for j in range(84)]
        around+= [a+math.asin((j*2/res-1)*16/161) for j in range(res)]
        around+= [a+d for d in extra]
    section=foot+head
    rows=[ring(around,r,h) for r,h,*_ in section]
    for j,pt in enumerate(section):
        if len(pt)>2:
            mat=pt[2]
        if j!=len(foot)-1:
            b.join(rows[j],rows[(j+1)%len(rows)],mat)
    bot,top=rows[len(foot)-1:len(foot)+1]
    sides={i:[b.vert(xyz(around[i],161,z-16+32*m/res)) for m in range(1,res)]
           for k in range(N_PIN_HOLES) for i in (k*(84+res),k*(84+res)+res)}
    for k in range(N_PIN_HOLES):
        a=PIN_CLOCK+k*tau/N_PIN_HOLES
        left=k*(84+res)
        right=left+res
        for i in range(right,right+84):
            j=(i+1)%len(around)
            wall=[bot[i],bot[j]]+sides.get(j,[])+[top[j],top[i]]+sides.get(i,[])[::-1]
            b.face(wall,'Gunmetal')
        edge=([top[q] for q in range(right,left-1,-1)]+sides[left][::-1]+
              [bot[q] for q in range(left,right+1)]+sides[right])
        point=radial(a,z)
        angles=[]
        for v in edge:
            x,y,h=b.v[v]
            angles.append(math.atan2(-x*cos(a)-y*sin(a),h-z*.001))
        for rad,dep,key in [(10.31,0,'Gunmetal'),(8.8,0,'Tempered'),(8.43,-.16,'Rubbed'),
                            (7.5,-.86,'Lapped'),(7.25,-1.47,'Tempered'),(7.25,-13,'Parkerised'),
                            (6.7,-13.5,'Stain'),(1.5,-16.5,'Relief')]:
            loop=[b.vert(point(u,rad,sqrt(161**2-(rad*sin(u))**2)+dep)) for u in angles]
            b.join(edge,loop,key)
            edge=loop
        b.face(edge,'Relief')
    b.make(28)


def socket():
    b=Part('Satin_socket',True)
    # A shallow run-out at the foot of the ground land. Stay inside
    # the casting envelope at the pin and at both scissor roots.
    b.turn([(134,0,'Forged'),(141,3),(142,5),(142,128),(141.88,133),
            (141.58,135.4),(141.25,136.8,'Tempered'),(140.16,138.74),
            (139.57,139.67,'Stain'),(139.48,140.28),(139.48,141.15,'Tempered'),
            (139.62,141.81),(139.81,142.94,'Lapped'),(140.11,143.61),
            (140.15,144.12,'Shoulder'),(140,146.15),(140,213),(140.4,219),
            (142,223),(145,225.8),(150,227),(151,228.4,'Lapped'),
            (151,232.8,'Shoulder'),(149.5,234.1,'Parkerised'),(148,234.5),
            (148,237.6),(124,237.6,'Relief'),(123,243)],144,close=False,caps=True)
    b.make()


def service():
    """Button-type grease point on a shallow spotface with copper washer."""
    b=Part('Grease_button')
    port=radial(PORT,163)
    b.turn([(16.35,184,'Forged'),(16.35,185.95,'Lapped'),(15.77,186.63,'Tempered'),
            (14.7,186.83,'Stain'),(12.8,186.83),(7.2,186),(7.2,184)],64,deform=port)
    b.turn([(13.47,186.45,'Parkerised'),(13.66,186.78,'Bronze'),(13.66,187.77),
            (13.4,188.02,'Rubbed'),(8,188.11),(8,186.53)],48,deform=port)
    # Turned chamfer against milled hex flats.
    def hexagon(u,r,t):
        return port(u,blend_min(r,11.14/cos((u-.28)%(pi/3)-pi/6),.17),t)
    b.turn([(11.41,187.96,'Tempered'),(12.7,188.56,'Rubbed'),(12.7,192.45,'Lapped'),
            (11.6,193.07,'Rubbed'),(10.46,193.44),(8.65,193.44,'Stain'),
            (8.04,193.18),(6.25,193.18),(6.25,187.76)],60,start=.28,deform=hexagon)
    b.turn([(7.86,192.1,'Tempered'),(7.82,194.36),(7.48,194.57,'Lapped'),
            (7.19,194.65),(7.19,195.54),(6.79,195.87),(6.23,196.01,'Rubbed'),
            (3.42,196.01),(3.1,195.8,'Relief'),(2.8,195.53)],40,deform=port,close=False,caps=True)
    b.make(32)

    cover=Part('Greaser_dust_cap')
    cover.turn([(8.36,193.71,'Rubber'),(8.66,194.08),(8.66,194.81),
                (8.46,194.97),(7.63,194.97),(7.63,193.77)],40,deform=port)
    cover.turn([(8.23,195.35,'Rubber'),(8.64,195.65),(8.76,196.41),
                (8.54,197.25,'Dusted'),(8.09,197.54,'Rubber'),(8.02,199.22,'Handled'),
                (7.66,199.97),(6.91,200.43),(6.01,200.69),(5.49,200.69,'Dusted'),
                (5.17,200.47,'Handled'),(1.28,200.47,'Dusted'),(1.11,200.27,'Rubber')],48,deform=port,close=False,caps=True)
    # Integral folded leash and thumbnail tab, in a plane normal to the greaser.
    def fold(profile,phase):
        last=None
        side=Vector((cos(PORT),sin(PORT),0))
        up=Vector((0,0,1))
        normal=Vector((sin(PORT),-cos(PORT),0))
        ray=cos(phase)*side+sin(phase)*up
        width=-sin(phase)*side+cos(phase)*up
        for i,(x,r,w,h) in enumerate(profile):
            low,high=profile[max(i-1,0)],profile[min(i+1,len(profile)-1)]
            tangent = ((high[0]-low[0])*ray+(high[1]-low[1])*normal).normalized()
            # Keep the grip flutes normal to the face even as their height varies.
            across=(tangent if phase>1 else ray).cross(width)
            center=Vector((0,0,163))+x*ray+r*normal
            row=[cover.vert(center+w*u*width+h*v*across) for u,v in (
                (1,-.4),(1,.48),(.91,.83),(.75,1.),(-.75,1.),(-.91,.83),
                (-1,.48),(-1,-.4),(-.9,-.91),(-.79,-1.),(.76,-1.),(.91,-.88))]
            if last is None:
                cover.face(reversed(row),'Rubber')
            else:
                cover.join(last,row,'Handled' if phase<1 and x>9.25 else 'Rubber')
            last=row
        cover.face(last,'Rubber')
    fold([(8,194.23,2.1,.58),(9,194.23,1.84,.54),(13,194.13,1.57,.49),
          (14.4,194.41,1.56,.46),(15.44,195.04,1.63,.47),(15.88,195.92,1.62,.5),
          (15.68,196.97,1.6,.45),(14.51,197.6,1.54,.48),(13.42,197.55,1.47,.51),
          (10,196.52,1.7,.49),(8.18,196.37,2.08,.55)],pi+.42)
    fold([(7.9,196.08,2.88,.73),(9.22,196.17,2.79,.65),
          (10.09,196.38,2.74,.61),(10.37,196.59,2.64,.81),(10.55,196.68,2.61,.83),
          (10.87,196.59,2.57,.62),(11.63,196.73,2.55,.64),
          (11.94,196.96,2.52,.85),(12.17,196.99,2.41,.87),(12.45,196.88,2.49,.58),
          (13.07,197.25,2.16,.48),(13.38,197.41,1.43,.33),(13.53,197.53,.57,.21)],.44)
    cover.make(37)


def lock_tab():
    """Folded stainless stop, tucked under the washer on the forward screw."""
    b = Part('Lock_tab')
    a=STATIONS[9]
    contour=[(163.76,50.1),(165.0,50.1),(165.6,52.4),(166.,53.15),(167.,53.6),
             (171.1,54.45),(172.5,55.3),(173.2,56.4),(173.2,60.8),
             (172.84,61.94),(171.6,63.58),(169.9,64.75),(165.86,64.78),
             (165.86,63.86),(169.13,63.78),(170.89,62.76),(172.03,61.15),
             (172.15,60.6),(172.15,56.9),(171.7,55.9),(170.74,55.4),
             (165.65,54.36),(164.4,53.8),(163.76,52.4)]
    prev=None
    for side in [-5.72,-5.5,-5.11,4.94,5.33,5.55]:
        row=[]
        for t,z in contour:
            # One corner lifted when the lock was turned up against the seat.
            w=.36 if abs(side)>5.4 else 0
            twist=max(0.,(side-2.1)/3.45)**1.8*base.smooth((z-55.)/5.6)
            row.append(b.vert(xyz(a,t-.16*w+.84*twist,z-w+.53*twist,side)))
        if prev is not None:
            for i in range(len(row)):
                j=(i+1)%len(row)
                b.face([prev[i],row[i],row[j],prev[j]],'Bright' if abs(side)>5.4 else 'Rubbed')
        else:
            b.face(row,'Tempered')
        prev=row
    b.face(reversed(prev),'Tempered')
    b.make()


def packing():
    """Shims seated in the undercut between shoulder and retaining nut.
    Leave the forward arc free for the link, crown pin and lock tab."""
    b=Part('Split_packing')
    for i,(start,stop) in enumerate([(-.515,.628),(.628,3.64)]):
        def rolled(a,r,z):
            lap=base.smooth((r-164.31)/3.)
            # A burnished short facet where the ring was pried out.
            side=max(0,1-min(abs(a-start),abs(a-stop))/.022)
            nose=.31*side+.27*max(0.,1.-abs(a+.298)/.009)
            draw=.083*sin(4*a)+.059*sin(11*a+.16*i)+.024*sin(63*a)
            return xyz(a,r+lap*(draw-nose),z-.26*side*lap+.06*lap*cos(3*a))
        b.turn([(164.22,65.11,'Parkerised'),(168.37,65.11),
                (168.86,65.25,'Rubbed'),(169.11,65.54,'Parkerised' if i==0 else 'Stain'),
                (169.12,66.64,'Tempered'),(168.89,66.86,'Parkerised'),
                (168.47,67.03),(164.22,67.03)],64 if i==0 else 112,start+.004,stop-.004,rolled,caps=True)
    b.make(31)


def stripe():
    """Yellow torque lacquer, inset chips, break and offset across the joint."""
    b=Part('Witness_lacquer')
    rng=Random(SEED+2)
    seat=seat_picker('Gland_halves','Stepped_ferrule',outer=206.)

    def daub(profile, a, width, chipping, fray=False):
        old=len(profile)>45
        if old:
            # The scratch that crosses the nut lifted brittle paint in flakes.
            for j in range(12):
                i=round(32.+(j-6)*.445)
                chipping.add((i,j))
                if j in (0,1,2,3,5,6,7,8,9,10):
                    chipping.add((i+1,j))
            chipping.update({(24,0),(24,1),(25,0),(26,0),(26,1),(27,0),
                             (37,11),(38,10),(38,11),(39,11),(39,10),(40,11)})
        elif not fray:
            chipping.update({(6,0),(7,0),(7,1),(8,0),(9,0),(26,10),(27,10),
                             (27,11),(28,11),(29,11),(18,8),(18,9),(18,10),(19,8)})
        # A flake corner must not share a through-edge with a second
        # flake diagonal to it. Join such gaps along the direction of use.
        while True:
            pinched=False
            for i,j in sorted(chipping):
                for h in (1,-1):
                    if ((i+1,j+h) in chipping and (i+1,j) not in chipping
                            and (i,j+h) not in chipping):
                        chipping.add((i+1,j))
                        pinched=True
            if not pinched:
                break
        prev=None
        er,el=0.,0.
        # The back of the enamel sinks into the machined surface. Close even
        # the tiny holes where flakes lifted, to give the edges thickness.
        back={}
        border=set()
        for i,z in enumerate(profile):
            er=er*.43+rng.uniform(-.43,.44)
            el=el*.58+rng.uniform(-.46,.51)
            tip=min(1.,(i+3)*.156,(len(profile)-i+4)*.118)
            bias=.055*(z-55)+.33*sin(z*.29)+.15*cos(z*1.76)
            tip*=.92+.062*sin(z*.326)+.062*cos(.187*z+.62)
            if fray:
                bias=.182*i
                er,el=.08*er,.08*el
            row=[]
            for j,(q,h) in enumerate([(-1.03,.019),(-.92,.231),(-.74,.385),
                                      (-.54,.29),(-.34,.317),(-.167,.386),
                                      (.04,.246),(.237,.272),(.432,.18),
                                      (.68,.36),(.87,.34),(.98,.17),(1.03,.02)]):
                d = bias + (width*tip + (el if q<0 else er))*q
                theta=a+d/172
                edge=rng.uniform(-.37,.16) if i==0 else (
                    rng.uniform(-.14,.38) if i==len(profile)-1 else rng.uniform(-.055,.055))
                # A narrow loose bristle gives a much finer edge than the brush.
                height=z+edge*(.016 if fray else .78-.58*q*q)
                if old and 24<i<39:
                    height+=.14*sin(2.51*q+.45*i)+.07*cos(16*q)
                radius=seat(theta,height)
                pt=b.vert(xyz(theta,radius+h*(.58 if fray else 1.)+rng.uniform(-.06,.048),height))
                back[pt]=b.vert(xyz(theta,radius-.174,height))
                row.append(pt)
            if prev is not None:
                for j in range(len(row)-1):
                    if (i,j) in chipping:
                        continue
                    ids=(prev[j],prev[j+1],row[j+1],row[j])
                    age=(j==0 or j==11 or (i-1,j) in chipping or (i+1,j) in chipping)
                    colour='Dry_chip' if age and ((13*i+7*j)%11<5) else 'Ochre'
                    if old and ((i-1,j) in chipping and (i+2*j)%5==0):
                        colour='Waxed_edge'
                    b.face(ids,colour)
                    b.face([back[k] for k in reversed(ids)],'Ochre')
                    for k,l in zip(ids,ids[1:]+ids[:1]):
                        if (l,k) in border:
                            border.remove((l,k))
                        else:
                            border.add((k,l))
            prev=row
        for u,v in sorted(border):
            b.face((v,u,back[u],back[v]),'Waxed_edge')

    daub([26+i*.62 for i in range(54)]+[59.48,60.03,60.6,61.18,61.62,62.07,62.59,63.21,63.69],
         CLOCK+.131,4.1,{(3,8),(10,11),(11,11),(12,10),(12,11),(13,9),(13,10),(13,11),
                        (14,10),(14,11),(15,11),(39,0),(40,0),(40,1),(41,0),(41,1),
                        (41,2),(42,0),(43,0),(48,6),(50,8),(50,9),(51,9),(51,10),(51,11),
                        (52,11),(53,11),(54,11),(54,0),(55,0),(55,1),(56,1),(56,0),
                        (57,0),(57,1),(57,2),(57,3),(58,0),(58,2),(59,0),(61,11)})
    daub([67.61,68.24,68.95,69.74]+[70.24+i*.61 for i in range(10)]+
         [76,76.55,77.06,77.7,78.35,78.85,79.23]+[79.91+i*.68 for i in range(17)],
         CLOCK+.145,3.39,{(4,4),(5,4),(19,0),(20,0),(20,1),(21,0),(22,0),
                          (30,9),(31,9),(36,2),(37,2),(37,1)})
    daub([87.1+i*.66 for i in range(11)],CLOCK+.154,.55,set(),True)
    daub([67.19,67.43,67.78,68.56,69.3],CLOCK+.13,.44,set(),True)
    daub([25.5,26.19,26.8,27.43,28.3],CLOCK+.127,.29,set(),True)
    daub([59.7+i*.39 for i in range(9)],CLOCK+.153,.69,set(),True)
    daub([27.1+i*.51 for i in range(7)],CLOCK+.097,.32,set(),True)
    daub([68.41+i*.43 for i in range(11)],CLOCK+.163,.34,set(),True)
    b.make(47)


def grease_trace():
    """Fresh streak within the broader dried stain, swept aft at the bead."""
    b=Part('Pressure_trace')
    rng=Random(SEED+6)
    seat=seat_picker('Stepped_ferrule',outer=202.)
    last=None
    for i in range(66):
        t=i/65.
        a=PORT+.025+.029*t+.133*t**2.31+.0016*cos(11*t)
        z=148.9-17.6*t**.79+.29*sin(t*8.)
        width=(2.4-.85*t+.49*cos(19*t)+rng.uniform(-.32,.34))*(1.-t**3.7)+.16
        row=[]
        for side,h in [(-1.,-.105),(-.91,.04),(-.37,.14),(.15,.24),(.8,.13),
                       (1.,-.12),(.61,-.39),(-.75,-.39)]:
            u=a+(width*side/186.)*.77
            h0=z+width*side*(.29+.61*t)
            r=seat(u,h0)
            row.append(b.vert(xyz(u,r+h*(.91-.44*t),h0)))
        if last is None:
            b.face(reversed(row),'Trace')
        else:
            b.join(last,row,'Trace')
        last=row
    b.face(last,'Trace')
    # Drawing from the cap downwards reverses the sectional winding.
    b.f=[face[::-1] for face in b.f]
    b.make(62)


def ridge(a):
    """Wetting angle and the clumps of stone dictate the wet stripe's outline."""
    def pool(at,width):
        return math.exp(-((a-at)/width)**2)
    taper = base.smooth((2.16-abs(a+.128))/1.34)
    clumps = .49*pool(-.595,.056)+.7*pool(-.189,.114)+.45*pool(.077,.06)+.46*pool(.425,.103)
    riffle = .125*cos(a*26)+.097*sin(a*55)+.041*cos(a*143)+.027*cos(a*251)
    # Heavy at the inboard groove, a broken wet rim around both flanks.
    scallop=.08*cos(141*a+1.26*sin(97*a))+.054*sin(274*a+.42*sin(319*a))
    scallop*=.76+.21*sin(23*a)
    return taper*(.57+.96*clumps+riffle+scallop+.35*pool(.238,.073)
                  -.28*pool(1.14,.23)-.25*pool(-1.35,.116))


def oily_edge():
    # The dark grease sits on the outside of the moulded lip. There is a
    # much thinner film of clear oil touching the piston 15 mm further in.
    b=Part('Lubricant_crescent')
    def edge(a,r,z):
        v=ridge(a)
        wet=base.smooth((3.6-z)/4.)
        return xyz(a,132.7+(r-132.7)*v,
                   2.35+(z-2.35)*v-.51*v*wet*(1+.65*cos(43*a)+.42*sin(137*a)))
    b.turn([(130.8,.25,'Stain'),(131.94,-.12,'Oil'),(133.34,-.58),
            (134.15,-.47),(134.77,-.16),(135.1,.26),(135.25,.86),
            (135.12,1.78),(135.32,3.6,'Stain'),(136.78,4.88),(134,5.3),(130,3.19)],
           516,-2.279,2.021,edge, caps=True)
    b.make(53)
    b=Part('Wet_fillet')
    def fillet(a,r,z):
        v = .28+.58*max(0.,cos(a+.13))+.08*sin(25*a)+.028*cos(101*a)
        v += .2*max(0.,cos(a*12+.2))**5
        return xyz(a,R+(r-R)*v,z*v)
    b.turn([(R-.13,-2.8,'Film'),(R+.08,-2.67),(R+.13,-2.25),
            (R+.21,-1.44),(R+.48,-.72),(R+.92,-.36),
            (R+1.61,-.12),(R+3,.11,'Stain'),(R-.12,1.8)],384,deform=fillet)
    ob=b.make(50)
    # The contact angle rolls under the seal as the ram starts to move.
    # The outer corners of the meniscus stay seated in the rubber.
    ob.shape_key_add(name='Contact')
    rise=ob.shape_key_add(name='Squeeze')
    rise.slider_min=-.7
    for pt in rise.data:
        x,y,z=pt.co
        a=math.atan2(x,-y)
        q=base.smooth(-z/.00245)*max(0.,cos(a-.19))**2
        q*=.69+.17*sin(15.*a)+.09*sin(57*a)+.05*cos(117*a)
        pt.co.z+=q*.0015
        r=math.hypot(x,y)*1000.
        # Flare the shoulder without opening the seal.
        if r>R:
            dr=.00041*q*base.smooth((r-R)/.16)
            pt.co.x+=dr*sin(a)
            pt.co.y-=dr*cos(a)
    for f,v in [(1,0.),(114,0.),(119,.73),(122,1.),(126,.36),(130,-.58),
                (135,-.05),(140,.47),(144,.08),(149,-.29),(154,.09),
                (160,.13),(165,-.12),(172,0.)]:
        rise.value=v
        rise.keyframe_insert('value',frame=f)
    keys=ob.data.shape_keys
    keys.name=PREFIX+'Wet_contact'
    keys.animation_data.action.name=PREFIX+'Oil_recoil'
    base.sync(keys)
    for j in range(N_OIL_LINES):
        # One line follows the wiper, the other is the faint print of the last
        # loaded stance, fixed to the shaft. Their gap closes on compression.
        b=Part('Wiped_oil' if not j else 'Previous_load_print',slides=bool(j))
        def ring(a,r,z):
            phi=a+2.1*j
            v=.54+.2*cos(7*phi-.32)+.18*sin(14*phi)+.11*cos(39*phi)+.092*sin(128*phi)
            fall=.39*sin(4*phi)+.19*sin(15*phi-.6)+.061*sin(119*phi)
            center=(1000*(base.WIPER-base.LOAD)-9.75) if j else -4.27
            return xyz(a,R+(r-R)*v-.059,center+fall+z*(.52+.68*v))
        if not j:
            b.turn([(R-.18,-.36,'Film'),(R+.08,-.33),(R+.2,-.22),
                    (R+.26,.02),(R+.19,.21),(R+.08,.31),(R-.18,.33)],384,deform=ring)
            b.make(50)
            continue
        # At the forward cluster of wipes the residue draws up in one shallow
        # convex meniscus. Its sloping upper shoulder catches the strip when the
        # camera sees the cylinder from high above. No lamp key or emission.
        section=[(-.18,-.36,-.14,-2.05),(.08,-.33,.28,-1.88),(.2,-.22,.649,-1.53),
                 (.26,.02,.697,-1.0),(.231,.14,.59,-.27),(.19,.21,.425,.9),
                 (.141,.27,.234,2.22),(.08,.31,.112,2.91),(-.18,.33,-.12,3.26)]
        # On the aft side a smaller accumulation clings to the lower
        # edge of the print. Its lower face favours the low grazing view.
        heel=[(-.11,-2.49),(.064,-2.24),(.188,-1.62),(.34,-.9),
              (.476,-.24),(.53,.11),(.46,.49),(.19,.92),(-.13,1.14)]
        columns=[]
        for k in range(448):
            a=tau*(k/448-.5)
            fillet=base.smooth((.142-abs(a+.706))/.076)
            row=[]
            bead=base.smooth((a-.047)/.064)*base.smooth((.258-a)/.088)
            bead*=1.-.35*(1.-bead)*(.89+.25*sin(38*a))
            for (dr,z,rr,hh),(r2,z2) in zip(section,heel):
                x,y,u=ring(a,R+dr,z)
                h=1000*(base.WIPER-base.LOAD)-9.75+hh+.18*sin(5*a)
                p0=(x,y,u)
                # A short flatter arc between two thicker pools.
                w=R*(a+.703)
                fillet_scale=fillet*(1.-(1.-fillet)*(.1-.08*cos(49.*a)-.053*sin(108.*a)))
                bridge=.00319*w*w*math.exp(-(w/9.7)**4)
                p1=xyz(a,R+rr+bridge*base.smooth((dr+.112)/.19),h)
                p2=xyz(a,R+r2,1000*(base.WIPER-base.LOAD)-9.75+z2+.18*cos(15*a))
                row.append(b.vert(tuple(a0+fillet_scale*(a1-a0)+bead*(a2-a0)
                                   for a0,a1,a2 in zip(p0,p1,p2))))
            columns.append(row)
        for k,(left,right) in enumerate(zip(columns,columns[1:]+columns[:1])):
            a=tau*((k+.5)/448-.5)
            m='Crown_oil' if abs(a+.709)<.095 or abs(a-.14)<.084 else 'Trace'
            for i in range(len(left)):
                q=(i+1)%len(left)
                b.face([left[i],right[i],right[q],left[q]],m)
        ob=b.make(38)
        base.catch(ob)
        # A little oil at the aft end is released by the arrest. It leaves
        # a thinner tail along the old contact line and gathers at one wipe.
        # The forward shoulder and the dry stain stay with the sliding metal.
        ob.shape_key_add(name='Held')
        drag=ob.shape_key_add(name='Drawn')
        for k,row in enumerate(columns):
            a=tau*(k/448-.5)
            if not .04<a<.28:
                continue
            w=base.smooth((a-.061)/.044)*base.smooth((.246-a)/.092)
            pooled=math.exp(-((a-.171)/.023)**2)
            skim=math.exp(-((a-.119)/.03)**2)
            dz=(2.04*pooled-1.15*skim+.17*cos(161.*a))*w
            for i,idx in enumerate(row):
                p=drag.data[idx].co
                h=base.smooth((.92-heel[i][1])/2.88)
                r=math.hypot(p.x,p.y)
                if r>R*.001:
                    r+=(r-R*.001)*w*(.31*pooled-.54*skim)
                # Below the last adhesion point the film leans slightly aft.
                phi=a+.011*h*pooled*w
                p.x=r*sin(phi)
                p.y=-r*cos(phi)
                p.z-=.001*h*dz
        for f,v in [(1,0.),(124,0.),(130,.43),(135,.26),(143,.54),
                    (149,.65),(155,.93),(159,.81),(166,.98),(182,1.)]:
            drag.value=v
            drag.keyframe_insert('value',frame=f)
        keys=ob.data.shape_keys
        keys.name=PREFIX+'Oil_on_ram'
        keys.animation_data.action.name=PREFIX+'Drawn_edge'
        base.sync(keys)


def dust():
    # Powder caught in the crevice above the scraper's burnished outer nose.
    b=Part('Dried_dust')
    for j,(a,span) in enumerate([(-.793,.682),(.036,.638)][:N_DUST]):
        def dry(u,r,z):
            v=sin((u-a)*pi/span)**.71
            v*=.95+.32*cos(28*u)+.23*sin(67*u)+.18*cos(u*101)+.144*sin(u*387)
            return xyz(u,153.1+v*(r-153.1),14.4+(z-14.4)*v-.67*max(0.,v-.76))
        b.turn([(152.8,13.4,'Flint'),(154.52,13.2,'Silt'),(156.56,13.46),
                (156.25,14.34),(155.34,14.76),(153.6,15.95),(152.9,16.3)],
               164,a+.001,a+span-.001,dry,caps=True)
    b.make(29)


def stone(b,rng,mat,a,radius,z,dia,w,h,small=False):
    """Fractured aggregate. Roll the chips within the plane of the wiper."""
    layers=[]
    n=rng.choice((4,5,6)) if not small else 4
    rot=rng.uniform(-1.23,1.05)
    shape=([(-.53,.18),(-.04,.58),(.54,.27)] if small else
           [(-.46,.26),(-.18,.55),(.18,.49),(.43,.25)])
    for t,r in shape:
        points=[]
        for i in range(n):
            u=(i+rng.uniform(-.34,.34))*tau/n
            x=w*r*cos(u)
            y=h*(t+rng.uniform(-.117,.117))
            points.append(b.vert(xyz(a,radius-dia*r*sin(u),z+y*cos(rot)+x*sin(rot),
                                      x*cos(rot)-y*sin(rot))))
        layers.append(points)
    b.face(reversed(layers[0]),mat)
    for lo,hi in zip(layers,layers[1:]):
        b.join(lo,hi,mat)
    b.face(layers[-1],mat)


def wet_foot(b,seat,a,z,dia):
    """A fillet of dirty oil climbs the larger fragments and trails aft."""
    anchor=seat(a,z)
    def contact(u,s,h):
        d=-sin(u)*(.88+.078*sin(3*u+a*24))
        t=a+s*dia*(d+.155*max(0.,d))/133.
        e=s*dia*.62*cos(u)
        if e<0:
            e*=min(1.,(z-.052)/(.62*dia))
        p=z+e
        # Let the wet edge bridge tiny re-entrant corners of the seal.
        bed=anchor+.061*dia*math.tanh((seat(t,p)-anchor)/(.22*dia))
        return xyz(t,bed+h*dia,p)
    b.turn([(.12,-.19,'Stain'),(.79,-.158),(.95,-.059),(.9,.016,'Oil'),
            (.754,.054),(.55,.121),(.428,.236),(.314,.32),(.16,.343,'Flint')],
           16,deform=contact)


def grains():
    wet=seat_picker('Nitrile_lip','Lubricant_crescent')
    ledge=seat_picker('Annular_scraper','Dried_dust')
    b=Part('Ferruginous_grit')
    fillets=Part('Dirty_menisci')
    rng=Random(SEED+4)
    clusters = [(-.613,.066),(-.192,.038),(-.127,.059),(.107,.037),(.407,.113)]
    # A few pink fragments in an otherwise brown, almost black trace of oil.
    hard = [(-.174,4.32),(-.143,2.45),(-.519,2.18),(.381,3.19)]
    pilots = {12:(-.222,.58,3.96,'Quartz'),16:(-.311,.9,3.21,'Silt'),
              17:(-.263,.19,2.09,'Quartz')}
    chips=[]
    for j in range(N_GRIT):
        a,scatter=clusters[j%len(clusters)]
        a+=rng.gauss(0,scatter)
        dia=rng.uniform(1.36,3.87)
        mat=rng.choice(['Sand','Gneiss','Flint','Flint','Silt'])
        z=rng.uniform(.116,3.8) if j>=N_RED else rng.uniform(.19,1.64)
        if j<N_RED:
            a,dia=hard[j]
            mat='Laterite' if j in (0,3) else 'Ochre_stone'
            if j==0:
                z=.15
        if j in pilots:
            a,z,dia,mat=pilots[j]
        if j in (19,21,29):
            dia*=.54
        w,h=dia*rng.uniform(.72,1.56),dia*rng.uniform(.75,1.24)
        priority=j<N_RED or j in pilots
        piece=Part('Chip')
        stone(piece,rng,mat,0,0,0,dia,w,h)
        chips.append((priority,dia,a,z,mat,piece))

    # Seat the bigger fragments first. Try a little farther along the
    # meniscus if another rock is already lodged here. Test the real facets.
    pack=Random(SEED+9)
    seated=[]
    for large,size,a0,z0,mat,piece in sorted(chips,key=lambda x:x[:2],reverse=True):
        factor=1. if large else .59+.44*pack.random()
        depth=.14 if large else pack.uniform(-.136,.167)
        dia=size*factor
        # At zero azimuth the fragment is modelled forward along -Y.
        # Convert its local coordinates back to the millimetres used by xyz().
        local=[(1000*factor*x,-1000*factor*y,1000*factor*z) for x,y,z in piece.v]
        for trial in range(260):
            a=a0 if not trial else a0+pack.gauss(0,.014+.00088*trial)
            z=z0 if not trial else pack.uniform(.09,3.7)
            radius=wet(a,z)+dia*depth
            vertices=[xyz(a,radius+dr,z+dz,w) for w,dr,dz in local]
            facets=BVHTree.FromPolygons(vertices,piece.f)
            if not any(facets.overlap(other) for other in seated):
                break
        seated.append(facets)
        ids=[b.vert(pt) for pt in vertices]
        for face in piece.f:
            b.face([ids[j] for j in face],mat)
        if size>FILLET_MIN:
            wet_foot(fillets,wet,a,z,dia)
    b.make(smooth=False)
    fillets.make(50)
    b=Part('Silt_flecks')
    for j in range(N_FINES):
        a,s=clusters[j%len(clusters)]
        a+=rng.gauss(0,s*.91)
        dia=rng.uniform(.32,1.23)
        mat=rng.choice(['Sand','Silt','Gneiss','Silt','Flint'])
        if j%4==0:
            # Silt follows the two arcs in the continuous relief just above.
            z=max(9.2,min(14.8,rng.gauss(13.14,1.05)))
            a-=.048
            if j%12==0:
                a=rng.uniform(-.93,.85)
                z=rng.uniform(10.24,13.99)
            radius=ledge(a,z)
        elif j%7==0:
            z=rng.uniform(1.3,4.2)
            a=rng.uniform(-1.19,.81)
            radius=wet(a,z)
        else:
            z=rng.uniform(.19,4.08)
            radius=wet(a,z)
        stone(b,rng,mat,a,radius,z,dia,dia*rng.uniform(.74,1.51),dia,True)
    b.make(smooth=False)

    toe=Part('Socket_residue',True)
    rng=Random(SEED+791)
    for start,width,count in [(-.788,.044,12),(.219,.051,24),(.669,.037,9)]:
        for j in range(count):
            a=rng.gauss(start,width)
            d=min(1.57,.36+.44*rng.expovariate(1.))
            radius=R+.26+d*.39+rng.uniform(0.,2.97)
            z=STOP+min(0.,(radius-123.)*.22)+.03
            stone(toe,rng,rng.choice(('Flint','Stain','Gneiss','Flint','Silt')),
                  a,radius,z,d,d*rng.uniform(.69,1.68),d*.82,True)
    toe.make(smooth=False)


def beads():
    """Pinned to the outside of the dust lip. The oil lengthens under the
    shock and one little pool fed by the groove persists into the close-up."""
    b=Part('Oil_beads')
    drops=[(-.819,1.27,1.11),(-.284,2.91,1.45),(-.345,1.23,.82),(-.048,1.61,.95),
           (.128,2.48,1.32),(.195,1.33,.89),(.596,1.4,1.01)]
    spans=[]
    for i,(a,r,stretch) in enumerate(drops[:N_BEADS]):
        def blob(u,s,h):
            scale=1.+(.055+.02*sin(i))*cos(2*u-.73*i)+.036*sin(3*u+2*i+.9*h)
            # The attached base shears more than the rounded pendant tip.
            lean=.86*math.tanh(-1.51*h)
            x=r*((1.08+.11*sin(i*3))*s*scale*cos(u)+lean*(.47+.13*cos(i)))
            depth=r*s*scale*sin(u)
            z=r*h*(stretch if h<0 else 1.)+.095*s*sin(u-.44)
            return xyz(a,131.02-depth+.17*r*cos(i)+.26*h,z,x)
        start=len(b.v)
        b.turn([(.14,-1.57,'Honey'),(.38,-1.52),(.63,-1.4),(.84,-1.23),
                (.96,-1.02),(1.,-.79),(.94,-.49),(.86,-.21),(.89,-.11),
                (1.06,.1),(1.39,.26),(1.74,.48),(1.86,.89)],24,
               deform=blob,close=False,caps=True)
        spans.append((start,len(b.v)))
    ob=b.make(55)
    # A small virtual image of the same runway patch reflected by the ram.
    base.catch(ob)
    ob.shape_key_add(name='Pinned')
    lag=ob.shape_key_add(name='Lag')
    draw=ob.shape_key_add(name='Aft draw')
    keys=ob.data.shape_keys
    keys.name=PREFIX+'Meniscus'
    for j,(first,end) in enumerate(spans):
        a,r,stretch=drops[j]
        # A fixed wetting perimeter and a moving centre of mass.
        for k in range(first,end):
            p=lag.data[k].co
            h=max(0.,-p.z*1000/(r*stretch))
            w=base.smooth(h/1.75)
            p.x+=w*r*.00039
            p.z-=w*r*(.00047+.000085*sin(j*2))
            p=draw.data[k].co
            amount=(1. if j==1 else .52 if j==4 else .27*cos(1.3*j))
            p.x+=amount*w*.00335
            p.z-=amount*w*.00212
            p.y+=amount*w*.00036
    def motion(shape,points):
        shape.slider_min=-1.
        for f,k in points:
            shape.value=k
            shape.keyframe_insert('value',frame=f)
    motion(lag,[(1,.06),(39,-.09),(85,.05),(base.REAR,0.),(base.FRONT+1,-.26),
                (base.FRONT+5,.26),(base.LOADED,.94),(130,-.65),(134,.43),(139,-.32),
                (146,.25),(152,-.2),(159,.12),(166,-.14),(171,.04),(178,0.)])
    motion(draw,[(1,-.28),(91,-.18),(114,-.22),(122,.12),(128,.75),(132,.38),
                 (139,.66),(144,.43),(150,.15),(156,.91),(160,.58),(164,.86),
                 (171,.56),(181,.61),(205,.49)])
    keys.animation_data.action.name=PREFIX+'Capillary_recovery'
    base.sync(keys)


def chrome():
    """Embed eight axial trails in the polish so the mirror has no raised seams."""
    rng=Random(SEED+5)
    b=Part('Working_chrome',True)
    tracks=[]
    angles=[(tau*(i/320-.5),None,0.) for i in range(320)]
    azimuths=[-.754,-.728,-.72,-.411,.065,.099,.314,.321][:N_WIPES]
    for a in azimuths:
        width=rng.uniform(.36,.8)
        # Width here is the width of a track of displaced oil, not a gouge.
        low=rng.uniform(340,488)
        high=rng.uniform(628,823)
        tracks.append((low,high,rng.uniform(.52,1.)))
        angles=[v for v in angles if abs(v[0]-a)>width/R*.9]
        for k,w in [(-.84,0),(-.43,.41),(-.29,1.),(.27,.6),(.49,.19),(.83,0)]:
            angles.append((a+k*width/R,len(tracks)-1,w))
    angles.sort()
    # The lower end sees the air even when loaded. The freshly wiped
    # portion is the coolest, clearest mirror just below the scraper.
    history=[(310,.93),(315,.86),(318,.68),(322,.56),(330,.44),(346,.32),
             (367,.23),(393,.22),(425,.25),(469,.23),(491,.18),(509,.17),
             (546,.17),(565,.13),(577,.14),(586,.19),(591,.18),(597,.1),
             (608,.07),(628,.03),(661,.0),(702,.03),(746,.08),(778,.12),
             (796,.22),(807,.54),(823,.31),(1030,.26)]
    last=None
    marks=[]
    normals=[]
    for h,dry in history:
        row=[]
        for a,index,stroke in angles:
            row.append(b.vert(xyz(a,R,h)))
            normals.append(xyz(a,1.,0.))
            wipe=0.
            if index is not None:
                low,high,deposition=tracks[index]
                wipe=stroke*deposition*base.smooth((h-low)/38.)*base.smooth((high-h)/63.)
                wipe*=.77+.19*cos(index+h*.05)+rng.uniform(-.146,.147)
                if index in (5,6):
                    wipe*=.67+.26*cos((h-422.)*.041)
            # A diffuse, patchy veil near the foot and old contact lines.
            # The axial polish fades out where the foot is finish-turned.
            axial=.18+.82*base.smooth((h-318.)/16.)
            marks.append((dry*(1+.12*sin(12*a+h*.08)+.084*sin(61*a)),wipe,axial))
        if last is None:
            b.face(reversed(row),'HardChrome')
        else:
            b.join(last,row,'HardChrome')
        last=row
    b.face(last,'HardChrome')
    ob=b.make()
    mesh=ob.data
    # The closely spaced cuts must not give facets to a straight reflection.
    custom=[]
    for face in mesh.polygons:
        if len(face.vertices)>4:
            custom.extend([tuple(face.normal)]*len(face.vertices))
        else:
            custom.extend(normals[j] for j in face.vertices)
    mesh.normals_split_custom_set(custom)
    mask=mesh.attributes.new(name=PREFIX+'Ram_finish',type='FLOAT_VECTOR',domain='POINT')
    mask.data.foreach_set('vector',[v for vec in marks for v in vec])
    base.catch(ob)
    m=MAT['HardChrome']
    t=m.node_tree
    p=t.nodes.get('Principled BSDF')
    p.location=(540,90)
    t.nodes.get('Material Output').location=(840,90)
    attr=t.nodes.new('ShaderNodeAttribute')
    attr.attribute_name=mask.name
    attr.location=(-1130,510)
    sep=t.nodes.new('ShaderNodeSeparateXYZ')
    sep.location=(-920,530)
    t.links.new(attr.outputs['Vector'],sep.inputs[0])
    def plus(x,y,src,amount,bias):
        n=t.nodes.new('ShaderNodeMath')
        n.operation='MULTIPLY_ADD'
        n.location=(x,y)
        t.links.new(src,n.inputs[0])
        if isinstance(amount,bpy.types.NodeSocket):
            t.links.new(amount,n.inputs[1])
        else:
            n.inputs[1].default_value=amount
        if isinstance(bias,bpy.types.NodeSocket):
            t.links.new(bias,n.inputs[2])
        else:
            n.inputs[2].default_value=bias
        return n.outputs[0]
    dry,marks,axial=sep.outputs[:3]
    old=p.inputs['Roughness'].links[0].from_socket
    brushed=plus(-188,-198,axial,plus(-414,-201,old,1.,-.12),.12)
    t.links.new(plus(47,78,marks,.158,plus(-182,94,dry,.187,brushed)),p.inputs['Roughness'])
    col=t.nodes.new('ShaderNodeMixRGB')
    col.location=(86,434)
    t.links.new(plus(-172,480,marks,.71,plus(-484,470,dry,.65,0.)),col.inputs[0])
    col.inputs[1].default_value=shared._linear('#D1DADD')
    col.inputs[2].default_value=shared._linear('#928B83')
    t.links.new(col.outputs[0],p.inputs['Base Color'])
    wear.ram_layers(m,wear.ram_chart(mesh,R,1000*(base.WIPER-base.LOAD)-9.75,
                                     SEED+79,zip(azimuths,tracks)))


def seat_picker(*names,outer=170.):
    """Intersect a radial ray with the actual, uneven meniscus or scraper."""
    vertices=[]
    faces=[]
    for name in names:
        mesh=COLL.objects[PREFIX+name].data
        offset=len(vertices)
        vertices.extend([v.co*1000. for v in mesh.vertices])
        faces.extend(tuple(i+offset for i in p.vertices) for p in mesh.polygons)
    surface=BVHTree.FromPolygons(vertices,faces)
    def radius(a,z):
        pos,_,_,dist=surface.ray_cast(xyz(a,outer,z),xyz(a,-1.,0.),outer-110.)
        if pos is None:
            raise RuntimeError('Detail misses its seat at %.4f / %.4f'%(a,z))
        return outer-dist
    return radius


def build():
    """Install the starboard main gland and piston on the scene I rig."""
    global COLL,MAT
    COLL = bpy.data.collections.new('OLEO')
    bpy.context.scene.collection.children.link(COLL)
    MAT = {}
    materials()
    atlas=wear.atlas(SEED,CLOCK,N_RETAINERS,port=PORT,pin=PIN_CLOCK,stations=STATIONS)
    for key,strength in WORN.items():
        wear.apply(MAT[key],atlas,strength)
    ferrule()
    gland()
    retainers()
    scraper()
    lower_stop()
    socket()
    service()
    lock_tab()
    packing()
    stripe()
    grease_trace()
    oily_edge()
    dust()
    grains()
    beads()
    chrome()

    # Substitute only these six solid core sections after construction succeeds.
    # Their objects stay put for the other departments to find.
    old=[]
    for ob in base.part('Gear.S').children:
        if (ob.type=='MESH' and ob.name.startswith(base.PREFIX+'.Main.barrel')
                and ob.location.z <= base.SLEEVE_TOP+.0001):
            old.append(ob)
    old.extend(ob for ob in base.part('Oleo.S').children
               if ob.type=='MESH' and ob.name.startswith(base.PREFIX+'.Main.piston'))
    for ob in old:
        ob.hide_render=True
