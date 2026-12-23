"""G • Surface continuity, in the object's own coordinates.

Layer only the optical responses that survive the actual lens. Keep the
builders' substrate, milled edges, folds, normal fields and signal shaders.
"""
import re
from collections import defaultdict

import bpy


class _Finish:
    """Patch a material's inputs, without replacing its BSDF or its animation."""
    def __init__(self, mat, obs, kind):
        self.nt = mat.node_tree
        self.m = mat
        self.obs = obs
        self.kind = kind
        self.p = self.first('BSDF_PRINCIPLED')
        self.made = []
        self.edits = {}
        self.coords = None
        self.random = None
        self.floor = min((n.location.y for n in self.nt.nodes), default=0) - 680

    def first(self, typ):
        return next((n for n in self.nt.nodes if n.type == typ), None)

    def node(self, kind, label=''):
        n = self.nt.nodes.new('ShaderNode'+kind)
        j = len(self.made)
        self.made.append(n)
        n.location = (-1960 + 222*(j % 11), self.floor-490*(j//11))
        n.label = label or self.kind
        return n

    def put(self, slot, src):
        if isinstance(src, bpy.types.NodeSocket):
            self.nt.links.new(src,slot)
        else:
            slot.default_value = src

    def old(self, name, node=None):
        pin = (node or self.p).inputs[name]
        if pin in self.edits:
            return self.edits[pin]
        if pin.is_linked:
            return pin.links[0].from_socket
        v = pin.default_value
        return tuple(v) if hasattr(v,'__len__') else v

    def set(self, name, value, node=None):
        self.edits[(node or self.p).inputs[name]] = value

    def commit(self):
        for pin,value in self.edits.items():
            self.put(pin,value)

    def math(self, op, *vals, clamp=False):
        n = self.node('Math')
        n.operation = op
        n.use_clamp = clamp
        for i,v in enumerate(vals):
            self.put(n.inputs[i],v)
        return n.outputs[0]

    def aff(self, x, k, bias, clamp=False):
        return self.math('MULTIPLY_ADD',x,k,bias,clamp=clamp)

    def vec(self, op, x, y):
        n = self.node('VectorMath')
        n.operation = op
        self.put(n.inputs[0], x[:3] if isinstance(x,tuple) else x)
        self.put(n.inputs['Scale' if op=='SCALE' else 1], y)
        return n.outputs[0]

    def mix(self, a, b, fac):
        n = self.node('MixRGB')
        self.put(n.inputs[0],fac)
        self.put(n.inputs[1],a)
        self.put(n.inputs[2],b)
        return n.outputs[0]

    def tint(self, rgb, gain=None, node=None, pin='Base Color'):
        c = self.vec('MULTIPLY',self.old(pin,node),rgb)
        self.set(pin,c if gain is None else self.vec('SCALE',c,gain),node)

    def part(self):
        if self.random is None:
            self.random = self.node('ObjectInfo','Individual component').outputs['Random']
        return self.random

    def uvw(self):
        if self.coords is None:
            self.coords = self.node('TexCoord','Metres on the part').outputs['Object']
        return self.coords

    def photo(self, name, mm, coord=None, channel='rough', projection='BOX', shift=True):
        # Never change a package's existing image or its colour management.
        import assets
        path = assets.path('acg_'+name,channel)
        im = next((x for x in bpy.data.images if x.filepath == path and
                   x.colorspace_settings.name == 'Non-Color'),None)
        if im is None:
            im = bpy.data.images.load(path,check_existing=False)
            im.name = 'SF • '+name+' '+channel
            im.colorspace_settings.name = 'Non-Color'
            im.pack()
        v = self.uvw() if coord is None else coord
        v = self.vec('SCALE',v,1000/mm)
        if shift:
            v = self.vec('ADD',v,self.vec('SCALE',(.731,1.79,2.83),self.part()))
        t = self.node('TexImage',name+' • %g mm'%mm)
        t.image = im
        t.projection = projection
        if projection=='BOX':
            t.projection_blend = .24
        self.put(t.inputs['Vector'],v)
        return t.outputs['Color']

    def finish(self, gain, delta=0):
        r = self.old('Roughness')
        self.set('Roughness',self.aff(r,gain,delta,True))



def _contact_map(root):
    """Bake paint contact into one small packed data map in plate coordinates.

    Work in mm. Red is transferred material from the hardware, green is
    polish, blue is a break in the top coat. A stamped annulus at a bore is
    intermittent, as on a plate from which a tool or washer was lifted.
    """
    import numpy as np
    from math import sin, cos, pi
    rng = np.random.default_rng(632707)
    u = rng.uniform
    holes, wells, rims = [], [], []
    for ob in sorted(root.children,key=lambda a:a.name):
        if ob.type != 'MESH':
            continue
        x,z = ob.location.x*1000,ob.location.z*1000
        w,h = ob.dimensions.x*1000,ob.dimensions.z*1000
        if abs(z)>102 or abs(x)>105:
            continue
        if re.search(r'\.bore\b|screw well',ob.name,re.I) and 5.5<w<11:
            holes.append((x,z,w/2))
        elif (ob.get('legend') is not None or '.key.' in ob.name.lower()) and 17<w<23 and 16<h<22:
            wells.append((x,z,w,h))
        elif 'retainer' in ob.name.lower() and 74<w<84 and 105<h<120:
            rims.append((x,z,w,h))
    if not holes and not wells:
        return None
    pitch = 1/15
    size = 211.2
    side = round(size/pitch)
    ticks = ((np.arange(side,dtype='f')+.5)*pitch - size/2)
    pixels = np.zeros((side,side,4),'f')
    pixels[:,:,3] = 1.

    def local(x,z,dx,dz):
        i,j = np.searchsorted(ticks,[x-dx,x+dx])
        k,l = np.searchsorted(ticks,[z-dz,z+dz])
        return ticks[None,i:j]-x,ticks[k:l,None]-z,pixels[k:l,i:j,:3]

    def stroke(x,z,theta,length,radius,k,opacity):
        # Tapered tools chatter and do not leave a ruler-straight furrow.
        c,d = cos(theta),sin(theta)
        a,b,t = local(x,z,abs(length*c)+radius*3,abs(length*d)+radius*3)
        along = (c*a+d*b)/length
        q = np.clip(1-along**2,0,1)
        across = (-d*a+c*b) + radius*(.23*np.sin(7*along)+.32*np.cos(3.1*along))
        mask = np.exp(-(across/(radius+.005))**2)
        pressure = (.7 + .19*np.cos(9.3*along)+.11*np.sin(33*along))
        hit = opacity*mask*np.sqrt(q)*pressure*rng.uniform(.68,1.34,mask.shape)
        np.maximum(t[:,:,k],hit,out=t[:,:,k])

    for x,z,r in holes:
        a,b,t = local(x,z,r+5,r+5)
        theta = np.arctan2(b,a)
        p = u(0,2*pi)
        field = (.63+.23*np.cos(theta+p)+.12*np.cos(4*theta+3*p)
                 +.045*np.sin(23*theta+2*p))
        noise = rng.normal(0,.13,theta.shape)
        radial = np.hypot(a,b)-r
        d = radial+.048*np.cos(8*theta+p)+.067*np.sin(theta-p) + .18*noise
        # A trace of compressed resin, a sector of exposed alloy, and
        # the much fainter crescent from tightening the screw.
        t[:,:,0] += np.exp(-((d-.14)/.38)**2)*(.46*field+noise*.43)
        t[:,:,0] += np.exp(-((d-.02)/1.95)**2)*(.137*field+noise*.11)
        line = np.exp(-((radial-u(.38,.73)+.15*np.sin(theta+p))/.061)**2)
        chatter = .118*np.cos(18*theta+p)+.078*np.sin(41*theta+4*p)
        t[:,:,2] += line*np.maximum((field+chatter+noise*.64-.811)*1.36,0.)
        t[:,:,1] += np.exp(-((d-.39)/1.02)**2)*(.82-field*.65)
        for j in range(int(rng.integers(3,12))):
            phi = p+u(-1.13,1.13)
            a = r+u(.06,.55)
            stroke(x+a*cos(phi),z+a*sin(phi),phi+1.57,u(.17,.76),u(.055,.14),
                   2 if j%4 else 0,u(.41,.97))

    for x,z,w,h in wells:
        # Protect the well edges from the wipe, mainly on the lower
        # shoulder. All key motion is normal to this plane.
        a,b,t = local(x,z,w*.61,h*.62)
        dx,dz = np.abs(a)-(w/2-1.36), np.abs(b)-(h/2-1.36)
        d = np.hypot(np.maximum(dx,0),np.maximum(dz,0))-1.75
        pressure = (.75+.26*np.sin(.71*a+.37*b+u(-3,3))-.024*b)
        t[:,:,0] += np.exp(-((d-.13)/.46)**2)*pressure*u(.16,.42)
        t[:,:,1] += np.exp(-((d-.56)/.88)**2)*pressure*u(.19,.5)
        if u()<.36:
            v = x+u(-7,7)
            for j in range(3):
                stroke(v+u(-.7,.7),z-h/2-u(.29,.62),u(-.2,.17),
                       u(.13,1.4),u(.06,.15),2,u(.28,.75))

    # A few interruptions to the reflected line on each enamel roll.
    for x,z,w,h in rims:
        for sign in (-1,1):
            for i in range(4):
                u0 = x+sign*(w*.5-u(.30,.75))
                v0 = z+u(-h*.42,h*.44)
                stroke(u0,v0,1.57,u(1.2,7.2),u(.16,.27),1,.82)
                for j in range(int(rng.integers(3,9))):
                    stroke(u0+u(-.19,.13),v0+u(-2.,2.),u(1.43,1.69),
                           u(.1,.8),u(.06,.175),2,u(.34,1))
    np.clip(pixels,0,1,out=pixels)
    im = bpy.data.images.new('SF • Panel 4 contact',width=side,height=side,
                             alpha=False,float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(pixels.ravel())
    im.update()
    im.pack()
    return im,size


def _scuffs(s):
    # The plate, both retainers and the key web are cast in the same datum.
    root = next((o.parent for o in s.obs if o.parent and
                 re.search(r'guidance|dsky.*root',o.parent.name,re.I)),None)
    if not root:
        return
    if root not in s.maps:
        s.maps[root] = _contact_map(root)
    if not s.maps[root]:
        return
    image,mm = s.maps[root]
    basis = s.node('TexCoord','Guidance unit datum')
    basis.object = root
    p = s.node('SeparateXYZ')
    s.put(p.inputs[0],basis.outputs['Object'])
    uv = s.node('CombineXYZ')
    for i,j in enumerate((0,2)):
        s.put(uv.inputs[i],s.aff(p.outputs[j],1000/mm,.5))
    tex = s.node('TexImage','Counterbores, key seats and retainer shoulders')
    tex.image = image
    tex.extension = 'CLIP'
    s.put(tex.inputs['Vector'],uv.outputs[0])
    ch = s.node('SeparateXYZ')
    s.put(ch.inputs[0],tex.outputs['Color'])
    oil,polish,scar = ch.outputs
    # Marks stay below the level of the enamel. No displacement.
    tone = s.vec('SCALE',s.old('Base Color'),s.aff(oil,-.77,1.))
    s.set('Base Color',s.mix(tone,(.56,.519,.43,1),scar))
    s.set('Metallic',s.aff(scar,.61,s.old('Metallic'),True))
    s.finish(1,s.aff(polish,-.157,s.aff(oil,.14,0)))
    n = s.node('Bump','Paint film broken at handled edges')
    n.invert = True
    n.inputs['Strength'].default_value = .72
    n.inputs['Distance'].default_value = .000068
    s.put(n.inputs['Height'],scar)
    if s.p.inputs['Normal'].is_linked:
        s.put(n.inputs['Normal'],s.old('Normal'))
    s.set('Normal',n.outputs[0])


def _opal(s):
    # In the unlit boxes, opal is milkier than painted alloy. Older versions
    # lack the individual, brighter resin batches. Keep the lamps isolated.
    tint = next((n for n in s.nt.nodes if n.type=='OBJECT_INFO' and n.outputs['Color'].is_linked),None)
    amber = 'yellow' in s.m.name.lower()
    gain = 1.25 if tint else 1.45
    s.tint((1.005,1.105,1.434) if amber else (.977,1.017,1.055),gain)
    s.finish(1.03,.018)


def _matrix(s):
    # Graphite in the narrow folded returns sets the lenses apart from the
    # mounting web. Not an occlusion pass, and nothing over printed ink.
    if 'aperture' in s.m.name.lower():
        s.tint((.67,.70,.69))
        s.finish(.84)
    else:
        s.tint((.871,.945,.999))
        s.finish(.91)


def _cover(s):
    # Fine grease along the outside edge of the filter should catch a
    # little of the lamp. Suppress only the chalky component of the print.
    scatter = s.first('BSDF_DIFFUSE')
    if scatter and s.first('BSDF_GLASS') and s.first('TEX_IMAGE'):
        s.tint((.682,.728,.764),node=scatter,pin='Color')


def _backing(s):
    # The lamp black on the back of the EL laminate also covers the blind
    # pads. Keep the contrast to the old electrodes small when the rows clear.
    s.tint((.57,.665,.876))


def _caps(s):
    # A neutral, charcoal phenolic face. Keep the builder's dishing, gloss
    # map, shoulder, inset kerf and translucent legends.
    moulded = any(n.type=='OBJECT_INFO' and n.outputs['Color'].is_linked for n in s.nt.nodes)
    hue = (1.137,1.124,1.079) if moulded else (1.127,1.057,.937)
    s.tint(hue,s.aff(s.part(),.095,.953))
    s.finish(.88,.017)


def _screw(s):
    lay = s.photo('metal009',59)
    s.finish(.87,s.aff(lay,.503,-.212))
    s.tint((.995,1.01,1.06),s.aff(lay,-.52,1.27))


def _enamel(s):
    # The two grey families meet at the lower lip of panel 3. Oxidised grey
    # above, slightly lighter and warmer on the separate casting below.
    name = s.m.name.lower()
    upper = name.startswith('dials')
    face = name.startswith('dsky')
    if upper:
        hue = (1.073,1.03,.982)
    elif face:
        hue = (1.097,1.152,1.231)
    else:
        r,g,b = s.m.diffuse_color[:3]
        hue = (1.215,1.146,.973) if b>g else (1.023,1.098,1.206)
    # Stipple and interruptions within the oil film. The same finish has
    # different scale and pressure on the switch banks and cast bezels.
    # The stock rolls in the XZ plane, with very little wrap around the
    # shoulders. Existing orange peel goes all the way down the returns.
    v = s.node('SeparateXYZ')
    s.put(v.inputs[0],s.uvw())
    co = s.node('CombineXYZ')
    s.put(co.inputs[0],v.outputs[0])
    s.put(co.inputs[1],v.outputs[2])
    tooth = s.photo('metal063',182 if face else 418,co.outputs[0],projection='FLAT')
    response = s.aff(tooth,-.72 if face else -.56,1.099 if face else 1.071)
    value = s.math('MULTIPLY',response,s.aff(s.part(),.055,.972) if not face else 1.)
    s.tint(hue,value)
    s.finish(.855 if face else .83,s.aff(tooth,.67,-.079))
    if face:
        _scuffs(s)


def _tips(s):
    # The two banks use the same creamy insulator. Retain local polishing.
    lot = s.part()
    s.tint((1.005,.965,.975),s.aff(lot,.135,.909))
    s.finish(.96,s.aff(lot,.068,-.045))


def _boot(s):
    # Red-brown silicone recessed behind a washer.
    s.tint((.604,.675,.707))
    s.finish(1.04)


def _glove(s):
    # Wear follows the moulded skin through flexion. The data stored by the
    # builder gives us millimetres on the relaxed glove even on the press.
    rest = next((n.outputs['Vector'] for n in s.nt.nodes
                 if n.type=='ATTRIBUTE' and n.attribute_name.endswith('relaxed')),None)
    if rest is None:
        return
    # Project obliquely along the mould. A fixed direction avoids blending
    # between projections as the normals turn over the joint.
    axis = s.node('SeparateXYZ')
    s.put(axis.inputs[0],rest)
    x,y,z = axis.outputs
    roll = s.node('CombineXYZ')
    s.put(roll.inputs[0],s.aff(x,.42,s.math('MULTIPLY',.907,z)))
    s.put(roll.inputs[1],y)
    film = s.photo('rubber004',74,roll.outputs[0],projection='FLAT')
    scrub = any(n.type=='ATTRIBUTE' and n.attribute_name.endswith('scrub') for n in s.nt.nodes)
    delta = s.aff(film,.885,-.511 if scrub else -.472)
    s.finish(1.,delta)
    # Old casting has more grey and a far heavier varnish lobe than the
    # revised black rubber. Preserve the transverse ribs on both versions.
    has_bloom = any(n.type=='ATTRIBUTE' and n.attribute_name.endswith('bloom') for n in s.nt.nodes)
    if not has_bloom:
        s.tint((.57,.55,.50))
        s.set('Specular IOR Level',.57)
        s.set('Sheen Weight',.035)
    else:
        s.tint((.654,.673,.71),s.aff(film,.745,.561))
    s.set('Coat Roughness',s.aff(film,.87,-.207,True))


def _cloth(s):
    # Fluoropolymer coated glass cloth has a cool grazing return. The cotton
    # seam binding remains warmer, with a broad soft lobe.
    cotton = 'cotton' in s.m.name.lower()
    s.tint((.965,.967,.985) if cotton else (1.02,1.071,1.15))
    s.set('Sheen Weight',.26 if cotton else .355)
    s.set('Sheen Roughness',.64 if cotton else .414)
    if not cotton:
        s.set('Sheen Tint',(.815,.894,1.,1.))
        s.finish(.85,.025)


def _liner(s):
    s.tint((1.042,1.069,1.10))
    s.set('Sheen Weight',.19)
    s.set('Sheen Roughness',.56)


def _ferrule(s):
    rub = s.photo('metal009',105)
    s.finish(.8,s.aff(rub,.49,-.159))
    s.tint((1.015,1.052,1.082),s.aff(s.part(),.121,.954))


def _rim(s):
    # The pressure frame is soft in the rack. Keep the seal dark, let just
    # the exposed enamel and rounded bar pick up the window.
    s.tint((1.07,1.087,1.134))
    s.finish(.89)


def _cheeks(s):
    satin = s.photo('metal011',2140)
    s.tint((1.056,1.082,1.112),s.aff(satin,.799,.608))
    s.finish(.89,s.aff(satin,.88,-.405))


def _bell(s):
    # Powdery outside of the coated nozzle. Leave the turned leading
    # edge and burnished inner lining free to pick up the axial glow.
    tangent = s.node('Tangent','Formed around thrust axis')
    tangent.direction_type = 'RADIAL'
    tangent.axis = 'Z'
    s.set('Tangent',tangent.outputs['Tangent'])
    s.set('Anisotropic',.286)
    s.set('Metallic',s.aff(s.old('Metallic'),.872,0))
    s.finish(.981,.034)


def _foil(s):
    # Change optical depth very slightly between pieces, with a larger
    # effect on the short wavelengths. No staining on the flight blankets.
    mil = '5mil' in s.m.name.lower()
    hue = s.mix((1.014,.979,.844,1),(.993,1.427,1.57,1),s.part())
    s.set('Base Color',s.vec('MULTIPLY',s.old('Base Color'),hue))
    s.finish(1.02 if mil else .982,s.aff(s.part(),.043,-.012))


def _mare(s):
    # Amplify the terrain artist's fresh ejecta contrast about mare grey,
    # keeping intact all the keyed scattering and normal work.
    d = s.first('BSDF_DIFFUSE')
    if d is None:
        return
    fresh = next((n.outputs['Fac'] for n in s.nt.nodes if n.type=='ATTRIBUTE'
                  and n.attribute_name=='MARE_Fresh'),None)
    if fresh is None:
        return
    scale = s.math('MINIMUM',1.17,s.math('MAXIMUM',.73,s.aff(fresh,.54,.333)))
    s.tint((.979,.997,1.021),scale,d,'Color')


def _ocean(s):
    # The supplied maps retain their coastline, bank depths and atmospheric
    # extinction. Give deep water its own blue under the white banks.
    color = s.p.inputs['Base Color']
    if color.is_linked:
        mix = color.links[0].from_node
        if mix.type=='MIX_RGB' and mix.inputs[0].is_linked:
            s.tint((.42,.706,1.341),node=mix,pin=2)


# Scope, characteristic material or part, shader treatment.
_RULES = (
    ('Unpowered opal', 'DSKY', r'(white|yellow) tile|opal diffuser', _opal),
    ('Lens matrix', 'DSKY', r'milk divider|aperture wall', _matrix),
    ('Cover glass', 'DSKY', r'olive laminate|annunciator face', _cover),
    ('Olive backing', 'DSKY', r'\.filter\b|unpowered (pad|polarity)', _backing),
    ('Phenolic keys', 'DSKY', r'bakelite|worn phenolic|keycap resin', _caps),
    ('Turned steel', 'DSKY MOUNT DIALS', r'stainless|nickel steel|\.nickel\b|phosphate seat|^DIALS.*chromate$', _screw),
    ('Grey enamel','DSKY',r'\.plate\b|\.retainers\b|key surround',_enamel),
    ('Grey enamel','DIALS MOUNT',r'\.dove\b|switch plate|panel [0-9]+ enamel|baked enamel|phenolic insert|\.replacement\b',_enamel),
    ('Insulator tips','DIALS', r'(sage|moulded|faded) nylon|rubbed key',_tips),
    ('Insulator tips','MOUNT', r'insulator',_tips),
    ('Switch boots','DIALS MOUNT',r'boot recess|silicone boot',_boot),
    ('Pressure rubber','GLOVE',r'ribbed rubber|hand bladder|moulded latex',_glove),
    ('Suit textiles','CREW GLOVE',r'beta cloth|cotton tape',_cloth),
    ('Ivory liners','LINER',r'screened ivory|\.pad\b|\.liner\b|\.twill\b',_liner),
    ('Window hardware','WINDOW',r'dull lip|blued socket|oxidised alumin|satin dural',_ferrule),
    ('Window enamel','WINDOW',r'satin edge enamel|glossy roller',_rim),
    ('Anodised shields','ASCENT',r'5056|punched alumini',_cheeks),
    ('Outer nozzle','SKIRT',r'diffusion aluminide|bell exterior',_bell),
    ('Aluminised film','SKIRT ASCENT',r'kapton (thin|[25]mil)',_foil),
    ('Mare soil','MARE',r'highlands|regolith|mare soil',_mare),
    ('Ocean reflectance','HOME',r'geography|ocean surface',_ocean),
)


def apply():
    """Improve the materials of the set that is in the scene."""
    used = defaultdict(set)
    for ob in bpy.context.scene.objects:
        if ob.type in {'MESH','FONT','CURVE','SURFACE'}:
            for slot in ob.material_slots:
                if slot.material:
                    used[slot.material].add(ob)
    maps = {}
    reached = defaultdict(set)
    untouched = []
    for m, obs in sorted(used.items(), key=lambda item:item[0].name):
        nt = m.node_tree if m.use_nodes else None
        if not nt or '_EMIT_' in m.name or m.name.startswith('BLOCK_'):
            continue
        if any(n.type=='EMISSION' or (n.type=='BSDF_PRINCIPLED' and
               (n.inputs['Emission Strength'].is_linked or n.inputs['Emission Strength'].default_value>0))
               for n in nt.nodes):
            continue
        owner = m.name.partition('_')[0].upper()
        found = False
        for kind, scopes, pattern, edit in _RULES:
            if owner not in scopes.split() or not re.search(pattern,m.name,re.I):
                continue
            found = True
            try:
                s = _Finish(m,obs,kind)
                if s.p is None and edit not in (_mare,_cover):
                    break
                s.maps = maps
                edit(s)
                if s.edits:
                    s.commit()
                    reached[kind].update(obs)
            except Exception as err:
                print('SURFACE skipped',kind,m.name,repr(err))
            break
        if not found:
            untouched.append(m.name)
    for kind, obs in reached.items():
        print('SURFACE %s: %d objects'%(kind,len(obs)))
    print('SURFACE unrecognised / retained:',', '.join(untouched) or 'none')
