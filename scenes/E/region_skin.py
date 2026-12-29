"""Port wing of 001, upper surface behind the return.

Coordinates below are x aft, s outboard, in metres. The common shell carries
the finish. Only markings in this part of shared._wing_markings are replaced.
The hardware sits on base.Z. At the close-up margins Sheet.clearance also
checks the triangles used by the render. Only the last fraction of the lip
touches the underlying enamel. x/s locations stay fixed under all marks.

Tuning guide
    port_lid(), plug_screws()          S2 and S5 close inspection covers
    reach_maps(), drawn_lap()          wear and pull at the working screws
    plate(), fitting()                 master lid and other shared covers
    handling(), outer_lacquer()        S1 and S5 local coat response
    root_polish(), small_covers()      wear and local camber at wing root
    coefficients(), pressure()         packed maps, load and twist tracks
    hinge_normals()                    S5 shading at the controls

Use base.clear_marks only after all replacements have been built successfully.
"""
from math import sin, cos, pi, hypot, ceil, sqrt
import random
import bpy
import numpy as np
import base, shared

SEED = 3761973
COVER_ROWS = (-base.LID[1], 3.47, 5.07, 6.76, 8.43, 9.98)
COVER_X0, COVER_PITCH, MAX_COVERS = 20.3, .975, 25
LARGE, BOLT_CIRCLE, DRIVE, HEAD = base.LID_RADII
SMALL, BOLTS = .110, 8
FORE = ((0,3), (0,4), (0,5))
CLOSE_FITTINGS = ((0,3), (0,6), (1,9))
ALONG = (2.48, 3.95, 7.95, 8.04, 10.75)
ACROSS = (27.5, 31.73, 35.90, 40.05, 43.28)
FILLED = (3.95, 8.04, 10.75)
HEAD_ROWS = (2.45, 2.51, 3.92, 3.98, 7.92, 8.07, 10.72, 10.78)
HEAD_X0, HEAD_PITCH, MAX_HEADS = 19.31, .16, 160
WALK = ((37.72,1.37), (37.72,3.37), (37.15,3.37), (37.15,3.95),
        (40.02,3.95), (40.02,3.37), (39.56,3.37), (38.75,1.37))
WORN_DASHES = ((0,8), (3,5))
SCARRED = ((0,3,1), (0,3,2), (0,3,6), (0,6,0), (1,9,5))
TURN = 2*pi

# Base colour (scene linear), roughness, metal, coat weight. Removable
# fittings have an overspray of enamel. The dull walls lie below the polish.
WHITE = (*shared._linear(shared.ENAMEL)[:3], .312,.055,.56)
COLD  = (.710,.763,.797, .319,.069,.46)
PAINT = (.716,.713,.673, .323,.073,.41)
SEAL  = (.341,.335,.321, .459,.120,.02)
ALLOY = (.510,.520,.520, .309,.310,.09)
STEEL = (.240,.250,.260, .332,.560,.05)
SLOT  = (.115,.119,.125, .483,.385,.00)
BRUSH = (.632,.642,.619, .203,.62,.15)
KEY = (.836,.821,.780, .243,.136,.12)
SATIN = (.659,.656,.616, .254,.247,.18)
HONED = (.747,.747,.720, .133,.52,.21)
BURNISH = (.765,.771,.762, .085,.831,.08)
PRIMER = (.51,.403,.231, .46,.19,.00)
INK   = (*shared._linear(shared.INK)[:3], .368,.06,.09)

def blend(a,b,t):
    return tuple(i+(j-i)*t for i,j in zip(a,b))

# Non-colour coefficient maps, calculated in aircraft metres. One root chart
# and four higher/lower resolution insets. RGB controls value, satin and
# orange peel. The fourth channel stores the signed camber adjustment.
# No light or camera projection is stored in the maps.
ROOT_CHART = (22.19,1.30,.001)
INSETS = ((base.LID[0]-.22528,-base.LID[1]-.22528,.00044),
          (31.726,5.224,.000432), (36.69,1.19,.0035), (41.36,9.92,.00328))
INSET_CUTS = (28.,35.,41.2)
REPAIRS = ((23.734,2.476,.118,.029,.04), (24.392,1.926,.093,.044,-.19),
           (25.157,3.140,.165,.054,.36))
RUNBACK = ((23.225,1.96,.147,.53,.22),(24.20,1.96,.110,.32,-.43),
           (25.175,1.96,.110,.44,.69),(23.225,1.96,.147,.17,-.81))
TAILS = ((22.67,2.45,.324,.045),(23.47,2.51,.68,-.024),(24.75,2.45,.37,.021))
SOLES = ((38.186,2.82,1.32),(38.469,3.231,1.64))
PEEL = ((22.958,2.147,.103,.088), (23.36,1.828,.148,.071),
        (24.187,1.996,.232,.132), (25.33,2.919,.28,.124))
# Angle of slipped tool, x/s relative to the master lock, length and arc.
TOOL = ((-.061,.102,-1.19,.016,-.0033),(-.057,.101,-1.23,.012,-.0028),
        (.015,.008,.86,.025,.005),(-.016,-.002,2.88,.009,-.0025))
BRISTLES = 18
FAN_TRACES = 10
FIBRES = 13
TAP_DENTS = 5
COAT_SEED = 73116
REST_BOW = .00073     # metres per unit in the Form channel at zero load
BOW_RESPONSE = 1.58  # additional metres per metre of load

class Chart:
    """Accumulate signed material offsets on a local part of the skin."""
    def __init__(self,data,placement,rng):
        self.data=data
        self.x,self.s,self.du=placement
        self.rng=rng

    def area(self,x,s,w,h):
        i=max(0,int((x-w-self.x)/self.du))
        j=max(0,int((s-h-self.s)/self.du))
        u=min(self.data.shape[1],ceil((x+w-self.x)/self.du))
        v=min(self.data.shape[0],ceil((s+h-self.s)/self.du))
        if i>=u or j>=v: return None
        X=self.x+(np.arange(i,u,dtype='f')+.5)*self.du-x
        S=self.s+(np.arange(j,v,dtype='f')+.5)*self.du-s
        return self.data[j:v,i:u],X[None,:],S[:,None]

    def dab(self,x,s,w,h,phi=0,tint=0,satin=0,peel=0,shape=2,form=0):
        co,si=cos(phi),sin(phi)
        out=self.area(x,s,2.35*(abs(co*w)+abs(si*h)),2.35*(abs(si*w)+abs(co*h)))
        if out is None: return
        data,X,S=out
        p=(co*X+si*S)/w
        q=(co*S-si*X)/h
        env=np.exp(-(p**shape+q**shape))
        if tint: data[:,:,0]+=tint*env
        if satin: data[:,:,1]+=satin*env
        if peel: data[:,:,2]+=peel*env
        if form: data[:,:,3]+=form*env

    def line(self,x,s,length,width,phi,bow,tint,satin,taper=0.):
        """Draw a fading bowed stroke, with variable width and sky polish."""
        co,si=cos(phi),sin(phi)
        pad=2.4*width+abs(bow)
        out=self.area(x+.5*co*length,s+.5*si*length,abs(.5*co*length)+pad,abs(.5*si*length)+pad)
        if out is None: return
        data,X,S=out
        t=(X*co+S*si)/length
        across=S*co-X*si-bow*4*t*(1-t)
        q=np.clip(t,0.,1.)
        wobble=1+.17*np.sin(33*q+phi)+.044*np.sin(71*q-phi)
        strength=(4*q*(1-q))**.61*(1.-taper*q)*wobble
        hit=strength*np.exp(-(across/(width*(.43+.52*strength)))**2)
        data[:,:,0]+=tint*hit
        data[:,:,1]+=satin*hit

    def wipe(self,x,s,r,width,phi,span,tint,satin):
        """A faded wipe made by rotating a pad, with a little residue
        deposited at the edges. The centre can be offset from a lid."""
        reach=r+2.4*width
        out=self.area(x,s,reach,reach)
        if out is None: return
        data,X,S=out
        a=np.arctan2(S,X)
        delta=np.arctan2(np.sin(a-phi),np.cos(a-phi))
        across=np.hypot(X,S)-r+.0006*np.sin(6*a+.2)+.001*np.sin(2*a)
        # Tracks left by the fibres, curved about the same wrist.
        bristle=(.79+.10*np.sin(across*613)+.11*np.sin(across*1532+.6)
                 +.17*np.sin(across*2198-.26*a)+.10*np.sin(across*3013))
        hit=np.exp(-((across/width)**2+(delta/span)**4))*bristle
        data[:,:,0]+=tint*hit
        data[:,:,1]+=satin*hit

def repairs(field):
    u=field.rng.uniform
    for x,s,w,h,angle in REPAIRS:
        field.dab(x,s,w,h,angle,-.032,.044,.17,4)
        for _ in range(BRISTLES):
            offset=u(-h,h)
            l=w*u(.74,2.1)
            field.line(x-.5*l*cos(angle)-offset*sin(angle)+u(-.011,.011),
                       s-.5*l*sin(angle)+offset*cos(angle),l,u(.0012,.006),
                       angle+u(-.035,.035),u(-.003,.003),u(-.046,.021),u(-.046,.039))
    for x,s,w,h in PEEL:
        field.dab(x,s,w,h,.07,-.006,.022,.86)

def root_polish(field):
    # A shallow change of crown along a brushed repair. The two strokes
    # are against the grain of the long, machine-sprayed root panel.
    field.dab(25.280,3.149,.077,.059,.39,satin=.041,form=.16)
    field.dab(25.190,3.135,.096,.032,.44,satin=-.036,form=-.087)
    field.dab(25.307,3.134,.061,.011,.39,satin=.031,form=.021)
    field.line(25.174,3.088,.155,.0025,.375,-.0031,-.041,.062,.38)
    # The seal and a few flush screw heads pull the painted lap tight.
    field.dab(23.42,2.477,.518,.015,.004,-.046,.035,form=-.055)
    field.dab(23.20,2.447,.274,.022,-.02,.024,-.030,form=.062)
    field.dab(24.45,2.482,.44,.019,.004,-.029,-.019,form=-.034)
    for x,s,a,d in ((22.67,2.45,-1.3,.86),(23.47,2.51,1.22,.83),
                    (23.31,2.45,-.74,.43),(24.75,2.45,2.30,.53)):
        field.dab(x,s,.023,.019,a,-.044*d,.038,form=-.042*d)
        field.wipe(x,s,.0067,.0011,a,1.78,-.227*d,.047)
        field.wipe(x,s,.008,.0013,a+.51,.74,.122*d,-.041)
        field.dab(x+.011,s+.001,.010,.0025,.01,-.092*d,.058)

def runback(field):
    """Short grey tails at screws, broader old fans running aft of covers."""
    u=field.rng.uniform
    for x,s,L,a in TAILS:
        for j in range(5):
            t=u(-.005,.005)
            field.line(x+.002,s+t,L*u(.39,1.07),u(.0009,.0048),a+u(-.04,.04),
                       .001+t,-u(.019,.064),.018,.97)
    for x,s,r,L,a in RUNBACK:
        for j in range(FAN_TRACES):
            t=u(-.15,.15)
            field.line(x+r*cos(a+t),s+r*sin(a+t),L*u(.42,1.08),u(.001,.007),
                       t*.18+.006,u(-.005,.002),-u(.017,.052),u(.009,.021),.90)

def tool_marks(inset):
    x,s=base.LID[0],-base.LID[1]
    u=inset.rng.uniform
    for dx,ds,a,L,bow in TOOL:
        inset.line(x+dx,s+ds,L,.00078,a,bow,-.224,.14,.64)
        inset.line(x+dx+.00065*sin(a),s+ds-.00065*cos(a),L,.00045,a,bow,.063,-.092,.45)
    for k in range(BOLTS):
        a=k*TURN/BOLTS
        xx,ss=x+BOLT_CIRCLE*cos(a),s+BOLT_CIRCLE*sin(a)
        # A hint of old compound on one side of each depression.
        inset.dab(xx+.0019,ss-.0007,.010,.008,a,-u(.032,.108),.033)
        inset.wipe(xx,ss,.0088,.00159,a+u(-2,2),1.67,-.083,-.054)
    inset.dab(x+.001,s,.024,.021,.82,-.051,.025)
    inset.wipe(x,s,.0177,.0019,-1.62,.99,-.104,-.033)
    inset.wipe(x,s,.0202,.00063,1.3,.77,-.207,-.065)
    # Rag lifted on the inboard side, leaving a chalky arc off centre.
    inset.wipe(x+.013,s-.018,.146,.022,-1.85,1.39,.079,.049)
    inset.wipe(x+.013,s-.018,.123,.005,-2.12,.86,-.037,-.023)
    inset.wipe(x-.035,s+.024,.116,.022,.56,1.38,-.042,-.067)
    inset.wipe(x-.029,s+.022,.105,.0011,.31,.48,-.095,-.032)
    inset.wipe(x,s,LARGE+.002,.0045,2.43,1.42,-.103,.022)
    # Short fibres caught by a proud corner of the old seal. A few
    # survive the wipe into the quiet field behind the ring.
    for _ in range(FIBRES):
        a=u(-.96,-.55)
        ll=u(.018,.084)
        radius=LARGE+u(.0001,.014)
        inset.line(x+radius*cos(a),s+radius*sin(a),ll,u(.00043,.00096),
                   a+1.57+u(-.16,.15),.0014,u(-.117,.061),u(-.047,.092),.85)
    # Disturbed lacquer around the head showing the most bare metal.
    j=3
    xx=x+BOLT_CIRCLE*cos(j*TURN/BOLTS)
    ss=s+BOLT_CIRCLE*sin(j*TURN/BOLTS)
    inset.wipe(xx,ss,.0095,.0021,-.2,1.18,-.122,.022)
    for _ in range(TAP_DENTS):
        a=u(-1.,1.1)
        rr=u(.010,.016)
        inset.dab(xx+rr*cos(a),ss+rr*sin(a),u(.0006,.0012),u(.00043,.00091),
                  a,-u(.14,.36),.084)
    inset.wipe(x,s,.013,.0018,.3,.66,.067,-.043)
    inset.wipe(x,s,.0081,.00074,1.8,1.25,-.185,-.042)
    inset.wipe(x,s,.0086,.00046,1.9,1.18,.147,-.079)
    # A flattened spot on the right shoulder of the key, a short skip
    # where the tool picked up again just outside the socket and two
    # rubbed-through patches in the enamel that covers the countersinks.
    inset.line(x-.0062,s+.0027,.013,.00072,-.467,.0001,.17,-.025,.18)
    inset.dab(x-.0112,s+.0069,.0017,.0011,.26,-.42,.097)
    inset.dab(x-.0119,s+.0064,.0012,.0006,.26,.28,-.090)
    inset.line(x-.0134,s+.0089,.0117,.00104,2.4,.0009,-.37,.076,.76)
    inset.line(x-.0148,s+.0087,.009,.00057,2.38,.0008,.20,-.057,.78)
    inset.wipe(x-.0009,s-.0011,.0166,.00094,-.42,.57,-.32,.062)
    inset.wipe(x,s,.0121,.00083,-2.54,.50,.26,-.024)
    for j,phi in ((2,2.63),(6,-.42)):
        angle=j*TURN/BOLTS
        xx,ss=x+BOLT_CIRCLE*cos(angle),s+BOLT_CIRCLE*sin(angle)
        inset.line(xx-.006*cos(phi),ss-.006*sin(phi),.021,.00091,phi,.0008,-.25,.063,.52)
        inset.wipe(xx,ss,.0091,.00108,phi,.55,-.183,.048)
        inset.wipe(xx,ss,.0109,.00074,phi+.08,.31,.142,-.052)
    # Fine grey deposits at the low side of the gasket, fading downstream.
    for a,L,P in ((-.79,.081,.149),(-.67,.043,.116),(.94,.027,.127)):
        xx,ss=x+(LARGE+.0003)*cos(a),s+(LARGE+.0003)*sin(a)
        inset.line(xx,ss,L,.00136,.016,-.0011,-P,.034,.69)
        inset.line(xx+.001,ss+.0032,L*.67,.00083,.035,-.00045,-P*.71,.029,.85)
        inset.dab(xx+.008,ss+.0014,.011,.0037,.17,-.078,.047)
        inset.dab(xx,ss,.0028,.0014,a+1.12,-.119,.03)
    inset.wipe(x-.011,s-.017,.146,.0084,-.95,.43,-.072,.049)
    inset.wipe(x+.002,s-.004,.141,.0027,-.37,.38,-.114,.042)
    inset.wipe(x+.009,s+.001,.140,.0051,1.72,.74,.058,-.021)

def small_covers(chart):
    """Two sealed plugs. A recently sprayed margin with a thin unmasked
    crescent. A more polished old one with the remains of the previous seal.
    Shared small plugs have no exposed screw circle or locking drive.
    """
    x0,s0=base.LID[0]+COVER_PITCH,-base.LID[1]
    r=SMALL
    chart.wipe(x0+.001,s0-.001,r-.006,.0023,-1.075,1.27,-.193,.056)
    chart.wipe(x0+.001,s0-.001,r-.009,.00088,-1.025,.81,.063,-.064)
    chart.wipe(x0+.017,s0-.012,r-.020,.024,1.9,1.09,.087,-.034)
    chart.line(x0-.045,s0+.063,.074,.0013,-.63,.0046,-.087,.024,.38)
    # Off-axis chips left at a prying point, both sides of the seal.
    for a in (-.81,-.779):
        xx,ss=x0+(r-.006)*cos(a),s0+(r-.006)*sin(a)
        chart.dab(xx,ss,.003,.00154,a,-.267,.08)
        chart.line(xx,ss,.015,.0011,a,-.0014,-.173,.012,.78)
        chart.dab(xx+.011,ss-.012,.004,.0025,a,-.124,-.03)
    x1=x0+COVER_PITCH
    chart.wipe(x1-.001,s0+.002,r+.004,.0028,.40,.83,-.089,.021)
    chart.wipe(x1+.005,s0-.003,r-.009,.0034,1.33,.81,-.232,.06)
    chart.wipe(x1-.018,s0+.002,r-.014,.019,-1.43,.98,.125,-.061)
    chart.dab(x1-.043,s0+.056,.041,.012,-.7,-.074,.041)
    # Along the tape edge, the second pass stopped a few mm short of
    # the first. One stroke across the paint was buffed out afterwards.
    chart.wipe(x0+.004,s0-.002,r+.003,.0037,-2.26,1.11,-.147,.06)
    chart.wipe(x0+.004,s0-.002,r+.008,.0022,-2.13,.91,.115,.06)
    chart.wipe(x0+.0007,s0-.001,r-.008,.0031,.62,1.62,.114,-.082)
    chart.wipe(x0+.0007,s0-.001,r-.013,.0017,.31,.68,-.177,-.012)
    chart.dab(x0-.013,s0+.012,.075,.020,-.72,.074,-.071)
    chart.line(x0-.06,s0+.052,.109,.0028,-.76,-.008,-.130,.068,.19)
    chart.line(x0-.056,s0+.046,.096,.0015,-.72,-.008,-.081,-.013,.51)
    chart.line(x0-.061,s0+.051,.063,.0015,-.80,-.003,.082,-.044)
    chart.dab(x0-.049,s0-.058,.036,.014,-.78,-.076,.032)
    # The older one has a warm film from the joint, drawn out along
    # the flow on the aft side. Leave the centre uninterrupted.
    chart.wipe(x1-.001,s0+.002,r-.006,.007,-.55,1.05,-.177,.022)
    chart.wipe(x1+.003,s0+.004,r+.002,.0031,1.17,.87,-.170,.047)
    chart.wipe(x1+.001,s0+.003,r+.010,.0017,1.25,.74,-.127,.015)
    chart.line(x1+.069,s0+.077,.161,.0051,.054,.001,-.094,.052,.94)
    chart.line(x1+.077,s0+.075,.096,.0017,.063,.0004,-.112,.018,.37)
    # Old seal lifted and painted over. Little dents and
    # rake lines start together where a blade was put under the cover.
    for centre,a,d in ((x0,-.81,1.),(x1,1.35,.94),(x1,-2.19,.62)):
        c,t=cos(a),sin(a)
        for v,w,l in ((-.002,.0023,.024),(.0028,.0016,.021),(.0049,.0009,.014)):
            x=centre+(r-.011)*c-v*t
            s=s0+(r-.011)*t+v*c
            chart.line(x,s,l,w,a+.34,-.0014,-.36*d,.071,.33)
            chart.line(x+.0018*t,s-.0018*c,l*.95,w*.76,a+.37,-.0016,.17*d,-.046,.51)
        chart.wipe(centre,s0,r-.004,.003,a+.06,.12,-.209*d,.067)
        chart.wipe(centre,s0,r-.010,.0016,a+.09,.093,.158*d,-.097)

def polish_near_walk(chart):
    for x,s,a in SOLES:
        # The heel and a dragged toe, barely distinguishable as a shoe.
        c,t=cos(a),sin(a)
        chart.dab(x,s,.082,.053,a,-.030,-.096,.012)
        chart.dab(x-.147*c,s-.147*t,.035,.036,a,-.023,-.081,shape=4)
        for i in range(3):
            chart.line(x-.035*c-.012*i*t,s-.035*t+.012*i*c,.135,.0053,a,.007,-.013,-.035)

def handling(chart):
    # A narrow wedge of the field behind the removable panel is seen in S1.
    # Ease the return side of the polish into the untouched inner field.
    for s in (5.371,5.497,5.701):
        a=base.LE(s)+.619
        chart.dab(a,s,.087,.024,.42,-.021,-.053,.13)
    # A short, paired pad skid, well aft of the removable section.
    for n in range(2):
        ss=5.546+n*.003
        chart.line(base.LE(ss)+.585,ss,.046-.013*n,.00134,.25,.002,-.079,.043,.65)
    tr=base.LE(5.408)+.613
    chart.wipe(tr+.125,5.19,.250,.026,2.07,.35,-.024,.038)
    chart.wipe(tr+.125,5.19,.252,.004,2.04,.29,.042,-.046)
    for i in range(7):
        chart.line(tr-.080,5.38+.0033*i,.082+.011*i,.0012,.43,.003,-.027,-.028,.48)
    # The camera looks along the joint. Shape the first few cm of
    # pressed sheet behind the return with offsets normal to the joint.
    ns,nx=chart.data.shape[:2]
    X=chart.x+(np.arange(nx,dtype='f')+.5)*chart.du
    S=chart.s+(np.arange(ns,dtype='f')+.5)*chart.du
    U=X[None,:]-np.array([base.LE(float(s))+base.STRIP for s in S],dtype='f')[:,None]
    S=S[:,None]
    pad=np.exp(-((S-5.536)/.115)**2)
    hollow=np.exp(-((U-.032)/.026)**2)
    profile=np.exp(-((S-5.476)/.131)**4)
    chart.data[:,:,3]+=profile*(.17*np.exp(-((U-.119)/.085)**2)-.133*hollow*pad)
    chart.data[:,:,0]-=.051*np.exp(-((U-.009)/.008)**2)*pad
    chart.data[:,:,1]-=.064*hollow*profile
    # A rag dragged across the machine after the fasteners were set.
    # Chordwise passes stop at two different distances from the seal.
    x=base.LE(5.48)+base.STRIP
    chart.dab(x+.038,5.478,.060,.012,.39,.024,-.031)
    chart.dab(x+.041,5.475,.043,.008,.39,-.041,.086)
    chart.wipe(x+.101,5.524,.069,.0022,-2.39,.68,-.104,.045)
    chart.wipe(x+.101,5.524,.067,.00084,-2.44,.35,.123,-.062)
    for i in range(3):
        chart.line(x+.009+i*.0011,5.476+.00123*i,.044-.008*i,
                   .00082,.07,.0012,-.132,.064,.51)

    # A thin lip of cured enamel extends aft of the compressed edge,
    # changing in width as it fills the little depressions in the sheet.
    # U is chordwise. Perpendicular distance is only ~.39 U here.
    lip=(U-.0056-.0006*np.sin(140*S)-.00032*np.cos(538*S))
    adhesive=np.exp(-(lip/.0039)**2)*(.61+.21*np.cos(293*S)+.18*np.sin(89*S))
    swath=np.exp(-((S-5.439)/.072)**4)
    chart.data[:,:,3]+=(.144*adhesive-.046*np.exp(-((lip-.009)/.008)**2))*swath
    chart.data[:,:,0]-=.21*adhesive*swath
    chart.data[:,:,1]-=(.112*adhesive+.039*np.exp(-((U-.012)/.015)**2))*swath
    # The wiped return follows the diagonal of the metal. The nearest
    # part of the roll is uneven where the rag pulled up cured sealer.
    folded=U-.014-.0022*np.cos(201*S)
    high=np.exp(-(folded/.0085)**2)*swath
    press=np.exp(-((S-5.457)/.010)**2)+.61*np.exp(-((S-5.425)/.0061)**2)
    chart.data[:,:,3]+=.131*high*(.34+.81*press)
    chart.data[:,:,1]-=.081*high
    chart.data[:,:,0]+=(.047+.155*press)*high
    # A few almost filled fixing seats in the backing sheet. The pull of
    # the countersinks is visible mainly as a broken return in the clearcoat.
    for s,phi,d in ((5.405,-.61,.47),(5.44,1.12,.94),(5.476,-1.49,.41)):
        x=base.LE(s)+.612
        chart.dab(x,s,.010,.009,phi,-.111*d,.054,.29,form=-.092*d)
        chart.dab(x,s,.005,.0047,phi,-.136*d,-.035,form=.064*d)
        chart.wipe(x,s,.00545,.00075,phi,2.6,-.346*d,.062)
        chart.wipe(x,s,.00576,.00100,phi+.35,.87,.155*d,-.099)
        chart.wipe(x+.001,s-.00024,.0077,.00113,phi-.52,1.23,-.126*d,-.053)
        data,dx,ds=chart.area(x,s,.012,.012)
        r=np.hypot(dx,ds)
        ridge=.078*np.exp(-((r-.0063)/.00091)**2)-.044*np.exp(-((r-.0051)/.00073)**2)
        data[:,:,3]+=d*ridge*(.73+.25*np.sin(713*dx-412*ds))
    # Brief wipe and two very short parallel scuffs by the used seat.
    xx=base.LE(5.44)+.612
    chart.line(xx-.018,5.438,.035,.00185,-.27,.0011,-.162,.058,.60)
    chart.line(xx-.019,5.436,.032,.00127,-.25,.0010,.115,-.097,.41)
    chart.wipe(xx-.014,5.441,.019,.0026,.33,.83,.126,-.072)
    chart.dab(xx-.015,5.429,.010,.0021,.44,-.124,.043,.56)
    chart.dab(xx-.018,5.428,.011,.0013,.47,.116,-.060)
    chart.wipe(xx+.010,5.426,.029,.0039,1.57,.88,.097,-.052)
    chart.wipe(xx+.009,5.427,.031,.0012,1.32,.91,-.104,.047)
    chart.dab(xx-.024,5.428,.027,.006,.44,.053,-.041,.47,form=.039)
    for i in range(8):
        chart.line(xx-.029-.0017*i,5.417+.00047*i,.031+.0011*i,.00046,
                   .44+.004*i,.0006,-.065,.035,.46)
    chart.line(xx+.005,5.438,.027,.00061,.325,.00048,-.216,-.074,.13)
    chart.line(xx+.007,5.439,.018,.00047,.305,.00033,-.158,.067,.48)

def outer_lacquer(chart):
    """Unequal gloss of the two fields behind the final removable panel.
    The sky thread can ride in and out of the dull end of the seal in S5.
    """
    x=ACROSS[-1]
    s=11.48
    u=chart.rng.uniform
    chart.dab(x+.079,s+.051,.094,.133,.37,-.018,.092,.32)
    chart.dab(x-.053,s-.044,.081,.166,-.35,.012,-.043)
    chart.dab(x+.123,s+.092,.038,.086,.16,.004,.068,.12)
    chart.wipe(x+.053,s-.063,.154,.026,1.43,.63,-.017,.061)
    chart.wipe(x+.132,s+.108,.076,.022,1.32,.95,.014,-.074)
    chart.dab(x+.351,s+.183,.067,.193,.38,-.012,-.052)
    for _ in range(BRISTLES):
        chart.line(x+u(.00,.108),s+u(-.024,.108),u(.07,.207),
                   u(.0018,.008),u(.10,.23),u(-.006,.006),-.006,u(-.039,.044),.6)
    # A little metal between the fastened edges bows under load. The
    # slope varies across the last transverse seam and eases at the tip.
    chart.dab(x-.067,s-.027,.066,.212,.13,form=.33)
    chart.dab(x+.105,s+.092,.093,.154,.04,form=.41)
    chart.dab(x+.023,s+.071,.021,.090,.04,satin=.047,form=-.14)
    chart.dab(x-.228,s-.091,.104,.034,.45,satin=-.023,form=.27)
    chart.dab(x+.262,s+.157,.067,.034,.39,satin=-.031,form=-.22)

    # Match the polish of the adjacent return on the bright side of
    # the bend. Keep the cloth tracks in aircraft coordinates as it flexes.
    ny,nx=chart.data.shape[:2]
    X=chart.x+(np.arange(nx,dtype='f')+.5)*chart.du
    S=chart.s+(np.arange(ny,dtype='f')+.5)*chart.du
    back=X[None,:]-np.array([base.LE(float(s))+base.STRIP for s in S],dtype='f')[:,None]
    S=S[:,None]
    buff=np.exp(-((S-11.21)/.57)**4)
    margin=np.exp(-((back-.046)/.236)**2)
    streak=.94+.103*np.sin(39*S+3*X)+.038*np.cos(171*S-19*X)
    chart.data[:,:,1]-=.064*buff*margin*streak
    chart.data[:,:,3]+=buff*(.147*np.exp(-((back-.081)/.058)**2)
                             -.13*np.exp(-((back-.224)/.081)**2))*streak
    # Slightly scalloped metal pulled down under the lacquer, with one
    # longer buffed section breaking the line of the reflected blue.
    chart.dab(42.677,11.129,.241,.057,.29,satin=-.061,form=.165)
    chart.dab(42.508,11.159,.164,.031,.43,satin=.071,form=-.13)
    chart.dab(42.777,11.213,.120,.026,.24,satin=-.043,form=.082)
    chart.dab(42.899,11.319,.207,.077,.14,satin=-.041,form=-.142)
    for j in range(14):
        chart.line(42.48+u(.0,.074),11.10+u(.0,.14),u(.144,.527),
                   u(.0029,.011),u(.02,.15),u(-.012,.012),-.006,u(-.066,.061),.66)
    # Continue the polish behind the return to the last rib. A slight
    # unevenness in the pressed sheet changes which parts of the sky are
    # reflected as the load comes on. Leave the brush marks fixed.
    lap=np.exp(-((S-11.45)/.52)**4-((back-.63)/.82)**4)
    lap*=1.-.96*margin
    chart.data[:,:,1]-=.043*lap
    rnd=random.Random(3776)
    for j in range(52):
        # Shallow pulls at different scales leave gaps of plain enamel.
        xx=rnd.uniform(42.97,44.61)
        ss=rnd.uniform(11.09,11.79)
        width=rnd.uniform(.014,.058)
        slope=rnd.uniform(-.0042,.0042)
        chart.dab(xx,ss,rnd.uniform(.039,.14),width,rnd.uniform(-.77,.51),
                  satin=rnd.uniform(-.044,.063),form=width*slope*1000.)
    # Pull at the last transverse joint and a hand polished area behind it.
    chart.dab(43.302,11.288,.026,.173,-.09,satin=.052,form=-.095)
    chart.dab(43.765,11.562,.101,.032,-.44,satin=-.056,form=.114)
    chart.dab(44.106,11.624,.105,.054,-.32,satin=.051,form=-.076)
    chart.dab(43.349,11.411,.093,.025,-.52,satin=.061,form=-.072)
    for i in range(16):
        chart.line(u(43.47,43.68),u(11.581,11.747),u(.18,.44),
                   u(.004,.012),u(-.69,-.59),u(-.014,.011),0,u(-.079,.094),.42)
    # A drawn, nearly flush lip on the last plug visible under the strip.
    # A little of the overpaint has lifted on the outboard side.
    x,s=COVER_X0+22*COVER_PITCH,COVER_ROWS[5]
    chart.wipe(x,s,SMALL,.0061,1.58,1.1,-.253,.061)
    chart.wipe(x+.007,s-.004,SMALL-.009,.0049,1.81,.64,.179,-.064)
    chart.dab(x-.034,s+.060,.085,.020,-.2,satin=-.045,form=.12)

# Additional close reaches on the fixed wing. Coordinates stay registered to
# the screws, including during a lattice bend. No illumination in the maps.
REACHES=((26.30,3.017,.00104),(38.46,7.917,.00090))
REACH_W,REACH_H=3072,1280

def slip(field,x,s,angle,reach,power):
    """A bit scraped the enamel. The second stroke is raised on one side."""
    c,t=cos(angle),sin(angle)
    field.line(x,s,reach,.00192,angle,-.00165,-.48*power,.089,.31)
    field.line(x-.0021*t,s+.0021*c,reach*.91,.00139,angle,-.00154,.26*power,-.085,.29)
    field.dab(x+c*.005,s+t*.005,.0036,.002,angle,-.16*power,.061)
    field.dab(x+c*reach,s+t*reach,.002,.0015,angle,-.23*power,.037)

def trail(field,x,s,L,a,power):
    """Grey traces of compound drawn aft from a seal or fastener."""
    u=field.rng.uniform
    field.dab(x+.025,s,.038,.0089,a,-.11*power,.043)
    field.dab(x+.006,s,.011,.0042,a,-.21*power,.047)
    for j in range(9):
        h=u(-.0068,.0068)
        field.line(x+.002,s+h,L*u(.26,1.31),u(.0013,.0051),a+2.3*h+u(-.011,.01),
                   h*.53+u(-.0019,.0019),-power*u(.023,.088),u(.018,.035),.98)

def disturbed(field,key):
    row,j=key
    x,s=COVER_X0+COVER_PITCH*j,COVER_ROWS[row]
    _,_,roll,fog,_=PORT_LIDS[key]
    u=field.rng.uniform
    # Wipe and seal share a centre only at the lip. Different arcs are
    # disturbed on an older warm lid and its recently recoated neighbour.
    rear=row==4
    power=(.70 if rear else 1.)*(1.16-.40*fog)
    handed=1 if j%2 else -1
    r=SMALL if j%3 else LARGE
    a=roll-handed*.87
    field.dab(x-.015,s+.013,.155,.107,a,-.037*power,.024,.11)
    field.wipe(x,s,r+.003,.0049,a,1.34,-.200*power,.032)
    field.wipe(x,s,r-.009,.0052,a-.3,1.03,-.126*power,.026)
    field.wipe(x-.004,s+.003,r-.008,.0023,a+.15,.91,.141*power,-.080)
    field.wipe(x+.004,s+.003,r+.006,.0036,a+3.,.74,-.081*power,.058)
    field.wipe(x,s,r-.003,.0018,a+2.4,.78,-.183*power,.047)
    # Marks run as far as the release point, with two smaller skips.
    xx,ss=x+(r-.008)*cos(a),s+(r-.008)*sin(a)
    slip(field,xx,ss,a+.32,.021,power)
    for h in (-.004,.006):
        field.line(xx-h*sin(a),ss+h*cos(a),.017,.0011,a+.21,.0006,-.27*power,.045,.57)
    # Scrubbing the pitch circle leaves a little residue beside each flush
    # head, more where enamel was picked off the driver slot.
    if j%3:
        fasteners=plug_heads(key,x,s)
    else:
        fasteners=[(x+BOLT_CIRCLE*cos(k*TURN/BOLTS),s+BOLT_CIRCLE*sin(k*TURN/BOLTS),
                    k*TURN/BOLTS*1.7+j,.20) for k in range(BOLTS)]
        field.wipe(x,s,DRIVE+.002,.004,.72,1.84,-.21,.071)
        field.wipe(x,s,DRIVE+.006,.0017,.19,1.28,.116,-.059)
        slip(field,x-.013,s+.004,2.81,.036,.86)
    for k,(xx,ss,angle,film) in enumerate(fasteners):
        d=(1.-.75*film)*power
        phi=u(0.,TURN)
        field.dab(xx+.002,ss,.011,.008,phi,-.145*d,.024)
        field.wipe(xx,ss,.0079,.00192,phi,1.36,-.211*d,.051)
        field.wipe(xx,ss,.0092,.0015,phi+.41,.58,.194*d,-.047)
        if k==1 or (k==5 and j==7):
            slip(field,xx+.003*cos(angle),ss+.003*sin(angle),angle,.024,min(1.,1.5*d))
    # A partial swipe across the face. Fibres start and end separately.
    if key==(1,7):
        field.wipe(x+.011,s-.019,.114,.023,-1.64,1.19,.165,.057)
        field.wipe(x+.011,s-.019,.098,.0047,-1.89,.83,-.129,-.043)
        field.wipe(x-.021,s+.008,.101,.015,.57,1.01,-.103,-.080)
        field.wipe(x-.028,s+.010,.105,.0023,.28,.56,-.148,.062)
        field.dab(x+.008,s-.026,.081,.040,.19,.062,.038,.52)
        field.dab(x-.09,s+.087,.107,.049,.24,-.023,-.041,.86)
        for i in range(15):
            field.line(x+u(-.117,-.023),s+u(-.038,-.006),u(.04,.17),u(.00086,.0034),
                       u(.18,.24),u(-.011,-.007),u(-.077,.045),u(-.055,.04),.6)
        trail(field,x+r*cos(.7),s+r*sin(.7),.288,.028,.91)
        trail(field,x+r*cos(-.45),s+r*sin(-.45),.161,.024,.64)
    elif key==(1,8):
        field.wipe(x-.028,s+.012,.128,.030,1.16,.91,-.12,-.096)
        field.wipe(x+.006,s-.002,.121,.005,-1.92,.56,-.121,.035)
        field.dab(x-.043,s+.030,.053,.021,-.61,.044,-.047)
        field.wipe(x-.018,s+.010,.119,.006,1.47,.98,.086,.036)
        field.dab(x+.033,s-.01,.060,.087,-.58,-.047,.046,.64)
        trail(field,x+r*cos(-.57),s+r*sin(-.57),.321,-.013,1.12)
    elif key==(4,19):
        field.wipe(x-.021,s+.008,.117,.021,1.27,1.27,-.125,-.048)
        field.wipe(x+.024,s-.013,.106,.005,-1.37,.69,.162,-.060)
        field.wipe(x+.021,s-.010,.093,.003,-1.26,.72,-.171,.048)
        field.dab(x-.048,s-.035,.099,.049,-.19,.053,-.037,.72)
        trail(field,x+r*cos(.21),s+r*sin(.21),.174,.011,1.15)
    elif key==(4,20):
        field.dab(x+.038,s+.022,.092,.064,-.18,-.064,.057,.45)
        trail(field,x+r*cos(.87),s+r*sin(.87),.33,.023,.78)

def drawn_lap(field,x,s,length,phi,strength,runs=None):
    """A barely filled join. Little interruptions in two lines of putty
    where the countersinks have pulled at the sprayed surface.
    """
    u=field.rng.uniform
    c,t=cos(phi),sin(phi)
    def point(l,v): return x+l*c-v*t,s+l*t+v*c
    field.dab(*point(.5*length,.002),.53*length,.021,phi,-.049*strength,.028,.05,4)
    for pos in (.22,.55,.78):
        side=1 if pos==.55 else -1
        field.dab(*point(pos*length,.013*side),.18*length,u(.010,.027),
                  phi,-u(.038,.073)*strength,.051,form=u(.028,.088))
        field.dab(*point(pos*length,-.014*side),.14*length,.023,
                  phi,.039*strength,-.038,form=-u(.026,.072))
    for i in range(7):
        s0=u(.018,.89)
        field.line(*point(length*s0,u(-.0056,.0068)),u(.041,.185),u(.0013,.0036),
                   phi+u(-.012,.012),u(-.001,.001),u(-.157,.075)*strength,u(-.065,.065))
    for row,side in enumerate((-.021,.021)):
        k=0
        while True:
            l=.023+.061*k+.0305*row
            k+=1
            if l>=length: break
            xx,ss=point(l,side+u(-.00074,.00074))
            h=u(.0047,.0056)
            a=u(0.,TURN)
            depth=strength*min(1.,u(.24,1.1)**1.65)
            field.dab(xx,ss,h*2.2,h*2.4,a,-.041*depth,.017,form=-.028*depth)
            field.wipe(xx,ss,h,.00153,a,2.38,-.364*depth,.054)
            field.wipe(xx,ss,h+.0017,.0017,a+.52,.92,.209*depth,-.068)
            field.dab(xx,ss,h*.86,h*.84,a,-.179*depth,.011)
            if depth>.72 and k%3==0: trail(field,xx,ss,u(.09,.21),.017,.55)
            if runs and (row,k) in runs:
                # Little tails of compound start at the individual screws.
                reach,p=runs[row,k]
                field.dab(xx+.014,ss,.022,.006,.02,-.113*p,.038,.29)
                field.line(xx,ss,reach,.005,.012,.0013,-.241*p,.038,.81)
                field.line(xx+.005,ss+.004,reach*.69,.002,.017,.0014,-.119*p,.048,.53)
                field.wipe(xx,ss,h,.0019,1.44,2.39,-.39*p,.094)

def worked_edge(field):
    """First two plugs in the side view. Enamel thins at the outside
    of the bend. The short rubs at the heads follow the turning tool,
    while the traces of polishing compound follow the airflow."""
    s=COVER_ROWS[1]
    rng=random.Random(12480)
    for j in (7,8):
        x=COVER_X0+j*COVER_PITCH
        newer=j==7
        # Interrupted remains of the previous seal and the outer curl
        # of paint, relieved at the screw seats.
        tile,dx,ds=field.area(x,s,.147,.147)
        a=np.arctan2(ds,dx)
        d=np.hypot(dx,ds)-SMALL
        scuff=.55+.27*np.sin(5*a+j)+.21*np.cos(11*a-2*j)+.12*np.sin(27*a)
        edge=d-.0011*np.sin(a*3+j)-.00048*np.cos(13*a)
        ridge=np.exp(-((edge+.0054)/.0037)**2)
        wear=np.exp(-((edge-.0036)/.0025)**2)
        tile[:,:,0]+=(.25*ridge-.22*wear)*scuff
        tile[:,:,1]-=(.14*ridge-.06*wear)*scuff
        tile[:,:,3]+=.084*(.22+scuff)*np.exp(-((edge+.0061)/.0065)**2)
        for k,(xx,ss,angle,fog) in enumerate(plug_heads((1,j),x,s)):
            power=1.-.68*fog
            phi=rng.uniform(0.,TURN)
            # A short skid out of the slot and a partial ring beside it.
            field.wipe(xx,ss,.0089,.0024,phi,1.37,-.37*power,.066)
            field.dab(xx,ss,.012,.010,phi,form=-.094*power)
            if (j,k) in ((7,0),(7,3),(8,3)):
                slip(field,xx-.003*cos(angle),ss-.003*sin(angle),angle+pi,.017,power)
            if (j,k) in ((7,1),(8,1),(8,5)):
                field.line(xx,ss-.002,.066,.0047,.023,.0013,-.236*power,.054,.71)
        if newer:
            # A mostly polished-out crescent on the re-coated face. One
            # strand of the cloth has dragged a harder particle along it.
            field.dab(x+.012,s+.019,.066,.046,-.81,-.072,.056,.71,form=.103)
            field.wipe(x-.074,s-.070,.124,.0094,.93,.58,.148,-.076)
            field.wipe(x-.073,s-.071,.132,.0024,.99,.27,-.201,.075)
            field.wipe(x-.073,s-.071,.135,.0016,.98,.28,.115,-.104)
            field.wipe(x-.011,s+.007,.109,.005,-1.13,.32,-.211,.071)
            field.line(x-.091,s-.052,.022,.0019,2.55,-.00056,-.32,.048)
            field.line(x-.092,s-.054,.020,.0012,2.52,-.00045,-.22,.065)
        else:
            field.wipe(x-.002,s+.004,.088,.012,2.3,.64,-.127,.071)
            field.wipe(x-.016,s+.004,.103,.0031,2.2,.49,.169,-.115)
            field.line(x-.044,s+.081,.081,.0038,.08,.007,-.128,.064)
    # Longer scuffs left by the same cleaning stroke as the chalky halo.
    field.wipe(27.020,3.260,.210,.006,-2.91,.49,-.119,.068)
    field.wipe(27.020,3.261,.216,.011,-2.86,.37,.109,-.112)
    field.line(26.768,3.330,.142,.0035,-.21,-.012,-.144,.068,.33)
    field.line(26.760,3.336,.118,.0018,-.19,-.012,-.132,.057,.42)

def reach_maps():
    data=np.zeros((REACH_H*2,REACH_W,4),'f')
    for i,placement in enumerate(REACHES):
        tile=data[i*REACH_H:(i+1)*REACH_H]
        field=Chart(tile,placement,random.Random(1973+323*i))
        for key in PORT_LIDS:
            if key[0]==(4 if i else 1): disturbed(field,key)
        if i==0:
            # Chordwise airflow crosses the two different ages of paint.
            drawn_lap(field,27.50,3.10,.704,pi*.5,1.,
                      {(0,3):(.146,.77),(1,5):(.118,.52),(0,9):(.213,.83),(1,10):(.235,.47)})
            joint=round((27.50-placement[0])/field.du)
            tile[:,:joint,0]+=.028
            tile[:,:joint,1]-=.036
            field.dab(27.573,3.365,.15,.038,.025,-.047,.04,.71,4)
            field.dab(27.373,3.598,.114,.060,.23,-.037,.062,.67)
            field.dab(27.266,3.312,.133,.06,-.26,-.042,-.048,form=.093)
            field.dab(26.84,3.483,.194,.057,.17,-.041,.026,form=-.12)
            # A long pass of the cleaning cloth turned at the forward
            # edge of the working area. Only the end catches the light.
            field.wipe(27.072,3.311,.237,.044,-2.96,.63,-.041,-.067)
            field.wipe(27.072,3.311,.212,.006,-2.88,.33,-.079,.048)
            field.wipe(27.076,3.318,.222,.014,-2.82,.31,.059,-.039)
            field.line(26.86,3.282,.165,.0026,.22,-.017,-.128,.078,.19)
            field.line(26.875,3.286,.142,.0015,.21,-.016,.084,-.071,.33)
            field.dab(26.66,3.199,.20,.086,.13,.024,.063,.62,form=-.067)
            # The blade skipped on the second plug, leaving two very short
            # arcs in the margin on the opposite side to the grey trails.
            field.wipe(28.092,3.471,.101,.0032,2.12,.49,-.206,.061)
            field.wipe(28.089,3.470,.098,.0023,2.16,.41,.155,-.066)
            trail(field,27.506,3.38,.286,.01,.71)
            trail(field,27.5,3.637,.39,.036,.82)
            trail(field,28.11,3.92,.274,-.012,1.)
            # Paint at the chordwise stringer. Reuse the positions of the
            # common buried fasteners here, even on their faint returns.
            for s in HEAD_ROWS[2:4]:
                for j in range(55,65):
                    x=HEAD_X0+HEAD_PITCH*j
                    if x<base.LE(s)+.65: continue
                    field.wipe(x,s,.006,.002,j*.719,1.8,-.238,.054)
                    field.dab(x+.011,s,.016,.005,-.03,-.092,.047,form=-.038)
            field.dab(28.574,3.957,.73,.025,-.018,-.055,.039,form=-.047)
            worked_edge(field)
        else:
            drawn_lap(field,40.05,8.13,1.04,pi*.5,.76)
            edge=round((40.05-placement[0])/field.du)
            tile[:,:edge,0]-=.023
            tile[:,:edge,1]+=.016
            field.dab(39.144,8.62,.54,.091,.092,-.062,.045,form=.13)
            field.dab(39.74,8.79,.32,.065,.081,.042,-.056,form=-.14)
            field.dab(39.165,8.246,.41,.089,-.18,.028,-.059,form=-.12)
            field.dab(39.375,8.102,.61,.016,.008,-.041,.039,form=-.061)
            trail(field,40.05,8.62,.392,.023,.65)
        for side in (tile,tile[::-1],tile.transpose(1,0,2),tile.transpose(1,0,2)[::-1]):
            a=np.linspace(0.,1.,112,dtype='f')
            side[:112]*=(a*a*(3-2*a))[:,None,None]
    return pack_chart('Inspection_reaches',data)

def pack_chart(name,data):
    """Store byte coefficient tables inside the blend, no files to resolve."""
    h,w,_=data.shape
    data[:,:,0]+=.5
    data[:,:,1]*=2.0
    data[:,:,1]+=.5
    data[:,:,3]+=.5
    np.clip(data,0.,1.,out=data)
    img=bpy.data.images.new('SKIN_'+name,width=w,height=h,alpha=True,is_data=True)
    img.alpha_mode='CHANNEL_PACKED'
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(data.ravel())
    img.update()
    img.pack()
    return img

def make_coefficients():
    rng=random.Random(COAT_SEED)
    root=np.zeros((2048,4096,4),'f')
    field=Chart(root,ROOT_CHART,rng)
    repairs(field)
    root_polish(field)
    runback(field)
    small_covers(field)
    # Thin overspray along the root-side lap. Faint change of value and
    # noticeably different clearcoat either side of the line at s=2.48.
    joint=int((ALONG[0]-field.s)/field.du)
    root[joint:,:,0]+=.037
    root[joint:,:,1]-=.044
    field.dab(23.336,1.879,.29,.219,-.32,-.037,.034)
    field.dab(24.225,1.943,.222,.189,.36,-.021,.029)
    field.wipe(24.19,1.99,.128,.010,.28,.88,-.070,-.064)
    field.wipe(25.17,1.952,.103,.006,-.97,.72,-.049,-.045)
    field.wipe(25.33,2.88,.21,.051,1.42,.82,-.048,-.045)
    skirt=np.linspace(0.,1.,216,dtype='f')
    root[:216]*=skirt[:,None,None]
    root[-216:]*=skirt[::-1,None,None]
    root[:,:216]*=skirt[None,:,None]
    root[:,-216:]*=skirt[None,::-1,None]
    field_image=pack_chart('Root_coefficients',root)
    del field,root
    inset=np.zeros((1024,len(INSETS)*1024,4),'f')
    for i,painter in enumerate((tool_marks,handling,polish_near_walk,outer_lacquer)):
        tile=inset[:,i*1024:(i+1)*1024]
        painter(Chart(tile,INSETS[i],rng))
        # Soft, neutral border for clamping and trilinear filtering.
        for j in range(18):
            weight=max(0.,(j-2)/16)
            tile[j]*=weight
            tile[-j-1]*=weight
            tile[:,j]*=weight
            tile[:,-j-1]*=weight
    return field_image,pack_chart('Local_coefficients',inset),reach_maps()

def coefficients(images):
    """Registration shared by the panels and by the unbroken wing beneath."""
    t=bpy.data.node_groups.new('SKIN_Service_marks','ShaderNodeTree')
    t.interface.new_socket(name='Point',in_out='INPUT',socket_type='NodeSocketVector')
    for label in ('Wash','Satin','Peel','Load','Form','Twist'):
        t.interface.new_socket(name=label,in_out='OUTPUT',socket_type='NodeSocketFloat')
    def node(kind,x,y):
        n=t.nodes.new(kind)
        n.location=(x,y)
        return n
    def bind(a,b):
        if isinstance(a,bpy.types.NodeSocket): t.links.new(a,b)
        else: b.default_value=a
    def vector(op,x,y,*args):
        n=node('ShaderNodeVectorMath',x,y)
        n.operation=op
        for i,a in enumerate(args): bind(a,n.inputs[i])
        return n.outputs[0]
    def image(uv,pic,x,y):
        n=node('ShaderNodeTexImage',x,y)
        n.image=pic
        n.extension='EXTEND'
        n.interpolation='Linear'
        bind(uv,n.inputs[0])
        return n.outputs[0]
    point=node('NodeGroupInput',-1550,160).outputs[0]
    split=node('ShaderNodeSeparateXYZ',-1280,620)
    bind(point,split.inputs[0])
    x0,s0,d=ROOT_CHART
    w,h=4096*d,2048*d
    v=vector('MULTIPLY_ADD',-1190,280,point,(1/w,-1/h,0),(-x0/w,-s0/h,0))
    main=image(v,images[0],-470,320)
    count=len(INSETS)
    for i,(x0,s0,d) in enumerate(INSETS):
        w,h=count*1024*d,1024*d
        a=vector('MULTIPLY_ADD',-1190,-180-i*265,point,(1/w,-1/h,0),(i/count-x0/w,-s0/h,0))
        a=vector('MINIMUM',-974,-180-i*265,a,((i+1)/count-.00052,1.,1.))
        a=vector('MAXIMUM',-765,-180-i*265,a,(i/count+.00052,0.,0.))
        if i==0:
            uv=a
        else:
            cond=node('ShaderNodeMath',-965+i*275,690)
            cond.operation='GREATER_THAN'
            bind(split.outputs[0],cond.inputs[0])
            cond.inputs[1].default_value=INSET_CUTS[i-1]
            mix=node('ShaderNodeMixRGB',-813+i*251,-143-i*257)
            bind(cond.outputs[0],mix.inputs[0])
            bind(uv,mix.inputs[1])
            bind(a,mix.inputs[2])
            uv=mix.outputs[0]
    detail=image(uv,images[1],130,-456)
    # Two longer reaches share a table. A neutral border stops the
    # bilinear filter borrowing a few pixels from the neighbouring row.
    use_outer=node('ShaderNodeMath',-725,-1560)
    use_outer.operation='GREATER_THAN'
    bind(split.outputs[0],use_outer.inputs[0])
    use_outer.inputs[1].default_value=35.
    pick=node('ShaderNodeMixRGB',-402,-1490)
    bind(use_outer.outputs[0],pick.inputs[0])
    for i,(x0,s0,d) in enumerate(REACHES):
        w,h=REACH_W*d,REACH_H*2*d
        y=-1350-255*i
        q=vector('MULTIPLY_ADD',-1580,y,point,(1/w,-1/h,0),(-x0/w,.5*i-s0/h,0))
        q=vector('MINIMUM',-1370,y,q,(1.,.5*(i+1)-.003,0.))
        q=vector('MAXIMUM',-1160,y,q,(0.,.5*i+.003,0.))
        bind(q,pick.inputs[1+i])
    reach=image(pick.outputs[0],images[2],-163,-1350)
    combo=vector('ADD',220,113,main,detail)
    combo=vector('ADD',395,-175,combo,reach)
    norm=vector('MULTIPLY_ADD',525,100,combo,(1.,.5,1.),(-384/255,-192/255,0))
    split=node('ShaderNodeSeparateXYZ',751,100)
    bind(norm,split.inputs[0])
    output=node('NodeGroupOutput',985,100)
    for i in range(3):
        bind(split.outputs[i],output.inputs[i])
    bend=node('ShaderNodeValue',744,-194)
    bend.name='SKIN_Pressure'
    bend.label='Local compliance (m)'
    base.animate(bend.outputs[0],'default_value',pressure,1)
    bind(bend.outputs[0],output.inputs['Load'])
    both=node('ShaderNodeMath',371,-365)
    both.operation='ADD'
    bind(main.node.outputs['Alpha'],both.inputs[0])
    bind(detail.node.outputs['Alpha'],both.inputs[1])
    total=node('ShaderNodeMath',529,-662)
    total.operation='ADD'
    bind(both.outputs[0],total.inputs[0])
    bind(reach.node.outputs['Alpha'],total.inputs[1])
    form=node('ShaderNodeMath',744,-365)
    form.operation='SUBTRACT'
    bind(total.outputs[0],form.inputs[0])
    form.inputs[1].default_value=384/255
    bind(form.outputs[0],output.inputs['Form'])
    twist=node('ShaderNodeValue',749,-571)
    twist.name='SKIN_Twist'
    twist.label='Twist between frames (m)'
    base.animate(twist.outputs[0],'default_value',sheet_twist,1)
    bind(twist.outputs[0],output.inputs['Twist'])
    return t

def sheet_twist(t):
    # Slight phase lag relative to the load and a low 5 Hz component.
    return .000109*sin(1.93*t-1.25)+.000046*sin(3.86*t+.42)+.000010*sin(10*pi*t-.82)

def pressure(t):
    """Small deflection between ribs, in metres. Low frequencies use the
    phase of base._flex. This modifies only the shading normal of the finish,
    never the position of a fastener or the common wing silhouette."""
    return .000174+.000108*sin(1.93*t-.2)+.000043*sin(3.86*t-.8)+.000019*sin(6*pi*t-1.1)

def shader(m, service, detail=False):
    """The same lacquer stack on the permanent ogive and on fine details."""
    t=m.node_tree
    p=t.nodes['Principled BSDF']
    p.location=(650,280)
    t.nodes.get('Material Output').location=(1010,280)
    for n in list(t.nodes):
        if n.type not in ('BSDF_PRINCIPLED','OUTPUT_MATERIAL'):
            t.nodes.remove(n)
    def node(kind,x,y):
        n=t.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def bind(v,s):
        if isinstance(v,bpy.types.NodeSocket):
            t.links.new(v,s)
        else: s.default_value=v
    def math(op,a,b,x,y):
        n=node('Math',x,y)
        n.operation=op
        bind(a,n.inputs[0])
        bind(b,n.inputs[1])
        return n.outputs[0]
    def remap(v,a,b,c,d,x,y):
        n=node('MapRange',x,y)
        for i,val in enumerate((v,a,b,c,d)):
            bind(val,n.inputs[i])
        return n.outputs[0]
    def noise(vec,scale,det,rough,x,y):
        n=node('TexNoise',x,y)
        bind(vec,n.inputs['Vector'])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=det
        n.inputs['Roughness'].default_value=rough
        return n.outputs['Fac']
    if detail:
        attr=node('Attribute',-1240,960)
        attr.attribute_name='SKIN_base'
        col=attr.outputs['Color']
        spec=node('Attribute',-1240,680)
        spec.attribute_name='SKIN_stack'
        sep=node('SeparateXYZ',-1010,620)
        bind(spec.outputs['Vector'],sep.inputs[0])
        rough,metal,coat=sep.outputs
        bind(metal,p.inputs['Metallic'])
    else:
        col=(*WHITE[:3],1.)
        rough,metal,coat=WHITE[3:]
    # E_Flex bends Z. Work entirely in the material's fixed X,Y plane.
    # Otherwise the fine coat texture swims as it samples new 3D slices.
    sheet=node('VectorMath',-1650,211)
    sheet.operation='MULTIPLY_ADD'
    bind(node('TexCoord',-1850,280).outputs['Object'],sheet.inputs[0])
    sheet.inputs[1].default_value=(1.,1.,0.)
    sheet.inputs[2].default_value=(0.,0.,.2737)
    co=sheet.outputs[0]
    history=node('Group',-1390,-1030)
    history.node_tree=service
    bind(co,history.inputs[0])
    clouds=noise(co,3.05,4.1,.56,-1220,240)
    # Long, soft laps from spray and buffing in the direction of flight.
    # Keep them distinct from the shorter, crosswise relief of the frame.
    lap=node('VectorMath',-1480,-280)
    lap.operation='MULTIPLY'
    bind(co,lap.inputs[0])
    lap.inputs[1].default_value=(.56,1.,.88)
    veil=noise(lap.outputs[0],32.,3.3,.54,-1220,-170)
    micro=noise(co,640.,2.1,.49,-1220,-580)
    soft=math('ADD',clouds,remap(veil,0.,1.,.065,.935,-980,-90),-940,180)
    gain=remap(soft,.53,1.47,.906,1.072,-670,260)
    tint=node('MixRGB',-200,380)
    tint.blend_type='MULTIPLY'
    tint.inputs[0].default_value=1.
    bind(col,tint.inputs[1])
    bind(math('ADD',gain,history.outputs[0],-402,98),tint.inputs[2])
    rub=remap(soft,.54,1.44,-.058,.064,-650,0)
    rub=math('ADD',rub,history.outputs['Satin'],-421,-70)
    finish=math('ADD',rough,rub,-120,90)
    # In the long grazing views the denoised film showed short streaks
    # as the substrate crossed ~.274. Keep the enamel base satin, let
    # the clearcoat take the polish, and preserve bare metal bevels.
    satin=remap(coat,.215,.40,.06,.285,56,50) if detail else .285
    finish=math('MAXIMUM',finish,satin,313,50)
    bind(finish,p.inputs['Roughness'])
    bind(coat,p.inputs['Coat Weight'])
    bind(remap(rub,-.098,.216,.033,.176,-153,-195),p.inputs['Coat Roughness'])
    # Undercoat rolls very gently on the frames. Outer lacquer orange peel
    # is less than the relief of the thin joint sealer.
    wav=math('MULTIPLY',clouds,.00022,-790,-310)
    # Broad, very low relief under the coat. No sliding coordinate maps.
    stretch=node('VectorMath',-1410,-1300)
    stretch.operation='MULTIPLY'
    bind(co,stretch.inputs[0])
    stretch.inputs[1].default_value=(3.44,8.6,1.9)
    pillow=noise(stretch.outputs[0],1.,1.55,.38,-1130,-1200)
    response=math('MULTIPLY',history.outputs['Form'],BOW_RESPONSE,-1045,-1590)
    deflection=math('ADD',pillow,response,-850,-1110)
    offset=math('MULTIPLY',deflection,history.outputs['Load'],-480,-1050)
    form=math('MULTIPLY',history.outputs['Form'],REST_BOW,-731,-1430)
    offset=math('ADD',offset,form,-253,-1100)
    # A second bending mode works across the chord as the load
    # reverses. The dark fine lap and the broad lacquer curl independently.
    hinge=node('VectorMath',-1420,-1640)
    hinge.operation='MULTIPLY'
    bind(co,hinge.inputs[0])
    hinge.inputs[1].default_value=(12.3,5.27,.021)
    turn=noise(hinge.outputs[0],1.,.55,.36,-1160,-1760)
    second=math('MULTIPLY',turn,history.outputs['Twist'],-701,-1690)
    wav=math('ADD',wav,math('ADD',second,offset,-293,-1482),-439,-698)
    # Subtle high-frequency value change under the lacquer.
    patina=remap(micro,.21,.76,.962,1.032,-980,-518)
    shade=node('MixRGB',149,490)
    shade.blend_type='MULTIPLY'
    bind(1.,shade.inputs[0])
    bind(tint.outputs[0],shade.inputs[1])
    bind(patina,shade.inputs[2])
    bind(shade.outputs[0],p.inputs['Base Color'])
    weight=math('ADD',.24,history.outputs['Peel'],-885,-790)
    amount=math('MULTIPLY',weight,.000013,-662,-823)
    fine=math('MULTIPLY',micro,amount,-705,-562)
    bump=node('Bump',80,-440)
    bump.inputs['Strength'].default_value=1.
    bump.inputs['Distance'].default_value=1.
    bump.inputs['Filter Width'].default_value=.68
    bind(math('ADD',wav,fine,-430,-460),bump.inputs['Height'])
    bind(bump.outputs[0],p.inputs['Coat Normal'])
    bind(bump.outputs[0],p.inputs['Normal'])

class Sheet:
    """One batch per type of detail. All vertices follow the same camber."""
    def __init__(self):
        self.xyz=[]
        self.faces=[]
        self.albedo=[]
        self.stack=[]

    @staticmethod
    def clearance(x,s):
        # base.Z is the ideal continuous camber. Its triangulation is up
        # to .39 mm lower at the root. Taper the outer lip onto that shell.
        loc=Sheet.wing.ray_cast((x,-s,1.),(0.,0.,-1.))[0]
        return base.Z(x,s)-loc.z if loc is not None else 0.

    def point(self,x,s,h,finish):
        i=len(self.xyz)
        self.xyz.append((x,-s,base.Z(x,s)+h))
        self.albedo.extend((*finish[:3],1))
        self.stack.extend(finish[3:])
        return i

    def join(self,a,b,closed=True):
        for i in range(0 if closed else 1,len(a)):
            self.faces.append((a[i-1],a[i],b[i],b[i-1]))

    def emit(self,kind,col,mat):
        if not self.faces: return
        name='SKIN_'+kind
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.xyz,[],self.faces)
        me.update()
        me.polygons.foreach_set('use_smooth',np.ones(len(self.faces),dtype=np.bool_))
        a=me.color_attributes.new('SKIN_base','FLOAT_COLOR','POINT')
        a.data.foreach_set('color',np.asarray(self.albedo,dtype='f'))
        s=me.attributes.new('SKIN_stack','FLOAT_VECTOR','POINT')
        s.data.foreach_set('vector',np.asarray(self.stack,dtype='f'))
        me.materials.append(mat)
        ob=bpy.data.objects.new(name,me)
        col.objects.link(ob)
        ob.parent=base.jet()
        base.flex(ob)

    def round(self,x,s,n,profile,phase=0.,slot=False,worn=False,cap=False,paint=0.,fit=False):
        """Profiles run from centre outwards. Slot contours pass through
        two semicircles connected by the straight walls of the screwdriver cut.
        """
        prev=None
        for row in profile:
            r,h,shade,*bar=row
            ring=[]
            for j in range(n):
                t=TURN*(j+.5)/n
                if slot:
                    # Bias polar samples to both rounded ends of the drive.
                    # Use identical rays for the bar and its circular seat.
                    t-=.342*sin(2*t)
                ca,sa=cos(t),sin(t)
                distance=r
                if bar:
                    if abs(ca)*r<=abs(sa)*bar[0]:
                        distance=r/abs(sa)
                    else:
                        distance=abs(ca)*bar[0]+sqrt(max(0.,r*r-(sa*bar[0])**2))
                a,b=distance*ca,distance*sa
                f=shade
                if slot:
                    a,b=a*cos(phase)-b*sin(phase),a*sin(phase)+b*cos(phase)
                    if shade is SATIN:
                        # Enamel has worn off one ear of the drive. The
                        # two flats either side are part of the same cam.
                        f=blend(blend(ALLOY,STEEL,.37),SATIN,
                                .51+.37*sin(t+.44)+.11*sin(5*t+phase))
                    if shade is HONED:
                        flat=.45+.29*cos(2*t-1.2)+.23*cos(9*t)
                        f=blend(KEY,HONED,flat)
                    if shade is BURNISH:
                        f=blend(ALLOY,BURNISH,min(1.,.67+.43*cos(5*t+phase)+.19*sin(11*t)))
                    elif shade is BRUSH:
                        f=blend(ALLOY,BURNISH,.53+.45*cos(4*t+phase))
                    if worn and bar and r>.00056:
                        f=blend(f,BURNISH,min(.95,.76*max(0,sin(3*t+.39)+.21*sin(6*t+phase))**3))
                    if paint and not bar:
                        # A remnant of overspray bridges only part of the
                        # countersink. Disturb its edge where a bit has slipped.
                        v=t+phase
                        mask=.47+.39*cos(v+phase)+.27*cos(2*v-.7)+.22*cos(7*v+phase)+.12*sin(13*v-t)
                        coat=max(0.,min(1.,paint*mask))
                        if r>HEAD+.0016: coat=0
                        f=blend(f,WHITE,coat)
                step=h-self.clearance(x+a,s+b) if fit else h
                ring.append(self.point(x+a,s+b,step,f))
            if prev is not None: self.join(prev,ring)
            elif cap: self.faces.append(tuple(ring[::-1]))
            prev=ring

# The low port mounts look past the master lock. Two more rows of covers
# resolve in these views. The smaller covers have no centre drive. Their
# six fixings are painted in and recessed, unlike the eight on a big lid.
# angular samples, screw samples, phase, degree of overspray, lacquer
PORT_LIDS = {
    (1,7):  (128,20, .296,.52, (.758,.783,.789,.302,.055,.59)),
    (1,8):  (108,16,-.161,.78, (.746,.733,.673,.350,.043,.46)),
    (1,9):  (108, 0, .098,.15, (.784,.779,.728,.324,.066,.49)),
    (4,19): (160,22, .077,.36, (.757,.755,.702,.316,.057,.53)),
    (4,20): (112,16,-.229,.63, (.781,.785,.749,.330,.047,.46)),
}
PLUG_BOLT_CIRCLE = .0905
PLUG_COUNT = 6

def plug_heads(key,x,s):
    """Centres and clocking in the same order for sheet and paint."""
    _,_,phase,fog,_=PORT_LIDS[key]
    rnd=random.Random(SEED+101*key[0]+key[1])
    for j in range(PLUG_COUNT):
        a=phase+TURN*j/PLUG_COUNT
        xx=x+PLUG_BOLT_CIRCLE*cos(a)
        ss=s+PLUG_BOLT_CIRCLE*sin(a)
        turn=rnd.uniform(-pi,pi)
        cover=max(.04,min(.98,fog+rnd.uniform(-.37,.35)))
        if j==1 and key in ((1,7),(4,19)): cover=.04
        # Two disturbed seats across the older plug. The other slots are
        # almost full of paint. Only one of these was opened more recently.
        if key==(1,8) and j in (1,3,5): cover={1:.10,3:.27,5:.34}[j]
        yield xx,ss,turn,cover

def plug_screws(batch,x,s,key):
    _,n,_,_,paint=PORT_LIDS[key]
    for xx,ss,theta,fog in plug_heads(key,x,s):
        # Tapered slotted seat. Enough paint remains in the slot of the
        # covered ones to lose the line, while the turned heads catch light.
        face=blend(ALLOY,paint,.07+.90*fog)
        seat=blend(STEEL,paint,.045+.51*fog)
        edge=blend(KEY,face,.12+.81*fog)
        groove=blend(SLOT,PAINT,.35*fog)
        h=.00021
        cut=.00375
        shape=[(.00068,h+.000033,groove,cut),
               (.00095,h+.000135,groove,cut),
               (.00137,h+.000389-.000062*fog,edge,cut),
               (.00512,h+.000312,face),
               (.00561,h+.000201,seat),
               (.00604,h+.000037,seat),
               (.00698,h-.000018,paint)]
        batch.round(xx,ss,n,shape,theta,slot=True,cap=True,worn=fog<.42,paint=.48*fog)

def port_lid(batch,x,s,r,key):
    """Slightly cupped sheet, painted radius, sealant and a scarf back
    to the actual triangle surface. Heights in mm. The outer lip eases
    onto the triangulation to avoid a floating edge at grazing incidence.
    """
    n,_,phase,fog,paint=PORT_LIDS[key]
    phi=x*5.71+s*1.77
    rim=((r*.29,.144,paint),(r*.64,.168,paint),(r-.014,.206,paint),
         (r-.006,.216,paint),(r-.0041,.316,PAINT),(r-.00327,.418,PAINT),
         (r-.00263,.356,ALLOY),(r-.00187,.104,SEAL),(r-.00034,.065,SEAL),
         (r+.00062,.204,ALLOY),(r+.00168,.181,PAINT),
         (r+.0063,.089,WHITE),(r+.0148,-.054,WHITE))
    rng=random.Random(SEED+key[0]*309+key[1])
    rim_rub=[]
    for j in range(n):
        a=TURN*j/n
        rough=.18*cos(6*a+phi)+.12*sin(15*a+2*phi)+.08*cos(31*a-phi)+rng.uniform(-.06,.06)
        # A pry left a short pale arc on a thin side of the paint.
        pry=max(0.,cos(a-phase+.87))**46
        bare=max(0.,min(1.,.64-.66*fog+.45*cos(3*a+phi)+rough+pry))
        bead=.66*max(0.,cos(5*a+phi))**7
        bridge=max(0.,min(1.,.72*fog+.32*sin(4*a+phi)+rough-.62*bare+bead))
        rim_rub.append((a,rough,bare,bridge,pry))
    prev=None
    for radius,h,shade in rim:
        ring=[]
        for a,rough,bare,bridge,pry in rim_rub:
            z=h
            f=shade
            d=radius
            if shade is SEAL:
                f=blend(blend(SLOT,SEAL,.75-.57*bare),paint,.87*bridge)
                d+=(.0006*rough+.00052*bridge-.00021*pry) * (1 if radius<r-.001 else -.36)
                z+=.179*bridge
            elif shade is ALLOY:
                f=blend(blend(PAINT,paint,.77),blend(KEY,HONED,.83*bare),bare)
                z+=.047*rough+.042*pry
            elif shade is PAINT:
                f=blend(paint,HONED,.72*bare)
                z+=.101*rough+.046*pry-.052*bridge
            xx,ss=x+d*cos(a),s+d*sin(a)
            step=z*.001
            if radius>r+.002:
                fade=min(1.,(radius-r-.002)/.0128)
                step-=fade*batch.clearance(xx,ss)
            ring.append(batch.point(xx,ss,step,f))
        if prev is None: batch.faces.append(tuple(reversed(ring)))
        else: batch.join(prev,ring)
        prev=ring

    if key==(1,7):
        # Three planes at the pry point, millimetres along and across
        # the rim. A broken triangle of primer beneath the cool finish.
        a=phase-.87
        c,t=cos(a),sin(a)
        tip=[]
        for dr,dt,h,shade in ((-3.2,-2.4,.46,ALLOY),(-3.3,1.1,.44,PRIMER),
                              (-5.6,2.2,.355,PRIMER),(-9.4,1.7,.288,PRIMER),
                              (-5.3,-.98,.348,STEEL)):
            d=r+dr*.001
            tip.append(batch.point(x+d*c-dt*.001*t,s+d*t+dt*.001*c,h*.001,shade))
        batch.faces.extend([(tip[4],tip[k+1],tip[k]) for k in range(3)])

def plate(batch,x,s,r,key,rng):
    """Curved access panel. Intact enamel lips, thin sealer, intermittent
    broken arcs of burnish on the edge released by a quarter-turn wrench.
    """
    if key in PORT_LIDS:
        port_lid(batch,x,s,r,key)
        return
    if key==(5,22):
        # The narrow open ring lost half of its outline at grazing angle.
        # Seat the enamel in the ring. The centre has a lower gloss.
        sheet=blend(WHITE,PAINT,.55)
        batch.round(x,s,48,[(.057,.00014,sheet),(r-.0061,.00017,sheet),
                           (r-.0032,.00025,PAINT),(r-.0020,.000105,SEAL),
                           (r-.0002,.000070,SEAL),(r+.0011,.00015,PAINT),
                           (r+.0034,-.00006,WHITE)],cap=True,fit=True)
        return
    if key not in FORE:
        n=112 if key in CLOSE_FITTINGS else (72 if key[0]<2 and key[1]<11 else 48)
        batch.round(x,s,n,[(r-.0049,.00013,WHITE),
                           (r-.0029,.00018,PAINT),
                           (r-.0020,.000095,SEAL),
                           (r-.0002,.000098,SEAL),
                           (r+.0011,.00015,PAINT),
                           (r+.0023,.00011,WHITE)])
        return
    n=(384,144,128)[FORE.index(key)]
    full=key==FORE[0]
    cover=COLD if key==FORE[1] else blend(WHITE,PAINT,.16 if full else .12)
    phase=rng.uniform(0,TURN)
    angles=[TURN*j/n for j in range(n)]
    # High spots are almost filled by paint. The broad dark edge resolves to
    # primer, clear machining, then the much narrower flexible joint itself.
    masks=[]
    for a in angles:
        edge=.5+.22*sin(4*a+phase)+.17*cos(11*a+2.1*phase)+.067*cos(42*a)+rng.uniform(-.04,.04)
        polish=min(1.,max(.016,.38+.45*cos(4*a-2.23)+.24*sin(19*a)+.16*cos(36*a+phase)+rng.uniform(-.09,.09)))
        if not full: polish*=.95 if key==FORE[1] else .74
        filled=min(.88,max(.0,(edge-.43)*1.95))
        masks.append((edge,polish,filled))
    # The curved plate itself, up to 0.20 mm above base.Z. One side is
    # burnished in patches, at most a few tenths of a mm proud of this.
    profile=[(r*j/10,.20,cover) for j in range(1,10)]
    profile += [(r-.00610,.203,cover), (r-.00480,.226,cover),
                (r-.00391,.325,PAINT), (r-.00357,.423,PAINT),
                (r-.00322,.485,PAINT), (r-.00297,.492,PAINT),
                (r-.00246,.467,ALLOY), (r-.00193,.310,ALLOY),
                (r-.00148,.117,ALLOY), (r-.00120,.047,SEAL),
                (r-.00051,.040,SEAL), (r-.00031,.064,SEAL),
                (r+.00010,.150,ALLOY), (r+.00037,.186,PAINT),
                (r+.00086,.191,PAINT), (r+.00125,.163,WHITE),
                (r+.00240,.114,WHITE), (r+.00540,.041,WHITE),
                (r+.00700,-.006,WHITE), (r+.00860,-.038,WHITE)]
    prev=None
    for radius,h,shade in profile:
        ring=[]
        for j,(a,(edge,polish,filled)) in enumerate(zip(angles,masks)):
            tint=shade
            lip=.09*(edge-.5)
            dr=0.
            if shade is SEAL:
                if key==FORE[1]:
                    # Repaint almost bridges the little cover at two points.
                    filled=max(filled,max(0.,cos(a-.92))**54, .77*max(0.,cos(a+1.47))**38)
                tint=blend(SEAL,PAINT,filled*.70)
                dr=(edge-.52)*.00037
            if shade is ALLOY:
                tint=blend(blend(PAINT,ALLOY,.12+.42*edge),BURNISH,polish)
                dr=(edge-.52)*.00013
            if shade is PAINT:
                tint=blend(PAINT,BRUSH,polish*.34)
            if full:
                # Wax softens part of the edge. A short reach of the
                # working side has lost the overspray down to satin metal.
                strip=.78*max(0,cos(a-.68))**15+.42*max(0,cos(a+1.88))**22
                paint=max(0.,min(.94,.29+.50*filled+.19*sin(3*a)-strip))
                if shade is ALLOY:
                    tint=blend(blend(SATIN,BURNISH,polish*.76),cover,paint)
                if shade is PAINT:
                    tint=blend(tint,cover,.65)
            else:
                # Through the enamel only an arc of the old rim is bare.
                # Soft paint bridges parts of the narrower plug seal.
                newer=key==FORE[1]
                arc=max(0,cos(a+(.77 if newer else -1.45)))**24
                mist=min(.95,max(0.,(.66 if newer else .37)+.24*cos(3*a+phase)-arc+.18*filled))
                if shade is ALLOY or shade is PAINT:
                    tint=blend(tint,cover,mist)
                if radius<r-.0048:
                    # Very shallow cupping. Feather the band which was
                    # under masking tape into the painted face of the plug.
                    q=radius/r
                    shade_edge=(.39+.24*cos(a+phase)+.12*sin(3*a))*q**8
                    tint=blend(cover,PAINT,shade_edge)
            xx=x+(radius+dr)*cos(a)
            ss=s+(radius+dr)*sin(a)
            z=h*.001
            if r-.004<=radius<r-.0014:
                z+=(h-.055)*lip*.001
                if full: z-=(h-.142)*paint*.00061
                # The smaller inspection covers have a shallower bead.
                if not full:
                    z=.000052+(.71 if newer else .64)*(z-.000052)
                    z+=.000087*arc
            if not full and radius<r-.0061:
                z+=.000121*((radius/(r-.0061))**2-1.)*(.85+.14*cos(a))
            if radius>r+.0018:
                fade=min(1.,max(0.,(radius-r-.0018)/.005))
                z-=fade*batch.clearance(xx,ss)
            ring.append(batch.point(xx,ss,z,tint))
        if prev is None: batch.faces.append(tuple(ring[::-1]))
        else: batch.join(prev,ring)
        prev=ring

def primer_nick(batch,x,s):
    """Little triangular exposure at the inboard margin of the big access lid."""
    theta=-.84
    ca,sa=cos(theta),sin(theta)
    x+=LARGE*ca
    s+=LARGE*sa
    # Narrow torn edge and two pinpricks next to it.
    for tri in (((-3.21,-1.95,.502),(-3.37,1.30,.48),(-6.71,.66,.284)),
                ((-3.05,-2.66,.496),(-3.21,-2.32,.521),(-3.80,-2.65,.492)),
                ((-5.78,1.16,.316),(-6.08,1.72,.303),(-6.64,1.62,.307))):
        points=[]
        for j,(u,v,h) in enumerate(tri):
            shade=(PRIMER,BRUSH,PRIMER)[j]
            points.append(batch.point(x+(u*ca-v*sa)*.001,s+(u*sa+v*ca)*.001,h*.001,shade))
        batch.faces.append(tuple(points[::-1]))

def fitting(batch,x,s,key,k,theta,rng):
    """Recess, burnished line and seat of a slotted flush head. k=-1 for lock."""
    lock=(k==-1)
    close=key in CLOSE_FITTINGS
    worn=(*key,k) in SCARRED
    R=DRIVE if lock else HEAD
    z=.00020 if key in FORE or key in PORT_LIDS else .000055
    if close:
        l=.00930 if lock else .00379
        mat=SATIN if lock else blend(ALLOY,PAINT,rng.uniform(.21,.72))
        if key==FORE[0] and not lock:
            # One replaced head with much less primer, two almost painted in.
            if k==3: mat=blend(ALLOY,STEEL,.41)
            if k in (5,7): mat=blend(PAINT,WHITE,.43 if k==7 else .17)
        wall=STEEL if lock else SLOT
        if lock:
            # A low crosspiece captured in an oval seat. Its alloy centre
            # takes the tool, the dark margin below it retains the compound.
            core=[(.00074,z+.000638,KEY,l),(.00102,z+.00061,KEY,l),
                  (.00131,z+.000538,HONED,l),(.00158,z+.000411,BURNISH,l),
                  (.00177,z+.000222,BRUSH,l),(.00190,z+.0001,STEEL,l),
                  (.00232,z+.000055,SLOT,l),(.00251,z+.000090,wall,l),
                  (.00264,z+.000230,STEEL,l),(.00292,z+.000325,BRUSH,l),
                  (.00317,z+.000360,mat,l)]
        else:
            u=.00083
            core=[(u*.55,z+.000052,SLOT,l), (u*.78,z+.000071,SLOT,l),
                  (u*.91,z+.000155,wall,l), (u,z+.000242,wall,l),
                  (u+.00021,z+.00033,BURNISH,l),
                  (u+.00043,z+.000407,BRUSH,l), (u+.00052,z+.00045,mat,l)]
        if lock:
            # A narrow round retaining lip, compressed flat at its crest.
            # Leave a dark groove around the turning part. Only the bevel
            # picks up a bright piece of the sky.
            shoulder=[(.01255,z+.000330,SATIN),
                      (.01283,z+.000212,ALLOY),(.01295,z+.000087,STEEL),
                      (.01338,z+.000052,SLOT),(.01354,z+.000132,STEEL),
                      (.01380,z+.000412,HONED),(.01402,z+.000456,KEY),
                      (.01435,z+.000462,HONED),(.01468,z+.000364,BURNISH),
                      (.01495,z+.000227,BRUSH)]
        else:
            shoulder=[(R-.00166,z+.000472,mat),
                      (R-.00132,z+.000456,mat),
                      (R-.00088,z+.000399,HONED),
                      (R-.00038,z+.000242,BURNISH),
                      (R-.00009,z+.000126,BRUSH)]
        profile=core+shoulder+[
                 (R,z+.00009,STEEL),
                 (R+.00015,z+.00007,SEAL),
                 (R+.00043,z+.000078,SEAL),
                 (R+.00088,z+.000155,PAINT),
                 (R+.0014,z+.000075,PAINT),
                 (R+.0023,z+.000036,WHITE)]
        n=(96 if lock else 68) if key==(0,3) else (36 if lock else 20)
        coat=0 if lock else (.18,.31,.27,.0,.16,.74,.09,1.12)[k]
        batch.round(x,s,n,profile,theta,True,worn,cap=True,paint=coat)
    else:
        n=16 if lock else 12
        mat=STEEL if lock else blend(ALLOY,PAINT,rng.uniform(.12,.62))
        batch.round(x,s,n,[(R*.81,z+.00020,mat),(R,z+.0001,SEAL),
                           (R+.001,z+.0001,PAINT)],cap=True)
        l=.012 if lock else .0047
        w=.0025 if lock else .0009
        corners=[batch.point(x+a*cos(theta)-b*sin(theta),
                             s+a*sin(theta)+b*cos(theta),z+.00028,ALLOY if lock else STEEL)
                 for a,b in ((-l,-w),(-l,w),(l,w),(l,-w))]
        batch.faces.append(tuple(corners))

def access_plates(col,mat,rng):
    for row,s in enumerate(COVER_ROWS):
        plates,heads=Sheet(),Sheet()
        for j in range(MAX_COVERS):
            x=COVER_X0+COVER_PITCH*j
            if x>43.8 or x<base.LE(s)+1.1: continue
            key=(row,j)
            if key==(0,3): x=base.LID[0]
            plate(plates,x,s,LARGE if j%3==0 else SMALL,key,rng)
            if key==FORE[0]: primer_nick(plates,x,s)
            if j%3:
                if key in PORT_LIDS: plug_screws(heads,x,s,key)
                continue
            fitting(heads,x,s,key,-1,-.463648,rng)
            for k in range(BOLTS):
                ang=TURN*k/BOLTS
                fitting(heads,x+BOLT_CIRCLE*cos(ang),s+BOLT_CIRCLE*sin(ang),
                        key,k,ang*1.7+j,rng)
        plates.emit('Panels_%02d'%row,col,mat)
        heads.emit('Locks_%02d'%row,col,mat)

def seam(batch,a,b,w,fill,rng):
    """Feather the sprayed sides into a straight narrow seal. In the root
    close-up seat the meniscus on the triangulation, down to paint thickness.
    """
    x,s=a
    dx,ds=b[0]-x,b[1]-s
    length=hypot(dx,ds)
    near=s==ALONG[0] and ds==0
    ox,os=-ds/length*w*.5,dx/length*w*.5
    if near:
        split=26.8-x
        steps=np.r_[np.linspace(0.,split,660,endpoint=False),np.linspace(split,length,370)]
    else:
        steps=np.linspace(0.,length,1+ceil(length/(.032 if x<29. else .067)))
    prev=None
    phase=rng.uniform(0.,TURN)
    for f in steps.tolist():
        t=f/length
        fade=.50+.28*sin(f*9+phase)+.16*cos(f*26)+rng.uniform(-.05,.05)
        seal=blend(SEAL,PAINT,(.62 if fill else .14)+.28*fade)
        side=blend(ALLOY,PAINT,.64+.28*fade)
        band=1+.1*sin(f*14+phase)
        if near and f<=split:
            press=.5+.29*sin(37*f)+.13*cos(65*f+phase)+.07*sin(232*f)
            # Several short runs of paint cross the join but leave its
            # wavering edge visible at different grazing angles.
            seal=blend(blend(seal,SEAL,.54),PAINT,.39*press**2)
            lower=blend(ALLOY,PAINT,.39+.26*press)
            upper=blend(ALLOY,PAINT,.43+.38*fade)
            q=.29*band*(1.02-.35*press)
            profile=((-1.45,-.049,WHITE),(-.94,.050,WHITE),(-.53,.092,side),
                     (-.425,.126,lower),(-q,.051,seal),(q,.046,seal),
                     (.382,.127,upper),(.68,.088,PAINT),(.94,.051,WHITE),
                     (1.35,-.046,WHITE))
        else:
            profile=((-1.,.094,WHITE),(-.55,.117,side),(-.27,.073,seal),
                     (.24,.074,seal),(.57,.13,side),(1.,.064,WHITE))
        if prev is not None and len(prev)>len(profile):
            # Transition to coarser tessellation beyond the near field.
            prev=[prev[k] for k in (1,2,4,5,7,8)]
        section=[]
        for v,h,cl in profile:
            xx=x+dx*t+ox*v*band
            ss=s+ds*t+os*v*band
            # Fit the first cross section to the sweep of the return.
            # A square end 25 mm back left the filled lap hanging in air.
            if not f and ds==0 and s==3.95:
                xx=base.LE(ss)+base.STRIP+.0024
            offset=batch.clearance(xx,ss) if near and f<=split else 0.
            section.append(batch.point(xx,ss,h*.001-offset,cl))
        if prev is not None: batch.join(prev,section,False)
        prev=section

def panel_joints(col,mat,rng):
    batch=Sheet()
    for s in ALONG:
        seam(batch,(base.LE(s)+.60,s),(44.60,s),.006,s in FILLED,rng)
    for x in ACROSS:
        s=1.58
        while base.LE(s+.10)<x-.60: s+=.1
        # Terminate under the aft half of the lacquer at the return.
        # The 100 mm station step alone left a conspicuous gap at x 27.50.
        lo,hi=s,s+.11
        for _ in range(13):
            mid=(lo+hi)*.5
            if x-base.LE(mid)>base.STRIP+.003: lo=mid
            else: hi=mid
        s=lo
        lo=1.58
        # The 35.90 station runs right through several cover centres in
        # plan. Keep the station but stop the seal at their machined edges.
        for row in COVER_ROWS:
            if row>s: continue
            j=round((x-COVER_X0)/COVER_PITCH)
            centre=COVER_X0+COVER_PITCH*j
            r=SMALL if j%3 else LARGE
            if centre<base.LE(row)+1.1 or abs(x-centre)>=r: continue
            reach=sqrt(r*r-(x-centre)**2)
            seam(batch,(x,lo),(x,row-reach),.0042,False,rng)
            lo=row+reach
        if s>lo: seam(batch,(x,lo),(x,s),.0042,False,rng)
    batch.emit('Hairlines',col,mat)

def return_head(batch):
    """One turned fixing just behind the return. Worn slotted crown and
    a pressed annulus embedded in the lacquer, all on the shell triangles."""
    x,s=base.LE(5.44)+.612,5.44
    bar=.00338
    face=blend(WHITE,SATIN,.54)
    floor=blend(STEEL,PAINT,.55)
    profile=((.00046,.000079,floor,bar),(.00076,.000132,floor,bar),
             (.00106,.000221,HONED,bar),(.00136,.000243,face,bar),
             (.00494,.000193,face),(.00531,.000125,SATIN),
             (.00562,.000049,SEAL),(.00607,.000077,SEAL),
             (.00652,.000198,HONED),(.00720,.000111,WHITE),(.00876,-.00004,WHITE))
    batch.round(x,s,32,profile,.99,slot=True,worn=True,cap=True,paint=.73,fit=True)

def flush_head(batch,x,s,depth,rng):
    """No protruding shank. An impression under uneven filler and a broken
    annulus where the enamel has sunk, almost disappearing on some heads.
    """
    n=28
    phi=rng.random()*TURN
    trace=.5+.5*depth
    face=blend(WHITE,ALLOY,.70*depth)
    outer=blend(WHITE,PAINT,depth)
    width=rng.uniform(.95,1.05)
    profile=((.0026,.098,face),(.0048,.092,face),
             (.00529,.081,outer),(.00561,.047,SEAL),
             (.00599,.057,SEAL),(.00635,.119,outer),
             (.00691,.103,outer),(.00761,.046,WHITE),(.0088,-.034,WHITE))
    prev=None
    for r,h,tone in profile:
        ring=[]
        for k in range(n):
            a=TURN*k/n
            lacquer=.48+.30*cos(2*a+phi)+.16*cos(5*a+phi)+.06*sin(10*a-phi)
            f=blend(outer,SEAL,trace*(.25+.73*lacquer)) if tone is SEAL else tone
            xx,ss=x+r*width*cos(a),s+r*width*sin(a)
            z=(h*(.85+.19*lacquer))*.001-batch.clearance(xx,ss)
            ring.append(batch.point(xx,ss,z,f))
        if prev is None: batch.faces.append(tuple(ring[::-1]))
        else: batch.join(prev,ring)
        prev=ring

def fasteners(col,mat,rng):
    batch=Sheet()
    for s in HEAD_ROWS:
        for j in range(MAX_HEADS):
            x=HEAD_X0+j*HEAD_PITCH
            if x>44.53 or x<base.LE(s)+.65: continue
            depth=rng.uniform(.07,.73)
            if x<26.35 and s<3:
                # Paint pulled on the edge of one of the root panels.
                if s==HEAD_ROWS[0] and j in (25,27): depth=.86
                if s==HEAD_ROWS[1] and j in (24,25): depth=.71
                flush_head(batch,x,s,depth,rng)
                continue
            face=blend(WHITE,ALLOY,depth)
            edge=blend(PAINT,SEAL,depth)
            batch.round(x,s,12,[(.0048,.000135,face),(.00562,.000089,edge),
                               (.00634,.000059,PAINT)],cap=True)
    return_head(batch)
    batch.emit('Buried_heads',col,mat)

def walk_dashes(col,mat,rng):
    batch=Sheet()
    for run,((x,s),(u,v)) in enumerate(zip(WALK,WALK[1:])):
        L=hypot(u-x,v-s)
        dx,ds=(u-x)/L,(v-s)/L
        n=max(1,round(L/.205))
        for j in range(n):
            worn=(run,j) in WORN_DASHES
            m=12 if worn else 3
            face=blend(INK,PAINT,rng.uniform(.012,.059))
            prev=None
            for i in range(m+1):
                b=.032*(i/m-.5)
                end=rng.uniform(.48,.56) if worn else .56
                row=[]
                for k in (0,.035,.30,end-.034,end):
                    a=L*(j+k)/n
                    c=blend(face,PAINT,rng.uniform(.10,.55)) if worn and k==end else face
                    row.append(batch.point(x+a*dx-b*ds,s+a*ds+b*dx,.00034,c))
                if prev is not None: batch.join(row,prev,False)
                prev=row
    batch.emit('Walk',col,mat)


def hinge_normals():
    """Roll the highlight off at the machined corners of the upper skin.
    In Cycles the smooth top otherwise inherits the end walls' normals over
    a whole grid cell. Mark only the upper hinge and control rim edges sharp.
    No split vertices, control motion changes or remeshing of the shared wing.
    """
    hinge=shared._WING_HINGE
    for label in ('Ogive','Elevon1','Elevon2','Elevon3'):
        ob=bpy.data.objects[base.JET+'.Port.'+label]
        me=ob.data
        rim=set()
        for p in me.polygons:
            if p.use_smooth: continue
            for j in p.loop_indices:
                idx=me.loops[j].edge_index
                a,b=me.edges[idx].vertices
                x,y,z=(me.vertices[a].co+me.vertices[b].co)*.5+ob.location
                if not 1.41 < -y < base.TIP_START or x<hinge-.011: continue
                if abs(z-base.Z(x,y))<.001:
                    rim.add(idx)
        for idx in rim:
            me.edges[idx].use_edge_sharp=True
        me.update()

def build():
    from mathutils.bvhtree import BVHTree
    me=bpy.data.objects[base.OGIVE].data
    Sheet.wing=BVHTree.FromPolygons([p.co for p in me.vertices],
                    [p.vertices[:] for p in me.loop_triangles],all_triangles=True)
    col=bpy.data.collections.new('SKIN')
    bpy.context.scene.collection.children.link(col)
    mat=base.skin('SKIN').copy()
    mat.name='SKIN_Inspection'
    service=coefficients(make_coefficients())
    shader(mat,service,True)
    rng=random.Random(SEED)
    access_plates(col,mat,rng)
    panel_joints(col,mat,rng)
    fasteners(col,mat,random.Random(SEED+1))
    walk_dashes(col,mat,random.Random(SEED+2))
    shader(base.skin('SKIN'),service)
    Sheet.wing=None
    hinge_normals()
    base.clear_marks('SKIN')
