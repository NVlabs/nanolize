"""Materials of Mobile Launcher 1. The low-frequency wear follows the real
seams, heat load and drainage. The small-scale marks come from CC0 metal
and glass surface texture data. All masks are packed at build time.
"""
import bpy
import base
import shared as s
import numpy as np

SEED = 39190716
R, B, Z = base.RIM, base.BOTTOM, base.DECK_Z
MAP_W, MAP_H = 1392, 776          # just under 10 mm / texel
# Oxide leached from old bolt seats. Side, seam index, fixing, length, width
WEEPS = [(0,3,2,.87,.024),(0,4,1,.94,.047),
         (1,0,3,1.43,.067),(1,1,2,1.28,.042),(1,1,3,.43,.028),(1,2,3,.62,.026),
         (1,3,2,.54,.055),(1,5,2,1.27,.036),(1,6,2,.41,.017),
         (2,2,1,1.7,.061),(2,4,2,1.70,.050),(2,6,1,.87,.078),
         (3,7,2,1.57,.051)]

# ----- Mask generation --------------------------------------------------

def lerp_noise(r, w, h, nx, ny):
    """Coarse random field, different lengths along/across the direction
    of drainage. Linear interpolation leaves the short-lived runs angular."""
    lattice = r.standard_normal((ny+1,nx+1),dtype=np.float32)
    x = np.linspace(0,nx,w,endpoint=False,dtype=np.float32)
    y = np.linspace(0,ny,h,endpoint=False,dtype=np.float32)
    i,j = x.astype(int),y.astype(int)
    x = x-i.astype(np.float32)
    y = (y-j.astype(np.float32))[:,None]
    across = lattice[:,i]*(1-x) + lattice[:,i+1]*x
    return across[j,:]*(1-y) + across[j+1,:]*y

def sat(a):
    return np.clip(a,0.,1.)

def pack(name, pixels):
    h,w,c = pixels.shape
    assert c==4
    pic = bpy.data.images.new('DECK_'+name,w,h,alpha=False,float_buffer=False)
    pic.colorspace_settings.name = 'Non-Color'
    pic.pixels.foreach_set(np.ascontiguousarray(pixels,np.float32).reshape(-1))
    pic.update()
    pic.pack()
    return pic

def liner_atlas(seams, courses, patches, welds):
    """One image, four quadrants. R mill scale and char, G residual film,
    B iron oxide. Edges follow actual panel cuts, gravity points down.
    The collars shelter tiny dry crescents, water collects below them."""
    w,h = MAP_W, MAP_H
    y = np.linspace(-R-.07,R+.07,w,dtype=np.float32)[None,:]
    z = np.linspace(B-.07,Z+.07,h,dtype=np.float32)[:,None]
    out = np.ones((2*h,2*w,4),np.float32)
    bolts = (B+.17,B+2.46,B+4.95,Z-.29)
    for side in range(4):
        r = np.random.default_rng(SEED+side)
        def f(x,z):
            return lerp_noise(r,w,h,x,z)
        # Background mill scale, rain tracks and chips near the welds.
        fine = f(670,375)
        drip = f(112,5)*.66+f(340,16)*.43+f(650,41)*.27
        coarse = f(9,4)*.57+f(18,10)*.22+f(53,34)*.16
        wavering = f(35,21)*.65+f(100,57)*.29+fine*.12
        char = .31+.119*coarse+.065*drip+.014*fine+.045*wavering
        damp = .31+.32*f(8,4)+.24*drip+.20*coarse+.071*fine+.18*wavering
        oxid = np.zeros_like(damp)
        # Radiant heat from the four corner engines. Older salt deposits
        # survive in the cooler panels. Runoff slows at horizontal joints.
        hot = np.exp(-.50*((abs(y)-abs(base.F1_XY[0][0]))/1.47)**2)
        # A widening band from each outer bell. Pale deposits near the
        # bottom are cut by the darker heat tracks. The centre runs cooler.
        a = abs(abs(y+.097*coarse+.07*wavering)-abs(base.F1_XY[0][0]))
        lobe = sat((.88-z*.36-a+.088*drip)*1.43)*sat((.97-z+.19*coarse)*1.49)
        char += .145*hot*sat((1.7-z)*.56)+.36*lobe
        char -= .23*sat((B+.85-z+.23*drip+.17*wavering)*1.51)*(1-.8*lobe)
        oxid += .24*sat(1-abs(lobe-.39)*2.65)*sat(.58+wavering)
        damp -= .20*hot*sat(-z*.4)
        for zz in courses:
            dz = z-zz+.105*wavering+.061*drip
            char += .28*np.exp(-np.abs(dz)*9.5)
            char += .26*np.exp(-np.abs(z-zz)*38)
            damp += .31*np.exp(-np.abs(dz)*5.8)
            damp += .25*np.exp(-np.abs(z-zz)*20)
        # Hot & cold strips are different widths along the grain. Old damp
        # trails can run into the next course, free drops belong to LIFE.
        for j,yy in enumerate(seams):
            lo = max(0,int(w*((yy-.55+R+.07)/(2*R+.14))))
            hi = min(w,int(w*((yy+.55+R+.07)/(2*R+.14))))
            ix = slice(lo,hi)
            dy = y[:,ix]-yy
            d = np.abs(dy+.029*wavering[:,ix])
            char[:,ix] += (.1+.11*r.random())*np.exp(-d*7)+.20*np.exp(-abs(dy)*47)
            damp[:,ix] += np.exp(-d*8)*r.uniform(-.39,.68)
            for k,z0 in enumerate(bolts):
                distance = np.sqrt(dy**2+(z-z0)**2)
                halo = np.exp(-(distance*9.2)**2)
                char[:,ix] += halo*.31
                damp[:,ix] -= halo*.37
                oxid[:,ix] += .25*halo
                # The wet edge runs round the washer instead of through it.
                if r.random()>.32:
                    length = r.uniform(.15,1.3)
                    for direction in (-1.,1.):
                        path = .045*direction+.010*wavering[:,ix]
                        ribbon = np.exp(-np.abs(dy-path)*r.uniform(14,41))
                        run = sat((z0-z)*18)*sat(1+(z-z0)/length)
                        damp[:,ix] += run*ribbon*r.uniform(.50,1.)
                        char[:,ix] += run*ribbon*.41
            for n,jj,k,length,width in WEEPS:
                if n!=side or j!=jj:
                    continue
                t = (bolts[k]-z)/length
                for i in range(4):
                    drift = np.cumsum(r.uniform(-.0055,.0055,(h,1)).astype(np.float32),axis=0)
                    drift -= drift[int((bolts[k]-B+.07)*h/(Z-B+.14))].copy()
                    path = r.choice((-.033,.033))+drift+wavering[:,ix]*.009
                    spread = width*r.uniform(.43,1.51)*sat(1-t*.80)+.005
                    trail = np.exp(-np.abs(dy-path)/spread)
                    shape = sat((1-t*r.uniform(.89,1.48))*3.)*sat(t*38.)
                    oxid[:,ix] += trail*shape*(.72+.34*fine[:,ix])
                    damp[:,ix] += trail*shape*.22
        # Heat colours at the two edges of every repair, blackened
        # gasket tracks and short runs trapped behind the lower edge.
        for n,j,z0,ww,hh in patches:
            if n!=side: continue
            ix = slice(max(0,int((R+seams[j]-.67)*w/(2*R))),min(w,int((R+seams[j]+.67)*w/(2*R))))
            yy = y[:,ix]-seams[j]
            edge = np.maximum(np.abs(yy)-ww/2,abs(z-z0)-hh/2)
            heat = sat(.87+.18*fine[:,ix]+.35*wavering[:,ix])
            burn = np.exp(-np.abs(edge)*14)
            char[:,ix] += .47*burn*heat
            oxid[:,ix] += .34*burn*heat
            damp[:,ix] -= .29*burn
            for k in (-1,1):
                dist = abs(yy-k*(ww*.5-.042)+wavering[:,ix]*.016)
                trail = (np.exp(-dist*29)*sat(1.-(z0-z)*1.73)*sat((z0-z)*18))
                damp[:,ix] += .91*trail
                oxid[:,ix] += .5*trail
        for n,j,z0,run in welds:
            if n!=side: continue
            ix = slice(max(0,int((R+seams[j]-.52)*w/(2*R))),min(w,int((R+seams[j]+.52)*w/(2*R))))
            dist = np.hypot(y[:,ix]-seams[j],np.maximum(0.,abs(z-z0-.5*run)-run*.5))
            halo = np.exp(-dist*15)
            char[:,ix] += halo*(.49+.11*wavering[:,ix])
            oxid[:,ix] += sat(1-abs(dist-.056)*24)*(.37+.14*fine[:,ix])
            damp[:,ix] -= .56*halo
        block = out[side//2*h:(side//2+1)*h,side%2*w:(side%2+1)*w]
        block[:,:,0] = sat(char)
        block[:,:,1] = sat(damp)
        block[:,:,2] = sat(oxid)
    return pack('Liner change history',out)

def wicking(seams, courses, patches):
    """Detail in metres. R residual strings of water pinned to scale,
    G mineral deposits where earlier runs dried, B tools scuffing the seat.
    This is one nonrepeating set of masks for the inner walls. The original
    steel, the dry deposits and the repair marks stay still under the film.
    """
    w,h = 2496,1400
    out = np.zeros((h*2,w*2,4),np.float32)
    out[:,:,3] = 1.
    y = np.linspace(-R-.07,R+.07,w,dtype=np.float32)
    z = np.linspace(B-.07,Z+.07,h,dtype=np.float32)
    def local(y0,y1,z0,z1):
        a,b = np.searchsorted(y,[y0,y1])
        c,e = np.searchsorted(z,[z0,z1])
        return block[c:e,a:b],y[None,a:b],z[c:e,None]
    for side in range(4):
        r = np.random.default_rng(SEED+122+side)
        block = out[h*(side//2):h*(side//2+1),w*(side%2):w*(side%2+1)]
        def run(at,start,length,width,wet):
            m,u,v = local(at-.16,at+.16,start-length-.05,start+.06)
            if not m.size: return
            # The thinner remnants follow a random walk within the wider,
            # chalk-coloured track. Some tracks have dried down to the hem.
            rows = len(v)
            step = r.standard_normal((rows,1),dtype=np.float32)
            line = np.cumsum(step*.0016,axis=0)
            line -= line[-1:].copy()
            t = (start-v)/length
            dy = u-at-line
            taper = sat(1-t*.78)
            flutter = lerp_noise(r,1,rows,1,max(3,rows//9))
            hair = lerp_noise(r,1,rows,1,max(3,rows//3))
            width = width*(.37+.63*taper)*(.98+.18*flutter+.093*hair)
            raw = np.abs(dy)-width
            ends = sat((1-t)*5+.21*flutter+.1*hair)*sat(t*15)
            band = np.exp(-abs(raw)*191)*ends
            m[:,:,1] += band*(.24+.13*flutter+.065*step)
            m[:,:,1] += sat((.045-abs(dy))*22)*ends*.14
            water = sat((.001-raw)*185)*ends*sat(1.24-.49*hair-.14*step)
            m[:,:,0] += water*wet
            m[:,:,2] += band*sat(.09+.12*hair+.19*step)
        def turned(at,z0,radius):
            m,u,v = local(at-.17,at+.17,z0-.17,z0+.17)
            d = np.hypot(u-at,v-z0)
            a = np.arctan2(v-z0,u-at)
            grain = r.standard_normal(d.shape,dtype=np.float32)
            # A dark gasket print with broken burrs on one angular sector.
            m[:,:,1] += np.exp(-abs(d-radius-.019)*77)*sat(.52+.15*grain)
            offset = r.random()*6.28
            for i in range(r.integers(2,6)):
                radius += r.uniform(.006,.018)
                arc = sat((np.cos(a+offset+i*.26)-r.uniform(.22,.93))*6)
                m[:,:,2] += sat(.92-abs(d-radius)*161+.14*grain)*arc
        # The middle two courses take the largest thermal strain. Keep the
        # centre of most sheets bare and concentrate the runoff at their toes.
        for j,at in enumerate(seams):
            for k,z0 in enumerate((B+2.46,B+4.95,Z-.29)):
                turned(at,z0,.047)
                if r.random()>.56 and side!=1: continue
                hand = r.choice([-1,1])
                src = at+hand*.044
                for i in range(r.integers(2,5)):
                    run(src+r.uniform(-.045,.046),z0-r.uniform(.018,.061),
                        r.uniform(.22,1.12) if i else r.uniform(.89,2.27),
                        r.uniform(.006,.021),r.uniform(.44,1.33))
            for hz in courses[1:3]:
                if r.random()<.55:
                    src = at+r.uniform(-.51,.51)
                    for i in range(r.integers(2,7)):
                        run(src+r.uniform(-.13,.13),hz-.006,r.uniform(.19,1.26),
                            r.uniform(.004,.029),r.uniform(.30,1.16))
        for n,j,z0,ww,hh in patches:
            if n!=side: continue
            for sign in (-1,1):
                src = seams[j]+sign*(ww/2-.027)
                for i in range(4):
                    run(src+r.uniform(-.034,.034),z0-hh*.46,r.uniform(.11,.91),
                        r.uniform(.005,.017),r.uniform(.61,1.12))
    return pack('Pinned tracks and seat scars',sat(out))


def chipped():
    ident = 'DECK_acg_paintedmetal004.metal'
    if ident not in bpy.data.images:
        im = bpy.data.images.load(__import__('os').environ['C2V_ASSETS']+'/pbr/acg_paintedmetal004/metal.jpg',
                                  check_existing=False)
        im.name = ident
        im.colorspace_settings.name = 'Non-Color'
        im.pack()
    return bpy.data.images[ident]

def texture(d,name):
    if name=='scoring':
        return bpy.data.images.get('DECK_acg_metal007.rough')
    # Scalar wipe and salt detail. One copy is shared by all finishes.
    ident = 'DECK_acg_surfaceimperfections003'
    if ident not in bpy.data.images:
        im = bpy.data.images.load(__import__('os').environ['C2V_ASSETS']+'/pbr/acg_surfaceimperfections003/color.jpg',
                                  check_existing=False)
        im.name = ident
        im.colorspace_settings.name = 'Non-Color'
        im.pack()
    return bpy.data.images[ident]

def panel_uv(ob,side):
    mesh = ob.data
    uv = mesh.uv_layers.new(name='DECK_Runoff')
    for lp in mesh.loops:
        _,y,z = mesh.vertices[lp.vertex_index].co
        uv.data[lp.index].uv = (.5*((y+R+.07)/(2*R+.14)+side%2),
                                .5*((z-B+.07)/(Z-B+.14)+side//2))

# ----- Native Cycles node helpers ----------------------------------------

class Surface:
    def __init__(self,mat):
        self.m = mat
        self.tree = mat.node_tree
        self.ns = self.tree.nodes
        self.link = self.tree.links.new
        self.ns.clear()
        self.bs = self.add('BsdfPrincipled',metal=mat.metallic,roughness=mat.roughness)
        output = self.add('OutputMaterial')
        self.link(self.bs.outputs[0],output.inputs[0])
        self.coords = self.add('TexCoord').outputs
        self.geo = self.add('NewGeometry').outputs

    def add(self,kind,label='',**values):
        node = self.ns.new('ShaderNode'+kind)
        if label:
            node.label = label
        for k,v in values.items():
            key = 'Metallic' if k=='metal' else k.replace('_',' ').title()
            self.wire(node.inputs[key],v)
        return node

    def wire(self,dest,data):
        if hasattr(data,'node'):
            self.link(data,dest)
        else:
            dest.default_value = data

    def set(self, name, value):
        self.wire(self.bs.inputs[name],value)

    def val(self,a,x0,x1,y0,y1,label=''):
        s = self.add('MapRange',label)
        self.wire(s.inputs[0],a)
        for i,val in enumerate((x0,x1,y0,y1),1):
            self.wire(s.inputs[i],val)
        return s.outputs[0]

    def calc(self, op, a, b, c=None, label=''):
        s = self.add('Math',label)
        s.operation = op
        for i,val in enumerate((a,b,c)):
            if val is not None:
                self.wire(s.inputs[i],val)
        return s.outputs[0]

    def mul(self,a,b):
        return self.calc('MULTIPLY',a,b)

    def plus(self,a,b):
        return self.calc('ADD',a,b)

    def mix(self,f,a,b,mode='MIX',label=''):
        s = self.add('MixRGB',label)
        s.blend_type = mode
        for i,v in enumerate((f,a,b)):
            if isinstance(v,str):
                v = s_color(v)
            self.wire(s.inputs[i],v)
        return s.outputs[0]

    def xyz(self,p,scale,offset=None):
        v = self.add('VectorMath')
        v.operation = 'MULTIPLY_ADD' if offset is not None else 'MULTIPLY'
        self.wire(v.inputs[0],p)
        self.wire(v.inputs[1],scale)
        if offset is not None:
            self.wire(v.inputs[2],offset)
        return v.outputs[0]

    def noise(self,p,scale,detail=3.,label='',moving=False):
        s = self.add('TexNoise',label)
        s.noise_dimensions = '4D' if moving else '3D'
        self.wire(s.inputs['Vector'],p)
        self.wire(s.inputs['Scale'],scale)
        self.wire(s.inputs['Detail'],detail)
        s.inputs['Roughness'].default_value=.58
        return s.outputs[0]

    def bump(self,height,distance,strength,normal=None,label=''):
        s = self.add('Bump',label)
        self.wire(s.inputs['Height'],height)
        s.invert = distance<0
        self.wire(s.inputs['Distance'],abs(distance))
        self.wire(s.inputs['Strength'],strength)
        if normal is not None:
            self.wire(s.inputs['Normal'],normal)
        return s.outputs[0]

    def pic(self,im,uv,box=False,clamp=False):
        s = self.add('TexImage',im.name)
        s.image = im
        self.wire(s.inputs[0],uv)
        if box:
            s.projection='BOX'
            s.projection_blend=.07
        if clamp:
            s.extension='EXTEND'
        return s.outputs[0]

    def split(self,value):
        n = self.add('SeparateXYZ')
        self.wire(n.inputs[0],value)
        return n.outputs[0],n.outputs[1],n.outputs[2]

    def planar(self,u,v):
        n = self.add('CombineXYZ')
        self.wire(n.inputs[0],u)
        self.wire(n.inputs[1],v)
        return n.outputs[0]

    def layout(self):
        # Keep the editable graphs legible for the next material session.
        depth = {}
        def visit(n,dist):
            if depth.get(n,-1)>=dist:
                return
            depth[n]=dist
            for i in n.inputs:
                for lk in i.links:
                    visit(lk.from_node,dist+1)
        for n in self.ns:
            if n.type=='OUTPUT_MATERIAL':
                visit(n,0)
        ys={}
        for n in list(self.ns):
            if n not in depth:
                self.ns.remove(n)
                continue
            x = depth[n]
            n.location=(430-295*x,ys.get(x,0.))
            ys[x] = n.location.y-(475 if n.type in ('TEX_IMAGE','TEX_NOISE','TEX_COORD') else 350)
        if self.tree.animation_data and self.tree.animation_data.action:
            self.tree.animation_data.action.name = self.m.name+' pressure'

s_color = s._rgba

def film(g,wet,normal,scale=10.,pinned=None):
    """Water film quivers at the actual capture rates. Integrate the
    pressure envelope in range seconds. The mill scale stays perfectly
    still under this normal. The optical layer does not create drops."""
    p = g.geo['Position']
    # Noise Scale also scales W. Decouple the wavelength in metres from
    # the rate at which the glint changes. A 180 fps mount resolves several
    # samples of each ripple, even at the high-pressure end of S5.
    frequency = 2.04
    # Gravity resolves into one direction along each upright plate.
    # Induce only short wavelets on pre-existing damp steel, no discharge.
    if pinned is None:
        metres = g.xyz(p,(scale/frequency,)*3)
    else:
        advance = g.add('CombineXYZ','Down the plate')
        metres = g.xyz(p,(4.1,4.1,9.55),advance.outputs[0])
    waves = g.noise(metres,frequency,2.25,'Capillary motion',moving=True)
    phase = waves.node.inputs['W']
    energy = g.add('Value','Pressure envelope').outputs[0]
    def ramp(t,a,b):
        x = max(0.,min(1.,(t-a)/(b-a)))
        return x*x*(3-2*x)
    def integral(t,a,b):
        u = max(0.,min(1.,(t-a)/(b-a)))
        return (b-a)*(u**3-.5*u**4)+max(0.,t-b)
    for f,t in base.samples(-1,base.N+2):
        phase.default_value = (1.+(t+8.90)*.29+2.9*integral(t,-6.45,-4.87)
                               +10.7*integral(t,-4.11,-1.82))
        energy.default_value = .115+.34*ramp(t,-6.45,-4.87)+.545*ramp(t,-4.11,-1.82)
        if pinned is not None:
            scroll = advance.inputs['Z']
            scroll.default_value = 9.55*((t+8.90)*.037+.19*integral(t,-6.45,-4.87)
                                         +.25*integral(t,-4.11,-1.82))
            scroll.keyframe_insert('default_value',frame=f)
        for sock in (phase,energy):
            sock.keyframe_insert('default_value',frame=f)
    if pinned is None:
        coat = g.bump(waves,.0035,energy,normal,'Agitated reflection')
    else:
        # Meniscus on the thin edge of a run. The amplitude rises under
        # compression. The metal normal does not inherit this motion.
        relief = g.plus(g.mul(wet,.42),g.mul(pinned,1.23))
        lip = g.bump(relief,.0032,.91,normal,'Meniscus')
        # The narrow runs flutter most. The relief of the painted plate
        # remains static. Let the meniscus catch occasional stray light.
        capillary = g.mul(pinned,g.val(waves,.34,.69,-.13,.24))
        flutter = g.plus(energy, g.mul(capillary,.49))
        coat = g.bump(waves,.011,flutter,lip,'Agitated reflection')
        wet = g.plus(wet,g.mul(g.mul(wet,g.val(waves,.35,.68,-.24,.23)),energy))
    g.set('Coat Normal',coat)
    g.set('Coat Weight',wet)
    g.set('Coat IOR',1.333)
    g.set('Coat Roughness',g.val(wet,.18,.90,.218,.053))

def shield(d,mat,atlas,tracks,replaced):
    g = Surface(mat)
    char,water,rust = g.split(g.pic(atlas,g.coords['UV']))
    # World bond prevents the wear from repeating between adjacent panels.
    pos = g.geo['Position']
    size = (2*(2*R+.14),2*(Z-B+.14),1.)
    uv = g.xyz(g.coords['UV'],size)
    stain = g.pic(texture(d,'salt'),g.xyz(uv,(.231,.198,1)))
    rnd = g.geo['Random Per Island']
    phase = g.planar(g.mul(rnd,5.38),g.mul(rnd,-3.7))
    scoring = g.pic(texture(d,'scoring'),g.xyz(uv,(.389,.412,1),phase))
    wick,deposit,rub = g.split(g.pic(tracks,g.coords['UV']))
    chips = g.pic(chipped(),g.xyz(uv,(.687,.729,1.),phase))
    exposed = g.val(g.plus(char,g.plus(deposit,rust)),.41,1.01,0.,.54)
    # Break up the broadest wiped patches with the actual steel grain.
    scuff = g.mul(g.val(stain,.012,.137,.49,1.),chips)
    bare = g.calc('MAXIMUM',rub,g.mul(exposed,scuff))
    heat = g.plus(g.mul(char,.9 if not replaced else .48),g.val(stain,.031,.31,-.055,.38))
    heat = g.plus(heat,g.val(rnd,.08,.94,-.082,.17))
    colour = g.mix(g.val(heat,.07,.96,0,1),'827F74' if replaced else '736F6B','1A1819',label='Baked coating')
    colour = g.mix(g.mul(rust,.706),colour,'734B32',label='Ferric stain')
    colour = g.mix(g.mul(deposit,.40),colour,'8D8575',label='Salt hem')
    # Most faces are only damp. Water gathers in the grooves and at the
    # curled edges. Pale rubbed steel breaks up the darkened joint.
    pools = g.val(g.plus(water,g.mul(stain,1.21)),.39,.85,0.,.9)
    water = g.val(g.plus(pools,g.mul(wick,.99)),.03,1.,.045,.99)
    colour = g.mix(water,colour,(.315,.333,.385,1.),'MULTIPLY','Dampening')
    colour = g.mix(g.val(bare,.0,.98,0.,.45),colour,'A09886',label='Scale losses')
    g.set('Base Color',g.mix(g.val(scoring,.183,.49,0,.193),colour,'A4A29A'))
    rough = g.plus(g.val(heat,.04,1,.325,.61),g.val(scoring,.08,.44,-.064,.148))
    g.set('Roughness',g.val(g.plus(rough,g.mul(water,-.18)),.09,.68,.115,.68))
    g.set('Metallic',g.val(g.plus(heat,g.mul(bare,-.56)),.17,.89,.72,.19))
    sag = g.noise(g.xyz(pos,(1.1,1.1,.41)),2.23,3.4,'Heat distortion')
    n = g.bump(sag,.025,.68,label='Plate bow')
    n = g.bump(bare,-.0012,.54,n,'Abrasion')
    n = g.bump(stain,.0037,.71,n,'Salt scale')
    n = g.bump(scoring,-.00067,.64,n,'Scoring')
    g.set('Normal',n)
    film(g,water,n,pinned=wick)
    g.layout()

def liner(d,seams,courses,patches,welds):
    atlas = liner_atlas(seams,courses,patches,welds)
    tracks = wicking(seams,courses,patches)
    for key in ('Flash plate','Replaced'):
        shield(d,d.mat[key],atlas,tracks,key=='Replaced')

# ----- Walking surface ----------------------------------------------------

def deck_mask(spots, rings):
    """R shallow hollows in the deck. G marks left by lifted inspection
    covers. B darker inner deposits over the old gasket contact area."""
    w = 1792
    a = np.linspace(-13.,13.,w,dtype=np.float32)
    x,y = a[None,:],a[:,None]
    rgb = np.ones((w,w,4),np.float32)
    rgb[:,:,:3] = 0
    r = np.random.default_rng(SEED+67)
    def f(nx,ny):
        return lerp_noise(r,w,w,nx,ny)
    slope = f(48,48)*.255+f(196,190)*.136+f(565,623)*.089
    for x0,y0,rx,ry in spots:
        hollow = 1.-((x-x0)/rx)**2-((y-y0)/ry)**2
        np.maximum(rgb[:,:,0],sat((hollow+slope)*4),out=rgb[:,:,0])
    for x0,y0,rad in rings:
        di = np.hypot(x-x0,y-y0)-rad
        rgb[:,:,1] += sat((.039-abs(di))/.020)*sat(.77+slope)
        rgb[:,:,2] += np.exp(-((di+.045)/.025)**2)*sat(.72+slope)
    return pack('Low points and cover ghosts',rgb)

def deck(d,spots,covers):
    m = d.mat['Damp deck']
    g = Surface(m)
    p = g.geo['Position']
    fall = deck_mask(spots,covers)
    pool,steel,iron = g.split(g.pic(fall,g.xyz(p,(1/26.,1/26.,0.),(.5,.5,0.)),clamp=True))
    wide = g.noise(p,.462,5,'Fall of plate')
    scratch = g.pic(texture(d,'scoring'),g.xyz(p,(.291,.291,.291)),True)
    salt = g.pic(texture(d,'salt'),g.xyz(p,(.154,.159,.154)),True)
    patch = g.val(g.plus(wide,g.mul(salt,.39)),.445,.535,.82,.035)
    wet = g.calc('MAXIMUM',pool,patch)
    tone = g.mix(g.val(wide,.27,.66,0,1),'47464A','68696C')
    tone = g.mix(steel,tone,'8B8371')
    tone = g.mix(iron,tone,'4B3223')
    tone = g.mix(wet,tone,(.48,.48,.52,1),'MULTIPLY')
    g.set('Base Color',tone)
    g.set('Metallic',g.val(steel,0,1,.43,.80))
    g.set('Roughness',g.plus(g.val(wet,.13,.79,.472,.238),g.val(scratch,.08,.6,-.02,.17)))
    normal = g.bump(salt,.0021,.58)
    normal = g.bump(scratch,-.0009,.6,normal)
    g.set('Normal',normal)
    film(g,wet,normal,14.)
    g.layout()

# ----- Closed wings -----------------------------------------------------

BAY_HEIGHT = 364
BAY_WIDTH = 2296
BAY_SEED = 39090

def siding_mask():
    """One locality map for all four walls in installation order.
    R iron/paint value. G rain, chalk and dirt. B old primer exposure.
    This is welded steel, so the rib toes, scuppers, sill and field touchups
    control the pattern. There is no small repeating wall tile."""
    h,w = BAY_HEIGHT,BAY_WIDTH
    result = np.ones((4*h,w,4),np.float32)
    z = np.linspace(B-.1,Z+.1,h,dtype=np.float32)[:,None]
    for side in range(4):
        length,nb = (base.DECK_SIZE[1],20) if side%2==0 else (base.DECK_SIZE[0],17)
        x = np.linspace(-.1,length+.1,w,dtype=np.float32)[None,:]
        ran = np.random.default_rng(BAY_SEED+side)
        def f(a,b):
            return lerp_noise(ran,w,h,a,b)
        # Between ribs, lower flashings hold more dirt. Pale salt below the
        # highest rail mixes with the old primer as water stains the plate.
        patina = .76*f(36,6)+.42*f(62,12)+.26*f(130,28)+.15*f(488,79)
        gravity = .55*f(226,5)+.38*f(578,9)+.23*f(1107,16)
        scab = f(1024,168)*.50+f(235,61)*.4+gravity*.47
        higrain = f(2160,334)
        # Fading of the grey field coat. Slightly different batches on
        # successive courses. Flange shelter and older primer can still
        # be read in the raking light on the south side (L09).
        light = .455+.122*patina+.061*gravity+.037*higrain
        rain = .14+.061*patina+.044*gravity
        iron = -.057+.082*scab
        for hz in (B+2.58,B+5.13):
            dist = abs(z-hz)
            light -= .07*sat(1.-dist*5+.32*scab)+.11*sat(1.-dist*27.)
            rain += .088*sat(1.-abs(z-hz+.24)*2.4+.31*gravity)
        sill = np.exp(-np.abs(B+.12-z)*3.)
        lip = np.exp(-np.abs(Z-.18-z)*1.86)
        rain += (.4+.146*gravity)*sill+(.29+.15*gravity)*lip
        light -= .156*lip+.108*sill
        iron += sill*(.186+.133*scab)
        # Dark fringe from the cover strip fans out below its breaks.
        grid = np.linspace(.14,length-.14,nb+1)
        for j,(a,b) in enumerate(zip(grid[:-1],grid[1:])):
            ix = slice(int((a+.1)*w/(length+.2)),int((b+.1)*w/(length+.2)))
            xx = x[:,ix]
            chip = scab[:,ix]
            g = gravity[:,ix]
            noise = higrain[:,ix]
            edge = np.minimum(abs(xx-a),abs(b-xx))
            margin = np.exp(-edge*ran.uniform(3.,6.))
            narrow = np.exp(-edge*14.)
            rain[:,ix] += (.10+.09*g)*margin+.18*narrow
            light[:,ix] -= (.13+.054*g)*margin+.136*narrow
            light[:,ix] += ran.uniform(-.074,.076)
            upper = sat(.81-(Z-z)*ran.uniform(.43,2.16)+.16*g+.07*chip)
            light[:,ix] -= upper*ran.uniform(.19,.36)
            rain[:,ix] += upper*.17
            for z0,z1 in ((B+.05,B+2.58),(B+2.58,B+5.13),(B+5.13,Z)):
                plate = ((z>=z0)&(z<z1)).astype(np.float32)
                light[:,ix] += ran.uniform(-.06,.059)*plate
            for _ in range(ran.choice([0,0,0,1,1,1,2])):
                # Cross the seam with a roller in short, irregular passes.
                # The finish shifts towards cool grey or old red-brown primer.
                if j==0 or j==nb-1: continue
                cx = ran.uniform(a+.32,b-.37)
                cz = ran.uniform(B+.71,Z-.67)
                ht = ran.uniform(.17,.76)
                span = ran.uniform(.34,1.43)
                tilt = ran.uniform(-.12,.12)
                tint = ran.choice([-.172,.18,.268,-.13,.225])
                mask = np.zeros_like(g)
                for u in range(ran.integers(2,6)):
                    reach = ran.uniform(.54,1.04)*span
                    shift = ran.uniform(-.35,.35)*span
                    dx = abs(xx-cx-shift)
                    dz = abs(z-cz+tilt*(xx-cx)+ht*ran.uniform(-1.,1.))
                    shape = np.maximum(dx-reach,dz-ran.uniform(.127,.263))
                    np.maximum(mask,sat(1.-shape*11.+.53*chip+.29*g),out=mask)
                mask *= sat(.77+.16*chip+.088*noise)
                light[:,ix] += tint*mask
                rain[:,ix] *= 1.-.43*mask
                iron[:,ix] += (.235*mask if tint<-.15 else -.022*mask)
            for h0,chance in ((Z-.148,.80),(B+5.13,.24),(B+2.58,.38)):
                if ran.random()>chance: continue
                pos = ran.uniform(a+.13,b-.18)
                span = ran.uniform(.067,.49)
                reach_m = ran.uniform(.48,3.93)
                wash = np.exp(-abs(xx-pos)/span)*sat((h0-z)*5)*sat(1-(h0-z)/reach_m+.24*g)
                rain[:,ix] += .28*wash
                # Faint channels underneath individual nicks. The core is
                # brown, edges dry down paler. Group them underneath one break.
                for k in range(ran.integers(2,8)):
                    cx = pos+ran.uniform(-span,span)
                    width = ran.uniform(.021,.104)
                    t = (h0-z)/ran.uniform(.44*reach_m,1.62*reach_m)
                    line = abs(xx-cx+chip*.012+t*ran.uniform(-.045,.045))
                    streak = np.exp(-line/width)
                    envelope = sat((1-t)*1.6+.19*g+.09*chip)*sat(19*t)
                    wet = envelope*streak
                    rain[:,ix] += wet*ran.uniform(.16,.59)
                    light[:,ix] -= wet*ran.uniform(.08,.29)
                    light[:,ix] += .065*envelope*sat(1.-abs(line-1.84*width)*15)
                    if k in (1,3):
                        iron[:,ix] += wet*ran.uniform(.26,.81)
        block = result[side*h:(side+1)*h]
        block[:,:,0] = sat(light)
        block[:,:,1] = sat(rain)
        block[:,:,2] = sat(iron)
    return pack('Bay weathering',result)

def wall_uv(ob,m,under):
    """Only vertical exterior faces get the bay map, including the little
    returns of the side wings at the ends. Keep the whole shell closed."""
    if ob.data.users>1:
        ob.data = ob.data.copy()
    data = ob.data
    uv = data.uv_layers.new(name='DECK_Walls')
    data.materials.append(m)
    data.materials.append(under)
    w,l,_ = base.DECK_SIZE
    for face in data.polygons:
        nx,ny,nz = face.normal
        if nz<-.9:
            face.material_index = len(data.materials)-1
            continue
        if abs(nz)>.15: continue
        side = 0 if nx>.9 else 1 if ny>.9 else 2 if nx<-.9 else 3
        face.material_index = len(data.materials)-2
        for ix in face.loop_indices:
            x,y,z = data.vertices[data.loops[ix].vertex_index].co+ob.location
            u,L = (y-base.DECK_Y+l/2,l) if abs(nx)>.9 else (x+w/2,w)
            uv.data[ix].uv = ((u+.1)/(L+.2),(side+(z-B+.1)/(Z-B+.2))/4)

def walls(d):
    m = d.metal('Field paint','53575B',.205,.58)
    under = d.metal('Soffit','494948',.36,.5)
    g = Surface(m)
    tone,dirt,iron = g.split(g.pic(siding_mask(),g.coords['UV'],clamp=True))
    v = g.geo['Position']
    salt = g.pic(texture(d,'salt'),g.xyz(v,(.106,.106,.128)),True)
    flat = g.mix(tone,'272C31','686B6D',label='Repainted panels')
    rain = g.plus(dirt,g.mul(salt,.82))
    flat = g.mix(rain,flat,(.284,.266,.254,1),'MULTIPLY','Stain below lip')
    g.set('Base Color',g.mix(iron,flat,'614737'))
    g.set('Roughness',g.val(rain,.0,.71,.62,.389))
    g.set('Metallic',g.val(iron,0.,.7,.20,.41))
    swell = g.noise(g.xyz(v,(1.,1.,.72)),.74,2.45,'Oil canning')
    n = g.bump(swell,.051,.79)
    g.set('Normal',g.bump(salt,.007,.45,n,'Rough paint'))
    g.layout()
    undercoat(d)
    for o in d.c.objects:
        if o.name.startswith(('DECK_Side wing','DECK_Cross wing')):
            wall_uv(o,m,under)

def flange_skin(d,streaks):
    """One thin atlas for the four bits of bottom flange facing the well.
    Coordinates in metres, measured along the corresponding shared bar.
    A weld has bled beside five splice plates. The scabbed edges follow the
    paint failure and feather out where the film has dried.
    """
    w,h = 4608,92
    out = np.zeros((4*h,w,4),np.float32)
    out[:,:,3] = 1.
    y = np.linspace(-7,7,w,dtype=np.float32)[None,:]
    x = np.linspace(-.115,.115,h,dtype=np.float32)[:,None]
    rng = np.random.default_rng(SEED+791)
    for n,at,sign in streaks:
        width = rng.uniform(.021,.059)
        t = (y-at)*sign-.27
        a = sat(1.-t/.856)*sat(1.+t*14)
        block = out[n*h:(n+1)*h]
        salt = lerp_noise(rng,w,h,1112,35)*.16+lerp_noise(rng,w,h,236,12)*.23
        scale = rng.uniform(-.26,.26,(h,w)).astype(np.float32)+salt
        for j in range(6):
            c = rng.uniform(-.072,.073)
            reach = rng.uniform(.12,1.04)
            spread = rng.uniform(.011,.048)
            offset = abs(x-c+lerp_noise(rng,w,1,176,1)*.0038)
            stain = sat(1.14-t/reach-offset/spread+salt*.47)*a
            block[:,:,0] += stain*.775
            block[:,:,1] += sat(stain*.76+scale-.23)*sat(stain*5.75)*.73
            block[:,:,2] += sat(.74-abs(stain-.31)*4.+scale)*sat(stain*3.)*.66
        block[:,:,1] += sat(a*(1.-abs(x-.056)/width)+scale*.78-.26)*sat(a*5.)
    atlas = pack('Flange wet joints',sat(out))
    m = d.metal('Toe paint','3D4247',.44,.51)
    g = Surface(m)
    wet,rust,chalk = g.split(g.pic(atlas,g.coords['UV'],clamp=True))
    p = g.geo['Position']
    scratch = g.pic(texture(d,'scoring'),g.xyz(p,(.455,.455,.41)),True)
    salt = g.pic(texture(d,'salt'),g.xyz(p,(.39,.39,.315)),True)
    worn = g.val(g.plus(g.mul(salt,1.1),scratch),.063,.354,0,.97)
    ink = g.mix(worn,'30363B','55524D')
    ink = g.mix(wet,ink,(.362,.344,.35,1),'MULTIPLY')
    ink = g.mix(g.mul(rust,.76),ink,'69422A')
    g.set('Base Color',g.mix(g.mul(chalk,.43),ink,'988A77'))
    g.set('Roughness',g.plus(g.val(wet,.05,.84,.485,.186),g.mul(worn,.117)))
    normal = g.bump(g.plus(salt,g.mul(chalk,.19)),.003,.66)
    g.set('Normal',g.bump(scratch,-.00075,.54,normal))
    g.layout()
    mesh = d.c.objects['DECK_Shell.Steel web'].data
    mesh.materials.append(m)
    idx = len(mesh.materials)-1
    uv = mesh.uv_layers.new(name='DECK_Flange')
    for poly in mesh.polygons:
        p = poly.center
        if p.z>B-.106 or p.z<B-.143 or abs(poly.normal.z)<.8: continue
        if abs(abs(p.x)-(R+.22))<.021:
            n = 0 if p.x>0 else 2
        elif abs(abs(p.y)-(R+.44))<.021:
            n = 1 if p.y>0 else 3
        else: continue
        poly.material_index = idx
        for k in poly.loop_indices:
            q = mesh.vertices[mesh.loops[k].vertex_index].co
            along = (q.y,-q.x,-q.y,q.x)[n]
            lateral = abs(q[n%2])-R-(.44 if n%2 else .22)
            uv.data[k].uv = (along/14+.5,(n+.5+lateral/.23)/4)


def undercoat(d):
    """Off-white zinc stains on sprayed steel under the two longitudinal
    wings. The trailing edges of the adjoining flange webs retain moisture."""
    g = Surface(d.mat['Soffit'])
    p = g.geo['Position']
    x,y,_ = g.split(p)
    dx = g.calc('ABSOLUTE',x,0.)
    dy = g.calc('ABSOLUTE',y,0.)
    toeward = g.calc('GREATER_THAN',dx,R+.111)
    a = g.calc('PINGPONG',g.plus(dx,-R-.22),1.092/2)
    b = g.calc('PINGPONG',g.plus(dy,-R-.44),1.33/2)
    # Distance to the toe of the T-section, with a slight offset of the
    # drip on the vertical rivulet side. A small umber bias in this strip.
    dist = g.plus(g.mul(toeward,a),g.mul(g.calc('SUBTRACT',1,toeward),b))
    salt = g.pic(texture(d,'salt'),g.xyz(p,(.178,.143,.146)),True)
    score = g.pic(texture(d,'scoring'),g.xyz(p,(.348,.337,.312)),True)
    fleck = g.noise(p,.717,5)
    scald = g.pic(chipped(),g.xyz(p,(.408,.386,.42)),True)
    along = g.plus(g.mul(toeward,y),g.mul(g.calc('SUBTRACT',1,toeward),x))
    # Weld heat left in the short bays either side of the well.
    joint = g.calc('MINIMUM',g.calc('ABSOLUTE',g.plus(along,-.07),0),
                   g.calc('MINIMUM',g.calc('ABSOLUTE',g.plus(along,-4.66),0),
                          g.calc('ABSOLUTE',g.plus(along,4.28),0)))
    joint = g.val(g.plus(joint,g.mul(salt,-.49)),.028,.196,1.,0.)
    toe = g.val(g.plus(dist,g.mul(salt,-.23)),.036,.256,.92,.0)
    heat = g.val(g.calc('MAXIMUM',dx,dy),R+.05,R+3.4,1,0)
    wet = g.val(g.plus(g.plus(fleck,g.mul(salt,.29)),g.mul(heat,.13)),.525,.731,0,.815)
    scale = g.val(g.plus(toe,g.plus(joint,g.mul(heat,.43))),.15,1.42,.02,.97)
    bare = g.mul(scald,scale)
    exposure = g.plus(g.plus(fleck,g.mul(salt,1.26)),g.mul(score,-.22))
    tone = g.mix(g.val(exposure,.29,.765,.04,.93),'303336','66625E')
    tone = g.mix(g.mul(joint,.44),tone,'473420')
    tone = g.mix(toe,tone,(.55,.438,.361,1.),'MULTIPLY')
    tone = g.mix(g.mul(bare,.64),tone,'7E7464')
    g.set('Base Color',g.mix(wet,tone,(.43,.476,.495,1.),'MULTIPLY'))
    g.set('Metallic',g.val(g.plus(bare,scale),.12,1.5,.293,.751))
    g.set('Roughness',g.plus(g.val(wet,.0,.84,.593,.287),g.val(score,.12,.49,-.046,.19)))
    g.set('Coat Weight',wet)
    g.set('Coat IOR',1.333)
    g.set('Coat Roughness',.155)
    n = g.bump(g.plus(salt,g.mul(bare,-.45)),.0044,.72)
    n = g.bump(score,-.0014,.71,n)
    g.set('Normal',n)
    g.set('Coat Normal',n)
    g.layout()

def feet(d):
    """Oil, compression lines and the darker splash height of the big
    bearings. Keep this to the deck stationary originals."""
    g = Surface(d.mat['Footing'])
    p = g.geo['Position']
    z = g.split(p)[2]
    salt = g.pic(texture(d,'salt'),g.xyz(p,(.385,.385,.563)),True)
    grain = g.noise(p,33,3)
    fleck = g.noise(p,2.4,5)
    rim = g.val(g.plus(z,g.mul(salt,-.18)),base.APRON_Z+.022,base.APRON_Z+.262,.87,0)
    colour = g.mix(g.val(g.plus(fleck,g.mul(salt,.313)),.256,.754,0,1),'71685B','A59D8B')
    g.set('Base Color',g.mix(rim,colour,(.32,.317,.312,1),'MULTIPLY'))
    g.set('Normal',g.bump(grain,.005,.52))
    g.set('Roughness',g.val(fleck,.24,.73,.575,.8))
    g.layout()

    m = d.metal('Galvanised ram','98998F',.71,.31)
    o = d.c.objects['DECK_Pedestal.Zinc']
    o.data.materials.append(m)
    for face in o.data.polygons:
        if face.use_smooth:
            face.material_index = len(o.data.materials)-1
    g = Surface(m)
    p = g.geo['Position']
    z = g.split(p)[2]
    score = g.pic(texture(d,'scoring'),g.xyz(p,(.997,.997,.817)),True)
    salt = g.pic(texture(d,'salt'),g.xyz(p,(.319,.319,.55)),True)
    smear = g.noise(g.xyz(p,(12.,12.,.28)),3.1,3.45)
    turn = g.noise(g.xyz(p,(.03,.03,71.)),1.3,2)
    trace = g.plus(g.plus(g.mul(turn,.48),g.mul(smear,.72)),g.mul(salt,.56))
    oil = g.val(z,B-1.95,B-1.85,1,0)
    colour = g.mix(g.val(trace,.31,1.,.1,.91),'636059','A59E8C')
    g.set('Base Color',g.mix(oil,colour,'463A2B'))
    g.set('Roughness',g.plus(g.val(trace,.33,.99,.23,.496),g.val(score,.15,.44,-.045,.13)))
    g.set('Normal',g.bump(score,-.00044,.5))
    g.layout()

def small_steel(d):
    """Break the edge glints on the removable steel. Geometric pressure
    plates, seams and stamped fasteners share only this ageing recipe."""
    for key,bright,low,rough in [
            ('Heat affected','605A52','2C2825',.52),('Doubler','635F55','2A231F',.47),
            ('Cold steel','777671','393A38',.43),('Sill','505455','282C31',.49),
            ('Old weld','737064','423F37',.50),('Burnished','B2A994','636056',.386),
            ('Scorched washer','544B42','272425',.495),('Mill scale','545451','312F2F',.46)]:
        g = Surface(d.mat[key])
        p = g.coords['Object']
        scar = g.pic(texture(d,'scoring'),g.xyz(p,(.69,.69,.69)),True)
        wipe = g.pic(texture(d,'salt'),g.xyz(p,(.83,.83,.73)),True)
        coarse = g.noise(p,7.13,3)
        stain = g.plus(g.plus(coarse,g.mul(wipe,.91)),g.mul(g.geo['Random Per Island'],.144))
        colour = g.mix(g.val(stain,.29,.946,0.,1.),bright,low)
        if key=='Heat affected':
            # Blackened islands of slag, thin scattered bright high points.
            scale = g.noise(g.xyz(p,(9.,23.,72.)),1.1,2.6,'Cooling pools')
            slag = g.val(scale,.37,.62,0.,.865)
            colour = g.mix(slag,colour,'211C18')
            stain = g.plus(stain,g.mul(slag,-.37))
            g.set('Metallic',.68)
        g.set('Base Color',g.mix(g.val(scar,.22,.54,.0,.214),colour,'99917F'))
        g.set('Roughness',g.val(stain,.276,1,rough-.166,rough+.142))
        g.set('Normal',g.bump(scar,-.00106,.71,g.bump(wipe,.004,.68)))
        g.layout()

def cast_iron(d,material):
    """Darkened cheeks round the locking pin with old grease below it.
    The source section is in casting metres, with its bearing 4.59 m up."""
    g = Surface(material)
    p = g.coords['Object']
    x,_,z = g.split(p)
    # Old grease against the shouldered pin and from the landing up.
    dx,dz = g.plus(x,-.51),g.plus(z,-4.59)
    r2 = g.plus(g.mul(dx,dx),g.mul(dz,dz))
    dirt = g.pic(texture(d,'salt'),g.xyz(g.geo['Position'],(.52,.57,.48)),True)
    lower = g.val(g.plus(z,g.mul(dirt,-.4)),.12,.44,.93,.0)
    top = g.val(g.plus(r2,g.mul(dirt,-.16)),.084,.158,1.,0.)
    dark = g.calc('MAXIMUM',lower,top)
    wrinkle = g.noise(g.geo['Position'],4.3,5)
    coat = g.mix(g.val(g.plus(wrinkle,g.mul(dirt,.54)),.278,.817,0.,1.),'3C3F43','6D7171')
    g.set('Base Color',g.mix(dark,coat,'302C25'))
    g.set('Roughness',g.val(g.plus(wrinkle,g.mul(dark,-.5)),.04,.67,.27,.59))
    g.set('Normal',g.bump(dirt,.005,.41,g.bump(wrinkle,.003,.45)))
    g.layout()
