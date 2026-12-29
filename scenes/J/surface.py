"""The long shadow, surface continuity across the two scales of the apron.

The source graphs, UVs, maps and attributes remain in use. The extra layers
are ordinary Cycles nodes. All distances below are in metres.
"""
import re
from collections import defaultdict
import bpy


def _value(inp):
    if inp.is_linked:
        return inp.links[0].from_socket
    v = inp.default_value
    return tuple(v) if hasattr(v, '__len__') else v


class _Layer:
    """Small inline extension of a builder's shader, with its own node labels."""
    def __init__(self, mat, bs):
        self.mat = mat
        self.tree = mat.node_tree
        self.bs = bs
        self.x = bs.location.x
        self.y = min(n.location.y for n in self.tree.nodes) - 510
        self.cols = defaultdict(int)

    def link(self, val, inp):
        if isinstance(val, bpy.types.NodeSocket):
            self.tree.links.new(val, inp)
        else:
            inp.default_value = val

    def node(self, typ, title, args=(), **opts):
        n = self.tree.nodes.new('ShaderNode'+typ)
        for k, v in opts.items():
            setattr(n, k, v)
        n.label = 'J / ' + title
        args = list(args.items() if isinstance(args, dict) else enumerate(args))
        col = 0
        for i, v in args:
            self.link(v, n.inputs[i])
            if isinstance(v, bpy.types.NodeSocket) and v.node.label.startswith('J / '):
                col = max(col, int(round((v.node.location.x-self.x)/265)) + 7)
        n.location = self.x + (col-6)*265, self.y-self.cols[col]*396
        self.cols[col] += 1
        return n

    def remap(self, v, a, b, c, d, title):
        return self.node('MapRange', title, (v,a,b,c,d)).outputs[0]

    def math(self, op, *args):
        return self.node('Math', op.title(), args, operation=op).outputs[0]

    def mix(self, fac, a, b, title, op='MIX'):
        return self.node('MixRGB', title, (fac,a,b), blend_type=op).outputs[0]

    def mul(self, src, tint, title):
        return self.mix(1., src, tint, title, 'MULTIPLY')

    def geo(self):
        return self.node('NewGeometry','Across the assembly').outputs

    def noise(self, p, scale, detail, title):
        return self.node('TexNoise',title,{'Vector':p,'Scale':scale,'Detail':detail,
                         'Roughness':.57},noise_dimensions='2D').outputs[0]

    def old(self, slot):
        return _value(self.bs.inputs[slot])

    def set(self, slot, val):
        self.link(val, self.bs.inputs[slot])

    def find(self, typ, pat):
        for n in self.tree.nodes:
            if n.type != typ:
                continue
            img = getattr(n, 'image', None)
            if re.search(pat, n.label+' '+n.name+' '+(img.name if img else ''), re.I):
                return n


def _paving(g):
    """Same exposed patches through the handoff from the stand to its two close slabs."""
    near = g.mat.name.upper().startswith('SPALL') or g.find('TEX_IMAGE','brushed.concrete')
    pos = g.geo()['Position']
    skin = g.noise(pos,.139,4.25,'Mineral film on the pan')
    exposed = g.remap(skin,.342,.657,1.,0.,'Grey through the sand')
    factor = g.mix(exposed,(1.032,1.018,1.015,1.),(.511,.742,1.015,1.),'Cement and laterite')
    rough = g.math('MULTIPLY_ADD',exposed,-.062,.049)
    colour = g.mul(g.old('Base Color'),factor,'Dust over dry binder')
    # Only continue a shared albedo into the powder if that was how the
    # original graph coupled them. Leave distinct overlays independent.
    grain = next((n for n in g.tree.nodes if n.type=='BSDF_DIFFUSE'
                  and _value(n.inputs['Color'])==g.old('Base Color')), None)
    if near:
        stain,_,_ = _grit(g)
        colour = g.mix(g.math('MULTIPLY',stain,.48),colour,(.15,.084,.042,1.),'Same scuff on bare concrete')
        rough = g.math('MULTIPLY_ADD',stain,.093,rough)
    else:
        # Wheel transfer and the opening of the older paste have already
        # been placed in the survey. Preserve the paler replacement pours.
        field = g.find('TEX_IMAGE',r'ground.in traces|stand marks|traffic|history')
        if field:
            r = g.node('SeparateXYZ','Rubber, polish, fines',(field.outputs[0],)).outputs
            marks = g.remap(r[0],.025,.54,1.,.947,'Traces left on a turn')
            colour = g.mul(colour,marks,'Transferred tread')
            rough = g.math('MULTIPLY_ADD',r[1],-.023,rough)
        # Break up the broad white glare by the porosity of the old slab,
        # independently of the pattern of its expansion joints.
        if grain:
            mix = next((k.to_node for k in grain.outputs[0].links
                        if k.to_node.type=='MIX_SHADER' and k.to_socket==k.to_node.inputs[2]),None)
            wear = g.find('TEX_IMAGE',r'(floor|concrete).*damag.*color')
            if mix and wear:
                f = _value(mix.inputs[0])
                k = g.remap(wear.outputs[0],.165,.375,1.365,.766,'Powder caught by pits')
                weight = g.math('MULTIPLY',f,k)
                g.link(weight,mix.inputs[0])
    if grain:
        g.link(colour,grain.inputs['Color'])
    g.set('Roughness',g.math('ADD',g.old('Roughness'),rough))
    g.set('Base Color',colour)


def _shell(g):
    """Return a little depth to the sky in the blue port side of the tube."""
    nz = g.node('SeparateXYZ','Inclination',(g.geo()['Normal'],)).outputs[2]
    flank = g.find('MAP_RANGE','weathered lower|flank')
    if flank:
        side = flank.outputs[0]
    else:
        side = g.remap(nz,.91,.24,0.,1.,'Below the crown')
    # Work through the existing map of washed and touched areas. Leave the
    # narrow silver reflection above the optics on the builder's finish.
    # The lower quadrant sees apron grit, the upper cheek is waxed along
    # with the cockpit surround. Apply the clear lacquer chiefly there.
    clear = g.remap(nz,-.226,.219,.198,1.,'Weathering under the radome')
    side = g.math('MULTIPLY',g.math('SQRT',side),clear)
    gloss = g.math('MULTIPLY_ADD',side,.249,1.)
    g.set('Coat Roughness',g.math('MULTIPLY',g.old('Coat Roughness'),gloss))
    g.set('IOR',g.math('MULTIPLY_ADD',side,.113,g.old('IOR')))
    g.set('Coat Weight',g.math('MULTIPLY_ADD',side,.326,g.old('Coat Weight')))
    g.set('Coat IOR',g.math('MULTIPLY_ADD',side,.12,g.old('Coat IOR')))
    g.set('Specular IOR Level',g.math('MULTIPLY_ADD',side,.278,g.old('Specular IOR Level')))
    g.set('Roughness',g.math('MULTIPLY',g.old('Roughness'),
                              g.math('MULTIPLY_ADD',side,.082,1.)))


def _plain(g):
    """Powder runs out of the turf onto the compact shoulder."""
    proc = next((n for n in g.tree.nodes if n.type=='BSDF_DIFFUSE'
                 and _value(n.inputs['Color'])==g.old('Base Color')), None)
    if proc is None:
        return False
    # Exposed cooler concrete sits against warmer alluvium. Keep the road
    # and ironstone bits of the survey, take the tiny bars out of the glare.
    fines = next((n for n in g.tree.nodes if n.type=='ATTRIBUTE' and
                  'dried silt' in n.attribute_name.lower()),None)
    if not fines:
        return False
    pale = g.remap(fines.outputs['Fac'],0.,1.,.298,.092,'Already pale on the floodplain')
    col = g.mix(pale,g.old('Base Color'),(.385,.245,.143,1.),'Pale clay between tufts')
    g.set('Base Color',col)
    g.link(col,proc.inputs['Color'])


def _grit(g):
    # Photograph of dragged fines. One field passes across the slab, the
    # older exposed paint and the free lip. Absolute size 0.139 m.
    import assets, base
    path = assets.path('acg_surfaceimperfections003','opacity')
    mask = next((im for im in bpy.data.images if im.filepath == path and
                 im.colorspace_settings.name == 'Non-Color'), None)
    if mask is None:
        mask = bpy.data.images.load(path,check_existing=False)
        mask.colorspace_settings.name = 'Non-Color'
    rest = next((n for n in g.tree.nodes if n.type=='ATTRIBUTE' and
                 'paint_rest' in n.attribute_name.lower()),None)
    angle = .489
    if rest:
        # Carry the impression with the flex of the lip.
        p = rest.outputs['Vector']
        origin = (*base.stripe_td(*base.FLAKE[:2]),base.FLAKE[2])
        angle += base.STRIPE_YAW
    else:
        p = g.geo()['Position']
        origin = base.at(*base.FLAKE)
    local = g.node('VectorMath','Chalk centre',(p,origin),operation='SUBTRACT').outputs[0]
    r = g.node('VectorMath','Radius',(local,),operation='LENGTH').outputs['Value']
    k = g.remap(r,.052,.14,1.,0.,'One worn patch')
    uv = g.node('Mapping','Trailing grit',{'Vector':local, 'Scale':(7.2,7.2,1.),
            'Rotation':(0,0,angle),'Location':(.403,.617,0.)}).outputs[0]
    image = g.node('TexImage','Dragged fines',(uv,),image=mask,extension='CLIP').outputs[0]
    return g.math('MULTIPLY',k,g.remap(image,.068,.31,0.,1.,'Grit in streaks')),local,r


def _chalk(g):
    curl = bool(re.search('curl|peel|raised',g.mat.name,re.I)) or any(
        n.type=='ATTRIBUTE' and 'paint_skin' in n.attribute_name.lower() for n in g.tree.nodes)
    grain,local,radius = _grit(g)
    rough = g.old('Roughness')
    colour = g.old('Base Color')
    if curl:
        h = g.node('SeparateXYZ','Level of the free edge',(local,)).outputs[2]
        ridge = g.remap(h,-.00275,-.00129,0.,1.,'Exposed ridge')
        # A hard skin survives on the high fold, abraded back to warm
        # underpaint in islands. Retain the grain and all the open splits.
        gloss = g.math('MULTIPLY',ridge,g.math('MULTIPLY_ADD',grain,-.75,1.))
        rough = g.math('MULTIPLY',rough,g.math('MULTIPLY_ADD',gloss,-.438,1.))
        spec = g.math('MULTIPLY_ADD',gloss,.193,g.old('Specular IOR Level'))
        g.set('Specular IOR Level',spec)
        g.set('Coat Weight',g.math('MULTIPLY_ADD',gloss,.126,g.old('Coat Weight')))
        g.set('Coat Roughness',g.math('MULTIPLY_ADD',grain,.21,.246))
        light = g.mix(ridge,(1.,1.,1.,1.),(1.07,1.128,1.191,1.),'Whiter topcoat')
        colour = g.mul(colour,light,'Bleaching')
    else:
        # The lower strata still carry the thinner, burnt traffic film.
        k = g.remap(radius,.052,.154,.119,0.,'Pale oxidation beyond wear')
        if re.search('line',g.mat.name,re.I):
            # A little white pigment survives on the uppermost coat.
            light = g.math('MULTIPLY',k,.62)
            colour = g.mix(light,colour,(.95,.927,.878,1.),'Bleached marking')
            rough = g.math('MULTIPLY_ADD',k,-.74,rough)
        else:
            colour = g.mix(k,colour,(.115,.083,.057,1.),'Polished binder')
            rough = g.math('MULTIPLY_ADD',k,.42,rough)
    bump = g.find('BUMP','chalk pores')
    if bump and bump.inputs['Height'].is_linked:
        mark = g.math('MULTIPLY_ADD',grain,-.26,_value(bump.inputs['Height']))
        g.link(mark,bump.inputs['Height'])
    g.set('Base Color',g.mix(g.math('MULTIPLY',grain,.442),colour,
                               (.198,.132,.088,1.),'Toe scuff'))
    g.set('Roughness',g.math('MULTIPLY_ADD',grain,.09,rough))


def _kind(mat, users, bs):
    m = mat.name.lower()
    names = ' '.join(o.name.lower() for o in users)
    attrs = ' '.join(n.attribute_name.lower() for n in mat.node_tree.nodes if n.type=='ATTRIBUTE')
    nodes = mat.node_tree.nodes
    mapped = bs.inputs['Normal'].is_linked and bs.inputs['Base Color'].is_linked
    # Pick the mapped binders, never the piles of loose aggregate or filler.
    if mapped:
        slab = re.match(r'(spall|apron)[_. ](cured cement|cement|slab|paving)\b',m)
        aggregate = any(n.type=='TEX_IMAGE' and n.image and
                        re.search(r'asphalt031|brushed.concrete',n.image.filepath,re.I) for n in nodes)
        if ('apron_wear_uv' in attrs or (slab and len(nodes)>45)
                or (re.search(r'spall[_. ]pour', names) and aggregate)):
            return _paving
    if mapped and bs.inputs['Coat Weight'].is_linked:
        body = 'monocoque' in names or any(n.type=='UVMAP' and 'developed' in n.uv_map.lower()
                                            for n in nodes)
        if body and (re.search('white|enamel',m) or 'monocoque' in names):
            return _shell
    if 'dried silt' in attrs and 'shoulder' in attrs and bs.inputs['Base Color'].is_linked:
        return _plain
    if mapped and (m.startswith('paint') or 'paint_rest' in attrs):
        if re.search(r'[_ .](curl|line|old|size|raised|peel)(?:[_. ]|$)',m) or 'paint_skin' in attrs:
            return _chalk


def apply():
    """Improve the materials of the set that is in the scene."""
    users = defaultdict(set)
    for obj in bpy.context.scene.objects:
        if obj.type in {'MESH','CURVE','FONT','SURFACE'}:
            for slot in obj.material_slots:
                if slot.material:
                    users[slot.material].add(obj)
    buckets = defaultdict(list)
    for m, obs in users.items():
        try:
            if not m.use_nodes or any(n.label.startswith('J / ') for n in m.node_tree.nodes):
                continue
            # Do not rewire an animated material graph.
            if m.node_tree.animation_data:
                continue
            bs = next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'
                       and n.inputs['Base Color'].is_linked and n.outputs[0].is_linked),None)
            if bs:
                kind = _kind(m,obs,bs)
                if kind:
                    buckets[kind].append((m,obs,bs))
        except Exception as e:
            print('SURFACE skipped',m.name,str(e))
    done = set()
    for kind in (_paving,_shell,_plain,_chalk):
        hit = set()
        for mat, objects, shader in buckets[kind]:
            try:
                if kind(_Layer(mat,shader)) is not False:
                    hit.update(objects)
                    done.add(mat)
            except Exception as e:
                print('SURFACE skipped',mat.name,str(e))
        print('SURFACE',kind.__name__[1:],len(hit),'objects')
    print('SURFACE unmatched or left as built:',', '.join(sorted(m.name for m in users if m not in done)))
