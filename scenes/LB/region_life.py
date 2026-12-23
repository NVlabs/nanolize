"""Held at full thrust | B | loose frost, thaw and resolved spray.

Pad coordinates. The tank source and its clock are the same as in C. Extra
close pieces sample local fittings and a few trajectories through the narrow
open corridors between castings. All motion becomes ordinary Blender curves.

For a different camera, tune the sample offsets in _well and _late before
changing the timing. Their f values are local, the keys are integrated in
range seconds. On those close tracks release_T marks entry to the simulated
corridor. The upper tank releases are handled by the shared shower.
Bank shares positive or zero profile indices for solid frost and negative
indices for water. A single index is a single linked mesh in each build.
"""
import math
import random
from math import cos, sin, pi, radians
from mathutils import Vector as V, Quaternion as Q, Euler
from mathutils.geometry import delaunay_2d_cdt
import bpy
import base
import shared as s

TANK_COUNT, TANK_SEED = 1400, 506
PROFILE_COUNT, PROFILE_SEED = 18, 6417
LIP_SEED, SPRAY_SEED, CARRY_SEED, LATE_SEED = 5113, 1901, 811, 1009
LIP_COUNTS = (9, 6, 13, 8)
THAW_COUNT = 2
SPLASH_COUNTS = (44, 67, 98)
RETURN_COUNTS = (8, 14, 9)
WELL_COUNTS = (24, 17)
STRIKE_SEED, STRIKE_COUNT = 651, 6
CARRIER_COUNT = 51
PEEL_SEED, PEEL_COUNTS = 6115, (9, 13)
# Candidate id in the common 506 shower, fraction of width remaining and
# resolved tips shed near 10 m. All are already below the frost belt.
BREAKS = {178:(.315,7),512:(.342,13),109:(.442,9),
          568:(.275,11),196:(.345,6),709:(.418,8)}
# Medium-sized members of the shared bank which fill the gate. Dimensions
# in the common bank are .29 by .177 by .011 before the per-object scale.
NEAR_BREAKS = {568:11,196:4,709:7,109:0,178:1}
METRIC_SEED, METRIC_COUNTS = 4310, (14, 23)
CUT_COUNTS = (12, 15)
G = 9.80665
Z = V((0,0,1))
WIND = V(base.WIND)
FACE = V((0,-1,0))
DT = 1/180.

def _unit(r):
    return V([r.uniform(-1,1) for i in range(3)]).normalized()

def _wet():
    m=bpy.data.materials.new('LIFE_Ridge water')
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(.86,.925,.955,1)
    p.inputs['Roughness'].default_value=.064
    p.inputs['IOR'].default_value=1.333
    # Less entrained air in the satellite beads. Irregular highlights
    # over a clear centre, cooler than the ice against the same well.
    info=m.node_tree.nodes.new('ShaderNodeObjectInfo')
    info.location=(-685,85)
    for y,input_name,lo,hi in ((250,'Transmission Weight',.899,.992),
                                (0,'Roughness',.019,.073)):
        a=m.node_tree.nodes.new('ShaderNodeMapRange')
        a.location=(-435,y)
        a.inputs[3].default_value=lo
        a.inputs[4].default_value=hi
        m.node_tree.links.new(info.outputs['Random'],a.inputs[0])
        m.node_tree.links.new(a.outputs[0],p.inputs[input_name])
    return m

# The near pieces have an opaque aerated face and a little clear ice where
# fractured through. Positions in object space are fractions of flake width.
def _crust(name,low,high,rough,*,edge=False,soot=False):
    m=bpy.data.materials.new('LIFE_'+name)
    m.diffuse_color=(*high,1.)
    m.roughness=rough
    m.use_nodes=True
    nt=m.node_tree
    add=nt.nodes.new
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    p.location=(110,180)
    p.inputs['IOR'].default_value=1.31 if not soot else 1.17
    p.inputs['Specular IOR Level'].default_value=.34 if not soot else .16
    tc=add('ShaderNodeTexCoord');tc.location=(-1410,190)
    obj=add('ShaderNodeObjectInfo');obj.location=(-1430,-250)
    def noise(size,y,detail,roughness):
        n=add('ShaderNodeTexNoise');n.location=(-1140,y)
        n.noise_dimensions='4D'
        n.inputs['Scale'].default_value=size
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=roughness
        link(obj.outputs['Random'],n.inputs['W']);link(tc.outputs['Object'],n.inputs['Vector'])
        return n.outputs[0]
    # Localized glaze at compressed, low parts of the fracture. Preserve a
    # blank white field at a distance. Pinpoints of blue at the fresh breaks.
    glaze=noise(5.3,390,4,.68)
    crystals=noise(92,-90,2.5,.59)
    mix=add('ShaderNodeMixRGB');mix.location=(-890,230)
    mix.inputs[0].default_value=.232
    link(glaze,mix.inputs[1]); link(crystals,mix.inputs[2])
    tint=add('ShaderNodeValToRGB');tint.location=(-609,345)
    for e,v,col in zip(tint.color_ramp.elements,(.383,.575),(low,high)):
        e.position=v
        e.color=(*col,1)
    link(mix.outputs[0],tint.inputs[0])
    link(tint.outputs[0],p.inputs['Base Color'])
    finish=add('ShaderNodeMapRange');finish.location=(-560,36)
    for i,v in enumerate((.27,.645,max(.061,rough-.214),min(.96,rough+.12)),1):
        finish.inputs[i].default_value=v
    link(glaze,finish.inputs[0]);link(finish.outputs[0],p.inputs['Roughness'])
    b=add('ShaderNodeBump');b.location=(-550,-234)
    b.inputs['Distance'].default_value=.00145
    b.inputs['Strength'].default_value=.39
    link(crystals,b.inputs['Height'])
    c=add('ShaderNodeBump');c.location=(-280,-140)
    c.inputs['Distance'].default_value=.0082
    c.inputs['Strength'].default_value=.34
    link(glaze,c.inputs['Height']);link(b.outputs[0],c.inputs['Normal'])
    link(c.outputs[0],p.inputs['Normal'])
    if edge:
        p.inputs['Transmission Weight'].default_value=.264
        nt.nodes['Material Output'].location=(780,140)
        t=add('ShaderNodeBsdfTranslucent');t.location=(135,-545)
        t.inputs[0].default_value=(.75,.818,.865,1)
        link(c.outputs[0],t.inputs['Normal'])
        comb=add('ShaderNodeMixShader');comb.location=(522,122)
        comb.inputs[0].default_value=.33
        link(p.outputs[0],comb.inputs[1]);link(t.outputs[0],comb.inputs[2])
        link(comb.outputs[0],nt.nodes['Material Output'].inputs['Surface'])
    return m

def _plate_mats():
    # The few pieces swept through the dirty well carry carbon on the exposed
    # side. They turn a bright broken edge toward the light as they go.
    return (_crust('Granular frost',(.177,.231,.298),(.827,.869,.88),.732),
            _crust('Fresh break',(.22,.309,.349),(.634,.737,.792),.34,edge=True),
            _crust('Sodden rime',(.071,.102,.127),(.369,.488,.575),.335),
            _crust('Spalled powder',(.555,.624,.677),(.88,.916,.92),.86),
            _crust('Soot film',(.004,.0044,.005),(.016,.014,.013),.877,soot=True),
            _crust('Carbon wash',(.006,.009,.012),(.034,.041,.047),.717,soot=True))

# XZ outlines. Long straight shears end in stepped tears. CCW around a
# sound centre. Packed powder along part of a rim breaks down into grains.
CUTS={
    0: ((.505,.065),(.28,.193),(.169,.191),(.045,.343),(-.152,.314),
        (-.278,.23),(-.441,.225),(-.495,-.043),(-.387,-.114),(-.373,-.148),
        (-.311,-.25),(-.082,-.232),(.072,-.19),(.125,-.221),(.184,-.116),(.451,-.04)),
    1: ((.507,.101),(.235,.142),(.102,.284),(-.039,.41),(-.161,.25),
        (-.299,.241),(-.36,.071),(-.493,-.11),(-.305,-.144),(-.258,-.267),
        (-.046,-.294),(.196,-.109),(.249,-.105),(.28,-.104),(.419,-.091)),
    4: ((.489,.047),(.16,.16),(.147,.249),(.074,.327),(-.031,.29),
        (-.121,.18),(-.284,.185),(-.306,.107),(-.511,.036),(-.28,-.17),
        (-.174,-.19),(-.17,-.237),(-.086,-.217),(.313,-.14),(.464,-.08)),
    7: ((.337,.051),(.264,.143),(.207,.324),(.147,.366),(-.058,.288),
        (-.133,.211),(-.42,.23),(-.519,.06),(-.492,-.034),(-.385,-.042),
        (-.36,-.105),(-.218,-.228),(-.14,-.301),(-.119,-.44),(-.047,-.402),
        (.163,-.152),(.215,-.174),(.481,-.094),(.31,-.014)),
    11: ((.485,.036),(.354,.108),(.294,.143),(.243,.158),(.237,.226),
         (.109,.289),(-.008,.241),(-.157,.284),(-.253,.174),(-.318,.171),
         (-.447,.053),(-.512,-.058),(-.283,-.184),(-.252,-.259),(-.148,-.245),
         (-.091,-.212),(-.033,-.311),(.174,-.311),(.241,-.28),(.295,-.181),
         (.273,-.149),(.373,-.124)),
}
SLIVERS=(0,1,2,3,4,6,7,8,10,11,15)
WEDGES=(2,3,5,6,8,9,12,14)
FLOUR=(0,4,7,11,13)
# Keyed indices are constant even where the same bank is sampled in another shot.
def _outline(k,r,*,corners_only=False):
    corners=[]
    if k in CUTS:
        corners=[V(p) for p in CUTS[k]]
    elif k in WEDGES:
        cut=r.uniform(.15,.28)
        corners=[V((.49,.02)),V((.07,cut*.56)),V((-.28,cut)),
                 V((-.51,.043)),V((-.33,-.084)),V((-.171,-.19)),
                 V((.105,-.094))]
        for p in corners:
            p.y*=r.uniform(.76,1.25)
    else:
        aspect=r.uniform(.26,.93)
        n=r.randrange(6,10)
        start=r.uniform(0,2*pi)
        for j in range(n):
            a=start+(j+r.uniform(-.25,.25))*2*pi/n
            w=.5*r.uniform(.66,1.19)
            corners.append(V((cos(a)*w,sin(a)*w*aspect)))
    outline=[]
    n=len(corners)
    notch=max(range(n),key=lambda j:(corners[j]-corners[(j+1)%n]).length) if k%2==0 or k in (7,11) else -1
    for j,p in enumerate(corners):
        q=corners[(j+1)%n]
        outline.append(p)
        # Fractures have one fine inward slit, with one projecting lip.
        if j==notch:
            us=(.18,.314,.446,.479,.524,.544,.585,.603,.77,.91)
        else:
            div=max(2,math.ceil((q-p).length*(33 if k in CUTS else 18)))
            us=[(i+r.uniform(-.31,.31))/div for i in range(1,div)]
        for u in us:
            h=1+r.uniform(-.038,.033)
            if j==notch:
                if u==.524:h=.304 if k in (7,11) else .518
                elif u in (.479,.544):h=.825
                elif u in (.446,.585):h=.936
            elif r.random()<.13:h-=r.uniform(.042,.135)
            outline.append(p.lerp(q,u)*h)
    if corners_only:return outline
    w=max(p.x for p in outline)-min(p.x for p in outline)
    return [p/w for p in outline]

# Small returns of the ice shell which let go along a sheared edge. The
# inner run follows the sampled rim of the parent in reverse, including the
# same teeth and chips. Coordinates in fractions of the parent width.
_RETURNS={
    0:(0,3,((.575,.188),(.471,.208),(.452,.281),(.324,.325),(.295,.399),
            (.185,.446),(.153,.415),(.107,.448))),
    1:(6,10,((-.427,.094),(-.516,.014),(-.546,.011),(-.626,-.123),
             (-.55,-.185),(-.527,-.248),(-.398,-.305),(-.357,-.282),
             (-.288,-.342),(-.254,-.317),(-.197,-.337))),
    4:(12,1,((.151,-.271),(.267,-.266),(.309,-.203),(.372,-.214),
             (.514,-.133),(.584,-.143),(.572,.061),(.412,.188))),
    7:(4,8,((-.266,.339),(-.324,.294),(-.42,.363),(-.46,.31),(-.529,.297),
            (-.578,.208),(-.654,.156),(-.629,.133),(-.698,.062),(-.568,.046))),
}

def _return_shape(k):
    """Local coordinates around centre of mass, plus offset to the parent."""
    a,b,perimeter=_RETURNS[k]
    src=CUTS[k]
    r=random.Random(PROFILE_SEED+k)
    corners=[V(x) for x in src]
    rim=_outline(k,r,corners_only=True)
    # _outline gives the sampled boundary before normalizing with corners_only.
    scale=max(p.x for p in rim)-min(p.x for p in rim)
    ia,ib=rim.index(corners[a]),rim.index(corners[b])
    inner=rim[ia:ib+1] if ia<ib else rim[ia:]+rim[:ib+1]
    outer=[corners[a],*map(V,perimeter),corners[b]]
    blade=list(reversed(inner))
    for u,v in zip(outer,outer[1:]):
        n=math.ceil((v-u).length*43)
        for j in range(1,n):
            p=u.lerp(v,(j+r.uniform(-.33,.33))/n)
            blade.append(p*r.uniform(.983,1.022))
        if v!=outer[-1]:blade.append(v)
    area=0.
    centre=V((0.,0.))
    for u,v in zip(blade,blade[1:]+blade[:1]):
        c=u.x*v.y-u.y*v.x
        area+=c
        centre+=c*(u+v)
    centre/=3*area
    return [(v-centre)/scale for v in blade],centre/scale

def _crease(flat,k):
    """Natural continuation of the deepest split. A narrow groove leading
    into a compressed wet patch. Put samples on the lips of the groove to
    avoid drawing a crease all the way to the next surface vertex.
    """
    n=len(flat)
    tip=min(range(n),key=lambda i:flat[i].length/(flat[i-1].length+flat[(i+1)%n].length))
    head=flat[tip].copy()
    way=-head.normalized()
    side=V((-way.y,way.x))
    tear=random.Random(PROFILE_SEED+72*k)
    extra={}
    edges=[]
    def vein(start,path,length,num,width):
        p=flat[start].copy()
        last=start
        along=path.normalized()
        drift=V((-along.y,along.x))
        for j in range(num):
            wet=1.-j/num
            p+=along*(length*tear.uniform(.82,1.17)/num)
            p+=drift*(length*tear.uniform(-.43,.43)/num)
            middle=len(flat)+1
            for u in (-1,0,1):
                pt=p+drift*(width*u*(.4+.6*wet)*tear.uniform(.89,1.41))
                if not u:
                    edges.append((last,len(flat)))
                    last=len(flat)
                extra[len(flat)]=(.222 if not u else -.092)*wet
                flat.append(pt)
            yield middle
    basepath=list(vein(tip,way+side*.57,.17,12,.011))
    list(vein(basepath[3],way-side*1.22,.079,5,.008))
    return extra,edges

def _profile(k,mats):
    """Solid fracture. Outside is -Y and the old contact side is +Y."""
    r=random.Random(PROFILE_SEED+k)
    wing=k>=20
    outline=_return_shape(k-20)[0] if wing else _outline(k,r)
    n=len(outline)
    thick=r.uniform(.042,.068) if k<12 else r.uniform(.075,.139)
    curve=r.uniform(.075,.205) if k in SLIVERS else .036
    if k in CUTS:thick=(.056 if k not in (7,11) else .068)
    if wing:
        thick=.042 if k in (20,27) else .034
        curve=.251
    twist=r.uniform(-.105,.108)
    dirty=base.SID=='S5' and k in (0,1,3,6,12,15,20)
    close=(base.SID=='S6' and k in (0,4,7,11)) or (base.SID=='S1' and k in (4,7,11))
    crust=(4 if k in (0,3,15) else 5) if dirty else (2 if k>=15 else 0)
    if wing and not dirty:crust=2 if k in (24,21) else 0
    # Close each broad face independently with a constrained triangulation.
    # Irregular samples continue up to every fracture. A single pole here
    # would make a visible pinwheel, particularly with low raking light.
    vv=[]; ff=[]; mm=[]
    rim=[]
    def warp(u,v):
        return u*u*curve+twist*u*v
    # Water froze in ridges on the exposed side of the sheet. The last
    # thin tongue of the deposit abraded back to clearer, denser ice.
    def ridge(u,v):
        # Two intersecting fronts of frozen runoff grow over the satin
        # contact face. Dense wet cores line only the deepest hollows.
        dx=u+.23*v+.033*sin(18*v+k)
        toe=v-.17*u+.075*sin(6*u+k)
        rim=.086*math.exp(-((toe+.135)/.035)**2)
        return (.185*math.exp(-((dx-.101)/.058)**2)
                +.14*math.exp(-((dx+.214)/.043)**2)
                -.165*math.exp(-((dx+.052)/.066)**2)+rim
                -.125*math.exp(-((toe+.087)/.047)**2))
    sides=[r.uniform(.64,1.186) for p in outline]
    if close:
        sides=[v*(.49+.42*abs(sin(6*q.x-4*q.y))) for v,q in zip(sides,outline)]
    # Deposits continue irregularly over a break. Cut through the surface
    # layer in clean islands which throw light back through the sooty edge.
    film=random.Random(PROFILE_SEED+184*k)
    patches=[film.uniform(-.15,1.27) for i in range(14)]
    def carried(i):
        u=i*len(patches)/n
        a=int(u)
        return (a+1-u)*patches[a]+(u-a)*patches[(a+1)%len(patches)]
    for j,(span,depth) in enumerate(((.956,-.438),(1.,-.16),(.992,.198),(.949,.406))):
        for i,(x,z) in enumerate(outline):
            size=span
            if not j and dirty and k==1:size=.884+.083*carried(i)
            if not j and close:size=.922+.051*carried(i)
            u=x*size; v=z*size
            y=warp(u,v)+thick*(depth*sides[i]+r.uniform(-.044,.044))
            vv.append((u,y,v))
            if j==1:rim.append(V((u,y,v)))
            a=j*n+i; b=j*n+(i+1)%n
            mat=1
            if j==1 and dirty and k in (0,20) and r.random()<.58:mat=4
            if j==1 and dirty and k==0 and carried(i)<.16:mat=1
            if dirty and k==1 and j in (1,2):
                coat=carried(i)+film.uniform(-.09,.075)
                if coat>(.41 if j==1 else .78):mat=5
            if j==1 and not dirty and k in FLOUR and r.random()<.42:mat=3
            if close and j==1 and sides[i]<.58:mat=1
            if j:ff.extend(((a-n,a,b),(b,b-n,a-n)));mm.extend((mat,mat))
    side_faces=len(ff)
    # A rough, aerated side and a flatter side from the underlying steel.
    # Internal samples on the two halves need not line up.
    for back in (False,True):
        first=n*3 if back else 0
        flat=[V((u,v)) for u,y,v in vv[first:first+n]]
        crease,edges=(_crease(flat,k) if not back and k in (4,7,11) else ({},[]))
        dx=.018 if close and not back else .038 if k in (7,11) else .041 if k in CUTS else .069
        if wing:dx=.021 if not back else .031
        x0=min(q.x for q in flat);x1=max(q.x for q in flat)
        z0=min(q.y for q in flat);z1=max(q.y for q in flat)
        for j in range(math.ceil((z1-z0)/dx)):
            for i in range(math.ceil((x1-x0)/dx)):
                flat.append(V((x0+dx*(i+r.uniform(.11,.89)),z0+dx*(j+r.uniform(.1,.9)))))
        xy,_,triangles,orig,_,_=delaunay_2d_cdt(flat,edges,[list(range(n))],1,1.e-8)
        index={}
        mat=(2 if k>=15 else 0) if back else crust
        for tri in triangles:
            face=[]
            for ix in tri:
                if ix not in index:
                    j=orig[ix][0] if orig[ix] else -1
                    if 0<=j<n:index[ix]=first+j
                    else:
                        u,v=xy[ix]
                        y=warp(u,v)+thick*(.46+r.uniform(-.055,.045) if back else
                                           -.531+r.uniform(-.088,.113))
                        if j in crease:
                            y=warp(u,v)+thick*(-.527+crease[j])
                        if close and not back:
                            y-=thick*ridge(u,v)
                        index[ix]=len(vv)
                        vv.append((u,y,v))
                face.append(index[ix])
            ff.append(tuple(reversed(face)) if back else tuple(face))
            groove=bool(crease) and sum(crease.get(orig[ix][0] if orig[ix] else -1,0)>0 for ix in tri)>=2
            glaze=False
            if close and not back:
                u,v=sum((xy[ix] for ix in tri),V((0,0)))/3
                glaze=(ridge(u,v)<-.098 and v>-.148+film.uniform(-.093,.09))
            mm.append(2 if groove or glaze else mat)
    broad_faces=len(ff)
    if k in FLOUR:
        # The last few millimetres go friable, particularly on the crown.
        # A few crystals overlap the face next to the parting line.
        for i in range(8 if k in CUTS else 4):
            u=r.randrange(n)
            for m in range(r.randint(7,26)):
                ix=(u+r.randrange(-3,4))%n
                p=rim[ix].lerp(rim[(ix+1)%n],r.random())
                radius=.003+r.random()**1.4*.016
                if close:radius*=.66
                if i>=3:
                    edge=r.uniform(.922,.994)
                    p.x*=edge
                    p.z*=edge
                    p.y=warp(p.x,p.z)-thick*r.uniform(.29,.54)
                else:p.y+=r.uniform(-.011,.012)
                o=len(vv)
                vv.extend((p+V((0,-radius,0)),p+V((0,radius,0))))
                for j in range(4):
                    a=j*pi*.5+r.uniform(-.48,.48)
                    vv.append(p+V((cos(a),r.uniform(-.23,.23),sin(a)))*radius*r.uniform(.56,1.47))
                for j in range(4):
                    a=o+2+j;b=o+2+(j+1)%4
                    ff.extend(((o,a,b),(o+1,b,a)));mm.extend((3,1))
    me=bpy.data.meshes.new('LIFE_Cleavage_%02d'%k)
    me.from_pydata(vv,[],ff)
    for m in mats:me.materials.append(m)
    me.polygons.foreach_set('material_index',mm)
    for i in range(side_faces,broad_faces):me.polygons[i].use_smooth=True
    me.update()
    return me

def _drop_shape(m,kind):
    """Convex beads, oblate drops and a few disturbed, pinching ligaments.
    Long axis points along velocity. Negative Z trails the drop.
    """
    vv=[]; ff=[]
    n,steps=16,15
    def cross(h):
        if kind<3:return (kind*.13*h*h,0.)
        return (.061*sin(6*h+kind),.033*cos(9*h+kind))
    for j in range(1,steps):
        phi=j*pi/steps
        h=-cos(phi)*.5
        radius=.5*sin(phi)
        if kind<3:radius*=1+kind*.157*h
        else:
            neck=-.21+.061*sin(kind*2.9)
            radius*=1+.38*h-(.16+.16*sin(kind)**2)*math.exp(-116*(h-neck)**2)
        cx,cy=cross(h)
        for i in range(n):
            a=i*2*pi/n
            w=radius*(1+min(1.,kind*.25)*.134*cos(3*a+kind+4*h))
            vv.append((w*cos(a)+cx,w*sin(a)+cy,h))
            u=n*(j-1)+i;v=n*(j-1)+(i+1)%n
            if j>1:ff.append((u-n,v-n,v,u))
    b=len(vv)
    for h in (-.5,.5):vv.append((*cross(h),h))
    for i in range(n):
        ix=(i+1)%n
        ff.extend(((b,ix,i),(b+1,b-n+i,b-n+ix)))
    me=bpy.data.meshes.new('LIFE_Bead_%d'%kind)
    me.from_pydata(vv,[],ff)
    for f in me.polygons:f.use_smooth=True
    me.materials.append(m)
    me.update()
    return me

def _oscillate(ob,path,width):
    """Damped quadrupole response of the larger water drops, keyed on a
    subframe clock. Preserve volume. Small unresolved beads stay spherical.
    """
    if width<.007:return
    import numpy as np
    radius=width*.5
    frequency=math.sqrt(8*.072/(998*radius**3))
    init=path[0][0]
    # Sample the early oscillation 10+ times a cycle, taper away the
    # unresolved modes as viscosity and secondary break-up take over.
    curves=ob.animation_data.action.fcurves
    fr=np.arange(base.frame_at(init),min(base.N+.49,base.frame_at(init+.64)),
                 base.RATE*.57/frequency)
    age=(fr-base.frame_at(init))/base.RATE
    stretch=1+.255*np.cos(frequency*age)*np.exp(-6.5*age)
    for fc in curves:
        if fc.data_path!='scale':continue
        raw=fc.keyframe_points
        times=np.unique(np.append(fr,[k.co.x for k in raw]))
        u=np.interp(times,fr,stretch,left=1,right=1)
        shape=u if fc.array_index==2 else u**-.5
        xy=np.column_stack([times,shape*np.array([fc.evaluate(f) for f in times])])
        raw.clear()
        raw.add(len(times))
        raw.foreach_set('co',xy.astype(np.float32).ravel())
        raw.foreach_set('interpolation',np.ones(len(times),dtype=np.int32))
        fc.update()

class Bank:
    def __init__(self,c):
        self.coll=c
        self.shapes={}
        self.mats=None
        self.water=None

    def linked(self,k):
        if k not in self.shapes:
            if k<0:
                if not self.water:self.water=_wet()
                self.shapes[k]=_drop_shape(self.water,-k-1)
            else:
                if not self.mats:self.mats=_plate_mats()
                self.shapes[k]=_profile(k,self.mats)
        return self.shapes[k]

    def key(self,name,k,path,on,off,scale,snap=False):
        if len(path)<2 or on>base.T(base.N+1) or off<base.T(0):return
        ob=bpy.data.objects.new('LIFE_'+name,self.linked(k))
        self.coll.objects.link(ob)
        ob.rotation_mode='QUATERNION'
        ob['release_T']=on
        s._ice_keys(ob,path,off,1,base.N,base.RATE,base.T0,scale)
        if snap:
            # A strike is resolved on the film clock. The stock tank release
            # accounts for a full 1/24 s of progressive peeling instead.
            a,b=base.frame_at(on),base.frame_at(off)
            attack=min(base.SLOW if snap=='end' else .85, .5*(b-a))
            fall=min(.85,.5*(b-a))
            left,right=.49,base.N+.51
            # Clip the *new* envelope at the shutter handles. A strike
            # just after the cut must never shrink a sheet in mid-flight.
            times=sorted({.02,left,right,base.N+.98} |
                         {f for f in (a,a+attack,b-fall,b) if left<f<right})
            for fc in ob.animation_data.action.fcurves:
                if fc.data_path!='scale':continue
                raw=fc.keyframe_points
                raw.clear()
                raw.add(len(times))
                for pt,f in zip(raw,times):
                    weight=max(0.,min(1.,(f-a)/attack,(b-f)/fall)) if left<=f<=right else 0.
                    pt.co=f,weight*scale[fc.array_index]
                    pt.interpolation='LINEAR'
                fc.update()
        if k<0:_oscillate(ob,path,scale[0])

def _crest(y):
    return base.GRADE + s._interp(base.WEDGE_PROFILE,abs(y))

def _moving(bank,name,k,w,t,p,v,spin,q,terminal,air,duration=1.4,*,before=0.,stretch=1.,stop=None,snap=False):
    """World-space integration, quadratic drag, constant gravity. Mid-flight
    samples can have a negative lead-in. Use the same force law both ways.
    Spin is in pad axes. The projected area matters in the air stream.
    """
    def branch(sign,span):
        x=V(p); vel=V(v); orient=q.copy(); omega=V(spin)
        track=[]
        ticks=math.ceil(span/DT)
        if ticks<=0:return []
        dt=sign*span/ticks
        for i in range(ticks+1):
            now=t+i*dt
            end=stop and stop(x,now)
            if i%3==0 or i==ticks or end:
                track.append((now,tuple(x),orient.copy()))
            if end:break
            rel=V(air)-vel
            face=orient @ FACE
            factor=1 if k<0 else .58+.86*abs(face.dot(rel.normalized()))
            acc=rel*(G*rel.length*factor/terminal**2)-Z*G
            x+=(vel+acc*(dt*.5))*dt
            vel+=acc*dt
            if k<0:
                orient=vel.to_track_quat('Z','Y')
                if orient.dot(track[-1][2])<0:orient.negate()
            else:
                omega+=(face.cross(rel)*(.067*face.dot(rel.normalized()))-omega*.22)*dt
                orient=Q(omega.normalized(),omega.length*dt) @ orient
                orient.normalize()
        return track
    path=branch(-1,before)[:0:-1]+branch(1,duration)
    bank.key(name,k,path,path[0][0],path[-1][0],(w,w,w*stretch),snap)
    return path

def _plumbing(bank):
    """Two small releases from the low end of the insulated feed elbow.
    A later knock at the jacket seam strips the bead on the exit flange.
    """
    r=random.Random(LIP_SEED)
    x,y=base.F1_XY[0]
    a=V((x,y,0)).normalized()
    side=V((a.y,-a.x,0))
    neck=V((x,y,1.74))+.48*a+1.56*side
    outlet=neck+side*.194-Z*.074
    rim=V((x,y,.064))+side*1.922
    lip=V((x,y,.103))+V(base.radial(-71.,1.918,0))
    sources=((outlet,-.498,.52), (outlet+a*.082,-.303,.67),
             (rim,.024,.34), (lip,.217,.41))
    for group,((p,at,kick),count) in enumerate(zip(sources,LIP_COUNTS)):
        for j in range(count):
            w=r.uniform(.047,.082) if j==0 else .005+.025*r.random()**2
            v=side*kick+_unit(r)*r.uniform(.125,.72)-Z*r.uniform(.25,1.72)
            n=V((p.x-x,p.y-y,0)).normalized()
            # A trickle down the elbow clears the wider lower flange.
            v+=n*max(0.,.32-n.dot(v))
            k=r.randrange(PROFILE_COUNT)
            start=p+_unit(r)*.021
            t=base.CAP+at+r.uniform(-.014,.047)
            spin=_unit(r)*r.uniform(7,30)
            q=Q(_unit(r),r.uniform(-pi,pi))
            # The broader flakes turn their faces towards the open strip
            # of sky between the bells and the east wall, at different times.
            if group in (1,2,3) and j==0:
                k,w,normal,peak,tilt=((11,.095,(.53,-.88,.255),.187,1.23),
                                 (4,.087,(.67,-.55,.50),.296,1.05),
                                 (7,.091,(.82,-.53,.19),.382,-.39))[group-1]
                spin=V(((-3.85,6.42,5.28),(5.28,-4.57,-2.21),(-5.89,4.46,-6.57))[group-1])
                end=FACE.rotation_difference(V(normal).normalized()) @ Q(FACE,tilt)
                q=Q(spin.normalized(),-spin.length*(base.CAP+peak-t)) @ end
                if group==3:v=.59*n-Z*1.48
            if group>1:
                start+=n*max(0.,1.916+.5*w-(start-V((x,y,0))).dot(n))
            _moving(bank,'Plumbing%d.%02d'%(group,j),k,w,t,start,v,spin,q,r.uniform(12,22),WIND*.16)
    for i in range(THAW_COUNT):
        v=side*.13-Z*.34
        _moving(bank,'Thaw%d'%i,-2,.0068+.002*i,base.CAP-.17+.257*i,
                rim+a*.066*i,v,V((0,0,0)),v.to_track_quat('Z','Y'),8.,WIND*.09,stretch=1.6)

def _strap(bank):
    """Rime clinging to the lowest strap. Two knocks several seconds
    apart, first at the NE bell, then by the SE bell at centre start.
    Separate the falling plate from the water rising off the refractory.
    """
    early=base.SID=='S1'
    engine,angle,birth=(0,-87.6,base.CAP+.043) if early else (3,11.25,base.START[4]+.036)
    x,y=base.F1_XY[engine]
    r=random.Random(7236+engine)
    n=V(base.radial(angle,1.,0.))
    tangent=Z.cross(n)
    # Detached from the outer radius of the clamp band at h=.09.
    foot=V((x,y,.073))+1.916*n
    spin=V((7.56,-1.8,-9.23) if early else (7.43,-4.29,4.64))
    v0=V((.63,-.567,-.53) if early else (.617,-.56,-1.14))
    # The shallow side flashes only briefly towards the open aperture.
    q=FACE.rotation_difference(V((.84,-.42,.27) if early else (.76,.56,.43)).normalized())
    q=q @ Q(FACE,.479 if early else -.79)
    q=Q(spin.normalized(),-spin.length*(.187 if early else 1.104)) @ q
    for i in range(6 if early else 12):
        w=(.073 if early else .124) if not i else (.033 if early else .061) if i==1 else .006+r.random()**2*.026
        shape=(1 if early else 11) if not i else r.choice((3,4,5,6,8,9,12,13,16))
        at=birth+(r.uniform(.003,.063) if i else 0.)
        p=foot+n*(.54*w)+tangent*(.0 if not i else r.uniform(-.07,.079))
        v=v0+(_unit(r)*r.uniform(.15,.66) if i else V((0,0,0)))
        v+=n*max(0.,.22-v.dot(n))
        omega=spin if not i else spin+_unit(r)*r.uniform(8.,29.)
        orient=q if not i else Q(_unit(r),r.uniform(-2.,2.)) @ q
        def stop(x,t):
            return x.z<_crest(x.y)+.012 or (x.z>base.BOTTOM and max(abs(x.x),abs(x.y))>base.RIM-.031)
        _moving(bank,'Strap%02d'%i,shape,w,at,p,v,omega,orient,19. if not i else r.uniform(11.5,19.5),
                WIND*(.089 if early else .21),.57 if early else 1.92,stop=stop)

def _socket(bank):
    """Last rim of frost shaken from the rising receiver. The motion of
    the vehicle is transferred to these chips before the air takes them.
    The contact is the bottom of the forward poppet ferrule on TSM 1-2.
    """
    r=random.Random(6351)
    az=radians(base.TAIL_ANGLES[0])
    mount=Q(Z,az)
    centre=V(base.TAIL_CONTACTS[0])
    # The unsupported crust on the bottom third of the ring shivers off
    # as one small arc. The two ends break up faster than the middle.
    for i in range(13):
        edge=r.uniform(-.895,.732) if i else -.055
        at=1.331+.018*abs(edge)+r.uniform(-.008,.015)
        w=(.086,.047)[i] if i<2 else .006+.029*r.random()**1.61
        p=centre+mount @ V((.015+.36*w,-.205+.151*sin(edge),-.151*cos(edge)))
        p+=Z*s.rise(at)
        up=(s.rise(at+.001)-s.rise(at-.001))*500.
        impulse=V((2.73,-.26,-2.21))+V((.33*edge,.61*edge,.29*edge))
        v=mount @ impulse+Z*up+(_unit(r)*r.uniform(.16,.82) if i else V((0,0,0)))
        spin=V((-9.55,4.21,6.72))+(_unit(r)*r.uniform(4.,27.) if i else V((0,0,0)))
        q=mount @ Q(Z,pi*.5) @ Q(FACE,-edge)
        shape=(4,9)[i] if i<2 else r.choice((2,5,6,11,13,15,17))
        _moving(bank,'Ferrule%02d'%i,shape,w,at,p,v,spin,q,
                13.8 if not i else r.uniform(9.,15.),(-.49,.9,-11.4),.705,stop=_east_hit,snap='end')

def _pinch(bank,i,j,path,diameter,hit):
    """Last ligament separates into a head and satellites at a spray crest.
    All beads are born at the trailing pole, then decelerate independently.
    """
    if len(path)<6:return
    r=random.Random(SPRAY_SEED+400*i+j)
    age=(.238,.29,.323)[i]+r.uniform(-.062,.041)
    target=path[0][0]+age
    k=min(range(1,len(path)-1),key=lambda n:abs(path[n][0]-target))
    t,p,q=path[k]
    if t<target-.022:return
    v=(V(path[k+1][1])-V(path[k-1][1]))/(path[k+1][0]-path[k-1][0])
    line=-v.normalized()+_unit(r)*.27
    for n in range(r.randint(3,6)):
        portion=(n+r.uniform(0,.45))/6.
        w=diameter*(.481 if n==0 else r.uniform(.104,.303))
        start=V(p)+line*diameter*(.78+portion)+_unit(r)*w*.17
        vel=v*(1.-.224*portion)+_unit(r)*r.uniform(.07,.22)
        _moving(bank,'Pinch%d.%02d.%d'%(i,j,n),-r.randint(1,3),w,t,start,vel,
                V((0,0,0)),vel.to_track_quat('Z','Y'),4.5+470*w,WIND*.42,
                .6,stretch=1.23 if n==0 else 1.,stop=hit,snap=True)


def _spray(bank):
    """Separate ballistic droplets from three strikes on the refractory.
    Broad spray stays below in CHANNEL. A few choppy water fingers come
    back off the shoulder with smaller satellites at the peeling end.
    """
    r=random.Random(SPRAY_SEED)
    crest=.5*base.WEDGE[0]
    def hit(p,t):
        return ((abs(p.x)<crest and p.z<_crest(p.y)) or
                (p.x>base.TRENCH[0]/2 and p.z<base.APRON_Z+.03) or
                p.x>base.TRENCH[0]/2+.045 or p.z<-17.)
    def fling(name,kind,d,t,p,v,stretch):
        return _moving(bank,name,-kind,d,t,p,v,V((0,0,0)),v.to_track_quat('Z','Y'),
                5.3+415*d,WIND*.42,1.47,stretch=stretch,stop=hit)
    for i,(x,y,birth,launch) in enumerate(((crest-.32,-.25,-6.59,(1.61,-.88,3.81)),
                 (crest-.55,.048,-5.64,(1.75,1.73,4.42)),
                 (crest-.19,-.179,-4.737,(.946,-1.63,5.9)))):
        for j in range(SPLASH_COUNTS[i]):
            pos=V((x+r.uniform(-.14,.1), y+r.uniform(-.11,.098),0))
            pos.z=_crest(pos.y)+.013
            t=birth+r.random()**1.78*.258
            vel=V(launch)*r.uniform(.67,1.26)+_unit(r)*r.uniform(.14,1.71)
            d=.002+r.random()**2.8*.0096
            fling('Ridge%d.%03d'%(i,j),r.randint(1,3),d,t,pos,vel,r.uniform(.97,1.69))
        # Local impact direction does most of the work. Scatter within
        # these ribbons is a small fraction of the difference between them.
        fan=random.Random(SPRAY_SEED+85+i)
        start=V((x+.094,y-.054,0))
        start.z=_crest(start.y)+.015
        bounce=V(((2.32,-1.56,3.44),(2.47,-1.135,4.29),(1.69,-.66,4.35))[i])
        for j in range(RETURN_COUNTS[i]):
            t=birth+.032+fan.uniform(.0,.084)
            p=start+_unit(fan)*.009
            v=bounce+_unit(fan)*fan.uniform(.21,.96)
            width=.0072+.0092*fan.random()**1.4
            track=fling('Backwash%d.%02d'%(i,j),fan.randint(3,8),width,t,p,v,fan.uniform(1.13,2.09))
            if j in ((3,6),(0,4,8,11),(1,3,7))[i]:
                _pinch(bank,i,j,track,width,hit)
            for a in range(fan.randint(2,5)):
                # Spherical pinched-off beads inherit nearly the same launch
                # direction and then drag separates them from the heavier tip.
                w=width*fan.uniform(.154,.574)
                vv=v+_unit(fan)*fan.uniform(.13,.43)
                fling('Satellite%d.%02d.%d'%(i,j,a),fan.randint(1,3),w,t+fan.uniform(.0,.036),
                      p,vv,fan.uniform(1.,1.21))

def _metric(bank):
    """The high tank shed starts at -3.55, too late to reach the foot
    during the transient. A break at the edge of the cable race and a tuft
    left at the oxygen fill plate give scale against the lower roll blocks.
    The same sources stay in flight into the wide camera's time window.
    """
    r=random.Random(METRIC_SEED)
    for group,count in enumerate(METRIC_COUNTS):
        for j in range(count):
            if group==0:
                t=s.ICE_WINDOW[0]+r.uniform(.001,.073)
                p=V(base.radial(2.8,5.187,base.ICE_BELT[0]))+V((0,r.uniform(-.14,.14),.043))
                v=V((r.uniform(.43,1.23),r.uniform(-.89,.26),r.uniform(-2.13,-.6)))
                w=.224 if j==0 else .029+.205*r.random()**2.1
            else:
                t=base.PUFF+r.uniform(.012,.151)
                p=V((r.choice((-.31,0.,.31)),5.168,base.ARMS[0]))+_unit(r)*.082
                v=V((r.uniform(-.5,1.58),r.uniform(1.08,2.51),r.uniform(-1.26,.61)))
                w=.031+.258*r.random()**2.5
            _moving(bank,'Pressure%d.%02d'%(group,j),r.randrange(PROFILE_COUNT),w,t,p,v,
                    _unit(r)*r.uniform(4,17),Q(_unit(r),r.random()*pi),r.uniform(21.,33.),
                    WIND*.89-Z*(6.5 if group else 1.),2.51,
                    stop=lambda p,t:p.z<base.DECK_Z or (max(p.x,p.y)>5.1 and min(abs(p.x),abs(p.y))<.87 and p.z<6.49))

def _fragment(bank,r,path,name,count,spread,air,*,well=False):
    """Split a film into a larger piece, crumbs and faster splinters.
    Sample its velocity just as it enters the window through the hardware.
    """
    h=4.595 if well else 10.2
    center=min(range(1,len(path)-1),key=lambda i:abs(path[i][1][2]-h))
    t,p,q=path[center]
    t1,a,_=path[center-1]
    t2,b,_=path[center+1]
    vel=(V(b)-V(a))/(t2-t1)
    for j in range(count):
        scale=r.random()
        d=.006+.048*scale**2.4
        v=vel+_unit(r)*r.uniform(.9,spread)*(1.37-.54*scale)
        # Most pieces leave the trailing edge. Air loading pulls the
        # smallest splinters into the wake much more quickly.
        start=V(p)+q @ V((r.uniform(-.117,.122),r.uniform(-.02,.02),r.uniform(-.082,.11)))
        def stop(x,t):
            if well:
                if x.z>0:
                    return any(math.hypot(x.x-u,x.y-v)<max(.93,1.94-.251*x.z)+d*.5
                               for u,v in base.F1_XY)
                return x.z<-5.83 or any(math.hypot(x.x-u,x.y-v)<1.83+d*.5
                                        for u,v in base.F1_XY)
            return _east_hit(x,t,.4*d) or math.hypot(x.x,x.y)<5.14
        _moving(bank,name+'_%02d'%j,r.randrange(2,PROFILE_COUNT),d,t,start,v,
                _unit(r)*r.uniform(9,43),Q(_unit(r),r.random()*.66) @ q,
                r.uniform(14.,23.),air,.54,stop=stop)

def _parting(bank,path,k,w,omega,air):
    """Tear the return from a travelling sheet as it enters fast air.

    The leading edge of the return has the local rotational velocity of
    the unbroken plate in addition to the velocity of its centre. The
    compressed surface carries a few much faster, fine splinters with it.
    """
    well=k in (0,1)
    height=.64 if well else 7.59
    idx=min(range(1,len(path)-1),key=lambda j:abs(path[j][1][2]-height))
    t,p,q=path[idx]
    a,pa,_=path[idx-1]
    b,pb,_=path[idx+1]
    velocity=(V(pb)-V(pa))/(b-a)
    _,centre=_return_shape(k)
    r=random.Random(10041+k)
    normal=V((centre.x,0,centre.y)).normalized()
    omega=V(omega)
    name='Lip tear' if well else 'Rind'
    kick,roll,crumbs={
        0: (.381,(-2.7,7.5,4.14),8),
        1: (.52,(4.,-2.2,-4.6),6),
        4: (1.97,(13.42,6.3,10.),5),
        7: (1.62,(9.9,5.07,-8.18),11),
    }[k]
    offset=V((centre.x,.134*centre.x**2,centre.y))
    def flight(label,shape,scale,rel,kick,spin,turn,terminal):
        radial=q @ (w*rel)
        pos=V(p)+radial
        vel=velocity+omega.cross(radial)+kick
        stop=(lambda x,t:x.z<-5.67) if well else (lambda x,t:_east_hit(x,t,.009))
        _moving(bank,label,shape,scale,t,pos,vel,spin,turn,terminal,air,
                .245,stop=stop,snap=True)
    # The first of the two late plates sheds its tip to the east. The
    # flow catches the underside before the next plate clears the mount.
    launch=q @ (kick*normal+FACE*.142) if k!=4 else V((1.87,.52,.44))
    flight(name+str(k),20+k,w,offset,launch,omega+V(roll),q,24.4)
    if not k:
        # Three pieces of compressed, carbon-stained ice from the wet
        # line of cleavage, still visible against the overexposed core.
        for i,(size,spread,roll) in enumerate((
                (.068,(-.33,.269,.532),(4.7,6.11,.9)),
                (.048,(.04,-.24,-.56),(9.2,-5.6,.45)),
                (.034,(.27,.06,-.95),(-3.,-3.,.1)))):
            flight('Wash%d'%i,(3,6,15)[i],size,offset*.87,V(spread),
                   omega+V(roll),q,18.6+i)
    for i in range(crumbs):
        d=w*(.021+r.random()**2.15*.114)
        launch=q @ (normal*r.uniform(.06,.95)+FACE*r.uniform(-.66,.68))
        spin=omega+_unit(r)*r.uniform(10.,39.)
        flight('Spindrift%d.%02d'%(k,i), r.choice((2,3,5,6,8,9,12,15,17)),d,
               offset*r.uniform(.74,1.14)+_unit(r)*.037,
               launch+_unit(r)*r.uniform(.22,2.76),spin,
               Q(_unit(r),r.uniform(-.91,.88)) @ q, r.uniform(9.,17.))


def _well(bank):
    """Two falls off the upper skirt through the gap either side of the
    east tie. Integrate from a measured sample, in both directions. The
    first tucks under the shield. The second clips the northern wake.
    """
    r=random.Random(LATE_SEED)
    for group,(f,x,y,z,w) in enumerate(base.ICE_CROSSES['S5']):
        x+=(-.437,.49)[group]; y+=(-.328,.436)[group]
        z+=(-.012,-.141)[group];w*=(1.215,1.32)[group]
        q=Euler((-.756,.79,.947) if group==0 else (-.755,-.47,.895)).to_quaternion()
        vel=V((-4.82,5.71,-26.9)) if group==0 else V((-1.95,-2.18,-23.4))
        spin=V((-8.7,-7.02,2.72)) if group==0 else V((9.75,9.38,-2.21))
        air=(-5,4,-38) if group==0 else (-3,-3,-36)
        path=_moving(bank,'Undertow%d'%group,group,w,base.T(f),V((x,y,z)),vel,
                     spin,q,33.,air,.22,before=.515)
        _parting(bank,path,group,w,spin,air)
        _fragment(bank,r,path,'Well fracture%d'%group,WELL_COUNTS[group],3.6,
                  air,well=True)

def _glance(bank):
    """A loose fragment of the second family hits the lower relief band.
    The outer edge at 90 mm above the exit plane has a 1.91 m radius.
    The thin ceramic-looking flecks that come off it follow the deflected
    velocity, with most of the energy in the tangent of the incoming fall.
    """
    r=random.Random(STRIKE_SEED)
    x,y=base.F1_XY[0]
    a=radians(-33.)
    n=V((cos(a),sin(a),0))
    p=V((x,y,.12))+n*(.5*base.F1_D+.098)
    v=V((-4.6,-.78,-22.85))
    hit=base.T(base.ICE_CROSSES['S5'][1][0])-.095
    q=Euler((.31,.44,.71)).to_quaternion()
    air=(-3,-3,-36)
    # The parent runs up to the edge. Its front shears into the flow.
    _moving(bank,'Glance',6,.063,hit-.018,p-v*.018,v,V((10,-7,5)),q,26.,air,.018,before=.21,snap=True)
    normal=(n+.396*Z).normalized()
    kick=v-1.18*v.dot(normal)*normal
    for i in range(STRIKE_COUNT):
        w=.008+.027*r.random()**1.3
        vv=kick*r.uniform(.69,.95)+_unit(r)*r.uniform(1.6,5.9)
        start=p+n*.011
        _moving(bank,'Spall%d'%i,(2,3,8,6,11,14)[i],w,hit,start,vv,
                _unit(r)*r.uniform(15,41),Q(_unit(r),r.random()*.52) @ q,
                r.uniform(15.,22.),air,.239,snap=True,stop=lambda x,t:max(x.x,x.y)>base.RIM-.025)

def _plug(t,u,h):
    """East plate flange sampled in the rotating frame of the actual mast."""
    travel=.215*s._ease((t-base.THROW)/(.535-base.THROW))
    pitch=radians(86)*s._ease((t-base.MAST_LIFT)/(base.MAST_PARK-base.MAST_LIFT))
    a=radians(base.TAIL_AZ[0])
    face=Q(Z,radians(base.TAIL_ANGLES[0])-a) @ V((.036,u,h))
    return V(base.TAIL_PIVOTS[0])+Q(Z,a) @ (Q((0,1,0),pitch) @ (V((-2.27+travel,0,.25))+face))

# XZ bounds in the local frame of the clamp. Compute contacts without
# evaluating the scene graph. The shoe keeps moving after the hook is clear.
_SADDLE=((5.107,2.85),(5.59,2.85),(6.15,2.411),(6.29,2.47),
         (6.76,2.47),(7.71,2.215),(8.56,1.55),(9.22,.285))
_JAW_LO=((5.126,3.385),(5.35,3.385),(5.57,3.25),(6.258,1.92),
         (6.556,1.743),(6.836,1.97))
_JAW_HI=((5.126,3.67),(5.203,3.744),(5.705,3.744),(5.871,3.67),
         (6.784,2.31),(6.836,2.02))

def _east_hit(p,t,r=.012):
    x,y,z=p
    y=abs(y)
    if z<base.DECK_Z+r:return True
    if y>.71+r or z>7.36:return False
    if x<5.364+r and y<.332+r:
        shoe=base.CONTACT_Z+s.rise(t)
        if shoe-r<z<shoe+.39+r:return True
    h=z-base.DECK_Z
    if 5.1-r<x<9.24+r and y<(.462 if x<6.93 else .697)+r:
        if h<s._interp(_SADDLE,x)+r:return True
    cx,_,cz=base.JAW_PIVOT
    d=x-cx; e=z-cz
    if y<.56+r and d*d+e*e<(.35+r)**2:return True
    if y<.426+r and math.hypot(x-base.HOOD_PIVOT[0],z-base.HOOD_PIVOT[2])<.21+r:return True
    if y>.274+r:return False
    a,b=s.ML_TIE_T
    angle=radians(77)*s._ease((t-a)/(b-a))
    u=cx+d*cos(angle)-e*sin(angle)
    v=cz-base.DECK_Z+d*sin(angle)+e*cos(angle)
    return (5.126-r<u<6.836+r and
            s._interp(_JAW_LO,u)-r<v<s._interp(_JAW_HI,u)+r)

def _disconnect(bank):
    r=random.Random(CARRY_SEED)
    for i in range(CARRIER_COUNT):
        t=base.THROW+r.uniform(.013,.133)
        h=r.uniform(.21,.427) if i%4 else r.uniform(-.34,-.12)
        u=-.414
        p=_plug(t,u,h)
        v=(_plug(t+.001,u,h)-_plug(t-.001,u,h))*500.
        v+=V((r.uniform(.05,.64),-r.uniform(.8,2.25),r.uniform(-1.3,1.12)))
        _moving(bank,'Disconnect%02d'%i,r.randrange(PROFILE_COUNT),.005+.046*r.random()**2.6,
                t,p,v,_unit(r)*r.uniform(10,49),Q(_unit(r),r.random()*pi),r.uniform(10.,21.),
                (-.7,.48,-12.),.73,stop=_east_hit,snap='end')


def _peel(bank):
    """Two larger curls caught between the carrier skirt and its collar.
    The upper lip peels first, the second goes as the plate starts to roll.
    Each little flint inherits both the sliding and the turning velocity.
    """
    r=random.Random(PEEL_SEED)
    for i,count in enumerate(PEEL_COUNTS):
        at=base.THROW+(.026,.101)[i]
        level=(.346,.166)[i]
        w=(.103,.082)[i]
        for j in range(count):
            t=at+(r.uniform(-.004,.015) if j else 0)
            u=-.421-(.023 if not j else r.uniform(0,.012))
            h=level+(r.uniform(-.045,.043) if j else 0)
            p=_plug(t,u,h)
            v=(_plug(t+.001,u,h)-_plug(t-.001,u,h))*500.
            v+=V((.21,-2.49,-.82) if i==0 else (.11,-1.89,-.23))
            spread=.16 if not j else 1.46
            v+=_unit(r)*r.uniform(.11,spread)
            q=Euler((.28,-.88,.09) if i==0 else (-.17,.37,.18)).to_quaternion()
            omega=V((7.1,-8.6,4.35) if i==0 else (-4.25,9.5,-4.3))
            if j:omega+=_unit(r)*r.uniform(7,32)
            _moving(bank,'Peel%d.%02d'%(i,j),(11,0)[i] if not j else r.randrange(2,PROFILE_COUNT),
                    w if not j else .004+.026*r.random()**1.6,t,p,v,omega,q,
                    r.uniform(12.,19.),(-.7,.48,-12.),.82,stop=lambda p,t:_east_hit(p,t,w*.36 if not j else .013),snap='end')

def _shatter(bank,shower):
    """Shear a few broad sheets in the fast flow between fin and mast.
    Keep the keyed centre, spin and surviving mass on the common flight.
    Read the common flight samples for the broken tips.
    """
    for ob in shower.children:
        suffix=ob.name.rpartition('Chip')[2]
        if not suffix.isdigit():continue
        index=int(suffix)
        if index not in BREAKS:continue
        curves=ob.animation_data.action.fcurves
        samples=[]
        for key in curves[0].keyframe_points:
            f=key.co.x
            p=tuple(fc.evaluate(f) for fc in curves[:3])
            q=Q(tuple(fc.evaluate(f) for fc in curves[3:7]))
            samples.append((base.T(f),p,q))
        # Two flights enter the shot already broken. Extend just the short
        # lead-in above the frame for tip release, leaving all shared keys
        # intact. The first resolved sample gives the downstream velocity.
        if index in NEAR_BREAKS and samples[0][1][2]<10.2:
            t,p,q=samples[0]
            dt=samples[1][0]-t
            dv=(V(samples[1][1])-V(p))/dt
            for i in range(8):
                if samples[0][1][2]>=11.5:break
                u=samples[0][0]-dt-t
                samples.insert(0,(t+u,tuple(V(p)+dv*u-Z*(.5*G*u*(u-dt))),q))
        if not (samples[0][1][2]>10.2 and samples[-1][1][2]<10.2):continue
        fraction,number=BREAKS[index]
        event=min(samples,key=lambda a:abs(a[1][2]-10.2))[0]
        basis=(1.,1.,1.)
        if index in NEAR_BREAKS:
            ob.data=bank.linked(NEAR_BREAKS[index])
            basis=(.29,.173,.29)
        for when,size in ((event-.016,1.),(event+.031,fraction)):
            ob.delta_scale=(size*basis[0],basis[1],size*basis[2])
            ob.keyframe_insert('delta_scale',frame=base.frame_at(when))
        _fragment(bank,random.Random(index+PEEL_SEED),samples,'Shear%04d'%index,number,
                  2.72,(-1.,.96,-17.))

def _late(bank):
    """Late-arriving ice from above, accelerated in the draught south
    of the tie. Only the portion near the transition from skin to shield.
    """
    r=random.Random(LATE_SEED+1)
    for group,(f,x,y,z,w) in enumerate(base.ICE_CROSSES['S6']):
        x+=(-.009,-.132)[group]; y+=(.641,.715)[group]
        z+=(-.06,-.042)[group]; w*=(1.237,1.236)[group]
        vel=V((1.14,.86,-22.5)) if group==0 else V((-.38,.24,-21.3))
        spin=V((4.2,-6.89,-1.2)) if group==0 else V((-5.7,-1.58,5.81))
        q=Euler((-.184,.446,.323) if group==0 else (.306,-.747,.65)).to_quaternion()
        path=_moving(bank,'Counterfall%d'%group,(4,7)[group],w,base.T(f),V((x,y,z)),vel,
                     spin,q,32.,(-1,2,-18),.23,before=.52,stop=lambda p,t:_east_hit(p,t,.38*w),snap='end')
        _parting(bank,path,(4,7)[group],w,spin,(-1,2,-18))
        _fragment(bank,r,path,'Cut splinter%d'%group,CUT_COUNTS[group],3.95,(-1,2,-18))

def build():
    c=base.package('LIFE')
    shower=s.ice_shower('LIFE_Ice',count=TANK_COUNT,seed=TANK_SEED,**base.window())
    base.collect(shower,'LIFE')
    bank=Bank(c)
    if base.SID=='S1':_plumbing(bank)
    if base.SID in ('S1','S2'):_strap(bank)
    if base.SID=='S2':_spray(bank)
    if base.SID in ('S3','S4'):_metric(bank)
    if base.SID=='S5':
        _well(bank)
        _glance(bank)
    if base.SID=='S6':
        _shatter(bank,shower)
        _disconnect(bank)
        _peel(bank)
        _late(bank)
        _socket(bank)
    meshes={o.data for o in c.objects if o.type=='MESH'}
    print('LIFE',base.SID,'linked pieces',len(c.objects)-1,'distinct polygons',
          sum(len(me.polygons) for me in meshes))
