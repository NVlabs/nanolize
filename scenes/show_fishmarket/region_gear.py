"""GEAR | Porter’s barrow and tide gear, The First Weighing.
All measures in metres. Individual assemblies are batched in local coordinates.
Start with build() at the foot of this file. The layout in edge() follows
the coping from south to north. Its x coordinates are offsets from GEAR_EDGE.
fit_out(), loose_lines() and the sack and ribbon attachments use survey XYZ.
The trolley is a single local frame, with +Y towards the short end.
Every Batch makes one mesh with a palette and optional lay UVs. breeze() bakes
cloth motion from pressure and travelling ripple fields. No frame callbacks.
"""
import bpy, base
from math import sin, cos, pi, tau, exp
from mathutils import Vector as V, Matrix, Euler
from random import Random

SEED=19761103
TRANSFER_SEED=11353
HUB_SEED, CHASSIS_SEED, BLOCK_SEED = 7713, 999, 7395
ROPE_SEEDS = (9071, 390, 311, 6523)
NET_GRIDS = ((31,18), (21,14), (17,14))
SNIPPED = (3,9,15,19,25)
FLOATS_PER_NET = (30,19,19)
ICE_SMALL, ICE_LARGE, ICE_SHARDS = 90, 318, 494
# Assembly counts. Fasteners count nails, corner rivets, wheel hardware
# and six sets of four anchor bolts, excluding small caps and washers.
NCART=1
NWHEELS=2
NPOST=len(base.BOLLARDS)
NCRATE=12
NCREEL, NPOT, NBASKET=5,6,4
NCORK, NCOIL, NNET, NTARP, NTYRE=9,7,3,2,5
NSHACKLE, NBLOCK, NSACK=4,6,3
NTAIL,NFLOAT,NKNOT=36,sum(FLOATS_PER_NET)+10,sum((a+1)*(b+1) for a,b in NET_GRIDS)-len(SNIPPED)
NHOOP,NNAIL,NTALLY,NTAG,NICE=82,382,16,34,ICE_SMALL+ICE_LARGE+ICE_SHARDS
NWARP,NSPLIT,NCRUSH,NFRAY,NPATCH,NDRIP,NFALL,NCUT,NLINER,NSTACK=5,11,7,25,3,48,1,len(SNIPPED),3,6
Z=V((0,0,1)); X=V((1,0,0)); Y=V((0,1,0))
C=base.GEAR_CART
E=base.GEAR_EDGE
F=base.FLOOR_Z
cart=(C[1]-.658,C[3]-.884,F)
yaw=-.219
palette={
# linear albedo, dry roughness, metal, kind
'Deal':((.34,.213,.113),.58,0,'wood'),
'Salt':((.39,.331,.240),.60,0,'wood'),
'Pitch':((.098,.056,.033),.47,0,'wood'),
'New':((.50,.35,.201),.49,0,'wood'),
'Bitt':((.04,.045,.041),.38,.53,'iron'),
'Manila':((.429,.33,.202),.61,0,'rope'),
'Graphite':((.078,.055,.042),.31,0,'rope'),
'Poly':((.039,.091,.189),.45,0,'rope'),
'Tar':((.04,.045,.041),.35,.22,'iron'),
'Galvanised':((.31,.305,.27),.30,.8,'iron'),
'Rust':((.235,.064,.017),.56,.28,'rust'),
'Silt':((.136,.075,.029),.291,.1,'rust'),
'Nacre':((.521,.501,.399),.188,.54,'iron'),
'Rim':((.042,.129,.171),.44,.38,'paint'),
'Plum':((.321,.047,.039),.263,.23,'paint'),
'Grease':((.048,.039,.028),.23,.38,'rust'),
'Brass':((.56,.31,.099),.28,.73,'iron'),
'Blue':((.034,.137,.208),.37,.25,'paint'),
'Green':((.055,.206,.147),.47,.17,'paint'),
'Red':((.38,.065,.027),.38,.19,'paint'),
'Old ink':((.134,.088,.047),.57,0,'cloth'),
'Rubber':((.024,.027,.029),.44,.04,'cloth'),
'Bone':((.64,.60,.48),.57,0,'paint'),
'Rush':((.40,.229,.091),.52,0,'reed'),
'Willow':((.248,.129,.052),.49,0,'reed'),
'Oil':((.091,.064,.036),.38,0,'reed'),
'Lash':((.47,.344,.179),.64,0,'rope'),
'Sisal':((.247,.175,.097),.59,0,'rope'),
'Hemp':((.138,.097,.059),.50,0,'rope'),
'Jade':((.027,.156,.106),.47,0,'rope'),
'Kelp':((.062,.093,.055),.44,0,'rope'),
'Ivory':((.624,.558,.392),.34,.31,'paint'),
'RushFade':((.575,.359,.182),.61,0,'reed'),
'Ochre':((.287,.107,.035),.57,0,'reed'),
'Salvage':((.517,.292,.112),.53,0,'reed'),
'Oxide':((.406,.088,.058),.47,0,'paint'),
'Dulse':((.134,.027,.018),.21,0,'reed'),
'Wrack':((.109,.108,.022),.19,0,'reed'),
'Cork':((.43,.206,.070),.59,0,'reed'),
'Float':((.67,.119,.038),.35,0,'paint'),
'Yellow':((.69,.379,.052),.33,0,'paint'),
'Canvas':((.465,.244,.061),.61,0,'cloth'),
'Wax':((.219,.126,.039),.47,0,'cloth'),
'Olive':((.148,.186,.131),.53,0,'cloth'),
'Putty':((.475,.411,.305),.59,0,'cloth'),
'News':((.579,.51,.393),.48,0,'cloth'),
'Ticket':((.687,.564,.33),.55,0,'cloth'),
'Ice':((.536,.688,.742),.132,.01,'ice'),
'SeaGlass':((.051,.28,.227),.116,.02,'glass'),
'Water':((.45,.59,.61),.081,.02,'water'),
'IceBed':((.569,.675,.674),.355,0,'frost'),
'Chalk':((.76,.735,.647),.63,0,'reed'),
}

def pulp_map():
    """A reused, rain-specked shipping page. Cut type is drawn into a small
    packed ink mask, with torn-off rules and narrow columns. No font assets."""
    import numpy as np
    rr=Random(3826)
    width,height=1296,918
    mask=np.ones((height,width),np.float32)
    glyph={
        'A':(14,17,17,31,17,17,17),'B':(30,17,17,30,17,17,30),
        'C':(15,16,16,16,16,16,15),'D':(30,17,17,17,17,17,30),
        'E':(31,16,16,30,16,16,31),'F':(31,16,16,30,16,16,16),
        'G':(15,16,16,23,17,17,15),'H':(17,17,17,31,17,17,17),
        'I':(31,4,4,4,4,4,31),'L':(16,16,16,16,16,16,31),
        'K':(17,18,20,24,20,18,17),'M':(17,27,21,17,17,17,17),
        'N':(17,25,21,21,19,17,17),'O':(14,17,17,17,17,17,14),
        'P':(30,17,17,30,16,16,16),'R':(30,17,17,30,20,18,17),
        'S':(15,16,16,14,1,1,30),'T':(31,4,4,4,4,4,4),
        'U':(17,17,17,17,17,17,14),'W':(17,17,17,21,21,27,17),
        'Y':(17,17,10,4,4,4,4),'0':(14,17,17,17,17,17,14),
        '1':(4,12,4,4,4,4,14),'2':(14,17,1,2,4,8,31),
        '3':(30,1,1,14,1,1,30),'4':(2,6,10,18,31,2,2),
        '5':(31,16,16,30,1,1,30),'6':(14,16,16,30,17,17,14),
        '7':(31,1,1,2,4,8,16),'8':(14,17,17,14,17,17,14),
        '9':(14,17,17,15,1,1,14),'.':(0,0,0,0,0,0,4)}
    def type_at(x,y,text,size=1):
        for j,c in enumerate(text):
            for k,row in enumerate(glyph.get(c,())):
                for m in range(5):
                    if row & (16>>m):
                        i=x+size*(j*6+m)
                        h=y+size*(6-k)
                        mask[h:h+size,i:i+size]=rr.uniform(.042,.264)
    for i in range(8):
        x=i*162+11
        mask[6:913,x-5:x-4]=.22
        for j in range(5):
            y=16+j*178
            mask[y+167:y+170,x:x+141]=.123
            type_at(x+4,y+146,rr.choice(['FISH SALES','HIGH WATER','COAST','HARBOUR','PORT NEWS','SHIPPING','LOW WATER','FISH PRICES','COAL','THE TIDES']),2)
            if (i+j)%3==0:
                for k in range(10):
                    u=rr.randrange(1,12)
                    type_at(x+4,y+13*k+4,'%02d   %02d.%02d   %02d.%02d'%(k+11,u,rr.randrange(60),u+12,rr.randrange(60)))
                    mask[y+k*13:y+k*13+1,x:x+137]=.36
                continue
            for k in range(11):
                h=y+12*k
                pos=x
                while pos<x+124:
                    for letter in range(rr.randint(2,8)):
                        if pos>x+135:break
                        hh=rr.randint(5,8)
                        mask[h:h+hh,pos:pos+rr.randint(2,4)]=rr.uniform(.13,.46)
                        pos+=4
                    pos+=4
            mask[y+138:y+139,x:x+142]=.12
    img=bpy.data.images.new('GEAR_shipping columns',width,height)
    img.colorspace_settings.name='Non-Color'
    arr=np.ones((height,width,4),np.float32)
    arr[:,:,:3]=mask[:,:,None]
    img.pixels.foreach_set(arr.ravel())
    img.pack()
    return img

def material(key):
    if key in mats:return mats[key]
    rgb,r,m,kind=palette[key]
    mat=bpy.data.materials.new('GEAR_'+key)
    mats[key]=mat
    mat.diffuse_color=(*rgb,1); mat.use_nodes=True
    nt=mat.node_tree; n=nt.nodes; link=nt.links.new
    bs=n.get('Principled BSDF')
    bs.inputs['Metallic'].default_value=m
    bs.inputs['Roughness'].default_value=r
    bs.inputs['Base Color'].default_value=(*rgb,1)
    def noise(scale,vec,det):
        a=n.new('ShaderNodeTexNoise')
        a.inputs['Scale'].default_value=scale
        a.inputs['Detail'].default_value=det
        a.inputs['Roughness'].default_value=.64
        link(vec,a.inputs[0]); return a.outputs[0]
    def mathop(op,a,b):
        t=n.new('ShaderNodeMath');t.operation=op
        for i,v in enumerate([a,b]):
            if isinstance(v,(float,int)):t.inputs[i].default_value=v
            else:link(v,t.inputs[i])
        return t.outputs[0]
    def ramp(f,colors):
        a=n.new('ShaderNodeValToRGB'); link(f,a.inputs[0])
        es=a.color_ramp.elements
        for i,(p,c) in enumerate(colors):
            z=es[i] if i<2 else es.new(p)
            z.position=p; z.color=(*c,1)
        return a.outputs[0]
    def scale(s):return tuple(min(.86,x*s) for x in rgb)
    coord=n.new('ShaderNodeTexCoord').outputs['Object']
    geom=n.new('ShaderNodeNewGeometry')
    if key=='Canvas':
        rest=n.new('ShaderNodeAttribute');rest.attribute_name='GEAR_pattern'
        coord=rest.outputs['Vector']
    v=coord
    if kind=='wood':
        nm=n.new('ShaderNodeVectorMath');nm.operation='MULTIPLY'
        link(v,nm.inputs[0]);nm.inputs[1].default_value=(.5,.5,8.1)
        v=nm.outputs[0]
    a=noise(7,coord,4); b=noise(71 if kind=='wood' else 187,v,2.8)
    g=mathop('ADD',mathop('MULTIPLY',a,.48),mathop('MULTIPLY',b,.52))
    fg=mathop('ADD',g,mathop('MULTIPLY',geom.outputs['Random Per Island'],.11))
    colors=[(.32,scale(.2)),(.53,scale(.89)),(.66,scale(1.32)),(.76,scale(1.72))]
    if kind in ('iron','paint'):
        colors=[(.28,(.082,.029,.012)),(.412,(.229,.074,.023)),(.439,scale(.42)),(.57,rgb),(.75,scale(1.63))]
    if key=='Rim':
        colors=[(.31,(.152,.075,.034)),(.421,(.281,.097,.031)),(.469,(.088,.042,.019)),(.487,(.012,.023,.028)),(.51,scale(.62)),(.573,rgb),(.673,scale(1.27))]
    if kind=='wood':
        colors=[(.29,scale(.11)),(.456,scale(.45)),(.56,rgb),(.69,scale(1.46))]
    albedo=ramp(fg,colors)
    def multcolor(A,B):
        mn=n.new('ShaderNodeMixRGB');mn.blend_type='MULTIPLY'
        mn.inputs[0].default_value=1.
        link(A,mn.inputs[1]);link(B,mn.inputs[2])
        return mn.outputs[0]
    if key=='News':
        pat=n.new('ShaderNodeAttribute');pat.attribute_name='GEAR_pattern'
        image=n.new('ShaderNodeTexImage');image.image=pulp_map()
        link(pat.outputs['Vector'],image.inputs['Vector'])
        ink=ramp(image.outputs[0],[(.046,(.084,.08,.107)),(.661,(.441,.409,.453)),(.992,(1.,1.,1.))])
        albedo=multcolor(albedo,ink)
    if key=='Bitt':
        # Waterline of wear on the casting. Layer ochre under old pitch,
        # with pits within the larger breaks and polished, scoured iron
        # around the throat where the crossing hawser works on the post.
        h=n.new('ShaderNodeSeparateXYZ')
        link(coord,h.inputs[0])
        high=noise(293,coord,2)
        mottled=mathop('ADD',mathop('MULTIPLY',a,.68),mathop('MULTIPLY',b,.32))
        ferric=ramp(mottled,[(.18,(.056,.013,.006)),(.38,(.235,.058,.011)),(.442,(.119,.029,.009)),(.469,(.31,.114,.034)),(.486,(.019,.018,.017)),(.518,(.033,.041,.044)),(.688,(.082,.087,.096))])
        scuff=mathop('ADD',h.outputs[2],mathop('MULTIPLY',a,.029))
        band=ramp(scuff,[(0,(0,)*3),(.194,(0,)*3),(.206,(.86,)*3),(.261,(.97,)*3),(.277,(0,)*3)])
        worn=n.new('ShaderNodeMixRGB')
        link(band,worn.inputs[0]);link(ferric,worn.inputs[1])
        link(ramp(b,[(.26,(.058,.038,.019)),(.51,(.255,.218,.173)),(.73,(.458,.434,.361))]),worn.inputs[2])
        albedo=worn.outputs[0]
        pitted=ramp(mottled,[(.29,(.19,)*3),(.464,(.51,)*3),(.50,(.926,)*3),(.6,(.91,)*3)])
        b=mathop('ADD',pitted,mathop('MULTIPLY',high,.63))
    if kind=='rope':
        uv=n.new('ShaderNodeUVMap');uv.uv_map='GEAR_lay'
        sep=n.new('ShaderNodeSeparateXYZ');link(uv.outputs[0],sep.inputs[0])
        def lobed(f,d):
            q=mathop('ADD',sep.outputs[0],mathop('MULTIPLY',sep.outputs[1],d))
            return mathop('MULTIPLY',mathop('ADD',mathop('COSINE',mathop('MULTIPLY',q,tau*f),0),1.),.5)
        ply=lobed(3,1.)
        hair=lobed(24,-.51)
        stripes=ramp(ply,[(0.,(.28,.232,.2)),(.077,(.59,.53,.47)),(.4,(1.,.98,.89)),(.98,(1.34,1.31,1.21))])
        albedo=multcolor(albedo,stripes)
        b=mathop('ADD',mathop('ADD',mathop('MULTIPLY',b,.586),mathop('MULTIPLY',hair,.061)),mathop('MULTIPLY',ply,.637))
    if key in ('Canvas','Wax','Olive'):
        # Pattern space locked to the undeformed material for edge wear, wet
        # creases and linen cross-hatching during motion.
        pat=n.new('ShaderNodeAttribute');pat.attribute_name='GEAR_pattern'
        ss=n.new('ShaderNodeSeparateXYZ');link(pat.outputs['Vector'],ss.inputs[0])
        grime=noise(9,pat.outputs['Vector'],6)
        hem=mathop('ADD',ss.outputs[0],mathop('MULTIPLY',grime,.257))
        soak=ramp(mathop('MULTIPLY',hem,.57),[(0,(1,1,1)),(.735,(1,1,1)),(.797,(.70,.66,.53)),(.896,(.326,.266,.20))])
        albedo=multcolor(albedo,soak)
        if key=='Canvas':
            # Driven rain follows the warp. An earlier tide mark sits above
            # the dark, saturated hem. Irregular clumps of wet linen catch
            # light on the convex side, burnished grey along the fold.
            streak=n.new('ShaderNodeVectorMath');streak.operation='MULTIPLY'
            link(coord,streak.inputs[0]);streak.inputs[1].default_value=(.38,4.9,1.)
            tide=noise(11,streak.outputs[0],3.7)
            tide_height=mathop('ADD',ss.outputs[0],mathop('ADD',mathop('MULTIPLY',grime,.31),mathop('MULTIPLY',tide,.132)))
            stain=mathop('MULTIPLY',.59,tide_height)
            stain_colour=ramp(stain,[(.0,(1,1,1)),(.789,(1.,.983,.94)),(.796,(.797,.686,.511)),(.801,(.933,.873,.76)),(.834,(.861,.746,.651)),(.851,(.442,.373,.31)),(.97,(.386,.331,.27))])
            albedo=multcolor(albedo,stain_colour)
            oil=mathop('ADD',mathop('MULTIPLY',tide,.58),mathop('MULTIPLY',grime,.42))
            streaks=ramp(oil,[(.22,(.26,.22,.18)),(.374,(.51,.45,.39)),(.402,(.77,.74,.67)),(.483,(.978,.95,.92)),(.612,(1.1,1.097,1.135))])
            albedo=multcolor(albedo,streaks)
            wetness=ramp(stain,[(.41,(.026,)*3),(.796,(.091,)*3),(.849,(.33,)*3),(.904,(.563,)*3)])
        warp=mathop('SINE',mathop('MULTIPLY',ss.outputs[0],tau*323.),0)
        weft=mathop('SINE',mathop('MULTIPLY',ss.outputs[1],tau*314.),0)
        b=mathop('ADD',mathop('MULTIPLY',b,.57),mathop('MULTIPLY',mathop('MULTIPLY',warp,weft),.286))

    height=n.new('ShaderNodeSeparateXYZ'); link(geom.outputs[0],height.inputs[0])
    wet=mathop('ADD',height.outputs[2],mathop('MULTIPLY',a,.15))
    dirt=ramp(wet,[(.08,(.33,.31,.29)),(.21,(1,1,1))])
    blend=n.new('ShaderNodeMixRGB');blend.blend_type='MULTIPLY';blend.inputs[0].default_value=1.
    link(albedo,blend.inputs[1]);link(dirt,blend.inputs[2]);link(blend.outputs[0],bs.inputs['Base Color'])
    rough=mathop('ADD',mathop('MULTIPLY',a,1.18),r-.65)
    link(mathop('MAXIMUM',rough,.087),bs.inputs['Roughness'])
    bump=n.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.58
    bump.inputs['Distance'].default_value=.0017 if kind!='ice' else .0006
    if kind=='rope':bump.inputs['Distance'].default_value=.0046
    link(b,bump.inputs['Height']);link(bump.outputs[0],bs.inputs['Normal'])
    if key=='Bitt':
        link(mathop('MAXIMUM',mathop('SUBTRACT',mathop('ADD',mathop('MULTIPLY',pitted,-.534),.767),mathop('MULTIPLY',band,.19)),.158),bs.inputs['Roughness'])
        bump.inputs['Distance'].default_value=.0039
        link(mathop('MAXIMUM',.18,pitted),bs.inputs['Metallic'])
    if kind in ('ice','frost'):
        link(ramp(fg,[(.31,(.245,.39,.42)),(.61,(.72,.777,.744)),(.80,(.839,.848,.855))]),bs.inputs['Base Color'])
        bs.inputs['Transmission Weight'].default_value=.534 if kind=='ice' else 0
        bs.inputs['Coat Weight'].default_value=.39
        bs.inputs['Coat Roughness'].default_value=.085
        bs.inputs['Subsurface Weight'].default_value=.13 if kind=='ice' else .05
        bs.inputs['Subsurface Scale'].default_value=.006
        bs.inputs['IOR'].default_value=1.31
    if kind=='ice':
        # Surface fracture planes, trapped air, whitened crushed edges. Permit
        # shadow rays to reach the chips below the first layer.
        import craft
        craft._shadow_through(nt,bs,(.955,.975,.994),.633)
        planes=n.new('ShaderNodeTexVoronoi')
        planes.feature='DISTANCE_TO_EDGE';planes.inputs['Scale'].default_value=53
        link(coord,planes.inputs['Vector'])
        hair=ramp(planes.outputs[0],[(0.,(.84,.89,.91)),(.018,(.58,.718,.762)),(.34,(.73,.792,.833))])
        fracture=n.new('ShaderNodeMixRGB')
        link(b,fracture.inputs[0])
        link(hair,fracture.inputs[1])
        fracture.inputs[2].default_value=(.584,.701,.751,1.)
        link(fracture.outputs[0],bs.inputs['Base Color'])
        trans=ramp(geom.outputs['Random Per Island'],[(0,(.28,.28,.28)),(.28,(.522,.522,.522)),(.92,(.864,.864,.864))])
        link(trans,bs.inputs['Transmission Weight'])
        bs.inputs['Subsurface Weight'].default_value=.068
        link(mathop('ADD',mathop('MULTIPLY',b,.174),.026),bs.inputs['Roughness'])
        bs.inputs['Coat Weight'].default_value=.65
        bs.inputs['Coat Roughness'].default_value=.093
        cp=n.new('ShaderNodeBump')
        cp.inputs['Distance'].default_value=.0011
        cp.inputs['Strength'].default_value=.56
        link(b,cp.inputs['Height'])
        link(cp.outputs[0],bs.inputs['Coat Normal'])
        # Broken skin, variable frost with clear bands. A dry plane is
        # brightest at its rough edge, a wet one almost clear down the face.
        fine=noise(677,coord,2)
        mist=mathop('ADD',mathop('MULTIPLY',fine,.39),mathop('MULTIPLY',a,.61))
        frost=ramp(mist,[(.35,(.95,)*3),(.517,(.852,)*3),(.609,(.476,)*3),(.73,(.21,)*3)])
        link(frost,bs.inputs['Transmission Weight'])
        link(mathop('MAXIMUM',.043,mathop('ADD',mathop('MULTIPLY',mist,.57),-.179)),bs.inputs['Roughness'])
        bump.inputs['Distance'].default_value=.0015
        bs.inputs['Subsurface Weight'].default_value=.012
        bs.inputs['Coat Roughness'].default_value=.043
    if kind=='glass':
        bs.inputs['IOR'].default_value=1.492
        bs.inputs['Transmission Weight'].default_value=.78
        bs.inputs['Coat Weight'].default_value=.63
        bs.inputs['Coat Roughness'].default_value=.068
        bump.inputs['Distance'].default_value=.00027
        link(mathop('ADD',mathop('MULTIPLY',a,.19),.038),bs.inputs['Roughness'])
    if kind=='water':
        bs.inputs['Transmission Weight'].default_value=.716
        bs.inputs['IOR'].default_value=1.333
        bs.inputs['Coat Weight'].default_value=.92
        bs.inputs['Coat Roughness'].default_value=.052
        bump.inputs['Distance'].default_value=.00008
    if kind=='cloth':bs.inputs['Sheen Weight'].default_value=.115
    if key=='Canvas':
        link(mathop('MAXIMUM',mathop('SUBTRACT',rough,mathop('MULTIPLY',hem,.11)),.16),bs.inputs['Roughness'])
        link(wetness,bs.inputs['Coat Weight'])
        link(mathop('MAXIMUM',.098,mathop('SUBTRACT',mathop('MULTIPLY',oil,.68),.095)),bs.inputs['Coat Roughness'])
        bs.inputs['Sheen Weight'].default_value=.052
        # Broken creases create a more uneven glint than the woven sky side.
        wrinkle=n.new('ShaderNodeTexVoronoi')
        wrinkle.feature='DISTANCE_TO_EDGE'
        wrinkle.inputs['Scale'].default_value=16
        link(coord,wrinkle.inputs[0])
        crush=ramp(wrinkle.outputs[0],[(0.,(.18,)*3),(.046,(.523,)*3),(.11,(.26,)*3),(.4,(.21,)*3)])
        link(mathop('ADD',b,mathop('MULTIPLY',crush,.643)),bump.inputs['Height'])
        bump.inputs['Distance'].default_value=.0026
    # Keep the material graph editable after loading the saved shot.
    levels={}
    def visit(node,depth):
        if levels.get(node,-1)>=depth:
            return
        levels[node]=depth
        for inp in node.inputs:
            for src in inp.links:
                visit(src.from_node,depth+1)
    visit(n.get('Material Output'),0)
    offsets={}
    for node in list(n):
        if node not in levels:
            n.remove(node)
            continue
        d=levels[node]
        node.location=(410-238*d,offsets.get(d,260))
        offsets[d]=node.location.y-(470 if node.type in ('TEX_NOISE','VALTORGB','TEX_COORD','NEW_GEOMETRY','TEX_VORONOI') else 280)
    return mat

def basis(axis):
    w=V(axis).normalized()
    u=(Y if abs(w.y)<.8 else Z).cross(w).normalized()
    return u,w.cross(u),w

class Batch:
    def __init__(self,name,pos=(0,0,0),angle=0):
        self.name='GEAR_'+name;self.pos=pos;self.angle=angle
        self.v=[];self.f=[];self.mi=[];self.sm=[];self.slots={};self.twists=[]
    def add(self,verts,faces,m,smooth=False):
        k=len(self.v); self.v.extend(verts)
        self.f.extend([tuple(i+k for i in f) for f in faces])
        self.mi.extend([self.slots.setdefault(m,len(self.slots))]*len(faces))
        self.sm.extend([smooth]*len(faces))
    def finish(self):
        me=bpy.data.meshes.new(self.name);me.from_pydata(self.v,[],self.f)
        if self.twists:
            import numpy as np
            uv=me.uv_layers.new(name='GEAR_lay')
            coords=np.zeros((len(me.loops),2),np.float32)
            for face,n,dist in self.twists:
                off=me.polygons[face].loop_start
                for j in range(len(dist)-1):
                    for i in range(n):
                        u=i/n;v=(i+1)/n
                        coords[off:off+4]=[(u,dist[j]),(v,dist[j]),(v,dist[j+1]),(u,dist[j+1])]
                        off+=4
            uv.data.foreach_set('uv',coords.ravel())
        if hasattr(self,'pattern'):
            rest=me.attributes.new('GEAR_pattern','FLOAT_VECTOR','POINT')
            rest.data.foreach_set('vector',[c for p in self.pattern for c in p])
        for m in self.slots:me.materials.append(material(m))
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.sm);me.update()
        ob=bpy.data.objects.new(self.name,me);col.objects.link(ob)
        ob.location=self.pos;ob.rotation_euler=(0,0,self.angle) if isinstance(self.angle,(int,float)) else self.angle
        return ob
    def loft(self,loops,m,cap=False,sm=True,closed=False):
        n=len(loops[0]);k=len(loops);fs=[]
        for i in range(k-1+int(closed)):
            a=i*n;b=(i+1)%k*n
            fs.extend((a+j,a+(j+1)%n,b+(j+1)%n,b+j) for j in range(n))
        if cap:fs.extend([tuple(reversed(range(n))),tuple(range((k-1)*n,k*n))])
        self.add([p for l in loops for p in l],fs,m,sm)
    def rod(self,a,b,r,m,n=8,rb=None):
        a,b=V(a),V(b);u,v,w=basis(b-a)
        unit=[u*cos(i*tau/n)+v*sin(i*tau/n) for i in range(n)]
        self.loft([[p+e*h for e in unit] for p,h in ((a,r),(b,r if rb is None else rb))],m,True,n>7)
    def turn(self,p,profile,m,n=24,axis=Z,cap=False,closed=False):
        p=V(p);u,v,w=basis(axis)
        unit=[u*cos(i*tau/n)+v*sin(i*tau/n) for i in range(n)]
        self.loft([[p+e*r+w*h for e in unit] for r,h in profile],m,cap,True,closed)
    def line(self,pts,r,m,n=5,loop=False):
        pts=list(map(V,pts));ll=[];k=len(pts)
        for j,p in enumerate(pts):
            w=(pts[(j+1)%k if loop else min(j+1,k-1)]-pts[j-1 if loop or j else 0]).normalized()
            if j==0:u,v,w=basis(w)
            else:v=w.cross(u).normalized();u=v.cross(w)
            rad=r[j] if isinstance(r,list) else r
            ll.append([p+rad*(u*cos(i*tau/n)+v*sin(i*tau/n)) for i in range(n)])
        if palette[m][3]=='rope' and not isinstance(r,list) and r>.005:
            # U in turns around the strand, V in local lays along it.
            dist=[0.]
            for j in range(k-1+int(loop)):
                dist.append(dist[-1]+(pts[(j+1)%k]-pts[j]).length/(7.4*r))
            self.twists.append((len(self.f),n,dist))
        self.loft(ll,m,not loop and n>=5,True,loop)
    def ring(self,p,R,r,m,axis=Z,n=22,k=5):
        self.turn(p,[(R+r*cos(i*tau/k),r*sin(i*tau/k)) for i in range(k)],m,n,axis,closed=True)
    def box(self,p,size,m,be=.0,angle=0):
        a,b,c=(s*.5 for s in size);d=min(a*.84,b*.84,c*.84,be)
        p=V(p);rot=Matrix.Rotation(angle,3,'Z') if isinstance(angle,(int,float)) else Euler(angle).to_matrix()
        def ring(x,y,z,t):
            return [p+rot@V((i,j,z)) for i,j in ((-x+t,-y),(x-t,-y),(x,-y+t),(x,y-t),(x-t,y),(-x+t,y),(-x,y-t),(-x,-y+t))]
        if d:
            self.loft([ring(a-d,b-d,-c,d*.25),ring(a,b,-c+d,d),ring(a,b,c-d,d),ring(a-d,b-d,c,d*.25)],m,True,False)
        else:self.loft([ring(a,b,z,0)[::2] for z in (-c,c)],m,True,False)
    def grid(self,fn,n,k,m):
        self.add([fn(i/n,j/k) for j in range(k+1) for i in range(n+1)],[(i,i+1,i+2+n,i+1+n) for j in range(k) for i in range(j*(n+1),j*(n+1)+n)],m,True)


class Flakes:
    """Tiny repeats on this prop only. Loose points carry the placements.
    The connected components of the same mesh are the variant library,
    split by GEAR_model. No external objects or collection dependencies."""
    def __init__(self,title,pos,angle=0):
        self.mesh=Batch(title,pos,angle)
        self.ids=[]
        self.points=[]
        self.count=0
    def model(self):
        self.ids.extend([self.count]*(len(self.mesh.v)-len(self.ids)))
        self.count+=1
    def put(self,pt,idx,scale,rotation):
        self.points.append((pt,idx,scale,rotation))
    def finish(self):
        n=len(self.mesh.v)
        self.mesh.v.extend([q[0] for q in self.points])
        ob=self.mesh.finish()
        a=ob.data.attributes
        a.new('GEAR_mount','BOOLEAN','POINT').data.foreach_set('value',[False]*n+[True]*len(self.points))
        a.new('GEAR_model','INT','POINT').data.foreach_set('value',self.ids+[q[1] for q in self.points])
        for i,name in enumerate(('GEAR_size','GEAR_turn'),2):
            a.new(name,'FLOAT_VECTOR','POINT').data.foreach_set('vector',[0.]*(3*n)+[v for q in self.points for v in q[i]])
        tree=bpy.data.node_groups.get('GEAR_scatter')
        if not tree:
            tree=bpy.data.node_groups.new('GEAR_scatter','GeometryNodeTree')
            for direction in ['INPUT','OUTPUT']:
                tree.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
            def node(name,x,y):
                a=tree.nodes.new(name);a.location=(x,y)
                return a
            def attr(name,t,x,y):
                f=node('GeometryNodeInputNamedAttribute',x,y)
                f.data_type=t;f.inputs['Name'].default_value=name
                return f.outputs[0]
            L=tree.links.new
            gi=node('NodeGroupInput',-880,420)
            sep=node('GeometryNodeSeparateGeometry',-630,420)
            split=node('GeometryNodeSplitToInstances',-364,240)
            split.domain='POINT'
            inst=node('GeometryNodeInstanceOnPoints',-45,420)
            out=node('NodeGroupOutput',210,420)
            L(gi.outputs[0],sep.inputs[0])
            L(attr('GEAR_mount','BOOLEAN',-881,289),sep.inputs[1])
            L(sep.outputs[1],split.inputs[0])
            group=attr('GEAR_model','INT',-622,19)
            L(group,split.inputs['Group ID'])
            L(sep.outputs[0],inst.inputs[0]);L(split.outputs[0],inst.inputs['Instance'])
            inst.inputs['Pick Instance'].default_value=True
            L(group,inst.inputs['Instance Index'])
            L(attr('GEAR_turn','FLOAT_VECTOR',-361,-6),inst.inputs['Rotation'])
            L(attr('GEAR_size','FLOAT_VECTOR',-361,-208),inst.inputs['Scale'])
            L(inst.outputs[0],out.inputs[0])
        ob.modifiers.new('GEAR_scatter','NODES').node_group=tree
        return ob

def ice_varieties(loc,a):
    # Broken plate ice. Angular broad faces, fresh crushed rims, smaller
    # chips resting in the hollows. Most of the fractures share a plane.
    J=Flakes('loose splinters of ice',loc,a)
    rr=Random(SEED+362)
    for j in range(15):
        n=rr.randint(4,7)
        b=rr.uniform(-.22,.23)
        c=rr.uniform(-.19,.19)
        edge=[]
        for k in range(n):
            t=tau*(k+rr.uniform(-.14,.14))/n
            x=cos(t)*rr.uniform(.82,1.22)
            y=sin(t)*rr.uniform(.65,1.)
            edge.append((x,y,rr.uniform(-.078,.081)))
        loops=[]
        for z,s in [(-.55,.7),(-.39,.94),(.26,1.),(.405,.934),(.466,.79)]:
            loops.append([V((x*s+.17*z,y*s,z+x*b+y*c+d))*.02 for x,y,d in edge])
        M=J.mesh
        start=len(M.f)
        M.loft(loops,'Ice',True,False)
        # A couple of freshly fractured, rougher facets.
        for k in range(1+j%4):
            M.mi[start+n*3+rr.randrange(n)]=M.slots.setdefault('IceBed',len(M.slots))
        J.model()
    return J

def net_knots(i,loc,a):
    J=Flakes('seine knots %d'%i,loc,a)
    for j in range(3):
        m=['Jade','Kelp','Hemp'][i]
        J.mesh.ring((0,0,0),.0049,.0037,m,(.7,.4,.38+j*.31),8,4)
        J.mesh.rod((-.004,.003,.004),(.005,-.003,-.004),.005,m,6)
        J.model()
    return J

def tyre_muck(B,p):
    # A carried line of harbour mud and scrap stuck to the steel bead.
    # The rubbed-off tread stays dark. Larger patches catch oyster shell
    # and the little translucent scales tracked from the stall.
    rr=Random(15441)
    for j in range(179):
        a=rr.uniform(-2.71,.27)
        if j%3:a=rr.gauss(rr.choice([-.53,-1.37,-1.751,-2.221]),.115)
        rad=rr.uniform(.29,.34)
        x=.0192+.004*cos(40*(rad-.328))
        if rad<.311:x=.0193
        if rad>.336:x=.017
        m=rr.choice(['Rust','Grease','Silt','Grease','Silt','Wrack'])
        d=Y*cos(a)+Z*sin(a)
        t=Z*cos(a)-Y*sin(a)
        q=p+x*X+d*rad
        w=rr.uniform(.0024,.0082)
        l=rr.uniform(.005,.0191)
        if j%6==0:
            m=rr.choice(['Nacre','Galvanised','Nacre'])
            l*=.57
        v=[q+X*rr.uniform(.0015,.0047)]
        for i in range(6):
            b=tau*i/6
            v.append(q+t*l*cos(b)*rr.uniform(.63,1.17)+d*w*sin(b)*rr.uniform(.65,1.14)-X*rr.uniform(-.0008,.0021))
        B.add(v,[(0,j+1,1+(j+1)%6) for j in range(6)],m,True)
    # Stops and grease collecting under the axle, then a replacement spoke
    # retained by a crude wire whipping and its turned back end.
    for j in range(11):
        a=rr.uniform(-3.04,.216)
        d=Y*cos(a)+Z*sin(a)
        q=p+X*.055+d*.053
        B.line([q-.004*d,q+.004*d,q+.009*d-.008*Z,q+.009*d-Z*rr.uniform(.004,.013)],
               [.0016,.0047,.0032,.00052],rr.choice(['Rust','Grease','Silt']),3)
    a=tau*12/16+.18
    d=Y*cos(a)+Z*sin(a)
    for j in range(6):
        q=p+(.191+.0045*j)*d+X*(.016-.0006*j)
        B.ring(q,.0118,.00265,'Galvanised' if j!=3 else 'Rust',d,9,4)
    B.line([q+.012*X,q+X*.011+.018*d,q+.016*X+.021*d,q+X*.014+.034*d],.002,'Rust',4)
    for j in range(9):
        b=a+rr.uniform(-.027,.028)
        q=p+(.216+rr.uniform(.011,.045))*(cos(b)*Y+sin(b)*Z)+.017*X
        B.line([q,q+d*.012,q+.027*d-.004*X],[.0006,.0017,.0004],rr.choice(['Deal','New','Pitch']),3)
    # A broken straw under the brass nipple.
    for j in range(14):
        a=rr.uniform(-2.35,-2.19)
        q=p+X*.011+.296*(Y*cos(a)+Z*sin(a))
        l=rr.uniform(.029,.098)
        B.line([q,q+X*.011+Z*l*.26,q+X*.012+Y*l*.25+Z*l*.55,q+X*.015+Y*l*rr.uniform(-.51,.79)+Z*l*.61],
            [.0019,.0018,.0013,.0006],rr.choice(['Rush','Oil','Wrack','Pitch']),3)

def wheel_stop():
    # Sawn from an already painted pallet board. Rounded/chipped corners,
    # bent staple with a short loop to pull it out without kneeling down.
    B=Batch('barrow scotch',transform(cart,yaw,(.46,-.093,0)),yaw-.115)
    A=[(.001,-.0017),(.008,.009),(-.014,.022),(-.116,.067),(-.151,.073),(-.157,.068),(-.167,.009),(-.162,-.001)]
    rings=[]
    for x,d in [(-.069,.004),(-.064,0),(.062,0),(.069,.005)]:
        rings.append([(x,y*(1-d*9)-d*1.23,z*(1-d*23)+d) for y,z in A])
    B.loft(rings,'Deal',True,False)
    rr=Random(SEED+994)
    for j in range(23):
        y=rr.uniform(-.155,-.092);z=rr.uniform(.006,.052)
        p=V((.069,y,z))
        B.line([p,p+.01*Y+.001*Z,p+Y*rr.uniform(.024,.061)],[.0006,.002,.0008],rr.choice(['Pitch','Grease','New','Rust']),3)
    B.box((0,-.158,.039),(.131,.006,.056),'Oxide',.002,(-.163,0,0))
    B.line([(-.024,-.158,.04),(-.022,-.183,.043),(.006,-.186,.049),(.008,-.156,.044)],.004,'Galvanised',6)
    B.line(smooth([(-.013,-.173,.042),(.018,-.201,.036),(.012,-.236,.01),(-.026,-.278,.009),(-.067,-.264,.009),(-.053,-.216,.019),(-.014,-.192,.056),(-.013,-.162,.043)],3),.0078,'Manila',6)
    for j in range(3):
        B.ring((-.008,-.193-.004*j,.043),.014,.0037,'Poly' if j==1 else 'Tar',Y,10,4)
    B.finish()

def wheel(s):
    B=Batch('spoked wheel',cart,yaw)
    p=V((s*.465,.016,.343));axis=X*s
    B.turn(p,[(.315,-.026),(.338,-.024),(.345,-.013),(.345,.013),(.339,.022),(.314,.025)],'Rubber' if s>0 else 'Tar',56,axis,closed=True)
    B.turn(p,[(.289,-.02),(.315,-.019),(.321,-.016),(.32,.018),(.313,.022),(.289,.018)],'Rim' if s>0 else 'Rust',52,axis,closed=True)
    B.ring(p+axis*.019,.307,.0045,'Galvanised',axis,52)
    B.turn(p,[(.043,-.085),(.065,-.042),(.065,-.024),(.049,-.011),(.049,.022),(.063,.031),(.062,.053),(.04,.064),(.032,.075)],'Tar',24,axis,True)
    if s==1:
        hubwork(B,p)
        tyre_muck(B,p)
        wheel_stop()
    B.rod(p+axis*.072,p+axis*.092,.027,'Grease',6)
    B.ring(p+axis*.065,.04,.008,'Rust',axis)
    for i in range(16):
        a=tau*i/16+.18;d=Y*cos(a)+Z*sin(a)
        B.rod(p+d*.043+axis*.037*(-1)**i,p+d*.301,.012,'New' if i==12 and s==1 else 'Rim' if i%5 else 'Rust',7,.007)
        B.rod(p+d*.273,p+d*.292,.012,'Galvanised',7)
    B.finish()

def barrow():
    B=Batch('fish porters barrow',cart,yaw)
    B.rod((-.535,.016,.343),(.535,.016,.343),.028,'Grease',12)
    for s in (-1,1):
        wheel(s)
        running_gear(B,s)
        B.box((s*.288,-.54,.414),(.064,2.27,.068),'Pitch',.006)
        B.rod((s*.288,-1.625,.414),(s*.288,-1.943,.414),.031,'Deal',12,.026)
        B.box((s*.288,-.575,.193),(.049,.066,.388),'Green',.004)
        B.rod((s*.288,-.58,.062),(s*.288,-.231,.408),.014,'Rust')
        for y in (-.595,.016,.51):
            B.box((s*.288,y,.412),(.073,.056,.081),'Tar',.004)
            B.rod((s*.27,y,.412),(s*.332,y,.412),.016,'Galvanised',6)
    for j in range(8):
        B.box((0,-.607+j*.158,.47),(.784,.154,.047),'Pitch' if j%3 else 'Deal',.004)
    for s in (-1,1):
        B.box((s*.384,-.054,.484),(.024,1.27,.075),'Green',.004)
    B.finish()

# Offcut strokes, small chalk numbers and stamped tickets. Coordinates use
# the local right/up vectors of the board, avoiding flat billboard text.
glyphs={
'0':[[(.15,1),(.88,.94),(1,.2),(.68,0),(.1,.12),(.15,1)]],
'1':[[(.1,.75),(.55,1),(.51,0)]],
'2':[[(0,.81),(.35,1),(.9,.86),(.85,.57),(.06,.04),(1,.08)]],
'3':[[(.03,.97),(.74,.96),(.96,.78),(.44,.53),(.95,.39),(.9,.11),(.28,0),(0,.14)]],
'4':[[ (.68,.97),(.02,.31),(1,.33)],[(.75,.84),(.77,0)]],
'5':[[(.97,1),(.17,.96),(.07,.55),(.79,.6),(1,.35),(.87,.07),(.32,0),(0,.11)]],
'6':[[(.9,.98),(.3,.83),(.05,.45),(.18,.06),(.85,0),(.97,.44),(.34,.5),(.11,.34)]],
'7':[[(0,.93),(.99,1),(.29,0)]],
'8':[[(.15,.53),(.9,.57),(.91,.96),(.08,.95),(.08,.61),(.95,.37),(.8,.02),(.04,.09),(.15,.53)]],
'9':[[(.12,.03),(.71,.11),(.91,.48),(.91,.97),(.07,.94),(.0,.56),(.3,.44),(.91,.55)]],
'K':[[(0,.98),(0,.01)],[(1,1),(.01,.46),(.95,.02)]],
'B':[[(0,.0),(.0,.98),(.67,.96),(.9,.71),(.26,.5),(.88,.42),(.95,.09),(0,0)]],
'M':[[(0,0),(.02,1),(.52,.41),(.96,.96),(1,0)]]}
def number(B,txt,p,u,v,height,thick,m):
    for i,c in enumerate(txt):
        for group in glyphs.get(c,[]):
            B.line([p+u*((x*.645+.83*i)*height)+v*(y*height) for x,y in group],thick,m,4)

def tally(B,p,U,V0,N):
    for j in range(5):
        if j==4:a,b=(-.008,.005),(.067,.029)
        else:
            t=.016*j
            a,b=(t,R.uniform(-.002,.006)),(t+.006,R.uniform(.033,.042))
        B.line([p+U*(a[0]*(1-t)+b[0]*t+.001*sin(t*8))+V0*(a[1]*(1-t)+b[1]*t) for t in (0,.19,.39,.72,1)], [.001,.0026,.0019,.0027,.0008],'Chalk',5)

def ticket(B,p,n,i):
    # torn, double-layer paper, curled bottom, small rule and tally
    u=Z.cross(n)
    angle=R.uniform(-.24,.24)
    v=Z*cos(angle)-u*sin(angle);u=u*cos(angle)+Z*sin(angle)
    def T(x,y,d=0):
        return p+u*x+v*y+n*(d+.002+.007*(y/.08)**2)
    B.grid(lambda x,y:T((x-.5)*.065,-.073+y*.084+.0024*sin(19*x)*(1-y)),6,4,'Ticket' if i%4 else 'Putty')
    B.rod(T(0,0,-.004),T(0,0,.0025),.0043,'Rust',6)
    B.rod(T(-.027,-.014,.0007),T(.027,-.014,.0007),.00145,'Red',4)
    if i<4:
        number(B,str(12+7*i),T(-.017,-.045,.0017),u,v-n*.067,.021,.0017,'Grease')
        for k in range(3):
            B.rod(T(-.022,-.052-k*.005,.0011),T(.022-.006*k,-.052-k*.005,.0011),.00073,'Oil',3)

def ferric(B,p,n,t):
    u=Z.cross(n)
    dist=R.uniform(.018,t)
    # Capillary run splits along the grain.
    for dx,sz in ((0,1),(.004,.28)):
        center=p+u*dx
        lengths=[.007,.0058,.0028,.003,.0006]
        edge=[center-Z*(j*.25*dist*sz)+u*R.uniform(-.0017,.0017) for j in range(5)]
        B.add([e+u*s*r*sz+n*.00035 for e,r in zip(edge,lengths) for s in [-1,1]],[(j,j+1,j+3,j+2) for j in range(0,8,2)],'Rust' if dx==0 else 'Grease')

def split_end(B,s,w,d,z,t,m,i,j):
    # Grain-separated slat, two splinters following the break.
    x=s*(w*.5-.009)
    a=R.uniform(-.18,.1)
    r=d/2
    def point(y,h,q):
        return V((x+.009*q,y,z+h))
    for sign in [-1,1]:
        yy=[-r,-r+.048,a,a+.082,r-.07,r]
        loops=[]
        for k,y in enumerate(yy):
            z0=[0,.003,-.002,.006,.005,.001][k]
            gap=[.007,.005,.002,.001,.0004,.0002][k]
            lo,hi=sorted((z0+sign*gap,sign*t*.498))
            loops.append([point(y,h,q) for h,q in [(lo,-.78),(lo+.002,-1),(hi-.002,-1),(hi,-.8),(hi,.81),(hi-.002,1),(lo+.002,1),(lo,.81)]])
        B.loft(loops,m,True,False)
    B.line([point(-r+.012,0,s),point(-r+.043,.002,1.4*s),point(-r+.094,.004,1.74*s)], [.0027,.0018,.00015],'New',4)

def crate(i,loc,ang,w=.65,d=.471,h=.224):
    B=Batch('herring box %02d'%i,loc,ang)
    near=i<4
    wood=['Deal','Pitch','Deal','Salt','Salt','Deal','Pitch','Deal','Deal','Salt','Deal','Pitch'][i]
    color=['Green','Salt','Blue','Red','Green','Deal','Blue','Deal','Pitch','Salt','Red','Green'][i]
    for j in range(5):
        B.box(((j-2)*w/5,0,.009),(w/5-.003,d,.019),wood,.002 if near else 0)
    for s in (-1,1):
        for q in (-1,1):
            B.box((s*(w*.5-.039),q*(d*.5-.039),h*.536),(.041,.041,h*.92),'Pitch',.003 if near else 0)
        for j in range(3):
            z=.02+(j+.5)*(h-.02)/3
            t=(h-.02)/3-.005
            B.box((0,s*(d*.5-.009),z+R.uniform(-.0015,.0015)),(w-.038,.018,t),color if j==2 else wood,.002)
            m=wood if j==1 else color
            if i<NSPLIT and s==1 and j==i%2:
                split_end(B,s,w,d,z,t,m,i,j)
            elif j==2 and near:
                for q in (-1,1):
                    B.box((s*(w*.5-.009),q*(d*.25+.033),z),(.018,d*.5-.066,t),m,.003)
                B.box((s*(w*.5-.009),0,z+.019),(.018,.135,.024),m,.0036)
            else:B.box((s*(w*.5-.009),0,z),(.018,d,t),m,.002)
            for q in (-1,1):
                for p,axis in [(V((s*w*.5,q*(d*.5-.04),z)),s*X),(V((q*(w*.5-.04),s*d*.5,z)),s*Y)]:
                    p+=Z*R.uniform(-.009,.01)+Z.cross(axis)*R.uniform(-.003,.003)
                    B.rod(p-axis*.002,p+axis*.004,.0057,'Rust' if R.random()<.26 else 'Tar',7)
                    if near:
                        B.rod(p+axis*.0034,p+axis*.0048,.0037,'Grease' if j==0 else 'Galvanised',6)
                        B.rod(p+.0048*axis-.0026*Z,p+.0048*axis+.0026*Z,.00073,'Grease',4)
                        if (s>0 and axis.x) or s<0 and axis.y:ferric(B,p,axis,t*.5-.006)
                        p+=.014*Z.cross(axis)*(-q)
                        B.rod(p-.001*axis,p+.0006*axis,.0025,'Grease',6)
        # Cold-rolled corner repair straps
        for q in (-1,1):
            x=s*(w*.5+.0012);y=q*(d*.5+.0012)
            patina='Galvanised' if (i+q+s)%5==0 else 'Rust' if i%3==2 else 'Tar'
            B.box((x,y-q*.012,.108),(.0027,.028,.207),patina,.0008)
            B.box((x-s*.013,y,.108),(.029,.0028,.207),patina,.0008)
            if near:
                for z in [.038,.112,.190]:
                    p=V((x,y-q*.016,z))
                    B.rod(p,p+s*X*.004,.004,'Galvanised',6)
        if s==1 or i<8:
            ticket(B,V((w*.5,.132,.174 if i%2 else .133)) if s==1 else V((-.216,-d*.5,.177)),X if s==1 else -Y,i)
    if i<12:ticket(B,V((.162,d*.5,.151)),Y,i)
    if near:
        if i!=3:tally(B,V((w*.5+.0009,.009,.105 if i%2 else .039)),Y,Z,X)
        number(B,('M12','K 47','B9','K47')[i],V((w*.5+.001,-.163,.038 if i%2 else .106)),Y,Z,.038,.0032,'Grease' if i==1 else 'Chalk')
        number(B,'B 47',V((-.052,-d*.5-.001,.102)),X,Z,.040,.0029,'Chalk')
        for j in range(56):
            n=R.choice([X,-Y]);u=Z.cross(n)
            p=n*((w if n==X else d)*.5+.0007)+u*R.uniform(-.21,.21)+Z*(.052+.068*R.randrange(3)+R.uniform(-.024,.024))
            if p.z>.156 and n==X and abs(p.y)<.115:continue
            B.line([p+u*j*.011+R.uniform(-.0012,.0012)*Z for j in range(R.randint(2,5))],[.0005,.0013,.001,.0004,.0002],R.choice(['New','Pitch','Grease']),3)
    if i==1:
        splash_corner(B,w,d,h)
        corner_staples(B,w,d,h)
    if i==3:parcel(B,d)
    if i in (0,1,2,3,8):
        # Bend the long unsupported span and all its attached marks together.
        for j,p in enumerate(B.v):
            x,y,z=p
            B.v[j]=(x+.008*(1-(y/(d*.5))**2)*sin(i+16*z),y+.011*(1-(x/(w*.5))**2)*sin(i*2+10*z),z-.003*sin(pi*(y/d+.5))*(z/h))
    B.finish()
    if i in (1,5,7):liner(i,loc,ang,h)
    if i==3:
        B=Batch('haul beneath the sheet',loc,ang)
        B.box((0,0,.117),(.503,.349,.201),'Olive',.043)
        for j in range(4):
            B.ring((-.09+j*.056,0,.213),.108,.017,'Kelp',n=18)
        B.finish()

def ice(B,p,r):
    # Advance the original chipping seed so the change to instancing keeps
    # every centre in the same position, and preserves subsequent crate wear.
    n=R.choice([4,5,6])
    R.random()
    cut=Euler((R.uniform(-.59,.63),R.uniform(-.61,.64),R.uniform(-.9,.9)))
    width=R.uniform(.53,1.12)
    for _ in range(8*n):R.random()
    B.put(p,(len(B.points)*7)%15,(r/.02,r*width/.017,r/.019),cut)

def liner(i,loc,a,h):
    B=Batch('wet liner %02d'%i,loc,a)
    def xyz(u,v):
        x=(u-.5)*.564;y=(v-.5)*.389
        z=h-.062+.078*(abs(u-.5)*2)**6+.064*(abs(v-.5)*2)**6+.015*cos(29*u+17*v)+.009*cos(38*v-4*u)
        return V((x+.006*sin(27*v)+.0033*cos(73*v+45*u),y+.008*cos(23*u)+.002*cos(71*u+24*v),min(z+.0048*cos(u*57+v*28),h+.061)))
    B.box((0,0,.095),(.532,.331,.157),'IceBed' if i==1 else 'Deal',.017)
    if i==1:
        B.finish()
        B=Batch('wax paper in the breeze',loc,a)
    B.grid(xyz,36 if i==1 else 26,29 if i==1 else 19,'News' if i==1 else 'Putty')
    if i==1:
        # Fold over and curl under the thin exposed lip of the brown paper.
        for t in [0,1]:
            B.grid(lambda u,v:xyz(u,t)+V((0,(t-.5)*.006*sin(pi*v),-.005*v)),36,2,'Putty')
            B.grid(lambda u,v:xyz(t,u)+V(((t-.5)*.009*sin(pi*v),0,-.006*v)),29,2,'Putty')
    if i==1:
        B.flat=[(u/36.,v/29.,0.) for v in range(30) for u in range(37)]
        B.flat+=[(0.,0.,0.)]*(len(B.v)-len(B.flat))
        def lift(p,mode):
            x,y,z=p
            # Only the four loose corners project above the wet ice.
            w=max(0,min(1,(z-h+.035)/.092))**1.7*min(1.,abs(x/.261)**3)
            if mode==1:
                x-=.036*w
                y+=.019*w
                z+=w*(.005+.007*cos(27*y))
            elif mode>=2:
                f=cos if mode==2 else sin
                x+=w*.013*f(13*x-32*y)
                y+=w*.009*f(15*x+27*y)
                z+=w*.011*f(39*x-17*y)
            return (x,y,z)
        breeze(B,lift,8.)
        B=Batch('crushed ice in cart',loc,a)
        # Pad of slush with the same crown as the loose chips.
        def drift(u,v):
            p=xyz(.045+.91*u,.063+.874*v)
            p.z=max(p.z-.002,h-.063+.091*(1-((u-.61)**2+(v-.39)**2)*2)+.006*sin(u*30-v*17))
            return p
        B.grid(drift,25,17,'IceBed')
        B.finish()
        B=ice_varieties(loc,a)
        # Crushed remnants retained in the corners of the wet paper.
        for _ in range(ICE_SMALL):
            u=R.uniform(.79,.946);v=R.uniform(.087,.92)
            p=drift(u,v)
            ice(B,p+Z*.003,R.uniform(.004,.015))
        # A few surviving rinds and the melting load of crushed ice.
        for j in range(ICE_LARGE):
            u=R.uniform(.076,.92);v=R.uniform(.07,.92)
            p=xyz(u,v)
            p.z=max(p.z,h-.045+.091*(1-((u-.61)**2+(v-.39)**2)*2)+R.uniform(-.024,.018))
            ice(B,p,R.uniform(.009,.031))
        # Shattered slivers over the crown, under the paper lip and around
        # the exposed corner. A broad range of thicknesses survives the melt.
        rr=Random(SEED+17)
        for j in range(ICE_SHARDS):
            u=rr.uniform(.49,.955)
            v=rr.uniform(.36,.923)
            p=xyz(u,v)
            p.z=max(p.z-.001,h-.042+.091*(1-((u-.61)**2+(v-.39)**2)*2)+rr.uniform(-.012,.019))
            r=rr.uniform(.132,.621)
            B.put(p,j%15,(r,r*rr.uniform(.6,1.19),r*rr.uniform(.37,1.204)),(rr.uniform(-.8,.63),rr.uniform(-1.12,.92),rr.random()*tau))
        # Keep the broken crown inside the moving envelope of the paper.
        # The newspaper corner swings inwards most at the first gust.
        for p,index,sc,rot in B.points:
            if p.y>.074 and p.x>.147:
                rad=max(sc)*.02
                p.x=min(p.x,.237-1.06*rad)
                p.y=min(p.y,.164-1.15*rad)
    B.finish()

def worn_head(B,i,mz):
    rr=Random(SEED+i*977)
    # Chafed crescent of old white lead along the inboard edge, gouges on
    # the crown and swarf at the washers. The cast rim is slightly domed.
    for j in range(46):
        a=rr.uniform(-2.99,.51)
        if j<21:a=rr.gauss(-2.22 if i==2 else -.61,.323)
        t=rr.uniform(.023,.173)
        r=rr.uniform(.156,.183) if j<32 else rr.uniform(.052,.157)
        def point(s):
            z=.3975-max(0.,r-.11)*.111-max(0.,r-.175)*.66
            return (r*cos(a+s*t),r*sin(a+s*t),z)
        m=rr.choice(['Bone','Salt','Rust','Grease','Galvanised'] if j<21 else ['Tar','Rust','Grease'])
        w=rr.uniform(.0016,.0048)
        B.line([point(s) for s in [0,.25,.67,1]], [.0007,w,w*.8,.0004],m,3)
    for sx in [-1,1]:
        p=V((sx*.17,-.16,.044))
        for j in range(4):
            q=p+X*rr.uniform(-.013,.013)
            B.line([q,q+.019*-Y,q+V((rr.uniform(-.017,.014),-.043,0))],[.005,.004,.0005],rr.choice(['Rust','Grease']),3)

def bollard(i):
    x,y,z=base.BOLLARDS[i];mz=base.MOORINGS[i][2]-z
    B=Batch('cast bitt %02d'%i,(x,y,z),[.28,0,-.41,.17,-.18,.49][i])
    B.box((0,0,.021),(.45,.428,.044),'Bitt',.012)
    for s in [-1,1]:
        for q in [-1,1]:
            p=V((s*.17,q*.16,.042))
            B.rod(p,p+Z*.026,.025,'Rust',6)
            B.rod(p+Z*.026,p+Z*.035,.014,'Galvanised')
    B.turn((0,0,0),[(.18,.04),(.18,.064),(.153,.086),(.126,.11),(.118,.168),(.116,mz),(.127,.311),(.182,.338),(.191,.353),(.188,.382),(.175,.39),(.11,.397),(.02,.398)],'Bitt',36,cap=True)
    B.ring((0,0,.348),.184,.006,'Rust',n=34)
    line=[(.14*cos(a),.14*sin(a),mz-.042+.046*a/tau+.011*sin(2*a+i)) for a in (j*tau/36 for j in range(89 if i%2 else 74))]
    m=['Hemp','Hemp','Manila','Graphite','Sisal','Jade'][i]
    if i in (1,2):
        # A crossed riding turn, near the camera side. Lay the upper turn
        # OVER the lower, opening the bight as it comes to the throat.
        worn_head(B,i,mz)
        front=-1.83 if i==1 else -1.49
        for j,(x,y,h) in enumerate(line):
            w=exp(-((j*tau/36-tau-front)/.70)**2)
            fall=exp(-((j*tau/36-2*tau-front)/1.09)**2)
            line[j]=(x*(1+.328*fall),y*(1+.328*fall),h+.022*w-.081*fall+.004*sin(j*.93+i))
        ob=B.finish()
        B=Batch('working hitch %d'%i,ob.location.copy(),ob.rotation_euler.z)
        # High contrast individual ends under the cap and along the bight.
        oakum(B,line,.021,37,947+i)
    B.line(line,.021,m,8)
    bitterend(B,i,line)
    bitt_tail(B,i,m,mz)
    ob=B.finish()
    if i in (1,2):
        # The fleet line ends at its original socket. Give only the slack,
        # extending outwards from the front return, the slow rocking load.
        ob.shape_key_add(name='GEAR_seated',from_mix=False)
        keys=ob.data.shape_keys
        keys.name=B.name+' motion'
        rise=ob.shape_key_add(name='GEAR_taking strain',from_mix=False)
        for v in rise.data:
            x,y,z=v.co
            f=max(0.,min(1.,(-y-.071)*12.9))*min(1.,max(0,(z-.109)*14))*min(1.,max(0.,(.324-z)*15))
            # The cap, bolts and number transferred with bitterend() stay fixed.
            v.co.z+=.029*f
            v.co.y+=.006*f
        for t in range(-4,131,4):
            rise.value=.5-.46*cos(tau*(t+9*i)/96)+.034*sin(.36*t+i)
            rise.keyframe_insert(data_path='value',frame=t)
        keys.animation_data.action.name=B.name+' swell'

# Rings of split willow crossing ash stakes. Separately wound rim and lashings.
def basket(i,loc,a,r,h,tar=False,fallen=False):
    near=i<2 if not tar else i==0
    B=Batch(('tarred scuttle ' if tar else 'willow creel ')+str(i),loc,a if not fallen else (pi/2,0,a))
    k=.82 if not tar else .922
    def profile(t):
        if tar:return r*(.71+.29*t)
        return r*(.83+sin(pi*t)*.19-.025*t+.011*cos(t*20))
    def pt(t,v,dr=0):
        R0=profile(t)*(1+.022*cos(v*3+i)+.013*sin(v*5-2*t))+dr
        # Packed down on the left, sun-brittle reeds bowed between stakes.
        # Only shear the weave itself so the planted base and the handles
        # stay at the lashing points.
        if near:
            R0+=.0038*sin(8*v+11*t)+.0027*cos(55*t-4*v)
        z=t*h*(1+.024*sin(3*v+t)+.016*cos(2*v))
        if near:z+=.0042*sin(v*6+44*t+i)+.0023*cos(18*v-24*t)+.014*cos(v+.34)*sin(pi*t)
        return V((R0*cos(v)+(.016*sin(t*pi) if near else 0),R0*k*sin(v),max(-.001,z)))
    rods=32 if near else 16
    rows=22 if near else 11
    switch=['Willow','Rush','Willow','Rush','Oil'] if not tar else ['Oil','Tar','Oil']
    for j in range(rods):
        v=tau*j/rods
        seg=6 if near else 4
        B.line([pt(t/seg,v+.053*t/seg) for t in range(seg+1)],.0064 if near else .009,R.choice(switch),5 if near else 4)
    breaks={((j*7+4)%17+3,round((-2.48+(j%5)*.269+.07*sin(j+4*i))*rods/tau)%rods) for j in range(10)}
    def band(t,m,amp,mul,offset):
        rings=[]
        for j in range(rods):
            v=tau*j/rods+.053*t
            bias=amp*(-1)**j+offset
            rings.append([pt(t+dt*mul/rows,v,bias+dr) for dt,dr in [(-.47,-.002),(-.44,.003),(.39,.004),(.49,-.0025)]])
        if not near:
            B.loft(rings,m,False,True,True)
            return
        k0=len(B.f)
        B.loft(rings,m,False,True,True)
        for j in range(rods):
            # Incomplete bands, one bright face of rod, sun-bleaching at
            # the outer shoulder. Reeds were woven rotten side inward.
            v=j*tau/rods
            k=k0+4*j
            if (not tar and sin(v+.61)<-.38 and t>.28 and m!='Oil'):
                alt='RushFade' if m=='Rush' else 'Rush' if (j+int(t*37))%7==0 else 'Willow'
                B.mi[k+1]=B.slots.setdefault(alt,len(B.slots))
            if (int(t*rows),j) in breaks:
                # Collapse this single length into a jagged splinter.
                for q in range(4):
                    p=B.f[k+q]
                    B.f[k+q]=p[:2]+(p[2],)
                    B.mi[k+q]=B.slots.setdefault('Rush' if q%2 else 'New',len(B.slots))
    for j in range(rows):
        band((j+.5)/rows,R.choice(switch) if j not in (3,4,rows-3) else ('Oil' if not tar else 'Willow'),.009*(-1)**j,1.,0)
    B.loft([[pt(t,j*tau/rods) for j in range(rods)] for t in (0,.038)],'Oil',True)
    for j,t in enumerate([.025,.947,1.]):
        B.line([pt(t,v*tau/rods,.004) for v in range(rods)],.010 if j!=2 else .014,'Oil' if tar or j==0 else 'Willow',7,True)
    for j in range(0,rods,2 if near else 4):
        v=j*tau/rods
        B.line([pt(1.0+.026*cos(t*tau/8),v+.015,.004+.018*sin(t*tau/8)) for t in range(8)],.004,'Lash',4,True)
    for s in (-1,1):
        v=pi if s<0 else 0
        P=pt(.988,v,.002)
        B.line([pt(.88,v-.32),pt(1,v-.29,.018),P+V((s*.035,-.034,.053)),P+V((s*.036,.034,.052)),pt(1,v+.29,.018),pt(.88,v+.32)],.012,'Hemp',7)
        if near:
            B.rod(P+V((s*.035,-.036,.053)),P+V((s*.036,.036,.052)),.016,'Lash',10)
    if near:
        saltspray(B,pt,tar,SEED+3111+71*i+int(tar)*103)
        if not tar:
            splices(B,pt,rows,i)
            if i==1:creel_number(B,pt)
    if near:B.v=[(x,y,max(-.0024,z)) for x,y,z in B.v]
    B.finish()


def splices(B,pt,rows,i):
    # Weather side. A sprung cane has split into tapering ends, caught
    # with old net yarn in two places. Four later ties are blue nylon.
    rr=Random(SEED+i*325)
    for j in range(10):
        idx=(j*7+4)%17+3
        t=(idx+.5)/rows
        a=-2.48+(j%5)*.269+.07*sin(j+4*i)
        p=pt(t,a,.008)
        side=V((-sin(a),cos(a),0))
        out=V((cos(a),sin(a),0))
        for branch in range(2):
            d=side*rr.uniform(.038,.093)*(-1 if j%3 else 1)
            f=out*rr.uniform(.018,.039)
            z=Z*rr.uniform(-.034,.03)
            B.line([p-out*.006,p+.27*d+.013*out,p+.74*d+z*.39+f,p+d+z+f*1.19],
                  [.0036,.0029,.0019,.00016],rr.choice(['Rush','New','Salt','Willow']),4)
    for start,t,m,count in [(-2.395,.434,'Manila',4),(-1.48,.327,'Poly',4),(-1.237,.763,'Jade',3)]:
        for j in range(count):
            a=start+j*.041
            B.line([pt(t+u,a+q,v) for u,q,v in [(-.092,0,-.012),(-.073,0,.018),(-.03,.012,.022),(.083,.065,.015),(.106,.069,-.011)]],.0034,m,5)
        B.line([pt(t-.048+.021*j,a-.002+.017*sin(j),.017) for j in range(7)],.003,'Lash',4)

def creel_number(B,pt):
    # Salvaged enamel locker number, threaded through a broken wicker.
    angle=-1.936
    p=pt(.717,angle,.039)
    H=Batch('locker tally on creel',B.pos,B.angle)
    H.line([pt(.729,angle,-.024),pt(.76,angle,.006),p,p-.011*Z,p-.016*Z-.01*Y,p-.021*Z,pt(.662,angle,-.015)],.0035,'Poly',5)
    H.finish()
    tilt=B.angle+angle+pi/2
    A=Batch('worn enamel tally',transform(B.pos,B.angle,p),tilt)
    A.box((0,0,-.052),(.092,.0042,.097),'Ivory',.0017)
    A.ring((.001,-.003,-.013),.0064,.0018,'Brass',Y,13,4)
    A.rod((.001,-.004,-.013),(.001,.002,-.013),.005,'Grease',9)
    for z in [-.024,-.083]:
        A.rod((-.041,-.002,z),(.041,-.002,z),.00127,'Oxide',4)
    number(A,'B9',V((-.031,-.0028,-.075)),X,Z,.041,.0027,'Tar')
    rr=Random(5135)
    for j in range(15):
        x=rr.choice([-.044,.043]);z=rr.uniform(-.095,-.017)
        A.line([(x,-.002,z),(x+rr.uniform(-.003,.003),-.0024,z+.004),(x,-.002,z+.009)],[.0006,.0028,.0005],'Rust',3)
    ob=A.finish()
    for f in range(-2,126,3):
        g=gust(f)
        ob.rotation_euler=(-.044-.166*g+.047*sin(.36*f),-.129+.285*g+.068*cos(.285*f),tilt+.071*sin(.29*f)+.18*g)
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    ob.animation_data.action.name=ob.name+' rocking on cord'

def pot(i,loc,a):
    B=Batch('hooped lobster pot %d'%i,loc,a)
    r=.233-.016*(i%3);length=.72+.047*(i%3)
    n=22 if i==0 else 12
    def P(t,b):
        return V((r*cos(b),length*(t-.5),.027+(.293+.026*(i%3))*max(0,sin(b))**.685))
    for j in range(5):
        t=j/4
        B.line([P(t,b*pi/n) for b in range(n+1)],.012,'Grease' if j%2 else 'Galvanised',5)
    for s in [-1,1]:
        B.box((s*r,0,.021),(.045,length+.03,.044),'Pitch',.003)
        B.box((0,s*(length/2-.028),.038),(r*2,.05,.032),'Deal',.003)
    if i==0:
        # Gate lashings and tags attached to the hoop open toward camera.
        for side in [-1,1]:
            q=V((side*r,0,.034))
            for j in range(7):
                B.ring(q+Y*(-.305+j*.009),.031,.0046,'Sisal' if j%4 else 'Jade',Y,10,4)
        for j in range(9):
            u=pi*(j+1)/10
            p=P(0,u)
            t=P(0,u+.039)-p
            B.ring(p,.014,.003,'Lash',t.normalized(),10,4)
    for j in range(1,n):
        B.line([P(t/8,pi*j/n) for t in range(9)],.004,'Jade' if i%2 else 'Kelp',3)
    for j in range(1,16,2):
        B.line([P(j/16,b*pi/n) for b in range(n+1)],.0038,'Kelp',3)
    for s in [-1,1]:
        p=V((0,s*(length*.5-.115),.158))
        B.ring(p,.08,.008,'Rust',Y,14,4)
        for j in range(0,n+1,2):
            b=pi*j/n
            B.rod(p+V((.08*cos(b*1.4-.6),0,.08*sin(b*1.4-.6))),P((s+1)*.5,b),.004,'Lash',4)
        B.line([P((s+1)*.5,.19),V((.18,s*(length*.5+.019),.239)),P((s+1)*.5,1.55)+.024*Z,P((s+1)*.5,2.68)],.009,'Sisal',5)
    B.finish()

def fender(i,loc,a):
    B=Batch('chained fender %d'%i,loc,a)
    r=.265+.01*(i%3);ns=40 if i==0 else 22
    B.turn((0,0,0),[(.144,.018),(.154,.007),(.19,-.001),(.234,.002),(r-.009,.015),(r,.035),(r,.112),(r-.008,.132),(.221,.149),(.181,.15),(.147,.14),(.143,.13),(.171,.121),(.195,.11),(.20,.038),(.15,.03)],'Rubber',ns,closed=True)
    for z in [.056,.102]:
        B.ring((0,0,z),r,.003,'Tar',n=ns,k=4)
    if i==0:tread(B,r)
    # chain reeved through the casing
    for j in range(18):
        t=j*tau/18
        u=(X*cos(t)+Z*sin(t));v=Y if j%2 else u
        p=V((r-.068+.104*cos(t),.018*sin(t),max(.018,.084+.092*sin(t))))
        def link(b):
            q=p+v*(.016*cos(b*tau/8))+(-X*sin(t)+Z*cos(t))*.029*sin(b*tau/8)
            q.z=max(.0045,q.z)
            return q
        B.line([link(b) for b in range(8)],.0057,'Rust' if j%4 else 'Galvanised',4,True)
    B.finish()

def smooth(pts,k):
    pts=list(map(V,pts))
    out=[]
    for j in range(len(pts)-1):
        p=pts[j];q=pts[j+1]
        m=(q-pts[max(j-1,0)])*.5
        n=(pts[min(j+2,len(pts)-1)]-p)*.5
        for t in range(k):
            a=t/k
            out.append(p+(q-p)*(3-2*a)*a*a + m*a*(1-a)**2-n*a*a*(1-a))
    out.append(pts[-1])
    return out

def coil(i,loc,a,r,m):
    B=Batch('warps %02d'%i,loc,a)
    near=i<2
    spacing=.038 if near else .034
    n=36 if near else 19;turns=11 if near else 8
    k=1-.074*(i%4)
    pts=[]
    for j in range(turns*n+1):
        f=j/n;b=f*tau
        layer=f/4
        w=(1-abs((layer%2)-1))
        rad=r-.149+.141*w+.011*sin(b*3+layer)+.011*sin(b*2+.5)
        z=(.0162 if near else .015)+.033*int(layer)+.009*(1+sin(2*b+layer))*(layer*.47)
        # Lift slightly at the crossovers.
        z+=.03*max(0,((layer%1)-.875)*8)
        pts.append(V((rad*cos(b)+layer*.006*sin(i+.31),k*rad*sin(b),z)))
    B.line(pts,spacing*.47,m,9 if near else 5)
    # A fouled last turn sagging into the middle and off the near side.
    if i==0:
        pts2=[pts[-1],(.276,.097,.126),(.228,.185,.145),(.149,.217,.136),
             (.059,.177,.102),(-.04,.092,.058),(-.126,.037,.046),(-.189,-.011,.119),
             (-.23,-.064,.128),(-.267,-.136,.111),(-.279,-.198,.071),(-.264,-.263,.031),
             (-.217,-.309,.016),(-.156,-.32,.016),(-.068,-.311,.016),(-.019,-.327,.016)]
        B.line(smooth(pts2,3),.0177,m,9)
        oakum(B,pts,.0177,158,ROPE_SEEDS[0])
        oakum(B,smooth(pts2,3),.0177,37,ROPE_SEEDS[1])
        # Binding holding the other side together.
        for j in range(3):
            a=-.77+.105*j
            B.line([V((r1*cos(a),r1*sin(a),z)) for r1,z in ((.152,.02),(.145,.075),(.195,.119),(.257,.127),(.315,.102),(.343,.066),(.341,.007))],.0058,'Lash',6)
        for j in range(5):
            p=V(pts2[-1])+V((.002*j,0,.002))
            B.ring(p,.0178,.0029,'Green' if j%2 else 'Lash',X,12,4)
    B.finish()

def floatbob(B,p,axis,r,m,crushed=False):
    # bobbins rather than spheres
    B.turn(p,[(r*.47,-r*1.42),(r*.94,-r*.9),(r*.55 if crushed else r,r*.51),(r*.89,r*1.07),(r*.48,r*1.34)],m,8,axis,cap=True)

def net(i,loc,a,rx,ry,h):
    B=Batch('seine haul %d'%i,loc,a)
    nx,ny=NET_GRIDS[i]
    def xyz(u,v):
        x,y=2*u-1,2*v-1
        x=sin(pi*.5*x);y=sin(pi*.5*y)
        dr=1+.043*cos(8*x+5*y)+.03*sin(9*y-2*x)
        z0=max(0,(1-x*x)*(1-y*y))**.63
        z=h*z0*(.76+.133*cos(4.3*x+2.8*y)+.026*sin(11*y+x)+.043*cos(9*x-4*y))
        return V((rx*x*dr*(1-.208*y*y),ry*y*dr*(1-.204*x*x),z+.007))
    M=['Jade','Kelp','Hemp'][i]
    # two sets of wet, bias-stretched strands and lumps at the crossings
    nodes=[[xyz((j+.19*sin(u*.59+j*.72))/nx,(u+.12*cos(j*.76-u*.41))/ny) for j in range(nx+1)] for u in range(ny+1)]
    if i==0:
        # The earlier flake underneath fills the heap and hides the bare floor
        # through the mesh. Green twine is repeatedly thrown back and forth.
        def under(u,v):
            v=.97*v+.015
            p=xyz(u,v)
            p.z=max(.001,p.z*.85+.01*sin(66*u-9*v))
            return p
        B.grid(under,38,29,'Kelp')
        for j in range(29):
            path=[]
            for t in range(36):
                v=(t+1)/38;u=.021+j/30+.024*sin(6*v+j*.47)
                p=xyz(u,v)
                p.z=max(.005,p.z*.932+.012*sin(53*v+j))
                path.append(p)
            B.line(path,.0041,['Jade','Kelp','Jade','Hemp','Kelp'][j%5],3)
    for axis in (nodes,zip(*nodes)):
        for j,row in enumerate(axis):
            if i==0 and axis is nodes and j==5:
                # Cut several knots off one course. Show the parted ends.
                start=0
                for k in SNIPPED:
                    left=row[k-1].lerp(row[k],.48)+.012*Z-.008*Y
                    B.line(row[start:k]+[left],.004,M,4)
                    for q in (-1,0,1):
                        B.line([left,left+V((.004,.003*q,.004)),left+V((.009,.01*q,.009))],
                               [.0019,.0014,.0003],'Lash',3)
                    start=k+1
                B.line(row[start:],.004,M,4)
            else:
                B.line(list(row),.004 if i==0 else .0055,M if j%8 else 'Lash',4)
    J=net_knots(i,loc,a)
    for j,row in enumerate(nodes):
        for k,p in enumerate(row):
            if i==0 and j==5 and k in SNIPPED:continue
            r=R.uniform(.005,.009)
            J.put(V((p.x,p.y,max(.010,p.z))),(j+2*k)%3,(r/.007,r/.006,r/.007),(.23*cos(j),.28*sin(k),.757*k+.49*j))
    J.finish()
    for j in range(8):
        t=R.random()*tau
        path=[xyz(.5+.46*cos(t+b)*cos(b*.41),.5+.45*sin(t+b))+.007*Z for b in (k*.19 for k in range(35))]
        B.line(path,.006,'Jade' if j%3 else 'Kelp',4)
    N=FLOATS_PER_NET[i]
    pts=[xyz(.5+.45*cos(t),.5+.42*sin(t*2+.6))+.021*Z for t in (k*tau/N for k in range(N))]
    B.line(pts,.008,'Sisal',6,True)
    if i==0:oakum(B,pts,.008,44,ROPE_SEEDS[2])
    for j,p in enumerate(pts):
        floatbob(B,p,pts[(j+1)%N]-pts[j-1],R.uniform(.017,.026),R.choice(['Cork','Bone','Float','Yellow','Cork']),j%11==0)
    B.finish()

def edge():
    def deck(x,y,z=0):
        return E[0]+x,y,F+z
    for i,(x,y,a,r,h) in enumerate([
        (.785,-3.31,.26,.296,.422),(.322,1.32,-.32,.275,.374),
        (.32,8.40,.055,.264,.427),(.868,18.13,.61,.237,.35),(.30,21.47,-.47,.232,.341)]):
        basket(i,deck(x,y,r*.82+.004 if i==2 else .001),a,r,h,fallen=i==2)
    for i,(x,y,a) in enumerate([(.272,-3.022,.06),(.886,7.014,-.475),(.294,12.61,.21),(.301,18.84,-.084)]):
        basket(i,deck(x,y,.002),a,.203+i*.008,.314+.019*i,tar=True)
    for i,(x,y,a) in enumerate([(.872,1.35,.104),(.889,8.455,-.079),(.854,12.77,-.102),(.318,16.483,.082),(.898,16.665,-.045),(.887,21.424,-.115)]):
        pot(i,deck(x,y),a)
    for i,(x,y,a) in enumerate([(.837,-.861,.129),(.713,6.58,-.655),(.458,11.019,.801),(.563,17.509,1.01),(.527,14.055,-.272)]):
        fender(i,deck(x,y),a)
    for i,(x,y,a,r,m) in enumerate([(.387,-1.411,.34,.328,'Manila'),(.353,-3.7,-.19,.311,'Graphite'),(.385,10.329,-.37,.303,'Lash'),(.853,15.928,.25,.3,'Hemp'),(.81,18.848,.05,.321,'Jade'),(.709,6.592,.39,.279,'Poly'),(.41,11.018,-.62,.281,'Lash')]):
        coil(i,deck(x,y,.147 if i>=5 else (.0012 if i==0 else 0)),a,r,m)
    for i,(x,y,a,rx,ry,h) in enumerate([(.806,-2.261,-.04,.311,.557,.385),(.469,9.192,.237,.391,.332,.30),(.602,13.509,-.09,.461,.253,.338)]):
        net(i,deck(x,y,-.0028 if i else 0),a,rx,ry,h)


def gust(f):
    return sum(s*exp(-((f-t)/w)**2) for (t,w,s) in ((base.GUSTS[0],9.0,1.),(base.GUSTS[1],7.6,.89),(18,5,.26),(69,7,.31)))

def breeze(B,shape,phase=0):
    """Blend three deformation fields per mesh. UV-like rest coordinates are
    also used by stitching and hems so fasteners stay fixed to moving cloth."""
    raw=B.v
    B.pattern=getattr(B,'flat',raw)
    B.v=[shape(p,0) for p in raw]
    ob=B.finish()
    ob.shape_key_add(name='GEAR_rest',from_mix=False)
    keys=ob.data.shape_keys;keys.name=B.name+' deformation'
    for mode,label in enumerate(('pressure','ripple A','ripple B'),1):
        sk=ob.shape_key_add(name='GEAR_'+label,from_mix=False)
        sk.slider_min=-1;sk.slider_max=1.5
        sk.data.foreach_set('co',[v for p in raw for v in shape(p,mode)])
        for f in range(-2,127,3):
            s=f+phase
            g=gust(f+.18*phase)
            theta=s*.302+.67*sin(.088*s)
            sk.value=[g+.08*sin(.156*s),(.42+.58*g)*cos(theta),(.46+.52*g)*sin(theta)][mode-1]
            sk.keyframe_insert(data_path='value',frame=f)
    keys.animation_data.action.name=B.name+' gust'
    return ob

def patch(B,x,y,w,d,m,thread):
    def patchwork(s,t):
        rim=exp(-min(s,t,1.-s,1.-t)*29.)
        return (x+w*s+.0032*sin(7*t)+.0012*sin(t*21),y+t*d-.014*s+.0016*cos(19*s),.0044+.0047*rim*(.77+.31*sin(21*t+17*s))+.00126*cos(14*t-12*s))
    B.grid(patchwork,15,14,m)
    for side in (0,1):
        B.line([patchwork(side,k/14) for k in range(15)],.00137,m,3)
        B.line([patchwork(k/15,side) for k in range(16)],.00122,m,3)
    for p,q in [((x+.006,y+.006),(x+w-.006,y-.008)),((x+.006,y+d-.006),(x+w-.006,y+d-.020)),
                ((x+.006,y+.006),(x+.006,y+d-.006)),((x+w-.006,y-.008),(x+w-.006,y+d-.02))]:
        a=V((*p,.0062));b=V((*q,.0062))
        n=max(3,round((b-a).length/.013))
        for j in range(n):
            B.rod(a.lerp(b,j/n)-Z*.001,a.lerp(b,(j+.66)/n),.0016,thread,4)

def tarp():
    # Pattern lies in the XY plane before folding. The leading corner is
    # caught over the near wheel. The back edge is free to blow inboard.
    B=Batch('oilskin cart cover',cart,yaw)
    W=1.377;D=.641
    B.grid(lambda u,v:(u*W,v*D,0),90,57,'Canvas')
    for d in [0,D]:
        B.line([(u*W/73,d,.0006) for u in range(74)],.006,'Wax',5)
    B.line([(W,v*D/57,.001) for v in range(58)],.007,'Wax',6)
    for u in [W-.042,W-.066]:
        B.grid(lambda s,t:(u+s*.009,t*D,.0029),1,57,'Putty' if u>W-.05 else 'Wax')
    for u,v in [(W-.026,.029),(W-.026,D-.029),(.677,.026),(.657,D-.026)]:
        B.ring((u,v,.004),.012,.0036,'Brass',n=14)
        if v==.029:
            # Torn brass eye, off the tension. Greasy inner canvas
            # and a section of failed over-sewing peel back together.
            B.line([(u+.013*cos(q),v+.015*sin(q),.005+.006*i/12) for i,q in enumerate(j*.34-2.12 for j in range(13))],.0024,'Galvanised',5)
            B.line([(u+.006,v,.002),(u+.017,v-.009,.002),(W,v-.006,.006),(W+.011,v-.015,.008)],[.002,.004,.003,.0005],'Pitch',4)
            for j in range(8):
                B.line([(u+.008,v-.007+j*.003,.002),(W+.006*j/8,v-.012+j*.003,.008),(W+.014+.009*sin(j),v-.022+j*.005,.006)],[.0018,.0012,.00029],'Lash',3)
        B.rod((u,v,.001),(u,v,.0046),.0086,'Grease',10)
    stencil(B)
    patch(B,.921,.337,.168,.135,'Olive','Lash')
    patch(B,1.131,.08,.089,.139,'Wax','Putty')
    # Short lines of darning twine crossing a slit
    B.line([(1.117+.008*cos(j*.6),.301+.011*j,.0032) for j in range(12)],.0022,'Pitch',4)
    for j in range(9):
        p=V((1.117+.008*cos(j*.7),.314+.011*j,.004))
        B.rod(p-X*.014,p+X*.014+Y*.004,.0017,'Putty',4)
    # Hand-sewn return, fraying along a section where the binding has torn.
    for j in range(41):
        v=(j+.21)*D/41
        B.rod((W-.016,v,.0029),(W-.015,v+.0092,.0033),.00112,'Lash',4)
    rng=Random(SEED+100)
    for j in range(63):
        v=rng.uniform(.137,.354);l=rng.uniform(.011,.058)
        B.line([(W-.004,v,0),(W+.005,v+.002,.004),(W+l*.55,v+.006,.004+rng.uniform(0,.009)),(W+l,v+rng.uniform(-.009,.019),.008)],
              [.0015,.0013,.00078,.00026],rng.choice(['Lash','Canvas','Wax']),4)
    for j in range(28):
        v=rng.uniform(.022,.58)
        bead_mesh(B,(W-rng.uniform(-.003,.009),v,.0059),rng.uniform(.0018,.004),n=5)
    # Damp beads collect at the low points in the folds.
    for _ in range(72):
        u=rng.uniform(.847,1.346)
        v=rng.choice([.19,.316,.512])+rng.uniform(-.068,.052)
        bead_mesh(B,(u,v,.001),rng.uniform(.0013,.0036),n=5)
    # Fallen-in hollows in the load. Each clear lens of rainwater is sewn
    # into the same shape-key system, with extra capillary motion at its edge.
    dips=[(.457,.182,.093,.077,.965),(.326,.462,.113,.071,.972)]
    for center,side,rx,ry,level in dips:
        rings=[]
        for r,h in [(.97,.024),(.935,.029),(.69,.030),(.23,.030),(.04,.030)]:
            loop=[]
            for j in range(22):
                a=tau*j/22
                rad=r*(1+.098*cos(3*a)+.062*sin(7*a+3*side))
                loop.append((center+rx*rad*cos(a),side+ry*rad*sin(a),h))
            rings.append(loop)
        B.loft(rings,'Water',True)
    # A folded strengthening tape: original ochre has darkened and the two
    # runs of linen thread stop at a torn seam near the top corner.
    B.grid(lambda s,t:(.481+.022*s+.087*t,.641*t,.0039),2,54,'Wax')
    for j in range(34):
        v=.01+.018*j
        if j in (12,13,26):continue
        p=V((.485+.087*v/.641,v,.0059))
        B.rod(p,p+Y*.011+X*.0013,.00164,'Putty',3)
    def drape(pt,mode):
        u,v,s=pt
        t=v/D
        bend=max(0,min(1,(u-.56)/.37))
        drop=max(0,(u-.678)/.7)
        angle=bend*pi/2
        if u<=.56:x,z=-.254+u,.953+.018*sin(pi*u/.56)-.065*max(0,1-u/.108)**3
        elif u<.93:
            x=.306+.225*sin(angle)
            z=.953-.225*(1-cos(angle))
        else:x,z=.531,.728-(u-.93)
        y=v-.628+.02*sin(u*6)+drop*.116*t
        # Main folds spread from the lip. Shorter creases break at the hem.
        theta=v*30+3.6*u+1.15*cos(v*8-u*5)
        ripple=(.024*sin(theta)+.011*sin(theta*2.1+.34)+.005*sin(v*67+11*u)+.004*cos(26*u-19*v))
        ripple*=.69+.3*sin(9*u+2*v)+.2*drop
        # Fine pinches at both seams soften towards the centre.
        ripple+=(.006*sin(67*v-22*u)+.003*cos(37*v+29*u))*exp(-3.7*min(v,D-v))
        # Thin diagonal wrinkles from the grommets. Pronounced pinch
        # against the load, finer compression between the hand-stitched edges.
        a=sin(57*u+34*v+1.5*sin(14*v-7*u))
        b=sin(63*v-27*u+.86*cos(19*u+8*v))
        ripple+=(.0069*(abs(a)**.52-.73)+.0059*(abs(b)**.48-.77)+.0022*cos(86*v+23*u))*(.86+.28*cos(u*7+6*v))
        for slope,zero,width in [(.34,.017,.013),(.17,.038,.012),(-.315,.62,.015),(-.537,.589,.019)]:
            dist=(v-zero-(u-.651)*slope+.013*sin(9*u+7*v))/width
            ripple+=.0086*exp(-dist*dist)-.0048*exp(-.31*(dist-1.1)**2)
        ripple+=.0062*sin(85*v-32*u+2.1*cos(17*v+4*u))*exp(-9*abs(u-1.337))
        x+=(ripple+.012)*sin(angle)
        z+=(ripple+.015)*cos(angle)
        x+=drop*(.009+.024*sin(v*11)+.012*sin(13*u+3*t))
        z+=drop*(.193*t+.027*cos(t*12-.75))
        # Wind arrives from seaward. Direct pressure and two travelling modes.
        k=drop**1.5
        # Hold the fabric against the outside of the wheel. Keep
        # slack in the vertical folds at the unsupported trailing end.
        free=max(0,min(1,(-.391-y)/.13))
        free=free**2*(3-2*free)
        if .765<u:
            floor=.543+.008*cos(9*v+u)-.019*free
            x+=min(1.,(u-.765)/.22)*(1.-free)*max(0,floor-x)*.91
        # Limit inward travel over the side rail as the hem rises.
        x+=max(0,min(1,(u-1.031)*8)) * max(0,.536+.01*cos(v*17+u)-x)
        if mode==1:
            x-=k*(.061*free+.005)
            y+=k*(.06-.078*t)
            z+=k*(.135-.064*t)
            z+=.037*max(0,sin(min(1,u/.63)*pi))*(.5+.4*sin(v*9))
        elif mode in (2,3):
            f=sin if mode==2 else cos
            x+=k*(.015+.018*free)*f(10*u-8*t)
            y+=k*.038*f(8*u-4*t)
            z+=(k*.031+.006*u)*f(13*u-3*t)
        if u<.58:
            for center,side,rx,ry,level in dips:
                q=((u-center)/rx)**2+((v-side)/ry)**2
                if q>2.23:continue
                g=max(0.,min(1.,(2.23-q)/1.27))
                g=g*g*(3-2*g)
                height=level-.014+.015*q
                if mode==1:height+=.008
                if mode>1:height+=.0022*(sin if mode==2 else cos)(17*center-8*side)
                if s>.017:
                    # The lower ring dives into the cloth, and the glint
                    # moves across a submillimetre ripple near the rim.
                    h=height+.014-.015*q+s-.030
                    if mode>1:h+=.00072*(sin if mode==2 else cos)(91*u+39*v)
                    return (x,y,h)
                z=z*(1.-g)+height*g
        if mode>1:
            # Slow rolling changes in the central hanging folds propagate
            # downwards and inland before the free edge lifts.
            x+=.0092*sin(angle)*min(1.,drop*2.)*f(14*u-11*v)
        return (x+s*sin(angle),y,z+s*cos(angle))
    sheet=breeze(B,drape)
    rain_runs(sheet,W,D)
    tie_cover(drape)
    drips(drape)

def spare_tarp(loc,a):
    B=Batch('repaired sailcloth',loc,a)
    B.grid(lambda s,t:(s,t,0),22,29,'Olive')
    patch(B,.33,.745,.24,.2,'Putty','Hemp')
    for y in [0,1]:B.line([(j/16,y,0) for j in range(17)],.009,'Wax',4)
    def lay(p,mode):
        u,v,d=p;q=max(0,(v-.598)/.402)
        x=.593*(u-.5)
        y=.23-.47*min(1,v/.60)-.036*sin(3*q)-d
        y+=.019*q*cos(21*u+v)+q*.021*sin(13*u+mode)*int(mode>0)
        z=.476-q*.31+.013*cos(u*21+v)+d
        return x,y,z
    breeze(B,lay,-15)

def ribbon(i,loc,ln=.265,w=.041,m='Red'):
    B=Batch('net marker %d'%i,loc)
    A=Batch('marker knot %d'%i,loc)
    A.rod((0,-.015,.005),(0,.015,.004),.008,m,8)
    A.ring((0,0,0),.016,.005,'Lash',Z,14)
    A.ring((0,0,.009),.016,.005,m,Z,14)
    A.finish()
    def corner(s,t):
        # Two ragged tails parted at a torn selvage.
        l=s-.104*(max(0,(s-.77)/.23)**2)*(1.-abs(2*t-1))
        return (l,(t-.5)*w*(1-.13*s+.035*sin(s*33)),.0013*sin(t*7+s*11))
    B.grid(corner,21,4,m)
    if i<4:
        rr=Random(451+i)
        for j in range(9):
            t=rr.choice([.01,.12,.88,.99])
            s,v,z=corner(.956,t)
            B.line([(s,v,0),(s+.046,v+.001,.002),(s+rr.uniform(.066,.17),v+rr.uniform(-.007,.007),-.002)],
                   [.00163,.00121,.00034],rr.choice(['Lash',m,m]),3)
        B.line([corner(j/20,.056) for j in range(21)],.0012,'Lash',3)
    B.grid(lambda s,t:(.79+s*.043,(t-.5)*w*.88,.001),2,3,'Putty')
    def wave(p,mode):
        s,v,d=p
        twist=4.7*s+.6*i-.34*sin(s*11)
        x=-ln*s*.665
        y=.076*s+.021*sin(8*s)*s+v*sin(twist)
        z=-ln*s*.39+s*.024*sin(s*8+i)+v*cos(twist)+d
        # lift over the shoulder of the gathered sack
        if i in (1,2):z+=.043*sin(pi*s)
        if i==0:z+=.026*sin(pi*s)
        if mode==1:x-=ln*s*.21;z+=ln*s*.548
        if mode>1:
            f=sin if mode==2 else cos
            y+=s*.046*f(5*s+i)
            z+=s*.044*f(6*s+i)
            y+=v*s*.384*f(9*s+i)
            z-=v*s*.39*f(9*s+i)
        return x,y,z
    breeze(B,wave,7.49*i)

def sack(i,loc,angle,r,h):
    B=Batch('gathered hessian sack %d'%i,loc,angle)
    def pt(t,b):
        rad=r*max(.114,1.04-1.11*(t-.37)**2-3.23*max(0,t-.654)+4.43*max(0,t-.851))
        rad*=1+.084*cos(7*b+3*t)+.053*cos(13*b-5*t)+.036*cos(12*t+b)
        if t>.86:rad+=.009*(t-.86)*7
        return V((rad*cos(b)-.29*r*t*t,.73*rad*sin(b)+.031*t,h*t*(1+.046*sin(3*b+t)+.02*cos(8*b))))
    B.loft([[pt(t/15,j*tau/29) for j in range(29)] for t in range(16)],['Putty','Olive','Wax'][i],True)
    for b in (0,pi):
        B.line([pt(j/15,b) for j in range(16)],.004,'Lash',4)
    for j in range(3):
        B.line([pt(.85+j*.017,k*tau/18) for k in range(18)],.006,'Hemp',5,True)
    if i<2:
        for b in [-1.012,-.39,-.26]:
            B.line([pt(j/36,b+.062*sin(j*.62))+V((.001,-.003,0)) for j in range(13,31)],.003,'Wax',4)
        # Short double burlap straps and reinforcement at the mouth.
        for j in range(3):
            B.line([pt(.96+j*.015,k*tau/28) for k in range(28)],.0021,'Lash',4,True)
        # The red selvedge is twisted in the mouth of the bag. Loose
        # fibres catch on the whipping where the mouth was cut open.
        rr=Random(601+i)
        for angle0,width in [(-1.71,.042),(-1.536,.012)]:
            def selvedge(x,y):
                t=.644+.356*y
                a=angle0+.091*cos(t*28)-.157*t
                s=max(.024,(pt(t,a)-pt(t,a+.043)).length/.043)
                q=pt(t,a+width*(x-.5)/s)
                return q+V((0,-.0029,.0014))
            B.grid(selvedge,4,22,'Oxide' if i==0 else 'Wax')
        for j in range(17):
            p=pt(1.,rr.random()*tau)
            q=V((rr.uniform(-.018,.018),rr.uniform(-.011,.012),rr.uniform(.006,.024)))
            B.line([p-.004*Z,p+.002*Z,p+.43*q+Z*.005,p+q],[.0019,.0017,.0011,.00024],rr.choice(['Lash','Rush','Manila']),3)
        for j in range(12):
            t=.627+.017*j
            B.line([pt(t,-1.13)-.002*Y,pt(t+.011,-1.06)-.0035*Y,pt(t+.014,-.947)-.0016*Y],[.0015,.002,.0013],'Manila',4)
    B.finish()

# Salvaged deck fittings
def shackle(i,p,angle):
    B=Batch('bow shackle %d'%i,p,angle)
    B.line([(-.034,-.038,.016),(-.034,.012,.016)]+[(.045*cos(t),.04+.046*sin(t),.016) for t in (pi-j*pi/9 for j in range(10))]+[(.035,.009,.016),(.034,-.038,.016)],.011,'Galvanised' if i%2 else 'Rust',8)
    for s in [-1,1]:
        B.rod((.026*s,-.038,.017),(.043*s,-.038,.017),.019,'Tar',10)
    B.rod((-.056,-.038,.017),(.046,-.038,.017),.009,'Galvanised',10)
    B.ring((-.061,-.038,.017),.012,.005,'Rust',Y,10,5)
    B.finish()

def block(i,p,angle):
    B=Batch('ash cheek block %d'%i,p,angle)
    m='Pitch' if i%3 else 'Deal'
    for s in [0,1]:
        # laminated ash cheeks
        z=.013+.059*s
        B.loft([[V((.053*f*cos(t),.083*f*sin(t),z+d)) for t in (tau*j/16 for j in range(16))] for d,f in [(-.014,.86),(-.01,.99),(.01,1.),(.015,.89)]],m,True)
        B.box((0,.013,z+.014*(2*s-1)),(.028,.193,.006),'Tar',.001)
        for y in [-.055,.071]:
            B.rod((0,y,z),(0,y,z+.02),.008,'Rust',7)
    B.turn((0,0,.044),[(.052,-.018),(.052,-.015),(.039,-.008),(.039,.008),(.052,.015),(.052,.019)],'Brass',14,cap=True)
    B.rod((0,0,.006),(0,0,.093),.011,'Grease',8)
    B.rod((0,0,.091),(0,0,.099),.015,'Galvanised',6)
    B.rod((0,.092,.008),(0,.092,.08),.012,'Tar')
    B.ring((0,.117,.044),.029,.009,'Galvanised',X,14,5)
    B.line([(-.076,-.122,.04)]+[(.051*cos(t),.051*sin(t),.044) for t in (pi-j*pi/8 for j in range(9))]+[(.049,-.089,.042)],.011,'Lash',6)
    if i<3:
        rng=Random(BLOCK_SEED+i)
        for side in [-1,1]:
            p=V((-.076,-.122,.04)) if side<0 else V((.049,-.089,.042))
            d=V((-.22 if side<0 else 0,-1,0)).normalized()
            for j in range(4):
                B.ring(p-d*(.009+.0035*j),.011,.0021,'Jade' if i==0 else 'Hemp',d,10,4)
            for j in range(11):
                r1=V((.008*cos(tau*j/11),0,.008*sin(tau*j/11)))
                end=p+r1*rng.uniform(1,2.5)+d*rng.uniform(.011,.039)
                B.line([p+r1*.87,p+r1+d*.005,end-.006*d,end],[.0029,.0025,.0011,.00035],rng.choice(['Lash','Sisal','Hemp']),3)
    B.finish()

def oilcan(p):
    # Drip feed can, kept upright in tarred basket with floats.
    A=Batch('tow in tar basket',(2.332,-3.022,F+.012))
    A.turn((0,0,0),[(.114,0),(.122,.043),(.138,.134),(.131,.179)],'Kelp',18,cap=True)
    for j in range(5):
        t=j*tau/5
        A.ring((.057*cos(t),.057*sin(t),.171),.081,.012,'Hemp' if j%2 else 'Jade',n=14)
    A.finish()
    B=Batch('lost red oil can',p,(.068,-.142,.44))
    B.turn((0,0,0),[(.076,0),(.091,.011),(.092,.151),(.089,.159),(.071,.174),(.044,.183),(.04,.19)],'Red',36,cap=True)
    for z in [.012,.15]:B.ring((0,0,z),.092,.004,'Tar',n=32)
    B.turn((0,0,0),[(.0928,.091),(.0928,.112)],'Bone',30)
    B.turn((0,0,0),[(.044,.176),(.044,.198),(.033,.205),(.025,.208),(.022,.218)],'Rust',24,cap=True)
    for j in range(19):
        a=tau*j/19;p=V((.044*cos(a),.044*sin(a),.182))
        B.rod(p,p+.015*Z,.0024,'Galvanised',4)
    B.rod((0,0,.212),(.021,0,.269),.017,'Brass',12,.01)
    B.line([(.019,0,.261),(.046,0,.31),(.079,0,.344),(.159,0,.381)], [.011,.009,.008,.005],'Tar',10)
    B.rod((.135,0,.369),(.163,0,.383),.007,'Brass',9,.005)
    B.line([(-.069,0,.028),(-.133,0,.044),(-.146,0,.067),(-.141,0,.141),(-.122,0,.16),(-.074,0,.156)],.011,'Red',8)
    B.finish()

def cork(i,p,axis,r):
    B=Batch('cork with stopper %02d'%i,p)
    o=V((0,0,0));u=V(axis).normalized()
    rr=Random(1719+i)
    across,up,u=basis(u)
    # Pitted stopper, crushed on one side in the old net roller.
    # The twine and paint follow the same face as the dent.
    r*=[1.05,.89,.96,1.08,1.01,.94,1.08,.91,1.05][i]
    length=[1.01,1.12,.93,1.04,.96,1.09,.88,1.15,.97][i]
    n=15
    def pt(t,h,d=1.,lip=0.):
        loss=max(0,cos(t*2+i*.322+.6))**9
        q=1.+.033*cos(t*3+i)+.019*sin(t*6+i+2*h)-(.22 if i in [0,1,3,5,6] else .082)*loss*max(0.,1.-(h-.24)**2)
        return (across*cos(t)+up*sin(t))*(q*r*d+lip)+u*(h*r*length)
    def ring(h,d=1.,lip=0.):
        return [pt(tau*k/n,h,d,lip) for k in range(n)]
    shade=['Cork','Ochre','Cork','Pitch','Salvage','Cork','Ochre','Salvage','Cork'][i]
    B.loft([ring(h,d) for d,h in [(.57,-1.35),(.9,-1.22),(1.,-.96),(1.,-.5),(1.,.21),(1.,1.04),(.84,1.21),(.49,1.27)]],shade,True)
    colour=['Oxide','Blue','Bone','Oxide','Blue','Bone','Oxide','Bone','Blue'][i]
    for j in range(n):
        a=tau*j/n; b=tau*(j+1)/n
        w=.41 if i%2 else .34
        for l in range(3):
            if rr.random()<.072:continue
            def edge(t,k):
                f=(l+k)/3.
                h=-.46+w*f+.053*cos(3*t+i)+.008*sin(6*t)+.011*rr.uniform(-1,1)
                return pt(t,h,1.,.0008)
            B.add([edge(a,0),edge(b,0),edge(b,1),edge(a,1)],[(0,1,2,3)],colour)
    for side in (-1,1):
        B.line(ring(side*.93,1.,.0006),.0038 if side<0 else .0029,'Tar' if i%3 else 'Graphite',4,True)
        B.rod(o+side*u*r*1.12*length,o+side*u*r*1.51*length,.014,'Hemp',7)
        B.ring(o+side*u*r*1.41*length,.013,.005,'Lash',u,10,4)
    if i in (0,1,4,5,6):
        for k in range(35):
            t=rr.uniform(0,tau);h=rr.uniform(-.87,.83)
            B.line([pt(t+rr.uniform(-.023,.023),h+s,1.,.0006) for s in [0,.057,.146]],[.0006,rr.uniform(.001,.0026),.0004],rr.choice(['Pitch','Rush','Old ink','Grease']),3)
    if i in [2,3]:B.v=[(x,y,max(-p[2]-.0016,z)) for x,y,z in B.v]
    B.finish()

def fit_out():
    oilcan((2.333,-2.997,.194))
    for i,(x,y,z,axis,r) in enumerate([
      (2.178,-3.046,.366,(.07,.98,.29),.059),(2.411,-3.081,.311,(-.29,.33,.95),.055),
      (2.426,-2.658,.064,(.69,.74,0),.062),(2.247,-2.731,.059,(-.97,.27,0),.057),
      (2.63,-1.635,.145,(.76,.63,.12),.051),(2.233,1.101,.369,(.88,-.43,.20),.059),
      (2.456,1.084,.378,(.798,.61,-.23),.057),(2.84,6.56,.235,(.82,-.42,.13),.054),
      (2.671,9.076,.22,(.17,.79,.43),.059)]):
        cork(i,(x,y,z+F),axis,r)
    for i,(x,y,z,a) in enumerate([(2.231,-.933,0,-.82),(2.447,-1.894,0,.33),(2.291,.96,0,-1.16),(2.642,7.958,0,1.12)]):
        shackle(i,(x,y,z+F),a)
    for i,(x,y,z,a) in enumerate([(2.407,-1.222,.098,-.44),(2.249,-1.81,0,1.406),(2.482,.891,0,-1.1),(2.953,.532,0,.718),(2.42,6.626,0,-.317),(2.282,11.518,0,-.91)]):
        block(i,(x,y,z+.0025+F),a)


def apron():
    """The ground tackle laid down in two heaps, leaving the centre free.
    The lead line is being rerigged. Spare sinkers sit near the mug."""
    R0=Random(SEED+861)
    B=Batch('loose headline and leads')
    pts=smooth([(2.334,1.109,.362),(2.383,1.043,.343),(2.421,1.008,.21),(2.473,.979,.057),(2.457,.89,.081),
                (2.382,.814,.009),(2.27,.769,.008),(2.291,.635,.007),(2.537,.656,.006),(2.548,.754,.008),(2.355,.791,.008),(2.271,.639,.022),
                (2.212,.52,.008),(2.269,.483,.009),(2.312,.533,.009),(2.398,.437,.007),(2.466,.278,.008)],5)
    for p in pts:p.z=max(.005,p.z)
    B.line(pts,.0068,'Graphite',5)
    for j in (43,48,57,61,66,72,76):
        p=pts[j].copy()
        axis=(pts[j+1]-pts[j-1]).normalized()
        p.z=max(.012,p.z)
        B.turn(p,[(.009,-.019),(.013,-.014),(.013,.013),(.009,.018)],'Galvanised' if j%3 else 'Bitt',8,axis,True)
        B.rod(p-.015*axis+Z*.012,p+.014*axis+Z*.012,.0018,'Tar',4)
    for q in [(2.136,.547,.016),(2.153,.612,.012),(2.109,.596,.015)]:
        B.turn(q,[(.006,-.016),(.014,-.011),(.013,.009),(.007,.017)],'Galvanised',8,(R0.random(),R0.random(),0),True)
    # Salvaged pot hook and the short pole broken away at the ferrule.
    p=V((2.102,.448,.019))
    u=V((.833,-.553,0));v=Z.cross(u)
    B.rod(p,p+u*.371,.018,'Deal',11,.015)
    B.rod(p+.32*u,p+.394*u,.017,'Rust',10)
    B.rod(p+.357*u,p+.388*u,.0176,'Brass',9)
    B.line([p+.382*u,p+.485*u]+[p+(.485+.047*sin(t))*u+.047*(1-cos(t))*v for t in [j*pi/10 for j in range(1,11)]]+[p+.43*u+.09*v],
         [.009]*10+[.007,.005,.0009],'Galvanised',7)
    for j in range(4):B.ring(p+(.014+j*.007)*u,.018,.00397,'Poly' if j!=2 else 'Lash',u,9,4)
    B.finish()
    # Dented enamel mug used to carry loose hooks and lead. It stands
    # against the creel, away from the floor splash and main droplet path.
    A=Batch('hook pot',(2.172,.854,.001),.32)
    A.turn((0,0,0),[(.032,-.002),(.052,-.002),(.056,.004),(.059,.091),(.058,.107),(.055,.106),(.054,.099),(.052,.012),(.048,.006)],'Ivory',19,cap=True)
    A.ring((0,0,.107),.057,.0037,'Blue',n=21)
    A.ring((0,0,.006),.054,.003,'Rust',n=21)
    A.line([(.044,-.025,.091),(.064,-.044,.093),(.081,-.048,.085),(.09,-.053,.066),(.086,-.051,.043),(.069,-.042,.028),(.042,-.019,.023)],.0067,'Blue',6)
    for j in range(3):
        p=V((.014*j-.025,-.005,.009))
        u=V((.37*sin(2.3*j),-.204*cos(j),1))
        A.rod(p,p+u*(.118+.008*j),.008,['Galvanised','Rust','Brass'][j],8)
        A.ring(p+u*(.122+.008*j),.01,.003,'Galvanised',Y,10,4)
    for j in range(16):
        t=R0.uniform(-3,.1);d=.058
        z=R0.choice([.009,.103,.091])
        A.line([((d-.001*k)*cos(t+.119*k),(d-.001*k)*sin(t+.119*k),z+.002*sin(k+j)) for k in [0,.4,.8]], [.0026,.0038,.0006],'Tar' if j%3 else 'Rust',3)
    A.finish()
    B=Batch('shed corks and gaff strop')
    # One end trapped under the bollard plate, a bight dipping and doubling
    # back before the sea. Scraped floats in a knot below the coaming.
    pts=smooth([(2.81,4.38,.012),(2.764,4.303,.014),(2.671,4.34,.009),(2.58,4.402,.012),(2.518,4.307,.007),(2.67,4.141,.009),
                (2.834,4.11,.031),(2.948,4.161,.029),(3.089,4.09,.035),(3.063,3.991,.026),(2.954,3.973,.03),(2.828,4.061,.031),
                (2.846,4.183,.058),(2.936,4.217,.035),(3.074,4.184,.018),(3.14,4.069,.013),(3.111,3.899,.012),
                (3.039,3.802,.008),(3.088,3.734,.009)],4)
    B.line(pts,.009,'Poly',5)
    for j in (24,28,32,38,42,48,52):
        d=(pts[j+1]-pts[j-1]).normalized()
        floatbob(B,pts[j],d,R0.uniform(.026,.037),R0.choice(['Ochre','Oxide','Cork','Bone','Yellow']),j%3==0)
        B.ring(pts[j]-.013*d,.026,.003,'Graphite',d,8,4)
    # A spill of bladder wrack caught under the line where it chafes the
    # paving. The flattened leaves twist and show their lighter underneath.
    for x,y,r in [(2.328,.734,.12),(2.972,4.02,.23),(2.682,4.293,.142),(2.546,-1.744,.124),(2.33,-.794,.213)]:
        for j in range(6):
            a=R0.random()*tau
            u=X*cos(a)+Y*sin(a);v=Z.cross(u)
            d=r*R0.uniform(.39,1)
            p=V((x,y,.0026))
            def leaf(t,b):
                b=(b-.5)*.023*(1.15-.814*cos(6*t+.2))
                return p+u*d*t+v*(b+.011*sin(8*t+j))+Z*(.003+.004*cos(10*t+j)+.005*sin(21*t+b*102)+.002*t)
            B.grid(leaf,8,2,'Dulse' if j%4==0 else 'Wrack')
            if j%3==0:
                B.rod(leaf(.53,.5),leaf(.64,.5)+Z*.005,.0068,'Wrack',7,.004)
    B.v=[(x,y,max(-.0015,z)) for x,y,z in B.v]
    B.finish()

def transform(p,angle,q):
    return V(p)+Matrix.Rotation(angle,3,'Z')@V(q)

def twine(p,delta,phase,r=.008,m='Sisal',length=1.,active=1.,fray=True):
    """A frapped end against gravity. The two free strands reach
    different deflections through the gust."""
    rng=Random(SEED+899+phase*313)
    p=V(p);d=V(delta);B=Batch('trembling whipping %02d'%phase,p)
    # Working space is distance in metres down the end plus radial offsets.
    L=max(.04,d.length*length)
    n=13
    pts=[(0,0,L*j/n) for j in range(n+1)]
    B.line(pts,r,m,6)
    if r>.006:
        for j in range(4):
            B.ring((0,0,L*.78+j*r*.52),r*.96,r*.31,'Lash' if j%3 else 'Pitch',Z,8,4)
    if fray:
        for j in range(8 if r>.006 else 4):
            a=j*tau/7+rng.random()*.4
            x=cos(a);y=sin(a)
            b=rng.uniform(1,3.3);l=rng.uniform(.96,1.18)
            B.line([(r*x*.68,r*y*.68,L*.95),(r*x,r*y,L),(r*x*b,r*y*b,L*(1+l)*.5),(r*x*b*1.37,r*y*b,l*L)],
                [r*.26,r*.232,r*.136,.00043],rng.choice([m,'Lash','Hemp']),3)
    # Closed knotted head at the lashing point.
    B.ring((0,0,.009),r*1.02,r*.52,'Hemp',Z,9,5)
    B.ring((0,0,.015),r*1.04,r*.51,m,Z,9,5)
    U,W,T=basis(d)
    def flop(q,mode):
        x,y,z=q;t=z/L
        a=phase+3.4*t
        v=U*x+W*y+t*d+V((.011*sin(4*t+phase),.018*cos(a),-.028))*sin(pi*t)
        k=t*t*active*min(.35,L)
        if mode==1:v+=k*V((-.212,.074,.094))
        if mode>1:
            f=cos if mode==2 else sin
            v+=k*V((.088*f(a*1.28),.073*f(a+.6),.062*f(a)))
        if phase<6:
            # The heavy tail lies on the deck, with the light strands
            # splayed out over it. Keep all states above the paving.
            v.z=max(v.z,.001-p.z)
        return v
    breeze(B,flop,phase*2.348)

def bitt_tail(B,i,m,mz):
    # Bight passed back under the first turn. Throat centred at MOORINGS.
    a=[(.14,0,mz-.042),(.13,-.081,mz-.078),(.05,-.132,mz-.112),(-.037,-.145,mz-.108),(-.127,-.119,mz-.09),(-.17,-.051,mz-.024),(-.177,-.004,mz+.004),(-.169,.066,mz-.029),(-.211,.098,mz-.146)]
    B.line(smooth(a,3),.019,m,9)
    B.line(smooth([(-.128,.051,mz+.059),(-.153,-.011,mz+.057),(-.169,-.043,mz+.022),(-.166,-.03,mz-.047),(-.147,.004,mz-.091),(-.108,.075,mz-.089)],3),.020,m,8)
    twine(transform(B.pos,B.angle,a[-1]),(-.143-.045*sin(i*3),.044*cos(i),-.101),i,.015,m,active=.13)

def loose_lines():
    # Anchor all tails to physical knots, bails and spindle pins.
    stems=[
      ((2.7857,-3.5009,.4298),(-.113,-.11,-.286)),
      ((2.636,-3.411,.431),(-.136,-.021,-.18)),
      ((2.3802,-3.2168,.3123),(-.054,-.087,-.216)),
      ((2.965,-2.19,.223),(-.208,-.13,-.102)),
      ((2.605,-2.32,.136),(-.053,-.116,-.081)),
      ((2.396,-1.21,.163),(-.148,-.071,-.124)),
      ((2.682,-1.52,.132),(-.146,-.055,-.091)),
      ((2.64,-.937,.056),(-.142,.038,-.022)),
      ((2.389,1.0955,.3604),(-.152,-.082,-.199)),
      ((2.588,1.2485,.399),(-.119,-.158,-.229)),
      ((2.95,.991,.337),(-.057,-.075,-.185)),
      ((2.327,1.326,.465),(-.139,-.146,-.12)),
      ((2.8253,6.5221,.27),(-.176,.061,-.145)),
      ((2.884,6.817,.34),(-.14,-.081,-.186)),
      ((2.63,7.24,.4436),(-.168,-.043,-.235)),
      ((2.9,8.119,.351),(-.125,-.065,-.211)),
      ((2.705,9.032,.196),(-.18,.13,-.127)),
      ((2.42,10.535,.063),(-.105,.092,-.038)),
      ((2.516,11.145,.214),(-.178,.045,-.137)),
      ((2.33,12.417,.327),(-.124,-.063,-.176)),
      ((2.7575,12.428,.3267),(-.066,-.083,-.13)),
      ((2.743,13.411,.227),(-.161,-.116,-.144)),
      ((2.465,15.031,.426),(-.163,-.082,-.228)),
      ((2.401,16.121,.326),(-.133,-.076,-.191)),
      ((2.435,18.002,.305),(-.148,-.106,-.192)),
      ((2.395,18.644,.357),(-.127,-.092,-.237)),
      ((2.387,21.302,.322),(-.124,-.062,-.188))]
    for j,(p,d) in enumerate(stems):
        twine(p,d,j+6,.007 if j%4 else .01,['Hemp','Poly','Jade','Lash'][j%4],fray=j<16,active=1.36 if j in (0,8) else 1.)
    for k,(p,d) in enumerate([((.396,.361,.499),(-.038,.122,-.295)),((.396,-.617,.497),(-.046,-.089,-.295)),((.073,-.684,.484),(-.148,-.06,-.207))]):
        twine(transform(cart,yaw,p),d,33+k,.008,['Lash','Jade','Hemp'][k])

def hubwork(B,p):
    # Bearing with two oil seals, a split pin, spoke nipples and a grease cup.
    rng=Random(HUB_SEED)
    for r,d,t,m in [(.055,.054,.0039,'Blue'),(.028,.076,.0038,'Galvanised'),(.319,.024,.0022,'Rubber'),(.331,.023,.0014,'Tar')]:
        B.ring(p+d*X,r,t,m,X,n=46 if r>.1 else 21,k=5)
    B.turn(p,[(.017,.084),(.018,.095),(.014,.101),(.011,.103)],'Galvanised',14,X,cap=True)
    start=p+X*.094
    B.line([start+Y*.006+Z*.028,start-Z*.023,start-Z*.03+Y*.006,start-Z*.04+Y*.003,start-Z*.04-Y*.003,start-Z*.035-Y*.007,start-Y*.002+Z*.018,start+Z*.029-Y*.018],.0022,'Brass',5)
    for j in range(6):
        a=tau*j/6-.07
        q=p+.057*X+.05*(Y*cos(a)+Z*sin(a))
        B.rod(q-.007*X,q+.006*X,.0064,'Rust' if j%2 else 'Galvanised',6)
    for j in range(16):
        a=tau*j/16+.18
        d=Y*cos(a)+Z*sin(a)
        B.ring(p+.28*d,.012,.0025,'Rust',d,9,4)
        q=p+.296*d+.018*X
        B.rod(q-.004*X,q+.004*X,.0048,'Brass' if j%3 else 'Grease',6)
    # Old hard-rubber tread, flats and perishing.
    for j in range(62):
        if j in [6,7,8,22,33,40,41]:continue
        a=tau*j/62+.029
        d=Y*cos(a)+Z*sin(a)
        if d.z<-.99:continue
        tangent=Y*sin(a)-Z*cos(a)
        q=p+d*.344
        B.line([q-X*.022-d*.005+tangent*.005,q+X*.004-tangent*.005,q+X*.019-d*.002],rng.uniform(.0014,.0026),'Tar',4)
    for j in range(38):
        b=tau*rng.random()
        t=rng.uniform(.018,.111)
        B.line([p+.0211*X+.306*(Y*cos(a)+Z*sin(a)) for a in (b,b+t*.45,b+t)],[.0004,.0021,.00058],rng.choice(['Rust','Tar','Blue']),4)

def running_gear(B,s):
    rng=Random(CHASSIS_SEED+s)
    B.box((s*.288,.016,.359),(.082,.096,.107),'Tar',.006)
    for y in [-.025,.057]:
        B.rod((s*.289,y,.293),(s*.289,y,.386),.0078,'Rust',7)
        B.rod((s*.289,y,.292),(s*.289,y,.31),.013,'Galvanised',6)
    B.turn((s*.323,.016,.343),[(.053,0),(.05,.014),(.034,.023),(.032,.047)],'Rust',14,X*s,True)
    # Angle iron guard, battered foot and diagonal strip.
    B.box((s*.288,-.575,.046),(.057,.073,.090),'Tar',.004)
    B.box((s*.288,-.575,.011),(.064,.081,.023),'Rust',.004)
    for z in [.024,.044,.081]:
        B.rod((s*.311,-.575,z),(s*.32,-.575,z),.0065,'Galvanised',7)
    for y in [-.652,-.547,.459,.552]:
        B.rod((s*.391,y,.486),(s*.401,y,.486),.009,'Tar',8)
        B.rod((s*.4,y,.486),(s*.406,y,.486),.0068,'Galvanised',6)
    for y in (-.678,.571):
        B.box((s*.388,y,.484),(.027,.025,.078),'Rust',.003)
    B.ring((s*.395,-.616,.491),.019,.0048,'Galvanised',X,n=14)
    B.ring((s*.391,.353,.485),.023,.005,'Rust',X,n=14)
    for j in range(13):
        h=rng.uniform(.09,.378);x=s*.3129
        y=rng.uniform(-.599,-.55);l=rng.uniform(.007,.036)
        B.line([(x,y,h),(x,y+.0018,h-l*.3),(x,y+.001,h-l)],[.0004,.0017,.0005],rng.choice(['Rust','Tar','Deal']),3)
    for j in range(17):
        y=rng.choice([-.671,.455])+rng.uniform(.006,.097)
        z=rng.choice([.454,.514])+rng.uniform(-.003,.003);x=s*.3965
        B.line([(x,y,z),(x,y+.011,z+.001),(x,y+.027,z-.001)],[.0007,.0018,.0004],rng.choice(['Rust','Tar','New']),3)
    for j in (0,1,2,3):
        B.ring((s*.288,-1.660-j*.021,.414),.029,.003,'Brass' if j==0 else 'Hemp',Y,n=12)

def tie_cover(fn):
    # Sewn-in eye on the leading edge takes the strain of a double lashing.
    # Each state samples the corresponding deformation of the eye.
    eye=(.677,.026,.004)
    q=V(fn(eye,0))
    B=Batch('sheet lashing',cart,yaw)
    a=V((.4,-.621,.496))
    for k in (-1,1):
        v=Y*.009*k
        path=[a+v,a+V((.006,.008*k,.044)),q+V((.005,-.034+k*.007,-.25)),
              q+V((.013,-.041+k*.006,-.109)),q+V((.018,-.041,-.062)),
              q+V((.014,-.041,-.02)),q+V((.007,-.025,.012)),q+V((.004,0,.006)),q+V((-.004,.003,-.019)),q+V((-.006,-.028,-.035)),q+V((.012,-.043,-.047))]
        B.line(smooth(path,3),.0068,'Jade' if k>0 else 'Hemp',7)
    for j in range(5):
        B.ring(q+V((.017,-.04,-.043-j*.004)),.0104,.0031,'Lash',n=10)
    B.line([q+V((.021,-.043,-.058)),q+V((.026,-.059,-.089)),q+V((.021,-.067,-.112)),q+V((.016,-.065,-.125))],.004,'Jade',5)
    B.ring(a,.013,.004,'Lash',Y,12)
    def stretch(p,mode):
        p=V(p)
        t=max(0,min(1,(p.z-.549)/(q.z-.66)))
        return p+(V(fn(eye,mode))-q)*t
    breeze(B,stretch)

def bead_mesh(B,p,r,m='Water',n=8):
    B.turn(p,[(r*.16,-r*.83),(r*.83,-r*.64),(r,0),(r*.77,r*.56),(r*.25,r*.81)],m,n,cap=True)

def drips(fn):
    # Render-farm safe. Sample wind at build time and bake free fall, one
    # keyed drop per source. No handler or dependency on previous frames.
    seeds=[(1.379,.039,[13,48,81,111]),(1.38,.176,[32,74,102])]
    for i,(p,v,release) in enumerate(seeds):
        B=Batch('hem melt %d'%i)
        bead_mesh(B,(0,0,0),.0047,n=10)
        ob=B.finish()
        def world(t):
            s=t
            g=gust(t)
            a=s*.302+.67*sin(.088*s)
            co=V(fn((p,v,.002),0))
            d=co.copy()
            for k,w in enumerate((g+.08*sin(.156*s),(.42+.58*g)*cos(a),(.46+.52*g)*sin(a))):
                d+=w*(V(fn((p,v,.002),k+1))-co)
            return transform(cart,yaw,d)-Z*.005
        for frame in range(0,123):
            b=next((f for f in release if f+9>frame),release[-1]+35)
            dt=max(0,(frame-b)/24.)
            p0=world(min(b,frame))
            ob.location=p0+V((-.042*dt,.015*dt,-4.905*dt*dt))
            growth=min(1,max(.001,(frame-b+19)/18))
            stretch=growth*(1.04+.64*growth+11*dt)
            if ob.location.z<F+.021:
                # One frame flattening out against the slab.
                ob.location.z=F+.0018
                growth,stretch=(1.6,.41) if p0.z-F>4.905*(dt-1/24.)**2+.021 else (.0001,.0001)
            ob.scale=(growth,growth,stretch)
            ob.keyframe_insert(data_path='location',frame=frame)
            ob.keyframe_insert(data_path='scale',frame=frame)
        ob.animation_data.action.name=ob.name+' fall'
        for fc in ob.animation_data.action.fcurves:
            for pt in fc.keyframe_points:pt.interpolation='LINEAR'


def rain_runs(sheet,W,D):
    """Four rivulets crossing the unsupported fabric. At build time sample
    the actual moving cloth triangles instead of assuming a straight fall.
    A waxy section holds the bead until the gust tips the wet fold."""
    keys=sheet.data.shape_keys.key_blocks
    def spot(u,v,s):
        # Corner points of the triangle in the main 90 x 57 layer.
        x=u*90/W;y=v*57/D
        a=int(x);b=int(y);x-=a;y-=b
        idx=a+b*91
        if x>=y:indices=[(idx,1-x),(idx+1,x-y),(idx+92,y)]
        else:indices=[(idx,1-y),(idx+91,y-x),(idx+92,x)]
        pressure=gust(s)
        phase=s*.302+.67*sin(.088*s)
        blend=[pressure+.08*sin(.156*s),(.42+.58*pressure)*cos(phase),(.46+.52*pressure)*sin(phase)]
        result=V((0,0,0))
        for index,w in indices:
            q=keys[0].data[index].co
            result+=q*w
            for j,amount in enumerate(blend,1):
                result+=w*amount*(keys[j].data[index].co-q)
        return result
    for j,(u,v,start,duration,diam) in enumerate([(.867,.061,-8,44,.0046),(.904,.253,23,54,.0053),(.846,.527,32,42,.0041),(.927,.284,87,39,.0046)]):
        B=Batch('rain on oilskin %d'%j)
        B.turn((0,0,0),[(diam*r,diam*h) for r,h in [(.22,-1.11),(.85,-.71),(1,.06),(.67,.74),(.29,1.81),(.05,3.4)]],'Water',8,Z,True)
        ob=B.finish()
        for f in range(0,123):
            t=max(0,min(1,(f-start)/duration))
            progress=.47*t+.53*t*t+.018*sin(7*pi*t)
            a=u+(1.308-u)*progress
            b=v+.007*sin(a*57)+.012*sin(13*a+j)
            p=spot(a,b,f)
            direction=spot(a-.005,b,f)-p
            ob.location=transform(cart,yaw,p+.0015*X)
            ob.rotation_euler=(Matrix.Rotation(yaw,3,'Z')@direction).to_track_quat('Z','Y').to_euler()
            k=min(1.,.001+min(t,1.-t)*9.)
            ob.scale=(.76*k,k,k*(.67+.3*sin(6*t)**2+.28*t))
            for path in ('location','scale','rotation_euler'):
                ob.keyframe_insert(data_path=path,frame=f)
        ob.animation_data.action.name=ob.name+' run'

def glass_float():
    """An old blown net float in a rope cradle in the eye of the fender."""
    # The diameter is smaller than the tyre bore, with one chock of line.
    B=Batch('bottle glass fishing float',(E[0]+.834,-.87,F+.129),(.53,-.17,.32))
    r=.117
    meridian=[(r*sin(pi*j/20),-r*cos(pi*j/20)) for j in range(1,20)]
    B.turn((0,0,0),meridian,'SeaGlass',32,cap=True)
    B.turn((0,0,0),[(.026,.11),(.027,.117),(.022,.122),(.013,.124),(.004,.123)],'SeaGlass',18,cap=True)
    B.ring((0,0,.119),.021,.003,'Brass',n=15,k=4)
    def pt(j,q,R0=.119):
        b=.244+(pi-.488)*j/7
        a=tau*q/8+.019*sin(2*j+q)
        return R0*V((cos(a)*sin(b),sin(a)*sin(b),-cos(b)))
    for s in [-1,1]:
        for k in range(8):
            path=[pt(j/3,k+s*j/6) for j in range(22)]
            B.line(path,.0039,'Lash' if k!=3 else 'Hemp',5)
    for j in range(8):
        for k in range(8):
            d=pt(j,k+.5*j,.121)
            zaxis=V((d.y,-d.x,0)).normalized()
            if j==7 and k%2:continue
            B.ring(d,.0062,.0031,'Hemp',zaxis,7,4)
    for s in [-1,1]:
        B.ring((0,0,.116*s),.028,.006,'Lash',n=18)
    B.line(smooth([(-.024,-.007,.118),(-.037,-.004,.142),(-.058,.002,.173),(-.039,.018,.214),(-.001,.012,.198),(-.016,.008,.154),(-.021,.019,.114)],3),.0076,'Sisal',6)
    for j in range(5):
        B.ring((-.029,.002,.139+j*.004),.014,.003,'Hemp',n=9,k=4)
    B.finish()
    # Roll of old rope fills the clearance at the bottom of the tyre.
    G=Batch('fender packing',(E[0]+.837,-.861,F+.015))
    G.ring((0,0,0),.102,.016,'Kelp',n=26)
    G.ring((0,0,.027),.109,.016,'Kelp',n=26)
    G.finish()

def oakum(B,path,r,count,seed):
    """Loose, often broken, yarns in the highlighted outer turns."""
    rr=Random(seed)
    pts=list(map(V,path))
    for k in range(count):
        i=rr.randrange(len(pts)-1)
        q=pts[i].lerp(pts[i+1],rr.random())
        u,v,w=basis(pts[i+1]-pts[i])
        angle=rr.random()*tau
        d=u*cos(angle)+v*sin(angle)
        if q.z<r*1.7 and d.z<.06:continue
        q+=r*d
        a=w*r*rr.uniform(.51,2.33)
        s=d*r*rr.uniform(.09,.73)
        B.line([q-d*.002,q+a*.41+s*.63,q+a*.86+s,q+a+s*.42+v*.003],
               [.00133,.00104,.00076,.00023],rr.choice(['Manila','Lash','Sisal','Wax']),3)

def bitterend(B,i,line):
    # Whitewash, battered warehouse number and washers at the two near heads.
    if i in [1,2]:
        n=V((0,-1,0))
        for s in [-1,1]:
            for q in [-1,1]:
                p=V((s*.17,q*.16,.045))
                B.ring(p,.025,.004,'Rust',n=14,k=4)
                B.ring(p+.022*Z,.0135,.002,'Tar',n=10,k=4)
        R0=Random(SEED+i*122)
        for j in range(18):
            a=R0.uniform(-2.85,-.18)
            length=R0.uniform(.01,.096)
            h=R0.uniform(.349,.385)
            B.line([V((.189*cos(a+t*length),.189*sin(a+t*length),h+.002*sin(t*3.))) for t in (0,.3,.58,1)],
                [.001,.0029,.0018,.00085],R0.choice(['Rust','Tar','Rust','Galvanised']),4)
        number(B,str(6+i),V((-.018,-.049,.398)),X,Y,.073,.0055,'Bone')
        oakum(B,line,.021,60 if i==1 else 16,ROPE_SEEDS[3]+i)
    if i==1:
        # Abraded white paint at the outer lip of the cap.
        for j in (1,2,4,7,8,9,10):
            a=-2.785+.211*j
            B.line([(.191*cos(a+.019*t),.191*sin(a+.019*t),.361+.00054*t) for t in range(9)], [.002,.0041,.003,.005,.0054,.006,.003,.0051,.0008],'Bone',4)

def tread(B,r):
    for j in range(51):
        a=tau*j/51
        d=V((cos(a),sin(a),0));t=V((-sin(a),cos(a),0))
        for q in [-1,1]:
            p=d*r+.078*Z
            B.line([p-.006*Z*q,p-.006*t+.017*Z*q,p-.008*t+.039*Z*q-.001*d,p+.052*Z*q-.006*d],
                   [.0021,.0036,.0034,.0018],'Rubber',4)
    B.ring((0,0,.15),.192,.0021,'Tar',n=42,k=4)
    B.ring((0,0,.148),.217,.0018,'Rubber',n=42,k=4)
    # A valve torn down to the brass base.
    B.rod((-.083,-.123,.128),(-.071,-.109,.167),.006,'Tar',7)
    B.rod((-.072,-.109,.166),(-.069,-.104,.174),.004,'Brass',6)

def creel_lashings():
    B=Batch('cork reins')
    for path in [
      [(2.33,1.33,.456),(2.23,1.282,.442),(2.154,1.217,.401),(2.157,1.137,.351),(2.193,1.113,.354)],
      [(2.29,1.075,.38),(2.323,1.051,.355),(2.367,1.031,.367),(2.389,1.025,.391),(2.417,1.064,.387)],
      [(2.524,1.135,.357),(2.567,1.173,.389),(2.583,1.26,.404),(2.547,1.284,.378)],
      [(2.639,-1.636,.145),(2.551,-1.692,.139),(2.526,-1.711,.079),(2.553,-1.763,.043),(2.614,-1.799,.033),(2.733,-1.904,.088)],
      [(2.217,-2.787,.055),(2.147,-2.708,.055),(2.114,-2.711,.021),(2.163,-2.643,.012),(2.259,-2.613,.013),(2.313,-2.645,.015),(2.372,-2.719,.047)],
      [(2.462,-2.611,.057),(2.512,-2.545,.064),(2.503,-2.501,.021),(2.566,-2.49,.011),(2.719,-2.471,.086)],
    ]:
        B.line(smooth(path,3),.0085,'Sisal',6)
    # Overhand join and tufts
    for j in range(4):
        B.ring((2.303+.005*j,1.065-.005*j,.375-.004*j),.009,.004,'Hemp',X,9,k=4)
    B.finish()


def corner_staples(B,w,d,h):
    """Remains of the stapled-in handle. Grit and a fragment of bladder
    wrack have lodged in the retaining wire on the top of the box."""
    rr=Random(23619)
    y=d*.5-.01
    # Warped worn strips of old vermilion and the thin bone undercoat,
    # the grain showing through where the paint has abraded.
    for j in range(43):
        p=V((rr.uniform(-.012,.242),y+rr.uniform(-.006,.006),h-.0026))
        B.line([p,p+.008*X+.0003*Y,p+X*rr.uniform(.01,.046)-Y*.0006],
               [.00024,rr.uniform(.00074,.00229),.0004],rr.choice(['Oxide','Pitch','New','Salt','Rust']),3)
    for j in range(7):
        q=V((w*.5-.008,.181+j*.005,h-.0021))
        B.line([q-X*.008,q+Y*.003,q+X*.008-.002*Z],[.001,.002,.0005],'Pitch',3)
    a=V((.149,y,h-.004))
    b=V((.215,y+.002,h-.004))
    for p in (a,b):
        B.rod(p-.011*Z,p+.011*Z,.0048,'Rust',8)
        B.ring(p+.002*Z,.0073,.0021,'Grease',Z,10,4)
        B.ring(p+.012*Z,.0057,.00245,'Galvanised',Z,11,4)
        B.rod(p+.008*Z,p+.015*Z,.0051,'Galvanised',7)
        B.rod(p+.015*Z-X*.004,p+.015*Z+X*.004,.00087,'Grease',4)
        for j in range(7):
            q=p+.004*Z+rr.uniform(-.018,.018)*X+Y*rr.uniform(-.004,.006)
            bead_mesh(B,q,rr.uniform(.0012,.0028),n=5)
    for j in range(2):
        P=V((0,-.005+j*.012,.0085))
        B.line(smooth([a-P*.7,a+P,a+P+.025*X+.004*Z,b+P-X*.014,b+P,b-P*.6],3),.00234,'Grease' if j else 'Galvanised',5)
    line=smooth([(.234,.197,.168),(.234,.208,.219),(.209,.215,.237),(.214,.228,.241),(.226,.241,.226),(.228,.249,.208),(.222,.249,.187)],3)
    B.line(line,.0048,'Manila',6)
    for j in range(14):
        p=line[-1]+X*rr.uniform(-.003,.003)+Y*rr.uniform(-.003,.003)
        B.line([p,p-.005*Z,p+X*rr.uniform(-.008,.008)+Y*rr.uniform(.001,.012)-Z*rr.uniform(.009,.037)],[.00093,.00088,.00015],rr.choice(['Hemp','Lash','Manila']),3)
    # Wedged into the gap on the rim, independent of the rising paper.
    for j in range(4):
        x=.115+j*.019
        def frond(t,b):
            v=b-.5
            k=.014+.006*cos(24*t+j)
            return (x+k*v+.017*sin(t*5+.4*j),.16+.052*t+.005*sin(j*2+t*7),.209+.041*sin(t*pi+.15*j)+.012*sin(t*8+j)+.007*v*cos(t*16+j))
        B.grid(frond,15,3,'Wrack' if j%3 else 'Dulse')
        B.line([frond(t/14,.51) for t in range(15)],.00126,'Wrack',3)
        p=V(frond(.44,.37))
        B.turn(p,[(.001,-.008),(.0039,-.005),(.0044,.002),(.003,.006),(.001,.009)],'Wrack',7,Y,True)
        bead_mesh(B,V(frond(.317,.44))+.0017*Z,.00246,n=5)

def splash_corner(B,w,d,h):
    # The end of the top fish box also crosses the lower left of S2.
    rng=Random(SEED+22)
    for s in (-1,1):
        c=V((w*.5-.009,s*.193,h-.0015))
        B.rod(c-Z*.003,c+Z*.0017,.0041,'Tar',8)
        B.rod(c+Z*.0014,c+Z*.002,.0028,'Galvanised',6)
        B.rod(c-X*.002+Z*.0022,c+X*.002+Z*.0022,.00063,'Grease',4)
        for j in range(13):
            a=rng.uniform(-.003,.003)
            p=V((w*.5-.009+a,s*rng.uniform(.074,.218),h-.002))
            B.line([p,p+Y*.004+Z*.0008,p+Y*.011+X*.0002],[.00063,.00121,.00029],rng.choice(['Salt','New','Pitch','Grease']),3)
        # Salt and melt water on nail shanks and the exposed end grain.
        for j in range(21):
            y=s*rng.uniform(.076,.223)
            p=V((w*.5-rng.uniform(.003,.014),y,h-.002))
            bead_mesh(B,p,rng.uniform(.0013,.0039),n=6)
        for j in range(12):
            y=s*rng.uniform(.081,.213)
            p=V((w*.5,y,rng.uniform(.173,.213)))
            bead_mesh(B,p,rng.uniform(.0014,.0035),n=5)
        for j in range(5):
            x=rng.uniform(.159,.299)
            p=V((x,s*(d*.5-.009),h-.002))
            bead_mesh(B,p,rng.uniform(.0018,.0037),n=5)
        # Torn stamp and thin slivers left on the end.
        for j in range(3):
            p=V((w*.5-.005,s*.226,h-.002))
            B.line([p,p+Y*(-s*.021)+Z*.002+X*.001,p-s*Y*.035+Z*rng.uniform(.004,.012)+X*rng.uniform(-.004,.005)],
                   [.0013,.001,.00016],rng.choice(['Deal','New']),4)

def shuttle(B,p,u,v,m):
    # Wooden netting needle. Open throat at the tail, tapered head,
    # a forked tongue under the wound twine.
    p=V(p);u=V(u).normalized();v=V(v).normalized()
    normal=u.cross(v).normalized()
    def pt(x,y,z=0):
        return p+x*u+y*v+z*normal
    for sign in (-1,1):
        loops=[]
        for t,x in [(0,.021),(.066,.017),(.156,.021),(.184,.019),(.210,.011),(.225,.002)]:
            loops.append([pt(sign*x+i,t,z) for i,z in [(-.0021,-.003),(.0021,-.003),(.0031,.001),(.0019,.003),(-.0031,.002)]])
        B.loft(loops,'New',True,False)
    B.rod(pt(-.018,.034),pt(.018,.034),.005,'Deal',7)
    B.rod(pt(-.018,.116),pt(.018,.116),.005,'Deal',7)
    B.rod(pt(0,.115),pt(0,.191),.0045,'Bone',7,.001)
    for k in range(12):
        t=(k-5.5)*.00116
        B.line([pt(t,.027,.005),pt(t,.086,.009),pt(t,.163,.004),pt(t,.174),pt(t,.167,-.005),pt(t,.089,-.006),pt(t,.027,-.006)],.00175,m,4,True)
    for k in range(16):
        t=.064+k*.0033
        B.line([pt(.02*cos(a),t+.002*cos(a),.012*sin(a)) for a in (tau*j/9 for j in range(9))],.0022,m if k not in [3,14] else 'Lash',4,True)

def mending_kit():
    B=Batch('needle and gauge',(E[0]+.322,1.32,F),-.32)
    # Near edge of the creel in S2. Tools slip into the leather loop.
    u=V((.665,-.746,0));v=V((.22,.195,.957));out=V((-.746,-.665,0))
    p=V((-.216,-.156,.229))
    shuttle(B,p,u,v,'Jade')
    B.box((-.209,-.126,.335),(.032,.008,.163),'Deal',.0025,(-.15,-.15,-.678))
    for j in range(7):
        q=V((-.213,-.13,.362+.006*j))+V((-.001*j,.001*j,0))
        B.rod(q,q+u*(.015 if j%5==0 else .008),.00093,'Grease',4)
    points=[(-.208,-.089,.319),(-.252,-.128,.328),(-.223,-.178,.315),(-.172,-.196,.317),(-.116,-.19,.332),(-.064,-.162,.329)]
    path=smooth(points,3)
    B.grid(lambda x,y:path[round(x*(len(path)-1))]+Z*((y-.5)*.033),len(path)-1,3,'Wax')
    for q in [-1,1]:
        B.line([p+Z*q*.016 for p in path],.0025,'Oil',4)
    p=path[8]+out*.004
    B.rod(p-out*.008,p+out*.002,.008,'Brass',10)
    B.line([(-.23,-.123,.332),(-.253,-.153,.339),(-.225,-.185,.336),(-.168,-.195,.336),(-.106,-.181,.352)],.0045,'Hemp',5)
    B.finish()

def stencil(B):
    """Broken transfer ink follows the oilskin's rest pattern in the bend."""
    rr=Random(TRANSFER_SEED)
    def stroke(p,q,w):
        d=q-p
        n=max(2,round(d.length/.0037))
        t=d.cross(Z).normalized()
        for k in range(n):
            if rr.random()<.18:continue
            A=p+d*k/n
            D=p+d*(k+rr.uniform(.72,1.12))/n
            f=rr.uniform(.55,1.2)
            B.add([A+t*w*f,A-t*w*.91,D-t*w,D+t*w*rr.uniform(.41,1.12)],[(0,1,2,3)],'Old ink')
    for j,c in enumerate('K47'):
        for group in glyphs[c]:
            pts=[V((.908-.083*y,.091+.069*j+.052*x,.0022)) for x,y in group]
            for p,q in zip(pts,pts[1:]):
                stroke(p,q,.0056)
    for v in (.077,.303):
        stroke(V((.919,v,.002)),V((.817,v,.002)),.0025)


def porter():
    """What the porter leaves in the gap by the shafts. A dented flask
    beside the original tally book, the end of a purse net and a bundle of
    ganging. The short, wet end hangs loose against the crossbeam."""
    rr=Random(932)
    B=Batch('plum enamel flask',transform(cart,yaw,(.232,-.618,.493)),yaw-.34)
    for prof,m in [
        ([(.036,-.001),(.045,.001),(.047,.017),(.047,.206),(.046,.214),(.033,.228),(.032,.258)],'Plum'),
        ([(.044,.001),(.047,.004),(.0476,.019),(.045,.023)],'Galvanised'),
        ([(.044,.206),(.047,.209),(.048,.213),(.031,.232)],'Brass'),
        ([(.039,.226),(.041,.231),(.041,.276),(.038,.281),(.029,.282)],'Galvanised')]:
        B.turn((0,0,0),prof,m,20,cap=True)
    for z,l,m in [(.035,.007,'Bone'),(.047,.003,'Rush'),(.164,.024,'Ivory'),(.193,.004,'Bone'),(.242,.009,'Grease')]:
        r=.0474 if z<.21 else .0416
        B.turn((0,0,0),[(r,z),(r,z+l)],m,18)
    # Fold-away hand loop, cap knurl and missing enamel.
    B.line([(.043,0,.059),(.065,0,.063),(.073,0,.083),(.074,0,.142),(.067,0,.15),(.043,0,.156)],.0058,'Brass',7)
    B.line([(.075,0,.073),(.075,0,.146)],.0084,'Grease',10)
    for j in range(21):
        a=j*tau/21
        p=V((.041*cos(a),.041*sin(a),.255))
        B.rod(p,p+.014*Z,.00133,'Tar',3)
    for j in range(32):
        a=rr.uniform(-2.04,-.04);z=rr.choice([.021,.162,.192,.204])+rr.uniform(-.006,.005)
        B.line([(.0476*cos(a+.056*k),.0476*sin(a+.056*k),z+.00064*sin(k*j)) for k in range(3)], [.0006,.0021,.0007],rr.choice(['Rust','Grease','Galvanised']),3)
    B.finish()
    # Wet twine coil, half over the deck. Two corks caught in the meshes.
    B=Batch('hangover on barrow',cart,yaw)
    for k in range(5):
        def loop(a):
            return (.304+.061*cos(a)+k*.002,-.718-.011*sin(2*a)-.009*k,.348+.115*sin(a)+.005*k)
        B.line([loop(j*tau/16) for j in range(16)],.0051,'Manila' if k!=2 else 'Hemp',5,True)
    for j in range(3):
        B.ring((.371,-.736,.352+j*.006),.021,.0043,'Poly',Z,10,4)
    # One panel blown against the foot. The net is written as flexible
    # diagonal strands and forehead cord in the same deformation field.
    B.finish()
    B=Batch('last fold of seine',cart,yaw)
    def cloth(u,v):
        x=.056+u*.179-.026*v+.012*sin(9*u+v*3)
        y=-.675-.064*min(1.,v*4.4)-.014*sin(6*u+3*v)-.028*v
        z=.519-.344*max(0.,v-.148)+.014*sin(5*u-4*v)-.061*(1.-u)*v
        if v==0:z=.496
        return V((x,y,z))
    nodes=[[cloth((j+.41*(k%2))/9,k/14) for j in range(10)] for k in range(15)]
    for s in [1,-1]:
        for i in range(-9,12):
            line=[]
            for j,row in enumerate(nodes):
                col=i+((j//2) if s>0 else -((j+1)//2))
                if 0<=col<len(row):line.append(row[col])
            if len(line)>1:B.line(line,.00265,rr.choice(['Jade','Poly','Jade','Kelp','Lash']),3)
    B.line(nodes[-1],.0053,'Lash',5)
    for j in [0,9]:
        B.line([row[j] for row in nodes],.004,'Manila',4)
    for j in [1,4,8]:
        floatbob(B,nodes[-1][j],nodes[-1][j+1]-nodes[-1][j-1],.018 if j==1 else .022,['Ochre','Rush','Oxide'][j%3],j==8)
    def wave(p,mode):
        x,y,z=p
        w=min(1,max(0,(.453-z)/.257))**1.35
        if mode==1:
            x-=.047*w;y+=.026*w;z+=.018*w
        if mode>1:
            f=sin if mode==2 else cos
            x+=.023*w*f(12*z+5*x)
            y+=.021*w*f(17*z-9*x)
            z+=.008*w*f(12*z+13*x)
        return (x,y,z)
    breeze(B,wave,12.25)

def parcel(B,d):
    # Folded duplicate slip, glued red rule under the twine hole.
    # Attached here, before the slats warp, so nail and paper stay together.
    n=-Y
    p=V((.083,-d*.5,.171))
    def slip(x,z,t=0):
        return p+V((x+.127*z,-.0136-.024*(z/.145)**2+.0008*sin(x*44+z*6)-t,z-.123*x))
    B.grid(lambda s,t:slip((s-.5)*.112,-.134*t+.01+.003*sin(31*s)*t),10,8,'Ivory')
    for z in [-.021,-.077,-.106,-.112]:
        B.line([slip((j/6-.5)*.097,z,.0012) for j in range(7)],.00151,'Oxide' if z>-.08 else 'Old ink',3)
    for j in range(5):
        B.line([slip(-.048+j*.019,-.078,.0013),slip(-.048+j*.019,-.106,.0013)],.00093,'Pitch',3)
    B.ring(slip(0,-.004,.0011),.009,.002,'Brass',Y,11,4)
    B.rod(p+.005*Y,p-.018*Y,.0056,'Grease',7)
    u=X-.123*Z;v=Z+.127*X+.125*Y
    number(B,'12',slip(-.032,-.066,.0024),u,v,.039,.00296,'Tar')
    for j in range(5):
        q=slip(-.039+.017*j,-.094,.0014)
        B.rod(q,q+X*.009-Z*.0014,.00216,'Old ink',4)
    p=V((.188,-d*.5-.009,.1))
    for j in range(5):
        a=p+X*(j*.012)
        if j==4:a=p-.006*X
        end=a+(.041*Z+.004*X) if j!=4 else a+X*.072+Z*.022
        B.line([a,a.lerp(end,.4)+X*.001,end],[.0017,.0027,.0012],'Chalk',4)

def tally_pad():
    # Carbon pad abandoned in the hand-width of exposed bed behind the boxes.
    p=transform(cart,yaw,(.083,-.62,.493))
    B=Batch('carbon tally pad',p,yaw+.076)
    B.box((0,0,.002),(.162,.094,.005),'Blue',.0018)
    for i in range(6):
        B.box((.001+.0004*sin(i),0,.005+.0023*i),(.15,.087,.0025),'Ticket' if i%2 else 'Putty',.0005,.014*sin(i))
    for j in range(7):
        B.ring((-.072,-.033+.011*j,.013),.008,.0013,'Galvanised',Y,10,4)
    for j in range(6):
        B.rod((-.058,-.032+.012*j,.018),(.065,-.032+.012*j,.018),.00065,'Blue',3)
    for x in (-.037,.006,.035):
        B.rod((x,-.035,.018),(x,.039,.018),.00059,'Red',3)
    number(B,'47',V((-.03,.005,.019)),X,Y,.013,.00094,'Tar')
    number(B,'19',V((.013,.006,.019)),X,Y,.012,.00082,'Grease')
    number(B,'12',V((.015,-.009,.019)),X,Y,.012,.00065,'Grease')
    B.box((-.057,.0,.019),(.009,.088,.005),'Wax',.0009)
    # Carpenter's pencil. Worn lead and a split of varnish at the cut.
    a=V((-.026,-.024,.024));d=V((.985,.186,0)).normalized()
    B.rod(a,a+d*.093,.0052,'Red',6)
    B.rod(a+d*.093,a+d*.111,.0052,'New',6,.0016)
    B.rod(a+d*.11,a+d*.116,.00165,'Tar',6,.0009)
    B.rod(a,a+d*.009,.0056,'Brass',7)
    B.finish()
    # A fid for splicing tucked against the other corner.
    G=Batch('splicing fid',cart,yaw)
    o=V((-.31,-.644,.506))
    G.turn(o,[(.008,0),(.014,.014),(.014,.072),(.009,.093),(.009,.104),(.012,.117)],'Pitch',11,X,True)
    G.rod(o+X*.117,o+X*.248,.0089,'Galvanised',10,.0012)
    G.rod(o+X*.11,o+X*.119,.012,'Brass',9)
    for j in range(5):
        G.ring(o+X*(.012+.004*j),.014,.0026,'Lash',X,9,4)
    G.finish()



def saltspray(B,pt,pot,seed):
    """Seawater retained under the lip, stray reed ends and broken ties."""
    rr=Random(seed)
    for j in range(20):
        a=rr.uniform(-2.91,-.44)
        p=pt(.988,a,.012)
        bead_mesh(B,p,rr.uniform(.0016,.0044),n=5)
    for j in range(14):
        a=rr.uniform(-2.94,-.38)
        h=rr.uniform(.22,.947)
        p=pt(h,a,.006)
        v=V((-sin(a),cos(a),0))*rr.uniform(-.047,.047)
        w=V((cos(a),sin(a),0))
        B.line([p,p+v*.47+w*.008,p+v+w*.013+.011*Z,p+v*1.25+w*.021+Z*rr.uniform(-.009,.026)],
               [.0028,.0021,.0017,.00028],'Oil' if pot else rr.choice(['Rush','Willow','Oil']),4)


# Assembly --------------------------------------------------------------
def build():
    global col,mats,R
    R=Random(SEED)
    mats={}
    col=bpy.data.collections.new('GEAR')
    bpy.context.scene.collection.children.link(col)
    barrow()
    tally_pad()
    porter()
    edge()
    fit_out()
    apron()
    glass_float()
    creel_lashings()
    mending_kit()
    tarp()
    spare_tarp((2.59,7.467,F),.33)
    sack(0,(2.84,-3.314,F+.01),.17,.179,.556)
    sack(1,(2.343,1.305,F+.01),-.55,.158,.512)
    sack(2,(2.439,17.986,F),.46,.199,.376)
    loose_lines()
    for i,(p,l,c) in enumerate([((2.908,-2.26,.347),.305,'Red'),((2.794,-3.307,.502),.255,'Yellow'),
        ((2.323,1.33,.492),.213,'Float'),((2.967,.99,.346),.195,'Putty'),
        ((2.8467,8.1273,.333),.238,'Yellow'),((2.7545,12.5818,.3195),.239,'Red')]):
        ribbon(i,p,l,.041,c)
    for i in range(NPOST):bollard(i)
    for i,(x,y,ang) in enumerate([(.024,.27,.03),(.035,.272,-.098),(-.017,-.312,-.03),(-.038,-.31,.113)]):
        p=V(cart)+Matrix.Rotation(yaw,3,'Z')@V((x,y,.492+.223*(i%2)))
        crate(i,p,yaw+ang)
    for i,(x,y,a) in enumerate([(2.55,7.5,.14),(2.759,11.91,-.28),(2.5,15.31,.077),(2.682,20.572,-.132)]):
        for j in range(2):crate(4+i*2+j,(x+.04*j,y-.033*j,F+.223*j),a+.19*j)
