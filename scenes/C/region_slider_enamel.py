"""Near-field finish for the SLIDER material.

Bake one cylindrical data map. R measures soil, G measures dulling of the
clear film, B is shallow relief. A hand-cleaned edge can be more glossy than
the panel it sits on. Maps sit on object coordinates and are packed directly
in the scene. No new UVs or changes to the common monocoque.
"""
import math
import numpy as np
import bpy
import assets
import base
import shared

SEED_SHEET = 376219
SEED_FLECKS = 376220
SEED_TRAVEL = 376013
# A single 0.8 mm texel grid covers the working area without repeating.
W, H = 2560, 3200
LEFT, WIDTH, ANGLE, AXIS = 4.56, 2.048, 1.28, -.330
CLEAN = (20/255, 62/255, 128/255)
DATA_NAME = 'SLIDER_Abrasion and polish'
USE_WIPE_PHOTO = True
# Bounds and strength of the two repair blooms. Near the tap and the chevron.
REPAIRS = ((4.874, .488, .105, .147, .203), (6.390, .405, .083, .121, -.10))
N_EDGE_DEPOSITS = 322
# Centres on the two straight and two returning parts of the seal.
# Abrasion runs along the axis of the guides, even at the transverse joint.
# Station, angle, number of strokes, maximum length, slope.
DRAG = ((5.944,1.141,5,.115,.015), (5.805,1.158,3,.134,.018),
        (6.428,.434,3,.040,.036), (6.413,.365,3,.047,-.009),
        (5.029,.409,5,.042,.019), (5.020,.265,3,.038,.012),
        (5.034,-.341,4,.046,-.021))


def s_curve(x):
    x = np.clip(x,0.,1.)
    return x*x*(3.-2.*x)


def band(x):
    return np.exp(-x*x)


def lowpass(rng,n,m):
    """Smooth unit-variance wash on an irregular field of superposed scales."""
    a = rng.standard_normal((n+1,m+1),dtype=np.float32)
    def coord(size,count):
        x = np.arange(size,dtype=np.float32)*(count/size)
        i = x.astype(np.int32)
        return i,s_curve(x-i.astype(np.float32))
    i,t = coord(W,m)
    b = a[:,i]*(1-t)+a[:,i+1]*t
    j,t = coord(H,n)
    return (b[j]*(1-t[:,None])+b[j+1]*t[:,None])*1.32


def grid():
    """Undo the shader's cylindrical projection to recover the true skin angle."""
    x = LEFT+WIDTH*(np.arange(W,dtype=np.float32)+.5)/W
    a = ANGLE*(2.*(np.arange(H,dtype=np.float32)+.5)/H-1.)[:,None]
    w,k,h = np.asarray([shared._hermite(shared._BODY,float(q)) for q in x],np.float32).T
    p,q = w*np.cos(a), (.5*(h-k))*np.sin(a)
    offset = (.5*(k+h)-AXIS)*np.sin(a)
    t = np.arctan2(q,p)+np.arcsin(offset/np.sqrt(p*p+q*q))
    return x,t


def wipes(x,t,warp):
    if not USE_WIPE_PHOTO:
        return np.zeros_like(t)
    # Read the CC0 opacity data privately. The unaltered tile is never placed
    # on the aircraft. Vary the sweep of the cloth around the two lights.
    file = assets.path('acg_surfaceimperfections003','opacity')
    im = bpy.data.images.load(file,check_existing=False)
    im.name = 'SLIDER_Source wipes'
    im.colorspace_settings.name='Non-Color'
    w,h = im.size
    rgba = np.empty((h,w,4), np.float32)
    im.pixels.foreach_get(rgba.ravel())
    bpy.data.images.remove(im)
    a = t + .119*np.sin(6.0*x + 1.2*t) + .018*warp
    b = x - .183*np.cos(4.4*t - x) + .012*warp
    u = ((a*1.38+.24)*w).astype(np.int32)%w
    v = ((b*.68+.76)*h).astype(np.int32)%h
    return np.clip((rgba[v,u,0]-.137)*16, -1.8, 4.6)


def partial(x,t,px,pt,radius):
    """Tight area in a slightly elliptical loft for localised marks."""
    i = max(0, int((px-radius-LEFT)*W/WIDTH))
    j = min(W, int((px+radius-LEFT)*W/WIDTH)+2)
    if i>=j:
        return None
    column = t[:,(i+j)//2]
    a,b = np.searchsorted(column,(pt-radius*1.22,pt+radius*1.22))
    if b<=a:
        return None
    return np.s_[a:b,i:j], x[i:j]-px, t[a:b,i:j]-pt


def edge_distance(x,t,path):
    """Distance to the actual U, including the short radiused folds."""
    d = np.full_like(t,.09**2)
    for (a,b),(c,e) in zip(path,path[1:]+path[:1]):
        if max(a,c)<LEFT-.09:
            continue
        dx,dt = c-a, e-b
        length2 = dx*dx+dt*dt
        if length2<1e-13:
            continue
        item = partial(x,t,a,b,.08+math.sqrt(length2))
        if item:
            sl,u,v = item
            f = np.clip((dx*u+dt*v)/length2,0.,1.)
            np.minimum(d[sl],(u-f*dx)**2+(v-f*dt)**2,out=d[sl])
    return np.sqrt(d)


def tooling(data,x,t,marks,grain):
    """The painted rim of a countersink dips before the fastener."""
    for a,b,r,touched,az in marks:
        sl,u,v = partial(x,t,a,b,.022)
        w = np.sqrt(u*u+v*v)
        halo = band((w-r)/.0028)
        data[sl][...,0] += halo*(.147 if touched else .076)*np.clip(1.+.55*grain[sl],0,2)
        data[sl][...,1] += halo*(.18 if touched else .07)
        data[sl][...,2] -= .226*band(w/.0069)
        if touched:
            # Partial marks left by a driver slipping against the painted seat.
            s = u*math.cos(az)+v*math.sin(az)
            d = v*math.cos(az)-u*math.sin(az)
            arc = band((w-r-.0013)/.00087)*s_curve(s/.0034)
            slip = band((d-.0006-.16*s)/.00061)*band((s-.0068)/.004)
            line = (arc+.76*slip)*np.clip(.84+.62*grain[sl],0.,1.8)
            data[sl][...,0] += .41*line
            data[sl][...,1] += .24*line
            data[sl][...,2] -= .11*line


def access(data,x,t,panels,grain):
    for a,b,rx,rt in panels:
        sl,u,v = partial(x,t,a,b,.089)
        r = np.sqrt((u/rx)**2+(v/rt)**2)
        lid = s_curve((1.-r)*26)
        grain_on_edge = np.clip(1.+.61*grain[sl],.04,1.9)
        rim = band((r-.988)/.083)
        dirt = .081*rim*grain_on_edge
        if b>0:
            # A crescent under the screw that let the edge of the cover lift.
            theta = .47*math.tau/4
            da = np.arctan2(v/rt,u/rx)-theta
            corner = .21*band(da/.224)*rim
            nick = .27*band((da+.052)/.046)*band((r-1.046)/.107)
            u0,v0 = .049*math.cos(theta),.036*math.sin(theta)
            flank = band((u-u0-.007)/.011)*band((v-v0-.004)/.004)
            dirt += (corner+nick+.101*flank)*grain_on_edge
            # A slipped blade skated off the cover and into the margin.
            s=u-u0
            graze=band((v-v0-.002-.35*s-.00053*np.sin(98*s))/.00079)
            graze*=band((s-.0156)/.011)*s_curve((s-.003)/.004)
            dirt+=.32*graze*np.clip(.96+.35*grain[sl],.24,1.28)
            data[sl][...,2]-=.177*graze
        data[sl][...,0] += .052*lid+dirt
        data[sl][...,1] += .153*lid+.59*dirt
        data[sl][...,2] += .082*lid-.262*band((r-1.)/.125)


def runback(data,x,t,traces,grain,swipe):
    """A few thin tails of grime remain where a rag went around the ports."""
    for side,i,length,width,edge,drift in traces:
        a,b = base.TAPS[i]
        item = partial(x,t,a,side*b,length+.036)
        if item is None:
            continue
        sl,u,v = item
        v = v*side*.925
        radius = np.sqrt((1.019*u)**2+(v-.023*u)**2)
        halo = band((radius-.034)/.0057)
        fade = s_curve((length+.014-u)/(.76*length))*s_curve((u-.011)/.024)
        f = u/length
        lane = v-edge-u*drift+.00053*np.sin(7.1*f)-.003*f*f
        wake = np.zeros_like(v)
        for shift,density,spread in ((.027,.55,1.), (-.83,.34,1.32),
                                     (1.0,.38,.66), (-.29,.82,.24),(.21,.4,.24)):
            tail = lane-shift*width*(1.04+.71*f)
            wake += density*band(tail/(width*spread))
        wipe = np.clip(.99+.25*grain[sl]+.29*swipe[sl],.06,1.69)
        wipe *= 1.-.69*band((u+.81*v-.092)/.012)
        strength=.412 if side<0 else (.181 if edge>0 else .131)
        stain = (.138*halo+strength*fade*wake)*wipe
        # The leeward side keeps a much narrower trace of dark powder.
        tail = band((lane-.0011+.0012*np.sin(5*f))/.00136)
        stain += (.38 if side<0 else .26)*tail*fade*wipe
        if side<0:
            # Grit trapped in the outer score of the seat, then drawn
            # out behind it. A rag lifted the middle of this short trace.
            lip=band((radius-.0351)/.0027)*s_curve((u-.004)/.022)
            hair=band((lane+.0076+.018*u)/.0022)
            trace=hair*band((u-.053)/.039)*s_curve((u-.026)/.010)
            stain+=(.34*lip+.43*trace)*wipe
        data[sl][...,0] += stain
        data[sl][...,1] += stain*1.19
        data[sl][...,2] -= .128*band((radius-.034)/.009)


def polishing(data,x,t,arcs,grain):
    for j,(a,b,r) in enumerate(arcs):
        sl,u,v = partial(x,t,a,b,.084)
        dx,dt = (1.03,.96) if not j else (1.01,1.08)
        u = u*dx
        v = v*dt
        # The cloth swept across a corner and lifted away in two strokes.
        ang = (-1.26,-.16)[j]
        h = u*math.cos(ang)+v*math.sin(ang)
        k = v*math.cos(ang)-u*math.sin(ang)
        d = np.sqrt((r+h)**2+k*k)-r
        f = band((k+.005)/.041)
        bundle = np.zeros_like(v)
        for dr,q in [(0,.92),(.0049,1.),(.0061,.26),(.0086,.105),(-.0032,.192)]:
            bend = dr*(1.-.14*np.cos(k*39.1+j))
            stripe = band((d-bend)/.00087)
            bundle += q*stripe*band((k-dr*2.4)/(.048 if j==0 else .035))
        sheen = (bundle+.174*f*band(d/.012))*np.clip(.88+.47*grain[sl],.03,1.55)
        # The outer stroke picked up a little compound from the seam.
        data[sl][...,0] += (.316 if j==0 else .283)*sheen-.037*f*band(d/.009)
        data[sl][...,1] += .37*bundle-.14*f*band(d/.010)
        data[sl][...,2] -= .082*bundle


def shield_finish(data,x,t,path,d,seam,wash,medium,swipe):
    """The shield and the fixed forebody were buffed separately.

    Interpolate the actual corners of the track rather than guessing the
    outline of the sliding panel. The change of finish hides under the lip.
    A little spring in the sheet is visible only in the grazing reflection.
    """
    half=path[:len(path)//2+1]
    turn=max(range(len(half)),key=lambda i: half[i][1])
    legs=np.array(half[:turn+1],np.float32)
    back=np.array(half[turn:][::-1],np.float32)
    at=np.abs(t)
    inside=((at<np.interp(x,legs[:,0],legs[:,1])) & (x>base.TRANSVERSE)
            & (x<np.interp(at,back[:,1],back[:,0])))
    soot,film,relief=(data[...,i] for i in range(3))
    # A very thin haze of wax left in the corners of the enamel margin.
    # The visor has a slightly older, warmer finish than the smooth forebody.
    soot += inside*(.067+.012*wash+.013*swipe)
    film += inside*(.093+.025*medium)
    # End the falloff before the limit of the distance lookup, so no edge
    # of a lookup window can appear as a line in the grazing reflection.
    reach=s_curve((.079-d)/.065)+band(seam/.081)*s_curve((1.13-at)/.04)
    relief += reach*(.073*medium+.043*wash)
    # The cylindrical seal opening has a previous, hand-rubbed paint edge.
    # Follow the varying pressure on the cloth over each part of the turn.
    flank=band((d-.031-.0027*wash-.0011*medium)/.0074)
    patch=np.clip(.39+.42*wash+.25*medium+.23*swipe,.0,1.1)
    film -= .107*flank*patch
    soot += .045*flank*patch


def sliding(data,x,t,grain):
    """Remnants of narrow tool marks from grit in the sliding contact."""
    rng=np.random.default_rng(SEED_TRAVEL)
    for a,b,count,length,slope in DRAG:
        sl,u,v=partial(x,t,a,b,length)
        g=grain[sl]
        spacing=rng.uniform(.0018,.0036)
        for j in range(count):
            d=(j-(count-1)*.5)*spacing+rng.uniform(-.00074,.00074)
            half=length*rng.uniform(.2,.5)
            extent=u+length*rng.uniform(-.18,.17)
            d+=extent*(slope+rng.uniform(-.009,.009))
            cut=v-d-.00014*np.cos(51*extent+.3*j)
            width=rng.uniform(.00041,.00079)
            depth=rng.uniform(.092,.33)
            mark=band(cut/width)*s_curve((half-np.abs(extent))/(half*.55))
            mark*=np.clip(.94+.32*g+.14*np.cos(427*u),.08,1.38)
            data[sl][...,0]+=depth*mark
            data[sl][...,1]+=.25*mark
            data[sl][...,2]-=.148*mark


def bearing(data,x,t,d,seam,cross,powder,medium,grain):
    """A dull thread on the outer few mm of the lap and a broader clean wipe.

    A rag can follow the opening but misses the step. The sliding lips buff
    the strip beside it. Hand pressure changes the width on each side.
    """
    soot,film,relief=(data[...,i] for i in range(3))
    distance=np.minimum(d,seam+.1*(1.-cross))
    land=band((distance-.0145)/(.0093+.0013*np.clip(medium,-1.,1.)))
    buff=land*np.clip(.90+.27*medium+.115*grain,.09,1.32)
    film-=.225*buff
    soot-=.066*buff
    relief+=.041*buff
    # The step is a little narrower on the forward side of the lap.
    inset=np.where(d<seam,.00576,np.where(x>base.TRANSVERSE,.00449,.00348))
    keep=s_curve(.65+.64*medium+.148*grain)
    line=band((distance-inset-.00046*medium-.00031*grain)/
              (.00119+.00044*keep))
    line*=keep*np.clip(1.+.35*grain,.19,1.58)
    soot+=.38*line
    film+=.18*line
    relief-=.138*line
    # Uneven residue trapped in the old feathered edge of the paint.
    drag=band((distance-.0091-.00135*medium)/.0035)*powder
    soot+=.093*drag
    film+=.091*drag


def dust(data,x,t,path):
    """Minute clotted deposits on occasional lengths of seam. Values in metres."""
    rng = np.random.default_rng(SEED_FLECKS)
    points = [(a,b) for a,b in path if a>4.705 and abs(b)<1.18]
    for j in range(N_EDGE_DEPOSITS):
        if rng.uniform()<.33:
            a,b = base.TRANSVERSE, rng.uniform(-.74,.87)
            a += rng.choice((-.0027,.0027))+rng.normal(0,.0027)
        else:
            a,b = points[rng.integers(len(points))]
            q = rng.uniform(-math.pi,math.pi)
            d = rng.uniform(.004,.013)
            a,b = a+d*math.cos(q),b+d*math.sin(q)
        r = rng.uniform(.00042,.00167)
        sl,u,v = partial(x,t,a,b,.009)
        alpha = rng.uniform(.046,.30)
        spot = band(u/(r*rng.uniform(.75,2.4)))*band(v/r)
        data[sl][...,0] += alpha*spot
        data[sl][...,1] += .19*spot


def lap_edges(data,x,t,wear,grain,medium):
    """Thin traces where the rolled edge has worn, on the sheltered side."""
    for angle,width,depth in wear:
        sl,u,v = partial(x,t,base.TRANSVERSE,angle,.014+width*1.85)
        g = grain[sl]
        strength = depth*band((v-.002*medium[sl])/width)
        broken = np.clip(.75+.67*g+.31*medium[sl],0.,1.67)
        # Dust catches just behind the lip. The cloth misses the last few mm.
        packed = band((u-.0056-.00069*g)/.0024)*broken
        drag = band((u-.0034)/.011)*band((v-.14*u)/(.004+width*.24))
        rub = band((u+.0059+.00073*g)/.0013)*broken
        data[sl][...,0] += strength*(.204*packed+.088*drag+.134*rub)
        data[sl][...,1] += strength*(.22*packed+.056*drag-.11*rub)
        data[sl][...,2] -= strength*(.067*packed+.116*rub)


def enamel_image(path,marks,panels,traces,arcs,impacts,wear):
    rng = np.random.default_rng(SEED_SHEET)
    x,t = grid()
    surf = np.empty((H,W,4),np.float32)
    surf[...] = (*CLEAN,1.)
    soot,film,relief = [surf[...,i] for i in range(3)]
    wash = lowpass(rng,16,13)
    medium = lowpass(rng,85,61)
    grain = lowpass(rng,597,430)
    grain += .41*rng.standard_normal(t.shape,dtype=np.float32)
    swipe = wipes(x,t,.49*wash+.051*medium)
    # Long strokes are interrupted by the gasket. On the short return
    # a rag can only reach into the paint margin with its folded edge.
    swipe *= 1.-.66*s_curve((x-6.04)/.23)
    # Less hand polishing in the narrow strip below the lights.
    swipe *= 1.-.34*s_curve((np.abs(t)-.71)/.25)
    d = edge_distance(x,t,path)
    seam = np.abs(x-base.TRANSVERSE)
    cross = s_curve((1.135-np.abs(t))/.013)
    narrow = band(d/.0084)+band(seam/.0049)*cross
    rubbed = band(d/.027) + .68*band(seam/.035)*cross
    local = s_curve((x-4.69)/.33)
    # A damp rag polishes broad fields and leaves tiny sheltered bands at both edges.
    powder = np.clip(.78+.31*medium+.22*swipe+.38*grain,0.,2.12)
    soot += (.017*wash+.016*medium+.014*grain+.032*swipe)*(.53+.47*local)
    soot += (.337*narrow+.071*rubbed)*powder
    soot -= .112*band(d/.013)*s_curve((x-6.07)/.22)*powder
    film += .037*wash+.064*swipe+.027*medium+.067*rubbed+.19*narrow
    relief += .16*wash+.052*medium+.017*grain+.18*rubbed-.39*narrow
    shield_finish(surf,x,t,path,d,seam,wash,medium,swipe)
    # Thin annulus of dulling outside the gasket. Only occasional high spots touch.
    rubbed_film = band((d-.0059)/.0017)*np.clip(.45+medium*.49+swipe*.36,0.,1.4)
    film += .122*rubbed_film
    soot += .076*rubbed_film*powder
    bearing(surf,x,t,d,seam,cross,powder,medium,grain)
    sliding(surf,x,t,grain)
    for a,b,rx,rt,value in REPAIRS:
        sl,u,v = partial(x,t,a,b,2*max(rx,rt))
        patch = s_curve((1.18-(u/rx)**2-(v/rt)**2+.12*medium[sl])/.83)
        film[sl] += (value*1.46+.052*grain[sl])*patch
        soot[sl] += (.014+.023*swipe[sl])*patch
        relief[sl] += (.095+.023*grain[sl])*patch
    tooling(surf,x,t,marks,grain)
    access(surf,x,t,panels,grain)
    runback(surf,x,t,traces,grain,swipe)
    polishing(surf,x,t,arcs,grain)
    dust(surf,x,t,path)
    lap_edges(surf,x,t,wear,grain,medium)
    for a,b,diam in impacts:
        # Short oxide crescents and fine chattering where the top film has lifted.
        sl,u,v = partial(x,t,a,b,.014)
        r = diam*.001
        imprint = band((u-.32*r)/(1.36*r))*band(v/(1.11*r))
        fleck = band((u-1.08*r)/(2.33*r))*band((v+.16*u)/(.48*r))
        clots = np.clip(.89+.59*grain[sl],.24,1.21)
        soot[sl] += (.483*imprint+.13*fleck)*clots
        film[sl] += (.31*imprint+.16*fleck)*clots
        relief[sl] -= .302*imprint
    # Neutral boundaries meet the original body material exactly at the CHEEK cut.
    fade = s_curve((base.SLIDER_END-x-.003)/.052)*s_curve((x-LEFT-.002)/.122)
    fade = fade*s_curve((1.249-np.abs(t))/.072)
    # The radome axis falls forward. Near the tap the last image row can be
    # inside the angle fade. Never extend that row down the side of the nose.
    edge = np.minimum(np.arange(H),np.arange(H)[::-1]).astype(np.float32)
    fade *= s_curve((edge[:,None]-3.)/54.)
    for channel,zero in zip((soot,film,relief),CLEAN):
        channel[:] = zero+(channel-zero)*fade
    np.clip(surf,0.,1.,out=surf)
    image = bpy.data.images.new(DATA_NAME,W,H,alpha=False,float_buffer=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(surf.ravel())
    image.update()
    image.pack()
    return image


def apply(mat,path,marks,panels,traces,arcs,impacts,lap_wear):
    """Dress base.paint('SLIDER') only. Preserve the shared roughness texture."""
    texture = enamel_image(path,marks,panels,traces,arcs,impacts,lap_wear)
    tree = mat.node_tree
    nodes = tree.nodes
    link = tree.links.new
    p = nodes['Principled BSDF']
    source = next(n for n in nodes if n.type=='TEX_COORD')
    roughness = p.inputs['Roughness'].links[0].from_socket
    source.location = (-2450,260)
    # Keep the factory base roughness path above the new data branch.
    roughness.node.location=(-650,665)
    roughness.node.inputs[0].links[0].from_node.location=(-930,700)
    p.location=(170,210)
    next(n for n in nodes if n.type=='OUTPUT_MATERIAL').location=(500,210)

    def node(kind,x,y,label,*args,**kw):
        n = nodes.new('ShaderNode'+kind)
        n.label, n.location = label,(x,y)
        for k,v in kw.items():
            setattr(n,k,v)
        for i,v in enumerate(args):
            if hasattr(v,'node'):
                link(v,n.inputs[i])
            elif v is not None:
                n.inputs[i].default_value = v
        return n
    def calc(op,x,y,label,*args):
        return node('Math',x,y,label,*args,operation=op).outputs[0]
    def ramp(x,y,label,v,a,b,c,d):
        return node('MapRange',x,y,label,v,a,b,c,d).outputs[0]
    obj = source.outputs['Object']
    x,y,z = node('SeparateXYZ',-2240,-160,'Body coordinates',obj).outputs
    centre = calc('SUBTRACT',-2050,-376,'Cylinder axis',z,AXIS)
    t = calc('ARCTAN2',-1850,-262,'Round the nose',y,centre)
    u = ramp(-1650,-34,'Station',x,LEFT,LEFT+WIDTH,0.,1.)
    v = ramp(-1650,-358,'Crown angle',t,-ANGLE,ANGLE,0.,1.)
    coords = node('CombineXYZ',-1450,-131,'Surface patch',u,v,0.).outputs[0]
    image = node('TexImage',-1250,-184,'Lacquer on the shield',coords,
                 image=texture,extension='EXTEND')
    soil,gloss,height = node('SeparateXYZ',-935,-172,'Soil / wear / relief',
                             image.outputs[0]).outputs
    factor = calc('SUBTRACT',-723,-62,'Intact paint = 0',soil,CLEAN[0])
    old = tuple(p.inputs['Base Color'].default_value)
    rgb = node('MixRGB',-420,52,'Powder in the edges',factor,old,
               shared._linear('#756D64'))
    link(rgb.outputs[0],p.inputs['Base Color'])
    # The neutral data value must return the factory .050 at SLIDER_END.
    coat = ramp(-503,-314,'Topcoat',gloss,0.,1.,.019,.019+.031/CLEAN[1])
    wear = calc('SUBTRACT',-698,-566,'Cloth marks',gloss,CLEAN[1])
    rough = calc('MULTIPLY_ADD',-229,-515,'Break up the polish',wear,.43,roughness)
    # The nose is polished into a long reflection of the sky.
    ahead = ramp(-1430,505,'Forward polish',x,2.55,5.10,1.,0.)
    rolled = calc('MULTIPLY_ADD',-238,523,'Gloss at the point',ahead,-.048,rough)
    clear = calc('MULTIPLY_ADD',-225,733,'Burnished lacquer',ahead,.24,.56)
    link(rolled,p.inputs['Roughness'])
    link(clear,p.inputs['Coat Weight'])
    # The close lens follows the reflection well past the mapped area. Let the
    # paint there carry a little of the fairing's broad transverse waviness and
    # a much smaller, finer variation from spraying and rubbing out the coat.
    # Fade both out before the point so the long line stays continuous in S3.
    fore = ramp(-2180,-824,'Approach the tip',x,2.82,4.17,.08,1.)
    back = ramp(-2180,-1052,'Meet the shield',x,4.48,5.08,1.,0.)
    field = calc('MULTIPLY',-1950,-863,'Forward lacquer',fore,back)
    pos = node('VectorMath',-2190,-1329,'Across the fairing',obj,(.51,1.,1.18),
               operation='MULTIPLY').outputs[0]
    def roll(y,title,scale,detail):
        noise = node('TexNoise',-1910,y,title,pos)
        noise.inputs['Scale'].default_value = scale
        noise.inputs['Detail'].default_value = detail
        noise.inputs['Roughness'].default_value = .39
        return calc('SUBTRACT',-1660,y,title,noise.outputs['Fac'],.5)
    sheet = roll(-1190,'Formed sheet',11.,1.5)
    coat_grain = roll(-1700,'Rubbed spray',163.,1.)
    micro = calc('MULTIPLY',-1440,-1580,'Film thickness',coat_grain,.058)
    crown = calc('MULTIPLY_ADD',-1210,-1410,'Waviness',sheet,1.28,micro)
    level = calc('MULTIPLY_ADD',-939,-1050,'Forward and aft',crown,field,height)
    scatter = ramp(-1430,-990,'Polish variation',sheet,-.211,.275,-.011,.058)
    final_coat = calc('MULTIPLY_ADD',-190,-278,'Clearcoat',scatter,field,coat)
    link(final_coat,p.inputs['Coat Roughness'])
    bump = node('Bump',-280,-805,'Edge roll and sheet waviness')
    bump.inputs['Strength'].default_value=1.
    bump.inputs['Distance'].default_value=.00068
    link(level,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Coat Normal'])
