"""Eagle panels 1 & 2.  Bench dimensions are mm: x right, z up, d proud
toward the crew (local -Y). Scene frames I throughout, remapped by base.clock.

Round two: the S5 warning is in Bench.annunciators and warning. Film time,
set points and lamp powers are here at the head. Bench.panel fits and dresses
a shared section without touching the other cabin packages. The electronic
registers use stepped visibility. The gimbals are rigid. The two moving
bands are screen-printed meshes rolled around the idlers by rolling_band.
Keep the aperture trims in fit_brace / ball_aperture when changing gauge depth.
Do not re-zero the movement on shot changes.
"""
import math, random
from math import pi, tau, radians, sin, cos
import bpy
from mathutils import Vector
import base
import shared as sh

SEED = 91516
PANEL_COUNT = 2
GAUGES_PER_PANEL = 3
TILES_ACROSS, TILES_DOWN = 4, 5
FASTENERS_PER_EDGE = 3
RIVET_ROWS = 10
RETAINING_GRAINS = 37
FLAG_COLUMNS = 4
PDI = 33*60+5.2
TILE_POWER = 1.90
EL_POWER = .12
DIGIT_POWER = .29
# Columns in the commander's bank; blank caps have no legend.
ANNUNCIATORS = (
    ('', 'ASC PRESS','DES REG','DES QTY',''),
    ('CES AC','CES DC','AGS','LGC','ISS'),
    ('RCS TCA','RCS A REG','RCS B REG','DC BUS',''),
    ('CABIN','SUIT/FAN','','',''))
# LOOK 26 and 27 only resolve the arrangement of the pilot's stations.
# Secondary headings, switch states and readings on this side are estimates.
SERVICE_METERS=(
    (-146,'VOLTS',0,40,10,(28.5,)),
    (-98,'AMPS',0,100,20,(47,53)),
    (-52,'QTY',0,100,20,(66,58)),
    (9,'PRESS',0,300,50,(192,185)),
    (57,'TEMP',40,100,10,(71,67)),
    (129,'O2',0,100,20,(68,)))
PILOT_BANK = (
    ('ASC He REG','ASC REG','DES He REG','DES REG',''),
    ('RCS A','RCS B','RCS REG','BATTERY',''),
    ('GLYCOL','WATER QTY','O2 QTY','CO2',''),
    ('CABIN','SUIT FAN','DC BUS','',''))
# Estimates for the selected pair, tied to the eight and five percent calls.
# The two column drivers and tank 2 low-level switch are independent.
FUEL = [(1,41),(19,40),(54,33),(89,18),(142,14),(212,13),(258,11),
        (388,10),(459,9),(554,8),(571,7),(597,6),(625,5),(719,4),(815,3)]
OX = [(1,43),(19,42),(54,35),(89,20),(142,15),(212,14),(258,12),
      (388,11),(459,10),(544,9),(558,8),(583,7),(606,6),(655,5),(741,4),(831,3)]


def stepped(owner):
    for fc in owner.animation_data.action.fcurves:
        for key in fc.keyframe_points:
            key.interpolation='CONSTANT'
    base.clock(owner)


def sample_flight():
    """Use the same integer samples and shutter handles as BASE_ATTITUDE.
    Angular rates use elapsed flight time through the editorial time jumps.
    Each entry holds I, telemetry, then roll / yaw / pitch in degrees/sec.
    """
    samples={f:base.telemetry(f) for f in range(-2,base.SPLICE+4)}
    for f in range(base.SPLICE+2):
        left,right=samples[f-2],samples[f+2]
        seconds=max(.01,right[-1]-left[-1])
        yield f,samples[f],tuple((right[a]-left[a])/seconds for a in (4,5,3))


def pos(x,z,d):
    return (x*.001,-d*.001,z*.001)


def mm(v):
    return (1000*v[0],1000*v[2],-1000*v[1])


def rounded(x,z,w,h,r,n=5):
    return [(x+(w*.5-r)*u+r*cos(a),z+(h*.5-r)*v+r*sin(a))
            for j,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for i in range(n+1) for a in [(j+i/n)*pi*.5]]


def emission(k,name,color,power,basecolor,rough=.42):
    m=sh._emit(k,name,color,power,basecolor,rough)
    m.name='PANEL_EMIT_'+name
    m.cycles.emission_sampling='NONE'
    return m


def glass(k,name,cold=.0):
    """Coated optical flat. Fresnel return from the cabin, plus a little
    wide-angle scatter in the uneven bluish AR layer. No emission or image."""
    m=k.mat(name,'343C47')
    nt=m.node_tree
    n,link=nt.nodes.new,nt.links.new
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    def node(typ,x,y):
        a=n(typ)
        a.location=(x,y)
        return a
    def scalar(op,a,b,x,y):
        nd=node('ShaderNodeMath',x,y)
        nd.operation=op
        link(a,nd.inputs[0])
        if hasattr(b,'node'):link(b,nd.inputs[1])
        elif b!=None:nd.inputs[1].default_value=b
        return nd.outputs[0]
    uv=node('ShaderNodeTexCoord',-1970,200)
    noise=node('ShaderNodeTexNoise',-1750,140)
    noise.inputs['Scale'].default_value=19.6
    noise.inputs['Detail'].default_value=3.8
    noise.inputs['Roughness'].default_value=.62
    link(uv.outputs['Object'],noise.inputs['Vector'])
    fog=node('ShaderNodeValToRGB',-1480,200)
    rr=fog.color_ramp
    rr.interpolation='EASE'
    rr.elements[0].position=.315
    rr.elements[1].position=.739
    rr.elements[0].color=(.009,.009,.009,1)
    rr.elements[1].color=(.113,.113,.113,1)
    link(noise.outputs[0],fog.inputs[0])
    split=node('ShaderNodeSeparateXYZ',-1640,-310)
    link(uv.outputs['Generated'],split.inputs[0])
    px=scalar('SUBTRACT',split.outputs['X'],.5,-1400,-240)
    py=scalar('SUBTRACT',split.outputs['Z'],.5,-1400,-460)
    px=scalar('MULTIPLY',px,px,-1200,-240)
    py=scalar('MULTIPLY',py,py,-1200,-460)
    edge=scalar('ADD',px,py,-1010,-340)
    # The long and short wavelengths separate most on the applied film
    # near the edge. A local facing response keeps the highlight mobile.
    mask=scalar('MULTIPLY',edge,.17*cold,-812,-310)
    haze=scalar('ADD',mask,fog.outputs[0],-621,-215)
    if cold>.16:
        # Wiped optical coat. Slight swath of unequal coating thickness,
        # picked out by the diffuse window return. Never self-illuminated.
        uvw=node('ShaderNodeVectorMath',-1656,-835)
        uvw.operation='MULTIPLY'
        uvw.inputs[1].default_value=(1.47,.76,5.53)
        link(uv.outputs['Generated'],uvw.inputs[0])
        wash=node('ShaderNodeTexNoise',-1408,-829)
        wash.inputs['Scale'].default_value=1.27
        wash.inputs['Detail'].default_value=3.1
        wash.inputs['Roughness'].default_value=.49
        link(uvw.outputs[0],wash.inputs[0])
        w=node('ShaderNodeMapRange',-1077,-774)
        w.inputs[1].default_value=.367
        w.inputs[2].default_value=.731
        w.inputs[3].default_value=.64
        w.inputs[4].default_value=1.86
        link(wash.outputs[0],w.inputs[0])
        haze=scalar('MULTIPLY',haze,w.outputs[0],-551,-636)
    coat=node('ShaderNodeFresnel',-570,626)
    coat.inputs[0].default_value=1.47+.125*cold
    pane=node('ShaderNodeBsdfTransparent',-340,434)
    pane.inputs['Color'].default_value=(.962-.081*cold,.974-.05*cold,.97-.029*cold,1)
    gloss=node('ShaderNodeBsdfAnisotropic',-345,202)
    gloss.inputs['Color'].default_value=(.39,.77,1,1)
    link(fog.outputs[0],gloss.inputs['Roughness'])
    scatter=node('ShaderNodeBsdfDiffuse',-299,-142)
    scatter.inputs[0].default_value=(.036,.095+.011*cold,.13+.105*cold,1)
    scatter.inputs['Roughness'].default_value=.51
    if cold>=.9:
        # At a glancing angle a blue return from the anti-reflection stack
        # becomes visible on these thicker covers. It follows the convex
        # surface under the same cabin light as the rest of the instruments.
        spherical=cold>1.15
        oblique=node('ShaderNodeLayerWeight',-1048,-1110)
        oblique.inputs[0].default_value=.5
        angle=node('ShaderNodeMapRange',-820,-1130)
        angle.interpolation_type='SMOOTHERSTEP'
        angle.inputs[1].default_value=.033
        angle.inputs[2].default_value=.187
        angle.inputs[3].default_value=0
        angle.inputs[4].default_value=.178 if spherical else .076
        link(oblique.outputs['Facing'],angle.inputs[0])
        haze=scalar('ADD',haze,angle.outputs[0],-286,-668)
        if spherical:
            scatter.inputs[0].default_value=(.061,.155,.487,1)
        else:
            scatter.inputs[0].default_value=(.04,.119,.286,1)
    if name=='Readout filter':
        # Cyan bloom of the overhead return in the curved edge of a smoked
        # cover. Scattered as the surface turns away from the axis, under the
        # actual cabin floods. Use the surface angle, not a painted reflection.
        oblique=node('ShaderNodeLayerWeight',-1430,-1160)
        a=node('ShaderNodeMapRange',-1180,-1140)
        a.interpolation_type='SMOOTHERSTEP'
        a.inputs[1].default_value=.043
        a.inputs[2].default_value=.178
        a.inputs[3].default_value=.025
        a.inputs[4].default_value=.204
        link(oblique.outputs['Facing'],a.inputs[0])
        # Buffing stops at the two ends underneath the spring clips.
        end=scalar('MULTIPLY',px,1.92,-870,-1120)
        rim=scalar('MULTIPLY',py,2.84,-870,-1340)
        ends=scalar('ADD',end,rim,-694,-1220)
        swept=scalar('ADD',ends,.28,-505,-1230)
        fringe=scalar('MULTIPLY',swept,a.outputs[0],-303,-1210)
        haze=scalar('ADD',haze,fringe,-89,-1120)
        scatter.inputs[0].default_value=(.069,.206,.341,1)
        coat.inputs[0].default_value=1.595
        # Fine, slightly streaked return, brighter at the turned lip.
        sheen=scalar('MULTIPLY',fog.outputs[0],1.42,-790,142)
        sheen=scalar('ADD',sheen,.074,-563,145)
        link(sheen,gloss.inputs['Roughness'])
    mix=node('ShaderNodeMixShader',-49,415)
    link(coat.outputs[0],mix.inputs[0])
    link(pane.outputs[0],mix.inputs[1])
    link(gloss.outputs[0],mix.inputs[2])
    milk=node('ShaderNodeMixShader',174,393)
    link(haze,milk.inputs[0])
    link(mix.outputs[0],milk.inputs[1])
    link(scatter.outputs[0],milk.inputs[2])
    out=nt.nodes['Material Output']
    out.location=(389,390)
    link(milk.outputs[0],out.inputs[0])
    return m


def moulded_cap(m):
    """The frosted core extends almost to the rounded, smoked edge. The
    short path in the centre looks a little lighter under the panel flood."""
    tree=m.node_tree
    new,link=tree.nodes.new,tree.links.new
    p=tree.nodes['Principled BSDF']
    p.inputs['Coat Weight'].default_value=.31
    p.inputs['Coat Roughness'].default_value=.23
    uv=new('ShaderNodeTexCoord')
    uv.location=(-1524,-520)
    cd=new('ShaderNodeVectorMath')
    cd.operation='SUBTRACT'
    cd.inputs[1].default_value=(.5,0,.5)
    cd.location=(-1290,-520)
    link(uv.outputs['Generated'],cd.inputs[0])
    absolute=new('ShaderNodeVectorMath')
    absolute.operation='ABSOLUTE'
    absolute.location=(-1069,-520)
    link(cd.outputs[0],absolute.inputs[0])
    xyz=new('ShaderNodeSeparateXYZ')
    xyz.location=(-845,-520)
    link(absolute.outputs[0],xyz.inputs[0])
    edge=new('ShaderNodeMath')
    edge.operation='SMOOTH_MAX'
    edge.inputs[2].default_value=.221
    edge.location=(-606,-520)
    link(xyz.outputs['X'],edge.inputs[0])
    link(xyz.outputs['Z'],edge.inputs[1])
    ramp=new('ShaderNodeValToRGB')
    ramp.location=(-376,-530)
    rgb=p.inputs['Base Color'].default_value[:3]
    for i,(at,v) in enumerate([(.206,1.08),(.517,.544)]):
        r=ramp.color_ramp.elements[i]
        r.position=at
        r.color=tuple(c*v for c in rgb)+(1,)
    link(edge.outputs[0],ramp.inputs[0])
    # Buffed acrylic: a few millimetres either end darken where the
    # sleeve is seated. Offset the faint rub for each lens.
    tex=new('ShaderNodeTexNoise')
    tex.location=(-820,-925)
    tex.inputs['Scale'].default_value=3.5
    tex.inputs['Detail'].default_value=2.78
    variation=new('ShaderNodeObjectInfo')
    variation.location=(-1330,-944)
    shift=new('ShaderNodeVectorMath')
    shift.location=(-1090,-916)
    shift.operation='ADD'
    link(variation.outputs['Random'],shift.inputs[1])
    link(uv.outputs['Generated'],shift.inputs[0])
    link(shift.outputs[0],tex.inputs['Vector'])
    scuff=new('ShaderNodeMapRange')
    scuff.location=(-556,-855)
    for idx,value in enumerate((.24,.743,.159,.291),1):
        scuff.inputs[idx].default_value=value
    link(tex.outputs[0],scuff.inputs[0])
    link(scuff.outputs[0],p.inputs['Coat Roughness'])
    speck=new('ShaderNodeMath')
    speck.location=(-365,-890)
    speck.operation='ADD'
    speck.inputs[1].default_value=.78
    link(scuff.outputs[0],speck.inputs[0])
    mul=new('ShaderNodeVectorMath')
    mul.operation='SCALE'
    mul.location=(-113,-667)
    link(ramp.outputs[0],mul.inputs[0])
    link(speck.outputs[0],mul.inputs['Scale'])
    link(mul.outputs[0],p.inputs['Base Color'])


def finish_materials(bench):
    """Factory-fresh powder coat, early wear. Gloss broken at two scales:
    peen/grain, then the faint broad wipes left in cleaning the plates."""
    import craft
    for acrylic in bench.blank:
        moulded_cap(acrylic)
    for j,(m,col,hue,value,rough,scale,metal) in enumerate([
        (bench.face,'757D80',.014,.139,.17,22,.18),
        (bench.gray,'626C73',.011,.151,.21,33,.16),
        (bench.off,'21242A',.008,.13,.15,41,.09),
        (bench.case,'515C64',.009,.114,.14,61,.23),
        (bench.lip,'A5AAA8',.014,.138,.18,117,.52),
        (bench.ferrule,'879293',.01,.15,.125,91,.46),
        (bench.dull,'797A73',.009,.178,.12,78,.44),
        (bench.chrome,'B3B6B0',.016,.159,.14,62,.68),
        (bench.ivory,'C1C2AC',.007,.088,.17,57,.09),
        (bench.satin,'AFB3A5',.011,.124,.15,65,.43),
        (bench.brown,'89503B',.009,.126,.16,43,.11),
        (bench.black,'191C20',.008,.09,.13,47,.06),
        (bench.dial,'10161B',.022,.12,.11,88,.09),
        (bench.silk,'8A9694',.011,.186,.16,32,.08)]):
        bs=craft.principled(m)
        bs.inputs['Base Color'].default_value=sh._rgba(col)
        bs.inputs['Metallic'].default_value=metal
        craft.vary(m,hue=hue,value=value,rough=rough,scale=scale,seed=SEED%31+j)
        if m in (bench.chrome,bench.lip,bench.ferrule,bench.gray,bench.face,bench.dull):
            for nd in m.node_tree.nodes:
                if nd.type=='TEX_COORD':
                    nd.object=bench.root
    # Scatter drops at the broad flat strips of silk screen, with slight
    # phosphor variations in the old EL printing under the lenses.
    for m,color,factor in [(bench.pale,'D4E0DA',.64),(bench.rule,'CCD5CF',.49),
                           (bench.el,'D7DED7',.67),(bench.silk,'CAD2BE',.33),
                           (bench.green,sh.PHOSPHOR,.78),(bench.timer,'BFE7AC',.69)]:
        tree=m.node_tree
        new=tree.nodes.new
        link=tree.links.new
        tc=new('ShaderNodeTexCoord')
        tc.location=(-1180,-520)
        noise=new('ShaderNodeTexNoise')
        noise.location=(-930,-520)
        noise.inputs['Scale'].default_value=271 if m!=bench.silk else 53
        noise.inputs['Roughness'].default_value=.62
        noise.inputs['Detail'].default_value=2.5
        link(tc.outputs['Object'],noise.inputs['Vector'])
        tint=new('ShaderNodeValToRGB')
        tint.location=(-632,-514)
        ramp=tint.color_ramp
        for i,q in enumerate([factor,1.11]):
            ramp.elements[i].position=(.256,.731)[i]
            ramp.elements[i].color=tuple(v*q for v in sh._rgba(color)[:3])+(1,)
        link(noise.outputs[0],tint.inputs[0])
        link(tint.outputs[0],craft.principled(m).inputs['Emission Color'])


def wiped_paint(mat,origin):
    """Wiped across, grain still visible beneath the occasional dull patch.
    Carry the wipe direction across seams using the panel carrier as datum."""
    tree=mat.node_tree
    link=tree.links.new
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    p=tree.nodes['Principled BSDF']
    tc=node('TexCoord',-1600,-1160)
    tc.object=origin
    drag=node('VectorMath',-1360,-1160)
    drag.operation='MULTIPLY'
    drag.inputs[1].default_value=(1.4,.9,6.4)
    link(tc.outputs['Object'],drag.inputs[0])
    smear=node('TexNoise',-1090,-1160)
    smear.inputs['Scale'].default_value=17
    smear.inputs['Detail'].default_value=3.7
    smear.inputs['Distortion'].default_value=.236
    link(drag.outputs[0],smear.inputs[0])
    level=node('MapRange',-881,-1190)
    level.interpolation_type='SMOOTHERSTEP'
    for i,v in enumerate((.286,.766,0,1),1):
        level.inputs[i].default_value=v
    link(smear.outputs[0],level.inputs[0])
    for i,(label,low,high) in enumerate((('Roughness',.868,1.116),('Base Color',.941,1.047))):
        inp=p.inputs[label]
        baseval=inp.links[0].from_socket
        factor=node('Math',-590,-1040-217*i)
        factor.operation='MULTIPLY_ADD'
        link(level.outputs[0],factor.inputs[0])
        factor.inputs[1].default_value=high-low
        factor.inputs[2].default_value=low
        if i:
            mod=node('VectorMath',-372,-1260)
            mod.operation='SCALE'
            link(factor.outputs[0],mod.inputs['Scale'])
        else:
            mod=node('Math',-368,-1040)
            mod.operation='MULTIPLY'
            link(factor.outputs[0],mod.inputs[1])
        link(baseval,mod.inputs[0])
        link(mod.outputs[0],inp)


def warning(mat):
    """A diffusing filter and two little tungsten hot spots under the cap."""
    nt=mat.node_tree
    n,link=nt.nodes.new,nt.links.new
    p=nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=sh._rgba('575353')
    moulded_cap(mat)
    for node in nt.nodes:
        if node!=p and node.type!='OUTPUT_MATERIAL':
            node.location.y-=880
    p.inputs['Roughness'].default_value=.32
    p.inputs['Specular IOR Level'].default_value=.28
    uv=n('ShaderNodeTexCoord')
    uv.location=(-1200,210)
    coord=n('ShaderNodeVectorMath')
    coord.operation='MULTIPLY'
    coord.inputs[1].default_value=(1.2,0,.88)
    coord.location=(-990,200)
    link(uv.outputs['Generated'],coord.inputs[0])
    pair=[]
    for i,x in enumerate((.309,.894)):
        dis=n('ShaderNodeVectorMath')
        dis.operation='DISTANCE'
        dis.inputs[1].default_value=(x,0,.48 if i else .41)
        dis.location=(-790,260-235*i)
        link(coord.outputs[0],dis.inputs[0])
        pair.append(dis)
    near=n('ShaderNodeMath')
    near.operation='SMOOTH_MIN'
    near.inputs[2].default_value=.248
    near.location=(-580,200)
    for i,nd in enumerate(pair):
        link(nd.outputs[1],near.inputs[i])
    tint=n('ShaderNodeValToRGB')
    tint.location=(-400,185)
    ramp=tint.color_ramp
    ramp.interpolation='EASE'
    ramp.elements[0].color=(.587,.005,.0007,1)
    ramp.elements[1].color=(.081,.0003,.0001,1)
    ramp.elements[1].position=.569
    ramp.elements.new(.29).color=(.377,.00065,.00009,1)
    link(near.outputs[0],tint.inputs[0])
    # Frosted underside of the moulded lamp cap.
    co=n('ShaderNodeTexCoord')
    co.location=(-1340,-480)
    noise=n('ShaderNodeTexNoise')
    noise.location=(-1110,-486)
    noise.inputs['Scale'].default_value=1023
    noise.inputs['Detail'].default_value=3.26
    noise.inputs['Roughness'].default_value=.566
    link(co.outputs['Object'],noise.inputs[0])
    frost=n('ShaderNodeMapRange')
    frost.location=(-811,-562)
    frost.inputs[1].default_value=.225
    frost.inputs[2].default_value=.78
    frost.inputs[3].default_value=.749
    frost.inputs[4].default_value=1.09
    link(noise.outputs[0],frost.inputs[0])
    diff=n('ShaderNodeVectorMath')
    diff.operation='SCALE'
    diff.location=(-97,-183)
    link(tint.outputs[0],diff.inputs[0])
    link(frost.outputs[0],diff.inputs['Scale'])
    link(diff.outputs[0],p.inputs['Emission Color'])
    p.inputs['Coat Weight'].default_value=.22
    p.inputs['Coat Roughness'].default_value=.119

    s=p.inputs['Emission Strength']
    # Let the filament settle over the first few frames. The caution stays on.
    for f,v in [(1,0),(base.DES_QTY-1,0),(base.DES_QTY,TILE_POWER*.93),
                (base.DES_QTY+1,TILE_POWER*1.046),(base.DES_QTY+3,TILE_POWER)]:
        s.default_value=v
        s.keyframe_insert('default_value',frame=f)
    stepped(nt)


# Measured calls in ft/s. The time between calls is shortened in TRACK.
# Use these values for the servo, not differences of rounded altitudes.
CALLS = [
#    I   down   fwd   across   engine %
 (0,   117,   1894,   -13,   100),
 (19,  116,   1853,   -13,   100),
 (53,   97,   1482,   -11,   100),
 (55,   97,   1468,   -11,    58),
 (73,  137,    961,    -7,    54),
 (89,  125,    526,    -5,    46),
 (99,  121,    500,    -5,    45),
 (114,  98.2,  409,    -3.1,  42),
 (142,  75,    267,    -1.8,  40),
 (212,  56,    184,    -2.4,  37),
 (258,  26.7,   85,    -2.9,  35),
 (282,  23,     82,    -3.1,  34),
 (370,  19,     74,    -2.5,  34),
 (423,  11.8,   59,    -1.1,  32),
 (459,   9,     58,    -2.2,  31.5),
 (483,   4,     56,    -2.1,  29),
 (528,   3.5,   47,    -1.8,  28.7),
 (558,   3.2,   28,    -1.4,  29.2),
 (571,   2.5,   19,    -1.2,  27.9),
 (582,   3.5,   13,    -1.1,  27.1),
 (599,   4.5,   10.8,  -.65,  26.9),
 (616,   6.5,    9.4,  -.48,  27.3),
 (625,   6.3,    9,    -.41,  28.6),
 (652,   4.9,    9,    -.29,  28.3),
 (669,   3.5,    9,    -.24,  28.8),
 (702,    .5,    6,     .24,  27.9),
 (755,   2.5,    5.2,   .31,  26.4),
 (777,   2.5,    4.8,   .64,  27.6),
 (802,    .5,    4,     .81,  27.1),
 (844,    .66,   3.3,   .30,  25.8)]
# Nonlinear mechanical scales. Magnified in the landing region.
ALT_SCALE=((0,0),(500,310),(1000,460),(2000,540),(10000,740),(30000,940),(50000,1040))
RATE_SCALE=((0,0),(15,84),(30,126),(60,168),(160,238))
REEL_RADIUS=8.0
BEND_START=42.5

def tape_length(scale,x):
    for (a,u),(b,v) in zip(scale,scale[1:]):
        if abs(x)<=b: break
    return math.copysign(u+(v-u)*(abs(x)-a)/(b-a),x)


# Simple stroked numerals for the narrow silk screened scales. Points are
# centreline coordinates on a 6 by 10 unit drawing, top row 10.
FONT={
'0': (((3,10),(4.8,9.6),(5.8,8),(5.8,2),(4.8,.4),(3,0),(1.2,.4),(.2,2),(.2,8),(1.2,9.6),(3,10)),),
'1': (((.8,7.8),(3.2,10),(3.2,0)),),
'2': (((.2,7.7),(.8,9),(2,9.9),(4.2,9.9),(5.7,8.6),(5.8,7),(5.1,5.8),(.2,.1),(5.9,.1)),),
'3': (((0,9.9),(5.7,9.9),(2.5,5.8),(4.6,5.6),(5.9,4.3),(5.9,2),(4.4,.25),(2.4,0),(.8,.7),(.1,1.9)),),
'4': (((4.6,0),(4.6,10),(0,3.2),(6.2,3.2)),),
'5': (((5.8,9.8),(.8,9.8),(.4,5.3),(1.9,6.1),(4.2,6.1),(5.8,4.8),(5.8,1.9),(4.4,.3),(2.2,0),(.7,.8),(.2,1.7)),),
'6': (((5.6,8.6),(4.4,9.8),(2.1,9.9),(.9,9),(.2,7),(.2,2),(1.7,.3),(3.8,0),(5.7,1.4),(5.8,4.1),(4.1,5.8),(1.9,5.7),(.2,4)),),
'7': (((.1,9.9),(5.9,9.9),(1.9,0)),),
'8': (((2,5.3),(.5,6.8),(.5,8.5),(2,10),(4.1,10),(5.6,8.4),(5.6,6.7),(4,5.3),(2,5.3),(.1,3.9),(.1,1.7),(1.8,0),(4.2,0),(5.9,1.7),(5.9,3.9),(4,5.3)),),
'9': (((.6,1.1),(2,0),(4.3,.1),(5.7,2.1),(5.7,8),(4.2,9.8),(2.2,10),(.2,8.5),(.2,5.9),(2,4.5),(4.2,4.6),(5.7,6)),),
'F': (((.4,0),(.4,10),(5.9,10)),((.4,5.5),(5,5.5))),
'T': (((0,10),(6,10)),((3,10),(3,0))),
'P': (((.3,0),(.3,10),(4.3,10),(5.8,8.5),(5.8,6.4),(4,4.9),(.3,4.9)),),
'S': (((5.8,8.7),(4.3,10),(1.8,10),(.1,8.5),(.1,6.8),(1,5.8),(4.8,4.5),(6,3.4),(6,1.6),(4.4,0),(1.7,0),(0,1.4)),),
',': (((3,.6),(2.15,-1.7)),), '-':(((.4,5),(5.6,5)),)
}


class Ink:
    """Flat cut metal or paint. Batch the many little marks per instrument."""
    def __init__(self):
        self.v=[]; self.f=[]; self.materials=[]; self.idx=[]

    def patch(self,pts,d,mat):
        if mat not in self.materials:self.materials.append(mat)
        self.idx.append(self.materials.index(mat))
        self.f.append(tuple(range(len(self.v),len(self.v)+len(pts))))
        self.v.extend(pos(x,z,d) for x,z in pts)

    def rect(self,x,z,w,h,d,mat):
        self.patch([(x+s*w/2,z+t*h/2) for s,t in ((-1,-1),(1,-1),(1,1),(-1,1))],d,mat)

    def stroke(self,pts,t,d,mat):
        # Connect with mitered joins. The finish is continuous over the bends.
        ends=[]
        for a,b in zip(pts,pts[1:]):
            dx,dz=b[0]-a[0],b[1]-a[1]
            r=t*.5/max(.001,math.hypot(dx,dz))
            ends.append((dz*r,-dx*r))
        for i,(x,z) in enumerate(pts):
            a,b=ends[max(0,i-1)],ends[min(i,len(ends)-1)]
            if pts[0]==pts[-1] and i in [0,len(pts)-1]:
                a,b=ends[-1],ends[0]
            norm=max(.4,1+4*(a[0]*b[0]+a[1]*b[1])/(t*t))
            u,v=(a[0]+b[0])/norm,(a[1]+b[1])/norm
            q=(x+u,z+v),(x-u,z-v)
            if i:self.patch([last[0],q[0],q[1],last[1]],d,mat)
            last=q

    def number(self,s,x,z,h,d,mat,wt=.114):
        s=str(s)
        advance=h*.88
        for i,c in enumerate(s):
            for path in FONT[c]:
                self.stroke([(x+(i-(len(s)-1)/2)*advance+(u-3)*h/10,z+(v-5)*h/10)
                             for u,v in path],h*wt,d,mat)

    def mesh(self,kit,parent,name):
        ob=kit.mesh(name,self.v,self.f,self.materials[0],parent)
        for m in self.materials[1:]:ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',self.idx)
        return ob


def rolling_band(ob,keys,per_frame=False):
    """Feed the printed mesh itself around the idlers. The housing masks
    both returns. Compact unused stock inside the cassette after the wrap.
    Preserve vertex correspondence across the shutter for deformation blur.
    No frame drivers: the displacement is a keyed Value in the modifier."""
    tree=bpy.data.node_groups.new('PANEL_'+ob.name.split('.')[-1]+' feed','GeometryNodeTree')
    for a,b in [('INPUT','Stock'),('OUTPUT','Tape')]:
        tree.interface.new_socket(name=b,in_out=a,socket_type='NodeSocketGeometry')
    n=tree.nodes.new
    link=tree.links.new
    def node(type,x,y):
        nd=n(type);nd.location=(x,y)
        return nd
    def op(name,a,b,x,y):
        nd=node('ShaderNodeMath',x,y)
        nd.operation=name
        for i,v in enumerate((a,b)):
            if v is None:continue
            if isinstance(v,(float,int)):nd.inputs[i].default_value=v
            else:link(v,nd.inputs[i])
        return nd.outputs[0]
    src=node('NodeGroupInput',-930,700)
    out=node('NodeGroupOutput',1350,700)
    feed=node('ShaderNodeValue',-1740,-240)
    feed.name='PANEL_Feed'
    feed.label='Travel in metres'
    for f,value in keys:
        feed.outputs[0].default_value=-value*.001
        feed.outputs[0].keyframe_insert('default_value',frame=f)
    if per_frame:base.linear(tree)
    base.clock(tree)
    coord=node('GeometryNodeInputPosition',-1960,200)
    xyz=node('ShaderNodeSeparateXYZ',-1740,200)
    link(coord.outputs[0],xyz.inputs[0])
    x,y,z=xyz.outputs
    r=REEL_RADIUS*.001
    bend=BEND_START*.001
    q=op('ADD',z,feed.outputs[0],-1530,-100)
    m=op('ABSOLUTE',q,None,-1340,-100)
    side=op('SIGN',q,None,-1130,-500)
    stock=op('SUBTRACT',m,bend,-1140,-100)
    # After the quarter turn, smoothly compress the remainder of the
    # hidden return inside the cassette rather than changing vertex IDs.
    turn=op('MAXIMUM',stock,0,-940,-100)
    rad=op('DIVIDE',turn,r,-725,-130)
    primary=op('MINIMUM',rad,pi/2,-715,-705)
    excess=op('SUBTRACT',rad,pi/2,-710,588)
    hidden=op('MAXIMUM',excess,0,-474,595)
    wind=op('TANH',hidden,None,-257,571)
    theta=op('ADD',primary,wind,-19,607)
    s=op('SINE',theta,None,-500,-240)
    c=op('COSINE',theta,None,-500,40)
    flat=op('MINIMUM',m,bend,-500,-475)
    rr=op('SUBTRACT',r,y,-694,140)
    run=op('MULTIPLY',s,rr,-240,-260)
    tuck=op('MULTIPLY',c,rr,-240,140)
    height=op('ADD',flat,run,-25,-390)
    zfin=op('MULTIPLY',side,height,200,-390)
    yfin=op('SUBTRACT',r,tuck,120,170)
    comb=node('ShaderNodeCombineXYZ',510,140)
    for i,v in enumerate([x,yfin,zfin]):link(v,comb.inputs[i])
    change=node('GeometryNodeSetPosition',990,680)
    link(src.outputs[0],change.inputs['Geometry'])
    link(comb.outputs[0],change.inputs['Position'])
    link(change.outputs[0],out.inputs[0])
    mod=ob.modifiers.new('PANEL_Transfer to drums','NODES')
    mod.node_group=tree


# The original ball centres mark the mounting face. The free sphere sits
# inside the panel, behind the machined face of the indicator.
BALL_R = 54.0
BALL_SETBACK = 32.8
HOUSING_STEPS = 96


def sphere_xyz(lon,lat,r=BALL_R):
    a=radians(lon)
    b=radians(lat)
    return pos(r*sin(a)*cos(b),r*sin(b),r*cos(a)*cos(b))


def skin_ball(hub,hemispheres):
    """Refine both shared hemispheres without a gap at the painted seam."""
    n=112
    half=32
    for ob,color in zip(sorted([o for o in hub.children if '.Sphere' in o.name],key=lambda o:o.name),hemispheres):
        upper=ob.data.vertices[-1].co.z>0
        sign=1 if upper else -1
        ob.data.materials[0]=hemispheres[0 if upper else 1]
        verts=[sphere_xyz(j*360/n,sign*90*i/half)
               for i in range(half) for j in range(n)]
        top=len(verts)
        verts.append((0,0,.001*BALL_R*sign))
        faces=[]
        for i in range(half):
            for j in range(n):
                a=i*n+j
                b=i*n+(j+1)%n
                f=(a,b,b+n,a+n) if i+1<half else (a,b,top)
                faces.append(f if upper else f[::-1])
        ob.data.clear_geometry()
        ob.data.from_pydata(verts,[],faces)
        ob.data.polygons.foreach_set('use_smooth',[True]*len(faces))
        ob.data.update()


def paint_ball(bench,hub):
    """Lay the pitch and yaw scales directly on the moving spherical shell.
    This is artwork in longitude and latitude, not a card in front of a ball."""
    ink=Ink()
    for s,m in [(-1,bench.pale),(1,bench.print)]:
        for lon in range(-90,91,30):
            for j in range(1,77):
                if j%2==0 and j>5 and j<69:continue
                ink.rect(lon,s*(j-.5),(.59 if lon==0 else .36)/max(.25,cos(radians(j))),1,.08,m)
        for a in range(0,80,10):
            y=s*a
            for lon in range(-90,91,2):
                if a==0 and s<0: continue
                if a%30==0:
                    ink.rect(lon+1,y,2,.57,.115,m)
                else:
                    dist=abs((lon+16)%30-15)
                    if dist<=5:ink.rect(lon+1,y,2,.54,.115,m)
            if a%30==0:
                for lon in range(-80,81,5):
                    if lon%30:
                        ink.rect(lon,y+s*1.91,.6 if lon%10 else .76,2 if lon%10 else 3.62,.13,m)
                # Keep the meridian numbers clear of the fixed horizon wires.
                # At higher latitudes only the parallels have labels.
                if a==0:
                    for lon in (-60,-30,0,30,60):
                        ink.number((lon//10)%36,lon+9.48,y+s*8.58,3.54,.148,m,.14)
            if a>0 and a%30==0:
                for lon in [-45,15]:
                    ink.number((s*a//10)%36,lon,y-s*5.16,3.56,.122,m,.14)
        for j in range(5,69,10):
            for lon in range(-60,61,30):
                ink.rect(lon,s*j,4.4,.53,.145,m)
    ink.v=[sphere_xyz(u*1000,w*1000,BALL_R-v*1000) for u,v,w in ink.v]
    return ink.mesh(bench.k,hub,'Gimbal stencils')


def octagon(a):
    return 1/cos((a+pi/8)%(pi/4)-pi/8)


def turned(bench,tag,x,z,steps,n=HOUSING_STEPS):
    # Radial profile with round or milled octagonal stations.
    material=[];verts=[];faces=[];idx=[]
    for j,(r,d,flats,m) in enumerate(steps):
        if m not in material:material.append(m)
        for i in range(n):
            a=i*tau/n
            t=r*(octagon(a) if flats else 1)
            verts.append(pos(x+t*cos(a),z+t*sin(a),d))
            if j<len(steps)-1:
                u=j*n+i
                v=j*n+(i+1)%n
                faces.append((u,v,v+n,u+n))
                idx.append(material.index(m))
    ob=bench.k.mesh(tag,verts,faces,material[0],bench.p)
    for m in material[1:]:ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',idx)
    return ob


def convex(bench,name,x,z,r,d,sag,m,n=96,k=18):
    verts=[pos(x,z,d)]
    faces=[]
    for j in range(1,k+1):
        for i in range(n):
            a=i*tau/n
            v=r*j/k
            verts.append(pos(x+v*cos(a),z+v*sin(a),d-sag*(j/k)**2))
            p=1+(j-1)*n+i
            q=1+(j-1)*n+(i+1)%n
            faces.append((0,p,q) if j==1 else (p-n,p,q,q-n))
    return bench.k.mesh(name,verts,faces,m,bench.p,True)

class Bench:
    def __init__(self,root):
        self.rng=random.Random(SEED)
        self.flight=tuple(sample_flight())
        self.k=k=sh._Kit('PANEL_F')
        mats=bpy.data.materials
        self.root=root
        self.face=mats['PANEL_C.Enamel']
        self.body=mats['PANEL_C.Frame']
        self.off=mats['PANEL_C.Black']
        self.chrome=mats['PANEL_C.Fastener']
        self.key=mats['PANEL_C.Toggle']
        for name in ['Contact','Quantity','Legend']:
            m=mats['PANEL_C.'+name]
            m.name='PANEL_EMIT_'+name
            m.cycles.emission_sampling='NONE'
        self.red=mats['PANEL_EMIT_Quantity']
        lamp=mats['PANEL_EMIT_Contact'].node_tree.nodes['Principled BSDF']
        lamp.inputs['Base Color'].default_value=sh._rgba('526C83')
        lamp.inputs['Specular IOR Level'].default_value=.47
        warning(self.red)
        self.el=mats['PANEL_EMIT_Legend']
        self.el.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=EL_POWER
        self.el.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=sh._rgba('ABB6AF')
        self.legend_ink=k.mat('Recessed ink','1B1A1D',0,.55)
        self.legend_ink.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.23
        self.burnished=k.mat('Burnished enamel','777D7D',.34,.32,noise=416,bump=.000016)
        self.old_tip=k.mat('Hard resin','A8A48A',.14,.31,noise=377,bump=.000028)
        self.toolmark=k.mat('Thin topcoat','656E75',.36,.35,noise=343,bump=.000027)
        self.ringmetal=k.mat('Crimp','998B73',.62,.32,noise=570,bump=.000033)
        self.web=k.mat('Black phenolic','494B4D',.23,.35,noise=398,bump=.000013)
        self.sleeve=k.mat('Blackened reflector','393736',.41,.33)
        self.gray=k.mat('Lacquer','697073',.24,.43,noise=950,bump=.000029)
        self.case=k.mat('Die cast','4B5358',.45,.39,noise=763,bump=.000035)
        self.ferrule=k.mat('Anodized','777E80',.72,.35,noise=104,bump=.000014)
        self.lip=k.mat('Machined','A0A49C',.83,.28,noise=140,bump=.000009)
        self.dull=k.mat('Dull slotted heads','868787',.66,.51,noise=453,bump=.000047)
        self.powder=k.mat('Groove residue','A39377',.04,.69)
        self.tabs=k.mat('Hook and loop','948872',.03,.62,noise=1526,bump=.00015)
        self.check=k.mat('Lock witness','995138',.17,.4)
        self.rust=k.mat('Muted vermilion','9C4538',.19,.42)
        self.upper=k.mat('Porcelain hemisphere','C2C4BA',.17,.45,noise=319,bump=.000022)
        self.lower=k.mat('Dark hemisphere','17212B',.23,.36,noise=347,bump=.000021)
        self.sapphire=glass(k,'Dome coating',1.4)
        self.gold=k.mat('Guard cadmium','D6994A',.21,.38,noise=287,bump=.000037)
        self.ivory=k.mat('Cream cap','BFC3AD',.12,.37,noise=260,bump=.000037)
        self.polish=k.mat('Polished flank','CDCFBA',.31,.21,noise=158,bump=.000013)
        self.satin=k.mat('Pewter cap','A6AA9D',.69,.33,noise=327,bump=.000027)
        self.glove=k.mat('Bakelite','333636',.09,.42,noise=360,bump=.000036)
        self.black=k.mat('Soot','13171B',.06,.64,noise=339,bump=.000024)
        self.seal=k.mat('Nitrile','25272A',0,.61,noise=470,bump=.000042)
        self.brown=k.mat('Bushing','97553A',.13,.42,noise=408,bump=.000031)
        self.print=k.mat('Black printing','0F0F13',0,.72)
        self.print.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.065
        self.blank=[k.mat('Acrylic '+str(i),c,.04,.36,noise=155,bump=.000014)
                    for i,c in enumerate(('545656','555555','5D5B59','505153','494B4C'))]
        self.silk=emission(k,'Pointer field','CAD2BE',.039,'92A198',.57)
        self.dial=k.mat('Window cavity','0D1318',.06,.52)
        self.dormant=k.mat('Dormant segments','2B3630',.15,.41)
        self.lampglass=glass(k,'Lens cover',.73)
        self.darkdivider=k.mat('Inactive web','3C4B4A',.22,.42)
        self.dialglass=glass(k,'Dial coating',.96)
        self.filter=glass(k,'Readout filter',.48)
        self.green=emission(k,'Digits',sh.PHOSPHOR,DIGIT_POWER,'849D72')
        self.timer=emission(k,'Minutes','C3E7AC',.136,'798F70')
        self.rule=emission(k,'Rule','D9E1DB',.067,'8E9994')
        self.auxiliary=emission(k,'Auxiliary','C9D7D1',.062,'919E99')
        self.pale=emission(k,'Scale','D4E0DA',.094,'ABB7AF')

    def box(self,name,x,z,w,h,d,t,material,b=.0,angle=0):
        return self.k.box(name,pos(x,z,d-t*.5),(w*.001,t*.001,h*.001),
                          material,self.p,(0,angle,0),b*.001)

    def disk(self,name,x,z,r,d,t,material,b=0,n=32,r2=None,yaw=0):
        return self.k.cyl(name,pos(x,z,d-t*.5),r*.001,t*.001,material,
                          self.p,(pi/2,yaw,0),n,b*.001,None if r2==None else r2*.001)

    def text(self,s,x,z,d,h=3.05,m=None,w=None,name='Caption',a=0):
        o=self.k.text(name,s,pos(x,z,d),h*.001,m or self.el,self.p,
                      (pi/2,a,0),None if w is None else w*.001)
        if w is None:o.scale.x=.93
        o.data.resolution_u=3
        return o

    def patch(self,name,pts,d,mat):
        return self.k.mesh(name,[pos(x,z,d) for x,z in pts],[tuple(range(len(pts)))],mat,self.p)

    def bezel(self,name,x,z,w,h,r,d,section,materials,n=5):
        """Mill a rectangular reveal. Section tuples = (inset, height, mat at next segment)."""
        v=[];f=[];idx=[]
        for i,(inset,y,mat) in enumerate(section):
            outline=rounded(x,z,w-inset*2,h-inset*2,max(.08,r-inset),n)
            count=len(outline)
            k=len(v)
            v.extend(pos(a,b,d+y) for a,b in outline)
            if i+1<len(section):
                for j in range(count):
                    a=k+j
                    b=k+(j+1)%count
                    f.append((a,b,b+count,a+count))
                    idx.append(mat)
        o=self.k.mesh(name,v,f,materials[0],self.p)
        for m in materials[1:]:
            o.data.materials.append(m)
        o.data.polygons.foreach_set('material_index',idx)
        return o

    def segment(self,name,x,z,d,h,letter,mat,batch=None):
        a=(.337 if h>13 else .306)*h
        ax,az,ang,L=dict(a=(0,.47*h,0,a),d=(0,-.47*h,0,a),g=(0,0,0,a),
                         b=(a,.235*h,pi/2,.235*h),c=(a,-.235*h,pi/2,.235*h),
                         f=(-a,.235*h,pi/2,.235*h),e=(-a,-.235*h,pi/2,.235*h))[letter]
        L-=h*.023
        t=(.068 if h>13 else .059)*h
        verts=[]
        for u,v in ((-L,0),(-L+t,-t),(L-t,-t),(L,0),(L-t,t),(-L+t,t)):
            px=ax+u*cos(ang)-v*sin(ang)
            pz=az+u*sin(ang)+v*cos(ang)
            verts.append((x+px+.192*pz,z+pz))
        if batch is not None:
            batch.patch(verts,d,mat)
            return
        return self.patch(name,verts,d,mat)

    def readout(self,name,x,z,d,h,places,values,mat):
        batch=Ink()
        for j,dx in enumerate(places):
            # Individual ceramic packages below the smoke glass. Two pressed
            # flanges and bare contacts catch the cabin in the unpowered cells.
            marks=rounded(x+dx,z,h*.928,h*1.168,.93,2)
            batch.patch(marks,d-.17,self.black)
            batch.stroke(marks+[marks[0]],.223,d-.13,self.darkdivider)
            for sign in [-1,1]:
                batch.rect(x+dx+sign*.304*h,z-.579*h,.85,.29,d-.114,self.case)
            for l in 'abcdefg':
                self.segment('Unlit cell',x+dx,z,d-.08,h,l,self.dormant,batch)
                if not values: continue
                states=[]
                for f,digits in values:
                    hidden=l not in sh._SEGS[digits[j]]
                    if not states or hidden!=states[-1][1]:
                        states.append((f,hidden))
                if len(states)==1 and states[0][1]: continue
                ob=self.segment(name+str(j)+l,x+dx,z,d,h,l,mat)
                if len(states)>1:
                    for frame,hidden in states:
                        ob.hide_render=ob.hide_viewport=hidden
                        ob.keyframe_insert('hide_render',frame=frame)
                        ob.keyframe_insert('hide_viewport',frame=frame)
                    stepped(ob)
        batch.mesh(self.k,self.p,'Inactive segments')

    def cover(self,name,x,z,w,h,r,d,m,bow=.32):
        """Thin pressed glass behind the bezel, including the turned edge.
        Place optically active vertices at real scale, not on a flat decal."""
        corners=rounded(0,0,w,h,r,n=4)
        n=len(corners)
        v=[pos(x,z,d+bow)]; faces=[]
        for j,t in enumerate([.19,.38,.54,.72,.85,.93,.978,.995,1]):
            dep=d+bow*(1-t*t)-max(0,(t-.968)/.032)**2*.24
            for i,(a,b) in enumerate(corners):
                v.append(pos(x+a*t,z+b*t,dep))
                p=j*n+i+1
                q=j*n+(i+1)%n+1
                faces.append((0,p,q) if not j else (p-n,p,q,q-n))
        return self.k.mesh(name,v,faces,m,self.p,True)

    def contact_lens(self):
        # Shared unpowered blue lens behind its slightly crowned resin cover.
        # The knurl and snap-ring are continuous with the factory socket.
        x,z=-5,74
        convex(self,'Contact crystal',x,z,12.52,13.62,.74,self.lampglass,48,7)
        turned(self,'Snap ring',x,z,[(13.7,9.05,0,self.seal),
                (13.55,10.6,0,self.glove),(13.29,11.1,0,self.ferrule),
                (12.97,12.74,0,self.lip),(12.58,13.05,0,self.case),
                (12.37,12.86,0,self.seal),(12.37,11.6,0,self.seal)],n=56)
        grip=Ink()
        for j in range(52):
            a=j*tau/52
            pts=[(x+12.81*sin(a),z+12.81*cos(a)),(x+13.66*sin(a),z+13.66*cos(a))]
            grip.stroke(pts,.206,12.78,self.case)
        for side in [-1,1]:
            grip.rect(x+side*13.09,z,1.18,1.35,13.16,self.black)
        grip.mesh(self.k,self.p,'Contact flutes')

    def reading_mask(self,name,x,z,d,w,h):
        # Narrow compression gasket between the face and the original
        # machined bezel. A dark seam in the glass breaks up the blank clocks.
        ink=Ink()
        for side in [-1,1]:
            edge=z+side*(h*.5-.12)
            ink.rect(x,edge,w-3,.43,d+.14,self.glove)
            ink.rect(x,edge-.28*side,w-5,.126,d+.18,self.case)
        if name in ('Mission','Helium'):
            for i in range(-1,2):
                offset=i*29.3 if name=='Mission' else i*13.41
                ink.rect(x+offset,z,.41,h-1,d-.2,self.darkdivider)
        else:
            marks=(0,) if name!='Event' else (-13.8,13.8)
            for a in marks:
                ink.rect(x+a,z,.33,h-1,d-.05,self.darkdivider)
        # Dark spring leaves, the thin ends of two pins and the broken
        # edge of the compression strip inside each quantity window.
        if name in ('FUEL','OXIDIZER'):
            for i in [-1,1]:
                u=x+i*(w*.5-2)
                ink.rect(u,z,1.84,12.43,d+.015,self.seal)
                ink.rect(u-i*.86,z,.28,11.02,d+.093,self.case)
                for j in [-1,1]:
                    v=z+j*4.82
                    ink.patch(rounded(u,v,.97,.86,.38,2),d+.112,self.dull)
                    ink.rect(u,v,.49,.27,d+.142,self.glove)
        ink.mesh(self.k,self.p,name+' gasket')

    def cap_frame(self):
        # Lands at the edges of the translucent buttons reveal a thin seal
        # and pick up light even when the recessed backlights are out.
        rails=Ink()
        x0,z0,h=mm(base.QUANTITY_TILE)
        for j,u in enumerate((x0,x0+46,x0+101,x0+147)):
            for i in range(TILES_DOWN):
                z=z0+(i-1)*14
                side=-1 if j%2==0 else 1
                x=u+side*22.01
                rails.rect(x,z,.41,11.49,6.38,self.seal)
                rails.rect(x+.13*side,z,.136,10.61,6.405,self.case)
                rails.rect(u,z-6.25,42.85,.258,6.318,self.glove)
                rails.rect(u,z+6.24,43.47,.152,6.204,self.case)
        rails.mesh(self.k,self.p,'Annunciator edge lands')

    def window(self,name,x,z,d,w,h):
        mats=[self.seal,self.ferrule,self.gray,self.lip,self.black]
        self.bezel(name+' bezel',x,z,w+8,h+8,5.85,d,
                   [(0,-6,0),(0,.75,1),(.45,1.05,2),(2.25,1.05,3),
                    (2.68,1.23,4),(3.26,.67,4),(4,-.99,4)],mats)
        self.patch(name+' bed',rounded(x,z,w+2,h+2,3),d-.26,self.dial)
        # A slightly deeper crown and a short black liner visible at
        # oblique angles. Retainers are dull on top, polished on the cut.
        sag={'Mission':.68,'Helium':.61,'Event':.594,'OXIDIZER':.47,'FUEL':.514}[name]
        self.cover(name+' filter',x,z,w+1.6,h+1.6,3,d+.473,self.filter,sag)
        self.bezel(name+' inner seal',x,z,w+1.04,h+1.12,2.38,d,
                   [(0,.01,0),(.27,.73,0),(.47,.76,1),(.58,.64,2),(.64,.015,0)],
                   [self.black,self.case,self.glove],n=3)
        self.reading_mask(name,x,z,d,w,h)

    def timers(self):
        # 902:34:47 is a later observation. Leave the failed mission clock dark.
        self.window('Mission',-108,155,7.6,104,20)
        self.readout('Mission',-108,155,7.6,12.25,[-39,-27,-15,2,14,30,42],[],self.timer)
        self.text('MISSION TIMER',-108,187,3.2,3.81)
        self.window('Event',-10,155,7.6,57,20)
        last=None
        steps=[]
        for i,data,_ in self.flight:
            t=int(data[-1]-PDI)
            if t!=last:
                steps.append((i,'%02d%02d'%divmod(t,60)))
                last=t
        self.readout('Elapsed',-10,155,7.6,11.95,[-19.5,-8,8,19.5],steps,self.timer)
        self.text('EVENT TIMER',-10,187,3.2,3.77)
        for x,label,w in [(-135,'HOURS',35),(-100,'MIN',27),(-72,'SEC',25),
                          (-24,'MIN',25),(4,'SEC',25)]:
            self.text(label,x,175,3.21,2.73)
            for sign in [-1,1]:
                self.box('Brace',x+sign*w*.34,175,w*.22,.49,3.21,.055,self.rule)
        for dz in [-2.52,2.52]:
            self.disk('Separator',-10,155+dz,.67,7.64,.17,self.timer,n=12)

    def counters(self):
        for tag,loc,series in [('FUEL',base.FUEL_DIGITS,FUEL),('OXIDIZER',base.OX_DIGITS,OX)]:
            x,z,d=mm(loc)
            self.window(tag,x,z,d,43,17.4)
            self.text(tag,x,z+(16.57 if tag=='OXIDIZER' else 16.2),3.22,3.73,self.el).data.offset=.000057
            self.readout(tag,x,z,d,13.84,[-8.16,8.16],
                         [(f,'%02d'%qty) for f,qty in series],self.green)
        self.text('QUANTITY',55.8,196.32,3.22,4.05).data.offset=.00004
        self.window('Helium',125,155,7.6,59,20)
        self.readout('Helium',125,155,7.6,12.4,[-18,-6,6,18],[],self.timer)
        self.text('HELIUM',125,176,3.22,3.58)
        self.text('MAIN PROPULSION',127,197,3.22,3.9)

    def annunciators(self,tiles):
        # Keep the shared cap meshes and designation. The broad reveal between
        # columns two and three is the joint between the two cartridges.
        x0,z0,d=mm(base.QUANTITY_TILE)
        cols=(x0,x0+46,x0+101,x0+147)
        labels=ANNUNCIATORS if self.cdr else PILOT_BANK
        for x in (x0+23,x0+124):
            self.box('Annunciator gasket',x,z0+14,100,80,1.8,2,self.seal,1.2)
            self.bezel('Lamp surround',x,z0+14,99.4,78.8,5.2,0,
                 [(0,1.3,0),(0,5,0),(.9,6.55,1),(2.9,6.55,2),(3.6,5.69,2),
                  (3.72,2.8,2)],[self.case,self.ferrule,self.glove])
            self.box('Lamp grid',x,z0+14,92.3,71.8,5.81,5,self.black,.64)
        for o in tiles:
            j=round((o.location.x+.094)/.052)
            i=round((.273-o.location.z)/.014)
            x,z=cols[j],z0+(3-i)*14
            s=labels[j][i]
            on=s=='DES QTY'
            height=d-.18 if on else d-.24+self.rng.uniform(-.23,.28)
            o.location=pos(x,z,height-3.5)
            o.scale=(.873+.002*sin(i+j),1,.922+.009*cos(i+3*j))
            o.rotation_euler[1]=self.rng.uniform(-.008,.008)
            o.material_slots[0].link='OBJECT'
            o.material_slots[0].material=self.red if on else self.rng.choice(self.blank)
            if on:o.name='PANEL_C.Caution.DES QTY'
            if self.cdr:
                # Narrow formed ribs around each diffuser. The shallow light trap
                # at the rear closes the little gap between cap and black grid.
                lip=7.21+.074*sin(j*5.2+i*1.75)
                self.bezel('Cell reveal',x,z,45.72,13.85,1.47,0,
                           [(0,5.63,0),(.04,lip-.15,1),(.21,lip,2),
                            (.46,lip,1),(.70,lip-.24,3),(.8,5.68,3)],
                           [self.black,self.web,self.glove,self.sleeve],n=2)
            if s:
                caption=self.text(s,x,z,height+.08,5.12 if on else 4.13,
                          self.legend_ink,
                          None,'Caution legend '+s,o.rotation_euler.y)
                if on:
                    caption.data.offset=.000149
                    caption.data.space_character=1.048
                    caption.scale.x=1.078
                else:
                    caption.data.offset=.000079
                    caption.data.space_character=1.036
        self.box('Panel ID',146,261,20,24,.53,.72,self.off,.32)
        numeral=Ink()
        if self.cdr:
            numeral.patch([(143.16,267.39),(145.12,268.36),(147.57,268.36),
                           (147.57,253.83),(144.7,253.83),(144.7,265.69),
                           (143.16,265.56)],.615,self.rule)
        else:
            numeral.number('2',146,261,13,.615,self.rule,.174)
        numeral.mesh(self.k,self.p,'Upper panel numeral')

    def deck(self):
        # A removable EL sheet under the readouts.
        for x,w in ([(-108,118),(-11,70),(101,151)] if self.cdr else [(-97,145),(68,181)]):
            self.box('EL bed',x,159,w,86,3.13,3.4,self.gray,1.2)
        if self.cdr:
            # Black rear gaskets are visible only down the relieved joints,
            # with a narrow exposed sheet edge on one side.
            for i,(x,gap) in enumerate(((-47.5,3),(24.75,1.5))):
                self.box('EL joint',x,159,gap+.1,84.9,1.22,1.41,self.seal,.19)
                self.box('Cut edge',x+(gap*.5-.18)*(1-2*i),159.3,.342,84.1,1.54,1.37,
                         self.ferrule,.136)
        self.box('Instrument bed',0,-52,359.2,154,5.05,.68,self.gray,.29)

    def spindle(self,tag,x,z,d,profile,n,cachekey,scale=1,a=0,slot=False):
        """Turned shoulder with independent finishes on each land. All changes
        of radius are explicit geometry. Linked between same-lot fasteners."""
        if cachekey not in self.k.cache:
            vv=[]; ff=[]; idx=[]; slots=[]; sm=[]
            def face(ids,m,smooth=False):
                if m not in slots:slots.append(m)
                ff.append(ids);idx.append(slots.index(m));sm.append(smooth)
            for j,(radius,depth,m) in enumerate(profile):
                for i in range(n):
                    ang=i*tau/n
                    vv.append(pos(radius*cos(ang),radius*sin(ang),depth))
                    if j<len(profile)-1:
                        u=n*j+i
                        v=n*j+(i+1)%n
                        flat=abs(profile[j+1][1]-depth)<.02
                        face((u,v,v+n,u+n),m,not flat)
            face(tuple(range(len(vv)-n,len(vv))),profile[-1][2])
            if slot:
                # Split lands, beveled outer edge and a real inset screwdriver
                # slot down the middle. Preserve a glint on the driven wall.
                na=n//2+1
                metal=profile[-2][-1]
                for h in [0,1]:
                    first=len(vv)
                    for j,(radius,depth) in enumerate(((.986,.205),(.959,.28),(.84,.345),
                                                       (.575,.394),(.144,.404))):
                        ai=math.asin(.104/radius)
                        for i in range(na):
                            b=h*pi+ai+i*(pi-2*ai)/(na-1)
                            vv.append(pos(radius*cos(b),radius*sin(b),depth))
                            if i and j:
                                k=len(vv)-1
                                face((k-na-1,k-na,k,k-1),metal,True)
                    face(tuple(range(first+4*na,first+5*na)),metal)
                    face(tuple([first+i*na for i in range(5)]+[first+(i+1)*na-1 for i in range(4,-1,-1)]),
                         self.case if h else self.glove)
            data=self.k._geo(tag,vv,ff,slots[0],False)
            for mat in slots[1:]:data.materials.append(mat)
            data.polygons.foreach_set('material_index',idx)
            data.polygons.foreach_set('use_smooth',sm)
            self.k.cache[cachekey]=data
        ob=self.k._obj(tag,self.k.cache[cachekey],pos(x,z,d),(0,a,0),self.p)
        ob.scale=(scale,scale,scale)
        return ob

    def screw(self,x,z,d,r=2.85,dull=False):
        a=self.rng.uniform(0,pi)
        m=self.dull if dull else self.chrome
        return self.spindle('Slotted head',x,z,d,
                        [(1.216,-.103,self.seal),(1.2,.064,self.black),(1.12,.091,self.ferrule),
                         (1.031,.115,self.ferrule),(.995,.085,self.black),(.944,.094,m),
                         (.957,.214,self.black)],18,('screw',dull),r,a,True)

    def strip(self,index):
        """Two independent metal pointers per channel over a silk screened strip."""
        if self.cdr:
            title,unit,left,right,lo,hi,sub=(
                ('THRUST','%','ENG','CMD',0,100,5),
                ('TEMP','F','FUEL','OXID',40,100,2),
                ('PRESS','PSIA','FUEL','OXID',0,300,5))[index]
        else:
            title,unit,left,right,lo,hi,sub=(
                ('RCS','%','A','B',0,100,5),
                ('PRESS','PSIA','A','B',0,300,5),
                ('TEMP','F','A','B',40,100,2))[index]
        # The LMP's pair is next to the velocity instrument. Leave a break
        # between channels for the meter switches (LOOK 27).
        x=(39+index*47) if self.cdr else (-6,41,-136)[index]
        z=65.5
        self.bezel(title+' housing',x,z,45,78.7,4.48,0,
                   [(0,2.1,0),(0,6.2,0),(.52,7.3,1),(1.5,7.65,2),(2.52,7.65,1),
                    (3.13,8.45,1),(3.96,8.45,0),(4.65,6.93,0),(4.65,3.3,0)],
                   [self.seal,self.ferrule,self.gray])
        self.box('Scale bed',x,z,37,71.4,4.47,2.3,self.dial,1.17)
        self.cover('Glass',x,z,37.85,70.62,1.74,8.16,self.dialglass,.45)
        self.text(title,x,110,3.14,3.57)
        self.text(unit,x,96.59,4.59,2.18,self.pale)
        eye=Ink()
        center=z-2.19
        for i in [-1,1]:
            self.text(left if i==-1 else right,x+i*12.1,96.59,4.59,2.57,self.pale)
            eye.rect(x+i*13.48,center,5.08,56.36,4.61,self.pale)
            eye.rect(x+i*15.84,center,.42,56.36,4.73,self.rule)
            eye.rect(x+i*10.84,center,.49,56.36,4.7,self.el)
        count=(hi-lo)//sub
        major=4 if hi==100 and lo==0 else (5 if lo!=0 else 10)
        for j in range(count+1):
            y=center+53.52*(j/count-.5)
            big=j%major==0
            if big:eye.number(int(lo+j*sub),x,y,2.88,4.68,self.pale,.14)
            w=4.85 if big else (3.53 if j%5==0 else 1.84)
            for side in (-1,1):
                eye.rect(x+side*(10.74-w/2),y,w,.65 if big else .342,4.735,self.pale)
        eye.mesh(self.k,self.p,title+' graduations')
        for i in [-1,1]:
            u=x+i*18
            # Black against a luminous slot. Tip overhangs by one division.
            mark=[(0,-.64),(0,.64),(4.68,.64),(4.5,1.95),(8.72,0),(4.5,-1.95),(4.68,-.64)]
            wing=Ink()
            wing.patch([(-i*a,b) for a,b in mark],0,self.print)
            wing.rect(-i*.94,0,2.1,3,.1,self.case)
            wing.rect(-i*1.94,0,.34,1.56,.18,self.ferrule)
            ptr=wing.mesh(self.k,self.p,title+' carriage')
            # Brief throttle corrections, command first. The measured
            # thrust pointer follows the command with the existing lag.
            throttle=[(603,0,0,0,26.22),(609,0,0,0,26.71),(612,0,0,0,26.48),
                      (621,0,0,0,28.84),(629,0,0,0,28.23),(634,0,0,0,28.54)]
            for f,down,fwd,across,command in sorted(CALLS+(throttle if self.cdr and not index else [])):
                if not self.cdr:
                    level=[.72+i*.015-(f-50)*.000057,.62+i*.012-f*.00003,.45+i*.03+f*.000021][index]
                elif index==0:
                    level=(command+i*.42+.19*sin(f*.22))*.01
                elif index==1:
                    level=.408+i*.061-.000064*f
                else:
                    level=.638+i*.019+.004*sin(f*.03)
                zc=center+(min(.999,max(0,level))-.5)*53.52
                ptr.location=pos(u,zc,6.14+.165*i)
                ptr.keyframe_insert('location',index=2,frame=f+(.73 if i<0 and index==0 else 0))
            base.clock(ptr)

    def cross_pointer(self):
        """X-pointer indicator. Horizontal bar reaches the approach scale
        limit before the brake, then comes back through the upper field."""
        x,z=self.sign*114,65
        self.bezel('Velocity bezel',x,z,95.4,94.7,6.25,0,
                    [(0,2,0),(0,7.68,0),(.7,9,1),(1.19,9.34,2),(3.38,9.34,3),
                     (4.26,9.91,1),(4.8,10,0),(5.34,8.9,0),(5.54,5,0)],
                    [self.seal,self.ferrule,self.gray,self.case])
        self.box('Velocity cavity',x,z,85.8,86,5.54,4.15,self.dial,2.12)
        self.cover('Velocity crystal',x,z,86.23,85.4,3.5,9.45,self.dialglass,1.11)
        r=Ink()
        u,v=x+5,z+5
        r.rect(u,v,68,67,5.67,self.silk)
        for i in range(81):
            j=i-40
            k=j*.803
            big=j%10==0
            w=3.32 if big else (1.94 if j%2==0 else 1.15)
            h=.5 if big else .248
            r.rect(u+k,v-33.5-w*.5,h,w,5.83,self.pale)
            r.rect(u-34-w*.5,v+k,w,h,5.83,self.pale)
            if big:
                r.number(abs(j)//2,u+k,v-39,2.63,5.92,self.pale,.134)
                r.number(abs(j)//2,u-39.6,v+k,2.63,5.92,self.pale,.134)
        for i in [-1,1]:
            r.rect(u+33.9*i,v,.45,67,5.84,self.pale)
            r.rect(u,v+33.26*i,68,.47,5.84,self.pale)
        r.rect(u,v,.32,67,5.91,self.black)
        r.rect(u,v,68,.32,5.91,self.black)
        r.patch([(x-42,z-42),(x-29,z-42),(x-42,z-29)],6,self.black)
        r.mesh(self.k,self.p,'Velocity reticle')
        self.text('AZ RT    X1    LAT VEL',u,z-39.07,5.86,2.29,self.pale)
        self.text('FWD VEL',x-39.12,v-13.27,5.86,2.14,self.pale,None,'FWD',-pi/2)
        self.text('EL VEL',x-39.12,v+16.5,5.86,2.14,self.pale,None,'EL',-pi/2)
        # End bearings, scale registration marks and thin slot throats.
        # The two hairs are captured against opposing edges of the field.
        seats=Ink()
        for side in (-1,1):
            for a in (-1,1):
                px=u+side*33.86
                pz=v+a*33.3
                seats.rect(px,pz-a*1.2,.88,3.95,5.96,self.case)
                seats.rect(px-side*1.5,pz,3.57,.79,5.99,self.ferrule)
                seats.rect(px,pz,.56,.51,6.05,self.black)
            seats.rect(u+side*33.43,v,.25,63.67,5.99,self.case)
            seats.rect(u,v+side*32.86,64.6,.24,5.99,self.case)
        seats.mesh(self.k,self.p,'Hairline end stops')
        for j,channel in enumerate(('Longitudinal','Lateral')):
            line=Ink()
            pts=[(a,.00148*a*a) if not j else (-.00115*a*a,a) for a in range(-37,38,2)]
            line.stroke(pts,.93,0,self.print)
            line.stroke([(a-.225,b+.235) for a,b in pts],.12,.065,self.case)
            for end in (-1,1):
                if j:
                    line.rect(-1.34,end*34.35,1.66,2.75,.12,self.black)
                    line.rect(-1.34,end*34.35,1.17,.3,.17,self.ferrule)
                else:
                    line.rect(end*35.22,1.86,2.82,1.83,.14,self.black)
                    line.rect(end*35.22,1.86,.3,1.18,.19,self.ferrule)
            mv=line.mesh(self.k,self.p,channel+' speed')
            # Slight independent overshoot as the two wire carriages
            # settle between calls. Every measured call remains a key.
            settle=[(604,0,10.02,-.42,0),(607,0,10.21,-.53,0),
                    (612,0,9.34,-.69,0),(620,0,9.02,-.29,0),
                    (622,0,9.13,-.32,0),(629,0,8.77,-.46,0),
                    (633,0,8.93,-.27,0)]
            for frame,sink,fwd,across,command in sorted(CALLS+settle):
                y=min(fwd,20)*1.606 if j==0 else 0
                a=across*1.606 if j else 0
                mv.location=pos(u+a-.31,v+y-.46,6.91+j*.88)
                mv.keyframe_insert('location',frame=frame)
            base.clock(mv)

    def instruments(self):
        self.box('Cross pointer plate',self.sign*82.41,69.82,193.54,94.62,3.03,3.35,self.gray,1.58)
        self.box('Gauge pack',-self.sign*97.36,69.45,164.05,94.46,3.04,3.49,self.gray,1.63)
        self.cross_pointer()
        for j in range(GAUGES_PER_PANEL):self.strip(j)
        for x in ((21,58,115,153) if self.cdr else (-161,-110,-28,17)):
            self.screw(x,109.82,3.065,2.33,x in (21,-161))
        for x in (167,59.42):
            self.screw(self.sign*x,107.5,3.03,2.81)
        if self.cdr:
            self.text('X-POINTER',-36,83.77,3.12,3.64)
            self.text('SCALE',-36,78.78,3.12,3.22)
            self.text('HI MULT',-36,70,3.12,2.58,self.rule)
            self.text('LO MULT',-36,37,3.12,2.58,self.rule)
            self.toggle(-36,54,'',-1,d=3.08,wide=True,tilt=-.026)

    def tape_stock(self,name,rng):
        stock=Ink()
        light=self.pale
        dark=self.dial
        # Each strip is printed before the wrap. The lower, descending part of
        # the rate display has black marks on an illuminated silver ground.
        lo,hi=(-79,1000) if rng else (-294,83)
        half=16.05
        for t in range(lo,hi):
            color=dark if t>=0 or rng else light
            stock.rect(0,t+.5,half*2,1,0,color)
            for x in [-half+.27,half-.27]:
                stock.rect(x,t+.5,.32,1,.035,self.case)
        if rng:
            for a,b,step,major in [(0,500,5,25),(500,1000,10,50),(1000,2000,50,250),
                                   (2000,10000,100,1000),(10000,30000,250,2000),
                                   (30000,40200,500,5000)]:
                for height in range(a,b,step):
                    z=tape_length(ALT_SCALE,height)
                    big=height%major==0
                    large=height%(major*2)==0
                    w=8.4 if big else (5.2 if height%(step*2)==0 else 3.05)
                    stock.rect(14-w*.5,z,w,.75 if big else .397,.08,light)
                    if big:
                        s=f'{height:,}' if height>999 else str(height)
                        stock.number(s,-5.12,z,4.05 if len(s)<=4 else 3.48,.08,light,.122)
                        if large or height>=2000:
                            stock.number('FT',-5.4,z-5.4,2.49,.08,light,.115)
        else:
            for a,b,step,major in [(0,15,.5,2.5),(15,30,1,5),(30,60,2,10),(60,201,5,20)]:
                for i in range(int((b-a)/step)):
                    v=a+i*step
                    for sign in [-1,1]:
                        if sign==1 and (v==0 or v>=15): continue
                        z=sign*tape_length(RATE_SCALE,v)
                        m=dark if sign<0 else light
                        w=8.6 if v%major==0 else (5.4 if v%(2*step)==0 else 3.25)
                        stock.rect(13.9-w*.5,z,w,.81 if v%major==0 else .42,.135,m)
                        if v%(major if major>=5 else major*2)==0:
                            if v==0:
                                stock.rect(0,0,30.6,6.2,.07,light)
                            stock.number(int(v),-5,z,4.15,.1,m,.127)
                            if v>0:stock.number('FPS',-5,z-5.4,2.65,.082,m,.118)
        return stock.mesh(self.k,self.p,name)

    def tapes(self):
        for rng,loc in ((True,base.P1_RANGE),(False,base.P1_RATE)):
            x,z,d=mm(loc)
            name='Altitude' if rng else 'Rate'
            off=.21 if rng else -.36
            self.bezel(name+' cassette',x,z+5,46,117,5,0,
                 [(0,4.6,0),(0,8,0),(.6,9.1,1),(1.1,9.65,2),(2.2,9.65,3),
                  (2.8,10,3),(3.4,10,2),(4.1,9.4,2),(4.2,5,2)],
                 [self.seal,self.ferrule,self.gray,self.lip])
            self.box(name+' recess',x,z+5,40.5,109.3,6.06,1.8,self.black,.86)
            self.bezel(name+' mask',x,z,39.9,105,3.72,0,
                       [(0,6,0),(0,9.32,1),(.48,9.66,0),(3.8,9.66,0),(5.4,6.36,0),(5.4,5.8,0)],
                       [self.black,self.case])
            self.box('Header',x,z+52.9,38.6,12.1,9.62,3.66,self.off,.6)
            self.text('RANGE' if rng else 'RANGE RATE',x,z+55.4,9.7,3.18,self.pale)
            self.text('ALT' if rng else 'ALT RATE',x,z+50.77,9.72,3.17,self.pale)
            self.cover('Tape crystal',x,z+4.8,37.4,104.85,2.2,11.07,self.dialglass,.47)
            ob=self.tape_stock(name,rng)
            ob.location=pos(x,z,d)
            keys=[]
            if rng:
                for f,data,_ in self.flight:
                    keys.append((f,tape_length(ALT_SCALE,data[2]/.3048)))
            else:
                for f,down,*rest in CALLS:
                    keys.append((f,tape_length(RATE_SCALE,-down)))
            rolling_band(ob,keys,per_frame=rng)
            ob.cycles.use_deform_motion=True
            for sign in (-1,1):
                roller=self.k.cyl('Idler',pos(x,z+sign*BEND_START,d-REEL_RADIUS),
                                  .001*(REEL_RADIUS-.15),.031,self.seal,self.p,
                                  (0,pi/2,0),n=32,bevel=.00029)
                roller.rotation_mode='ZYX'
                for f,y in keys:
                    roller.rotation_euler.z=y/REEL_RADIUS
                    roller.keyframe_insert('rotation_euler',index=2,frame=f)
                if rng:base.linear(roller)
                base.clock(roller)
            self.box('Bridge',x+17,z+off,4.5,8.3,10.44,1.79,self.case,.42)
            self.patch('Sight shadow',[(x+18,z+off+4),(x+6,z+off),(x+18,z+off-4)],10.37,self.print)
            self.patch('Fixed index',[(x+17,z+off+3.42),(x+7.45,z+off),(x+17,z+off-3.42)],10.43,self.el)
            self.box('Index slit',x+14.8,z+off,4.8,.49,10.52,.09,self.black)

    def attitude(self,hub):
        x,z,d=mm(base.P1_BALL)
        x*=-self.sign
        hub.location=pos(x,z,d-BALL_SETBACK)
        # Keep the common FDAI, machine its bore and add the sealed glass.
        skin_ball(hub,(self.upper,self.lower))
        paint_ball(self,hub)
        self.ball_aperture(hub)
        for f,data,_ in self.flight:
            pitch,bank,az=data[3:6]
            hub.rotation_euler=(radians(-pitch),radians(bank),radians(az+90))
            hub.keyframe_insert('rotation_euler',frame=f)
        base.linear(hub)
        base.clock(hub)
        turned(self,'Attitude well',x,z,[
            (70.5,4.74,1,self.seal),(70.5,8,1,self.case),(70.1,9,1,self.ferrule),
            (69.7,10,1,self.gray),(69.3,11,1,self.gray),(68.9,11.5,1,self.lip),
            (68.3,11.82,1,self.gray),(62.9,11.82,1,self.case),(61.7,12.2,1,self.gray),
            (59,25.1,1,self.ferrule),(58.8,26.5,1,self.black),(57.6,27.5,1,self.glove),
            (56.9,27.5,1,self.case),(56.55,28.1,1,self.black),(55.8,28.74,1,self.off),
            (48.4,28.74,0,self.case),(47.7,29.2,0,self.black),(47.6,31.8,0,self.lip),
            (47.1,32.5,0,self.black),(46.3,32.8,0,self.glove),(44.8,32.4,0,self.black),
            (44.4,31.9,0,self.seal),(43.7,29,0,self.black),(43.1,25.1,0,self.black),
            (42.85,18.3,0,self.glove),(42.16,13.24,0,self.dial),(41,12.44,0,self.black)])
        convex(self,'Curved glass',x,z,45.9,41.5,10.24,self.sapphire)
        for j in range(8):
            a=j*pi/4+(.31 if j==0 else .215 if j in (2,6) else .020)
            r=65.53*octagon(a)
            self.screw(x+r*cos(a),z+r*sin(a),11.82,2.54,j in (3,5))
        ring=Ink()
        for j in range(72):
            a=j*pi/36
            s,c=sin(a),cos(a)
            if j%6==0:
                ring.patch([(x+c*w+s*t,z+c*t-s*w) for w,t in
                            [(-1.92,46.84),(1.92,46.84),(0,43.93)]],32.94,self.pale)
            w=1.1 if j%6==0 else (.67 if j%2==0 else .34)
            b=38.73 if j%6==0 else (40.42 if j%2==0 else 41.8)
            ring.patch([(x+c*u+s*t,z+c*t-s*u) for u,t in
                        [(-w*.5,b),(w*.5,b),(w*.5,43.35),(-w*.5,43.35)]],29.56,self.pale)
        # Hairline fixed reticle with paired dark/light indices. Shallow
        # engraved sight line and triangular rim tabs in the same plane.
        for a in [0,pi/2]:
            s,c=sin(a),cos(a)
            for u in range(-40,40):
                t=abs(u+.5)
                depth=40.2-9.6*(t/45)**2
                width=.36 if t<25 else .58
                ring.patch([(x+c*b+s*v,z+c*v-s*b) for b,v in
                            [(u,-width),(u+1,-width),(u+1,width),(u,width)]],depth,self.black)
                if a==0 and t<15:continue
                ring.patch([(x+c*b+s*v,z+c*v-s*b) for b,v in
                            [(u,-.149),(u+1,-.149),(u+1,.149),(u,.149)]],depth+.063,self.pale)
        for sign in [-1,1]:
            for j in range(4):
                q=sign*(5+4*j)
                ring.rect(x+q,z,.56,3.54,40.7-9.6*(q/45)**2,self.black)
            self.box('Trim stem',x+sign*38.46,z,2.45,16.6,32.14,1.25,self.rust,.61)
        ring.mesh(self.k,self.p,'Attitude reference')
        self.rate_cards(x,z)

    def rate_cards(self,x,z):
        for kind,(dx,dz) in enumerate(((0,52),(0,-52),(52,0))):
            side=kind==2
            u,v=x+dx,z+dz
            a=pi/2 if side else 0
            prefix=('ROLL','YAW','PITCH')[kind]
            self.box(prefix+' field',u,v,54.5,5.94,29.14,.7,self.silk,.25,a)
            xl=u+(5.28 if side else 0)
            zl=v+(0 if side else (5.3 if dz>0 else -5.3))
            self.box('Rate card',xl,zl,28.85,4.63,29.49,4.21,self.off,.37,a)
            self.text(prefix+' RATE',xl,zl,29.61,2.11,self.pale,None,'Rate legend',a)
            paint=Ink()
            for i in range(-12,13):
                b=i*2.11
                h=2.61 if i%4==0 else 1.24
                paint.rect(u+(h*.5-2.92 if side else b),v+(b if side else 2.92-h*.5),
                           h if side else .51,.51 if side else h,29.24,self.print)
            paint.mesh(self.k,self.p,prefix+' scale')
            ptr=Ink()
            ptr.patch([(-3.24,4.4),(0,-2.7),(3.24,4.4)],0,self.black)
            o=ptr.mesh(self.k,self.p,prefix+' index')
            o.rotation_euler.y=a
            for f,_,rates in self.flight:
                move=max(-23,min(23,rates[kind]*4.6))
                o.location=pos(u+(0 if side else move),v+(move if side else 0),30.63)
                o.keyframe_insert('location',index=2 if side else 0,frame=f)
            base.linear(o)
            base.clock(o)

    def toggle(self,x,z,tag,at=1,up='',down='',d=3.05,wide=False,mode=False,tilt=0):
        """Anodized nut and grip, toasted silicone bush, small check stripe.
        All visible pieces of the handle ride on the pivot."""
        angle=self.rng.uniform(-.46,.46)
        self.spindle('Washer',x,z,d,
                   [(8.67,-.16,self.seal),(8.66,.27,self.black),(8.53,.49,self.glove),
                    (8.19,.59,self.lip),(8.15,.992,self.ferrule),(7.93,1.22,self.lip),
                    (6.37,1.22,self.glove)],20,('nitrile',),a=angle)
        nut=self.disk('Hex collar',x,z,7.75,d+4.1,3.14,
                      self.lip,.44,6,7.53,angle)
        nut.rotation_euler.x+=tilt
        if tag=='ENG ARM':
            nut.rotation_euler.x+=.041
        self.spindle('Silicone bushing',x,z,d,
                    [(5.8,3.68,self.black),(5.72,4.44,self.seal),(5.36,4.48,self.brown),
                     (5.22,4.97,self.brown),(4.5,6.86,self.brown),(4.02,7.15,self.case),
                     (3.65,7.28,self.case),(3.57,7.63,self.ferrule),(2.57,7.64,self.black)],
                    20,('seal',),a=angle)
        lever=self.k.empty('ATT HOLD' if mode else 'Toggle '+tag,
                           pos(x,z,d+6),(-at*.49,0,0),self.p)
        self.k.cyl('Stem',pos(0,0,6.5),.00249,.015,self.chrome,lever,
                   (pi/2,0,0),n=16,bevel=.00034,r2=.00223)
        self.k.cyl('Stop ferrule',pos(0,0,11.9),.00343,.00332,self.ferrule,
                   lever,(pi/2,0,0),n=16)
        # The real toggles have pale tips on the working end; a few are
        # hinged flats, not rows of identical pegs.
        mat=self.ivory if mode or self.rng.random()>.46 else self.satin
        if tag=='ENG ARM':
            # Retain DES. Minor skew in the socket, crimp and shoulder
            # on the actual moving part. A different batch of resin here.
            mat=self.old_tip
            lever.rotation_euler.x+=.024
            lever.rotation_euler.z=-.052
            self.k.cyl('Sleeve neck',pos(0,0,10.15),.00328,.00168,self.ringmetal,
                       lever,(pi/2,0,0),n=20,bevel=.00021,r2=.00355)
            self.k.cyl('Tip joint',pos(0,0,12.4),.003765,.00059,self.glove,
                       lever,(pi/2,0,0),n=20)
            self.k.cyl('Resin ridge',pos(0,0,13.11),.003935,.00089,self.polish,
                       lever,(pi/2,0,0),n=20,bevel=.00022)
        if wide:
            self.k.box('Paddle',pos(0,0,17.69),(.011,.013,.00579),mat,lever,bevel=.00179)
            self.k.box('Beaded lip',pos(0,0,22.6),(.0112,.0038,.00616),
                       self.ivory if mode else mat,lever,bevel=.00148)
            if mode:
                self.k.box('Thumb burnish',pos(5.46,.14,17.5),(.00015,.0088,.00276),
                           self.polish,lever,bevel=.00007)
                for frame,a in [(base.ATT_HOLD-5,-.48),(base.ATT_HOLD-3,-.44),
                                (base.ATT_HOLD,.0),(base.ATT_HOLD+.9,.018),
                                (base.ATT_HOLD+3,0)]:
                    lever.rotation_euler.x=a
                    lever.keyframe_insert('rotation_euler',index=0,frame=frame)
                base.clock(lever)
        else:
            self.k.cyl('Sleeve',pos(0,0,17.34),.00361,.0121,mat,
                       lever,(pi/2,0,0),n=20,bevel=.00117,r2=.00392)
            self.k.ball('Toggle end',pos(0,0,22.29),.00362,mat,lever,(1,.59,1),16)
        strip=tag in ('GUID CONT','MODE SEL','RNG/ALT MON')
        if tag:
            self.text(tag,x+strip*2.13,z+(16.93 if up else 13.43),d+.1,3.06,self.rule,
                      19.89 if strip else None)
        if up:self.text(up,x+strip*1.21,z+(13.04 if tag=='ATTITUDE MON' else 11.95),d+.1,2.43,self.rule)
        if down:
            dz=15.04 if down in ('DES 2','ALT/ALT RT') else 13.21
            if down=='LDG RDR/CMPTR':dz=18.65
            if down=='CLOSE' and at<0:
                dz=16.1
            place=1.8 if down=='CLOSE' and at<0 else (1.44 if tag=='ENG ARM' else 0)
            self.text(down,x-place,z-dz,d+.1,2.59,self.rule)
        return lever

    def rotary(self,x,z,tag,setting,labels,d=3.05,r=15):
        """Moulded asymmetric selector with tactile flat and engraved pointer."""
        drum=self.k.empty('Selector '+tag,pos(x,z,d),(0,radians(setting),0),self.p)
        for rad,depth,h,material,r2 in [(1.14,.84,1.32,self.black,1.14),
                   (1.093,1.4,.73,self.ferrule,1.07),(.87,4,3,self.off,.82),
                   (1.01,6.36,2.66,self.case,.97),(.954,10.6,4.38,self.gray,.88)]:
            self.k.cyl('Selector skirt',pos(0,0,depth-h*.5),rad*r*.001,.001*h,
                       material,drum,(pi/2,0,0),n=32,bevel=.00028,r2=r2*r*.001)
        v=[];f=[]
        for nd,(depth,scale,offset) in enumerate([(8.7,1,0),(19.36,.84,.02),(21.76,.77,.05)]):
            for a,b in [(-.33,-.86),(.33,-.86),(.34,-.33),(.33,.37),
                        (.094,.955),(-.094,.955),(-.33,.37),(-.34,-.33)]:
                v.append(pos(a*scale*r,(b*scale+offset)*r,depth))
            for i in range(8):
                if nd:
                    j=(nd-1)*8+i;k=(nd-1)*8+(i+1)%8
                    f.append((j,k,k+8,j+8))
        f.append(tuple(range(16,24)))
        self.k.mesh('Ribbed wing',v,f,self.face,drum,bevel=.00087)
        self.k.box('Witness line',pos(0,.6*r,21.81),(.00129,.00021,r*.00038),self.rule,drum,bevel=.00009)
        # Carry the inlay down the sloping nose. Parallax in the oblique
        # shot separates the end of the knob from its selected detent.
        blade=[pos(side*.505,a*r+.052,d) for d,a in
               ((10.58,.9316),(19.36,.8222),(21.48,.7896)) for side in (-1,1)]
        self.k.mesh('Index inlay',blade,[(0,2,3,1),(2,4,5,3)],self.rule,drum)
        self.k.cyl('Pin',pos(0,-.34*r,21.96),.00184,.00066,self.ferrule,drum,
                   (pi/2,0,0),n=16,bevel=.00021)
        self.k.cyl('Pin recess',pos(0,-.34*r,21.985),.00058,.00017,self.case,drum,
                   (pi/2,0,0),n=12)
        self.text(tag,x,z+r+15.9,d+.091,3.25,self.rule)
        for label,deg in labels:
            u,v=sin(radians(deg)),cos(radians(deg))
            self.box('Selector mark',x+u*(r+3.54),z+v*(r+3.54),.63,2.46,d+.14,.11,
                     self.pale,.042,radians(deg))
            self.text(label,x+u*(r+10.47),z+v*(r+8.57),d+.11,2.53,self.rule)

    def master(self):
        # Square, dark window of the inactive pushbutton, no alarm illumination.
        x,z=self.sign*146.5,-8.8
        self.box('Alarm back',x,z,35,35,9.43,5.1,self.black,2.34)
        self.bezel('Alarm surround',x,z,34.7,34.7,3.08,0,
                   [(0,9,0),(0,11.7,0),(.87,12.31,1),(2.83,12.31,0),
                    (3.63,11.52,0),(3.63,9.1,0)],[self.off,self.glove])
        self.box('Alarm pushbutton',x,z,26.38,26.38,10.97,2.63,self.blank[2],1.19)
        for s,dz in [('MASTER',3.1),('ALARM',-3.1)]:
            self.text(s,x,z+dz,11.06,3.67,self.print,19.52)
        for z,tag,up,down in [(-58.2,'RATE/ERR MON','RNDZ RADAR','LDG RDR/CMPTR'),
                               (-103.6,'ATTITUDE MON','PGNS','AGS')]:
            self.toggle(x,z,tag,-1 if z>-70 else 1,up,down,5.05,True,tilt=.035)

    def tw_meter(self):
        x,z=140.82,-41
        self.bezel('Acceleration well',x,z,22.42,116,4,0,
                   [(0,4,0),(0,7.7,0),(.61,8.64,1),(1.58,8.64,2),
                    (2.5,7.36,2),(2.56,5.7,2)],[self.seal,self.ferrule,self.off])
        self.box('Acceleration field',x,z,18.6,111.3,6.54,2,self.dial,1.17)
        self.cover('Thrust window',x,z,18.87,111.3,2.3,8.3,self.dialglass,.29)
        self.text('T/W',x,z+52,6.64,3.02,self.pale)
        marks=Ink()
        marks.rect(x-1.2,z-3,12.84,93.91,6.74,self.silk)
        for j in range(61):
            y=z-47.6+89.74*j/60
            big=j%10==0
            w=4 if big else 2.78 if j%5==0 else 1.49
            marks.rect(x+5-w*.5,y,w,.61 if big else .442,6.82,self.black)
            if big:marks.number(j//10,x-3.52,y,3.32,6.84,self.black,.148)
        marks.mesh(self.k,self.p,'Specific force scale')
        tick=Ink()
        tick.patch([(-10,0),(1,3.12),(1,-3.12)],0,self.print)
        ptr=tick.mesh(self.k,self.p,'Thrust to weight')
        for f,down,fwd,across,command in CALLS:
            ptr.location=pos(x+8.3,z-47.6+command*.527,7.6)
            ptr.keyframe_insert('location',index=2,frame=f)
        base.clock(ptr)
        for iz,tag,u,b,at in [(0,'GUID CONT','PGNS','AGS',1),
                               (-42,'MODE SEL','LDG RADAR','AGS',0),
                               (-84,'RNG/ALT MON','RNG/RNG RT','ALT/ALT RT',-1)]:
            self.toggle(164.38,iz,tag,at,u,b,5.05,iz==-42)
        self.text('PGNS',175.66,-36.16,5.152,2.28,self.rule)
        for ix in (34,72,88,122):
            self.screw(ix,-102,5.05,2.17,ix==122)

    def abort(self):
        # Black boot, flush round key and striped hinged protective cage. Unlit.
        x,z=125,-150.78
        self.box('Guard subplate',x,z,99.2,49.9,6.09,3.6,self.black,1.28)
        self.box('Guard pad',x,z,93.4,43.2,6.65,.74,self.case,.36)
        trim=Ink()
        for dx,dz in [(1,1),(1,-1)]:
            for i in range(13):
                u=x-47.7+i*7.23
                trim.patch([(u+w,z+dz*23.95+t) for w,t in [(0,-1.43),(3.45,-1.43),
                           (5.79,1.43),(2.34,1.43)]],6.22,self.gold)
            for i in range(6):
                u=z-21.9+7.2*i
                trim.patch([(x+dz*48.11+w,u+t) for w,t in [(-1.25,0),(1.25,2.7),
                           (1.25,6.15),(-1.25,3.45)]],6.22,self.gold)
        trim.mesh(self.k,self.p,'Abort safety edging')
        self.disk('Abort socket',x-23.2,z,19,7.9,3,self.ferrule,.79,40)
        self.disk('Abort rim',x-23.2,z,17.74,8.24,1.24,self.black,.44,40)
        self.disk('Abort button',x-23.2,z,16.36,11.2,3.61,self.off,1.1,40)
        self.text('ABORT',x-23.2,z,11.29,3.71,self.rule)
        self.box('Stage key',x+20.86,z,31.66,31.66,10.22,5,self.off,1.41)
        self.bezel('Stage cage',x+20.86,z,37.7,38,3.2,0,
                    [(0,5,0),(0,15,0),(.83,16,1),(2.12,16,2),(2.8,15,2),
                     (2.8,5,2)],[self.gray,self.ferrule,self.glove])
        self.patch('Safety lid',rounded(x+20.86,z,35,35,2.28),15,self.filter)
        for label,dz in [('ABORT',3.1),('STAGE',-3.1)]:
            self.text(label,x+20.86,z+dz,10.35,3.73,self.rule)
        self.k.rod('Hinge',pos(165.4,z-16,14.7),pos(165.4,z+16,14.7),
                   .00169,self.lip,self.p,n=16)

        # Hinge leaves, end-pin bosses and the latch on the stage guard.
        for side in [-1,1]:
            zz=z+side*13.55
            self.k.rod('Pintle shell',pos(165.4,zz-2.91,14.7),pos(165.4,zz+2.91,14.7),
                       .00219,self.ferrule,self.p,n=18)
            self.box('Hinge leaf',166.29,zz,5.24,5.91,12.9,7.07,self.case,.58)
            self.screw(81.14,z+side*17.38,6.65,1.86)
        self.box('Stage latch',126.25,z,4.95,14.2,17.5,2.16,self.glove,.77)
        for j in range(3):
            self.box('Latch groove',125.92,z+(j-1)*3.09,3.28,.65,17.77,.57,self.dull,.17)
        self.box('Strike pad',126.22,z,1.84,12.71,15.87,10.85,self.case,.37)

    def engine_controls(self):
        # Clipped-off right corner clears the abort cage.
        self.box('Thrust control EL',-54,-208.4,225.5,152.6,3.05,3.51,self.gray,1.76)
        self.box('Monitor EL',118.1,-230.48,118.9,108.3,3.05,3.38,self.gray,1.76)
        self.box('Abort EL',118.1,-151.96,118.9,47.8,3.05,3.38,self.face,1.3)
        self.abort()
        self.tw_meter()
        self.toggle(-145,-161,'MODE CONT',1,'AUTO','ATT HOLD',wide=True,mode=True,tilt=.056)
        for x,t,u,b in ((-105,'SHFT/TRUN','50','5'),(-66,'RATE SCALE','25/SEC','5/SEC'),
                        (-26,'ACA PROP','ENABLE','DISABLE')):
            self.toggle(x,-161,t,1,u,b,wide=x!=-26)
        self.text('ENGINE THRUST CONT',-61,-189,3.16,3.89,self.rule)
        self.toggle(-86,-215,'THR CONT',1,'AUTO','MAN')
        self.toggle(-40,-215,'MAN THROT',1,'CDR','SE')
        self.toggle(-112,-262,'ENG ARM',-1,'ASC','DES')
        self.toggle(-71,-262,'ATT/TRANSL',0,'4 JETS','2 JETS',wide=True)
        self.toggle(-31,-262,'BAL CPL',1,'ON','OFF')
        for x,index in [(5,1),(40,2)]:
            for z0 in [-171,-256]:
                self.toggle(x,z0,'REG '+str(index),-1 if z0>-200 else 0,'OPEN','CLOSE',wide=True)
                self.box('Talkback bevel',x,z0+26,25.69,11.79,6,3.2,self.ferrule,.68)
                self.bezel('Flag retaining lip',x,z0+26,14.61,11.45,.96,6,
                           [(0,-.24,0),(0,.47,1),(.38,.84,2),(1.14,.83,3),
                            (1.47,.36,3)],[self.case,self.lip,self.gray,self.black],n=2)
                for side in (-1,1):
                    self.screw(x+side*9.82,z0+26,6,1.79,z0<-200 and side==1)
                self.box('Talkback',x,z0+26,12.72,10.4,6.52,1,self.off,.51)
                self.box('Flag',x,z0+26,9.62,8.22,6.64,.18,self.gray,.064)
                if z0<-200 and index==2:
                    for step in (-2.7,0,2.7):
                        self.box('Flag bars',x+step,z0+26,1.39,8.12,6.81,.19,self.black,.045,.38)
        self.text('ASCENT He',22.5,-137.5,3.2,3.25,self.rule)
        self.text('DESCENT He',22.5,-220.1,3.2,3.25,self.rule)
        self.rotary(87.35,-209.4,'PRPLNT QTY MON',57,
                    [('DES 1',-50),('DES 2',57),('OFF',180)],r=11.85)
        self.rotary(145.5,-222.5,'HELIUM MON',-74,[('OFF',-74),('TEMP',0),
                                           ('PRESS 1',72),('PRESS 2',135)],r=14.47)
        self.toggle(91,-261,'TEMP/PRESS MON',-1,'DES 1','DES 2',wide=True)
        for x,z in [(-159,-136.6),(-155,-268),(-13,-240),(49,-199),(65,-244),(164,-253)]:
            self.screw(x,z,3.05,2.37,x==49)
        g=Ink()
        for pts in [[(-121,-230),(-121,-193),(-119,-189),(-104,-189)],
                    [(-22,-189),(-11,-189),(-8,-192),(-8,-230)],
                    [(-131,-140),(-131,-182),(-158,-182)],
                    [(-9,-137),(-9,-184)], [(-158,-238),(-8,-238)],
                    [(-8,-211),(54,-211)],[(2,-201),(42,-201)],
                    [(63,-236),(112,-236),(116,-239),(116,-277)],
                    [(121,-253),(157,-253)]]:
            g.stroke(pts,.72,3.14,self.rule)
        g.mesh(self.k,self.p,'Engine grouping')

    def pilot_flags(self):
        """Two banks of four little mechanical flags on the inboard plate.
        Dark number tabs and an occasional barber pole below the bezel."""
        ink=Ink()
        for i,z in enumerate((-22,-67)):
            for j in range(FLAG_COLUMNS):
                x=-146+35*j
                self.toggle(x,z,'',1 if (j+2*i)%5 in (0,2,4) else -1,
                            'OPEN','CLOSE',5.05)
                u=x+1.1
                v=z+21
                self.bezel('Flag frame',u,v,12,9.47,1.16,5.05,
                    [(0,-.12,0),(0,.91,1),(.64,1.44,2),(1.58,1.42,0),
                     (2.06,.64,0)],[self.off,self.ferrule,self.case],n=2)
                ink.rect(u,v,8.94,6.34,5.52,self.black)
                ink.rect(u,v,7.27,4.81,5.72,self.gray if j!=1 else self.case)
                if (i,j) in [(1,0),(0,3)]:
                    for k in (-1,0,1):
                        a=u+2.21*k
                        ink.patch([(a-1.37,v-2.31),(a-.36,v-2.31),
                                   (a+1.37,v+2.31),(a+.36,v+2.31)],5.88,self.seal)
                ink.rect(x-9.92,v,6.03,4.1,5.18,self.off)
                ink.number(j+1,x-9.92,v,2.32,5.27,self.auxiliary,.141)
        ink.mesh(self.k,self.p,'Service flags')

    def pilot_controls(self):
        # Only the inboard edge enters the pull off the left window.
        self.box('Service plate',0,-208.4,348.5,151,3.05,3.36,self.gray,1.76)
        self.pilot_flags()
        for x,t in [(-148,'AC'),(-108,'DC'),(-68,'TEST')]:
            self.toggle(x,-109.2,t,1 if x< -80 else 0,'ON','OFF',5.05)
        for x,z,h in [(-118,-184,'QTY MON'),(-116,-248,'TEMP MON'),
                      (8,-244,'PRESS MON'),(98,-197,'SUIT TEMP')]:
            self.rotary(x,z,h,-34 if z<-226 else 41,[('A',-34),('B',41)],r=16.86)
        for j,x in enumerate((-56,0,49)):
            self.toggle(x,-172,'QUAD '+str(j+1),1,'OPEN','CLOSE',wide=True)
        for x,z,tag in [(-57,-247,'TEMP'),(153,-175,'MODE'),(153,-245,'GLYCOL'),
                         (100,-262,'PUMP'),(65,-262,'SYS')]:
            self.toggle(x,z,tag,-1 if x>99 else 1,'A','B')
        self.pilot_readouts()

    def pilot_readouts(self):
        """Second course of meters visible on the LMP side in LOOK 26–27.
        Secondary electrical/ECS readings are set dressing, not telemetry."""
        for j,(x,legend,low,high,mark,rails) in enumerate(SERVICE_METERS):
            z=158
            single=len(rails)==1
            w=31.9 if single else 41.75
            self.box('Pilot well',x,z,w-3.75,75,6.9,4,self.seal,1.48)
            self.box('Pilot scale',x,z,w-8.27,68,7.13,.8,self.dial,.33)
            self.bezel('Pilot bezel',x,z,w,77.51,3,0,
                      [(0,2.8,0),(0,8,0),(.63,8.71,1),(2.83,8.71,2),
                       (3.87,6.13,2)],[self.case,self.ferrule,self.off])
            self.cover('Pilot cover',x,z,w-5.77,72,1.9,8.29,self.dialglass,.34)
            self.text(legend,x,z+30,7.22,2.7,self.pale)
            paint=Ink()
            steps=round((high-low)/mark)*5
            for k,needle in enumerate(rails):
                sign=1 if single or k else -1
                offset=7 if single else 12
                paint.rect(x+sign*offset,z-1.5,4,54,7.28,self.pale)
                for i in range(steps+1):
                    big=i%5==0
                    y=z-27+i*51/steps
                    paint.rect(x+sign*(offset-3),y,4.22 if big else 2.2,.52 if big else .36,7.31,self.pale)
                    if sign==1 and big:
                        paint.number(int(low+i/5*mark),x-3.45*single,y,2.76,7.36,self.pale,.135)
                u=x+sign*(offset+3)
                h=z-27+(needle-low)/(high-low)*51
                paint.patch([(u,h-1.8),(u-7*sign,h),(u,h+1.8)],7.75,self.print)
                paint.rect(u-.52*sign,h,.81,4.83,7.84,self.case)
            paint.mesh(self.k,self.p,'Pilot gradations')
        for x in (-165.7,-124,-18.1,154.4):
            self.screw(x,188,3.13,2.39)
            self.screw(x,124,3.13,2.39,True)
        self.box('Meter selector plate',-71.2,66,75.4,78.5,3.72,.87,self.gray,1.03)
        self.screw(-104.4,100.59,3.74,2.34,True)
        self.screw(-38.5,30.77,3.74,2.44)
        for x in (-88,-54):
            self.toggle(x,60,'METER',1 if x==-88 else -1,'A','B',3.72)

    def fit_brace(self,p):
        """Rear mounting clearance in both panels for the cabin's heavy, fixed
        gussets. Their forward corner stands 4.1 mm proud at z +8.7. Split
        only the back of the chassis. Preserve the common edge and face datum."""
        for ob in list(p.children):
            if ob.name.split('.')[1] not in ('Backplate','Enclosure'):continue
            half=max(v.co.z for v in ob.data.vertices)*1000
            edge=14
            h=half-edge
            ob.scale.z=h/(2*half)
            ob.location.z=(edge+h/2)*.001
            if '.Backplate' in ob.name:
                self.box('Inner backbone',-87*self.sign,-141.5,188,311.8,-1,48,self.body,3.86)
            else:
                self.box('Inside cheek',-87*self.sign,-141,186,310.9,0,6,self.face,1.28)
                self.box('Recessed cheek',93.08*self.sign,-209.8,173.84,173.38,0,3.87,self.face,1.16)
                self.box('Stiffener',93*self.sign,-251,175,90,-3.46,7.44,self.body,1.37)
        self.box('Packing above spar',92*self.sign,16.6,177,6.5,4.74,5.07,self.case,.32)
        self.box('Edge pack',self.sign*180.06,-51.6,1.93,154.5,4.84,.61,self.case,.16)
        self.box('Lower packing',self.sign*91,-127.64,176,3.9,4.68,4.88,self.case,.4)
        self.box('Recess liner',-86.44*self.sign,-53.17,186,150.7,4.65,5,self.case,.87)

    def ball_aperture(self,hub):
        """Only the cap inside the bore is seen. Trim hidden material upstream
        of the gusset. The same moving cap, pitch paint and dials persist
        across the cut; the stationary datum follows its own panel."""
        stop=self.k.empty('Bore axis',hub.location+Vector((0,-.050,0)),parent=self.p)
        stop.empty_display_size=.005
        ng=bpy.data.node_groups.new('PANEL_Aperture','GeometryNodeTree')
        for io,nm in [('INPUT','Ball'),('OUTPUT','Cap')]:
            ng.interface.new_socket(name=nm,in_out=io,socket_type='NodeSocketGeometry')
        new=ng.nodes.new
        bind=ng.links.new
        data=new('NodeGroupInput')
        out=new('NodeGroupOutput')
        via=new('GeometryNodeObjectInfo')
        via.transform_space='RELATIVE'
        via.inputs['Object'].default_value=stop
        point=new('GeometryNodeInputPosition')
        dot=new('ShaderNodeVectorMath')
        dot.operation='DOT_PRODUCT'
        bind(point.outputs[0],dot.inputs[0])
        bind(via.outputs['Location'],dot.inputs[1])
        test=new('ShaderNodeMath')
        test.operation='LESS_THAN'
        test.inputs[1].default_value=.05*.02435
        bind(dot.outputs['Value'],test.inputs[0])
        trim=new('GeometryNodeDeleteGeometry')
        trim.domain='POINT'
        bind(data.outputs[0],trim.inputs['Geometry'])
        bind(test.outputs[0],trim.inputs['Selection'])
        bind(trim.outputs[0],out.inputs[0])
        for i in hub.children:
            # Only the rigid gimbal rotation matters here. Changes behind the
            # aperture must not be interpreted as velocity in the stencils.
            i.cycles.use_deform_motion=False
            mod=i.modifiers.new('PANEL_Mask hidden hemisphere','NODES')
            mod.node_group=ng
        for node,x,y in [(data,-70,260),(via,-700,40),(point,-710,170),
                         (dot,-490,130),(test,-285,110),(trim,150,300),(out,360,300)]:
            node.location=(x,y)

    def shield(self,ob):
        """Rolled hem on the cabin side of a low-gloss black glare fence,
        with the attachment flange buried behind the liner."""
        # Rise to meet the curved overhead insert. Ensure clearance to the
        # upper corners of the surrounding shell even at the maximum lean.
        s=self.sign
        x=s*(base.SHIELDS_X-abs(base.PANEL1[0]))*1000
        outline=[(5.48,-288),(61,-288),(76,-283),(113.4,-229.3),
                 (116.5,-216.7),(116.5,243.78),(109.8,267.6),
                 (103.8,277.9),(90,286.65),(5.48,288)]
        # u dimension runs along -Y, v dimension along Z.
        pts=[pos(u,z,d) for u in [-2.5,2.5] for d,z in outline]
        n=len(outline)
        faces=[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]
        faces.extend((i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n))
        me=ob.data.copy()
        me.clear_geometry()
        me.from_pydata(pts,[],faces)
        me.update()
        ob.data=me
        ob.location=pos(x,0,0)
        ob.modifiers[0].width=.00093
        ob.modifiers[0].segments=3
        path=[pos(x,z,d) for d,z in outline[1:-1]]
        self.k.tube('Rolled hem',path,.00273,self.glove,self.p,res=2)
        self.box('Felt gasket',s*181.03,1,3.7,568,11,6.54,self.black,.48)
        self.box('Glare flange',s*187,2,3.56,544,22,16.36,self.off,.83)
        for j in range(RIVET_ROWS):
            z=-247+j*54.97+self.rng.uniform(-1.54,1.54)
            for d in ([16.61,106.64] if j not in (0,RIVET_ROWS-1) else [16.61,65.42]):
                # Countersink the inboard line into the flange. Its felt
                # backing starts 189.1 mm out at the window return.
                self.k.cyl('Flush rivet',pos(s*188.28 if d<20 else s*187.17,z,d),
                           .00243,.00144,self.case,self.p,(0,s*pi/2,0),n=16,bevel=.00023,r2=.00198)
        # Worn edges from the card clip and pressure glove. Warm aluminium
        # where polished, dark anodizing within the breaks.
        for z0,L in [(103.8,13.5),(-162,19.9),(199,4.5)]:
            for i in range(4):
                a=self.rng.uniform(-.41,.78)
                h=L*(1-i*.16)*self.rng.uniform(.26,.91)
                zc=z0+self.rng.uniform(-L*.63,L*.7)
                self.k.tube('Rubbed lip',
                      [pos(x+2.72*sin(a+t*.056)*s,zc+t*h,
                           116.62+2.69*cos(a+t*.056)) for t in [-.5,0,.5]],
                       .00032 if i==0 else .00016,self.burnished if i else self.dull,self.p,res=1)

    def front_panel_rules(self):
        # Grouping and reinforcement lands taken from the panel elevation.
        r=Ink()
        d=3.227
        if self.cdr:
            for outline in [
                    [(-161,172.8),(-161,183.5),(-155,190.1),(-139,190.1)],
                    [(-76,190.1),(-65,190.1),(-59,184.1),(-59,174)],
                    [(-40.5,172.1),(-40.5,189),(-38.1,191.4),(-34,191.4)],
                    [(13.1,191.4),(16.2,191.4),(19.2,188.4),(19.2,173.4)],
                    [(91.9,196.52),(85.3,191.3),(85.3,125),(82.6,122.32),
                     (35.9,122.32),(29.07,127.46),(29.07,182.92)],
                    [(159.2,196.6),(169.6,196.6),(174.18,191.5),(174.18,155.17)],
                    [(12,110.1),(-31,110.1),(-31,98.64),(-51.75,98.64),(-55.21,95.18),
                     (-55.21,36.45),(-51.78,33.02),(-14.05,33.02),(-12.36,35.06),(-10.47,39.4),(-10.47,49.2),(-1.56,49.2)]]:
                r.stroke(outline,.62,d,self.rule)
            # Thin lower edge of the removable contact / X-pointer section.
            r.stroke([(-1.7,49.2),(7.1,49.2),(12.7,54.8),(12.7,91.2)],.64,3.19,self.rule)
            r.stroke([(-174,-33),(-167,-33),(-127,-33),(-124,-36),(-124,-122)],
                     .69,5.16,self.rule)
            r.stroke([(-176,-80),(-129,-80)],.57,5.16,self.rule)
            r.stroke([(157.7,-21),(174.6,-21)],.61,5.16,self.rule)
            r.stroke([(157.7,-63.4),(174.6,-63.4)],.55,5.16,self.rule)
            r.stroke([(32,-98.7),(125,-98.7)],.6,5.15,self.rule)
            for x,z,w in [(-108,127,109),(-10,127,57),(126,132,68)]:
                r.rect(x,z,w,.42,d,self.case)
        else:
            for x in (-164,-24.6):
                r.stroke([(x,14),(x,-122),(x+6,-126)],.71,5.22,self.rule)
            for z in (14.15,-40.3,-86.5):
                r.rect(-95,z,135,.59,5.21,self.rule)
            for x,z in [(-152,-269),(-151,-141),(-8,-144),(155,-224),(41,-276)]:
                self.screw(x,z,3.07,2.58,x==41)
            for x,z in [(-116,-248),(8,-244),(-118,-166),(98,-197)]:
                for t in (-1,1):
                    r.stroke([(x+26*t,z-18),(x+26*t,z+16),(x+20*t,z+22)],
                             .62,3.18,self.rule)
            for x in (-48,29):
                self.box('Velcro backing',x,-208,13.88,14.73,3.61,.83,self.glove,.38)
                self.box('Loop',x,-208,12.9,14.1,4.67,1.54,self.tabs,.53)
        r.mesh(self.k,self.p,'Silkscreen borders')

    def retaining_rails(self):
        # Four actual joining ears below the warning cartridges.
        if self.cdr:
            for x,z in [(-159,196),(-57.5,195.9),(-158,122),(-52,122),
                        (-38.2,122.3),(15.61,122.7),(167,189.43),(167.1,121.3),
                        (30.45,189.95),(88.9,121.1)]:
                self.screw(x,z,3.13,2.66,x in (-57.5,15.61))
        for n,x in enumerate((-110,-31,1,74.53)):
            x+=self.rng.uniform(-.35,.35)
            self.box('Lamp clip liner',x,205.41,12.9,12.59,3.45,3.76,self.seal,.77)
            self.box('Retaining tab',x,205.58,11.8,11.94,4.63,1.26,
                     self.dull if n==1 else self.ferrule,.46,(.016,-.018,.026,-.009)[n])
            self.box('Struck edge',x,204.95,11.68,1.42,5.06,1.11,self.lip,.36)
            self.screw(x,202.55,4.66,2.39,n==1)
        # The grey paint below the dark retaining strips is thin at the
        # strike points of the latch. The lower bank has a deeper left edge.
        a=Ink()
        for xc in (-71,30):
            for t in (-1,1):
                x=xc+t*48.02
                a.rect(x,245,.46,68,6.6,self.case)
                a.rect(x+.44,245,.19,68,6.65,self.lip)
                for i in range(4):
                    z=221.15+i*14
                    a.rect(x,z,.8,.29,6.74,self.ferrule)
            # Slightly ragged compressed seal around a sheared aperture.
            for i in range(83):
                x=xc-45+i*1.07
                t=self.rng.uniform(.16,.59)
                a.patch([(x,205.25-t),(x+1.13,205.37-t),(x+1.1,205.73),(x,205.68)],1.93,self.black)
            for i in range(17):
                x=xc+self.rng.uniform(-45,45)
                z=self.rng.choice([206.89,283.09])+self.rng.uniform(-.28,.25)
                w=self.rng.uniform(.22,1.1)
                a.patch([(x-w/2,z),(x+w*.72,z-.09),(x+.24*w,z+.17),(x-.09*w,z+.13)],
                        6.614,self.lip if i%2 else self.case)
        a.mesh(self.k,self.p,'Frame witness marks')
        if self.cdr:
            # Overlapping lip shadows on the extreme upper corner of row one.
            self.box('Annunciator overhang',-94.25,279.29,44.65,1.11,8.18,3.04,self.glove,.38)
            self.box('Edge flashing',-116.52,266.17,1,26.94,7.03,2.2,self.glove,.36)
            self.box('Clip contact',-44.59,205.8,8.16,.81,6.31,.8,self.lip,.13)

    def edge_fixings(self):
        # Keep six bezel screws on the horizontal rails of each panel. The
        # dimples and washers vary from painted steel to burnished nickel.
        for sign in [-1,1]:
            for j in range(FASTENERS_PER_EDGE):
                x=([-.135,-.01,.132] if sign>0 else [-.143,-.029,.137])[j]*1000
                self.screw(x+self.rng.uniform(-.38,.45),sign*290.33,
                           0,3.05,sign>0 and j==1)
        for t in [-1,1]:
            x=t*173
            self.screw(x,-289.6,0,2.7)
            self.screw(x,283.39,0,2.76,t==-1)
            self.screw(x,146,0 if self.cdr and t<0 else (3.13 if self.cdr else .15),2.29)
        # Panel identification labels on the inboard edge, as in LOOK 26.
        self.box('Rack tab',-self.sign*158.12,-282.52,13.72,18.46,3.76,3.93,self.black,.6)
        numeral=Ink()
        numeral.number('1' if self.cdr else '2',-self.sign*158.12,-282.52,9.94,3.9,self.rule,.184)
        numeral.mesh(self.k,self.p,'Rack numeral')
        for i in [-1,1]:
            self.box('Wear strip',i*178.79,152.2,.87,64,.64,.86,self.case,.15)

    def use_marks(self):
        """Light wear only where the instrument is opened, wiped or touched.
        Millimetre scale. No rust or general spattered 'grunge'."""
        wear=Ink()
        def chip(x,z,depth,size,mat):
            ang=self.rng.uniform(-.3,.3)
            pts=[]
            for j in range(7):
                a=j*tau/7
                u=size*cos(a)*self.rng.uniform(.3,.93)
                v=size*sin(a)*self.rng.uniform(.1,.29)+u*ang
                pts.append((x+u,z+v))
            wear.patch(pts,depth,mat)
        def scuff(x,z,d,scale,mat):
            for _ in range(self.rng.randint(2,6)):
                chip(x+self.rng.uniform(-2,2)*scale,z+self.rng.uniform(-.36,.36),d,
                     self.rng.uniform(.21,.75)*scale,mat)
        for _ in range(28):
            x=self.rng.uniform(-163,159)
            z=self.rng.choice([291.6,-291.9])
            if not any(abs(x-a)<5 for a in [-143,-135,-29,-10,132,137]):
                chip(x,z,.125,self.rng.uniform(.13,.82),self.dull)
        if self.cdr:
            # The small accumulation lies inside the lower lip. A lock varnish
            # witness on one of the nearby fasteners remains unbroken.
            for x0,z0,y0 in [(-108,142.23,8.79),(-71,207.28,6.65),(30,207.38,6.65)]:
                for j in range(RETAINING_GRAINS):
                    x=x0+self.rng.gauss(-18,8)
                    z=z0+self.rng.uniform(-.15,.16)
                    chip(x,z,y0,self.rng.uniform(.09,.59),self.powder)
            scuff(1.1,206.88,6.65,1.33,self.dull)
            for x,z,d in [(-57.5,195.9,3.13),(167.1,121.3,3.13),(49,-199,3.05),
                          (122,-102,5.08)]:
                ang=self.rng.uniform(-1.6,1.6)
                u,v=cos(ang),sin(ang)
                wear.stroke([(x+u*3.06,z+v*3.06),(x+5.44*u,z+v*5.44)],.67,d+.21,self.check)
                wear.stroke([(x+u*1.2,z+v*1.2),(x+2.89*u,z+v*2.89)],.73,d+1.03,self.check)
            for x,z,d in [(51,129.6,9.27),(-69,142.58,8.77),(-121,-237.01,3.17),
                           (-119,191.7,3.19),(23.3,121.98,3.19),(-143,-178.9,3.18),
                           (-136,120.2,3.2),(13.34,23.5,5.25)]:
                scuff(x,z,d,1.21,self.dull)
            for x,z in [(-145,-161),(-112,-262),(-71,-262),(91,-263)]:
                for i in range(4):
                    a=self.rng.uniform(-1,2.5)
                    r=self.rng.uniform(10.41,11.22)
                    wear.stroke([(x+r*sin(a+i*.073),z+r*cos(a+i*.073)) for i in range(5)],
                                self.rng.uniform(.11,.36),3.25,self.dull)
        wear.mesh(self.k,self.p,'Tarnish at retainers')

    def service_wear(self):
        """Traces around the few components pulled from this plate.
        Do not disturb the seeded offsets of the rest of the bench."""
        rng=random.Random(SEED+773)
        marks=Ink()
        def crescent(x,z,d,r,start,arc,w,mat):
            count=1+int(abs(arc)*4)
            for j in range(count):
                a=start+arc*j/count
                b=start+arc*(j+1)/count
                wa=w*rng.uniform(.53,1.15)
                wb=w*rng.uniform(.48,1.07)
                marks.patch([(x+rr*cos(t),z+rr*sin(t)) for rr,t in
                             [(r,a),(r+wa,a),(r+wb,b),(r,b)]],d,mat)
        for x,z,d in [(-112,-262,3.05),(-36,54,3.03),(-145,-161,3.05),
                      (-146.5,-58.2,5.05)]:
            # Faint wide rub and two bright broken teeth at the washer.
            for a in [2.32,-.53]:
                crescent(x,z,d+.039,8.29,a,rng.uniform(.83,1.45),1.86,self.toolmark)
                crescent(x,z,d+.071,8.68,a+.14,.74,.58,self.burnished)
            for j in range(6):
                crescent(x,z,d+.09,rng.uniform(9.41,10.72),rng.random()*tau,
                         rng.uniform(.17,.56),rng.uniform(.13,.33),self.dull)
        # Tool slip and knife-edge where the slotted screws hold the two EL
        # sheets to the backing. A few burrs sit on the shoulder of the seat.
        for x,z,r,d in [(-57.5,195.9,2.66,3.13),(-158,122,2.66,3.13),
                        (-38.2,122.3,2.66,3.13),(15.61,122.7,2.66,3.13),
                        (30.45,189.95,2.66,3.13),(21,109.82,2.33,3.04),
                        (58,109.82,2.33,3.04),(-59.42,107.5,2.81,3.03)]:
            a=rng.uniform(-3.1,3.1)
            crescent(x,z,d+.032,r*1.18,a,3.18,.74,self.toolmark)
            crescent(x,z,d+.05,r*1.25,a+.21,1.42,.26,self.dull)
            crescent(x,z,d+.063,r*1.28,a+1.34,.32,.24,self.lip)
        # Three slotted fasteners near ENG ARM, clear of the raised guard.
        state=self.rng.getstate()
        for x,z in [(-99.4,-274.2),(-125.2,-215),(-17.21,-202.55)]:
            self.screw(x,z,3.05,2.43,z<-245)
        self.rng.setstate(state)
        # Fine scuffs concentrated where the sheet lifts, never across digits.
        for x,z,d,ang in [(-106,123,3.13,.02),(-58,184,3.13,-.94),
                (-128,141,3.13,-.16),(-27,139,3.13,.17),(22,127,3.13,-2.7),
                (41,127,3.13,.14),(-123,-256,3.05,2.83),(-44,42,3.03,2.63),
                (-103,203.32,0,.21)]:
            for j in range(rng.randint(2,4)):
                a=ang+rng.uniform(-.057,.069)
                dx=rng.uniform(-2.6,2.7)
                dz=rng.uniform(-.72,.76)
                length=rng.uniform(3.88,12.24)
                w=rng.uniform(.071,.245)
                xp=x+dx
                zp=z+dz
                m=self.dull if j==0 else self.toolmark
                marks.patch([(xp,zp),(xp+.28*length*cos(a),zp+.28*length*sin(a)-w),
                             (xp+length*cos(a),zp+length*sin(a)),
                             (xp+.55*length*cos(a),zp+.55*length*sin(a)+.36*w)],d+.046+j*.006,m)
        # Black retaining spring ends and the polished seat at each latch.
        for x in [-110,-31,1,74.53]:
            for i in (-1,1):
                u=x+i*4.62
                marks.rect(u,202.55,.67,3.98,4.677,self.case)
                marks.rect(u+i*.35,202.51,.234,3.33,4.69,self.lip)
            crescent(x,202.55,4.676,2.92,rng.uniform(-3,3),2.51,.42,self.case)
        # Small discontinuous tide mark left by the edge of the sealing
        # pad where the lamp cartridges were pressed in and then adjusted.
        for x in (-71,30):
            for side in [-1,1]:
                for j in range(18):
                    u=x+side*50.45
                    v=212+j*3.7
                    w=rng.uniform(.12,.75)
                    marks.patch([(u-side*.88,v),(u+w*side,v-.19),
                                 (u+w*.79*side,v+3.62),(u-side*.9,v+3.83)],.061,self.toolmark)
            for side in [-1,1]:
                for j in range(13):
                    u=x+rng.uniform(-45,45)
                    v=245+side*rng.uniform(37.01,38.34)
                    w=rng.uniform(.39,1.76)
                    marks.patch([(u-w*.4,v-.08),(u+w*.82,v-.16),
                                 (u+w*.61,v+.12),(u-w*.5,v+.15)],6.606,
                                self.dull if j%3 else self.lip)
        # Thin pools of witness lacquer on a few screw seats. Leave most
        # of them clean. Colour only reaches a fraction over the split.
        for x,z,a,d in [(-110,202.55,-2.87,4.63),(30.45,189.95,-1.83,3.13),
                        (-38.2,122.3,.11,3.13)]:
            cs,sn=cos(a),sin(a)
            for start,end,h in ((1.96,2.55,d+.89),(2.6,3.05,d+.34),(3.04,4.07,d+.068)):
                marks.patch([(x+cs*r-sn*t,z+sn*r+cs*t) for r,t in
                              [(start,-.39),(end,-.44),(end+.24,.07),(end,.37),(start,.28)]],
                             h,self.check)
        marks.mesh(self.k,self.p,'Witnesses on removable plates')

    def panel(self,index):
        self.cdr=index==0
        cdr_scale=self.pale
        if not self.cdr:self.pale=self.auxiliary
        self.sign=-1 if self.cdr else 1
        self.p=p=bpy.data.objects['PANEL_C.Panel'+str(index+1)]
        p.location=base.PANEL1 if self.cdr else base.PANEL2
        p.rotation_euler=base.PANEL12_ROT
        remove=[]
        caps=[]
        for ob in p.children:
            label=ob.name.split('.')[1]
            if label=='Glare fence':
                fence=ob
            elif label=='Caution':
                caps.append(ob)
            elif label=='Attitude':
                hub=ob
                remove.extend([c for c in hub.children if '.Pitch' in c.name])
            elif label in ('Driver','Screw','Scale','Index','Roll ring','Attitude bezel'):
                remove.append(ob)
            elif label in ('X pointer','Y pointer','Glass','Tape rim','Tape',
                           'Graduation','Cursor','Nut','Stem','Boot','Tip','Bezel','Selector','Pointer'):
                remove.append(ob)
            elif label=='Label' and ob.data.body!='LUNAR CONTACT':
                remove.append(ob)
            elif label=='Caution legend' or (label in ('MISSION TIMER','EVENT TIMER','HELIUM','FUEL','OXIDIZER')):
                remove.append(ob)
            elif label=='Label' and ob.data.body=='LUNAR CONTACT':
                ob.location=pos(-7.87,97.89,3.24)
                ob.scale.x=.882
        bpy.data.batch_remove(ids=remove)
        self.fit_brace(p)
        self.shield(fence)
        self.deck()
        self.annunciators(caps)
        self.cap_frame()
        self.instruments()
        if self.cdr:
            self.contact_lens()
            self.timers()
            self.counters()
            self.tapes()
            self.engine_controls()
        else:
            self.pilot_controls()
        self.master()
        self.attitude(hub)
        self.front_panel_rules()
        self.retaining_rails()
        self.edge_fixings()
        self.use_marks()
        if self.cdr:self.service_wear()
        self.pale=cdr_scale


def build():
    with base.collection('PANEL') as col:
        root=base.section('PANEL')
        bench=Bench(root)
        finish_materials(bench)
        wiped_paint(bench.gray,root)
        wiped_paint(bench.face,root)
        for index in range(PANEL_COUNT):
            bench.panel(index)
        # Clear unreferenced factory geometry left by the refit.
        for group in (bpy.data.meshes,bpy.data.curves,bpy.data.materials):
            unused=[m for m in group if m.name.startswith('PANEL_') and not m.users]
            if unused:bpy.data.batch_remove(ids=unused)
