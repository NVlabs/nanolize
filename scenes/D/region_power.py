"""001 • Centre pedestal. All shop dimensions below in mm relative to the
transverse power spindle, +X aft. Batch.finish scales the geometry to metres.
The two sets of object origins/keyframes are in metres, like the rig in base.

S1 sees the numbered aft shoulders. S3 reflects the satin forward sides.
To tune their brightness, use the materials drawn / plated and cast respectively.
Do not move the contact ring or animate the group as a whole.
The brushed shutters turn with the stems inside the fixed gate slides.

    shell / quadrant / gate         fixed castings & shutter race
    stem / cap                      POWER_KEYS, matched to REACH
    apron / auxiliary / returns      controls, wiring at the shoulders
"""
from math import sin, cos, atan2, asin, pi, tau, radians
import random
from functools import lru_cache

import bpy
from mathutils import Vector, Matrix

import base
import shared
import craft

SEED = 37604
SPINDLE = base.POWER_PIVOT
TOP = (base.LEVER_TOP - SPINDLE) * 1000
CHANNELS = tuple(y*1000 for y in base.LEVER_Y)
THETA = atan2(TOP.x, TOP.z)
R = (base.GATE_TOP - SPINDLE.z)*1000
Z = (base.PED_Z - SPINDLE.z)*1000
FLOOR = (base.FLOOR - SPINDLE.z)*1000
FWD, AFT = ((x-SPINDLE.x)*1000 for x in base.PED_X)
SIDE = base.PED_Y*1000
JOIN = (base.P_BOTTOM - SPINDLE.z)*1000
CAP_R, CAP_W = base.LEVER_RADIUS*1000, base.LEVER_WIDTH*1000
# Controls on the audio and experimental radio panels. The arrangements
# follow the hardware photograph. Captions and wheel settings are staged.
KEY_ROWS = ((-455,(-137,-75,-47,48,76),('INT','VHF 1','VHF 2','HF 1','HF 2')),
            (-399,(-153,-128,-103,-78,-53),('1','2','3','4','R')))
KNOBS = ((-395,0,17,-.033),(-398,121,11,-.98),(-398,166,11,.65),
         (-255,-174,12,-.32),(-255,-126,12,1.40),(-207,-150,9,.85),
         (-201,132,13,-.56),(-194,173,10,.115))
TOGGLES = ((-504,-143),(-504,-111),(-504,-79),(-504,-39),(-504,-7),(-504,25),
           (-208,-179),(-208,-121),(-241,115.5),(-241,186))
PANELS = ((-441,0,186,409), (-249,-150,177,95), (-242,151,194,98))
LEGENDS = ((-455,138,'ECOUTE'),(-366,-101,'EMISSION'),(-325,-150,'VHF 1'),
           (-176,-149,'VOL'),(-326,151,'VHF 2'),(-161,150,'TEST'))
RECEIVERS = ((-296,-150,'12460'),(-291,151,'12830'))
SCARRED = (1,7,8)
FRAME_BOLTS = (-519,-352,-115,134,315,516,768)
LIFT = (-300.2,74.5)       # stowed pull on the starboard edge of the radio hatch
X0,Y0,SHEET_W,SHEET_H,DPM = -608,-240,1024,480,3  # mm, px/mm
N_GATE = 30
N_GRIP = 64
N_FLUTES = 18
N_INDEX = 9
SHUTTERS = ('shutter','satin','wiped','dulled')
SHUTTER_HALF = 9.02
SLIDE_HALF_X, SLIDE_HALF_Y = 70., 10.
SLIDE_DPM = 8
FRONT_TILT, SIDE_TILT = radians(13.5), radians(7.25)
N_TIES = 2                  # per return
X, Y, UP = Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))
I = Matrix.Identity(3)
def rx(a): return Matrix.Rotation(a,3,'X')
def ry(a): return Matrix.Rotation(a,3,'Y')
def rz(a): return Matrix.Rotation(a,3,'Z')
def pt(x,y,z): return Vector((x,y,z))
def point(a, y, r=R):
    return pt(r*sin(a),y,r*cos(a))


def finishes():
    mats = {key:shared.finish(key, 'POWER_') for key in
            ('rack','loom','chrome','steel','gasket','rubber','alloy')}
    def paint(key, col, rough, metal=.05, coat=0, var=0):
        m = bpy.data.materials.new('POWER_'+key)
        m.use_nodes = True
        m.diffuse_color = shared._linear(col)
        p = craft.principled(m)
        p.inputs['Base Color'].default_value = m.diffuse_color
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal
        p.inputs['Coat Weight'].default_value = coat
        p.inputs['Coat Roughness'].default_value = .235
        if var:
            craft.vary(m,hue=.009,value=var,rough=.092,scale=57,seed=.03*len(mats))
            nt=m.node_tree
            # Offset spatial mottling in object coordinates. No swimming texture
            # as the caps move, no four copies of one pattern.
            rnd=next(n for n in nt.nodes if n.type=='OBJECT_INFO')
            for mp in [n for n in nt.nodes if n.type=='MAPPING']:
                shift=nt.nodes.new('ShaderNodeVectorMath')
                shift.operation='MULTIPLY_ADD'
                shift.inputs[1].default_value=(.0751,.144,.062)
                shift.inputs[2].default_value=mp.inputs['Location'].default_value
                nt.links.new(rnd.outputs['Random'],shift.inputs[0])
                nt.links.new(shift.outputs[0],mp.inputs['Location'])
        mats[key] = m
    paint('slate','#555F69',.445,.19,.08,.14)
    paint('baked','#666C74',.43,.12,.08,.12)
    paint('cover','#464F58',.47,.15,.06,.12)
    paint('trim','#363A41',.4,.32,.05,.16)
    paint('well','#131217',.64)
    paint('grease','#241E1C',.30,.15)
    paint('oxide','#332D29',.46,.45)
    paint('steelBlue','#87898A',.35,.75,.07,.12)
    paint('nickel','#C4C4BE',.275,.64,.04,.08)
    paint('phenolic','#191821',.32,.03,.2,.08)
    paint('sloe','#381F25',.30,.03,.24,.10)
    paint('ivory','#E5DBBD',.318,.04,.16,.10)
    paint('bone','#C1B79C',.37,.025,.09,.11)
    paint('letter','#AFB3AB',.47)
    paint('red','#7D3237',.397,.095,.13,.13)
    paint('redPrimer','#A45C52',.511,.083)
    paint('chalk','#B5AAA0',.512,.11)
    paint('screenInk','#BEB7A3',.46,.021)
    paint('oldLegend','#918476',.52,.03)
    paint('graphite','#4E4B49',.371,.11,.13)
    paint('crazed','#BBAE8F',.383,.015,.125)
    paint('testSleeve','#6B443F',.341,.037,.135)
    paint('faded','#AC5251',.46,.08)
    paint('bakeliteGloss','#543637',.175,.047,.45)
    paint('barGloss','#493D3A',.22,.036,.38)
    paint('gripOuter','#48262A',.339,.025,.3)
    paint('gripInner','#353337',.31,.072,.29)
    craft.principled(mats['gripInner']).inputs['Coat Roughness'].default_value=.184
    paint('ferrule','#ACA795',.229,.65,.06)
    paint('agedBrass','#A88459',.376,.57,.05)
    paint('linen','#E5CB91',.37,.025,.15)
    paint('stained','#B79662',.398,.023,.10)
    paint('blackFibre','#342B2B',.434,.12,.05)
    paint('parchment','#DDCFB4',.276,.04,.17)
    paint('rub','#908D83',.32,.67,.12,.10)
    paint('score','#595855',.41,.51,.08,.19)
    paint('screen','#23262A',.36,.08,.18,.09)
    paint('scale','#303135',.32,.14,.24,.12)
    paint('dry','#514D48',.64,.05,0,.18)
    paint('cord','#823535',.47,.03,.034,.09)
    paint('harness','#7B3830',.47,.054,.09,.13)
    paint('ribInset','#1F1D1F',.49,.078,.035)
    paint('wornRib','#55463E',.386,.037,.042)
    paint('picker','#8A8C8B',.389,.72,.054)
    brushed(mats['picker'],(122.,972.,993.),.113)
    paint('boot','#212127',.391,.05,.065)
    paint('cast','#AFAFB4',.307,.759,.03)
    paint('drawn','#D9D8D5',.287,.83,.04)
    paint('plated','#D5D5D3',.257,.79,.085)
    paint('shutter','#838585',.379,.70,.025)
    paint('satin','#777576',.548,.57,.016)
    paint('wiped','#96958F',.412,.69,.02)
    paint('dulled','#67696D',.46,.69,.02)
    paint('edgeAlloy','#D4CFC2',.313,.48,.08)
    paint('lipNickel','#C5C8C7',.31,.63,.07)
    paint('cadmium','#D6D4CA',.311,.456,.045)
    paint('wiperOil','#221B18',.232,.19,.21)
    paint('tar','#1D1716',.428,.09,.05)
    for key,scale,d in (('drawn',(1100,1250,84),.049),('cast',(740,806,147),.098),('plated',(935,1050,306),.048),
                        ('shutter',(80,1400,78),.12),('satin',(93,1200,114),.134),
                        ('wiped',(74,1560,59),.08),('dulled',(65,1134,85),.115)):
        brushed(mats[key],scale,d)
    palm=handling_atlas()
    for key in ('gripInner','gripOuter'):
        handling_finish(mats[key],palm,True)
    for key in ('plated','drawn','cast'):
        handling_finish(mats[key],palm)
    tracks=slide_wear()
    for lane,key in enumerate(SHUTTERS):
        race_finish(mats[key],tracks,lane)
    metal_axis(mats['drawn'],(0.,0.,1.),.875)
    metal_axis(mats['plated'],(0.,1.,0.),.42)
    # Thin acetate over the lower selector barrels. A single optical
    # surface, clear enough to pass the light from the windows.
    paint('acetate','#303638',.158)
    m=mats['acetate']
    nt=m.node_tree
    film=nt.nodes.new('ShaderNodeBsdfTransparent')
    film.location=(0,220)
    film.inputs[0].default_value=(.98,.984,.992,1)
    layer=nt.nodes.new('ShaderNodeMixShader')
    layer.location=(392,160)
    layer.inputs[0].default_value=.18
    nt.links.new(film.outputs[0],layer.inputs[1])
    nt.links.new(craft.principled(m).outputs[0],layer.inputs[2])
    out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    out.location=(618,154)
    nt.links.new(layer.outputs[0],out.inputs[0])
    paint('selectorSteel','#76787A',.409,.67,.04,.09)
    paint('china','#EDE8D8',.43,.0,.065,.055)
    paint('cream','#DBCEAE',.385,.012,.12,.09)
    paint('stamping','#292223',.51)
    mask=enamel_use()
    for key in ('baked','slate','cover'):
        worn_paint(mats[key],mask)
        orange_peel(mats[key])
    return mats



def handling_atlas():
    """One UV strip per handle and per stem. Distances in mm on the
    developed resin barrel or tangent plane of the brightwork. Red holds
    the finger pads, green the drag marks, blue the grime at the stops."""
    import numpy as np
    rng=np.random.default_rng(SEED+53)
    rf=rng.uniform
    w,h=36*4,108*4
    sheet=np.zeros((h,8*w,4),dtype=np.float32)
    sheet[:,:,3]=1.
    y=(np.arange(w,dtype=np.float32)[None,:]+.5)/4-18
    height=(np.arange(h,dtype=np.float32)[:,None]+.5)/4
    for j in range(8):
        grip=j<4
        z=height-29 if grip else height+57
        field=sheet[:,j*w:(j+1)*w,:3]
        def brush(c,v,r,s,angle,amp,channel=0,whorl=False):
            # Each pressure oval leaves an incomplete print. Break the
            # rings along a pressure gradient and wipe in one direction.
            u=(y-c)*cos(angle)-(z-v)*sin(angle)
            a=(y-c)*sin(angle)+(z-v)*cos(angle)
            d=(u/r)**2+(a/s)**2
            t=amp*np.minimum(1.,np.maximum(0.,(1.-d)*1.4))**.86
            if whorl:
                q=np.sqrt(((u+.085*a+.19*np.sin(.8*a))*.97)**2+
                          ((a-.25*u+.42*np.sin(.47*u))*.68)**2+.21)
                ridge=(1.+np.sin(q*12.91+.041*q*q))*.5
                t*=.66+.34*ridge**.55
            field[:,:,channel]+=t
        if grip:
            # Warm dull rub on the rear roll, thinning towards the crown.
            u,v=((-4,8),(1,15),(-3,10),(4,13))[j]
            brush(u,v,14,27,.23-j*.16,(.77,.63,.49,.92)[j],0,True)
            brush(u-4,v+6,8,20,-.48,.56)
            if j==2:
                brush(2,6,8,11,.42,.79,0,True)
                brush(-3,3,8.5,1.27,-.12,.48,1)
                brush(7,3.92,2.21,1.03,.17,.29,1)
            brush(u+rf(-2,5),v-9,9,10,.26,.47,0,True)
            brush(-u*.3,38,10,15,rf(-.7,.7),.42,0,True)
            for a in (-1,1):
                brush(a*11.7,9,1.82,36,.008,.88,2)
                brush(a*11.66,45,1.65,24,.012,.76,2)
            for _ in range(14):
                brush(rf(-11,11),rf(-3,25),rf(.10,.46),rf(2,9),
                      rf(-.48,.29),rf(.16,.68),1)
            brush(-10 if j!=2 else 9.2,6,1.4,9,.07,.38,1)
        else:
            # A few overlapped partial prints, smeared by a thumb pressing
            # the paddle. The darkest mark sits against the retaining cup.
            a=(-.23,.37,.41,-.18)[j-4]
            for v in (82,99,117,135):
                c=rng.choice((-6,5))+rf(-2,2)
                brush(c,v+rf(-3,3),rf(6.8,11.8),rf(9,18),a+rf(-.4,.4),
                      rf(.56,1.03),0,True)
                brush(-c,v+rf(-7,3),rf(2,5.3),rf(4,9),-a,rf(.17,.54))
            for v in (73,106,127,143):
                brush(rf(-3,3),v,11,rf(1.6,3.66),rf(-.2,.2),rf(.4,.85),2)
            for _ in range(19):
                brush(rf(-8.2,8.2),rf(70,146),rf(.12,.64),rf(2,7),
                      rf(-.31,.57),rf(.17,.82),1)
        field*=rng.uniform(.78,1.17,(h,w,1)).astype(np.float32)
        np.clip(field,0,1,out=field)
    im=bpy.data.images.new('POWER_Palm_and_thumb',width=8*w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(sheet.ravel())
    im.update()
    im.pack()
    return im


def handle_uv(ob,i,grip):
    """Keep the service marks on the moving component in the saved file."""
    import numpy as np
    me=ob.data
    co=np.empty(len(me.vertices)*3,'f')
    me.vertices.foreach_get('co',co)
    x,y,z=co.reshape(-1,3).T*1000
    u=(i-1+(0 if grip else 4)+(y+18)/36)/8
    if grip:
        v=((np.arctan2(z,x)+pi/2)%tau-pi/2)*CAP_R+29
    else:
        v=z-57
    ids=np.empty(len(me.loops),np.int32)
    me.loops.foreach_get('vertex_index',ids)
    coords=np.stack((u,np.clip(v/108,.004,.996)),1)[ids]
    # Place the unwrap seam underneath, out of the palm's path.
    uv=me.uv_layers.new(name='POWER_Handling')
    uv.data.foreach_set('uv',coords.astype('f').ravel())
    me.update()


def handling_finish(mat,atlas,resin=False):
    """Prints scatter the plated reflection. The same pressure burnishes
    the moulded grips and exposes the lighter grain of their filler."""
    nt=mat.node_tree
    link=nt.links.new
    p=craft.principled(mat)
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    uv=node('UVMap',-1490,704)
    uv.uv_map='POWER_Handling'
    tex=node('TexImage',-1250,702)
    tex.image=atlas
    tex.extension='CLIP'
    link(uv.outputs[0],tex.inputs[0])
    mask=node('SeparateXYZ',-925,705)
    link(tex.outputs[0],mask.inputs[0])
    colors=(('#735A59','#B2A291','#241A1A') if resin else
            ('#89827A','#E6DFD1','#48382C'))
    changes=(-.116,.108,.114) if resin else (.213,-.122,.13)
    def source(slot):
        return slot.links[0].from_socket if slot.is_linked else None
    col=source(p.inputs['Base Color'])
    rough=source(p.inputs['Roughness'])
    for j,(color,shift) in enumerate(zip(colors,changes)):
        mix=node('MixRGB',-724+202*j,698)
        link(mask.outputs[j],mix.inputs[0])
        if col is None: mix.inputs[1].default_value=mat.diffuse_color
        else: link(col,mix.inputs[1])
        mix.inputs[2].default_value=shared._linear(color)
        col=mix.outputs[0]
        change=node('Math',-725+202*j,458)
        change.operation='MULTIPLY_ADD'
        link(mask.outputs[j],change.inputs[0])
        change.inputs[1].default_value=shift
        if rough is None: change.inputs[2].default_value=p.inputs['Roughness'].default_value
        else: link(rough,change.inputs[2])
        rough=change.outputs[0]
    link(col,p.inputs['Base Color'])
    link(rough,p.inputs['Roughness'])


def slide_wear():
    """Tracks left by the two wipers on each stainless shield. Offset,
    length and pressure are particular to each channel. R is clean metal,
    G is grease along the edges, B is how much the surface has dulled.
    One small non-repeating packed map moves with the four shutters."""
    import numpy as np
    rng=np.random.default_rng(SEED+701)
    w,h=int(2*SLIDE_HALF_X*SLIDE_DPM),int(2*SLIDE_HALF_Y*SLIDE_DPM)
    sheet=np.ones((h*len(SHUTTERS),w,4),np.float32)
    x=(np.arange(w)[None,:]+.5)/SLIDE_DPM-SLIDE_HALF_X
    y=(np.arange(h)[:,None]+.5)/SLIDE_DPM-SLIDE_HALF_Y
    # A bright rub is always paired with the thin dark trail at its edge.
    # Travel projected onto the local X axis. The heel hides the central 28 mm.
    for i,(path,end,width) in enumerate(((-4.91,54,1.64),(3.9,46,1.28),
                                        (-2.91,64,1.22),(5.34,59,1.44))):
        tab=sheet[i*h:(i+1)*h]
        jitter=rng.uniform(-1.,1.,(h,w))
        def line(mid,r,stop,feather):
            t=y-mid-.14*np.sin(x*.081+2*i)
            edge=stop-x+.4*jitter
            return np.exp(-((t/r)**2))*np.clip(.5+edge/feather,0,1)
        rub=line(path,width,end,10)*1.31
        # Lubricant is squeezed down one edge of the rolling contact.
        soil=line(path+width*1.55,width*.70,end-1,8)*1.05
        haze=line((1.3,-1.7,4.2,-4.7)[i],(2.9,5.1,2.7,3.9)[i],67,16)*.56
        for s in (-1,1):
            thickness=rng.uniform(1.24,2.59)
            distance=SHUTTER_HALF-s*y
            smear=np.clip(1.25-distance/thickness+.09*jitter,0,1)
            soil+=smear*(.95+.14*np.cos(.22*x+i)+.12*jitter)
            # A bead where the last stroke stopped, elongated in the
            # direction of the wipe. Nested against the dark boundary.
            crescent=(.49-(distance-thickness)*.04)
            soil+=np.exp(-((x-end-crescent*distance)/2.21)**2)*np.clip(1.-distance/4.6,0,1)
            rub+=line(s*(SHUTTER_HALF-thickness-.53),rng.uniform(.27,.98),
                      rng.uniform(38,63),6)*.76
        for _ in range(42):
            mid=rng.choice((path,path,0.,6.35,-6.35))+rng.normal(0.,1.24)
            width0=rng.uniform(.04,.32)
            head=rng.uniform(22,63)
            mark=line(mid,width0,head,rng.uniform(1.,8.))
            mark*=np.clip((x-head+rng.uniform(7,57))/3.,0.,1.)
            if rng.random()<.73: rub+=mark*rng.uniform(.14,.94)
            else: soil+=mark*rng.uniform(.09,.58)
        # Reversing the control leaves a broken bow of lubricant at
        # the end of the stroke. The centre of the second slide has
        # clouded over, while the third has been wiped almost clean.
        stop=(41.6,29.7,53.8,36.5)[i]
        dx=x-stop-(.31,-.11,.26,-.35)[i]*y+.043*y*y
        width0=(1.42,2.36,.67,1.04)[i]
        press=np.clip(.64+.33*np.sin(1.08*y+i)+jitter*.24,0,1)
        soil+=np.exp(-((dx+.31*jitter)/width0)**2)*press*(.67,.95,.39,.81)[i]
        rub+=np.clip((-dx-1.3)/3,0,1)*line((-2.1,5.4,.1,-4.5)[i],
                                           (2.3,1.18,2.67,1.7)[i],stop,5)*.48
        haze+=np.clip((dx+4)/9,0,1)*(.38,.61,.15,.43)[i]
        haze*=1.-np.clip(rub+soil,0.,1.)
        for j,mask in enumerate((rub,soil,haze)):
            tab[:,:,j]=np.clip(mask*(1+jitter*.24),0.,1.)
    im=bpy.data.images.new('POWER_Travels',width=w,height=len(sheet),alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(sheet.ravel())
    im.update()
    im.pack()
    return im


def race_finish(mat,sheet,lane):
    nt=mat.node_tree
    link=nt.links.new
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    p=craft.principled(mat)
    uv=node('VectorMath',-1470,658)
    uv.operation='MULTIPLY_ADD'
    n=len(SHUTTERS)
    uv.inputs[1].default_value=(500./SLIDE_HALF_X,500./(n*SLIDE_HALF_Y),0.)
    uv.inputs[2].default_value=(.5,(lane+.5)/n,0.)
    tc=next(a for a in nt.nodes if a.type=='TEX_COORD')
    link(tc.outputs['Object'],uv.inputs[0])
    tex=node('TexImage',-1260,656)
    tex.image=sheet
    tex.extension='CLIP'
    link(uv.outputs[0],tex.inputs[0])
    rgb=node('SeparateXYZ',-940,665)
    link(tex.outputs[0],rgb.inputs[0])
    rough=p.inputs['Roughness'].links[0].from_socket
    last=None
    for j,(tone,diff) in enumerate((('#E3DBCA',(-.079,-.063,-.084,-.058)[lane]),
                                     ('#211A15',.124),('#545456',.137))):
        w=rgb.outputs[j]
        dye=node('MixRGB',-770+j*198,570)
        link(w,dye.inputs[0])
        if last is None: dye.inputs[1].default_value=mat.diffuse_color
        else: link(last,dye.inputs[1])
        dye.inputs[2].default_value=shared._linear(tone)
        last=dye.outputs[0]
        bias=node('Math',-705+j*199,340)
        bias.operation='MULTIPLY_ADD'
        link(w,bias.inputs[0])
        bias.inputs[1].default_value=diff
        link(rough,bias.inputs[2])
        rough=bias.outputs[0]
    link(last,p.inputs['Base Color'])
    link(rough,p.inputs['Roughness'])
    # The rubbed strip catches a diffuse shoulder as well as a tight
    # reflection on its shaved outer edge.
    scatter=node('Math',-405,811)
    scatter.operation='MULTIPLY_ADD'
    link(rgb.outputs[0],scatter.inputs[0])
    scatter.inputs[1].default_value=-.23
    scatter.inputs[2].default_value=p.inputs['Metallic'].default_value
    link(scatter.outputs[0],p.inputs['Metallic'])
    metal_axis(mat,(1.,0.,0.),(.62,.24,.69,.43)[lane])


# Contact on upward-facing paint. These channels are drawn in the same mm
# coordinates as the castings, once, in memory. No files to resolve on the farm.
def enamel_use():
    """Three masks in one packed image: finger polish, soil, exposed substrate."""
    import numpy as np
    rng=random.Random(SEED+92)
    rf=rng.uniform
    w,h=SHEET_W*DPM,SHEET_H*DPM
    image=np.zeros((h,w,4),np.float32)
    image[:,:,3]=1.
    def mark(layer,x,y,rx,ry,value,ang=0,power=1.65,ring=0):
        # Blurred ellipse, narrow annulus or pointed gouge, in millimetres.
        # Limit evaluation to its local bounding box.
        c,s=cos(ang),sin(ang)
        a=(abs(c)*rx+abs(s)*ry)*(1+ring)
        b=(abs(s)*rx+abs(c)*ry)*(1+ring)
        l,r=max(0,int((x-X0-a)*DPM)),min(w,int((x-X0+a)*DPM)+1)
        d,u=max(0,int((y-Y0-b)*DPM)),min(h,int((y-Y0+b)*DPM)+1)
        if l>=r or d>=u: return
        xx=(np.arange(l,r,dtype=np.float32)[None,:]+.5)/DPM+(X0-x)
        yy=(np.arange(d,u,dtype=np.float32)[:,None]+.5)/DPM+(Y0-y)
        dist=((c*xx+s*yy)/rx)**2+((c*yy-s*xx)/ry)**2
        if ring: dist=((np.sqrt(dist)-1)/ring)**2
        image[d:u,l:r,layer]+=value*np.maximum(0.,1.-dist)**power
    def abrasion(x,y,length,width,ang,amount):
        # Intermittent scratches. A dark groove and a narrow displaced return.
        mark(1,x,y,length,width*1.22,amount*.92,ang,.49)
        x-=sin(ang)*width*.68
        y+=cos(ang)*width*.68
        mark(2,x,y,length*.98,width*.41,amount,ang,.63)
        for k in range(3):
            d=rf(-.9,.9)*length
            mark(2,x+cos(ang)*d,y+sin(ang)*d,rf(.04,.4)*length,
                 width*rf(.18,.77),amount*rf(.24,.8),ang+rf(-.061,.061),.54)
    def cluster(x,y,major,minor,ang,count,strength):
        for _ in range(count):
            mark(2,rng.gauss(x,major),rng.gauss(y,minor),rf(.43,3.5),rf(.24,.9),
                 rf(.25,strength),ang+rf(-.52,.52),.39)
    def seat(x,y,r):
        mark(1,x,y,r*1.9,r*1.9,rf(.52,1.35))
        mark(1,x,y,r,r,rf(.31,.74),ring=.32)
        if rng.random()<.63:
            a=rf(0,tau)
            abrasion(x+r*cos(a),y+r*sin(a),rf(1,4.1),rf(.26,.87),a+.73,rf(.38,.92))
    # Compressed dirt at panel seams and beneath heads.
    for x,y,w0,d0 in (*PANELS,(-12,151,239,45),(71,0,38,187),(-71,0,38,187)):
        for t in (-1,1):
            mark(1,x,y+t*d0/2,w0*.61,5.8,rf(.66,1.1))
            mark(1,x+t*w0/2,y,6.1,d0*.62,rf(.68,1.05))
            for s in (-1,1):
                if (x,y,w0,d0) in PANELS:
                    seat(x+s*(w0/2-9),y+t*(d0/2-9),4.33)
    for side in (-1,1):
        for x in FRAME_BOLTS: seat(x,side*216,3.65)
        for y in CHANNELS: seat(66*side,y,3.96)
        seat(21,111.7*side,15.5)
        mark(0,21,111.7*side,41,27,.47,.28*side)
        mark(1,0,94*side,77,5.9,.95)
        mark(1,0,225*side,600,7,.78)
        for _ in range(28):
            abrasion(rf(-208,190),side*rf(220,226),rf(1,20),rf(.34,.94),rf(-.04,.04),rf(.19,.72))
    for x,y,r,a in KNOBS:
        # Clean sweeps made by fingertips. Broken arcs where a ring caught.
        seat(x,y,r+5)
        mark(0,x,y,r+7,r+7,rf(.5,.94),ring=.55)
        for _ in range(5):
            phase=a+rf(-.7,.74)
            l=r+rf(5.13,8.82)
            abrasion(x+l*cos(phase),y+l*sin(phase),rf(1,5.1),rf(.23,.68),
                     phase+pi/2,rf(.13,.44))
    for x,y in TOGGLES: seat(x,y,8.53)
    for x,ys,names in KEY_ROWS:
        for y in ys:
            mark(1,x,y,23,19,.75)
            mark(0,x+13,y+rf(-2,2),20,13,.47,.05)
    # Through the years, tools drum on the lacquer on either side of
    # the central row. These gouges end at interruptions in the pressing.
    for x,y in ((-2,78),(-27,-85),(39,86),(-64,-52),(14,-106)):
        for j in range(10):
            abrasion(rng.gauss(x,5),rng.gauss(y,3),rf(.86,6.98),rf(.21,.84),
                     rng.gauss(.2,.24),rf(.11,.41))
    # Most rubbed: trailing edge of quadrant, rounded edge of the right shoe.
    for y in (-46,61):
        cluster(87.45,y,1.4,8.3,1.52,31,.94)
        mark(0,88,y,26,47,.61)
    cluster(-23,171.91,15,.74,.024,32,.93)
    for i in range(18):
        abrasion(rf(-74,84),rf(164,172),rf(2.7,14),rf(.31,.8),rf(-.15,.14),rf(.22,.63))
    # Work marks track the returning wrist. Keep the centre of the
    # unused aft panel painted and quiet.
    for x,y,angle in ((99,-68,.17),(41,-157,-.7),(113,42,-.46),(-388,83,.39),
                      (-386,-170,1.2),(-130,167,-.86),(-204,172,.36)):
        mark(0,x,y,rf(72,117),rf(31,48),rf(.36,.72),angle)
        for _ in range(11):
            u,v=rng.gauss(x,21),rng.gauss(y,12)
            half=rf(2.6,15.9)
            scratch_angle=angle+rf(-.74,.28)
            for seam in (-58,58,90):
                if abs(v)<98 or abs(seam)==58:
                    half=min(half,(abs(seam-u)-1.3)/max(.1,abs(cos(scratch_angle))))
            if half>1.5:
                abrasion(u,v,half,rf(.33,.84),scratch_angle,rf(.15,.56))
    # Flecks of raw metal in the chipped corners, not all across the faces.
    for x,y in ((-159,-125),(-148,176),(-438,-203),(-359,202),(-350,65),(-345,-62)):
        cluster(x,y,1.53,4.33,1.46,18,.83)
    # The hand brushes the near edge from port. Away from the lip the
    # enamel is polished, with most of the metal still under the paint.
    for x,y,angle in ((51,-140,-.81),(85,-82,-.44),(93,49,-.67)):
        for j in range(14):
            a=angle+rf(-.19,.17)
            u,v=rng.gauss(x,8),rng.gauss(y,12)
            mark(0,u,v,rf(14,45),rf(2.2,9.1),rf(.058,.195),a)
            mark(1,u-3,v+2,rf(6,22),rf(2.1,9.1),rf(.042,.128),a)
        for j in range(8):
            u,v=rng.gauss(x,8),rng.gauss(y,9)
            a=angle+rf(-.18,.22)
            length=min(rf(3,19), min(abs(u-k) for k in (58,90))*.98/abs(cos(a)))
            if length>1: abrasion(u,v,length,rf(.52,.99),a,rf(.27,.71))
    for x,y in ((66,54),(-66,-18),(66,-54),(35,84),(35,-84)):
        # Tool passes have chewed up the outer paint at the seating.
        a=rf(.2,5.98)
        mark(1,x,y,4.7,4.7,.72,ring=.24)
        for j in range(13):
            v=rng.gauss(a,.33)
            r=rf(3.9,5.12)
            mark(2,x+r*cos(v),y+r*sin(v),rf(.6,1.7),rf(.29,.84),
                 rf(.29,.88),v+1.41,.41)
    for y in (-111.7,111.7):
        # Dirty rim just back of the flange, wiped‐clean patch on its outer side.
        mark(1,21,y,16.73,16.73,.94,ring=.17)
        for j in range(17):
            a=rng.gauss(.36 if y>0 else -1.61,.47)
            r=rf(16.42,19.15)
            abrasion(21+r*cos(a),y+r*sin(a),rf(1.3,4.2),rf(.32,.91),a+1.65,rf(.29,.85))
    # The rack has been taken out. Flecks are worst at the two right-hand
    # corners, where the retaining strap comes off, and by the mixer.
    for x,y in ((-348.9,164),(-349.5,31),(-351.2,-136),(-403.5,202),
                (-146.9,173),(-155.8,103),(-365.4,-202)):
        side=abs(y)>192 or x==-155.8
        a=0 if side else 1.57
        cluster(x,y,5.4 if side else 1.6,1.7 if side else 6.2,a,23,.86)
        for _ in range(7):
            u,v=rng.gauss(x,1.7),rng.gauss(y,1.7)
            abrasion(u,v,rf(2.7,8),rf(.38,.98),a+rf(-.23,.12),rf(.37,.76))
    for idx in (0,1,2,6,7):
        x,y,r,a=KNOBS[idx]
        # Split arcs rubbed through next to the bakelite skirts.
        rr=r+5.31
        for _ in range(29):
            d=rng.gauss(a,.54)
            radius=rr+rf(-.6,1.15)
            mark(2,x+radius*cos(d),y+radius*sin(d),rf(.76,2.6),rf(.28,.92),
                 rf(.22,.66),d+1.51,.71)
        mark(1,x,y,rr+2.2,rr+2.2,.38,ring=.22)
    for x,y,a in ((-427,-118,.86),(-411,-35,.91),(-390,152,-.6),
                  (-448,13,-.37),(-351,80,.73),(-287,171,.8)):
        mark(0,x,y,31,23,.44,a)
        for _ in range(12):
            u,v=rng.gauss(x,5.79),rng.gauss(y,8.81)
            mark(1,u,v,rf(3,16),rf(.91,5.1),rf(.05,.23),a+rf(-.28,.18))
        for _ in range(5):
            abrasion(rng.gauss(x,3.4),rng.gauss(y,4.1),rf(3,11),rf(.34,.82),
                     a+rf(-.36,.3),rf(.32,.8))
    # Thirty-six sleeve and tool scuffs, clustered on four contact edges.
    # Each is a dull broken groove, polished back to bright metal in spots.
    # Keep the larger intervals between the corner catches painted.
    for x,y,a,n,spread in ((-349.9,-114,1.56,7,32),(-350.1,42,1.51,5,16),
                           (-146.7,127,1.61,5,14),(83.6,-58,1.85,7,19),
                           (74.5,85,.40,4,5),(67,170.4,-.09,8,29)):
        for j in range(n):
            f=rf(-spread,spread)
            u=x+f*cos(a)+rng.gauss(0,1.83)
            v=y+f*sin(a)+rng.gauss(0,2.06)
            l=rf(3.3,10.2) if j else rf(10.3,18.8)
            amount=.43 if x==74.5 else 1.
            radius=rf(.68,1.91)*(.77 if x==74.5 else 1.)
            angle=rng.gauss(a,.17)
            abrasion(u,v,l,radius,angle,rf(.56,.96)*amount)
            mark(0,u,v,l*1.74,4*radius,.61,angle)
            mark(2,u+rf(-.98,.98),v+.81,l*.46,radius*.89,rf(.37,.84)*amount,angle,.48)
    # Dirt lies on the still paint in the corners of the access panels.
    # Repeated openings leave small bright noses at the screw recess.
    for x,y in ((-348,102),(-145,199),(-146,107),(-328,193),(-501,-157),
                (-89,87),(86,-88),(82,89),(101,157),(113,-136)):
        q=.27 if x==113 else 1.
        mark(1,x,y,rf(13,27),rf(7,18),rf(.36,.74)*q,rf(-.7,.83))
        mark(1,x,y,rf(7,13),rf(6,13),rf(.12,.42)*q,rf(-.44,.18))
        for j in range(11):
            mark(1,rng.gauss(x,5),rng.gauss(y,6),rf(.6,2.3),rf(.31,1.39),
                 rf(.41,.89),rf(0,3),.69)
    for x,y in ((-300,210),(-143.7,210),(-86,188),(-330,210),(-128,-193),
                (-300,-208),(-155,-208),(134,216),(-115,216)):
        seat(x,y,7.55)
        mark(1,x-3,y+2,22,9,.35,.42)
        cluster(x,y,4,4,.39,6,.79)
    # Fine helical wrist sweeps across the near flange. Only portions
    # sheltered by the lid retain the warm oxidised film between swipes.
    for x,y,a,extent in ((97,-137,-.72,1.),(117,-45,-.91,.84),(93,51,-.67,.64),
                         (-279,78,.65,.56),(-212,73,.81,.65),(-378,-92,.36,.5)):
        mark(0,x,y,62,39,.5*extent,a)
        for j in range(31):
            d=rf(-28,26)
            angle=a+rf(-.14,.12)
            u=x+d*sin(a)+rng.gauss(0,6)
            v=y-d*cos(a)+rng.gauss(0,5)
            mark(j%2,u,v,rf(7,46),rf(1.4,4.6),rf(.08,.31)*extent,angle)
        # A few scored, shallow arcs at one end of each sweep.
        for j in range(4):
            u,v=rng.gauss(x,6),rng.gauss(y,11)
            l=rf(7,26)
            if u>90 and abs(v)<108: l=min(l,(u-90)/abs(cos(a)))
            if l>4: abrasion(u,v,l,rf(.6,1.21),a+rf(-.28,.27),rf(.32,.77)*extent)
    # Hand polish on the outboard rail edge and the shoulders of
    # the quadrant. Rubs against the finish in an interrupted arc.
    for x,y in ((-47,83),(-28,-81),(1,87),(41,87),(-54,169)):
        mark(0,x,y,rf(21,33),8.6,.44)
        for j in range(6):
            abrasion(rng.gauss(x,4.4),rng.gauss(y,2.49),rf(3,14),
                     rf(.48,.91),rf(-.17,.14),rf(.41,.85))
    # Ingrained line in the rolled edge over the rear of the slides.
    for side in (-1,1):
        for yy in CHANNELS:
            mark(1,side*53.22,yy,3.79,16.1,.72)
            mark(2,side*54.2,yy+rf(-10,10),1.09,rf(3,14),rf(.16,.64),.11)
    # Stain at the outline of the pair of old alloy stop plates.
    for x,y in ((-231,87),(-186,87),(-128,87),(-292,-83)):
        seat(x,y,4.4)
        mark(1,x+1,y+3,16.3,9.8,.33)
    # Finger polish and dirt around the folding pull. Short scores where
    # the ring was picked up with a flat blade. Keep its neighbours bare.
    x,y=LIFT
    mark(1,x,y,18.6,17.1,.71,ring=.24)
    mark(0,x+18,y-7,31,20,.79,-.31)
    for i in range(12):
        a=rf(-1.36,.59)
        r=rf(17.66,20.87)
        abrasion(x+r*cos(a),y+r*sin(a),rf(1.31,4.5),rf(.42,1.16),
                 a+rf(1.12,1.73),rf(.24,.68))
    for i in range(4):
        abrasion(x+19.3+i,y-4.2-i*.9,rf(3.3,8.75),rf(.38,.92),-.41+i*.051,rf(.27,.61))
    mark(1,-216,97.34,147,4.29,.58)
    mark(0,-179,93.64,86,4.83,.62)
    cluster(-139,95.68,6.2,.72,-.08,16,.76)
    # Feather the contact edges. No UV repeats and no changing noise seed.
    grain=np.random.default_rng(SEED+93)
    for i in range(3):
        img=image[:,:,i]
        img*=grain.uniform(.54 if i==2 else .72,1.29,size=img.shape).astype(np.float32)
        if i==2:
            img[:,1:-1]=img[:,1:-1]*.68+(img[:,2:]+img[:,:-2])*.16
            img[1:-1,:]=img[1:-1,:]*.68+(img[2:,:]+img[:-2,:])*.16
        np.clip(img,0.,1.,out=img)
    im=bpy.data.images.new('POWER_Contact',width=w,height=h,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(image.ravel())
    im.update()
    im.pack()
    return im


def worn_paint(mat,mask):
    nt=mat.node_tree
    link=nt.links.new
    p=craft.principled(mat)
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    base=p.inputs['Base Color'].links[0].from_socket
    rough=p.inputs['Roughness'].links[0].from_socket
    co=node('TexCoord',-1490,-550)
    uv=node('VectorMath',-1270,-550)
    uv.operation='MULTIPLY_ADD'
    uv.inputs[1].default_value=(1000./SHEET_W,1000./SHEET_H,0)
    uv.inputs[2].default_value=(-X0/SHEET_W,-Y0/SHEET_H,0)
    link(co.outputs['Object'],uv.inputs[0])
    tex=node('TexImage',-1040,-540)
    tex.image=mask
    tex.extension='CLIP'
    link(uv.outputs['Vector'],tex.inputs[0])
    rgb=node('SeparateXYZ',-725,-520)
    link(tex.outputs[0],rgb.inputs[0])
    polish,soil,wear=rgb.outputs
    dark=node('MixRGB',-514,-187)
    dark.blend_type='MULTIPLY'
    link(soil,dark.inputs[0])
    link(base,dark.inputs[1])
    dark.inputs[2].default_value=(.284,.25,.215,1)
    chip=node('MixRGB',-266,-111)
    link(wear,chip.inputs[0])
    link(dark.outputs[0],chip.inputs[1])
    chip.inputs[2].default_value=(.446,.426,.386,1)
    link(chip.outputs[0],p.inputs['Base Color'])
    metal=node('Math',-205,-430)
    metal.operation='MULTIPLY_ADD'
    metal.inputs[1].default_value=.51
    metal.inputs[2].default_value=p.inputs['Metallic'].default_value
    link(wear,metal.inputs[0])
    link(metal.outputs[0],p.inputs['Metallic'])
    mod=rough
    for i,(factor,amount) in enumerate(((soil,.175),(polish,-.16),(wear,-.135))):
        r=node('Math',-690+190*i,-895)
        r.operation='MULTIPLY_ADD'
        link(factor,r.inputs[0])
        r.inputs[1].default_value=amount
        link(mod,r.inputs[2])
        mod=r.outputs[0]
    link(mod,p.inputs['Roughness'])
    # The little dished scratches on the instrument returns can interrupt
    # the reflected blue strip. No bevel or ray-traced occlusion shader.
    gouge=node('Bump',-181,-752)
    gouge.invert=True
    gouge.inputs['Strength'].default_value=.48
    gouge.inputs['Distance'].default_value=.00021
    link(wear,gouge.inputs['Height'])
    link(gouge.outputs[0],p.inputs['Normal'])


def orange_peel(mat):
    """Only a slight eggshell to the baked enamel, visible on grazing edges."""
    nt=mat.node_tree
    p=craft.principled(mat)
    tc=next(n for n in nt.nodes if n.type=='TEX_COORD')
    n=nt.nodes.new('ShaderNodeTexNoise')
    n.location=(-1510,-1010)
    n.inputs['Scale'].default_value=1120.
    n.inputs['Detail'].default_value=2.1
    nt.links.new(tc.outputs['Object'],n.inputs[0])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.location=(-1250,-1050)
    bump.inputs['Strength'].default_value=.245
    bump.inputs['Distance'].default_value=.000067
    nt.links.new(n.outputs[0],bump.inputs['Height'])
    if p.inputs['Normal'].is_linked:
        nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])


def metal_axis(mat,direction,amount):
    """Direction of the specular spread, in coordinates of the moving part."""
    nt=mat.node_tree
    p=craft.principled(mat)
    v=nt.nodes.new('ShaderNodeVectorTransform')
    v.location=(-382,-498)
    v.vector_type='VECTOR'
    v.convert_from='OBJECT'
    v.convert_to='WORLD'
    v.inputs[0].default_value=direction
    nt.links.new(v.outputs[0],p.inputs['Tangent'])
    p.inputs['Anisotropic'].default_value=amount


def brushed(mat,scale,amplitude):
    """Metric roughness grain along a component's local drawing direction."""
    p=craft.principled(mat)
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    tc=nodes.new('ShaderNodeTexCoord')
    tc.location=(-1100,20)
    vec=nodes.new('ShaderNodeVectorMath')
    vec.location=(-880,20)
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=scale
    link(tc.outputs['Object'],vec.inputs[0])
    n=nodes.new('ShaderNodeTexNoise')
    n.location=(-680,20)
    n.inputs['Scale'].default_value=1.
    n.inputs['Detail'].default_value=2.4
    # Avoid stamping the same wear map across all four machines.
    randomise=nodes.new('ShaderNodeObjectInfo')
    randomise.location=(-1230,-330)
    shift=nodes.new('ShaderNodeVectorMath')
    shift.operation='MULTIPLY_ADD'
    shift.location=(-825,-240)
    shift.inputs[1].default_value=(32.1,58.2,70.77)
    link(randomise.outputs['Random'],shift.inputs[0])
    link(vec.outputs[0],shift.inputs[2])
    link(shift.outputs[0],n.inputs[0])
    remap=nodes.new('ShaderNodeMapRange')
    remap.location=(-420,20)
    remap.inputs[1].default_value=.23
    remap.inputs[2].default_value=.77
    value=p.inputs['Roughness'].default_value
    remap.inputs[3].default_value=value-amplitude
    remap.inputs[4].default_value=value+amplitude
    link(n.outputs[0],remap.inputs[0])
    link(remap.outputs[0],p.inputs['Roughness'])
    burr=nodes.new('ShaderNodeBump')
    burr.location=(-390,-204)
    burr.inputs['Strength'].default_value=.38
    burr.inputs['Distance'].default_value=.000036
    link(n.outputs[0],burr.inputs['Height'])
    link(burr.outputs[0],p.inputs['Normal'])


class Batch:
    """One baked mesh per assembly, with multi-material ruled surfaces."""
    def __init__(self, shop, label):
        self.shop = shop
        self.name = 'POWER_'+label
        self.vertices, self.faces = [], []
        self.ids, self.smooth = [], []
        self.slots = {}
    def face(self, indices, key, smooth=False):
        self.faces.append(indices)
        self.ids.append(self.slots.setdefault(key,len(self.slots)))
        self.smooth.append(smooth)
    def solid(self, loops, key, smooth=True, cap=True):
        m = len(self.vertices)
        n = len(loops[0])
        if cap:
            self.face(tuple(range(m+n-1,m-1,-1)),key)
        self.vertices.extend(loops[0])
        for ring in loops[1:]:
            self.vertices.extend(ring)
            for j in range(n):
                a,b = m+j, m+(j+1)%n
                self.face((a,b,b+n,a+n),key,smooth)
            m += n
        if cap:
            self.face(tuple(range(m,m+n)),key)
    def flat(self, coords, key):
        m = len(self.vertices)
        self.vertices.extend(coords)
        self.face(tuple(range(m,m+len(coords))),key)
    def finish(self, p=SPINDLE, orient=I):
        collection, mats, _ = self.shop
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([v*.001 for v in self.vertices],[],self.faces)
        for k in self.slots: mesh.materials.append(mats[k])
        mesh.polygons.foreach_set('material_index',self.ids)
        mesh.polygons.foreach_set('use_smooth',self.smooth)
        mesh.update()
        ob = bpy.data.objects.new(self.name, mesh)
        ob.location, ob.rotation_euler = p, orient.to_euler()
        collection.objects.link(ob)
        return ob


def outline(w,d,r,n=3):
    """CCW rounded rectangle. Vertices straddle the tangents."""
    r = min(r,w*.499,d*.499)
    x,y = w/2-r,d/2-r
    for i,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for k in range(n+1):
            t = pi*.5*(i+k/n)
            yield (a*x+r*cos(t), b*y+r*sin(t))


def box(b, p, dims, key, bevel=.0, radius=None, rot=I, n=2):
    w,d,h = dims
    p = Vector(p)
    if not bevel and not radius:
        xy = [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]
        b.solid([[p+rot@pt(x,y,z) for x,y in xy] for z in (-h/2,h/2)],key,False)
        return
    r = min(radius or 1.21*bevel, w*.49, d*.49)
    a = min(bevel,r*.92,h*.45)
    profile = [(-h/2,0),(h/2,0)]
    if a:
        half = [(h/2-a,0),(h/2-a*.26,a*.33),(h/2,a)]
        profile = [(-z,u) for z,u in reversed(half)] + half
    b.solid([[p+rot@pt(x,y,z) for x,y in outline(w-2*u,d-2*u,r-u,n)]
             for z,u in profile],key)


def lathe(b,p,profile,key,n=24,rot=I,smooth=True):
    """Profile is (station along local Z, radius)."""
    p = Vector(p)
    loop = [(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
    b.solid([[p+rot@pt(x*r,y*r,z) for x,y in loop] for z,r in profile],key,smooth)


def pin(b, p, r, h, key, rot=I, n=16):
    lathe(b,p,[(0,r),(h,r)],key,n,rot)


def screw(b, p, r=3.8, rot=I, new=False, head='steelBlue'):
    """Coin slot milled through two bevelled semicircles, in a dished washer."""
    rng=b.shop[2]
    p=Vector(p)
    rot=rot@rz(rng.uniform(0,pi))
    key='cadmium' if new else head
    lathe(b,p,[(-.41,r*1.23),(.12,r*1.18),(.22,r*1.02)],'well',16,rot)
    slot=rng.uniform(.104,.135)
    for side in (1,-1):
        rings=[]
        for z,f,u in ((.18,1.,slot),(.53,.995,slot),(.89,.88,slot),(.975,.80,slot+.05)):
            a=asin(u/f)
            points=[a+(pi-2*a)*j/9 for j in range(10)]
            rings.append([p+rot@pt(side*f*r*cos(t),side*f*r*sin(t),z) for t in points])
        b.solid(rings,key)


def scallop(b,p,profile,key,count=N_FLUTES,rot=I):
    """Scalloped knob profile. z, outside radius, flute depth."""
    p=Vector(p)
    ring=[]
    for j in range(count):
        for t,d in ((.0,1),(.29,.21),(.43,0),(.58,0),(.71,.21)):
            a=tau*(j+t)/count
            ring.append((cos(a),sin(a),d))
    b.solid([[p+rot@pt(x*(r-depth*v),y*(r-depth*v),z) for x,y,v in ring]
             for z,r,depth in profile],key)


def scar(b,p,rot,key,length,width,angle,n=9):
    """Slightly broken, tapering streak of exposed substrate on a surface.
    Long axis local Y, path in the local XY plane like printed lettering."""
    rng=b.shop[2]
    mat=rot@rz(angle)
    q=Vector(p)
    prev=None
    for k in range(n+1):
        w=width*(.095+.46*sin(pi*k/n))*rng.uniform(.52,1.22)
        x=rng.uniform(-.31,.31)*width
        edge=[q+mat@pt(x+s*w,length*(k/n-.5),0) for s in (-1,1)]
        if k:
            b.flat([prev[0],prev[1],edge[1],edge[0]],key)
        prev=edge


def arc(b, y, width, lo, hi, inner, outer, key, n=N_GATE, bevel=0):
    # Section across track, hand-rolled edge.
    seq = outline(width,outer-inner,bevel,2) if bevel else (
        (-width/2,(inner-outer)/2),(width/2,(inner-outer)/2),
        (width/2,(outer-inner)/2),(-width/2,(outer-inner)/2))
    section=[(y+u,(outer+inner)/2+v) for u,v in seq]
    b.solid([[point(lo+(hi-lo)*i/n,u,r) for u,r in section]
             for i in range(n+1)],key,bool(bevel))


def tube(b, path, r, key, n=10):
    path = list(map(Vector,path))
    rings = []
    u = None
    for i,p in enumerate(path):
        t = (path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
        if u is None: u = t.orthogonal().normalized()
        v = t.cross(u).normalized()
        u = v.cross(t)
        rings.append([p+r*(cos(tau*j/n)*u+sin(tau*j/n)*v) for j in range(n)])
    b.solid(rings,key)


def shell(shop):
    """Folded alloy tub, open at the quadrant through the upper deck."""
    b = Batch(shop,'Pressing')
    mid, length = (FWD+AFT)*.5, AFT-FWD
    lip=Z-77
    box(b,(mid,0,(FLOOR+lip)/2),(length,SIDE*2,lip-FLOOR),'cover',4,8)
    # Lid in three pressings. Through-mortise for the common spindle.
    for l,h in ((FWD,-58),(58,AFT)):
        box(b,((l+h)/2,0,(lip+Z)/2-.2),(h-l,SIDE*2,Z-lip+.4),'slate',1.8,2.9)
    for s in (-1,1):
        box(b,(0,s*(SIDE+72)*.5,(lip+Z)/2-.2),(116.3,SIDE-72,Z-lip+.4),'slate',1.15)
        box(b,(mid+32,s*(SIDE-5),Z+1),(length-78,10,6),'trim',1.9)
        # Crimped drip edges & toe skirting. Quiet faces continue past the crop.
        box(b,(mid,s*(SIDE-4),FLOOR+23),(length-8,8,43),'trim',2.5)
        box(b,(mid+29,s*(SIDE-11.7),Z-.1),(length-81,3,2.1),'gasket',.73)
    box(b,(0,0,-25.5),(117,145,11.4),'well',1.7)
    b.finish()
    b = Batch(shop,'Panel_return')
    edge = [(FWD,Z-6),(FWD+60,Z-6),(FWD+60,Z),(FWD+32,JOIN),(FWD,JOIN)]
    b.solid([[pt(x,y,z) for x,z in edge] for y in (SIDE-.3,.3-SIDE)],'baked',False)
    box(b,(FWD+12,0,JOIN-.25),(19,SIDE*2-5,1.1),'gasket',.38)
    b.finish()


def quadrant(shop):
    b = Batch(shop,'Saddle')
    for sign in (-1,1):
        box(b,(sign*71,0,Z+1.8),(38,187,6.4),'cover',1.15,3.9)
        box(b,(sign*52.8,0,Z+2.62),(6.4,145,4.43),'trim',.85)
        for y in CHANNELS: screw(b,(sign*66,y,Z+5),3.5)
    # Back plate gets two distinct rub-throughs next to the outer channels.
    for y,span,tilt in ((-44,29,.017),(62,18,-.065)):
        p=pt(87.91,y,Z+5.032)
        scar(b,p-X*.66,I,'score',span+5,2.9,tilt,19)
        scar(b,p+pt(-.54,1,.022),I,'edgeAlloy',span,1.82,tilt,24)
        scar(b,p+pt(-2.6,4,.018),I,'lipNickel',span*.47,.83,tilt+.06)
        # Worn down over the folded lip, following the circular bevel.
        scars=random.Random(SEED+int(y))
        for n in range(12):
            u=scars.uniform(-.5,.5)*span
            h=scars.uniform(.61,2.41)
            scar(b,pt(89.58,y+u,Z+4.58),ry(.79),
                 'edgeAlloy' if n%4 else 'oxide',h*2.7,.62-.016*n,.05,6)
    pin(b,(0,-104,0),9.7,208,'steel',rx(-pi/2),32)
    # Fixed spacers between the rotating bearing sleeves. They stop short of
    # the sleeve faces by .35 mm. The solid common shaft is inside them.
    for y in (-36.,0.,36.):
        lathe(b,(0,y,0),[(-3.65,12.4),(-3.41,12.9),(3.41,12.9),(3.65,12.4)],
              'oxide',24,rx(-pi/2))
    b.finish()
    for s in (-1,1):
        b = Batch(shop,'Cheek_'+('L' if s<0 else 'R'))
        arc(b,s*83.6,22,-.845,.845,R-26,R,'baked',36,1.6)
        arc(b,s*74.1,2.35,-.81,.81,R-10,R-.35,'trim',36,.44)
        for a in (-.517,.517): screw(b,point(a,s*84),3.6,ry(a))
        adjuster(b,s)
        b.finish()


def adjuster(b,s):
    """Low pawled adjusters on either cheek. One new screw."""
    x,y=21,s*111.7
    lathe(b,(x,y,Z),[(-1,15.8),(.9,15.8),(1.4,15.1)],'gasket',32)
    lathe(b,(x,y,Z+1),[(0,14.5),(1,14.45),(2.1,13),(3,11.6),(7.7,11.6)],'steelBlue',32)
    lathe(b,(x,y,Z+6.5),[(0,11),(1.4,12.8),(2,13.4)],'oxide',32)
    scallop(b,(x,y,Z+8),[(0,13.8,1.3),(1.4,14.2,1.4),(9.4,14.2,1.45),
                         (10.7,13.9,1.38),(12,12.4,.4),(12.25,12,0)],
            'phenolic',rot=rz(.31*s))
    pin(b,(x,y,Z+20.12),9.9,.41,'trim',n=36)
    pin(b,(x,y,Z+20.41),8.8,.19,'phenolic',n=36)
    m=rz(.32 if s==1 else -.74)
    # Thin paint-filled cut on the crown, stops short of the replacement head.
    box(b,pt(x,y,Z+20.61)+m@pt(-7,0,0),(2.94,1.72,.17),'trim',.08,.51,m)
    box(b,pt(x,y,Z+20.69)+m@pt(-7,0,0),(2.85,1.23,.17),
        'bone' if s<0 else 'rub',.08,.49,m)
    type_on(b,(x+14.7,y+11.95*s,Z+.055),'+' if s==1 else '-',4.53,'letter')
    type_on(b,(x-20.31,y-5*s,Z+.055),'-' if s==1 else '+',4.26,'letter')
    screw(b,(x,y,Z+20.6),4.03 if s==1 else 3.6,new=s==1)
    # Short sector of raised reference marks, outside the flange.
    for j in range(7):
        a=(.36+j*.331)*s
        l=4.37 if j%3==0 else 2.7
        key='rub' if (s,j) in ((1,2),(-1,4)) else 'letter'
        d=16.7+l*.5
        box(b,(x-d*cos(a),y+d*sin(a),Z+.072),(l,1.17,.18),key,rot=rz(-a))
    if s>0:
        # The starboard clamp was refitted. A new bright cup remains just
        # beyond the fastener and part of a witness dash survives on the knob.
        lathe(b,(x,y,Z+20.57),[(-.17,5.19),(.04,5.22),(.11,4.98)],'ferrule',24)
        scar(b,pt(x+6.84,y+2.42,Z+20.637),I,'faded',4.14,1.56,-1.28)


def stripe(b,ang0,ang1,y,width,r,key,n=18,rough=0):
    """Deposits follow the cylindrical surface. A and B are spindle angles."""
    rng=b.shop[2]
    start=0
    for j in range(n+1):
        t=j/n
        a=ang0+(ang1-ang0)*t
        w=width*.5
        u=y
        if rough:
            w*=max(.1,1+rough*rng.uniform(-.9,.23))*(.15+.85*sin(pi*t)**.29)
            u+=width*rough*rng.uniform(-.18,.18)
        edge=[point(a,u-w,r),point(a,u+w,r)]
        if j:
            b.flat([start[0],edge[0],edge[1],start[1]],key)
        start=edge


def scuff_shutter(b, i):
    rng=b.shop[2]
    for side in (-1,1):
        for j in range(6):
            a=rng.uniform(.27,.79)
            y=rng.uniform(5.35,7.98)*side
            stripe(b,a,a+rng.uniform(.05,.30),y,rng.uniform(.06,.55),R-2.285,
                   rng.choice(('rub','score','steelBlue','alloy')),n=10,rough=.94)


def gate(shop,i,y):
    b = Batch(shop,'Gate_%d'%i)
    rng=shop[2]
    # Dark sill parallel to the rotating dust shield, independent stepped rails.
    for s in (-1,1):
        arc(b,y+13.94*s,7.88,-.835,.835,R-43,R-9,'well',bevel=.38)
        arc(b,y+14.26*s,7.12,-.825,.825,R-12,R,'steelBlue',bevel=.6)
        arc(b,y+10.21*s,1.37,-.78,.78,R-10,R-1.31,'wiperOil',bevel=.33)
        arc(b,y+9.64*s,.79,-.81,.81,R-12,R-4.14,'well',bevel=.19)
        # Each slide wears into the rail on one side. A rolling flash
        # is broken up by remnants of grease in the bore.
        if s<0:
            lo=(-.35,-.51,-.31,-.4)[i-1]
            hi=(.57,.39,.74,.62)[i-1]
            stripe(b,lo-.06,hi+.047,y-13.31,2.62,R+.093,'score',35,.44)
            stripe(b,lo,hi,y-13.22,(2.14,1.82,2.37,1.94)[i-1],
                   R+.165,'edgeAlloy',35,.32)
            stripe(b,lo+.03,hi-.06,y-12.17,.68,R+.233,'nickel',33,.28)
            stripe(b,-.61,.61,y-15.3,1.71,R+.108,'tar',37,.34)
            for k in range(4):
                a=.12*k-.04*i
                stripe(b,a,a+.07,y-13.94,.83,R+.229,
                       'score' if k!=1 else 'oxide',7,.87)
        # Substrate is burnished through only along the rubbing edges.
        end=rng.uniform(.45,.70)
        stripe(b,-.68,end,y+11.67*s,1.09,R+.045,'rub',32,.8)
        stripe(b,-rng.uniform(.32,.55),end-.042,y+11.51*s,.51,R+.071,'nickel',32,.6)
        stripe(b,-.67,.67,y+17.43*s,.59,R+.044,'trim',32)
        for _ in range(7):
            a=rng.uniform(-.65,.5)
            stripe(b,a,min(.72,a+rng.uniform(.08,.38)),y+s*rng.uniform(11.4,16.5),
                   rng.uniform(.06,.35),R+.082,rng.choice(('score','rub')),8,1.)
    # Stencilled index in a narrow black-anodised strip. The large register
    # lies just forward of the throttle heel at the end of the correction.
    last=(.689,.677,.693,.686)[i-1]
    arc(b,y+14.9,5.32,-.686,last,R-.36,R+.264,'trim',38,.19)
    stripe(b,-.562,.59,y+16.35,.64,R+.328,'bone',36,.14)
    for k in range(N_INDEX):
        a=-.55+.139*k
        wide=(k%3==0)
        h=.015 if wide else .009
        finish='rub' if (i,k) in ((1,6),(2,8),(4,5)) else ('bone' if k!=4 else 'letter')
        stripe(b,a-h,a+h,y+(14.6 if wide else 15.3),4.3 if wide else 2.6,
               R+.36,finish,1)
    lathe(b,point(-.63,y+14.92,R+.259),
          [(-.17,1.43),(.16,1.46),(.41,1.17),(.48,.72)],'steelBlue',12,ry(-.63))
    # Wrapped end of the guide. One worn corner of the graduation
    # strip has a replacement keeper, just inside the cheek.
    a=last-.049
    m=ry(a)
    p=point(a,y+14.45,R+.295)
    box(b,p+m@pt(0,0,.34),(6.54,6.73,.92),
        'rub' if i==2 else 'score',.36,1.24,m)
    lathe(b,p,[(-.17,2.05),(.91,2.03),(1.26,1.78)],'well',16,m)
    lathe(b,p,[(1.2,1.65),(1.67,1.6),(1.91,1.32)],
          'cadmium' if i==2 else 'steelBlue',16,m)
    box(b,p+m@pt(0,0,1.914),(.65,3,.05),'well',rot=m@rz((.64,1.42,-.39,.12)[i-1]))
    b.finish()


def animate(ob, cap=False):
    for frame,travel in base.POWER_KEYS:
        if cap:
            ob.location=base.LEVER_TOP + Y*ob['axis_y'] + base.power_delta(travel)
            ob.keyframe_insert('location',frame=frame)
            # Transverse bar is pinned to the neck. Rotate its worn aft
            # flat with the spindle, leaving the exact cap centres alone.
            ob.rotation_euler.y=base.power_angle(travel)
            ob.keyframe_insert('rotation_euler',frame=frame,index=1)
        else:
            ob.rotation_euler.y=THETA+base.power_angle(travel)
            ob.keyframe_insert('rotation_euler',frame=frame,index=1)
    act = ob.animation_data.action
    act.name=ob.name+'_pressure'
    base.s3_action(ob)


def journal(b):
    """Bronze bearing on the transverse spindle. 0.2 mm radial running fit."""
    prof=((-14,10.38),(-14,14.3),(-13.72,15.4),(-12.8,15.9),
          (12.8,15.9),(13.72,15.4),(14,14.3),(14,10.38),
          (13.58,9.90),(-13.58,9.90))
    n=32
    first=len(b.vertices)
    # Local y is the axis, so parameterise the circles from +z towards +x.
    for y,r in prof:
        b.vertices.extend(point(tau*i/n,y,r) for i in range(n))
    for k in range(len(prof)):
        a=first+n*k
        q=first+n*((k+1)%len(prof))
        for i in range(n):
            j=(i+1)%n
            b.face((a+i,a+j,q+j,q+i),'oxide' if k in (0,6,8) else 'steel', k not in (0,6))


def stem(shop,i,y):
    """Forged necks, with a convex rear spine sweeping up out of each shutter."""
    b=Batch(shop,'Throttle_%d'%i)
    # station up spindle, front extent, aft extent, half width, corner radius
    # The die opens out at the root then pinches in, before rising to
    # the thrust number. A rolled shoulder carries light under the wrist.
    rise=(.414,.392,.401,.421)[i-1]
    # On the opposite face the forge rolls back into the neck below
    # the transverse pin. Only this short shoulder shows below the
    # moving fingers in the Mach reflection.
    swell=(.23,-.14,.11,-.21)[i-1]
    levels=[(10.45,10.5,10.2,6.45,3.6),
            (66,11.4,12.4,7.7,4.3),
            (71.9,11.4,13.25,7.95,4.65),
            (72.66,11.35,13.17,7.95,4.92),
            (73.7,11.29,12.43,7.4,5.3),
            (75.65,11.10,10.71,6.35,5.7),
            (77.14,11.05,10.32,6.2,5.9),
            (79.86,10.91,10.65,6.42,6.1),
            (83,10.8,10.2+rise*7.5,7.02,6.4),
            (91,10.4,10.2+rise*17,7.94,7.2),
            (97,10.8,10.5+rise*23,8.1,7.6),
            (101,11.38,10.7+rise*27,8.3,7.8),
            (104,12.06,17.7,8.3,7.7),
            (110,13.36+swell,10,7.9,7.59),
            (114,13.95+swell,8.49,7.63,7.43),
            (116,13.95+swell,8.1,7.5,7.36),
            (118,13.71+swell,7.84,7.22,7.07),
            (120,13.24+swell,7.8,7.07,6.93),
            (122,12.47+swell*.75,8.04,7.04,6.88),
            (125,11.14+swell*.22,8.36,7.23,6.79),
            (127,9.98,8.72,7.52,5.88),
            (128,9.4,9,7.65,4.3),
            (132,10,10,8.15,3.5),
            (139,10.3,10.3,8.3,3.4),
            (148,9.9,9.9,9,3.4),
            (TOP.length,9.7,9.7,9.3,3.3)]
    b.solid([[pt(x+(back-fwd)*.5,u,z) for x,u in outline(fwd+back,2*hw,r,7)]
             for z,fwd,back,hw,r in levels],'drawn')
    # Under the bar the extrusion retains a satin, lightly brushed face.
    # Let it take the same oblique light as the fingers in the glass.
    for j,f in enumerate(b.faces):
        if sum(b.vertices[v].x for v in f)/len(f)<-3.21:
            b.ids[j]=b.slots.setdefault('cast',len(b.slots))
    # Ground heel and boot. A circular slide buries the slot as it advances.
    journal(b)
    arc(b,0,2*SHUTTER_HALF,-.67,1.16,R-6,R-2.35,SHUTTERS[i-1],40,bevel=.75)
    # 0.205 mm running clearance to the inner returns at ±9.245 mm.
    box(b,(1,0,R-3.3),(29.5,2*SHUTTER_HALF+.04,6.4),'oxide',.8,5.5)
    box(b,(1,0,R-1.4),(27.4,16.35,5.2),'nickel',.83,4.8)
    # Spring-steel scraper retained at the back of each heel. Rolled
    # over the slide, clear of both stationary rails during the push.
    arc(b,0,15.61,.109,.258,R-2.81,R+.31,'blackFibre',10,1.04)
    # Roll the shoulders of the spring down at both corners.
    for d,w,key in ((0,15.41,'ferrule'),(.46,14.91,
                     ('selectorSteel','rub','cadmium','score')[i-1])):
        b.solid([[point(.187+u/R,v,R+d+h) for u,v in outline(l,t,r,5)]
                 for h,l,t,r in ((-.31,10.5-d,w,3.21),(.32,10.5-d,w,3.21),
                                  (.59,10.27-d,w-.41,3.07),(.72,9.8-d,w-.88,2.78))],key)
    for s in (-1,1):
        lathe(b,point(.216,4.53*s,R+1.04),[(-.32,1.38),(.28,1.48),(.55,1.03)],
              'oxide' if i==4 else 'steelBlue',12,ry(.216))
    # Traces parallel to the shutter's travel. No repeated texture across channels.
    scuff_shutter(b, i)
    # Retaining fork at the bar. Stub axle has a rolled lip and a dark bush.
    for s in (-1,1):
        axis=rx(-pi*.5*s)
        lathe(b,(0,s*7.9,136),[(0,7.4),(1,8.25),(2.9,8.25),(3.8,7.48)],'nickel',28,axis)
        pin(b,(0,s*11.55,136),5.7,.65,'oxide',axis,24)
        lathe(b,(0,s*11.9,136),[(0,4.35),(.69,4.55),(1,3.95)],'alloy',24,axis)
    paddle(b,i)
    ob=b.finish(SPINDLE + Y*(y*.001))
    handle_uv(ob,i,False)
    animate(ob)


def paddle(b,i):
    """Small sprung latch fork under the grip. Ribbed pad faces up and aft."""
    angle=ry((.522,.307,.44,.58)[i-1])@rx((-.042,.068,.016,-.061)[i-1])
    box(b,(8,0,119),(8,14.9,31),'steelBlue',1.3,2.5)
    box(b,(12.1,0,118),(5.3,11.8,24.2),'well',1.9,2.5)
    # Spring and stop tolerances stagger these small releases while
    # keeping the four axes exactly aligned under the palm.
    p=pt((20.46,22.58,20.92,21.89)[i-1],0,(118.20,117.72,120.63,118.77)[i-1])
    # Dropped paddle, with a bright rolled nose.
    box(b,(15,0,118),(8.25,13.8,20),'drawn',2.85,3.5,rot=ry(-.37))
    # Single continuous rolled nose at the sprung edge. The lower web
    # draws in toward the shank, leaving an undercut below the lip.
    shoe=((-4.1,-1.32,6.85,14.56,2.81),(-3.06,-.74,9.1,16.46,3.4),
          (-1.34,.22,11.63,20.48,4.2),(-.58,.63,13.07,21.98,4.4),
          (.43,1.04,14.08,22.75,4.62),(1.31,1.06,14.24,23.04,4.78),
          (2.08,.96,13.93,22.68,4.38),(2.87,.51,12.16,21.63,3.66),
          (3.29,.28,10.38,20.12,2.83),(3.42,.23,9.14,19.12,2.18))
    b.solid([[p+angle@pt(u+dx,v,h) for u,v in outline(w,d,r,5)]
             for h,dx,w,d,r in shoe],'plated')
    key=('linen','china','ivory','stained')[i-1]
    q=p+angle@pt(.2,0,5.17)
    box(b,q,(10.1,20.32,5.5),key,1.84,3.22,rot=angle,n=4)
    for j in (-1,0,1):
        worn=i in (1,4) and j!=0
        h=.42 if worn else .96
        box(b,q+angle@pt(2.19*j,0,2.72),(.98,13.5 if worn else 16.4,h),
            'parchment' if worn else key,.32,rot=angle,n=2)
    # Two exposed ends of the latch pivot. The underside of the pad
    # casts a thin dark seam across this knuckle.
    for side in (-1,1):
        axis=rx(-pi*.5*side)
        pos=q+angle@pt(.31,side*9.84,-.7)
        lathe(b,pos,[(-.63,1.96),(.31,2),(.57,1.74)],'oxide',14,angle@axis)
        pin(b,pos+angle@pt(0,side*.46,0),1.33,.34,
            'agedBrass' if i in (1,4) else 'rub',angle@axis,12)
    if i in (1,4):
        # The exposed ivory tips retain polish between two worn-down ribs.
        s=1 if i==4 else -1
        scar(b,q+angle@pt(1,s*6,2.80),angle,'parchment',5,1.25,.05)
        scar(b,q+angle@pt(-1.23,s*6.5,2.80),angle,'dry',3.3,.33,-.063)
    # Ivory index saddles under the tabs. Numerals are a reconstruction.
    m=ry((.736,.63,.713,.672)[i-1])@rx((-.04,.025,-.013,.062)[i-1])
    pos=pt((22.6,23.5,21.7,22.8)[i-1],0,(98.7,99.3,100.5,97.4)[i-1])
    steps=((-8.5,11.7,12.8,2.4),(-2,17.5,20.2,4.8),
           (-.5,17.71,20.44,4.8),(.76,17.2,19.84,4.34),
           (2.53,15.1,17.26,3.51),(3.77,12.57,13.77,2.01),
           (4,11.61,12.4,1.49))
    b.solid([[pos+m@pt(u,v,h) for u,v in outline(w,d,r,4)]
             for h,w,d,r in steps],'plated')
    box(b,pos+m@UP*3.81,(11.48,12.11,1.43),'oxide',.49,1.71,rot=m)
    register=m@rz((-.041,.068,-.019,-.071)[i-1])
    tag=('cream','china','ivory','linen')[i-1]
    box(b,pos+register@UP*4.43,(10.62,11.14,1.68),tag,.58,1.53,rot=register,n=3)
    letter=pos+register@pt((.21,-.27,.04,.32)[i-1],0,5.302)
    type_on(b,letter,str(i),(6.52,6.13,6.4,6.1)[i-1],
            'blackFibre' if i==3 else 'stamping',register,bold=(.187,.16,.141,.188)[i-1])
    for s in (-1,1):
        # The engraved insert is swaged into its alloy socket.
        box(b,pos+m@pt(.02,5.66*s,4.5),(5.1,1.32,1.81),
            'agedBrass' if i==4 else 'steelBlue',.46,.79,m)
    # Peened chrome heads at the top of each fork.
    x,z,rad=9.1,137,8.15
    normal=ry(1.18)
    lathe(b,(x,0,z),[(-3.5,.94*rad),(1,rad),(2.6,.99*rad),
                      (3.5,.91*rad),(4.25,.74*rad),(4.5,.59*rad)],'plated',28,normal)
    centre=pt(x,0,z)+normal@UP*4.5
    lathe(b,centre,[(-.52,5.9),(.07,5.81),(.36,5.6)],
          ('oxide','ferrule','blackFibre','agedBrass')[i-1],28,normal)
    screw(b,centre+normal@UP*.31,rad*(.52 if i!=2 else .49),normal@rz((.04,1.31,.33,-.76)[i-1]),
          head=('score','nickel','steelBlue','rub')[i-1])
    if i in (3,4):
        stripe_rot=normal@rz(-.83 if i==3 else .46)
        # Broken torque lacquer at the fork. Stop at the tool slot.
        scar(b,centre+stripe_rot@pt(0,4.78,.567),stripe_rot,'faded',2.13,1.63,.09)


def cap(shop,i,y):
    """Turned resin with inset separators. Nothing exceeds the touch envelope.
    Each ring describes a station along +Y. Three grips have narrow polished
    flats on the aft quarter from pressure, clear of the contact meridian."""
    b=Batch(shop,'Grip_%d'%i)
    w,r = CAP_W*.5,CAP_R
    key='gripOuter' if i in (1,4) else 'gripInner'
    # Build the whole barrel (including its colour boundaries) as one surface.
    # The spacers face the two outside seams of the bank as on the prototype.
    def profile(s):
        spacer=(s>0 and i in (1,3)) or (s<0 and i in (2,4))
        a=[(2.75,r,key),(5.8,r,key),(8.93,r,key),(w-5,r,key)]
        if spacer:
            rim='linen' if i==1 else 'ivory' if i==3 else 'bone'
            a.extend([(w-4.76,r-.16,key),(w-4.55,r-.47,'oxide'),
                      (w-4.23,r-.09,'nickel'),(w-3.85,r,'nickel'),
                      (w-3.68,r-.12,'oxide'),(w-1.62,r-.03,rim),
                      (w-1.43,r-.28,'grease')])
        elif (s<0 and i==1) or (s>0 and i==4):
            # Narrow, flush retaining rim only at the free ends of the row.
            end='ferrule' if i==4 else 'agedBrass'
            a.extend([(w-4.67,r-.1,key),(w-4.28,r-.52,'oxide'),
                      (w-3.96,r-.15,end),(w-2.69,r-.02,end),
                      (w-2.51,r-.24,'oxide'),(w-2.28,r-.07,key),
                      (w-1.72,r,key)])
        else:
            a.extend([(w-4.68,r,key),(w-4.21,r-.34,'well'),
                      (w-3.75,r-.16,'steelBlue'),(w-2.57,r-.10,'ferrule'),
                      (w-2.32,r-.33,'well'),(w-1.72,r,key)])
        a.extend([(w-1.10,r-.27,key),(w-.48,r-.7,key),
                  (w-.12,r-1.32,key),(w,r-2.15,key),
                  (w,12.8,key),(w-.12,12.28,key),
                  (w-.52,11.93,'oxide'),(w-.48,11.37,'steelBlue'),
                  (w-.32,11.16,'trim'),(w-.29,10.83,key),
                  (w-.29,7.59,key),(w-.5,7.06,key),
                  (w-1.70,6.42,'well')])
        return a
    rings=profile(-1)
    stations=[(-u,v) for u,v,k in reversed(rings)]+[(u,v) for u,v,k in profile(1)]
    bands=[k for u,v,k in reversed(rings[1:])]+[key]+[k for u,v,k in profile(1)[1:]]
    alpha=(.49,.75,.52,.63)[i-1]
    def surface(u,radius,j):
        a=tau*j/N_GRIP
        # A shallow hollow in the turned resin on the exposed rear
        # shoulder. Crown, forward contact surface and end radii stay put.
        cut=0.
        if abs(u)<11.4:
            cut=(.42,.16,.39,.66)[i-1]*(1.-(u/11.5)**2)**2
            radius-=cut*max(0.,cos(a))**3
        x,z=radius*cos(a),-radius*sin(a)
        if i!=3:
            # A few tenths, and the full specified radius remains on crown & nose.
            d=max(0,x*cos(alpha)+z*sin(alpha)-(CAP_R-.18-cut*cos(alpha)**3))
            x-=d*cos(alpha)
            z-=d*sin(alpha)
        return pt(x,u,z)
    loops=[[surface(u,v,j) for j in range(N_GRIP)] for u,v in stations]
    start=len(b.ids)+1
    b.solid(loops,key)
    for k,m in enumerate(bands):
        a=start+k*N_GRIP
        b.ids[a:a+N_GRIP]=[b.slots.setdefault(m,len(b.slots))]*N_GRIP
    # Narrow palm rubs. Change the gloss exactly on the shaved flats.
    if i!=3:
        gloss='barGloss' if key=='gripInner' else 'bakeliteGloss'
        for j in range(N_GRIP):
            for k in range(-3,4):
                if cos(alpha+tau*(j+.5)/N_GRIP+.012*k)>.991+abs(k)*.0012:
                    b.ids[start+(len(rings)-1+k)*N_GRIP+j]=b.slots.setdefault(gloss,len(b.slots))
    # Captive screws lie entirely within the barrel envelope.
    for sign in (-1,1):
        rot=rx(-pi*.5*sign)
        screw(b,pt(0,(w-1.72)*sign,0),5.3,rot,head='trim')
    ob=b.finish(base.LEVER_TOP+Y*(y*.001))
    ob['axis_y']=y/1000
    handle_uv(ob,i,True)
    animate(ob,True)


def keeper(b,hinge):
    """Fine retaining cord across the selector bank, seen in the 1973 photo.
    Looped over a short catch on the guard, led to a screwed-down lug.
    End attachments are inferred. Dimensions in mm above pedestal paint."""
    # Button on the hinge pin with a dished washer.
    axis=rx(-pi/2)
    lathe(b,hinge+Y*15.4,[(0,1.67),(3.6,1.54),(3.76,2.65),(4.2,2.7),(4.75,2.3)],
          'nickel',20,axis)
    lathe(b,hinge+Y*15.45,[(0,4.1),(.17,4.3),(1.12,4.19),(1.75,3.6)],
          'steelBlue',22,axis)
    # In the narrow gap between two banks a loose arc touches the enamel,
    # climbs the edge of the label, then tucks outboard into a crimp.
    path=[(-471,-165.4,14.7),(-473.3,-158,13.91),(-475,-152,11.4),
          (-476.94,-138,7.8),(-478.61,-125,6.74),(-477.45,-95,7.65),
          (-474.56,-63,6.91),(-473.5,-47,6.65),(-471.94,-33,6.69),
          (-465.4,-12,6.72),(-464.3,4,6.68),(-467.9,27,6.64),
          (-472.95,48,6.66),(-473.16,67,6.72),(-471.6,86,6.88),
          (-467.35,104,7.16),(-466.36,121,7.11),(-467.12,133,6.99),
          (-463.63,149,8.45),
          (-459.46,159,8.97),(-455.91,170.78,10.39)]
    p=pt(-433.55,191.5,Z+5.6)
    m=rz(-.21)
    box(b,p+UP*1.1,(32,16.8,2.7),'steelBlue',.87,3.4,m)
    box(b,p+UP*2.3,(29.2,14.1,1.12),'baked',.42,2.3,m)
    screw(b,p+m@pt(9.56,0,2.86),3.42)
    saddle=p+m@pt(-4.26,0,2.8)
    lathe(b,saddle,[(0,5.54),(.28,5.64),(.63,5.41),(.99,4.29),
                    (4.2,4.29),(4.4,6.61),(5.33,6.74),(6.27,6.36),(6.72,5.73)],
          'nickel',28)
    pin(b,saddle+UP*6.61,3.71,.44,'oxide',n=26)
    pin(b,saddle+UP*7,2.16,.35,'rub',n=20)
    # The doubled end of the retaining wire wraps the neck of the pin,
    # each side visible at the flat crimp. A little stub goes past the sleeve.
    eye=saddle+UP*2.61
    rot=rz(.748)
    q=lambda u,v,h=0: eye+rot@pt(u,v,h)
    loop=[q(-24,-1.11),q(-17,-1.11),q(-12,-1.46),q(-7,-3.46)]
    loop += [q(5.36*cos(a*.1*pi),5.36*sin(a*.1*pi),.16*cos(a*.1*pi))
             for a in range(-6,7)]
    loop += [q(-7,3.46),q(-12,1.46),q(-17,1.11),q(-24,1.11),
             q(-28,1.62,.24),q(-32.11,3.72,-.45),q(-35.29,4.85,-1.32)]
    coords=wire_path([pt(u,v,Z+h) for u,v,h in path]+loop)
    tube(b,coords,1.12,'cord',10)
    # A short tarred whipping where the red sheath has chafed. Copper
    # wire shows at the ferrule, most of it under the dark binding.
    q0=coords[30]
    wrap=(coords[32]-coords[28]).to_track_quat('Z','Y').to_matrix()
    lathe(b,q0,[(-6.9,1.28),(-6.18,1.83),(-5.51,1.78),(-5.08,1.86),
                (3.53,1.78),(4.17,1.95),(4.82,1.49)],'rubber',14,wrap)
    lathe(b,q0,[(3.43,1.84),(4.12,2.08),(5.43,1.81),(5.97,1.29)],'agedBrass',14,wrap)
    box(b,q(-20.56,0),(10.9,5.44,3.18),'nickel',.87,1.26,rot)
    box(b,q(-20.3,0),(8.26,5.85,3.52),'red',.85,1.07,rot)
    for u in (-22.46,-18.14):
        box(b,q(u,0),(.87,5.97,3.64),'faded',.31,.37,rot)
    lathe(b,loop[-1],[(0,1.14),(.64,1.19),(2.1,1.05)],'loom',12,
          (loop[-1]-loop[-2]).to_track_quat('Z','Y').to_matrix())
    rot=(coords[8]-coords[3]).to_track_quat('Z','Y').to_matrix()
    lathe(b,coords[5],[(-2.94,1.52),(-2.63,1.77),(-.87,1.79),(-.57,1.61),(.4,1.67),(2.61,1.58)],
          'loom',12,rot)


def guarded_selector(shop):
    """A thin, hinged, red-painted safety cage over a short black selector."""
    b=Batch(shop,'Auxiliary_L')
    x,y,z=-450,-182,Z+5.6
    p=pt(x,y,z)
    box(b,p+UP*1.18,(68,33,2.86),'trim',1,4)
    for u in (-27,27):
        screw(b,p+X*u+UP*2.61,3.17)
    lathe(b,p+UP*2.4,[(0,10.8),(2.2,10.8),(3.9,9.88)],'steelBlue',28)
    lathe(b,p+UP*5.9,[(0,8.21),(2.3,8.65),(13,8.1),(14.4,7.3)],'phenolic',20)
    box(b,p+UP*17,(22,8.4,7.2),'phenolic',1.7,2.1,rz(.27))
    # Bent side webs go up to the sloping lid. Rolled edges and hinge knuckles.
    pivot=p+pt(-22,0,9.1)
    for s in (-1,1):
        box(b,pivot+pt(0,10.1*s,-3.2),(11.7,4.45,8.1),'steelBlue',.8)
        profile=((-26,9),(-22,4.3),(17,9.6),(23,13),(23,24.5),
                 (20.7,26),(-15,32),(-24,16))
        b.solid([[p+pt(u,s*12.85+t,h) for u,h in profile] for t in (.955,-.955)],'red',False)
    pin(b,pivot-Y*15.51,2.2,31.02,'nickel',rx(-pi/2),18)
    for t,h in ((-14.9,4.5),(-8,16),(10.4,4.5)):
        pin(b,pivot+Y*t,4.26,h,'sloe' if t<0 else 'red',rx(-pi/2),22)
    # Leading tip of the cover has a worn through pale line, and a soft bend.
    angle=ry(.16)
    centre=p+pt(4.5,0,29.35)
    box(b,centre,(40.6,28,2.73),'red',1,2.9,angle,n=3)
    box(b,p+pt(-19.55,0,22),(3,27.9,21.9),'red',1,2,ry(.466))
    box(b,p+pt(23.1,0,19.1),(2.65,27.91,14.27),'red',.94,2.35,ry(-.015))
    # Faded return turned a few degrees off the plane of the lid.
    bend=angle@rx(-.049)
    lip=centre+angle@pt(20.17,0,.38)
    box(b,lip,(7.1,27.8,3.61),'redPrimer',1.1,2.65,bend)
    for t in (-1,1):
        lathe(b,centre+angle@pt(-13.7,8.7*t,1.32),[(0,2.09),(.52,1.9),(.78,1.21)],
              'oxide',14,angle)
        box(b,centre+angle@pt(3.5,t*11.4,1.415),(26.1,1.46,.17),'bone',rot=angle)
    type_on(b,centre+angle@pt(2.7,0,1.412),'ESSAI',3.71,'bone',angle)
    scar(b,lip+bend@pt(1.21,-1.02,1.845),bend,'chalk',20.7,2.34,.026,21)
    scar(b,lip+bend@pt(1.39,-6,1.875),bend,'edgeAlloy',10.8,1.45,-.085,11)
    scar(b,lip+bend@pt(1.32,5.6,1.886),bend,'rub',6.13,.96,.026,9)
    scar(b,centre+angle@pt(7.1,-11.34,1.53),angle,'red',6.87,1.52,1.57,10)
    scar(b,centre+angle@pt(-2.3,11.2,1.53),angle,'redPrimer',5.27,1.43,1.54,8)
    # Flecks of the earlier paint around the hinge peens.
    for side in (-1,1):
        scar(b,centre+angle@pt(-11.24,8.61*side,1.494),angle,'chalk',4.96,1.31,.11*side)
    # Wear the flange where a fingernail lifts the guard.
    m=ry(pi/2-.015)
    scar(b,p+pt(24.52,-2.8,22.76),m,'redPrimer',18,3.77,-.039,18)
    keeper(b,pivot)
    b.finish()


def bezel(b,p,profile,key,n=5):
    """Return lip of a through aperture. W, D, corner radius, height."""
    rings=[[Vector(p)+pt(u,v,h) for u,v in outline(w,d,r,n)] for w,d,r,h in profile]
    first=len(b.smooth)
    count=len(rings[0])
    b.solid(rings,key,True,False)
    for i in range(len(profile)-1):
        if abs(profile[i][3]-profile[i+1][3])<.001:
            b.smooth[first+i*count:first+(i+1)*count]=[False]*count


def auxiliary(shop):
    """Low black fluted handpiece to starboard. Just below the arm envelope."""
    b=Batch(shop,'Auxiliary_R')
    x,y,z=-12,151,Z
    box(b,(x,y,z+.76),(241,47,2.21),'gasket',.87,4.39)
    bezel(b,pt(x,y,z),[(239,45,4.15,1.39),(239,45,4.15,4.7),
                       (238.6,44.6,4.01,5.44),(237.6,43.6,3.65,5.85),
                       (236.5,42.5,3.3,5.95),(205,21,7.4,5.95),
                       (203,19,7.26,5.78),(202,18,7.11,5.2),(202,18,7.1,1.45)],
          'cover')
    for end in (-1,1):
        for side in (-1,1):
            screw(b,(x+108*end,y+side*13,z+5.95),3.15)
    # The selector's shoe is retained under the two straight edges of the slot.
    box(b,(x,y,z+1.86),(205,21,1.24),'well',.32,7.9,n=4)
    box(b,(x,y,z+2.75),(195,11.53,1.52),'trim',.47,5.4,n=4)
    for s in (-1,1):
        box(b,(x,y+9.27*s,z+5.41),(187,2.52,1.63),'steelBlue',.54,1)
        box(b,(x,y+s*7.45,z+4.17),(181,1.22,2.4),'grease',.31)
        scar(b,(x+11*s,y+9.34*s,z+6.25),I,'lipNickel',101 if s<0 else 77,1.16,pi*.5,26)
    for j in range(5):
        u=x+(j-2)*41.5
        box(b,(u,y+14.6,z+5.98),(1.77,5.85,.18),'bone' if j==2 else 'letter')
        if j<4:
            for dx in (10.38,20.75,31.13):
                box(b,(u+dx,y+13.4,z+5.99),(1.08,3.63 if dx==20.75 else 2.11,.14),
                    'rub' if j==2 else 'oldLegend')
    for k,label in enumerate(('-','+')):
        type_on(b,(x+(1-2*k)*82.5,y-15.9,z+6.03),label,5.26,'bone')
    # Cranked steel bar. Darkening rings at both ends of the grip.
    h=88.2
    path=[(14,y,z+2.9),(14,y,z+12),(13.1,y,z+15.6),
          (10.27,y,z+19.2),(4.4,y,z+22.3),(-33,y,h-1.34),
          (-38.4,y,h-.325),(-42,y,h),(-63,y,h)]
    tube(b,path,4.74,'picker',24)
    # Swaged collar where the rod enters the grip. One band has
    # retained its phosphated finish below the burnished edge.
    direction=(Vector(path[4])-Vector(path[5])).normalized()
    tilt=direction.to_track_quat('Z','Y').to_matrix()
    ferr=Vector(path[5])+direction*1.48
    lathe(b,ferr,[(-1.9,4.31),(-1.57,5.28),(-.84,5.78),(.7,5.84),
                  (1.33,5.51),(1.91,4.83)],'score',24,tilt)
    lathe(b,ferr,[(.41,5.86),(.97,5.95),(1.51,5.6),(1.97,4.75)],'ferrule',24,tilt)
    # The small dark clamp breaks the single long reflected stripe.
    lathe(b,(14,y,z+11),[(0,6.25),(2.26,6.12),(3.31,5.94),(4.12,5.13)],'trim',24)
    box(b,(14,y,z+8.24),(20.4,13,10.42),'steelBlue',1.67,3.4)
    pin(b,(14,y+6.3,z+11.9),2.6,.68,'oxide',rx(-pi/2))
    # An index lug on the slider, shaded by the shaft, and the split pin.
    box(b,(18.13,y+10.44,z+7.83),(6.71,9.42,2.29),'selectorSteel',.61,1.3)
    box(b,(18.13,y+11.7,z+8.99),(2.67,6.31,.25),'cream',.092,.66)
    screw(b,(20.23,y-2.8,z+13.45),2.06,head='rub')
    tube(b,[(14.8,y+7,z+10.92),(16.14,y+7.71,z+11.74),
            (15.98,y+8.23,z+12.51),(14.16,y+7.2,z+12.06),
            (12.4,y+6.9,z+11.84)],.51,'ferrule',8)
    profile=[(-128.7,7.9),(-127.5,10.34),(-125.2,11.91),(-122.5,12.35)]
    # Aged black grip. Pressed grooves stay matt. The crests have
    # flattened and taken a shine along a diagonal where fingers close.
    for j,d in enumerate((.93,.58,.47,.20,.13,.27,.57,.94)):
        u=-121+9*j
        profile.extend([(u,11.74+.47*d),(u+1.79,11.24-.73*d),
                        (u+4.35,10.61-.69*d),(u+6.52,11.13-.45*d),
                        (u+7.97,11.57+.25*d)])
    profile.extend([(-48.5,12.16),(-45.4,11.71),(-43.1,10.51),(-42.25,8.52)])
    axis=ry(pi/2)
    first=len(b.faces)+1
    lathe(b,(0,y,h),profile,'boot',36,axis)
    for j in range(4,44):
        for k in range(36):
            idx=first+j*36+k
            if j%5 in (0,1):
                mat='ribInset'
            elif 10<j<35 and abs(k-19.7-.17*(j-19))<3.4+1.04*cos(j*.58):
                mat='wornRib'
            elif 22<j<37 and 22<k<25:
                mat='ribInset'
            else:
                continue
            b.ids[idx]=b.slots.setdefault(mat,len(b.slots))
    lathe(b,(-43.27,y,h),[(-.84,11.12),(-.53,11.27),(.69,10.43),(.9,9.9)],
          'rub',32,axis)
    lathe(b,(-42.6,y,h),[(0,8.67),(.78,9.1),(2,9.05),(3.12,6.7)],'trim',28,axis)
    pin(b,(-40,y,h),6.45,2.4,'nickel',axis,n=28)
    pin(b,(-129.77,y,h),6.29,1.31,'trim',axis,n=28)
    b.finish()


def wire_path(points):
    """Cardinal spline sampled from under the grommets, along the shelf."""
    v=[Vector(p) for p in points]
    samples=[]
    for j in range(len(v)-1):
        a,b=v[j:j+2]
        d=(v[min(j+1,len(v)-1)]-v[max(j-1,0)])*.37
        e=(v[min(j+2,len(v)-1)]-a)*.37
        for k in range(6):
            t=k/6
            samples.append(a.lerp(b,t*t*(3-2*t))+(1-t)*t*((1-t)*d-t*e))
    return samples+[v[-1]]


def ferrule(b,q,s,t):
    """Nut, star washer and strain relief at both ends of each test jumper."""
    pin(b,q-UP*.4,7.14,1.74,'gasket',n=24)
    rot=rz(.63*s-.81*t)
    lathe(b,q,[(1,5.3),(1.63,6.57),(4.14,6.57),(4.76,5.31)],'steelBlue',6,rot,False)
    lathe(b,q,[(4.62,4.72),(4.97,4.85),(5.51,4.84),(5.82,4.22)],
          'agedBrass' if s<0 else 'ferrule',18)
    lathe(b,q,[(5.7,4.25),(6.21,4.36),(7.12,4.2),(7.77,3.52),(8.85,3.17)],
          'rubber',18)


def tie(b,q,axis,s,j):
    """Pressed lug with the end of a doubled, creased lacing tie.
    The buckle is set just outside the cable, keeping the slot clear."""
    rot=axis.to_track_quat('Z','Y').to_matrix()
    box(b,(q.x,q.y,Z+2.65),(10.14,10.05,5.84),'trim',.97,2.1)
    box(b,(q.x,q.y,Z+1.17),(12.72,15.16,2.56),'steelBlue',.81,2.37)
    key='crazed' if j==1 else 'loom'
    lathe(b,q,[(-3.17,2.61),(-2.66,3.54),(-1.64,3.58),(-.94,3.27),
               (-.07,3.34),(.84,3.61),(2.87,3.68),(3.1,2.97)],key,16,rot)
    m=rx((.37 if j else .52)*s)
    box(b,q+pt(-1,s*3.26,.74),(4.32,2.42,3.6),'bone',.54,rot=m)
    # Folded free end, twisting down towards the deck. Slot and ridge
    # in the short flat tongue still catch a little edge light.
    length=(5.74 if j==0 else 9.6)+s*.86
    turn=rz((.23 if s<0 else -.12)+j*.17)
    path=[(0,0,.35,0),(1.62,1.16,.62,.17),
          (3.54,1.75,1.52,-.41),(length*.8,2.45,.86,-.33),
          (length,2.82,-.53,-.14)]
    p=q+pt(-.31,s*3.16,1.46)
    b.solid([[p+turn@(pt(a,s*v,h)+rx(twist)@pt(0,y,z))
              for y,z in outline(3.31,.79,.26,1)] for a,v,h,twist in path],
            key,True)
    tube(b,[q+pt(-.22,3.12*s,1.37),q+pt(-.85,4.27*s,2.13),q+pt(-2.6,4.31*s,.25)],
         .64,'dry' if s<0 else 'loom',8)


def jumper_settle(ob,count):
    """Relative shape key on the free loop, its sleeve moving with it.
    Both saddles, both plugs and the section lying on paint remain fixed."""
    ob.shape_key_add(name='POWER_Relaxed')
    key=ob.shape_key_add(name='POWER_Loop')
    keys=ob.data.shape_keys
    keys.name='POWER_Jumper'
    for k in range(count):
        p=key.data[k].co
        t=max(0.,min(1.,(p.x*1000+139.)/49))
        q=sin(pi*t)**2
        p+=pt(.00072,.00331,.00185)*q
    key.slider_min=-1.
    for f,v in ((-5,.56),(1,.77),(6,.95),(16,-.42),(24,.172),(32,-.088),
                (41,.039),(49,-.028),(58,.008),(71,0.),(216,0.)):
        key.value=v
        key.keyframe_insert('value',frame=f)
    act=keys.animation_data.action
    act.name='POWER_Free_loop_settle'
    for fc in act.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='BEZIER'
            k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'


def returns(shop):
    """Two short local jumpers with once-creased flat waxed lacing."""
    for s in (-1,1):
        b=Batch(shop,'Return_'+('L' if s<0 else 'R'))
        dx=7.3 if s>0 else -4
        y=210 if s>0 else 208.73
        end=-88 if s>0 else -134
        # The midspan grazes the paint. The starboard service bend has
        # been dressed round the selector slide with extra length.
        pts=[(-330,y,6.4),(-329,y,11),(-325,y,14),(-319,y,13.63),
             (-307+dx,y,8.54),(-289+dx,y+1.9*s,5),
             (-247,y+3.45*s,2.72),(-192,y-.88*s,3.07),
             (-161+dx,y+.82,5.5),(-151+dx,y,8.23)]
        if s>0:
            pts += [(-137,209.9,11.83),(-128.4,209.6,17.3),
                    (-117.4,207.7,20.2),(-106.8,205.5,20.64),
                    (-97.3,200.2,19.77),(-90.8,193.8,17.12),
                    (-87.22,189.61,13.69),(-86.24,188,10.02),(-86.24,188,6.1)]
        else:
            pts += [(end-10,y-5,10),(end,y-15,13.81),(end+1.76,y-22,11.5),
                    (end+1.76,y-22,6.1)]
        path=wire_path([(u,s*v,Z+h) for u,v,h in pts])
        tube(b,path,2.43,'rubber' if s<0 else 'harness',12)
        if s>0:
            # Two turns of old identification tape on the free bend.
            # A darker line is the overlap of the tape's cut edges.
            steps=range(68,79)
            for j,m in enumerate(('loom','crazed','crazed','crazed','dry',
                                  'loom','crazed','crazed','crazed','score','loom')):
                i=steps[j]
                axis=(path[i+1]-path[i]).normalized()
                rot=axis.to_track_quat('Z','Y').to_matrix()
                d=(path[i+1]-path[i]).length
                r=2.91+.09*cos(2*j)
                lathe(b,path[i],[(-.31,r-.24),(-.12,r),(d+.07,r),(d+.18,r-.26)],m,14,rot)
            free=len(b.vertices)
        for t,(u,v,h) in enumerate((pts[0],pts[-1])):
            ferrule(b,pt(u,s*v,Z),s,t)
        for j in range(N_TIES):
            i=(4,9)[j]*6
            tie(b,path[i],(path[i+1]-path[i-1]).normalized(),s,j)
        ob=b.finish()
        if s>0: jumper_settle(ob,free)


# Hand-stroked lettering. Each packed pair is a point on a 4 × 6 grid.
# Drawn as thin enamel deposits, no external fonts or text objects.
GLYPH = {
    '0':'051636454130100105', '1':'052620 1040', '2':'051636454433010040',
    '3':'064623334241301001','4':'36260343 3630','5':'460603334241301001',
    '6':'453616050110304142331203','7':'06464510','8':'13334445361605041302011030414233',
    '9':'011030414536160504133343','A':'000516364540 0343',
    'B':'00063645443303 3342413000','C':'4536160501103041','D':'00063645413000',
    'E':'46060040 0333','F':'000646 0333','G':'45361605011030414323',
    'H':'0600 4640 0343','I':'1636 2620 1030','J':'164641301001','K':'0600 0246 1340',
    'L':'060040','M':'0006234640','N':'00064046','O':'051636454130100105',
    'P':'00063645443303','Q':'051636454130100105 2240','R':'00063645443303 2340',
    'S':'453616050413334241301001','T':'0646 2620','U':'060110304146',
    'V':'062046','W':'0600234046','X':'0640 0046','Y':'062346 2320',
    'Z':'06460040','-':'0343','+':'0343 2521',
    '.':'2021'
}


@lru_cache(None)
def stamp(char,bold,curved):
    """Resolve stroke intersections once per glyph to avoid internal shadows.
    A 6-unit em. Subdivide along the circumference on the counter wheels."""
    from mathutils.geometry import delaunay_2d_cdt
    edges,faces,vertices=[],[],[]
    r=3*bold
    for path in GLYPH[char].split():
        stroke=[Vector((int(path[j]),int(path[j+1]))) for j in range(0,len(path),2)]
        for p,q in zip(stroke,stroke[1:]):
            if p==q: continue
            v=(q-p).normalized()*r
            d=Vector((v.y,-v.x))
            # Slightly relieved corners on the printing block.
            j=len(vertices)
            vertices.extend((p+d, q+d, q+v*.41+d*.76, q+v*.41-d*.76,
                             q-d, p-d, p-v*.41-d*.76, p-v*.41+d*.76))
            faces.append(tuple(range(j,j+8)))
    if curved:
        for i in range(12):
            h=.55*i-.039
            edges.append((len(vertices),len(vertices)+1))
            vertices.extend((Vector((-1,h)),Vector((5,h))))
    v,_,f,_,_,sources=delaunay_2d_cdt(vertices,edges,faces,4,.0001)
    inside=[tuple(poly) for poly,src in zip(f,sources) if src]
    used=sorted(set(i for poly in inside for i in poly))
    remap={j:i for i,j in enumerate(used)}
    return [tuple(v[i]) for i in used],[tuple(remap[i] for i in poly) for poly in inside]


def type_on(b,p,word,h,key='letter',rot=I,bold=.13,bend=None):
    right=rot@Y*(h/6)
    north=rot@-X*(h/6)
    width=sum(3.5 if c==' ' else 6.3 for c in word)-2.3
    x=-width*.5
    for c in word:
        if c==' ':
            x+=3.5
            continue
        verts,faces=stamp(c,bold,bend is not None)
        origin=Vector(p)+right*x-north*3
        start=len(b.vertices)
        for u,v in verts:
            point=origin+right*u+north*v
            b.vertices.append(bend(point) if bend else point)
        for poly in faces:
            b.face(tuple(i+start for i in poly),key)
        x+=6.3


def legend(b,x,y,z,k,name):
    # Slipped corner on the left set. Held down by the same two small pins.
    rot=rz((.044,-.065,.014,.051,-.031,.017)[k])
    origin=pt(x,y,z)
    w=64 if k<2 else 54
    box(b,origin+pt(0,0,.62),(13,w,1.75),'trim',.37,1.34,rot)
    box(b,origin+pt(0,0,1.47),(11.5,w-1.1,.2),'screen',rot=rot)
    for s in (-1,1):
        lathe(b,origin+rot@pt(0,s*(w*.5-3.7),1.42),[(0,1.4),(.47,1.27),(.70,.8)],
              'steelBlue',10)
    type_on(b,origin+UP*1.594,name,4.13,'letter',rot)


def receiver(b,x,y,z,digits):
    """Five curved drum crowns. Align each to its own detent under the brow."""
    p=pt(x,y,z)
    start=len(b.vertices)
    box(b,p+UP*.58,(26,76,1.55),'gasket',.59,3.2)
    # The shallow coffer and its stepped reveal.
    bezel(b,p,[(25.42,74.1,2.59,1.1),(25.4,74,2.58,3.43),
               (24.7,73,2.4,4.15),(22.84,71.88,2.24,4.67),
               (18.2,62.72,1.6,4.67),(16.61,61.94,1.46,4.39),
               (16.3,61.74,1.37,3.94),(16.3,61.74,1.37,1.06)],'screen')
    box(b,p+UP*1.28,(17,63,.53),'well',.12)
    for i,c in enumerate(digits):
        u=y-24.25+11.48*i+(2.58 if i>2 else 0)
        shift=b.shop[2].uniform(-.91,.95)
        # Only model the portion of each barrel above the deck.
        radius=13
        centre=pt(x,u,z+4.13-radius)
        ring=[(7.75*sin(a),radius*cos(asin(7.75*sin(a)/radius)))
              for a in [pi*(k/18-.5) for k in range(19)]]
        b.solid([[centre+pt(dx,dy,r) for dx,r in ring]
                 for dy in (-5.38,5.38)],'scale')
        def conform(v):
            a=(v.x-x)/radius
            return centre+pt((radius+.039)*sin(a),v.y-u,(radius+.039)*cos(a))
        ink='screenInk' if x<-440 or i in (1,4) else 'parchment'
        type_on(b,(x+shift,u,z+4.2),c,8.36,ink,bold=.123,bend=conform)
    box(b,(x,y+4.46,z+2.55),(15.6,1.9,2.62),'screen',.29,.48)
    pin(b,(x+3.63,y+4.46,z+3.68),.84,.38,'parchment',n=10)
    # Polished sight cover, then the metal brow and thin lower lip.
    b.flat([p+pt(u,v,4.365) for u,v in ((-8.57,-31.1),(8.57,-31.1),(8.57,31.1),(-8.57,31.1))],
           'acetate')
    box(b,(x-10.2,y,z+5.45),(3.3,70,4.44),'trim',.83,1.2)
    box(b,(x+9.4,y,z+4.18),(2.5,68,1.86),'phenolic',.55,1.2)
    scar(b,pt(x-10.2,y+20,z+7.69),I,'rub',14,.58,.05,10)
    # The forward channel is hard to see from a seat. Rake its coffer aft
    # on an alloy wedge, slightly less rake on the two closer repeats.
    a=FRONT_TILT if x<-440 else SIDE_TILT
    rot=ry(a)
    origin=p+UP*(13.2*sin(a)+.2)
    for j in range(start,len(b.vertices)):
        b.vertices[j]=origin+rot@(b.vertices[j]-p)
    outline_xy=list(outline(25.64,75.54,3.06,3))
    b.solid([[p+pt(u,v,-.27) for u,v in outline_xy],
             [origin+rot@pt(u,v,.75) for u,v in outline_xy]],'rack')


def selector_key(b,x,y,z,row,index,word):
    p=pt(x,y,z)
    rot=rz(b.shop[2].uniform(-.033,.033))
    # An engaged key sits down in a deep escutcheon. The air gap and shadow
    # continue all round its stem.
    press=3.81 if (row,index) in ((0,1),(1,2)) else 0
    width=25.4 if not row else 23.7
    key=(('crazed','china','cream','linen','bone') if not row else
         ('phenolic','blackFibre','phenolic','phenolic','sloe'))[index]
    box(b,p+UP*1.46,(26.96,width,3.49),'trim',.72,1.6)
    box(b,p+UP*3.04,(24.1,width-1.83,.74),'well',.35,1.)
    # Rounded, thin return reveal. The middle black key was replaced, and
    # the rim of the ivory VHF key has been worn down to the bright metal.
    mount='steelBlue' if (index,row) in ((2,1),(1,0)) else 'trim'
    bezel(b,p,[(26.64,width-.12,1.6,2.95),(26.49,width-.21,1.5,3.55),
               (25.67,width-.85,1.32,3.96),(23.82,width-1.71,1.26,3.96),
               (23.32,width-2.17,1.18,3.62),(23.32,width-2.17,1.18,3.22)],mount,3)
    box(b,p+UP*(5.64-press*.78),(19.13,width-5.96,6.1),'gasket',.55,1.52,rot)
    height=11.65-press+b.shop[2].uniform(-.76,.81)
    # Thumb dish. Broad enamelled centre rolls up into a shallow peripheral
    # lip, with a moulding line half way down the key wall.
    q=p+UP*height
    w=width-4.09
    steps=((-5.82,20.02,w-1.4,1.63),(-5.34,21.36,w-.24,1.87),
           (-4.02,21.73,w,2.21),(-3.8,21.31,w-.28,2.1),
           (-3.44,21.72,w,2.1),(-1.13,21.46,w-.34,2.01),
           (-.22,20.94,w-1,1.94),(.28,19.82,w-2.29,1.73),
           (.45,18.22,w-3.89,1.58),(.07,14.81,w-5.89,1.33),
           (0.,13.77,w-6.14,1.22))
    b.solid([[q+rot@pt(u,v,d) for u,v in outline(l,k,r,3)]
             for d,l,k,r in steps],key)
    ink='trim' if not row else ('oldLegend' if index in (0,3) else 'bone')
    type_on(b,q+UP*.054,word,3.49 if not row else 5.51,ink,rot,bold=.15)
    if row:
        box(b,q+rot@pt(5.67,0,.036),(1.21,10.6,.18),
            'rub' if press else 'scale',rot=rot)
        # The filled engraving wears out irregularly below the operator's
        # thumb, particularly on 1 and 4. The replacements retain their ink.
        if index in (0,1,3):
            scar(b,q+rot@pt((1.32,-.34,0,.81)[index],-.43,.076),rot,
                 key,6.28,1.62 if index!=1 else .64,.32-index*.19,14)
        if index in (2,3):
            scar(b,q+rot@pt(8.68,.4,.481),rot,'graphite',10.73,1.57,.02)
    else:
        if index in (1,3):
            scar(b,q+rot@pt(8.98,0,.476),rot,'chalk',12.2,.93,.03)
        if index in (0,4):
            # Hairline cracks turn as they approach the high moulding.
            scar(b,q+rot@pt(.82,3.84,.062),rot,'dry',6.91,.63,1.11,7)
            scar(b,q+rot@pt(4.91,1.97,.078),rot,'dry',3.43,.49,1.36,6)
            scar(b,q+rot@pt(8.77,-1.54,.48),rot,'crazed',6.5,1.66,.11,7)


def knob(b,x,y,z,r,angle,k):
    """An outer pointer with a dished hub and an offset white inlay."""
    q=pt(x,y,z)
    rot=rz(angle)
    skirt=r+4.8
    lathe(b,q,[(-.4,skirt),(.8,skirt),(1.4,skirt-.7),(1.8,skirt-1)],'trim',36)
    # Paint index and stops on the fascia, clear of the moving knob.
    for j in range(-4,5):
        a=j*.58
        m=rz(a)
        l=4.26 if j%2==0 else 2.2
        c=q+m@pt(-skirt-l*.5-.42,0,.062)
        width=1.42 if k<3 and j%2==0 else .99
        bar='oldLegend' if (k,j) in ((1,-2),(2,2),(2,3),(0,0)) else 'letter'
        box(b,c,(l,width,.12),bar,rot=m)
    ringmat='trim' if k==4 else 'phenolic'
    lathe(b,q,[(1.45,r+1.6),(2,r+1.6),(3,r+1.45),(4.4,r+.3)],ringmat,36)
    if k in (0,1,2,7):
        # Broad bat handle on the mixer and paired thumb selectors.
        lathe(b,q,[(3.7,r),(6,r-.35),(11,r*.79),(13,r*.69)],ringmat,28)
        # Cast wing flares out at the skirt and narrows towards its
        # crown. The index runs round the toe and down the leading face.
        body=('phenolic','blackFibre','phenolic')[k] if k<3 else ringmat
        section=((5.4,1.,1.),(6.1,1.11,1.14),(7.84,1.13,1.10),
                 (10.3,1.08,1.),(16.84,1.01,.93),(19.52,.98,.87),
                 (20.68,.9,.76),(21.1,.83,.64))
        b.solid([[q+rot@pt(u-1,v,h) for u,v in outline((2*r+2)*a,.81*r*d,3.05,4)]
                 for h,a,d in section],body)
        stripe='parchment' if k==1 else 'bone' if k!=2 else 'crazed'
        w=(1.45,1.23,1.12,1.08)[min(3,k)]
        path=[(-r*.083,21.149)]+[(-1-(r+1)*a-.078,z0+.038)
                                 for z0,a,d in reversed(section[4:])]
        for (u,z0),(v,z1) in zip(path,path[1:]):
            b.flat([q+rot@pt(s,t,h) for s,t,h in
                    ((u,w,z0),(v,w,z1),(v,-w,z1),(u,-w,z0))],stripe)
        plug=q+rot@pt(.41*r,0,21.014)
        lathe(b,plug,[(-.6,2.04),(.16,2.12),(.42,1.82)],'well',16)
        pin(b,plug+UP*.38,1.47,.19,'rub' if k!=2 else 'agedBrass',n=16)
        box(b,plug+UP*.572,(2.84,.69,.04),'well',rot=rot@rz(.48-1.19*k))
    else:
        h=16 if k==5 else 19.25
        scallop(b,q,[(3,r,1.2),(4.1,r+.36,1.2),(h-2,r-.3,1.45),
                     (h-.9,r-1.15,.85),(h,r-2.3,0)],ringmat,14,rot)
        pin(b,q+UP*(h-.1),r*.63,.3,'trim',rot,n=28)
        box(b,q+rot@pt(-r*.39,0,h+.25),(r*.8,1.76,.18),
            'ivory' if k==3 else 'bone',rot=rot)
    if k in (0,1,2,6):
        stop=rz((1.995 if k!=2 else -1.96)+.107*k)
        pin(b,q+stop@pt(-skirt-.34,0,.015),1.67,1.39,'oxide',n=16)
        pin(b,q+stop@pt(-skirt-.34,0,1.28),1.31,.51,'rub',n=14)
        lathe(b,q+stop@pt(-skirt-.34,0,1.74),[(0,1.31),(.43,1.13),(.62,.74)],
              'ferrule' if k==1 else 'steelBlue',14)
    # Corner polish, a small nick and pressure rub on the thumb keys.
    if k in (1,7):
        scar(b,q+rot@pt(-r*.15,-.20*r,21.17),rot,'score',4.1,.57,1.43)
    if k==0:
        for i,label in enumerate(('1','2','3','4','5')):
            m=rz((2-i)*1.16)
            type_on(b,q+m@pt(-29,0,.039),label,3.4,'letter')


def toggle(b,x,y,z,i):
    """Threaded shank and ball with nickel tip. Three spanner scars."""
    p=pt(x,y,z)
    rng=b.shop[2]
    at=rz(rng.uniform(0,pi))
    tape=('oxide' if i in (1,6) else 'steelBlue')
    pin(b,p-UP*.25,8.75,1.04,'gasket',n=24)
    pin(b,p+UP*.67,7.9,.85,tape,n=24)
    lathe(b,p,[(1.38,6.2),(1.87,7.24),(4.1,7.24),(4.82,6.3)],tape,6,at,False)
    lathe(b,p,[(4,4.8),(5.25,5.23),(6.2,5.17),(6.7,4.45)],'steelBlue',20)
    pin(b,p+UP*6.45,3.98,.68,'well',n=20)
    # Two groupings on the test strip. The short, toward-camera
    # positions show the worn heads and the other throw catches a rim.
    a=(-.52,.641,.563,-.48,-.555,-.461,.574,.49,-.49,.62)[i]+rng.uniform(-.028,.031)
    rot=rx((.038,.008,-.031,.052,-.011,.024,.051,-.056,.02,-.064)[i])@ry(a)
    shaft=('steelBlue','score','dry','selectorSteel','nickel','steelBlue',
           'steelBlue','steelBlue','nickel','rub')[i]
    lathe(b,p+UP*6,[(0,3.35),(2.6,3),(5,2.16),(11.1,2.43),
                     (15.46,3.2),(18.2,3.21),(19.0,2.84),(19.46,1.81)],shaft,16,rot)
    if i in (1,4,7):
        lathe(b,p+UP*6,[(9.8,2.46),(10.3,3.33),(17.1,4),(19.58,3.92),(20.5,2.81)],
              'testSleeve' if i==1 else 'phenolic',18,rot)
        if i!=7:
            mat='crazed' if i==1 else 'score'
            lathe(b,p+UP*6,[(16.38,4.08),(17.46,4.12),(18.12,4.05)],mat,18,rot)
    if i in (0,5):
        # Retaining hoops turn down into a pair of pressed ferrules.
        # The left one has been bent out about five degrees.
        s=-1 if i==0 else 1
        anchor=p+Y*(12.91*s)
        hoop=rx(.087 if i==0 else -.009)
        for sign in (-1,1):
            lathe(b,anchor+X*12.05*sign,[(-.27,2.23),(.94,2.43),(1.7,1.74)],
                  'steelBlue',12)
        path=[(-12.05,0),(-12.05,10.2),(-11.81,11.8),(-10.81,12.97),
              (-9.42,13.48),(-8.14,13.59),(8.14,13.59),(9.42,13.48),
              (10.81,12.97),(11.81,11.8),(12.05,10.2),(12.05,0)]
        tube(b,[anchor+hoop@pt(u,0,h) for u,h in path],1.21,
             'selectorSteel' if i==0 else 'rub',12)
    if i in (2,7,9):
        # A thin crack in a maroon torque witness. One half remains on the nut.
        dirn=at@rz(pi/6)
        scar(b,p+dirn@pt(0,5.51,4.858),dirn,'red',1.62,.99,-.11,6)
        scar(b,p+dirn@pt(.26,7.44,1.561),dirn,'faded',.82,1.41,-.04,6)
    if i in SCARRED:
        # A little torn lacquer just beyond the nut. The shank stayed put.
        for j in range(3):
            a=(.7,-.53,.14)[SCARRED.index(i)]
            m=rz(a)
            scar(b,p+m@pt(8.98+.59*j,-1.04*j,.048+j*.023),m,
                 'lipNickel' if j==1 else 'oxide' if j==0 else 'score',
                 rng.uniform(6,11),rng.uniform(.83,1.6),.08*j+.042)


def switch_plates(shop,z):
    """Two separately installed black enamel inserts. The small silver
    keys on the nuts keep the washers from turning with the spanner."""
    local=Batch((shop[0],shop[1],random.Random(SEED+812)),'Switch_plates')
    for n,(u,lean,key) in enumerate(((-111,.005,'screen'),(-7,-.012,'scale'))):
        p=pt(-504,u,z+2.54)
        m=rz(lean)
        box(local,p,(36,94,.99),key,.35,1.32,m)
        # Spaced holes pin each strip to the mounting channel.
        for s in (-1,1):
            for t in (-1,1):
                screw(local,p+m@pt(s*14.16,t*42.73,.49),1.82,
                      head='score' if n else 'selectorSteel')
            q=p+m@pt(.4,16*s,.536)
            box(local,q,(28,.81,.104),'graphite' if not n else 'oldLegend',rot=m)
        scar(local,p+m@pt(17.44,12 if n else -28,.55),m,'rub',21,1.37,.023)
        scar(local,p+m@pt(16.51,7 if n else -20,.56),m,'score',8,.78,.14)
    for i,(x,y) in enumerate(TOGGLES[:6]):
        p=pt(x,y,z+3.035)
        rot=rz((.53,2.19,-.35,2.61,-.88,.38)[i])
        # Lock tabs over the rim of each fibre washer.
        box(local,p+rot@pt(8.51,0,.35),(4.2,3.47,.78),
            'ferrule' if i in (0,4) else 'selectorSteel',.25,.7,rot)
        for s in (-1,1):
            box(local,p+pt(13.06,6.45*s,.05),(1.04,4.75,.13),
                'oldLegend' if i in (1,4,5) else 'bone')
        type_on(local,p+pt(13.02,0,.077),str(i+1),4.51,
                'letter' if i in (0,2,5) else 'screenInk',bold=.16)
    local.finish()


def hatch_pull(shop):
    """Stowed wire bail on a shallow pressed cup. The hinge, two ears
    and wire sit below the radio controls and outside the throttle path."""
    b=Batch((shop[0],shop[1],random.Random(SEED+248)),'Hatch_pull')
    p=pt(*LIFT,Z+1.53)
    m=rz(-.263)
    q=lambda u,v,h: p+m@pt(u,v,h)
    # The cup stands proud at its lip, dished down to a fibre liner.
    lathe(b,p,[(-.36,17.29),(.21,17.74),(.53,17.43)],'gasket',42)
    lathe(b,p,[(.29,16.67),(.72,16.87),(1.39,16.3),(1.51,15.64),
               (1.51,14.63),(1.29,14.05),(.77,13.35),(.68,12.42)],'score',42)
    lathe(b,p,[(.61,12.68),(.76,12.31),(.87,11.88)],'well',42)
    # Shallow scallop beneath the loose end, with the nickel showing
    # through on the arc where the wire has repeatedly fallen back.
    for i in range(13):
        a=.12*i-.94
        rot=m@rz(a)
        scar(b,p+rot@pt(15.23,0,1.552),rot,'rub' if i%4 else 'ferrule',
             2.75,1.32 if i<7 else .74,.012)
    lathe(b,q(-2.55,0,.81),[(-.22,6.31),(.41,6.64),(.97,5.96),
                              (1.53,4.61)],'selectorSteel',24)
    axis=m@rx(-pi*.5)
    # The fixed pin heads peep out at either side of the hinge.
    pin(b,q(-2.7,-11.7,2.89),1.18,23.4,'ferrule',axis,18)
    for s in (-1,1):
        box(b,q(-2.7,5.5*s,1.62),(6.2,3.73,2.91),'trim',.82,1.52,m)
        lathe(b,q(-2.7,5.5*s,2.89),[(-2.04,1.95),(-1.61,2.38),
             (1.49,2.38),(1.93,2.04)],'steelBlue',18,axis)
        lathe(b,q(-2.7,s*9.15,2.89),[(-1.63,1.74),(-1.22,2.25),
             (.96,2.25),(1.51,1.76)],'rub',18,axis)
        lathe(b,q(-2.7,s*11.39,2.89),[(-.36,1.52),(.36,1.65),(.62,1.41)],
              'agedBrass',14,m@rx(-s*pi*.5))
    path=[q(-2.68,-9.38,2.9),q(1.22,-9.34,2.71)]
    for j in range(23):
        t=pi*(j/22-.5)
        path.append(q(2.4+9.44*cos(t),9.32*sin(t),2.62-.31*cos(t)+.15*sin(t)))
    path.extend([q(.7,9.3,2.75),q(-2.68,9.22,2.87)])
    tube(b,path,1.51,'picker',14)
    box(b,q(-2.7,0,3.06),(5.6,6.8,2.6),'trim',1.11,2,m)
    scar(b,q(-2.53,-.11,4.399),m,'score',3.82,.86,-.19)
    b.finish()


def apron(shop):
    for k,(x,y,w,d) in enumerate(PANELS):
        b=Batch(shop,'Console_%d'%(k+1))
        box(b,(x,y,Z+.55),(w+1.25,d+1.3,1.9),'gasket',.55,3.88)
        box(b,(x,y,Z+3.2),(w,d,4.8),('baked','slate','cover')[k],1.1,4.1)
        for s in (-1,1):
            for t in (-1,1):
                screw(b,(x+s*(w/2-9),y+t*(d/2-9),Z+5.6))
        b.finish()
    b=Batch(shop,'Audio')
    z=Z+5.6
    # Test strip under the projecting central scopes.
    box(b,(-504,-59,z+.97),(40,224,2.54),'trim',.68,3.2)
    switch_plates(shop,z)
    # Channel aperture with a captive slotted cap at the right.
    box(b,(-504,120,z+1.12),(38,123,2.7),'trim',.83,2.4)
    receiver(b,-504,106,z+2.47,'11540')
    lathe(b,(-504,161,z+2),[(0,11.56),(2,11.56),(3,9.36),(9,8.72)],'phenolic',24)
    screw(b,(-504,161,z+11),4.32)
    for j,(x,ys,words) in enumerate(KEY_ROWS):
        for k,(y,word) in enumerate(zip(ys,words)):
            selector_key(b,x,y,z,j,k,word)
    b.finish()
    b=Batch(shop,'Setters')
    for i,(x,y,r,a) in enumerate(KNOBS): knob(b,x,y,z,r,a,i)
    for i,(x,y) in enumerate(TOGGLES):
        toggle(b,x,y,z+(2.99 if i<6 else 0),i)
        if i>=6:
            for sign,mark in ((1,'A'),(-1,'M')):
                type_on(b,(x+13.35*sign,y,z+.063),mark,3.54,'letter')
    for x,y,word in ((-359,0,'CANAL'),(-371,122,'NAV'),(-371,165,'INT'),
                     (-232,-175,'MHz'),(-232,-125,'kHz'),(-173,131,'VOL')):
        type_on(b,(x,y,z+.065),word.upper(),4.31 if x==-371 else 3.58,
                'screenInk' if x==-371 else 'letter',bold=.155 if x==-371 else .13)
    b.finish()
    b=Batch(shop,'Frequency')
    for x,y,digits in RECEIVERS:
        receiver(b,x,y,z,digits)
    for k,(x,y,name) in enumerate(LEGENDS): legend(b,x,y,z,k,name)
    b.finish()
    b=Batch(shop,'Side_fastenings')
    # The maintenance hatch stops just short of the front flange of
    # the gate. Roll the corners into one continuous rubber reveal.
    home=pt(-220.62,.13,Z)
    align=rz(.0033)
    box(b,home+UP*.18,(252.47,195.2,1.13),'gasket',.42,7.84,align,n=5)
    box(b,home+UP*.86,(250.94,193.38,1.34),'slate',.54,7.3,align,n=5)
    hatch_pull(shop)
    # Flush quarter turns set into the folding cover. A rubbed clearance
    # witness on two, with bare metal on the well of the aft fixing.
    for i,(x,y) in enumerate(((-231,87),(-186,87),(-128,87),(-292,-83))):
        p=pt(x,y,Z+1.53)
        lathe(b,p,[(-.26,5.87),(.13,5.89),(.33,5.29),(.37,4.8)],
              'rub' if i==2 else 'trim',24)
        screw(b,p+UP*.35,3.84,head='selectorSteel' if i!=1 else 'score')
        if i in (0,2):
            a=.31 if i==0 else -.63
            scar(b,p+rz(a)@pt(0,6.2,.061),rz(a),
                 'oldLegend' if i==2 else 'score',4.8,1.69,.045)
    # Dust in the two turns on the right edge. The near corner is
    # polished where the hatch is pried up to reach the radio links.
    scar(b,home+align@pt(119,92,1.579),align,'rub',7.4,1.29,.62)
    scar(b,home+align@pt(-108,95.3,1.569),align,'score',12.14,1.46,1.49)
    for s in (-1,1):
        for x in FRAME_BOLTS:
            screw(b,(x,s*216,Z),3.1)
    # Scalloped catches on the front lip of the radio carrier. Their
    # light alloy clamping tabs darken at the fold underneath the tray.
    for j,y in enumerate((127.9,-162.6)):
        p=pt(-347.22,y,Z)
        m=rz(.029 if j else -.051)
        box(b,p+m@pt(3.39,0,.69),(10.94,14.6,1.63),'trim',.55,1.68,m)
        box(b,p+m@pt(.25,0,2.71),(2.58,9.61,4.75),'steelBlue',.51,.98,m)
        box(b,p+m@pt(-.91,0,5.25),(4.53,9.63,1.67),'score' if j else 'rub',.54,1.36,m)
        screw(b,p+m@pt(5.1,0,1.54),2.1,head='rub')
    b.finish()


def build():
    collection=bpy.data.collections.new('POWER')
    bpy.context.scene.collection.children.link(collection)
    shop=(collection,finishes(),random.Random(SEED))
    shell(shop)
    quadrant(shop)
    for i,y in enumerate(CHANNELS,1):
        gate(shop,i,y)
        stem(shop,i,y)
        cap(shop,i,y)
    apron(shop)
    guarded_selector(shop)
    auxiliary(shop)
    returns(shop)
