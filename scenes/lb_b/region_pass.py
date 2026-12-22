"""The last bowl | PASS. Service remnants on the single timber sill supplied by HATCH.
All dimensions in metres unless noted. World XY for blocking, local coordinates
for details on parented objects. The centre of the footprint is locked.
"""
import sys, random
from math import cos, sin, exp, pi, tau, hypot, atan, sqrt
import bpy
from mathutils import Vector
import shared as s
import base as b
import craft

# Counts include the named primary pieces. Small scatter alongside them
# has separate counts so a density change need not displace another prop.
SEED=61845
N_BUBBLE=34
N_BEAD=115
N_TRAIL=15
N_SAUCE=12
N_NICK=37
N_WEAR=21
N_SALT=17
N_DOUGH=25
N_ONION=14
N_SCORCH=5
N_ABRADE=83
N_SPECK=468
N_PRINT=9
N_SCAR=4
N_SPLASH=52
N_SCRATCH=57
N_DRIED=29
N_FRAY=3
N_LINT=111
N_PEPPER=21
N_COIN=4
N_CHIT=3
N_CORK=2
N_CRUET=2
N_FRINGE_THREAD=17
N_SESAME=16
N_FOAM_PER_PATCH=11
N_INNER_PEARLS=12
N_TRAY_SPOTS=14
N_WAX=13
N_ASH=24
N_RIM_SPECK=23
N_CUT=13
N_MATCH=9
N_DARN=15
N_WET_FIBRE=9

Z=b.SILL_TOP
X,Y=b.BOWL_POS[:2]
PX,PY=b.SMALL_POS[:2]
P='PASS_'
O=(0,0,0)


WET_LOCI=[(-.326,-.287),(-.028,-.322),(.358,-.346),(.454,-.066),(.148,.074),(.315,-.127),(-.013,-.11),
          (-.135,.008),(.847,-.17),(.927,-.33),(-.674,.059),(-.899,-.091),(.011,-.407)]

# Independent random streams for repeatable set dressing.
OFFSETS={
    'bubbles': 4, 'saucer': 81, 'folded_cloth': 15, 'paper_chits': 7,
    'coins': 40, 'lifted': 16, 'beads': 101, 'sauce_dots': 58,
    'wear': 55, 'onions': 91, 'dough': 23, 'salt': 14,
    'pot_wall': 441, 'tray': 93, 'slicks': 90, 'abrasion': 620,
    'dust': 79, 'capillary': 954, 'sharpen': 458, 'stub': 158,
    'foam': 146, 'chilli': 112, 'match_ash': 177, 'coin_scuffs': 852,
}


# Assembly

def build():
    """Build exactly one independent package. No changes to the active camera or lighting."""
    global C,WORLD,CURVES
    CURVES={}
    C=bpy.data.collections.new('PASS')
    bpy.context.scene.collection.children.link(C)
    WORLD=root('sill contents')
    wet_materials()
    mark()
    capillary()
    lifted()
    pulled_water()

    blanch()
    tray()
    cruets()
    sticks()
    spice_jar()
    saucer()
    corks()
    folded_cloth()
    matches()
    match_ash()
    paper_chits()
    tally_pad()
    closing_service()
    pencil()
    stub()
    rubber()
    coins()
    coin_scuffs()

    beads()
    sauce_dots()
    wear()
    onions()
    dough()
    salt()
    slicks()
    leftovers()
    dust()
    abrasion()
    # Keep this last. Comment out for inspecting individual static islands.
    coalesce()



# Shared construction tools and static batches

def rng(name):
    return random.Random(SEED+OFFSETS[name])

def mat(n,c,r=.43,m=0,g=0,d=.00009,**kw):
    return s._mat(P+n,c,r,m,g,d,**kw)

def root(n,pos=O,yaw=0):
    return s._obj(P+n,None,pos,(0,0,yaw),None,C)

def mesh(n,v,f,m,pos=O,rot=O,parent=None,smooth=True):
    return s._mesh(P+n,v,f,m,pos,rot,parent,C,smooth)

def lathe(n,profile,mats,pos=O,rot=O,parent=None,N=40,warp=None):
    return s._turn(P+n,profile,mats,pos,rot,parent,C,N,warp)

def box(n,m,pos,size,r=.00045,parent=None,yaw=0):
    o=s._box(P+n,parent or WORLD,m,pos,size,r,(0,0,yaw))
    if r: o.modifiers[0].segments=2
    return o

def wire(n,m,pts,r,parent=None,loop=False,res=0):
    # One editable curve per material, family, and parent. Keep each run as
    # a separate spline, preserving the arbitrary thread and scratch widths.
    parent=parent or WORLD
    key=n,m,parent,res
    if key not in CURVES:
        ob=s._wire(P+n,parent,m,pts,r,loop)
        ob.data.bevel_resolution=res
        CURVES[key]=ob
    else:
        ob=CURVES[key]
        spline=ob.data.splines.new('POLY')
        spline.points.add(len(pts)-1)
        for v,p in zip(spline.points,pts):
            v.co=(*p,1)
            v.radius=r/ob.data.bevel_depth
        spline.use_cyclic_u=loop
    return ob

def arc_points(radius,z,n=32,start=0,length=tau,cx=0,cy=0):
    return [(cx+radius*cos(start+length*i/n),cy+radius*sin(start+length*i/n),z) for i in range(n+1)]

def oval_rounded(w,h,r,z,N=8):
    for j,(x,y) in enumerate([(w-r,h-r),(-w+r,h-r),(-w+r,-h+r),(w-r,-h+r)]):
        for k in range(N):
            a=(j+k/(N-1))*pi/2
            yield (x+r*cos(a),y+r*sin(a),z)

def alpha(m,weight,tint=(1,1,1)):
    nt=m.node_tree
    mix=nt.nodes.new('ShaderNodeMixShader')
    clear=nt.nodes.new('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value=(*tint,1)
    mix.inputs[0].default_value=weight
    nt.links.new(clear.outputs[0],mix.inputs[1])
    nt.links.new(craft.principled(m).outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    return m

def keyed(o,prop,items):
    for f,val in items:
        setattr(o,prop,val)
        o.keyframe_insert(data_path=prop,frame=f)

def coalesce():
    # Only batch smooth static mesh islands with the same materials, leaving
    # all editable assemblies and deformation keys alone. Keep stain weights.
    names=('ash','sipes','spread','splashed','starch splash','water fleck','rim pearl','scorched fibres',
           'crown','wet veins','wiped','drag','dragged glaze','knife nick','split edge',
           'thumb','finger ridges','char crescent','rubbed through','seed','onion','crumbed spice',
           'ragged dough','grain dust','abrasion','spill','minute spray','chilli flake')
    parents={o.parent for o in C.objects}
    groups={}
    for o in list(C.objects):
        label=o.name[5:].split('.')[0]
        if o in parents or label not in names or o.type!='MESH' or o.modifiers or o.animation_data or o.data.shape_keys: continue
        key=(label,tuple(o.data.materials),o.parent,o.visible_shadow,P+'wick' in o.data.attributes)
        groups.setdefault(key,[]).append(o)
    stale=[]
    for (label,materials,parent,shadow,wick),obs in groups.items():
        if len(obs)<2: continue
        v=[];f=[];ids=[];wet=[]
        for o in obs:
            start=len(v)
            m=o.matrix_basis
            v.extend(m@pt.co for pt in o.data.vertices)
            for poly in o.data.polygons:
                f.append(tuple(start+k for k in poly.vertices))
                ids.append(poly.material_index)
            if wick: wet.extend(x.value for x in o.data.attributes[P+'wick'].data)
            stale.extend((o,o.data))
        result=mesh(label+' group',v,f,materials[0],parent=parent)
        for material in materials[1:]: result.data.materials.append(material)
        result.data.polygons.foreach_set('material_index',ids)
        if wet: result.data.attributes.new(P+'wick','FLOAT','POINT').data.foreach_set('value',wet)
        result.visible_shadow=shadow
    if stale: bpy.data.batch_remove(ids=stale)



# The missing serving. The shared foot mesh fixes the footprint.

def wet_materials():
    global WATER,DAMP,BEAD
    WATER=mat('meniscus','#55301C',.086,0,65,.000012,coat=.98,var=.65,stretch=(.28,3,1))
    DAMP=wash_shader("absorbed","#371F13",.83,.21)
    BEAD=mat('bead','#F6F8F5',.041,0,coat=.34)
    bs=craft.principled(BEAD)
    bs.inputs['Transmission Weight'].default_value=.985
    bs.inputs['IOR'].default_value=1.334
    craft._shadow_through(BEAD.node_tree,bs,(.91,.92,.94),.95)

def wash_shader(n,h,k,sheen=.32,grain=31):
    # Vertex density feathers the footprint. Noise is stretched with the elm
    # and breaks the glaze over dry ridges. Shadow-free film at < .1 mm.
    out=alpha(mat(n,h,sheen,0,grain,.00008,stretch=(.48,4,1),coat=.37,var=.51),1)
    nt=out.node_tree
    link=nt.links.new
    mix=next(a for a in nt.nodes if a.type=='MIX_SHADER')
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name=P+'wick'
    coord=nt.nodes.new('ShaderNodeTexCoord')
    mult=nt.nodes.new('ShaderNodeVectorMath')
    mult.operation='MULTIPLY'
    mult.inputs[1].default_value=(.35,3.9,.4)
    link(coord.outputs['Object'],mult.inputs[0])
    tex=craft._noise(nt,74,3,coords=mult.outputs[0])
    contrast=craft._math(nt,'MULTIPLY',tex.outputs['Fac'],3.55)
    var=craft._math(nt,'SUBTRACT',contrast,.78)
    opacity=craft._math(nt,'MULTIPLY',attr.outputs['Fac'],k)
    link(craft._math(nt,'MULTIPLY',opacity,var,clamp=True),mix.inputs[0])
    return out

def stain_mesh(n,v,f,m,density,pos=O,rot=O):
    obj=mesh(n,v,f,m,pos,rot)
    mask=obj.data.attributes.new(P+'wick','FLOAT','POINT')
    mask.data.foreach_set('value',density)
    obj.visible_shadow=False
    return obj

def stroke(n,m,points,width,z,h,fade=0,phase=0,bumpy=.15,columns=5):
    # Skinned taper along a centreline, optionally also shaded with a density attribute.
    v=[];f=[];density=[]
    for i,(x,y) in enumerate(points):
        t=i/(len(points)-1)
        x0,y0=points[max(i-1,0)]
        x1,y1=points[min(i+1,len(points)-1)]
        u,vv=x1-x0,y1-y0
        l=hypot(u,vv)
        u/=l;vv/=l
        w=width*(.026+.974*sin(pi*t)**.42)*max(.19,1+bumpy*(sin(18*t+phase)+.49*sin(76*t+phase*.65)))
        for c in range(columns):
            q=2*c/(columns-1)-1
            dev=w*(q+.21*sin(23*t+phase)*bumpy)
            v.append((x-vv*dev,y+u*dev,z+h*(1-q*q)*sin(pi*t)**.44))
            if i*c:
                p=len(v)-1; f.append((p-columns-1,p-1,p,p-columns))
            density.append(fade*(1-abs(q)**1.3)*sin(pi*t)**.6)
    if fade: return stain_mesh(n,v,f,m,density)
    ob=mesh(n,v,f,m)
    ob.visible_shadow=False
    return ob

def drop(x,y,r,stretch=1,angle=0,z=Z,m=None):
    def irregular(rad,height,a,k):
        return rad*(1+.079*cos(3*a+x*117)+.038*sin(6*a+y*92)),height
    obj=lathe('splashed',[(0,0),(.94*r,0),(r,.089*r),(.92*r,.298*r),(.59*r,.476*r),(0,.54*r)],
        [m or BEAD],(x,y,z+.000016),(0,0,angle),N=14 if r>.0022 else 8,warp=irregular)
    obj.scale.x=stretch
    return obj

def mark():
    ob=s.wet_ring(position=b.BOWL_POS,prefix=P+'lift_',collection=C)
    # The rim has filled more on the street side. Preserve the three breaks
    # and the actual foot diameter. Small lobes where water wicks along elm.
    for i,v in enumerate(ob.data.vertices):
        a=(i//7)*tau/256
        t=(i%7)/3-1
        k=.44+.54*sin(3*a+.8)**2+.09*cos(a*16)
        # Thin backward break on the lee side and a longer break at the
        # trailing edge. Keep the wet wood under them continuous.
        cut=min(1, .12+((a-2.46)/.29)**4, .18+((a-.33)/.28)**4)
        w=.0021+.00064*sin(9*a)+.0005*sin(19*a+.9)+.00035*cos(7*a)
        v.co.x-=cos(a)*w*t*(1-cut)
        v.co.y-=sin(a)*w*t*(1-cut)
        v.co.z=.000048+.00101*k*cut*(1-t*t)**.72
        v.co.x+=.00029*sin(a*53)+.00014*sin(2*pi*v.co.y*605)
    t=ob.data.materials[0]
    bs=craft.principled(t)
    bs.inputs['Coat Roughness'].default_value=.119
    bs.inputs['Coat Weight'].default_value=1
    bs.inputs['Specular IOR Level'].default_value=1
    bs.inputs['IOR'].default_value=1.53
    ob.visible_shadow=False
    soaking()
    # The wet wood shows through clear domelets around the lip.
    for a,d,r,k in [(3.89,.038,.0041,1.64),(3.94,.048,.0024,1.43),
                    (3.45,.0343,.0016,1.23),(3.73,.0356,.00079,1.6),
                    (1.49,.0363,.00165,1.86),(1.18,.028,.0019,1.17),
                    (.65,.0325,.0027,1.43),(4.72,.029,.00131,1.54),
                    (5.52,.0339,.00277,1.7),(5.74,.033,.0011,1.35)]:
        drop(X+d*cos(a),Y+d*sin(a),r,k,a+(0 if d>.0365 else pi/2))

def soaking():
    # Concentric zones reference the foot only once. Fibre length is along X.
    v=[];f=[];d=[];N=156
    for j,(radius,mask) in enumerate([(.00004,.47),(.017,.54),(.025,.71),(.030,.86),(.033,1),(.037,.82),(.044,.0)]):
        for i in range(N):
            a=tau*i/N
            rad=radius*(1+.022*sin(a*7)+.012*cos(a*4))
            dx=sin(rad*sin(a)*873)+.54*cos(rad*sin(a)*1673)
            v.append((rad*cos(a)+dx*.0033*(j/6)**3,rad*sin(a),.000024))
            d.append(mask*(1 if j>3 else .86+.14*cos(7*a+1.5*j)+.11*sin(4*a-2*j)))
            if j:
                k=i+j*N
                l=j*N+(i+1)%N
                f.append((k-N,k,l,l-N))
    f.append(tuple(range(N)))
    absorbed=wash_shader('unvarnished footprint','#351A10',.97,.49,51)
    bs=craft.principled(absorbed)
    bs.inputs['Coat Weight'].default_value=.083
    bs.inputs['Specular IOR Level'].default_value=.28
    stain_mesh('soaked grain',v,f,absorbed,d,b.BOWL_POS)

def lifted():
    R=rng('lifted')
    # As the foot comes up it gathers a bright meniscus towards the street,
    # and the cloth wipe stops just short of the mark.
    for angle,span,r,w,z in [(3.55,.68,.034,.00277,.00131),(4.18,.33,.0328,.00166,.00052),
          (4.34,1.13,.034,.003,.00143),(.88,1.12,.0337,.00206,.00108),
          (2.72,.58,.029,.00123,.00062),(.07,.19,.034,.00084,.00042)]:
        pts=[(X+r*cos(a),Y+r*sin(a)) for a in [angle+span*i/36 for i in range(37)]]
        stroke('crown',WATER,pts,w,Z+.000068,z,phase=angle,bumpy=.115,columns=7)
    # A smeared broken arc of the same wet print, pulled slightly south west.
    pts=[(X-.003+.033*cos(a),Y-.0045+.032*sin(a)) for a in [3.72+i*.031 for i in range(48)]]
    stroke('displaced trace',DAMP,pts,.0038,Z+.000041,.000035,.64,4)
    for j in range(N_WET_FIBRE):
        t=R.uniform(0,pi*2)
        x=X+cos(t)*.036;y=Y+sin(t)*.035
        dl=R.uniform(.008,.017)
        stroke('wet veins',DAMP,[(x+dl*(k/8-.5),y+.0003*sin(k*.8+t)) for k in range(9)],
            R.uniform(.00024,.00084),Z+.000029+j*.000001,.000012,R.uniform(.41,.82),t,columns=3)
    for j in range(5):
        offset=R.uniform(-.014,.016)
        pts=[]
        for i in range(32):
            t=i/31
            pts.append((X-.033-.197*t,Y-.032+offset+.111*t*t-.025*sin(3*t)))
        stroke('wiped',DAMP,pts,.020 if j==0 else R.uniform(.0016,.0042),Z+.00002+j*.000004,.000024,
            .62 if j==0 else .50,j*.7,.21)

def pulled_water():
    # Surface tension draws the last of the water into isolated lobes.
    # A broad dull wipe carries a few low silver lines on the high grain.
    R=random.Random(812624)
    damp=wash_shader('trailing wipe','#462415',.59,.32,45)
    bs=craft.principled(damp)
    bs.inputs['Coat Weight'].default_value=.15
    bs.inputs['Specular IOR Level'].default_value=.26
    for j in range(4):
        pts=[]
        for k in range(32):
            t=k/31
            pts.append((X-.026-.186*t,Y-.041-.024*sin(pi*t)+.094*t*t-.004*j+.00083*sin(8*t+j)))
        stroke('wiped',damp,pts,.014 if j==0 else .0018,Z+.000026+j*.000006,.00002,.8 if j==0 else .72,j,.16)
        if j in (0,2):
            stroke('dragged glaze',WATER,pts[1+j:10+j],.0017-j*.0003,Z+.000112,.00034,phase=j,bumpy=.27)
    # The footprint stays empty. Both tails point back to the same foot.
    for j,(x,y,a,r,l) in enumerate([(-.052,-.040,.58,.0053,1.63),(-.076,-.049,.33,.00395,1.36),
                                 (-.091,-.058,.04,.00182,1.37),(.044,.009,.3,.0028,1.58),
                                 (.054,.009,.1,.00145,1.39),(.01,-.041,-1.49,.00247,1.47)]):
        p=drop(X+x,Y+y,r,l,a)
        p.scale.z=1.08
        for v in p.data.vertices:
            q=max(0,v.co.x/r)
            v.co.x+=r*q**2*(.33 if j==0 else .15)
            v.co.y*=1-.46*q
        stroke('wiped',damp,[(X+x+t*r*cos(a),Y+y+t*r*sin(a)) for t in (-2.4,-1.2,-.6,0,.6,1.2,2.8)],
            r*1.65,Z+.000021,.000015,.89,j,columns=5)
    for j in range(13):
        t=R.random()
        drop(X-.040-t*.067,Y-.035-.023*t+R.gauss(0,.006),R.uniform(.00052,.00171),R.uniform(1,1.7),.35)
    # The lifted side sheds an uneven fan of minute beads. Keep the
    # dry sections between patches, even at the middle of the focus pull.
    for x,y,r,a in [(-.038,-.034,.0018,.76),(-.041,-.032,.0023,.2),
                   (.039,.015,.0014,.4),(.038,.022,.0018,.52),(.046,.021,.0012,.15),
                   (-.014,.038,.0032,.67),(-.008,.039,.0018,.14),(-.019,.042,.00089,.13)]:
        drop(X+x,Y+y,r,1.58,a)
    for i in range(4):
        pts=[]
        for j in range(14):
            t=j/13
            a=4.11+.16*i+t*.36
            r=.027-i*.00145+.00071*sin(t*9+i)
            pts.append((X+r*cos(a),Y+r*sin(a)))
        stroke('spread',DAMP,pts,.002,Z+.000072+i*.000002,.00013,.87,i,.24,3)
    # The meandering rim of the wet cloth track fades as the board dries.
    for i in range(4):
        x,y=[(-.008,-.298),(.393,-.149),(.336,-.363),(.215,-.092)][i]
        for j in range(4):
            rad=R.uniform(.0028,.0058) if j==0 else R.uniform(.00085,.0031)
            u=x+R.gauss(0,.012);v=y+R.gauss(0,.009)
            if not clear(u,v,.009): continue
            o=drop(u,v,rad,R.uniform(1.2,2.18),R.uniform(-.73,.26))
            o.scale.z=R.uniform(.77,1.4)
            pts=[(u+rad*k*.62,v+.00067*sin(k)) for k in range(-4,6)]
            stroke('wiped',damp,pts,rad*1.7,Z+.000022+j*.000002,.000041,.87,j,columns=3)

def capillary():
    # The last few droplets meet in the grain on the low side. Keep the
    # broken print distinct and avoid a second, full reflection circle.
    R=rng('capillary')
    pool=mat('spreading wash','#442613',.129,0,24,.000012,coat=.91,stretch=(.31,3,1),var=.24)
    bs=craft.principled(pool)
    bs.inputs['Specular IOR Level'].default_value=.72
    bs.inputs['Coat Roughness'].default_value=.076
    alpha(pool,.71,(.91,.88,.83))
    # Widen the lower quarter into an irregular sheet. The crest remains
    # raised only along the edge feeding the split bead.
    for j,(a0,span,r,w,h) in enumerate([(3.57,1.31,.032,.0053,.00045),
                 (1.36,.92,.0314,.0041,.00034),(5.43,.69,.031,.0033,.00031)]):
        pts=[]
        for i in range(65):
            t=i/64
            a=a0+t*span
            ra=r+.00055*sin(a*15)+.00049*cos(a*21)
            pts.append((X+ra*cos(a),Y+ra*sin(a)))
        stroke('spread',pool,pts,w,Z+.000099,h,phase=a0,bumpy=.31,columns=7)
    # Small capillary fingers cut into the damp interior.
    for i in range(N_CUT):
        angle=R.uniform(0,tau)
        r=R.uniform(.027,.038)
        dx=.0039*R.random()+.00047
        x=X+cos(angle)*r
        y=Y+sin(angle)*r
        pts=[(x+(k-5)*dx*.21,y+.00016*cos(k*.9)) for k in range(11)]
        stroke('sipes',WATER,pts,R.uniform(.00031,.00123),Z+.000064,.00028,phase=angle,columns=5)
    for i in range(N_RIM_SPECK):
        t=R.gauss(4.03,.34) if i%2 else R.gauss(1.74,.31)
        d=R.uniform(.024,.042)
        drop(X+d*cos(t),Y+d*sin(t),R.uniform(.00034,.0013),R.uniform(1.1,1.66),R.uniform(-.4,.4))



# Hot blanching pot. LIFE owns the plume above the rim.

def blanch():
    pot=s.pot(position=b.SMALL_POS,small=True,rotation=(0,0,-.137),prefix=P+'little_',collection=C)
    water=craft.liquid(P+'blanching',pot,b.WATER_Z,s.stock(prefix=P+'clear_',blanch=True),
        center=(PX,PY),segments=96,rings=31,collection=C)
    # The blanch liquid has a trace of dissolved starch. Its ripples
    # reflect the back light across the narrow visible crescent.
    film=craft.principled(water.data.materials[0])
    film.inputs['Transmission Weight'].default_value=.962
    film.inputs['Roughness'].default_value=.036
    film.inputs['Coat Weight'].default_value=.21
    film.inputs['Coat Roughness'].default_value=.094
    waves(water)
    bubbles()
    foam()
    pot_wall(pot)
    silver=pot.data.materials[3]
    for i in range(N_SCAR):
        a=(-1 if i%2 else 1)
        # Local coordinates, before the survey's .52 scale.
        wire('polish',silver,[(a*(.278+.009*cos(t)),.013*i-.027+.003*t,.325+.009*sin(t))
            for t in (0,.33,.66,1,1.3,1.57,1.8)],.0011,pot)

    # Left grip on the reverse. Old annealed wire clamped against a split
    # in the iron loop, twisted tight from the outer end.
    copper=mat('dark tie wire','#B36433',.39,.72,59,.00014,wear='#473633',var=.56)
    wire('old winding',copper,[(-.278+.011*cos(a),-.032+.0049*a/tau+.00073*sin(a*.36),.325+.011*sin(a))
        for a in [i*tau/11 for i in range(99)]],.00222,pot,res=1)
    for i in (0,1):
        wire('twisted ends',copper,[(-.278+.00171*sin(12*t+i*pi),.011+.023*t,.335+.0028*sin(t*pi)+.00171*cos(12*t+i*pi))
            for t in [k/13 for k in range(14)]],.00195,pot)
    wire('exposed copper',silver,[(-.278+.013*cos(a),-.021+.00078*a,.325+.013*sin(a))
        for a in [.43,.94,1.36,1.84,2.38]],.00073,pot)

def waves(water):
    # Two travelling trains of waves at different speeds. Pin the meniscus.
    water.shape_key_add(name='still')
    water.data.shape_keys.name=P+'quiver'
    for j,(heading,wl,amp,period) in enumerate(((.79,.057,.00113,10.4),(2.5,.039,.00061,8.75))):
        for p in range(2):
            k=water.shape_key_add(name='swell',from_mix=False)
            k.slider_min=-1
            for v in k.data:
                x,y,z=v.co
                if z<-.0001: continue
                u=x*cos(heading)+y*sin(heading)
                r=hypot(x,y)
                v.co.z+=amp*min(1,max(0,(.112-r)*80))*sin(tau*u/wl+p*pi/2+8*sin(22*r))
            keyed(k,'value',[(i*period/4+1,cos((i-p)*pi/2)) for i in range(-2,72)])
    water.data.shape_keys.animation_data.action.name=P+'hot water'

def bubbles():
    R=rng('bubbles')
    glass=mat('bubble film','#E3E4D8',.058,0,coat=.34)
    bs=craft.principled(glass)
    bs.inputs['Transmission Weight'].default_value=.57
    bs.inputs['IOR'].default_value=1.338
    for i in range(N_BUBBLE):
        a=R.choice((.45,1.88,2.53,4.19,4.72,5.1))+R.uniform(-.19,.19)
        if i>=26: a=4.45+.146*(i-26)+R.uniform(-.05,.05)
        r=R.uniform(.0019,.0048) if i<26 else R.uniform(.0039,.0056)
        ring=.1128-r*R.uniform(1,3.4)
        point=lambda dr,h:(PX+(ring+dr)*cos(a),PY+(ring+dr)*sin(a),b.WATER_Z+h)
        ob=lathe('pearl',[(r*cos(t),r*sin(t)) for t in [-pi/2,-.53,0,.58,1.1,pi/2]],[glass],point(0,0),N=10)
        period=R.randint(20,46)
        start=R.randint(-period,0)
        keys=[(0,.035,.0,-.017),(6,.39,0,-.002),(10,.69,-.001,.00054),
              (period-3,1,-.011,.00058),(period-1,.094,-.007,-.002),(period,.035,0,-.017)]
        keyed(ob,'scale',[(start+f,(q,q,.86*q)) for f,q,dr,h in keys])
        keyed(ob,'location',[(start+f,point(dr,h)) for f,q,dr,h in keys])
        for fc in ob.animation_data.action.fcurves:
            fc.modifiers.new('CYCLES')

def foam():
    """Little islands of starch caught on the inside edge, at water height.
    Their bases disappear below the meniscus as the waves cross."""
    m=mat('starch froth','#F4EACA',.173,0,160,.000096,coat=.85)
    bs=craft.principled(m)
    bs.inputs['Transmission Weight'].default_value=.17
    bs.inputs['IOR'].default_value=1.36
    R=rng('foam')
    for j,(a,span) in enumerate([(4.12,.21),(4.56,.32),(5.06,.19),(1.42,.23),(5.32,.125)]):
        v=[];f=[]
        for i in range(N_FOAM_PER_PATCH):
            t=a+span*i/(N_FOAM_PER_PATCH-1)+R.uniform(-.012,.012)
            r=R.uniform(.00128,.00402)
            d=.11258-r*R.uniform(.84,2.81)
            z=R.uniform(.00032,.0010)
            cx=d*cos(t);cy=d*sin(t)
            n=len(v)
            for k,(w,h) in enumerate([(.75,-.65),(1,.2),(.72,.7),(.26,.92)]):
                for l in range(9):
                    u=tau*l/9
                    v.append((cx+w*r*cos(u),cy+w*r*sin(u),z+r*h))
                    if k:
                        ix=n+k*9+l;next_=n+k*9+(l+1)%9
                        f.append((ix-9,next_-9,next_,ix))
            f.append(tuple(range(n+27,n+36)))
        island=mesh('foam',v,f,m,(PX,PY,b.WATER_Z))
        frames=R.randint(18,35)
        phase=R.randint(-16,0)
        keyed(island,'rotation_euler',[(phase+frames*t,(0,0,x))
            for t,x in [(0,0),(.22,-.062),(.62,.041),(.86,.022),(1,0)]])
        keyed(island,'scale',[(phase+frames*t,(1,1,x))
            for t,x in [(0,1),(.3,.47),(.56,1.46),(.77,.81),(1,1)]])
        for fc in island.animation_data.action.fcurves: fc.modifiers.new('CYCLES')

def pot_wall(pot):
    """Contact paths on the dented vessel. All radii here are PRE scale.
    Splashed water remains near lip. Starchy traces dry on the hot flanks.
    """
    from mathutils.bvhtree import BVHTree
    R=rng('pot_wall')
    tree=BVHTree.FromPolygons([v.co[:] for v in pot.data.vertices],[p.vertices[:] for p in pot.data.polygons])
    def on_wall(a,h,offset=.00027,inside=False):
        normal=Vector((cos(a),sin(a),0))
        ray=normal if inside else -normal
        p=Vector((0,0,h))+(normal*.27 if not inside else Vector(O))
        hit=tree.ray_cast(p,ray)[0]
        return hit-ray*offset
    scratch=mat('abraded','#E5D8C7',.32,.84,124,.00011,wear='#8B6955')
    oxide=mat('sulphide','#6B6053',.51,.68,43,.00026,wear='#3D3229')
    starch=wash_shader('starchy','#B6AA91',.34,.61,124)
    side=mat('dried water','#756C5C',.43,.44,54,.0003,stretch=(1,1,.4),wear='#C2AE82',var=.73)
    def band(name,material,a,h,length,da,width,offset,wet=False,soft=False):
        v=[];f=[];mask=[]
        phase=R.random()*tau
        for k in range(17):
            t=k/16
            ang=a+t*da+.009*sin(phase+t*9)+.003*sin(phase+t*27)
            z=h-t*length
            w=(.45+.42*sin(phase+t*15)+.51*sin(pi*t))*width
            w*=.1+.9*sin(pi*t)**.28
            for i in range(4):
                u=i*2/3-1
                v.append(on_wall(ang+w*u,z,offset+.00081*(1-u*u)*wet))
                mask.append(.06+.94*(1-abs(u)**1.88)*sin(pi*t)**.31)
                if k*i:
                    l=len(v)-1
                    f.append((l-5,l-1,l,l-4))
        if soft:
            o=stain_mesh(name,v,f,material,mask)
            o.parent=pot
        else:
            o=mesh(name,v,f,material,parent=pot)
            o.visible_shadow=False
        return o
    for i in range(N_DRIED):
        a=R.choice((1.3,2.43,4.18,5.04))+R.gauss(0,.107)
        h=R.uniform(.276,.382)
        length=min(h-.064,R.uniform(.024,.157))
        band('starch splash',starch,a,h,length,R.uniform(-.062,.062),R.uniform(.012,.036),.00024+i*.000004,soft=True)
    for i in range(N_SCRATCH):
        a=R.uniform(0,tau)
        h=R.choice((.349,.104,.251,.057,.372,.152))+R.uniform(-.022,.012)
        arc=R.uniform(.08,.68)
        dz=R.uniform(-.024,.027)
        if h<.064: dz*=.4
        pts=[on_wall(a+t*arc,min(.394,h+t*dz+.00051*sin(22*t+h)),.00012) for t in [i/9 for i in range(10)]]
        wire('scour',R.choice((scratch,scratch,oxide)),pts,R.uniform(.00024,.00079),pot)
    for i in range(8):
        a=4.1+i*.27
        pts=[on_wall(a+.34*t,.342+.002*sin(t*6+i),.00019,inside=True) for t in [k/13 for k in range(14)]]
        wire('scale line',side,pts,.00129,pot)
    # Silver caplets cling to the rolled lip and catch the reflected sky.
    for i in range(N_SPLASH):
        a=R.choice((1.34,2.39,4.32,5.54,3.73))+R.gauss(0,.127)
        r=R.uniform(.0012,.0053)
        z=R.uniform(.293,.386)
        p=on_wall(a,z,-r*.093)
        ob=lathe('water fleck',[(0,0),(r,0),(.84*r,.47*r),(.57*r,.72*r),(0,.86*r)],[BEAD],p,(0,pi/2,a),pot,N=9)
        ob.scale.x=R.uniform(.81,1.68)
    # Irregular dry tide marks bleed above the old smoke band. A few
    # broader highlights along the rolled seam break the machine finish.
    brown=wash_shader('thin burnt starch','#4B2819',.75,.42,68)
    brown.node_tree.nodes.get('Principled BSDF').inputs['Metallic'].default_value=.38
    for j,a in enumerate((.94,1.81,2.11,3.79,3.94,4.17,4.85,5.22,5.32,5.67)):
        band('starch splash',brown,a,.081+.022*sin(4*j)**2,.059,.092,
              .103+.061*sin(2*j),.00032+j*.000009,soft=True)
    for j,a in enumerate((1.3,1.66,2.18,3.84,4.72,4.76,5.19,5.7)):
        pts=[on_wall(a+t*.37,.366+.0031*sin(4*t+j),.00049) for t in [i/8 for i in range(9)]]
        wire('old lip',oxide if j%3 else scratch,pts,.00153,pot)
    # Intermittent slips after water gathers at the lip. Record the end of
    # each track in its own shader so it only appears behind the moving drop.
    cap_water=mat('thick drop','#CAD2CF',.067,0,coat=.76)
    bs=craft.principled(cap_water)
    bs.inputs['Specular IOR Level'].default_value=.85
    bs.inputs['Coat Roughness'].default_value=.064
    bs.inputs['Transmission Weight'].default_value=.73
    bs.inputs['IOR'].default_value=1.335
    craft._shadow_through(cap_water.node_tree,bs,(.94,.94,.99),.88)
    for j,(a,last,start,end) in enumerate([(4.59,.132,84,118),(1.53,.128,14,69),(3.81,.221,63,91),(2.11,.167,65,106),(4.91,.197,72,101)]):
        r=(.0103,.0098,.0074,.0082,.0069)[j]
        h=.364
        wet_metal=alpha(mat('rivulet','#8D8983',.176,.71,27,.000096,
            stretch=(1.42,1.42,.35),var=.33,coat=.75),.63)
        nt=wet_metal.node_tree
        mix=next(n for n in nt.nodes if n.type=='MIX_SHADER')
        obj=nt.nodes.new('ShaderNodeTexCoord')
        xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(obj.outputs['Object'],xyz.inputs[0])
        clip=nt.nodes.new('ShaderNodeValue')
        active=craft._math(nt,'GREATER_THAN',xyz.outputs['Z'],clip.outputs[0])
        nt.links.new(craft._math(nt,'MULTIPLY',active,.74),mix.inputs[0])
        band('overflow',wet_metal,a,.384,.384-last,.014,.021,.00051,True)
        cap=lathe('running drop',[(0,0),(.95*r,0),(r,.22*r),(.88*r,.52*r),(.61*r,.78*r),(.32*r,.89*r),(0,.94*r)],
            [cap_water],parent=pot,N=20)
        # Positive local X points down the wall.
        for v in cap.data.vertices:
            if v.co.x<0:
                q=-v.co.x/r
                v.co.y*=1-.46*q
                v.co.z*=1-.47*q
                v.co.x*=1+.28*q
        loc=[];scales=[]
        for t,k in [(0,0),(.17,.063),(.39,.18),(.67,.655),(.79,.68),(1,1)]:
            frame=start+t*(end-start)
            ang=a+.014*k+.008*sin(k*10)
            height=h-(h-last)*k
            loc.append((frame,on_wall(ang,height,-.00047)))
            scale=.67+.38*k+.23*sin(t*pi)
            scales.append((frame,(scale*(1.12+.83*sin(t*pi)**3),scale,scale)))
            clip.outputs[0].default_value=height
            clip.outputs[0].keyframe_insert(data_path='default_value',frame=frame)
        nt.animation_data.action.name=P+'runoff'
        keyed(cap,'location',loc)
        keyed(cap,'scale',scales)
        cap.rotation_euler=(0,pi/2,a)
    # Keep a line of the rinse on the inside, catching glints behind steam.
    for i in range(N_INNER_PEARLS):
        a=R.uniform(3.75,5.27)
        z=R.uniform(.339,.38)
        r=R.uniform(.0018,.0044)
        p=on_wall(a,z,-.0002,inside=True)
        lathe('rim pearl',[(0,0),(r,0),(.72*r,.52*r),(0,.73*r)],[BEAD],p,(0,-pi/2,a),pot,N=8)



# Condiments at the ends of the sill

def tray():
    # An old enamelled instrument tray re-used under the leaky bottles.
    ob=root('drip tray',(-1.115,.039,Z),.067)
    bone=mat('chipped enamel','#B3B393',.3,.08,69,.00012,wear='#664334',var=.41,coat=.28)
    petrol=mat('green rim','#315C58',.276,.16,106,.00019,wear='#4E3F36',coat=.45)
    steel=mat('bare patches','#736455',.43,.67,84,.0002,wear='#362B1C')
    profile=[(-.012,.0,2),(-.008,.0,0),(-.005,.002,0),(-.001,.014,1),(.001,.015,1),
        (.001,.016,1),(0,.017,1),(-.002,.017,1),(-.003,.016,0),(-.006,.009,0),
        (-.009,.007,0),(-.016,.0063,0)]
    v=[];f=[];ind=[]
    for j,(d,z,m) in enumerate(profile):
        v.extend(oval_rounded(.060+d,.139+d,.025+d,z))
        if j:
            for k in range(32):
                a=(j-1)*32+k
                l=(j-1)*32+(k+1)%32
                f.append((a,l,l+32,a+32))
                ind.append(profile[j-1][2])
    f.extend((tuple(reversed(range(32))),tuple(range(len(v)-32,len(v)))))
    ind.extend((2,0))
    o=mesh('tin pressing',v,f,bone,parent=ob)
    for m in (petrol,steel): o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index',ind)
    R=rng('tray')
    for i in range(11):
        y=R.uniform(-.105,.098)
        s=R.uniform(.005,.022)
        wire('edge loss',steel,[(.0605,y+s*t,.0161+.00046*sin(11*t+y)) for t in (0,.22,.55,.74,1)],
            R.uniform(.00037,.001),ob)
    stain=mat('soy leak','#491D0B',.19,0,54,.00003,var=.79,coat=.48)
    for i in range(N_TRAY_SPOTS):
        x=R.uniform(-.026,.034)
        y=R.choice((-.011,.008,.025,-.097))+R.uniform(-.006,.006)
        r=R.uniform(.002,.0074)
        o=lathe('spill',[(0,0),(r,0),(.93*r,.00062),(0,.00079)],
            [stain],(x,y,.0064),(0,0,R.uniform(-2,2)),ob,N=11,
            warp=lambda r,z,a,k:(r*(1+.19*sin(a*3)+.14*cos(a*5)),z))
        o.scale.x=R.uniform(1.1,1.91)

def cruets():
    # Re-used pressed glass vinegar and soy, one fitted with a bent tin pourer.
    oxide=mat('worn tin','#9B9385',.34,.74,73,wear='#483326')
    porcelain=mat('missing set','#B7CABB',.29,0,41,.00007,wear='#877252',coat=.41)
    for j,(x,y,ang) in enumerate([(-1.12,.107,.214),(-1.108,-.025,-.946)][:N_CRUET]):
        ob=root('press mould',(x,y,Z+.00634),ang)
        glass=mat('bottle green' if j else 'flint','#87AC7A' if j else '#E0EFD8',.102,0,38,.000038,coat=.33)
        pane=craft.principled(glass)
        pane.inputs['Transmission Weight'].default_value=.97
        pane.inputs['IOR'].default_value=1.493
        craft._shadow_through(glass.node_tree,pane,(.69,.78,.58),.64)
        body=mat('brewed','#9A4419' if j else '#351C13',.165,0,27,.00007,coat=.86)
        def flutes(r,z,a,k):
            return r+(.0011+.001*cos((13+j*2)*a) if 4<=k<=7 else 0)+.0002*sin(5*a),z
        lathe('vinegar' if j else 'dark soy',[(0,.006),(.028,.002),(.034,0),(.038,.003),(.039,.009),
          (.039,.012),(.039,.059),(.0385,.067),(.039,.07),(.0385,.077),(.035,.085),(.027,.092),
          (.017,.099),(.014,.104),(.014,.114),(.016,.116),(.017,.119),(.017,.123),(.015,.125),
          (.011,.125),(.010,.123),(.010,.105),(.012,.10),(.016,.097),(.028,.087),(.035,.078),
          (.036,.071),(.036,.008),(.025,.007),(0,.009)],[glass],parent=ob,N=42,warp=flutes)
        height=.042 if j else .073
        lathe('sauce',[(0,.008),(.0363,.007),(.0363,height+.0018),(.035,height+.00035),
          (.031,height),(0,height)],[body],parent=ob)
        for z in (.010,.070,.075):
            wire('mould rib',glass,arc_points(.0395,z,48),.00082,ob)
        # Pressed loop on the side and a turned stopper
        wire('thumb loop',glass,[(.021+.035*sin(t),0,.092-.041*(t/pi)+.007*sin(2*t))
            for t in [i*pi/20 for i in range(21)]],.0046,ob,res=1)
        if j:
            lathe('nozzle',[(0,.123),(.017,.123),(.018,.126),(.017,.132),(.009,.134),(.006,.138),
                (.005,.154),(.006,.155),(.006,.157),(.003,.157),(.002,.13),(0,.129)],
                [oxide],parent=ob,N=28)
            wire('pourer ring',oxide,arc_points(.0174,.129),.0011,ob)
        else:
            lathe('knob',[(0,.116),(.0108,.116),(.011,.125),(.019,.126),(.020,.132),
                (.018,.135),(.009,.137),(.012,.145),(.011,.151),(.008,.154),(0,.155)],
                 [porcelain],parent=ob,N=28)
            tie(ob)

def tie(ob):
    hemp=mat('jute','#B2905C',.69,0,160,.00026,wear='#755431')
    for j in range(3):
        wire('neck binding',hemp,[(.015*cos(a),.015*sin(a),.107+.0023*j+.0015*sin(2*a+j))
            for a in [i*tau/36 for i in range(37)]],.00133,ob)
    wire('knot',hemp,[(.006*sin(t),.016+.003*cos(2*t),.109+.004*cos(t))
        for t in [i*tau/23 for i in range(24)]],.0021,ob)
    for u in (-1,1):
        wire('tails',hemp,[(0,.016,.11),(.01*u,.02,.105),(.013*u,.023,.099),
            (.015*u,.031,.089),(.020*u,.043,.078+.006*u),(.019*u,.048,.073+.006*u)],.00134,ob)

def spice_jar():
    obs=root('chilli jar',(-1.257,-.209,Z),.29)
    crock=mat('crazed oxblood','#85361D',.24,.03,23,.00016,wear='#372E1F',coat=.55,var=.65)
    sand=mat('fired base','#B18B5C',.65,0,164,.00017,wear='#5B422A')
    jade=mat('lid jade','#536850',.22,0,66,.0001,wear='#AA905F',coat=.61)
    lathe('spice',[(0,.003,1),(.031,0,1),(.037,0,1),(.039,.008),(.044,.022),(.046,.036),(.045,.055),
        (.041,.062),(.036,.066),(.035,.07),(.039,.071),(.04,.076),(.039,.08),(.034,.08),(.031,.076),(0,.067)],
        [crock,sand],parent=obs,N=34)
    lathe('odd lid',[(0,.072),(.030,.072),(.030,.081),(.044,.081),(.045,.085),(.043,.089),(.036,.091),
        (.034,.093),(.014,.097),(.009,.099),(.008,.103),(.012,.109),(.011,.114),(.006,.116),(0,.116)],
        [jade],(.001,-.002,0),(.018,-.007,0),obs,N=38)
    wire('throw ring',sand,arc_points(.0458,.047,40),.0012,obs)
    wire('throw ring',sand,arc_points(.0456,.052,40),.0006,obs)

def corks():
    c=mat('cork','#A37748',.74,0,95,.00052,wear='#3F281A',var=.74)
    dip=mat('stained','#4E2518',.52,0,105,.0004)
    for j,(x,y) in enumerate([(-1.024,.032),(-.648,-.196)][:N_CORK]):
        ob=lathe('bung',[(0,0,1),(.0092,0,1),(.010,.001,1),(.0107,.007),(.012,.023),(.0115,.0245),(0,.0245)],
            [c,dip],(x,y,Z+(.010 if j else 0)),(0,1.49 if j else 0,2.29),N=19)
        wire('cork seam',dip,arc_points(.011,.013,14,1.77,2.47),.00036,ob)

def saucer():
    ob=root('chilli saucer',(.999,-.007,Z),.3)
    clay=mat('fired clay','#8C6953',.63,0,105,.00013)
    glaze=mat('grey celadon','#C3CFAD',.24,0,71,.00008,coat=.48,wear='#988264')
    stroke=mat('rim slip','#495C5A',.24,0,48,.00011,coat=.35)
    lathe('dish',[(0,.003),(.018,.003,1),(.020,0,1),(.024,0,1),(.026,.003),(.03,.005),
        (.045,.013),(.057,.023),(.057,.025,2),(.055,.026),(.054,.026),(.052,.024),(.049,.022,2),
        (.048,.021),(.044,.018),(.038,.014),(.023,.008),(0,.007)],[glaze,clay,stroke],parent=ob,N=48,
        warp=lambda r,z,a,j:(r*(1+.004*cos(5*a)),z+.00041*sin(a*4) if z>.003 else z))
    oil=mat('chilli oil','#811E09',.136,0,100,.00009,coat=.8)
    lathe('red residue',[(0,.007),(.03,.01),(.03,.0114),(.028,.0105),(0,.0104)],[oil],parent=ob,N=36)
    chilli(oil,ob)
    # Toasted flecks are caught mainly in one half of the dish.
    seed=mat('sesame','#D6BA72',.45,0,120)
    R=rng('saucer')
    for i in range(N_SESAME):
        o=lathe('seed',[(0,0),(.0008,.0001),(.00078,.00065),(0,.001)],[seed],
            (R.uniform(-.014,.022),R.uniform(-.014,.013),.01025),(0,0,R.random()*pi),ob,N=7)
        o.scale.x=2

def chilli(oil,ob):
    chip=mat('dry peppers','#732212',.41,0,157,.00022,wear='#C44A15',coat=.47,var=.67)
    R=rng('chilli')
    for i in range(N_PEPPER):
        a=R.uniform(1.82,4.62)
        r=R.uniform(.001,.0035)
        d=R.uniform(.016,.027)
        o=lathe('chilli flake',[(0,0),(.9*r,0),(r,.00083),(.77*r,.0017),(0,.0021)],
             [chip],(d*cos(a),d*sin(a),.01023),(0,0,R.random()*pi),ob,N=9,
             warp=lambda rr,z,a,k:(rr*R.uniform(.65,1.18),z*R.uniform(.41,1.33)))
        o.scale.y=R.uniform(.54,1.45)
    for i in range(3):
        a=2.79+R.uniform(-.22,.23)
        pts=[]
        for r,z in [(.025,.01),(.029,.0106),(.038,.014),(.044,.0181),(.049,.022),
             (.054,.026),(.056,.0256),(.057,.0242),(.056,.022),(.053,.0195)]:
            a+=R.uniform(-.031,.026)
            pts.append((r*cos(a),r*sin(a),z))
        wire('oil streak',oil,pts[:10-2*i],R.uniform(.0005,.00146),ob,res=1)

def sticks():
    # Thin, heat-darkened split bamboo in a half-slipped kraft sleeve on the
    # condiment side only. Leave the rest of the serving lane open.
    ob=root('spare pair',(-.911,-.154,Z),-.453)
    reed=mat('split bamboo','#AE8445',.51,0,95,.00012,stretch=(.26,5,3),wear='#76582F')
    wood=mat('sapwood','#CBB278',.45,0,61,.00019,stretch=(.31,4,3),wear='#866B45')
    head=mat('blackened end','#5A3A2B',.34,.13,81,.00007,wear='#CAA674',coat=.26)
    lacquer=mat('faded lacquer','#8A3420',.38,.17,42,.00015,wear='#B88F5A',coat=.21)
    for j in range(2):
        # Profile from slightly square shoulders to round taper.
        def warp(r,z,a,k):
            return r*(1-.084*cos(a*4)*max(0,1-(z+.117)/.083)),z
        o=lathe('chopstick',[(0,-.114,1),(.0034,-.114,1),(.00395,-.113,1),
            (.00395,-.099,2),(.00393,-.094),(.00392,-.093,2),(.0039,-.091),
            (.0039,-.078),(.00374,-.067),(.0034,-.044),(.003,.021),(.00255,.061),(.0019,.104),
            (.00134,.107),(0,.107)],[(reed,wood)[j],head,lacquer],(.014*j,j*.010-.005,.00414),
             (0,pi/2+.008,.018*j),ob,N=16,warp=warp)
    sheet=mat('bag paper','#AD895B',.79,0,69,.00018,wear='#7C5D3E',var=.46)
    # Wrapper is open at both ends. Pleated triangle over one tip.
    v=[];f=[]
    for i in range(22):
        t=i/21
        for k,(y,z) in enumerate([(-.013,.00022),(-.017,.002),(-.016,.004),(-.012,.007),
            (-.008,.0091),(-.003,.0088),(.003,.00895),(.010,.00946),(.014,.008),
            (.017,.005),(.017,.002),(.012,.00022),(-.013,.00022)]):
            x=-.026+.156*t
            lift=(1-t)**5*max(0,y+.004)*.29
            v.append((x+.0039*sin(1.22*k)*exp(-8*t)+.13*y, y*(1-.21*t)+.00075*sin(9*t),z+lift+.0002*sin(27*t+k)))
            if i*k:
                a=len(v)-1
                f.append((a-14,a-1,a,a-13))
    wrap=mesh('creased sleeve',v,f,sheet,parent=ob)
    mod=wrap.modifiers.new('paper','SOLIDIFY')
    mod.thickness=.00024
    twine=mat('binding','#847044',.67,0,117,.00015)
    for j in range(2):
        wire('hemp loop',twine,[(.034+j*.00164+.0021*sin(t),.0177*cos(t),.00538+.00481*sin(t))
            for t in [k*tau/30 for k in range(31)]],.00058,ob)
    wire('tied end',twine,[(.035,-.011,.009),(.037,-.017,.007),(.034,-.019,.005),(.033,-.017,.007),(.045,-.03,.0012),(.057,-.034,.001)],.00067,ob)



# Wiping cloth

def fabric(name,col,stain):
    m=mat(name,col,.75,0,21,.00024,stretch=(1.2,.91,.7),wear=stain,var=.43)
    nt=m.node_tree
    n=nt.nodes.new
    link=nt.links.new
    bs=craft.principled(m)
    bs.inputs['Sheen Weight'].default_value=.28
    bs.inputs['Sheen Roughness'].default_value=.59
    uv=n('ShaderNodeTexCoord').outputs['UV']
    a=[]
    for axis,freq in [('X',2650),('Y',2350)]:
        w=n('ShaderNodeTexWave')
        w.wave_type='BANDS'
        w.bands_direction=axis
        w.inputs['Scale'].default_value=freq*.078
        w.inputs['Distortion'].default_value=3.5
        w.inputs['Detail Scale'].default_value=5
        link(uv,w.inputs['Vector'])
        a.append(w.outputs['Fac'])
    bump=n('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00033
    bump.inputs['Strength'].default_value=.48
    link(craft._math(nt,'MULTIPLY',a[0],a[1]),bump.inputs['Height'])
    link(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    link(bump.outputs[0],bs.inputs['Normal'])
    rgb=n('ShaderNodeMixRGB')
    rgb.blend_type='MULTIPLY'
    rgb.inputs[0].default_value=.41
    link(bs.inputs['Base Color'].links[0].from_socket,rgb.inputs[1])
    link(a[1],rgb.inputs[2])
    # Water still darkens one corner and the inside return of the towel.
    wet=n('ShaderNodeAttribute')
    wet.attribute_name=P+'saturation'
    dyed=n('ShaderNodeMixRGB')
    dyed.blend_type='MULTIPLY'
    link(wet.outputs['Fac'],dyed.inputs[0])
    link(rgb.outputs[0],dyed.inputs[1])
    dyed.inputs[2].default_value=(.22,.089,.036,1)
    link(dyed.outputs[0],bs.inputs['Base Color'])
    link(craft._math(nt,'MULTIPLY',wet.outputs['Fac'],.091),bs.inputs['Coat Weight'])
    return m

def folded_cloth():
    R=rng('folded_cloth')
    ob=root('dish rag',(-.467,-.131,Z),.363)
    plain=fabric('unbleached cotton','#B4B099','#746044')
    blue=fabric('faded indigo','#455967','#374247')
    ochre=fabric('greying band','#867752','#5C4C38')
    # Trace one sheet serpentine through four laps. Vary the ends as if the folded
    # towel had been pushed off the service lane with the heel of a hand.
    path=[]
    for j,(xmin,xmax) in enumerate([(-.118,.112),(-.123,.112),(-.123,.096),(-.084,.096)]):
        q=1 if j%2==0 else -1
        steps=(32,36,42,48)[j]
        for i in range(steps+1):
            u=i/steps if q==1 else 1-i/steps
            path.append(((1-u)*xmin+u*xmax,j))
        if j<3:
            for i in range(1,6):
                t=pi*i/6
                path.append((path[-i][0]+q*.005*sin(t),j+.5*(1-cos(t))))
    def drape(x,lap,t):
        y=.087*t+.003*sin(24*x+.67*lap)+.0022*sin(88*x+lap+.9*t)-.007*lap
        y+=.026*(x/.125)*(lap-2)*.37+.0021*cos(54*y+71*x-lap)
        end=max(0,lap-2)
        x+=end*(.033+.4*y)*min(1,((x-.096)/.18)**2)
        x+=.0063*sin(36*y+.64*lap)+.008*sin(8*y+lap*.85)-.035*lap*y
        d=sin(43*x+21*y)+.48*sin(116*x-13*y+lap*.58)+.39*sin(121*y-7*x)
        # Compress the pile at the wet end and let diagonal folds travel
        # unevenly across the towel, bunched up over the spine.
        crest=exp(-((x+.029+.49*y)/.031)**2)
        spine=exp(-((x-.082+.47*y+.008*cos(23*y))/.021)**2)
        z=.00147+lap*(.0055+.0049*crest+.00139*d)
        z+=.0017*(1+sin(34*y+13*x+lap*.47))*(lap*.2)+.0011*(1+cos(99*x-58*y))*.32*lap
        z+=.0011*lap*max(0,t-.3)*sin(222*x+21*y)
        z+=end*(.013*spine+.0021*sin(79*x+43*y)+.0014*cos(177*y+39*x))
        z+=.008*end*max(0,-t)**4*max(0,-x/.074)**2
        z+=.009*max(0,lap-1)*exp(-((x+.003+.61*y)/.016)**2)*(.62+.38*cos(27*y))
        z+=.00068*sin(326*x+219*y+4*t)*(.28+lap*.17)
        return x,y,max(.0014,z)
    v=[];f=[];slots=[];uv=[]
    V=44
    for i,(x,j) in enumerate(path):
        for k in range(V+1):
            t=k*2/V-1
            v.append(drape(x,j,t))
            uv.append((i*.0045,t*.088))
            if i*k:
                l=len(v)-1
                f.append((l-V-2,l-1,l,l-V-1))
                border=min(k-1,V-k)
                slots.append(1 if border in (2,3,5) else 2 if border==8 else 0)
    rag=mesh('four turns',v,f,plain,parent=ob)
    for m in (blue,ochre): rag.data.materials.append(m)
    rag.data.polygons.foreach_set('material_index',slots)
    damp=rag.data.attributes.new(P+'saturation','FLOAT','POINT')
    wet=[]
    for x,y,z in v:
        dx=x+.004*sin(y*207)+.009*sin(y*76+x*83)
        dy=y+.006*sin(x*153+y*42)
        corner=exp(-((dx-.081)/.054)**2-((dy+.081)/.045)**2)
        palm=exp(-((dx+.015)/.037)**2-((dy-.022)/.049)**2)
        splash=.89*exp(-((dx+.044)/.022)**2-((dy+.061)/.025)**2)
        drip=.81*exp(-((dx+.004)/.014)**2-((dy+.083)/.013)**2)
        wet.append(min(1,1.28*corner+.71*palm+splash+drip+max(0,.48-z*22)))
    damp.data.foreach_set('value',wet)
    layer=rag.data.uv_layers.new(name=P+'loom')
    for loop in rag.data.loops: layer.data[loop.index].uv=uv[loop.vertex_index]
    solid=rag.modifiers.new('cotton','SOLIDIFY')
    solid.thickness=.00285
    solid.offset=0
    # A turned hem follows the actual selvage at both ends.
    for k in (0,V):
        wire('hem',plain,[v[i*(V+1)+k] for i in range(len(path))],.00176,ob,res=1)
    for ix in (0,-1):
        x,j=path[ix]
        wire('end seam',plain,[drape(x,j,k*2/V-1) for k in range(V+1)],.00186,ob,res=1)
    fibre=mat('thread','#CDBB8F',.82)
    for j in range(N_FRAY):
        x0,t0,lap=[(-.071,-1,3),(.023,-1,2),(.082,-1,3)][j]
        for _ in range(N_FRINGE_THREAD):
            x=x0+R.uniform(-.009,.008)
            vx,vy,vz=drape(x,lap,t0)
            span=R.uniform(.005,.028)
            w=R.uniform(-.011,.012)
            pts=[(vx+w*t+.0016*sin(t*8),vy+t0*span*t,max(.00032,vz-.92*t*span+.002*sin(7*t+span*254)))
                for t in [k*.125 for k in range(9)]]
            wire('loose warp',R.choice((fibre,plain,plain,ochre)),pts,R.uniform(.00017,.00051),ob)
    for i in range(34):
        y=-1+i/17
        wire('uneven running stitch',fibre,[tuple(Vector(drape(-.079,3,y+t*.038))+Vector((0,0,.0014+.00046*sin(t*pi)))) for t in [0,.5,1]],.00037,ob)

    # Lint caught on the worn selvage. Clusters are intentionally interrupted.
    tuft=mat('nap','#A49166',.9,0,229,.00028)
    for i in range(N_LINT):
        x=R.uniform(-.084,.095)
        t=R.choice((-1,-.99,-.97,1))
        if i%4==0: t=R.uniform(-1,1)
        a=R.random()*pi
        rr=R.uniform(.00058,.00161)
        q=Vector(drape(x,3,t))
        wire('lint tuft',R.choice((tuft,tuft,fibre,ochre)),[q+Vector((rr*cos(a)*sin(l),rr*sin(a)*sin(l),.00099+.00169*cos(l)))
            for l in (-1.31,-.67,.14,.75,1.29)],R.uniform(.00014,.00032),ob)
    # Several slanted darning stitches at the old tear.
    mend=mat('repair thread','#7E3630',.86)
    for i in range(N_DARN):
        x=-.068+.0031*i
        t=-.357+.031*i
        pts=[]
        for j in range(8):
            p=Vector(drape(x-.0019*j,3,t+.014*j))
            p.z+=.0011+.00114*sin(pi*j/7)
            pts.append(p)
        wire('mending',mend if i%6 else ochre,pts,R.uniform(.00041,.00069),ob)
    # Shape keys on the turned edge, seams and loose fibres move them together.
    for child in list(ob.children):
        hem_motion(child)

def hem_motion(obj):
    if obj.type not in ('MESH','CURVE'): return
    def fraction(v):
        x,y,z=v[0],v[1],v[2]
        return min(1,max(0,(-x-.43*y-.042)/.081))**2 * min(1,max(0,(-y-.026)/.089)) * min(1,max(0,(z-.007)/.015))
    if obj.type=='CURVE':
        if not any(fraction(v.co)>.004 for spline in obj.data.splines for v in spline.points): return
    obj.shape_key_add(name='settled')
    obj.data.shape_keys.name=P+'stir'
    k=obj.shape_key_add(name='stirring')
    for v in k.data:
        q=fraction(v.co)
        v.co.z+=.023*q
        v.co.y+=.003*q
        v.co.x+=.009*q
    keyed(k,'value',[(0,.23),(6,.09),(12,.25),(17,.87),(20,.55),(24,.68),(32,.12),(35,.31),(41,.07),
        (55,.23),(61,.39),(68,.79),(73,.26),(80,.08),(99,.23),(111,.58),(121,.28)])
    obj.data.shape_keys.animation_data.action.name=P+'rag lifts'



# Loose items and accounts

def matches():
    m=mat('ramie card','#BF9E67',.69,0,75,.00013,wear='#8B683F')
    red=mat('block print','#972A1E',.71,0,50,.00012,wear='#AF8051')
    wood=mat('splinter','#AE8143',.76,0,67,.0001)
    burn=mat('striking strip','#533830',.79,0,210,.00035,wear='#A37550')
    ob=root('matches',(-.701,-.237,Z),-.387)
    for z in (.00055,.016):
        box('sleeve',m,(0,0,z),(.05,.035,.0011),.00032,ob)
    for y in (-.017,.017):
        box('card',m,(0,y,.008),(.05,.001,.015),.00031,ob)
        box('phosphor',burn,(0,y*1.03,.008),(.048,.00026,.011),.00009,ob)
    box('drawer',wood,(.006,0,.006),(.049,.032,.009),.00035,ob)
    box('end',m,(.0305,0,.008),(.001,.032,.013),.00034,ob)
    box('print',red,(0,0,.01659),(.047,.031,.00018),.00008,ob)
    for j in range(6):
        a=j*tau/6
        wire('petals',m,arc_points(.004,.01671,12,cx=.006*cos(a),cy=.006*sin(a)),.00068,ob)
    for i in range(N_MATCH):
        y=i*.0033-.013
        box('sticks',wood,(.013,y,.0118),(.03,.002,.002),.0002,ob)
        box('tips',red,(.027,y,.012),(.004,.00285,.0031),.0012,ob)
    box('used match',wood,(-.652,-.302,Z+.001),(.041,.0022,.0021),.00016,yaw=.51)
    box('charcoal',burn,(-.634,-.292,Z+.0016),(.007,.0032,.00325),.0012,yaw=.51)

def coins():
    R=rng('coins')
    brass=mat('red copper','#CB9353',.34,.84,152,.00011,wear='#5F553D',var=.59,coat=.13)
    coin=mat('tarnished','#905233',.44,.79,181,.00006,wear='#51705C',var=.62)
    # Two overlap at a shallow angle. Others have rolled away towards the cook.
    positions=[(-.103,-.204,.011,0,.0),(-.089,-.202,.010,.00119,.106),(-.074,-.238,.009,.0,0),
        (.414,-.132,.010,.0,0)]
    silver=mat('nickel','#CCD0BD',.32,.73,122,.00007,wear='#746959',var=.44)
    for i,(x,y,r,dz,tilt) in enumerate(positions[:N_COIN]):
        ob=lathe('money',[(0,0),(r-.00025,0),(r,.00023),(r,.00109),(r-.00024,.00131,1),
            (r-.00078,.00131),(r-.00102,.00113),(0,.00113)],[coin,silver if i in (1,2) else brass],(x,y,Z+dz),(0,tilt,0),N=36)
        face=s._obj(P+'relief',None,O,(0,0,R.uniform(-1,3)),ob,C)
        # Two raised ears of grain and the value.
        for sign in (-1,1):
            wire('stalk',brass,[(sign*r*.72*cos(t),r*.72*sin(t),.00119)
                for t in [-1.62+.13*j for j in range(21)]],.00017,face)
            for j in range(7):
                a=j*.245-.95
                wire('grain',brass,[(sign*r*k*cos(t),r*k*sin(t),.00119) for t,k in
                    [(a,.72),(a+.083,.65),(a+.185,.599)]],.00033,face)
        stroke=[(-.0018,.0025),(.0006,.004),(.0006,-.004)] if i!=2 else [
            (-.0027,.0029),(-.001,.0043),(.0017,.004),(.0024,.0022),(.0015,.0004),(-.0029,-.0039),(.0025,-.0039)]
        wire('face',silver if i==1 else brass,[(a,c,.00129) for a,c in stroke],.00054,face,res=1)
        for j in range(24):
            a=j*tau/24
            wire('knurl',brass,[(r*cos(a),r*sin(a),z) for z in (.00024,.00109)],.00015,face)
        if i<2:
            drop(x-.003,y+.004,.00243,1.09,z=Z+dz+.00141+tilt*.003)

def paper_chits():
    R=rng('paper_chits')
    paper=[mat('scrap',c,.72,0,34,.000113,stretch=(1,2,1),wear=wear,var=.31)
        for c,wear in [('#C6B983','#80703F'),('#A6BEB6','#74897C'),('#D4B29C','#87613B')]]
    ink=mat('pencil stub','#494749',.65,0,235,.00003,wear='#928668',var=.59)
    rule=mat('faded rule','#8E3D28',.77,0,97,.000026,wear='#BF9669')
    faded_blue=mat('faded ink','#506A75',.66,0,171,.000029,wear='#ABAA88')
    def animate_corner(obj,i):
        obj.shape_key_add(name='flat')
        obj.data.shape_keys.name=P+'gust'
        key=obj.shape_key_add(name='flutter')
        for v in key.data:
            x,y,z=v.co
            u=max(0,min(1,(x+y-.019)/.039)) if i==2 else .58*max(0,min(1,(x+y-.023)/.039))
            v.co.z+=u*u*.026
            v.co.x-=u*u*.009
            v.co.y-=u*u*.004
        keyed(key,'value',[(1,.08),(6,.39),(9,.23),(15,.97),(18,.57),(22,.65),(28,.22),
            (34,.44),(41,0),(49,.07),(55,.48),(61,.34),(64,.79),(71,.08),(89,.36),(97,.2),(108,.76),(118,.25),(125,.54)])
        action=obj.data.shape_keys.animation_data.action
        action.name=P+'slip in draught'
        if i==0:
            for fc in action.fcurves:
                for p in fc.keyframe_points: p.co.x+=4
                fc.update()
    layout=[(-.252,-.256,.079,.046,.287),(-.23,-.295,.067,.048,-.434),(-.145,-.343,.084,.038,.422)]
    for i,(x,y,w,h,a) in enumerate(layout[:N_CHIT]):
        ob=root('orders',(x,y,Z),a)
        # offsets in normalised paper space
        def surface(u,t,top=0):
            crease=(.00086,.00147,.00227)[i]*exp(-abs(1.8*u+(.16,-.6,.39)[i]*t+.08)*11)
            corner=.011*max(0,((-u if i==1 else u)+t-1.08))**2+.003*max(0,-t-u-1.13)**2
            if i==0: corner*=.98
            if i==1:
                corner+=.00292*min(1,max(0,(.76-u+.4*t)*1.28))
            h0=.000418+.00041*(1+sin(5.1*u+2.7*t+i))+.00017*cos(13*t-4*u)
            return u*w/2,t*h/2,h0+crease+corner+top
        v=[];f=[]
        for j in range(31):
            for k in range(21):
                u=j/15-1;t=k/10-1
                # A couple of rough short tears, including a diagonal lost corner
                if t<-.25:
                    t+=R.uniform(-.05,.05)*int(k==0)+(.68 if i==2 else .89)*max(0,(-u-.43))*(-.25-t)
                    if i==2: t+=.16*exp(-abs(u-.17)*31)*(-.25-t)
                if i==1 and t>.4 and u<-.45: t-=.72*(-u-.45)*(t-.4)
                if j==0 or j==30: u+=R.uniform(-.019,.02)
                v.append(surface(u,t))
                if j*k:
                    l=len(v)-1;f.append((l-22,l-1,l,l-21))
        chit=mesh('rice paper',v,f,paper[i],parent=ob)
        body=chit.modifiers.new('deckle','SOLIDIFY')
        body.thickness=.00029
        body.offset=-1
        # A darkened thumbprint and accumulated tea on old paper.
        attr=chit.data.attributes.new(P+'dirt','FLOAT','POINT')
        d=[]
        for vx,vy,vz in v:
            u,t=vx*2/w,vy*2/h
            stain=exp(-((u+.69-i*.62)/.32)**2-((t+.5)/.61)**2)
            tide=.32*max(0,5*(max(abs(t),abs(u))-.8))
            spot=exp(-((u+.36)/.134)**2-((t-.59)/.24)**2)
            wet=exp(-((u-.86)/.14)**2-((t-.26)/.22)**2)
            d.append(min(1,(.76*stain+tide+.64*wet+.82*spot)*(.92+.19*cos(u*32+t*26))))
        attr.data.foreach_set('value',d)
        nt=paper[i].node_tree
        att=nt.nodes.new('ShaderNodeAttribute');att.attribute_name=P+'dirt'
        mix=nt.nodes.new('ShaderNodeMixRGB')
        src=craft.principled(paper[i]).inputs['Base Color']
        nt.links.new(src.links[0].from_socket,mix.inputs[1])
        mix.inputs[2].default_value=(*s.linear('#873A0C'),1)
        nt.links.new(att.outputs['Fac'],mix.inputs[0])
        nt.links.new(mix.outputs[0],src)
        if i!=1: animate_corner(chit,i)
        # Draw worn rules and pencil tallies in groups of five, leaving the last group unfinished.
        # Follow the folds so the strokes and their shadows move with the paper.
        v=[];f=[];slots=[]
        def line(x,y,x2,y2,w,idx=0):
            n=max(3,int(hypot(x-x2,y-y2)*24))
            l=len(v)
            ax=(x2-x)*.5*layout[i][2];ay=(y2-y)*h*.5
            d=hypot(ax,ay)
            for j in range(n+1):
                u=x+(x2-x)*j/n
                t=y+(y2-y)*j/n
                for flip in (-1,1):
                    r=flip*w*R.uniform(.64,1.1)*.5
                    v.append(surface(u-2*r*ay/(d*layout[i][2]),t+2*r*ax/(d*h),.00012+.00003*idx))
                if j:
                    s0=len(v)-4; f.append((s0,s0+2,s0+3,s0+1));slots.append(idx)
        if i!=2:
            for t in (-.54,.55,.61): line(-.89,t,.95,t,.00057,1)
            line(-.67,-.74,-.67,.89,.00041,1)
            line(-.72,-.75,-.72,.90,.00032,1)
        if i==0:
            for x in (.31,.39,.54,.62,.69,.78,.84):
                line(x,.78,x+.023,.936,.00091,1)
        if i==1:
            # A faded line or two of the old ledger under the new tally.
            for y in (.78,-.79):
                line(-.76,y,.91,y+.019,.00036,2)
            line(.29,-.89,.29,.86,.00041,2)
        for j in range([3,2,2][i]):
            u=-.55+j*.443
            for l,(u1,t1,u2,t2) in enumerate([(0,.32,.32,.37),(.17,.35,.16,-.29),(.17,.06,.31,.09),(.045,.079,.055,-.3),(-.02,-.34,.36,-.29)]):
                if j==[2,1,1][i] and l>=i+2: break
                line(u+u1+R.random()*.022,t1+R.random()*.05,u+u2,t2+R.random()*.026,R.uniform(.00064,.00115))
        if i==0:
            line(-.6,-.6,.83,.43,.00077)
            for k in range(9):
                line(-.905+.053*k,.81,-.891+.053*k,.76,.00046,2)
        if i==1:
            line(.42,.36,.42,-.36,.00077,1)
            for t in (-.36,.36): line(.42,t,.82,t,.00074,1)
            line(.82,.36,.82,-.36,.0008,1)
            line(.45,-.32,.79,.31,.00115,1)
        if i==2:
            line(-.77,-.53,.56,-.41,.00071,0)
            line(.52,-.18,.63,.39,.00108,0)
            line(.64,.39,.53,.28,.00069,0)
            line(.44,-.23,.61,-.18,.00075,0)
        tally=mesh('tally and rules',v,f,ink,parent=ob)
        tally.data.materials.append(rule)
        tally.data.materials.append(faded_blue)
        tally.data.polygons.foreach_set('material_index',slots)
        if i!=1: animate_corner(tally,i)

def pencil():
    # Along +X. One short, knife-sharpened wax tally pencil.
    x,y,a=-.175,-.181,-.668
    ob=root('blue black tally',(x,y,Z+.00431),a)
    wood=mat('knife cut','#C08B51',.63,0,205,.00008,stretch=(.13,1,1),wear='#906C4B')
    wax=mat('wax','#363848',.31,.2,162)
    paint=mat('painted cedar','#536868',.38,.06,57,.00009,stretch=(.5,2,2),wear='#BB986A',coat=.18)
    sharpen(wood,paint,wax)
    aged=mat('rubbed gilt','#AA8546',.35,.51,70,.00012,wear='#8E7245')
    pen=lathe('whittled',[(0,-.055,1),(.00071,-.055,1),(.0016,-.052),
        (.0038,-.044),(.0044,-.042,2),(.0044,.041,2),(.0043,.042),
        (.0018,.042,1),(0,.042,1)],[wood,wax,paint],rot=(0,pi/2,0),parent=ob,N=6,
        warp=lambda r,z,a,j:(r,z+.0022*sin(3*a+.8) if j==4 else z))
    pen.data.polygons.foreach_set('use_smooth',[False]*len(pen.data.polygons))
    s._bevel(pen,.00015)
    for x in (.036,.033,.028):
        lathe('faded band',[(.00449,x),(.00449,x+.0012)],[aged],rot=(0,pi/2,0),parent=ob,N=6)
    for x,d in ((-.046,.0038),(-.041,.0031),(-.037,.0033)):
        wire('split',wood,[(x,0,d),(x+.005,.00015,.00388),(x+.011,-.0003,.00382)],.00018,ob)

def sharpen(wood,paint,wax):
    # Flat knife shavings, not a machined helix. Paint stays on one edge.
    R=rng('sharpen')
    for j,(x,y,l,a) in enumerate([(-.237,-.137,.018,.75),(-.245,-.148,.012,2.9),(-.217,-.091,.009,1.1)]):
        v=[];f=[];matids=[]
        for k in range(14):
            t=k/13
            w=.0031*(.27+.73*sin(pi*t)**.64)
            for i in range(6):
                u=.4*i-1
                z=.0002+.0018*u*u+.0028*max(0,2*t-1)**2+.00032*sin(15*t+j)
                v.append((l*t,w*u-.003*sin(t*pi),max(.00021,z)+R.uniform(0,.00014)))
                if k*i:
                    ix=len(v)-1
                    f.append((ix-7,ix-1,ix,ix-6))
                    matids.append(int(i==1))
        ob=mesh('shaving',v,f,wood,(x,y,Z),(0,0,a))
        ob.data.materials.append(paint)
        ob.data.polygons.foreach_set('material_index',matids)
        mod=ob.modifiers.new('thin curl','SOLIDIFY')
        mod.thickness=.00032
    for i in range(N_WAX):
        x,y=R.gauss(-.217,.009),R.gauss(-.122,.012)
        size=R.uniform(.00053,.00191)
        o=mesh('wax flake',s._cuboid(O,(size,size*.58,size*.52)),s._FACES,wax,
            (x,y,Z+.24*size),(R.uniform(-.12,.1),0,R.random()*pi),smooth=False)

def match_ash():
    R=rng('match_ash')
    ash=mat('grey ash','#887C6E',.78,0,163,.00025,wear='#403C3A')
    coal=mat('burned tip','#3E322B',.89,0,180,.00017,var=.77)
    for i in range(N_ASH):
        r=R.uniform(.00029,.0012)
        x=R.gauss(-.634,.006)
        y=R.gauss(-.292,.005)
        lathe('ash',[(0,0),(r,0),(.76*r,r*.47),(0,r*.59)],[R.choice((ash,ash,coal))],
           (x,y,Z),(0,0,R.uniform(-pi,pi)),N=6,warp=lambda r,z,a,k:(r*R.uniform(.73,1.43),z*R.uniform(.61,1.37)))
    wire('spent wood',coal,[(-.639,-.295,Z+.002),(-.635,-.293,Z+.0031),
        (-.633,-.291,Z+.0032),(-.632,-.289,Z+.003)],.00054)

def coin_scuffs():
    # Curled flecks in the drier edges of the hand wipe. Angles trail the
    # direction change at the counter edge.
    R=rng('coin_scuffs')
    bronze=wash_shader('compressed fibres','#D6A677',.69,.38,121)
    split=mat('inset','#542D1A',.47,0,94,.00006,stretch=(.37,4,2),var=.63)
    for i,(x,y,ang) in enumerate([(-.136,-.247,.27),(-.091,-.166,-1.12),(.371,-.139,1.14),
           (.386,-.077,-.53),(-.076,-.196,.44),(-.143,-.395,-.81)]):
        for j in range(3):
            d=R.uniform(.024,.043)
            tx=R.uniform(-.008,.008)
            ty=R.uniform(-.005,.005)
            pts=[(x+tx+d*cos(ang)*t,y+ty+d*sin(ang)*t+.0013*sin(5*t)) for t in [k*.1 for k in range(11)]]
            stroke('abrasion',bronze,pts,R.uniform(.00031,.00091),Z+.000109+j*.000002,.000078,.88,ang,.26,3)
            stroke('abrasion',split,[(u,v+.00029) for u,v in pts[:7]],.00023,Z+.00013+j*.000002,.00006,0,i,.44,3)

def rubber():
    # Sling off an old order bundle, aged ochre with faint stress whitening.
    m=mat('natural rubber','#AC5F3D',.51,0,141,.000084,wear='#BC916B')
    v=[];f=[];N=78
    for i in range(N):
        a=tau*i/N
        rx=.036+.0043*sin(3*a+1)+.0018*sin(a*5)
        ry=.014-.009*cos(a*2+3)+.004*sin(3*a+1)
        x=rx*cos(a);y=ry*sin(a)
        t=.84*sin(2*a)+.46*sin(3*a-.6)
        z=.00072+.0012*sin(t)**2+.0024*max(0,cos(a+.3))**8
        for r,h in ((-.00064,-.00054),(.00064,-.00054),(.00064,.00054),(-.00064,.00054)):
            dr=r*cos(t)-h*sin(t)
            v.append((x+dr*cos(a),y+dr*sin(a),z+r*sin(t)+h*cos(t)))
    for i in range(N):
        for k in range(4):
            a=i*4+k;b=((i+1)%N)*4+k
            f.append((a,b,(b//4)*4+(k+1)%4,(a//4)*4+(k+1)%4))
    ob=mesh('elastic',v,f,m,(-.299,-.155,Z),(0,0,.79))
    return ob

def stub():
    # A tear catching the light at the edge of the order slips.
    scrap=mat('paper offcut','#B49565',.82,0,104,.00014,wear='#7A5D3E')
    R=rng('stub')
    for x,y,a,l in [(-.301,-.31,.95,.017),(-.313,-.332,-.73,.008)]:
        v=[];f=[]
        for j in range(10):
            t=j/9
            for k in range(5):
                u=k/4
                z=.00026+.004*u*t*t+.0011*t*t+.00067*sin(11*t)**2
                v.append((t*l,u*l*.76*(1-t*.96)+R.uniform(-.00061,.00062),z))
                if j*k:
                    ix=len(v)-1
                    f.append((ix-6,ix-1,ix,ix-5))
        o=mesh('torn corner',v,f,scrap,(x,y,Z),(0,0,a))
        o.modifiers.new('paper edge','SOLIDIFY').thickness=.00028
        wire('pulp fibres',scrap,[(-v,-v*.4,.00033+.00033*sin(v*400)) for v in (0,.001,.0027,.0034)],.00012,o)
        if l>.01:
            # A breath across the hatch. The cut corner skitters along the
            # dry side of the sill and catches against the next wet patch.
            pos=[];rot=[]
            for f,dx,dy,dz,rx,ry,yaw in [
                  (0,-.047,-.026,0,0,0,-1.24),(8,-.047,-.026,0,0,0,-1.21),
                  (12,-.045,-.026,0,.096,-.23,-1.09),(16,-.03,-.021,.0018,.26,-.45,-.59),
                  (19,-.021,-.011,0,.08,-.07,-.19),(25,-.018,-.009,0,0,0,-.14),
                  (31,-.017,-.009,0,.16,-.18,-.11),(35,-.006,-.004,.00041,.26,-.13,.021),
                  (40,0,0,0,0,0,0),(57,0,0,0,.057,-.025,.02),(64,0,0,0,.17,-.11,.018),
                  (73,0,0,0,.02,-.005,0),(121,0,0,0,0,0,0)]:
                pos.append((f,(x+dx,y+dy,Z+dz)))
                rot.append((f,(rx,ry,a+yaw)))
            keyed(o,'location',pos)
            keyed(o,'rotation_euler',rot)



# Wet trails, grain wear and food remnants

def clear(x,y,margin=.012):
    return (b.SILL_X[0]+.04+margin<x<b.SILL_X[1]-.04-margin and
        b.SILL_Y[0]+.012+margin<y<b.SILL_Y[1]-.013-margin and
        hypot(x-X,y-Y)>b.RING_CLEAR+margin and hypot(x-PX,y-PY)>.123+margin and
        (abs(x)<b.JAMB_X[0]-margin or y<b.JAMB_Y[0]-margin) and
        not (-.61-margin<x<-.30+margin and -.249-margin<y<-.01+margin) and
        not (-.28-margin<x<-.056+margin and -.35-margin<y<-.115+margin))

def scattered(R,centres,distance=.026,margin=.012):
    # Heavier near a few centres. Reject scatter that would sit under orders
    # or inside the clear zone of the removed bowl.
    while True:
        x,y=R.choice(centres)
        x+=R.gauss(0,distance)
        y+=R.gauss(0,distance*.71)
        if clear(x,y,margin): return x,y

def beads():
    R=rng('beads')
    used=[]
    for i in range(N_BEAD):
        r=.00054+.0038*R.random()**2.44
        a=R.uniform(.65,1.81)
        while True:
            x,y=scattered(R,WET_LOCI,.033)
            if all(hypot(x-xx,y-yy)>1.5*(r+rr) for xx,yy,rr in used): break
        used.append((x,y,r))
        o=drop(x,y,r,a,R.uniform(-pi,pi))
        o.scale.z=R.uniform(.68,1.42)
        o.scale.x*=1.21
        o.scale.y=1.17
    for j in range(N_TRAIL):
        x,y,r=used[(j*7)%len(used)]
        length=R.uniform(.011,.057)
        a=R.uniform(-.92,.92)
        if hypot(x+length*cos(a)-X,y+length*sin(a)-Y)<b.RING_CLEAR+.011: a+=pi
        pts=[(x+cos(a)*length*t,y+sin(a)*length*t+.002*sin(t*3.1)) for t in [i/15 for i in range(16)]]
        stroke('drag',DAMP,pts,r*1.13+.0015,Z+.000016+j*.000002,.000032,.78,j,.41)
        stroke('dragged glaze',WATER,pts[:R.randint(7,16)],r*.52,Z+.000063,.00027,phase=j*.4,bumpy=.49)

def sauce_dots():
    R=rng('sauce_dots')
    soy=mat('dried soy','#4C1D0D',.28,.03,141,.00005,coat=.53,var=.81)
    centres=[(-.939,.02),(.087,-.078),(.402,-.19),(-.286,-.45),(-.279,.102),(.97,.048)]
    for i in range(N_SAUCE):
        x,y=scattered(R,centres,.023)
        r=R.uniform(.00125,.0047)
        o=drop(x,y,r,R.uniform(.75,1.48),R.uniform(-pi,pi),m=soy)
        o.scale.z=.23
        for j in range(i%3):
            z=R.uniform(-pi,pi)
            drop(x+cos(z)*r*2,y+sin(z)*r*2,r*.26,m=soy).scale.z=.3

def wear():
    R=rng('wear')
    hot=wash_shader('dark halo','#301911',.94,.49)
    oils=wash_shader('hand oil','#58301E',.79,.13)
    chip=mat('exposed wood','#CE9869',.55,0,85,.00016,stretch=(.45,4,4),wear='#996A42',var=.56)
    scar=mat('deep cut','#462C1E',.54,0,185,.00012,stretch=(.39,3,3),var=.69)
    for i in range(N_NICK):
        x=R.uniform(-1.36,1.41)
        side=R.choice((0,0,1))
        y=b.SILL_Y[side]+(1 if side==0 else -1)*R.uniform(.012,.045)
        l=R.uniform(.008,.034)
        w=R.uniform(.00032,.00138)
        pts=[(x+l*k/9,y+.00039*sin(k*.63)+.00023*k) for k in range(10)]
        stroke('knife nick',scar,pts,w,Z+.000057,.00009,phase=i*.9,columns=3)
        stroke('split edge',chip,[(u,v-w*.59) for u,v in pts[:8]],w*.51,Z+.000084,.000065,phase=i,columns=3)
    for i in range(N_WEAR):
        x,y=scattered(R,[(-.921,.047),(-.55,-.393),(-.287,.077),(.046,.084),(.46,.11),(.762,-.34),(.89,.117)],.107,.041)
        l=R.uniform(.019,.123)
        pts=[(x+l*k/16,y+.00034*sin(k*.61)+.00036*k) for k in range(17)]
        stroke('rubbed through',hot if i%3 else oils,pts,R.uniform(.002,.018),Z+.000014+i*.000001,.000028,.73,i,.44)
    for j in range(N_SCORCH):
        cx,cy,angle=[(-.717,-.027,1.42),(.987,-.179,2.38),(.971,-.175,2.34),(-.193,.008,.92),(.524,-.127,3.17)][j]
        span=R.uniform(.63,1.97)
        r=R.uniform(.077,.126)
        pts=[(x,y) for x,y,z in arc_points(r,0,40,angle,span,cx,cy)]
        stroke('char crescent',hot,pts,.0105,Z+.000039+j*.000002,.00004,.78,j,.46)
        stroke('scorched fibres',hot,pts[:26],.0037,Z+.000064+j*.000002,.00004,.71,j,.25)
    for j in range(N_PRINT):
        x,y=scattered(R,[(.082,-.079),(.327,-.104),(-.044,-.391),(.425,-.361),(-.724,.03)],.048,.046)
        a=R.uniform(-2.45,-.4)
        l=R.uniform(.026,.052)
        pts=[(x+l*cos(a)*u,y+l*sin(a)*u+.003*sin(u*3.14)) for u in [i/14 for i in range(15)]]
        stroke('thumb',oils,pts,.0146,Z+.000031+.0000013*j,.000068,.92,phase=j*.72)
        for k in range(4):
            stroke('finger ridges',oils,[(u-.005+.002*k,v) for u,v in pts],.00083,Z+.00008+.000002*k,.000067,.58,j*.4,columns=3)

def abrasion():
    R=rng('abrasion')
    sap=wash_shader('old scar','#D1A267',.67,.49,180)
    dark=mat('knife splits','#442C20',.61,0,83,.00021,wear='#825631')
    # Offset edge of the fibres exposed by long, stuttering knife and coin scrapes.
    loci=[(-.794,-.376),(-.122,-.429),(.175,.134),(.228,-.025),(.505,-.222),(.688,-.167),
        (-.68,.137),(-.615,-.218),(.857,-.256),(-.346,-.311)]
    for j in range(N_ABRADE):
        x,y=scattered(R,loci,.034,.022)
        a=R.gauss(.09,.19) if j%5 else R.gauss(-.15,1)
        l=R.uniform(.013,.112)
        x-=.5*cos(a)*l;y-=.5*sin(a)*l
        if not (clear(x,y,.008) and clear(x+l*cos(a),y+l*sin(a),.008)): continue
        w=R.uniform(.00033,.0011)
        pts=[(x+t*l*cos(a),y+t*l*sin(a)+.00017*sin(t*6+j)) for t in [k/10 for k in range(11)]]
        stroke('abrasion',sap,pts,w*1.36,Z+.000048+(j%5)*.000003,.00005,.98,j,.33,3)
        if j%3!=1:
            k=R.uniform(.32,.69)
            stroke('abrasion',dark,[(a,b+w*.39) for a,b in pts[:R.randint(5,11)]],w*k,
                   Z+.000069+(j%5)*.000002,.00005,0,j,.12,3)

def slicks():
    # More than a single passing of the rag. Spread out behind the mark and
    # gather into broken, specular wet edges at the ends of the strokes.
    stain=wash_shader('wash water','#4D2E20',.66,.192,38)
    chalk=wash_shader('flour drag','#D6AD70',.46,.68,117)
    R=rng('slicks')
    for i,(x,y,length,angle,w) in enumerate([
            (-.527,-.276,.184,.067,.031),(-.083,-.127,.175,.398,.021),
            (-.737,.067,.206,.043,.039),(.056,.085,.183,-.292,.046),(.329,-.109,.135,.145,.031),
            (.722,-.258,.215,.047,.044),(.515,.075,.186,-.435,.057),(.821,-.006,.169,.01,.029)]):
        centre=[]
        for u in range(29):
            t=u/28
            centre.append((x+t*length*cos(angle),y+t*length*sin(angle)+.014*sin(3*t+.67*i)))
        stroke('spill',stain,centre,w,Z+.000066+i*.000001,.00011,.91,i,.35)
        for j in range(3):
            side=R.choice((-1,1))*R.uniform(.58,1.16)
            pts=[(a,c+w*side+.00151*sin(k*.26+i)) for k,(a,c) in enumerate(centre)]
            stroke('abrasion',stain,pts[:R.randint(17,29)],.0026,Z+.000101+j*.000004,.00013,.83,i+j,.38,3)
        k=R.randint(1,8)
        edge=[(a,c+w*.54+.001*sin(j*.55)) for j,(a,c) in enumerate(centre[k:k+11])]
        stroke('spill',WATER,edge,.00171,Z+.000194,.00062,0,i,.35)
        ex,ey=edge[-1]
        drop(ex,ey,.0031,2.05,angle,z=Z+.00008)
        for j in range(13):
            r=R.uniform(.00046,.0017)
            dx=R.gauss(.006,.018)
            dy=R.gauss(.001,.005)
            if clear(ex+dx,ey+dy,.005):
                o=lathe('minute spray',[(0,0),(r,.00009),(.7*r,r*.42),(0,r*.55)],
                    [BEAD],(ex+dx,ey+dy,Z+.000014),(0,0,angle+.2),N=8)
                o.scale.x=R.uniform(1.1,2.37)
    # Wipe-flour caught in shallow shear marks.
    for x,y,a in ((.457,.049,.222),(.075,.078,-.12),(.337,-.36,-.14),(-.051,-.251,.39),(-.327,.026,-.37)):
        for j in range(6):
            w=R.uniform(.002,.012)
            d=R.uniform(-.026,.018)
            l=R.uniform(.023,.082)
            pts=[(x+l*t,y+d+l*a*t+.001*cos(t*4)) for t in [k/12 for k in range(13)]]
            if not all(clear(p[0],p[1],.009) for p in pts): continue
            stroke('grain dust',chalk,pts,w,Z+.000031+j*.000001,.00005,.34 if j else .58,j,.38)

def onions():
    R=rng('onions')
    green=mat('scallion','#66913B',.37,0,84,.000048,stretch=(1.5,1.5,.3),var=.53,coat=.41)
    deep=mat('tip','#386638',.31,0,134,.000051,var=.53,coat=.39)
    inside=mat('pale cut','#CEE79C',.36,0,146,.000056,var=.51,coat=.31)
    light=mat('fresh cut',s.SHOOT,.35,0,89,.000034,var=.56,coat=.39)
    rib=mat('onion rib','#9EBA56',.41)
    for m in (green,deep,inside,light):
        # Short transmission path for the paler, newly exposed core of each cut.
        bs=craft.principled(m)
        bs.inputs['Subsurface Weight'].default_value=.17
        bs.inputs['Subsurface Scale'].default_value=.0006
        craft._shadow_through(m.node_tree,bs,(.58,.75,.27),.49)
    centres=[(-.012,-.234),(.305,-.102),(-.236,.036),(.357,-.349),(-.028,-.414),(.888,-.28),(-.938,.086)]
    for j in range(N_ONION):
        x,y=scattered(R,centres,.018)
        h=R.uniform(.0025,.0078)
        r=R.uniform(.0032,.0062)
        if j%4!=2:
            def skew(rr,z,a,k):
                q=rr*(1+.097*sin(a*2+1.42*j)+.046*sin(a*5+j/2)+.018*cos(a*3))
                return q,z*(1+.27*sin(a+.53*j)+.076*sin(4*a+1)+.023*cos(a*6))
            m=R.choice((green,light,deep))
            angle=R.random()*tau
            if -.09<x<.03 and y<-.38:
                y+=.019*sin(56*x)
                x-=.008
            ring=lathe('onion',[(r*.92,0),(r,.2*h),(.99*r,.88*h),(.968*r,h,1),
                ((.6+.035*(j%6))*r,h,1),(.64*r,.89*h,2),(.62*r,.64*h,2),(.66*r,.00016,1),(.92*r,0)],
                [m,inside,light],(x,y,Z),(0,0,angle),N=23,warp=skew)
            ring.scale.x=R.uniform(.72,1.46)
            if j in (3,7,11):
                ring.rotation_euler.x=(1.551 if j==11 else 1.59)
                low=min((ring.matrix_basis@v.co).z for v in ring.data.vertices)
                ring.location.z+=Z-low-.000063
            elif j%3==0:
                ring.scale.y=.54
            # Narrow lighter cell edges where the outer skin has split.
            if j%2==1:
                for k in range(2):
                    a=1.22*j+3.16*k
                    rr,ht=skew(r,h,a,2)
                    wire('split skin',rib,[(rr*cos(a+t*.042),rr*sin(a+t*.042),ht*t)
                        for t in (.12,.35,.64,.95)],.00012,ring)
        else:
            v=[];f=[]
            length=R.uniform(.017,.042)
            for i in range(17):
                t=i/16
                for k in range(7):
                    u=k/3-1
                    v.append((t*length,(1-t**4)*r*u+.44*r*sin(t*6),.00011+.0018*u*u+.008*t**2+.0012*(1+sin(t*9))))
                    if i*k:
                        ix=len(v)-1;f.append((ix-8,ix-1,ix,ix-7))
            tip=mesh('shaved tip',v,f,(deep,green,light)[j%3],(x,y,Z+.00046-min(p[2] for p in v)),(0,0,R.random()*tau))
            tip.data.materials.append(light)
            so=tip.modifiers.new('cut edge','SOLIDIFY')
            so.thickness=.00045
            so.material_offset_rim=1
            for k in (1,5):
                wire('leaf rib',rib,[(x,y,z+.000056) for x,y,z in v[k::7]],.00014,tip)

            # Domes held between the two veins catch a wet glint. Place the
            # wider one towards the cut base where the leaf is flatter.
            for i,rr in [(6,.00132),(8,.00063),(10,.00047)]:
                c=Vector(v[i*7+3])
                u=Vector(v[i*7+4])-Vector(v[i*7+2])
                fwd=Vector(v[(i+1)*7+3])-Vector(v[(i-1)*7+3])
                normal=fwd.cross(u).normalized()
                o=lathe('leaf dew',[(0,0),(rr,.00001),(.86*rr,.37*rr),(.61*rr,.63*rr),(0,.78*rr)],
                    [BEAD],c-normal*.00009,normal.to_track_quat('Z','Y').to_euler(),tip,N=10)
                o.scale.x=1.29

def dough():
    R=rng('dough')
    crumb=mat('fresh wheat','#D8C490',.62,0,168,.00022,wear='#BB965B',var=.36)
    pale=mat('floured edges','#EFE0BF',.72,0,233,.00022,wear='#CAAC79')
    for m in (crumb,pale):
        bs=craft.principled(m)
        bs.inputs['Subsurface Weight'].default_value=.28
        bs.inputs['Subsurface Scale'].default_value=.00058
    for j in range(N_DOUGH):
        x,y=scattered(R,[(-.014,-.226),(.266,.002),(.412,-.389),(.75,.085),(.865,-.3),(-.287,.044)],.035)
        r=R.uniform(.001,.0049)
        if j%4!=0:
            o=lathe('ragged dough',[(0,0),(.86*r,0),(r,.38*r),(.63*r,.69*r,1),(.31*r,.82*r,1),(0,.68*r)],
                [crumb,pale],(x,y,Z),(0,0,R.uniform(-pi,pi)),N=10,
                warp=lambda rad,z,a,i:(rad*R.uniform(.63,1.26),z*R.uniform(.71,1.3)))
            o.scale.x=R.uniform(.95,2.49)
        else:
            v=[];f=[]
            for i in range(11):
                u=i/10
                for k in range(5):
                    t=k*.5-1
                    w=(.8+.49*sin(9*u))*R.uniform(.78,1.04)
                    v.append(((u-.5)*r*(3.25+j*.15),t*r*w+.62*r*sin(4*u+j),.00058+r*(.46*t*t+(.5+.035*j)*u**4+.25*sin(t*3+u*8+j)**2)))
                    if i*k:
                        ix=len(v)-1; f.append((ix-6,ix-1,ix,ix-5))
            o=mesh('flour curl',v,f,pale,(x,y,Z),(0,0,R.uniform(-pi,pi)))
            o.rotation_euler.z+=.076*j
            o.scale.x=.82+.24*sin(j*.91)
            o.data.materials.append(crumb)
            so=o.modifiers.new('skin','SOLIDIFY')
            so.thickness=.00065
            so.material_offset_rim=1

def salt():
    R=rng('salt')
    m=mat('salt','#E7DBC6',.34,0,430,.00014,coat=.31,var=.58)
    craft.principled(m).inputs['Transmission Weight'].default_value=.32
    v=[];f=[]
    for _ in range(N_SALT):
        x,y=scattered(R,[(.42,-.304),(-.033,-.307),(-.196,-.089),(.253,-.118),
               (-.318,.037),(.877,-.143),(-.88,.061)],.043)
        for i in range(R.randint(4,15)):
            r=R.uniform(.00028,.00144)
            a=R.uniform(0,tau)
            dx=R.gauss(0,.0048);dy=R.gauss(0,.0048)
            n=len(v)
            for u,w,z in s._cuboid((0,0,r*.4),(r,r*.92,r*.8)):
                v.append((x+dx+u*cos(a)-w*sin(a),y+dy+w*cos(a)+u*sin(a),Z+z*R.uniform(.49,1.27)))
            f.extend(tuple(i+n for i in face) for face in s._FACES)
    mesh('salt spill',v,f,m,smooth=False)

def dust():
    R=rng('dust')
    ivory=mat('salt dust','#C6A670',.69)
    crisp=mat('chilli','#A23912',.47,0,220,.00038,coat=.28)
    speck=mat('pepper','#42321B',.55)
    centres=[(-.715,-.242),(-.988,.07),(-.349,.082),(-.008,-.31),(.389,-.356),
        (.334,-.111),(.163,.064),(.916,-.322),(.713,.069),(-.031,-.198),(-.401,-.271)]
    v=[];f=[];ids=[]
    for i in range(N_SPECK):
        x,y=scattered(R,centres,.029,.005)
        r=R.uniform(.00018,.00084)
        m=R.choice((0,0,0,1,2,2))
        if m==1: r*=1.96
        t=R.random()*pi
        k=len(v)
        for j in range(4):
            a=t+pi*.5*j
            v.append((x+r*cos(a),y+r*R.uniform(.5,1.09)*sin(a),Z+.00004))
        v.append((x+.1*r,y-.2*r,Z+r*R.uniform(.5,1.26)))
        for j in range(4):
            f.append((k+j,k+(j+1)%4,k+4))
            ids.append(m)
    ob=mesh('kitchen grit',v,f,ivory,smooth=False)
    for m in (crisp,speck): ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',ids)


def tally_pad():
    # Hand sewn bundle of used orders. Slots in the dark cover, the tobacco
    # coloured backing and the split red thread all follow the binding edge.
    ob=root('tied day book',(-.422,-.328,Z),.11)
    R=random.Random(3387)
    kraft=mat('recycled card','#8A5334',.72,0,58,.00026,wear='#543324')
    pulp=mat('pulp block','#B39767',.79,0,91,.00013,stretch=(.32,.71,5),wear='#755139')
    buff=mat('foxed paper','#C9AB78',.78,0,48,.00014,stretch=(.51,1,4),wear='#8B5535')
    leaf=mat('outer leaf','#CBB88B',.68,0,43,.000091,stretch=(.61,1,1),wear='#AA783B',var=.39)
    knot=mat('red braid','#882A1D',.64,0,117,.00018,wear='#AF5832')
    rub=mat('ink rub','#372E2F',.71,0,100,.00007,wear='#82634B')
    rule=mat('carmine ledger','#9C3B27',.69,0,61,.00008,wear='#B38463')
    hole=mat('pierced pulp','#472718',.91)
    box('back cover',kraft,(0,0,.00062),(.097,.061,.0013),.00049,ob)
    for i in range(7):
        box('old sheets',pulp if i%2==0 else buff,(R.uniform(-.0009,.0012),R.uniform(-.00071,.00117),.0018+.0011*i),
            (.093+R.uniform(-.0013,.0011),.058,.00121),.00021,ob,R.uniform(-.026,.032))
    # All coordinates for the page are in mm, origin at centre.
    def page(x,y):
        q=max(0,(x-y-37)/36)
        z=9.25+.26*sin(.14*x+.06*y)+.12*sin(.38*x+.31*y)+q**2*6.8
        return (.001*x,.001*y,z*.001)
    v=[];f=[];d=[]
    for i in range(18):
        for j in range(12):
            x=-47+94*i/17+R.uniform(-.35,.35)
            y=-29+58*j/11+R.uniform(-.37,.37)
            v.append(page(x,y))
            d.append(min(.89,.7*exp(-((x-42)/9)**2-((y+18)/12)**2)+.46*exp(-((x+37)/6)**2)))
            if i*j:
                l=len(v)-1; f.append((l-13,l-1,l,l-12))
    cover=mesh('lifted page',v,f,leaf,parent=ob)
    cover.modifiers.new('edge','SOLIDIFY').thickness=.00036
    cover.data.attributes.new(P+'tide','FLOAT','POINT').data.foreach_set('value',d)
    nt=leaf.node_tree
    att=nt.nodes.new('ShaderNodeAttribute');att.attribute_name=P+'tide'
    src=craft.principled(leaf).inputs['Base Color']
    nt.links.new(craft._mix_color(nt,att.outputs['Fac'],src.links[0].from_socket,s.linear('#704124')),src)
    # Rolled rules, a running account and crossed payments on the top.
    v=[];f=[];ids=[]
    def pen(x,y,u,w,thick=.45,ink=0):
        dist=hypot(u-x,w-y)
        count=max(2,int(dist/3))
        for i in range(count+1):
            t=i/count
            half=thick*R.uniform(.36,.64)
            for sign in (-1,1):
                a=x+t*(u-x)-sign*half*(w-y)/dist
                b=y+t*(w-y)+sign*half*(u-x)/dist
                vx,vy,vz=page(a,b)
                v.append((vx,vy,vz+.00026+ink*.00004))
            if i:
                l=len(v)-1
                f.append((l-3,l-1,l,l-2));ids.append(ink)
    for x in (-30,-28,-13,17,20,39): pen(x,-25,x,26,.51)
    for y in (-24,-12,0,12,23,25): pen(-32,y,39,y,.47)
    for row in range(3):
        y=17-11.9*row
        for col in range([2,1,2][row]):
            x=-10+12*col
            for i,(a,b,c,d) in enumerate([(0,3,8,4),(4,4,3,-3),(4,1,7,2),(1,0,.6,-3),(-1,-4,8,-3)]):
                if i>=([4,3,2][row] if col==1 else 5): break
                pen(x+a+R.uniform(-.6,.6),y+b,x+c,y+d+R.uniform(-.6,.6),.82,1)
        for x in (-24,26):
            # A different amount in each column.
            if row==0 and x<0 or row==2 and x>0:
                for ax,ay,bx,by in [(0,2,2,4),(2,4,5,3.6),(5,3.6,4,.8),(4,.8,-1,-4),(-1,-4,5,-3.3)]:
                    pen(x+ax,y+ay,x+bx,y+by,.91,1)
            elif row==0 or row==1 and x<0:
                pen(x,y+2,x+3,y+4,.82,1)
                pen(x+3,y+4,x+2,y-4,1.01,1)
                pen(x+1,y-4,x+5,y-3,.85,1)
            else:
                pen(x-1,y-1,x+6,y+.8,.8,1)
    pen(-25,1,31,22,1.14,1)
    pen(-22,-2,34,20,.52,1)
    writing=mesh('settled accounts',v,f,rule,parent=ob)
    writing.data.materials.append(rub)
    writing.data.polygons.foreach_set('material_index',ids)
    for obj in (cover,writing):
        obj.shape_key_add(name='relaxed')
        obj.data.shape_keys.name=P+'turned edge'
        k=obj.shape_key_add(name='lift')
        for p in k.data:
            q=max(0,(p.co.x-p.co.y-.025)/.052)
            p.co.z+=.013*q*q
            p.co.x-=.0048*q*q
            p.co.y+=.0042*q*q
        keyed(k,'value',[(1,.17),(7,.31),(12,.19),(16,.91),(21,.32),(24,.6),(28,.18),
             (38,.05),(48,.11),(61,.45),(65,.29),(70,.73),(75,.08),(88,.27),(110,.65),(120,.12)])
        obj.data.shape_keys.animation_data.action.name=P+'ledger breathing'
    for i,y in enumerate((-.0188,.0155)):
        x=-.039+.0003*i
        for j in range(2):
            u=y+.0021*j
            lathe('binding hole',[(0,0),(.00138,0),(.00136,.00014),(0,.00016)],[hole],(x,u,.00949),parent=ob,N=10)
            pts=[(x,u,.0088),(x-.0006,u,.0104),(x-.005,u+.0004,.0106),(-.048,u+.0005,.0098),
                 (-.049,u+.0005,.0076),(-.0491,u,.0011),(-.047,u,.00034)]
            wire('cotton tie',knot,pts,.00072,ob,res=1)
        if i: wire('backstitch',knot,[(x+.00048,.0155,.0097),(-.039,.014,.0107),(-.0397,-.009,.0101),(-.039,-.018,.01067),(-.039,-.0188,.0093)],.00065,ob)
    for i in range(3):
        wire('tied ends',knot,[(-.044,.015,.011),(-.043,.021,.012),
            (-.045-.001*i,.027,.013+.001*i),(-.047+.003*i,.039-.002*i,.009)],.00045,ob)

def closing_service():
    # A cold mouthful of tea left on the keeper's side of the tally book.
    # Tall straight sides distinguish this piece from the missing serving.
    ob=root('tea and dregs',(-.575,-.317,Z),-.372)
    clay=mat('stoneware','#95694D',.66,0,91,.00027,wear='#543A2E')
    glaze=mat('iron slip','#385454',.213,0,43,.00009,stretch=(1.1,1.3,.35),var=.66,wear='#443428',coat=.58)
    cream=mat('ash glaze','#C9C398',.258,0,117,.000082,wear='#AA8867',coat=.47)
    line=mat('tea scale','#8B562C',.45,0,57,.0001,wear='#B08559')
    tea=mat('tea heel','#6B3110',.105,0,coat=.72)
    craft.principled(tea).inputs['Transmission Weight'].default_value=.18
    def thrown(r,z,a,k):
        notch=exp(-44*(1-cos(a-1.42)))*.00265
        if k in (8,9,10,11): z-=notch
        return r*(1+.009*sin(a*4+z*27)+.005*cos(a*8)),z+.00037*sin(3*a+.31)*(z>.006)
    cup=lathe('tea beaker',[(0,.003),(.014,.003),(.015,.0002),(.018,0),(.019,.001),(.019,.004,1),
        (.022,.009,1),(.0255,.047,1),(.0267,.061,1),(.0265,.063,2),(.0252,.0637,2),
        (.0237,.063,2),(.0232,.061,2),(.0227,.048,3),(.0226,.046,2),(.0216,.035,2),
        (.019,.014,2),(.014,.009,2),(0,.008)],[clay,glaze,cream,line],parent=ob,N=36,warp=thrown)
    for f in cup.data.polygons:
        if .056<f.center.z and f.center.y>.022 and abs(f.center.x-.004)<.0039: f.material_index=0
    for j,z in enumerate((.012,.014,.051)):
        r=(.02235,.0225,.026)[j]
        wire('thrown band',cream if j==1 else clay,[(r*cos(a),r*sin(a),z+.00042*sin(4*a+.9))
            for a in [t*tau/36 for t in range(36)]],.00047 if j else .00094,ob,loop=True)
    lathe('last sip',[(0,.009),(.0192,.015),(.0207,.028),(.0202,.029),(.018,.0275),(0,.0275)],[tea],parent=ob,N=24)
    # Dark glaze nicked by the basin. Let thin streams of tea dry
    # down the tapered side below it, and leave a tide on the inside.
    for i in range(3):
        wire('tea dribble',line,[((.0266-.0016*t)*cos(a),(.0266-.0016*t)*sin(a),.061-t*(.012+i*.002))
            for t in (0,.16,.29,.47,.61,.94) for a in [-1.93+i*.079+.018*sin(t*6)]],.00063,ob)
    for a,length,z in [(-1.66,.27,.062),(-.66,.144,.046),(-2.63,.36,.009),(-1.1,.27,.0098)]:
        rr=.0265 if z>.05 else .0254 if z>.02 else .022
        wire('slip loss',clay,[(rr*cos(a+length*t),rr*sin(a+length*t),z+.00043*sin(11*t))
            for t in [k/9 for k in range(10)]],.00068,ob)
    for j in range(2):
        wire('old tea',line,[(.02243*cos(a),.02243*sin(a),.045+.0014*cos(3*a+j))
            for a in [.58+j+.053*i for i in range(17)]],.00056,ob)
    # Chopstick tips once put down on the same wet patch. One leans on
    # the other at the crossing. The lower stick lies flat along its taper.
    wood=mat('used cane','#AF7741',.42,0,108,.000075,stretch=(2,2,.13),wear='#835A2B',var=.55)
    dark=mat('patinated cane','#603828',.39,0,86,.00016,stretch=(3,3,.21),wear='#9D6C48',coat=.21)
    dip=mat('broth at tips','#71361D',.24,0,93,.00009,stretch=(1,1,.3),coat=.53)
    red=mat('old red shellac','#8E3324',.36,0,91,.000076,wear='#B77C48',coat=.31)
    for i,(x,y,a) in enumerate([(-.779,-.371,-.12),(-.746,-.366,.324)]):
        o=lathe('crossed cane',[(0,-.116,1),(.0035,-.116,1),(.0041,-.115,1),(.0041,-.09,2),
            (.004,-.086,1),(.004,-.084,2),(.004,-.082),(.0036,-.041),(.0028,.043),
            (.00237,.078,3),(.00198,.11,3),(.00127,.111,3),(0,.111)],
            [wood if i else dark,dark,red,dip],(x,y,Z+(.00789 if i else .00321)),
            (0,pi/2+(.053 if i else .0067),a),N=12,
            warp=lambda r,z,a,j:(r*(1+.059*cos(4*a)*int(j<8)),z+.003*sin(a*3+.6)*int(j==9)))
    # Uneven wet contact under the chopsticks and the tea beaker.
    wash=wash_shader('tea spill','#4A1D0C',.8,.18)
    for x,y,l,w,tangent in [(-.609,-.327,.069,.016,.11),(-.596,-.34,.058,.0061,-.06),
                     (-.688,-.39,.041,.0051,.13),(-.671,-.345,.036,.0077,.33)]:
        pts=[(x+l*t,y+t*l*tangent+.003*sin(5*t)) for t in [u/16 for u in range(17)]]
        stroke('spill',wash,pts,w,Z+.000057,.000076,.86,x*11,.28,5)
    for j,(x,y,r) in enumerate([(-.643,-.338,.0042),(-.638,-.346,.00136),(-.666,-.389,.0039),
              (-.672,-.39,.0017),(-.652,-.351,.00191),(-.66,-.377,.00218)]):
        o=drop(x,y,r,1.39,.22,m=dip)
        o.scale.z=.4
    spilled_picks(wood,red,clay)

def spilled_picks(wood,red,clay):
    # Open tube, rolled tin bands, a split and nine picks in a loose fan.
    ob=root('fallen pick case',(.452,.035,Z),-2.696)
    bamboo=mat('burnished bamboo','#A56F36',.412,0,115,.00017,stretch=(1.4,1.3,.11),wear='#6E4022',coat=.32)
    cane=mat('soft ends','#E0C389',.56,0,87,.000095,stretch=(1,1,.17),wear='#947353')
    brass=mat('repair strip','#B5965B',.46,.76,68,.00012,wear='#54382D')
    case=lathe('split tube',[(0,0,3),(.014,0,3),(.016,.001),(.016,.005,1),(.016,.008),
        (.016,.047,1),(.016,.051),(.0159,.057,2),(.0157,.058,2),(.0127,.058,2),(.0124,.057),
        (.0122,.006),(.011,.004),(0,.004)],[bamboo,red,cane,clay],(0,0,.0163),(0,pi/2,0),ob,N=30)
    # Scuffs run from the rim, a broken hairline runs along the cane.
    for j in range(7):
        wire('ferrule scratches',clay if j%2 else cane,
            [(.01616*cos(a),.01616*sin(a),.002+.031*(.5+.5*cos(j*2.2))+.019*t)
             for t in (0,.14,.31,.68,.91) for a in [2.16+.382*j+.041*sin(t*4+j)]],.00032+.00015*cos(j),case)
    for k,x in enumerate((.002,.004,.052,.056)):
        wire('rolled ferrule',brass,arc_points(.01615,x,24)[:-1],.00046,case,loop=True)
    wire('bamboo split',clay,[(.01605*cos(-2.81+t*.06),.01605*sin(-2.81+t*.06),.024+.033*t)
        for t in (0,.13,.48,.72,1)],.00048,case)
    # Lay picks from the lowest up. Fit a straight shaft tangent to the
    # counter, tube and previously settled shafts by minimizing the height
    # of its centre over possible slopes. Bake the resulting transforms.
    support=[]
    picks=[(.064,.004,.124),(.076,-.002,-.139),(.092,.004,.31),
             (.097,-.01,-.4),(.104,-.003,.05),(.109,.021,.46),(.128,-.025,-.21),
             (.136,.027,1.17),(.17,.014,-.22)]
    for i in (6,4,8,3,5,2,7,1,0):
        x,y,angle=picks[i]
        r=.00103-.000045*(i%4)
        span=[(j*.0008,r*min(1,(39-j)/14)) for j in range(-39,40)]
        contact=[]
        for t,rad in span:
            u=x+t*cos(angle)
            v=y+t*sin(angle)
            floor=rad
            if u<.058:
                floor=.0163-sqrt(max(0,(.01229-rad)**2-v*v))
            for xx,yy,zz,rr in support:
                overlap=(rr+rad)**2-(xx-u)**2-(yy-v)**2
                if overlap>0: floor=max(floor,zz+sqrt(overlap))
            contact.append((t,floor))
        z,slope=min((max(h+t*c for t,h in contact),c) for c in [j*.002 for j in range(-140,141)])
        tilt=atan(slope)
        for t,rad in span:
            support.append((x+t*cos(angle)*cos(tilt),y+t*sin(angle)*cos(tilt),z-t*sin(tilt),rad))
        p=lathe('spilt pick',[(0,-.032),(.83*r,-.031),(r,-.028),(r,.02),(.71*r,.026),(0,.031)],
             [cane if i!=4 else wood],(x,y,z-.000038),(0,pi/2+tilt,angle),ob,N=7)
    cap=lathe('cast off cap',[(0,0),(.016,0),(.017,.001),(.017,.007,1),(.0167,.008,1),
        (.0154,.008),(.015,.005),(.015,.002),(0,.002)],[red,brass],(.031,-.049,.00014),parent=ob,N=24)
    wire('lid lip',brass,arc_points(.0165,.0027,22)[:-1],.00054,cap,loop=True)

def leftovers():
    # Clumps pushed to three edges of the wet lane. Small shards of dried
    # pepper, the loose seeds and kernels stick together in chili oil.
    R=random.Random(437571)
    flake=mat('chili skin','#8C2112',.38,0,195,.00017,wear='#461809',coat=.43,var=.68)
    burnt=mat('fried garlic','#A5692B',.41,0,179,.00015,wear='#62320C',coat=.29)
    seed=mat('pepper seed','#D6A152',.42,0,203,.00016,wear='#BBB058',coat=.32)
    kernel=mat('rice end','#D7C69B',.42,0,191,.000086,var=.46,coat=.22)
    oil=wash_shader('chili oil wipe','#61210B',.87,.184)
    shard=mat('red chili edge','#BE4619',.32,0,113,.00016,var=.44,coat=.51)
    for i,(x,y,a) in enumerate([(-.051,-.406,.77),(.466,-.336,2.41),(.327,-.126,-.89)]):
        pts=[(x+.039*t*cos(a),y+.039*t*sin(a)+.004*sin(t*3)) for t in [j/14 for j in range(15)]]
        stroke('spill',oil,pts,.011,Z+.000112,.00014,.87,i,.39,5)
        for j in range((26,14,26)[i]):
            u=x+.008*cos(a)+R.gauss(0,(.015,.025,.021)[i])
            w=y+.008*sin(a)+R.gauss(0,.012)
            if not clear(u,w,.006): u,w=x-.002*j/22,y-.006*sin(j)
            r=R.uniform(.0009,.00201)
            angle=R.uniform(0,tau)
            if j<5:
                r*=1.61
                # torn and blistered shell
                v=[];f=[]
                for k in range(6):
                    t=k*.2
                    for l in range(3):
                        s=l-1
                        v.append((r*3.25*t,r*s*R.uniform(.59,1.18),.00036+r*(.4*s*s+.64*t*t+.13*sin(t*10+s)**2)))
                        if k*l:
                            n=len(v)-1;f.append((n-4,n-1,n,n-3))
                o=mesh('pepper shard',v,f,flake if j%3 else burnt,(u,w,Z),(0,0,angle))
                o.data.materials.append(shard)
                so=o.modifiers.new('torn skin','SOLIDIFY')
                so.thickness=.00037
                so.material_offset_rim=1
            else:
                o=lathe('crumbed spice',[(0,0),(r,.00022),(.82*r,.59*r),(0,.82*r)],
                    [kernel if j<10 else seed if j%3 else burnt],(u,w,Z),(0,0,angle),N=7,
                    warp=lambda rad,z,a,k:(rad*(1+.18*sin(3*a+j)),z))
                o.scale.x=2.31 if j<10 else .86
                o.scale.y=.7 if j<10 else 1.06
                if j>=10: o.scale.z=.58

    # Two torn spring-onion leaves and one long split end. Part of the outer
    # membrane rises while the wet cut end stays stuck in the wash water.
    skin=mat('pea leaf','#62882A',.39,0,121,.000058,stretch=(.14,1,1),wear='#446421',coat=.39,var=.46)
    rib=mat('leaf inner','#B4CA62',.47,0,132,.000049,stretch=(.14,1,1),var=.46)
    for i,(x,y,a,L) in enumerate([(-.063,-.392,-2.01,.029),(.458,-.339,.21,.045),(.349,-.119,-1.0,.054)]):
        v=[];f=[];ids=[]
        for k in range(18):
            t=k/17
            for j in range(5):
                u=.5*j-1
                width=(.0034+.00063*i)*(1-.89*t**4)
                v.append((t*L-.012*t**3+.00087*u,
                    u*width+.011*sin(4*t+i)+.014*t,
                    .00053+.0025*u*u+.0013*(1+sin(9*t+i))+.009*t**3+.0017*u*sin(8*t)))
                if k*j:
                    n=len(v)-1;f.append((n-6,n-1,n,n-5));ids.append(1 if (j==1 and i!=2) or k==1 else 0)
        leaf=mesh('cut greens',v,f,skin,(x,y,Z+.00049-min(p[2] for p in v)),(0,0,a))
        leaf.data.materials.append(rib)
        leaf.data.polygons.foreach_set('material_index',ids)
        so=leaf.modifiers.new('vein','SOLIDIFY')
        so.thickness=.00048;so.material_offset_rim=1
        if i:
            leaf.shape_key_add(name='flat')
            leaf.data.shape_keys.name=P+'split tip'
            key=leaf.shape_key_add(name='stir')
            for j,pt in enumerate(key.data):
                t=(j//5)/17
                pt.co.z+=.011*t**3
                pt.co.x-=.006*t**3
                pt.co.y+=.003*t**3
            keyed(key,'value',[(f+(i-1)*4,v) for f,v in [(0,0),(8,.18),(14,.91),(18,.25),(23,.47),
                (35,0),(45,.22),(54,.13),(63,.85),(68,.49),(74,.14),(82,0),(98,.27),(106,.68),(113,.12),(126,.25)]])
            leaf.data.shape_keys.animation_data.action.name=P+'draught in leaves'
