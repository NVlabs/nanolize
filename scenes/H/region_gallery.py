"""The answer, H. Gallery at the far end of the control room.

S2 looks through a slot at least 18.20 m wide and 5.45 m high. Nothing crosses the
sight glass. Most of the frame here is quiet, only the ledges, the perimeter
of the glass and the shoulders of the seats catch light.
"""
from math import cos, sin, sqrt, exp, pi, radians, tau
import random

import bpy
from mathutils import Vector

import base
import shared
import craft
import assets

# Each switch has a plain fallback for isolating a material in a check.
PHOTO_CLOTH = True
PHOTO_WOOD = True
PHOTO_CARPET = True
WIPE_SCARS = True

SEED = 19690720
PFX = "GALLERY_"
W, Y, END = base.HALF_W, base.GLASS_Y, base.BACK_Y
TOP, SILL = base.GALLERY_TOP, base.SILL_Z
CEIL, FLOOR = base.GALLERY_Z, base.GALLERY_FLOOR
PITCH, RISE, ROWS = base.GALLERY_PITCH, base.GALLERY_RISE, base.GALLERY_ROWS
VISIT = base.VISITOR_ROWS
COLUMNS = base.VISITOR_COLUMNS
LAND = Y - ROWS * PITCH
LEVEL = FLOOR + ROWS * RISE
MODULE = .65
RUNNER = .535
POST_SET = .206
# Allow for the stops and seals *inside* the reveal. Even at their
# thickest, the clear height is TOP-SILL and the width exceeds 18.20 m.
HALF_OPEN = 9.142
LEDGE = SILL-.042
AISLES = tuple(i*MODULE for i in range(min(COLUMNS),max(COLUMNS)) if i not in COLUMNS)
CHAIRS = [(j,k) for j in VISIT for k in COLUMNS]
HOUSES = (1,2,3,4,6,8)  # per aisle
ACOUSTIC_STRIPS = 4
SIDES = (-1,1)
PANELS = 20
HEAD_STOCK=(-W,-7.25,-3.12,1.05,5.13,9.21,W)
SILL_STOCK=(-W,-8.21,-4.02,-.275,3.802,7.72,W)
PRESSURE_STOCK=(-HALF_OPEN,-6.01,-2.95,.21,3.07,6.12,HALF_OPEN)
WEAR=((-1.32,-.381,.226,.049),(2.33,-.314,.148,-.063),(2.58,-.355,.163,.033))
# Paired polished areas along the near lip where forearms rest.
ELBOWS=((-6.16,.17,.48),(-4.57,.28,.76),(-4.18,.105,.90),(-3.31,.29,.71),
        (-2.79,.17,.43),(-1.38,.245,.68),(-.88,.23,.57),(.57,.22,.8),
        (2.40,.27,.92),(3.13,.27,.58),(4.31,.24,.71),(4.73,.15,.51))
# Chair wear is indexed by (row, column). Aisle wear and failed lamps
# use (aisle, riser). On the fixed backs a patch spans two loft stations.
PARTLY_OPEN = 19
FOLDS = set(random.Random(SEED+1).sample(CHAIRS,PARTLY_OPEN))
# Less return spring on ten pans, three pairs left down together.
LOW = {(1,-9),(1,-5),(1,2),(2,-4),(2,-3),(2,8),(2,9),(3,6),(3,8),(4,-7)}
REUPHOLSTERED = {(1,-7),(1,-2),(1,3),(1,4),(2,-4),(2,1),(2,8),
                 (3,-2),(3,5),(3,9),(4,-3),(4,2),(4,3)}
WASHED = {(1,-9),(1,-3),(1,-1),(2,2),(2,3),(2,9),(3,-7),
          (3,-1),(3,4),(4,-5),(4,4)}
PULLED = {(1,0):1,(2,-3):-1,(4,1):1,(4,6):-1}
BRUISES = {(2,-7),(3,-6),(3,7),(4,-7),(4,6)}
OPEN_SLIDES = {(2,-7),(2,6),(3,7),(4,-6)}
PATCHED = {(4,0):(13.37,14.93),(4,5):(8.34,9.49)}
FADED = {(0,2),(0,4),(0,5),(1,3),(1,4),(1,6)}
LIFTED = {(0,4),(1,4),(1,5)}
DEAD = {(0,4),(1,2)}
# In order, the warm grazing light, cooler bevel and soft aisle pool.
GRAZE_W = 15.
WASH_W = 3.12
SPILL_W = 4.
EXIT_X = 8.74
DYE_LOTS=8
SCUFFS={(4,-2):(12.39,.194,1.33,.087),(4,1):(7.48,.476,2.45,-.069),
        (4,6):(14.64,.087,1.12,.133),(3,-1):(8.60,.082,1.55,.066)}
# A few shop replacements cut across a darker leaf of veneer.
RECUT={(1,-7),(1,6),(2,1),(2,5),(3,-4),(3,8),(4,-3),(4,2),(4,8)}
STATIONS=(-1.,-.992,-.975,-.947,-.911,-.869,-.81,-.74,-.62,-.48,-.32,-.16,0,
           .16,.32,.48,.62,.74,.81,.869,.911,.947,.975,.992,1.)
# Vertex offsets along each padded back before the seam is inset.
PLY_START=21
SEAM_STEPS=(12.3,12.4,12.6,12.8)
HINGE=.374
PIVOT=.032

ORIGIN = (0.,0.,0.)

def grade(j):
    return FLOOR + RISE*j

def nose(j):
    return Y - j*PITCH

# Small static meshes by function. Seats are instances of local geometry.
def put(label, data, pos=ORIGIN, rot=ORIGIN):
    ob = bpy.data.objects.new(PFX+label, data)
    col.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = rot
    return ob

class Forms:
    """Loft between planar rings, with optional separate faces along a band."""
    def __init__(self):
        self.v, self.f, self.slots, self.smooth = [], [], [], []

    def face(self,inds,mat,smooth=False):
        self.f.append(tuple(inds))
        self.slots.append(mat)
        self.smooth.append(smooth)

    def loft(self,rings,mat,smooth=False,bands=None,caps=True,belts=None):
        n=len(rings[0])
        start=len(self.v)
        if caps: self.face(range(start+n-1,start-1,-1),mat)
        for j,ring in enumerate(rings):
            k=len(self.v)
            self.v.extend(ring)
            if j:
                surface=belts.get(j-1,mat) if belts else mat
                for i in range(n):
                    a,b=k+i,k+(i+1)%n
                    self.face((a-n,b-n,b,a),bands.get(i,surface) if bands else surface,smooth)
        if caps: self.face(range(k,k+n),mat)

    def box(self,loc,size,mat):
        x,y,z=loc
        a,b,c=[d*.5 for d in size]
        self.loft([[(x-a,y-b,h),(x+a,y-b,h),(x+a,y+b,h),(x-a,y+b,h)] for h in (z-c,z+c)],mat)

    def profile(self,lo,hi,yz,mat):
        self.loft([[(x,y,z) for y,z in yz] for x in (lo,hi)],mat)

    def tube(self,points,radius,mat,n=10):
        ps=list(map(Vector,points))
        rings=[]
        v=None
        for j,p in enumerate(ps):
            w=(ps[min(len(ps)-1,j+1)]-ps[max(0,j-1)]).normalized()
            if v is None:
                v=Vector((1,0,0)) if abs(w.x)<.9 else Vector((0,1,0))
            v=(v-w.dot(v)*w).normalized()
            u=w.cross(v)
            rings.append([p+radius*(cos(tau*k/n)*v+sin(tau*k/n)*u) for k in range(n)])
        self.loft(rings,mat,True)

    def data(self,name):
        me=bpy.data.meshes.new(PFX+name)
        me.from_pydata(self.v,[],self.f)
        slots=list(dict.fromkeys(self.slots))
        for key in slots: me.materials.append(mats[key])
        ids={key:k for k,key in enumerate(slots)}
        me.polygons.foreach_set("material_index",[ids[key] for key in self.slots])
        me.polygons.foreach_set("use_smooth",self.smooth)
        me.update()
        return me

    def build(self,name,edge=0,pos=ORIGIN,rot=ORIGIN):
        return soften(put(name,self.data(name),pos,rot),edge)

def soften(ob,edge):
    if edge:
        b=ob.modifiers.new("Eased edges",'BEVEL')
        b.width=edge
        b.segments=2
        b.use_clamp_overlap=True
        b.harden_normals=True
    return ob

def box(name,pos,dim,mat,edge=0,rot=ORIGIN):
    key=(dim,mat)
    if key not in stock:
        part=Forms()
        part.box(ORIGIN,dim,mat)
        stock[key]=part.data(name)
    return soften(put(name,stock[key],pos,rot),edge)

def finish(key,hex6,rough=.56,metal=0,lit=0,var=0):
    mat=bpy.data.materials.new(PFX+('EMIT_' if lit else '')+key)
    mat.use_nodes=True
    mat.diffuse_color=shared._rgba(hex6)
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=mat.diffuse_color
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if lit:
        p.inputs['Emission Color'].default_value=mat.diffuse_color
        p.inputs['Emission Strength'].default_value=lit
        mat.cycles.emission_sampling='NONE'
    if var:
        craft.vary(mat,hue=.011,value=var,rough=.14,scale=4.7,seed=len(mats))
    mats[key]=mat
    return p

def fabric():
    """The photographed nap, recoloured. A cloth coordinate on each
    roll marks the places where hands flatten the pile over time."""
    for key,shade,bleached in (
        ('Moquette','4C4544','948476'),('Replacement','64493B','9D7863')):
        p=finish(key,shade,.65)
        p.inputs['Sheen Weight'].default_value=.35
        p.inputs['Sheen Roughness'].default_value=.405
        p.inputs['Sheen Tint'].default_value=shared._rgba('B9AFA7')
        if not PHOTO_CLOTH:
            craft.vary(mats[key],hue=.012,value=.24,rough=.13,scale=5,seed=SEED%19)
            continue
        nt=mats[key].node_tree
        link=nt.links.new
        def node(kind,x,y):
            n=nt.nodes.new('ShaderNode'+kind)
            n.location=(x,y)
            return n
        # Offset the image per chair. 0.284 m is the photographed scale.
        tc=node('TexCoord',-1600,170)
        oi=node('ObjectInfo',-1600,-150)
        add=node('VectorMath',-1390,130)
        add.operation='ADD'
        link(tc.outputs['Object'],add.inputs[0])
        link(oi.outputs['Random'],add.inputs[1])
        coords=node('VectorMath',-1190,130)
        coords.operation='SCALE'
        coords.inputs['Scale'].default_value=1/.284
        link(add.outputs[0],coords.inputs[0])
        nap=node('TexImage',-1000,130)
        nap.image=assets.image(assets.path('velour_velvet','color'),'sRGB')
        nap.projection='BOX'
        nap.projection_blend=.25
        link(coords.outputs[0],nap.inputs['Vector'])
        red=node('SeparateColor',-700,135)
        link(nap.outputs[0],red.inputs[0])
        gain=node('MapRange',-525,135)
        gain.inputs[1].default_value=.346
        gain.inputs[2].default_value=.491
        gain.inputs[3].default_value=.27
        gain.inputs[4].default_value=1.72
        link(red.outputs[0],gain.inputs[0])
        wear=node('Attribute',-1000,475)
        wear.attribute_name=PFX+'Press'
        dye=node('MixRGB',-535,487)
        dye.inputs[1].default_value=shared._rgba(shade)
        dye.inputs[2].default_value=shared._rgba(bleached)
        link(wear.outputs['Fac'],dye.inputs[0])
        cloth=node('VectorMath',-289,409)
        cloth.operation='SCALE'
        link(dye.outputs[0],cloth.inputs[0])
        link(gain.outputs[0],cloth.inputs['Scale'])
        # Bolt-to-bolt dye and the direction of the brushed pile are
        # particular to the cover, independent of the pressure marks.
        finish_dye=node('VectorMath',-100,465)
        finish_dye.operation='MULTIPLY'
        link(oi.outputs['Color'],finish_dye.inputs[0])
        link(cloth.outputs[0],finish_dye.inputs[1])
        link(finish_dye.outputs[0],p.inputs['Base Color'])
        # Velvet pressure changes the direction of the reflected light.
        # Leave nap in the low spots, polish the wear patch across the crest.
        sheen=node('MapRange',-285,-346)
        sheen.inputs[1].default_value=.39
        sheen.inputs[2].default_value=1.55
        sheen.inputs[3].default_value=.084
        sheen.inputs[4].default_value=.54
        link(gain.outputs[0],sheen.inputs[0])
        brushed=node('Math',-91,-344)
        brushed.operation='MULTIPLY_ADD'
        brushed.inputs[1].default_value=-.2
        brushed.use_clamp=True
        link(wear.outputs['Fac'],brushed.inputs[0])
        link(sheen.outputs[0],brushed.inputs[2])
        link(brushed.outputs[0],p.inputs['Sheen Weight'])
        rough=node('Math',-285,136)
        rough.operation='MULTIPLY_ADD'
        rough.inputs[1].default_value=-.24
        rough.inputs[2].default_value=.896
        link(gain.outputs[0],rough.inputs[0])
        link(rough.outputs[0],p.inputs['Roughness'])
        fibre=node('Bump',-282,-91)
        fibre.inputs['Strength'].default_value=.42
        fibre.inputs['Distance'].default_value=.0012
        link(gain.outputs[0],fibre.inputs['Height'])
        link(fibre.outputs[0],p.inputs['Normal'])

def pack_maps(before):
    for im in set(bpy.data.images)-before:
        folder,file=im.filepath.split('/')[-2:]
        im.name=PFX+folder+'_'+file
        if not im.packed_file: im.pack()

def timber():
    """Rotations follow the stock. The sill is mostly read by its reflection."""
    for name,shade,plane,angle,tint,value,rough in (
        ('Lacquer','765540','z',89.53,(1.,.91,.8),.46,-.028),
        ('Head_veneer','694D3A','y',89.15,(.96,.93,.81),.45,.11),
        ('Shell','776350','y',0,(.72,.94,1.07),.58,.088),
        ('Panels','6A605A','y',0,(.59,.79,1.16),.55,.20)):
        if not PHOTO_WOOD:
            finish(name,shade,.37+rough,var=.18)
            continue
        long_cut=name in ('Head_veneer','Lacquer')
        mat=assets.pbr(PFX+name,'oak_veneer_01',mapping='object',axis=plane,rotation_deg=angle,
                       scale_m=1.83,variation=.176,tint=tint,value=value,
                       break_tiling=.225 if long_cut else 0.,
                       rough_scale=.65,rough_add=rough,saturation=.76,
                       relief_mm=.29,bump_strength=.5,ao=.4)
        mat.diffuse_color=shared._rgba(shade)
        if long_cut:
            # The strips are sawn just off the grain. The slight runout
            # lets it cross the trim before any part of the leaf repeats.
            mat.node_tree.nodes['ASSET_mapping'].inputs['Scale'].default_value=(.383,.647,1.)
        if name=='Panels':
            mat.node_tree.nodes['ASSET_mapping'].inputs['Scale'].default_value=(.57,.86,1.)
        if name=='Shell':
            # Thinner leaves on the moulded ply than on the wall panelling.
            mat.node_tree.nodes['ASSET_mapping'].inputs['Scale'].default_value=(.89,1.19,1.)
            assets.imperfect(mat,'acg_surfaceimperfections003',amount=.17,
                             scale_m=.364,seed=37,darken=.12)
            craft.vary(mat,hue=.012,value=.25,rough=.08,scale=5.2,seed=86)
            ply_finish(mat)
        mats[name]=mat

def ply_finish(mat):
    """Breaks in the dark stain where fingers and bags have rubbed the
    upper edge of the plywood. Follow its bent rim, not a world height."""
    nt=mat.node_tree
    link=nt.links.new
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def linear(src,a,b,x,y):
        n=node('Math',x,y)
        n.operation='MULTIPLY_ADD'
        link(src,n.inputs[0])
        n.inputs[1].default_value=a
        n.inputs[2].default_value=b
        return n.outputs[0]
    p=craft.principled(mat)
    info=node('ObjectInfo',-850,-1090)
    # The object alpha carries stock history independently of the fabric dye.
    recut=node('Math',-640,-1190)
    recut.operation='LESS_THAN'
    link(info.outputs['Alpha'],recut.inputs[0])
    recut.inputs[1].default_value=.32
    turn=node('CombineXYZ',-185,-1020)
    angle=node('Math',-392,-1020)
    angle.operation='MULTIPLY_ADD'
    link(recut.outputs[0],angle.inputs[0])
    angle.inputs[1].default_value=pi/2
    link(linear(info.outputs['Random'],.134,-.067,-650,-935),angle.inputs[2])
    link(angle.outputs[0],turn.inputs[2])
    mapping=nt.nodes['ASSET_mapping']
    link(turn.outputs[0],mapping.inputs['Rotation'])
    stained=node('VectorMath',1060,-835)
    stained.operation='SCALE'
    link(p.inputs['Base Color'].links[0].from_socket,stained.inputs[0])
    link(linear(info.outputs['Alpha'],.58,.59,810,-990),stained.inputs['Scale'])
    wear=node('Attribute',190,-1280)
    wear.attribute_name=PFX+'Rim'
    grain=node('TexNoise',385,-985)
    link(mapping.outputs[0],grain.inputs[0])
    grain.inputs['Scale'].default_value=26.
    grain.inputs['Detail'].default_value=4.
    grain.inputs['Roughness'].default_value=.64
    rub=node('Math',810,-1230)
    rub.operation='MULTIPLY'
    link(wear.outputs['Fac'],rub.inputs[0])
    link(linear(grain.outputs[0],3.85,-1.58,604,-1010),rub.inputs[1])
    rub.use_clamp=True
    mix=node('MixRGB',1290,-810)
    link(rub.outputs[0],mix.inputs[0])
    link(stained.outputs[0],mix.inputs[1])
    mix.inputs[2].default_value=shared._rgba('B28B62')
    link(mix.outputs[0],p.inputs['Base Color'])
    polish=node('Math',1290,-1060)
    polish.operation='MULTIPLY_ADD'
    link(rub.outputs[0],polish.inputs[0])
    polish.inputs[1].default_value=-.21
    link(p.inputs['Roughness'].links[0].from_socket,polish.inputs[2])
    link(polish.outputs[0],p.inputs['Roughness'])

def stain(mat):
    """A dark translucent stain on the vertical sheets. The unfilled grain
    still catches light through the thin finish. Dust sits along the stop."""
    nt=mat.node_tree
    p=craft.principled(mat)
    link=nt.links.new
    def make(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    glaze=make('MixRGB',1110,540)
    glaze.inputs[0].default_value=.52
    link(p.inputs['Base Color'].links[0].from_socket,glaze.inputs[1])
    glaze.inputs[2].default_value=shared._rgba('474646')
    tx=make('TexCoord',350,1130)
    xyz=make('SeparateXYZ',555,1140)
    link(tx.outputs['Generated'],xyz.inputs[0])
    # Half of the sheets could be installed upside down. Shade both edges.
    ramp=make('ValToRGB',760,1150)
    link(xyz.outputs['Z'],ramp.inputs[0])
    cr=ramp.color_ramp
    for pos,tone in ((0.,.36),(.009,.57),(.07,1.),(.935,1.),(.99,.56),(1.,.35)):
        el=cr.elements[int(pos)] if pos in (0.,1.) else cr.elements.new(pos)
        el.color=(tone,tone,tone,1)
    blot=make('TexNoise',595,1450)
    link(tx.outputs['Object'],blot.inputs[0])
    blot.inputs['Scale'].default_value=3.8
    blot.inputs['Detail'].default_value=3
    vary=make('Math',850,1410)
    vary.operation='MULTIPLY_ADD'
    link(blot.outputs[0],vary.inputs[0])
    vary.inputs[1].default_value=.52
    vary.inputs[2].default_value=.73
    for j,factor in enumerate((ramp.outputs[0],vary.outputs[0])):
        step=make('VectorMath',1330+185*j,705)
        step.operation='SCALE'
        link(glaze.outputs[0],step.inputs[0])
        link(factor,step.inputs['Scale'])
        glaze=step
    link(glaze.outputs[0],p.inputs['Base Color'])
    p.inputs['Specular IOR Level'].default_value=.26

def handled_edge():
    """Polish where visitors lean over the ledge. The rear of the board
    retains the duller factory varnish right up to the glazing bar."""
    mat=mats['Lacquer']
    tree=mat.node_tree
    link=tree.links.new
    p=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    tc=node('TexCoord',-1000,-1610)
    split=node('SeparateXYZ',-795,-1610)
    link(tc.outputs['Object'],split.inputs[0])
    noise=node('TexNoise',-795,-1810)
    noise.inputs['Scale'].default_value=3.7
    noise.inputs['Detail'].default_value=4.
    link(tc.outputs['Object'],noise.inputs[0])
    # A wavy front to the polish, narrow where the nap of the wiping
    # cloth scarcely reaches and broader at the common hand positions.
    border=node('Math',-550,-1630)
    border.operation='MULTIPLY_ADD'
    link(noise.outputs[0],border.inputs[0])
    border.inputs[1].default_value=.52
    link(split.outputs['Y'],border.inputs[2])
    reach=node('MapRange',-305,-1630)
    for i,value in enumerate((-.055,-.19,0.,1.),1):
        reach.inputs[i].default_value=value
    link(border.outputs[0],reach.inputs[0])
    # One smooth curve in real metres spans all six boards. This keeps
    # adjacent stains continuous across the hairline scarf joints.
    point=node('NewGeometry',-1120,-2170)
    world=node('SeparateXYZ',-911,-2180)
    link(point.outputs['Position'],world.inputs[0])
    norm=node('Math',-721,-2130)
    norm.operation='MULTIPLY_ADD'
    norm.inputs[1].default_value=1./(W*2)
    norm.inputs[2].default_value=.5
    link(world.outputs['X'],norm.inputs[0])
    worn=node('FloatCurve',-520,-2140)
    link(norm.outputs[0],worn.inputs['Value'])
    worn.mapping.initialize()
    spots=worn.mapping.curves[0]
    spots.points[1].location=(1.,0.)
    for x,width,wipe in ELBOWS:
        for delta,power in ((-width,0.),(0.,wipe),(.95*width,0.)):
            spots.points.new(.5+(x+delta)/(2*W),power).handle_type='AUTO_CLAMPED'
    worn.mapping.update()
    patch=node('Math',-211,-2060)
    patch.operation='MULTIPLY'
    link(worn.outputs[0],patch.inputs[0])
    link(reach.outputs[0],patch.inputs[1])
    fade=node('Math',-167,-1850)
    fade.operation='MULTIPLY_ADD'
    link(reach.outputs[0],fade.inputs[0])
    fade.inputs[1].default_value=.315
    link(patch.outputs[0],fade.inputs[2])
    gloss=node('Math',-70,-1630)
    gloss.operation='MULTIPLY_ADD'
    link(fade.outputs[0],gloss.inputs[0])
    gloss.inputs[1].default_value=-.32
    link(p.inputs['Roughness'].links[0].from_socket,gloss.inputs[2])
    limit=node('Math',155,-1630)
    limit.operation='MAXIMUM'
    link(gloss.outputs[0],limit.inputs[0])
    limit.inputs[1].default_value=.14
    link(limit.outputs[0],p.inputs['Roughness'])
    patina=node('MixRGB',-43,-1410)
    patina.blend_type='MULTIPLY'
    link(reach.outputs[0],patina.inputs[0])
    link(p.inputs['Base Color'].links[0].from_socket,patina.inputs[1])
    patina.inputs[2].default_value=(.78,.67,.54,1.)
    thin=node('MixRGB',157,-1320)
    thin.blend_type='MULTIPLY'
    link(patch.outputs[0],thin.inputs[0])
    link(patina.outputs[0],thin.inputs[1])
    thin.inputs[2].default_value=(2.32,2.57,2.39,1.)
    link(thin.outputs[0],p.inputs['Base Color'])

def broadloom():
    """Low traffic pile and compressed, lightened runs on six landings."""
    for name,shade,gain in (('Broadloom','49443E',1.74),('Worn','60574D',2.53)):
        if not PHOTO_CARPET:
            finish(name,shade,.84,var=.25)
            continue
        mat=assets.pbr(PFX+name,'dirty_carpet',scale_m=.60,
                       variation=.12,tint=(.98,1.,1.06),value=gain,saturation=.58,
                       rough_scale=.72,rough_add=.17,relief_mm=.92,bump_strength=.45,
                       ao=.38,break_tiling=0.)
        mat.diffuse_color=shared._rgba(shade)
        mats[name]=mat

def palette():
    finish('Carbon',shared.CARBON,.72)
    finish('Rubber','252423',.69)
    finish('Brushed',shared.DURAL,.39,.81,var=.12)
    finish('Anodized','675E53',.36,.62,var=.19)
    timber()
    # A few sheets cut from a narrower, cooler veneer leaf.
    if PHOTO_WOOD:
        other=assets.pbr(PFX+'Close_grain','oak_veneer_01',mapping='object',axis='y',
            scale_m=1.48,variation=.20,tint=(.53,.77,1.35),value=.50,
            rough_scale=.65,rough_add=.243,saturation=.71,relief_mm=.29,
            bump_strength=.50,ao=.4)
        other.node_tree.nodes['ASSET_mapping'].inputs['Scale'].default_value=(.79,1.02,1.)
        other.diffuse_color=shared._rgba('655F5B')
        mats['Close_grain']=other
        for name in ('Panels','Close_grain'):
            stain(mats[name])
    finish('Alloy','827E73',.363,.72,var=.21)
    finish('Bright_nose','949991',.34,.79,var=.26)
    if WIPE_SCARS:
        for name,amount,scale in (('Lacquer',.298,.92),('Bright_nose',.2,.88)):
            assets.imperfect(mats[name],'acg_surfaceimperfections003',amount=amount,
                scale_m=scale,seed=SEED%177,darken=.073)
        handled_edge()
    finish('Glass_edge','41615B',.108,.71,var=.17)
    finish('Collar','978470',.338,.61,var=.21)
    finish('Insert','645D54',.465,.54,var=.19)
    finish('Oxidized','524239',.52,.29,var=.21)
    finish('Rubbed','AD8460',.54,var=.26)
    finish('Grip','5E5550',.285,.63,var=.27)
    finish('Rail','484342',.37,.36,var=.18)
    finish('Stove enamel','343538',.47,.28,var=.12)
    finish('Vent','5A5853',.46,.31,var=.19)
    finish('Ash','524844',.61,var=.14)
    finish('Ceiling','4D4B48',.82,var=.14)
    finish('Cloth panels','796E64',.79,var=.17)
    finish('Trim','584A3F',.335,var=.27)
    fabric()

    finish('Welt','51382E',.49,var=.21)
    finish('Piping','675447',.48,var=.27)
    finish('Frayed','977760',.75,var=.33)
    finish('Nickel','AAA399',.32,.68,var=.19)
    finish('Repair','382921',.43,var=.20)
    broadloom()
    finish('Nosing','797268',.51,.16,var=.23)
    finish('Heel','343436',.66,var=.21)
    finish('Pilots','EFA15A',.38,lit=.126)
    finish('Guide','E3AC73',.39,lit=.053)
    finish('Slots','F3C690',.57,lit=.26)

def area(label,loc,aim,size,power,color,spread):
    d=bpy.data.lights.new(PFX+'LAMP_'+label,'AREA')
    d.shape='RECTANGLE'
    d.size,d.size_y=size
    d.energy=power
    d.color=color
    d.spread=radians(spread)
    d.cycles.max_bounces=1
    r=(Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    return put('LAMP_'+label,d,loc,r)

def lamps():
    """Cut-off channel over the left service aisle, grazing the rolled seat
    edges. Two spill pools represent the head reflection and right rail."""
    p=(AISLES[0]-.68,Y-7.39,grade(7)+2.24)
    ob=area('Aisle_return',p,(1.42,Y-3.46,grade(2)+1.03),
            (2.33,.255),GRAZE_W,(1.,.679,.45),53.)
    # Cloak the channel on its gallery side. Its broad spill is taken at
    # the outside of the baffle, with no luminous aperture facing the lens.
    mat=ob.rotation_euler.to_matrix()
    shroud=Forms()
    shroud.box((0,0,.091),(2.51,.397,.099),'Stove enamel')
    shroud.box((0,0,.036),(2.36,.313,.018),'Cloth panels')
    for s in SIDES:
        shroud.box((0,s*.184,.053),(2.47,.02,.1),'Rail')
        shroud.box((s*1.215,0,.054),(.039,.367,.094),'Rail')
    shroud.build('Return_baffle',.004,p,ob.rotation_euler)
    supports=Forms()
    for s in SIDES:
        x,y,z=Vector(p)+mat@Vector((s*.92,0,.103))
        supports.tube([(x,y,z),(x,y,CEIL-.043)],.011,'Rail',8)
        supports.tube([(x,y,CEIL-.073),(x,y,CEIL-.043)],.046,'Stove enamel',10)
    supports.build('Return_hangers')
    # A long elliptical spill draws out a soft end to the reflection.
    head=area('Head_bounce',(.76,Y-1.68,TOP+.30),(.76,Y-.22,TOP+.29),
              (11.8,.255),WASH_W,(.79,.86,.95),94.)
    head.data.shape='ELLIPSE'
    head.rotation_euler.rotate_axis('Z',radians(-1.15))
    # A broad warm reflection follows the curved end of the right rail.
    area('Right_spill',(AISLES[1]+.88,Y-7.04,grade(7)+.84),(AISLES[1]-.35,Y-4.45,grade(4)+.68),
         (1.865,.23),SPILL_W,(1.,.602,.356),112.)

def acoustic_ceiling(mid,length):
    # Four felt sections, dark inserted T-bars, two return slots in each.
    # Nothing hangs into the rear camera envelope.
    box('Ceiling',(0,mid,CEIL+.113),(W*2,length,.226),'Ceiling')
    pitch=2*W/ACOUSTIC_STRIPS
    for i in range(ACOUSTIC_STRIPS):
        x=(i-1.5)*pitch
        box('Acoustic_strip',(x,mid,CEIL-.026),(pitch-.025,length,.052),
            'Cloth panels',.004)
        trim=Forms()
        for k in range(1,5):
            trim.box((pitch*(k/5-.5),0,-.055),(.011,length-.006,.009),'Ash')
        for k in range(1,25):
            trim.box((0,length*(k/25-.5),-.058),(pitch-.01,.011,.009),'Ash')
        for end in SIDES:
            trim.box((0,end*(length/2-.066),-.048),(pitch,.129,.045),'Stove enamel')
            for slot in range(3):
                trim.box((0,end*(length/2-.028-.038*slot),-.071),(pitch-.36,.021,.006),'Carbon')
        trim.build('Ceiling_reveals',0,(x,mid,CEIL))

def side_wall(sign,mid,length):
    box('Side',(sign*(W+.11),mid,CEIL*.5),(.22,length,CEIL),'Ash')
    box('Side_head',(sign*(W-.036),mid,CEIL-.111),(.072,length,.15),'Head_veneer',.003)
    # Butt joints over a continuous return. The skirting follows the rises.
    lining=Forms()
    for j in range(ROWS+1):
        span=PITCH if j<ROWS else LAND-END
        p=nose(j)-span/2
        z=grade(j)
        lining.box((sign*(W-.046),p,z+.055),(.092,span-.002,.112),'Rubber')
        lining.box((sign*(W-.029),p,z+.562),(.062,span-.009,.916),'Ash')
        lining.box((sign*(W-.041),p,z+1.032),(.089,span-.004,.041),'Anodized')
        lining.box((sign*(W-.021),p,(z+1.05+CEIL-.178)*.5),
            (.044,span-.009,CEIL-z-1.228),'Cloth panels')
    lining.build('Wall_lining',.002)

def shell():
    """A continuous slab beyond the room, with full depth at the corners."""
    length=Y-END
    mid=(Y+END)*.5
    box('Rear',(0,END-.115,CEIL*.5),(W*2+.44,.23,CEIL),'Ash')
    box('Landing',(0,(END+LAND)*.5,LEVEL*.5),(W*2,LAND-END,LEVEL),'Broadloom')
    acoustic_ceiling(mid,length)
    for sign in SIDES:
        side_wall(sign,mid,length)
    rail=Forms()
    outside=EXIT_X+.621
    for left,right in ((-W,-outside),(-EXIT_X+.621,EXIT_X-.621),(outside,W)):
        rail.box(((left+right)*.5,END+.037,LEVEL+.091),(right-left,.078,.183),'Rubber')
        rail.box(((left+right)*.5,END+.024,LEVEL+.624),(right-left,.05,.888),'Panels')
        rail.box(((left+right)*.5,END+.03,LEVEL+1.084),(right-left,.069,.032),'Anodized')
    rail.build('Landing_skirt',.003)

def doors():
    """Recessed exits to the internal passage. No signs in the viewing room."""
    for s in SIDES:
        x=s*EXIT_X
        p=(x,END,LEVEL)
        box('Door_rebate',(x,END+.023,LEVEL+1.104),(1.228,.048,2.208),'Carbon')
        surround=Forms()
        for sign in SIDES:
            surround.box((sign*.581,.054,1.078),(.073,.111,2.156),'Stove enamel')
            surround.box((sign*.543,.079,1.078),(.006,.044,2.156),'Rubber')
        surround.box((0,.055,2.193),(1.233,.116,.079),'Stove enamel')
        surround.build('Door_frame',.003,p)
        box('Door_leaf',(x,END+.073,LEVEL+1.081),(1.07,.065,2.126),'Panels',.0035)
        box('Kick',(x,END+.106,LEVEL+.161),(1.049,.008,.263),'Anodized',.002)
        # An imperfect light leak between sweep and shallow threshold.
        box('Light_leak',(x,END+.092,LEVEL+.01),(1.054,.012,.014),'Slots')
        box('Threshold',(x,END+.121,LEVEL+.003),(1.075,.146,.006),'Alloy',.0014)
        mechanism=Forms()
        for k in range(3):
            z=.21+.845*k
            mechanism.box((s*.528,.111,z),(.079,.014,.125),'Rail')
            mechanism.tube([(s*.54,.117,z-.061),(s*.54,.117,z+.061)],.012,'Alloy',9)
        for side in SIDES:
            mechanism.box((side*.427,.116,1.045),(.12,.027,.248),'Anodized')
            mechanism.box((side*.427,.159,1.045),(.076,.071,.128),'Rail')
            for h in (.948,1.147):
                mechanism.tube([(side*.427,.123,h),(side*.427,.135,h)],.007,'Alloy',8)
        mechanism.box((s*.245,.139,2.046),(.306,.073,.071),'Stove enamel')
        mechanism.tube([(s*.318,.124,2.055),(s*.35,.231,2.115),(-s*.033,.12,2.177)],
                       .013,'Rail',8)
        mechanism.build('Panic_latch',0,p)
        box('Push_bar',(x,END+.196,LEVEL+1.045),(.926,.055,.071),'Brushed',.013)

def rail_sticks(name,breaks,profile,mat,edge,gap=.003):
    """Stock lengths with hairline scarf gaps against a darker ground."""
    for l,r in zip(breaks,breaks[1:]):
        shape=Forms()
        length=(r-l-gap)*.5
        shape.profile(-length,length,profile,mat)
        shape.build(name,edge,((r+l)*.5,Y,0))

def fasteners(name,xs,y,z,rad=.006,up=False):
    heads=Forms()
    for i,x in enumerate(xs):
        if up:
            pt=(x,Y+y,z-.002)
            end=(x,Y+y,z+.0018)
        else:
            pt=(x,Y+y+.002,z)
            end=(x,Y+y-.0018,z)
        heads.tube([pt,end],rad,'Anodized' if i%17 else 'Rail',9)
    heads.build(name)

def sill_scuffs():
    """Three tracks from something dragged across the visitor lip."""
    rng=random.Random(SEED+22)
    for j,(x,y,w,a) in enumerate(WEAR):
        scratch=Forms()
        for k in range(5):
            yy=y+.0066*k+.0025*rng.random()
            cx=x+rng.uniform(-.045,.051)
            size=w*rng.uniform(.35,1.)
            thick=.00185+.00375*rng.random()
            track=[]
            for i in range(7):
                v=(i-3)/6
                cy=yy+v*a+v*v*.024+rng.uniform(-.0006,.0006)
                dy=thick*(.16+sin(pi*i/6))
                cz=LEDGE+.00017+.00015*rng.random()
                track.append([(cx+v*size,Y+cy+dy*q,cz+d) for q,d in
                              ((-1,-.0008),(1,-.0008),(.97,0),(-.64,0))])
            scratch.loft(track,'Rubbed' if k in (0,2,3) else 'Oxidized')
        scratch.build('Sill_scuff_%d'%j)

def channel_clips():
    """Folded bronze splices hold the lower glazing strip. All hardware
    sits below the sill datum. Nothing over the open sightline."""
    clip=Forms()
    clip.profile(-.081,.081,[(-.155,.003),(-.144,.003),(-.142,.021),(-.114,.021),
              (-.100,.033),(-.086,.033),(-.085,.039),(-.101,.039),(-.116,.027),
              (-.149,.027),(-.155,.022)],'Collar')
    for s in SIDES:
        x=s*.057
        clip.tube([(x,-.13,.025),(x,-.13,.028)],.011,'Rail',12)
        clip.tube([(x,-.13,.027),(x,-.13,.031)],.008,'Nickel',10)
        clip.tube([(x-.006,-.13,.031),(x+.006,-.13,.031)],.0009,'Carbon',4)
    me=clip.data('Splice')
    for x in (-6.01,-2.95,3.07,6.12):
        soften(put('Bead_splice',me,(x,Y,LEDGE)),.0012)

    # Flush inspection covers at the two ends of the service raceway.
    for sign in SIDES:
        x=sign*3.5*(2*W/PANELS)
        cover=Forms()
        cover.box((0,0,0),(.258,.011,.138),'Rubber')
        cover.box((0,-.005,0),(.251,.009,.131),'Insert')
        for s in SIDES:
            cover.tube([(.106*s,-.008,0),(.106*s,-.013,0)],.007,'Nickel',9)
        for i in range(4):
            cover.box((0,-.01,.021*i-.033),(.137,.003,.008),'Carbon')
            cover.box((0,-.013,.021*i-.026),(.142,.01,.008),'Anodized')
        cover.build('Chase_plate',.0016,(x,Y-.258,LEDGE-.223),(0,.012*sign,0))

def sill():
    box('Parapet',(0,Y-.117,(LEDGE-.071)*.5),(W*2,.234,LEDGE-.071),'Ash')
    box('Subcap',(0,Y-.185,LEDGE-.057),(W*2,.346,.039),'Carbon',.003)
    # A flush gallery face over the internal structure. Felt to deaden noise.
    panel_strip('Parapet_liner',FLOOR+.105,LEDGE-.094,.243,.022,'Cloth panels')
    box('Kick_base',(0,Y-.248,FLOOR+.05),(W*2,.028,.101),'Rail',.003)
    box('Drip',(0,Y-.384,LEDGE-.059),(W*2,.066,.037),'Head_veneer',.004)
    rail_sticks('Sill',SILL_STOCK,
        [(-.45,LEDGE-.042),(-.445,LEDGE-.051),(-.431,LEDGE-.056),
         (-.01,LEDGE-.056),(0,LEDGE-.043),(0,LEDGE),(-.42,LEDGE),
         (-.433,LEDGE-.001),(-.444,LEDGE-.005),(-.451,LEDGE-.014),
         (-.453,LEDGE-.024)],
         'Lacquer',.003)
    rail_sticks('Lip_inlay',SILL_STOCK,[
        (-.455,LEDGE-.038),(-.449,LEDGE-.041),(-.447,LEDGE-.029),
        (-.453,LEDGE-.027),(-.455,LEDGE-.031)],'Alloy',.0013)
    # Pressure beads on a continuous setting bed. Keep the centre clear.
    box('Sill_bed',(0,Y-.083,LEDGE+.005),(2*HALF_OPEN,.132,.010),'Rubber',.002)
    rail_sticks('Sill_pressure_bead',PRESSURE_STOCK,
        [(-.143,LEDGE+.009),(-.083,LEDGE+.009),(-.083,LEDGE+.034),
         (-.097,LEDGE+.034),(-.113,LEDGE+.023),(-.143,LEDGE+.023)],'Alloy',.0018)
    box('Sill_edge',(0,Y-.070,LEDGE+.025),(2*HALF_OPEN,.018,.034),'Glass_edge',.002)
    box('Sill_seal',(0,Y-.082,LEDGE+.022),(2*HALF_OPEN,.01,.031),'Rubber',.002)
    box('Sill_rib',(0,Y-.059,LEDGE+.024),(2*HALF_OPEN,.009,.03),'Carbon',.001)
    box('Sill_outer_bead',(0,Y-.037,LEDGE+.020),(2*HALF_OPEN,.036,.029),'Anodized',.003)
    fasteners('Sill_screws',[x for x in (.5*i+.075 for i in range(-18,19))
              if all(abs(x-p)>.095 for p in PRESSURE_STOCK)],-.127,LEDGE+.023,.0078,True)
    channel_clips()
    sill_scuffs()

def panel_strip(name,z1,z2,depth,d,mat):
    rng=random.Random(SEED+28)
    width=2*W/PANELS
    for i in range(PANELS):
        x=-W+(i+.5)*width
        dt=rng.uniform(-.0016,.0016)
        rotated=mat=='Panels' and i in (1,4,5,8,11,13,16,17)
        narrow=PHOTO_WOOD and mat=='Panels' and i in (3,6,11,15)
        box(name,(x,Y-depth+dt,(z1+z2)/2),(width-.0055,d,z2-z1),
            'Close_grain' if narrow else mat,.0025,
            (0,(pi if rotated else 0)+rng.uniform(-.001,.001),0))

def wall_registers():
    """High returns recessed into the wooden bulkhead, flanged over the
    face of the panel. A shallow black cavity behind the overlapping vanes."""
    finish('Louvres','A8A299',.45,.38,var=.16)
    for side in SIDES:
        x=side*4.5*2*W/PANELS
        z=TOP+1.116
        r=Forms()
        w=.41
        h=.117
        r.box((0,.004,0),(2*w,.014,2*h),'Carbon')
        for s in SIDES:
            r.box((s*(w-.009),-.002,0),(.018,.025,2*h),'Vent')
            r.box((0,0,s*(h-.009)),(2*w-.036,.022,.018),'Vent')
            for a in SIDES:
                r.tube([(s*(w-.009),-.014,a*.073),(s*(w-.009),-.016,a*.073)],.0047,'Anodized',8)
            r.box((s*.14,-.013,0),(.007,.022,.202),'Vent')
        # The folded lower lips face the tray of reflected light below.
        # Leave the top of the cavity dark between fins.
        for n in range(7):
            at=(n-3)*.027
            reach=.012+(.0018 if side<0 and n==2 else 0.)
            r.profile(-w+.019,w-.019,[(-.023,at+.003),(-.005,at-reach),
                      (-.005,at-reach+.003),(-.019,at+.005),
                      (-.019,at+.010),(-.023,at+.010)],'Louvres')
        r.build('High_return',.0013,(x,Y-.264,z),(0,.001*side,0))

def valance():
    """Angle the underside back from TOP, to clear the running clocks even
    from the high forward end of the S2 camera zone."""
    # The two short end pockets descend to GALLERY_TOP. Set the
    # retainer into a 32 mm rebate between them to clear the top of the
    # clock housing from the most forward, highest rig allowed on S2.
    edge_z=TOP+.032
    h=CEIL-edge_z
    throat=Forms()
    throat.profile(-W,W,[(-.176,edge_z+.035),(0,edge_z),(0,CEIL),(-.176,CEIL)],'Carbon')
    for s in SIDES:
        throat.box((s*(HALF_OPEN-.008),-.077,TOP+.038),(.058,.145,.076),'Rubber')
    throat.build('Valance',0,(0,Y,0))
    box('Header_rail',(0,Y-.221,edge_z+.108),(W*2,.106,.115),'Rail',.006)
    box('Header_liner',(0,Y-.205,edge_z+h*.5+.09),(W*2,.062,h-.182),'Rail')
    panel_strip('Head_panel',edge_z+.219,CEIL-.053,.240,.034,'Panels')
    box('Recess',(0,Y-.251,edge_z+.196),(W*2,.026,.031),'Carbon',.003)
    box('Header_shadow',(0,Y-.267,edge_z+.177),(W*2,.022,.014),'Rail',.002)
    # Finished reveal, separate metal cap and rubber seal. Staggered joints.
    rim=edge_z+.058
    rail_sticks('Head',HEAD_STOCK,
        [(-.339,rim+.041),(-.314,rim+.027),(-.263,rim+.027),
         (-.263,rim+.108),(-.329,rim+.108),(-.339,rim+.096)],
         'Head_veneer',.004)
    rail_sticks('Header_binding',(-W,-7.61,-2.89,1.62,6.24,W),
        [(-.348,rim+.012),(-.331,rim),(-.163,rim-.023),(-.163,rim+.03),
         (-.340,rim+.03),(-.345,rim+.028),(-.348,rim+.017)],'Bright_nose',.0014)
    box('Header_seal',(0,Y-.072,edge_z+.022),(W*2,.027,.024),'Rubber',.002)
    fasteners('Countersinks',[-W+.22+.763*i for i in range(31)],-.339,rim+.068,.0094)
    wall_registers()

def jambs():
    """Deep splayed red oak inner cheeks backed by the plain steel casing."""
    dz=TOP+.119-LEDGE
    center=LEDGE+dz*.5
    gap=HALF_OPEN-.027
    for s in SIDES:
        span=W-HALF_OPEN
        box('Jamb',(s*(W-span*.5),Y-.147,center),(span,.294,dz),'Ash',.005)
        box('Upright',(s*(HALF_OPEN+.056),Y-.305,center),(.148,.052,dz-.005),'Panels',.004)
        box('Pressure_strip',(s*(HALF_OPEN-.012),Y-.078,center),(.025,.104,dz-.068),'Alloy',.003)
        box('Rib',(s*(HALF_OPEN-.025),Y-.074,center),(.011,.035,dz-.068),'Glass_edge',.0015)
        box('Planted_jamb',(s*(gap+.028),Y-.273,center),(.056,.21,dz-.037),'Panels',.006)
        box('Jamb_binding',(s*(gap+.035),Y-.382,center),(.072,.013,dz-.04),'Anodized',.003)

def observation():
    sill()
    jambs()
    valance()

def tiers():
    # Carpeted platforms in the gallery, separated at the aisles.
    a,b=AISLES
    half=RUNNER*.5
    for j in range(ROWS):
        z=grade(j)
        y=nose(j)-PITCH*.5
        box('Tier_%02d'%j,(0,y,z*.5),(W*2,PITCH,z),'Broadloom')
        if j:
            for lo,hi in ((-W,a-half),(a+half,b-half),(b+half,W)):
                box('Toe_%02d'%j,((lo+hi)*.5,nose(j)-.012,z-.009),
                    (hi-lo-.003,.029,.019),'Rubber',.0033)

def tread_trim(lift=0):
    """An extruded rubber facing crimped to a narrow metal carrier."""
    t=Forms()
    shoulder=(RUNNER-.006)*.5
    section=[(-.043,-.007),(-.026,-.013),(.003,-.013),(.003,-.001),
             (.001,.002),(-.005,.004),(-.036,.004),(-.043,.001)]
    rings=[]
    for u in (-1,-.92,-.72,-.45,-.2,0,.32,.62,.83,.97,1.):
        rise=.0098*max(0.,lift*u)**4
        rings.append([(u*shoulder,y+rise*.22,z+rise) for y,z in section])
    t.loft(rings,'Nosing',False,bands={3:'Alloy',4:'Anodized',6:'Heel'})
    for dy in (-.012,-.021,-.03):
        t.loft([[(u*shoulder,dy+b,z+rings[j][5][2]) for b,z in
                 ((-.002,-.001),(.002,-.001),(.001,.0014),(-.001,.0014))]
                for j,u in enumerate((r[0][0]/shoulder for r in rings))],'Heel')
    for s in SIDES:
        a=.0098 if s==lift else 0.
        x=s*(shoulder-.025)
        t.tube([(x,-.017,.002+a),(x,-.017,.005+a)],.005,'Rail',8)
    return t.data('Curled_trim' if lift else 'Tread_binding')

def walkways():
    # Each .435 m tier takes three .145 m risers. The inner landings
    # continue at full height through the crosswalk behind the seats.
    d,a=PITCH/3,RISE/3
    trim={k:tread_trim(k) for k in (-1,0,1)}
    for i,x in enumerate(AISLES):
        for j in range(1,ROWS+1):
            mat='Worn' if (i,j) in FADED else 'Broadloom'
            f=Forms()
            f.profile(-RUNNER*.5,RUNNER*.5,[
                (-d,-.002),(-.038,-.002),(-.038,-RISE-.001),(d*2,-RISE-.001),
                (d*2,.008-a*2),(d,.008-a*2),(d,.008-a),(.004,.008-a),
                (.004,.008),(-d,.008)],mat)
            f.build('Walkway_%d_%02d'%(i,j),.0026,(x,nose(j),grade(j)))
            for k in range(3):
                loose=SIDES[i] if ((i,j) in LIFTED and k==1) else 0
                put('Loose_strip' if loose else 'Tread_strip',trim[loose],
                    (x,nose(j)+k*d,grade(j)-k*a+.008))

def foot(t,x,y,z):
    """Flanged bases sink 1 mm into the floor pile."""
    t.tube([(x,y,z-.001),(x,y,z+.009)],.058,'Stove enamel',14)
    t.tube([(x,y,z+.008),(x,y,z+.031)],.029,'Rail',12)
    for s in SIDES:
        t.tube([(x,y+s*.041,z+.008),(x,y+s*.041,z+.014)],.006,'Anodized',6)

def rails():
    # The return at the foot of each handrail turns across the bank,
    # clear of the flight of steps.
    r=.084
    y1=nose(5)-POST_SET
    end=LAND+.144
    def height(y):
        return grade(5)+.982+(y1-y)*(RISE/PITCH)
    for i,aisle in enumerate(AISLES):
        s=SIDES[i]
        x=aisle+s*MODULE*.5
        rail,turn=Forms(),Forms()
        xt=x+s*.73
        foot(turn,xt,y1,grade(5))
        p=[(xt,y1,grade(5))]
        for k in range(7):
            a=k*pi/12
            p.append((xt+s*r*(cos(a)-1),y1,height(y1)+r*(sin(a)-1)))
        for k in range(8):
            a=k*pi/14
            y=y1+r*(cos(a)-1)
            p.append((x+s*r*(1-sin(a)),y,height(y)))
        turn.tube(p,.021,'Grip',20)
        turn.tube([(x+s*.133,y1,height(y1)),(x+s*.156,y1,height(y1))],
                  .023,'Anodized',16)
        turn.build('Short_return')
        indices=(5,6,8,10)
        path=[]
        for j in indices:
            y=nose(j)-POST_SET
            if j==5: y-=r
            z=height(y)
            path.append((x,y,z))
            rail.tube([(x,y,grade(j)+.014),(x,y,z)],.018,'Rail',12)
            rail.tube([(x,y,z-.074),(x,y,z-.022)],.021,'Stove enamel',12)
            foot(rail,x,y,grade(j))
        y=end+r
        # Smooth turn off the rake to a vertical leg just short of landing.
        for k in range(9):
            a=-.382+k*(pi/2+.382)/8.
            path.append((x,y-r*sin(a),height(y)-r+r*cos(a)))
        path.append((x,end,grade(ROWS-1)+.019))
        rail.tube(path,.021,'Grip',20)
        foot(rail,x,end,grade(ROWS-1))
        rail.build('Handrail')

def hood_shape(live):
    # Local -X points into the aisle. The amber reed is tucked up behind
    # the projecting lip, so only a slit can be seen from the gallery.
    h=Forms()
    h.box((-.026,0,0),(.026,.145,.104),'Rail')
    h.box((-.057,0,.024),(.052,.162,.043),'Stove enamel')
    h.box((-.08,0,.004),(.009,.161,.031),'Stove enamel')
    h.box((-.06,0,-.008),(.034,.132,.023),'Pilots' if live else 'Rubber')
    if live:
        h.box((-.080,0,.002),(.012,.12,.004),'Pilots')
    for s in SIDES:
        h.box((-.057,s*.075,-.006),(.045,.012,.047),'Stove enamel')
        # Small return in the lens seen over the nosing from above.
        h.box((-.059,s*.081,-.004),(.026,.006,.005),'Guide' if live else 'Carbon')
        h.tube([(-.084,s*.061,.027),(-.087,s*.061,.027)],.005,'Anodized',8)
    return h.data('Hood' if live else 'Hood_out')

def aisle_lights():
    housings={on:hood_shape(on) for on in (False,True)}
    for i,x in enumerate(AISLES):
        s=SIDES[i]
        r=x+s*MODULE*.5
        for j in HOUSES:
            if j in VISIT:
                y=bank(j,r)[1]
                a=.0074*r
            else:
                y=nose(j)-POST_SET
                a=0
            live=(i,j) not in DEAD
            ob=put('Hood_lit' if live else 'Hood_failed',housings[live],
                (r,y,grade(j)+.257),(0,0,a+(pi if s<0 else 0)))
            soften(ob,.002)

# Each row is on a shallow arc. Shared standards support two neighbouring
# chairs, with an extra end standard at each break. Dimensions are measured
# relative to the floor, hinge about local X.
def bank(j,x):
    return (x,nose(j)-PITCH*.568+.0037*x*x,grade(j))

def edge(u,threshold):
    """Circular rounding from the shoulder to the outside edge."""
    w=max(0,(abs(u)-threshold)/(1.-threshold))
    return 1.-sqrt(max(0.,1.-w*w))

def binding_tape(f,rings,lo,hi):
    """A narrow repair over the curved pad, bonded down to the welting."""
    def guide(idx):
        i=int(idx)
        vs=[Vector(a).lerp(Vector(b),idx-i) for a,b in zip(rings[i],rings[i+1])]
        outer=[]
        inner=[]
        for j in range(10,17):
            tangent=vs[j+1]-vs[j-1]
            normal=Vector((0,tangent.z,-tangent.y)).normalized()
            outer.append(vs[j]+normal*.00195)
            inner.append(vs[j]-normal*.00075)
        return outer+inner[::-1]
    ridge=[lo]+[k for k in range(int(lo)+1,int(hi)+1)]+[hi]
    f.loft([guide(i) for i in ridge],'Repair',True)

def back_hardware(f,v,rings):
    # The nuts and screw heads reflect very little in the room wide.
    # Stay normal to the slight curve of the bent plywood.
    for side,i in enumerate((7,len(rings)-8)):
        x,y,z=map(Vector,(rings[i-1][PLY_START],rings[i][PLY_START],rings[i+1][PLY_START]))
        along=(z-x).normalized()
        out=(Vector(rings[i][PLY_START+1])-y).cross(along).normalized()
        y+=.021*(Vector(rings[i][PLY_START+1])-y).normalized()
        f.tube([y-out*.004,y+out*.0013],.0103,'Rail',12)
        plated=(side+v)%5
        color=('Oxidized','Alloy','Anodized','Nickel','Anodized')[plated]
        # Ring of light on an oval head instead of a dark circular hole.
        f.loft([[y+out*t+radius*(along*cos(a*tau/10)+out.cross(along)*sin(a*tau/10))
                for a in range(10)] for t,radius in ((.0005,.0088),(.003,.0085),
                                                    (.0047,.0064))],color,True)
        a=v*1.05+side*.73
        diagonal=(along*cos(a)+out.cross(along)*sin(a))*.0049
        f.tube([y+out*.0047-diagonal,y+out*.0047+diagonal],.00087,'Carbon',4)

def rolled_edge(loop,v,u):
    """A slight depression where the outer panel was sewn to the cap.
    Retain the smooth guide underneath for binding tapes and fasteners."""
    a,b=Vector(loop[12]),Vector(loop[13])
    side=Vector((0,b.z-a.z,a.y-b.y)).normalized()
    at=.48+.048*cos(v*1.73+u*7.7)+.064*sin(v*3.6+u*11.6)
    pressed=.0039+.0008*cos(v*3.5+u*17)
    return (loop[:13]+[a.lerp(b,at+da)+side*height for da,height in
            ((-.222,.00118),(-.075,-pressed),(.074,-pressed),(.245,.00138))]
            +loop[13:])

def back_shape(v,warm=False,pulled=0,patch=False):
    """Tapered plywood back with eased corners, wrap-round moquette and welt."""
    f=Forms()
    fabric='Replacement' if warm else 'Moquette'
    rings=[]
    # Fixed ply, with padding eased over it. Change the stuffing, spring at
    # the corners, and compression where a hand lands on the top seam.
    bow=.046+.004*cos(v*1.62)
    roll=.023+.015*sin(v*1.86)
    loft=.972+.125*cos(v)
    # Changes in spring and height belong to the stuffing. The ply below
    # the welting keeps its profile and seats against the same brackets.
    crown=.003+.012*cos(2.76*v)+(.005 if warm else 0.)
    pressure=.51*cos(1.71*v)
    fall=(.010+.008*sin(1.37*v+.59))*(.27 if warm else 1.)
    for u in STATIONS:
        side=edge(u,.759+.054*sin(2.36*v+u))
        pull=max(0.,pulled*u)
        dip=.027*exp(-((pull-.805)/.146)**2)
        pinch=.0075*sin(54*pull+.9)*exp(-((pull-.8)/.16)**2)
        h=.947-roll*u*u-.061*side
        stress=exp(-((u-pressure)/(.295+.082*cos(1.28*v)))**2)
        pad=(crown+.0046*sin(u*4+v)+.0019*cos(u*14-v*.91)-dip+pinch-
             fall*stress)
        w=1.-.42*edge(u,.85)
        base_z=.335+.036*side
        # Paired ledges under the roll catch a narrow rim at grazing incidence.
        shape=[(-.049,base_z),(.033,base_z),(.055,base_z+.022),(.066,.504),
               (.064,.635),(.070,h-.126),(.061,h-.066),(.054,h-.039),
               (.045,h-.019),(.031,h-.006),(.013,h),
               (-.014,h+.0006),(-.04,h-.0035),(-.057,h-.014),(-.063,h-.026),
               (-.062,h-.034),(-.060,h-.042),(-.055,h-.051),
               (-.047,h-.056),(-.059,h-.06),(-.063,h-.067),
               (-.064,h-.087),(-.062,.556),(-.061,base_z+.030),(-.059,base_z+.011)]
        loop=[]
        for idx,(dy,z) in enumerate(shape):
            if 5<=idx<18:
                amount=min(1.,(18-idx)*.176,(idx-4)*.25)
                dy=dy*(1.+(loft-1.)*amount)+.68*pinch+.40*dip+.00146*sin(4*v+u*14+idx*.68)
                dy-=.42*fall*stress*amount
                z+=amount*(pad+.0014*sin(24*u+idx*.71+v))
                # Radial draws at the two shoulders, where excess material
                # folds under. Stronger at the four stretched corners.
                if idx>7:
                    tuck=exp(-((abs(u)-.842-.053*sin(3.*v+u))/.144)**2)
                    fold=sin(37*u+v*2.8+idx*.56)
                    strength=tuck*(.0041+.0034*pull)*min(1.,(18-idx)*.25)
                    dy+=strength*fold
                    z+=strength*cos(u*36+v*2.17+idx*.63)
            y=-.175-.166*(z-.62)+bow*u*u
            x=u*(.28+.041*(z-.921))
            loop.append((x,y+dy*w,z))
        rings.append(loop)
    cover=[rolled_edge(loop,v,u) for u,loop in zip(STATIONS,rings)]
    f.loft(cover,'Shell',True,bands={i:fabric for i in range(22)})
    f.tube([r[16] for r in rings],.00385,'Welt',7)
    # Cloth-covered cord in the depressed join. Stop under a taped repair.
    cord=[(r[13]+r[16])*.5+Vector((0,.0011,-.0016)) for r in cover]
    if patch:
        lo,hi=patch
        for cut,first in ((lo,True),(hi,False)):
            i=int(cut)
            end=cord[i].lerp(cord[i+1],cut-i)+Vector((0,.001,-.002))
            f.tube(cord[:i+1]+[end] if first else [end]+cord[i+1:],.0035,'Piping',8)
    else:
        f.tube(cord,.0035,'Piping',8)
    if pulled:
        # Stretched and split in the crook of the fold. A few thicker
        # loops of raw cord remain attached beside the escaping seam.
        i=6 if pulled<0 else len(rings)-7
        for j in (i-1,i,i+1):
            a,b=cord[j],cord[j+1]
            f.tube([a,a.lerp(b,.39)+Vector((0,-.007,.008)),
                    a.lerp(b,.81)+Vector((0,-.002,.006)),b],.00165,'Frayed',5)
    back_hardware(f,v,rings)
    if patch:
        binding_tape(f,rings,*patch)
    me=f.data('Back_pattern_%d'%v)
    if PHOTO_WOOD:
        wear=me.attributes.new(PFX+'Rim','FLOAT','POINT')
        rim=[0.]*len(me.vertices)
        for i,u in enumerate(STATIONS):
            j=i*len(cover[0])+PLY_START+len(SEAM_STEPS)
            side=edge(u,.84)
            grip=exp(-((u-.59*sin(v*2.09+.8))/.32)**2)
            age=.76+.38*cos(1.79*v)
            rim[j-2:j+4]=[.06,.22+.73*grip,.022+.091*grip+.49*side,
                           .21*side,.15*side,.06]
            for k in range(j-2,j+4):
                rim[k]*=age
        wear.data.foreach_set('value',rim)
    if PHOTO_CLOTH:
        mask=me.attributes.new(PFX+'Press','FLOAT','POINT')
        # The stain stays on the roll. Front and back panel do not bleach.
        flattened=[]
        for u,loop in zip(STATIONS,rings):
            offset=u-pressure
            reach=(.19+21*fall)*exp(-(offset/.33)**2)+.17*abs(u)**3
            for j in (*range(13),*SEAM_STEPS,*range(13,len(loop))):
                vertical=exp(-((j-11.45)/3.35)**2)
                flattened.append(vertical*reach)
        mask.data.foreach_set('value',flattened+[0.]*(len(me.vertices)-len(flattened)))
    return me

def pan_shape():
    f=Forms()
    rings=[]
    for u in STATIONS[::2]:
        b=edge(u,.79)
        front=.397-.043*b
        back=-.050+.028*b
        drop=.016*u*u
        tuck=.009*max(0.,(abs(u)-.56)/.36)
        xy=[(back,-.033),(back,.014),(back+.022+tuck,.041-tuck),(.094,.057),(.26,.066),
            (front-.034,.068),(front-.012,.056),(front,.031),
            (front,.001),(front-.016,-.019),(front-.033,-.026),
            (front-.013,-.034),(front-.014,-.046),(front-.034,-.053),
            (.152,-.065),(back+.024,-.052)]
        rings.append([(.261*u,y,z*(1-.32*b)+drop) for y,z in reversed(xy)])
    f.loft(rings,'Shell',True,bands={i:'Moquette' for i in range(5,15)})
    f.tube([r[5] for r in rings],.003,'Welt',6)
    return f.data('Folding_pan')

def ash_slide(f,opened):
    """Recessed outline and thumb grip on a sliding ash receiver."""
    f.box((0,.14,.638),(.05,.108,.012),'Rail')
    f.box((0,.14,.644),(.039,.086,.001),'Carbon')
    for s in SIDES:
        f.tube([(s*.0215,.09,.644),(s*.0215,.19,.644)],.0025,'Alloy',8)
        f.tube([(-.022,.14+s*.05,.644),(.022,.14+s*.05,.644)],.0025,'Alloy',8)
    y=.14+(.041 if opened else 0.)
    f.profile(-.019,.019,[(y-.045,.6448),(y+.044,.6448),(y+.044,.646),
                         (y+.04,.648),(y-.041,.648),(y-.045,.646)],'Anodized')
    f.tube([(-.018,y-.038,.65),(.018,y-.038,.65)],.003,'Bright_nose',8)

def arm_shape(bruise,receiver,left,right):
    """Enamelled cast standards and tilt stops, with a polished Bakelite arm."""
    f=Forms()
    f.profile(-.034,.034,[(-.173,0),(.163,0),(.163,.012),(.129,.027),(.072,.031),
                            (-.125,.031),(-.173,.016)],'Stove enamel')
    f.profile(-.021,.021,[(-.103,.019),(.088,.019),(.062,.117),(.065,.293),
        (.094,.379),(.072,.474),(.092,.549),(.155,.590),(.155,.602),
        (-.18,.602),(-.182,.58),(-.15,.492),(-.12,.357),(-.082,.270),
        (-.062,.144)],'Stove enamel')
    for y in (-.137,.124):
        f.tube([(0,y,.017),(0,y,.038)],.012,'Rail',6)
    xmin=-.076 if left else -.041
    xmax=.076 if right else .041
    f.tube([(xmin,PIVOT,HINGE),(xmax,PIVOT,HINGE)],.021,'Anodized',10)
    f.tube([(-.042,PIVOT,HINGE),(.042,PIVOT,HINGE)],.052,'Rail',12)
    # Fork cradling the fixed back.
    f.profile(xmin,xmax,[(-.155,.473),(-.113,.48),(-.116,.58),
                           (-.128,.599),(-.148,.599),(-.155,.57)],'Rail')

    # Crowns of bent arms are worn smooth. Bruises follow the thumb side.
    arm=[]
    for u in (-1.,-.95,-.77,-.4,0,.45,.74,.93,1.):
        s=edge(u,.51)
        lo=-.189+.026*s
        hi=.239-.038*s
        h=.641-.017*s
        cut=.0056*max(u,0) if bruise else 0.
        arm.append([(.035*u,y,z) for y,z in [
            (lo,.609),(lo+.028,.596),(hi-.043,.586),(hi-.013,.591),
            (hi,.603),(hi-.003,h-.019),(hi-.035,h-.009),
            (.159,h-.002-cut),(.123,h-cut*1.33),(.103,h),(.031,h+.003),
            (lo+.038,h),(lo+.005,h-.009)]])
    f.loft(arm,'Trim',True)
    if bruise:
        f.tube([arm[i][8] for i in (5,6,7)],.004,'Rubbed',6)
        f.tube([arm[i][7] for i in (6,7,8)],.003,'Rubbed',6)
        # Bags hit the exposed back half of an aisle arm. Let the finish
        # flake away in interrupted slivers on the lip and rear radius.
        exposed=7 if left else 1
        outer=8 if left else 0
        for j,(start,length) in enumerate(((.05,.18),(.28,.34),(.70,.081))):
            strip=[]
            width=(.39,.68,.29)[j]
            for a in range(6):
                t=start+a*length/5
                b=width*(.1+sin(a*pi/5))*(.87+.12*sin(5*j+7*a))
                def flank(i):
                    return Vector(arm[i][10]).lerp(Vector(arm[i][11]),t)
                strip.append([flank(exposed).lerp(flank(outer),.36+b*m)+Vector((0,0,z))
                              for m,z in ((-.5,-.003),(-.5,.0016),(.83,.0016),(.83,-.003))])
            f.loft(strip,'Frayed' if j else 'Rubbed',True)
        line=[arm[i][12] for i in ((5,6,7) if left else (1,2,3,4))]
        f.tube(line,.0028,'Rubbed',7)
    # Some original trims include a thumb-slide ash receiver.
    if receiver:
        ash_slide(f,receiver==2)
    return f.data('End_standard')

def veneer_dings(ob,start,rng):
    """A handful of fine cross-grain scuffs on the exposed backs. Coordinates
    lie on the outer veneer panel from the fasteners down to knee height."""
    data=ob.data
    stride=len(data.polygons[0].vertices)  # width of the loft end cap
    def point(u,v):
        i=int(u)
        def edge(idx):
            k=stride*idx+PLY_START+len(SEAM_STEPS)
            return data.vertices[k].co.lerp(data.vertices[k+1].co,v)
        return edge(i).lerp(edge(i+1),u-i)

    x,h,breadth,slope=start
    form=Forms()
    for n in range(5):
        if n==0:
            length=breadth
        else:
            length=breadth*rng.uniform(.076,.59)
        u0=x+rng.uniform(-.38,.36)*breadth
        v0=h+rng.uniform(-.019,.032)
        width=rng.uniform(.0014,.008)
        rings=[]
        marks=[i/10 for i in range(11)]
        marks.extend((i-u0)/length for i in range(4,20) if u0<i<u0+length)
        for t in sorted(marks):
            u=u0+t*length
            v=v0+t*length*slope+.008*t*t+rng.uniform(-.0014,.0014)
            dy=width*(sin(pi*t)+.13)*rng.uniform(.38,1.2)
            rings.append([point(u,v+dy*j)+Vector((0,l,0))
                          for j,l in ((-1,.0006),(-1,-.00038),(1,-.00038),(1,.0006))])
        form.loft(rings,'Rubbed' if n in (0,2,4) else 'Ash')
    mark=form.build('Veneer_wear')
    mark.parent=ob

def seating():
    wear=random.Random(SEED+471)
    position=random.Random(SEED+714)
    dye=random.Random(SEED+661)
    fitting=random.Random(SEED+374)
    rng=random.Random(SEED)
    pan=pan_shape()
    arms={}
    backs={}
    patterns={}
    for j,k in CHAIRS:
        sid='_%d_%+02d'%(j,k)
        x=MODULE*k
        pos=bank(j,x)
        yaw=.0074*x
        variant=rng.randrange(DYE_LOTS)
        while variant in (patterns.get((j,k-1)),patterns.get((j-1,k))):
            variant=(variant+3)%DYE_LOTS
        patterns[j,k]=variant
        key=(variant,(j,k) in REUPHOLSTERED,PULLED.get((j,k),0),PATCHED.get((j,k)))
        if key not in backs:
            backs[key]=back_shape(*key)
        ob=put('Back'+sid,backs[key],pos,(rng.uniform(-.079,.083),rng.uniform(-.049,.046),
                                        yaw+rng.uniform(-.041,.041)))
        ob.scale=(rng.uniform(.99,1.007),rng.uniform(.977,1.021),rng.uniform(.975,1.025))
        level=dye.uniform(.71,1.16)
        tone=dye.uniform(-.114,.112)
        if (j,k) in WASHED:
            level*=.53 if k%2 else 1.42
            tone-=.105
        stain_level=.10 if (j,k) in RECUT else .74+.244*sin(3.71*k+5.1*j)
        ob.color=(level*(1+tone),level,level*(1.-tone),stain_level)
        # Tilt about the cradle, not about the floor bolt.
        pivot=Vector((0,-.13,.535))
        r=position.uniform
        pivot_local=Vector((a*b for a,b in zip(ob.scale,pivot)))
        ob.location+=Vector((.13*sin(yaw)+r(-.007,.007),-.13*cos(yaw)+r(-.011,.011),
                             .535+r(-.012,.011)))-ob.rotation_euler.to_matrix()@pivot_local
        if (j,k)==(4,-4):
            jacket(ob)
        if (j,k)==(2,4):
            jacket(ob,second=True)
        if (j,k)==(4,3):
            felt_hat(ob)
        if (j,k) in SCUFFS:
            veneer_dings(ob,SCUFFS[j,k],wear)
        if (j,k) in FOLDS:
            angle=radians(rng.uniform(3,19) if (j,k) in LOW else rng.uniform(31,54))
        else:
            angle=radians(fitting.uniform(64,79))
        put('Fold'+sid,pan,(pos[0]-PIVOT*sin(yaw),pos[1]+PIVOT*cos(yaw),pos[2]+HINGE),
            (angle,0,yaw))
        # Each arm is shared with the next pan except at an aisle or end.
        for a in ([k] if k-1 in COLUMNS else [k-1,k]):
            xx=(a+.5)*MODULE
            lid=2 if (j,a) in OPEN_SLIDES else int((a+2*j)%3==1)
            arm=((j,a) in BRUISES,lid,a in COLUMNS,a+1 in COLUMNS)
            if arm not in arms:
                arms[arm]=arm_shape(*arm)
            put('Arm_%d_%+02d'%(j,a),arms[arm],bank(j,xx),(0,0,.0074*xx))


def suiting():
    """Charcoal tropical wool and a more olive summer weight cloth."""
    for name,shade in (('Worsted','41464B'),('Gabardine','685A43'),
                       ('Felt','756C62'),('Grosgrain','3C312F'),('Facing','302E2F'),('Lining','49403C')):
        p=finish(name,shade,.45 if name=='Lining' else .72,var=.16)
        p.inputs['Sheen Weight'].default_value=.25
        p.inputs['Sheen Roughness'].default_value=.53
        p.inputs['Sheen Tint'].default_value=shared._rgba('ADADA7')
        nt=mats[name].node_tree
        fibre=nt.nodes.new('ShaderNodeTexNoise')
        fibre.inputs['Scale'].default_value=311.
        fibre.inputs['Detail'].default_value=2.
        uv=nt.nodes.new('ShaderNodeTexCoord')
        nt.links.new(uv.outputs['Object'],fibre.inputs[0])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.38
        bump.inputs['Distance'].default_value=.0018
        nt.links.new(fibre.outputs[0],bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'],p.inputs['Normal'])
        if name=='Worsted':
            # A faint chalk stripe follows the cut of each pattern piece.
            # The angled sleeve carries it across the vertical body stripes.
            coord=nt.nodes.new('ShaderNodeAttribute')
            coord.attribute_name=PFX+'Warp'
            wave=nt.nodes.new('ShaderNodeMath')
            wave.operation='SINE'
            nt.links.new(coord.outputs['Fac'],wave.inputs[0])
            profile=nt.nodes.new('ShaderNodeMapRange')
            nt.links.new(wave.outputs[0],profile.inputs[0])
            profile.inputs[1].default_value=.79
            profile.inputs[3].default_value=1.
            profile.inputs[4].default_value=1.84
            yarn=nt.nodes.new('ShaderNodeVectorMath')
            yarn.operation='SCALE'
            nt.links.new(p.inputs['Base Color'].links[0].from_socket,yarn.inputs[0])
            nt.links.new(profile.outputs[0],yarn.inputs['Scale'])
            nt.links.new(yarn.outputs[0],p.inputs['Base Color'])
    finish('Horn','584638',.24,.24,var=.19)

def jacket(back,second=False):
    """A coat thrown across a seat back, with one sleeve folded out.
    The tailored panel rolls over the real padded crest then falls free.
    Coordinates in the tilted seat frame, s in metres along the drape."""
    from bisect import bisect_right
    cloth='Gabardine' if second else 'Worsted'
    f=Forms()
    n=len(back.data.polygons[0].vertices)
    cols=[back.data.vertices[k*n+10].co.x for k in range(len(STATIONS))]
    support=[]
    for k in range(len(STATIONS)):
        v=[back.data.vertices[k*n+i].co for i in (9,10,11,12,13,17,18)]
        support.append((v[1].y-.013,max(p.z for p in v)))
    sign=-1 if second else 1
    def drape(u,s,layer=0):
        # Oblique hem and a little twist below the shoulder.
        hang=max(0,(s-.076)/.48)
        bend=min(1.,abs(s)/.14)
        q=u*sign
        x=sign*((-.043 if second else .029) + q*(.214-.026*hang+.009*sin(15*s+q))
                +.024*sin(s*7+.76*q)-.034*hang)
        k=min(len(cols)-2,max(0,bisect_right(cols,x)-1))
        t=min(1.,max(0.,(x-cols[k])/(cols[k+1]-cols[k])))
        y,z=(a+(b-a)*t for a,b in zip(support[k],support[k+1]))
        # Rolled cross section. No hovering along the middle of the roll.
        hand=-1 if s>0 else 1
        radius=.042
        span=.038 if s>0 else .043
        arc=max(0.,abs(s)-span)
        a=min(pi*.5,arc/radius)
        ny,nz=hand*sin(a),cos(a)
        drop=max(0.,arc-radius*pi*.5)
        y+=hand*(min(abs(s),span)+radius*sin(a))
        y+=drop*(.215 if hand>0 else -.027)
        z-=drop+radius*(1-cos(a))
        # Loose folds fan out from the fulcrum. The hanging cloth carries
        # the weight down while short diagonal buckles cross the shoulder.
        t=q+.085*sin(7*s+q*2)+(1 if second else -1)*.127*hang
        high=(.66*exp(-((t+.86)/.14)**2)+1.26*exp(-((t+.39)/.15)**2)
              +.69*exp(-((t-.105)/.087)**2)+.93*exp(-((t-.77)/.151)**2))
        ruffle=(.0026*sin(27*t+21*s+.71)+.0022*cos(35*s+8*q)+.0013*sin(53*s-17*t))
        bulge=.006+(.009+.012*bend+.024*hang)*high + ruffle
        bulge+=.013*exp(-((s-.088-.066*q)/.032)**2)*sin(6*q+.8)
        bulge+=.009*exp(-((s-.21-.093*q)/.031)**2)*cos(3.6*q)
        bulge+=.0075*exp(-((abs(q)-.95)/.081)**2)
        bulge=max(.004,bulge)+layer
        return Vector((x,y+ny*bulge,z+nz*bulge)),Vector((0,ny,nz))

    def tail(q):
        return (.444 if second else .49)+sign*.086*q+.020*cos(q*7.5+1)-.043*abs(q)**4
    def lengths(u):
        last=tail(u)
        return [-.25,-.20,-.153,-.119]+[j*.01 for j in range(-10,11)]+[
                .100+(last-.100)*k/16 for k in range(1,16)]+[last-.008,last]
    width=42
    paths=[]
    for j in range(width+1):
        u=j*2/width-1
        paths.append([drape(u,s) for s in lengths(u)])
    # Outer shell, rolled edges, blind seam and turned-under hem.
    h=len(paths[0])
    for j,path in enumerate(paths):
        for i,(p,normal) in enumerate(path):
            b=len(f.v)
            f.v.append(p)
            if i and j:
                f.face((b-h-1,b-h,b,b-1),cloth,True)
    outline=[j*h for j in range(width+1)]+[width*h+i for i in range(1,h)]
    outline+=[j*h+h-1 for j in range(width-1,-1,-1)]+list(range(h-2,0,-1))
    # Close the cloth on the underside too. The thickness of the layers
    # bears on the upholstery at the low points of the folds.
    last=len(f.v)
    for j,path in enumerate(paths):
        for i,(p,normal) in enumerate(path):
            b=len(f.v)
            f.v.append(p-.007*normal)
            if i and j:
                f.face((b-1,b,b-h,b-h-1),'Lining',True)
    for i,b in enumerate(outline):
        j=(i+1)%len(outline)
        f.face((b,outline[j],last+outline[j],last+b),'Facing',True)
    ridge=paths[width//2-sign*5]
    f.tube([p+norm*.0006 for p,norm in ridge],.00185,cloth,5)
    f.tube([a[-2][0] for a in paths],.0023,cloth,5)
    # Turned lapel and notched collar on the corner that folded back.
    lapel=[]
    for i in range(24):
        t=i/23
        start=-.962+.078*sin(t*3.5)
        end=-.83+.326*sin(t*pi)**.66
        if i==8:
            end-=.18
        s=-.102+t*.418
        positions=[]
        for j in range(10):
            v=j/9
            q=sign*(start*(1-v)+end*v)
            p,norm=drape(q,s+.017*v*t-.018*v,.006+.014*sin(pi*v)**.65)
            positions.append((p,norm))
        lapel.append([p for p,norm in positions]+[p-norm*.006 for p,norm in reversed(positions)])
    fold_start=len(f.v)
    f.loft(lapel,cloth,True,bands={9:'Facing',19:'Facing'})
    # One soft, flattened sleeve slung crosswise over the hanging body.
    # Along it the sleeve cap folds at the elbow and turns back into a
    # lined, hollow cuff. The button line is on the outside of the vent.
    cuff=.475 if second else .539
    def sleeve(a,d,turn=1.):
        u=d/cuff
        q=sign*(.52-.782*u+.101*cos(5.3*u))
        breadth=(.349-.061*u+.014*sin(31*u))*(1.025 if second else 1.)
        v=q+breadth*cos(a)*turn
        s=d+.017*cos(a)*sign*u
        elbow=exp(-((u-.42)/.20)**2)
        ripple=elbow*(.006*sin(44*u+a*2)+.009*sin(33*u-2*a))
        thick=(.024-.009*u+ripple+.003*sin(22*u+a*3))
        p,norm=drape(v,s,-.00045+thick*(1.+sin(a)*turn))
        return p,norm
    arc=24
    def band(t,turn=1.):
        return [sleeve(j*tau/arc,t,turn)[0] for j in range(arc)]
    along=[-.178,-.14,-.117]+[i*.011 for i in range(-9,11)]+[
            .11+(cuff-.11)*i/24 for i in range(1,24)]+[cuff-.007,cuff-.002,cuff]
    rings=[band(s) for s in along]
    rings.extend([band(cuff+.001,.91),band(cuff-.004,.82),band(cuff-.036,.82)])
    sleeve_start=len(f.v)
    f.loft(rings,cloth,True,caps=False)
    for i in range(2*arc):
        f.slots[-1-i]='Lining'
    f.tube([sleeve(.63 if sign>0 else 2.51,s)[0] for s in along],.0019,cloth,5)
    f.tube([sleeve(j*pi/20,cuff-.005)[0] for j in range(21)],.0017,cloth,5)
    for i in range(2 if second else 3):
        p,norm=sleeve(1.05 if sign>0 else 2.11,cuff-.025-i*.018)
        f.tube([p-norm*.003,p+norm*.0034],.0072,'Horn',12)
        f.tube([p+norm*.003,p+norm*.0038],.0044,'Facing',10)
    ob=f.build('Overcoat_'+back.name.removeprefix(PFX))
    if not second:
        warp=ob.data.attributes.new(PFX+'Warp','FLOAT','POINT')
        param=[0.]*len(ob.data.vertices)
        for i in range(last):
            param[i]=tau*(i//h)*.468/(width*.0183)
        for j in range(len(lapel)):
            for i in range(10):
                param[fold_start+20*j+i]=tau*(.31*i+.126*j)
        for j in range(len(rings)):
            for i in range(arc):
                param[sleeve_start+arc*j+i]=tau*(3.84*cos(i*tau/arc)-.006*j)
        warp.data.foreach_set('value',param)
    ob.parent=back




def felt_hat(back):
    """Summer hat laid across the rolled edge. The dipped brim bears on
    the high points of this seat's upholstery, including the piping."""
    from mathutils import Euler
    from mathutils.bvhtree import BVHTree
    hat=Forms()
    count=48
    def shape(t,r,h,pressed,edge):
        c,s=cos(t),sin(t)
        # Tear-shaped crown with the pinch toward the front, rolled brim
        # along the sides, snapped down slightly at the nose.
        pinch=pressed*exp(-((s-.62-.066*c)/.307)**2)*.284
        x=.089*r*c*(1-pinch-.07*s)+pressed*.003*sin(2*t+.38)
        y=.11*r*s
        z=h+edge*(.021*c*c-.023*s+.003*sin(5*t)+.004*c)
        z+=pressed*(.004*cos(3*t+.4)+.006*s)
        # A long, hand-blocked crease with the front pinched on both
        # sides. Keep the centre higher than the bottom of the crease.
        if h>.068:
            crease=exp(-((x+.006*sin(40*y))/.034)**2-(y/.082)**6)
            z-=(.036 if r>.5 else .030)*crease
            z-=.016*pinch
        return Vector((x,y,z))
    section=[(1.48,.001,0,1.),(1.474,.004,0,1.),(1.406,.0055,0,.81),
             (1.233,.004,0,.33),(1.074,.004,0,.096),(1.022,.006,0,.018),
             (1.,.014,0.,0.),(.997,.032,.052,0.),(.973,.056,.10,0.),
             (.95,.081,.68,0.),(.93,.099,1.,0.),(.904,.113,1.,0.),
             (.87,.121,1.,0.),(.817,.124,.96,0.),(.748,.123,.92,0.),
             (.66,.120,.88,0.),(.55,.117,.77,0.),(.43,.111,.62,0.),
             (.32,.108,.48,0.),(.23,.108,.26,0.),(.087,.108,0.,0.)]
    def loops(profile):
        return [[shape(i*tau/count,*point) for i in range(count)] for point in profile]
    crown=loops(section)
    hat.loft(crown,'Felt',True,belts={0:'Grosgrain',1:'Grosgrain',5:'Grosgrain',
                                      6:'Grosgrain'},caps=False)
    hat.face(range(len(hat.v)-count,len(hat.v)),'Felt')
    brim=loops([(1.48,.001,0,1.),(1.42,.000,0,.84),
                (1.23,-.0005,0,.33),(1.051,0,0,.08),(.98,.005,0.,0.)])
    hat.loft(brim[::-1],'Felt',True,caps=False)
    hat.loft(loops([(1.012,.011,0,0.),(1.007,.031,.052,0.),
                    (.985,.040,.08,0.),(.977,.042,.08,0.)]),'Grosgrain',True,caps=False)
    # Little folded bow at one side of the ribbon.
    bow=[]
    for j in range(15):
        s=(j-7)/7
        t=pi+.39*s
        h=.007+.010*abs(s)
        center=shape(t,1.007+.066*abs(s)+.014*sin(t*13),.03+.003*s,.1,0.)
        bow.append([center+Vector((-.004*cos(a*pi/4),0,h*sin(a*pi/4))) for a in range(8)])
    hat.loft(bow,'Grosgrain',True)
    hat.box((-.096,0,.031),(.009,.013,.023),'Grosgrain')
    # Roll settles with both sides of the brim bearing on the cushion.
    m=Euler((0.,-.154,1.15)).to_matrix()
    surface=BVHTree.FromPolygons([v.co for v in back.data.vertices],
                                 [list(p.vertices) for p in back.data.polygons])
    offset=Vector((-.106,-.233,0))
    touch=.79
    for ring in brim:
        for v in ring:
            p=m@v+offset
            summit=surface.ray_cast(Vector((p.x,p.y,1.1)),Vector((0,0,-1)),.32)[0]
            if summit is not None:
                touch=max(touch,summit.z-p.z)
    offset.z=touch-.0028
    ob=hat.build('Snap_brim',0,offset,m.to_euler())
    ob.parent=back
    # Across the blocked crease the nap is pressed almost flat.
    nap=ob.data.attributes.new(PFX+'Brushing','FLOAT','POINT')
    gloss=[]
    for p in hat.v:
        x,y,z=p
        dent=exp(-((x+.006*sin(40*y))/.031)**2-(y/.078)**6) if z>.066 else 0.
        gloss.append(1.-.69*dent)
    nap.data.foreach_set('value',gloss)
    nt=mats['Felt'].node_tree
    p=craft.principled(mats['Felt'])
    n=nt.nodes.new('ShaderNodeAttribute')
    n.attribute_name=PFX+'Brushing'
    colour=nt.nodes.new('ShaderNodeVectorMath')
    colour.operation='SCALE'
    nt.links.new(p.inputs['Base Color'].links[0].from_socket,colour.inputs[0])
    nt.links.new(n.outputs['Fac'],colour.inputs['Scale'])
    nt.links.new(colour.outputs[0],p.inputs['Base Color'])


def visitor_materials():
    for key,shade,rough,metal in (
            ('Buckram','644534',.59,0),('File','867459',.68,0),
            ('Linen','B4AD9F',.85,0),('Thin_sheet','A5A9A1',.81,0),
            ('Leather','302A27',.52,0),('Japan','24252A',.285,.42),
            ('Mount','787069',.26,.74),('Field_lens','273638',.118,.65),
            ('Wax','B2A28D',.53,0),('Coffee','291709',.235,0),
            ('Band','6D4D40',.52,0),('Tin','847E75',.36,.76)):
        finish(key,shade,rough,metal,var=.1)

def folded_sheet(name,p,w,h,yaw,key,turn=0):
    # Crease the corner along a diagonal. The free part curls with the
    # paper grain when the air catches it, bending about the same fold.
    sheet=Forms()
    nx,ny=21,14
    def shape(i,j,curl):
        u,v=i/nx,j/ny
        dist=max(0.,1.-1.99*u-1.51*v)
        a=dist*curl
        shorten=.086*dist*(1-sin(a)/a) if a else 0.
        rise=.086*dist*(1.-cos(a))/a if a else 0.
        x=(u-.5)*w+.71*shorten
        y=(v-.5)*h+.71*shorten
        z=.00045*abs(2*v-1)**4+.0014*max(0,2*u-1)**4+.00075*(1-v)**3*sin(4*u)**2
        return x,y,z+rise
    for j in range(ny+1):
        for i in range(nx+1):
            k=len(sheet.v)
            sheet.v.append(shape(i,j,.37*turn))
            if i and j:
                sheet.face((k-nx-2,k-nx-1,k,k-1),key,True)
    ob=sheet.build(name,0,p,(0,0,yaw))
    thick=ob.modifiers.new(PFX+'Paper_stock','SOLIDIFY')
    thick.thickness=.00038
    if not turn or base.shot_id()!='S2':
        return
    ob.shape_key_add(name=PFX+'Rest')
    k=ob.shape_key_add(name=PFX+'Draft')
    for j in range(ny+1):
        for i in range(nx+1):
            k.data[(nx+1)*j+i].co=shape(i,j,1.96*turn)
    block=ob.data.shape_keys
    block.name=PFX+'Crease'
    for frame,t in ((1,.08),(7,.16),(14,.93),(19,.66),(24,.81),
                    (31,.32),(37,.43),(47,0),(53,0),(62,0)):
        k.value=t
        k.keyframe_insert(data_path='value',frame=frame)
    act=block.animation_data.action
    act.name=PFX+'Air_on_leaf'
    for curve in act.fcurves:
        for pt in curve.keyframe_points:
            pt.interpolation='BEZIER'
            pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'

def field_glasses(x,y,z):
    """Pair of short Porro binoculars. Barrels rest on the file. The
    neck cord slips over the rolled lip, its middle hanging under gravity."""
    body=Forms()
    for side in SIDES:
        def lathe(seq,mat,n=16):
            body.loft([[(side*a+r*cos(t*tau/n),b,h-r*sin(t*tau/n))
                        for t in range(n)] for b,a,h,r in seq],mat,True)
        lathe([(-.014,.056,.031,.028),(-.008,.056,.031,.031),
               (.053,.056,.031,.031),(.057,.056,.031,.032),
               (.071,.056,.031,.032)],'Japan',20)
        lathe([(.006,.056,.031,.0315),(.049,.056,.031,.0315)],'Leather')
        lathe([(.059,.056,.031,.0325),(.063,.056,.031,.0325)],'Mount',20)
        lathe([(.070,.056,.031,.026),(.072,.056,.031,.026)],'Field_lens')
        lathe([(-.039,.047,.03,.027),(-.033,.047,.03,.031),
               (-.013,.049,.03,.033),(-.009,.053,.03,.031)],'Japan')
        lathe([(-.056,.034,.034,.017),(-.052,.034,.034,.022),
               (-.034,.034,.034,.022)],'Mount')
        lathe([(-.078,.034,.034,.021),(-.073,.034,.034,.023),
               (-.054,.034,.034,.022)],'Rubber')
        lathe([(-.079,.034,.034,.016),(-.078,.034,.034,.017)],'Field_lens')
        body.tube([(side*.07,-.036,.037),(side*.086,-.039,.037),
                   (side*.086,-.048,.04),(side*.069,-.049,.042)],.0026,'Mount',7)
    body.box((0,-.002,.032),(.108,.012,.017),'Mount')
    body.box((0,-.036,.035),(.084,.012,.014),'Japan')
    body.tube([(0,-.053,.032),(0,.017,.032)],.009,'Japan',12)
    body.tube([(0,-.035,.032),(0,-.012,.032)],.017,'Mount',16)
    body.tube([(0,-.031,.032),(0,-.017,.032)],.018,'Japan',16)
    body.build('Field_glasses',0,(x,y,z+.002),(0,0,-.109))

    # The strap rests on the folio, turns around the actual front radius
    # and hangs down against the dark return. Keep both ends in their lugs.
    cord=Forms()
    def arm(s):
        d=.096 if s<0 else .218
        return [(x+s*.086-.005,y-.044-s*.009,z+.039),
                (x+s*.098,y-.059,z+.018),(x+s*.111,y-.084,z+.005),
                (x+s*d,Y-.428,z+.002),(x+s*d,Y-.445,LEDGE+.005),
                (x+s*d,Y-.456,LEDGE-.005),(x+s*d,Y-.462,LEDGE-.026)]
    path=arm(-1)
    for j in range(1,32):
        u=j/32
        path.append((x+.061-.157*cos(pi*u),Y-.464-.004*sin(u*9),
                     LEDGE-.026-.183*sin(pi*u)*(1-.23*cos(pi*u))))
    path+=arm(1)[::-1]
    cord.tube(path,.0046,'Leather',8)
    cord.tube(path[8:10],.006,'Collar',8)
    cord.build('Lanyard')

def leaflets():
    x,y=4.82,Y-.289
    p=(x-.061,y,LEDGE)
    # A folded copy partly tucked under a stiffer slipcase.
    box('Folio',(p[0],y,LEDGE+.003),(.333,.214,.006),'Buckram',.0026,(0,0,.055))
    box('Folio_pages',(p[0],y,LEDGE+.008),(.32,.202,.005),'File',.0015,(0,0,.055))
    for j,(k,turn) in enumerate((('Linen',-.046),('File',.063),('Thin_sheet',.105))):
        pt=(x-.072-j*.0043,y-.0057*j,LEDGE+.011+j*.0012)
        folded_sheet('Briefing_leaf',pt,.342,.205,turn,k,int(j==2))
    field_glasses(x,y,LEDGE+.0138)

def cups():
    def ring(r,h,n=20,pinch=0.):
        return [((r+pinch)*cos(a*tau/n),(r-pinch)*sin(a*tau/n),h) for a in range(n)]
    for idx,(x,dy) in enumerate(((-5.43,-.345),(5.223,-.281))):
        c=Forms()
        levels=[(.026,0),(.027,.003),(.029,.027),(.0296,.032),(.0301,.036),
                (.0304,.039),(.035,.081),(.037,.083),(.036,.085),(.034,.085),
                (.033,.082),(.030,.051),(.026,.008)]
        bands={2:'Band',4:'Band',11:'Band'}
        rings=[ring(r,z,20,(z/.085)**2*(.0037 if idx else .0015)) for r,z in levels]
        c.loft(rings,'Wax',True,belts=bands)
        c.loft([ring(.028,.033),ring(.0286,.034)],'Coffee',True)
        c.build('Paper_cup',0,(x,Y+dy,LEDGE-.0002),(0,0,1.35*idx-.25))
    tray=Forms()
    tray.loft([ring(r,z,30) for r,z in ((.049,0),(.057,.003),(.064,.021),(.067,.022),
               (.064,.024),(.059,.023),(.053,.011),(.049,.006))],'Tin',True)
    for a in (0,2.094,4.189):
        tray.tube([(.051*cos(a),.051*sin(a),.018),
                   (.066*cos(a),.066*sin(a),.024)],.005,'Mount',7)
    tray.build('Tin_tray',0,(-5.225,Y-.263,LEDGE-.0001))
    # Two folded pieces under and beside the tin.
    folded_sheet('Folded_card',(-5.107,Y-.307,LEDGE+.00035),.151,.114,.197,'File')
    folded_sheet('Folded_card',(-5.086,Y-.315,LEDGE+.0016),.144,.106,.257,'Linen')


def build():
    global mats,stock,col
    mats,stock={},{}
    col=bpy.data.collections.new("GALLERY")
    bpy.context.scene.collection.children.link(col)
    old_images=set(bpy.data.images)
    palette()
    suiting()
    visitor_materials()
    pack_maps(old_images)
    shell()
    doors()
    observation()
    leaflets()
    cups()
    tiers()
    walkways()
    rails()
    seating()
    aisle_lights()
    lamps()
