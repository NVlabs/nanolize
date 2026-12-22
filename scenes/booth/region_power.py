"""The Last Reel • Power, fire and print storage. All lengths in m.
Faces look down +Y. The entire blanket assembly is turned onto LEFT.
All three assemblies use the same floor and wall datums as the room.
The meters contain the only glow. DIAL_STRENGTH scales both plates.
To work on an individual shelf, change rack() and the layout table.
To examine individual fasteners, set PACK_HARDWARE to False.
"""
import math
from math import sin, cos, pi, radians, sqrt
import random

import bpy
from mathutils import Euler, Matrix, Vector
import base as b
import craft

SEED = 4149
PACK_HARDWARE = True
WALL_WEAR_SEED = 7298
DIAL_STRENGTH = 1.0
SHELVES = (.158, .558, .990, 1.454, 2.033)
CANS, ROLLS, CARTONS, RODS = 14, 6, 2, (4,3)
BANKS, VENTS, SADDLES = 2, 12, 12
CAN_SEGMENTS = 84
FLUTED = (0, 2, 4, 8, 12)
BRIDGED = (0, 4, 6, 8)
ERASED = (3, 7, 9)
SHORTS = ('COUNTY FAIR','CATTLE DAYS','THE WEIR','FIRE DRILL',
          'ROTARY PICNIC','LOCAL NEWS','OUR QUARRY','ICE STORM')

ZERO = (0.,0.,0.)
TO_Y = (-pi/2,0,0)
TO_X = (0,pi/2,0)
TYPE_Y = (pi/2,0,pi)
TYPE_X = (pi/2,0,pi/2)
P = 'POWER_'

# Common modelling tools. Local positions refer to the nearest assembly.
def obj(name, data, loc=ZERO, parent=None, rot=ZERO):
    o = bpy.data.objects.new(P+name, data)
    coll.objects.link(o)
    o.parent, o.location, o.rotation_euler = parent, loc, rot
    return o

def mesh(name, v, f, mat, loc=ZERO, parent=None, rot=ZERO, bevel=0, seg=2, indices=None):
    d = bpy.data.meshes.new(P+name)
    d.from_pydata(v,[],f)
    d.update()
    for m in ([mat] if isinstance(mat,str) else mat):
        d.materials.append(M[m])
    if indices is not None:
        d.polygons.foreach_set('material_index',indices)
    o = obj(name,d,loc,parent,rot)
    if bevel:
        mod = o.modifiers.new('Rolled edge','BEVEL')
        mod.width, mod.segments, mod.harden_normals = bevel, seg, True
    return o

def box(name,p,loc,dims,mat,r=0,rot=ZERO,seg=2):
    key=(dims,mat,r,seg)
    if key in boxes:
        o=boxes[key].copy()
        o.name=P+name
        o.parent,o.location,o.rotation_euler=p,loc,rot
        coll.objects.link(o)
        return o
    x,y,z = (s/2 for s in dims)
    v=[(a,c,d) for d in (-z,z) for c in (-y,y) for a in (-x,x)]
    f=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
    o=mesh(name,v,f,mat,loc,p,rot,r,seg)
    boxes[key]=o
    return o

def turn(name,p,loc,profile,mat,n=32,rot=ZERO,closed=False,kink=False):
    """Profile goes up the outside, then down the bore if closed."""
    v,f=[],[]
    for j,(r,z) in enumerate(profile):
        for i in range(n):
            a=i*2*pi/n
            rr,zz=r,z
            if kink:
                t=max(0,1-abs(a-1.015)*7.1)*max(0,(z-.021)/.019)
                rr-=.009*t
                zz-=.007*t
            v.append((rr*cos(a),rr*sin(a),zz))
    for j in range(len(profile) if closed else len(profile)-1):
        a=j*n
        c=(a+n)%len(v)
        for i in range(n):
            t=(i+1)%n
            f.append((a+i,a+t,c+t,c+i))
    if not closed:
        f.extend((tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))))
    o=mesh(name,v,f,mat,loc,p,rot)
    for poly in o.data.polygons:
        if len(poly.vertices)==4 and abs(poly.normal.z)<.999:
            poly.use_smooth=True
    return o

def cyl(name,p,loc,r,h,mat,rot=ZERO,n=24,rim=0,bore=0):
    key=(r,h,mat,n,rim,bore)
    if key not in drums:
        a=h*.5
        prof=[(r,-a),(r,a)] if not rim else [(r-rim,-a),(r,-a+rim),(r,a-rim),(r-rim,a)]
        if bore: prof.extend([(bore,a),(bore,-a)])
        o=turn(name,p,loc,prof,mat,n,rot,bool(bore))
        drums[key]=o.data
        return o
    return obj(name,drums[key],loc,p,rot)

def line(name,p,points,r,mat,closed=False,res=1):
    d=bpy.data.curves.new(P+name,'CURVE')
    d.dimensions='3D'
    d.bevel_depth=r
    d.bevel_resolution=res
    s=d.splines.new('POLY')
    s.points.add(len(points)-1)
    for co,pt in zip(points,s.points): pt.co=(*co,1)
    s.use_cyclic_u=closed
    d.materials.append(M[mat])
    return obj(name,d,ZERO,p)

def label(name,p,loc,body,size,mat,rot=TYPE_Y,scale=1,bold=0):
    d=bpy.data.curves.new(P+name,'FONT')
    d.body=body
    d.align_x=d.align_y='CENTER'
    d.resolution_u=4
    d.size=size
    d.offset=bold
    d.materials.append(M[mat])
    o=obj(name,d,loc,p,rot)
    o.scale.x=scale
    return o

def screw(p,loc,rot=TO_Y,r=.005):
    # Two slightly domed cheeks above a recessed slot. Driver angle follows
    # the individual screw, regardless of the orientation of the panel.
    m=rng.choice(('iron','nickel','zinc','iron'))
    orientation=(Euler(rot).to_matrix()@Matrix.Rotation(rng.uniform(-pi,pi),3,'Z')).to_euler()
    v=[]; f=[]; idx=[]
    for a in range(20):
        v.append((r*cos(a*pi/10),r*sin(a*pi/10),-.28*r))
    for a in range(20):
        v.append((r*cos(a*pi/10),r*sin(a*pi/10),.068*r))
    for j in range(20):
        h=(j+1)%20
        f.append((j,h,h+20,j+20))
        idx.append(0)
    f.extend((tuple(range(20,40)),tuple(reversed(range(20)))))
    idx.extend((1,0))
    n=9
    for s in (1,-1):
        start=len(v)
        for radius,z,gap in [(1,.066,.101),(1,.206,.108),(.91,.314,.14),(.79,.35,.16)]:
            low=math.asin(gap/radius)
            for j in range(n):
                a=low+(pi-2*low)*j/(n-1)
                v.append((s*r*radius*cos(a),s*r*radius*sin(a),r*z))
        for k in range(3):
            for j in range(n):
                a=start+k*n+j
                h=start+k*n+(j+1)%n
                f.append((a,h,h+n,a+n))
                idx.append(int(j==n-1 and k==0))
        f.append(tuple(range(start+3*n,start+4*n)))
        idx.append(0)
    return mesh('Slot head',v,f,[m,'carbon'],loc,p,orientation,indices=idx)

def border(name,p,loc,w,h,r,t,mat):
    x,y,z=loc
    pts=[]
    for k in range(4):
        sx=1 if k in (0,3) else -1
        sz=1 if k<2 else -1
        for j in range(5):
            a=(k+j/4)*pi/2
            pts.append((x+sx*(w/2-r)+r*cos(a),y,z+sz*(h/2-r)+r*sin(a)))
    line(name,p,pts,t,mat,True,0)

def flake(name,p,loc,w,h,mat,angle=0,rot=ZERO):
    """Jagged material exposed where an edge, clasp or shoe wears through."""
    outline=[]
    for i in range(14):
        a=i*pi/7
        u=.5*w*cos(a)*rng.uniform(.79,1.13)
        v=.5*h*sin(a)*rng.uniform(.29,1.38)
        outline.append((u*cos(angle)-v*sin(angle),0,u*sin(angle)+v*cos(angle)))
    return mesh(name,outline,[tuple(reversed(range(14)))],mat,loc,p,rot)

def fastener(p,loc,r=.004,m='zinc',rot=TO_Y):
    return turn('Rivet',p,loc,[(r,-.001),(r,.0006),(r*.78,r*.32),(r*.42,r*.43)],m,12,rot)

def sleeve(name,p,loc,r,h,mat,rot=ZERO,n=24):
    return turn(name,p,loc,[(r*.87,-h*.5),(r,-h*.39),(r,h*.36),(r*.91,h*.48),(r*.72,h*.5)],mat,n,rot)

def faceplate(name,p,loc,w,h,thick,hole,mat):
    # Rectangular face with a genuine inspection aperture in its centre.
    v=[]; f=[]
    for y in [-thick*.5,thick*.5]:
        for outer in [False,True]:
            for i in range(64):
                k=i//16
                t=(i%16)/8-1
                x,z=[(w,h*t),(-w*t,h),(-w,-h*t),(w*t,-h)][k]
                if outer: v.append((x*.5,y,z*.5))
                else:
                    a=(i/16-.5)*pi/2
                    v.append((hole*cos(a),y,hole*sin(a)))
    for i in range(64):
        j=(i+1)%64
        f.extend([(i,i+64,j+64,j),(i+128,j+128,j+192,i+192),
                  (i,j,j+128,i+128),(i+64,i+192,j+192,j+64)])
    return mesh(name,v,f,mat,loc,p,bevel=.00095,seg=2)

def palette():
    def mat(name,color,rough=.45,metal=0,var=0,emit=None):
        m=M[name]=bpy.data.materials.new(P+name)
        m.diffuse_color=(*color,1)
        m.use_nodes=True
        bs=craft.principled(m)
        bs.inputs['Base Color'].default_value=(*color,1)
        bs.inputs['Roughness'].default_value=rough
        bs.inputs['Metallic'].default_value=metal
        if var and name not in ('tin','leader','shelf','replacement','zinc','tarnish'):
            craft.vary(m,hue=.011,value=var,rough=(.13 if name in ('ruby','switch') else .23),scale=17)
        if emit:
            bs.inputs['Emission Color'].default_value=(*emit,1)
            bs.inputs['Emission Strength'].default_value=DIAL_STRENGTH
        return m
    mat('iron',(.105,.091,.074),.44,.65,.3)
    mat('zinc',(.248,.26,.252),.42,.72,.36)
    mat('nickel',(.43,.411,.352),.28,.82,.2)
    mat('brass',(.386,.24,.083),.37,.69,.25)
    mat('carbon',(.018,.016,.014),.68)
    mat('copper',(.61,.224,.087),.29,.83,.19)
    mat('bakelite',(.035,.023,.018),.245,.09,.17)
    mat('wool',(.103,.095,.061),.89,0,.38)
    mat('ruby',(.183,.046,.034),.426,.155,.31)
    mat('oxblood',(.107,.027,.018),.42,.19,.26)
    mat('transfer',(.38,.313,.225),.62,.02,.36)
    mat('mill',(.174,.165,.133),.67,.26,.25)
    mat('letter',(.55,.469,.32),.55,.04,.14)
    mat('bluegrey',(.112,.147,.155),.385,.25,.22)
    mat('slate',(.061,.08,.079),.446,.25,.2)
    mat('switch',(.089,.116,.096),.355,.21,.17)
    mat('EMIT_ammeter_I',(.57,.42,.19),.63,0,0,(.83,.365,.086))
    mat('EMIT_ammeter_II',(.47,.37,.21),.65,0,0,(.69,.301,.101))
    mat('uprights',(.091,.105,.097),.465,.38,.34)
    mat('amber',(.073,.027,.009),.19,.23,.174)
    mat('printing',(.054,.053,.042),.65,0,.33)
    mat('docket',(.342,.266,.167),.8,0,.31)
    mat('chalk',(.36,.361,.263),.79,0,.23)
    mat('lapis',(.068,.105,.149),.386,.32,.41)
    mat('japan',(.034,.039,.033),.31,.51,.24)
    mat('distressed',(.201,.152,.108),.478,.59,.42)
    mat('bluish',(.209,.27,.262),.77,0,.31)
    mat('gummed',(.291,.19,.102),.51,.03,.31)
    mat('oat',(.376,.293,.182),.814,0,.37)
    mat('oldTape',(.118,.068,.039),.339,.02,.39)
    mat('oxide',(.12,.052,.019),.743,.34,.46)
    mat('shelf',(.19,.112,.051),.63,0,.25)
    mat('cut',(.32,.201,.099),.7,0,.19)
    mat('replacement',(.127,.079,.042),.72,0,.28)
    mat('tarnish',(.204,.154,.115),.48,.67,.33)
    mat('tin',(.328,.335,.29),.334,.77,.33)
    mat('blueTin',(.094,.162,.214),.413,.34,.31)
    mat('paper',(.483,.39,.249),.78,0,.26)
    mat('graphite',(.058,.054,.047),.74)
    mat('erasure',(.25,.207,.14),.85)
    mat('kraft',(.32,.166,.048),.405,0,.22)
    mat('card',(.372,.191,.044),.71,0,.225)
    mat('leader',(.197,.101,.047),.31,.26,.19)

    mat('oldCream',(.5,.43,.308),.55)
    mat('edge',(.199,.179,.148),.32,.64,.32)
    mat('oxhide',(.205,.099,.038),.605,.02,.27)
    mat('primer',(.097,.04,.022),.64,.08,.27)
    mat('woolFold',(.296,.272,.181),.91,0,.32)
    mat('patina',(.21,.172,.123),.82,0,.32)
    # A very shallow stipple in sprayed enamel and the nap of the wool.
    for k in ('ruby','oxblood','bluegrey','slate','switch','uprights','woolFold','wool','bakelite','zinc','tarnish'):
        m=M[k]
        textile=k.startswith('wool')
        bs=craft.principled(m)
        nt=m.node_tree
        if textile:
            bs.inputs['Sheen Weight'].default_value=.35
        noise=craft._noise(nt,460 if textile else 243,detail=2.3)
        bp=nt.nodes.new('ShaderNodeBump')
        nt.links.new(noise.outputs['Fac'],bp.inputs['Height'])
        bp.inputs['Distance'].default_value=.00088 if textile else .00038
        bp.inputs['Strength'].default_value=.52 if textile else .21
        nt.links.new(bp.outputs[0],bs.inputs['Normal'])
    for k,col in [('acrylic',(.951,.94,.886)),('yellowLens',(.974,.859,.679))]:
        m=mat(k,(.071,.062,.052),.135,.1)
        nt=m.node_tree
        clear=nt.nodes.new('ShaderNodeBsdfTransparent')
        clear.inputs[0].default_value=(*col,1.)
        gl=nt.nodes.new('ShaderNodeBsdfAnisotropic')
        gl.inputs['Roughness'].default_value=.112
        gl.inputs[0].default_value=(.805,.816,.79,1)
        fr=nt.nodes.new('ShaderNodeFresnel')
        fr.inputs['IOR'].default_value=1.47
        mix=nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(fr.outputs[0],mix.inputs[0])
        nt.links.new(clear.outputs[0],mix.inputs[1])
        nt.links.new(gl.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])

    mat('machined',(.305,.317,.315),.274,.81,.09)
    mat('vinyl',(.097,.062,.033),.35,.13,.17)
    mat('fogged',(.281,.221,.149),.341,.05,.09)
    mat('filmEdge',(.354,.213,.106),.393,.27,.27)
    mat('patent',(.414,.273,.122),.6,0,.145)
    for k in ('shelf','replacement','tin','leader','zinc','tarnish'):
        draw_finish(k)
    craft.grime(M['uprights'],amount=.68,height=.27,seed=3.1)
    craft.grime(M['bluegrey'],amount=.48,height=.19,seed=2.7)
    dial_light('EMIT_ammeter_I')
    dial_light('EMIT_ammeter_II')

def draw_finish(k):
    # Slender mill marks run along the board or around the pressings.
    m=M[k]
    p=craft.principled(m)
    nt=m.node_tree
    L,N=nt.links,nt.nodes
    geo=N.new('ShaderNodeNewGeometry').outputs['Position']
    wood=k in ('shelf','replacement')
    scale=(3.1,91.,159.) if wood else (16.,16.,455.)
    multi=N.new('ShaderNodeVectorMath')
    multi.operation='MULTIPLY'
    multi.inputs[1].default_value=scale
    L.new(geo,multi.inputs[0])
    broad=craft._noise(nt,9.6,detail=3,coords=geo).outputs['Fac']
    grain=craft._noise(nt,1.,detail=3.,coords=multi.outputs[0]).outputs['Fac']
    band=craft._math(nt,'MULTIPLY',grain,.76 if wood else .35)
    patina=craft._math(nt,'MULTIPLY',broad,.24 if wood else .65)
    mix=craft._math(nt,'ADD',band,patina)
    map_range=N.new('ShaderNodeMapRange')
    L.new(mix,map_range.inputs[0])
    map_range.inputs[1].default_value=.31
    map_range.inputs[2].default_value=.69
    t=map_range.outputs[0]
    a,b2={
        'shelf':((.093,.051,.023),(.306,.159,.061)),
        'replacement':((.069,.034,.018),(.211,.103,.048)),
        'tin':((.211,.194,.165),(.438,.439,.398)),
        'leader':((.115,.054,.024),(.242,.142,.054)),
        'zinc':((.171,.169,.155),(.33,.345,.336)),
        'tarnish':((.124,.079,.048),(.305,.235,.166))}[k]
    L.new(craft._mix_color(nt,t,a,b2),p.inputs['Base Color'])
    r=p.inputs['Roughness']
    lo=r.default_value-(.063 if wood else .087)
    L.new(craft._math(nt,'ADD',lo,craft._math(nt,'MULTIPLY',t,.155 if wood else .217)),r)
    if wood or k=='tin':
        bp=N.new('ShaderNodeBump')
        bp.inputs['Distance'].default_value=.0011 if wood else .0002
        bp.inputs['Strength'].default_value=.46 if wood else .135
        L.new(grain,bp.inputs['Height'])
        L.new(bp.outputs[0],p.inputs['Normal'])

def dial_light(key):
    # A little more light along the incandescent strip inside the brow.
    m=M[key]
    p=craft.principled(m)
    nt=m.node_tree
    coords=nt.nodes.new('ShaderNodeTexCoord').outputs['Generated']
    fall=nt.nodes.new('ShaderNodeVectorMath')
    fall.operation='DISTANCE'
    nt.links.new(coords,fall.inputs[0])
    fall.inputs[1].default_value=(.52,1.0,.9)
    fac=craft._math(nt,'MULTIPLY',fall.outputs['Value'],.72)
    c=p.inputs['Emission Color']
    tint=tuple(v*.43 for v in c.default_value[:3])
    nt.links.new(craft._mix_color(nt,fac,tuple(c.default_value),tint),c)

def powder(m):
    # Top-facing returns catch pale carbon dust. The old wipe paths are
    # broad and directional; let the edge roll back to uncoated paint.
    nt=m.node_tree
    N,L=nt.nodes,nt.links
    s=craft.principled(m)
    geom=N.new('ShaderNodeNewGeometry')
    normal=N.new('ShaderNodeSeparateXYZ')
    L.new(geom.outputs['Normal'],normal.inputs[0])
    scale=N.new('ShaderNodeVectorMath')
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(21,63,17)
    L.new(geom.outputs['Position'],scale.inputs[0])
    streak=craft._noise(nt,1.,detail=3.,coords=scale.outputs[0]).outputs['Fac']
    cover=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',streak,.33),2.35,clamp=True)
    up=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',normal.outputs['Z'],.63),2.7,clamp=True)
    mask=craft._math(nt,'MULTIPLY',up,cover)
    c=craft._source(nt,s.inputs['Base Color'])
    rough=craft._source(nt,s.inputs['Roughness'],'VALUE')
    L.new(craft._mix_color(nt,mask,c,(.221,.186,.144)),s.inputs['Base Color'])
    L.new(craft._math(nt,'ADD',rough,craft._math(nt,'MULTIPLY',mask,.338),clamp=True),
          s.inputs['Roughness'])

def case_finish():
    # Enamel chalks at the top edge. Fingers repeatedly polishing the release
    # leave a darker, glossier crescent whose edge is broken by the old stipple.
    m=M['caseFinish']=M['ruby'].copy()
    m.name=P+'caseFinish'
    p=craft.principled(m)
    nt=m.node_tree
    N,L=nt.nodes,nt.links
    co=N.new('ShaderNodeTexCoord').outputs['Object']
    xyz=N.new('ShaderNodeSeparateXYZ')
    L.new(co,xyz.inputs[0])
    height=xyz.outputs['Z']
    wide=craft._noise(nt,17,3,coords=co).outputs['Fac']
    fine=craft._noise(nt,83,2,coords=co).outputs['Fac']
    def blend(a,op,b,cap=False):
        return craft._math(nt,op,a,b,clamp=cap)
    def ramp(value,lo,hi):
        return blend(blend(value,'SUBTRACT',lo),'MULTIPLY',1/(hi-lo),True)
    def mask(point,stretch,lo,hi):
        sub=N.new('ShaderNodeVectorMath')
        sub.operation='SUBTRACT'
        L.new(co,sub.inputs[0])
        sub.inputs[1].default_value=point
        size=N.new('ShaderNodeVectorMath')
        size.operation='MULTIPLY'
        L.new(sub.outputs[0],size.inputs[0])
        size.inputs[1].default_value=stretch
        mag=N.new('ShaderNodeVectorMath')
        mag.operation='LENGTH'
        L.new(size.outputs[0],mag.inputs[0])
        irregular=blend(mag.outputs['Value'],'ADD',blend(fine,'MULTIPLY',.018))
        return ramp(irregular,hi,lo)
    polished=mask((-.016,0,-.099),(1,0,1.45),.018,.084)
    chalk=ramp(blend(height,'ADD',blend(wide,'MULTIPLY',.065)),.118,.173)
    c=craft._source(nt,p.inputs['Base Color'])
    r=craft._source(nt,p.inputs['Roughness'],'VALUE')
    faded=craft._mix_color(nt,blend(chalk,'MULTIPLY',.53),c,(.304,.111,.086))
    rubbed=craft._mix_color(nt,blend(polished,'MULTIPLY',.77),faded,(.097,.021,.016))
    # A crescent under the inspection ferrule has escaped years of wiping.
    soil=mask((.001,0,-.007),(1,0,.92),.028,.068)
    bias=blend(blend(fine,'MULTIPLY',.22),'ADD',.29)
    dusty=craft._mix_color(nt,blend(soil,'MULTIPLY',bias),rubbed,(.049,.023,.014))
    L.new(dusty,p.inputs['Base Color'])
    r=blend(r,'SUBTRACT',blend(polished,'MULTIPLY',.18))
    L.new(blend(r,'ADD',blend(chalk,'MULTIPLY',.15)),p.inputs['Roughness'])

# Left wall. Old case with a spring catch on a hinged bottom tray.
def wool_pack(p):
    # Compressed folds, with rolled fronts visible through the inspection port.
    v=[]; f=[]; idx=[]
    for k in range(5):
        z0=.044*(k-2)-.014
        s=len(v)
        for j in range(13):
            x=(j-6)*.0313
            t=.004*sin(j*.9+k*.52)+.002*sin(2.11*j)
            z=z0+t
            for i in range(18):
                a=2*pi*i/18
                y=.089*math.copysign(abs(cos(a))**.37,cos(a))+.002*sin(2*k+j*.8)
                zz=z+.023*math.copysign(abs(sin(a))**.7,sin(a))
                v.append((x,y,zz))
                if j:
                    q=s+(j-1)*18+i
                    q2=s+(j-1)*18+(i+1)%18
                    f.append((q,q2,q2+18,q+18))
                    idx.append(k%2)
        f.extend((tuple(reversed(range(s,s+18))),tuple(range(s+216,s+234))))
        idx.extend((0,0))
    o=mesh('Wool blanket',v,f,['woolFold','wool'],parent=p,indices=idx)
    for face in o.data.polygons: face.use_smooth=True
    # One darker ash stripe in the section nearest the window
    line('Woven edging',p,[(-.010,.090,.004),(-.009,.093,-.005),(-.006,.092,-.021),(-.001,.086,-.033)],.0016,'wool')

def catch(p):
    flake('Rub under release',p,(.004,.1036,-.100),.075,.025,'primer',.19)
    for k in range(7):
        a=.031+.0018*k
        arc=[(-.005+a*sin(t),.10368,.67*a*cos(t)-.112) for t in [.27+.073*j+k*.05 for j in range(10)]]
        line('Keeper sweep',p,arc,.00032 if k%3 else .00049,'primer' if k%2 else 'edge',res=0)
    for j in range(13):
        flake('Rub',p,(rng.gauss(0,.021),.10372+j*.000012,rng.uniform(-.114,-.090)),rng.uniform(.003,.029),rng.uniform(.0004,.003),'edge',rng.uniform(-.6,.58))
    box('Release plate',p,(0,.1062,-.099),(.055,.005,.033),'oxblood',.002)
    box('Spring latch',p,(0,.113,-.107),(.029,.01,.043),'zinc',.002)
    box('Hook',p,(0,.114,-.127),(.034,.012,.008),'nickel',.001)
    for s in [-1,1]:
        fastener(p,(s*.021,.109,-.099),.003)
    cyl('Keeper',p,(0,.12,-.113),.006,.04,'brass',TO_X,16,.0007)
    line('Pull ring',p,[(.014*cos(a),.129+.006*sin(a),-.128+.015*sin(a)) for a in [i*pi/14 for i in range(28)]],.00215,'nickel',True)
    g=obj('Pull tab',None,(0,.122,-.142),p,(-.136,.134,-.176))
    # The strap folds back on itself around the wire
    line('Welt',g,[(-.009,0,-.005),(-.009,.002,-.038),(.009,.002,-.038),(.009,0,-.005)],.00083,'edge',res=0)
    box('Pull leather',g,(0,0,-.021),(.024,.005,.051),'oxhide',.0024)
    fastener(g,(0,.0028,-.007),.003,'brass')
    label('Release instruction',g,(0,.0029,-.025),'PULL',.008,'oldCream',scale=.83)
    box('Grip edge',g,(0,0,-.046),(.024,.006,.006),'oxblood',.0021)
    # At rest the weight pulls down on the ring. A small, slow disturbance
    # from the partly open door, quite separate from the movement on the rack.
    for t in range(-4,b.TOTAL+7,3):
        gust=.48+.24*sin(.109*t+.65)+.28*cos(.061*t)
        g.rotation_euler.y=.087+gust*(.085*sin(.257*t+.77)+.04*cos(.307*t))
        g.rotation_euler.z=-.174+.176*gust*cos(.299*t+sin(.051*t))
        g.keyframe_insert('rotation_euler',index=1,frame=t)
        g.keyframe_insert('rotation_euler',index=2,frame=t)
    g.animation_data.action.name=P+'Tab swing'
    b.story(g)

def blanket():
    g=obj('Fire blanket',None,b.BLANKET,None,(0,.009, -pi/2))
    wool_pack(g)
    for side in [-1,1]:
        box('Side returns',g,(side*.202,0,0),(.006,.209,.259),'ruby',.0018)
        box('Side laps',g,(side*.196,.105,.002),(.016,.005,.25),'ruby',.0016)
        box('End shadow',g,(side*.187,.104,.001),(.0015,.0015,.244),'oxblood')
        cyl('Hinge',g,(side*.133,-.098,-.126),.005,.091,'iron',TO_X,20,.0008)
    box('Top',g,(0,0,.127),(.405,.21,.006),'ruby',.0025)
    box('Door joint',g,(0,.097,-.121),(.402,.011,.007),'carbon',.001)
    box('Drop tray',g,(0,.001,-.127),(.404,.21,.008),'oxblood',.002)
    box('Lower hem',g,(0,.106,-.127),(.407,.005,.01),'ruby',.0012)
    faceplate('Inspection cover',g,(0,.100,.002),.401,.244,.007,.027,'caseFinish')
    border('Printed hairline',g,(.0005,.10385,.071),.302,.048,.005,.00103,'transfer')
    label('Blanket legend',g,(0,.10407,.071),'FIRE BLANKET',.0445,'transfer',scale=.975,bold=.00034).data.resolution_u=6
    turn('Peep rim',g,(0,.1035,.002),[(.032,-.001),(.031,.001),(.029,.003),(.027,.0035),(.025,.002),(.025,-.007),(.0268,-.007),(.027,-.001)],'oxblood',56,TO_Y,True)
    cyl('Window retainer',g,(0,.104,.002),.027,.002,'edge',TO_Y,56,.0006,.025)
    # A single clear sheet, no nested refraction
    n=48
    mesh('Viewing glass',[(.0256*cos(2*pi*k/n),.104,.002+.0256*sin(2*pi*k/n)) for k in range(n)],[tuple(reversed(range(n)))],'acrylic',parent=g)
    # A crescent of bright steel at the compressed lower left of the jamb.
    for k in range(3):
        line('Beaded rim scuff',g,[(.0292*cos(a),.10698,.002+.0292*sin(a))
                for a in [3.1+k*.375+j*.018 for j in range(14)]],.00044,'edge',res=0)
    catch(g)
    # Double rolled upper seam and the two tabs bolted into the masonry.
    box('Return fold',g,(0,.1032,.127),(.385,.004,.006),'oxblood',.0015)
    for side in (-1,1):
        u=side*.151
        box('Wall ear',g,(u,-.102,.131),(.038,.008,.042),'oxblood',.003)
        cyl('Anchor washer',g,(u,-.097,.142),.008,.0025,'iron',TO_Y,16,.0006)
        cyl('Lag screw',g,(u,-.094,.142),.0056,.005,'edge',TO_Y,6,.0008)
    for x in (-.194,.194):
        for z in (-.094,.096): screw(g,(x,.108,z),r=.0035)
    for _ in range(16):
        x=rng.choice([-.177,-.15,.142,.174])+rng.uniform(-.013,.009)
        flake('Paint loss',g,(x,.10364,rng.choice([.122,-.118])+rng.uniform(-.001,.001)),rng.uniform(.002,.018),rng.uniform(.001,.004),'primer',.09)

    return g

def cabinet_wear(g):
    # Small rubs across the old pad print. A darker stain below the lower screw.
    for j in range(28):
        x=rng.choice((-.097,-.122,.057,.121))+rng.uniform(-.005,.009)
        z=rng.choice((.070,.058,.079))+rng.uniform(-.004,.003)
        flake('Rubbed legend',g,(x,.10426+j*.000004,z),rng.uniform(.002,.012),
              rng.uniform(.00056,.00265),'ruby',-.19+rng.uniform(-.08,.06))
    for s in (-1,1):
        for z in (-.094,.096):
            cyl('Cup washer',g,(.194*s,.10755,z),.0053,.0014,
                'oxblood' if s>0 else 'zinc',TO_Y,n=20,rim=.00032,bore=.0024)
    for j in range(5):
        z=-.102-.0023*j
        flake('Worn enamel',g,(-.194,.10768+j*.000012,z),.006-.00089*j,.005,
              'primer' if j%3 else 'oxblood',.12)

    # The most recent inspection strip was pasted over an older one.
    sticker=obj('Inspection',None,(-.128,.10387,-.067),g,(0,.082,0))
    flake('Glue',sticker,(.004,-.00018,.002),.080,.041,'primer',.16)
    v=[(-.029,0,.015),(.027,0,.015),(.027,0,-.013),(-.012,0,-.014),
        (-.016,.00017,-.010),(-.019,0,-.012),(-.026,.001,-.007),(-.03,.0017,-.004)]
    corrugate('Inspection sticker',sticker,v,[tuple(range(8))],'gummed',.00037)
    label('Inspection seal',sticker,(0,.00044,.008),'CHECKED',.009,'printing',scale=.87)
    box('Seal rule',sticker,(0,.00047,.0035),(.046,.00021,.0009),'primer')
    pencil(sticker,'7/78',lambda u,z:(-u,.0005,z-.004),.029,.008)
    # Dragging the brass ring and sleeves across the lower lip has taken
    # the oxide coat through to the metal in two long, broken strokes.
    for k in range(24):
        x=rng.gauss(.036,.037) if k<15 else rng.gauss(-.13,.017)
        flake('Paint loss',g,(x,.10861+k*.000007,-.125+rng.uniform(-.002,.001)),
              rng.uniform(.003,.024),rng.uniform(.001,.005),'edge' if k%4 else 'primer',rng.uniform(-.19,.14))
    for k in range(3):
        for j in range(7):
            x=.109+.006*j+.003*k
            flake('Paint loss',g,(x,.10367+(j+7*k)*.000005,-.053+.001*j+.003*k),
                  rng.uniform(.002,.009),rng.uniform(.0005,.0024),'primer' if k else 'edge',.18)
    for k in range(2):
        pts=[(.0269*cos(a),.1071,.002+.0269*sin(a)) for a in [k*2.89+.17+j*.092 for j in range(19)]]
        line('Nickel reveal',g,pts,.0011,'iron' if k==0 else 'edge',res=0)

# 0–100 A instruments: the window is one gently crowned reflective sheet.
def meter_lens(p,tag):
    v=[];f=[]
    for j in range(7):
        for i in range(13):
            u,w=i/6-1,j/3-1
            v.append((.0592*u,.02245+.002*(1-u*u)*(1-w*w),.011+.0365*w))
            if i and j:
                a=len(v)-1
                f.append((a-14,a-1,a,a-13))
    o=mesh('Glazing '+tag,v,f,'yellowLens' if tag=='I' else 'acrylic',parent=p)
    for poly in o.data.polygons: poly.use_smooth=True
    for s in [-1,1]:
        box('Glazing rail',p,(s*.0635,.0198,.011),(.009,.009,.081),'bakelite',.002)
    box('Brow',p,(0,.019,.051),(.133,.012,.009),'bakelite',.0028)
    border('Bezel rebate',p,(0,.0227,.011),.119,.071,.004,.00076,'edge')

def graduations(p):
    v=[];f=[]
    for tick in range(0,101,2):
        a=radians(45-.90*tick)
        big=tick%20==0
        h=.009 if big else .0064 if tick%10==0 else .0037
        width=.00103 if big else .00052
        u=len(v)
        for dist,dx in ((.0585-h,-width/2),(.0585,-width/2),(.0585,width/2),(.0585-h,width/2)):
            v.append((dist*sin(a)+dx*cos(a),.01721,-.024+dist*cos(a)-dx*sin(a)))
        f.append((u,u+1,u+2,u+3))
        if big:
            label('Amps',p,(.0642*sin(a),.01726,-.024+.0642*cos(a)),str(tick),.00935,'carbon',scale=.87)
    mesh('Amp divisions',v,f,'carbon',parent=p)
    line('Graduated arc',p,[(.058*sin(a),.0172,-.024+.058*cos(a)) for a in [radians(t) for t in range(-45,46,3)]],.000235,'carbon',res=0)
    label('DC',p,(0,.01729,.007),'A',.012,'carbon')
    box('Direct current',p,(0,.01726,-.0003),(.007,.0001,.00058),'carbon')
    for x in [-.0027,0,.0027]:
        box('DC dot',p,(x,.01726,-.0017),(.0016,.00012,.00048),'carbon')

def needle(g,tag,i):
    root=obj('Needle '+tag,None,(0,.0201,-.024),g)
    profile=[(-.0016,-.006),(-.0017,.006),(-.00057,.016),(-.0005,.044),(-.0008,.048),
             (-.0008,.057),(0,.061),(.0008,.057),(.0008,.048),(.0005,.044),(.00057,.016),(.0017,.006),(.0016,-.006)]
    n=len(profile)
    v=[(x,y,z) for y in [-.00035,.00035] for x,z in profile]
    f=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    f.extend((j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n))
    mesh('Pointer '+tag,v,f,'carbon',parent=root)
    a=radians(45-.9*b.AMPERES[i])
    root.rotation_euler.y=a
    if i==0:
        # A small electrical tremor. No run-out dependency. Hold flyback at bay
        # by keying native transforms slightly beyond the cut handles.
        for f in range(-3,222):
            root.rotation_euler.y=a+.009*sin(.61*f)+.006*cos(1.6*f+sin(f*.077))+.003*sin(.157*f)
            root.keyframe_insert('rotation_euler',index=1,frame=f)
        root.animation_data.action.name=P+'I_ammeter_tremor'

def meter(p,i):
    tag='II' if i else 'I'
    g=obj('Instrument '+tag,None,((1-2*i)*.109,.282,.716),p)
    box('Meter frame '+tag,g,ZERO,(.142,.032,.123),'bakelite',.010,seg=4)
    box('Scale '+tag,g,(0,.016,.011),(.119,.002,.073),'EMIT_ammeter_'+tag,.00085)
    box('Lower bezel '+tag,g,(0,.017,-.04),(.133,.014,.031),'bakelite',.0032)
    graduations(g)
    needle(g,tag,i)
    meter_lens(g,tag)
    label('Arc no.',g,(.041,.0243,-.04),tag,.015,'letter')
    cyl('Pivot',g,(0,.021,-.024),.008,.006,'iron',TO_Y,24,.0007)
    sleeve('Zero adjust',g,(0,.024,-.041),.009,.004,'iron',TO_Y,22)
    screw(g,(0,.026,-.041),r=.0058)
    for x in (-.061,.061):
        screw(g,(x,.024,-.041),r=.0028)

# Vent openings and swaged hoods. A couple have been caught with a shoe or a trolley.
def louvre(p,x,z,bent,j):
    # Pinch each end back towards the vertical sheet. Leading edges
    # of two hoods are bowed inwards at different points along their width.
    segs=[-1,-.99,-.96,-.91,-.83,-.71,-.52,-.32,-.1,.1,.31,.55,.73,.86,.94,.98,1]
    v=[]; f=[]; idx=[]
    cross=[(.00015,.011),(.002,.0103),(.005,.0095),(.008,.0073),
           (.011,.003),(.0122,-.002),(.0123,-.005),(.0113,-.0055),(.006,-.0045),(.00015,-.0065)]
    n=len(cross)
    for k,s in enumerate(segs):
        pinch=min(1.0,.015+(1-s*s)**.5*2.72)
        dent=max(0,1-abs(s-(.32 if j==2 else -.45))*2.4) if bent else 0
        for y,h in cross:
            depth=pinch*y*(1-.61*dent)+.00023
            v.append((.087*s,depth,.7*h+pinch*(h*.3-.70*y*dent)))
        if k:
            for a in range(n-1):
                q=(k-1)*n+a
                f.append((q,q+n,q+n+1,q+1))
                idx.append(1 if a>6 else 2 if bent and a==5 and dent else 0)
    ob=mesh('Bent hood' if bent else 'Pressed louvre',v,f,['bluegrey','carbon','edge'],(x,.2505,z),p,indices=idx)
    for a,face in enumerate(ob.data.polygons):
        if a%(n-1)<5: face.use_smooth=True
    box('Vent well',p,(x,.25075,z-.003),(.170,.0006,.015),'carbon')

def selector(p):
    g=obj('Run selector',None,(0,.292,.722),p)
    cyl('Selector collar',g,ZERO,.030,.005,'nickel',TO_Y,40,.001)
    cyl('Selector base',g,(0,.003,0),.028,.005,'iron',TO_Y,36,.001)
    for a in [-.65,0,.65]:
        box('Detent mark',g,(.028*sin(a),.005,.028*cos(a)),(.0019,.002,.004),'letter',0,(0,a,0))
    label('Range',g,(0,.0004,.043),'I     0     II',.013,'oldCream')
    turn('Selector',g,(0,.005,0),[(.020,0),(.022,.002),(.022,.009),(.019,.013),(.018,.015),(.016,.016)],'bakelite',36,TO_Y)
    rotor=obj('Run handle',None,(0,.022,0),g,(0,.65,0))
    box('Bakelite wing',rotor,(0,.001,0),(.014,.023,.053),'bakelite',.005)
    box('Inlay',rotor,(0,.0125,.016),(.0026,.0007,.012),'oldCream',.00028)
    for x in [-.004,.004]:
        box('Knurl',rotor,(x,.0124,-.009),(.0014,.0014,.022),'iron',.0005)

def rectifier():
    p=obj('DC cabinet',None,(b.POWER_X,b.BACK+.292,b.FLOOR))
    box('Toe',p,(0,0,.027),(.43,.464,.054),'uprights',.005)
    box('Cabinet',p,(0,0,.453),(.475,.494,.81),'bluegrey',.005,seg=3)
    box('Lid shadow',p,(0,0,.851),(.48,.504,.009),'uprights',.003)
    box('Lid',p,(0,0,.857),(.483,.508,.014),'bluegrey',.004,seg=3)
    box('Front skin',p,(0,.247,.455),(.468,.007,.788),'bluegrey',.003)
    box('Control housing seam',p,(0,.251,.716),(.422,.02,.202),'uprights',.007)
    box('Proud control housing',p,(0,.254,.716),(.414,.074,.197),'slate',.009,seg=3)
    for i in range(BANKS): meter(p,i)
    selector(p)
    for i in range(VENTS):
        z=.13+.032*i+(.03 if i>=6 else 0)
        for sign in (-1,1):
            louvre(p,.106*sign,z,(i,sign) in ((2,-1),(9,1)),i)
    for s in [-1,1]:
        for z in (.095,.419,.777): screw(p,(s*.217,.251,z))
        # Removable service access on the sides, screw-flange all round.
        box('Access joint',p,(s*.237,0,.462),(.003,.41,.684),'uprights',.001)
        box('Side access',p,(s*.2384,0,.462),(.0035,.406,.68),'bluegrey',.0013)
        for y in [-.18,.18]:
            for z in [.151,.464,.775]:
                screw(p,(s*.24,y,z),(0,s*pi/2,0),r=.0054)
            screw(p,(s*.215,y,.864),ZERO,.0051)
        for j in range(10):
            flake('Shoe scuffs',p,(s*.17+rng.uniform(-.05,.045),.25065+j*.000008,rng.uniform(.067,.095)),rng.uniform(.006,.04),rng.uniform(.0005,.002),'iron' if j%2 else 'edge',rng.uniform(-.3,.4))
    box('ID plate',p,(0,.2518,.558),(.167,.003,.047),'iron',.0013)
    border('Etched edge',p,(0,.2536,.558),.159,.041,.003,.0006,'brass')
    label('Type',p,(0,.25367,.561),'D.C.  RECTIFIER',.0138,'oldCream')
    label('Rating',p,(0,.25366,.549),'45 - 65 A     38 V',.0065,'letter')
    for x in (-.071,.071): fastener(p,(x,.2538,.558),.003,'brass')

# Fused plant: two enclosed knife switches fed from the overhead wireway.
# Each switch drives a different ammeter bank. Lever I latched UP.
def swing_handle(p,side):
    angle=1.085 if side>0 else -.84
    pivot_z=.030 if side>0 else .011
    q=obj('Lever quadrant',None,(.095*side,.059,pivot_z),p,(0,0,0 if side==1 else pi))
    # Cast step at the axle, pressings behind the steel arm
    sleeve('Pivot boss',q,(.004,0,0),.031,.012,'uprights',TO_X,40)
    cyl('Bearing',q,(.01,0,0),.019,.009,'zinc',TO_X,32,.0015)
    for s in [-1,1]:
        fastener(q,(.009,.001,s*.024),.0035,'nickel',TO_X)
        box('Stop lug',q,(.012,.002*side if side>0 and s>0 else .017*side,.038*s),(.016,.013,.012),'edge',.001)
    # Black restriction plate with pressed letters and a pair of shallow score marks.
    if side>0:
        for z,body in ((.068,'ON'),(-.068,'OFF')):
            box('Handle stops',q,(.001,.008,z),(.0028,.053,.025),'iron',.001)
            label('Knife position',q,(.0026,.008,z),body,.0152,'oldCream',TYPE_X)
            for u in [-1,1]: fastener(q,(.0027,.008+.021*u,z),.00195,'nickel',TO_X)
        for j in range(6):
            a0=rng.uniform(-.74,-.17)
            a1=rng.uniform(.04,.75)
            rad=rng.uniform(.032,.043)
            line('Arm score',q,[(.0001,rad*cos(a),rad*sin(a)) for a in [a0+(a1-a0)*k/14 for k in range(15)]],.00024,'edge',res=0)
    pivot=obj('Switch handle',None,(.108*side,.059,pivot_z),p,(angle,0,0))
    # Forged cheek broadens at either end and has a raised central rib
    outline=[(-.018,-.009),(-.012,-.018),(.011,-.018),(.025,-.012),(.081,-.009),
             (.105,-.012),(.12,-.009),(.124,.006),(.111,.013),(.081,.01),
             (.025,.012),(.011,.018),(-.01,.018),(-.018,.009)]
    n=len(outline)
    v=[(x,y,z) for x in [-.0035,.0035] for y,z in outline]
    f=[tuple(reversed(range(n))),tuple(range(n,n*2))]
    f.extend((j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n))
    mesh('Forged arm',v,f,'zinc',parent=pivot,bevel=.0015,seg=2)
    box('Pressed rib',pivot,(side*.0035,.056,0),(.0026,.072,.009),'nickel',.0012)
    cyl('Hinge washer',pivot,(.005*side,0,0),.013,.003,'iron',TO_X,28,.0006)
    cyl('Hinge bolt',pivot,(.008*side,0,0),.0085,.006,'brass',TO_X,6,.0007)
    # Lustrous, narrow brown moulded grip and reinforcing ferrule
    outer=(0,side*pi/2,0)
    cyl('Ferrule',pivot,(side*.008,.108,0),.012,.01,'edge',outer,28,.0011)
    turn('Bakelite grip',pivot,(side*.010,.108,0),[(.012,0),(.014,.002),(.014,.005),(.013,.007),
        (.012,.011),(.013,.022),(.015,.032),(.016,.035),(.016,.041),(.015,.044),(.012,.0465),(.007,.0476)],
        'bakelite',36,outer)
    cyl('Cap',pivot,(side*.057,.108,0),.0065,.003,'nickel',outer,20,.0008)
    for a in [.015,.018,.021]:
        cyl('Handle rib',pivot,(side*(.010+a),.108,0),.0134,.0014,'bakelite',outer,32,.0005)

def disconnect_shell(p,side):
    # Ghost of the old, slightly larger mounting block
    box('Fixing shadow',p,(-.004,.00085,.004),(.207,.0017,.438),'patina',.0007)
    for x,z in ((-.096,.216),(.093,-.211)):
        cyl('Filled mounting hole',p,(x,.0016,z),.0047,.002,'edge',TO_Y,14)
    for z in [-.191,.191]:
        box('Cleat',p,(0,.005,z),(.179,.01,.055),'uprights',.002)
    box('Fused isolator',p,(0,.060,0),(.19,.104,.414),'switch',.004,seg=3)
    box('Return seam',p,(0,.105,0),(.193,.006,.419),'carbon',.001)
    box('Fold over lid',p,(0,.115,0),(.197,.018,.423),'switch',.0035,seg=3)
    # The push past the box sees the top stampings, primarily in silhouette.
    # Unused concentric knockouts retain a little pale shop dust.
    for j,(u,v,r) in enumerate([(-.043,.060,.021),(.041,.067,.0155)]):
        if side<0 and j==0:
            continue
        stamp=turn('Top knockout',p,(u,v,.207),[(r+.002,-.0004),(r,.00075),
            (r-.0016,.00205),(r-.0028,.00045),(r-.0036,.00028),(r-.0048,.001),
            (r-.006,.0012)],'switch',32)
        stamp.data.materials.append(M['machined'])
        stamp.data.materials.append(M['iron'])
        stamp.data.materials.append(M['patina'])
        for poly in stamp.data.polygons:
            row,seg=divmod(poly.index,32)
            if row in (0,1): poly.material_index=1 if 2+j*3<seg<13+j*5 else 3
            if row in (2,3): poly.material_index=2
        if not j:
            cyl('Knockout step',p,(u,v,.2083),.013,.0016,'slate',n=28,rim=.0005,bore=.0108)
    # A taped circuit ID on the older branch, grease pencil on its twin.
    g=obj('Circuit mark',None,(-.042 if side<0 else .073,.069,.2075),p,(0,0,1.57+.097*side))
    if side<0:
        v=[(-.026,-.012,0),(-.024,-.004,0),(-.027,.004,.0005),(-.025,.012,.0008),
           (.025,.011,.0016),(.023,.003,.0007),(.025,-.001,0),(.026,-.012,0)]
        corrugate('Branch tape',g,v,[(0,7,6,1),(1,6,5,2),(2,5,4,3)],'bluish',.00033)
    for k in range(1 if side>0 else 2):
        u=.011*(k-.5) if side<0 else 0
        line('Stroke',g,[(u-.0007,-.008,.00045),(u-.0001,-.001,.00066),(u+.0008,.007,.00136)],
             .00169,'printing' if side<0 else 'mill',res=0)
    # Narrow skirt, oxides and streaks on the exposed cheek
    box('Fold lip',p,(0,.108,0),(.199,.005,.424),'slate',.0014)
    for j,(z,r) in enumerate([(-.157,.022),(-.114,.014),(.153,.027)]):
        g=obj('Knockout',None,(side*.0945,.057,z),p,(0,side*pi/2,0))
        turn('Stamping',g,ZERO,[(r,0),(r,.00095),(r-.00082,.0018),
            (r-.0017,.0012),(r-.0022,.00058),(r-.003,.00115),(r-.0037,.00125)],'switch',36)
        if j==0:
            cyl('Reducing ring',g,(0,0,.0014),r*.66,.001,'slate',n=32,rim=.0003,bore=r*.61)
    for j,z in enumerate([-.143,.145]):
        box('Hinge web',p,(.084,.125,z),(.031,.002,.037),'switch',.0007)
        cyl('Hinge pin',p,(.099,.12,z),.0023,.067,'nickel',n=12,rim=.0003)
        for i in range(3):
            cyl('Hinge barrel',p,(.099,.12,z+(i-1)*.0205),.0056,.0195,'switch' if i!=1 else 'edge',n=16,rim=.0007)
        fastener(p,(.076,.126,z),.003)
    box('Cover interlock',p,(-.087,.13,-.018),(.022,.012,.048),'zinc',.002)
    box('Latch pawl',p,(-.091,.137,-.017),(.008,.015,.025),'edge',.002)
    cyl('Lock eye',p,(-.091,.146,-.017),.009,.007,'iron',TO_X,22,.001,.005)
    for z in (-.18,.18): screw(p,(-.076,.125,z),r=.004)
    # Vitreous rating plate. No manufacturer's advertising.
    box('Rating plate',p,(0,.125,.077),(.123,.002,.086),'edge',.00092)
    box('Black enamel',p,(0,.1261,.077),(.117,.0006,.079),'carbon')
    for x in [-.053,.053]:
        fastener(p,(x,.1266,.077),.0027,'nickel')
    label('Circuit',p,(0,.12665,.098),'ARC   '+('II' if side<0 else 'I'),.022,'oldCream')
    label('Rating',p,(0,.1267,.074),'60 A    240 V',.0105,'letter')
    label('Fused',p,(0,.1267,.053),'FUSED     3 POLE',.008,'letter')
    for z in (.085,.063):
        box('Data rule',p,(0,.12668,z),(.089,.00014,.0008),'letter')
    for i in range(13):
        y=rng.choice([.015,.098,.062])+rng.uniform(-.005,.004)
        z=rng.choice([.185,-.191,-.024])+rng.uniform(-.012,.009)
        flake('Edge nicks',p,(side*(.0951+i*.000002),y,z),rng.uniform(.002,.012),rng.uniform(.0004,.003),'edge' if i%3 else 'primer',rng.uniform(-.7,1.5),(0,0,-side*pi/2))
    # Two exposed corners show the crimped fold and a narrow broken edge
    # where the cover has tapped against the handle.
    local=random.Random(692+side)
    for k in range(21):
        u=local.choice((-.064,.071,.08,-.033))+local.uniform(-.01,.01)
        a=local.uniform(-.09,.14)
        flake('Edge nicks',p,(u,.118+local.uniform(-.002,.002),.21154+.000004*k),
              local.uniform(.003,.022),local.uniform(.0009,.0036),'iron' if k%4 else 'mill',a,(pi/2,0,0))
    swing_handle(p,side)

def strap(p,x,z):
    # One stamped one-hole galvanized saddle, arched over the conduit.
    m=rng.choice(['edge','edge','zinc','iron'])
    profile=[(-.027,.0012),(-.022,.0012),(-.017,.004)]
    for i in range(13):
        a=pi*i/12
        profile.append((-.016*cos(a),.020+.016*sin(a)))
    profile.extend([(.018,.006),(.022,.002),(.026,.0012),(.047,.0012)])
    n=len(profile)
    v=[(x+dx,y,z+dz) for dz in [-.008,.008] for dx,y in profile]
    f=[(j,j+n,j+n+1,j+1) for j in range(n-1)]
    o=mesh('Conduit saddle',v,f,m,parent=p)
    md=o.modifiers.new('Gauge','SOLIDIFY')
    md.thickness=.0017
    md.offset=0
    screw(p,(x+.035,.0037,z),r=.0054)

def gland(p,x,y,z):
    cyl('Conduit locknut',p,(x,y,z),.020,.012,'iron',n=8,rim=.0014)
    sleeve('Gland shoulder',p,(x,y,z+.009),.019,.022,'zinc',n=20)
    cyl('Thread',p,(x,y,z+.019),.018,.005,'edge',n=24,rim=.0006)

def conduit(p,x):
    for z0,z1 in [(1.803,2.17),(1.046,1.395)]:
        cyl('Steel conduit',p,(x,.020,(z0+z1)/2),.0148,z1-z0,'zinc')
        for j in range(SADDLES//4):
            strap(p,x,z0+(.125+.346*j)*(z1-z0)+rng.uniform(-.007,.007))
        gland(p,x,.020,z1-.013)
    gland(p,x,.020,1.808)
    # Brass clamp screw on the galvanized neck, with a dark lock washer.
    n=obj('Compression screw',None,(x,.02,1.818),p,(0,0,-.91 if x>0 else -.55))
    cyl('Star washer',n,(0,.019,0),.007,.003,'iron',TO_Y,16,.00042)
    cyl('Set screw',n,(0,.022,0),.0057,.006,'brass',TO_Y,6,.00068)
    box('Screw drive',n,(0,.02504,0),(.0089,.00018,.00162),'carbon',0,(0,.26,0))
    # An offset of 89 mm carries each line clear of the back of the lid.
    rad=.063
    t=pi/4
    d=.074
    bend=[(x,.020+rad*(1-cos(a)),1.046-rad*sin(a)) for a in [t*k/12 for k in range(13)]]
    line('Upper elbow',p,bend,.0148,'zinc',res=3)
    x,y,z=bend[-1]
    end=(x,y+d*sin(t),z-d*cos(t))
    line('Offset',p,[bend[-1],end],.0148,'zinc',res=3)
    x,y,z=end
    bend=[(x,y+rad*(cos(a)-cos(t)),z-rad*(sin(t)-sin(a))) for a in [t*k/12 for k in range(12,-1,-1)]]
    line('Lower elbow',p,bend,.0148,'zinc',res=3)
    x,y,z=bend[-1]
    cyl('Tail',p,(x,y,(.86+z)/2),.0148,z-.86,'zinc')
    gland(p,x,y,.868)

def disconnects():
    p=obj('Switchboard',None,(b.POWER_X,b.BACK,b.FLOOR))
    for i in range(BANKS):
        side=1-2*i
        x=.131*side
        g=obj('Disconnect '+('II' if i else 'I'),None,(x,0,1.60-.004*i),p,(0,.004-.009*i,0))
        disconnect_shell(g,side)
        conduit(p,x)
    box('Wireway',p,(0,.046,2.207),(.534,.091,.092),'slate',.004)
    box('Wireway cover',p,(0,.087,2.207),(.539,.018,.098),'switch',.003)
    for x in [-.229,0,.229]:
        screw(p,(x,.097,2.205),r=.005)
    box('Cable trunk to slab',p,(0,.018,.409),(.134,.035,.818),'slate',.002)
    box('Floor boot',p,(0,.020,.024),(.156,.04,.048),'iron',.004)
    box('Trunk throat',p,(0,.046,.737),(.126,.062,.156),'slate',.003)

# Print rack. Angle sections turn around rough-cut 7/8-inch boards.
def punched(p,loc,yaw,front):
    """Both legs of a rolled angle. Slot returns, a bare inner lip and softened corners."""
    v=[]; f=[]; idx=[]; lookup={}
    def vertex(co):
        co=tuple(round(x,7) for x in co)
        if co not in lookup:
            lookup[co]=len(v)
            v.append(co)
        return lookup[co]
    def face(inds,m=0):
        f.append(inds)
        idx.append(m)
    openings=[.089+j*.123 for j in range(16) if not any(abs(h-.089-j*.123-.034)<.03 for h in SHELVES)]
    n=16
    for k,z in enumerate(openings):
        lo=.5*(z+openings[k-1]) if k else .004
        hi=.5*(z+openings[k+1]) if k+1<len(openings) else 2.05
        def edge(i):
            q=i//4
            t=(i%4)/2-1
            return [(.01645,(hi+lo+t*(hi-lo))/2),(-.01645*t,hi),(-.01645,(hi+lo-t*(hi-lo))/2),(.01645*t,lo)][q]
        def oblong(i,margin,y):
            a=pi*(i/8-.25)
            return vertex(((.0048+margin)*cos(a),y,z+(.0062+margin)*sin(a)+.0032*max(-1,min(1,3*sin(a)))))
        # back, throat, front. Outer perimeter is broken only at shelf fixing levels.
        for s in (-1,1):
            for i in range(n):
                j=(i+1)%n
                a,h=edge(i)
                b2,w=edge(j)
                u=vertex((a,.002*s,h))
                v2=vertex((b2,.002*s,w))
                t0=oblong(i,.00125,s*.002)
                t1=oblong(j,.00125,s*.002)
                inside=oblong(i,0,.00135*s)
                other=oblong(j,0,.00135*s)
                face((u,t0,t1,v2) if s>0 else (u,v2,t1,t0))
                face((t0,inside,other,t1) if s>0 else (t0,t1,other,inside),1 if (k%4!=1 and i>8) else 2)
                if s>0:
                    face((inside,oblong(i,0,-.00135),oblong(j,0,-.00135),other),2)
                if i//4 in (0,2):
                    sign=1 if i<4 else -1
                    r1=vertex((sign*.017,.00145*s,h))
                    r2=vertex((sign*.017,.00145*s,w))
                    face((u,v2,r2,r1) if s>0 else (u,r1,r2,v2),int((k+i)%4!=0))
                    if s>0:
                        face((r1,r2,vertex((sign*.017,-.00145,w)),vertex((sign*.017,-.00145,h))))
                elif s>0 and ((4<=i<8 and hi==2.05) or (i>=12 and lo==.004)):
                    face((u,v2,vertex((b2,-.002,w)),vertex((a,-.002,h))))
    mesh('Slotted angle' if front else 'Slotted web',v,f,['uprights','edge','iron'],loc,p,(0,0,yaw),indices=idx)

def rack_post(p,s,t):
    x,y=.518*s,.238*t
    punched(p,(s*.503,y,0),0 if t>0 else pi,True)
    punched(p,(x,t*.219,0),-s*pi/2,False)
    box('Foot',p,(s*.494,t*.209,.003),(.064,.068,.006),'iron',.001)
    for j,z in enumerate(SHELVES):
        m='brass' if j==2 and s==1 else ('iron' if j%2 else 'zinc')
        cyl('Washer',p,(s*.5,t*.24,z-.036),.011,.002,'iron',TO_Y,16)
        cyl('Nut',p,(s*.5,t*.243,z-.036),.007,.007,m,TO_Y,6,.001)
        cyl('Thread end',p,(s*.5,t*.247,z-.036),.0038,.003,'edge',TO_Y,12,.0005)
        cyl('Coach bolt',p,(s*.521,t*.22,z-.035),.007,.005,m,TO_X,12,.0015)
    # The angles are old shelving salvaged from a different bay. Dark vacant
    # mounting slots flank the working levels, bright scrapes sit at hand height.
    # A strip of primer has worn through to bright metal on the aisle-side post.
    if s>0:
        for j in range(24):
            z=.977+rng.uniform(-.04,.29) if j<12 else 1.419+rng.uniform(-.04,.27)
            flake('Worn enamel',p,(.5201+j*.000002,.227*t,z),
                  rng.uniform(.006,.037),rng.uniform(.001,.006),'primer' if j%3 else 'edge',1.47+rng.uniform(-.07,.14),(0,0,-pi/2))
    if t>0:
        for k in range(11):
            z=rng.choice([1.022,.586,1.43])+rng.uniform(-.04,.086)
            flake('Rubbed upright',p,(s*rng.uniform(.488,.508),.2401+k*.000002,z),
                  rng.uniform(.003,.023),rng.uniform(.0008,.004),'edge' if k%3 else 'primer',rng.uniform(-.23,.44))

def shelf(p,j,z):
    m='shelf' if j!=1 else 'replacement'
    if j!=2:
        box('Board',p,(0,0,z-.011),(1.029,.466,.022),m,.0015)
    else:
        # A long splinter has lifted away from the near end.
        profile=[(-.5145,-.233),(.5145,-.233),(.5145,.218),(.48,.22),
                 (.466,.226),(.432,.223),(.414,.225),(.371,.226),
                 (.407,.228),(.381,.231),(.36,.23),(.344,.233),(-.5145,.233)]
        n=len(profile)
        v=[(x,y,zz) for zz in (-.022,0) for x,y in profile]
        f=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        f.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
        mesh('Chipped board',v,f,[m,'cut'],(0,0,z),p,bevel=.00055,seg=2,
             indices=[0,0]+[int(i in [3,4,5,7,9]) for i in range(n)])
    for s in [-1,1]:
        box('Shelf bearer',p,(0,s*.231,z-.036),(1.018,.01,.028),'uprights',.001)
        box('Support lip',p,(0,s*.215,z-.024),(1.013,.028,.004),'uprights',.00085)
        box('Cross tie',p,(s*.502,0,z-.036),(.026,.458,.027),'uprights',.001)
    if j in (1,2,3):
        for k in range(8):
            x=rng.uniform(-.446,.34)
            flake('Edge splinter',p,(x,.2331+k*.000002,z+rng.uniform(-.02,-.002)),rng.uniform(.005,.045),rng.uniform(.0006,.003),'cut' if k%3 else 'iron',rng.uniform(-.06,.06))

def loose_leader(g,r):
    # A springy piece of amber leader extends from the upper spool. Integrate
    # the tangent of the unwinding stock, then turn the width through a
    # quarter twist before the film droops over the shelf.
    count=88
    def ease(t):
        t=max(0,min(t,1.))
        return t*t*(3-2*t)
    def geom(wind):
        v=[]
        angle0=-1.13
        radius=r+b.FILM_T*2.6
        fixed=-angle0*radius
        def frame(u):
            t=u-fixed
            if t<0:
                az=angle0+u/radius
            else:
                az=.415*ease(t/.132)-.82*ease((t-.143)/.176)+wind*.236*ease((t-.106)/.127)
            pitch=1.862*ease((t-.122)/.169)+.041*ease(t/.103)-wind*.324*ease((t-.113)/.14)
            roll=1.55*ease((t-.014)/.126)+.56*ease((t-.137)/.153)
            tangent=Vector((-sin(az)*cos(pitch),cos(az)*cos(pitch),-sin(pitch)))
            across=Vector((cos(az),sin(az),0))
            normal=across.cross(tangent)
            return tangent,across*sin(roll)+normal*cos(roll)
        pt=Vector((radius*cos(angle0),radius*sin(angle0),.01749))
        old=0
        for k in range(2*count+1):
            u=(k//2)*b.PITCH+(k%2)*b.PERF_H
            pt+=frame((u+old)/2)[0]*(u-old)
            old=u
            w=frame(u)[1]
            for off in [-.01749,-.01548,-.01269,.01269,.01548,.01749]:
                v.append(pt+off*w)
        return v
    f=[];ids=[]
    for j in range(count*2):
        for i in range(5):
            if j%2==0 and i in (1,3): continue
            k=6*j+i
            f.append((k,k+6,k+7,k+1))
            ids.append(2 if j in (142,143,144) else 1 if i in (0,4) else 0)
    o=mesh('Coil end',geom(0),f,['fogged','filmEdge','bluish'],parent=g,indices=ids)
    for face in o.data.polygons: face.use_smooth=True
    md=o.modifiers.new('Film stock','SOLIDIFY')
    md.thickness=b.FILM_T
    md.offset=0
    o.shape_key_add(name=P+'At rest')
    flutter=o.shape_key_add(name=P+'Spring')
    for pt,co in zip(flutter.data,geom(1)): pt.co=co
    flutter.slider_min=-1.
    keys=o.data.shape_keys
    keys.name=P+'Leader return'
    for f in range(-4,b.TOTAL+7,2):
        burst=.51+.23*cos(.119*f)+.24*sin(.057*f+.71)
        flutter.value=burst*(.62*sin(.419*f+.67*sin(.066*f))+.33*sin(.547*f+.33))
        flutter.keyframe_insert('value',frame=f)
    keys.animation_data.action.name=P+'Rack leader'
    b.story(keys)

def leader_wrap(g,r):
    # An old leader has acquired a set. Film on two of the cores unwinds
    # just past the splice, its perforations opening up along the loose part.
    v=[]; f=[]; indices=[]
    count=40
    def ring(u,z):
        a=-.51+u/r
        t=u/(count*b.PITCH)
        radius=r+.00043+.017*t**5
        return radius*cos(a),radius*sin(a),z+.0017*t**6
    def ribbon(u0,u1,z0,z1,m):
        n=len(v)
        v.extend([ring(u0,z0),ring(u1,z0),ring(u1,z1),ring(u0,z1)])
        f.append((n,n+1,n+2,n+3))
        indices.append(m)
    for i in range(count):
        u=i*b.PITCH
        e=u+b.PITCH
        t=u+b.PERF_H
        for lo,hi in ((.0001,.002),(.00479,.0302),(.033,.0351)):
            ribbon(u,e,lo,hi,int(lo!=.00479))
        for lo,hi in ((.002,.00479),(.0302,.033)):
            ribbon(t,e,lo,hi,1)
    o=mesh('Perforated leader',v,f,['vinyl','filmEdge'],parent=g,indices=indices)
    # This curl is silhouetted edge-on and needs a real thickness
    mod=o.modifiers.new('Safety base','SOLIDIFY')
    mod.thickness=b.FILM_T
    mod.offset=0

def rolls(p):
    forms=[(-.332,.101,.084,0),(-.316,.089,.077,1),(-.339,.116,.068,2),
           (-.139,.017,.058,0),(-.15,.009,.051,1),(-.056,.154,.069,0)]
    assert len(forms)==ROLLS
    for i,(x,y,r,k) in enumerate(forms):
        g=obj('Leader roll',None,(x,y,SHELVES[3]+.035*k),p,(0,0,rng.uniform(-.62,.69)))
        m=['leader','leader','carbon','paper','leader','iron'][i]
        cyl('Wound leader',g,(0,0,.0175),r,.035,m,n=52,rim=.00037,bore=.026)
        cyl('Core',g,(0,0,.0173),.02615,.0345,'cut' if i%3 else 'oldCream',n=28,rim=.00055,bore=.018)
        if i==2:
            g.rotation_euler.z=0.
            loose_leader(g,r)
        elif i==5:
            leader_wrap(g,r)
        if i not in (0,2,3):
            box('Leader splice',g,(0,r,.0175),(.011,.0014,.033),'kraft' if i%3 else 'paper',.0005)

def rack():
    p=obj('Rack',None,(b.RACK_X,b.BACK+.278,b.FLOOR))
    for s in [-1,1]:
        for t in [-1,1]: rack_post(p,s,t)
    for j,z in enumerate(SHELVES): shelf(p,j,z)
    box('Rear brace',p,(0,-.231,SHELVES[2]+.366),(1.011,.019,.032),'uprights',.001)
    for z in (.32,1.36):
        box('Back strap',p,(0,-.24,z+.175),(1.047,.003,.017),'iron',.0007,(0,-.34,0))
    # R1 closed, R2–4 returned and R5 interrupted. R6 out on I.
    # Values are shelf index, offset on the board, radius and index within stack.
    layout=[
        (2,.228,.002,.19,0),(2,.198,.021,.19,1),(2,.221,.006,.19,2),
        (2,.205,.044,.19,3),(2,.24,.016,.19,4),(2,-.274,.127,.19,0),
        (1,-.261,.021,.187,0),(1,-.244,.045,.181,1),
        (1,-.225,.006,.145,2),(1,-.266,.029,.142,3),
        (1,.219,.022,.145,0),(1,.242,.041,.145,1),(1,.194,.092,.106,2),
        (0,.008,-.006,.141,0)]
    assert len(layout)==CANS
    for i,(j,x,y,r,k) in enumerate(layout):
        can(p,(x,y,SHELVES[j]+.045*k),i,r)
    rolls(p)
    for i in range(CARTONS): carton(p,i)

    returns(p)
    shelf_end_wear(p)
    cement(p)

def returns(p):
    # Local short subjects, in old lacquered trailer cans. Two stand in the
    # shadow on the end of the supplies shelf and lean against the end angle.
    def small(x,y,z,r,h,metal,theta,yaw,number):
        # The two rolled shoulders meet the board first.
        tilt=.00145 if theta else 0
        z += (r-.001)*sin(theta)+h/2*cos(theta)-tilt*.16
        g=obj('Trailer tin '+number,None,(x,y,z),p,(0,theta,yaw))
        half=h*.5
        profile=[(r-.005,-half),(r-.001,-half+.0009),(r-.001,-half+.0028),
           (r-.003,-half+.0044),(r-.003,-.003),(r,-.002),(r,0),(r-.001,.001),
           (r-.001,half-.004),(r-.003,half-.001),(r-.007,half),(r-.011,half-.0008)]
        if theta:
            profile.extend([(r-.018,half-.0008),(r-.021,half-.0036),
                  (.057,half-.0036),(.054,half-.0013),(.048,half-.0013),(.044,half-.0036)])
        o=turn('Beaded return',g,ZERO,profile,metal,64 if theta else 54)
        o.data.materials.append(M['edge' if metal!='tin' else 'distressed'])
        for face in o.data.polygons:
            band=face.index//(64 if theta else 54)
            if band in (1,5,9) and (number!='3' or band==5):
                face.material_index=1
        if theta and number=='B':
            # Torn corner of the last booking docket on the face. Old glue
            # under the crayon, a pale nick where the paper has split.
            face=obj('Booking docket',None,(.002,-.001,half-.00328),g,(0,0,1.84))
            v=[(-.041,-.018,0),(-.04,.018,0),(.011,.02,0),(.019,.01,.0001),
               (.023,.014,.0005),(.026,.005,.001),(.043,.002,.003),(.034,-.017,0)]
            corrugate('Remnant',face,v,[tuple(range(7,-1,-1))],'oat',.00029)
            for j in range(3):
                box('Ticket ruling',face,(-.011,-.012+.0047*j,.00027),(.049,.00092,.00015),'primer')
            label('Return',face,(-.012,.008,.00025),'RETURN',.013,'primer',ZERO)
            # Brown adhesive and the darker, narrower stripe that remains
            # stuck over the shoulder of the open-facing trailer can.
            v=[]; f=[]
            for j,(dr,t) in enumerate([(-.036,half-.003),(-.022,half-.0025),(-.015,half+.0001),
                              (-.007,half+.0005),(-.0005,half-.001),(-.0002,.003),
                              (.0006,.0004),(.0006,-.002),(-.0022,-.006),(-.0021,-half+.004)]):
                for i in range(5):
                    a=-.96+.049*i+.016*sin(j*.61)
                    d=r+dr+sin(i+j)*.00019
                    v.append((d*cos(a),d*sin(a),t+.00041*sin(i*4.314)))
                    if j and i:
                        n=len(v)-1
                        f.append((n-6,n-5,n,n-1))
            corrugate('Old booking seal',g,v,f,'oldTape',.00023)
        elif not theta:
            def mark(u,v):
                a=1.345+u/r
                return ((r-.00026)*cos(a),(r-.00026)*sin(a),v+.009)
            # Broken china marker strokes instead of another paper slip.
            mark_ob=pencil(g,number,mark,.019,.0139,True)
            mark_ob.data.materials[0]=M['chalk']
    small(-.483,-.081,SHELVES[3],.152,.038,'lapis',1.397,0,'A')
    small(-.4255,-.081,SHELVES[3],.119,.044,'distressed',1.318,-.098,'B')
    # Three low dark cans on the bottom board, and a single later return
    # set well off centre on the pile of local shorts.
    small(-.307,.055,SHELVES[0],.167,.045,'blueTin',0,-.114,'2')
    small(-.288,.078,SHELVES[0]+.045,.156,.044,'tarnish',0,-.411,'4')
    small(-.281,.088,SHELVES[0]+.089,.140,.042,'japan',0,-.718,'1')
    small(-.269,.016,SHELVES[1]+.180,.117,.042,'blueTin',0,-.752,'3')

def shelf_end_wear(p):
    # The board ends run left-right in the opening shot. Fractures there
    # follow the plies. Old putty fills the holes of previous shelf brackets.
    rr=random.Random(815)
    for level in (1,2,3,4):
        z=SHELVES[level]
        for j in range(24 if level==3 else 11):
            u=rr.choice([-.13,.013,.122,.168])+rr.uniform(-.039,.032)
            zz=rr.choice([-.003,-.019,-.014])+rr.uniform(-.0013,.001)
            flake('Edge splinter',p,(.51462+j*.000006,u,z+zz),rr.uniform(.009,.075),
                  rr.uniform(.0008,.0037),'cut' if j%3 else 'primer',rr.uniform(-.057,.057),(0,0,-pi/2))
        for center in [-.155,.138]:
            cyl('End grain fixing',p,(.51464,center,z-.011),.004,.0018,'iron',TO_X,12,.00053)
        # Scuff the rolled steel where the machine side is brushed by cans.
        for j in range(13):
            u=rr.choice([.135,-.069,.165])+rr.uniform(-.031,.022)
            flake('Rubbed upright',p,(.51507+j*.000005,u,z-.025-rr.random()*.022),
                  rr.uniform(.009,.047),rr.uniform(.0009,.0037),'edge' if j%2 else 'oxide',
                  rr.uniform(-.111,.081),(0,0,-pi/2))
    # A long abraded return at the exposed corner, in short patches.
    for j in range(31):
        z=rr.choice([.865,.995,1.201,1.433])+rr.gauss(0,.044)
        w=rr.uniform(.009,.044)
        flake('Rubbed upright',p,(-.5182+rr.random()*.004,.24018+.000007*j,z),w,rr.uniform(.0012,.0042),
              ('edge','oxide','mill')[j%3],1.575+rr.uniform(-.044,.04))
    for s in (-1,1):
        for k in range(15):
            z=rr.uniform(.014,.191)
            flake('Rubbed upright',p,(s*.512,.2402+.000005*k,z),rr.uniform(.008,.068),
                  rr.uniform(.001,.01),'oxide' if k%4 else 'edge',rr.uniform(1.4,1.63))
    # Chipped end of the supply shelf, laminate lifting over the return.
    coords=[(-.025,-.004),(.063,-.003),(.098,-.005),(.09,-.009),
        (.122,-.01),(.156,-.014),(.172,-.018),(.096,-.015),(.043,-.008),(.052,-.008)]
    vs=[(.51468,y,z+SHELVES[3]) for y,z in coords]
    vs[4]=(.519,.122,SHELVES[3]-.009)
    vs[5]=(.517,.156,SHELVES[3]-.011)
    corrugate('Lifted veneer',p,vs,[(0,1,9),(1,2,3,8,9),(3,4,7,8),(4,5,6,7)],'cut',.00062)
    for j in range(4):
        line('Split',p,[(.51476,.052,SHELVES[3]-.007-.00035*j),(.516,.104,SHELVES[3]-.010-.001*j),
                (.5148,.171+j*.01,SHELVES[3]-.017-.0002*j)],.00058,'primer',res=0)

# Hand-lettered paper strips. Stroke positions measured in sixths of cap height.
# The same skeleton yields a different trace of graphite on each booking.
CAPS={
    'A':'06 20 46,14 34', 'B':'06 00 30 41 32 03 33 44 45 36 06',
    'C':'40 20 01 05 16 36 45','D':'06 00 20 41 45 26 06',
    'E':'40 00 06 46,03 33','F':'40 00 06,03 33','G':'41 30 10 01 05 16 36 45 43 23',
    'H':'00 06,03 43,40 46','I':'10 30,20 26,16 36','J':'20 40 45 36 16 05',
    'K':'00 06,40 03 46','L':'00 06 46','M':'06 00 24 40 46','N':'06 00 46 40',
    'O':'10 30 41 45 36 16 05 01 10','P':'06 00 30 41 42 33 03',
    'Q':'10 30 41 45 36 16 05 01 10,24 46','R':'06 00 30 41 42 33 03,23 46',
    'S':'41 30 10 01 02 33 44 45 36 16 05','T':'00 40,20 26',
    'U':'00 05 16 36 45 40','V':'00 26 40','W':'00 16 23 36 40','X':'00 46,40 06',
    'Y':'00 23 40,23 26','Z':'00 40 06 46',"'":'20 11','/':'40 06',
    '1':'02 20 26,06 46','2':'01 10 30 41 42 06 46','3':'00 40 13 33 44 45 36 16 05',
    '4':'30 04 44,30 36','5':'40 00 03 22 43 45 36 06','6':'40 20 01 05 16 36 45 44 33 03',
    '7':'00 40 16','8':'13 01 10 30 41 33 13 04 05 16 36 45 44 33',
    '9':'46 41 30 10 01 02 13 43','0':'10 30 41 45 36 16 05 01 10','-':'03 43'
}

def pencil(p,title,mapper,w,h,marker=False,washed=False):
    v=[]; f=[]; idx=[]
    dx=w/len(title)
    slant=rng.uniform(.042,.44)
    for n,c in enumerate(title):
        if c not in CAPS: continue
        x0=(n-.5*len(title)+.05+.064*sin(n*4.71+slant))*dx
        height=h*rng.uniform(.77,1.125)
        z0=height*.5+rng.uniform(-.111,.109)*h+.072*h*sin(n*.73)
        for stroke in CAPS[c].split(','):
            pts=[]
            for token in stroke.split():
                x,z=map(int,token)
                pts.append((x0+(x+slant*(4-z)+rng.uniform(-.25,.25))*dx/6.4,
                            z0-height*(z+rng.uniform(-.23,.23))/6))
            for (x,z),(u,r) in zip(pts,pts[1:]):
                length=max(.00001,math.hypot(u-x,r-z))
                s=rng.uniform(.068,.105)*h if marker else rng.uniform(.052,.098)*h
                du,dr=(u-x)*s/length,(r-z)*s/length
                a=len(v)
                v.extend([mapper(x-du+dr,z-dr-du),mapper(x-du-dr,z-dr+du),
                          mapper(u+du-dr,r+dr+du),mapper(u+du+dr,r+dr-du)])
                f.append((a,a+1,a+2,a+3))
                idx.append(1 if washed and rng.random()<.79 else 0)
    if marker and title=='6':
        a=len(v)
        v.extend([mapper(x,z) for x,z in [(-w*.53,-h*.66),(-w*.53,-h*.78),(w*.54,-h*.73),(w*.55,-h*.57)]])
        f.append((a,a+1,a+2,a+3))
        idx.append(0)
    return mesh('Reel mark' if marker else 'Graphite title',v,f,['graphite','erasure'],parent=p,indices=idx)

def can_slip(p,i,r):
    short=i>=6
    w=rng.uniform(.094,.122) if short else rng.uniform(.146,.172)
    w*= {1:.843,3:.875,4:1.082,6:.8,7:.765,8:.88,9:1.074}.get(i,1.)
    h=rng.uniform(.015,.021) if short else (.019,.015,.020,.017,.0205,.022)[i]
    z0=.021 if i==5 else .0324
    skew=rng.uniform(-.018,.018)+{0:-.024,2:.012,3:-.024,4:-.011,5:.027,6:-.035,8:.048}.get(i,0)
    phase=rng.uniform(0,pi)
    rr=r+(.00033 if i in FLUTED else -.00255 if i==5 else -.00012 if i%3 else -.00094)
    peel=rng.uniform(.011,.018) if i in (0,4,5,8,10) else 0.
    def position(u,v,d=0):
        a=pi/2+u/r
        corner=max(0,abs(u)*2/w-.74)**2*15
        lift=corner*peel*(1 if (u>0)==(i not in (4,8)) else .051)*(.67-v/h*.57)
        radius=rr+d+lift+.00022*sin(120*u+phase)
        return (radius*cos(a),radius*sin(a),z0+v+skew*u+.0003*sin(34*u+phase)-.61*lift)
    v=[];f=[]
    for j in range(33):
        u=w*(j/32-.5)
        for k in range(4):
            x=u+rng.uniform(-.0016,.0013) if j in (0,32) else u
            z=h*(k/3-.5)+(rng.uniform(-.0005,.0005) if k in (0,3) else 0)
            v.append(position(x,z))
            if j and k:
                a=len(v)-1
                f.append((a-5,a-1,a,a-4))
    stock=('patent','bluish','oat','paper','paper','oat','patent','bluish','oat',
           'paper','oldCream','patent','oat','paper')[i]
    o=mesh('Paper title R%d'%(i+1) if i<6 else 'Short title slip',v,f,stock,parent=p)
    md=o.modifiers.new('Paper stock','SOLIDIFY')
    md.thickness=.00027
    md.offset=-1
    body=SHORTS[i-6] if short else b.FILM_TITLE
    pen=lambda u,z:position(u-(.009 if i<6 else 0),z,.00041)
    pencil(p,body,pen,w-(.038 if not short else .017),.0093 if not short else .0107,washed=i in ERASED)
    if not short:
        pencil(p,str(i+1),lambda u,z:position(u+w*.397,z,.00048),.014,.0127,True)

def tape_bridge(p,i,r):
    # Adhesive follows the rounded shoulder, with a folded top corner.
    angle={0:1.018,4:2.245,6:1.001,8:.967}[i]
    path=[(-.014,-.0002),(-.006,-.0003),(-.0027,.003),(-.0025,.017),
          (.0003,.02),(.0005,.022),(-.00078,.024),(-.00075,.042),
          (-.004,.04545),(-.02,.0454),(-.034,.0456),(-.038,.0466)]
    v=[];f=[]
    for j,(dr,z) in enumerate(path):
        for k in range(6):
            a=angle+((k-2.5)*.006+z*.067)/(r+dr)
            radius=r+dr+rng.uniform(-.00009,.00029)+(.00129 if i in FLUTED and .024<=z<=.042 else 0)
            zz=z+rng.uniform(-.00027,.00027)
            if j==len(path)-1:
                zz+=.005*(k/5)**2
                radius+=rng.uniform(-.003,.002)
            v.append((radius*cos(a),radius*sin(a),zz))
            if j and k:
                a=len(v)-1
                f.append((a-7,a-6,a,a-1))
    o=mesh('Tape bridge',v,f,{0:'oldTape',4:'gummed',6:'kraft',8:'oldTape'}[i],parent=p)
    md=o.modifiers.new('Gum','SOLIDIFY')
    md.thickness=.00021

def flutes(p,r,metal):
    # Short impressed ovals stamped into the finger band.
    v=[];f=[]
    count=round(r*830)
    for j in range(count):
        a=2*pi*j/count
        start=len(v)
        for z,width,h in ((.025,.0017,.00024),(.027,.00236,.00115),(.036,.00236,.00115),(.038,.0017,.00026)):
            for k in (-1,0,1):
                t=a+width*k/r
                radius=r-.00128+h*(1 if k==0 else .085)
                v.append((radius*cos(t),radius*sin(t),z))
        for u in range(3):
            for j2 in range(2):
                q=start+u*3+j2
                f.append((q,q+1,q+4,q+3))
    mesh('Stamped flutes',v,f,metal,parent=p)

def trapped_paper(g,r):
    # Someone left the folded end of the old exchange tally between R3 and R4.
    # Wind catches the creased free corner but the curl stays at rest.
    v=[]; f=[]
    path=[(-.041,.04483),(-.022,.045),(-.005,.0451),(.001,.0443),
          (.005,.042),(.008,.036),(.010,.024),(.014,.012),(.018,.003),(.02,-.006),
          (.019,-.012),(.018,-.0145),(.015,-.023)]
    for j,(extra,z) in enumerate(path):
        t=j/(len(path)-1)
        for k in range(9):
            u=(k-4)/4
            angle=.994+(u*.021-.006*t+.004*sin(7*t))/r
            rad=r+extra+.0011*sin(u*4+t*2)*t+.005*u*t**3
            h=z+.0037*u*t+.0011*cos(4*u+t)*t
            fold=max(0.,(t-.75)*4+u*.64-.79)
            rad+=.0098*fold
            h+=.013*fold+.0027*u*t
            if j==len(path)-1: h+=.0017*sin(k*2.6)+(.004 if k==2 else 0)
            v.append((rad*cos(angle),rad*sin(angle),h))
            if j and k:
                a=len(v)-1
                f.append((a-10,a-1,a,a-9))
    o=corrugate('Tally corner',g,v,f,['docket','gummed'],.0002)
    for poly in o.data.polygons:
        j,k=divmod(poly.index,8)
        if j==10 and k in (1,2,3,4,5,6):poly.material_index=1
        poly.use_smooth=True
    paper_motion(o,9,4,.998,.22,1.1)

def wear_can(g,i,r):
    # Directional scrapes avoid a freckled noise map on the tin; a can is
    # spun on the shelf, leaving partial arcs and occasional nicks.
    local=random.Random(SEED+31*i)
    v=[]; f=[]; idx=[]
    for k in range(22 if i<=5 else 8):
        z=local.uniform(.0065,.0179)
        a=local.uniform(.21,2.8)
        width=local.uniform(.0003,.0015)
        length=local.uniform(.005,.073)
        tilt=local.uniform(-.04,.045)*length
        mid=local.choice([0,1,1,2])
        for j in range(7):
            t=j/6
            angle=a+t*length/r
            w=width*sin(t*pi)*local.uniform(.36,1.)
            rad=r-.00306
            for s in [-1,1]:
                v.append((rad*cos(angle),rad*sin(angle),z+tilt*t+w*s/2))
            if j:
                a0=len(v)-4
                f.append((a0,a0+2,a0+3,a0+1))
                idx.append(mid)
    mesh('Skid marks',v,f,['edge','machined','nickel'],parent=g,indices=idx)

def exchange_mark(p):
    # Slivers left by a peeled paper patch on the lid and a faint glue line.
    v=[];f=[]
    for j in range(17):
        u=(j-8)/8
        for k in range(2):
            x=-.021+.059*u
            y=.018+.034*k+.014*u+.0021*sin(29*u)
            if k: y+=.0025*sin(12*u)+.007*cos(u*11)
            else: y+=.012+.009*sin(5*u)
            v.append((x,y,-.00034))
        if j:
            a=len(v)-4
            f.append((a,a+2,a+3,a+1))
    mesh('Exchange paper remnant',v,f,'patent',parent=p)
    for j in range(5):
        x=.047+.005*j
        line('Adhesive mark',p,[(x,.056-.0036*j,-.00032),(x+.015,.06-.0045*j,-.00032)],.00041,'tarnish',res=0)

def can(p,loc,i,r):
    yaw=[-.97,-1.353,-.731,-1.031,-1.355,-.70,-.335,-1.06,-.084,-.603,.21,-.98,.08,-.49][i]
    g=obj('Print tin R%d'%(i+1) if i<6 else 'Short tin %02d'%(i-5),None,loc,p,(0,0,yaw))
    metal=['tin','lapis','tin','tarnish','zinc','tin','tin','blueTin','distressed','japan','tarnish','zinc','tin','tarnish'][i]
    base=[(r-.008,0),(r-.005,.0004),(r-.0032,.002),(r-.0024,.0032),(r-.0025,.0045),(r-.0032,.0052)]
    if i==5:
        # Empty tray. A flattened section of the turned-in bead catches a crescent of light.
        base.extend([(r-.0032,.036),(r-.0021,.037),(r-.0024,.039),(r-.004,.0395),
                     (r-.0053,.038),(r-.0045,.035),(r-.0045,.005),(r-.008,.0018),
                     (r-.024,.0018),(r-.028,.003),(r-.032,.003),(r-.036,.0018),
                     (.058,.0018),(.054,.003),(.049,.003),(.045,.0018)])
    elif i<5:
        # These stay shut through the sequence but the print is accounted for.
        base.extend([(r-.0032,.037),(r-.0036,.038),(r-.0046,.038),
                     (r-.0046,.004),(r-.008,.0017)])
    else: base.extend([(r-.0032,.019),(r-.0036,.022)])
    if i<6:
        g['title']=b.FILM_TITLE
        g['print_state']=('threaded on II','stored','stored','stored','on rewind bench','running on I')[i]
        if 1<=i<=3:
            cyl('Stored roll',g,(0,0,.0192),(.174,.178,.176)[i-1],b.FILM_W,
                'vinyl',n=44,bore=.038,rim=.00045)
            cyl('Print core',g,(0,0,.0192),.038,.0349,'cut',n=24,bore=.017)
    segments=CAN_SEGMENTS if i<6 else 64
    shell=turn('Lower shell',g,ZERO,base,metal,segments,kink=i==5)
    if i in (5,6,8):
        shell.data.materials.append(M['nickel' if i==5 else 'edge'])
        for face in shell.data.polygons:
            row,col=divmod(face.index,segments)
            if (row in (6,7,8) if i==5 else row in (1,2)) and (7<=col<=18 or 22<=col<=25):
                face.material_index=1
    # Deeper slip lids on the old returns, twin raised bands on the plain ones.
    h=.026 if i in FLUTED else .0245+.001*(i%3)
    edge=[(r-.002,-h),(r-.0006,-h+.0003),(r,-h+.0014),(r-.0002,-h+.0025),
          (r-.0013,-h+.0037)]
    if i not in FLUTED and i%3!=0:
        edge.extend([(r-.0013,-.012),(r-.00055,-.010),(r-.00055,-.009),(r-.0013,-.0075)])
    top=[(r-.0013,-.004),(r-.002,-.002),(r-.004,-.0005),(r-.007,0),(r-.013,0),
         (r-.016,-.0015),(r-.023,-.0015),(r-.026,-.00055)]
    # The feature cans have removable, hollow lids.
    inner=[(r-.025,-.0014),(r-.016,-.0025),(r-.01,-.0011),(r-.006,-.0011),
               (r-.003,-.0033),(r-.0026,-.005),(r-.0026,-h)]
    if i<5:
        inner=[(r-.006,-.0016),(r-.0026,-.005),(r-.0026,-h)]
    if i==5:
        # The R6 lid rests on the board, leaning on the rear brace.
        lid=turn('R6 detached lid',p,(loc[0]-.028,-.1439,loc[2]+r*cos(.193)+h*sin(.193)-.0009),
             inner+edge+top,metal,104,(-pi/2+.193,0,-.25))
        exchange_mark(lid)
    else:
        lid=turn('Slip top',g,(0,0,.045),(inner if i<5 else [])+edge+top,metal,segments)
        # Flattened lower beads at three impact sites, several turns of
        # silver exposed along the rim where tins have scraped together.
        if i in (1,3,7,9):
            hit={1:2.041,3:1.698,7:2.033,9:.963}[i]
            for vert in lid.data.vertices:
                x,y,z=vert.co
                fac=max(0,1-abs(math.atan2(y,x)-hit)*6.7)*max(0,(-z-.011)/.014)
                vert.co.z+=.0049*fac
                vert.co.x-=.0017*fac*cos(hit)
                vert.co.y-=.0017*fac*sin(hit)
        lid.data.materials.append(M['oxide' if i in (3,6,8,12) else 'edge'])
        j0=3 if i<5 else 0
        for poly in lid.data.polygons:
            row,col=divmod(poly.index,segments)
            if row in (j0+1,j0+2) and sin(.46*col+i)+.61*sin(1.11*col)>.18:
                poly.material_index=1
        if i in FLUTED: flutes(g,r,metal)
    can_slip(g,i,r)
    if i in BRIDGED: tape_bridge(g,i,r)
    wear_can(g,i,r)
    if i==2: trapped_paper(g,r)
    if i==5: booking_slip(g,r)

def booking_slip(g,r):
    # Carbon copy of the shipping advice, caught over the edge of the
    # open can. The inner fold rests on the floor of the can and the tab
    # hangs free of the shelf. Narrow printed rules follow the creases.
    gl=obj('Waybill',None,ZERO,g,(0,0,2.178))
    path=[(-.103,.0037),(-.071,.0035),(-.046,.0035),(-.033,.008),
          (-.022,.019),(-.018,.034),(-.012,.045),(-.006,.0468),
          (.001,.0441),(.0035,.0399),(.004,.028),(.005,.019),
          (.009,.010),(.014,.002),(.015,-.004),(.016,-.012),
          (.017,-.02),(.017,-.022),(.016,-.029),(.014,-.031),
          (.012,-.046),(.010,-.053)]
    v=[]; f=[]; idx=[]
    for j,(d,z) in enumerate(path):
        fall=max(0.,(j-9)/(len(path)-10))
        for k in range(11):
            t=k/5-1
            u=.026*t-.008*fall+.002*sin(j*.309)
            rad=r+d+.004*fall*t+.0023*sin(5*t-j*.31)*fall
            h=z+.006*t*fall+.0041*(t+.55)**2*fall**4
            rad+=.0035*fall*max(0.,sin(2.7*t+.84))+.006*max(0,fall+t*.48-.93)
            if j==len(path)-1:
                h+=.0032*sin(4*k)+(.011 if k==1 else .0)
            v.append((rad*cos(u/r),rad*sin(u/r),h))
            if j and k:
                a=len(v)-1
                f.append((a-12,a-1,a,a-11))
                idx.append(1 if (j in (17,19) and 1<k<10) else 0)
    o=corrugate('Slipped tally',gl,v,f,['bluish','printing'],.00024)
    o.data.polygons.foreach_set('material_index',idx)
    for poly in o.data.polygons:poly.use_smooth=True
    paper_motion(o,11,10,0,.44,.17)

def paper_motion(o,cols,fixed,azimuth,bend,phase):
    # Lay the strip out a row at a time, preserving the length of each
    # paper fibre as it turns with the air. Only the free part can move.
    basis=o.shape_key_add(name=P+'Rest')
    fan=o.shape_key_add(name=P+'Lift')
    twist=o.shape_key_add(name=P+'Twist')
    keys=o.data.shape_keys
    keys.name=o.name+' flex'
    twist.slider_min=-1
    rows=len(basis.data)//cols
    radial=(cos(azimuth),sin(azimuth),0)
    tangent=(-radial[1],radial[0],0)
    for j in range(fixed+1,rows):
        t=(j-fixed)/(rows-1-fixed)
        for k in range(cols):
            u=k/(cols-1)-.5
            idx=j*cols+k
            dv=basis.data[idx].co-basis.data[idx-cols].co
            for key,axis,a in ((fan,tangent,-bend*(1.+.26*u)),(twist,radial,.44*bend)):
                mat=Matrix.Rotation(a*sin(t*pi*.64),3,axis)
                key.data[idx].co=key.data[idx-cols].co+mat@dv
    for f in range(-4,b.TOTAL+7,2):
        # This air movement is upstream of the film. No changeover cue.
        q=f+phase*19
        pulse=.5+.26*sin(q*.076)+.22*sin(q*.137+phase)
        fan.value=.035+.94*pulse*(.62+.24*sin(.317*q)+.135*cos(.494*q))
        twist.value=(.35+.65*pulse)*(.66*sin(.212*q+phase)+.31*sin(.447*q))
        fan.keyframe_insert('value',frame=f)
        twist.keyframe_insert('value',frame=f)
    keys.animation_data.action.name=o.name+' draught'
    b.story(keys)

def corrugate(name,g,v,f,m,th=.0013):
    o=mesh(name,v,f,m,parent=g)
    mod=o.modifiers.new('Board thickness','SOLIDIFY')
    mod.offset=0
    mod.thickness=th
    return o

def rod(p,x,y,z,r,l,yaw):
    g=obj('Spare carbon',None,(x,y,z),p,(0,0,yaw))
    cyl('Copper jacket',g,(0,-.0045,0),r,l-.009,'copper',TO_Y,18,.00036)
    turn('Carbon tip',g,(0,l/2-.009,0),[(r-.00013,0),(r-.00018,.006),
         (r-.0003,.0074),(r-.0007,.009)],'carbon',16,TO_Y)

def cement(p):
    # An opaque dark amber stock bottle among the expendables. The residue
    # lives on the cap shoulder, the type follows a wrinkled paper cylinder.
    g=obj('Cement pot',None,(.037,.026,SHELVES[3]),p,(0,0,.21))
    turn('Brown glass',g,ZERO,[(.028,0),(.032,.0017),(.033,.006),(.033,.072),
        (.032,.077),(.03,.081),(.026,.084),(.017,.089),(.016,.092),(.016,.098),
        (.018,.099),(.018,.102)],'amber',36)
    cyl('Drip',g,(0,0,.095),.017,.0032,'distressed',n=28,rim=.0009)
    cyl('Cap ferrule',g,(0,0,.098),.0195,.004,'iron',n=30,rim=.0005)
    cyl('Stopper',g,(0,0,.1068),.020,.0162,'bakelite',n=36,rim=.0015)
    v=[];f=[]
    for j in range(32):
        a=j*2*pi/32
        for t,h in ((-.035,0),(0,.00092),(.035,0)):
            for z in (.101,.113):
                v.append(((.0199+h)*cos(a+t),(.0199+h)*sin(a+t),z))
        k=len(v)-6
        f.extend([(k,k+2,k+3,k+1),(k+2,k+4,k+5,k+3)])
    mesh('Ribbed closure',v,f,'bakelite',parent=g)
    def paper(u,z,d):
        a=u/.033
        lift=.003*max(0.,(a-1.33)*3)**3
        t=.03325+lift+d
        return (t*cos(a),t*sin(a),.043+z-.00072*a)
    v=[];f=[];ms=[]
    for j in range(27):
        u=(j/26-.5)*.106
        for n,z in enumerate([-.025,-.022,-.020,-.012,-.008,.008,.012,.019,.022,.025]):
            v.append(paper(u,z+(.0014*sin(j) if n==9 else 0),0))
            if j and n:
                k=len(v)-1
                f.append((k-11,k-1,k,k-10))
                ms.append(1 if n in (2,8) else 2 if n==5 else 0)
    lbl=corrugate('Product paper',g,v,f,['oat','primer','printing'],.00022)
    lbl.data.polygons.foreach_set('material_index',ms)
    ink=pencil(g,'CEMENT',lambda u,z:paper(u,z,.00056),.06,.0095)
    ink.data.materials[0]=M['oldCream']

def side_print(g,i,w,h,d,m,stripe):
    # The camera looks down the narrow end of the rack. Side printing
    # repeats the stock size here for a projectionist with a shelf full.
    x=w+.00025
    y=-.018 if not i else -.010
    box('Polarity patch',g,(x,-d*.806,h*.482),(.00022,.047,.0205),'oxblood' if not i else 'printing')
    label('Carbon grade',g,(x+.00021,-d*.806,h*.475),'POS' if not i else 'NEG',.014,'oat',TYPE_X)
    label('Carton side ink',g,(x+.0002,y+.014,h*.46),'ARC  CARBONS',.024 if not i else .0194,'printing',TYPE_X,1.09 if not i else 1.008,.00022)
    label('Rod size',g,(x+.00024,.809*d,h*.47),'8 mm' if not i else '7 mm',.012,stripe,TYPE_X)
    for a in (1,-1):
        box('Carton side keyline',g,(x+.00006,y+.014,h*.46+.0109*a),(.0003,d*1.19,.00094),stripe)
    rr=random.Random(603+i)
    for j in range(32):
        t=rr.choice([-.944,.96,.365,-.39])
        u=d*t+rr.uniform(-.0055,.0055)
        z=rr.choice([h-.003,.002,h*.425])+rr.uniform(-.002,.001)
        flake('Fibre',g,(x+.00051+j*.000002,u,z),
             rr.uniform(.002,.021),rr.uniform(.00043,.0024),'oat' if j%3 else 'mill',
             rr.uniform(-.44,.36),(0,0,-pi/2))
    for t in [-1,1]:
        y=t*d
        for k in range(2):
            line('Carton pinch',g,[(x+.00022,y-.025*t,.001), (x+.00026,y-.009*t,h*.21+.004*k),
                 (x+.00024,y-.004*t,h*.5+.005*k),(x+.00024,y-t*(.001+.006*k),h-.003)],
                 .00071,'gummed' if k else 'primer',res=0)
        # End flaps folded over the short corner, a missing bite from one.
        if t<0: continue
        pts=[(x,d-.005,.003),(x+.001,d+.018,.006),(x+.0013,d+.016,h*.48),
             (x+.0016,d+.02,h*.57),(x-.002,d+.014,h-.005),(x,d-.006,h-.002)]
        corrugate('Frayed tuck',g,pts,[(0,1,2,5),(2,3,4,5)],m,.0011)
    # One short raised flap pulled apart at the glue line.
    if i:
        v=[];f=[]
        for j in range(6):
            t=j/5
            y=d-.072*t
            for k in range(3):
                a=k/2
                v.append((x-.002+.006*a*t*t,y+.003*a,h-.003+.011*a*t**1.3+.0012*sin(j*4)))
                if j and k:
                    n=len(v)-1
                    f.append((n-4,n-1,n,n-3))
        corrugate('Lifted seam',g,v,f,'docket',.00068)

def carton(p,i):
    # Flat cartons for 14 inch 8 mm positives and 9 inch 7 mm negatives
    g=obj('Carbon carton '+('negative' if i else 'positive'),None,
          ((.151,.015,SHELVES[3]) if i==0 else (.302,.037,SHELVES[3])),p,(0,0,.089 if not i else -.147))
    length=(.356,.229)[i]
    radius=(.004,.0035)[i]
    w,h,d=(.047,.044,.182) if not i else (.042,.038,.118)
    m='card' if not i else 'paper'
    stripe='graphite' if not i else 'oxblood'
    box('Bottom card',g,(0,0,.0008),(w*2,d*2,.0016),m,.0005)
    box('End wall',g,(0,-d,h/2),(w*2,.0018,h),m,.0005)
    for s in [-1,1]:
        box('Side folds',g,(s*(w-.0007),0,h/2),(.0016,d*2,h),m,.0005)
        box('Overlap',g,(s*(w+.00019),-.003,h*.83),(.0005,d*1.936,.011),m)
    # Top panel with stamped half-round thumb cut and pulled corners
    v=[];f=[];idx=[]
    for j in range(29):
        x=w*(j/14-1)
        y=d-sqrt(max(0,.015**2-x**2))+rng.uniform(-.0006,.0006)
        wear=rng.uniform(-.002,.0014)+.002*(x/w)**3
        for u in [-d,.33*d,d-.024,y]:
            v.append((x,u,h+wear*max(0,(u-d+.024)/.024)))
        if j:
            for k in range(3):
                t=(j-1)*4+k
                f.append((t,t+4,t+5,t+1))
                idx.append(int(10<j<=18))
    corrugate('Diecut carton',g,v,f,[m,stripe]).data.polygons.foreach_set('material_index',idx)
    side_print(g,i,w,h,d,m,stripe)
    # Inverted relative to the bench, to be read from within the aisle
    label('Carton print',g,(0,-.009,h+.00092),'ARC  CARBONS',.022 if i==0 else .019,
          'paper' if not i else 'oldCream',(0,0,pi/2),scale=1.19,bold=.00032)
    label('Carton polarity',g,(.023,-.012,h+.00098),'8 mm   POSITIVE' if not i else '7 mm   NEGATIVE',.009,stripe,(0,0,pi/2))
    label('Storage',g,(-.021,-.058,h+.0009),'KEEP DRY',.006,'carbon',(0,0,pi/2))
    # Folded end flap, crimped and slumping just beyond the board edge.
    v=[]; f=[]
    for k in range(10):
        x=(k/4.5-1)*(w-.001)
        jitter=rng.uniform(-.0007,.0007)
        overhang=(.017 if not i else -.003)
        for y,z in [(0,.0011),(.013,.001),(.038,.0013),(.044,.0014 if not i else .0015),(.049,-overhang)]:
            t=y/.05
            v.append((x*(1-.041*t**5),d+y+jitter*t,z+jitter*t**4))
        if k:
            for n in range(4):
                t=(k-1)*5+n
                f.append((t,t+5,t+6,t+1))
    corrugate('Creased flap',g,v,f,m)
    # Short dark cavity liner behind the remaining sticks
    box('Card packing',g,(0,-d+.018,h*.5),(w*1.93,.006,h*.89),'carbon')
    for j in range(RODS[i]):
        x=-w+.012+j*(radius*2+.004)
        y=rng.uniform(.028,.062) if not i else rng.uniform(.019,.039)
        rod(g,x,y,.00165+radius,radius,length,rng.uniform(-.006,.006))

# Collapse only small, static repeats, within each serviceable assembly.
# Each can, meter, selector and lever retains its own transform.
PACK={
    'Slotted fixings': ('Slot head','Rivet'),
    'Rack hardware': ('Washer','Nut','Thread end','Coach bolt'),
    'Post slots': ('Slotted web','Slotted angle'),
    'Rolled steel': ('Shelf bearer','Support lip','Cross tie','Foot'),
    'Wear': ('Paint loss','Rub','Shoe scuffs','Edge nicks','Rubbed upright',
             'Edge splinter','Worn enamel','Rubbed legend','Fibre'),
    'Conduit fittings': ('Conduit locknut','Gland shoulder','Thread','Steel conduit'),
    'Saddles': ('Conduit saddle',),
    'Front vents': ('Vent well','Pressed louvre','Bent hood'),
    'Cover hinges': ('Hinge barrel','Hinge web','Hinge pin'),
}

def pack_trim():
    kinds={name:kind for kind,names in PACK.items() for name in names}
    groups={}
    for ob in coll.objects:
        name=ob.name[len(P):].split('.')[0]
        if name not in kinds: continue
        parent=ob.parent
        transform=ob.matrix_basis.copy()
        # All modifiers within a group have the same gauge or radius
        mods=tuple((mod.type,mod.width,mod.segments) if mod.type=='BEVEL'
                   else (mod.type,mod.thickness,mod.offset) for mod in ob.modifiers)
        groups.setdefault((parent,kinds[name],mods),[]).append((ob,transform))
    stale=set()
    kill=[]
    for (parent,name,mods),parts in groups.items():
        if len(parts)<2: continue
        v,f,mats,idx,smooth=[],[],[],[],[]
        for ob,transform in parts:
            d=ob.data
            start=len(v)
            v.extend(transform@pt.co for pt in d.vertices)
            for m in d.materials:
                if m not in mats: mats.append(m)
            lut=[mats.index(m) for m in d.materials]
            for face in d.polygons:
                f.append(tuple(start+i for i in face.vertices))
                idx.append(lut[face.material_index])
                smooth.append(face.use_smooth)
            kill.append(ob)
            stale.add(d)
        joined=mesh(name,v,f,[m.name[len(P):] for m in mats],parent=parent,indices=idx)
        joined.data.polygons.foreach_set('use_smooth',smooth)
        for kind,val,option in mods:
            mod=joined.modifiers.new('Edge' if kind=='BEVEL' else 'Gauge',kind)
            if kind=='BEVEL':
                mod.width,mod.segments,mod.harden_normals=val,option,True
            elif kind=='SOLIDIFY':
                mod.thickness,mod.offset=val,option
    bpy.data.batch_remove(ids=kill)
    unused=[d for d in stale if not d.users]
    if unused: bpy.data.batch_remove(ids=unused)
    boxes.clear()
    drums.clear()

def build():
    global coll,rng,M,boxes,drums
    rng=random.Random(SEED)
    M,boxes,drums={},{},{}
    coll=bpy.data.collections.new('POWER')
    bpy.context.scene.collection.children.link(coll)
    palette()
    case_finish()
    for paint in ('switch','ruby','slate'): powder(M[paint])
    disconnects()
    rectifier()
    blanket_case=blanket()
    rack()
    rng=random.Random(WALL_WEAR_SEED)
    cabinet_wear(blanket_case)
    if PACK_HARDWARE: pack_trim()
