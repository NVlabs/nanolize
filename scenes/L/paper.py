"""Creased draughting stock, the same UVs at every shutter time."""
from shop import *
import drawing
def materials():
    im=generated(drawing.draw,'Observing windows')
    results=[]
    for face in ('recto','verso'):
        s=Surface(shared.finish('paper','L_'+face))
        meters=s.vec('MULTIPLY',s.uv,(.488,.322,1))
        grain=s.vec('MULTIPLY',meters,(4.1,4.1,1))
        fibres=s.tex(assets.image(assets.path('acg_paper001','color'),'sRGB'),grain)
        relief=s.tex(assets.image(assets.path('acg_paper001','disp'),'Non-Color'),grain)
        husk=s.noise(meters,2500,2.6)
        fleck=s.noise(meters,5150,2)
        soft=s.noise(meters,34,5)
        pulp=s.mix(1,shared._linear('#f1e6c9'),fibres,'MULTIPLY')
        pulp=s.mix(1,pulp,s.remap(soft,.20,.78,.77,1.094),'MULTIPLY')
        pulp=s.mix(1,pulp,s.remap(fleck,.20,.80,.77,1.16),'MULTIPLY')
        norm=s.bump(relief,.136,.47)
        norm=s.bump(husk,.044,.44,norm)
        if face=='recto':
            wobble=s.vec('SUBTRACT',s.noise(meters,2990,2.5,color=True),(.5,.5,.5))
            wobble=s.vec('MULTIPLY',wobble,(.00069,.00104,0))
            cap=s.vec('ADD',s.uv,wobble)
            pigment=s.tex(im,cap)
            # Bare ends of fibres and pits under an imperfect load of ink.
            pits=s.remap(fleck,.6,.814,0,.49)
            pigment=s.mix(pits,pigment,(1,1,1,1))
            pigment=s.mix(.005,pigment,(.9,.88,.81,1))
            pulp=s.mix(1,pulp,pigment,'MULTIPLY')
            norm=s.bump(pigment,.013,.33,norm)
        results.append(s.finish(Base_Color=pulp,Normal=norm,Roughness=.73,Specular_IOR_Level=.19))
    return results
def stock_level(u,v):
    # Under the stationary pencil. The breeze reaches only the far edge of the sheet.
    a,b=(u+244)*2,(v+158)*2
    i,j=int(a),int(b)
    return sum(levels[j+k,i+l]*(1-abs(b-j-k))*(1-abs(a-i-l)) for k in (0,1) for l in (0,1))

def form():
    global levels
    # Actual folded geometry. Flatten each of the ridges at the two contact lines.
    x,y=np.meshgrid(np.linspace(-244,244,977),np.linspace(-158,164,645))
    rng=np.random.default_rng(712)
    def smooth(u):
        u=np.clip(u,0,1)
        return u*u*(3-2*u)
    def g(u):return np.exp(-np.minimum(110,u**2))
    def nl(u,span):
        v=np.arange(-300,300+span,span)
        return np.interp(u,v,rng.standard_normal(len(v)))
    def wander(u):
        return .91*nl(u,47)+.29*nl(u,11)+.115*nl(u,2.47)
    def fold(q,u,sd):
        d=q-wander(u)
        w=np.clip(1.12+.31*nl(u,28)+.091*nl(u,5),.72,2.34)
        phase=nl(u,38)
        split=d-sd*(2.38+4.14*phase+.72*nl(u,12.3))
        core=.56*np.exp(-np.abs(d/w))+.19*g(d/4.11)+.62*g(d/16)
        twin=.31*g(split/1.19)*smooth(1.35*phase+.46)
        twin+=.21*g((split+sd*(1.24+2.52*nl(u,24)))/.67)*smooth(.41-1.5*phase)
        twin+=.17*g((d+sd*(5.92+3.33*nl(u,27)))/1.72)*smooth(1.37*phase+.15)
        core+=.136*g(d/.61)*nl(u,3)
        return (core+twin)*np.clip(.78+.25*nl(u,38)+.11*nl(u,8.5),.24,1.33)
    z=fold(x+94-.016*y,y,1)*(.86-.48*g((y-112)/29))+fold(x-72+.019*y,y,-1)*.74
    z+=.59*fold(y+32-.006*x,x,1)
    z+=.58*fold(y-78+.019*x,x,-1)*smooth((abs(x)-26)/145)
    # Short, asymmetric wrinkles off the fold crossings rather than a sinusoidal curl
    for cx,cy,a,w,length,h in [(-94,79,-.55,1.46,26,.37),(-94,-32,1.12,1.37,18,.26),
           (72,-32,-.76,1.72,22,.29),(74,-29,-.49,1.15,19,.22),
           (183,155,-.87,3.39,29,.54),(207,127,-.92,2.45,27,.69),
           (-211,-151,.82,2.5,33,.57),(238,-126,-1.05,1.69,29,.44),
           (-22,151,1.03,1.66,16,.36),(168,-148,.4,1.61,18,.23)]:
        u=(x-cx)*np.cos(a)+(y-cy)*np.sin(a)
        d=(x-cx)*np.sin(a)-(y-cy)*np.cos(a)
        z+=h*g(u/length)*g((d+.0038*u*u+.27*nl(u,7.5))/w)
    z+=.117*(.71+nl(x+.27*y,26)*nl(y-.13*x,21))
    z+=.11*(1+np.sin(.043*x+.69*np.sin(y*.087))*np.sin(.041*y+.4*np.cos(.11*x)))
    z+=.039*np.sin(.22*x+.27*y)*np.cos(.092*x+.08*y)
    # Local compression from the two legs of a removed paper clip.
    dx=x+27+(y-164)*.104
    dy=y-144
    d1=np.where(dy<0,abs(np.hypot(dx,dy)-4.81),abs(abs(dx)-4.81))
    d2=np.where(dy<1,abs(np.hypot(dx+.41,dy-1)-3.12),abs(abs(dx+.41)-3.12))
    dent=np.minimum(d1,d2)
    z+=.47*g(dx/8)*smooth((dy+11)/9)+.087*g(dent/1.27)-.231*g(dent/.52)
    edge=g((x-244)/16)
    z+=edge*(1.36+.54*nl(y,33))+g((y-164)/19)*(1.21+.52*nl(x,27))
    z+=g((y+158)/18)*(1.19+.51*nl(x,39))
    z+=g((x+244)/13)*.84
    rule=smooth((abs(x+210.7+.096*y)-15)/14)
    pencil=(1-smooth((abs(y+134+.081*(x-14))-5)/14))*smooth((x-9)/21)*smooth((205-x)/12)
    title=smooth((abs(y+108)-15)/24)
    z=.215+np.maximum(0,z)*rule*(1-pencil)*(.15+.85*title)
    levels=z
    # uneven cut edges
    xx=x+smooth((abs(x)-242)/2)*(.07*nl(y,2.3)+.04*nl(y,.5))
    yy=y+(smooth((y-162)/2)+smooth((-156-y)/2))*(.09*nl(x,4)+.036*nl(x,.5))
    # diagonal fold. Roll the sheet through a circular tangent with a straight return.
    a,b=.766,.643
    d=(xx-244)*a+(yy-164)*b+41.7
    d=np.maximum(0,d)
    R=1.32+.22*np.sin((xx-218)/11)+.074*np.cos(yy/7)
    def bend(deg):
        t=np.minimum(d/R,np.deg2rad(deg))
        q=d-R*t
        # Beyond the crease a slack corner keeps a slight transverse curl.
        k=(.0053+.0012*np.cos((xx+yy)/12))
        long=(np.sin(t+k*q)-np.sin(t))/k
        high=(np.cos(t)-np.cos(t+k*q))/k
        return R*np.sin(t)+long-d,R*(1-np.cos(t))+high
    off,up=bend(173)
    pos=np.stack((xx+off*a,yy+off*b,z+up),axis=-1)
    v=np.arange(x.size,dtype=np.int32).reshape(x.shape)[:-1,:-1].ravel()
    f=np.stack((v,v+1,v+x.shape[1]+1,v+x.shape[1]),axis=1)
    face,reverse=materials()
    o=mesh('L_Sheet • section and plan | reconstruction',pos,f,face,True,np.stack([x/488+.5,(y+158)/322],axis=-1))
    o.data.materials.append(reverse)
    o.shape_key_add(name='Rest')
    def key(name,displacement,curve):
        k=o.shape_key_add(name=name,from_mix=False)
        k.data.foreach_set('co',np.float32((pos+displacement)*.001).ravel())
        for t,v in curve:
            k.value=v
            k.keyframe_insert(data_path='value',frame=t)
    dx,dz=bend(150)
    key('Backfold catches the wind',np.stack(((dx-off)*a,(dx-off)*b,dz-up),axis=-1),[(1,0),(20,.04),(31,.19),(37,.72),(43,1),(50,.87),(58,.64),(68,0),(73,.055),(81,.01),(112,0)])
    for n,center,shift in [(0,147,0),(1,40,9)]:
        free=g((y-165)/32)*g((x-center)/95)*rule
        key('Unpinned edge %d'%n,np.stack((x*0,-.28*free,(3.15-n)*free),axis=-1),[(1,.03),(22+shift,.1),(37+shift,1),(53+shift,.58),(62+shift,.03),(92,.07),(112,.03)])
    solid=o.modifiers.new('Stock • 0.18 mm','SOLIDIFY')
    solid.thickness=.00018
    solid.offset=-1
    solid.material_offset=1
    solid.material_offset_rim=1
    return o
