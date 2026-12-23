"""Scene I • microrelief and surface response, before the lighting pass.

Only inserts in existing shaders. Site-space work follows the moving ground.
Keep all the builders' colour layers, relief, wear and live readouts.
"""
from collections import defaultdict
import re
import math
import bpy


class _Layer:
    """Small graph helpers. No edits of the original surfaces upstream."""
    def __init__(self, mat, bsdf, kind):
        self.mat, self.tree, self.p = mat, mat.node_tree, bsdf
        self.frame = self.tree.nodes.new('NodeFrame')
        self.frame.name = 'I • Surface'
        self.frame.label = kind
        self.frame.location = (-2000, min(n.location.y for n in self.tree.nodes)-620)
        self.i = 0

    def new(self, kind, label=''):
        n = self.tree.nodes.new('ShaderNode'+kind)
        n.parent = self.frame
        n.location = (230*(self.i%9), -380*(self.i//9))
        self.i += 1
        if label:
            n.label = label
        return n

    def put(self, socket, x):
        if isinstance(socket, str):
            socket = self.p.inputs[socket]
        if isinstance(x, bpy.types.NodeSocket):
            self.tree.links.new(x,socket)
        else:
            if socket.type=='VECTOR' and isinstance(x,tuple):
                x=x[:3]
            socket.default_value=x

    def get(self, name):
        pin = self.p.inputs[name]
        if pin.is_linked:
            return pin.links[0].from_socket
        if pin.type in ('RGBA','VECTOR'):
            return tuple(pin.default_value)
        return pin.default_value

    def op(self, code, *args, clamp=False):
        n=self.new('Math')
        n.operation=code
        n.use_clamp=clamp
        for socket,arg in zip(n.inputs,args):
            self.put(socket,arg)
        return n.outputs[0]

    def vec(self, code, *args):
        n=self.new('VectorMath')
        n.operation=code
        for i,arg in enumerate(args):
            self.put(n.inputs['Scale' if i==1 and code=='SCALE' else i],arg)
        return n.outputs['Value' if code in ('DOT_PRODUCT','LENGTH','DISTANCE') else 'Vector']

    def ramp(self, v, lo, hi, a, b):
        n=self.new('MapRange')
        n.interpolation_type='SMOOTHSTEP'
        n.clamp=True
        for socket,x in zip(n.inputs,(v,lo,hi,a,b)):
            self.put(socket,x)
        return n.outputs['Result']

    def mix(self, fac, a, b, mode='MIX'):
        n=self.new('MixRGB')
        n.blend_type=mode
        for socket,x in zip(n.inputs,(fac,a,b)):
            self.put(socket,x)
        return n.outputs[0]

    def tex(self, img, coords, box=False):
        n=self.new('TexImage',img.name)
        n.image=img
        if box:
            n.projection='BOX'
            n.projection_blend=.22
        self.put(n.inputs[0],coords)
        return n.outputs[0]

    def xyz(self, s):
        n=self.new('SeparateXYZ')
        self.put(n.inputs[0],s)
        return tuple(n.outputs)

    def transform(self, v, kind, origin, target):
        n=self.new('VectorTransform')
        n.vector_type=kind
        n.convert_from=origin
        n.convert_to=target
        self.put(n.inputs[0],v)
        return n.outputs[0]


def _gardening():
    """Slopes of degraded, overlapping impressions in impact-gardened soil.
    RG are derivatives, B is the local density of fresh material. Unitless
    field. No lighting painted in, no silhouette or height displacement.
    """
    import numpy as np
    size=2048
    rng=np.random.default_rng(112054)
    def field(k):
        grid=rng.standard_normal((k,k),dtype='f')
        t=np.arange(size,dtype='f')*(k/size)
        j=t.astype('i')
        l=(j+1)%k
        t-=j
        t=t*t*(3.-2.*t)
        tmp=grid[:,j]*(1.-t)+grid[:,l]*t
        return tmp[j,:]*(1.-t[:,None])+tmp[l,:]*t[:,None]

    # Coarse and shallow. The coarser patches retain a steeper profile.
    age=np.clip(.56+.26*field(13)+.17*field(34),.05,1.)
    height=(.36*field(24)+.15*field(66)+.072*field(157)+.04*field(403)+
            .026*field(830)+.021*field(1681))*(.40+age)
    tone=.036*field(18)+.024*field(71)+.021*field(331)+.037*field(1165)
    for i,j,r,u,v,q,s,b in rng.random((9400,8)):
        # Slumped bowls, buried shoulders, and little heaps of spall.
        radius=1.52+10.35*r**6
        half=int(2.1*radius+1.)
        cx,cy=int(i*size),int(j*size)
        if min(cx,cy,size-1-cx,size-1-cy)<=half:
            continue
        section=np.s_[cy-half:cy+half+1,cx-half:cx+half+1]
        x=np.arange(-half,half+1,dtype='f')/radius
        co,si=math.cos(q*6.28),math.sin(q*6.28)
        along=x[None,:]*co+x[:,None]*si
        cross=(x[None,:]*si-x[:,None]*co)*(.93+.45*b)
        rad=np.hypot(along,cross)*(1.+.10*np.sin(4.*cross+1.4*along)*np.sin(3.6*along+v*6.))
        steep=(.23+age[cy,cx])*(.026+.143*u**3)
        bowl=np.maximum(0.,1.-rad*rad)**1.35
        if s<.24:
            height[section]+=steep*radius*bowl
            tone[section]+=(v-.37)*.48*bowl
        else:
            thrown=np.exp(-((rad-1.02)/(.38-.16*v))**2)*np.maximum(0.,1.+.72*along)
            height[section]+=radius*steep*(.14*thrown-bowl)
            tone[section]+=steep*(.8*thrown-.42*bowl)
    # Fade the rims into the border of the sample. No seam across repeats.
    d=np.arange(size,dtype='f')
    edge=np.minimum(d,d[::-1])
    t=np.minimum(1.,edge/44.)
    t=t[:,None]*t[None,:]
    dy,dx=np.gradient(height)
    pixels=np.empty((size,size,4),dtype='f')
    pixels[:,:,0]=128./255.-dx*t
    pixels[:,:,1]=128./255.-dy*t
    pixels[:,:,2]=128./255.+tone*t
    pixels[:,:,3]=1.
    img=bpy.data.images.new('I • Shallow spalls and old impacts',width=size,height=size,alpha=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(np.clip(pixels,0.,1.,out=pixels).ravel())
    img.update()
    img.pack()
    return img


def _soil(g):
    # Incoming and the scalar projection onto the Sun are already in the
    # lander's site frame in the shared regolith shader.
    dot=next((n for n in g.tree.nodes if n.type=='VECT_MATH'
              and n.operation=='DOT_PRODUCT' and not n.inputs[1].is_linked
              and n.inputs[1].default_value[0]>.97),None)
    normal=g.get('Normal')
    if not isinstance(normal,bpy.types.NodeSocket) or dot is None:
        return False
    m,v=g.op,g.vec
    phase=m('MAXIMUM',dot.outputs['Value'],0.)
    pos=g.new('TexCoord').outputs['Object']
    # A narrower return within the broad down-Sun lobe. Chalk just outside
    # the spacecraft shadow, cooler charcoal looking across it.
    surge=m('POWER',phase,95.)
    wide=m('POWER',phase,10.)
    level=m('MULTIPLY_ADD',surge,.71,m('MULTIPLY_ADD',wide,-.16,.935))
    scatter=g.mix(surge,(.959,1.,1.086,1.),(1.044,1.,.935,1.))
    # As exhaust washes over the clearing, yield to the shared landing
    # material, completely by 11.5 m optical height (before the I/J splice).
    eye=g.transform((0.,0.,0.),'POINT','CAMERA','OBJECT')
    height=g.xyz(eye)[2]
    clear=g.ramp(height,11.5,22.,0.,1.)
    dist=v('LENGTH',pos)
    near=g.ramp(dist,75.,320.,1.,0.)
    img=_gardening()
    # The two bands sample at 47 and 211 mm. Separate origins, no screen
    # coordinates. West's own secondary scars remain the dominant layer.
    def sample(span,offset):
        uv=v('MULTIPLY_ADD',pos,(1./span,1./span,0.),offset)
        return g.tex(img,uv)
    close=sample(96.1,(.74,.445,0.))
    far=sample(432.7,(-.72,.75,0.))
    value=v('SUBTRACT',g.mix(near,far,close),(128./255.,)*3)
    relief=m('MULTIPLY_ADD',near,.58,.45)
    slope=v('MULTIPLY',value,(1.,1.,0.))
    slope=g.transform(slope,'VECTOR','OBJECT','WORLD')
    delta=v('SCALE',slope,m('MULTIPLY',clear,relief))
    n=v('NORMALIZE',v('ADD',normal,delta))
    age=g.xyz(value)[2]
    level=m('MULTIPLY',level,m('MULTIPLY_ADD',age,1.21,1.))
    gain=v('SCALE',scatter,level)
    color=g.mix(clear,g.get('Base Color'),gain,'MULTIPLY')
    g.put('Normal',n)
    g.put('Base Color',color)
    return True


def _wipe_image():
    # This is a monochrome coverage mask. Reuse the packed non-colour
    # datablock from the panel finish where it exists.
    path=__import__('os').environ['C2V_ASSETS']+'/pbr/acg_surfaceimperfections003/opacity.jpg'
    for img in bpy.data.images:
        if bpy.path.abspath(img.filepath)==path and img.colorspace_settings.name=='Non-Color':
            return img
    img=bpy.data.images.load(path,check_existing=False)
    img.name='I • Wipe traces'
    img.colorspace_settings.name='Non-Color'
    img.pack()
    return img


def _face(g):
    # The local datum on panel 4 is in metres. Use the same coordinate
    # through every piece of glass and every colour of paint on the face.
    return next((n.outputs['Object'] for n in g.tree.nodes if n.type=='TEX_COORD'
                 and n.object and n.object.type=='EMPTY'),None)


def _wipe(g,span=.228):
    face=_face(g)
    if face is not None:
        # A slight diagonal across the guidance assembly. Sample once across
        # the 206mm casting. 1.8-3cm wide dense strokes in the source.
        mapping=g.new('Mapping','Cloth travel')
        mapping.inputs['Scale'].default_value=(1/span,)*3
        mapping.inputs['Rotation'].default_value=(1.5708,0.,-.43)
        mapping.inputs['Location'].default_value=(.522,.546,0.)
        g.put(mapping.inputs[0],face)
        pic=g.tex(_wipe_image(),mapping.outputs[0])
    else:
        pos=g.new('TexCoord').outputs['Object']
        uv=g.vec('ADD',g.vec('SCALE',pos,1/span),g.new('ObjectInfo').outputs['Random'])
        pic=g.tex(_wipe_image(),uv,True)
    return g.op('SUBTRACT',pic,.146)


def _filter(g):
    # Preserve the combined protective lobe on the electrode bed and
    # the legends. Only the substrate changes, never the EL signal.
    m=g.op
    face=_face(g)
    if face is None:
        return False
    x,_,z=g.xyz(face)
    dx=m('SUBTRACT',.0364,m('ABSOLUTE',m('SUBTRACT',x,.0403)))
    dz=m('SUBTRACT',.0545,m('ABSOLUTE',m('SUBTRACT',z,.0351)))
    rim=g.ramp(m('MINIMUM',dx,dz),.0002,.0033,1.,0.)
    rub=_wipe(g,.173)
    cr=m('MULTIPLY_ADD',rub,.152,g.get('Coat Roughness'),clamp=True)
    gr=m('MULTIPLY_ADD',rub,.125,g.get('Roughness'),clamp=True)
    g.put('Coat Roughness',cr)
    g.put('Roughness',gr)
    # Light reaching the backing travels further under the ground edge.
    # Keep the gasket green and the open field olive.
    tint=g.mix(rim,(.75,.815,.82,1.),(.56,.689,.68,1.))
    pigment=g.mix(1.,g.get('Base Color'),tint,'MULTIPLY')
    g.put('Base Color',g.vec('SCALE',pigment,m('MULTIPLY_ADD',rub,.44,1.)))
    return True


def _tile(g):
    # The unlit back of the frosted plastic is visible in the centre.
    # Deepen the edge of each light pipe against the ivory matrix.
    m=g.op
    x,_,z=g.xyz(g.new('TexCoord').outputs['Generated'])
    x=m('ABSOLUTE',m('SUBTRACT',x,.5))
    z=m('ABSOLUTE',m('SUBTRACT',z,.5))
    edge=m('MAXIMUM',g.ramp(x,.385,.495,0.,1.),g.ramp(z,.30,.49,0.,1.))
    ro=g.get('Roughness')
    g.put('Roughness',m('MULTIPLY_ADD',edge,.069,ro,clamp=True))
    # Slightly different white and yellow diffusers, as on the unit.
    amber='yellow' in g.mat.name.lower()
    dye=(.93,.911,.877,1.) if amber else (.94,.967,1.01,1.)
    tint=g.mix(edge,dye,(.807,.805,.755,1.))
    g.put('Base Color',g.mix(1.,g.get('Base Color'),tint,'MULTIPLY'))
    return True


def _enamel(g):
    # Satin stove enamel, distinct from the turned fasteners. Pick up the
    # witness marks of wiping the paint, cutting the gloss where it dulled.
    panel=g.mat.name.startswith('DSKY_')
    rub=_wipe(g,.284 if panel else .255)
    if not panel:
        # Panels already have a stipple or a polish mask. Let those lead.
        rub=g.op('MULTIPLY',rub,.22)
    m=g.op
    hue=(.90,.955,1.015,1.) if panel else (.93,.974,1.012,1.)
    color=g.mix(1.,g.get('Base Color'),hue,'MULTIPLY')
    bend=g.new('NewGeometry').outputs['Pointiness']
    lip=g.ramp(bend,.34,.67,-.22,.135)
    shade=m('MULTIPLY_ADD',rub,-.355,m('ADD',lip,1.035))
    rough=m('SUBTRACT',m('MULTIPLY_ADD',rub,.415,g.get('Roughness')),lip,clamp=True)
    g.put('Roughness',rough)
    g.put('Base Color',g.vec('SCALE',color,shade))
    return True


def _alloy(g):
    # The grain of the shop finish varies by part. The slot, seal, thread
    # and cut lip retain their own independent, higher contrast finishes.
    m=g.op
    seed=g.new('ObjectInfo').outputs['Random']
    satin=m('MULTIPLY_ADD',seed,.084,-.038)
    g.put('Roughness',m('ADD',g.get('Roughness'),satin,clamp=True))
    aniso=g.p.inputs.get('Anisotropic') or g.p.inputs.get('Anisotropic IOR Level')
    if aniso and not aniso.is_linked and aniso.default_value==0.:
        g.put(aniso,m('MULTIPLY_ADD',seed,.137,.14))
        g.put('Anisotropic Rotation',seed)
    g.put('Base Color',g.mix(seed,g.get('Base Color'),(.84,.93,1.014,1.),'MULTIPLY'))
    return True


def _latex(g):
    # Same black rubber for both operators. Carry the existing stress and
    # mould ribs into the outer gloss. Wear is already in rest coordinates.
    m=g.op
    normal=g.get('Normal')
    metal=g.get('Metallic')
    crease=g.new('NewGeometry').outputs['Pointiness']
    crest=g.ramp(crease,.416,.605,0.,1.)
    dry=m('MULTIPLY_ADD',crest,.583,1.105)
    g.put('Base Color',g.vec('SCALE',g.get('Base Color'),dry))
    g.put('Coat Weight',m('MULTIPLY_ADD',crest,.14,g.get('Coat Weight'),clamp=True))
    g.put('Coat Roughness',m('MULTIPLY_ADD',g.get('Roughness'),.52,.101,clamp=True))
    g.put('Specular IOR Level',.64)
    if isinstance(metal,float):
        g.put('Metallic',.016)
    if isinstance(normal,bpy.types.NodeSocket) and not g.p.inputs['Coat Normal'].is_linked:
        g.put('Coat Normal',normal)
    # A soft grazing return separates knuckles from the instrument recess.
    g.put('Sheen Weight',m('MULTIPLY_ADD',g.get('Sheen Weight'),.62,.192,clamp=True))
    g.put('Sheen Tint',(.49,.53,.555,1.))
    g.put('Sheen Roughness',.425)
    return True


def _cloth(g):
    # Pale beta cloth gathers around the coupling. Leave the crest bright,
    # reduce the blue in the fold, keep the old warp, weft and seam maps.
    shape=g.new('NewGeometry').outputs['Pointiness']
    fold=g.ramp(shape,.397,.555,0.,1.)
    density=g.mix(fold,(.64,.578,.498,1.),(1.06,1.058,1.071,1.))
    g.put('Base Color',g.mix(1.,g.get('Base Color'),density,'MULTIPLY'))
    g.put('Sheen Weight',g.op('MULTIPLY_ADD',fold,.18,.086))
    g.put('Sheen Roughness',.48)
    if not g.p.inputs['Metallic'].is_linked:
        g.put('Metallic',0.)
    return True


def _casein(g):
    # A low polish across the two cream handles, with a glossier raised
    # edge. Keep the builder's chip mask, mould lines, grease and burnish.
    m=g.op
    shape=g.new('NewGeometry').outputs['Pointiness']
    edge=g.ramp(shape,.402,.65,.0,1.)
    cap='toggle' in g.mat.name.lower()
    shade=m('MULTIPLY_ADD',edge,.36,1.28 if cap else .976)
    g.put('Base Color',g.vec('SCALE',g.get('Base Color'),shade))
    g.put('Roughness',m('MULTIPLY_ADD',edge,-.052,g.get('Roughness'),clamp=True))
    g.put('Coat Weight',m('MULTIPLY_ADD',edge,.131,g.get('Coat Weight'),clamp=True))
    g.put('Coat Roughness',.225)
    return True


def _classify(mat, p, obs):
    domain=mat.name.split('_')[0].upper()
    name=mat.name.lower()
    tag=name+' '+obs[0].name.lower()
    if domain in {'MARE','PASS','WEST'} and p and p.inputs['Normal'].is_linked:
        if ('fines' in tag or 'tranquility' in tag) and domain=='MARE':
            return 'Mare powder'
        if re.search('breccia|clast|basalt',tag):
            return 'existing rock finish'
    if '_emit_' in name or domain=='LIFE':
        return 'animated indication or sheet'
    if not p:
        return None
    if domain in {'PILOT','QUERY','RATE'}:
        if re.search('ribbed rubber|hand bladder|moulded finger|thumb bladder',tag) and p.inputs['Roughness'].is_linked:
            return 'Pressure glove rubber'
        if re.search('beta cloth|cotton tape|suit fabric',name) and p.inputs['Normal'].is_linked:
            return 'Beta cloth and binding'
        if re.search('handgrip|ivory burnish|toggle',name):
            return 'Cream controls'
    if domain=='DSKY':
        if re.search(r'filter$|electrodes|underprint|\.glass$',tag) and p.inputs['Coat Roughness'].is_linked:
            return 'Guidance optical filter'
        if 'tile' in tag and p.inputs['Base Color'].is_linked:
            return 'Diffuser mosaic'
    if domain in {'DSKY','PILOT','RATE','PANEL'}:
        if re.search(r'\.(plate|bezel|enamel|frame|switch casting|fairing|plate pearl)\b',name) and p.inputs['Normal'].is_linked:
            return 'Instrument enamel'
    if domain in {'DSKY','PILOT','RATE','PANEL','CABIN','LEFT','QUERY'}:
        metal=p.inputs['Metallic']
        if not metal.is_linked and metal.default_value>=.50 and re.search(
            'anodi[sz]|stainless|dural|machined|cadmium|alloy|steel|nickel|fastener|satin|slotted|stud end|rolled|chrome',name):
            return 'Turned hardware'
    return None


def apply():
    """Improve the materials of the set that is in the scene."""
    kinds={'Mare powder':_soil, 'Pressure glove rubber':_latex,
           'Beta cloth and binding':_cloth, 'Cream controls':_casein,
           'Guidance optical filter':_filter, 'Diffuser mosaic':_tile,
           'Instrument enamel':_enamel, 'Turned hardware':_alloy}
    used=defaultdict(list)
    for ob in bpy.context.scene.objects:
        if ob.type in {'MESH','CURVE','SURFACE','FONT'}:
            for slot in ob.material_slots:
                if slot.material:
                    used[slot.material].append(ob)
    jobs=defaultdict(list)
    unknown=[]
    for mat,obs in used.items():
        try:
            p=next((n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if mat.use_nodes else None
            kind=_classify(mat,p,obs)
            if kind in kinds:
                jobs[kind].append((mat,p,obs))
            elif kind is None:
                unknown.append(mat.name)
        except Exception:
            unknown.append(mat.name)
    for kind, fn in kinds.items():
        reached=set()
        for mat,p,obs in jobs[kind]:
            try:
                if mat.node_tree.nodes.get('I • Surface'):
                    continue
                if fn(_Layer(mat,p,kind)):
                    reached.update(obs)
            except Exception as exc:
                print('SURF skipped',kind,mat.name,repr(exc))
        print('SURF',kind,len(reached),'objects')
    print('SURF unrecognised, retained:',', '.join(sorted(unknown)) or 'none')
