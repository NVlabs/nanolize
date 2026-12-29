"""001 in totality. Finishes applied to the installed shaders, in aircraft metres."""
from collections import defaultdict
import re
import bpy


class Film:
    """Append to a Principled surface. Leave the existing chains available as inputs."""
    def __init__(self, mat, p):
        self.t = mat.node_tree
        self.p = p
        self.x = p.location.x if p else 0.
        self.y = min(v.location.y for v in self.t.nodes) - 530
        self.rows = defaultdict(int)
        self.end = {}
        self.co = None

    def node(self, kind, col, label=''):
        n = self.t.nodes.new('ShaderNode'+kind)
        n.location = self.x + (col-10)*235, self.y - self.rows[col]*260
        self.rows[col] += 2 if kind in ('TexCoord','TexImage','MapRange','TexNoise','Mapping','VectorTransform') else 1
        if label:
            n.name = n.label = 'SF · '+label
        return n

    def set(self, s, v):
        if isinstance(v,bpy.types.NodeSocket):
            self.t.links.new(v,s)
        else:
            s.default_value = v

    def get(self, key, node=None):
        s = (node or self.p).inputs[key]
        if s.is_linked:
            return s.links[0].from_socket
        if s.type in ('RGBA','VECTOR'):
            return tuple(s.default_value[:3])
        return s.default_value

    def put(self, key, v, node=None):
        self.end[(node or self.p).inputs[key]] = v

    def commit(self):
        for socket,value in self.end.items():
            self.set(socket,value)

    def bind(self,n,*vs,index=0):
        for i,v in enumerate(vs):
            if v is not None:
                self.set(n.inputs[i],v)
        return n.outputs[index]

    def obj(self):
        if self.co is None:
            self.co = self.node('TexCoord',-2,'Local metres').outputs['Object']
        return self.co

    def vec(self, op, a, b=None, col=1, label=''):
        n = self.node('VectorMath',col,label)
        n.operation = op
        if op == 'SCALE':
            return self.bind(n,a,None,None,b)
        return self.bind(n,a,b,index=int(op in ('LENGTH','DISTANCE','DOT_PRODUCT')))

    def math(self, op, a, b, col=5):
        n = self.node('Math',col)
        n.operation = op
        return self.bind(n,a,b)

    def mad(self, a, b, c, col=6, label=''):
        n = self.node('Math',col,label)
        n.operation = 'MULTIPLY_ADD'
        return self.bind(n,a,b,c)

    def smooth(self,s,lo,hi,a,b,col=5,label=''):
        n = self.node('MapRange',col,label)
        n.interpolation_type = 'SMOOTHERSTEP'
        return self.bind(n,s,lo,hi,a,b)

    def world(self,d,col=6):
        n = self.node('VectorTransform',col,'Aircraft to world')
        n.vector_type = 'VECTOR'
        n.convert_from, n.convert_to = 'OBJECT','WORLD'
        return self.bind(n,d)

    def sample(self, im, uv, col=2, label=''):
        n = self.node('TexImage',col,label)
        n.image = im
        n.extension = 'EXTEND'
        return self.bind(n,uv)


def _lid(g):
    # The well-polished centre retains its shine. The last centimetre out to
    # the collar is seldom wiped with the same pressure. Preserve the local
    # damage, wiped arcs, dirt in the seats and the moving glint on the land.
    uv = g.vec('MULTIPLY',g.obj(),(1.,1.,0.),-1)
    r = g.vec('LENGTH',uv,col=0)
    edge = g.smooth(r,.098,.139,0.,1.,1,'Under the lip of the cloth')
    shift = g.vec('ADD',uv,(.009,-.003,0.),0)
    across = g.vec('MULTIPLY',shift,(.87,1.18,0.),1)
    centre = g.smooth(g.vec('LENGTH',across,col=2),.013,.077,1.,0.,3,'Around the key')
    old = g.mad(centre,-.024,g.mad(edge,.044,-.017,2),4)
    # The builder stores the traces left on the lid in the blue channel
    # of a packed service map. Let them break the polished lobe as well.
    for n in list(g.t.nodes):
        if n.type!='TEX_IMAGE' or not n.image or not re.search('service|handling',n.image.name,re.I):
            continue
        split = next((l.to_node for l in n.outputs[0].links if l.to_node.type=='SEPXYZ'),None)
        if split is not None and not split.outputs[2].is_linked:
            old = g.mad(split.outputs[2],.185,old,4,'Contact haze')
        break
    g.put('Coat Roughness',g.math('MAXIMUM',g.math('ADD',g.get('Coat Roughness'),old,6),.057,7))
    g.put('Roughness',g.mad(old,.73,g.get('Roughness'),6))
    depth = g.mad(edge,-.23,1.25,5)
    g.put('Coat Weight',g.math('MULTIPLY',depth,g.get('Coat Weight'),6))
    tint = g.vec('SCALE',(-.077,-.099,-.145),edge,5)
    g.put('Base Color',g.vec('MULTIPLY',g.get('Base Color'),g.vec('ADD',tint,(1.,1.,1.),6),7))
    g.put('Specular IOR Level',.545)
    if g.p.inputs['Coat Normal'].is_linked:
        normal = g.node('NewGeometry',2).outputs['Normal']
        total = g.vec('ADD',g.get('Coat Normal'),g.vec('SCALE',normal,.48,3),4)
        g.put('Coat Normal',g.vec('NORMALIZE',total,col=5,label='Filled orange peel'))


def _lathe(g):
    # Retain the machinist's lathe direction when the builder provides one.
    # Differentiate the arcs of clean metal from their oxide at grazing angles.
    r = g.get('Roughness')
    bright = g.smooth(r,.065,.335,.040,.0,1,'Burnished peaks')
    g.put('Roughness',g.math('MAXIMUM',g.math('SUBTRACT',r,bright,2),.06,3))
    g.put('Base Color',g.vec('SCALE',g.get('Base Color'),g.mad(bright,6.,1.,2),3))


# Upper and lower skins share the same load points. Store two components of
# local slope, reflectance and wear. The data is resolution independent of
# the shot, all four channels follow the part even at the elevon hinge.
_U, _V, _DX, _DY, _PPM = 31.5, 1., 16, 12, 160
_ZERO = 128./255.


def _wing_map():
    import numpy as np
    import base
    x = (_U+(np.arange(_PPM*_DX,dtype='f')+.5)/_PPM)[None,:]
    y = (_V+(np.arange(_PPM*_DY,dtype='f')+.5)/_PPM)[:,None]
    rng = np.random.default_rng(7306307)

    def step(v):
        t = np.clip(v,0.,1.)
        return (3.-2.*t)*t*t

    def gauss(v):
        return np.exp(-v*v)

    def variation(lx,ly):
        # Interpolate between random samples at metric spacings.
        u = (x-_U)/lx
        v = (y-_V)/ly
        i = u.astype('i')
        j = v.astype('i')
        knots = rng.uniform(-1.,1.,(int(j.max())+2,int(i.max())+2)).astype('f')
        a,b = step(u-i.astype('f')),step(v-j.astype('f'))
        row = (1.-a)*knots[:,i[0]]+a*knots[:,i[0]+1]
        return (1.-b)*row[j[:,0]]+b*row[j[:,0]+1]

    # Very slight spring across the rolled sheet. The gradients are used
    # for shading only. Quantities in this field are in millimetres.
    swage = variation(.49,.31)
    height = swage*.245 + variation(.17,.105)*.064
    streak = variation(.38,.044)
    film = .046*swage+.052*streak+variation(.068,.014)*.031
    wear = -.031*film + .007*streak
    nose = np.array([base.LE(float(q)) for q in y[:,0]],'f')[:,None]
    d = x-nose
    le = step((d-.42)/.21)
    moving = step((x-base.HINGE_X)/.03)
    # Joints, bonded reinforcements and counterbores are physical landmarks,
    # not screen positions. Don't cross the forward removable sections.
    for pos,w,depth in ((35.90,.055,.092),(40.05,.069,.155),
                        (43.28,.048,.131),(base.HINGE_X,.08,.11)):
        q = x-pos
        h = gauss(q/w)
        height -= depth*h
        film -= .085*gauss((q-.009)/.028)
        film += .042*gauss((q+.039)/.029)
        wear += .017*gauss(q/.035)
    for pos in (2.48,3.95,7.95,8.04,10.75):
        h = gauss((y-pos)/.042)
        height -= .077*h
        wear += .012*h
    # Patches of fresher enamel on panels which have been off the aircraft.
    for a,b,c,e,delta in ((35.90,40.05,3.95,7.95,-.043),
                          (40.05,43.28,3.95,7.95,.083),
                          (43.28,44.64,3.95,7.95,-.076),
                          (40.05,43.28,8.04,10.75,.042),
                          (43.28,44.64,10.75,11.72,-.092)):
        k = step((x-a)/.014)*step((b-x)/.014)*step((y-c)/.014)*step((e-y)/.014)
        film += delta*k
        wear -= .101*delta*k
    # A strip of older, oxidised wax on one control, a cleaner neighbour.
    for i,(lo,hi) in enumerate(base.CTRL_SPANS):
        k = .5*(lo+hi)
        if not i:
            continue
        for a,b,delta in ((lo,k,(.072,-.116)[i-1]),(k,hi,(-.073,.062)[i-1])):
            w = step((y-a)/.015)*step((b-y)/.015)
            film += delta*moving*w
            wear -= .208*delta*moving*w
            film -= .112*moving*gauss((y-a-.020)/.045)
        # The top skin immediately behind the joint is wiped in short
        # passes. Only traces remain where sealant has dulled the surface.
        width = (.087,.14)[i-1]
        film -= .155*gauss((x-base.HINGE_X-.06)/width)*step((y-lo)/.2)*step((hi-y)/.18)

    ledge = np.array([base.TE(float(q)) for q in y[:,0]],'f')[:,None]
    wear += .028*gauss((x-ledge+.046)/.058)
    film += .092*gauss((x-ledge+.037)/.043)
    # The laminated control surfaces have a pressure profile of their own.
    height *= (1.-.79*moving)
    film *= le
    wear *= le
    height *= (.69+.31*le)

    def patch(cx,cy,w,h):
        i0,i1 = np.searchsorted(x[0],(cx-w,cx+w))
        j0,j1 = np.searchsorted(y[:,0],(cy-h,cy+h))
        return (slice(j0,j1),slice(i0,i1)), x[:,i0:i1]-cx, y[j0:j1,:]-cy

    for cy in (1.96,3.47,5.07,6.76,8.43,9.98):
        for j in range(12,25):
            cx = 20.30+.975*j
            if cx < base.LE(cy)+1.1 or (abs(cx-base.COVER_XY[0])<.1 and abs(cy-base.COVER_XY[1])<.1):
                continue
            sl,u,v = patch(cx,cy,.29,.29)
            r = .110 if j%3 else .147
            rho = np.hypot(u,v)
            phi = np.arctan2(v,u)
            a = rng.uniform(-3.,3.)
            q = rho-r
            lid = step(-q/.014)
            bias = rng.uniform(-.135,.115)
            clean = .63+.29*np.sin(phi+a)+.13*np.sin(5.*phi-2*a)
            # Set under pressure in the seating. A hard leading side and a
            # shallow ridge of polishing compound on the other side.
            height[sl] += -.167*gauss((q-.006)/.022)*clean + .068*lid
            film[sl] += (bias*lid - .237*gauss((q-.005)/.021)*clean
                         +.132*gauss((q+.012)/.011)*clean)
            wear[sl] += .056*gauss(q/.017)*clean - .105*bias*lid
            if rng.random()<.42:
                # Sparse grey traces carried downstream from the aft seal.
                run = rng.uniform(.19,.88)
                sy = cy+r*rng.uniform(-.64,.64)
                start = cx+np.sqrt(r*r-(sy-cy)**2)
                sl,u,v = patch(start+run*.5,sy,run*.54,.1)
                t = u/run+.5
                q = (v-rng.uniform(-.018,.025)*t)/(.009+.026*t)
                trace = step(t*31.)*step(1.-t)*gauss(q)
                trace *= 1.+.43*streak[sl]+.17*np.sin(4.3*q)
                film[sl] -= .225*trace
                wear[sl] += .046*trace
    # Fade to the unmodified surface at the limits of the data, and clear
    # the close service area for its finer, independently mapped finish.
    quiet = step((np.hypot(x-base.COVER_XY[0],y-base.COVER_XY[1])-.46)/.76)
    quiet *= step((x-_U)/1.5)*step((y-_V)/.76)
    dy,dx = np.gradient(height)
    data = np.empty((*height.shape,4),'f')
    data[:,:,0] = _ZERO - dx*(_PPM*.001/.046)*quiet
    data[:,:,1] = _ZERO - dy*(_PPM*.001/.046)*quiet
    data[:,:,2] = _ZERO + film*quiet
    data[:,:,3] = _ZERO + wear*quiet/.26
    np.clip(data,0.,1.,out=data)
    img = bpy.data.images.new('SF · Panel draw and polish',width=x.shape[1],height=y.shape[0],alpha=True)
    img.colorspace_settings.name = 'Non-Color'
    img.alpha_mode = 'CHANNEL_PACKED'
    img.pixels.foreach_set(data.ravel())
    img.update()
    img.pack()
    return img


def _panel(g, img, kind):
    # Local coordinates make everything follow trim automatically. The moving
    # panels have their origins on the hinge, unlike the fixed wing and tip.
    uv = g.obj()
    moving = kind == 'controls'
    lower = kind == 'underside'
    ink = kind == 'registration'
    if lower or moving:
        # Both banks of pressure points follow the same wing stations.
        # Builder-supplied wear underneath remains unique to each.
        uv = g.vec('ABSOLUTE',uv,col=-1)
    if moving:
        import base
        # The pivot is local x=0 on the controls, while the tip is at x>40.
        part = g.bind(g.node('SeparateXYZ',-2),uv)
        a = g.smooth(part,4.,12.,base.HINGE_X,0.,-1)
        uv = g.vec('ADD',uv,g.bind(g.node('CombineXYZ',0),a),1)
    uv = g.vec('SUBTRACT',uv,(_U,_V,0.),2)
    uv = g.vec('MULTIPLY',uv,(1./_DX,1./_DY,0.),3)
    packed = g.sample(img,uv,4,'Sheet response')
    rgb = g.node('SeparateXYZ',5)
    g.bind(rgb,packed)
    scale = 1.22 if lower else (1.38 if not (ink or moving) else .81)
    value = g.mad(rgb.outputs[2],scale,1.-scale*_ZERO,6,'Enamel age')
    wear = g.mad(packed.node.outputs[1],.26,-.26*_ZERO,6,'Film scatter')
    g.put('Base Color',g.vec('SCALE',g.get('Base Color'),value,7))
    rough = g.mad(wear,1.,g.get('Roughness'),7)
    coat = g.mad(wear,.7,g.get('Coat Roughness'),7)
    if kind=='inboard wing':
        # A cotton pad overhangs the opening. Catch the same reflected sky
        # in the nearby skin, dying off before the end of the wiping arcs.
        import base
        x,y,z = base.COVER
        arm = g.vec('SUBTRACT',g.obj(),(x-.037,y+.011,z),0)
        stroke = g.vec('MULTIPLY',arm,(.866,1.07,1.),1)
        d = g.vec('LENGTH',stroke,col=2)
        rag = g.smooth(d,.157,.329,1.,0.,3,'Reach past the lip')
        g.put('Specular IOR Level',g.mad(rag,.147,g.get('Specular IOR Level'),4))
        g.put('Coat Weight',g.mad(rag,.21,g.get('Coat Weight'),4))
        rough = g.mad(rag,-.026,rough,8)
        coat = g.mad(rag,-.012,coat,8)
    if lower:
        gloss = g.smooth(g.get('Metallic'),.077,.38,.855,1.,7,'Intact white lacquer')
        rough = g.math('MULTIPLY',rough,gloss,8)
        coat = g.math('MULTIPLY',coat,gloss,8)
    g.put('Roughness',g.math('MAXIMUM',rough,.075,9))
    g.put('Coat Roughness',g.math('MAXIMUM',coat,.024,9))

    # Preserve the builder's normal at every scale (including the fine pebbled
    # lacquer). Perturb it by the two very shallow slopes in aircraft space.
    # The moving panels already have their own stiffener and pressing fields.
    if not moving:
        offset = g.vec('SUBTRACT',packed,(_ZERO,_ZERO,_ZERO),5)
        scale = (.046,.046,0.)
        if lower:
            y = g.bind(g.node('SeparateXYZ',0),g.obj(),index=1)
            sy = g.smooth(y,-.7,.7,.04,-.04,1,'Opposite roll')
            scale = g.bind(g.node('CombineXYZ',2),-.04,sy,0.)
        drift = g.vec('MULTIPLY',offset,scale,6)
        drift = g.world(drift,7)
        normal = g.p.inputs['Normal']
        old = g.get('Normal') if normal.is_linked else g.node('NewGeometry',6).outputs['Normal']
        perturbed = g.vec('NORMALIZE',g.vec('ADD',old,drift,8),col=9,label='Pressure on the skin')
        g.put('Normal',perturbed)
        coat = g.p.inputs['Coat Normal']
        if not coat.is_linked or g.get('Coat Normal') == old:
            lacquer = perturbed
            if kind=='inboard wing':
                # The fine relief of the original spray is partly levelled
                # by wax, leaving the scratches below visible in the paint.
                true = g.node('NewGeometry',5).outputs['Normal']
                fill = g.vec('SCALE',true,g.math('MULTIPLY',rag,.46,5),6)
                lacquer = g.vec('NORMALIZE',g.vec('ADD',perturbed,fill,9),col=10)
            g.put('Coat Normal',lacquer)
    # The black ink is slightly less reflective than the surrounding white film.
    # Attenuate the broad secondary lobe on the ink alone. Keep its original
    # angular response, including its built-in fade towards grazing incidence.
    if kind in ('registration','lettered panels','controls'):
        for n in list(g.t.nodes):
            if n.bl_idname!='ShaderNodeBsdfAnisotropic' or not n.inputs[0].is_linked:
                continue
            strength = .735 if ink else (.84 if moving else 1.12)
            w = g.mad(wear,-4.1,strength,7,'Loss of polish')
            g.put('Color',g.vec('SCALE',g.get('Color',n),w,8),n)
            if not moving and not n.inputs['Normal'].is_linked:
                g.put('Normal',perturbed,n)
    if ink:
        g.put('Specular IOR Level',.40)
    if lower:
        g.put('Specular IOR Level',.74)
        g.put('Coat Weight',g.mad(g.get('Coat Weight'),1.23,0.,5,'Protected underside'))


def _barrel(g):
    # Frame lands and rolled shoulders already bend the reflected strip.
    # Work with the existing UV wear map. Broad oxidised shoulders flank
    # the finer reflection off the intact lacquer. Retain both normals.
    r = g.get('Roughness')
    polished = g.smooth(r,.159,.375,1.,0.,1,'Remaining polish')
    k = g.mad(polished,-.244,.987,2)
    g.put('Roughness',g.math('MULTIPLY',r,k,3))
    coat = g.mad(polished,-.177,1.,2)
    g.put('Coat Roughness',g.math('MULTIPLY',g.get('Coat Roughness'),coat,3))
    depth = g.mad(polished,.314,1.,2)
    g.put('Coat Weight',g.math('MULTIPLY',g.get('Coat Weight'),depth,3))
    g.put('Specular IOR Level',g.mad(polished,.121,.506,3))


def _nacelle(g,hot):
    # Scratches run mainly aft on the long cheeks and across the exposed
    # cascade bars. Keep the builder's colour ramps and hot-end deposits.
    p = g.p.inputs
    if not p['Tangent'].is_linked:
        # Leave the turbine-facing surfaces dull. Broaden the return across
        # the grain of the cool panels, much less where heat has blued them.
        g.put('Tangent',g.world((0.,1.,.42) if not hot else (1.,0.,0.),3))
        g.put('Anisotropic',.40 if hot else .56)
    if hot:
        g.put('Roughness',g.mad(g.get('Roughness'),.88,.025,5,'Polished high points'))
        g.put('Base Color',g.vec('MULTIPLY',g.get('Base Color'),(1.13,1.16,1.21),5))
        if not p['Metallic'].is_linked:
            g.put('Metallic',max(.28,g.get('Metallic')-.09))
    else:
        # Reuse the real wear field to keep the old and recently dressed
        # metal distinct. No new streak map across the service latches.
        r = g.get('Roughness')
        cut = g.smooth(r,.15,.44,.023,.001,3,'Bright cut')
        g.put('Roughness',g.math('SUBTRACT',r,cut,4))
        g.put('Base Color',g.vec('MULTIPLY',g.get('Base Color'),(1.01,1.035,1.075),5))


def _panel_lines(g):
    # The 4–6 mm wide joints have a dry sealing compound with traces of
    # overpaint. Short rubbed runs catch blue between the darker lengths.
    n = g.node('TexNoise',1,'Compound in the join')
    n.inputs['Scale'].default_value = 9.3
    n.inputs['Detail'].default_value = 2.2
    n.inputs['Roughness'].default_value = .61
    k = g.bind(n,g.obj())
    a = g.smooth(k,.42,.65,0.,1.,2,'Remaining overpaint')
    v = g.mad(a,1.13,.95,3)
    g.put('Base Color',g.vec('SCALE',g.get('Base Color'),v,4))
    g.put('Roughness',g.mad(a,-.181,g.get('Roughness'),4))
    g.put('Coat Weight',g.mad(a,.187,.037,4))
    g.put('Coat Roughness',g.mad(a,-.070,.19,4))


def _sediment(g):
    # A little of the iron-rich windblown material remains on pale silt
    # and on scarp faces. Only the two dry pigment colours are involved.
    # The dust layers, projected light, sky and all gains remain untouched.
    loess = (.025,.015,.009,1.)
    for n in list(g.t.nodes):
        if n.type!='MIX_RGB' or n.inputs[2].is_linked:
            continue
        name = (n.name+' '+n.label).lower()
        if re.search('flood silt|outcrop',name):
            pigment = n.inputs[2].default_value
            k = .39 if 'silt' in name else .25
            if max(pigment[:3]) < .15:
                dust = g.node('MixRGB',1,'Ferric dust on '+n.label.lower())
                g.put(2,g.bind(dust,k,tuple(pigment),loess),n)


def _kind(mat, objects, p):
    """Identify the dedicated paint slots, not every material on their meshes."""
    name = mat.name.lower()
    users = ' '.join(o.name.lower() for o in objects)
    tree = mat.node_tree
    tags = ' '.join(n.label.lower() for n in tree.nodes if n.label) if tree else ''
    if ('land' in name or 'land_' in users) and re.search('outcrop|flood silt', tags):
        return 'desert sediment'
    if name.startswith(('p_', 'proxy_')):
        return 'stand-ins'
    if p is None or '_emit_' in name:
        if re.search('emit_|penumbra|horizon|corona|moon', name):
            return 'light and air'
        return None

    colour = p.inputs['Base Color'].is_linked
    rough = p.inputs['Roughness'].is_linked
    coated = p.inputs['Coat Roughness'].is_linked
    if ((not colour or 'compound in the join' in tags) and 'seam' in name
            and re.search(r'skin[._ ]seam', users)):
        return 'flush seams'
    if 'cover_' in name or 'cover_' in users:
        if colour and coated and re.search('enamel|paint|white over primer', name+' '+tags):
            return 'cover lacquer'
        if rough and re.search('fastener|passivation|rolled collar|steel plug|keyway', name):
            return 'turned hardware'
        if name.startswith('cover_'):
            return 'cover detail'
    if colour and rough and 'starboard' in users and re.search('wingreg|stencil', users+' '+name):
        return 'registration'
    # Either the role in the paint family or the job-specific node labels
    # can survive a rename. Several different paints share each ogive mesh.
    if colour and rough and coated:
        if 'monocoque' in users and re.search('keel|enamel|monocoque', name+' '+tags):
            return 'belly enamel'
        if 'ogive' in users:
            if 'blade' in name or 'rolled nose' in tags:
                return 'underside'
            if 'skin' in name or re.search('inboard coating|lacquer flow', tags):
                return 'inboard wing'
            if 'ink' in name or 'raking blue' in tags:
                return 'lettered panels'
        if 'elevon' in users and ('enamel' in name or 'trim' in name):
            return 'controls'
    if rough and (name.startswith('pods_') or ('mill direction' in tags and 'pods_' in users)):
        if re.search('nozzle|scorch|cascade|baffle|anneal|firewall|hot saddle', name):
            return 'hot alloy'
        if re.search(r'steel|titanium| ti\b|chine|refit|frame|alloy|replaceable skin|service|lip', name):
            return 'cool alloy'

    # A smaller fitting can share an object with the lacquer. Account for
    # object/slot use in both categories, while leaving the fitting alone.
    if re.match(r'(?:pods|blade|skin|trim|ink|keel|g_001|g_control|g_enamel)[._]', name):
        if re.search('glass|quartz|silica|zns', name):
            return 'glazing'
        if re.search('gasket|seal|seam|well|dark', name):
            return 'seals and recesses'
        if re.search('steel|alloy|chrome|nickel|titanium|brushed surface', name+' '+tags):
            return 'small fittings'
        if name.startswith('pods_') and not colour and p.inputs['Metallic'].default_value > .3:
            return 'small fittings'
        if re.search('white|red|navy|ink|enamel|torque mark', name):
            return 'painted details'


def apply():
    """Improve the materials of the set that is in the scene."""
    passes = {
        'desert sediment': _sediment,
        'flush seams': _panel_lines,
        'cover lacquer': _lid,
        'turned hardware': _lathe,
        'belly enamel': _barrel,
        'hot alloy': lambda g: _nacelle(g, True),
        'cool alloy': lambda g: _nacelle(g, False),
    }
    sheet = None

    def panels(g, kind):
        nonlocal sheet
        if sheet is None:
            sheet = _wing_map()
        _panel(g, sheet, kind)

    for kind in ('underside', 'inboard wing', 'lettered panels', 'registration', 'controls'):
        passes[kind] = lambda g, k=kind: panels(g, k)

    users = defaultdict(set)
    groups = defaultdict(list)
    unknown = set()
    for ob in bpy.context.scene.objects:
        if ob.type in {'MESH', 'CURVE', 'SURFACE', 'FONT'}:
            for slot in ob.material_slots:
                if slot.material:
                    users[slot.material].add(ob)
    for mat, objects in users.items():
        try:
            tree = mat.node_tree
            nodes = tree.nodes if tree else ()
            p = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'
                      and n.outputs[0].is_linked), None)
            kind = _kind(mat, objects, p)
            if kind:
                groups[kind].append((mat, p))
            else:
                unknown.add(mat.name)
        except Exception:
            unknown.add(mat.name)

    for kind, pairs in sorted(groups.items()):
        reached = set()
        paint = passes.get(kind)
        for mat, p in pairs:
            # Each material is isolated, including within one kind of finish.
            try:
                if paint and not any(n.name.startswith('SF · ') for n in mat.node_tree.nodes):
                    g = Film(mat, p)
                    paint(g)
                    g.commit()
                reached.update(users[mat])
            except Exception as e:
                print('SF skipped', mat.name, str(e))
        print('SF', kind, len(reached), 'objects', 'treated' if paint else 'preserved')
    print('SF unrecognised materials', ', '.join(sorted(unknown)) or 'none')
