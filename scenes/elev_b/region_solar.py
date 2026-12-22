"""Paired tracking arrays. Local +X deployed, ±Y across, -Z active.
Distances in metres. The cell shader reads the local undeformed X and Y.
Glint is angular, with its centre and width set at glint(). At S2 frame 138
the centre is above the south case in the upper-right sixth of the frame.
Pairs in the maintenance lists are (wing index, sign of local Y).
"""
import bpy
import math
import random
from math import sin, cos, pi, tau
from mathutils import Vector, Matrix
import base, shared

SEED = 14602
LENGTH, WIDTH = base.WING_SIZE
BAYS = 16
PITCH = 2.08
FIRST = .40
LAST = FIRST + BAYS * PITCH
CELL = base.CELL
STEP = CELL + .004
NX, NY = 24, 64
INNER = .54
OUTER = INNER + NY * STEP
MAST_SECTIONS = 48
COVERS = 5
U_STEPS, V_STEPS = 6, 16
STRINGS = NY//8
EDGE_LINKS = 4
TENDON = WIDTH/2 - .019
LOOMS = 2
CONTACT_PEAK = 2.83  # camera-only, on seams
BRAID_WIRES, BRAID_STEPS = 6, 40
WARP = {(0,1,1):.023, (0,1,3):-.013, (0,-1,7):.019, (1,-1,3):.016, (1,1,12):-.022}
PATCH = (0,1)
CUFFS = {(0,1):(4.844,.35), (0,-1):(2.67,.28), (1,1):(3.765,.455)}
NEW_LINKS = {(0,1,2),(1,-1,8)}
NEW_LIDS = {(0,-1,1),(0,1,3)}
DULL = {(0,1): (4,47), (0,-1):(63,), (1,-1):(), (1,1):()}
FAILED_TABS = {(0,1,1,5),(0,-1,1,2),(1,1,8,1)}
FADED = {(0,-1),(1,-1)}
SIDES = (-1,1)
X,Y,Z = Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))

def empty(col, name, loc, parent=None):
    ob = bpy.data.objects.new('SOLAR_'+name,None)
    col.objects.link(ob)
    ob.parent = parent
    ob.location = loc
    ob.empty_display_size=.16
    return ob

class Parts:
    """Fixed fittings grouped by role in the wing's local frame."""
    def __init__(self, name, parent):
        self.name=parent.name+'_'+name
        self.parent=parent
        self.v=[]; self.f=[]; self.mi=[]; self.smooth=[]; self.slots={}
    def face(self,m,idx,smooth=False):
        self.mi.append(self.slots.setdefault(m,len(self.slots)))
        self.f.append(idx)
        self.smooth.append(smooth)
    def poly(self,m,points):
        k=len(self.v)
        self.v.extend(points)
        self.face(m,tuple(range(k,len(self.v))))
    def box(self,m,c,d,rot=None):
        i=len(self.v)
        a,b,h=Vector(d)*.5
        c=Vector(c)
        for x,y,z in shared._SIGNS:
            pt=Vector((a*x,b*y,h*z))
            self.v.append(c+(rot@pt if rot else pt))
        for f in shared._BOX_FACES:
            self.face(m,tuple(i+j for j in f))
    def tube(self,m,path,r,n=8,smooth=True,caps=True):
        pts=[Vector(p) for p in path]
        t=(pts[1]-pts[0]).normalized()
        u=t.orthogonal().normalized()
        for i,p in enumerate(pts):
            t=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            v=t.cross(u).normalized()
            u=v.cross(t)
            k=len(self.v)
            for j in range(n):
                phi=tau*j/n
                self.v.append(p+r*(u*cos(phi)+v*sin(phi)))
            if i:
                for j in range(n):
                    a,b=k+j,k+(j+1)%n
                    self.face(m,(a-n,b-n,b,a),smooth)
            elif caps:
                self.face(m,tuple(reversed(range(k,k+n))))
        if caps: self.face(m,tuple(range(k,k+n)))
    def rod(self,m,a,b,r,n=8,smooth=True):
        self.tube(m,[a,b],r,n,smooth)
    def finish(self, bevel=0):
        if not self.v: return
        data=bpy.data.meshes.new(self.name)
        data.from_pydata(self.v,[],self.f)
        for m in self.slots: data.materials.append(m)
        data.polygons.foreach_set('material_index',self.mi)
        data.polygons.foreach_set('use_smooth',self.smooth)
        data.update()
        ob=bpy.data.objects.new(self.name,data)
        self.parent.users_collection[0].objects.link(ob)
        ob.parent=self.parent
        if bevel:
            mod=ob.modifiers.new('SOLAR_Edge','BEVEL')
            mod.width=bevel
            mod.segments=2
            mod.harden_normals=True
            mod.angle_limit=.63
        return ob

def finish(name,tint,metal=.25,rough=.4):
    return shared._surface('SOLAR_'+name,tint,metal,rough)

class Graph:
    """Compact math for filtered line screens on the two-sided laminate."""
    def __init__(self,m):
        self.tree=m.node_tree
        self.p=self.tree.nodes['Principled BSDF']
        self.p.location=(800,0)
        self.tree.nodes['Material Output'].location=(1110,0)
    def connect(self,v,s):
        if hasattr(v,'is_output'): self.tree.links.new(v,s)
        else: s.default_value=v
    def node(self,nt,*vals,op=None):
        n=self.tree.nodes.new('ShaderNode'+nt)
        if op: n.operation=op
        for i,v in enumerate(vals):
            if v is not None: self.connect(v,n.inputs[i])
        return n
    def math(self,op,*vals,clip=False):
        n=self.node('Math',*vals,op=op)
        n.use_clamp=clip
        return n.outputs[0]
    def add(self,a,b): return self.math('ADD',a,b)
    def sub(self,a,b): return self.math('SUBTRACT',a,b)
    def mul(self,*vs):
        a=vs[0]
        for b in vs[1:]: a=self.math('MULTIPLY',a,b)
        return a
    def ma(self,a,b,c): return self.math('MULTIPLY_ADD',a,b,c)
    def abs(self,a): return self.math('ABSOLUTE',a)
    def ramp(self,v,a,b):
        return self.math('MULTIPLY_ADD',v,1/(b-a),-a/(b-a),clip=True)
    def mix(self,f,a,b):
        return self.node('MixRGB',f,a,b).outputs[0]
    def dist(self,v,p):
        x=self.ma(v,1/p,.5)
        return self.abs(self.sub(self.math('FRACT',x),.5))
    def center(self,v,c,w):
        return self.ramp(self.abs(self.sub(v,c)),0,w)
    def band(self,v,c,w): return self.sub(1,self.center(v,c,w))
    def output(self,name,v): self.connect(v,self.p.inputs[name])
    def maximum(self,a,b): return self.math('MAXIMUM',a,b)
    def minimum(self,a,b): return self.math('MINIMUM',a,b)
    def floor(self,a): return self.math('FLOOR',a)
    def noise(self,a,b,c,scale=1,detail=2):
        n=self.node('TexNoise',self.node('CombineXYZ',a,b,c).outputs[0])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        return n.outputs['Fac']
    def white(self,a,b,c):
        return self.node('TexWhiteNoise',self.node('CombineXYZ',a,b,c).outputs[0]).outputs['Value']
    def scale(self,rgb,v):
        n=self.node('VectorMath',rgb,op='SCALE')
        self.connect(v,n.inputs['Scale'])
        return n.outputs[0]
    def layout(self):
        heights={}; depth={}
        def walk(n,d):
            if n in depth and d<=depth[n]:return
            depth[n]=d
            for i in n.inputs:
                for l in i.links: walk(l.from_node,d+1)
        walk(self.tree.nodes['Material Output'],0)
        for n,d in depth.items():
            y=heights.get(d,0)
            n.location=(1310-d*248,y)
            heights[d]=y-(600 if n.type in {'TEX_NOISE','NEW_GEOMETRY','TEX_COORD','TEX_WHITE_NOISE','BSDF_PRINCIPLED'} else 238)

def glint(g,x,y,view,ripple,string):
    """Angular transmission lobe of folded copper/film in the south root.
    Incoming Y falls from .078 to .060 at y=4 during the southward move.
    The slight curl of the film turns a degree of parallax into a diagonal
    sweep. No dependence on frame number, lens or override camera name.
    """
    bend=g.ma(g.sub(y,4),.00661,g.mul(g.sub(x,1.94),.00137))
    offset=g.ma(g.sub(ripple,.5),.0031,g.mul(g.sub(string,.5),.00128))
    error=g.add(g.sub(view,.06116),g.add(bend,offset))
    lobe=g.band(error,0,.00292)
    envelope=g.mul(g.ramp(y,1.68,3.26),g.ramp(y,5.77,4.55),g.ramp(x,.54,1.28),g.ramp(x,3.85,2.49))
    return g.mul(lobe,lobe,envelope)

def laminate():
    """Bonded 80 mm cells, clipped corners and separate copper interconnects.
    The active face filters the foreshortened rows to a mean tone. On the
    back, pinholes and fine metal fingers are prefiltered to an 8 mm pixel.
    """
    m=finish('EMIT_Silicon and amber film',shared.MIDNIGHT,.29,.35)
    m.cycles.emission_sampling='NONE'
    g=Graph(m)
    obj=g.node('TexCoord').outputs['Object']
    x,y,z=g.node('SeparateXYZ',obj).outputs
    geo=g.node('NewGeometry')
    world_y=g.node('SeparateXYZ',geo.outputs['Position']).outputs[1]
    view=g.node('SeparateXYZ',geo.outputs['Incoming']).outputs[1]
    active=geo.outputs['Backfacing']
    # Different batches of deposited film, longer ripples in the pull direction.
    iden=g.node('ObjectInfo').outputs['Random']
    ripple=g.noise(g.mul(x,1.55),g.mul(y,.88),iden,1.,2.4)
    rolling=g.noise(g.mul(x,4.6),g.mul(y,.68),iden)
    wavex=g.ma(g.sub(rolling,.5),.021,x)
    wavey=g.ma(g.sub(ripple,.5),.013,g.abs(y))
    v=g.sub(wavey,INNER)
    along=g.sub(wavex,FIRST)
    u=g.sub(g.math('FLOORED_MODULO',along,PITCH),(PITCH-NX*STEP)/2)
    bay=g.floor(g.mul(along,1/PITCH))
    col=g.floor(g.mul(v,1/STEP))
    string=g.white(g.floor(g.mul(col,.125)),bay,iden)
    column=g.white(col,bay,iden)
    cell=g.white(g.floor(g.mul(u,1/STEP)),col,g.add(bay,iden))
    # Three strings lost their clear overcoat and have weak contacts.
    intact=1.
    for (i,s),rows in DULL.items():
        for row in rows:
            pos=base.WING_ROOTS[i][1]+s*(INNER+(row+.5)*STEP)
            intact=g.mul(intact,g.ramp(g.abs(g.sub(world_y,pos)),.31*STEP,.54*STEP))
    a,b=g.dist(u,STEP),g.dist(v,STEP)
    fine=g.ramp(g.minimum(a,b),.103,.005)
    pin=g.ramp(g.add(a,b),.204,.059)
    # An 8 x 8 subassembly has an interrupted bus at its long edge.
    barx=g.ramp(g.dist(u,8*STEP),.019,.002)
    bary=g.ramp(g.dist(v,8*STEP),.021,.002)
    track=g.maximum(barx,g.mul(.76,bary))
    hinge_d=g.mul(g.dist(along,PITCH),PITCH)
    gap=g.ramp(hinge_d,.034,.024)
    hinges=g.band(hinge_d,.022,.013)
    copper=g.maximum(track,hinges)
    # Short plated fingers at the centre of the edge of each cell.
    pads=g.mul(g.ramp(a,.066,0),g.ramp(b,.31,.40))
    fine=g.maximum(fine,g.mul(pads,1.2))

    # Antireflection coating ranges from inky blue to a slightly faded violet.
    t=g.add(g.ma(rolling,1.13,-.58),g.add(g.mul(string,.40),g.mul(column,.19)))
    front=g.mix(t,shared.linear('#10233C'),shared.linear('#4A4B6D'))
    dist=g.node('CameraData').outputs['View Distance']
    close=g.ramp(dist,38.,12.)
    front=g.mix(g.mul(close,cell,.23),front,shared.linear('#20253D'))
    front=g.mix(g.mul(close,fine,.68),front,shared.linear('#848C98'))
    # Glazed strings show uneven anti-reflection coating at the shallow S1 angle.
    # Suppress sub-pixel axial strokes where a dozen rows collapse together.
    incidence=g.node('VectorMath',geo.outputs['Incoming'],geo.outputs['Normal'],op='DOT_PRODUCT').outputs['Value']
    slope=g.add(g.mul(g.sub(rolling,.5),.027),g.mul(g.sub(column,.5),.009))
    band=g.band(g.add(incidence,slope),.145,.025)
    front=g.mix(g.mul(band,band,.29),front,shared.linear('#535981'))
    # At the outer corners the lines are more oblique to the pixel grid.
    # Give the filtered longitudinal fingers a wider, low-contrast skirt.
    oblique=g.ramp(g.abs(view),.19,.283)
    stroke=g.add(g.mul(g.ramp(b,.245,0),.27),g.mul(oblique,g.ramp(b,.315,0),.105))
    front=g.mix(g.mul(stroke,g.sub(1.,close)),front,shared.linear('#607086'))
    front=g.mix(g.mul(bary,.83),front,shared.linear('#928676'))
    axial=g.ramp(incidence,.093,.165)
    front=g.mix(g.mul(barx,.42,axial),front,shared.linear('#717989'))
    # Slightly wider copper at the reinforced fold relative to a cell bus.
    front=g.mix(g.mul(gap,.84),front,shared.linear('#9C7557'))
    front=g.scale(front,g.ma(intact,.45,.55))
    # Dull nickel islands and glassy graphite under the rear copper grid.
    metal=g.mix(g.ma(string,.65,g.mul(column,.29)),shared.linear('#473936'),shared.linear('#59657A'))
    # Thermal-print variation in the tinned circuit back. A second small
    # stripe occasionally reflects blue between the warm bus contacts.
    coat=g.mul(g.band(b,.185,.111),g.ramp(column,.46,.83))
    rear=g.scale(metal,g.add(g.ma(cell,.50,.485),g.mul(rolling,.49)))
    rear=g.mix(g.mul(coat,.33),rear,shared.linear('#6F87A0'))
    rear=g.mix(g.maximum(gap,copper),rear,shared.linear('#AD6841'))
    rear=g.mix(g.mul(pads,.62),rear,shared.linear('#C8AE82'))
    rear=g.scale(rear,g.ma(intact,.61,.39))
    g.output('Base Color',g.mix(active,rear,front))
    back_rough=g.add(g.ma(ripple,.25,.165),g.ma(copper,.06,g.mul(column,.053)))
    front_rough=g.add(g.ma(ripple,.071,.089),g.ma(copper,.086,g.mul(column,.021)))
    g.output('Roughness',g.mix(active,back_rough,front_rough))
    # Anti-reflective front, plated back. Keep energy in the front glass
    # lobe low at the grazing S1 angle. A broad clearcoat adds rare hot
    # samples of the solar disc at this distance.
    g.output('Metallic',g.ma(active,-.213,.29))
    g.output('Specular IOR Level',g.ma(active,-.362,.5))
    g.output('Coat Weight',g.ma(active,.028,.046))
    g.output('Coat Roughness',.087)
    # Real transmitted sunlight between the cells. Soft masking comes from
    # overlap of the amber layers, principally thicker along the mast.
    outer=g.ramp(g.add(wavey,g.mul(wavex,.58)),3.14,5.09)
    blend=g.ma(outer,.68,.32)
    thickness=g.mul(g.ma(ripple,.75,.58),g.ma(string,.52,.62),g.ma(column,.41,.77))
    behind=g.mul(g.sub(1,active),g.ma(intact,.88,.12))
    aperture=g.add(g.ma(fine,.010,g.mul(pin,.087)),g.ma(copper,.054,g.mul(hinges,.043)))
    passing=g.mul(behind,aperture,blend,thickness)
    amber=g.mix(g.mul(rolling,.79),(1,.218,.028,1),(1,.389,.067,1))
    tr=g.node('BsdfTranslucent',g.scale(amber,passing))
    total=g.node('AddShader',g.p.outputs[0],tr.outputs[0])
    g.connect(total.outputs[0],g.tree.nodes['Material Output'].inputs[0])
    # Directional optical scatter only in the seams, sampled by the camera.
    hot=glint(g,x,y,view,ripple,string)
    mask=g.minimum(1.,g.maximum(g.ma(fine,.058,pin),copper))
    # A few plated strings have clouded corners. Pick the nearest junction
    # so all four clipped cell corners share the same degree of tarnish.
    joint=g.white(g.floor(g.ma(u,1/STEP,.5)),g.floor(g.ma(v,1/STEP,.5)),g.add(bay,iden))
    tarnish=g.mul(g.ramp(joint,.23,.045),g.ramp(pin,.01,.42))
    breakup=g.minimum(g.mul(thickness,g.ma(cell,.64,.78)),1.)
    breakup=g.mul(breakup,g.ma(tarnish,-.81,1.))
    energy=g.mul(behind,mask,hot,breakup,CONTACT_PEAK,g.node('LightPath').outputs['Is Camera Ray'])
    g.output('Emission Color',g.mix(hot,(1,.282,.027,1),(1,.44,.089,1)))
    g.output('Emission Strength',energy)
    g.layout()
    return m

def stock():
    """Dry vacuum surfaces. Losses stay on the high edges and fastening plates."""
    m={k:shared.material(k,'SOLAR_') for k in ('ivory','ink','graphite','alloy','copper','rubber')}
    m.update(cell=laminate(), satin=finish('Dull titanium','#697277',.64,.41),
             bronze=finish('Rolled foil','#85502E',.72,.35),
             pale=finish('Faded ceramic','#AEA791',.12,.49),wrap=finish('Sleeve','#595949',.1,.62),
             patch=finish('Kapton repair','#754124',.32,.45),
             nickel=finish('Nickel contact','#C6C1A8',.78,.31), ash=finish('Aged silver fabric','#838584',.36,.58),
             tin=finish('Tinned braid','#939188',.59,.44),black=finish('Graphite spar','#323639',.32,.54),
             buff=finish('Baked insulation','#A97C4E',.27,.51),film=finish('Backplane','#47261B',.19,.37),
             tie=finish('Reinforced tie web','#645E50',.07,.64))
    for k,sc,wear in [('satin',(3,1,1.1),.21),('alloy',(1,2,4),.31),('bronze',(1,5,2),.29),
                       ('ash',(1.5,2.5,1),.31),('graphite',(1,1.1,2),.245),('wrap',(1.,4,2),.34),
                       ('pale',(1,1,2),.25),('ivory',(2,1,3),.24),('buff',(4,1,1),.26),('tin',(5,2,3),.3)]:
        shared._finish(m[k],sc,wear,'#686457' if k in ('pale','ivory') else None,.666)
    # Diffuse aramid jackets over the battens. A metal post nearly along
    # the sunlight would carry a row of tiny specular images of the Sun.
    m['aramid']=finish('Aramid overwrap','#858784',.02,.78)
    t=m['aramid'].node_tree
    t.nodes.remove(t.nodes['Principled BSDF'])
    dif=t.nodes.new('ShaderNodeBsdfDiffuse')
    dif.inputs['Color'].default_value=shared.linear('#858784')
    dif.inputs['Roughness'].default_value=.77
    t.links.new(dif.outputs[0],t.nodes['Material Output'].inputs[0])
    return m

def fastener(p,m,c,axis,r=.024):
    c=Vector(c)
    p.rod(m['ink'],c-axis*.003,c+axis*.007,r*1.4,10)
    p.rod(m['nickel'],c+axis*.006,c+axis*.019,r,6,False)

def corner_block(p,m,c,d,cut=.045):
    """Extrude a shallow, clipped-corner planform in Z."""
    x,y,z=c
    u,v,w=Vector(d)*.5
    k=len(p.v)
    for dz in (-w,w):
        for a,b in ((-u+cut,-v),(u-cut,-v),(u,-v+cut),(u,v-cut),
                    (u-cut,v),(-u+cut,v),(-u,v-cut),(-u,-v+cut)):
            p.v.append((x+a,y+b,z+dz))
    p.face(m,tuple(reversed(range(k,k+8))))
    p.face(m,tuple(range(k+8,k+16)))
    for j in range(8):
        a,b=k+j,k+(j+1)%8
        p.face(m,(a,b,b+8,a+8))

def bezier(a,b,c,d,n=12):
    a,b,c,d=map(Vector,(a,b,c,d))
    return [a*(1-t)**3+3*b*t*(1-t)**2+3*c*t*t*(1-t)+d*t**3 for t in (i/n for i in range(n+1))]

def boom(root,land,m,i):
    """Three chord tapered strut meets a flanged foot exactly at the spine pad."""
    p=Parts('Pylon shoes',root)
    q=Parts('Pylon diagonals',root)
    a=Vector(land)-root.location
    corner_block(p,m['graphite'],a-Z*.049,(1.066,1.262,.098),.16)
    corner_block(p,m['alloy'],a-Z*.109,(.99,1.20,.036),.15)
    corner_block(p,m['ash'],a-Z*.179,(.82,1.03,.131),.083)
    for d in SIDES:
        for e in SIDES:
            fastener(q,m,a+X*.429*d+Y*.391*e-Z*.127,-Z,.032)
        p.box(m['black'],a+Y*.511*d-Z*.242,(.62,.064,.187))
        p.box(m['graphite'],a+Y*.428*d-Z*.315,(.35,.15,.152))
        q.rod(m['nickel'],a+Y*.394*d-Z*.312,a+Y*.58*d-Z*.312,.082,10)
        q.rod(m['graphite'],a+Y*.58*d-Z*.312,a+Y*.594*d-Z*.312,.049,6,False)
    corner_block(p,m['satin'],(.11,0,.32),(.59,.653,.326),.071)
    corner_block(p,m['black'],(.11,0,.491),(.618,.68,.08),.08)
    corner_block(p,m['ash'],(.11,0,.544),(.549,.631,.053),.078)
    top=a-Z*.276
    foot=Vector((.1,0,.553))
    tangent=(top-foot).normalized()
    across=Y.cross(tangent).normalized()
    yaw=Matrix((across,Y,tangent)).transposed()
    def point(k,u):
        x0,y0=[(-.139,-.203),(-.139,.203),(.182,0.)][k]
        x1,y1=[(-.186,-.425),(-.186,.425),(.254,0.)][k]
        return (foot.lerp(top,u)+across*(x0+(x1-x0)*u)+Y*(y0+(y1-y0)*u))
    rings=(0.,.105,.268,.457,.645,.835,.925,1.)
    for j in range(3):
        k=(j+1)%3
        b=point(j,0)
        t=point(j,1)
        q.rod(m['alloy' if j==2 else 'ash'],b-tangent*.065,t+tangent*.109,.066 if j<2 else .079,12)
        for f,u in enumerate(rings):
            v=point(j,u)
            q.rod(m['satin'],v,point(k,u),.035 if f in (0,6,7) else .024)
            q.rod(m['graphite'],v-.052*tangent,v+.052*tangent,.092,10)
            q.rod(m['alloy'],v+.033*tangent,v+.055*tangent,.094,10)
            if f==len(rings)-1:break
            v1=point(k,rings[f+1])
            q.rod(m['satin' if j==0 else 'graphite'],v,v1,.029)
            if f in (0,6):
                q.rod(m['satin'],point(k,u),point(j,rings[f+1]),.033)
    # Thermal overwrap, crimped at the feet, charcoal replacement in the south.
    center=foot.lerp(top,.180)
    p.box(m['wrap' if i==0 else 'ash'],center,(.516,.65,.815),yaw)
    for z in (-.388,-.327,.354):
        p.box(m['black' if z<-.35 else 'tin'],center+z*tangent,(.539,.684,.044),yaw)
    # Convertor and the paired feed running up the outboard chord.
    center=foot.lerp(top,.756)+across*.094
    p.box(m['black'],center,(.51,.445,.75),yaw)
    p.box(m['pale'],center-across*.197,(.182,.49,.641),yaw)
    for k in range(4):
        p.box(m['satin'],center-across*.284+(k-1.5)*.111*tangent,(.047,.463,.049),yaw)
    for j in SIDES:
        def lead(u):return point(2,u)+Y*.122*j+across*.014
        a0=Vector((.303,.205*j,.493))
        one=bezier(a0,a0+.33*X,lead(.13)+.12*X,lead(.192),8)
        two=bezier(lead(.669),lead(.716),center-.36*tangent+Y*.113*j,center-.28*tangent+Y*.113*j,7)
        q.tube(m['graphite' if j==1 else 'wrap'],one+[lead(.644)]+two,.046,10)
        q.tube(m['rubber'],bezier(lead(.77),lead(.99)+X*.22,top+X*.113+Y*.13*j,a-Z*.17+Y*.14*j,10),.043)
        for u in (.264,.461,.64,.819):
            p.box(m['satin'],point(2,u)+across*.016,(.151,.397,.063),yaw)
    p.finish(.009)
    q.finish()

def bearing(root,m):
    """Fixed journal, exposed split races, copper rotary bus and encoder."""
    p=Parts('Drive casting',root)
    q=Parts('Slew bearing',root)
    r=Parts('Encoder and index',root)
    q.rod(m['graphite'],(0,-.352,0),(0,.352,0),.364,40)
    for s in SIDES:
        for y,rad,w,k in [(.269,.373,.081,'satin'),(.321,.38,.016,'rubber'),
                (.353,.395,.044,'alloy'),(.389,.34,.035,'black'),(.426,.309,.085,'bronze'),
                (.414,.316,.011,'nickel'),(.444,.316,.011,'nickel'),(.475,.345,.043,'satin')]:
            q.rod(m[k],(0,s*y-w/2,0),(0,s*y+w/2,0),rad,40)
        for k in range(14):
            a=(k+.37)*tau/14
            q.rod(m['satin'],(.36*cos(a),s*.374,.36*sin(a)),(.36*cos(a),s*.393,.36*sin(a)),.018,6,False)
        # Female power sockets and pockets in the drive casing.
        p.box(m['black'],(-.276,.136*s,.008),(.247,.211,.274))
        q.rod(m['alloy'],(-.394,.135*s,.016),(-.421,.135*s,.016),.079,12)
        q.rod(m['ink'],(-.411,.135*s,.016),(-.429,.135*s,.016),.058,10)
        q.rod(m['satin'],(-.42,.135*s,.016),(-.437,.135*s,.016),.034,6,False)
        for k in range(7):
            a=-2.57+k*.356
            x,z=.371*cos(a),.371*sin(a)
            r.box(m['tin' if k==2 else 'satin'],(x,.184*s,z),(.028,.068,.095),Matrix.Rotation(-a,3,'Y'))
    p.box(m['satin'],(.096,0,-.299),(.41,.335,.216))
    p.box(m['pale'],(.096,0,-.403),(.355,.295,.049))
    for j in (-1,0,1):
        r.box(m['ink'],(.085,j*.071,-.43),(.215,.042,.012))
    p.finish(.016)
    q.finish(.002)
    r.finish()
def lattice(wing,m):
    """Fold-out carbon boom. Pinned battens and handed diagonal tie wires."""
    p=Parts('Deployable mast',wing)
    q=Parts('End drums and launch locks',wing)
    corners=[Vector((0,y*.291,z*.271)) for y,z in ((1,1),(1,-1),(-1,-1),(-1,1))]
    dx=(LENGTH-.42)/MAST_SECTIONS
    for j,a in enumerate(corners):
        b=corners[(j+1)%4]
        p.rod(m['aramid' if j==0 else 'black'],a+X*.21,a+X*(LENGTH-.1),.017,8)
        for i in range(MAST_SECTIONS+1):
            v=X*(.25+i*dx)
            p.rod(m['aramid'],a+v,b+v,.013,6)
            p.box(m['black' if i%5 else 'graphite'],a+v,(.067,.048,.052))
            if i<MAST_SECTIONS:
                p.rod(m['aramid' if j==3 else 'black'],a+v+X*dx*(i%2),b+v+X*dx*(1-i%2),.009,6)
                if j in (1,3) or i<3:
                    p.rod(m['aramid'],a+v+X*dx*(1-i%2),b+v+X*dx*(i%2),.004,5)
            if i%4==1:
                p.rod(m['tin'],a+v-X*.082,a+v-X*.034,.024,6)
        # Splayed sockets at the mast head and tip.
        for x,t in ((.25,1),(LENGTH-.17,-1)):
            q.rod(m['ash'],a+X*x,a+X*(x+t*.275),.049,8)
            q.rod(m['satin'],a+X*(x+t*.231),a+X*(x+t*.302),.055,8)
            q.rod(m['graphite'],a+X*(x+t*.28),X*x+a*.714,.035,6)
    for x,r,d,k in [(.325,.419,.232,'satin'),(.465,.4,.056,'black'),(.498,.413,.034,'tin'),
                    (33.82,.422,.232,'graphite'),(33.944,.419,.039,'pale'),(33.972,.338,.042,'ash')]:
        q.rod(m[k],(x-d/2,0,0),(x+d/2,0,0),r,32)
    p.finish()
    q.finish(.003)

def cases(wing,m,i,s):
    """Bank of five removable covers, pivot saddles and roll-out jaw."""
    p=Parts('Deployment case',wing)
    q=Parts('Case fittings',wing)
    r=Parts('Recesses',wing)
    yc=s*(WIDTH/2-2.775)
    # Deep folded tray, reinforced on the pull side and open by the nip.
    corner_block(p,m['graphite'],(.045,yc,0),(.568,5.55,.355),.053)
    p.box(m['satin'],(.269,yc,.165),(.125,5.505,.053))
    p.box(m['alloy'],(-.214,yc,.163),(.101,5.44,.059))
    p.box(m['ash'],(-.201,yc,-.162),(.138,5.447,.087))
    p.box(m['black'],(.239,yc,-.168),(.202,5.536,.083))
    p.box(m['tin'],(.282,yc,-.204),(.058,5.55,.044))
    q.rod(m['satin'],(.354,s*.501,-.064),(.354,s*5.956,-.064),.068,12)
    for t in SIDES:
        p.box(m['black'],(.316,yc,.115*t),(.103,5.49,.093))
        q.rod(m['nickel'],(.362,s*.537,.091*t),(.362,s*5.932,.091*t),.031,10)
    for j in range(COVERS):
        c=1.029+j*1.099
        cover=(i,s,j) in NEW_LIDS
        corner_block(p,m['ink'],(.024,s*c,.201),(.534,1.092,.036),.057)
        corner_block(p,m['satin' if cover else 'pale'],(.024,s*c,.22),(.510,1.069,.044),.057)
        # Shallow swaged ribs in the caps and channels on the underside.
        for u in (-1,1):
            r.box(m['satin' if cover else 'ash'],(-.049,s*(c+u*.235),.24),(.225,.056,.025))
            r.box(m['satin'],(.015,s*(c+u*.38),-.182),(.36,.09,.053))
            for v in (-1,1):
                fastener(q,m,(.024+v*.197,s*(c+u*.426),.24),Z,.018)
            q.box(m['tin'],(.322,s*(c+u*.459),.148),(.064,.087,.096))
        p.box(m['ash' if cover else 'satin'],(-.237,s*c,.004),(.074,1.014,.253))
        r.box(m['ink'],(-.276,s*c,.015),(.014,.837,.132))
        for u in range(4):
            # Slightly oblique webs cast into the recess visible from the west.
            r.box(m['ash'],(-.281,s*(c+(u-1.5)*.208),.016),(.038,.047,.182),
                  Matrix.Rotation(.41*(-1)**u,3,'X'))
        q.box(m['graphite'],(-.114,s*(c-.041),.244),(.121,.188,.019))
        q.rod(m['satin'],(-.115,s*(c-.044),.253),(-.115,s*(c-.044),.27),.051,12)
        q.rod(m['ink'],(-.115,s*(c-.044),.269),(-.115,s*(c-.044),.274),.029,6,False)
        if j in (1,3,4):
            # Oblique torque stripe over two hex flats.
            r.box(m['buff'],(-.091,s*(c-.072),.276),(.111,.018,.004),Matrix.Rotation(-s*.79,3,'Z'))
        if j in (1,4):
            r.box(m['ink'],(-.043,s*(c+.359),.245),(.166,.113,.011))
            for k in range(2 if j==1 else 3):
                r.box(m['pale'],(-.091+k*.042,s*(c+.359),.254),(.018,.067,.005))
    for j in range(COVERS+1):
        y=s*min(.47+j*1.099,WIDTH*.5-.045)
        p.box(m['satin'],(-.108,y,-.003),(.38,.081,.398))
        q.rod(m['alloy'],(.358,y-.045,-.063),(.358,y+.045,-.063),.075,10)
        q.rod(m['tin'],(-.294,y,-.139),(-.294,y,.137),.021)
        fastener(r,m,(-.303,y,.003),-X,.021)
    # A root saddle above and below the first turn of the rotary bus.
    for t in SIDES:
        p.box(m['alloy'],(.052,.543*s,.213*t),(.483,.21,.115))
        p.box(m['black'],(.037,.609*s,.264*t),(.386,.177,.064))
        for x in (-.078,.146):
            fastener(q,m,(x,.61*s,.296*t),t*Z,.031)
    if i==0 and s==1:
        # Old tape still clings to the lid by the replacement cover.
        for a,b,w in [(5.047,.042,.165),(5.082,.021,.123),(5.101,.008,.067)]:
            r.box(m['wrap'],(-.041,s*a,.245),(w,b,.005),Matrix.Rotation(.11,3,'Z'))
    # An inboard and outboard web beyond each corner of the cell field.
    for y in (.526,5.939):
        p.box(m['satin'],(.309,s*y,.018),(.213,.116,.368))
        q.rod(m['nickel'],(.354,s*y,.193),(.354,s*y,-.183),.049)
        fastener(r,m,(.341,s*y,.201),Z,.031)
    p.finish(.006)
    q.finish()
    r.finish()

def protectors(wing,m,i,s):
    """Local thermal cuffs on the joints where the tray was serviced.
    The free span of aluminised cloth sits proud of the tray, pucker gathers
    against the two bound edges. Space between the cuffs stays open.
    """
    if (i,s) not in CUFFS:
        return
    y,width=CUFFS[i,s]
    rng=random.Random(SEED+125*s+400*i)
    p=Parts("Tray cuff",wing)
    band=Parts("Tray cuff clamps",wing)
    profile=[(-.009,.245),(-.06,.259),(-.12,.262),(-.185,.263),(-.235,.257),
             (-.28,.229),(-.312,.212),(-.33,.168),(-.341,.111),(-.343,.04),
             (-.344,-.036),(-.341,-.086),(-.332,-.148),(-.311,-.194),
             (-.262,-.216),(-.202,-.224),(-.11,-.232),(-.017,-.228),(.04,-.213),(.108,-.175)]
    n=14
    side='ash' if i==0 and s==1 else 'wrap' if s<0 else 'satin'
    for j,(x,z) in enumerate(profile):
        arc=Vector((x-.04,0,z)).normalized()
        for k in range(n+1):
            u=k/n
            wrink=.005*sin(22*u+.53*j)+.004*cos(43*u+.34*j)+rng.uniform(-.005,.005)
            offset=.002+.018*sin(pi*u)+wrink
            pos=Vector((x,s*(y+width*(u-.5)+.016*cos(j*.375)),z))+arc*offset
            p.v.append(pos)
            if j and k:
                a=len(p.v)-1
                b=a-(n+1)
                p.face(m['tie' if k in (1,n) else side],(b-1,b,a,a-1)[::-s])
    for k in (0,n):
        path=[p.v[j*(n+1)+k] for j in range(len(profile))]
        band.tube(m['tie'],path,.008,6)
    for k in (1,n-1):
        v=y+width*(k/n-.5)
        band.box(m['graphite'],(-.019,v*s,.252),(.083,.066,.027))
        fastener(band,m,(-.023,v*s,.265),Z,.016)
        band.box(m['satin'],(.088,v*s,-.194),(.107,.071,.043))
        fastener(band,m,(.081,v*s,-.215),-Z,.016)
    ob=p.finish()
    mod=ob.modifiers.new('SOLAR_Cuff edge','SOLIDIFY')
    mod.thickness=.003
    mod.offset=0
    band.finish()

def cap_insulator(q,m,x,y,d,tint):
    q.rod(m['satin'],(x,y,0),(x,y+d*.164,0),.047,10)
    for k in range(4):
        a,b=(y+d*(.012+.038*k),y+d*(.039+.038*k))
        q.rod(m[tint],(x,a,0),(x,b,0),.088 if k in (0,3) else .079,12)
    q.rod(m['nickel'],(x,y+d*.155,0),(x,y+d*.178,0),.058,8)

def spreader(wing,m,i,s):
    """Stiff tip crosshead, end ceramics, a thin edge tendon and take-up reel."""
    p=Parts('Tip spreader',wing)
    q=Parts('Tip insulators and tension line',wing)
    tip=LENGTH-.153
    # The two ceramic stacks sit in exposed necks outboard of the beam.
    p.box(m['ash'],(tip,s*3.222,0),(.215,5.221,.151))
    for e in SIDES:
        p.box(m['pale'],(tip+.079,s*3.215,e*.076),(.123,5.182,.069))
        p.box(m['satin'],(tip-.107,s*3.214,e*.051),(.078,5.202,.059))
    for y in (.44,.667,1.8,3.155,4.508,5.814):
        p.box(m['tin' if y<1 else 'tie'],(tip,s*y,0),(.301,.078,.24))
    p.box(m['satin'],(tip,s*.303,0),(.244,.321,.222))
    q.rod(m['graphite'],(tip,s*.40,-.112),(tip,s*.40,.116),.073,12)
    for y in (.461,5.81):
        tint='pale' if (i,s) in FADED and y>1 else 'ivory'
        cap_insulator(q,m,tip,y*s,s,tint)
    # Keep the tension member distinct from the thin foil edge.
    y=s*TENDON
    q.rod(m['tin'],(.272,y,0),(tip,y,0),.009,8)
    for x in (tip,.263):
        q.rod(m['graphite'],(x,y-.002*s,0),(x,y-.078*s,0),.096,12)
        q.rod(m['satin'],(x,y,0),(x,y-.024*s,0),.067,12)
        q.rod(m['alloy'],(x,y+.005*s,0),(x,y-.002*s,0),.035,6,False)
    # Return spring and cable stop behind the outboard ferrule.
    spring=y-s*.023
    q.rod(m['graphite'],(tip-.286,spring,0),(tip-.61,spring,0),.033,10)
    for j in range(6):
        x=tip-.3-.052*j
        q.rod(m['tin'],(x,spring,0),(x+.029,spring,0),.041,8)
    p.box(m['satin'],(tip-.105,y-s*.073,0),(.137,.154,.094))
    # Tendon ferrules bed into the long lugs.
    for x in (tip-.131,.361):
        q.rod(m['satin'],(x-.107,y,0),(x+.107,y,0),.019)
    p.finish(.005)
    q.finish()

def braid(p,m,s,i):
    """Flat woven earth strap around the outside of the race.
    One end clamped on the gearcase, the other on the rotating blanket box.
    Travel of the fixed end during the shot is below the overlap of the lug.
    """
    # Vary the set of each link without displacing its terminals.
    lift=.139+(.045 if (i,s)==(0,-1) else .019 if (i,s)==(1,1) else 0.)
    for j in range(BRAID_WIRES):
        path=[]
        for k in range(BRAID_STEPS+1):
            v=k/BRAID_STEPS
            h=sin(v*pi)
            theta=tau*(v*4+j/BRAID_WIRES)
            x=-.356+.084*v-.036*h
            z=.251-.124*v+lift*h
            path.append((x+.010*cos(theta),s*(.265+.636*v),z+.037*sin(theta)))
        p.tube(m['copper' if j%3 else 'tin'],path,.012,6)
    for y,x,z in ((.257,-.333,.25),(.908,-.275,.13)):
        p.box(m['satin'],(x+.027,s*y,z),(.139,.131,.151))
        p.box(m['bronze'],(x-.034,s*y,z),(.028,.118,.112))
        fastener(p,m,(x-.049,s*y,z),-X,.033)
    # Intermediate pad transfers the bond to the journal, clear of the split.
    p.box(m['graphite'],(-.248,s*.26,.216),(.153,.119,.157))

def saddle(q,m,u,y,z):
    """Strap follows the crown. Return flanges seated on the lid."""
    q.box(m['black'],(u,y,.26),(.131,.087,.04))
    arc=[]
    for a in range(9):
        th=a*pi/8
        arc.append(Vector((u+.049*cos(th),y,z+.049*sin(th))))
    arc.insert(0,Vector((u+.049,y,.255)))
    arc.append(Vector((u-.049,y,.255)))
    for a,b in zip(arc,arc[1:]):
        q.poly(m['tin'],[a-Y*.027,a+Y*.027,b+Y*.027,b-Y*.027])
    for j in SIDES:
        q.box(m['satin'],(u+.062*j,y,.251),(.047,.057,.018))
        q.rod(m['alloy'],(u+.072*j,y,.256),(u+.072*j,y,.273),.014,6,False)

def relief(p,m,end,s,x):
    """Moulded right-angle gland and ribbed strain relief."""
    p.rod(m['black'],(x,s*(end+.218),.232),(x,s*(end+.218),.274),.085,10,False)
    p.rod(m['nickel'],(x,s*(end+.218),.267),(x,s*(end+.218),.295),.066,12)
    p.box(m['graphite'],(x,s*(end+.182),.309),(.104,.121,.077))
    for k in range(3):
        y=s*(end+.021+k*.037)
        p.rod(m['satin' if k==0 else 'tie'],(x,y-.011,.312),(x,y+.011,.312),.049,10)

def conduits(wing,m,i,s):
    """Socket to feed lug. Two looms on each half, staggered and bolted down."""
    p=Parts('Bus looms',wing)
    q=Parts('Feed saddles',wing)
    rng=random.Random(SEED+237*i+13*s)
    for j in range(LOOMS):
        x=.044+j*.115
        end=2.21+j*2.297+rng.uniform(-.22,.22)
        first=Vector((x,s*.31,.2))
        c=Vector((x+.012,s*.789,.512-j*.064))
        last=Vector((x,s*1.396,.313))
        path=bezier(first,(x,s*.431,.473),(x-.036,s*.619,c.z),c,8)
        path+=bezier(c,(x+.025,s*1.11,c.z-.015),(x,s*1.13,.313),last,9)[1:]
        # Broad, sprung bow between the two welded saddles. No hanging catenary.
        for k in range(1,17):
            t=k/16
            path.append(Vector((x+.026*sin(t*tau),s*(1.396+t*(end-1.396)),.313+.026*sin(t*pi)**2)))
        path+=bezier(path[-1],(x,s*(end+.154),.313),(x,s*(end+.218),.304),(x,s*(end+.218),.237),5)[1:]
        p.tube(m['wrap' if j else 'rubber'],path,.043-j*.004,9)
        relief(q,m,end,s,x)
        # The inlet faces the rotating shoulder on a slanted cast boss.
        axis=(path[1]-path[0]).normalized()
        q.rod(m['satin'],first-.022*axis,first+.083*axis,.073,10)
        q.rod(m['nickel'],first+.072*axis,first+.104*axis,.067,10)
        for k in ([3,11] if not j else [2,10,24,28]):
            u=(path[k+1]-path[k-1]).normalized()
            q.rod(m['tin'],path[k]-.021*u,path[k]+.021*u,.051)
        if j==1:
            a,b=path[27],path[28]
            q.rod(m['buff'],a,b,.055,10)
            q.rod(m['nickel'],a,a.lerp(b,.195),.063)
            q.rod(m['nickel'],a.lerp(b,.93),b,.063)
        for a in ([1.421] if not j else [1.433,2.681,4.032]):
            t=(a-1.396)/(end-1.396)
            u=x+.026*sin(t*tau)
            saddle(q,m,u,s*a,.313+.026*sin(t*pi)**2)
    braid(p,m,s,i)
    p.finish()
    q.finish()

def creases(i,s,rng):
    """Residual accordion set in a tensioned, weightless sheet."""
    h=[0]+[WARP.get((i,s,j),rng.uniform(.003,.011)*(-1)**j) for j in range(1,BAYS)]+[0]
    phase=[rng.random()*tau for k in h]
    bow=[rng.uniform(.002,.009)*(-1)**j for j in range(BAYS)]
    def profile(j,y):
        t=(y-INNER)/(OUTER-INNER)
        return h[j]*(.98+.39*sin(tau*t+phase[j])+.16*cos(6*pi*t+phase[j]))
    def vertex(j,u,y,d=0):
        z=profile(j,y)*(1-u)+profile(j+1,y)*u
        z+=bow[j]*sin(pi*u)*(.5+.7*sin(y*2.3+phase[j]))
        return Vector((FIRST+(j+u)*PITCH,s*y,z+d))
    return vertex

def film_field(p,m,vertex,s):
    """Shared vertices at folds. Cells sit in a bound edge on both sides."""
    for i in range(BAYS*U_STEPS+1):
        j=min(i//U_STEPS,BAYS-1)
        u=i/U_STEPS-j
        k=len(p.v)
        for v in range(V_STEPS+1):
            p.v.append(vertex(j,u,INNER+v*(OUTER-INNER)/V_STEPS))
        if i:
            for v in range(V_STEPS):
                a=k+v
                b=a-(V_STEPS+1)
                p.face(m['cell'],(b,a,a+1,b+1)[::s])
    # Thickness at the two ends and a nickel jaw below each pull tape.
    for x,t in ((FIRST,-1),(LAST,1)):
        p.box(m['film'],(x+t*.022,s*(INNER+OUTER)*.5,-.004),(.047,OUTER-INNER,.008))
        p.box(m['copper'],(x+t*.035,s*(INNER+OUTER)*.5,.001),(.018,OUTER-INNER,.011))
        for k in range(STRINGS):
            y=s*(INNER+(k+.5)*8*STEP)
            p.box(m['satin'],(x+t*.059,y,-.009),(.085,.238,.033))
            p.box(m['tin'],(x+t*.066,y,.013),(.054,.123,.026))

def edge_binding(p,m,vertex,i,s):
    """Folded hem, joint tongues projecting in pairs and outboard cable slides."""
    rng=random.Random(SEED+7*i+3*s)
    for j in range(BAYS):
        for y,t in ((INNER,-1),(OUTER,1)):
            for u in range(U_STEPS+1):
                a=vertex(j,u/U_STEPS,y)
                b=a+Y*(t*s*.025)
                if u:
                    p.poly(m['bronze'],(a,b,e,c)[::t*s])
                    p.poly(m['film'],(c-Z*.012,e-Z*.012,b-Z*.012,a-Z*.012)[::t*s])
                    p.poly(m['copper'],(e,b,b-Z*.012,e-Z*.012)[::t*s])
                c,e=a,b
        for k in range(EDGE_LINKS):
            u=(.5+k)/EDGE_LINKS
            pt=vertex(j,u,OUTER+.009)
            new=(i,s,j) in NEW_LINKS and k==1
            wt=rng.uniform(.211,.237)
            # Every metal tongue bends to its own cable slide, including
            # the five buckled folds. Both ends remain in their sockets.
            toe=Vector((pt.x,s*TENDON,0))
            t=(toe-pt).normalized()
            tilt=Matrix.Rotation(rng.uniform(-.012,.012),3,'Y')
            frame=Matrix((X,s*t,s*X.cross(t))).transposed()
            p.box(m['tin' if new else 'bronze'],(pt+toe)*.5,(wt,(toe-pt).length+.005,.013),frame@tilt)
            b=pt.x
            p.rod(m['alloy' if new else 'tie'],(b-.071,s*TENDON,0),(b+.068,s*TENDON,0),.016,6)
        # Small guide fingers along the inboard edge.
        a=vertex(j,.5,INNER-.031)
        p.box(m['buff' if j%4 else 'satin'],a,(.154,.042,.016))

def contacts(p,m,vertex,i,s):
    """Printed bus crossing each hinge in short reinforced straps."""
    for j in range(BAYS):
        for k in range(STRINGS):
            y=INNER+(k+.5)*8*STEP
            dull=(i,s,j,k) in FAILED_TABS
            pos=vertex(j,0,y)
            w=.15 if k%2 else .115
            p.box(m['film' if not dull else 'black'],pos,(.042,w,.014))
            if dull:continue
            # Layered foil with a tiny pinch on the contact. The two narrow
            # amber hinge lines stay exposed on either side of the contact.
            p.box(m['copper'],pos+Z*.008,(.029,w*.73,.008))
            for a in SIDES:
                # Stamped, rolled contact pads. Slight tilt about Y leaves
                # a dark gap between them through the bright hinge.
                pad=pos+Vector((0,a*w*.24,.013))
                p.box(m['nickel'],pad,(.020,.018,.006),Matrix.Rotation(.095*a,3,'Y'))
        if (i,s,j) in NEW_LINKS:
            a=vertex(j,.375,OUTER)
            p.box(m['ash'],a,(.195,.081,.027))
            p.box(m['ink'],a+Z*.017,(.059,.075,.011))

def repair(p,m,vertex):
    """An angled patch on the open corner and overlap where the splice was sealed."""
    def tape(mat,pts,d):
        p.poly(m[mat],[vertex(0,x/PITCH,OUTER-y,d) for x,y in pts][::-1])
    tape('film',[(0,.018),(.329,.018),(.311,.164),(.128,.549),(.0,.524)],.006)
    tape('patch',[(.02,0),(.225,.011),(.29,.101),(.105,.499),(.017,.483)],.008)
    tape('bronze',[(.279,.079),(.307,.094),(.105,.522),(.086,.511)],.009)
    tape('tie',[(.0,.488),(.119,.488),(.137,.524),(.014,.531)],.012)
    for x,y in ((.083,.404),(.143,.303),(.124,.26)):
        p.rod(m['bronze'],vertex(0,x/PITCH,OUTER-y,.009),vertex(0,x/PITCH,OUTER-y,.017),.015,8)

def blanket(wing,m,i,s):
    tag='North ' if s>0 else 'South '
    vertex=creases(i,s,random.Random(SEED+10*i+s))
    p=Parts(tag+'silicon field',wing)
    film_field(p,m,vertex,s)
    p.finish()
    t=Parts(tag+'binding and slides',wing)
    edge_binding(t,m,vertex,i,s)
    t.finish()
    b=Parts(tag+'hinge straps',wing)
    contacts(b,m,vertex,i,s)
    if (i,s)==PATCH: repair(b,m,vertex)
    b.finish()

def track(wing):
    """Track only the true XZ drift of the Sun, about the bearing's Y axis."""
    with base.timeline():
        for g in (1,337):
            d=base.sun_dir(g)
            wing.rotation_euler.y=-base.WING_ANGLE if g==1 else -math.atan2(d.x,-d.z)
            wing.keyframe_insert(data_path='rotation_euler',index=1,frame=g)
    for curve in wing.animation_data.action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation='LINEAR'

def build():
    col=bpy.data.collections.new('SOLAR')
    bpy.context.scene.collection.children.link(col)
    m=stock()
    for i,(root,land) in enumerate(zip(base.WING_ROOTS,base.SOLAR_LANDS)):
        baseplate=empty(col,('South','North')[i],root)
        boom(baseplate,land,m,i)
        bearing(baseplate,m)
        wing=empty(col,('S_','N_')[i]+'Tracker',(0,0,0),baseplate)
        track(wing)
        lattice(wing,m)
        for s in SIDES:
            cases(wing,m,i,s)
            protectors(wing,m,i,s)
            spreader(wing,m,i,s)
            blanket(wing,m,i,s)
            conduits(wing,m,i,s)
