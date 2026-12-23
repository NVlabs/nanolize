"""Houston instrument modules. Build inside the main build.py process.
Millimetres on the face of each module, +u to the right, +v up the plate,
+d toward the operator. Coordinates on the bay survey are always metres.
"""
from math import sin, cos, pi, tau, radians, hypot, atan2
from random import Random
from collections import Counter

import bpy
import base
import shared
import craft

ID = 'KEYSETS'
P = ID + '_'
SEED = 196907201510
MATRIX_SEED, CIRCUIT_SEED, KEYBANK_SEED = 411, 150, 23
SWITCH_SEED, FILE_SEED, FIT_SEED = 471, 417, SEED+37
RAIL_Z = round(1000*base.FACE_TOP)-33
RAMP_Y = -.098
# These are physical assembly counts, irrespective of their mesh sharing.
# The final build summary includes the smaller features inside each mesh.
SCHEDULE = dict(Keyboard=43, Status=43, Matrix=64, Circuits=22, Cassette=15,
                Single=6, Meters=8, Relay=6, Reference=4, Nameplate=19,
                Dial=34, Latch=42, Spares=12, Selector=16, Channel=8,
                Tired=14, Green=7, Pool=11, Missing=6, Cloudy=8, Rubbed=9,
                DarkRelay=4, Skewed=5, Fresh=6, OddAngle=8)

PLATE_ANGLE=radians(14)
PLATE_OFFSET=35.5  # mm from the console face, measured at the wedge centre
# Left-read positions, including under the operator leaning behind CAPCOM.
LEFT_PLATES={'CAPCOM','PAO','NETWORK','GNC','FAO','INCO'}
# Fixed channel selections, not elapsed time.
CHANNEL_ID=('70','27','12','24','31','23','70','08')
# Pairs near the left jamb leave space for the position name and screws.
RAIL_LIGHTS={'FIDO':(9,), 'GUIDO':(1,2,5,14), 'CAP_L':(2,4,5,10),
             'CAP_M':(12,), 'CAPCOM':(0,1,2,10), 'EECOM':(12,),
             'AFLIGHT':(11,), 'FLIGHT':(0,1,12), 'NETWORK':(8,)}

# Ramp cassettes are interchangeable on a nominal 58 mm pitch. Recipes
# count across twenty pitches. Order changes with the task and the chair.
# C circuit keys, K square bank, N numeric pad, V switching, B selector bank,
# A index card, M message presets, J rocker, S blank and F spare cover.
PITCH=58
WIDTHS={'C':6,'K':5,'N':4,'V':5,'B':4,'A':5,'M':6,'J':4,'S':5,'F':6}
LAYOUT = {
    'BOOSTER':'KNCV', 'RETRO':'NKCV', 'FIDO':'KBCV', 'GUIDO':'CKNV',
    'SURGEON':'KCVJ','CAP_L':'KCBV','CAP_M':'CKJV','CAPCOM':'CKNV',
    'EECOM':'NBMC','GNC':'NCVK','TELMU':'KCVB','CONTROL':'CKBV',
    'INCO':'KVCJ','PROCED':'KJCA','AFLIGHT':'NCVK','FLIGHT':'CKBV',
    'FAO':'CKNA','NETWORK':'NKCV','PAO':'CJAV','OPS':'AKNC',
    'MGR':'MCNJ','DIR':'SNCK',
}
AUX_LAYOUTS=('SNFA','MNFJ','AKVK','KNFA',
             'FNJF','KASK','SMNS','ABFS')
# Index of lit keys in the sloping communications rows. Short queues only.
CIRCUIT_KEYS={'RETRO':(8,), 'GUIDO':(1,3,4,21),'FIDO':(7,16),
              'CAP_L':(3,5,6,8,18,19),'CAP_M':(1,2,6,15,20),
              'CAPCOM':(5,6,7,11,16,23),'GNC':(8,),'EECOM':(7,12),
              'INCO':(2,),'AFLIGHT':(5,6),'FLIGHT':(2,4,5,20),'MGR':(4,)}

SIDE_X = 504
CENTRE_Z = 1000
TAPE = {'R1A4','R3B3','R4B3'}
EXTRA_MATRIX = {'R1A8','R2A6','R2B5','R3B1','R3B3','R3B5','R3C2','R4B3'}
FRESH = {'R1A6','R2A6','R2B5','R3B3','R4A3','R4C2'}
# Side-by-side insert map, left then right. M meter, G grille, R chart file,
# P paper feed and . plain access hatch. The three tape positions are narrow.
INSERT_MAP = {
    'R1A4':'M.', 'R1A8':'GM', 'R2A6':'MG', 'R2B5':'MG',
    'R3B1':'G.', 'R3B3':'M.', 'R3B5':'PG', 'R3C2':'RM',
    'R4A1':'.P', 'R4A3':'R.', 'R4B1':'PR', 'R4B3':'.M',
    'R4B6':'M.', 'R4C2':'.R', 'R4C3':'G.',
}
DARK_RELAY = {'R1A8','R2B5','R3B1','R4C3'}
LABELS = {'AFLIGHT':'ASST FLIGHT','PROCED':'PROCEDURES'}
NO_LABEL = {'-', 'CAP_L','CAP_M','DIR'}
MISSING = ('BOOSTER','FIDO','SURGEON','CAP_L','GNC','OPS')
SKEWED = {'CAP_M':-.109,'TELMU':.079,'FAO':-.087,'PAO':.105,'MGR':-.122}
SPLIT={('RETRO',-1), ('FIDO',-1), ('SURGEON',1), ('CAP_L',-1),
       ('CAP_M',1), ('CONTROL',1), ('GNC',1), ('INCO',1),
       ('AFLIGHT',1), ('NETWORK',1), ('MGR',-1), ('OPS',1)}
CLOUDY = ('RETRO','GUIDO','CAPCOM','INCO','AFLIGHT','PROCED','OPS','MGR')
WORN = (5,10,11,17,20,22,31,33,34)
# Plate types fitted to the twelve blank switch positions, trench first.
SPARE_KINDS = (3,2,1,3,4,0,5,1,3,4,2,0)
# The four ways reached first by the left thumb at each of these desks.
# The older resin is polished to a darker surface. Never over a live way.
HANDLED = {
    'GUIDO':(11,17,21,26), 'CAP_M':(21,22,26,27), 'CAPCOM':(20,21,22,25),
    'FLIGHT':(11,12,16,17), 'OPS':(16,21,22,23),
}
SELECTORS = ('RETRO','FIDO','GUIDO','SURGEON','CAP_L','CAP_M','CAPCOM',
             'EECOM','GNC','TELMU','CONTROL','INCO','PROCED','AFLIGHT','FLIGHT','FAO')
CHANNELS = ('RETRO','GUIDO','CAPCOM','EECOM','INCO','AFLIGHT','FLIGHT','NETWORK')
# Eleven pools. Index within 5 x 7 body, read from upper left. F = tired
# amber, G = green replacement, P = an amber that changes with a loop.
# The grouping is a property of the circuit, independent of the gel colour.
# A dark slot is left around each changing channel. More ways are occupied
# at the shared second-row console than next to the vest.
POOLS = {
    ('FIDO',1): '2F 10A 11F 15I',
    ('GUIDO',-1): '0G 1G 4F 5A 10I 13P 15A 16A 20I 22A 23I 27F 30A 32A',
    ('GUIDO',1): '5F 7A 10I 15A 16I 22A 26A 31A',
    ('CAP_L',1): '0A 5F 6I 11A 14I 18A 19A 22S 23A 28I 33A',
    ('CAP_M',-1): '3G 4G 9A 14I 15I 16F 17A 18A 20I 25A 28S 30A 31I',
    ('CAPCOM',-1): '0I 1I 2A 4G 7A 10A 12F 14I 15A 16I 17A 19A 23I 26P 28I 29A 31A 33F',
    ('CAPCOM',1): '2F 6A 7I 13I 14A 16A 19G 21A 26F 27I 28A 32A',
    ('EECOM',1): '6F 7A 11I 16A',
    ('AFLIGHT',-1): '9I 14A 18A 19I',
    ('FLIGHT',-1): '1I 2I 3G 6A 10A 14P 20F 21A 24I 25A 30I',
    ('FLIGHT',1): '10S 15A 19F 27A 28I',
}
PILOTS = {
    'RETRO':(1,10),'SURGEON':(-1,16),'CAP_M':(1,5),'GNC':(-1,7),
    'TELMU':(1,13),'CONTROL':(-1,24),'INCO':(1,9),'PROCED':(1,16),
    'FAO':(-1,3),'NETWORK':(-1,16),'OPS':(1,9),'MGR':(-1,5)
}
# Nominal source strengths in linear scene units. No lamps or MIS.
GLOW = {
    'Amber':('FFAE32',1.73),
    'AmberEdge':('D6661B',.96),
    'GreenEdge':('218560',.75),
    'Ivory':('DEF3F9',1.76),
    'Tired':('CD8038',.72),
    'Green':('63CA94',1.10),
    'Straw':('F3CF8E',.81),
}
DIAL_STOPS=(0,1,-1,2,-2,3,-3,0,.4,2.4,-2.3,-.7,.7,-1.3,3.4,1.3)
CUE = {'GUIDO':8,'FLIGHT':29,'CAPCOM':44}
# One way in the matrix and its repeat at the brow are tied to the same
# circuit. Cool once with the local listen. The transmit key is elsewhere.
REPEAT = {'GUIDO':1,'FLIGHT':0,'CAPCOM':0}
FILAMENT = ((-2,1.8,'FFEDC0'),(0,1.79,'FFEBBD'),(2,.92,'EDAA5D'),
            (5,.70,'B6632E'),(7,.72,'BA6831'))
# Moulded key lenses catch the overhead strip differently from paper inserts.
RESIN = ('Polished','Parchment','CoolGrey','Midnight','Opal','Slate','Dark','Smoked','Honey','Saffron','Knob','Biscuit','Mist','Armor')
LAMP_TABS = (
    ('PRI','SEC','AUX','VHF','UHF','CSM','LM','MON'),
    ('A','B','C','D','E','F','G','H'),
    ('NET','LOOP','MODE','SEL','DATA','CALL','TEST','MON'),
    ('1','2','3','4','5','6','7','8'),
)


def material(key, rgb, rough=.46, metal=0., varied=False, emit=None):
    m=bpy.data.materials.new(P+('EMIT_' if emit else '')+key)
    m.use_nodes=True
    m.diffuse_color=shared._rgba(rgb)
    m.roughness=rough
    m.metallic=metal
    shader=craft.principled(m)
    shader.inputs['Base Color'].default_value=m.diffuse_color
    shader.inputs['Roughness'].default_value=rough
    shader.inputs['Metallic'].default_value=metal
    if varied:
        metalwork=key in ('Silver','Bright')
        craft.vary(m,hue=.009,value=.057 if metalwork else .13,
                   rough=.046 if metalwork else .16,scale=8 if metalwork else 13.,seed=.13)
    if emit:
        m.cycles.emission_sampling='NONE'
        shader.inputs['Emission Color'].default_value=shared._rgba(emit[0])
        shader.inputs['Emission Strength'].default_value=emit[1]
    return m


def materials():
    palette = [
        ('Mint',base.MINT,.46,.12,True),
        ('Panel','A9B1A6',.48,.14,True),
        ('New','BDCBC9',.355,.17,True),
        ('Old','919889',.5,.14,True),
        ('Rim','6D7974',.44,.30),
        ('Louvre','A3AEA5',.55,.23,True),
        ('Seal','363A36',.52),
        ('Carbon',shared.CARBON,.33),
        ('Phenolic','15191C',.63),
        ('OldLaminate','303631',.54),
        ('Bone','D3CCB2',.58),
        ('Chalk','9DA9A8',.55),
        ('Hole','101417',.65),
        ('Silver',shared.DURAL,.327,.57,True),
        ('Bright','E9E5DA',.23,.55,True),
        ('Alloy','D8D8CD',.29,.32),
        ('Buffed','D8DBD6',.16,.48),
        ('DullChrome','A7B0AB',.405,.48),
        ('Nickel','8D958F',.34,.58),
        ('Knob','252629',.34,.08),
        ('Biscuit','D1C6AB',.35,.05),
        ('Paper',shared.PORCELAIN,.7),
        ('Card','CBBF99',.7),
        ('Index','CFD4C8',.49),
        ('Ink','33342F',.59),
        ('Slate','3E5053',.31),
        ('Dark','4E524E',.33,.14),
        ('Smoked','626863',.35),
        ('Opal','A3A796',.33),
        ('Honey','AF9568',.29),
        ('Saffron','B3A079',.37),
        ('Armor','814739',.29),
        ('Stripe','AC6552',.31),
        ('Mist','E8DBB3',.64),
        ('Polished','38474A',.218,.08),
        ('Parchment','D0C29F',.37),
        ('CoolGrey','99A6AC',.315,.03),
        ('Midnight','304A58',.37),
        ('Bond','BF975F',.58),
        ('Tape','D6BA81',.67),
        ('Crepe','C9C1A1',.78),
        ('Manila','D7C48F',.71),
        ('Foolscap','DADBC7',.72),
        ('Pencil','40464B',.76),
        ('BlueInk','253947',.68),
        ('Cloth','BBA975',.56),
        ('Bottle','596F69',.41,.12),
        ('Gum','A59E81',.67,.05),
        ('CleanPatch','9CA69A',.39,.11),
        ('Ceramic','E1DDCB',.28,.07),
        ('Zinc','ABB2AB',.32,.39),
        ('OldPlastic','A58351',.38),
        ('Pointer','403D32',.4),
        ('Brass','A79574',.34,.62),
        ('Red','793E35',.49),
        ('Scale','D6CBB2',.37,.03),
        ('OldScale','CBB385',.4,.06),
        ('ShadowScale','394442',.36,.04),
        ('GreyScale','98A499',.38,.06),
        ('DialTick','F1E4C9',.51),
        ('MeterStop','9F412B',.44),
        ('ScaleInk','202522',.5),
        ('Lens','273133',.19,.12),
    ]
    m={p[0]:material(*p) for p in palette}
    # Matte engraved stock under the grazing strip. A glossy black face
    # washes a stripe across the top of the letters in the FLIGHT position.
    for key in ('Phenolic','OldLaminate'):
        craft.principled(m[key]).inputs['Specular IOR Level'].default_value=.13
    for key,pair in GLOW.items():
        m[key]=material(key,'948561' if not key.startswith('Green') else '5A7556',.32,emit=pair)
    for role in CUE:
        key='Loop_'+role
        m[key]=material(key,'816749',.29,emit=(FILAMENT[0][2],FILAMENT[0][1]))
    m['Glass']=crystal()
    m['Shield']=crystal(shield=True)
    lamp_film(m)
    for role,frame in CUE.items():
        key='Loop_'+role
        tree=m[key].node_tree
        wattage=craft.principled(m[key]).inputs['Emission Strength']
        tint=tree.nodes[P+'Filament'].inputs[0]
        sid=base.shot_id()
        # Fade in linear light. Both properties are keyed ahead of the look's
        # colour adjustment, so an overall trim never loses the cooling curve.
        for off,strength,tone in FILAMENT:
            if sid=='S1' and off!=FILAMENT[0][0]:
                continue
            wattage.default_value=strength
            tint.default_value=shared._rgba(tone)[:3]
            if sid=='S2':
                for sock in (wattage,tint):
                    sock.keyframe_insert('default_value',frame=frame+off)
        if sid=='S2':
            tree.animation_data.action.name=P+key
    return m


# Printed inserts. At gallery distance these reduce to short, softened marks.
# Rasterise Bfont once. No external font, files, transparency or text objects
# per pushbutton. R ink, G transmitted light, B gloss lost near the rim.
NUMBERS=('7','8','9','A','B','4','5','6','C','D','1','2','3','E','F','0','CLR','','R','SET')
CIRCUITS=('PRI','SEC','LM','CSM','VHF','UHF','AUX','MON',
          '1','2','3','4','5','6','7','8',
          'A','B','C','D','E','F','G','H',
          'RETRO','FIDO','GUIDO','GNC','TELMU','PAO','FAO','INCO')
INDEX_WORDS=('','A','B','C','D','E','F','G','H','MON','VOL','LOOP','TEST',
             'DIM','BRT','MAIN','AUX','LOW','HIGH','RESET','SEL','DATA',
             'REC','CALL','PRI','SEC','MODE','NET','CSM','LM','VHF','UHF','SPARE')
WORDS=tuple(dict.fromkeys(INDEX_WORDS+NUMBERS+CIRCUITS+tuple(str(i) for i in range(10,36))))
TILE=96
GRID=int((len(WORDS)-1)**.5)+1


def letter_mask(face,word):
    import numpy as np
    # Rasterise the triangulated built-in outline at double resolution.
    font=face.data
    font.body=word
    me=face.to_mesh()
    ink=np.zeros((2*TILE,2*TILE),dtype=np.float32)
    vv=np.asarray([v.co[:2] for v in me.vertices])
    if len(vv):
        lo,hi=vv.min(axis=0),vv.max(axis=0)
        vv-=.5*(lo+hi)
        vv*=2*TILE*min(.63/(hi[0]-lo[0]),(.32 if len(word)==1 else .226)/(hi[1]-lo[1]))
        vv+=TILE
        for tri in me.loop_triangles:
            pts=vv[list(tri.vertices)]
            u,v=np.floor(pts.min(axis=0)).astype(int)
            x,y=np.ceil(pts.max(axis=0)).astype(int)
            v0,v1,v2=pts
            # Cross products relative to all three boundary edges.
            yy,xx=np.ogrid[v:y,u:x]
            edges=[(xx+.5-a[0])*(b[1]-a[1])-(yy+.5-a[1])*(b[0]-a[0])
                   for a,b in ((v0,v1),(v1,v2),(v2,v0))]
            inside=(np.minimum.reduce(edges)>=0)|(np.maximum.reduce(edges)<=0)
            ink[v:y,u:x][inside]=1.
    face.to_mesh_clear()
    return ink.reshape(TILE,2,TILE,2).mean(axis=(1,3))


def lamp_film(palette):
    import numpy as np
    font=bpy.data.curves.new(P+'Master','FONT')
    font.resolution_u=3
    font.align_x=font.align_y='CENTER'
    font.space_character=1.06
    font.offset=.011
    face=bpy.data.objects.new(P+'Master',font)
    page=np.zeros((TILE*GRID,TILE*GRID,4),'f')
    page[:,:,1]=1.
    page[:,:,3]=1.
    x,y=np.meshgrid(np.linspace(-1,1,TILE),np.linspace(-1,1,TILE))
    # The moulded border is duller than the centre. Single warm filament.
    d=(x*x+.78*(y+.08)**2)
    rim=np.clip(d,0,1)
    # Light comes through the milky face inside the darker crimp. Keep a
    # filament-sized core and attenuate it towards the skirt. Print, light
    # falloff and coat normal share the same transfer, even at a distance.
    window=np.clip((.96-np.maximum(abs(x),abs(y)))*6.,0.,1.)
    diffuser=(.64+.36*np.exp(-2.8*d))*(.38+.62*window)
    for n,word in enumerate(WORDS):
        if not n:
            continue
        r,c=divmod(n,GRID)
        ink=letter_mask(face,word)
        cell=page[TILE*r:TILE*(r+1),TILE*c:TILE*(c+1)]
        cell[:,:,0]=.84*ink
        cell[:,:,1]=diffuser*(1-.67*ink)
        cell[:,:,2]=rim*.85
    bpy.data.objects.remove(face)
    bpy.data.curves.remove(font)
    film=bpy.data.images.new(P+'SwitchTransfers',width=TILE*GRID,height=TILE*GRID,alpha=False)
    film.colorspace_settings.name='Non-Color'
    film.pixels.foreach_set(page.ravel())
    film.update()
    film.pack()
    on=RESIN+('Card','Index','Manila','Foolscap')
    for k,m in palette.items():
        if k not in on and not m.name.startswith(P+'EMIT_'):
            continue
        nt=m.node_tree
        p=craft.principled(m)
        N,L=nt.nodes.new,nt.links.new
        sheet=N('ShaderNodeTexImage')
        sheet.location=(-980,180)
        sheet.image=film
        mask=N('ShaderNodeSeparateColor')
        mask.location=(-680,180)
        L(sheet.outputs['Color'],mask.inputs[0])
        mix=N('ShaderNodeMixRGB')
        mix.location=(-350,380)
        mix.inputs[1].default_value=m.diffuse_color
        mix.inputs[2].default_value=shared._rgba('D0C8B8' if k in ('Slate','Dark','Smoked','Knob','Armor','Polished','Midnight') else '2B2C27')
        L(mask.outputs[0],mix.inputs[0])
        L(mix.outputs[0],p.inputs['Base Color'])
        rough=N('ShaderNodeMath')
        rough.operation='MULTIPLY_ADD'
        rough.location=(-350,50)
        rough.inputs[1].default_value=.11
        rough.inputs[2].default_value=m.roughness
        L(mask.outputs[2],rough.inputs[0])
        L(rough.outputs[0],p.inputs['Roughness'])
        if k not in ('Card','Index','Manila','Foolscap'):
            # Faint rounded reflection on a moulded surface. The matting on
            # opal replacements is in the plastic itself. Print stays internal.
            p.inputs['Coat Weight'].default_value=.21 if k in ('Mist','Knob') else .6
            p.inputs['Coat IOR'].default_value=1.49
            p.inputs['Coat Roughness'].default_value=.36 if k=='Mist' else (.095 if k=='Polished' else .17)
            bump=N('ShaderNodeBump')
            bump.location=(-350,-415)
            bump.invert=True
            bump.inputs['Strength'].default_value=.8
            bump.inputs['Distance'].default_value=.00128
            L(mask.outputs[2],bump.inputs['Height'])
            L(bump.outputs[0],p.inputs['Coat Normal'])
        if m.name.startswith(P+'EMIT_'):
            dye=N('ShaderNodeVectorMath')
            dye.operation='SCALE'
            dye.name=P+'Filament'
            dye.location=(-350,-170)
            dye.inputs[0].default_value=p.inputs['Emission Color'].default_value[:3]
            L(mask.outputs[1],dye.inputs['Scale'])
            L(dye.outputs['Vector'],p.inputs['Emission Color'])


class Panel:
    """Small parts fused per cassette. Dimensions are millimetres."""
    def __init__(self):
        self.count=Counter()
        self.v=[]
        self.f=[]
        self.i=[]
        self.normals=[]
        self.printed={}
        self.materials=[]

    def face(self,indices,m,smooth=False):
        self.normals.append(smooth)
        self.f.append(indices)
        if m not in self.materials:
            self.materials.append(m)
        self.i.append(self.materials.index(m))

    def loft(self,loops,m,side=None,lip=None,*,seated=False):
        # Small parts bedded flush against solid metal have no buried back
        # cap. Leave the backs in place on bridges, overhangs and loose parts.
        old=None
        for k,loop in enumerate(loops):
            idx=list(range(len(self.v),len(self.v)+len(loop)))
            self.v.extend((x*.001,y*.001,z*.001) for x,y,z in loop)
            if not k:
                if not seated:
                    self.face(idx[::-1],side or m)
            else:
                for j in range(len(idx)):
                    self.face((old[j-1],old[j],idx[j],idx[j-1]),
                              (lip or m) if k>1 else (side or m))
            old=idx
        self.face(old,m)

    def box(self,x,y,w,h,b,t,m,bevel=0,side=None,lip=None,angle=0,*,seated=False):
        def section(z,r=0):
            a=w/2-r
            c=h/2-r
            cs,sn=cos(angle),sin(angle)
            return [(x+u*cs-v*sn,y+v*cs+u*sn,z) for u,v in ((-a,-c),(a,-c),(a,c),(-a,c))]
        if m in GLOW or m.startswith('Loop'):
            self.count['Powered']+=1
            self.count[m]+=1
        loops=[section(b)]
        if bevel:
            loops.append(section(t-bevel))
        loops.append(section(t,bevel))
        self.loft(loops,m,side,lip,seated=seated)

    def disk(self,x,y,r,b,t,m,n=12,bevel=0,side=None,*,seated=True):
        def section(z,rad):
            return [(x+rad*cos(i*tau/n),y+rad*sin(i*tau/n),z) for i in range(n)]
        loops=[section(b,r)]
        if bevel:
            loops.append(section(t-bevel,r))
        loops.append(section(t,r-bevel))
        self.loft(loops,m,side,seated=seated)

    def mark(self,x,y,w,h,d,m,angle=0):
        # Film of paint, screen printing or a legend inside a lens.
        start=len(self.v)
        cs,sn=cos(angle),sin(angle)
        for u,v in ((-w,-h),(w,-h),(w,h),(-w,h)):
            self.v.append(((x+(u*cs-v*sn)*.5)*.001,(y+(v*cs+u*sn)*.5)*.001,d*.001))
        self.face((start,start+1,start+2,start+3),m)

    def print_last(self,word,larger=False):
        if word:
            self.printed[len(self.f)-1]=WORDS.index(word),larger

    def mesh(self,name,palette):
        data=bpy.data.meshes.new(P+name)
        data.from_pydata(self.v,[],self.f)
        for m in self.materials:
            data.materials.append(palette[m])
        data.polygons.foreach_set('material_index',self.i)
        data.polygons.foreach_set('use_smooth',self.normals)
        data.update()
        # Pin every unprinted surface on a printed substrate to the
        # neutral centre of tile 0, including meshes with no letters.
        if self.printed or any(k in RESIN+('Card','Index','Manila','Foolscap') for k in self.materials):
            import numpy as np
            uv=data.uv_layers.new(name=P+'Glyphs',do_init=False)
            coords=np.full((len(data.loops),2),(.5/GRID),dtype='f')
            for index,(n,larger) in self.printed.items():
                start=data.polygons[index].loop_start
                v,u=divmod(n,GRID)
                margin=.245 if larger else .055
                coords[start:start+4]=(((u+.055)/GRID,(v+margin)/GRID),
                                       ((u+.945)/GRID,(v+margin)/GRID),
                                       ((u+.945)/GRID,(v+1-margin)/GRID),
                                       ((u+.055)/GRID,(v+1-margin)/GRID))
            uv.data.foreach_set('uv',coords.ravel())
        return data


class Rack:
    def __init__(self):
        self.collection=bpy.data.collections.new(ID)
        bpy.context.scene.collection.children.link(self.collection)
        self.palette=materials()
        self.meshes={}
        self.breakdown={}
        self.num=Counter()
        self.rng=Random(SEED)
        self.fitting=Random(FIT_SEED)

    def place(self,b,name,maker,args=(),x=0,z=CENTRE_Z,deck=False,side=''):
        # The sloping panel is measured along the incline about its midline.
        key=(name,tuple(args))
        if key not in self.meshes:
            geom=Panel()
            maker(geom,*args)
            self.breakdown[key]=geom.count
            self.meshes[key]=geom.mesh(name+'_%03d'%len(self.meshes),self.palette)
        obj=bpy.data.objects.new(P+name+'_'+b.id+side,self.meshes[key])
        self.collection.objects.link(obj)
        obj.location=(base.slope(b,x*.001,RAMP_Y) if deck
                      else base.local(b,x*.001,0,z*.001))
        obj.rotation_euler[0]=base.RAMP if deck else pi/2
        # Factory pitch stays fixed. Independent webs of screws permit a
        # millimetre or so of take-up on a swapped cassette.
        if (deck and name!='Keyboard') or name in ('Spares','Relay','Meters','Access','Reference'):
            from mathutils import Quaternion
            u=self.fitting
            obj.location.x+=u.uniform(-.00044,.00044)
            t=u.uniform(-.31,.31)
            obj.rotation_euler=(obj.rotation_euler.to_quaternion() @
                                Quaternion((0,0,1),radians(t))).to_euler()
        self.num[name]+=1
        self.num.update(self.breakdown[key])
        return obj


def wipe(g,x,v,d,r,arc,angle,width,m):
    """Discontinuous scuffs where a fastener turned through the finish."""
    n=10
    for j in range(n+1):
        t=float(j)/n
        a=angle+t*arc
        mid=r+.21*sin(j*1.9)
        half=width*.5*(.1+sin(pi*t)**.64)*(.77+.23*cos(j*3))
        for q in (mid-half,mid+half):
            g.v.append(((x+q*cos(a))*.001,(v+q*sin(a))*.001,d*.001))
        i=len(g.v)-4
        if j:
            g.face((i,i+1,i+3,i+2),m)


# A shift's worth of circuit assignments on masking tape and relief strips.
# Stroke coordinates in a 7 x 10 lettering guide. Random pen pressure and
# baseline changes come from the local seed, not from the build order.
_CAPS={
    'A':('003970','1464'),
    'C':('69591401005072',),
    'E':('69090070','0555'), 'F':('690900','0555'),
    'H':('0900','7960','0565'), 'I':('0969','3930','0060'),
    'L':('190070',), 'M':('0009336970',), 'N':('00097079',),
    'O':('6929070320507369',), 'P':('000959786414',),
    'R':('000959786414','3470'), 'S':('794909062564715000',),
    'T':('0979','3920'), 'U':('090220607279',),
    'V':('093079',), 'X':('0970','7900'),
}


def reposition(g,start,x,y,angle):
    a,b=cos(angle),sin(angle)
    for j in range(start,len(g.v)):
        u,v,d=g.v[j]
        g.v[j]=(u*a-v*b+.001*x,v*a+u*b+.001*y,d)


def shift_label(g,x,y,d,word,w,angle,colour):
    """A self-adhesive label. Draw from the mounting plane outwards."""
    rng=Random((sum(ord(c) for c in word)+w)*41+angle)
    start=len(g.v)
    if colour=='Midnight':
        g.count['Embossed']+=1
        g.box(0,0,w,26,d-.06,d+1.24,colour,.49,'Dark','Nickel',seated=True)
        g.print_last(word,True)
        for side in (-1,1):
            g.mark(w*.449*side,0,1.45,23,d+1.41,'Rim')
    else:
        g.count['Masking']+=1
        # Torn ends with a slight skew to the tear, burnished against steel.
        ends=[]
        for sign in (1,-1):
            edge=rng.uniform(-2,3)
            for j in range(8):
                ends.append((sign*(w*.5+rng.uniform(-2.2,2.2)+j*edge/7),
                             sign*(j-3.5)*4))
        g.loft([[(u,v,d+dz) for u,v in ends] for dz in (-.07,.46)],colour,'Cloth')
        if angle<0:
            g.mark(w*.34,0,3.1,26,d+.59,'Cloth',-.025)
        ink='BlueInk' if rng.random()<.68 else 'Pencil'
        pitch=min(w*.72/len(word),20)
        for i,ch in enumerate(word):
            left=pitch*(i-.5*(len(word)-1))-.35*pitch
            rise=rng.uniform(-1.65,.95)
            scale=rng.uniform(1.54,1.94)
            for stroke in _CAPS[ch]:
                last=None
                for n in range(0,len(stroke),2):
                    u,v=int(stroke[n]),int(stroke[n+1])
                    pt=(left+(u+.12*v)*pitch*.091+rng.uniform(-.52,.52),
                        rise+(v-4.5)*scale+rng.uniform(-.36,.36))
                    if last:
                        dx,dy=pt[0]-last[0],pt[1]-last[1]
                        g.mark(.5*(pt[0]+last[0]),.5*(pt[1]+last[1]),hypot(dx,dy)+1.76,
                               rng.uniform(2.22,3.08),d+.72,ink,atan2(dy,dx))
                    last=pt
    reposition(g,start,x,y,radians(angle))


def channel_card(g,x,y,d,k):
    """A typed channel strip held at the upper corners with cloth tape.
    The bottom of the sheet pulls away from the steel at an old fold.
    """
    start=len(g.v)
    g.count['ChannelCard']+=1
    w,h,a,stock=((111,126,-5,'Manila'),(143,192,4,'Card'),(128,162,-3,'Foolscap'))[k]
    # Crease below the last printed rule. Keep the small type against paper.
    t=d+.42
    half=w/2
    bottom=-h/2
    fold=bottom+21
    top=h/2
    g.box(0,(top+fold)/2,w,top-fold,d-.05,t,stock)
    cols=[-half, -half+9, .08*half, half-15, half]
    roll=(3.2,5.1,7.6)[k]
    old=None
    for j,xx in enumerate(cols):
        curl=(2.2,1.55,.89,1.,1.16)[j]
        f=len(g.v)
        edge=bottom+((5 if k==0 else 3) if j==0 else 0)
        for v,dist in ((fold,t),(bottom+8,t+roll*curl*.33),(edge,t+roll*curl)):
            for depth in (dist-.44,dist):
                g.v.append((xx*.001,v*.001,depth*.001))
        if old is not None:
            for m in (0,2):
                g.face((old+m+1,old+m+3,f+m+3,f+m+1),stock,True)
                g.face((old+m,f+m, f+m+2,old+m+2),stock,True)
            g.face((old+4,f+4,f+5,old+5),'Cloth')
        if j in (0,4):
            for m in (0,2):
                g.face((f+m,f+m+1,f+m+3,f+m+2),'Cloth')
        old=f
    g.mark(0,top-19,.70*w,24,t+.1,stock)
    g.print_last(('MON','LOOP','NET')[k],True)
    g.mark(0,top-33,.89*w,3.2,t+.14,'BlueInk')
    g.mark(w*.065,(fold+top-39)*.5,1.65,top-39-fold,t+.14,'Rim')
    step=(h-61)/(4+k)
    for j in range(4+k):
        v=top-37-(j+.5)*step
        for side in (-1,1):
            text=('PRI','SEC','LM','CSM','VHF','UHF')[(j+k)%6] if side<0 else str(11+4*k+j)
            g.mark(w*(.266 if side>0 else -.21),v,w*(.26 if side>0 else .48),step*.92,t+.12,stock)
            g.print_last(text,True)
        g.mark(0,v-.5*step,.88*w,1.4,t+.23,'Rim')
    for side in (-1,1):
        g.box(side*w*.336,top,21,34,d-.04,t+.34,'Tape' if k!=1 else 'Cloth',
              .12,angle=(side*.16-.07)*(k-1.3))
    reposition(g,start,x,y,radians(a))


def inspection_tag(g,x,y,d,angle,stock='Card'):
    """A paper service label with a double rule over a previous tag."""
    g.box(x,y,100,39,d-.03,d+.42,stock,.16,angle=angle)
    for row in (-8,4,7):
        g.mark(x-row*sin(angle),y+row*cos(angle),88,1.6,d+.62,'Rim',angle)
    g.mark(x+29*cos(angle),y+29*sin(angle),1.6,32,d+.64,'Rim',angle)
    # A corner of the old backing shows below the new patch.
    g.mark(x-5,y-4,98,37,d+.11,'Old',angle+.057)
    g.count['ServiceTag']+=1


def blank(g,kind):
    # Dark gasket last visible under the machine enamel.
    g.box(0,0,176,301,0,2,'Seal',.7,seated=True)
    g.box(0,0,173,298,2,6,kind,1.5,'Rim',seated=True)
    for u in (-77,77):
        for v in (-138,138):
            machine_screw(g,u,v,6,u*.31+v*.045)


def scallop(g,x,y,r,d,n,cap,rim):
    def section(z,q):
        return [(x+cos(j*tau/n)*(q-(j%2)*1.6),
                 y+sin(j*tau/n)*(q-(j%2)*1.6),z) for j in range(n)]
    g.loft([section(d,r),section(d+13,r),section(d+15,r-2)],cap,rim,seated=True)


def rotary(g,angle):
    g.count["Selector"]+=1
    x,y=-29,102
    # An ivory skirt with rubbed detents. Two replacement grips are dark.
    dark=.35<angle<.55 or -1.17<angle<-.95
    cap='Knob' if dark else 'Biscuit'
    wipe(g,x,y,6.19,40,1.04,-angle-.67,4.2,'Rim')
    g.disk(x,y,39,6,10,'Nickel',28,1,'Rim')
    g.disk(x,y,36,10,14,'Parchment',32,1.5,'Old')
    for j in range(-5,6):
        a=j*.46
        g.mark(x+29*sin(a),y+29*cos(a),3.4 if j%3 else 5,8.8,14.2,'Ink',-a)
    g.disk(x,y,23,14,17,'Nickel',20,.7)
    scallop(g,x,y,20.5,16,28,cap,'Carbon' if dark else 'OldPlastic')
    # Raised pointer across the finger grip, index line at one end.
    g.box(x,y,15,48,28,40,cap,2.7,'Rim' if dark else 'OldPlastic',cap,angle)
    g.mark(x-7*sin(angle),y+7*cos(angle),5,24,40.2,'Paper' if dark else 'Pointer',angle)
    g.mark(x+14*sin(angle),y-14*cos(angle),8,3,40.2,'Dark' if dark else 'Mist',angle)


def small_dial(g,x,y,angle):
    g.count["Dial"]+=1
    wipe(g,x,y,6.11,20,1.45,3.44,.9,'Rim')
    g.disk(x,y,19,5.9,9,'Rim',16,1)
    g.disk(x,y,14,9,12,'Dark',14,1,'Nickel')
    scallop(g,x,y,13,12,20,'Knob','Carbon')
    g.mark(x-5*sin(angle),y+5*cos(angle),4.8,13,27.2,'Paper',angle)
    for j in range(-2,3):
        a=.83*j
        g.mark(x+21*sin(a),y+21*cos(a),1.6,3.9,6.2,'Ink',-a)


def gel(g,x,y,m,depth,k,word='',old=False,band='',opal=False):
    # Individual pressed socket, clear bevel, tinted slip and printed colour
    # code. Only the diffusing faces of fed indicators carry an emitter.
    lip='Silver' if k%2 else 'Nickel'
    if m=='Mist':
        lip='OldPlastic'
    elif m=='Polished':
        lip='DullChrome'
    g.box(x,y,28.5,25.5,9,14.9,'Carbon',1.5,'Rim',lip,seated=True)
    depth+=2.97
    dark=m not in GLOW and not m.startswith('Loop')
    if dark:
        # Recessed stop on a regularly latched key. A longer, matte return
        # catches a line of light on the eight oxidised opal lenses.
        if m=='Polished':
            depth-=1.55
        rolled='Rim' if old else ('CoolGrey' if k%3 else 'Old')
        if m in ('Mist','Polished'):
            rolled='Parchment' if m=='Mist' else 'Dark'
        g.box(x,y,25.5,22.7,14.9,depth,m,1.57,'Smoked',rolled,seated=True)
        g.print_last(word)
        if band:
            g.mark(x,y-7.1,22.4,4.6,depth+.21,band)
        elif m=='Polished':
            g.count['Thumb']+=1
            wipe(g,x,y+3,depth+.22,9,1.6,4.02,1.7,'Rim')
        elif m=='Mist':
            g.mark(x-1,y-5.7,14,4.4,depth+.14,'Biscuit',.057)
        elif k%4!=2:
            code=('Armor','Rim','Index','Slate','Honey','Rim','Nickel')[k%7]
            g.mark(x,y-7.1,22,3.9,depth+.21,code)
    else:
        # Low saturation at the centre, deep colour in the moulded edge.
        edge={'Amber':'AmberEdge','Ivory':'Biscuit','Green':'GreenEdge'}.get(m,'Honey')
        if (k%3 and not opal) or m=='Tired':
            edge='Honey' if m not in ('Green','Ivory') else 'Smoked'
        bevel=1.45 if opal else 2.1
        g.box(x,y,25.7,22.8,14.9,depth,m,bevel,'Honey' if m!='Green' else 'Slate',edge,seated=True)
        g.print_last(word)


def tab(g,kind,angle):
    if angle:
        g.count['Skewed']+=1
    if not kind:
        g.count['Missing']+=1
    # A paper ticket slipped into a shallow folded channel. Open channels
    # retain bits of the narrow strip of tan adhesive at either end.
    g.box(-26,102,91,44,6,10,'Rim',1,'Old')
    g.mark(-26,102,84,36,10.16,'Seal' if kind else 'Hole')
    if kind:
        stock='Mist' if angle and angle>0 else kind
        g.box(-25 if angle else -26,102,78,25,10.14,10.75,stock,.14,angle=angle)
        g.print_last('MODE' if kind=='Index' else 'SEL')
    else:
        g.mark(-55,103,11,24,10.27,'Bond',-.087)
        g.mark(10,99,6,14,10.27,'Old',.13)
    for y in (85,119):
        g.box(-26,y,89,5.8,11,14.6,'Alloy',.95,'Nickel')
        for end in (-68,16):
            g.box(end,y,4.5,5.7,10,11.4,'Nickel',.65)


def lens_field(g,role,side,k):
    # Standard selector keyset, split insert, or a high double bank where
    # there is no dial above. The open pale strips are legends under rails.
    if (role=='-' and k%3) or (side>0 and role in ('BOOSTER','DIR','PAO','MGR')):
        for v in (-73.5,73.5):
            g.box(0,v,151,141,5.9,9,'Rim',.85,'Nickel',seated=True)
        g.box(0,0,149,5.6,6,12,'Silver',1)
        return [130.5-j*28.5-(4.5 if j>=5 else 0) for j in range(10)]
    if (role,side) in SPLIT:
        g.box(0,20,152,62,6,9,'Seal',1.2,'Rim','Silver',seated=True)
        g.box(0,-87,152,113,6,9,'Seal',1.2,'Rim','Silver',seated=True)
        g.box(0,-21,149,14,6,10,'Nickel',1)
        g.mark(0,-21,142,10,10.2,'Index' if k%2 else 'Card')
        return [34,6,-46,-73,-100,-127]
    g.box(0,-46,153,195,5.8,9,'Seal',1.2,'Rim','Silver',seated=True)
    return [35-j*27 for j in range(7)]


def matrix(g,variant,role,side):
    r=Random(MATRIX_SEED+variant*13+side*731)
    blank(g,('Panel','Old','New','Panel','Mint')[variant%5])
    field=lens_field(g,role,side,variant)
    for x in (-81,81):
        for y in (-86,31):
            machine_screw(g,x,y,6,r.uniform(-pi,pi))
    state={int(v[:-1]):v[-1] for v in POOLS.get((role,side),'').split()}
    if role in PILOTS and PILOTS[role][0]==side:
        state[PILOTS[role][1]]='S'
    # Banks were serviced as units, then individual lenses got changed.
    # Distinct batches and switch functions, with restrained exceptions.
    if (role,side) in POOLS:
        g.count["Pool"]+=1
    family=(
        'OOOSO', 'OOHOO', 'OSOSS', 'DSSDD','HOSOH',
        'SSOSS', 'SDDDD','OOHHO','SSSSS','DDDSD','OSHSO','OOOOO')
    k=(variant*5+side*3+1)%len(family)
    base_row=family[k]
    if (role,side) in POOLS:
        base_row=('DSSDD','SDDSD','SSDDS','DDDDS')[variant%4]
    if role=='-':
        base_row=('SDDSD','ODSDO','SSOOS','DDDDD')[variant%4]
    for j in range(len(field)*5):
        u,v=j%5,j//5
        x=(u-2)*29.65
        y=field[v]
        stock={'O':'Opal','S':'Smoked','D':'Slate','H':'Honey'}[base_row[u]]
        if r.random()<.13:
            stock=r.choice(('Opal','Smoked','Saffron','Dark'))
        m={'F':'Tired','G':'Green','A':'Amber','I':'Ivory','P':'Loop_'+role,'S':'Straw'}.get(state.get(j),stock)
        if role in CLOUDY and side==-1 and j==len(field)*5-5:
            g.count['Cloudy']+=1
            m='Mist'
        # Factory coding by circuit. The bright slip is a backing under
        # the lens, whereas a strip across its foot marks a grouped circuit.
        if j not in state and m!='Mist':
            if side<0 and j in HANDLED.get(role,()):
                m='Polished'
            elif variant in (1,4,7) and u<2 and v in (2,3,4):
                m=('Honey','CoolGrey','Parchment')[variant//3]
            elif variant in (2,5,8) and v in (1,2) and (u+side)%3:
                m='Midnight'
            elif variant==0 and u in (1,3) and v>2:
                m='Honey' if v!=4 else 'Smoked'
        if len(field)==10:
            word=str(j%25+1)
        elif role in ('CAPCOM','CAP_L','CAP_M','INCO','NETWORK','SURGEON') and j<10:
            word=('LM','CSM','VHF','UHF','MON','PRI','SEC','MAIN','AUX','LOOP')[j]
        elif j<5 and role in ('FLIGHT','AFLIGHT','GUIDO','FIDO','PROCED','MGR'):
            word=('PRI','SEC','DATA','NET','MON')[j]
        else:
            word=str(j+1)
        band=''
        if len(field)==10 and variant%2 and v not in (2,7):
            band='Stripe'
        elif variant in (0,3,6) and (v==1 or (u==1 and v in (2,3))):
            band='Armor' if side>0 else 'CoolGrey'
        if m in ('Polished','Mist'):
            band=''
        gel(g,x+r.uniform(-.38,.38),y,m,17+r.uniform(-.83,.83),k+(v//2 if k%3 else u//2),
            word,(role,side) in POOLS,band,role in ('CAPCOM','CAP_M','CAP_L'))
    if len(field)==10:
        return
    # Narrow bookkeeping key above the lens stack.
    for j in range(5):
        g.mark(29.55*(j-2),57.5,27,8.5,6.25,
               ('Slate','Index','Honey','Rim','Armor')[(j+k)%5])
    if role in SELECTORS and side==1:
        pos=DIAL_STOPS[SELECTORS.index(role)]
        if pos!=round(pos):
            g.count['OddAngle']+=1
        rotary(g,pos*.46)
    elif role in CHANNELS and side==-1:
        channel(g)
    else:
        kind='Card' if variant%3 else 'Index'
        if role in MISSING and side<0:
            kind=None
        tab(g,kind,SKEWED.get(role,0) if side<0 else 0)
    if (role in SELECTORS and side==1) or (side==-1 and role not in ('-','BOOSTER','PAO','DIR','OPS')):
        small_dial(g,47,91,r.uniform(-2.3,2.3))
        g.disk(47,127,9,6,8.5,'Silver',12,.8)
        g.disk(47,127,7,8.5,14,'Armor' if variant%2 else 'Dark',12,2,'Rim')
    else:
        g.box(47,100,36,68,6,9,'Seal',1)
        for y in (85,115):
            gel(g,47,y,('Opal','Slate','Smoked')[(k+y//30)%3],16,k)


def ghost(g,x,y,d,w,a):
    """Witness of a peeled-off paper strip. An edge still holds adhesive."""
    start=len(g.v)
    g.count['LiftedTape']+=1
    g.mark(0,0,w,32,d+.09,'CleanPatch')
    for u,z,q,h in ((-.32,15,.32,3.2),(-.49,3,.035,27),(.43,5,.09,19),
                     (.21,-14,.52,3.8),(-.28,-15,.11,2)):
        g.mark(u*w,z,q*w,h,d+.23,'Gum',u*.09)
    g.mark(.43*w,9,w*.051,8,d+.39,'Tape',-.19)
    reposition(g,start,x,y,radians(a))


def unassigned(g,tone,k):
    """Removable blank with plugged service ports or a cover catch."""
    blank(g,tone)
    if k==0:
        return
    if k in (1,2,4):
        # Portions of the old primer remain at the mouth of a covered jack.
        for v in ((-72,-6) if k==1 else ((-69,64) if k==2 else (-51,))):
            x=-23 if k==4 else 0
            g.disk(x,v,26,6,8,'Seal',20,.7)
            g.disk(x,v,22,8,10,'Zinc',16,.75,'Nickel')
            g.disk(x,v,17.5,10,15,'Knob',14,1.8,'Ink')
            g.mark(x,v,22,3.8,15.2,'Rim',angle=v*.026)
            wipe(g,x,v,6.13,26.3,.88,.66-v*.05,3.1,'DullChrome')
            g.count['CappedJack']+=1
    if k in (2,3):
        g.box(0,0,94,26,6,11,'Seal',1,'Rim')
        g.box(0,4,86,16,11,24,'Zinc',2.2,'Nickel')
        g.mark(0,5,68,5,24.2,'DullChrome')
        g.count['Catch']+=1
    if k in (3,4):
        ghost(g,6,74 if k==3 else 5,6,106,5 if k==3 else -3)


# A few of the unassigned side positions were once wired. The others
# retain uninterrupted fields of aged enamel against a darker outer stile.
SIDE_BLANKS={('R1A4',1):1,('R4A3',1):2,('R4B3',-1):1,
             ('R4B6',1):3,('R4C2',-1):4,('R4C3',1):3}


def spare(g,k):
    blank(g,'Old' if k else 'Panel')
    n=2+k%3
    pitch=138/n
    ny=(7,9,7,6,8,5)[k]
    y0=16 if k%3==2 else 0
    for col in range(n):
        x=(col-.5*(n-1))*pitch
        g.box(x,y0,pitch-3,247,6,12,'Carbon',1,'Nickel')
        yp=234/ny
        for j in range(ny):
            g.box(x,y0+(j-.5*(ny-1))*yp,pitch-8,yp-4,12,15,
                  ('Dark','Slate','Smoked','Dark','Midnight','Bottle')[k],1.24,
                  'Nickel' if k in (1,5) else 'Seal')
    if y0:
        g.box(0,-127,117,27,6,10,'Rim',.85)
        g.mark(0,-127,111,21,10.25,'Index')
        g.print_last('SPARE')


def vent(g,x,k):
    """Enamelled return grille between two screw channels, LOOK 29.

    The horizontal bars are turned under. Their upper edges see the light
    under the hood, the flat fronts retain the much softer painted finish.
    """
    g.count['Vent']+=1
    g.box(x,0,269,48,6.95,10,'Rim',1.1,'Seal',seated=True)
    g.box(x,0,251,44,10,12,'Hole',.7,'Old',seated=True)
    n=(9,7,10,8)[k%4]
    color='Louvre' if k%5!=3 else 'Old'
    for j in range(n+1):
        g.box(x+(j-n*.5)*243/n,0,5.7,42,12,16.7,color,.85,'Rim',seated=True)
    # Three horizontal rows of apertures. A short ledge overhangs each row.
    for j in range(4):
        y=(j-1.5)*13.25
        g.box(x,y,249,4.9,16.65,19.65,color,.74,'Rim',color)
    for s in (-1,1):
        g.box(x+s*130,0,10,45,10,18,color,.95,'Rim',seated=True)
    if k%4==1:
        g.box(x-34,-2,86,18,19.6,20.1,'Index',.17,angle=.015)
        g.print_last('MON')


def status(g,k,lit,left,compact,unlabelled,loop):
    # Status strip under the hood. Copper-clad frames, small indicators,
    # a short horizontal slotted return and, sometimes, a paper-covered way.
    g.box(0,0,1180,56,0,7,'Mint',1.5,'Seal',seated=True)
    for sign in (-1,1):
        short=compact and sign<0
        x=sign*(498 if short else 455)
        kind=(k+(sign>0))%4
        g.box(x,0,158 if short else 246,47,6.9,10,'Rim',1,seated=True)
        for j in range(5 if short else 8):
            index=j if sign<0 else j+8
            m=('Dark','Smoked','Opal','Honey','Slate')[(k+j//3+(sign>0))%5]
            if index in lit:
                m='Straw' if index%3 else 'Amber'
                if loop and index==REPEAT[loop]:
                    m='Loop_'+loop
                elif len(lit)==1 or (loop=='FLIGHT' and sign>0):
                    m='Straw'
                elif compact and index==1:
                    m='Ivory'
            elif kind==2:
                m='Dark'
            dx=x+29*(j-(2 if short else 3.5))
            # Recessed dark separator between the flush indicator windows.
            lip='Nickel' if index not in lit else ('Honey' if m!='Amber' else 'AmberEdge')
            g.box(dx,0,25.4,28.5,10,18.6,m,1.9,'Seal',lip,seated=True)
            g.print_last(LAMP_TABS[kind][j])
            if index not in lit and (index+k)%4:
                g.mark(dx,-7.8,21,3.4,18.8,'Rim' if kind>1 else 'Dark')
    for x in ((-408,-17,23,326) if compact else (-326,-17,23,326)):
        machine_screw(g,x,0,7,x+k)
    u=171 if left else -171
    if k%3 or compact:
        vent(g,u,k)
    else:
        g.box(u,0,193,43,7,11,'Rim',1)
        g.mark(u,0,181,32,11.3,'Old' if k%2 else 'Index')
        g.mark(u,5,164,1.6,11.6,'Rim')
    if unlabelled and k in (0,1,2,4,7):
        vent(g,-u,k+2)


def legend(g,stock,trim,t):
    # Wedge under the recess pitches the type towards the seated reader.
    h=25*cos(t)
    g.loft([[(x,y,6.95) for x,y in ((-140,-h),(140,-h),(140,h),(-140,h))],
            [(x,y,PLATE_OFFSET-y*sin(t)/cos(t)) for x,y in ((-140,-h),(140,-h),(140,h),(-140,h))]],
            'Nickel','Rim')
    start=len(g.v)
    g.box(0,0,279,49.8,-.5,3.8,stock,1.36,'Nickel',trim)
    for x in (-128,128):
        machine_screw(g,x,0,3.8,.28*x,trim)
    if stock=='OldLaminate':
        # One older, shorter insert on a full-size wedge. Exposed backing.
        for side in (-1,1):
            g.box(105*side,0,16,46,3.75,4.14,'Rim',.17)
        g.mark(0,-21.2,182,1.3,3.96,'Nickel')
    for j in range(start,len(g.v)):
        x,y,d=g.v[j]
        g.v[j]=x,y*cos(t)+d*sin(t),PLATE_OFFSET*.001-y*sin(t)+d*cos(t)


def lettering(r,b,part,text,pos,height,tone,tilt=0,width=1.,tracking=1.10):
    name=P+part+'_'+b.role
    font=bpy.data.curves.new(name,'FONT')
    font.body=text
    font.size=.001*height/.7
    font.align_x='CENTER'
    font.align_y='CENTER'
    font.resolution_u=4
    font.space_character=tracking
    font.offset=(.000033 if b.role=='FLIGHT' and part=='Legend' else .000017)*height
    font.materials.append(r.palette[tone])
    ob=bpy.data.objects.new(name,font)
    r.collection.objects.link(ob)
    ob.rotation_euler[0]=pi/2-tilt
    ob.scale.x=width
    ob.location=base.local(b,*pos)


def label(r,b):
    text=LABELS.get(b.role,b.role)
    x,z=(-180 if b.role in LEFT_PLATES else 180),RAIL_Z-2.0
    if b.role=='FLIGHT':
        z-=2.3
    if b.role=='CAPCOM':
        x=-258
    pale=b.role in ('PROCED','SURGEON','INCO','PAO','TELMU')
    older=b.role in ('OPS','GNC','RETRO','FAO')
    stock='Index' if pale else ('OldLaminate' if older else 'Phenolic')
    trim='Nickel' if b.role in CUE or older else 'Silver'
    t=radians(21) if b.role=='FLIGHT' else PLATE_ANGLE
    r.place(b,'Nameplate',legend,(stock,trim,t),x=x,z=z)
    pos=(x*.001,-PLATE_OFFSET*.001-.0041*cos(t),z*.001+.0041*sin(t))
    width=.72 if len(text)>8 else (.87 if len(text)==7 else 1.)
    # The three speaking positions use the larger style of legend insert.
    # The six-letter CAPCOM label just clears the inside of its two screws.
    large=b.role in CUE
    # Level the optical centre of the caps between the two milled edges.
    pos=(pos[0],pos[1]-.002*sin(t),pos[2]-.002*cos(t))
    height=38 if large else (31 if older else 33)
    ink='Ink' if pale else ('Paper' if large else ('Chalk' if older else 'Bone'))
    if large:
        if b.role=='FLIGHT':
            ink='Bone'
        width={'CAPCOM':.968, 'GUIDO':1.14, 'FLIGHT':1.12}[b.role]
    lettering(r,b,'Legend',text,pos,height,ink,t,width,1.153 if large else 1.10)


def channel(g):
    # Paired thumbwheels and polished mounting frame for channel selection.
    g.count['Channel']+=1
    g.box(-27,100,91,53,6,14,'Nickel',2,'Rim')
    g.box(-27,100,78,44,14,18,'Ink',1,'Carbon')
    for x in (-43,-11):
        g.box(x,100,29,36,18,20,'Knob',1)
        for y in (86,114):
            g.box(x,y,25,5,20,22,'Lens',.7,'Nickel')
    for x in (-64,10):
        g.disk(x,100,3,18,19.7,'Silver',8,.5)


def channel_numbers(r,b):
    number=CHANNEL_ID[CHANNELS.index(b.role)]
    for j,digit in enumerate(number):
        pos=(((-43,-11)[j]-SIDE_X)*.001,-.02025,1.100)
        lettering(r,b,'Wheel'+str(j),digit,pos,21.5,'Biscuit',width=.96)


def keyboard(g):
    g.box(0,0,1174,174,0,3.7,'Rim',1.1,'Seal',seated=True)


def deck_plate(g,kind,k):
    w=WIDTHS[kind]*PITCH-4
    g.box(0,0,w,168,3.68,6.4,('Panel','Old','Mint','Panel','New','Mint')[k%6],1.2,'Seal',seated=True)
    for s in (-1,1):
        for v in (-63,63):
            machine_screw(g,s*(w/2-11),v,6.4,k-v*.023+s)


def pushcap(g,x,y,w,h,datum,m,travel=0,word=""):
    # Dark skirt below a rolled upper lip. A latched key sinks into the
    # common recess, leaving its back edge exposed to the CRT.
    top=16.16-travel
    g.box(x,y,w,h,datum,top,m,1.65,'Carbon' if m in ('Slate','Knob','Dark') else 'Seal',
          'Nickel' if m in ('Smoked','Slate','Dark','Knob') or m in GLOW else m,seated=True)
    if word:
        g.print_last(word)
    elif m in ('Biscuit','Mist','Opal','Honey'):
        g.mark(x,y+1,w*.48,2,top+.2,'Rim')
    elif m=='Slate':
        g.mark(x,y+2,w*.47,1.5,top+.2,'Index')


def circuits(g,k,lights):
    # Two hinged banks with a step between them. The narrow ivory borders
    # separate the high monitor keys from the broad lower rows.
    deck_plate(g,'C',k)
    r=Random(CIRCUIT_SEED+k)
    for y in (38,-38):
        g.box(0,y,287,73,6.4,9,'Rim' if k%3 else 'Seal',1,'Nickel',seated=True)
    style=(('Opal','Biscuit','Slate','Slate'),('Smoked','Slate','Smoked','Dark'),
           ('Opal','Opal','Biscuit','Smoked'),('Dark','Smoked','Opal','Slate'),
           ('Opal','Honey','Smoked','Smoked'))[k%5]
    # Satin separator, set between maintained and momentary rows.
    if k in (0,1,3):
        g.box(0,0,284,4.4,6.4,12.9,'Bright',.85,'DullChrome')
    for row in range(4):
        for j in range(8):
            i=row*8+j
            x=35.1*(j-3.5)
            y=(55,21,-20,-54)[row]
            tone=style[row]
            if j in (0,7) and k%2:
                tone='Biscuit' if row<2 else 'Slate'
            if k%2 and j in (4,5) and row==2:
                tone='CoolGrey' if j==4 else 'Parchment'
            if k in (0,2) and j in (0,1,2) and row==3:
                tone='Midnight'
            if i in lights:
                tone=('Straw','Ivory','Straw','Amber')[(k+j+row)%4]
            pushcap(g,x+r.uniform(-.28,.28),y,31,29,9,tone,
                    r.uniform(.4,1.2)+(1.3 if i in lights else 0),CIRCUITS[i])
    for s in (-1,1):
        g.box(s*157,0,9,76,6.4,10,'Nickel',1)
        g.box(s*157,0,6,72,10,15,'Silver',1)


def keybank(g,k):
    deck_plate(g,'K',k)
    r=Random(KEYBANK_SEED+k)
    w=241
    tone=('Smoked','Opal','Biscuit','Dark','Opal','Slate')[k%6]
    g.box(0,0,w,136,6.4,8.8,'Seal' if k%3 else 'Rim',1,'Nickel',seated=True)
    if k in (3,5):
        # Two slim groups of maintained keys with a dividing finger rail.
        for s in (-1,1):
            g.box(16.7,s*64,202,5.8,8.8,13.8,'Silver',1.5,'Rim')
        g.box(-83.6,0,4,122,8.8,14.6,'Silver',1.12,'Rim')
    for row in range(4):
        for j in range(7):
            m=tone if r.random()<.8 else r.choice(('Smoked','Honey','Opal'))
            if k in (3,5):
                m=('Biscuit' if k==5 else 'Opal') if not j else ('Slate' if row<3 else 'Dark')
            if k==4 and j>=4 and row in (0,1,2):
                m='Midnight' if row else 'Slate'
            if k==0 and j<3:
                m=('CoolGrey','Slate','Dark')[j]
            if k==2 and row==0 and j>3:
                m='Honey'
            x=(j-3)*33.4
            y=(1.5-row)*(30.4 if k in (3,5) else 32.2)
            pushcap(g,x,y,28.6,26.5,8.8,m,r.uniform(-.35,1.45),str(row*7+j+1))


def number_pad(g,k):
    deck_plate(g,'N',k)
    # Eighteen short-travel keys and a long ivory clear.
    g.box(0,0,173,139,6.4,8,'Seal',.6,seated=True)
    tone=('Biscuit','Smoked','Opal','Knob','Biscuit')[k%5]
    if k in (1,4):
        g.box(16.5,0,4,131,8,13.7,'Silver',1.22,'Rim')
        g.box(-86,0,6,135,8,15.1,'Bright',1.34,'Rim')
    for row in range(4):
        for j in range(5):
            long=row==3 and j==1
            if row==3 and j==2:
                continue
            x=(j-2)*33+(16.5 if long else 0)
            y=(1.5-row)*33
            m='Mist' if long else (tone if j<3 else ('Slate','Dark','Biscuit')[(j+k)%3])
            if k==4 and j>2:
                m=('Dark','Honey')[(j+row//3)%2]
            if j==4 and k in (0,2):
                m='Midnight' if k==0 else ('Armor' if row==0 else 'Biscuit')
            g.box(x,y,61 if long else 27,27,8,16.15,m,2.25,'Ink' if j<3 else 'Rim',seated=True)
            g.print_last(NUMBERS[row*5+j])


def control_bank(g,k):
    deck_plate(g,'B',k)
    # A bank of low rectangular dual-colour keys, with a thumbnail recess.
    g.box(0,0,177,141,6.4,9,'Seal',1,'Nickel',seated=True)
    for j in range(4):
        y=33.7*(1.5-j)
        for x in (-43,43):
            tone=('Dark','Opal','Slate','Honey','Biscuit','Smoked','Dark','Dark')[(k+j+(x>0))%8]
            g.box(x,y,81,30,9,14,tone,1.8,'Nickel',seated=True)
            g.print_last(('PRI','SEC','MAIN','AUX','DATA','MODE','LOW','HIGH')[j*2+(x>0)])
            g.mark(x,y-7,74,3,14.3,'Rim')


def rocker(g,k):
    deck_plate(g,'J',k)
    g.box(0,27,121,83,6.4,8,'Rim',1,'Nickel')
    g.box(0,27,116,78,8,10,'Carbon',.8)
    for j in range(4):
        x=(j-1.5)*27
        g.box(x,27,24,56,10,13,'Knob',1,seated=True)
        g.box(x,27+(12 if j==k%4 else -12),21,26,13,16.5,'Dark',1.4)
        g.mark(x,27+(12 if j==k%4 else -12),12,3.4,16.74,'Index')
    for j in range(3):
        pushcap(g,38*(j-1),-51,34,31,6.4,('Biscuit','Opal','Honey')[(k+j)%3],
                word=('LOW','HIGH','SEL')[j])


def thumbwheel(g,x,y,direction,ivory):
    """Fluted wheel in a shadowed staggered slot, above the low circuit keys."""
    g.box(x,y,25,60,9,9.7,'Hole',.3,seated=True)
    case='Biscuit' if ivory else 'Knob'
    g.box(x,y,21.5,50,9.7,12.6,case,1.7,'Dark',seated=True)
    for i in range(-2,3):
        g.box(x,y+direction*9+i*5,19.5,3.6,12.55,16-.36*abs(i),
              'Bright' if i==0 else case,.74,'Rim',seated=True)


def dial_pair(g,k,xc):
    """Small controls interchange with the key module on the left or right."""
    r=Random(SWITCH_SEED+k)
    light=k in (3,4)
    if light:
        g.box(xc,26,116,62,6.4,7.1,'Seal',.34,'Rim')
    for s in (-1,1):
        x=xc+s*28
        a=r.uniform(-2.4,2.4)
        if k in (0,1,4):
            wipe(g,x,26,6.62 if not light else 7.26,24,1.42,a-2.2,4.2,'Rim')
        g.disk(x,26,22,7 if light else 6.4,8.3,'Nickel',20,.76)
        for j in range(-3,4):
            v=.72*j
            g.mark(x+19.2*sin(v),26+19.2*cos(v),1.86,3.7,8.53,'Index',-v)
        g.disk(x,26,16.5,8.3,16,'Biscuit' if light else 'Knob',16,1.5,'Rim' if light else 'Carbon')
        g.mark(x-5*sin(a),26+5*cos(a),5.5,17,16.3,'Ink' if light else 'Paper',a)
        g.mark(x,-11,41,11,6.6,'Index' if k%2==0 else 'Dark')
        g.print_last('VOL' if s<0 else 'BRT')


def bat(g,x,y,direction,cap):
    # Low pressed rocker pivots over a small transverse pin. The polished
    # upper edge and the line of the gate give the operator a tactile index.
    g.box(x,y,28,61,9,10.3,'Carbon',.72,'Nickel',seated=True)
    g.box(x,y,23,54,10.3,11.6,'Hole',.45,seated=True)
    u=10.4
    g.loft([[(x+dx,y+dv,11.54)
             for dx,dv in ((-u,-24),(u,-24),(u,24),(-u,24))],
            [(x+dx,y+dv,14.18+direction*dv*.085)
             for dx,dv in ((-u,-24),(u,-24),(u,24),(-u,24))]],
           cap,'Nickel',seated=True)
    g.box(x,y+15*direction,20,7,15.14,16.6,'Alloy' if cap=='Knob' else 'Rim',.64)


def switching(g,k):
    deck_plate(g,'V',k)
    r=Random(SWITCH_SEED+k)
    flip=-1 if k in (1,4) else 1
    xc=-60*flip
    g.box(xc,25,109,74,6.4,9,'Rim' if k%3 else 'Carbon',1.5,'Nickel')
    for j in range(3):
        u=xc+32*(j-1)
        stop=-1 if (j+k)%3==0 else 1
        if k in (0,3,4):
            bat(g,u,25,stop,'Parchment' if j==k%3 else 'Knob')
            g.count['FlushRocker']+=1
        else:
            thumbwheel(g,u,25,stop,k==5 and j==1)
    dial_pair(g,k,-xc)
    for j in range(3):
        pushcap(g,39*(j-1)+xc,-43,36,32,6.4,
                ('Biscuit','Smoked','Slate','Opal')[(j+k)%4],r.uniform(0,1),('PRI','SEC','AUX')[j])
    g.box(-xc,-46,92,28,6.4,8.7,'Rim',.8)
    g.mark(-xc,-46,81,19,8.95,'Index')
    g.print_last('LOOP')


def presets(g,k):
    deck_plate(g,'M',k)
    g.box(0,0,286,135,6.4,9,'Seal',1,'Nickel',seated=True)
    for j in range(4):
        y=32*(1.5-j)
        for x in (-119,119):
            pushcap(g,x,y,34,28,9,('Opal','Biscuit','Dark','Smoked')[(k+(x>0))%4],
                    word='A' if x<0 else 'B')
        g.box(0,y,196,27,9,13,('Slate','Dark','Rim')[(j+k)%3],1,'Nickel')
        for t in range(5):
            g.mark(35*(t-2),y+1,24,23,13.2,'Slate' if (j+k)%3==0 else 'Dark')
            g.print_last(str(j*5+t+1))
        if k in (2,3):
            g.box(0,y-11.3,191,4.8,13,15.6,'Nickel' if j!=2 else 'Silver',.72,'Dark')


def deck_index(g,k):
    deck_plate(g,'A',k)
    # Printed channel assignments under retaining strips. Two stock
    # colours have print and the alternate spares are still blank.
    g.box(0,0,231,143,6.4,8.9,'Rim',.85)
    start=len(g.v)
    paper=('Card','Index','Old')[k%3]
    g.box(0,0,218,133,8.9,9.4,paper)
    for x in (-34,35):
        g.mark(x,1,1.9,100,9.65,'Old' if k%3!=2 else 'Rim')
    for y in (-23,3,29):
        g.mark(0,y,191,1.4,9.69,'Old' if k%3!=2 else 'Rim')
    if k%3!=2:
        for i,x in enumerate((-67,0,67)):
            for j,y in enumerate((42,16,-10,-36)):
                g.mark(x,y,46,22,9.78,paper)
                g.print_last(('PRI','SEC','AUX')[i] if not j else str(i*7+k+j))
    if k in (1,3):
        a=radians(-.78 if k==3 else .96)
        # Just the stock and its print have slipped beneath the clips.
        for j in range(start,len(g.v)):
            x,y,d=g.v[j]
            g.v[j]=(x*cos(a)-y*sin(a),x*sin(a)+y*cos(a),d)
    for v in (-62,62):
        g.box(0,v,225,8,9.4,12.2,'Silver',.95,'Nickel')


def guarded_bank(g):
    """Recessed maintenance controls under a small, hinged amber cover."""
    g.count['Guard']+=1
    x0=-47
    g.box(x0,0,175,103,6.4,8.8,'Rim',.88,'Seal',seated=True)
    g.box(x0,0,148,79,8.8,9.9,'Carbon',.52,seated=True)
    for j,y in enumerate((18,-18)):
        for i in range(3):
            x=x0+(i-1)*47
            m=('Smoked','Smoked','Opal','Slate','Slate','Armor')[j*3+i]
            g.box(x,y,41,31,9.9,12.3,m,.96,'Dark',seated=True)
            g.print_last(('MAIN','AUX','TEST','PRI','SEC','RESET')[j*3+i])
    # A dull rolled rim wraps the sheet. The bright thumb catch faces the user.
    for s in (-1,1):
        g.box(x0+78*s,0,8,87,8.8,15.45,'Nickel',.82,'Rim')
        g.box(x0,s*41.6,148,4,8.8,15.45,'Brass',.82,'Rim')
        g.box(x0+48*s,47,39,12,6.4,16.45,'Silver',2.45,'Rim')
        for i in (-1,1):
            g.box(x0+48*s+i*7,47,2,8,16.38,16.65,'Dark')
    g.box(x0,0,148.2,79.3,12.8,15.25,'Shield',.58,lip='Brass')
    g.box(x0,-47,56,19,7.8,16.48,'Nickel',1.9,'Rim','Bright')
    g.mark(x0,-47,37,7,16.68,'Silver')
    g.box(96,27,78,28,6.33,7.2,'Index',.35,angle=-.043)
    g.print_last('SPARE')


def cover(g,k,wide=False,batch=0):
    deck_plate(g,'F' if wide else 'S',k)
    if k==3 and wide:
        guarded_bank(g)
    if k==0 and not wide:
        x,y,word=((28,22,'SPARE'),(-42,-13,'AUX'),(-23,19,'TEST'))[batch]
        shift_label(g,x,y,6.4,word,110,1,'Midnight')
    elif k==1 and wide:
        x,y,word,a=((32,8,'VHF',4),(-55,32,'MON',-5),(56,-14,'LM',-3),
                    (-48,8,'UHF',6))[batch]
        shift_label(g,x,y,6.4,word,95,a,'Crepe' if batch==2 else 'Tape')
        if batch==2:
            ghost(g,-47,29,6.4,115,-5.2)
    if k in (2,4,5):
        w=265 if wide else 218
        g.box(0,0,w,136,6.4,9,'Rim',.8,seated=True)
        g.box(0,0,w-5,131,9,10.8,'Panel' if k==4 else 'Old',.9)
        g.mark(0,-51,w*.31,10,11,'Nickel')
        if k==5 and wide:
            inspection_tag(g,-39,28,10.82,-.059,'Index')
        if k==4:
            wipe(g,6,-50,11.16,23,1.2,.92,1.64,'Rim')


def deck(rack,b,i):
    rack.place(b,'Keyboard',keyboard,deck=True)
    k=i%len(AUX_LAYOUTS)
    recipe=LAYOUT.get(b.role,AUX_LAYOUTS[k])
    if sum(WIDTHS[t] for t in recipe)!=20:
        raise ValueError(b.id+' ramp pitch')
    u=-10
    choices={'K':keybank,'N':number_pad,'B':control_bank,'J':rocker,'V':switching,
             'M':presets,'A':deck_index,'F':cover,'S':cover}
    for j,t in enumerate(recipe):
        mid=(u+.5*WIDTHS[t])*PITCH
        u+=WIDTHS[t]
        if t=='C':
            rack.place(b,'Circuits',circuits,(i%5,CIRCUIT_KEYS.get(b.role,())),x=mid,deck=True)
        else:
            variant=rack.rng.randrange(6)
            if t in 'SF':
                batch=0
                if t=='F' and variant==1:
                    batch={'R2A2':0,'R2B3':1,'R3B5':2,'R4B3':3}.get(b.id,0)
                elif t=='S' and variant==0:
                    batch={'R1A6':0,'R2B3':1,'R4B5':2}.get(b.id,0)
                args=variant,t=='F',batch
            else:
                args=(variant,)
            rack.place(b,'Deck'+t,choices[t],args,x=mid,deck=True,side='_'+str(j+1))


def machine_screw(g,x,v,h,a=0,kind='Silver'):
    if cos(a)>.72:
        wipe(g,x,v,h+.12,5.9,3.35,a+1.5,2.1,'Rim')
    g.disk(x,v,5.4,h-.1,h+3.2,kind,8,1.2,'Rim')
    g.mark(x,v,6.8,1.45,h+3.36,'Seal',angle=a)


def centre(g,new,clear):
    # Flush tape pad surface is integral to this part. Hold 100 mm both sides.
    if new:
        g.count["Fresh"]+=1
    g.box(0,0,808,304,0,12,'New' if new else 'Panel',1.6,'Seal',seated=True)
    for x in (-389,389):
        for y in (-136,136):
            machine_screw(g,x,y,12,x*y*.00013)
    for u in ((-101,101) if clear else (0,)):
        g.mark(u,0,2.8,299,12.2,'Rim')
        g.mark(u+2.5,0,2,299,12.26,'Index')
    for x in (-361,361):
        g.box(x,0,4,290,12,14,'Nickel',.9)


def single(g,new,k):
    # Auxiliary single CRT uprights, intercom drawers to one side,
    # data-selector cassettes or reference cards on the other.
    if new:
        g.count["Fresh"]+=1
    for s in (-1,1):
        g.box(s*306,0,198,303,0,12,'New' if new else 'Old',1.6,'Seal',seated=True)
        x=s*287
        for j in (-1,1):
            for i in (221,389):
                machine_screw(g,i*s,j*137,12,j*k+i)
        if s==(1 if k%2 else -1):
            g.box(x,0,133,246,12,15,'Seal',1,'Rim')
            for j,y in enumerate((-90,-30,30,90)):
                fresh=new or (k,j) in ((3,2),(4,3))
                front='Old' if k==3 else 'Mint'
                g.box(x,y,128,57,15,26,'New' if fresh else front,1.6,'Rim')
                g.box(x,y+8,104,26,26,29,'Nickel',.8)
                if not (k==2 and j==1):
                    g.mark(x,y+8,94,17,29.25,('Index','Dark','Card','Index')[(k+j)%4])
                    g.print_last(str(12+k*4+j),True)
                g.box(x,y-12,74,9,26,39,'Alloy' if fresh else 'Silver',1.6,'Nickel')
        elif k in (0,3):
            g.box(x,54,122,144,12,17,'Ink',1)
            for j in range(4):
                g.box(x,106-35*j,111,26,17,26,
                      ('Smoked','Slate','Honey','Dark')[j],1.3,'Nickel')
            g.box(x,-76,109,45,12,22,'Rim',1)
            g.mark(x,-76,96,33,22.2,'Dark' if k else 'Index')
        else:
            g.box(x,41,121,161,12,15,'Rim',1)
            start=len(g.v)
            stock='Index' if k%2 else 'Card'
            g.box(0,0,109,145,15,16,stock,.5)
            g.mark(0,44,88,2.7,16.2,'Old')
            g.mark(0,54,75,16,16.32,stock)
            g.print_last(('MODE','NET','REC')[k%3],True)
            for j in range(5):
                g.mark(0,27-17*j,84,1.6,16.2,'Old')
            reposition(g,start,x,39,(.013,-.049,.044,-.027,.071,-.034)[k])
            g.box(x,110,66,12,16,21,'Silver',1.8)
            if new or k==4:
                ghost(g,x,-84,12,80,3.8)


def latch(g,worn):
    # One bent pull with two ferrules. Flattened back, thumb-polished front.
    if worn:
        g.count["Rubbed"]+=1
        # Paint burnished by fingertips behind the pull. Leave the centre
        # quieter where the grip keeps cuffs off the face.
        for sign in (-1,1):
            y=45*sign
            wipe(g,0,y,12.24,19,1.86,-.54*sign,6.2,'Rim')
            wipe(g,0,y,12.28,21,1.12,2.08*sign,4.1,'DullChrome')
        wipe(g,0,-62,12.18,14.5,3.3,2.43,4.7,'Old')
        wipe(g,0,62,12.18,15,2.6,.28,2.8,'Rim')
        wipe(g,0,62,12.21,16.4,1.1,1.9,1.9,'Nickel')
    for v in (-62,62):
        if worn:
            g.disk(0,v,15.1,12.01,13.3,'Seal',16,.58)
        g.disk(0,v,12.8,11.95,15,'Rim',12,1)
        g.disk(0,v,11.9,15,18,'Alloy' if worn else 'Silver',12,.7,seated=False)
    # Loft along a bent centre line in v,d, from the low to the high foot.
    path=[(-62,17,pi/2),(-62,28,pi/2)]
    for j in range(1,5):
        a=j*pi/8
        path.append((-50-12*cos(a),28+12*sin(a),pi/2-a))
    path.extend([(-32,40,0),(28,40,0),(50,40,0)])
    for j in range(1,5):
        a=j*pi/8
        path.append((50+12*sin(a),28+12*cos(a),-a))
    path.append((62,17,-pi/2))
    for j,(v,d,a) in enumerate(path):
        start=len(g.v)
        for i in range(10):
            t=tau*(i+.5)/10
            g.v.append(((.0095 if worn else .0089)*cos(t),(v+7*sin(t)*sin(a))*.001,
                        (d-7*sin(t)*cos(a))*.001))
        if j:
            for i in range(10):
                e=start+i
                f=start+(i+1)%10
                m='Nickel' if i in (1,2,3) else 'Alloy'
                if worn:
                    # Remnants of the pale coating behind the thumb.
                    m='Ceramic' if i not in (1,2,3) else 'DullChrome'
                    if j in (6,7,8):
                        m='Buffed' if i in (0,5,6,7) else 'Bright'
                        if j==7 and i==6:
                            m='Brass'
                        elif j==7 and i==8:
                            m='Zinc'
                g.face((e-10,f-10,f,e),m,True)


# A handful of very small screen-printed scales are easier as real ink
# polygons. Cache the outlines only, never objects or external font data.
_OUTLINES={}
def glyph_ink(g,x,v,d,word,h,m):
    if word not in _OUTLINES:
        font=bpy.data.curves.new(P+'TypeMaster','FONT')
        font.body=word
        font.size=1
        font.offset=.011
        font.resolution_u=3
        font.align_x=font.align_y='CENTER'
        shape=bpy.data.objects.new(P+'TypeMaster',font)
        me=shape.to_mesh()
        points=[p.co.xy[:] for p in me.vertices]
        split=[t.vertices[:] for t in me.loop_triangles]
        shape.to_mesh_clear()
        bpy.data.objects.remove(shape)
        bpy.data.curves.remove(font)
        _OUTLINES[word]=points,split
    points,split=_OUTLINES[word]
    idx=len(g.v)
    for u,w in points:
        g.v.append((.001*(x+h*1.39*u),.001*(v+h*1.39*(w-.05)),.001*d))
    for a,b,c in split:
        g.face((idx+a,idx+b,idx+c),m)


def crystal(shield=False):
    """One optical surface per meter cap, two per acrylic guard."""
    m=bpy.data.materials.new(P+('Acrylic' if shield else 'MeterGlass'))
    m.use_nodes=True
    m.diffuse_color=(.84,.90,.87,.09)
    nd=m.node_tree.nodes
    link=m.node_tree.links.new
    nd.clear()
    out=nd.new('ShaderNodeOutputMaterial')
    out.location=(550,0)
    through=nd.new('ShaderNodeBsdfTransparent')
    through.location=(20,40)
    through.inputs['Color'].default_value=(.96,.855,.77,1.) if shield else (.97,.982,.973,1.)
    sheen=nd.new('ShaderNodeBsdfAnisotropic')
    sheen.location=(20,-120)
    sheen.inputs['Roughness'].default_value=.205 if shield else .121
    sheen.inputs['Color'].default_value=(.965,.987,.977,1)
    # Thin shell with air on both sides. Mirror the angle for light entering
    # from the reverse side, including oblique illumination from the brow.
    geom=nd.new('ShaderNodeNewGeometry')
    geom.location=(-1170,310)
    dot=nd.new('ShaderNodeVectorMath')
    dot.operation='DOT_PRODUCT'
    dot.location=(-950,350)
    for input_i,key in enumerate(('Incoming','Normal')):
        link(geom.outputs[key],dot.inputs[input_i])
    def op(key,p,x):
        n=nd.new('ShaderNodeMath')
        n.operation=key
        n.location=(x,350)
        link(p,n.inputs[0])
        return n
    angle=op('ABSOLUTE',dot.outputs['Value'],-750)
    edge=op('MULTIPLY_ADD',angle.outputs[0],-560)
    edge.inputs[1].default_value=-1.
    edge.inputs[2].default_value=1.
    edge.use_clamp=True
    fifth=op('POWER',edge.outputs[0],-370)
    fifth.inputs[1].default_value=5.
    fr=op('MULTIPLY_ADD',fifth.outputs[0],-180)
    # Two distinct surfaces on the thicker acrylic cover.
    fr.inputs[1].default_value=.96 if shield else .927
    fr.inputs[2].default_value=.04 if shield else .073
    mix=nd.new('ShaderNodeMixShader')
    mix.location=(300,80)
    link(fr.outputs[0],mix.inputs[0])
    link(through.outputs[0],mix.inputs[1])
    link(sheen.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs[0])
    return m


def glass_cap(g,x,y,r):
    # A shallow, continuous convex face seats in the lip of the knurled rim.
    n=20
    def ring(q,d):
        start=len(g.v)
        for j in range(n):
            a=tau*j/n
            g.v.append(((x+q*r*cos(a))*.001,(y+q*r*sin(a))*.001,d*.001))
        return start
    previous=ring(.878,31.9)
    for q,d,m in ((.874,36,'Carbon'),(.797,36.6,'Nickel'),(.781,35.7,'Carbon'),
                  (.54,38.2,'Glass'),(.256,39.81,'Glass')):
        j0=ring(q,d)
        for j in range(n):
            h=(j+1)%n
            g.face((previous+j,previous+h,j0+h,j0+j),m,m=='Glass')
        previous=j0
    centre=len(g.v)
    g.v.append((x*.001,y*.001,.04024))
    for j in range(n):
        g.face((previous+j,previous+(j+1)%n,centre),'Glass',True)


def meter_pointer(g,x,pivot,r,a,light):
    """Tapered needle. Bearing and cap remain fixed to the meter."""
    ink='Carbon' if light else 'Paper'
    ux,uy=cos(a),sin(a)
    def point(dx,dy):
        return x+dx*ux-dy*uy,pivot+dy*ux+dx*uy
    def blade(h):
        return [(*point(u*r,v*r),h) for u,v in
                ((-.043,-.19),(.043,-.19),(.043,.25),(.024,.864),(-.024,.864),(-.043,.25))]
    g.loft((blade(33.32),blade(33.78)),ink,'Ink')
    g.mark(*point(0,.751*r),.054*r,.188*r,33.85,'MeterStop' if light else 'DialTick',a)
    g.mark(*point(0,-.125*r),.151*r,.128*r,33.87,ink,a)


def gauge(g,x,v,r,a,stock,repaired,moving):
    g.count['Scale']+=1
    g.disk(x,v,r,18.9,26,'DullChrome' if repaired else 'Rim',20,2,'Carbon')
    g.disk(x,v,r*.925,26,32,'Carbon',20,1.8,'Alloy' if repaired else 'Silver')
    light=stock!='ShadowScale'
    g.disk(x,v,r*.805,32,32.8,stock,20,.56,'Knob')
    ink='ScaleInk' if light else 'DialTick'
    pivot=v-.225*r
    # At the scale of this shot, let the alternating long divisions and
    # the end band carry. The hairlines alone barely cover one sample.
    for j in range(-10,11):
        b=j*.088
        major=j%5==0
        rm=r*(.766 if major else .84)
        g.mark(x+sin(b)*rm,pivot+cos(b)*rm,1.51 if not major else 3.34,
               r*(.108 if not major else .244),33,ink if j<7 else 'MeterStop',-b)
    for j in range(-10,10):
        b=(j+.5)*.088
        rm=r*.918
        g.mark(x+sin(b)*rm,pivot+cos(b)*rm,r*.086,1.7 if j<7 else 4.1,
               33.025,ink if j<7 else ('MeterStop' if light else 'OldPlastic'),-b)
    for j,label in enumerate(('0','5','10')):
        b=(j-1)*.88
        glyph_ink(g,x+sin(b)*r*.515,pivot+cos(b)*r*.515,33.05,label,r*.17,ink)
    if not moving:
        meter_pointer(g,x,pivot,r,a,light)
    g.disk(x,pivot,r*.104,32.8,34.8,'Carbon',10,.65)
    g.disk(x,pivot,r*.056,34.8,35.2,'Alloy',8)
    g.disk(x,v-r*.551,3.35,32.8,33.8,'Rim',10)
    g.mark(x,v-r*.551,5.7,1.33,34.03,'Ink',angle=.48)
    glass_cap(g,x,v,r)


# Cassette, instrument -> local S2 frame at start, travel in degrees, run-up.
# These are small signal changes. Only the dial pointer moves, no moving caps.
METER_MOTION={(2,0):(4,5.2,16), (2,3):(12,-4.4,12),
              (6,1):(24,5.4,13), (7,1):(29,-5.,16)}


def instruments(k):
    """Factory groupings with a few replacement meters in older cassettes."""
    if k%4 in (0,1):
        for i in range(6):
            stock='ShadowScale'
            if k%4==1 and i!=5:
                stock='Scale'
            if k==0 and i in (1,3):
                stock='GreyScale'
            if i==4 and k:
                stock='OldScale'
            yield (-53,53)[i%2],86-86*(i//2),40,.79*sin(k+2*i),stock,i==4
    elif k%4==2:
        for i in range(4):
            stock='OldScale' if i==0 else ('Scale' if k==2 else 'ShadowScale')
            yield (-56,56)[i%2],67-134*(i//2),52,.7*cos(k-i),stock,i==0
    else:
        for i,y in enumerate((-66,66)):
            stock=('OldScale' if i else 'Scale') if k==7 else 'ShadowScale'
            yield -26,y,61,.82*sin(2+k+i),stock,i==1


def meters(g,k):
    # Mix six-pack cassettes as in cinema_mocr with 2x2 and two larger
    # readouts. The narrow chassis fits either side of the tape reservation.
    g.box(0,0,247,282,12,19,('Ink','Dark','Mint','Seal')[k%4],2,'Nickel',seated=True)
    for x in (-112,112):
        for y in (-126,126):
            machine_screw(g,x,y,19,k*x*.1+y)
    for i,p in enumerate(instruments(k)):
        gauge(g,*p,(k,i) in METER_MOTION)
        if k%4==3:
            y=p[1]
            g.box(71,y,57,56,19,23,'Rim',1)
            g.mark(71,y,49,46,23.2,'Index' if k==3 else 'Smoked')
            g.print_last('A' if i else 'B')
    for x in (-121,121):
        g.box(x,0,3,272,19,21,'Silver',.8)


def attach_pointers(rack,b,plate,k):
    for i,(u,v,r,a,stock,_) in enumerate(instruments(k)):
        if (k,i) not in METER_MOTION:
            continue
        obj=rack.place(b,'Needle',meter_pointer,(0,0,r,0,stock!='ShadowScale'),side='_'+str(i+1))
        obj.parent=plate
        obj.location=.001*u,.001*(v-.225*r),0
        obj.rotation_euler=(0,0,a)
        first,travel,run=METER_MOTION[k,i]
        if base.shot_id()!='S2':
            if base.shot_id()=='S3':
                obj.rotation_euler.z+=radians(travel)
            continue
        for off,q in ((0,0.),(run*.36,.24),(run,1.055),(run+5,1.)):
            obj.rotation_euler.z=a+q*radians(travel)
            obj.keyframe_insert('rotation_euler',index=2,frame=first+off)
        obj.animation_data.action.name=P+'Damping_'+b.id+'_'+str(i+1)


def relay(g,dark,k):
    # Recessed rectangular grille. Silver dividers between relay frames.
    if dark:
        g.count['DarkRelay']+=1
    g.box(0,0,308,241,12,18,'Rim' if dark else 'Panel',1.6,'Seal',seated=True)
    g.box(0,0,266,216,18,21,'Hole',1,'Nickel',seated=True)
    for x in (-143,143):
        for y in (-86,0,86):
            machine_screw(g,x,y,18,x+k*y)
    for j in range(10):
        y=20.8*(j-4.5)
        for i in range(4):
            x=(i-1.5)*63
            g.mark(x,y,55,10,21.15,
                   ('Dark' if i%2 else 'Seal') if dark else
                   ('Slate','Red','Dark','Smoked','Slate')[((i==2)+j//4+k)%5])
    tone=('Rim' if k%2 else 'DullChrome') if dark else 'New'
    for i in range(13):
        g.box(21*(i-6),0,3.9,212,21,24,tone,.65,'Dark')
    for j in range(11):
        g.box(0,20.8*(j-5),264,6,24,28,tone,1,'Seal')
    for x in (-87,87):
        g.box(x,0,7,234,27,30,'Nickel' if dark else 'Silver',1.25)
    if k in (1,3,4):
        # Short painted retainers press over the slats. Only fragments of
        # the oxide paint survive on the aluminium, as in the front banks.
        route={1:((-43,42,78),(-7,21,56),(25,-41,94)),
               3:((31,63,92),(61,42,23)),4:((-53,-21,41),(-19,0,64))}[k]
        for x,v,w in route:
            g.box(x,v,w,8,27.7,30.6,'Armor' if k==1 else 'DullChrome',.73,'Nickel')
            g.mark(x-.23*w,v+1.2,w*.26,3.3,30.8,'Alloy')
            g.count['RelayClip']+=1


def chart_book(g,x,y,rng,stock,k,free):
    """A folded print set. Bottom rests on the shelf. Free corners curl."""
    side=rng.choice((-1,1))
    dx=rng.uniform(-4,4)
    w=rng.uniform(115,129)
    d=rng.uniform(34,42)
    h=rng.uniform(16,25.2)
    g.box(x+dx,y+h/2,w,h,20,d,stock,.73,'Card')
    for dj in (.21,.39,.72):
        g.mark(x+dx,y+h*dj,w-5,.77,d+.16,'Old')
    g.count['Chart']+=1
    # The outer jacket projects forward just far enough to pick up a strip.
    lip=rng.uniform(43.7,48.5)
    top=y+h
    g.box(x+dx*.3,top+.9,w+5,1.95,20,lip-4,'Card' if k%2 else 'Index',.34)
    if free:
        # A corner of the jacket has taken a set. The sheet is attached
        # across the rear edge and lifts more at one side than the other.
        cover='Manila' if k%3 else 'Foolscap'
        previous=None
        for i in range(7):
            a=i/6
            u=x+.5*dx+(w+7)*(a-.5)
            z=top+1.7
            curl=2+((1-a if side<0 else a)**2.3)*(10+5*(k%3))
            front=lip+sin(a*3.6)*1.14
            id0=len(g.v)
            for height,depth in ((z,21),(z+.36,d-3),(z+curl*.35,front-2.8),(z+curl,front)):
                for dy in (0,.41):
                    g.v.append((u*.001,(height+dy)*.001,depth*.001))
            if previous is not None:
                for j in (0,2,4):
                    m,n=id0+j,previous+j
                    g.face((n,m,m+2,n+2),cover,True)
                    g.face((n+1,n+3,m+3,m+1),'Paper',True)
                g.face((previous+6,id0+6,id0+7,previous+7),'Card')
            if i in (0,6):
                for j in (0,2,4):
                    m=id0+j
                    g.face((m,m+1,m+3,m+2) if i else (m,m+2,m+3,m+1),cover)
            previous=id0
        if k in (1,2,4,5):
            # Creased index tabs standing up behind the loose leaves.
            tx=x-side*29
            index='Card' if k%2 else 'Foolscap'
            a=side*(.052 if k<3 else -.081)
            g.box(tx,top+6,49,25,d-.63,d+.74,index,.2,angle=a)
            g.mark(tx,top+11,42,12,d+.90,index,a)
            g.print_last(str(k+11),True)
            g.mark(tx,top+4,44,3.6,d+.92,'Armor' if k==4 else 'Midnight',a)
            g.count['FolderTab']+=1
    if k%2:
        tx=x+side*28
        g.box(tx,top-7,40,14,d-.1,d+1.2,'Biscuit',.34,angle=.047*side)
        g.mark(tx,top-5,32,2.7,d+1.42,'Ink',.047*side)
    return h+1.92


def reference(g,k):
    # Two columns of six-inch chart pockets. The open ones are left dark.
    rng=Random(FILE_SEED+k)
    g.box(0,0,316,280,12,17,'Dark',1.2,'Seal',seated=True)
    g.box(0,0,304,265,17,20,'Hole',1,'Ink')
    material='Panel' if k%2 else 'Mint'
    for x in (-153,0,153):
        g.box(x,0,8,269,20,41,material,1.6,'Rim')
    for j in range(4):
        g.box(0,(j-1.5)*86,304,6,20,42,material,1,'Old')
    for x in (-145,145):
        for y in (-133,133):
            g.disk(x,y,3,16.8,19,'Silver',8,.5)
    count=((1,0,2,0,0,1),(0,1,0,1,2,0),(1,0,2,1,0,2),(0,0,1,0,1,0))[k]
    for j,n in enumerate(count):
        if n:
            x=76.5*(1 if j%2 else -1)
            y=86*(1-j//2)-40
            for i in range(n):
                y+=chart_book(g,x,y,rng,('Index','Card','Biscuit')[(j+2*i+k)%3],j+i+k,i==n-1)


def guide(g,x,y,sign):
    # Metal collars and the short end of a dark feed roller in the slot.
    old=None
    for offset,rad,m in ((0,3,'Rim'),(6,3,'Nickel'),(6.2,7,'Silver'),
                         (8.6,7,'Silver'),(9,6.2,'Dark'),(18,6.2,'Knob'),
                         (18.6,5,'Seal')):
        end=len(g.v)
        for i in range(12):
            a=sign*i*tau/12
            g.v.append(((x+sign*offset)*.001,(y+rad*cos(a))*.001,(37+rad*sin(a))*.001))
        if old is not None:
            for i in range(12):
                j=(i+1)%12
                g.face((old+i,old+j,end+j,end+i),m,True)
        old=end
    g.face(list(range(end,end+12)),'Rim')


def feed_panel(g,k):
    # Mild steel cover. Shallow chamfer at the four corners and a rolled edge.
    def section(d,r):
        w,h=161-r,69.5-r
        return [(x,-42+y,d) for x,y in ((-w+5,-h),(w-5,-h),(w,-h+5),
                (w,h-5),(w-5,h),(-w+5,h),(-w,h-5),(-w,-h+5))]
    g.loft((section(23,0),section(32,0),section(36,2),section(37,4)),
           'Old' if k==1 else 'Panel','Rim','Mint')
    for x in (-148,148):
        machine_screw(g,x,-96,37,x*.15)
        g.box(x,23,9,7,35,39,'Nickel',.8)
    # Vent slots under pressed lips.
    for i in range(6):
        y=-8-i*12
        g.box(-64,y,116,4,37,37.5,'Dark',.3)
        g.box(-64,y+2.6,120,4,37.45,39.8,'Old' if k==1 else 'Panel',.86,'Rim')
    for x in (-106,93):
        g.box(x,-112,58,14,23,32,'Rim',1)
        for j in range(3):
            g.box(x+(j-1)*17,-110,16,13,32,38,
                  'Silver' if j==1 else 'Nickel',2.5,'Dark')
    # A clipped service card. One frame is empty. No mission notes.
    g.box(63,-35,112,106,37,38.2,'Rim',.7)
    g.mark(63,-35,103,96,38.42,'Old' if k==1 else 'Dark')
    if k!=1:
        start=len(g.v)
        g.box(0,0,98,94,38.44,39,'Card' if k==2 else 'Index',.22)
        g.mark(0,31,92,6,39.16,'Old')
        for j in range(5):
            g.mark(0,20-12*j,90,1.1,39.19,'Rim')
        for x in (-24,26):
            g.mark(x,-3,1.1,62,39.25,'Old')
        angle=.037*(1-k)
        for i in range(start,len(g.v)):
            x,y,d=g.v[i]
            g.v[i]=(.063+x*cos(angle)-y*sin(angle),-.035+y*cos(angle)+x*sin(angle),d)
    for y in (-80,11):
        g.box(63,y,90,10,38.1,42,'Silver',1.1,'Rim')
        g.mark(63,y-2,84,1.2,42.17,'Nickel')
    if k==2:
        wipe(g,-124,-96,37.2,15,2.9,-.98,2,'Old')


def recorder(g,k):
    # Paper feed as on the auxiliary racks. The stock turns over the cutter.
    g.box(0,0,337,265,12,23,'Panel' if k else 'Mint',2,'Rim',seated=True)
    g.box(-16,76,268,88,23,32,'Rim',2,'Seal')
    g.box(-16,91,244,37,32,35,'Carbon',1,'Seal')
    for sign in (-1,1):
        x=-16+120*sign
        guide(g,x,96,-sign)
        machine_screw(g,x,54,32,sign+k)
    g.box(-16,72,249,6,32,44,'Silver',1,'Nickel')
    g.box(-16,69,247,1.7,42,44.6,'Bright',.55)
    g.box(137,86,43,35,23,31,'Dark',1,'Rim')
    g.box(137,86,29,19,31,34,'Biscuit',1.3,'Slate')
    glyph_ink(g,137,86,34.21,'FEED',6,'Ink')
    feed_panel(g,k)
    if k==1:
        return
    # Little difference in pull at each side. The short remnant is serrated.
    edge=((98,34.9),(105,39),(105,42),(101,45),(94,46),(79 if k==2 else 58,47))
    n=len(edge)
    for i in range(55):
        u=i/54
        for j,(v,d) in enumerate(edge):
            amp=(j/(n-1))**2
            v+=amp*((u-.5)*6+1.5*sin(u*6.9))
            if j==n-1:
                v+=(i%2)*(1.75+.55*sin(i*2))+(3.7 if k==0 and i>51 else 0)
            d+=amp*(1.1*sin(u*8.5)+.66*sin(u*23))
            g.v.append((-.115+u*.198,.001*v,.001*d))
        if i:
            a=len(g.v)-2*n
            for j in range(n-1):
                g.face((a+j,a+j+1,a+n+j+1,a+n+j),'Index' if i in (2,53) else 'Paper',True)


def service_panel(g,k,narrow):
    w=245 if narrow else 328
    tone=('Mint','Old','Panel','Rim','New','Old','Panel','Bottle','Mint')[k]
    g.box(0,0,w,279,12,17,tone,1.5,'Rim',seated=True)
    for x in (-w*.44,w*.44):
        for v in (-124,124):
            machine_screw(g,x,v,17,x*.02+v)
    if k%3==2:
        g.box(0,16,.74*w,215,17,21,'Old' if k%2 else 'Mint',1,'Seal')
        for j in range(2):
            g.box(0,110-185*j,.46*w,11,21,26,'Nickel',1.3)
    elif k%3==1:
        g.box(-w*.11,60,.44*w,65,17,20,'Rim',.8)
        g.mark(-w*.11,60,.41*w,56,20.25,'Index')
        g.mark(-w*.11,70,.41*w,3,20.54,'Old')
        glyph_ink(g,-w*.11,53,20.65,'SPARE',14,'Ink')
    if k in (2,5):
        inspection_tag(g,7,41,21,.042 if k==2 else -.078,'Card' if k==5 else 'Index')
    elif k==6:
        inspection_tag(g,-65,86,17,-.051)
    if k==1:
        channel_card(g,86,-43,17,0)
    elif k==3:
        channel_card(g,-21,0,17,1)
    elif k==6:
        channel_card(g,44,-14,17,2)
    elif k==0:
        shift_label(g,-10,66,17,'NET',116,4,'Crepe')
    elif k==4:
        # Small square latch inside a rubbed circular well.
        shift_label(g,-43,-46,17,'AUX',92,-2,'Midnight')
        wipe(g,84,-19,17.1,33,2.4,-1.8,8.1,'Rim')
        g.disk(84,-19,27,17,21,'Nickel',20,1)
        g.disk(84,-19,22,21,24,'Hole',20,1.1,'Alloy')
        g.box(84,-18,21,22,24,37,'Zinc',2.1,'Bright',angle=.14)
        g.mark(84,-18,13,3.8,37.24,'Ink',.14)
    elif k==7:
        ghost(g,-60,-86,17,115,3.7)
        g.box(42,-11,116,42,17,19.2,'Rim',.72,'Nickel')
        shift_label(g,42,-11,19.2,'DATA',103,1,'Midnight')
    elif k==5:
        shift_label(g,-13,-18,21,'AUX',86,-5,'Crepe')


def auxiliary(rack,b):
    new=b.id in FRESH
    narrow=b.id in TAPE
    rack.place(b,'Cassette',centre,(new,narrow))
    left,right=INSERT_MAP[b.id]
    for s,kind in ((-1,left),(1,right)):
        x=s*(229 if narrow else 176)
        suffix='_L' if s<0 else '_R'
        if kind=='M':
            k=rack.num['Meters']
            plate=rack.place(b,'Meters',meters,(k,),x=x,side=suffix)
            attach_pointers(rack,b,plate,k)
        elif kind=='G':
            rack.place(b,'Relay',relay,(b.id in DARK_RELAY,rack.num.get('Relay',0)),x=x,side=suffix)
        elif kind=='R':
            rack.place(b,'Reference',reference,(rack.num.get('Reference',0),),x=x,side=suffix)
        elif kind=='P':
            rack.place(b,'Recorder',recorder,(rack.num.get('Recorder',0),),x=x,side=suffix)
        else:
            rack.place(b,'Access',service_panel,(rack.num.get('Access',0),narrow),x=x,side=suffix)


# Leave the breathing space around CAPCOM and the rail lights clear.
# Depth is the actual front face of the grille (19.65), label holder (11.34)
# or unused return (7). A few strips cross the louvres as in service.
RAIL_TAGS={
    'R1A6':(171,7,'MON',85,-3,'Tape'),
    'R1A7':(-171,11.34,'NET',92,4,'Crepe'),
    'R2A3':(165,19.65,'VHF',104,-5,'Crepe'),
    'R2A4':(210,19.65,'UHF',97,6,'Tape'),
    'R2B2':(168,11.34,'AUX',81,3,'Crepe'),
    'R2B4':(-210,19.65,'NET',89,1,'Midnight'),
    'R3A2':(-178,11.34,'REC',99,-6,'Tape'),
    'R3B2':(-119,11.34,'MON',77,5,'Crepe'),
    'R3B5':(-181,11.34,'REC',104,1,'Midnight'),
    'R3C2':(-103,19.65,'DATA',95,-2,'Midnight'),
    'R4B3':(-183,11.34,'LM',68,-7,'Tape'),
    'R4B6':(-165,11.34,'TEST',105,-1,'Midnight'),
}

# The empty chassis are deliberately quieter near the outer walls.
BLANK_TAGS={
    ('R1A4',1):(0,42,6,'TEST',95,-2,'Midnight'),
    ('R2A6',-1):(2,55,15,'AUX',119,5,'Tape'),
    ('R3B1',-1):(-5,-27,15,'SPARE',123,2,'Midnight'),
    ('R3B3',-1):(2,76,15,'NET',104,-7,'Crepe'),
    ('R4A3',-1):(-3,-39,15,'SPARE',128,1,'Midnight'),
    ('R4B1',1):(6,22,15,'MON',106,-4,'Tape'),
    ('R4B3',-1):(0,63,6,'UHF',104,7,'Crepe'),
    ('R4B6',-1):(0,-21,6,'SEC',78,-2,'Midnight'),
    ('R4C2',-1):(2,65,6,'VHF',92,-5,'Crepe'),
}


def build():
    rack=Rack()
    n_handle=n_spare=0
    for i,b in enumerate(base.BAYS):
        deck(rack,b,i)
        rail=(i%9,RAIL_LIGHTS.get(b.role,()),b.role in LEFT_PLATES,
              b.role=='CAPCOM',b.role in NO_LABEL,b.role if b.role in CUE else '')
        rack.place(b,'Status',status,rail,z=RAIL_Z)
        if b.id in RAIL_TAGS:
            x,*args=RAIL_TAGS[b.id]
            rack.place(b,'Strip',shift_label,(x,0,*args),z=RAIL_Z)
        if b.role not in NO_LABEL:
            label(rack,b)
        if b.role in CHANNELS:
            channel_numbers(rack,b)
        for s,key in ((-1,'_L'),(1,'_R')):
            if b.crt or (s==1 and b.id in EXTRA_MATRIX):
                rack.place(b,'Matrix',matrix,(i%9,b.role,s),x=s*SIDE_X,side=key)
            elif n_spare<SCHEDULE["Spares"] and (s<0 or i>33):
                rack.place(b,'Spares',spare,(SPARE_KINDS[n_spare],),x=s*SIDE_X,side=key)
                n_spare+=1
            else:
                style=SIDE_BLANKS.get((b.id,s),0)
                rack.place(b,'Blank',unassigned,(('Mint','Panel','Old')[i%3],style),x=s*SIDE_X,side=key)
            if (b.id,s) in BLANK_TAGS:
                rack.place(b,'Tag',shift_label,BLANK_TAGS[b.id,s],x=s*SIDE_X,side=key)
        if len(b.crt)<2:
            if not b.crt:
                auxiliary(rack,b)
            else:
                rack.place(b,'Single',single,(b.id in FRESH,rack.num.get('Single',0)))
            for s,key in ((-1,'_L'),(1,'_R')):
                rack.place(b,'Latch',latch,(n_handle in WORN,),x=s*382,side=key)
                n_handle+=1
    diff={k:(n,rack.num[k]) for k,n in SCHEDULE.items() if rack.num[k]!=n}
    if diff:
        print('KEYSETS quantity changes (planned, built)',diff)
    polygons=sum(len(me.polygons) for me in rack.meshes.values())
    print('KEYSETS',polygons,'unique mesh polygons,',rack.num['Powered'],'lit lenses')
    return dict(rack.num)
