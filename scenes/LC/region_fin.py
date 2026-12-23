"""S-IC • fairing B. All dimensions in the radial frame of SV.Fairing.B.

Keep the shared objects, their names, parents and local transforms. The replacement
mesh datablocks are made in the fairing frame, then expressed in the original
object bases. This is important for the two paint masks and the clipped spar.
"""
import math, random
from math import sin, cos, pi, tau, sqrt, radians
import bpy
from mathutils import Vector
import base as b
import shared as s
import assets

SEED = 50602
SIDES = (-1, 1)
RIVETS = 44
SOCKETS = 12
DARK_HEADS = (2, 9, 16, 30, 37)
COVERS = 2
RETAINERS = 6
KEEPERS = 18
HALOS = (1, 5, 10)
STREAKS = 4
DROPS = 2
SCUFFS = 3
PETALS = 18
BANDS = (4.135, 5.46, 9.19)
TIP_HEADS = 6
RETURN_PIN_Z = (4.249, 4.474, 4.698, 4.923)
RETURN_PINS = 8
STRAP_AZ = tuple(j*angle for j in SIDES for angle in (.276,.886,1.314))
CLIP_Z = (4.256,4.836,5.359)
SHELL_N = 160
# Four skins. The B stays on one unbroken sheet.
GRAIN = (-4.5, 2.8, -.75, 5.4)
JOINTS = (7.285, 7.818, 8.915)
P, Q, R, S = b.FIN_PROFILE
TX, TZ = Q[0], Q[2]
PX, PY, PZ = b.B_PATCH
SPAN = TX - S[0]
M = (S[2]-R[2])/SPAN
KNUCKLE = 5.39
CAP = .194
PAINT = .00020
INK_INSET = .030
B_WIDTH, B_HEIGHT = .426, .658
AXIS = s.SV_F1_RING
PROFILE = ((4.10,2.44),(4.18,2.44),(5.51,2.121),
           (9.32,1.25),(11.77,.655),(12.,.53),(12.09,.417))
NAME = 'FIN_'

def mix(x, y, u):
    return x + (y-x)*u

def span(a,b0,n):
    return [mix(a,b0,i/n) for i in range(n+1)]

def cowl_r(z):
    for (z1,r1),(z2,r2) in zip(PROFILE,PROFILE[1:]):
        if z <= z2:
            return mix(r1,r2,(z-z1)/(z2-z1))
    return PROFILE[-1][1]

def cowl(a,z,d=0):
    r = cowl_r(z)+d
    return AXIS+r*cos(a),r*sin(a),z

def lead(x):
    return R[2] + (TX-x)*M

def main_t(x,z):
    # Thickness at the paint datum, taper aft to the break at the thermal strip.
    return abs(PY) - 2*PAINT - .0056*(x-PX) - .0078*(z-PZ)

def tip_t(x):
    return mix(S[1],R[1],(x-S[0])/SPAN)

def thick(x,z):
    if z <= KNUCKLE:
        tail = mix(P[1],Q[1],(x-P[0])/(TX-P[0]))
        return mix(tail,main_t(x,KNUCKLE),(z-TZ)/(KNUCKLE-TZ))
    h = lead(x)
    if z > h - CAP:
        return mix(tip_t(x),main_t(x,h-CAP),(h-z)/CAP)
    return main_t(x,z)

def leaf(j,x,z,d=0):
    return (x,j*(thick(x,z)+d),z)

def root_at(z):
    x = AXIS+cowl_r(z)
    for i in range(3):
        x = AXIS+sqrt(cowl_r(z)**2-thick(x,z)**2)
    return x

def shared_parts(root, label):
    prefix = 'SV.' + label
    return sorted([ob for ob in root.children if ob.name == prefix or
                   ob.name.startswith(prefix+'.')], key=lambda ob: ob.name)

def side_obj(root,label,j):
    return next(o for o in shared_parts(root,label) if o.location.y*j > 0)

class Sheet:
    """A batch of curved or flat skins with shared edges inside each loft."""
    def __init__(self):
        self.verts=[]
        self.faces=[]
        self.indices=[]
        self.materials=[]
        self.smooth=[]

    def face(self, inds, mat, flip=False, smooth=False):
        self.faces.append(tuple(reversed(inds)) if flip else tuple(inds))
        if mat not in self.materials:
            self.materials.append(mat)
        self.indices.append(self.materials.index(mat))
        self.smooth.append(smooth)

    def poly(self, pts, mat, flip=False):
        k=len(self.verts)
        self.verts.extend(pts)
        self.face(range(k,len(self.verts)),mat,flip)

    def loft(self, rows, mat, flip=False, smooth=False, loop=False):
        """rows run along the first tangent, row-to-row is the second."""
        n=len(rows[0])
        for i,row in enumerate(rows):
            idx=len(self.verts)
            self.verts.extend(row)
            if not i: continue
            for k in range(n if loop else n-1):
                a=idx+k
                c=idx+(k+1)%n
                material=mat(i-1,k) if callable(mat) else mat
                self.face((a-n,c-n,c,a),material,flip,smooth)

    def finish(self, label, obj=None, bevel=0):
        key=NAME+label
        me=bpy.data.meshes.new(key)
        if obj is None:
            obj=bpy.data.objects.new(key,me)
            COL.objects.link(obj)
            obj.parent=ROOT
            verts=self.verts
        else:
            # Do not edit a shared box/cylinder used by the other three fins.
            inv=obj.matrix_basis.inverted()
            verts=[inv @ Vector(v) for v in self.verts]
            obj.data=me
            obj.modifiers.clear()
        me.from_pydata(verts,[],self.faces)
        for m in self.materials: me.materials.append(m)
        me.polygons.foreach_set('material_index',self.indices)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        if bevel:
            mod=obj.modifiers.new(NAME+'broken edges','BEVEL')
            mod.width=bevel
            mod.limit_method='ANGLE'
            mod.angle_limit=.49
            mod.segments=3
            mod.harden_normals=True
        return obj

def rolled_stock(mat,angle,rough,scale=3.28,spread=1.0,axial=False,bottom=False):
    """One photographed mill finish, with a different cut for each panel.
    Use the coarse burnishing and the fine lay at different amplitudes.
    Refer to B's own space even when two different fittings touch."""
    nt=mat.node_tree
    link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=x,y
        return n
    tc=node('TexCoord',-1640,120)
    tc.object=ROOT
    tilt=node('VectorRotate',-1450,160)
    tilt.rotation_type='X_AXIS'
    tilt.inputs['Angle'].default_value=0. if bottom else -pi/2
    link(tc.outputs['Object'], tilt.inputs['Vector'])
    uv=node('Mapping',-1225,170)
    if mat.name.endswith('Spar closure'):
        yz=node('VectorRotate',-1460,-182)
        yz.rotation_type='Y_AXIS'
        yz.inputs['Angle'].default_value=-pi/2
        link(tilt.outputs[0],yz.inputs['Vector'])
        link(yz.outputs[0],uv.inputs['Vector'])
    else:
        link(tilt.outputs[0],uv.inputs['Vector'])
    uv.inputs['Scale'].default_value=(1/scale,1/scale,1/scale)
    uv.inputs['Location'].default_value=(.171*angle+.18,.484*angle+.12,0)
    uv.inputs['Rotation'].default_value=(0,0,radians(angle))
    tex=node('TexImage',-985,135)
    tex.image=MILL
    link(uv.outputs[0],tex.inputs[0])
    # Broad directional variation from the mill. Low amplitude so it
    # doesn't turn into stringers in the streak of light under the B.
    stretch=node('VectorMath',-1020,454)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(5.5,31.,1.)
    link(uv.outputs[0],stretch.inputs[0])
    n=node('TexNoise',-805,480)
    n.inputs['Scale'].default_value=1.38
    n.inputs['Detail'].default_value=4.2
    n.inputs['Roughness'].default_value=.54
    link(stretch.outputs[0],n.inputs['Vector'])
    finish=node('MixRGB',-591,201)
    finish.inputs[0].default_value=.365
    link(tex.outputs[0],finish.inputs[1])
    link(n.outputs[0],finish.inputs[2])
    albedo=node('MixRGB',-312,412)
    c=tuple(mat.diffuse_color)[:3]
    albedo.inputs[1].default_value=tuple(.425*v for v in c)+(1.,)
    albedo.inputs[2].default_value=tuple(1.602*v for v in c)+(1.,)
    link(finish.outputs[0],albedo.inputs[0])
    link(albedo.outputs[0],bs.inputs['Base Color'])
    remap=node('MapRange',-273,140)
    for i,x in enumerate((.25,.72,rough-.093*spread,rough+.093*spread),1):
        remap.inputs[i].default_value=x
    link(finish.outputs[0],remap.inputs[0])
    link(remap.outputs[0],bs.inputs['Roughness'])
    bump=node('Bump',-258,-188)
    bump.inputs['Distance'].default_value=.00021
    bump.inputs['Strength'].default_value=.34
    link(tex.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    bs.inputs['Anisotropic'].default_value=.47
    tangent=node('VectorTransform',-580,-220)
    tangent.convert_from='OBJECT'
    tangent.convert_to='WORLD'
    tangent.vector_type='VECTOR'
    tangent.inputs[0].default_value=(0,0,1) if axial else (cos(radians(angle)),0,-sin(radians(angle)))
    if bottom:
        tangent.inputs[0].default_value=(0,1,0)
    link(tangent.outputs[0],bs.inputs['Tangent'])
    return mat

def materials():
    global MILL
    MILL=bpy.data.images.load(assets.path('acg_metal009','rough'),check_existing=False)
    MILL.name=NAME+'Brushed stock roughness'
    MILL.colorspace_settings.name='Non-Color'
    MILL.pack()
    k=s._Kit(NAME+'B')
    mat=k.mat
    m={}
    for i,(ang,col,rgh) in enumerate(zip(GRAIN,('92918F','929499','939392','908F90'),(.398,.352,.38,.388))):
        m[i]=rolled_stock(mat('Titanium %d'%i,col,.89,rgh),ang,rgh)
    m['nose']=rolled_stock(mat('Formed chisel','90918E',.9,.36),32.5,.395,2.55,.84)
    m['trailing']=rolled_stock(mat('Aft wrap','B5B2AA',.90,.305),89.1,.34,2.74,.86)
    m['under']=rolled_stock(mat('Aft bend','9A9890',.87,.358),89.1,.358,2.74,.74,bottom=True)
    m['side']=rolled_stock(mat('Tangent web','776D65',.76,.428),87.5,.428,2.71,.76)
    m['hem']=rolled_stock(mat('Polished leading hem','A6A8A7',.87,.355),32.5,.365,3.65,.66,True)
    m['trim']=mat('Lip','BCBEBB',.87,.311,noise=32,bump=.00017)
    m['hem trim']=rolled_stock(mat('Folded angle','B5B5AF',.86,.342),.17,.324,2.107,1.31,bottom=True)
    m['root']=mat('Root fairing','8B8983',.82,.42,noise=9,bump=.00055)
    m['dark']=mat('Expansion line','494544',.52,.5,noise=15,bump=.00022)
    m['seam']=mat('Brushed lap','777773',.72,.42,noise=23,bump=.00024)
    m['gasket']=mat('Silicone','242329',.05,.58,noise=30,bump=.00028)
    m['primer']=mat('Mask',s.PORCELAIN,.05,.46,noise=38,bump=.00018)
    m['mark']=mat('Carbon B',s.CARBON,.005,.54,noise=23,bump=.00011)
    m['mark'].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.15
    m['bolt']=mat('Titanium heads','A3A6A3',.88,.37,noise=46,bump=.00010)
    m['dipped']=mat('Phosphate heads','635F57',.71,.44,noise=30,bump=.00023)
    m['seal']=mat('Thermal boot','665F57',.79,.405,noise=14,bump=.00079)
    m['black']=mat('Black fairing',s.CARBON,.065,.484,noise=19,bump=.00036)
    m['white']=mat('Enamel fairing',s.PORCELAIN,.09,.41,noise=12,bump=.00038)
    m['rubbed']=mat('Hand burnish','242429',.18,.358,noise=19,bump=.00031)
    # Local hand polish in the graphite on the cover only.
    nt=m['rubbed'].node_tree
    smear=nt.nodes.new('ShaderNodeMixRGB')
    smear.location=(-214,450)
    smear.inputs[1].default_value=s._rgba('111216')
    smear.inputs[2].default_value=s._rgba('393536')
    nt.links.new(next(n for n in nt.nodes if n.type=='TEX_NOISE').outputs[0],smear.inputs[0])
    nt.links.new(smear.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color'])
    m['stay']=mat('Stay','948F84',.81,.354,noise=17,bump=.00042)
    m['sink']=mat('Dished countersinks','3F3B38',.52,.55,noise=45,bump=.00027)
    m['straw']=mat('Temper at welds','846D4B',.79,.37,noise=46,bump=.00024)
    m['cold']=mat('Cool drawn steel','A5A6A6',.84,.31,noise=38,bump=.00015)
    m['spring']=mat('Tinned spring steel','878883',.87,.315,noise=25,bump=.0003)
    m['mouth']=mat('Ablative plug','141318',.015,.71,noise=24,bump=.00056)
    m['scratch']=mat('Abraded titanium','99989A',.89,.48,noise=52,bump=.00017)
    m['touch']=mat('Second pass','A3A49F',.78,.414,noise=30,bump=.00017)
    m['water']=mat('Condensate','EEF6FF',0,.074)
    w=m['water'].node_tree.nodes.get('Principled BSDF')
    w.inputs['IOR'].default_value=1.333
    w.inputs['Transmission Weight'].default_value=.98
    nt=m['water'].node_tree
    loss=nt.nodes.new('ShaderNodeVolumeAbsorption')
    loss.location=(-80,-470)
    loss.inputs['Color'].default_value=(.58,.82,.98,1.)
    loss.inputs['Density'].default_value=.77
    nt.links.new(loss.outputs[0],nt.nodes['Material Output'].inputs['Volume'])
    m['closure']=rolled_stock(mat('Spar closure','8F908D',.71,.43),86.6,.393,2.61,1.15,True)
    m['heat']=mat('Radiant shield','726759',.75,.49,noise=28,bump=.00066)
    m['petal']=mat('Heat panel','6C6151',.70,.43,noise=23,bump=.00075)
    m['lap']=mat('Shield overlap','837B70',.8,.42,noise=21,bump=.00042)
    # Low contrast spray density. Keep the black dry in the firelight.
    for name,amp in (('primer',.082),('mark',.118)):
        nt=m[name].node_tree
        pigment=nt.nodes.new('ShaderNodeMixRGB')
        pigment.location=(-366,393)
        col=tuple(m[name].diffuse_color)[:3]
        pigment.inputs[1].default_value=tuple(v*(1-amp) for v in col)+(1.,)
        pigment.inputs[2].default_value=tuple(v*(1+amp) for v in col)+(1.,)
        nt.links.new(next(n for n in nt.nodes if n.type=='TEX_NOISE').outputs[0],pigment.inputs[0])
        nt.links.new(pigment.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color'])
    return m


def tip_plate(sheet):
    """Nest the closure in the end face. The outside edge still terminates
    at TX, even on the nearly end-on view in the opening shot."""
    def perimeter(dx,d):
        levels=(TZ+d,KNUCKLE,R[2]-CAP,R[2]-d)
        l=[(TX-dx,-thick(TX,h)+d,h) for h in levels]
        r=[(TX-dx, thick(TX,h)-d,h) for h in levels]
        return [l[0]]+r+l[:0:-1]
    rings=[perimeter(dx*.001,d*.001) for dx,d in
           ((0,0),(0,4),(1,6),(3.8,7.9),(4.,10.4),(3.4,11.3),(2.1,13.2))]
    sheet.loft(rings,lambda k,i: MAT['dark' if k in (2,3) else 'trim' if k==0 else 'root'],loop=True)
    # Two flush stepped joints in the end web. Their returns die into
    # the lip. Coat the wrap and the cap end separately from the web.
    web=rings[-1]
    for i,key in enumerate(('stay','closure','seam')):
        a,b0,c,d=((0,1,2,7),(7,2,3,6),(6,3,4,5))[i]
        sheet.poly([web[k] for k in (a,b0,c,d)],MAT[key])
    for z in (KNUCKLE,R[2]-CAP):
        sheet.loft([[(TX-dx,j*(thick(TX,z+dz)-.010),z+dz) for j in SIDES] for dz,dx in
                    ((-.008,.0029),(-.004,.0003),(.003,.0003),(.007,.0031))],
                   lambda k,i:MAT['sink' if k==1 else 'trim'])
    # Service plugs placed in pairs either side of the heel joint.
    bolts=Sheet()
    rng=random.Random(SEED+32)
    for i in range(TIP_HEADS):
        h=(5.013,5.309,5.487,5.993,6.106,6.291)[i]
        y=(.039 if h<6.1 else 0.)*(-1 if i%2 else 1)
        p=(TX-.0021,y,h)
        n=(1,0,0)
        u=rng.uniform(0.,pi)
        revolved(bolts,p,n,[(.015,-.0005),(.014,.0004),(.0125,.00045),(.011,.00165),(.009,.0019)],
                lambda k,l: MAT['dark' if k<2 else 'bolt'],segments=16,turn=u)
        bolts.poly([(TX-.00009,y+c*cos(u)-d*sin(u),h+c*sin(u)+d*cos(u)) for c,d in
                    ((-.0068,-.0016),(.0068,-.0016),(.0068,.0016),(-.0068,.0016))],MAT['dark'])
    # Seat the two halves of the tip cover against a formed ring. The
    # socket is shallow and does not protrude beyond the tip datum.
    p=(TX-.0021,.0004,5.781)
    revolved(bolts,p,(1,0,0),[(.043,-.0003),(.040,.00064),(.038,.00067),
        (.036,.0014),(.033,.00175),(.029,.00175),(.026,.00089),(.023,.00062),
        (.016,.00058),(.014,.00148),(.010,.0016)],
        lambda k,i: MAT[('sink','gasket','seam','trim','stay','trim','sink',
                        'gasket','dipped','bolt','dipped')[k]],28)
    bolts.finish('End plate plugs')

def blade():
    """Retain the four profile corners. Narrow, triangular folded leading edge."""
    skin=Sheet()
    cols=(S[0],*JOINTS,TX)
    for j in SIDES:
        rows=[]
        for loc in ('trailing','break','fold','top'):
            row=[]
            for i,x in enumerate(cols):
                if not i and loc=='trailing': x=P[0]
                if not i and loc=='break': x=mix(P[0],S[0],(KNUCKLE-TZ)/(S[2]-TZ))
                if not i and loc=='fold': x=S[0]+CAP*(P[0]-S[0])/(S[2]-TZ-M*(P[0]-S[0]))
                z={'trailing':TZ,'break':KNUCKLE,'fold':lead(x)-CAP,'top':lead(x)}[loc]
                row.append(leaf(j,x,z))
            rows.append(row)
        skin.loft(rows,lambda i,k: [MAT['root'],MAT[k],MAT['nose']][i],j>0)
        if j<0:
            minus=rows
    # The two long returns and clipped tip.
    skin.loft([minus[0],rows[0]],MAT['root'],True)
    skin.loft([minus[-1],rows[-1]],MAT['nose'])
    tip_plate(skin)
    skin.loft([[v[0] for v in rr] for rr in (minus,rows)],MAT['root'])
    obj=skin.finish('Titanium blade',shared_parts(ROOT,'Fin.B')[0],.0018)
    # Share loop vertices across the folds, leaving a manifold for the edge radius.
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000003)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def counter_insets(mesh):
    """Keep the outside of the shared B. Give its three horizontal strokes
    an even .115 m width, so the 90-degree shutter can still resolve them.
    Identify the two closed inside contours from the boundary of the fill."""
    from collections import Counter
    counts=Counter(e for p in mesh.polygons for e in p.edge_keys)
    rings=[]
    for (a,b0),count in counts.items():
        if count!=1: continue
        members={a,b0}
        for idx in range(len(rings)-1,-1,-1):
            if rings[idx] & members:
                members.update(rings.pop(idx))
        rings.append(members)
    if len(rings)!=3: return {}
    # The outside contour has the full cap height.
    def height(i): return mesh.vertices[i].co.y
    outside=max(rings,key=lambda r:max(map(height,r))-min(map(height,r)))
    offsets={}
    for ring in rings:
        if ring is outside: continue
        lo,hi=min(map(height,ring)),max(map(height,ring))
        high=(lo+hi) > min(map(height,outside))+max(map(height,outside))
        for i in ring:
            along=(height(i)-lo)/(hi-lo)
            offsets[i]=INK_INSET*((.5 if high else 1)-1.5*along)
    return offsets

def insignia():
    """Two sprayed masks. Trace the original type at high resolution and bed
    the resulting outlines directly onto the pitched sheet in the shared rig."""
    w,_,h=b.FIN_PANEL
    # Evaluate the two native B curves in one pass over the dependency graph.
    glyphs=[o for o in shared_parts(ROOT,'Letter') if o.type=='FONT']
    if glyphs:
        for o in glyphs: o.data.resolution_u=32
        with bpy.context.temp_override(object=glyphs[0],active_object=glyphs[0],
                selected_objects=glyphs,selected_editable_objects=glyphs):
            bpy.ops.object.convert(target='MESH')
    for j in SIDES:
        p=side_obj(ROOT,'ID patch',j)
        patch=Sheet()
        mask=[]
        rng=random.Random(SEED+19*j)
        corners=((-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2))
        for (x0,z0),(x1,z1) in zip(corners,corners[1:]+corners[:1]):
            err=0
            for v in range(128):
                t=v/128
                err=err*.80+rng.uniform(-.00185,.00185)
                x=PX+mix(x0,x1,t)+(z1-z0)*err
                z=PZ+mix(z0,z1,t)-(x1-x0)*err
                # Local spots of dry spray caught under the tape. Pull
                # in only the edge of the mask, leaving the character solid.
                for centre,extent in ((.108,.004),(.72,.009),(.754,.004)):
                    peel=max(0,1-abs(t-centre-.06*(x0+z0))/.013)**1.35
                    x-=(z1-z0)*extent*peel
                    z+=(x1-x0)*extent*peel
                mask.append(leaf(j,x,z,PAINT))
        patch.poly(mask,MAT['primer'],j>0)
        patch.finish('Porcelain mask',p)
        o=side_obj(ROOT,'Letter',j)
        me=o.data
        me.name=NAME+'Carbon B'
        inset=counter_insets(me)
        me.materials.clear()
        me.materials.append(MAT['mark'])
        lo,hi=[tuple(op(v.co[k] for v in me.vertices) for k in (0,1)) for op in (min,max)]
        inv=o.matrix_basis.inverted()
        for v in me.vertices:
            u,t=[(v.co[k]-lo[k])/(hi[k]-lo[k])-.5 for k in (0,1)]
            z=PZ+t*B_HEIGHT+inset.get(v.index,0.)
            v.co=inv @ Vector(leaf(j,PX-j*u*B_WIDTH,z,2*PAINT))
        me.update()

# From the horizontal knuckle, down the face, to the return under the blade.
# Last two points lie on the flat underface. Stock is about 2.5 mm thick.
AFT_BEND = ((KNUCKLE-.004,-.003),(KNUCKLE-.006,.001),(KNUCKLE-.012,.003),
            (TZ+.018,.003),(TZ+.009,.003),(TZ+.005,.00225),
            (TZ+.00195,.00090),(TZ-.00055,-.0016),(TZ-.0020,-.0054),
            (TZ-.0025,-.009),(TZ-.0025,-.017))

def aft_section(x):
    row=[leaf(-1,x,z,d) for z,d in AFT_BEND]
    return row+[(u,-v,w) for u,v,w in row[::-1]]

def strips():
    wrap=Sheet()
    # A single U section. Continue the grain under the blade, where the
    # S1 port sees the return almost end on, lit up from below.
    xs=span(6.60,TX-.009,22)
    bend=len(AFT_BEND)
    sections=[aft_section(x) for x in xs]
    # Turn into the blade before the narrow end plate. The centre of
    # the web curves up first, then the edges bed just inside the skin.
    for dx,nip in ((.006,.00022),(.004,.00155),(.003,.0046)):
        row=[]
        for u,v,z in aft_section(TX-dx):
            y=v-math.copysign(nip,v)
            rise=nip*min(1.,max(0.,(TZ+.010-z)/.010))
            row.append((u,y,z+rise))
        sections.append(row)
    wrap.loft(list(zip(*sections)),
              lambda i,k: MAT['under' if bend-2<=i<=bend else 'trailing'],True,True)
    for j in SIDES:
        # Narrow cap folded over each face of the chisel.
        cap=Sheet()
        xs=span(S[0]+.013,TX-.005,32)
        cap.loft([[leaf(j,x,lead(x)-dz,d) for x in xs] for dz,d in
                   ((.068,-.002),(.063,.0024),(.059,.004),(.052,.004),
                    (.016,.004),(.010,.0036),(.005,.0023),(.002,-.0007),(.0004,-.006))],
                  lambda k,i:MAT['seam' if k in (0,1) else 'trim' if k==2 else 'hem'],j>0,True)
        cap.finish('Spar edge',side_obj(ROOT,'Spar',j))
        join=Sheet()
        join.loft([[leaf(j,x,KNUCKLE+dz,d) for x in (6.605,TX-.002)] for dz,d in
                   ((-.013,-.003),(-.010,.003),(-.004,.005),(.004,.005),(.009,.002),(.012,-.003))],
                  lambda k,i: MAT['dark' if k==2 else 'trim'],j>0)
        join.finish('Edge lap',side_obj(ROOT,'Edge join',j))
    wrap.finish('Thermal trailing fold',shared_parts(ROOT,'Trailing strip')[0])

def seams():
    lines=Sheet()
    # Follow the side joints under the leading corner of the aft wrap.
    lip=((-.006,-.001),(-.0034,.0017),(.0034,.0017),(.006,-.001))
    for x in JOINTS:
        rows=[]
        for u,d in lip:
            row=[]
            for i,(px,py,pz) in enumerate(aft_section(x+u)):
                depth=min(i,2*len(AFT_BEND)-1-i)
                if depth<2: continue
                a=(0,0,0,0,.03,.24,.53,.95,1.35,pi/2,pi/2)[depth]
                row.append((px,py+math.copysign(1,py)*d*cos(a),pz-d*sin(a)))
            rows.append(row)
        lines.loft(list(zip(*rows)),lambda _,i: MAT['sink' if i==1 else 'trim'],True)
    for j in SIDES:
        for x in JOINTS:
            lines.loft([[leaf(j,x+u,z,d) for u,d in lip] for z in (KNUCKLE+.010,lead(x)-CAP)],
                       lambda _,i: MAT['sink' if i==1 else 'trim'],j>0)
        # The chordwise seam turns at the spar web. Roll the sheet up
        # to it over a narrow strip of sealant, bedding behind the fillet.
        for xa,xb,h in ((6.802,TX-.006,5.607),(6.38,7.285,7.423)):
            lines.loft([[leaf(j,x,h+u,d) for x in (xa,xb)] for u,d in
                     ((-.006,-.002),(-.003,.0023),(.002,.0023),(.006,-.001))],
                      lambda i,_: MAT['dark' if i==1 else 'trim'],j>0)
        lines.loft([[leaf(j,x,lead(x)-CAP+u,d) for x in (6.28,TX-.006)]
                    for u,d in ((-.006,-.001),(-.003,.0016),(.001,.0016),(.004,-.001))],
                   lambda i,_: MAT['seam' if i==1 else 'trim'],j>0)
    lines.finish('Butt seams')
    fasten_blade()

def blade_points():
    """Pneumatic flush heads. Increased spacing on the inner diagonal,
    shorter pitch on the double lap at the outer spar. Some heads pass
    under the factory paint and are visible only as small indentations."""
    rng=random.Random(SEED+660)
    def row(p,q,pitch,r,d=0,low=False):
        x,z=p
        dx,dz=q[0]-x,q[1]-z
        steps=max(1,round(math.hypot(dx,dz)/pitch))
        for t in span(0,1,steps):
            yield (x+t*dx+rng.uniform(-.0014,.0014),z+t*dz+rng.uniform(-.001,.001),
                   rng.uniform(.88,1.11)*r,d,low)
    for off in (-.037,.037):
        for k,x in enumerate(JOINTS):
            u=x+off
            if k!=1 or off<0:
                yield from row((u,5.67),(u,lead(u)-.287),.126 if k==0 else .103,.0088)
            yield from row((u,4.974),(u,5.244),.094,.0085,.003)
    for x in (PX-.312,PX+.312):
        yield from row((x,5.676),(x,6.671),.082,.0078,0,True)
    for u,h,x in ((6.971,5.568,9.507),(6.652,7.381,7.21),(6.974,4.945,9.453)):
        yield from row((u,h),(x,h),.112,.0086,.003 if h<KNUCKLE else 0)
    for p,q in ((6.418,7.16),(7.42,7.708),(7.9,8.776),(9.064,9.53)):
        yield from row((p,lead(p)-CAP-.038),(q,lead(q)-CAP-.038),.103,.0074)
    yield from row((9.518,5.679),(9.518,6.131),.119,.0085)

def fasten_blade():
    # Dimpled and driven heads on the port face. The steep incidence on
    # the other face is obscured in every close shot.
    rng=random.Random(SEED+553)
    batch=Sheet()
    for k,(x,z,r,d,low) in enumerate(blade_points()):
        if low: continue
        j=-1
        p=leaf(j,x,z,d)
        n=(-(thick(x+.001,z)-thick(x-.001,z))*500,j,-(thick(x,z+.001)-thick(x,z-.001))*500)
        m=MAT['stay' if rng.random()<.64 else 'bolt']
        revolved(batch,p,n,[(r*1.18,-.0012),(r,.00049),(r*.72,.0006),(r*.52,.00143)],
            lambda q,_:MAT['dark' if q<2 else 'trim'] if q<3 else m,8,rng.random())
    batch.finish('Spar and sheet fasteners')

def blade_finish():
    """One continuous surface treatment registered to metal AND paint.
    Sheet edges darken in the seam. The gun's pressure under a fastener
    survives both passes through the mask. The material remains quiet
    across most of the width of each sheet."""
    import numpy as np
    nx,ny=1792,1792
    x0,x1,z0,z1=6.,9.615,4.862,8.649
    x=np.linspace(x0,x1,nx,dtype='f')[None,:]
    z=np.linspace(z0,z1,ny,dtype='f')[:,None]
    sample=mottling(489,nx,ny)
    roller=sample(14,23)
    passes=sample(59,94)
    lay=sample(11,448)
    wiped=sample(144,19)
    shade=.453+.075*roller+.059*lay+.049*passes+.037*wiped
    polish=.55+.113*roller+.087*lay+.090*passes+.038*wiped
    height=.49+.094*sample(10,14)+.038*sample(28,32)+.012*passes
    # A faint reflection change across the press bend and the shift of
    # direction of the mill lines at the diagonal leading edge.
    diagonal=lead(x)-CAP-z
    dx=np.minimum.reduce([abs(x-q) for q in JOINTS])
    dz=abs(z-5.607)
    hip=abs(z-KNUCKLE)
    relief=np.minimum(np.minimum(dx,dz),np.minimum(abs(diagonal),hip))
    burnish=np.exp(-(relief/.021)**2)
    root=AXIS+2.121-(z-5.51)*.229
    shadow=np.exp(-((x-root-.116)/.097)**2)
    pigment=np.exp(-(relief/.0056)**2)
    polish+=.14*burnish-.38*pigment-.24*shadow
    shade+=.042*burnish-.45*pigment-.215*shadow
    height+=.134*burnish-.14*pigment
    polish-=.131*(z<5.607)*(z>KNUCKLE)
    shade-=.092*(z<5.607)*(z>KNUCKLE)
    # Heat wrap. The last roll and the damp lower edge are smoother.
    y=z-TZ
    edge=np.exp(-((y-.046-.014*wiped)/.084)**2)
    brush=sample(371,6)
    shade+=(.107*brush+.052*wiped)*(z<KNUCKLE)-.156*edge
    polish+=(.157*brush-.12*lay)*(z<KNUCKLE)+.186*edge
    height+=.035*brush*(z<KNUCKLE)
    # Three groups of fine skid marks as the panel slides into place.
    for u,h,reach,slope in ((7.066,6.991,.184,-.225),(7.637,5.622,-.159,.226),(9.006,5.531,.179,.146)):
        sl=slice(round((u-x0-.228)*nx/(x1-x0)),round((u-x0+.228)*nx/(x1-x0)))
        f=(x[:,sl]-u)/reach
        mark=np.exp(-((z-h-slope*(x[:,sl]-u)+.003*passes[:,sl])/.024)**2)
        mark*=np.exp(-((f-.47)/.47)**4)
        polish[:,sl]+=.36*mark
        shade[:,sl]+=.16*mark
    # Light lacquering and drying marks below the mask. Leave the
    # counters clear of all wear, except the same very fine mill lay.
    for u,h,l,w in ((7.971,5.794,.168,.017),(8.031,5.794,.093,.012),
                    (8.523,5.793,.115,.036),(8.587,5.788,.261,.011),
                    (7.319,5.354,.408,.034),(8.902,5.355,.341,.024)):
        c=round((u-x0)*nx/(x1-x0))
        sl=slice(c-56,c+57)
        d=(x[:,sl]-u+.003*wiped[:,sl]+.0021*passes[:,sl]-.013*(h-z))/w
        wet=np.exp(-(d*d))*np.clip(1-(h-z)/l,0,1)**.72*np.clip((h-z)/.018,0,1)
        shade[:,sl]-=wet*(.184+.053*wiped[:,sl])
        polish[:,sl]+=.36*wet
    for k,(a,b0,r,d,low) in enumerate(blade_points()):
        cx=round((a-x0)*nx/(x1-x0))
        cy=round((b0-z0)*ny/(z1-z0))
        xs=slice(cx-23,cx+24)
        zs=slice(cy-23,cy+24)
        u=x[:,xs]-a
        v=z[zs]-b0
        dist=np.sqrt(u**2+v**2)/r
        press=np.exp(-((dist-.88)/.44)**2)
        washer=np.exp(-((dist-1.19)/.78)**2)
        clear=np.exp(-((dist-2.07)/.63)**2)
        shade[zs,xs]-=.29*press+.081*washer-.056*clear
        polish[zs,xs]-=.35*washer-.17*clear
        height[zs,xs]-=.141*press+.064*washer-.036*clear
    sheet=packed_field('Driven sheet and masked enamel',shade,polish,height)
    subjects=[shared_parts(ROOT,'Fin.B')[0],shared_parts(ROOT,'Trailing strip')[0]]
    for j in SIDES: subjects.extend([side_obj(ROOT,'ID patch',j),side_obj(ROOT,'Letter',j)])
    for obj in subjects:
        def sheet_uv(v):
            p=obj.matrix_basis@v
            return (p.x-x0)/(x1-x0),(p.z-z0)/(z1-z0)
        skin_map(obj,'Fabrication layout',sheet_uv)
    for i in range(4):
        over_finish(MAT[i],sheet,('484139','C2C2BA'),(.60,.212),.0043,.46,.65)
    over_finish(MAT['nose'],sheet,('5E5B54','C1C0BD'),(.55,.265),.003,.51,.64)
    over_finish(MAT['trailing'],sheet,('544535','C5C4BE'),(.563,.209),.0038,.54,.63)
    over_finish(MAT['primer'],sheet,('B5AF96','FFFDF2'),(.61,.29),.0035,.52,.63)
    over_finish(MAT['mark'],sheet,('111014','222123'),(.61,.40),.002,.24,.45)

def packed_field(label,*channels):
    import numpy as np
    h,w=channels[0].shape
    im=bpy.data.images.new(NAME+label,width=w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    rgba=np.ones((h,w,4),dtype='f')
    for i,a in enumerate(channels): rgba[:,:,i]=a
    np.clip(rgba,0.,1.,out=rgba)
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im

def mottling(seed,nx,ny):
    """Return a sampler for smoothed, elongated patches of mill finish."""
    import numpy as np
    rng=np.random.default_rng(SEED+seed)
    def sample(n,m):
        t=np.arange(nx,dtype='f')*(n/nx)
        u=np.arange(ny,dtype='f')[:,None]*(m/ny)
        grid=rng.uniform(-1,1,size=(m+1,n+1)).astype('f')
        a,c=t.astype('i'),u.astype('i')
        t-=a
        u-=c
        t*=t*(3-2*t)
        u*=u*(3-2*u)
        vx=grid[:,a]*(1-t)+t*grid[:,a+1]
        return (vx[c[:,0]]*(1-u)+vx[c[:,0]+1]*u).astype('f')
    return sample

def skin_map(ob,name,coord):
    me=ob.data
    uv=me.uv_layers.new(name=NAME+name)
    pairs=[coord(v.co) for v in me.vertices]
    uv.data.foreach_set('uv',[k for l in me.loops for k in pairs[l.vertex_index]])

def over_finish(mat,tex,tones,gloss,relief,tint=.55,amount=.66):
    # R pigment, G abrasion / moisture, B imprint in the sprayed finish.
    # Bump and colour sit over the grain of the original mill stock.
    nt=mat.node_tree
    link=nt.links.new
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=x,y
        return n
    bs=nt.nodes['Principled BSDF']
    im=node('TexImage',-1472,1075)
    im.image=tex
    im.extension='EXTEND'
    sep=node('SeparateColor',-1205,1003)
    link(im.outputs[0],sep.inputs[0])
    pigment=node('MixRGB',-1005,1192)
    for i,c in enumerate(tones):
        pigment.inputs[1+i].default_value=s._rgba(c)
    link(sep.outputs[0],pigment.inputs[0])
    rough=node('MapRange',-987,831)
    rough.inputs[3].default_value=gloss[0]
    rough.inputs[4].default_value=gloss[1]
    link(sep.outputs[1],rough.inputs[0])
    for i,(socket,n,weight) in enumerate((('Base Color',pigment,tint),('Roughness',rough,amount))):
        pin=bs.inputs[socket]
        ov=node('MixRGB',-128,865-280*i)
        if pin.links:
            link(pin.links[0].from_socket,ov.inputs[1])
        else: ov.inputs[1].default_value=mat.diffuse_color
        ov.inputs[0].default_value=weight
        link(n.outputs[0],ov.inputs[2])
        link(ov.outputs[0],pin)
    b0=node('Bump',-65,-495)
    b0.inputs['Strength'].default_value=.73
    b0.inputs['Distance'].default_value=relief
    link(bs.inputs['Normal'].links[0].from_socket,b0.inputs['Normal'])
    link(sep.outputs[2],b0.inputs['Height'])
    link(b0.outputs[0],bs.inputs['Normal'])

def shroud_finish(obj):
    """The painted cone above the boot. Wipe the enamel around access
    screws and let thin washes of condensate gather below the joints."""
    import numpy as np
    nx,ny=1536,1536
    sample=mottling(193,nx,ny)
    a=np.linspace(-pi/2,pi/2,nx,dtype='f')[None,:]
    z=np.linspace(5.51,12.09,ny,dtype='f')[:,None]
    rad=np.array([cowl_r(float(v)) for v in z[:,0]],dtype='f')[:,None]
    joint=(a/pi*16+.5)%1-.5
    dist=joint*rad*pi/16
    separate=np.minimum(15,((a/pi+.5)*16).astype(int))
    sheets=np.array([.04,-.07,.08,.028,-.022,.06,-.05,.07,.035,-.05,
                    .027,.05,-.043,.067,-.055,.03],dtype='f')[separate]
    broad=sample(23,16)
    hand=sample(89,105)
    grain=sample(586,142)
    wet=sample(275,16)
    satin=.47+sheets+.09*broad+.042*wet+.033*hand
    prep=.51+sheets+.11*broad+.06*hand+.12*wet+.063*grain
    height=.52+.10*broad+.075*hand+.036*grain
    # Soft depressions at the staked laps under the paint. The isolated
    # glints come from local normal changes, not light-coloured pin dots.
    d=np.abs(dist)
    az=np.floor(a/pi*16+.5)
    pitch=((z+.003*az-.039)% .104)-.052
    at=np.exp(-((dist-.028)/.0088)**2-(pitch/.0088)**2)
    bed=np.exp(-((dist-.028)/.016)**2-(pitch/.014)**2)
    height+=.43*at-.39*bed
    prep+=.14*at-.34*bed
    satin+=.096*at-.14*bed
    w=np.exp(-(d/.017)**2)
    satin-=.205*w
    prep+=.19*np.exp(-((d-.012)/.034)**2)-.29*w
    for seam in (5.51,7.733,9.19):
        dr=z-seam
        y=np.exp(-(dr/.047)**2)
        prep-=.28*y
        satin-=(.18+.08*wet)*y
    for a0,h,l,w in ((-1.38,9.14,1.28,.033),(-1.081,7.72,1.53,.045),(-.922,6.11,.51,.014),
                       (-.802,6.08,.44,.021),(-.718,9.14,1.64,.055),(-.50,7.72,1.32,.021),
                       (-.36,9.14,.82,.038),(.31,9.13,1.06,.056),(.743,6.63,.83,.025)):
        k=slice(max(0,round((.5+a0/pi)*nx)-75),min(nx,round((.5+a0/pi)*nx)+75))
        d=((a[:,k]-a0)*rad+.007*broad[:,k]+.003*hand[:,k]+.006*wet[:,k])/w
        tail=np.maximum(0,1-(h-z)/l)**2*np.clip((h-z)*24,0,1)
        clean=tail*(np.exp(-d**2)+.48*np.exp(-((d-1.59)/.40)**2))
        satin[:,k]+=(.32+.09*hand[:,k])*clean
        prep[:,k]+=.58*clean
    # A gloved hand has buffed the area about the hatch.
    x=(a+4.5*pi/16)*rad
    t=z-6.24
    wipe=np.exp(-((x-.05)/.232)**4-((t+.03)/.255)**4)*(.73+.27*hand)
    prep+=.32*wipe
    satin+=.11*wipe
    im=packed_field('Lacquer and wash',satin,prep,height)
    skin_map(obj,'Fairing lay',lambda v:(math.atan2(v.y,v.x-AXIS)/pi+.5,(v.z-5.51)/6.58))
    for i,m in enumerate(obj.data.materials):
        # Only the cone has this unwrapping. Keep the saddles painted.
        dark=m==MAT['black']
        coat=m.copy()
        coat.name=NAME+('Washed carbon' if dark else 'Washed ivory')
        obj.data.materials[i]=coat
        over_finish(coat,im,('06070A','292A2E') if dark else ('BCB9B0','FAF8ED'),
                  (.67,.27) if dark else (.58,.25),.0016,.68 if dark else .40,.77)

def cowl_paint(side):
    return MAT['black' if side<0 else 'white']

# Springback in the long steel leaves between the fixed hoop and the
# rolled rim. Pin the displacement to zero about every cut and stay.
# Azimuth and height are in the unrolled local frame, independent of travel.
def crown(a,z):
    if z<=4.18 or z>=5.415: return 0.
    pitch=pi/16
    idx=math.floor(a/pitch)
    t=a/pitch-idx
    clear=min([min(t,1-t)*pitch*cowl_r(z)]+[abs(a-u)*cowl_r(z) for u in STRAP_AZ])
    bed=min(1.,max(0.,(clear-.05)/.10))
    w=(z-4.18)/1.235
    run=sin(pi*w)
    carry=sin(pi*t)
    return .00265*carry*bed*run*(.71*cos(idx*8.19+9.2*w+2*t)
        +.55*cos(idx*15.35+3.7*w-3.1*t)+.39*cos(idx*2.18+t*6.5+w*16.7))

def boot_pins():
    """The first and last land of each gore and the longitudinal splices.
    Put the two rows at break joints on opposite sides of the shear web."""
    rng=random.Random(SEED+165)
    pitch=pi/16
    for i in range(-8,8):
        a=(i+.5)*pitch
        for z in (4.218,5.382):
            for j in (-1,1):
                yield (a+j*.034+rng.uniform(-.0006,.0006),
                       z+rng.uniform(-.002,.002),rng.uniform(.010,.0125),False)
        if i in (-8,0): continue
        pair=i in (-5,-2,2,5)
        for j in ((-1,1) if pair else (-1 if i>0 else 1,)):
            for k in range(8):
                z=mix(4.253,5.343,k/7)+rng.uniform(-.0022,.0022)
                theta=i*pitch+(j*.029+rng.uniform(-.0015,.0015))/cowl_r(z)
                yield theta,z,rng.uniform(.011,.0138) if pair else rng.uniform(.0095,.0118),pair

def boot_hardware():
    buttons=Sheet()
    rng=random.Random(SEED+182)
    for i,(a,z,r,join) in enumerate(boot_pins()):
        # An enlarged staked ring at four removable split lines. The seat
        # extends into the cone so even the sunlit tangent has solid contact.
        p=cowl(a,z,.0001)
        top=MAT['dipped' if i in (27,65,92,113,121) else 'cold' if join else 'seam']
        revolved(buttons,p,normal(a,z),[(r*1.18,-.0017),(r*1.05,.00065),
            (r*.74,.00065),(r*.58,.0028 if join else .00195)],
            lambda k,l: MAT['sink'] if k<2 else MAT['trim'] if k==2 else top,9,rng.random())
    buttons.finish('Skirt flush head seats')

def shell():
    """Mate the lower cone and the black/white sectors on a common circle.
    A slight return on the longitudinal gores catches the sun at the tangent."""
    lower,upper,*rings=shared_parts(ROOT,'Engine cowl')
    thermal=MAT['seal']
    for aft,obj,levels in (
            (True,lower,(4.11,4.13,4.18,*span(4.223,5.382,13),5.415,5.469,5.51)),
            (False,upper,(5.51,5.59,6.7,7.88,9.19,9.32,10.7,11.77,12.,12.09))):
        skin=Sheet()
        # Millimetre rolled relief, closed to a dark valley at each splice.
        for i in range(16):
            a=-pi/2+i*pi/16
            pitch=pi/16
            side=-1 if i<8 else 1
            m=thermal if aft else cowl_paint(side)
            relief=1.0 if aft else .52
            row=[]
            for z in levels:
                r=cowl_r(z)
                w=min(.016/r,pitch*.135)
                az=[(0,-.0015),(.18*w,.0005),(.39*w,.0038),(w,.0019)]
                az+= [(u,0) for u in span(max(1.15*w,pitch*.17),min(pitch-1.15*w,.83*pitch),7)]
                az+= [(pitch-w,.0001),(pitch-.44*w,.0015),
                      (pitch-.16*w,.0003),(pitch,-.0015)]
                row.append([cowl(a+u,z,h*relief+(crown(a+u,z) if aft else 0)) for u,h in az])
            skin.loft(row,lambda _,k: MAT['dark'] if aft and k==0 else m,smooth=True)
        skin.finish('Aft heat boot' if aft else 'Tapered shell',obj)
        if aft:
            boot_staining(obj)
            boot_hardware()
        else:
            shroud_finish(obj)
            inspection_lands()

    for h,o in zip(BANDS,rings):
        band=Sheet()
        th=span(-pi/2,pi/2,SHELL_N)
        # Preserve the circular three-piece clamp locations. The overlapping
        # returns sit into the cone so the lip cannot throw a floating shadow.
        curve=((-34,-4),(-31,4),(-27,9),(-23,10),(-19,6),(-14,5),
               (17,5),(20,7),(25,8),(29,6),(33,2),(35,-4))
        if h==BANDS[0]:
            curve=((-25,-3),(-22,11),(-16,14),(-12,13),(-8,7),
                   (18,7),(23,13),(27,13),(31,9),(34,-2))
        rows=[]
        for dz,d in curve:
            z=h+dz*.001
            row=[cowl(a,z,d*.001) for a in th]
            if h<5.51:
                # The two lower clamps continue round the tangent and
                # finish at a turned-under end just short of the inboard rail.
                r=cowl_r(z)
                if h<5:
                    tab=[(4.134+x,r+d*.001*gain,z) for x,gain in
                         ((0,-.20),(.004,.65),(.010,1.),(.024,1.))]
                else:
                    # The shared thrust ring has a 5.075 m outer radius.
                    # Tuck the joint just 2 mm into the ring at each height.
                    rad=r+d*.001
                    end=sqrt(5.073**2-rad**2)
                    tab=[(end,rad,z)]
                row=[(x,-y,z0) for x,y,z0 in tab]+row+tab[::-1]
            rows.append(row)
        band.loft(rows,lambda i,k: MAT['trim' if i in (1,2,7,8) else 'root'],smooth=True)
        band.finish('Cowl clamp',o)
    # Four gaskets. The seam below the skirt and the upper weather joint
    # vary slightly in width over the length of the hand-laid bead.
    seals=Sheet()
    for i,(h,w,dr) in enumerate(((4.175,.016,.004),(5.419,.012,.0047),
                                  (5.506,.021,.0045),(9.145,.012,.0027))):
        rng=random.Random(SEED+333*i)
        for u in [-1,1]:
            t=span(0,pi/2,SHELL_N//2)
            wid=[]
            local=1.
            for a in t:
                local=(local-1)*.79+1+rng.uniform(-.15,.15)
                wid.append(local if i in (0,2) else 1)
            seals.loft([[cowl(a*u,h+d*w*s,dr*gain) for a,s in zip(t,wid)]
                        for d,gain in ((-.49,-.5),(-.37,.82),(-.24,1),(.25,.94),(.48,-.5))],
                       MAT['gasket'],u<0,True)
    seals.finish('Rolled seals')
    for plate in shared_parts(ROOT,'Side plate'):
        j=-1 if plate.data.vertices[0].co.y < 0 else 1
        tangent=Sheet()
        tangent.loft([[(x,j*cowl_r(z),z) for x in (4.10,AXIS)] for z in
                     (4.13,4.18,5.125,5.51)],MAT['side'],j>0)
        # For a short distance above the flange the half cone still
        # clears the wall. Close that last crescent, bedding 3 mm into it.
        wall=b.DIAM*.5-.005
        top=5.51+(2.121-sqrt(wall**2-AXIS**2))*(9.32-5.51)/(2.121-1.25)
        tangent.loft([[(sqrt(wall**2-cowl_r(z)**2),j*cowl_r(z),z),
                       (AXIS,j*cowl_r(z),z)] for z in span(5.51,top-.004,11)],cowl_paint(j),j>0)
        tangent.loft([[(x0,j*(cowl_r(z)-d),z) for x0,d in
                      ((4.098,.045),(4.093,.010),(4.095,.002),(4.102,-.003),(4.139,-.001),(4.144,.004))]
                     for z in (4.13,4.18,5.125,5.51)],MAT['root'],j>0,True)
        # The flat return used to hang beyond the circular skirt as a
        # single bright edge. Fold its foot across the little crescent
        # to the heat disc, and turn over into the back of the flange.
        close=[]
        for x in span(4.097,AXIS,14):
            rad=sqrt(2.412**2-(x-AXIS)**2)
            close.append([(x,j*rr,z) for rr,z in
                ((rad-.004,4.127),(rad,4.116),(rad+.009,4.114),
                 (2.433,4.114),(2.44,4.119),(2.442,4.135))])
        tangent.loft(close,lambda i,k: MAT['lap' if k<3 else 'root'],j<0,True)
        tangent.poly(close[0],MAT['dark'],j>0)
        tangent.finish('Cowl tangent',plate)

def inspection_lands():
    """Rolled shear lap interrupted at the root spar. Two small flush
    service closures in the black sector and narrow phosphate rings."""
    joints,plates,buttons=Sheet(),Sheet(),Sheet()
    rng=random.Random(SEED+115)
    for j in SIDES:
        for i,(lo,hi) in enumerate(((.164,.59),(.59,1.161),(1.161,pi/2))):
            a=span(lo+.001,hi-.001,30)
            z=7.733+.001*(i-1)
            joints.loft([[cowl(j*t,z+v,d) for t in a] for v,d in
                     ((-.021,-.001),(-.018,.003),(-.011,.004),(.002,.004),
                      (.005,.001),(.011,.003),(.014,-.002))],
                     lambda k,l:MAT['sink'] if k==3 else MAT['seam'] if k==1 else cowl_paint(j),j<0)
            for sign in SIDES:
                t=j*(lo+.021 if sign<0 else hi-.021)
                revolved(buttons,cowl(t,z-.006,.004),normal(t,z),[(.011,-.002),(.01,.002),(.009,.004)],
                         lambda k,l:MAT['sink'] if k==0 else MAT['stay'],10)
    for az,h,w,l,n in ((-.484,6.491,.166,.215,6),(-1.281,7.265,.217,.242,8)):
        def q(x,z,d):return cowl(az+x/cowl_r(h+z),h+z,d)
        uv=span(0,tau,32)[:-1]
        rows=[]
        for r,d in ((1.09,-.001),(1.06,.003),(1.,.004),(.94,.004),
                     (.9,.009),(.87,.011),(.61,.011),(.57,.006),(.54,.006),(.39,.006),(.1,.006)):
            rows.append([q(.5*w*r*cos(t),.5*l*r*sin(t),d) for t in uv])
        plates.loft(rows,lambda k,_:MAT['gasket' if k<3 else 'seam' if k in (3,6) else
                                    'black' if k in (4,5) else 'rubbed'],loop=True,smooth=True)
        plates.poly(rows[-1],MAT['rubbed'])
        for k in range(n):
            a=(k+.5)*tau/n
            x,z=.375*w*cos(a),.375*l*sin(a)
            revolved(buttons,q(x,z,.011),normal(az+x/cowl_r(h+z),h+z),
                [(.010,-.002),(.009,.002),(.007,.003),(.003,.003),(.002,.001)],
                lambda k,_:MAT['dipped' if k==0 else 'cold' if k in (1,2) else 'gasket'],9,rng.random())
    joints.finish('Shell lap returns')
    plates.finish('Captive service plugs')
    buttons.finish('Quarter turn buttons')

def tangent_fastening():
    # Flush lock pins through the aft tangents. Keep the field open for
    # the hard shadow of the thrust ring sweeping across the joint in S3.
    clips,heads=Sheet(),Sheet()
    assert len(SIDES)*len(RETURN_PIN_Z)==RETURN_PINS
    for j in SIDES:
        def p(x,z,d):
            return (x,j*(cowl_r(z)+d),z)
        clips.loft([[p(x,z,d) for x,d in
                    ((4.137,-.002),(4.141,.003),(4.146,.005),(4.154,.004),
                     (4.192,.004),(4.197,.003),(4.201,-.001))]
                    for z in (4.18,4.204,5.064,5.079)],
                   lambda _,i: MAT['dark' if i in (0,5) else 'stay'],j>0,True)
        for z in RETURN_PIN_Z:
            revolved(heads,p(4.169,z,.004),normal(j*pi/2,z),
                     [(.013,-.001),(.011,.0009),(.009,.001),(.007,.003),(.006,.0034)],
                     lambda k,_: MAT['dark' if k<2 else 'trim' if k==2 else 'bolt'],14)
    clips.finish('Tangent lap rails')
    heads.finish('Tangent pins')


def fired_steel():
    """The inner and outer bearing surfaces keep discoloured tongues and
    radial rubs. Bake the recesses at the contact points of the joint,
    preserving the soft broad reflection of the fire between them."""
    import numpy as np
    w,h=2304,208
    rng=np.random.default_rng(SEED+487)
    x=np.arange(w,dtype='f')[None,:]/w
    r=np.linspace(1.34,2.425,h,dtype='f')[:,None]
    a=x*PETALS
    u=(a-.5)%1.
    lateral=((u+.5)%1-.5)*tau*r/PETALS
    # Filter a few coarse fields, periodic in the circumferential direction.
    def roll(n,m):
        y=np.arange(h,dtype='f')[:,None]*m/h
        t=(x*n).astype(int)
        v=y.astype(int)
        du=(x*n-t)
        dv=(y-v)
        weights=rng.uniform(-1.,1.,size=(m+1,n))
        k=(t+1)%n
        bot=weights[v,t]*(1-du)+weights[v,k]*du
        top=weights[v+1,t]*(1-du)+weights[v+1,k]*du
        return (bot+(top-bot)*dv).astype('f')
    lay, scale, rub, grit=roll(217,7),roll(95,16),roll(48,28),roll(1670,175)
    rim=np.minimum(r-1.492,2.290-r)
    d=np.abs(lateral)
    dust=.39*np.exp(-(rim/.064)**2)+.29*np.exp(-((d-.021)/.041)**2)
    dust+=.58*np.exp(-((rim-.02)/.013)**2)+.27*np.exp(-((d-.032)/.009)**2)
    dust+=.17*np.exp(-((rim-.098)/.013)**2)
    dust+=.31*np.exp(-((d-.067)/.017)**2)*np.exp(-((rim-.127)/.028)**2)
    heat=(.16+.24*rub+.21*scale+.19*lay)*np.exp(-((rim-.081)/.19)**2)
    gloss=.57+.132*lay+.105*rub+.095*scale+.079*grit-.29*dust
    dust*=1.+.17*scale+.46*grit
    maps=np.stack([dust,gloss,heat,np.ones_like(dust)],axis=-1)
    tex=bpy.data.images.new(NAME+'Shield fold tarnish',width=w,height=h,alpha=False)
    tex.colorspace_settings.name='Non-Color'
    tex.pixels.foreach_set(np.clip(maps,0,1).astype('f').ravel())
    tex.update()
    tex.pack()
    for key,lo,hi,rough in (('petal','493C31','7D715F',.437),('heat','53483C','958977',.49)):
        nt=MAT[key].node_tree
        link=nt.links.new
        def node(kind,a,b):
            v=nt.nodes.new('ShaderNode'+kind)
            v.location=(a,b)
            return v
        bs=nt.nodes['Principled BSDF']
        sample=node('TexImage',-1420,604)
        sample.image=tex
        sep=node('SeparateColor',-1110,577)
        link(sample.outputs[0],sep.inputs[0])
        base=node('MixRGB',-902,698)
        base.inputs[1].default_value=s._rgba(lo)
        base.inputs[2].default_value=s._rgba(hi)
        link(sep.outputs[1],base.inputs[0])
        for k,c in ((2,'914E2B'),(0,'251F20')):
            lay=node('MixRGB',-420-115*k,610)
            link(base.outputs[0],lay.inputs[1])
            lay.inputs[2].default_value=s._rgba(c)
            link(sep.outputs[k],lay.inputs[0])
            base=lay
        link(base.outputs[0],bs.inputs['Base Color'])
        m=node('MapRange',-418,316)
        m.inputs[3].default_value=rough+.19
        m.inputs[4].default_value=rough-.19
        link(sep.outputs[1],m.inputs[0])
        link(m.outputs[0],bs.inputs['Roughness'])
        b0=node('Bump',-205,-375)
        b0.inputs['Distance'].default_value=.0009
        b0.inputs['Strength'].default_value=.34
        link(bs.inputs['Normal'].links[0].from_socket,b0.inputs['Normal'])
        link(sep.outputs[1],b0.inputs['Height'])
        link(b0.outputs[0],bs.inputs['Normal'])

def shield_pins():
    """Pairs of low profile captive nuts on the outer disc. Heads protrude
    10 to 12 mm from the face, entirely above the gimbal seal at Z4.11."""
    anchors=Sheet()
    rng=random.Random(SEED+388)
    for i in range(PETALS):
        az=(i+.5)*tau/PETALS
        for j in SIDES:
            for r in (1.614,2.163):
                a=az+(j*.067+rng.uniform(-.002,.002))/r
                p=(AXIS+r*cos(a),r*sin(a),4.125)
                size=rng.uniform(.017,.020) if r<2 else rng.uniform(.0215,.023)
                revolved(anchors,p,(0,0,-1),[(size*1.21,-.0015),(size*1.17,.002),
                    (size*.96,.0041),(size*.77,.0042)],
                    lambda q,k: MAT['sink' if q==0 else 'lap' if q==1 else 'straw'],
                    segments=10,cap=False)
                revolved(anchors,p,(0,0,-1),[(size*.83,.004),(size*.81,.010),(size*.70,.0114)],
                    lambda q,k: MAT['sink' if q==0 else 'trim' if q==1 else 'dipped'],
                    segments=6,turn=rng.random())
    anchors.finish('Disc anchor pairs')

def disc():
    """Profile the 18 existing expansion joints and the disc above Z4.11.
    Keep the inboard returns below that datum intact for BELLS."""
    base=shared_parts(ROOT,'Engine seal')[0]
    disk=shared_parts(base,'Thermal disc')[0]
    # Retain the continuous, solid thermal shield. Split the exposed face
    # into radial gores with small changes in the angles of their lay.
    lo=disk.location.z-.03
    hi=disk.location.z+.03
    sectors=Sheet()
    m0,m1,m2=MAT['heat'],MAT['petal'],MAT['lap']
    def polar(r,t,z):
        return (r*cos(t),r*sin(t),z)
    rng=random.Random(SEED+84)
    coordinates=[]
    for i in range(PETALS):
        a=(i+.5)*tau/PETALS
        u=span(a,a+tau/PETALS,14)
        variation=rng.uniform(-.0016,.0017)
        finish=m1 if i in (0,2,7,10,12,16) else m0
        row=[]
        for r,dz in ((1.34,0),(1.458,0),(1.466,-.0031),(1.486,-.003),
                     (1.508,0),(1.545,.0003),(1.559,-.002),(1.567,-.004),
                     (1.577,-.004),(1.596,.0001),(1.722,.0006),(1.91,variation),
                     (2.127,.0001),(2.179,.0001),(2.204,-.0039),(2.225,-.004),
                     (2.237,-.0012),(2.264,.001),(2.274,-.003),(2.31,-.003),(2.425,0)):
            row.append([polar(r,t,lo+dz+(.0013*cos(21*t+i*2.61+r*9)
                       if 1.631<r<2.14 else 0.)) for t in u])
            coordinates.extend([(t/tau,(r-1.34)/1.085) for t in u])
        sectors.loft(row,lambda h,_: m2 if h in (1,2,7,14,18) else finish,smooth=True)
    full=[(i+.5*14)*tau/(PETALS*14) for i in range(PETALS*14)]
    sectors.poly([polar(1.34,t,lo) for t in full],m0,True)
    sectors.loft([[polar(2.425,t,z) for t in full] for z in (lo,hi)],m2,smooth=True,loop=True)
    sectors.poly([polar(2.425,t,hi) for t in full],m2)
    sectors.finish('Thermal disc',disk)
    uv=disk.data.uv_layers.new(name=NAME+'Stamped sectors')
    coordinates.extend([(.012,.035)]*(len(disk.data.vertices)-len(coordinates)))
    uv.data.foreach_set('uv',[v for l in disk.data.loops for v in coordinates[l.vertex_index]])
    fired_steel()
    shield_pins()
    # Re-form one common joint in engine-seal coordinates. Reuse that
    # profile with each factory basis, as all have +Z running radially.
    joints=shared_parts(base,'Expansion seam')
    assert len(joints)==PETALS
    first=joints[0]
    phi=math.atan2(first.location.y,first.location.x)
    def seat(r,w,z):
        return (r*cos(phi)-w*sin(phi),r*sin(phi)+w*cos(phi),z)
    # One channel with two small returns and a recessed dark break. Heights
    # here are relative to Engine seal, at 4.111 m above the nozzle exit.
    cross=((-30,17),(-27,9),(-24,8),(-18,8),(-14,4),(-12,2),
           (-6,2),(-4,7),(4,7),(6,2),(12,2),(14,4),(18,8),(25,8),(29,16))
    joint=Sheet()
    joint.loft([[seat(r,w*.001,h*.001) for w,h in cross] for r in (1.441,2.339)],
               lambda h,k: MAT['dark' if k==7 else 'lap' if k in (2,12) else 'root'])
    for end in (1.525,2.205):
        for side in SIDES:
            revolved(joint,seat(end,.021*side,.008),(0,0,-1),
                     [(.0075,-.0008),(.007,.001),(.0062,.0014),(.0047,.0037)],
                     lambda k,_: MAT['seam'] if k<2 else MAT['bolt'],10)
    joint.finish('Radial expansion joint',first)
    for o in joints[1:]: o.data=first.data
    rim=Sheet()
    rim.loft([[(AXIS+r*cos(a),r*sin(a),z) for a in span(-pi/2,pi/2,SHELL_N)]
               for r,z in ((2.39,4.114),(2.424,4.114),(2.433,4.116),
                           (2.439,4.119),(2.444,4.126),(2.442,4.144))],
              lambda i,k: MAT['lap' if i==0 else 'hem trim'],smooth=True)
    rim.finish('Folded thermal skirt')
    split_locks()

def split_locks():
    """Two joint tensioners, a fixed lug and a sliding lug capturing one
    short tangential draw bolt. Fastener heads sit just inside the straps."""
    shoes,bolts=Sheet(),Sheet()
    for h,a in ((4.149,-.545),(5.458,-.984),(4.149,.538),(5.458,.229)):
        def seat(u,v,d):
            z=h+v
            return cowl(a+u/cowl_r(z),z,d)
        for sign in SIDES:
            # Trumpet the outer corners of each bed into the fixed lug.
            lip=[]
            for z,ch in ((.004,.0),(.010,.001),(.014,.003),(.016,.007)):
                lip.append([seat(.081*sign+u,v,z)
                  for u,v in rounded(.106-2*ch,.074-2*ch,.014-ch,3)])
            shoes.loft(lip,lambda k,l:MAT['sink' if k==0 else 'spring'],loop=True,smooth=True)
            shoes.poly(lip[-1],MAT['stay'])
            base=[]
            for z,w,thick in ((.012,.033,.029),(.018,.032,.026),(.026,.028,.022),
                               (.046,.025,.021),(.053,.021,.015),(.055,.019,.013)):
                base.append([seat(sign*.045+u,v,z) for u,v in rounded(thick*2,w*2,.007,2)])
            shoes.loft(base,lambda k,l:MAT['root' if k in (0,2) else 'cold'],loop=True,smooth=True)
            shoes.poly(base[-1],MAT['seam'])
            for offset in (-.017,.017):
                revolved(bolts,seat(.107*sign,offset,.016),normal(a+sign*.05,h),
                         [(.011,-.001),(.010,.001),(.008,.003),(.006,.005)],
                         lambda k,l:MAT['sink' if k<2 else 'trim'],8,turn=sign*.34)
        c=Vector(seat(0,0,.0375))
        u=Vector((-sin(a),cos(a),0))
        # Shaft, washers, nut and an unpainted end of thread.
        revolved(bolts,c,u,[(.008,-.076),(.008,.097),(.006,.099)],MAT['cold'],12)
        for sign in SIDES:
            revolved(bolts,c,sign*u,[(.016,.063),(.016,.069),(.014,.070)],
                     lambda k,l: MAT['straw' if k==0 else 'dipped'],12)
            revolved(bolts,c,sign*u,[(.014,.070),(.014,.083),(.012,.086)],
                     lambda k,l: MAT['cold' if k==1 else 'root'],6,turn=sign*.72)
    shoes.finish('Split clamp castings')
    bolts.finish('Hoop draw bolts')

def hoop_splices():
    """Short cover straps bridge each pair of split hoop ends."""
    laps=Sheet()
    heads=Sheet()
    for idx,h in enumerate(BANDS):
        if idx==0:
            h+=.0015  # outer returns land just above BELLS' Z4.11 joint
        for j in SIDES:
            az=j*(1.12,.68,1.04)[idx]
            def corner(x,v,d):
                return cowl(az+x/cowl_r(h+v),h+v,d)
            for sign in SIDES:
                x=sign*.044
                z=.002*sign
                a=az+x/cowl_r(h)
                revolved(heads,corner(x,z,.014),normal(a,h+z),
                       [(.011,-.001),(.010,.001),(.008,.002),(.006,.004)],
                       lambda i,k: MAT['seam' if i<2 else 'trim'],12)
            base=((-2,.007),(0,.013),(3,.014),(5,.014))
            outlines=[[corner(x,v,d) for x,v in rounded(.135-.002*c,.047-.002*c,.009-.001*c,4)]
                      for c,d in base]
            laps.loft(outlines,MAT['root'],loop=True,smooth=True)
            # Follow the hoop throughout the short bridge.
            laps.poly(outlines[-1],MAT['lap'])
    laps.finish('Hoop splices')
    heads.finish('Hoop screws')

def fillets():
    # A rolled quarter-round between conical skin and fin, made at each
    # elevation rather than hung on a line between the two end points.
    for j in SIDES:
        fillet=Sheet()
        rows=[]
        stop=8.33
        zs=sorted(set(span(4.905,stop,40)+[4.910,4.922,4.94,4.97,5.02,5.07,5.39,5.51,5.59,7.93,8.31]))
        for z in zs:
            x=root_at(z)
            w=min(1.,sqrt(max(.0001,1-(max(0.,5.065-z)/.160)**2)),.025+(stop-z)*4.8)
            fillet_curve=[(.155,-.002),(.150,.004),(.139,.006),(.09,.006)]
            fillet_curve.extend((.081-.075*sin(a),.081-.075*cos(a)) for a in span(0,.5*pi,9))
            fillet_curve.extend([(.006,.121),(.004,.133),(-.003,.139)])
            row=[]
            for xx,yy in fillet_curve:
                # First measure in the tangent plane and then on the cone.
                y=thick(x+xx*w,z)+yy*w
                xp=AXIS+sqrt(cowl_r(z)**2-y*y)+xx*w
                row.append((xp,j*y,z))
            rows.append(row[::-1])
        fillet.loft(rows,lambda i,k: MAT['gasket' if k in (0,15) else 'trim' if k in (1,13)
                             else 'stay' if k in (2,12,14) else 'root'],j>0,True)
        fillet.finish('Cove fillet')
        corner=Sheet()
        for h in (5.607,7.423):
            trim=[]
            for dz,e in ((-.007,-.002),(-.004,.0019),(.003,.0019),(.006,-.002)):
                z=h+dz
                x=root_at(z)
                curve=[(.150,.004+e),(.138,.006+e),(.090,.006+e)]
                curve.extend((.081-(.075-e)*sin(t),.081-(.075-e)*cos(t)) for t in span(0,.5*pi,10))
                curve.extend([(.006+e,.106),(.005+e,.122),(.001+e,.133)])
                points=[]
                for xx,yy in curve:
                    y=thick(x+xx,z)+yy
                    points.append((AXIS+sqrt(cowl_r(z)**2-y*y)+xx,j*y,z))
                trim.append(points[::-1])
            corner.loft(trim,lambda k,l:MAT['sink' if k==1 else 'stay'],j>0)
        corner.finish('Root radius breaks')

def revolved(batch, p, n, shape, mat, segments=16, turn=0, smooth=False, cap=True):
    """A revolve about normal n. Profile from the flange rim towards the centre."""
    p,n=Vector(p),Vector(n).normalized()
    tangent=Vector((0,0,1)) if abs(n.z)<.91 else Vector((1,0,0))
    u=n.cross(tangent).normalized()
    v=n.cross(u)
    dirs=[u*cos(a)+v*sin(a) for a in (turn+i*tau/segments for i in range(segments))]
    rows=[[p+n*z+d*r for d in dirs] for r,z in shape]
    batch.loft(rows,mat,smooth=smooth,loop=True)
    if cap:
        batch.poly(rows[-1],mat(len(rows)-1,0) if callable(mat) else mat)

def blisters():
    """Bonded saddles for the paired retro outlets. The collar, cone and
    recessed closure all share one axis canted forward, out and apart."""
    saddles=Sheet()
    studs=Sheet()
    for j in SIDES:
        housing=Sheet()
        th=span(0,tau,48)[:-1]
        # Fair the circular section into an elliptical footprint, pinched at
        # the bottom. Outboard tip follows the factory fairing's silhouette.
        profile=[(7.86,.040,-.050),(7.894,.066,-.036),(7.955,.103,-.025),
             (8.057,.134,-.008),(8.212,.155,.011),(8.46,.168,.027),
             (9.12,.177,.040),(9.26,.177,.041),(9.76,.176,.043),
             (9.963,.176,.053),(10.037,.172,.061)]
        def center(z,d):
            return AXIS+sqrt(cowl_r(z)**2-.32**2)+d,j*.32,z
        rows=[]
        for z,r,d in profile[:-1]:
            x,y,_=center(z,d)
            rows.append([(x+r*cos(a),y+r*sin(a),z) for a in th])
        # One continuous sloping shoulder to the beveled mouth.
        p=Vector(center(10.18,.098))
        axis=Vector((.39,j*.265,1)).normalized()
        vx=Vector((1,0,-axis.x/axis.z)).normalized()
        vy=axis.cross(vx)
        # Each generator turns gradually from the cone slope into the
        # inclined collar. A horizontal last ring would kink on the far face.
        start=[Vector(v) for v in rows[-1]]
        dirs=[vx*cos(a)+vy*sin(a) for a in th]
        end=[p-axis*.026+d*.134 for d in dirs]
        for t in span(.1,1,10):
            section=[]
            for a,d,b1 in zip(start,dirs,end):
                c0=a+Vector((-.19,0,1))*(b1.z-a.z)*.48
                c1=b1+d*.031-axis*.017
                section.append(a*(1-t)**3+3*c0*t*(1-t)**2+3*c1*t*t*(1-t)+b1*t**3)
            rows.append(section)
        housing.loft(rows,cowl_paint(j),smooth=True,loop=True)
        housing.finish('Retro fairing',side_obj(ROOT,'Retro',j))
        collar=Sheet()
        revolved(collar,p,axis,[(.139,-.033),(.144,-.019),(.142,-.010),
            (.140,-.006),(.138,-.005),(.139,.003),(.140,.007),(.139,.012),
            (.134,.016),(.130,.029),(.126,.034),(.117,.036),
            (.108,.035),(.105,.031),(.103,.026),(.102,-.008)],
            lambda k,_: MAT['trim' if k in (1,7,10,11,12) else 'dark' if k in (3,4,13,14) else 'root'],
            48,smooth=True,cap=False)
        collar.finish('Retro collar',side_obj(ROOT,'Lip',j))
        throat=Sheet()
        revolved(throat,p,axis,[(.105,.012),(.098,-.003),(.084,-.016),(.078,-.018),(.060,-.020)],
                 MAT['mouth'],48,smooth=True)
        throat.finish('Retro outlet',side_obj(ROOT,'Port',j))
        # Narrow transverse seal in the flared cover and a return under
        # the main band where the two cross. The seal is flush at the back.
        for height,r,d,g in ((9.191,.177,.0405,.018),(9.969,.1758,.0537,.009)):
            loop=[]
            for off,rise in ((-g,-.004),(-g*.81,.002),(-g*.5,.003),(.60*g,.003),(.86*g,.002),(g,-.005)):
                x,y,z=center(height+off,d)
                loop.append([(x+(r+rise)*cos(a),y+(r+rise)*sin(a),z) for a in th])
            saddles.loft(loop,lambda k,_: MAT['dark'] if k==2 else cowl_paint(j),smooth=True,loop=True)
        # Formed flanges on either side at their true intersection with
        # the cone. Clip them at the hoop rather than laying them over it.
        for sign in SIDES:
            rows=[]
            for z,r,d in profile:
                x,y,_=center(z,d)
                # Plane-circle intersection in a horizontal section.
                xx=x-AXIS
                ang=math.atan2(y,xx)
                rad=math.hypot(xx,y)
                arg=(rad**2+cowl_r(z)**2-r*r)/(2*rad*cowl_r(z))
                az=ang+sign*math.acos(max(-1,min(1,arg)))
                gain=min(1.,.08+(z-7.86)*8,.18+(10.04-z)*6)
                rows.append([cowl(az+sign*t*gain/cowl_r(z),z,e*gain) for t,e in
                             ((-.015,.014),(-.006,.010),(.001,.008),(.009,.006),(.043,.005),(.048,.003),(.051,-.003))])
            saddles.loft(rows,lambda k,i: MAT['gasket'] if i==5 else cowl_paint(j),sign<0,True)
            for i in (3,4,5,6,7,8):
                a0,a1=Vector(rows[i][3]),Vector(rows[i][4])
                mid=(a0+a1)*.5
                a=math.atan2(mid.y,mid.x-AXIS)
                revolved(studs,mid,normal(a,mid.z),[(.010,-.002),(.009,.001),(.007,.0021)],
                         lambda k,_: MAT['dark'] if k==0 else MAT['bolt'],12)
    saddles.finish('Retro saddle returns')
    studs.finish('Retro saddle pins')

def normal(a,z):
    slope=(cowl_r(z-.0005)-cowl_r(z+.0005))*1000
    return Vector((cos(a),sin(a),slope)).normalized()

def rivets():
    """Countersunk flush heads at the root shoe, spar and heat break. A
    slight bevel and a narrow annulus are more useful here than raised studs."""
    heads=Sheet()
    rng=random.Random(SEED+88)
    places=[]
    for j in SIDES:
        for z in (5.66,5.84,6.09,6.34,6.59,6.84,7.09,7.34,7.59,7.84):
            places.append((j,root_at(z)+.110,z,.006,.0110))
        for x in (6.99,7.224,7.351,7.764,7.873,8.858,8.976,9.48):
            places.append((j,x,KNUCKLE-.047,.003,.0093))
        for x in (7.227,7.345,8.859,8.973):
            places.append((j,x,lead(x)-CAP-.041,0,.0081))
    assert len(places)==RIVETS
    for i,(j,x,z,d,r) in enumerate(places):
        x+=rng.uniform(-.001,.001)
        z+=rng.uniform(-.0014,.0014)
        r*=rng.uniform(.94,1.06)
        m=MAT['dipped' if i in DARK_HEADS else 'bolt']
        p=leaf(j,x,z,d)
        n=(-(thick(x+.001,z)-thick(x-.001,z))*500,j,-(thick(x,z+.001)-thick(x,z-.001))*500)
        revolved(heads,p,n,[(1.04*r,-.0016),(.96*r,.00065),(.83*r,.0007),(.75*r,.0014),(.55*r,.00158)],
                 lambda k,_: MAT['dark'] if k<2 else MAT['trim'] if k==2 else m,
                 segments=14,turn=rng.random())
    heads.finish('Flush titanium rivets')

def rounded(rect_w,rect_h,r,n=6):
    out=[]
    for k,(dx,dy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for a in span(k*pi/2,(k+1)*pi/2,n):
            out.append((dx*(rect_w/2-r)+r*cos(a),dy*(rect_h/2-r)+r*sin(a)))
    return out

def covers():
    """Inset, radiused inspection hatches below the retro fairings. Six
    recessed drives per plate. The bearing ring catches the hot bounce."""
    lids=Sheet()
    heads=Sheet()
    rng=random.Random(SEED+98)
    plate_centres=((-4.5*pi/16,6.24),(3.5*pi/16,6.72))
    assert len(plate_centres)==COVERS
    for a,h in plate_centres:
        width,height=.283,.352
        def point(u,v,d):
            return cowl(a+u/cowl_r(h+v),h+v,d)
        levels=((-9,-1),(-6,3),(-3,3),(0,1),(2,7),(4,9),(7,10),(12,10))
        outlines=[[point(x,z,l*.001) for x,z in rounded(width-.002*i,height-.002*i,.042-.001*i)]
                  for i,l in levels]
        p=MAT['rubbed'] if a<0 else MAT['white']
        lids.loft(outlines,lambda k,i: MAT['gasket'] if k<3 else MAT['root'] if k<5 else p,
                  smooth=True,loop=True)
        # Fill with concentric loops following the convex shell, not an n-gon
        # stretching from rim to rim through the fairing.
        inside=[outlines[-1]]
        for f in (.85,.66,.48,.31,.19,.1):
            inside.append([point(x*f,z*f,.010) for x,z in rounded(width-.024,height-.024,.030)])
        lids.loft(inside,p,loop=True,smooth=True)
        lids.poly(inside[-1],p)
        for sign in SIDES:
            for z in (-.133,0.,.133):
                x=sign*.099
                u=a+x/cowl_r(h+z)
                turn=rng.uniform(0,pi/3)
                n=normal(u,h+z)
                loc=point(x,z,.010)
                revolved(heads,loc,n,[(.016,-.001),(.0152,.0005),(.013,.001),
                                      (.0119,.0007),(.010,.0037),(.008,.0041),(.0044,.0041)],
                        lambda i,k: MAT['gasket' if i<2 else 'seam' if i==2 else 'bolt' if i>=4 else 'trim'],
                        segments=18,turn=turn,cap=False)
                revolved(heads,loc,n,[(.0051,.00412),(.0045,.0033),(.0041,.0008)],
                        lambda i,k: MAT['dark' if i==0 else 'gasket'],segments=6,turn=turn)
    assert SOCKETS==len(plate_centres)*6
    lids.finish('Inspection hatches')
    heads.finish('Socket screws')


def retainers():
    """Six stays on the heat skirt with rolled tabs at each end. Each
    crosses three small lugs, each backed by a dark compression shim."""
    straps,clips,pins=Sheet(),Sheet(),Sheet()
    rng=random.Random(SEED+28)
    assert len(STRAP_AZ)==RETAINERS and RETAINERS*len(CLIP_Z)==KEEPERS
    for a in STRAP_AZ:
        drift=rng.uniform(-.001,.001)
        def at(x,z,d):
            return cowl(a+drift*(z-4.82)+x/cowl_r(z),z,d)
        width=rng.uniform(.049,.064)
        rows=[]
        for z,gain in ((4.18,-1),(4.205,.45),(4.235,1),(4.8,1),(5.35,1),(5.385,.5),(5.41,-1)):
            rows.append([at(x*width,z,d*.001*gain) for x,d in
                         ((-.52,-1),(-.505,4),(-.418,7),(-.36,7),(0,6),(.4,7),(.47,6),(.52,-1))])
        straps.loft(rows,lambda m,k: MAT['root' if k in (0,1,5,6) else 'stay'],smooth=True)
        for iz,zc in enumerate(CLIP_Z):
            z=zc+rng.uniform(-.003,.003)
            # Local folded return. Two tabs are re-shimmed to take up
            # a slight difference in draw of the outboard versus inner lap.
            plate=(a==STRAP_AZ[0] and iz==1) or (a==STRAP_AZ[3] and iz==0)
            if plate:
                shims=[]
                for s0,depth in ((1,-.002),(.985,.004),(.942,.006),(.917,.006)):
                    shims.append([at(x,v+z,depth) for x,v in rounded(.137*s0,.085*s0,.012*s0,4)])
                clips.loft(shims,lambda m,k: MAT['sink' if m==0 else 'straw'],loop=True,smooth=True)
                clips.poly(shims[-1],MAT['stay'])
            shape=[]
            width0=(.061 if plate else .057)+rng.uniform(-.003,.003)
            for u,d in ((-1,-.001),(-.94,.004),(-.80,.006),(-.66,.006),(-.56,.011),
                        (-.48,.014),(-.31,.014),(.38,.014),(.48,.013),(.61,.006),
                        (.81,.006),(.94,.005),(1,-.001)):
                shape.append((u*width0,d))
            lift=.0042 if plate else 0.
            span0=rng.uniform(.95,1.16)
            clips.loft([[at(x*w,z+dz*span0,d+dv+lift) for x,d in shape] for dz,w,dv in
                      ((-.026,.94,-.014),(-.025,.98,-.002),(-.022,1,0),
                       (.022,1,0),(.025,.99,-.003),(.026,.94,-.014))],
                       lambda k,l: MAT['dark' if k in (0,4) else ('stay' if plate else 'root') if k==2 else 'trim'])
            for side in SIDES:
                x=side*width0*.767
                turns=rng.random()
                centre=at(x,z,.006+lift)
                revolved(pins,centre,normal(a+x/cowl_r(z),z),
                         [(.0112,-.0007),(.0104,.0013),(.009,.0022),(.0086,.0053),(.007,.0065)],
                         lambda k,l: MAT['dark' if k<2 else 'bolt'],8,turns)
    straps.finish('Retainer straps')
    clips.finish('Seam keepers')
    pins.finish('Keeper pins')


LAND_A,LAND_Z=-.497,4.707

def latch():
    """Low keeper on the removable half of the aft shield. Return the
    perimeter of the pressed land into the metal and recess the drive.
    As with the hidden fixings, the exact layout is reconstructed."""
    flange,screws=Sheet(),Sheet()
    def socket(x,y,d):
        z=LAND_Z+y
        a=LAND_A+x/cowl_r(z)
        return cowl(a,z,d)
    outline=[]
    for scale,z in ((1.06,-.0032),(1.03,.003),(1.018,.004),(.984,.0043),
                    (.96,.007),(.942,.0085),(.877,.0085),(.848,.0072)):
        outline.append([socket(x,y,z) for x,y in rounded(.168*scale,.238*scale,.029*scale,5)])
    flange.loft(outline,lambda k,q: MAT[('gasket','sink','gasket','seam','cold','stay','dipped')[k]],
                loop=True,smooth=True)
    # Slight curvature across the plate seats everything on the cylinder.
    rows=[outline[-1]]
    for scale in (.63,.36,.23,.1):
        rows.append([socket(x,y,.00725) for x,y in rounded(.168*scale,.238*scale,.029*scale,5)])
    flange.loft(rows,MAT['root'],loop=True,smooth=True)
    flange.poly(rows[-1],MAT['root'])
    rng=random.Random(SEED+128)
    for sx in SIDES:
        for sy in SIDES:
            p=socket(sx*.053,sy*.082,.007)
            revolved(screws,p,normal(LAND_A+sx*.024,LAND_Z),
                [(.013,-.0013),(.012,.001),(.009,.0021),(.008,.0045),(.006,.005),(.0039,.005)],
                lambda k,l: MAT['dipped' if k<2 else 'cold' if k==2 else 'bolt' if k<5 else 'sink'],
                12,rng.uniform(0,1))
    p=socket(-.002,.01,.007)
    n=normal(LAND_A,LAND_Z)
    revolved(screws,p,n,[(.055,-.002),(.053,.002),(.049,.003),(.047,.003),
        (.044,.005),(.043,.008),(.039,.010),(.037,.010),(.035,.007),
        (.035,.0006),(.030,.001),(.029,.002),(.027,.006),(.026,.007),(.021,.007)],
        lambda k,l: MAT[('sink','dipped','straw','seam','spring','trim','bolt','stay','sink',
                         'gasket','gasket','dark','bolt','stay','dipped')[k]],32,smooth=True)
    slot=Sheet()
    q=Vector(p)+n*.00715
    u=n.cross(Vector((0,0,1))).normalized()
    v=n.cross(u)
    for i,(s0,h) in enumerate(((1.04,0),(.965,.0012),(.80,.0013))):
        t=[q+n*h+u*(.873*x-.488*y)+v*(.488*x+.873*y)
              for x,y in rounded(.043*s0,.009*s0,.003*s0,3)]
        if i: slot.loft([loop,t],MAT['seam' if i==1 else 'trim'],loop=True)
        loop=t
    slot.poly(loop,MAT['gasket'])
    flange.finish('Lower keeper pressing')
    screws.finish('Captive latch and corner drives')
    slot.finish('Recessed drive')

def paint_stakes():
    # Dark flush fixings through the shell. Only the edge of the
    # countersink shows bare alloy in raking light.
    holes=Sheet()
    rng=random.Random(SEED+1020)
    for idx in (-6,-4,-2,2,4,6):
        for i in range(14):
            z=5.609+.153*i+rng.uniform(-.002,.002)
            u=idx*pi/16+.032/cowl_r(z)
            a=1 if idx>0 else -1
            rad=.0088 if i not in (0,13) else .0114
            revolved(holes,cowl(u,z),normal(u,z),[(rad*1.24,-.001),(rad*1.1,.00077),
                    (rad*.77,.00086),(rad*.62,.00193)],
                 lambda k,l:MAT['seam' if k==1 else 'dipped' if k==2 else 'sink']
                     if k<3 else cowl_paint(a),8,rng.random())
    holes.finish('Painted countersinks')

def boot_staining(obj):
    """One small unwrapped data texture for the hot skirt only. Tie wear to
    a physical lap or lug, with narrow clean streaks left by moving water.
    R is dust/shadows, G is dull oxide, B is burnished metal. No projection
    into world space and no external files needed on the farm."""
    import numpy as np
    nx,ny=2048,448
    rng=np.random.default_rng(SEED+27)
    x=np.linspace(-pi/2,pi/2,nx,dtype='f')[None,:]
    z=np.linspace(4.1,5.51,ny,dtype='f')[:,None]
    dt=(5.51-z)*.24+2.121
    # Roughness drifts with each drawn sheet, then again across the mill lay.
    def field(n,m):
        grid=rng.standard_normal(size=(m,n)).astype('f')
        xi=np.linspace(0,n-1.0001,nx)
        yi=np.linspace(0,m-1.0001,ny)
        a=xi.astype(int)
        c=yi.astype(int)
        dx=xi-a
        dy=(yi-c)[:,None]
        dx=dx*dx*(3.-2.*dx)
        dy=dy*dy*(3.-2.*dy)
        q=grid[:,a]+(grid[:,a+1]-grid[:,a])*dx
        return (q[c]+(q[c+1]-q[c])*dy).astype('f')
    v=field(143,9)
    grit=field(740,252)
    # Keep the broad rolling pattern in reflection through the shutter.
    # Slightly different polish on adjacent factory blanks. Narrow relief
    # in the field near the caulking fades into wider, clean satin areas.
    sheet=np.minimum(15,((x/pi+.5)*16).astype(int))
    polish=np.array((-.06,.07,-.02,.04,-.04,.105,-.052,.06,-.04,.10,
                     -.055,.05,-.07,.01,.10,-.07),dtype='f')[sheet]
    press=field(38,6)
    mop=field(281,10)
    lay=.52+polish+.070*field(24,5)+.070*v+.038*mop+.060*field(540,24)+.022*grit
    lay+=.074*press*(.6+v*.19)+.018*field(682,4)
    lay+=.035*field(81,41)*field(19,8)
    dust=np.zeros_like(lay)
    oxide=np.zeros_like(lay)
    # Actual mill scale, orthogonal to the draw, plus a light second
    # cleaning around the split fixture. Each 4 mm UV sample comes
    # from a different position on the photographed steel. These data
    # are folded into the packed contact mask and need no farm paths.
    def scan(im):
        width,height=im.size
        samples=np.empty(4*width*height,dtype='f')
        im.pixels.foreach_get(samples)
        return samples.reshape(height,width,4)[:,:,0].copy()
    finish=scan(MILL)
    relief=finish[391:391+ny,:nx]
    relief=(relief-relief.mean())/max(.01,relief.std())
    towel=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'),check_existing=False)
    towel.name=NAME+'Cleaning swab'
    towel.colorspace_settings.name='Non-Color'
    marks=scan(towel)
    bpy.data.images.remove(towel)
    # Irregular handling along the lower rolled angle, faintly up the
    # bearing lines, sparse across the centre of each leaf.
    wiped=marks[922:922+ny,:nx]
    wiped=(wiped-wiped.mean())/max(.02,wiped.std())
    zone=np.exp(-((z-4.37)/.212)**2)+.62*np.exp(-((z-5.31)/.163)**2)
    zone=zone+.71*np.exp(-((x-LAND_A)/.092)**2-((z-LAND_Z)/.158)**2)
    lay=.518+(lay-.518)*.895+.018*relief+.065*wiped*zone
    dust+=.065*np.maximum(0,wiped)*zone
    # Limit each deposit to a ~60 cm swath around its bearing.
    # Outside this interval even the longest tail is below 8-bit precision.
    def swath(a):
        mid=round((a/pi+.5)*(nx-1))
        radius=math.ceil(nx*.142/pi)
        return slice(max(0,mid-radius),min(nx,mid+radius+1))
    for i,a in enumerate(STRAP_AZ):
        k=swath(a)
        xx=(x[:,k]-a)*dt
        dust[:,k]+=.49*np.exp(-((abs(xx)-.027)/.017)**2)
        lay[:,k]+=.18*np.exp(-((abs(xx)-.039)/.034)**2)
        for t,h in enumerate(CLIP_Z):
            dz=z-h
            # Sediment creeps out from the lower corners of the washer.
            dust[:,k]+=.72*np.exp(-(xx/.075)**4-(dz/.041)**4)
            if i*len(CLIP_Z)+t in HALOS:
                wx=xx+.009*v[:,k]
                wz=dz+.042+.010*grit[:,k]
                oxide[:,k]+=.81*np.exp(-((wx-.025)/.084)**2-(wz/.061)**2)
                oxide[:,k]+=.35*np.exp(-((wx+.039)/.026)**2-((wz+.028)/.082)**2)
    laps=((-1.314,5.366,.33),(-.276,5.36,.46),(-.886,4.84,.43),(.276,5.36,.64))
    assert len(laps)==STREAKS
    for a,h,l in laps:
        k=swath(a)
        y=(h-z)/l
        dx=(x[:,k]-a)*dt+.003*v[:,k]+.002*grit[:,k]+.011*y
        for shift,w,fall in ((.041,.011,1.),(-.037,.017,.71),(.057,.005,.63)):
            stain=np.exp(-((dx-shift)/(w*1.33))**2-(y/fall)**2)*(y>=0)
            dust[:,k]+=.68*stain
            lay[:,k]-=.32*stain
    # Under a flush button the washer cuts into the mill scale. Break each
    # circular mark at its outer edge, leave a wider wipe at the split lines.
    for a,h,r,join in boot_pins():
        q=round((a/pi+.5)*(nx-1))
        l=round((h-4.1)/1.41*(ny-1))
        xs=slice(q-23,q+24)
        zs=slice(l-25,l+23)
        u=(x[:,xs]-a)*dt[zs]
        w=z[zs]-h
        d=np.sqrt(u**2+w**2)/r
        cut=np.exp(-.7*(d-1.)**2)
        local=grit[zs,xs]
        dust[zs,xs]+=(.37+.14*local)*cut
        lay[zs,xs]+=np.exp(-.42*(d-1.92)**2)*(.16+.06*local)
        if join: oxide[zs,xs]+=.28*np.exp(-((u+.003)/.015)**2-((w+.015)/.030)**2)
    # A wiped-away crescent of mill scale around the lower release.
    k=swath(LAND_A)
    u=(x[:,k]-LAND_A)*dt/.093
    v0=(z-LAND_Z)/.127
    rim=(u**6+v0**6)**(1/6.)
    dust[:,k]+=.53*np.exp(-((rim-1.)/.11)**2)
    lay[:,k]+=(.155+.053*grit[:,k])*np.exp(-((rim-1.13)/.31)**2)
    oxide[:,k]+=.22*np.exp(-((u-.52)/.28)**2-((v0+1.13)/.4)**2)
    # Thin rain wash off the rim, first a soft clean swath then a darker
    # drying margin. Vary its bearing, fall and footprint under the lugs.
    for a,h,reach,width in ((-.982,5.391,.60,.046),(-.726,5.406,.88,.024),
            (-.46,5.41,.62,.083),(-.254,4.832,.41,.036),
            (.174,5.419,.51,.031),(.619,5.404,.92,.090),(.881,4.835,.47,.018)):
        k=swath(a)
        v0=(h-z)/reach
        u=((x[:,k]-a)*dt+.009*v[:,k]+.008*press[:,k]-.011*v0)/width
        damp=np.exp(-v0**2*1.7)*(v0>=0)
        dry=np.exp(-((np.abs(u)-.86)*2.66)**2)*damp
        lay[:,k]+=.25*np.exp(-u**2)*damp-.086*dry
        dust[:,k]+=.26*dry
    # Straw / blue-grey temper at the folded foot. Variation hugs the
    # real radii and laps and extends higher on the exposed panels.
    wash=(z-4.156)/(.112+.031*press+.015*v+.009*grit).clip(.035,.24)
    oxide+=np.exp(-wash*wash)*(.53+.11*mop+.09*v)
    lay+=.13*np.exp(-((wash-.4)/.44)**2)
    dust+=.11*np.clip(1.4*press-.5,0,1)*np.clip(1.1-v,0,1)

    # The tapered seams trap a little compound. Keep the centre sections bare.
    seams=(x*16/pi+.5)%1-.5
    dust+=.39*np.exp(-(seams/.052)**2)
    lay+=.22*np.exp(-((seams+.083)/.044)**2)
    dust+=.20*np.exp(-((z-4.188)/.014)**2)
    dust+=.31*np.exp(-((z-5.427)/.032)**2)+.29*np.exp(-((z-4.174)/.043)**2)
    dust*=np.clip(.94+.14*v+.22*grit,.15,1.43)
    oxide*=np.clip(.887+.18*grit,.25,1.38)
    vals=np.stack([dust,oxide,lay,np.ones_like(lay)],axis=-1)
    tex=bpy.data.images.new(NAME+'Contact stains',width=nx,height=ny,alpha=False)
    tex.colorspace_settings.name='Non-Color'
    tex.pixels.foreach_set(np.clip(vals,0,1).astype('f').ravel())
    tex.pack()
    me=obj.data
    uv=me.uv_layers.new(name=NAME+'Boot lay')
    data=[(math.atan2(v.co.y,v.co.x-AXIS)/pi+.5,(v.co.z-4.1)/1.41) for v in me.vertices]
    uv.data.foreach_set('uv',[c for loop in me.loops for c in data[loop.vertex_index]])
    mat=MAT['seal']
    nt=mat.node_tree
    link=nt.links.new
    def node(kind,x,y):
        a=nt.nodes.new('ShaderNode'+kind)
        a.location=x,y
        return a
    bs=nt.nodes['Principled BSDF']
    load=node('TexImage',-1310,595)
    load.image=tex
    load.extension='EXTEND'
    sep=node('SeparateColor',-966,606)
    link(load.outputs[0],sep.inputs[0])
    def blend(image,lo,hi,x,y):
        tint=node('MixRGB',x,y)
        tint.inputs[2].default_value=s._rgba(hi)
        if isinstance(lo,str):
            tint.inputs[1].default_value=s._rgba(lo)
        else:
            link(lo,tint.inputs[1])
        link(image,tint.inputs[0])
        return tint.outputs[0]
    base=blend(sep.outputs[2],'48443F','A5A49E',-761,651)
    shadow=blend(sep.outputs[0],base,'211E1E',-560,682)
    warmth=blend(sep.outputs[1],shadow,'845539',-355,714)
    link(warmth,bs.inputs['Base Color'])
    rough=node('MapRange',-690,365)
    rough.inputs[3].default_value=.735
    rough.inputs[4].default_value=.148
    link(sep.outputs[2],rough.inputs[0])
    combine=node('MixRGB',-289,301)
    combine.inputs[0].default_value=.82
    link(bs.inputs['Roughness'].links[0].from_socket,combine.inputs[1])
    link(rough.outputs[0],combine.inputs[2])
    link(combine.outputs[0],bs.inputs['Roughness'])
    # A brushed longitudinal lay over the stretched sheet metal.
    b0=node('Bump',-160,-418)
    b0.inputs['Strength'].default_value=.49
    b0.inputs['Distance'].default_value=.00054
    link(bs.inputs['Normal'].links[0].from_socket,b0.inputs['Normal'])
    link(sep.outputs[2],b0.inputs['Height'])
    link(b0.outputs[0],bs.inputs['Normal'])
    bs.inputs['Anisotropic'].default_value=.28
    tangent=node('VectorTransform',-372,-650)
    tangent.convert_from='OBJECT'
    tangent.convert_to='WORLD'
    tangent.vector_type='VECTOR'
    tangent.inputs[0].default_value=(0,0,1)
    link(tangent.outputs[0],bs.inputs['Tangent'])

def tool_marks():
    """Fine skid lines from handling the edges of a skin. Taper both ends."""
    marks=Sheet()
    rng=random.Random(SEED+88)
    paths=((7.066,6.991,.159,-.037),(7.637,5.622,-.124,-.027),(9.006,5.531,.139,.018))
    assert len(paths)==SCUFFS
    for x,z,w,h in paths:
        for i in range(rng.randint(3,6)):
            v=rng.uniform(-.012,.012)
            f=rng.uniform(.33,1.06)
            a=rng.uniform(.00068,.0018)
            rows=[]
            for t in span(0,1,8):
                xx=x+w*t*f
                zz=z+h*t*f+v+.004*t*t+rng.uniform(-.00028,.00028)
                dy=a*(.1+.89*sin(pi*t))**.8
                rows.append([leaf(-1,xx,zz+q*dy,.00031) for q in (-1,1)])
            marks.loft(rows,MAT['scratch'],w>0)
    marks.finish('Fitting scuffs')
    # A small hand-burnished section of the folded leading hem.
    touch=Sheet()
    rows=[]
    for t in span(0,1,32):
        x=7.572+t*.248
        h=.011+rng.uniform(-.001,.001)
        w=.022*(sin(pi*t)**.38+.02)+rng.uniform(.001,.002)
        rows.append([leaf(-1,x,lead(x)-h-d*w,.0044) for d in (0,.33,.7,1)])
    touch.loft(rows,MAT['touch'])
    touch.finish('Touched up spar')

def drip_path(row,boot,p):
    # A pinned heel under the fold, an accelerating descent, then
    # surface tension brings the bead to rest against the turned edge.
    x,z0,z1,t0,t1,w,slip=row
    z=mix(z0,z1,p)
    bend=p*(1-p)*(.014-.10*p+.15*p*p)+slip*p
    if boot:
        return x+bend/(2.121+(5.51-z)*(.319/1.33)),z
    return x+bend,z

def edge_bead(label,row,boot,index):
    """A shallow asymmetrical lens with a meniscus, a narrow tail uphill
    and a heavy foot. The footprint overlaps the sheet a fraction of a mm.
    Bake the local translation in the moving fairing, including shutter handles."""
    bead=Sheet()
    x,z0,z1,t0,t1,w,slip=row
    theta=span(0,tau,16)[:-1]
    rows=[]
    for radius,depth in ((1.04,-.29),(1.,.016),(.89,.085),(.763,.31),
                         (.58,.48),(.36,.58),(.13,.64)):
        rim=[]
        for t in theta:
            v=radius*sin(t)
            u=radius*cos(t)*(1.-.28*v-.12*v*v)
            height=w*(v*(1.87+.52*v)+.16*u)
            rim.append((w*(u+.09*u*v),height,w*depth*(1.-.17*v)))
        rows.append(rim)
    bead.loft(rows,MAT['water'],smooth=True,loop=True)
    bead.poly(rows[-1],MAT['water'])
    bead.poly(rows[0],MAT['water'],True)
    o=bead.finish(label)
    from mathutils import Matrix
    o.rotation_mode='QUATERNION'
    for f,t in b.samples(pre=1,end=1):
        q=min(1,max(0,(t-t0)/(t1-t0)))
        p=q*q*(3-2*q)
        a,z=drip_path(row,boot,p)
        if boot:
            loc=cowl(a,z,crown(a,z))
            n=normal(a,z)
            u=Vector((-sin(a),cos(a),0))
        else:
            loc=leaf(-1,a,z,.003)
            n=Vector((-.005,-1.,-(thick(a,z+.0005)-thick(a,z-.0005))*1000)).normalized()
            u=Vector((1,-.005,0))
        tangent=n.cross(u).normalized()
        u=tangent.cross(n)
        o.location=loc
        o.rotation_quaternion=Matrix((u,tangent,n)).transposed().to_quaternion()
        # Gather under the lug, then flatten into the capillary return.
        stretch=p*(1-p)*4
        size=.67+.33*p
        o.scale=(size*(1.-.21*stretch),size*(.64+.82*stretch-.19*p),
                 size*(1.+.22*stretch-.29*p))
        if f in (0,b.N+1) or t0-2/b.RATE<=t<=t1+2/b.RATE:
            for key in ('location','rotation_quaternion','scale'):
                o.keyframe_insert(key,frame=f)
    if o.animation_data and o.animation_data.action:
        o.animation_data.action.name=NAME+'Runoff %02d'%index

def wet_track(mat,paths,boot):
    # Store the arrival time of moisture at each position in the existing
    # unwrap. A keyed socket controls the leading edge, followed by a slow
    # loss of gloss in the radiant heat. All light is reflected from the set.
    import numpy as np
    if boot:
        nx,ny=2048,384
        xa,xb,ya,yb=-pi*.5,pi*.5,4.1,5.51
    else:
        nx,ny=1536,768
        xa,xb,ya,yb=6.,9.615,4.862,8.649
    x=np.linspace(xa,xb,nx,dtype='f')[None,:]
    z=np.linspace(ya,yb,ny,dtype='f')[:,None]
    dt=np.array([cowl_r(q) for q in z[:,0]],dtype='f')[:,None] if boot else 1.
    sample=mottling(743 if boot else 528,nx,ny)
    rivulet=sample(181,107)
    spray=sample(973,379)
    time=np.zeros((ny,nx),dtype='f')
    wet=np.zeros_like(time)
    tmin,tmax=min(r[3] for r in paths),max(r[4] for r in paths)
    q=np.linspace(0,1,128)
    for row in paths:
        a,z0,z1,t0,t1,w,slip=row
        k=round((a-xa)/(xb-xa)*nx)
        sl=slice(k-50,k+51)
        p=(z-z0)/(z1-z0)
        v=np.interp(p,q*q*(3.-2*q),q)
        x0,_=drip_path(row,boot,p)
        offset=(x[:,sl]-x0)*dt+.004*rivulet[:,sl]+.0028*spray[:,sl]
        ribbon=np.exp(-(offset/(w*1.33))**2)
        wash=np.exp(-((offset+.022)/.033)**2)*(.48+.24*rivulet[:,sl])
        wet[:,sl]+=(ribbon+wash)*np.clip(1.0-.19*spray[:,sl],0.,1.2)*((p>=0)&(p<=1))
        time[:,sl]=(t0+v*(t1-t0)-tmin)/(tmax-tmin)
    im=packed_field('Skirt wetting' if boot else 'Fold wetting',wet,time,rivulet*.43+.5)
    nt=mat.node_tree
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=x,y
        return n
    link=nt.links.new
    tex=node('TexImage',-1376,-912)
    tex.image=im
    sep=node('SeparateColor',-1146,-860)
    link(tex.outputs[0],sep.inputs[0])
    clock=node('Value',-1154,-1092)
    clock.label=NAME+'Water arrival'
    val=clock.outputs[0]
    for f,t in b.samples(pre=1,end=1):
        val.default_value=(t-tmin)/(tmax-tmin)
        if f in (0,b.N+1) or (tmin-.2<=t<=tmax+1.25):
            val.keyframe_insert('default_value',frame=f)
    act=nt.animation_data.action
    act.name=NAME+('Skirt evaporation' if boot else 'Fold evaporation')
    def calc(op,a,c,x,y,clip=False):
        n=node('Math',x,y)
        n.operation=op
        n.use_clamp=clip
        for i,side in enumerate((a,c)):
            if isinstance(side,(float,int)): n.inputs[i].default_value=side
            else: link(side,n.inputs[i])
        return n.outputs[0]
    age=calc('SUBTRACT',val,sep.outputs[1],-924,-915)
    wash=calc('ADD',age,.009,-829,-674)
    front=calc('MULTIPLY',wash,58,-641,-650,True)
    tail=calc('SUBTRACT',1.1,age,-713,-1028,True)
    damp=calc('MULTIPLY',front,tail,-507,-803)
    weight=calc('MULTIPLY',damp,sep.outputs[0],-316,-911)
    bs=nt.nodes['Principled BSDF']
    bs.inputs['Coat IOR'].default_value=1.333
    bs.inputs['Coat Roughness'].default_value=.13
    link(weight,bs.inputs['Coat Weight'])
    ov=node('MixRGB',-141,-667)
    link(weight,ov.inputs[0])
    link(bs.inputs['Roughness'].links[0].from_socket,ov.inputs[1])
    ov.inputs[2].default_value=(.137,.137,.137,1.)
    link(ov.outputs[0],bs.inputs['Roughness'])

def moisture():
    # Residual moisture only. No spray or free water leaves the hardware.
    stays=((- .852,5.329,4.192,1.575,2.53,.0107,.0045),
           (-.308,4.807,4.21,1.873,2.606,.0095,-.0073),
           (.310,5.334,4.20,1.795,2.87,.0085,.0098))
    fold=((7.314,5.218,TZ+.016,5.34,5.99,.0089,.007),
          (8.946,5.298,TZ+.019,5.49,6.32,.0071,.011))
    assert len(fold)==DROPS
    wet_track(MAT['seal'],stays,True)
    wet_track(MAT['trailing'],fold,False)
    for k,row in enumerate(stays+fold):
        on_skirt=k<len(stays)
        edge_bead('Retained water' if on_skirt else 'Condensate at hem',row,on_skirt,k)


def build():
    global COL,ROOT,MAT
    ROOT=b.fin('B')
    with b.active('FIN') as COL:
        MAT=materials()
        blade()
        insignia()
        strips()
        seams()
        shell()
        tangent_fastening()
        disc()
        hoop_splices()
        fillets()
        blisters()
        rivets()
        covers()
        retainers()
        latch()
        paint_stakes()
        tool_marks()
        blade_finish()
        moisture()
