"""Flight 376 • panel above the two scopes. Positive d points aft toward the pilots.
Except for lamp and base interfaces, dimensions are in mm from x=base.PX.
Part batches the small details of one removable assembly. Each .commit()
makes one mesh. The eight crystals and eight moving blades remain separate.

The installation follows facts_panel_1973. Dial legends, operating readings,
selection inserts and the lamp cut-offs are reconstructions. Keep the low face
glow subordinate to SCOPES and verify the trim aperture after any hood work.
All motion is stored in Blender actions. No build operations run on import.
"""
import math
from math import pi, tau, sin, cos, radians, sqrt, hypot, atan2
import random
import bpy
from mathutils import Vector, Matrix
import base, shared, craft, assets

SEED = 3761973
PREFIX = 'PANEL_'
HALF, TOP, BOTTOM = base.HALF*1000, base.P_TOP*1000, base.P_BOTTOM*1000
SHELF = base.SCOPE_RECT[3]*1000
ORIGIN = Vector((base.PX, 0, 0))
SIDES = (-1,1)
# Stations left to right facing the nose, two rows from the bottom up.
ENGINES = (-236,-166,-11,59)
LEVELS = (123,182)
TAPES = (-106,-71)
COLUMNS = (118,146,174,202)
SELECTORS = (-234,-162,-54,54,162,234)
N_ENGINE = len(ENGINES)
N_TAPE = len(TAPES)
N_SELECTOR = len(SELECTORS)
N_COLUMN = len(COLUMNS)
LENS_ROWS = (74,183.16)
SLOT_ANGLES = (22,0,-31,0,48,-17,0,72)

# Order of BROW_LIGHTS followed by the separate beam for the hand in S3.
LAMPS = (('port',.21),('starboard',.29),('centre',.19),('trim',.34))
BROW_AREA = (230.,25.)
TRIM_AREA = (132.,48.)
BROW_RGB = (1.,.394,.127)
TRIM_RGB = (1.,.624,.342)
TRIM_SPREAD = 29.
BAFFLE_BAYS = 6
GRIP_CENTRES = (307.,363.)  # port and starboard, along each upper rail
# Cruise settings, running a little lower on no. 4. The pointer, shaft
# percentage counter and both sets of tapes use the same engine order.
READINGS = ((94.8,96.4,93.9,92.8),(98.9,98.1,97.8,97.4))
TEMP_C = (661,687,638,630)
FLOW = (4.62,4.79,4.30,4.06)
FLOW_ZERO, FLOW_PITCH = 92.75,11.49
FLOW_RAIL = 134.17
OLD_LENSES = (1,3,6)
CHIPS = (0,3,5,6)
WIPES = (1,4)
# The crystals are seated slightly differently. Parabolic rise and roll
# in mm, pitch and yaw in degrees. The seat is under the retaining lip.
CROWNS = (2.89,2.37,1.09,3.08,2.46,.28,.63,1.01)
# Additional roll in the last few millimetres of each pressure-formed cover.
ROLLS = (.86,1.94,.86,.74,1.06,.72,.64,.63)
PITCH = (-1.21,-1.34,-.63,-1.75,.24,1.79,.3,-.77)
YAW = (1.78,.55,-.6,1.43,-1.61,1.12,1.42,-1.71)
# Edge light in each diffuser. Yellowed inserts in bays 1 and 3.
FLAG_LIGHT = (.088,.041,.012,.064,.054,.099,.069,.043)
FLAG_TURN = (-.17,1.36,-.36,.12,-.24,-1.51,.09,-.47)
PULL_LIGHT = (.074,.035,.060,.043)
# Light transmission through the lower keys, HP/LP pairs then the TGT bank.
KEY_LIGHT = (1.02,.79,.33,.92,.61,.98,.79,.26,.95,.68,.83,1.04)
KEY_RAKE = (-2.1,1.6,1.9,-.2,-.7,2.7,.5,1.45,1.1,-1.4,.82,1.94)
REPAIR = (216.,264.)
RNG = random.Random(SEED)
M = {}
SCREWS = []

# ---- Finishes -----------------------------------------------------------------
def paint(name, col, rough, metal=0., glow=0., light=shared.AMBER, vary=0., coat=0.):
    mat = bpy.data.materials.new(PREFIX+('EMIT_' if glow else '')+name)
    mat.diffuse_color = shared._linear(col)
    p = craft.principled(mat)
    for key,val in [('Base Color',mat.diffuse_color),('Roughness',rough),
                    ('Metallic',metal),('Coat Weight',coat),('Coat Roughness',.17)]:
        p.inputs[key].default_value = val
    if glow:
        p.inputs['Emission Color'].default_value = shared._linear(light)
        p.inputs['Emission Strength'].default_value = glow
        mat.cycles.emission_sampling = 'NONE'
    if vary:
        craft.vary(mat, hue=.011, value=vary, rough=.155, scale=32, seed=1.6)
    M[name] = mat
    return mat

def lens(name,wipe=None):
    # Optically thin, shadow-transparent. Local axes in each crystal are
    # centred on its spindle for the scuffs in reflection and the two wipes.
    mat=bpy.data.materials.new(PREFIX+name)
    mat.use_nodes=True
    M[name]=mat
    nt=mat.node_tree
    nt.nodes.clear()
    L=nt.links.new
    def add(node,x,y):
        n=nt.nodes.new('ShaderNode'+node)
        n.location=(x,y)
        return n
    out=add('OutputMaterial',820,150)
    mix=add('MixShader',610,150)
    gl=add('BsdfAnisotropic',340,-65)
    tr=add('BsdfTransparent',340,140)
    tr.inputs[0].default_value=(.98,.982,.985,1)
    gl.inputs['Color'].default_value=(.51,.68,.89,1)
    gl.inputs['Roughness'].default_value=.109
    if name in ('crown','coated'):
        # Clear centre, a little uneven at the seat. Real reflections of the
        # crew, windows and troughs follow the camera on the push.
        tc=add('TexCoord',-1100,-380)
        coarse=craft._noise(nt,87.,2.,coords=tc.outputs['Object'])
        # Haze in the hard-to-clean crescent near a threaded rim scatters
        # the image of the trough instead of printing a continuous arc.
        wear=add('Attribute',-870,-260)
        wear.attribute_name=PREFIX+'internal'
        smooth=.068 if name=='coated' else .084
        haze=craft._math(nt,'ADD',smooth,wear.outputs['Fac'])
        gloss=craft._math(nt,'ADD',haze,craft._math(nt,'MULTIPLY',coarse.outputs['Fac'],.132))
        L(gloss,gl.inputs['Roughness'])
        gl.inputs['Color'].default_value=(.57,.82,.99,1)
    fres=add('Fresnel',120,340)
    # Combined weak returns from both sides of the cover, modelled in
    # one glossy lobe. The clear rectangular inserts have just one return.
    fres.inputs['IOR'].default_value=1.455 if name=='window' else 1.67
    if name=='coated':
        fres.inputs['IOR'].default_value=1.71
        gl.inputs['Color'].default_value=(.157,.44,.99,1)
    L(fres.outputs[0],mix.inputs[0])
    if wipe:
        gl.inputs['Color'].default_value=(.44,.68,.92,1.)
        # The port N2 glass faces the end of the nearest long lamp. Use a
        # broader reflection on this crystal to keep glints off the numbers.
        if name=='buffed': fres.inputs['IOR'].default_value=1.54
        tc=add('TexCoord',-1110,-460)
        offset=add('VectorMath',-901,-410)
        offset.operation='SUBTRACT'
        offset.inputs[1].default_value=(.016,*wipe)
        dist=add('VectorMath',-690,-410)
        dist.operation='LENGTH'
        L(tc.outputs['Object'],offset.inputs[0])
        L(offset.outputs[0],dist.inputs[0])
        fine=add('TexNoise',-500,-420)
        fine.noise_dimensions='1D'
        fine.inputs['Scale'].default_value=476. if name=='buffed' else 648.
        fine.inputs['Detail'].default_value=1.
        L(dist.outputs['Value'],fine.inputs['W'])
        block=add('MapRange',-450,-100)
        for i,v in enumerate((.044,.050,0.,1.),1):
            block.inputs[i].default_value=v
        L(dist.outputs['Value'],block.inputs[0])
        mask=craft._math(nt,'MULTIPLY',fine.outputs[0],block.outputs[0])
        dry=.119 if name=='buffed' else .122
        gloss=craft._math(nt,'ADD',dry,craft._math(nt,'MULTIPLY',mask,.199))
        L(gloss,gl.inputs['Roughness'])
        blend=craft._math(nt,'ADD',fres.outputs[0],craft._math(nt,'MULTIPLY',mask,.047))
        L(blend,mix.inputs[0])
        # The last wipe leaves a little grey film in the shoulder of the
        # glass. Only the rough part diffuses, on the same interrupted arc.
        scatter=add('BsdfDiffuse',120,-330)
        scatter.inputs['Color'].default_value=(.18,.21,.24,1.)
        streak=add('MixShader',363,-297)
        # A heavier streak in each wiped area, mixed with the
        # fine ripples of the cloth. Break up the edges with the same noise.
        radius=.053 if name=='buffed' else .048
        line=craft._math(nt,'ABSOLUTE',craft._math(nt,'SUBTRACT',dist.outputs['Value'],radius))
        trail=craft._math(nt,'SUBTRACT',1.,craft._math(nt,'MULTIPLY',line,424.),True)
        trace=craft._math(nt,'MULTIPLY',mask,craft._math(nt,'ADD',.173,
                           craft._math(nt,'MULTIPLY',trail,.51)))
        L(trace,streak.inputs[0])
        L(tr.outputs[0],streak.inputs[1])
        L(scatter.outputs[0],streak.inputs[2])
    if name=='reader':
        # The lower edge beneath the transverse brace is hard to wipe.
        # Let it scatter a little of the light from the brow.
        tc=add('TexCoord',-790,-152)
        fleck=craft._noise(nt,203.,2.,coords=tc.outputs['Object'])
        edge=add('Attribute',-520,-158)
        edge.attribute_name=PREFIX+'internal'
        soil=craft._math(nt,'MULTIPLY',edge.outputs['Fac'],fleck.outputs['Fac'])
        L(craft._math(nt,'ADD',.084,soil),gl.inputs['Roughness'])
        gl.inputs['Color'].default_value=(.75,.93,.98,1)
        fres.inputs['IOR'].default_value=1.80
        scatter=add('BsdfDiffuse',134,-363)
        scatter.inputs['Color'].default_value=(.18,.153,.129,1.)
        streak=add('MixShader',363,-297)
        L(soil,streak.inputs[0])
        L(tr.outputs[0],streak.inputs[1])
        L(scatter.outputs[0],streak.inputs[2])
    L((streak if wipe or name=='reader' else tr).outputs[0],mix.inputs[1])
    L(gl.outputs[0],mix.inputs[2])
    L(mix.outputs[0],out.inputs[0])


def hide_finish(patch=False):
    """Photographed grain only. The dye, corner wear and polish are local."""
    if patch:
        mat=paint('patch','#55352F',.49,.029,vary=.23)
    else:
        mat=paint('lip','#3C2323',.416,.02,vary=.21)
    bs=craft.principled(mat)
    nt=mat.node_tree
    L=nt.links.new
    # Split out the disp map only. Other packages can still reuse this image.
    previous=set(bpy.data.images)
    leather=assets.image(assets.path('leather_red_02','disp'),'Non-Color')
    if leather not in previous:
        leather.name=PREFIX+'Grain leather_red_02'
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.name='pressed grain'
    tex.projection='BOX'
    tex.projection_blend=.31
    tex.image=leather
    ob=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    uv=nt.nodes.new('ShaderNodeVectorMath')
    uv.operation='SCALE'
    uv.inputs['Scale'].default_value=1./(.458 if patch else .60)
    L(ob,uv.inputs[0])
    L(uv.outputs[0],tex.inputs['Vector'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.40 if patch else .64
    bump.inputs['Distance'].default_value=.00035
    L(tex.outputs[0],bump.inputs['Height'])
    L(bump.outputs[0],bs.inputs['Normal'])
    if patch: return
    # A thumb-polished patch around each high inner shoulder. Keep the wide
    # part of the pad matte, so the only hard return comes from the welt.
    abspos=nt.nodes.new('ShaderNodeVectorMath')
    abspos.operation='ABSOLUTE'
    L(ob,abspos.inputs[0])
    dist=nt.nodes.new('ShaderNodeVectorMath')
    dist.operation='DISTANCE'
    dist.inputs[1].default_value=(.213,.307,.233)
    L(abspos.outputs[0],dist.inputs[0])
    fall=nt.nodes.new('ShaderNodeMapRange')
    L(dist.outputs['Value'],fall.inputs[0])
    fall.inputs[1].default_value=.007
    fall.inputs[2].default_value=.084
    fall.inputs[3].default_value=1.
    fall.inputs[4].default_value=0.
    grain=craft._math(nt,'ADD',.11,craft._math(nt,'MULTIPLY',tex.outputs[0],1.37),True)
    wear=craft._math(nt,'MULTIPLY',fall.outputs[0],grain)
    basecol=bs.inputs['Base Color'].links[0].from_socket
    L(craft._mix_color(nt,wear,basecol,shared._linear('#794533')),bs.inputs['Base Color'])
    rough=bs.inputs['Roughness'].links[0].from_socket
    L(craft._math(nt,'SUBTRACT',rough,craft._math(nt,'MULTIPLY',wear,.236)),bs.inputs['Roughness'])


def finishes():
    M.clear()
    for m in ('alloy','steel','gasket','rack','testlead'):
        M[m] = shared.finish(m,'PANEL_Deck')
    craft.vary(M['rack'],hue=.014,value=.13,rough=.18,scale=25.,seed=1.)
    paint('enamel','#757C83',.435,.135,vary=.22)
    paint('replacement','#788FAE',.395,.12,vary=.15)
    paint('casing','#51565F',.44,.25,vary=.10)
    # Non-reflective enamel on the box top, worn slick at the rim.
    matte=paint('cowl','#2B2A2F',.705,.015,vary=.25)
    craft.principled(matte).inputs['Specular IOR Level'].default_value=.156
    paint('oxide','#252329',.314,.32,coat=.068,vary=.143)
    grip=paint('grip','#262528',.468,.17,coat=.018,vary=.18)
    bs=craft.principled(grip)
    bs.inputs['Specular IOR Level'].default_value=.34
    nt=grip.node_tree
    palm=nt.nodes.new('ShaderNodeAttribute')
    palm.attribute_name=PREFIX+'internal'
    palm.location=(-520,-360)
    base_col=bs.inputs['Base Color'].links[0].from_socket
    worn=craft._mix_color(nt,palm.outputs['Fac'],base_col,shared._linear('#494246'))
    nt.links.new(worn,bs.inputs['Base Color'])
    old_rough=bs.inputs['Roughness'].links[0].from_socket
    polish=craft._math(nt,'MULTIPLY',palm.outputs['Fac'],.157)
    nt.links.new(craft._math(nt,'SUBTRACT',old_rough,polish),bs.inputs['Roughness'])
    paint('rail','#70747A',.281,.71,vary=.158)
    paint('collar','#535256',.355,.48,vary=.22)
    paint('black','#2B2B2E',.50,.13)
    paint('deep','#16161A',.76)
    hide_finish()
    hide_finish(patch=True)
    paint('seam','#583E37',.57,vary=.16)
    paint('seal','#1C191F',.47,.03,vary=.13)
    paint('edge','#543431',.34,.12,vary=.17)
    paint('thread','#9B816B',.62)
    paint('waxed','#BAA789',.54,vary=.19)
    paint('paper','#928267',.72,vary=.162)
    paint('paperOld','#827057',.74,vary=.162)
    paint('graphite','#3D3732',.42,.21)
    paint('rawHide','#815343',.58,vary=.21)
    paint('dust','#736655',.76,vary=.24)
    paint('fibre','#9A8870',.68,vary=.16)
    paint('bare','#A2A39D',.38,.32,vary=.19)
    paint('scuff','#404043',.55,.16,vary=.19)
    paint('nick','#A8A38F',.371,.54)
    paint('bluing','#303239',.36,.61,vary=.13)
    paint('cadmium','#C1AD85',.345,.57,vary=.15)
    paint('witness','#AD754D',.47,.15,vary=.16)
    paint('wornRed','#A56150',.50,.069,vary=.21)
    paint('filed','#D0CBC1',.31,.52,vary=.21)
    paint('wax','#CAB78E',.61,vary=.19)
    paint('metalOxide','#594942',.65,.23)
    paint('bezel','#545459',.396,.46,vary=.18)
    paint('chrome','#B9BEC9',.23,.84,vary=.135)
    paint('silvered','#B4B3AB',.255,.69,vary=.19)
    paint('bakelite','#453639',.36,.13,vary=.19,coat=.17)
    paint('button','#B7B2A4',.36,.04,glow=.012,vary=.16)
    paint('button2','#918C7D',.37,.03,glow=.008,vary=.15)
    paint('caseRed','#862734',.306,.14,vary=.16,coat=.32)
    paint('amberRim','#98511D',.282,.32,coat=.11)
    paint('honey','#874323',.23,.25,coat=.28)
    paint('lit','#AA5521',.26,.19,.099,'#FF9B36',coat=.24)
    paint('straw','#A65421',.23,.25,.167,'#FFAE56',coat=.19)
    paint('faded','#96502B',.3,.24,.085,'#FF9650',coat=.15)
    paint('wick','#EE9A46',.29,.13,.385,'#FFB760',coat=.12)
    paint('legend','#C0BBAB',.49,glow=.036,light='#FFEBCD')
    paint('ruby','#8C2431',.267,.09,glow=.025,light='#DA3F42',coat=.30)
    paint('garnet','#6A192B',.327,.125,glow=.009,light='#CA303D',coat=.256)
    paint('rose','#9D3134',.308,.082,glow=.034,light='#D34F38',coat=.23)
    paint('numeral','#E2D6B9',.413,.14,glow=.062,light='#FFEBCD')
    paint('retainer','#A3A094',.361,.63,vary=.22)
    paint('tarnished','#847969',.421,.41,vary=.19)
    paint('tin','#BEBEB0',.325,.48,vary=.18)
    # Light pipes behind the engraving leave a dark reverse at the seat.
    for name,col,tint in [('flag','#BCB9A9','#FFE9C6'),
                          ('umberFlag','#A18666','#FFCE92'),
                          ('opalEdge','#604634','#FFB463'),
                          ('cranberry','#822630','#E16662')]:
        m=paint(name,col,.39,.045,.001,tint,vary=.135)
        nt=m.node_tree
        power=nt.nodes.new('ShaderNodeAttribute')
        power.attribute_name=PREFIX+'internal'
        power.location=(-550,-200)
        nt.links.new(power.outputs['Fac'],craft.principled(m).inputs['Emission Strength'])
    paint('oldIvory','#A39379',.4,glow=.034,light='#FFD9A6',vary=.17)
    paint('wine','#502029',.21,.2,coat=.4)
    paint('wheel','#151518',.49,.08)
    paint('reel','#ABA898',.51,glow=.025,light='#FFE7C0')
    paint('ink','#26252A',.57)
    paint('opal','#D7BD85',.45,glow=.55,light='#FFC47B')
    paint('lipReturn','#5E5651',.31,.53,vary=.16)
    paint('dial','#141519',.68,glow=.0064,light='#F3DECA')
    card=paint('card','#141519',.66,glow=.001,light='#FFD5B7')
    nt=card.node_tree
    power=nt.nodes.new('ShaderNodeAttribute')
    power.attribute_name=PREFIX+'internal'
    power.location=(-550,-200)
    nt.links.new(power.outputs['Fac'],craft.principled(card).inputs['Emission Strength'])
    craft.principled(card).inputs['Specular IOR Level'].default_value=.17
    craft.principled(M['dial']).inputs['Specular IOR Level'].default_value=.17
    paint('redline','#BB3436',.5,glow=.046,light='#FF5141')
    paint('sector','#659187',.52,glow=.065,light='#A6D3CE')
    paint('scale','#C9C7BA',.54,glow=.040,light='#FFEACB')
    lens('window')
    lens('reader')
    lens('crown')
    lens('coated')
    lens('buffed',(.041,-.017))
    lens('wiped',(-.030,.024))
    paint('pale','#BCB7A5',.56,glow=.038,light='#FFE1B4')
    paint('pointer','#DAD4BB',.48,glow=.072,light='#FFE4BB')
    paint('coolScale','#D7D5CC',.54,glow=.046,light='#E3F3F3')
    paint('wash','#8D8675',.50,glow=.025,light='#FFE6CB')
    paint('guide','#C25539',.59,glow=.012,light='#FF7445')
    paint('ribbon','#A9B5A1',.43,.24,.158,'#B2D1C4',vary=.13)
    paint('oldRibbon','#B7AA8F',.54,.21,.117,'#D1C99A',vary=.17)
    paint('band','#807D73',.38,.33,.016,'#FFE5C3',vary=.16)
    # Four engraved light guides. Values on the strokes and tapes model
    # falloff down the lengths, with separate lamps for the two wells.
    for name,col,light in (('ivoryFill','#C2B8A0','#FFDBAB'),
                           ('coolFill','#C1C6C3','#F6E7D8'),
                           ('repaint','#CFBD96','#FBC677'),
                           ('index','#D9D7C7','#FFDEA7')):
        mat=paint(name,col,.49,.067,.011,light,vary=.12)
        nt=mat.node_tree
        power=nt.nodes.new('ShaderNodeAttribute')
        power.attribute_name=PREFIX+'internal'
        nt.links.new(power.outputs['Fac'],craft.principled(mat).inputs['Emission Strength'])
    keycap_finish()

def keycap_finish():
    """The translucent face darkens over the cradle. The middle of the
    key where a finger lands has lost its finely grained finish."""
    mat=paint('keycap','#C8BFA4',.44,.033,.02,'#FFE6BD',vary=.173)
    nt=mat.node_tree
    p=craft.principled(mat)
    L=nt.links.new
    level=nt.nodes.new('ShaderNodeAttribute')
    level.attribute_name=PREFIX+'internal'
    light=level.outputs['Fac']
    L(craft._math(nt,'MULTIPLY',light,.076),p.inputs['Emission Strength'])
    bright=p.inputs['Base Color'].links[0].from_socket
    L(craft._mix_color(nt,light,shared._linear('#594838'),bright),p.inputs['Base Color'])
    rough=p.inputs['Roughness'].links[0].from_socket
    L(craft._math(nt,'SUBTRACT',rough,craft._math(nt,'MULTIPLY',light,.18)),p.inputs['Roughness'])

def enamel_texture():
    # Orange peel is much smaller than the broad wiping marks on the enamel.
    old=set(bpy.data.images)
    for j,key in enumerate(('rack','enamel','replacement','casing','steel','rail','cowl')):
        mat=M[key]
        p=craft.principled(mat)
        if j<=3:
            nt=mat.node_tree
            noise=craft._noise(nt,672,detail=2.,seed=1.6+j)
            bump=nt.nodes.new('ShaderNodeBump')
            bump.inputs['Strength'].default_value=.24 if j==2 else .31
            bump.inputs['Distance'].default_value=.00014
            nt.links.new(noise.outputs[0],bump.inputs['Height'])
            nt.links.new(bump.outputs[0],p.inputs['Normal'])
        assets.imperfect(mat,'acg_surfaceimperfections003',amount=.135 if j<=3 else .17,
                         scale_m=.328+.044*j,seed=8+j,darken=.32 if j in (0,1) else .12)
    for im in set(bpy.data.images)-old:
        im.name=PREFIX+'Wipe acg_surfaceimperfections003'
    # About 18 mm across the thumb pad. The dark grease is easiest to see
    # grazing the rail and in the reflection on a ruby cap.
    old=set(bpy.data.images)
    for j,(key,amount,tint) in enumerate((
            ('grip',.305,.63),('cranberry',.28,.86),('bakelite',.189,.43),
            ('ruby',.245,.81),('garnet',.22,.69),('rose',.24,.75),
            ('keycap',.16,.68),('flag',.148,.62),('umberFlag',.16,.47))):
        assets.imperfect(M[key],'acg_fingerprints009',amount=amount,
                         scale_m=.149+.008*(j%5),seed=37+j,darken=tint)
    for im in set(bpy.data.images)-old:
        im.name=PREFIX+'Thumb acg_fingerprints009'

# Wear is registered to the installation, independent of the camera. Build a
# single packed mask in the mounting plane rather than redoing a proximity
# search on every path. Red = trapped grime, green = hand polish, blue = nicks.
def service_wear():
    import numpy as np
    rng=random.Random(SEED+8824)
    noise=np.random.default_rng(SEED+940)
    px=3
    nx,nz=560*px,280*px
    maps=np.zeros((nz,nx,4),np.float32)
    Y=(np.arange(nx,dtype=np.float32)+.5)/px-280.
    Z=(np.arange(nz,dtype=np.float32)+.5)/px+60.
    def stamp(y,z,w,h,r,amount,width,angle=0.,channel=0,solid=False):
        # Rounded signed distance. Paint on both sides of a seam so the
        # exposed lip and the return share the same wear through the bevel.
        c,s=cos(angle),sin(angle)
        ex=abs(c)*w/2+abs(s)*h/2+width*2
        ez=abs(s)*w/2+abs(c)*h/2+width*2
        i,j=np.searchsorted(Y,(y-ex,y+ex))
        k,l=np.searchsorted(Z,(z-ez,z+ez))
        u,v=Y[None,i:j]-y,Z[k:l,None]-z
        a,b=np.abs(u*c+v*s)-w/2+r,np.abs(v*c-u*s)-h/2+r
        d=np.hypot(np.maximum(a,0),np.maximum(b,0))+np.minimum(0,np.maximum(a,b))-r
        weight=np.exp(-((np.maximum(0,d) if solid else d)/width)**2)
        patch=maps[k:l,i:j,channel]
        np.maximum(patch,amount*weight,out=patch)
    def thumb(y,z,w,h,angle,strength=1.):
        # Oval of a finger turning on enamel and a few ridges in its wipe.
        for i in range(6):
            shift=rng.uniform(-.26,.26)*h
            stamp(y-shift*sin(angle)+rng.uniform(-2,2),z+shift*cos(angle),
                  w*rng.uniform(.44,.88),h*.24,1.16,strength*rng.uniform(.55,1.),
                  h*.28,angle+.063*i,1,True)
    def joint(y,z,w,h,r,d=1.7,amt=.67):
        stamp(y,z,w,h,r,amt,d)
        stamp(y,z,w,h,r,amt*1.19,d*.44)
    # Oil caught under the washers. A tiny annulus of rubbed metal where
    # a screwdriver has nipped the countersink on the way out.
    for y,z,r,a in SCREWS:
        rad=1.32*r
        stamp(y,z,2*rad,2*rad,rad,rng.uniform(.49,.81),rng.uniform(.73,1.51))
        if rng.random()<.42:
            t=a+pi*rng.randrange(2)+rng.uniform(-.21,.18)
            stamp(y+1.6*r*cos(t),z+1.6*r*sin(t),rng.uniform(1.6,3.33),.64,.24,
                  .9,.15,t,2,True)
    # Gaskets in the instrument bank and in the buttons below. More dust
    # accumulates at bottom left, under the edge reached from the port seat.
    for y in ENGINES:
        joint(y,152.5,68.,118.5,4.4,1.41,.65)
        joint(y,79.,67.94,29.7,2.4,1.32,.72)
        joint(y,79.,40.,28.,2.2,2.54,.76)
        for z in LEVELS:
            joint(y,z,57.58,57.58,28.79,1.53,.84)
            stamp(y-.9,z-1.24,57.88,57.88,28.94,.49,2.22)
    for y in TAPES:
        joint(y,155.4,34.88,110.55,3.)
        joint(y,155.18,31.23,93.45,3.,1.48)
    joint(-88.5,80.36,80.,35.28,3.)
    joint(160,134.82,129.7,140.,4.13)
    joint(160,197.13,80.37,9.36,1.4,1.22,.79)
    joint(247,134.7,38.96,133.5,3.)
    for y in (132,188):
        joint(y,128.11,55.27,91.,3.5,1.51,.74)
    for y in COLUMNS:
        for z in LENS_ROWS:
            joint(y,z,12.4,12.4,6.2,1.58,.85)
    # Guard strip. Smudges sit under the bails and around the big dimmers
    # while the centre of each group stays dry.
    joint(0,TOP+49,549,84,6,1.59,.57)
    joint(0,TOP+70,544,38,5,1.29,.57)
    for i,y in enumerate(SELECTORS):
        outer=i in (0,N_SELECTOR-1)
        joint(y,TOP+70,48 if outer else 74.42,25.39,2.14,1.53,.63)
        if not outer:
            joint(y,TOP+29.5,89.14,34.27,6.14,1.47,.69)
            joint(y,TOP+29.5,78.18,24.32,5.41,2.15,.69)
            for s in SIDES:
                joint(y+s*30.51,TOP+29.5,20.5,20.5,10.25,1.52,.74)
                thumb(y+s*19,TOP+15.4,26.,15.,s*.52,.89)
        else:
            joint(y,TOP+26.68,26.81,26.81,13.4,2.43,.8)
            thumb(y-9.,TOP+17.4,28.,18.,-.88,.93)
            thumb(y+14.,TOP+35,17.,10.,-.42,.85)
    for y in (-110.,0.,110.):
        joint(y,TOP+71,22.74,22.74,11.37,2.,.71)
        thumb(y-3.,TOP+57.,25.,12.,-.14)
    for y in (-110.,110.):
        joint(y,TOP+27,16.9,16.9,8.45,2.11,.73)
    # Broken runs of chips along the shelves, concentrated where a hand
    # working a knob would catch the edge with its metal cuff fastening.
    for y,z,w,ang,qty in ((-251,TOP+8.35,22,.03,14),(-220,TOP+8.6,36,.03,8),
                          (187,TOP+9.2,23,.01,9),(-269,TOP+48.4,14,.02,7),
                          (-150,TOP+87.9,19,-.02,6),(-92,TOP+87.94,32,-.04,10),
                          (103,TOP+51.87,21,.01,7),(-203.27,136.,24,1.57,11),
                          (90.42,108.5,19,1.57,8),(154,65.13,38,.03,10),
                          (-249,65.2,26,.03,12),(-113,102.,17,.09,9)):
        for j in range(qty):
            t=rng.uniform(-.5,.5)*w
            b=rng.uniform(-.91,.92)
            stamp(y+t*cos(ang)-b*sin(ang),z+t*sin(ang)+b*cos(ang),
                  rng.uniform(.82,5.7),rng.uniform(.35,1.19),.145,
                  rng.uniform(.59,1.19),.22,ang+rng.uniform(-.17,.15),2,True)
    # Different length scales break the outlines into short worn runs.
    # Dark grease at the top of the rectangular recesses. The jaws of
    # the extraction tool slide along the bottom edge of the frames.
    for i,y in enumerate(SELECTORS[1:-1]):
        for dz,ww,hh in ((29.5,89.14,34.27),(70.,74.42,25.39)):
            r=5.9 if dz<50 else 2.14
            stamp(y+rng.uniform(-.8,.9),TOP+dz+.84,ww,hh,r,
                  (.69,.55,.87,.51)[i],2.95)
            for _ in range((11,3,6,2)[i]):
                x=y+ww*rng.uniform(-.46,-.17)
                stamp(x,TOP+dz-hh/2+rng.uniform(-1.84,.15),
                      rng.uniform(1.,6.3),rng.uniform(.36,1.12),.16,.94,.28,
                      rng.uniform(-.37,.05),2,True)
    for ch,f in enumerate((.76,.98,1.03)):
        n=noise.normal(0,.17,(nz,nx)).astype(np.float32)
        for k in (2,5,13):
            field=noise.normal(0,.093,(nz//k+1,nx//k+1)).astype(np.float32)
            n+=field.repeat(k,axis=0).repeat(k,axis=1)[:nz,:nx]
        maps[:,:,ch]=np.clip(maps[:,:,ch]*(f+n),0.,1.)
    maps[:,:,3]=1.
    worn=bpy.data.images.new(PREFIX+'Panel joints and polish',width=nx,height=nz,alpha=False,is_data=True)
    worn.colorspace_settings.name='Non-Color'
    worn.pixels.foreach_set(maps.ravel())
    worn.update()
    worn.pack()
    for key in ('enamel','rack','replacement','casing'):
        mat=M[key]
        nt=mat.node_tree
        p=craft.principled(mat)
        L=nt.links.new
        xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
        L(nt.nodes.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
        coord=nt.nodes.new('ShaderNodeCombineXYZ')
        L(craft._math(nt,'ADD',.5,craft._math(nt,'DIVIDE',xyz.outputs[1],.56)),coord.inputs[0])
        L(craft._math(nt,'DIVIDE',craft._math(nt,'SUBTRACT',xyz.outputs[2],.06),.28),coord.inputs[1])
        tex=nt.nodes.new('ShaderNodeTexImage')
        tex.extension='CLIP'
        tex.image=worn
        L(coord.outputs[0],tex.inputs[0])
        split=nt.nodes.new('ShaderNodeSeparateColor')
        L(tex.outputs[0],split.inputs[0])
        soil,oil,nick=split.outputs[:3]
        c=p.inputs['Base Color'].links[0].from_socket
        r=p.inputs['Roughness'].links[0].from_socket
        paint=craft._mix_color(nt,soil,c,shared._linear('#201C1B'))
        paint=craft._mix_color(nt,craft._math(nt,'MULTIPLY',oil,.34),paint,shared._linear('#92846F'))
        L(craft._mix_color(nt,nick,paint,shared._linear('#BBB7A6')),p.inputs['Base Color'])
        polished=craft._math(nt,'SUBTRACT',r,craft._math(nt,'MULTIPLY',oil,.245))
        L(craft._math(nt,'ADD',polished,craft._math(nt,'MULTIPLY',soil,.163),True),p.inputs['Roughness'])
        L(craft._math(nt,'ADD',p.inputs['Metallic'].default_value,
                      craft._math(nt,'MULTIPLY',nick,.53)),p.inputs['Metallic'])


def scar(q,d,y,z,length,ang,w,rng,edge='bare'):
    # Broken undercoat line and a finer bright return where a tool skated.
    s,c=sin(ang),cos(ang)
    points=[]
    n=max(3,int(length*.61))
    for i in range(n+1):
        u=length*i/n
        v=rng.uniform(-.19*w,.19*w)+w*.44*sin(4*i/n)
        points.append((y+u*c-v*s,z+u*s+v*c))
    for i,(p1,p2) in enumerate(zip(points,points[1:])):
        h=w*(sin((i+.6)*pi/n)**.41)*rng.uniform(.45,.94)
        if rng.random()>.16:
            stroke(q,d+.052,[p1,p2],h,'scuff')
        if rng.random()>.21:
            stroke(q,d+.076,[(p[0]-.59*h*s,p[1]+.59*h*c) for p in (p1,p2)],.45*h,edge)

def chip(q,d,y,z,rx,rz,rng,finish='bare'):
    # A fleck of primer with a smaller patch of exposed alloy.
    points=[(1+rng.uniform(-.35,.27),tau*i/11) for i in range(11)]
    cap=.086+(.009 if finish=='nick' else -.008 if finish=='scuff' else 0.)
    for k,m,height in ((1.,'scuff',.064),(.68,finish,cap)):
        q.tile(d+height,[(y+rx*r*k*cos(a),z+rz*r*k*sin(a)) for r,a in points],m)

def handling():
    q=Part('Witness marks')
    rng=random.Random(SEED+401)
    # On the sill of the extinguisher panel, chips collect beside the left adjuster
    # and against the two lower corners, out of the way of the lettering.
    for y0,z0,w,d in ((-256,TOP+14,14,191),(-194,TOP+10,40,191),
                      (203,TOP+13,20,191),(-209,TOP+86.8,27,192),
                      (-97,TOP+52.7,23,192),(55,TOP+87.3,28,192)):
        for i in range(rng.randint(4,10)):
            chip(q,d,y0+rng.uniform(-w/2,w/2),z0+rng.uniform(-1.35,1.34),
                 rng.uniform(.23,2.27),rng.uniform(.18,.73),rng)
    for y,z,ang,n in ((-229,TOP+43,2.39,6),(-248,TOP+30,2.77,4),
                       (213,TOP+24,-.83,4),(-27,TOP+47,.1,5),
                       (-222,TOP+84,.034,4),(207,TOP+57,-.25,3)):
        for _ in range(n):
            scar(q,191 if z<TOP+50 else 192,y+rng.uniform(-5,5),z+rng.uniform(-3.1,3.1),
                 rng.uniform(3,17),ang+rng.uniform(-.24,.19),rng.uniform(.23,.77),rng)
    # Selector plate corners, and the left knob brushed by the pilot's cuff.
    for u in (ENGINES[0],ENGINES[2],ENGINES[3]):
        for _ in range(6 if u<0 else 3):
            y=u+rng.uniform(-31,-19.6)
            z=rng.uniform(67,87)
            scar(q,5.62,y,z,rng.uniform(3,9),rng.uniform(.23,1.32),rng.uniform(.23,.75),rng)
        for i in range(4):
            chip(q,5.62,u-24.31+rng.uniform(-5.62,4.11),65.45+rng.uniform(-.45,.76),
                 rng.uniform(.21,1.94),rng.uniform(.19,.56),rng)
    for y0,v in ((-236,123),(-11,123),(59,182),(-236,182)):
        for _ in range(rng.randint(4,10)):
            a=rng.uniform(1.01,2.)
            rr=rng.uniform(29.71,32.63)
            chip(q,6,y0-rr*sin(a),v+rr*cos(a),rng.uniform(.19,.72),
                 rng.uniform(.18,.94),rng,rng.choice(['nick','bare','scuff']))
        for i in range(3):
            a=rng.uniform(-.75,-.43)
            arc(q,6.08,y0,v,rng.uniform(29.44,31.56),a,a+rng.uniform(.08,.31),
                rng.uniform(.18,.44),'scuff',6)
    for i in range(8):
        scar(q,4.46,rng.uniform(103.,114.),rng.uniform(186.,197.),rng.uniform(3,14),
             rng.uniform(-.78,.27),rng.uniform(.22,.53),rng)
    q.commit()


# ---- Hard surface kit -----------------------------------------------------------
def world(p):
    return ORIGIN + .001*Vector(p)

def rect(y,z,w,h,r=0.,n=3,a=0.):
    """Rounded rectangle CCW when seen from aft."""
    w,h = w/2,h/2
    r = min(r,w-.0001,h-.0001)
    if r<=0:
        ps=[(w,h),(-w,h),(-w,-h),(w,-h)]
    else:
        ps=[(i*(w-r)+r*cos((k+l/n)*pi/2),j*(h-r)+r*sin((k+l/n)*pi/2))
            for k,(i,j) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for l in range(n+1)]
    if not a:
        return [(y+u,z+v) for u,v in ps]
    c,s = cos(a),sin(a)
    return [(y+u*c-v*s,z+u*s+v*c) for u,v in ps]

def circle(y,z,r,n=32,a=0.):
    return [(y+r*cos(a+tau*i/n),z+r*sin(a+tau*i/n)) for i in range(n)]

class Part:
    """Coordinates relative to origin. d along x, horizontal y, vertical z.
    Use block for solids with an aft face at d. Turned profiles follow the
    outside wall from the back, then return down the inner wall of a well.
    """
    def __init__(self,name,origin=(0,0,0),basis=None):
        self.name=PREFIX+name
        self.origin=origin
        self.basis=basis
        self.v,self.f,self.ids,self.smooth=[],[],[],[]
        self.slots={}
        self.levels={}
    def verts(self,ps):
        first=len(self.v)
        self.v.extend(tuple(.001*x for x in p) for p in ps)
        return first
    def face(self,f,m,s=False):
        self.f.append(f)
        self.ids.append(self.slots.setdefault(m,len(self.slots)))
        self.smooth.append(s)
    def commit(self):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for k in self.slots:
            me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.smooth)
        if self.levels:
            values=me.attributes.new(PREFIX+'internal','FLOAT','POINT')
            values.data.foreach_set('value',[self.levels.get(i,0.) for i in range(len(self.v))])
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        COLL.objects.link(ob)
        ob.location=world(self.origin)
        if self.basis is not None:
            ob.rotation_euler=self.basis.to_euler()
        return ob
    def join(self,loops,m,caps=True,smooth=True,reverse=False):
        """Skin rings with indexed quads. m may vary from interval to interval."""
        n=len(loops[0])
        start=self.verts(p for row in loops for p in row)
        def face(f,k,s=False):
            self.face(f[::-1] if reverse else f,k,s)
        if caps:
            face(tuple(reversed(range(start,start+n))),m if isinstance(m,str) else m[0])
        for j in range(len(loops)-1):
            k=m if isinstance(m,str) else m[j]
            sm=smooth if isinstance(smooth,bool) else smooth[j]
            basei=start+n*j
            for i in range(n):
                a,b=basei+i,basei+(i+1)%n
                face((a,b,b+n,a+n),k,sm)
        if caps:
            last=start+n*(len(loops)-1)
            face(tuple(range(last,last+n)),m if isinstance(m,str) else m[-1])
    def tile(self,d,ps,m):
        i=self.verts((d,y,z) for y,z in ps)
        self.face(tuple(range(i,i+len(ps))),m)
    def stripe(self,d,y,z,w,h,m,a=0):
        self.tile(d,rect(y,z,w,h,a=a),m)
    def block(self,d,y,z,w,h,t,m,r=.75,b=.3,n=2,a=0.):
        """Front depth, centre, width, height, thickness, material, corner, bevel."""
        b=min(b,.47*t,.45*min(w,h))
        r=max(r,b+.035) if b else r
        sections=[(d-t,0),(d,0)]
        if b:
            sections=[(d-t,b),(d-t+b*.293,b*.293),(d-t+b,0),
                      (d-b,0),(d-b*.293,b*.293),(d,b)]
        loops=[[(x,u,v) for u,v in rect(y,z,w-2*k,h-2*k,r-k,n,a)] for x,k in sections]
        self.join(loops,m,smooth=bool(r))
    def turned(self,y,z,profile,m,n=36,caps=True,a=0):
        loops=[[(x,u,v) for u,v in circle(y,z,r,n,a)] for x,r in profile]
        self.join(loops,m,caps,n>8)
    def disk(self,d,y,z,r,t,m,n=24,b=.25,a=0):
        b=min(b,t*.8,r*.65)
        profile=[(d-t,r),(d-b,r),(d-.24*b,r-.29*b),(d,r-b)] if b else [(d-t,r),(d,r)]
        self.turned(y,z,profile,m,n,True,a)
    def tube(self,ps,r,m,n=8):
        ps=[Vector(p) for p in ps]
        loops=[]
        for i,p in enumerate(ps):
            v=(ps[min(len(ps)-1,i+1)]-ps[max(i-1,0)]).normalized()
            if not i:
                u=v.orthogonal().normalized()
            else:
                u=(u-v*u.dot(v)).normalized()
            w=v.cross(u)
            loops.append([p+r*(cos(j*tau/n)*u+sin(j*tau/n)*w) for j in range(n)])
        self.join(loops,m)

# ---- Condensed strokes for small lamp inserts, silk-screen and reverse engraving ----
# Nominal cap height 9 units. 60° wedges and flat-topped threes on the counters.
GLYPHS = {
 '0':'10 02 07 19 49 57 52 40 10',
 '1':'17 39 30/10 50', '2':'07 19 49 58 56 01 00 50',
 '3':'08 19 49 58 56 45 54 51 40 10 01/25 45',
 '4':'40 49 03 53', '5':'59 09 05 45 54 51 40 10 01',
 '6':'58 49 29 18 06 02 10 40 51 54 45 15 04',
 '7':'09 59 20', '8':'15 06 08 19 49 58 56 45 15 04 01 10 40 51 54 45',
 '9':'01 10 30 41 53 57 49 19 08 05 14 44 55',
 'A':'00 29 39 50/13 43', 'B':'00 09 49 58 56 45 05/45 54 51 40 00',
 'C':'57 48 39 19 08 01 10 40 51', 'D':'00 09 39 57 52 30 00',
 'E':'59 09 00 50/05 45','F':'59 09 00/05 45','G':'58 49 19 08 01 10 40 51 54 34',
 'H':'09 00/05 55/59 50','I':'19 39/29 20/10 30','J':'59 51 40 10 01 02',
 'K':'09 00/59 03/25 50','L':'09 00 50','M':'00 09 24 34 59 50',
 'N':'00 09 50 59','O':'10 01 08 19 49 58 51 40 10','P':'00 09 49 58 55 44 04',
 'Q':'10 01 08 19 49 58 51 40 10/32 50','R':'00 09 49 58 55 44 04/24 50',
 'S':'58 49 19 08 06 15 44 53 51 40 10 01',
 'T':'09 59/29 20','U':'09 02 10 40 52 59','V':'09 20 30 59','W':'09 10 25 35 40 59',
 'X':'09 50/59 00','Y':'09 24 59/24 20','Z':'09 59 00 50',
 '.':'20 21', '-':'04 54', '+':'04 54/27 21','/':'00 59',
 '%':'00 59/19 08 07 16 27 28 19/43 32 31 40 51 52 43',
}

def stroke(q,d,points,w,m):
    """Flat filled paint with continuous mitres, no curve tessellation."""
    v=points
    n=len(v)
    loop=v[0]==v[-1]
    ortho=[]
    for p,r in zip(v,v[1:]):
        y,z=r[0]-p[0],r[1]-p[1]
        k=1./max(1.e-7,hypot(y,z))
        ortho.append((-z*k,y*k))
    left,right=(ortho[-1],ortho[0]) if loop else (ortho[0],ortho[-1])
    pv=[]
    for p,a,b in zip(v,[left]+ortho,ortho+[right]):
        vy,vz=a[0]+b[0],a[1]+b[1]
        k=(w*.5)/max(.45,(a[0]*vy+a[1]*vz))
        for s in SIDES:
            pv.append((d,p[0]+s*vy*k,p[1]+s*vz*k))
    first=q.verts(pv)
    for i in range(first,first+2*(n-1),2):
        q.face((i,i+2,i+3,i+1),m)

def mark(q,d,y,z,text,h,m='pale',thick=.128,a=0.,pitch=.87,sx=1.,curved=False):
    c,s=cos(a),sin(a)
    for j,ch in enumerate(text):
        if ch==' ': continue
        x0=(j-(len(text)-1)*.5)*pitch*h
        for stem in GLYPHS[ch].split('/'):
            pts=[]
            for p in stem.split():
                u,v=x0+(int(p[0])-2.5)*h*sx/9,(int(p[1])-4.5)*h/9
                if ch=='1' and stem=='17 39 30' and p=='30':
                    v+=.49*h*thick
                pts.append((y+u*c-v*s,z+v*c+u*s))
            if curved:
                # A long straight stroke otherwise chords through a number drum.
                fine=[]
                for (u1,v1),(u2,v2) in zip(pts,pts[1:]):
                    count=math.ceil(hypot(u2-u1,v2-v1)/.57)
                    fine.extend((u1+(u2-u1)*i/count,v1+(v2-v1)*i/count) for i in range(count))
                pts=fine+[pts[-1]]
            stroke(q,d,pts,h*thick,m)

def arc(q,d,y,z,r,b,e,w,m,n):
    pts=[(y+r*sin(b+(e-b)*i/n),z+r*cos(b+(e-b)*i/n)) for i in range(n+1)]
    stroke(q,d,pts,w,m)

def plate(q,d,y,z,w,h,caption,a=0.,text=3.25,m='black'):
    q.block(d,y,z,w,h,1.05,m,1.2,.26,2,a)
    mark(q,d+.04,y+.048,z-.067,caption,text,'deep',.18,a)
    mark(q,d+.095,y,z,caption,text,'legend',.133,a)
    for side in SIDES:
        u=(w/2-1.8)*side
        q.disk(d+.28,y+u*cos(a),z+u*sin(a),.87,.54,'rail',10,.21)

# ---- Flush and quick-release hardware ---------------------------------------------
def coin_head(q,d,y,z,r,a,finish,cross,big):
    # Mill the slot through the crown to expose its two flat sides.
    # Each arc stops at a jaw of the slot. Its end faces are the burnished flats.
    ncuts=4 if cross else 2
    count=(24 if big else 16)//ncuts
    w=r*(.179 if big else .112)
    t=r*(.44 if big else .49)
    q.disk(d+.14+t*.2,y,z,r*.935,t*.3,'deep',24 if big else 16,.14)
    for k in range(ncuts):
        b=a+tau*k/ncuts
        span=tau/ncuts
        rings=[]
        for rr,hh,offset in ((.93,.14,0),(.924,.39,0),(.79,.69,.004),
                             (.61,.878,.021),(.34,.981,.041)):
            radius=r*rr
            half=math.asin((w+offset*r)/radius)
            steps=[b+half+(span-2*half)*j/count for j in range(count+1)]
            rings.append([(d+.14+t*hh,y+radius*cos(v),z+radius*sin(v)) for v in steps])
        start=q.verts(p for row in rings for p in row)
        m=count+1
        for j in range(len(rings)-1):
            i=start+m*j
            for l in range(count):
                p=i+l
                q.face((p,p+1,p+1+m,p+m),finish,True)
        end=start+m*(len(rings)-1)
        if cross:
            v=b+span*.5
            y1=y+sqrt(2)*w*cos(v)
            z1=z+sqrt(2)*w*sin(v)
            centre=q.verts([(d+.12,y1,z1),(d+.14+t,y1,z1)])
            q.face(tuple(range(end,end+m))+(centre+1,),finish)
            q.face(tuple(range(start,end+1,m))+(centre+1,centre),'steel')
            q.face(tuple(range(end+count,start+count-1,-m))+(centre,centre+1),'rail')
        else:
            q.face(tuple(range(end,end+m)),finish)
            q.face(tuple(range(start,end+1,m))+tuple(range(end+count,start+count-1,-m)),
                   'rail' if k else 'steel')

def screw(q,d,y,z,r=2.18,quarter=-1,replacement=0):
    big=quarter>=0
    a=radians(SLOT_ANGLES[quarter] if big else RNG.uniform(-86,86))
    if replacement: r*=(1.,1.31,1.22,1.27,1.19)[replacement]
    SCREWS.append((y,z,r,a))
    finish=RNG.choice(['steel','rail','rail','steel','nick','bezel'])
    # Thin washer undercut. In service two of the big locks have been changed.
    rim='alloy' if quarter in (0,4) else ('nick' if big else finish)
    if replacement:
        rim=('cadmium','tin','filed','cadmium')[replacement-1]
        finish=('tin','cadmium','bluing','filed')[replacement-1]
    q.turned(y,z,[(d-.23,r*1.32),(d+.17,r*1.32),(d+.48,r*1.18),
                   (d+.49,r*1.05),(d+.13,r)],['collar',rim,rim,'black'],20,False)
    q.disk(d+.21,y,z,1.05*r,.35,'deep',20,.1)
    cross=not big and RNG.uniform(0,1)>.56
    if replacement:
        cross=replacement==1
        # A short broken torque stripe bridges the washer to the paint.
        ang=a+.67
        for h,start,end in ((.07,1.28,1.77),(.53,1.01,1.28),(1.29,.38,.79)):
            q.stripe(d+h,y+r*(start+end)*.5*cos(ang),z+r*(start+end)*.5*sin(ang),
                     r*(end-start),1.05,'witness',ang+.041)
    coin_head(q,d,y,z,r,a,finish,cross,big or replacement in (2,3,4))
    if big:
        # Worn through the paint at the ends of a coin slot.
        rng=random.Random(SEED+quarter+120)
        for side in SIDES:
            phi=a+rng.uniform(-.176,.184)
            u,v=side*cos(phi),side*sin(phi)
            for _ in range(rng.randint(2,5)):
                chip(q,d+.45,y+1.17*r*u+rng.uniform(-.35,.35),
                     z+1.17*r*v+rng.uniform(-.35,.35),.31,.46,rng,'nick')
        if quarter in (0,4,7):
            for _ in range(2):
                scar(q,d,y+1.34*r*cos(a),z+1.34*r*sin(a),
                     rng.uniform(1.5,4.27),a+rng.uniform(-.19,.22),.34,rng)
    if RNG.random()<.36:
        theta=RNG.uniform(-pi,pi)
        arc(q,d+.035,y,z,r*1.38,theta,theta+1.28,RNG.uniform(.16,.36),'nick',6)


# ---- Enclosure and three cushion fields -----------------------------------------
def casing():
    # Flush landing sheet. All protrusions stop above the SCOPES reservation.
    q=Part('Centre casting')
    h=TOP-BOTTOM
    q.block(-4.,0,(TOP+BOTTOM)/2,2*HALF-.4,h-.3,313,'casing',5,2.3,5)
    q.block(-2.85,0,(TOP+BOTTOM)/2,2*HALF-.15,h-.2,3.4,'deep',2,.65)
    q.block(0,0,(TOP+BOTTOM)/2,2*HALF,h,3.38,'rack',1.75,.42,4)
    q.block(1.1,0,(TOP+SHELF)/2,2*HALF-2,TOP-SHELF-1,1.52,'enamel',2,.45)
    q.commit()
    for s in SIDES:
        q=Part('Cheek '+('L' if s<0 else 'R'))
        # Return at 13° to meet the back of FLIGHT without a daylight gap.
        vs=[(-295,HALF-16),(-.27,HALF-1),(-114*cos(base.CANT),HALF+114*sin(base.CANT)),(-243,HALF+34)]
        loops=[[(x,s*y,z) for x,y in vs] for z in (BOTTOM+.5,base.P_SHOULDER*1000)]
        q.join(loops,'casing',True,False,s<0)
        q.commit()

def wing(s,u):
    p=base.side(s,u/1000,base.side_top(u/1000))
    return tuple((p-ORIGIN)*1000)

def ease(t):
    t=min(1.,max(0.,t))
    return t*t*(3.-2.*t)

def padline(s,t):
    """Front roll centre, lateral station, landing height and cushion thickness."""
    if not s:
        return 187.,t,TOP-.68,29.6
    x,y,z=wing(s,t)
    crown=1.-ease(t/67)
    edge=1.-ease((base.P_WING*1000-t)/24.)
    x+=218.-.165*t-crown*20.-8.65*edge
    x+=.28*sin(t*.052+s*.4)+.12*cos(t*.124)+.11*sin(.226*t)
    squash=.53*cos(.031*t-1.7*s)+.33*sin(.084*t+s)+.15*sin(.16*t)
    squash-=.82*math.exp(-((t-(236 if s==-1 else 405))*.037)**2)
    c=39.6+16.1*crown-4.3*edge+squash
    return x,y,z-.55,c

def cushion(s,t,swelling=0.):
    x,y,z,c=padline(s,t)
    back=-316.+abs(y)*.092
    b=swelling
    section=[(back,z+2),(back+14,z),(x-30,z),(x-13,z+.5-b),
             (x-6+b*.42,z+2.5-b*.87),(x-2+b*.7,z+6-b*.7),(x+b,z+12),
             (x+.4+b,z+15),(x+.25+b,z+c-15),(x+b,z+c-12),
             (x-1.8+b*.87,z+c-9+b*.48),(x-6+b*.71,z+c-4+b*.71),
             (x-12+b*.35,z+c-1+b),(x-22,z+c+b),(x-37,z+c+.2+b),
             (x-64,z+c-1+b),(x-118,z+c-2.64),(back+70,z+c-6),
             (back+15,z+c-9),(back+2,z+c-13),(back,z+c-20)]
    return [(d,y,h) for d,h in section]

def stitchline(q,s,a,b,rng):
    # Hand-repaired section has a shorter, uneven pitch and lighter thread.
    t=a+1.3
    while t<b-4:
        repair=s==-1 and REPAIR[0]+3.7<t<REPAIR[1]-3.6
        pitch=rng.uniform(4.28,5.43) if not repair else rng.uniform(3.31,4.2)
        run=pitch*.73
        ps=[]
        for u,offset in ((t,-.23),(t+.28,.26),(t+run-.28,.23),(t+run,-.24)):
            x,y,z,c=padline(s,u)
            repair_lift=1.29 if repair else -.25 if s else 0.
            ps.append((x+.4+offset+repair_lift,y,z+15.6+.19*sin(.16*u+s)+.13*cos(.31*u)+rng.uniform(-.16,.16)))
        if rng.random()>.025:
            light=repair or (s==1 and (14<t<56 or 236<t<272)) or (s==-1 and 113<t<158)
            yarn=('waxed' if rng.random()<.67 else 'thread') if light else (
                  'thread' if rng.random()<.17 else 'seam')
            q.tube(ps,.53 if repair else .41,yarn,6 if repair else 5)
        t+=pitch

def repair_wrap(s):
    q=Part('Restitched port binding')
    ta,tb=REPAIR
    # Skive the edges down into the grain. A fold on top returns under the
    # sleeve, out of the way of the rail, and a new seam runs across the roll.
    def face(t):
        b=.036+1.19*ease(min(t-ta,tb-t)/5.68)
        arc=cushion(s,t,b)[3:15]
        # Skive the edge thinner at the top, where it catches the port
        # pane at grazing incidence. Leave the stitched face full thickness.
        start=cushion(s,t,0.)[3:15]
        for k in range(7,12):
            f=.71*ease((k-6)/5)
            arc[k]=tuple((1-f)*v+f*u for u,v in zip(start[k],arc[k]))
        x,y,z,c=padline(s,t)
        arc[0]=(x-15,y,z+1)
        arc.extend([(x-51,y,z+c-.42+b*.32),(x-55,y,z+c-.63+b*.26),
                    (x-56,y,z+c-.67+b*.17),(x-56.15,y,z+c-.92)])
        return arc
    rows=[]
    for j in range(25):
        t=ta+(tb-ta)*j/24
        rows.append(face(t)+cushion(s,t,-.72)[3:15][::-1])
    q.join(rows,'patch',True,True,s>0)
    rng=random.Random(SEED+208)
    for u in (ta+5.44,tb-5.73):
        path=[Vector(p) for p in face(u)[3:12]]
        # Measure along the rounded surface to keep the overcast pitch continuous.
        dist=[0.]
        for a,b in zip(path,path[1:]):
            dist.append(dist[-1]+(b-a).length)
        def on_surface(length,height,offset):
            j=next(k for k,v in enumerate(dist[1:]) if v>=length)
            a,b=path[j],path[j+1]
            p=a.lerp(b,(length-dist[j])/(dist[j+1]-dist[j]))
            normal=Vector((b.z-a.z,0,a.x-b.x)).normalized()
            return p+normal*height+Vector((0,offset,0))
        d=.97
        while d<dist[-1]-4.5:
            pitch=rng.uniform(3.91,4.74)
            run=pitch*.75
            # Turn the thread down as it enters each side of the hole.
            offset=rng.uniform(-.26,.18)
            ps=[on_surface(d+r*run,h,offset+r*.31) for r,h in
                ((0.,-.44),(.16,.13),(.5,.27),(.84,.13),(1.,-.47))]
            q.tube(ps,.48 if d<21 else .34,
                   'waxed' if d<19 or rng.random()<.26 else 'thread',7)
            d+=pitch
    q.commit()


def lower_rail(q,s,ts):
    q.tube([(x-.8,y,z+5.73) for x,y,z,c in [padline(s,t) for t in ts]],3.72,'seal',12)
    q.tube([(x+.76,y,z+5.87) for x,y,z,c in [padline(s,t) for t in ts]],2.85,'rail',14)
    # Narrow nickel return catches the window in broken segments.
    for a,b in ((15,206),(207,369),(371,558)):
        steps=[a+(b-a)*i/29 for i in range(30)]
        q.tube([(x+2.86,y,z+7.64) for x,y,z,c in [padline(s,t) for t in steps]],.52,'alloy',8)
    for u in (27,201,336,544):
        x,y,z,c=padline(s,u)
        q.disk(x+4.72,y,z+5.56,1.85,2.3,'steel',16,.94)

def upper_rail(s):
    """Satin black crest on stand-offs, rolling back into the cushion at
    each end. The last bend flattens toward the side window, as on 001."""
    q=Part('Window rail '+('L' if s<0 else 'R'))
    def station(u,lift=0):
        x,y,z=wing(s,u)
        d=175.+u*.067
        # The change of rake is a bend in a continuous tube.
        level=z+52.4+.119*(.5*(u-395.+hypot(u-395.,21.)))
        return d,y,level+lift
    a,b=61.,525.
    start=[station(a+12-12*cos(t*pi/16),-12+12*sin(t*pi/16)) for t in range(9)]
    mid=[station(t) for t in range(83,512,8)]
    end=[station(b-12+12*sin(t*pi/16),-12+12*cos(t*pi/16)) for t in range(9)]
    # Ground contact follows the locally compressed padding at both feet.
    for u,edge in ((a,start[0]),(b,end[-1])):
        x,y,z,h=padline(s,u)
        d=edge[0]
        q.tube([(d,y,z+h-7.),(d,y,edge[2]+1.3)],7.49,'oxide',20)
        q.tube([(d,y,z+h-5.),(d,y,z+h+.2),(d,y,z+h+.84)],13.,'seal',24)
        q.tube([(d,y,z+h-.16),(d,y,z+h+1.98)],11.,'rail',24)
        q.tube([(d,y,z+h+1.96),(d,y,z+h+3.4)],9.92,'bezel',24)
    first=len(q.v)
    q.tube(start+mid+end,7.52,'grip',28)
    k=GRIP_CENTRES[s>0]
    # The smooth rubbed patch covers the palm. A second lower grip leaves a
    # narrower trail, interrupted where the thumb turns round the tube.
    for i in range(first,len(q.v)):
        d,y,z=q.v[i]
        u=(abs(y)*1000-HALF)/cos(base.CANT)
        height=(z*1000-station(u)[2])/7.52
        broad=math.exp(-((u-k)/52.)**4)
        palm=(.84+.13*sin(.158*u+height*1.5))*broad
        second=.63*math.exp(-((u-k*.54)/22.)**2)
        q.levels[i]=(palm+second)*(.64+.36*height)
    for u in (86,501):
        q.tube([station(u-1.13),station(u+.93)],7.83,'bezel',24)
        q.tube([station(u+.58),station(u+.95)],7.91,'steel',20)
    rub_marks(q,s,station,k)
    q.commit()

def rub_marks(q,s,station,centre):
    """Small islands of alloy exposed along the tube, especially at the
    collars and in the one place that takes a hand on climbing in."""
    rng=random.Random(SEED+69*s)
    def skin(u,a):
        v=Vector(station(u+1))-Vector(station(u-1))
        t=v.normalized()
        normal=(Vector((1,0,0))-t*t.x).normalized()
        up=normal.cross(t)*s
        return Vector(station(u))+7.55*(normal*cos(a)+up*sin(a))
    for pos,angle,count in ((91,.35,5),(centre-13,.67,7),(centre+28,.25,4),
                            (482,.57,4)):
        for _ in range(count if s<0 else count//2+1):
            start=pos+rng.uniform(-5.03,4.3)
            a=angle+rng.uniform(-.25,.29)
            da=rng.uniform(-.17,.21)
            extent=rng.uniform(.95,8.2)
            width=rng.uniform(.016,.064)
            last=None
            mat=rng.choice(('rail','bezel','bezel','scuff','collar'))
            for j in range(7):
                t=j/6
                h=(.14+sin(t*pi)**.65)*width*rng.uniform(.44,1.21)
                phi=a+t*da+rng.uniform(-.017,.017)
                i=q.verts(skin(start+t*extent,phi+r*h) for r in SIDES)
                if last is not None and rng.random()>.14:
                    f=(last,i,i+1,last+1)
                    q.face(f if s>0 else f[::-1],mat)
                last=i


def rolled_pad(s,t):
    """A shallow compression channel under the thread. Keep the section
    used for the binding and for the repair unchanged."""
    loop=cushion(s,t)
    if not s: return loop
    x,y,z,c=padline(s,t)
    osc=.19*sin(.16*t+s)+.13*cos(.31*t)
    crush=.37+.16*sin(.38*t+s)+.14*cos(.18*t)
    # The leather rises round each button then dips where the rivet bites.
    for f in (61,142,383,481):
        r=(t-f)/4.63
        crush+=.71*math.exp(-r*r)
    section=[(x+.35,y,z+14.17+osc),(x+.12-crush,y,z+15.53+osc),
             (x+.20,y,z+16.51+osc),(x+.53,y,z+17.64+osc),
             (x+.43+(osc-.26*crush),y,z+20.81)]
    return loop[:7]+section+loop[8:]


def surface_point(s,u,v,h=.12):
    # Contact on the rolled shoulder above the lower stitch line.
    x,y,z,c=padline(s,u)
    path=rolled_pad(s,u)[10:20]
    for a,b in zip(path,path[1:]):
        if b[2]>=z+v:
            k=(z+v-a[2])/(b[2]-a[2])
            return (a[0]+k*(b[0]-a[0])+h,y,z+v)
    return (x+.32+h,y,z+v)


def lip_wear(q,s):
    # Broken areas of exposed grain at the turn of the leather. A seam
    # is rubbed, never evenly painted all the way along its length.
    rng=random.Random(SEED+561*s)
    for t,h,w,n in ((23.,24.,19.,37),(46.,19.,19.,22),
                    (138.,21.,6.,12),(257. if s<0 else 319.,24.,18.,18)):
        for _ in range(n):
            start=t+rng.uniform(-w,w)
            z=h+rng.uniform(-2.49,2.6)
            size=rng.uniform(1.27,6.33)
            slope=rng.uniform(-.7,1.4)
            width=rng.uniform(.17,.79)
            mat=rng.choice(('rawHide','rawHide','seam','scuff','seal','edge'))
            for j in range(5):
                u=j/4
                hh=z+slope*u+rng.uniform(-.09,.18)
                dy=width*sin(.24+2.61*u)*rng.uniform(.51,1.)
                i=q.verts(surface_point(s,start+size*u,hh+r*dy,.19) for r in SIDES)
                if j:
                    f=(i-2,i,i+1,i-1)
                    q.face(f if s>0 else f[::-1],mat)


def pencil_strips():
    # The starboard observer's side. Torn, waxed masking tape follows the
    # curvature of the leather, with just a little daylight under one tip.
    rng=random.Random(SEED+640)
    # Bent graphite strokes rather than the condensed type of the instruments.
    hand={'3':[(.04,.85),(.23,.98),(.5,1.),(.62,.9),(.53,.69),(.19,.51),
               (.42,.54),(.57,.45),(.52,.22),(.35,.06),(.12,0.),(-.06,.14)],
          '7':[(-.02,.86),(.08,.99),(.65,1.),(.25,.42),(.08,.04)],
          '6':[(.61,.98),(.38,.93),(.15,.65),(.04,.44),(.01,.21),(.09,.05),
               (.24,.0),(.48,.11),(.54,.28),(.49,.43),(.36,.49),(.08,.36)],
          '0':[(.22,.1),(.1,.19),(.08,.42),(.22,.81),(.41,1.),(.6,.94),(.65,.69),
               (.53,.32),(.35,.11),(.23,.06),(.1,.1)],
          '/':[(.62,1.07),(.39,.51),(.05,-.15)]}
    for idx,(t,h,w,ht,angle,note) in enumerate(((97.,23.11,36.8,10.29,-.033,'376'),
                                               (167.,22.8,27.92,8.98,.092,'30/6'))):
        q=Part('Flight tape '+str(idx+1))
        def lay(u,v,d):
            lift=.25+.021*cos(1.75*u-.21*v)+.047*sin(.66*u+.51*v)
            if idx==0: lift+=2.26*ease((u-w/2+.83*v+4.17)/6.27)
            else: lift+=1.44*ease((-u-w/2-.79*v+2.63)/6.13)
            return surface_point(1,t+u,h+v+u*angle,lift+d)
        # Double skin with a thin cut edge, slight serration on one end.
        n,m=26,10
        rows=[]
        for j in range(m+1):
            row=[]
            v=ht*(j/m-.5)
            for i in range(n+1):
                u=w*(i/n-.5)
                if i==0: u+=.2*v+rng.uniform(-1.12,.71)
                if i==n: u+=-.104*v+.32*(j%2)+rng.uniform(-.39,.27)
                dv=rng.uniform(-.129,.079)
                k=q.verts([lay(u,v+dv,-.26),lay(u,v+dv,0.)])
                row.append(k)
                if i and j:
                    p=rows[-1][i-1]
                    q.face((p+1,p+3,k+1,k-1),'paperOld' if idx else 'paper')
                    q.face((p,k-2,k,p+2),'dust')
            rows.append(row)
        boundary=rows[0]+[row[-1] for row in rows[1:]]+rows[-1][-2::-1]+[row[0] for row in rows[-2:0:-1]]
        for a,b in zip(boundary,boundary[1:]+[boundary[0]]):
            q.face((a,b,b+1,a+1),'thread')
        first=len(q.v)
        step=5.63 if not idx else 4.53
        for j,ch in enumerate(note):
            x=step*(j-.5*(len(note)-1))-.52*step
            y=rng.uniform(-.44,.41)
            pts=[(x+step*(u+.13*v)+rng.uniform(-.115,.13),
                  y+(v-.5)*ht*.61+rng.uniform(-.11,.12)) for u,v in hand[ch]]
            stroke(q,.081,pts,rng.uniform(.62,.89),'graphite')
            if ch=='7':
                stroke(q,.1,[(x+.42,y+.22),(x+3.97,y+.51)],.59,'graphite')
        for i in range(first,len(q.v)):
            d,u,v=q.v[i]
            q.v[i]=tuple(.001*a for a in lay(u*1000,v*1000,d*1000+.07))
        q.commit()


def hood(s):
    q=Part('Hood '+{-1:'port',0:'peak',1:'starboard'}[s])
    a,b=(0.,base.P_WING*1000) if s else (-HALF+.21,HALF-.21)
    r=random.Random(SEED+20*s)
    ts=[a+(b-a)*j/116 for j in range(117)]
    q.join([rolled_pad(s,t) for t in ts],'lip',True,True,s>=0)
    q.tube([(x+.07,y,z+11.32) for x,y,z,c in [padline(s,t) for t in ts]],1.57,'edge',10)
    stitchline(q,s,a,b,r)
    if s:
        lower_rail(q,s,ts)
        lip_wear(q,s)
        cord=[]
        for t in ts:
            x,y,z,c=padline(s,t)
            lift=0.
            if s<0:
                lift=.73*ease((t-REPAIR[0]+7.)/14.)*ease((REPAIR[1]+7.-t)/14.)
            cord.append((x-4+lift,y,z+c-4.+lift))
        q.tube(cord,2.42,'seal',12)
        for t in (9.,543.):
            edge=cushion(s,t,.2)[3:18]
            q.tube(edge,1.12,'edge',8)
            q.tube(cushion(s,t+2.2,.4)[4:17],.39,'seam',6)
        for i in (61,142,383,481):
            x,y,z,c=padline(s,i)
            q.disk(x+.96,y,z+21,2.35,2,'edge',18,.91)
            q.disk(x+1.79,y,z+21,1.35,1.65,'rail',16,.84)
    q.commit()
    if s==-1: repair_wrap(s)
    if s==1: pencil_strips()


def lamp_feed(s):
    """Cable return under each end of the raised strip. The two corners have
    different looms. Neither crosses the trim beam or the flight instruments."""
    q=Part('Lamp feed '+('port' if s<0 else 'starboard'))
    y=s*(HALF-13.7)
    z=TOP-13.1
    # Formed cheek ending flush in the tapered shoulder. The chamfer closes
    # the V at the junction of the three sides of the coaming.
    poly=[(HALF-38.,TOP),(HALF-36.,TOP-14.),(HALF-7.,TOP-32.6),
          (HALF+9.,TOP-30.4),(HALF+8.,TOP+12.),(HALF-30.,TOP+9.)]
    loops=[[(d,s*u,v) for u,v in poly] for d in (-9.,183.)]
    q.join(loops,'seal',True,False,s<0)
    # Capsule ferrule, rubber back and compressed dust line just in the rebate.
    a=s*radians(-26.)
    q.block(184.73,y,z,33.42,16.95,3.97,'collar',6.3,.52,4,a)
    q.block(185.17,y,z,30.03,14.12,1.16,'dust',5.7,.42,4,a)
    q.block(185.62,y,z,28.79,13.31,1.37,'deep',5.4,.54,4,a)
    for k in SIDES:
        q.disk(185.95,y+k*13.86*cos(a),z+k*13.86*sin(a),1.74,2.89,'steel',20,.44)
    r=shared.TEST_LEAD_D*500 if s==-1 else 3.85
    path=[(182.,y-5.8*s,z+2.1),(185.65,y-5.8*s,z+2.1),
          (189.1,y-5.7*s,z+2.04),(191.24,y-5.27*s,z+1.5),
          (194.8,y-3.16*s,z+.4),(196.8,y+.42*s,z-1.6),
          (197.61,y+4.49*s,z-3.7),(197.85,y+10.4*s,z-5.55),
          (197.27,y+14.2*s,z-6.24),(196.6,y+21.7*s,z-6.67)]
    q.tube(path,r,'testlead' if s<0 else 'seal',14)
    q.tube(path[:4],r+1.17,'gasket',16)
    q.tube(path[6:8],r+.56,'bezel',16)
    q.tube(path[7:],r+.68,'black',16)
    q.tube([(197.65,y+6.32*s,z-4.35),(197.81,y+7.7*s,z-4.81)],r+.98,'steel',16)
    rng=random.Random(SEED+s*12)
    # Aged gland inboard and a rolled clamp over each of the sleeves.
    # The hose is pushed into the gland, with dust under the bottom flat.
    g=y-5.79*s
    q.turned(g,z+2.1,[(185.28,r+2.48),(186.11,r+2.56),(186.93,r+2.08),
                      (186.98,r+1.34),(186.53,r+1.03)],
             ['dust','bezel','rail','seal'],20,False)
    q.turned(g,z+2.1,[(187.38,r+1.13),(188.05,r+1.66),
                      (188.53,r+1.64),(188.9,r+1.05)],
             ['seal','dust','black'],18,False)
    for j,t in enumerate((8.8,11.38,13.47)):
        x=197.85-.12*max(t-10.,0.)
        h=z-5.42-.19*(t-10.)
        m='fibre' if j==1 and s==1 else 'rail' if j==0 else 'oxide'
        q.tube([(x+.07,y+(t-.52)*s,h+.09),(x,y+(t+.52)*s,h-.09)],r+.965,m,14)
    # Dust in the rolled edge of the recess.
    for phi in (-.63,2.13):
        arc(q,187.,g,z+2.1,r+1.82,phi,phi+.74,.59,'dust',8)
    for i in range(31):
        v=rng.uniform(-9.24,7.5)
        r=rng.uniform(.16,.49)
        u=y+v*cos(a)
        h=z+v*sin(a)-rng.uniform(4.4,6.23)
        q.tile(185.68+.002*i,circle(u,h,r,6),'fibre' if i%4==0 else 'dust')
    q.commit()

def centre_welt():
    q=Part('Binding under control box')
    c=TOP+3.84
    path=[(190.,-HALF+3,TOP+5.02)]+[(192.35,y,c+sin(.022*y)*.26) for y in range(-272,273,4)]
    path+=[(190.,HALF-3,TOP+5.02)]
    q.tube(path,3.73,'seal',12)
    q.tube([(x+3.09,y,z-.54) for x,y,z in path],.94,'edge',8)
    for y in range(-268,268,5):
        a=c+sin(.022*y)*.26+.63
        q.tube([(195.58,y,a),(196.,y+.86,a+.05),(196.01,y+2.76,a+.04),
                (195.61,y+3.58,a-.06)],.32,'thread' if -185<y<-142 else 'seam',6)
    q.commit()

# ---- Practical housings and lamps ----------------------------------------------
def lighting():
    for i,(tag,power) in enumerate(LAMPS):
        trim=i==3
        p=Vector(base.THROTTLE_LIGHT if trim else base.BROW_LIGHTS[i])
        target=base.HAND if trim else Vector((6.596,.395*(-1,1,0)[i],-.078))
        w,h=TRIM_AREA if trim else BROW_AREA
        name=PREFIX+'LAMP_'+tag
        data=bpy.data.lights.new(name,'AREA')
        data.shape='RECTANGLE'
        data.size,data.size_y=w/1000,h/1000
        data.energy=power
        data.color=TRIM_RGB if trim else BROW_RGB
        data.cycles.max_bounces=1
        if trim: data.spread=radians(TRIM_SPREAD)
        ob=bpy.data.objects.new(name,data)
        COLL.objects.link(ob)
        ob.location=p
        ob.rotation_euler=(target-p).to_track_quat('-Z','Y').to_euler()
        rot=ob.rotation_euler.to_matrix()
        fixture(i,p,rot,w,h,tag)

def fixture(i,p,rot,w,h,tag):
    """Sloping tray recessed against the underside of the glare pad.
    The AREA represents the beam just below the opal slot, after the cut-off.
    Its plane and angle stay independent of the rake of the hood fastening.
    """
    centre=(p-ORIGIN)*1000
    up=rot.col[2]
    if i<2:
        s=(-1,1)[i]
        rake=s*math.atan2(base.P_OUTER-base.P_SHOULDER,base.P_WING*cos(base.CANT))
        y=s*419.
        origin=(178,y,wing(s,(419-HALF)/cos(base.CANT))[2])
    else:
        rake=0.
        landing=centre+(TOP-centre.z)/up.z*up
        origin=(landing.x,landing.y if i==2 else 191.,TOP)
    frame=Matrix.Rotation(rake,3,'X') @ Matrix(((0,0,1),(0,1,0),(-1,0,0)))
    q=Part('Hooded socket '+tag,origin,frame)
    q.block(4.5,0,0,w+6,h+10,7.5,'black',4,1.,3)
    q.block(5,0,0,w,h,2,'opal',2,.5)
    for k in SIDES:
        q.block(8,0,k*(h/2+2.25),w+6,4.1,6,'bezel',1,.75)
        q.block(7.1,k*(w/2+1.5),0,3.1,h+4,6,'collar',1,.64)
    if i==3:
        q.block(9,0,h/2+5,w+8,3,8,'black',1,.65)
    else:
        baffle(i,origin,rake,w,h,tag)
    for j in range(1,BAFFLE_BAYS):
        q.block(6.5,(j-BAFFLE_BAYS/2)*w/(BAFFLE_BAYS-.4),0,
                1.56,h-.92,2.37,'bezel',.4,.35,1)
    q.commit()

def baffle(i,origin,rake,w,h,tag):
    """Rolled shield on the aft side of a brow trough. Its opal ends just
    inside the folded edge. A little transmitted light shows at the joint."""
    q=Part('Trough return '+tag,origin,Matrix.Rotation(rake,3,'X'))
    d=h/2+6.65
    rng=random.Random(SEED+164*i)
    q.block(d-1.13,0,-3.55,w+9.1,10.3,3.56,'collar',3.09,.7,3)
    q.block(d,0,-2.75,w+7.2,7.81,2.67,'oxide',2.93,.91,3)
    q.block(d-.32,0,-8.69,w+3.6,1.97,3.7,'lipReturn',.96,.52,3)
    # The baffle is crimped at each divider, obscuring the edge at the ends.
    pitch=w/(BAFFLE_BAYS-.4)
    for j in range(BAFFLE_BAYS):
        u=(j-BAFFLE_BAYS/2)*pitch
        lo=max(-w/2+4,u)+rng.uniform(1.51,3.17)
        hi=min( w/2-4,u+pitch)-rng.uniform(1.65,2.93)
        # Shade the edge of the diffuser between the dividers. Most of
        # it lies in shadow, with the faintest show of a bulb behind.
        gain=rng.uniform(.034,.109)*(.68 if i==2 else 1.)
        hot=rng.uniform(.26,.75)
        for k in range(16):
            t=k/15.
            y=lo+t*(hi-lo)
            z=-7.16+.085*sin(.082*y+i*1.54)
            light=gain*(.3+1.17*math.exp(-((t-hot)*3.61)**2))*(sin(t*pi)**.51)
            for rise,factor,offset in ((-.73,.14,-.91),(-.26,1.,-.61),(.11,.68,-.55),(.73,.06,-.68)):
                n=q.verts([(d+offset,y,z+rise)])
                q.levels[n]=light*factor
                if k and rise>-.73:
                    q.face((n-5,n-1,n,n-4),'opalEdge',True)
        if j:
            q.block(d+.18,u,-6.26,3.18,5.21,.78,'bezel',1.22,.29,2)
            q.disk(d+.59,u,-5.72,1.06,.61,'rail',14,.37)
    for s in SIDES:
        u=s*(w/2-.63)
        q.block(d+.39,u,-3.45,7.92,10.21,2.33,'collar',2.73,.73,3)
        q.disk(d+.84,u,-4.62,2.68,1.36,'oxide',18,.24)
        q.disk(d+1.64,u,-4.62,2.01,1.35,'retainer',16,.74)
        q.stripe(d+1.68,u,-4.62,3.19,.65,'deep',rng.uniform(0,pi))
    q.commit()

def convex_pane(q,d,y,z,w,h,r,a=0.,k=1.,skirt=0.):
    # Heat-formed cover. Keep the flat centre legible and roll the mould parting
    # edge into the instrument recess.
    rows=[]
    if skirt:
        rows.append([(d-skirt,u,v) for u,v in rect(y,z,w,h,r,4,a)])
    for shrink,rise in ((0.,0.),(.32,.23),(.87,.34),(1.68,.40),(.33*min(h,w),.57)):
        rows.append([(d+rise*k,u,v) for u,v in
                     rect(y,z,w-2*shrink,h-2*shrink,max(.25,r-shrink),4,a)])
    q.join(rows,'window',False)
    last=len(q.v)-len(rows[-1])
    q.face(tuple(range(last,len(q.v))),'window',True)


# ---- Raised box and guarded controls -----------------------------------------------
def quarter_turns():
    q=Part('Quick releases')
    for i,s in enumerate(SIDES):
        for j,z in enumerate((75.28,164.39)):
            screw(q,1.16,s*(HALF-5.42),z,3.,i*2+j)
        for j,z in enumerate((TOP+23,TOP+73)):
            screw(q,191+j,s*262.9,z,3.42,4+i*2+j)
    q.commit()

def knurl(q,d,y,z,r,t,number,m,gap):
    rings=[]
    for x,k in ((d-t,r-.45),(d-t+.65,r),(d-.83,r),(d,r-.42)):
        rings.append([(x,y+(k-(j%2)*gap)*cos(pi*j/number),z+(k-(j%2)*gap)*sin(pi*j/number))
                      for j in range(number*2)])
    q.join(rings,m,True,False)

def adjuster(q,y,z,i):
    q.turned(y,z,[(190.7,13.41),(192.13,13.42),(193.45,12.35),(193.63,10.04),
                  (193.21,9.05),(191.53,8.52)],['casing','steel','nick','rail','collar'],38,False)
    q.disk(191.73,y,z,8.96,1.,'deep')
    q.disk(193.61,y,z,5.15,2.42,'steel',24,.39)
    knurl(q,199.77,y,z,6.47,6.56,21,'rail',.62)
    q.disk(200.46,y,z,5.29,1.48,'bakelite',26,.55)
    rng=random.Random(SEED+606+i)
    # Short arcing scrapes left by a slipping tool on the slotted adjusters.
    for k in range(7 if not i else 4):
        ang=rng.uniform(1.97,3.48) if not i else rng.uniform(.25,1.66)
        arc(q,193.69+.005*k,y,z,rng.uniform(10.26,12.22),ang,ang+rng.uniform(.06,.41),
            rng.uniform(.26,.61),'filed' if k%2 else 'bluing',6)
    for k in range(3):
        ang=rng.uniform(.53,2.26)
        arc(q,200.51+.005*k,y,z,rng.uniform(3.57,4.72),ang,ang+rng.uniform(.12,.61),
            rng.uniform(.17,.39),'tarnished',5)
    a=radians(68 if i else 23)
    q.stripe(200.54,y,z,8.28,1.41,'deep',a)
    q.stripe(200.57,y+3.22*cos(a),z+3.22*sin(a),2.15,1.24,'legend',a)
    for k in range(13):
        a=radians(22*k-132)
        q.stripe(191.08,y+15.28*sin(a),z+15.28*cos(a),.75,2.79 if k%3==0 else 1.68,'legend',-a)

def pearl_switch(q,y,z,i):
    q.disk(193.8,y,z,8.47,3.13,'black',32,.7)
    q.disk(195.3,y,z,7.26,2.12,'steel',32,.86)
    q.turned(y,z,[(194.17,6.68),(196,6.44),(197,5.61),(197.2,4.99)],'bezel',28)
    q.turned(y,z,[(196.67,5.02),(198,4.9),(201,4.12),(202.76,3.08),(203.41,1.83)],
             'wine' if i else 'bakelite',28)
    if i: q.disk(203.59,y,z,1.57,.48,'button2',16,.24)

def diffuser(q,d,y,z,w,h,r,a,key,power,age):
    """Pressed acrylic with a darker margin and two uneven pools of light."""
    rings=[]
    for inset,lift in ((0.,0.),(.38,.26),(.78,.35),(1.21,.38)):
        edge=rect(y,z,w-2*inset,h-2*inset,r-inset,3,a)
        rings.append([(d+lift,u,v) for u,v in edge])
    q.join(rings,['collar','rail','oxide'],False)
    # Roll the corners of the sampling grid into the reveal.
    u0,v0=w/2-.86,h/2-.86
    radius=r-.86
    nx,ny=16,8
    for j in range(ny+1):
        b=j*2/ny-1.
        v=b*v0
        fret=max(0.,abs(v)-v0+radius)
        half=u0-radius+sqrt(max(0.,radius*radius-fret*fret))
        for i in range(nx+1):
            t=i*2/nx-1.
            u=t*half
            x=y+u*cos(a)-v*sin(a)
            zz=z+v*cos(a)+u*sin(a)
            root=q.verts([(d+.21,x,zz)])
            spill=(.56+.34*math.exp(-((abs(t)-.52)**2+.3*(b-.19)**2)*8.)
                   +.09*sin(age*2+t*4.3+b*1.04))
            q.levels[root]=power*spill*(1-.46*(t**6+b**6))
            if i and j:
                q.face((root-nx-2,root-nx-1,root,root-1),key)

def pull_figure(q,d,y,z,i,a):
    """Cream-filled reverse engraving. Broad round shoulders on 2 and 3."""
    def curve(p0,p1,p2,p3):
        p0,p1,p2,p3=map(Vector,(p0,p1,p2,p3))
        return [p0*(1-t)**3+p1*(3*t*(1-t)**2)+p2*(3*t*t*(1-t))+p3*t**3
                for t in (j/12 for j in range(13))]
    # Solid cut-outs avoid double emission at intersections in the fill.
    if i!=1:
        if i==0:
            outline=[(1.48,6.84),(.06,6.84),(-3.48,3.93),(-2.45,2.62),
                     (-.29,4.44),(-.29,-6.8),(1.48,-6.8)]
        elif i==2:
            outline=curve((-4.21,4.04),(-3.53,8.12),(3.95,8.16),(3.95,3.02))
            outline+=curve(outline[-1],(3.95,1.91),(3.39,1.02),(2.61,.45))[1:]
            outline+=curve(outline[-1],(3.69,-.05),(4.33,-1.21),(4.33,-2.71))[1:]
            outline+=curve(outline[-1],(4.33,-8.36),(-3.88,-8.06),(-4.32,-3.62))[1:]
            outline+=curve((-2.58,-3.46),(-2.02,-5.89),(2.59,-6.02),(2.59,-2.71))
            outline+=curve(outline[-1],(2.59,-1.16),(1.83,-.49),(.24,-.49))[1:]
            outline+=[(-.91,-.49),(-.91,1.26),(.25,1.26)]
            outline+=curve(outline[-1],(1.41,1.26),(2.2,1.91),(2.2,3.02))[1:]
            outline+=curve(outline[-1],(2.2,6.16),(-2.19,5.87),(-2.49,3.82))[1:]
            outline.reverse()
        else:
            outline=[(2.8,6.21),(1.38,7.26),(-4.79,-1.37),(-4.79,-3.04),
                     (1.09,-3.04),(1.09,-6.88),(2.84,-6.88),(2.84,-3.04),
                     (4.67,-3.04),(4.67,-1.28),(2.84,-1.28),(2.84,2.42),
                     (1.09,2.42),(1.09,-1.28),(-2.6,-1.28)]
        for dx,x0,z0,mat in ((0.,.15,-.16,'wine'),(.057,0.,0.,'numeral')):
            q.tile(d+dx,[(y+x0+u*cos(a)-v*sin(a),z+z0+u*sin(a)+v*cos(a))
                         for u,v in outline],mat)
        return
    path=curve((-3.46,2.74),(-3.51,7.24),(3.45,7.36),(3.45,2.83))
    path+=curve(path[-1],(3.45,.44),(-1.40,-2.39),(-3.53,-6.02))[1:-2]
    path+=[(-3.53,-6.02),(4.18,-6.02)]
    pts=[(y+u*cos(a)-v*sin(a),z+u*sin(a)+v*cos(a)) for u,v in path]
    stroke(q,d,pts,2.12,'wine')
    stroke(q,d+.057,pts,1.75,'numeral')

def selection_window(q,y,z,i):
    # Two glassed flags sit behind one common rolled frame.
    outer=i in (0,N_SELECTOR-1)
    w=44 if outer else 70.42
    q.block(193.64,y,z,w+4,25.39,2.05,'steel',2.14,.61)
    q.block(196.63,y,z,w,22.34,4.69,'black',1.87,.72,3)
    if outer:
        q.block(196.94,y,z,39,17.1,1.64,'collar',1.21,.4)
        if i==0:
            q.block(197.36,y,z,36.44,13.1,1.63,'oldIvory',.92,.42)
            for k in (-1,0,1):
                u=y+10.7*k
                q.tile(197.45,[(u-6.3,z-6.36),(u-.94,z-6.36),(u+6.31,z+6.36),
                             (u+.85,z+6.36)],'caseRed')
            q.tile(197.84,rect(y,z,37,14,1.08),'window')
        else:
            plate(q,197.88,y-7,z,21.44,12.,'TEST',text=3.45)
            q.disk(198.2,y+10,z,7.,2.,'rail',6,.28)
            q.disk(199.7,y+10,z,5.,1.9,'black',20,.36)
            q.tube([(198.2,y+10,z),(201.3,y+10,z-.24),(207.82,y+10,z-3.14)],1.46,'alloy',10)
            q.disk(209.9,y+10,z-3.3,2.31,2.96,'black',16,1.2)
        return
    for k,s in enumerate(SIDES):
        idx=2*(i-1)+k
        a=radians(FLAG_TURN[idx])
        u=y+s*16.14
        v=z+.24*cos(i*7.6+1.83*k)
        d=197.64+RNG.uniform(-.19,.35)
        key='umberFlag' if idx in (1,4) else 'flag'
        q.block(d,u,v,31.37,17.09,2.91,'oxide',2.32,.77,3,a)
        diffuser(q,d+.04,u,v,30.61,16.14,1.94,a,key,FLAG_LIGHT[idx],idx)
        mark(q,d+.317,u-.02,v-.09,'EXT '+str(k+1),3.79,'collar',.165,a)
        mark(q,d+.386,u,v,'EXT '+str(k+1),3.79,'ink',.142,a)
        convex_pane(q,d+.53,u,v,29.41,14.79,1.43,a,1.39+.27*sin(i*5+k))
        # Small folded clips let one flag come out at a time.
        for sign in SIDES:
            edge=u+sign*14.58
            q.block(d+1.57,edge,v+sign*3.55,1.42,4.73,1.72,'steel',.39,.28,1,a)
            q.stripe(d+1.59,edge,v+sign*3.55,.49,3.08,'bezel',a)

def push_lens(q,y,z,k):
    # Replaceable jewel in a dark ferrule. On the two renewed caps
    # the crimp is still bright, on the others only a few tool marks.
    ring=('rail','bezel','steel','nick','collar','rail','silvered','bezel')[k]
    profile=[(192.52,10.22),(194.7,10.25),(196.43,9.43),(196.81,8.23),(195.76,7.7)]
    q.turned(y,z,profile,['black','rail',ring,'collar'],32,False)
    q.disk(197.,y,z,8.26,2.12,'deep',32,.23)
    depth=(.1,-.57,-.05,.22,.36,-.19,.17,-.28)[k]
    color=('ruby','garnet','garnet','ruby','rose','ruby','garnet','ruby')[k]
    # The step inside the moulded glass breaks the reflected window.
    # The older pair have deeper shoulders and a flatter centre.
    h=204.1+depth
    b=(.73,.57,.44,1.02,.76,.55,1.1,.66)[k]
    q.turned(y,z,[(196.54,7.57),(199.12,7.54),(199.72,7.64),(200.21,7.42),
                  (h-1.82,7.04),(h-.46,6.21),(h,5.29),(h-.32,4.93),
                  (h+.16,4.37),(h+b,3.45),(h+1.15*b,1.07)],
             ['oxide',ring,'wine',color,color,'caseRed','wine',color,color,color],32)
    phi=(2.55,.11,-1.32,2.13,-.9,.67,1.84,.82)[k]
    for a in (phi,phi+pi):
        q.stripe(196.86,y+8.97*sin(a),z+8.97*cos(a),1.25,1.37,'deep',-a)
        arc(q,196.91,y,z,8.74,a+.06,a+.27,.45,'nick',3)

def fuel_group(q,y,z,i):
    # Numbered ruby pull, safety bail and small ring of lock wire.
    q.block(193.37,y,z,89.14,34.27,2.82,'enamel',6.14,.85,3)
    q.block(194.21,y,z,78.18,24.32,1.85,'collar',5.41,.42,3)
    for k,s in enumerate(SIDES):
        u=y+s*30.51
        push_lens(q,u,z,2*i+k)
        screw(q,193.39,y+s*40.91,z+8.4,1.93)
    q.disk(199.6,y,z,14.85,5.8,'black',40,.72)
    q.disk(202.,y,z,13.46,3.44,'rail',40,.63)
    q.disk(206.3,y,z,10.41,5.66,'bezel',36,.87)
    d=216.28+RNG.uniform(-.54,.59)
    a=radians((-1.16,.38,-1.81,1.42)[i])
    q.block(d-2,y,z,38.13,24.66,10.61,'wine',5.35,2.04,4,a)
    q.block(d,y,z,37.,23.46,5.83,'caseRed',5.,2.21,4,a)
    diffuser(q,d-.04,y,z,33.11,20.24,3.78,a,'cranberry',PULL_LIGHT[i],i)
    pull_figure(q,d+.29,y,z,i,a)
    convex_pane(q,d+.57,y,z,31.69,18.86,3.18,a,1.65+.29*sin(i*1.93))
    # Two little thumbscrews and the pivoting keeper emerging from the plate.
    for s in SIDES:
        u=y+s*16.42
        q.tube([(193.2,u,z+11.68),(199.8,u,z+12.67),(211.,u,z+12.52)],2.09,'steel',10)
        q.disk(215.1,u,z+11.54,3.78,5.21,'nick',16,.72)
        q.disk(215.7,u,z+11.54,2.1,1.94,'rail',16,.23)
        q.stripe(215.77,u,z+11.54,3.76,.72,'deep',a+i+s)
    bail=[(215.,y-16.38,z+11.87),(217.,y-18.57,z+9.87),(218.02,y-19.57,z+4.43),
          (218.58,y-19.47,z-10.98),(218.42,y-17.45,z-13.44),(218.,y-13.02,z-14.42),
          (218.1,y+13.67,z-14.2),(218.19,y+18.47,z-12.03),(218.38,y+19.34,z-8.05),
          (217.45,y+19.88,z+7.04),(214.58,y+16.48,z+11.26)]
    # Soften the two corners in the formed wire and leave one slight bow.
    bend=[bail[0]]
    for j,(p,b,c) in enumerate(zip(bail,bail[1:],bail[2:])):
        b=Vector(b)
        b.x+=.45*sin(1.06*j+i)
        bend.extend([b.lerp(Vector(p),.19),b.lerp(Vector(c),.19)])
    # Slight set in the bent wire, drawn a little further out on 1 and 3.
    bend.append(bail[-1])
    for j in range(1,len(bend)-1):
        b=bend[j]
        sag=((z+12.-b.z)/26.)**1.5
        b.x+=sag*(1.52,.07,1.18,.43)[i]
        b.y+=sag*(-.74,.77,-1.12,.09)[i]
        b.z-=sag*(.87,.51,-.22,1.33)[i]
    q.tube(bend,(1.04,.92,1.14,1.01)[i],('retainer','tarnished','tin','retainer')[i],12)
    # Tiny rubs in the wine-coloured lacquer where the wire comes down.
    rng=random.Random(SEED+789*i)
    for j in range((5,9,3,6)[i]):
        u=(-13.12,-8.41,9.18,7.61)[i]+rng.uniform(-3.8,3.8)
        v=rng.uniform(-9.72,-9.18)
        chip(q,d+.297+.008*j,y+u*cos(a)-v*sin(a),z+v*cos(a)+u*sin(a),
             rng.uniform(.52,1.67),rng.uniform(.27,.61),rng,'wornRed' if j%3 else 'tin')
    # A fine retaining wire doubled over the bail and crimped in a lead seal.
    # The free lengths depend on which hand carried out the last inspection.
    s=(-1,1,1,-1)[i]
    low=(17.22,18.54,16.41,18.21)[i]
    notch=(6.5,11.94,4.7,8.9)[i]
    def pos(x,u,v):
        return (x,y+s*u,z+v)
    path=[pos(215.,16,12.2),pos(218.9,17.48,6.45),pos(219.4,18.24,-1.84),
          pos(220.1,17.31,-5.21),pos(219.74,(notch+16.)*.5,-12.43),
          pos(219.13,notch+1.62,-low+.98),pos(218.28,notch+.54,-low),
          pos(216.41,notch-.26,-low+.58),pos(215.93,notch-.86,-14.66),
          pos(216.51,notch-.69,-12.97),pos(218.08,notch,-12.76),
          pos(219.53,notch+.34,-13.54),pos(220.32,notch+.64,-low+.41)]
    q.tube(path,.45,'nick',8)
    q.disk(221.,y+s*notch,z-low,1.96,3.83,'steel' if i!=1 else 'nick',16,.63)
    q.stripe(221.06,y+s*notch,z-low,2.44,.56,'bezel',.33*i)
    return y+s*notch,z-low

def access_cover():
    # Dark removable glare cover on the top of the fire panel. Folded
    # steel edge leaves a thin reveal, including around the flush fasteners.
    q=Part('Glare cover',(110.,0.,TOP+93.),Matrix.Rotation(-pi/2,3,'Y'))
    q.block(.49,0,0,528.,124.7,.88,'seal',7.2,.27,4)
    q.block(1.27,0,0,525.6,121.9,1.08,'cowl',6.7,.49,4)
    rng=random.Random(SEED+771)
    for i,(y,z) in enumerate(((-252,-49),(-252,51),(252,51),(252,-49),(-56,-49),(58,51))):
        q.disk(1.56,y,z,4.39,.61,'oxide',18,.25)
        q.disk(1.97,y,z,3.53,.69,'bezel' if i!=1 else 'rail',18,.38)
        angle=rng.uniform(0,pi)
        q.stripe(2.03,y,z,6.38,1.19,'deep',angle)
        if i<2:
            arc(q,1.41,y,z,5.18,angle-.67,angle+.38,.39,'bezel',7)
    for _ in range(17):
        chip(q,1.26,rng.uniform(-232,-199),rng.uniform(-60.3,-58.89),
             rng.uniform(.74,3.02),rng.uniform(.19,.63),rng,'rail')
    for y,z,ang in ((-245,-46,.66),(-250,34,-.72),(-93,-47,-.32)):
        for _ in range(5):
            scar(q,1.28,y+rng.uniform(-4,5),z+rng.uniform(-6,6),rng.uniform(8,29),
                 ang+rng.uniform(-.1,.13),rng.uniform(.45,1.12),rng,'bezel')
    q.commit()


def safety_tail(i,u,v,spin,dz):
    """Lock-wire ends below two stamped lead seals. Only the loose,
    longer one responds to airframe vibration, from its crimp."""
    origin=(219.8,u-spin*(v-TOP-29.5),v+dz+spin*(u-SELECTORS[i+1]))
    q=Part('Seal tail '+str(i+1),origin)
    if i==1:
        # Repaired twist, brown lacquer where the strands separate.
        for s in SIDES:
            path=[]
            for j in range(27):
                t=j/26.
                a=t*math.tau*3.15
                path.append((.39*s*sin(a)-2.86*t*t, .38*s*cos(a)+1.57*t-.58*sin(6*t),
                             -14.2*t))
            x,y,z=path[-1]
            path.extend([(x-1.02,y+.53*s,z-1.16),(x-1.57,y+.76*s,z-2.33),
                         (x-1.98,y+.61*s,z-3.84)])
            q.tube(path,.38,'tin' if s<0 else 'tarnished',6)
        q.block(-3.48,1.33,-16.68,4.79,5.48,2.15,'cadmium',.96,.48,2,.105)
        q.block(-3.14,1.35,-16.57,3.14,3.88,.92,'caseRed',.41,.26,2,.105)
        q.stripe(-3.08,1.37,-16.91,2.19,.51,'witness',.105)
        q.tube([(-5.,1.63,-18.48),(-5.67,1.44,-22.31),(-5.91,1.62,-23.06),
                (-5.81,2.09,-23.33),(-5.5,2.6,-23.04),(-5.13,2.84,-20.38)],
               .41,'tin',6)
    else:
        q.tube([(0,0,0),(.13,-1.1,-2.73),(.25,-1.78,-4.98),
                (.04,-3.21,-6.35),(-.55,-4.03,-6.65),(-1.31,-5.28,-6.65),
                (-1.69,-5.76,-5.24),(-1.78,-6.43,-2.95)],.45,'cadmium',7)
        q.tube([(0,0,0),(.21,.23,-2.45),(.4,.26,-6.24),(-.1,-.19,-8.31),
                (-.3,-1.11,-8.81)],.38,'retainer',7)
    ob=q.commit()
    if i==1:
        # A few tenths of a mm at the crimp and about 2 mm at the free
        # end. No on/off motion or cycle in the cut.
        for frame,deg in ((-11,-2.7),(2,-1.6),(11,3.8),(21,-2.1),(30,1.29),
                          (39,-1.11),(49,.64),(59,-.46),(70,.35),(81,-.23),(94,.0)):
            ob.rotation_euler.x=radians(deg)
            ob.keyframe_insert('rotation_euler',index=0,frame=frame)
        action=ob.animation_data.action
        action.name=ob.name+' settle'
        for pt in action.fcurves[0].keyframe_points:
            pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'
        craft.sway(ob,'rotation_euler',1,.048,3.26,3781)


def controls():
    q=Part('Fire control strip')
    q.block(185,0,TOP+49,555,88,149,'cowl',10,4,5)
    q.block(188,0,TOP+49,551,86,4,'black',7,1.32,4)
    q.block(191,0,TOP+49,549,84,4,'enamel',6,1.2,4)
    q.block(192,0,TOP+70,544,38,2,'rack',5,.67,4)
    q.block(192,0,TOP+50,544,1.31,1.62,'collar',.57,.48)
    for i,y in enumerate(SELECTORS):
        selection_window(q,y,TOP+70+(.34,-.27,.54,-.39,.28,-.27)[i],i)
        if i in (0,N_SELECTOR-1):
            adjuster(q,y,TOP+26.68,i)
        else:
            first=len(q.v)
            crimp=fuel_group(q,y,TOP+29.5,i-1)
            spin=radians((-.51,.43,-1.15,.37)[i-1])
            dz=(-.66,.83,-.47,.11)[i-1]
            if i in (2,4): safety_tail(i-1,*crimp,spin,dz)
            for j in range(first,len(q.v)):
                x,u,v=q.v[j]
                q.v[j]=(x,u-spin*(v-.001*(TOP+29.5)),v+spin*(u-.001*y)+.001*dz)
    for i,y in enumerate((-110,110)):
        for s in SIDES:
            screw(q,192.,y+12.31*s,TOP+81.33,2.31)
        # Faded reference ticks behind the proud dimmer cap.
        q.disk(193.08,y,TOP+71,11.37,1.82,'oxide',38,.49)
        for k in range(-5,6):
            ang=radians(k*24)
            q.stripe(192.11,y+13.27*sin(ang),TOP+71+13.27*cos(ang),
                     .79 if k%5==0 else .46,2.81 if k%5==0 else 1.49,
                     'legend' if k%5==0 else 'button2',-ang)
        q.disk(194.33,y,TOP+71,10.,2.73,'steel',6,.5)
        q.disk(197.66,y,TOP+71,7.07,4.05,'collar',26,.71)
        knurl(q,207.17,y,TOP+71,7.43,10.45,22,'bakelite',.65)
        q.disk(207.67,y,TOP+71,6.71,.91,'rail',28,.24)
        q.disk(208.01,y,TOP+71,6.,1.49,'bezel',26,.41)
        q.stripe(208.06,y,TOP+71,1.16,9.96,'legend',(-.47,.19)[i])
        pearl_switch(q,y,TOP+27,i)
        plate(q,192.39,y,TOP+41.7,21.57,7.03,'ARM',text=2.86)
    q.turned(0,TOP+70,[(191.68,11.83),(193.52,11.84),(194.15,11.33),
                        (194.33,10.57),(193.5,9.87)],['bezel','silvered','rail','oxide'],40,False)
    mark(q,192.15,0,TOP+84.45,'TEST',2.52,'legend',.14)
    for s in SIDES:
        q.stripe(192.09,14.45*s,TOP+70,3.37,.91,'legend')
    q.disk(194.52,0,TOP+70,10.7,3.42,'black',32,.51)
    q.disk(196.39,0,TOP+70,8.54,2.77,'steel',8,.22)
    q.disk(199.08,0,TOP+70,6.42,3.51,'bezel',32,.62)
    q.tube([(199,0,TOP+70),(203,0,TOP+69.83),(214.37,0,TOP+62.7)],2.19,'alloy',12)
    q.disk(217.,0,TOP+62.94,3.42,3.49,'bakelite',24,1.31)
    q.commit()
    quarter_turns()
    access_cover()

# ---- Concentric cases, painted movement and crimped crystals ---------------------
def dial_angle(value,level):
    # Compress the first two startup divisions to clear the window. Leave
    # the expanded running range on each spool calibrated to its counter.
    return radians(-164+18.5*max(0.,1.-value/40.)+(2.16 if level else 2.09)*min(value,80)+
                   (3.43 if level else 2.74)*max(0,value-80)+(1.98 if level else 1.34)*max(0,value-90))

def counter(q,y,z,i,j):
    """Three mechanical drums. Only the crown of each shows through the mask."""
    z-=10.44
    profile=[(9.50,15.42,6.88,.68),(10.07,15.42,6.88,.68),
             (10.44,14.96,6.46,.47),(10.49,14.42,5.92,.35),
             (10.28,14.16,5.64,.26),(9.53,14.16,5.64,.26)]
    loops=[[(d,u,v) for u,v in rect(y,z,w,h,r)] for d,w,h,r in profile]
    q.join(loops,['black','bezel','rail','bezel','deep'],False)
    q.stripe(9.57,y,z,14.48,5.93,'black')
    for k,ch in enumerate(str(round(10*READINGS[j][i]))):
        u=y+4.68*(k-1)
        # Wear at the detent offsets the last reel by a fraction of a tooth.
        dz=(.16*i-.22-.07*j) if k==2 else .063*(j-k)
        start=len(q.v)
        xs=[-2.29,-2.16,2.16,2.29]
        for l in range(11):
            for x in xs:
                q.verts([(10.18,u+x,z+.56*(l-5))])
        for l in range(10):
            for n in range(3):
                p=start+l*4+n
                q.face((p,p+1,p+5,p+4),'wheel' if k<2 else 'reel',True)
        mark(q,10.23,u,z+dz,ch,3.94,'ink' if k==2 else 'scale',.167,curved=True)
        # Bend the print and the backing to the same 8.7 mm radius.
        for row in range(start,len(q.v)):
            d,yy,zz=q.v[row]
            v=(zz*1000-z)/8.7
            d-=.0087*(1.-cos(v))
            if abs(yy*1000-u)>2.175: d-=.000094
            q.v[row]=(d,yy,z*.001+.0087*sin(v))
    for s in SIDES:
        q.stripe(10.29,y+s*2.34,z,.219,5.56,'collar')
    q.tile(10.38,circle(y+1.77,z-2.11,.55,10),'pointer')


def graduations(q,y,z,i,j):
    ink=('pale','coolScale','pale','scale')[i]
    a=lambda value:dial_angle(value,j)
    arc(q,9.56,y,z,24.37,a(84),a(100),.72,'sector' if j else 'wash',18)
    arc(q,9.58,y,z,24.37,a(100),a(110),1.08,'redline',14)
    for v in range(111):
        large=v%10==0
        if (v<40 and v%5) or (40<=v<80 and v%2): continue
        length=4.05 if large else 2.6 if v%5==0 else 1.86 if v<80 else 1.3
        width=1.04 if large else .54 if v<80 else .42
        c,s=cos(a(v)),sin(a(v))
        r=23.95-.5*length
        q.stripe(9.61 if v<=100 else 9.63,y+r*s,z+r*c,width,length,
                 ink if v<=100 else 'guide',-a(v))
        if v%20==0:
            r=17.41 if v==0 else 14.46 if v==100 else 16.57
            # Leave a clear channel from 95 to the red line. On the HP
            # face the blade passes nearly horizontally through this sector.
            drop=(3.18 if j else 2.45) if v==100 else .0
            mark(q,9.61,y+r*s,z+r*c-drop,str(v),3.55,ink,.15,pitch=.763,sx=.91)
    # Limit bug pinned to the outer edge.
    v=100.7 if j else 101.2
    q.stripe(9.69,y+22*sin(a(v)),z+22*cos(a(v)),.91,5.34,'redline',-a(v))
    q.stripe(9.59,y,z+8.76,10.22,5.85,'wine')
    mark(q,9.61,y,z+8.76,'N'+str(j+1),3.83,ink,.14)
    mark(q,9.61,y+2.31,z-5.47,'RPM',2.11,'wash',.145)
    mark(q,9.61,y+10.17,z-10.29,'%',3.25,ink,.13)
    # Counter on the black field. Two faded cream digits and one reversed tenth.
    counter(q,y,z,i,j)
    for side in SIDES:
        zz=z+side*5.6
        q.disk(10.00,y-9.7,zz,.96,.64,'collar',10,.13)
        q.stripe(10.06,y-9.7,zz,1.54,.24,'black',RNG.uniform(-pi,pi))


def pointer(i,j,y,z):
    # A separate pivot so the vibration is confined to the fine blade.
    q=Part('N%d blade %d'%(j+1,i+1),(0,y,z))
    shape=[(-.61,-8.35),(.61,-8.35),(1.22,-6.55),(1.09,3.65),
           (.81,14.65),(.36,20.65),(0.,22.71),(-.36,20.65),(-.81,14.65),
           (-1.09,3.65),(-1.22,-6.55)]
    # Lozenge counterweight on the HP movement, squared heel on the LP one.
    if j:
        shape=[(-.64,-8.35),(.64,-8.35),(1.19,-6.3),(.91,6.2),
               (.92,15.8),(.33,21.),(0.,22.7),(-.33,21.),(-.92,15.8),
               (-.91,6.2),(-1.19,-6.3)]
    q.join([[(d-v*.034,scale*u,v) for u,v in shape] for d,scale in
            ((11.2,1.06),(11.54,1.06),(11.77,.93))],['rail','pointer'],True,False)
    q.block(12.19,0,-6.3,3.52,4.7,.97,'oxide',1.66 if j else .72,.37)
    q.stripe(12.23,0,-6.57,2.51,.64,'nick' if i==1 else 'bezel')
    q.disk(12.67,0,0,3.56,1.67,'black',28,.61)
    # Dished retaining nut, countersunk screw and a turn of bare metal.
    q.turned(0,0,[(12.47,2.99),(12.94,3.08),(13.33,2.81),(13.5,2.46),
                  (13.51,1.86),(13.13,1.54)],
             ['collar','silvered','rail','bezel','deep'],26,False)
    q.disk(13.71,0,0,1.59,1.31,'nick' if (i+j)%3 else 'steel',20,.58)
    q.stripe(13.74,0,0,2.43,.46,'black',.6*i-1.32*j)
    ob=q.commit()
    ob.rotation_euler.x=-dial_angle(READINGS[j][i],j)
    craft.sway(ob,'rotation_euler',0,radians((1.85,1.17,1.84,1.31)[i] if j else 1.04),
               (6.43,4.74,7.83,5.61)[i]+1.47*j,SEED%986+21*i+13*j)
    ob.animation_data.action.name=ob.name+' cruise'

def flange(q,y,z,index):
    # Drawn metal case in a shadow gasket. Keep alternating dull and cut edges.
    profile=[(5.8,28.91),(6.6,29.04),(7.6,28.65),(8.1,28.18),(8.4,27.82),
             (9.5,27.25),(13.85,27.28),(14.4,27.74),(15.62,27.68),
             (16.18,27.31),(16.6,26.79),(16.64,26.02),
             (16.39,25.89),(16.48,25.62),(16.35,25.26),(15.88,24.97),
             (15.19,24.8),(14.76,24.87),(11.16,24.94),(9.36,24.94)]
    metal='nick' if index==2 else 'rail' if index in (0,1,4,7) else 'bezel'
    rim=('steel','silvered','chrome','rail','bezel','alloy','rail','steel')[index]
    rows=['black','black','collar',metal,'oxide','oxide','collar',metal,'chrome',rim,
          metal,'deep','oxide','silvered','silvered','collar','deep','black','deep']
    q.turned(y,z,profile,rows,72,False)
    # Opposed spanner slots on the threaded retaining ring.
    slot=radians((42,-73,137,24,59,-134,-19,33)[index])
    for a in (slot,slot+pi):
        q.stripe(16.67,y+26.39*sin(a),z+26.39*cos(a),1.83,1.16,'deep',-a)
        q.stripe(16.69,y+26.39*sin(a)+.78*cos(a),z+26.39*cos(a)-.78*sin(a),
                 .32,1.1,'nick',-a)
    # Scraped local patches in the dark plating.
    if index in CHIPS:
        angle=radians({0:48,3:-114,5:68,6:-14}[index])
        # Flakes lift along the circular seam. Run a ragged margin round
        # each island with small bare interruptions of quite different sizes.
        rng=random.Random(SEED+260+index)
        for spot in range(11):
            phi=angle+rng.uniform(-.17,.15)
            u,v=sin(phi),cos(phi)
            r=rng.uniform(26.11,26.91)
            ty,tz=y+u*r,z+v*r
            w,h=rng.uniform(.65,2.47),rng.uniform(.24,.67)
            pts=[(w*cos(tau*k/9)*rng.uniform(.7,1.13),
                  h*sin(tau*k/9)*rng.uniform(.48,1.19)) for k in range(9)]
            for k,m in ((1.,'metalOxide'),(.71,rng.choice(('filed','nick','tin')))):
                q.tile(16.729-.054*k+.009*spot,[(ty+k*(v*a+u*b),tz+k*(-u*a+v*b))
                                         for a,b in pts],m)
        for k in range(3):
            a=angle+RNG.uniform(-.11,.11)
            b=a+RNG.uniform(.026,.14)
            arc(q,16.686+.016*k,y,z,RNG.uniform(26.07,26.64),a,b,RNG.uniform(.18,.52),
                RNG.choice(['alloy','nick','nick']),4)

def crystal(i,j,y,z):
    index=2*i+j
    q=Part('Crystal %d'%(index+1),(0,y,z))
    # A shallow crown with a rolled perimeter under the retaining ring.
    # Bring the slope to zero at the spindle to avoid a flat disc in the glass.
    rise=CROWNS[index]
    def depth(r):
        a=r/24.9
        return 15.27+rise*(1.-a*a)+ROLLS[index]*(1.-a**10)-.23*a**8-.6*a**20
    profile=[(14.23,25.22)]+[(depth(r),r) for r in
            (24.93,24.61,24.14,23.48,22.65,21.73,20.61,19.3,17.68,15.4,11.81,7.94,4.06,.57)]
    key='coated' if index in (0,3,5) else 'crown'
    if index in WIPES:
        key='buffed' if index==WIPES[0] else 'wiped'
    q.turned(y=0,z=0,profile=profile,m=key,n=72,caps=False)
    q.face(tuple(range(len(q.v)-72,len(q.v))),key,True)
    tilt,pan=radians(PITCH[index]),radians(YAW[index])
    q.v=[(d+tilt*v+pan*u,u,v) for d,u,v in q.v]
    if index not in WIPES:
        # A fingertip reaches deeper from the outer, pilot-facing side.
        phi=(.13,0.,-2.58,-1.82,0.,-.72,-.31,1.04)[index]
        for k,(_,u,v) in enumerate(q.v):
            b=atan2(u,v)
            halo=ease((1000*hypot(u,v)-11.4+1.75*cos(3*b+index))/11.5)
            q.levels[k]=halo*(.013+.158*((1.+cos(b-phi))*.5)**4)
    if index==2:
        # A broken wax-pencil reference on the outside of one crown.
        # Follow the rise and the pan of the cover, clear of the counter.
        radius=22.05
        angle=dial_angle(96.9,j)
        s,c=sin(angle),cos(angle)
        rng=random.Random(SEED+237)
        for a,b in (((-3.34,-1.04),(-.21,1.81)),((-.32,1.75),(2.78,-1.57))):
            for k in range(11):
                u=k/10.
                f=a[0]+(b[0]-a[0])*u
                r=radius+a[1]+(b[1]-a[1])*u+.13*sin(u*3.5)
                pts=[]
                for sign in SIDES:
                    rr=r+sign*rng.uniform(.21,.69)
                    yy=rr*s+f*c
                    zz=rr*c-f*s
                    pts.append((depth(hypot(yy,zz))+zz*tilt+yy*pan+.103,yy,zz))
                h=q.verts(pts)
                if k and rng.random()>.07: q.face((h-2,h,h+1,h-1),'wax')
    ob=q.commit()
    ob.visible_shadow=False

def dial_card(q,y,z,i,j):
    # Internal edge-lighting. A dark screen-printed card with a slight leak
    # near two internal bulbs. Per-point intensities leave the spindle dark.
    key=2*i+j
    theta=(.58,-.36,-.15,.64,.29,-.49,-.55,.43)[key]+.85
    gain=(1.05,.8,.94,.78,1.13,.92,.67,.86)[key]
    q.disk(9.21,y,z,25.37,3.6,'dial',68,.24)
    rings=[[(9.479,u,v) for u,v in circle(y,z,r,52)] for r in (25.2,23,21,18,13,8,4)]
    start=len(q.v)
    q.join(rings,'card',False,False)
    q.face(tuple(range(len(q.v)-52,len(q.v))),'card')
    for k in range(start,len(q.v)):
        d,u,v=q.v[k]
        u,v=u*1000-y,v*1000-z
        radius=hypot(u,v)/25.2
        diff=atan2(u,v)-theta
        pool=((1.+cos(diff))*.5)**4+.66*((1.-cos(diff))*.5)**6
        q.levels[k]=gain*(.0031+radius**2.2*(.0028+.016*pool))


def gauges():
    fresh={(0,-28.52,152.45):1,(1,28.52,98.1):2,(3,-28.52,152.45):3}
    for i,y in enumerate(ENGINES):
        q=Part('Engine plate %d'%(i+1))
        q.block(2.1,y,152.5,69,119.5,1.37,'deep',4.7,.35,3)
        body='replacement' if i==1 else 'enamel'
        q.block(6,y,152.5,68,118.5,4.2,body,4.4,.95,4)
        for dy in (-28.52,28.52):
            for zz in (98.1,152.45,206.74):
                screw(q,6,y+dy,zz,replacement=fresh.get((i,dy,zz),0))
        for j,z in enumerate(LEVELS):
            flange(q,y,z,2*i+j)
            dial_card(q,y,z,i,j)
            graduations(q,y,z,i,j)
            q.turned(y,z,[(9.44,4.36),(10.5,4.1),(10.9,3.46)],'collar',28)
            pointer(i,j,y,z)
            crystal(i,j,y,z)
        q.commit()

def keycap(q,d,y,z,w,h,a,k,label):
    """Snap-in legend behind a rolled collar. The individual plungers
    rest at slightly different depths in identical sockets."""
    first=len(q.v)
    tg=k>=8
    r=1.77 if tg else 1.41
    rim='nick' if k in (0,5,11) else 'bezel' if k in (3,6) else 'collar'
    rows=[]
    for inset,x in ((.5,-4.),(0.,-2.2),(0.,-.65),(.28,-.28),(.77,-.11),
                    (1.07,-.45),(1.23,-.39),(1.6,-.14),(2.14,-.05),(3.1,0.)):
        rows.append([(d+x,u,v) for u,v in rect(y,z,w-2*inset,h-2*inset,
                                              max(.56,r-.52*inset),3,a)])
    q.join(rows,['deep','oxide',rim,'button2','oxide','keycap','keycap','keycap','keycap'])
    for j in range(first,len(q.v)):
        row=(j-first)//len(rows[0])
        if row<5: continue
        _,u,v=q.v[j]
        mix=(.23,.41,.74,.94,1.)[row-5]
        t=(u*1000-y)/w
        q.levels[j]=mix*KEY_LIGHT[k]*(.99+.109*sin(4.74*k+4.65*t))
    if tg:
        mark(q,d+.083,y,z+5.89,label,5.27,'ink',.143)
        q.stripe(d+.064,y,z-.22,w-3.12,.61,'collar')
        mark(q,d+.083,y,z-6.05,'TGT',3.0,'ink',.137,pitch=.84)
    else:
        mark(q,d+.08,y,z,label,3.47,'ink',.152,a)
    # Slightly scored edges, including a replacement cover on LP 3.
    if k in (0,3,5,9):
        rng=random.Random(SEED+153+k)
        u=3.37 if tg else -12.04 if k in (0,5) else 9.24
        for _ in range(4):
            scar(q,d-.059,y+u+rng.uniform(-1.46,1.07),z+rng.uniform(-2.8,-.9),
                 rng.uniform(1.41,5.61),rng.uniform(.31,1.37),rng.uniform(.17,.48),
                 rng,'button')
    convex_pane(q,d+.126,y,z,w-2.28,h-2.28,.99,a,
                .66 if k==4 else 1.21+.38*sin(k*2.3),skirt=.72)
    # Tip the complete assembly including the type. Leave room to clear
    # the guides on both sides, even on the two slacker keys.
    angle=radians(KEY_RAKE[k])
    for i in range(first,len(q.v)):
        x,u,v=q.v[i]
        q.v[i]=(x-angle*(v-.001*z),u,v)

def selectors():
    q=Part('Pairs of selectors')
    for i,y in enumerate(ENGINES):
        q.block(5.62,y,79,67.94,29.7,4.85,'enamel',2.4,.64)
        q.block(7,y,79,40,28,2.32,'collar',2.2,.63,3)
        for side in SIDES:
            q.block(12.32,y+side*19.12,79,1.94,26.7,5.84,'oxide',.96,.55,2)
            q.block(12.54,y+side*19.15,79,.88,22.4,.87,'bezel',.34,.14,2)
        q.block(11.08,y,79.03,36.72,1.31,3.65,'rail',.58,.27)
        # Bent ends of the spring clip, straddling the separator.
        for side in SIDES:
            u=y+18.85*side
            q.block(12.98,u,79.13,3.15,5.17,2.47,'bezel',.79,.57,2)
            q.block(13.36,u,79.13,2.76,3.72,1.49,'nick' if i==1 else 'rail',.52,.43,1)
            q.stripe(13.42,u,79.15,1.86,.65,'deep')
        for s in SIDES: screw(q,5.62,y+s*28.44,78.87)
        for j in (0,1):
            v=72.34+13.42*j
            q.block(8.6,y,v,37.8,13.38,2.5,'black',1.3,.42)
            q.block(9.34,y,v,36.04,12.45,1.31,'bezel',1.85,.43,3)
            q.block(9.72,y,v,35.43,11.85,1.47,'deep',1.39,.29,3)
            fit=(2*i+j)
            d=(11.57,11.01,10.83,11.38,10.49,11.22,11.13,11.44)[fit]
            yaw=radians((.6,-.82,.19,.2,-.43,.26,-1.49,.3)[fit])
            yb=y+.22*sin(i*12.53+3.37*j)
            keycap(q,d+.47,yb,v,34.2,11.02,yaw,fit,('LP','HP')[j]+' '+str(i+1))
    q.commit()


# ---- Tape instruments, paired switches and annunciators -----------------------------
def reveal(q,y,z,w,h,d,r=2.4,m='bezel',floor=4.0,window=True):
    """Rolled outside of an instrument well, down to the card and back."""
    steps=[(d-4.,0),(d-1.1,0),(d-.27,.27),(d,.98),(d,1.73),(d-.55,2.5),
           (floor,2.84)]
    q.join([[(x,u,v) for u,v in rect(y,z,w-2*b,h-2*b,max(.48,r-b),4)]
            for x,b in steps],['collar',m,m,m,'collar','deep'],False)
    q.tile(floor+.015,rect(y,z,w-5.39,h-5.39,max(.60,r-2.6)),'dial')
    if window:
        convex_pane(q,d-1.18,y,z,w-4.78,h-4.78,max(.58,r-2.39),k=.71)

def moving_tape(part,head,engine,thermal):
    """Deform only the ribbon at its colour break and its crimped cursor.
    Pressure changes first. The temperature follows more slowly. The readout
    wanders at cruise, well under a graduation either side of its setting."""
    ob=part.commit()
    ob.shape_key_add(name=PREFIX+'Zero',from_mix=False)
    key=ob.shape_key_add(name=PREFIX+'Travel',from_mix=False)
    key.slider_min=-1.
    for v in head:
        key.data[v].co.z+=.001
    keys=ob.data.shape_keys
    keys.name=ob.name+' movement'
    rng=random.Random(SEED+397*engine+19*int(thermal))
    # Delayed response and independent dampers. Irrational periods keep
    # these movements from marching together, even as the camera rests.
    phase=(.48,2.34,3.26,5.82)[engine]
    f=-27+engine
    while f<235:
        t=f-(6 if thermal else 0)
        slow=.61*cos(t*(.093,.123,.088,.111)[engine]+phase)
        fine=.21*sin(.183*t+1.54*phase)
        key.value=(slow+fine)*(.74 if thermal else 1.)+rng.uniform(-.124,.124)
        key.keyframe_insert('value',frame=f)
        f+=rng.randint(7,12)
    act=keys.animation_data.action
    act.name=ob.name+' response'
    for pt in act.fcurves[0].keyframe_points:
        pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'


def temperature():
    q=Part('Twin tapes')
    mid=sum(TAPES)/N_TAPE
    q.block(2.4,mid,155.4,79.85,113,1.7,'black',5,.52)
    q.block(4.34,mid,155.4,78.7,112.3,2.75,'enamel',5,.93,4)
    for i,y in enumerate(TAPES):
        q.block(5.52,y,155.4,34.88,110.55,1.6,'rack',3,.48)
        for s in SIDES:
            for z in (104.22,206.4):
                inboard=z<120 and (i==0)==(s==1)
                screw(q,5.52,y+s*(2.85 if inboard else 12.84),z,1.83)
        reveal(q,y,155.18,31.23,93.45,10.08,3,'rail',6.1)
        for k in range(41):
            z=118.16+1.90*k
            major=k%5==0
            if k%10==0:
                mark(q,6.34,y,z,str(5+k//10),3.97,'pale',.144)
            for s in SIDES:
                q.stripe(6.23,y+s*(5.46 if major else 6.83),z,
                         5.4 if major else 2.48,.73 if major else .47,
                         ('guide' if k>32 else 'pale') if major else 'wash')
        q.stripe(6.36,y,198.,19.6,.47,'guide')
        for s in SIDES:
            u=y+s*9.63
            k=i*2+int(s==1)
            v=118.16+1.90*(TEMP_C[k]-500)/10
            q.stripe(6.28,u,156.26,2.33,78.29,'collar')
            tape=Part('TGT slider %d'%(k+1))
            tape.stripe(6.32,u,(v+117.26)/2,1.36,v-117.26,'button2')
            ps=[(u+s*1.36,v-1.86),(u+s*1.36,v+1.86),(u-s*1.74,v+1.86),
                (u-s*6.08,v),(u-s*1.74,v-1.86)]
            loop=ps if s>0 else ps[::-1]
            tape.join([[(d,b,c) for b,c in loop] for d in (6.29,7.49)],'pointer',True,False)
            tape.stripe(7.56,u-.07*s,v,.68,3.7,'wash')
            moving_tape(tape,[0,1,*range(4,len(tape.v))],k,True)
            mark(q,6.36,u-.81*s,114.54,str(1+k),3.10,'scale',.154)
    plate(q,6.62,mid,104.5,20.52,7.39,'TGT',text=3.53)
    q.commit()

def pushbank():
    q=Part('Temperature selection')
    y=sum(TAPES)/N_TAPE
    q.block(5.2,y,80.36,80.,35.28,4.32,'casing',3,.68)
    q.block(6.54,y,80.36,76.1,31.4,1.94,'black',2.5,.43)
    for i in range(N_ENGINE):
        u=y+(i-1.5)*18.32
        d=(11.21,10.78,10.83,10.25)[i]
        q.block(8.45,u,80.25,17.73,30.64,2.24,'bezel',1.62,.65)
        keycap(q,d+.67,u,80.25,14.57,27.03,0.,8+i,str(i+1))
    q.commit()

def annunciate(q,y,z,i):
    """A coloured bullseye lens retained in a threaded thimble."""
    on=i not in OLD_LENSES
    key=('faded' if i==7 else 'straw' if i in (2,4) else 'lit') if on else 'honey'
    metal='nick' if i in (1,7) else 'rail'
    q.turned(y,z,[(4,6.28),(5.3,6.31),(6.44,6.05),(6.8,5.37),(6.9,4.8),
                  (6.56,4.44),(5.64,4.32)],['black','collar',metal,'bezel','steel','deep'],32,False)
    q.turned(y,z,[(4.21,4.68),(6.42,4.54),(7.12,4.18),(7.76,3.41),
                  (7.66,3.08),(8.17,2.68),(8.41,1.93),(8.41,1.54)],
             ['amberRim','honey',key,'amberRim',key,key,'amberRim'],32,False)
    # Bull's-eye and lens shoulder are distinct even at 20 pixels wide.
    # A darker insert in the retired lamp, hot pool at the clear centre.
    q.turned(y,z,[(7.32,1.65),(8.42,1.64),(8.81,1.23),(8.93,.64)],
             ['honey',key,'wick' if on else 'wine'],24)
    for a in ((.51,1.42),(-2.79,-2.14)):
        arc(q,6.92,y,z,5.14,a[0],a[1],.42,'tin' if i in (1,3,7) else 'bezel',6)
    # Orient the casting flutes individually, as on screw-in caps.
    a=(.21,.07,-.77,.13,-.05,-.73,.17,-1.08)[i]
    for k in (-1,0,1):
        q.stripe(8.94-abs(k)*.11,y+.97*k*cos(a),z+.97*k*sin(a),.22,1.97,'amberRim',a)
    # The removal tool catches in these opposing indents.
    for s in SIDES:
        q.stripe(6.96,y+5.24*s*cos(a),z+5.24*s*sin(a),.94,1.22,'black',a)

def flow_window(q,y):
    """Twin panes with a central mullion and a low transverse bar,
    as seen in the starboard bank of the Toulouse photograph."""
    for s in SIDES:
        u=y+28*s
        reveal(q,u,128.11,55.27,91.,10.53,3.5,'rail',5.4,False)
        # The pressed windows roll under the folded lips. Sample the two
        # curvatures independently so the reflection of the hood lamp
        # crosses the top of the pane without kinks at the corners.
        ys=(-1.,-.977,-.93,-.86,-.77,-.63,-.44,-.20,0.,.20,.44,.63,.77,.86,.93,.977,1.)
        zs=(-1.,-.98,-.937,-.86,-.71,-.52,-.25,0.,.21,.42,.60,.72,
            .814,.876,.923,.958,.984,1.)
        for j,b in enumerate(zs):
            for k,a in enumerate(ys):
                t=u+25.24*a*(1.-.042*b**42)
                v=128.11+43.12*b
                edge=(1.-a**4)*(1.-b**(8 if s<0 else 6))
                d=8.34+edge*(2.24-.124*s*b+.111*a-.58*a*a-.22*b*b)
                p=q.verts([(d,t,v)])
                low=ease((109.-v)/21.)
                dust=.033+.092*(1.-edge)+.225*low
                q.levels[p]=dust*(.77+.23*sin(t*.237+v*.035))
                if j and k:
                    q.face((p-len(ys)-1,p-len(ys),p,p-1),'reader',True)
        q.block(8.24,u,128.11,1.17,86.,3.04,'oxide',.51,.32)
        q.block(8.49,u,128.11,.63,79.12,1.15,'band',.29,.18,1)
    # The folded frame lands on the outer bezels at both ends.
    q.block(11.18,y,128.11,3.72,91.16,2.73,'collar',1.32,.67)
    q.block(11.91,y,128.11,2.68,89.12,1.13,'band',1.24,.46)
    q.block(12.45,y,FLOW_RAIL,113.92,1.63,1.76,'band',.74,.48)
    for s in (-1,0,1):
        u=y+s*55.94
        q.disk(12.66,u,FLOW_RAIL,2.24 if not s else 1.96,2.52,'bezel',18,.5)
        q.disk(13.12,u,FLOW_RAIL,1.48,1.45,'nick',14,.41)
        q.stripe(13.17,u,FLOW_RAIL,2.26,.46,'deep',.38-1.56*s)

def flow_tape(q,u,v,i):
    # Folded channel around a two-colour tape. Its foot curves back into
    # the slot. The outer lip is higher than the inner one.
    for s in SIDES:
        y=u+2.41*s
        q.block(7.18+s*.21,y,127.18,1.14,72.61,2.03,'oxide',.52,.33,1)
        q.block(7.35+s*.21,y,127.18,.53,71.74,1.47,'band' if s==1 else 'bezel',.26,.23,1)
    key='oldRibbon' if i==1 else 'ribbon'
    stop=FLOW_ZERO+FLOW_PITCH*6
    q.block(6.38,u,127.38,3.86,73.76,1.15,'wheel',.5,.21,1)
    depth=6.95+(.12,-.06,.08,.14)[i]
    profile=[(5.6,FLOW_ZERO-2.),(6.12,FLOW_ZERO-1.77),
             (depth-.36,FLOW_ZERO-1.06),(depth,FLOW_ZERO+.06),
             (depth,v),(depth,stop),(depth-.32,stop+.82),(5.61,stop+1.34)]
    tape=Part('Flow slider %d'%(i+1))
    for j,(d,z) in enumerate(profile):
        row=tape.verts([(d-.36,u-1.73,z),(d-.04,u-1.42,z),(d,u+1.36,z),(d-.29,u+1.73,z)])
        if j==4: travel=range(row,row+4)
        if j:
            for k in range(3):
                m='black' if j>4 else key if k==1 else 'band'
                t=row+k
                tape.face((t-4,t-3,t+1,t),m,True)
    # Painted limit hatching seen on the exposed guide at the top.
    for j in range(3):
        z=stop-1.33-j*1.96
        q.stripe(depth+.06,u,z,3.48,1.06,'redline',.38)
    q.block(7.95,u,90.87,7.01,1.28,2.93,'band',.59,.29,1)
    q.block(8.09,u,90.87,4.18,.78,1.66,'oxide',.31,.16,1)
    for s in SIDES:
        q.disk(8.24,u+2.64*s,90.98,.5,.61,'nick',12,.23)
    # Edge of the return slot and the two stops under the tape.
    q.block(7.51,u,163.57,5.73,1.07,2.42,'bezel',.48,.29,1)
    for s in SIDES:
        q.stripe(7.64,u+s*1.82,163.71,1.88,.68,'band')
    start=len(tape.v)
    # A crimped metal cursor. Its tip extends over the graduation board.
    outline=[(-7.64,0.),(-3.73,-1.52),(3.69,-1.52),(4.21,-.99),
             (4.21,.99),(3.69,1.52),(-3.73,1.52)]
    d=(8.36,8.02,8.58,8.26)[i]
    tape.join([[(x,u+b*t,v+c*t) for b,c in outline]
            for x,t in ((7.16,1.),(d-.21,1.),(d,.91))],['collar','index'])
    for k in range(start,len(tape.v)):
        tape.levels[k]=(.155,.183,.144,.194)[i]
    tape.stripe(d+.04,u+1.66,v,1.48,2.73,'guide' if i!=3 else 'redline')
    tape.stripe(d+.05,u-3.12,v,4.92,.56,'oxide')
    tape.disk(d+.19,u+2.99,v,.47,.51,'rail',10,.16)
    moving_tape(tape,[*travel,*range(start,len(tape.v))],i,False)

def flow_meter(q,y,i):
    # The four scales share a zero. The change of colour belongs to the
    # tape, the cursor and its line to a carriage in front of it.
    # Individual numbered flags behind the clear shoulder. Set towards
    # the black part of the well, clear of the high stop and its hatching.
    ink=('ivoryFill','coolFill','repaint','ivoryFill')[i]
    q.block(7.01,y-.24,165.48,6.36,6.22,1.91,'oxide',.89,.32,2)
    start=len(q.v)
    mark(q,7.08,y-.24,165.48,str(i+1),3.71,ink,.174)
    for p in range(start,len(q.v)):
        q.levels[p]=(.136,.146,.116,.132)[i]
    q.block(6.05,y-3.76,126.99,12.06,75.26,.85,'dial',.81,.28)
    for k in range(31):
        z=FLOW_ZERO+k*FLOW_PITCH/5
        big=k%5==0
        start=len(q.v)
        q.stripe(6.16,y+(-.88 if big else -.04),z,4.54 if big else 2.79,
                 .73 if big else .47,ink)
        if big: mark(q,6.18,y-6.2,z,str(k//5),3.89,ink,.145)
        strength=(.098,.111,.088,.122)[i]*(1. if big else .66)
        for p in range(start,len(q.v)):
            t=(q.v[p][2]*1000.-FLOW_ZERO)/(6.*FLOW_PITCH)
            q.levels[p]=strength*(.58+.48*t**2+.36*(1.-t)**4)
    flow_tape(q,y+5.13,FLOW_ZERO+FLOW_PITCH*FLOW[i],i)

def trim_scale():
    q=Part('Trim indicator')
    y=247.
    q.block(4,y,134.7,38.96,133.5,3.23,'black',3,.64)
    q.block(6,y,134.7,37.2,132.1,3.33,'casing',3,.84)
    reveal(q,y,134.53,24.25,100.3,10.91,3.38,'rail',6.5)
    plate(q,6.98,y,192.5,27.6,9.8,'TRIM',text=3.6)
    for k in range(-16,17):
        z=134.+2.64*k
        big=k%4==0
        q.stripe(6.61,y-3.9,z,6.43 if big else 3.97,.81 if big else .53,'pale')
        if big: mark(q,6.69,y+4.74,z,str(abs(k)//4),4.13,'pale',.158)
    q.stripe(7.7,y,138.01,18.07,1.9,'pointer')
    q.stripe(7.74,y,138.01,12.65,.47,'guide')
    q.disk(8.54,y,76.41,5.15,3.5,'black',20,.41)
    q.disk(12,y,76.41,4,4.4,'bakelite',16,.71)
    q.stripe(12.1,y,76.41,5.,1.,'pale',-.31)
    q.commit()

def indicators():
    temperature()
    pushbank()
    trim_scale()
    q=Part('Flow bank')
    y=sum(COLUMNS)/len(COLUMNS)
    q.block(3.,y,134.82,130.74,141.2,2.14,'deep',5,.65)
    q.block(4.46,y,134.82,129.7,140.,2.37,'enamel',4.13,.82,4)
    for s in SIDES:
        for z in (70.21,198.45):
            screw(q,4.46,y+s*58.42,z,2.28,replacement=4 if s>0 and z<85 else 0)
    plate(q,5.43,y,197.13,80.37,9.36,'FUEL FLOW  T/H',a=.026,text=3.82)
    flow_window(q,y)
    for i,u in enumerate(COLUMNS):
        flow_meter(q,u,i)
        for j,z in enumerate(LENS_ROWS):
            annunciate(q,u,z,i+N_COLUMN*j)
    q.commit()

def build():
    global COLL
    COLL=bpy.data.collections.new('PANEL')
    bpy.context.scene.collection.children.link(COLL)
    RNG.seed(SEED)
    SCREWS.clear()
    finishes()
    enamel_texture()
    casing()
    for s in (-1,0,1): hood(s)
    for s in SIDES:
        upper_rail(s)
        lamp_feed(s)
    centre_welt()
    lighting()
    controls()
    gauges()
    selectors()
    indicators()
    handling()
    service_wear()
