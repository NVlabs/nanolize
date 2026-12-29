"""Gando at first light. Adjacent sheets of enamelled alloy, the second
observing station and the dry residue shared by the ground kit.

Maps of wear are drawn once, in metres in the builders' own coordinate systems.
All the rest is ordinary material nodes. No runtime dependencies.
"""
from collections import defaultdict
from math import sin, cos
import re

import bpy
import numpy as np
import shared


class Finish:
    """Insert small layers after the existing textures and before the BSDF.
    Save the connections until the new nodes are ready. Leave animations,
    labels and existing nodes intact, including the optical wipe."""
    def __init__(self, m, bs, title):
        self.t = m.node_tree
        self.bs = bs
        self.changes = {}
        self.frame = self.t.nodes.new('NodeFrame')
        self.frame.name = 'Gando finish'
        self.frame.label = title
        self.frame.location = (bs.location.x - 1900,
                               min(n.location.y for n in self.t.nodes) - 580)
        self.rows = defaultdict(int)
        self.depth = {}
        self.coords = None

    def put(self, socket, val):
        if isinstance(val, bpy.types.NodeSocket):
            self.t.links.new(val, socket)
        else:
            socket.default_value = val

    def node(self, kind, *args, label='', **kw):
        n = self.t.nodes.new('ShaderNode'+kind)
        n.parent = self.frame
        column = 1 + max((self.depth.get(v.node,-1) for v in args
                          if isinstance(v,bpy.types.NodeSocket)), default=-1)
        self.depth[n] = column
        n.location = (225*column,-self.rows[column])
        self.rows[column] += 490 if kind in ('TexNoise','TexImage','MapRange') else 305
        n.label = label
        for k,v in kw.items():
            setattr(n,k,v)
        for i,v in enumerate(args):
            if v is not None:
                self.put(n.inputs[i],v)
        return n

    def get(self,k):
        if k in self.changes:
            return self.changes[k]
        i=self.bs.inputs[k]
        if i.is_linked:
            return i.links[0].from_socket
        if i.type in ('RGBA','VECTOR'):
            return tuple(i.default_value)
        return i.default_value

    def set(self,k,v):
        if self.bs.inputs.get(k) is not None:
            self.changes[k]=v

    def commit(self):
        for k,v in self.changes.items():
            i=self.bs.inputs[k]
            if not i.is_linked or isinstance(v,bpy.types.NodeSocket):
                self.put(i,v)

    def co(self):
        if self.coords is None:
            self.coords=self.node('TexCoord').outputs['Object']
        return self.coords

    def v(self,op,*args):
        return self.node('VectorMath',*args,operation=op).outputs[0]

    def math(self,op,*args):
        return self.node('Math',*args,operation=op).outputs[0]

    def mad(self,x,gain,bias,clamp=False):
        return self.node('Math',x,gain,bias,operation='MULTIPLY_ADD',use_clamp=clamp).outputs[0]

    def ramp(self,x,x1,x2,y1=0.,y2=1.):
        return self.node('MapRange',x,x1,x2,y1,y2,interpolation_type='SMOOTHSTEP').outputs[0]

    def noise(self,vec,f,d=2.,tag=''):
        n=self.node('TexNoise',vec,label=tag)
        n.inputs['Scale'].default_value=f
        n.inputs['Detail'].default_value=d
        return n.outputs[0]

    def tint(self,gain):
        self.set('Base Color',self.node('MixRGB',1.,self.get('Base Color'),gain,
                                        blend_type='MULTIPLY').outputs[0])

    def mix(self,amount,color):
        self.set('Base Color',self.node('MixRGB',amount,self.get('Base Color'),color).outputs[0])

    def image(self,img,vec,ext='EXTEND'):
        return self.node('TexImage',vec,image=img,extension=ext,label=img.name).outputs[0]

    def relief(self,field,dist,coat=False):
        n=self.node('Bump',1.,dist)
        self.put(n.inputs['Height'],field)
        if self.bs.inputs['Normal'].is_linked or 'Normal' in self.changes:
            self.put(n.inputs['Normal'],self.get('Normal'))
        n.location.x=field.node.location.x+225
        n.location.y=field.node.location.y-380
        self.set('Normal',n.outputs[0])
        if coat:
            self.set('Coat Normal',n.outputs[0])


def satin(x):
    q=np.clip(x,0.,1.)
    return q*q*(3.-2.*q)


def bell(x):
    return np.exp(-x*x)


def image_data(name, planes):
    """Compact byte maps, all data even where used to modulate paint colour."""
    h,w=planes[0].shape
    img=bpy.data.images.new('Finish · '+name,width=w,height=h,alpha=False,float_buffer=False)
    img.colorspace_settings.name='Non-Color'
    pixels=np.ones((h,w,4),np.float32)
    for i,p in enumerate(planes):
        pixels[:,:,i]=np.clip(p,0,1)
    img.pixels.foreach_set(pixels.ravel())
    img.update()
    img.pack()
    return img


def flecks(rng,w,h,wx,wy):
    """Smooth random field with a measured patch size in pixels."""
    a=rng.standard_normal((int(h/wy)+3,int(w/wx)+3),dtype=np.float32)
    u=np.arange(w,dtype=np.float32)/wx
    v=np.arange(h,dtype=np.float32)/wy
    i,j=u.astype(np.int32),v.astype(np.int32)
    u=satin(u-i.astype(np.float32))
    v=satin(v-j.astype(np.float32))[:,None]
    a=a[:,i]*(1-u)+a[:,i+1]*u
    return a[j]*(1-v)+a[j+1]*v


class Atlas:
    """Rail and sheet information, low frequency colour, gloss and profile.
    Red: reflected value shift. Green: roughness. Blue: shading relief."""
    def __init__(self,bounds,size,seed):
        self.left,self.bottom,self.width,self.height=bounds
        self.w,self.h=size
        self.rng=np.random.default_rng(seed)
        self.x=self.left+(np.arange(self.w,dtype='f')+.5)*self.width/self.w
        self.y=self.bottom+(np.arange(self.h,dtype='f')+.5)*self.height/self.h
        self.value=np.zeros((self.h,self.w),'f')
        self.dull=self.value.copy()
        self.press=self.value.copy()

    def spread(self,u,v):
        return flecks(self.rng,self.w,self.h,u*self.w/self.width,v*self.h/self.height)

    def area(self,x,y,a,b):
        i,j=np.searchsorted(self.x,[x-a,x+a])
        k,l=np.searchsorted(self.y,[y-b,y+b])
        return (slice(k,l),slice(i,j)),self.x[None,i:j]-x,self.y[k:l,None]-y

    def joint(self,where,along=False):
        # A darker, slightly porous margin by the filler on one side,
        # a very narrow burnished land, sealing the paint, on the other.
        scale=self.rng.uniform(.55,1.05)
        if along:
            q,_,d=self.area(self.left+self.width*.5,where,self.width,.22)
        else:
            q,d,_=self.area(where,self.bottom+self.height*.5,.22,self.height)
        p=bell((d-.013)/.029)
        coat=bell((d+.024)/.015)
        self.value[q]+=scale*(.04*coat-.074*p-.033*bell((d-.020)/.081))
        self.dull[q]+=scale*(.058*p-.060*coat)
        self.press[q]-=scale*(.52*bell(d/.026)+.28*bell((d-.016)/.086))

    def stain(self,x,y,a,b,r,depth,gloss=.0):
        # Elliptical hand and runoff traces, bounded to a small rectangle.
        ca,sa=cos(r),sin(r)
        q,u,v=self.area(x,y,3*(abs(a*ca)+abs(b*sa)),3*(abs(b*ca)+abs(a*sa)))
        weight=bell((u*ca+v*sa)/a)*bell((v*ca-u*sa)/b)
        self.value[q]-=depth*weight
        self.dull[q]+=gloss*weight

    def make(self,title):
        # Fade to the unaltered shader at the map boundary.
        fade=satin(np.minimum(self.x-self.left,self.left+self.width-self.x)/.34)[None,:]*satin(
            np.minimum(self.y-self.bottom,self.bottom+self.height-self.y)/.23)[:,None]
        return image_data(title,(.5+1.35*fade*self.value,
                                 .5+2.0*fade*self.dull,
                                 .5+.55*fade*self.press))


BARREL=(-.5,-4.53,48.,6.48)
WING=(28.,1.17,17.,6.0)


def barrel():
    a=Atlas(BARREL,(6400,864),3761)
    x=a.x[None,:]
    y=a.y[:,None]
    # Measured at the seams in shared's parked loft. Newer radome,
    # replaced bay aft of the wing and a slightly warmer door section.
    joins=(2.115,5.502,8.02,10.97,12.375,15.58,18.78,22.,25.19,
           28.39,31.58,34.79,37.98,41.18,44.38,46.51)
    values=(.019,-.044,-.016,.022,-.049,.007,-.032,.036,-.013,
            -.021,.018,-.045,.019,-.018,.032,-.026,.019)
    gloss=(.046,-.018,.017,-.023,.02,-.02,.018,-.017,.02,
           -.006,.017,.004,-.028,.02,-.006,-.021,.019)
    for k,s in enumerate(joins):
        if k:
            a.joint(s)
            w=satin((x-s+.012)/.024)
        else:
            # At five degrees the upper edge is forward of the keel.
            # Let the real seam resolve through a feathered veil of dope.
            w=satin((x-s+.098)/.196)
        a.value+=(values[k+1]-values[k])*w
        a.dull+=(gloss[k+1]-gloss[k])*w
    a.value+=values[0]
    a.dull+=gloss[0]
    # Window drains and the shallow wash from the lower lip of the red band.
    for i,s in enumerate(shared.WINDOW_X):
        if i in shared.PLUGS or a.rng.random()>.54:
            continue
        h=a.rng.uniform(.12,.31)
        a.stain(s+.073,-2.22,.040,h,.13,.105,.033)
        a.stain(s+.066,-2.19,.008,h*.91,.16,.079,.023)
    # Below the three windows and at the spring catches. The low view sees
    # this in the blue return light. Do not wash over the cheek lettering.
    for s,t in ((5.745,-2.248),(6.336,-1.979),(7.038,-1.994),(7.91,-1.987),
                (11.92,-2.90),(11.08,-2.90),(3.346,-3.337),(5.53,-2.94)):
        a.stain(s,t-.15,.045,.183,.072,.124,.045)
        for j in range(4):
            a.stain(s+a.rng.normal(0,.028),t-a.rng.uniform(.05,.19),a.rng.uniform(.006,.011),
                    a.rng.uniform(.072,.18),.067,a.rng.uniform(.052,.185),.024)
    for s,t in ((7.63,-3.241),(9.57,-3.344),(10.70,-3.221),(11.47,-3.356),
                (4.658,-3.29),(2.373,-3.811),(11.49,-2.044)):
        a.stain(s,t,.166,.085,.12,.24,-.058)
        a.stain(s+.155,t-.018,.226,.019,-.035,.087,.045)
    a.stain(11.5,-2.97,.38,.067,-.016,.15,.066)
    # The strake shelters the paint, leaving a narrow dark return at
    # the root. Most of the oxide is washed towards the very tip.
    a.stain(7.24,-2.656,.644,.034,.036,.14,.041)
    a.stain(7.877,-2.696,.066,.11,.243,.16,.066)
    a.stain(7.932,-2.692,.014,.087,.243,.18,.047)
    # The pair of longitudinal laps exists only on the centre barrel.
    for t in (-.581,.581):
        seam=bell((y-t)/.043)*satin((x-29.)/2.)*satin((43.-x)/2.)
        a.value-=.051*seam
        a.dull+=.028*seam
        a.press-=.37*seam
    for s in shared.CROWN_X:
        a.stain(s,0,.205,.153,.25,.064,-.039)
        a.stain(s+.131,-.052,.132,.035,-.17,.04,.032)
    for s in (39.13,40.19):
        a.stain(s,-.019,.22,.194,-.04,.14,.052)
    # Rolled sheet ripple, weak vertical washing over the sides, and
    # the much longer strokes of a rag towards the tail on top.
    wave=a.spread(.36,.19)
    broad=a.spread(.64,.43)
    rub=a.spread(.19,.027)
    wash=a.spread(.027,.28)
    side=satin((-y-.91)/1.20)
    crossed=(1.-side)*rub+side*wash
    grain=a.spread(.046,.045)
    small=a.spread(.014,.017)
    wear=np.clip(.84+.27*grain+.22*small,.18,1.57)
    a.value*=wear
    a.value+=.012*broad+.008*wave+.004*grain+.007*crossed
    a.dull+=.016*broad+.014*wave+.007*grain+.008*crossed
    a.press+=.20*wave+.038*grain
    return a.make('Pressure skin')


def wings():
    a=Atlas(WING,(3400,1200),3762)
    x,y=a.x[None,:],a.y[:,None]
    for s in (31.73,35.90,40.05,43.28):
        a.joint(s)
    for t in (2.48,3.95):
        a.joint(t,True)
    # Batches of white on the long sheets. Finish changes stop at the joints.
    for (l,r),cols in zip(((28,31.73),(31.73,35.90),(35.90,40.05),(40.05,43.28),(43.28,45)),
                         ((.02,-.015,.012),(-.048,.028,-.033),(.011,-.075,.019),
                          (-.054,.034,-.020),(-.042,-.026,.037))):
        for (b,t),tone in zip(((1.17,2.48),(2.48,3.95),(3.95,7.17)),cols):
            q=((x>=l)&(x<r)&(y>=b)&(y<t))
            a.value[q]+=tone
            a.dull[q]-=tone*.57
    for t in (1.96,3.47,5.07,6.76):
        first=shared._wing_le(t)+1.1
        for j in range(9,25):
            s=20.3+j*.975
            face=a.rng.uniform(-.044,.082)
            rub=a.rng.random()<.4
            if s<first or s>43.8:
                continue
            rad=.110 if j%3 else .147
            q,u,v=a.area(s,t,.26,.26)
            d=np.sqrt(u*u+v*v)-rad
            a.value[q]-=.102*bell(d/.027)+face*satin(-d/.013)
            a.dull[q]+=.058*bell(d/.033)
            a.press[q]-=.26*bell(d/.021)
            if rub:
                a.stain(s+.174,t-.72*rad,.176,.016,.016,.116,.021)
    # Rubber over the walk and the greasy edge around the test panels.
    for s,t in ((36.885,2.96),(37.046,2.94),(38.10,3.14),(38.45,3.67),(38.95,2.46),(38.21,1.97)):
        a.stain(s,t,.31,.30,.39,.056,.035)
        for j in range(7):
            a.stain(s+a.rng.normal(0,.13),t+a.rng.normal(0,.12),
                    a.rng.uniform(.024,.096),a.rng.uniform(.006,.026),
                    a.rng.uniform(-1.,1.),a.rng.uniform(.05,.18),-.047)
    wave=a.spread(.352,.22)
    pull=a.spread(.314,.038)
    fine=a.spread(.025,.029)
    a.value*=np.clip(.84+.29*fine+.22*pull,.06,1.47)
    a.value+=.021*wave+.012*pull+.008*fine
    a.dull+=.019*wave+.014*pull+.010*fine
    a.press+=.235*wave+.047*pull
    return a.make('Service walk')


def field(g,maps,wing):
    # Unwrap the parked tube with a single seam tucked under the keel.
    u,v,z=g.node('SeparateXYZ',g.co()).outputs
    if wing:
        bounds=WING
        across=g.math('ABSOLUTE',v)
        name,fn='wing',wings
    else:
        bounds=BARREL
        across=g.math('MULTIPLY',g.math('ARCTAN2',v,z),shared.DIAMETER*.5)
        name,fn='shell',barrel
    if name not in maps:
        maps[name]=fn()
    x,y,w,h=bounds
    uv=g.node('CombineXYZ',g.mad(u,1./w,-x/w),g.mad(across,1./h,-y/h)).outputs[0]
    return g.node('SeparateColor',g.image(maps[name],uv)).outputs[:3]


def paint(g,maps,k):
    wing=k=='wing'
    tone,wear,profile=field(g,maps,wing)
    g.tint(g.mad(tone,.664,.668))
    # Keep the base lobe safely on the satin side of the glossy transition.
    # Very sharp patches here break up the reflected sky into dashes.
    rough=g.mad(wear,.138,g.mad(g.get('Roughness'),1.,-.069))
    g.set('Roughness',g.math('MAXIMUM',.285,rough))
    g.set('Coat Roughness',g.math('MAXIMUM',.106,g.mad(wear,.176,
                                        g.mad(g.get('Coat Roughness'),.91,-.088))))
    if k=='shell':
        # Combine the large and small relief in one bump evaluation.
        try:
            trace=handprints(g,maps,k)
            profile=g.mad(trace,.000090/.00115,profile)
        except Exception as ex:
            print('SF skipped bezel margin',str(ex))
    g.relief(profile,.00122 if wing else .00115,True)


FIN=(40.,.55,16.,7.)


def rudder():
    """The two moving surfaces were sprayed separately. The hinge and
    stops are on the original fin in shared, including the shallow rake."""
    a=Atlas(FIN,(1024,448),63883)
    x,z=a.x[None,:],a.y[:,None]
    d=x-(52.054-.019*(z-5.))
    aft=satin(d/.016)
    lower=satin((3.973-z)/.021)
    upper=satin((z-6.194)/.025)
    wash=a.spread(.054,.391)
    speck=a.spread(.028,.036)
    a.value+=aft*(-.061+.099*lower+.09*upper)
    a.dull+=aft*(.035-.042*lower)
    a.value-=.152*bell((d-.027)/.061)-.056*bell((d+.069)/.039)
    a.dull+=.085*bell(d/.098)
    for b in (1.23,3.973,6.194):
        strip=aft*bell((z-b+.026)/.039)
        a.value-=.119*strip
        a.dull+=.056*strip
    for s,t in ((52.08,3.91),(52.04,6.16),(52.12,2.05),(51.012,1.91)):
        a.stain(s,t-.163,.028,.206,.061,.154,.038)
        a.stain(s-.082,t-.181,.055,.332,.096,.077,.048)
    a.value*=np.clip(.81+.15*wash+.29*speck,.19,1.35)
    a.value+=.014*wash
    return a.make('Hinge and leading edge')


def trim(g,maps,k):
    # Bring fin and leading edge closer to the crown response. Leave a
    # narrow silver return on the varnish, strongest right at the front.
    if 'tail' not in maps:
        maps['tail']=rudder()
    x0,z0,w,h=FIN
    x,_,z=g.node('SeparateXYZ',g.co()).outputs
    uv=g.node('CombineXYZ',g.mad(x,1./w,-x0/w),g.mad(z,1./h,-z0/h)).outputs[0]
    tone,smear,_=g.node('SeparateColor',g.image(maps['tail'],uv)).outputs[:3]
    v=g.v('MULTIPLY',g.co(),(1.72,3.5,4.1))
    wear=g.noise(v,1.,1.5,'Polish along chord')
    g.tint(g.mad(tone,.753,g.mad(wear,.153,.547)))
    g.set('Coat Roughness',g.mad(smear,.154,g.mad(wear,.059,.004 if k=='white' else .023)))
    if k=='white':
        g.set('Coat Weight',.425)
    g.set('Roughness',g.mad(wear,.022,.291))


# Small-scale residue around the five bezel seats. A separate map gives a
# 0.20 mm texel here without running a macro shader over the whole aeroplane.
PAD=.416


def partial_print(a,q,x,y,angle,source,centre,diameter):
    """A partial contact with the outside of a recently tightened rim.
    Sample one actual pad from a photograph, never the whole tiled set."""
    box,u,v=a.area(x,y,diameter,diameter)
    c,s=cos(angle),sin(angle)
    X=u*c-v*s
    Y=u*s+v*c
    iy=np.clip(((1-centre[1]+Y/.114)*source.shape[0]).astype(int),0,source.shape[0]-1)
    ix=np.clip(((centre[0]+X/.114)*source.shape[1]).astype(int),0,source.shape[1]-1)
    pad=source[iy,ix]
    distance=np.sqrt(X*X+.72*Y*Y)
    q[box]+=satin((diameter*.53-distance)/(.27*diameter))*pad


def workshop():
    a=Atlas((-.5*PAD,-.5*PAD,PAD,PAD),(2048,2048),63576)
    rng=a.rng
    d=shared.CLOVER_OFFSET
    r=shared.PORT_D[1]*.5+.009
    holes=((d,0,r),(0,d,r),(-d,0,r),(0,-d,r),(0,0,shared.CLOVER_CENTRE*.5+.003))
    dirt,scars,oil=a.value,a.dull,a.press
    # Compacted grit sits low in the bedding. The cloth takes most away
    # on the exposed side. At the back the wind leaves little loose runs.
    medium=a.spread(.0047,.0047)
    fine=a.spread(.00073,.00062)
    tooth=a.spread(.00029,.00026)
    for k,(x,y,rad) in enumerate(holes):
        q,u,v=a.area(x,y,rad+.024,rad+.024)
        radius=np.sqrt(u*u+v*v)
        off=radius-rad
        lee=satin((u/rad+.48)*.74)
        load=np.clip(.68+.38*medium[q]+.27*fine[q]+.57*tooth[q],0.,1.51)
        dirt[q]+=load*(.41*bell((off-.00016)/.00076)
                      +(.028+.11*lee)*bell((off-.0012)/.0037))
        # An occasional strand drags a trace of aluminium oxide past the
        # setting. One family of arcs is visible, the others nearly gone.
        theta=np.arctan2(v,u)
        for turn,thick,weight in ((-.69,.00043,.148),(-.55,.00018,.17),(-.43,.00026,.061)):
            phi=theta-(turn+(.0,.76,1.17,1.07,0.)[k])
            delta=off-.0048-.0038*(turn+.6)-.0035*phi-.00024*fine[q]
            dirt[q]+=weight*bell(delta/thick)*bell(phi/.368)*load
        for j in range((125,42,35,89,15)[k]):
            angle=rng.normal(-.35,.85)
            reach=rad+.0002+rng.exponential(.00325)
            if reach>rad+.02: continue
            a.stain(x+reach*cos(angle),y+reach*sin(angle),
                    rng.uniform(.00019,.00046),rng.uniform(.00012,.000318),
                    angle+.8,-rng.uniform(.19,.83))
    # Scattered dry flecks on the unworked side, interrupted faint scuffs
    # and a pair of pale tailing scratches from a slipped tool.
    for _ in range(138):
        x,y=rng.uniform(-.194,.194,2)
        if any((x-u)**2+(y-v)**2<(r+.007)**2 for u,v,r in holes): continue
        a.stain(x,y,rng.uniform(.00017,.00042),rng.uniform(.00012,.00024),
                rng.uniform(-.6,.61),-rng.uniform(.12,.56))
    for x,y,w,h,ang in ((.146,-.032,.009,.00021,-.81),
                        (.148,-.032,.005,.000125,-.802),
                        (.016,-.156,.007,.000245,.094),
                        (.152,.043,.007,.000144,.53),
                        (.089,-.102,.019,.000175,.685),
                        (-.128,-.065,.016,.000157,.275)):
        a.stain(x,y,w,h,ang,-.05,.58)
        a.stain(x,y-.00031,w,h*.87,ang,-.21)
    scars*=satin(.69+.31*medium+.19*fine+.15*tooth)
    try:
        import assets
        asset=assets.image(assets.path('acg_fingerprints009','opacity'),'Non-Color')
        w,h=asset.size
        data=np.empty(w*h*4,'f')
        asset.pixels.foreach_get(data)
        p=data.reshape((h,w,4))[:,:,0]
        partial_print(a,oil,.1479,-.0198,-.54,p,(.358,.601),.021)
        partial_print(a,oil,-.0669,-.0806,.431,p,(.155,.111),.019)
    except Exception as ex:
        print('SF partial print unavailable',str(ex))
    # Unhandled enamel retains the very fine spray of the original material.
    # A small change of sheen where the polisher reached the enamel too.
    oil+=.051*satin(-.21+.74*medium+.32*fine)
    return image_data('Dry margin',(dirt,scars,oil))


def handprints(g,maps,k):
    if 'contact' not in maps:
        maps['contact']=workshop()
    if k=='shell':
        co=g.co()
    else:
        co=g.node('TexCoord',object=maps['body']).outputs['Object']
    uv=g.v('MULTIPLY_ADD',co,(1./PAD,1./PAD,0.),
           (.5-shared.CROWN_X[1]/PAD,.5,0.))
    if k=='shell':
        height=g.node('SeparateXYZ',co).outputs[2]
        underside=g.math('LESS_THAN',height,.95)
        uv=g.v('ADD',uv,g.node('CombineXYZ',0.,g.math('MULTIPLY',underside,5.)).outputs[0])
    dirt,scars,oil=g.node('SeparateColor',g.image(maps['contact'],uv,'CLIP')).outputs[:3]
    if k=='shell':
        g.mix(g.mad(dirt,.68,g.math('MULTIPLY',oil,.187)),(.157,.125,.087,1.))
        g.mix(g.math('MULTIPLY',scars,.87),(.994,.975,.871,1.))
        g.set('Roughness',g.mad(dirt,.232,g.get('Roughness')))
        g.set('Coat Roughness',g.mad(oil,.235,g.mad(dirt,.152,g.get('Coat Roughness'))))
        return g.mad(scars,-.49,dirt)
    else:
        # Shadows of the same print on the metal. Photograph of cold oxide
        # at a much smaller scale than the arm producing the handling marks.
        import assets
        img=assets.image(assets.path('acg_metal063','rough'),'Non-Color')
        metal=g.image(img,g.v('MULTIPLY_ADD',co,(4.15,4.15,0.),(.29,.555,0.)),'REPEAT')
        wear=g.mad(metal,2.07,-.20,True)
        g.mix(g.mad(oil,.36,g.math('MULTIPLY',wear,.34)),(.176,.150,.117,1.))
        g.set('Roughness',g.mad(wear,.25,g.mad(oil,.183,g.mad(g.get('Roughness'),.93,-.037))))
        g.set('Metallic',g.mad(oil,-.265,g.get('Metallic')))


def aperture(g,maps,k):
    # The turned step just behind the front crystal faces the incident
    # light. Leave the actual warm bevel and the keyed glass face alone.
    if k=='stop':
        g.tint((1.34,1.37,1.39,1.))
        g.set('Roughness',g.mad(g.get('Roughness'),.83,.033))
        g.set('Metallic',.62)
    else:
        # Dark receiver viewed through the front pane. Its curved normal
        # remains the builder's. The oxidised perimeter is outside the
        # instrument beam, under the edge of its internal antireflection film.
        v=g.v('MULTIPLY',g.co(),(1.,1.,0.))
        radius=g.node('VectorMath',v,operation='LENGTH').outputs['Value']
        disk=g.ramp(radius,.023,.038)
        g.set('Metallic',g.mad(disk,-.12,.687))
        g.set('Roughness',g.mad(disk,.089,g.get('Roughness')*.88))
        g.set('Coat Weight',g.mad(disk,-.235,.255))
        g.set('Coat Roughness',.122)
        g.set('Coat Normal',g.get('Normal'))
        g.tint((1.25,1.32,1.42,1.))


# Fine dry material from the slab. Dark on the light paint, visibly buff
# where it has caught on the porous black rubber of a wheel or a shoe.
DUST=(.16,.119,.084,1.)


def apron(g,maps,k):
    if k=='slabs':
        # The scan and the apron history already contain all the aggregate
        # and scuff marks. Soften the most chalky passes away from the work.
        xyz=g.node('SeparateXYZ',g.co())
        away=g.ramp(xyz.outputs[1],-12.,-31.,0.,1.)
        edge=next(n.outputs['Fac'] for n in g.t.nodes if n.type=='ATTRIBUTE'
                  and n.attribute_name.lower().endswith('edge'))
        mask=g.mad(edge,-.87,1.,True)
        soft=g.math('MULTIPLY',mask,away)
        g.mix(g.math('MULTIPLY',soft,.127),(.128,.117,.106,1.))
        g.tint(g.mad(soft,-.091,1.))
        g.set('Roughness',g.mad(edge,-.031,g.mad(soft,.017,g.get('Roughness'))))
        return
    floor=g.node('NewGeometry').outputs['Position']
    z=g.node('SeparateXYZ',floor).outputs[2]
    if k=='chock paint':
        g.tint((.86,.83,.805,1.))
    co=g.co()
    if k=='hose':
        co=g.v('MULTIPLY',co.node.outputs['Generated'],(4.,2.,2.))
    powder=g.noise(co,13.,2.26,'Cement fines')
    rub=g.ramp(powder,.259,.682)
    low=g.ramp(z,.02,.64,1.,0.)
    if k=='tread':
        # Dust catches the sidewall, with a darker band right at the floor.
        r=g.mad(low,.102,.042)
        contact=g.ramp(z,.0,.12,.05,1.)
        caught=g.math('MULTIPLY',rub,g.math('MULTIPLY',r,contact))
        g.mix(caught,DUST)
        g.set('Roughness',g.mad(caught,.59,g.get('Roughness')))
        g.tint(g.mad(contact,.46,.54))
    elif k=='hose':
        g.mix(g.math('MULTIPLY',rub,g.mad(low,.12,.025)),DUST)
        g.set('Roughness',g.mad(rub,.18,g.mad(g.get('Roughness'),.87,.0)))
    else:
        mask=g.math('MULTIPLY',low,rub)
        g.mix(g.math('MULTIPLY',mask,.22),DUST)
        g.set('Roughness',g.mad(mask,.108,g.get('Roughness')))
        g.tint(g.mad(low,-.174,1.))


def body(g,maps,k):
    # Work in the undeformed material coordinates already carried by the
    # builders. In particular, no texture may slide as the wrist flexes.
    if k in ('hand','nail'):
        if k=='nail':
            grain=g.node('Attribute',attribute_name='crease').outputs['Vector']
            ridge=g.noise(grain,1.38,1.5,'Along the plate')
            g.set('Coat Weight',.251)
            g.set('Coat Roughness',g.mad(ridge,.223,.113))
            g.set('Roughness',g.mad(g.get('Roughness'),.861,-.003))
            g.set('Subsurface Scale',.00096)
            g.set('Coat Normal',g.get('Normal'))
            g.tint((.976,.947,.92,1.))
        else:
            pos=g.node('Attribute',attribute_name='rest').outputs['Vector']
            dry=g.noise(pos,.349,2.,'Oil in the creases')
            hinge=g.node('Attribute',attribute_name='hinges').outputs['Fac']
            g.set('Coat Weight',g.mad(dry,.193,.094))
            g.set('Coat Roughness',g.mad(dry,.238,.187))
            g.set('Coat Normal',g.get('Normal'))
            g.set('Roughness',g.mad(g.get('Roughness'),.947,.004))
            g.set('Subsurface Scale',.00235)
            # A little more blood through the thinner skin over each joint.
            g.mix(g.math('MULTIPLY',hinge,.135),(.512,.156,.102,1.))
            g.tint((.973,1.023,1.068,1.))
        return
    if k=='sole':
        rest=g.node('Attribute',attribute_name='CREW_Rest').outputs['Vector']
        # The workers are kneeling. Dry dust survives in the sole
        # pattern with most wear at the ball and on the heel block.
        z=g.node('SeparateXYZ',rest).outputs[2]
        fore=g.ramp(z,6.677,6.738,1.,0.)
        heel=g.ramp(z,6.745,6.84)
        exposed=g.math('MAXIMUM',fore,heel)
        fine=g.noise(rest,163.,2.,'Pumice')
        old=g.noise(rest,31.,2.,'At the heel')
        scuff=g.ramp(g.mad(fine,.52,g.math('MULTIPLY',old,.48)),.338,.681)
        teeth=g.mad(z,688.,g.math('MULTIPLY',old,2.5))
        bands=g.ramp(g.math('COSINE',teeth),-.53,.3)
        height=g.mad(fine,.37,g.math('MULTIPLY',bands,exposed))
        dirt=g.mad(height,-.049,g.mad(exposed,.166,.088),True)
        g.mix(g.math('MULTIPLY',scuff,dirt),DUST)
        g.set('Roughness',g.mad(scuff,.236,.513))
        g.relief(height,.00048)
    elif k=='leather':
        g.set('Coat Weight',.095)
        g.set('Coat Roughness',.278)
        g.set('Roughness',g.mad(g.get('Roughness'),.84,.02))
        g.set('Coat Normal',g.get('Normal'))
    elif k=='hair':
        g.set('Specular IOR Level',.341)
        g.set('Sheen Weight',.205)
        g.set('Sheen Tint',(.42,.306,.21,1.))
    elif k=='work shirt':
        g.set('Sheen Weight',.36)
        g.set('Sheen Roughness',.53)
        g.set('Specular IOR Level',.34)
        g.set('Sheen Tint',(.79,.728,.62,1.))
        base=g.get('Base Color')
        nt=g.t
        # Only thin shirting. The cuffs and cotton wad have several plies.
        if len(g.bs.outputs[0].links)==1 and not any(n.type=='BSDF_TRANSLUCENT' for n in nt.nodes):
            dst=g.bs.outputs[0].links[0].to_socket
            tr=g.node('BsdfTranslucent',base,g.get('Normal'))
            mix=g.node('MixShader',.122,g.bs.outputs[0],tr.outputs[0])
            nt.links.new(mix.outputs[0],dst)
    else:
        # Sun-browned wrists pass from the medium view into the closeup.
        g.set('Coat Weight',.095)
        g.set('Coat Roughness',.369)
        g.set('Coat Normal',g.get('Normal'))
        g.tint((.975,1.021,1.05,1.))
        g.set('Subsurface Weight',.36)
        g.set('Subsurface Scale',.0027)



def identify(m,bs,obs):
    n=m.name.lower()
    objects=' '.join(o.name.lower() for o in obs)
    if bs is None or '_emit_' in n or 'proxy_' in n:
        return
    source=n+' '+objects
    attrs={a.attribute_name.lower() for a in m.node_tree.nodes if a.type=='ATTRIBUTE'}
    metal=bs.inputs['Metallic'].default_value
    if 'touch_' in source and 'rest' in attrs and bs.inputs['Subsurface Weight'].default_value>.1:
        if 'nail' in source or 'shell and moon' in n:
            return 'nail'
        if 'hinges' in attrs and 'capillaries' in attrs:
            return 'hand'
    if 'crew_' in source:
        if 'sole' in n and 'sole' in objects:
            return 'sole'
        if re.search(r'oxford|leather|oxblood',source):
            return 'leather'
        if 'crew_rest' in attrs:
            if 'crew_hair' in n or 'crew_ash' in n:
                return 'hair'
            if 'shirt' in objects and bs.inputs['Sheen Weight'].default_value>.1:
                return 'work shirt'
            if bs.inputs['Subsurface Weight'].default_value>.05:
                return 'arm'
    if 'apron_' in source and any(a.endswith('edge') for a in attrs) and re.search('cement|aggregate|slab',n):
        return 'slabs'
    if ('tyre' in n and 'tyre' in objects and 'rubber' in n) or re.search(r'cart_(?:tire|tread)|ramp_carcass',n):
        return 'tread'
    if 'cart_' in n and ('hose' in n or 'polished_rib' in n):
        return 'hose'
    if 'gear_' in n and re.search(r'(?:main|nose) paint',n) and metal<.1:
        return 'chock paint'
    if ('cart_' in n or 'ramp_' in n) and re.search(r'ivory|dovegrey|repaint|wheelarches|sunbleach',n) and metal<.21:
        return 'service paint'
    if 'ir.retainer' in objects and 'heads' not in objects and re.search('drawn alloy|spun face',n):
        return 'rim'
    if 'ir.backing' in objects:
        if 'collector' in n and bs.inputs['Normal'].is_linked and not bs.inputs['Roughness'].is_linked and 'centre' not in n:
            return 'receiver'
        if 'anodised bevel' in n or 'stepped bore' in n:
            return 'stop'
    painted=bs.inputs['Metallic'].default_value<.21
    if painted and ('monocoque' in objects or re.search(r'back.*sprayed enamel',n)):
        return 'shell'
    if painted and ('ogive' in objects or 'upper enamel' in n) and ('upper' in n or 'back_' in n):
        return 'wing'
    if painted and 'cheatline' in objects and 'red' in n:
        return 'band'
    if painted and 'vertical.stabilizer' in objects:
        return 'white' if m.diffuse_color[0]>.45 else 'navy'


def apply():
    """Improve the materials of the set that is in the scene."""
    uses=defaultdict(set)
    for o in bpy.context.scene.objects:
        if o.type in ('MESH','CURVE','FONT','SURFACE'):
            for slot in o.material_slots:
                if slot.material is not None:
                    uses[slot.material].add(o)
    groups=defaultdict(list)
    untouched=[]
    for mat,obs in uses.items():
        try:
            tree=mat.node_tree if mat.use_nodes else None
            if not tree:
                untouched.append(mat.name)
                continue
            if tree.nodes.get('Gando finish'):
                continue
            bs=next((n for n in tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
            kind=identify(mat,bs,obs)
            if kind:
                groups[kind].append((mat,bs,obs))
            else:
                untouched.append(mat.name)
        except Exception as ex:
            print('SF skipped',mat.name,str(ex))
    maps={'body':next((o for o in bpy.context.scene.objects if 'monocoque' in o.name.lower() and o.type=='MESH'),None)}
    for kind,items in sorted(groups.items()):
        hit=set()
        for m,bs,obs in items:
            try:
                if kind=='rim' and maps['body'] is None:
                    continue
                g=Finish(m,bs,kind)
                if kind in ('shell','wing','band'):
                    paint(g,maps,kind)
                elif kind=='rim':
                    handprints(g,maps,kind)
                elif kind in ('stop','receiver'):
                    aperture(g,maps,kind)
                elif kind in ('white','navy'):
                    trim(g,maps,kind)
                elif kind in ('slabs','tread','hose','chock paint','service paint'):
                    apron(g,maps,kind)
                elif kind in ('sole','leather','hair','work shirt','hand','nail','arm'):
                    body(g,maps,kind)
                g.commit()
                hit.update(obs)
            except Exception as ex:
                print('SF skipped',m.name,str(ex))
        print('SF %s: %d objects'%(kind,len(hit)))
    print('SF unmatched / retained:',', '.join(sorted(untouched)) or 'none')
