"""Olympus 593-3B nacelles of 001 in dry cruise, scene G.

The ramps, closed doors, casings, cascades, petals and bolt seats come from
shared._wing_pod. Keep those shells and their object names. Stations in metres
from the nose, x increasing aft. Build new parts at positive y and mirror their
vertices and winding at assembly.

For another pass use TRAVEL and STRIP_WATTS for the reflection. Guide work in
the corner of S4 is in guide_rib, keeper and spring_load. hot_grid shapes
the upper bank, throat_seats closes the cells and beds the ends. patina_map
generates and packs the field for all four undersides and the closer area
atop engine no. 4. The two ventral streaks follow DRAINS into service_bays.
leaf_turns, pivots and cascade_lips dress the exposed edges at left in S2.
"""
import math
from math import sin, cos, pi, tau
import random
import bpy
import bmesh
from mathutils import Vector, Euler
import base
import shared

SEED = 376_593
SIDES = ((1, 'Starboard'), (-1, 'Port'))
DUCTS = base.PIPES
DIVIDER = sum(DUCTS)/2
DUCT_SPACING = DUCTS[1]-DUCTS[0]
OUTER_WALL = DIVIDER+DUCT_SPACING
MOUNT = base.HINGE_X
N_PETALS = 20
# Per duct. The stock vane grids each already contain 9 vanes and 7 crossbars.
VANES = range(-4,5)
CROSSBARS = range(-3,4)
BAR_SAMPLES = 27
VANE_SAMPLES = 12
GUIDES = (-1,1)
GUIDE_HEIGHT = {-1:.025, 1:.03125}
CHINE_WIDTH = .074
HINGE_KNUCKLES = ((-.055,.048),(0.,.05),(.054,.046))
HATCH_LOCKS = (41.781,43.826)
SERVICE_JOINTS = (40.3265,41.943,43.9715)
# Distance along each stock seal (fraction), radial depth in metres. Turn
# the edges of the doors under and retain a narrow recessed gasket.
JOINT_SECTION = ((0.,0.),(.213,0.),(.294,.00035),(.36,.0022),
                 (.381,.0055),(.615,.0055),(.659,.0021),(.744,.0004),
                 (.83,0.),(1.,0.))
TRAY_RIVETS = (36.777,37.171,37.387,37.642,38.061,38.266)
SILL_FIXINGS = (-.564,-.479,-.145,.145,.479,.564)
LID_SCREWS = ((-.199,-.485),(-.199,.485),(-.199,.145),(-.199,-.145),
              (.204,-.479),(.204,.479),(.204,0.))
RAIL_SCREWS = (44.74,45.14,45.39,45.986,46.349)
RETURN_SAMPLES = 36

# X, base of the flat on the belly. These are the tangencies on the shared loft.
FLATS = ((39.452,-2.307),(39.655,-2.305),(40.310,-2.288),(40.343,-2.287),
         (41.926,-2.274),(41.960,-2.273),(43.958,-2.256),(43.985,-2.255),
         (44.636,-2.240))
# Frame, x of the reflected patch of bright southern sky (metres at trim).
TRAVEL = ((-30,71.),(1,63.),(29,53.),(57,41.),(78,32.),(99,24.),
          (128,17.),(170,15.),(base.LAST,20.))
STRIP_WATTS = 650.
# Relative radiance along the long axis. Soften the ends instead of
# sweeping one featureless line across the ducts. The brightest part
# is closer to the near-white band between dust and high blue.
RIM_PROFILE = ((0.,(.37,.48,.53)),(.17,(.48,.56,.65)),(.30,(.58,.73,.85)),
               (.475,(.99,1.,1.)),(.565,(.96,.99,1.)),(.677,(.59,.68,.85)),
               (.805,(.57,.64,.77)),(1.,(.47,.57,.68)))
STRIP_SIZE = (22.,1.30)
# Heat histories by engine number, port outboard to starboard outboard.
TEMPER = ('#BD9D88','#ACB0B3','#D5C6AE','#A5A4AC')
DIM = ((1,15),(4,14))  # (engine, petal)
DRAINS = {1:-.091,2:.120,4:.065}
NEW_CHEEKS = ((1,42.72),(4,40.86))

# All data here are in aircraft metres including signed Y. Packed, locally
# generated masks describe rubbed metal, deposits and oxide, never lighting.
MASK_SIZE=2048
# engine number, station of joint, sidewise offset, rubbed length along joint
SCOUR=((1,40.31,-.18,.29),(2,41.96,.18,.31),(2,43.96,-.16,.21),
       (3,40.34,.19,.23),(4,41.926,.35,.35),(4,43.96,-.29,.27))
# engine, x0, x1, y displacement, width
POLISH=((1,40.05,42.44,.12,.078),(2,41.18,44.02,-.38,.052),
        (3,40.22,42.13,.33,.083),(4,40.12,43.74,.29,.089))
SOOT=((2,1.37,-.064),(4,1.85,.175))
# upper, x, y, ellipse axes, slope of centre line
BLOOM=((False,45.59,-4.67,.67,.35,-.13),(False,45.87,6.04,.74,.40,.20),
       (True,45.34,6.69,.71,.29,-.24))


def pipe_z(y):
    return -1.494-.032*(y-DUCTS[0])


def engine_no(side,y):
    return (3 if side>0 else 2) + (side if y>DIVIDER else 0)


def anchor(label, suffix):
    return bpy.data.objects[base.JET+'.'+label+'.'+suffix]


def _node(tree,kind,x,y,label):
    n=tree.nodes.new('ShaderNode'+kind)
    n.location=(x,y)
    n.name=n.label=label
    return n


def _surface(source,name,tint,metal,rough,brushing=(1.8,13.,14.),variation=.24):
    """Native, object-space finishes. Long mill grain, then broad oxidation."""
    m=source.copy()
    m.name='PODS_'+name
    tree=m.node_tree
    p=tree.nodes['Principled BSDF']
    for n in list(tree.nodes):
        if n.type not in {'BSDF_PRINCIPLED','OUTPUT_MATERIAL'}:
            tree.nodes.remove(n)
    p.location=(30,220)
    rgba=shared._linear(tint)
    p.inputs['Base Color'].default_value=m.diffuse_color=rgba
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    p.inputs['Coat Weight'].default_value=0.
    if not variation:
        return m
    link=tree.links.new
    coords=_node(tree,'TexCoord',-1580,150,'Aircraft stations').outputs['Object']
    scale=_node(tree,'VectorMath',-1340,130,'Mill direction')
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=brushing
    link(coords,scale.inputs[0])
    streak=_node(tree,'TexNoise',-1110,170,'Draw marks')
    wash=_node(tree,'TexNoise',-1110,540,'Tarnish')
    for n,v,k in ((wash,coords,2.7),(streak,scale.outputs[0],1.)):
        link(v,n.inputs['Vector'])
        n.inputs['Scale'].default_value=k
        n.inputs['Detail'].default_value=3.5
        n.inputs['Roughness'].default_value=.61
    comb=_node(tree,'MixRGB',-850,310,'Brushed surface')
    comb.inputs[0].default_value=.53
    link(wash.outputs['Fac'],comb.inputs[1])
    link(streak.outputs['Fac'],comb.inputs[2])
    stain=_node(tree,'ValToRGB',-580,370,'Uneven oxide')
    a,b=stain.color_ramp.elements
    a.position,b.position=.32,.68
    a.color=tuple(c*(1.-variation) for c in rgba[:3])+(1.,)
    b.color=tuple(min(c*(1.+variation),.93) for c in rgba[:3])+(1.,)
    link(comb.outputs[0],stain.inputs[0])
    link(stain.outputs[0],p.inputs['Base Color'])
    gloss=_node(tree,'MapRange',-530,10,'Interrupted polish')
    for i,v in enumerate((.32,.68,rough+.105,max(.10,rough-.105)),1):
        gloss.inputs[i].default_value=v
    link(comb.outputs[0],gloss.inputs[0])
    link(gloss.outputs[0],p.inputs['Roughness'])
    return m


def temper_leaf(mat,k):
    """Subtle blue/straw oxide boundary across the overlapping outer leaves.
    Use the same metal grain to break the front of each heat band."""
    tree=mat.node_tree
    link=tree.links.new
    p=tree.nodes['Principled BSDF']
    p.location=(190,260)
    tree.nodes['Material Output'].location=(510,240)
    x=_node(tree,'SeparateXYZ',-1170,-260,'Distance aft')
    link(tree.nodes['Aircraft stations'].outputs['Object'],x.inputs[0])
    a=_node(tree,'Math',-940,-260,'Uneven heat front')
    a.operation='MULTIPLY_ADD'
    link(tree.nodes['Brushed surface'].outputs[0],a.inputs[0])
    a.inputs[1].default_value=.53
    link(x.outputs[0],a.inputs[2])
    u=_node(tree,'MapRange',-710,-300,'Heat zone')
    link(a.outputs[0],u.inputs[0])
    u.inputs[1].default_value=47.14+(-.06,.012,-.02,.045)[k-1]
    u.inputs[2].default_value=u.inputs[1].default_value+.635
    oxide=_node(tree,'ValToRGB',-460,-310,'Straw through violet')
    e=oxide.color_ramp.elements
    e[0].color=shared._linear('#675947')
    e[1].color=shared._linear('#625557')
    for q,c in ((.19,'#957853'),(.47,'#D5B483'),(.66,'#95654D'),(.81,'#786279'),(.90,'#546683')):
        e.new(q).color=shared._linear(c)
    link(u.outputs[0],oxide.inputs[0])
    mix=_node(tree,'MixRGB',-105,330,'Tempered steel')
    mix.inputs[0].default_value=.52 if k in (2,3) else .40
    link(p.inputs[0].links[0].from_socket,mix.inputs[1])
    link(oxide.outputs[0],mix.inputs[2])
    link(mix.outputs[0],p.inputs[0])


def intake_paint(mats):
    """Grime builds toward the deep end of a compression ramp."""
    t=mats['seam'].node_tree
    p=t.nodes['Principled BSDF']
    f=t.nodes['Aircraft stations']
    split=_node(t,'SeparateXYZ',-900,-250,'Ramp station')
    t.links.new(f.outputs['Object'],split.inputs[0])
    stain=_node(t,'MapRange',-640,-250,'Inside diverter')
    stain.interpolation_type='SMOOTHERSTEP'
    stain.inputs[1].default_value=36.046
    stain.inputs[2].default_value=36.389
    t.links.new(split.outputs['X'],stain.inputs[0])
    edge=_node(t,'MixRGB',-210,390,'Throat')
    t.links.new(stain.outputs[0],edge.inputs[0])
    t.links.new(p.inputs[0].links[0].from_socket,edge.inputs[1])
    edge.inputs[2].default_value=shared._linear('#484748')
    t.links.new(edge.outputs[0],p.inputs[0])


def finishes():
    src={m.name.rsplit('.',1)[-1]:m for m in anchor('Starboard','OlympusPair').data.materials}
    private={'PODS':base.skin_material('PODS')}
    # Slot copies preserve the finish of every neighbouring package.
    def own(key,src_key,color,mt,r,*args):
        private[key]=_surface(src[src_key],key,color,mt,r,*args)
    own('steel','steel','#B7BAC2',.82,.23)
    own('alloy','alloy','#CDD1D3',.80,.24)
    own('dark','dark','#393A40',.32,.54,None,0)
    own('gasket','gasket','#4A4545',.14,.59,None,0)
    own('seam','seam','#E7E8E4',.18,.34,(2.8,11.,10.),.15)
    own('scorch','scorch','#8D8378',.66,.415,(2.0,9.,10.),.38)
    own('Firewall','steel','#B2A99B',.76,.37)
    own('Frame','steel','#B3B3B4',.66,.32)
    own('Heat shield','steel','#CAC6BD',.38,.38,(14.,85.,29.),.16)
    own('Replaceable skin','steel','#D9D8D0',.44,.376,(3.2,30.,10.),.22)
    own('Peened Ti','steel','#B5AEAA',.57,.42,(4.,38.,16.),.31)
    own('Treated Ti','steel','#BDBDB9',.53,.37,(2.9,26.,14.),.28)
    own('Cut steel','steel','#E5E5DF',.34,.28,(6.,17.,11.),.12)
    own('Cold work','steel','#BCBFC3',.60,.216,(8.,18.,15.),.27)
    own('Rolled alloy','steel','#DAD9D3',.32,.36,(6.,21.,9.),.28)
    own('Bearing','steel','#C1BFBA',.60,.25,(7.,12.,11.),.19)
    own('Buffed','alloy','#D3D6D7',.84,.188,(4.,27.,7.),.16)
    own('Cascade','scorch','#A59784',.62,.396,(19.,4.,8.),.37)
    own('Baffle','scorch','#928678',.47,.46)
    own('Duct','steel','#9C9588',.21,.56,(7.,12.,11.),.34)
    own('Turn','steel','#B4ADA0',.245,.45,(22.,9.,11.),.26)
    own('Inner shoe','steel','#C9C3B4',.34,.40,(12.,8.,17.),.20)
    own('Flame plate','steel','#D2CBBF',.24,.477,(8.,35.,16.),.31)
    own('Drawn edge','steel','#D6CABA',.51,.335,(9.,25.,11.),.28)
    own('Rib','steel','#BCB9B1',.34,.406,(8.,25.,16.),.23)
    own('Rolled lip','steel','#BCB8AC',.78,.207,(12.,39.,28.),.23)
    own('Bushed end','alloy','#ADA8A2',.43,.342,(14.,46.,20.),.22)
    own('Nickel','steel','#BCB8AC',.71,.272,(20.,68.,24.),.22)
    own('Inlay','alloy','#BFBAB2',.35,.37,(4.,28.,9.),.18)
    own('Link pin','steel','#BDB3A1',.53,.345,(9.,11.,18.),.27)
    own('Reworked','alloy','#D2C9BC',.46,.335,(6.,25.,11.),.26)
    own('Washed steel','steel','#B9BABC',.46,.402,(6.,13.,19.),.26)
    own('Hot saddle','scorch','#8D7D6B',.55,.414,(8.,14.,19.),.33)
    own('Nickel rim','steel','#D0CECA',.67,.32,(4.,35.,10.),.23)
    own('Dust seal','gasket','#615F60',.38,.58,None,0)
    own('Cadmium','alloy','#AD9B7C',.59,.34,(3.,17.,8.),.20)
    own('Torque mark','red','#A25638',.18,.49,None,0)
    own('Link','steel','#B8B6AB',.50,.402)
    own('Sensor','steel','#B5B8BB',.70,.31)
    own('Gland','alloy','#C8C5C0',.79,.27)
    own('Titanium','steel','#C6CACC',.58,.366)
    own('Service','steel','#B5B8BA',.64,.39)
    own('Dressed Ti','steel','#D6D9D7',.47,.37,(3.1,28.,15.),.22)
    own('Refit','steel','#DCDCD4',.47,.36)
    own('Seal','gasket','#5A5653',.29,.47,None,0)
    own('Chine','alloy','#C3C6C7',.75,.296,(5.,16.,9.),.24)
    own('Lips','steel','#D3D3CE',.88,.18)
    own('Annealed','steel','#B8A995',.64,.387)
    own('Edge','alloy','#CCC6B7',.70,.281,None,0)
    own('Channel','scorch','#686466',.67,.46,None,0)
    for i,tint in enumerate(TEMPER,1):
        own('Nozzle'+str(i),'scorch',tint,.325,(.44,.495,.475,.548)[i-1],(2.8,14.,17.),.42)
        temper_leaf(private['Nozzle'+str(i)],i)
    private['red']=src['red'].copy()
    private['red'].name='PODS_Ramp ink'
    intake_paint(private)
    return private


def material_at(key,poly,side):
    """Classify original faces by part and axial station, independent of indices."""
    x,y,z=poly.center
    y=abs(y)
    duct=min(DUCTS,key=lambda d:abs(d-y))
    k=engine_no(side,duct)
    if x<39.451:
        if 35.04<x<35.20 and z>-1.1 and key=='steel': return 'Baffle'
        if key=='steel' and abs(y-DIVIDER)<.05 and x>35.4:
            return 'Firewall'
        if key in ('alloy','steel') and (z<-2.15 or x<35.204):
            return 'Lips'
        return key
    if poly.use_smooth: # only the rectangular-to-round transition is smooth
        if key=='dark':
            return 'Seal'
        if x<39.655: return 'Frame'
        if x<40.31: return 'Replaceable skin' if k in (2,4) else 'Service'
        if x<41.93: return ('Titanium','Service','Dressed Ti','Titanium')[k-1]
        if x<43.96: return ('Dressed Ti','Titanium','Peened Ti','Treated Ti')[k-1]
        if x<44.64: return 'Firewall' if k in (2,3) else 'Peened Ti'
        if x<46.32: return 'scorch'
        return 'Frame' if x<46.72 else 'scorch'
    if x<44.55 and key=='scorch':
        return 'Refit' if any(i==k and abs(x-t)<.02 for i,t in NEW_CHEEKS) else 'Service'
    h=abs(z-pipe_z(duct))
    if 44.6<x<46.42 and h>.70:
        if x<45.26:
            if z>pipe_z(duct) and key=='scorch': return 'Heat shield'
            return 'Annealed' if key=='scorch' else ('Frame' if key=='steel' else key)
        if key=='dark': return 'Duct'
        if key=='steel': return 'Cascade'
        if key=='scorch': return 'Baffle'
        return key
    if x>46.8:
        radius=math.hypot(y-duct,z-pipe_z(duct))
        if x>47.16 and key=='scorch' and radius>.608:
            j=round(math.atan2(z-pipe_z(duct),y-duct)*N_PETALS/tau)%N_PETALS
            return 'Channel' if (k,j) in DIM else 'Nozzle'+str(k)
        if key=='steel' and radius>.59:
            j=round(math.atan2(z-pipe_z(duct),y-duct)*N_PETALS/tau)%N_PETALS
            if (k,j) in DIM: return 'Channel'
            if x>=47.45: return 'Hot saddle' if (j+2*k)%3 else 'Washed steel'
            if (k,j) in ((3,16),(4,13)): return 'Reworked'
            return 'Link' if (j+2*k)%4 else 'Washed steel'
        if key=='alloy': return 'Edge'
    return key


def dress_shared(side,label,mats):
    pair=anchor(label,'OlympusPair')
    me=pair.data
    keys=[m.name.rsplit('.',1)[-1] for m in me.materials]
    faces=[material_at(keys[p.material_index],p,side) for p in me.polygons]
    used=set(faces)|{'Chine','Annealed','Frame','Seal','Rolled alloy'}
    slots=keys+[k for k in mats if k not in keys and k in used]
    for j,key in enumerate(slots):
        if j<len(keys):
            me.materials[j]=mats[key]
        else:
            me.materials.append(mats[key])
    slot_id={key:i for i,key in enumerate(slots)}
    me.polygons.foreach_set('material_index',[slot_id[k] for k in faces])
    me.update()
    for suffix,key in (('Lip.Heads','Annealed'),('Lip.Slots','dark')):
        anchor(label,suffix).data.materials[0]=mats[key]


def sky_return(col):
    """Bright section of the horizon moves forward, ahead of the belly catch."""
    receiver=bpy.data.collections.new('PODS_Receivers')
    col.children.link(receiver)
    for _,label in SIDES:
        for suffix in ('OlympusPair','Lip.Heads','Lip.Slots'):
            receiver.objects.link(anchor(label,suffix))
    for ob in list(col.objects):
        if ob.type=='MESH': receiver.objects.link(ob)
    name='PODS_LAMP_SouthernRim'
    light=bpy.data.lights.new(name,'AREA')
    light.shape='RECTANGLE'
    light.size,light.size_y=STRIP_SIZE
    light.color=base.STRIPS[0][5]
    light.energy=STRIP_WATTS
    light.diffuse_factor=0.
    light.volume_factor=0.
    light.use_nodes=True
    t=light.node_tree
    uv=_node(t,'TexCoord',-804,100,'PODS_Rim axes')
    sep=_node(t,'SeparateXYZ',-575,100,'PODS_Along the horizon')
    t.links.new(uv.outputs['UV'],sep.inputs[0])
    band=_node(t,'ValToRGB',-350,100,'PODS_Dust falloff')
    band.color_ramp.interpolation='EASE'
    for i,(u,rgb) in enumerate(RIM_PROFILE):
        stops=band.color_ramp.elements
        el=stops[i] if i<2 else stops.new(u)
        el.position=u
        el.color=(*rgb,1.)
    t.links.new(sep.outputs['X'],band.inputs[0])
    em=t.nodes['Emission']
    em.inputs['Strength'].default_value=1.
    t.links.new(band.outputs[0],em.inputs['Color'])
    ob=bpy.data.objects.new(name,light)
    col.objects.link(ob)
    ob.light_linking.receiver_collection=receiver
    # Unbanked, long side parallel to true horizontal. The jet rolls under it.
    yaw=Euler((0,0,base.TRIM[2])).to_matrix()
    ob.rotation_euler=(yaw@Vector((0,-23.,1.35))).to_track_quat('-Z','Y').to_euler()
    for f,x in TRAVEL:
        ob.location=yaw@Vector((x,30.,-4.62))
        ob.keyframe_insert(data_path='location',frame=f)
    ob.animation_data.action.name='PODS_Southern rim migration'


def service_joints(bm,me):
    """Fold the edges of the two service doors into their three shared
    seal bands. Interpolate between the existing oval sections so that the
    cheeks and the rounded shoulders stay continuous with the lower faces."""
    seal=me.materials.find('PODS_Seal')
    lip=me.materials.find('PODS_Frame')
    warm=me.materials.find('PODS_Annealed')
    scoured=me.materials.find('PODS_Rolled alloy')
    bm.normal_update()
    bands=[f for f in bm.faces if f.material_index==seal and f.smooth and
           any(abs(f.calc_center_median().x-x)<.0001 for x in SERVICE_JOINTS)]
    cut={}
    for f in bands:
        # Follow the face winding on either side of the aircraft.
        points=list(f.verts)
        j=next(i for i,v in enumerate(points) if abs(v.co.x-points[(i+1)%4].co.x)<.0001
               and v.co.x<points[i-1].co.x)
        a,b,c,d=(points[(j+i)%4] for i in range(4))
        for v,w in ((a,d),(b,c)):
            if v in cut:
                continue
            radial=Vector((0.,v.normal.y,v.normal.z)).normalized()
            cut[v]=[v]+[bm.verts.new(v.co.lerp(w.co,t)-h*radial)
                        for t,h in JOINT_SECTION[1:-1]]+[w]
        # Use the neighbour's original alloy right up to the roll.
        def neighbour(u,v):
            return next(q.material_index for q in bm.edges.get((u,v)).link_faces if q!=f)
        before,after=neighbour(a,b),neighbour(c,d)
        clean=a.co.z<-2.23 and a.co.x<42.
        keys=(before,before,lip,seal,seal,seal,scoured if clean else warm,after,after)
        for i,material in enumerate(keys):
            l,r=cut[a],cut[b]
            q=bm.faces.new((l[i],r[i],r[i+1],l[i+1]))
            q.material_index=material
            q.smooth=i in (0,8)
    bmesh.ops.delete(bm,geom=bands,context='FACES')


def thermal_set(i,t,cross=False):
    """Movement acquired in service, locked into each span. Both ends
    remain seated. Perpendicular offset followed by change of height."""
    if cross:
        warp=(.00035,-.0022,.0008,.0004,-.0007,.0031,-.0012)[i+3]
        sag=(.0007,.0016,.0014,-.0012,.0015,-.0027,.0015)[i+3]
    else:
        warp=(.0014,-.0005,-.0036,.0004,.0013,-.0010,.0032,-.0009,-.0013)[i+4]
        sag=(.0004,-.0011,.0029,-.0008,.00052,.0015,-.0026,.00084,-.0004)[i+4]
    bell=max(0.,1.-t*t)*(1.+.25*sin(5*t+i*2.))
    return warp*bell,sag*bell


def hot_grid(bm):
    """Split just the length of the upper vanes in the fin close view.
    Keep their roots keyed into the same sill and their nominal pitch."""
    z0=pipe_z(DUCTS[1])
    edges=[]
    shape={}
    for e in bm.edges:
        a,b=(v.co for v in e.verts)
        x,y,z=(a+b)*.5
        if not (45.34<x<46.30 and y>5.7 and .800<z-z0<.864):
            continue
        if abs(abs(a.y-b.y)-1.088)<.0001:
            index=round((x-45.822)/.100)
            cross=False
        elif abs(abs(a.x-b.x)-.938)<.0001:
            index=round((y-DUCTS[1])/.151)
            cross=True
        else:
            continue
        edges.append(e)
    result=bmesh.ops.subdivide_edges(bm,edges=edges,cuts=11,use_grid_fill=True)
    # New verts lie on the long edges of the original rectangular sections.
    for v in result['geom_inner']:
        if not isinstance(v,bmesh.types.BMVert): continue
        x,y,z=v.co
        if not (45.34<x<46.30 and y>5.7 and .800<z-z0<.864): continue
        # Use the two original heights as signatures, even at intersections.
        cross=min(abs(z-z0-a) for a in (.803,.859)) < .00008
        index=round((y-DUCTS[1])/.151) if cross else round((x-45.822)/.100)
        shape[v]=cross,index
    for v,(cross,i) in shape.items():
        t=(v.co.x-45.822)/.469 if cross else (v.co.y-DUCTS[1])/.544
        warp,sag=thermal_set(i,t,cross)
        if cross: v.co.y+=warp
        else: v.co.x+=warp
        v.co.z+=sag
    bm.normal_update()


def break_edges(pair):
    """Cut real radii into the flat, extruded stock. Never round between petals
    or between islands of the shared mesh. Measured growth counts in our budget.
    """
    me=pair.data
    n0=len(me.polygons)
    bm=bmesh.new()
    bm.from_mesh(me)
    close='Starboard' in pair.name
    if close: hot_grid(bm)
    cuts={}
    for e in bm.edges:
        if not e.is_manifold or any(f.smooth for f in e.link_faces):
            continue
        if e.calc_face_angle()<.48:
            continue
        a,b=(v.co for v in e.verts)
        x,y,z=(a+b)*.5
        y=abs(y)
        width=0
        if 36.54<x<39.53 and z<-2.224 and e.calc_length()>.65 and (
                abs(y-7.0)<.0002 or abs(y-4.2)<.0002):
            # Outside lower chines: leave enough land for a rolled edge.
            width=CHINE_WIDTH
        elif x<36.6 and min(a.z,b.z)<-1.08 and max(a.z,b.z)>-2.22 and e.calc_length()>1.65:
            if any(abs(y-edge)<.002 for edge in (4.1985,4.2875,5.5555,5.6445,6.9125,7.0015)):
                if abs(abs(a.y)-y)<.001 and abs(a.z-b.z)>1.0:
                    width=.008
        elif x<39.48 and z<-2.305:
            width=.003
        elif (close and 45.34<x<46.30 and y>5.7 and
              .800<z-pipe_z(DUCTS[1])<.864 and .064<e.calc_length()<.105):
            width=.002
        elif MOUNT-.01<x<46.38 and e.calc_length()>.20 and e.calc_length()<1.80:
            if abs(z-pipe_z(min(DUCTS,key=lambda d:abs(y-d))))>.745:
                width=.003
        if width:
            cuts.setdefault(width,[]).append(e)
    for r,edges in sorted(cuts.items(),reverse=True):
        op=bmesh.ops.bevel(bm,geom=[e for e in edges if e.is_valid],offset=r,
                            segments=10 if r>.01 else 3,affect='EDGES',clamp_overlap=True,
                            profile=.345 if r>.01 else .5)
        for f in op['faces']:
            if len(f.verts)==4:
                f.smooth=True
                if r>.01:
                    f.material_index=me.materials.find('PODS_Chine')
    service_joints(bm,me)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return len(me.polygons)-n0


def rect(x,y,w,d,r=0,n=3):
    """Counterclockwise XY perimeter, optional rounded corners."""
    if not r:
        return [(x+i*w*.5,y+j*d*.5) for i,j in ((1,1),(-1,1),(-1,-1),(1,-1))]
    return [(x+dx*(w*.5-r)+r*cos((k+j/n)*pi/2),
             y+dy*(d*.5-r)+r*sin((k+j/n)*pi/2))
              for k,(dx,dy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for j in range(n+1)]


def circle(x,y,r,n=12,phase=0.):
    return [(x+r*cos(tau*i/n+phase),y+r*sin(tau*i/n+phase)) for i in range(n)]


class Batch:
    """A few meshes per assembly, dimensions in metres. Positive h points
    out of the aircraft, i.e. towards -Z on the bottom of the nacelle."""
    def __init__(self,side,rng):
        self.side=side
        self.rng=rng
        self.verts=[]
        self.faces=[]
        self.slots=[]
        self.ids=[]
        self.soft=[]
    def face(self,ids,key,positive=1,soft=False):
        if key not in self.slots:
            self.slots.append(key)
        self.ids.append(self.slots.index(key))
        self.soft.append(soft)
        self.faces.append(tuple(ids if self.side*positive>0 else ids[::-1]))
    def patch(self,points,key,d=1):
        a=len(self.verts)
        self.verts.extend(points)
        self.face(tuple(range(a,len(self.verts))),key,d)
    def loft(self,rings,wall,cap=None,d=1,soft=False,bottom=False):
        """Wall finish can be one name, one name per span, or a tuple of
        individual facet finishes per span for rolled and pressed stock."""
        n=len(rings[0])
        first=len(self.verts)
        for k,ring in enumerate(rings):
            a=len(self.verts)
            self.verts.extend(ring)
            if not k: continue
            mat=wall if isinstance(wall,str) else wall[k-1]
            for j in range(n):
                i=a+j
                p=a+(j+1)%n
                finish=mat[j] if isinstance(mat,tuple) else mat
                self.face((i-n,p-n,p,i),finish,d,soft)
        if cap:
            self.face(tuple(range(a,a+n)),cap,d)
        if bottom:
            self.face(tuple(range(first,first+n)),bottom,-d)
    def plate(self,x,y,w,l,z,d,h,key,r=0,bevel=.002,edge=None):
        # z is the base plane, h is signed only by d. Bottom is buried.
        b=min(h*.68,bevel,w*.20,l*.20)
        rings=[]
        for inset,dz in ((0.,-.002),(0.,h-b),(b,h)):
            rings.append([(u,v,z+d*dz) for u,v in rect(x,y,w-2*inset,l-2*inset,
                         max(.00001,r-inset) if r else 0,2)])
        self.loft(rings,(key,edge or key),key,d)
    def lid_screw(self,x,y,z,r,key):
        """Dished washer with a staked rim and a real screwdriver slot.
        Bright cut on one flank only. Some have been through more services."""
        r*=1.16
        az=self.rng.uniform(-pi/2,pi/2)
        wear=self.rng.random()
        cap='Cut steel' if wear<.47 else ('Annealed' if wear<.83 else 'Frame')
        rim='Buffed' if y<6.62 else ('Cold work' if wear>.45 else 'Cut steel')
        # A slightly proud, freshly dressed pair on #4. The roll on
        # the other seats has dulled under repeated removals. A shallow
        # crown on the two cheeks catches a little of the high blue.
        refit=(abs(x-44.773)<.002 and abs(y-6.445)<.002 or
               abs(x-45.134)<.002 and abs(y-6.586)<.002)
        if refit:
            rim='Reworked'
            cap='Rolled lip'
        # Spring washer, dark sealing recess, full base under the slot.
        rings=[]
        for size,h in ((1.,-.106),(.986,.023),(.92,.066),(.80,.074),
                       (.75,.021),(.708,.010),(.674,.030)):
            rings.append([(px,py,z+h*r) for px,py in circle(x,y,size*r,32,az)])
        self.loft(rings,('Channel',rim,'Cold work','Service','dark','Channel'),'dark')
        # Two segments with a burnished arris rolling off the head.
        for sign in (-1,1):
            rings=[]
            for size,slot,h in ((.669,.090,.024),(.678,.091,.096),
                                (.584,.095,.237),(.517,.096,.268),
                                (.437,.112,.278),(.378,.128,.279)):
                start=math.asin(slot/size)
                angles=[az+start+(pi-2*start)*j/14 for j in range(15)]
                tip=.076 if refit else (.038*wear-.024)
                rings.append([(x+sign*r*size*cos(a),y+sign*r*size*sin(a),
                               z+r*(h-tip*size*sin(a)*sign)) for a in angles])
            shoulder='Nickel' if sign>0 else ('Bushed end' if wear<.64 else 'Service')
            self.loft(rings,('Channel',rim,'Cut steel' if sign>0 else key,
                             shoulder,'Rolled lip' if refit else rim),cap)

    def bolt(self,x,y,z,d,r,key='Frame',close=False):
        if close:
            self.lid_screw(x,y,z,r,key)
            return
        rings=[]
        for size,h in ((1.,-.14),(.96,.054),(.68,.095)):
            rings.append([(u,v,z+d*h*r) for u,v in circle(x,y,size*r,9)])
        self.loft(rings,('Seal','Channel'),key,d)

    def make(self,col,name,mats):
        if not self.faces: return
        me=bpy.data.meshes.new('PODS_'+name)
        me.from_pydata([(x,self.side*y,z) for x,y,z in self.verts],[],self.faces)
        for k in self.slots: me.materials.append(mats[k])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.soft)
        me.update()
        ob=bpy.data.objects.new(me.name,me)
        col.objects.link(ob)
        ob.parent=base.jet()
        return ob


def shoulder_rails(b):
    """Fixed dark rubbing strakes flank the reverser, stopping just inside
    the elevon cut. Turn down the return before the free trailing edge."""
    for outward,y0 in ((-1,base.CTRL_SPANS[0][1]+.002),(1,base.CTRL_SPANS[1][0]-.002)):
        start,end=MOUNT+.002,base.TE(y0)-.038
        # Profile from the outboard upper edge inward, mm scale rolled corners.
        section=((.005,.0),(.067,.0),(.080,-.003),(.092,-.013),
                 (.10,-.039),(.10,-.104),(.023,-.17),(.003,-.13),(.0,-.03),(.0,-.007))
        rings=[]
        for x,drop in ((start,.004),(start+.04,0.),(45.25,0.),(45.254,0.),(45.31,0.),(46.29,.012),
                       (end-.14,.024),(end-.025,.046),(end,.056)):
            # The rail dies into the changing rectangular-to-round shell.
            # Its last rib is tucked down and inward, away from the control.
            t=max(0.,(x-46.29)/(end-46.29))
            rings.append([(x,y0-outward*(a+.013*t*t),
                           base.Z(x,y0,True)-.009+dz-drop-.135*t*t*(a/.10)) for a,dz in section])
        # Burnished inner return on the fixed rubbing strip, duller and
        # hotter where the rail turns down into the well.
        rail=('Frame','Rolled alloy','Annealed','Firewall','Channel',
              'Frame','Channel','Channel','Service','Cold work')
        # Narrow separation at the cover joint. The strip itself still
        # spans the entire fixed section, without a gap to the machinery.
        back=('Frame','Annealed','Frame')+rail[3:]
        join=('Baffle','Channel','Channel')+rail[3:]
        b.loft(rings,[rail,rail,join]+[back]*(len(rings)-4),
               'Channel',outward,bottom='Channel')
        # Thin seam on the hot side of the crown, quiet countersinks on top.
        for x in RAIL_SCREWS:
            drop=.012*max(0.,(x-45.31)/.98)
            y=y0-.037*outward
            z=base.Z(x,y0)-.009-drop
            b.bolt(x,y,z,1,.0125,'Service',close=(b.side==1 and outward==1))
    # Seat a dark web beneath each upper reverser at the wing cut.
    for y in DUCTS:
        z=pipe_z(y)+.7725
        rings=[]
        for x in (MOUNT-.006,MOUNT+.015,MOUNT+.055,MOUNT+.070):
            t=(x-MOUNT+.006)/.076
            rail=[]
            for dy,h in ((-.647,-.102),(.647,-.102),(.647,0),(.32,0),(0,0),(-.32,0),(-.647,0)):
                u=y+dy
                target=base.Z(MOUNT,u)-.011
                rail.append((x,u,target*(1.-t)+(z+.001)*t+h))
            rings.append(rail)
        b.loft(rings,'Service','Seal',bottom='Seal')
        # Closing flange. The forward edge of the frame is slightly under
        # the wing, with three lapped intercostal pads on the exposed slope.
        def slope(x,v):
            t=(x-MOUNT+.006)/.076
            return (base.Z(MOUNT,v)-.011)*(1.-t)+(z+.001)*t
        for q,(lo,hi) in enumerate(((-.620,-.31),(-.306,.138),(.143,.60))):
            rails=[]
            for dx,off in ((.033,-.002),(.034,.0006),(.038,.00185),(.061,.0017),(.065,-.001)):
                x=MOUNT+dx
                chamfer=max(abs(dx-.049)-.011,0.)
                rails.append([(x,y+u,slope(x,y+u)+off) for u in
                              (lo+chamfer,lo*.75+hi*.25,(lo+hi)*.5,lo*.25+hi*.75,hi-chamfer)])
            for j,(aa,cc) in enumerate(zip(rails,rails[1:])):
                for r in range(len(aa)-1):
                    b.patch([aa[r],cc[r],cc[r+1],aa[r+1]],
                            'Cold work' if j!=2 else ('Service' if q==1 else 'Rolled alloy'))
            # Two flush heads on the lapped pad, beds matched to the ramp.
            if b.side>0 and y>DIVIDER and q==2:
                for u in (lo+.045,hi-.036):
                    yc=y+u
                    rings=[]
                    for r,h in ((.0085,.0012),(.0082,.0021),(.0071,.00236),
                                (.0064,.00201),(.0061,.0027)):
                        rings.append([(x,v,slope(x,v)+h) for x,v in circle(MOUNT+.049,yc,r,16)])
                    b.loft(rings,('Channel','Cut steel','dark','Cold work'),'Service')


def guide_rib(b,a,z,i,d):
    """Raised pressed shroud. The fold rolls into the cover at the aft end,
    leaving just the chamfer on the remaining lip visible from the fin."""
    section=((-.027,-.003),(.080,-.003),(.076,.001),(.067,.002),
             (.032,.019),(.027,.021),(.023,.024),(.018,.025),
             (-.016,.025),(-.020,.0246),(-.022,.0233),(-.024,.021),(-.025,.017))
    rings=[]
    rise=GUIDE_HEIGHT[d]/.025
    for x,t,h in ((44.751,.27,.02),(44.754,.31,.55),(44.758,.4,.96),
                  (44.766,.53,1.),(44.789,1.,1.),(45.111,1.,1.),
                  (45.18,.29,1.),(45.185,.23,.981),(45.189,.18,.924),
                  (45.193,.16,.795),(45.197,.14,.548),(45.20,.11,.293),
                  (45.202,.085,.119),(45.205,.07,.03)):
        # Keep the feet below the plate. Contract their span just as the
        # nose rolls over so no tongue sticks out beyond the pressed rim.
        width=.80+.20*h
        if d>0:
            width*=1.025+.16*max(0.,1.-abs(x-44.81)/.16)
        rings.append([(x,a+i*(min(dy,.027)+max(0.,dy-.027)*t)*width,
                       z+d*(dz*h*rise if dz>0 else dz)) for dy,dz in section])
    finish='Bearing' if d>0 else 'Service'
    wall=[finish]*(len(rings)-1)
    wall[9:11]=['Buffed','Frame']
    if d>0:
        # The folds retain heat tint on the sides, with a lighter flat on the
        # worked crown. Contact with tools burns through at the top radius.
        pattern=('Channel','Service','Service','Bearing','Cold work','Cold work',
                 'Cut steel','Rolled alloy','Cut steel','Cold work','Annealed',
                 'Service','Frame')
        wall=[pattern]*(len(rings)-1)
        wall[8:11]=[pattern[:5]+('Cold work',)*5+pattern[10:]]*3
    b.loft(rings,wall,'Channel',i*d,bottom='Channel')


def reverser_covers(b):
    """Rolled heat shields, two folded guides per cover. The first service
    hatch at the outer top of #4 is the only near detail the fin can see."""
    for y in DUCTS:
        zc=pipe_z(y)
        for d in (-1,1):
            z=zc+d*(.739+.042+.0145)
            close=d>0 and y>DIVIDER and b.side>0
            # Grey phenolic seam at the foot of the raised lid.
            z0=zc+d*.7725
            b.plate(44.973,y,.551,1.174,z0,d,.006,'Seal',r=.014)
            if d>0:
                # Pressed return around cover. Dark seal at the edge of the
                # countersink. A narrow shoulder picks up the raking sky.
                rings=[]
                for t,dh in ((0.,-.0012),(.0014,.0016),(.0046,.00245),
                             (.009,.0025),(.013,.00072),(.017,.0005),(.019,-.0009)):
                    rings.append([(u,v,z+dh) for u,v in rect(44.972,y,
                                  .510-2*t,1.13-2*t,.038-t,n=7)])
                b.loft(rings,('Channel','Cold work','Rolled alloy','Service','Seal','Service'))
                # Interrupted relief down the outboard side. The lip is
                # turned over rather than a freestanding black marking.
                for pos in (-1,1):
                    a=y+pos*.512
                    rings=[]
                    cross=((-.016,-.002),(.009,-.002),(.009,.0015),(.005,.0016),
                           (.004,.0032),(.003,.0052),(.001,.0056),(-.002,.0056),
                           (-.006,.0039),(-.015,.0012))
                    for x,t in ((44.798,.18),(44.816,1.),(45.12,1.),(45.146,.17)):
                        rings.append([(x,a+pos*dy*t,z+dh*t) for dy,dh in cross])
                    b.loft(rings,'Rolled alloy','Service',pos,bottom='Service')
            for i in GUIDES:
                a=y+i*.286
                # The shared tie bar remains in the middle of the folded
                # channel. A tool-burnished sloping lip on its outer side.
                guide_rib(b,a,z,i,d)
                for x in (44.81,45.134):
                    b.bolt(x,a,z+d*GUIDE_HEIGHT[d],d,.011,'Annealed',close)
            # A narrow closure inset on the underside.
            if d<0:
                for pos in (-1,1):
                    b.plate(44.976,y+pos*.511,.351,.011,z,d,.0021,'Baffle')
            for dx,dy in LID_SCREWS:
                b.bolt(44.972+dx,y+dy,z,d,.013,'Frame',close)
            # Box rim ahead of vanes. The corners have more metal than the throat.
            for pos in (-1,1):
                b.plate(45.821,y+pos*.583,.993,.064,z0,d,.057,'Frame',r=.011,
                        bevel=.006,edge='Service')
            for x in (45.319,46.325):
                b.plate(x,y,.064,1.228,z0,d,.054,'Service',r=.009,bevel=.006)
            for a in (-1,1):
                for x in (45.39,46.244):
                    b.bolt(x,y+a*.583,z0+d*.057,d,.012,'Frame',close)


def throat_seats(b):
    """Return the tops of the bars into the square perimeter box. The
    transverse vane rests on a curved flange in each cell. The upper
    cassette on #4 has the exposed strap, sockets and rounded blade ends."""
    for y in DUCTS:
        zc=pipe_z(y)
        k=engine_no(b.side,y)
        for d in (-1,1):
            near=(k==4 and d>0)
            if d>0 and not near: continue
            # Upswept channel behind the leading edge of each directing
            # vane. A dark bridge remains visible through the slot behind it.
            for i in VANES:
                x=45.822+.100*i
                # Curved heel facing the aft wall of the preceding
                # vane. Two radii lift the centre into the diffuse sky.
                # The steep return tucks into the existing inclined face.
                dye='Turn' if (i+k)%4 else 'Flame plate'
                liner='Flame plate' if near and i in (-3,-1,0,3) else 'Turn'
                if near and i==2: liner='Baffle'
                section=((-68,803),(-62,823),(-56,832),(-51,836),
                         (-46,837),(-37,836),(-24,833.5),(-18,833.5),
                         (-11,838),(-6,843),(6,853),(17,860),(22,860),
                         (1,827),(-18,818),(-29,803))
                span=18 if near else 4
                rings=[]
                for n in range(span+1):
                    t=2.*n/span-1.
                    warp,sag=thermal_set(i,t) if near else (0.,0.)
                    wave=.0013*cos(i+3.*t)+(.00078 if k==4 else -.0012)
                    rings.append([(x+.001*u+warp,y+t*.541,
                                  zc+d*(.001*h+sag+wave*min(1.,abs(u)/35.)))
                                  for u,h in section])
                finish=('Duct','Rib','Inner shoe',dye,liner,liner,'Flame plate',
                        'Rib','Duct','Baffle','Baffle','Duct','Baffle','Duct','Duct','Duct')
                b.loft(rings,[finish]*span,'Duct',d,bottom='Duct')
            # Turn up all four lips. Machine the channels to slightly
            # different widths on the long and short sides.
            for s in (-1,1):
                p=((.520,.801),(.551,.797),(.561,.829),(.553,.833),(.550,.847),
                   (.546,.855),(.543,.856),(.538,.856),(.535,.854),(.532,.826))
                rings=[]
                for u,h in ((-.473,-.008),(-.453,0.),(.453,0.),(.474,-.006)):
                    rings.append([(45.822+u,y+a*s,zc+d*(v+h)) for a,v in p])
                lip=('Duct','Baffle','Frame','Rib','Baffle','Drawn edge',
                     'Rib','Baffle','Duct','Duct')
                b.loft(rings,[lip]*3,'Duct',s*d,bottom='Duct')
                p=((.442,.797),(.479,.797),(.478,.827),(.475,.833),
                   (.473,.844),(.469,.85),(.462,.853),(.456,.852),(.453,.847),(.450,.825))
                rings=[]
                for u,h in ((-.541,-.004),(-.518,0.),(.518,0.),(.541,-.004)):
                    rings.append([(45.822+s*a,y+u,zc+d*(v+h)) for a,v in p])
                b.loft(rings,[lip]*3,'Duct',-s*d,bottom='Duct')
            if not near: continue
            # Shoes on the fins where they meet the exposed outboard rail.
            for i in VANES:
                x=45.822+.10*i
                rings=[]
                for v,t in ((.507,.0),(.529,.26),(.541,.65),(.548,1.),(.564,1.)):
                    h=.859-.029*t**3
                    w=.012+.004*t
                    shape=((-w,.822),(w,.822),(w,h-.007),(w-.002,h-.002),
                           (w-.005,h),(-w+.005,h),(-w+.002,h-.002),(-w,h-.007))
                    rings.append([(x+.023+u-.005*t,y+v,zc+dz) for u,dz in shape])
                lip='Service' if i in (-1,2) else 'Rib'
                b.loft(rings,[('Baffle','Baffle',lip,'Annealed',lip,'Drawn edge',
                                     'Service','Baffle')]*4,'Rib',-1,bottom='Rib')
            # A row of staked pins in the free flange, clear
            # of the large end locks and the thermal expansion joint.
            for i in range(-4,4):
                x=45.877+.0991*i+b.rng.uniform(-.00063,.00071)
                v=y+.588+b.rng.uniform(-.001,.001)
                z=zc+.8295
                r=.0095 if i in (-4,3) else .0082
                turn=b.rng.uniform(-pi,pi)
                rings=[[(a,c,z+h) for a,c in circle(x,v,r*w,16,turn)]
                       for w,h in ((1.,-.001),(.993,.0006),(.84,.0016),
                                   (.76,.0016),(.63,.0004),(.57,.0013))]
                b.loft(rings,('Duct','Drawn edge','Service','Channel','Baffle'),
                       'Annealed' if i in (0,1,3) else 'Service')
            for j in (-3,-2,-1,0,1,2,3):
                b.bolt(45.312,y+.151*j,zc+.8265,1,.0097 if j%3 else .0118,
                       'Annealed' if j in (-3,2) else 'Frame',close=True)


def keeper(b):
    """A folded retainer along the edge of the upper stiffener. The lock
    washers constrain its ends. The free 9 mm roll faces the blue sky."""
    y=DUCTS[1]+.286
    z=pipe_z(DUCTS[1])+.7955+GUIDE_HEIGHT[1]
    rings=[]
    n=44
    for j in range(n+1):
        t=j/n
        x=44.818+t*.309
        end=min(1.,t*13.,(1-t)*13.)
        s=.48+.52*end
        h=.00082+.00016*sin(9*t)
        q=.00021*cos(8*t)+.00018*cos(27*t+.29)
        # Dark metal beneath, softly rolled edges on the exposed side.
        section=((-7,-2.7),(7,-3.1),(6.4,.21),(5.8,.76),(4.4,1.08),
                 (-4.3,1.31),(-5.6,1.24),(-6.6,.83))
        rings.append([(x,y+.0141+s*v*.001+q,
                       z+(.001*dz+h)*s-.00014+.000085*sin(7*t)) for v,dz in section])
    edge=('Channel','Bushed end','Nickel','Bushed end','Rolled lip','Nickel',
          'Bushed end','Rib')
    skin=[]
    for j in range(n):
        top=edge
        if j in (0,1,2,10,11,14,26,33,38,42,43):
            top=edge[:4]+('Nickel',)+edge[5:]
        skin.append(top)
    b.loft(rings,skin,'Rib',bottom='Rib')


def spring_load(ob):
    """Tiny pressure change on the folded metal. Keys affect only the
    very edge of the sprung strip. It picks up the real reflected sky.
    Alternating bending and twist keep the screwed ends fixed."""
    ob.shape_key_add(name='PODS_Rest')
    ob.data.shape_keys.name='PODS_Hot retainer'
    for label,antisymmetric,keys in (
        ('PODS_Load',False,((-26,-.49),(3,-.27),(21,.19),(42,.55),(59,.39),
                             (84,-.28),(108,-.57),(150,.13),(187,.51),(216,.08))),
        ('PODS_Twist',True,((-24,.25),(6,.73),(26,.55),(49,-.24),
                             (69,-.64),(99,-.30),(125,.31),(177,.59),(216,-.31)))):
        k=ob.shape_key_add(name=label)
        k.slider_min=-1.
        for i,p in enumerate(k.data):
            x,y,z=p.co
            u=(x-44.818)/.309
            # Displacement inwards at the outer turn, outwards on the
            # inner part. About six tenths of a millimetre at full load.
            w=sin(pi*u)*(1.6*cos(pi*u) if antisymmetric else 1.)
            p.co.z-=w*(y-DUCTS[1]-.3001)*.153
        for f,v in keys:
            k.value=v
            k.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name='PODS_Fold load'


def divider_return(b):
    """Small folded fairing between upper cassettes. The two outer
    feet are trapped under the existing flanges. Leave the sliding
    joint inboard. Keep above the recessed light stop at x 44.64."""
    y=DIVIDER
    profile=((-57,-6),(-56,-1.5),(-52,0),(-41,0),(-39,-.7),(-37,-1.6),
             (-35,-1.6),(-32,.2),(22,.2),(30,1.1),(44,1.1),
             (49,.4),(52,-1.2),(54,-5),(57,-10),(57,-21),(-57,-21))
    # The drop into the step is deliberate. No collision with the two
    # moving elevons, whose ends are more than a metre to either side.
    rings=[]
    for u,h in ((.001,-.686),(.004,-.68),(.013,-.679),
                (.031,-.682),(.038,-.687),(.044,-.699),
                (.053,-.724),(.064,-.740),(.077,-.746),
                (.109,-.750),(.128,-.754),(.138,-.756)):
        # Different heights of no. 3 and no. 4 are taken up by a twist
        # at the aft shoulder of the fillet.
        dp=max(0.,min(1.,(u-.039)/.026))
        rings.append([(MOUNT+u,y+.001*v,h+.001*(t if t>0. else t*(.60+.4*dp))-.00037*dp*v)
                      for v,t in profile])
    p=('Baffle','Rib','Service','Nickel rim','Baffle','Duct','Baffle','Service',
       'Bushed end','Frame','Nickel','Rib','Duct','Duct','Channel','Duct','Baffle')
    # Top goes from inboard to outboard as x increases. Fold under
    # at the end so the tongue breaks cleanly over the sliding base.
    rings.append([(x+.003,v,z-.0025) for x,v,z in rings[-1]])
    rings.append([(x+.001,v,z-.013) for x,v,z in rings[-1]])
    b.loft(rings,[p]*(len(rings)-1),'Duct',-1,bottom='Duct')
    # The inset under the short tongue reaches the sidewalls beyond
    # the end of the dark stop. Let it die down between the casings.
    lip=[]
    for u,z in ((.049,-.750),(.069,-.755),(.121,-.767),(.208,-.772)):
        lip.append([(MOUNT+u,y+v,z+h-.32*v) for v,h in
                    ((-.059,-.077),(.058,-.077),(.058,.002),(.04,.003),
                     (.012,.002),(.009,-.001),(-.016,-.001),(-.021,.003),(-.059,.002))])
    b.loft(lip,[('Duct','Duct','Rib','Channel','Baffle','Duct','Channel','Baffle','Duct')]*3,
           'Baffle',bottom='Channel')
    # One turned head on the fixed ledge.
    rings=[]
    for r,h in ((.009,-.001),(.0088,.0007),(.0079,.0013),(.006,.0019)):
        rings.append([(x,v,-.6788+h-.1667*(x-MOUNT-.013))
                      for x,v in circle(MOUNT+.021,y+.007,r,18)])
    b.loft(rings,('Seal','Nickel','Baffle'),'Duct')


def top_fittings(b):
    """Pressed ends on the two reinforcement ribs. The coincident
    sloping faces of the folds are joined by short spot welded hems."""
    divider_return(b)
    y0=DUCTS[1]
    z0=pipe_z(y0)+.7955
    for i in (-1,1):
        y=y0+i*.286
        # A pressed foot runs part way along the lee of each guide,
        # disappearing into the return under a rolled corner.
        rings=[]
        section=((-38,-2),(-24,-2),(-24,9),(-25,6),(-26.8,3.8),
                 (-29.5,2.6),(-35.5,2.4),(-37.6,1.6))
        for x,s in ((44.753,.09),(44.758,.38),(44.771,.84),(44.786,1.),
                    (44.875,.99),(44.986,1.),(45.074,.94),(45.119,.81),
                    (45.138,.56),(45.15,.18)):
            rings.append([(x,y+i*(v*.001),z0+h*.001*s) for v,h in section])
        p=('Duct','Bushed end','Annealed','Bushed end','Nickel','Rib',
           'Drawn edge','Baffle')
        b.loft(rings,[p]*(len(rings)-1),'Service',i,bottom='Service')
        for u in (44.793,44.899,45.075):
            # Flush spot weld with a heat affected zone, not a rivet.
            rings=[]
            v=y-i*.032
            for r,h in ((.0045,.00155),(.0041,.0027),(.0034,.00285),(.0027,.00248)):
                rings.append([(a,c,z0+h) for a,c in circle(u,v,r,13)])
            b.loft(rings,('Baffle','Annealed','Nickel'),'Bushed end')
    # Two small broken witness dabs over a screw and its fixed seat.
    # The oxide paint is dull and almost lost in shadow.
    for x,y,r,a in ((44.773,6.445,.0151,-.78),(45.134,6.586,.01276,2.34)):
        z=z0+(GUIDE_HEIGHT[1] if y==6.586 else 0.)
        for u0,u1,t,h in ((.85,.96,.114,.089),(1.01,1.47,.133,.025)):
            p=[]
            for dx,dy in ((u0,-t),(u1,-t*.68),(u1+.02,t),(u0,t*.61)):
                p.append((x+r*(dx*cos(a)-dy*sin(a)),y+r*(dx*sin(a)+dy*cos(a)),z+h*r))
            b.patch(p,'Torque mark')


def interp(x,stations):
    for (a,z0),(b,z1) in zip(stations,stations[1:]):
        if a<=x<=b: return z0+(x-a)/(b-a)*(z1-z0)
    return stations[0 if x<stations[0][0] else -1][1]


def underside(x):
    if x<39.452:
        return interp(x,((36.54,-2.239),(37.255,-2.30),(39.55,-2.27)))
    return interp(x,FLATS)


def door_skin(x):
    return -2.346+.013*(x-38.399)/1.077


def flush_ring(b,x,y,fn,r,cap,bright='Frame',key=True):
    # A shallow rolled seat following the underside slope. Last ring leaves
    # a slight hollow with a dull close-fitting closure at its centre.
    profile=((1.,-.001),(.954,.0016),(.901,.0063),(.82,.0067),(.766,.0016),(.70,.0023))
    if cap=='PODS':
        # Painted plug, rolled retaining ring, slotted end of the pin. Keep
        # the centre pale so it cannot read as a hole into the intake.
        profile=((1.,-.001),(.957,.0011),(.874,.0064),(.812,.0065),
                 (.757,.0023),(.688,.0023),(.671,.0029))
    if bright=='Lips':
        profile=((1.,-.001),(.987,.0017),(.905,.0028),(.833,.0104),
                 (.774,.0118),(.748,.0096),(.708,.0026))
    # The four collars are in different states of polish. A softer inner
    # rim on #3 breaks up the two otherwise identical reflections.
    n=36 if bright=='Lips' else 24
    phase=b.rng.uniform(-.085,.085)
    rings=[]
    for size,h in profile:
        rings.append([(u,v,fn(u)-h) for u,v in circle(x,y,r*size,n,phase)])
    finish=('Seal',bright,'Service','dark','Channel')
    if cap=='PODS':
        finish=('Seal','Bearing','Service','dark','Channel','Frame')
    if bright=='Lips':
        metal='Gland' if abs(y)>DIVIDER else 'Sensor'
        finish=('Seal','Frame',metal,'alloy','Service','Channel')
    b.loft(rings,finish,cap,-1)
    if key:
        # Short turned key on the plug with a contrasting tool recess.
        a=b.rng.uniform(-1.2,1.2)
        for s,h,m in ((.32,.0032,'Annealed'),(.23,.0039,'dark')):
            pts=[(x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a))
                 for u,v in rect(0,0,2*s*r,.54*s*r,s*r*.15,2)]
            b.patch([(u,v,fn(u)-h) for u,v in pts],m,-1)


def chase(b,a,c,w,fn,key,off=.001):
    """Fine paint/join on a smooth face. Never bridge a change in slope."""
    dx,dy=c[0]-a[0],c[1]-a[1]
    k=w*.5/math.hypot(dx,dy)
    pts=[(x-s*dy*k,y+s*dx*k) for (x,y),s in ((a,-1),(c,-1),(c,1),(a,1))]
    b.patch([(x,y,fn(x)-off) for x,y in pts],key,-1)


def sill(b,y):
    """Roll the stainless wrap under the bottom of the inlet. The forward
    radius sees the horizon. The flat behind has been dressed back to a
    satin finish, with the heel of the strip tucked into the painted tray."""
    section=((36.514,-2.220),(36.514,-2.229),(36.516,-2.234),
             (36.519,-2.2373),(36.529,-2.24565),(36.536,-2.247),
             (36.548,-2.2474),(36.630,-2.2538),(36.644,-2.2542),
             (36.649,-2.253),(36.651,-2.250),(36.660,-2.2499),
             (36.665,-2.2457),(36.657,-2.218),(36.529,-2.192))
    roll=('Frame','Gland','Lips','Gland','Frame','Gland','Cut steel',
          'Bearing','Lips','Frame','Channel','Annealed','Frame','Frame','Frame')
    s=1 if engine_no(b.side,y) in (1,4) else -1
    rubbed=roll[:3]+('Buffed',)+roll[4:]
    rings=[]
    for a,rise in ((.651,.002),(.604,.00035),(.462,.00017),(.13,0.),
                   (-.19,-.00029),(-.49,.00022),(-.607,.00037),(-.651,.002)):
        rings.append([(x,y+a,z+rise*max(0.,1.-abs(x-36.519)/.012))
                      for x,z in section])
    walls=['Service']+[roll]*(len(rings)-3)+['Frame']
    walls[1 if s>0 else -2]=rubbed
    b.loft(rings,walls,'Service',bottom='Service')
    # Lightly dished countersinks at each end and either side of midspan.
    def plane(x):
        return -2.2474-(x-36.548)*.0064/.082
    for a in SILL_FIXINGS:
        rings=[[(x,v,plane(x)-h) for x,v in circle(36.602,y+a,r)]
               for r,h in ((.012,-.0009),(.011,.0005),(.008,.0006),(.007,.001))]
        b.loft(rings,('Frame','Channel','Annealed'),'Frame',-1)
    # The exposed end is more worn. Use its own swept facet at each corner.
    a=y+s*.616
    n=b.rng.uniform(.118,.224)
    pts=((36.549,a),(36.599,a),(36.593,a-s*n*.07),(36.571,a-s*n*.35),
         (36.562,a-s*n),(36.551,a-s*n*.87))
    b.patch([(x,v,plane(x)-.00055) for x,v in pts],'Edge',s)


def ramp_guides(b,y,fn):
    """Pair of shallow channels in the throat. The small dark oval on
    the ramp belongs to the shared model. Fit its recessed seating rim."""
    for s in (-1,1):
        section=((-.017,-.001),(-.012,.003),(-.008,.009),
                 (-.004,.011),(.006,.010),(.013,.003),(.014,-.007))
        rings=[]
        for x,t in ((35.232,.3),(35.288,1.),(36.034,1.),(36.291,.83),(36.444,.22)):
            rings.append([(x,y+s*(.585+u),fn(x)-h*t) for u,h in section])
        b.loft(rings,('Baffle','Service','Frame','Baffle'),'Channel',s,bottom='Channel')
    rings=[]
    for dr,h in ((.015,-.001),(.011,.0015),(.006,.004),(.002,.004),(-.001,.002)):
        ring=[]
        for u,v in circle(0.,0.,1.,20):
            x=36.22+(.061+dr)*u
            ring.append((x,y-.29+(.033+dr)*v,fn(x)-h))
        rings.append(ring)
    b.loft(rings,('Service','Annealed','Frame','Channel'),d=-1)


def inlet_lips(b):
    for y in DUCTS:
        sill(b,y)
        # A line at the articulation of the compression ramp, with narrow
        # guide rails and the dark land immediately behind its face.
        ramp=lambda x:-1.104-.578*(x-35.20)/1.27
        ramp_guides(b,y,ramp)
        chase(b,(36.426,y-.61),(36.426,y+.61),.024,ramp,'Baffle')
        chase(b,(35.238,y-.61),(35.238,y+.61),.009,ramp,'Seal')
        # The throat is *above* the bottom floor at this camera angle.
        # A knife seam in the lower tray and tangential bands on its sides.
        chase(b,(37.259,y-.641),(37.259,y+.641),.011,underside,'Frame',.0014)
        for s in (-1,1):
            v=y+.588*s
            chase(b,(36.676,v),(37.251,v),.008,underside,'Frame')
            chase(b,(37.26,v),(38.34,v),.009,underside,'Frame')
            for x in TRAY_RIVETS:
                b.bolt(x,v+s*.034,underside(x),-1,.0115,'alloy')
        flush_ring(b,37.864,y-.373*b.side,underside,.062,'PODS')
    # A small rectangular vent on the outer removable cheek. The original
    # side-view photograph resolves the dark mouth and the baffle divisions.
    z=-1.629
    x=38.122
    y=OUTER_WALL
    def side_plate(u,v,w,l,h,r,colour,wall):
        rings=[[(a,y+t,c) for a,c in rect(u,v,w-2*s,l-2*s,r-s,3)]
               for s,t in ((0.,h-.005),(0.,h-.001),(.0008,h))]
        b.loft(rings,wall,colour,-1)
    side_plate(x,z,.435,.309,.003,.023,'Service','Frame')
    side_plate(x,z,.376,.264,.004,.012,'dark','Seal')
    for dx in (-.133,-.067,.0,.067,.133):
        side_plate(x+dx,z,.012,.258,.008,.003,'Frame','Channel')
    for dz in (-.07,.0,.07):
        side_plate(x,z+dz,.377,.013,.009,.003,'Frame','Channel')
    # The divider is continuous across the two adjacent throats, with a
    # dark joint in the middle and a taper back to the closed doors.
    lo=[(36.60,-2.245),(37.255,-2.3),(37.45,-2.302),(38.374,-2.2877)]
    rings=[]
    for x,h in lo:
        rings.append([(x,DIVIDER+u,h+v) for u,v in
                     ((-.039,.043),(-.039,.001),(-.029,-.009),(-.021,-.011),
                      (.020,-.011),(.028,-.009),(.037,.001),(.037,.043))])
    b.loft(rings,('Service','Firewall','Baffle'),'Seal',bottom='Service')


def aux_closures(b):
    """No low-speed scoop in cruise. Recessed jambs, piano hinges and seals."""
    for y in DUCTS:
        # Dark bar behind the door is in the stock model. Its visible
        # border is a rubber strip with a partly polished frame.
        for s in (-1,1):
            v=y+s*.574
            b.plate(38.938,v,.992,.015,-2.313,-1,.006,'Service',bevel=.002)
            v=y+s*.513
            for x in (38.456,38.603,39.171,39.32):
                b.bolt(x,v,door_skin(x),-1,.0125,'Frame')
            # Split bearings on the hinge tube that is already modelled.
            v=y+s*.382
            for offset,w in HINGE_KNUCKLES:
                section=[(.024*cos(tau*j/14),.019*sin(tau*j/14)) for j in range(14)]
                rings=[]
                for t,scale in ((.5,.85),(.427,1.),(-.427,1.),(-.5,.85)):
                    rings.append([(39.41+u*scale,v+offset+t*w,-2.347+q*scale)
                                  for u,q in section])
                b.loft(rings,('Frame','Service' if offset else 'Annealed','Frame'),
                       'Channel',bottom='Channel')
            b.plate(39.363,v,.092,.102,door_skin(39.363),-1,.006,'Frame',r=.013)
        chase(b,(38.414,y-.514),(38.414,y+.514),.022,door_skin,'alloy',.0015)
        for v in (-.41,-.34,.34,.41):
            b.bolt(38.448,y+v,door_skin(38.448),-1,.0108,'Service')
        # A folded flange on the door. Use the door pitch along its full
        # length and keep a strip of seal clear on each side of the fold.
        for s in (-1,1):
            v=y+s*.536
            section=((-.010,-.001),(-.007,.002),(.001,.003),(.005,.002),
                     (.008,-.001),(.015,-.013),(.017,-.016),(.02,-.017),
                     (.023,-.019),(.023,-.025),(-.010,-.025))
            rails=[]
            for x in (38.432,38.474,39.269,39.343):
                rails.append([(x,v+s*u,door_skin(x)-h) for u,h in section])
            lip='Bearing' if y>DIVIDER and s>0 else 'Baffle'
            b.loft(rails,('Service',lip,'Service'),
                   'Seal',s,bottom='Seal')
        # One unobtrusive reference line for the smooth braking face.
        chase(b,(39.258,y-.496),(39.258,y+.496),.006,door_skin,'seam')


def lock_site(x,k,s):
    """Slightly different lock backings on the two-handed access doors.
    Keep the striker inside the land and the hinge line common."""
    dx,dy={
        (1,0,1):(-.027,.004), (2,1,-1):(.019,.012),
        (3,1,1):(-.052,-.018), (3,0,-1):(-.038,.025),
        (4,0,1):(-.041,.012), (4,1,-1):(.020,.022)
    }.get((k,int(x>42.),s),(0.,0.))
    return x+dx,.31*s+dy


def safety_latch(b,x,v,k,s):
    """Recessed lift tab in a sprung frame. A turned-down end sits
    between the rims of the striker. Only the high edge polishes through."""
    z=underside(x)
    b.plate(x,v,.164,.071,z,-1,.0022,'Seal',r=.021,bevel=.001)
    b.plate(x,v,.145,.058,z-.002,-1,.0012,'Channel',r=.015,bevel=.0007)
    # Tight crown near the pivot. Slight hollow in the long face of the tab.
    raw=('Bearing','Frame','Cascade','Service')
    shoulder=raw[(k+(1 if s>0 else 0)+(2 if x>42 else 0))%4]
    drop={'Bearing':.0038,'Frame':.0030,'Cascade':.0023,'Service':.0026}[shoulder]
    section=((-1.,.0022),(-.95,.005),(-.71,.007),(-.56,.0074),(.59,.0074),
             (.70,.007),(.88,.007-drop),(.97,.0028),(1.,.0017))
    skin=('Channel','Frame','Service','Rolled alloy','Bearing',shoulder,
          shoulder,'Channel','Seal')
    rings=[]
    for offset,w,h in ((-.067,.014,.58),(-.062,.021,.92),(-.049,.022,1.),
                       (-.028,.022,1.),(.004,.018,.84),(.030,.019,.97),
                       (.039,.018,.97),(.046,.016,.37)):
        u=x+offset
        rings.append([(u,v+w*dy,underside(u)-h*t) for dy,t in section])
    b.loft(rings,[skin]*(len(rings)-2)+['Frame'],'Channel',bottom='Channel')
    b.bolt(x-.045,v,underside(x-.045)-.0074,-1,.0105,shoulder)
    b.plate(x+.058,v,.018,.042,z-.0031,-1,.0021,'Frame',r=.005,edge=shoulder)


def service_bays(b):
    """Broken runs of service openings, latches and drain positions.
    Look_underside_plan has the four light dots offset to the same hand."""
    for y in DUCTS:
        k=engine_no(b.side,y)
        v=y+.321*b.side
        cap=('Annealed','Cut steel','Rolled alloy','Cut steel')[k-1]
        flush_ring(b,40.54,v,underside,.102,cap,'Lips')
        for a in (pi/4,pi*.75,pi*1.25,pi*1.75):
            x=40.54+.087*cos(a)
            b.bolt(x,v+.087*sin(a),underside(x)-.0037,-1,.009,'Channel')
        # Secondary, less reflective closure on the longer aft door.
        flush_ring(b,42.472,y-.215*b.side,underside,.081,'Annealed' if k in (1,3) else 'Dressed Ti',
                   'Bearing' if k in (2,4) else 'Firewall')
        for s in (-1,1):
            # Line breaks at the transverse service boundaries.
            v=y+.438*s
            for xa,xb in ((40.376,41.905),(41.991,43.929)):
                chase(b,(xa,v),(xb,v),.012,underside,'Channel')
                for x in (xa+.052,xa+.21,xb-.238,xb-.052):
                    b.bolt(x,v+s*.031,underside(x),-1,.014,'Frame')
            # Safety fasteners sit in the wide land around the forward collar.
            for x in (39.724,40.218):
                for dy in (.203,.471):
                    b.bolt(x,y+s*dy,underside(x),-1,.0145,'Annealed')
            # Recessed locks. The cross seam and the hinge openings are dark,
            # one catches on each side when the strip passes the shoulder.
            for x in HATCH_LOCKS:
                at,off=lock_site(x,k,s)
                safety_latch(b,at,y+off,k,s)
        # One of the outlets has had its quarter-turn fastener changed.
        b.bolt(41.13,y-.314*b.side,underside(41.13),-1,.024,'Edge' if k==2 else 'Frame')
        for j in (-1,1):
            chase(b,(44.024,y+j*.401),(44.518,y+j*.401),.014,underside,'Baffle')
        # Three of the four bolted transverse joints are interrupted by a drain.
        if k in DRAINS:
            x=41.943
            v=y+b.side*DRAINS[k]
            z=underside(x)
            b.plate(x,v,.141,.103,z,-1,.004,'Service',r=.022)
            b.plate(x+.02,v,.067,.053,z-.0038,-1,.002,'dark',r=.016)
            b.plate(x-.008,v,.027,.072,z-.005,-1,.006,'Frame',r=.006)
            for s in (-1,1):
                b.bolt(x-.04,v+.028*s,z-.004,-1,.009,'Frame')


def fixed_head(b,x,y,fn,r=.009,mat='Frame',mount=0.):
    """Flush dark countersink and a little burnished nickel on the
    perimeter. Spread the cuts on the head according to service wear."""
    phase=b.rng.uniform(-pi,pi)
    rings=[]
    for s,h in ((1.,-.001),(.95,.00043),(.77,.00065),(.63,.0013)):
        rings.append([(a,c,fn(a)-h-mount) for a,c in circle(x,y,r*s,9,phase)])
    bright=b.rng.choice(('Cold work','Service','Bushed end','Annealed','Bearing'))
    b.loft(rings,('Channel','Dust seal',bright),mat,-1)


def sloping_patch(b,x,y,fn,w,l,r,h,face,outer):
    """A stamping nested in the skin, rolled lip worn back on one side."""
    rings=[]
    for inset,z in ((0.,-.001),(.002,.0008),(.006,.0021),
                    (.011,.0024),(.015,.0013),(.019,h)):
        rings.append([(a,c,fn(a)-z) for a,c in
                      rect(x,y,w-2*inset,l-2*inset,r-inset,4)])
    b.loft(rings,('Dust seal',outer,'Nickel rim','Channel','Rib'),face,-1)


def u_joint(b,x,y,s,length,fn,metal):
    # Fold down towards the forward heel rather than floating a cylinder
    # in front of the locks. A step of 0.9 mm remains visible at each end.
    profile=((-8,-1),(-7,.3),(-3,1.),(-2,1.8),(4,1.85),(6,1.47),(8,-1))
    rings=[]
    for d,h in ((-.5,.15),(-.48,.73),(-.453,1.),(.28,.99),(.45,.84),(.50,.22)):
        a=x+d*length
        rings.append([(a,y+s*.001*v,fn(a)-t*h*.001) for v,t in profile])
    finish=('Dust seal','Frame',metal,'Service','Rib','Channel','Seal')
    b.loft(rings,[finish]*5,'Frame',-s,bottom='Channel')


def drain_fairing(b,x,y,k):
    """Fair the forward face of the drain fitting. Leave the little
    rear opening dark. The grime trace in the atlas starts at this lip."""
    rings=[]
    section=((-1.,-.002),(-.96,.001),(-.77,.009),(-.52,.015),
             (-.32,.016),(.48,.016),(.71,.012),(.91,.004),(1.,-.002))
    for a,w,h in ((-.063,.012,.13),(-.046,.027,.28),(-.020,.033,.65),
                  (.005,.034,1.),(.021,.033,.97),(.038,.030,.86)):
        u=x+a
        rings.append([(u,y+w*v,underside(u)-.004-(t*h if t>0 else t)) for v,t in section])
    end='Cadmium' if k==4 else 'Annealed'
    p=('Baffle','Rib','Bushed end',end,'Service','Nickel rim','Rib','Baffle','Seal')
    b.loft(rings,[p]*5,'dark',-1,bottom='Seal')
    b.plate(x+.045,y,.017,.047,underside(x+.045)-.005,-1,.002,'Duct',r=.006)


def panel_hardware(b):
    """Service details for the long lens. Pairs of fixing holes on
    removable sections. No grid of drawn-on rivets across the broad flats."""
    for y in DUCTS:
        k=engine_no(b.side,y)
        sgn=1 if y>DIVIDER else -1
        if k in DRAINS:
            drain_fairing(b,41.943,y+b.side*DRAINS[k],k)
        if b.side<0: continue
        # Fastening patterns follow the structure. One bay is unpainted
        # after replacement. Another has new quarter turns at the rear.
        for s in (-1,1):
            for x0,x1 in ((40.376,41.905),(41.991,43.929)):
                length=x1-x0
                for t in (.25,.305,.493,.666,.732):
                    a=x0+length*t+b.rng.uniform(-.0007,.0007)
                    v=y+s*(.469+b.rng.uniform(-.0006,.0006))
                    fixed_head(b,a,v,underside,.0106,'Service')
                # Rolled land adjacent to the factory joint. Interrupt
                # it where the hinge pin can be knocked clear.
                u_joint(b,x0+.34*length,y+s*.451,s,.54*length,underside,'Bearing')
                u_joint(b,x0+.795*length,y+s*.451,s,.204*length,underside,'Bushed end')
            for x in (39.749,40.252,41.874,43.892,44.037):
                for t in (.095,.164,.367):
                    if x==39.749 and s==1: continue
                    a=x+b.rng.uniform(-.002,.002)
                    v=y+s*t
                    finish=b.rng.choice(('Frame','Cadmium','Annealed','Baffle','Rib'))
                    fixed_head(b,a,v,underside,.011 if t==.367 else .009,finish)
        # A small shield at a service take-off, fitted to the two engines
        # on opposite sides. The full removable panels and their hinges
        # remain where they are on the parent mesh.
        if k==4:
            u,v,w,l=41.30,y+.149,.249,.158
            face='Inlay'
        else:
            u,v,w,l=41.43,y-.142,.212,.159
            face='Rib'
        sloping_patch(b,u,v,underside,w,l,.041,.0019,face,'Bushed end')
        for i in (-1,1):
            for j in (-1,1):
                fixed_head(b,u+i*(w*.5-.036),v+j*(l*.5-.031),underside,
                           .0104,'Frame',.002)
        # Recessed drive pin in a slotted oblong relief.
        b.plate(u,v,.084,.035,underside(u)-.0019,-1,.0017,'Channel',r=.014)
        b.plate(u-.012,v,.041,.024,underside(u)-.0033,-1,.0014,
                'Cadmium' if k==3 else 'Frame',r=.009)
        # Striker doublers behind the two outer latches have different
        # histories. A changed keeper gets a clean heel.
        for x in HATCH_LOCKS:
            at,off=lock_site(x,k,sgn)
            u,v=at-.11,y+off
            sloping_patch(b,u,v,underside,.112,.128,.027,.0013,
                          'Rib' if k==4 else 'Baffle','Service')
            for i in (-1,1):
                fixed_head(b,u-.018,v+.031*i,underside,.0098,'Frame',.0015)
        # Narrow retaining strips at the front of the floor and on each
        # closed door. Let the white enamel breathe between them.
        for s in (-1,1):
            for x in (36.75,37.12,37.324,37.53,37.84,38.155,38.22):
                fixed_head(b,x,y+s*.552,underside,.0086,'Service')
            for x in (38.553,38.732,38.843,39.103,39.203,39.272):
                fixed_head(b,x,y+s*.491,door_skin,.0085,'Frame')
            v=y+.462*s
            u_joint(b,38.863,v,s,.753,door_skin,'Duct')
            # Short lap around each heel with twin shouldered pivots.
            for x in (39.26,39.32):
                fixed_head(b,x,y+.377*s,door_skin,.014,'Bushed end')
        for i in (-1,1):
            fixed_head(b,37.31,y+.087*i,underside,.014,'Annealed')
            fixed_head(b,37.22,y+.087*i,underside,.011,'Baffle')
        for x in (36.751,38.304):
            for v in (-.425,-.218,.256,.374):
                fixed_head(b,x,y+v,underside,.0091,'Service')
        for i in (-1,1):
            v=y+.337*i
            u_joint(b,38.883,v,i,.54,door_skin,'Rib')
            # Staked striker land centred on each forward corner.
            for j in (-1,1):
                fixed_head(b,38.487,y+i*.368+.034*j,door_skin,.012,'Annealed')


def leaf_turns(b):
    """Burnished returns where the sliding leaves rub their neighbours.
    Shared leaves are faceted chords. Meet the chord under its surface,
    roll across the thickness and tuck under, leaving the hot gaps open."""
    for y in DUCTS:
        z=pipe_z(y)
        k=engine_no(b.side,y)
        for j in range(N_PETALS):
            # Keep corresponding lips a little different on all four pipes.
            rng=random.Random(SEED+100*k+j)
            phi=tau*j/N_PETALS
            dark=(k,j) in DIM
            for sign in (-1,1):
                edge=sign*pi/N_PETALS
                width=rng.uniform(.205,.30)
                # Chord across each half of the shared sheet, then rotate
                # into the actual bearing of this petal.
                def p(x,r,t,h):
                    u=.947-width*t
                    a=phi+edge*u
                    rho=r*cos(.4735*edge)/cos((u-.4735)*edge)+h
                    return (x,y+rho*cos(a),z+rho*sin(a))
                hard='Channel' if dark else rng.choice(('Service','Link','Annealed'))
                lip='Link' if dark else rng.choice(('Edge','Buffed','Annealed','Frame'))
                # The root is thicker, the aft tip beaten almost flat.
                section=((1.,-.001),(.75,.0031),(.51,.0078),(.36,.0081),
                         (.25,.0064),(.058,.001),(-.011,-.003),(.030,-.017))
                blade=[]
                for x,r,h in ((46.876,.70486,.61),(46.924,.69821,1.),
                              (47.36,.63779,.98),(47.509,.61714,.57)):
                    blade.append([p(x,r,t,a*h) for t,a in section])
                for n,(a,c) in enumerate(zip(blade,blade[1:])):
                    body='Nozzle'+str(k) if not dark else 'Channel'
                    face=lip if n==1 else hard
                    for i,m in enumerate((body,body,hard,face,lip,'Frame','Channel')):
                        b.patch([a[i],a[i+1],c[i+1],c[i]],m,sign)
            # Turn the exposed end over; cut it back very slightly beside the
            # gap. The frame faces already close each leaf at station 47.623.
            finish=rng.choice(('Buffed','Link','Gland','Sensor','Edge'))
            delta=rng.uniform(-.00065,.00065)
            profile=((47.574,.6021),(47.591,.6061),(47.605,.6048),
                     (47.609,.6041+delta),(47.620,.5927),(47.6229,.5891))
            def at(x,r,u):
                a=u*pi/N_PETALS
                rho=r*cos(.4735*pi/N_PETALS)/cos(abs(a)-.4735*pi/N_PETALS)
                return x,y+rho*cos(phi+a),z+rho*sin(phi+a)
            for (a,ra),(c,rc),m in zip(profile,profile[1:],('Link','Link',finish,
                                          'Service' if dark else finish,'Frame')):
                for t,v in ((-.927,0.),(.0,.927)):
                    b.patch([at(a,ra,t),at(a,ra,v),at(c,rc,v),at(c,rc,t)],m)


def crossbar(b,y,z,k,j):
    """The exposed corners of a cap burn back first. Change the rolled
    radius by fractions of a millimetre along each rib. Keep the pitch of
    the grille and the metal at each crossing fixed."""
    rng=random.Random(SEED+113*k+17*j)
    c=y+j*.151
    phase=rng.uniform(-pi,pi)
    key=rng.choice(('Frame','Annealed','Service','Cascade','Frame'))
    rings=[]
    for i in range(BAR_SAMPLES+1):
        x=-.468+.936*i/BAR_SAMPLES
        u=x+.034*j
        burn=.5+.5*sin(7.1*u+.96*k+.39*j)
        thin=.00067*sin(12*x+phase)+.00027*cos(32*x-phase)+.00014*sin(46*x)
        h=.00168+.00081*burn+thin
        # Turn the last few millimetres down into each retaining land.
        tip=max(0.,(abs(x)-.426)/.042)
        dz=.0025*tip*tip
        cross=((-.009,.006),(-.009,h),(-.0056,-.001),
               (-.002,-.00195),(.002,-.0018),(.0056,-.00125),(.009,h),(.009,.006))
        rings.append([(45.822+x,c+dy,z+v+dz) for dy,v in cross])
    skin=('Baffle',key,'Cascade','Cascade','Frame',key,'Baffle','Baffle')
    b.loft(rings,[skin]*(len(rings)-1),'Channel',bottom='Channel')


def cascade_lips(b):
    """A rolled leading corner on each angled vane. Keep the plane of the
    grille, its back plate and the gap to the next vane in the cascade."""
    for y in DUCTS:
        k=engine_no(b.side,y)
        z=pipe_z(y)-.862
        for i in VANES:
            x=45.822+.1*i
            key=('Frame','Annealed','Service','Cascade')[(i+3*k)%4]
            # Unpolished root, scoured radius, narrow land. Let the heat
            # stain continue over the scoured portion into the next blade.
            # Broadly radiused leading fold narrows at the hot centre of
            # the grille, where the stream scours the lips differently.
            strips=[]
            for t in range(VANE_SAMPLES+1):
                dy=1.082*(t/VANE_SAMPLES-.5)
                h=.0075+.00076*cos(8*dy+.7*k+.62*i)+.00046*cos(15*dy+.9*i)
                sec=((-.007,.023),(-.006,.019),(.001,h),(.010,-.0004),
                     (.015,-.0018),(.023,-.0012),(.030,.001))
                strips.append([(x+dx,y+dy,z+dz) for dx,dz in sec])
            for a,c in zip(strips,strips[1:]):
                for j,f in enumerate(('Baffle','Cascade',key,'Annealed','Cascade','Baffle')):
                    b.patch([a[j],c[j],c[j+1],a[j+1]],f)
        for j in CROSSBARS:
            crossbar(b,y,z,k,j)


def petal_hardware(b):
    """The twenty link plates on shared._wing_pod have open edges. Box in
    their roots and leave a cool arris against polished wear on each heel."""
    for y in DUCTS:
        z=pipe_z(y)
        k=engine_no(b.side,y)
        for j in range(N_PETALS):
            phi=tau*j/N_PETALS
            def point(x,t,r):
                a=phi+t*(pi/N_PETALS)
                return x,y+r*cos(a),z+r*sin(a)
            # Pivot cheeks and the hollow channel under the link.
            metal='Channel' if (k,j) in DIM else 'Frame'
            for s in (-1,1):
                for x1,x2,w1,w2,r1,r2,h1,h2 in (
                     (46.76,46.875,.148,.148,.707,.71157,.678,.690),
                     (46.875,47.037,.148,.148,.71157,.718,.690,.672),
                     (47.037,47.422,.073,.073,.718,.641,.672,.621)):
                    b.patch([point(x1,s*w1,r1),point(x2,s*w2,r2),
                             point(x2,s*w2,h2),point(x1,s*w1,h1)],metal,-s)
                # A narrow fold turned under the full length of the leaf.
                for x1,r1,x2,r2 in ((46.875,.705,47.51,.617),(47.51,.617,47.623,.593)):
                    b.patch([point(x1,s*.947,r1),point(x2,s*.947,r2),
                             point(x2,s*.943,r2-.026),point(x1,s*.943,r1-.024)],
                            'Channel',-s)
            # The cross pin fits through the heel of the linkage. x cross
            # increasing angle points radially IN, hence the reversed loft.
            mat='Annealed' if (j+k)%4 else 'Service'
            rings=[]
            for radius,h in ((.022,-.002),(.021,.003),(.016,.005)):
                rings.append([point(46.946+u,v/.111,.7144+h+u*.04)
                              for u,v in circle(0,0,radius,10)])
            b.loft(rings,('Channel',metal),mat,-1)
            # Fold the thin end into a shoe against the mating hot leaf.
            short='Channel' if metal=='Channel' else 'Service'
            link=[]
            for x,r,w in ((47.357,.656,.011),(47.385,.652,.015),
                          (47.42,.644,.014),(47.435,.635,.011),(47.44,.628,.009)):
                low=.705-(x-46.875)*.088/.635
                link.append([point(x,v/.102,h) for v,h in
                            ((-w,low-.005),(w,low-.005),(w,r-.004),
                             (w*.70,r),(-w*.70,r),(-w,r-.004))])
            b.loft(link,short,metal,-1,bottom='Channel')
            # Small gap between the two widths at the swivel.
            for s in (-1,1):
                b.patch([point(47.037,s*a,h) for a,h in
                         ((.073,.672),(.148,.672),(.148,.718),(.073,.718))],short,-s)
            # A short milled edge at the lip, dull at a few formerly hot pads.
            if (j+3*k)%5:
                low,high=.522-b.rng.uniform(.01,.17),.86
                for s in (-1,1):
                    b.patch([point(u,a*s,h) for u,a,h in (
                        (47.503,low,.620),(47.503,high,.619),
                        (47.518,high,.617),(47.518,low,.617))],mat,s)


def pivots(b):
    """Exposed heels of the twenty-leaf belts, visible over the lower
    arc of each of the two starboard outlets. Each pivot passes through
    its existing tie link. Radius and angle match the parent jetpipe."""
    if b.side<0: return
    for y in DUCTS:
        k=engine_no(b.side,y)
        z=pipe_z(y)
        for j in range(11,20):
            a=tau*j/N_PETALS
            def point(x,v,r):
                return (x,y+cos(a)*r-sin(a)*v,z+sin(a)*r+cos(a)*v)
            # The exposed bar is widest at the shoe, crimped against
            # the top of the sliding stem and flattened at the ends.
            rng=random.Random(SEED+73*k+j*7)
            worn=(k,j) in ((3,16),(4,13))
            dark=(k,j) in DIM or (j+k)%6==1
            steel='Reworked' if worn else ('Hot saddle' if dark else 'Washed steel')
            ring='Link pin' if rng.random()>.35 else 'Annealed'
            x=47.017+rng.uniform(-.002,.002)
            rings=[]
            phase=rng.uniform(0.,pi)
            for v,r in ((-.037,.0095),(-.036,.012),(-.033,.015),(-.028,.0168),
                        (-.022,.0169),(-.019,.0154),(.018,.0154),(.021,.0169),
                        (.027,.0168),(.032,.015),(.034,.0125),(.035,.010)):
                rings.append([point(x+u,v,.711+dz) for u,dz in circle(0.,0.,r,14,phase)])
            b.loft(rings,('Channel',steel,ring,'Service','Channel',steel,'Channel',
                          'Rib',ring,steel,'Channel'),'Baffle',bottom='Baffle')
            # Two tapered bearing cheeks, with the thick end turned
            # under the pin. A few have been changed since disassembly.
            for s in (-1,1):
                x0=46.878+rng.uniform(-.009,.009)
                rings=[]
                for u,w,r,h in ((x0,.034,.702,.706),(46.904,.040,.697,.710),
                            (46.968,.039,.689,.713),(46.995,.036,.684,.717),
                            (47.022,.034,.683,.715),(47.048,.028,.681,.707),
                            (47.064,.021,.676,.692)):
                    rings.append([point(u,s*v,rise) for v,rise in
                                  ((.012,r),(w,r),(w,h-.004),(w-.004,h),
                                   (.018,h),(.014,h-.003))])
                pat=('Channel','Link',ring,steel,'Link','Channel')
                b.loft(rings,[pat]*6,'Hot saddle',-s,bottom='Channel')
            # Worn seat over the turned edge of the petal. Stop shy of
            # the gap left to the next leaf and the moving clevis.
            a0=rng.uniform(46.893,46.946)
            for s in (-1,1):
                if rng.random()<.21: continue
                rings=[]
                for u,width,t in ((a0,.010,.1),(a0+.024,.017,.85),(a0+.057,.015,1.),
                                  (a0+.111,.012,.76),(a0+.132,.007,.16)):
                    base_r=.705-.088*(u-46.875)/.635
                    r=base_r-.002
                    rings.append([point(u,s*(v+.055),r+dr*t)
                                  for v,dr in ((-width,-.005),(width,-.005),(width,.001),
                                               (.58*width,.004),(-.82*width,.0035))])
                finish=steel if rng.random()<.43 else 'Hot saddle'
                b.loft(rings,[('Channel','Hot saddle','Baffle',finish,'Baffle')]*4,
                       'Baffle',-s,bottom='Baffle')


def casing_returns(b):
    """Heat shield skirts follow the rounded profiles of the last two
    transition stations in shared._wing_pod. Leave the actual exits free."""
    def profile(x,v):
        k=(x-46.271)/.433
        r=.161+.380*k
        a=.699-.004*k-r
        h=.718-.013*k
        return h-r+math.sqrt(max(0.,r*r-max(0.,abs(v)-a)**2))
    for y in DUCTS:
        zc=pipe_z(y)
        for d in (-1,1):
            for s in (-1,1):
                rings=[]
                for x,drop in ((44.652,0.),(45.274,.01),(46.242,.04),(46.375,.082)):
                    rings.append([(x,y+s*v,zc+d*u) for v,u in (
                                  (.614,.64-drop),(.674,.64-drop),(.677,.723-drop),
                                  (.666,.761),(.664,.767),(.614,.765))])
                b.loft(rings,'scorch','Channel',s*d,bottom='Channel')
            # One connected surface across each curved return. Press the
            # lateral folds flat and turn the aft seam under at the collar.
            first=len(b.verts)
            half=RETURN_SAMPLES
            steps=(.0,.04,.12,.22,.32,.42,.52,.62,.72,.81,.89,.96,.992,1.,1.008)
            for j,t in enumerate(steps):
                ring=[]
                for i in range(-half,half+1):
                    u=i/half
                    # Cluster samples near the tightest radii.
                    w=.663-.014*t*t
                    v=w*sin(1.45*u)/sin(1.45)
                    x=46.369+(.223+.073*(v/w)**4)*t
                    target=profile(x,v)+.010
                    k=min(t,1.)
                    h=.772+(target-.772)*(k*k*(3.-2.*k))
                    if j==len(steps)-2: h-=.003
                    if j==len(steps)-1: h-=.032
                    ring.append((x,y+v,zc+d*h))
                for sign in (-1,1):
                    x,a,z=ring[0 if sign<0 else -1]
                    m=profile(x,w)
                    lip=[(x,a+sign*.002, z-d*.004),
                         (x,a+sign*.002, zc+d*(m-.023)),
                         (x,a-sign*.013, zc+d*(m-.04))]
                    if sign>0: ring+=lip
                    else: ring=lip[::-1]+ring
                n=len(ring)
                b.verts.extend(ring)
                if not j: continue
                a=first+(j-1)*n
                for i in range(n-1):
                    edge=i<3 or i>=n-4 or j>len(steps)-3
                    style='scorch' if edge else 'Frame'
                    b.face((a+i,a+n+i,a+n+i+1,a+i+1),style,d,not edge)
    # Short web from each fixed rail to the casing at the wing trailing edge.
    for i,y0 in ((-1,base.CTRL_SPANS[0][1]+.002),(1,base.CTRL_SPANS[1][0]-.002)):
        end=base.TE(y0)-.038
        rings=[]
        for x in (46.155,46.29,46.43,46.60,46.73,end-.03,end-.004):
            t=max(0.,(x-46.29)/(end-46.29))
            a=.018*t*t
            cap=base.Z(x,y0)-.016-.06*t*t
            depth=.17+.285*t*t
            section=((.017,-.064),(.056,-.069),(.095,-.123),(.154,-depth*.84),
                     (.154,-depth),(.081,-depth-.018),(.028,-depth*.76),(.017,-depth*.52))
            rings.append([(x,y0-i*(a+v),cap+h) for v,h in section])
        b.loft(rings,'scorch','Channel',i,bottom='Channel')


def patina_map():
    """Small aircraft-locked data atlas, in two scales. Lower half is the
    two complete undersides, upper half the top of no. 4 at four times the
    linear resolution. Clusters and tails are attached to specific fasteners.
    """
    import numpy as np
    rng=np.random.default_rng(SEED+31)
    data=np.zeros((MASK_SIZE,MASK_SIZE,4),'f')
    data[:,:,3]=1.
    def y_of(k):
        return (-1 if k<3 else 1)*DUCTS[1 if k in (1,4) else 0]
    def patch(x,y,w,h,upper=False):
        # Return the rect of texels for a physical patch and its coordinates.
        span=3.2 if upper else 12.8
        pitch=span/MASK_SIZE
        x0=44.5 if upper else 35.
        y0=3.9 if upper else (-7.2 if y<0 else .8)
        i0=max(0,int((x-w-x0)/pitch))
        i1=min(MASK_SIZE,int((x+w-x0)/pitch)+2)
        j0=max(MASK_SIZE//2 if upper else 0,int((y-h-y0)/pitch))
        j1=min(MASK_SIZE if upper else MASK_SIZE//2,int((y+h-y0)/pitch)+2)
        dx=(np.arange(i0,i1,dtype='f')+.5)*pitch+(x0-x)
        dy=(np.arange(j0,j1,dtype='f')+.5)*pitch+(y0-y)
        return data[j0:j1,i0:i1,:],dx[None,:],dy[:,None]
    def deposits(view,channel,mask):
        np.maximum(view[:,:,channel],np.clip(mask,0.,1.),out=view[:,:,channel])
    def fibres(x,y):
        # A comb of dragged abrasive hairs with slow breaks along their length.
        t=x*6.+y*24.
        return (.60+.21*np.cos(2*t+1.6*np.sin(t*1.7))+
                .13*np.sin(637.*y+4.*x)+.16*np.sin(213.*y-8.*x)
                +rng.uniform(-.15,.15,size=(y.size,x.size)))
    # On the cold portion, a cleaning pass cut off by the crease in the
    # tray. Grease trails aft from the door pivots and the small oval plug.
    for k in range(1,5):
        center=y_of(k)
        sign=-1 if k<3 else 1
        for x,y,w,h,amt in ((37.885,center-.373,.24,.065,.23),
                            (38.404,center+sign*.503,.16,.038,.19),
                            (39.381,center-.375,.129,.135,.16),
                            (39.349,center+.384,.123,.132,.235)):
            view,X,Y=patch(x,y,w*1.35,h*1.25)
            mask=np.exp(-((X-.34*w)/(.81*w))**2-((Y+.03*X)/h)**2)
            deposits(view,1,mask*amt*(.35+fibres(X,Y)))
        for a in (-.482,.492):
            x0=rng.uniform(38.52,39.04)
            view,X,Y=patch(x0,center+a,.39,.13)
            mask=np.exp(-(X/.264)**2-((Y-.011*np.cos(19.*X))/.043)**2)
            deposits(view,0,.86*mask*fibres(X,Y))
        view,X,Y=patch(38.74,center,.386,.56)
        r=(X-rng.uniform(-.12,.15))**2+(Y-rng.uniform(-.27,.24))**2
        deposits(view,1,.096*np.exp(-10*r)*fibres(X,Y))
    for k,x,a,l in SCOUR:
        view,X,Y=patch(x,y_of(k)+a,.105,l)
        s=1. if x in (40.34,41.96) else -1.
        r=((X*s-.017)/.046)**2+(Y/l)**2
        deposits(view,0,np.exp(-r*1.5)*fibres(Y.T,X.T).T*1.40)
        for _ in range(8):
            slip=rng.uniform(-.085,.085)
            scuff=np.exp(-((X*s-rng.uniform(.012,.06)-Y*slip)/.005)**2)
            deposits(view,0,scuff*np.exp(-((Y-rng.uniform(-.14,.14))/.073)**2))
    for k,x0,x1,a,w in POLISH:
        view,X,Y=patch((x0+x1)*.5,y_of(k)+a,(x1-x0)*.5,2*w)
        width=w*(1.+.17*np.sin(8*X))
        hair=np.exp(-((Y-.018*np.sin(X*1.7))/width)**2)
        fade=np.clip(1.6-2.*np.abs(X)/(x1-x0)*1.62,0.,1.)
        deposits(view,0,hair*fade*fibres(X,Y)*.95)
    for k,l,shear in SOOT:
        view,X,Y=patch(41.957+l*.5,y_of(k)+DRAINS[k],l*.5,.69)
        u=X/l+.5
        v=(Y-shear*u)/(.019+np.maximum(u,.0)*.20)
        mask=np.sqrt(np.clip(1.-u,0.,1.))
        streak=(.76+.14*np.cos(v*13.+u*3)+.11*np.sin(v*23.-u))
        deposits(view,1,np.exp(-v*v)*mask*streak*(.73+.37*fibres(X,Y)))
    for upper,x,y,rx,ry,shear in BLOOM:
        view,X,Y=patch(x,y,rx*1.4,ry*1.7,upper)
        r=((X/rx)**2+((Y-shear*X)/ry)**2)
        plume=1.-.32*np.sin(X*11.+Y*26.)*.48
        deposits(view,2,np.exp(-r*1.75)*plume*(.54+.55*fibres(X,Y)))
    # Chatter at the hinge and uneven wipes on the fourth upper heat shield.
    for x,y in ((44.77,6.785),(45.176,6.779),(44.81,6.586),(45.134,6.586),
                (44.773,6.445),(44.74,6.979),(45.14,6.979)):
        view,X,Y=patch(x,y,.081,.081,True)
        r=np.sqrt(X*X+Y*Y)
        angle=np.arctan2(X,Y)
        deposits(view,1,np.exp(-(r/.025)**2)*.38)
        start=rng.uniform(-pi,pi)
        for _ in range(rng.integers(2,8)):
            mid=rng.uniform(.014,.049)
            line=np.exp(-((r-mid)/rng.uniform(.0009,.0020))**2)
            arc=np.clip(np.cos(angle+start+rng.uniform(-1.,1.)),0.,1.)**3
            deposits(view,0,line*arc*.60)
    # A dragged trace of soot beside one pressed guide, no regular stripes.
    for x,y,l in ((44.849,6.636,.28),(44.82,6.955,.46),(45.18,6.888,.32)):
        view,X,Y=patch(x,y,l,.088,True)
        deposits(view,1,.58*np.exp(-((X/l)**2+(Y/.042)**2)*2.)*fibres(X,Y))
    # Tool contact down one shoulder of the pressed upper guide. The other
    # edge is in the lee of the bend and catches the dirt from the join.
    for x,y,run,width in ((44.912,6.562,.083,.0045),(45.086,6.566,.056,.0032),
                           (44.982,6.603,.176,.006),(45.188,6.789,.062,.007)):
        view,X,Y=patch(x,y,run*1.9,width*3,True)
        dist=(Y+.0012*np.sin(61*X)+.008*X)/width
        deposits(view,0,.98*np.exp(-(X/run)**2-dist**2)*fibres(X,Y))
    for x,y,l in ((44.945,6.557,.177),(45.147,6.619,.076),(44.79,6.57,.056)):
        view,X,Y=patch(x,y,l*1.6,.053,True)
        deposits(view,1,.59*np.exp(-(X/l)**2-(Y/.014)**2)*fibres(X,Y))
    # Dust on the leading edge of each closed intake flap. The row of
    # catches wipes through it, leaving the longer marks slanting aft.
    for k in range(1,5):
        center=y_of(k)
        view,X,Y=patch(38.42,center,.27,.55)
        wipe=np.exp(-(X/.040)**2)*(.53+.26*np.sin(11*Y+.9*k))
        deposits(view,1,.48*wipe*(.3+fibres(X,Y)))
        for off in (-.415,.343,.512):
            view,X,Y=patch(38.462,center+off,.26,.06)
            run=rng.uniform(.063,.154)
            hair=(Y-X*rng.uniform(-.1,.085))/.014
            deposits(view,1,.45*np.exp(-hair**2-(X/run)**2)*fibres(X,Y))
    # Wear on the stainless chine. Two changes of section pick up abrasive
    # dust where the front sill ends and the auxiliary door starts.
    for sign in (-1,1):
        for edge,wall in ((-1,DIVIDER-DUCT_SPACING),(1,OUTER_WALL)):
            y=sign*(wall-.035*edge)
            for x,extent,spread in ((36.66,.16,.019),(37.48,.24,.055),
                                     (38.375,.34,.042),(39.43,.16,.034)):
                view,X,Y=patch(x,y,extent*1.8,.135)
                skew=.11*edge*sign*Y
                u=(X+skew)/extent
                v=(Y+.007*np.sin(12*X+edge))/spread
                dirt=np.exp(-u*u-v*v)*(.20+.20*fibres(X,Y))
                deposits(view,1,dirt)
                for i in range(4):
                    a=rng.uniform(.036,.135)
                    w=rng.uniform(.003,.012)
                    scuff=np.exp(-((X-a)/(.49*extent))**2-
                               ((Y-X*rng.uniform(-.12,.12)-rng.uniform(-.026,.026))/w)**2)
                    deposits(view,0,scuff*fibres(X,Y)*1.32)
                if x in (37.48,38.375):
                    line=X+skew+(.03 if x<38 else .018)
                    deposits(view,1,.94*np.exp(-(line/.011)**2-(Y/.083)**4))
                    deposits(view,0,.70*np.exp(-((line+.017)/.009)**2-(Y/.072)**4))
            # Servicing the adjacent bay occasionally scours through the
            # oxide at a joint, particularly beside the two locks.
            for a in (40.31,41.93,43.965):
                view,X,Y=patch(a,y-sign*edge*.028,.23,.155)
                slide=X+.11*Y*edge
                deposits(view,1,.38*np.exp(-(slide/.077)**2-(Y/.062)**2)*fibres(X,Y))
                stroke=np.exp(-((slide+.052)/.019)**2-(Y/.082)**4)
                deposits(view,0,.9*stroke*fibres(Y.T,X.T).T)
    for k in range(1,5):
        y=y_of(k)
        for i in (-1,1):
            view,X,Y=patch(38.937,y+.530*i,.541,.09)
            line=(Y-.005*np.sin(9.*X+i))/.015
            fade=np.clip(1.7-3.2*np.abs(X),0.,1.)
            deposits(view,1,.53*fade*np.exp(-line*line)*fibres(X,Y))
            view,X,Y=patch(39.441,y+i*.382,.254,.127)
            dirt=np.exp(-(X/.129)**2-((Y+X*.12)/.050)**2)
            deposits(view,1,rng.uniform(.29,.46)*dirt*(.47+fibres(X,Y)))
        for a in HATCH_LOCKS:
            ylock=y+.31*(1 if k in (1,3) else -1)
            at,off=lock_site(a,k,1 if (ylock-y)*y>0. else -1)
            view,X,Y=patch(at,y+off*(1 if k>2 else -1),.25,.122)
            r=((X/.159)**2+(Y/.066)**2)
            deposits(view,0,rng.uniform(.39,.84)*np.exp(-r)*fibres(X,Y))
    # Wipes on the exposed corner of the two long metal panels, along the
    # air flow. Keep more of the older oxide close to the ends of the stroke.
    for sign in (-1,1):
        for xa,xb in ((40.40,41.82),(42.05,43.841)):
            for i in range(6):
                t=rng.uniform(.14,.9)
                y=sign*rng.uniform(6.915,6.985)
                mid=xa+t*(xb-xa)
                length=min(rng.uniform(.04,.47),mid-xa,xb-mid)
                view,X,Y=patch(mid,y,length*1.9,.11)
                radius=rng.uniform(.007,.028)
                w=Y+.017*X+sign*.0025*np.cos(X*28.)
                mask=np.exp(-((X/length)**2+(w/radius)**2))
                if i%3:
                    deposits(view,0,.81*mask*fibres(X,Y))
                else:
                    deposits(view,1,.50*mask*(.28+fibres(X,Y)))
    # Reverser no. 4. Rub through the oxide on the fixed rail only where
    # the aft fastener and the front rolled edge have seen a tool.
    for x,y,w,h,angle in ((44.805,6.942,.085,.006,.069),(44.892,6.938,.125,.004,.013),
                          (45.16,6.928,.134,.011,-.029),(45.11,6.989,.048,.003,-.22),
                          (44.776,6.812,.040,.003,-.067),(45.053,6.564,.14,.005,.004)):
        view,X,Y=patch(x,y,w*1.6,.052,True)
        r=(X/w)**2+((Y+X*angle)/h)**2
        deposits(view,0,1.38*np.exp(-r)*fibres(X,Y))
    for x,y,w,h in ((44.842,6.925,.10,.032),(45.12,6.948,.115,.028),
                     (45.138,6.603,.092,.023),(44.99,6.611,.061,.013),
                     (45.13,6.517,.118,.009),(44.832,6.725,.195,.007)):
        view,X,Y=patch(x,y,w*1.65,h*1.8,True)
        region=np.exp(-(X/w)**2-((Y+.025*X)/h)**2)
        deposits(view,1,region*.79*fibres(X,Y))
    # Faint arcs left by a tool around the aft cover fastener.
    for x,y,angle in ((45.176,6.779,1.22),(44.81,6.586,-1.33),(44.74,6.979,2.7)):
        view,X,Y=patch(x,y,.061,.061,True)
        r=np.hypot(X,Y)
        arc=np.maximum(0.,np.cos(angle+np.arctan2(X,Y)))**2
        deposits(view,0,arc*np.exp(-((r-.019)/.0042)**2)*1.47*fibres(X,Y))
    # The shield colours as heat works outwards from the rear joint.
    view,X,Y=patch(45.187,6.70,.29,.239,True)
    r=(X/.18)**2+((Y-.09*X)/.102)**2
    deposits(view,2,.56*np.exp(-r)*fibres(X,Y))
    # Dust sticks in the lower sill joints. The fixing heads leave small,
    # tapered marks in the enamel behind them, not a full-width stripe.
    for k in range(1,5):
        center=y_of(k)
        for y in SILL_FIXINGS:
            view,X,Y=patch(36.668,center+y,.294,.073)
            length=rng.uniform(.054,.197)
            width=.011+.064*np.maximum(X,0.)
            d=(Y+X*rng.uniform(-.086,.086))/width
            trail=np.exp(-d*d-(X/length)**2)*np.clip(14.*X+.91,0.,1.)
            deposits(view,1,trail*rng.uniform(.19,.44)*fibres(X,Y))
        for side in (-1,1):
            view,X,Y=patch(36.539,center+side*.437,.089,.263)
            r=(X/.020)**2+((Y+.4*X)/.19)**2
            deposits(view,0,np.exp(-r)*fibres(Y.T,X.T).T)
        # Broken wash marks above the sill and around the inspection point.
        view,X,Y=patch(37.864,center-.373,.29,.162)
        r=np.hypot(X,Y)
        a=np.arctan2(Y,X)
        halo=np.exp(-((r-.069)/.020)**2)*(.41+.26*np.cos(a+.71*k))
        deposits(view,1,halo*.53*fibres(X,Y))
        for i in range(3):
            view,X,Y=patch(38.534,center+rng.uniform(-.41,.41),.394,.086)
            run=rng.uniform(.07,.25)
            offset=Y+.021*np.sin(6*X+k)+X*rng.uniform(-.08,.08)
            deposits(view,1,.132*np.exp(-(X/run)**2-(offset/.032)**2)*fibres(X,Y))
    # Arcs where a key has slipped round a retaining collar. Leave the
    # centre of each plug and most of the adjacent titanium skin alone.
    for k in range(1,5):
        for x,y,radius in ((40.54,y_of(k)+.321,.102),(42.472,y_of(k)-.215,.081)):
            view,X,Y=patch(x,y,.254,.24)
            angle=np.arctan2(Y,X)
            r=np.hypot(X,Y)
            for i in range(rng.integers(2,6)):
                sweep=np.maximum(0.,np.cos(angle+rng.uniform(-pi,pi)))**3
                ring=np.exp(-((r-radius-rng.uniform(-.024,.047))/rng.uniform(.007,.018))**2)
                deposits(view,0,sweep*ring*fibres(X,Y)*rng.uniform(.54,1.24))
            trail=np.exp(-((r-radius)/.018)**2)*(1.+np.cos(angle-.41*k))
            deposits(view,1,trail*fibres(X,Y)*.21)
        # Dirt gathers behind catches and the very ends of the fairings,
        # with short scrubbed sections just in front of the spring tongues.
        for x in HATCH_LOCKS:
            for s in (-1,1):
                at,off=lock_site(x,k,s)
                view,X,Y=patch(at,y_of(k)+off*(1 if k>2 else -1),.278,.094)
                r=((X-.092)/.11)**2+((Y+X*rng.uniform(-.12,.12))/.031)**2
                deposits(view,1,np.exp(-r)*fibres(X,Y)*rng.uniform(.24,.69))
                r=((X+.014)/.094)**2+((Y-s*.033-.14*X)/.019)**2
                deposits(view,0,np.exp(-r)*fibres(X,Y)*rng.uniform(.42,1.37))
    # Localised heating, streaks and work around access points. Work in
    # aircraft stations so deposits do not slide over adjoining parts.
    secondary_wear(patch,deposits,y_of)
    rail_wear(patch,deposits)
    img=bpy.data.images.new('PODS_Oxide and wear',width=MASK_SIZE,height=MASK_SIZE,
                             alpha=False,float_buffer=False,is_data=True)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(data.ravel())
    img.update()
    img.pack()
    return img


def rail_wear(patch,deposit):
    """Where the removable grille seats against the fixed guide:
    interrupted wear on the clips, between the screws and on a few
    selected vane shoulders. The lee of the rail holds a little dust."""
    import numpy as np
    rng=np.random.default_rng(SEED+229)
    def drag(x,y,length,width,ang,strength,channel):
        view,U,V=patch(x,y,1.78*length,.014+1.7*width+abs(length*ang)*2.,True)
        drift=V+U*ang+.00031*np.sin(83*U)+.0006*np.cos(56*U)
        cut=np.exp(-((U/length)**2+(drift/width)**2))
        dust=rng.uniform(.41,1.62,size=cut.shape)
        grit=1.+.36*np.sin(35*U+1.4*np.cos(V*23))+.13*np.cos(145*U)
        deposit(view,channel,cut*strength*dust*grit)
    for x,y,L,w,psi in ((44.85,6.968,.077,.003,.071),(45.038,6.962,.117,.004,.012),
                       (45.186,6.951,.083,.0016,.05),(45.625,6.884,.227,.005,.018),
                       (45.952,6.878,.123,.003,.010),(45.002,6.836,.114,.002,.004),
                       (45.274,6.964,.054,.003,.081),(45.766,6.977,.214,.002,.005)):
        drag(x,y,L,w,psi,.88,0)
        drag(x+.039,y-.004,L*.83,w*.88,psi*.65,.56,0)
        drag(x-.026,y-.011,L*.86,w*1.91,-.011,.56,1)
    for j,dy in ((-4,.432),(-3,.371),(-1,.442),(0,.395),(1,.257),(2,.40),(4,.480)):
        # A vane is transverse. Scratches fan from its outboard end
        # across the roll. Leave the lower sections brown.
        x=45.844+j*.1
        for i in range(3):
            ox=rng.uniform(-.011,.011)
            oy=dy+rng.uniform(-.079,.041)
            view,U,V=patch(x+ox,6.3+oy,.023,.119,True)
            width=rng.uniform(.0014,.004)
            variation=rng.uniform(.37,1.47,size=(V.size,U.size))
            thin=U+V*rng.uniform(-.052,.047)+.00068*np.sin(43*V)
            mark=np.exp(-(thin/width)**2-(V/.062)**2)
            deposit(view,0,mark*variation*.88)
    # Marks on the inboard guide are briefer. The crest has a
    # brighter rubbed arc where the forward fastener was re-torqued.
    for x,y,length,w,a in ((44.894,6.025,.098,.003,.014),
                            (44.972,6.029,.053,.002,-.008),
                            (45.084,6.017,.038,.002,.046),
                            (44.845,5.996,.065,.003,.057),
                            (44.764,6.121,.024,.002,-.047)):
        drag(x,y,length,w,a,.86,0)
    for x,y,l in ((44.81,6.014,.032),(45.134,6.014,.024),(44.773,6.155,.026)):
        v,U,V=patch(x,y,.058,.058,True)
        rad=np.hypot(U,V)
        angle=np.arctan2(V,U)+rng.uniform(-pi,pi)
        arc=np.maximum(0.,np.cos(angle))**3
        wear=np.exp(-((rad-l)/.004)**2)*arc
        deposit(v,0,wear*rng.uniform(.33,1.42,size=wear.shape))
    # Small spatters on the strip closest to the exhaust side of the
    # hatch. They taper aft instead of covering the whole surface.
    rng=np.random.default_rng(SEED+92)
    for x0,y0 in ((45.14,6.875),(45.301,6.615),(44.747,6.940),(45.146,6.713),
                  (45.420,6.812),(45.035,6.590),(45.035,6.308)):
        for j in range(13):
            x=x0+rng.normal(.0,.040)
            y=y0+rng.normal(0.,.023)
            drag(x,y,rng.uniform(.001,.013),rng.uniform(.001,.004),
                 rng.uniform(-.15,.16),rng.uniform(.13,.45),1)


def secondary_wear(patch,deposit,y_of):
    """The earlier map takes care of large stains. Wick out from their
    sources and break the bright returns with changes in surface finish.
    All lengths and widths here are real aircraft dimensions in metres."""
    import numpy as np
    rng=np.random.default_rng(SEED+61)
    def irregular(x,y,octaves=4):
        # Smooth two-dimensional value noise, band limited at the texel.
        amp=.45
        val=0.
        for _ in range(octaves):
            u,v=x-x.min(),y-y.min()
            table=rng.uniform(-1.,1.,(int(v.max())+2,int(u.max())+2))
            i,j=np.floor(u).astype('i'),np.floor(v).astype('i')
            a,b=u-i,v-j
            a,b=a*a*(3-2*a),b*b*(3-2*b)
            val+=amp*((1-b)*((1-a)*table[j,i]+a*table[j,i+1])+
                         b*((1-a)*table[j+1,i]+a*table[j+1,i+1]))
            amp*=.69
            x,y=x*2.11,y*2.07
        return val
    def wick(x,y,l,w,shear,density,top=False):
        # Dark fluid at the source. A finer line along the low side
        # reaches further aft and breaks where the deposit thins.
        view,X,Y=patch(x+l*.5,y,.75*l,3*w+abs(shear),top)
        u=X/l+.5
        n=irregular(X*7.,Y*55.,3)
        v=(Y-shear*u-.075*w*n)/(w*(.88+.69*np.maximum(u,0.)))
        tail=np.clip(1-u,0,1)**.56*np.clip(27*u+1.,0.,1.)
        mark=(.77*np.exp(-v*v)+.39*np.exp(-((v-.51)*3.1)**2))
        deposit(view,1,density*mark*(1+.44*n)*tail)
    # Exposed face of each engine tray. The starboard unit has been off
    # recently. Scoured corners next to the two service seams interrupt
    # the reflected strip for a few centimetres.
    for k in (1,2,3,4):
        yc=y_of(k)
        sign=1 if k>2 else -1
        for x,y,length,w in ((39.41,.38,.164,.025),(40.61,.315,.28,.029),
                (41.78,-.31,.365,.018),(43.826,.31,.33,.03)):
            if k%2==0: y=-y
            if x>41.:
                at,off=lock_site(HATCH_LOCKS[int(x>42.)],k,1 if sign*y>0 else -1)
                x,y=at+.042,sign*off
            wick(x,yc+y,length*rng.uniform(.72,1.07),w,rng.uniform(-.027,.023),
                 rng.uniform(.52,.93))
        if k in (3,4):
            # Air flow from the forward bead of the closed auxiliary
            # door. A hand wiped horizontally around the renewed hinge.
            for s in (-1,1):
                wick(38.438,yc+.372*s,rng.uniform(.344,.697),.021,.025*s,.475)
                wick(37.268,yc+.535*s,rng.uniform(.18,.48),.018,.025*s,.33)
                view,X,Y=patch(39.295,yc+.378*s,.26,.173)
                n=irregular(X*8,Y*24)
                arc=np.hypot(X-.13,Y)-.143
                deposit(view,1,(.38+.24*n)*np.exp(-((X-.089)/.136)**2-((Y+n*.022)/.088)**2))
                deposit(view,0,(.63+.54*n)*np.exp(-(arc/.017)**2-(Y/.103)**4))
            view,X,Y=patch(38.97,yc,.56,.526)
            n=irregular(X*6,Y*8)
            wash=(X-.081*np.sin(7*Y+n*1.75))
            deposit(view,1,(.155+.127*n)*np.exp(-((wash/.22)**2+((Y-.17)/.297)**2)))
            wick(39.394,yc-.37,.227,.045,-.041,.62)
            wick(39.394,yc+.398,.313,.022,-.021,.40)
            # A few faded rubs near the ventral keeper. They stop at
            # the two fine outlines, leaving the rest of the bay quiet.
            x,y=(41.30,yc+.149) if k==4 else (41.43,yc-.142)
            view,X,Y=patch(x,y,.288,.166)
            n=irregular(X*12,Y*30,3)
            r=np.maximum(np.abs(X)/.119,np.abs(Y)/.078)
            deposit(view,1,(.34+.24*n)*np.exp(-((r-1.)/.35)**2))
            deposit(view,0,(.62+.36*n)*np.exp(-((r-1.39-n*.22)/.22)**2)*
                    np.clip(-X*12+Y*6,0,1))
        # Scrubbing a key in a bay leaves a lighter face in the oxide.
        for cx,cy,rad in ((40.54,yc+.321,.102),(42.472,yc-.215,.081)):
            view,X,Y=patch(cx,cy,.33,.23)
            r=np.hypot(X,Y)
            theta=np.arctan2(Y,X)
            w=irregular(X*17,Y*44)
            direction=rng.uniform(-pi,pi)
            offset=np.cos(theta+direction)
            deposit(view,0,(.73+.53*w)*np.exp(-((r-rad-.033+w*.021)/.034)**2)*
                    np.clip(offset+.32,0,1))
            deposit(view,1,(.68+.51*w)*np.exp(-((r-rad-.009)/.028)**2)*
                    np.clip(.6-offset,0,1))
        if k in (1,4):
            for x,size,wet in ((40.37,.095,.70),(41.66,.142,.50),(42.04,.186,.70),
                               (43.53,.154,.39),(44.06,.13,.58)):
                view,X,Y=patch(x,yc+.63*sign,size*2.1,.134)
                n=irregular(X*17.,Y*34.,3)
                r=((X+.2*Y)/size)**2+((Y+.005*n)/.088)**2
                deposit(view,1,np.exp(-r)*wet*(.87+.77*n))
            # Flow just under the rounded chine, wiped in sections.
            for x,w in ((40.73,.212),(41.33,.154),(42.68,.158),(43.22,.338)):
                view,X,Y=patch(x,yc+.594*sign,w*2,.106)
                n=irregular(X*7,Y*102,2)
                deposit(view,0,.90*np.exp(-((X/w)**2+((Y+.029*X)/.047)**2))*(.65+.86*n))
        # Heat transfer from the hot pipes into the frame. Keep the
        # leading, shielded portion of each panel much cooler.
        view,X,Y=patch(45.65,yc,1.76,.72)
        n=irregular(X*4,Y*12)
        f=np.clip((X+1.64)*1.22,0.,1.)
        zone=(.19+.22*np.sin(Y*10+1.8*k)+.27*n)*np.exp(-((Y-.052*X)/.68)**4)
        deposit(view,2,f*zone)
        deposit(view,1,f*(.12+.12*n+.07*np.cos(Y*25-1.3*X+k))*np.exp(-(Y/.594)**4))
        # Graduated scorching toward the folded leaf heels, where axial
        # seams hold a little more burnt residue than their neighbours.
        view,X,Y=patch(47.17,yc,.60,.71)
        q=irregular(X*7.,Y*21.,3)
        a=np.arcsin(np.clip(Y/(.664-.13*X),-.99,.99))
        band=(.50+.46*np.cos(20*a+pi))**4
        flank=np.exp(-((X+.085-.031*np.cos(a*8+k))/.31)**2)
        deposit(view,1,np.clip((X+.55)*6,0,1)*(.055+.29*band+.12*q+.095*flank))
        # Slides scrub the guides over different lengths. Keep burns
        # on one side of each shinier, exposed heel.
        for j in range(11,20):
            angle=j*tau/20.
            if abs(np.cos(angle))>.84: continue
            d=np.cos(angle)*(.664-.13*X)
            slip=rng.uniform(-.05,.046)
            radius=rng.uniform(.015,.037)
            v=(Y-d-slip+.009*q)/radius
            x=rng.uniform(-.18,.21)
            r=((X-x)/rng.uniform(.071,.19))**2+v**2
            deposit(view,0,np.exp(-r)*(.73+.57*q)*np.clip(8*(.45-np.abs(X)),0,1))
            if j%3:
                temper=((X-x+.073)/.115)**2+((v-2.)/1.4)**2
                deposit(view,2,.59*np.exp(-temper)*(.86+.36*q))
    # The shoulder radii are exposed to fine dust in the airflow.
    # The transverse edge of a maintenance wipe softens the reflected
    # band on one side of the join, leaving a clean narrow rim.
    for a,rx,ry,d in ((37.31,.12,.031,.64),(38.062,.24,.043,.58),
                     (38.97,.124,.04,.64),(39.638,.17,.042,.45),
                     (40.26,.21,.066,.71),(40.73,.135,.086,.57),
                     (41.46,.222,.067,.43),(42.565,.334,.068,.56),
                     (43.323,.083,.044,.66),(43.841,.19,.088,.57),
                     (44.44,.096,.064,.64)):
        view,X,Y=patch(a,6.939,rx*2.2,.182)
        n=irregular(X*12,Y*38,3)
        # Cut across just one part of the radius. A broad fall-off
        # leaves a finer comb of linear abrasions under the deposit.
        r=((X+.23*Y+n*.027)/rx)**2+((Y+.022*X-.006*n)/ry)**2
        deposit(view,1,d*np.exp(-r)*(1.07+.59*n))
    # Only the top of #4 is close enough to resolve a temper line.
    view,X,Y=patch(44.972,6.30,.39,.65,True)
    n=irregular(X*8,Y*9)
    micro=irregular(X*44,Y*52,3)
    run=(X+.248+.012*n)/.50
    side=(.562-np.abs(Y+.008*n))
    front=np.exp(-((run-.886-.059*n-.115*np.sin(9*Y))/.196)**2)
    edge=np.exp(-((side-.034+.014*n)/.065)**2)
    guide=np.exp(-((np.abs(Y+.007*n)-.301)/.055)**2)
    oxide=(.071+.365*front+.276*edge+.23*guide+.213*n+.078*micro)
    # Suppress the machining lines in the sheet itself. Retain the
    # old heat bloom on the blades and forward corners.
    inside=(np.abs(X)<.264)&(np.abs(Y)<.572)
    view[:,:,2]=np.where(inside,np.clip(oxide,0.,1.),view[:,:,2])
    soot=(.51*guide+.40*edge)*(.33+.29*n+.07*micro)
    deposit(view,1,soot*np.exp(-((X-.035)/.274)**6))
    # Wavy parallel scratches just to one side of the fold. Most of the
    # sheet between the reinforcements stays clean.
    for j in range(18):
        p=rng.uniform(-.17,.17)
        q=rng.choice([-.223,.173,.237,.338,.495])+rng.uniform(-.022,.019)
        v,U,V=patch(44.97+p,6.30+q,.152,.037,True)
        offset=V-.0012*np.sin(65*U+27*p)+U*rng.uniform(-.14,.11)
        t=offset/rng.uniform(.00085,.0028)
        mask=np.exp(-(U/rng.uniform(.021,.108))**2-t*t)
        deposit(v,0,mask*rng.uniform(.38,.83)*rng.uniform(.28,1.4,size=mask.shape))
    view,X,Y=patch(45.58,6.78,.41,.50,True)
    n=irregular(X*9.,Y*16.)
    # A fading, irregular temper front across the top of the cassette.
    r=(X+.18+.051*n+.24*Y)**2/.057+(Y+.13)**2/.148
    # Feather all the way to zero in the gap between grille and lid.
    fade=np.clip((X+.31)/.076,0,1)*np.clip((.41-X)/.065,0,1)*np.clip((Y+.49)/.11,0,1)
    tint=np.clip((.72+.19*n)*np.exp(-r)+.055+.074*n,0.,1.)
    view[:,:,2]+=fade*(tint-view[:,:,2])
    for j in (-4,-3,-1,2,3):
        # Wear where the exposed louvres are slid into the channel.
        x=45.822+.100*j+.025
        v,U,V=patch(x,6.838,.036,.155,True)
        local=irregular(U*121,V*25,2)
        d=(U+.31*V**2+.002*local)/.012
        mask=np.exp(-d*d-(V/.085)**2)
        deposit(v,0,mask*(.63+.79*local))
    # Circumferential chafing and an irregular seal print. The two
    # depressed screw seats bear a faint dragged arc from a slipped tool.
    for u,v in list(LID_SCREWS)+[(a-44.972,.286) for a in (44.81,45.134)]:
        view,X,Y=patch(44.972+u,6.3+v,.098,.083,True)
        n=irregular(X*77,Y*61,3)
        r=np.hypot(X,Y)
        theta=np.arctan2(Y,X)+rng.uniform(-pi,pi)
        halo=np.exp(-((r-.016)/.013)**2)*(.55+.39*np.cos(theta))
        deposit(view,1,(.46+.37*n)*halo)
        for i in range(rng.integers(2,7)):
            d=r-rng.uniform(.025,.051)-.002*n
            arc=np.maximum(0,np.cos(theta+pi+rng.uniform(-.65,.75)))**3
            deposit(view,0,1.13*arc**1.62*np.exp(-(d/.0022)**2)*(.68+.99*n))
    for x,y,l,w,s in ((44.775,6.785,.31,.013,.008),(44.81,6.558,.358,.015,-.017),
                      (44.80,6.625,.335,.019,.006),(44.773,6.444,.364,.009,-.009),
                      (44.741,6.974,.71,.014,-.025),(45.14,6.977,.43,.010,-.004),
                      (45.176,6.78,.44,.016,.027),(45.386,6.88,.59,.013,.005),
                      (45.304,6.72,.583,.026,.003),(45.304,6.52,.375,.024,-.02)):
        wick(x,y,l,w,s,rng.uniform(.26,.58),True)

    # On the lower blades the oxidised flats survive between the
    # crossings. The turned leading edges have been dressed in short
    # strokes. Pick up a little of the horizon after the main glint.
    for k in (3,4):
        yc=y_of(k)
        rubs=(((1,.085,.25),(-3,-.190,.224),(-2,-.146,.128),
               (4,.348,.126),(0,.310,.154),(2,-.383,.094))
              if k==3 else ((3,-.267,.129),(1,-.106,.133),(-2,.205,.173)))
        for i,v,radius in rubs:
            window,U,V=patch(45.837+i*.100,yc+v,.057,radius*1.7)
            nicks=irregular(U*111.,V*37.,3)
            arc=np.exp(-((U+.004*nicks)/.014)**2-(V/radius)**2)
            deposit(window,0,arc*(.97+.69*nicks))
        runs=(((-2,.136,.159),(2,-.197,.178),(0,-.300,.127))
              if k==3 else ((1,.175,.139),(-3,-.175,.10)))
        for j,v,radius in runs:
            window,U,V=patch(45.822+v,yc+j*.151,radius*1.7,.029)
            nicks=irregular(U*35.,V*91.,3)
            arc=np.exp(-(U/radius)**2-((V+.002*nicks)/.009)**2)
            deposit(window,0,arc*(1.+.54*nicks))


def patina_nodes(mats):
    """Use the same field across material boundaries on intersecting pieces.
    Preserve the shared lacquer. Changing only BRDF inputs keeps shadows dark."""
    tree=bpy.data.node_groups.new('PODS_Surface history','ShaderNodeTree')
    for name,io,kind in [('Colour','INPUT','Color'),('Roughness','INPUT','Float'),
                         ('Colour','OUTPUT','Color'),('Roughness','OUTPUT','Float')]:
        tree.interface.new_socket(name=name,in_out=io,socket_type='NodeSocket'+kind)
    inp=tree.nodes.new('NodeGroupInput')
    out=tree.nodes.new('NodeGroupOutput')
    inp.location=(300,600)
    out.location=(1410,380)
    def plug(target,val):
        if isinstance(val,bpy.types.NodeSocket): tree.links.new(val,target)
        else: target.default_value=val
    def op(kind,oper,args,x,y,label):
        n=_node(tree,kind,x,y,label)
        if oper: n.operation=oper
        for socket,val in zip(n.inputs,args): plug(socket,val)
        return n.outputs[0]
    def mix(f,a,b,x,y,label):
        return op('MixRGB',None,(f,a,b),x,y,label)
    co=_node(tree,'TexCoord',-1940,120,'Same axes as shared engine').outputs['Object']
    sep=op('SeparateXYZ',None,(co,),-1730,-60,'Stations').node.outputs
    port=op('Math','LESS_THAN',(sep[1],0.),-1530,-120,'Port pair')
    scale=(1/12.8,)*2+(0.,)
    delta=op('Math','MULTIPLY_ADD',(port,.625,-.8/12.8),-1300,-120,'Row offset')
    origin=op('CombineXYZ',None,(-35./12.8,delta,0.),-1080,-130,'Lower origin')
    lower=op('VectorMath','MULTIPLY_ADD',(co,scale,origin),-850,-100,'Lower sheet')
    upper=op('VectorMath','MULTIPLY_ADD',(co,(1/3.2,1/3.2,0.),(-44.5/3.2,-3.9/3.2,0.)),
             -840,140,'Upper sheet')
    is_top=op('Math','GREATER_THAN',(sep[2],-1.18),-1240,420,'Upper deck')
    good=op('Math','GREATER_THAN',(sep[1],5.5),-1230,190,'Outer quadrant')
    upper=mix(good,(-1.,-1.,0.,1.),upper,-605,280,'Fourth duct only')
    uv=mix(is_top,lower,upper,-390,130,'Project to skin')
    tex=_node(tree,'TexImage',-164,150,'Physical wear map')
    tex.image=patina_map()
    tex.extension='CLIP'
    plug(tex.inputs[0],uv)
    wear=op('SeparateColor',None,(tex.outputs[0],),175,130,'Polish / soot / heat').node.outputs
    amt=op('Math','MULTIPLY',(wear[0],.93),415,300,'Rubbed edges')
    # Interference colour in the heat oxide. First a straw edge, then
    # copper, plum and finally the coolest blue at the hottest folds.
    tint=_node(tree,'ValToRGB',360,930,'Oxide thickness')
    ramp=tint.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].color=shared._linear('#D5CFB5')
    ramp.elements[1].color=shared._linear('#626782')
    for stop,colour in ((.22,'#DDA861'),(.48,'#A76332'),(.70,'#895345'),(.84,'#846168')):
        ramp.elements.new(stop).color=shared._linear(colour)
    plug(tint.inputs[0],wear[2])
    coverage=op('Math','MULTIPLY',(wear[2],1.27),628,848,'Oxide coverage')
    coverage.node.use_clamp=True
    c=mix(coverage,inp.outputs[0],tint.outputs[0],622,583,'Oxidised metal')
    c=mix(amt,c,(.792,.811,.836,1.),850,560,'Worn through')
    c=mix(wear[1],c,(.026,.020,.019,1.),1080,560,'Combustion deposits')
    plug(out.inputs[0],c)
    r=op('Math','MULTIPLY_ADD',(wear[0],-.126,inp.outputs[1]),620,-40,'Polished')
    r=op('Math','MULTIPLY_ADD',(wear[2],.127,r),835,-40,'Annealed')
    r=op('Math','MULTIPLY_ADD',(wear[1],.185,r),1050,-40,'Dulled')
    r=op('Math','MAXIMUM',(r,.175),1240,-55,'Satin limit')
    plug(out.inputs[1],r)
    for name in ('PODS','Inlay','Nickel rim','Bushed end','Nickel','Duct','Flame plate','Drawn edge','Rib','Peened Ti','Treated Ti','Replaceable skin','Cold work','Rolled alloy','Cut steel','Frame','Service','Titanium','Annealed','Firewall','Baffle','Cascade',
                 'Refit','Dressed Ti','scorch','Chine','Lips','alloy','Heat shield','Bearing','Buffed',
                 'Link','Sensor','Gland','Nozzle1','Nozzle2','Nozzle3','Nozzle4'):
        t=mats[name].node_tree
        p=t.nodes['Principled BSDF']
        n=t.nodes.new('ShaderNodeGroup')
        n.node_tree=tree
        n.location=(-160,260)
        n.width=195
        p.location=(100,250)
        t.nodes.get('Material Output').location=(460,245)
        for j,key in enumerate(('Base Color','Roughness')):
            if p.inputs[key].is_linked:
                t.links.new(p.inputs[key].links[0].from_socket,n.inputs[j])
            else:
                n.inputs[j].default_value=p.inputs[key].default_value
            t.links.new(n.outputs[j],p.inputs[key])


def worked_sheet(mats):
    """Slight waviness across the folded sheets changes a grazing
    reflection much more than it changes the underlying paint."""
    for m in ('Chine','Titanium','Treated Ti','Service','Peened Ti',
              'Replaceable skin','Dressed Ti','Firewall'):
        t=mats[m].node_tree
        p=t.nodes['Principled BSDF']
        vec=t.nodes['Aircraft stations'].outputs['Object']
        k=_node(t,'VectorMath',-1290,-600,'Mill feed')
        k.operation='MULTIPLY'
        k.inputs[1].default_value=(4.,19.,14.)
        t.links.new(vec,k.inputs[0])
        n=_node(t,'TexNoise',-990,-586,'Forming marks')
        t.links.new(k.outputs[0],n.inputs[0])
        n.inputs['Scale'].default_value=1.
        n.inputs['Detail'].default_value=1.45
        n.inputs['Roughness'].default_value=.48
        b=_node(t,'Bump',-530,-488,'Pressed sheet')
        b.inputs['Strength'].default_value=.61
        b.inputs['Distance'].default_value=.00265
        t.links.new(n.outputs[0],b.inputs['Height'])
        t.links.new(b.outputs['Normal'],p.inputs['Normal'])


def build():
    """Only the six stock engine objects in the receiver list are modified."""
    col=base.collection('PODS')
    mats=finishes()
    patina_nodes(mats)
    worked_sheet(mats)
    growth=0
    for side,label in SIDES:
        dress_shared(side,label,mats)
        growth+=break_edges(anchor(label,'OlympusPair'))
        rng=random.Random(SEED+side)
        components=(('Shoulders',shoulder_rails),
                    ('Reversers',reverser_covers),
                    ('Cassette',casing_returns),
                    ('Mouths',inlet_lips),
                    ('Doors',aux_closures),
                    ('Service',service_bays),
                    ('Links',petal_hardware),
                    ('Clevises',pivots),
                    ('Leaf_edges',leaf_turns),
                    ('Vane_edges',cascade_lips),
                    ('Panel_fittings',panel_hardware),
                    ('Cascade_seats',throat_seats))
        for suffix,detail in components:
            batch=Batch(side,rng)
            detail(batch)
            batch.make(col,label+'_'+suffix,mats)
    b=Batch(1,random.Random(SEED+414))
    top_fittings(b)
    b.make(col,'Starboard_Guide_feet',mats)
    b=Batch(1,random.Random(SEED+555))
    keeper(b)
    spring_load(b.make(col,'Starboard_Retainer',mats))
    print('PODS additional faces on existing anchors:',growth)
    sky_return(col)
