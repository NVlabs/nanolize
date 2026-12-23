"""White transfer on the fold-down DSKY index. A reconstruction of the
column format in LOOK 28, with English abbreviations at about 1.2 mm cap
height. This is an opaque material mask generated once, packed on build.
"""
import bpy
import numpy as np
import shared as sh

WIDTH, HEIGHT = 2070, 1500
COLS = (0,1,2,3)
# Tiny 5x7 engraved capitals. Independent from the panel's electroluminescence.
GLYPHS = {
    'A': (14,17,17,17,31,17,17), 'B': (30,17,17,30,17,17,30),
    'C': (14,17,16,16,16,17,14), 'D': (30,17,17,17,17,17,30),
    'E': (31,16,16,30,16,16,31), 'F': (31,16,16,30,16,16,16),
    'G': (14,17,16,23,17,17,15), 'H': (17,17,17,31,17,17,17),
    'I': (14,4,4,4,4,4,14),      'J': (1,1,1,1,1,17,14),
    'K': (17,18,20,24,20,18,17), 'L': (16,16,16,16,16,16,31),
    'M': (17,27,21,21,17,17,17), 'N': (17,25,21,21,19,17,17),
    'O': (14,17,17,17,17,17,14), 'P': (30,17,17,30,16,16,16),
    'Q': (14,17,17,17,21,18,13), 'R': (30,17,17,30,20,18,17),
    'S': (15,16,16,14,1,1,30),   'T': (31,4,4,4,4,4,4),
    'U': (17,17,17,17,17,17,14), 'V': (17,17,17,17,17,10,4),
    'W': (17,17,17,21,21,21,10), 'X': (17,17,10,4,10,17,17),
    'Y': (17,17,10,4,4,4,4),     'Z': (31,1,2,4,8,16,31),
    '0': (14,17,19,21,25,17,14), '1': (4,12,4,4,4,4,14),
    '2': (14,17,1,2,4,8,31),     '3': (30,1,1,14,1,1,30),
    '4': (2,6,10,18,31,2,2),     '5': (31,16,16,30,1,1,30),
    '6': (14,16,16,30,17,17,14), '7': (31,1,2,4,4,8,8),
    '8': (14,17,17,14,17,17,14), '9': (14,17,17,15,1,1,14),
    '-': (0,0,0,31,0,0,0),       '/': (1,1,2,4,8,16,16),
    '+': (0,4,4,31,4,4,0),       '.': (0,0,0,0,0,0,4)
}

# No scheduled flight values on a preprinted card. Abbreviated register
# formats from FACTS 229–252. Read down each column.
COLUMNS=(
"""01  DISPLAY REG 1               OCT
02          REG 2               OCT
03          REG 3               OCT
04          REG 1 AND 2         OCT
05          REG 1 2 AND 3       OCT
06          DECIMAL
-
11  MONITOR REG 1               OCT
12          REG 2               OCT
13          REG 3               OCT
14          REG 1 AND 2         OCT
15          REG 1 2 AND 3       OCT
16          DECIMAL

21  LOAD    REG 1
22          REG 2
23          REG 3
24          REG 1 AND 2
25          REG 1 2 AND 3
-
32  RECYCLE
33  PROCEED
34  TERMINATE
35  TEST LIGHTS
37  CHANGE PROGRAM
57  ACCEPT RADAR DATA

/KEYBOARD
VERB   FUNCTION
NOUN   DATA
ENTR   ENTER
PRO    PROCEED
CLR    CLEAR
RSET   RESET
+      POSITIVE
-      NEGATIVE""",
"""09  ALARM CODES                OCT
    FIRST REGISTER
    SECOND REGISTER
    THIRD REGISTER

20  CDU ANGLES
    X  Y  Z                    DEG
36  TIME
    HOURS                      HR
    MINUTES                    MIN
    SECONDS                    SEC
-
60  LANDING
    HORIZONTAL VELOCITY        FPS
    VERTICAL VELOCITY          FPS
    ALTITUDE                   FT

63  BRAKING
    VELOCITY                   FPS
    VERTICAL VELOCITY          FPS
    ALTITUDE                   FT

64  APPROACH
    TIME / LPD                 DEG
    VERTICAL VELOCITY          FPS
    ALTITUDE                   FT
-
68  LANDING RADAR
    SLANT RANGE                N MI
    TIME TO GO                 M S
    DELTA H                    FT

/UNITS
DEG   DEGREES
FPS   FEET PER SECOND
N MI  NAUTICAL MILES""",
"""05 / 09        ALARM REGISTERS
-
      VERB           05
      NOUN           09
      ENTR

R1    ALARM CODE
R2    ALARM CODE
R3    ALARM CODE
-
      PROGRAM
      RESTART
      TRACKER
      ALT
      VEL

/EXECUTIVE
1201  NO VAC AREAS
1202  NO CORE SETS

/STATUS
UPLINK ACTY
NO ATT
STBY
KEY REL
OPR ERR

/COMPUTER ACTIVITY
COMP ACTY
PROG
VERB / NOUN
R1
R2
R3""",
"""P63  BRAKING
     V16 N68    RADAR
     V06 N63    VELOCITY
-
P64  APPROACH
     V06 N64    LPD
     R1         TIME / ANGLE
     R2         VERTICAL RATE
     R3         ALTITUDE
-
P66  LANDING
     V06 N60
     R1         HORIZONTAL VEL
     R2         VERTICAL RATE
     R3         ALTITUDE

/GUIDANCE
PGNS            AUTO
                ATT HOLD
AGS             AUTO
                ATT HOLD

/ATTITUDE
ROLL
PITCH
YAW

/RADAR
LANDING RADAR
ALT / VEL
RENDEZVOUS RADAR
NO TRACK"""
)


def print_transfer(k):
    page=np.zeros((HEIGHT,WIDTH),dtype=np.float32)
    chars={c:np.repeat(np.repeat(((np.array(v)[:,None]>>np.arange(4,-1,-1)) & 1).astype(np.float32),2,0),2,1)
           for c,v in GLYPHS.items()}
    for i in COLS:
        u=55+i*490
        page[130:133,u+18:u+473]=.55
        for row,ln in enumerate(COLUMNS[i].splitlines()):
            v=159+35*row
            if ln=='-':
                page[v+7:v+9,u+26:u+455]=.5
                continue
            title=ln.startswith('/')
            line=ln.lstrip('/')
            x=u+25 if not title else u+245-6*len(line)
            for j,c in enumerate(line):
                if not c.isspace():
                    px=x+j*12
                    page[v:v+14,px:px+10]=chars[c]*(1 if title or j<2 else .74)
    im=bpy.data.images.new('CABIN_Guidance index',width=WIDTH,height=HEIGHT,alpha=False)
    im.colorspace_settings.name='Non-Color'
    # +Y toward the reader on the deployed shelf, +X to their left.
    rgba=np.empty((HEIGHT,WIDTH,4),dtype=np.float32)
    rgba[:,:,:3]=page[:,::-1,None]
    rgba[:,:,3]=1.
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    mat=k.mat('Phenolic reference','252827',.07,.58,noise=325,bump=.000092)
    t=mat.node_tree
    uv=t.nodes.new('ShaderNodeTexCoord')
    uv.location=(-917,512)
    mask=t.nodes.new('ShaderNodeTexImage')
    mask.image=im
    mask.location=(-709,512)
    mask.extension='EXTEND'
    mix=t.nodes.new('ShaderNodeMixRGB')
    mix.inputs[1].default_value=sh._rgba('202322')
    mix.inputs[2].default_value=sh._rgba('A2A69A')
    mix.location=(-352,394)
    t.links.new(uv.outputs['Generated'],mask.inputs[0])
    t.links.new(mask.outputs[0],mix.inputs[0])
    t.links.new(mix.outputs[0],t.nodes['Principled BSDF'].inputs['Base Color'])
    return mat
