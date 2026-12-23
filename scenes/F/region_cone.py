"""CSM-107 after tower jettison. Exposed pressure cabin, with solar control
film, closed hatches and cold RCS. See shared.columbia for the stations and
aperture axes. Lengths in metres. Factory local X across, -Y out, Z up-slope.

The assembly order is in build(). The 13 apertures register their cuts before
strips() clips the two conical sheets. The body follows the supplied CSM root.
Two corners flex at release. Keep the material UVs if altering the tape.
"""
import bpy
import math
from math import pi, tau, radians as rad, sin, cos, tan, atan2, sqrt
from mathutils import Vector as V
from random import Random
import base
import shared

SEED = 1075445
RUNS = 180, 104
ROWS = 17, 25
HATCH_STUDS = 20
TIP_RETAINERS = 24
BAND_SPLICES = 8
DULL_STUDS = (2, 5, 11, 12, 16, 19)
Z0 = base.SM_Z[-1]
HEEL = Z0 + .112
BREAK = 6.337
R0 = base.CM_RADIUS - .036
A = shared.CSM_HATCH_ANGLE
CS, SN, SLOPE = cos(A), sin(A), tan(A)
TIP = HEEL + (R0 - base.RING_R - .008)/SLOPE
HATCH = shared.CSM_HATCH_Z
PANE = shared.CSM_HATCH_WINDOW/2

# The factory supplies eight sockets. The close ones have finer mouths.
JET_SECTIONS = 96, 36
JET_BOLTS = 6, 4
SEAM_SEGMENTS = 504
NOSE_SEGMENTS = 336
BODY_SEGMENTS = 288
PRESS_ARCS = ((24,47,.0609),(213,246,.0636))

# Index, end (0 aft), roll fraction and direction of pull.
CORNERS = {(1,31):(1,1), (1,35):(1,0), (1,38):(1,1),
           (1,43):(1,0), (1,47):(1,1)}
LAPS = {(1,33):(.864,.086),(1,37):(.63,-.114),(1,40):(.819,.125),(1,45):(.75,-.093)}
REPLACEMENT = (1,42)
# Crease origin across an individual run and the offset reached at its tip.
CREASES = {(1,34):(.73,-.52,.21), (1,39):(.19,.47,.295), (1,45):(.84,-.54,.176)}
# Half-widths, length, end cut, at the two terminations.
RETOUCH = ((109.7,.013,.076,.16,1),(138.6,.0147,.061,-.12,1),
           (166.3,.0165,.065,.13,1))

SEAL_RUNOUT = ((rad(124),.118), (rad(147.5),.056))

# Short pressure roller passes, given by roll azimuth, position up the
# forward sheet, crosswise and lengthwise falloff, skew and relative force.
ROLL_PRESSURE = (
    (rad(161.7),.847,.106,.135,-.21,.59),
    (rad(174.1),.724,.079,.116,.43,1.),
    (rad(150.6),.601,.117,.049,-.31,.68),
    (rad(115.2),.847,.105,.074,.39,.69),
    (rad(98.5),.913,.069,.064,-.11,.81),
)

# Hand pieces around the side hatch. All use the factory unwrapped outline
# and stand on the cabin skin even at the tightly curved upper corners.
DOOR = ((-.445,-.505),(.445,-.505),(.486,-.454),(.407,.307),
        (.353,.351),(-.353,.351),(-.407,.307),(-.486,-.454))

# Secondary fittings inferred from the small bright groupings in AS11-37-5444.
# They live on the shaded hatch side. Leave the opposite half mostly empty.
SHIELD_PADS=((-46,6.467,.223,.177),(1.8,6.433,.257,.152),(46,6.472,.216,.192))

def radius(z):
    return R0 - SLOPE * (z-HEEL)

def radial(a,r,z):
    return (r*sin(a), -r*cos(a), z)

def around(a):
    return (a+pi)%tau-pi

def owner(name):
    return base.obj('CONE_'+name)

def members(parent,stub):
    return sorted((o for o in parent.children if o.name.startswith('CONE_'+stub)),
                  key=lambda o:o.name)

def drop(objects):
    for o in objects:
        d=o.data
        bpy.data.objects.remove(o,do_unlink=True)
        if d and not d.users:
            if isinstance(d,bpy.types.Curve):
                bpy.data.curves.remove(d)
            else:
                bpy.data.meshes.remove(d)

def disc(n,r=1,dx=0,dz=0,turn=0):
    return [(dx+r*cos(turn+tau*i/n),dz+r*sin(turn+tau*i/n)) for i in range(n)]

def rectangle(w,h,fillet,count=5):
    return [(x+fillet*cos(i*pi/2+j*pi/(2*count)),
             y+fillet*sin(i*pi/2+j*pi/(2*count)))
            for i,(x,y) in enumerate(((w/2-fillet,h/2-fillet),(-w/2+fillet,h/2-fillet),
                                     (-w/2+fillet,-h/2+fillet),(w/2-fillet,-h/2+fillet)))
            for j in range(count+1)]


# Batch meshes and palette

class Batch:
    """One data block per detail group. A profile walks from the rear outside
    across the lip, then in towards the bore. Each station takes the incoming material.
    """
    def __init__(self):
        self.v=[]; self.f=[]; self.indices=[]; self.mats=[]

    def face(self,indices,m):
        if m not in self.mats:
            self.mats.append(m)
        self.f.append(tuple(indices))
        self.indices.append(self.mats.index(m))

    def row(self,pts):
        start=len(self.v)
        self.v.extend(pts)
        return list(range(start,len(self.v)))

    def bridge(self,prev,curr,mat,close=True):
        n=len(prev)
        for i in range(n if close else n-1):
            j=(i+1)%n
            self.face((prev[i],prev[j],curr[j],curr[i]),mat)

    def section(self,pts,stations,cap=None,project=None):
        prev=None
        for size,d,m in stations:
            curr=self.row(project(x*size,z*size,d) if project else (x*size,-d,z*size)
                          for x,z in pts)
            if prev is not None:
                self.bridge(prev,curr,m)
            prev=curr
        if cap:
            self.face(curr,cap)

    def turn(self,n,stations,cap=None,x=0,z=0,turn=0):
        self.section(disc(n,turn=turn),stations,cap,lambda a,b,d:(x+a,-d,z+b))

    def put(self,name,parent,old=None,sharp=35,smooth=True):
        name='CONE_'+name
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.v,[],self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',self.indices)
        if smooth:
            me.polygons.foreach_set('use_smooth',[True]*len(self.f))
        me.update()
        if sharp and smooth:
            me.set_sharp_from_angle(angle=rad(sharp))
        if old is None:
            ob=bpy.data.objects.new(name,me)
            base.collection('CONE').objects.link(ob)
        else:
            ob=old
            d=ob.data
            ob.data=me
            ob.modifiers.clear()
            if not d.users:
                bpy.data.meshes.remove(d)
            ob.location=(0,0,0)
            ob.rotation_mode='XYZ'
            ob.rotation_euler=(0,0,0)
        ob.parent=parent
        return ob

class Finish:
    def __init__(self,k):
        mat=k.mat
        self.resin=mat('Amber bond edge','93683A',.27,.332,noise=326,bump=.000049)
        self.size=mat('Pressed adhesive','675748',.43,.36,noise=272,bump=.000032)
        self.black=mat('Carbon lip',shared.CARBON,.095,.48,noise=230,bump=.000028)
        self.seal=mat('Fluorosilicone','343130',.08,.56,noise=114,bump=.00009)
        self.binder=mat('Skirt potting','494243',.282,.455,noise=344,bump=.000148)
        self.bore=mat('Graphite bore','27272A',.36,.41,noise=150,bump=.000036)
        self.bottom=mat('Deep inboard','13131A',.17,.66)
        self.jet=mat('Heat sleeve','555056',.71,.36,noise=330,bump=.000026)
        self.cu=mat('Rolled copper','D78C60',.81,.265,noise=93,bump=.00003)
        self.cu2=mat('Crimp shoulder','945E49',.71,.39,noise=199,bump=.00004)
        self.rim=mat('Brushed flange','8D9196',.81,.38,noise=201,bump=.00004)
        self.dural=mat('Bright dural',shared.DURAL,.75,.29,noise=91,bump=.000055)
        self.land=mat('Burnished chamfer','E0E2E1',.925,.161,noise=183,bump=.000009)
        self.edge=mat('Rolled land','E3E1D9',.90,.198,noise=132,bump=.000022)
        self.bolt=mat('Fresh slot','CDCCC2',.73,.276,noise=169,bump=.000033)
        self.dull=mat('Set screw','97948A',.61,.47,noise=116,bump=.00005)
        self.flashing=mat('Pressed return','DCE8EE',.951,.162,noise=70,bump=.0005)
        self.cover=mat('Thermal access','51575C',.803,.31,noise=38,bump=.00024)
        self.blue=mat('Anodized stay','93A8B3',.75,.297,noise=78,bump=.000052)
        self.felt=mat('Red silicone','B67960',.41,.342,noise=104,bump=.00009)
        self.smoke=mat('Inboard pressure pane','0D121C',.42,.124)
        self.ivory=mat('Ceramic cover',shared.PORCELAIN,.16,.338,noise=195,bump=.000069)
        self.grip=mat('Grip sleeve','F1BB63',.71,.246,noise=142,bump=.000041)
        self.bezel=mat('Hatch polished retainer','F3F1EA',.976,.185,noise=51,bump=.000067)
        self.jamb=mat('Hatch rolled margins','E4E8E8',.916,.274,noise=135,bump=.000146)
        self.glass=[mat('Coated pane %d'%i,c,.12,r) for i,(c,r) in enumerate((
            ('253056',.066),('344D6A',.083),('4E506F',.088),
            ('374F68',.068),('49476E',.073)))]
        self.silver=bpy.data.materials['CONE_Aluminized tape']
        self.lap=bpy.data.materials['CONE_Tape lap']
        self.foil=mat('Retape','C3CDCF',.943,.177,noise=28,bump=.00024)


# Projected cuts and turned fittings

class Cut:
    """Projected footprint on shell. Clip tape pieces against the individual
    aperture planes. The cut falls between the lip and the inner wall.
    """
    def __init__(self,frame,points):
        self.a=frame.rotation_euler.z
        self.z=frame.location.z
        self.r=radius(self.z)
        self.planes=[]
        for (x,z),(u,v) in zip(points,points[1:]+points[:1]):
            self.planes.append((z-v,u-x,x*v-u*z))
        self.da=max(abs(x) for x,z in points)/self.r * 1.25
        self.dz=max(abs(z) for x,z in points)*1.35

    def trim(self,poly):
        # Vertex representation in angle,z,radial height. Signed distances
        # computed in the tangent plane of the factory hole.
        xy=[]
        for a,z,h,*_ in poly:
            r=radius(z)+h
            xy.append((r*sin(a-self.a),CS*(z-self.z)+SN*(self.r-r*cos(a-self.a))))
        pts=[p+u for p,u in zip(poly,xy)]
        out=[]
        planes=[(l,m,b) for l,m,b in self.planes if any(l*x+m*z+b < 0 for x,z in xy)]
        for l,m,b in planes:
            if all(l*x+m*z+b<=0 for x,z in xy):
                return [poly]
        for l,m,b in planes:
            kept=[]; inner=[]
            p=pts[-1]
            d=l*p[-2]+m*p[-1]+b
            for q in pts:
                e=l*q[-2]+m*q[-1]+b
                if (e<0)!=(d<0):
                    t=d/(d-e)
                    cut=tuple(x+(y-x)*t for x,y in zip(p,q))
                    kept.append(cut)
                    inner.append(cut)
                (kept if e<0 else inner).append(q)
                p=q; d=e
            if len(kept)>=3:
                out.append([v[:-2] for v in kept])
            if len(inner)<3:
                break
            pts=inner
        return out

def setting(g,x,z,d,r,p,metal,turn,depth=1,project=None):
    """Lip of the countersink, rolled screw head and inset hexagonal drive.
    The drive wall ends just shy of the panel, even at the smaller fasteners."""
    q=r*depth
    def point(u,v,w):
        return project(u+x,v+z,w) if project else (u+x,-w,v+z)
    prev=None
    for scale,h,m in ((1.07,-.24,None),(1.07,.024,p.seal),
          (.93,.119,p.rim),(.84,.061,p.black),(.77,.216,metal),(.7,.242,metal),
          (.392,.242,metal),(.328,.184,p.rim),(.328,.025,p.jet)):
        pts=disc(12,r*scale,turn=turn)
        if scale<.4:
            pts[1::2]=[(u*.8660254,v*.8660254) for u,v in pts[1::2]]
        row=g.row(point(u,v,d+h*q) for u,v in pts)
        if prev:
            g.bridge(prev,row,m)
        prev=row
    g.face(prev,p.black)

def clamps(cm,p):
    """Short joiners on the rolled band, several flush retaining screws
    between them, without a second row of bright spots round the collar."""
    g=Batch()
    rng=Random(SEED+155)
    for i in range(TIP_RETAINERS):
        a=tau*i/TIP_RETAINERS+rad(6.25)
        def nose(x,t,d):
            return radial(a+x/.54,.54+d,TIP-.017+t)
        r=.00241+rng.uniform(-.00004,.0001)
        seat=0
        if i%3==1:
            # A lapped tongue beneath every third screw, rolled down into
            # the seat at one end. Two of these show in the separation.
            seat=.00036
            handed=-1 if i%2 else 1
            span=.0247+.0013*cos(i)
            def folded(x,t,d):
                u=x*handed/span
                turn=.0001*sin(10*u+i)+.000062*cos(i+1300*t+u)
                return nose(x+handed*.0059,t+(.016*cos(i))*x,d+turn)
            plate(g,folded,span,.0063,.00197,
                [(1,-.00059,None),(1,.000061,p.jet),(.975,.000276,p.rim),
                 (.941,.000356,p.edge)],p.rim,7)
            # A pressed transverse bead, a short gap and the turned tip.
            for offset,height in ((.0101,.00055),(.0142,.00037)):
                width=.00181 if height>.0004 else .00232
                plate(g,lambda x,t,d:nose(x+handed*offset,t+.000063*cos(i),d),
                      width,.00493,.00068,
                      [(1,.00014,None),(1,.00054,p.jet),(.85,.00059+height*.76,p.rim),
                       (.61,.0006+height,p.edge)],p.dull if i==10 else p.bolt,2)
        setting(g,0,0,seat,r,p,p.dull if rng.random()<.35 else p.rim,
                rng.uniform(0,tau),.87,nose)
    for i in range(BAND_SPLICES):
        a=tau*i/BAND_SPLICES+rad(9.35)
        def on_seam(x,t,d):
            return patch(a,BREAK,x,t+.01018,d+.00573)
        # The link is slightly proud of the pressed face.
        plate(g,on_seam,.041,.00641,.00141,
              [(1,-.001,None),(1,.00017,p.jet),(.962,.00041,p.rim),
               (.94,.00058,p.bolt)],p.rim,4)
        for s in (-1,1):
            setting(g,s*.01346,0,.00058,.00223,p,p.bolt,rng.uniform(0,tau),.76,on_seam)
    g.put('Retainers and seam links',cm,sharp=32)


# CM jets

def hot_metal(p):
    """Softly varying oxide on the rolled ring. The graphite-loaded
    compound against the thin heatshield shows a coarser texture."""
    def vary(m,lo,hi,scale,grain):
        tree=m.node_tree
        nodes=tree.nodes
        link=tree.links.new
        bs=nodes['Principled BSDF']
        tc=next(n for n in nodes if n.type=='TEX_COORD')
        # Index this subtle finish over the assembly, not per socket.
        tc.object=owner('Kapton strips').parent
        n=nodes.new('ShaderNodeTexNoise')
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=3.4
        n.inputs['Roughness'].default_value=.614
        n.inputs['Distortion'].default_value=.56
        n.location=(-710,-423)
        link(tc.outputs['Object'],n.inputs['Vector'])
        ramp=nodes.new('ShaderNodeValToRGB')
        ramp.location=(-486,-441)
        for el,pos,c in zip(ramp.color_ramp.elements,(.31,.68),(lo,hi)):
            el.position=pos
            el.color=shared._rgba(c)
        link(n.outputs['Fac'],ramp.inputs[0])
        link(ramp.outputs[0],bs.inputs['Base Color'])
        # A measured brushed finish is caught in the flatter lands.
        mapvalue=shared._detail_map(m,'CONE_roll','acg_metal009','rough.jpg',
                                    tc.outputs['Object'],.17,(-758,512),True)
        bump=nodes.new('ShaderNodeBump')
        bump.location=(-425,486)
        bump.inputs['Distance'].default_value=grain
        bump.inputs['Strength'].default_value=.73
        link(mapvalue,bump.inputs['Height'])
        b=next(a for a in nodes if a.type=='BUMP' and a!=bump)
        link(bump.outputs['Normal'],b.inputs['Normal'])
    vary(p.cu,'B9794D','EEA77A',75,.000069)
    vary(p.jet,'47434A','615D60',124,.000072)
    vary(p.binder,'312E31','474142',210,.000107)


def crown_seat(g,s,z0,p):
    """Common saddle at the twin openings. The two halves follow the
    same meridian, with a small pressed joint. Sections run along a U,
    round the outside of one throat and back to the centre seam."""
    r0=radius(z0)
    # (fraction of the width to the meridian, direction around the arc)
    stroke=[(i/14,pi/2) for i in range(14,0,-1)]
    stroke.extend((0,pi/2+pi*i/42) for i in range(43))
    stroke.extend((i/14,3*pi/2) for i in range(1,15))
    prev=None
    web=None
    for r,d,m,cap in ((.061,-.002,None,False),(.061,.00043,p.seal,False),
                (.0604,.00082,p.jet,False),(.0588,.00118,p.rim,False),
                (.0577,.00119,p.flashing,False),(.0572,.00116,p.jet,False),
                (.0554,.00126,p.binder,False),(.0514,.00157,p.binder,True),
                (.047,.00152,p.jet,True)):
        def surface(f,a):
            t=r*sin(a)
            x=(r*cos(a) if not f else 0)+f*((r0-t*SN)*rad(4)-.000068)
            if cap:
                z=atan2(t,x)
                x,t=r*cos(z),r*sin(z)
            # Slight hand-worked undulation where the foil was pressed
            # into the mastic. Die-cut margins follow the two throats.
            ripple=.00024*sin(452*x+106*t)+.00013*cos(t*683+172*x)
            wave=ripple if .051<r<.06 else .34*ripple
            return bent(r0,s*x,t,d+wave)
        row=g.row(surface(f,a) for f,a in stroke[::s])
        if prev:
            g.bridge(prev,row,m,False)
        prev=row
        if r<=.0554:
            # Close the throat-side arcs across the web. Edge vertices
            # coincide with the ends of the U at each land.
            middle=g.row(surface(1,math.asin(j/14)) for j in range(-14*s,15*s,s))
            if web:
                g.bridge(web,middle,m,False)
            web=middle

def jet_mount(frame,p,scale,pair,near):
    """Pressed heat barrier backing the open sleeve, closely bonded
    against the curved heat shield. Flatten the twins along a common web.
    """
    a=frame.rotation_euler.z
    s=1 if a>=0 else -1
    z0=frame.location.z
    g=Batch()
    n=72 if near else 32
    rnd=Random(SEED+int(a*123))
    if pair:
        crown_seat(g,s,z0,p)
    else:
        # A slightly squared heat barrier at the wider single mouth.
        directions=[]
        for j in range(n):
            phi=tau*j/n
            x=cos(phi); z=sin(phi)
            stretch=(abs(x)**3.15+abs(z)**3.15)**(-1./3.15)
            directions.append((x,z,stretch,phi))
        prev=None
        for r,d,weight,m in ((.0815,-.004,1,None),(.0815,.00048,1,p.seal),
                             (.0806,.00094,1,p.rim),(.0786,.00106,1,p.foil),
                             (.0772,.00111,1,p.flashing),(.0767,.00118,.92,p.jet),
                             (.0758,.00158,.73,p.binder),(.0749,.00126,.25,p.binder),
                             (.0738,.0014,0,p.jet),(.0718,.00146,0,p.seal),
                             (.069,.00195,0,p.seal)):
            def pos(x,z,stretch,phi):
                size=r*scale*(1+weight*(stretch-1))
                offset=.00018*weight*sin(6*phi+a*4)
                tx=x*(size+offset); tz=z*(size+offset)
                dep=(d*scale+.00015*weight*cos(4*phi+a)-.5*CS*tx*tx/radius(z0+tz*CS))
                roll=weight*(.00027*sin(17*phi+7*a)+.00014*sin(23*phi+a))
                return (tx,-dep+roll,tz)
            curr=g.row(pos(*v) for v in directions)
            if prev is not None:
                g.bridge(prev,curr,m)
            prev=curr
    # Narrow lands for the captive socket screws. Mild tool burnishing only.
    count=JET_BOLTS[0 if near else 1]
    start=rad(21 if pair else 7)*s
    for j,(x,z) in enumerate(disc(count,.0622*scale,turn=start)):
        # The narrow countersink has a rolled margin. A few heads
        # were set a little deeper into the joint than their neighbours.
        fall=rnd.uniform(-.00009,.00012)
        if near:
            g.turn(16,[(r*scale,(d+.005)*scale,m) for r,d,m in (
                (.00384,-.00024,None),(.00384,.00008,p.black),
                (.00359,.00024,p.rim),(.00326,.00023,p.jet),
                (.00314,.00001,p.black))],None,x,z)
        setting(g,x,z,(.005+fall)*scale,.00308*scale,p,
                p.dull if j in (1,4) else p.bolt,rnd.random()*tau,
                rnd.uniform(.81,1.1))
    # Two short tool marks on the sunward flange.
    if a>0 and near and not pair:
        for a0,a1,rr in PRESS_ARCS:
            prev=None
            for j in range(17):
                t=j/16
                phi=rad(a0+(a1-a0)*t)
                r=rr+sin(t*4)*.0009
                width=.000473*min(1,.1+6*(1-t),.12+6*t)
                # A very shallow raised burr with both edges pressed
                # into the turned face. Let the mark run out at each end.
                height=.000046*min(1.,t*7.,(1.-t)*4.)+.000005
                row=g.row(((r+u*width)*cos(phi),-.005-d,(r+u*width)*sin(phi))
                         for u,d in ((1.,-.000061),(.72,height),(-.78,height),(-1.,-.000061)))
                if prev:
                    for k,m in enumerate((p.rim,p.bolt if j%5!=1 else p.dull,p.rim)):
                        g.face((row[k],row[k+1],prev[k+1],prev[k]),m)
                prev=row
    g.put('Jet seat and socket screws',frame,sharp=32)

def sleeve(frame,paint,cuts):
    """The crown pair share little room across the beam. Preserve the two
    original axes and leave a narrow web between their heat liners."""
    angle=abs(math.degrees(frame.rotation_euler.z))
    pair=angle>170
    near=frame.location.z>BREAK
    n=JET_SECTIONS[0 if near else 1]
    scale=.709 if pair else 1
    cuts.append(Cut(frame,disc(24,.059*scale)))
    jet_mount(frame,paint,scale,pair,near)
    def part(stub,profile,cap=None):
        ob=members(frame,stub)[0]
        g=Batch()
        g.turn(n,[(d*.001*scale,z*.001*scale,m) for d,z,m in profile],cap)
        g.put(stub,frame,ob,sharp=32)
    p=paint
    part('Jet ferrule',[
        (73,-7,None),(73,.4,p.seal),(72.2,1.9,p.seal),(70.9,2.5,p.seal),
        (69.5,2.5,p.black),(69,3.3,p.jet),(67.2,4.7,p.rim),
        (66.8,4.9,p.dural),(66.1,5,p.rim),
        (58.3,5,p.jet),(57.3,4.4,p.rim),(56.6,3,p.jet),(54,3,p.black),
        (53,-8,p.bore)])
    part('Jet lip',[
        (55,-6,None),(55,4,p.jet),(54.3,4.92,p.jet),(53.26,5.38,p.cu2),
        (52.7,5.48,p.cu),(51.97,5.6,p.cu),(51.45,5.62,p.cu),
        (51.2,5.53,p.cu2),(51.02,5.60,p.cu),(50.05,5.6,p.cu),
        (49.64,5.42,p.cu),(49.3,5.16,p.cu2),(48.28,5.13,p.jet),(47.5,4,p.bore),
        (47.5,1,p.cu2),(46.4,.25,p.bore),(43,.25,p.bore),(43,-8,p.bore)])
    part('CM jet',[
        (46,-6,None),(46,1.2,p.jet),(45.3,2.1,p.rim),(44.2,2.4,p.rim),
        (42.6,2.4,p.jet),(41.9,2,p.bore),(41.5,.9,p.bore),(41.4,-5,p.bore),
        (40.7,-6,p.jet),(40.7,-9,p.jet),(39.5,-15,p.bore),
        (37.8,-19,p.bore),(36.85,-19.8,p.jet),(36.8,-21,p.bore),
        (25,-55,p.bore),
        (15,-78,p.bore),(12,-90,p.bottom),(12,-110,p.bottom)],p.bottom)


# Windows

def make_flashing(p):
    # The narrow, repeatedly pressed strips covering the window seats can
    # take substantially more relief than the sheets on the main flanks.
    mat=p.flashing
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    uv=next(n for n in nodes if n.type=='TEX_COORD')
    original=next(n for n in nodes if n.type=='BUMP')
    ridges=shared._detail_map(mat,'CONE_roll','acg_foil002','disp.jpg',
                              uv.outputs['Object'],.44,(-700,-560),True)
    creased=nodes.new('ShaderNodeBump')
    creased.location=(-422,-537)
    creased.inputs['Distance'].default_value=.0037
    creased.inputs['Strength'].default_value=.8
    link(ridges,creased.inputs['Height'])
    link(creased.outputs[0],original.inputs['Normal'])

def flashing(frame,p,points,r,index):
    """Form a pressed, turned silver ribbon from the planar outer rebate
    down onto the curved cabin wall. Each corner has its own tiny gather."""
    outline=[]
    for (x,y),(a,b) in zip(points,points[1:]+points[:1]):
        count=math.ceil(math.hypot(a-x,b-y)*r/.017)
        for j in range(count):
            outline.append((x+(a-x)*j/count,y+(b-y)*j/count))
    R=radius(frame.location.z)
    g=Batch()
    prev=None
    for u,d,m in ((1,-.003,None),(.985,.001,p.rim),(.897,.0019,p.flashing),
            (.75,.0032,p.flashing),(.44,.003,p.flashing),(.235,.0038,p.flashing),
            (.185,.0037,p.edge),(.136,.001,p.jet),(.006,.001,p.black),(-.048,-.003,p.seal)):
        def point(i,x,z):
            s=r+(.257 if index else .328)*u
            tx=x*s
            t=z*s
            wave=.00094*sin(i*2.1+index)*sin(pi*u)+.00044*cos(1.9*i+index+u)
            sag=.5*CS*tx*tx/(R-SN*t)
            return (tx,sag*min(1.,1.36*u)-d+wave,t)
        row=g.row(point(i,*v) for i,v in enumerate(outline))
        if prev is not None:
            g.bridge(prev,row,m)
        prev=row
    g.put('Pressed foil at pane',frame,sharp=31)

def set_panes(p):
    """The outer heat pane sees the ground, the pressure pane sees an unlit
    baffle. A slight coating colour is visible only in reflected light."""
    for i,mat in enumerate(p.glass):
        b=mat.node_tree.nodes['Principled BSDF']
        b.inputs['IOR'].default_value=1.475
        b.inputs['Transmission Weight'].default_value=(.927,.854,.842,.817,.864)[i]
        b.inputs['Metallic'].default_value=.026 if i==0 else .12
        b.inputs['Coat Weight'].default_value=(.093,.184,.226,.163,.204)[i]
        b.inputs['Coat Roughness'].default_value=.054
        b.inputs['Coat Tint'].default_value=shared._rgba('D6DDFA')

def glazing(frame,kind,index,paint,cuts):
    p=paint
    if kind=='Hatch window':
        pts=disc(80,PANE)
        cuts.append(Cut(frame,disc(32,.142)))
    elif kind=='Side window':
        pts=rectangle(.33,.33,.026)
        cuts.append(Cut(frame,[(x*1.15,y*1.15) for x,y in pts]))
    else:
        s=1 if frame.location.x>0 else -1
        pts=[(x*s,t) for x,t in ((-.11,-.128),(-.094,-.165),(.102,-.165),(.102,.153),
                                 (.067,.165),(-.11,.006))][::s]
        # Round off the sharpest tips of the two forward lights.
        pts=[(x*.94+u*.06,z*.94+v*.06) for j,(x,z) in enumerate(pts)
              for u,v in (pts[j-1],pts[(j+1)%len(pts)])]
        cuts.append(Cut(frame,[(x*1.18,y*1.18) for x,y in pts]))
    old=members(frame,kind)
    drop(old[1:])
    r=1.485 if index==0 else (1.36 if kind=='Side window' else 1.45)
    g=Batch()
    flashing(frame,p,pts,r,index)
    ring=p.bezel if index==0 else p.dural
    g.section(pts,[(r,-.035,None),(r,.002,p.black),(r-.016,.006,p.jet),
                   (r-.03,.009,p.rim),(r-.07,.010,p.edge),(r-.082,.009,p.seal),
                   (r-.10,.009,p.black),(r-.137,.012,ring),
                   (1.139,.012,ring),(1.116,.011,p.edge),
                   (1.093,.007,p.rim),(1.079,.005,p.black),
                   (1.06,.004,p.seal),(1.032,.003,p.seal),
                   (1.017,.0005,p.black),(1.,-.012,p.jet),(1.,-.018,p.black),
                   (.97,-.038,p.bore),(.956,-.041,p.rim),(.94,-.043,p.bore),
                   (.94,-.056,p.bore),(.92,-.068,p.black)],p.bottom)
    g.put('Glazing seat and baffle',frame)
    # Solid outer heat pane & darker second reflection inside the hatch.
    g=Batch()
    g.section(pts,[(1.006,-.025,None),(1.006,-.016,p.glass[index])],p.glass[index])
    g.face(reversed(range(len(pts))),p.glass[index])
    g.section(pts,[(.99,-.054,None),(.99,-.048,p.black)],p.smoke)
    g.put(kind,frame,old[0])
    fix=members(frame,'Bezel bolt')+members(frame,'Clamp')
    g=Batch()
    rng=Random(SEED+98*index)
    if index==0:
        for i,(x,z) in enumerate(disc(HATCH_STUDS,.145,turn=rad(.5))):
            metal=p.dull if i in DULL_STUDS else p.bolt
            setting(g,x,z,.012,.0067,p,metal,rng.random()*pi)
    elif kind=='Side window':
        for j in (-1,1):
            for t in (-.177,-.072,.072,.177):
                setting(g,t,j*.193,.012,.0077,p,p.bolt,rng.random()*pi)
                setting(g,j*.193,t,.012,.0077,p,p.rim,rng.random()*pi)
    else:
        for u,v in ((-.103,-.203),(.098,-.203),(.124,-.057),(.124,.113),
                    (.056,.179),(-.131,-.132),(-.132,-.032),(-.039,.101)):
            setting(g,s*u,v,.0117,.0063,p,p.bolt,rng.random()*pi)
    g.put('Bezel bolt',frame,fix[0])
    drop(fix[1:])


# Solar control tape

def metal_film(mat,lap=False):
    """Brushed aluminized Kapton, each run in its own UVs. The displacement
    map of loose foil is used only as a very shallow pressure imprint here.
    Keep long wavelength bends intact across the joins."""
    tree=mat.node_tree
    nodes=tree.nodes
    link=tree.links.new
    bs=nodes['Principled BSDF']
    for n in list(nodes):
        if n.type not in ('BSDF_PRINCIPLED','OUTPUT_MATERIAL'):
            nodes.remove(n)
    def node(kind,name,x,y):
        n=nodes.new('ShaderNode'+kind)
        n.label=name
        n.location=(x,y)
        return n
    def scale(inp,q,x,y):
        n=node('VectorMath','Roll direction',x,y)
        n.operation='MULTIPLY'
        n.inputs[1].default_value=q
        link(inp,n.inputs[0])
        return n.outputs[0]
    def mathnode(op,a,b,x,y):
        n=node('Math','',x,y)
        n.operation=op
        link(a,n.inputs[0])
        if isinstance(b,(int,float)):
            n.inputs[1].default_value=b
        else:
            link(b,n.inputs[1])
        return n.outputs[0]
    def bump(height,amount,previous,x,y):
        b=node('Bump','Forming depth',x,y)
        b.inputs['Distance'].default_value=amount
        b.inputs['Strength'].default_value=.82
        link(height,b.inputs['Height'])
        if previous: link(previous,b.inputs['Normal'])
        return b.outputs[0]
    def noise(xyz,scale,detail,x,y):
        n=node('TexNoise','',x,y)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.48
        link(xyz,n.inputs['Vector'])
        return n.outputs[0]
    uv=node('UVMap','Applied longitudinally',-1930,150)
    uv.uv_map='CONE_roll'
    tc=node('TexCoord','Centred on BASE_CM',-1920,-285)
    tension=node('Attribute','Hand pressure at the end of each run',-1130,40)
    tension.attribute_name='CONE_tension'
    t=tension.outputs['Fac']
    alloy=node('Attribute','Finish varies between rolls',-900,635)
    alloy.attribute_name='CONE_silver'
    tangent=node('Tangent','Length of roll',-230,-480)
    tangent.direction_type='UV_MAP'
    tangent.uv_map=uv.uv_map
    link(tangent.outputs[0],bs.inputs['Tangent'])
    bs.inputs['Anisotropic'].default_value=.42
    bs.inputs['Metallic'].default_value=.965 if not lap else .918
    burnish=node('Attribute','Finish after burnishing',-885,837)
    burnish.attribute_name='CONE_burnish'
    # Long broad reflections with sharp, partly lifted edges.
    broad=noise(tc.outputs['Object'],5.4,2.0,-1610,-300)
    axis=scale(uv.outputs[0],(1,3.9,1),-1690,90)
    middle=noise(axis,7.8,2.7,-1470,85)
    tooling=shared._detail_map(mat,'CONE_roll','acg_metal009','rough.jpg',
                               uv.outputs[0],.495,(-1270,620))
    foil=shared._detail_map(mat,'CONE_roll','acg_foil002','disp.jpg',
                            uv.outputs[0],.715,(-1190,-565))
    # The Sun and the mirror image of Eagle can describe every crease
    # unaided. Over the broad uniform lunar return let the slight change
    # of reflectance from compressing the laminate show as well.
    lay=mathnode('MULTIPLY',foil,.433,-910,-738)
    lay=mathnode('ADD',lay,.785,-703,-752)
    # Very light wipe marks confined to the pressed margins. Roll UVs
    # change at each edge, so two adjacent lengths never have a single
    # continuous wipe. These affect polish much more than density.
    wipe=shared._detail_map(mat,'CONE_roll','acg_surfaceimperfections003','opacity.jpg',
                            uv.outputs[0],.319,(-1550,-925))
    contact=mathnode('MULTIPLY',wipe,t,-1193,-937)
    contact=mathnode('MINIMUM',contact,.81,-1001,-937)
    lay=mathnode('SUBTRACT',lay,mathnode('MULTIPLY',contact,.64,-807,-968),-530,-809)
    toning=node('VectorMath','Pressure at the silver interface',-273,726)
    toning.operation='SCALE'
    link(alloy.outputs['Color'],toning.inputs[0])
    link(lay,toning.inputs['Scale'])
    link(toning.outputs['Vector'],bs.inputs['Base Color'])
    f=mathnode('MULTIPLY',tooling,.214,-880,390)
    f=mathnode('ADD',f,.083 if lap else .037,-670,325)
    f=mathnode('ADD',f,burnish.outputs['Fac'],-451,460)
    f=mathnode('ADD',f,mathnode('MULTIPLY',t,.062,-655,110),-245,302)
    f=mathnode('ADD',f,mathnode('MULTIPLY',contact,.153,-606,-939),-112,193)
    link(f,bs.inputs['Roughness'])
    n=bump(broad,.00245,None,-1110,-240)
    n=bump(middle,.000775,n,-876,-215)
    pressure=mathnode('MULTIPLY',t,.00119,-865,4)
    amp=mathnode('ADD',pressure,.00087 if lap else .000365,-651,-91)
    n=bump(foil,.001,n,-424,-70)
    link(amp,n.node.inputs['Distance'])
    link(n,bs.inputs['Normal'])

def pressure_fold(key,t,u):
    x,travel,end=CREASES[key]
    s=min(1,t/end)
    width=.083-.043*s
    a=(u-x-travel*(s+.08*sin(tau*s)))/width
    # One crease was worked down partway along its length. Let the
    # long reflected line lose strength where the tool passed.
    press=(1.-.42*math.exp(-((s-.45)/.205)**2)) if key==(1,39) else 1.
    lift=.00058*press*math.exp(-a*a)*(1-s)**.75
    return lift, 2*a*lift*CS/(width*.036)

# Pieces bridging neighbouring rolls, in small groups tucked behind the nose
# return. Azimuth, mm aft along slope, length, width, angle, free corner lift
# in mm (sign selects which end). Most of the face stays hard down.
BRIDGES=(
    (96.5,68,47,16,11,.49), (104.2,36,44,14,-21,0),
    (115.1,34,58,20,-7,-.81), (117.1,179,39,13,19,0),
    (125.2,129,60,16,-12,1.38),
    (145.7,178,64,20,8,-1.54), (149.7,211,38,12,15,0),
    (152.3,33,69,16,-2,.43), (157.3,102,61,19,-9,-.86),
    (163.65,104,43,12,3,0), (174.8,35,54,23,3,0),
    (182.0,82,58,13,4,0),
)


def tape_datum(cm):
    """Temporary surface for fitting the edges of overlaid strips. Project
    to the real pressed creases and laps, including the tiny chord sag."""
    from mathutils.bvhtree import BVHTree
    me=members(cm,'Kapton strips')[1].data
    tree=BVHTree.FromPolygons([v.co for v in me.vertices],[f.vertices[:] for f in me.polygons])
    def support(a,z):
        n=V((CS*sin(a),-CS*cos(a),SN))
        pt=V(skin(a,z))
        hit=tree.ray_cast(pt+.003*n,-n,.006)[0]
        return (hit-pt).dot(n) if hit is not None else .00007
    return support


def nose_bedding(cm,p,support,edge):
    """Traces from bedding the film. At the dark edge the putty is struck
    off nearly flush, with two short areas where it squeezes out. The very
    thin, translucent-looking adhesive lines follow the actual tape edges."""
    g=Batch()
    for az,w,height in ((122.4,.115,.00157),(149.5,.083,.00119)):
        prev=None
        for j in range(97):
            t=j/48-1.
            a=rad(az)+w*t
            weight=(1-t*t)**.69
            lobes=1+.18*sin(11*t+az)+.073*cos(47*t-.7)+.116*sin(23*t+az)
            bead=height*weight*lobes
            bed=support(a,TIP-.0217)
            # Nest the fill into both surfaces. On the shallow side of
            # the fillet, a trailing feather from the application blade.
            points=[]
            for y,d in ((-.0023,-.0003),(-.84*bead,.25*bead),(-.23*bead,.65*bead),
                        (.13*bead,.73*bead),(.48*bead,.49*bead),(.91*bead,.22*bead),
                        (1.59*bead,-.00014)):
                z=TIP-.02148-y
                rr=max(.53999,radius(z)+bed/CS)
                points.append(radial(a,rr+d-.000046,z))
            cur=g.row(points)
            if prev:
                for k,m in enumerate((p.jet,p.binder,p.seal,p.seal,p.binder,p.binder)):
                    g.face((prev[k],prev[k+1],cur[k+1],cur[k]),m)
            prev=cur
    # Widths and lengths in millimetres. These are broken lines, never a
    # continuous outline. Start and end by running out under one edge.
    for i,down,length,width in (
        (31,30,39,.7),(33,64,46,.47),(35,108,32,.72),(36,36,56,.43),
        (38,166,72,.84),(41,45,37,.71),(43,83,55,.58),(44,213,42,.63),
        (46,47,40,.88),(49,31,51,.79)):
        prev=None
        for j in range(37):
            f=j/36
            z=TIP-(down+f*length)*CS*.001
            a=edge(i,(z-BREAK)/(TIP-BREAK))
            smear=(sin(f*pi)**.64)*(.88+.12*sin(j*.85+i)+.23*sin(17*f+6*i))
            w=width*.001*smear
            h=.000147*smear
            drift=.00013*sin(i*5+11*f)+.000062*cos(32*f)
            pts=[]
            for u,d in ((-.12,-.000073),(.04,h*.83),(.32,h),(.8,h*.61),(1.18,-.000071)):
                th=a+(u*w+drift)/radius(z)
                pts.append(skin(th,z,support(th,z)+d))
            cur=g.row(pts)
            if prev:
                g.bridge(cur,prev,p.resin if i%3 else p.size,False)
            prev=cur
    g.put('Bedding at film edges',cm,sharp=33)


def torque_marks(cm,p):
    """Two scuffed arcs on the return. Fine high lip and dull rubbed floor
    where the tool went on at an angle. Stay on the land beside the drive."""
    g=Batch()
    for idx,start,end in ((8,-27.,148.),(9,152.,287.)):
        a=tau*idx/TIP_RETAINERS+rad(6.25)
        prev=None
        for j in range(31):
            f=j/30
            th=rad(start+f*(end-start))
            r=.00354+.00038*sin(f*3+idx)+.00046*f
            w=(.00015+.000057*sin(34*f))*sin(pi*f)**.63
            pts=[]
            for offset,h in ((-1.3,-.000031),(-.81,.000028),(.46,.000043),
                             (1.12,.000038),(1.36,-.000021)):
                rr=r+offset*w
                pts.append(radial(a+rr*cos(th)/.54,.54+h,TIP-.017+.71*rr*sin(th)))
            curr=g.row(pts)
            if prev:
                for k,m in enumerate((p.dull,p.rim,p.edge,p.rim)):
                    g.face((prev[k],prev[k+1],curr[k+1],curr[k]),m)
            prev=curr
    g.put('Tool witness on bolt seats',cm,sharp=28)


def bridge_laps(cm,p,support):
    """Short silver reinforcement lengths with sheared corners, turned
    edges, tool pressure and a few incompletely flattened feather ends."""
    g=Batch()
    grain=[]; pressure=[]; col=[]; shine=[]
    animated={4:[],5:[]}
    rng=Random(SEED+106)
    us=(-1.,-.985,-.942,-.85,-.747,-.62,-.48,-.33,-.164,.01,.17,.33,.49,.62,.73,.828,.91,.961,.989,1.)
    vs=(-1.,-.93,-.784,-.474,-.13,.18,.49,.788,.93,1.)
    for idx,(az,down,length,width,deg,rise) in enumerate(BRIDGES):
        a=rad(az); c=cos(rad(deg)); s=sin(rad(deg))
        z0=TIP-.001*down*CS
        r0=radius(z0)
        u0,v0=rng.random(),rng.random()
        shade=rng.uniform(.82,1.0)
        warm=rng.uniform(-.047,.041)
        color=(.765*shade-warm,.785*shade,.824*shade+warm,1)
        finish=rng.uniform(-.011,.048)
        if idx==1:
            color=(.758,.813,.882,1)
            finish=-.025
        skew=rng.uniform(-.06,.065)
        corner=rng.choice((-1,1))
        direction=1 if rise>0 else -1
        rows=[]; inside={}
        for j,v in enumerate(vs):
            row=[]
            for k,u in enumerate(us):
                # One guillotined point and a slightly wandering hand cut.
                snip=max(0,corner*v-.55)*max(0,abs(u)-.75)
                x=.0005*length*(u-(.61+.4*cos(idx))*u*snip+skew*v)
                y=.0005*width*(v-.49*v*snip)
                if idx==0:
                    # Taper the end cut across the rolled corner.
                    y+=.0016*max(0.,u-.06)*(1.-v)
                    x-=.0043*max(0.,-v-.32)*max(0.,u+.12)
                x+=.00024*sin(v*6+idx+.5*u)
                y+=.00026*sin(u*5+2*idx+v)+.00016*sin(14*u+idx)
                z=z0+(x*s+y*c)*CS
                a1=a+(x*c-y*s)/r0
                # Broad, diagonal thumb press, and a puckered lip over the lap.
                end=max(0.,(u*direction-.43)/.57)**2
                loose=end*(.53+.47*v*corner)**2
                cr=math.exp(-((u-.154*v-.24*cos(idx*5))/.107)**2)
                ridge=.00016*cr*(.6+.4*v*corner)
                pinch=abs(u)**9+.9*abs(v)**6
                base_h=support(a1,z)
                relief=.000221+.000031*sin(9*u+4*v-idx)+.000039*cos(2*u-8*v+idx)
                # The adjacent repairs on the swept shoulder are thinner
                # stock. Press the backing right to the cut line.
                layer=(.93,.91)[idx] if idx<2 else 1.
                relief=layer*(relief+ridge+.000037*pinch)
                d=base_h+relief+.001*abs(rise)*loose
                n=V((CS*sin(a1),-CS*cos(a1),SN))
                pt=V(skin(a1,z,d))
                vert=len(g.v)
                row.append(vert)
                g.v.append(pt)
                grain.append((u0+x,v0+y))
                pressure.append(.13+.31*pinch+.23*cr)
                col.extend(color)
                shine.append(finish+.019*cr)
                if k in (0,len(us)-1) or j in (0,len(vs)-1):
                    inside[vert]=pt-n*(relief+.000091*layer)
                if idx in animated and loose>0.:
                    animated[idx].append((vert,n*loose))
            if rows: g.bridge(rows[-1],row,p.silver,False)
            rows.append(row)
        # A physical edge all the way round. The underside of each small
        # turned corner is the same silver laminate, clamped at its root.
        contour=rows[0]+[r[-1] for r in rows[1:-1]]+rows[-1][::-1]+[r[0] for r in rows[-2:0:-1]]
        inner=g.row(inside[k] for k in contour)
        # The backing shows on a few cut edges under grazing sunlight.
        if idx==1:
            # This little repair was burnished down hard. Its lower
            # edge has a dark bead of the bedding compound on it.
            g.bridge(inner,contour,p.seal)
        else:
            g.bridge(inner,contour,p.size if idx in (6,9) else p.lap)
        for k in contour:
            grain.append(grain[k])
            pressure.append(.38)
            col.extend((.427,.408,.361,1.))
            shine.append(.052)
        if idx in animated:
            heels=dict(zip(contour,inner))
            animated[idx].extend([(heels[k],v) for k,v in animated[idx] if k in heels])
    obj=g.put('Transverse laps',cm,sharp=39)
    me=obj.data
    uv=[f for loop in me.loops for f in grain[loop.vertex_index]]
    me.uv_layers.new(name='CONE_roll').data.foreach_set('uv',uv)
    me.attributes.new('CONE_tension','FLOAT','POINT').data.foreach_set('value',pressure)
    me.attributes.new('CONE_burnish','FLOAT','POINT').data.foreach_set('value',shine)
    me.color_attributes.new(name='CONE_silver',type='FLOAT_COLOR',domain='POINT').data.foreach_set('color',col)
    # Small elastic response transmitted by the collar at unlatching.
    # Max travel 0.68 mm, mostly read as the moving reflection, no wind.
    obj.shape_key_add(name='CONE_At rest')
    me.shape_keys.name='CONE_Release'
    for i,(idx,verts) in enumerate(animated.items()):
        key=obj.shape_key_add(name='CONE_Relax %02d'%idx,from_mix=False)
        key.slider_min=-1.
        for k,n in verts:
            key.data[k].co+=n*(.00068 if not i else .00053)
        seq=[(-1,0),(0,0),(1.4,1.),(3.1,-.54),(5.2,.27),(7.6,-.09),(10,.024),(12,0)]
        for offset,val in seq:
            key.value=val
            key.keyframe_insert('value',frame=base.RELEASE+offset*(1.+i*.17))
    me.shape_keys.animation_data.action.name='CONE_Release flex'
    # Shots have independent local clocks. Clamp back to the rest shape
    # outside the release distance so the impulse cannot recur later.
    rest=me.attributes.new('CONE_Bonded','FLOAT_VECTOR','POINT')
    rest.data.foreach_set('vector',[a for v in g.v for a in v])
    group=bpy.data.node_groups.new('CONE_Clear of Eagle','GeometryNodeTree')
    group.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    def add(name,x,y):
        node=group.nodes.new(name)
        node.location=(x,y)
        return node
    source=add('NodeGroupInput',-385,250)
    sink=add('NodeGroupOutput',290,250)
    guide=add('GeometryNodeObjectInfo',-690,0)
    guide.transform_space='RELATIVE'
    guide.inputs['Object'].default_value=base.obj(base.LM)
    distance=add('ShaderNodeVectorMath',-481,0)
    distance.operation='LENGTH'
    free=add('ShaderNodeMath',-275,0)
    free.operation='GREATER_THAN'
    free.inputs[1].default_value=base.LM_SEAT+base.CM_SEAT+.75
    at_rest=add('GeometryNodeInputNamedAttribute',-254,-213)
    at_rest.data_type='FLOAT_VECTOR'
    at_rest.inputs['Name'].default_value=rest.name
    clamp=add('GeometryNodeSetPosition',47,225)
    link=group.links.new
    link(source.outputs[0],clamp.inputs[0])
    link(guide.outputs['Location'],distance.inputs[0])
    link(distance.outputs['Value'],free.inputs[0])
    link(free.outputs[0],clamp.inputs['Selection'])
    link(at_rest.outputs[0],clamp.inputs['Position'])
    link(clamp.outputs[0],sink.inputs[0])
    obj.modifiers.new('CONE_After separation','NODES').node_group=group


def repair_ends(cm,p,support):
    """A few ends were sealed with short additional pieces of the same
    material, slightly skew, with one corner clipped. Tuck under the metal
    lands at both edges, physical thickness about a quarter of a mm."""
    g=Batch()
    grain=[]; pressure=[]; col=[]
    for num,(az,w,h,skew,nose) in enumerate(RETOUCH):
        prev=None
        distances=(-.019,0,.032,.093,.18,.36,.54,.78,.908,.965,.989,1.)
        for j,v in enumerate(distances):
            def pos(u):
                trim=(.038+.051*num)*min(1.,max(0.,(abs(u)-.64)/.36))
                y=(v-.5)*h+w*u*skew+(.5-v)*h*trim+.00028*sin(u*8+num)
                z=(TIP-.010*CS if nose else BREAK+.018*CS)+y*CS+(.5*h*CS*(-1 if nose else 1))
                x=u*w*(1-.06*(v-.5))+.00041*sin(v*15+num*2+u)
                d=.000254+.000039*cos(u*9+v*5)+.000061*math.exp(-((u-.72*v)/.153)**2)
                grain.append((y+num*.31,-x+num*.37))
                pressure.append(.116+.38*v**4+.22*u**4)
                col.extend((.682,.77,.817,1.))
                # Lightly compressed, eased down into the existing film.
                fade=min(1.,(1-abs(u))/.096, min(v+.019,1-v)/.072)
                d=d*fade-.000052*(1-fade)+support(rad(az)+x/radius(z),z)
                return patch(rad(az),z,x,0,d)
            row=g.row(pos(u) for u in (-1,-.976,-.94,-.88,-.63,-.32,0,.32,.63,.88,.94,.976,1))
            if prev:
                g.bridge(prev,row,p.silver if j not in (1,len(distances)-1) else p.lap,False)
            prev=row
    ob=g.put('Taped splice ends',cm,sharp=45)
    me=ob.data
    uv=[f for loop in me.loops for f in grain[loop.vertex_index]]
    me.uv_layers.new(name='CONE_roll').data.foreach_set('uv',uv)
    me.attributes.new('CONE_tension','FLOAT','POINT').data.foreach_set('value',pressure)
    me.color_attributes.new(name='CONE_silver',type='FLOAT_COLOR',domain='POINT').data.foreach_set('color',col)


def bedding(angle,z):
    """Pressure from cutting, rolling back and burnishing short runs round the
    side door. Peak at the seal line, then fall off into the untouched field."""
    x=abs(angle)*radius(z)
    t=(z-HATCH)/CS
    side=x-(.439-.104*t)
    distance=max(side,-.505-t,t-.351)
    press=.94*math.exp(-(distance/.092)**2)
    # The paired latches and the window all interrupt the original long runs.
    if distance<.13:
        press+=.67*math.exp(-((x-.32)/.132)**2)
        press+=.58*math.exp(-((math.hypot(x,t)-.22)/.08)**2)
    return press*(1.+.34*cos(17*x+24*t))

def strips(cm,p,cuts,upper):
    """Cut over the measured window and jet seats. Angular coordinates run
    once round the hull. Each edge has a real 0.1 mm eased overlap. Custom
    normals preserve the 33° silhouette across the clipped polygons."""
    old=members(cm,'Kapton strips')[upper]
    lo,hi=(BREAK,TIP) if upper else (HEEL,BREAK)
    count=RUNS[upper]; rows=ROWS[upper]
    da=tau/count
    g=Batch()
    normals=[]; uv=[]; stains=[]; tint=[]; burnish=[]
    rng=Random(SEED+upper)
    rolls=Random(SEED+108+upper)
    guides=[(rolls.uniform(-.096,.096),rolls.uniform(-.151,.151)) for i in range(count)]
    # Lay down two adjoining lengths against the same changing edge.
    def edge(i,t):
        j=i%count
        # A dragged guide at the forward end. Both runs share one moving
        # boundary down to the smaller direction changes of a hand-laid edge.
        pos,slant=guides[j]
        drift=pos+(t-.5)*slant+.029*sin(j*1.897+t*5.5)+.017*cos(j*3.73+t*12.55)
        if upper:
            drift+=.008*sin(26*t+2*j)+.0032*cos(61*t-4.2*j)
        if (upper,j) in LAPS:
            y,k=LAPS[upper,j]
            drift+=k*math.exp(-((t-y)/.089)**2)
        return da*(i+drift)

    for i in range(count):
        key=upper,i
        a=i*da
        relevant=[c for c in cuts if abs(around(a+.5*da-c.a))<c.da+da and
                  c.z+c.dz>lo and c.z-c.dz<hi]
        offset=(rng.random(),rng.random())
        cooler=rng.uniform(-.031,.023)
        val=rng.uniform(.875,1.045)*(.978+.039*sin(.67*i))
        polish=rolls.uniform(-.024,.022)
        # Slight straw tint where the film shows through the silver.
        if rolls.random()<.12:
            cooler-=.083
            polish+=.016
        if not upper:
            # Wider lengths on the aft shield. A difference in winding
            # tension changes the return within each roll. Preserve a
            # single broad sweep of the Sun over these small distortions.
            polish+=.017*sin(i*4.33)-.006
            val*=.968+.047*cos(i*7.97)
        if key==REPLACEMENT:
            val*=.704
            polish+=.027
        col=(.747*val-cooler,.817*val,.902*val+cooler,1.)
        # Gentle crossfall, and a little twist from one end to the other.
        lean=rng.uniform(-.010,.010)
        lifted=rng.uniform(.000084,.000211)
        ridge=rng.uniform(.000054,.000163)
        lap_frac=rng.uniform(.035,.08)
        twist=rolls.uniform(-.009,.009)
        def points(j):
            f=j/rows
            t=(1.-(1.-f)**1.61 if upper else .64*f+.36*(.5-.5*cos(pi*f)))
            z=lo+(hi-lo)*t
            l=edge(i,t)
            w=edge(i+1,t)-l
            m=lap_frac*(1+.245*cos(17*t+i)+.093*sin(42*t+5*i))
            height=lifted*(1+.35*sin(t*24+i*4.8)+.151*cos(47*t-i))
            row=[]
            cross=[(0,0,0),(.091,0,0),(.48,ridge,.001),(.87,.00001,0)]
            if key in CREASES:
                cross=[(.87*b/24,ridge*sin(pi*.87*b/24),.001) for b in range(25)]
            roll=height*CS/(m*w*radius(z))
            cross.extend([(1-m,.000043,-.39*roll),(1-.40*m,height,-.66*roll),
                          (1-.23*m,height*.965,1.76*roll),(1,0,3.15*roll)])
            for u,h,s in cross:
                th=l+w*u
                pull=0.
                if key in CORNERS:
                    end,side=CORNERS[key]
                    pull=math.exp(-((end-t)/.128)**2 - ((side-u)/.47)**2)
                    h+=.00039*pull*sin(pi*u)
                if key in CREASES and t>.69:
                    lift,shove=pressure_fold(key,1.-t,u)
                    s+=shove
                    h+=lift
                # Broad reflections turn gradually before being broken by the tiny lap.
                slope=lean+.0063*sin(t*23+i*17.26)+s+.013*(u-.44)+.029*pull*(2*u-1)
                xyz=radial(th,radius(z)+h,z)
                row.append((th,z,h,*xyz,slope,u,pull))
            return row

        prev=points(0)
        for j in range(rows):
            curr=points(j+1)
            z=prev[0][1]; zn=curr[0][1]
            for b in range(len(curr)-1):
                lap=b>=len(curr)-3
                pieces=[[prev[b],prev[b+1],curr[b+1],curr[b]]]
                for c in relevant:
                    if c.z+c.dz>z and c.z-c.dz<zn:
                        pieces=[part for piece in pieces for part in c.trim(piece)]
                for pts in pieces:
                    verts=g.row(v[3:6] for v in pts)
                    for th,y,h,x0,y0,z0,slope,u,pull in pts:
                        t=(y-lo)/(hi-lo)
                        mer=twist+.0058*sin(32*t+i*8.4+u*1.1)
                        if not upper:
                            # Puckering against the lip of the curved heel
                            # and the edge of the forward heat shield.
                            k=.38+.88*math.exp(-min(t,1-t)*9)
                            k*=1.+.58*sin(7.42*i+13*t)
                            slope+=k*(.031*sin(i*2.1+18*t+3*u)+.022*cos(37*t-i+u))
                            mer+=k*(.023*cos(23*t+9*i+u*3.7)+.009*sin(i+6*u))
                        inv=1./sqrt(1.+slope*slope+mer*mer)
                        normals.append((((CS-mer*SN)*sin(th)+slope*cos(th))*inv,
                                        (-(CS-mer*SN)*cos(th)+slope*sin(th))*inv,(SN+mer*CS)*inv))
                        uv.extend((offset[0]+(y-lo)/CS,offset[1]-(th-a)*radius(y)))
                        edge_pressure=abs(2*u-1)**6
                        pressure=.69*math.exp(-min(1-t,t)*19)+(.41+.17*sin(t*41+i))*edge_pressure
                        # Local bedding around inserts compresses the adhesive.
                        for c in relevant:
                            dx=c.r*around(th-c.a)
                            dr=(y-c.z)/CS
                            bore=max(.025,c.da*c.r*.8)
                            q=(math.hypot(dx,dr)-1.18*bore)/.019
                            pressure+=.53*math.exp(-q*q)
                        # A few lengths were pressed down again, just aft
                        # of the folded lip. The door keeps its own sheen.
                        laydown=0.
                        if upper and t>.36:
                            for az,station,reach,span,turn,force in ROLL_PRESSURE:
                                along=around(th-az)
                                if abs(along)<reach*2.5:
                                    v=(t-station-along*turn+.014*cos(29*th))/span
                                    laydown+=force*math.exp(-(v*v+(along/reach)**2))
                            laydown*=.81+.13*sin(i*11+t*19)+.06*sin(7*u+8*t)
                            pressure+=.94*laydown
                        if not upper and abs(around(th))<.75:
                            pressure+=bedding(around(th),y)
                        stains.append(pressure+pull*.79)
                        burnish.append(polish+.008*cos(23*t+i)-.016*laydown)
                        if lap:
                            tint.extend((.65*val,.683*val,.696*val,1))
                        elif laydown>.0001:
                            tint.extend((col[0]*(1-.081*laydown),col[1]*(1-.099*laydown),
                                         col[2]*(1-.148*laydown),1))
                        else:
                            tint.extend(col)
                    g.face(verts,p.lap if lap else p.silver)
            prev=curr
    ob=g.put('Kapton strips',cm,old,sharp=0)
    me=ob.data
    me.normals_split_custom_set_from_vertices(normals)
    # Faces have private vertices for edge normals, as well as for the
    # film grain coordinates that turn across each lap.
    me.uv_layers.new(name='CONE_roll').data.foreach_set('uv',uv)
    me.attributes.new('CONE_tension','FLOAT','POINT').data.foreach_set('value',stains)
    me.attributes.new('CONE_burnish','FLOAT','POINT').data.foreach_set('value',burnish)
    me.color_attributes.new(name='CONE_silver',type='FLOAT_COLOR',domain='POINT').data.foreach_set('color',tint)
    return edge

# Heat shield and shoulder

def skin(a,z,d=0):
    """A point on the flank displaced along the true normal."""
    return radial(a,radius(z)+d*CS,z+d*SN)

def lathe(g,profile,n):
    prev=None
    for r,z,m in profile:
        row=g.row(radial(tau*i/n,r,z) for i in range(n))
        if prev is not None:
            g.bridge(prev,row,m)
        prev=row

def aft_roll(cm,p):
    """Fillet into the rounded shoulder above the service fairing.
    190 mm meridian radius. The first few millimetres nest behind the SM."""
    g=Batch()
    r=.19
    profile=[(base.CM_RADIUS-.031,Z0-.051,None),(base.CM_RADIUS,Z0-.023,p.seal),
             (base.CM_RADIUS,Z0-.008,p.seal)]
    for i in range(8):
        a=i*A/7
        profile.append((R0+r*(cos(a)-CS),HEEL+r*(sin(a)-SN),p.foil))
    lathe(g,profile,BODY_SEGMENTS)
    g.put('Rounded shoulder',cm,owner('Rounded shoulder'),sharp=29)
    # Dark compressible seam with a very narrow bright metal edge.
    drop([owner('CM separation seam')])
    g=Batch()
    lathe(g,[(base.CM_RADIUS-.011,Z0-.018,None),(base.CM_RADIUS+.021,Z0-.014,p.black),
             (base.CM_RADIUS+.022,Z0-.012,p.rim),(base.CM_RADIUS+.022,Z0-.008,p.rim),
             (base.CM_RADIUS+.02,Z0-.006,p.dural),(base.CM_RADIUS+.016,Z0-.005,p.black),
             (base.CM_RADIUS+.015,Z0+.002,p.seal),(base.CM_RADIUS+.012,Z0+.006,p.seal),
             (base.CM_RADIUS-.012,Z0+.011,p.black)],BODY_SEGMENTS)
    g.put('CM separation seam',cm)

def heatshield(cm,p):
    """Replace the guide wires at the forward heatshield break with a
    folded margin and a gasket between the two taped shells. Cross section
    in millimetres, along the slope measured up from the 6.337 m join."""
    drop([owner('Forward heatshield seam'),owner('Seal')])
    slope_profile=[
        (-12.4,-2,None),(-12.4,.3,p.black),(-11.6,1.10,p.rim),
        (-9.8,1.42,p.dural),(-6.4,1.65,p.edge),(-5.8,1.52,p.rim),
        (-5.1,.82,p.jet),(-4.4,.82,p.black),(-3.8,1.34,p.seal),
        (-2.6,1.71,p.seal),(2.6,1.78,p.seal),(3.65,1.26,p.seal),
        (4.26,.69,p.black),(5,.69,p.black),(5.15,2.1,p.jet),
        (5.55,4.94,p.rim),(6.82,5.72,p.edge),(13.55,5.73,p.dural),
        (14.74,5.76,p.rim),(15.32,5.63,p.edge),(15.6,5.41,p.land),
        (21.5,.98,p.land),(21.81,.74,p.land),(22.25,.67,p.dural),
        (23.6,.63,p.foil),(23.6,-1.4,p.rim)]
    n=SEAM_SEGMENTS
    g=Batch()
    prev=None
    for t,d,m in slope_profile:
        def point(a):
            wav=sum(math.exp(-(around(a-b)/w)**2) for b,w in SEAL_RUNOUT)
            flute=wav*(.9+.31*cos(89*a)+.24*sin(308*a))
            dz=(t+(.98*flute if abs(t)<5.2 else 0)+.13*sin(19*a))
            h=d+(.54*flute if -4.4<t<4.27 else .07*sin(a*147))
            return skin(a,BREAK+dz*CS*.001,h*.001)
        row=g.row(point(tau*j/n) for j in range(n))
        if prev is not None:
            g.bridge(prev,row,m)
        prev=row
    g.put('Forward heatshield seam',cm,sharp=31)


# Side door

def patch(a,z,x,t,d):
    y=z+t*CS
    return skin(a+x/radius(y),y,d)

def hatch_frame(cm,p):
    drop(members(cm,'Hatch rebate'))
    g=Batch()
    # Round each end of the eight straight runs to the channel radius.
    points=[]
    for i,(x,z) in enumerate(DOOR):
        u,v=DOOR[(i+1)%len(DOOR)]
        b,c=DOOR[i-1]
        q=V((x,z))
        lead=V((b,c))-q
        tail=V((u,v))-q
        m=q+lead.normalized()*min(.052,.45*lead.length)
        l=min(.052,.45*tail.length)
        n=q+tail.normalized()*l
        end=V((u,v))-tail.normalized()*l
        for j in range(4):
            f=j/4
            points.append(m*(1-f)**2+q*2*f*(1-f)+n*f*f)
        div=max(1,int((end-n).length/.04))
        for j in range(div):
            points.append(n.lerp(end,j/div))
    margin=[]
    for i,q in enumerate(points):
        u,v=(points[(i+1)%len(points)]-points[i-1]).normalized()
        margin.append(V((v,-u)))
    prev=None
    for w,d,mat in ((.019,-.001,None),(.019,.0008,p.rim),(.014,.0037,p.foil),
              (.011,.0041,p.rim),(.008,.004,p.edge),(.005,.002,p.seal),
              (.003,.00165,p.black),(-.004,.00165,p.black),(-.006,.0048,p.seal),
              (-.009,.006,p.edge),(-.015,.0056,p.dural),(-.023,.003,p.foil),
              (-.024,-.001,p.rim)):
        row=g.row(patch(0,HATCH,*(q+w*n),d+.0002*sin(.74*i)) for i,(q,n)
                  in enumerate(zip(points,margin)))
        if prev:
            g.bridge(prev,row,mat)
        prev=row
    # Burnished foil on the return around the inner side of the seal. Vary
    # the width a few mm where small folds gather along the bent corners.
    prev=None
    for w,d,mat in ((-.019,-.001,None),(-.019,.0042,p.jet),
                   (-.023,.0048,p.edge),(-.027,.0036,p.flashing),
                   (-.036,.0025,p.flashing),(-.045,.0014,p.flashing),
                   (-.047,-.001,p.rim)):
        def wrap(i,q,n):
            move=.0033*w/.047*sin(i*1.4)*(.5+.5*cos(i*3.71))
            wav=.00075*sin(2*i+w*158)+.00039*cos(i*1.29)
            return patch(0,HATCH,*(q+(w+move)*n),d+wav)
        row=g.row(wrap(i,q,n) for i,(q,n) in enumerate(zip(points,margin)))
        if prev:
            g.bridge(prev,row,mat)
        prev=row
    g.put('Hatch rebate',cm)

def latches(cm,p):
    """Raised housings with the strike proud of the joint. The covers
    follow the foil, and each has a small steel hinge on the inboard side."""
    rng=Random(SEED+4)
    for o in members(cm,'Latch strike'):
        x=1 if o.location.x>0 else -1
        high=o.location.z>HATCH
        t=.072 if high else -.255
        z=HATCH+t*CS
        a=x*(.319 if high else .352)/radius(z)
        o.location=skin(a,z,.0278)
        o.rotation_euler=(-A,0,a)
        # Retain the factory strike itself as the metal shoe.
        o.data.materials[0]=p.rim
        o.scale=(1.24,1,1.23)
        cover=Batch()
        shape=rectangle(.15 if high else .165,.142,.017,3)
        cover.section(shape,[(1,-.008,None),(1,.001,p.seal),(.98,.006,p.rim),
                      (.93,.009,p.foil),(.86,.011,p.black),(.85,.015,p.bolt),
                      (.825,.019,p.edge),(.802,.022,p.edge),(.76,.0235,p.ivory),(.728,.024,p.jamb)],p.jamb)
        # Narrow exposed nickel pivot at the top.
        cover.section(rectangle(.092,.023,.006,2),[(1,.017,None),(1,.026,p.rim),
            (.86,.03,p.edge)],p.dural,lambda u,v,d:(u,-d,v+.046))
        for j in (-1,1):
            setting(cover,j*.046,-.027,.024,.0061,p,p.dull if high else p.bolt,rng.random()*pi)
        ob=cover.put('Latch housing',cm)
        ob.location=skin(a,z)
        ob.rotation_euler=(-A,0,a)
    drop([o for o in cm.children if o.name.startswith('CONE_Latch.')])

def door_handle(cm,p):
    frame=owner('Aperture')
    old=members(frame,'Door handle')[0]
    g=Batch()
    # Recess at the grip. Heel and spindle buried in the two pads.
    grip_z=-.291
    g.section(rectangle(.36,.097,.02),[(1,-.028,None),(1,.002,p.seal),
        (.968,.008,p.rim),(.932,.009,p.edge),(.90,.009,p.jet),(.82,.004,p.black)],p.jamb,
        lambda x,z,d:(x,-d,z+grip_z))
    # Rolled edge of the grip recess. A narrow foil return wraps down
    # over the channel, leaving a clean land below the round port.
    plate(g,lambda x,t,d:(x,-d,t+grip_z+.059),.325,.039,.013,
          [(1,-.023,None),(1,.001,p.rim),(.935,.003,p.jamb),(.846,.006,p.bezel)],p.bezel)
    for s in (-1,1):
        g.section(rectangle(.056,.087,.012),[(1,0,None),(1,.026,p.jet),
            (.82,.036,p.dural),(.72,.038,p.edge)],p.dural,
            lambda x,z,d:(x+s*.14,-d,z+grip_z))
        setting(g,s*.14,grip_z,.038,.012,p,p.rim,.8*s)
    # Slight arch along the yellow sleeve. Edges turned in.
    profile=rectangle(.037,.046,.011,4)
    prev=None
    for x,size,m in ((-.14,.73,None),(-.132,.83,p.dural),(-.122,1,p.edge),
                      (-.11,1,p.bolt),(-.105,.93,p.jet),(-.10,1,p.grip),
                      (-.046,1.03,p.grip),(.052,1.01,p.grip),
                      (.098,1,p.grip),(.103,.91,p.jet),(.117,1,p.dural),
                      (.136,.87,p.edge),(.14,.7,p.rim)):
        row=g.row((x,-.058-y*size+.018*(x/.14)**2,z*size+grip_z) for y,z in reversed(profile))
        if prev:
            g.bridge(prev,row,m)
        else:
            g.face(reversed(row),p.dull)
        prev=row
    g.face(prev,p.dull)
    g.put('Door handle',frame,old)


# Access panels and floodlight

def plate(g,project,width,height,r,profile,top,n=10):
    """Form a thin rounded panel against the cone. Every rim is rolled or
    turned inward. Crown triangulation follows the changing shell radius."""
    X=[-.5*width+r-r*cos(j*pi/6) for j in range(4)]
    X.extend((-.5*width+r)*(1-2*j/n) for j in range(1,n))
    X.extend(.5*width-r+r*cos(j*pi/6) for j in range(3,-1,-1))
    half=[(x,-.5*height+r-sqrt(max(0.,r*r-max(0,abs(x)+r-.5*width)**2))) for x in X]
    loop=half+[(x,-y) for x,y in reversed(half)]
    last=None
    for k,d,mat in profile:
        row=g.row(project(k*x,k*y,d) for x,y in loop)
        if last is not None:
            g.bridge(last,row,mat)
        last=row
    mid=g.row(project(k*x,0,d) for x,y in half)
    g.bridge(row[:len(X)],mid,top,False)
    g.bridge(mid,list(reversed(row[len(X):])),top,False)

def bent(r,x,t,d):
    """In a local aperture frame, locate a point at true conical height d."""
    R=r-t*SN
    b=x/R
    sag=(R+d*CS)*(1-cos(b))
    return ((R+d*CS)*sin(b),-d+sag*CS,t+sag*SN)

def access_plate(frame,p):
    a=frame.rotation_euler.z
    az=round(abs(math.degrees(a)))
    s=1 if a>0 else -1
    R=radius(frame.location.z)
    def proj(x,t,d):
        return bent(R,x,t,d)
    # Existing centers on the curved flank. Seal against the shell,
    # then the weather sheet, two recessed quarter-turns and a short hinge.
    old=members(frame,'Flush access')[0]
    g=Batch()
    w,h=(.31,.311) if az==29 else ((.319,.249) if az==49 else (.285,.332))
    plate(g,proj,w,h,.021,[(1,-.011,None),(1,.002,p.black),
        (.977,.0031,p.dural),(.962,.0034,p.rim),(.936,.002,p.seal)],p.jet)
    cap=(p.cover if az==29 else p.foil)
    plate(g,proj,w*.923,h*.919,.016,[(1,.0019,None),(1,.005,p.rim),
        (.969,.0067,p.dural),(.938,.0074,cap)],cap)
    g.put('Flush access',frame,old)
    # Flat overlapping tabs give the six covers different specular planes.
    g=Batch()
    if az==49:
        def ramp(x,t,d):
            return proj(x*s,t*s*.83+(.008+.037*(x/.12)**2),d)
        plate(g,ramp,.259,.107,.042,[(1,.006,None),(1,.009,p.cu2),
              (.95,.011,p.cu),(.89,.012,p.felt)],p.felt)
        for j in (-1,1):
            g.turn(18,[(.024,.003,None),(.024,.0104,p.jet),
                        (.021,.0127,p.cu2),(.015,.0131,p.rim)],p.jet,j*.081,.026)
    elif az==29:
        plate(g,lambda x,t,d:proj(x,t+.089,d),w*.72,.032,.006,
              [(1,.006,None),(1,.011,p.black),(.96,.015,p.bolt)],p.dural,6)
        plate(g,lambda x,t,d:proj(x,t-.087,d+.013*s*x),w*.774,.079,.004,
              [(1,.004,None),(.99,.011,p.rim)],p.blue,6)
    else:
        plate(g,lambda x,t,d:proj(x+s*.088,t,d),.062,h*.90,.006,
              [(1,.004,None),(.965,.0081,p.edge)],p.foil,4)
    for j in (-1,1):
        z=.353*h
        x=.352*w*j
        # The local tangent lies a little forward at the sides.
        d=.008-x*x*.5*CS/R
        g.turn(16,[(.015,d-.004,None),(.015,d+.0018,p.seal),
                   (.013,d+.0034,p.rim),(.0105,d+.0035,p.bolt)],p.dull,x,z)
        g.section(rectangle(.016,.004,.001,1),[(1,d+.003,None),
              (1,d+.004,p.bore)],p.jet,lambda u,v,y:(x+u,-y,z+v+.17*j*u))
    g.put('Seal tape',frame,members(frame,'Seal tape')[0])
    drop(members(frame,'Latch'))

def eva_lamp(cm,k,p):
    """Carried by the released BPC pin. Keep the factory mast axis, length
    and reflector angle. No light or emissive material."""
    lamp=owner('EVA light')
    mast=members(lamp,'Mast')[0]
    lens=members(lamp,'Reflector')[0]
    foot=members(lamp,'Shoe')[0]
    foot.rotation_euler.x=-A
    foot.location=(0,-.031*CS,.031*SN)
    foot.scale=(1.12,.94,1.04)
    foot.data.materials[0]=p.rim
    # Bolted shoe and an insulated socket under the telescoping rod.
    g=Batch()
    plate(g,lambda x,z,d:bent(radius(lamp.location.z),x,z,d),.175,.206,.034,
        [(1,-.009,None),(1,.003,p.jet),(.958,.006,p.dural),(.90,.010,p.rim)],p.foil)
    for x in (-.067,.067):
        for z in (-.076,.076):
            setting(g,x,z,.009,.0098,p,p.bolt,x+z)
    g.turn(40,[(.050,.064,None),(.050,.077,p.dural),(.044,.082,p.edge),
         (.039,.083,p.seal),(.032,.096,p.black),(.028,.136,p.rim),
         (.024,.142,p.dural),(.021,.143,p.jet),(.018,.166,p.bolt),
         (.0135,.168,p.edge),(.011,.165,p.rim)],p.jet)
    ob=g.put('Floodlight socket',lamp)
    ob.rotation_euler.x=-A
    end=V((0,-1.132,.733))
    travel=end.normalized()
    # One closed hinge with a locking pin and split retainers.
    for sign in (-1,1):
        a=travel*.091+V((sign*.021,0,0))
        b=a+V((sign*.039,0,0))
        k.rod('Lamp trunnion',a,b,.023,p.dural,lamp,n=18)
        k.rod('Lamp lock',b-V((sign*.003,0,0)),b+V((sign*.008,0,0)),.015,p.jet,lamp,n=6)
    mast.data.materials[0]=p.bolt
    for t,l,r,mat in ((.15,.022,.022,p.edge),(.236,.098,.0136,p.dull),
                      (.712,.017,.0126,p.jet),(1.274,.052,.013,p.dural)):
        k.rod('Mast ferrule',travel*t,travel*(t+l),r,mat,lamp,n=18)
    # Short flared transition to a dark, unlit lens. Match the
    # reflector's stock local +Z exactly.
    g=Batch()
    lathe(g,[(.014,-.032,None),(.021,-.028,p.jet),(.023,-.021,p.rim),
            (.030,.006,p.ivory),(.032,.01,p.dural),(.033,.014,p.black),
            (.033,.023,p.ivory),(.031,.026,p.edge),(.026,.026,p.dural),
            (.025,.023,p.jet),(.024,.018,p.edge),(.01,-.003,p.bolt)],36)
    g.face(g.row(radial(i*tau/32,.0254,.0205) for i in range(32)),p.smoke)
    rot=lens.matrix_basis.to_quaternion()
    pt=lens.location.copy()
    g.put('Reflector',lamp,lens)
    lens.location=pt
    lens.rotation_mode='QUATERNION'
    lens.rotation_quaternion=rot


# Small relief and film returns

def pad_hardware(cm,p):
    g=Batch()
    for deg,z,w,h in SHIELD_PADS:
        a=rad(deg)
        def proj(x,y,d):
            return patch(a,z,x,y,d)
        plate(g,proj,w,h,.023,[(1,-.003,None),(1,.0009,p.seal),(.975,.003,p.dural),
              (.95,.0051,p.rim),(.903,.0051,p.jet),(.878,.009,p.edge),(.84,.012,p.bolt)],p.flashing,8)
        for sign in (-1,1):
            def pad(u,v,d):
                return proj(u+sign*w*.222,v,d)
            if sign*(1 if deg>0 else -1)<0 and abs(deg)>20:
                plate(g,pad,.079,.091,.008,[(1,.01,None),(1,.016,p.rim),
                      (.85,.025,p.dural),(.79,.025,p.edge)],p.dull,4)
                plate(g,pad,.047,.051,.005,[(1,.023,None),(.92,.029,p.jet),
                      (.85,.031,p.bolt)],p.rim,3)
            else:
                g.section(disc(24),[(.042,.009,None),(.042,.014,p.cu2),
                     (.037,.0165,p.felt),(.032,.0165,p.felt),(.029,.014,p.seal),
                     (.026,.014,p.black),(.023,.018,p.rim),(.021,.020,p.bolt)],
                     p.jet,pad)
        # Asymmetry of the visible edge of the retainer.
        for j in (-1,1):
            g.section(disc(10),[(.008,.001,None),(.008,.007,p.rim),(.006,.008,p.bolt)],
                      p.dural,lambda u,v,d:proj(j*w*.389+u,v+h*.396,d))
        if deg==46:
            plate(g,lambda x,t,d:patch(a+.158,6.642,x,t,d),.065,.357,.008,
                  [(1,-.001,None),(1,.003,p.rim),(.831,.007,p.dural)],p.foil,4)
    g.put('Forward shield keepers',cm)

def splice(cm,p):
    """The narrow, lapped transverse straps at the access points. Different
    surface orientations are enough to catch or lose the actual lunar return."""
    g=Batch()
    # phi from side hatch, axial station, width, slant length, bevel lift
    def tab(a,z,w,h,m,tilt=0,skew=0):
        def under(x,t,d):
            if a in (56.46,65.87):
                x*=1+.36*(2*t/h)
            return patch(rad(a),z,x+t*skew,t,d+tilt*x)
        d=.0024+abs(tilt*w*.5)
        plate(g,under,w,h,min(w,h)*.077,[(1,-d,None),(1,.0006,p.seal),
              (.968,d,p.rim)],m,max(3,round(w/.033)))
    for a,z,w,h,tilt,skew,m in (
            (-47,5.75,.063,.501,.013,.044,p.foil),
            (-45,5.912,.117,.163,-.04,0,p.dural),
            (-45.35,5.675,.066,.156,-.021,0,p.rim),
            (-37,5.369,.034,.226,.036,0,p.bolt),
            (-26,5.292,.099,.262,-.033,.059,p.blue),
            (46,5.563,.078,.721,-.026,-.06,p.blue),
            (42.5,5.783,.042,.242,-.02,0,p.foil),
            (42.15,5.944,.071,.114,-.066,.034,p.edge),
            (39.25,5.434,.067,.227,.029,.061,p.seal),
            (28.18,5.328,.089,.211,-.034,.026,p.foil),
            (25.01,5.461,.034,.184,.045,0,p.edge),
            # Two tapered changes of sheen either side of the mast shoe.
            (56.46,5.211,.059,.246,.034,.167,p.foil),
            (65.87,5.141,.052,.267,-.058,-.093,p.blue),
            (-71.3,5.177,.117,.16,.025,0,p.dural),
            (-76.74,5.11,.061,.227,-.022,0,p.foil),
            (74.25,5.667,.066,.300,.009,.029,p.foil),
            (-81.59,6.586,.03,.149,.007,0,p.cover),
            (-19.8,6.636,.046,.259,-.022,0,p.edge),
            (16.2,6.548,.096,.343,.016,.028,p.foil),
            (37.3,6.743,.061,.186,-.043,-.012,p.dural),
            (6.4,6.24,.32,.041,.01,0,p.rim),
            (-12.3,6.243,.251,.041,-.01,0,p.dural),
            (3.85,5.327,.431,.043,.006,0,p.foil),
            (13.68,5.246,.038,.142,-.035,0,p.dural),
            (-12.47,5.102,.028,.407,.03,0,p.rim),
            (-6.44,5.129,.057,.195,.061,0,p.edge),
            (19.21,4.93,.104,.364,-.009,.015,p.foil),
            (22.83,5.12,.04,.179,.02,0,p.dural),
            # A few changes of roll buried in black off the far shoulder.
            (152,4.884,.287,.044,-.01,0,p.rim),
            (-153.3,4.976,.262,.042,.01,0,p.dural),
            (-117.8,5.352,.043,.507,.002,0,p.foil),
            (83.25,5.13,.054,.453,.019,0,p.foil),
            (-93.12,5.17,.049,.451,.019,0,p.foil)):
        tab(a,z,w,h,m,tilt,skew)
    g.put('Sheet terminations',cm)

def auxiliary(cm,p):
    """Aft service flaps and the projecting handles revealed nose-on.
    Sparse, paired marks on the more distant side of the capsule."""
    g=Batch()
    for a,z,w,h in ((.5,5.132,.174,.195),(17.7,5.205,.116,.129),(-69,5.097,.105,.128)):
        def f(x,t,d):
            return patch(rad(a),z,x,t,d)
        plate(g,f,w,h,.017,[(1,-.003,None),(1,.002,p.jet),(.92,.006,p.rim),
              (.85,.007,p.dural)],p.flashing,5)
        g.section(disc(22),[(.041,.003,None),(.041,.009,p.jet),(.035,.012,p.rim),
                  (.031,.012,p.dural),(.027,.013,p.seal),(.024,.013,p.black)],
                  p.jet,f)
        g.section(disc(6,turn=rad(a)),[(.018,.012,None),(.017,.017,p.bolt),
                  (.014,.019,p.rim)],p.dull,f)
    # Two slender keepers run back toward the heel around the lower ports.
    for j in (-1,1):
        a=rad(11.1*j)
        plate(g,lambda u,t,d:patch(a,5.029,u,t,d),.038,.603,.006,
              [(1,-.002,None),(1,.001,p.jet),(.925,.004,p.dural)],p.rim,3)
        for z in (4.809,5.222):
            plate(g,lambda u,t,d:patch(a,z,u,t,d),.084,.089,.013,
                  [(1,-.001,None),(1,.003,p.jet),(.795,.014,p.dural),
                   (.741,.019,p.edge)],p.rim,3)
            g.section(disc(12),[(.015,.016,None),(.014,.022,p.jet),
                      (.010,.024,p.dural)],p.bolt,
                      lambda u,t,d:patch(a,z,u,t,d))
    # Forward of the two side ports an exposed hinge in a brushed channel.
    for s in (-1,1):
        angle=rad(s*49.7)
        for j in (-1,1):
            def place(x,t,d):
                return patch(angle,5.822,x,t+j*.115,d)
            plate(g,place,.079,.141,.015,[(1,-.009,None),(1,.002,p.seal),
                  (.92,.006,p.foil),(.81,.015,p.edge)],p.dural,5)
            g.section(disc(12),[(.016,.014,None),(.016,.018,p.jet),
                      (.013,.02,p.bolt)],p.dull,place)
        plate(g,lambda x,t,d:patch(angle,5.822,x,t,d),.034,.158,.005,
              [(1,.012,None),(1,.025,p.jet),(.892,.034,p.dural)],p.bolt,4)
    g.put('Aft clips and catches',cm)

def hand_rim(frame,p):
    """Formed outer rails over the forward port lips. The upper edge turns
    through a quarter-round to catch the high Sun. Opposite hands."""
    g=Batch()
    side=1 if frame.location.x>0 else -1
    a=.132*side
    for t in (-.142,.116):
        g.section(rectangle(.035,.052,.005,2),
                  [(1,.001,None),(1,.018,p.jet),(.84,.028,p.dural),(.76,.034,p.bolt)],
                  p.rim,lambda x,z,d:(a+x,-d,z+t))
    prev=None
    for u,r,d in ((-.16,.006,.024),(-.15,.012,.031),(-.136,.012,.033),
                  (-.113,.011,.036),(.106,.011,.036),(.119,.014,.035),
                  (.133,.014,.035),(.142,.012,.033),(.15,.009,.025)):
        row=g.row((a+r*cos(tau*i/16),-d+r*sin(tau*i/16),u) for i in range(16))
        if prev:
            g.bridge(prev,row,p.rim if u in (-.136,.133) else p.edge)
        prev=row
    # Short folded lower ledge on the outer cone side of the rebate.
    prev=None
    ends=([],[])
    for z,d,m in ((-.178,.001,None),(-.178,.014,p.rim),(-.180,.019,p.dural),
                  (-.182,.024,p.land),(-.188,.036,p.land),(-.191,.039,p.edge),
                  (-.198,.04,p.edge),(-.208,.035,p.ivory),
                  (-.213,.028,p.rim),(-.214,.001,p.jet)):
        row=g.row((x,-d-.003*cos(27*x+side),z) for x in [.11-.01*i for i in range(23)])
        if prev:
            g.bridge(prev,row,m,False)
        ends[0].append(row[0])
        ends[1].append(row[-1])
        prev=row
    g.face(ends[0],p.rim)
    g.face(reversed(ends[1]),p.rim)
    g.put('Rendezvous frame rolled margins',frame,sharp=29)

def hatch_details(cm,p):
    # Short lengths of foil tucked around each bolt boss. The face of
    # the hatch is also silver film, with local puckering at these spots.
    g=Batch()
    for j in (-1,1):
        for high in (False,True):
            t=.072 if high else -.255
            z=HATCH+t*CS
            a=j*(.319 if high else .352)/radius(z)
            for kk in (-1,1):
                def flap(x,y,d):
                    return patch(a,z,x-j*.022,y+kk*.082,d)
                plate(g,flap,.151,.041,.004,[(1,-.005,None),
                     (1,.003,p.rim),(.875,.008,p.edge),(.80,.009,p.flashing)],p.flashing,5)
        # Three exposed hinge knuckles outboard of the hatch channel.
        for t in (-.336,-.22,.084):
            z=HATCH+t*CS
            ang=j*(.46-t*.113)/radius(z)
            def fn(x,y,d):
                return patch(ang,z,x,y,d)
            plate(g,fn,.077,.085,.01,[(1,-.005,None),(1,.002,p.rim),
                  (.96,.007,p.edge),(.77,.019,p.dural)],p.rim,4)
            g.section(disc(12),[(.018,.014,None),(.018,.022,p.jet),
                      (.013,.025,p.bolt)],p.dull,fn)
    # Foil-to-flange edge steps on jamb and sill.
    for t,w in ((.302,.545),(-.45,.434)):
        z=HATCH+t*CS
        plate(g,lambda x,y,d:patch(0,z,x,y,d),w,.036,.006,[(1,-.003,None),
              (1,.002,p.jet),(.981,.005,p.edge),(.955,.007,p.dural)],p.flashing,20)
    # Folded-over edge on each keeper. One broad strip and a folded bite
    # at the end where it crosses the shutter flange on the side door.
    for s in (-1,1):
        for t in (-.255,.072):
            z=HATCH+t*CS
            a=s*(.352 if t<0 else .319)/radius(z)
            for side in (-1,1):
                def turnin(x,y,d):
                    return patch(a,z,x+side*.076,y,d-.045*side*x)
                plate(g,turnin,.032,.124,.006,[(1,-.002,None),
                      (.94,.017,p.rim),(.875,.019,p.edge),(.81,.020,p.flashing)],
                      p.flashing,3)
    g.put('Side hatch retainer straps',cm,sharp=27)

def fold_back(cm,p):
    """A turned hem beneath each shield on the cylindrical bolt circle.
    The radii are outside the central SEAL collar even at full engagement."""
    g=Batch()
    # The shallow turned edge runs behind the strip. Compress the seat
    # of the retainer row, keeping the two outside lands a fraction proud.
    lathe(g,[(.53977,TIP-.024,None),(.53977,TIP-.02088,p.black),
             (.53997,TIP-.02055,p.jet),(.54021,TIP-.02031,p.rim),
             (.54032,TIP-.02010,p.dural),(.54028,TIP-.01987,p.jet),
             (.54,TIP-.01935,p.jet),(.54,TIP-.01442,p.jet),
             (.54014,TIP-.01397,p.rim),(.54012,TIP-.01341,p.jet),
             (.54,TIP-.0131,p.jet),(.53986,TIP-.01261,p.jet),
             (.537,TIP-.006,p.rim),(.535,TIP-.002,p.dural),
             (.5334,TIP-.0001,p.edge),(.5319,TIP+.00052,p.edge),
             (.526,TIP+.00194,p.edge),(.525,TIP+.00187,p.bolt),
             (.5238,TIP+.00133,p.rim),(.522,TIP+.00115,p.rim),
             (.5192,TIP+.00082,p.jet),(.5189,TIP-.00064,p.black)],NOSE_SEGMENTS)
    g.put('Nose return',cm,sharp=35)

def build():
    # BASE_CM is the factory pivot below base.obj(base.CSM).
    cm=owner('Kapton strips').parent
    k=base.kit('CONE')
    p=Finish(k)
    # Other stock parts once shared these materials. Only the strips and
    # their end repairs use measured UVs and hand pressure attributes.
    for o in base.collection('CONE').objects:
        if not o.name.startswith('CONE_Kapton strips') and o.type=='MESH':
            for slot in o.material_slots:
                if slot.material in (p.silver,p.lap):
                    slot.material=p.foil
    metal_film(p.silver)
    metal_film(p.lap,True)
    set_panes(p)
    make_flashing(p)
    hot_metal(p)
    holes=[]
    order={'Hatch window':0,'Side window':1,'Rendezvous glass':3}
    for frame in members(cm,'Aperture'):
        if members(frame,'Flush access'):
            access_plate(frame,p)
        if members(frame,'CM jet'):
            sleeve(frame,p,holes)
        if members(frame,'Rendezvous glass'):
            hand_rim(frame,p)
        for kind,first in order.items():
            if members(frame,kind):
                glazing(frame,kind,first+int(frame.location.x>0),p,holes)
    strips(cm,p,holes,0)
    guide=strips(cm,p,holes,1)
    aft_roll(cm,p)
    heatshield(cm,p)
    fold_back(cm,p)
    clamps(cm,p)
    support=tape_datum(cm)
    repair_ends(cm,p,support)
    bridge_laps(cm,p,support)
    nose_bedding(cm,p,support,guide)
    torque_marks(cm,p)
    hatch_details(cm,p)
    hatch_frame(cm,p)
    latches(cm,p)
    door_handle(cm,p)
    eva_lamp(cm,k,p)
    pad_hardware(cm,p)
    splice(cm,p)
    auxiliary(cm,p)
