"""001  /  Flight deck pressure shell, raised visor and ceiling.

The instrument deck, its lighting and its padded hood belong to PANEL.
All dimensions here are in aircraft coordinates, in metres. Each Part bakes
one physical assembly, including its small parts, without live modifiers.
For the lead S1 work from window() and glazing() for the six panes,
post(), pillars(), scuttle() for the surround. The most visible window
edges are Port.Slider's leading edge and the low lips of both Sights.
Window numbers 0..5 run port then starboard, sight/slider/quarter.
The glazing is static so the reflected cockpit and AIR can change naturally.
"""
from math import atan2, cos, sin, pi, tau, exp
import random
import bpy
from mathutils import Vector as V
import base as B
import shared
import craft

SEED = 376062
SIDES = (-1, 1)
CHEEK = {-1:'Port', 1:'Starboard'}
HEAD_COUNTS = (14, 20, 16)  # high visor, slider, fixed rear window, per side
RENEWED = (3, 54)  # Third replacement on the port post
TARNISHED = (1, 52)
TOOL_MARKS = (2, 3, 52)
SEAL_STEPS = 62
PILLAR_RIVETS = (.103, .154, .205, .256, .306, .356, .406, .456, .506, .549)
PINCHED = ((0,0), (1,1), (2,1), (3,1), (4,3))
BUTTON_GROUPS = (3,3,2,3,2)
SELECTORS = (-53, 12, 39, 57, -34, 28, -19, 4)
KNOBS = len(SELECTORS)
SUNKEN = (1, 4, 5, 9)
THROWN = (3, 7, 8, 12)
FRESH = 4
TRAY_LIFT = .026
TOGGLES = 14
CABLE_CLIPS = (6.797, 7.073, 7.428, 7.808)
TRACK_STOPS = 43
LINER_X = 6.413
LINER_STATIONS = (1,4)
DEFOGGERS = ((6.663,.371),(7.424,.414))
EYE_R = .032
SIGHT_BOW = .0046
RIM_DEPTH = .168
LIP = .0112   # allowance from the clear aperture to the rubber seat
RIM_Z = .51
SIGHT_CENTRE = (B.SHIELD_LO+B.SHIELD_RISE*.5+B.SHIELD_HI)*.5
SIGHT_RAKE = .37
RETURN_RAKE = .635
# Project the centre of each plane onto SHIELD_X.
# Keep the seats at their nominal depth as the centre bows out.
SIGHT_DEPTH = (RIM_DEPTH+SIGHT_RAKE*(SIGHT_CENTRE-RIM_Z)-.00185)/.032
ARC_STEPS, STRAIGHT_STEPS = 16, 14
VISOR_ARC_STEPS = 20
CHIPPED = {0:(0,.61,.016), 1:(3,.33,.021), 3:(0,.28,.012)}
SIDE_R = (.040,.045)
X, Y, Z = (V(w) for w in ((1,0,0),(0,1,0),(0,0,1)))
ROOT = 'SHELL_'
DEG = pi/180.
M = {}

def paint(k, code, rough, metallic=0., coat=0., variation=0.):
    m=bpy.data.materials.new(ROOT+k)
    m.use_nodes=True
    p=m.node_tree.nodes['Principled BSDF']
    m.diffuse_color=shared._linear('#'+code)
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metallic
    p.inputs['Coat Weight'].default_value=coat
    p.inputs['Coat Roughness'].default_value=.24
    if variation:
        craft.vary(m,hue=.009,value=variation,rough=.104,scale=13.,seed=.5+sum(ord(c) for c in k)%67)
    M[k]=m
    return m


def cloth_map():
    """A record of the last cleaning. Build the transmission mask in mm,
    with independent arcs on each of the forward and sliding lights. The
    resulting 8-bit data are packed, so there is no image-writing step.
    Each patch covers a little more than the glass cutout."""
    import numpy as np
    W,H=1152,640
    tiles=np.ones((H*2,W*2,4),dtype=np.float32)
    for row in range(2):
        for col in range(2):
            rng=np.random.default_rng(SEED+row*73+col*3)
            width,height=(476.,270.) if not row else (805.,455.)
            a=np.zeros((H,W),dtype=np.float32)
            rand=rng.uniform
            # Work only inside the enclosing box of each stroke.
            def stroke(x,y,angle,length,width_mm,bend,opacity,chatter=0.):
                c=cos(angle)
                s=sin(angle)
                ex=abs(c)*length*.52+abs(s)*(2*width_mm+abs(bend))+1
                ey=abs(s)*length*.52+abs(c)*(2*width_mm+abs(bend))+1
                i,j=max(0,int((x-ex)*W/width)),min(W,int((x+ex)*W/width+1))
                k,l=max(0,int((y-ey)*H/height)),min(H,int((y+ey)*H/height+1))
                if i>=j or k>=l:return
                dx=(np.arange(i,j,dtype=np.float32)+.5)*(width/W)-x
                dy=((np.arange(k,l,dtype=np.float32)+.5)*(height/H)-y)[:,None]
                t=2.*(c*dx+s*dy)/length
                d=c*dy-s*dx-bend*t*t
                end=np.maximum(0.,1.-t*t)
                contour=np.exp(-(d/width_mm)**2)*np.minimum(1.,end*2.7)
                if chatter:
                    # The weave has left streaks of several widths. A
                    # cleaner band opens out on the inside of a stroke.
                    v=d+.25*np.sin(3.41*t)+.21*np.cos(5.6*t)
                    contour*=.64+.19*np.sin(v*1.41)+.13*np.cos(v*3.3)+.08*np.sin(v*7.7+t)
                    contour*=.85+.14*np.sin(4.5*t)+.06*np.sin(12.8*t+.217*v)
                a[k:l,i:j]+=contour*opacity
            # Dry crescents just inside the limit of a cloth passed across the
            # opening, and a short return where a finger reached into a corner.
            if not row:
                sweeps=(((312,60,.25,269,5.1,19), (117,109,-.46,160,7.9,16), (419,74,.77,80,4.3,9)),
                        ((212,87,-.36,258,6.4,21),(384,92,-.013,135,4.7,16),(426,76,1.11,89,8.4,8)))[col]
            else:
                sweeps=((131,165,.99,244,8,-21),(163,76,.22,269,7,28),(550,205,-.36,337,9,16))
            for index,(x,y,angle,L,w,b) in enumerate(sweeps):
                stroke(x,y,angle,L,w,b,.165 if index==0 else .114,True)
                for j in range(5):
                    offset=rand(-1.4,1.4)*w
                    ratio=rand(.56,.93)
                    stroke(x-sin(angle)*offset,y+cos(angle)*offset,angle+.012*j,
                           L*ratio,rand(.24,.79),b*ratio*ratio,rand(.033,.099))
            # Very sparse hairlines, in twos and threes near the seal.
            for j in range(11):
                x=rand(39.,448.) if not row else rand(45.,503.)
                y=rand(54.,154.)-.099*(x-242) if not row else rand(60.,338.)
                angle=rand(-.58,.54) if j%3 else rand(1.,1.87)
                for k in range(3):
                    L=rand(7.,57.)*(1.21 if k==1 else .77)
                    stroke(x+rand(-7.,7.),y+rand(-4.,4.),angle+rand(-.12,.12),
                           L,rand(.23,.51),rand(-.65,.65),rand(.076,.206))
            # Fine dust caught by the adhesive plus a few isolated motes.
            for j in range(251):
                x=rand(13.,width-13.)
                y=rand(10.,height-10.)
                if j<190:
                    y=rand(16.,37.) + ((460.-x)*.135 if not row else 0.)
                stroke(x,y,rand(-2.,2.),rand(.78,2.6),rand(.21,.87),.0,rand(.071,.32))
            tiles[row*H:(row+1)*H,col*W:(col+1)*W,:3]=np.minimum(.9,a)[:,:,None]
    im=bpy.data.images.new(ROOT+'Cloth.paths',width=W*2,height=H*2,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(tiles.ravel())
    im.update()
    im.pack()
    return im

def glass_coords(sheet,high,rev):
    uv=[]
    for x,y,z in (v.co for v in sheet.data.vertices):
        if high: a,b=(abs(y)-.082)/.476,(z-.389)/.270
        else: a,b=(x-6.27)/.805,(z-.17)/.455
        uv.extend((.5*((0 if rev else 1)+a),.5*((0 if high else 1)+b),1. if high else 0.))
    a=sheet.data.attributes.new(ROOT+'Wipes','FLOAT_VECTOR','POINT')
    a.data.foreach_set('vector',uv)

def triplex():
    """One sheet per opening, with the tint of the bond at its edges.
    Shadows bypass both closures. Smears are a slight local loss of
    transmission and change in specular roughness, not a second surface."""
    import assets
    m=bpy.data.materials.new(ROOT+'Heated.triplex')
    m.use_nodes=True
    nt=m.node_tree
    nt.nodes.clear()
    def node(kind,label,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=x,y
        n.name=n.label=label
        return n
    link=nt.links.new
    def affine(signal,factor,bias,label,x,y):
        k=node('Math',label,x,y)
        k.operation='MULTIPLY_ADD'
        link(signal,k.inputs[0])
        k.inputs[1].default_value=factor
        k.inputs[2].default_value=bias
        return k.outputs[0]
    def product(a,b,label,x,y):
        k=node('Math',label,x,y)
        k.operation='MULTIPLY'
        link(a,k.inputs[0])
        link(b,k.inputs[1])
        return k.outputs[0]
    def blend(f,a,b,how,label,x,y):
        k=node('MixRGB',label,x,y)
        k.blend_type=how
        if isinstance(f,float): k.inputs[0].default_value=f
        else: link(f,k.inputs[0])
        for i,val in enumerate((a,b),1):
            if isinstance(val,tuple): k.inputs[i].default_value=(*val,1.)
            else: link(val,k.inputs[i])
        return k.outputs[0]
    # Photograph of a wiped surface, projected at slightly different angles
    # on the six panes. The transparent BSDF never bends the sightline.
    clean=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'),check_existing=False)
    clean.name=ROOT+'Wipe.mask'
    clean.colorspace_settings.name='Non-Color'
    tc=node('TexCoord','Coordinates',-3090,110)
    mp=node('Mapping','Glasscloth',-1670,210)
    mp.inputs['Scale'].default_value=(1.65,1.87,2.12)
    mp.inputs['Rotation'].default_value=(.34,-.316,.11)
    # As the cloth passes, its stroke turns inwards towards the post.
    # Shift Y by a quadratic in height to bend the long fibres of the mask.
    xyz=node('SeparateXYZ','Deck axes',-2880,102)
    link(tc.outputs['Object'],xyz.inputs[0])
    z=affine(xyz.outputs['Z'],1.,-.48,'Height from middle',-2680,102)
    bend=node('CombineXYZ','Curvature of wipe',-2260,155)
    link(affine(product(z,z,'Height squared',-2470,102),2.25,0.,'Bow',-2260,-80),bend.inputs[1])
    warp=node('VectorMath','Bent weave',-1980,170)
    warp.operation='ADD'
    link(tc.outputs['Object'],warp.inputs[0])
    link(bend.outputs[0],warp.inputs[1])
    link(warp.outputs[0],mp.inputs[0])
    wipe=node('TexImage','Last wipe',-1310,85)
    wipe.image=clean
    wipe.projection='BOX'
    wipe.projection_blend=.18
    link(mp.outputs[0],wipe.inputs['Vector'])
    marks=wipe.outputs[0]
    bond=node('Attribute','Bond line',-1320,486)
    bond.attribute_name=ROOT+'Edge'
    # Slight tint towards the edge of the heated laminate. Roll the
    # colour into the dark cement line without laying another sheet over it.
    zone=node('Attribute','Close to seal',-1760,-178)
    zone.attribute_name=ROOT+'Margin'
    edge=blend(zone.outputs['Fac'],(.829,.932,.918),(.597,.863,.742),'MIX','Edge tint',-1290,720)
    clear=blend(bond.outputs['Fac'],edge,(.079,.23,.161),'MIX','Triplex lamination',-985,520)
    # On both sides of a broad cloth pass there are faint deposits close
    # to the gasket. Keep the middle clear, leave a few broken curved wipes.
    residue=affine(zone.outputs['Fac'],1.19,.276,'Pressure of cloth',-1420,-236)
    smear=product(residue,marks,'Remaining deposit',-1117,98)
    coord=node('Attribute','Pane coordinates',-1700,-978)
    coord.attribute_name=ROOT+'Wipes'
    brush=node('TexImage','Cloth ends and scoring',-1440,-931)
    brush.image=cloth_map()
    brush.extension='CLIP'
    link(coord.outputs['Vector'],brush.inputs[0])
    both=node('Math','Pressure marks',-1004,-114)
    both.operation='ADD'
    link(smear,both.inputs[0])
    link(brush.outputs[0],both.inputs[1])
    film=both.outputs[0]
    t=affine(film,-1.,1.,'Residual film',-924,272)
    t.node.use_clamp=True
    tint=blend(1.,clear,t,'MULTIPLY','Transmission',-672,474)
    tr=node('BsdfTransparent','Optical path',-394,490)
    link(tint,tr.inputs['Color'])
    gl=node('BsdfAnisotropic','Pressure pane',-375,168)
    link(affine(film,.47,.082,'Polish',-703,128),gl.inputs['Roughness'])
    # Gentle optical waviness from forming the glazing. Glossy ray only.
    stress=node('TexNoise','Forming',-1590,-620)
    link(tc.outputs['Object'],stress.inputs['Vector'])
    stress.inputs['Scale'].default_value=12.8
    stress.inputs['Detail'].default_value=1.
    stress.inputs['Roughness'].default_value=.32
    surface=node('Bump','Polished surface',-842,-336)
    surface.inputs['Strength'].default_value=.67
    surface.inputs['Distance'].default_value=.00048
    link(stress.outputs['Fac'],surface.inputs['Height'])
    # The heated inner face of the pressure glass is more upright
    # than the visor. Keep a single optical closure and take the
    # specular return from that face, including its formed curvature.
    inside=node('SeparateXYZ','Inner face slope',-965,-732)
    link(coord.outputs['Vector'],inside.inputs[0])
    direction=node('VectorMath','Divergence',-1300,-1150)
    direction.operation='MULTIPLY'
    link(tc.outputs['Object'],direction.inputs[0])
    direction.inputs[1].default_value=(0.,-.056,0.)
    rake=node('VectorMath','Rake',-1130,-1040)
    rake.operation='ADD'
    link(direction.outputs[0],rake.inputs[0])
    rake.inputs[1].default_value=(0.,0.,.154)
    front=node('VectorMath','Front only',-860,-940)
    front.operation='SCALE'
    link(rake.outputs['Vector'],front.inputs[0])
    link(inside.outputs['Z'],front.inputs['Scale'])
    normal=node('VectorMath','Inside reflection',-686,-316)
    normal.operation='ADD'
    link(surface.outputs['Normal'],normal.inputs[0])
    link(front.outputs[0],normal.inputs[1])
    normalized=node('VectorMath','Glazing normal',-516,-205)
    normalized.operation='NORMALIZE'
    link(normal.outputs[0],normalized.inputs[0])
    link(normalized.outputs[0],gl.inputs['Normal'])
    fr=node('Fresnel','Triplex',-735,740)
    fr.inputs['IOR'].default_value=1.515
    fres=affine(fr.outputs[0],.53,.133,'Reflection',-480,725)
    mix=node('MixShader','Single pane',-93,423)
    link(fres,mix.inputs[0])
    link(tr.outputs[0],mix.inputs[1])
    link(gl.outputs[0],mix.inputs[2])
    lp=node('LightPath','Path',-108,855)
    bypass=node('MixShader','Shadow bypass',207,485)
    free=node('BsdfTransparent','Unfiltered spill',-32,238)
    link(lp.outputs['Is Shadow Ray'],bypass.inputs[0])
    link(mix.outputs[0],bypass.inputs[1])
    link(free.outputs[0],bypass.inputs[2])
    link(bypass.outputs[0],node('OutputMaterial','Surface',460,489).inputs[0])
    M['optic']=m


def stipple(key,scale,depth,strength):
    m=M[key]
    b=craft.principled(m)
    nt=m.node_tree
    n=nt.nodes
    co=n.new('ShaderNodeTexCoord')
    co.location=(-775,-524)
    tex=n.new('ShaderNodeTexNoise')
    tex.location=(-554,-552)
    tex.inputs['Scale'].default_value=scale
    tex.inputs['Detail'].default_value=2.3
    tex.inputs['Roughness'].default_value=.61
    bump=n.new('ShaderNodeBump')
    bump.location=(-283,-466)
    bump.inputs['Strength'].default_value=strength
    bump.inputs['Distance'].default_value=depth
    nt.links.new(co.outputs['Object'],tex.inputs['Vector'])
    nt.links.new(tex.outputs['Fac'],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],b.inputs['Normal'])

def flecks(p,at,normal,tangent,count,length,width,mat,seed):
    """Irregular islands of exposed primer on a rubbed contact line."""
    rng=random.Random(seed)
    x=V(tangent).normalized()
    y=V(normal).cross(x).normalized()
    for j in range(count):
        angle=rng.uniform(-.12,.12)
        t=x*cos(angle)+y*sin(angle)
        b=y*cos(angle)-x*sin(angle)
        start=rng.uniform(-.5,.5)*length
        c=V(at)+start*x+y*rng.uniform(-.44,.44)*width+normal*.00002*j
        size=length*rng.uniform(.065,.24)
        extent=rng.uniform(.12,.63)*width
        pts=[]
        for k in range(14):
            phi=k*tau/14
            pts.append(c+t*(cos(phi)*size*rng.uniform(.57,1.13))+b*(sin(phi)*extent*rng.uniform(.6,1.05)))
        p.face(p.ring(pts),mat)

def old_compound():
    """A local amber-grey stain just above the foot of the middle post,
    feathered by a dry cloth. No splashes, streaks or overall dirt pass."""
    m=M['piano']
    nt=m.node_tree
    b=craft.principled(m)
    tc=nt.nodes.new('ShaderNodeTexCoord')
    def op(kind,vec,values):
        p=nt.nodes.new('ShaderNodeVectorMath')
        p.operation=kind
        nt.links.new(vec,p.inputs[0])
        p.inputs[1].default_value=values
        return p.outputs['Value' if kind=='LENGTH' else 'Vector']
    v=op('SUBTRACT',tc.outputs['Object'],(6.544,-.033,.352))
    v=op('MULTIPLY',v,(12.,53.,23.0))
    dist=op('LENGTH',v,(0,0,0))
    clump=craft._noise(nt,160,detail=3.3,seed=.861).outputs[0]
    dust=craft._math(nt,'ADD',clump,craft._math(nt,'SUBTRACT',.72,dist),True)
    factor=craft._math(nt,'MULTIPLY',dust,.75)
    base=craft._source(nt,b.inputs['Base Color'])
    rough=craft._source(nt,b.inputs['Roughness'],'VALUE')
    warm=(.169,.087,.041)
    nt.links.new(craft._mix_color(nt,factor,base,warm),b.inputs['Base Color'])
    nt.links.new(craft._math(nt,'ADD',rough,craft._math(nt,'MULTIPLY',factor,.22)),b.inputs['Roughness'])

def rubbed_shield():
    """Dry dressing collected just below the visor retaining strip,
    with a few much finer streaks where the strip has been removed."""
    m=M['shield']
    nt=m.node_tree
    b=craft.principled(m)
    def op(code,*args): return craft._math(nt,code,*args)
    tc=nt.nodes.new('ShaderNodeTexCoord')
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'],sep.inputs[0])
    y=op('ABSOLUTE',sep.outputs['Y'])
    # Signed distance below the bottom edge of the machined lip.
    slope=B.SHIELD_RISE/B.SHIELD_W
    lip=op('SUBTRACT',B.SHIELD_LO+B.SHIELD_RISE/2-(LIP+.034)*(1+slope*slope)**.5,
           op('MULTIPLY',op('SUBTRACT',y,B.SHIELD_Y),slope))
    d=op('SUBTRACT',lip,sep.outputs['Z'])
    ends=op('SUBTRACT',B.SHIELD_W/2-.016,op('ABSOLUTE',op('SUBTRACT',y,B.SHIELD_Y)))
    fade=op('MULTIPLY',ends,22.,True)
    # Most of the enamel remains intact. One low, curving pass under the
    # port strip, another much shorter one running up to the starboard lip.
    signed=sep.outputs['Y']
    def field(center,extent):
        a=op('ABSOLUTE',op('SUBTRACT',signed,center))
        return op('SUBTRACT',1.,op('MULTIPLY',a,1./extent),True)
    pressure=craft._noise(nt,16.,detail=3.6,seed=.21).outputs['Fac']
    mottling=craft._noise(nt,113.,detail=2.3,seed=1.03).outputs['Fac']
    port=field(-.307,.224)
    stbd=op('MULTIPLY',field(.224,.105),.66)
    strength=op('ADD',port,stbd)
    offset=op('ADD',signed,.247)
    bow=op('MULTIPLY',op('MULTIPLY',offset,offset),.78)
    slope=op('MULTIPLY',op('ABSOLUTE',op('SUBTRACT',signed,.144)),.17)
    path=op('SUBTRACT',d,op('ADD',.014,op('MINIMUM',bow,slope)))
    swath=op('SUBTRACT',1.,op('MULTIPLY',op('ABSOLUTE',path),41.),True)
    load=op('MULTIPLY',op('SUBTRACT',pressure,.36),5.5,True)
    mask=op('MULTIPLY',strength,op('MULTIPLY',swath,load))
    vec=nt.nodes.new('ShaderNodeCombineXYZ')
    nt.links.new(op('ADD',op('MULTIPLY',path,533.),op('MULTIPLY',pressure,3.1)),vec.inputs[0])
    nt.links.new(op('MULTIPLY',signed,38.),vec.inputs[1])
    v=craft._noise(nt,1.,detail=4.1,coords=vec.outputs[0]).outputs[0]
    trace=op('MULTIPLY',op('SUBTRACT',v,.451),4.4,True)
    strokes=op('MULTIPLY',op('MULTIPLY',trace,mask),fade)
    # Residue follows the fixed flange, leaving a thin, ragged dark rim.
    edge=op('SUBTRACT',1.,op('MULTIPLY',op('ABSOLUTE',d),86.),True)
    dirt=op('ADD',op('MULTIPLY',pressure,.76),op('MULTIPLY',mottling,.69))
    dust=op('MULTIPLY',op('MULTIPLY',edge,fade),dirt)
    base=craft._source(nt,b.inputs['Base Color'])
    rough=craft._source(nt,b.inputs['Roughness'],'VALUE')
    # Shallow patches of rubbing, old sealant and swept dust register
    # mainly at grazing incidence, fading towards the blank cheek.
    sweep=op('MULTIPLY',mask,op('MULTIPLY',mottling,.85))
    smear=craft._mix_color(nt,sweep,base,(.078,.062,.050))
    undercoat=craft._mix_color(nt,strokes,smear,(.536,.491,.373))
    nt.links.new(craft._mix_color(nt,dust,undercoat,(.038,.028,.022)),b.inputs['Base Color'])
    gloss=op('SUBTRACT',rough,op('MULTIPLY',mask,.163))
    nt.links.new(op('ADD',gloss,op('MULTIPLY',dust,.15)),b.inputs['Roughness'])

def abraded_edge(tag,no,to,quad,depth,side):
    """Three little bites through the grey at a pressure-strip lip.
    Orient the scratches along the edge rather than projecting a decal."""
    if no not in CHIPPED: return
    i,t,sz=CHIPPED[no]
    a,b=V(quad[i]),V(quad[(i+1)%4])
    edge=(b-a).normalized()
    n=V((edge.y,-edge.x))
    q=a.lerp(b,t)+n*(.0178+(LIP if no in (0,3) else 0.))
    N=plane(to,q,depth,side)
    T=(to(q+edge*.003,depth)-to(q-edge*.003,depth)).normalized()
    o=to(q,depth+.004775)
    p=Part(tag+'.Rail.wear')
    flecks(p,o,N,T,8,sz,.00172,'iridium',SEED+no)
    flecks(p,o+N*.000113,N,T,4,sz*.89,.00105,'channel',SEED+117*no)
    # The small scratches run out past the last chip, thinning to a point.
    q=q+n*.002
    for j in range(2):
        pt=q+n*.00053*j
        v=to(pt-edge*sz*.68,depth+.004912)
        end=to(pt+edge*sz*.97,depth+.004905)
        p.face(p.ring((v,end+T*.00067,v+T*sz*.44+T.cross(N)*.00036)),'latch')
    p.finish()


def roll_finish():
    """Lacquer over a hard phenolic pillar cap. Worn to a softer gloss part
    way up where hands steady themselves going into the seats. Separate
    from the centre post so the inspection paint there stays intact."""
    m=paint('phenolic','292828',.417,.076,.117,.28)
    nt=m.node_tree
    b=craft.principled(m)
    tex=nt.nodes.new('ShaderNodeTexCoord')
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tex.outputs['Object'],sep.inputs[0])
    def op(code,*args):return craft._math(nt,code,*args)
    z=sep.outputs['Z']
    height=op('SUBTRACT',z,.426)
    width=op('ABSOLUTE',op('MULTIPLY',height,6.6))
    layer=op('SUBTRACT',1.,width,True)
    # The grooves on the inboard face run with the axis of the post.
    co=nt.nodes.new('ShaderNodeCombineXYZ')
    span=op('ABSOLUTE',sep.outputs['Y'])
    t=op('ADD',span,op('MULTIPLY',height,.498))
    nt.links.new(op('MULTIPLY',t,415.),co.inputs['Y'])
    nt.links.new(op('MULTIPLY',z,27.),co.inputs['Z'])
    grain=craft._noise(nt,1.,2.4,coords=co.outputs[0]).outputs[0]
    broad=craft._noise(nt,27.,3.3,seed=.032).outputs[0]
    dot=craft._noise(nt,397.,2.,seed=.85).outputs[0]
    shadow=op('MULTIPLY',layer,op('MULTIPLY',op('SUBTRACT',broad,.25),2.9,True))
    streaks=op('MULTIPLY',op('SUBTRACT',grain,.527),5.2,True)
    abrasion=op('MULTIPLY',op('MULTIPLY',streaks,shadow),op('ADD',dot,.25))
    col=craft._source(nt,b.inputs['Base Color'])
    rough=craft._source(nt,b.inputs['Roughness'],'VALUE')
    nt.links.new(craft._mix_color(nt,abrasion,col,(.076,.066,.052)),b.inputs['Base Color'])
    smudge=op('MULTIPLY',op('SUBTRACT',broad,.5),.55)
    gloss=op('SUBTRACT',op('ADD',rough,smudge),op('MULTIPLY',shadow,.114))
    nt.links.new(op('ADD',gloss,op('MULTIPLY',abrasion,.197),True),b.inputs['Roughness'])
    # Do not let the clear coat obscure the handling marks.
    nt.links.new(op('MULTIPLY',gloss,.74,True),b.inputs['Coat Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.39
    bump.inputs['Distance'].default_value=.000207
    nt.links.new(op('ADD',op('MULTIPLY',grain,.61),dot),bump.inputs['Height'])
    nt.links.new(bump.outputs[0],b.inputs['Normal'])
    nt.links.new(bump.outputs[0],b.inputs['Coat Normal'])

def cross_head(part,p,n,r,theta):
    """A later batch of cruciform screws in spun washers, sunk to the
    outer face of the old holes. Four sloping flanks and a dark hollow."""
    x,y,n=bases(n)
    u,v=x*cos(theta)+y*sin(theta),y*cos(theta)-x*sin(theta)
    pts=[(.53,-.15),(.53,.15),(.22,.21)]
    rays=[(a*cos(j*pi/2)-b*sin(j*pi/2),a*sin(j*pi/2)+b*cos(j*pi/2))
          for j in range(4) for a,b in pts]
    hole=[(u*a+v*b)*r for a,b in rays]
    for i,(radius,h,m) in enumerate(((1.17,-.055,''),(1.15,.083,'key'),(1.07,.123,'iridium'),
                       (.954,.112,'saddle'),(.864,.072,'key'),(.868,.119,'key'),(.807,.243,'dullnickel'),
                       (.712,.267,'iridium'))):
        line=part.ring(p+h*r*n+a.normalized()*r*radius for a in hole)
        if i:part.join(last,line,m)
        last=line
    top=part.ring(p+.267*r*n+a for a in hole)
    floor=part.ring(p+.037*r*n+a*.68 for a in hole)
    part.join(last,top,'latch',smooth=False)
    part.join(top,floor,'key',smooth=False)
    part.face(floor,'ink')

def paint_breaks(part,origin,u,v,seed,count=.8):
    """Flaking at a narrow contact line. The scuffed primer extends
    past the polished metal. Longest scar is about 9 mm."""
    rng=random.Random(seed)
    n=u.cross(v).normalized()
    for i in range(int(10*count)):
        q=origin+u*rng.uniform(-.00068,.00074)+v*rng.uniform(-.014,.014)+n*(i*.000011)
        h=rng.uniform(.00055,.005)
        w=rng.uniform(.00044,.00122)
        tilt=rng.uniform(-.22,.22)
        ring=[((v+u*tilt)*cos(t)*h+u*sin(t)*w)*rng.uniform(.55,1.2)
              for t in [tau*k/12 for k in range(12)]]
        part.face(part.ring(q+a for a in ring),'oxide' if i%3 else 'seal')
        if i%4:
            part.face(part.ring(q+n*.000073+a*.68 for a in ring),
                      'cadmium' if i%5 else 'channel')
    for k in range(4):
        q=origin+n*(.00003*k)+v*rng.uniform(-.022,.004)+u*rng.uniform(-.003,.003)
        L=rng.uniform(.004,.019)
        v1=v+u*rng.uniform(-.12,.12)
        part.face(part.ring((q,q+v1*L*.33+u*.00039,q+v1*L)),'burnish')

# P-B and G/D identify the left and right windscreen fittings. The codes
# have no lamp. Die-stamped rivets squeeze the little black tally plates.
STAMP={
    'P':('06 00','06 36 45 44 33 03'),
    'B':('06 00 30 41 42 33 03','06 36 45 44 33'),
    'G':('45 36 16 05 01 10 30 41 43 23',),
    'D':('00 06 26 45 41 20 00',),
    '1':('15 26 20','10 30'),
    '2':('05 16 36 45 44 01 00 40',),
    '-':('03 33',)
}
def plate(part,point,u,v,mark,w,seed):
    n=u.cross(v)
    rng=random.Random(seed)
    r=rng.uniform(-.033,.033)
    a,b=cos(r)*u+sin(r)*v,cos(r)*v-sin(r)*u
    part.box(point,(w,.012,.00175),'iridium',.00043,a,b,2,.0023)
    q=point+n*.00092
    part.box(q,(w-.001,.011,.00035),'scotia',.0001,a,b,1,.0016)
    for t in SIDES:
        part.turned(q+a*t*(w*.5-.0026),n,[(0,.00118),(.00036,.00114),(.00052,.0009)],'satin',9)
    scale=min(.00093,(w-.0091)/(len(mark)*6.2-2))
    for i,char in enumerate(mark):
        x=(i-(len(mark)-1)*.5)*6.2
        def xy(t):return q+a*((x-2+int(t[0]))*scale)+b*((int(t[1])-3)*scale)+n*.000205
        for curve in STAMP[char]:
            path=[xy(t) for t in curve.split()]
            for start,end in zip(path,path[1:]):
                d=(end-start).normalized()
                side=n.cross(d)*.00037
                start-=d*.00022
                end+=d*.00022
                part.face(part.ring((start-side,end-side,end+side,start+side)),'die' if mark=='PB-G' else 'mark')


def web_loop(p,pose,y,z,n):
    """Turned stud and webbing keeper on the port pillar. The eye is
    captive at the pin. The doubled textile can lag the airframe a little."""
    foot=pose(-.025,.345,.068)
    p.box(foot+n*.001,(.029,.046,.005),'key',.0016,y,z,3,.006)
    p.box(foot+n*.0034,(.026,.043,.004),'cast',.0015,y,z,3,.005)
    for s in SIDES:
        drive(p,foot+s*.0159*z+n*.00547,n,.00376,'iridium',.761+s*1.07,6)
    centre=foot+n*.005
    p.turned(centre,n,[(-.0005,.0104),(.0013,.0103),(.0019,.0096)],'cadmium',18)
    p.turned(centre,n,[(.0017,.0072),(.0064,.007),(.0072,.006)],'latch',16)
    pivot=centre+n*.018
    alpha=.161
    ax=Y*cos(alpha)+X*sin(alpha)
    fwd=ax.cross(Z)
    # A swivel bail. The second part crosses inside the cloth at the fold.
    path=[centre+n*.0065]
    for s in SIDES:
        q=pivot+ax*.0116*s
        p.sweep([*path,centre+n*.011+ax*.007*s,q-fwd*.005,q],.00229,'latch',9)
        p.turned(q,ax*s,[(-.0017,.0032),(.00122,.0032),(.00221,.00256)],'saddle',12)
    p.turned(pivot,ax,[(-.012,.0028),(.012,.0028)],'iridium',12)
    # Closed, rounded cross-section. Draw the web up, over the pin and
    # back to the bottom bend. Skew the two edges and pinch at the tack.
    strap=Part('Port.Web.keeper')
    points=[]
    length=.109
    for i in range(15):
        t=pi*(1.-i/14)
        points.append((.00383*cos(t),.00383*sin(t)))
    for j in range(2):
        for k in range(1,20):
            t=k/19.
            if j:t=1.-t
            r=.00383-.00264*exp(-((t-.213)/.119)**2)+.0069*sin(t*pi*.61)**3
            points.append((r*(1-2*j),-t*length))
        if not j:
            for t in seq(0.,pi,14):
                if t!=0.:points.append((r*cos(t),-length-r*sin(t)))
    points.pop()
    def profile(i):
        r,h=points[i]
        a=min(1.,max(0.,-h/length))
        # The two legs differ slightly in set. A lasting curl remains
        # at the end of the web, where it was once pulled tight.
        twist=.84*a*a+.19*sin(a*pi*1.3)
        side=ax*cos(twist)+fwd*sin(twist)
        normal=side.cross(Z)
        center=Z*h+normal*r+ax*(.0033*sin(pi*a)-a*.0021)+fwd*(.0047*a-.002*sin(2*pi*a))
        return center,side,normal
    def section(i,x,d):
        center,side,norm=profile(i)
        h=points[i][1]
        xz=(x/.0086)**2
        fraction=min(1.,max(0.,-h/length))
        forward=(profile((i+1)%len(points))[0]-profile(i-1)[0]).normalized()
        out=forward.cross(side).normalized()
        edge=.00024*sin(44*fraction+7*xz)+.00131*sin(fraction*4.09)*xz
        x+=.00028*sin(i*2.7+195*x)*xz*fraction
        return center+x*side+out*d+Z*x*.079*fraction+norm*edge*fraction
    for i in range(len(points)):
        row=strap.ring(section(i,u*.001,d*.001) for u,d in (
            (-8.2,-.85),(-8.8,-.67),(-8.9,.50),(-8.4,.94),(-6.7,.87),(0.,.77),
            (6.7,.87),(8.5,.86),(8.95,.47),(8.9,-.57),(8.2,-.83),(0.,-.77)))
        if i:strap.join(last,row,'cotton',rev=True)
        else:first=row
        last=row
    strap.join(last,first,'cotton',rev=True)
    # Three rows of short stitches across the bar tack, an irregular
    # frayed edge, then a return stitched lengthwise on the front leg.
    sew=random.Random(SEED+59)
    for i in (17,19,20):
        for j in range(6):
            x=-.00765+j*.00263+sew.uniform(-.00017,.00017)
            a=section(i,x,.00089)+Z*(x*.074)
            b=section(i,x+sew.uniform(.00139,.00224),.00093)+Z*(x*.074)
            strap.sweep([a,b],sew.uniform(.00021,.00032),'stitch',5)
    for edge in (-.0071,.0071):
        for j in range(16,33):
            if sew.random()<.055: continue
            a=section(j,edge+sew.uniform(-.0002,.0003),.00096)
            b=section(j+1,edge,.00096)
            strap.sweep([a,a.lerp(b,sew.uniform(.39,.81))],.000202,
                        'hemp' if j%4 else 'stitch',5)
    # A narrow woven selvedge with two short, lifted threads at a bend.
    rng=random.Random(SEED+541)
    for k in range(17):
        i=rng.randint(21,32)
        w=.00863*rng.choice(SIDES)
        a=section(i,w,.00052)
        b=section(i+1,w,.00043)
        d=profile(i)[1]*rng.uniform(.00051,.0018)*(1 if w>0 else -1)
        strap.sweep([a,a.lerp(b,.3)+d,a.lerp(b,rng.uniform(.42,.73))+d*.65],
                    .000143,'stitch' if k%3==0 else 'hemp',4)
    tie=strap.finish()
    tie.location=pivot
    # A soft fold twists after the hinge moves. Morph the sewn edges
    # with the web. Zero motion through the swivel and both bar tacks.
    tie.shape_key_add(name=ROOT+'Rest')
    curl=tie.shape_key_add(name=ROOT+'Thread.bias')
    shape=tie.data.shape_keys
    shape.name=ROOT+'Port.Web'
    curl.slider_min=-1.
    for v in curl.data:
        q=v.co.copy()
        f=min(1.,max(0.,(-q.z-.033)/.077))
        a=.132*f*f
        v.co.x=q.x*cos(a)-q.y*sin(a)+.00083*sin(pi*f)
        v.co.y=q.y*cos(a)+q.x*sin(a)+.00108*sin(pi*f)
    # Lightly damped, approximately 0.67 s a cycle. A short lag in yaw
    # changes the light on the folded edge. All channels are saved keys.
    for f in range(-12,223,2):
        t=2*pi*(f-4.8)/16.4
        fall=exp(-max(-8,f)/31.)
        phi=(2.84*fall*cos(t)+.31*cos(.89*t+.8)+.18*sin(1.14*t))*DEG
        swing=(1.08*fall*sin(t-.28)+.19*sin(1.7*t+.4))*DEG
        twist=(3.4*fall*sin(t*.51+.59)+.53*sin(.31*t))*DEG
        tie.rotation_euler=(phi,swing,twist)
        tie.keyframe_insert('rotation_euler',frame=f)
        curl.value=fall*.61*sin(t-1.16)+.122*sin(t*.68+.41)
        curl.keyframe_insert('value',frame=f)
    shape.animation_data.action.name=ROOT+'Web.flex'
    tie.animation_data.action.name=ROOT+'Webbing.settles'


def pillar_finish(p,pose,s,y,z,n):
    if s<0: web_loop(p,pose,y,z,n)
    # The blue reflection runs over these three rounded rails. Damage
    # is confined to the leading edge of the guard and the fasteners.
    for k,(u,h,t) in enumerate(((-.012,.068,.442),(-.042,.068,.327+s*.015),
                              (.007,.0625,.381),(.0348,.0625,.173-.02*s))):
        paint_breaks(p,pose(u,t,.000091+h),y,z,SEED+99*k+s,.78 if k else 1.4)
    plate(p,pose(-.027,.472+.007*s,.06841),y,z,'PB-G' if s<0 else 'PB-D',.0305,SEED+s)
    for j in range(3):
        anchor=pose(.019+j*.001,.336-.12*(s==1),.06271)
        x=y*cos(1.42+s*.13)+z*sin(1.42+s*.13)
        flecks(p,anchor-x*.009+n*.000095*j,n,x,4,.0061,.00135,'witness',SEED+310+j+s)


def materials():
    M.clear()
    for k in ('lining','loom','ink','steel','gasket','dark'):
        M[k]=shared.finish(k,prefix=ROOT+'001',lit=False)
    paint('key','15181C',.67)
    paint('seal','28282A',.59,0,.014,.125)
    paint('scotia','282D30',.46,.16,.09,.16)
    paint('doubler','363A39',.49,.10,.03,.26)
    paint('frame','868985',.428,.16,.12,.25)
    paint('channel','CCC7BA',.50,.32,.03,.21)
    paint('rolled','E8E6DB',.45,.29,.06,.18)
    paint('shield','838888',.431,.165,.103,.305)
    paint('dullnickel','A6A39A',.465,.44,.04,.16)
    paint('radome','343B3D',.47,.14,.04,.12)
    paint('brightwork','9E9C93',.325,.83,.03,.08)
    paint('oxide','6F5842',.62,.32)
    paint('blueblack','20252C',.38,.22,.19,.14)
    paint('vinyl','352E2D',.47,.0,.075,.15)
    paint('floor','3D3F40',.78,0.,0.,.17)
    paint('wall','7E8280',.58,.07,.018,.09)
    paint('padded','666765',.60,0,.015,.13)
    paint('console','373D40',.43,.15,.04,.11)
    paint('keytop','D6CBAE',.346,.0,.11,.07)
    paint('bone','CEC4AC',.34,.0,.09,.08)
    paint('mark','AAA599',.58)
    paint('satin','AAA9A0',.337,.50,.07,.11)
    paint('new','E7E4D8',.29,.0,.125)
    paint('lens','B1AD96',.28,.08,.45)
    paint('latch','777B78',.43,.72,.1,.11)
    paint('polish','B7B5A9',.205,.85,.11)
    paint('soiled','493A30',.65)
    paint('aged','59534D',.58,.1)
    paint('cadmium','938974',.455,.38,.054,.09)
    paint('burnish','767A7C',.28,.43,.09,.12)
    paint('boot','292625',.64,.03,.024,.14)
    paint('cast','353940',.426,.18,.12,.16)
    paint('piano','212429',.353,.095,.149,.123)
    paint('iridium','5A5448',.38,.41,.05,.14)
    paint('witness','8C2E26',.51,.06,.11,.18)
    paint('vent','AAA79B',.422,.31,.09,.19)
    paint('throat','212426',.652,.03,.016,.24)
    stipple('throat',379,.000153,.38)
    craft.principled(M['throat']).inputs['Specular IOR Level'].default_value=.255
    paint('cotton','54442F',.803,.0,0.,.31)
    craft.principled(M['cotton']).inputs['Sheen Weight'].default_value=.046
    craft.principled(M['cotton']).inputs['Specular IOR Level'].default_value=.161
    craft.vary(paint('stitch','9C8F7D',.73),value=.18,rough=.11,scale=316.,seed=17)
    paint('hemp','796952',.75)
    paint('die','847E72',.59)
    stipple('cotton',962,.00034,.68)
    paint('lead','413D36',.361,.042,.085,.17)
    paint('sleeve','ABA692',.59,.03,.01,.19)
    paint('saddle','CECCB9',.278,.56,.14,.17)
    paint('porcelain','E4DFCE',.328,.11,.233,.16)
    paint('terminal','C5C4BD',.41,.22,.064,.16)
    stipple('terminal',363,.00016,.28)
    paint('fibre','AC9D86',.68,.0,.016,.27)
    M['testlead']=shared.finish('testlead',prefix=ROOT+'001',lit=False)
    stipple('vent',405,.00014,.34)
    for name in ('frame','cast','shield','console','blueblack'):
        stipple(name,527,.000135,.215)
    stipple('scotia',345,.000258,.37)
    stipple('doubler',326,.000192,.34)
    stipple('vinyl',705,.000265,.453)
    stipple('boot',535,.00018,.28)
    stipple('seal',342,.000084,.279)
    stipple('channel',385,.000081,.18)
    stipple('piano',440,.000045,.2)
    roll_finish()
    old_compound()
    rubbed_shield()
    triplex()

def bases(normal, ref=None):
    n=V(normal).normalized()
    if ref is None: ref=Z if abs(n.z)<.85 else Y
    x=V(ref).cross(n).normalized()
    return x,n.cross(x),n

class Part:
    """Static mesh batch. Ring methods share vertices, flat caps stay flat."""
    def __init__(self, label):
        self.name=ROOT+label
        self.v=[]
        self.f=[]
        self.mats=[]
        self.mi=[]
        self.smooth=[]
    def vert(self,p):
        i=len(self.v)
        self.v.append(tuple(p))
        return i
    def face(self,indices,m,smooth=False):
        if m not in self.mats: self.mats.append(m)
        self.mi.append(self.mats.index(m))
        self.smooth.append(smooth)
        self.f.append(tuple(indices))
    def ring(self,row):
        return [self.vert(p) for p in row]
    def join(self,a,b,m,close=True,smooth=True,rev=False):
        if rev: a,b=b,a
        for i in range(0 if close else 1,len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),m,smooth)
    def patch(self,fun,nu,nv,m,smooth=True,rev=False):
        for j in range(nv+1):
            b=self.ring(fun(i/nu,j/nv) for i in range(nu+1))
            if j: self.join(a,b,m,False,smooth,rev)
            a=b
    def sweep(self,points,radius,m,n=10,closed=False):
        pts=[V(p) for p in points]
        u=None
        for i,p in enumerate(pts):
            prev=pts[i-1] if i or closed else p
            aft=pts[(i+1)%len(pts)] if closed or i+1<len(pts) else p
            d=((p-prev).normalized()+(aft-p).normalized()).normalized()
            if u is None: u=bases(d)[0]
            v=d.cross(u).normalized()
            u=v.cross(d)
            b=self.ring(p+radius*(u*cos(tau*j/n)+v*sin(tau*j/n)) for j in range(n))
            if i: self.join(a,b,m)
            else: first=b
            a=b
        if closed: self.join(a,first,m)
        else:
            self.face(first[::-1],m)
            self.face(a,m)
    def turned(self,p,normal,profile,m,n=16,caps=True,phi=0):
        u,v,w=bases(normal)
        p=V(p)
        radial=[u*cos(tau*j/n+phi)+v*sin(tau*j/n+phi) for j in range(n)]
        for i,(h,r) in enumerate(profile):
            b=self.ring(p+w*h+q*r for q in radial)
            if i: self.join(a,b,m)
            elif caps: self.face(b[::-1],m)
            a=b
        if caps: self.face(a,m)
    def box(self,p,dims,m,e=0.,u=X,v=Y,steps=2,r=None):
        """Rounded rectangular stamping in u, v. Depth along cross(u,v)."""
        o=V(p)
        u,v=V(u).normalized(),V(v).normalized()
        w=u.cross(v)
        a,b,h=(d*.5 for d in dims)
        e=min(e,.91*min(a,b,h))
        if not e:
            row=[o+u*(j*a)+v*(k*b) for j,k in ((1,1),(-1,1),(-1,-1),(1,-1))]
            lo,hi=(self.ring(q+w*dz for q in row) for dz in (-h,h))
            self.join(lo,hi,m,True,False)
            self.face(lo[::-1],m)
            self.face(hi,m)
            return
        r=min(r or 1.46*e,a-.000005,b-.000005)
        r=max(e*1.01,r)
        outline=[]
        for i,(j,k) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            c=o+u*((a-r)*j)+v*((b-r)*k)
            for l in range(steps+1):
                t=(i+l/steps)*.5*pi
                outline.append((c,u*cos(t)+v*sin(t)))
        if steps<3:
            layers=((-h,r-e),(-h+e,r),(h-e,r),(h,r-e))
        else:
            angles=(0,.13,.47,.88,1.24,1.49,pi/2) if steps>4 else (0,.138,.739,1.42,pi/2)
            layers=[(s*(h-e+e*sin(t)),r-e+e*cos(t)) for s in SIDES
                     for t in (angles if s==1 else angles[::-1])]
        for i,(z,radius) in enumerate(layers):
            loop=self.ring(c+w*z+q*radius for c,q in outline)
            if i: self.join(last,loop,m,True,steps>=3)
            else: self.face(loop[::-1],m)
            last=loop
        self.face(loop,m)

    def beam(self,a,b,width,depth,m,e=0.,normal=Z):
        a,b=V(a),V(b)
        u=(b-a).normalized()
        v=V(normal).cross(u).normalized()
        self.box((a+b)/2,((b-a).length,width,depth),m,e,u,v)
    def finish(self):
        if not self.f: return None
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for k in self.mats: me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        collection.objects.link(ob)
        return ob

def seq(a,b,n):
    return (a+(b-a)*i/n for i in range(n+1))

def outline(vertices,r,na=ARC_STEPS,ns=STRAIGHT_STEPS):
    """True circular fillets on a convex counterclockwise quadrilateral.
    Return point, outward normal and corner index. All offsets have
    identical topology, even on the oblique aft side lights."""
    v=[V(p) for p in vertices]
    out=[]
    for a,b in zip(v,v[1:]+v[:1]):
        d=(b-a).normalized()
        out.append(V((d.y,-d.x)))
    c=[v[i]-r*(out[i-1]+out[i])/(1+out[i-1].dot(out[i])) for i in range(4)]
    path=[]
    for i,n in enumerate(out):
        a=atan2(out[i-1].y,out[i-1].x)
        turn=(atan2(n.y,n.x)-a)%tau
        for j in range(na):
            t=a+turn*j/na
            q=V((cos(t),sin(t)))
            path.append((c[i]+q*r,q,i))
        for j in range(ns):
            path.append((c[i].lerp(c[(i+1)%4],j/ns)+n*r,n,None))
    return path

X0=B.FRONT
X1=B.AFT
SPLIT=((B.SIDE_PANES[0][2][0]+B.SIDE_PANES[1][3][0])/2,
       (B.SIDE_PANES[0][1][0]+B.SIDE_PANES[1][0][0])/2)
AFT_LIGHT=B.RACK_X[0]+.142

def belt(x): return B.sill_z(x)-.06
def crown(x): return B.header_z(x)+.065
def cheek(x,z,side,d=0.):
    return V((x,side*(B.wall_y(x,z)-d),z))

def crown_point(s,x,v):
    # Meet the pressure frame at the blind return. The padded
    # liner thins right down at the top corners of the sight panes.
    z0=crown(x)-.003
    y=B.wall_y(x,z0)
    t=v*pi*.5
    thin=max(0,1-(x-LINER_X)/.308)**2
    q=y*cos(t)+.022*thin*sin(pi*v)
    height=B.roof_z(x,q)+(z0-B.roof_z(x,y))*cos(t)**4
    return V((x,s*q,height+.028*sin(pi*v)*thin))

def liner_joints(s):
    p=Part(CHEEK[s]+'.Liner.joint')
    # A returned hem covers the joint between the glazing rails and the
    # soft lining. Fixed fasteners are set into worn grey plastic cups.
    def edge(x): return cheek(x,crown(x)-.002,s,.002)
    for zoff,w,m in ((-.008,.0088,'padded'),(-.014,.003,'latch'),(.0,.0045,'wall')):
        p.sweep([edge(x)+Z*zoff for x in seq(LINER_X,X1-.011,48)],w,m,9)
    # Offset joints fall at different frame stations on the two sides.
    for k,station in enumerate(LINER_STATIONS):
        x=6.669+B.FRAME_PITCH*station+s*.072
        start=.012
        end=.78 if not k else 1.
        for j,(off,drop,m) in enumerate(((-.012,-.002,'lining'),(-.008,.003,'padded'),
                (-.005,.004,'padded'),(-.003,.003,'padded'),(-.002,.0008,'gasket'),
                (.002,.0008,'gasket'),(.003,.003,'padded'),(.006,.004,'padded'),
                (.009,.002,'padded'),(.012,-.003,'lining'))):
            line=p.ring(crown_point(s,x+off,t)-Z*drop for t in seq(start,end,23))
            if j: p.join(prev,line,m,False,True,s>0)
            prev=line
    for i in range(6):
        x=6.635+B.FRAME_PITCH*i
        at=edge(x)-Z*.008
        n=V((.16,-s,-1.)).normalized()
        p.turned(at,n,[(.004,.009),(.009,.0081),(.0105,.007)],'padded',14)
        drive(p,at+n*.0105,n,.004,'steel',2.636*i+s,6)
    p.finish()

def loft():
    """Elliptic cabin, from shoe level to sill, header to crown.
    The windows and their reveals close the interval between the two bands."""
    for s in SIDES:
        bay=Part(CHEEK[s]+'.Liner')
        def lower(u,v):
            x=X0+(X1-X0)*u
            z=B.FLOOR-.022+v*(belt(x)+.026-B.FLOOR)
            return cheek(x,z,s)
        bay.patch(lower,49,16,'wall',True,s<0)
        def upper(u,v):
            return crown_point(s,LINER_X+(X1-LINER_X)*u,v)
        bay.patch(upper,51,16,'lining',True,s==-1)
        def aft_panel(u,v):
            x=AFT_LIGHT-.003+(X1-AFT_LIGHT+.003)*u
            z=belt(x)+(crown(x)-belt(x))*v
            return cheek(x,z,s,.0008)
        bay.patch(aft_panel,22,10,'padded',True,s<0)
        bay.finish()
        liner_joints(s)

def face_x(y,z):
    return B.SHIELD_X+RETURN_RAKE*(z-RIM_Z)+.060*(y-B.SHIELD_Y)

def window(s,id):
    """One pressurised pane. Coordinates are (outboard,height) or (x,height).
    Depth is always positive into the flight deck.
    """
    high=id==0
    no=(0 if s<0 else 3)+id
    tag=CHEEK[s]+('.Sight','.Slider','.Quarter')[id]
    if high:
        y0=B.SHIELD_Y-B.SHIELD_W/2
        y1=y0+B.SHIELD_W
        quad=((y0,B.SHIELD_LO+B.SHIELD_RISE),(y1,B.SHIELD_LO),(y1,B.SHIELD_HI),(y0,B.SHIELD_HI))
        outer=((-.001,.249),(.92,.249),(.640,.703),(-.001,.855))
        def to(p,d):
            y,z=p
            return V((face_x(y,z)+d,s*y,z))
        r=EYE_R
    else:
        quad=tuple(reversed(B.SIDE_PANES[id-1]))
        lo,hi=SPLIT
        x0,x1,x2,x3=(6.137,lo,hi,6.414) if id==1 else (lo,AFT_LIGHT,AFT_LIGHT,hi)
        outer=((x0,belt(x0)),(x1,belt(x1)),(x2,crown(x2)),(x3,crown(x3)))
        def to(p,d): return cheek(*p,s,d)
        r=SIDE_R[id-1]
    arc=(VISOR_ARC_STEPS, ARC_STEPS, 8)[id]
    # Same perimeter and lip at the rear quarter lights. Limit the
    # intermediate rings in the loft there, well behind the pilot.
    ns=8 if id==2 else STRAIGHT_STEPS
    edge=outline(quad,r,arc,ns)
    if high:
        # The shield dimensions describe the clear area *inside* the seal.
        edge=[(point+LIP*normal,normal,index) for point,normal,index in edge]
    rev=s<0
    body=Part(tag+'.Cheek' if high else tag+'.Reveal')
    base_depth=RIM_DEPTH if high else 0.
    c=V((sum(a for a,b in quad)*.25,sum(b for a,b in quad)*.25))
    def back(p,h):
        # The pressure frame carrying the sliding shield leans further
        # than the small glass itself. Converge neatly at the top.
        if not high:
            # Slider channel deepens towards the upper slide. Keep the inner
            # edge registered on the liner and the sill at its normal depth.
            if id==1 and h<0:
                height=max(0.,min(1.,(p.y-B.sill_z(p.x))/(B.header_z(p.x)-B.sill_z(p.x))))
                h-=(.0255-.43*max(0.,-.018-h))*height*min(1.,-h/.0045)
            return to(p,h)
        # Use the depth of the structural reveal only for the throat.
        # Compress the two rubber lips around the heated laminate.
        if h>=-.008: return to(p,base_depth+h)
        w=min(1.,(-h-.008)/.012)
        delta=(RETURN_RAKE-SIGHT_RAKE)*(p.y-RIM_Z)
        seat=base_depth-.032*SIGHT_DEPTH-delta
        return to(p,(base_depth+h)*(1-w)+(seat+(h+.032)*1.36)*w)
    def rim(q,h,squeeze=0.):
        for j,(p,n,i) in enumerate(edge):
            # Pressure on the lip peaks in a corner, fading along the run.
            t=(j%(arc+ns))/arc
            loss=.00289*sin(t*pi)**2 if (no,i) in PINCHED else 0.
            loss+=.00032*sin(.558*j+3*no)+.00023*cos(.242*j-1.4*no)
            if q<-.008:
                loss+=.00033*sin(5.2*j+2*no)+.00018*cos(1.78*j+no)
            yield back(p+n*(q+loss*squeeze),h)
    # Outer blind face extends all the way to the pressure liner.
    outside=outline(outer,.001,arc,ns)
    if high:
        # Trim into the sloping side, do not show a free corner outside it.
        for p,n,i in outside:
            if p.x>.30:
                p.x=min(p.x,B.wall_y(face_x(p.x,p.y)+base_depth,p.y)+.009)
    steps=2 if high else 5
    for j in range(steps+1):
        w=j/steps
        f=body.ring(to((p+n*.034).lerp(q,w),base_depth) for (p,n,i),(q,_,_) in zip(edge,outside))
        if j: body.join(last,f,'shield' if high else 'wall',rev=not rev)
        last=f
    # Outer flange, eased lip, dark stepped rebate, insulating bulb and
    # alloy channel on the far side of the glass. q is surface offset.
    sections=(
        (.0341,0.,'key'),(.034,.0012,'key'),(.0336,.0017,'gasket'),
        (.0325,.0021,'key'),(.0322,.0029,'scotia'),(.0315,.0041,'frame'),
        (.030,.00465,'frame'),(.028,.0047,'frame'),(.017,.0047,'frame'),
        (.015,.00435,'frame'),(.014,.004,'brightwork'),(.0133,.0033,'brightwork'),
        (.013,.002,'brightwork'),(.012,.0006,'scotia'),(.012,-.004,'scotia'),
        (.011,-.005,'ink'),(.008,-.0053,'key'),(.008,-.0065,'key'),
        (.0086,-.007,'latch'),(.0097,-.0078,'latch'),(.010,-.008,'scotia'),
        (.009,-.009,'radome'),(.003,-.017,'radome'),(.000,-.020,'radome'),
        (-.001,-.021,'scotia'),(-.001,-.024,'key'),(-.0016,-.0238,'seal'),
        (-.004,-.022,'seal'),(-.006,-.0217,'seal'),(-.007,-.0218,'seal'),
        (-.009,-.0228,'seal'),(-.0094,-.0234,'key'),(-.010,-.0234,'seal'),
        (-.011,-.0242,'seal'),(-.0112,-.027,'seal'),(-.011,-.0355,'seal'),
        (-.0106,-.037,'key'),(-.009,-.0375,'gasket'),(-.007,-.038,'key'),
        (-.006,-.0384,'latch'),(-.004,-.0394,'latch'),(.002,-.043,'scotia'))
    if high:
        # Blackened cap over the join between the deep machined throat
        # and the removable outer cartridge. Round both shoulders.
        join=sections.index((.003,-.017,'radome'))
        sections=sections[:join]+((.00597,-.01316,'throat'),
                             (.0043,-.01324,'seal'),(.00397,-.01329,'scotia'),
                             (.00412,-.01342,'scotia'),(.00565,-.01349,'seal'))+sections[join:]
    if id==1:
        # The leading edge of the slider has a deep, dull aluminium
        # channel. Its turned-in shoulders catch the sky through the glass.
        sections=sections[:14]+(
            (.01191,.0001,'rolled'),(.01122,-.00058,'channel'),
            (.01105,-.0011,'channel'),(.01135,-.00151,'scotia'),
            (.0114,-.00347,'channel'),(.01126,-.0042,'rolled'),
            (.0105,-.00478,'rolled'),(.00908,-.00491,'rolled'),
            (.008,-.0053,'key'),(.008,-.0065,'key'),
            (.0086,-.007,'latch'),(.0097,-.0078,'latch'),
            (.010,-.008,'scotia'),(.009,-.009,'key'),
            (.006,-.013,'cast'),(.0039,-.0136,'seal'),
            (.0027,-.0137,'rolled'),(.0020,-.0144,'rolled'),
            (.0019,-.0162,'rolled'),(.00199,-.0169,'rolled'),
            (.0024,-.01747,'rolled'),(.003,-.0179,'scotia'),
            (.000,-.020,'scotia'))+sections[24:]
    for j,(q,h,m) in enumerate(sections):
        f=body.ring(rim(q,h,1. if -.038<h<-.021 else 0.))
        if high and m=='radome': m='throat'
        if j: body.join(last,f,m,rev=rev)
        last=f
    # Small rolled retaining wire held between rubber lips on the inside.
    trim=Part(tag+'.Keeper')
    trim.sweep(list(rim(-.0056,-.0214 if high else -.0208,.7)),.00221,'polish',12 if id!=2 else 7,True)
    if high or id==1:
        # Irregular black bedding extruded inside the gasket. The bead
        # wanders over the lip at the corner, flat under the straight rail.
        line=list(rim(-.01115,-.0276,.91))
        for k,(offset,h,m) in enumerate(((-.0006,0.,'key'),(.00058,.0001,'seal'),
                         (.00143,-.00052,'seal'),(.00191,-.002,'key'),(.0016,-.0041,'key'))):
            pts=[]
            for j,(p,n,i) in enumerate(edge):
                amount=.8+.27*cos(2.16*j+no)+.19*sin(.717*j-no)+.29*(i!=None)
                at=back(p-n*(.01115+offset*amount),-.0276+h)
                pts.append(at+line[j]-back(p-n*.01115,-.0276))
            ring=trim.ring(pts)
            if k: trim.join(prev,ring,m,rev=rev)
            prev=ring
    trim.finish()
    body.finish()
    abraded_edge(tag,no,to,quad,base_depth,s)
    glazing(tag,edge,c,back,high,rev)

    screws(tag,no,to,edge,base_depth,s,id)
    if id==1: catches(tag,s,to)

def glazing(tag,edge,c,back,high,rev):
    pane=Part(tag+'.Optical')
    def rolled(p,z):
        # Bond runs a few mm under the lip. Slight crown near the edge,
        # under half a millimetre in the last 18 mm of clear glass.
        q=back(p,-.032)
        if high:
            # A mild double curvature of the formed laminate. The seat
            # stays on the same four rails. Its outer end twists slightly
            # with the rake of the sill, bending the reflected coaming.
            u=(p.x-B.SHIELD_Y)/B.SHIELD_W
            low=B.SHIELD_LO+B.SHIELD_RISE*(.5-u)
            v=(p.y-low)/(B.SHIELD_HI-low)
            bow=SIGHT_BOW*(1.-4.*u*u)*4.*v*(1.-v)
            return q+X*(z-bow*(1.+.57*u))
        return q+V((0,z if rev else -z,0))
    center=pane.vert(rolled(c,0.))
    weights=[0.]
    margin=[0.]
    last=None
    def loop(it,weight,fringe):
        nonlocal last
        f=pane.ring(it)
        weights.extend([weight]*len(f))
        margin.extend([fringe if high else fringe*.61]*len(f))
        if weight:
            for j in range(len(f)):
                t=-len(f)+j
                a=.82+.19*sin(.617*j+1.1*rev)+.137*sin(2.84*j+.18)+.124*cos(j*.203)
                weights[t]=min(1.,weight*a if weight<.7 else .75*weight+.25*a)
                margin[t]=min(1.,margin[t]*(.28+.72*a))
        if last is None:
            for i in range(len(f)):
                pane.face((center,f[i],f[i-1]) if rev else (center,f[i-1],f[i]),'optic',True)
        else: pane.join(last,f,'optic',rev=not rev)
        last=f
    for a in seq(.125,1.,7 if high else 4):
        loop((rolled(c.lerp(p-n*.029,a),0.) for p,n,i in edge),0.,.47*a**5)
    for q,bond in ((.024,.045),(.021,.086),(.0195,.17),(.0188,.41),(.0181,.19),
                   (.016,.22),(.014,.37),(.012,.62),(.009,.88),(.006,.92)):
        turn=-.00053*((.029-q)/.023)**2
        loop((rolled(p-q*n,turn) for p,n,i in edge),bond,min(1.,.47+(.029-q)*31))
    sheet=pane.finish()
    a=sheet.data.attributes.new(ROOT+'Edge','FLOAT','POINT')
    a.data.foreach_set('value',weights)
    a=sheet.data.attributes.new(ROOT+'Margin','FLOAT','POINT')
    a.data.foreach_set('value',margin)
    if high or tag.endswith('.Slider'): glass_coords(sheet,high,rev)
    sheet.visible_shadow=False
    return sheet

def drive(part,p,n,r,metal,theta,detail=8):
    """100 degree flush seat, blued recess and milled, slotted head.
    The two cheeks at the slot are geometry. Highlights can enter the cut."""
    x,y,n=bases(n)
    u,v=x*cos(theta)+y*sin(theta), y*cos(theta)-x*sin(theta)
    # Include the four ends of the cut in each turning.
    h=.177 if detail>=8 else .144
    angles=[a+h+(pi-2*h)*j/detail for a in (0,pi) for j in range(detail+1)]
    directions=[(u*cos(t)+v*sin(t))*r for t in angles]
    profile=((1.045,-.075,None),(1.025,.031,'scotia'),(.935,.059,'latch'),
             (.874,.042,'key'),(.814,.018,'key'),(.798,.069,metal),
             (.735,.122,metal),(.693,.128,metal))
    for i,(size,d,m) in enumerate(profile):
        a=part.ring(p+q*size+n*d*r for q in directions)
        if i: part.join(last,a,m)
        last=a
    # Recess cut into the top with a broad enough gap for a flat driver.
    slot=[]
    for side in range(2):
        i=side*(detail+1)
        cheek=a[i:i+detail+1]
        part.face(cheek,metal)
        b,c=[part.vert(V(part.v[t])-n*.109*r) for t in (cheek[-1],cheek[0])]
        part.face((cheek[0],cheek[-1],b,c),'steel')
        slot.extend((c,b))
    part.face(slot,'key')
    for k in (0,1):
        i=(k+1)*(detail+1)-1
        j=(i+1)%len(a)
        part.face((a[i],a[j],slot[(2*k+2)%4],slot[2*k+1]),'dark')

def plane(to,t,d,s):
    u=to(t+V((.0008,0)),d)-to(t-V((.0008,0)),d)
    v=to(t+V((0,.0008)),d)-to(t-V((0,.0008)),d)
    return s*u.cross(v).normalized()

def screws(tag,no,to,edge,d,s,id):
    p=Part(tag+'.Fastenings')
    path=[t+n*.0226 for t,n,_ in edge]
    lengths=[(v-u).length for u,v in zip(path,path[1:]+path[:1])]
    count=HEAD_COUNTS[id]
    rng=random.Random(SEED+no)
    for k in range(count):
        slot=sum(lengths)*(k+.48)/count + rng.uniform(-.0011,.0011)
        i=0
        while slot>lengths[i]:
            slot-=lengths[i]
            i+=1
        t=path[i].lerp(path[(i+1)%len(path)],slot/lengths[i])
        t+=(t-edge[i][0]).normalized()*rng.uniform(-.00052,.00052)
        n=plane(to,t,d,s)
        pos=to(t,d+.0047)
        index=k+sum(HEAD_COUNTS[:id])+(no//3)*sum(HEAD_COUNTS)
        mat='satin' if index in RENEWED else rng.choice(('latch','latch','latch','steel'))
        if id==0:
            if mat=='latch': mat='dullnickel'
            if mat=='steel': mat='cadmium'
        if index in TARNISHED:
            mat='cadmium'
            # Oval stain downhill from a washer, trapped inside the paint.
            u,v,_=bases(n)
            for radius,up,m in ((.00823,.000083,'aged'),(.00699,.000151,'oxide')):
                z=pos-v*.00063+n*up
                p.face(p.ring(z+(u*.97*cos(a)+v*sin(a))*radius*rng.uniform(.945,1.062)
                              for a in (tau*k/23 for k in range(23))),m)
        if index in RENEWED:
            cross_head(p,pos,n,.00519,rng.random()*pi)
        else:
            drive(p,pos,n,.00493*(1.+.036*sin(index*3.13+2.1*k)),mat,rng.random()*pi,10 if id==0 else 7)
        if index in (2,5,53,55):
            a,b,n=bases(n)
            tilt=1.44 if index in (5,55) else -.135*s
            along=a*cos(tilt)+b*sin(tilt)
            paint_breaks(p,pos+along*.027+n*.000122,along.cross(n),along,SEED+index,.7)
        if index in TOOL_MARKS:
            # A few crescents scored by the driver against the flange.
            u,v,_=bases(n)
            for j,radius in enumerate((.0058,.00622)):
                angles=seq(k*.61+j*.43,k*.61+1.96-.39*j,16)
                arc=[pos+n*.000067+(u*cos(a)+v*sin(a))*radius for a in angles]
                p.sweep(arc,.000141 if j else .000203,'channel' if j else 'iridium',6)
    p.finish()

def catches(tag,s,to):
    """Centre cam on the fixed mullion, with a double-ended cast handle
    for closing the sliding light. Each dog bears against a steel stop."""
    p=Part(tag+'.Catch')
    pivot=V((7.118,.304 if s<0 else .316))
    n=plane(to,pivot,0,s)
    u,v,_=bases(n)
    q=to(pivot,.0)
    angle=(.228 if s<0 else .181)*s
    along=u*cos(angle)+v*sin(angle)
    cross=n.cross(along)
    oblong=u*cos(.128*s)-v*sin(.128*s)
    p.box(q+n*.0012,(.047,.126,.009),'cast',.0026,oblong,n.cross(oblong),4,.009)
    p.box(q+n*.006,(.043,.120,.0031),'latch',.001,oblong,n.cross(oblong),3,.008)
    for k in SIDES:
        drive(p,q+n*.00755+k*.049*n.cross(oblong),n,.00535,'iridium',k*1.77+s)
    p.turned(q,n,[(.007,.0238),(.008,.0242),(.010,.0241),(.011,.0225)],'scotia',32)
    p.turned(q,n,[(.010,.0152),(.016,.015),(.018,.0132),(.019,.0132)],'brightwork',28)
    # The moving latch wipes the plated stop in a tight arc.
    rng=random.Random(SEED+36+s)
    for j in range(6):
        radius=.0168+j*.00081+rng.uniform(-.0002,.0002)
        pts=[q+n*.01098+radius*(along*cos(t)+cross*sin(t)) for t in
             seq(rng.uniform(-.45,.30),rng.uniform(1.12,1.69),23)]
        p.sweep(pts,rng.uniform(.00014,.00048),'latch' if j<5 else 'iridium',6)
    # Less height under the middle finger than at the rounded stops.
    p.box(q+n*.023,(.048,.019,.014),'cast',.004,along,cross,4,.008)
    p.turned(q,n,[(.019,.015),(.028,.0148),(.032,.0137),(.033,.0126)],'scotia',32)
    drive(p,q+n*.0331,n,.00785,'steel',.824+s,12)
    for a in SIDES:
        tip=q+n*.037+along*.069*a
        mid=q+n*.031+along*(a*.041)
        dx=(tip-q-n*.022).normalized()*a
        p.box(mid,(.079,.018,.013),'cast',.004,dx,cross,4,.007)
        p.box(mid+dx*.005+dx.cross(cross)*.0064,(.033,.005,.0013),
              'scotia',.0005,dx,cross,2)
        p.turned(tip,n,[(-.017,.009),(-.015,.012),(-.012,.013),(.004,.013),
                        (.009,.012),(.011,.011)],'latch',24)
        p.turned(tip,n,[(.0101,.011),(.0116,.0106),(.0123,.0097),
                        (.0127,.007),(.0129,.0035)],'polish',24)
        p.turned(tip,n,[(-.009,.0131),(-.007,.0134),(-.005,.0132)],'seal',24)
    p.finish()

def side_rail(s):
    """A shallow channel from the front of the slider to its aft stop."""
    p=Part(CHEEK[s]+'.Runner')
    def guide(x,z,d):
        return cheek(x,B.sill_z(x)+z,s,d)
    def strip(x0,x1,profile):
        for j,(z,d,m) in enumerate(profile):
            a=p.ring(guide(x,z,d) for x in seq(x0,x1,33))
            if j: p.join(last,a,m,False,True,s<0)
            last=a
    strip(6.278,7.938,((-.059,-.003,''),(-.056,.008,'cast'),(-.055,.012,'cast'),
          (-.051,.016,'scotia'),(-.048,.016,'scotia'),(-.047,.018,'latch'),
          (-.045,.018,'latch'),(-.044,.014,'steel'),(-.043,.006,'key'),
          (-.039,.005,'key'),(-.038,.006,'key'),(-.036,.010,'latch'),
          (-.035,.011,'brightwork'),(-.034,.010,'brightwork'),(-.033,.006,'cast'),
          (-.032,-.003,'cast')))
    for k,x in enumerate((6.313,7.13,7.895)):
        at=guide(x,-.042,.018)
        a=(guide(x+.02,-.042,.018)-guide(x-.02,-.042,.018)).normalized()
        n=V((.149,-s,-.36)).normalized()
        b=n.cross(a).normalized()
        p.box(at,(.052,.028,.014),'cast',.002,a,b,3,.006)
        drive(p,at+a.cross(b)*.00717,a.cross(b),.0046,'latch',.6+k)
    rng=random.Random(SEED+s)
    for x in seq(6.38,7.85,6):
        x+=rng.uniform(-.017,.017)
        at=guide(x,-.0449,.018)
        direction=(guide(x+.02,-.0449,.018)-guide(x-.02,-.0449,.018)).normalized()
        p.beam(at-X*.012,at+direction*rng.uniform(.011,.068),.0013,.00046,'brightwork',.0001,-s*Y)
    p.finish()

def demisters(p,s,top):
    for k,(x,length) in enumerate(DEFOGGERS):
        # Stop short of the padded roll and follow the change of rake.
        def pt(x): return top(x,.61)
        a=(pt(x+.04)-pt(x-.04)).normalized()
        b=(top(x,.71)-top(x,.51)).normalized()*s
        c=a.cross(b).normalized()
        b=c.cross(a)
        q=pt(x)
        p.box(q+c*.002,(length+.016,.039,.014),'scotia',.0029,a,b,3,.011)
        p.box(q+c*.0088,(length,.028,.0023),'ink',.0009,a,b,2,.009)
        p.box(q+c*.0096,(length-.006,.021,.001),'key',.0004,a,b,2,.007)
        # Opposed air vanes with four short ties across the mouth.
        for t in (-1,1):
            r=b*cos(.38)+c*sin(.38)*t
            p.box(q+c*.0107+b*.006*t,(length-.012,.006,.001),'cast',.0004,a,r,2)
        for t in (-.31,-.102,.102,.31):
            p.box(q+c*.0118+a*length*t,(.0034,.024,.0038),'latch',.00056,a,b,2)
        for t in SIDES:
            drive(p,q+c*.0092+t*a*(length*.5+.0028),c,.00338,'latch',2.5*t+k,6)

def sills():
    for s in SIDES:
        p=Part(CHEEK[s]+'.Sill')
        end=B.side(s,B.P_WING,B.P_OUTER)
        # Cheek closes at the edge of the board. Stagger the joins in the
        # vinyl roll so the break does not coincide with the sliding light.
        xs=(6.295,6.564,end.x,6.941,7.104,7.356,7.786,7.975)
        ys=(.828,.834,abs(end.y)-.001,.875,.900,.945,.995,1.032)
        def top(x,v):
            i=1
            while i<len(xs)-1 and x>xs[i]: i+=1
            t=(x-xs[i-1])/(xs[i]-xs[i-1])
            w=ys[i-1]+(ys[i]-ys[i-1])*t
            z=B.sill_z(x)-.058-.022*(1-v)**2
            return V((x,s*(w+(B.wall_y(x,z)+.008-w)*v),z))
        for i in range(len(xs)-1):
            def point(u,v): return top(xs[i]+(xs[i+1]-xs[i])*u,v)
            def inner(u,v):
                q=point(u,0)
                z=B.FLOOR-.007+(q.z-B.FLOOR+.007)*v
                return V((q.x,q.y,z))
            p.patch(point,5,6,'scotia',True,s<0)
            p.patch(inner,5,6,'console',True,s<0)
        # Filleted end under the rack return. No glimpse into the side box.
        for x in (xs[0],xs[-1]):
            def endcap(u,v):
                q=top(x,u)
                z=B.FLOOR-.006+(q.z-B.FLOOR+.006)*v
                return V((x,q.y,z))
            p.patch(endcap,6,1,'console',False,s<0)
        for a,b in ((xs[0],7.212+.006*s),(7.212+.006*s,xs[-1])):
            # Vary cross-section gently where the elbow bears.
            for i,x in enumerate(seq(a,b,31)):
                h=min(.00064,abs(x-a),abs(x-b))
                t=exp(-((x-7.429-.052*s)/.171)**2)
                q=top(x,0)+Y*s*.010-Z*.004
                line=p.ring(q+s*Y*cos(phi)*(.021+h)+Z*(sin(phi)*(.026-.004*t+h)+
                              .00132*sin(2*phi+.5)*t) for phi in (tau*k/24 for k in range(24)))
                if i: p.join(prev,line,'vinyl',True,True,s<0)
                else: p.face(line,'seal')
                prev=line
            p.face(line[::-1],'seal')
            seam=[top(x,0)+Y*s*.002+Z*.020 for x in seq(a,b,26)]
            p.sweep(seam,.00172,'boot',7)
        # Lower skirting sits into the deck along the seat rails.
        pts=[top(x,0) for x in xs]
        for a,b in zip(pts,pts[1:]):
            a.z=b.z=B.FLOOR+.0227
            p.beam(a,b,.018,.047,'boot',.004)
        demisters(p,s,top)
        p.finish()
        side_rail(s)


def front():
    for s in SIDES:
        for j in range(3): window(s,j)
    p=Part('Forward.closure')
    for s in SIDES:
        def forward(u,v):
            z=B.FLOOR-.008+(.264-B.FLOOR)*v
            w=B.wall_y(B.SHIELD_X,z)+.013
            y=u*w
            return (face_x(y,.249)+.167-.018*v*v*v,s*y,z)
        p.patch(forward,22,14,'radome',True,s<0)
        def ledge(u,v):
            y=.937*u
            return (face_x(y,.249)+.133+.037*v,s*y,.252-.003*v)
        p.patch(ledge,22,1,'key',False,s>0)
    p.finish()
    post()
    pillars()
    scuttle()
    for hand in SIDES:
        demist_slot(hand)
        heat_feed(hand)

def post():
    """Black upright, silver edge beads and the paired, paint-marked
    spring catches under the keyboard in facts_panel_1973."""
    p=Part('Mullion')
    a=V((6.453,0,.273))
    b=V((6.648,0,.756))
    z=(b-a).normalized()
    y=Y
    n=y.cross(z)
    L=(a-b).length
    def loc(u,v,h): return a+u*y+z*v+n*h
    def pad(u,v,h,w,l,d,m,e=.002,r=None,steps=3):
        p.box(loc(u,v,h),(w,l,d),m,e,y,z,steps,r)
    pad(0,L*.5,-.017,.097,L+.052,.123,'cast',.009,.018,5)
    pad(0,L*.5,.045,.089,L,.004,'key',.0016)
    pad(0,L*.5,.049,.073,L,.008,'piano',.0027)
    for s in SIDES:
        pad(s*.0428,L*.50,.0452,.0064,L-.016,.0056,'latch',.00125)
        pad(s*.0381,L*.51,.048,.0031,L-.020,.0047,'seal',.00092)
        pad(s*.0339,L*.51,.052,.00125,L-.031,.0022,'ink',.00042,steps=1)
    # Compressed rubber gaiter with the shadow of the old compound.
    pad(0,.042,.014,.117,.115,.091,'boot',.0085,.016,4)
    pad(0,.096,.017,.118,.015,.086,'seal',.005,.006)
    # Metal strap over the compressed rubber, with two little flush heads.
    pad(0,.096,.057,.090,.012,.008,'key',.002)
    pad(0,.096,.061,.089,.009,.0023,'cast',.00092,.002)
    pad(0,.102,.047,.100,.0034,.014,'iridium',.00089)
    for sign in SIDES:
        drive(p,loc(sign*.037,.096,.0622),n,.00369,'dullnickel',1.24-.67*sign,8)
    flecks(p,loc(-.021,.0994,.0622),n,y,5,.013,.001,'channel',SEED+87)
    flecks(p,loc(-.036,.106,.0546),n,y,7,.018,.0031,'soiled',SEED+71)
    # Spalls and old installation marks at the base of the post.
    paint_breaks(p,loc(-.032,.147,.05306),y,z,SEED+61,1.16)
    paint_breaks(p,loc(.031,.31,.05306),y,z,SEED+41,.67)
    # One turn-button, quite dark, with a turned rim catching the window.
    v=.2378
    cap=loc(0,v,.0528)
    p.turned(cap,n,[(-.001,.0132),(.0006,.01375),(.00135,.0130),(.00142,.0113)],'key',40)
    p.turned(cap,n,[(.001,.0116),(.0018,.0114),(.0024,.0109),(.0025,.0100)],'iridium',40)
    drive(p,cap+n*.0025,n,.00954,'latch',1.03,17)
    # Broken traces of the inspection paint, over the ring and the post.
    along=y*.82-z*.5724
    flecks(p,cap+along*.0152+n*.00030,n,along,13,.0069,.0023,'witness',SEED+117)
    flecks(p,cap+along*.0127+n*.00155,n,along,4,.0019,.00196,'witness',SEED+25)
    flecks(p,cap+along*.0109+n*.00253,n,along,6,.0029,.0022,'witness',SEED+93)
    flecks(p,cap+along*.0081+n*.00318,n,along,5,.0024,.0024,'witness',SEED+36)
    flecks(p,cap+along*.0053+n*.00382,n,along,8,.0036,.0023,'witness',SEED+41)
    for j,r in enumerate((.01545,.01603,.01679)):
        arc=[cap+n*.00026+(y*cos(t)+z*sin(t))*r for t in seq(1.33+.51*j,3.5-.29*j,23)]
        p.sweep(arc,.000143+.000056*(j==0),'iridium' if j else 'burnish',6)
    flecks(p,loc(-.0325,.169,.05312),n,z,6,.033,.00077,'cadmium',SEED+114)
    flecks(p,loc(.0331,.212,.05318),n,z,4,.012,.00116,'iridium',SEED+70)
    # Dark ball joint and indexing pin between the little painted tabs.
    v=L-.099
    pad(0,v,-.002,.162,.053,.108,'blueblack',.006,.011)
    pad(0,v,.051,.150,.047,.008,'key',.002)
    socket=loc(0,v,.054)
    p.turned(socket,n,[(0,.021),(.0032,.022),(.006,.021),(.012,.018),(.013,.013)],'cast',28)
    p.turned(socket,n,[(.012,.014),(.017,.0135),(.023,.0105),(.025,.0041)],'latch',32)
    p.turned(socket+n*.019,-z,[(.010,.0039),(.024,.003),(.027,.004),(.030,.0033)],'steel',16)
    for s in SIDES:
        pad(s*.060,v,.055,.027,.037,.018,'iridium',.004)
        pad(s*.060,v,.063,.028,.008,.0045,'witness',.0018,steps=2)
        pad(s*.050,L-.057,.046,.009,.072,.009,'latch',.0025)
        drive(p,loc(s*.06,v+.010,.064),n,.0042,'brightwork',s*.31)
    p.finish()

def pillars():
    for s in SIDES:
        p=Part(CHEEK[s]+'.Windscreen.pillar')
        a,b=V((6.317,s*.823,.150)),V((6.609,s*.561,.674))
        z=(b-a).normalized()
        y=z.cross(V((1.,-s*.16,0))).normalized()
        n=y.cross(z)
        L=(a-b).length
        def pose(u,v,h): return a+u*s*y+v*z+h*n
        def panel(u,v,h,w,l,d,m,e,r=None,steps=3):
            p.box(pose(u,v,h),(w,l,d),m,e,y,z,steps,r)
        panel(0,L*.5,-.017,.113,L+.056,.124,'cast',.011,.026,5)
        panel(-.004,L*.5,.042,.107,L+.018,.027,'key',.0085,.014)
        # The hand-worn inboard edge is separate from the bolted extrusion.
        panel(-.027,L*.51,.052,.054,L+.018,.032,'phenolic',.011,.018,5)
        panel(.021,L*.5,.057,.037,L-.002,.011,'scotia',.0036,.011)
        panel(.005,L*.535,.063,.0028,L-.071,.002,'iridium',.00087)
        panel(.040,L*.497,.053,.0041,L-.019,.009,'seal',.0016)
        panel(.045,L*.493,.049,.0045,L-.023,.0046,'latch',.0016)
        pillar_strap(p,pose,s,z,n)
        pillar_finish(p,pose,s,y,z,n)
        panel(.000,L-.012,.014,.127,.115,.111,'boot',.010,.024,4)
        panel(.006,.015,.010,.132,.115,.120,'seal',.009,.022)
        panel(.008,.074,.058,.112,.016,.021,'cast',.0031)
        for k,t in enumerate((.096,.217,.337,.459,.552)):
            v=t+.0005*sin(k**2+s)
            if k==2 and s<0:cross_head(p,pose(.023,v,.06252),n,.0056,.433)
            else:drive(p,pose(.023,v,.06252),n,.0055,'latch' if k!=3 else 'steel',k*k*1.83+s*.36)
            # Two faint crescents left by a tool turning across the rail.
            # The arcs shorten and vanish before reaching the gasket.
            if (k,s) in ((2,-1),(1,1),(3,1)):
                stops=(.6,1.44,1.83) if s<0 else (-1.7,-.82,-.33)
                for j,r in enumerate((.00661,.00719)):
                    pts=[pose(.023+r*cos(t),v+r*sin(t),.062527)
                         for t in seq(stops[j],stops[-1]+.25*j,13)]
                    p.sweep(pts,.000186+.00003*j,'burnish',6)
        # Grey-blue highlights on a few nicks at hand height.
        flecks(p,pose(.010,.310,.06273),n,z,4,.013,.00094,'iridium',SEED+s)
        # A hint of rubbed lacquer to break up the long glancing reflection.
        scuffs=((.009,.422,.013),(.012,.464,.008)) if s<0 else ((.035,.339,.017),)
        for k,(u,v,w) in enumerate(scuffs):
            flecks(p,pose(u,v,.06262),n,z,6,w,.00071,'burnish',SEED+105+k+s)
        p.finish()

def pillar_strap(p,pose,s,z,n):
    """Narrow return of the pressure frame outboard of the dark seal.
    The small domed rivets stay on the fixed side of the joint. See the
    paired lines to port in facts_panel_1973."""
    lo,hi=.058,.569
    # Closes against the side of the casting under both rubber boots.
    section=((.048,.034,'key'),(.048,.047,'seal'),(.044,.050,'key'),
             (.043,.051,'latch'),(.0431,.052,'latch'),(.044,.0527,'doubler'),
             (.045,.0529,'doubler'),(.048,.0529,'doubler'),(.053,.0529,'doubler'),
             (.058,.0529,'doubler'),(.059,.0529,'doubler'),(.061,.0526,'doubler'),
             (.062,.052,'latch'),(.0628,.0508,'doubler'),(.063,.0489,'doubler'),
             (.063,.024,'cast'),(.062,.022,'cast'),(.049,.021,'cast'))
    # Very shallow dishing where the rivets have been set. Only change
    # the exposed face, so the return stays bedded in the casting.
    pins=[(.053+.00026*sin(4*j+s),v+.00054*cos(2*j+s),.00032+.00011*sin(j*7+s))
          for j,v in enumerate(PILLAR_RIVETS)]
    stations=[lo,lo+.002]+[v+off for _,v,_ in pins
                           for off in (-.016,-.007,0.,.007,.016)]+[hi]
    def dish(u,v):
        return sum(depth*exp(-((v-t)/.009)**2-((u-center)/.0075)**2)
                   for center,t,depth in pins)
    for j,(u,h,m) in enumerate(section):
        row=p.ring(pose(u,v,h-dish(u,v) if h>.051 else h) for v in stations)
        if j: p.join(prev,row,m,False,True,s>0)
        prev=row
    for j,(u,v,depth) in enumerate(pins):
        q=pose(u,v,.0529-depth)
        p.turned(q,n,[(-.00017,.00353),(.00021,.00352),(.00027,.00325)],'key',11)
        p.turned(q,n,[(.00021,.00326),(.00061,.00296),(.00102,.00212),(.0012,.001)],
                 'latch' if j==4+s else 'cast',12)
    flecks(p,pose(.059,.299+s*.052,.05293),n,z,5,.021,.001,'burnish',SEED+122+s)

def scuttle():
    """Lap of the two-piece shield above the coaming. The windscreen
    sits in a compliant lower seal, with broad quiet fields on either side."""
    for s in SIDES:
        p=Part(CHEEK[s]+'.Scuttle')
        def surface(y,z,d=0.):
            return V((face_x(y,z)+RIM_DEPTH+d,s*y,z))
        def edge(t,dz,h):
            y=.04+.752*t
            z=.341-.097*t-.011*t*t
            # The rubber is thickest between fixings and dragged down at
            # the foot of each post. Let the upper radius take the strain.
            dent=.91*exp(-((t-.046)/.02)**2)+.64*exp(-((t-.332-.065*s)/.023)**2)
            ripple=.46*sin(36.7*t+s)+.18*sin(105*t+s*1.4)-dent
            stretch=max(0.,1-abs(dz-.001)*51)
            return surface(y,z+dz+.00122*stretch*ripple,h+.00155*stretch*ripple)
        # Feather the return into the tucked lower edge.
        profile=((-0.085,-.011,'scotia'),(-.083,.001,'scotia'),(-.076,.003,'boot'),
                 (-.055,.0038,'boot'),(-.013,.0036,'boot'),(-.009,.0046,'boot'),
                 (-.006,.009,'seal'),(-.003,.012,'seal'),(.000,.013,'seal'),
                 (.003,.012,'seal'),(.005,.009,'seal'),(.006,.004,'seal'),
                 (.0065,.003,'key'),(.008,.002,'key'),(.009,.003,'cast'),
                 (.0097,.00344,'cast'),(.0106,.00341,'burnish'),
                 (.0115,.0023,'cast'),(.012,-.001,'key'))
        for j,(dz,h,m) in enumerate(profile):
            line=p.ring(edge(t,dz,h) for t in seq(0.,1.,SEAL_STEPS))
            if j: p.join(prev,line,m,False,True,s<0)
            prev=line
        # Narrow fore-and-aft break near the outer fixing at the A pillar.
        for dz,m,r in ((0,'key',.0014),(.0024,'radome',.0013)):
            line=[surface(.671+.037*cos(t*pi)+dz,.245+.388*t) for t in seq(0.,1.,20)]
            p.sweep(line,r,m,7)
        p.finish()


# The bottom of the slanting pressure frame, above and forward of PANEL.
# Coordinates are outward distance from the centre line and height. Offsets
# are actual depths normal to the face (not a change in aircraft X).
def wind_axes(s):
    up=V((RETURN_RAKE,0.,1.)).normalized()
    n=V((1.,-.060*s,-RETURN_RAKE)).normalized()
    return up.cross(n),up,n

def wind(s,y,z,h=0.):
    normal=wind_axes(s)[2]
    return V((face_x(y,z)+RIM_DEPTH,y*s,z))+normal*h

def bottom(y):
    a=(y-.04)/.752
    return .341-.097*a-.011*a*a

def demist_slot(s):
    """Flattened outlets at the base of the fixed windscreen. The rubber
    behind runs on up into the corner. The ports feed the two seats."""
    p=Part(CHEEK[s]+'.Air.slot')
    rng=random.Random(SEED+212*s)
    u,v,n=wind_axes(s)
    def at(y,z,h):
        # Two spans between the casting at the post and the outer boot.
        return wind(s,y,bottom(y)-.019+z,h)
    for i,(a,b) in enumerate(((.061,.358+.009*s),(.360+.009*s,.723))):
        def mount(y):return at(y,0.,0.)
        x=(mount(b)-mount(a)).normalized()*s
        up=n.cross(x)
        profile=((-.051,-.019,''),(-.052,.004,'boot'),(-.051,.008,'boot'),
                 (-.049,.009,'seal'),(-.046,.009,'scotia'),(-.045,.014,'cast'),
                 (-.041,.020,'cast'),(-.037,.023,'vent'),(-.027,.027,'vent'),
                 (-.024,.0275,'vent'),(-.022,.026,'dullnickel'),(-.021,.024,'vent'),
                 (-.020,.020,'cast'),(-.013,.014,'key'),(-.003,.011,'key'),
                 (.0011,.010,'key'),(.0024,.009,'latch'),(.0029,.008,'vent'),
                 (.0027,.0052,'vent'),(.001,.0024,'seal'),(.001,-.009,'seal'))
        rows=[]
        for j,(z,h,m) in enumerate(profile):
            line=p.ring(at(y,z,h) for y in seq(a,b,12))
            if j: p.join(rows[-1],line,m,False,True,s<0)
            rows.append(line)
        for t in (0,-1):
            p.face([r[t] for r in rows],'cast')
        # Air blade in the mouth, front and back under curled edges.
        for dz,h,m in ((-.009,.017,'vent'),(-.016,.0202,'cast')):
            q=[at(y,dz,h) for y in seq(a+.004,b-.004,9)]
            p.sweep(q,.00110,m,7)
        for j,c in enumerate((.023,.316,.672,.981) if i else (.029,.514,.969)):
            y=a+(b-a)*c+rng.uniform(-.003,.003)
            centre=at(y,-.011,.018)
            p.box(centre,(.004,.032,.0047),'vent',.00088,x,up-n*.44,1)
            if j==0 or c>.9:
                k=at(y,-.0305,.0259)
                p.turned(k,n,[(-.0017,.00445),(.0004,.00444),(.00082,.00386)],'iridium',10)
                p.turned(k,n,[(.00053,.0032),(.0013,.003),(.00165,.0026)],'satin',10)
                p.beam(k+.0017*n-.0028*x,k+.0017*n+.0028*x+.0006*up,.00089,.00018,'key',0.,n)
            if j==1:
                flecks(p,at(y+.012,-.023,.02767),n,x,8,.037,.00132,'cadmium',SEED+s+i)
    p.finish()

def heat_feed(s):
    """Heater terminals on the stationary lower return. The reworked
    starboard connection has its own sheathed test lead and cloth bands.
    All tails bend down into glands, recessed behind the rubber at the lip."""
    p=Part(CHEEK[s]+'.Heater')
    u,v,n=wind_axes(s)
    def point(y,dz,h): return wind(s,y,bottom(y)+dz,h)
    station=.624 if s>0 else .658
    q=point(station,.073,.002)
    plate(p,q+v*.0397-n*.0016,u,v,'G-1' if s<0 else 'D-2',.033,SEED+s*38)
    cover='porcelain' if s>0 else 'terminal'
    # Cast housing, insulating mount and paired studs. A lip keeps the
    # wires off the painted pressure frame.
    p.box(q,(.059,.055,.010),'key',.003,u,v,3,.010)
    p.box(q+n*.005,(.055,.052,.008),cover,.0026,u,v,3,.008)
    p.box(q+n*.011,(.036,.037,.012),'saddle',.0031,u,v,3,.007)
    p.box(q+n*.0168,(.032,.029,.004),'scotia',.00125,u,v,2,.006)
    for j in SIDES:
        pos=q+u*(j*.0218)+v*(j*.0157)+n*.0091
        drive(p,pos,n,.00384,'brightwork',j*s*.904+s*.45,6)
    for j in (0,1):
        d=station+.0067*(j*2-1)
        contact=q+u*s*(d-station)+n*.020
        p.turned(contact,n,[(-.0021,.00698),(.001,.00693),(.0022,.00574)],'iridium',14)
        p.turned(contact,n,[(.001,.0054),(.006,.0054)],cover,6,phi=s*.55+.25*j)
        p.turned(contact,n,[(.005,.0035),(.0074,.0034),(.0081,.0028)],'latch',12)
        cut=u*cos(.238+j*.98)+v*sin(.238+j*.98)
        p.beam(contact+n*.00814-cut*.00245,contact+n*.00814+cut*.00245,
               .00093,.000235,'key',0.,n)
        # The two conductors under their sleeves are bent by hand.
        lead='testlead' if s>0 and j==0 else 'lead'
        path=[contact+n*.0031+v*.001,contact+n*.003-v*.010,contact+n*.0038-v*.021]
        radius=.00425 if s>0 else .0034
        if s>0:
            h=.0145
            a=.333
            b=.580+j*.006
            def run(y):
                r=(y-a)/(b-a)
                sag=(.0027+.00146*j)*sin(r*3*pi)**2
                return point(y,.030-.00913*j-sag,h+.0027*sin(r*3*pi))
            path+=[contact+n*.0029-v*(.027+j*.0034),
                   point(d-.003,.042-.006*j,.020),
                   point(d-.010,.035-.007*j,.017),
                   point(d-.018,.0315-.009*j,.0148)]
            path.extend(run(y) for y in seq(b,a,26))
            path.extend((point(a-.010,.030-.009*j,.015), point(a-.018+.004*j,.028-.010*j,.017),
                         point(a-.026+.008*j,.023-.010*j,.018), point(a-.032+.010*j,.012-.004*j,.019),
                         point(a-.033+.010*j,.005,.015), point(a-.033+.010*j,.002,.001)))
        else:
            path.extend((point(d+.001,.040,.023),point(d+.004,.027,.021),
                         point(d+.004,.020,.017),point(d+.003,.014,.009),point(d,.012,-.001)))
        p.sweep(path,radius,lead,10)
        p.sweep(path[:3],radius+.00115,'boot',9)
        p.sweep([path[1].lerp(path[2],a) for a in (.39,.79)],radius+.00128,'fibre',10)
    if s>0:
        # Four rubber-lined P clips about a palm apart and an identification cuff.
        x=(point(.5,0,0)-point(.32,0,0)).normalized()
        up=n.cross(x).normalized()
        for i,f in enumerate((.338,.415,.498,.578)):
            c=point(f,.0251,.0142)
            p.box(c-n*.0058,(.013,.030,.016),'seal',.003,x,up,2,.006)
            p.box(c+n*.0009,(.010,.025,.013),'saddle',.003,x,up,3,.004)
            p.box(c+up*.019-n*.011,(.012,.020,.0067),'saddle',.002,x,up,2,.005)
            p.beam(c+up*.011+n*.005,c+up*.016-n*.011,.010,.0035,'saddle',.0006,up)
            drive(p,c+up*.021-n*.0076,n,.00393,'satin' if i==1 else 'latch',.71*i,5)
        # A narrow cuff around the lower conductor. The index turns
        # with the slight loosening of the pair between the P clips.
        c=point(.449,.0172,.0121)
        p.turned(c,x,[(-.011,.006),(-.010,.0064),(.010,.0062),(.011,.005)],'porcelain',12)
        for t in (.004,.0067):
            p.turned(c,x,[(t,.0063),(t+.00112,.00635)],'cast',12,False)
        gland=point(.305,.008,.007)
        p.box(gland,(.046,.034,.018),'cast',.004,x,up,3,.008)
        p.box(gland+n*.008,(.045,.029,.005),'terminal',.00175,x,up,2,.006)
        p.box(gland+n*.012,(.028,.022,.012),'boot',.003,x,up,3,.005)
        for side in SIDES:
            drive(p,gland+n*.01066+x*(side*.0173),n,.00319,'brightwork',side*.92,5)
        # Protection at the exit and a narrow lacing cord at the first bend.
        for j in (0,1):
            pts=[point(.301+.010*j,.009,.019),point(.301+.010*j,.014-.002*j,.019),
                 point(.307+.008*j,.023-.010*j,.018)]
            p.sweep(pts,.00511,'seal',9)
        for delta in (0.,.0024):
            c=point(.537+delta,.0211,.017)
            p.turned(c,x,[(-.00077,.0045),(-.0004,.00517),(.00038,.00515),(.00077,.0045)],
                        'porcelain',9,False)
    p.finish()


def track_surface():
    """Long scuff under the runner on each seat rail, softened at its ends.
    Use the aircraft axes, so the grain follows the extrusion on every lip."""
    m=paint('runner','89877D',.36,.79)
    b=craft.principled(m)
    nt=m.node_tree
    co=nt.nodes.new('ShaderNodeTexCoord')
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(co.outputs['Object'],sep.inputs[0])
    direction=nt.nodes.new('ShaderNodeVectorMath')
    direction.operation='MULTIPLY'
    direction.inputs[1].default_value=(4.3,365.,3.)
    nt.links.new(co.outputs['Object'],direction.inputs[0])
    flow=craft._noise(nt,1,coords=direction.outputs[0]).outputs['Fac']
    center=craft._math(nt,'SUBTRACT',sep.outputs['X'],B.SEAT[0]+.118)
    dist=craft._math(nt,'ABSOLUTE',center)
    fade=craft._math(nt,'SUBTRACT',1.4,craft._math(nt,'MULTIPLY',dist,2.),True)
    mask=craft._math(nt,'MULTIPLY',fade,craft._math(nt,'MULTIPLY',
                    craft._math(nt,'SUBTRACT',flow,.30),2.34,True))
    c=craft._mix_color(nt,mask,(.111,.12,.128),(.376,.372,.334))
    nt.links.new(c,b.inputs['Base Color'])
    nt.links.new(craft._math(nt,'SUBTRACT',.48,craft._math(nt,'MULTIPLY',mask,.262)),
                 b.inputs['Roughness'])

def floor():
    track_surface()
    z=B.FLOOR
    p=Part('Sandwich.floor')
    x=(X0+X1)*.5
    rails=B.RAIL_Y
    def lim(x,y):
        w=B.wall_y(x,z)+.015
        return min(w,max(-w,y))
    def board(a,b,y0,y1,h,d,m):
        for j,(y,drop) in enumerate(((y0,-d),(y0,-.001),(y0+.001,0),
                                   (y1-.001,0),(y1,-.001),(y1,-d))):
            row=p.ring((x,lim(x,y),h+drop) for x in seq(a,b,10))
            if j: p.join(prev,row,m,False,False)
            prev=row
    board(X0,X1,-1.155,1.155,z-.014,.039,'key')
    # Stagger the joints at the frame stations.
    for k,(y0,y1) in enumerate(zip((-1.18,)+rails,rails+(1.18,))):
        start=X0
        for j in range(1+k%2,10,2):
            stop=min(X0+B.FRAME_PITCH*j,X1)
            board(start+.0007,stop-.0006,y0+.019,y1-.019,z,.017,'floor')
            if stop==X1: break
            start=stop
    p.finish()
    rail_length=X1-X0-.001
    for k,y in enumerate(rails):
        p=Part('Seat.track.'+str(k+1))
        p.box((x,y,z-.0106),(rail_length,.0383,.010),'dark',.00075)
        for q in SIDES:
            p.box((x,y+q*.012,z-.005),(rail_length,.014,.010),'runner',.00086)
            p.box((x,y+q*.0054,z-.0019),(rail_length,.0029,.0035),'iridium',.00060)
        # Dark recesses in the slot, with an alloy rim and a relieved end.
        for j in range(TRACK_STOPS):
            pos=(X0+.072+j*.092,y,z)
            p.turned(pos,Z,[(-.006,.0045),(-.0048,.0045),(-.0046,.0040)],'cast',7,False)
            p.turned(pos,Z,[(-.0056,.0039),(-.0051,.0039)],'key',6)
        for j in range(4):
            pos=V((X0+.221+2*j*B.FRAME_PITCH,y+(-1)**j*.0113,z-.00009))
            drive(p,pos,Z,.00417,'latch',1.494*k-2.817*j,5)
        p.finish()

def partition():
    p=Part('Aft.partition')
    z=B.FLOOR
    def blank(u,v):
        h=z-.012+(1.232-z)*v
        w=B.wall_y(X1,h)+.018
        return (X1-.042,w*(1-2*u),h)
    p.patch(blank,2,28,'wall',False)
    p.box((X1-.051,0,.154),(.030,.703,1.766),'key',.004)
    p.box((X1-.074,0,.154),(.035,.642,1.758),'padded',.006)
    for s in SIDES:
        p.box((X1-.124,.367*s,.154),(.190,.072,1.754),'lining',.005)
        p.box((X1-.221,.375*s,.154),(.025,.060,1.756),'gasket',.006)
        p.box((X1-.093,.307*s,.151),(.007,.017,1.736),'wall',.0012)
    p.box((X1-.133,0,1.041),(.201,.801,.072),'lining',.006)
    p.box((X1-.151,0,z+.008),(.184,.693,.022),'latch',.0035)
    for x in seq(X1-.215,X1-.117,4):
        p.box((x,0,z+.019),(.006,.643,.003),'seal',.001)
    p.box((X1-.093,0,z+.113),(.007,.602,.186),'cast',.0017)
    p.box((X1-.093,-.245,.206),(.015,.069,.164),'cast',.004)
    p.sweep([(X1-x,-.245,h) for x,h in ((.094,.259),(.128,.259),(.139,.254),
                (.143,.245),(.143,.166),(.139,.157),(.126,.152),(.094,.152))],.009,'latch',12)
    for h in (-.5,.25,.91):
        p.turned((X1-.094,.315,h),Z,[(-.045,.0075),(.044,.0075)],'latch',10)
    p.finish()

def ceiling_join():
    p=Part('Crown.batten')
    # The port and starboard liner joins stagger under one finishing strip.
    for j,(y,h,m) in enumerate(((-.028,.002,'lining'),(-.026,-.004,'padded'),
                    (-.024,-.006,'padded'),(-.018,-.006,'wall'),(-.014,-.004,'wall'),
                    (.014,-.004,'wall'),(.018,-.006,'wall'),(.024,-.006,'padded'),
                    (.026,-.004,'padded'),(.028,.002,'lining'))):
        line=p.ring((x,y,B.roof_z(x,y)+h) for x in seq(7.85,X1-.022,18))
        if j: p.join(prev,line,m,False,True,True)
        prev=line
    p.finish()

def overhead():
    x0,x1,y,z=B.OVERHEAD
    j=B.JACK
    p=Part('Overhead')
    # Continuous flat underside at the plug. LIFE fits the socket itself.
    # The tilted fill rectangle clips the underside of a uniform box.
    # Step up above those two removable trays and close into the ceiling.
    p.box(((x0+x1)/2,0,j.z+.073+TRAY_LIFT),(x1-x0,y*2,.146),'console',.011,steps=3)
    for xa,xb in ((x0,7.046),(7.459,x1)):
        p.box(((xa+xb)*.5,0,j.z+.022),(xb-xa,2*y-.003,.044),'console',.003,steps=3)
    p.box((x0+.050,0,z+.049),(.115,.650,.098),'scotia',.011,steps=4,r=.020)
    p.box((x0+.100,0,z+.011),(.016,.617,.021),'gasket',.004)
    p.box((x0+.103,0,z+.010),(.015,.585,.012),'cast',.002)
    for s in SIDES:
        p.box(((x0+x1)*.5,s*(y-.018),j.z+.012),(x1-x0,.042,.045),
              'vinyl',.009,steps=4,r=.018)
        p.box(((x0+x1)*.5,s*(y-.043),j.z-.0012),(x1-x0-.064,.007,.008),'seal',.0022)
    # Close the back of the console into the crown.
    p.box((x1-.28,0,j.z+.161),(.592,.637,.190),'padded',.021,steps=3)
    p.finish()
    sections=((x0+.061,0.,.091,.585),(x0+.248,-.011,.258,.339),
              (x0+.588,.100,.401,.372),(x0+.588,-.189,.401,.181),
              (x0+1.022,0,.409,.586))
    p=Part('Overhead.service')
    for i,(x,c,w,h) in enumerate(sections):
        top=z if i==0 else j.z+(TRAY_LIFT if i in (2,3) else 0.)
        p.box((x,c,top-.001),(w+.0036,h+.0036,.008),'key',.0014)
        p.box((x,c,top-.0016),(w,h,.010),'frame' if i<2 else 'cast',.0015,steps=3,r=.0041)
        for a in SIDES:
            for b in SIDES:
                drive(p,V((x+a*(w*.5-.012),c+b*(h*.5-.012),top-.00664)),
                      -Z,.00436,'latch',i*1.22+a*.19+b*.52,5)
    # Padded returns. Leave working clearance for the upper
    # reflected fill and the jack on the adjacent blank section.
    for s in SIDES:
        p.box((6.887,.232*s,j.z-.001),(.191,.074,.018),'padded',.006,steps=3,r=.015)
    p.finish()
    keys()
    knobs()
    toggles()
    wiring()
    domes()

def keys():
    x0,_,_,z=B.OVERHEAD
    p=Part('Overhead.keys')
    yy=-.242
    rng=random.Random(SEED+109)
    key=0
    p.box((x0+.049,-.002,z-.008),(.055,.541,.006),'seal',.0016)
    for count in BUTTON_GROUPS:
        for i in range(count):
            x=x0+.050
            c=yy+rng.uniform(-.00045,.00045)
            low=z-.0207+rng.uniform(-.00042,.00036)
            if key in SUNKEN: low+=.0047
            p.box((x,c,z-.012),(.039,.030,.012),'piano',.002,steps=2,r=.005)
            p.box((x,c,z-.0158),(.030,.022,.008),'key',.00115)
            p.box((x,c,low),(.025,.018,.021),'keytop' if key!=6 else 'bone',.0012,
                  steps=3,r=.00259)
            p.box((x,c,low-.0105),(.020,.012,.00057),'bone',.00024)
            key+=1
            yy+=.033
        yy+=.0195
    p.finish()

def knobs():
    x0=B.OVERHEAD[0]
    p=Part('Overhead.selectors')
    for k in range(KNOBS):
        x=x0+.239 if k<4 else x0+.887
        a=(k%4-1.5)*(.066 if k<4 else .13)
        center=V((x,a,B.JACK.z-.0064))
        p.turned(center,-Z,[(0,.022),(.002,.022),(.003,.020)],'key',24)
        p.turned(center,-Z,[(.002,.018),(.006,.018),(.008,.016)],'latch',20)
        p.turned(center,-Z,[(.005,.0166),(.009,.017),(.012,.015),
                 (.022,.0148),(.025,.0142),(.026,.0128)],'blueblack',24)
        t=SELECTORS[k]*DEG
        radial=X*cos(t)+Y*sin(t)
        p.beam(center-Z*.026,center-Z*.026+.012*radial,.0017,.0012,'bone')
        for j in range(8):
            phi=(j-4)*.531
            direction=V((cos(phi),sin(phi),0))
            q=center+direction*.0241-Z*.00046
            p.beam(q,q+direction*(.0048 if j in (0,4,7) else .0032),.0012,.00061,'mark')
        for j in range(12):
            phi=t+j*pi/6.
            q=center+V((cos(phi),sin(phi),0))*.0148
            p.turned(q,-Z,[(.010,.00174),(.022,.00131),(.024,.00086)],'piano',6)
    p.finish()

def toggles():
    p=Part('Overhead.toggles')
    # Three and four, with clear space above the bounce on the wrist.
    locations=[(x,y) for x in (7.146,7.314) for y in (-.241,-.181,-.135)]
    locations.extend((x,y) for x in (7.306,7.397) for y in (-.038,.047,.143,.222))
    assert len(locations)==TOGGLES
    for k,(x,y) in enumerate(locations):
        center=V((x,y,B.JACK.z+TRAY_LIFT-.0065))
        p.turned(center,-Z,[(0,.011),(.0014,.011),(.002,.010)],'key',16)
        p.turned(center,-Z,[(.002,.0089),(.005,.0089),(.006,.008)],'latch',6,phi=1.1*k)
        p.turned(center,-Z,[(.005,.0066),(.007,.0066),(.008,.0058)],'ink',14)
        n=V((.368 if k in THROWN else -.416,.011*sin(k),-1)).normalized()
        p.turned(center,n,[(0,.0045),(.011,.003),(.023,.004),(.031,.004)],'polish',12)
        p.turned(center+n*.024,n,[(-.003,.0048),(.009,.0052),(.011,.0048),(.012,.003)],
                 'new' if k==FRESH else 'blueblack',12)
        for a in SIDES:
            p.box(center+X*(a*.018)-Z*.00059,(.001,.0078,.00052),'mark')
        if k in (2,6,9):
            for t in SIDES:
                pts=[center+X*u+Y*(t*.015)+Z*v for u,v in (
                     (-.020,.0007),(-.020,-.023),(-.016,-.032),(-.012,-.034),
                     (.010,-.034),(.017,-.030),(.019,-.023),(.019,.0007))]
                p.sweep(pts,.0019,'brightwork',7)
    p.finish()

def wiring():
    x0,x1,y,z=B.OVERHEAD
    clips=CABLE_CLIPS
    for s in SIDES:
        p=Part(CHEEK[s]+'.Loom')
        def point(x):
            return V((x,s*(y+.024),.776+.043*(x-clips[0])))
        start=point(clips[0])
        path=[start+V((dx,s*dy,dz)) for dx,dy,dz in
              ((-.100,-.047,-.006),(-.097,-.031,-.006),(-.086,-.015,-.005),
               (-.065,-.004,-.004),(-.036,0,-.002))]
        for i,x in enumerate(clips):
            o=point(x)
            p.turned(o,X,[(-.012,.0118),(-.010,.0132),(.010,.0132),(.012,.0118)],'seal')
            p.turned(o,X,[(-.0075,.0132),(-.007,.0145),(.0067,.0145),(.0075,.0132)],'latch')
            p.box(o-Y*(s*.021),(.016,.026,.024),'steel',.001)
            p.box(o-Y*(s*.016)-Z*.010,(.014,.029,.004),'latch',.001)
            if i+1==len(clips):
                path.append(o)
                break
            for k in range(12):
                u=k/12
                droop=(.009+.002*sin(i*7+s))*4*u*(1-u)
                path.append(point(x+(clips[i+1]-x)*u)-Z*droop+Y*droop*.17*s)
        path.extend(o+V((dx,s*dy,dz)) for dx,dy,dz in
               ((.032,0,.002),(.057,-.002,.005),(.076,-.007,.006),
                (.092,-.018,.009),(.099,-.033,.010),(.101,-.048,.011)))
        p.sweep(path,shared.FLIGHT_LOOM_D*.5,'loom',14)
        p.finish()

def domes():
    for s in SIDES:
        p=Part(CHEEK[s]+'.Dome')
        q=V((B.OVERHEAD[1]-.177,s*.204,B.JACK.z-.007))
        p.turned(q,-Z,[(-.001,.051),(.007,.051),(.010,.049),(.014,.044)],'scotia',36)
        p.turned(q,-Z,[(.009,.050),(.011,.0498),(.012,.047)],'latch',36)
        p.turned(q,-Z,[(.013,.040),(.017,.040),(.021,.034),
                         (.025,.021),(.026,.009)],'lens',40)
        for i in range(1,5):
            r=.0076*i
            h=.0269-.0054*(i/4)**2
            p.turned(q,-Z,[(h-.001,r+.00062),(h,r+.00012),(h+.00018,r-.00044)],'lens',28,False)
        p.finish()

def build():
    global collection
    collection=bpy.data.collections.new('SHELL')
    bpy.context.scene.collection.children.link(collection)
    materials()
    loft()
    front()
    sills()
    floor()
    partition()
    ceiling_join()
    overhead()
