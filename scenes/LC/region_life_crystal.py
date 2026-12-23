"""Close ice. Cold tank on the +Y side, soft rime on the -Y side.

Cut facets between points of the shared plate outlines. Break the long chords
with chips and embayments, then curl over thin blue edges and bridge the two
skins at the larger pores. All dimensions here are prior to instancing.
"""
import math, random

FRACTURE_SEED = 683010
# Direction changes round the 41 samples of an s.frost_plate perimeter.
# Fewer changes give long cleavage planes. Negative indices bite into a plate.
FAULTS = (
    (0,2,6,10,16,-17,19,21,25,27,33,38),
    (0,3,8,11,-12,14,21,27,33,-34,37),
    (0,5,13,16,20,23,-24,26,31,34,39),
    (0,2,6,-8,11,13,15,20,24,27,31,35,-36,39),
    (0,4,9,14,-15,17,19,22,27,29,32,34,37),
    (0,2,8,10,14,18,20,22,26,29,-30,34),
    (0,5,9,11,17,22,26,30,33,37,-38,40),
)

def _perimeter(data,rng,index,sub):
    # Keep the shared macro shape, including irregularity between corners.
    initial=[(v.co.x,v.co.z) for v in data.vertices[124:165]]
    # Narrow cleavage near one corner for two of the broad-face views.
    faults=FAULTS[2 if index in (17,31) else index%len(FAULTS)]
    start=rng.randrange(41)
    pts=[]
    for ii in faults:
        x,z=initial[(start+abs(ii))%41]
        f=rng.uniform(.44,.71) if ii<0 else rng.uniform(.9,1.09)
        if ii<0 and index==21:
            # A chip from the flank keeps a nearly continuous edge.
            f=.84+.16*f
        if ii<0 and index in (25,32):
            f=.41+.59*f  # a shallower nick in the two thin port pieces
        pts.append((abs(ii),x*f,z*f))
    pts.append((41,pts[0][1],pts[0][2]))
    ring=[]
    for (a,x,z),(b,u,v) in zip(pts,pts[1:]):
        size=(b-a)*sub
        # Porous corners fail in successive ledges. Leave a few sections clean.
        noise=rng.uniform(.002,.026)
        flaw=rng.uniform(.15,.8)
        bite=rng.uniform(.025,.22) if size>7 and rng.random()<.58 else 0.
        for j in range(size):
            t=j/size
            fray=rng.uniform(-noise*.70,noise*.78)
            f=1.+fray-bite*max(0.,1.-abs(t-flaw)*size/rng.uniform(.91,2.1))
            if sub>1 and rng.random()<.082: f*=rng.uniform(.907,.983)
            ring.append(((x+t*(u-x))*f,(z+t*(v-z))*f))
    if sub>1:
        # Hairline splits widening to lost corners. Use the original radial
        # ordering, so even the narrowest cleft still has two closed cheeks.
        pick=random.Random(91705+index)
        for i in range(2 if sub>=3 else 1):
            j=pick.randrange(0,len(ring))
            depth=pick.uniform(.32,.63)
            for h in range(-sub,sub+1):
                k=(j+h)%len(ring)
                x,z=ring[k]
                step=depth*max(0.,1.-abs(h)/(sub*(.46 if h<0 else 1.23)))
                ring[k]=(x*(1-step),z*(1-step))
    # A split across the grain, with the outermost lamina torn away.
    # Widen the foot on one side like a spade fracture. The small step
    # at its tip is where the next strip of exposed glaze begins.
    if index==13:
        for a,profile in (
            (23,(.99,.97,.95,.97,.92,.93,.97,.98)),
            (63,(.92,.91,.83,.75,.73,.65,.62,.61,.58,.57,.49,.39,.32,
                 .39,.53,.68,.84,.92,.97,.99)),
            (89,(.99,.94,.96,.93,.83,.71,.67,.72,.85,.93))):
            for j,f in enumerate(profile):
                x,z=ring[a+j]
                ring[a+j]=(x*f,z*f)
    return ring


def _sugar(rng,verts,faces,glaze,remap,m,count):
    """Small crystalline accretions on the crumbly sections at a fracture.
    Anchored to vertices of the parent, with many clear stretches in between.
    """
    for group in range(count):
        beach=rng.randrange(len(remap))
        crust=rng.random()<.61
        for j in range(rng.choice((2,3,4,6))):
            # A raised grain is attached by one end, rather than floating.
            anchor=(remap[(beach+j)%len(remap)] if j<2 else rng.randrange(m))
            x,y,z=verts[anchor+(0 if crust else m)]
            off=len(verts)
            size=rng.uniform(.002,.008)
            height=size*rng.uniform(.65,1.44)
            phase=rng.random()*math.tau
            lean=rng.uniform(-.47,.66)
            for k in range(4):
                ang=phase+k*math.pi*.5+rng.uniform(-.27,.27)
                r=size*rng.uniform(.55,1.22)
                x1=x+math.cos(ang)*r
                verts.append((x1,y+(x1*x1-x*x)/10.06+r*rng.uniform(-.27,.27),z+math.sin(ang)*r))
                glaze.append(rng.uniform(.14,.79))
                a,b=off+k,off+(k+1)%4
                faces.extend(((a,b,off+4),(b,a,off+5)))
            verts.extend(((x+size*lean,y-height,z),(x-size*.18,y+height,z+size*.15)))
            glaze.extend((.08,rng.uniform(.19,.65)))


def fracture(mesh,index,w,d):
    """Cut irregular faces inside two closed rims. Fill from scattered points
    with constrained triangulation so no ridges run to a common centre.
    """
    from mathutils import Vector,geometry
    rng=random.Random(FRACTURE_SEED+index)
    sub = (5 if 26<=index<30 else 3 if w>.60 or index==31 else 2 if w>.20 else 1)
    edge = _perimeter(mesh,rng,index,sub)
    n=len(edge)
    samples=(0,49,180,300,390,668)[sub]
    scatter=[Vector((x,z)) for x,z in edge]
    # Uniformly jittered sites, plus closer packing just inside the rim.
    nx=int(math.sqrt(samples*2.9))
    for i in range(nx):
        for j in range(1+int(nx*.58)):
            x=(i+rng.uniform(.1,.9))/nx-.5
            z=(j+rng.uniform(.1,.9))/nx-.29
            scatter.append(Vector((x*w,z*w)))
    for j in range(0,n,3):
        scatter.append(scatter[j]*rng.uniform(.87,.956))
    # Gather just the points that belong to triangles inside the contour.
    xy,_,tri,orig,_,_=geometry.delaunay_2d_cdt(scatter,[],[list(range(n))],1,.00000004)
    vs=sorted(set(i for t in tri for i in t))
    to_new={old:new for new,old in enumerate(vs)}
    remap={i:to_new[j] for j in vs for i in orig[j] if i<n}
    triangles=[tuple(to_new[i] for i in t) for t in tri]
    points=[xy[j] for j in vs]
    border={remap[i] for i in range(n)}
    m=len(points)
    # An impact opens a connected fan of wet cleavage lines running
    # in from the chipped margins. Their wedges of denser ice break up
    # the field of trapped white air pockets on both faces.
    cracks=[]
    if sub>1:
        seed=random.Random(98213+index)
        for k in range(3 if sub>=3 else 2):
            a=points[remap[seed.randrange(n)]]
            direction=Vector((w*seed.uniform(-.19,.19),w*seed.uniform(-.13,.13)))-a
            tip=a+seed.uniform(.48,1.28)*direction
            mid=a.lerp(tip,.47)+Vector((w*seed.uniform(-.04,.04),w*seed.uniform(-.06,.06)))
            leg=mid+Vector((direction.y,-direction.x))*seed.uniform(-.67,.88)
            cracks.extend(((a,mid,.073*w),(mid,tip,.046*w),(mid,leg,.029*w)))
        if index==13:
            # Deepest break continues obliquely into the sound end.
            a=points[remap[75]]
            b=Vector((.13*w,-.023*w))
            cracks.extend(((a,b,.088*w),(b,points[remap[27]],.051*w),
                           (a,points[remap[6]]*.67,.047*w)))
    cleft=[]
    for point in points:
        c=0.
        for a,other,widening in cracks:
            u=other-a
            l=max(0.,min(1.,(point-a).dot(u)/max(.000001,u.length_squared)))
            c=max(c,1.-(point-a-u*l).length/widening)
        cleft.append(c)
    # Keep the two faces legible. Rough, air-filled outer face. Denser inner.
    verts=[]
    faces=[]
    glaze=[]
    phase=rng.random()*math.tau
    for j,(x,z) in enumerate(points):
        waves=.17*math.sin(21.*x+18.*z+phase)+.115*math.cos(55.*z-16.*x+phase)
        th=(.55+waves+rng.uniform(-.084,.084))*(1.-.67*cleft[j])
        if j in border: th*=rng.uniform(.45,.80)
        verts.append((x,x*x/10.06-d*th,z))
        glaze.append(rng.uniform(.35,.74) if j in border else max(0.,.55-th)+.76*cleft[j])
    for j,(x,z) in enumerate(points):
        th=(.48+rng.uniform(-.054,.054))*(1.-.52*cleft[j])
        if j in border: th*=rng.uniform(.38,.77)
        verts.append((x,x*x/10.06+d*th,z))
        # The small counter-plate still has a powdery skin on its tank side.
        glaze.append(rng.uniform(.48,.87) if j in border else rng.uniform(.0,.23)+.96*cleft[j])
    # An occasional pore at the edge of a detached patch. Join front to
    # back around each one. Leave a narrow bridge to the perimeter.
    used=set()
    pores=0
    for a,b,c in triangles:
        if (sub>1 and len({a,b,c}&border)==1 and not used.intersection((a,b,c))
                and rng.random()<.087 and (points[a]-points[b]).length<w*.054):
            faces.extend(((a,b,b+m,a+m),(b,c,c+m,b+m),(c,a,a+m,c+m)))
            used.update((a,b,c))
            pores+=1
        else:
            faces.extend(((a,b,c),(c+m,b+m,a+m)))
    # Thin, glazed edge with an irregular undercut on the tank side.
    mid=len(verts)
    for j in range(n):
        k=remap[j]
        x,z=points[k]
        f=1.+rng.uniform(.002,.013)
        g=1.+rng.uniform(.001,.009)
        height=verts[k][1]
        thick=verts[k+m][1]-height
        verts.extend(((x*f,height+.28*thick,z*f),(x*g,height+.74*thick,z*g)))
        glaze.extend((rng.uniform(.69,1.),rng.uniform(.63,1.)))
    for j in range(n):
        a,b=remap[j],remap[(j+1)%n]
        l,r=mid+2*j,mid+2*((j+1)%n)
        faces.extend(((b,a,l,r),(r,l,l+1,r+1),(r+1,l+1,a+m,b+m)))
    face_limit=len(faces)
    if sub==5: _sugar(rng,verts,faces,glaze,remap,m,26)
    elif sub==3: _sugar(rng,verts,faces,glaze,remap,m,5)
    mesh.clear_geometry()
    mesh.from_pydata(verts,[],faces)
    for f in mesh.polygons:
        f.use_smooth=(f.index<face_limit and len(f.vertices)==3 and
                      max(cleft[j%m] for j in f.vertices)<.51)
    mesh.attributes.new(name='LIFE_glaze',type='FLOAT',domain='POINT').data.foreach_set('value',glaze)
    mesh['LIFE_edge']=mid
    mesh['LIFE_steps']=n
    mesh['pores']=pores
    mesh.update()


def surface(mat,porous=False):
    """Use the shared matte rime with a compact translucent fracture underneath.
    Thin, wet breaks carry highlights. Object coordinates keep the strata fixed
    to the tumbling chip. No light sources, painted highlights or volume.
    """
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    p=nodes.get('Principled BSDF')
    tex=next(n for n in nodes if n.type=='TEX_COORD')
    old=next(n for n in nodes if n.type=='BUMP')
    old.inputs['Strength'].default_value=.23
    old.inputs['Distance'].default_value=.006
    def create(kind,loc,label):
        n=nodes.new('ShaderNode'+kind)
        n.location=loc
        n.label=label
        return n
    def calc(operation,a,b,x,y):
        n=create('Math',(x,y),operation.lower())
        n.operation=operation
        for j,v in enumerate((a,b)):
            if isinstance(v,(float,int)): n.inputs[j].default_value=v
            else: link(v,n.inputs[j])
        return n.outputs[0]
    def mrange(pin,lo,hi,x,y,label,domain=(0.,1.)):
        n=create('MapRange',(x,y),label)
        link(pin,n.inputs[0])
        for j,v in enumerate((*domain,lo,hi)): n.inputs[j+1].default_value=v
        return n.outputs[0]
    def mix(pin,a,b,x,y,label):
        n=create('MixRGB',(x,y),label)
        link(pin,n.inputs[0])
        n.inputs[1].default_value=(*a,1.)
        n.inputs[2].default_value=(*b,1.)
        return n.outputs[0]
    attr=create('Attribute',(-1630,990),'Fractures')
    attr.attribute_name='LIFE_glaze'
    obj=create('ObjectInfo',(-1870,690),'Ice density')
    floc=create('TexNoise',(-1630,680),'Wind-packed grains')
    floc.inputs['Scale'].default_value=23.
    floc.inputs['Detail'].default_value=5.
    floc.inputs['Roughness'].default_value=.68
    link(tex.outputs['Object'],floc.inputs['Vector'])
    granules=mrange(floc.outputs[0],.22,-.11,-1410,660,'Porosity',(.32,.63))
    base=calc('ADD',attr.outputs['Fac'],granules,-1190,940)
    variability=mrange(obj.outputs['Random'],-.095,.11,-1400,440,'Flight')
    clumps=create('TexNoise',(-1650,1420),'Brash')
    clumps.inputs['Scale'].default_value=99.
    clumps.inputs['Detail'].default_value=3.
    clumps.inputs['Roughness'].default_value=.62
    link(tex.outputs['Object'],clumps.inputs['Vector'])
    pins=mrange(clumps.outputs[0],.278,-.083,-1400,1370,'Broken crust',(.298,.52))
    film=calc('ADD',base,pins,-1130,1190)
    # Facets of denser, once wet ice interrupt the dry surface. Warm melt
    # usually penetrates from an edge, with patches of unthawed crust between.
    floe=create('TexNoise',(-1630,1870),'Consolidation')
    floe.inputs['Scale'].default_value=5.3
    floe.inputs['Detail'].default_value=3.5
    floe.inputs['Roughness'].default_value=.72
    link(tex.outputs['Object'],floe.inputs['Vector'])
    packets=mrange(floe.outputs[0],-.137,.544,-1380,1850,'Melt pockets',(.497,.646))
    air=calc('ADD',packets,variability,-1140,1650)
    wet=calc('ADD',film,air,-980,910)
    wet.node.use_clamp=True
    # In dry, many-layered chips the extra air interfaces limit scattering
    # length. Keep the small clear bevels, even on these whiter fractures.
    # Trapped air scatters light back into the lens. A minority of the
    # fragments carry dense grey melt from the roots of the ice collars.
    chalk=(.74,.805,.845) if porous else (.84,.884,.898)
    albedo=mix(wet,chalk,(.298,.458,.537),-730,1090,'Blue ice')
    tint=mix(obj.outputs['Random'],(.85,.925,1.),(1.,.985,.938),-720,1460,'Rime tint')
    scale=mrange(obj.outputs['Random'],.47,1.,-740,1740,'Dark roots',(.082,.106))
    pigment=create('MixRGB',(-500,1350),'Ice body')
    pigment.blend_type='MULTIPLY'
    pigment.inputs[0].default_value=1.
    link(tint,pigment.inputs[1])
    link(albedo,pigment.inputs[2])
    value=create('VectorMath',(-275,1320),'Melt density')
    value.operation='SCALE'
    link(scale,value.inputs['Scale'])
    link(pigment.outputs[0],value.inputs[0])
    link(value.outputs[0],p.inputs['Base Color'])
    link(mrange(wet,.61,.087,-730,870,'Surface'),p.inputs['Roughness'])
    glass=calc('MULTIPLY',wet,wet,-840,585)
    link(mrange(glass,.015,.18 if porous else .63,-530,860,'Glazed tip'),p.inputs['Transmission Weight'])
    link(mrange(wet,.16 if porous else .41,.02 if porous else .075,-330,880,'Backlight'),p.inputs['Subsurface Weight'])
    # Crystal grain scatters light even where the bulk of the ice is dense.
    micro=create('Bump',(-230,-320),'Crust')
    link(clumps.outputs[0],micro.inputs['Height'])
    link(old.outputs[0],micro.inputs['Normal'])
    micro.inputs['Strength'].default_value=.38
    micro.inputs['Distance'].default_value=.0017
    link(micro.outputs[0],p.inputs['Normal'])
    link(micro.outputs[0],p.inputs['Coat Normal'])
    p.inputs['Subsurface Radius'].default_value=(.87,.94,1.)
    p.inputs['Subsurface Scale'].default_value=.0023 if porous else .0143
    p.inputs['IOR'].default_value=1.312
    link(mrange(wet,.032,.185 if porous else .427,-260,606,'Melt film'),p.inputs['Coat Weight'])
    p.inputs['Coat Roughness'].default_value=.129
    p.inputs['Coat IOR'].default_value=1.312

    # Broad transmission through the chalk follows the far-side lighting.
    # Dense channels switch to refraction through the closed ice geometry.
    chalk_light=create('BsdfTranslucent',(120,1020),'Interstitial light')
    link(value.outputs[0],chalk_light.inputs['Color'])
    link(micro.outputs[0],chalk_light.inputs['Normal'])
    split=create('MixShader',(530,820),'Porous sheet')
    link(mrange(wet,.21 if porous else .31,.182,160,1230,'Air cavities'),split.inputs[0])
    link(p.outputs[0],split.inputs[1])
    link(chalk_light.outputs[0],split.inputs[2])
    out=next(n for n in nodes if n.type=='OUTPUT_MATERIAL')
    # Approximate single scattering through the second wall on shadow rays.
    # Otherwise the far face of a closed chip eclipses its own translucency.
    passage=create('BsdfTransparent',(710,1230),'Frost attenuation')
    passage.inputs[0].default_value=(.62,.75,.83,1.)
    attenuate=create('MixShader',(1060,810),'Through the dry face')
    light=create('LightPath',(450,1530),'Self-shadow')
    link(light.outputs['Is Shadow Ray'],attenuate.inputs[0])
    link(split.outputs[0],attenuate.inputs[1])
    link(passage.outputs[0],attenuate.inputs[2])
    out.location=(1310,830)
    link(attenuate.outputs[0],out.inputs['Surface'])

def root_ice(mat):
    """Compacted core under porous crust. Multiple laminae scatter the
    backlight in a shorter distance than the very thin outer feathers."""
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    p=nodes.get('Principled BSDF')
    a=nodes.new('ShaderNodeAttribute')
    a.attribute_name='LIFE_glaze'
    a.location=(-790,480)
    ramp=nodes.new('ShaderNodeValToRGB')
    ramp.location=(-560,475)
    ramp.label='Dense roots under chalk'
    ramp.color_ramp.elements[0].position=.13
    ramp.color_ramp.elements[0].color=(.712,.792,.842,1.)
    ramp.color_ramp.elements[1].position=.87
    ramp.color_ramp.elements[1].color=(.20,.275,.321,1.)
    link(a.outputs['Fac'],ramp.inputs[0])
    link(ramp.outputs[0],p.inputs['Base Color'])
    p.inputs['Subsurface Weight'].default_value=.06
    p.inputs['Subsurface Scale'].default_value=.0023
    p.inputs['Roughness'].default_value=.59
    p.inputs['IOR'].default_value=1.31
