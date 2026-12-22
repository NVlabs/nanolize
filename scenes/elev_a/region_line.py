"""The first mark — LINE / stationary sea anchor and trim well.

All distances in metres. The common laminate continues down to the north
tangent of the drum. Everything else lives BELOW the hall floor.
"""
import math
import random

import bpy
from mathutils import Vector
import base
import shared

P = 'LINE_'
SEED = 12030606
SIDES = (-1, 1)
_, RY, RZ = base.REEL
R = base.REEL_RADIUS
W, D = (v/2 for v in base.THROAT)
FLOOR, BED = base.DECK_Z, base.PIT_Z
BANDS = shared.BAND_CENTRES
AXLE_STANDS = (-3.17, 3.17)
POST_OFFSETS = (-1.29, 1.29)
STUD_OFFSETS = (-.48, .48)
LOCK_ANGLES = (45, 135, 225, 315)
HEADS = tuple((x,y) for x in SIDES for y in SIDES)
BRAID_SEGS = 28
LOOP_SEGS = 32
PACK_STEPS = 144
CORE_RADIUS = R - .411
BOSS_BOLTS = 14
CLAMP_ANGLES = (-16.,16.)
LOUVRES = 13
WASH_Z = FLOOR - .94
DIFFUSERS = ((-2.14,-1.52,FLOOR-.99),(.88,-1.36,FLOOR-.814))
SPLASHES = ((-1,-2.46,1.31),(-1,1.66,.91),(1,2.33,1.23))


# The slightly unequal flat patches left by successive generations of rollers.
# Position of old shoulder, gloss bias, longitudinal streak strength, metal mix.
POLISH = ((.239, .032, .22, .46), (.264, .069, .29, .58),
          (.251, .027, .32, .53), (.232, .041, .19, .32))

# Batch variation in cured carbon and the two shoulders on each dry land.
# High swarf pressure on one side of each tread brings up the resin.
BATCH = ((1.02, 1.11, 1.13, 1.), (.83, .84, .89, 1.),
         (.77, .88, .98, 1.), (1.19, 1.20, 1.14, 1.))
GRAIN = ((8.7,.56), (9.5,.63), (8.5,.675), (5.15,1.12))
BIAS = (-.009, .005, .014, -.004)

# Across / along spatial frequencies, metal loss, specular IOR level.
RESIN = ((19.,1.5,.37,.64),(23.,1.17,.45,.42),(25.,1.92,.358,.53),(17.,1.23,.22,.78))

# Transition limit as absolute cosine of incidence, minimum roughness factor.
# Increasing limit makes that lane pick up more sky closer to the gallery.
GRAZING = ((.158,.16),(.064,.187),(.059,.193),(.151,.18))

# Zero-based tape, margin sign, world height. All three wipes and the
# workshop paint tick are on exposed lay, never under a tyre.
CHECK = (1,1,base.CAR_START[2]+8.36)
WIPES = ((0,1,base.CROWN_Z-5.15), (2,-1,base.CROWN_Z+7.65),
         (3,1,base.CAR_START[2]+7.23))


# Rows of a single packed data texture. Only the lengths alongside the two
# service platforms are marked. No repeating pattern on the long free span.
SKIN_WIDTH = 896
LIFTS = ((4., 26., 4096), (188., 252., 3072))
SKIN_HEIGHT = sum(rows for _,_,rows in LIFTS)


def wear_plate():
    """Original pressure, drag and edge wear masks, in millimetres on the film.
    R = worn resin, G = transferred carbon, B = faded optical index.
    Rasterise once on assembly, never on the farm. Nothing stands off the web.
    """
    import numpy as np
    width,height=SKIN_WIDTH,SKIN_HEIGHT
    plate=np.zeros((height,width,4),np.float32)
    plate[:,:,3]=1.
    rng=np.random.default_rng(SEED+83)
    rand=rng.uniform
    across=width/shared.RIBBON_WIDTH
    def stroke(x,z,dx,dz,r,amount,ch=0,soft=.5):
        # One tapered touch with a rough edge. Only address its bounding box.
        k=int(z > 100.)
        lo,hi,n=LIFTS[k]
        start=k*LIFTS[0][2]
        along=n/(hi-lo)
        px=(x+shared.RIBBON_WIDTH*.5)*across
        pz=start+(z-lo)*along
        rx=(abs(dx)*.50+r*1.55)*across+1.
        rz=(abs(dz)*.50+r*1.55)*along+1.
        left,right=max(0,int(px-rx)),min(width,math.ceil(px+rx))
        bot,top=max(start+2,int(pz-rz)),min(start+n-2,math.ceil(pz+rz))
        if top<=bot or right<=left:
            return
        xx=(np.arange(left,right,dtype=np.float32)+.5-px)/across
        zz=(np.arange(bot,top,dtype=np.float32)[:,None]+.5-pz)/along
        d=math.hypot(dx,dz)
        u=(xx*dx+zz*dz)/(d*(d*.5+r))
        v=(xx*dz-zz*dx)/(d*r)
        noise=rng.random((top-bot,right-left),dtype=np.float32)
        edge=1.09-u*u-v*v+(noise-.5)*.54
        coverage=np.clip(edge/soft,0.,1.)*(.56+.44*noise)
        field=plate[bot:top,left:right,ch]
        np.maximum(field,coverage*amount,out=field)

    # Distinct clusters where the cleaning head or an old wheel shoulder
    # dragged on pickup. A few longer parallel fines fan out of the same mark.
    drag=((0,-1,5.86),(2,1,6.07),(1,-1,8.01),(3,-1,11.68),
          (0,1,14.41),(2,-1,16.21),(3,1,18.89),(1,1,19.66),
          (2,1,20.94),(0,-1,21.4),(1,1,192.34),(3,-1,194.27),
          (0,-1,195.74),(2,1,198.89),(1,-1,200.08),(0,1,202.18),
          (3,1,207.8),(2,-1,212.31),(0,1,218.12),(2,1,225.57))
    for j,(i,side,z) in enumerate(drag):
        x=BANDS[i]+side*(POLISH[i][0]-rand(.001,.087))
        scale=1. if z<100 else 2.7
        tilt=rand(-.025,.034)
        ch=int(j%4==0)
        length=rand(.21,.56)*scale
        stroke(x,z,.002,length,rand(.014,.040),rand(.10,.23),ch,1.12)
        for q in range(3):
            long=length*rand(.31,1.07)
            u=x+rand(-.033,.033)
            v=z+rand(-.16,.21)*scale
            stroke(u,v,tilt*long,long,rand(.0027,.0078),rand(.33,.76),ch,.74)
        for q in range(8):
            stroke(x+rand(-.046,.046),z+rand(-.13,.13)*scale,
                   rand(-.004,.004),rand(.024,.103)*scale,
                   rand(.002,.006),rand(.21,.54),j%2)
    # Short oblique handling scuffs on alternating margins. The outside
    # edges by the guides have less intact sealant than the inner pair.
    for j,(i,side,z) in enumerate((
            (0,-1,5.99),(1,1,6.18),(3,1,10.34),(0,1,13.76),(2,-1,15.36),
            (1,1,17.71),(3,-1,18.95),(0,-1,19.61),(2,1,20.8),
            (3,1,192.95),(0,-1,193.41),(1,1,195.06),(0,1,197.94),
            (2,1,199.91),(3,-1,200.42),(2,-1,204.44),(1,-1,208.48),
            (3,1,208.88),(0,-1,211.16),(2,1,215.8),(1,1,219.33))):
        x=BANDS[i]+side*.334
        scale=1. if z<100 else 3.6
        tilt=rand(-.56,.65)
        stroke(x,z,.047,tilt*.047*scale,.014*scale**.5,.64,1,1.20)
        for q in range(6):
            shift=rand(-.05,.067)
            w=rand(.014,.061)
            stroke(x+rand(-.014,.014),z+shift*scale,w,tilt*w*scale,
                   rand(.0028,.008)*scale**.74,rand(.39,.78),int(shift<.012))
    # Flush optical alignment fiducials on the unworked selvedge, set in
    # the factory for the same edge heads as the ones at the mouth of the pit.
    for i,side,z,step in ((3,-1,5.97,.054),(0,1,18.9,.047),
                           (2,1,13.81,.055),(1,-1,196.38,.131),
                           (3,1,202.48,.182),(0,1,213.81,.209)):
        x=BANDS[i]+side*.329
        for j,bits in enumerate((3,1,1,0,2,0,3)):
            if not bits:
                continue
            r=step*.21
            length=.018+.011*bits
            # Flat index bars with ink broken up by fibre ends.
            xx=x-side*(.049-length)*.5
            for b in range(3 if step>.1 else 1):
                stroke(xx,z+step*j+step*.137*(b-(1 if step>.1 else 0)),
                       length,.002,min(.012,r),.64 if j in (0,6) else .39,2,.27)
    # The five nips of earlier starts have left short pressure flats at
    # drum pitch. Distinct unrelated contact traces where the line was
    # serviced from the head. Sparse, dry, optically flush, never hardware.
    for k,(i,sign,level) in enumerate(((1,1,-2),(2,-1,-2),(3,1,-1),
               (0,1,0),(1,-1,0),(2,1,1),(0,-1,2),(3,-1,2))):
        z=base.CAR_START[2]+level*shared.DRUM_PITCH
        x=BANDS[i]+sign*rand(.046,.149)
        stroke(x,z,rand(.160,.249),rand(-.003,.003),.019,.48,1,.96)
        stroke(x-sign*.04,z+.018,.131,.002,.005,.24,0,.88)
    for i,side,z in ((1,1,192.85),(0,1,196.21),(3,-1,199.67),
                     (2,-1,202.25),(0,-1,205.63),(1,-1,209.82)):
        x=BANDS[i]+side*.182
        stroke(x,z,.174,.029,.054,.34,1,1.)
        stroke(x+side*.048,z+.044,.090,.025,.018,.19,0,.83)
    # Fine burnish at one shoulder takes many passes to establish. The
    # old wheel width and the stronger side are different for each land.
    for i,side in enumerate((1,-1,-1,1)):
        x=BANDS[i]+side*(POLISH[i][0]-.012)+BIAS[i]
        for k in range(2):
            zs=((5.7,8.1,14.6,18.92,21.41),(192.5,196.3,201.2,207.,215.3))[k]
            for z in zs:
                long=rand(1.66,4.28)*(1.83 if k else .51)
                u=x+rand(-.008,.008)
                v=z+rand(-.50,.50)
                stroke(u,v,.003,long,rand(.005,.010),rand(.22,.44),0,.88)
                stroke(u+.018,v+.31,.001,long*.68,.004,.29,0,.92)
    img=bpy.data.images.new(P+'Dry transfer and optical registration',width,height,alpha=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(plate.ravel())
    img.update()
    img.pack()
    return img


class Surface:
    """Editing helpers. Keep the common material slots and their base palette."""
    def __init__(self,mat):
        self.nt = mat.node_tree
        self.p = self.nt.nodes.get('Principled BSDF')
        self.p.location=(1080,360)
        self.nt.nodes.get('Material Output').location=(1400,360)
        self.g = self.new('NewGeometry',-1700,40)
        self.xyz = self.new('SeparateXYZ',-1440,-475)
        self.wire(self.g.outputs['Position'],self.xyz.inputs[0])

    def new(self,kind,x,y,label=''):
        n = self.nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        n.label=label
        return n

    def wire(self,val,sock):
        if hasattr(val,'node'):
            self.nt.links.new(val,sock)
        else:
            sock.default_value=val

    def calc(self,op,a,b,x,y):
        n=self.new('Math',x,y)
        n.operation=op
        self.wire(a,n.inputs[0])
        self.wire(b,n.inputs[1])
        return n.outputs[0]

    def ramp(self,signal,steps,x,y,label=''):
        n=self.new('ValToRGB',x,y,label)
        r=n.color_ramp
        for i,(pos,tone) in enumerate(steps):
            e=r.elements[i] if i<2 else r.elements.new(pos)
            e.position=pos
            e.color=(tone,tone,tone,1.)
        self.wire(signal,n.inputs[0])
        return n.outputs[0]

    def mix(self,kind,factor,a,b,x,y):
        n=self.new('MixRGB',x,y)
        n.blend_type=kind
        for val,sock in zip((factor,a,b),n.inputs):
            self.wire(val,sock)
        return n.outputs[0]

    def distance(self,channel,center,x,y):
        q=self.calc('SUBTRACT',self.xyz.outputs[channel],center,x,y)
        return self.calc('ABSOLUTE',q,0.,x+180,y)

    def grain(self,index):
        # The shared ribbon is centred at 14990 m. Rebase the brushed finish
        # at sea level so that the high octave doesn't wrap at large values.
        for n in list(self.nt.nodes):
            if n.type=='TEX_COORD':
                self.nt.nodes.remove(n)
                continue
            if n.type=='VECT_MATH' and n.operation=='MULTIPLY':
                self.wire(self.g.outputs['Position'],n.inputs[0])
                u,v=GRAIN[index]
                n.inputs[1].default_value=(u,1.,v)
            if n.type=='TEX_NOISE':
                if n.inputs['Scale'].default_value>30:
                    n.inputs['Scale'].default_value=14.
                    n.inputs['Detail'].default_value=1.35
                    self.fine=n.outputs['Fac']
                else:
                    n.inputs['Detail'].default_value=3.
                    self.streak=n.outputs['Fac']

        # Random short fibre ends between long striations. Use real space so
        # the flecks keep their scale right across the lane boundary.
        grit=self.new('TexNoise',-1190,2020,'Cut ends in resin')
        grit.inputs['Scale'].default_value=57.
        grit.inputs['Detail'].default_value=1.75
        self.wire(self.g.outputs['Position'],grit.inputs[0])
        fleck=self.ramp(grit.outputs['Fac'],[(.21,.70),(.53,.998),(.77,1.31)],
                        -990,2020,'Dry bloom')
        tinted=self.mix('MULTIPLY',1.,self.get('Base Color'),BATCH[index],-680,1920)
        self.wire(self.mix('MULTIPLY',.45,tinted,fleck,-462,1920),self.p.inputs['Base Color'])
        scatter=self.ramp(grit.outputs['Fac'],[(.26,.952),(.54,1.),(.73,1.047)],
                          -981,1730,'Unpressed flecks')
        self.wire(self.calc('MULTIPLY',self.get('Roughness'),scatter,-469,1720),
                  self.p.inputs['Roughness'])

    def get(self,socket):
        return self.p.inputs[socket].links[0].from_socket

    def brush(self,amount):
        self.p.inputs['Anisotropic'].default_value=amount
        # The grooves run along +Z, hence most scatter is across X.
        t=self.new('CombineXYZ',750,-480,'Across the grain')
        t.inputs[0].default_value=1.
        self.wire(t.outputs[0],self.p.inputs['Tangent'])

    def grazing(self,index=None):
        """Narrow the reflection lobe at grazing incidence.

        At the tangent the Fresnel return approaches the sky. The relatively
        scuffed centre tapes keep their contrast a bit longer. No transparency
        fade, mist, emission, or dependency on a particular camera or shot.
        """
        slope,floor=GRAZING[index] if index is not None else (.128,.24)
        dot=self.new('VectorMath',-1210,1030,'Incidence')
        dot.operation='DOT_PRODUCT'
        self.wire(self.g.outputs['Incoming'],dot.inputs[0])
        self.wire(self.g.outputs['True Normal'],dot.inputs[1])
        incidence=self.calc('ABSOLUTE',dot.outputs['Value'],0.,-1020,1030)
        curve=self.new('MapRange',-818,1030,'Grazing polish')
        curve.interpolation_type='SMOOTHSTEP'
        self.wire(incidence,curve.inputs[0])
        curve.inputs[1].default_value=.002
        curve.inputs[2].default_value=slope
        curve.inputs[3].default_value=floor
        scale=curve.outputs[0]
        for sock,x,y in ((self.p.inputs['Roughness'],805,236),
                         (self.p.inputs['Coat Roughness'],795,-200)):
            if sock.name=='Coat Roughness' and not (self.p.inputs['Coat Weight'].is_linked or
                                                    self.p.inputs['Coat Weight'].default_value):
                continue
            src=sock.links[0].from_socket if sock.is_linked else sock.default_value
            if index is not None and sock.name=='Roughness':
                fac=self.ramp(incidence,[(.018,0.),(.117,1.)],-105,989,'Resolve pressure lines')
                mean=(.314 if index in (1,2) else .276)
                src=self.mix('MIX',fac,(mean,)*3+(1.,),src,488,760)
            self.wire(self.calc('MULTIPLY',src,scale,x,y),sock)
        for n in list(self.nt.nodes):
            if n.type=='BUMP':
                self.wire(scale,n.inputs['Strength'])
                n.inputs['Distance'].default_value=.000021

    def smudge(self,center,sign,height,paint=False):
        # Confined by construction to a non-contact lay. Soft transverse wipe
        # and one hand-painted double tick, flush with the face at the hall.
        lateral=self.calc('SUBTRACT',self.xyz.outputs['X'],center+.329*sign,-1230,-740)
        across=self.calc('ABSOLUTE',lateral,0.,-1050,-740)
        limit=self.ramp(across,[(.017,1.),(.038,0.)],-860,-740)
        dz=self.calc('SUBTRACT',self.xyz.outputs['Z'],height,-1230,-975)
        slant=self.calc('MULTIPLY',lateral,1.36 if paint else (-.87 if sign==1 else .54),-1050,-1100)
        dz=self.calc('ADD',dz,slant,-870,-975)
        grain=self.calc('MULTIPLY',self.fine,.017 if paint else .056,-670,-1100)
        dz=self.calc('ADD',dz,grain,-490,-975)
        dz=self.calc('ABSOLUTE',dz,0.,-310,-975)
        steps=[(.018,0.),(.027,.86),(.043,.81),(.047,0.)] if paint else [
              (.0,.72),(.023,.66),(.047,.04),(.089,.31),(.137,.11),(.206,0.)]
        marks=self.ramp(dz,steps,-120,-915)
        mask=self.calc('MULTIPLY',marks,limit,175,-800)
        # A wipe leaves two unequal deposits confined to the margin.
        # Exposed ones in the wind have lost some of the residue.
        tint=shared.linear('#BFB598' if paint else '#22282C')
        color=self.mix('MIX',mask,self.get('Base Color'),tint,490,235)
        self.wire(color,self.p.inputs['Base Color'])
        target=.64 if paint or height<base.ROOF_Z else .527
        gloss=self.mix('MIX',mask,self.get('Roughness'),(target,)*3+(1,),500,-120)
        self.wire(gloss,self.p.inputs['Roughness'])

    def resin(self,index):
        # Shorter-scale streaks of resin over exposed fibre. The reflected
        # sky varies across a dry track even in the shadow of the fork.
        width,depth,loss,spec=RESIN[index]
        v=self.new('VectorMath',-1240,1530)
        v.operation='MULTIPLY'
        self.wire(self.g.outputs['Position'],v.inputs[0])
        v.inputs[1].default_value=(width,.6,depth)
        n=self.new('TexNoise',-1040,1530,'Patches of resin')
        n.inputs['Scale'].default_value=1.30
        n.inputs['Detail'].default_value=2.
        self.wire(v.outputs[0],n.inputs[0])
        mask=self.ramp(n.outputs['Fac'],[(.31,.09),(.5,.33),(.68,.82)],
                       -835,1530,'Exposed fibre')
        metal=self.p.inputs['Metallic']
        level=self.calc('MULTIPLY',mask,loss,-540,1480)
        self.wire(self.calc('SUBTRACT',metal.default_value,level,-350,1480),metal)
        self.wire(self.calc('MULTIPLY',mask,.101,-535,1300),self.p.inputs['Coat Weight'])
        self.p.inputs['Specular IOR Level'].default_value=spec
        self.p.inputs['Coat Roughness'].default_value=.277

    def pressure_marks(self,plate,margin=False):
        """Two bounded Z windows feeding a single non-repeating data plate."""
        y=2524
        z=self.xyz.outputs['Z']
        x=self.calc('MULTIPLY',self.xyz.outputs['X'],1./shared.RIBBON_WIDTH,-1436,y)
        u=self.calc('ADD',x,.5,-1254,y)
        v=[]
        for k,(lo,hi,rows) in enumerate(LIFTS):
            span=self.new('MapRange',-1602+210*k,y-122,'Service zone')
            self.wire(z,span.inputs[0])
            span.inputs[1].default_value=lo
            span.inputs[2].default_value=hi
            span.inputs[4].default_value=rows/SKIN_HEIGHT
            v.append(span.outputs[0])
        uv=self.new('CombineXYZ',-990,y)
        self.wire(u,uv.inputs[0])
        self.wire(self.calc('ADD',*v,-1187,y-141),uv.inputs[1])
        sam=self.new('TexImage',-809,y,'Transfer film')
        sam.image=plate
        sam.extension='EXTEND'
        self.wire(uv.outputs[0],sam.inputs[0])
        split=self.new('SeparateColor',-492,y)
        self.wire(sam.outputs['Color'],split.inputs[0])
        rub,dust,index=split.outputs[:3]
        # On the grip land the marks are changes of polish only. Dry white
        # scuffing and the optical ink are confined to the non-contact edge.
        src=self.get('Base Color')
        rubbed=self.mix('MIX',rub,src,shared.linear('#A2A6A1' if margin else '#7A858D'),-241,y)
        face=self.mix('MIX',dust,rubbed,shared.linear('#131B21'),-45,y)
        gloss=self.mix('MIX',rub,self.get('Roughness'),(.274,)*3+(1.,),-245,y-268)
        finish=self.mix('MIX',dust,gloss,(.52,)*3+(1.,),-44,y-268)
        if margin:
            face=self.mix('MIX',index,face,shared.linear('#C0B498'),150,y)
            finish=self.mix('MIX',index,finish,(.47,)*3+(1.,),152,y-268)
        self.wire(face,self.p.inputs['Base Color'])
        self.wire(finish,self.p.inputs['Roughness'])

    def burnish(self,index,plate):
        self.grain(index)
        self.brush((.415,.32,.38,.425)[index])
        shoulder,bias,strength,metal=POLISH[index]
        self.p.inputs['Metallic'].default_value=metal
        # No geometry or bump on individual wear lines. Vary the specular
        # response across the pressure footprint and leave it optically flat.
        r=self.distance('X',BANDS[index]+BIAS[index],-1190,-750)
        wear=self.ramp(r,[(0.,.19),(.147,.07),(shoulder-.066,.44),
                          (shoulder-.026,.53),(shoulder-.005,.93),(shoulder,.81),
                          (shoulder+.006,.21),(.281,.50),(.291,.12)],-790,-750,'Previous contact patch')
        # Track edges do not pick up uniformly. Some stretches are
        # still scuffed and some have been rubbed to a narrow glint.
        take=self.ramp(self.streak,[(.22,.31),(.46,.87),(.69,1.27)],
                       -804,-1070,'Shoulder pressure')
        wear=self.calc('MULTIPLY',take,wear,-429,-760)
        relief=self.calc('MULTIPLY',wear,-.084,-260,-700)
        gloss=self.calc('ADD',self.get('Roughness'),bias+.041,90,80)
        gloss=self.calc('ADD',gloss,relief,260,80)
        self.wire(gloss,self.p.inputs['Roughness'])
        abrasion=self.ramp(self.streak,[(.24,.19),(.43,.35),(.59,.74),(.75,.98)],
                           -330,625,'Longitudinal fibre')
        base_color=self.mix('MULTIPLY',strength,self.get('Base Color'),abrasion,100,425)
        brushed=self.mix('MULTIPLY',wear,base_color,(1.74,1.79,1.81,1.),420,425)
        self.wire(brushed,self.p.inputs['Base Color'])
        self.resin(index)
        self.pressure_marks(plate)
        # The dry grip is satin even at the hottest point of a tread.
        self.wire(self.calc('MAXIMUM',self.get('Roughness'),.271,528,2163),
                  self.p.inputs['Roughness'])
        # At very low incidence the individual pressure marks fall well
        # below one pixel. Let them read as one smooth reflection lobe.
        self.grazing(index)


def laminate():
    """One shared stripe and three unbroken air gaps. No stickers, no light."""
    plate=wear_plate()
    for i,center in enumerate(BANDS):
        Surface(bpy.data.materials[P+'Track %d'%(i+1)]).burnish(i,plate)
        q=Surface(bpy.data.materials[P+'Lay %d'%(i+1)])
        q.grain(i)
        q.brush(.24)
        q.pressure_marks(plate,True)
        for mark in (*WIPES,CHECK):
            band,sign,height=mark
            if band==i:
                q.smudge(center,sign,height,mark==CHECK)
        q.grazing(i)
    # The factory edge on the western tape is still bright under its lacquer.
    foil=Surface(bpy.data.materials[P+'Edge foil'])
    foil.brush(.47)
    foil.wire(foil.ramp(foil.distance('X',-shared.RIBBON_WIDTH/2,-1120,-615),
                        [(0.,.155),(.01,.23),(.09,.36)],-560,-600),
              foil.p.inputs['Roughness'])
    # Fine flashes on the foil are interrupted by oxide on the returns.
    scuff=foil.new('TexNoise',-1172,-230,'Rolled edge')
    scuff.inputs['Scale'].default_value=4.25
    scuff.inputs['Detail'].default_value=3.
    foil.wire(foil.g.outputs['Position'],scuff.inputs[0])
    flakes=foil.ramp(scuff.outputs['Fac'],[(.26,.31),(.46,.61),(.58,.91),(.71,1.26)],
                     -890,-230,'Tarnish')
    foil.wire(foil.mix('MULTIPLY',1.,shared.linear('#939B9E'),flakes,-491,-176),
              foil.p.inputs['Base Color'])
    foil.wire(foil.mix('MIX',flakes,(.55,)*3+(1.,),foil.get('Roughness'),-74,39),
              foil.p.inputs['Roughness'])
    foil.grazing()
    witness=Surface(bpy.data.materials[P+'Witness'])
    witness.p.inputs['Metallic'].default_value=.065
    witness.p.inputs['Specular IOR Level'].default_value=.77
    lacquer=witness.new('TexNoise',-1150,-325,'Wear on the witness lacquer')
    lacquer.inputs['Detail'].default_value=2.0
    lacquer.inputs['Scale'].default_value=.82
    witness.wire(witness.g.outputs['Position'],lacquer.inputs[0])
    witness.wire(witness.ramp(lacquer.outputs['Fac'],[(.28,.22),(.46,.30),(.71,.52)],
                              -812,-279,'Uneven sheen'),witness.p.inputs['Roughness'])
    witness.p.inputs['Coat Weight'].default_value=.39
    witness.p.inputs['Coat Roughness'].default_value=.21
    speck=witness.new('TexNoise',-1150,-783,'Lacquer fretting')
    speck.inputs['Scale'].default_value=24.5
    speck.inputs['Detail'].default_value=2.7
    witness.wire(witness.g.outputs['Position'],speck.inputs[0])
    dust=witness.mix('MIX',.69,lacquer.outputs['Fac'],speck.outputs['Fac'],-895,-748)
    loss=witness.ramp(dust,[(.48,.01),(.578,.17),(.624,.61),(.70,.75)],-645,-787,'Ragged ivory')
    witness.wire(witness.mix('MIX',loss,shared.linear(shared.SALT_IVORY),
                             shared.linear('#586069'),-369,-738),witness.p.inputs['Base Color'])
    witness.brush(.27)
    witness.grazing()


def ribbon(collection):
    # Keep the original strip topology all the way up to the invisible end.
    root = shared.ribbon(position=base.RIBBON, rotation=shared.SEA_ROT,
                         prefix=P, geo=False, length=base.RIBBON_LENGTH)
    base.collect(root, collection)
    laminate()
    return root


def finishes(b):
    m = b.m
    for key in ('graphite','ink','alloy','copper','rubber','tile'):
        m[key] = shared.material(key,P)
    m['liner'] = b.mat('Bituminous lining','#242F35',.34,.48)
    m['steel'] = b.mat('Gunmetal','#546169',.67,.33)
    m['casing'] = b.mat('Oxide blue','#334F60',.22,.41)
    m['pad'] = b.mat('Phosphated iron','#353A3C',.74,.45)
    m['patch'] = b.mat('Recoat','#6E7C7F',.4,.31)
    m['water'] = b.mat('Splash dark','#1D2429',.27,.26)
    m['oxide'] = b.mat('Old oxide','#674330',.41,.57)
    m['braid'] = b.mat('Ground braid','#56766B',.53,.4)
    m['nickel'] = shared._finish(b.mat('Replacement cap','#C9C9BA',.52,.33),(1.7,3.,.8),.14)
    m['hose'] = shared._finish(b.mat('Air jumper','#925131',.03,.5),(1.,2.,1.),.36)
    m['linen'] = shared._finish(b.mat('Faded binding','#BEB59B',.06,.57),(3.,2.,1.),.27)
    m['binding'] = shared._finish(b.mat('Old ochre webbing','#AA774A',.01,.74),(4.,2.,3.),.21)
    m['prism'] = b.mat('EMIT_Pit glass','#D9C8A6',.05,.38)
    nt = m['prism'].node_tree
    bs = nt.nodes.get('Principled BSDF')
    k = nt.nodes.new('ShaderNodeBlackbody')
    k.location = (-280,-420)
    k.inputs['Temperature'].default_value = 3200.
    nt.links.new(k.outputs[0],bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value = 1.5
    for key in ('casing','liner','steel','alloy','pad','patch','graphite','copper','braid'):
        shared._finish(m[key], (1.5,1.3,.54), .26,
                       '#695648' if key=='casing' else None, .647)


def shaft(b,f):
    m = b.m
    h = FLOOR-BED
    b.box('Double bottom',(0,0,BED+.11),(2*W,2*D,.22),m['liner'])
    for s in SIDES:
        for pos,size in [((s*(W-.045),0,FLOOR-h/2),(.09,D*2,h)),
                         ((0,s*(D-.045),FLOOR-h/2),(W*2-.18,.09,h))]:
            b.box('Shaft plating',pos,size,m['liner'],.006)
        for z in (FLOOR-.27, 2.2,-1.9,-5.76,-13.8,-17.28):
            f.block(m['graphite'],(s*(W-.18),0,z),(.19,D*2-.18,.32))
            f.block(m['graphite'],(0,s*(D-.152),z),(W*2-.54,.13,.32))
            f.block(m['steel'],(s*(W-.28),0,z),(.032,D*2-.18,.39))
            f.block(m['steel'],(0,s*(D-.22),z),(W*2-.54,.023,.39))


def coaming(b,f):
    """Removable chafe angles below the floor. Leave the brass datum to HALL."""
    m=b.m
    rng=random.Random(SEED+3)
    for s in SIDES:
        # Long sides and returns have staggered joints and strips of weather seal.
        for axis in (0,1):
            edge,extent=(D,W-.316) if axis==0 else (W,D-.09)
            def pt(u,depth,height):
                v=s*(edge-depth)
                return (u,v,FLOOR-height) if axis==0 else (v,u,FLOOR-height)
            def size(a,h,d):
                return (a,h,d) if axis==0 else (h,a,d)
            f.block(m['rubber'],pt(0,.134,.068),size(2*extent,.096,.114))
            b.box('Scuff rail',pt(0,.227,.095),size(2*extent,.11,.049),
                  m['pad'],.006)
            # The top of the rubbing flange is polished in broken patches
            # where access panels have been lifted back across it.
            if s<0:
                for j in range(4):
                    a=rng.uniform(-extent+.34,extent-.85)
                    for q in range(5):
                        length=rng.uniform(.051,.532)
                        d=rng.uniform(.278,.301)
                        midpoint=a+length/2+rng.uniform(-.126,.209)
                        f.block(m['steel'] if j else m['alloy'],
                                pt(midpoint,d,.0214-.00037*q),size(length,.009,.0017))
            seams=(-extent,-extent*.58-.18*s,-.58+axis*.38,
                   extent*.34-.12*s,extent*.75,extent)
            for i,(u,v) in enumerate(zip(seams,seams[1:])):
                c=(u+v)/2
                tint=m['steel'] if (s,axis,i)==(-1,1,1) else m['graphite']
                b.box('Chafe angle',pt(c,.199,.044),size(v-u-.008,.225,.044),
                      tint,.006)
                f.block(tint,pt(c,.304,.096),size(v-u-.009,.017,.083))
                f.block(m['pad'],pt(c,.305,.238),size(v-u-.016,.024,.172))
                for a in (u+.091,v-.091):
                    f.rod(m['rubber'],pt(a,.21,.025),pt(a,.21,.019),.036,12)
                    f.rod(m['steel'],pt(a,.21,.021),pt(a,.21,.012),.026,6)
                for j in range(4):
                    a=rng.uniform(u+.09,v-.09)
                    length=rng.uniform(.026,.119)
                    f.block(m['steel'] if j else m['oxide'],pt(a,.310,.043),
                            size(length,.007,.011))
                for j in range(3):
                    a=u+(j+.5)*(v-u)/3
                    f.rod(m['steel'],pt(a,.309,.224),pt(a,.345,.224),.036,6)
                    f.rod(m['pad'],pt(a,.343,.224),pt(a,.347,.224),.016,6)
                # A service cutout with a doubled face under each clamp.
                f.block(m['steel'],pt(v-.08,.321,.375),size(.139,.043,.172))
                f.rod(m['pad'],pt(v-.08,.336,.377),pt(v-.08,.379,.377),.051,6)


def flake(f,mat,rng,origin,u,v,length,width,steps=19):
    """Thin, irregular islands of showing primer or water on a planar seat."""
    o,a,b=map(Vector,(origin,u,v))
    verts=[]
    for i in range(steps):
        t=i/(steps-1)
        centre=o+a*(t*length)
        # Notches in the outside edge. Oxide is allowed to creep inwards.
        d=width*(.17+.83*math.sin(t*math.pi)**.6)
        for q in (-rng.uniform(.04,.6),rng.triangular(.15,1.,.47)):
            verts.append(tuple(centre+b*(q*d)))
    f.add(mat,verts,[(i,i+2,i+3,i+1) for i in range(0,steps*2-2,2)])


def splash_tracks(b,f):
    m=b.m
    rng=random.Random(SEED+1)
    for s,y,drop in SPLASHES:
        # Gravity draws a broken curtain below the bottom of the first frame.
        for i in range(12):
            side=rng.uniform(-.185,.185)
            reach=drop*(.42+.58*(1.-abs(side)/.185))*rng.uniform(.5,1.24)
            flake(f,m['water'] if i!=1 else m['oxide'],rng,
                  (s*(W-.091-.00025*i),y+side,FLOOR-.425),
                  (0.,rng.uniform(-.01,.01),-1.),(0.,1.,0.),
                  reach,rng.uniform(.018,.078),13)


def chipped_seats(b,f):
    m=b.m
    rng=random.Random(SEED+2)
    for x in AXLE_STANDS:
        # An impact on each of the two inboard lifting faces, down to primer.
        s=math.copysign(1.,x)
        edge=x-s*.772
        for i in range(15):
            reach=rng.uniform(.016,.19)
            y=RY+rng.uniform(1.0,1.61) if s>0 else RY+rng.uniform(-1.68,-1.29)
            z=RZ-rng.triangular(.906,1.19,.951)
            flake(f,m['oxide'] if i%3 else m['steel'],rng,
                  (edge-s*.00027*i,y,z),(0.,-s,.17),(0.,0.,1.),reach,
                  rng.uniform(.012,.055),10)


def bonding(b,f):
    """Flexible tinned braids between split blocks and their hold-downs."""
    m=b.m
    for x in AXLE_STANDS:
        s=math.copysign(1.,x)
        u=x+s*.798
        # One flat U beyond each axle end. Its bent legs end under copper lugs.
        verts,faces=[],[]
        for j in range(BRAID_SEGS+1):
            t=j/BRAID_SEGS
            a=math.pi*t
            y=RY+1.12+.51*math.cos(a)
            z=RZ-.983+.435*t-(1.22+.091*s)*math.sin(a)
            dx=s*(.137*math.sin(a)+.037*math.sin(2*a))
            v=Vector((u+dx,y,z))
            side=Vector((0.,.435-(1.22+.091*s)*math.pi*math.cos(a),
                         .51*math.pi*math.sin(a))).normalized()
            normal=Vector((1.,0.,0.))
            for q,r in ((-1,-1),(1,-1),(1,1),(-1,1)):
                verts.append(tuple(v+normal*(q*.005)+side*(r*.038)))
            if j:
                k=(j-1)*4
                for t0 in range(4):
                    t1=(t0+1)%4
                    faces.append((k+t0,k+t1,k+4+t1,k+4+t0))
        f.add(m['braid'],verts,faces,[True]*len(faces))
        for y,z in [(RY+1.63,RZ-.983),(RY+.61,RZ-.548)]:
            f.rod(m['pad'],(x+s*.586,y,z),(u,y,z),.115,20)
            f.block(m['copper'],(u+s*.009,y,z),(.026,.135,.166))
            f.rod(m['steel'],(u,y,z),(u+s*.052,y,z),.06,6)


def wrapped_pack(b,i):
    """Continue the actual cross-section at the tangent, outer surface first.

    In the unwinding direction the radius grows by one gauge per turn.
    Only the last turn is exposed. The hidden plies share a solid core.
    """
    band=bpy.data.objects[P+'Band %02d'%(i+1)]
    me=band.data
    y=shared.SEA_GAUGE/2
    # Copy the cut positions on the south face. Both faces have the same order.
    cuts=[(v.co.x,me.polygons[v.index].material_index) for v in
          list(me.vertices)[:len(me.vertices)//2] if v.co.y<0]
    width=len(cuts)
    p,faces,slots,soft=[],[],[],[]
    def quad(v,slot,smooth=True):
        faces.append(v)
        slots.append(slot)
        soft.append(smooth)
    for j in range(PACK_STEPS+1):
        t=j/PACK_STEPS
        a=math.tau*t
        # Ease onto the next wrap without a kink in the tangent.
        r=R+y-2*y*(t-math.sin(a)/math.tau)
        c,s=math.cos(a),math.sin(a)
        k=len(p)
        for u,idx in cuts:
            p.append((u,RY+r*c,RZ-r*s))
        for u,idx in (cuts[0],cuts[-1]):
            p.append((u,RY+CORE_RADIUS*c,RZ-CORE_RADIUS*s))
        if j:
            prev=k-width-2
            for q,(_,slot) in enumerate(cuts[:-1]):
                quad((prev+q,prev+q+1,k+q+1,k+q),slot)
            for q,u in ((0,width),(width-1,width+1)):
                face=(prev+q,k+q,k+u,prev+u)
                quad(face[::-1] if q else face,2+2*i,False)
    ob=b.mesh('Wound pack %02d'%(i+1),p,faces,me.materials[0])
    for mat in list(me.materials)[1:]:
        ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index',slots)
    ob.data.polygons.foreach_set('use_smooth',soft)


def reel(b,f):
    m=b.m
    b.cyl('Through shaft',base.REEL,.461,8.22,m['steel'],'X',.036,64)
    b.cyl('Mandrel',base.REEL,CORE_RADIUS+.002,3.34,m['pad'],'X',.018,PACK_STEPS)
    for i in range(len(BANDS)):
        wrapped_pack(b,i)
    for s in SIDES:
        b.cyl('Brake cheek',(s*1.598,RY,RZ),R+.062,.117,m['casing'],'X',.015,96)
        b.cyl('Disc carrier',(s*1.76,RY,RZ),1.24,.29,m['pad'],'X',.028,72)
        b.cyl('Friction face',(s*1.967,RY,RZ),2.005,.153,m['steel'],'X',.009,96)
        b.cyl('Rotor web',(s*2.057,RY,RZ),1.392,.061,m['graphite'],'X',.022,80)
        b.cyl('Clamping boss',(s*2.17,RY,RZ),.853,.23,m['pad'],'X',.056,64)
        f.rod(m['alloy'],(s*2.198,RY,RZ),(s*2.301,RY,RZ),.626,64)
        for j in range(BOSS_BOLTS):
            a=(j+.31)*math.tau/BOSS_BOLTS
            y,z=RY+1.135*math.cos(a),RZ+1.135*math.sin(a)
            f.rod(m['pad'],(s*2.078,y,z),(s*2.108,y,z),.106,16)
            f.rod(m['steel'],(s*2.102,y,z),(s*2.169,y,z),.087,6)
        # Lathe rings on the swept annulus. Flat, unbroken pad contact.
        for j,r in enumerate((1.548,1.587,1.806,1.899,1.934)):
            ring=[]
            for k in range(97):
                a=k*math.tau/96
                ring.extend((s*2.044,RY+rad*math.cos(a),RZ+rad*math.sin(a))
                            for rad in (r,r+.005+.001*j))
            faces=[(k,k+1,k+3,k+2) for k in range(0,192,2)]
            f.add(m['pad'] if j%2 else m['graphite'],ring,faces)


def guard(f,mat,xa,xb,r,angle0,angle1,thick=.026,n=24):
    """Bent plate with two real walls, returned edges and a small tangential lip."""
    verts,faces=[],[]
    for j in range(n+1):
        a=math.radians(angle0+(angle1-angle0)*j/n)
        for x,rad in ((xa,r),(xb,r),(xb,r+thick),(xa,r+thick)):
            verts.append((x,RY+rad*math.cos(a),RZ+rad*math.sin(a)))
        if j:
            k=(j-1)*4
            for i in range(4):
                q=(i+1)%4
                faces.append((k+i,k+q,k+4+q,k+4+i))
    faces.extend([(3,2,1,0),tuple(range(n*4,n*4+4))])
    if xa>xb:
        faces=[v[::-1] for v in faces]
    f.add(mat,verts,faces)


def brakes(b,f):
    m=b.m
    for s in SIDES:
        # Each yoke stands on a torque arm from the axle stand. The pair of
        # pistons bear on the two flat faces of the rotor, clear of the wraps.
        b.box('Torque arm',(s*2.39,RY+1.636,RZ-.759),(.292,.542,.623),
              m['graphite'],.054)
        b.box('Shoe carrier',(s*2.373,RY+1.630,RZ),(.216,.576,1.74),
              m['casing'],.047)
        for ang in CLAMP_ANGLES:
            a=math.radians(ang)
            def loc(d,r):
                return (s*d,RY+r*math.cos(a),RZ+r*math.sin(a))
            for side in SIDES:
                b.box('Lining',loc(1.967+side*.104,1.764),(.055,.366,.46),
                      m['pad'],.014,(a,0,0))
                b.box('Hydraulic shoe',loc(1.967+side*.205,1.78),
                      (.158,.49,.599),m['casing'],.023,(a,0,0))
                f.rod(m['steel'],loc(1.967+side*.24,1.779),
                      loc(1.967+side*.302,1.779),.19,32)
            b.box('Shoe bridge',loc(1.967,2.076),(.552,.102,.497),m['pad'],.022,(a,0,0))
        guard(f,m['casing'],s*1.704,s*2.34,2.176,-31,31)
        for x in (1.711,2.314):
            guard(f,m['steel'],s*x,s*(x+.019),2.131,-31,31,.055)
        if s>0:
            guard(f,m['patch'],1.811,2.36,2.20,-4.5,10,.019,10)
            for x in (1.88,2.28):
                for ang in (-3.,8.5):
                    a=math.radians(ang)
                    def tip(r):
                        return x,RY+r*math.cos(a),RZ+r*math.sin(a)
                    f.rod(m['alloy'],tip(2.202),tip(2.246),.033,6)
        # Concentric standoffs keep the guard straps directly on the bridges.
        for a0 in CLAMP_ANGLES:
            a=math.radians(a0)
            for u in (1.744,2.179):
                def boss(r):
                    return s*u,RY+r*math.cos(a),RZ+r*math.sin(a)
                f.rod(m['pad'],boss(2.122),boss(2.178),.057,16)
                f.rod(m['steel'],boss(2.194),boss(2.212),.055,16)
                f.rod(m['pad'],boss(2.21),boss(2.244),.042,6)
        # Pressure and return pair with bulkhead unions on the stand.
        for j in range(2):
            x=s*(2.515+j*.104)
            z=RZ+.555-.231*j
            end=RZ-.993-.133*j
            path=[(s*2.42,-.472,z),(x,-.472,z),(x+s*.05,-.423,z-.051),
                  (x+s*.05,-.37,RZ-.28),(x+s*.063,-.341,RZ-.37),
                  (x+s*.082,-.17,RZ-.453),(x+s*.086,-.031,RZ-.56),
                  (x+s*.086,-.031,end),(x+s*.086,-.205,end)]
            f.tube(m['steel'] if j else m['copper'],bend(path,.064,4),.021,10)
            f.rod(m['pad'],(s*2.443,-.472,z),(x,-.472,z),.052,6)
            f.rod(m['steel'],(x+s*.086,-.157,end),(x+s*.086,-.096,end),.056,6)
            f.rod(m['pad'],(x+s*.086,-.109,end),(x+s*.086,-.074,end),.039,12)
        f.block(m['steel'],(s*2.65,-.093,RZ-.697),(.242,.179,.06))
        f.block(m['pad'],(s*2.65,-.156,RZ-.802),(.242,.064,.234))
        # A small pressure test stub next to the change of direction.
        f.rod(m['copper'],(s*2.46,-.637,RZ+.196),(s*2.56,-.637,RZ+.196),.061,6)
        f.rod(m['rubber'],(s*2.543,-.637,RZ+.196),(s*2.599,-.637,RZ+.196),.049,14)


def girders(b,f):
    """Deep welded frames taking upward load down into ballast."""
    m=b.m
    top=RZ-1.337
    low=BED+.514
    for x in AXLE_STANDS:
        for dy in POST_OFFSETS:
            y=RY+dy
            h=top-low
            c=(top+low)*.5
            b.box('Hold down girder',(x,y,c),(.216,.88,h),m['graphite'],.018)
            for e in SIDES:
                b.box('Welded flange',(x,y+e*.455,c),(1.19,.129,h),m['graphite'],.012)
                f.block(m['steel'],(x+e*.328,y,c),(.061,.898,h))
                for z in (low+.33,low+2.38,top-.4):
                    f.block(m['pad'],(x+e*.305,y,z),(.568,.804,.088))
            b.box('Flange cap',(x,y,top-.076),(1.41,1.29,.166),m['pad'],.022)
            b.box('Ballast shoe',(x,y,BED+.37),(1.51,1.36,.32),m['steel'],.027)
            for dx in STUD_OFFSETS:
                for e in SIDES:
                    p,q=x+dx,y+e*.274
                    f.rod(m['pad'],(p,q,low),(p,q,low+.049),.109,18)
                    f.rod(m['steel'],(p,q,low+.042),(p,q,low+.151),.102,6)
                    f.rod(m['pad'],(p,q,low+.15),(p,q,low+.214),.069,16)


def supports(b,f):
    m = b.m
    for x in AXLE_STANDS:
        s=math.copysign(1,x)
        b.box('Axle stand',(x,RY,RZ-1.09),(1.54,3.95,.51),m['casing'],.052)
        b.box('Saddle',(x,RY,RZ-.50),(1.29,1.792,.81),m['steel'],.065)
        b.cyl('Split bearing',(x,RY,RZ),.89,1.28,m['casing'],'X',.05,60)
        b.cyl('Seal',(x+s*.65,RY,RZ),.75,.11,m['pad'],'X',.025,56)
        f.rod(m['alloy'],(x+s*.71,RY,RZ),(x+s*.819,RY,RZ),.489,52)
        f.rod(m['graphite'],(x+s*.918,RY,RZ),(x+s*.958,RY,RZ),.402,56)
        f.rod(m['pad'],(x+s*.954,RY,RZ),(x+s*1.03,RY,RZ),.271,12)
        for a in LOCK_ANGLES:
            ang=math.radians(a)
            y,z=RY+.681*math.cos(ang),RZ+.681*math.sin(ang)
            b.box('Bearing lock plate',(x+s*.705,y,z),(.122,.30,.48),m['steel'],.018,(ang,0,0))
            for j in SIDES:
                v=y-j*.147*math.sin(ang)
                w=z+j*.147*math.cos(ang)
                f.rod(m['pad'],(x+s*.746,v,w),(x+s*.79,v,w),.07,16)
                f.rod(m['alloy'],(x+s*.785,v,w),(x+s*.83,v,w),.052,6)


def bearing_caps(b,f):
    """Joint flanges, grease ports and wear at each split bearing."""
    m=b.m
    rng=random.Random(SEED+8)
    for x in AXLE_STANDS:
        s=math.copysign(1,x)
        for side in SIDES:
            y=RY+side*.929
            b.box('Bearing flange',(x,y,RZ-.042),(1.154,.41,.199),m['casing'],.036)
            f.block(m['pad'],(x,y+side*.007,RZ+.055),(1.12,.396,.027))
            b.box('Cap flange',(x,y,RZ+.141),(1.134,.405,.154),m['steel'],.019)
            for dx in (-.39,0.,.39):
                u=x+dx
                v=y+.059*side
                f.rod(m['pad'],(u,v,RZ+.211),(u,v,RZ+.247),.107,20)
                f.rod(m['graphite'],(u,v,RZ+.242),(u,v,RZ+.338),.089,6)
                f.rod(m['steel'],(u,v,RZ+.331),(u,v,RZ+.372),.059,16)
            for j in range(7):
                flake(f,m['oxide'] if j%4 else m['alloy'],rng,
                      (x+rng.uniform(-.41,.26),y+side*(.2054+.00028*j),RZ+rng.uniform(-.104,-.022)),
                      (1.,0.,.066),(0.,0.,1.),rng.uniform(.034,.19),rng.uniform(.012,.031),7)
        # Captive oil cap and fluted grip.
        u=x+s*.168
        f.rod(m['graphite'],(u,RY,RZ+.85),(u,RY,RZ+.946),.181,24)
        f.rod(m['steel'],(u,RY,RZ+.937),(u,RY,RZ+.972),.165,32)
        f.rod(m['copper'],(u,RY,RZ+.967),(u,RY,RZ+1.051),.123,8)
        f.rod(m['pad'],(u,RY,RZ+1.043),(u,RY,RZ+1.097),.125,24)
        for j in range(8):
            a=j*math.tau/8
            v,w=u+.113*math.cos(a),RY+.113*math.sin(a)
            f.rod(m['rubber'],(v,w,RZ+1.061),(v,w,RZ+1.094),.015,8)
        # A solid metal lifting eye, with actual daylight through the centre.
        u=x-s*.331
        f.block(m['steel'],(u,RY,RZ+.885),(.18,.281,.067))
        f.rod(m['pad'],(u,RY,RZ+.912),(u,RY,RZ+.972),.092,6)
        points=[(u,RY+.135*math.sin(k*math.tau/28),
                   RZ+1.081-.135*math.cos(k*math.tau/28)) for k in range(29)]
        f.tube(m['steel'],points,.037,12)


def studs(b,f):
    m=b.m
    rng=random.Random(SEED+4)
    for x in AXLE_STANDS:
        for dy in POST_OFFSETS:
            for dx in STUD_OFFSETS:
                for e in SIDES:
                    p,q=x+dx,RY+dy+e*.201
                    deep=dx*x>0 and dy*e>0
                    z=RZ-(.824 if deep else .834)
                    if deep:
                        f.rod(m['rubber'],(p,q,z-.036),(p,q,z),.182,24)
                    f.rod(m['pad'],(p,q,z-.006),(p,q,z+.04),.15,24)
                    f.rod(m['steel'],(p,q,z+.038),(p,q,z+.16),.123,6)
                    end=z+.16+rng.uniform(.073,.112)
                    f.rod(m['pad'],(p,q,z+.152),(p,q,end),.072,24)
                    for j in range(1,6):
                        v=end-j*.012
                        f.rod(m['steel'],(p,q,v),(p,q,v+.005),.075,16)


def bend(points,radius=.086,n=5):
    """Short smooth tangent bends while leaving the runs between them straight."""
    pts=list(map(Vector,points))
    out=[pts[0]]
    for a,b,c in zip(pts,pts[1:],pts[2:]):
        d=min(radius,(a-b).length*.49,(b-c).length*.49)
        p=b+(a-b).normalized()*d
        q=b+(c-b).normalized()*d
        for k in range(n+1):
            t=k/n
            out.append(p.lerp(b,t).lerp(b.lerp(q,t),t))
    return out+[pts[-1]]


def wash(b,f):
    """Opposed air knives and return slots. The laminate runs dry."""
    m=b.m
    for s in SIDES:
        y,z=s*.437,WASH_Z
        b.box('Wash bar',(0,y,z),(3.75,.233,.255),m['casing'],.021)
        # Four independent cartridges serviced from the outside.
        for x in BANDS:
            b.box('Slot lip',(x,y-s*.137,z),(.732,.05,.119),m['steel'],.012)
            f.block(m['rubber'],(x,y-s*.163,z),(.69,.012,.055))
            f.block(m['alloy'],(x,y-s*.166,z+.019),(.682,.014,.01))
            f.block(m['pad'],(x,y+s*.122,z),(.699,.029,.172))
            f.block(m['graphite'],(x,y+s*.138,z),(.665,.017,.136))
            f.block(m['steel'],(x,y,z+.129),(.561,.151,.012))
            for t in SIDES:
                f.rod(m['pad'],(x+t*.242,y,z+.133),(x+t*.242,y,z+.145),.024,6)
                for h in (-.043,.043):
                    f.rod(m['steel'],(x+t*.299,y+s*.141,z+h),
                          (x+t*.299,y+s*.162,z+h),.018,6)
        for e in SIDES:
            # Hollow extrusions mounted to bogie feet on the shaft plate.
            b.box('Header bracket',(e*(W+1.72)/2,y,z),(W-1.99,.176,.184),m['graphite'],.009)
            b.box('Wall plate',(e*(W-.16),y,z),(.16,.475,.489),m['steel'],.018)
            for t in SIDES:
                f.block(m['pad'],(e*(W+1.69)/2,y,z+t*.098),(W-1.94,.24,.035))
                for h in SIDES:
                    v,w=y+t*.174,z+h*.161
                    f.rod(m['pad'],(e*(W-.226),v,w),(e*(W-.275),v,w),.039,6)
            b.box('Return block',(e*1.904,y,z),(.093,.254,.274),m['steel'],.013)
            # Parallel air line, dry return on the other side of each header.
            f.rod(m['steel'],(e*1.771,y+s*.153,z-.018),
                  (e*(W-.22),y+s*.153,z-.018),.044,18)
            f.rod(m['pad'],(e*1.761,y+s*.153,z-.018),(e*1.925,y+s*.153,z-.018),.059,10)
            f.rod(m['steel'],(e*1.804,y+s*.179,z-.018),(e*1.804,y+s*.101,z-.018),.049,12)
            for u in (2.71,3.69,4.478):
                f.rod(m['copper'] if u==3.69 else m['pad'],(e*(u-.067),y+s*.153,z-.018),
                      (e*(u+.064),y+s*.153,z-.018),.066,8)
                f.block(m['steel'],(e*u,y+s*.079,z),(.061,.181,.161))


def sensor_loop(b,f,e,s,x,y,z):
    """A free maintenance bight outside the scanner, clamped at both glands."""
    m=b.m
    rng=random.Random(SEED+15+2*e+s)
    sag=rng.uniform(.61,.786)
    f.rod(m['steel'],(x+e*.118,y,z),(x+e*.176,y,z),.055,6)
    f.rod(m['rubber'],(x+e*.156,y,z),(x+e*.213,y,z),.036,14)
    u=x+e*.746
    v=y+s*.281
    f.block(m['ink'],(u,y+s*.186,WASH_Z-.185),(.19,.222,.173))
    f.block(m['steel'],(u,y+s*.177,WASH_Z-.103),(.156,.187,.064))
    f.rod(m['steel'],(u,v,WASH_Z-.212),(u,v,WASH_Z-.317),.054,6)
    f.rod(m['rubber'],(u,v,WASH_Z-.294),(u,v,WASH_Z-.352),.036,14)
    def path(t):
        # 3D cubic with a long near-vertical drop after the cable gland.
        a=Vector((x+e*.195,y,z))
        c=Vector((x+e*.58,v+s*.214,z-sag*1.43))
        if t<.5:
            b0=Vector((x+e*.504,y+s*.214,z))
            b1=Vector((x+e*.28,v+s*.28,z-sag*1.43))
            u0,u1,u2,u3=a,b0,b1,c
            t*=2
        else:
            b0=c+Vector((e*.229,0,0))
            b1=Vector((u,v,WASH_Z-sag*.95))
            u0,u1,u2,u3=c,b0,b1,Vector((u,v,WASH_Z-.338))
            t=2*t-1
        return (1-t)**3*u0+3*t*(1-t)**2*u1+3*t*t*(1-t)*u2+t**3*u3
    pts=[path(j/LOOP_SEGS) for j in range(LOOP_SEGS+1)]
    f.tube(m['rubber'],pts,.022,12)
    for i in (1,2,3,LOOP_SEGS-3,LOOP_SEGS-2):
        a=pts[i]
        d=(pts[i+1]-pts[i-1]).normalized()*.008
        f.rod(m['pad'],a-d,a+d,.026,10)
    if e==1 and s==-1:
        f.rod(m['patch'],path(.18),path(.20),.0235,12)


def sensors(b,f):
    m=b.m
    for e,s in HEADS:
        x,y,z=e*1.68,s*.437,WASH_Z+.28
        fresh=(e,s)==(1,-1)
        # Fixed beam, slotted adjusting shoe, edge optics aimed at the last
        # millimetres of foil. No protrusion near the drive lands.
        b.box('Slotted foot',(x,y,z-.138),(.306,.226,.043),m['steel'],.007)
        b.box('Edge scanner',(x,y,z),(.245,.246,.254),m['ink'],.014)
        b.box('Sensor shield',(x,y,z+.134),(.32,.358,.025),
              m['patch'] if fresh else m['casing'],.008)
        for dx in SIDES:
            f.block(m['patch'] if fresh else m['casing'],(x+dx*.151,y,z+.103),
                    (.016,.345,.067))
            for dy in SIDES:
                f.rod(m['steel'],(x+dx*.101,y+dy*.104,z+.142),
                      (x+dx*.101,y+dy*.104,z+.159),.014,6)
                f.rod(m['pad'],(x+dx*.101,y+dy*.104,z+.157),
                      (x+dx*.101,y+dy*.104,z+.161),.007,6)
        def along(t):
            return (x-e*.15*t,y*(1-t),z)
        for lo,hi,r,mat in ((.18,.385,.091,'pad'),(.348,.43,.079,'steel'),
                             (.404,.51,.069,'graphite'),(.509,.534,.073,'alloy'),
                             (.53,.548,.065,'rubber'),(.54,.55,.05,'tile')):
            f.rod(m[mat],along(lo),along(hi),r,24)
        # Serrated focus collar and a doubled return on the renewed shield.
        for k in range(3):
            f.rod(m['pad'],along(.408+.031*k),along(.424+.031*k),.073,20)
        if fresh:
            f.block(m['alloy'],(x,y+s*.176,z+.121),(.276,.01,.044))
        b.box('Back cap',(x,y+s*.126,z),(.192,.027,.208),m['steel'],.01)
        f.block(m['pad'],(x,y+s*.14,z),(.142,.015,.122))
        f.block(m['patch'],(x,y+s*.149,z),(.093,.004,.046))
        for t in SIDES:
            for h in SIDES:
                f.rod(m['alloy'],(x+t*.071,y+s*.136,z+h*.084),
                      (x+t*.071,y+s*.148,z+h*.084),.011,6)
        sensor_loop(b,f,e,s,x,y,z)


def diffusers(b,f):
    """Rake the scanner mouths, both luminous faces hidden from the aisle."""
    m=b.m
    for x,y,z in DIFFUSERS:
        s=math.copysign(1,x)
        b.box('Lamp housing',(x,y,z),(1.64,.229,.315),m['graphite'],.026)
        b.box('Rubber bead',(x,y+.112,z),(1.535,.023,.26),m['rubber'],.009)
        b.box('Maintenance diffuser',(x,y+.124,z),(1.47,.021,.219),m['prism'],.009)
        b.box('Upper glare shield',(x,y+.213,z+.139),(1.60,.242,.036),m['ink'],.009)
        b.box('Cowl',(x,y+.148,z-.139),(1.60,.131,.03),m['ink'],.008)
        for i in range(-(LOUVRES//2), LOUVRES//2+1):
            f.block(m['steel'],(x+i*.123,y+.178,z),(.011,.10,.238))
        for e in SIDES:
            f.block(m['ink'],(x+e*.765,y+.16,z),(.059,.155,.278))
            # Tube arms and a cradle for each end, outboard of the sight line.
            x0=x+e*.64
            f.rod(m['steel'],(x0,y,z-.15),(x0,y,WASH_Z-.303),.038)
            f.block(m['pad'],(x0,y,WASH_Z-.305),(.094,.197,.092))
            f.block(m['graphite'],(x0,(y-.437)/2,WASH_Z-.315),
                    (.074,-y-.292,.072))
            f.block(m['steel'],(x0,-.437,WASH_Z-.22),(.117,.243,.254))
        # Two pressure seals, recessed rear cover, wet cable gland.
        b.box('Cover bead',(x,y-.117,z),(1.54,.016,.262),m['rubber'],.007)
        b.box('Rear cover',(x,y-.123,z),(1.51,.028,.243),m['graphite'],.012)
        for j in (-2,-1,0,1,2):
            f.block(m['steel'],(x+.19*s,y-.146,z+.033*j),(.867,.025,.011))
        for q in (-.698,-.302,.302,.698):
            for h in (-.091,.091):
                f.rod(m['steel'],(x+q,y-.13,z+h),(x+q,y-.152,z+h),.015,6)
        f.block(m['steel'],(x-s*.471,y-.144,z),(.318,.012,.13))
        f.block(m['pad'],(x-s*.49,y-.152,z),(.21,.009,.093))
        f.rod(m['steel'],(x+s*.808,y,z),(x+s*.871,y,z),.052,6)
        u=x+1.033*s
        p=(u,-.616,WASH_Z+.019)
        f.block(m['pad'],(u,-.516,WASH_Z+.019),(.117,.19,.144))
        f.rod(m['steel'],p,(u,-.681,WASH_Z+.019),.047,6)
        f.tube(m['rubber'],bend([(x+.86*s,y,z),(x+1.05*s,y,z),
                             (u,y+.14,z-.082),(u,-.735,WASH_Z+.019),
                             (u,-.662,WASH_Z+.019)],.092),.022,10)


def air_service(b,f):
    """Filter and a flexible jumper on the near side of the air knife.
    The scan heads themselves stay aligned. All service fittings are outboard
    of the optics and entirely below the walking surface.
    """
    m=b.m
    z=WASH_Z
    x=-2.84
    # Coalescer bolted onto the west air feed. The bowl points down to drain.
    b.box('Filter shoe',(x,-.477,z+.152),(.334,.218,.096),m['steel'],.011)
    b.box('Filter casting',(x,-.612,z+.299),(.279,.298,.211),m['patch'],.032)
    b.box('Filter neck',(x,-.490,z+.257),(.178,.179,.222),m['casing'],.019)
    for t in SIDES:
        f.rod(m['pad'],(x+t*.129,-.46,z+.197),(x+t*.129,-.46,z+.219),.028,6)
    for a,h,r,k in ((-.069,.18,.085,'ink'),(.163,.213,.101,'steel'),
                    (.395,.465,.110,'pad'),(.458,.508,.092,'steel'),
                    (.503,.601,.067,'rubber'),(.590,.618,.045,'copper')):
        f.rod(m[k],(x,-.679,z+a),(x,-.679,z+h),r,20)
    for j in range(10):
        a=j*math.tau/10
        u,v=x+.066*math.cos(a),-.679+.066*math.sin(a)
        f.rod(m['pad'],(u,v,z+.513),(u,v,z+.59),.012,8)
    # The feed elbow runs up behind the bowl. A weathered red-brown
    # flexible line has been crimped between the regulator and the block.
    f.tube(m['steel'],bend([(x-.477,-.596,z),(x-.477,-.596,z+.30),
                           (x-.109,-.596,z+.30)],.102),.043,14)
    f.rod(m['copper'],(x-.30,-.596,z+.30),(x-.19,-.596,z+.30),.065,6)
    f.rod(m['alloy'],(x-.207,-.596,z+.30),(x-.131,-.596,z+.30),.052,10)
    inlet=-2.056
    b.box('Knife inlet',(inlet,-.419,z+.172),(.20,.193,.132),m['steel'],.017)
    b.box('Knife key',(inlet,-.523,z+.165),(.122,.021,.077),m['pad'],.009)
    f.rod(m['alloy'],(inlet,-.423,z+.213),(inlet,-.423,z+.327),.062,6)
    f.rod(m['pad'],(x+.108,-.596,z+.30),(x+.227,-.596,z+.30),.065,6)
    def hose(t):
        a=Vector((x+.201,-.596,z+.30))
        c=Vector((x+.456,-.596,z+.30))
        d=Vector((inlet,-.423,z+.70))
        e=Vector((inlet,-.423,z+.308))
        s=1-t
        return s*s*s*a+3*t*s*s*c+3*t*t*s*d+t*t*t*e
    f.tube(m['hose'],[hose(j/38) for j in range(39)],.035,14)
    for u,v in ((.0,.101),(.844,1.)):
        f.tube(m['steel'],[hose(u+(v-u)*j/9) for j in range(10)],.044,12)
        for j in range(3):
            t=u+(v-u)*(.17+.312*j)
            f.rod(m['alloy'],hose(t-.009),hose(t+.009),.049,12)
    f.tube(m['linen'],[hose(.21+.017*j) for j in range(5)],.037,12)
    # A small face gauge on the inclined Y port, deep in the shadow.
    for a,d,r,k in ((.73,.813,.104,'ink'),(.802,.842,.099,'alloy'),
                    (.837,.846,.083,'pad'),(.844,.848,.076,'linen')):
        f.rod(m[k],(x,-a,z+.299),(x,-d,z+.299),r,32)
    f.rod(m['ink'],(x,-.851,z+.299),(x+.031,-.851,z+.348),.007,8)
    f.rod(m['ink'],(x,-.846,z+.299),(x,-.855,z+.299),.016,14)

    # Less bulky hard feed at the opposite end, with a service loop to
    # keep the air line clear of the signal cable as the optics are changed.
    f.tube(m['alloy'],bend([(2.189,-.432,z+.079),(2.189,-.432,z+.301),
               (2.337,-.432,z+.404),(2.641,-.432,z+.404),(2.766,-.588,z+.25),
               (2.766,-.588,z+.016)],.069),.025,12)
    for p,q in ((2.189,-.432),(2.766,-.588)):
        f.rod(m['steel'],(p,q,z+.022),(p,q,z+.153),.062,6)
        f.rod(m['copper'],(p,q,z+.15),(p,q,z+.207),.048,8)
        f.rod(m['pad'],(p,q,z+.202),(p,q,z+.221),.039,12)
    f.rod(m['pad'],(2.449,-.432,z+.404),(2.587,-.432,z+.404),.039,12)
    f.rod(m['linen'],(2.470,-.432,z+.404),(2.522,-.432,z+.404),.04,12)

    # Soft return braid on the filter cap, fixed at both lugs. Slack is
    # deliberate so that the bowl can drop free before disconnection.
    f.rod(m['copper'],(x-.055,-.762,z+.37),(x-.055,-.822,z+.37),.028,6)
    f.rod(m['copper'],(x-.641,-.525,z+.086),(x-.641,-.632,z+.086),.029,6)
    path=[]
    for j in range(29):
        t=j/28.
        path.append((x-.055-.586*t,-.798+.198*t-.127*math.sin(t*math.pi),
                     z+.37-.284*t-.183*math.sin(t*math.pi)))
    f.tube(m['braid'],path,.015,10)


def scanner_service(b,f):
    m=b.m
    rng=random.Random(SEED+51)
    # An older cover with flaked returns opposite a fresh folded stainless
    # replacement with a turned-down visor, one washer and slotted adjuster.
    z=WASH_Z+.28
    x,y=1.68,-.437
    b.box('Folded drip lip',(x,y-.198,z+.134),(.325,.073,.015),
          m['nickel'],.005,rot=(.245,0,0))
    b.box('Renewed hood',(x,y,z+.150),(.327,.37,.011),m['nickel'],.005)
    for k in (-1,1):
        for j in (-1,1):
            u=x+k*.101
            v=y+j*.104
            f.rod(m['pad'],(u,v,z+.154),(u,v,z+.161),.023,12)
            f.rod(m['steel'],(u,v,z+.16),(u,v,z+.175),.014,6)
    for j in (-1,1):
        f.block(m['nickel'],(x+j*.156,y-.201,z+.094),(.016,.035,.086))
        f.block(m['patch'],(x+j*.154,y-.178,z+.062),(.021,.064,.023))
    f.block(m['ink'],(x-.017,y-.015,z+.156),(.123,.073,.002))
    f.block(m['patch'],(x-.037,y-.012,z+.158),(.046,.057,.003))
    # Rack adjustments are accessed from below the gauge. Each clamp
    # holds its own reference position. An old setting is still chalked.
    for sign in SIDES:
        a=sign*1.68
        for h in (-.062,.068):
            f.rod(m['steel'],(a+h,y-.09,z-.133),(a+h,y-.221,z-.133),.029,12)
            f.rod(m['alloy'],(a+h,y-.179,z-.133),(a+h,y-.226,z-.133),.041,6)
            f.rod(m['ink'],(a+h,y-.222,z-.133),(a+h,y-.232,z-.133),.015,6)
        f.block(m['steel'],(a,y-.179,z-.133),(.237,.05,.086))
        f.block(m['linen'],(a+.023*sign,y-.206,z-.124),(.017,.005,.039))
        if sign>0:
            continue
        for j in range(9):
            flake(f,m['oxide'] if j%3 else m['alloy'],rng,
                  (a+rng.uniform(-.137,.094),y+rng.uniform(-.16,.10),z+.1468+.0001*j),
                  (1.,rng.uniform(-.23,.32),0),(0.,1.,0),rng.uniform(.021,.061),
                  rng.uniform(.006,.025),8)
    # Brush seals in front of the four air cartridges. Short, staggered
    # pieces to let the housing drain, safely clear of the working tape.
    for j,u in enumerate(BANDS):
        v=-.292
        b.box('Return shroud',(u,v,WASH_Z+.14),(.714,.133,.078),
              m['patch'] if j==1 else m['graphite'],.009)
        f.block(m['rubber'],(u,v+.052,WASH_Z+.185),(.657,.066,.044))
        f.block(m['steel'],(u,v-.033,WASH_Z+.18),(.64,.052,.012))
        for s in SIDES:
            f.rod(m['alloy'],(u+s*.253,v-.032,WASH_Z+.183),
                  (u+s*.253,v-.032,WASH_Z+.204),.019,6)
        for k in range(5):
            f.block(m['rubber'],(u+(k-2)*.128,v+.105,WASH_Z+.178),
                    (.123,rng.uniform(.085,.114),.019))


def access_steps(b,f):
    """A narrow recessed descent on the west wall, clear of the return line.
    A couple of rubbed treads can be seen through the mouth of the hatch.
    """
    m=b.m
    x,y=-W+.458,-1.92
    rng=random.Random(SEED+93)
    height=FLOOR-BED-.43
    for s in SIDES:
        u=y+s*.306
        b.box('Ladder rail',(x,u,FLOOR-.11-height/2),(.079,.052,height),m['patch'],.009)
        for k in range(13):
            z=FLOOR-.26-1.932*k
            f.block(m['graphite'],(x-.178,u,z),(.38,.066,.094))
            f.block(m['steel'],(x+.044,u,z),(.021,.089,.155))
            f.rod(m['pad'],(x+.03,u,z),(x+.076,u,z),.032,6)
        b.box('Step cap',(x,u,FLOOR-.109),(.097,.071,.033),m['pad'],.006)
    for j in range(75):
        z=FLOOR-.208-j*.313
        f.rod(m['steel'] if j>2 else m['patch'],(x,y-.302,z),(x,y+.302,z),.029,12)
        if j>3:
            continue
        for s in SIDES:
            f.rod(m['pad'],(x,y+s*.266,z),(x,y+s*.295,z),.039,12)
        f.block(m['patch'],(x+.009,y,z+.018),(.092,.516,.025))
        for q in range(3):
            f.block(m['pad'],(x-.018+q*.026,y,z+.033),(.012,.51,.01))
        # Metal polished through at the middle, old primer near the weld.
        for k in range(11):
            u=y+rng.uniform(-.211,.154)
            flake(f,m['alloy'] if abs(u-y)<.13 else m['oxide'],rng,
                  (x+.0555+.0001*k,u,z+.017),
                  (0.,1.,.02),(0.,0.,1.),rng.uniform(.023,.079),
                  rng.uniform(.012,.025),9)
    # Smallest details on the near sill. Dark rings left by replaced
    # sockets, plus traces of the earlier primer under the handled edge.
    for a in (-3.91,-3.57,-1.83,.34,2.88,4.19):
        u=a+rng.uniform(-.066,.051)
        for k in range(rng.randint(5,12)):
            v=u+rng.uniform(-.173,.173)
            flake(f,m['oxide'] if k%3 else m['alloy'],rng,
                  (v,-D+.289+rng.uniform(-.03,.015),FLOOR-.0217+.00011*k),
                  (1.,-.034,0.),(0.,1.,0.),rng.uniform(.035,.133),
                  rng.uniform(.009,.034),7)
        if a in (-3.57,.34,4.19):
            f.rod(m['oxide'],(u,-D+.19,FLOOR-.023),(u,-D+.19,FLOOR-.020),.048,14)
            f.rod(m['pad'],(u,-D+.19,FLOOR-.021),(u,-D+.19,FLOOR-.019),.034,14)


def bleed_tie(b,f):
    """A soft cut end at the filter bleed. Movement from the light crossflow
    is confined to the west header. Neither scanner nor ribbon moves.
    """
    m=b.m
    # Lock screw, bleed stub and ferrule. The first 18 mm are clamped.
    origin=Vector((-2.956,-.679,WASH_Z+.553))
    f.rod(m['copper'],origin+Vector((.081,0,0)),origin,.032,12)
    f.rod(m['pad'],origin+Vector((.038,0,0)),origin+Vector((.005,0,0)),.044,6)
    f.rod(m['linen'],origin,origin-Vector((.024,0,0)),.035,12)
    steps=24
    def make(phase=None,gust=0):
        verts=[]
        p=origin.copy()
        for j in range(steps+1):
            t=j/steps
            # Integrate tangent angles, so an end that lifts slips out in X.
            a=.17+t*.37+.066*math.sin(8*t)
            twist=.32*math.sin(t*7)-.28*t
            yaw=-.17-.15*t
            if phase is not None:
                a+=gust*(t**.8)*(.42*math.sin(phase-5*t)+.19*math.sin(phase-10*t))
                yaw+=gust*.21*t*math.sin(phase-5.6*t+.74)
                twist+=gust*.89*t*math.sin(phase-6.1*t+1.3)
            tangent=Vector((-math.cos(a)*math.cos(yaw),math.sin(yaw)*math.cos(a),-math.sin(a)))
            width=Vector((0,math.sin(twist),math.cos(twist)))
            normal=tangent.cross(width).normalized()
            width=normal.cross(tangent)
            if j:
                p+=tangent*(.462/steps)
            for i in range(5):
                h=(i-2)/2.
                wear=(.019,.011,.027,.004,0.)[i] if j==steps else 0.
                v=p+width*(h*.031)+normal*(.003*h*h+.0012*math.sin(i*4+t*11))
                verts.append(v+wear*tangent)
        return verts
    faces=[(q,q+5,q+6,q+1) for j in range(steps) for q in range(5*j,5*j+4)]
    ob=b.mesh('Purge telltale',make(),faces,m['binding'])
    ob.data.materials.append(m['linen'])
    for j,poly in enumerate(ob.data.polygons):
        poly.use_smooth=True
        if j//4 in (2,3,19) or j%4==0:
            poly.material_index=1
    solid=ob.modifiers.new(P+'Woven edge','SOLIDIFY')
    solid.thickness=.0024
    ob.shape_key_add(name=P+'Clamp')
    keys=ob.data.shape_keys
    keys.name=P+'Purge tie flex'
    # Relative modes. Smoothly varying phase and gust envelope stay inside
    # the shot handles, including motion-blur samples on either side.
    for j in range(4):
        key=ob.shape_key_add(name=P+'Billow %02d'%j,from_mix=False)
        for co,p in zip(key.data,make(j*math.pi/2,1.)):
            co.co=p
        for frame in range(-9,227):
            phase=.412*frame+.41*math.sin(frame*.154)+.35*math.sin(frame*.084)
            strength=.76+.18*math.sin(.123*frame)+.055*math.sin(.279*frame)
            key.value=strength*max(0.,math.cos(phase-j*math.pi/2))
            key.keyframe_insert(data_path='value',frame=frame)
    keys.animation_data.action.name=P+'Crossflow at bleed port'


def build():
    c = bpy.data.collections.new('LINE')
    bpy.context.scene.collection.children.link(c)
    ribbon(c)
    b = shared._Build(P, 'Trim well', (0,0,0), shared.SEA_ROT)
    finishes(b)
    for section in (shaft, coaming, splash_tracks, reel, brakes, supports,
                    bearing_caps, girders, studs, chipped_seats, bonding,
                    wash, sensors, diffusers, air_service, scanner_service,
                    access_steps, bleed_tie):
        f = shared._Fittings(b)
        section(b,f)
        # One named static batch per subsystem and material, so handoff
        # artists can locate the fasteners and pipes by function.
        for mat,(v,faces,smooth) in f.groups.items():
            label=section.__name__.replace('_',' ').title()+' / '+mat.name[len(P):]
            obj=b.mesh(label,v,faces,mat)
            obj.data.polygons.foreach_set('use_smooth',smooth)
    base.collect(b.root,c)
