"""Surface work at the port. Packed, assembly-space stencil tied to the
actual stud positions, plus the scratch channel from CC0 painted metal.
No shader depends on camera, frame, renderer, or external Python.
"""
import bpy, assets, numpy as np
from math import pi
import shared as s

SEED=196907163
X0,Z0=-.117,-.431
DX,DZ=.255,.767
# In m, in the plane of the *outer* facing. Each trail starts just
# beneath a clip or fastener. The main drains have a drying line.
TRAILS=((.048,.203,.041,.0028),(.065,.162,.061,.0024),
        (.025,.110,.074,.0029),(.029,.027,.108,.0019),(.046,-.255,.080,.0038))
OIL=((.073,-.182,.0235,.0047),(.054,.221,.0228,.0043))


def stencil(studs):
    """Two packed maps at about 1 sample per camera pixel. Water migrates
    down from the bolt pads and P-clips. The newest red follows the brush,
    stopping short of the old paint under the rim of each washer.
    """
    rng=np.random.default_rng(SEED)
    w,h=736,2208
    f=np.float32
    x=np.linspace(X0,X0+DX,w,dtype=f)[None,:]
    z=np.linspace(Z0,Z0+DZ,h,dtype=f)[:,None]
    def grit(pixels,vertical=1):
        v1=np.arange(w,dtype=f)/pixels
        v2=np.arange(h,dtype=f)/(pixels*vertical)
        ix,iy=v1.astype('i'),v2.astype('i')
        fx,fy=v1-ix.astype('f'),(v2-iy.astype('f'))[:,None]
        rows=rng.standard_normal((iy[-1]+2,ix[-1]+2),dtype=f)
        r=rows[:,ix]*(1-fx)+rows[:,ix+1]*fx
        return r[iy,:]*(1-fy)+r[iy+1,:]*fy
    def unit(a):
        return np.clip(a,0.,1.)
    fine=grit(1.1)
    cobble=grit(5.7)
    chalk=grit(16,1.43)
    g=.31*fine+.44*cobble+.31*chalk+.29*grit(35)
    long=.43*grit(2,15)+.29*grit(5,22)+.51*grit(21,16)
    d=.53+.20*long+.12*g
    dirt=np.maximum(0,.12+g*.14+long*.085)
    salt=np.maximum(0,(d-.81)*.23)
    wear=np.zeros_like(dirt)
    rust=wear.copy()
    brush=wear.copy()
    oil=wear.copy()
    # Residue below the reveal and a collecting edge inside the shims.
    for y in (.165,-.125):
        dirt+=np.exp(-np.abs(z-y+g*.0026)*114)*.61
        rust+=np.exp(-np.abs(z-y+.006+g*.0034)*190)*unit(.31+.37*long)
    # Three hand sized overcoats. Bristle fingers along the dry edge.
    for u,v,rx,rz,slope in (
            (.058,.249,.039,.061,-.19),
            (-.0008,.013,.053,.038,.31),
            (.053,-.231,.040,.075,.14)):
        a=x-u-(z-v)*slope
        b=z-v
        edge=1.-(a/rx)**4-(b/rz)**4
        coat=unit((edge+.22*g+.21*long+.24*chalk)*3)
        brush+=coat*unit(.44+.25*long+.12*g)
    # Raised rust lips and oxide wash. Each bolt's scar is only a partial
    # circle. The new head covers the displaced print of its predecessor.
    fast=[(u,v,.021) for u,v in studs]
    fast+=[(-.060,-.163,.021),(-.052,.218,.021),
           (.042,.065,.014),(.041,-.033,.014),(-.061,.112,.014),(-.094,-.093,.014),
           (.024,.119,.009),(.029,.037,.009),(.024,-.081,.009),
           (-.016,.180,.017),(-.015,-.163,.017)]
    for i,(u,v,r) in enumerate(fast):
        # Work only in the neighbourhood of this fixing.
        s0=(np.abs(z[:,0]-v)<.16)
        s1=(np.abs(x[0]-u)<.047)
        area=np.s_[np.flatnonzero(s0)[0]:np.flatnonzero(s0)[-1]+1,
                   np.flatnonzero(s1)[0]:np.flatnonzero(s1)[-1]+1]
        dx=x[:,s1]-u
        h0=v-z[s0,:]
        local=g[area]
        flow=long[area]
        rad=np.hypot(dx,h0)
        halo=unit((r+.010-rad+.0041*local+.0014*flow)*103)
        dirt[area]+=halo*.87
        brush[area]*=unit((rad-r+.0024*local)*86)
        rim=np.abs(rad-r-.0022+.0011*local)
        stain=unit(.64+local*.70+flow*.14+h0*12.)
        rust[area]+=unit(1.3-rim*202)*stain*.79
        if i in (0,1,2,6,7):
            # Washed metal crescents left by a turning wrench.
            turn=np.arctan2(dx,h0)
            swipe=np.cos(2*turn+i*2.272)
            dist=np.abs(rad-r-.0062+.00038*local-.0017*swipe)
            wear[area]+=unit(1.1-dist*975)*unit(swipe*2.1-1.+.55*local)
        if i in (3,8,13): continue
        drop=rng.uniform(.049,.143)
        width=rng.uniform(.0031,.0072)
        frac=unit((h0-r*.46)/drop)
        w0=width*(1.17-.90*frac)
        sep=dx+rng.uniform(-.009,.008)+h0*rng.uniform(-.038,.034)+.0012*flow
        streak=unit((1.-frac)*2.5+.14*flow)*unit((h0-r*.45)*100)
        plume=np.exp(-np.abs(sep/w0))
        rust[area]+=plume*streak*unit(.64+.48*flow+.33*local)
        dirt[area]+=plume*streak*.62
    for u,v,r,thickness in OIL:
        rad=np.hypot(x-u-.002,z-v+.005)+.00168*g+.0011*long
        smear=unit((r+thickness-rad)*611)
        oil+=smear*unit(.71-(z-v)*22+g*.18)
        dirt+=np.exp(-np.abs((rad-r-thickness)*940))*.55
    for u,v,dist,width in TRAILS:
        frac=(v-z)/dist
        length=unit(1.18-frac+long*.21)*(frac>0)*(frac<1.2)
        trace=np.abs(x-u+.00041*g+.00121*long+.001*frac)
        border=np.exp(-np.abs(trace-width*(length+.38))*1082)
        center=unit(1.3-trace/width)
        dirt+=center*length*.46
        salt+=(border*.43+center*.13)*length*unit(.77+.51*g+.35*long)
    # Abrasion follows the cut profile, including the sloping returns.
    # Low spots retain red primer beside the chipped, exposed steel.
    def burnish(edge,z0,z1,span):
        r=np.abs(x-edge)
        band=unit((z-z0)*220)*unit((z1-z)*220)
        m=1.-r/span+.26*g+.28*chalk+.12*long
        rust[:]+=unit((m-.18)*1.9)*band
        wear[:]+=unit((m-.65)*3.7)*band
    burnish(.082,.191,.281,.010)
    burnish(.060,-.113,.156,.0062)
    burnish(.097,-.309,-.185,.0093)
    burnish(.074+(-z-.130)*.41,-.185,-.130,.010)
    burnish(.097-(.029/.040)*(-z-.306),-.346,-.306,.014)
    for u,v,dx,dz in ((.083,.192,.014,.021),(.063,-.116,.009,.024),(.099,-.183,.019,.029)):
        r=((x-u)/dx)**2+((z-v)/dz)**2
        patch=unit(1.26-r+g*.73)
        dirt+=patch*.85
        wear+=unit((patch-.43)*2.6)
    # Carbon dust down the low end, mostly wiped off the fresh paint.
    dirt+=unit((-z-.118+.027*chalk)*4.3)*(.40+.09*g)
    def pack(label,channels):
        data=unit(np.stack((*channels,np.ones_like(dirt)),axis=-1)).astype('f')
        im=bpy.data.images.new('STEEL_'+label,width=w,height=h,alpha=False)
        im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set(data.ravel())
        im.update()
        im.pack()
        return im
    return pack('Gasket scuffs',(dirt,salt,wear)),pack('Touch up',(brush,rust,oil))


class Surface:
    def __init__(self,mat):
        nt=mat.node_tree
        self.nt=nt
        self.bs=nt.nodes.get('Principled BSDF')
        self.tc=next(n for n in nt.nodes if n.type=='TEX_COORD')
        self.link=nt.links.new
    def node(self,t,x,y):
        n=self.nt.nodes.new('ShaderNode'+t)
        n.location=(x,y)
        return n
    def attach(self,p,q):
        if isinstance(p,bpy.types.NodeSocket):self.link(p,q)
        else:q.default_value=p
    def mix(self,x,y,fac,left,right,mode='MIX'):
        n=self.node('MixRGB',x,y)
        n.blend_type=mode
        for i,p in enumerate((fac,left,right)):self.attach(p,n.inputs[i])
        return n.outputs[0]
    def op(self,x,y,op,*args):
        n=self.node('Math',x,y)
        n.operation=op
        for i,p in enumerate(args):self.attach(p,n.inputs[i])
        return n.outputs[0]
    def noise(self,x,y,scale):
        n=self.node('TexNoise',x,y)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=4.
        n.inputs['Roughness'].default_value=.64
        self.link(self.tc.outputs['Object'],n.inputs[0])
        return n.outputs[0]
    def relief(self,x,y,source,strength,dist,invert=False):
        n=self.node('Bump',x,y)
        n.inputs['Distance'].default_value=dist
        n.inputs['Strength'].default_value=strength
        n.invert=invert
        self.link(source,n.inputs['Height'])
        self.link(self.bs.inputs['Normal'].links[0].from_socket,n.inputs['Normal'])
        self.link(n.outputs[0],self.bs.inputs['Normal'])


def paint(mat,layer,stains,par):
    """Paint over red oxide and several older coats. Scores and scuffs down
    to dull zinc. White bloom gathers on the slow outer edges of the water."""
    g=Surface(mat)
    metal=assets.image(assets.path('acg_paintedmetal004','metal'),'Non-Color')
    if not metal.name.startswith('STEEL_') and metal.users==0:
        metal.name='STEEL_Flaked alkyd'
        metal.pack()
    bs=g.bs
    g.tc.object=par
    uv=g.node('VectorMath',-1745,1306)
    uv.operation='MULTIPLY_ADD'
    # Oblique projection keeps a real scale on both cut edges and flanges.
    ref=(.023,.047,.044)[layer]
    uv.inputs[1].default_value=(1/DX,1,1/DZ)
    uv.inputs[2].default_value=(-X0/DX,0,-Z0/DZ)
    g.link(g.tc.outputs['Object'],uv.inputs[0])
    sep=g.node('SeparateXYZ',-1520,1306)
    comb=g.node('CombineXYZ',-1300,1306)
    g.link(uv.outputs[0],sep.inputs[0])
    if layer==0:
        # Both mill flanges are stepped back from the exposed shoulder.
        # Register the centre shim with its own two fixing rows.
        top=g.op(-2020,2030,'GREATER_THAN',sep.outputs[2],(.163-Z0)/DZ)
        low=g.op(-2020,1760,'LESS_THAN',sep.outputs[2],(-.121-Z0)/DZ)
        ref=g.op(-1810,1930,'MULTIPLY_ADD',top,-.0083,
                 g.op(-1800,1770,'MULTIPLY_ADD',low,-.0092,ref))
    shift=g.op(-1550,1683,'SUBTRACT',sep.outputs[1],ref)
    g.link(g.op(-1488,1732,'MULTIPLY_ADD',shift,.73/DX,sep.outputs[0]),comb.inputs[0])
    g.link(g.op(-1278,1735,'MULTIPLY_ADD',shift,-.47/DZ,sep.outputs[2]),comb.inputs[1])
    stencil=g.node('TexImage',-1100,1306)
    stencil.extension='CLIP'
    stencil.image=stains[0]
    g.link(comb.outputs[0],stencil.inputs[0])
    masks=g.node('SeparateColor',-790,1306)
    g.link(stencil.outputs[0],masks.inputs[0])
    dirt,salt,chip=masks.outputs[:3]
    history=g.node('TexImage',-1100,2250)
    history.extension='CLIP'
    history.image=stains[1]
    g.link(comb.outputs[0],history.inputs[0])
    channels=g.node('SeparateColor',-790,2220)
    g.link(history.outputs[0],channels.inputs[0])
    brush,rust,oil=channels.outputs[:3]

    v=g.node('VectorMath',-1406,690)
    v.operation='MULTIPLY_ADD'
    v.inputs[1].default_value=(2.1,2.1,1.75)
    v.inputs[2].default_value=(.12+layer*.294,.391+layer*.22,.21+layer*.235)
    g.link(g.tc.outputs['Object'],v.inputs[0])
    pat=g.node('TexImage',-1163,690)
    pat.image=metal
    pat.projection='BOX'
    pat.projection_blend=.085
    g.link(v.outputs[0],pat.inputs[0])
    bare=g.op(-804,691,'MULTIPLY_ADD',pat.outputs[0],.62,chip)
    bare.node.use_clamp=True
    # Lightly chalked alkyd over the brown mill coat, then lifting rust,
    # scuffed back to a lower satin. Keep the wet arc quite distinct.
    old=g.mix(-593,2190,brush,mat.diffuse_color,s._rgba('853F2A'))
    blister=g.mix(-381,1922,rust,old,s._rgba('AE5D2E'))
    soot=g.mix(-132,1630,dirt,blister,(.245,.282,.307,1),'MULTIPLY')
    baremetal=g.mix(139,1450,bare,soot,s._rgba('595552' if layer==0 else '73706B'))
    stain=g.mix(361,1349,oil,baremetal,(.18,.21,.24,1),'MULTIPLY')
    g.link(g.mix(593,1236,salt,stain,s._rgba('B1A58B')),bs.inputs['Base Color'])
    g.link(g.op(-573,504,'MULTIPLY_ADD',bare,.69,.10),bs.inputs['Metallic'])
    r=g.op(-338,443,'MULTIPLY_ADD',rust,.19,bs.inputs['Roughness'].links[0].from_socket)
    r=g.op(-124,630,'MULTIPLY_ADD',bare,-.025 if layer==0 else -.12,r)
    r=g.op(144,638,'MULTIPLY_ADD',dirt,-.085,r)
    g.link(g.mix(353,592,oil,r,(.16,.16,.16,1)),bs.inputs['Roughness'])
    raised=g.op(237,369,'MULTIPLY_ADD',rust,-.44,bare)
    g.relief(474,236,raised,.71,.00042,True)


def patina(mat,depth=.00014):
    """Cloudy oxidisation and finer pitting. Leave hot highlights broken."""
    g=Surface(mat)
    hue=mat.diffuse_color[:3]
    clouds=g.noise(-1180,650,72)
    pocks=g.noise(-1400,1028,652)
    v=g.op(-885,735,'MULTIPLY',clouds,pocks)
    f=g.op(-661,705,'MULTIPLY_ADD',v,2.4,-.13)
    low=tuple(c*.48 for c in hue)+(1.,)
    high=tuple(c*1.28 for c in hue)+(1.,)
    g.link(g.mix(-350,770,f,low,high),g.bs.inputs['Base Color'])
    r=g.op(-714,1010,'MULTIPLY_ADD',v,-.84,mat.roughness+.23)
    g.link(r,g.bs.inputs['Roughness'])
    pit=g.op(-527,492,'LESS_THAN',pocks,.295)
    g.relief(-128,342,pit,.54,depth,True)


def tool_marks(mat):
    """Faint turned grain on lathed caps, centred on the individual fastener.
    The generated coordinates keep it registered with each bolt blank.
    """
    g=Surface(mat)
    center=g.node('VectorMath',-1170,-627)
    center.operation='SUBTRACT'
    center.inputs[1].default_value=(.5,.5,.5)
    g.link(g.tc.outputs['Generated'],center.inputs[0])
    rings=g.node('TexWave',-856,-633)
    rings.wave_type='RINGS'
    rings.rings_direction='Y'
    rings.inputs['Scale'].default_value=14.
    rings.inputs['Distortion'].default_value=1.28
    rings.inputs['Detail Scale'].default_value=5.
    g.link(center.outputs[0],rings.inputs[0])
    line=rings.outputs['Fac']
    r=g.bs.inputs['Roughness']
    delta=g.op(-517,-665,'MULTIPLY_ADD',line,.089,-.043)
    g.link(g.op(-314,-748,'ADD',r.links[0].from_socket,delta),r)
    g.relief(17,-455,line,.33,.000026)


def _roll_tint(g,rand,stops):
    """Set by length of stock, not per face. The upper tenth has chalked."""
    ramp=g.node('ValToRGB',-730,862)
    ramp.color_ramp.interpolation='LINEAR'
    es=ramp.color_ramp.elements
    for i,(p,col) in enumerate(stops):
        q=es[i] if i<2 else es.new(p)
        q.position=p
        q.color=(*col,1)
    g.link(rand,ramp.inputs[0])
    return ramp.outputs[0]


def weather(b,mat,ferrous):
    """Rain caught in the splice pack bleeds from the bottom of the joint.
    Use metre-scale flow here. These faces usually get about 20 pixels/m."""
    g=Surface(mat)
    bs=g.bs
    old=bs.inputs['Base Color'].links[0].from_socket
    rough=bs.inputs['Roughness'].links[0].from_socket
    geo=g.node('NewGeometry',-2140,1350)
    sep=g.node('SeparateXYZ',-1897,1340)
    g.link(geo.outputs['Position'],sep.inputs[0])
    # Local length of stock, from soft grey primer to renewed and sunstruck.
    roller=geo.outputs['Random Per Island']
    tints=((.00,(.21,.55,.87)),(.038,(.23,.49,.68)),
           (.043,(.34,.24,.27)),(.164,(.49,.35,.27)),
           (.18,(.53,.40,.35)),(.55,(.72,.54,.45)),
           (.866,(.93,.73,.56)),(.882,(.885,1.03,.92)),
           (1.,(.95,1.58,1.64))) if ferrous else (
           (.0,(.23,.247,.28)),(.19,(.39,.46,.50)),
           (.75,(.762,.792,.86)),(1.,(1.14,1.,.868)))
    tint=_roll_tint(g,roller,tints)
    col=g.mix(-366,869,1.,old,tint,'MULTIPLY')
    # Girder overhang shields the top few cm of each colour on the way down.
    h=g.op(-1667,1318,'SUBTRACT',b.LEVELS[4]+.035,sep.outputs['Z'])
    fall=g.op(-1464,1332,'FLOORED_MODULO',h,b.LEVELS[5]-b.LEVELS[4])
    a=g.op(-1255,1338,'MULTIPLY_ADD',fall,-.53,1.38)
    a.node.use_clamp=True
    # Streaks 5-15 cm across blend out at about a quarter of a bay.
    u=g.node('VectorMath',-1765,1871)
    u.operation='MULTIPLY'
    u.inputs[1].default_value=(6.2,6.2,.46)
    g.link(geo.outputs['Position'],u.inputs[0])
    drip=g.node('TexNoise',-1509,1893)
    drip.inputs['Scale'].default_value=1.
    drip.inputs['Detail'].default_value=3.
    drip.inputs['Roughness'].default_value=.67
    g.link(u.outputs[0],drip.inputs[0])
    bands=g.op(-1207,1857,'MULTIPLY_ADD',drip.outputs[0],5.7,-2.36)
    bands.node.use_clamp=True
    ramp=g.op(-1247,1149,'MULTIPLY_ADD',fall,2.48,-.263)
    ramp.node.use_clamp=True
    f=g.op(-982,1292,'MULTIPLY',a,ramp)
    # Deck joints downhill of different drains do not all stain equally.
    runoff=g.op(-880,1770,'MULTIPLY_ADD',roller,.73,.476)
    runoff.node.use_clamp=True
    wet=g.op(-530,1590,'MULTIPLY',runoff,g.op(-739,1473,'MULTIPLY',bands,f))
    grime=(.22,.204,.211,1) if ferrous else (.316,.229,.187,1)
    aged=g.mix(1,1350,wet,col,grime,'MULTIPLY')
    # Plume-facing side, strongest below the upper service levels.
    c=g.op(-1432,2300,'MULTIPLY_ADD',sep.outputs['Y'],-.23,5.62)
    c.node.use_clamp=True
    d=g.op(-1248,2110,'MULTIPLY_ADD',sep.outputs['Z'],-.016,1.77)
    d.node.use_clamp=True
    low=g.op(-924,2099,'MULTIPLY',c,d)
    colour=g.mix(224,1496,low,aged,(.612,.72,.79,1),'MULTIPLY')
    g.link(colour,bs.inputs['Base Color'])
    g.link(g.op(141,819,'MULTIPLY_ADD',wet,.158,rough),bs.inputs['Roughness'])
    bs.inputs['Specular IOR Level'].default_value=.27 if ferrous else .36


def tower_finish(b,m):
    """Assign local copies only to the fixed work, never the moving trucks."""
    targets=[o for o in b.LUT.children_recursive if o.type=='MESH'
             and ('.Headframe.' in o.name or '.Trunnions.' in o.name)]
    for suffix,label,ferrous in (
            ('Lead oxide','Seasoned oxide',True),
            ('Iron','Weathered raceway',False),
            ('Galvanized','Aged spelter',False),
            ('Lagging','Salted lagging',False)):
        group=[o for o in targets if o.name.endswith('.'+suffix)]
        if not group:continue
        mat=group[0].data.materials[0].copy()
        mat.name='STEEL_'+label
        weather(b,mat,ferrous)
        for ob in group:ob.data.materials[0]=mat
    # Blend the newly added toe plates and channels into those same bays.
    for n in ('rust','red','aged'):
        weather(b,m[n],True)
