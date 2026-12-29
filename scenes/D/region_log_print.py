"""Ink plates. Coordinates in millimetres from the centre, y up.
All printing is in UV space on the leaf, including the part which turns over.
The channels are rule blue, ribbon black and pencil respectively.
"""
from math import sin, cos, pi, radians, asin, sqrt
import numpy as np
import bpy
import base

SEED = 3761050
RES = 20          # type, rules and pencil, texels/mm
WEAR_RES = 13
WAX_RES = 11
WAX_SCRAPES = 44
MAP_RES = 10
NOTE_HEIGHT = base.NOTE_H*1000
REGISTER = ((-93.1,59.65),(97,-66))
HEADINGS = ((-70,'CAP'),(-39,'TU'),(1,'ÉCART'))
ERASURE_TRACES = 16
MAP_HACHURES = 63
DIVERSION_FIELDS = ((44.5,'NIAMEY',13.48,2.17),(75.5,'TAMANRASSET',22.81,5.45))
ROWS = 10
FIBRE_COUNT = 6360
GUTTER_FIBRES = 336       # included in FIBRE_COUNT
CHECK_LOADS = (.92,.66,.74)   # graphite pressure, nearest the note first
NOTE_LOADS = (1.06,1.11,1.14,1.13,1.085)
ROW_STEP = 12
RULES = (-84, -56, -22, 29, 60, 91, 91.9)
ROW_V = [(4-i)*ROW_STEP for i in range(ROWS)]
W, H = base.LOG_W*1000, base.LOG_H*1000


CHART_WH=(255.,176.)
CHART_TINT=(.584,.728,.774)
CHART_SEED=37620


# The old clip left this crescent a few mm towards the centre of the sheet.
CLIP_PRINT=(48.3,66.5)
BURNISH=((-92.6,-12.9,7.5,9.9,-.59),(33.,-15.7,7.92,10.5,.87))
CRUMBS=((-29.29,8.91,.241),(-29.105,8.06,.13),(-29.76,4.84,.17))


def spline(points, n=5):
    """Interpolating cubic. Radius and density, when present, travel with the pen."""
    p = np.array([points[0], *points, points[-1]], dtype=np.float64)
    a,b,c,d = (p[i:i+len(points)-1,None,:] for i in range(4))
    t = (np.arange(n)/n)[None,:,None]
    q = b + .5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(-a+3*b-3*c+d)))
    return np.vstack([q.reshape(-1,p.shape[-1]), p[-1]])


class Plate:
    def __init__(self, w=W,h=H,res=RES,seed=SEED):
        self.w,self.h,self.res=w,h,res
        self.rng=np.random.default_rng(seed)
        self.nx,self.ny=round(w*res),round(h*res)
        self.x=(np.arange(self.nx,dtype='f')+.5)/res-w*.5
        self.y=(np.arange(self.ny,dtype='f')+.5)/res-h*.5
        self.ink=np.zeros((self.ny,self.nx,4),dtype='f')
        self.ink[:,:,3]=1

    def rect(self,x0,y0,x1,y1,channel):
        left=max(0,int((x0+self.w*.5)*self.res))
        right=max(0,int((x1+self.w*.5)*self.res+1))
        bottom=max(0,int((y0+self.h*.5)*self.res))
        top=max(0,int((y1+self.h*.5)*self.res+1))
        return (self.ink[bottom:top,left:right,channel],
                self.x[None,left:right], self.y[bottom:top,None])

    def stroke(self,points,thick=.2,density=.8,ch=0):
        last=None
        for p in points:
            if len(p)==2:
                x,y=p
                r,o=thick/2,density
            else:
                x,y,r,o=p
            if last is not None:
                u,v,R,D=last
                pad=max(r,R)+1/self.res
                mask,U,V=self.rect(min(u,x)-pad,min(v,y)-pad,max(u,x)+pad,max(v,y)+pad,ch)
                a,b=U-u,V-v
                dx,dy=x-u,y-v
                t=np.clip((dx*a+dy*b)/max(.0000001,dx*dx+dy*dy),0.,1.)
                dist=np.sqrt((a-dx*t)**2+(b-dy*t)**2)
                opacity=np.clip((R+(r-R)*t-dist)*self.res+.5,0,1)*(D+(o-D)*t)
                np.maximum(mask,opacity,out=mask)
            last=x,y,r,o

    def image(self,label):
        im=bpy.data.images.new('LOG_'+label,width=self.nx,height=self.ny,
                               alpha=False,float_buffer=False,is_data=True)
        im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set(self.ink.ravel())
        im.update()
        im.pack()
        return im


# The die faces are drawn here in tenths of cap height. Short horizontal feet
# and rounded strike ends like the pica type in a mechanical office machine.
def oval(x,y,a,b,start=0,stop=360,n=16):
    return [(x+a*cos(t),y+b*sin(t)) for t in np.linspace(radians(start),radians(stop),n+1)]


def dies():
    s=spline
    g={
    '0':[s([(3.,10),(.94,9.1),(.21,6.84),(.19,3.48),(.92,1.),(3.,0.),
             (5.02,.99),(5.79,3.33),(5.8,6.94),(5.06,9.02),(3.,10)],3)],
    '1':[[(.66,8.71),(3.19,10),(3.35,10),(3.35,.38)],[(.51,0),(6.11,0)]],
    '2':[s([(0,7.75),(1.05,9.4),(3.25,10),(5.42,9.1),(5.88,7.2),(4.8,5.25),(2.47,3.03),(.04,.32)],3),
         [(0,.33),(0,0),(5.95,0),(6.06,1.5)]],
    '3':[s([(.08,8.37),(1.9,9.86),(4.32,9.72),(5.55,8.25),(5.12,6.2),(3.57,5.28),(1.94,5.14)],3),
         s([(2,5.14),(4.22,5.08),(5.78,3.86),(5.81,1.66),(3.9,.14),(1.34,.29),(-.14,1.65)],3)],
    '4':[[(4.43,.1),(4.46,10),(4.11,10),(-.47,3.2),(-.47,2.89),(6.36,2.89)],[(2.8,0),(6.05,0)]],
    '5':[[(5.5,10),(.72,10),(.46,5.52)],[(.41,1.23),(.26,1.82)],
         s([(.49,5.4),(2.56,6.3),(4.75,5.98),(5.92,4.09),(5.7,1.91),(4,.17),(1.6,.25),(-.03,1.77)],3)],
    '6':[s([(5.63,9.18),(4.46,9.95),(2.3,9.74),(.51,7.79),(-.05,4.34),(.47,1.59),(2.28,.17),
            (4.45,.34),(5.9,2.09),(5.78,4.35),(4.25,5.9),(1.96,5.86),(.05,4.13)],3)],
    '7':[[(0,8.07),(.1,10),(6.13,10)],s([(6.13,10),(3.8,6.23),(2.39,2.84),(1.81,0)],3)],
    '8':[oval(3,7.6,2.66,2.4),oval(3,2.65,3,2.67)],
    '.':[[(2.96,.25),(3.1,.75)]], '/':[[(0,-.4),(6,10.5)]],
    'A':[[(-.5,0),(2.75,10),(3.22,10),(6.7,0)],[(.6,3.5),(5.49,3.5)],[(-1.2,0),(1,0)],[(5.28,0),(7.32,0)]],
    'B':[[(-.44,10),(.94,10),(.94,0),(-.44,0)],[(1,10),(3.35,10)],oval(3.35,7.6,2.38,2.4,-90,90,8),
         [(1,5.2),(3.35,5.2)],oval(3.35,2.6,2.73,2.6,-90,90,8),[(1,0),(3.35,0)]],
    'C':[s([(6,8.6),(4.19,9.88),(2,9.57),(.4,7.66),(.16,4),(.95,1.48),(3,.02),(5.1,.55),(6.3,2.2)],3),[(6,7.68),(6,10)]],
    'D':[[(0,0),(1,0),(1,10),(0,10)],[(1,10),(2.5,10)],oval(2.5,5,3.65,5,-90,90,12),[(1,0),(2.5,0)]],
    'E':[[(-.27,0),(5.83,0),(5.83,1.8)],[(1,0),(1,10)],[(-.27,10),(5.83,10),(5.83,8.2)],[(1,5.2),(4.6,5.2)],[(4.6,4),(4.6,6.4)]],
    'G':[s([(6,8.4),(4.2,9.88),(2,9.57),(.4,7.66),(.16,4),(.95,1.48),(3,.02),(5.7,.9)],3),[(6,7.53),(6,10)],[(3.7,4),(6.5,4)],[(5.7,4),(5.7,.35)]],
    'H':[[(.65,10),(.65,0)],[(5.5,0),(5.5,10)],[(.63,5.1),(5.5,5.1)]]+ [[(x,y),(x+2.28,y)] for x in (-.5,4.36) for y in (0,10)],
    'I':[[(.56,0),(5.44,0)],[(3,0),(3,10)],[(.56,10),(5.44,10)]],
    'L':[[(-.15,10),(3,10)],[(1.3,10),(1.3,0)],[(-.15,0),(6,0),(6,2.3)]],
    'M':[[(0,0),(0,10),(2.92,3.64),(6,10),(6,0)],[(-1,10),(0,10)],[(6,10),(7,10)],[(-1,0),(.9,0)],[(5,0),(7,0)]],
    'N':[[(.5,0),(.5,10),(5.75,0),(5.75,10)],[(-.76,10),(.5,10)],[(4.45,10),(7,10)],[(-.77,0),(1.76,0)]],
    'O':[oval(3,5,3.37,5)],
    'P':[[(-.32,0),(2.67,0)],[(1,0),(1,10)],[(-.32,10),(3.34,10)],oval(3.34,7.39,2.73,2.61,-90,90,9),[(1,4.78),(3.34,4.78)]],
    'R':[[(2.76,4.78),(5.84,0),(6.85,0)]],
    'S':[s([(5.63,7.8),(4.74,9.44),(2.7,10),(.78,9.14),(.22,7.3),(1.5,5.7),(4.83,4.31),
            (5.94,2.53),(5.21,.89),(2.96,.06),(1.2,.6),(.06,1.95)],3),[(.06,.1),(.06,2.5)],[(5.63,7.8),(5.63,10)]],
    'T':[[(0,7.95),(0,10),(6,10),(6,7.95)],[(3,10),(3,0)],[(1.15,0),(4.85,0)]],
    'U':[[(-.53,10),(1.61,10)],[(4.51,10),(6.64,10)],[(.5,10),(.5,2.73)],oval(3.04,2.73,2.54,2.73,180,360,9),[(5.58,2.73),(5.58,10)]],
    'V':[[(0,10),(3,0),(6,10)],[(-1,10),(1,10)],[(5,10),(7,10)]],
    'Y':[[(-.36,10),(3,5),(6.1,10)],[(3,5),(3,0)],[(1.46,0),(4.54,0)],[(-1,10),(1,10)],[(5,10),(7,10)]]}
    g['R']+=g['P']
    g['É']=g['E']+[[(2.7,11.7),(4.5,13.18)]]
    g['9']=[[(6-x,10-y) for x,y in line] for line in g['6']]
    return g

DIES = dies()


def type_line(p,string,x,y,height,pitch,density=.9,ch=1,bold=.119,
              slope=0,skip=None,bounce=None):
    """Strike each key separately so a worn slug has its own faults."""
    r=p.rng
    for i,glyph in enumerate(string):
        if glyph==' ': continue
        dx=(i-(len(string)-1)*.5)*pitch
        X=x+dx+r.normal()*.054
        Y=y+dx*slope+r.normal()*.079
        a=.014*r.normal()-slope
        h=height/10
        is_key=ch==1 and height>=2.25 and glyph.isdigit()
        w=h*(.996 if is_key else 1.04)
        wt=height*bold*r.uniform(.887,1.12)
        D=density*r.uniform(.87,1.075)
        if glyph in '68': D*=.948
        # The same slugs strike slightly high or low each time. They
        # carry a wider face on the stems than across the shoulders.
        if is_key:
            if skip==i:
                wt*=.84
                D*=.55
            if bounce==i:
                Y+=.113
                D*=.93
            Y+=h*(.21,-.04,.08,-.07,-.05,.035,-.04,-.15,0.,-.18)[int(glyph)]
            a+=(.009,-.02,.012,0.,.016,-.013,.003,0.,.003,-.007)[int(glyph)]
        for path in DIES[glyph]:
            trace=[]
            for j,(u,v) in enumerate(path):
                rad=wt*.5
                force=D
                if is_key:
                    left,right=path[max(0,j-1)],path[min(len(path)-1,j+1)]
                    dx,dy=right[0]-left[0],right[1]-left[1]
                    stem=dy*dy/(dx*dx+dy*dy+.0001)
                    rad*=.89+.235*stem
                    if glyph=='1' and j==2: rad*=1.16
                    if glyph=='5' and u<.7 and v<2.: rad*=1.3
                    force*=.971+.064*stem
                trace.append((X+w*(u-3+a*(v-5)),Y+h*(v-5-a*(u-3)),rad,force))
            p.stroke(trace,ch=ch)
            if bounce==i:
                # Ghost of one particular key as it rebounds. The projected
                # displacement is small compared with the carriage pitch.
                p.stroke([(u+.161+.048*(v-Y),v-.201,r*.952,d*.625)
                          for u,v,r,d in trace],ch=ch)


def rules(p):
    for i,x in enumerate(RULES):
        for b,t in ((-66,17.33),(19.8,64.8)) if i==1 else [(-66,64.8)]:
            p.stroke([(x,b),(x,t)],.184 if i in (0,3,5) else .143,.72)
    for j in range(ROWS+1):
        y=54-j*ROW_STEP
        w=.27 if j==0 else .132
        # Blank the narrow column where the lead travels.
        stops=[(-84,16.9),(25.6,91.9)]
        if j==3: stops=[(-84,-29.4),(-27.1,16.9),(25.6,91.9)]
        if j==8: stops=[(-84,16.9),(25.6,44.6),(47.1,91.9)]
        for a,b in stops:
            p.stroke([(a,y),(b,y)],w,p.rng.uniform(.59,.76))
    for x,y in REGISTER:
        p.stroke([(x-1.7,y),(x+1.7,y)],.16,.61)
        p.stroke([(x,y-1.1),(x,y+1.1)],.16,.61)
    # A short, uneven bite at the three worn interruptions of the stencil.
    for x,y,w,h in ((-56,18.56,.55,2.6),(-28.3,18,2.1,.57),(45.77,-42,2.25,.61)):
        mask,X,Y=p.rect(x-2*w,y-2*h,x+2*w,y+2*h,0)
        s=np.maximum(abs(X-x)/w,abs(Y-y)/h)
        mask*=np.clip(s-.37+p.rng.normal(.05,.079,s.shape),.02,1)
    # Fine ribbon ink scatter along the long rules only.
    for y in [54-j*ROW_STEP for j in range(ROWS+1)]:
        mask,X,Y=p.rect(-86,y-.38,94,y+.38,0)
        n=p.rng.standard_normal(mask.shape,dtype='f')
        mask*=np.clip(.986+.171*n+.143*blur(n),.24,1.22)
        mask+=.12*blur(mask)
        np.clip(mask,0,1,out=mask)
    # The narrow slot in the stencil leaves a fringe of ink at the
    # ends, especially where the edge of the screen has lifted.
    for i in range(11):
        y=54-i*ROW_STEP
        for edge,sign in ((16.9,1),(25.6,-1)):
            mask,X,Y=p.rect(edge-1.5,y-.36,edge+1.5,y+.36,0)
            dust=p.rng.standard_normal(mask.shape,dtype='f')
            d=sign*(edge-X)+p.rng.uniform(.08,.86)
            mask*=np.clip(.116+.829*d+.143*dust,.065,1)
            p.stroke([(edge,y),(edge+sign*p.rng.uniform(.09,.58),y+p.rng.uniform(-.092,.092))],
                     .08,p.rng.uniform(.09,.48))
    p.rng=np.random.default_rng(SEED+19)


def diversion(i,lat,lon):
    # Great-circle nm from the reconstructed positions near 10:47 and 10:53:30.
    dy=(i-1)/6.5
    a,b=map(radians,(20.6-.2*dy,-11.1+2.1*dy))
    u,v=map(radians,(lat,lon))
    return round(2*3440.065*asin(sqrt(sin(.5*(a-u))**2+cos(a)*cos(u)*sin(.5*(b-v))**2)))


def typescript(p):
    for x,t in HEADINGS:
        type_line(p,t,x,59.55,2.82,3.0,.89,bold=.134)
    for x,t,_,_ in DIVERSION_FIELDS:
        type_line(p,t,x,60.9,1.98,2.18,.75)
        type_line(p,'NM',x,57.3,1.36,1.68,.68)
    type_line(p,'VOL 376',-72.3,69,1.96,2.25,.65)
    type_line(p,'30/06/73',-43,69.1,1.84,2.11,.62)
    # Hand-feed the printed form through the platen. Same track and
    # same typebar faults throughout. There is a return shift between
    # rows 3 and 4, then the feed creeps upwards. Passes across the
    # sheet share their baseline errors. Individual tab stops have play.
    feed=(.23,.43,.12,-.37,-.16,.08,.47,.28,-.18,-.35)
    load=(.55,.693,.436,.655,.538,.662,.475,.56,.63,.472)
    carriage=(-.34,-.52,-.285,.49,.145,.37,.44,-.405,-.39,-.21)
    time_load=(.64,.836,.75,.81,.945,.66,.74,.606,.76,.589)
    pitch_err=(.010,.017,-.012,-.014,.006,.023,-.009,-.004,.019,.016)
    stops=np.random.default_rng(SEED+376)
    for i,y in enumerate(ROW_V):
        v=feed[i]+y
        drift=carriage[i]
        angle=pitch_err[i]
        type_line(p,'%03d'%base.TRACK,-71.27+drift,v,2.57,2.54,load[i],
                  slope=angle,skip=2 if i==3 else None,bounce=1 if i==1 else None)
        type_line(p,'10 %02d'%(46+i),-38.74+drift+stops.uniform(-.33,.31),
                  v+stops.uniform(-.22,.21),2.95,2.78,time_load[i],
                  slope=angle*.75,bounce=4 if i==3 else None)
        for x,_,a,b in DIVERSION_FIELDS:
            type_line(p,'%4d'%diversion(i,a,b),x+drift+stops.uniform(-.51,.47),
                      v-.2+stops.uniform(-.37,.33),2.26,2.33,
                      stops.uniform(.51,.743),slope=stops.uniform(-.02,.02))
    # Two partial shadows from a carbon which crept under the diagonal
    # fold. Pressure on one side of the sheet falls off partway across.
    for t,x,y in (('10 48',-38.3,23.58), ('096',-71.,-36.42)):
        layer,xx,yy=p.rect(x-10,y-2.3,x+10,y+2.3,1)
        before=layer.copy()
        type_line(p,t,x,y,2.95 if len(t)>3 else 2.57,2.78 if len(t)>3 else 2.54,
                  .162 if len(t)>3 else .285,slope=-.033)
        layer[:]=before+(layer-before)*np.clip(.77+.104*(xx-x)-.142*(yy-y),.12,1.2)
    for y in ROW_V+[59.5,69]:
        for x,half in ((-70,7),(-39,11),(1,10),(44,10),(75,14)):
            if x==1 and y!=59.5: continue
            edge=4.8 if y==59.5 else 3.15
            mask,X,Y=p.rect(x-half,y-edge,x+half,y+edge,1)
            # Uneven transfer from the woven ribbon, with a faint fringe in
            # the nap of the sheet. A single exhausted patch in the ribbon.
            n=p.rng.standard_normal(mask.shape,dtype='f')
            tilt=p.rng.uniform(-.047,.047)
            roll=np.sin((Y-y+(X-x)*tilt)*2.1+p.rng.uniform(-2,2))
            silk=np.cos((X+.29*Y)*29)*np.sin((Y-.34*X)*32)
            fiber=np.clip(.987+.127*n+.241*blur(n)+.115*roll+.086*silk,.26,1.29)
            if y==12 and x==-39:
                fiber*=1-.76*np.exp(-((Y-y-.13)*3.2)**2-((X+40)/7)**2)
            pressure=blur(mask)
            # Wide transfer at the base of the 1, occasional missing fibres
            # through a dry stroke. Slight ink wicking, no blur of the form.
            residue=pressure*.38*np.clip(1-mask,0,1)
            squeeze=.283*np.maximum(0,np.roll(mask,(1,1),(0,1))-mask)*np.clip(fiber,0,1)
            mask[:]=np.clip((mask+residue+squeeze)*fiber,0,1)
            # A tiny fringe beside the ink where the cloth touched the
            # tooth of the paper. Occasional dots outside the type face.
            lint=np.maximum(0,n-1.52)*blur(pressure,16)
            mask[:]=np.clip(mask*.77+.23*blur(mask)+.53*lint,0,1)


# Pen position, radius and pressure, in order of writing. A second pass
# crosses the horizontal of the four. One unit of width is one millimetre.
NOTE_STROKES = (
    [(-8.99, 2.85,.114,.62),(-9.12,2.67,.24,.89),(-9.28,1.74,.317,.94),
     (-9.46,.21,.344,.91),(-9.51,-1.24,.353,.97),(-9.56,-2.45,.299,.83),
     (-9.48,-3.06,.184,.67),(-9.29,-3.29,.07,.22)],
    [(-13.45,-.31,.111,.29),(-12.86,-.28,.255,.78),(-11.26,-.16,.331,.91),
     (-9.91,-.04,.358,.95),(-7.76,.155,.296,.84),(-6.99,.22,.26,.74),
     (-6.47,.253,.165,.47),(-6.03,.363,.032,.18)],
    [(-.44,4.09,.128,.58),(-.34,3.83,.23,.98),(-.61,3.27,.326,.94),
     (-1.56,1.9,.34,1.),(-3.88,-.89,.324,.98),(-4.36,-1.42,.257,1.),
     (-4.04,-1.54,.277,.98),(-3.16,-1.43,.331,.98),(-1.71,-1.24,.302,.967),
     (.42,-1.16,.298,.86),(2.06,-1.09,.322,.96),(3.42,-.9,.275,.8),(4.05,-.79,.174,.64),(4.58,-.68,.049,.27)],
    [(1.87,2.56,.12,.53),(1.69,2.07,.286,.963),(1.48,1.31,.343,.98),(1.23,.27,.397,.99),
     (1.07,-1.04,.342,.93),(1.01,-2.45,.379,.97),(1.12,-3.55,.321,.92),
     (1.27,-4.02,.202,.76),(1.51,-4.17,.069,.32)],
    [(11.24,-.33,.045,.17),(11.23,.11,.154,.53),(10.92,.39,.237,.72),
     (10.46,.57,.261,.85),(9.82,.55,.26,.84),(9.25,.33,.267,.87),
     (8.83,-.11,.296,.97),(8.72,-.49,.31,.99),(8.81,-.91,.306,.95),
     (9.36,-1.34,.295,.89),(10.08,-1.81,.326,.89),(10.38,-2.38,.316,.99),
     (10.26,-2.98,.299,.9),(9.68,-3.53,.289,.88),(8.77,-3.84,.26,.77),
     (7.99,-3.8,.251,.79),(7.47,-3.49,.208,.69),(7.39,-3.1,.129,.56),
     (7.81,-2.76,.039,.18)]
)
CHECKS = (
    [(16.65,13.15,.058,.24),(17.13,13.16,.134,.65),(18.13,12.07,.196,.79),
     (18.76,10.83,.237,.93),(19.03,10.56,.246,.97),(19.9,11.29,.208,.78),
     (22.03,13.04,.159,.68),(23.7,13.94,.125,.56),(25.42,14.49,.029,.11)],
    [(20.4,23.76,.09,.27),(21.47,22.94,.153,.74),(22.02,22.27,.166,.81),
     (22.26,22.19,.198,.87),(22.58,23.14,.187,.75),(23.31,24.85,.17,.77),
     (24.38,26.23,.118,.47),(24.62,26.61,.027,.13)],
    [(17.32,36.1,.026,.18),(18.51,35.62,.154,.67),(19.41,34.93,.202,.77),
     (20.19,34.11,.213,.89),(20.52,34.53,.193,.84),(21.35,36.52,.233,.71),
     (23.04,38.89,.199,.66),(24.44,40.19,.03,.21)]
)


def blur(a,n=1):
    """Binomial, three taps each way. Used on local masks with blank borders."""
    for i in range(n):
        for dim in (0,1):
            a=.5*a+.25*(np.roll(a,1,dim)+np.roll(a,-1,dim))
    return a


def graphite(p,points,load=1):
    """Deposit a wide swath of graphite grains, broken up by the paper.
    Follow the worn side of a sharpened tip as well as its point. Each
    ridge trails its own line, thinning and losing pressure independently.
    """
    rng=p.rng
    xy=spline(points,n=10)
    t=np.r_[0.,np.cumsum(np.hypot(*np.diff(xy[:,:2],axis=0).T))]
    d=np.linspace(0,t[-1],int(t[-1]*16)+1)
    x,y,r,pressure=[np.interp(d,t,v) for v in xy.T]
    theta=np.unwrap(np.arctan2(np.gradient(y),np.gradient(x)))
    nx,ny=-np.sin(theta),np.cos(theta)
    def change(period):
        c=np.linspace(0,d[-1],int(d[-1]/period)+2)
        return np.interp(d,c,rng.normal(0.,1.,len(c)))
    drift=.031*change(.8)+.009*change(.21)+.006*change(.106)
    x+=nx*drift
    y+=ny*drift
    r=r*np.maximum(.4,1.+.064*change(.61)+.034*change(.2))
    # On the upstroke the edge of the lead catches, then skips across
    # the fibres. Deeper, darker at the bottom of the four.
    direction=np.sin(theta)
    # A bevel worn onto the point makes a lighter facet to one side.
    # The pressure and breadth vary differently as the lead changes angle.
    bearing=np.cos(theta-.45)
    pressure=load*pressure*np.clip(.827-.135*direction+.185*change(1.11)+.06*change(.27),.225,1.21)
    r*=1.097-.049*bearing
    bite=np.clip(.66-.29*bearing+.29*change(2.18),.23,1.15)
    mask,U,V=p.rect(x.min()-1,y.min()-1,x.max()+1,y.max()+1,2)
    deposit=np.zeros_like(mask)
    # A thin band of exposed paper on the weaker side, where the pencil
    # flattened. The grain at the very rim runs out before the centre does.
    track=.074*change(1.53)
    # A worn facet has a broad smearing face and a few distinct ridges.
    # The light gaps between them run along the travel of the pencil.
    for fraction,rad,gain in ((-.035,.943,.373),(-.809,.21,.594),(-.518,.154,.87),
                              (-.124,.164,1.012),(.258,.315,2.157),(.714,.161,.74),
                              (.912,.099,.61),(-1.119,.085,.22)):
        a=(fraction+track)*r+.009*change(.32)
        strength=pressure*gain*np.maximum(.034,1.+.212*change(.86)+.075*change(.3))
        if rad>.9:
            strength*=np.clip(.962+.47*change(1.22),.24,1.53)
        if fraction<-.3:
            strength*=bite
        if abs(fraction)>.7:
            strength*=np.clip(1.+.68*change(.58),0.,1.12)
        swathe=np.zeros_like(mask)
        for cx,cy,b,o in zip(x+nx*a,y+ny*a,r*rad,strength):
            j=int((cy-V[0,0])*p.res)
            i=int((cx-U[0,0])*p.res)
            pad=max(2,int(1.35*b*p.res)+2)
            v=slice(j-pad,j+pad+1)
            u=slice(i-pad,i+pad+1)
            q=((U[:,u]-cx)**2+(V[v]-cy)**2)/max(b*b,.0025)
            coverage=np.clip((1.38-q)*.93,0.,1.)*o
            np.maximum(swathe[v,u],coverage,out=swathe[v,u])
        deposit+=swathe
    n=rng.standard_normal(deposit.shape,dtype='f')
    tooth=np.clip(.982+.264*n+.535*blur(n,2),.107,1.41)
    depth=np.power(deposit,.88)*tooth
    if load>1:
        # A tiny furrow down the length of the heavier strokes. Keep the
        # dark ridge on its right, where the worn point has dug in.
        score=np.zeros_like(depth)
        groove=.41+.128*np.sin(2.31*d+theta)+.052*np.cos(5.4*d)
        for cx,cy,b,wt in zip(x-groove*r*nx,y-groove*r*ny,r,pressure):
            if b<.19: continue
            i,j=int((cx-U[0,0])*p.res),int((cy-V[0,0])*p.res)
            v,u=slice(j-4,j+5),slice(i-4,i+5)
            s=score[v,u]
            q=((U[:,u]-cx)**2+(V[v]-cy)**2)/(.039+.063*b)**2
            np.maximum(s,np.exp(-q)*min(1.,wt*1.23),out=s)
        # Soft lead closes the furrow in patches. The length and pitch
        # depend on the turn of the point, breaking up the double edge.
        skips=np.clip(.46+2.53*blur(n,9)+.39*np.sin(3.36*U+2.53*V)
                      +.31*np.cos(1.41*U-1.93*V),0.,1.)
        depth*=1.115*(1-.786*score*skips)
    # Pressure at a crossing fills the hollows. Very faint carried graphite
    # beside each stroke, with small loose crumbs under the turn.
    dye=1-np.exp(-1.913*depth)
    smear=.215*blur(dye,17)+.084*blur(np.roll(dye,(6,-7),axis=(1,0)),68)
    mask[:]=1-(1-mask)*(1-dye)*(1-smear)


def erased(p):
    """A few picked-out fragments in the tooth after an oblique wipe."""
    mask,x,y=p.rect(-16,7.5,13,16.5,2)
    dry=p.rng.standard_normal(mask.shape,dtype='f')
    rub=np.clip(.77+blur(dry,5)*2.62+.25*dry,.025,1.45)
    for a,b,c in ((-2.7,11.85,6.75),(-1.64,12.57,5.08),(.01,10.78,4.2)):
        mask+=np.exp(-((x-a)/c)**2-((y-b-.077*x)/1.12)**2)*rub*.043
    p.stroke(spline([(-5,11.54),(-4.74,11.83),(-2.34,11.97),(-1.32,12.17)]),.32,.22,2)
    p.stroke(spline([(1.54,13.24),(2.66,13.54),(3.52,12.68),(2.3,11.86)]),.31,.174,2)
    mask*=rub
    for j in range(ERASURE_TRACES):
        u,v=p.rng.normal(-1,3),p.rng.normal(11.9,.83)
        p.stroke([(u,v),(u+p.rng.uniform(.56,3.57),v+.063)],.059,p.rng.uniform(.09,.25),2)


def wiped_lead(p):
    """Material pushed into the tooth outside a wiped-out number, then
    dragged down the page beside the note by the heel of the writing hand.
    Keep one side of the mark clean. The rubbed area is directional, in
    successively shorter passes of the eraser.
    """
    r=p.rng
    a,x,y=p.rect(-18,7.5,17,17.85,2)
    grain=r.standard_normal(a.shape,dtype='f')
    rough=blur(grain,8)
    drag=y-.125*x+.031*np.sin(x*2.3)+.097*rough
    scuffs=rough*1.8+grain*.25+blur(grain,56)*3.1
    traces=np.zeros_like(a)
    for i in range(48):
        u=r.normal(.3,3.57)
        v=r.normal(11.83,.706)
        traces+=np.exp(-((x-u)/r.uniform(.61,4.92))**2-
                       ((drag-v)/r.uniform(.032,.29))**2)*r.uniform(.017,.115)
    # What is left of the earlier entry. The rubber has taken out its
    # centre, with a little more lead surviving at either end of the wipe.
    p.stroke(spline([(-3.35,13.36),(-3.84,12.69),(-4.17,11.45),(-4.46,10.32)]),.325,.259,2)
    p.stroke(spline([(3.12,12.26),(2.47,11.87),(3.27,11.13),(2.9,10.24),
                     (1.77,9.86),(.91,10.25)]),.32,.324,2)
    old=np.exp(-((x+.8)/7.65)**2-((drag-12)/1.68)**2)
    keep=1-.88*np.exp(-((x+.97)/4.25)**2-((drag-11.95)/.81)**2)
    # A hard rubber travels out of the number and skips as it changes
    # direction. Preserve the deep troughs at the ends of the old strokes.
    ridges=np.zeros_like(a)
    for b,slope,span,cut in ((11.4,.105,5.6,.81),(11.74,.082,4.9,.62),
                             (12.46,.089,6.1,.73),(12.73,.127,3.7,.69)):
        d=(y-b-slope*x+.052*rough+.006*x*x)
        ridges+=cut*np.exp(-(d/.152)**2-((x+.5)/span)**4)
    remains=(1.48*a*keep+.81*traces+.062*old)*np.clip(.98+.77*scuffs,.08,1.47)
    a[:]=np.clip(remains*(1-np.minimum(.91,ridges)),0,.44)
    # Fragments caught in the paper outside the path of the rubber.
    for pts in (
            [(-5.6,11.41,.035,.07),(-5.1,11.54,.141,.33),(-4.1,11.75,.128,.19),
             (-3.14,11.87,.079,.09)],
            [(-3.38,13.62,.052,.1),(-3.57,13.26,.161,.35),(-3.82,12.5,.185,.26),
             (-4.23,11.38,.086,.09),(-4.44,10.42,.16,.32),(-4.37,10.,.052,.18)],
            [(1.31,13.25,.053,.07),(2.02,13.58,.126,.21),(3.22,13.52,.136,.25),
             (3.46,12.93,.153,.18),(2.38,11.88,.082,.1)],
            [(2.67,11.66,.085,.08),(3.32,11.21,.153,.27),(3.25,10.51,.166,.38),
             (2.24,9.83,.141,.36),(1.3,9.9,.134,.23),(.69,10.31,.052,.13)]):
        p.stroke(spline(pts),ch=2)
    a*=np.clip(1+.38*grain+.94*rough,.05,1.35)
    # A long grey drag on the working side of the sheet. The first few
    # ridges of a bent finger leave small, interrupted arcs in it.
    def sweep(cx,cy,slope,span,width,density):
        k,x,y=p.rect(cx-span*2.1,cy-span-4,cx+span*2.1,cy+span+4,2)
        n=r.standard_normal(k.shape,dtype='f')
        u=x-cx
        d=y-cy-slope*u+.0076*u*u
        bands=np.sin(13.53*(d+.098*u+.016*u*u+.1*np.sin(u*.74)+.12*blur(n,4)))
        tooth=np.clip(.78+.63*bands+.25*n+1.73*blur(n,6),0,1.7)
        cloud=(.592+.48*tooth)*np.exp(-(u/span)**2-(d/width)**2)
        trace=np.zeros_like(n)
        for _ in range(21):
            trace+=r.uniform(.063,.49)*np.exp(-((u-r.normal(-1,span*.34))/r.uniform(1.32,span))**2
                        -((d-r.normal(.0,width*.64))/r.uniform(.036,.243))**2)
        k[:]=1-(1-k)*(1-np.minimum(.39,density*(cloud+trace*tooth)))
    sweep(17.34,-3.36,-.114,12.51,1.81,.138)
    sweep(26.52,-8.15,-.131,7.72,1.19,.061)
    sweep(-9.92,10.62,.15,5.14,.74,.079)
    # Crushed granular ends and the rubbings, with a handful outside
    # the wipe. These are tens to hundreds of microns across.
    for u,v,dx,dy,n in ((2.,10.1,3.,.81,23),(-8.5,10.57,1.67,.65,18),
                         (12.,-3.6,2.93,.66,18),(19.9,10.5,1.7,.31,7),
                         (-3.51,-1.74,.91,.32,9),(1.9,-3.87,.73,.51,9)):
        for _ in range(n):
            x=r.normal(u,dx)
            y=r.normal(v,dy)
            size=r.uniform(.065,.194)
            p.stroke([(x,y),(x+size*r.uniform(.05,1.7),y+r.normal(0,.065))],
                     size,r.uniform(.19,.78),2)


def working(p):
    """A preparatory bracket beside two Niamey distances. The continental
    seven shows a difference of seventeen nautical miles in one minute.
    """
    def line(points,w=.24,d=.54):
        a=np.array(spline(points,7))
        t=np.linspace(0,1,len(a))
        weight=np.minimum(np.clip(t*5+.24,0,1),np.clip(6.1-t*6,0,1))
        q=np.c_[a+p.rng.normal(0.,.022,a.shape),
                w*.5*weight*p.rng.uniform(.76,1.16,len(a)),d*weight*p.rng.uniform(.61,1.04,len(a))]
        p.stroke(q,ch=2)
    # Box the initial two estimates together with the decrement, on
    # the basis of the printed figures before departure.
    line([(40.4,45.4),(41.98,45.07),(46.47,45.15),(51.6,45.59),(52.9,45.53)],.27,.62)
    line([(50.23,49.95),(52.97,49.85),(52.7,46.),(52.45,44.97),
          (52.86,43.42),(53.56,43.06),(52.65,42.32),(52.37,39.83),
          (51.97,35.17),(51.54,34.46),(49.18,34.53)],.192,.46)
    line([(53.47,42.75),(54.38,43.33),(55.06,44.47),(54.3,41.82),(54.02,40.85)],.274,.55)
    line([(55.92,43.7),(56.11,44.32),(58.47,44.54),(57.61,43.76),
          (56.39,41.07),(56.28,40.67)],.286,.59)
    line([(55.59,42.36),(56.91,42.4),(58.28,42.37)],.182,.475)
    line([(71.2,45.16),(73.31,45.43),(79.26,45.11),(83.3,45.24)],.18,.42)
    # A half-loop in lieu of a neat printed circle, on the other
    # diversion field. Its end comes back over the start.
    line([(74.35,26.38),(71.01,26.22),(69.36,24.09),(70.84,21.98),(75.56,21.04),
          (81.83,21.76),(83.71,23.84),(82.5,25.78),(77.31,26.66),(71.94,26.46)],.28,.54)
    # Pencilled time check along the first minute on the observation leg.
    line([(-45.21,33.28),(-43.49,33.18),(-39.42,33.53),(-34.31,33.58),
          (-31.84,33.96)],.254,.393)
    line([(-43.9,32.86),(-41.39,33.12),(-38.85,33.19)],.17,.293)
    # Two checked-off subtractions in the Tamanrasset margin.
    # 950 to 932, then to 915. Usually partly hidden by the sleeve.
    line([(93.85,42.32),(95.83,43.74),(95.28,41.19),(95.33,39.92)])
    line([(99.97,43.39),(99.03,43.86),(97.52,43.54),(97.33,42.76),
          (99.41,40.96),(98.32,39.81),(96.82,39.98),(96.69,40.89),
          (99.7,42.83),(99.48,43.61),(98.83,43.96)])
    line([(93.84,41.27),(98.03,42.41),(101.32,42.64)],.245,.64)
    line([(94.34,41.94),(97.13,41.54),(100.9,40.83)],.179,.505)
    line([(94.4,30.86),(95.32,31.36),(96.43,32.46),(95.53,29.12)])
    line([(97.4,31.31),(97.74,32.43),(100.22,32.56),(99.25,31.15),(98.1,28.98)])
    line([(97.76,30.73),(99.83,30.84)],.193,.457)
    line([(93.74,29.16),(97.81,30.26),(101.83,30.73)],.224,.59)


def repair_six(p):
    """The last key failed beside 10 49. The pencilled repair starts
    above the weak impression, with the same slant as the checks."""
    m,x,y=p.rect(-69.47,9.33,-66.5,14.61,1)
    m*=.49+.31*np.sin(2.17*y+.32*x)
    p.rng=np.random.default_rng(SEED+49)
    graphite(p,[(-66.58,13.59,.04,.29),(-66.98,13.64,.115,.59),
                (-67.96,12.96,.17,.83),(-68.79,11.77,.19,.89),
                (-68.94,10.64,.161,.71),(-68.53,10.26,.136,.75),
                (-67.71,10.54,.152,.71),(-67.21,11.27,.164,.87),
                (-67.39,11.78,.133,.71),(-68.2,11.76,.114,.54),
                (-68.96,11.04,.038,.19)],.61)


def pencil(p):
    p.rng=np.random.default_rng(SEED+4)
    erased(p)
    for i,pts in enumerate(NOTE_STROKES):
        if i==4:
            pts=[(x+.007*y+.021,y*.905-.608,r*.99,d) for x,y,r,d in pts]
        graphite(p,[(x+.272*y+1.29,y*NOTE_HEIGHT/7.85+.031*x,r*1.034,d) for x,y,r,d in pts],NOTE_LOADS[i])
    for pts,weight in zip(CHECKS,CHECK_LOADS): graphite(p,pts,load=weight)
    # A trace of the edge where the lead first digs into the paper,
    # with the faint end of the drag extending past the loaded area.
    for line in (
        [(1.36,3.88,.039,.15),(1.28,3.59,.068,.47),(.92,3.17,.075,.51),(-.82,1.41,.04,.195)],
        [(1.71,-3.93,.049,.39),(1.88,-4.05,.083,.46),(2.44,-4.12,.029,.11)],
        [(-2.79,-1.97,.057,.35),(-2.35,-2.03,.077,.49),(-1.86,-1.98,.051,.23),(-.3,-1.71,.018,.07)],
        [(-8.82,-3.24,.043,.42),(-8.65,-3.5,.067,.33),(-8.32,-3.52,.045,.11)]):
        p.stroke(spline(line),ch=2)
    # A few grains sloughed off by the point on the heaviest downstrokes.
    for x,y,n in ((1.59,-3.03,10),(-3.24,-1.51,6),(-8.97,-1.86,7),(10.49,-2.22,5)):
        for j in range(n):
            a=x+p.rng.normal(.053,.493)
            b=y+p.rng.normal(-.173,.472)
            p.stroke([(a,b),(a+.071,b-.013)],p.rng.uniform(.041,.118),p.rng.uniform(.13,.48),2)
    p.rng=np.random.default_rng(SEED+90)
    working(p)
    wiped_lead(p)
    repair_six(p)


def print_plate():
    p=Plate()
    rules(p)
    typescript(p)
    pencil(p)
    return p.image('376 typescript and lead')


def gutter(x,y):
    return x+29.45-.019*y+.090*np.sin(y*.46)+.024*np.sin(y*2.74)+.249*np.cos(.114*y-.455)


def crossfold(x,y):
    return y+35.1-.042*x+.055*np.sin(x*.31)+.09*np.cos(x*.155)


def turnfold(x,y):
    return .785*(x+105)+.619*(74-y)-17.4


def return_fold(x,y):
    return x-55.65+.013*y+.163*np.sin(y*.151)+.11*np.cos(.072*y-.62)


def platen(x,y):
    return y-35.81+.047*x+.145*np.sin(.13*x)+.032*np.cos(.78*x)


def thumb(p,x,y,a,b,turn):
    """Broken low-relief arcs from rubbing sheet and copy together."""
    k,u,v=p.rect(x-19,y-19,x+19,y+19,slice(None))
    U=((u-x)*cos(turn)+(v-y)*sin(turn))/a
    V=((v-y)*cos(turn)-(u-x)*sin(turn))/b
    dust=p.rng.standard_normal(U.shape,dtype='f')
    r=U**2+V**2
    envelope=np.exp(-1.12*r**1.4)
    # Arches distort at the leading edge, and trail off at the edges of the pad.
    phase=V+.415*U**2-.144*V*U+.055*np.sin(3.1*U-1.68*V)+.016*blur(dust,7)
    # A whorl folded round one point of the pad. Vary ridge spacing
    # through the change of direction. Three short forked ridges.
    loop=np.sqrt((.85*U+.046*V-.09)**2+(.77*V+.173)**2+.012)
    phase=.52*phase+.59*loop
    fork=sum(np.arctan2(V-dv,U-du) for du,dv in ((.51,-.02),(-.42,.34),(.27,-.46)))
    arches=np.clip(.38+.78*np.sin(phase*b*pi/.245+fork),0,1)
    worn=np.clip(.79+.39*U+.87*blur(dust,20)+.23*np.sin(5.9*U+V),.06,1.35)
    printout=envelope*np.clip(.314+1.23*arches+.93*blur(dust,6)+.226*dust,0,1.6)
    k[:,:,0]+=printout*worn*.247+envelope*.062
    k[:,:,1]+=printout*.84
    k[:,:,2]-=printout*worn*.094


def old_folds(p):
    k,x,y=p.rect(-W/2,-H/2,W/2,H/2,slice(None))
    r=p.rng
    # Edge wear from handling, a little darker on the exposed edge.
    rim=np.minimum(W/2-np.abs(x),H/2-np.abs(y))
    wear=r.standard_normal(rim.shape,dtype='f')
    distress=np.maximum(.0,.75+.14*wear+.73*blur(wear,5))
    k[:,:,0]=(.236*np.exp(-rim/.63)+.188*np.exp(-rim/5.9))*distress
    k[:,:,2]=.5
    for i,(distance,fac) in enumerate(((gutter(x,y),.86),(crossfold(x,y),.88),(turnfold(x,y),.82))):
        fade= .66+.24*np.sin(y*.222+x*.064)+.1*np.sin(y*.15+x*.453)
        d=distance+.046*wear
        trap=(np.exp(-abs(d)/2.44)*.116+.318*np.exp(-((d+.12)/.246)**2))
        k[:,:,0]+=fac*distress*fade*trap
        k[:,:,1]+=.17*fac*distress*np.exp(-(d/2)**2)
        k[:,:,2]-=fac*(.31*np.exp(-(d/.24)**2)-.063*np.exp(-((d-.36)/.43)**2))
    # A dragged line of discolouration and torn ends in the crushed
    # valley. Lifted threads break up the outline of the secondary pinch.
    strip,u,v=p.rect(-34.4,-74.,-24.3,74.,slice(None))
    slit=gutter(u,v)
    dust=r.standard_normal(slit.shape,dtype='f')
    worn=np.clip(.77+.22*dust+1.75*blur(dust,6),0.,1.33)
    lean=.073*np.sin(v*.783)+.029*np.sin(v*3.3)+.063*blur(dust)
    line=.68*np.exp(-((slit+lean)/.136)**2)
    strand=slit+.7+.22*np.cos(v*.142)+lean
    line+=.462*np.exp(-(strand/.157)**2-((v-4.3)/9.15)**2)
    pickup=np.clip(.57+.37*np.sin(.391*v+1.04)+.17*np.sin(.173*v-.649)
                +.29*np.sin(1.47*v+2.8)+.167*np.cos(2.63*v),0.,1.)
    strip[:,:,0]+=worn*line*(.12+.623*pickup)
    strip[:,:,2]-=.19*line*worn
    strip[:,:,2]+=.136*np.exp(-((slit+.293+.087*dust)/.17)**2)*worn
    # Fibres lifted around the ends of the old folds, and a crushed point.
    for u,v,t in ((-105,74,1),(-104,-73,-1)):
        a=x-u
        b=(v-y)*t
        d=a+.8*b+.035*wear
        k[:,:,0]+=np.exp(-d*.134)*(.34+.077*np.sin(a+b*1.6))*distress
        k[:,:,2]+=np.exp(-d*.243)*(.12*wear+.24*np.sin(b*5-a))
    # The crescent imprint of the old position of the spring jaw.
    x,y=CLIP_PRINT
    k,u,v=p.rect(x-5,y-4,x+5,y+4,slice(None))
    d=np.hypot((u-x)*.89,v-y)-2.74
    dent=np.exp(-(d/.345)**2)*np.clip((y+.59-v)*.58,0.,1.)
    k[:,:,0]+=.68*dent
    k[:,:,1]+=.63*dent
    k[:,:,2]-=.38*dent


def handling(p):
    """Slightly warmer worn stock around the grasp points. Concentrate
    the pressure near the edges, old folds and the former clip position.
    """
    k,x,y=p.rect(-W/2,-H/2,W/2,H/2,slice(None))
    r=np.random.default_rng(SEED+392)
    tooth=r.standard_normal(k.shape[:2],dtype='f')
    # Two compressed folds among the fibres. Only their free lengths
    # still lift. The platen has flattened the middle of the second.
    w=np.clip(.84+blur(tooth,4)+.285*tooth,.04,1.53)
    for d,amount in ((return_fold(x,y),.46+.24*np.cos(y*.25-.517)),
                     (platen(x,y),.76*np.exp(-((x+85)/39)**2))):
        u=d+.075*tooth+.055*np.sin(x*.53+y*.95)
        k[:,:,0]+=amount*w*(.084*np.exp(-abs(u)*.48)+.359*np.exp(-(u/.312)**2))
        k[:,:,1]+=amount*w*.445*np.exp(-(u/.93)**2)
        k[:,:,2]+=amount*w*(.235*np.exp(-((u+.37)/.49)**2)-.47*np.exp(-(u/.17)**2))
    # Several unloaded fragments of sizing and a few short embedded
    # fibres. Greyed specks beside the gutter, straw-coloured at the cut.
    for x0,y0,a,b,depth in (
        (-74.5,6.12,.42,.32,.52),(-73.48,5.4,.217,.18,.35),
        (-50.8,28.15,.31,.216,.48),(-26.4,-22.34,.21,.266,.55),
        (-13.73,28.54,.173,.203,.34),(24.87,-22.1,.36,.217,.46),
        (44.91,-32.54,.29,.252,.61),(47.4,-32.72,.144,.2,.51)):
        k,x,y=p.rect(x0-4,y0-4,x0+4,y0+4,slice(None))
        d=((x-x0)/a)**2+((y-y0)/b)**2
        g=r.standard_normal(d.shape,dtype='f')
        d=np.maximum(0,d+.53*g)
        spot=depth*(np.exp(-d)*np.clip(.86+g*.481,0,1)+.11*np.exp(-d*.14))
        k[:,:,0]+=spot
        k[:,:,2]+=spot*g*.59
    # Alternating dark and pale strands where a previous fold has
    # started to split the sizing. Clumps, not uniform coloured noise.
    for x0,y0,a,b,depth,n in (
        (-90.,-14.,8.,9.,.36,87),(-88.,35.,10.,3.,.51,71),
        (-44.,-37.,12.,3.9,.39,95),(-27.,11.,1.87,3.3,.53,56),
        (-29.6,-6.12,1.,7.56,.49,56),(-3.,12.,4.93,1.55,.52,88),
        (24.,-13.,11.,5.7,.33,109),(55.9,-28.,1.2,18.,.39,84),
        (44.7,65.1,3.,4.,.38,52),(-98.,66.8,4.,4.,.56,71)):
        for j in range(n):
            u,v=r.normal(x0,a),r.normal(y0,b)
            theta=r.normal(1.59 if a<b*.7 else .1,.334)
            size=r.uniform(.17,.962)
            if abs(u)>104 or abs(v)>73: continue
            dx,dy=(size*cos(theta),size*sin(theta))
            p.stroke([(u,v),(u+dx,v+dy)],r.uniform(.048,.15),r.uniform(.12,depth),0)
            if j%2:
                p.stroke([(u+.08,v),(u+.08+dx,v+dy)],.14,r.uniform(.61,.87),2)
    # Arc from a damp rim on the board before the flight. Only two
    # short lengths remain, with dried matter concentrated to one side.
    k,x,y=p.rect(-105.,-43.,-55.,18.,slice(None))
    g=r.standard_normal(k.shape[:2],dtype='f')
    a,b=x+104.8,y+12.6
    d=np.hypot(a,b)-28.62+.21*np.cos(b*.391)+.043*np.sin(a*2.1)+.082*g
    t=np.arctan2(b,a)
    trace=np.exp(-((t+.53)/.312)**4)+.56*np.exp(-((t-.086)/.253)**4)
    trace*=np.clip(.56+.5*np.sin(t*18)+.346*np.cos(t*50)+.9*blur(g,7)+.123*g,0,1.12)
    k[:,:,0]+=trace*(.221*np.exp(-(d/.413)**2)+.116*np.exp(-((d+.421)/1.33)**2))
    k[:,:,1]+=.265*trace*np.exp(-((d+.4)/1.52)**2)
    # Wear around the earlier position of the clasp.
    for i in range(11):
        x,y=r.normal(48.6,1.63),r.normal(66.73,1.072)
        p.stroke([(x,y),(x+r.uniform(.5,2.25),y+r.uniform(-.37,1.65))],
                 r.uniform(.102,.35),r.uniform(.133,.404),0)


def whiskers(p):
    """Scattered inclusions in the pulp, strongest at the fold.
    A few thin grey splinters and bright loose fibres interrupt the sizing.
    """
    rng=np.random.default_rng(SEED+118)
    for n in range(FIBRE_COUNT):
        if n<GUTTER_FIBRES:
            y=rng.uniform(-73,73)
            x=-29.45+.019*y+rng.normal(0,.48)
            a=rng.normal(1.35,.32)
            length=rng.uniform(.16,.7)
            density=rng.uniform(.08,.53)
        else:
            x,y=rng.uniform(-104,104),rng.uniform(-73,73)
            a=rng.normal(.21,.65) if n%3 else rng.uniform(-1.7,1.7)
            length=rng.uniform(.176,1.05) if n%10 else rng.uniform(.72,1.64)
            density=rng.uniform(.071,.29) if n%6 else rng.uniform(.225,.491)
        mask,U,V=p.rect(x-.96,y-.96,x+.96,y+.96,slice(None))
        u=(U-x)*cos(a)+(V-y)*sin(a)
        v=(V-y)*cos(a)-(U-x)*sin(a)
        hair=np.exp(-((v+u*u*rng.uniform(-.21,.21))/rng.uniform(.02,.062))**2)
        hair*=np.exp(-((u*2)/length)**4)
        mask[:,:,0]+=hair*density
        mask[:,:,2]+=hair*rng.uniform(-.29,.41)


def wear_plate():
    """R: offset/patina, G: hand polish, B: bruising around a mid-grey rest."""
    p=Plate(res=WEAR_RES,seed=SEED+8)
    old_folds(p)
    handling(p)
    whiskers(p)
    for args in BURNISH: thumb(p,*args)
    for x,y,r in CRUMBS:
        k,u,v=p.rect(x-1,y-1,x+1,y+1,0)
        k+=.404*np.exp(-((u-x)/(2*r))**2-((v-y)/r)**2)
    np.clip(p.ink,0,1,out=p.ink)
    return p.image('Crease polish and pressure')


# The few centimetres of map showing around the log. Lambert-like local
# graticule near 20N, scale about 1:4,000,000. A prop, not a survey.
def map_xy(lat,lon):
    a=27.78
    b=a*cos(radians(20))
    x=(lon+8.78)*b
    k=.000214*x
    y=(lat-19.75)*a
    return x-y*k,y+.5*x*k


def map_grid(p):
    def ticked(a,b,off):
        for i in range(12):
            x,y=a[0]+(b[0]-a[0])*i/12,a[1]+(b[1]-a[1])*i/12
            f=1.54 if not i%6 else .82 if not i%3 else .46
            p.stroke([(x-off[0]*f,y-off[1]*f),(x+off[0]*f,y+off[1]*f)],.118,.534)
    for lat in range(16,24):
        pts=[map_xy(lat,lon) for lon in range(-14,-2)]
        p.stroke(pts,.143,.652)
        for a,b in zip(pts[:-1],pts[1:]): ticked(a,b,(0,1))
        if 17<=lat<=22:
            y=map_xy(lat,-13.5)[1]
            type_line(p,str(lat),-121,y+1.56,1.76,1.68,.67,0)
    for lon in range(-13,-3):
        pts=[map_xy(lat,lon) for lat in range(16,24)]
        p.stroke(pts,.16,.657)
        for a,b in zip(pts[:-1],pts[1:]): ticked(a,b,(1,0))
        x=map_xy(17,lon)[0]
        for s in (1,-1):
            type_line(p,'%02d'%abs(lon),x+2.32,s*82.4,1.7,1.61,.78,0)
    for d,w,opacity in ((0,.31,.74),(1.34,.138,.625),(2.3,.13,.45)):
        x,y=124.6-d,85.-d
        p.stroke([(-x,-y),(-x,y),(x,y),(x,-y),(-x,-y)],w,opacity)


def chart_ground(p):
    # Low-contrast overprinted hachures. Start with large contours and
    # break them up as the slopes divide.
    rng=p.rng
    for x,y,ang,major,minor,steps in ((-104,51,.573,51,15.8,9),
            (-98,-9,.36,29,9,8),(-64,-54,1.076,48,19.4,11),(-125,-57,.84,27,6.8,6),
            (54,-91,-1.06,37,31,6),(41,77,.88,33.,13.,6),(109,42,.47,57,21,8)):
        t=np.linspace(0,2*pi,103)
        base_wave=sum(rng.uniform(.03,.175)*(4/n)**.52*np.sin(t*n+rng.uniform(-pi,pi))
                      for n in (3,4,7,12,17))
        for i in range(steps):
            width=(i+2)/steps
            us=major*width*np.cos(t)
            vs=minor*width*np.sin(t)
            scale=(1+base_wave+rng.normal(0,.044,len(t)))
            a=x+scale*(us*sin(ang)+vs*cos(ang))
            b=y+scale*(us*cos(ang)-vs*sin(ang))
            for start,end in ((0,28),(30,54),(55,91),(94,102)):
                if rng.uniform()>.21:
                    p.stroke(list(zip(a[start:end],b[start:end])),.166 if i%3 else .264,rng.uniform(.16,.44),2)
    # Intermittent lines across the dune fields.
    for i in range(MAP_HACHURES):
        x,y=rng.uniform(-126,-82),rng.uniform(-81,75)
        p.stroke([(x,y),(x+1.34,y+1.75),(x+2.22,y+2.5)],rng.uniform(.12,.26),rng.uniform(.15,.48),2)


def atar(p):
    # Station, magnetic rose, runway and one track drawn over the meridians.
    x,y=map_xy(20.51,-13.04)
    for rad,w,f in ((.53,.43,.89),(2.23,.21,.84),(9.37,.154,.68),(10.72,.137,.6)):
        p.stroke(oval(x,y,rad,rad,n=81),w,f,1)
    for i in range(72):
        a=radians(-6+5*i)
        def point(r):return x+r*sin(a),y+r*cos(a)
        r=8.73 if not i%6 else 9.58 if not i%2 else 10.04
        p.stroke([point(r),point(10.81)],.15,.732,1)
    for a in (radians(-6),radians(84)):
        p.stroke([(x+v*sin(a),y+v*cos(a)) for v in (-13,13)],.126,.56,1)
    p.stroke([(x-.39,y-1.05),(x+.46,y+1.08)],.54,.9,1)
    type_line(p,'ATAR',x-.53,y-4.87,1.66,1.58,.895,1,bold=.143)
    # A few of the connecting pistes, from the small circle at the field.
    rng=p.rng
    for direction in (.42,1.93,3.11,5.31):
        a,b=x,y
        for i in range(31):
            direction+=rng.normal(0,.165)
            u,v=a+sin(direction)*2.8,b+cos(direction)*2.8
            if i>1:p.stroke([(a,b),(.36*a+.64*u,.36*b+.64*v)],.181,.58,2)
            a,b=u,v
    path=[map_xy(lat,lon) for lat,lon in ((20.92,-13.57),(20.6,-11.1),(20.4,-9.),(20.2,-6.9),(19.8,-3.6))]
    p.stroke(path,.343,.72,1)
    for x,y in path:
        p.stroke(oval(x,y,1.3,1.3,n=28),.205,.724,1)
        p.stroke([(x+.45,y+2.34),(x-.43,y-2.35)],.29,.62,1)


def chart_plate():
    p=Plate(*CHART_WH,res=MAP_RES,seed=CHART_SEED)
    chart_ground(p)
    map_grid(p)
    atar(p)
    x,y=p.x[None,:],p.y[:,None]
    trim=np.minimum(124.71-np.abs(x),85.17-np.abs(y))
    p.ink[:,:,0:3]*=np.clip(1+trim[:,:,None]*p.res,0,1)
    return p.image('Diversion map • ATAR')


def carbon_plate(wh):
    """Violet transfer sheet. Scuffed film, burnish and crease relief.
    Work within a few mm of the cut on each edge. Coating comes off
    faster on the ridges, in narrow splinters where it has cracked.
    """
    w,h=wh
    p=Plate(w,h,res=WAX_RES,seed=SEED+203)
    p.ink[:,:,2]=.5
    rng=p.rng
    for box in ((-w/2,-h/2,-w/2+9.,h/2),(-w/2,-h/2,w/2,-h/2+7.),
                (-w/2,h/2-6.,w/2,h/2),(w/2-7.,-h/2,w/2,h/2)):
        plate,u,v=p.rect(*box,slice(None))
        d=np.minimum(w/2-abs(u),h/2-abs(v))
        grain=rng.standard_normal(d.shape,dtype='f')
        coat=np.clip(.62+.54*grain+1.67*blur(grain,6),0,1.)
        plate[:,:,0]+=(.36*np.exp(-d/.16)+.091*np.exp(-d/1.12))*coat
        plate[:,:,1]+=.042*coat
    # Folds, mostly at the thumbed left edge and the two worn corners.
    for x,y,angle,lift,span in ((-106,71,-.86,.7,5.),(-105,70.2,-.35,.48,4.),
            (-106,49,.56,.21,4.9),(-107,35,.92,.43,5.),(-106,14,.38,.53,4.1),
            (-106,11.,.71,.47,5.),(-106,-17.,-.36,.27,4.),(-106,-21.,-.63,.33,4.3),
            (-106,-44,-.16,.53,4.),(-105,-39,1.07,.44,4.6),(-31,-74,1.47,.59,7.),
            (-34,-75,1.07,.53,4.),(-13,-75,-1.16,.42,5.),(14,-76.,-1.37,.33,5.),
            (87,-75,.67,.37,4.)):
        plate,u,v=p.rect(x-12,y-12,x+12,y+12,slice(None))
        along=(u-x)*cos(angle)+(v-y)*sin(angle)
        across=(v-y)*cos(angle)-(u-x)*sin(angle)+.045*np.sin(along*2.91)+.014*along**2
        grain=rng.standard_normal(along.shape,dtype='f')
        pressure=lift*np.exp(-(along/span)**2)
        ridge=np.exp(-(across/.164)**2)*pressure
        chips=np.clip(.79+.72*grain+2.17*blur(grain,5),0,1.32)
        plate[:,:,0]+=ridge*chips+.173*pressure*np.exp(-abs(across))*chips
        plate[:,:,1]+=.31*pressure*np.exp(-abs(across)*.73)
        plate[:,:,2]+=ridge-.54*pressure*np.exp(-((across-.36)/.38)**2)
    for _ in range(WAX_SCRAPES):
        x=-w/2+rng.uniform(-.4,2.8)
        y=rng.choice((70.,35.,13.,-21.,-43.))+rng.normal(0,2.91)
        a=rng.uniform(-1.3,1.5)
        l=rng.uniform(.13,1.38)
        p.stroke([(x,y),(x+l*cos(a),y+l*sin(a))],rng.uniform(.036,.14),rng.uniform(.17,.65))
    np.clip(p.ink,0,1,out=p.ink)
    return p.image('Scuffed transfer wax')
