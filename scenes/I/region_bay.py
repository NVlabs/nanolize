"""I, 001. Fixed gear and inlet edges. No render-time code.

Build in the right gear's local coordinates. Batch.write mirrors to port
in the mesh, leaving every parent transform and the landing clock intact.
Distances in metres, colours specified in sRGB. The detailed fittings and
their history are reconstructions from the gear drawing and arrival views.
"""
from math import pi, tau, sin, cos, radians, sqrt, atan2, exp
from random import Random
import bpy
from mathutils import Vector as V
import base
import shared

SEED = 7306309
SIDES = ('S','P')
BAND_HEIGHTS = (.43, .72, 1.11, 1.36, 2.06, 2.36)
BAND_WIDTHS = (.033,.026,.032,.025,.036,.029)
BAND_ANGLES = (211,192,201,173,196,184)
BAND_FRETTING = (.29, .64, .35, .48, .77, .42)
DULL_BOLTS = {('S', 1), ('S', 4), ('S', 5), ('P', 2)}
RIB_X = (-.39,.46)
LIP_SCREWS = 16
PINS_PER_GEAR = 6     # side stay pair, lock, inner, rear anchor pair
JACK_ENDS_PER_GEAR = 2
LATCHES_PER_DOOR = 4
DRAINS_PER_POD = 2
SLEEVE = base.SLEEVE_TOP
PIPES = shared._WING_PIPES
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))

# steel, zinc and paint are separate even in deep shade
# sRGB, roughness, metal, colour modulation, grain frequency, microrelief (mm)
FINISH = {
    'face_paint': ('#E5E5DD',.314,.15,.078,6.3,.042),
    'pale': (shared.ENAMEL,.296,.055,.07,11,0),
    'worn_enamel': ('#D3D2C9',.363,.137,.128,21,.057),
    'fold': ('#CECFC7',.39,.19,.17,21,.05),
    'primer': ('#8A918D',.49,.24,.22,34,.065),
    'alloy': ('#B2B6B8',.326,.79,.15,19,.035),
    'stay': ('#ACB0B1',.289,.79,.141,15,.037),
    'post': ('#A1A3A2',.349,.676,.129,13,.049),
    'casting': ('#93979A',.399,.69,.17,23,.103),
    'web': ('#A3A5A5',.365,.67,.189,28,.084),
    'burnish': ('#CBCAC4',.242,.90,.13,32,.027),
    'aged_ring': ('#898881',.352,.73,.225,116,.041),
    'plate': ('#686D71',.386,.68,.235,28,.042),
    'tag': ('#55575B',.40,.61,.224,38,.065),
    'steel': ('#656875',.34,.83,.17,24,.044),
    'liner': ('#7D8588',.452,.48,.192,13,.087),
    'faded': ('#938675',.477,.57,.24,23,.094),
    'repair': ('#A6A296',.441,.47,.21,33,.045),
    'inconel': ('#615E59',.357,.8,.22,13,.04),
    'tinned': ('#938F89',.412,.76,.15,62,0),
    'bronze': ('#9B7754',.348,.72,.28,26,.049),
    'oxide': ('#615347',.485,.48,.22,41,.092),
    'nut': ('#7C7C7B',.375,.76,.28,29,.039),
    'slot': ('#28282D',.531,.29,.13,23,0),
    'seal': ('#3B3B3D',.649,.03,.31,39,.129),
    'bead': ('#585753',.493,.12,.29,38,.089),
    'seat': ('#A79E8D',.448,.65,.29,51,.078),
    'grease': ('#332C26',.223,.28,.37,27,.075),
    'throat': ('#191B20',.63,.16,.21,6,.0),
    'diffuser': ('#3F454F',.67,.24,.081,9,.03),
    'coupling': ('#515861',.615,.32,.109,9,.03),
    'lining': ('#85898B',.48,.31,.111,13,.048),
    'duct': ('#A9A7A0',.486,.28,.139,9,.058),
    'lip': ('#ABB0B2',.349,.695,.157,12,.036),
    'ramp': ('#CFCEC6',.48,.18,.096,12,.034),
    'clean_ramp': ('#D9D9D2',.44,.17,.081,14,.028),
    'tarnish': ('#817D76',.454,.75,.24,18,.042),
    'sand': ('#C2BFB5',.435,.68,.22,43,.08),
    'drain': ('#6C4933',.412,.09,.29,48,.0)
}

# Single-channel CC0 data maps shared between both sides. No baked highlights.
# Meter scale, source, source interval, roughness change, reflectance change.
WEAR_MAPS={
    'aged_ring': (.178,'surfaceimperfections003',.019,.325,-.038,.174,1.125,.39),
    'post': (1.22,'metal009',.29,.61,-.102,.127,1.131,.862),
    'lip': (1.14,'metal009',.29,.61,-.105,.11,1.12,.84),
    'liner': (.684,'surfaceimperfections003',.029,.342,-.026,.165,1.026,.697),
    'casting': (.564,'surfaceimperfections003',.045,.36,-.028,.149,1.026,.742),
    'web': (.179,'surfaceimperfections003',.025,.29,-.039,.153,1.041,.618),
    'alloy': (.786,'surfaceimperfections003',.04,.42,-.034,.192,1.04,.72),
    'stay': (.432,'surfaceimperfections003',.035,.31,-.036,.185,1.045,.69),
    'fold': (.541,'paintedmetal004',.147,.54,-.009,.12,1.014,.813),
    'worn_enamel': (.732,'paintedmetal004',.157,.51,-.021,.17,1.032,.726),
    'steel': (.424,'paintedmetal004',.158,.541,-.006,-.082,.996,1.246)
}

def scuff_map(name,coord,node,link):
    import assets
    scale,src,lo,hi,_,_,_,_=WEAR_MAPS[name]
    key='opacity' if src=='surfaceimperfections003' else 'rough'
    label='BAY_'+src+'_'+key
    im=bpy.data.images.get(label)
    if im is None:
        im=bpy.data.images.load(assets.path('acg_'+src,key),check_existing=False)
        im.name=label
        im.colorspace_settings.name='Non-Color'
    tex=node('TexImage',-1090,-770)
    tex.image=im
    if name=='post':
        # Around the spindle, across the tooling marks. A turn meets itself
        # with exactly one period of the texture, even at the branch cut.
        xyz=node('SeparateXYZ',-2100,-752)
        link(coord,xyz.inputs[0])
        angle=node('Math',-1890,-732)
        angle.operation='ARCTAN2'
        link(xyz.outputs['Y'],angle.inputs[0])
        link(xyz.outputs['X'],angle.inputs[1])
        # The two cylinders either side of the cast socket were turned separately.
        below=node('Math',-2118,-1124)
        below.operation='LESS_THAN'
        link(xyz.outputs['Z'],below.inputs[0])
        below.inputs[1].default_value=-1.63
        turn=node('Math',-1884,-1080)
        turn.operation='MULTIPLY_ADD'
        link(below.outputs[0],turn.inputs[0])
        turn.inputs[1].default_value=1.746
        link(angle.outputs[0],turn.inputs[2])
        uv=node('CombineXYZ',-1455,-704)
        for j,(sock,factor,bias) in enumerate(((turn.outputs[0],1/tau,.21),(xyz.outputs['Z'],1/scale,.424))):
            mul=node('Math',-1675,-674-213*j)
            mul.operation='MULTIPLY_ADD'
            link(sock,mul.inputs[0])
            mul.inputs[1].default_value=factor
            mul.inputs[2].default_value=bias
            link(mul.outputs[0],uv.inputs[j])
        link(uv.outputs[0],tex.inputs[0])
    else:
        tex.projection='BOX'
        tex.projection_blend=.35
        m=node('Mapping',-1441,-742)
        m.inputs['Scale'].default_value=(1/scale,)*3
        m.inputs['Location'].default_value=(.184,.287,.757)
        if name=='worn_enamel':
            # Project obliquely across both the face and its rolled edge
            # to carry one continuous paint film around the lower corner.
            tex.projection='FLAT'
            m.inputs['Rotation'].default_value=(.856,-.24,.348)
        link(coord,m.inputs['Vector'])
        link(m.outputs[0],tex.inputs[0])
    ramp=node('MapRange',-794,-747)
    ramp.inputs[1].default_value=lo
    ramp.inputs[2].default_value=hi
    link(tex.outputs[0],ramp.inputs[0])
    return ramp.outputs[0]

def finish(name):
    col, r, m, spread, scale, relief = FINISH[name]
    mat = bpy.data.materials.new('BAY_'+name)
    mat.diffuse_color = shared._linear(col)
    mat.use_nodes = True
    tree = mat.node_tree
    bs = tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = mat.diffuse_color
    bs.inputs['Metallic'].default_value = m
    bs.inputs['Roughness'].default_value = r
    if name in ('pale','fold','worn_enamel'):
        bs.inputs['Coat Weight'].default_value = {'pale':.56,'fold':.19,'worn_enamel':.34}[name]
        bs.inputs['Coat Roughness'].default_value = {'pale':.09,'fold':.28,'worn_enamel':.18}[name]
    link = tree.links.new
    def node(t,x,y):
        n=tree.nodes.new('ShaderNode'+t)
        n.location=(x,y)
        return n
    co=node('TexCoord',-1190,280).outputs['Object']
    def cloud(x,y,frequency,coord):
        n=node('TexNoise',x,y)
        n.inputs['Scale'].default_value=frequency
        n.inputs['Detail'].default_value=4.
        n.inputs['Roughness'].default_value=.64
        link(coord,n.inputs[0])
        return n.outputs['Fac']
    n=cloud(-887,230,scale,co)
    ramp=node('ValToRGB',-533,270)
    for e,h in zip(ramp.color_ramp.elements,(-1,1)):
        e.position=.50+.235*h
        e.color=tuple(i*(1+h*spread) for i in mat.diffuse_color[:3])+(1.,)
    link(n,ramp.inputs[0])
    base_col=ramp.outputs[0]
    remap=node('MapRange',-511,-38)
    for i,val in enumerate((.28,.72,r+.11,r-.085),1):
        remap.inputs[i].default_value=val
    link(n,remap.inputs[0])
    gloss=remap.outputs[0]
    if name in WEAR_MAPS:
        mask=scuff_map(name,co,node,link)
        _,_,_,_,r0,r1,c0,c1=WEAR_MAPS[name]
        def affine(v,low,high,y):
            n=node('Math',-556,y)
            n.operation='MULTIPLY_ADD'
            n.inputs[1].default_value=high-low
            n.inputs[2].default_value=low
            link(v,n.inputs[0])
            return n.outputs[0]
        adj=node('Math',-341,-618)
        adj.operation='ADD'
        link(affine(mask,r0,r1,-615),adj.inputs[0])
        link(gloss,adj.inputs[1])
        gloss=adj.outputs[0]
        tint=node('VectorMath',-122,-824)
        tint.operation='SCALE'
        link(base_col,tint.inputs[0])
        link(affine(mask,c0,c1,-830),tint.inputs['Scale'])
        base_col=tint.outputs[0]
        if name=='post':
            # Dark fretting residue tracked out from under each strap.
            contact=node('Attribute',-856,-1277)
            contact.attribute_name='BAY_Seat'
            # Oil picked up by the edge of the strap is pulled into the
            # turning marks. Let patches of the machined surface show through.
            spread=node('MapRange',-835,-1514)
            for i,val in enumerate((.36,.61,.48,1.53),1):
                spread.inputs[i].default_value=val
            link(cloud(-1099,-1490,102,co),spread.inputs[0])
            residue=node('Math',-519,-1356)
            residue.operation='MULTIPLY'
            residue.use_clamp=True
            link(contact.outputs['Fac'],residue.inputs[0])
            link(spread.outputs[0],residue.inputs[1])
            wear=residue.outputs[0]
            trace=node('VectorMath',100,-925)
            trace.operation='SCALE'
            link(base_col,trace.inputs[0])
            link(affine(wear,1.,.176,-1140),trace.inputs['Scale'])
            base_col=trace.outputs[0]
            rub=node('Math',-118,-1238)
            rub.operation='MULTIPLY_ADD'
            link(wear,rub.inputs[0])
            rub.inputs[1].default_value=.168
            link(gloss,rub.inputs[2])
            gloss=rub.outputs[0]
    if name=='stay':
        # A dirty handprint wiped along the tube from the threaded ferrule.
        # Project along the stay so the wear ends on the machined shoulder.
        along=node('VectorMath',-1715,-1064)
        along.operation='DOT_PRODUCT'
        along.inputs[1].default_value=(STAY_B-STAY_A).normalized()
        link(co,along.inputs[0])
        depth=node('MapRange',-1424,-1040)
        origin=STAY_A.dot((STAY_B-STAY_A).normalized())
        depth.inputs[1].default_value=origin+.171
        depth.inputs[2].default_value=origin+.387
        depth.inputs[3].default_value=1.
        depth.inputs[4].default_value=0.
        link(along.outputs['Value'],depth.inputs[0])
        wipe=node('VectorMath',-1780,-1414)
        wipe.operation='MULTIPLY_ADD'
        wipe.inputs[1].default_value=-.87*(STAY_B-STAY_A).normalized()
        link(along.outputs['Value'],wipe.inputs[0])
        link(co,wipe.inputs[2])
        streaks=cloud(-1501,-1459,115.,wipe.outputs[0])
        patina=node('Math',-880,-1210)
        patina.operation='MULTIPLY'
        patina.use_clamp=True
        link(affine(streaks,-.83,2.04,-1479),patina.inputs[0])
        link(depth.outputs[0],patina.inputs[1])
        tint=node('MixRGB',110,-1020)
        tint.blend_type='MULTIPLY'
        tint.inputs[2].default_value=(.335,.271,.211,1.)
        link(patina.outputs[0],tint.inputs[0])
        link(base_col,tint.inputs[1])
        base_col=tint.outputs[0]
        m=node('Math',118,-1313)
        m.operation='MULTIPLY_ADD'
        m.inputs[1].default_value=.148
        link(patina.outputs[0],m.inputs[0])
        link(gloss,m.inputs[2])
        gloss=m.outputs[0]
    if name=='post':
        base_col,gloss=rub_post(co,node,link,base_col,gloss)
        bs.location=(959,160)
        tree.nodes.get('Material Output').location=(1254,160)
    if name in ('liner','worn_enamel','face_paint'):
        base_col,gloss=door_deposits(name,co,node,link,cloud,base_col,gloss)
    if name in ('liner','worn_enamel','repair','web'):
        base_col,gloss=use_print(name,co,node,link,base_col,gloss)
        bs.location=(594,126)
        tree.nodes.get('Material Output').location=(931,103)
    if name=='face_paint':
        bs.inputs['Coat Weight'].default_value=.32
        bs.inputs['Coat Roughness'].default_value=.225
        base_col,gloss,skin=painted_skin(co,node,link,base_col,gloss)
        bs.location=(844,180)
        tree.nodes.get('Material Output').location=(1190,146)
    link(base_col,bs.inputs['Base Color'])
    link(gloss,bs.inputs['Roughness'])
    if relief:
        fine=cloud(-872,-237,348,co)
        bump=node('Bump',-283,-287)
        bump.inputs['Strength'].default_value=.52
        bump.inputs['Distance'].default_value=.001*relief
        link(fine,bump.inputs['Height'])
        if name=='face_paint':
            link(skin,bump.inputs['Normal'])
            link(skin,bs.inputs['Coat Normal'])
        link(bump.outputs[0],bs.inputs['Normal'])
    if name=='drain':
        # Feather the deposit into the actual enamel, also at grazing angles.
        attr=node('Attribute',-538,-351)
        attr.attribute_name='BAY_FilmDepth'
        cut=node('Math',-270,-424)
        cut.operation='MULTIPLY'
        link(n,cut.inputs[0])
        link(attr.outputs['Fac'],cut.inputs[1])
        mix=node('MixShader',408,262)
        link(cut.outputs[0],mix.inputs[0])
        link(node('BsdfTransparent',124,-379).outputs[0],mix.inputs[1])
        link(bs.outputs[0],mix.inputs[2])
        out=tree.nodes.get('Material Output')
        out.location=(667,260)
        link(mix.outputs[0],out.inputs[0])
    return mat

def basis(axis):
    w = V(axis).normalized()
    u = (Y if abs(w.x)>.85 else X)
    v = w.cross(u).normalized()
    return v.cross(w),v,w

def polar(a):
    return V((cos(a),sin(a),0))

def rect(c,u,v,w,h,r,n=5):
    return [c+u*x+v*y for x,y in shared._perimeter(0,0,w,h,r,n)]

class Batch:
    """Connected profiles, castings and small fittings grouped by function."""
    def __init__(self,env,name,parent=None):
        self.env, self.name = env, 'BAY_'+env.key+'_'+name
        self.parent = parent if parent is not None else env.gear
        self.V, self.F, self.ids, self.smooth, self.mats = [],[],[],[],{}
        self.rng = env.rng

    def add(self,f,mat,sm=False):
        self.F.append(tuple(f))
        self.smooth.append(sm)
        self.ids.append(self.mats.setdefault(mat,len(self.mats)))
    def face(self,pts,mat):
        o=len(self.V)
        self.V.extend(pts)
        self.add(range(o,len(self.V)),mat)
    def loft(self,rings,mats,cap=False,sm=True,wrap=False):
        n=len(rings[0])
        k=len(self.V)
        for row in rings:
            assert len(row)==n
            self.V.extend(row)
        if isinstance(mats,str): mats=[mats]*len(rings)
        if cap:
            self.add(range(k+n-1,k-1,-1),mats[0])
        for j in range(len(rings)-1+wrap):
            i0=k+j*n
            i1=k+((j+1)%len(rings))*n
            for i in range(n):
                z=(i+1)%n
                self.add((i0+i,i0+z,i1+z,i1+i),mats[j],sm)
        if cap: self.add(range(len(self.V)-n,len(self.V)),mats[-1])

    def turn(self,c,axis,profile,n=28,angle=0,wrap=False,cap=True,sm=None):
        """Profile (axial distance, radius, material to next ring)."""
        u,v,w = basis(axis)
        dirs = [u*cos(angle+tau*i/n)+v*sin(angle+tau*i/n) for i in range(n)]
        self.loft([[V(c)+w*z+d*r for d in dirs] for z,r,m in profile],
                  [m for z,r,m in profile],cap and not wrap,n>9 if sm==None else sm,wrap)

    def rod(self,a,b,r,mat,n=24,edge=.0015,r2=None,angle=0.):
        a,b=V(a),V(b)
        l=(b-a).length
        t=r if r2 is None else r2
        e=min(r*.27,t*.27,l*.32,edge)
        p=[(0,r-e,mat),(e,r,mat),(l-e,t,mat),(l,t-e,mat)] if e else [(0,r,mat),(l,t,mat)]
        self.turn(a,b-a,p,n,angle)
    def slab(self,c,u,v,w,h,d,mat,r=.004,e=.0009,n=3):
        u,v=V(u),V(v)
        if not self.env.near: n = min(2, n)
        ax = u.cross(v)
        e = min(e,d*.36,r*.82)
        shape=[(-d*.5+e,0),(d*.5-e,0)]
        if e: shape=[(-d*.5,e)]+shape+[(d*.5,e)]
        self.loft([rect(V(c)+ax*z,u,v,w-sh*2,h-sh*2,r-sh,n) for z,sh in shape],mat,True,False)

    def write(self,sharp=39):
        if not self.F: return
        mesh = bpy.data.meshes.new(self.name)
        vs,fs = self.V,self.F
        if self.env.key=='P':
            vs=[(x,-y,z) for x,y,z in vs]
            fs=[f[::-1] for f in fs]
        mesh.from_pydata(vs,[],fs)
        for name in self.mats:
            if name not in self.env.paints:
                self.env.paints[name]=finish(name)
            mesh.materials.append(self.env.paints[name])
        mesh.polygons.foreach_set('material_index',self.ids)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        mesh.set_sharp_from_angle(angle=radians(sharp))
        ob=bpy.data.objects.new(self.name,mesh)
        self.env.collection.objects.link(ob)
        ob.parent=self.parent
        return ob

class Side:
    def __init__(self,key,col,paints):
        self.key=key
        self.gear=base.part('Gear.'+key)
        self.jet=base.part()
        self.collection=col
        self.rng=Random(SEED+SIDES.index(key))
        self.paints=paints
        self.near=key=='S'
        self.res=48 if self.near else 24
        self.pins=0

def screw(g,p,axis,r=.009,mat='nut',worn=False):
    """Shallow dished seat, screw, individual screwdriver slot."""
    u,v,w=basis(axis)
    p=V(p)
    a=g.rng.uniform(0,pi)
    q=u*cos(a)+v*sin(a)
    t=w.cross(q)
    # The port screws are subpixel in the wide shot. Keep the seat,
    # the split head and the wear, but spend fewer edges around the circle.
    distant = not g.env.near or (g.parent == g.env.jet and r <= .008)
    if not g.env.near:
        g.turn(p,w,[(-r*.12,r*1.27,'slot'),(r*.075,r*1.15,'oxide' if worn else 'plate'),
                    (r*.194,r*.83,mat)],8,sm=True)
    else:
        g.turn(p,w,[(-r*.12,r*1.27,'slot'),(r*.075,r*1.18,'oxide' if worn else 'plate'),
                    (r*.08,r*.99,mat),(r*.194,r*.83,mat)],10 if distant else 14)
    p+=w*(.194*r+.000054)
    g.face([p+q*(i*r)+t*(j*r) for i,j in ((-.82,-.109),(.82,-.109),(.82,.109),(-.82,.109))],'slot')
    if worn:
        g.face([p+t*(j*r)+q*(i*r) for i,j in ((-.84,.12),(-.11,.13),(-.68,.27))],'burnish')

def hexhead(g,p,axis,r,mat='nut',detailed=False):
    u,v,w=basis(axis)
    large=g.env.near and (r>.016 or detailed)
    boss='aged_ring' if large and mat=='nut' else 'nut'
    section=[(-r*.21,r*1.25,'slot'),(r*.08,r*1.29,'plate'),
             (r*.23,r*1.29,'nut'),(r*.29,r*1.20,boss)]
    if boss=='aged_ring':
        section.extend(((r*.29,r*1.161,'nut'),(r*.28,r*1.145,'steel'),
                        (r*.29,r*1.128,boss)))
    g.turn(p,w,section,24 if detailed else 44 if large else 16)
    ang=g.rng.random()
    if not large:
        g.rod(p+w*(.25*r),p+w*(.92*r),r,mat,6,r*.11,angle=ang)
        return
    # Corners are relieved before the flats meet the barrel of the tool.
    rings=[]
    for h,rad,bias in ((.252,.957,.043),(.30,1,.052),(.78,1,.056),
            (.83,.982,.084),(.88,.94,.157),(.92,.872,.225)):
        ring=[]
        for j in range(6):
            a=ang+j*tau/6
            d0=u*cos(a)+v*sin(a)
            for sign in (-1,1):
                b=a+sign*tau/6
                d=d0.lerp(u*cos(b)+v*sin(b),bias)
                ring.append(p+r*(w*h+d*rad))
        rings.append(ring)
    g.loft(rings,[mat,mat,mat,'alloy',mat],True,False)
    if detailed:
        # Short end of the stud, rolled thread and centre punch.
        g.turn(p,w,[(r*.905,r*.608,'steel'),(r*.941,r*.602,'nut'),
              (r*.983,r*.554,'plate'),(r*1.018,r*.577,'alloy'),
              (r*1.089,r*.504,'nut'),(r*1.089,r*.165,'plate'),
              (r*.979,r*.102,'slot')],16)

def turned_surface():
    """Oil migration and handling marks unrolled around the fixed post.
    Red is deposit, green is fresh abrasion and blue is wet film. The
    limited bearings and downhill tracks are tied to the actual fittings."""
    import numpy as np
    w,h=1024,1536
    marks=np.zeros((h,w,4),dtype='float32')
    marks[:,:,3]=1.
    rng=np.random.default_rng(37673)
    def patch(x0,x1,z0,z1):
        left=max(0,int(round(x0)))
        right=min(w,int(round(x1)))
        bottom=max(0,int(round(2520-z1)))
        top=min(h,int(round(2520-z0)))
        x=np.arange(left,right,dtype='float32')[None,:]+.5
        z=2520-np.arange(bottom,top,dtype='float32')[:,None]-.5
        return marks[bottom:top,left:right],x,z
    # Dry freckles and streaks on the lower sides of the fasteners. Clean
    # strips interrupted by sideways wisps where the old oil was wiped off.
    trails=((564,1141,78,19,.29),(550,1383,112,13,.34),
            (529,1807,41,9,.46),(598,1809,109,24,.33),
            (503,2092,76,9,.31),(545,2095,167,21,.39),
            (573,2092,61,7,.32),(524,2386,78,16,.44),
            (734,2385,106,32,.35))
    for j,(start,level,length,r,d) in enumerate(trails):
        a,x,z=patch(start-3*r,start+4*r,level-9,level+length+5)
        t=np.clip((z-level)/length,0.,1.)
        drift=t*(.46+.13*j)*r + np.sin(t*11+j)*.09*r
        span=r*(1-.78*t)
        q=(x-start-drift)/span
        value=np.exp(-q*q*1.86)*(1-t)**1.12
        veil=rng.uniform(.51,1.02,(1,a.shape[1]))
        a[:,:,0]+=value*d*veil
        for strand in range(3):
            x0=r*rng.uniform(-.61,.51)+start
            x1=x0+rng.uniform(1,4.2)+drift*.63
            s=x1+.83*np.sin(t*(14+strand)+j)
            y=np.exp(-((x-s)/(rng.uniform(.81,2.71)*(1-t*.71)))**2)
            run=y*np.clip(1.-t*rng.uniform(.86,3.71),0.,1.)
            a[:,:,0]+=run*rng.uniform(.22,.48)
            a[:,:,2]+=run*.67
        a[:,:,0]*=rng.uniform(.67,1.32,(len(z),x.size))
    # Fine dirt at the tag's perimeter, slightly lifted near its rear holes.
    edge=1024*187/360
    a,x,z=patch(edge-98,edge+98,1864,2002)
    Xr=np.maximum(0,np.abs(x-edge)-67)
    Zr=np.maximum(0,np.abs(z-1932)-36)
    rim=np.sqrt(Xr*Xr+Zr*Zr)
    a[:,:,0]+=.57*np.exp(-np.maximum(rim-8,0)/5.)*rng.uniform(.21,1.27,rim.shape)
    # These are axial tool skids and short rubs where a strap has been
    # removed and re-seated. They run around the post in uneven groups.
    for x0,d,n in ((549,1138,5),(563,1358,7),(650,1534,4),
          (555,1817,5),(482,2056,8),(549,2099,6),(627,2286,3),
          (587,2354,7),(527,2393,5),(625,2482,5),(769,2492,6)):
        k=rng.uniform(-.057,.075)
        for j in range(n):
            width=rng.uniform(8,54)
            c=x0+rng.uniform(-27,26)
            y=d+rng.normal(0,4)
            a,x,z=patch(c-width-2,c+width+2,y-8,y+8)
            dst=z-y-k*(x-c)+rng.uniform(-.33,.33,x.shape)
            streak=np.clip(1-np.abs(dst)/rng.uniform(.58,1.61),0,1)
            streak*=np.maximum(0.,1-((x-c)/width)**2)**.57
            a[:,:,1]+=rng.uniform(.38,.83)*streak*rng.uniform(.61,1.21,streak.shape)
    # Discontinuous black specks in a faint scrubbed band at the ferrule.
    a,x,z=patch(0,1024,2401,2501)
    fade=np.clip((z-2401)/97,0.,1.)
    grit=rng.random(a.shape[:2])
    a[:,:,0]+=fade*(.17*grit+.77*np.clip((grit-.969)*31.,0.,1.)**1.41)
    im=bpy.data.images.new('BAY_ClampFretting',w,h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(marks,0,1).ravel())
    im.update()
    im.pack()
    return im

def rub_post(co,node,link,base_col,gloss):
    xyz=node('SeparateXYZ',-2168,-1905)
    link(co,xyz.inputs[0])
    angle=node('Math',-1961,-1832)
    angle.operation='ARCTAN2'
    link(xyz.outputs[1],angle.inputs[0])
    link(xyz.outputs[0],angle.inputs[1])
    u=node('Math',-1743,-1829)
    u.operation='MULTIPLY'
    u.inputs[1].default_value=1/tau
    link(angle.outputs[0],u.inputs[0])
    v=node('Math',-1743,-2045)
    v.operation='MULTIPLY_ADD'
    v.use_clamp=True
    v.inputs[1].default_value=1/1.536
    v.inputs[2].default_value=2.52/1.536
    link(xyz.outputs[2],v.inputs[0])
    coords=node('CombineXYZ',-1527,-1788)
    link(u.outputs[0],coords.inputs[0])
    link(v.outputs[0],coords.inputs[1])
    patina=node('TexImage',-1244,-1881)
    patina.image=turned_surface()
    link(coords.outputs[0],patina.inputs[0])
    split=node('SeparateColor',-927,-1830)
    link(patina.outputs[0],split.inputs[0])
    for i,(tint,adj) in enumerate((((.201,.124,.087,1),.14),
                                ((1.63,1.57,1.44,1),-.144),(None,-.215))):
        if tint:
            n=node('MixRGB',236+219*i,-1714)
            n.blend_type='MULTIPLY'
            n.inputs[2].default_value=tint
            link(split.outputs[i],n.inputs[0])
            link(base_col,n.inputs[1])
            base_col=n.outputs[0]
        add=node('Math',236+219*i,-1392)
        add.operation='MULTIPLY_ADD'
        add.inputs[1].default_value=adj
        link(split.outputs[i],add.inputs[0])
        link(gloss,add.inputs[2])
        gloss=add.outputs[0]
    return base_col,gloss

def thrust_bush(g,q,axis,r):
    """A lip of exposed bronze and two incomplete tracks in the pin recess.
    The larger dark meniscus pools at the bottom against the washer."""
    u=Z.cross(axis)
    v=Z
    a=.00936
    g.turn(q,axis,[(a-.00067,r*.567,'bronze'),(a+.00028,r*.563,'oxide'),
             (a+.00091,r*.533,'bronze'),(a+.00101,r*.524,'bronze'),
             (a+.00088,r*.504,'oxide'),(a-.00043,r*.498,'grease')],52,cap=False)
    rng=Random(399+int(r*1e3))
    for j,(start,length,bore,z,width,mat) in enumerate((
        (-3.04,1.87,.600,.01163,.034,'grease'),
        (-2.77,1.45,.633,.01206,.028,'oxide'),
        (-1.87,1.07,.663,.01206,.014,'grease'),
        (-.04,.91,.621,.01209,.013,'nut'),
        (1.23,1.16,.673,.01209,.015,'alloy'),
        (1.46,.88,.686,.01208,.007,'burnish'),
        (2.58,1.63,.524,a+.00109,.016,'sand'))):
        n=29
        rings=[]
        for i in range(n+1):
            h=i/n
            t=start+length*h
            b=u*cos(t)+v*sin(t)
            wd=r*width*max(.034,sin(pi*h))**.51*rng.uniform(.31,1.34)
            b0=r*bore+r*.0025*cos(10*t)
            rings.append([q+axis*z+b*(b0+e*wd) for e in (-.22,.78)])
        for f,t in zip(rings,rings[1:]):
            g.face([f[0],f[1],t[1],t[0]],mat)
    # Two small index punches on the lubrication side.
    for angle in (2.78,2.95):
        c=q+(u*cos(angle)+v*sin(angle))*r*.659+axis*.01202
        g.turn(c,axis,[(-.00015,.00189,'plate'),(.00026,.00182,'bronze'),
                (.00047,.00151,'nut'),(.00032,.00119,'slot')],12)

def fillet_heel(g,c,u,v,r):
    """Soft transition to the fixed clamp at the back of the hinge lug."""
    # A flattened gusset with a small rolled flange, behind the machined web.
    w=u.cross(v)
    contour=[(.51,-.605),(.97,-.622),(1.30,-.70),(1.59,-.821),
             (1.72,-.815),(1.745,-.672),(1.75,.658),(1.721,.759),
             (1.609,.779),(1.285,.684),(.968,.612),(.51,.606)]
    outline(g,c-w*r*.051,u,v,[(x*r,y*r) for x,y in contour],
            r*.207,'casting',r*.079,True)
    # Short rubs running away from the hardened stop. Leave the leading
    # part of the forging plain to show how it rounds into the pin.
    for j in range(6):
        p=c+u*r*(1.04+.061*j)+v*r*(.247+.026*j)+w*(r*.0965+.00007+j*.000009)
        t=(u-v*(.24+.016*j)).normalized()
        scar(g,p,t,w.cross(t),r*(.42-.033*j),.00131,'nut' if j in (1,3) else 'alloy')
    # Small crescent of dirt trapped under the screw shoulder at six o'clock.
    p=c+u*r*1.176+v*r*.007+w*r*.0965
    points=[]
    for i in range(31):
        t=1.6+i*.089 if v.z<0 else -2.8+i*.085
        b=u*cos(t)+v*sin(t)
        size=.221+.060*sin(pi*i/30)*g.rng.uniform(.36,1.08)
        points.append([p+b*r*rad+w*.00014 for rad in (.200,size)])
    for a,b in zip(points,points[1:]):
        g.face([a[0],a[1],b[1],b[0]],'oxide')


def post(side):
    # Ends land exactly at the top of the gland. The original telescopic parts
    # and the last three fixed rings belong to OLEO or the port base.
    g=Batch(side,'Post')
    profile=[
       (SLEEVE,.158,'plate'),(SLEEVE+.002,.162,'plate'),(-2.503,.164,'nut'),
       (-2.500,.164,'steel'),(-2.499,.1633,'plate'),(-2.497,.1633,'nut'),
       (-2.495,.164,'alloy'),(-2.493,.164,'post'),(-2.482,.1634,'post'),
       (-2.464,.162,'post'),(-1.872,.162,'post'),(-1.844,.162,'post'),
       (-1.834,.162,'post'),(-1.815,.164,'post'),(-1.81,.165,'plate'),(-1.806,.168,'alloy'),
       (-1.803,.168,'grease'),(-1.799,.167,'nut'),(-1.79,.175,'steel'),
       (-1.757,.176,'plate'),(-1.753,.176,'alloy'),(-1.750,.174,'slot'),
       (-1.746,.173,'oxide'),(-1.742,.184,'casting'),(-1.732,.186,'casting'),
       (-1.703,.186,'casting'),(-1.693,.183,'casting'),(-1.6,.183,'casting'),
       (-1.590,.186,'casting'),(-1.573,.186,'alloy'),(-1.557,.183,'casting'),
       (-1.532,.163,'plate'),(-1.529,.163,'nut'),(-1.526,.159,'post'),
       (-1.513,.159,'post'),(-1.484,.159,'post'),
       (-.302,.159,'casting'),(-.274,.167,'steel'),(-.259,.187,'steel'),
       (-.251,.188,'steel'),(.15,.188,'steel')]
    contact={-2.493:(1,3.78,.83),-2.482:(1,3.78,.28),
             -1.844:(6,3.53,.13),-1.834:(6,3.53,.30),
             -1.815:(6,3.53,.71),-1.81:(6,3.53,.82),
             -1.526:(6,3.68,.75),-1.513:(6,3.68,.26)}
    for i,(h,d,ang) in enumerate(zip(BAND_HEIGHTS,BAND_WIDTHS,BAND_ANGLES)):
        rad=.159 if h<1.5 else .162
        for top in (True,False):
            samples=((-.001,1.21),(.004,1.11),(.012,.503),(.036,0))
            for off,weight in samples if side.near else samples[::3]:
                z=-h+off if top else -h-d-off*(1.24 if i in (1,4) else .92)
                profile.append((z,rad,'post'))
                contact[z]=(i,radians(ang),weight*BAND_FRETTING[i]*(.63 if top else 1.))
    profile.sort()
    n=side.res*2 if side.near else 32
    g.turn((0,0,0),Z,profile,n)
    post=g.write()
    # Wipe marks follow the fastener seat and decay round the circumference.
    rng=Random(SEED+50+SIDES.index(side.key))
    depth=[]
    for z,r,mat in profile:
        i,seat,a=contact.get(z,(0,0,0))
        for j in range(n):
            t=j*tau/n-seat
            pressure=.373+.57*exp(-4.*(1-cos(t)))+.18*cos(7*t+i)+.109*sin(19*t+i)
            depth.append(a*max(.04,pressure)*rng.uniform(.52,1.21))
    attr=post.data.attributes.new('BAY_Seat','FLOAT','POINT')
    attr.data.foreach_set('value',depth)

def bands(side):
    """Locating rings. Light straps alternate with deeper split clamp sections.
    Three hold end tabs with radial screws. The rest close across drilled ears.
    """
    g=Batch(side,'ShrunkBands')
    for i,h in enumerate(BAND_HEIGHTS):
        p=-Z*(h+BAND_WIDTHS[i]*.5)
        r=.159 if h<1.5 else .162
        thick=(.010,.007,.010,.006,.010,.009)[i]
        t=r+thick
        d=BAND_WIDTHS[i]/2
        patina='oxide' if (side.key,i) in DULL_BOLTS else 'nut'
        metal=('nut','steel','plate','nut','steel','inconel')[i]
        paired=i in (0,2,4)
        gap=.021 if paired else .011
        th=radians(BAND_ANGLES[i])
        u=polar(th)
        v=Z.cross(u)
        # A shallow relieved flat for the lines inboard.
        def shape(a):
            rad=polar(a)
            section=[(r-.001,-d),(t-.002,-d),(t,-d+.002),
                     (t,d-.002),(t-.002,d),(r-.001,d)]
            pts=[p+rad*rr+Z*zz for rr,zz in section]
            for pt in pts:
                if pt.y<-.162:
                    pt.y=-.162-.123*(-.162-pt.y)
            return pts
        n=84 if side.near else 32
        rings=[shape(th-gap-j*(tau-gap*2)/n) for j in range(n+1)]
        # A short rubbed margin on the exposed side, interrupted on the
        # sheltered half. Two bands were replaced at different times.
        start=len(g.F)
        g.loft(rings,metal,True,True)
        if side.near and i in (1,2,4,5):
            edge=1 if i in (1,4) else 3
            for j in range(n):
                if .08 < j/n < .19 or .865 < j/n < .993:
                    g.ids[start+1+6*j+edge]=g.mats.setdefault('nut',len(g.mats))
        if paired:
            # Folded tails project radially, the screw runs around the post.
            c=p+u*(t+.013)
            for k in (-1,1):
                g.slab(c+v*(k*.010),u,Z,.043,d*2.14,.013,metal,.009,.002)
                g.rod(c+v*(k*.016),c+v*(k*.020),.0127,'alloy',16,.00065)
            g.rod(c-v*.031,c+v*.024,.0067,'nut',16,.0007)
            hexhead(g,c+v*.019,v,.0104,patina)
            g.rod(c-v*.021,c-v*.028,.0109,'nut',6,.0008,angle=g.rng.random())
            g.rod(c+v*.028,c+v*.031,.0061,'plate',16,.0008)
        else:
            c=p+u*(t+.004)
            g.slab(c,v,Z,.049,d*2.29,.019,'casting',.008,.0018)
            hexhead(g,c+u*.009,u,.012,patina)
            g.rod(c+u*.019,c+u*.021,.0059,'plate',12,.0007)
        # The shoulder just inside the edge is polished where it bears.
        # A patch of dark packing interrupts it under the primary fastener.
        for sign in (-1,1):
            z=p+Z*(sign*d)
            g.turn(z,Z,[(-.00155,r+.0001,'plate'),(-.00065,r+.0021,
                       'nut' if sign>0 else 'plate'),(.00065,r+.0021,'plate'),
                       (.00155,r+.0001,'plate')],64 if side.near else 24,cap=False)
    g.write(30)

# The inboard face is a folded sheet, a pinched seal and a dished insert.
# Keep these offsets common to the return, screws, chips and liner feet.
DOOR_W, DOOR_LOW, DOOR_TOP, DOOR_X = 1.15,-2.53,.11,.04
DOOR_H=DOOR_TOP-DOOR_LOW
DOOR_RAIL=.254
LINER_Y=.238
LOWER_LOCKS=range(5,13)
SPLICE_X=-.301
DOOR_FASTENERS=(
    (-.505,-.205),(-.505,-.564),(-.505,-1.034),(-.505,-1.503),
    (-.505,-1.966),(-.505,-2.368),(-.447,-2.500),(-.205,-2.500),
    (.044,-2.500),(.193,-2.500),(.414,-2.500),(.551,-2.478),
    (.585,-2.238),(.585,-1.673),(.585,-1.108),(.585,-.539)
)

def painted_skin(co,node,link,base_col,gloss):
    """Port fairing. Slight bow between the ribs and shallow hollows at
    the fastened lands, with a trace of dirt aft of the leading strip.
    Map in X and Z of the fixed door so each mark follows its fitting."""
    import numpy as np
    nx,nz=288,660
    x=(np.arange(nx,dtype=np.float32)[None,:]+.5)*(DOOR_W/nx)+DOOR_X-DOOR_W/2
    z=(np.arange(nz,dtype=np.float32)[:,None]+.5)*(DOOR_H/nz)+DOOR_LOW
    rng=np.random.default_rng(730612)
    field=np.ones((nz,nx,4),dtype=np.float32)
    dust,matte,shape=[field[:,:,k] for k in range(3)]
    # Dust at the hinge dies away toward the open end. The strip at
    # the leading edge has been removed twice and rubbed through aft.
    dust[:]=.46*np.exp((z-.11)/.35)
    dust+=np.exp(-((x+.461)/.025)**2)*(.16+.12*np.cos(5.4*z))
    dust+=.13*np.exp(-((x-.533)/.038)**2)
    matte[:]=.12+.15*np.sin(5*x-1.4*z)
    shape[:]=.51+.26*np.cos((x-.056)*6.41)*(.74+.22*np.cos(4.06*z))
    for rib in RIB_X:
        shape-=.098*np.exp(-((x-rib)/.049)**2)
        for level in (-2.29,-.46):
            d=np.hypot(np.maximum(0,np.abs(x-rib)-.047),np.maximum(0,np.abs(z-level)-.055))
            shape-=.115*np.exp(-(d/.069)**2)
            dust+=.46*np.exp(-((d-.031)/.019)**2)
            matte+=.48*np.exp(-(d/.083)**2)
    for i,(px,pz) in enumerate(DOOR_FASTENERS):
        r=np.hypot(x-px*.969,z-pz*.992)
        shape-=.084*np.exp(-(r/.019)**2)
        dust+=rng.uniform(.27,.72)*np.exp(-(r/.022)**2)
    # Aft runs from three loaded fasteners and the overlap in the shoe.
    for height,length in ((-.56,.234),(-1.035,.131),(-1.974,.354),(-2.317,.481)):
        travel=np.clip((x+.473)/length,0,1)
        for j in range(4):
            mid=height+rng.uniform(-.021,.016)-travel*length*(.073+.012*j)
            streak=np.exp(-((z-mid)/rng.uniform(.004,.016))**2)
            dust+=.26*streak*(1.-travel)**1.3
    dust*=rng.uniform(.72,1.26,(nz,nx))
    im=bpy.data.images.new('BAY_PortLacquer',nx,nz,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(field,0,1).ravel())
    im.update()
    im.pack()
    uv=node('Mapping',-1562,-3012)
    uv.inputs['Scale'].default_value=(1/DOOR_W,1.,1/DOOR_H)
    uv.inputs['Rotation'].default_value=(-pi/2,0.,0.)
    uv.inputs['Location'].default_value=(.5-DOOR_X/DOOR_W,-DOOR_LOW/DOOR_H,0.)
    link(co,uv.inputs[0])
    tex=node('TexImage',-1274,-3012)
    tex.image=im
    tex.extension='EXTEND'
    link(uv.outputs[0],tex.inputs[0])
    rgb=node('SeparateColor',-948,-3012)
    link(tex.outputs[0],rgb.inputs[0])
    film=node('MixRGB',426,-1452)
    film.blend_type='MULTIPLY'
    film.inputs[2].default_value=(.232,.185,.15,1.)
    link(rgb.outputs[0],film.inputs[0])
    link(base_col,film.inputs[1])
    rough=node('Math',422,-1108)
    rough.operation='MULTIPLY_ADD'
    link(rgb.outputs[1],rough.inputs[0])
    rough.inputs[1].default_value=.22
    link(gloss,rough.inputs[2])
    bow=node('Bump',-676,-2977)
    bow.inputs['Distance'].default_value=.009
    link(rgb.outputs[2],bow.inputs['Height'])
    return film.outputs[0],rough.outputs[0],bow.outputs[0]

def door_deposits(name,co,node,link,cloud,base_col,gloss):
    """Grit collects behind the curled return. In service it is blown
    aft across the sheet and rubbed off the outermost radius."""
    axes=node('SeparateXYZ',-1944,-1984)
    link(co,axes.inputs[0])
    def lane(v,start,end,x,y):
        m=node('MapRange',x,y)
        m.inputs[1].default_value=start
        m.inputs[2].default_value=end
        link(v,m.inputs[0])
        return m.outputs[0]
    def mult(a,b,x,y):
        m=node('Math',x,y)
        m.operation='MULTIPLY'
        link(a,m.inputs[0])
        link(b,m.inputs[1])
        return m.outputs[0]
    fallout=lane(axes.outputs['Z'],-2.24,-2.497,-1568,-2067)
    if name=='worn_enamel':
        # Keep the radiused lower hem well wiped, particularly underneath.
        border=lane(axes.outputs['Z'],-2.538,-2.486,-1568,-2356)
        fallout=mult(fallout,border,-1343,-2088)
    if name=='liner':
        # Deep behind the section, shade the gutter just above the seal.
        border=lane(axes.outputs['Y'],.217,.242,-1568,-2356)
        fallout=mult(fallout,border,-1343,-2088)
    stretch=node('VectorMath',-1904,-1570)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(.39,.86,1.68)
    link(co,stretch.inputs[0])
    grit=cloud(-1598,-1673,31.,stretch.outputs[0])
    film=mult(fallout,lane(grit,.258,.731,-1162,-1749),-910,-1948)
    tint=node('MixRGB',172,-1456)
    tint.blend_type='MULTIPLY'
    tint.inputs[2].default_value=((.53,.415,.361,1.) if name=='liner'
                             else (.67,.576,.49,1.))
    link(film,tint.inputs[0])
    link(base_col,tint.inputs[1])
    scuffed=node('Math',202,-1132)
    scuffed.operation='MULTIPLY_ADD'
    scuffed.inputs[1].default_value=.162
    link(film,scuffed.inputs[0])
    link(gloss,scuffed.inputs[2])
    return tint.outputs[0],scuffed.outputs[0]

def lap_positions():
    # Flush line on the seal land. The wider gaps belong to the locks.
    for x in (-.359,-.290,-.117,-.038,.119,.273,.343,.477):
        yield x,-2.495
    for x in (-.501,.581):
        for a,b in ((-2.435,-1.988),(-1.956,-1.514),(-1.469,-1.089)):
            n=int(round((b-a)/.069))
            for j in range(n):
                z=a+(b-a)*(j+.48)/n
                if min(abs(z-lz) for lx,lz in DOOR_FASTENERS if abs(x-lx)<.032)>.036:
                    yield x,z

def pressure_print():
    """Three layers in the paint at the foot of the door. Shaded crescents
    around loaded locks, the dust left by the repaired corner and the harder
    little cuts through the lacquer are generated at ~0.55 mm per texel.
    No transparent overlay or separate moving layer in the shot."""
    import numpy as np
    name='BAY_SealImpressions'
    im=bpy.data.images.get(name)
    if im is not None: return im
    width,height=2048,896
    d=1152./width
    rng=np.random.default_rng(12666)
    marks=np.zeros((height,width,4),dtype='float32')
    marks[:,:,3]=1
    def field(x,z,r,h):
        # Input offsets in mm. Centre x=40, lowest z=-2531.
        j,k=max(0,int((x+536-r)/d)),min(width,int((x+536+r)/d))
        m,n=max(0,int((z+2531-h)/d)),min(height,int((z+2531+h)/d))
        xx=(np.arange(j,k,dtype='float32')[None,:]+.5)*d-x-536.
        zz=(np.arange(m,n,dtype='float32')[:,None]+.5)*d-z-2531.
        return marks[m:n,j:k],xx,zz
    def transfer(px,pz,r,amount,dose=1.):
        a,x,z=field(px,pz,4*r,3*r)
        dist=np.sqrt(x*x+z*z)
        t=np.arctan2(z,x)
        bias=rng.uniform(-2.4,1.6)
        load=.55+.25*np.sin(t+bias)+.16*np.cos(3*t+1.75*bias)
        n=rng.uniform(.44,1.21,dist.shape)
        a[:,:,0]+=amount*load*n*np.exp(-((dist-r*.98)/(r*.68))**2)
        a[:,:,1]+=amount*n*np.exp(-((dist-r*1.11)/(.112*r))**2)*.58
        # Air carries only a short tail from the lee arc.
        run=(x-r*.12)/r
        side=z/r+.228+.071*run
        w=np.maximum(0,1.-np.abs((run-1.03)/2.73))**1.4
        a[:,:,0]+=.40*amount*w*np.exp(-side**2*2.4)*n
        # The edge of a socket chips short disconnected arcs out of the land.
        angle=rng.uniform(-3.12,3.12)
        noise=np.sin(11*t+angle)*.63+np.cos(27*t-bias)*.33
        stroke=np.clip(2.8*(np.cos(t-angle)-.67),0.,1.)
        abrasion=np.maximum(0.,1-np.abs(dist-r*1.33+noise)/(r*.105))
        a[:,:,2]+=dose*stroke*abrasion*n
    for i,(x,z) in enumerate(DOOR_FASTENERS):
        if z< -2.14: transfer(x*1000,z*1000,11.56,.33 if i in (6,9,11) else .198)
    for i,(x,z) in enumerate(lap_positions()):
        if z< -2.16: transfer(x*1000,z*1000,6.13,rng.uniform(.11,.31),.65)
    for x,z in ((300,-2413),(374,-2415),(496,-2400),(500,-2325),
                (358,-2356),(339,-2404),(422,-2404)):
        transfer(x,z,9.97,.523,.54)
    # Compression underneath the flange of the older rib.
    for x in (-390,460):
        a,u,v=field(x,-2370,87,131)
        edge=np.abs(u)-37
        sep=np.sqrt(np.maximum(0,edge)**2+np.maximum(0,-v-51)**2)
        grime=np.exp(-sep/9.)
        soft=np.maximum(0,1.-np.abs(v)/131)**.33
        a[:,:,0]+=grime*soft*rng.uniform(.24,.69,grime.shape)
    # Ink-dark flecks in the bottom turn. The clean-off stops short of
    # the screw line and is interrupted at the old splice in the seal.
    a,x,z=field(40,-2480,566,50)
    contact=np.exp(-((z+1.1-.22*np.sin(x/15))/3.5)**2)
    taper=np.clip((550-np.abs(x))/90.,0.,1.)
    a[:,:,0]+=.61*contact*taper*rng.uniform(.58,1.21,a.shape[:2])
    for j in range(31):
        c=rng.uniform(-456,489)
        a,x,z=field(c,-2481,54,15)
        reach=rng.uniform(13.,46.)
        slant=rng.uniform(-.096,.014)
        thick=rng.uniform(1.2,4.18)
        line=np.exp(-((z-x*slant+2.)/thick)**2)*np.maximum(0,1.-(x/reach)**2)**.75
        a[:,:,1]+=line*rng.uniform(.18,.53)*rng.uniform(.63,1.3,line.shape)
    # One glancing drag out of the seating near the rear catch.
    for j in range(7):
        a,x,z=field(347+j*4,-2502-j*1.06,76,16)
        span=rng.uniform(20,64)
        slope=-.086+rng.uniform(-.035,.032)
        strip=np.exp(-((z-x*slope)/rng.uniform(.47,1.3))**2)
        mask=np.maximum(0,1.-(x/span)**2)**.34*rng.uniform(.47,1.27,strip.shape)
        a[:,:,2]+=strip*mask*rng.uniform(.27,.87)
    # Dark sealant squeezed from behind the lower edge of the corner patch.
    a,x,z=field(374,-2433,154,16)
    edge=np.exp(-((z+.25+.51*np.cos(.151*x))/2.62)**2)
    a[:,:,0]+=edge*np.clip((91-np.abs(x-4))/12,0,1)*rng.uniform(.33,.78,edge.shape)
    # Aft foot of the crossrail. The socket has left three incomplete
    # sweeps in the plating around the machined spotface.
    transfer(460,-2342,9.1,.73)
    transfer(460,-2238,8.5,.57)
    transfer(430,-2290,22.6,.54)
    a,x,z=field(430,-2290,50,67)
    radius=np.hypot(x,z)
    theta=np.arctan2(z,x)
    for i,(rad,start,length) in enumerate(((24.7,-1.64,1.34),
                                         (25.9,-1.13,1.19),(24.1,.83,.86))):
        track=radius-rad+.41*np.sin(6*theta+i)
        taper=np.maximum(0.,1.-((theta-start)/length)**2)
        a[:,:,2]+=np.exp(-(track/.55)**2)*taper*rng.uniform(.36,1.36,track.shape)
    # Grease works down from the low side of the seat in two thin runs.
    for offset,length in ((6.7,23.),(10.3,16.)):
        t=np.clip((-z-17.)/length,0,1)
        line=(x-offset-3*t-.66*np.sin(t*7))/(1.86-.87*t)
        a[:,:,0]+=(.78*np.exp(-line*line)*(1.-t)*rng.uniform(.38,1.42,line.shape)
                   *np.clip(-z-14.,0,1))
    im=bpy.data.images.new(name,width,height,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(marks,0,1).ravel())
    im.update()
    im.pack()
    return im

def use_print(name,co,node,link,base_col,gloss):
    xyz=node('SeparateXYZ',-1780,-2827)
    link(co,xyz.inputs[0])
    coords=node('CombineXYZ',-1236,-2804)
    for j,(i,low,span) in enumerate(((0,-.536,1.152),(2,-2.531,.504))):
        scale=node('Math',-1528,-2800-j*232)
        scale.operation='MULTIPLY_ADD'
        scale.inputs[1].default_value=1./span
        scale.inputs[2].default_value=-low/span
        link(xyz.outputs[i],scale.inputs[0])
        link(scale.outputs[0],coords.inputs[j])
    tex=node('TexImage',-1020,-2790)
    tex.image=pressure_print()
    tex.extension='CLIP'
    link(coords.outputs[0],tex.inputs[0])
    split=node('SeparateColor',-676,-2760)
    link(tex.outputs[0],split.inputs[0])
    # Warm but very desaturated dirt, damaged grey primer and irregular gloss.
    for j,(i,col,rough) in enumerate(((0,(.253,.171,.136,1),.151),
                                     (1,(.513,.442,.356,1),.089),
                                     (2,(.261,.315,.321,1),-.137))):
        c=node('MixRGB',-395+218*j,-2625)
        c.blend_type='MULTIPLY'
        c.inputs[2].default_value=col
        link(split.outputs[i],c.inputs[0])
        link(base_col,c.inputs[1])
        base_col=c.outputs[0]
        q=node('Math',-397+214*j,-2945)
        q.operation='MULTIPLY_ADD'
        q.inputs[1].default_value=rough
        link(split.outputs[i],q.inputs[0])
        link(gloss,q.inputs[2])
        gloss=q.outputs[0]
    return base_col,gloss


def rim_rivets(side):
    """A small flush line where the inboard return laps over the liner.
    Leave space either side of the larger slotted quarter-turn catches."""
    if not side.near: return
    g=Batch(side,'LapRivets')
    # The round heads on the short runs are left in primer by the repair.
    rng=Random(7294)
    for i,(x,z) in enumerate(lap_positions()):
        r=.00496*rng.uniform(.951,1.065)
        p=V((x,DOOR_RAIL,z))+X*rng.uniform(-.00075,.00078)+Z*rng.uniform(-.001,.001)
        renewed=i in (5,6,9,26)
        rubbed=i in (0,4,8,11,19,31,34)
        head='primer' if renewed else 'fold' if rubbed else 'worn_enamel'
        collar='plate' if renewed else 'nut' if rubbed else 'primer'
        # The forward repair left one head bare and another painted
        # nearly flush. Older heads pick up a narrow dark arc downwind.
        if i==1:
            collar='fold'
            head='fold'
            r*=.928
        elif i in (12,19,24,30):
            collar='primer'
            head='primer'
        n=18 if z < -2.34 else 10
        g.turn(p,-Y,[(-.0006,r*1.24,'primer'),(.00006,r*1.27,collar),
                    (.00018,r*.96,collar),(.00046,r*.83,head),
                    (.00068,r*.43,head)],n)
        if i==1:
            scar(g,p-Y*.00074-Z*.00029,X,Z,r*1.43,.00125,'primer')
        if renewed or rubbed:
            b=p-Y*.00011
            scar(g,b-X*.006+Z*.00074,X,Z,.006,.00107,'primer')
            scar(g,b+X*.003-Z*.0034,X,Z,.0046,.00128,'oxide' if i==8 else 'nut')
    g.write(46)

def end_pressings(side):
    """After replacement of the forward rib the end closure and two
    low feet are a dull cadmium colour. Burnishing at the edge of the die."""
    if not side.near: return
    g=Batch(side,'RibHeels')
    for i,x in enumerate(RIB_X):
        material='faded' if i==0 else 'casting'
        c=V((x,.213,-2.401))
        # A crimp folded onto the hat, down from its web toward the bottom rail.
        turns=[(-.032,.022),(-.029,.015),(-.022,.01),(-.019,.001),
               (-.016,-.002),(-.012,-.004),(.012,-.004),(.016,-.002),
               (.019,.001),(.022,.010),(.029,.015),(.032,.022),
               (.029,.024),(.023,.021),(.016,.015),(.010,.003),
               (-.010,.003),(-.016,.015),(-.023,.021),(-.029,.024)]
        rings=[]
        for z,t in ((-.022,.0068),(-.018,.0024),(-.011,0),(.006,0),(.008,.0007)):
            rings.append([c+X*dx+Z*z+Y*(dy+t*max(0,1-dy/.022)) for dx,dy in turns])
        g.loft(rings,['nut',material,material,'alloy'],True)
        # Weep through the folded cap, shallow recess around a dark oval.
        rings=[]
        for t,d in ((.94,.0037),(.82,.00465),(.70,.0048),(.65,.0043)):
            rings.append([c-Y*d-Z*.002+X*.0105*t*cos(j*tau/20)
                          +Z*.0041*t*sin(j*tau/20) for j in range(20)])
        g.loft(rings,[material,'nut','plate'],False)
        g.face(rings[-1],'slot')
        for k in (-1,1):
            q=V((x+k*.031,.233,-2.411))
            g.turn(q,-Y,[(-.001,.0069,'plate'),(.0008,.0062,'nut'),
                  (.00143,.0056,material),(.0023,.0038,'alloy')],16)
        # Hairline scuffs flaring aft from the lower feet. Restrict them
        # to the flat before the formed edge turns under.
        for k in range(4):
            p=V((x+.057,.23792-k*.000019,-2.427+k*.0021))
            if i: p=V((x-.051,.23526-k*.000019,-2.422+k*.0026))
            u=(X+Z*(.152-.041*k)).normalized()
            scar(g,p,u,-Y.cross(u),.026+.005*k,.0009,'faded' if k==1 else 'plate')
    # Blunt punched returns at the two ends of the small repair plate.
    for x in (.339,.422):
        screw(g,(x,.23539,-2.404),-Y,.0063,'faded',x>.4)
    g.write(48)

def outer_rail(side):
    """The outward face seen edge on as the nose comes down.
    Taper the protection strip where it wraps the leading radius. The
    larger fastening lands match the two lower brackets on the inside."""
    if side.near: return
    g=Batch(side,'EdgeShoes')
    pts=[(-.527,.313),(-.521,.3155),(-.508,.3164),(-.474,.3164),
         (-.471,.3161),(-.467,.3159),(-.463,.315),(-.509,.311)]
    g.loft([[(x,y,z) for x,y in pts] for z in (-2.45,-2.322,-2.316,-1.116,-1.108,-.248,-.106)],
           ['fold','primer','worn_enamel','primer','fold','worn_enamel'],True)
    for j,z in enumerate((-2.29,-.46)):
        for i,x in enumerate(RIB_X):
            c=V((x,.31584,z))
            g.slab(c,X,Z,.148,.163,.002,'primer',.029,.0005)
            g.slab(c+Y*.0015,X,Z,.141,.155,.002,'worn_enamel',.026,.0006)
            g.slab(c+Y*.0027,X,Z,.061,.080,.0018,'fold',.012,.00051)
            for s in (-1,1):
                screw(g,c+Z*(.019*s)+Y*.0037,Y,.0088,'nut',s>0)
    # Two short seams, only as long as the fastened land, in the outer glaze.
    for x,z,l in ((-.390,-2.16,.191),(.461,-1.996,.159)):
        g.slab((x,.31567,z),X,Z,l,.007,.001,'primer',.002,.0003)
    # Low fretting of the lacquer aft of the replaceable metal toe.
    for i in range(3):
        p=V((-.317-.031*i,.31595+.00002*i,-2.376-i*.018))
        u=(X-Z*(.032+i*.015)).normalized()
        scar(g,p,u,Y.cross(u),.238-i*.057,.014-i*.002,'fold' if i else 'primer')
    g.write()


def rim_path(inset,y,worked):
    """Unequal radii: broad relief on the aft lower corner."""
    cx,cz=DOOR_X, (DOOR_TOP+DOOR_LOW)/2
    w,h=DOOR_W*.5-inset, DOOR_H*.5-inset
    points=[]
    for j,(a,b,r) in enumerate(((1,1,.084),(-1,1,.066),(-1,-1,.068),(1,-1,.119))):
        rad=max(.026,r-.78*inset)
        count=14 if worked else 7
        for k in range(count+1):
            t=pi*.5*(j+k/count)
            points.append((cx+(w-rad)*a+rad*cos(t), y,cz+(h-rad)*b+rad*sin(t)))
        if j==2 and worked:
            # A shallow bruise under the chipped paint. Keep the sealing
            # surface and the screw seats true. All distances in mm here.
            amount=exp(-(inset/.008)**2)
            # The increasing inset also shortens the straight between the
            # two corners. Stay beyond the end tangent on the innermost run.
            margin=max(0.,inset-.055)
            for mm,dent in ((-431,0),(-422,.16),(-414,.51),(-408,1.28),
                            (-402,1.41),(-399,1.35),(-389,.65),(-377,.38),
                            (-361,.27),(-328,.14),(-299,0)):
                points.append((mm*.001+margin,y,DOOR_LOW+inset+dent*.001*amount))
            # The bead is pinched into its gutter a little harder near
            # each lock. Preserve the machined seat and the outer envelope.
            k=exp(-((inset-.0568)/.0036)**2)
            for i in range(38):
                x=-.259+.019*i
                t=sum(exp(-((x-p)/.033)**2) for p in (-.205,.044,.193,.414))
                dy=k*(.00044*sin(65*x)+.00024*cos(101*x)+.00119*t-.00037)
                dz=k*(.00032*sin(48*x+2.)+.00047*t)
                points.append((x,y+dy,DOOR_LOW+inset+dz))
    return points

def door_screw(g,p,index):
    """Dished insert and two solid halves above the floor of a milled slot."""
    aged=index in (2,4,6,9,11,13)
    replaced=index in (10,14)
    mat=('burnish' if replaced else 'faded' if aged else 'nut')
    r=.0082 if not replaced else .00874
    face=.00162+g.rng.uniform(-.00018,.00032)
    cut=.105 if aged else .079 if replaced else .092
    a=g.rng.uniform(-1.5,1.5)
    axis=-Y
    u=X*cos(a)+Z*sin(a)
    v=axis.cross(u)
    close=index in LOWER_LOCKS
    if close:
        # Stamped washer, worn chamfer on the counterbore, dark well.
        ring='alloy' if replaced else 'seat' if aged else 'primer'
        g.turn(p,axis,[(-.001,r*1.42,'primer'),(.00016,r*1.43,'primer'),
            (.00028,r*1.35,'oxide' if aged else 'plate'),(.00025,r*1.27,ring),
            (.00073,r*1.21,ring),(.00083,r*1.137,'burnish'),
            (.00058,r*1.076,'plate'),(.00026,r*1.049,'slot'),
            (.00022,r*1.007,'seal'),(.00043,r*.987,mat),
            (.00069,r*.93,'slot')],32,a)
    else:
        g.turn(p,axis,[(-.001,r*1.42,'primer'),(.00016,r*1.43,'primer'),
            (.00034,r*1.31,'plate'),(.0005,r*1.10,'slot'),
            (.00019,r*1.01,'seal'),(.00043,r*.987,mat),
            (.00069,r*.93,'slot')],20,a)
    # Matching arcs and a slight bevel on both slot cheeks.
    for sign in (1,-1):
        def half(h,scale,half_gap):
            t=atan2(half_gap,sqrt(scale**2-half_gap**2))
            return [p+axis*h+(u*cos(q)+v*sin(q))*sign*(scale*r)
                    for q in [t+(pi-2*t)*j/12 for j in range(13)]]
        crown=[half(.00038,.961,cut*.84),half(face-.00032,.922,cut),
               half(face,.865,cut+.039)]
        if close:
            # Slight crown instead of a flat dark disc. Give the screwdriver
            # a flat land, rubbed bright along the loaded edge of the slot.
            crown.insert(1,half(face-.00053,.956,cut*.95))
            g.loft(crown,[mat,'alloy' if aged else 'seat','burnish' if replaced
                       else 'alloy','seat' if aged else 'alloy'],True,True)
        else:
            g.loft(crown,mat,True,True)
        if aged:
            q=p+axis*(face+.000056)
            g.face([q+(u*s+v*t)*r*sign for s,t in
                    ((-.721,cut+.06),(-.13,cut+.059),(-.445,cut+.118),(-.593,cut+.22))],'burnish')
    if aged or replaced:
        # A crescent where a driver has walked off the screw and lifted paint.
        turn=1 if g.rng.random()>.5 else -1
        arc=[]
        # A washer rubbed around its circumference on the new catch.
        # The older seats have a shorter bite in line with the slot.
        span=1.89 if replaced else .87 if index in (6,11) else .58
        center=-1.74 if replaced else .23*sin(index*3.7)
        gain=.24 if replaced else .91 if index==6 else .56
        for k in range(13):
            t=center+(k/12-.6)*span
            b=turn*(u*cos(t)+v*sin(t))
            scale=1.445+gain*sin(k*pi/12)*g.rng.uniform(.17,.52)
            arc.append([p+axis*.000122+b*r*e for e in (1.395,scale)])
        for f,t in zip(arc,arc[1:]):
            g.face([f[0],f[1],t[1],t[0]],
                   'repair' if replaced else 'primer' if index!=11 else 'oxide')
        a=center-(.204 if index in (2,6,11) else -.11)
        b=turn*(u*cos(a)+v*sin(a))
        q=axis.cross(b)
        if replaced:
            scar(g,p+b*r*1.62+axis*.00017,q,-b,.0074,.00069,'alloy')
        elif index in (2,6,11):
            scar(g,p+b*r*1.918+axis*.00017,b,q,.0082,.001,'nut')
        else:
            scar(g,p+b*r*1.62+axis*.00017,q,-b,.0047,.00078,'faded')

def tin_weave(mat):
    """The two sets of fine conductors go over two and under two, leaving
    a short crown and a shallow diagonal gap at each change of direction.
    Develop the weave on the braid before deformation so it follows the roll."""
    import numpy as np
    width,height=1536,116
    data=np.empty((height,width,4),dtype='float32')
    rng=np.random.default_rng(3719)
    # Distances in mm. The close camera resolves groups of wires.
    y=(np.arange(height,dtype='float32')[:,None]+.5)*16/height-8.
    x=(np.arange(width,dtype='float32')[None,:]+.5)*280/width
    t=x+.29*np.sin(x*.18)+.21*np.cos(x*.063+y*.34)
    r=y+.24*np.sin(x*.071)+.16*np.cos(x*.16-y*.33)
    a=( .714*t+.70*r)/1.909
    b=(-.687*t+.72*r)/1.931
    i,j=np.floor(a).astype(int),np.floor(b).astype(int)
    p,q=a-i-.5,b-j-.5
    over=((i+j)%4)<2
    # Packets of slightly different tint. A few strands still show the
    # colour of copper where rubbing has taken off the tin.
    shade=rng.uniform(.76,1.22,256)
    color=np.where(over,shade[i%256],shade[(-j+17)%256])
    strand=np.where(over,p,q)
    crown=np.sqrt(np.maximum(0,1.-(strand*1.975)**2))
    fine=.5+.5*np.cos(strand*6*pi)
    change=np.where(over,np.abs(q),np.abs(p))
    rise=np.clip(.63+(0.5-change)*2.51,0.,1.)
    height_field=(.9*crown+.1*fine)*rise
    fading=.9+.081*np.sin(t*.149)+.037*np.cos(r*.51+t*.26)
    rub=np.exp(-((t-76.)/8.)**2-((r+4.3)/2.8)**2)
    data[:,:,0]=np.clip(.107+.705*height_field*color*fading,0,1)
    data[:,:,1]=height_field
    data[:,:,2]=rub*(.17+.73*fine)
    data[:,:,3]=1.
    im=bpy.data.images.new('BAY_TinnedCopper',width,height,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    tree=mat.node_tree
    bs=tree.nodes.get('Principled BSDF')
    def node(t,x,y):
        n=tree.nodes.new('ShaderNode'+t)
        n.location=x,y
        return n
    uv=node('UVMap',-1577,971)
    uv.uv_map='BAY_Axial'
    tex=node('TexImage',-1294,983)
    tex.extension='EXTEND'
    tex.image=im
    split=node('SeparateColor',-906,978)
    link=tree.links.new
    link(uv.outputs[0],tex.inputs[0])
    link(tex.outputs[0],split.inputs[0])
    col=node('MixRGB',-554,970)
    col.inputs[1].default_value=shared._linear('#424345')
    col.inputs[2].default_value=shared._linear('#A3A398')
    link(split.outputs[0],col.inputs[0])
    tarnish=node('MixRGB',-127,842)
    tarnish.inputs[2].default_value=shared._linear('#795538')
    link(split.outputs[2],tarnish.inputs[0])
    link(col.outputs[0],tarnish.inputs[1])
    link(tarnish.outputs[0],bs.inputs['Base Color'])
    bump=node('Bump',111,-431)
    bump.inputs['Distance'].default_value=.00048
    bump.inputs['Strength'].default_value=.71
    link(split.outputs[1],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    bs.location=(451,247)
    tree.nodes.get('Material Output').location=(773,224)


def bonding_strap(side):
    """Reconstructed electrical bond between old rib and bottom crossrail.
    Take both feet under existing fasteners. A short free belly takes up
    the relative motion between dissimilar parts, clear of the hydraulic run."""
    g=Batch(side,'BondTerminals')
    w=-Y
    def foot(p,d,mat):
        u=d.normalized()
        v=w.cross(u)
        path=[(.012*cos(pi*(.5+i/16)),.012*sin(pi*(.5+i/16))) for i in range(17)]
        path.extend([(.009,-.0116),(.019,-.009),(.029,-.0087),
                     (.029,.0087),(.019,.009),(.009,.0116)])
        outline(g,p+w*.00076,u,v,path,.00182,mat,.00041)
        g.turn(p,w,[(.0011,.0106,'oxide'),(.00168,.0106,'nut'),
                       (.00212,.0094,'seat')],24)
        # Pressing of the crimp leaves two bites across the flats of the sleeve.
        forming=[(.018,.00121,.002,.0168),(.024,.003,.0028,.0168),
            (.029,.0057,.004,.0168),(.032,.006,.0067,.0178),
            (.034,.006,.0072,.0186),(.036,.006,.0062,.0188),
            (.038,.006,.0062,.0189),(.040,.006,.0072,.0185),
            (.043,.006,.0072,.0185),(.045,.006,.0061,.0187),
            (.047,.006,.0061,.0187),(.049,.006,.0072,.0185),
            (.0514,.006,.0071,.0184),(.052,.006,.0062,.0174)]
        rings=[rect(p+u*t+w*h,v,w,width,b,min(.0021,b*.45),3)
               for t,h,b,width in forming]
        g.loft(rings,[mat,mat,mat,'nut',mat,'plate','nut',mat,
                       mat,'plate','nut',mat,'alloy'],True)
        q=p+u*.052+w*.006
        g.slab(q,v,w,.015,.0042,.00136,'oxide',.0019,.00028)
        return q-u*.00062,u
    a,t=foot(V((-.390,.211,-2.377)),X*.775-Z*.632,'faded')
    b,s=foot(V((-.177,.2085,-2.29)),-X*.124-Z*.992,'nut')
    g.write()
    g=Batch(side,'TinBraid')
    # Round off the two long edges. A small twist carries the reflection
    # along the weave as the centre rolls towards and away from the liner.
    nu=156
    points=[]
    for i in range(nu+1):
        h=i/nu
        d=1-h
        p=a*(d**3)+(a+t*.081)*(3*d*d*h)+(b+s*.124)*(3*d*h*h)+b*(h**3)
        points.append(p-Y*(.022+.008*h)*sin(pi*h)**2)
    radius=[(-.0068,0),(-.00654,-.00099),(-.006,-.00137),(0,-.00163),
            (.006,-.00137),(.00654,-.00099),(.0068,0),(.00654,.00099),
            (.006,.00137),(0,.00163),(-.006,.00137),(-.00654,.00099)]
    rings,uv=[],[]
    dist=0
    for i,p in enumerate(points):
        u=(points[min(nu,i+1)]-points[max(i-1,0)]).normalized()
        v=w.cross(u).normalized()
        n=u.cross(v)
        bend=.67*sin(pi*i/nu)*cos(3.8*i/nu)
        v,n=v*cos(bend)+n*sin(bend),n*cos(bend)-v*sin(bend)
        if i: dist+=(p-points[i-1]).length
        # Faintly scalloped edges from the dressing of the wire bundles.
        rings.append([p+v*(r*(1+.033*cos(2.784*i+158*r)))+n*h
                      for r,h in radius])
        uv.extend([(dist/.280,.5+r/.016) for r,h in radius])
    g.loft(rings,'tinned',True)
    ob=g.write(62)
    layer=ob.data.uv_layers.new(name='BAY_Axial')
    for loop in ob.data.loops:
        layer.data[loop.index].uv=uv[loop.vertex_index]
    tin_weave(side.paints['tinned'])

    # Decompose a small swing about the line between the ferrules into two
    # shape keys. Exact length at the samples. Neither end pulls off its seat.
    axis=(b-a).normalized()
    ob.shape_key_add(name='BAY_Rest',from_mix=False)
    keys=ob.data.shape_keys
    keys.name='BAY_BondMotion'
    def response(f):
        h=f-base.REAR
        load=base.smooth((h-2)/19)
        gust=.040*sin(.689*f+.57*sin(.327*f))+.028*sin(1.123*f+2.13)
        def impulse(k,a,freq,fall):
            d=max(0.,h-k)
            return a*sin(d*freq)*exp(-d/fall)
        # A more sustained lower-frequency component follows the load and
        # rebound of the main post. The end of the shot sees its last swings.
        rolling=.061*sin(.604*h+.49*sin(.21*h))+.024*sin(1.392*h-.8)
        return (gust*(1-.77*load)+rolling*load+impulse(.21,.157,1.213,5.7)
              +impulse(4.33,.215,1.074,8.2)+impulse(12.31,-.107,.923,7.3)
              +impulse(21.05,.119,.773,15.3))
    for j,name in enumerate(('Roll','Set')):
        sk=ob.shape_key_add(name='BAY_'+name,from_mix=False)
        sk.slider_min=-1.
        for point,p in zip(sk.data,g.V):
            radial=(p-a)-axis*(p-a).dot(axis)
            point.co=p+(axis.cross(radial) if j==0 else -radial)
        vals=((f,sin(response(f)) if not j else 1-cos(response(f))) for f in range(-2,390))
        base._keys(keys,sk.path_from_id('value'),0,vals,absolute=False)
    base.sync(keys)


def seal_join(g):
    """The two ends of the weather strip overlap on the straight lower run."""
    edge=[(.0518,.256),(.053,.253),(.054,.252),(.055,.2504),(.057,.2493),
          (.059,.2495),(.0616,.250),(.064,.2495),(.064,.254),(.055,.259)]
    # A very short rubber sleeve steps over the joint. No square cut end
    # catching the slipstream. The last turn is tucked under the liner.
    rows=[]
    for x,t in ((-.022,.004),(-.020,.0011),(-.019,0),(-.016,0),
                (-.015,.00061),(.012,.0002),(.0128,-.00017),(.014,.0002),(.015,.0025)):
        rows.append([(SPLICE_X+x-.56*(d-.058),y+t,DOOR_LOW+d) for d,y in reversed(edge)])
    g.loft(rows,['seal','seal','bead','seal','bead','liner','bead','seal'],True)

def fairing(side):
    g=Batch(side,'EnamelReturn')
    section=[
        (.031,.3155,'pale'),(.016,.3155,'pale'),(.009,.3142,'pale'),
        (.003,.310,'pale'),(.0007,.304,'pale'),(0,.299,'pale'),
        (0,.296,'fold'),(.00051,.295,'primer'),(.00051,.2938,'fold'),
        (0,.2929,'worn_enamel'),(0,.271,'worn_enamel'),
        (.0012,.264,'worn_enamel'),(.004,.2595,'worn_enamel'),(.009,.256,'worn_enamel'),
        (.015,DOOR_RAIL,'worn_enamel'),(.043,DOOR_RAIL,'worn_enamel'),(.047,.255,'primer'),
        (.050,.257,'plate'),(.052,.261,'seal'),(.057,.261,'seal'),(.059,.253,'seal'),
        (.062,.251,'liner'),(.064,.249,'liner'),(.071,.241,'liner'),
        (.074,.239,'liner'),(.080,LINER_Y,'liner'),(.087,LINER_Y,'liner')]
    if side.near:
        # A small folded return under the edge of the enamel, the gap
        # behind it and a D-section strip compressed against the liner.
        section[16:21]=[
            (.045,.2543,'fold'),(.0464,.2549,'seat'),(.0476,.2559,'primer'),
            (.0486,.2586,'plate'),(.049,.2606,'slot'),(.052,.261,'seal'),
            (.0538,.2578,'seal'),(.0544,.2541,'bead'),(.0552,.2526,'bead'),
            (.0567,.2518,'bead'),(.058,.2517,'bead'),(.0597,.2522,'seal'),
            (.0607,.2533,'seal'),(.0615,.2532,'plate')]
    g.loft([rim_path(d,y,side.near) for d,y,m in section],[m for d,y,m in section],True)
    if not side.near:
        # The outer cap of the rolled return is the whole white field between
        # the two shoes. Only this surface is seen from the port bow.
        g.ids[0]=g.mats.setdefault('face_paint',len(g.mats))
    if side.near:
        seal_join(g)
    g.write(45)
    g=Batch(side,'DoorLocks')
    assert len(DOOR_FASTENERS)==LIP_SCREWS
    for i,(x,z) in enumerate(DOOR_FASTENERS):
        x+=g.rng.uniform(-.00054,.00054)
        z+=g.rng.uniform(-.00059,.00059)
        p=V((x,DOOR_RAIL,z))
        if side.near:
            door_screw(g,p,i)
        else:
            screw(g,p,-Y,.0081,'faded' if i in (4,11) else 'nut',i in (2,6,10,11))
    g.write()

def outer_skin(side):
    """More nearly flush on the lacquer side. Seen edge-on in the wide view."""
    g=Batch(side,'FlushSkin')
    outer=.3155
    for x,z in DOOR_FASTENERS:
        # Small inward shift to clear the rolled edge.
        p=V((x*.969,outer,z*.992))
        g.turn(p,Y,[(-.0005,.0103,'primer'),(.00036,.0101,'fold'),
              (.0006,.0085,'fold')],12)
    if not side.near:
        g.write()
        return
    for x in RIB_X:
        for z in (-.46,-2.29):
            g.slab((x,outer+.00019,z),X,Z,.067,.084,.001,'fold',.014,.00032)
            for dz in (-.019,.019):
                screw(g,(x,outer+.00068,z+dz),Y,.0077,'primer')
    g.write()

def liner_pressings(side):
    """Drawn into the same sheet between the mounts. Deepest at the ends."""
    g=Batch(side,'PressedWeb')
    for z,length in ((-.903,.641),(-1.755,.761)):
        rings=[]
        for d,h in ((0,-.0003),(.006,.0007),(.009,.002),(.016,.010),
                    (.022,.012),(.037,.012),(.044,.010),(.052,.003),(.061,.0015)):
            rings.append(rect(V((.033,LINER_Y-h,z)),X,Z,.666-2*d,length-2*d,.097-d))
        g.loft(rings,['liner','plate','liner','casting','liner','plate','liner','liner'])
        g.face(rings[-1],'liner')
        # The rivets belong to the folded sides, clear of the drawn corners.
        for x in (-.273,.339):
            for dz in (-length*.303,length*.303):
                g.turn(V((x,.226,z+dz)),-Y,[(-.00088,.007,'steel'),(.00078,.0065,'nut'),
                       (.00172,.0056,'plate'),(.002,.0034,'plate')],14)
    # Short stamped webs tie the heel of each rib into the chordwise rail.
    for j,x in enumerate(RIB_X):
        u=X*(1 if not j else -1)
        v=Z*(1 if not j else -1)
        for z in (-.46,-2.29):
            c=V((x,.209,z))
            exposed=side.near and j==1 and z< -2.
            shape=[(-.016,-.078),(.007,-.078),(.048,-.048),(.067,-.036),
                   (.067,.029),(.048,.038),(.006,.079),(-.016,.079)]
            outline(g,c,u,v,shape,.008,'web' if exposed else 'faded' if side.near and j==0 else 'casting',
                    .0017,True)
            for h in (-.052,.052):
                if exposed:
                    # Localise the tooling marks to these screws. Advance
                    # the shared sequence once, as for a plain screw.
                    state=g.rng.getstate()
                    door_screw(g,c+Z*h-Y*.004,2 if h<0 else 0)
                    g.rng.setstate(state)
                    g.rng.random()
                else:
                    screw(g,c+Z*h-Y*.004,-Y,.0067,'nut',h<0 and j==0)
            p=c+u*.03-Y*.004
            if exposed:
                g.turn(p,-Y,[(-.002,.022,'casting'),(.0004,.022,'oxide'),
                    (.0006,.021,'web'),(.0016,.0206,'alloy'),(.0028,.0195,'aged_ring'),
                    (.003,.0189,'aged_ring'),(.003,.0161,'steel'),(.0028,.0153,'plate'),
                    (.0021,.0149,'nut'),(.002,.013,'plate')],32)
            else:
                g.turn(p,-Y,[(-.002,.022,'casting'),(.0004,.022,'plate'),
                      (.003,.019,'steel'),(.003,.016,'nut'),(.002,.013,'plate')],20)
            hexhead(g,p-Y*.002,-Y,.0094,detailed=exposed)
    g.write()

def ribs(side):
    # Hat section, drawn down at its ends. Darkened first rib from an older panel.
    g=Batch(side,'LinerStringers')
    for j,x in enumerate(RIB_X):
        metal='faded' if side.near and j==0 else 'casting'
        for sign in (-1,1):
            g.slab((x+sign*.028,.236,-1.273),X,Z,.024,2.316,.006,metal,.009,.0013)
        g.loft([rect(V((x,y,-1.27)),X,Z,w,h,min(.016,w*.43)) for y,w,h in (
            (.239,.052,2.347),(.231,.052,2.347),(.218,.036,2.328),(.213,.032,2.322),
            (.211,.026,2.315))],metal,True)
        for k,z in enumerate((-.185,-.782,-1.246,-1.852,-2.377)):
            y=.20894 if side.near and j==0 and k==4 else .211
            screw(g,(x,y,z),-Y,.0068,'plate' if j else 'nut', k==4)
    for z in (-.46,-2.29):
        c=V((0,0,z))
        g.slab((.035,.233,z),X,Z,.792,.118,.014,'plate',.022,.0018)
        g.slab((.035,.219,z),X,Z,.742,.083,.021,'casting',.019,.0028)
        for x in (-.303,-.177,.2,.366):
            y=.20661 if side.near and x==-.177 and z==-2.29 else .209
            hexhead(g,V((x,y,z)),-Y,.012)
        g.slab((0,.215,z),X,Z,.185,.156,.033,'casting',.039,.004)
        g.turn(c,Y,[(.121,.051,'casting'),(.159,.064,'casting'),
           (.174,.064,'plate'),(.177,.055,'nut'),(.192,.055,'plate'),
           (.196,.069,'casting'),(.208,.071,'casting')],24)
    g.write()

def scar(g,c,u,v,width,height,metal):
    """A chipped margin, irregular at both ends. Slight bias towards one edge."""
    rings=[]
    count=max(8,min(52,int(width/.0011)))
    for i in range(count+1):
        a=i/count
        h=height*max(.018,max(0.,sin(pi*a))**.38)*g.rng.uniform(.48,1.15)
        d=g.rng.uniform(-.19,.14)*height+height*(.105*cos(a*7)+.087*sin(a*21))
        rings.append([V(c)+u*((a-.5)*width)+v*(d+h*t) for t in (-.34,.66)])
    for first,last in zip(rings,rings[1:]):
        g.face([first[0],last[0],last[1],first[1]],metal)

def doubler(side):
    """A small corner repair, clipped behind the heel of the aft rib."""
    if not side.near: return
    g=Batch(side,'LinerDoubler')
    c=V((.405,LINER_Y-.001,-2.391))
    profile=[(-.131,-.022),(-.119,-.042),(.059,-.042),
             (.082,-.039),(.096,-.033),(.106,-.021),(.11,-.009),
             (.11,.092),(.095,.109),(.019,.109),(-.014,.079),
             (-.067,.066),(-.103,.032)]
    outline(g,c,X,Z,profile,.0032,'repair',.00086,True)
    for dx,dz in ((-.105,-.022),(-.031,-.024),(.091,-.009),(.095,.066),(-.047,.035)):
        p=c+X*dx+Z*dz-Y*.0016
        g.turn(p,-Y,[(-.0006,.0099,'plate'),(.00004,.0097,'plate'),
             (.00036,.0091,'faded'),(.00034,.0067,'alloy'),(.00086,.0066,'nut'),
             (.00148,.0057,'alloy'),(.00191,.0039,'nut'),(.00206,.0023,'alloy')],20)
    # Cold chisel skids following the side the insert was lifted from.
    for n in range(5):
        u=(X*.91+Z*(.29+.069*n)).normalized()
        q=c-X*(.086-.003*n)+Z*(.003*n)-Y*(.00168+.00003*n)
        scar(g,q,u,-u.cross(-Y),.033+.003*n,.00065+.0002*n,'alloy' if n%2 else 'nut')
    g.write()

def fairing_wear(side):
    g=Batch(side,'LostPrimer')
    if side.near:
        # One glancing blow. Paint left between separate bites, a short
        # glint through the primer and a dusting of little flakes to the rear.
        for i,(x,z,width,height,metal) in enumerate((
            (-.417,-2.510,.012,.0019,'primer'),
            (-.402,-2.511,.019,.0046,'primer'),
            (-.389,-2.512,.014,.0034,'primer'),
            (-.376,-2.511,.009,.0026,'primer'),
            (-.368,-2.511,.005,.0016,'primer'),
            (-.403,-2.512,.0055,.0023,'alloy'),
            (-.398,-2.512,.002,.0011,'burnish'),
            (-.409,-2.512,.004,.0012,'casting'),
            (-.391,-2.510,.005,.0023,'faded'),
            (-.395,-2.513,.0021,.002,'alloy'),
            (-.352,-2.509,.014,.0013,'primer'),
            (-.341,-2.508,.004,.0008,'nut'))):
            scar(g,(x,.25392-.000027*i,z),X,Z,width,height,metal)
        for j in range(34):
            x=g.rng.uniform(-.42,-.357)
            z=-2.5115+g.rng.uniform(-.0031,.0036)
            h=g.rng.uniform(.00017,.0008)
            c=V((x,.25356-j*.000003,z))
            g.face([c+h*(dx*X+dz*Z) for dx,dz in
                    ((-1.5,-.3),(.28,-.85),(1.17,.61),(-.6,.86))],
                   'primer' if j%4 else 'faded')
        for j in range(5):
            q=V((-.422+.017*j,.25394,-2.506+g.rng.uniform(-.0013,.0012)))
            u=(X+Z*g.rng.uniform(-.079,.071)).normalized()
            scar(g,q,u,-Y.cross(u),g.rng.uniform(.006,.019),.00084,'primer')
        scar(g,(.371,.282,-2.53014),X,-Y,.085,.0117,'primer')
        scar(g,(.359,.282,-2.53026),X,-Y,.039,.006,'alloy')
        scar(g,(.335,.287,-2.53031),X,-Y,.027,.00135,'nut')
        scar(g,(.434,.279,-2.53022),X,-Y,.053,.0025,'primer')
    else:
        scar(g,(-.53513,.282,-1.637),Z,Y,.074,.008,'primer')
    g.write()

def plate(side):
    """Curved anodised inspection tag. Short serial, ruled fields, no maker."""
    g=Batch(side,'Inspection')
    th=radians(187)
    z=-1.932
    def xyz(s,t,d):
        return polar(th+s/.162)*(.162+d)+Z*(z+t)
    def ribbon(a,b,h1,h2,d,name):
        count=max(1,int((b-a)/.005))
        for k in range(count):
            s=a+(b-a)*k/count
            t=a+(b-a)*(k+1)/count
            g.face([xyz(s,h1,d),xyz(t,h1,d),xyz(t,h2,d),xyz(s,h2,d)],name)
    def stroke(x,y,a,b,weight,m='alloy',d=.00251):
        n=V((y-b,a-x)).normalized()*(weight/2)
        g.face([xyz(q+n.x*t,h+n.y*t,d) for q,h,t in ((x,y,-1),(a,b,-1),(a,b,1),(x,y,1))],m)
    # A pressed metal rim sits directly on the cylinder. Segment the long
    # edges too, so the label follows the curvature between the rivets.
    def stamp_row(inset,offset):
        loop=shared._perimeter(0,0,.146-2*inset,.088-2*inset,.008-inset,5)
        path=[]
        for j,(s,t) in enumerate(loop):
            u,v=loop[(j+1)%len(loop)]
            count=28 if j in (5,17) else 1
            for i in range(count):
                path.append(xyz(s+(u-s)*i/count,t+(v-t)*i/count,offset))
        return path
    rows=[stamp_row(i,d) for i,d in
          ((0,-.00033),(0,.00125),(.00052,.0018),(.00225,.0018),
           (.00279,.0021),(.00315,.0021))]
    g.loft(rows,['steel','nut','plate','faded','tag'])
    # Bridge matched points along the top and bottom arcs, including corners.
    start,end=len(g.V)-len(rows[-1]),len(g.V)-1
    for i in range(len(rows[-1])//2-1):
        g.add((start+i,start+i+1,end-i-1,end-i),'tag',True)
    for h in (-.028,-.015,-.002,.011,.032):
        ribbon(-.050,.050,h-.00065,h+.00065,.0026,'faded')
    for s in (-.05,-.006,.018,.05):
        ribbon(s-.00059,s+.00059,-.028,.011,.00275,'nut')
    for s in (-.060,.060):
        for t in (-.031,.031):
            screw(g,xyz(s,t,.002),polar(th+s/.162),.0046,'nut',s>0 and t<0)
    # N° 001 stamped under a crimp, plus short entries in the left column.
    stamp=[[(0,0),(0,1),(.7,0),(.7,1)],
           [(1.1,.55),(1.1,.92),(1.44,.92),(1.44,.55),(1.1,.55)],
           [(4.23,.7),(4.55,1),(4.55,0)],[(4.27,0),(4.83,0)]]
    for l in (2.12,3.17):
        stamp.append([(l,.15),(l,.85),(l+.14,1),(l+.47,1),(l+.61,.85),
                      (l+.61,.15),(l+.47,0),(l+.14,0),(l,.15)])
    for letter in stamp:
        for (x,y),(a,b) in zip(letter,letter[1:]):
            stroke(x*.012-.048,.016+y*.012,a*.012-.048,.016+b*.012,.00235,'sand')
    for i,h in enumerate((-.011,-.024,.002)):
        for j in range(5-i):
            s=-.045+j*.0069
            ribbon(s,s+g.rng.uniform(.003,.0057),h,h+g.rng.uniform(.004,.008),.0024,'faded')
    for i in range(10):
        y=g.rng.uniform(-.034,.026)
        x=.049+g.rng.uniform(-.009,.004)
        stroke(x,y,.067,y+g.rng.uniform(-.011,.005),g.rng.uniform(.0006,.0024),'nut',.003)
    g.write()

def outline(g,c,u,v,pts,d,mat,e=.0015,rolled=False):
    """Bevel the sides of a machined outline defined CCW in u,v."""
    vv=[V((x,y)) for x,y in pts]
    inward=[]
    for i,p in enumerate(vv):
        a=(p-vv[i-1]).normalized()
        b=(vv[(i+1)%len(vv)]-p).normalized()
        t=(a+b)/max(.1,1+a.dot(b))
        inward.append(V((-t.y,t.x)))
    w=u.cross(v)
    rows=[]
    arc=[(-d*.5,e),(-d*.5+e,0),(d*.5-e,0),(d*.5,e)]
    if rolled:
        section=[(d*.5-e+e*sin(j*pi/6),e*(1-cos(j*pi/6))) for j in range(4)]
        arc=[(-height,dr) for height,dr in section[::-1]]+section
    for z,r in arc:
        rows.append([V(c)+w*z+u*p.x+v*p.y for p in (a+b*r for a,b in zip(vv,inward))])
    g.loft(rows,mat,True,rolled)

def lug(g,center,axis,into,r,thick,length,mat,heel=.77):
    """Circular eye carried into a tang. Pin dimensions govern the bridge."""
    u=(into-axis*axis.dot(into)).normalized()
    v=axis.cross(u)
    fine=g.env.near and center.z < -1.
    n = 32 if fine else 16
    path=[(r*cos(pi*(.5+i/n)),r*sin(pi*(.5+i/n))) for i in range(n+1)]
    path+=[(length*.47,-r*.91),(length*.89,-r*heel),(length,-r*heel*.86),
           (length,r*heel*.86),(length*.89,r*heel),(length*.47,r*.91)]
    outline(g,center,u,v,path,thick,mat,min(.0053,.073*r),fine)

def split_pin(g,c,axis,r):
    """Split cotter seated transversely through the end of an exposed spindle."""
    u,v,w=basis(axis)
    a=g.rng.uniform(-1.21,1.04)
    x=u*cos(a)+v*sin(a)
    y=axis.cross(x)
    # A split pin bears on the slots of the nut. Mill all six into its crown,
    # with a little running clearance on either side of the folded wire.
    for j in range(6):
        t0=j*tau/6
        sector=[]
        for i in range(6):
            b=t0+.202+(tau/6-.404)*i/5
            sector.append((r*.282*cos(b),r*.282*sin(b)))
        for i in range(5,-1,-1):
            b=t0+.201+(tau/6-.402)*i/5
            sector.append((r*.221*cos(b),r*.221*sin(b)))
        outline(g,c-w*(r*.017),x,y,sector,r*.102,
                'nut' if j!=2 else 'alloy',r*.006,True)
    def path(points):
        # The flattened legs of the cotter turn in a plane normal to the pin.
        rings=[]
        for i,(xx,yy) in enumerate(points):
            q=points[max(i-1,0)]
            t=points[min(i+1,len(points)-1)]
            perp=(y*(t[0]-q[0])-x*(t[1]-q[1])).normalized()
            p=c+r*(x*xx+y*yy)
            rings.append([p+r*.0175*(perp*cos(tau*j/8)+w*sin(tau*j/8)) for j in range(8)])
        g.loft(rings,'alloy',True)
    hook=[(.35+.066*cos(.69*pi-j*1.38*pi/16),.063*sin(.69*pi-j*1.38*pi/16)) for j in range(17)]
    path([(-.478,.145),(-.372,.099),(-.308,.046),(-.279,.023),(-.232,.018),
          (.214,.018),(.256,.021),(.284,.033)]+hook+
         [(.284,-.031),(.260,-.020),(.225,-.018),(-.235,-.018),(-.293,-.028),
          (-.342,-.057),(-.397,-.131)])

def eye_fillet(g,q,axis,r):
    """Meniscus at the loaded side of a counterbore. Narrow excess on the land."""
    u=Z.cross(axis)
    v=Z
    rings=[]
    # The stationary lip of the bronze bush is recessed 3 mm.
    for j in range(34):
        t=j/33
        a=pi*1.5+(t-.55)*2.11
        direction=u*cos(a)+v*sin(a)
        radius=(.00017+.00173*sin(pi*t)**1.35)*g.rng.uniform(.73,1.07)
        c=q+direction*(r*.569)+axis*.0091
        rings.append([c+radius*(direction*1.29*sin(tau*i/10)+axis*cos(tau*i/10))
                      for i in range(10)])
    g.loft(rings,'grease',True)
    smears=[]
    for j in range(42):
        t=j/41
        a=pi*1.5+(t-.41)*1.51
        b=u*cos(a)+v*sin(a)
        width=.052*max(.01,sin(t*pi))**.44*g.rng.uniform(.41,1.12)
        smears.append([q+axis*(.00393-.005*r)+b*r*(.854+dr) for dr in (0,width)])
    for a,b in zip(smears,smears[1:]):
        g.face([a[0],a[1],b[1],b[0]],'oxide')

def washer_wear(g,q,axis,r):
    """The washer turns against the tightened nut. Mark only the exposed
    annulus. At the end of the pin show the edge of a tool and a rubbed lip."""
    u=Z.cross(axis)
    v=Z
    rng=Random(131+int(r*1e3))
    # Local radii and depths, measured from the pin profile.
    levels=(.01+r*.34*.29,.01+r*.424,.012)
    for level,R,start,sweep,width,mat in (
            (0,.325, -2.28,1.91,.049,'oxide'),
            (0,.376, -2.58,1.38,.017,'plate'),
            (0,.369, -1.93,1.19,.009,'bronze'),
            (0,.349,  1.28,2.04,.013,'steel'),
            (0,.384,   .91,1.59,.009,'burnish'),
            (1,.110,  -.51,1.93,.015,'alloy'),
            (1,.158, -2.19,1.38,.011,'nut'),
            (1,.091, -2.64,1.79,.019,'inconel'),
            (2,.666, -1.01, .64,.014,'nut')):
        n=24
        edge=[]
        for j in range(n+1):
            h=j/n
            t=start+sweep*h
            b=u*cos(t)+v*sin(t)
            worn=width*max(.025,sin(h*pi))**.48*rng.uniform(.38,1.19)
            rad=R+.0047*sin(5*t+.74)
            edge.append([q+b*r*(rad+k*worn)+axis*(levels[level]+.000082)
                         for k in (-.27,.73)])
        for a,b in zip(edge,edge[1:]):
            g.face([a[0],a[1],b[1],b[0]],mat)
    for j in range(5):
        p=q+axis*(levels[1]+.00013+j*.000014)+r*(u*(-.097-.008*j)+v*(.049+.012*j))
        d=(u-v*(.11+j*.055)).normalized()
        scar(g,p,d,axis.cross(d),r*(.096-.012*j),.00068,'plate' if j%2 else 'alloy')
    # A little dried grease against the seat of the washer.
    for j in range(23):
        t=rng.uniform(-2.54,-.71)
        b=u*cos(t)+v*sin(t)
        d=axis.cross(b)
        p=q+axis*(levels[0]+.00015+.000003*j)+r*b*rng.uniform(.334,.386)
        size=rng.uniform(.00017,.00071)
        g.face([p+size*(b*x+d*y) for x,y in ((-1.,-.12),(-.3,-1.45),(.74,-.27),(.49,1.55))],
               'grease' if j%3 else 'oxide')


def pin(g,p,axis,r,width,oil=False,plain=False):
    """Machined pin cap, washer shoulder, locking nut, sprung cotter."""
    g.env.pins+=1
    o = 'grease' if oil else 'slot'
    q=p+axis*(width*.5)
    close = g.env.near and not plain and p.z < -1.
    shoulder='aged_ring' if close else 'nut'
    res=64 if close else (32 if g.env.near else 20)
    g.turn(q,axis,[(-width,r*.61,'steel'),(0,r*.61,o),(.0004,r*.84,o),
                   (.003,r*.86,'alloy' if close else 'plate'),(.0048,r*.855,shoulder),(.007,r*.75,shoulder),
                   (.010,r*.73,'alloy'),(.012,r*.70,'steel'),(.012,r*.61,'steel'),
                   (.009,r*.58,o),(.0091,r*.44,'nut')],res)
    if oil:
        eye_fillet(g,q,axis,r)
        if close:
            thrust_bush(g,q,axis,r)
            washer_wear(g,q,axis,r)
    g.rod(p-axis*(width*.5-.004),p-axis*(width*.5+.012),r*.74,'plate',res//2,.002)
    if plain:
        g.rod(q+axis*.008,q+axis*.014,r*.41,'alloy',24)
        screw(g,q+axis*.014,axis,.011,'plate',oil)
    else:
        seat=q+axis*.01
        hexhead(g,seat,axis,r*.34,'nut')
        cap=[(.296,.222,'steel'),(.399,.222,'alloy'),(.417,.212,'nut'),
             (.423,.201,'alloy'),(.425,.181,'nut'),(.424,.171,'plate'),
             (.424,.081,'nut'),(.421,.069,'casting'),(.403,.05,'slot')]
        if close:
            cap[5:6]=[(.424,.171,'aged_ring'),(.424,.151,'steel'),
                      (.423,.146,'nut'),(.424,.141,'aged_ring')]
        g.turn(seat,axis,[(r*d,r*t,m) for d,t,m in cap],res//2)
        if close:
            split_pin(g,seat+axis*(r*.358),axis,r)

def webs(g,p,axis,into,r):
    # A raised tang blends down to the barrel in a radiused shoulder.
    u=(into-axis*axis.dot(into)).normalized()
    v=axis.cross(u)
    c=p+axis*r*1.012
    s=[(.18,-.618),(.64,-.564),(1.18,-.589),(1.49,-.668),(1.68,-.705),
       (1.769,-.69),(1.828,-.618),(1.85,-.490),(1.85,.486),(1.817,.581),
       (1.755,.66),(1.64,.698),(1.46,.637),(1.25,.598),(.64,.57),(.18,.616)]
    outline(g,c,u,v,[(a*r,b*r) for a,b in s],r*.193,'casting',r*.061,True)
    if g.env.near: fillet_heel(g,c,u,v,r)
    g.turn(c,axis,[(-.003,r*.925,'casting'),(.0008,r*.94,'casting'),
                   (.0024,r*.936,'casting'),(.0038,r*.901,'steel'),
                   (.0038,r*.86,'plate'),(.0003,r*.82,'plate')],48 if g.env.near else 24,cap=False)
    # Hardened stop on one cheek. Screw seat is machined through the casting.
    q=c+u*r*1.176+v*r*.007+axis*r*.092
    g.turn(q,axis,[(-.003,r*.225,'plate'),(.001,r*.21,'casting'),
                   (.0025,r*.19,'nut')],24)
    screw(g,q+axis*.0025,axis,.127*r,'nut',True)

def clevis(g,p,axis,into,rod,r,oil=False):
    # A pair of ears around the end forging. Keep the fork on the fixed side.
    folding=p.y < -1
    for sign in (-1,1):
        lug(g,p+axis*(r*.78*sign),axis,into,r,r*.47,
            r*(1.63 if folding else 2.22),'casting',.64 if folding else 1.05)
    lug(g,p,axis,rod,r*.86,r*.98,r*1.47,'alloy',.56)
    for sign in (-1,1):
        g.rod(p+axis*(r*.48*sign),p+axis*(r*.56*sign),r*.75,
              'bronze' if oil else 'plate',22,.001)
    if not folding:
        webs(g,p,axis,into,r)
    pin(g,p,axis,r,2.034*r,oil)

STAY_A=V((-.064,-.238,-1.615))
STAY_B=V((-.012,-1.24,-.54))

def compression_member(g,p,q,a,b,rubbed):
    w=q-p
    h=w.length
    tip='burnish' if rubbed else 'nut'
    # The knuckle has to swallow both ears. Bring the full shoulder down
    # over their heels before necking into the slender tube.
    if p.y < -1:
        root=[(a*1.17,a*.65,'casting'),(a*1.27,a*1.16,'casting'),
              (a*1.38,a*1.24,'casting'),(a*1.60,a*1.24,'casting'),
              (a*1.78,a*1.125,'plate'),(a*1.85,a*.95,tip),
              (a*2.01,a*.95,'plate'),(a*2.06,a*.85,'casting')]
    else:
        root=[(a*.58,a*.44,'casting'),(a*1.18,a*.725,'casting'),
              (a*1.40,a*.81,'plate'),(a*1.47,a*.87,'casting'),
              (a*1.55,a*.87,'plate'),(a*1.58,a*.90,tip),
              (a*1.77,a*.90,'plate'),(a*1.82,a*.82,'casting')]
    # Short relief behind the polished end of the forging, shallow draft
    # along the tube. Keep the reflected sky continuous across the taper.
    blend=[(a*2.23,a*.78,'alloy'),(h-b*2.38,b*.78,'casting')]
    if g.env.near and p.y > -1:
        # Rolled land, small undercut and a rubbed track where a spanner
        # has turned against the lower end of the draw tube.
        blend=[(a*2.06,a*.765,'aged_ring'),(a*2.09,a*.789,'alloy'),
               (a*2.106,a*.795,'nut'),(a*2.130,a*.795,'steel'),
               (a*2.141,a*.781,'inconel'),(a*2.154,a*.794,'aged_ring'),
               (a*2.227,a*.794,'burnish'),(a*2.242,a*.78,'plate'),
               (a*2.245,a*.739,'grease'),(a*2.275,a*.739,'alloy'),
               (a*2.286,a*.745,'stay'),(a*2.35,a*.74,'stay'),
               (a*3.11,a*.717,'stay'),(h-b*3.19,b*.716,'alloy'),
               (h-b*2.53,b*.747,'alloy'),(h-b*2.43,b*.78,'plate'),
               (h-b*2.39,b*.78,'casting')]
    g.turn(p,w,root+blend+[
                (h-b*2.03,b*.86,'plate'),(h-b*1.99,b*.91,tip),
                (h-b*1.75,b*.91,'casting'),(h-b*1.52,b*.82,'casting'),
                (h-b*.75,b*.52,'casting')],g.env.res)

def collar_plug(side):
    """Recessed service plug on the forward face of the cast stay socket."""
    g=Batch(side,'StayPlug')
    direction=polar(radians(178))
    p=direction*.183-Z*1.651
    n=36 if side.near else 18
    g.turn(p,direction,[(-.009,.041,'casting'),(-.001,.039,'casting'),
           (.0035,.035,'casting'),(.0049,.032,'nut'),(.0049,.028,'plate'),
           (.002,.026,'grease'),(.002,.020,'bronze'),(.0042,.018,'nut'),
           (.0052,.017,'nut')],n)
    q=p+direction*.005
    g.rod(q,q+direction*.009,.0147,'plate',6,.0014,angle=.386)
    g.turn(q,direction,[(.008,.0082,'nut'),(.0098,.0086,'burnish'),
           (.0105,.0072,'steel'),(.0105,.0043,'slot'),(.0094,.0033,'slot')],n//2)
    if side.near:
        # A wipe circling the socket trails down the casting at six o'clock.
        rng=Random(SEED+32)
        flat=Z.cross(direction)
        edge=[]
        for i in range(29):
            a=-2.76+i*.096
            v=flat*cos(a)+Z*sin(a)
            edge.append([p+direction*.00502+v*t for t in
                (.0278,.028+rng.uniform(.001,.004)*sin(i*pi/28))])
        for a,b in zip(edge,edge[1:]):
            g.face([a[0],a[1],b[1],b[0]],'oxide')
    g.write()

def side_stay(side):
    g=Batch(side,'InboardFold')
    # Route just forward of the hydraulic bundle where the stay meets the barrel.
    a,b=STAY_A,STAY_B
    c=V((0,-1.948,.001))
    clevis(g,a,-X,V((0,.18,-.016)),b-a,.082,True)
    clevis(g,b,-X,c-b,a-b,.106,False)
    compression_member(g,a,b,.081,.103,True)
    compression_member(g,b,c,.105,.102,side.near)
    # Inboard hinge under the closed belly doors.
    for s in (-1,1):
        g.slab(c+X*(s*.098),Y,Z,.212,.166,.056,'steel',.057,.003)
    pin(g,c,-X,.089,.26)
    # Locking link below the trunnion. Separate bright sliding segment.
    a=V((-.097,-.188,-.208))
    c=b+V((-.089,.037,.035))
    g.rod(a,c,.031,'steel',24,.0035)
    g.rod(a.lerp(c,.05),a.lerp(c,.43),.045,'casting',24,.003)
    g.rod(a.lerp(c,.43),a.lerp(c,.49),.049,'nut',24,.0023)
    g.rod(a.lerp(c,.49),a.lerp(c,.86),.0315,'alloy',24,.0008)
    g.slab(a,-Y,Z,.18,.102,.081,'casting',.03,.002)
    pin(g,a,-X,.051,.09,plain=True)
    g.write()

def rear_drag(side):
    g=Batch(side,'DragBrace')
    a=V((.238,0,-2.423))
    b=V((.811,0,.037))
    clevis(g,a,-Y,-X,b-a,.063,side.near)
    w=b-a
    h=w.length
    g.turn(a,w,[(.051,.031,'casting'),(.095,.051,'casting'),(.124,.055,'nut'),
          (.128,.059,'burnish' if side.near else 'plate'),(.146,.059,'plate'),
          (.15,.051,'steel'),(h-.887,.051,'plate'),(h-.884,.076,'nut'),
          (h-.868,.079,'casting'),(h-.847,.079,'steel'),(h-.125,.077,'casting'),
          (h-.042,.084,'casting')],32 if side.near else 20)
    g.slab(b,X,Z,.243,.223,.194,'steel',.043,.006)
    pin(g,b,-Y,.085,.197,plain=True)
    g.write()

def jack(side):
    g=Batch(side,'RetractingJack')
    a=V((.211,-.128,-.565))
    b=V((.526,-2.199,-.014))
    w=b-a
    h=w.length
    g.turn(a,w,[(.033,.031,'plate'),(.079,.042,'plate'),(.088,.046,'nut'),
              (.109,.046,'plate'),(.119,.037,'burnish'),(.701,.037,'slot'),
              (.705,.054,'plate'),(.716,.068,'nut'),(.751,.068,'steel'),
              (.764,.063,'steel'),(h-.21,.063,'nut'),(h-.19,.071,'nut'),
              (h-.159,.071,'casting'),(h-.116,.057,'casting'),(h-.067,.038,'steel')],24)
    # Mounting web lands on the rear of the barrel, clear of the bundle.
    outline(g,a,X,Y,[(-.102,.082),(.055,.071),(.068,.085),(.068,.142),
                     (.019,.186),(-.102,.184)],.098,'casting',.005)
    for p,t,dir in ((a,b,Y),(b,a,Z)):
        lug(g,p,X,t-p,.061,.076,.135,'casting')
        for s in (-1,1):
            lug(g,p+X*s*.053,X,dir,.067,.027,.154,'steel')
        pin(g,p,X,.068,.134,plain=True)
    g.write()

def trunnion(side):
    g=Batch(side,'Trunnion')
    c=V((0,0,.037))
    g.rod(c-X*.57,c+X*.63,.132,'steel',32,.004)
    for sign,offset in ((-1,.408),(1,.478)):
        w=X*sign
        p=c+w*offset
        g.slab(p+Z*.071,Y,Z,.468,.333,.146,'casting',.105,.009)
        g.turn(p,w,[(-.179,.125,'steel'),(-.173,.145,'plate'),(-.15,.151,'nut'),
                  (-.128,.151,'slot'),(-.119,.143,'casting'),(-.092,.168,'casting'),
                  (-.057,.168,'casting'),(.063,.167,'casting'),(.097,.158,'steel'),
                  (.104,.145,'nut'),(.132,.145,'plate'),(.146,.132,'steel')],32 if side.near else 24)
        g.rod(p+w*.139,p+w*.172,.112,'plate',28,.004)
        hexhead(g,p+w*.171,w,.06,'steel')
    g.write()



# The shared nacelles are a single mesh per side, including moving-door angles
# and all paint. Slip new sheathing over their measured leading rails, without
# moving the boundary diverter, shifting a ramp or covering a warning stencil.
FENCE_Y=(4.243,5.600,6.957)
RAMP_D=.403
RAMP_X=35.2
RAMP_END=36.47

def fence_sheaths(side):
    g=Batch(side,'InletFences',side.jet)
    # Shouldered joint at the point, narrow bright radius into dull rolled steel.
    for index,y in enumerate(FENCE_Y):
        a=V((35.032,y,-1.080))
        b=V((36.527,y,-2.245))
        u=(b-a).normalized()
        v=u.cross(Y)
        width=.0465
        skin='inconel' if index==1 else 'lip'
        turns=[(-width,.090),(-width,.016),(-.045,.001),(-.042,-.005),
               (-.035,-.008),(-.025,-.009),(.025,-.009),(.035,-.008),
               (.042,-.005),(.045,.001),(width,.016),(width,.090)]
        def path(p):
            return [p+Y*r+v*t for r,t in turns]
        g.loft([path(a-u*.0015),path(b)],skin,True)
        for start in (.184,1.376,1.798):
            p=a+u*start
            g.loft([[p+u*i+Y*(r*1.008)+v*(t-.00044) for r,t in turns]
                    for i in (0,.0032)],'plate' if start!=1.376 else 'steel',False)
        for j in range(9):
            p=a+u*(.215+.187*j)-v*.009
            screw(g,p,-v,.0067,'nut' if index!=1 else 'plate',j==7)
        if side.near and index!=1:
            p=b-u*.084-v*.00912
            scar(g,p,Y,u,.045,.013,'sand')
            scar(g,p+Y*.011-u*.049,Y,u,.032,.004,'alloy')
    g.write(46)

def intake_lips(side):
    g=Batch(side,'ThroatSills',side.jet)
    for i,y in enumerate(PIPES):
        # Broad radius on the steel return. Top side disappears into the floor.
        section=[(36.524,-2.244),(36.543,-2.247),(36.69,-2.254),
                 (36.712,-2.201),(36.722,-2.169),(36.67,-2.1665),
                 (36.573,-2.1665),(36.536,-2.168),(36.519,-2.172),
                 (36.512,-2.177),(36.508,-2.184),(36.506,-2.194),
                 (36.506,-2.216),(36.508,-2.227),(36.512,-2.236)]
        lo=max(FENCE_Y[i]+.044,y-.663)
        hi=min(FENCE_Y[i+1]-.044,y+.663)
        def row(yy):
            return [(x,yy,z) for x,z in section]
        ranges=[(0,.102,'tarnish' if side.near or i else 'lip'),
                (.102,.105,'inconel'),(.105,.862,'lip'),(.862,.865,'plate'),(.865,1,'lip')]
        g.loft([row(hi)]+[row(hi-(hi-lo)*b) for a,b,m in ranges],[m for a,b,m in ranges],True)
        for j in range(11):
            p=V((36.506,y+(.5-j/10)*1.132,-2.206))
            # Several heads have been removed for the latest insert.
            stock=('nut','inconel','plate','nut','faded','nut','nut','plate','nut','steel','nut')
            screw(g,p,-X,.0063,stock[(j+3*i)%11],j==6 and i==1)
        if side.near:
            # Scouring under the change of finish on each lip. The
            # disturbance in the brushed metal extends beyond the joint.
            for j in range(6):
                dy=(.418 if i else -.411)+.017*j
                dz=-2.211+.00164*j
                p=V((36.50584-.000017*j,y+dy,dz))
                u=(Y+Z*(.051-j*.014)).normalized()
                scar(g,p,u,(-X).cross(u),.074-.006*j,.00155,
                     ('faded','alloy','plate','tarnish','nut','sand')[j])
            for j in range(4):
                p=V((36.50592-.000019*j,y+.471+j*.005,-2.198-j*.00121))
                scar(g,p,Y,-Z,.030+.005*j,.00154,'nut' if j==0 else 'tarnish')
        # A broken seam at the floor joint. The inner return hides the front
        # edge of the common white tray at an oblique angle from inboard.
        g.face([(x,yy,-2.165+(x-36.67)*.007)
                for x,yy in ((36.67,lo),(37.627,lo),(37.627,hi),(36.67,hi))],'inconel')
        g.slab((36.717,y,-2.1646),X,Y,.012,hi-lo,.003,'slot',.004,.0005)
        # Flush transition from the two interior walls into the dark duct.
        for j,yy in enumerate((FENCE_Y[i]+.0458,FENCE_Y[i+1]-.0458)):
            path=[(35.222,-1.136),(36.477,-1.496),(37.625,-1.585),
                  (37.625,-2.174),(36.573,-2.174)]
            g.face([(x,yy,z) for x,z in path][::1 if j==0 else -1],'duct')
        diffuser(g,i)
    g.write(39)

def diffuser(g,index):
    """Return the floor and the second ramp into a radiused throat.

    The mouth lies between two fences, slightly off the downstream engine
    axis. Stop just short of the shared dark bulkhead. A shallow dished
    surface catches diffuse light from the apron deep in the opening.
    """
    yc=(FENCE_Y[index]+FENCE_Y[index+1])*.5
    stations=[
        # x, inside half-width, corner radius, material towards the lip
        (37.631,.424,.113,'diffuser'), (37.629,.499,.124,'diffuser'),
        (37.612,.547,.112,'coupling'),(37.587,.572,.102,'coupling'),
        (37.549,.587,.095,'lining'),(37.483,.599,.090,'lining'),
        (37.351,.614,.075,'lining'), (37.094,.622,.061,'lining'),
        (36.852,.625,.051,'inconel'),(36.843,.624,.051,'duct'),
        (36.729,.625,.039,'duct'),(36.583,.628,.026,'duct'),
        (36.530,.634,.012,'duct')]
    rings=[]
    for x,w,r,_ in stations:
        roof=-1.507-.088*(x-36.47)/1.19-.005
        floor=-2.165+.007*(x-36.67)+.002
        # Transition away from the floor, keeping a soft reflected edge.
        bend=max(0,(.623-w)/.199)
        height=roof-floor-.298*bend**1.65
        rings.append(rect(V((x,yc,(roof+floor)*.5)),Y,Z,w*2,height,r,6))
    g.face(rings[0][::-1],'diffuser')
    g.loft(rings,[s[3] for s in stations])

# Tiny two-language ground crew stencil below the shared DANGER. The exact
# secondary wording on 001 is below the resolution of the photographs.
WARNING=('ASPIRATION','NE PAS APPROCHER','MOTEUR EN MARCHE','KEEP CLEAR','ENGINE RUNNING')
LETTERS={
    'A': ('062046','1434'), 'C': ('401001051646',),
    'E': ('40000646','0333'), 'G': ('4010010516464323',),
    'H': ('0006','4046','0343'), 'I': ('0040','2026','0646'),
    'K': ('0006','400346'), 'L': ('000646',), 'M': ('0600234046',),
    'N': ('06004640',), 'O': ('011030414536160501',),
    'P': ('06003041423303',),'R': ('06003041423303','2346'),
    'S': ('40100102133344453606',),'T': ('0040','2026'),
    'U': ('000516364540',)
}

def markings(side):
    g=Batch(side,'RampCautions',side.jet)
    slope=RAMP_D/(RAMP_END-RAMP_X)
    def at(x,y,h):
        return V((x,y,-1.104-slope*(x-RAMP_X)-h))
    for i,y in enumerate(PIPES):
        k=1 if side.near else -1
        for j,line in enumerate(WARNING):
            x=35.492+j*.079+(.052 if j>2 else 0.)
            step=.0057 if j in (0,3) else .0048
            pigment='inconel' if j in (0,3) else 'plate'
            for idx,char in enumerate(line):
                yy=y-k*step*(idx*6.2+.0-(len(line)-1)*3.1-2.)
                for s,path in enumerate(LETTERS.get(char,())):
                    for t in range(0,len(path)-2,2):
                        ax,ay,bx,by=(int(v) for v in path[t:t+4])
                        dl=(bx-ax,by-ay)
                        length=sqrt(dl[0]**2+dl[1]**2)
                        ux,uy=dl[0]/length*.457,dl[1]/length*.457
                        h=.00131+s*.000081+t*.000013
                        g.face([at(x+a*step,yy-k*b*step,h) for a,b in (
                            (ay-uy-ux,ax-ux+uy),(by+uy-ux,bx+ux+uy),
                            (by+uy+ux,bx+ux-uy),(ay-uy+ux,ax-ux-uy))][::k],pigment)
        # The shared oval in the ramp is black. Wrap its exposed edge.
        paths=[]
        for offset,h in ((.012,.00046),(.009,.00088),(.007,.0028),
                         (.002,.0032),(-.001,.0041),(-.004,.0026)):
            paths.append([at(36.22+(.061+offset)*cos(a*tau/32),
                          y-.29+(.033+offset)*sin(a*tau/32),h) for a in range(32)])
        g.loft(paths,['primer','nut','plate','inconel','slot'])
        for k in (-1,1):
            screw(g,at(36.22,y-.29+k*.052,.00033),
                  V((-slope,0,-1)).normalized(),.0048,'plate')
    g.write()

def ramp_hinges(side):
    g=Batch(side,'RampEndRails',side.jet)
    for y in PIPES:
        z=-1.104-RAMP_D
        u=V((1,0,-RAMP_D/1.27)).normalized()
        w=u.cross(Y)
        p=V((RAMP_END,y,z))
        g.slab(p-u*.044+w*.002,u,Y,.063,1.284,.016,'nut',.008,.0018)
        g.slab(p+X*.007,X,Y,.037,1.298,.020,'slot',.006,.002)
        g.slab(p+X*.085-Z*.007,X,Y,.118,1.286,.017,'plate',.01,.0012)
        for j in range(7):
            c=p+Y*((j-3)*.181)
            g.rod(c-Y*.085,c+Y*.085,.017,'plate' if j%2 else 'steel',14,.002)
            screw(g,c-u*.054-w*.006,-w,.006,'inconel')
        for s in (-1,1):
            # Side seals on the inclined ramp. Existing flush screws at ±.629.
            a=V((35.20,y+s*.647,-1.104))
            g.slab(a+u*.647+w*.001,u,Y,1.293,.012,.008,'plate',.003,.0012)
    g.write()

def tray_return(g,y,sgn):
    """Fold the cold skin around the two outside edges of the intake tray.
    At the aft joint the lower flange flares to meet the rounded cowl.
    """
    sections=[(36.622,-2.249,0),(36.714,-2.258,0),(37.255,-2.303,0),
              (37.45,-2.305,0),(38.72,-2.288,0),(39.17,-2.283,.11),
              (39.31,-2.279,.45),(39.383,-2.277,.84),(39.395,-2.277,.88),
              (39.46,-2.277,1.),(39.522,-2.277,1.)]
    rings=[]
    for x,z,flare in sections:
        profile=[(-.009,.055),(.001,.055),(.003,.051),(.004,.044),
                 (.004,.009),(.003,.004),(.001,.0005),(-.003,-.002),
                 (-.009,-.003),(-.062,-.003),(-.076,.004),(-.076,.027),
                 (-.009,.027)]
        a=V((x,y,z))
        # The existing square corner nests inside the fold. Leave the
        # service cover and drains in the flat part of the tray.
        edge=[a+Y*(dy*sgn)+Z*(dz-.035*flare*max(0.,min(1.,(.043-dz)/.046)))
              for dy,dz in profile]
        rings.append(edge[::-sgn])
    g.loft(rings,['fold']*7+['plate','fold','fold'],True)

def intake_cheeks(side):
    """Return the inboard cheek up into the wing just aft of the diverter.
    The slot forward of it stays open. Keep a seam to the hot section.
    """
    g=Batch(side,'FairingFillets',side.jet)
    for y,sgn in ((4.20,-1),(7.00,1)):
        tray_return(g,y,sgn)
        rings=[]
        # Cross section (millimetres) is a small fillet running parallel to X.
        stations=[36.692+.145*j for j in range(20)]+[39.487]
        for j,x in enumerate(stations):
            z=shared._wing_z(x,y,False)
            section=((-.009,-1.115),(.001,-1.115),(.003,-1.111),(.003,z-.064),
                (.005,z-.045),(.012,z-.029),(.023,z-.019),
                (.038,z-.012),(.052,z-.008),(.054,z-.003),(.054,z+.014),(-.009,z+.014))
            ring=[V((x,y+sgn*dy,zz)) for dy,zz in section]
            rings.append(ring[::sgn])
        g.loft(rings,'pale',True,True)
        for z,h,dy in ((-1.117,.004,.00054),(-1.111,.002,.003)):
            g.slab((38.089,y+sgn*dy,z),X,Z,2.79,h,.002,'primer' if h>.003 else 'fold',.0008,.0004,2)
        # Narrow vertical joint where cold skin gives way to the engine cowls.
        g.slab((39.389,y+sgn*.0005,-1.665),X,Z,.008,1.086,.0016,'primer',.003,.0006)
        for j in range(13):
            x=36.773+j*.212
            screw(g,(x,y+sgn*.003,-1.062),Y*sgn,.0071,'primer',j==8)
        for j in range(7):
            z=-1.177-j*.159
            screw(g,(39.339,y,z),Y*sgn,.0074,'primer',j==4)
    # Rounded running cap under the central splitter. The stepped common
    # tray otherwise cuts through the bottom edge of the middle partition.
    rings=[]
    for x,z in ((36.499,-2.227),(36.505,-2.242),(36.529,-2.253),
                (36.696,-2.268),(37.255,-2.307),(37.45,-2.309),
                (38.337,-2.298),(39.432,-2.284),(39.467,-2.279)):
        p=V((x,FENCE_Y[1],z))
        edge=[(-.046,.058),(-.046,.016),(-.045,.009),(-.041,.004),(-.031,0),
              (.031,0),(.041,.004),(.045,.009),(.046,.016),(.046,.058)]
        rings.append([p+Y*a+Z*b for a,b in edge])
    g.loft(rings,['plate','inconel','inconel','inconel','steel','inconel','inconel','plate'],True)
    for j in range(8):
        x=37.54+j*.251
        z=(-2.309+.011*(x-37.45)/.887 if x<38.337 else -2.298+.014*(x-38.337)/1.095)
        screw(g,(x,FENCE_Y[1],z),-Z,.0074,'nut',j==2)
    g.write()

def boundary_layer(side):
    g=Batch(side,'BoundarySlot',side.jet)
    # Just a hand's breadth of dark air between white wing and metal ledge.
    for j,y in enumerate(PIPES):
        z=shared._wing_z(35.642,y,False)
        h=1.004+z
        g.slab((35.661,y,z-h*.5),Y,Z,1.327,h+.012,.036,'throat',.014,.002)
        for k in (-1,1):
            g.slab((35.428,y+k*.553,-.932),X,Z,.50,.195,.008,'steel',.018,.0017)
        g.slab((35.049,y,-1.006),X,Y,.065,1.32,.011,'plate',.004,.001)
        g.slab((35.047,y,-1.046),Y,Z,1.317,.093,.022,'inconel',.012,.005)
        for k in range(6):
            screw(g,(35.036,y+(k-2.5)*.216,-1.046),-X,.0085)
    g.write()

def cold_faces(side):
    """Thin cold skins on the four ramps. Leave the existing screw lines,
    danger stencil and black oval proud, the lower knuckle uncovered.
    The dark part of the intake already has a second surface set well aft."""
    g=Batch(side,'RampSkins',side.jet)
    slope=RAMP_D/(RAMP_END-RAMP_X)
    u=V((1.,0.,-slope)).normalized()
    n=u.cross(-Y)
    for j,y in enumerate(PIPES):
        material='ramp' if j==side.near else 'clean_ramp'
        root=V((RAMP_X,y,-1.104))
        def at(s,t,h):
            return root+u*s-Y*t+n*h
        # Developed length on the first ramp including its removable heel.
        end=(RAMP_END-RAMP_X)*sqrt(1+slope*slope)-.032
        # Flush skin and two narrow wear lands. Inside the 1 mm stencil offset.
        for a,b,mat in ((-.638,-.603,'fold'),(-.603,-.594,'primer'),
          (-.594,.594,material),(.594,.603,'primer'),(.603,.638,'fold')):
            g.face([at(s,t,.00046) for s,t in ((.004,a),(end,a),(end,b),(.004,b))],mat)
        # The small ledge across the top reflects the sunlit apron. Thinner
        # than the seal that closes each side of the first ramp.
        g.slab(at(.043,0,.00045),u,-Y,.064,1.255,.0037,'fold',.008,.001)
        g.slab(at(.083,0,.00064),u,-Y,.009,1.245,.0017,'primer',.003,.00061)
        for s in (-1,1):
            g.slab(at(.717,s*.612,.0006),u,-Y,1.007,.014,.0016,'worn_enamel',.005,.00052)
        # Sparse parallel scuffs open out toward the side seals.
        for k in range(5):
            t=g.rng.uniform(.435,.57)*(-1 if j else 1)
            q=at(g.rng.uniform(.784,1.162),t,.00058+.000013*k)
            scar(g,q,u,-Y,g.rng.uniform(.088,.156),g.rng.uniform(.002,.005),
                 'fold' if k else 'primer')
    g.write()

def inspection_grille(side):
    """The small dark grille visible on the outer cheek in the apron photo.
    The count of louvres is an estimate. Frames stand off the white enamel
    by the gauge of the folded plate. No cut into the shared pod."""
    if side.near: return
    g=Batch(side,'CheekGrille',side.jet)
    c,n=sample(side,'OlympusPair',(38.89,7.14,-1.611),-Y)
    u,v,w=X,-Z,Y
    rings=[]
    for d,h in ((0,-.002),(.005,.001),(.015,.004),(.024,.006),
                (.035,.006),(.041,.005),(.046,.002)):
        rings.append(rect(c+w*h,u,v,.546-2*d,.338-2*d,max(.003,.022-.47*d),3))
    g.loft(rings,['primer','fold','worn_enamel','plate','steel','slot'])
    g.face(rings[-1],'throat')
    # A grating recessed between two transverse stiffeners. Slightly
    # brighter upper edges, where the openings catch the sky.
    for k in range(1,6):
        p=c+w*.005+u*((k/6.-.5)*.464)
        g.slab(p,u,v,.009,.254,.007,'nut',.002,.0009,1)
    for k in range(1,4):
        p=c+w*.006+v*((k*.25-.5)*.249)
        g.slab(p,u,v,.471,.013 if k==2 else .009,.009,'plate',.003,.0014,1)
    for sign in (-1,1):
        for x in (-.22,0,.22):
            screw(g,c+w*.004+v*(sign*.153)+u*x,Y,.0068,'nut')
    # Two lines of the narrow removable cheek. Only the aft section carries
    # the grille. Allow air between it and the descending splitter.
    for x in (37.301,38.418):
        g.slab((x,7.00009,-1.665),X,Z,.008,1.079,.0019,'primer',.002,.00053)
        for z in (-1.157,-1.315,-1.534,-1.763,-1.966,-2.163):
            screw(g,(x+.029,7.,z),Y,.0082,'primer')
    g.slab((38.894,7.00033,-1.862),X,Z,.95,.009,.0016,'primer',.002,.0004)
    for k in range(5):
        s=V((39.02+.011*k,7.00015+.000014*k,-1.78-.011*k))
        d=(X-Z*(.026+.012*k)).normalized()
        scar(g,s,d,w.cross(d),.467-k*.052,.013-.001*k,'fold' if k else 'primer')
    g.write()

def tray_joints(side):
    """Two flush overlaps on the light tray, drawn on the real downward
    slope with a narrow return where the forward face changes direction."""
    if not side.near: return
    g=Batch(side,'TrayFlanges',side.jet)
    for j,y in enumerate(PIPES):
        c,n=sample(side,'OlympusPair',(36.926,y,-2.80),Z)
        u=V((1,0,-n.x/n.z)).normalized()
        v=-Y
        w=u.cross(v)
        # Short lap over the edge of the stainless steel sill, and a
        # wider doubler at the break in slope. A few repairs interrupt it.
        for t,size in ((-.178,.084),(.275,.090)):
            q=c+t*u
            g.slab(q,u,v,size,1.283,.0024,'worn_enamel',.006,.0008,2)
            g.slab(q+u*(size*.5-.004)+w*.001,u,v,.008,1.286,.001,'primer',.003,.00031,2)
            for k in range(13):
                p=q+u*.006+v*((k-6)*.098+g.rng.uniform(-.00084,.00083))
                r=.0086 if k not in (3,9) else .0096
                mat='primer' if (j+k)%5 else 'nut'
                g.turn(p,w,[(.001,.0116,'primer'),(.00163,.0113,'primer'),
                           (.00233,r,mat)],12)
                if k in (2,9,10):
                    scar(g,p+u*.029+w*.00134,u,v,.026,.0036,mat)
        c,n=sample(side,'OlympusPair',(37.317,y,-2.80),Z)
        u=V((1,0,-n.x/n.z)).normalized()
        w=u.cross(v)
        # One fastened chord at each side and a very shallow centre panel.
        # The existing cover and the two scuppers fall between them.
        for sign in (-1,1):
            q=c+v*(.561*sign)+u*.459
            g.slab(q,u,v,1.017,.0085,.0014,'primer',.002,.00046,2)
            for k in range(8):
                x=(k-3.5)*.124
                p=q+u*x+v*(.021*sign)
                g.turn(p,w,[(-.0003,.0091,'primer'),(.00034,.0087,'primer'),
                       (.0012,.0068,'fold' if k!=1 else 'nut')],10)
        g.slab(c-u*.049,u,v,.012,1.122,.0017,'primer',.004,.00062,2)
        # Three narrow tooling scratches at the ledge beside the hatch.
        for k in range(3):
            p=c+u*(.159-.011*k)+v*(.413+.007*k)+w*(.00018+.000012*k)
            scar(g,p,u,v,.108-.021*k,.0049-.0007*k,'fold' if k else 'primer')
    g.write()


def scoop_edges(side):
    g=Batch(side,'ExtraAir',side.jet)
    # The shared low-speed doors open downwards by .19 m, hinges aft.
    # Offset from their actual lowest point, including the 60 mm door gauge.
    # On the fixed side a thin radius rolls into the dark ceiling.
    for y in PIPES:
        p=V((38.399,y,-2.536))
        u=V((1,0,.203/1.077)).normalized()
        w=u.cross(Y)
        section=[(-.016,.020),(-.015,.012),(-.012,.005),(-.007,-.0015),
                 (0.,-.0035),(.006,-.0037),(.096,.0132),(.114,.0187),
                 (.115,.0838),(.012,.0645),(.001,.0637),(-.006,.061),
                 (-.012,.055),(-.015,.049),(-.016,.042)]
        def row(d):
            return [p+Y*d+X*x+Z*z for x,z in section]
        # Matched end fittings with a faint witness line at the join.
        fits=(.556,.489,.486,-.486,-.489,-.556)
        g.loft([row(d) for d in fits],['alloy','inconel','lip','steel','alloy'],True)
        g.slab(p+u*.117-w*.002,u,Y,.011,1.097,.005,'plate',.003,.0008)
        for k in range(9):
            screw(g,p+u*.045+Y*((k-4)*.117)-w*.0049,-w,.008,'nut')
        shelf=[(-.036,.260),(-.051,.260),(-.054,.257),(-.055,.251),(-.055,.235),
               (-.054,.228),(-.051,.224),(-.046,.222),(-.037,.221),(.048,.221),(.048,.238)]
        g.loft([[p+Y*d+X*x+Z*z for x,z in shelf] for d in (.583,-.583)],'steel',True)
        for sign in (-1,1):
            c=p+Y*(sign*.531)
            cheek=[(-.006,.061),(.012,.061),(.097,.078),(.097,.236),
                    (-.007,.236),(-.010,.224),(-.013,.204),(-.013,.089)]
            outline(g,c,X,Z,cheek,.043,'inconel',.0035,side.near)
            # Seat the bolt in the moving door's side fence.
            hexhead(g,c+X*.148+Y*sign*.017+Z*.122,Y*sign,.013,'plate')
            screw(g,c-X*.016+Z*.031,-X,.0067,'plate')
            screw(g,c-X*.013+Z*.093,-X,.0058,'nut')
            screw(g,c-X*.013+Z*.190,-X,.0058,'plate')
            # Small rolled fillet on the inside of each lower opening.
            stations=[]
            for d in (0,.024,.066,.097,.121,.329,.622,.791,.864):
                # Run the return aft with the moving intake floor, reducing
                # the radius where the two faces converge at the hinge.
                radius=.043*min(1.,(.988-d)*1.5)
                foot=c+X*d+Z*(.0615+d*.203/1.077)-sign*Y*.019
                line=[(.0,radius+.008)]
                for j in range(7):
                    t=j*pi/12
                    line.append((radius*(1-cos(t)),radius*(1-sin(t))))
                # Close through the metal behind the curve so the strip
                # does not bridge the radius with a flat face.
                line.extend(((radius+.022,-.002),(-.003,-.002)))
                stations.append([foot-sign*Y*a+Z*h for a,h in line])
            g.loft(stations[::int(sign)],'tarnish')
        # Protective running surface and narrow seal along each side. Join
        # the underside of the existing door return to the aft hinge.
        def floor(x,dy,d):
            return p+X*x+Y*dy+Z*(.0608+x*.203/1.077+d)
        for a,b,m in ((-.514,-.454,'tarnish'),(-.454,-.444,'inconel'),
                      (-.444,.444,'lining'),(.444,.454,'inconel'),(.454,.514,'tarnish')):
            g.face([floor(.079,a,0),floor(.939,a,0),floor(.939,b,0),floor(.079,b,0)],m)
    g.write()

def sample(side,stem,p,dir):
    """Measure the actual shared skin rather than buttoning into its tangent."""
    obj=base.part(('Starboard.' if side.near else 'Port.')+stem)
    k=1 if side.near else -1
    def flip(a): return V((a[0],k*a[1],a[2]))
    hit,q,n,i=obj.ray_cast(flip(p),flip(dir))
    if not hit: raise ValueError('BAY missed skin '+str(p))
    return flip(q),flip(n)

def well_door(g):
    # The shared lower wing carries circular covers at ~.975 m intervals.
    # Continue the skin across these inside the outline of the closed door.
    # The two chordwise edges are in the gaps between covers.
    cx=base.MAIN_X+.065
    cy=2.594
    length,width,radius=2.90,2.18,.147
    def skin(x,y,d):
        return V((x,y,shared._wing_z(x,y,False)-d))
    def row(inset,d,fraction=1.):
        pts=shared._perimeter(cx,cy,length-2*inset,width-2*inset,radius-inset,7)
        ring=[]
        for i,(x,y) in enumerate(pts):
            u,v=pts[(i+1)%len(pts)]
            count=(19 if g.env.near else 10) if i%8==7 else 1
            for k in range(count):
                px=cx+(x-cx+(u-x)*k/count)*fraction
                py=cy+(y-cy+(v-y)*k/count)*fraction
                ring.append(skin(px,py,d))
        return ring[::-1]
    trim=[(0,.0012,'fold'),(.006,.0023,'primer'),(.010,.0042,'slot'),
          (.021,.0035,'plate'),(.025,.006,'fold'),(.035,.0067,'pale')]
    rings=[row(i,d) for i,d,m in trim]
    increments=8 if g.env.near else 5
    rings.extend(row(.035,.0067,j/increments) for j in range(increments-1,0,-1))
    g.loft(rings,[m for i,d,m in trim]+['pale']*7)
    g.face(rings[-1],'pale')
    # Latch rebates cluster in pairs at the outer corners. Keep the large
    # central bay quiet, like the underside photo in the reference pack.
    for s in (-1,1):
        x=cx+s*(length/2-.139)
        for j in range(LATCHES_PER_DOOR//2):
            y=2.93+.226*j
            p=skin(x,y,.0067)
            n=V((0,0,-1))
            u=(skin(x+.018,y,0)-skin(x-.018,y,0)).normalized()
            v=(skin(x,y-.018,0)-skin(x,y+.018,0)).normalized()
            n=u.cross(v).normalized()
            g.slab(p,u,v,.138,.093,.005,'primer',.023,.001)
            g.slab(p+n*.0021,u,v,.115,.077,.004,'fold',.016,.001)
            g.slab(p+n*.0044+u*(s*.014),u,v,.028,.043,.001,'plate',.008,.0003)
            screw(g,p+n*.0041-u*(s*.029),n,.010,'nut',j>0)

def well(side):
    g=Batch(side,'WellReveal',side.jet)
    x=base.MAIN_X
    # Closed inboard doors meeting the narrow slot around each deployed post.
    # Build ring strips directly on the camber, with a small stepped return.
    def outline_on_skin(cx,y,l,w,rad,params,steps):
        rings=[]
        for inset,d,mat in params:
            run=[]
            pts=shared._perimeter(cx,y,l-inset*2,w-inset*2,rad-inset,6)
            for i,(xx,yy) in enumerate(pts):
                a,b=pts[(i+1)%len(pts)]
                count=(steps if side.near else 9) if i%7==6 else 1
                for j in range(count):
                    px,py=xx+(a-xx)*j/count,yy+(b-yy)*j/count
                    z=shared._wing_z(px,py,False)
                    hit,_=sample(side,'Ogive',(px,py,z-.08),Z)
                    run.append((px,py,hit.z-d))
            rings.append(run[::-1])
        g.loft(rings,[t[2] for t in params])
    well_door(g)
    outline_on_skin(x+.104,3.813,1.698,.622,.143,
        [(0,.0074,'fold'),(.028,.011,'plate'),(.037,.014,'slot'),(.051,.008,'seal'),
         (.061,.008,'steel'),(.073,.036,'steel'),(.094,.038,'slot'),
         (.097,.036,'seal'),(.098,.010,'slot')],17)
    # A shallow, oil-dark pocket above the trunnion, leaving wing skins uncut.
    for j in range(20):
        a,b=34.327+j*.0779,34.327+(j+1)*.0779
        g.face([(px,y,shared._wing_z(px,y,False)-.011)
            for px,y in ((a,4.035),(b,4.035),(b,3.59),(a,3.59))],'slot')
    for px,py in ((x,1.885),(x+.524,1.654)):
        p,n=sample(side,'Ogive',(px,py,-1.4),Z)
        g.slab(p-Z*.009,X,Y,.399,.324,.042,'casting',.045,.004)
        g.slab(p-Z*.032,X,Y,.315,.254,.026,'steel',.019,.005)
        for sign in (-1,1):
            hexhead(g,p-Z*.029+X*(sign*.171),-Z,.018)
    g.write()

def cover(g,c,u,v,w,h,mat):
    """Counterbored removable hatch, dark inside seam, painted flush centre."""
    n=u.cross(v)
    profile=[(0,-.00047,'fold'),(.0008,.0004,'primer'),(.006,.0014,'seal'),(.013,.0015,'plate'),
             (.018,.0041,'fold'),(.023,.0049,mat),(.03,.0049,mat)]
    rows=[rect(c+n*z,u,v,w-2*d,h-2*d,.073-d) for d,z,m in profile]
    g.loft(rows,[m for d,z,m in profile])
    end=len(g.V)
    g.add(range(end-len(rows[-1]),end),mat)
    for i in (-1,1):
        for j in (-1,1):
            screw(g,c+u*i*(w*.5-.058)+v*j*(h*.5-.054)+n*.005,n,.0094,'nut',j==1 and i==-1)
        for j in (-1,0,1):
            screw(g,c+u*j*w*.215+v*i*(h*.5-.051)+n*.005,n,.0075,'primer')
    # Single slotted quick release set into darker concentric circles.
    p=c+n*.005+u*(w*.325)
    g.turn(p,n,[(-.001,.031,'seal'),(.001,.031,'casting'),
                (.003,.026,'plate'),(.003,.023,'slot'),(.0015,.021,'slot')],24)
    screw(g,p+n*.002,n,.015,'nut')

def access(side):
    g=Batch(side,'InletHatches',side.jet)
    c,n = sample(side,'OlympusPair',(37.825,3.96,-1.63),Y)
    cover(g,c,X,Z,.774,.485,'pale')
    p,n=sample(side,'OlympusPair',(37.786,PIPES[1],-2.8),Z)
    u=V((1,0,-n.x/n.z)).normalized()
    cover(g,p,u,-Y,.422,.585,'pale')
    g.write()

def drains(side):
    g=Batch(side,'Scuppers',side.jet)
    trail=Batch(side,'SlipstreamResidue',side.jet)
    fade=[]
    assert DRAINS_PER_POD==len(PIPES)
    for i,y in enumerate(PIPES):
        p,n=sample(side,'OlympusPair',(37.56 if not i else 37.644,y+.48,-2.84),Z)
        u=V((1,0,-n.x/n.z)).normalized()
        g.turn(p,n,[(-.002,.059,'primer'),(.002,.057,'fold'),(.003,.046,'nut'),
            (.004,.034,'plate'),(.009,.031,'nut'),(.011,.025,'oxide'),
            (.011,.021,'slot'),(.001,.019,'slot')],32)
        for j in range(3):
            a=tau*j/3
            screw(g,p+u*cos(a)*.044-Y*sin(a)*.044+n*.003,n,.0056)
        if not side.near and i: continue
        # Narrow erosion grooves either side of the wet centre, carried aft
        # and very slightly across, with the last inches fading back into white.
        length=(.437,.33)[i] if side.near else .26
        stations=22
        across=19
        phase=side.rng.uniform(0.,2*pi)
        for a in range(stations):
            t=a/(stations-1)
            offset=.0026*sin(t*6+phase)+.001*sin(t*19+phase)
            center=p+u*(.027+length*t)+Y*(offset-.022*t)+n*.00036
            outer=.033-.010*t
            for b in range(across):
                v=2*b/(across-1)-1.
                idx=len(trail.V)
                if a*b: trail.add((idx-across-1,idx-across,idx,idx-1),'drain')
                trail.V.append(center+Y*(outer*v))
                k=.025*sin(27*t+phase)
                fine=exp(-((v-.37-k)/.10)**2)*.49+exp(-((v+.48+k)/.093)**2)*.36
                density=.27*(1-v*v)+.86*exp(-((v-.03)/.198)**2)+fine
                fade.append(min(1.52,density*side.rng.uniform(.66,1.40)*(1-t)**1.27))
    g.write()
    deposits=trail.write()
    deposits.visible_shadow=False
    a=deposits.data.attributes.new('BAY_FilmDepth','FLOAT','POINT')
    a.data.foreach_set('value',fade)

def build():
    col=bpy.data.collections.new('BAY')
    bpy.context.scene.collection.children.link(col)
    paints={}
    covered=[]
    for key in SIDES:
        side=Side(key,col,paints)
        post(side)
        bands(side)
        fairing(side)
        ribs(side)
        outer_skin(side)
        liner_pressings(side)
        fairing_wear(side)
        doubler(side)
        end_pressings(side)
        rim_rivets(side)
        outer_rail(side)
        if side.near: bonding_strap(side)
        plate(side)
        collar_plug(side)
        side_stay(side)
        rear_drag(side)
        jack(side)
        trunnion(side)
        fence_sheaths(side)
        intake_lips(side)
        intake_cheeks(side)
        cold_faces(side)
        inspection_grille(side)
        tray_joints(side)
        ramp_hinges(side)
        markings(side)
        boundary_layer(side)
        scoop_edges(side)
        well(side)
        access(side)
        drains(side)
        assert side.pins==PINS_PER_GEAR+JACK_ENDS_PER_GEAR
        for ob in side.gear.children:
            if ob.type!='MESH' or not ob.name.startswith(base.PREFIX+'.'):
                continue
            name=ob.name[len(base.PREFIX)+1:]
            if name.startswith(('Side.stay', 'Side.joint', 'Lock.stay', 'Rear.drag', 'Rear.sleeve', 'Main.jack', 'Trunnion')):
                covered.append(ob)
            if name.startswith(('Leg.fairing', 'Fairing.liner', 'Fairing.rib', 'Fairing.boss')):
                covered.append(ob)
            if (name.startswith('Main.barrel') and ob.location.z>SLEEVE+.0005) or name.startswith('Clamp'):
                covered.append(ob)
    for ob in covered:
        ob.hide_render=True
