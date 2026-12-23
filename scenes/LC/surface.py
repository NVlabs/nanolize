"""39A, July. A final pass over the existing paint, hot metal and steel.

Everything upstream of the Principled inputs stays in place. In particular the
builder's masking, brushed lay, edge relief, exposure to water and timings remain
live. No data is written to the objects or their geometry.
"""
from collections import defaultdict
import re
import math
import bpy


class _Finish:
    """Append a layer, retaining a linked source or its socket value."""
    def __init__(self, mat, bsdf):
        self.mat = mat
        self.p = bsdf
        self.nt = mat.node_tree
        self._pos = {}
        # An upstream animated node stays in the chain. If the builder has
        # keyed the BSDF socket itself, leave that input completely alone.
        self._keyed = set()
        animation = self.nt.animation_data
        if animation:
            self._keyed.update(c.data_path for c in animation.drivers)
            if animation.action:
                self._keyed.update(c.data_path for c in animation.action.fcurves)
        self._y = min(n.location.y for n in self.nt.nodes) - 430
        self._x = bsdf.location.x - 2650

    def node(self, kind, row, name=''):
        n = self.nt.nodes.new('ShaderNode' + kind)
        y = self._pos.get(row, self._y)
        n.location = (self._x + row * 210, y)
        self._pos[row] = y - (460 if kind.startswith('Tex') else 270)
        n.label = '39A / ' + (name or n.name.split('.')[0])
        return n

    def put(self, pin, source):
        if isinstance(source, bpy.types.NodeSocket):
            self.nt.links.new(source, pin)
        elif pin.type == 'RGBA' and isinstance(source, (float, int)):
            pin.default_value = (source, source, source, 1.)
        else:
            pin.default_value = source

    def read(self, slot):
        pin = self.p.inputs[slot]
        if pin.is_linked:
            return pin.links[0].from_socket
        v = pin.default_value
        return tuple(v) if pin.type in {'RGBA', 'VECTOR'} else v

    def set(self, slot, x):
        pin = self.p.inputs[slot]
        if self._keyed and pin.path_from_id('default_value') in self._keyed:
            return
        self.put(pin, x)

    def op(self, col, code, *args, clamp=False, label=''):
        n = self.node('Math', col, label or code)
        n.operation = code
        n.use_clamp = clamp
        for pin, x in zip(n.inputs, args):
            self.put(pin, x)
        return n.outputs[0]

    def mad(self, col, x, gain, offset, clamp=False, label=''):
        return self.op(col, 'MULTIPLY_ADD', x, gain, offset, clamp=clamp, label=label)

    def tune(self, key, mul, add=0.):
        self.set(key, self.mad(11, self.read(key), mul, add, True, key))

    def mix(self, col, weight, a, b, mode='MIX', label=''):
        n = self.node('MixRGB', col, label or mode)
        n.blend_type = mode
        for pin, v in zip(n.inputs, (weight, a, b)):
            self.put(pin, v)
        return n.outputs[0]

    def dye(self, x, amount=1., label='Wash'):
        self.set('Base Color', self.mix(11, amount, self.read('Base Color'), x, 'MULTIPLY', label))

    def scale(self, col, vec, fac, offset=(0.,0.,0.)):
        n = self.node('VectorMath', col, 'Metres')
        n.operation = 'MULTIPLY_ADD'
        for i,a in enumerate((vec,fac,offset)):
            self.put(n.inputs[i], a)
        return n.outputs[0]

    def noise(self, vec, size, detail=2., col=2):
        n = self.node('TexNoise', col, 'Surface breakup')
        self.put(n.inputs[0], vec)
        n.inputs['Scale'].default_value = size
        n.inputs['Detail'].default_value = detail
        return n.outputs[0]

    def local(self, ref=None):
        t = self.node('TexCoord', 0, 'Assembly space')
        if ref:
            t.object = ref
        return t.outputs['Object']

    def xyz(self, vec, col=1):
        n = self.node('SeparateXYZ', col)
        self.put(n.inputs[0], vec)
        return n.outputs[:]

    def sample(self, uv, im, col=4):
        n = self.node('TexImage', col, im.name)
        n.image = im
        self.put(n.inputs[0], uv)
        return n.outputs['Color']

    def bump(self, height, mm, strength):
        n = self.node('Bump',10,'Pressed sheet')
        n.inputs['Strength'].default_value = strength
        n.inputs['Distance'].default_value = mm*.001
        if self.p.inputs['Normal'].is_linked:
            self.put(n.inputs['Normal'],self.read('Normal'))
        self.put(n.inputs['Height'],height)
        self.set('Normal',n.outputs[0])


def _color(v):
    return (*v,1.)


def _match(name, pattern):
    return bool(re.search(pattern,name))


def _kind(mat, surfaces, objects):
    """Work by family, role and shader. Leave new or ambiguous finishes alone."""
    n = mat.name.lower()
    if not surfaces or '_emit_' in n:
        if _match(n, r'^(fire|steam|south|north|spray|douse|gas|cape)[._ ]|_emit_'):
            return 'Flow and emission'
        return None
    if len(surfaces) != 1:
        return None
    p = surfaces[0]
    metal = p.inputs['Metallic'].default_value
    r,g,b = mat.diffuse_color[:3]
    if _match(n, r'^(stack|fin|sv)[._]'):
        if _match(n, r'\b(rime|ice|hoar|frost)\b'):
            return 'Tank frost'
        if _match(n, r'frozen substrate|flag|stars|stripe|union|vermilion|legend|carbon b|mask\b|id patch|station white'):
            return 'Markings and ice substrate'
        if _match(n, r'black roll|black fairing|(?:cowl|pressed|washed) carbon|\broll$|carbon lacquer') and metal < .32:
            return 'Carbon paint'
        if _match(n, r'barrel porcelain|enamel fairing|(?:cowl|pressed) porcelain|washed ivory|\benamel$|adapter coating') and metal < .32:
            return 'Porcelain paint'
        if _match(n, r'fin titanium|titanium [0-9]|formed chisel|aft wrap|aft bend|leading hem') and metal>.58:
            return 'Rolled titanium'
        if _match(n, r'thermal boot|heat strip|bronzed thermal|heatshield|cowl aft') and metal>.45:
            return 'Thermal skirts'
        if _match(n, r'radiant shield|heat panel|shield overlap'):
            return 'Shield skin'
        if _match(n, r'nozzle') and metal>.5:
            return 'Exposed lip'
        if _match(n, r'insulation s(ii|iv)|thermal insulation'):
            return 'Upper insulation'
        if _match(n, r'anodized sectors|service panels|brushed shell') and metal>.6:
            return 'Service drum'
        return 'Flight fittings'
    if n.startswith('bells'):
        if _match(n, r'alumini[sz]ed|jacket|quilt') or any(o.name.startswith('SV.Quilt') for o in objects):
            return 'Sewn jackets'
        if _match(n, r'manifold|duct|splice foil'):
            return 'Duct covers'
        if _match(n, r'\b(shield|panel)\b'):
            return 'Shield skin'
        if _match(n,r'welt|heat|lock|cuff|drawn|satin|straw|braid|strap|retainer|hem') and metal>.44:
            return 'Bell hardware'
        return 'Seals and recesses'
    if _match(n,r'^(pad\.l\.|crown|arms|steel)'):
        if _match(n,r'vault|machinery yellow|sun on crown|crane paint|yellow housing'):
            return 'Crane yellow'
        if _match(n, r'^steel.*\.(mill|baked|patch|stud|plated|gland|wire|iron|zinc|dull|dark)(\.\d+)?$'):
            return 'Port and fixings'
        if (_match(n, r'oxide|red lead|weld primer|mill primer|orange lead|aged lead|lead primer|vermilion|sun shop|touch up|lower chord|\.(primer|red)$')
            and (r>1.3*g or _match(n, r'oxide|lead|vermilion|lower chord')) and metal < .5):
            return 'Truss paint'
        if _match(n,r'elevator|ferric grey|galvanized|stainless|jacket aluminium|lagging|insulation|pane\b|glazing'):
            return 'Tower services'
        return 'Small fittings and cables'
    if _match(n,r'^(pad\.m\.|deck)'):
        if _match(n, r'mast hood|hold.down cover|heat shield white|sill enamel|drain panel'):
            return 'Hoods and housings'
        if _match(n, r'mast upright|casting|machine cover|anvil wear|rib wear|foot oil|steel web|worn seat'):
            return 'Iron castings'
        return 'Launch table and hoses'
    if _match(n,r'^pad\.g\.(beton|apron)'):
        return 'Ramp concrete'
    if _match(n,r'^(life|ice)[._]'):
        return 'Loose ice'
    if _match(n,r'^(cape|site|pad\.g|sky)[._]'):
        return 'Terrain and water'
    if _match(n,r'^(spray|douse|fire|south|north)[._]'):
        return 'Flow and emission'
    return None


def _steel(f, kind, ctx):
    n = f.mat.name.lower()
    if kind == 'Crane yellow':
        # Rich chrome yellow through the firelight. The eaves and window
        # surround stay darker than the curved, south-facing skin.
        geo = f.node('NewGeometry',0,'Normal to the weather')
        up = f.xyz(geo.outputs['True Normal'])[2]
        crown = f.mad(3,up,1.18,.04,True)
        f.dye(f.mix(6,crown,(1.018,.964,.543,1.),(1.04,1.00,.85,1.)))
        f.tune('Roughness',.87,.08)
        return
    if kind == 'Tower services':
        if _match(n,r'lagging|insulation|aluminium'):
            f.dye((.94,.976,1.02,1.))
            f.tune('Roughness',.91)
        elif _match(n,r'pane|glazing'):
            f.dye((.51,.60,.66,1.))
            f.tune('Roughness',1.,.042)
        else:
            f.dye((.73,.78,.83,1.) if 'elevator' in n else (.90,.96,1.,1.))
        return
    # Per rolled piece. The old fixed crane lattice, travelling trusses
    # and heads painted during overhaul have seen different service.
    geo = f.node('NewGeometry',0,'Mill length')
    rnd = geo.outputs['Random Per Island']
    if kind == 'Port and fixings':
        if _match(n,r'\.(mill|patch|baked)'):
            f.dye((.84,.91,1.,1.))
            f.tune('Roughness',.92)
        else:
            f.dye(f.mix(4,rnd,(.69,.71,.74,1.),(1.04,1.09,1.16,1.)))
            f.tune('Roughness',.86,f.mad(6,rnd,.097,-.023))
        return
    beam = f.mad(2,rnd,.38,.61)
    light = f.xyz(geo.outputs['True Normal'])[2]
    fade = f.mad(4,light,.33,.06,True)
    if 'seasoned' in n:
        # Variation in repaint age and old runoff already in this shader.
        rgb = (.68,.81,.88)
        beam = f.mad(3,rnd,.17,.87)
    elif n.startswith('crown'):
        rgb = (.60,.67,.76)
    elif 'lower chord' in n or n.startswith('arms'):
        rgb = (.92,1.04,1.01)
    else:
        rgb = (.78,.90,.94)
    coat = f.mix(6,fade,_color(rgb),(1.03,1.43,1.62,1.))
    f.dye(f.mix(9,beam,0.,coat),label='Weathered red lead')
    f.tune('Roughness',.94,f.mad(8,rnd,.112,-.012))
    f.tune('Specular IOR Level',.82)


def _bells(f, kind, ctx):
    n = f.mat.name.lower()
    # Locate the hot working edge in engine metres. Sizing and stitch
    # abrasion are supplied per gore by BELLS. Keep their variation.
    if kind in ('Sewn jackets','Duct covers','Exposed lip'):
        co = f.local()
        pulls = f.noise(f.scale(1,co,(1.,1.,.29)),8.6,2.6)
        broken = f.mad(4,pulls,2.91,-.97,True,'Aluminium and fibre')
        if kind == 'Exposed lip':
            f.dye((.31,.34,.37,1.))
            f.tune('Roughness',.85,f.mad(8,broken,.138,-.019))
            return
        bright = f.mix(6,broken,(.677,.702,.735,1.),(1.06,1.10,1.135,1.))
        if kind == 'Sewn jackets':
            z = f.xyz(co)[2]
            cuff = f.mad(5,z,-3.15,f.mad(3,pulls,.58,.94),True,'Exhaust at the hem')
            bright = f.mix(8,cuff,bright,(.18,.148,.131,1.))
            f.dye(bright,label='Heat at turnback')
            f.tune('Roughness',.92,f.mad(8,broken,-.069,.047))
        else:
            f.dye(bright)
            f.tune('Roughness',.96,f.mad(8,broken,-.07,.041))
        return
    if kind == 'Shield skin':
        # The disc faces the hole. Keep the seams visible inside the
        # broad specular return from below. Heat-blued backing at the laps.
        co = f.local()
        field = f.noise(co,3.7,2.5)
        f.dye(f.mix(5,field,(.19,.20,.23,1.),(.87,.89,.92,1.)))
        f.tune('Roughness',.92,f.mad(6,field,.152,-.023))
        f.tune('Specular IOR Level',.64)
        return
    # A cool hard highlight, a dark, oxidised return. Avoid uniform gold.
    rnd = f.node('NewGeometry',0).outputs['Random Per Island']
    if _match(n, r'heat|lock|welt|braid|cuff'):
        f.dye(f.mix(5,rnd,(.507,.525,.54,1.),(.85,.89,.929,1.)))
    elif 'drawn strip' in n:
        f.dye((.665,.70,.766,1.))
    else:
        f.dye(f.mix(5,rnd,(.675,.702,.75,1.),(1.02,1.047,1.085,1.)))
    f.tune('Roughness',.932,f.mad(7,rnd,.079,-.015))


def _deck(f, kind, ctx):
    # Preserve the keyed quench front, baked oil and joint masks. Vary
    # chalking on the exposed faces, bluing in the heel of the casting.
    geo = f.node('NewGeometry',0)
    up = f.xyz(geo.outputs['True Normal'])[2]
    top = f.mad(4,up,.64,.13,True)
    if kind == 'Hoods and housings':
        f.dye(f.mix(6,top,(.92,.99,1.04,1.),(1.1,1.1,1.11,1.)))
        f.tune('Roughness',.94,f.mad(7,top,.092,-.026))
    else:
        f.dye(f.mix(6,top,(.71,.77,.84,1.),(.99,1.042,1.10,1.)))
        f.tune('Roughness',.9,f.mad(7,top,.08,-.016))


def _barrel_mask(ctx):
    """One developed strip from 5 to 26 m. 16 texels per thrust flute.

    R is the dust and thin residue sheltered at laps. G is the discontinuous
    film below the collars. B measures variation across the rolls of sheet.
    Periodic in longitude only. The broad courses between welds stay clean.
    """
    if 'barrel' in ctx:
        return ctx['barrel']
    import numpy as np
    ran = np.random.default_rng(391969)
    w,h = 224*16,1536
    f = np.float32
    u = (np.arange(w,dtype=f)[None,:]+.5)/w
    z = 5.+21.*(np.arange(h,dtype=f)[:,None]+.5)/h

    def field(nx,ny):
        # Smooth interpolation, with one common sample down the closing lap.
        a = ran.standard_normal((ny+1,nx),dtype=f)
        v = (z-5.)/21.*ny
        x = u*nx
        i,j = x[0].astype('i'), v[:,0].astype('i')
        dx,dy = x-i.astype(f), v-j[:,None].astype(f)
        dx = dx*dx*(3.-2.*dx)
        dy = dy*dy*(3.-2.*dy)
        line = a[:,i]*(1.-dx)+a[:,(i+1)%nx]*dx
        return line[j]*(1.-dy)+line[j+1]*dy

    def limit(a):
        return np.clip(a,0.,1.)

    pigment = np.zeros((h,w),dtype=f)
    wet = np.zeros_like(pigment)
    fine = field(1031,65)*.21 + field(1885,430)*.11
    panel = field(29,9)*.18 + field(134,11)*.12 + field(426,32)*.053
    # The valleys of the hats keep wash water. Vary their state individually,
    # in groups at a splice, and over the height of the skirt.
    for count,lo,hi in ((224,5.545,11.93),(216,18.78,25.31)):
        a = count*u
        ix = np.floor(a).astype('i')
        p = a-ix.astype(f)
        r = ran.uniform(.09,.82,(1,count)).astype(f)[:,ix[0]]
        valley = limit(np.minimum(p-.31,1.13-p)*6.8)
        seam = np.exp(-((p-.493)/.09)**2)+np.exp(-((p-.95)/.08)**2)
        sl = (z[:,0]>lo)&(z[:,0]<hi)
        age = limit(r+.38*panel[sl]+.39*fine[sl])
        pigment[sl] += age*(valley*.171+seam*.15)
        wet[sl] += limit(1.45*age-.62)*valley*.34
        # Sand and oxide stop against the turned out bottom edge.
        pigment[sl] += np.exp(-(z[sl]-lo)/.132)*valley*age*.51
    # Narrower, tapering runs start at the lower edge of the rolled bands.
    # No artificial rows of lines on the RP-1 courses.
    groups = field(52,15)
    for edge,fall in ((6.751,.45),(10.29,.73),(11.90,1.61),
                      (18.65,.90),(25.25,2.58)):
        take = (z[:,0] > edge-fall*1.9)&(z[:,0] < edge+.015)
        d = edge-z[take]
        runs = limit(fine[take]*1.45+.31*groups[take]+.15*panel[take]+.21)
        tail = limit(runs-d/fall*.56)
        edge_mark = np.exp(-np.abs(d)/.045)*limit(.46+fine[take])
        pigment[take] += .177*tail+.211*edge_mark
        wet[take] += .63*tail+.22*edge_mark
    wet += limit(groups*.2+fine+.11)*limit((z-19.)*.32)*.49
    img = bpy.data.images.new('39A / S-IC flutes and courses',width=w,height=h,alpha=False)
    img.colorspace_settings.name='Non-Color'
    pixels = np.ones((h,w,4),dtype=f)
    pixels[:,:,0] = limit(pigment)
    pixels[:,:,1] = limit(wet)
    # Neutral where height clamps on the shoulder and upper stages.
    pixels[:,:,2] = limit(panel*limit(26.-z)*limit(z-5.)+.5)
    img.pixels.foreach_set(pixels.ravel())
    img.update()
    img.pack()
    ctx['barrel']=img
    return img


def _film(ctx):
    if 'wash' not in ctx:
        import assets
        path = assets.path('acg_surfaceimperfections003','opacity')
        im = assets.image(path,'Non-Color')
        if not im.packed_file:
            im.pack()
        ctx['wash'] = im
    return ctx['wash']


def _flight(f, kind, ctx):
    n = f.mat.name.lower()
    if kind == 'Service drum':
        # The outer sectors sit directly between two very bright whites.
        # Broaden the reflected sky outside the machined highlight.
        f.dye((.692,.713,.746,1.))
        f.tune('Roughness',.82,.007)
        return
    if kind == 'Upper insulation':
        f.dye((.875,.888,.885,1.))
        f.tune('Roughness',.93)
        f.tune('Coat Weight',1.,.087)
        f.tune('Coat Roughness',.74,.123)
        return
    if kind == 'Tank frost':
        # Do not marble the ice or interrupt the edges of the bare islands.
        # A slight difference of white from the warmer enamel.
        f.dye((.981,1.008,1.038,1.))
        return
    if kind == 'Thermal skirts':
        # Different shops supplied the sheets at B and the other three fins.
        # Equalise their heat tint but let the tooling marks come through.
        gain = (.776,.823,.93,1.) if n.startswith('fin') else (.82,.875,.968,1.)
        f.dye(gain)
        f.tune('Roughness',.902)
        return
    if kind == 'Rolled titanium':
        _sheet(f,ctx)
        return
    black = kind == 'Carbon paint'
    # On already weathered sections keep the builder's wipe and washer
    # marks. Changes here are to specular response and paint batch.
    if _match(n, r'washed|cowl'):
        f.dye(.91 if black else .92)
        f.tune('Roughness',.92)
        f.tune('Specular IOR Level',.79 if black else .93)
        return
    if n.startswith('sv.') or 'adapter' in n:
        f.dye(.85 if black else .919)
        f.tune('Roughness',.929)
        f.tune('Specular IOR Level',.77 if black else .93)
        return
    if n.startswith('fin'):
        # Each fairing has a different lap pattern to the skirt. Do not
        # transfer the vertical ribs across this smooth conical surface.
        anchor = bpy.data.objects.get('SV.Fairing.B')
        if not anchor:
            return
        p = f.local(anchor)
        px,py,pz = f.xyz(p)
        coord = f.node('CombineXYZ',2)
        f.put(coord.inputs[0],f.mad(1,py,.18,f.mad(0,px,.17,-.71)))
        f.put(coord.inputs[1],f.mad(1,pz,.151,-.80))
        wash = f.sample(coord.outputs[0],_film(ctx),3)
        under = f.mad(2,pz,1.36,-10.18,True)
        above = f.mad(2,pz,-8.,73.3,True)
        below = f.mad(3,pz,-.99,6.64,True)
        catch = f.mad(4,above,under,below)
        water = f.mad(6,wash, f.mad(5,catch,1.57,.91),-.091,True)
        dust = f.mad(7,water,.202,0.)
        lay = f.noise(p,1.95,3.)
    else:
        frame = bpy.data.objects.get('SV.SIC.Datum')
        if not frame:
            return
        co = f.local(frame)
        x,y,z = f.xyz(co)
        theta = f.op(2,'ARCTAN2',y,x)
        turn = f.mad(3,theta,1./math.tau,0.)
        height = f.mad(3,z,1./21.,-5./21.,True)
        pair = f.node('CombineXYZ',4,'Developed shell')
        f.put(pair.inputs[0],turn)
        f.put(pair.inputs[1],height)
        mask = f.sample(pair.outputs[0],_barrel_mask(ctx),5)
        dust,water,lay = f.xyz(mask,6)
        # The map ends above the last machined belt. Keep other stages and
        # faired regions clear of the skirt pattern.
        end = f.mad(5,z,-3.,77.,True)
        rad = f.node('CombineXYZ',2,'Radius at the seam')
        f.put(rad.inputs[0],x)
        f.put(rad.inputs[1],y)
        length = f.node('VectorMath',3)
        length.operation = 'LENGTH'
        f.put(length.inputs[0],rad.outputs[0])
        wall = f.mad(4,length.outputs['Value'],-9.,46.87,True)
        on_skirt = f.op(6,'MULTIPLY',wall,end)
        water = f.op(7,'MULTIPLY',water,on_skirt)
        dust = f.op(7,'MULTIPLY',dust,on_skirt)
        if 'pressed' in n:
            # Wet front from the builder's animated shader takes precedence.
            water = f.mad(8,water,.51,0.)
            dust = f.mad(8,dust,.74,0.)
    # Porcelain enamel, aged primarily in gloss. Carbon retains a little
    # warm undercoat and deeper troughs. White ice must still be the whitest
    # solid in sun. The additive film catches a narrow moving glint.
    power = f.mad(8,lay,.153,.837 if not black else .751)
    deposited = f.mix(9,dust,1.,(.37,.35,.32,1.))
    cool = f.mix(10,power,0.,deposited)
    f.dye(cool,label='Wiped enamel')
    rough = f.mad(9,lay,-.164,.102)
    f.tune('Roughness',.91, f.mad(10,water,-.117,rough))
    f.tune('Coat Weight',.92, f.mad(9,water,.37,.019))
    f.tune('Coat Roughness',.80,f.mad(9,water,-.112,.019))
    f.tune('Specular IOR Level',.73 if black else .93, f.mad(10,water,.21,.0))
    if 'fairing' in n:
        f.bump(lay,2.2,.57)


def _sheet(f,ctx):
    n = f.mat.name.lower()
    if not n.startswith('fin'):
        f.dye((.705,.728,.75,1.))
        f.tune('Roughness',1.,.02)
        return
    # One cut over the entire blade, x=6.04..9.60, z=4.89..8.62 m.
    anchor = bpy.data.objects.get('SV.Fairing.B')
    if not anchor:
        return
    p = f.local(anchor)
    x,_,z = f.xyz(p)
    uv = f.node('CombineXYZ',3,'Rolled plate')
    f.put(uv.inputs[0],f.mad(2,x,.258,-1.51))
    f.put(uv.inputs[1],f.mad(2,z,.258,-1.243))
    wash = f.sample(uv.outputs[0],_film(ctx),4)
    # Under the turned leading edge and at the aft brake the alloy has been
    # wiped by hand. Intersect two fields to prevent a hard linear gradient.
    lead = f.mad(3,x,-.638,12.477)
    d = f.op(4,'SUBTRACT',lead,z)
    bend = f.mad(5,d,-2.25,1.07,True)
    aft = f.mad(5,z,-1.77,10.22,True)
    edge = f.op(6,'MAXIMUM',bend,aft)
    wear = f.mad(7,wash,f.mad(6,edge,1.88,1.46),-.07,True)
    f.dye(f.mix(9,wear,(.966,.996,1.05,1.),(.639,.664,.704,1.)))
    f.tune('Roughness',.922,f.mad(8,wear,.130,-.004))
    # Sub-millimetre dish in the sheet breaks the broad sky reflection.
    if sum(n.type=='BUMP' for n in f.nt.nodes) >= 2:
        return
    press = f.noise(f.scale(1,p,(1.1,.2,.57)),3.28,2.)
    f.bump(press,1.86,.63)


_LAYERS = {
    _flight: ('Service drum','Upper insulation','Carbon paint','Porcelain paint','Tank frost','Rolled titanium','Thermal skirts'),
    _steel: ('Truss paint','Crane yellow','Tower services','Port and fixings'),
    _bells: ('Sewn jackets','Bell hardware','Shield skin','Duct covers','Exposed lip'),
    _deck: ('Hoods and housings','Iron castings'),
}


def apply():
    """Improve the materials of the set that is in the scene."""
    users = defaultdict(set)
    for ob in bpy.context.scene.objects:
        if ob.type not in {'MESH','CURVE','FONT','CURVES','VOLUME','SURFACE'}:
            continue
        for slot in ob.material_slots:
            if slot.material:
                users[slot.material].add(ob)
    groups = defaultdict(list)
    unknown = []
    for m,obs in users.items():
        try:
            shaders = [n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'] if m.use_nodes else []
            group = _kind(m, shaders, obs)
            if group:
                groups[group].append((m, shaders[0] if shaders else None))
            else:
                unknown.append(m.name)
        except Exception:
            unknown.append(m.name)
    jobs = {kind:fn for fn,kinds in _LAYERS.items() for kind in kinds}
    ctx = {}
    for kind, rows in sorted(groups.items()):
        seen = set()
        skipped = []
        try:
            for mat, bsdf in rows:
                seen.update(users[mat])
                if kind not in jobs or mat.get('39A_surface'):
                    continue
                try:
                    jobs[kind](_Finish(mat, bsdf),kind,ctx)
                    mat['39A_surface'] = True
                except Exception as e:
                    skipped.append(mat.name+' '+str(e))
        except Exception as e:
            skipped.append(str(e))
        status = 'finished' if kind in jobs else 'retained'
        print('SURFACE %s %s / %d object(s), %d material(s)' % (kind,status,len(seen),len(rows)),
              ('skipped '+str(skipped)) if skipped else '')
    print('SURFACE unrecognised:', ', '.join(sorted(unknown)) if unknown else 'none')
