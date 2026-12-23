"""Eagle • descent stage in the adapter, from opening through extraction.

Shared LM-5 supplies the complete folded mechanism and all fixed interfaces.
Everything here is built on those datums, including the film under compression.
The hard Sun and movement of the four doors make the highlights travel.
"""
import bpy, math, random
from mathutils import Vector as V
from math import sin, cos, exp, pi, tau
import shared, base

SEED = 16969
LEGS = ('Front','Left','Aft','Right')   # ladder, +X, aft, -X
BAYS = range(8)
SIDES = (-1, 1)
APOTHEM = 2.06
HALF = APOTHEM*math.tan(pi/8)
HINGE = V(shared.LM_HINGE)
Z_JOIN = shared.LM_DECK_Z
# Each return has a separate crimp and at the listed ends a pinched fold.
PINCH = ((0,-1),(0,1),(1,-1),(1,1),(2,-1),(2,1),(3,1),(4,-1),
         (5,1),(6,1),(7,-1),(7,1))
DARK_LAPS = ((1,-1,2.50),(1,1,2.10),(2,-1,2.40),
             (7,1,1.86),(3,-1,2.67),(5,1,2.86),
             (0,1,2.21),(1,1,1.82),(2,-1,2.018),(1,-1,2.557))
NICKEL_LAPS = ((1,-.42,.71),(3,.12,.50),(7,-.46,.31))
SILVER_TABS = ((1,-1,1.91),(1,1,2.63),(0,1,2.85),
               (2,-1,1.79),(3,1,2.28),(7,1,2.67),
               (0,1,2.375),(1,1,2.323))
# Pinched lips at the heads of the gold bays. One interrupted fold twice
# across the ladder side, one each elsewhere. Positions in the bay frame.
APRON = ((0,-.854,.076,2.737),(0,.061,.854,2.801),(2,-.854,.854,2.713),
         (4,-.854,.854,2.756),(6,-.854,.854,2.817))
BACKS = (0,1,2,3)
TIE_POS = (.23, .47, .86)
AMBER_REPAIRS = (0,1)
BAND_Z = (-1.486, -1.247, -.82)
N_ARC = 23

# The downward jets face the black side. The seams of the silver back are
# crimped into a stiff binding, making the rest of the foil pucker in toward it.
DEFLECTOR_EDGE = math.radians(47)/2
GUARD_U,GUARD_V = 24,42
GUARD_RIVETS=27
GUARD_DARTS=48
SHIELD_FOLDS=((.19,.031,.365,.832,.171,.021),(.354,.12,.42,.64,.141,-.009),
              (.615,.03,.411,.711,.118,.024),(.627,.975,.47,.46,.108,.015),
              (.65,.58,.881,.103,.206,-.008),(.81,.22,.694,.758,.127,.008),
              (.263,.266,.121,.431,.084,-.006),
              (.38,.072,.514,.616,.065,-.015),(.52,.012,.41,.41,.078,.011),
              (.702,.076,.59,.67,.108,-.013),(.607,.51,.677,.28,.074,.013))

# Physical folds. Constrain the triangulation along the ridges so a long
# reflection can run right down the edge of a buckle, even in the wide shot.
# Depth is in metres. The coordinates in each rectangle range from 0 to 1.
FACE_STEPS = (38,32)
PLEAT_STEPS = 14
# Along the -Y and +X bays, then around the back.
GOLD_FOLDS = [
    [(.04,.23,.73,.68,.15,.078),(.94,.06,.55,.53,.21,.056),
     (.38,.022,.19,.68,.11,-.052),(.25,.34,.86,.29,.082,.046),
     (.66,.31,.79,.72,.16,-.046),(.68,.27,.93,.48,.108,.053),
     (.635,.57,.891,.106,.064,.071),(.714,.537,.935,.182,.071,-.052)],
    [(.92,.07,.19,.64,.132,.071),(.021,.14,.43,.48,.153,-.065),
     (.09,.015,.23,.35,.1,.055),(.13,.24,.85,.17,.078,.048),
     (.45,.9,.61,.07,.13,.052),(.15,.2,.065,.72,.13,.037),
     (.074,.084,.305,.693,.043,.074),(.143,.125,.332,.567,.058,-.058)],
    [(.07,.05,.88,.39,.11,-.057),(.74,.013,.21,.63,.16,.071),
     (.3,.13,.21,.5,.08,.036),(.08,.19,.7,.11,.09,-.046)],
    [(.05,.36,.75,.54,.092,.054),(.21,.03,.27,.51,.087,-.039),
     (.88,.06,.28,.58,.11,.061),(.19,.25,.84,.14,.14,-.045)]]
DARK_FOLDS = [(.008,.17,.266,.429,.119,.029),(.61,.72,.96,.33,.11,.024),
              (.99,.582,.623,.473,.07,-.015),(.044,.7,.16,.32,.113,-.016),
              (.268,.448,.463,.52,.097,-.017),(.734,.322,.891,.166,.16,.021)]
FLAP_LIMITS=((-HALF,-.42,2.76),(-.433,.54,2.654),(.52,HALF,2.88))
SHIELD_CLIPS = ((-.77,2.51,.16),(-.731,2.466,.24),(-.64,2.09,-.12),
                (.139,2.593,-.44),(.717,1.893,.45),(.661,2.511,.018),
                (.705,2.45,-.12),(-.358,2.301,-.055))
TACK_FOLDS = 4
CORNER_STEPS = (53,42)
LAP_TAPES = ((.134,.034,.042),(.187,.025,-.15),(.742,.028,.12))
GOLD_DARTS, BLACK_DARTS = 19, 11
PINCH_FANS, FAN_FOLDS = 4, 4
FLAP_FOLDS = 8
FACE_SEED_STRIDE, PAD_SEED_STRIDE = 314, 77
TAPE_SEED_STRIDE, BOOT_SEED_STRIDE = 63, 86
EDGE_ROWS = 42
APRON_SEGMENTS = 36

# All in shared LM gear frames. HINGE does not move relative to the foot.
PAD_COUNT = 216
PAD_RINGS = 24
PAD_DARTS = (17,15,18,16)
PAD_GATHERS = (9,11,10,9)
PROBE_STOW = 177.95     # inclined inward by 2.05 degrees in its stow lock
RIM_CLIPS = (7,6,5,7)
TAPE_WIDTHS = (.022,.032,.061,.022,.015,.031,.029,.105,.017,.03)
TAPE_STATIONS = (.127,.26,.418,.624,.763,1.031,1.293,1.533,1.654,1.863)

# The cross member stays on the same centreline. Its bare waist has to
# clear the probe when folded. The end boots run out under the knee sleeves.
CROSS_PROFILE = ((-.80,.048),(-.73,.054),(-.69,.05),(-.12,.048),
                 (-.094,.05),(-.071,.034),(.078,.034),(.096,.049),
                 (.13,.047),(.47,.048),(.70,.05),(.755,.053),(.80,.048))

# Machined fasteners are grouped in small batches by assembly. The pins,
# saddle, landing gear and adapters all stay in their original local frames.
BOLT_SIDES=6
PLATE_PROFILE=((-0.049,-.082),(.047,-.067),(.093,-.013),(.085,.039),
               (.028,.093),(-.077,.077),(-.102,.033),(-.096,-.021))
PORCH_RUN=1.112
PORCH_RIBS=14
RUNGS=9
LADDER_RELIEF=.031


def clamp(t):
    return min(1.,max(0.,t))


def ease(t):
    t=clamp(t)
    return t*t*(3-2*t)


def frame(a,b):
    axis=(b-a).normalized()
    x=axis.orthogonal().normalized()
    return x,axis.cross(x),axis


def skin(k,name,rows,mat,parent,closed=False,smooth=True,facet=0.):
    """Loft as quads, with optional partially split highlights."""
    n=len(rows[0])
    ff=[]
    for j in range(len(rows)-1):
        for i in range(n if closed else n-1):
            a=j*n+i
            b=j*n+(i+1)%n
            ff.append((a,b,b+n,a+n))
    ob=k.mesh(name,[p for row in rows for p in row],ff,mat,parent,smooth=smooth)
    if facet:
        me=ob.data
        ns=[me.vertices[v].normal.lerp(f.normal,facet).normalized()
            for f in me.polygons for v in f.vertices]
        me.normals_split_custom_set(ns)
    return ob


class Shop(shared._Kit):
    def __init__(self):
        super().__init__('FOIL_Ply')
        self.collection=base.collection('FOIL')
        self.D=base.part('LM.Descent')
        self.bays=[base.part('LM.Bay '+str(j)) for j in BAYS]
        self.gear=[base.part('LM.'+side+' gear') for side in LEGS]
        self.legs=[base.part('LM.'+side+' primary') for side in LEGS]
        self.pads=[base.part('LM.'+side+' pad joint') for side in LEGS]
        self.rng=random.Random(SEED)
        def shared_material(name):
            return bpy.data.materials['FOIL_LM.'+name]
        self.black=shared_material('Black blanket')
        self.carbon=shared_material('Pyromark')
        self.film=shared_material('Kapton 2mil')
        self.deep=shared_material('Kapton 5mil')
        self.gold=shared_material('Kapton thin')
        self.ni=shared_material('Nickel blanket')
        self.tape=shared_material('Tape')
        self.satin=shared_material('Skin 2024')
        self.lip=shared_material('Machined lip')
        self.gum=self.mat('Folded adhesive','73311D',.7,.32,noise=32,bump=.00026)
        self.bind=self.mat('Amber binding','DB9749',.82,.246,noise=23,bump=.00035)
        self.bright=self.mat('Rolled nickel','E4DECC',.77,.293,noise=36,bump=.00041)
        self.dark=self.mat('Black retainer','24201F',.38,.367,noise=29,bump=.00026)
        self.steel=self.mat('Axle','8F8F8B',.79,.261,noise=46)
        self.case=self.mat('Flange','B1AFA8',.63,.35,noise=25)


def scales(k):
    """Keep shared grades, soften subpixel grit between the larger folds."""
    # The black overwrap scatters a broader, fainter highlight than metal.
    k.black.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.134
    for mat,fine,wrinkle,edge in (
            (k.black,.12,.37,.21),(k.deep,.127,.18,.22),
            (k.film,.11,.088,.122),(k.gold,.12,.155,.14),(k.ni,.32,.35,.55)):
        for node in mat.node_tree.nodes:
            if node.type=='BUMP':
                source=node.inputs['Height'].links[0].from_node.type
                node.inputs['Distance'].default_value*=dict(
                    TEX_IMAGE=wrinkle,TEX_NOISE=fine,TEX_VORONOI=edge)[source]


def edge_return(k,j,s):
    """Bent lip from the seam onto the blanket. A raised roll at its edge."""
    parent=k.bays[j]
    phase=k.rng.uniform(0,6)
    apex=2.92 if (2*j+s)%3 else 1.81
    pinched=(j,s) in PINCH
    def point(u,z,stand=0):
        pinch=exp(-((z-apex)/.113)**2) if pinched else 0.
        width=.055+.004*sin(z*11+phase)+.003*cos(z*25)+.023*pinch
        fold=.011*sin(8*u+phase+3*z)*sin(pi*u)+.008*sin(z*31+phase)*u
        d=.016+.009*sin(z*12+phase)+fold+pinch*(.027*cos(6*u)+.013)
        # A compressed folded edge and an upturned lip at the return.
        d+=.028*sin(u*pi)**.65+.010*exp(-((u-.78)/.108)**2)
        return (s*(HALF-u*width+.005),-APOTHEM-d-stand,z)
    profile=(0,.09,.31,.53,.71,.83,.96,1.)
    rows=[]
    for i in range(EDGE_ROWS):
        z=1.582+(3.226-1.582)*i/(EDGE_ROWS-1)
        rows.append([point(x,z) for x in profile])
    skin(k,'Pinched return' if pinched else 'Seam return',rows,
         k.deep if j%2==0 else k.bind,parent,facet=.42)
    for bay,side,h in DARK_LAPS:
        if (bay,side)!=(j,s):continue
        wide=.051+.013*sin(14*h+j)
        slope=.024*cos(h*7.5+3*s)
        rows=[[point(u,h+wide*t+slope*u,.0036-.006*(t==0)) for u in profile] for t in (0,.39,.92,1.)]
        skin(k,'Double adhesive',rows,k.gum if s==1 else k.dark,parent,facet=.39)
    for bay,side,h in SILVER_TABS:
        if (bay,side)!=(j,s):continue
        rows=[]
        for v in (0,.40,.73,1.):
            row=[]
            for u in profile:
                x,y,z=point(u,h+(.049+.01*cos(h*31))*v+.023*u,.0036-.009*(u<.1))
                row.append((x,y,z))
            for t in (.3,.6,.8,1.):
                x,y,z=row[len(profile)-1]
                length=.076+.018*cos(12*h+j)
                row.append((x-s*length*t,y-.022*t*t-.006*sin(6*t+v),z+.009*sin(4*t-v)))
            rows.append(row)
        skin(k,'Lifted tab',rows,k.bright,parent,facet=.32)


def nickel_floor(k):
    for j in BAYS:
        # Nickel folds around the lower edge, with narrow doubled splices.
        f=1. if j%2 else 0.
        def border(x,u,dy,dz):
            amp=.006*sin(x*23-j)+.003*sin(47*x+u*2)+.003*f*sin(13*x+1.7*j+u)
            return x,-2.063-dy-amp-.044*(1-f)-.012*f,1.58+dz+amp-.097*(1-f)+f*.013
        trim=((-0.038,0.),(.003,-.012),(.024,-.003),(.029,.011),(.021,.029),(.012,.035),(-.012,.038))
        rows=[[border(-HALF+2*HALF*i/53,t,y,z) for i in range(54)]
              for t,(y,z) in enumerate(trim)]
        skin(k,'Turned nickel',rows,k.ni,k.bays[j],facet=.36)
    for j,a,b in NICKEL_LAPS:
        rows=[]
        for u in (0,.14,.57,.86,1):
            row=[]
            for i in range(22):
                x=a+(b-a)*i/21
                row.append((x,-2.109-.007*sin(x*29+u*1.6) - .006*sin(u*pi)+.016*(u==1),
                            1.574+.044*u+.007*sin(x*22+j)+.003*cos(x*41+u)))
            rows.append(row)
        skin(k,'Bleached hem',rows,k.bright,k.bays[j],facet=.32)


def folded_apron(k):
    for i,(j,lo,hi,z) in enumerate(APRON):
        phase=k.rng.random()*tau
        def point(u,v):
            x=lo+(hi-lo)*u
            y=sin(9*u+phase)*.015+.009*cos(28*u+3*v+phase)
            # One long compression ridge between two restrained corners.
            level=z+.024*cos(4*u+phase)+.018*sin(13*u+phase)
            top=Z_JOIN-.055
            roll=.045*exp(-((v-.084)/.073)**2)
            pleat=abs(v-.29-.12*sin(u*4+phase))
            fold=.061*exp(-pleat*8)*sin(pi*u)**.65
            return V((x,-2.106-(roll+fold+y)*(1-.83*v)+.04*v,
                     level+v*(top-level)))
        vs=(0,.025,.073,.125,.185,.225,.278,.34,.42,.51,.63,.72,.83,.96,1.)
        rows=[[point(t/APRON_SEGMENTS,v) for t in range(APRON_SEGMENTS+1)] for v in vs]
        skin(k,'Compression pleat',rows,k.black,k.bays[j],facet=.36)
        if i==2:
            # A second piece turns back on the broad right-hand apron.
            # It starts in the raised roll and is folded flat at the top.
            rows=[]
            for t in range(19):
                u=.092+.415*t/18
                row=[]
                for v,offset in ((.113,.004),(.166,.025),(.217,.041),(.27,.049),(.342,.015),
                                 (.371,.009),(.536,.019),(.775,.012),(.855,-.009)):
                    pinch=sin(t*pi/18)**.39
                    q=point(u,v)
                    fold=.013*(abs(sin(24*u+3.9*v))-.46)+.009*cos(74*u-6*v)
                    q.y-=pinch*(offset+fold)-.005
                    q.z+=.018*sin(12*u+.25)*pinch*(1.-v)
                    row.append(q)
                rows.append(row)
            flap=skin(k,'Corner pleat',rows,k.overlap,k.bays[j],facet=.72)
            flap.data.materials.append(k.carbon)
            flap.data.materials.append(k.gum)
            for f in flap.data.polygons:
                t,v=divmod(f.index,8)
                if v==0:f.material_index=1
                if t in (4,5,13) and v<4:f.material_index=2
        if i in BACKS:
            rows=[[point(t/APRON_SEGMENTS,.025)+V((0,dy,dz)) for t in range(APRON_SEGMENTS+1)]
                  for dy,dz in ((-.006,.005),(.012,.005),(.016,-.017))]
            rows.append([point(t/APRON_SEGMENTS,.025)+V((0,.013,-(.035+.012*cos(t/6+phase)))) for t in range(APRON_SEGMENTS+1)])
            skin(k,'Exposed underply',rows,k.carbon,k.bays[j])


def band(k,name,parent,a,b,r,w,m,torsion=.0,spin=0.,flare=.0,n=N_ARC):
    """Tape on an axis. Width follows the axis, measured from a."""
    x,y,d=frame(a,b)
    rows=[]
    for v,dr in ((-.5,-.006),(-.5,.0),(.035,.0011),(.5,0),(.5,-.006)):
        row=[]
        for i in range(n):
            t=tau*i/n
            R=r+dr+flare*sin(9*t+spin+v*1.1)+.0012*cos(5*t+spin)
            offset=torsion*(sin(t+spin)+.37*sin(2*t-spin))
            row.append(a+(x*cos(t)+y*sin(t))*R+d*(v*w+offset))
        rows.append(row)
    skin(k,name,rows,m,parent,closed=True)


def strut_tape(k,i):
    g,leg=k.gear[i],k.legs[i]
    top=HINGE
    s=1 if i%2==0 else -1
    start=V((s*.83,-2.054,1.61))
    phase=.8+i*.94
    # Three taut bindings on the folded mechanism.
    for p,u in enumerate(TIE_POS):
        if p==1:
            a=V((-s*.83,-2.053,3.035))
            r=.123
        else:
            a=start
            r=.088
        at=a.lerp(top,u+k.rng.uniform(-.036,.038))
        band(k,'Insulation restraint',g,at,top,r,.026+k.rng.random()*.009,
             k.bind if p else k.gum,.006,.3+i+p,.002)
    band(k,'Skew wrap',g,start.lerp(top,.553),top,.089,.052,k.film,.041,phase,.0023)
    if i in (0,1):
        # The translucent tail doubles over as the tape takes up slack.
        q=start.lerp(top,.337 if i==1 else .712)
        band(k,'Doubled turn',g,q,top,.094,.039,k.gum if i else k.bind,-.027,phase,.0028)
    if i in AMBER_REPAIRS:
        x,y,d=frame(start,top)
        centre=start.lerp(top,.336)
        angle=math.atan2(y.y,x.y)+pi
        rows=[]
        for v in (0,.09,.38,.71,1):
            row=[]
            for q in range(16):
                t=angle+1.65*(q/15-.5)+.164*v
                rad=.09+.003*sin(t*6+v)+.002*sin(t*4)
                row.append(centre+rad*(x*cos(t)+y*sin(t))+d*((v-.49)*.142+.011*sin(t*4)))
            rows.append(row)
        skin(k,'Amber doubler',rows,k.bind,g,facet=.29)
    if i<len(BAND_Z):
        q=V((0,0,BAND_Z[i]))
        band(k,'Offset thermal band',leg,q,V(),.123,.038,k.dark,.027,phase,.0023)


def guard_face(u,v):
    r=.916-.615*v
    az=u*DEFLECTOR_EDGE
    h=v*1.185
    x=r*(cos(az)-1)+.305-.176*h
    y=r*sin(az)
    return V((x,y,h))


def shield_liner(k,W,j,silver):
    """Silver plies held flat along both bindings. The gathered material
    between them folds back on itself near the narrow end of the shield."""
    rng=random.Random(SEED+113*j)
    phase=rng.random()*tau
    hand=(j in (3,7))
    folds=[]
    for u,v,s,t,w,h in SHIELD_FOLDS:
        if hand: u,s=1.-u,1.-s
        folds.append((u+rng.uniform(-.032,.032),v,s+rng.uniform(-.039,.039),t,
                      w,h*rng.uniform(.89,1.09)))
    for i in range(GUARD_DARTS):
        v=rng.uniform(.05,.927)
        u=rng.uniform(.155,.718)
        if hand:u=1.-u
        s=clamp(u+rng.uniform(-.172,.212))
        t=clamp(v+rng.uniform(-.053,.108))
        folds.append((u,v,s,t,rng.uniform(.032,.077),rng.uniform(.004,.0101)*(-1)**i))
    def back(u,v,h):
        p=guard_face(2*u-1,v)
        # Keep both machined edges and the eyelets proud of the foil.
        border=(.73-.49*v)*min(u,1.-u)
        mask=ease((border-.022)/.051)*ease(v*10.)*ease((1.-v)*14.)
        strain=.0026*sin(12*u-25*v+phase)*cos(8*u+15*v+phase)
        strain+=.0021*sin(64*v+7*u+phase)*exp(-((u-.475)/.19)**2)
        # The cut edge is flatter, with only short kinks at the crimps.
        strain+=.0029*abs(sin(37*v+15*u+phase+1.3*sin(15*u-6*v)))
        tension=.73+.27*sin(pi*v)
        p.x+=.011+mask*(.009+tension*strain+.022*math.tanh(h/.015))
        return p
    density=(29,49) if j==1 else (GUARD_U,GUARD_V) if j==7 else (15,29)
    ridge_mesh(k,'Fluted silver back',W,rng,back,silver,density,folds,.67,.0023)


def offset_strip(k,name,parent,a,b,normal,r,m,width=None):
    """A folded-up retainer, with an edge that will catch the sun."""
    out=normal.normalized()
    line=b-a
    s=line.normalized().cross(out).normalized()
    half=.5*width if width else r*1.4
    profile=((-1,-.84),(-.8,.67),(-.66,1.),(.66,1.),(.8,.67),(1.,-.84))
    rows=[[p+out*(r*dz)+s*(half*dy) for dy,dz in profile] for p in (a,b)]
    return skin(k,name,rows,m,parent,False,False)


def deflector_stays(k,W,j):
    """Pick up both neighbouring outriggers in *their* local frames.
    The former ends were in free space beside the thermal boots."""
    tf=W.matrix_local.inverted()
    bay_to_guard=tf@k.bays[j].matrix_local
    for s in SIDES:
        igear=((j+s)//2)%4
        gear_to_guard=tf@k.gear[igear].matrix_local
        # 2 small spreader plates on the black face. The two tubes
        # pass one another at different heights across the apron.
        pickup=bay_to_guard@V((-s*.451,-2.108,2.911+.074*s))
        bottom=guard_face(s,0)+V((.006,0,0))
        top=guard_face(s,.981)+V((.006,0,0))
        a=V((-s*.83,-2.053,3.035)).lerp(HINGE,.19)
        p=gear_to_guard@(a+V((0,0,.048)))
        b=bay_to_guard@V((s*.663,-2.032,3.189))
        # Fasten the tube to a saddle buried through the apron.
        anchor=k.bays[j]
        k.box('Spreader',(-s*.451,-2.102,2.911+.074*s),(.127,.063,.082),
              k.black,anchor,(0,-s*.061,0),.009)
        k.box('Spreader foil',(-s*.451,-2.135,2.911+.074*s),(.096,.011,.061),
              k.film,anchor,(0,-s*.061,0))
        for r0,r1,diam in ((pickup,bottom,.021),(p,bottom,.027),(b,top,.020)):
            k.rod('Shield stay',r0,r1,diam*.5,k.satin,W)
            for m,n in ((r0,r1),(r1,r0)):
                d=(n-m).normalized()
                k.rod('Ferrule',m,m+.063*d,diam*.83,k.steel,W,n=10,r2=diam*.69)
        k.ball('Pylon seat',p,.042,k.lip,W,n=10)
        k.ball('Lashing',pickup,.034,k.steel,W,n=10)
        for h in (bottom,top):
            k.rod('Shield pin',h+V((-.022,0,0)),h+V((.027,0,0)),.019,k.case,W,n=12)
            k.rod('Pin head',h+V((.012,0,0)),h+V((.033,0,0)),.013,k.lip,W,n=6)


def guard_fasteners(k,W):
    """Thin exposed seam with pressed eyelets."""
    vv=[]; ff=[]
    for s in SIDES:
        for i in range(GUARD_RIVETS):
            v=(i+.56)/GUARD_RIVETS
            q=guard_face(s*(1-.016/(.38-.25*v)),v)+V((.0158,0,.001))
            u=len(vv)
            vv.extend([q+V(d) for d in ((-.001,-.008,0),(-.001,0,-.008),
                       (-.001,.008,0),(-.001,0,.008),(.007,0,0))])
            for l in range(4):
                ff.append((u+l,u+(l+1)%4,u+4))
    k.mesh('Eyelets',vv,ff,k.bright,W)


def deflectors(k):
    new=k.ni.copy()
    new.name='FOIL_Ply.Formed shield'
    for node in new.node_tree.nodes:
        if node.type=='BUMP':
            node.inputs['Distance'].default_value*=.32
        if node.type=='MAP_RANGE':
            node.inputs[3].default_value=.153
            node.inputs[4].default_value=.304
        if node.type=='TEX_NOISE':
            node.inputs['Scale'].default_value=11.
    # Thin back skin, deep creases between the clamped edges. Keep a
    # narrow glancing highlight and bring the body of the reflection down.
    shield=new.node_tree.nodes['Principled BSDF']
    shield.inputs['Base Color'].default_value=shared._rgba('8E9191')
    shield.inputs['Metallic'].default_value=.864
    for W in k.D.children:
        if not W.name.startswith('FOIL_LM.Deflector'): continue
        for ob in W.children:
            ob.hide_render=True
        j=round((W.rotation_euler.z+pi/2)/(pi/4))%8
        shield_liner(k,W,j,new)
        rows=[[guard_face(1-2*u/GUARD_U,v/3) for u in range(GUARD_U+1)] for v in range(4)]
        skin(k,'Inconel face',rows,k.carbon,W)
        # Bind all four cut edges. A smooth black lip encloses each end.
        for s in SIDES:
            rows=[]
            for i in range(19):
                v=i/18
                p=guard_face(s,v)
                bias=(.38-.25*v)
                f=guard_face(s*(1-.027/bias),v)
                rows.append([f+V((-.001,0,0)),p+V((-.002,0,0)),
                            p+V((0,s*.004,0)),p+V((.013,s*.004,0)),
                            p+V((.015,0,0)),f+V((.016,0,0))])
            skin(k,'Guard binding',rows,k.steel,W,facet=.57)
            k.tube('Rolled guard edge',[r[3] for r in rows],.0041,k.lip,W,res=0)
        for v in (0,1):
            e=.011*(1-2*v)
            edge=[]
            for dx,dv in ((-.002,e),(-.001,0),(.006,-e*.16),(.013,0),(.014,e)):
                edge.append([guard_face(2*u/GUARD_U-1,v+dv)+V((dx,0,0)) for u in range(GUARD_U+1)])
            skin(k,'Burnished fold',edge,k.steel,W,facet=.54)
        deflector_stays(k,W,j)
        guard_fasteners(k,W)


def original_parts(parent,name):
    prefix='FOIL_LM.'+name
    return [ob for ob in parent.children if ob.name==prefix or ob.name.startswith(prefix+'.')]


def recess(j):
    """Layer the centre piece right behind a mission marking or service door."""
    if j==1:
        # Centre-plane of insulation at the edge of the original name panel.
        return ((.45,.253,1.972,.037),)
    if j==7:
        return ((.557,.47,2.163,.006),)
    if j==5:
        return ((.693,.435,2.158,.012),)
    if j==3:
        return ((.405,.36,2.130,.003),)
    return ()


def ridge_mesh(k,name,parent,rng,project,mat,shape,folds,facet,detail=0.):
    """Curves are pinned on a thin skin, never a simulated drape.
    Split normals only along scored folds. Delaunay avoids a grid of dimples."""
    from mathutils.geometry import delaunay_2d_cdt
    import numpy as np
    nx,ny=shape
    xy=[]
    edges=[]
    for i in range(nx+1):
        for j in range(ny+1):
            x=i+(rng.uniform(-.385,.385) if i and i!=nx else 0.)
            y=j+(rng.uniform(-.37,.37) if j and j!=ny else 0.)
            xy.append(V((x/nx,y/ny)))
    for u,v,U,W,span,h in folds:
        length=math.hypot(U-u,W-v)
        start=len(xy)
        steps=max(2,round(length*nx*.77))
        for t in range(steps+1):
            x=u+(U-u)*t/steps
            y=v+(W-v)*t/steps
            xy.append(V((x,y)))
            if t:
                edges.append((start+t-1,start+t))
    verts,_,ff,*_=delaunay_2d_cdt(xy,edges,[],0,.00028,False)
    uv=np.array(verts)
    x,y=uv.T
    disp=np.zeros(len(verts))
    for a,b,u,v,width,h in folds:
        dx,dy=u-a,v-b
        length=math.hypot(dx,dy)
        along=((x-a)*dx+(y-b)*dy)/length**2
        across=abs((x-a)*dy-(y-b)*dx)/length
        envelope=np.maximum(0,4*along*(1-along))
        d=across/(width*(.28+.72*envelope))
        disp+=h*envelope*np.maximum(0,1.-d)**1.56
    if detail:
        # Quiet in the open field, fine buckles by the clamps.
        phase=rng.random()*tau
        mask=1.-.78*np.sin(x*pi)*np.sin(y*pi)
        disp+=detail*mask*(np.sin(26*x-13*y+phase)*np.sin(17*y+phase)
            + .47*np.sin(47*y+19*x+phase)+.21*np.sin(57*x+27*y+phase))
    vv=[project(float(u),float(v),float(h)) for (u,v),h in zip(uv,disp)]
    # Collinear boundary samples can generate a zero-area sliver in
    # single-precision. Discard it before computing the split normals.
    pts=np.asarray(vv,dtype=np.float32)
    tris=pts[np.asarray(ff)]
    area2=np.linalg.norm(np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0]),axis=1)
    ff=[f for f,a in zip(ff,area2) if a>2.e-11]
    ob=k.mesh(name,vv,ff,mat,parent,smooth=True)
    me=ob.data
    if facet:
        # A broad smooth slope halfway to the next angular ridge.
        ns=[]
        for f in me.polygons:
            for v in f.vertices:
                n=me.vertices[v].normal
                # The thin sheets kink harder at an actual corner.
                t=facet*min(1.,.46+6*(1-n.dot(f.normal)))
                ns.append(n.lerp(f.normal,t).normalized())
        me.normals_split_custom_set(ns)
    return ob


def tie_folds(folds):
    """The tied blanket draws down at each button. A short fan of fine
    creases opens toward the free sheet, with slack on the other side."""
    rng=random.Random(SEED+97)
    for x,z,tilt in SHIELD_CLIPS:
        u,v=.5+.5*x/HALF,(z-1.72)/1.355
        az=tilt+(pi if x>0 else 0)+rng.uniform(-1.35,1.35)
        for i in range(TACK_FOLDS):
            a=az+(i-1.4)*rng.uniform(.31,.59)
            length=rng.uniform(.054,.167)
            folds.append((u,v,clamp(u+length*cos(a)),clamp(v+length*sin(a)),
                          rng.uniform(.021,.043),(-1)**i*rng.uniform(.008,.021)))


def buckled_side(k,j):
    """Blanket across an equipment bay, with stress radiating from its ties."""
    rng=random.Random(SEED+FACE_SEED_STRIDE*j)
    P=k.bays[j]
    black=j%2
    for ob in original_parts(P,'Insulation'):
        # Replace only the main face. Keep the lower and upper edge strips.
        if ob.active_material in (k.black,k.film) and len(ob.data.polygons)>1000:
            ob.hide_render=True
    folds=list(DARK_FOLDS if black else GOLD_FOLDS[j//2])
    for t in range(BLACK_DARTS if black else GOLD_DARTS):
        u,v=rng.uniform(.08,.92),rng.uniform(.08,.81)
        angle=rng.uniform(-pi,pi)
        l=rng.uniform(.14,.55)
        a=u+cos(angle)*l
        b=v+sin(angle)*l
        if a<0 or a>1 or b<0 or b>1:
            a,b=clamp(a),clamp(b)
        depth=(.017 if black else .046)*rng.uniform(.44,1)
        folds.append((u,v,a,b,rng.uniform(.045,.146),rng.choice(SIDES)*depth))
    # Small darts under the binding. A reinforcing strip at an attachment
    # leaves a fan of tension creases, and a smooth pocket around the label.
    for i in range(PINCH_FANS):
        x=i%2
        y=.16+(i//2)*.45+rng.uniform(-.08,.08)
        for m in range(FAN_FOLDS):
            folds.append((x,y,abs(x-rng.uniform(.11,.33)),clamp(y+(m-1.55)*.14),
                          .044+rng.uniform(.0,.062),(-1)**m*(.022 if black else .042)))
    if j==1:
        tie_folds(folds)
        folds.extend([
            (.115,.527,.627,.633,.081,-.036),(.104,.47,.65,.611,.053,.027),
            (.688,.43,.86,.357,.075,.036),(.715,.445,.84,.321,.031,-.022),
            (.101,.165,.232,.442,.08,-.033),(.09,.16,.175,.501,.055,.025),
            (.723,.356,.95,.459,.098,-.027),(.142,.71,.112,.285,.051,.024)])
    # The splice is a scored edge. It constrains both triangulation and
    # the change of grade from thin polymer to thicker aluminised film.
    joins=SIDE_SPLICES.get(j,())
    for a,b,u,v,m in joins:
        folds.extend([(a,b,u,v,.046,-.023),(a,b+.035,u,v+.011,.074,.047)])
    footprint=recess(j)
    def point(u,v,h):
        x=HALF*(2*u-1)
        z=1.72+1.355*v
        run=clamp(min(u,v,1-u,1-v)*17)
        if black:
            # The fasteners flatten the outer ends of the corner fans.
            # Tension eases in the middle of a long seam.
            gather=1.-.43*exp(-((abs(x)-.73)/.119)**2)
            d=.012+.037*gather*math.tanh(h/.024)
            if j==1:
                for tx,tz,_ in SHIELD_CLIPS:
                    r2=((x-tx)/.044)**2+((z-tz)/.041)**2
                    if r2<9: d-=.016*exp(-r2)
            # Shallow fold at the lower edge of each overlapped flap.
            for lo,hi,level in FLAP_LIMITS:
                if lo<=x<=hi:
                    d-=.009*exp(-((z-level-.01)/.082)**2)
            for w,dh,z0,depth in footprint:
                a=ease((w-abs(x))/.071)*ease((dh-abs(z-z0))/.065)
                d+=a*(depth-d)
        else:
            # Relaxed middle and sharper breaks on the radiating creases.
            d=-.002+.094*math.tanh(h/.066)
            if j in (0,2):
                d+=.009*(abs(sin(24*u-18*v+.83*sin(11*u+4*v+j)))-.63)
                d+=.007*(abs(sin(14*u+31*v+j))-.61)
        return (x,-APOTHEM-d*run,z)
    steps=CORNER_STEPS if j==1 else FACE_STEPS if j in (0,2) else (22,18)
    insulation=ridge_mesh(k,'Buckled carbon' if black else 'Kapton fan',P,rng,point,
               k.black if black else k.film,steps,folds,.965 if black else .99,
               .0041 if black else .0032)
    if joins:
        skirt_joins(k,j,insulation,joins)
    if black:
        for name in ('Flap','Seal','Apron pins','Tab'):
            for ob in original_parts(P,name): ob.hide_render=True
        draped_apron(k,j,rng,insulation)
    if j==1:
        # Extend the backing up to the existing border. Leave lettering
        # and its white panel entirely untouched.
        k.box('Laminated backing',(0,-2.073,1.972),(.752,.059,.377),k.black,P,bevel=.008)
        patch_tacks(k,P,insulation)
        pressed_joins(k,P,insulation)
    if j==7:
        k.box('MESA gasket',(0,-2.053,2.163),(1.018,.037,.847),k.black,P)


# Facing the ladder, then the bay just under the opposite edge of the
# marking. The outer material turns over onto a darker lower heat skirt.
SIDE_SPLICES={
    0: ((0.,.235,1.,.123,1),(.592,.19,1.,.615,2)),
    2: ((0.,.157,1.,.219,1),(0.,.548,.355,.179,2)),
}


def skirt_joins(k,j,insulation,joins):
    P=k.bays[j]
    me=insulation.data
    me.materials.append(k.deep)
    me.materials.append(k.gold)
    for face in me.polygons:
        u,v=face.center.x/(2*HALF)+.5,(face.center.z-1.72)/1.355
        for a,b,c,d,idx in joins:
            if a<=u<=c and v<b+(d-b)*(u-a)/(c-a):
                face.material_index=idx
                break
    at=sampler(insulation)
    for a,b,c,d,idx in joins:
        side=1 if j==0 else -1
        x0,z0=HALF*(2*a-1),1.72+b*1.355
        x1,z1=HALF*(2*c-1),1.72+d*1.355
        dx,dz=x1-x0,z1-z0
        L=math.hypot(dx,dz)
        n=round(L*42)
        def fold(t,shift,lift):
            return at(x0+dx*t-dz*shift/L,z0+dz*t+dx*shift/L,lift)
        rows=[]
        for i in range(n+1):
            t=i/n
            cut=.0027*sin(t*23+idx+j)
            row=[fold(t,w+cut,y+sin(t*pi)*.002*sin(t*43-9*w+j))
                 for w,y in ((-.021,-.007),(-.013,.005),(-.003,.011),(.003,.014),(.015,.003),(.02,-.006))]
            rows.append(row)
        o=skin(k,'Heat shield turnover',rows,k.gum if idx==1 else k.bind,P,facet=.65)
        o.data.materials.append(k.bright)
        o.data.materials.append(k.pulled)
        for f in o.data.polygons:
            u,v=divmod(f.index,5)
            if v in (0,1):f.material_index=2
            if v==2 and (u<9 or 14<u<29): f.material_index=1
        for n,t in enumerate((.081,.742,.862) if idx==1 else (.16,.642)):
            rows=[]
            for v in (-.055,-.036,-.015,-.008,.009,.026,.05,.064):
                row=[]
                for du in (-.015,-.005,.011,.016):
                    row.append(fold(t+(du+v*.102*side)/L,v,.019*exp(-abs(v)*36)+.004-.009*(abs(v)>.054)))
                rows.append(row)
            skin(k,'Join overlap',rows,(k.black,k.ni,k.film)[n],P,facet=.49)


def bridge_lap(k,P,flap,lower,edge):
    """Three hand-pressed seals pass over the loose edge. Sample both
    layers so each bridges the real gap where the blanket changes height."""
    higher=sampler(flap)
    under=sampler(lower)
    for i,(u,w,tilt) in enumerate(LAP_TAPES):
        q=edge(u,0.)
        length=(.095,.051,.076)[i]
        rows=[]
        for t in (-1.,-.91,-.63,-.34,-.04,.12,.39,.64,.91,1.):
            row=[]
            for j in range(5):
                a=j/4-.5
                x=q.x+a*w+tilt*t*length
                h=q.z+t*length+a*.007
                pad=.0037+.0017*sin(23*a+t*2+i)
                if abs(t)==1: pad=-.003
                if t<.39:
                    p=under(x,h,pad)
                    lip=higher(x,q.z+.019,pad+.003)
                    p.y+=(lip.y-p.y)*ease((t+.66)/.55)
                else:
                    p=higher(x,h,pad)
                row.append(p)
            rows.append(row)
        tape=skin(k,'Apron cross tape',rows,k.bind if i==1 else k.dark,P,facet=.39)
        if i==0:
            tape.data.materials.append(k.gum)
            for f in tape.data.polygons:
                if f.index//4 in (0,1,2): f.material_index=1


def draped_apron(k,j,rng,insulation):
    P=k.bays[j]
    for layer,(lo,hi,z) in enumerate(FLAP_LIMITS):
        phase=rng.uniform(.1,5.)
        def point(u,v,h=0.):
            x=lo+u*(hi-lo)+.003*sin(pi*v)*sin(13*v+phase)
            edge=z-.023*u+.041*sin(u*pi)*sin(3*u+phase)
            edge+=.009*sin(u*12+phase)*sin(pi*u)
            curl=.027*sin(pi*u)**2*cos(7*u+phase)+.018*abs(sin(u*5+phase))
            d=.026+.021*(1.-v)+.008*layer+.009*sin(pi*u)*sin(6*v+phase)
            if j==1 and layer==1:
                d+=.028*exp(-v*9)*sin(u*pi)
            d+=curl*exp(-v*4)+h
            return V((x,-APOTHEM-d,edge+(3.102-edge)*v))
        folds=[]
        for i in range(FLAP_FOLDS):
            x=rng.uniform(.06,.94)
            y=rng.uniform(.08,.92)
            folds.append((x,y,clamp(x+rng.uniform(-.32,.32)),float(i%2),.106,
                          rng.choice(SIDES)*rng.uniform(.006,.018)))
        over=k.overlap if layer==(1 if j!=7 else 0) else k.black
        flap=ridge_mesh(k,'Overlapping apron',P,rng,point,over,(PLEAT_STEPS,9),folds,.79,.0025)
        # Turn the loose edge underneath. The uneven gap leaves a real
        # cast shadow, closed only where a tab holds the lap flat.
        rows=[[point(t/PLEAT_STEPS,0)+V((0,y,z0)) for t in range(PLEAT_STEPS+1)]
              for y,z0 in ((0,0),(.003,-.004),(.014,.0),(.021,.012))]
        hem=skin(k,'Curled apron lip',rows,k.carbon,P,facet=.49)
        hem.data.materials.append(k.gum)
        for f in hem.data.polygons:
            if f.index in (2,3,4,10,11) and layer!=2: f.material_index=1
        for i in range(4+layer%2):
            u=(i+.5)/(4+layer%2)
            q=point(u,.034)
            k.rod('Retainer',q+V((0,-.006,0)),q+V((0,.015,0)),.007,
                  k.lip if i in (0,2) else k.dark,P,n=8)
        for h in (.14,.8) if layer!=2 else (.38,):
            q=point(.044,h)
            k.box('Mended seam',q,(.052,.006,.022),k.tape,P,(0,.102*cos(8*h+j),.05))
        if layer==1:
            if j==1:
                bridge_lap(k,P,flap,insulation,point)
                seat_seals(k,P,flap)
            at=sampler(flap)
            def bead(u,v):
                x,y,z_=point(u,v)
                return at(x,z_,.0016 if u>=.98 else -.002)
            rows=[[bead(u,v) for u in (.997,.985,.975)] for v in (.14,.34,.46,.58,.81,.96)]
            skin(k,'Apron sealer',rows,k.gum,P)


def normals(me,facets):
    me.update()
    ns=[me.vertices[v].normal.lerp(f.normal,facets).normalized()
        for f in me.polygons for v in f.vertices]
    me.normals_split_custom_set(ns)


def probe_recess(me):
    """Tuck both skins back into the probe recess in the inboard rim.

    The shared profile is ordered from the sole toward the lip and back
    into the socket. Join the two sides under the metal-lined guide.
    No live boolean or vertex-order dependency remains in the file.
    """
    import bmesh
    n=PAD_COUNT
    a,b=n//4-4,n//4+4
    bm=bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    cut=[bm.faces[h*n+j] for h in (2,3,16,17,18) for j in range(a,b)]
    bmesh.ops.delete(bm,geom=cut,context='FACES_ONLY')
    def stitch(*indices):
        f=bm.faces.new([bm.verts[t] for t in indices])
        f.material_index=1
        f.smooth=False
    for j in range(a,b+1):
        # Draw the edges up against the throat of the sleeve.
        for r,y in ((2,.291),(3,.335),(4,.382),(16,.382),(17,.359),(18,.316),(19,.289)):
            v=bm.verts[r*n+j]
            v.co.y=y
            v.co.x=(n//4-j)*.0105
    for j in range(a,b):
        stitch(2*n+j,2*n+j+1,19*n+j+1,19*n+j)
        stitch(4*n+j+1,4*n+j,16*n+j,16*n+j+1)
    for j in (a,b):
        for section in ((4,3,17,16),(17,3,18),(3,2,19,18)):
            q=[r*n+j for r in section]
            stitch(*(q if j==a else q[::-1]))
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    bm.to_mesh(me)
    bm.free()
    me.update()


def rim_folds(p,me,i):
    """The drawn edge of each pad is taut in long arcs and doubles under
    itself in short gathers. The bead and the splice run with the edge."""
    n=PAD_COUNT
    rng=random.Random(SEED+580+i*PAD_SEED_STRIDE)
    gathers=[(tau*(j+rng.uniform(-.27,.26))/PAD_GATHERS[i],
              rng.uniform(.046,.149),rng.uniform(-.108,.087))
             for j in range(PAD_GATHERS[i])]
    delta={}
    for h in range(3,16):
        t=(h-3)/12
        ring=[v.co.copy() for v in me.vertices[h*n:(h+1)*n]]
        R=sum(math.hypot(q.x,q.y) for q in ring)/n
        Z=sum(q.z for q in ring)/n
        for j,q in enumerate(ring):
            a=math.atan2(q.y,q.x)
            crimp=0.
            for angle,w,skew in gathers:
                d=((a-angle-t*skew+pi)%tau-pi)/w
                if abs(d)<3.:
                    crimp+=.82*exp(-d*d)-.31*exp(-((d-1.)/.83)**2)
            # Pull the radii in at the shoulders of the pleats, with more
            # slack on the return. Keep the mounting recess at full size.
            blend=(.43-.24*abs(crimp)+.21*sin(4*a+1.4*i))*sin(t*pi)**.62
            r=R+.0028*sin(5*a+i+t)+.0015*sin(10*a+3*t)-.012*crimp
            z=Z+.0032*sin(7*a+.86*i+2*t)+.0047*crimp
            v=me.vertices[n*h+j]
            v.co=q.lerp(V((r*cos(a),r*sin(a),z)),blend)
            delta[h,j]=v.co-q
    for hem in original_parts(p,'Folded hem'):
        for v in hem.data.vertices:
            j=round(math.atan2(v.co.y,v.co.x)*n/tau)%n
            v.co+=delta[10,j]
            # Open the compressed side of the hem where the blanket is
            # pulled down, leaving irregular slivers of its metal backing.
            u=v.index%38
            if v.index//38 in (0,1):
                v.co.z-=.011*sin(u*pi/37)**2*(1+.22*cos(.41*j+i))
        hem.data.update()
    for splice in original_parts(p,'Splice'):
        for v in splice.data.vertices:
            j=round(math.atan2(v.co.y,v.co.x)*n/tau)%n
            v.co+=delta[7+v.index//4,j]
        splice.data.update()


def pad_shell(k,i):
    """Retain the folded profile, seams and datum. A gathered edge and
    pressure ridges run continuously through the wrap on its way to the socket."""
    p=k.pads[i]
    pad=original_parts(p,'Pad blanket')[0]
    me=pad.data
    n=PAD_COUNT
    if len(me.vertices)!=PAD_RINGS*n: return
    rim_folds(p,me,i)
    phase=.94+3.54*i
    rng=random.Random(SEED+PAD_SEED_STRIDE*i)
    # Sector facing the engine has a dark lower shield. The face toward the
    # camera rolls from thin gold to a few bright folds at the outer edge.
    me.materials.append(k.ni)
    me.materials.append(k.black)
    me.materials.append(k.film)
    for h in range(13,PAD_RINGS):
        t=(h-13)/10
        for j in range(n):
            v=me.vertices[n*h+j]
            a=tau*(j/n)
            fold=abs(sin(PAD_DARTS[i]*a+1.406*t+phase+.81*sin(7*a-t)))-.54
            f2=abs(sin(6*a-.71*t+phase))-.62
            v.co.z+=sin(t*pi)*(.019*fold+.030*f2+.004*sin(19*t+3*a))
    for h in range(12):
        for j in range(n):
            f=me.polygons[n*h+j]
            a=tau*(j+.5)/n
            if 19<j<89 and h<10:
                f.material_index=2 if h<6 else 1
            elif 4<h<10 and (17<j<=19 or 88<j<93):
                f.material_index=1
            elif h<5 and j<152:
                f.material_index=3
            elif 8<=h<11 and (j+13*i)%39==0:
                f.material_index=1
    def point(index,h,r,z):
        q=me.vertices[(index%n)+h*n].co
        a=math.atan2(q.y,q.x)
        return V((q.x+r*cos(a),q.y+r*sin(a),q.z+z))
    # Slivers of the aluminised backing showing between overlapping gussets.
    for j in (14,90,129+i*2,170-i*3):
        rows=[]
        offset=rng.uniform(-.003,.003)
        for h in range(5,15):
            row=[]
            for u in range(5):
                t=(h-5)/9
                row.append(point(j+u,h,.003+sin(t*pi)*.005+.002*sin(h+u),t*.008+offset))
            rows.append(row)
        # Sink both ends through the blanket. Leave the raised edges of the
        # wrap visible between them, especially beside the nickel return.
        rows.insert(0,[point(j+u,5,-.005,offset+.004) for u in range(5)])
        rows.append([point(j+u,14,-.004,-.004) for u in range(5)])
        skin(k,'Pad overlap',rows,k.ni if j<95 else k.film,p,facet=.52)
    # Let a very thin return of the backing catch light between overlaps.
    # Keep it broken, with gaps at the crimps and no luminous contour.
    for hem in original_parts(p,'Folded hem'):
        data=hem.data
        data.materials.append(k.bright)
        for face in data.polygons:
            u=face.index%37
            if face.index//37==1 and (u+i*3)%37 in range(4,27):
                face.material_index=1
    # Loose lip captures a long reflection around part of the inboard edge.
    rows=[]
    for r,z in ((-.002,-.005),(.005,-.004),(.007,.004),(.0,.009)):
        rows.append([point(j,9,r,z) for j in range(16,94)])
    skin(k,'Pad foil return',rows,k.bright,p,facet=.38)
    # A narrow clamped hem crosses several pleats on the rim. Lugs sit just
    # above the opposing folds of the joint, hidden under the thermal shield.
    for t in range(RIM_CLIPS[i]):
        j=int((t+.41)*n/RIM_CLIPS[i]+rng.uniform(-4,4))
        q=point(j,10,.0015,0.)
        a=math.atan2(q.y,q.x)
        d=V((cos(a),sin(a),0))
        k.rod('Hem crimp',q-d*.012,q+d*.008,.011,k.bright,p,n=8)
    # At two of the pad edge splices the sun can see the turned nickel
    # beneath the gold film. Fold a long, broken line over the existing
    # bead. Tuck both ends back into it at different angles.
    edges=((144,184,202),(108,141,169),(118,158,192),(121,163,189))[i]
    for q,(a,b) in enumerate(zip(edges,edges[1:])):
        rows=[]
        for j in range(a+q*3,b):
            t=(j-a)/(b-a)
            lift=.005*sin(12*t+2*i)+.003*sin(32*t+q)
            row=[]
            for h,r,dz in ((6,-.005,.0),(7,.006,-.004),(8,.009,-.001),
                           (9,.012,.003),(10,.008,.005),(12,-.004,.001)):
                fold=r+.004*sin(h+j*.89)-.016*(j in (a+q*3,b-1))
                row.append(point(j,h,fold,lift+dz))
            rows.append(row)
        ret=skin(k,'Pad lip splice',rows,k.ni,p,facet=.73)
        ret.data.materials.append(k.film)
        ret.data.materials.append(k.bright)
        ret.data.materials.append(k.tight)
        for f in ret.data.polygons:
            j,h=divmod(f.index,5)
            if h==0 or (q and h<=2) or j<3:f.material_index=1
            elif h==2 and j+4<b-a:f.material_index=2
            elif h==4:f.material_index=3
    # Sole at Z=0. Recess the lower foil by .8 mm to avoid coincident faces.
    for v in me.vertices:
        v.co.z=max(v.co.z,-p.location.z+.0008)
    sole=original_parts(p,'Sole')[0]
    sole.location.z=-p.location.z+.0016
    if i:
        probe_recess(me)
    normals(me,.45)


def stowed_probe(k,i):
    """The nominal 175-degree installation put the tip through the girder.
    Retain the shared hinge, place the reed inside its stow clip instead."""
    p=k.pads[i]
    pivot=base.part('LM.'+LEGS[i]+' Probe pivot')
    pivot.rotation_euler.x=math.radians(PROBE_STOW)
    # Recess the barrel at the underside of the foot, flat against its shoe.
    axle=original_parts(p,'Probe hinge')[0]
    axle.location.z=-.072
    k.box('Recessed hinge plate',(0,.333,-.058),(.129,.109,.065),k.ni,p,bevel=.011)
    for s in SIDES:
        x=s*.049
        k.rod('Axle head',(x,.335,-.072),(x*1.35,.335,-.072),.018,k.steel,p,n=12)
        k.box('Probe guide',(s*.038,.335,.027),(.019,.069,.09),k.satin,p,bevel=.005)
    # A split dust cover around the passage through the edge of the pad.
    k.box('Sealed guide',(0,.336,.038),(.104,.115,.019),k.deep,p,bevel=.003)
    k.cyl('Stow socket',(0,0,-.135),.044,.041,k.black,pivot,n=18)
    k.cyl('Guide lip',(0,0,-.16),.039,.012,k.bright,pivot,n=18)
    # A metal-lined fork embraces, but does not pierce, the folded sensor.
    tip=V((0,-2.225,.014))+V((0,sin(math.radians(PROBE_STOW)),
                                  -cos(math.radians(PROBE_STOW))))*1.599
    g=k.gear[i]
    k.box('Probe dock',(0,-2.097,tip.z),(.141,.076,.079),k.deep,g,bevel=.014)
    for s in SIDES:
        k.box('Stow fork',(s*.033,tip.y+.022,tip.z),(.017,.109,.044),k.satin,g,bevel=.004)
        k.rod('Stow latch',(s*.031,tip.y-.01,tip.z),(s*.047,tip.y-.01,tip.z),
              .009,k.lip,g,n=8)
    band(k,'Switch binding',pivot,V((0,0,-1.576)),V(),.025,.039,k.gum,.003,.32)
    band(k,'Contact binding',pivot,V((0,0,-.427)),V(),.018,.031,k.bind,.003,.8)


def tuck_sleeve(ob,a,b,phase,wrinkle,facet):
    """Squeeze at the ferrules. Pull the film taut lengthwise, break it
    across a few pressure creases. In the middle the shear is much lower."""
    me=ob.data
    x,y,d=frame(a,b)
    length=(b-a).length
    for v in me.vertices:
        h=(v.co-a).dot(d)
        t=clamp(h/length)
        q=v.co-a-d*h
        az=math.atan2(q.dot(y),q.dot(x))
        pinch=sin(pi*t)**.45
        lobe=abs(sin(5*az+phase+.42*cos(14*t+2*az))) - .62
        strain=abs(sin(23*t+phase+1.6*sin(3*az-5*t))) - .58
        u=.7*abs(sin(8*t+phase+az))-.406
        v.co+=q*wrinkle*pinch*(lobe+.87*strain+u)+d*pinch*.0125*sin(3*az+t*23+phase)
    normals(me,facet)


def dress_beams(k,i):
    g=k.gear[i]
    for name,rad,z,w,f in (('Upper outrigger',2.053,3.035,.29,.52),
                           ('Diagonal',2.054,1.61,.17,.47)):
        for ob in original_parts(g,name):
            side=1 if ob.data.vertices[0].co.x>0 else -1
            a=V((side*.83,-rad,z))
            phase=i*4.53+side*2.61
            if name=='Upper outrigger':
                ob.hide_render=True
                outrigger_skin(k,a,g,side,i)
                q=a.lerp(HINGE,.84)
                band(k,'Fold at knee',g,q,HINGE,.126,.049,k.black,.013,phase,.004)
                band(k,'Knee clamp',g,q.lerp(HINGE,.18),HINGE,.12,.021,k.gum,.01,phase,.003)
            else:
                tuck_sleeve(ob,a,HINGE,phase,w,f)
                diagonal_lap(k,g,a,side,i)
                q=a.lerp(HINGE,.071)
                band(k,'Heel tape',g,q,HINGE,.086,.035,k.bind,.004,phase,.003)
    phase=i*4.53+2.61
    # Unequal tape widths, with a doubled end where the tape goes out of true.
    rng=random.Random(SEED+TAPE_SEED_STRIDE*i)
    for o in original_parts(k.legs[i],'Leg tape'): o.hide_render=True
    materials=(k.gum,k.bind,k.black,k.tape,k.gum,k.bind,k.gum,k.black,k.tape,k.bind)
    k.ties[i]=[]
    for q,(h,width,m) in enumerate(zip(TAPE_STATIONS,TAPE_WIDTHS,materials)):
        h+=rng.uniform(-.043,.041)
        k.ties[i].append(h)
        at=V((0,0,-h))
        # Upper boot is a little narrower than the long flight blanket.
        r=.107 if q==0 else .12
        band(k,'Lagging tie',k.legs[i],at,V(),r,width*rng.uniform(.78,1.19),
             m,(.022 if q==7 else .016)*rng.random(),phase+q,.002)
    for s in SIDES:
        root=V((s*.80,-2.24,1.19))
        target=k.pads[i].location.lerp(HINGE,.305)
        for u,w in ((.51,.024),(.731,.017),(.895,.030)):
            band(k,'Brace lap',g,root.lerp(target,u),target,.072,w,
                 k.gum if u==.51 else k.bind,.004,phase,.0017,n=18)


def lower_boot(k,i):
    """An amber inner heat shield around the gold leg. Straight seams
    stretched between restraints, two quite different glosses on each face."""
    leg=k.legs[i]
    length=(HINGE-k.pads[i].location).length
    phase=.701*i+1.46
    # Leave a visible strip of the socket. Copper is on the engine side.
    rows=[]
    for j in range(18):
        v=j/17
        row=[]
        for q in range(19):
            u=q/18
            t=.14+u*2.85+.021*sin(3*v+phase)
            r=.124+.005*abs(sin(4*t+phase+.73*v))+.004*cos(10*v+3*t)
            r+=.004*abs(sin(6*v+phase+8*t))
            z=-length+.129+v*.572+.005*sin(5*t+v)
            row.append(V((r*cos(t),r*sin(t),z)))
        rows.append(row)
    skin(k,'Lower copper sleeve',rows,k.deep,leg,facet=.48)
    for edge in (0,-1):
        k.tube('Cover lap',[r[edge] for r in rows],.0047,k.bind,leg,res=0)
    for h,m in ((.131,k.bind),(.642,k.film)):
        z=-length+h
        band(k,'Boot binding',leg,V((0,0,z)),V(),.13,.019,m,.009,phase,.002)
    # Ball-joint band with bright side tabs and their pinch.
    for s in SIDES:
        d=V((s*.009,0,0))
        q=V((s*.112,.0,-length+.128))
        k.rod('Pinch stud',q-d,q+3*d,.015,k.lip,leg,n=8)


def lower_cross_member(k,i):
    g=k.gear[i]
    ob=original_parts(g,'Cross tube')[0]
    ob.hide_render=True
    y,z=k.pads[i].location.y+0.32,1.19
    rows=[]
    for j,(x,r) in enumerate(CROSS_PROFILE):
        row=[]
        for t in range(20):
            a=t*tau/20
            f=r+.0018*sin(7*a+i+2*j)
            row.append((x,y+cos(a)*f,z+sin(a)*f))
        rows.append(row)
    o=skin(k,'Bridge tube',rows,k.film,g,closed=True,facet=.20)
    o.data.materials.append(k.steel)
    for f in o.data.polygons:
        if f.index//20 in (4,5,6):f.material_index=1
    for s in SIDES:
        a=V((s*.135,y,z))
        b=V((0,y,z))
        band(k,'Bridge binding',g,a,b,.053,.024,k.bind,.004,i+s,.0018,n=16)
        a.x=s*.64
        band(k,'Boot overlap',g,a,b,.054,.08,k.deep,.005,i+s,.002,n=16)


def outrigger_skin(k,anchor,parent,side,i):
    """Fitted dark film, gathered at the two shoulders of the arm."""
    rng=random.Random(SEED+BOOT_SEED_STRIDE*i+11*side)
    phase=rng.uniform(-pi,pi)
    x,y,d=frame(anchor,HINGE)
    folds=[]
    for v in (.21,.47,.79):
        for a in (.15,.44,.75):
            t=v+rng.uniform(-.039,.049)
            b=a+rng.uniform(-.04,.072)
            for l in (-1,1):
                h=rng.uniform(.011,.023)*l
                w=rng.uniform(.06,.145)
                folds.append((b,t,clamp(b-.12*l),clamp(t+rng.uniform(.075,.235)),w,h))
    def disc(u,v,h):
        # The end clamps and angled lap pull the skin back to the tube.
        a=tau*u+.06*sin(v*11+phase)
        d0=min(1,abs(v-.832)*24,abs(v-.15)*21,abs(v-.466)*19)
        d1=sin(math.pi*v)**.54
        r=.113+.004*cos(3*phase+v*9)
        bunch=1.-.37*exp(-((v-.502)/.155)**2)
        # The flap is creased under the clamp and balloons out on its own
        # side, without changing the shaft or either attachment.
        gather=(.651,.294,.589,.41)[i]+.048*side
        d0=min(d0,abs(v-gather)*34)
        r+=.021*exp(-((v-gather+.068-.015*cos(3*a))/.037)**2)
        r+=.008*exp(-((v-gather-.041-.032*sin(a))/.035)**2)
        r+=d0*d1*(.009*sin(4*a+3*v+phase)+bunch*(
                   .021*(abs(sin(4*a+12*v+.68*sin(3*a)))-.47)+
                   .051*math.tanh(h/.018)*max(0.,sin(pi*u))**.4))
        return anchor.lerp(HINGE,v)+(cos(a)*x+sin(a)*y)*r
    density=(20,34) if i<2 else (15,24)
    ridge_mesh(k,'Upper thermal boot',parent,rng,disc,k.black,density,folds,.766,.0046)
    gap=(.651,.294,.589,.41)[i]+.048*side
    at=anchor.lerp(HINGE,gap)
    band(k,'Cinch',parent,at,HINGE,.121,rng.uniform(.029,.046),
         (k.gum,k.dark,k.bind,k.dark)[(2*i+side//2)%4],.007,phase,.0035,n=20)
    # A section of folded-back tape near the end of the tightening turn.
    rows=[]
    angle=math.atan2(y.z,x.z)+.4*side
    for t in (-.038,-.015,.006,.025,.057):
        row=[]
        for j in range(10):
            u=j/9
            a=angle+(u-.5)*1.58+t*2.3
            l=t*(1+.21*sin(5*a))
            r=.121+.006*sin(7*a+13*l)+.009*sin(pi*u)-.005*(1-sin(pi*u))
            if t==-.038:r=.111
            if t==.057:r=.116
            row.append(at+d*l+(x*cos(a)+y*sin(a))*r)
        rows.append(row)
    skin(k,'Cinch fold',rows,k.ni if i%2==0 and side>0 else k.film,parent,facet=.68)


class Metalwork:
    def __init__(self,k,parent):
        self.parts={}
        self.k=k
        self.parent=parent
    def profile(self,p,axis,outline,mat,n=12,flat=False,cap=True):
        vv,ff,sm=self.parts.setdefault(mat,([],[],[]))
        x,y,d=frame(V(),V(axis))
        start=len(vv)
        for z,r in outline:
            vv.extend(V(p)+d*z+r*(x*cos(j*tau/n)+y*sin(j*tau/n)) for j in range(n))
        if cap:
            ff.append(tuple(reversed(range(start,start+n))))
            sm.append(False)
        for a,((u,r),(v,t)) in enumerate(zip(outline,outline[1:])):
            for j in range(n):
                q=start+n*a+j
                w=start+n*a+(j+1)%n
                ff.append((q,w,w+n,q+n))
                sm.append(not flat and abs(v-u)>abs(t-r)*.25)
        if cap:
            ff.append(tuple(range(len(vv)-n,len(vv))))
            sm.append(False)
    def bolt(self,p,axis,r,shade=None):
        self.profile(p,axis,[(-.22*r,1.26*r),(.25*r,1.26*r),(.31*r,1.05*r)],
                     self.k.steel,10)
        self.profile(p,axis,[(.29*r,.91*r),(.79*r,.91*r),(.93*r,.76*r)],
                     shade or self.k.lip,BOLT_SIDES,True)
    def finish(self,name):
        for m,(vv,ff,sm) in self.parts.items():
            o=self.k.mesh(name+' '+m.name.split('.')[-1],vv,ff,m,self.parent)
            o.data.polygons.foreach_set('use_smooth',sm)


def hinge_plates(k,i):
    gear=k.gear[i]
    m=Metalwork(k,gear)
    # Lateral cheeks with paired nut keepers. The shoe and mounting
    # surface are untouched. The nearest edge to the stage is still at
    # local -Y = 3.247, the outer face of the original Mount.
    for s in SIDES:
        vv=[HINGE+V((v*s,y,z)) for v in (.097,.124) for y,z in PLATE_PROFILE]
        n=len(PLATE_PROFILE)
        f=[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
        f.extend((tuple(reversed(range(n))),tuple(range(n,2*n))))
        if s<0:f=[tuple(reversed(q)) for q in f]
        k.mesh('Split trunnion ear',vv,f,k.case,gear,bevel=.0028)
        v=V((s,0,0))
        m.profile(HINGE,v,[(.123,.058),(.136,.058),(.138,.052),(.138,.041)],
                   k.steel,20,cap=False)
        m.profile(HINGE,v,[(.138,.052),(.144,.050),(.148,.043),(.148,.039)],
                  k.lip,20,cap=False)
        m.profile(HINGE,v,[(.153,.029),(.157,.028),(.161,.021)],k.dark,14)
        m.bolt(HINGE+v*.158,v,.014)
        for y,z in ((-.049,.055),(.023,-.044)):
            m.bolt(HINGE+V((.125*s,y,z)),v,.011)
        # Outside of the two-part clevis where the protective film stops.
        m.bolt((s*.072,-3.144,2.927),(0,-1,0),.012,k.bright)
        m.bolt((s*.056,-base.TRUNNION_R,2.921),(0,0,1),.0107,k.lip)
        # Fitted slip cover on the shoulders of the folded gear.
        a=V((s*.83,-2.054,1.61))
        p=a.lerp(HINGE,.901)
        band(k,'Amber gaiter',gear,p,HINGE,.089,.092,k.deep,.011,2.8+i+s,.004,n=18)
        band(k,'Joint seal',gear,p.lerp(HINGE,.32),HINGE,.088,.023,k.gum,.006,1.4+i,.001,n=14)
        # Folding knee pins stand out under the bright covers at the base.
        at=V((.8*s,-2.24,1.19))
        m.profile(at,v,[(.059,.053),(.078,.056),(.092,.046),(.092,.033)],
                  k.satin,14,cap=False)
        m.profile(at,v,[(.090,.035),(.10,.033)],k.dark,14)
        m.bolt(at+.10*v,v,.019)
        m.bolt(at+V((0,-.081,.0)),(0,-1,0),.014)
    # The umber film tucks into a narrow slot on the silver axial block.
    k.box('Collar keeper',(0,-3.143,2.943),(.097,.018,.019),k.steel,gear,bevel=.003)
    k.rod('Split pin',(-.076,-3.141,2.947),(.081,-3.141,2.947),.0055,k.lip,gear,n=8)
    m.finish('Trunnion fittings')
    m=Metalwork(k,k.legs[i])
    L=(k.pads[i].location-HINGE).length
    for s in SIDES:
        v=V((s,0,0))
        q=V((0,0,-.69*L))
        m.profile(q,v,[(.122,.079),(.128,.082),(.139,.067),(.139,.039)],
                  k.steel,18,cap=False)
        m.profile(q,v,[(.139,.058),(.148,.058),(.157,.049)],
                  k.case,16)
        m.bolt(q+v*.154,v,.023)
    m.finish('Main pivot')


def ladder(k):
    # With the original standoffs, the top rung would graze the extended
    # plunger around 0.30 m of travel. Keep all nine rungs, covered plaque,
    # side case, stow angle and pad position. Reduce only the stand-off.
    primary=k.legs[0]
    for name in ('Ladder rail','Rung','Flag kit shield','Shield strap'):
        for ob in original_parts(primary,name):
            ob.location.y+=LADDER_RELIEF
    for ob in original_parts(primary,'Standoff'):
        a=V((2*ob.location.x,-.201+LADDER_RELIEF,ob.location.z))
        b=V((0,0,ob.location.z))
        ob.scale.z=(b-a).length/(2*math.hypot(ob.location.x,ob.location.y))
        ob.location=(a+b)/2
        ob.rotation_quaternion=(b-a).to_track_quat('Z','Y')
    leg=k.empty('Ladder trim',(0,LADDER_RELIEF,0),parent=primary)
    m=Metalwork(k,leg)
    for s in SIDES:
        x=s*.254
        v=V((s,0,0))
        for j in range(RUNGS):
            z=-.340-.229*j
            # Riveted ends and sleeve roots on the existing nine rungs.
            m.profile((x,-.201,z),-v,[(.010,.022),(.019,.022),(.025,.017)],k.satin,10)
            m.bolt((x+s*.014,-.201,z),v,.0095)
        for z in (-.335,-1.976):
            k.box('Rail foot',(x,-.176,z),(.033,.039,.079),k.case,leg,bevel=.003)
            m.bolt((x,-.224,z-.018),(0,-1,0),.009,k.steel)
            q=V((0,-.004-LADDER_RELIEF,z))
            d=V((x,-.201,z))-q
            m.profile(q,d,[(.108,.037),(.14,.032),(.185,.018)],k.steel,12)
            m.profile(q,d,[(.161,.026),(.178,.026),(.182,.023)],k.bright,12)
        for z in (-.310,-2.18):
            k.box('Rail shoe',(x,-.203,z),(.033,.046,.033),k.steel,leg,bevel=.004)
    # Stainless shield and closure straps stay behind the viewer-left rail.
    for z in (-.656,-1.831):
        k.box('Sealed end',(-.235,-.124,z),(.081,.084,.043),k.case,leg,bevel=.007)
        m.bolt((-.235,-.124,z+(.022 if z> -1 else -.022)),(0,0,1 if z> -1 else -1),.0107)
    k.box('Case fold',(-.19,-.139,-1.245),(.008,.049,1.13),k.ni,leg,bevel=.002)
    for z in (-1.726,-.752):
        k.box('Closure',(-.228,-.165,z),(.061,.034,.026),k.steel,leg,bevel=.003)
        m.bolt((-.198,-.155,z),(1,0,0),.0107)
    m.finish('Ladder fasteners')


def porch(k):
    # LOOK 09. The real corrugation has about 10 pitches across its 81-cm
    # width. Shape the folds, including the shadow down inside each valley.
    for ob in original_parts(k.D,'Corrugation'): ob.hide_render=True
    amber=k.mat('Anodised tread','C09761',.57,.34,noise=31,bump=.00021)
    muted=k.mat('Folded underside','755338',.76,.40,noise=34,bump=.00024)
    pale=k.mat('Lip wear','D7C299',.69,.31,noise=59)
    pitch=PORCH_RUN/PORCH_RIBS
    rows=[]
    for j in range(PORCH_RIBS):
        y=-3.034+pitch*j
        # Shallow forming marks along three ribs break up the glints;
        # keep the pitch constant across the manufactured platform.
        bend={1:.0028,6:-.0035,10:.0024,12:-.0016}.get(j,0.)
        for t,h in ((0,.0015),(.18,.002),(.34,.022),(.42,.024),(.70,.024),(.77,.021),(.90,.002)):
            rows.append([(x,y+pitch*t+bend*(.39+x),3.446+h+bend*x*sin(t*pi))
                         for x in (-.398,-.365,.364,.398)])
    rows.append([(x,-3.034+PORCH_RUN,3.447) for x in (-.398,-.365,.364,.398)])
    tread=skin(k,'Formed porch',rows,amber,k.D,smooth=False)
    me=tread.data
    me.materials.append(muted)
    me.materials.append(pale)
    me.materials.append(k.steel)
    me.materials.append(k.mat('Porch fold','AB8861',.59,.377,noise=29,bump=.00026))
    me.materials.append(k.mat('Rubbed rib','C9AE79',.62,.321,noise=21,bump=.00017))
    for f in me.polygons:
        j,l=divmod(f.index,3)
        f.material_index=(1,1,2,0,2,0,1)[j%7] if l==1 else (2 if j%7==3 else 3)
        if l==1 and j%7 in (2,3,4):
            if j//7 in (1,2,6,11):f.material_index=4
            if j//7 in (4,10):f.material_index=5
    # Radiused nosing and lip splice. No tracks, no dirt, just fabrication.
    m=Metalwork(k,k.D)
    for s in SIDES:
        k.box('Kick rail',(s*.392,-2.48,3.457),(.029,1.135,.034),k.satin,k.D,bevel=.004)
        for j in range(5):
            y=-2.966+j*.227
            m.bolt((s*.391,y,3.474),(0,0,1),.008)
        for y in (-1.99,-2.27):
            m.profile((s*.36,y,3.459),(0,0,1),[(0,.032),(.019,.032),(.028,.021)],k.steel)
        for p in ((s*.35,-3.01,3.385),(s*.136,-3.031,3.081)):
            m.bolt(p,(0,-1,0),.012)
        k.box('Porch tie plate',(s*.344,-3.02,3.376),(.081,.047,.047),k.steel,k.D,bevel=.005)
    k.box('Landing lip',(0,-3.043,3.457),(.807,.036,.03),k.case,k.D,bevel=.004)
    for j in range(6):
        m.bolt((-.351+.141*j,-3.061,3.454),(0,-1,0),.0079)
    m.finish('Porch rivets')


def sampler(obj):
    """An actual contact on the folded surface, measured in its bay."""
    from mathutils.bvhtree import BVHTree
    me=obj.data
    bvh=BVHTree.FromPolygons([v.co for v in me.vertices],[f.vertices[:] for f in me.polygons])
    def point(x,z,bias):
        loc,normal,index,t=bvh.ray_cast((x,-2.5,z),(0,1,0))
        if loc is None: loc=V((x,-2.086,z))
        loc.y-=bias
        return loc
    return point


def seat_seals(k,P,flap):
    """Cut-out blanket corners pressed up around the two stay saddles."""
    at=sampler(flap)
    for s in SIDES:
        x,z=-s*.451,2.911+.074*s
        rows=[]
        for radius,depth in ((.036,-.004),(.043,.006),(.061,.012),(.078,.005),(.086,-.003)):
            row=[]
            for i in range(25):
                a=i*tau/25
                r=radius*(1.+.07*sin(5*a+s)+.047*cos(9*a-s))
                row.append(at(x+cos(a)*r,z+sin(a)*r*.87,depth+.004*sin(12*a+radius*36)))
            rows.append(row)
        o=skin(k,'Stay gasket',rows,k.film,P,closed=True,facet=.89)
        o.data.materials.append(k.ni)
        o.data.materials.append(k.gum)
        for f in o.data.polygons:
            u,v=divmod(f.index,25)
            if (v+5*s)%25<7:f.material_index=1
            if u==0 or v in (3,4,10):f.material_index=2


def pressed_joins(k,P,insulation):
    """A couple of long laps. Follow the displaced material on both sides
    of each return. Only glimpses of the thin metal backing show through."""
    at=sampler(insulation)
    joins=[((-.792,1.877),(-.546,1.905)),((-.546,1.905),(-.515,2.492)),
           ((-.56,2.484),(-.098,2.502)),((.549,2.24),(.824,2.201))]
    for j,((x0,z0),(x1,z1)) in enumerate(joins):
        dx,dz=x1-x0,z1-z0
        length=math.hypot(dx,dz)
        n=int(4+length*42)
        rows=[]
        for t in range(n+1):
            v=t/n
            x=x0+dx*v
            z=z0+dz*v
            slack=sin(pi*v)*(.008+.009*cos(9*v+j))
            row=[]
            for u,lift in ((-.018,-.004),(-.009,.004),(-.003,.006),
                           (.003,.012),(.011,.01),(.022,-.003)):
                off=u+.004*sin(9*v+j)
                row.append(at(x+dz*off/length,z-dx*off/length,
                              lift+slack*exp(-abs(u)*88)))
            rows.append(row)
        o=skin(k,'Lapped cover seam',rows,k.black,P,facet=.59)
        for mat in (k.gum,k.ni,k.carbon):
            o.data.materials.append(mat)
        for f in o.data.polygons:
            a,b=divmod(f.index,5)
            if b==1:f.material_index=3
            if b==2 and j!=3:
                f.material_index=2 if (a+4*j)%17<7 else 1
            if b==3 and j in (0,2):f.material_index=1
        for u in ((.175,.62) if j==1 else (.787,)):
            x=x0+u*dx
            z=z0+u*dz
            rows=[]
            for i in range(9):
                a=(i-4)*.011
                row=[]
                for b in (-.013,-.006,.007,.012):
                    w=a+b*.24
                    row.append(at(x+(dz*w+dx*b)/length,z+(dz*b-dx*w)/length,
                                  .026*exp(-abs(w)*40)-.004*(i in (0,8))))
                rows.append(row)
            skin(k,'Lapped cover tie',rows,(k.bind,k.gum,k.dark,k.film)[j],P,facet=.4)


def patch_tacks(k,P,insulation):
    at=sampler(insulation)
    for n,(x,z,a) in enumerate(SHIELD_CLIPS):
        w=(.088,.054,.076,.086,.037,.064,.071,.091)[n]
        m=(k.gum,k.bind,k.ni,k.bind,k.gum,k.film,k.dark,k.bind)[n]
        rows=[]
        for v in (-.015,-.008,.009,.014):
            row=[]
            for i in range(8):
                u=w*(i/7-.5)
                row.append(at(x+cos(a)*u+sin(a)*v,z-sin(a)*u+cos(a)*v,
                           .0016+.001*sin(2*i)-(.003 if i in (0,7) else 0)))
            rows.append(row)
        skin(k,'Press patch',rows,m,P,facet=.3)
        k.cyl('Punched tack',at(x,z,.0004),.007,.012,k.steel,P,(pi/2,0,0),n=8)
    # The lettering sits just over a dark pressed return. Surround the
    # lower seam with a thin black reveal, leaving the type clean.
    for s in SIDES:
        rows=[]
        for j in range(17):
            z=1.77+.407*j/16
            x=.381*s
            a=at(x+s*.065,z,-.003)
            b=at(x+s*.038,z,.008)
            c=V((x,-2.10,z))
            rows.append([c+V((-s*.005,0,0)),c,b,a])
        skin(k,'Pressed border',rows,k.black,P,facet=.2)


def dress_nozzle(k,gimbal):
    """The fresh aluminide has no soot. A fine pale join is visible
    near the mouth in AS11-40-5921. The gore count is a reconstruction."""
    shell=original_parts(gimbal,'DPS outside')[0]
    m=shell.active_material
    ns=m.node_tree.nodes
    link=m.node_tree.links.new
    bs=ns['Principled BSDF']
    coord=next(n for n in ns if n.type=='TEX_COORD')
    cloud=ns.new('ShaderNodeTexNoise')
    cloud.location=(-737,426)
    cloud.inputs['Scale'].default_value=6.1
    cloud.inputs['Detail'].default_value=3.
    cloud.inputs['Roughness'].default_value=.62
    link(coord.outputs['Object'],cloud.inputs['Vector'])
    tint=ns.new('ShaderNodeValToRGB')
    tint.location=(-463,454)
    dark,pale=tint.color_ramp.elements
    dark.position,pale.position=.245,.749
    dark.color=shared._rgba('858683')
    pale.color=shared._rgba('AFB1AE')
    link(cloud.outputs[0],tint.inputs[0])
    link(tint.outputs[0],bs.inputs['Base Color'])
    bs.inputs['Metallic'].default_value=.61
    for n in ns:
        if n.type=='MAP_RANGE':
            n.inputs[3].default_value=.329
            n.inputs[4].default_value=.611
    seam=k.mat('Skirt weld','B3B3AC',.55,.414,noise=21,bump=.00011)
    # The eight longitudinal runs follow the unaltered wall. Stagger the
    # finish at the low circumferential joint. No stripe cut into the lip.
    me=shell.data
    for j in range(8):
        index=j*12+1
        rows=[]
        for iz in range(4):
            for f in (0.,.27,.64,.88):
                a=me.vertices[index+iz*96].co.lerp(me.vertices[index+(iz+1)*96].co,f)
                b=me.vertices[index+iz*96+1].co.lerp(me.vertices[index+(iz+1)*96+1].co,f)
                p=a.lerp(b,.36+.007*sin(7*f+iz+j))
                tangent=(b-a).normalized()
                radial=V((p.x,p.y,0)).normalized()
                rows.append([p+tangent*ds+radial*dr for ds,dr in
                             ((-.006,-.001),(-.004,.001),(0,.0021),(.004,.0013),(.006,-.001))])
        skin(k,'Gore weld',rows,seam,gimbal,facet=.43)


def bell_edges(k):
    # Smooth niobium cone above a fine folded-over bead. A collar eases
    # into each of the two original lathed joints without a gap.
    gimbal=base.part('LM.DPS gimbal')
    def lip(name,profile,mat,n):
        rows=[[(r*cos(j*tau/n),r*sin(j*tau/n),z) for j in range(n)] for r,z in profile]
        skin(k,name,rows,mat,gimbal,closed=True,facet=.20)
    lip('Bell rolled lip',((.735,-1.089),(.737,-1.096),(.751,-1.100),
            (.758,-1.098),(.760,-1.092),(.759,-1.086),(.756,-1.083)),k.case,128)
    lip('Rim fillet',((.699,-.882),(.705,-.876),(.709,-.869),(.707,-.862),
            (.702,-.861),(.7,-.858)),k.steel,96)
    lip('Skirt fillet',((.571,-.292),(.581,-.277),(.596,-.271),(.600,-.261),
            (.593,-.251),(.555,-.245)),k.steel,96)
    lip('Nozzle throat',((.402,.041),(.422,.033),(.442,.031)),
        bpy.data.materials['FOIL_LM.Void'],48)
    dress_nozzle(k,gimbal)
    # The little radar plate is fastened to the angled foot of the box.
    p=base.part('LM.Landing radar plate')
    up=p.rotation_euler.to_matrix()@V((0,0,1))
    k.box('Radar tray',p.location+up*.039,(.549,.524,.067),k.dark,k.D,p.rotation_euler,.009)
    # The aft door seal: tuck fasteners into the folded edge.
    P=k.bays[5]
    k.box('Aft seam tab',(.014,-2.089,2.255),(.119,.044,.038),k.gum,P)
    k.box('Aft seam hem',(.011,-2.102,1.791),(1.241,.022,.033),k.black,P)

# The same photo seen through different amounts of tension. A strip drawn
# lengthwise on a strut has a few long highlights instead of granular sparkle.
def pulled_film(material,title,tension):
    m=material.copy()
    m.name='FOIL_Ply.'+title
    for node in m.node_tree.nodes:
        if node.type=='BUMP':
            node.inputs['Distance'].default_value*=tension
    return m


def return_fold(k,j,relief,xy,width,angle,slope,mat):
    """Shallow arc across the deck. The width of exposed metal varies
    down the crest. Both sides press into the actual blanket."""
    rows=[]
    phase=21.4*xy[0]
    along=V((sin(angle),-cos(angle),0))
    across=V((cos(angle),sin(angle),0))
    for i in range(25):
        t=i/24
        u=t-.5
        v=(.293+.056*cos(phase))*width*u*u+.00093*cos(t*13.0+phase)
        middle=V((xy[0],xy[1],Z_JOIN+.026))+along*(width*u)+across*v
        middle.z+=.0018*sin(8*t+phase)+.00047*sin(17*t)
        lip=slope+.212*sin(8*t+phase)+.137*sin(25*t-.47*phase)
        edge=-.004+.0015*sin(11*t+phase)
        row=[]
        reach=ease((.5-abs(u))/.23)
        for offset,z,weight in ((-.073,-.005,0),(-.046,.004,.28),(-.029,-.015,.72),
                          (edge,edge*lip,1.),(.002,.002*lip,1.),
                          (.008,.018,1.),(.017,.009,1.),(.029,.002,.86),(.043,.003,.37),(.052,-.005,0)):
            q=middle+offset*across
            hit=relief.ray_cast((q.x,q.y,3.48),(0,0,-1))[0]
            r=weight*reach
            h=hit.z if hit is not None else Z_JOIN
            q.z=(q.z+z)*r+(1-r)*(h+.004*sin(t*pi)-.009*(weight==0))
            if abs(offset)>.02:
                q.z+=sin(27*t+phase)*.0032*r
            row.append(q)
        rows.append(row)
    o=skin(k,'Standing return',rows,mat,k.bays[j],smooth=False)
    o.data.materials.append(k.roll)
    o.data.materials.append(k.gum)
    o.data.materials.append(k.bright)
    for f in o.data.polygons:
        u,v=divmod(f.index,9)
        if v==3 and j==2:f.material_index=1
        if v==7 or u<3:f.material_index=2
        if v==5 and 6<u<14:f.material_index=3


def cap_folds(k,j,upper):
    """Fold the upper blanket back into the existing outer deck. Work
    between the hard points, keeping the radial tape and inner seal seated."""
    me=upper.data
    rng=random.Random(SEED+197*j)
    phase=rng.uniform(-pi,pi)
    for v in me.vertices:
        y,x=divmod(v.index,20)
        if x in (0,19) or not 0<y<=9:continue
        q=v.co
        u=(q.x/(HALF+(q.y+APOTHEM)*(.25-HALF)/1.46)+1)*.5
        w=q.y+APOTHEM
        # A high, narrow ridge paired with a trough to either side.
        # Concentrate the fold near the edge exposed by an opening door.
        tie=.26+.086*sin(6*u+phase)+.151*(u-.5)
        z=.049*exp(-abs(w-tie)/.047)-.031*exp(-((w-tie+.077)/.049)**2)
        z+=.039*(abs(sin(14*u+6*w+phase+1.05*sin(6*u-4*w)))-.72)
        z+=.016*(abs(sin(35*u-28*w+phase))-.57)
        q.z+=ease((.73-w)*3.9)*(.88*z-.005)
        if w<.48:q.z=min(Z_JOIN+.026,max(Z_JOIN-.073,q.z))
    normals(me,.86)
    from mathutils.bvhtree import BVHTree
    relief=BVHTree.FromPolygons([v.co for v in me.vertices],[f.vertices[:] for f in me.polygons])
    me.materials.append(k.film)
    me.materials.append(k.black)
    me.materials.append(k.gold)
    grades={0:(2,1,1,0),1:(1,0,0,2),2:(0,2,1,0),3:(1,2,0,0),7:(1,2,0,1)}
    start=(3,3,5,4,0,0,0,2)[j]
    end=(9,11,13,8,0,0,0,11)[j]
    for face in me.polygons:
        y,x=divmod(face.index//2,19)
        if y>8:continue
        if y<start:
            color=grades[j][0 if x<end else 1]
        elif y<7: color=grades[j][2 if x<end else 3]
        else: color=0
        if x==0 and j in (1,2):color=4
        if j in (0,2) and x>=16 and y<start-1:color=3
        if y==0 and x<4 and j==1:color=3
        face.material_index=color
    # The outer cap is pinched along its diagonal join. A tight roll
    # catches the sun progressively as the view changes over the doors.
    if j==2:
        return_fold(k,j,relief,(-.31,-1.826),.318,.642,1.39,k.film)
        return_fold(k,j,relief,(.121,-1.721),.183,.77,1.45,k.deep)
    if j==1:
        return_fold(k,j,relief,(-.635,-1.895),.157,1.386,1.248,k.film)
    # Follow the actual rows of the crumpled blanket right across a bay.
    # The narrow seams have a compressed valley and a standing rolled edge.
    for side in (0,1):
        if side:
            line=[(i,end) for i in range(8)]
        else:
            line=[(start,i) for i in range(20)]
        rows=[]
        for i,(t,u) in enumerate(line):
            a=me.vertices[t*20+u].co
            row=[]
            for x,z in ((-.39,-.005),(-.22,.004),(-.08,.019),(.031,.015),(.16,.009),(.31,-.005)):
                b=me.vertices[t*20+u+(1 if side else 20)*(1 if x>=0 else -1)].co
                q=a.lerp(b,abs(x))
                q.z+=z+.004*sin(2.5*i+phase+6*x)
                row.append(q)
            rows.append(row)
        o=skin(k,'Deck binder',rows,k.gum if j==1 else k.bind,k.bays[j],facet=.79)
        o.data.materials.append(k.ni)
        o.data.materials.append(k.deep)
        for f in o.data.polygons:
            u,v=divmod(f.index,5)
            if v==2 and ((u+j)%12)<6: f.material_index=1
            if v==4 or (v==3 and j in (1,7)):f.material_index=2
        if not side:
            # Dark tape pressed over the seam here. Folded ends extend in
            # different directions depending on the technician's approach.
            for m,t in enumerate((2,6,11,16)):
                a=rows[t][2]
                b=rows[t+1][2]
                row=[]
                displacement=[]
                length=rng.uniform(.065,.094)
                free=(j,m) in ((0,3),(1,0),(1,2),(2,0),(2,1),(2,2),(2,3),(3,0))
                for delta in (-1.,-.87,-.56,-.33,-.12,.0,.24,.49,.68,.82,1.):
                    strip=[]
                    for u in (-.25,-.09,.103,.25):
                        at=a.lerp(b,.456+u+.132*delta)
                        at.y+=delta*length
                        # The ends follow the displaced cap. The middle
                        # bridges the crimp. One end can be doubled back.
                        seat=relief.ray_cast((at.x,at.y,3.52),(0,0,-1))[0]
                        t=ease((abs(delta)-.07)/.47)
                        if seat is not None:
                            at.z+=t*(seat.z-at.z)
                        at.z+=.004+.0028*sin(5*u+phase-2*delta)+.007*(1-t)
                        if delta==1. or (delta==-1. and not free):
                            at.z-=.009
                        tip=max(0.,-delta-.14)**1.7
                        if free:
                            at.z+=tip*(.035+.008*sin(7*u+m))
                        displacement.append(V((.002*u,.003,.009+.002*cos(u*6+j)))*tip)
                        strip.append(at)
                    row.append(strip)
                tie=skin(k,'Binder tie',row,(k.film,k.black,k.ni,k.gum)[(m+j)%4],k.bays[j],facet=.48)
                if free:
                    elastic_tab(k,tie,displacement)


def elastic_tab(k,ob,displacement):
    """Only the tail flexes. Keep every bonded vertex exactly at rest."""
    ob.shape_key_add(name='FOIL_Bonded')
    tip=ob.shape_key_add(name='FOIL_Elastic recovery')
    for vertex,delta in zip(tip.data,displacement):
        vertex.co+=delta
    tip.slider_min=-1.
    tip.id_data.name=ob.name+' flex'
    k.free_ends.append(tip)


def key_returns(k):
    """Bake the small, damped response to the two mechanical impulses.
    There is no ambient wind in the adapter. During extraction the
    last transfer of load is already 31 seconds behind us at the cut."""
    @base.on_shot
    def response(sid):
        impulses={'S2':((base.SEPARATE,.48),(base.THROW,1.)),
                  'S6':((base.EJECT,.69),)}.get(sid,())
        for j,tip in enumerate(k.free_ends):
            key=tip.id_data
            key.animation_data_clear()
            tip.value=0.
            if not impulses: continue
            omega=tau/(10.4+3.2*sin(j*4.34))
            decay=11.7+4.6*cos(3.8*j)
            for frame in range(impulses[0][0]-1,impulses[-1][0]+65):
                val=0.
                for f,power in impulses:
                    t=frame-f-.39*(j%3)
                    if 0.<t<62.:
                        val+=power*exp(-t/decay)*sin(omega*t)*ease((62.-t)*.07)
                tip.value=val*(-1 if j in (1,4,5) else 1)
                tip.keyframe_insert('value',frame=frame)
            key.animation_data.action.name=key.name+' response'
            base.linear(key)


def deck_seams(k):
    """Separated cap strips and occasional nickel patches at the upper seal.
    Stay on the existing deck and keep the ascent join clear."""
    for j,P in enumerate(k.bays):
        upper=next(o for o in original_parts(P,'Deck') if o.active_material==k.deep)
        layer=upper.data
        layer.materials.append(k.pulled)
        # The shared deck has 19 cells in each direction. The pulled
        # film gives a longer reflection near the folded edge.
        for f in layer.polygons:
            if f.center.y<-1.77:f.material_index=1
        if j in (0,1,2,3,7):
            cap_folds(k,j,upper)
        flip=(-1)**j
        for side in SIDES:
            # All on the existing radial seam. Three clips secure one joint.
            rows=[]
            for i in range(9):
                a=layer.vertices[20*i+(19 if side>0 else 0)].co.copy()
                b=layer.vertices[20*i+(18 if side>0 else 1)].co.copy()
                row=[]
                for u,z in ((0,-.003),(.05,.004),(.28,.009),(.46,.005),(.56,-.003)):
                    p=a.lerp(b,u)
                    p.z+=z+.002*sin(u*6.7+j+i)
                    row.append(p)
                rows.append(row)
            mat=k.gum if side==flip else k.bind
            skin(k,'Deck lap',rows,mat,P,facet=.46)
        # A few unequal turnover lengths. Avoid bright beads in a ring.
        u=.48+.39*sin(j*4.4)
        W=.135 if j%2 else .084
        for h in (u,min(.89,u+.092)) if j in (0,3,6) else (u,):
            x=HALF*(2*h-1)
            y=-APOTHEM
            rows=[]
            for t,delta in ((0,-.003),(.28,0),(.72,.006),(1,-.003)):
                rows.append([(x+W*(t-.5),y+dy+delta,Z_JOIN+dz+delta)
                         for dy,dz in ((-.004,-.074),(-.011,-.027),(-.006,.004),(.009,.008),(.057,.0))])
            skin(k,'Seam keeper',rows,k.ni if j in (0,3,6) else k.gum,P,facet=.38)


def diagonal_lap(k,g,a,s,i):
    """One pulled sheet and a thin, brighter edge folded over the darker side."""
    x,y,d=frame(a,HINGE)
    # The side facing out of the bay gets more sun than the inside.
    out=V((s*.57,-.82,0))
    offset=math.atan2(out.dot(y),out.dot(x))+s*.168
    phase=i*1.18+s*.84
    rows=[]
    for j in range(28):
        v=j/27
        t=.084+v*.791
        row=[]
        for l in range(15):
            u=l/14
            az=offset+2.06*(u-.5)+.055*sin(v*13+phase)+.043*cos(23*v+u+phase)
            shift=.007*sin(3*u+phase+v*13)+.003*sin(u*26+phase)
            wick=abs(sin(8*u+v*2.1+phase))-.6
            buckle=.008*exp(-((v-.223+.134*u)/.027)**2)
            buckle+=.006*exp(-((v-.732-.105*u)/.036)**2)
            # An irregular diagonal crease changes sides at the lap.
            # Keep a wide, taut area between the two sets of short ripples.
            creased=.007*exp(-abs(v-.52-.23*(u-.49))/.033)
            creased-=.004*exp(-abs(v-.589-.137*(u-.47))/.059)
            r=.09+(.003*(abs(sin(33*v+4*u+phase))-.7)+.016*wick+buckle+creased)*sin(v*pi)
            if s==(-1)**i:
                r-=.007*exp(-((t-.334)/.052)**2)
            # The lap tucks beneath the helical binding on this brace.
            r-=.009*exp(-((t-.552)/.04)**2) if s==(-1)**i else 0.
            row.append(a.lerp(HINGE,t+shift)+r*(cos(az)*x+sin(az)*y))
        rows.append(row)
    o=skin(k,'Pulled diagonal',rows,k.long_film,g,facet=.76)
    o.data.materials.append(k.film)
    o.data.materials.append(k.gum)
    o.data.materials.append(k.tight)
    for f in o.data.polygons:
        v,u=divmod(f.index,14)
        if u>=(10 if i==1 else 12):f.material_index=1
        if u==(9 if i==1 else 11):f.material_index=2
        if v==8 or (v==7 and s==1):f.material_index=2
        if v==21 and s==-1:f.material_index=3
    strips=[]
    for dx in (-.002,.003,.006):
        edge=[]
        for row in rows:
            v0=row[0]
            v1=row[1]
            edge.append(v0.lerp(v1,(dx+.002)/.009)+V((s*.48,-.84,.2))*dx)
        strips.append(edge)
    skin(k,'Folded edge on diagonal',strips,k.gum,g,facet=.36)


def brace_caps(k,g,i):
    # Fold the heat protection over the dark ends of the short struts.
    for s in SIDES:
        start=V((s*.80,-2.24,1.19))
        end=k.pads[i].location.lerp(HINGE,.305)
        x,y,d=frame(start,end)
        phase=i*1.47+s*.91
        rows=[]
        for t in range(15):
            v=t/14
            row=[]
            for j in range(18):
                a=tau*j/18
                long=.105+.379*v+.007*(sin(6*a+phase)+.32*sin(8*a+8*v))
                dr=.012*(abs(sin(4*a+v*5+phase))-.52)+.0044*sin(9*a-3*v)
                dr+=.009*exp(-((v-.69-.13*sin(2*a+phase))/.083)**2)
                rad=.074+dr*(.56+.44*sin(pi*v))+.006*exp(-((v-.11)/.09)**2)
                row.append(start.lerp(end,long)+rad*(x*cos(a)+y*sin(a)))
            rows.append(row)
        skin(k,'Black end cover',rows,k.black,g,closed=True,facet=.42)
    for ob in original_parts(g,'Brace insulation'): ob.hide_render=True

# Between the pressure bands of a primary leg, the flexible sleeve is free
# to shift. At a clamp it is compressed against the tube. Work in place on
# the shared corrugated meshes, including their bright and dark half-shells.
def primary_jacket(k,i):
    parent=k.legs[i]
    phase=i*1.763
    for sleeve in original_parts(parent,'Thermal sleeve'):
        if sleeve.active_material==k.gold:
            ankle_folds(k,sleeve,i)
        if sleeve.active_material!=k.ni:continue
        me=sleeve.data
        for v in me.vertices:
            q=v.co
            a=math.atan2(q.y,q.x)
            z=-q.z
            u=clamp((z-.244)/1.573)
            if u in (0.,1.):continue
            t=min(abs(z-h) for h in k.ties[i])
            # A stretched patch at each binding and more surplus at the
            # lower end, where the sleeve is tucked into the cross piece.
            relax=ease(t/.086)
            ridge=abs(sin(15*z-3*a+phase+1.14*sin(7*z+a*3)))-.62
            crease=abs(sin(29*z+5*a+phase+.52*sin(12*z-6*a)))-.47
            # Suppress the regular extruded corrugations of the factory
            # blank. The angular folds run out at each tape impression.
            sidefold=abs(sin(4*a+phase+2.3*z+.58*sin(11*z+2*a)))-.56
            r=.111+.15*(math.hypot(q.x,q.y)-.113)
            r+=relax*(.014*ridge+.012*crease+.016*sidefold)
            r+=.004*abs(sin(12*a+1.4*z))
            r-=.005*(1-relax)
            q.x=r*cos(a)
            q.y=r*sin(a)
            q.z+=.012*sin(5*a+z*17)*sin(pi*u)
        normals(me,.69)
        # The blanket on the inboard side wraps partially across the
        # silver, then turns back. A wider black overlap protects a clamp.
        me.materials[0]=k.leg_foil
        me.materials.append(k.underside)
        me.materials.append(k.black)
        me.materials.append(k.bind)
        for f in me.polygons:
            q=f.center
            a=math.atan2(q.y,q.x)
            z=-q.z
            if z<.265 or z>1.798: continue
            # Match the selvedge to the actual cut edges of the rolled
            # sheet. Break a span where it meets a tie, never mid-panel.
            row,col=divmod(f.index,72)
            if a>0. or (a<-2.97):
                f.material_index=1
            if .338+.023*sin(a)+.012*i<z<.489+.02*cos(a)-.012*i:
                f.material_index=2
            if (i in (1,3)) and 20<=row<=22:
                f.material_index=1
            if row==29 and i==1:f.material_index=3
        if i in (0,1):
            leg_splice(k,i,parent,me)
    # Retain the amber overlaps down the inboard sides.
    for sleeve in original_parts(parent,'Amber sleeve'):
        me=sleeve.data
        for v in me.vertices:
            q=v.co
            a=math.atan2(q.y,q.x)
            depth=.004*sin(a*4+q.z*9+phase)+.001*sin(a*12-q.z*7)
            q.y+=depth*sin(a)
            q.x+=depth*cos(a)
        normals(me,.29)


def leg_splice(k,i,parent,me):
    """Silver heat protection is seamed up one side. Keep the lip
    restrained at each tape turn, leave two larger tucked ends."""
    from mathutils.bvhtree import BVHTree
    bvh=BVHTree.FromPolygons([v.co for v in me.vertices],[f.vertices[:] for f in me.polygons])
    a0=-1.11 if i==0 else -2.477
    def point(t,z,ex):
        angle=a0+.061*sin(10*z+1.8*i)+.021*cos(23*z)+t
        out=V((cos(angle),sin(angle),0))
        p,_,_,_=bvh.ray_cast(out*.176+V((0,0,-z)),-out)
        if p is None:p=out*.111+V((0,0,-z))
        near=min(abs(z-h) for h in k.ties[i])
        return p+out*(ex-.009*exp(-(near/.02)**2))
    for j,(start,end) in enumerate(((.466,.841),(1.026,1.612))):
        rows=[]
        for m in range(36):
            v=m/35
            z=start+(end-start)*v
            rows.append([point(t,z,dr+.0021*sin(13*v+t*7)) for t,dr in
                    ((-.29,-.006),(-.215,.003),(-.13,.007),(.06,.014),(.156,.005),(.207,-.006))])
        o=skin(k,'Longitudinal splice',rows,k.film if j==0 else k.ni,parent,facet=.68)
        o.data.materials.append(k.gum)
        o.data.materials.append(k.bright)
        for f in o.data.polygons:
            v,u=divmod(f.index,5)
            if u in (0,1):f.material_index=1
            if u==2 and 6<v<24:f.material_index=2
    for j,z in enumerate((.742,1.114,1.444,1.496)):
        rows=[]
        for m in range(9):
            a=(m-4)*.184
            rows.append([point(a,z+h-.024*a,.017*exp(-2*abs(a))-.004*(m==0 or m==8))
                         for h in (-.014,-.008,.008,.013)])
        skin(k,'Fold keeper',rows,(k.ni,k.bind,k.gum,k.dark)[j],parent,facet=.59)


def ankle_folds(k,sleeve,i):
    """The thin film stretches between two tape wraps and bunches at the
    ball joint. Preserve the original radius, ends and shared gold grade."""
    sleeve.data.materials[0]=k.tight
    phase=i*1.83
    length=(HINGE-k.pads[i].location).length
    for v in sleeve.data.vertices:
        q=v.co
        z=q.z+length
        a=math.atan2(q.y,q.x)
        # Two tape impressions. The second one is very near the collar.
        tuck=max(exp(-((z-h+.007*sin(a))/.027)**2) for h in (.283,.586))
        slack=ease((.267-z)/.145)+.76*ease((z-.551)/.16)
        crease=abs(sin(5*a+phase+.66*sin(2*a+z*5)))
        crease+=.5*abs(sin(12*a-.54*z+phase))-.92
        r=.114+.25*(math.hypot(q.x,q.y)-.115)
        hinge=abs(sin(13*z+3*a+.57*sin(13*z+phase+5*a)))-.64
        r+=(.014*crease+.012*hinge+.003*sin(2*a+z*4+phase))*(1.-.76*tuck)
        r+=.009*slack*(abs(sin(8*a+46*z+1.1*sin(3*a+phase)))-.55)
        r-=.004*tuck
        q.x,q.y=r*cos(a),r*sin(a)
    normals(sleeve.data,.56)
    me=sleeve.data
    me.materials.append(k.film)
    me.materials.append(k.bind)
    for f in me.polygons:
        row,col=divmod(f.index,72)
        if row==39: continue
        if 5+2*i<=row<=9+2*i or (30<=row<34 and i%2):f.material_index=1
        if row==(19-3*i):f.material_index=2


def shoulder(k,i):
    """Small crimped gathers over the rolled edge at each spreader.
    Leave rectilinear dark areas clear between the two saddles."""
    g=k.gear[i]
    for s in SIDES:
        p=V((s*.83,-2.053,3.035))
        x,y,d=frame(p,HINGE)
        phase=1.73*i-1.61*s
        rows=[]
        for j in range(10):
            v=j/9
            row=[]
            for l in range(26):
                t=l*tau/26
                h=.012*sin(6*t+phase)+.017*cos(3*t+phase)
                q=.093+.127*v+v*h
                r=.121+.009*sin(v*pi)+.012*(abs(sin(6*t+v*3.8+phase))-.48)
                r+=.006*cos(t*4+phase+v*6)
                row.append(p.lerp(HINGE,q)+(x*cos(t)+y*sin(t))*r)
            rows.append(row)
        o=skin(k,'Shoulder tuck',rows,k.black,g,closed=True,facet=.43)
        o.data.materials.append(k.film)
        o.data.materials.append(k.gum)
        for f in o.data.polygons:
            j,l=divmod(f.index,26)
            if j in (2,3) and (l+3*i)%13<10:f.material_index=1
            if j==8 and l%6:f.material_index=2
        # Cut ends turned on the underside of the wrap.
        for u in (9,22):
            a=rows[8][u]
            b=rows[6][u]
            offset_strip(k,'Fold at saddle',g,a,b,x*cos(u*tau/26)+y*sin(u*tau/26),
                         .005,k.bind,.027)


def build():
    """Dress the shared vehicle. LM.Eagle drives the entire package."""
    k=Shop()
    k.ties={}
    k.free_ends=[]
    scales(k)
    k.overlap=pulled_film(k.black,'Apron outer ply',.86)
    k.overlap.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.205
    k.pulled=pulled_film(k.deep,"Drawn Kapton",.34)
    k.tight=pulled_film(k.gold,"Cylinder film",.84)
    # Under tension the repair film transmits a little more of the
    # reflected light from the silver sheet at the ankle.
    bs=k.tight.node_tree.nodes['Principled BSDF']
    bs.inputs['Metallic'].default_value=.889
    for node in k.tight.node_tree.nodes:
        if node.type=='MAP_RANGE':
            node.inputs[3].default_value=.122
            node.inputs[4].default_value=.287
    k.long_film=pulled_film(k.deep,'Stretched heat film',.063)
    bs=k.long_film.node_tree.nodes['Principled BSDF']
    bs.inputs['Metallic'].default_value=.948
    for node in k.long_film.node_tree.nodes:
        if node.type=='MAP_RANGE':
            node.inputs[3].default_value=.07
            node.inputs[4].default_value=.197
    k.roll=pulled_film(k.long_film,'Pressed face',.4)
    for node in k.roll.node_tree.nodes:
        if node.type=='MAP_RANGE':
            node.inputs[3].default_value=.036
            node.inputs[4].default_value=.114
    k.underside=pulled_film(k.deep,"Rolled underside",.49)
    k.leg_foil=pulled_film(k.ni,"Strut sheathing",.51)
    deck_seams(k)
    for j in BAYS:
        buckled_side(k,j)
        for s in SIDES:
            edge_return(k,j,s)
    nickel_floor(k)
    folded_apron(k)
    for i in range(len(LEGS)):
        hinge_plates(k,i)
        lower_cross_member(k,i)
        dress_beams(k,i)
        strut_tape(k,i)
        pad_shell(k,i)
        if i: stowed_probe(k,i)
        lower_boot(k,i)
        primary_jacket(k,i)
        shoulder(k,i)
        brace_caps(k,k.gear[i],i)
    deflectors(k)
    ladder(k)
    porch(k)
    bell_edges(k)
    key_returns(k)
