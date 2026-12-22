"""TERN • pair of four-vessel pressure stations. Metric local frames.

Capsule coordinates are centred at the vessel axis. Local X points to bow,
local Y away from the keel, local Z runs around the keel towards the next tank.
Aft caps face S2. No render-time code. See build() for assembly order.
Vessel ids 0-3 are in SIDES order at the aft frame. Ids 4-7 repeat at the
forward frame. Each Lines object serves BOTH cells on the indicated side.
DrilledSkirt is linked to the other seven skirts. Make a single-user copy
before editing its geometry on just one vessel in a later correction.

"""
import math
import random
from math import pi, tau, cos, sin
from mathutils import Vector
import bpy
import base

SEED = 730419
R = base.TANK_R
HALF_LENGTH = 5.28
EQUATOR = HALF_LENGTH - R
STATIONS = base.TANK_X
SIDES = ('Port', 'Dorsal', 'Starboard', 'Ventral')
HOOPS = (-2.53, 2.31)
TAB_COUNT = 26
STRIPS = (-1,1)
BRIDGES = (-.155,-.073,.062,.148)
HELIUM_SIDES = (1,-1)
JACKETS = (0,3)
BUCKLES = (0,4)
REPLACEMENT = 5
RENEWED = ((0,1),(1,-1),(4,1))
HARNESSES = (0,1,3,4,5)
CAP_SWAP = (1,4)
# Valve plates have several positions on the same circular end fitting.
# The sweeps take up the difference before the two hard lines turn aft.
CLOCKING=(.176,-.144,0.,.292,-.255,.207,0.,-.106)
HEAT_TINT = (0,3,5)
SCUFFS = ((0,0),(1,1),(4,1),(5,0))
RETAPED = (0,5)
BYPASS = 1
STOWED = (0,5)
ROUTES = {0:(2.54,.042,.57,6,.245),1:(2.85,.042,.38,4,.134),
          3:(3.39,-.24,.44,3,.184),4:(3.42,.28,.61,5,.272),
          5:(1.92,.106,.35,5,.175)}
# Clock the replaceable service equipment separately from the saddles.
# Preserve all eight capsule centres, end bosses and feed offsets.
HEATER_ANGLES=(.167,-1.742,2.916,1.935,-.279,-1.58,2.846,1.837)
JAW_ANGLES=(.808,-.937,4.036,1.377,.298,-1.078,3.966,1.54)
# Heater service condition in vessel order. Repairs take their own amber overlay.
TAPE_WIDTH=(.436,.405,.389,.336,.379,.546,.391,.314)
TAPE_GAP=(.282,.32,.282,.29,.365,.279,.297,.32)
FADED=(1,3,4,7)
JOINT=(.303,-.507,.28,-.172,.439,-.411,.187,.05)
SEAM_ANGLE=(.446,-1.302,None,1.682,.046,-1.341,None,1.991)
TAG_LOCATIONS=((1.416,-.039),(-.862,-1.484),(1.19,2.64),(-.812,1.61),
               (.968,-.024),(.942,-1.882),(-.88,2.562),(1.02,1.01))
X,Y,Z = Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))
V = Vector

def radial(a):
    return V((0,cos(a),sin(a)))

def ringpt(x,r,a):
    return X*x + radial(a)*r

def material(name, c, metal, rough):
    m=bpy.data.materials.new('TANKS_'+name)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value=(*c,1)
    b.inputs['Metallic'].default_value=metal
    b.inputs['Roughness'].default_value=rough
    m.diffuse_color=(*c,1)
    return m

def finish_metal(m,key,barrel=False,foil=False):
    """Lathe lines modulate roughness, never the reflected image itself.
    Keep the large smooth caps open to glossy rays from the world.
    """
    tree=m.node_tree
    nodes,links=tree.nodes,tree.links
    bs=nodes.get('Principled BSDF')
    bs.location=(380,200)
    nodes.get('Material Output').location=(735,200)
    def node(kind,pos,label):
        b=nodes.new('ShaderNode'+kind)
        b.location=pos
        b.label=label
        return b
    def madd(output,scale,shift,pos,label):
        n=node('Math',pos,label)
        n.operation='MULTIPLY_ADD'
        n.inputs[1].default_value=scale
        n.inputs[2].default_value=shift
        links.new(output,n.inputs[0])
        return n.outputs[0]
    coords=node('TexCoord',(-1310,280),'Metres')
    vec=node('VectorMath',(-1110,90),'Brush direction')
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(11.7,.66,.66) if not foil else (8,6,6)
    # The burnishing passes on a row of identical forgings never start at
    # exactly the same place. Offset in object metres before sampling both.
    offset=node('VectorMath',(-1270,696),'Finish lot')
    offset.operation='ADD'
    info=node('ObjectInfo',(-1538,546),'Stock')
    links.new(coords.outputs['Object'],offset.inputs[0])
    links.new(info.outputs['Random'],offset.inputs[1])
    links.new(offset.outputs[0],vec.inputs[0])
    marks=node('TexNoise',(-902,70),'Finishing passes')
    marks.inputs['Scale'].default_value=1.0
    marks.inputs['Detail'].default_value=2.1
    marks.inputs['Roughness'].default_value=.55
    links.new(vec.outputs[0],marks.inputs['Vector'])
    patina=node('TexNoise',(-905,431),'Oxide mottling')
    patina.inputs['Scale'].default_value=.947
    patina.inputs['Detail'].default_value=3.1
    links.new(offset.outputs[0],patina.inputs['Vector'])
    balance=node('MixRGB',(-666,282),'Broken polish')
    balance.inputs[0].default_value=.52
    links.new(marks.outputs[0],balance.inputs[1])
    links.new(patina.outputs[0],balance.inputs[2])
    color=tuple(bs.inputs['Base Color'].default_value)[:3]
    dye=node('MixRGB',(-125,461),'Worked titanium' if not foil else 'Metallised film')
    dye.inputs[1].default_value=(*(c*.39 for c in color),1)
    dye.inputs[2].default_value=(*(min(1.13,c*1.61) for c in color),1)
    links.new(balance.outputs[0],dye.inputs[0])
    links.new(dye.outputs[0],bs.inputs['Base Color'])
    # Mean polish comes from the work order. Oxide darkens the very
    # short transition between the barrel and each retaining band.
    mean=bs.inputs['Roughness'].default_value
    spread=.34 if foil else .579 if barrel else min(.363,mean*1.41)
    rough=madd(balance.outputs[0],spread,mean-spread*.5,(-351,167),'Roughness distribution')
    if barrel:
        split=node('SeparateXYZ',(-1120,-304),'Vessel axis')
        links.new(coords.outputs['Object'],split.inputs[0])
        u=madd(split.outputs[0],1,-sum(HOOPS)*.5,(-933,-304),'Centred on straps')
        abs_u=node('Math',(-758,-304),'Axial distance')
        abs_u.operation='ABSOLUTE'
        links.new(u,abs_u.inputs[0])
        mask=node('MapRange',(-575,-285),'Contact discolouration')
        mask.interpolation_type='SMOOTHERSTEP'
        mask.inputs[1].default_value=(HOOPS[1]-HOOPS[0])*.5-.556
        mask.inputs[2].default_value=(HOOPS[1]-HOOPS[0])*.5-.117
        drag=node('Math',(-739,-518),'Contact wear')
        drag.operation='MULTIPLY_ADD'
        drag.inputs[1].default_value=.54
        links.new(patina.outputs[0],drag.inputs[0])
        links.new(abs_u.outputs[0],drag.inputs[2])
        edge_x=madd(drag.outputs[0],1,-.27,(-572,-536),'Strap relief')
        links.new(edge_x,mask.inputs[0])
        edge=node('MixRGB',(127,434),'Pressure stripe')
        edge.blend_type='MULTIPLY'
        edge.inputs[2].default_value=(.399,.318,.263,1)
        links.new(mask.outputs[0],edge.inputs[0])
        links.new(dye.outputs[0],edge.inputs[1])
        links.new(edge.outputs[0],bs.inputs['Base Color'])
        cold=node('Math',(-159,-48),'Tarnish')
        cold.operation='MULTIPLY_ADD'
        cold.inputs[1].default_value=.095
        links.new(mask.outputs[0],cold.inputs[0])
        links.new(rough,cold.inputs[2])
        rough=cold.outputs[0]
    elif not foil:
        # A narrow overlap between polishing passes. The broad part of
        # the spun head keeps tool haze. At the lap the surface has seen
        # two passes, giving a sharper return of the same travelling sky.
        xyz=node('SeparateXYZ',(-1186,-323),'Head axis')
        links.new(coords.outputs['Object'],xyz.inputs[0])
        dist=node('Math',(-982,-286),'End from centre')
        dist.operation='ABSOLUTE'
        links.new(xyz.outputs[0],dist.inputs[0])
        lap_offset={'Ti':1.074,'Recast':1.065,'Swaged':1.149,
                    'Lapped':.954,'Rolled':.916}[key]
        arc=madd(dist.outputs[0],1.,-EQUATOR-lap_offset,(-810,-304),'End roll')
        fade=node('MapRange',(-415,-254),'Polishing overlap')
        fade.interpolation_type='SMOOTHERSTEP'
        fade.inputs[1].default_value=-.106
        fade.inputs[2].default_value=.114
        links.new(arc,fade.inputs[0])
        finish=node('Math',(-194,-58),'Change of gloss')
        finish.operation='MULTIPLY_ADD'
        links.new(fade.outputs[0],finish.inputs[0])
        finish.inputs[1].default_value=-.111 if key!='Lapped' else .104
        links.new(rough,finish.inputs[2])
        rough=finish.outputs[0]
        # Surface changes from bright near the foot of the neck to
        # translucent oxide at the skirt. No emission or painted glints.
        haze=node('Math',(-989,817),'Scatter from oxide')
        haze.operation='MULTIPLY_ADD'
        links.new(patina.outputs[0],haze.inputs[0])
        haze.inputs[1].default_value=.407
        links.new(dist.outputs[0],haze.inputs[2])
        bloom=node('MapRange',(-732,783),'Skirt and swage marks')
        bloom.interpolation_type='SMOOTHERSTEP'
        bloom.inputs[1].default_value=EQUATOR+.27
        bloom.inputs[2].default_value=EQUATOR+1.57
        metal=bs.inputs['Metallic'].default_value
        bloom.inputs[3].default_value=metal-.059
        bloom.inputs[4].default_value=min(.993,metal+.012)
        links.new(haze.outputs[0],bloom.inputs[0])
        links.new(bloom.outputs[0],bs.inputs['Metallic'])
    links.new(rough,bs.inputs['Roughness'])
    if not foil:
        tangent=node('Tangent',(-32,-291),'Concentric grain')
        tangent.direction_type='RADIAL'
        tangent.axis='X'
        links.new(tangent.outputs[0],bs.inputs['Tangent'])
        # Drawing and polishing direction matters at this distance. Two
        # suppliers spun their endcaps, the others sanded pole to rim.
        bs.inputs['Anisotropic'].default_value=.739 if barrel else .987
        if key=='Ti':
            bs.inputs['Anisotropic Rotation'].default_value=.25
        elif key=='Rolled':
            bs.inputs['Anisotropic Rotation'].default_value=.073
        elif key=='Swaged':
            bs.inputs['Anisotropic'].default_value=.705
    else:
        bump=node('Bump',(-64,-83),'Crushed film')
        bump.inputs['Distance'].default_value=.042
        bump.inputs['Strength'].default_value=.31
        links.new(marks.outputs[0],bump.inputs['Height'])
        links.new(bump.outputs[0],bs.inputs['Normal'])

def hardware_finish(m):
    """Variation between finish lots on each connected piece."""
    tree=m.node_tree
    bs=tree.nodes.get('Principled BSDF')
    info=tree.nodes.new('ShaderNodeNewGeometry')
    info.location=(-885,182)
    r=info.outputs['Random Per Island']
    wear=tree.nodes.new('ShaderNodeMath')
    wear.operation='MULTIPLY_ADD'
    wear.location=(-495,-71)
    wear.inputs[1].default_value=.15
    wear.inputs[2].default_value=bs.inputs['Roughness'].default_value-.075
    tree.links.new(r,wear.inputs[0])
    tree.links.new(wear.outputs[0],bs.inputs['Roughness'])
    tone=tree.nodes.new('ShaderNodeMixRGB')
    tone.location=(-496,284)
    color=tuple(bs.inputs['Base Color'].default_value)[:3]
    tone.inputs[1].default_value=(*(x*(.67 if m.name=='TANKS_Mount' else .847) for x in color),1)
    tone.inputs[2].default_value=(*(x*1.133 for x in color),1)
    tree.links.new(r,tone.inputs[0])
    tree.links.new(tone.outputs[0],bs.inputs['Base Color'])

def palette():
    mats={key:material(key,*params) for key,params in {
        'Ti':((.748,.774,.807),.972,.204),
        'Rolled':((.575,.621,.67),.944,.326),
        'Lapped':((.739,.769,.785),.971,.087),
        'Swaged':((.653,.667,.692),.953,.226),
        'Brushed_Cool':((.451,.499,.551),.867,.256),
        'Brushed':((.507,.515,.509),.837,.273),
        'Brushed_Recast':((.217,.275,.351),.876,.372),
        'Recast':((.578,.651,.705),.976,.231),
        'Oxide':((.235,.222,.258),.671,.334),
        'BiMetal':((.275,.183,.155),.72,.37),
        'Filament':((.121,.128,.146),.407,.386),
        'Overwrap':((.059,.074,.085),.524,.312),
        'Clamp':((.153,.166,.193),.71,.337),
        'Satin':((.487,.499,.527),.55,.239),
        'Scuff':((.48,.428,.398),.76,.42),
        'Mount':((.357,.361,.357),.683,.282),
        'Seal':((.032,.037,.044),.15,.52),
        'Carbide':((.092,.104,.112),.58,.395),
        'Frame':((.388,.39,.39),.41,.415),
        'Enamel':((.72,.69,.63),.18,.34),
        'Amber':((.287,.123,.044),.70,.321),
        'Faded':((.214,.149,.096),.736,.431),
        'Rework':((.568,.228,.038),.531,.293),
        'Loom':((.081,.07,.06),.25,.495),
        'Wire':((.514,.371,.186),.36,.336),
        'Fuel':((.44,.099,.04),.36,.34),
        'Ox':((.09,.229,.275),.38,.375),
        'MLI':((.474,.459,.512),.85,.149),
        'Braid':((.35,.31,.282),.64,.385)
    }.items()}
    for key in ('Clamp','Frame','Satin','Amber','Faded','Carbide','Braid','Filament','Overwrap','Mount','Oxide','BiMetal','Scuff'):
        hardware_finish(mats[key])
    for key in ('Ti','Swaged','Lapped','Recast','Rolled','Brushed','Brushed_Recast','Brushed_Cool','MLI'):
        finish_metal(mats[key],key,key.startswith('Brushed'),key=='MLI')
    return mats

class Mesh:
    """Collect related, static fittings. No modifiers or operators."""
    def __init__(self):
        self.vertices=[]
        self.faces=[]
        self.index=[]
        self.smooth=[]
        self.slots={}

    def verts(self,values):
        k=len(self.vertices)
        self.vertices.extend(values)
        return list(range(k,len(self.vertices)))

    def face(self,f,m,smooth=False):
        self.faces.append(f)
        self.index.append(self.slots.setdefault(m,len(self.slots)))
        self.smooth.append(smooth)

    def bridge(self,a,b,m,smooth=False,close=True):
        for j in range(len(a) if close else len(a)-1):
            k=(j+1)%len(a)
            self.face((a[j],a[k],b[k],b[j]),m,smooth)

    def shell(self,profile,mat,n=64,smooth=True,caps=False,offset=(0,0,0)):
        # X/radius pairs ordered from stern to bow on the outside.
        rings=[]
        center=V(offset)
        rays=[radial(tau*i/n) for i in range(n)]
        for x,r in profile:
            rings.append(self.verts([center+X*x+u*r for u in rays]))
        for i,(a,b) in enumerate(zip(rings,rings[1:])):
            self.bridge(a,b,mat if isinstance(mat,str) else mat[i],
                        smooth if isinstance(smooth,bool) else smooth[i])
        if caps:
            self.face(rings[0][::-1],mat if isinstance(mat,str) else mat[0])
            self.face(rings[-1],mat if isinstance(mat,str) else mat[-1])

    def rod(self,p,q,r,m,n=8,taper=None,smooth=True):
        p,q=V(p),V(q)
        axis=(q-p).normalized()
        u=axis.cross(Z if abs(axis.z)<.91 else Y).normalized()
        v=axis.cross(u)
        circle=[u*cos(tau*i/n)+v*sin(tau*i/n) for i in range(n)]
        a=self.verts([p+t*r for t in circle])
        b=self.verts([q+t*(r if taper is None else taper) for t in circle])
        self.bridge(a,b,m,smooth)
        self.face(a[::-1],m)
        self.face(b,m)

    def tube(self,points,r,m,n=7):
        pts=[V(v) for v in points]
        last=None
        for i,p in enumerate(pts):
            d=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
            if not i: u=d.cross(Y if abs(d.y)<.9 else Z).normalized()
            v=d.cross(u).normalized()
            u=v.cross(d)
            row=self.verts([p+(u*cos(tau*j/n)+v*sin(tau*j/n))*r for j in range(n)])
            if last is not None: self.bridge(last,row,m,True)
            else: self.face(row[::-1],m)
            last=row
        self.face(last,m)

    def box(self,p,sz,m,a=0,bevel=0):
        x,y,z=(s*.5 for s in sz)
        u,v=radial(a),radial(a+pi/2)
        b=min(x*.9,y*.9,z*.9,bevel)
        pts=[(-x,-z),(-x,z),(x,z),(x,-z)] if not b else [
            (-x+b,-z),(-x,-z+b),(-x,z-b),(-x+b,z),
            (x-b,z),(x,z-b),(x,-z+b),(x-b,-z)]
        front=None
        for side in (-y,y):
            row=self.verts([V(p)+X*h+u*side+v*w for h,w in pts])
            if front is None:
                self.face(row[::-1],m)
                front=row
            else:
                self.bridge(front,row,m)
                self.face(row,m)

    def patch(self,x,r,a,length,width,thickness,m,sections=4,skew=0,lip=0):
        """Tape or stamped trim seated to a cylindrical carrier.
        'r' is the underside. Skew is a small developed-plane angle.
        """
        rings=[]
        for i in range(sections+1):
            t=i/sections-.5
            row=[]
            for dx,dr in ((-length*.5,0),(length*.5,0),(length*.5,thickness),(-length*.5,thickness)):
                row.append(ringpt(x+dx+skew*t*width,r+dr+lip*(2*t)**6,a+(t*width-skew*dx)/r))
            k=self.verts(row)
            if i:
                self.bridge(rings[-1],k,m)
            rings.append(k)
        self.face(rings[0][::-1],m)
        self.face(rings[-1],m)

    def line(self,pts,r,m,radius=.18,n=8):
        """Sweep tubing through softly bent guides."""
        pts=list(map(V,pts))
        out=[pts[0]]
        for a,b,c in zip(pts,pts[1:],pts[2:]):
            cut=min(radius,(b-a).length*.48,(c-b).length*.48)
            p=b+(a-b).normalized()*cut
            q=b+(c-b).normalized()*cut
            for f in (0,.25,.5,.75,1):
                out.append((1-f)**2*p+2*f*(1-f)*b+f*f*q)
        self.tube(out+[pts[-1]],r,m,n)

    def patch_relative(self,origin,*args):
        start=len(self.vertices)
        self.patch(*args)
        for i in range(start,len(self.vertices)):
            self.vertices[i]+=origin

    def pipe_union(self,p,axis,r,m='Satin'):
        """Flat hex shoulders and visible compression gasket."""
        u=V(axis).normalized()*r
        p=V(p)
        self.rod(p-1.32*u,p-.14*u,r*1.46,m,6,smooth=False)
        self.rod(p-.16*u,p+.24*u,r*1.16,'Seal',8)
        self.rod(p+.22*u,p+1.33*u,r*1.38,'Satin',6,smooth=False)

    def finish(self,name,location,spin=0):
        name='TANKS_'+name
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.vertices,[],self.faces)
        for m in self.slots: me.materials.append(MATS[m])
        me.polygons.foreach_set('material_index',self.index)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=bpy.data.objects.new(name,me)
        COLLECTION.objects.link(ob)
        ob.location=location
        ob.rotation_euler.x=spin
        return ob

class Vessel:
    def __init__(self,station,side):
        self.sid=station
        self.side=side
        self.clock=.038*side-.028*station
        self.id=4*station+side
        self.spin=side*pi/2
        self.centre=V((STATIONS[station],base.Y0,0))+radial(self.spin)*base.TANK_OFF
        self.family='Fuel' if side%2==0 else 'Ox'
        self.name=('Aft','Fore')[station]+'_'+SIDES[side]+'_'+self.family+'_'
        self.wall=(base.SPINE_W*.5 if side%2==0 else base.TOP)-base.TANK_OFF
        self.rng=random.Random(SEED+231*self.id)
        self.heater=HEATER_ANGLES[self.id]+self.rng.uniform(-.024,.024)
        self.hinge=JAW_ANGLES[self.id]+self.heater-HEATER_ANGLES[self.id]
        self.feed=(-1.17,-.46,-.92,-.583)[side]

    def put(self,mesh,label):
        return mesh.finish(self.name+label,self.centre,self.spin)

def capsule(m,v):
    n=76 if v.side in (0,1) else 56
    k=19 if v.side in (0,1) else 14
    prof=[(-EQUATOR-R*sin(i*pi/(2*k)),R*cos(i*pi/(2*k))) for i in range(k-1,-1,-1)]
    prof.insert(0,(-HALF_LENGTH,.035))
    prof=prof+[(-EQUATOR+.08,R),(EQUATOR-.08,R)]+[(-x,r) for x,r in prof[::-1]]
    head=('Ti','Lapped','Swaged','Rolled','Swaged','Recast','Ti','Ti')[v.id]
    body='Brushed_Cool' if v.id in (1,2,4,7) else 'Brushed'
    if v.id==REPLACEMENT: head,body='Recast','Brushed_Recast'
    # The short middle course was welded before the heads went on. The
    # bridge in each flexible heater straddles it. Form the actual bead in
    # the wall so it can't float above the slightly faceted silhouette.
    if v.side==2:
        m.shell(prof,[head]*k+[body]*3+[head]*k,n,True,True)
    else:
        c=JOINT[v.id]
        seam=[(c+x,R+h) for x,h in ((-.091,0),(-.033,-.002),(-.016,.004),
                                    (.017,.005),(.032,-.001),(.087,0))]
        trail='Oxide' if v.id in HEAT_TINT else 'Mount'
        prof[k+2:k+2]=seam
        weld=[body,body,trail,'Clamp','Scuff','Clamp',trail,body,body]
        m.shell(prof,[head]*k+weld+[head]*k,n,True,True)
        # Butt seams are staggered between the two rolled sections.
        a=SEAM_ANGLE[v.id]
        for left,right,t in ((HOOPS[0],c-.077,a),(c+.075,HOOPS[1],a+.219)):
            length=right-left
            m.patch((left+right)*.5,R-.003,t,length,.107,.005,'Oxide',2)
            m.patch((left+right)*.5,R+.001,t,length,.036,.005,'Scuff',1)
        if v.id in HEAT_TINT:
            heat_affected_boss(m,v)
    x=EQUATOR
    # Circumferential seam. A raised silver bead with traces of a straw
    # and violet heat affected zone on three of the forgings.
    if v.id in HEAT_TINT:
        m.shell([(x-.124,R-.006),(x-.109,R+.006),(x-.067,R+.008),
                 (x-.027,R+.013),(x-.014,R+.022),(x+.014,R+.022),
                 (x+.023,R+.014),(x+.069,R+.01),(x+.104,R+.004),(x+.128,R-.009)],
                ['Oxide','Oxide','BiMetal','Scuff','Satin','Scuff','BiMetal','Oxide','Oxide'],n)
    else:
        m.shell([(x-.043,R-.006),(x-.029,R+.011),(x-.012,R+.017),
                 (x+.016,R+.017),(x+.029,R+.011),(x+.044,R-.007)],'Satin',n)

def heat_affected_boss(m,v):
    """Straw to violet run-out from the electron beam weld on the inlet.
    The collar overlaps the foot of the fitting and rolls into the head.
    """
    rng=random.Random(2402+v.id)
    rings=[]
    widen={0:1.18,3:.96,5:1.39}[v.id]
    for d,h in ((.462,.013),(.50,.038),(.531,.029),(.553,.014),
                (.604,.011),(.662,.010),(.753,.009),(.781,-.011)):
        points=[]
        for j in range(36):
            a=j*tau/36
            r=d if d<.56 else .553+(d-.553)*widen*(1+.137*sin(5*a+v.id)+rng.uniform(-.085,.094))
            x=-EQUATOR-math.sqrt(R*R-r*r)-h
            points.append(ringpt(x,r,a))
        rings.append(m.verts(points))
    for p,q,mat in zip(rings,rings[1:],('Clamp','Scuff','Mount','Carbide','BiMetal','Oxide','Clamp')):
        m.bridge(p,q,mat,True)

def fasteners(m,v,x,j):
    """Exposed ends of the tie screws around the outer strap half."""
    if v.side==2:
        return
    angle=(.36,-1.24,0,2.02)[v.side]
    phase=v.clock+.076*j
    for i in range(-2,3):
        a=angle+phase+i*tau/13
        if min(abs(a-(v.hinge+j*.155)),abs(a-v.feed),abs(a-v.heater))<.142:
            continue
        u=radial(a)
        p=ringpt(x,R+.088,a)
        m.rod(p-u*.005,p+u*.026,.091,'Seal',8)
        m.rod(p+u*.022,p+u*.073,.063,'Satin' if (i+v.id)%4 else 'Mount',6,smooth=False)

def hoops(m,v):
    for j,x in enumerate(HOOPS):
        m.shell([(x-.156,R-.008),(x-.15,R+.043),(x-.129,R+.055),
                 (x-.105,R+.091),(x+.105,R+.091),(x+.129,R+.055),
                 (x+.15,R+.043),(x+.156,R-.008)],
                ['Seal','Seal','Satin','Satin' if v.id==REPLACEMENT and j else 'Clamp','Satin','Seal','Seal'],64,
                [False,False,False,True,False,False,False])
        fasteners(m,v,x,j)
        a=v.hinge+.155*j
        u,w=radial(a),radial(a+pi/2)
        p=ringpt(x,R+.104,a)
        # Strap clevis, hinge ears, bearing and lock nut.
        m.box(p,(.351,.09,.447),'Carbide',a,.036)
        for s in (-1,1):
            m.box(p+s*X*.125+u*.031,(.086,.14,.244),'Satin',a,.021)
            m.box(p+w*s*.246,(.176,.069,.19),'Clamp',a,.028)
        m.rod(p-.217*X+.056*u,p+.217*X+.056*u,.069,'Frame',10)
        m.rod(p-.14*X+.056*u,p+.14*X+.056*u,.093,'Clamp',12)
        m.rod(p-.254*X+.056*u,p-.202*X+.056*u,.09,'Satin',6,smooth=False)
        # Chafed platings on the hardest-used tie downs, near the jaws.
        if (v.id,j) in SCUFFS:
            # A wrench has taken plating off the same side of these four
            # jaws. Concentrate scars there and leave the remaining arc clean.
            scar=a-.29
            m.patch(x,R+.083,scar,.176,.768,.011,'Seal',6,.018)
            for n in range(7):
                ofs=v.rng.uniform(-.057,.057)
                m.patch(x+ofs,R+.091+n*.0003,scar+v.rng.uniform(-.109,.112),
                        v.rng.uniform(.029,.087),v.rng.uniform(.16,.47),v.rng.uniform(.006,.009),
                        v.rng.choice(('Scuff','Mount','Satin','Carbide')),3,v.rng.uniform(-.18,.18))
            for d,h,wide in ((-.29,-.14,.025),(-.22,-.195,.065),(.31,.078,.054)):
                m.patch(x+d,R-.003,scar+h,.319,wide,.009,'Mount',2,v.rng.uniform(-.28,.23))
        for b in (-.44,1.171 if v.side==1 else .79):
            m.patch(x,R+.087,a+b,.182,.177,.017,'Clamp',2)
            m.rod(ringpt(x,R+.098,a+b),ringpt(x,R+.142,a+b),.055,'Satin',6,smooth=False)

def tab_collar(m):
    """One linked, drilled mounting skirt. Flat tabs stand off the dome.
    The acute gap behind the tips gives the slivered shadow in H03.
    """
    start=-EQUATOR
    m.shell([(start-.075,R-.015),(start-.074,R+.069),(start-.054,R+.089),
             (start+.126,R+.089),(start+.154,R+.056),(start+.161,R-.003)],
            ['Clamp','Satin','Clamp','Satin','Clamp'],3*TAB_COUNT,
            [False,False,True,False,False])
    # Ring of eight-sided bores. Clockwise in local X/tangential plane.
    shape=[(.016,-.246),(-.08,-.246),(-.423,-.058),(-.435,-.038),
           (-.435,.038),(-.423,.058),(-.08,.246),(.016,.246)]
    bore=[(-.339+.032*cos((-.5-j)*tau/8),.032*sin((-.5-j)*tau/8)) for j in range(8)]
    for i in range(TAB_COUNT):
        a=(i+.5)*tau/TAB_COUNT
        u,w=radial(a),radial(a+pi/2)
        c=X*(start-.047)+u*(R+.061)
        def layer(shape,h,shrink=1):
            return m.verts([c+X*((x+.339)*shrink-.339)+w*z*shrink+u*h for x,z in shape])
        underside=layer(shape,-.023)
        shoulder=layer(shape,.017)
        top=layer(shape,.025,.968)
        hole=layer(bore,.025)
        inner=layer(bore,-.023)
        m.bridge(underside,shoulder,'Clamp')
        m.bridge(shoulder,top,'Scuff')
        m.bridge(top,hole,'Mount')
        m.bridge(hole,inner,'Carbide')
        m.bridge(inner,underside,'Clamp')

def split_cradle(m,v):
    for s in (-1,1):
        # Paired feet on each transverse frame. No part of these enters the keel.
        h=v.wall
        m.box((0,h+.056,s*1.63),(.54,.112,.915),'Carbide',bevel=.046)
        m.box((0,h+.176,s*1.63),(.416,.156,.768),'Satin',bevel=.07)
        for x in HOOPS:
            t=ringpt(x,R+.168,pi-s*.80)
            m.box(t,(.45,.189,.56),'Frame',pi-s*.80,.056)
            m.rod((0,h+.16,s*1.59),t,.153,'Frame',8,smooth=False)
            m.rod((0,h+.19,s*1.94),t+Z*(s*.19),.065,'Carbide')
            m.rod(t-X*.26,t+X*.26,.127,'Clamp',10)
            # Forked saddles distribute the load over the cradle band.
            idx=pi-s*.8
            u,w=radial(idx),radial(idx+pi/2)
            for d in (-1,1):
                m.patch(x,R+.087,idx+d*.138,.23,.241,.038,'Clamp',3)
                m.rod(t+w*d*.21+u*.004,t+u*.041+w*d*.396,.062,'Satin',8)
                m.rod(t+w*d*.37-u*.034,t+w*d*.37+u*.099,.053,'Frame',6,smooth=False)
            for d in (-1,1):
                m.rod(t+X*(d*.211),t+X*(d*.267),.143,'Carbide',10)
                m.rod(t+X*(d*.26),t+X*(d*.295),.097,'Frame',6,smooth=False)
            heel=V((0,h+.16,s*1.59))
            m.rod(heel.lerp(t,.083),heel.lerp(t,.25),.166,'Clamp',8,smooth=False)
            m.rod(heel.lerp(t,.21),heel.lerp(t,.24),.174,'Frame',8,smooth=False)
        m.rod((HOOPS[0],-1.74,s*1.83),(HOOPS[1],-1.74,s*1.83),.087,'Satin')

def skirt_stays(m,v):
    """Use the two lower holes nearest the root of each fork. The other
    tabs remain free and give a broken line of light around each head.
    """
    step=tau/TAB_COUNT
    for s in (-1,1):
        root=pi-s*.8
        # Match the actual clocking of the shared, rotated mesh.
        a=v.clock+(round((root-v.clock)/step-.5)+.5)*step
        u=radial(a)
        eye=ringpt(-EQUATOR-.386,R+.061,a)
        m.rod(eye-u*.051,eye+u*.182,.03,'Satin',10)
        m.rod(eye+u*.135,eye+u*.209,.061,'Clamp',6,smooth=False)
        m.rod(eye+u*.089,eye+u*.128,.085,'Frame',12)
        # Flat strap doglegs out over the raised bead to the cradle lug.
        yoke=ringpt(HOOPS[0],R+.168,root)
        m.rod(eye+u*.089,yoke,.065,'Clamp',8,smooth=False)
        m.rod(eye+u*.095,eye+u*.149,.109,'Satin',12)
        midpoint=eye.lerp(yoke,.62)+u*.051
        m.rod(midpoint-X*.111,midpoint+X*.088,.091,'Frame',8,smooth=False)

def tab_keepers(m,v):
    """Local doublers on pairs of mounting tabs. The bolts use the actual
    tip holes. With the rest of the skirt left open these can be removed."""
    locations={0:(-.24,.97),1:(-1.21,),3:(1.94,),4:(.24,),5:(-1.69,)}
    pitch=tau/TAB_COUNT
    x=-EQUATOR-.386
    for target in locations.get(v.id,()):
        a=v.clock+round((target-v.clock)/pitch)*pitch
        m.patch(x,R+.085,a,.157,.792,.049,'Clamp',6)
        m.patch(x,R+.132,a,.092,.716,.017,'Mount' if v.sid else 'Braid',5)
        for sign in (-1,1):
            b=a+sign*pitch*.5
            u=radial(b)
            center=ringpt(x,R+.086,b)
            m.rod(center-.067*u,center+.117*u,.029,'Satin',7)
            m.rod(center+.061*u,center+.084*u,.078,'Carbide',8)
            m.rod(center+.082*u,center+.12*u,.055,'Satin',6,smooth=False)
            # Shear strap seated on the root collar.
            m.patch(x+.194,R+.085,b,.418,.105,.026,'Mount',2)
        m.patch(x+.424,R+.083,a,.113,.834,.031,'Clamp',7)

def repair_plate(m,v):
    """Replacement vessel keeps its new handling hardware. Its inspection
    cover follows the curve and clears the large polished surface."""
    if v.id!=REPLACEMENT: return
    a=-.787
    p=ringpt(1.325,R+.091,a)
    m.patch(1.325,R-.002,a,1.123,.622,.027,'Seal',6)
    m.patch(1.325,R+.021,a,1.091,.584,.064,'Clamp',6)
    m.patch(1.325,R+.083,a,1.025,.51,.012,'Frame',6)
    for dx in (-.449,.449):
        for b in (-.075,.075):
            m.rod(ringpt(1.325+dx,R+.091,a+b),ringpt(1.325+dx,R+.12,a+b),
                  .03,'Carbide',6,smooth=False)
    # Signed-off replacement. The lacquered tag lies on the plate,
    # with a wax pencil tick and one short witness mark on the fastener.
    m.patch(1.415,R+.093,a,.626,.303,.011,'Scuff',5,.097)
    for j,length in enumerate((.205,.322,.254)):
        m.patch(1.635-length*.5,R+.102,a+.029-.027*j,length,.031,.007,'Clamp',1,.083)
    tick=[(1.295,-.027),(1.217,-.037),(1.128,.039),(1.151,.021)]
    m.tube([ringpt(x,R+.11,a+b) for x,b in tick],.019,'Seal',6)
    m.patch(1.744,R+.093,a-.071,.168,.057,.011,'Ox',2,-.243)
    m.patch(.997,R+.094,a,.133,.298,.007,'Ox',4)
    m.line([p-.497*X,p-.636*X+.072*radial(a),
            ringpt(.433,R+.128,a-.061),ringpt(.325,R+.121,a-.265),
            ringpt(.298,R+.09,a-.48)],.026,'Loom',.119,6)
    m.patch(.298,R-.002,a-.48,.148,.177,.104,'Carbide',2)
    m.patch(.298,R+.087,a-.48,.094,.185,.031,'Satin',2)

def heater_tape(m,v):
    """Etched heater panels, taped foil terminals, wire expansion loops."""
    a=v.heater
    width=TAPE_WIDTH[v.id]
    tape='Faded' if v.id in FADED else 'Amber'
    offset=JOINT[v.id]
    for s in STRIPS:
        gap=TAPE_GAP[v.id]
        length=1.982-gap-s*offset
        x=offset+s*(gap+length*.5)
        m.patch(x,R-.003,a,length+.042,width+.02,.009,'BiMetal',5)
        m.patch(x,R+.005,a,length,width,.006,tape,5,lip=.002)
        # Twin heater lanes and side conductors on the polyimide.
        for t in (-.332,0,.332):
            m.patch(x,R+.01,a+width*t/R,length-.043,.015,.0035,
                    'Wire' if t else 'Seal',1)
        for dz in (-.137,.137):
            m.patch(offset+s*(gap+.022),R+.011,a+dz/R,.109,.112,.009,'Braid',2)
        if (v.id,s) in RENEWED:
            ln=(.518,.440,.674)[RENEWED.index((v.id,s))]
            m.patch(offset+s*(gap+.046+ln*.5),R+.011,a+v.rng.uniform(-.013,.011),
                    ln,width+.06,.012,'Rework',5,v.rng.uniform(-.124,.128),.006)
    # Older split foil returns. Small, offset sections and dull margins
    # distinguish separate repairs on the two dual-circuit heaters.
    if v.id in (0,5):
        a2=a+(.164 if not v.sid else .177)
        for side in STRIPS:
            gap=TAPE_GAP[v.id]+.055
            length=1.853-gap-side*offset
            x=offset+side*(gap+length*.5)
            m.patch(x,R-.003,a2,length,.168,.013,'BiMetal',3,.009*side)
            m.patch(x,R+.009,a2,length-.092,.130,.008,'Faded',3)
            m.patch(offset+side*(gap+.128),R+.014,a2,.076,.185,.007,'Wire',3,-.062)
        pts=[ringpt(offset+(i/9-.5)*(2*gap+.26),R+.023+.048*sin(i*pi/9),
                    a2+.017*sin(tau*i/9)) for i in range(10)]
        m.tube(pts,.018,'Braid',5)
    if v.id in (1,4,5):
        far=1 if v.id!=4 else -1
        t=far*(1.39 if v.id==1 else 1.215)
        m.patch(t,R+.011,a,.107,width+.049,.01,'Mount',4,.035)
        m.patch(t+.091*far,R+.011,a,.037,width+.048,.013,'Braid',4,.032)
    for j,d in enumerate(BRIDGES):
        pts=[]
        wave=v.rng.uniform(.041,.074)
        spring=v.rng.uniform(.031,.055)
        for i in range(13):
            t=i/12
            pts.append(ringpt(offset+(t-.5)*(2*gap+.026),R+.021+spring*sin(pi*t),
                           a+(d+wave*sin(t*tau))/R))
        m.tube(pts,.0148,'Wire',5)
        for s in (-1,1):
            m.patch(offset+s*(gap+.022),R+.019,a+d/R,.061,.039,.008,'Satin',1)

def heater_connectors(m,v):
    """Separate protected +/- tabs, flex leads and a sealed take-off."""
    a=v.heater
    direction=-1 if v.id in (1,3,4,7) else 1
    x=HOOPS[0 if direction<0 else 1]
    seat_angle=a+(-.118 if v.sid or v.side==2 else .091)
    p=ringpt(x,R+.14,seat_angle)
    m.box(p,(.218,.167,.243),'Carbide',seat_angle,.032)
    m.box(p+radial(seat_angle)*.09,(.222,.036,.236),'Satin',seat_angle,.011)
    for s in (-1,1):
        # Tie the terminals to the foils and lead the jumpers over the gasket.
        b=a+s*.053
        m.patch(direction*1.925,R+.01,b,.13,.111,.018,'BiMetal',2)
        m.patch(direction*1.944,R+.022,b,.084,.07,.024,'Wire',1)
        pts=[]
        for k in range(12):
            u=k/11
            bow=sin(pi*u)
            alpha=b+(seat_angle+s*.026-b)*u+bow*(.019*s-.013)
            r=R+.036+.109*u+bow*(.095 if s<0 else .136)
            pts.append(ringpt(1.94*direction*(1-u)+x*u,r,alpha))
        m.tube(pts,.018,'Loom' if s<0 else 'Wire',5)
    # A few strapped-in copper-braid runs tucked against the sling.
    if v.id in (0,1,3,4,5):
        stop=v.hinge+(.155 if direction>0 else 0)
        steps=16
        path=[]
        for j in range(steps+1):
            t=j/steps
            theta=seat_angle*(1-t)+stop*t
            q=ringpt(x+.017*sin(3*pi*t),R+.147+.018*sin(t*3*pi)**2,theta)
            path.append(q)
            if j in (5,11):
                m.patch(q.x,R+.088,theta,.122,.058,.111,'Braid' if v.sid else 'Clamp',1)
        m.tube(path,.026,'Braid',6)

def end_port(m,v):
    """Spun end boss, flush bolt circle, lock ring and keyed servicing cap."""
    x=-HALF_LENGTH
    # Forged foot follows the falling profile of the head.
    m.shell([(x-.141,.258),(x-.137,.344),(x-.059,.374),
             (x-.046,.471),(x-.031,.494),(x+.014,.498),(x+.062,.481)],
            ['Clamp','Satin','Satin','Clamp','Frame','Clamp'],28,
            [False,True,False,False,True,False],True)
    for j in range(10):
        a=j*tau/10
        p=ringpt(x-.045,.427,a)
        m.rod(p,p-X*.039,.035,'Clamp',6,smooth=False)
    for d,h,r,mat,n in [(-.28,-.121,.265,v.family,16),(-.373,-.275,.329,'Carbide',12),
            (-.68,-.369,.217,'Satin',16),(-.781,-.664,.252,'Clamp',8),
            (-.815,-.78,.192,'Ox' if v.id in CAP_SWAP else 'Seal',12)]:
        m.rod(X*(x+d),X*(x+h),r,mat,n,smooth=n>12)
    if v.id in CAP_SWAP:
        # Two different field cap kits. Handle, nut and the stop are
        # bigger than the original pull tab. One tagged, one white ceramic.
        a=v.heater+.248
        tip=X*(x-.914)
        u,w=radial(a),radial(a+pi/2)
        m.rod(X*(x-.872),X*(x-.811),.238,'Mount',10,smooth=False)
        m.rod(tip,X*(x-.856),.198,'Enamel' if v.id==1 else 'Fuel',12)
        m.box(tip-X*.028,(.068,.367,.097),'Carbide',a,.015)
        if v.id==1:
            m.line([tip+u*.157,tip+u*.157-X*.174,tip-u*.157-X*.174,tip-u*.157],
                   .039,'Enamel',.054,7)
        else:
            m.rod(tip,tip-X*.106,.127,'Seal',8,smooth=False)
            m.rod(tip-X*.093,tip-X*.143,.093,'Satin',6,smooth=False)
            # Rigid ferrule and a folded captive lock-out flag.
            root=tip+u*.156-X*.035
            m.tube([root,root-X*.127+u*.082,root-X*.084+u*.203,
                    root+u*.236,root+u*.199],.021,'Braid',6)
            m.box(root+u*.339+X*.007,(.113,.372,.155),'Fuel',a+.163,.031)
            m.rod(root+u*.493-X*.064,root+u*.493+X*.066,.039,'Satin',6)
    else:
        m.rod(X*(x-.845),X*(x-.813),.143,'Carbide',12)
        m.rod(X*(x-.855),X*(x-.843),.104,'Seal',8)
    # Captive lock tab and retaining wire, kept on the service side.
    a=v.feed+pi*.54+CLOCKING[v.id]
    u,w=radial(a),radial(a+pi/2)
    q=X*x
    m.box(q-.72*X+.267*u,(.131,.117,.126),'Clamp',a,.025)
    m.line([q-.733*X+.295*u,q-.718*X+.417*u+w*.093,
            q-.486*X+.505*u+w*.147,q-.097*X+.418*u],.016,'Braid',.106,5)

def valves(m,v):
    """Pair of driven poppets and a capped side test point. The larger
    filtered outlet and the smaller redundant outlet are keyed alike.
    """
    a=v.feed+CLOCKING[v.id]
    u,w=radial(a),radial(a+pi/2)
    p=-5.807*X+u*.719
    m.box(p,(.404,.54,.617),'Carbide',a,.061)
    m.box(p+X*.208,(.092,.587,.79),'Clamp',a,.039)
    m.box(p-X*.196,(.037,.558,.692),'Frame',a,.014)
    for i in (-1,1):
        q=p+w*i*.184
        m.rod(q-X*.277,q+X*.128,.166,'Satin',12)
        m.rod(q-X*.332,q-X*.269,.154,v.family,8)
        m.rod(q-X*.405,q-X*.324,.112,'Clamp',6,smooth=False)
        m.rod(q-X*.441,q-X*.4,.076,'Carbide',10)
        m.rod(q+X*.227,q+X*.369,.121,'Frame',10)
        m.rod(q+X*.346,q+X*.409,.128,'Seal',6,smooth=False)
        for s in (-1,1):
            b=q+u*s*.223
            m.rod(b-X*.231,b-X*.21,.033,'Satin',6,smooth=False)
    m.rod(p+w*.288,p+w*.579,.117,'Braid',8)
    m.rod(p+w*.515,p+w*.622,.164,'Clamp',10,smooth=False)
    m.rod(p+w*.568,p+w*.649,.123,'Frame',8)
    # Guard, hard electrical breakout, two flex tails to the poppets.
    m.box(p-w*.399,(.298,.463,.202),'Satin',a,.04)
    m.box(p-w*.518,(.238,.241,.083),'Clamp',a,.036)
    for i in (-1,1):
        m.line([p+X*.36+w*i*.184,p+X*.425+w*i*.184+u*.161,
                p+X*.399-w*.495+u*(.28+i*.09),p+X*.221-w*.547+u*.083,
                p+X*.115-w*.513],.021,'Loom' if i<0 else 'Wire',.103,6)

def filter_cartridge(m,p,u,mat):
    for a,b,r,c,n in ((-.25,-.155,.128,'Clamp',8),(-.16,.16,.159,'Frame',12),
                    (.145,.25,.128,'Clamp',8),(-.092,-.034,.169,mat,12)):
        m.rod(p+u*a,p+u*b,r,c,n,smooth=n>8)

def feed_return(m,v,pitch,h,u,w):
    """The forward head clears the feed as it turns inboard. Both tubes
    then land at the station plate within the narrow gap under the vessel.
    """
    root=X*pitch
    for s,r in ((1,.09),(-1,.06)):
        a=v.feed
        back=v.wall+.137
        lateral=-.85-.142*s
        path=[root+2.431*X+u*h+w*s*.146,
              root+3.294*X+u*h+w*s*.146,
              root+ringpt(4.254+.127*s,2.46,a-.195+.057*s),
              root+ringpt(5.492+.137*s,1.785,(-1.57+a)*.5+.071*s),
              root+V((5.833+.143*s,-.85,lateral-.433)),
              root+V((5.534+.141*s,back,lateral)),
              root+V((.058,back,lateral))]
        m.line(path,r,'Clamp' if s<0 else 'Satin',.51,8)
        for dx in (1.032,4.056):
            m.pipe_union(root+V((dx,back,lateral)),X,r,'Clamp')
        m.rod(path[2].lerp(path[3],.22),path[2].lerp(path[3],.375),r+.023,v.family,8)
        # Axial strain relief on the inside return.
        m.rod(path[-1],path[-1]+X*.28,r*1.18,v.family,8)
    m.box(root+V((0,v.wall+.115,-.857)),(.42,.23,.536),'Clamp',bevel=.044)
    m.box(root+V((.204,v.wall+.122,-.856)),(.052,.244,.564),'Frame',bevel=.024)
    # Web and keyed clamp plates fixed to the nose, both lines supported.
    tip=root+X*HALF_LENGTH
    m.rod(tip-X*.028,tip+X*.125,.303,'Clamp',20)
    m.rod(tip+X*.119,tip+X*.201,.207,'Satin',16)
    p=tip+X*.167
    q1=root+ringpt(5.492,1.785,(-1.57+v.feed)*.5)
    q2=root+V((5.833,-.85,-1.283))
    # Use the actual swept bend position rather than the guide vertex.
    q1=q1.lerp(root+V((5.833,-.85,-1.283)),.034)
    q2.x-=.046
    for q in (q1,q2):
        m.rod(p,q,.064,'Clamp',8)
        m.rod(p,p.lerp(q,.27),.087,'Frame',8)
        m.rod(p.lerp(q,.78),q,.09,'Carbide',8)
        m.rod(q+V((-.196,0,.154)),q+V((.206,0,-.138)),.107,'Frame',8,smooth=False)
    m.rod(p.lerp(q1,.811),p.lerp(q2,.779),.042,'Clamp')
    m.rod(tip+X*.196,tip+X*.26,.126,'Frame',6,smooth=False)
    # Monel clip shoes at the inboard end of the bent line.
    for x in (1.032,4.056):
        q=root+V((x,v.wall+.127,-.854))
        m.box(q,(.139,.231,.546),'Clamp',bevel=.033)
        m.box(q+Y*.128,(.116,.048,.548),'Satin',bevel=.017)

def paired_feed(m,v):
    """One segregated delivery and standby pair per fore/aft vessel pair."""
    a=v.feed
    u,w=radial(a),radial(a+pi/2)
    pitch=STATIONS[1]-STATIONS[0]
    h=R+.287
    for s,r in ((1,.09),(-1,.06)):
        o=w*(s*.146)
        # Standby OX tubing still has its darker conversion finish. The
        # couplings, short sleeves and larger polished pipe remain bare.
        tube_finish='Mount' if v.side==1 and s<0 else 'Satin'
        for j in (0,pitch):
            clock=CLOCKING[v.id+(4 if j else 0)]
            def inlet(t):
                f=max(0,min(1,(t-1.026)/1.288))
                b=a+clock*(1-f*f*(3-2*f))
                return X*(j-5.808)+radial(b)*t+radial(b+pi/2)*(s*.146)
            radii=(0.,1.01,1.21,1.427,1.693,1.87,2.16,h-.33) if clock else (0.,1.01,h-.33)
            elbow=[inlet(t) for t in radii]
            for k in range(1,6):
                t=pi*.5*k/5
                elbow.append(X*(j-5.478-.33*cos(t))+u*(h-.33+.33*sin(t))+o)
            elbow.append(X*(j-4.68)+u*h+o)
            m.tube(elbow,r,'Clamp' if v.side==3 else tube_finish,9)
            if s==1:
                filter_cartridge(m,inlet(1.592),(inlet(1.8)-inlet(1.384)).normalized(),v.family)
            else:
                m.pipe_union(inlet(1.556),inlet(1.706)-inlet(1.406),r,v.family)
            for b in (1.086,1.935):
                m.rod(inlet(b),inlet(b+.172),r*1.48,v.family,8)
        # A dog-leg expansion section out in the inter-station gap.
        lift=(.179 if s==1 else -.165)
        path=[X*x+u*(h+b)+o for x,b in [(-4.7,0),(4.197,0),(4.824,lift),
              (6.241,lift),(6.876,0),(pitch-5.476,0)]]
        m.line(path,r,'Braid' if v.side==3 else tube_finish,.22,9)
        # Second inlet elbow is tee'd from the axial run before the bend.
        p=path[-1]
        m.rod(p-.218*X,p+.142*X,r*1.42,'Clamp',10)
        m.rod((pitch-4.70)*X+u*h+o,(pitch+2.46)*X+u*h+o,r,tube_finish,9)
        for x in (5.111,6.011):
            m.pipe_union(x*X+u*(h+lift)+o,X,r,v.family)
        for j in (0,pitch):
            m.pipe_union((j-4.251)*X+u*h+o,X,r,'Clamp')
            for x in HOOPS:
                p=X*(j+x)+u*h+o
                m.rod(p-.126*X,p+.126*X,r+.041,v.family,10)
                for t in (-1,1):
                    m.rod(p+t*.132*X,p+t*.164*X,r+.023,'Satin',9)
    for j in (0,pitch):
        for x in HOOPS:
            p=ringpt(j+x,R+.164,a)
            m.box(p,(.23,.209,.607),'Frame',a,.04)
            m.box(p+u*.218,(.113,.058,.616),'Clamp',a,.019)
            for k in (-1,1):
                t=p+w*k*.282
                m.rod(t+u*.051,t+u*.267,.032,'Frame',6,smooth=False)
    feed_return(m,v,pitch,h,u,w)

def harness(m,v):
    """Spring-set looms. Clocking and routes vary with each repair.
    A bundle through the clip fans to thermocouples on one flank.
    """
    if v.id not in HARNESSES:return
    rng=random.Random(SEED+341*v.id)
    a=v.hinge
    # Mean run, yaw, spread, number of tails, slack
    length,delta,spread,n,slack=ROUTES[v.id]
    origin=HOOPS[0]
    m.patch(origin+.268,R+.004,a,.346,.414,.076,'Seal',5)
    m.box(ringpt(origin+.286,R+.117,a),(.211,.104,.384),'Satin',a,.031)
    m.box(ringpt(origin+.322,R+.148,a),(.116,.105,.36),
          'Amber' if v.id in RETAPED else 'Clamp',a,.021)
    # Functional plug with a short welt on one side, 3 to 6 individual
    # strain reliefs at the other. Soft line crossings in free fall.
    m.box(ringpt(origin+.432,R+.144,a),(.116,.132,.394),'Carbide',a,.02)
    for j in range(n):
        q=j/(n-1)-.5
        end=origin+length+q*.63+rng.uniform(-.24,.24)
        a0=a+q*.104
        a1=a+delta+q*spread+rng.uniform(-.019,.019)
        color='Enamel' if j==(2 if v.sid else 1) else rng.choice(['Braid','Loom','Seal'])
        diverge=rng.uniform(-.046,.03)
        arc=slack*rng.uniform(.7,1.2)
        pts=[]
        for k in range(21):
            t=k/20
            bend=sin(pi*t)**2
            theta=a0+(a1-a0)*t*t*(3-2*t)+bend*(diverge+.036*sin(t*tau+v.id))
            lift=(.145-.026*t)+arc*bend*(1+.47*cos(1.5*pi*t-.24*v.id))
            x=origin+.462+(end-.462-origin)*t+.083*q*bend
            pts.append(ringpt(x,R+lift,theta))
        gauge=rng.uniform(.021,.03)
        m.tube(pts,gauge,color,6)
        for k in (1,17):
            m.rod(pts[k].lerp(pts[k+1],.07),pts[k].lerp(pts[k+1],.65),gauge*1.26,
                  'Wire' if j==0 else 'Clamp',6)
        # Epoxy seat, insulated elbow and connector.
        m.patch(end,R-.002,a1,.235,.133,.029,'BiMetal',2,rng.uniform(-.073,.073))
        m.box(ringpt(end,R+.086,a1),(.128,.134,.113),'Carbide',a1,.013)
        m.rod(pts[-1]-.109*X,pts[-1]+.041*X,.045,'Satin',6,smooth=False)
        if v.id in RETAPED and j==1:
            # Overwrapped sensor shoes with torn, overlapping ends. Clock
            # the tape on each fitting independently of the adjacent lead.
            twist=.197 if v.sid else -.247
            m.patch(end-.012,R+.019,a1,.289,.331,.145,'Amber',4,twist,.016)
            m.patch(end-.014,R+.157,a1,.188,.359,.025,'Rework',4,twist+.084,.023)
            m.patch(end+.074,R+.18,a1,.042,.346,.014,'Faded',3,twist+.087,.019)
    if v.id in STOWED:
        service_coil(m,v,origin+length+.65,a+delta)

def service_coil(m,v,x,a):
    """A tied-off reserve of pale braid like the coils beside the H03 dome."""
    x=min(x,1.44)
    u,w=radial(a),radial(a+pi/2)
    q=ringpt(x,R+.118,a)
    m.patch(x,R-.003,a,.142,.588,.056,'Carbide',4)
    path=[q-X*.491-u*.019,q-X*.392+w*.126]
    for i in range(39):
        t=pi*.5+i*tau/19
        path.append(q+X*((.326+i*.0007)*cos(t))+w*((.193+i*.0004)*sin(t))+u*(.014*sin(2*t)+i*.00114))
    path.extend([q+X*.29+w*.19,q+X*.472+w*.142-u*.036])
    m.tube(path,.019,'Enamel',5)
    for s in (-1,1):
        m.box(q+s*.198*w+u*.002,(.077,.151,.094),'Amber',a,.014)
        m.box(q+s*.468*X+.136*w-u*.053,(.146,.129,.129),'Clamp',a,.024)
    m.tube([q-.47*X+w*.138-u*.028,q-.535*X+w*.121+u*.004,q-.548*X+w*.045+u*.025,path[0]],
           .021,'Enamel',6)

# Rectangular stencil strokes, viewed from the source side.
LETTERS={
    'F':('111','100','110','100','100'),
    'U':('101','101','101','101','111'),
    'E':('111','100','110','100','111'),
    'L':('100','100','100','100','111'),
    'O':('111','101','101','101','111'),
    'X':('101','101','010','101','101')}

def line_tag(m,v):
    # Narrow field markings stay low-contrast and off the heads.
    word='FUEL' if v.family=='Fuel' else 'OX'
    x,a=TAG_LOCATIONS[v.id]
    cell=.057
    width=(len(word)*4-1)*cell
    face='Enamel' if v.id in (1,4,6) else 'Ox' if v.id==REPLACEMENT else 'Clamp'
    ink='Carbide' if face=='Enamel' else 'Frame'
    m.patch(x,R-.002,a,width+.227,.424,.011,face,6)
    m.patch(x+(width+.102)*.5,R+.008,a,.087,.417,.002,v.family,6)
    for i,ch in enumerate(word):
        for j,row in enumerate(LETTERS[ch]):
            for k,c in enumerate(row):
                if c=='1':
                    m.patch(x+width*.5-(.5+i*4+k)*cell,R+.0085,a+(2-j)*cell/R,
                            .056,.056,.003,ink,1)

def blanket(m,v):
    """Hand-fitted film over the vulnerable portion between two clamps.
    There is no down direction. Folds follow the two pipes, edge tabs and
    corner pulls. The open ends vent and the folded hems turn back inside.
    """
    rng=random.Random(SEED-51*v.id)
    a=v.feed
    n,cols=34,18
    half_angle=.334 if v.side==0 else .279
    # The two port line covers were cut from different templates. More
    # overlap next to the larger inlet but clear of the heater terminals.
    spread={0:.898,4:.613}.get(v.id,half_angle)
    x0,x1=HOOPS[0]+.186,HOOPS[1]-.185
    phase=rng.random()*tau
    creases=[(rng.uniform(.04,.94),rng.uniform(-.28,.28),
              rng.uniform(.019,.053),rng.uniform(.021,.043)) for _ in range(9)]
    grid=[]
    ties=(1,7,15,20,27,33) if v.id!=4 else (1,5,13,18,26,33)
    # Ridges run from a pull at a tie to several different points higher
    # on the cover, as on the dish back of H05.
    darts=[(anchor/n,tip,rng.uniform(.052,.102),rng.uniform(.031,.057))
            for anchor,tip in ((ties[1],.047),(ties[1],.38),(ties[2],.29),
                               (ties[2],.568),(ties[4],.45),(ties[4],.978))]
    center=6 if v.id in BUCKLES else cols//2
    for i in range(n+1):
        row=[]
        for k in range(cols+1):
            u=i/n
            t=(k-center)/(center if k<center else cols-center)
            # A steep-banked tunnel over the two pipes. Vary the seam
            # laterally between tabs. Keep clearance over both pipe crowns.
            x=x0+(x1-x0)*u+sin(pi*u)*rng.uniform(-.039,.037)
            theta=a+half_angle*t+.014*sin(12*u+phase)*(abs(t)**2)
            if t>0:
                theta+=(spread-half_angle)*t**1.17
                if v.id in BUCKLES:
                    theta+=.027*sin(u*9.36+phase)*t*t
            shoulder=max(0,min(1,(1-abs(t))*1.56))
            d=.022+.419*shoulder**.73
            d+=.016*sin(15*u+t*3+phase)+rng.uniform(-.015,.015)
            for c,b,h,w in creases:
                e=abs(u-c-t*b)
                d+=h*max(0,1-e/w)
            d+=.012*abs(sin(34*u+phase+3*t))
            if abs(t)<.45:
                d=max(.414,d)
            if k in (0,cols):
                d=.018+.005*sin(19*u+phase)
            if v.id in BUCKLES and t>0:
                # The film compresses on the bowed shoulder, breaking
                # the bright edge into short facets across a long pleat.
                d+=(.082 if not v.sid else .057)*sin(52*u-9*t+phase)*sin(pi*t)
                d+=.061*cos(27*t+13*u+phase)*sin(pi*t)
                d+=.045*rng.uniform(-1,1)*sin(pi*t)
                for anchor,tip,amp,w in darts:
                    along=abs(u-(t*anchor+(1-t)*tip))
                    d+=(1.275 if not v.sid else .949)*amp*max(0.,1-along/w)*sin(pi*t)**.6
                if k>=cols-2:
                    loose=min(1,min(abs(i-j) for j in ties)*.48)
                    buckle=max(0,sin(20*u+phase))**1.7
                    d+=loose*buckle*(.157 if k<cols else .082)
            if v.id in BUCKLES and t>0:
                if t<.30:
                    d=max(d,.424)
                # The bonded fold over the line is less free to swell
                # than the loose film by the edge.
                peak=(.482 if v.sid else .506)+.019*sin(14*u+t+phase)
                if d>peak:
                    d=peak+.17*(d-peak)
                d=max(.018,d)
            if i in (0,n):
                d=.9*d+.047*shoulder
            row.append(ringpt(x,R+d,theta))
        grid.append(row)
    vertices=[m.verts(row) for row in grid]
    for i in range(n):
        for k in range(cols):
            corners=[vertices[i][k],vertices[i][k+1],vertices[i+1][k+1],vertices[i+1][k]]
            if rng.random()>.5:corners=corners[1:]+corners[:1]
            mat='MLI' if k not in (0,cols-1) else 'Braid'
            if v.id in BUCKLES and k==cols-1:
                mat='Mount'
            # Narrower runs need a lap in the sheet. Dull strip clamped
            # over the overlap from the stitching back to the pipe.
            if v.id in BUCKLES and k>center+1 and i==(11 if v.sid else 24):
                mat='Braid'
            soft=v.id in BUCKLES and center-1<=k<=center+5
            m.face(corners[:3],mat,soft)
            m.face([corners[2],corners[3],corners[0]],mat,soft)
    for i,s in ((0,1),(n,-1)):
        # Hem returns follow the irregular profile. Glimpses of dark lining.
        fold=m.verts([p+s*.065*X-radial(math.atan2(p.z,p.y))*.031
                      for p in grid[i]])
        beg,end=(fold,vertices[i]) if i==0 else (vertices[i],fold)
        m.bridge(beg,end,'Braid',False,False)
    for k,s in ((0,-1),(cols,1)):
        row=[r[k] for r in grid]
        m.tube(row,.023,'Satin',5)
        if s==1 and v.id in BUCKLES:
            # Delaminated return, cinched down at the eyelets. Keep the
            # dark lining slightly proud of the pressure wall.
            lip=[]
            for i,p in enumerate(row):
                slack=min(1,min(abs(i-j) for j in ties)*.44)
                theta=math.atan2(p.z,p.y)
                turn=theta+.041+.024*slack
                lip.append(ringpt(p.x+.018*sin(i),R+.018+slack*.036,turn))
            m.bridge([r[k] for r in vertices],m.verts(lip),'Mount',False,False)
            m.tube(lip,.021,'Clamp',5)
        for j in ties:
            x=row[j].x
            theta=math.atan2(row[j].z,row[j].y)
            m.patch(x,R-.003,theta+s*.012,.119,.189,.041,'Clamp',2)
            m.patch(x,R+.026,theta,.087,.307,.036,'Braid' if j%3 else 'Amber',3,.017)
            if v.id in BUCKLES and s==1:
                m.rod(ringpt(x,R+.059,theta),ringpt(x,R+.091,theta),.046,'Carbide',6,smooth=False)
    # Flared conductive grounding straps across the blanket edge.
    for j in (2,29 if v.sid else 24):
        t=grid[j][-2]
        end_angle=a+spread+.097
        reach=-.241 if j==24 and v.id==0 else .173
        z=ringpt(t.x+reach,R+.014,end_angle)
        m.line([t,t+radial(a+spread)*.037,
                (t+z)*.5+radial(a+spread)*.047+X*(reach*.54),z],.029,'Braid',.049,6)
        m.patch(z.x,R-.003,end_angle,.172,.167,.023,'Clamp',2)
        m.rod(z,z+radial(end_angle)*.051,.043,'Satin',6,smooth=False)

def helium(m,s,sid):
    """Carbon-overwrapped bottles on a recessed angle shelf against
    the two opposite diagonal corners. Locations relative to spine centre.
    """
    origin=V((.55,s*3.36,s*3.49))
    r=.76
    n=36 if s==1 else 24
    prof=[(-.998-r*sin(pi*i/16),r*cos(pi*i/16)) for i in range(7,-1,-1)]
    shell='Overwrap' if s==1 and sid==1 else 'Filament'
    m.shell(prof+[(-x,h) for x,h in prof[::-1]],['Clamp']*7+[shell]+['Clamp']*7,
            n,True,True,origin)
    for b in (-.77,.77):
        p=origin+X*b
        m.shell([(-.126,.746),(-.123,.791),(-.096,.802),(.096,.802),(.123,.791),(.126,.746)],
                ['Seal','Clamp','Frame','Clamp','Seal'],n,[False,False,True,False,False],False,p)
        m.rod(p,(-.05,s*2.86,s*2.48),.118,'Carbide')
        m.box(p+Z*s*.724,(.25,.52,.28),'Clamp',bevel=.034)
        m.box(p+Y*s*.745-Z*s*.068,(.17,.163,.274),'Satin',bevel=.061)
        m.rod(p+Y*s*.812-Z*.1,p+Y*s*.812+Z*.1,.041,'Amber')
    m.rod(origin-X*1.95,origin-X*1.705,.21,'Satin',12)
    m.rod(origin-X*1.99,origin-X*1.87,.159,'Amber',8)
    m.rod(origin+X*1.706,origin+X*1.833,.176,'Clamp',14)
    m.rod(origin+X*1.816,origin+X*1.893,.132,'Satin',6,smooth=False)
    m.box((0,s*(base.SPINE_W*.5+.153),s*(base.TOP-.082)),(.355,.306,.164),'Carbide',bevel=.028)
    m.rod((0,s*(base.SPINE_W*.5+.202),s*(base.TOP-.065)),(0,s*3.05,s*3.37),.144,'Frame')
    # Open tray, returned top flange and undertray. Stagger cowl cutouts.
    m.box((.035,s*2.533,s*3.47),(5.1,.083,1.69),'Carbide',bevel=.027)
    for t in (-1,1):
        z=s*(3.47+t*.883)
        m.box((.04,s*2.894,z),(5.082,.767,.084),'Clamp',bevel=.032)
        m.box((.031,s*3.321,z),(5.096,.209,.13),'Frame',bevel=.048)
        m.rod((-.05,s*2.71,z),(.05,s*3.327,z),.074,'Clamp')
        m.rod((-2.23,s*2.58,z),(0,s*3.34,z),.056,'Satin')
        m.rod((2.35,s*2.58,z),(0,s*3.34,z),.056,'Satin')
        for x in (-2.31,-.26,1.298,2.25):
            m.box((x,s*3.312,z),(.112,.266,.166),'Carbide',bevel=.024)
    m.box((2.459,s*3.02,s*3.483),(.17,1.055,1.872),'Clamp',bevel=.072)
    m.box((-1.73,s*2.73,s*3.53),(.58,.38,.784),'Satin',bevel=.075)
    if s==1:
        z=4.369 if sid else 2.592
        c=1.306 if sid else -.194
        m.box((c,3.799,z),(1.81,.942,.072),'Frame',bevel=.033)
        m.box((c,4.261,z+(.063 if not sid else -.063)),(1.812,.067,.186),'Clamp',bevel=.031)
        for x in (c-.792,c+.792):
            m.rod((x,3.308,z),(x,4.247,z),.05,'Satin',6)
        # Sight window left between the straps. Small gas coding flags.
        for x in (.187,.337,.488):
            m.patch_relative(origin,x,r-.007,.137 if sid else -.224,
                             .087,.29,.013,'Mount' if sid else 'Frame',4)
        # Cured hoop wraps at the ends of the filament winding. Keep the
        # long centre of the bottle bare. One witness stripe was reapplied.
        for x in (-.606,.594):
            m.shell([(x-.041,r-.004),(x-.032,r+.014),
                     (x+.032,r+.013),(x+.041,r-.004)],
                    ['Clamp','Braid' if sid else 'Overwrap','Clamp'],n,True,False,origin)
        if sid:
            m.patch_relative(origin,-.256,r-.003,-.084,.368,.229,.018,'Mount',5,.247)
            m.patch_relative(origin,-.245,r+.013,-.076,.229,.066,.011,'Ox',2,.204)
        m.rod((-1.27,3.33,2.59),(-1.417,3.19,3.423),.121,'Clamp')
        m.rod((-1.27,3.33,4.36),(-1.417,3.24,3.536),.121,'Clamp')
    else:
        m.box((-1.538,-3.33,-3.448),(.48,.756,.637),'Carbide',bevel=.052)
        m.rod((-1.705,-3.48,-3.47),(-1.883,-3.48,-3.47),.224,'Clamp',10)

def pressure_gauge(m,p,sid):
    """Small local analog dial, outer bezel on resilient mounting feet."""
    m.rod(p-.425*X,p-.585*X,.287,'Seal',24)
    m.rod(p-.56*X,p-.635*X,.329 if sid==BYPASS else .311,
          'Enamel' if sid==BYPASS else 'Satin',24)
    m.rod(p-.621*X,p-.649*X,.271,'Carbide',24)
    m.rod(p-.647*X,p-.664*X,.237,'Seal' if sid==BYPASS else 'Enamel',24)
    if sid==BYPASS:
        for s in (-1,1):
            m.pipe_union(p+V((-.562,s*.421,0)),X,.072,'Clamp')
        m.line([p+V((x,y,z)) for x,y,z in ((-.39,-.421,0),(-.837,-.421,0),
             (-.931,-.334,-.119),(-.963,.345,-.213),(-.793,.421,0),
             (-.39,.421,0))],.061,'Scuff',.158,8)
        m.box(p+V((-.678,0,.038)),(.036,.481,.155),'Rework',-.741,.013)
        m.rod(p+V((-.953,.125,-.182)),p+V((-.958,.237,-.198)),.072,'Clamp',8)
    else:
        for j in range(17):
            a=-.56+j*.253
            m.rod(p-X*.663+radial(a)*(.151 if j%4==0 else .175),
                  p-X*.664+radial(a)*.211,.012,'Fuel' if j<3 else 'Carbide',5)
        m.rod(p-X*.669-radial(1.86)*.032,p-X*.670+radial(1.86)*.159,.014,'Seal')
        m.rod(p-X*.689,p-X*.66,.034,'Seal')

def regulator(m,sid):
    p=V((-1.73,3.49,3.53))
    m.box(p,(.815,1.12,.843),'Carbide',bevel=.097)
    m.box(p-X*.402,(.105,1.24,.974),'Frame',bevel=.046)
    m.box(p-X*.467,(.049,1.155,.89),'Clamp',bevel=.021)
    m.rod(p+X*.33,p+X*.55,.158,'Clamp')
    for j in (-1,0,1):
        q=p+Z*j*.307+Y*.524
        m.rod(q,q+Y*.286,.126,'Satin',10)
        m.rod(q+Y*.138,q+Y*.233,.147,'Ox' if j>0 else 'Fuel' if j<0 else 'Clamp',6,smooth=False)
        m.rod(q+Y*.264,q+Y*.321,.101,'Seal',10)
        if j==0:
            m.rod(q+Y*.287,q+Y*.368,.083,'Frame',6,smooth=False)
        for k in (-1,1):
            t=p-.492*X+k*.52*Y+j*.366*Z
            m.rod(t-.029*X,t+.01*X,.037,'Satin',6,smooth=False)
    pressure_gauge(m,p,sid)
    # A separate top solenoid, retaining rails and braided control loop.
    q=p+.459*Z
    m.rod(q+.314*Y,q-.364*Y,.125,'Satin',12)
    m.rod(q+.167*Y,q-.122*Y,.164,'Clamp',10)
    m.rod(q+.31*X+.316*Y,q+.325*X-.588*Y,.029,'Frame')
    for y in (-.52,.296):
        m.box(q+.325*X+y*Y-.027*Z,(.127,.057,.16),'Clamp',bevel=.021)
    for j in (0,1):
        m.line([q+V((x+.043*j,y,z)) for x,y,z in ((0,.27,0),(-.018,.547,.044),
            (-.257,.61,.138),(-.563,.369,.12),(-.502,.21,-.083))],.018,
            'Amber' if j else 'Loom',.08,6)

def he_branches(m,s,sid):
    """Two low pressure branches per helium bottle. Check valves at the
    aft heads. Routes run near -X to keep the bright shoulders unobstructed.
    """
    off=base.TANK_OFF
    for j in (-1,1):
        origin=V((-1.73,4.28,3.53+.307*j)) if s==1 else V((-1.64,3.5,3.45+.145*j))
        if j==-1:
            path=[origin,(-1.73,4.579,3.223),(-2.442,4.847,3.104),(-4.23,4.847,3.104),
                  (-5.693,off,2.389),(-5.692,off,.166)]
        else:
            path=[origin,(-1.73,4.474,3.837),(-1.997,4.474,4.08),(-2.752,3.298,4.598),
                  (-4.625,3.298,4.598),(-5.691,2.187,off-.313),(-5.692,.144,off)]
        if s<0:
            path[1]=(-1.919,3.878,3.149 if j<0 else 3.694)
        path=[V((x,s*y,s*z)) for x,y,z in path]
        if s>0 and (j<0 or sid):
            # Three braided outboard sections. Hose memory takes a set
            # between the two swages. The fixed section still hits its clip.
            start,end=path[-3],path[-2]
            a=start.lerp(end,.185)
            b=start.lerp(end,.817)
            bow=(Y+.42*Z).normalized() if j<0 else Z
            offset=(.137 if sid else .084)*bow
            hose=path[:-2]+[a,a.lerp(b,.36)+offset,a.lerp(b,.713)+.91*offset,b]+path[-2:]
            for p in (a,b):
                m.pipe_union(p,end-start,.056,'Mount')
            m.line(hose,.053,'Braid',.183,7)
        else:
            m.line(path,.047,'Braid' if j<0 else 'Satin',.21,8)
        u=(path[-2]-path[-1]).normalized()
        m.pipe_union(path[-1]+u*.37,u,.066,'Ox' if j>0 else 'Fuel')
        m.pipe_union(path[-1]+u*1.13,u,.057,'Clamp')
        t=path[-3]+X*.868
        m.pipe_union(t,X,.054,'Satin')
        m.rod(t,t+V((0,-.49*s,-.512*s)),.06,'Clamp')
        m.rod(t+V((0,-.489*s,-.512*s)),(-2.29,3.34*s,(3.47+j*.884)*s),.06,'Frame')

def build():
    global COLLECTION,MATS
    COLLECTION=bpy.data.collections.new('TANKS')
    bpy.context.scene.collection.children.link(COLLECTION)
    MATS=palette()
    # The skirts are machined to the same drawing and share their mesh.
    skirt=Mesh()
    tab_collar(skirt)
    shared=None
    for sid,x in enumerate(STATIONS):
        for side in range(len(SIDES)):
            v=Vessel(sid,side)
            m=Mesh()
            capsule(m,v)
            v.put(m,'Vessel')
            m=Mesh()
            hoops(m,v)
            if shared is None:
                collar=v.put(skirt,'DrilledSkirt')
                shared=collar.data
            else:
                collar=bpy.data.objects.new('TANKS_'+v.name+'DrilledSkirt',shared)
                COLLECTION.objects.link(collar)
                collar.location=v.centre
            collar.rotation_euler.x=v.spin+v.clock
            split_cradle(m,v)
            skirt_stays(m,v)
            tab_keepers(m,v)
            v.put(m,'Saddle')
            m=Mesh()
            end_port(m,v)
            valves(m,v)
            heater_tape(m,v)
            heater_connectors(m,v)
            harness(m,v)
            line_tag(m,v)
            repair_plate(m,v)
            v.put(m,'Service')
            if not sid:
                m=Mesh()
                paired_feed(m,v)
                v.put(m,'Lines')
            if side in JACKETS:
                m=Mesh()
                blanket(m,v)
                v.put(m,'Blanket')
        m=Mesh()
        for s in HELIUM_SIDES:
            helium(m,s,sid)
            he_branches(m,s,sid)
        regulator(m,sid)
        m.finish(('Aft','Fore')[sid]+'_HeBay',(x,base.Y0,0))
