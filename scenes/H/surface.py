"""H  |  Flight 376.  Light travelling on painted metal.

Finish an assembled set in place. Only shader inputs are connected. Small
data charts are computed at assembly so that even at grazing angles
the edge rolls are cheap and stay still on the moving aircraft.
"""
import re
from collections import defaultdict
import bpy
import numpy as np

# Each chart is packed as four independent 8-bit fields. Use a
# representable zero so unaffected areas decode as precisely neutral.
_MID=128./255.


class _Finish:
    """Leave the package's links and animated sockets upstream."""
    def __init__(self, mat):
        self.tree = mat.node_tree
        self.p = next((n for n in self.tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        self.base = min((n.location.y for n in self.tree.nodes), default=0.) - 470
        self.i = 0

    def node(self, kind, label='', **attrs):
        n = self.tree.nodes.new('ShaderNode' + kind)
        for k, v in attrs.items():
            setattr(n, k, v)
        n.label = n.name = 'SF_' + (label or attrs.get('operation', kind).title())
        n.location = (-2600 + (self.i % 13)*229, self.base - (self.i//13)*435)
        self.i += 1
        return n

    def put(self, inlet, src):
        if hasattr(src, 'is_output'):
            self.tree.links.new(src, inlet)
        else:
            inlet.default_value = src
        return src

    def read(self, inlet):
        if inlet.is_linked:
            return inlet.links[0].from_socket
        v = inlet.default_value
        return float(v) if inlet.type == 'VALUE' else tuple(v)[:3]

    def op(self, op, a, b=None, c=None, label=''):
        n = self.node('Math',label,operation=op)
        for i, v in enumerate((a,b,c)):
            if v is not None:
                self.put(n.inputs[i],v)
        return n.outputs[0]

    def vec(self, op, a, b=None, label=''):
        n = self.node('VectorMath',label,operation=op)
        self.put(n.inputs[0],a)
        if b is not None:
            self.put(n.inputs['Scale' if op=='SCALE' else 1],b)
        return n.outputs[0]

    def split(self, a):
        n = self.node('SeparateXYZ')
        self.put(n.inputs[0],a)
        return n.outputs[:3]

    def interval(self, v, a,b,c,d, label=''):
        n = self.node('MapRange',label,interpolation_type='SMOOTHSTEP')
        for i,q in enumerate((v,a,b,c,d)):
            self.put(n.inputs[i],q)
        return n.outputs[0]

    def scale_rgb(self, socket, factor, label=''):
        if socket.is_linked or not self.tree.animation_data:
            return self.put(socket,self.vec('SCALE',self.read(socket),factor,label))

    def normal(self, delta):
        n = self.node('VectorTransform','Local slope',vector_type='VECTOR',
                      convert_from='OBJECT',convert_to='WORLD')
        self.put(n.inputs[0],delta)
        cache = {}
        for key in ('Normal','Coat Normal'):
            socket = self.p.inputs[key]
            old = self.read(socket) if socket.is_linked else None
            if old not in cache:
                source = old if old is not None else self.node('NewGeometry').outputs['Normal']
                bent = self.vec('ADD', source, n.outputs[0])
                cache[old] = self.vec('NORMALIZE', bent, label='Rolled lacquer')
            self.put(socket,cache[old])

    def image(self, im, uv):
        node = self.node('TexImage',im.name,extension='EXTEND')
        node.image = im
        self.put(node.inputs[0],uv)
        return (*self.split(node.outputs['Color']),node.outputs['Alpha'])

    def offset(self, channel, span, base=0.):
        return self.op('MULTIPLY_ADD',channel,span,base-_MID*span)

    def noise(self, coord, scale, detail=2., label=''):
        n = self.node('TexNoise', label)
        self.put(n.inputs[0], self.vec('MULTIPLY',coord,scale))
        n.inputs['Scale'].default_value = 1.
        n.inputs['Detail'].default_value = detail
        return n.outputs[0]


def _pack(name, channels):
    h,w = channels[0].shape
    data = np.empty((h,w,4),dtype=np.float32)
    for i,val in enumerate(channels):
        np.clip(val,0,1,out=data[:,:,i])
    m = bpy.data.images.new('SF_'+name, width=w,height=h,alpha=True,
                            float_buffer=False,is_data=True)
    m.colorspace_settings.name='Non-Color'
    m.alpha_mode='CHANNEL_PACKED'
    m.pixels.foreach_set(data.ravel())
    m.update()
    m.pack()
    return m


def _rag():
    """Same CC0 surface-imperfection photograph as the wing team. Read
    just the density. It is rotated and sampled in local patches only."""
    try:
        import assets
        im=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'),
                                check_existing=False)
        h,w=im.size[1],im.size[0]
        a=np.empty((h,w,4),'f')
        try:
            im.colorspace_settings.name='Non-Color'
            im.pixels.foreach_get(a.ravel())
        finally:
            bpy.data.images.remove(im)
        marks = a[:,:,0].reshape(h//2,2,w//2,2).mean((1,3))
        marks = np.clip((marks-.018)*4.4,0.,1.)
        return lambda u,v: marks[(v*(h//2)).astype('i')%(h//2),
                                 (u*(w//2)).astype('i')%(w//2)]
    except Exception:
        return lambda u,v: .38


def _bell(x):
    return np.exp(-(x*x))


def _soft(x):
    t = np.clip(x,0.,1.)
    return t*t*(3.-2.*t)


def _field(rng, shape, across, up):
    """Band-limited irregularity from independent stations on the sheet."""
    h,w=shape
    x=np.arange(w,dtype='f')/across
    z=np.arange(h,dtype='f')/up
    s=rng.normal(0.,1.,(2+int(z[-1]),2+int(x[-1]))).astype('f')
    i,j=x.astype('i'),z.astype('i')
    f=_soft(x-i.astype('f'))
    a=s[:,i]*(1-f)+s[:,i+1]*f
    v=_soft(z-j.astype('f'))[:,None]
    return a[j]*(1-v)+a[j+1]*v


# Port projection, in metres measured from the probe joint.
_X0,_Z0,_PPM=4.45,-.88,640
_W,_H=3072,1280


def _forebody_chart():
    """Map actual window trim, closure rail and pressure fasteners into a
    shallow pressed skin. Z is the true vertical station on the body.
    Channels R,G contain local slopes, B reflectance, A coat width.
    """
    rng=np.random.default_rng(376836)
    x=_X0+(np.arange(_W,dtype='f')[None,:]+.5)/_PPM
    z=_Z0+(np.arange(_H,dtype='f')[:,None]+.5)/_PPM
    shape=(_H,_W)

    def patch(u,v,a,b):
        return (slice(max(0,int((v-b-_Z0)*_PPM)),max(0,int((v+b-_Z0)*_PPM)+1)),
                slice(max(0,int((u-a-_X0)*_PPM)),max(0,int((u+a-_X0)*_PPM)+1)))

    def grid(q):
        return x[:,q[1]],z[q[0],:]

    def distance(lines):
        d2=np.full(shape,.15**2,'f')
        for line in lines:
            for (u,v),(a,b) in zip(line,line[1:]):
                dx,dz=a-u,b-v
                if dx*dx+dz*dz < 1.e-11:
                    continue
                q=patch((u+a)*.5,(v+b)*.5,abs(dx)*.5+.15,abs(dz)*.5+.15)
                px,pz=grid(q)
                t=np.clip(((px-u)*dx+(pz-v)*dz)/(dx*dx+dz*dz),0.,1.)
                np.minimum(d2[q],(px-u-t*dx)**2+(pz-v-t*dz)**2,out=d2[q])
        return np.sqrt(d2)

    seams, glass, heads, track = [], [], [], []
    for ob in bpy.context.scene.objects:
        name=ob.name.lower()
        if ob.type=='CURVE' and re.search(r'visor.*track|nose.*joint|shield.*break|light.*rim|\.frame\b',name):
            for s in ob.data.splines:
                path=[(p.co.x,p.co.z) for p in s.points if p.co.y<-.08 and _X0-.2<p.co.x<9.4]
                if len(path)<2:
                    continue
                if 'rim' in name:
                    glass.append(path+[path[0]])
                else:
                    seams.append(path)
                if 'visor' in name and 'track' in name and len(path)>15:
                    track=path
        elif ob.type=='MESH' and re.search(r'light.*trim.*heads', name):
            # The shared turned heads have four 20-point rings. Check
            # diameter before using the centre, in case the model changes.
            m=ob.data
            if len(m.vertices)%80:
                continue
            a=np.empty(3*len(m.vertices),'f')
            m.vertices.foreach_get('co',a)
            for group in a.reshape(-1,80,3):
                u,y,v=group.mean(0)
                if y<-.1 and _X0<u<8.1 and np.ptp(group,axis=0).max()<.012:
                    heads.append((u,v))

    # Slopes from the panel rolling process and restrained membrane.
    # Heights in metres, never used for geometric displacement.
    height=.00043*_field(rng,shape,301.,178.)+.000066*_field(rng,shape,117.,46.)
    paint=.020*_field(rng,shape,270.,126.)+.014*_field(rng,shape,87.,21.)
    width=.009*_field(rng,shape,115.,41.)
    nap=_field(rng,shape,20.,8.)
    streak=_field(rng,shape,89.,3.8)
    dirt=np.clip(.86+.26*nap+.31*streak,.13,1.52)
    ds=distance(seams)
    dg=distance(glass)
    broad=_bell(ds/.039)
    rolled=_bell(ds/.009)
    press=_bell((dg-.024)/.031)
    # Narrow seat, burnished run just outside it and a soft shadow of the
    # clamping strip. Short discontinuities in the varnish along the rail.
    height-=.00015*rolled+.00024*broad+.00022*press
    paint-=dirt*(.25*rolled+.046*broad+.108*_bell(dg/.026)+.023*press)
    paint+=.084*_bell((ds-.013)/.005)*(.85+.23*nap)
    width+=dirt*(.057*rolled+.034*press)-.019*_bell((ds-.022)/.009)
    # The moving shield is dressed separately. Fill up to the actual
    # curved track on each scan line, closing at the out-of-frame crown.
    if track:
        if track[0][0]>track[-1][0]:
            track=track[::-1]
        corners=track+[(track[-1][0],1.2),(_X0-.3,1.2),track[0]]
        inside=np.zeros(shape,dtype=bool)
        for (u,v),(a,b) in zip(corners,corners[1:]):
            if abs(b-v)<1.e-7:
                continue
            j0,j1=np.searchsorted(z[:,0],sorted((v,b)))
            if j1>j0:
                inside[j0:j1]^=x < u+(a-u)*(z[j0:j1]-v)/(b-v)
        paint-=inside*(.092+.011*nap)
        width+=inside*(.025+.007*nap)
        rub=_bell((ds-.023)/.012)*inside
        paint+=rub*(.075+.022*streak)
        width-=.036*rub
    # The cheek strake and the cap that lies inside the moving shield.
    ledge=_bell((z+.30-.014*(x-6))/.042)*_soft((x-5.84)/.36)*_soft((7.97-x)/.073)
    paint-=.104*ledge*dirt
    width+=.045*ledge
    cap=np.hypot(x-6.008,(z-.263)*1.1)
    paint-=.103*_bell((cap-.045)/.004)*dirt+.079*_bell(cap/.054)
    # The fasteners are set into paint. A few have been disturbed and
    # show slight polished fans aft of the countersink.
    for u,v in heads:
        q=patch(u+.072,v,.123,.041)
        px,pz=grid(q)
        a,b=px-u,pz-v
        r=np.hypot(a,b)
        dose=rng.uniform(.41,1.37)
        halo=_bell(r/.010)*dose
        lip=_bell((r-.009)/.0037)
        height[q]-=.00013*halo
        paint[q]+=(-.146*halo+.067*lip)*dirt[q]
        width[q]+=.062*halo
        if rng.random()<.16:
            tail=_soft(a/.009)*_bell(a/rng.uniform(.036,.097))*_bell((b-.021*a)/.0037)
            paint[q]-=.151*tail*dirt[q]
            width[q]-=.013*tail

    rag=_rag()
    # Mostly clean lacquer. The cloth turns as it passes round each light.
    for u,v,a,b,angle,k in ((6.51,.116,.31,.093,-.08,.165),
              (7.125,.110,.234,.083,.22,.137),(6.12,.294,.215,.172,-.42,.106),
              (6.68,.66,.417,.128,.22,.119),(5.61,.24,.31,.14,-.07,.090),
              (7.63,.032,.42,.194,-.048,.068),(8.07,.45,.15,.44,.02,.065)):
        q=patch(u,v,2.5*a,2.5*b)
        px,pz=grid(q)
        t=px-u
        h=pz-v-angle*t+.28*t*t
        r=rag(h/.54+u,t/.72+v)-.37
        wipe=_bell(t/a)*_bell(h/b)
        paint[q]-=k*wipe*(1.21*r+.17)
        width[q]+=k*wipe*(.57*r+.12)
    width+=.0035*streak+.003*nap
    # Gradients from centre samples at native resolution, before feathering.
    dz,dx=np.gradient(height,1./_PPM)
    gate=(_soft((x-_X0)/.44)*_soft((9.24-x)/.72)
          *_soft((z-_Z0)/.32)*_soft((1.116-z)/.26))
    return _pack('Port skin • tension and finish',
                 (_MID-dx*gate/.047,_MID-dz*gate/.047,_MID+paint*gate/.98,_MID+width*gate/.28))


def _forebody(g):
    if not g.p or not g.p.inputs['Base Color'].is_linked:
        return False
    im=_forebody_chart()
    xyz=g.node('TexCoord').outputs['Object']
    x,y,z=g.split(xyz)
    u=g.op('MULTIPLY_ADD',x,_PPM/_W,-_X0*_PPM/_W)
    v=g.op('MULTIPLY_ADD',z,_PPM/_H,-_Z0*_PPM/_H)
    uv=g.node('CombineXYZ')
    g.put(uv.inputs[0],u)
    g.put(uv.inputs[1],v)
    rx,rz,paint,abrasion=g.image(im,uv.outputs[0])
    port=g.interval(y,-.14,-.63,0.,1.,'Port shoulder')
    slope=g.node('CombineXYZ')
    for i,a in ((0,rx),(2,rz)):
        g.put(slope.inputs[i],g.offset(a,.070))
    g.normal(g.vec('SCALE',slope.outputs[0],port))
    d=g.op('MULTIPLY',port,g.offset(paint,.98))
    coat=g.p.inputs['Base Color']
    tint=g.vec('ADD',(1.,1.,1.),g.vec('SCALE',(.76,1.01,1.31),d))
    g.put(coat,g.vec('MULTIPLY',g.read(coat),tint,'Paint around joints'))
    w=g.p.inputs['Coat Roughness']
    value=g.op('MULTIPLY_ADD',port,g.offset(abrasion,.28),g.read(w))
    g.put(w,g.op('MAXIMUM',value,g.op('MINIMUM',.036,g.read(w))))
    return True


def _sleeve_chart():
    """Unrolled lower body, in metres along the axis and round the keel.
    Registered to the closed doors, fasteners and slots.
    R holds retained paint, G sheen, B reflected contrast, A warm wear.
    """
    import shared
    rng=np.random.default_rng(376411)
    w,h=2560,576
    x=9.+(np.arange(w,dtype='f')[None,:]+.5)/64.
    q=(np.arange(h,dtype='f')[:,None]+.5)/64.-4.5
    s=np.abs(q)
    shape=h,w
    grit=_field(rng,shape,16.,2.6)
    hand=_field(rng,shape,35.,12.)
    low=_field(rng,shape,53.,41.)
    use=np.clip(.80+.19*grit+.22*hand,.17,1.36)
    frames=[]
    for ob in bpy.context.scene.objects:
        if ob.type=='CURVE' and re.search(r'\.frame\b',ob.name,re.I):
            for spline in ob.data.splines:
                if len(spline.points)>8:
                    t=spline.points[0].co.x
                    if 10.8<t<49. and abs(spline.points[5].co.x-t)<.001:
                        frames.append(t)
    frames=sorted(set(frames))
    bay=np.searchsorted(frames,x)
    panels=rng.uniform(-.057,.052,(len(frames)+1,6)).astype('f')
    seams=np.zeros((1,w),'f')
    for station in frames:
        seams+=_bell((x-station)/.028)+.127*_bell((x-station)/.104)
    # Soft vertical pulls between the actual window stations. Break the
    # repetition in both directions as the survey passes the wing root.
    pitch=shared.WINDOW_X[2]-shared.WINDOW_X[1]
    u=(x-shared.WINDOW_X[1])/pitch
    pull=_bell((u-np.floor(u)-.5)/.11)*_bell((s-2.14)/1.18)
    skin=panels[bay,np.searchsorted([-.96,.96],q)+3*(s>2.58)]
    broad=.047*low+.035*hand+.021*grit
    crown=_soft((s-2.3)/1.32)
    # Underside seams end at the nose wheel well. No continuous dark line.
    joint=_bell((s-.96)/.027)*_soft((x-12.81)/.045)*_soft((45.75-x)/.09)
    loss=(.139*seams+.175*joint+.060*pull)*use
    # A few darker traces of lubricant behind latches and the grille.
    stains=np.zeros(shape,'f')
    for side in (-1.,1.):
        holes=[(a,.329 if a<23. else .704) for a in
               (21.87,22.92,28.84,29.42,32.76,38.51,40.64,43.78)]
        for a,b in holes+[(33.63,.793),(33.61,.675),(36.69,.772),(36.69,.183)]:
            length=rng.uniform(.24,1.5)
            column=slice(*np.searchsorted(x[0],(a-.22,a+length*2.23)))
            row=slice(*np.searchsorted(q[:,0],(side*b-.37,side*b+.37)))
            t=(x[:,column]-a)/length
            v=q[row]-side*b
            y=v+rng.uniform(-.076,.076)*t
            flow=_soft(t*17.)*_bell(t)*_bell(y/(.022+.023*np.maximum(t,0.)))
            stains[row,column]+=rng.uniform(.12,.39)*flow+.112*_bell(v/.066)*_bell(t*length/.11)
    oil=stains*use
    change=skin+broad+.035*crown-loss-oil
    rough=.046*hand+.013*grit+.45*loss+.13*oil
    contrast=.146*low+.113*hand+.095*grit-1.33*loss-1.04*oil
    warm=oil+.58*loss
    gate=_soft((x-11.84)/.55)*_soft((48.91-x)/2.7)*_soft((4.34-s)/.52)
    # The loading along a frame stops at the doors. Leave the existing
    # latch, gasket and door returns to their own materials.
    for a,b,dx,dy in ((12.04,.27,.645,.67),(26.56,.16,.56,.695),
                     (46.33,0.,.515,.46),(35.45,.514,1.245,.447),
                     (35.45,-.514,1.245,.447)):
        inside=_soft((dx+.08-np.abs(x-a))/.11)*_soft((dy+.075-np.abs(q-b))/.094)
        gate*=1.-inside
    return _pack('Pressure shell',(_MID+change*gate*.78,_MID+rough*gate*1.45,
                         _MID+contrast*gate*.48,_MID+warm*gate))


def _sleeves(g):
    # Use the assembled girth attribute. Frames on the closed top of
    # the tube interpolate across its wrap, so exclude the very top.
    at=next((n for n in g.tree.nodes if n.type=='ATTRIBUTE' and
             n.attribute_name.lower().endswith('girth')),None)
    if not at or not g.p or not g.p.inputs['Emission Color'].is_linked:
        return False
    im=_sleeve_chart()
    x,_,z=g.split(g.node('TexCoord').outputs['Object'])
    gate=g.interval(z,1.24,1.38,1.,0.)
    uv=g.node('CombineXYZ')
    g.put(uv.inputs[0],g.op('MULTIPLY_ADD',x,.025,-.225))
    g.put(uv.inputs[1],g.op('MULTIPLY_ADD',at.outputs['Fac'],1./9.,.5))
    p,w,polish,oil=g.image(im,uv.outputs[0])
    tint=g.vec('SCALE',(.16,.045,-.22),g.offset(oil,1.))
    gain=g.vec('SCALE',(1.,1.,1.),g.offset(p,1.28))
    rgb=g.vec('ADD',(1.,1.,1.),g.vec('SCALE',g.vec('ADD',gain,tint),gate))
    c=g.p.inputs['Base Color']
    g.put(c,g.vec('MULTIPLY',g.read(c),rgb,'Pressure bays'))
    a=g.p.inputs['Coat Roughness']
    old=g.read(a)
    val=g.op('MULTIPLY_ADD',gate,g.offset(w,.61),old)
    g.put(a,g.op('MAXIMUM',g.op('MINIMUM',old,.042),val))
    scale=g.op('MULTIPLY_ADD',gate,g.offset(polish,1.56),1.)
    g.scale_rgb(g.p.inputs['Emission Color'],scale,'Return on polished sheets')
    return True


def _cabin(g):
    attr={n.attribute_name.lower().split('_')[-1]:n.outputs['Vector']
          for n in g.tree.nodes if n.type=='ATTRIBUTE'}
    if not g.p or not {'pane','liner'}<=attr.keys() or not g.p.inputs['Emission Color'].is_linked:
        return False
    _,v,clear=g.split(attr['pane'])
    _,_,open_sky=g.split(attr['liner'])
    # The lower part of each little pressure window is bowed out towards
    # the blue sky. Use its fitted angle and respect the liner and blinds.
    clean=g.interval(clear,.23,.85,.26,1.)
    tilt=g.interval(open_sky,.19,.8,.45,1.61)
    turn=g.interval(v,.53,-.42,.11,1.48)
    gain=g.op('MULTIPLY_ADD',g.op('MULTIPLY',clean,tilt),turn,.96)
    g.scale_rgb(g.p.inputs['Emission Color'],gain,'Air in the inner panes')
    return True


def _wing_chart():
    """Lower skins of both wings and the broad back of the starboard one.
    About two texels per pixel on the 830 mm. In S1 this supplies only
    long-period error in the reflection and the variation from panel to
    panel. FOIL still supplies the high frequencies and the keyed flex.
    """
    import shared
    rng = np.random.default_rng(376891)
    h,w=1664,2048
    x=15.+(np.arange(w,dtype='f')[None,:]+.5)/64
    y=(np.arange(h,dtype='f')[:,None]+.5)/64-13.
    s=np.abs(y)
    edge=np.array([shared._wing_le(float(t)) for t in s[:,0]],'f')[:,None]
    behind=x-edge
    # Portions cut on the same mill, some polished more recently than
    # others. Align the broken rows with the actual join and port stations.
    joins=[2.48,3.95,7.95,8.04,10.75]
    spars=[27.5,31.73,35.90,40.05,43.28,shared._WING_HINGE]
    ids=np.searchsorted(joins,s)+6*(y>0)
    bins=np.searchsorted(spars,x)
    patch=rng.uniform(-.074,.065,(12,7)).astype('f')[ids,bins]
    fixed=_soft((shared._WING_HINGE+.025-x)/.075)
    patch*=fixed
    nap=_field(rng,(h,w),86.,19.)
    rubbed=_field(rng,(h,w),33.,5.)+.6*_field(rng,(h,w),5.,8.)
    grain=_field(rng,(h,w),11.,2.6)
    tooth=np.clip(.93+.28*rubbed+.17*grain,.25,1.41)
    fret=_bell((behind-.574)/.074)
    for b in joins:
        fret+=_bell((s-b)/.057)*_soft((behind-.575)/.083)*fixed
    for b in (2.441,8.304,10.656):
        fret+=_bell((s-b)/.036)*(1.-fixed)
    for a in spars:
        fret+=_bell((x-a)/.037)*_soft((behind-.575)/.09)
    # The leading edge is wiped clean, with a roll into the satin rear
    # margin. Let abrasion along the seam grow where the flow impinges.
    lip=_bell((behind-.14)/.23)
    panel=(patch+.048*nap+.031*rubbed+.018*grain)*_soft((behind-.20)/.57)
    paint=.10*lip+panel-.144*tooth*fret
    width=.095*tooth*fret-.014*lip+.033*rubbed+.015*grain-.26*panel
    # Service on the removable outer covers leaves faint downstream tails.
    # No circular stamp outside the shared positions, including nacelle bays.
    for k in (-1.,1.):
        for station in (1.96,3.47,5.07,6.76,8.43,9.98):
            start=shared._wing_le(station)
            for j in range(25):
                a=20.30+.975*j
                if a>43.8 or a<start+1.1 or (4<station<7 and a>34):
                    continue
                b=k*station
                ux=slice(*np.searchsorted(x[0],(a-.29,a+1.42)))
                vy=slice(*np.searchsorted(y[:,0],(b-.31,b+.31)))
                q=np.s_[vy,ux]
                u=x[:,ux]-a
                v=y[vy,:]-b
                r=np.hypot(u,v)
                d=.110 if j%3 else .147
                join=_bell((r-d)/.033)
                cover=_soft((d-r)/.027)
                flow=_bell((u-.13)/rng.uniform(.24,.67))*_soft(u/.119)
                flow*=(rng.uniform(.22,1.) if j%3 else 1.22)
                smear=flow*_bell((v+rng.uniform(-.05,.06)*u-rng.uniform(-.083,.083))/.036)
                dent=rng.uniform(-.137,.067)
                patina=(.155*join+.117*smear)*tooth[q]*rng.uniform(.23,1.15)
                paint[q]+=dent*cover-patina
                width[q]+=.53*patina-.21*dent*cover
    # Tiny changes in reflected angle from stored stress, under 1 mm over
    # most of a half-metre bay. Protect the match point on the outer panel.
    h0=.00047*_field(rng,(h,w),19.1,28.4)+.00018*_field(rng,(h,w),9.7,8.6)
    h0-=.00021*fret
    sy,sx=np.gradient(h0,1./64)
    anchor=1.-.935*_bell((x-40.823)/.37)*_bell((y-8.416)/.33)
    fade=_soft((x-15)/.5)*_soft((47.-x)/.25)*_soft((13.-s)/.18)
    # The lower gear doors have an independent set of joins. No transfer
    # of the upper inspection rows through that bay.
    truck=_soft((x-33.52)/.21)*_soft((36.93-x)/.20)*_soft((4.22-s)/.21)
    falloff=fade*anchor*(1.-truck)
    return _pack('Delta • panel polish',(_MID-sx*falloff/.037,_MID-sy*falloff/.037,
                 _MID+paint*falloff*.85,_MID+width*falloff*1.76))


def _wing(g, chart, mode):
    import base
    camber=mode=='camber'
    if camber:
        em=next((n for n in g.tree.nodes if n.type=='EMISSION'),None)
        if not em:
            return False
    elif not g.p:
        return False
    origin=base.jet()
    coord=g.node('TexCoord',object=origin).outputs['Object']
    uv=g.vec('ADD',g.vec('MULTIPLY',coord,(1/32.,1/26.,0.)),(-15/32.,.5,0.))
    dx,dy,p,rough=g.image(chart,uv)
    if camber:
        # The same skins interrupt the warm and cool reflected banks.
        factor=g.offset(p,.91,1.)
        g.scale_rgb(em.inputs['Color'], factor, 'Skin in the reflected bank')
        return True
    starboard=mode=='upper'
    if starboard:
        # Preserve the calibrated centre and clarity of the thread. Let
        # the more worn inboard skin lose part of the reflected contrast.
        y=g.split(coord)[1]
        amount=g.interval(y,6.76,8.02,1.,.19,'Outside the walkway')
        dev=g.offset(p,1.23)
        gain=g.op('MULTIPLY_ADD',dev,amount,1.)
        width=g.op('MULTIPLY',g.offset(rough,.193),amount)
        s=g.node('CombineXYZ')
        for i,d in enumerate((dx,dy)):
            g.put(s.inputs[i],g.offset(d,.022))
        g.normal(s.outputs[0])
    else:
        # H01.white is used on several other parts. Gate to aircraft
        # coordinates under the tube and outside the wing root.
        _,y,z=g.split(coord)
        side=g.interval(g.op('ABSOLUTE',y),1.,1.47,0.,1.)
        mask=g.op('MULTIPLY',side,g.interval(z,-.1,-.34,0.,1.))
        gain=g.op('MULTIPLY_ADD',g.offset(p,1.02),mask,1.)
        width=g.op('MULTIPLY',g.offset(rough,.322),mask)
    g.scale_rgb(g.p.inputs['Base Color'],gain,'Wiped panels')
    w=g.p.inputs['Coat Roughness']
    g.put(w,g.op('MAXIMUM',g.op('MINIMUM',.036,g.read(w)),g.op('ADD',g.read(w),width)))
    return True


def _pods(g):
    """Differentiate the cooler inlet metal from the outer skirts, whose
    heat colour and roughness follow the runs of each hot trunk."""
    p=g.p
    if not p or not p.inputs['Emission Color'].is_linked:
        return False
    src=g.node('TexCoord').outputs['Object']
    x,y,_=g.split(src)
    # The reversed duct wall has its own exposure to the stream. Each
    # of the four trunks has an independent wear field in metres.
    s=g.op('ABSOLUTE',y)
    inner=g.op('ABSOLUTE',g.op('SUBTRACT',s,4.90))
    outer=g.op('ABSOLUTE',g.op('SUBTRACT',s,6.30))
    radial=g.op('MINIMUM',inner,outer)
    shoulder=g.interval(radial,.37,.67,0.,1.,'Polished shoulders')
    oxide=g.noise(src,(.62,5.5,3.),2.3,'Heat stain')
    bands=g.noise(src,(7.4,1.5,1.1),1.5,'Dressed joints')
    ramp=g.interval(x,39.47,45.37,0.,1.,'Exhaust end')
    t=g.op('MULTIPLY_ADD',oxide,.67,g.op('MULTIPLY',.33,bands))
    warm=g.op('MULTIPLY',ramp,g.interval(t,.33,.65,0.,1.))
    add=g.vec('SCALE',(.23,-.085,-.30),warm)
    tint=g.vec('ADD',(.97,1.03,1.13),add)
    # A thin cooler return on the shoulders. The bank still supplies the
    # changing light and different arrival times on the two sides.
    v=g.interval(bands,.32,.68,.91,1.11)
    gain=g.op('MULTIPLY',g.op('MULTIPLY_ADD',shoulder,.57,1.04),v)
    colour=p.inputs['Emission Color']
    rgb=g.vec('MULTIPLY',g.read(colour),tint)
    g.put(colour,g.vec('SCALE',rgb,gain,'Skirt reflection'))
    base=p.inputs['Base Color']
    g.put(base,g.vec('MULTIPLY',g.read(base),tint))
    w=p.inputs['Roughness']
    wear=g.op('MULTIPLY_ADD',shoulder,-.084,g.op('MULTIPLY',warm,.083))
    g.put(w,g.op('MAXIMUM',.17,g.op('ADD',g.read(w),wear)))
    return True


def _inlets(g):
    """The weathered front ramps are duller in the centre of the duct.
    Its lips are kept in the original dark surround."""
    if not g.p or not g.p.inputs['Emission Color'].is_linked:
        return False
    coord=g.node('TexCoord').outputs['Object']
    n=g.noise(coord,(2.1,8.5,3.9),2.,'Intake polish')
    d=g.interval(n,.26,.74,1.08,1.44)
    g.scale_rgb(g.p.inputs['Emission Color'],d,'Metal on the ramps')
    return True


def _sand(g):
    """Wind-sorted deposits have a different colour from the coarse gravel.
    Follow the builder's crest, scour and pan fields through the veil."""
    nodes=list(g.tree.nodes)
    def data(tag):
        return next((n.outputs['Vector'] for n in nodes if n.type=='ATTRIBUTE'
                      and n.attribute_name.lower().endswith(tag)),None)
    brink=data('brink')
    comb=data('comb')
    pigment=data('pigment')
    if brink is None or comb is None or pigment is None or not pigment.is_linked:
        return False
    inputs=[l.to_socket for l in pigment.links]
    bright,slope,scour=g.split(brink)
    pan=g.split(comb)[2]
    high=g.interval(g.op('MULTIPLY_ADD',.43,slope,bright),.075,.89,0.,1.)
    low=g.interval(scour,.09,.76,0.,1.)
    salts=g.interval(pan,.11,.82,0.,1.)
    # S2 looks over the near relief into the more distant mapped deposits.
    # Draw on their slopes too, ahead of the original soft albedo limit.
    field=next((n for n in nodes if n.type=='TEX_IMAGE' and n.image and
                re.search(r'far.*deposit|mineral.*fraction',n.image.name+' '+n.label,re.I)),None)
    if field:
        fresh,bare,pan=g.split(field.outputs[0])
        high=g.op('MAXIMUM',high,g.interval(fresh,.064,.69,0.,1.))
        low=g.op('MAXIMUM',low,g.interval(bare,.055,.82,0.,1.))
        salts=g.op('MAXIMUM',salts,g.interval(pan,.07,.79,0.,1.))
    tint=g.vec('ADD',(1.,1.,1.),g.vec('SCALE',(.31,.51,.67),high))
    tint=g.vec('ADD',tint,g.vec('SCALE',(-.47,-.41,-.34),low))
    tint=g.vec('ADD',tint,g.vec('SCALE',(.16,.37,.57),salts))
    rock=g.vec('MULTIPLY',pigment,tint,'Slopes under the veil')
    for socket in inputs:
        g.put(socket,rock)
    return True


def _dust(g):
    """Thin the dilute margins of the dust. Operate on the exponential
    optical depth so attenuation and in-scattering stay coupled."""
    nodes=list(g.tree.nodes)
    if not any(n.type=='BSDF_TRANSPARENT' for n in nodes):
        return False
    exps=[n for n in nodes if n.type=='MATH' and n.operation=='EXPONENT']
    if len(exps)!=1 or not exps[0].inputs[0].is_linked:
        return False
    s=exps[0].inputs[0]
    neg=g.read(s)
    # Retain the core of the current and the grazing fade. Do not move
    # the dust boundary or change the frame-based scattering curve.
    rate=g.interval(neg,-.10,-1.36,.62,1.01,'Suspension at the fringes')
    g.put(s,g.op('MULTIPLY',neg,rate))
    return True


def _identify(mat,obs):
    name=mat.name.lower()
    seen=' '.join(ob.name.lower() for ob in obs)
    if not mat.use_nodes or not mat.node_tree:
        return None
    nodes=list(mat.node_tree.nodes)
    if any(n.name.startswith('SF_') for n in nodes):
        return 'Previously treated materials'
    attrs={n.attribute_name.lower().split('_')[-1] for n in nodes if n.type=='ATTRIBUTE'}
    p=next((n for n in nodes if n.type=='BSDF_PRINCIPLED'),None)
    # Recognise local coordinates and shader structure as well as names.
    # A shared white still on the whole airframe must never qualify here.
    if len(obs)==1 and p and p.inputs['Base Color'].is_linked and (
          'girth' in attrs or (re.search(r'monocoque|fuselage',seen) and
            re.search(r'keel|hull|skin',name))):
        return 'Flight deck enamel'
    if p and {'pane','liner'}<=attrs:
        return 'Cabin glazing'
    if p and 'ogive' in seen and (name.startswith('foil_') or
            ('starboard' in seen and p.inputs['Coat Normal'].is_linked)):
        return 'Upper wing'
    if p and 'ogive' in seen and ('white' in name or 'enamel' in name):
        return 'Outer wings'
    if 'roll' in attrs and ('camber' in seen or 'reflected cloud' in name):
        if any(n.type=='TEX_IMAGE' and n.image for n in nodes):
            return 'Detailed bank in wing lacquer'
        return 'Bank in wing lacquer'
    if p and re.search(r'olympus|nacelle',seen) and re.search(r'heat[_ .](scorch|alloy|steel)',name):
        return 'Jetpipe skins'
    if p and re.search(r'olympus|nacelle',seen) and re.search(r'heat[_ .]seam',name):
        return 'Inlet ramps'
    if {'brink','comb','pigment'}<=attrs and any(n.type=='BSDF_DIFFUSE' for n in nodes):
        return 'Dunes and pans'
    if ('dust' in name or 'dust' in seen) and ('suspended' in seen or 'scatter' in name):
        return 'Dust margins'
    if name.startswith('glass_'):
        return 'Cockpit glass and fittings'
    if name.startswith('foil_'):
        return 'Access hardware and seams'
    if name.startswith('hull_'):
        return 'Hull trim, markings and fittings'
    if re.match(r'h\d+\.',name):
        return 'Existing airframe details'
    if re.match(r'(?:hair\.|hcone\.|hsun\.|life_|corona_|valley_|rim_)',name):
        return 'Sky, contact and optics'
    if re.match(r'(?:bank|silk|dunes|dust)_',name):
        return 'Existing atmospheric layers'
    return None


def apply():
    """Improve the materials of the set that is in the scene."""
    bymat=defaultdict(set)
    for ob in bpy.context.scene.objects:
        for slot in ob.material_slots:
            if slot.material:
                bymat[slot.material].add(ob)
    groups=defaultdict(list)
    for mat,obs in bymat.items():
        try:
            kind=_identify(mat,obs)
            groups[kind].append(mat)
            if kind=='Flight deck enamel':
                groups['Pressure shell'].append(mat)
        except Exception:
            groups[None].append(mat)
    unknown=set(groups.pop(None,[]))
    cache={}
    def delta(g,mode):
        if 'wing' not in cache:
            cache['wing']=_wing_chart()
        return _wing(g,cache['wing'],mode)
    work={'Flight deck enamel': _forebody,
          'Pressure shell':_sleeves, 'Cabin glazing':_cabin,
          'Jetpipe skins':_pods, 'Inlet ramps':_inlets,
          'Dunes and pans':_sand, 'Dust margins':_dust,
          'Upper wing': lambda g:delta(g,'upper'),
          'Outer wings': lambda g:delta(g,'lower'),
          'Bank in wing lacquer':lambda g:delta(g,'camber')}
    for kind,mats in groups.items():
        hits=set()
        for m in mats:
            try:
                if kind=='Outer wings':
                    # Isolate the common white enamel before touching it.
                    parts=[o for o in bymat[m] if re.search(r'\.(ogive|tip|elevon)',o.name,re.I)]
                    if parts and not m.node_tree.animation_data:
                        white=m.copy()
                        white.name='SF_Delta enamel'
                        if work[kind](_Finish(white)):
                            for ob in parts:
                                for slot in ob.material_slots:
                                    if slot.material==m:
                                        slot.material=white
                                hits.add(ob)
                        else:
                            unknown.add(m)
                    else:
                        unknown.add(m)
                elif kind not in work or work[kind](_Finish(m)):
                    hits.update(bymat[m])
                else:
                    unknown.add(m)
            except Exception as e:
                unknown.add(m)
                print('SF skipped',m.name,str(e))
        print('SF',kind, '•', len(hits), 'object' if len(hits)==1 else 'objects',
              '' if kind in work else '(preserved)')
    print('SF unrecognised materials •',', '.join(sorted(m.name for m in unknown)) or 'none')
