"""J • finishes at contact.

Build-time only. Work upstream of the existing BSDFs so that the flight
controls, optical paths, layer mixes, dust keys and silhouettes stay intact.
Spatial detail uses original object coordinates in metres.
"""
import re
from collections import defaultdict
import bpy
import numpy as np


def _source(s):
    if s.is_linked:
        return s.links[0].from_socket
    return s.default_value[:] if s.type in ('VECTOR','RGBA') else s.default_value


def _put(s,x):
    if isinstance(x,bpy.types.NodeSocket):
        s.id_data.links.new(x,s)
    else:
        s.default_value=x[:3] if s.type=='VECTOR' and isinstance(x,tuple) else x


def _packed(name, data):
    h,w=data.shape[:2]
    im=bpy.data.images.new('SF1 • '+name, width=w, height=h, alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.ascontiguousarray(data,dtype=np.float32).ravel())
    im.update()
    im.pack()
    return im


def _photo(key,file='rough.jpg'):
    path=__import__('os').environ['C2V_ASSETS']+'/pbr/'+key+'/'+file
    for im in bpy.data.images:
        if im.colorspace_settings.name=='Non-Color' and bpy.path.abspath(im.filepath)==path:
            return im
    im=bpy.data.images.load(path,check_existing=False)
    im.colorspace_settings.name='Non-Color'
    im.name='SF1.'+key+'.'+file
    return im


class _Finish:
    def __init__(self,m,p):
        self.mat=m
        self.tree=m.node_tree
        self.p=p
        self.name=m.name.lower()
        self.i=p.inputs
        self.old=list(self.tree.nodes)
        self._pos={}
        self.base_y=min(n.location.y for n in self.old)-480
        self.left=p.location.x-1480
        self.coord=None

    def node(self,kind,label,col=0,**properties):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.label='SF1  '+label
        n.location=(self.left+col*204,self.base_y-self._pos.get(col,0))
        self._pos[col]=self._pos.get(col,0)+(455 if kind in ('TexNoise','TexImage','MixRGB') else 280)
        for key,v in properties.items():
            setattr(n,key,v)
        return n

    def calc(self,op,*values,label='',col=3,clamp=False):
        n=self.node('Math',label or op.lower(),col,operation=op,use_clamp=clamp)
        for s,x in zip(n.inputs,values): _put(s,x)
        return n.outputs[0]

    def mul(self,a,b,**kw): return self.calc('MULTIPLY',a,b,**kw)
    def add(self,a,b,**kw): return self.calc('ADD',a,b,**kw)
    def mad(self,a,b,c,**kw): return self.calc('MULTIPLY_ADD',a,b,c,**kw)

    def vec(self,op,a,b,label,col=2):
        n=self.node('VectorMath',label,col,operation=op)
        _put(n.inputs[0],a)
        _put(n.inputs['Scale' if op=='SCALE' else 1],b)
        return n.outputs[1 if op in ('DOT_PRODUCT','DISTANCE') else 0]

    def ramp(self,x,lo,hi,u,v,label,col=4):
        n=self.node('MapRange',label,col,interpolation_type='SMOOTHSTEP')
        for s,t in zip(n.inputs,(x,lo,hi,u,v)): _put(s,t)
        return n.outputs[0]

    def point(self,key='Object'):
        if not self.coord: self.coord=self.node('TexCoord','Carried with stock',-2)
        return self.coord.outputs[key]

    def random(self):
        return self.node('ObjectInfo','Piece',-2).outputs['Random']

    def split(self,v,col=2):
        n=self.node('SeparateXYZ','Channels',col)
        _put(n.inputs[0],v)
        return n.outputs

    def sample(self,im,span,label,point=None,box=True,jitter=False,extend=False):
        if point is None: point=self.point()
        uv=self.vec('SCALE',point,1./span,'Metres / repeat',-1)
        if jitter:
            uv=self.vec('ADD',uv,self.random(),'Separate cuts',0)
        n=self.node('TexImage',label,1,image=im)
        if box: n.projection='BOX'; n.projection_blend=.18
        if extend: n.extension='EXTEND'
        _put(n.inputs[0],uv)
        return n.outputs[0]

    def noise(self,scale,detail,label,point=None):
        n=self.node('TexNoise',label,0)
        _put(n.inputs['Vector'],self.point() if point is None else point)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        return n.outputs[0]

    def recolor(self,amount,color,label,mode='MULTIPLY'):
        socket=self.i['Base Color']
        n=self.node('MixRGB',label,6,blend_type=mode)
        _put(n.inputs[0],amount)
        _put(n.inputs[1],_source(socket))
        _put(n.inputs[2],(*color,1.) if isinstance(color,tuple) and len(color)==3 else color)
        _put(socket,n.outputs[0])

    def value(self,scale,label):
        s=self.i['Base Color']
        _put(s,self.vec('SCALE',_source(s),scale,label,6))

    def shift(self,key,term,gain,offset,label):
        s=self.i[key]
        v=self.mad(term,gain,offset,label=label,col=4)
        _put(s,self.add(_source(s),v,label=key,col=6,clamp=True))

    def bump(self,height,distance,strength,label,invert=False):
        n=self.node('Bump',label,6,invert=invert)
        _put(n.inputs['Height'],height)
        _put(n.inputs['Strength'],strength)
        _put(n.inputs['Distance'],distance)
        target=self.i['Normal']
        if target.is_linked: _put(n.inputs['Normal'],_source(target))
        _put(target,n.outputs[0])


def _particles():
    """Angular pale laths, dark inclusions, and their shallow local relief.
    One periodic field at two scales. Successively smaller populations
    accumulate in broken patches around a few parent grains.
    """
    rng=np.random.default_rng(1120719)
    size=1536
    img=np.full((size,size,4),.5,np.float32)
    img[:,:,3]=1
    relief,tone,polish=img[:,:,0],img[:,:,1],img[:,:,2]
    polish.fill(0.)
    for j,step in enumerate((85,36,15,6,3)):
        # Smooth periodic field of varying density. Each scale has a
        # different orientation, so little of the pattern is repeated.
        n=int(size/step)
        a=rng.standard_normal((n,n)).astype('f')
        t=np.arange(size,dtype='f')*n/size
        i=t.astype(np.int32)
        f=t-i
        f=f*f*(3-2*f)
        b=a[:,i]*(1-f)+a[:,(i+1)%n]*f
        layer=b[i,:]*(1-f[:,None])+b[(i+1)%n,:]*f[:,None]
        if j==0: clusters=layer
        elif j==1: clusters+=.55*layer
        tone+=layer*(.014,.015,.018,.022,.024)[j]
        relief+=layer*(.022,.016,.013,.008,.007)[j]
    relief+=rng.standard_normal((size,size),dtype='f')*.004
    for rad,count in [(9,680),(5,4700),(3,20900),(1.6,67000)]:
        edge=int(rad+.99)
        row=np.arange(-edge,edge+1,dtype='f')
        dx,dy=np.meshgrid(row,row)
        for start in range(0,count,2400):
            l=min(count-start,2400)
            def rand():return rng.random((l,1),dtype='f')
            x,y=(rand()*size).astype('i'),(rand()*size).astype('i')
            zone=clusters[y,x]
            u=dx.ravel()+rand()-.5
            v=dy.ravel()+rand()-.5
            ang=rand()*np.pi
            ca,sa=np.cos(ang),np.sin(ang)
            length=rad*(.48+.53*rand())
            px=(ca*u+sa*v)/length
            py=(-sa*u+ca*v)/(length*(.21+.73*rand()))
            r=np.maximum(np.abs(px),np.abs(py))
            r=np.maximum(r,(np.abs(px+.34*py)+np.abs(py-.13*px))*.655)
            slope=np.clip((1.-r)*length*1.28,0.,1.)
            inlay=(rand()<.38)
            height=(rand()*.33+.17)*min(1,rad*.22)
            h=(.74-.41*r+px*(rand()-.5)*.43)*height*np.where(inlay,-.81,1.)
            c=(.19+rand()*.26)*np.where(inlay,-1.,1.)
            w=slope*np.clip(.56+zone*.55+rand()*.35,0.,1.)
            idx,idx2=np.nonzero(w)
            ind=((y[idx,0]+dy.ravel()[idx2]).astype('i')%size,
                 (x[idx,0]+dx.ravel()[idx2]).astype('i')%size)
            k=w[idx,idx2]
            tone[ind]+=c[idx,0]*k
            relief[ind]+=h[idx,idx2]*k
            polish[ind]=np.maximum(polish[ind],k*(~inlay[idx,0]))
    return _packed('Clasts and partings',np.clip(img,0,1))


def _blur(a,n):
    for axis in [0,1]:
        width=2*n+1
        pad=[(0,0),(0,0)]
        pad[axis]=(n+1,n)
        u=np.cumsum(np.pad(a,pad),axis=axis,dtype='d')
        a=((u[width:]-u[:-width]) if axis==0 else (u[:,width:]-u[:,:-width]))/width
    return a


def _contact(stone,ground):
    """Derive a low contact mask from the actual fixed mesh intersections.
    Work on a temporary array, never writing to the meshes. Both objects
    must share the survey frame and express their points in metres.
    """
    if not stone or not ground or stone.matrix_world!=ground.matrix_world: return
    def points(o):
        a=np.empty(len(o.data.vertices)*3,dtype='f')
        o.data.vertices.foreach_get('co',a)
        return a.reshape(-1,3)
    p=points(stone)
    if not len(p): return
    center=(p.max(axis=0)+p.min(axis=0))*.5
    if not .26<np.ptp(p[:,0])<.81 or np.ptp(p[:,1])>=1.: return
    n,span=512,1.04
    origin=center[:2]-span*.5
    def project(x):
        xy=((x[:,:2]-origin)*(n/span)).astype('i')
        return xy[:,1],xy[:,0]
    bed=points(ground)
    bed=bed[(abs(bed[:,0]-center[0])<span*.49)&(abs(bed[:,1]-center[1])<span*.49)]
    if len(bed)<1500: return
    weight=np.zeros((n,n))
    depth=weight.copy()
    ind=project(bed)
    np.add.at(weight,ind,1.)
    np.add.at(depth,ind,bed[:,2])
    z=_blur(_blur(depth,3),2)/np.maximum(.001,_blur(_blur(weight,3),2))
    iy,ix=project(p)
    near=np.abs(p[:,2]-z[iy,ix])<.0085
    if near.sum()<24: return
    mask=np.zeros_like(depth)
    mask[iy[near],ix[near]]=1.
    fine=np.clip(_blur(_blur(mask,2),2)*4.,0,1)
    broad=np.clip(_blur(_blur(fine,6),5)*1.92,0,1)
    encoded=np.stack((z*5+.68,fine,broad,np.ones_like(z)),axis=2)
    return _packed('Stone bedding',np.clip(encoded,0,1)),span,tuple(-origin)+(0.,)


def _seat(g,state):
    if 'seat' not in state:
        state['seat']=_contact(state.get('stone'),state.get('ground'))
    if not state['seat']: return None
    im,span,offset=state['seat']
    pt=g.vec('ADD',g.point(),offset,'Survey corner',-2)
    return g.split(g.sample(im,span,'Ground and contact',point=pt,box=False,extend=True))


def _grains(g,state,point,span,box):
    if 'grain' not in state: state['grain']=_particles()
    tex=g.sample(state['grain'],span,'Angular chips',point=point,box=box)
    return g.split(tex)


def _stone(g,state):
    """Preserve authored fractures. Distinguish the dusty rind and the
    closely packed darker matrix in the break between the halves.
    """
    # If the builder supplied a micrographic map, use its own channels.
    # The alternate material only needs a grain field if it has none.
    native=next((n for n in g.old if n.type=='SEPXYZ' and
                 any(k in n.label.lower() for k in ('mineral','polish'))),None)
    if native:
        h,tint,polish=native.outputs
    else:
        h,tint,crystal=_grains(g,state,g.point(),.286,True)
    coat=next((n.outputs['Fac'] for n in g.old if n.type=='ATTRIBUTE' and n.attribute_name.endswith('_Fines')),0.)
    exposed=g.mad(coat,-.71,1.,label='Dust covers crystals',clamp=True)
    contrast=.23 if native else .85
    grain=g.mad(tint,contrast,-contrast*.5,label='Dark glass and pale laths')
    rind=next((n.outputs['Fac'] for n in g.old if n.type=='ATTRIBUTE' and
               n.attribute_name.endswith('_Roughness')),None)
    if rind is not None:
        weather=g.ramp(rind,.58,.91,.709,1.066,'Dark glass under dusty skin')
        g.recolor(g.ramp(rind,.71,.96,0.,.78,'Settled dust'),(1.126,1.065,.961),'Mare grey')
    else: weather=1.
    value=g.mad(exposed,grain,weather,label='Mineral proportion',col=4)
    g.value(value,'Basalt matrix')
    g.recolor(exposed,(.96,.985,1.029),'Cooler freshly fractured rock')
    if not native:
        flash=g.mul(exposed,crystal,col=4)
        g.shift('Roughness',flash,-.114,.0,'Facets')
        g.shift('Specular IOR Level',flash,.048,0.,'Glassy fracture')
        g.bump(h,.00087,g.mad(exposed,.39,.39,col=5),'Pores and crystal edges')
    bed=_seat(g,state)
    if bed:
        z=g.split(g.point())[2]
        below=g.mad(bed[0],.2,-.136,label='Regolith elevation')
        gap=g.calc('SUBTRACT',z,below,col=4)
        transition=g.mad(h,.027,g.mad(coat,.012,-.002),col=4)
        toe=g.ramp(gap,-.003,transition,.77,0.,'Caught fines',5)
        # The powder loses the contrast of fresh faces immediately
        # above the bed. Keep the darker part tight against the ground.
        grain=g.mad(tint,1.69,-.29,clamp=True)
        g.recolor(g.mul(toe,grain),(.071,.064,.055),'Mare powder',mode='MIX')
        g.recolor(g.ramp(gap,-.003,.008,.85,0.,'Shelter'),(.576,.552,.518),'Sheltered toe')
        g.shift('Roughness',toe,.134,0.,'Powder')


def _bed(g,state):
    # The dedicated, fine bed has its own procedural chips. Bring only
    # the fractured stone's contact boundary into that shading.
    seat=_seat(g,state)
    if not seat: return False
    z,f,b=seat
    k=g.mad(f,.33,g.mul(b,.125),label='Packing right at the break')
    g.recolor(k,(.24,.221,.209),'Sheltered contact')


def _soil(g,state):
    """Sub-grid clods in the near field only. Fade to the shared silt
    before the handoff view. Folded soil uses its carried attribute."""
    pt=next((n.outputs['Vector'] for n in g.old if n.type=='ATTRIBUTE' and n.attribute_name.endswith('_Crust')),None)
    if pt is None: pt=g.point()
    radius=g.vec('DISTANCE',pt,(0.,0.,0.),'Range from bell',0)
    near=g.ramp(radius,6.75,11.65,1.,0.,'Local material',1)
    # Break up the repeat with the inherited mid-frequency drift where available.
    field=next((n.outputs['Fac'] for n in g.old if n.type=='TEX_NOISE' and
                .15<n.inputs['Scale'].default_value<.5 and not n.inputs['Scale'].is_linked),None)
    if field:
        pt=g.vec('ADD',pt,g.vec('SCALE',(.43,.24,0.),field,'Disordered bedding',-2),'Same drift at patch joins',-1)
    powder=next((n.outputs['Fac'] for n in g.old if n.type=='ATTRIBUTE' and
                 n.attribute_name.endswith('_Powder')),None)
    if powder:
        near=g.mul(near,g.mad(powder,-.42,1.,label='Sifted fines'),label='Uncovered chips')
    h,c,spall=_grains(g,state,pt,2.07,any(n.type=='ATTRIBUTE' and
                       n.attribute_name.endswith('_Crust') for n in g.old))
    texture=g.mad(c,1.11,-.554,label='Differences in packing')
    g.value(g.mad(near,texture,1.,label='Quiet at distance',col=4),'Clods')
    g.bump(h,.0062,g.mul(near,.71,col=4),'Broken fines')
    g.shift('Roughness',g.mul(near,spall),-.12,0.,'Fine grit')


def _film(g,state):
    """Much of the colour in these sheets is specular. Keep the
    distinctions in gauge. More directional returns from stretched film,
    densely broken creases on the tucked edges of a blanket.
    """
    name=g.name
    old=g.i['Base Color'].default_value
    red,green,blue=old[:3]
    black=red<.05 or re.search('apron|carbon cloth|black|woven',name)
    heat='inconel' in name or 'crinkled shield' in name
    nickel=abs(green-red)<.12
    foot=name.startswith('foot')
    brace='truss' in name or 'copper amber' in name
    c=next((n.outputs['Fac'] for n in g.old if n.type=='TEX_NOISE'),None)
    if c is None: c=g.noise(28,1.5,'Draw marks')
    if heat:
        # Dark oxide on the back of the deflector. Preserve the
        # shallow crease and different grain of the rear shield.
        g.value(g.mad(c,.14,.324),'Oxidized guard')
        g.shift('Roughness',c,.128,.024,'Oxide sheen')
        return
    if black:
        # More absorptive outer cloth than the bright nickel underwrap.
        # Preserve the long sunset rake on the larger real folds.
        level=g.i['Specular IOR Level']
        if not level.is_linked: level.default_value=min(level.default_value,.176)
        g.recolor(1.,(.97,.93,.813),'Carbon face')
        g.shift('Roughness',c,.18,-.061,'Dressed glass fabric')
        return
    if brace:
        # A double thickness of amber film goes very deep in colour
        # under the body. The top face still catches a clear glint.
        g.recolor(1.,(.48,.512,.643),'Heat-facing copper')
        if not g.i['Coat Weight'].is_linked and g.i['Coat Weight'].default_value==0.:
            g.i['Coat Weight'].default_value=.26
            g.i['Coat Roughness'].default_value=.23
        bias=.016
    elif nickel:
        g.recolor(1.,(.888,.911,.974),'Uncoloured backing')
        bias=-.017
    elif green/red>.475:
        g.recolor(1.,(.986,1.111,1.339),'Thin gold film')
        bias=-.032
    elif green/red>.315:
        g.recolor(1.,(.89,.936,1.076),'Amber')
        bias=-.027
    else:
        g.recolor(1.,(.879,.881,1.095),'Multiple returns in copper film')
        bias=-.018
    # Broader sheen close to a taped return, crisp creases elsewhere.
    g.shift('Roughness',c,.128,bias-.064,'Tension')
    g.value(g.mad(g.random(),.122,.932,col=5),'Successive leaves')
    if brace or 'nickel' in name or re.search('thin|gold|skirt|mli|axial|tension|quilt',name):
        photo=next((n.image for n in g.old if n.type=='TEX_IMAGE' and n.image and 'foil002' in n.image.name),None)
        if not photo: return
        # Existing broad pleats carry the form. A second, skewed set of
        # creases is finer on the knees and the dish.
        point=g.point()
        if 'stretched' in name or 'axial' in name:
            point=g.vec('MULTIPLY',point,(1.,1.,.47),'Long pull',-2)
        fine=g.sample(photo,.302 if foot else .52,'Fold memory',point,jitter=True)
        dist=.00306 if foot else (.0076 if brace else .0046)
        g.bump(fine,dist,.70,'Tuck creases')


def _joint(g,state):
    close=g.name.startswith('foot')
    marks=g.sample(_photo('acg_metal009'),.33 if close else .495,'Lathe finish',jitter=True)
    g.shift('Roughness',marks,.72,-.32,'Bright highs')
    g.bump(marks,.000078 if close else .000047,.62,'Tool feed')
    g.value(g.mad(g.random(),.145,.858,col=5),'Alloy stock')
    if 'honed' in g.name:
        # A narrow polished swath on the ball. Dust on the moving pad
        # itself is authored separately and remains keyed to touchdown.
        z=g.split(g.point())[2]
        band=g.ramp(z,-.021,.019,1.,0.,'Bearing travel')
        g.shift('Roughness',band,.083,-.039,'Honed track')
        g.recolor(band,(.71,.703,.695),'Socket edge')


def _tapelap(g,state):
    k=g.random()
    g.recolor(k,(.76,.68,.64),'Overlap')
    g.shift('Roughness',k,.108,-.064,'Adhesive')
    if not g.i['Normal'].is_linked:
        g.bump(g.noise(185,1.8,'Burnishing'),.00035,.44,'Pressed tape')


def _cladding(g,state):
    # Keep the photographed aluminium and change only the panel-to-panel
    # anodizing balance. Less yellow in the upper reflected light.
    n=g.random()
    g.recolor(n,(.921,.947,1.054),'Anodizing bath')
    g.shift('Roughness',n,.068,-.032,'Satin panel')
    if 'skin' in g.name:
        g.recolor(1.,(.965,.974,.961),'Aft cover')


def _bell(g,state):
    # Hot aluminide, neither rusty nor sooty. Faint draw bands visible
    # best near the cool rolled end of the otherwise smooth cone.
    x=g.split(g.point('Generated'))[2]
    band=g.ramp(x,.012,.073,.72,0.,'Turned lip')
    g.recolor(band,(.72,.747,.743),'Edge of coating')
    g.shift('Roughness',band,-.13,.013,'Rolled edge')
    g.recolor(1.,(.918,.958,1.036),'Aluminide')


def _scuffs(g,span):
    return g.sample(_photo('acg_metal007'),span,'Handling marks',jitter=True)


def _panel(g,state):
    """Match the differing industrial grey finishes without cancelling
    the two practical lamp colours. Relief stays under the paint."""
    blue=g.name.startswith('blue')
    if blue:
        # This stock sits in the 3200 K pool by the timer.
        g.recolor(1.,(.803,1.036,1.202),'Haze grey')
    elif g.name.startswith('cab'):
        g.recolor(1.,(.799,.947,1.087),'Blue grey enamel')
    else:
        g.recolor(1.,(1.027,.977,.97),'Grey diffuser board')
    native=any(n.type=='TEX_IMAGE' and n.image and 'wear' in n.image.name.lower() for n in g.old)
    stroke=g.sample(_photo('acg_surfaceimperfections003','opacity.jpg'),.248 if blue else .377,
                    'Wiped enamel',jitter=True)
    if native:
        g.shift('Roughness',stroke,.339,-.051,'Pressure polish')
        return
    cut=_scuffs(g,.185 if blue else .276)
    g.shift('Roughness',stroke,.57,-.093,'Hand polish')
    g.shift('Roughness',cut,.32,-.037,'Handling')
    g.value(g.mad(stroke,-.35,1.015,col=4),'Variable polish')
    g.recolor(g.ramp(cut,.174,.46,.0,.38,'High points'),(1.461,1.369,1.272),'Dry marks')
    g.bump(cut,.000109 if blue else .000207,.56,'Hairlines',invert=True)
    if blue and re.search('fascia|deck',g.name) and not native:
        _socket(g,state)


def _socket(g,state):
    # Locate the lamp through the mounting hardware. Keep the surrounding
    # witness marks stuck to the coating in either cabin coordinate origin.
    plates=state['users'].get(g.mat,())
    face=next((o for o in plates if o.type=='MESH' and o.parent and o.dimensions.x>.18),None)
    if face is None: return
    fitting=next((o for o in face.parent.children if not o.hide_render and
                  re.search(r'(socket|ferrule)',o.name,re.I) and .024<o.dimensions.x<.034),None)
    if fitting is None: return
    center=face.matrix_local.inverted_safe() @ fitting.matrix_local.translation
    point=g.point()
    flat=g.vec('MULTIPLY',point,(1.,0.,1.),'Face plane',-2)
    d=g.vec('DISTANCE',flat,(center.x,0.,center.z),'Lock ring radius',0)
    salt=g.noise(880,2.1,'Broken enamel')
    draw=g.noise(187,2.,'Handling')
    r=g.mad(salt,.00135,d,col=2)
    surround=g.ramp(r,.01555,.0184,.84,.0,'Washer pressure',3)
    g.recolor(surround,(.63,.62,.604),'Under the lock ring')
    g.shift('Roughness',surround,-.112,0.,'Enamel burnished at base')
    # Two incomplete traces of the previous seating. The radii differ
    # by a few tenths of a millimetre and disappear between wrench flats.
    radius=g.vec('DISTANCE',flat,(center.x-.00041,0.,center.z+.00012),'Previous seat',1)
    irregular=g.mad(salt,.000094,radius,col=2)
    for nominal,v in ((.01591,.66),(.01625,.56)):
        error=g.add(irregular,-nominal,col=2)
        arc=g.ramp(g.calc('ABSOLUTE',error),0.,.000074,.83,0.,'Edge scar')
        amount=g.mul(arc,g.ramp(draw,v-.118,v,.0,.68,'Worn sectors'),col=5)
        g.recolor(amount,(1.81,1.6,1.38),'Undercoat exposed')
        g.shift('Roughness',amount,-.22,0.,'Rim polish')


def _control_metal(g,state):
    blue=g.name.startswith('blue')
    brushed=g.sample(_photo('acg_metal009'),.186 if blue else .238,'Brushed stock',jitter=True)
    g.shift('Roughness',brushed,.323,-.153,'Brushing')
    g.bump(brushed,.000012 if blue else .000016,.56,'Drawn surface')
    g.value(g.mad(g.random(),.133,.898,col=4),'Tool finish')
    if blue and not any(n.type=='TEX_IMAGE' for n in g.old):
        handling=_scuffs(g,.078)
        g.shift('Roughness',handling,.48,-.041,'Polished nickel')
        g.bump(handling,.000043,.57,'Service scratches',invert=True)
    elif 'fastener' in g.name:
        # Metal locknuts, long tight warm reflections with darker flats.
        g.recolor(1.,(.87,.849,.8),'Nickel plate')
        g.i['Metallic'].default_value=.87


def _cap(g,state):
    # The phenolic covers are very small. Only these get a rounded
    # *shading normal* to catch the light over the end face of the mould.
    tip=g.split(g.point('Generated'))[2]
    polish=g.ramp(tip,.31,.97,0.,1.,'Finger contact')
    g.shift('Roughness',polish,-.112,.023,'Smoothed over travel')
    g.recolor(1.,(1.05,.947,.877),'Ivory resin')
    g.recolor(g.random(),(.91,.901,.883),'Covers vary')
    g.recolor(polish,(.985,.972,.939),'Touches')
    # A small rolled end on a moulded cylinder. Blend the original
    # normal towards the corner bisector only within the last 0.5 mm.
    center=g.vec('SUBTRACT',g.point('Generated'),(.5,.5,.5),'Mould centre',0)
    flat=g.vec('MULTIPLY',center,(1.,1.,0.),'Radial component',1)
    r=g.vec('DISTANCE',flat,(0.,0.,0.),'From spindle',2)
    side=g.ramp(r,.417,.49,0.,1.,'Rim')
    end=g.ramp(g.calc('ABSOLUTE',g.add(tip,-.5)),.451,.5,0.,1.,'Crown')
    blend=g.mul(side,end,col=5)
    turn=g.node('VectorTransform','Mould to world',3,vector_type='NORMAL',
                convert_from='OBJECT',convert_to='WORLD')
    _put(turn.inputs[0],center)
    target=g.i['Normal']
    n=g.node('MixRGB','Roll the two surfaces',6)
    _put(n.inputs[0],blend)
    _put(n.inputs[1],_source(target) if target.is_linked else g.node('NewGeometry','Surface').outputs['Normal'])
    _put(n.inputs[2],turn.outputs[0])
    unit=g.node('VectorMath','Finish normal',6,operation='NORMALIZE')
    _put(unit.inputs[0],n.outputs[0])
    _put(target,unit.outputs[0])


def _paper(g,state):
    # Shallow stock fibres. Keep type, printed values, existing creases
    # and the relative darkness of the exposed edges.
    fibre=g.sample(_photo('acg_paper001','disp.jpg'),.162,'Paper grain',jitter=True)
    sheet=g.i['Base Color']
    if 'checks' in g.name and sheet.is_linked:
        # Restore a little clean stock to the paper side of the existing
        # ink mix. Age and wear stay strongest right by the folded lip.
        mark=sheet.links[0].from_node
        if mark.type=='MIX_RGB' and mark.blend_type=='MIX' and mark.inputs[0].is_linked:
            paper=mark.inputs[1]
            tone=g.node('MixRGB','Unprinted rag stock',4)
            _put(tone.inputs[0],.331)
            _put(tone.inputs[1],_source(paper))
            _put(tone.inputs[2],(.525,.527,.486,1.))
            _put(paper,tone.outputs[0])
            if not mark.inputs[2].is_linked:
                c=mark.inputs[2].default_value
                if max(c[:3])<.13:
                    mark.inputs[2].default_value=tuple(v*.78 for v in c[:3])+(1.,)
    g.value(g.mad(fibre,.235,.88,col=4),'Sizing')
    g.bump(fibre,.000061,.45,'Compressed pulp')


def _grip(g,state):
    # The colour in the pressed ivory is in depth, so the cleaner
    # moulding shows through the hand polish at the crown.
    g.recolor(.146,(.68,.604,.437),'Cream resin',mode='MIX')


def _rubber(g,state):
    """Pressed black rubber, finger ridges and the smoother thin web.
    Generated coordinates keep the local dulling on the glove as it flexes.
    """
    ribbed='rib' in g.name
    # Do not disturb the rolled rib coordinates, old polish masks or seams.
    pt=g.point('Generated')
    haze=g.sample(_photo('acg_surfaceimperfections003','opacity.jpg'),.873,
                  'Variation in release film',point=pt,jitter=True)
    g.recolor(1.,(.862,.847,.859) if ribbed else (.87,.854,.85),'Black compound')
    g.recolor(haze,(1.56,1.491,1.353),'Raised rubber bloom')
    g.shift('Roughness',haze,.316,-.06 if ribbed else -.042,'Dry rubber')
    g.shift('Coat Roughness',haze,.228,-.028,'Grip variation')
    if not ribbed:
        fine=g.noise(168,1.8,'Stretched web',point=pt)
        g.bump(fine,.000109,.51,'Skin of bladder')
        g.i['Coat Weight'].default_value=.102


def _classify(m,p,objects):
    name=m.name.lower()
    family=re.split(r'[_. ]',name)[0]
    attrs={n.attribute_name for n in m.node_tree.nodes if n.type=='ATTRIBUTE'}
    if family in ('cab','blue','check','port','hand'):
        if family=='check' and 'resin' in name and p.inputs['Base Color'].is_linked:
            return 'Ivory controller',_grip
        if family=='hand' and re.search('rubber|hand bladder',name) and p.inputs['Roughness'].is_linked:
            return 'Moulded rubber',_rubber
        if family=='check' and re.search(r'checks|paper|interleaf|manila|tab fibre',name):
            return 'Checklist stock',_paper
        if family=='cab' and 'toggle' in name and any('tip' in o.name.lower() for o in objects):
            return 'Switch caps',_cap
        if re.search(r'fascia|(?:haze|control|meter) grey|cast alloy|\.enamel|\.frame|pedestal paint|access enamel',name
                     ) and p.inputs['Metallic'].default_value<.55:
            return 'Panel enamel',_panel
        if re.search('nickel|steel|fastener|burnished|oxide|dural|tape guide|stainless|satin lever',name
                     ) and p.inputs['Metallic'].default_value>.4 and not p.inputs['Metallic'].is_linked:
            return 'Cabin fittings',_control_metal
    if family in ('lm','foot','gear','ascent','descent'):
        # A shared thermal blanket may have inherited a new name and a
        # mix shader with an animated dust layer above it.
        hasfoil=any(n.type=='TEX_IMAGE' and n.image and 'foil002' in n.image.name
                    for n in m.node_tree.nodes)
        if hasfoil and p.inputs['Normal'].is_linked:
            return 'Thermal film and carbon screens',_film
        if family in ('gear','foot') and p.inputs['Metallic'].default_value>.58 and re.search(
                r'bearing|alloy|dural|turn(ed|ing)|honed|pin steel|anodis',name):
            if not any(n.type=='TEX_IMAGE' and n.image and 'metal009' in n.image.name for n in m.node_tree.nodes):
                return 'Loaded joints',_joint
        if re.search(r'tape|adhesive|splice|lapped amber',name) and p.inputs['Metallic'].default_value>.4:
            return 'Laps and bindings',_tapelap
        if family=='ascent' and re.search('anodized|shoulder|blackened alloy',name) and p.inputs['Base Color'].is_linked:
            return 'Anodized sheet',_cladding
        if family=='descent' and ('aluminide' in name or 'spun return' in name):
            return 'Bell coating',_bell
    if family=='stone' or ('STONE_Break' in attrs and 'STONE_Fines' in attrs):
        if p.inputs['Normal'].is_linked and p.inputs['Base Color'].is_linked:
            return 'Basalt at the split',_stone
    if family in ('grit','press','range','site'):
        if family=='grit' and ('bed' in p.label.lower() or 'local' in p.label.lower()):
            return 'Bedding of split stone',_bed
        if family!='grit' and any(n.type=='TEX_IMAGE' and n.image and
                                  'moon_macro' in n.image.name for n in m.node_tree.nodes):
            return 'Near regolith',_soil
    return None


def apply():
    """Improve the materials of the set that is in the scene."""
    users=defaultdict(set)
    for o in bpy.data.objects:
        for slot in o.material_slots:
            if slot.material: users[slot.material].add(o)
    state={'users':users}
    for o in bpy.data.objects:
        if o.type!='MESH': continue
        if 'split stone' in o.name.lower() and len(o.data.vertices)>2000: state['stone']=o
        if 'tranquility' in o.name.lower() and len(o.data.vertices)>100000: state['ground']=o
    kinds=defaultdict(list)
    unknown=[]
    for m,objects in users.items():
        try:
            if not m.use_nodes or not m.node_tree:
                unknown.append(m.name)
                continue
            known=False
            for p in list(m.node_tree.nodes):
                if p.type!='BSDF_PRINCIPLED' or not p.outputs[0].is_linked: continue
                power=p.inputs['Emission Strength']
                if power.is_linked or power.default_value>0: continue
                route=_classify(m,p,objects)
                if route:
                    title,fn=route
                    kinds[title].append((fn,m,p,objects))
                    known=True
            if not known: unknown.append(m.name)
        except Exception as exc:
            print('SF1 inspect',m.name,exc)
    for title,jobs in kinds.items():
        hit=set()
        for fn,m,p,objects in jobs:
            try:
                if p.get('sf1_done'): continue
                if fn(_Finish(m,p),state) is not False:
                    hit.update(objects)
                    p['sf1_done']=True
            except Exception as exc:
                print('SF1 skipped',m.name,repr(exc))
        print('SF1 %s | %d objects'%(title,len(hit)))
    print('SF1 unclassified:',', '.join(sorted(unknown)) or 'none')
