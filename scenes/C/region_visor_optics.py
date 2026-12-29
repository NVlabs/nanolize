"""Opaque laminated lights. All distances inside the optical stack are in m.

The windscreen and cockpit are inside the sealed BASE hull. Trace two short
virtual sightlines from each sample instead of cutting that hull. The glass
reflects the real scene. A faint second pass through the laminate carries
the last few filaments over the darker, fixed flight-deck screen behind it.
"""
from math import sin,cos
import bpy
import base

# Hold the blue when the last high ice has gone. Phase and amplitudes in C frames.
# Phase travels in reflected angular space, with a fan as the port light clears.
CLOUD_KEYS = ((1, -8.), (185,-6.), (210,-4.5), (249,-2.85), (265,-1.9),
              (280,-1.27), (300,-.51), (315,.12), (323,.65), (329,1.115),
              (333,1.506), (337,2.03), (350,3.92), (392,10.0))
PLANE = .128
STACK = .031
GHOST = .515
ICE_RADIANCE = .125
MULLION = .63
REVEAL = .054

class Graph:
    """Small shader graph tools, no drivers or callbacks."""
    def __init__(self,m):
        self.m=m
        self.t=m.node_tree
        self.p=self.t.nodes.get('Principled BSDF')
        self.coord=self.node('TexCoord')
        self.geom=self.node('NewGeometry')
    def connect(self,out,inp):
        if hasattr(out,'node'): self.t.links.new(out,inp)
        else: inp.default_value=out
    def node(self,kind,*ins,**props):
        n=self.t.nodes.new('ShaderNode'+kind)
        for k,val in props.items(): setattr(n,k,val)
        for i,v in enumerate(ins):
            if v is not None: self.connect(v,n.inputs[i])
        return n
    def math(self,op,*args):
        return self.node('Math',*args,operation=op).outputs[0]
    def add(self,x,y): return self.math('ADD',x,y)
    def mul(self,x,y): return self.math('MULTIPLY',x,y)
    def mad(self,x,k,b): return self.math('MULTIPLY_ADD',x,k,b)
    def sub(self,x,y): return self.math('SUBTRACT',x,y)
    def absolute(self,x): return self.math('ABSOLUTE',x)
    def sm(self,x,y,r): return self.math('SMOOTH_MIN',x,y,r)
    def vec(self,op,*args):
        return self.node('VectorMath',*args,operation=op).outputs[
            1 if op in ('DOT_PRODUCT','LENGTH','DISTANCE') else 0]
    def remap(self,x,a,b,y=0,z=1):
        return self.node('MapRange',x,a,b,y,z,interpolation_type='SMOOTHSTEP').outputs[0]
    def mix(self,x,a,b,op='MIX'):
        return self.node('MixRGB',x,a,b,blend_type=op).outputs[0]
    def combine(self,x,y,z): return self.node('CombineXYZ',x,y,z).outputs[0]
    def split(self,x): return self.node('SeparateXYZ',x).outputs[:]
    def noise(self,v,k,d=2,r=.6,kind='3D'):
        return self.node('TexNoise',v if kind!='1D' else None, v if kind=='1D' else None,
                         k,d,r,noise_dimensions=kind).outputs[0]
    def ramp(self,x,stops,name):
        n=self.node('ValToRGB',x,label=name)
        cr=n.color_ramp
        cr.interpolation='EASE'
        cr.elements.remove(cr.elements[1])
        for j,(q,col) in enumerate(stops):
            a=cr.elements.new(q) if j else cr.elements[0]
            a.position=q
            a.color=(*col,1.)
        return n.outputs[0]
    def lay_out(self):
        # Group by depth, so the dependencies run left to right.
        layers={}
        upstream={n:[] for n in self.t.nodes}
        for link in self.t.links:
            upstream[link.to_node].append(link.from_node)
        def walk(n,col=0):
            if n in layers and layers[n]>=col: return
            layers[n]=col
            for parent in upstream[n]: walk(parent,col+1)
        walk(next(n for n in self.t.nodes if n.type=='OUTPUT_MATERIAL'))
        heights={}
        for n,col in layers.items():
            n.location=(800-300*col,heights.get(col,0))
            heights[col]=n.location.y-{'BSDF_PRINCIPLED':910,'TEX_NOISE':470,
                'NEW_GEOMETRY':380,'VALTORGB':300,'MATH':211,
                'MAP_RANGE':330}.get(n.type,280)
        for n in list(self.t.nodes):
            if n not in layers: self.t.nodes.remove(n)

def jamb(g,X,Y):
    """Signed distance in the drawing of the original, deeper screen.
    The leading post is slightly raked with a rolled sill at its foot.
    """
    foot=g.mad(Y,-.228,.535)
    left=g.sub(X,g.mad(g.math('POWER',g.absolute(g.add(Y,-.245)),2.),.21,foot))
    right=g.sub(g.mad(Y,-.044,1.298),X)
    floor=g.mad(X,.281,.436)
    cap=g.mad(X,.017,-.124)
    return g.sm(g.sm(left,right,.058),g.sm(g.sub(Y,cap),g.sub(floor,Y),.055),.198)

def sweep(g,label,keys):
    """Angular travel on the same master clock as the overhead ice."""
    out=g.node('Value',label=label).outputs[0]
    for f,v in keys:
        out.default_value=v
        out.keyframe_insert('default_value',frame=f)
    return out

def cold_return(g,reflect,e,back):
    """Altitude blue on the face. A second, more abrupt change of
    brightness on the inclined screen is seen through the back of the
    laminate. Separate the ghost across the wedge of glass by the seal."""
    A,B,H=g.split(reflect)
    alt=g.mad(B,-.074,H)
    blue=g.ramp(alt,[
        (.0,(.012,.024,.042)),(.42,(.008,.014,.027)),
        (.57,(.011,.033,.066)),(.749,(.075,.182,.381)),
        (.864,(.015,.028,.057)),(1.,(.008,.015,.026))],'Altitude')
    through=g.remap(e,-.092,.063,.33,.72)
    window=g.mix(through,(.008,.012,.018,1),blue)
    # Slight waviness in the two plies, fixed to the formed glass.
    uv=g.coord.outputs['UV']
    u,v,_=g.split(uv)
    ply=g.vec('MULTIPLY',uv,(.83,.45,1))
    swell=g.noise(ply,6.3,2.4,.47)
    warp=g.noise(g.vec('MULTIPLY',ply,(.25,1.,1.)),42.,2.4,.38)
    bias=g.mad(swell,.029,g.mad(warp,.0048,-.0169))
    # Shear of the distant bank and the small change of elevation at
    # the turn of the secondary ray. Neither is tied to camera position.
    shear=sweep(g,'Thin high ice | retreat',((1,-.89),(244,-.25),(300,-.092),
               (323,-.036),(336,.0),(348,.046),(366,.12),(404,.305)))
    run=sweep(g,'Sky | separation of returns',((1,-.009),(272,-.0068),
              (321,-.004),(336,0.),(350,.004),(379,.0128),(409,.021)))
    local=g.add(bias,g.mad(A,.092,alt))
    angle=g.add(local,run)
    secondary=g.ramp(angle,[
        (.0,(.002,.006,.011)),(.61,(.006,.014,.029)),
        (.691,(.029,.085,.193)),(.735,(.102,.268,.478)),
        (.749,(.158,.351,.586)),(.755,(.078,.206,.413)),
        (.770,(.037,.094,.180)),(.81,(.013,.037,.080)),
        (1.,(.006,.021,.035))],'Inner sky')
    axial=g.remap(g.absolute(g.add(B,-.520)),.015,.168,1.,.22)
    att=g.mul(axial,g.remap(back,-.035,.055,.038,.89))
    # The last reflection of the bank leaves in slivers. Behind it the
    # high sky is a broader, bluer source than the cusp of sunlit ice.
    fine_air=g.noise(g.combine(g.mad(shear,-.38,A),g.mul(angle,3.7),.418),11.,3.5,.55)
    fringe_air=g.noise(g.combine(A,g.mul(angle,6.),.307),38.,2.5,.49)
    torn=g.mad(fringe_air,.012,g.mad(fine_air,.042,-.027))
    last=g.mad(g.sub(A,-.28),.41,g.add(torn,shear))
    clear=g.remap(last,.004,.107)
    tint=g.mix(clear,(1.,1.,1.,1),(.53,.79,1.065,1))
    secondary=g.vec('MULTIPLY',secondary,tint)
    window=g.mix(att,window,secondary,'ADD')
    throat=g.remap(g.absolute(g.add(back,-.020)),.002,.021,.42,0.)
    window=g.mix(throat,window,(.009,.016,.021,1))
    # Near the turn in the reflection the two images briefly separate.
    # The roll crosses the inner screen, softening as it leaves the seat.
    trace=g.mad(g.sub(B,.509),-.070,g.add(angle,-.746))
    lift=g.remap(g.absolute(g.add(A,.278)),.008,.113,1.,0.)
    veil=g.remap(g.absolute(g.add(trace,.002)),.0011,.017,.49,0.)
    cusp=g.remap(g.absolute(trace),.0006,.0055,.73,0.)
    open_sky=g.remap(v,.43,.72,1.,.22)
    hot=g.mul(g.add(cusp,veil),g.mul(lift,g.mul(open_sky,att)))
    flare=g.remap(g.add(fine_air,g.mul(fringe_air,.53)),.476,1.018,.39,1.47)
    hot=g.mul(hot,g.mul(flare,g.mad(clear,-.64,1.)))
    window=g.mix(hot,window,(.115,.261,.368,1),'ADD')
    # A restrained change of colour along the wedge of the cold
    # reflection as the bearing on the two plies diverges.
    rainbow=g.mul(g.remap(g.absolute(g.add(trace,.0036)),.002,.033,1.,0.),att)
    sea=g.remap(g.mad(B,.31,A),-.15,.06,.0,1.)
    light=g.mix(sea,(.005,.064,.030,1),(.028,.018,.073,1))
    window=g.mix(rainbow,window,light,'ADD')
    # In the shallower return the image is offset by a few milliradians
    # and dragged out on the cold side of the edge.
    split=g.mad(run,.58,g.mad(v,-.006,g.mad(u,.016,.004)))
    edge=g.sub(g.add(trace,split),g.mul(bias,.72))
    line=g.remap(g.absolute(edge),.0003,.0029,.48,0.)
    spill=g.remap(g.absolute(g.add(edge,.002)),.0005,.008,.25,0.)
    amp=g.remap(g.absolute(g.add(A,.275)),.009,.127,1.,0.)
    gloss=g.mul(g.add(line,spill),g.mul(amp,g.mul(axial,open_sky)))
    window=g.mix(g.mul(gloss,g.mad(clear,-.55,1.)),window,(.057,.141,.19,1),'ADD')
    # The second return catches a narrower angle at the lower edge of
    # the pane. This small shift reaches into the dark side of the post.
    fringe=g.mad(g.sub(B,.47),.091,g.mad(run,1.16,g.add(edge,.018)))
    sweep2=g.remap(g.absolute(fringe),.002,.054,.46,0.)
    heel=g.remap(back,-.011,-.093,.17,1.)
    shear_light=g.mul(g.mul(heel,sweep2),g.remap(v,.27,.615,.0,1.))
    window=g.mix(shear_light,window,(.008,.049,.094,1),'ADD')

    # The fine edge of the high bank is distant enough to move mostly
    # with the viewing angle. Its vertically sheared return breaks into
    # short striae. A much weaker duplicate falls on the outer surface.
    # The return of fine cirrus moves aft across the crown with the
    # relative flow. Blend the edge with the real reflected bank.
    drift=g.add(trace,shear)
    azimuth=g.mad(shear,-.46,A)
    ice=g.combine(g.mad(B,.29,azimuth),g.mul(drift,3.8),.703)
    swell2=g.noise(ice,5.9,3.4,.52)
    vein=g.mad(swell2,.017,g.add(drift,-.0085))
    fork=g.mad(azimuth,.143,g.add(vein,.043))
    field=g.combine(g.mul(azimuth,.71),g.mul(fork,4.32),.11)
    fringe=g.noise(field,17.,3.7,.56)
    thread=g.noise(g.combine(azimuth,g.mul(vein,3.16),.36),68.,2.7,.55)
    rag=g.remap(g.mad(fringe,.67,g.mad(thread,.42,swell2)),.878,1.384,.045,1.)
    bunch=g.remap(g.absolute(fork),.002,.040,.82,0.)
    tail=g.remap(g.absolute(g.add(vein,.016)),.015,.077,.53,0.)
    tint=g.remap(A,-.52,-.27,.35,1.)
    fray=g.noise(g.combine(azimuth,g.mul(fork,1.14),.092),23.,4.2,.54)
    shreds=g.remap(g.mad(fray,.71,rag),.528,1.19,.03,.92)
    cloud=g.mul(g.mul(shreds,tint),g.add(bunch,tail))
    ray=g.remap(g.absolute(g.mad(thread,.0016,g.add(vein,-.0008))),.00015,.0028,1.,0.)
    ghost=g.remap(g.absolute(g.add(vein,split)),.0006,.006,.42,0.)
    w=g.mul(g.mul(g.add(ray,ghost),g.mad(fringe,1.83,-.39)),lift)
    edge=g.mad(w,g.mul(att,.74),g.mul(cloud,g.mad(att,.77,.185)))
    veil=g.remap(last,.005,.084,1.,.04)
    # Small backlit lengths of ice, sheared along the departing
    # bank. Their mirror in the rear ply is much less distinct.
    ribbon=g.combine(g.mul(azimuth,.64),g.mad(swell2,.015,g.mul(fork,4.87)),.91)
    lace=g.noise(ribbon,52.,3.8,.53)
    glints=g.remap(g.mad(lace,.82,fringe),.826,1.269,.0,1.04)
    edge=g.mad(g.mul(glints,cloud),g.mad(att,1.26,.22),g.mul(edge,.92))
    window=g.mix(g.mul(edge,veil),window,(.113,.181,.217,1),'ADD')
    # Pale blue haze in the upper arc of the far glass.
    rim=g.remap(g.absolute(g.add(H,-.054)),.003,.087,.37,0.)
    fine=g.remap(g.noise(g.combine(B,g.mul(H,5.),.74),14.,4.),.23,.74,.12,.74)
    return g.mix(g.mul(fine,rim),window,(.095,.117,.132,1),'ADD')

def fastener_return(g,e,run,spot):
    """A screw viewed through the visor. Concentric turns at the edge of
    each bore pick up light on one side, under the shadow of the head."""
    period=.078
    step=g.mul(run,1./period)
    seed=g.noise(g.math('FLOOR',step),.76,1.,.5,'1D')
    q=g.mul(g.sub(g.math('FRACT',step),g.mad(seed,.128,.438)),period)
    t=g.mad(seed,.0019,g.add(e,.0192))
    d=g.vec('LENGTH',g.combine(q,t,0.))
    gap=g.remap(d,.0037,.0078,1.,0.)
    head=g.remap(d,.0024,.00485,.87,0.)
    rim=g.remap(g.absolute(g.sub(d,.0058)),.00017,.00174,1.35,0.)
    light=g.remap(g.mad(t,-1.45,q),-.005,.006,.03,1.1)
    phi=g.mad(seed,12.66,-4.11)
    cut=g.mad(q,g.math('SINE',phi),g.mul(t,g.math('COSINE',phi)))
    nick=g.remap(g.absolute(cut),.00042,.00132,.91,0.)
    crown=g.mul(head,g.sub(1.,nick))
    bevel=g.remap(g.absolute(g.sub(cut,.00143)),.00007,.00091,.67,0.)
    turn=g.remap(g.mad(t,1.13,q),-.005,.006,.46,1.44)
    crown=g.mad(head,bevel,g.mul(crown,turn))
    relief=g.mad(rim,g.mul(light,.71),g.mul(crown,g.mul(g.mad(seed,2.26,.161),spot)))
    # The turned lip catches only a short arc of sky beside each head.
    sliver=g.remap(g.absolute(g.add(d,-.00493)),.00014,.00087,1.,0.)
    crescent=g.remap(g.mad(q,.60,t),-.0029,-.005,0.,1.)
    relief=g.mad(sliver,g.mul(crescent,g.mad(seed,2.34,.57)),relief)
    return gap,relief

def windscreen(g,X,Y,Xb,Yb,reflect):
    """Two shoulders of a fixed screen behind the sliding outer light.
    The seat on the front land must stay distinct from the rear channel
    even where the sun grazes the bevel. Ray offsets are in metres.
    """
    def band(q,centre,flat,width):
        return g.remap(g.absolute(g.sub(q,centre)),flat,width,1.,0.)
    plate=g.combine(X,Y,.4)
    patina=g.noise(plate,46.,3.2,.56)
    scuff=g.noise(plate,171.,2.3,.55)
    # Small departures from optical flatness in the pressure glazing.
    lens=g.noise(g.coord.outputs['Object'],18.,2.2,.55)
    warp=g.noise(g.coord.outputs['Object'],5.4,2.3,.42)
    drift=g.mad(lens,.0039,g.mad(warp,.009,-.00645))
    e=g.add(jamb(g,X,Y),drift)
    back=g.mad(drift,1.48,g.add(jamb(g,Xb,Yb),-.076))
    window=cold_return(g,reflect,e,back)
    # Light is cut by the deep visor surround. The foot can only be
    # seen well across the gap on the port side.
    side=band(Y,.258,.073,.399)
    lower=g.mul(band(X,.713,.018,.342),g.remap(Y,.35,.54))
    seen=g.mad(g.math('MAXIMUM',side,g.mul(lower,.60)),.93,.07)
    seen=g.mul(seen,g.remap(X,.76,1.10,1.,.094))
    # Diagonal penumbra of the outboard rib across the fixed windscreen.
    # Further back the light comes through a narrower gap. The step in
    # the shadow follows the cut in the rail, above its recessed seat.
    shadow_dist=g.mad(X,-.42,Y)
    ledge=g.remap(e,-.011,-.005,.009,0.)
    occlusion=g.remap(g.add(shadow_dist,ledge),.219,.256,1.,.155)
    grazed=g.mul(g.remap(shadow_dist,.116,.326,1.,.49),occlusion)
    seen=g.mul(seen,grazed)
    ox=g.mad(patina,.914,g.mad(scuff,.668,.221))
    seen=g.mul(seen,ox)
    # Raked front land, a hair of bounced light on the rolled corners
    # and a dark trough at the bottom of the channel.
    run=g.mad(X,.169,g.mad(Y,.977,.42))
    gap,head=fastener_return(g,e,run,ox)
    land=band(e,-.021,.018,.026)
    lip=band(e,-.0028,.0006,.0032)
    low=band(e,-.0426,.0004,.0034)
    shoulder=g.mad(g.remap(e,-.037,-.024,.14,.71),land,g.mul(low,.41))
    shade=g.mul(band(e,-.0075,.001,.0032),.67)
    face=g.mad(shoulder,g.sub(1.,g.add(shade,g.mul(gap,.92))),g.mul(head,.89))
    # A rolled edge under the fixed glass, and short interrupted seat
    # highlights. Keep the bore in shade unless it faces the light.
    patch=g.noise(g.combine(run,g.mul(e,.16),.173),16.,2.8,.49)
    skim=g.remap(g.mad(patina,.43,patch),.423,.937,.32,2.55)
    face=g.mad(lip,g.mul(skim,.64),face)
    # Bright turns on the glazing channel, seen through the laminate.
    # The undershot face reads as a dark return with reflected skylight.
    rub=g.noise(g.combine(run,g.mul(e,.28),.362),49.,2.53,.47)
    bevel=g.mad(rub,.00088,g.add(e,-.00044))
    catch=g.remap(g.mad(patch,.61,rub),.67,1.048,.036,2.71)
    face=g.mad(band(bevel,-.0011,.00025,.00159),catch,face)
    face=g.mad(band(bevel,-.0348,.00018,.00108),g.mul(catch,.51),face)
    shade=g.mul(band(e,-.0109,.00016,.00215),seen)
    window=g.mix(g.mul(shade,.60),window,(.003,.005,.008,1))
    glint=g.mul(band(e,-.0127,.00042,.00188),g.mul(seen,rub))
    window=g.mix(glint,window,(.048,.068,.081,1),'ADD')
    face=g.mad(band(e,-.0364,.0003,.00165),g.mul(skim,.38),face)
    face=g.mul(face,g.remap(g.absolute(g.sub(run,.798)),.00014,.00159,.24,1.))
    # Falloff from the shadow cast on the rail, within the reveal.
    flank=g.remap(g.mad(X,-.37,Y),-.08,.16,.47,.92)
    seen=g.mul(seen,g.mad(ox,.35,flank))
    # Partial shade from the support on the flight deck screen. A
    # narrow blue caustic travels on the return as the angles change.
    A,B,H=g.split(reflect)
    glare=g.mad(B,.14,g.mad(A,.065,H))
    tip=band(glare,.856,.0016,.027)
    hot=band(glare,.857,.00009,.0074)
    cooler=g.remap(g.mad(X,.24,Y),.198,.476,.50,1.19)
    seen=g.mul(seen,g.mad(cooler,.78,.29))
    glancing=g.mul(band(e,-.0034,.00012,.00153),g.mad(hot,1.72,tip))
    caught=g.mul(glancing,g.mul(seen,skim))
    window=g.mix(caught,window,(.302,.401,.431,1),'ADD')
    # An irregular glancing return on the dull side of the swage.
    glancing=g.mul(band(e,-.0401,.00042,.00217),g.mul(g.add(tip,.146),patch))
    window=g.mix(g.mul(glancing,seen),window,(.154,.140,.103,1),'ADD')
    shadow=g.mul(band(e,-.049,.003,.018),seen)
    window=g.mix(g.mul(shadow,.71),window,(.002,.004,.006,1))
    # Small reflected edge behind the sill is discernible only from
    # the brighter part of the opening, with independent parallax.
    return_lip=g.mad(g.sub(back,e),.117,e)
    liplight=g.mul(band(return_lip,-.058,.0007,.0037),seen)
    window=g.mix(g.mul(liplight,patch),window,(.035,.049,.053,1),'ADD')
    window=g.mix(g.mul(g.mul(face,MULLION),seen),window,(.165,.144,.108,1),'ADD')
    # Dim offset image at the bottom edge of the strip, where the
    # second ray lands on dark metal rather than on open sky.
    double=g.mad(g.sub(e,back),.237,e)
    e2=g.mad(patina,.0014,g.add(double,-.0007))
    wing=g.mad(band(e2,-.043,.00055,.005),.84,band(e2,-.031,.005,.017))
    wing=g.mul(wing,g.mul(seen,g.remap(e,-.034,-.048,0.,.71)))
    window=g.mix(wing,window,(.021,.031,.032,1),'ADD')
    # The hidden sidewall falls off rapidly into a second gasket. The
    # corner of that cut has a lower, softer glint through more glass.
    visible=g.mul(seen,g.remap(e,.001,.008))
    reveal=g.mul(band(back,.002,.006,.015),.43)
    reveal=g.mad(band(back,.011,.0012,.0044),1.17,reveal)
    reveal=g.mad(band(back,-.008,.0003,.0034),.37,reveal)
    reveal=g.mul(reveal,g.remap(Y,.062,.379,.25,.93))
    # Foam backing darkens the recess. A weak displaced image of the
    # bright edge returns from the rear polished face.
    trough=g.mul(band(back,-.024,.004,.019),visible)
    window=g.mix(g.mul(trough,.42),window,(.002,.006,.010,1))
    reveal=g.mad(band(back,.015,.00015,.0021),g.mul(skim,.68),reveal)
    reveal=g.mul(reveal,g.remap(patch,.29,.69,.69,1.20))
    reveal=g.mul(reveal,g.remap(patina,.281,.728,.63,1.27))
    # The inner rebate recedes unevenly. An amber glint at its lip
    # is displaced into the glass by the thickness of the inner ply.
    plate=g.mul(band(back,-.006,.00038,.002),g.mul(visible,skim))
    window=g.mix(plate,window,(.076,.059,.040,1),'ADD')
    window=g.mix(g.mul(visible,reveal),window,(.076,.095,.104,1),'ADD')
    # Ghost of the brightest edge on the inside of the glass.
    ear=g.mul(band(g.mad(drift,.65,back),.021,.00055,.0036),visible)
    window=g.mix(g.mul(ear,g.mad(tip,.76,.36)),window,(.049,.071,.081,1),'ADD')
    echo=g.mul(band(g.mad(drift,.87,e),.0065,.0005,.0054),g.mul(visible,skim))
    window=g.mix(echo,window,(.031,.044,.053,1),'ADD')
    # A second image down inside the laminate, displaced along the view.
    ghost=g.mad(g.sub(e,back),-.21,e)
    thread=g.mul(band(ghost,-.007,.0009,.0042),visible)
    return g.mix(thread,window,(.029,.043,.056,1),'ADD')


def underglass(g,s,uv,reflect,tangents):
    """Virtual screen on the alloy ramp below us, and the return inside the cut.

    Direction-dependent offset of the screen translates into a very slow arc
    crossing the glass. The buried edge has much less travel after refraction.
    """
    incoming=g.geom.outputs['Incoming']
    x,y,n=tangents
    along=lambda axis: g.vec('DOT_PRODUCT',incoming,tuple(base.JET_MATRIX@axis))
    dx,dy,dz=along(x),along(y),along(n)
    # UV in approx. physical units, including the rake at the aft end.
    u,v,_=g.split(uv)
    v=g.mul(v,.53)
    u=g.mul(u,1.055)
    # Look through the relieved opening to the original fixed windscreen.
    q=g.math('DIVIDE',-PLANE,g.math('MAXIMUM',.29,dz))
    X,Y=g.mad(q,dx,u),g.mad(q,dy,v)
    qb=g.mul(q,1.+REVEAL/PLANE)
    Xb,Yb=g.mad(qb,dx,u),g.mad(qb,dy,v)
    depth=windscreen(g,X,Y,Xb,Yb,reflect)
    # Edge cut, at a different depth. The light comes in at a slant.
    q=g.math('DIVIDE',-STACK,g.math('SQRT',g.mad(dz,dz,1.25)))
    xx,yy=g.mad(q,dx,u),g.mad(q,dy,v)
    def margin(x,y):
        return g.sm(g.sm(x,g.sub(1.055,x),.05),g.sm(y,g.sub(.53,y),.05),.100)
    inner=margin(xx,yy)
    outer=margin(u,v)
    e=g.sm(g.add(inner,-.013),g.add(outer,-.012),.009)
    back=g.remap(e,-.008,.011,.16,1.)
    warm_edge=g.remap(g.absolute(g.add(e,.001)),.0002,.0027,.29,0)
    depth=g.mix(back,(.005,.009,.012,1),depth)
    depth=g.mix(warm_edge,depth,(.102,.086,.054,1),'ADD')
    depth=behind_lip(g,inner,outer,depth)
    return ply_margin(g,u,v,xx,yy,inner,outer,depth),outer,back

def ply_margin(g,u,v,x,y,inner,outer,depth):
    """Bond line in the stack and two fine foils under the free face.

    The glass is cut to a radius. Distance to that cut is shared by
    the polished return and the narrow amber boundary of the adhesive.
    Foils are seen through a shallower portion of the wedge.
    """
    p=g.coord.outputs['Object']
    old=g.noise(p,27.,3.2,.55)
    flecks=g.noise(p,274.,2.5,.60)
    wave=g.mad(old,.018,g.mad(flecks,.003,-.0105))
    valley=g.sm(g.add(inner,.004),outer,.006)
    edge=g.add(valley,wave)
    clear=g.remap(edge,.015,.030,1.,0.)
    haze=g.remap(g.add(old,g.mul(flecks,.30)),.36,.928,.04,.79)
    stain=g.mul(clear,haze)
    depth=g.mix(g.mul(stain,.64),depth,(.055,.048,.033,1))
    bevel=g.remap(g.absolute(g.sub(edge,.023)),.00037,.0028,1.,0.)
    depth=g.mix(g.mul(bevel,g.mul(haze,.46)),depth,(.095,.077,.056,1),'ADD')
    # Two thin dull heater contacts along opposite cut edges. Taper
    # towards each end at the turn into the corner.
    across=g.mad(v,.78,g.mul(y,.22))
    along=g.mad(u,.78,g.mul(x,.22))
    across=g.math('MINIMUM',across,g.sub(.53,across))
    z=g.add(across,-.0192)
    foil=g.remap(g.absolute(z),.00039,.00094,1.,0.)
    return_edge=g.remap(g.absolute(g.add(z,.0016)),.0002,.00078,.38,0.)
    pad=g.remap(g.absolute(g.sub(along,.527)),.410,.458,.0,.48)
    pad=g.mul(pad,g.remap(g.absolute(z),.00145,.0025,1.,0.))
    ends=g.remap(g.absolute(g.sub(along,.524)),.443,.446,1.,0.)
    strength=g.mul(g.mul(ends,g.add(pad,g.add(foil,return_edge))),g.mad(old,.76,.19))
    # At the ends a short piece of the folded foil is slightly wider
    # under the darker resin. Its outline softens through two surfaces.
    seat=g.sub(g.absolute(g.sub(along,.524)),.441)
    terminal=g.remap(g.absolute(seat),.004,.0065,1.,0.)
    base=g.remap(g.absolute(g.add(z,.001)),.0018,.0036,1.,0.)
    depth=g.mix(g.mul(terminal,base),depth,(.049,.039,.026,1))
    point=g.remap(g.absolute(g.add(seat,.00054)),.00056,.0019,1.,0.)
    strength=g.mad(g.mul(base,point),g.mul(flecks,.96),strength)
    return g.mix(strength,depth,(.203,.144,.070,1),'ADD')

def behind_lip(g,inner,outer,depth):
    """Quiet secondary reflection on the buried bevel. The rear return
    separates from the seal as the viewing angle increases at a corner."""
    tex=g.coord.outputs['Object']
    tarnish=g.noise(tex,24.,3.)
    mask=g.remap(g.sub(outer,inner),.002,.014,0,1)
    ragged=g.mad(tarnish,.00094,-.00047)
    cut=g.sub(g.add(inner,ragged),.0091)
    line=g.remap(g.absolute(cut),.00018,.00172,.74,0)
    bevel=g.remap(g.absolute(g.add(cut,.00056)),.0019,.0045,.18,0)
    rim=g.mul(g.add(line,bevel),g.mul(tarnish,mask))
    return g.mix(rim,depth,(.125,.139,.128,1),'ADD')

def edging(g,p,tex,deep,edge,arc,side):
    """Fine dry whitings by the rubber, cleaning haze and the ends of cloth
    swipes. The long field is quiet. A glancing reflection reveals the arcs."""
    from region_visor_wear import wear
    rim,pit,scratch=wear(g,side,edge)
    fine=g.noise(tex,81.,3)
    crumb=g.noise(tex,514.,2,.54)
    chalk=g.remap(crumb,.692,.818,0,1)
    foot=g.remap(edge,.011,.069,1,0)
    delta=g.mad(fine,.020,-.010)
    dirt=g.remap(g.add(edge,delta),.011,.030,1,0)
    pause=g.remap(fine,.41,.78,.10,.89)
    speck=g.mul(chalk,g.add(g.mul(foot,.80),g.mul(pause,.252)))
    trail=g.add(g.mul(dirt,pause),speck)
    # A restrained difference of roughness between the ply and the coat.
    rough=g.mad(fine,.024,g.mad(arc,.089,.033))
    rough=g.add(rough,g.mul(trail,.28))
    rough=g.mad(g.add(pit,rim),.34,g.mad(scratch,.21,rough))
    g.connect(rough,p.inputs['Roughness'])
    g.connect(g.mad(rough,.83,.024),p.inputs['Coat Roughness'])
    cloud=g.mix(g.mul(dirt,pause),deep,(.022,.019,.016,1),'ADD')
    grain=g.mix(speck,cloud,(.109,.109,.093,1),'ADD')
    # Vary pressure along the wiping path. Minute interrupted polishing
    # lines scatter light even in the portions facing deep blue.
    wash=g.noise(g.vec('MULTIPLY',tex,(.45,1.27,.96)),18,3,.54)
    haze=g.mul(g.remap(wash,.38,.78,0,1),g.mul(pause,.48))
    film=g.mix(haze,grain,(.013,.017,.019,1),'ADD')
    # A few buffing streaks run parallel to the inside lip. They stop
    # well short of the main polished field. Grazing sky picks them up.
    along=g.mad(wash,.005,g.add(edge,-.0025))
    fibres=g.noise(along,819.,1.7,.55,'1D')
    reveal=g.mul(g.remap(edge,.024,.065,1.,0.),g.remap(wash,.486,.729))
    wax=g.mul(reveal,g.remap(fibres,.49,.85,.015,.73))
    film=g.mix(g.mul(wax,g.mad(crumb,.73,.34)),film,(.048,.046,.036,1),'ADD')
    a,b,h=g.split(g.coord.outputs['Reflection'])
    rake=g.remap(g.mad(a,.18,b),.26,.515,.413,.86)
    film=g.mix(g.mul(arc,rake),film,(.052,.059,.055,1),'ADD')
    film=g.mix(g.mul(pit,.82),film,(.005,.006,.012,1))
    film=g.mix(rim,film,(.220,.240,.228,1),'ADD')
    return g.mix(scratch,film,(.082,.100,.109,1),'ADD')

def polish(g,s,uv,sweeps):
    """Localized nested cleaning arcs, with fine tracks dying at different points."""
    xy=g.vec('MULTIPLY',uv,(1.055,.53,0.))
    stroke=0.
    broken=g.noise(xy,72.,2.,.55)
    hand=g.mad(g.noise(xy,16.,1.7,.38),.0025,-.00125)
    pressure=g.remap(g.noise(xy,24.,1.6,.58),.29,.72,.38,1.38)
    for j,(side,x,y) in enumerate(sweeps):
        if side!=s: continue
        p=(x*1.055,y*.53,0)
        center=(p[0]+.29*cos(2.0+4*j),p[1]+.29*sin(2.0+4*j),0.)
        q=g.vec('DISTANCE',xy,center)
        wipe=g.vec('DISTANCE',xy,p)
        fall=g.remap(wipe,.052,.217,1,0)
        smudge=g.remap(g.absolute(g.add(q,-.29)),.009,.086,1,0)
        thread=g.noise(g.add(q,hand),422,1.3,.55,'1D')
        tip=g.mul(g.remap(thread,.38,.81,.025,1.0),g.remap(broken,.36,.751,.035,1.96))
        stroke=g.mad(g.mul(fall,smudge),tip,stroke)
    return g.mul(stroke,pressure)

def filaments(g,R):
    """Angular sky return on the inner ply. Use bearing around the direction
    of flight, continuous from the far opening to the near one. South edge
    of a sheared bank crossing a small, curved field of view. The banks,
    split tip, and fibres all travel with the same phase, in C frames."""
    x,y,z=g.split(R)
    phase=sweep(g,'Ice phase, C frames',CLOUD_KEYS)
    base.flight_keys(g.t).name=g.m.name+' | Reflected ice'
    u=g.math('ARCTAN2',x,z)
    v=g.sub(g.mad(y,1.96,.334),phase)
    # Cycles holds an animated Value fixed over a shutter. Approximate the
    # half-frame exposure here (phase advances .04 to .13 per frame).
    step=g.remap(phase,.11,1.8,.0068,.0225)
    a=ice_sample(g,u,g.sub(v,step))
    b=ice_sample(g,u,v)
    c=ice_sample(g,u,g.add(v,step))
    reflected=g.mul(g.mad(g.add(a,c),.24,g.mul(b,.52)),GHOST)
    return reflected,phase

def ice_sample(g,u,v):
    # The high bright edge gives way to a looser, split tail.
    lean=g.mad(u,-.308,v)
    sheet=g.combine(u,g.mul(v,.66),.152)
    fold=g.mad(g.noise(sheet,6.3,3.6,.52),.263,-.1315)
    # Shear a broad, curled tongue away from the blanket. In projection
    # a hook thins into long fibres. Its origin stays in reflected space.
    tongue=g.remap(g.absolute(g.add(u,.178)),0.,.241,.154,0.)
    edge=g.add(lean,g.add(tongue,g.mul(fold,.78)))
    drift=g.mad(u,-.36,g.add(g.mul(fold,.32),v))
    lay=g.combine(g.mad(v,.31,u),g.mul(drift,1.31),.404)
    ruffle=g.noise(lay,17.,3.4,.57)
    fur=g.mad(ruffle,.119,-.0595)
    q=g.add(edge,fur)
    shoulders=g.remap(q,-.008,.262)
    haze=g.remap(q,-.124,.156)
    bulk=g.mad(shoulders,.55,g.mul(haze,.45))
    lip=g.remap(g.absolute(g.add(q,-.025)),.004,.109,.57,0.)
    split=g.remap(g.absolute(g.add(u,.414)),.003,.258,.162,.008)
    tear=g.add(g.mad(fold,.46,drift),g.add(split,g.mul(fur,.61)))
    strand=g.remap(g.absolute(tear),.008,.085,1.19,0.)
    fibre=g.noise(g.combine(g.mul(u,.44),g.mul(tear,1.89),.52),37.,2.68,.53)
    tip=g.mul(strand,g.remap(g.add(fibre,ruffle),.644,1.3,.11,1.04))
    # Local shear curls one length of the torn edge back over itself.
    # Rotate its coordinates more at the centre than along the free end.
    sx=g.mad(u,1.11,.316)
    sy=g.mad(fold,.49,g.add(lean,.075))
    radius=g.vec('LENGTH',g.combine(sx,sy,0.))
    turn=g.remap(radius,.019,.245,2.77,0.)
    a,b=g.math('SINE',turn),g.math('COSINE',turn)
    run=g.mad(sx,b,g.mul(sy,a))
    folded=g.sub(g.mul(sy,b),g.mul(sx,a))
    trail=g.combine(g.mul(run,.55),g.mul(folded,1.7),.337)
    flake=g.noise(trail,27.,3.4,.56)
    hollow=g.mad(flake,.028,g.mad(fur,.69,folded))
    lip2=g.remap(g.absolute(g.add(hollow,.023)),.003,.052,1.,0.)
    curl=g.mul(lip2,g.remap(run,-.18,.081,.0,1.))
    curl=g.mul(curl,g.remap(run,.158,.303,1.,0.))
    curl=g.mul(curl,g.remap(g.add(flake,ruffle),.59,1.32,.08,1.62))
    # Leading edge enters near the end of S3.
    leading=g.remap(lean,2.93,1.69)
    # Only a short patch on each branch rolls towards the light.
    roll=g.remap(g.noise(sheet,3.9,2.45,.57),.333,.662,.51,1.62)
    body=g.mad(g.mad(tip,.87,lip),roll,bulk)
    cirrus=g.noise(g.combine(u,g.mul(drift,1.47),.16),9.4,3.9,.54)
    gain=g.remap(g.mad(ruffle,.67,g.mad(fibre,.52,cirrus)),.778,1.492,.105,1.06)
    # Keep the far milk smooth. More structure resolves as the near edge
    # comes down to the crown, then thins into air.
    depth=g.remap(lean,.085,.77,1.,.46)
    broad=g.mad(g.noise(sheet,3.08,2.7,.47),1.34,-.064)
    ice=g.mad(g.sub(gain,broad),depth,broad)
    density=g.mad(body,ice,g.mul(curl,1.15))
    # Compress the overlapping soft strands without a flat white cap.
    value=g.math('DIVIDE',density,g.mad(density,.257,.842))
    return g.mul(value,leading)

def comb(g,s,phase):
    """The last narrow streamers under the return from the whole bank.

    The narrowing fringe passes over traces of polishing compound and
    reveals dry grain for a few frames. Use the shutter length as a
    minimum fall-off along the flow so the fine edges do not strobe.
    """
    u,v,_=g.split(g.coord.outputs['UV'])
    t=g.mad(phase,1.04,-1.17 if s==1 else -.69)
    position=g.sub(u,t)
    streak=g.noise(g.combine(g.mul(position,.103),v,.272),68.,2.76,.56)
    spot=g.noise(g.combine(g.mul(u,.94),v,.664),401.,1.6,.52)
    faint=g.mad(streak,.65,g.mul(spot,.64))
    dust=g.remap(faint,.48,.956,.04,1.07)
    sum_=0.
    for mid,width,delay,dy in ((.209,.019,.079,.091),(.279,.052,-.16,.124),
                               (.614,.033,-.32,-.081),(.678,.012,-.264,-.084)):
        x=g.add(position,-delay)
        y=g.mad(x,dy,g.sub(v,mid))
        smooth=g.remap(g.absolute(y),width*.04,width,1.,0.)
        across=g.mul(g.remap(x,-.50,-.075),g.remap(x,.007,.184,1.,0.))
        sum_=g.mad(smooth,across,sum_)
    return g.mul(g.mul(sum_,dust),.093)

def triplex(s,tangents,sweeps):
    m=base.part('HighLight',s).data.materials[0].copy()
    m.name='VISOR_EMIT_'+('P' if s<0 else 'S')+'_Triplex'
    g=Graph(m)
    p=g.p
    uv=g.coord.outputs['UV']
    R=g.coord.outputs['Reflection']
    deep,edge,trans=underglass(g,s,uv,R,tangents)
    arc=polish(g,s,uv,sweeps)
    fragment,phase=filaments(g,R)
    streamers=comb(g,s,phase)
    mask=g.mul(g.add(fragment,streamers),trans)
    tint=g.mix(g.mul(mask,.66),deep,(.289,.374,.439,1))
    # Light already scattered by the overhead ice is not multiplied by
    # the shadow on the aeroplane. It contributes to camera rays only.
    m.cycles.emission_sampling='NONE'
    camera=g.node('LightPath').outputs['Is Camera Ray']
    p.inputs['Emission Color'].default_value=(.76,.892,1.,1.)
    g.connect(g.mul(g.mul(mask,camera),ICE_RADIANCE),p.inputs['Emission Strength'])
    field=edging(g,p,g.coord.outputs['Object'],tint,edge,arc,s)
    g.connect(field,p.inputs['Base Color'])
    # The front polished surface turns the reflection slightly further
    # than the buried second one. Both sample real sky and overhead LIFE.
    x,y,n=tangents
    a,b,h=g.split(uv)
    axis=tuple(base.JET_MATRIX@(x*.012-y*.031))
    deviation=g.mad(g.sub(b,a),.6,.88)
    offset=g.vec('SCALE',axis,None,None,deviation)
    outer=g.vec('NORMALIZE',g.vec('ADD',offset,g.geom.outputs['Normal']))
    g.connect(outer,p.inputs['Coat Normal'])
    p.inputs['Metallic'].default_value=.245
    p.inputs['Coat Weight'].default_value=.88
    p.inputs['Coat Tint'].default_value=(.956,.975,.991,1)
    g.lay_out()
    return m
