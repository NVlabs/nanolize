"""IAP • three-channel photographic telescope. Local drawings in mm. The optical axis is -Z.
The two trunnions are in series. Work below the tube is in 'body' coordinates,
origin at the lower fold one metre from the trunnions, front facing local -Y.
Cues are in continuous F time until base.setup_shot.
TRIM controls both yoke and service loop. SELECT controls the mirror and the
lift of its external crank. DOG is the independent sprung end of that crank.
The sector, back positions and aperture into the casing are a reconstruction.
No handlers, drivers, extra light or changes to the scene's optical settings.
"""
import math as m
from math import sin, cos, radians as rad, pi, tau
import random
import bpy
from mathutils import Vector as V, Matrix
from mathutils.geometry import tessellate_polygon
import base
import shared

SEED = 3761973
CONTACT_SEED = 110303
FOAM_SEED = 8531
PAD_GRID = (58,22)
PFX = 'CAMERA_'
PAD_SIDES = (-1,1)
N_PIVOTS = 8
N_CASE_SCREWS = 38
SETTINGS = (180,1550,3000)
ATTITUDE = rad(-18)
PITCH = 1000.
MAIN_LENGTH = 947.
R_TUBE = base.TUBE_R*1000
X,Y,Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
# f, correction of X and Y cosines in milliradians, flex of service line in mm
TRIM = ((0,0,0,0),(base.CUT-.7,0,0,0),(base.CUT-.3,0,0,0),(489,0,0,0),
        (505,.9,-1,0),(523,6.5,-5,-3),(535,8.4,-6.1,3),(550,1,-2.1,9),
        (560,-.6,.5,2),(569,-.1,.7,-3),(578,0,0,-.8),(591,0,0,.65),
        (602,0,0,0),(840,0,0,0))
# f, angle of handle in degrees, axial lift of spring plunger
SELECT = ((1,59.,0),(548,59.,0),(552,58.85,4),(555,57.,7),(563,46.,7),
          (574,19.,6),(584,-3.,5),(589,-8.94,4.82),(593,-7.43,3.83),
          (595,-7.65,2.91),(598,-7.81,.11),(600,-7.66,.53),(602,-7.7,0),(840,-7.7,0))
DOG = ((1,0.),(551,0.),(554,-5.8),(558,-12.15),(580,-12.15),(587,-11.9),
       (590,-11.35),(594,.51),(596,-.61),(599,0.),(840,0.))
SPRING_TURNS = 5
SPRING_R = 2.66
WIRE_R = .421
SPOOL_SEED = 449
SPEEDS = ('60','125','250','500','1000','B','1','2','4','8','15','30')
FRONT = -92.
OUTLINE = [(-202,-103),(-178,-137),(-178,-205),(-94,-292),(88,-292),
           (103,-275),(103,-145),(119,-106),(119,99),(101,137),
           (101,294),(-99,294),(-184,209),(-184,128),(-202,89)]
COVER_HOLES=[(-192,77),(-192,25),(-192,-79),(-169,-141),(-169,-199),(-89,-281),
                    (-41,-281),(24,-281),(78,-281),(93,-225),(93,-152),(109,81),
                    (91,157),(91,243),(91,284),(48,284),(-7,284),(-87,284),(-172,203)]

def angles(f,dx=0,dy=0,*_):
    x,y,z=base.TUBE_EARLY if f<base.CUT-.5 else base.TUBE_LATE
    b=-m.asin(x+dx*.001)
    return m.asin((y+dy*.001)/cos(b)),b

def axis_matrix(row):
    a,b=angles(*row)
    return Matrix.Rotation(a,3,'X') @ Matrix.Rotation(b,3,'Y')

def gate():
    return Matrix.Rotation(-ATTITUDE,3,'Z') @ (axis_matrix(TRIM[-1]).transposed() @
            ((V(base.GATE)-V(base.PIVOT))*1000)+Z*PITCH)

def mm(co):
    return V(co)*.001

def move(ob,path,keys):
    for f,v in keys:
        setattr(ob,path,v)
        ob.keyframe_insert(data_path=path,frame=f)
    base.sequence(ob)
    for fc in base.action_curves(ob.animation_data.action):
        for p in fc.keyframe_points:
            p.handle_left_type=p.handle_right_type='AUTO_CLAMPED'
    return ob

# Basic machining operations. Only new() converts transforms into scene units,
# geo() and cable() convert the local geometry.
def new(parent,name,loc=(0,0,0),data=None,rot=None):
    ob=bpy.data.objects.new(PFX+name,data)
    col.objects.link(ob)
    ob.parent=parent
    ob.location=mm(loc)
    if rot is not None: ob.rotation_euler=rot
    if data is None: ob.empty_display_size=.012
    return ob

def geo(parent,name,verts,faces,mat,loc=(0,0,0),b=0,rot=None,smooth=False,nseg=2):
    me=bpy.data.meshes.new(PFX+name)
    me.from_pydata([mm(v) for v in verts],[],faces)
    me.materials.append(mats[mat])
    me.update()
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(faces))
    ob=new(parent,name,loc,me,rot)
    if b:
        mod=ob.modifiers.new(PFX+'milled','BEVEL')
        mod.width=b*.001
        mod.segments=nseg
        mod.harden_normals=True
        mod.limit_method='ANGLE'
        mod.angle_limit=.55
    return ob

def box(p,name,loc,size,mat,b=.6,rot=None,nseg=2):
    dx,dy,dz=(d*.5 for d in size)
    v=[(x*dx,y*dy,z*dz) for z in (-1,1) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    f=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    return geo(p,name,v,f,mat,loc,b,rot,nseg=nseg)

def barrel(p,name,pos,axis,profile,mat,n=40,loop=False):
    """Turn (radius, distance) stations about directed axis. Preserve flat shoulders."""
    v=[(r*cos(tau*i/n),r*sin(tau*i/n),z) for r,z in profile for i in range(n)]
    f=[]; flat=[]
    for j in range(len(profile) if loop else len(profile)-1):
        k=(j+1)%len(profile)
        if abs(profile[k][1]-profile[j][1])<.0001: flat.append(j)
        f.extend((j*n+i,j*n+(i+1)%n,k*n+(i+1)%n,k*n+i) for i in range(n))
    if not loop:
        f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    ob=geo(p,name,v,f,mat,pos,rot=Z.rotation_difference(axis).to_euler(),smooth=True)
    polys=ob.data.polygons
    if not loop: polys[-1].use_smooth=polys[-2].use_smooth=False
    for j in flat:
        for i in range(n): polys[j*n+i].use_smooth=False
    return ob

def pin(p,name,pos,axis,r,h,mat,b=.35,n=24):
    e=min(b,h*.47,r*.35)
    prof=[(r-e,0),(r,e),(r,h-e),(r-e,h)] if e else [(r,0),(r,h)]
    return barrel(p,name,pos,axis,prof,mat,n)

def ring(p,name,pos,axis,r,ri,h,mat,b=.4,n=56):
    e=min(b,h*.42,(r-ri)*.45)
    prof=[(r-e,0),(r,e),(r,h-e),(r-e,h),(ri,h),(ri,0)] if e else [(r,0),(r,h),(ri,h),(ri,0)]
    return barrel(p,name,pos,axis,prof,mat,n,True)

def poly(p,name,path,depth,h,mat,b=.5,holes=()):
    """Cut plate parallel to XZ. Winding corrected at the source."""
    loops=[]
    for index,q in enumerate([path]+list(holes)):
        area=sum(a*d-bb*c for (a,bb),(c,d) in zip(q,q[1:]+q[:1]))
        if (area<0)!=(index>0): q=q[::-1]
        loops.append([V((x,z,0)) for x,z in q])
    count=sum(map(len,loops))
    verts=[(q.x,y,q.y) for y in (depth,depth+h) for loop in loops for q in loop]
    if holes:
        f=list(tessellate_polygon(loops))
    else: f=[tuple(range(count))]
    f=f+[tuple(i+count for i in reversed(tri)) for tri in f]
    j=0
    for loop in loops:
        for i in range(len(loop)):
            a=j+i; c=j+(i+1)%len(loop)
            f.append((a,a+count,c+count,c))
        j+=len(loop)
    return geo(p,name,verts,f,mat,b=b)

def polar(r,a):
    return (r*cos(rad(a)),r*sin(rad(a)))
def arc(r,a,b,n):
    return [polar(r,a+(b-a)*i/n) for i in range(n+1)]
def sector(p,name,ri,ro,a,b,y,h,mat,n=48,e=.25):
    return poly(p,name,arc(ro,a,b,n)+arc(ri,b,a,n),y,h,mat,e)

def cable(p,name,pts,r,mat,soft=True,steps=6):
    cv=bpy.data.curves.new(PFX+name,'CURVE')
    cv.dimensions='3D'; cv.resolution_u=steps
    cv.bevel_depth=r*.001; cv.bevel_resolution=2 if r>2 else 1
    cv.use_fill_caps=True
    s=cv.splines.new('BEZIER' if soft else 'POLY')
    knots=s.bezier_points if soft else s.points
    knots.add(len(pts)-1)
    for bp,q in zip(knots,pts):
        if soft:
            bp.co=mm(q)
            bp.handle_left_type=bp.handle_right_type='AUTO'
        else: bp.co=(*mm(q),1)
    cv.materials.append(mats[mat])
    return new(p,name,data=cv)

def material(k,colr,rough,metal,grain=0):
    ma=bpy.data.materials.new(PFX+k)
    ma.use_nodes=True
    ma.diffuse_color=shared._linear(colr)
    t=ma.node_tree
    ps=t.nodes.get('Principled BSDF')
    ps.inputs['Base Color'].default_value=ma.diffuse_color
    ps.inputs['Roughness'].default_value=rough
    ps.inputs['Metallic'].default_value=metal
    if grain:
        co=t.nodes.new('ShaderNodeTexCoord'); co.location=(-1150,0)
        noise=t.nodes.new('ShaderNodeTexNoise'); noise.location=(-930,0)
        noise.inputs['Scale'].default_value=grain
        noise.inputs['Detail'].default_value=3.5
        t.links.new(co.outputs['Object'],noise.inputs[0])
        node=t.nodes.new('ShaderNodeMapRange'); node.location=(-600,0)
        for key,val in [('From Min',.26),('From Max',.74),('To Min',rough-.045),('To Max',rough+.052)]: node.inputs[key].default_value=val
        t.links.new(noise.outputs[0],node.inputs[0])
        t.links.new(node.outputs[0],ps.inputs['Roughness'])
    mats[k]=ma
    return ps

def finishes():
    for k in ['ink','lining','testlead','rack','loom','rubber','silica','scorch','alloy','chrome','steel','red']:
        mats[k]=shared.finish(k,PFX+'IAP')
    for args in [('case','#191C20',.503,.18,246),('pencil','#D59B57',.54,.18,80),('side','#22242B',.37,.27,43),
                 ('ebon','#17191C',.34,.13,120),('stop','#0C0C10',.64,.05),
                 ('bright','#D4D2CA',.265,.76,95),('nickel','#A8A39A',.36,.72,74),
                 ('dural','#76767A',.35,.73,120),('oxide','#45464A',.39,.54,55),
                 ('foam','#E3DBC1',.77,0,530),('felt','#736957',.85,0,180),
                 ('lacquer','#DDD0AC',.48,.04,62),('brass','#AC8047',.31,.76,60),
                 ('leather','#222326',.54,.05,610),('wire','#25232B',.395,.13,63),
                 ('slide','#E0E3E6',.081,.98),('glass','#364D52',.19,.41),('edge','#435D59',.239,.619,429),
                 ('arris','#BAE8D7',.182,.78,179),('back bevel','#1F403F',.156,.65,184),
                 ('track','#68625B',.394,.71,85),('drag','#B8A784',.32,.65,300),
                 ('undercoat','#604137',.63,.05,432),('chip','#B9B7AB',.47,.45,351),
                 ('tape','#999893',.58,.01,110),('scar','#464442',.47,.36,185)]:
        material(*args)
    glass=material('window','#6B8792',.115,.44,43)
    glass.inputs['Alpha'].default_value=.095

def skin(k,grain=510,depth=.000095,stretch=None,wipes=0,fingers=0,variation=.12,leather=False):
    """Millimetre-scale roughness, plus actual marks in the lacquer's highlights.
    Three CC0 single-channel maps only. All coordinates stay with the workpiece.
    """
    mat=mats[k]
    t=mat.node_tree
    ps=t.nodes.get('Principled BSDF')
    def node(s,x,y):
        n=t.nodes.new('ShaderNode'+s)
        n.location=(x-400,y-730)
        return n
    def attach(source,target):
        if isinstance(source,(tuple,float,int)): target.default_value=source
        else: t.links.new(source,target)
    def noise(source,size,x,y,details=2):
        n=node('TexNoise',x,y)
        n.inputs['Scale'].default_value=size
        n.inputs['Detail'].default_value=details
        attach(source,n.inputs['Vector'])
        return n.outputs['Fac']
    def calc(op,a,b,x,y):
        n=node('Math',x,y)
        n.operation=op
        attach(a,n.inputs[0]); attach(b,n.inputs[1])
        return n.outputs[0]
    def remap(value,a,b,x,y,lo=0.,hi=1.):
        n=node('MapRange',x,y)
        for i,f in enumerate([value,lo,hi,a,b]): attach(f,n.inputs[i])
        return n.outputs[0]
    def texture(name,key,size,y,offs):
        import assets
        coord=node('Mapping',-1570,y)
        attach(raw,coord.inputs[0])
        coord.inputs['Location'].default_value=offs
        coord.inputs['Scale'].default_value=(1/size,)*3
        n=node('TexImage',-1330,y)
        if name not in maps:
            data=bpy.data.images.load(assets.path(name,key),check_existing=False)
            data.name=PFX+name
            data.colorspace_settings.name='Non-Color'
            maps[name]=data
        n.image=maps[name]
        n.projection='BOX'; n.projection_blend=.14
        attach(coord.outputs[0],n.inputs[0])
        return n.outputs['Color']
    raw=node('TexCoord',-1900,0).outputs['Object']
    source=raw
    if stretch:
        n=node('VectorMath',-1580,0)
        n.operation='MULTIPLY'
        attach(source,n.inputs[0]); attach(stretch,n.inputs[1])
        source=n.outputs[0]
    grainmap=(texture('acg_leather037','disp',.161,-125,(.23,.37,.55)) if leather
              else noise(source,grain,-1190,-135,2.4))
    if depth>0:
        bump=node('Bump',-187,-150)
        bump.inputs['Strength'].default_value=.64
        bump.inputs['Distance'].default_value=depth
        attach(grainmap,bump.inputs['Height'])
        attach(bump.outputs[0],ps.inputs['Normal'])
    rough=ps.inputs['Roughness']
    rs=rough.links[0].from_socket if rough.is_linked else rough.default_value
    # Small changes in the reflectance of milled parts, the worn high points
    # of the artificial grain and the edge of paint.
    rs=calc('ADD',rs,remap(grainmap,.082,-.082,-800,-70,.17,.87),-570,260)
    mult=remap(grainmap,1-variation,1+variation,-835,-310,.26,.8)
    if wipes:
        d=texture('acg_surfaceimperfections003','opacity',.66 if k in ('case','ink') else .27,-580,(.1,.58,.35))
        rs=calc('ADD',rs,remap(d,-wipes*.4,wipes*.6,-905,-690,.015,.31),-330,290)
        mult=calc('ADD',mult,remap(d,-.09,.145,-897,-920,.017,.38),-585,-410)
    if fingers:
        d=texture('acg_fingerprints009','opacity',.164,-1100,(.14,.32,.48))
        rs=calc('ADD',rs,remap(d,0.0,fingers,-937,-1193,.03,.275),-121,245)
        if k=='window':
            attach(remap(d,.039,.060,-625,-1437,.037,.285),ps.inputs['Alpha'])
    mix=node('MixRGB',-326,-476); mix.blend_type='MULTIPLY'
    attach(1.,mix.inputs[0]); attach(tuple(mat.diffuse_color),mix.inputs[1]); attach(mult,mix.inputs[2])
    attach(mix.outputs[0],ps.inputs['Base Color'])
    attach(rs,rough)

def turned_finish():
    """Shallow circular tool marks break up the large retainer highlight.
    Use distance on the lathe's own XY plane, in metres."""
    ps=material('turned','#686969',.321,.807,82)
    skin('turned',1120,.000052,(.74,1.,.86),wipes=.151,variation=.24)
    t=mats['turned'].node_tree
    def op(kind,x,y):
        n=t.nodes.new('ShaderNode'+kind); n.location=(x,y)
        return n
    co=op('TexCoord',-1560,536)
    planar=op('VectorMath',-1350,522)
    planar.operation='MULTIPLY'
    t.links.new(co.outputs['Object'],planar.inputs[0])
    planar.inputs[1].default_value=(1,1,0)
    r=op('VectorMath',-1140,508)
    r.operation='LENGTH'
    t.links.new(planar.outputs[0],r.inputs[0])
    cut=op('TexNoise',-910,533); cut.noise_dimensions='1D'
    t.links.new(r.outputs['Value'],cut.inputs['W'])
    cut.inputs['Detail'].default_value=1.32
    cut.inputs['Scale'].default_value=1740
    sheen=op('MapRange',-681,623)
    t.links.new(cut.outputs[0],sheen.inputs[0])
    sheen.inputs[1].default_value=.23; sheen.inputs[2].default_value=.81
    sheen.inputs[3].default_value=-.069; sheen.inputs[4].default_value=.057
    rs=ps.inputs['Roughness']
    add=op('Math',-441,608); add.operation='ADD'
    t.links.new(rs.links[0].from_socket,add.inputs[0])
    t.links.new(sheen.outputs[0],add.inputs[1])
    t.links.new(add.outputs[0],rs)
    scoring=op('Bump',-319,323)
    scoring.inputs['Strength'].default_value=.33
    scoring.inputs['Distance'].default_value=.000027
    t.links.new(cut.outputs[0],scoring.inputs['Height'])
    t.links.new(ps.inputs['Normal'].links[0].from_socket,scoring.inputs['Normal'])
    t.links.new(scoring.outputs[0],ps.inputs['Normal'])

def patina():
    turned_finish()
    skin('case',612,.000125,wipes=.196,variation=.254)
    skin('side',580,.000105,wipes=.11)
    skin('ink',710,.000065,wipes=.102,variation=.21)
    skin('leather',depth=.00044,variation=.45,leather=True,fingers=.149)
    leather=mats['leather'].node_tree.nodes.get('Principled BSDF')
    leather.inputs['Specular IOR Level'].default_value=.283
    skin('bright',1270,.000043,(.115,.54,1),wipes=.091,fingers=.135,variation=.20)
    skin('dural',1020,.000042,(.21,1,.63),wipes=.127,variation=.23)
    skin('nickel',940,.000067,(.26,.3,1),fingers=.08,variation=.24)
    skin('oxide',970,.000064,wipes=.118,variation=.23)
    skin('brass',1250,.000041,variation=.28)
    skin('track',980,.000034,variation=.4)
    skin('drag',605,.000046,variation=.32)
    skin('edge',1170,.000034,(.12,1,1),variation=.224)
    skin('window',800,0,fingers=.082)
    # A 2 mm parallel plate has very little effect on transmitted shadows.
    # Let the incident light reach the arris even with caustics disabled.
    pane=mats['silica'].copy()
    pane.name=PFX+'Protection'
    mats['pane']=pane
    t=pane.node_tree
    ps=t.nodes.get('Principled BSDF')
    ps.inputs['Base Color'].default_value=(.963,.991,.997,1.)
    ps.inputs['Transmission Weight'].default_value=.992
    ps.inputs['Metallic'].default_value=.013
    path=t.nodes.new('ShaderNodeLightPath'); path.location=(70,650)
    through=t.nodes.new('ShaderNodeBsdfTransparent'); through.location=(300,-230)
    through.inputs['Color'].default_value=(.941,.959,.967,1.)
    switch=t.nodes.new('ShaderNodeMixShader'); switch.location=(550,120)
    out=t.nodes.get('Material Output'); out.location=(812,120)
    t.links.new(path.outputs['Is Shadow Ray'],switch.inputs[0])
    t.links.new(ps.outputs[0],switch.inputs[1]); t.links.new(through.outputs[0],switch.inputs[2])
    t.links.new(switch.outputs[0],out.inputs[0])
    eye=pane.copy()
    eye.name=PFX+'Counter lens'
    mats['loupe']=eye
    glass=eye.node_tree.nodes.get('Principled BSDF')
    rough=glass.inputs['Roughness']
    eye.node_tree.links.remove(rough.links[0])
    rough.default_value=.096
    pane_surface(t,ps)
    # These are parallel faces within 2 mm. Trace the two surface
    # reflections separately and let the transmitted ray continue straight,
    # keeping light available at the mirror in a short-bounce interior.
    clear_cover(t,ps)
    # The counter glass is convex. Keep its front refraction and approximate
    # the plane back by a clear exit, leaving one bounce for the counter.
    gt=eye.node_tree
    mix=next(n for n in gt.nodes if n.type=='MIX_SHADER')
    back=gt.nodes.new('ShaderNodeNewGeometry')
    back.location=(-258,673)
    path=gt.nodes.new('ShaderNodeMath')
    path.operation='MAXIMUM'
    path.location=(310,662)
    gt.links.new(mix.inputs[0].links[0].from_socket,path.inputs[0])
    gt.links.new(back.outputs['Backfacing'],path.inputs[1])
    gt.links.new(path.outputs[0],mix.inputs[0])
    skin('ebon',760,.000059,fingers=.132,variation=.145)
    skin('foam',974,.00042,variation=.206)
    cut_cells()
    skin('wire',625,.000061,variation=.18)
    skin('tape',770,.000155,(.38,.65,1.),variation=.29)
    material('stock alloy','#A19F99',.318,.822,321)
    skin('stock alloy',1260,.000072,(.037,.79,1.32),wipes=.154,variation=.345)
    material('satin','#B7B9BA',.252,.79,332)
    skin('satin',928,.000076,(.045,.34,.79),fingers=.111,variation=.236)
    material('waxed red','#99152C',.366,.055,382)
    material('gunmetal','#4C5055',.371,.812,128)
    skin('gunmetal',920,.000042,(.065,1,.82),wipes=.141,variation=.24)
    material('tarnish','#736456',.331,.67,175)
    material('paper tape','#736A57',.71,.02,250)
    skin('paper tape',920,.000098,variation=.18)
    material('old plate','#92908A',.312,.79,113)
    skin('old plate',812,.000082,(.48,1.,.73),wipes=.244,fingers=.135,variation=.38)
    # Very low specular return on the black flock behind the carrier.
    flock=material('flock','#15161A',.871,0,247)
    flock.inputs['Specular IOR Level'].default_value=.088
    material('lapping','#C4E3DD',.074,.975)
    material('aluminised bevel','#E6F3F6',.067,.982)
    material('blued spring','#505F68',.184,.895)
    material('old brass','#937854',.436,.69,154)
    skin('old brass',680,.000076,variation=.42)
    material('brass bush','#A88553',.298,.71,180)
    skin('brass bush',826,.000059,variation=.31)
    material('check varnish','#79311F',.322,.064,128)
    material('nut','#99988D',.289,.837,193)
    skin('nut',767,.000058,(.71,.4,.15),fingers=.133,variation=.35)

def pane_surface(t,ps):
    """A clear centre and the last traces of a rag near the gasket.
    The annulus is in the pane's own coordinates. Use its two real surfaces
    for all reflections, including the crank above the window."""
    def node(kind,x,y):
        ob=t.nodes.new('ShaderNode'+kind)
        ob.location=(x,y)
        return ob
    def remap(signal,start,stop,lo,hi,x,y):
        ob=node('MapRange',x,y)
        t.links.new(signal,ob.inputs[0])
        for i,v in enumerate((start,stop,lo,hi),1): ob.inputs[i].default_value=v
        return ob.outputs[0]
    def op(kind,x,y,a,b,c=None):
        ob=node('Math',x,y)
        ob.operation=kind
        for i,value in enumerate((a,b,c)):
            if value is None: continue
            if isinstance(value,float): ob.inputs[i].default_value=value
            else: t.links.new(value,ob.inputs[i])
        return ob.outputs[0]
    raw=node('TexCoord',-2050,-310).outputs['Object']
    norm=node('VectorMath',-1800,-348)
    norm.operation='LENGTH'
    t.links.new(raw,norm.inputs[0])
    r=norm.outputs['Value']
    # Incomplete wipe arc, a little more scattered light where the
    # retaining ring and the spindle bush keep the cloth off the glass.
    coords=node('VectorMath',-1810,-815)
    coords.operation='ADD'
    coords.inputs[1].default_value=(.0037,-.00785,0.)
    t.links.new(raw,coords.inputs[0])
    n=node('VectorMath',-1590,-804)
    n.operation='LENGTH'
    t.links.new(coords.outputs[0],n.inputs[0])
    wipe=node('TexNoise',-1380,-795)
    wipe.noise_dimensions='1D'
    wipe.inputs['Scale'].default_value=846.
    wipe.inputs['Detail'].default_value=3.
    t.links.new(n.outputs['Value'],wipe.inputs['W'])
    tex=node('TexImage',-1830,-1170)
    tex.image=maps['acg_surfaceimperfections003']
    tex.projection='FLAT'
    vec=node('VectorMath',-2050,-1170)
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(5.57,5.57,5.57)
    t.links.new(raw,vec.inputs[0])
    t.links.new(vec.outputs[0],tex.inputs[0])
    dirt=remap(tex.outputs['Color'],.04,.33,0.,1.,-1410,-1180)
    arc=remap(wipe.outputs[0],.31,.76,.12,1.,-1150,-765)
    outer=remap(r,.055,.069,0.,1.,-1440,-160)
    inner=remap(r,.014,.027,.62,0.,-1440,-434)
    rim=op('MAXIMUM',-1150,-291,outer,inner)
    smears=op('MULTIPLY_ADD',-931,-589,dirt,.53,arc)
    haze=op('MULTIPLY',-710,-573,smears,rim)
    streak=op('MULTIPLY_ADD',-530,-701,dirt,.29,haze)
    rough=ps.inputs['Roughness']
    t.links.new(op('MULTIPLY_ADD',-285,-475,streak,.069,rough.links[0].from_socket),rough)
    # Airborne dust stays at the limits of the cloth stroke.
    matte=node('BsdfDiffuse',300,-868)
    matte.inputs['Color'].default_value=(.36,.421,.46,1.)
    haze_mix=node('MixShader',756,-91)
    t.links.new(op('MULTIPLY_ADD',104,-904,streak,.042,.0017),haze_mix.inputs[0])
    t.links.new(matte.outputs[0],haze_mix.inputs[2])
    haze_mix.name=PFX+'Scattered light'

def clear_cover(t,ps):
    ps.inputs['Metallic'].default_value=1.
    ps.inputs['Base Color'].default_value=(.86,.96,.99,1.)
    ps.inputs['Coat Weight'].default_value=0.
    face=t.nodes.new('ShaderNodeFresnel')
    face.inputs['IOR'].default_value=1.46
    face.location=(130,-420)
    tr=t.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs[0].default_value=(.984,.996,.997,1.)
    tr.location=(120,-660)
    comb=t.nodes.new('ShaderNodeMixShader')
    comb.location=(363,133)
    gate=next(n for n in t.nodes if n.type=='MIX_SHADER' and n.inputs[1].is_linked)
    t.links.new(face.outputs[0],comb.inputs[0])
    t.links.new(tr.outputs[0],comb.inputs[1])
    t.links.new(ps.outputs[0],comb.inputs[2])
    matte=t.nodes[PFX+'Scattered light']
    t.links.new(comb.outputs[0],matte.inputs[1])
    t.links.new(matte.outputs[0],gate.inputs[1])

def cut_cells():
    """Cut stock, with a few larger open cells on each sawn face and warmer
    compressed bands at the split and shoes."""
    t=mats['foam'].node_tree
    def node(kind,x,y):
        n=t.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    ps=t.nodes.get('Principled BSDF')
    col=ps.inputs['Base Color']
    tc=node('TexCoord',-1840,1000)
    texture=node('TexNoise',-1610,990)
    texture.inputs['Scale'].default_value=328
    texture.inputs['Detail'].default_value=1.94
    texture.inputs['Distortion'].default_value=.46
    t.links.new(tc.outputs['Object'],texture.inputs['Vector'])
    holes=node('TexVoronoi',-1590,1510)
    holes.inputs['Scale'].default_value=386
    t.links.new(tc.outputs['Object'],holes.inputs[0])
    opened=node('Math',-1280,1195)
    opened.operation='MULTIPLY_ADD'
    t.links.new(holes.outputs['Distance'],opened.inputs[0])
    opened.inputs[1].default_value=.71
    t.links.new(texture.outputs[0],opened.inputs[2])
    cells=node('MapRange',-1320,970)
    cells.interpolation_type='SMOOTHERSTEP'
    cells.inputs['From Min'].default_value=.471
    cells.inputs['From Max'].default_value=.714
    t.links.new(opened.outputs[0],cells.inputs[0])
    bump=node('Bump',-786,730)
    bump.inputs['Distance'].default_value=.00046
    bump.inputs['Strength'].default_value=.49
    t.links.new(cells.outputs[0],bump.inputs['Height'])
    t.links.new(ps.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    t.links.new(bump.outputs[0],ps.inputs['Normal'])
    tint=node('Attribute',-1300,450)
    tint.attribute_name=PFX+'compression'
    coat=node('MixRGB',-838,404)
    t.links.new(tint.outputs['Fac'],coat.inputs[0])
    t.links.new(col.links[0].from_socket,coat.inputs[1])
    coat.inputs[2].default_value=shared._linear('#AA8756')
    pits=node('MixRGB',-536,415)
    pits.blend_type='MULTIPLY'
    pits.inputs[0].default_value=.39
    t.links.new(coat.outputs[0],pits.inputs[1])
    t.links.new(cells.outputs[0],pits.inputs[2])
    oil=node('Attribute',-1226,202)
    oil.attribute_name=PFX+'skin oils'
    spot=node('MixRGB',-339,356)
    t.links.new(oil.outputs['Fac'],spot.inputs[0])
    t.links.new(pits.outputs[0],spot.inputs[1])
    spot.inputs[2].default_value=shared._linear('#68543D')
    t.links.new(spot.outputs[0],col)
    ps.inputs['Sheen Weight'].default_value=.089

def slotted(p,loc,axis=-Y,r=3,mat='nickel',worn=False,a=None):
    """The slot is cut across a domed head, with a dark floor below it."""
    twist=rng.uniform(0,tau) if a is None else a
    rot=(Z.rotation_difference(axis).to_matrix() @ Matrix.Rotation(twist,3,'Z')).to_euler()
    joint=(round(r,2),mat,worn)
    if joint not in screw_cache:
        v=[]; f=[]; material_ids=[]
        def add(verts,faces,index):
            i=len(v)
            v.extend(verts)
            f.extend(tuple(j+i for j in face) for face in faces)
            material_ids.extend([index]*len(faces))
        # Rolled locating washer and base of slot
        n=20 if r<4.5 else 32
        profile=[(1.12,-.22),(1.12,.015),(1.05,.058),(.94,.067),(.9,.155)]
        for j,((a0,z0),(a1,z1)) in enumerate(zip(profile,profile[1:])):
            verts=[(a0*cos(i*tau/n),a0*sin(i*tau/n),z0) for i in range(n)]+[(a1*cos(i*tau/n),a1*sin(i*tau/n),z1) for i in range(n)]
            add(verts,[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],1 if j!=1 else 2)
        add([(.9*cos(i*tau/n),.9*sin(i*tau/n),.155) for i in range(n)],[tuple(range(n))],1)
        for sign in (-1,1):
            levels=[(.98,.03,.12),(.98,.215,.12),(.86,.336,.13),(.66,.389,.145)]
            b=n//2+1
            verts=[]
            for k,(rr,h,wid) in enumerate(levels):
                a0=m.asin(wid/rr)
                for i in range(b):
                    a=a0+(pi-2*a0)*i/(b-1)
                    y=rr*sin(a)
                    if worn and i==b-1:
                        y*=1.0+.38*k
                    verts.append((rr*cos(a)*sign,y*sign,h))
            faces=[]
            for j in range(3):
                for i in range(b):
                    faces.append((i+b*j,(i+1)%b+b*j,(i+1)%b+b*j+b,i+b*j+b))
            faces.append(tuple(range(3*b,4*b)))
            add(verts,faces,0)
            if worn:
                add([(sign*x,sign*y,z) for x,y,z in [(-.64,.369,.40),(-.51,.254,.40),(.20,.153,.40),(.05,.22,.40)]],[(0,1,2,3)],3)
        me=bpy.data.meshes.new(PFX+'Turned head')
        me.from_pydata([V(q)*(.001*r) for q in v],[],f)
        for k in (mat,'stop','dural','bright'): me.materials.append(mats[k])
        for face,i in zip(me.polygons,material_ids): face.material_index=i
        me.update()
        screw_cache[joint]=me
    return new(p,'Slotted',loc,screw_cache[joint],rot)

def screw(p,loc,axis=-Y,r=4,mat='nickel',worn=False):
    global screw_count
    screw_count+=1
    return slotted(p,loc,axis,r,mat,worn)

def knurl(p,name,pos,axis,r,h,mat,count=48,cut=.53,bevel=.36):
    """Straight fluted rim with actual scallops at the grip."""
    n=2*count
    h0=min(bevel,h*.22)
    levels=[(r-h0,0,0),(r,h0,cut),(r,h-h0,cut),(r-h0,h,0)]
    v=[]
    for radius,k,depth in levels:
        for j in range(n):
            rd=radius-depth*(j%2)
            v.append((rd*cos(tau*j/n),rd*sin(tau*j/n),k))
    faces=[]
    for j in range(3):
        faces.extend((i+j*n,(i+1)%n+j*n,(i+1)%n+j*n+n,i+j*n+n) for i in range(n))
    faces.extend([tuple(reversed(range(n))),tuple(range(3*n,4*n))])
    return geo(p,name,v,faces,mat,pos,rot=Z.rotation_difference(axis).to_euler())

def rod(p,name,a,b,r,mat,n=20):
    d=V(b)-V(a)
    return pin(p,name,a,d.normalized(),r,d.length,mat,min(.36,r*.25),n)

def dial_xyz(r,a,y):
    x,z=polar(r,a)
    return (x,y,z)

# Engraver's round-nose lettering. Coordinates on a 6 x 10 body.
TYPE = {
    '0':[[(3,0),(1.5,.4),(.5,1.4),(0,3),(0,7),(.5,8.6),(1.5,9.6),(3,10),(4.5,9.6),(5.5,8.6),(6,7),(6,3),(5.5,1.4),(4.5,.4),(3,0)]],
    '1':[[(.5,7.7),(3.4,10),(3.4,0)]],
    '2':[[(0,7.4),(.6,9),(1.6,9.7),(3.2,10),(4.7,9.55),(5.6,8.6),(6,7.4),(5.6,6),(0,0),(6,0)]],
    '3':[[(.12,8.55),(1.35,9.62),(2.89,10),(4.37,9.81),(5.38,8.98),
          (5.7,7.77),(5.4,6.61),(4.39,5.72),(3.14,5.4),(1.82,5.4)],
         [(3.14,5.4),(4.39,5.21),(5.55,4.26),(6,2.84),(5.69,1.55),
          (4.55,.42),(3.05,0),(1.33,.35),(0,1.52)]],
    '4':[[(4.7,0),(4.7,7.1)],[(4.15,10),(0,3),(6.1,3)]],
    '5':[[(5.8,10),(.55,10),(.32,5.4),(2,6.15),(3.5,6.18),(4.8,5.68),(5.73,4.52),(6,2.7),(5.55,1.35),(4.2,.22),(2.8,0),(1.1,.45),(0,1.65)]],
    '6':[[(5.23,9.58),(4.1,10),(2.6,9.9),(1.1,9),(.17,6.3),(.17,2.8),(.61,1.25),(1.84,.21),(3,0),(4.6,.36),(5.84,1.9),(6,3.35),(5.55,4.9),(4.7,5.8),(3.23,6.3),(1.7,6.1),(.25,4.9)]],
    '7':[[(0,10),(6,10),(1.4,0)]],
    '8':[[(3,5.3),(1.28,5.9),(.49,7),(.49,8.2),(1.35,9.5),(3,10),(4.65,9.5),(5.51,8.2),(5.51,7),(4.72,5.9),(1.2,4.55),(0,3.35),(0,1.9),(1.4,.36),(3,0),(4.6,.36),(6,1.9),(6,3.35),(4.8,4.55),(3,5.3)]],
    '9':[[(6-x,10-z) for x,z in [(5.23,9.58),(4.1,10),(2.6,9.9),(1.1,9),(.17,6.3),(.17,2.8),(.61,1.25),(1.84,.21),(3,0),(4.6,.36),(5.84,1.9),(6,3.35),(5.55,4.9),(4.7,5.8),(3.23,6.3),(1.7,6.1),(.25,4.9)]]],
    'B':[[(0,0),(0,10),(3.5,10),(5.1,9.6),(5.6,8.4),(5.6,7.3),(5.1,6),(3.5,5.3),(0,5.3)],
         [(3.5,5.3),(5.1,4.7),(6,3.5),(6,2),(5.3,.65),(3.5,0),(0,0)]],
    'x':[[(.5,7),(5.5,0)],[(5.5,7),(.5,0)]],
    '/':[[(0,-.4),(5.6,10.6)]],
}
def engrave(p,txt,loc,height,mat='lacquer',angle=0,weight=.056):
    cv=bpy.data.curves.new(PFX+'Engraving','CURVE')
    cv.dimensions='3D'; cv.resolution_u=1; cv.bevel_depth=weight*height*.001
    cv.bevel_resolution=0; cv.use_fill_caps=True
    for i,digit in enumerate(txt):
        for line in TYPE[digit]:
            s=cv.splines.new('POLY')
            pts=s.points
            pts.add(len(line)-1)
            for pt,(x,z) in zip(pts,line):
                pt.co=(*mm(((x-3+8.85*(i-(len(txt)-1)*.5))*height*.095,0,(z-5)*height*.1)),1)
    cv.materials.append(mats[mat])
    return new(p,'Figures '+txt,loc,cv,(0,-rad(angle),0))

def scratches(p,loc,count=11,span=8,mat='scar',axis=0):
    x,y,z=loc
    for _ in range(count):
        w=rng.uniform(.045,.23)
        length=rng.uniform(.5,span)
        a=rng.gauss(axis,.195)
        u=x+rng.gauss(0,span*.35)
        v=z+rng.gauss(0,span*.22)
        path=[(u,v),(u+w*sin(a)+.1*length*cos(a),v-w*cos(a)+.1*length*sin(a)),
              (u+length*cos(a),v+length*sin(a)),
              (u-w*sin(a)+.17*length*cos(a),v+w*cos(a)+.17*length*sin(a))]
        poly(p,'Scrape',path,y-.035,.19,mat if rng.random()>.22 else 'oxide',0)

def attitude():
    fix=new(None,'Suspension',V(base.PIVOT)*1000)
    roll=new(fix,'Outer bearing')
    tube=new(roll,'Inner bearing')
    body=new(tube,'Fold',(0,0,-PITCH),rot=(0,0,ATTITUDE))
    move(roll,'rotation_euler',[(row[0],(angles(*row)[0],0,0)) for row in TRIM])
    move(tube,'rotation_euler',[(row[0],(0,angles(*row)[1],0)) for row in TRIM])
    return fix,roll,tube,body

def exit_cut(ob,n,side):
    """Subdivide just three courses along the exit of the knife cut.
    A ragged edge in silhouette, no free strands on the optics."""
    import bmesh
    rand=random.Random(1832+side)
    mesh=ob.data
    bm=bmesh.new()
    bm.from_mesh(mesh)
    keep={v for v in bm.verts if v.index>=3*n}
    edges=[e for e in bm.edges if e.verts[0].index//n==e.verts[1].index//n<3]
    bmesh.ops.subdivide_edges(bm,edges=edges,cuts=2,use_grid_fill=True)
    bm.normal_update()
    for vert in bm.verts:
        if vert in keep: continue
        x,y,z=vert.co*1000
        if z>-116: continue
        y=abs(y)
        # Short missing crescents, largest near the notch in the lower
        # port lip. Peaks under a millimetre between them break the silhouette.
        face=m.exp(-((x+157+side*7)/10)**2)
        chip=0.
        if side<0:
            chip=(m.exp(-((y-155)/3.53)**2)*1.95
                  +m.exp(-((y-145)/2.7)**2)*1.71)*face
        chip+=m.exp(-((x+89-11*side)/5)**2-((y-203)/11)**2)*2.11
        r=rand.uniform(-.52,.48)
        vert.co+=vert.normal*((r-.37*chip)*.001)
        vert.co.z+=.001*(.76*chip+rand.uniform(-.32,.38))
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

def foam_pad(roll,side):
    """Knife-cut packing pads. Vary both the splits and edge profile.
    A shaped top receives the two pressure shoes and a relief clears the gimbal.
    """
    a=new(roll,'Split bumper',(7,0,0))
    rand=random.Random(FOAM_SEED+side)
    def edge(x,y,h):
        # A convex outer edge, slack at the ends where the stock turns inward
        # and slimmer at the pinch points under the bed.
        xc=x+side*4+.13*(y-164)
        pinch=(m.exp(-((xc-84)/28)**2-((y-135)/38)**2)
               +m.exp(-((xc+104)/29)**2-((y-163)/48)**2))
        taper=m.exp(-((x+171)/58)**2)+m.exp(-((x-171)/51)**2)
        split=m.exp(-((h+86)/19)**2)
        heel=m.exp(-((h+136)/16)**2)
        lip=m.exp(-((h+136)/3.2)**2)
        tip=m.exp(-((x+155)/13)**2)
        nick=(2.84 if side<0 else .5)*m.exp(-((y-142+side*22)/5.63)**2)*tip
        nick+=3.65*m.exp(-((x+68+side*24)/6.9)**2-((y-209)/7.1)**2)
        # An uneven edge where the blade left the bottom of the stock.
        margin=max(0.,min(1.,(max(abs(x)-141,abs(y-148)-43))/14))
        cut=lip*margin
        bite=cut*(nick+.48*rand.uniform(-1,1)+.19*sin(.34*x+.61*y))
        # Bottom half set back a little on the adhesive. Two thumb-deep
        # flats under the shoes, one distinct dent on the port outside corner.
        flat=m.exp(-((x+101+.21*(y-153))/25)**4-((y-156)/37)**4)
        press=(pinch*2.35+1.9*taper+flat*2.61)*heel
        lean=-.046 if side==-1 else .031
        if k==0:
            y+=lean*x
            x-=lean*(y-148)
        wave=sin(.032*x+side*1.5+.021*y)
        y=y-26*taper+1.2*sin(x*.061+1.4*side)+.43*cos(h*.29)+.062*(h+87)
        y+=2.4*wave*split-(1+.6*side)*pinch-1.12*bite*max(0,(y-176)/26)
        ripple=.63*sin(x*.041+y*.045+side)+.28*sin(y*.087-x*.109)+rand.uniform(-.19,.19)
        z=h+press+.00012*x*x+ripple+(2.08*wave+.008*x+pinch*1.9)*split
        z+=bite+tip*heel*(.29*sin(y*.25)+.35*sin(y*.107+2.8*side))
        x+=1.27*sin(y*.08+side)+.48*sin(h*.1)+rand.uniform(-.21,.21)+tip*bite
        pinch_point=m.exp(-((x+149)/22)**2)
        if side<0:
            jam=m.exp(-((y-177)/21)**2-((h+132)/21)**2)*pinch_point
            x+=5.4*jam
            y-=5.1*jam
            z+=5.46*jam
            scar=m.exp(-((y-126-.27*(h+89))/5.3)**2-((h+94)/17)**2)
            x+=5.2*pinch_point*scar
            z+=1.43*pinch_point*split*sin(y*.102)
            if k==0: z-=split*3.91*pinch_point
            # A short tear opens onto the split at the old pinch.
            if k==0:
                rip=m.exp(-((y-130+.39*(h+89))/4.22)**2-((h+89)/13)**2)*pinch_point
                z-=rip*6.21
                x+=rip*5.06
        else:
            z+=2.7*split*pinch_point*cos(y*.078)
            if k==0: y-=3.5*heel*pinch_point
        if k==0:
            # The exit face of the cut drags out in tiny peaks. Larger
            # missing bits are concentrated on the exposed inboard lip.
            forward=m.exp(-((x+156+side*7)/13.)**2)
            underside=m.exp(-((h+135.5)/7.4)**2)
            # Keep the tear coherent through the thickness of the lip.
            sawn=underside*(.08+.56*margin+.22*forward)
            if side>0:
                sawn*=1.-.58*forward*m.exp(-((y-135)/31)**2)
            on_end=sin(.60*y+side*.48)+.54*sin(.32*y+1.)+.48*cos(1.05*y)
            on_side=sin(.39*x+.026*y)+.68*cos(.21*x-.009*y)+.28*sin(.83*x+.061*y)
            z+=sawn*((1.-forward)*on_side+.96*forward*on_end-.23)
            a=side*9+111
            torn=m.exp(-((y-a+.19*(h+135))/6.9)**2-((h+133)/9.3)**2)*forward
            x+=torn*1.97+.37*forward*on_end*underside
            z+=torn*(2.31 if side<0 else .88)
            if side<0:
                snap=m.exp(-((y-138)/5.42)**2-((h+134)/6.)**2)*forward
                x+=snap*3.4
                z+=snap*3.71
        return (x,side*(y+cos(x*.042)*1.3+rand.uniform(-.28,.28)),z)
    def outline(inset):
        # radii of the vertical cuts are smaller than the rounded foam lips
        w=158-inset
        b=60-inset
        pts=[]
        for j in range(4):
            x0,y0,x1,y1=[(-w,-b,w,-b),(w,-b,w,b),(w,b,-w,b),(-w,b,-w,-b)][j]
            n=nx if j%2==0 else nv
            for i in range(n):
                t=i/n
                x=x0+t*(x1-x0)
                y=y0+t*(y1-y0)
                radius=7.4 if k==0 else 9.5
                dx=max(abs(x)-w+radius,0)
                dy=max(abs(y)-b+radius,0)
                if dx*dx+dy*dy>radius**2:
                    f=1-radius/m.hypot(dx,dy)
                    x-=m.copysign(dx*f,x)
                    y-=m.copysign(dy*f,y)
                pts.append((x,y))
        return pts
    # A narrow grey seam behind the split, deeper and slightly older on port.
    d=1.55 if side==1 else -1.35
    for k,stations in enumerate([
        [(-136,2.5),(-135.52,.92),(-134,.13),(-129,-.15),(-116,-1.1),(-105,-1.53),
         (-99,-1),(-94,.01),(-90,1.83),(-87.4,5.2),(-86.75,10.7)],
        [(-83.7,9),(-82.3,3.44),(-80.8,1.41),(-77,0),(-67,-1.1),(-59,-1.5),(-48,0),
         (-41,1.73),(-37,4.1),(-34.8,6.3),(-32,9)],
        [(-90,21),(-87,19),(-82.6,17 if side==-1 else 15),(-79.2,21)]]):
        nx,nv=PAD_GRID if k<2 else (25,10)
        verts=[];f=[]
        for j,(h,off) in enumerate(stations):
            path=outline(off)
            n=len(path)
            for i,(x,y) in enumerate(path):
                q=edge(x+(7.86 if side<0 else -6.32)*(k==0),y+148+(2.46 if k==0 else -1),h+d*.64)
                verts.append(q)
                if j:
                    t=i+(j-1)*n;u=(i+1)%n+(j-1)*n
                    f.append((t,u,u+n,t+n))
        # Close the cut faces with a continuous rectangular grid. Follow the
        # taper across the pad instead of letting the corners pull on its centre.
        for top in [False,True]:
            h,off=stations[-1 if top else 0]
            first=(len(stations)-1)*n if top else 0
            idx={}
            for iv in range(nv+1):
                for ix in range(nx+1):
                    if iv==0: index=first+ix
                    elif ix==nx: index=first+nx+iv
                    elif iv==nv: index=first+2*nx+nv-ix
                    elif ix==0: index=first+2*(nx+nv)-iv
                    else:
                        index=len(verts)
                        u=2*ix/nx-1; v=2*iv/nv-1
                        x=(158-off)*u; y=(60-off)*v
                        bow=(1-u*u)*(1-v*v)*1.14
                        if k==0 and not top:
                            bow+=.77*m.exp(-.00083*(x-side*56)**2)
                        verts.append(edge(x+(7.86 if side<0 else -6.32)*(k==0),y+148+(2.46 if k==0 else -1),
                                          h+d*.64+(bow if top else -bow)))
                    idx[ix,iv]=index
                    if iv*ix:
                        quad=(idx[ix-1,iv-1],idx[ix,iv-1],index,idx[ix-1,iv])
                        f.append(quad if top else quad[::-1])

        ob=geo(a,'Cut foam' if k<2 else 'Old split',verts,[q[::side] for q in f],
               'foam' if k<2 else ('felt' if side<0 else 'tape'),smooth=True)
        if k<2:
            ob.data.attributes.new(PFX+'compression',type='FLOAT',domain='POINT')
            tint=ob.data.attributes.new(PFX+'skin oils',type='FLOAT',domain='POINT')
            attr=ob.data.attributes[PFX+'compression']
            for j,(x,y,z) in enumerate(verts):
                gap=m.exp(-((z+85)/10.1)**2)
                pressure=m.exp(-((abs(x)-100)/25)**2-((z+44)/21)**2)
                stain=.149*(1-k)+.67*gap+.45*pressure
                thumb=0.
                if side<0:
                    # A darker split and a grey rub where a hand pushes the pad aside.
                    if k==0:
                        thumb=.73*m.exp(-((x+141)/22)**2-((y+151)/14)**2-((z+122)/16)**2)
                        thumb+=.46*m.exp(-((x+149)/18)**2-((y+121)/5)**2-((z+98)/11)**2)
                    thumb+=.48*gap*m.exp(-((x+138)/51)**2)
                else:
                    stain+=.09
                    thumb=.68*m.exp(-((x+151)/16)**2-((y-97)/18)**2-((z+69)/15)**2)
                attr.data[j].value=min(.96,stain*rand.uniform(.57,1.26))
                tint.data[j].value=min(.96,thumb*rand.uniform(.72,1.34))
            if k==0:
                exit_cut(ob,n,side)
                from foam_reference import match_cut
                match_cut(ob.data,side)
    for s in [-1,1]:
        box(a,'Pressure shoe',(s*102,side*149,-30),(46,104,13),'side',3)
        pin(a,'Shoe bolt',(s*101,side*139,-31),Z,6.5,21,'dural',1)
        # A folded strap from the shoe stud to the bottom rail of the
        # cradle. A pair of bright edges remains just above the foam.
        x=s*159-7
        y=side*139
        box(a,'Shoe strap',((x+s*101)*.5,y,-20.2),(abs(x-s*101)+26,32,6.81),'dural',1.18)
        box(a,'Fold on strap',((x+s*101)*.5,y-side*14.63,-15.8),
            (abs(x-s*101)+8,3.17,13.5),'stock alloy',.81)
        pin(a,'Shoe nut',(s*101,y,-17.4),Z,10.6,6.3,'nickel',.61,6)
        ring(a,'Shoe washer',(x,y,-27.16),-Z,10.83,5.86,2.45,'stock alloy',.66,32)
        pin(a,'Tie head',(x,y,-29.33),-Z,8.03,6.73,'passivated',.94,6)
        pin(a,'Tie centre',(x,y,-35.95),-Z,4.88,1.68,'gunmetal',.4,18)
        # A thin adhesive-backed angle carries the cut end at the rail.
        # Its outer return remains visible between the locking bar and foam.
        edge_x=s*145-3
        box(a,'Packing plate',(edge_x,side*98.6,-28.61),(47,57,3.51),
             'dural',1.02,rot=(0,0,.013*side))
        box(a,'Packing bond',(edge_x,side*98.6,-32.87),(45,55,6.41),
             'felt',1.37,rot=(0,0,.013*side))
        # The forward bolt sits beyond the corner of the pad on port.
        slotted(a,(s*169.96-7,side*104,-12.1),s*X,5.7,'satin',a=.38+side+s*.14)

def torsion(parent,pos,axis,r,turns,hand):
    p=new(parent,'Counterbalance',pos,rot=Z.rotation_difference(axis).to_euler())
    pin(p,'Bobbin',(0,0,-2),Z,r-4.7,turns*4.8+5,'ebon',.93,48)
    ring(p,'Collar',(0,0,-2),Z,r+2,r-7,4,'dural',.72,40)
    # The last exposed wrap terminates on a lug.
    v=[]
    for j in range(turns*32+1):
        t=j/32
        a=t*tau*hand+.21
        v.append((r*cos(a),r*sin(a),4+t*4.8))
    cable(p,'Clock spring',v,2.14,'satin',False)
    box(p,'Anchor',(r,6,turns*4.8+4),(10,12,13),'oxide',1.5)
    pin(p,'Keeper',(0,0,turns*4.8+5),Z,r+1,4,'nickel',.66,48)
    return p

def trunnion_stop(fix):
    """Clamping lever and spring retainers on the forward face of the yoke.
    The keeper loop is tethered at both ends, outside the moving cradle."""
    material('passivated','#B3B4AA',.455,.29,112)
    skin('passivated',633,.000161,(.2,1,1),wipes=.16)
    p=new(fix,'Yoke lock',(-275,0,0),rot=(0,0,-pi*.5))
    # Rolled-over bright edge of the folded mounting plate.
    box(p,'Bright lip',(0,1.84,42.02),(379,2.38,4.86),'bright',.61)
    box(p,'Mounting land',(0,1.73,53.45),(186.2,2.54,20.34),'passivated',.67)
    for i in (-1,1):
        x=i*71.53
        pin(p,'Counterbore',(x,.73,52.41),-Y,7.73,1.71,'gunmetal',.18,24)
        pin(p,'Stud',(x,-.53,52.41),-Y,6.91,5.72,'nickel',.46,6)
        # Two retaining clips through the clevis ends with a dab of red varnish.
        pin(p,'Pin extension',(47*i,-3.41,14),-Y,5.87,10.08,'satin',.64,24)
        ring(p,'Red collar',(47*i,-7.5,14),-Y,7.1,5.51,3.36,'waxed red',.61,28)
        a=rad(20*i-37)
        wire=[(u,v) for u,v in arc(8.68,-120,201,24)]
        wire.extend([(-8.44,-5.71),(-14.72,-3.66),(-16.23,-3.84)])
        pts=[(47*i+u*cos(a)-v*sin(a),-10.78+v*.07,14+u*sin(a)+v*cos(a)-4.36)
             for u,v in wire]
        cable(p,'Hairpin',pts,1.24,'nickel',False)
    # The cam bears on a rubbing washer about the X pivot.
    pin(p,'Stepped pivot',(0,.42,0),-Y,12.22,13.7,'oxide',.68,36)
    pin(p,'Seat',(0,-10.76,0),-Y,18.62,4.91,'bright',1.13,48)
    ring(p,'Stop ring',(0,-12.2,0),-Y,18.94,16.71,1.71,'tarnish',.34,36)
    arm=new(p,'Cam clamp',(0,-15.46,0),rot=(0,rad(19),0))
    poly(arm,'Brake lever',[(-13,-8),(-7,-14),(9,-14),(18,-9),(58,-6),
               (95,-9),(100,-5),(100,5),(95,9),(58,6),(18,9),
               (9,14),(-7,14),(-13,8)],-8.1,8.41,'lining',1.8)
    pin(arm,'Hex nut',(0,-7.85,0),-Y,10.76,7.18,'satin',1.2,6)
    slotted(arm,(0,-14.95,0),-Y,6.83,'tarnish',a=1.09)
    box(arm,'Grip sleeve',(85,-4,0),(47,17.8,19.74),'tarnish',4.78,nseg=4)
    box(arm,'Knob end',(103.6,-4.17,.08),(6.33,18.1,19.9),'tarnish',2.1)
    box(arm,'Lock check',(84,-13,0),(5.36,.68,14.4),'waxed red',.28)
    # Restrained off-white end of the safety check.
    box(arm,'Paint stripe',(85,-4.31,-9.76),(4.01,11.38,.51),'lacquer',.18)
    box(arm,'Paint on end',(84.48,-12.67,-6.99),(4.69,.85,4.24),'lacquer',.34)
    pin(arm,'Tether pin',(90,-12,1),-Y,4.12,6.1,'nickel',.68,24)
    pin(arm,'Tether retainer',(90,-17,1),-Y,5.26,2.68,'passivated',.49,28)
    fixed=V((143,1.8,43.2))
    pin(p,'Loop pin',fixed,-Y,5.24,18,'satin',1,24)
    pin(p,'Loop retainer',(143,-13.2,43.2),-Y,7.8,4.21,'dural',.7,28)
    # A soft, dark braided lanyard lying just forward of the packing.
    wire=new(p,'Lanyard',(143,-10.9,43.2))
    b=V((90*cos(rad(19))+sin(rad(19)),-30.23,cos(rad(19))-90*sin(rad(19))))
    span=b-wire.location*1000
    pts=[(143,-11,45),(148,-11.83,41),(153,-16,14),(151,-24,-25),
         (135,-33,-60),(116,-35,-64),(103,-34,-56),(87,-32,-33),
         (82.37,-30.09,-27.8),b]
    cable(wire,'Lanyard loop',[V(pt)-wire.location*1000 for pt in pts],2.38,'scorch',True,7)
    pin(wire,'Swage',(7.16,-3.14,-21.03),V((.158,-.174,-.969)).normalized(),3.14,10.61,'tarnish',.41,20)
    wire.rotation_mode='AXIS_ANGLE'
    move(wire,'rotation_axis_angle',[(f,(rad(d),*span.normalized())) for f,d in
        ((1,0),(106,-.55),(131,3.19),(146,-2.81),(162,2.4),(182,-1.07),(206,.27),
         (242,0),(484,0),(501,2.3),(519,-3.15),(533,1.68),(547,-.94),
         (562,.48),(578,-.15),(597,0),(840,0))])


def yoke(fix,roll,tube):
    trunnion_stop(fix)
    ceiling=1000*(base.CEILING-base.PIVOT[2])
    for s in PAD_SIDES:
        box(fix,'Upper angle',(s*234,0,55),(57,408,26),'case',2.5)
        box(fix,'Crosspiece',(s*237,0,43),(73,398,8),'stock alloy',1.3)
        box(fix,'Return angle',(s*269,0,53),(8,392,26),'passivated',1.2)
        for t in (-1,1):
            box(fix,'Foot',(s*245,t*174,(ceiling+67)/2),(77,81,ceiling-67),'rubber',3)
            box(fix,'Bed',(s*245,t*174,66),(82,86,12),'dural',1.6)
            pin(fix,'Foot washer',(s*241,t*172,40),-Z,17,4,'nickel')
            pin(fix,'Pivot bolt',(s*241,t*172,36),-Z,10.4,8,'passivated',.7,6)
            pin(fix,'Stud',(s*241,t*172,29),-Z,5.7,7,'oxide',.41)
            slotted(fix,(s*272.9,t*156,53),s*X,4,'dural')
            slotted(fix,(s*272.9,t*98,53),s*X,4,'nickel')
            box(fix,'Stiffener',(s*228,t*58,19),(52,9,47),'oxide',1.64)
            slotted(fix,(s*245,t*106,39),-Z,6,'bright')
        box(fix,'Cheek',(s*229,0,13),(30,128,64),'passivated',5)
        box(roll,'Trunnion',(s*158,0,0),(24,395,49),'dural',3)
        box(roll,'Gimbal',(0,s*181,0),(332,26,51),'oxide',3)
        pin(roll,'Bearing',(s*151,0,0),s*X,22,116,'nickel',1,36)
        torsion(roll,(s*171,0,0),s*X,28,6,s)
        ring(fix,'Race',(s*242,0,0),s*X,31,19,15,'oxide',1,40)
        ring(fix,'Cover',(s*253,0,0),s*X,28,19,6,'bright',1,40)
        pin(roll,'Pivot bolt',(s*266,0,0),s*X,14,9,'passivated',1,6)
        pin(roll,'Lock screw',(s*274,0,0),s*X,7,2,'nickel',.28)
        pin(tube,'Axle',(0,s*77,0),s*Y,17,124,'steel',1)
        pin(roll,'Damper',(0,s*151,0),s*Y,35,54,'oxide',2.1,40)
        torsion(tube,(0,s*99,0),s*Y,25,7,-s)
        ring(roll,'Friction disc',(0,s*202,0),s*Y,33,16,9,'nickel',1.5,48)
        ring(tube,'Cap',(0,s*210,0),s*Y,26,15,6,'oxide',.7,36)
        pin(tube,'Pivot bolt',(0,s*201,0),s*Y,16,19,'passivated',1,6)
        slotted(tube,(0,s*219,0),s*Y,7.3,'dural')
        for t in (-1,1):
            # Small triangular linkage on the outboard clevis.
            a=(s*247,76*t,38); b=(s*280,47*t,14); c=(s*257,17*t,-20)
            rod(fix,'Lug',a,b,5.4,'passivated')
            rod(fix,'Link',b,c,4.2,'passivated')
            pin(fix,'Bearing stud',b,-s*X,7.3,46,'passivated',.66)
            slotted(fix,b,s*X,5.4,'oxide')
            box(roll,'Locking bar',(s*159,t*104,-24),(27,112,7),'passivated',1.1)
            for w in (76,126):
                slotted(roll,(s*170,t*w,4),s*X,4.1,'nickel')
            slotted(roll,(s*153,t*194,2),t*Y,5.6,'bright')
        foam_pad(roll,s)
    ring(tube,'Gimbal hub',(0,0,-26),Z,94,74,46,'oxide',1)

def dressed_barrel():
    """Mixed sheen in the black lacquer. Oil from handling interrupts
    the reflection in two places. The top gathers more fine grey dust."""
    ma=mats['ink'].copy()
    ma.name=PFX+'Stoved enamel'
    mats['barrel']=ma
    t=ma.node_tree
    ps=t.nodes.get('Principled BSDF')
    def node(kind,x,y):
        n=t.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def feed(a,b):
        if isinstance(a,(float,tuple,int)): b.default_value=a
        else: t.links.new(a,b)
    def op(kind,a,b,x,y):
        n=node('Math',x,y)
        n.operation=kind
        feed(a,n.inputs[0]); feed(b,n.inputs[1])
        return n.outputs[0]
    def fade(src,low,high,x,y):
        n=node('MapRange',x,y)
        n.interpolation_type='SMOOTHERSTEP'
        feed(src,n.inputs[0])
        feed(low,n.inputs[1]); feed(high,n.inputs[2])
        return n.outputs[0]
    raw=node('TexCoord',-2380,1250)
    s=node('SeparateXYZ',-2190,1130)
    feed(raw.outputs['Object'],s.inputs[0])
    z=s.outputs[2]
    dist=op('SUBTRACT',z,.188,-2010,680)
    foot=fade(op('ABSOLUTE',dist,0,-1830,685),.019,.081,-1620,785)
    neck=fade(op('ABSOLUTE',op('SUBTRACT',z,.379,-2020,950),0,-1820,906),.012,.048,-1610,1042)
    hands=op('MAXIMUM',foot,neck,-1350,826)
    coords=node('Mapping',-2200,1890)
    feed(raw.outputs['Object'],coords.inputs[0])
    coords.inputs['Scale'].default_value=(4.81,4.81,5.07)
    coords.inputs['Rotation'].default_value=(.78,-.24,.14)
    img=node('TexImage',-1910,1930)
    img.image=maps['acg_fingerprints009']
    img.projection='BOX'; img.projection_blend=.23
    feed(coords.outputs[0],img.inputs[0])
    prints=op('MULTIPLY',hands,fade(img.outputs['Color'],.065,.48,-1620,1732),-1300,1660)
    dust=fade(z,.466,.667,-1860,1410)
    fog=node('TexNoise',-1950,2272)
    feed(raw.outputs['Object'],fog.inputs[0])
    fog.inputs['Scale'].default_value=49
    fog.inputs['Detail'].default_value=5
    top=op('MULTIPLY',dust,fog.outputs[0],-1110,1450)
    shift=op('MULTIPLY',prints,.117,-1050,1762)
    bright=op('ADD',shift,op('MULTIPLY',top,.146,-852,1450),-652,1580)
    col=ps.inputs['Base Color']
    stain=node('MixRGB',-436,1563)
    feed(bright,stain.inputs[0])
    feed(col.links[0].from_socket,stain.inputs[1])
    feed(shared._linear('#564D43'),stain.inputs[2])
    feed(stain.outputs[0],col)
    r=ps.inputs['Roughness']
    rough=op('ADD',r.links[0].from_socket,.034,-780,1136)
    worn=op('ADD',rough,op('MULTIPLY',prints,.16,-834,935),-488,1086)
    feed(op('ADD',worn,op('MULTIPLY',top,.17,-641,770),-290,926),r)
    ps.inputs['Specular IOR Level'].default_value=.36
    ps.inputs['Coat Weight'].default_value=.034
    ps.inputs['Coat Roughness'].default_value=.247

def focus_lock(tube):
    """Fine adjustment at the barrel joint. A fluted, hollow draw ring,
    black oxide on the knurl and a narrow turned edge through it."""
    n=208
    levels=[(75.53,-327.6,0),(78.15,-327.6,0),(79.31,-326.45,.96),
            (79.31,-313.18,.96),(78.16,-312.11,0),(75.53,-312.11,0)]
    verts=[]; faces=[]
    for j,(r,h,cut) in enumerate(levels):
        for i in range(n):
            a=tau*i/n
            x=r-cut*(i%2)
            verts.append((x*cos(a),x*sin(a),h))
            u=j*n+i;v=j*n+(i+1)%n
            faces.append((u,v,(v+n)%(len(levels)*n),(u+n)%(len(levels)*n)))
    geo(tube,'Focus knurl',verts,faces,'ebon')
    ring(tube,'Milled shoulder',(0,0,-329.6),Z,78.55,74.91,2.24,'dural',.49,80)
    ring(tube,'Joint shim',(0,0,-312.57),Z,77.82,75.21,1.8,'gunmetal',.29,80)
    ring(tube,'Scale',(0,0,-344.3),Z,77.86,75.61,14.81,'side',.65,96)
    ring(tube,'Land',(0,0,-346.79),Z,77.12,75.35,2.56,'oxide',.33,80)
    for j in range(-8,14):
        a=rad(191+3.5*j)
        height=(7.28 if j%5==0 else 3.3)
        end=V((cos(a),sin(a),0))*77.84
        box(tube,'Scale division',end-Z*(330.52+height/2),(.31,1.41 if j==0 else .93,height),
             'tape' if j%5==0 else 'dural',.0,(0,0,a))
    a=rad(191.25)
    box(tube,'Datum',(77.06*cos(a),77.06*sin(a),-306.21),(.46,2.76,8.34),
             'lacquer',.09,(0,0,a))
    # Pinching screw, head clear of the padding and the counterweight.
    boss=new(tube,'Lock screw seat',(0,0,-301.84),rot=(0,0,rad(230)))
    box(boss,'Locking shoe',(77.2,0,0),(11.57,27.8,14.96),'oxide',1.4)
    pin(boss,'Boss',(81,0,0),X,8.16,5.17,'dural',.48,28)
    knurl(boss,'Clamp key',(85.6,0,0),X,9.36,9.74,'gunmetal',29,.63)
    pin(boss,'Key face',(94.8,0,0),X,7.46,1.29,'oxide',.26,24)
    slotted(boss,(96.05,0,0),X,4.1,'nickel',a=.34)
    box(boss,'Lacquer dash',(85.7,-1.5,7.83),(5.34,2.72,.81),'waxed red',.19,(0,.067,.09))
    # Darkened second joint at the anodised foot.
    ring(tube,'Shoulder shim',(0,0,-690.4),Z,77.65,75.73,3.2,'ebon',.45,88)
    ring(tube,'Seating line',(0,0,-687.92),Z,76.78,75.7,.95,'nickel',.21,88)
    q=new(tube,'Foot lock',(0,0,-698.64),rot=(0,0,rad(215)))
    box(q,'Clevis',(84,0,1.3),(9.7,25,14.21),'side',1.62)
    for sign in (-1,1):
        slotted(q,(88.77,6.8*sign,1.9),X,3.07,'dural',a=.52+.68*sign)
    box(q,'Joint',(85,0,1.55),(7.91,1.95,13.27),'stop',.26)

def tube_pickup(tube):
    """A small lead over the starboard edge of the focus collar. Stock tape
    bonds it halfway down the tube. Only the free section can respond."""
    a=new(tube,'Pickup',rot=(0,0,rad(117)))
    box(a,'Contact case',(80,0,-338),(19.3,25.8,17.6),'case',1.94)
    slotted(a,(89.53,0,-337),X,4.04,'tarnish',a=.93)
    pin(a,'Gland',(84,0,-344),-Z,5.76,10.53,'dural',.56,24)
    pin(a,'Sleeve',(84,0,-351),-Z,3.18,14.31,'wire',.36,24)
    cable(a,'Helical guard',[(84+3.74*cos(i*tau/14),3.74*sin(i*tau/14),-353.6-i*2.1/14)
                             for i in range(14*6+1)],.77,'nickel',False)
    # Terminate in the robust foot band, off the throat of the instrument.
    box(a,'Entry',(83,0,-698),(15,22,16),'oxide',2.3)
    pin(a,'Locknut',(84,0,-691),Z,6.42,6.6,'stock alloy',.68,8)
    pin(a,'Bush',(84,0,-686),Z,4.42,10.91,'ebon',.7,24)
    lead=cable(a,'Sender lead',[(84,0,-362),(84,0,-375),(91,-4,-406),
              (85,-4,-441),(78,0,-468),(78,0,-499),(80,1,-525),(99,3,-583),
              (111,4,-628),(85.4,.4,-665),(84,0,-671),(84,0,-678)],2.38,'wire',True,10)
    lead.shape_key_add(name='Rest')
    bend=lead.shape_key_add(name='Slack')
    keys=lead.data.shape_keys
    keys.name=PFX+'Loose lead'
    bend.slider_min=-1
    for k,factor in [(2,.42),(3,.26),(6,.13),(7,.69),(8,1.),(9,.17)]:
        pt=bend.data[k]
        offset=V((-.00085,-.0061,.0012))*factor
        pt.co+=offset
        pt.handle_left+=offset
        pt.handle_right+=offset
    for f,value in [(1,0),(103,.12),(122,-.48),(140,.39),(155,-.27),(167,.17),(182,-.12),
                    (204,.11),(244,0),(498,0),(522,.34),(539,-.66),(553,.96),
                    (568,-.43),(583,.23),(598,-.12),(615,.046),(631,0),(840,0)]:
        bend.value=value
        bend.keyframe_insert(data_path='value',frame=f)
    base.sequence(keys)
    # The tape follows the bent jacket and wrinkles on its abrupt shoulders.
    rand=random.Random(361)
    v=[]; f=[]
    for i in range(53):
        angle=-.722+i*1.79/52
        for j in range(8):
            t=j/7-.5
            ragged=(.025*rand.uniform(-1,1)+.069*t) if i in (0,52) else 0
            u=angle+ragged
            bulge=4.83*m.exp(-((angle+.01*t)/.069)**2)
            crease=.82*m.exp(-((angle-.703+.069*t)/.026)**2)
            r=76.29+bulge+crease+.065*rand.uniform(-1,1)
            r+=max(0,angle-.91)**2*78*(.5-t)
            v.append((r*cos(u),r*sin(u),-485.1+26.74*t+4.3*u+.28*rand.uniform(-1,1)))
            if j*i:
                k=len(v)-1
                f.append((k-9,k-1,k,k-8))
    tape=geo(a,'Linen binder',v,f,'twill',smooth=True)
    tape.modifiers.new(PFX+'Linen thickness','SOLIDIFY').thickness=.00047


def telescope(tube):
    dressed_barrel()
    ring(tube,'Black tube',(0,0,-717),Z,R_TUBE,R_TUBE-4,751,'barrel',1,112)
    material('twill','#5E5C54',.68,.04,285)
    skin('twill',825,.000175,(.94,.79,.61),variation=.33)
    focus_lock(tube)
    tube_pickup(tube)
    ring(tube,'Cell',(0,0,-21),Z,72.6,50,46,'case',.6,80)
    pin(tube,'Objective 100',(0,0,6),Z,50.25,10,'silica',1.5,80)
    ring(tube,'Retainer',(0,0,18),Z,55,50,8,'ebon',.5,80)
    for j in range(6):
        a=tau*j/6
        slotted(tube,(62*cos(a),62*sin(a),24.94),Z,3.2,'dural')
    for z in (-110,-431,-666):
        ring(tube,'Knife edge',(0,0,z),Z,72.3,53,4,'stop',.44,64)
    for z,r,h,ma in [(-165,80,22,'nickel'),(-311,77,10,'case'),(-715,85,25,'oxide')]:
        ring(tube,'Band',(0,0,z),Z,r,R_TUBE-.5,h,ma,.8,96)
        if r>77:
            ring(tube,'Lip',(0,0,z+h-2),Z,r+.6,r-2.3,2,'dural',.34,80)
            for k in range(6):
                a=tau*(k+.38)/6
                v=V((cos(a),sin(a),0))
                slotted(tube,v*r+Z*(z+.5*h),v,3.3,'dural')
        else:
            ring(tube,'Overlap',(0,0,z-1),Z,76.5,75,1.53,'ebon',.14,80)
    box(tube,'Lugs',(-78,-11,-154),(13,30,19),'dural',2)
    pin(tube,'Clamp',(-80,-30,-154),Y,6.6,37,'oxide',.81,24)
    slotted(tube,(-80,-30,-154),-Y,4.84,'nickel')

def shell(p):
    # Thin plates leave a real recess behind glass, and an open throat below the tube.
    # Dissolve the triangulation from the drilled opening before cutting the
    # bevels. Long sliver triangles otherwise crease the reflection on the face.
    import bmesh
    panel=poly(p,'Port skin',OUTLINE,FRONT,5,'used face',.86,[arc(76,0,360,96)[:-1]])
    bm=bmesh.new()
    bm.from_mesh(panel.data)
    bm.normal_update()
    bmesh.ops.dissolve_limit(bm,angle_limit=.002,verts=bm.verts[:],edges=bm.edges[:])
    bm.to_mesh(panel.data)
    bm.free()
    panel.data.update()
    # The shortest edge is just under 5 mm. The default clamp mistakenly
    # limits the deburring to 0.15 mm near the concave angles.
    rounded=panel.modifiers[0]
    rounded.use_clamp_overlap=False
    rounded.width=.00109
    rounded.segments=4
    poly(p,'Starboard skin',OUTLINE,87,5,'case',1)
    for (x,z),(u,w) in zip(OUTLINE,OUTLINE[1:]+OUTLINE[:1]):
        if z==w==294: continue
        if x==u==119:
            # Open exit to the long camera, aligned with the selected ray.
            h=119*gate().z/gate().x
            a=new(p,'Relay seat',(116.5,0,h),rot=(0,0,pi/2))
            poly(a,'Exit flange',[(-88,-106-h),(88,-106-h),(88,99-h),(-88,99-h)],-5,5,
                  'side',.63,[arc(34,0,360,56)[:-1]])
            continue

        length=m.hypot(u-x,w-z)
        box(p,'Folded wall',((x+u)/2,0,(z+w)/2),(length+1,177,5),'side',.85,
            (0,-m.atan2(w-z,u-x),0))
    for s in (-1,1):
        box(p,'Shoulder',(s*87,0,292),(27,177,6),'case',.7)
        box(p,'Return',(0,s*81,292),(150,15,6),'case',.7)
    for s in (-1,1):
        for x,z in COVER_HOLES:
            ma='nickel' if rng.random()<.5 else 'dural'
            if s<0:
                ma={(-7,284):'gunmetal',(91,243):'oxide',(109,81):'stock alloy',
                    (93,-152):'satin',(-192,77):'bright',(91,284):'tarnish'}.get((x,z),ma)
            screw(p,(x,92*s,z),Y*s,3.85,ma,s==-1 and (x,z) in ((109,81),(91,243)))
    chafe(p)
    speed_cover(p)

def mirror_edge(flat):
    """Cross section of the ground edge. The two polished bevels can see
    the port slits at quite different points in the selection."""
    # Y, height below the first surface, finish going up to next station.
    profile=[(-67.38,-9.34,'back bevel'),(-68.31,-8.85,'back bevel'),
             (-69.62,-7.97,'edge'),(-69.62,-5.61,'back bevel'),
             (-69.57,-5.1,'arris'),(-69.52,-4.71,'lapping'),
             (-68.96,-2.62,'aluminised bevel'),(-67.77,-.45,'slide'),
             (-67.11,-.085,'slide'),(-66.19,-.08,None)]
    verts=[(x,y,z) for y,z,_ in profile for x in (-63.4,63.4)]
    faces=[(k,k+1,k+3,k+2) for k in range(0,len(verts)-2,2)]
    keys=['edge','arris','back bevel','slide','lapping','aluminised bevel']
    ob=geo(flat,'Ground edge',verts,faces,keys[0])
    for key in keys[1:]:
        ob.data.materials.append(mats[key])
    for f,(_,_,key) in zip(ob.data.polygons,profile):
        f.material_index=keys.index(key)
    # Rear thickness visible beneath the rough grind and the thin setting shim.
    box(flat,'Edge foil',(0,-69.54,-7.66),(124,.35,.59),'bright',.125)
    box(flat,'Silver overlap',(0,-69.58,-5.12),(126,.19,.32),'chrome',.07)
    box(flat,'Pressed cork',(0,-69.52,-9.76),(121,.73,1.03),'track',.21)
    box(flat,'Bedding',(0,-68.1,-9.53),(128,3.6,1.2),'ebon',.27)

def carrier_spring(flat,s):
    """Returned ends of two spring clips on the carrier. One lies almost
    flush, the other has a slight twist and a bow under compression."""
    if s<0:
        edge=[(51.,-70.64),(48.1,-71.03),(46.45,-71.31),
              (44.22,-72.053),(41.4,-72.945),(37.76,-74.025),
              (34.49,-74.927),(33.17,-75.15),(32.43,-75.08),
              (31.46,-74.31),(30.96,-72.82),(30.36,-70.16)]
    else:
        edge=[(51.,-70.77),(48.66,-71.33),(47.58,-71.37),(46.83,-71.23),
              (45.1,-70.77),(41.5,-69.78),(38.7,-69.01),(37.2,-68.52)]
    verts=[]; faces=[]
    for i,(x,y) in enumerate(edge):
        span=min(1.,max(0.,(50-x)/16))
        twist=(.048-.101*span) if s<0 else -.035
        h=1.47-.48*span**3
        # Offset the rolled stock perpendicular to its centreline.
        dx,dy=(V(edge[min(len(edge)-1,i+1)])-V(edge[max(0,i-1)])).normalized()
        for sign,d in [(-1,0),(1,0),(1,.61),(-1,.61)]:
            verts.append((s*(x+d*dy),y-d*dx+twist*sign*h,-12.17+sign*h-.31*span))
        if i:
            k=4*i
            for j in range(4):
                a,b=k+j,k+(j+1)%4
                faces.append((a-4,b-4,b,a)[::s])
    k=len(verts)
    faces.extend([(3,2,1,0)[::s],(k-4,k-3,k-2,k-1)[::s]])
    geo(flat,'Spring return',verts,faces,'blued spring',b=.116)

def lower_mirror(rot):
    # In XZ, the reflected ray makes angle beta to +X. The mirror surface
    # is at (beta - 90)/2 to +X. It and the telltale share the same axle.
    beta=m.atan2(gate().z,gate().x)
    flat=new(rot,'Mirror',(0,0,0),rot=(0,rad(SELECT[-1][1])-(beta-pi*.5)*.5,0))
    box(flat,'Mirror bed',(0,0,-11.7),(133,136,6),'oxide',1.5)
    box(flat,'Optical flat',(0,0,-4.9),(129,135,9.2),'glass',1.51,nseg=4)
    box(flat,'Silvering',(0,0,-.38),(126,133,.76),'slide',.29)
    mirror_edge(flat)
    box(flat,'Carrier',(0,-67.8,-11.8),(129,4.7,5.9),'dural',.84)
    box(flat,'Edge seam',(0,-70.22,-12.7),(121,.3,1.1),'oxide',.09)
    for s in (-1,1):
        box(flat,'Clip shim',(s*52,-68.83,-6.15),(10.18,1.6,15.44),'track',.21)
        box(flat,'Clip',(s*52,-65,-6.5),(8.85,12,16),'stock alloy',.87)
        box(flat,'Leaf foot',(s*52,-69.7,-13.36),(9.78,2.2,2.21),'oxide',.42)
        carrier_spring(flat,s)
        ring(flat,'Clip washer',(s*52,-70.91,-6.3),-Y,3.09,1.97,.38,'dural',.1,24)
        slotted(flat,(s*52,-71.13,-6.3),-Y,2.24,'oxide')
        box(flat,'Spring',(s*52,-5,-13),(8,122,6.9),'ebon',.5)
        for sign in (-1,1):
            pin(flat,'Tie',(s*48,sign*30,-16),Z,3.6,2,'bright',.5,16)
        # Stub trunnions preserve the whole aluminised face.
        pin(rot,'Axle',(0,66*s,0),s*Y,9.84,51 if s==-1 else 23,'oxide',.7,36)
        pin(rot,'Boss',(0,66*s,0),s*Y,14.5,9,'dural',1,40)
    ring(rot,'Gland',(0,-72,0),-Y,12,9.5,16,'ebon',1,36)

    # The annular recess is blind. Flock the back around its bearing so the
    # reflected light stays on the edge of the moving flat.
    box(rot.parent,'Flocked backing',(-37,86.9,0),(276,1.01,238),'flock',.41)
    barrel(rot.parent,'Labyrinth',(0,85,0),-Y,
           [(58,-2),(58,.77),(56.9,2.03),(54,2.39),(51,2.39),
            (48,1.01),(37.4,1.01),(35.6,2.8),(34.7,2.8),(34.7,-2)],'flock',64,True)

def bezel(p):
    # The dark inspection pane is a separate, thin plate. A pair of concentric
    # rebates keeps the glint on the edge without adding a light.
    ring(p,'Glass step',(0,-84,0),-Y,77,69,10,'ebon',.7,96)
    ring(p,'Seat O ring',(0,-91,0),-Y,85.2,74,2.4,'stop',.4,120)
    barrel(p,'Window bezel',(0,-92,0),-Y,
           [(83.1,0),(84.7,1.8),(84.7,4.7),(83.9,5.5),(82,5.5),
            (81.8,4.9),(81.3,4.9),(81.1,5.6),(75.5,5.6),(74,4.1),(72,3.6),(72,0)],
           'turned',160,True)
    ring(p,'Polished lip',(0,-95.4,0),-Y,74.1,72,2.8,'satin',.42,160)
    ring(p,'Gasket',(0,-93.6,0),-Y,72.2,69.55,3.2,'ebon',.45,128)
    # A stepped, blackened light trap just behind the pane. The displaced
    # inner ellipse shows the gap to the mirror as the lens moves past it.
    barrel(p,'Light trap',(0,-76,0),-Y,
           [(72,0),(72,14.1),(68.9,14.1),(68.4,13.7),(68.4,10.5),
            (67.4,10.1),(67.4,6.1),(65.83,5.3),(65.83,.82),(66.64,0)],
           'oxide',112,True)
    ring(p,'Trap lip',(0,-80.7,0),-Y,67.77,65.61,1.34,'dural',.31,96)
    ring(p,'Glass collar',(0,-90,0),-Y,16.2,9.96,6.21,'oxide',.78,48)
    ring(p,'Collar recess',(0,-96,0),-Y,14.9,10.3,2,'ebon',.45,48)
    ring(p,'Collar seat',(0,-97,0),-Y,12.9,10,1.93,'nickel',.33,48)
    ring(p,'Inspection glass',(0,-92,0),-Y,71,10.1,2,'pane',.41,100)
    for i,a in enumerate((112,160,206,252,298,343,28,73)):
        head=('dural','nickel','tarnish','nickel','nickel','dural','bright','nickel')[i]
        slotted(p,dial_xyz(78.3,a,-97.55),-Y,2.56,head)
    for a,b in [(122,132),(139,145),(220,222),(258,266),(342,347),(74,78)]:
        sector(p,'Polished scratch',82,82.27,a,b,-97.58,.4,'nickel',12,0)

def contact_arcs(p):
    """Interrupted witness lines on the quadrant and turned retaining ring.
    The brass wiped off the lips is concentrated where the pin comes down."""
    rand=random.Random(CONTACT_SEED)
    def streak(r,a,b,width,y):
        n=max(5,round((b-a)*1.48))
        drift=rand.uniform(-.35,.35)
        v=[]; faces=[]
        for j in range(n+1):
            t=j/n
            center=r+drift*t+rand.uniform(-.048,.048)
            w=.5*width*(.12+sin(pi*t)**.48)*rand.uniform(.32,1.31)
            for side in (1,-1):
                v.append(dial_xyz(center+w*side,a+(b-a)*t,y))
            if j:
                k=2*j
                faces.append((k-2,k,k+1,k-1))
        return v,faces
    batches={}
    for r0,a,b,maxlen,count,spread,d,finishes in [
         (92.13,-3.9,55.22,26,24,1.53,-99.98,('dural','scar','nickel','case')),
         (92.4,62.98,82.24,10,13,1.11,-99.97,('dural','oxide','scar','case')),
         (92.05,49.7,55.55,6.4,14,1.57,-100.03,('track','drag','nickel','dural')),
         (92.25,-4.15,.8,4,9,1.47,-100.04,('nickel','track','brass','scar')),
         (78.9,325,413,19,18,1.45,-97.69,('nickel','oxide','scar','dural')),
         (79.6,84,173,7,12,.96,-97.69,('nickel','oxide','scar','dural')),
         (76.5,181,210,6.3,7,.57,-97.68,('scar','nickel','oxide','dural')),
         (78.3,226,275,9.81,8,1.41,-97.69,('nickel','oxide','tarnish','dural'))]:
        for j in range(count):
            radius=r0+rand.uniform(-spread,spread)
            ln=rand.uniform(.52,maxlen)
            ang=rand.uniform(a,b-ln)
            key=rand.choice(finishes)
            w=rand.uniform(.093,.43)
            verts,faces=streak(radius,ang,ang+ln,w*(1.42 if r0>90 else 1),d-j*.0024)
            vv,ff=batches.setdefault(key,([],[]))
            off=len(vv)
            ff.extend(tuple(off+i for i in face) for face in faces)
            vv.extend(verts)
    for key,(v,f) in batches.items():
        geo(p,'Stroke on quadrant',v,f,key)

def rubbed_track(p,lo,hi,used):
    """The plunger sweeps a 6 mm path when it drags. Only small islands
    reach bright metal. The scars stop at the first and last bores."""
    rand=random.Random(662+int(lo))
    n=int(1.93*(hi-lo))
    v=[]; f=[]
    for i in range(n+1):
        u=i/n
        a=lo+(hi-lo)*u
        sides=1.0 if used else .77
        # A few millimetres either side of the frequently selected stop
        # have lost most of the blueing. Let the middle thin away.
        wear=(.66+.2*cos(rad(6*a+28))+.12*sin(rad(37*a))
              +.31*m.exp(-((a-56)/8)**2)+.27*m.exp(-((a+4)/6)**2))
        r=92.23+.071*sin(.56*a)+.11*cos(.22*a)
        for sign in (1,-1):
            w=(1.36+wear*1.89+rand.uniform(-.43,.41))*sides
            v.append(dial_xyz(r+w*sign,a,-99.683))
        if i:
            j=2*i
            f.append((j-2,j,j+1,j-1))
    ob=geo(p,'Spring track',v,f,'oxide')
    ob.modifiers.new(PFX+'Track skin','SOLIDIFY').thickness=.00021
    for i,(r,width,start,stop,ma) in enumerate([
                 (92.21,.83,lo,hi,'track' if used else 'scar'),
                 (92.39,.20,lo,hi,'old plate' if used else 'dural'),
                 (91.25,.34,lo,lo+(hi-lo)*.19,'drag'),
                 (93.64,.27,hi-(hi-lo)*.16,hi,'nickel')]):
        v=[]; f=[]
        m0=max(7,int((stop-start)*1.63))
        for j in range(m0+1):
            t=j/m0
            a=start+t*(stop-start)
            w=width*(1-.58*sin(pi*t)+rand.uniform(-.17,.25))
            rr=r+.114*sin(.47*a)+rand.uniform(-.076,.098)
            for sign in (1,-1): v.append(dial_xyz(rr+w*sign,a,-99.736-i*.046))
            if j:
                k=2*j
                f.append((k-2,k,k+1,k-1))
        geo(p,'Glazed track',v,f,ma)

def setting_plate(p):
    """Drilled steel sector with sight marks and liners worn through to brass."""
    angles=(86.15,59,-7.7)
    holes=[]
    for a in angles:
        x,z=polar(92.2,a)
        holes.append([(x+u,z+v) for u,v in arc(4.81,0,360,32)[:-1]])
    sector(p,'Joint',85.6,115,-39,111,-94,3,'stop',80,.38)
    for name,ri,ro,u,v,depth,h,mat,b in [
           ('Scale backing',86.5,114,-38.5,110,-98.8,5.2,'nickel',.27),
           ('Black scale',87.2,113.1,-38,109.5,-99.58,1.4,'case',.18)]:
        poly(p,name,arc(ro,u,v,87)+arc(ri,v,u,87),depth,h,mat,b,holes)
    rubbed_track(p,-4.72,56.05,True)
    rubbed_track(p,61.98,83.2,False)
    contact_arcs(p)
    for a in (-33.5,105.5):
        slotted(p,dial_xyz(96.1,a,-99.6),-Y,3.04,'bright')
    for k,a in enumerate(angles):
        x,z=polar(92.2,a)
        pin(p,'Recess floor',(x,-93.6,z),-Y,4.7,1.1,'stop',.11,36)
        ring(p,'Sleeve',(x,-94.42,z),-Y,4.94,3.65,5.24,'scorch',.27,48)
        barrel(p,'Collet',(x,-99.46,z),-Y,
               [(5.86,0),(6.08,.3),(5.81,1.07),(5.34,1.32),(5.05,1.32),
                (4.48,.86),(3.63,-.15),(3.63,-.95),(4.71,-.95),(4.71,0)],
               ('old brass','brass bush','brass')[k],64,True)
        cap=new(p,'Edge of bore',(x,-100.815,z))
        # The linings are worn brightest on the side where the pin enters.
        for c,d in [(32,63),(66,75),(142,150),(226,235)]:
            sector(cap,'Polish',4.91,5.57,c-41*k,d-41*k,-.04,.25,'drag',9,0)
        # Stakes around the press fit. Irregular flats on the mouth from
        # a tilted punch, bright on the leading side.
        for j,theta in enumerate([(122,259,346),(48,177,283),(16,143,254)][k]):
            foot=new(cap,'Stake',dial_xyz(5.41,theta,.18),rot=(0,-rad(theta),0))
            foot.scale=(.84,.95,1.)
            poly(foot,'Peened lip',[(-.91,-.53),(.45,-.71),(1.11,-.22),(.84,.21),
                  (-.24,.54),(-.95,.41)],-.27,.64,'drag' if j else 'brass bush',.08)
            poly(foot,'Punch mark',[(-.68,-.17),(.11,-.46),(.68,-.22),(.32,.22),
                  (-.37,.31)],-.325,.19,'oxide',.045)
        box(p,'Key line',dial_xyz(105.65,a,-99.6),(12.02,.3,2.15),'lacquer',.06,(0,-rad(a),0))
        # Stencilled to the shoulder of its seat so that no number is hidden at rest.
        t=(78.25,44.7,-20.63)[k]
        fig=engrave(p,str(SETTINGS[k]),dial_xyz((99.58 if k==2 else 103.7),t,-99.63),
                    7.22 if k==2 else 7.2,'lacquer',angle=(0,-38,-8)[k],weight=.069)
        if k==2:
            fig.scale.x=.895
            fig.scale.z=1.085

    # Waxy, dry stroke from the port edge of the indexing line.
    dab=[(96,-9.62),(98.1,-9.21),(103.2,-10.03),(106,-10.48),(108,-10.11),(110.2,-10.40),
         (111.2,-10.18),(112,-11.11),(110.2,-11.52),(107.6,-11.37),(105,-11.78),
         (104.6,-11.52),(100,-10.72),(97.3,-10.45)]
    poly(p,'China marker',dab,-99.957,.42,'pencil',.058)
    cable(p,'Wax fleck',[(97.5,-99.88,-9.05),(102,-99.82,-9.7),(109,-99.81,-10.28)],.23,'pencil')
    for x,z,w in [(98,-9,.41),(106,-11.9,.98),(104,-9.85,.34),(108.6,-9.28,.62),(111,-11.72,.59)]:
        box(p,'Pigment',(x,-99.735,z),(w,.42,.34),'pencil',.064,(0,.19,0))


def index_spring(arm,dog):
    """The slot exposes a short compression spring behind the runner pin.
    Translate each turn parallel to the stem so wire gauge stays constant."""
    start,end=19.58,39.64
    y=-114.36
    pin(arm,'Stop seat',(16,y,0),X,3.43,start-16,'oxide',.38,32)
    pin(arm,'Guide stem',(18,y,0),X,.96,21.32,'gunmetal',.21,24)
    pin(dog,'Piston',(end,y,0),X,3.27,2.61,'brass',.34,28)
    ring(dog,'Cup',(end+.68,y,0),X,3.39,2.9,.47,'oxide',.11,28)
    count=SPRING_TURNS*24
    radial=8
    v=[]; faces=[]
    for j in range(count+1):
        u=j/count
        phase=SPRING_TURNS*tau*u+.51
        for k in range(radial):
            t=tau*k/radial
            r=SPRING_R+WIRE_R*cos(t)
            v.append((start+(end-start)*u+WIRE_R*sin(t),y-r*cos(phase),r*sin(phase)))
            if j:
                a=radial*(j-1)+k
                b=radial*(j-1)+(k+1)%radial
                faces.append((a,b,b+radial,a+radial))
    helix=geo(arm,'Index spring',v,faces,'bright',smooth=True)
    helix.shape_key_add(name='Free')
    full=helix.shape_key_add(name='Compressed')
    keys=helix.data.shape_keys
    keys.name=PFX+'Spring travel'
    full.slider_min=-.1
    throw=min(travel for _,travel in DOG)
    for i,p in enumerate(full.data):
        p.co.x+=throw*.001*(i//radial)/count
    for f,travel in DOG:
        full.value=travel/throw
        full.keyframe_insert(data_path='value',frame=f)
    base.sequence(keys)
    for fc in base.action_curves(keys.animation_data.action):
        for p in fc.keyframe_points:
            p.handle_left_type=p.handle_right_type='AUTO_CLAMPED'

def slide(arm):
    """The dog first lifts on the shaft, then retracts into the channel.
    Let it run out under spring tension just as the axle reaches the last seat."""
    dog=new(arm,'Sliding index')
    move(dog,'location',[(f,mm((travel,0,0))) for f,travel in DOG])
    # The guide finger is visible through the milled slot.
    box(dog,'Runner',(59,-110.67,0),(38,5.1,9.43),'gunmetal',.95)
    box(dog,'Tongue',(56.6,-113.66,0),(30.8,1.16,4.8),'ebon',.46)
    pin(dog,'Locking pin',(43,-113.14,0),-Y,3.21,4.84,'brass',.38,36)
    pin(dog,'Rivet',(43,-117.7,0),-Y,1.67,.91,'side',.21,28)
    index_spring(arm,dog)
    def slope(ob):
        # Planar on each face, pointing down to within two mm of the collet.
        for v in ob.data.vertices:
            v.co.y+=.33*(v.co.x-.071)
        ob.data.update()
    path=[(68,-8.62),(79,-7.87),(88,-5.8),(96,0),(88,5.8),(79,7.87),(68,8.62)]
    slope(poly(dog,'Spear',path,-116.42,5.21,'satin',.82))
    slope(poly(dog,'Index enamel',[(71,-5.79),(78,-5.36),(83.1,-4.54),(90.13,-1.69),
                  (94,0),(86,3.23),(83.04,4.6),(74.3,5.64),(73.4,5.3),(72.9,5.77),
                  (71.28,5.82),(71.46,4.56),(71.03,4.29),(70.85,.16)],-116.73,.62,'waxed red',.104))
    slope(poly(dog,'Index point',[(74.61,-1.16),(82.62,-1.07),(86.3,-.98),
                  (94.34,0),(86.1,1.17),(75,1.38),(75.2,.78)],-116.92,.38,'lacquer',.09))
    slope(poly(dog,'Rub',[(71.4,-5.31),(73.14,-5.7),(73.87,-5.54),(72.65,-5.16),(73.7,-4.5),
                       (72.77,-4.14),(72.43,-4.7),(71.55,-4.27)],-116.77,.27,'nickel',.04))
    # Dings on the thumb side break through both the primer and red infill.
    for x,z,w,h,finish in [(72.2,4.95,1.86,.79,'chip'),(74.5,5.19,.81,.37,'undercoat'),
                 (73.4,-4.34,1.2,.59,'chip'),(71.56,-3.8,.61,.9,'undercoat'),
                 (83.54,-4.18,1.84,.38,'nickel'),(85.7,-3.48,.83,.28,'chip'),
                 (89.54,1.53,1.11,.43,'chip'),(75.1,-.64,.86,.5,'undercoat')]:
        path=[(x+w*u,z+h*v) for u,v in ((-.49,-.5),(.05,-.68),(.51,-.14),(.27,.12),
                                       (.38,.46),(.05,.36),(-.21,.58),(-.31,.16))]
        slope(poly(dog,'Worn enamel',path,-116.99,.44,finish,0))
    pin(dog,'Plunger',(92.2,-97.3,0),-Y,3.18,9.45,'brass',.52,32)
    ring(dog,'Spring collar',(91.5,-101.41,0),-Y,4.15,3.09,5.2,'oxide',.4,36)
    # Narrow milled runners at the edges of the slide.
    for s in (-1,1):
        box(arm,'Guide',(54,-109.15,s*9.39),(27,6.81,2.37),'oxide',.66)
        box(arm,'Return stop',(63,-113.3,s*9.55),(8,4,2.13),'dural',.6)
    # Recessed track bleached by the end of the follower.
    box(arm,'Floor',(43,-107,0),(48,3,16),'stop',.66)
    for i,(z,u,w) in enumerate([(2.57,51,74),(3.18,46,70),(-2.75,48,67),(-3.32,46,76)]):
        poly(dog,'Runner score',[(u,z),(u+3,z-.13),(w,z+.21),(w-2.76,z+.27),(u+6,z+.09)],
             -113.32-i*.01,.19,'dural' if i else 'nickel',0)

def lock_tab(arm):
    """One tang of a thin lock washer folded up the nut's flat.
    A fitter's check stroke bridges the slotted axle and the nut."""
    # Profile in the radial plane normal to the upper left wrench flat.
    tab=new(arm,'Tab washer',rot=(0,-rad(154),0))
    bend=[(8.1,-121.87),(10.51,-121.87),(10.86,-122.2),
          (10.79,-126.63),(10.28,-127.99),(9.78,-128.01),
          (9.66,-127.68),(10.07,-126.49),(10.11,-122.89),
          (9.98,-122.63),(8.1,-122.61)]
    plate=new(tab,'Fold plane',rot=(pi*.5,0,0))
    poly(plate,'Folded tang',bend,-3.15,6.3,'tarnish',.13)
    # Small oil-dark counterbores and edge scrapes in the hub.
    for a in (88,268):
        centre=dial_xyz(14.37,a,-121.23)
        pin(arm,'Spanner hole',centre,-Y,1.18,.42,'stop',.11,18)
        seat=new(arm,'Tool mark',centre)
        sector(seat,'Rolled edge',1.09,1.39,72-a,207-a,-.46,.36,'nut',10,0)
    for a,b,r in [(15,51,17.53),(54,72,17.61),(109,147,17.94),(169,175,17.91)]:
        mark=sector(arm,'Turning',r,r+.26,a,b,-118.68,.24,'gunmetal',16,0)
        for v in mark.data.vertices:
            v.co.y-=(.01873-m.hypot(v.co.x,v.co.z))*1.89/1.73
        mark.data.update()
    mark=new(arm,'Varnish',rot=(0,-rad(62),0))
    poly(mark,'Check on nut',[(7.55,.6),(7.84,-.91),(9.58,-1.08),(10.48,-.64),
          (10.15,-.23),(10.39,.68),(9.29,.57),(8.46,.94)],-128.551,.48,
          'check varnish',.076)
    poly(mark,'Flake on rim',[(9.4,.78),(9.67,1.22),(10.09,1.35),(10.35,1.08),
          (10.12,.7)],-128.426,.42,'check varnish',0)
    poly(mark,'Check on shaft',[(4.11,-.33),(5.05,-.77),(6.12,-.51),(7.87,-.86),
         (8.24,-.28),(8.03,.73),(6.7,.61),(6.31,.25),(5.76,.57),
         (4.89,.64)],-128.81,.57,'check varnish',.093)
    stroke=cable(mark,'Check on screw',[(2.96,-130.44,-.08),(3.67,-130.3,-.07),
             (4.41,-130.07,.12),(5.25,-128.75,-.07),(6.03,-128.66,.07)],
             .57,'check varnish',False)
    for i,pt in enumerate(stroke.data.splines[0].points):
        pt.radius=(.69,1.19,1.13,1.,.96)[i]

def handle(arm):
    path=([(-48,-11),(-21,-11),(-9,-14),(8,-14),(52,-10),(53,-8.8),(53,8.8),
           (52,10),(8,14),(-9,14),(-21,11),(-48,11)]+
           [(-48+x,z) for x,z in arc(11,90,270,20)[1:-1]])
    slot=[(23+x,z) for x,z in arc(5.22,90,270,16)]+[(44+x,z) for x,z in arc(4.48,270,450,12)]
    poly(arm,'Crank',path,-116,9.5,'stock alloy',.82,[slot])
    # Cut a dark oil line on both shoulders of the channel.
    for s in (-1,1):
        poly(arm,'Oiled slot',[(20,5.35*s),(21,6.04*s),(28,5.84*s),
                   (43,5.18*s),(47,4.02*s),(43,4.45*s),(23,5.2*s)],-116.051,.34,'gunmetal',0)
        poly(arm,'Hand polished edge',[(17,s*12.41),(21,s*12.15),(50.9,s*9.52),
                    (51.8,s*9.05),(32,s*10.48),(25,s*11.31)],-116.03,.37,'bright',0)
    # Shallow rubbing, parallel to the slide. Interrupted tool cuts on the head.
    strokes=random.Random(9034)
    for i in range(12):
        a=strokes.uniform(22.,43.)
        b=min(52,a+strokes.uniform(1.8,12.1))
        z=strokes.uniform(6.2,8.65)*(-1 if i<4 else 1)
        poly(arm,'Nick',[(a,z),(a+.4,z+.16),(b,z-.08),(b-1,z-.21),(a+1.7,z-.14)],
                    -116.073-i*.003,.18,'tarnish' if i%3 else 'chip',0)
    for x,z,w,h in [(33.2,5.1,11,.52),(43.2,4.67,4.3,.34),(35.45,-4.95,7.2,.44),
                    (44.7,-4.8,3.18,.36),(38.4,-5.62,5.37,.24),(24.2,5.38,3,.44)]:
        path=[(x-w*.54,z),(x-w*.27,z-h*.5),(x+w*.07,z-h*.24),(x+w*.53,z+h*.05),
              (x+w*.36,z+h*.3),(x+w*.04,z+h*.14),(x-w*.12,z+h*.4)]
        poly(arm,'Slot wear',path,-116.065,.25,'oxide',0)
    slide(arm)

    pin(arm,'Ferrule',(0,-101,0),-Y,18.5,8,'ebon',1,64)
    barrel(arm,'Dial centre',(0,-113,0),-Y,
           [(18.1,0),(19.5,1),(20,2.5),(19.7,4.5),(19.2,5.08),(18.73,5.08),
            (18.73,5.61),(17,7.5),(15.8,8.1),(8,8.1),(7,7.6)],'gunmetal',80)
    ring(arm,'Thrust bearing',(0,-120.5,0),-Y,13.5,8.8,2.1,'gunmetal',.4,64)
    # Break the edges of each wrench flat individually, so the nut
    # retains its six planes as the lever goes round.
    poly(arm,'Jam nut',arc(11.12,4,364,6)[:-1],-128.31,6.2,'nut',.62,
             [arc(6.85,0,360,24)[:-1]])
    ring(arm,'Seat bevel',(0,-127.83,0),-Y,8.79,6.75,.72,'gunmetal',.25,42)
    ring(arm,'Shim',(0,-120.28,0),-Y,15.35,12.77,1.24,'track',.23,56)
    for start,length in [(14,69),(88,7),(99,87),(197,33),(268,74)]:
        sector(arm,'Score',14.66,14.89,start,start+length,-121.56,.21,'nickel',max(4,length//3),0)
    pin(arm,'Axle end',(0,-127.7,0),-Y,7.2,.91,'ebon',.36,40)
    slotted(arm,(0,-128.36,0),-Y,5.4,'oxide',False,2.39)
    lock_tab(arm)
    pin(arm,'Stud',(-47,-115,0),-Y,6,18,'nickel',.81,40)
    ring(arm,'Crank washer',(-47,-115.3,0),-Y,10.4,5.9,3,'oxide',.5,36)
    barrel(arm,'Thumb',(-47,-120,0),-Y,[(7.8,0),(9,.9),(9,3),(8.8,4),(8.1,6),
           (8.2,8),(10.2,12),(11.8,15),(12.2,18),(12.1,36),(11.1,38),(9.35,39),(8.3,39)],'ebon',64)
    knurl(arm,'Fluting',(-47,-137.5,0),-Y,12.65,17,'ebon',56,.51,.7)
    ring(arm,'Bearing',(-47,-157.8,0),-Y,8.7,5.7,2.6,'dural',.44,48)
    slotted(arm,(-47,-159.2,0),-Y,5.1,'gunmetal',False,.37)
    slotted(arm,(-29,-116,0),-Y,2.63,'dural')

def selector(p):
    rot=new(p,'Mirror spindle')
    move(rot,'rotation_euler',[(f,(0,-rad(a),0)) for f,a,d in SELECT])
    lower_mirror(rot)
    bezel(p)
    setting_plate(p)
    arm=new(rot,'Detent')
    move(arm,'location',[(f,(0,-d*.00135,0)) for f,a,d in SELECT])
    handle(arm)

def adhesive():
    """Affect the actual black paint. The protected area tends to be darker
    and shinier, with dusty adhesive left only along part of the lifted edge.
    """
    ma=mats['case'].copy()
    ma.name=PFX+'Adhesive'
    mats['used face']=ma
    t=ma.node_tree
    ps=t.nodes.get('Principled BSDF')
    def op(what,*sockets,y=0):
        n=t.nodes.new('ShaderNodeMath')
        n.operation=what
        n.location=(-1350+116*len(nodes),820+y)
        for i,val in enumerate(sockets):
            if isinstance(val,(int,float)): n.inputs[i].default_value=val
            else: t.links.new(val,n.inputs[i])
        nodes.append(n)
        return n.outputs[0]
    nodes=[]
    tc=t.nodes.new('ShaderNodeTexCoord');tc.location=(-2250,890)
    v=tc.outputs['Object']
    mapping=t.nodes.new('ShaderNodeMapping');mapping.location=(-1960,980)
    mapping.inputs['Location'].default_value=(-.019,0,.201)
    mapping.inputs['Rotation'].default_value=(0,.047,0)
    t.links.new(v,mapping.inputs[0])
    sep=t.nodes.new('ShaderNodeSeparateXYZ');sep.location=(-1630,982)
    t.links.new(mapping.outputs[0],sep.inputs[0])
    r=op('MAXIMUM',op('ABSOLUTE',sep.outputs[0],y=130),op('ABSOLUTE',sep.outputs[2],y=-70))
    noise=t.nodes.new('ShaderNodeTexNoise'); noise.location=(-1930,690)
    noise.inputs['Scale'].default_value=319
    noise.inputs['Detail'].default_value=3.7
    t.links.new(v,noise.inputs[0])
    film=t.nodes.new('ShaderNodeTexNoise');film.location=(-1920,362)
    film.inputs['Scale'].default_value=41
    film.inputs['Detail'].default_value=4
    t.links.new(v,film.inputs[0])
    delta=op('MULTIPLY_ADD',noise.outputs[0],.00161,r)
    core=op('LESS_THAN',delta,.0274,y=-180)
    edge=op('MULTIPLY',op('LESS_THAN',delta,.0278),op('GREATER_THAN',delta,.0264,y=240))
    lumps=op('GREATER_THAN',op('ADD',noise.outputs[0],film.outputs[0],y=176),1.22,y=270)
    partial=op('GREATER_THAN',film.outputs[0],.503,y=20)
    film_fragments=op('MAXIMUM',op('MULTIPLY',core,lumps,y=-150),op('MULTIPLY',edge,partial,y=160))
    col=ps.inputs['Base Color']; rough=ps.inputs['Roughness']
    base_c=col.links[0].from_socket; base_r=rough.links[0].from_socket
    mix=t.nodes.new('ShaderNodeMixRGB');mix.location=(-165,670)
    t.links.new(film_fragments,mix.inputs[0]); t.links.new(base_c,mix.inputs[1])
    mix.inputs[2].default_value=shared._linear('#554D40')
    t.links.new(mix.outputs[0],col)
    altered=op('MULTIPLY_ADD',core,.105,base_r,y=-262)
    t.links.new(altered,rough)

def case_history():
    """Three contact masks on the port cover, in its XZ coordinates.
    R shows alloy, G bruised paint, B oil. The masks follow the cuts of the
    sheet and the actual holes in it. Bake once into a packed linear image.
    Keeping marks on the paint avoids the separate glints of floating flakes.
    """
    import numpy as np
    rand=random.Random(23761)
    noise=np.random.default_rng(37476)
    pmm=5
    W,H=1792,3072
    x0,z0=-216.,-307.2
    px=np.zeros((H,W,4),dtype=np.float32)
    px[:,:,3]=1
    def patch(x,z,w,h):
        i=max(0,int((x-w-x0)*pmm))
        j=max(0,int((z-h-z0)*pmm))
        a=px[j:int((z+h-z0)*pmm)+2,i:int((x+w-x0)*pmm)+2]
        y,u=np.ogrid[:a.shape[0],:a.shape[1]]
        return a,(u+i+.5)/pmm+x0-x,(y+j+.5)/pmm+z0-z
    def lay(a,ch,value):
        np.maximum(a[:,:,ch],np.minimum(1,value),out=a[:,:,ch])
    def trace(x,z,l,phi,width,strength,ch=1,bend=0):
        # Broken, slightly curved scratches with tapered ends.
        dx,dz=cos(phi),sin(phi)
        spread=width+abs(bend)+1
        a,u,v=patch(x,z,abs(dx)*l*.5+spread,abs(dz)*l*.5+spread)
        t=(u*dx+v*dz)/(l*.5)
        d=-dz*u+dx*v+bend*t*t+.053*np.sin(7*t+z)
        reach=np.maximum(0,1-t*t)
        jagged=noise.uniform(-.12,.09,d.shape)
        score=np.clip((width*reach**.47+jagged-np.abs(d))*pmm,0,1)
        lay(a,ch,score*strength*np.minimum(1,reach*7))
    def rub(x,z,rx,rz,phi,intensity):
        c,s=cos(phi),sin(phi)
        a,u,v=patch(x,z,rx*2+rz,rz*2+rx)
        d=((u*c+v*s)/rx)**2+((v*c-u*s)/rz)**2
        lay(a,2,intensity*np.exp(-d))
    # Abrasion concentrated near the feet of the handles, the two camera
    # magazines, and where the leading edge was rested on a workbench.
    for i,(pt,end) in enumerate(zip(OUTLINE,OUTLINE[1:]+OUTLINE[:1])):
        x,z=pt
        phi=m.atan2(end[1]-z,end[0]-x)
        c,s=cos(phi),sin(phi)
        length=m.dist(pt,end)
        a,u,v=patch((x+end[0])*.5,(z+end[1])*.5,
                      abs(c)*length*.5+6,abs(s)*length*.5+6)
        t=u*c+v*s+length*.5
        d=v*c-u*s
        center=rand.uniform(.13,.78)*length
        # A few broad strikes, with streaks along the crown of the rolled edge.
        paper=noise.normal(.0,.22,t.shape)
        ridge=.5+.31*np.sin(t*.17+x)+.24*np.sin(t*1.2+z)+.12*np.sin(t*3.2)+paper
        patchy=.36+.68*np.exp(-((t-center)/24)**2)+.33*np.cos(.043*t+z)
        at_end=1.4*np.exp(-((t-length)/5.6)**2)+.85*np.exp(-(t/6.8)**2)
        w=.1+patchy*ridge+.54*at_end
        within=(t>=0)&(t<=length)&(d>-.12)
        lay(a,1,np.clip(1.05+w*.86-d,0,1)*within*.43)
        lay(a,0,np.clip((w-.43)*1.65,0,1)*np.clip((w+.27-d)*3.,0,1)*within)
        if length<65: continue
        for j in range(rand.randint(2,5)):
            q=rand.uniform(12,length-9)
            off=rand.uniform(1.05,4.6)
            trace(x+c*q-s*off,z+s*q+c*off,rand.uniform(3,19),phi+rand.uniform(-.12,.12),
                  rand.uniform(.14,.31),rand.uniform(.16,.81),int(j%3!=0),.16)
    # The irregular arcs are where the driver walked around the washer.
    for k,(x,z) in enumerate(COVER_HOLES):
        a,u,v=patch(x,z,9,9)
        phi=np.arctan2(v,u)
        r=np.hypot(u,v)
        t=rand.uniform(-pi,pi)
        dis=r+noise.normal(.0,.16,r.shape)
        msk=np.exp(-((dis-4.5)/.83)**2)
        lay(a,1,msk*(.41+.31*np.cos(t+phi)))
        lay(a,0,msk*np.clip((np.sin(phi*3+t)+np.cos(phi*7)-1.03)*.94,0,1))
        if (x,z) in ((109,81),(91,243),(91,284),(-192,77)):
            for i in range(4):
                phi=t+rand.uniform(-.16,.16)
                trace(x-6*cos(phi),z-6*sin(phi),rand.uniform(5,18),phi,
                      rand.uniform(.16,.39),rand.uniform(.24,.7),i%2,.11)
    # Fine scuffs have a cause and direction. Most only change the paint.
    for x,z,angle,span,count,spread in [
         (-31,194,-.49,31,6,12),(-69,121,.91,23,5,8),
         (64,246,.18,26,4,12),(65,151,-1.3,31,4,5),
         (-114,-59,.65,42,6,6),(-45,-126,-.72,34,6,13),
         (4,-103,.39,23,6,7),(38,-160,.21,19,5,8),(-28,255,-.3,28,4,10)]:
        for j in range(count):
            a0=rand.gauss(angle,.11)
            trace(rand.gauss(x,spread),rand.gauss(z,spread),
                  rand.uniform(.32,1.47)*span,a0,rand.uniform(.11,.28),
                  rand.uniform(.20,.71),1,rand.uniform(-.58,.6))
    # Short concentric scrapes in the finish under the overhanging knob.
    for x,z,rad0,amin,amax,qty in [(0,0,85,119,264,18),(0,0,115,-36,89,12),
                    (-145,198,41,-46,34,8),(-179,-7,44,-30,46,7),
                    (66,-161,23,-183,-53,6)]:
        for j in range(qty):
            t=rad(rand.uniform(amin,amax))
            r=rad0+rand.uniform(.0,6.8)
            length=rand.uniform(4.5,min(24,r*.41))
            trace(x+r*cos(t),z+r*sin(t),length,t+pi*.5,rand.uniform(.13,.32),
                  rand.uniform(.12,.54),1 if j%6 else 0,length*length/(8*r))
    for row in [(-106,48,16,29,-.68,.73),(-93,-22,9,22,.28,.48),
                (-66,-82,17,33,.82,.54),(-38,125,15,27,-.55,.57),
                (73,119,24,15,.21,.41),(68,-97,25,16,.81,.72),
                (20,-133,23,12,.25,.59),(55,-152,16,23,-.3,.62),
                (-73,239,25,16,-.55,.4)]:
        rub(*row)
    image=bpy.data.images.new(PFX+'Contact on cover',width=W,height=H,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(px.ravel())
    image.update()
    image.pack()
    t=mats['used face'].node_tree
    ps=t.nodes.get('Principled BSDF')
    def node(kind,x,y):
        n=t.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def feed(v,sock):
        if isinstance(v,(float,int,tuple)): sock.default_value=v
        else: t.links.new(v,sock)
    def mix(mask,a,b,x,y):
        q=node('MixRGB',x,y)
        for k,val in enumerate((mask,a,b)): feed(val,q.inputs[k])
        return q.outputs[0]
    def madd(a,b,c,x,y):
        q=node('Math',x,y)
        q.operation='MULTIPLY_ADD'
        for k,val in enumerate((a,b,c)): feed(val,q.inputs[k])
        return q.outputs[0]
    coords=node('TexCoord',-2100,1930)
    v=coords.outputs['Object']
    split=node('SeparateXYZ',-1900,1980)
    feed(v,split.inputs[0])
    weave=node('CombineXYZ',-1470,1980)
    for k,shift,dim in ((0,x0,W),(1,z0,H)):
        feed(madd(split.outputs[k*2],1000*pmm/dim,-shift*pmm/dim,-1690,1930+140*k),weave.inputs[k])
    tex=node('TexImage',-1240,2110)
    tex.image=image
    feed(weave.outputs[0],tex.inputs[0])
    channels=node('SeparateColor',-917,2130)
    feed(tex.outputs[0],channels.inputs[0])
    bare,bruised,oil=channels.outputs[:3]
    local=node('TexNoise',-1720,1475)
    local.inputs['Scale'].default_value=29.
    local.inputs['Detail'].default_value=5.4
    local.inputs['Roughness'].default_value=.61
    feed(v,local.inputs[0])
    variation=madd(local.outputs[0],.42,-.21,-1240,1563)
    color=ps.inputs['Base Color']
    factory=color.links[0].from_socket
    handling=madd(oil,.46,0,-595,1560)
    tinted=mix(handling,factory,shared._linear('#37352F'),-418,1680)
    primer=mix(bruised,tinted,shared._linear('#58514B'),-180,1740)
    feed(mix(bare,primer,shared._linear('#ABA99B'),38,1740),color)
    rough=ps.inputs['Roughness']
    rs=madd(variation,1.,rough.links[0].from_socket,-943,1550)
    worn=madd(oil,-.208,rs,-641,1390)
    feed(madd(bruised,.112,worn,-390,1362),rough)
    feed(madd(bare,.59,.165,-381,2011),ps.inputs['Metallic'])
    nick=node('Bump',15,1408)
    nick.inputs['Strength'].default_value=.67
    nick.inputs['Distance'].default_value=.000091
    nick.invert=True
    feed(bare,nick.inputs['Height'])
    feed(ps.inputs['Normal'].links[0].from_socket,nick.inputs['Normal'])
    feed(nick.outputs[0],ps.inputs['Normal'])


def chafe(p):
    """Bare metal where case corners were dragged on the bench."""
    # Local x is along the rim, +z lies inside the plate.
    contacts=[((99.91,-92,270),rad(-90),31),((-61,-92,-290.91),0,46)]
    for q,a,length in contacts:
        seat=new(p,'Edge abrasion',q,rot=(0,a,0))
        # The heaviest wear at the strike; a couple of flakes above it.
        for i in range(21):
            x=rng.gauss(0,length*.28)
            z=.34+rng.expovariate(1.71)
            r=rng.uniform(.35,2.23)
            w=rng.uniform(.08,.6)
            mat=rng.choice(['nickel','scar','dural','scar'])
            shape=[(x-r,z),(x-.34*r,z-w*.15),(x+.57*r,z+.11*w),
                   (x+r,z+.26*w),(x+.32*r,z+w),(x-.46*r,z+.71*w)]
            poly(seat,'Worn edge',shape,-.031,.47,mat,0)
        scratches(seat,(0,-.02,4.8),count=6,span=6.5,mat='scar',axis=.36)
    # Two tool tracks where the flat driver skipped out.
    scratches(p,(83,-92.05,-150),count=4,span=5.6,axis=-.22)
    scratches(p,(92,-92.04,237),count=3,span=8.1,axis=-1.81,mat='oxide')
    # Rub running off bottom hinge toward old label
    scratches(p,(54,-92.04,-193),count=5,span=6.4,axis=-1.46)

def hand_finish():
    ma=mats['ebon'].copy()
    ma.name=PFX+'Phenolic'
    mats['grip']=ma
    t=ma.node_tree
    a=t.nodes.new('ShaderNodeAttribute');a.attribute_name='CAMERA_polish';a.location=(-860,500)
    ps=t.nodes.get('Principled BSDF')
    src=ps.inputs['Roughness']
    # Fine drag in the direction of the fingers. Edge follows the wear
    # attribute, the machine grain and the slope of the palm swell.
    co=t.nodes.new('ShaderNodeTexCoord'); co.location=(-1944,848)
    stretch=t.nodes.new('ShaderNodeVectorMath'); stretch.location=(-1722,823)
    stretch.operation='MULTIPLY'; stretch.inputs[1].default_value=(.31,.32,1.)
    t.links.new(co.outputs['Object'],stretch.inputs[0])
    grain=t.nodes.new('ShaderNodeTexNoise'); grain.location=(-1478,886)
    t.links.new(stretch.outputs[0],grain.inputs['Vector'])
    grain.inputs['Scale'].default_value=266
    grain.inputs['Detail'].default_value=3.7
    v=t.nodes.new('ShaderNodeMapRange'); v.location=(-1200,840)
    t.links.new(grain.outputs[0],v.inputs[0])
    for i,f in enumerate([.26,.73,.38,1.46]): v.inputs[i+1].default_value=f
    patch=t.nodes.new('ShaderNodeMath'); patch.operation='MULTIPLY'
    patch.location=(-577,776); patch.use_clamp=True
    t.links.new(a.outputs['Fac'],patch.inputs[0]); t.links.new(v.outputs[0],patch.inputs[1])
    n=t.nodes.new('ShaderNodeMath');n.operation='MULTIPLY_ADD';n.location=(-205,517)
    t.links.new(patch.outputs[0],n.inputs[0])
    n.inputs[1].default_value=-.197
    t.links.new(src.links[0].from_socket,n.inputs[2])
    t.links.new(n.outputs[0],src)
    n=t.nodes.new('ShaderNodeMixRGB');n.location=(-390,301)
    col=ps.inputs['Base Color']
    t.links.new(patch.outputs[0],n.inputs[0]); t.links.new(col.links[0].from_socket,n.inputs[1])
    n.inputs[2].default_value=shared._linear('#483C34')
    t.links.new(n.outputs[0],col)

def grips(p):
    """Phenolic grips. Three burnished areas spread into a satin unhandled skin."""
    for s in (-1,1):
        a=new(p,'Steering grip',(-196,s*179,-174))
        for t in (-1,1):
            # Forged elbow and a rectangular mounting shoe.
            at=V((37,-s*92,t*78))
            box(a,'Foot plate',at,(42,12,48),'oxide',2.4,nseg=3)
            for h in (-1,1):
                slotted(a,at+V((12*h,s*6,16*t)),Y*s,3.75,'nickel')
            pin(a,'Shank',(37,-s*94,t*78),Y*s,12.7,95,'side',1.5,36)
            ring(a,'Yoke bush',(37,-s*84,t*78),Y*s,16.5,11.67,9,'dural',.87,36)
            ring(a,'Yoke key',(37,-s*76,t*78),Y*s,15.3,11.8,5,'ebon',.71,36)
            pin(a,'Hinge pin',(37,-s*47,t*78),Y*s,14.5,59,'side',1.2,42)
            box(a,'Web',(37,-s*32,t*78),(27,22,22),'side',3)
            pin(a,'Inset',(37,s*11,t*78),Y*s,11,1.96,'oxide',.54,36)
            slotted(a,(37,s*12.7,t*78),Y*s,6,'nickel')
            box(a,'Tongue',(18,0,t*78),(42,23,22),'side',3)
            pin(a,'End cap',(0,0,t*69),Z*t,17.9,22,'nickel',2,48)
            ring(a,'Retainer',(0,0,t*70),Z*t,18,16.8,2.8,'oxide',.42,48)
            ring(a,'Seam',(0,0,t*87),Z*t,17.98,16.8,1.1,'oxide',.21,48)
            if s==-1 and t==1:
                pin(a,'Safety shroud',(0,0,90),Z,12,4,'oxide',.67,40)
                ring(a,'Trigger rim',(0,0,93),Z,10.7,8,5,'nickel',1,40)
                pin(a,'Thumb key',(0,0,92),Z,7.8,8,'ebon',1.78,44)
            else: slotted(a,(0,0,t*90.85),Z*t,6.55,'oxide')
            slotted(a,(0,s*17.9,t*79),Y*s,3.9,'dural')
        # Small taper and palm swell. An attribute follows the machined surface
        # so that a hand-polished patch never slips as the whole mount swings.
        profile=[(15.11,-70),(16.8,-68.8),(17.12,-64),(15.45,-59)]
        profile.extend((15.1+1.43*cos(z*.047)-.48*cos(z*.19),z) for z in range(-56,57,3))
        profile.extend([(15.45,59),(16.97,64),(17.31,68),(15.1,70)])
        handle=barrel(a,'Bakelite',(0,0,0),Z,profile,'grip',56)
        attr=handle.data.attributes.new('CAMERA_polish',type='FLOAT',domain='POINT')
        wear=[(-2.18,34,23),(-1.85,-16,13)] if s<0 else [(-2.59,7,27)]
        for vertex in handle.data.vertices:
            x,y,z=vertex.co*1000
            value=0
            for phi,c,h in wear:
                shear=x*(.47 if c>0 else -.59)+1.86*sin(.26*x)
                dist=(1-cos(m.atan2(y,x)-phi+.19*sin(z*.13)))*1.44+((z-c+shear)/h)**2
                value+=m.exp(-dist)
            attr.data[vertex.index].value=min(.94,value*rng.uniform(.83,1.11))
        for t in (-1,1):
            ring(a,'Guard',(0,0,t*62),t*Z,17.28,15,3.8,'ebon',.62,48)
            ring(a,'Grip washer',(0,0,t*67.7),t*Z,17.62,15,1.36,'dural',.29,48)


def film_count(p,place,before,after,height,mat,angle):
    """Two staged readings. The blank interior of the magazine masks the
    unused side. Only change state in the unexposed part of the edit."""
    station=new(p,'Register',V(place)+Y*1.75,rot=(0,-rad(angle),0))
    drum=new(station,'Count')
    if len(before)==1:
        pin(drum,'Register face',(0,1.565,0),-Y,7.61,3.13,'case',.15,40)
    else:
        box(drum,'Register face',(0,0,0),(15,3.35,7.5),'stop',.25)
    engrave(drum,before,(0,-1.75,0),height,mat)
    other=new(drum,'After the cut',(0,1.75,0),rot=(pi,0,0))
    engrave(other,after,(0,0,0),height,mat)
    move(drum,'rotation_euler',[(0,(0,0,0)),(base.CUT-.7,(0,0,0)),
                                (base.CUT-.3,(pi,0,0)),(840,(pi,0,0))])

def loading_strip(a):
    """The emulsion speed pencilled on a scrap of paper tape across
    the supply drum. Two broken corners and a short lifted edge."""
    rand=random.Random(SPOOL_SEED)
    strip=new(a,'Stock speed',(-79.21,-57.29,-76.4),rot=(0,-rad(86),0))
    pts=[]
    faces=[]
    for i in range(27):
        t=i/26
        x=-11.52+23.7*t
        for j in range(8):
            v=j/7
            z=(v-.5)*9.08
            torn=rand.uniform(-.61,.82) if i in (0,26) else 0.
            hilite=max(0.,(v-.61)*2.6)*max(0.,1-abs(x+7.3)*.43)
            crease=.31*m.exp(-((x+8.9-.37*z)/.62)**2)
            pts.append((x+torn-.79*v*t**4,rand.uniform(-.032,.032)-.61*hilite-crease,
                        z+.12*sin(.38*x)+rand.uniform(-.11,.11)))
            if i*j:
                k=len(pts)-1
                faces.append((k-9,k-1,k,k-8))
    paper=geo(strip,'Stock tape',pts,faces,'paper tape',smooth=True)
    paper.modifiers.new(PFX+'paper edge','SOLIDIFY').thickness=.00029
    # Three loose pencil strokes rather than stamped lettering.
    eight=[(.18,2.86),(-1.07,2.41),(-1.43,1.52),(-1.22,.46),(.95,-.98),
           (1.07,-1.89),(.27,-2.56),(-1.1,-2.47),(-1.73,-1.77),(-1.38,-.74),
           (.87,.82),(1.46,1.76),(1.22,2.64),(.48,2.93),(-.58,2.72)]
    zero=[(.63,2.72),(-.58,2.34),(-1.3,.86),(-1.58,-1.22),(-1.17,-2.36),
          (-.46,-2.63),(.71,-2.09),(1.34,-.63),(1.49,1.63),(.82,2.72),(.17,2.46)]
    for j,q in enumerate([eight,zero,zero]):
        path=[(x+(j-1)*4.35+.13*z+rand.uniform(-.1,.1),-.075,.96*z-.21*j+rand.uniform(-.13,.13)) for x,z in q]
        cable(strip,'Graphite',path,.244,'ink',True,2)

def magazine(a):
    loading_strip(a)
    # Motor camera: twin 250-exposure drums and the intermediate film tunnel
    box(a,'Tunnel',(-58,-2,0),(49,95,151),'case',8,nseg=4)
    box(a,'Gate cover',(-81,-5,0),(8,81,158),'side',3)
    for k in (-1,1):
        z=75*k
        pin(a,'Cassette',(-63,50,z),-Y,31,104,'ebon',1.67,56)
        ring(a,'Seam',(-63,-49,z),-Y,31.67,28.55,5.32,'oxide',.72,56)
        pin(a,'Dust cap',(-63,-54,z),-Y,30.5,3.16,'case',.62,56)
        ring(a,'Step',(-63,-57,z),-Y,27.1,25.8,.68,'oxide',.23,56)
        ring(a,'Plug',(-63,-57,z),-Y,10,7,1.3,'dural',.48,48)
        pin(a,'Axle cap',(-63,-57.1,z),-Y,7.3,1.1,'ebon',.37,40)
        for i in range(3):
            xoff,zoff=polar(22,21+i*120)
            slotted(a,(-63+xoff,-57.13,z+zoff),-Y,1.63,'dural')
        if k==1:
            slotted(a,(-63,-58,z),-Y,4.84,'dural')
        else:
            knurl(a,'Drive coupling',(-63,-57,z),-Y,9.4,7.2,'oxide',36)
            pin(a,'Axle plug',(-63,-64,z),-Y,7.6,1.26,'ebon')
            slotted(a,(-63,-65,z),-Y,3.9,'nickel')
    # Slender folded catches.
    for z in [-29,31]:
        box(a,'Cassette ear',(-84.5,-7,z),(6,28,17),'oxide',1.3)
        box(a,'Latch spring',(-88,-1,z),(2,21,11),'dural',.72)
        pin(a,'Bar hinge',(-88,7,z-6),Z,1.8,13,'nickel',.22,16)
    box(a,'Counter cover',(-65,-49,0),(26,3,49),'ebon',1.3)
    for z in (-19,19): slotted(a,(-65,-50.5,z),-Y,2,'dural')
    frame(new(a,'Counter light',(-65,0,0)),'Window trim',12,22,1.7,1.48,-52.3,2.21,'oxide',.31)
    box(a,'Running count',(-65,-50.91,0),(10,.54,20),'stop',.23)
    film_count(a,(-65,-51.21,0),'001','110',4.42,'nickel',90)
    box(a,'Plastic lens',(-65,-51.71,0),(10,.36,21),'window',.23)

def prism(a):
    # Faceted pentaprism roof rises above the stepped casting.
    v=[]; f=[]
    levels=[(0,-46,35,25),(.5,-60,30,21),(2,-69,23,13),(3,-73,18,6)]
    for x,y,u,w in levels:
        v.extend([(x-u,y,-w),(x+u,y,-w),(x+u,y,w),(x-u,y,w)])
    for j in range(3):
        f.extend((4*j+i,4*j+(i+1)%4,4*j+(i+1)%4+4,4*j+i+4) for i in range(4))
    f.extend([(3,2,1,0),(12,13,14,15)])
    geo(a,'Prism cover',v,f,'side',b=1.65,nseg=3)
    box(a,'Eyecup seat',(-33,-48,0),(11,25,33),'case',3)
    box(a,'Eyecup',(-38,-49,0),(6,23,31),'rubber',2.5)
    box(a,'Ocular',(-41,-49,0),(1,14,23),'glass',.43)
    # Flash shoe rails inset on the flat crown.
    box(a,'Shoe',(2,-73,0),(22,1.4,12),'oxide',.42)
    for s in (-1,1):
        box(a,'Shoe return',(2,-74,s*5.1),(20,2.21,1.8),'dural',.47)
        slotted(a,(1,-73.75,s*2.77),-Y,1.07,'nickel')

def speed_dial(a,i):
    q=new(a,'Shutter wheel',(-4,-50,-49))
    pin(q,'Shoulder',(0,0,0),-Y,16,3.8,'case',.51,48)
    pin(q,'Scale',(0,-3.4,0),-Y,14.68,1.74,'nickel',.27,48)
    knurl(q,'Speed ring',(0,-4.76,0),-Y,14,9,'oxide' if i else 'dural',54,.58,.41)
    pin(q,'Crown',(0,-13.63,0),-Y,13.3,1,'case',.27,48)
    ring(q,'Dial',(0,-14.57,0),-Y,8.3,7.69,.45,'nickel',.13,40)
    slotted(q,(0,-14.66,0),-Y,4.28,'dural')
    # Allocate a little more of the dial to the tightly spaced fast speeds.
    # The other camera has its simple index marks and winding lever.
    for k,speed in enumerate(SPEEDS):
        deg=16.+(30*k if i else (0,33,70,107,148,180,202,222,243,264,291,324)[k])
        t=rad(deg)
        x,z=10.72*cos(t),10.72*sin(t)
        if not k or not i:
            h=2.85 if not k else (1.92 if k==4 else 2.15)
            engrave(q,speed,(x,-14.65,z),h,'lacquer' if k==0 else 'nickel',deg-90,weight=.064)
        else:
            box(q,'Graduation',(x,-14.6,z),(2.8 if k%3==0 else 1.65,.24,.51),'nickel',.09,(0,-t,0))
    poly(q,'Index',[(15.77,4.52),(19,3.93),(18.38,6.04)],-2.05,1.54,'red',.11)

def wind_on(r):
    # Folded lever, parked clear of the finder.
    knurl(r,'Wind collar',(0,-4.5,0),-Y,12.42,5.2,'oxide',45,.49)
    pin(r,'Pivot',(0,-9.37,0),-Y,11.17,3.2,'ebon',.44,44)
    outline=[(-6,7),(-16,1),(-22,-6),(-34,-13),(-33,-19),(-17,-14),
             (-10,-9),(1,-9),(6,-6),(9,-1),(8,4),(5,8),(0,9)]
    poly(r,'Advance lever',outline,-15,3.11,'dural',.71)
    poly(r,'Thumb pad',[(-18,-3.2),(-22,-4.23),(-34,-10.7),(-37,-14.06),
                      (-35,-20.14),(-31,-20.72),(-17.3,-14.55)],-16.01,6.04,'ebon',1.03)
    for k in range(6):
        box(r,'Thumb rib',(-31.2+2*k,-16.04,-15.4+k*.91),(.81,.78,5.66),
            'oxide',.28,(0,-.35,0),1)
    pin(r,'Button rim',(0,-14.67,0),-Y,7.54,1.51,'nickel',.43,36)
    pin(r,'Button',(0,-15.91,0),-Y,6.36,2.16,'side',.64,40)
    slotted(r,(0,-17.91,0),-Y,3.44,'dural')

def reflex(p):
    # Film planes lie beneath the two upper faces of the angular head.
    # A stepped docking flange leaves a shadow line under each top plate.
    for i,(x,z,rot) in enumerate([(-136,195,rad(39)),(-186,0,0)]):
        a=new(p,'Reflex 35',(x,-46,z),rot=(0,rot,0))
        pin(a,'Relay',(3,32,0),X,35,57,'case',1,48)
        # Recessed field glass just inside the casing catches the chosen ray.
        ring(a,'Relay bezel',(59.5,32,0),X,34,26.2,6.4,'stop',.87,56)
        pin(a,'Relay glass',(59.4,32,0),X,26.65,2.7,'glass',1.21,56)
        ring(a,'Lens collar',(12,32,0),X,37,32,10,'oxide',.72,56)
        knurl(a,'Ring',(20,32,0),X,34,13,'ebon',68,.67)
        box(a,'Dock',(4,1,0),(60,84,145),'case',4)
        box(a,'Bearing plate',(6,-32,0),(56,31,148),'oxide',3.7)
        poly(a,'Top casting',rectangle(58,143,6),-51,7,'dural' if not i else 'oxide',.93)
        poly(a,'Inlay',rectangle(51,135,4),-51.64,1.85,'ebon',.45)
        for sx in (-1,1):
            for sz in (-1,1):
                slotted(a,(22*sx,-51.89,63.7*sz),-Y,1.41,'dural')
        box(a,'Body',(-12,7,0),(36,99,141),'leather',4)
        box(a,'Sill',(-8,55,0),(53,12,142),'case',3)
        prism(a)
        speed_dial(a,i)
        r=new(a,'Rewind',(-5,-51,48))
        pin(r,'Seat',(0,0,0),-Y,15,3,'case',.36,48)
        ring(r,'Ring',(0,-2.71,0),-Y,14.9,10,2.46,'nickel',.36,48)
        if i:
            wind_on(r)
        else:
            knurl(r,'Rim',(0,-4.39,0),-Y,12.71,8.1,'dural',48,.55)
            pin(r,'Top',(0,-12.4,0),-Y,12,1.15,'oxide',.41,48)
            pin(r,'Coin recess',(0,-13.36,0),-Y,9,.65,'case',.2,36)
            flip=new(r,'Rewind tab',(0,-14,0),rot=(0,1.24,0))
            box(flip,'Lever',(0,0,0),(20.53,2,6),'dural',.95)
            pin(flip,'Hub',(6.7,0,0),-Y,3.1,2.3,'nickel',.58)
            slotted(flip,(-7,-.91,0),-Y,1.86,'oxide')
        pin(a,'Release',(15,-50,38),-Y,5.4,6.33,'nickel',.69,32)
        pin(a,'Release button',(15,-56,38),-Y,3.62,3.3,'ebon',.74,32)
        if i==0:
            magazine(a)
        else:
            box(a,'Door',(-32,6,0),(10,100,141),'case',3.6)
            box(a,'Skin',(-37.21,8,0),(2.4,80,116),'leather',1.15)
            for s in (-1,1):
                box(a,'Roll',(-30,6,s*56),(16,91,22),'oxide',4.5)
            pin(a,'Drive',(-9,58,-32),Y,24,39,'ebon',2.3,40)

def rectangle(w,h,r,n=7,cx=0,cz=0):
    path=[]
    for i,(sx,sz) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]):
        path.extend((cx+sx*(w/2-r)+u,cz+sz*(h/2-r)+v) for u,v in arc(r,i*90,i*90+90,n))
    return path

def frame(q,name,w,h,r,rail,y,d,mat,b=.34):
    return poly(q,name,rectangle(w,h,r),y,d,mat,b,[rectangle(w-2*rail,h-2*rail,max(r-rail,.8))])

def stock_note(q):
    """The film loader wrote the speed on tape, as on the 250-shot drum.
    Pencil strokes of variable width, a folded end held by one corner."""
    a=new(q,'B and W stock',(-2.73,-14.42,21.91),rot=(0,-.068,0))
    rand=random.Random(931)
    v=[]; f=[]
    for i in range(27):
        x=-15.46+31.73*i/26
        for j in range(9):
            r=j/8.
            side=j/8.-.5
            z=10.14*side
            tail=max(0.,(x-12.6)/3.7)
            tear=rand.uniform(-.47,.84) if i in (0,26) else 0.
            lifted=tail**2*(.45+1.21*r)+.68*m.exp(-((x+13.+.56*z)/.9)**2)
            y=rand.uniform(-.033,.026)-lifted
            v.append((x+tear+1.1*side*tail,y,z+.12*sin(.23*x)+rand.uniform(-.074,.074)))
            if i*j:
                k=len(v)-1
                f.append((k-10,k-1,k,k-9))
    ob=geo(a,'Torn label',v,f,'paper tape',smooth=True)
    ob.modifiers.new(PFX+'Crepe paper','SOLIDIFY').thickness=.00034
    two=[(-1.76,1.44),(-1.41,2.29),(-.64,2.78),(.45,2.95),
          (1.24,2.56),(1.51,1.78),(.93,.41),(-1.05,-1.62),(-1.85,-2.54),
          (-.38,-2.39),(1.49,-2.45),(2.26,-2.26)]
    zero=[(-.01,2.63),(-.85,2.26),(-1.58,.88),(-1.75,-.91),(-1.52,-2.),
          (-.78,-2.62),(.43,-2.57),(1.31,-1.74),(1.61,-.69),(1.68,.87),
          (1.41,2.33),(.76,2.96),(-.24,2.84),(-1.05,1.93)]
    for i,path in enumerate([two,zero,zero,zero]):
        scale=rand.uniform(.89,1.06)
        off=[-8.22,-2.63,2.26,7.2][i]
        tilt=rand.uniform(.074,.33)
        pts=[(x+off+z*tilt+rand.uniform(-.08,.11),-.13,scale*z+(i-2.1)*.14+rand.uniform(-.16,.15))
             for x,z in path]
        line=cable(a,'Pencil',pts,.318,'ink',True,2)
        for k,pt in enumerate(line.data.splines[0].bezier_points):
            pt.radius=rand.uniform(.69,1.04) if 0<k<len(pts)-1 else .55
    # Small dirty nick at the lifted end.
    poly(a,'Adhesive at fold',[(-15.3,-3.7),(-15.1,-5.44),(-12.8,-5.3),(-13.6,-4.8)],
                    .11,.25,'tarnish',0)

def speed_cover(p):
    """Small shutter adjustment cover sealed by the instrument shop.
    The lead crimp hangs from a loop joining the drilled heads, with
    a restrained response to the last trim and the selector seating."""
    a=new(p,'Shutter setting',(18.1,-91.84,208.),rot=(0,.013,0))
    poly(a,'Packing',rectangle(54.1,26.8,2.68,4),-1.32,1.61,'stop',.35)
    poly(a,'Cover edge',rectangle(53.6,26.3,2.61,4),-2.53,1.94,'tarnish',.42)
    poly(a,'Adjustment plate',rectangle(52.87,25.7,2.31,4),-2.69,.54,'side',.12)
    for i,x in enumerate((-21.87,21.87)):
        # Upper peened rivets, two slotted securing screws below.
        pin(a,'Peened rivet',(x,-2.64,9.05),-Y,1.85,1.56,'dural',.61,16)
        pin(a,'Drilled boss',(x,-2.53,-8.28),-Y,2.72,2.99,'gunmetal',.37,24)
        slotted(a,(x,-5.3,-8.28),-Y,2.39,'dural' if i else 'tarnish')
    # Black on black, the engraved shutter setting catches very little light.
    engrave(a,'1/60',(-.73,-2.75,1.15),6.63,'tape',-1,.062)
    for i,j in ((-15.38,-2.65),(5.4,14.9)):
        box(a,'Scored rule',((i+j)/2,-2.71,-5.33),(j-i,.21,.47),'oxide',.06)
    wire=new(a,'Lock wire',(0,-4.23,-8.28))
    cable(wire,'Seal bow',[(-22,0,0),(-17.8,-.49,-3.1),(-9.36,-1.5,-16.9),
             (-.92,-3.8,-26.3),(4.27,-3.8,-27.06),(15.4,-1.6,-12.1),(21.87,0,0)],
              .419,'tarnish',True,9)
    cable(wire,'Seal return',[(-21.87,-.06,0),(-24.1,-1.28,-1.5),
                   (-14.8,-1.68,-7.5),(-13.65,-1.74,-12.9),(-10.1,-1.5,-15.3)],.32,'dural',True,6)
    cable(wire,'Seal tail',[(1.1,-3.74,-25.12),(2.77,-4.1,-31.8),(5.3,-5.67,-33.9),
                     (7.87,-5.94,-33.24)],.382,'nickel',True,5)
    crimp=new(wire,'Lead seal',(2.11,-2.65,-27.2),rot=(.071,.42,.08))
    pin(crimp,'Seal',(0,.3,0),-Y,4.78,3.62,'oxide',.72,18)
    ring(crimp,'Die',(0,-3.22,0),-Y,3.61,3.01,.48,'dural',.12,18)
    for k in range(3):
        box(crimp,'Die mark',((k-1)*1.31,-3.43,.04),(.71,.59,2.42-.33*k),'gunmetal',.14)
    move(wire,'rotation_euler',[(f,(rad(a),0,0)) for f,a in
          ((1,0),(502,0),(520,-6.3),(535,2.2),(544,-4.6),(552,5.35),(561,-2.3),
           (575,1.1),(587,-1.4),(592,3.64),(598,-6.6),(604,3.14),(610,-1.26),(618,.6),(635,0),(840,0))])
    # Remains of two brushed-on checks across plate and casing seams.
    for x,z,ma in [(6,13,'waxed red'),(-15,12.77,'scar')]:
        poly(a,'Seal paint',[(x-.65,z-2.89),(x-.29,z-3.2),(x+.77,z-2.15),
            (x+.42,z-.25),(x+.68,z+.04),(x-.94,z-.05)],-2.87,.42,ma,0)
        box(a,'Edge paint',(x,-1.58,z+.03),(1.18,2.69,.44),ma,.16,(0,0,.049))
        poly(a,'Seal paint',[(x-.77,z),(x+.86,z-.1),(x+.44,z+2.87),
                (x-.13,z+3.18),(x-.47,z+2.51)],-.43,.76,ma,0)

def remote_flex(ob):
    """The release line flexes between its two strain reliefs. Use two
    orthogonal shape keys and a phase lag, leaving both tangents fixed."""
    ob.shape_key_add(name='Laid')
    keys=ob.data.shape_keys
    keys.name=PFX+'Remote cable travel'
    for name,offsets,cues in [
        ('Follow',
         [(0,0,0),(0,0,0),(.47,-.02,-.38),(1,-.09,-.25),(.83,.11,.22),
          (.44,.12,.68),(.15,0,.39),(0,0,0),(0,0,0)],
         [(1,0),(503,0),(515,-2.7),(528,3.4),(542,-2.61),(552,4.8),(568,-1.6),
          (580,1.25),(588,-.64),(595,1.61),(600,-2.1),(608,.98),(619,-.47),(634,0),
          (722,0),(727,-2.4),(729,1.12),(734,-.46),(742,0),(840,0)]),
        ('Roll',
         [(0,0,0),(0,0,0),(.11,-.62,.36),(-.05,-1,.36),(-.16,-.68,-.09),
          (-.1,-.35,-.21),(0,-.18,-.19),(0,0,0),(0,0,0)],
         [(1,0),(504,0),(524,1.98),(539,-1.2),(551,-2.2),(559,1.9),(574,-1.2),
          (585,.67),(591,-.91),(597,1.5),(605,-.84),(613,.43),(626,0),(840,0)])]:
        k=ob.shape_key_add(name=name)
        k.slider_min=-1
        for pt,vector in zip(k.data,offsets):
            off=V(vector)*.005
            pt.co+=off
            pt.handle_left+=off
            pt.handle_right+=off
        for f,amount in cues:
            k.value=amount/5.
            k.keyframe_insert(data_path='value',frame=f)
    base.sequence(keys)


def leather_insert(q):
    # Two puckers at the anchored edge. These are shallow creases in a single
    # bonded sheet, not cords on the leather.
    nx,nz=72,66
    verts=[]; f=[]
    for j in range(nz+1):
        z=-38+76*j/nz
        for i in range(nx+1):
            x=-38+76*i/nx
            w=0
            for x0,d,eps,amp in [(-24,-.31,17,1.38),(-28,-.18,12,.94),(18.5,.52,16,-1.09),(23,.49,14,1.14)]:
                k=38-z
                t=x-x0-d*k+.0032*k*k+.7*sin(.24*z)
                w+=amp*m.exp(-k*k/(eps*eps))*(m.exp(-t*t/2)-.55*m.exp(-(t-1.7)**2/2.3))
            # Compression shallows at the glued rim. Leave at least
            # 0.18 mm of leather between the trough and the metal.
            t=min(1.,(38-max(abs(x),abs(z)))/2.83)
            scale=(.54+.46*t) * (1.36 if w>0 else .66)
            verts.append((x,-14.2-scale*m.tanh(w),z))
            if i*j:
                n=len(verts)-1
                f.append((n-nx-2,n-nx-1,n,n-1))
    geo(q,'Embossed back',verts,f,'leather',smooth=True)
    # The magazine slides under the fingers at the clasp. Tiny bright nicks
    # on the worn edge, concentrated at the end the thumb slides toward.
    for cx,cz,r in [(-13.6,41.08,3.81),(-17.5,41.28,1.21),(-7.71,41.04,1.62),
                    (-2.7,41.14,.85),(-15.51,40.66,1.26),(8.3,41.64,2.39),
                    (9.7,40.65,.84),(-31.38,-41.14,2.34),(22.54,-41.7,1.61),
                    (-31.53,41.16,2.48),(-33.4,41.58,1.12),(24,41.08,.97),
                    (13.31,-41.1,2.48),(-12.19,-41.47,1.09)]:
        path=[(cx+r*dx,cz+dz) for dx,dz in [(-1.,.12),(-.21,.2),(.4,.12),(1.,-.19),
                                                (.34,-.1),(.04,-.19),(-.17,.014)]]
        poly(q,'Clasp scuff',path,-15.58,.22,'scar' if cx>0 else 'chip',0)
    # Small breaks in the plating nearest the pull and hinge. Cluster
    # at the ends, leaving the central span of the metal untouched.
    for i,(x,z,d,h) in enumerate([(40.71,18,5,.39),(41.,14.67,1.83,.31),
                        (40.83,20,1.36,.28),(40.57,-26.51,2.17,.65),
                        (40.78,-28.86,1.69,.67),(40.96,-29.2,.91,.4),
                        (-40.86,-32.71,3.63,.56),(-40.66,-35.48,1.18,.42)]):
        path=[(x+h*u,z+d*v) for u,v in [(-.7,-.9),(-.8,-.69),(-.4,-.13),(-1.21,.23),
                                  (-.42,.52),(.7,.78),(.35,.12),(.91,-.17),(.78,-.47)]]
        poly(q,'Plating wear',path,-15.59-i*.001,.24,('tarnish','scar','nickel')[i%3],0)

def frame_counter(q):
    # A small positive lens sits just proud of the crimped bezel. Its
    # curved shoulder reflects the plane of the window above the number.
    a=new(q,'Frame number',(0,-14,-2))
    barrel(a,'Counter rim',(0,0,0),-Y,[(11.07,-.6),(11.34,1.55),(10.82,2.21),
           (9.6,2.84),(9.4,3.02),(8.37,3.02),(7.47,2.34),(7.47,-.6)],'oxide',60,True)
    ring(a,'Sealing felt',(0,-.12,0),-Y,12.12,10.8,.67,'stop',.23,48)
    ring(a,'Edge',(0,-2.88,0),-Y,9.56,8.92,.41,'nickel',.16,56)
    pin(a,'Disc',(0,.02,0),-Y,7.8,.61,'case',.12,48)
    film_count(a,(0,-.84,0),'1','7',7.58,'lacquer',-3)
    barrel(a,'Magnifier',(0,-1.49,0),-Y,[(7.58,0),(7.6,.56),(7.28,1.09),
           (6.73,1.44),(5.88,1.68),(4.29,1.88),(2.8,2.02),(1.38,2.08),(.45,2.1)],
           'loupe',48)
    for s in (-1,1):
        pin(a,'Crimp',(s*8.51,-2.94,0),-Y,.6,.21,'stop',.04,12)
        box(a,'Counter tick',(5.61*s,-.86,.46),(.9,.36,.45),'nickel',.05)
    poly(a,'Drum index',[(-1.27,10.46),(1.31,10.46),(.15,8.32)],-3.27,1.51,'red',.06)

def latch(q):
    a=new(q,'Replacement latch',(0,-10.6,49.6),rot=(0,-.014,0))
    box(a,'Seat',(0,0,1.6),(36,5,14.6),'stop',1.65)
    box(a,'Slide',(1.8,-2.6,1.7),(35,5,12.3),'satin',.9)
    box(a,'Slot',(1.4,-5,1.7),(22,1.3,6.75),'oxide',.56)
    for s in (-1,1):
        slotted(a,(1.7+14*s,-5.1,1.8),-Y,1.97,'dural')
    b=new(a,'Thumb lock',(-2.6,-6,2))
    poly(b,'Tab',[(-9,-5),(9,-5),(10,-4),(10,5),(7,10),(-7,10),(-10,5),(-10,-4)],-2,5.8,'satin',1.12)
    box(b,'Knuckle',(0,-1.5,1.7),(19.27,3.6,9.1),'gunmetal',1.34)
    for i in range(-3,4):
        box(b,'Ridge',(i*2.04,-3.51,1.74),(1.25,1.31,6.83),'satin',.411)
    box(b,'Wrap',(0,2,8.6),(15,13,4),'bright',1.05)
    for x,z,ln in [(-10.57,6,.87),(3.37,7.45,3.4),(16.17,.98,1.6),(14.3,2.87,1.1)]:
        poly(a,'Score',[(x,z),(x+ln,z+.07),(x+ln*.18,z-.33)],-5.19,.27,'tarnish',0)
    for z in (4.15,.3):
        box(a,'Spring latch',(0,1.6,z),(42,3.7,1.6),'oxide',.36)
    for s in (-1,1):
        box(q,'Hinge plate',(s*23,-9,-50),(21,4,14),'oxide',1)
        slotted(q,(s*23,-11.1,-47),-Y,2.36,'nickel')
    pin(q,'Hinge axis',(-36,-10,-56),X,2.58,72,'bright',.6,24)
    for i in range(5):
        pin(q,'Knuckle',(-34.5+13.8*i,-10,-56),X,4.13,13.29,('nickel','ebon','stock alloy','ebon','dural')[i],.4,36)

def dark_slide(q):
    # Side key of the removable metal slide and retaining spring wire.
    box(q,'Interlock',(46,-1,0),(6.7,8,84),'oxide',.8)
    box(q,'Slide throat',(48,-2,0),(5.5,3.3,71),'stop',.6)
    box(q,'Slide key',(52,-2,0),(9.25,1.44,65),'bright',.3)
    for h in (-26.5,12.5):
        pin(q,'Roll',(56.37,-2,h),Z,2.7,14,'nickel',.52)
    pin(q,'Hinge',(56.37,-2,-25),Z,1.57,51,'bright',.22)
    cable(q,'Wire pull',[(56.37,-2,21),(56.3,-2,27),(57.7,-2,29),(60.95,-3,28.8),
                    (66.3,-4,25),(67.25,-4,17),(67.25,-4,-17),(66.3,-4,-25),
                    (60.95,-3,-28.8),(57.7,-2,-29),(56.3,-2,-27),(56.37,-2,-22)],1.42,'bright',True,7)

def advance(q):
    a=new(q,'Advance dial',(26,30,65.5))
    pin(a,'Foot',(0,0,-4),Z,21,7,'oxide',.9,48)
    pin(a,'Lip',(0,0,2.8),Z,19,4.5,'bright',.48,56)
    pin(a,'Base',(0,0,7),Z,17,2,'case',.3,48)
    knurl(a,'Milled wheel',(0,0,8),Z,18,12,'nickel',70,.81,.51)
    pin(a,'Rim',(0,0,19.8),Z,17,.94,'nickel',.17,72)
    pin(a,'Crown',(0,0,20.6),Z,14.52,1.7,'ebon',.42,64)
    slotted(a,(0,0,22.05),Z,4.1,'nickel')
    for k in range(12):
        t=k*tau/12
        box(a,'Wind mark',(11*cos(t),11*sin(t),22.33),(3.4,.44,.12),'lacquer',.04,(0,0,t))
    for mat,r,h,x in [('oxide',27,4,52),('ebon',24,6,55),('nickel',17,3,60),('case',15,2,62)]:
        pin(q,'Drive shaft',(x,47,-1),X,r,h,mat,1,52)
    rod(q,'Winding lever',(64,47,-1),(65,47,-28),5,'dural')
    pin(q,'Peg',(62,47,-26),X,5.8,11,'ebon',1)

def shutter(q):
    # Travelling curtains cross the middle of the film 24/60 frames apart.
    # Constant separation of their transit curves gives 1/60 s at each row.
    sh=base.SHUTTER
    g=gate()
    beta=m.atan2(g.z,g.x)
    incoming=V((cos(beta),0,sin(beta)))
    normal=(incoming+Y).normalized()
    box(q,'Fold prism',V((0,-g.y,0))+normal*3.5,(81,81,7),'slide',1,Z.rotation_difference(normal).to_euler())
    for y in (5,16,39,63):
        frame(q,'Gate baffle',87,91,5,13.5,y,2,'stop')
    for s in (-1,1):
        pin(q,'Curtain roller',(-39,11,s*41.2),X,7.5,78,'ebon',.5)
        box(q,'Curtain guide',(s*36.1,10,0),(7.6,11,83),'stop',.4)
    for k,t in enumerate([sh-base.FPS/120,sh+base.FPS/120]):
        curtain=box(q,'Curtain',(0,12,0),(67,.92,68),'stop',.24)
        # Only the section between the rollers is planar. Retract it about the
        # takeup edge, keeping the opposite edge on the travelling slit.
        timing=[(-.22,0),(-.135,2),(0,34),(.135,66),(.22,68)]
        move(curtain,'location',[(t+dt,mm((0,10+1.5*k,(z-68*k)*.5))) for dt,z in timing])
        move(curtain,'scale',[(t+dt,(1.,1.,max(.001,(68-z if k==0 else z)/68))) for dt,z in timing])

    # Short-throw cable release, silver collar pressed down at the cut.
    a=new(q,'Cable shoe',(-32,27,65))
    pin(a,'Remote',(0,0,-5),Z,10.8,8,'oxide',1)
    knurl(a,'Barrel',(0,0,2),Z,8.7,8,'nickel',36,.36)
    pin(a,'Ferrule',(0,0,10),Z,7.7,8,'ebon',.7,32)
    plunger=pin(a,'Plunger',(0,0,9),Z,4.7,16.6,'bright',.46,32)
    move(plunger,'location',[(sh+d,mm((0,0,9-press))) for d,press in
          [(-8,0),(-3,1),(-1,3),(0,6),(2,6),(6,0)]])
    pin(a,'Nipple',(0,0,18.7),Z,3.35,15,'wire',.5)
    for k in range(5):
        ring(a,'Rib',(0,0,26+k*2.1),Z,4.56-.18*k,3.1,1.6,'wire',.48,24)
    # Enough slack to uncouple the back. Bring the last 14 mm in on axis.
    remote=cable(q,'Remote lead',[(-32,27,96),(-32,27,108),(-21,26,136),(24,41,144),
                       (69,72,100),(80,107,54),(76.7,131,34),(68,138,31),
                       (60,138,31)],3.3,'wire',True,12)
    remote_flex(remote)
    pin(q,'Rear socket',(54,138,31),X,8.5,5.3,'bright',.66,28)
    pin(q,'Rubber neck',(58,138,31),X,4.52,6.5,'wire',.62,28)
    for x in (60,62.25):
        ring(q,'Neck rib',(x,138,31),X,4.96,4.1,1.1,'wire',.29,24)

def square(p):
    q=new(p,'Six by six',gate())
    # Focal plane is the local origin. Deep light box behind the square back.
    box(q,'Lower casting',(1,80,-58),(108,158,13),'ebon',3.4,nseg=3)
    box(q,'Upper casting',(1,80,58),(108,158,13),'ebon',3.4,nseg=3)
    box(q,'Shoulder',(49.6,80,0),(11,157,108),'ebon',2.4)
    box(q,'Far plate',(1,156,0),(108,10,116),'side',2)
    box(q,'Base lip',(-49,40,0),(12,78,117),'ebon',1.7)
    for s in (-1,1):
        box(q,'Entrance',(-49,116,45*s),(12,82,18),'ebon',1)
    ring(q,'Adaptor',(-63,117,0),X,47,33,17,'oxide',.85)
    for y,colr in [(22,'oxide'),(58,'nickel'),(65,'oxide')]:
        frame(q,'Casting joint',110,131,6,4,y,1.8,colr,.32)
    frame(q,'Rebate',101,124,6.4,19.8,-3.5,8,'oxide',1.12)
    box(q,'Unexposed film',(0,-.14,0),(63,.28,88),'stop',.06)
    poly(q,'Magazine',rectangle(98,119,6.2),-9.5,7,'nickel',1.21)
    poly(q,'Shield',rectangle(93,114,6.6),-10.44,1.9,'case',.6)
    for x,z,angle in [(-31,53,-.23),(29,47,-.13),(25,-53,.17)]:
        # Worn patch by the magazine release.
        scratches(q,(x,-10.46,z),count=6,span=5.73,mat='tarnish',axis=angle)
    frame(q,'Leather flange',88,89,5.6,6,-14.8,6.1,'ebon',.61)
    frame(q,'Silver surround',83.5,84.6,4.2,2,-15.54,2.3,'old plate',.46)
    frame(q,'Milled rim',80,81,3.8,2.5,-15.1,4.1,'oxide',.42)
    box(q,'Metal back',(0,-11.74,0),(77,3.2,77),'stop',.81)
    leather_insert(q)
    stock_note(q)
    latch(q)
    frame_counter(q)
    dark_slide(q)
    advance(q)
    shutter(q)
    for s in (-1,1):
        for t in (-1,1): slotted(q,(s*39,-10.37,t*50),-Y,2.25,'nickel')
    # Thin blackened size tab attached over the pebble grain.
    tab=new(q,'Film size',(0,-14.12,-28),rot=(0,-.012,0))
    poly(tab,'Edge',rectangle(21.,9.7,1.39),-.48,.93,'oxide',.18)
    poly(tab,'Inlay',rectangle(20.1,8.9,1.16),-.555,.34,'case',.11)
    engrave(tab,'6x6',(0,-.61,0),5.38,'lacquer',weight=.068)

def plug(p,label,at,axis,r,reach):
    """Circular multiway plug with shouldered strain relief, spacing in mm."""
    a=new(p,label,at,rot=Z.rotation_difference(axis).to_euler())
    w=r*2.45
    box(a,'Backseal',(0,0,1.9),(w+1.4,w+1.4,3.8),'stop',1)
    box(a,'Mount',(0,0,3.6),(w,w,3.9),'dural',1.13)
    for s in (-1,1):
        for t in (-1,1): slotted(a,(s*r*.91,t*r*.91,5.52),Z,r*.14,'nickel')
    pin(a,'Thread',(0,0,4.8),Z,r*.84,8,'oxide',.48,36)
    pin(a,'Seal',(0,0,10),Z,r*.79,5.8,'wire',.4,32)
    h=reach*.38
    ring(a,'Bushing',(0,0,11.1),Z,r*.95,r*.72,1.47,'brass',.24,36)
    pin(a,'Breech',(0,0,12.45),Z,r*.94,h-9,'dural',.66,42)
    knurl(a,'Locking ring',(0,0,13.65),Z,r,h-12,'nickel',int(r*3.6),r*.044,.59)
    ring(a,'Groove',(0,0,h+2),Z,r*.97,r*.72,1.13,'ebon',.27,42)
    end=reach*.655
    barrel(a,'Grip shell',(0,0,0),Z,[(r*.94,h+2.57),(r*.92,h+4),(r*.73,h+5.6),
            (r*.73,end-4),(r*.78,end-3.57),(r*.78,end-2),(r*.57,end)],'oxide',40)
    pin(a,'Boot',(0,0,end-1),Z,r*.52,reach-end,'wire',.84,40)
    for i in range(4):
        ring(a,'Rib',(0,0,end+i*(reach-end)*.245),Z,r*(.635-.025*i),r*.49,
             (reach-end)*.151,'wire',.67,32)
    slotted(a,(0,r*.718,h+7),Y,r*.125,'bright')
    return V(at)+V(axis)*(reach-2)

def fair(path,steps=8):
    """Non-uniform cubic tangent length for the transition from boot to bend."""
    q=[V(v) for v in path]
    tangent=[(b-a).normalized() for a,b in zip([q[0]]+q[:-1],q[1:]+[q[-1]])]
    result=[q[0]]
    for j,(a,b) in enumerate(zip(q,q[1:])):
        d=(b-a).length*.354
        c=a+d*tangent[j]
        e=b-d*tangent[j+1]
        for i in range(1,steps+1):
            t=i/steps;u=1-t
            result.append(a*(u*u*u)+c*(3*u*u*t)+e*(3*t*t*u)+b*(t*t*t))
    return result

def harness_path(row,near,far):
    """Constant-length service loop in the fixed clevis frame. Leave extra
    room around the magazine in the steep position. Keep both plug axes tangent."""
    f,_,_,bend=row
    v=axis_matrix(row)
    r=v @ Matrix.Rotation(ATTITUDE,3,'Z')
    pivot=v @ (-PITCH*Z)
    b=r.transposed()@(far-pivot)
    down=r.transposed()@(-Z)
    side=r.transposed()@(-Y)
    def route(drop):
        if f<base.CUT-.5:
            middle=[(247,34,160),(289,95,86),(270,174,-20),
                    V((137,220,-132))+down*drop,V((15,257,-140))+down*drop,
                    V((-74,281,-100))+down*(drop*.65)]
        else:
            middle=[(260,36,159),(309+bend,78,92),(317+bend,168,-31),
                    V((290+bend,255,-124))+down*drop,V((256+bend,350,-143))+down*drop,
                    V((241+bend*.52,425,-93))+down*(drop*.65)]
        return fair([near,near+X*28]+middle+[b+side*55+down*62,b+side*24,b],9)
    lo,hi=-48,176
    for i in range(14):
        d=(lo+hi)*.5
        pts=route(d)
        length=sum((b-a).length for a,b in zip(pts,pts[1:]))
        if length<MAIN_LENGTH: lo=d
        else: hi=d
    return [pivot+r @ point for point in pts]

def repair(p,path):
    """Thin overlapping wraps cut on a slant, conforming to the jacket."""
    a=len(path)//2-5
    for k in range(3):
        strip=path[a+2*k:a+2*k+4]
        verts=[];f=[]
        n=26
        for j,v in enumerate(strip):
            t=a+2*k+j
            d=(path[t+1]-path[t-1]).normalized()
            u=d.cross(Y).normalized()
            w=d.cross(u).normalized()
            for i in range(n):
                h=i*tau/n
                offset=.7*cos(h+k*.17)+.29*sin(3*h+.35*k)
                radius=4.47+.215*k+.15*sin(h*3+j*.4)+(.24 if j==0 else 0)
                verts.append(v+radius*(u*cos(h)+w*sin(h))+d*offset)
                if j:
                    q=(j-1)*n
                    f.append((q+i,q+(i+1)%n,q+(i+1)%n+n,q+i+n))
        ob=geo(p,'Binder wrap',verts,f,'tape',smooth=True)
        mod=ob.modifiers.new(PFX+'binder thickness','SOLIDIFY')
        mod.thickness=.00043+.000215*k

def control_lead(p):
    a=plug(p,'Barrel C',(66,-91,-161),-Y,12,53)
    b=V((-136,-141,-97))
    pin(p,'Tap',(-149,-141,-97),X,7,14,'oxide')
    pin(p,'Tap ferrule',(-145,-141,-97),X,6.3,10,'nickel')
    # A restrained pendulum about the plug chord, following the trim by several frames.
    carrier=new(p,'Slack',a)
    span=b-a
    points=fair([a,a-Y*11,a+V((-7,-23,-21)),(3,-179,-212),(-70,-164,-198),
                 (-108,-149,-155),b+X*16-Z*8,b+X*9,b],14)
    relative=[pt-a for pt in points]
    cable(carrier,'Grip control',relative,4.15,'wire',False)
    repair(carrier,relative)
    carrier.rotation_mode='AXIS_ANGLE'
    keys=[(f,(rad(theta),*span.normalized())) for f,theta in
            ((1,.8),(343.3,.8),(343.7,0),(500,0),(520,-1.9),(538,2.2),(548,6.6),
             (555,7.4),(571,-3.6),(583,-2.1),(597,1.9),(615,-.8),(627,.33),(649,0),(840,0))]
    move(carrier,'rotation_axis_angle',keys)
    # Motor drive tails. Recess the sockets into the aft cover. Separate the
    # wires enough to hold their two shadows at the angle seen through S2.
    starts=[V((-88,92,213)),V((-112,92,207))]
    ends=[V((-182,92,-25)),V((-187,92,9))]
    for j in range(2):
        for q in (starts[j],ends[j]):
            pin(p,'Strain relief',q-Y,Y,10-j,5,'oxide',.65,24)
            pin(p,'Grommet',q+3*Y,Y,7-j,9,'ebon',1.26,32)
            ring(p,'Seal',q+9*Y,Y,7.25-j,5-j,1.46,'nickel',.32,28)
    cable(p,'Motor lead',[starts[0]+Y*8,(-89,121,211),(-111,143,160),
                          (-148,148,62),(-177,131,-20),ends[0]+Y*8],3.54,'wire',True,10)
    cable(p,'Sync lead',[starts[1]+Y*8,(-113,118,202),(-120,132,175),
                         (-152,154,95),(-182,138,28),ends[1]+Y*8],2.18,'rubber',True,10)

def umbilical(fix,p):
    socket=(V(base.CAMERA_SOCKET)-V(base.PIVOT))*1000
    near=plug(p,'Barrel A',(101,29,171),X,17.6,81)
    far=plug(fix,'Barrel B',socket,-Y,19,87)
    cord=cable(fix,'Service loop',harness_path(TRIM[0],near,far),7,'loom',False)
    for row in TRIM:
        for knot,point in zip(cord.data.splines[0].points,harness_path(row,near,far)):
            knot.co=(*mm(point),1.)
            knot.keyframe_insert(data_path='co',frame=row[0])
    base.sequence(cord.data)
    control_lead(p)

def build():
    global col,mats,rng,screw_count,screw_cache,maps
    screw_cache={}
    maps={}
    rng=random.Random(SEED)
    screw_count=0
    mats={}
    col=bpy.data.collections.new('CAMERA')
    bpy.context.scene.collection.children.link(col)
    finishes()
    patina()
    hand_finish()
    adhesive()
    case_history()
    fix,roll,tube,p=attitude()
    yoke(fix,roll,tube)
    telescope(tube)
    shell(p)
    selector(p)
    grips(p)
    reflex(p)
    square(p)
    umbilical(fix,p)
    assert screw_count==N_CASE_SCREWS
    assert sum(ob.name.startswith(PFX+'Pivot bolt') for ob in col.objects)==N_PIVOTS
