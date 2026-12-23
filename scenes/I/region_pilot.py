"""Armstrong's right IVA glove and the attitude controller, in the LM frame.

Body sections in millimetres. Wrist coordinates run along -Y into the
fingers. The grip and loaded digits use controller coordinates, common
origin at the ACA pivot. WR translates between them. FLY rotates the
whole assembly, TENSION seats the pads, RELAX releases the cloth.
All animation is keyed in continuous scene I frames and tagged for
base.setup_shot. No farm scripts or external image paths are required.
"""
from math import pi, sin, cos, tau, radians
from mathutils import Vector
import bpy, base, shared
from region_pilot_form import (np, BVHTree, m, ease, bell, unit, sample, loft, quads, fit_to_grip,
                               refit, surface, scalar, shape, discard)


SEED = 385
DIGITS = ('Index','Middle','Ring','Little')
N_PLEATS = 5
N_LOCKS = 3
RESTS = (70.,94.25,118.6,142.15)
SLEEVE_SEAMS = (-.059,.054)
SCREWS = 4
CASE_FASTENERS = (-51.,-18.,17.,51.)
ISOLATORS = (-45.,-20.)
BAR_TACKS = (1.44,1.49,1.897)
FLAP_GRID = (15,44)
# Rows along the pattern and divisions around each section.
FINGER_GRID = (145,36)
THUMB_GRID = (139,44)
PALM_GRID = (75,84)
CUFF_GRID = (113,120)
SLEEVE_GRID = (214,86)
MOLD_N = 112
STRAP_N = 136
PLEAT_N = 72
HEM_COUNT = 112
TAPE_GRID = (98,14)
CREASES = ((24,4.6,4.7,1.86),(40,4.95,5.05,-.6),(61,5.1,4.2,2.84))
GUSSET_HEIGHTS = (148.6,123.,99.3)
PADS_PHASE = (1,0,1,2,-1)

# Hand origin in pivot millimetres
WR = -np.asarray(base.IVA_GRIP)*1000
WR[2]+=base.GRIP_DROP*1000


# Frame I, pitch forward, roll, twist, in degrees.
FLY = [(-8,0,0,0), (1,0,0,0), (18,.17,-.14,.1), (32,.1,-.22,.12),
       (48,.39,-.33,.21), (53,.47,-.36,.33), (59,-.29,.09,-.22),
       (64,.08,.03,.01), (80,0,.03,-.03), (114,.06,-.1,.2),
       (180,.05,.04,.11), (354,-.11,.03,0), (370,0,0,0),
       (384,-.22,.12,-.29), (base.ATT_HOLD,0,0,0), (394,2.18,-1.11,.88),
       (398,3.55,-2.02,1.69),
       (405,4.34,-2.48,2.22), (411,3.81,-1.9,1.9), (base.P66,3.25,-.86,1.58),
       (434,2.55,-.55,.76), (443,.6,.31,-.12), (450,-.36,.1,-.38),
       (460,.24,-.14,-.07), (479,.09,-.52,-.22), (504,-.51,.16,.23),
       (526,-3.8,1.03,-.07), (542,-.08,.85,-.44), (560,.02,-.28,-.07),
       (578,2.01,-.13,.67), (603,.06,-.3,-.39), (750,.23,.11,.21),
       (802,.08,.88,-.34), (819,-.12,.65,-.13), (855,.03,-.11,-.01)]


# Frame controls are continuous I frames, also for the shape keys. The
# first catch precedes the stick motion. A small pressure pulse on the
# trailing fingers keeps the hand closed when the thumb gives a little.
TENSION=[(-5,.24),(16,.31),(26,.35),(45,.33),(53,.44),(59,.06),(68,.19),
         (83,.13),(108,.27),(155,.19),(345,.18),(367,.21),(379,.28),
         (384,.44),(388,.68),(396,.92),(402,.99),(410,.86),
         (420,.76),(424,.81),(433,.72),(443,.26),(450,.2),(466,.32),
         (500,.31),(524,.8),(551,.32),(576,.61),(608,.26),(803,.38),(845,.24)]

# Pressure garment. Stitches and ink are carried by the *current* folded
# surface. I54 lets a longitudinal fold go, I388 draws the other side taut.
RELAX=[(-9,.04),(17,.08),(37,.02),(50,0),(base.THROTTLE,.13),(60,1.),
       (66,.72),(81,.78),(106,.66),(122,.75),(180,.62),(361,.65),
       (388,.54),(403,.26),(421,.34),(451,.72),(477,.56),(805,.38)]

# Travel within the bearing, in degrees about wrist +Y.
WRIST_TWIST = [(-6,.27),(1,0),(18,-.93),(31,.29),(39,-.22),(52,-1.32),(56,-.63),
                      (61,1.88),(66,1.13),(76,1.86),(93,.23),(111,1.34),(124,.76),(164,1.12),
                      (352,1.16),(376,.92),(385,-.24),(393,-1.48),
                      (401,-2.38),(418,-1.74),(425,-1.96),(433,-1.47),
                      (445,.47),(454,.54),(469,.36),(504,.62),(529,-1.28),
                      (551,-.31),(576,-.86),(604,.27),(801,-.63),(846,.04)]

def attitude(pivot):
    for f,x,y,z in FLY:
        pivot.rotation_euler=tuple(map(radians,(x,y,z)))
        pivot.keyframe_insert('rotation_euler',frame=f)
    base.clock(pivot)

# Double-wall pressure garment. Forearm length to bend ~295 mm.
ARM=[(0,12.6,0,49,49),(0,15.2,0,51.7,51.7),(0,17.1,0,55.86,55.9),
     (0,20.2,0,58.5,58.6),(0,26.7,-.21,59.8,60.4),(0,36,-.58,61.8,62.47),
     (.7,50,-1.8,64.3,65.64),(2.8,69,-4.8,68.45,67.43),
     (4.9,93,-10.74,70,69.3),(8.5,121,-18.76,73.9,73.82),
     (13,153,-25.6,74.,74.2),(20,192,-33.7,76.3,75.6),(27.3,225,-36.6,77.5,75.7),
     (36,260,-31,79,76),(48.,292,-15,83,78.8),(58,316,11,84.6,81),
     (65,331,44,84,82.23),(72,338,80,83.1,83),(77,339,127,84.8,82),
     (80,337,169,81,79),(81,334,191,72,69)]
# centre, inclination around the arm, breadth, depth, angular extent
TUCKS=((38.,3.2,5.7,3.82,1.03),(62.8,4.36,6.8,4.85,.68),
       (74.7,3.1,7.2,4.95,.83),(99.,4.84,9.8,5.4,.78),
       (124.2,3.69,7.1,7.2,1.01),(151.,2.53,11.92,5.3,1.42),
       (178.,4.92,10.54,7.3,1.17),(205.4,3.54,12.,6.22,1.37),
       (236.,4.44,9.,8.,1.14),(265.,2.77,13.,6.,1.7),(290.,4.53,9.,9.,1.36))


def crevice(pts,halfspan):
    """Transfer on the low, protected side of folds in the cut pattern.
    Compare each point to a chord across the front face of that fold."""
    n=unit(np.cross(np.roll(pts,-1,axis=1)-np.roll(pts,1,axis=1),
                    np.gradient(pts,axis=0)))
    idx=np.arange(len(pts))
    chord=.5*(pts[np.maximum(0,idx-halfspan)]+pts[np.minimum(len(pts)-1,idx+halfspan)])
    return ease(np.sum(n*(chord-pts),axis=-1)/3.4)


def crown_line(t):
    return 3.815+.091*np.sin(.017*t+.8)+.016*np.sin(.087*t-.15)


def return_line(a):
    return 84.7+6.48*np.sin(a*2+.71)+2.75*np.sin(a*5+.56)+1.24*np.sin(a*9)


def sleeve_surface(load,relax):
    C,r,s,R,S,l,a=loft(ARM,SLEEVE_GRID[0],(1,0,0),SLEEVE_GRID[1])
    msk=ease((l-5)/31.)*ease((l[-1]-l)/135.)
    inside=np.maximum(0,-np.sin(a))**3
    # The inside of the elbow gathers in the turn.
    fold=np.zeros_like(l+a)
    for i,(y,b,w,h,spread) in enumerate(TUCKS):
        strength=np.exp((np.cos(a-b)-1)/spread**2)
        pos=l-y-(.11*y+5.8)*np.sin(a*2+2.21*i)-5.4*np.sin(4*a-i)
        pos+=1.4*np.cos(6*a+.018*l)+.92*np.sin(9*a-.03*l)
        pos+=relax*4.85*np.cos(a+i*.41)-load*4.78*np.sin(a+.36)
        crease=bell(pos,-w,w)-1.1*bell(pos,.08*w,w*.58)+.43*bell(pos,w*1.21,w*.84)
        fold+=strength*h*crease
    gather=1.46*np.sin(4*a+.037*l)+1.35*np.sin(7*a+.14+.013*l)*np.sin(.05*l)
    gather+=.74*np.sin(12*a+.041*l)+.71*np.sin(7*a+.12*l+1.46*np.sin(9*a+.02*l))
    gather+=.54*np.sin(20*a+.076*l)+.31*np.sin(.265*l-11*a)
    gather+=.43*np.sin(.292*l+11*a+.39*load)
    d=msk*(fold+.86*gather)*(1-.45*inside*bell(l,286,74.))
    d+=(.6+bell(l,28,11.))*.72*np.sin(16*a+.032*l)*ease((l-5)/14.)
    # Short darts running out at the wrist return. Their feed is uneven
    # across the bias and the lower face of the sleeve bears the load.
    for i,b in enumerate((2.60,2.82,3.18,3.58,3.77,4.13,4.38,4.66,4.86,5.26)):
        dx=60*(a-b)+(.18*np.sin(2.2*i)+.063)*(l-28)+.99*np.sin(.116*l+i)
        dx+=relax*1.47*np.sin(1.49*i)-load*.79
        g=bell(l,31+2.2*(i%3),15.+(5*i)%8)*ease((l-8)/11.)
        d+=g*(2.83+.94*np.cos(i*1.18))*(bell(dx,-4.1,4.2)-1.08*bell(dx,.96,3.12)+.57*bell(dx,6.,4.1))
    seam=crown_line(l)
    line=np.minimum(abs(np.sin(a-seam)),1.)*R
    cross=l-return_line(a)
    transverse=ease((7.3-abs(cross))/2.55)
    binding=ease((8.4-line)/3.1)
    # Broad double fold and the narrow pressed edges either side of it.
    d+=1.71*transverse-.92*bell(abs(cross),8.,2.1)
    d+=.66*bell(line,5.9,1.95)*np.sin(.37*l+.27*load)
    # A turned-back hem, two axial fell seams and the overlying band.
    tape=ease((l-8)/1.1)*ease((27-l)/2.)
    d+=1.89*tape-1.12*bell(l,28.7,2.11)+.78*bell(l,9.7,1.32)
    d+=(1.85*binding-.57*bell(line,9,3))*msk
    d-=1.53*bell(l,51+.7*np.cos(4*a),2.2)
    d-=1.21*bell(l,47.2+.54*np.sin(6*a),2.1)
    d+=1.21*bell(l,41+np.cos(3*a),4.23)
    pt=C+r*(R+d)[:,:,None]+s*(S+d)[:,:,None]
    # The sleeve follows a fraction late and settles at throttle down. Let
    # the slack from the wrist go into the forearm, keeping the cuff sealed.
    pt[:,:,0]+=msk*(1.12*relax+2.4*load)
    pt[:,:,1]+=msk*(.89*np.cos(5*a+.1*l)+3.27*relax*np.sin(l*.029)+.75*load)
    pt[:,:,2]+=msk*(-7.41*relax+2.53*load)*(.63+.37*bell(l,113,92))
    return pt,l,a,binding+.81*transverse,tape


def sleeve(k,wrist):
    rest,l,a,bind,tape=sleeve_surface(0.,0.)
    cloth=bpy.data.materials['PILOT_G.Beta cloth']
    obj=surface(k,'Sleeve',rest,cloth,wrist,caps=True)
    scalar(obj,'Along',l+0*a)
    scalar(obj,'Across',65*a+0*l)
    scalar(obj,'Binding',.45*bind+.40*tape+.22*bell(l,50,4))
    underside=.5+.5*np.sin(a+.55)
    shade=.116+.22*crevice(rest,5)+(.084+.16*underside)*bell(l,29,21)
    shade+=.114*underside*ease((148-l)/95)
    for x,y,r in [(42,3.62,4.8),(49,3.68,2.7),(103,4.23,7.4),(137,3.28,6.35)]:
        shade+=.19*bell(l,x,r)*bell(63*(a-y),.13*(l-x),.78*r)
    scalar(obj,'Handling',shade)
    clothes=sleeve_surface(1,0)[0]
    shape(obj,'Reel pull',clothes,[(f+2,v) for f,v in TENSION])
    shape(obj,'Weight',sleeve_surface(0,1)[0],[(f+2,v) for f,v in RELAX])
    # The wrist is carried on the common pivot, the elbow stays on its
    # support. Inverse angular travel is distributed along the forearm.
    weight=ease((l-8)/288.)[:,:,None]
    for j,name in enumerate(('Pitch','Roll','Yaw')):
        delta=np.cross(rest+WR,np.eye(3)[j]*radians(5))
        shape(obj,name,rest+weight*delta,[(row[0],row[1+j]/5) for row in FLY])
    sleeve_seams(k,wrist,rest,l)
    turned_edges(k,wrist,rest,l)


def turned_edges(k,wrist,rest,l):
    # Each narrow double fold disappears into the garment down both sides.
    # Sample the sleeve itself in all five deformations. The scale of the
    # rolled-over edges lets the seam read even in shallow focus.
    folded=k.mat('Folded cotton','C1B6A0',.025,.626,noise=780,bump=.000102)
    lower=k.mat('Shadow thread','968971',.018,.63,noise=590,bump=.000092)
    src=bpy.data.objects['PILOT_G.Sleeve'].data.shape_keys
    shapes=[('Draw',[(f+2,v) for f,v in TENSION]),('Settle',[(f+2,v) for f,v in RELAX])]
    shapes+=[(name,[(r[0],r[j+1]/5) for r in FLY]) for j,name in enumerate(('Pitch','Roll','Yaw'))]
    # Two turned edges at each of the sleeve and return seams.
    for around in (False,True):
        for sign in (-1,1):
            T=np.linspace(0,1,131)[:,None]
            zig=.28*np.sin(147*T+sign)+.12*np.sin(41*T)
            d=np.array([-1.94,-1.18,-.77,-.12,.55,1.01,1.22,1.82,2.34])[None,:]
            coord=sign*(6.18+d+zig)
            if around:
                a=2.09+T*3.41+0*d
                y=return_line(a)+coord
            else:
                y=12+T*210+0*d
                a=crown_line(y)+coord/(61+T*14)
            i=np.interp(y,l.ravel(),np.arange(len(l)))
            j=a/tau*SLEEVE_GRID[1]
            I,J=i.astype(int),j.astype(int)
            s=(i-I)[...,None]
            t=(j-J)[...,None]
            D=np.array([-.72,-.17,.45,1.06,.89,.36,.06,.025,-.72])[None,:]
            D=(D+.95)*ease(T/.066)*ease((1-T)/.053)-.95
            D+=.19*np.sin(118*T+1.18*d)*np.cos(29*T)
            if not around:
                D-=2.1*ease((10.-abs(y-return_line(a)))/3.26)
            def strip(pts):
                p,q,r,v=pts[I,J],pts[I,J+1],pts[I+1,J],pts[I+1,J+1]
                n=unit(np.cross((q-p)*(1-s)+(v-r)*s,(r-p)*(1-t)+(v-q)*t))
                return (p*(1-t)+q*t)*(1-s)+(r*(1-t)+v*t)*s+D[...,None]*n
            item=surface(k,'Bias return',strip(rest),folded,wrist,closed=False,
                        flip=(sign<0) != around)
            item.data.materials.append(lower)
            for poly in item.data.polygons:
                if poly.index%8 in (5,6):
                    poly.material_index=1
            for index,(key,keys) in enumerate(shapes):
                coords=np.empty(rest.size,dtype='f')
                src.key_blocks[index+1].data.foreach_get('co',coords)
                shape(item,key,strip(coords.reshape(rest.shape)*1000),keys)


def sleeve_seams(k,wrist,rest,l):
    """Two runs of topstitch over the lengthwise seam, finished around
    the return. They stay attached even when the elbow counters the stick."""
    rng=np.random.default_rng(SEED+1)
    U,V=[],[]
    for offset in SLEEVE_SEAMS:
        t=np.arange(15,211,2.83)[:,None]+np.linspace(-1.24,1.16,4)
        t=t+rng.uniform(-.16,.16,(len(t),1))
        a=crown_line(t)+offset+.0037*np.sin(t*1.1+offset*13)+rng.normal(0,.0025,(len(t),1))
        U.append(t)
        V.append(a)
    for edge in (-3.74,3.39):
        a=np.linspace(2.16,5.47,82)[:,None]+np.linspace(-.017,.017,4)
        t=return_line(a)+edge+.24*np.sin(21*a)+rng.normal(0,.18,(len(a),1))
        U.append(t)
        V.append(a)
    for center in (12.8,23.2):
        a=np.linspace(2.12,5.38,65)[:,None]+np.linspace(-.021,.021,4)
        t=center+.39*np.cos(7*a)+.16*np.cos(23*a)+rng.normal(0,.1,(len(a),1))
        U.append(t)
        V.append(a)
    # On the upper side a few clipped thread tails spring a little loose.
    for x in (25.,61.35,95.8,112.,144.,153.,178.):
        t=x+np.linspace(-.8,rng.uniform(2.8,5.3),4)[None,:]
        a=crown_line(t)+rng.choice(SLEEVE_SEAMS)+np.array([[.001,.01,.017,.034]])*rng.uniform(-1,1)
        U.append(t)
        V.append(a)
    U,V=np.concatenate(U),np.concatenate(V)
    i=np.interp(U,l.ravel(),np.arange(len(l)))
    j=V/(2*pi)*SLEEVE_GRID[1]
    I,J=i.astype(int),j.astype(int)
    s=(i-I)[...,None]
    t=(j-J)[...,None]
    def sewn(pts):
        p=pts[I,J]
        q=pts[I,J+1]
        r=pts[I+1,J]
        v=pts[I+1,J+1]
        normal=unit(np.cross(q-p,r-p))
        c=(p*(1-t)+q*t)*(1-s)+(r*(1-t)+v*t)*s
        off=np.tile([-.22,.23,.225,-.19],(len(U),1))
        off[-7:]=[-.1,.44,1.02,1.43]
        c+=normal*off[:,:,None]
        length=unit(np.gradient(c,axis=1))
        B=unit(np.cross(length,normal))
        a=tau*np.arange(4)/4
        return (c[:,:,None,:]+.286*B[:,:,None,:]*np.sin(a)[:,None]+
                .19*normal[:,:,None,:]*np.cos(a)[:,None])
    faces=np.asarray(quads(4,4))[None,:,:]+np.arange(len(U))[:,None,None]*16
    thread=k.mat('Braid cotton','A59E8B',.02,.71)
    obj=k.mesh('Fell stitching',(.001*sewn(rest)).reshape(-1,3).tolist(),faces.reshape(-1,4).tolist(),thread,wrist,smooth=True)
    # Transport the tacks on the same triangles through all five poses.
    src=bpy.data.objects['PILOT_G.Sleeve'].data.shape_keys
    for index,(name,keys) in enumerate([('Draw',[(f+2,v) for f,v in TENSION]),
                       ('Settle',[(f+2,v) for f,v in RELAX])]+[(name,[(r[0],r[j+1]/5)
                       for r in FLY]) for j,name in enumerate(('Pitch','Roll','Yaw'))]):
        coords=np.empty(rest.size,dtype='f')
        src.key_blocks[index+1].data.foreach_get('co',coords)
        shape(obj,name,sewn(coords.reshape(rest.shape)*1000),keys)


# Recut the moulding as one piece, with its scallops in the same skin. z,
# half breadth, fore radius, aft radius. Last rows are the rolled crown.
MOLD=[(18,29,31,31),(20,34,37,36),(22,35,38,37),(24,35,38,37),
      (25,34.4,37.4,36.4),(25.38,33.55,36.55,35.55),(26,34,37,36),
      (28.4,31,34,33),(32,26.7,30,30),(38,23.5,26,26),
      (48,21.6,23.6,23.2),(62,20.8,22,22),(78,20.3,21,21.6),
      (102,20,20.4,21),(128,19.8,20.25,21),(147,19.4,21,20),
      (154,19.5,23,19),(159,20,32,18.9),(163,21,38.7,19.2),
      (171,22.7,41.3,20.2),(176,23.5,41.1,23.5),(178.5,23.5,40.5,24.4),
      (180,23.25,39.6,24.3),(182,22.15,37.7,23.2),(184,20.2,34.5,21),
      (186,16.7,30,16.8),(187.7,11,24,10.5),(188.5,6,18,4),
      (188.75,2.8,14,-.8),(188.83,.43,10.7,-5.8)]


def grip(k,pivot):
    ob=bpy.data.objects['PILOT_C.Grip']
    parts=list(pivot.children)
    discard(*(o for o in parts if '.Rest' in o.name or '.Head' in o.name))
    ob.location=(0,0,0)
    # Oversample the four seats, and the shoulder that breaks under the thumb.
    u=np.r_[np.linspace(0,11,28,endpoint=False),np.linspace(11,16,90,endpoint=False),
            np.linspace(16,len(MOLD)-1,54)]
    z,w,fore,aft=[s[:,None] for s in sample(MOLD,u).T]
    a=np.arange(MOLD_N)[None,:]*tau/MOLD_N
    # Interpolate from elliptical at the waist into a soft rectangular head.
    p=2+1.12*ease((z-151)/25)*(1-ease((z-180)/9))
    h=(abs(np.cos(a))**p+abs(np.sin(a))**p)**(-1/p)
    x=w*h*np.cos(a)
    y=(aft-fore)/2+(aft+fore)/2*h*np.sin(a)
    rests=sum(bell(z,z0+2*np.cos(a+.63),4.4) for z0 in RESTS)
    ridge=3.8*rests*np.exp(3.5*(np.cos(a+2.25)-1))
    x+=ridge*np.cos(a)
    y+=ridge*np.sin(a)
    # A short crescent where the index comes away from the leading edge.
    # Negative x is the dorsal side. The parting line is dressed flat at
    # the leading edge and through most of the polished thumb landing.
    mold_line=bell(z,179.7+.19*np.cos(3*a+.51),.69)*(.56+.42*np.sin(a+.4))
    x+=.305*np.cos(a)*mold_line
    y+=.305*np.sin(a)*mold_line
    cres=bell(z,177+.2*(y+26)+.066*(y+26)**2,.72)*bell(y,-26,4.1)*ease(-x/5)
    x+=.71*cres
    # Yellowing in the crook and beneath the two polished lands. The
    # crescent is on the trigger side, not across the moving button.
    stain=bell(x,-19.,8.)*(.83*bell(y,2.,12.)*bell(z,183.,7.)
                          +.61*bell(y,-24.,9.)*bell(z,178.,5.))
    stain+=.43*bell(z,34.,8.)*bell(a,2.49,.83)
    z=z+.8*np.sin(a+.5)*ease((z-149)/32)*ease((188.6-z)/8)
    pts=np.stack((x,y,z),axis=2)
    faces=quads(*pts.shape[:2],caps=True)
    refit(ob,pts,faces)
    seat_top=bell(z,183.3,3.5)*(.78+.22*np.cos(a*3.))
    seat_flank=bell(z,167.3,12)*np.exp(2.7*(np.cos(a+3)-1))
    scalar(ob,'Buff',np.maximum(seat_top,np.maximum(.86*seat_flank,ridge*.22)))
    scalar(ob,'Chip',cres)
    scalar(ob,'Transfer',stain)
    scalar(ob,'Join',mold_line)
    from region_pilot_finish import ivory
    ivory(ob.active_material)
    # Narrow transfer scratches run back along the cream shoulder. Find
    # exact points on the faceted shoulder even where it curves vertically.
    tool=BVHTree.FromPolygons(pts.reshape(-1,3).tolist(),faces)
    rng=np.random.default_rng(SEED+28)
    rub=k.mat('Dry transfer','B59E77',.045,.5)
    scratch=k.mat('Ivory scuff','DDCAA7',.073,.34)
    for j,(y0,h,len_mm) in enumerate([(-19.5,181.,9.1),(-19.2,180.,4.2),(-17.,180.3,4.9),
                      (-25.,176.,5.7),(-9.,174.,7.5),(-8.,174.5,4.4),(-1.,175.,1.9),
                      (1.,182.,6.6),(1.7,183.,5.1),(6.,181.8,4.3)]):
        rows=[]
        gradient=rng.uniform(-.164,.039)
        for t in np.linspace(0,1,21):
            y0t=y0+t*len_mm
            z0=h+t*gradient*len_mm+.24*sin(2.97*t)+.036*sin(16*t)
            w=(.005+.079*sin(pi*t)**.69)*rng.uniform(.32,1.23)
            edge=[]
            for side in (-w,w):
                q,n,_,_=tool.ray_cast(Vector((-40,y0t,z0+side)),Vector((1,0,0)))
                if q is not None:
                    edge.append(tuple(q+n*.035))
            if len(edge)==2:
                rows.append(edge)
        if len(rows)>2:
            surface(k,'Scuff',np.array(rows),rub if j in (0,1,4,7,9) else scratch,pivot,closed=False)
    # Original trigger in its own recessed socket, away from the index.
    trig=bpy.data.objects['PILOT_C.Trigger']
    trig.location=m((0,-44,172.75))
    trig.scale=(.87,.87,.8)
    k._bevel(trig,.0016).modifiers[-1].segments=5
    steel=k.mat('Socket','817E71',.68,.296,noise=327,bump=.000012)
    black=k.mat('Shadow','211F1D',.05,.54)
    k.cyl('Grip.Spring cup',m((0,-40.44,172.75)),.0096,.0034,steel,pivot,(pi/2,0,0),n=56,bevel=.00042)
    k.cyl('Grip.Return',m((0,-42.05,172.75)),.00855,.0008,black,pivot,(pi/2,0,0),n=56,bevel=.00021)
    for a in (2.76,5.90):
        cen=Vector((23*cos(a),24*sin(a),42))
        axis=Vector((cos(a),sin(a),.18))
        k.rod('Grip.Recess',m(cen-2*axis),m(cen+.5*axis),.0021,black,pivot,n=32)
        k.rod('Grip.Driver',m(cen),m(cen+.65*axis),.00168,steel,pivot,n=24)
        k.box('Grip.Slot',m(cen+.65*axis),m((.15,2.37,.44)),black,pivot,(a-.89,-.16,a),.00006)
    return tool

# In ACA coordinates, not wrist coordinates, so clearance is unambiguous.
# The first and second interphalangeal joints are stations 3 and 5.
PATHS = (
 [(-49,44,165),(-44,31,163),(-37.4,16,161),(-32.4,-3,157.1),
  (-25.8,-19.2,153.2),(-13.4,-31.1,150.8),(.6,-33.2,150.1),(13.8,-29.8,149.85),(23.4,-20.4,150.7)],
 [(-52,45,140),(-45,30,138),(-37.3,15,135.3),(-32.3,-6,132),
  (-23.6,-20.5,128.7),(-10.5,-30.5,126), (4.5,-31.6,125.5),(17.2,-25.4,126),(25.7,-14.1,127.5)],
 [(-52,42,114),(-44.5,28,112.6),(-36.9,12.6,111),(-31.9,-5.4,107.4),
  (-23.4,-20.7,104.4),(-11.2,-30.7,102.4),(3.8,-31.2,101.7),(16,-26.8,101.8),(24,-16.9,102.3)],
 [(-50,40,91),(-43,27.6,90),(-36.6,14.7,88),(-31.8,.1,84.4),
  (-26.5,-15.5,82.1),(-17.2,-25.2,80.),(-4,-30,78.3),(7,-29.56,78),(16.3,-24.5,77.6)])
RADII = (12.25,12.5,12.1,10.78)


def digit(j,pressure):
    """Distal pad taper, separate raised rolls over both joints and folded
    inside radii. Longitudinal millimetres drive fine moulded corrugations."""
    path=PATHS[j]
    r0=RADII[j]
    C,r,s,R,S,l,a=loft([(*v,r0,r0) for v in path],FINGER_GRID[0],(0,0,1),FINGER_GRID[1])
    end=l[-1]-l
    t=l/l[-1]
    u,v=l[(53,57,54,50)[j],0],l[(89,94,88,86)[j],0]
    # Raised edges of the pressed glove stop at the palm side of each roll.
    dose=np.maximum(np.sin(a),0.)
    pad=np.maximum(-np.sin(a),0.)
    k=pressure
    first=l-u-.82*np.cos(a)+.26*j+.55*k
    second=l-v-.57*np.cos(a)+.3*j+.26*k
    roll=((4.5,5.38,4.61,3.65)[j]*np.exp(-(first/(4.6,5.4,4.86,4.1)[j])**4)
          + (3.31,3.87,3.39,3.06)[j]*np.exp(-((second-.2)/4.03)**4))
    trough=(.66*bell(first,6.9,1.3)+.87*bell(first,-6,1.7)+.62*bell(second,-5.6,1.1))
    joint=(roll*(1-.16*k)-trough)*(.12+.88*dose**.69)
    # Shorter inner folds bunch just behind a joint when the grip loads.
    dent=(.48+.64*k)*pad**1.45*(bell(first,-2.2,1.3)+bell(second,-1.4,1.2))
    dens=1.09+.094*bell(l,14.,16)-.155*ease((t-.18)/.55)
    cap=(1-np.clip(1-end/(r0*.92),0,.9995)**2.19)**.49
    width=R*dens*(1-.16*pad**3)*cap
    # Parting line. It barely breaks the silhouette at full scale.
    seam=.57*bell(np.sin(a-.18+.055*np.sin(.086*l)),0,.097)*ease(end/5)
    # Two small lips seat each moulded knuckle in the ribbed shaft.
    # They sit proud on the back only, separating under extension.
    seam+=dose**.72*(.87*bell(first,-5.04,.98)+.61*bell(first,5.46,.9)
                     +.58*bell(second,-4.47,.92)+.57*bell(second,4.58,.91))
    # Compression wrinkles across the outside of the first phalanx.
    line=first+11.+2.6*np.cos(a+.59*j)+1.73*k
    seam+=(.62+.35*k)*dose*(bell(line,-1.81,1.62)-bell(line,.12,1.37))
    out=joint-dent+seam+.29*np.sin(3*a+l*.19)*np.sin(2*a-l*.32)*cap
    ywidth=(S*dens+.18-.51*k)*cap+out
    zwidth=(width+.36*k*cap+out*.45)*(1.-.067*ease((l-6)/25))
    C=C.copy()
    C[:,:,0]+=(1.45-.12*j)*k*bell(t,.22,.18)
    C[:,:,2]-=k*(1.48-.3*j)*bell(t,.26,.27)
    C[:,:,1]+=k*.75*ease(t/.48)
    # Unequal draw on the ring and little fingers as they wrap beneath
    # the middle phalanx. Keep the first joint clear of the button.
    C[:,:,2]+=((-.38,-.54,.14,1.38)[j]+(.03,-.18,.19,.98)[j]*k)*ease((t-.58)/.31)
    if j==0:
        # Curl the proximal joint into the undercut as the ACA loads.
        # Keep the tip independent of this squeeze, below the trigger.
        C[:,:,0]+=(1.56+1.53*k)*bell(t,.252,.132)
        C[:,:,2]+=(1.54+1.17*k)*bell(t,.309,.119)
    # The dorsal arc stands out most on the second joint of the middle
    # finger. Taper this extra volume away from the underside and seats.
    ywidth+=dose*((.26,1.74,.05,-1.3)[j]-1.28*k)*bell(first,-3.,11)
    zwidth-=dose**1.3*bell(first,-1,18)*(.61,.18,.66,.83)[j]
    C[:,:,2]+=(.22,.4,-.22,-.98)[j]*bell(l-u,.4,15)
    pts=C+r*zwidth[:,:,None]+s*ywidth[:,:,None]
    phase=(l+.46*np.sin(a)*np.sin(l*.066)+.08*np.cos(a*3+l*.3))
    rib=ease(end/16.)*(1-.88*ease(roll/2.7))*(1-.7*pad)
    rub=dose*(bell(first,-.9,7)*(.72,.88,.6,.82)[j]+.43*bell(second,2.,7))
    rub+=.56*ease((24-end)/8.)
    return pts,phase,rib,rub


def thumb(pressure):
    """A broad thenar root to an opposed tip, crossing the aft shoulder."""
    ctl=[(-37,80,146,17,18),(-28,67,154,22,23),(-16,55,166,21,20.7),
         (-5,46,177,17.7,18.3),(6,39,187,15.4,15.1),
         (13,31,194.7,15.3,14.7),(16.3,20,197.5,14,13.7),
         (16.1,10,197.1,13.5,13.2),(15.3,4.4,196,12.4,12.1),
         (14.3,-1,194.65,9.5,9.7),(13.4,-3.8,194,6.6,6.8),(13,-5.8,193,.4,.5)]
    C,r,s,R,S,l,a=loft(ctl,THUMB_GRID[0],(1,0,0),THUMB_GRID[1])
    # Transport the cutting plane smoothly through the base of the joint.
    # A short rolling average removes tangent kinks near the turned tip.
    for i in range(5):
        d=np.pad(C,((4,4),(0,0),(0,0)),mode='edge')
        C[2:-2]=sum(d[j+2:j+2+len(C)-4] for j in range(9))/9.
    L=C[:,0,:]
    g=unit(np.gradient(L,axis=0))
    for i in range(5):
        d=np.pad(g,((6,6),(0,0)),mode='edge')
        g=unit(sum(d[j:j+len(g)] for j in range(13))/13.)
    g[109:]=g[109]
    V=unit(np.cross(g,(1,0,0)))
    U=unit(np.cross(V,g))
    r=U[:,None,:]*np.cos(a)[:,:,None]
    s=V[:,None,:]*np.sin(a)[:,:,None]
    t=l/l[-1]
    # Rotate the normal toward the high point of the curved phalanx.
    k=pressure
    crown=np.maximum(0.,np.sin(a))
    d=l-l[66]+1.16*np.cos(a-.7)-1.13*k
    rim=(3.22*np.exp(-(d/5.44)**4)-.71*bell(d,-7,1.45)-.95*bell(d,6.8,1.56))
    end=l[-1]-l
    rise=(.08+.92*crown)*rim
    fold=(.68+.78*k)*bell(d,-17+3.67*np.cos(a+2.),2.0)*np.maximum(-np.cos(a),0.)
    # With the distal pad seated, the slack at its base goes diagonally
    # into the web. A crease opens on the opposite side of the same joint.
    u=d+36.7+5.45*np.cos(1.0*a+1.27)+1.01*np.sin(4*a+.5)-2.15*k
    cr=(.5+.43*k)*(.29+.71*crown)
    relief=cr*(.8*bell(u,-5,3.33)-1.39*bell(u,-.8,2.17)+1.28*bell(u,3.,2.39)-.61*bell(u,5.5,1.43))
    relief+=.64*np.cos(a*2+1.15+1.3*t)*bell(u,9.,18)
    relief+=.31*bell(d,0,14)*np.sin(a*5+.11*l)
    # The base of the joint folds towards the side seam under compression.
    tuck=d+14.6-6.25*np.sin(a+.52)+1.65*k
    relief+=(.24+.68*k)*bell(a,2.52,.77)*(
        .7*bell(tuck,-3.34,2.16)-bell(tuck,.4,1.63)+.63*bell(tuck,2.82,1.8))
    # Opposing shear and a shallow double fold on the outside of the IP.
    skew=d+12.5-4.1*np.cos(a+1.)-2.52*k
    relief+=(.35+.66*k)*bell(a,2.27,.91)*(
        1.56*bell(skew,-3.9,2.77)-1.23*bell(skew,.3,1.68)+.72*bell(skew,3.,1.52))
    relief+=crown*(.78*bell(d,-5.7,.87)+.67*bell(d,5.7,.86))
    relief+=.64*bell(a,2.89,.77)*bell(d,1,8)*np.cos(.43*d-.65*a)
    # Broaden the saddle at the palm. Draw one side of the rubber flat,
    # leaving a free diagonal crease and a slight waist below the joint.
    heel=bell(d,-31.,13)
    relief+=bell(a,2.24,1.31)*(3.35*heel-1.34*bell(d,-12.,6.74))
    across=d+25.8+5.33*np.sin(2*a-.65)+2.84*k
    relief+=bell(a,1.87,1.27)*(.58+.43*k)*(
        .8*bell(across,-3.6,2.63)-1.15*bell(across,0.,2.04)+.97*bell(across,3.24,2.31))
    relief+=crown**.62*(.82*bell(d,-.8,4.3)-1.04*bell(d,9.21,1.98))
    width=R+rise-fold+.54*k*bell(t,.82,.24)+relief
    height=S+rise-.86*fold+relief
    C=C.copy()
    C[:,:,2]-=k*1.52*ease((t-.55)/.31)
    C[:,:,0]-=k*2.46*ease((t-.46)/.41)
    C[:,:,1]-=k*1.75*ease((t-.40)/.44)
    C[:,:,0]-=1.33*k*bell(t,.44,.18)
    # Roll the distal knuckle over the top of the moulding as it loads.
    # fit_to_grip seats both poses using the true rounded shoulder.
    C[:,:,1]-=(1.26+1.42*k)*bell(t,.92,.18)
    C[:,:,2]-=(.64+1.34*k)*bell(t,.91,.16)
    C[:,:,2]+=.93*bell(t,.605,.096)
    seam=.5*bell(np.sin(a+.18+.15*np.sin(l*.03)),0,.106)*ease(end/5)
    pts=C+r*(width+seam)[:,:,None]+s*(height+seam)[:,:,None]
    phase=l+.69*np.cos(a)*np.sin(l*.085)+.53*np.sin(.28*l+.12)*crown+.64*relief
    rib=ease(t/.37)*ease(end/17.)*(1-.86*ease(rim/2.3))*(.5+.5*crown)
    rib*=1.-.54*bell(across,-.71,4.33)*bell(a,1.8,1.09)
    rub=bell(d,3.8,14)*bell(np.cos(a),-.25,.74)*crown
    rub+=.32*bell(across,-.71,3.75)*bell(a,1.89,1.15)
    return pts,phase,rib,rub


def fingers(k,surface,patterns):
    # Retain the shared named finger pivots, material and location. Both
    # poses are independently fitted to the same pressure surface.
    from region_pilot_finish import gum
    gum(bpy.data.materials['PILOT_G.Ribbed rubber'])
    gum(bpy.data.materials['PILOT_G.Hand bladder'])
    for j,name in enumerate((*DIGITS,'Thumb')):
        part=bpy.data.objects['PILOT_G.'+name]
        o=next(i for i in part.children if i.type=='MESH')
        discard(*(i for i in part.children if i!=o))
        offset=WR+np.array(part.location)*1000
        fn=thumb if name=='Thumb' else lambda p:digit(j,p)
        p,phase,rib,rub=fn(0)
        closed=fn(1)[0]
        if name=='Thumb':
            p,fade=blend_heel(p,patterns[0])
            closed,_=blend_heel(closed,patterns[1])
            rib*=fade
        pts=fit_to_grip(surface,p,name)
        refit(o,pts-offset,quads(*pts.shape[:2],caps=True))
        scalar(o,'Arc',phase)
        scalar(o,'Corrugation',rib)
        scalar(o,'Wear',rub)
        # Soft chalking of the dipped rubber where the ridges turn in.
        a=np.arange(pts.shape[1])[None,:]*tau/pts.shape[1]
        joint=66 if j==4 else (53,57,54,50)[j]
        d=phase-phase[joint]
        groove=bell(abs(d),7.4 if j==4 else 6.51,1.68)*np.maximum(np.sin(a-.32),0.)
        if j!=4:
            groove+=.76*bell(abs(phase-phase[(89,94,88,86)[j]]),5.5,1.72)*np.maximum(np.sin(a),0.)
        scalar(o,'Return',groove)
        scalar(o,'Stretch',np.maximum(np.sin(a),0.)*ease(phase/25.))

        loaded=fit_to_grip(surface,closed,name+' closed')
        shape(o,'Compression',loaded-offset,[(f+PADS_PHASE[j],v) for f,v in TENSION])

        if name=='Thumb':
            web_finish(k,part,pts-offset,loaded-offset)
        elif j>0:
            # Move the visible backs of the curled fingers by 1 to 2.5 mm.
            # The seated side remains completely fixed. Load from middle
            # to little finger at the thrust change and before ATT HOLD.
            q=pts.copy()
            draw=bell(d,1,14)*np.maximum(0.,np.sin(a))**1.4
            q[:,:,0]+=draw*(.66,1.13,1.76,2.21)[j]
            q[:,:,1]-=draw*.88
            q[:,:,2]+=draw*(.45,-.59,.46,1.28)[j]
            keys=[(46,0),(53,.41),(60,-.16),(67,.06),(73,1),(78,.22),(90,0),
                  (372,0),(381,.26),(387,.94),(395,.28),(402,.43),(416,.12),
                  (425,.48),(436,.22),(448,0)]
            shape(o,'Gather',q-offset,[(f+j-2,v) for f,v in keys])


def web_finish(k,part,at_rest,loaded):
    """Doubled edge of the rubberised thumb web, pressed into a matching
    groove on the side facing the index. The seam thins out on the roll."""
    mat=k.mat('Dipped web','242728',.02,.36,noise=425,bump=.000165)
    bar=k.mat('Dipped stitch','424545',.035,.39,noise=927,bump=.000085)
    keys=[(f-1,v) for f,v in TENSION]
    def point(pts,I,V,D):
        # Evaluate between rows and around the moving thumb.
        I,V=np.broadcast_arrays(I,V)
        J=18.45+.023*(I-26)-1.54*np.cos(I*.058)+V/2.68+.062*np.sin(.57*I)
        i=I.astype(int)
        j=J.astype(int)
        A=(I-i)[...,None]
        B=(J-j)[...,None]
        p=(1-B)*pts[i,j]+B*pts[i,j+1]
        q=(1-B)*pts[i+1,j]+B*pts[i+1,j+1]
        n=unit(np.cross(pts[i,j+1]-pts[i,j],q-p))
        return (1-A)*p+A*q+np.asarray(D)[...,None]*n
    def edging(p):
        I=np.linspace(15.1,62.6,77)[:,None]
        V=np.linspace(-1.85,1.84,13)[None,:]
        h=ease((I-16)/5)*ease((61.3-I)/9)
        profile=(.39+.51*bell(abs(V),1.06,.53)+.155*np.sin(2.9*I+.4*V))
        D=-.32+profile*h-.66*ease((abs(V)-1.12)/.65)
        return point(p,I,V,D)
    o=surface(k,'Thumb welt',edging(at_rest),mat,part,closed=False)
    shape(o,'Drawn selvage',edging(loaded),keys)
    # Thread is encapsulated too. Only the crowns come through.
    def tacks(p):
        T=np.linspace(-1,1,6)[None,:,None]
        I=np.arange(24.,55.,1.61)[:,None,None]+.37*T
        a=np.arange(5)[None,None,:]*tau/5
        return point(p,I+np.sin(a)*.16,T*1.03,.27+.22*np.cos(a)+.15*bell(T,0,.62))
    pts=tacks(at_rest)
    faces=(np.asarray(quads(6,5))[None,:,:]+30*np.arange(len(pts))[:,None,None]).reshape(-1,4)
    o=k.mesh('Thumb lacing',(pts*.001).reshape(-1,3).tolist(),faces.tolist(),bar,part,smooth=True)
    shape(o,'Lacing',tacks(loaded),keys)

# Dorsal glove. Cross section stations run from the cuff to the four
# integral gussets. The palm narrows and flattens into the finger roots.
PALM=[(108,-42,129,40,48,1.), (93,-42,129,43.7,51,.97),
      (79,-43,129,42.2,53,.98), (65,-44,129,37.7,53.3,.95),
      (58,-44.5,129,34.2,53,.91), (49,-44,129.2,30.5,51.2,.87),
      (40,-43.6,129,27,50,.78), (33,-43,128,21.9,49,.72),
      (26,-42.5,127,15,47.8,.66), (19,-40,126,10.8,45.3,.58),
      (12,-38,125,7.8,43.6,.53), (8,-37,124,4,40,.5)]
STRAP_ANGLE=2.26


def palm_at(y,a,k):
    y,a=np.broadcast_arrays(y,a)
    _,x0,z0,rx,rz,exponent=np.moveaxis(sample(PALM,np.interp(-y,[-r[0] for r in PALM],np.arange(len(PALM)))), -1,0)
    c,s=np.cos(a),np.sin(a)
    x=np.sign(c)*abs(c)**exponent
    z=np.sign(s)*abs(s)**exponent
    back=np.clip(-c,0,1)
    # Material drawn into the belt line, larger oblique folds behind it.
    u=bell(y,72,14)
    h=3*a+.31*y+.75*np.sin(y*.081-a)-.7*k
    wrinkle=u*((1.6-.55*k)*np.sin(h)+.63*np.cos(2*h+.7)+.52*np.sin(8*a-.26*y))
    wrinkle+=u*(1.25*np.sin(6*a+1.6)+.78*np.cos(10*a+.08*y))
    wrinkle-=bell(y,49+1.22*np.cos(a+1),7.)*(1.2+.51*k)
    z=rz*z+z0
    # The dorsal sides of the four metacarpal heads stand out together
    # under pressure, with soft furrows in between.
    valley=sum(bell(z,level+(y-20)*.14,4.3) for level in (99.3,123.,148.6))
    wrinkle-=(5.7+1.54*k)*valley*bell(y,25,12.5)*back
    wrinkle+=bell(y,29,11)*k*(1.24-.3*np.cos(11*a))
    x=x0+(rx+wrinkle)*x
    z+=wrinkle*s+(.95-.63*k)*np.cos(2.7*a+.1*y)*u
    z-=k*ease((48-y)/21)*(.75+.68*s)
    x+=k*ease((44-y)/20)*1.12
    return np.stack((x,y,z),axis=-1)


def blend_heel(pts,other):
    """Round the two shells into a single padded shoulder. Use distance
    to the original opposite skin in each pose. Stop before either the
    belt or the loaded pad. Taper the rib embossing into this shoulder."""
    bvh=BVHTree.FromPolygons(other.reshape(-1,3).tolist(),quads(*other.shape[:2]))
    mask=ease((pts[:,:,1]-52)/10)*ease((pts[:,:,2]-151)/13)
    out=pts.copy()
    fade=np.ones(pts.shape[:2])
    n=unit(np.cross(np.roll(pts,-1,axis=1)-np.roll(pts,1,axis=1),
                    np.gradient(pts,axis=0)))
    width=6.5
    for i,j in zip(*np.where(mask>0)):
        p=Vector(pts[i,j])
        q,axis,_,dist=bvh.find_nearest(p,width*1.4)
        if q is None:
            continue
        d=(p-q).dot(axis)/width
        if d>=1.0:
            continue
        fade[i,j]-=mask[i,j]*(1.-max(d,0.))**1.38
        if d<-.57:
            continue
        amt=max(0.,1.-d)**2*.25*width
        if d<0:
            amt*=max(0.,1.+d/.57)**2*(1.-2.*d/.57)
        out[i,j]+=amt*mask[i,j]*n[i,j]
    return out,fade


def palm_patterns():
    """Undeformed and loaded palm skins used to shape the thumb joint."""
    ys=np.linspace(PALM[0][0],PALM[-1][0],PALM_GRID[0])[:,None]
    a=tau*np.arange(PALM_GRID[1])[None,:]/PALM_GRID[1]
    return [palm_at(ys,a,load) for load in (0.,1.)]


def thenar(surface,k):
    # Skin from the heel of the palm up into the crook of the thumb.
    # This area stretches into a broad V when meeting the index pad.
    path=[(-36,87,133,20,26),(-27,70,136,23.5,33),
          (-24,57,139,24,35),(-21,47,138,24,36),
          (-19,34,137,25,35),(-18,25,134,23,35),
          (-19,19.5,133,20,33),(-22,16.3,130,15,30),(-25,12,125,7,17)]
    cx,cy,cz,w,h=[r[:,None] for r in sample(path,np.linspace(0,len(path)-1,48)).T]
    a=np.linspace(0,tau,52,endpoint=False)[None,:]
    take=np.sin(a)*bell(cy,51,20)
    d=(1.4+k*.7)*np.sin(cy*.39+3.1*np.sin(a))*take
    pts=np.stack((cx+(w+d)*np.cos(a),cy+d*.12-k*take,
                  cz+(h+d)*np.sin(a)-k*take),axis=2)
    return fit_to_grip(surface,pts,'V')


def palm(k,wrist,contact,patterns):
    obj=bpy.data.objects['PILOT_G.Palm']
    p=blend_heel(patterns[0],thumb(0)[0])[0]-WR
    refit(obj,p,quads(*p.shape[:2],caps=True))
    shape(obj,'Knuckles',blend_heel(patterns[1],thumb(1)[0])[0]-WR,TENSION)
    gusset=surface(k,'Thumb web',thenar(contact,0)-WR,obj.active_material,wrist,caps=True)
    shape(gusset,'Web take',thenar(contact,1)-WR,TENSION)
    finger_webs(k,wrist,obj.active_material)


def finger_webs(k,wrist,mat):
    # Rubber-coated seams on the back of the narrow knuckle webs, as on
    # the flown insert. Cupped where the first joint comes into tension.
    for j,level in enumerate(GUSSET_HEIGHTS):
        def seam(load):
            y=np.linspace(40,-4.+2.2*j,34)[:,None]
            a=np.arange(14)[None,:]*tau/14
            z=level+(y-20)*(.118 if j else .143)-load*(1.28-.35*j)
            x=np.interp(-y,[-44,-36,-31,-24,-17,-6,-2],[-64,-61,-56,-51,-46,-40.3,-38.7])
            x+=np.sin((y+4*j)*.7)*.42
            u=bell(y,21,17)
            z=z+(1.8+1.15*u)*np.sin(a)+.25*np.sin(.37*y+j)
            dx=(2.64+.9*u)*np.cos(a)-.2*np.cos(y*2) + 2.8*ease((12-y)/14)
            return np.stack((x+dx+1.32*load*ease((44-y)/18),y+0*a,z),axis=2)-WR
        obj=surface(k,'Finger web',seam(0),mat,wrist,caps=True)
        shape(obj,'Cupping',seam(1),TENSION)

        # Encapsulated transverse stitches on the exposed web.
        def tacks(array):
            T=np.linspace(-1.,1.,6)[None,:,None]
            A=np.arange(5)[None,None,:]*tau/5
            i=np.arange(7.,26.,1.54)[:,None,None]+(.27-.07*j)*T+np.cos(A)*.18
            v=7.+.95*T
            ii=i.astype(int)
            jj=v.astype(int)
            u=(i-ii)[...,None]
            w=(v-jj)[...,None]
            p=array[ii,jj]*(1-w)+array[ii,jj+1]*w
            q=array[ii+1,jj]*(1-w)+array[ii+1,jj+1]*w
            N=unit(np.cross(array[ii,jj+1]-array[ii,jj],q-p))
            return p*(1-u)+q*u+N*(.14+.24*np.sin(A)-.25*T*T)[...,None]
        front=tacks(seam(0))
        faces=(np.asarray(quads(6,5))[None,:,:]+30*np.arange(len(front))[:,None,None]).reshape(-1,4)
        tack=k.mesh('Web ties',(front*.001).reshape(-1,3).tolist(),faces.tolist(),
                    bpy.data.materials['PILOT_G.Dipped stitch'],wrist,smooth=True)
        shape(tack,'Cupping',tacks(seam(1)),TENSION)


def belt_at(u,a,k,depth=0):
    # u is in mm across the web, a around it. The strap compresses the
    # dorsal side of the glove. Leave space for the return under the roller.
    y=48.1+u+2.8*np.cos(1.0*a+.39)+1.1*np.sin(2*a)-1.24*k
    pt=palm_at(y,a,k)
    cent=palm_at(y,np.zeros_like(a),k)*.5+palm_at(y,np.pi*np.ones_like(a),k)*.5
    normal=unit(pt-cent)
    web=bell(a,STRAP_ANGLE,1.5)
    w=1.85+.63*web+.28*np.sin(.53*u+np.sin(a)*5)
    w+=.54*bell(abs(u),7.7,.71)
    w+=.38*np.sin(12*a+.4)*bell(u,7,2.3)
    return pt+(w+depth)[...,None]*normal


def bearing(k,wrist,black):
    # The knurled roller axis lies across the band. Build in a tilted
    # local frame so the stamped cheeks sit naturally against the web.
    from mathutils import Matrix
    from region_pilot_finish import knurl
    def posture(load):
        c=belt_at(0,STRAP_ANGLE,load)
        X=unit(belt_at(-7,STRAP_ANGLE,load)-belt_at(7,STRAP_ANGLE,load))
        Z=unit(belt_at(0,STRAP_ANGLE-.16,load)-belt_at(0,STRAP_ANGLE+.16,load))
        Y=unit(np.cross(Z,X))
        Z=unit(np.cross(X,Y))
        return Vector(m(c-WR-Y*2.2)), Matrix(np.stack((X,Y,Z),axis=1)).to_quaternion()
    root=bpy.data.objects['PILOT_G.Buckle']
    old=list(root.children)
    steel=k.mat('Rolled stainless','ADB1AE',.73,.319,noise=335,bump=.000021)
    roller=k.mat('Crosscut','C5C2B7',.65,.34,noise=1490)
    knurl(roller)
    a,q=posture(0)
    b,p=posture(1)
    root.rotation_mode='QUATERNION'
    for f,v in TENSION:
        root.location=a.lerp(b,v)
        root.rotation_quaternion=q.slerp(p,v)
        root.keyframe_insert('location',frame=f+1)
        root.keyframe_insert('rotation_quaternion',frame=f+1)
    base.clock(root)
    # stamped thin sides with folded ends and a moving tongue
    burnish=k.mat('Burnished rim','C8C5B8',.78,.236,noise=727,bump=.000023)
    socket=k.mat('Eyelet','4A4F50',.61,.38,noise=372,bump=.000044)
    for sx in (-9.56,9.56):
        k.box('Keeper side',m((sx,0,.6)),m((1.36,6.04,24.4)),steel,root,(.06,0,0),.00064)
        for z in (-8.52,9.35):
            k.cyl('Flare',m((sx*1.071,-.06*z,z)),.00191,.0004,socket,root,(0,pi/2,0),n=20,bevel=.00013)
            k.cyl('Swage',m((sx*1.083,-.06*z,z)),.00149,.00093,burnish,root,(0,pi/2,0),n=22,bevel=.00024)
            k.cyl('Peen',m((sx*1.13,-.06*z,z)),.00065,.00012,socket,root,(0,pi/2,0),n=16)
    for z,r,ma in [(-8.52,1.4,steel),(1.,1.5,steel),(9.35,2.35,roller)]:
        k.cyl('Wire roller',m((0,-.06*z,z)),r*.001,.01855,ma,root,(0,pi/2,0),n=32,bevel=.00025)
    fold=k.box('Folded return',m((0,-1.25,-3.88)),m((16.65,2.41,11.35)),black,root,(.19,0,0),.00094)
    lip=k.box('Tension lip',m((0,-2.89,-1.1)),m((15.92,.73,4.4)),black,root,(.09,0,-.04),.00035)
    for piece in (fold,lip):
        plain=np.array([v.co[:] for v in piece.data.vertices])*1000
        scalar(piece,'Warp',plain[:,2]+.1*plain[:,1])
        scalar(piece,'Weft',plain[:,0])
    discard(*old)


def loose_end(u,a,load,under=0.,height=0.):
    """Shallow curl of the free end. The faded backing faces the glove."""
    f=ease((1.58-a)/.28)
    lift=2.2+f*(2.47+.36*np.sin(.57*u)-.43*load)+.41*bell(u,1,4)
    lift+=.39*bell(abs(u),7.3,.71)+.14*np.cos(36*a+.032*u)
    lift-=.21*sum(bell(a,t,.023) for t in BAR_TACKS)
    fold=.31*np.sin(a*17+1.5)*f+.09*np.sin(a*55-.88)
    # The textile grain continues down the turned edge of the selvedge.
    s=under*(.13+.235*np.cos(a*24+.72)-.1*np.sin(a*107))
    return belt_at(u-.8*f+fold+s,a+.005*u+.0017*np.cos(u*1.58)*f,
                   load,lift-under*.99+height)-WR


def end_stitches(k,wrist):
    """Short puckered runs of dark bar tacks, pierced into the doubled web."""
    t=np.linspace(-1.,1.,6)[None,:,None]
    a=np.arange(5)[None,None,:]*tau/5
    n=len(BAR_TACKS)
    center=np.tile(np.linspace(-6.92,6.96,10),n)[:,None,None]
    run=np.repeat(BAR_TACKS,10)[:,None,None]
    u=center+.664*t+.13*np.cos(a)
    skew=.0034*np.sin(center*.74+run)+.0034*t
    v=run+skew+.0042*np.sin(a)
    h=.17-.36*t*t+.151*np.cos(a)
    def stitch(load):
        return loose_end(u,v,load,height=h)
    pts=stitch(0.)
    faces=np.asarray(quads(6,5))[None,:,:]+30*np.arange(len(pts))[:,None,None]
    ma=k.mat('Lacing','424543',.04,.67,noise=1730,bump=.000087)
    obj=k.mesh('Bar tacks',(pts*.001).reshape(-1,3).tolist(),faces.reshape(-1,4).tolist(),ma,wrist,smooth=True)
    shape(obj,'Closing',stitch(1.),[(f+1,v) for f,v in TENSION])


def strap(k,wrist):
    from region_pilot_finish import braid
    discard(*(o for o in wrist.children if '.Strap edge' in o.name or '.Box tack' in o.name))
    obj=bpy.data.objects['PILOT_G.Webbing']
    black=obj.active_material
    braid(black)
    a=tau*np.arange(STRAP_N)[None,:]/STRAP_N
    u=np.array([-8.9,-8.6,-8.1,-7.35,-6.6,-5,-2.5,0,2.5,5,6.5,7.35,8.1,8.6,8.88])[:,None]
    def main(k):
        return belt_at(u,a,k)-WR
    refit(obj,main(0),quads(len(u),STRAP_N,flip=True))
    scalar(obj,'Warp',a*44+0*u)
    scalar(obj,'Weft',u+0*a)
    scalar(obj,'Ravel',bell(a,2.67,.25)*(.29+.62*bell(u,-6,2.9)))
    so=obj.modifiers.new('PILOT_G.Woven edge','SOLIDIFY')
    so.thickness=.0022
    so.offset=-1
    shape(obj,'Cinch',main(1),[(f+1,v) for f,v in TENSION])
    bearing(k,wrist,black)
    # Short loose textile end, with the blue-grey selvedge inside the fold.
    for side in (0,1):
        A=np.linspace(1.3,2.052,FLAP_GRID[1])[None,:]
        U=np.linspace(-7.92,7.92,FLAP_GRID[0])[:,None]
        def tongue(load):
            return loose_end(U,A,load,side)
        mat=black if not side else k.mat('Selvedge','6C899C',.08,.71,noise=1400,bump=.000089)
        flap=surface(k,'Tucked end',tongue(0),mat,wrist,closed=False,flip=True)
        scalar(flap,'Warp',A*44+0*U)
        scalar(flap,'Weft',U+0*A)
        md=flap.modifiers.new('PILOT_G.Web hem','SOLIDIFY')
        md.thickness=.00102
        shape(flap,'Cinch',tongue(1),[(f+1,v) for f,v in TENSION])
    end_stitches(k,wrist)

CUFF_START = 15.55
CUFF_END = 97.25
TAPE_A=2.79


def cuff_map(t,a,load,release):
    """Flattened cutter's pattern, with bias gathers along three creases."""
    L=CUFF_END-CUFF_START
    t,a=np.broadcast_arrays(t,a)
    s,c=np.sin(a),np.cos(a)
    mask=ease(t/12)*ease((L-t)/11)
    y=-CUFF_START-t
    radius=np.interp(t,[0,2,4,7,13,22,33,57,68,75,78,80,L],
                     [54.1,55.8,58.1,59.4,59.65,59,57,54.7,53,51,51.1,49.8,41.1])
    zrad=radius+3.3*ease((t-16)/47.)
    xrad=radius-2.37*ease((t-20)/37.)
    # The rings restrain both ends. The second pucker dies under the
    # label tape and the last one digs in as the wrist straightens.
    h=t+2.4*np.sin(3*a+.05*t)+2.9*np.sin(2*a-.072*t)+load*2.7*c-release*2.75*s
    r=0.
    for i,(center,width,height,phase) in enumerate(CREASES):
        bend=h-center-(6.6+1.35*i)*np.cos(a+phase)-2.6*np.cos(4*a+i)
        amp=height*(.56+.36*np.sin(a*3+phase)+.22*np.cos(7*a-1.3*i))
        amp*=1+(.3-i*.28)*load-.19*release
        r+=amp*(bell(bend,-3.7,width)-1.08*bell(bend,1.7,width*.71)+.52*bell(bend,6.2,width))
    r+=1.44*np.sin(6*a+.128*t)*np.cos(2*a-.27*t)
    r+=.48*np.cos(13*a-.1*t)*np.cos(t*.59+7*a)+.44*np.cos(22*a-.11*t)
    r+=.49*np.sin(h*.72+a*13)+.33*np.sin(h*.47-12*a)
    # Two-piece top seam with slight corded edge. Raised folded hems at
    # the wrist and at the rubber. Wrapped signed distance to the seam.
    bias=1.84+.05*np.cos(.04*t)+.0042*np.sin(t*.4)+.019*load
    b=56*np.arctan2(np.sin(a-bias),np.cos(a-bias))
    d=np.minimum(abs(b),abs(abs(b)-56*pi))
    seam=ease((5.4-d)/2.6)
    folds=1.25*seam-.48*bell(d,6.1,2.4)
    for f in (7.,15.,72.,78.):
        folds+=.52*bell(t,f,1.28)-.56*bell(t,f-1.8,1.1)
    folds+=.72*ease((16-t)/3)+.77*ease((t-70)/3)
    # Under the cotton strip the backing cannot pucker at full height.
    facing=np.exp(-((a-TAPE_A)/.349)**4)
    r=r*mask*(1.-.568*facing)+folds
    # Short draw lines from the tacks, larger valleys under the wrist.
    r+=1.6*np.sin(a*18+.15*t)*bell(t,22,9)*(.5+.5*np.sin(3*a+.4))
    r+=.5*load*np.sin(4*a+t*.24)*mask
    # A line of compression at the end of the reinforcing stitch. Most of
    # its depth is taken by the plain cloth, some travels through the ink.
    draw=t-33.5+8.86*(a-TAPE_A)-1.22*load+.41*release
    r+=facing*(2.23*bell(draw,-2.42,2.89)-1.58*bell(draw,.72,2.26))
    second=t-53.3-19.3*(a-TAPE_A)+1.42*load+1.26*release
    r+=facing*(1.6*bell(second,-1.3,3.28)-1.11*bell(second,2.,2.35))
    # Pulled stitches leave little divots along the two selvedges.
    margin=abs(56*(a-TAPE_A-.017*np.sin(7*(t-6)/69)))-8.24
    r+=.78*mask*bell(margin,.4,3.3)*np.sin(.81*t+3*a)
    q=a+.029*np.sin(a*3+.083*t)*mask+.02*np.sin(t*.16)*mask
    q+=.011*facing*bell(draw,-1.14,3.62)
    q+=mask*(1-.63*facing)*(.06*load-.052*release)
    q+=(.047*load-.031*release-.008)*ease((39-t)/35)
    y+=mask*(1-.72*facing)*(2.1*np.cos(a*4+.053*t)+1.14*np.cos(7*a-.1*t)+.24*np.sin(11*a+.29*t))
    y+=.53*np.sin(8*a+t*.023)+.27*np.sin(17*a-.11*t)
    x=(xrad+r)*np.cos(q)+mask*(1-.36*facing)*(1.97*np.sin(.081*t)+1.55*load)
    z=(zrad+r)*np.sin(q)+mask*(1.65*np.cos(.13*t)-2.33*release+1.06*load)
    return np.stack((x,y,z),axis=-1)


def cloth_keys(obj,make):
    shape(obj,'Draw',make(1,0),[(f+1,v) for f,v in TENSION])
    shape(obj,'Settle',make(0,1),RELAX)


def following(field,u,v,depth):
    """Bilinear positions on the actual garment, with signed radial offset."""
    ny,nx=field.shape[:2]
    i=np.clip(u*(ny-1)/(CUFF_END-CUFF_START),0,ny-1.0001)
    j=v*nx/tau
    a,b=np.floor(i).astype(int),np.floor(j).astype(int)
    du,dv=(i-a)[...,None],(j-b)[...,None]
    row=lambda t:field[t,b%nx]*(1-dv)+field[t,(b+1)%nx]*dv
    p=row(a)*(1-du)+row(a+1)*du
    return p+unit(p*(1,0,1))*np.asarray(depth)[...,None]


def stamp(k,wrist,fields):
    """Matte ink on the cotton tape, facing the dorsal camera."""
    from region_pilot_finish import cloth
    obj=bpy.data.objects['PILOT_G.Name tape']
    mat=obj.active_material
    cloth(mat,stamp=True)
    u=np.linspace(0,1,TAPE_GRID[0])[:,None]
    v=np.linspace(0,1,TAPE_GRID[1])[None,:]
    t,a=np.broadcast_arrays(6+u*69,TAPE_A+(.5-v)*.33+.017*np.sin(7*u))
    depth=.88-.26*bell(abs(v-.5),.5,.062)
    depth=depth+1.11*bell(u,.006,.044)*bell(v,.995,.2)
    depth+=.171*np.sin(69*u+v)*bell(v,.98,.09)+.096*np.sin(119*u-1.5*v)*bell(v,.03,.07)
    def lay(i,j):
        return following(fields[i,j],t,a,depth)
    refit(obj,lay(0,0),quads(*t.shape,closed=False,flip=True))
    scalar(obj,'Along',t)
    scalar(obj,'Across',a*56)
    scalar(obj,'Binding',.24*bell(abs(v+u*0-.5),.48,.062))
    scalar(obj,'Handling',.098+.17*crevice(lay(0,0),6)+.14*bell(u,.024,.18)*bell(v,.25,.5))
    uv=np.stack(np.broadcast_arrays(u,v,0),axis=-1)
    attr=obj.data.attributes.new('Stamp','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.ascontiguousarray(uv,dtype='f').ravel())
    md=obj.modifiers.new('PILOT_G.Tape fold','SOLIDIFY')
    md.thickness=.00082
    cloth_keys(obj,lay)


def cuff(k,wrist):
    from region_pilot_finish import cloth
    # Original stamp used raised lettering. Replace those strokes with
    # pigment, keep the shared tape, wrist bearing, spring locks and cuff.
    discard(*(o for o in wrist.children if o.name.split('.')[1].startswith(
        ('Stitch','Seam tape','Stamped','Folded hem','French seam'))))
    t=np.linspace(0,CUFF_END-CUFF_START,CUFF_GRID[0])[:,None]
    a=tau*np.arange(CUFF_GRID[1])[None,:]/CUFF_GRID[1]
    fields={(i,j):cuff_map(t,a,i,j) for i,j in ((0,0),(1,0),(0,1))}
    obj=bpy.data.objects['PILOT_G.Cuff']
    cloth(obj.active_material)
    refit(obj,fields[0,0],quads(*CUFF_GRID))
    scalar(obj,'Along',t+a*0)
    scalar(obj,'Across',a*56+t*0)
    bias=1.84+.05*np.cos(.04*t)+.0042*np.sin(t*.4)
    seam=.22*bell(np.sin(a-bias),0,.08)
    scalar(obj,'Binding',seam+.32*ease((18-t)/2)+.22*ease((t-70)/2))
    transfer=.235*crevice(fields[0,0],8)+(.076+.145*ease(-np.sin(a)*1.7))*bell(t,19,30)
    for x,y,r in [(11,2.35,5.9),(28,3.23,4.42),(34,3.19,2.8),(62.5,2.48,6.2)]:
        transfer+=.20*bell(t,x,r)*bell(54*(a-y),.21*(t-x),r*.86)
    scalar(obj,'Handling',transfer+.032)
    cloth_keys(obj,lambda i,j:fields[i,j])
    stamp(k,wrist,fields)
    topstitch(k,wrist,fields)


def topstitch(k,wrist,fields):
    # Short pieces of sand-coloured thread pass from under the ridge to
    # just above the braid and back. Unequal feed through the double hem.
    rng=np.random.default_rng(SEED)
    plans=[]
    for t in (8.85,14.1,72.8,77.3):
        n=HEM_COUNT
        a=np.arange(n)[:,None]*tau/n
        da=tau/n*rng.uniform(.67,.92,(n,1))
        a=a+da*np.linspace(-.42,.42,4)
        u=t+.235*np.sin(11*a+.31*t)+rng.normal(0,.098,(n,1))
        mask=(np.cos(a-2.53)>-.46)&((abs(a-TAPE_A)>.19)|(t>76))
        plans.append((u[mask[:,1]],a[mask[:,1]],0))
    for off in (-.043,.04):
        u=np.arange(4,80,3.08)[:,None]+np.linspace(-1.34,1.22,4)+rng.normal(0,.095,(25,1))
        a=1.84+.05*np.cos(.04*u)+.004*np.sin(u*.4)+off+.004*np.sin(u*1.61)
        plans.append((u,a,0))
    # A short transverse reinforcement alongside the rolled cuff edge.
    for t in (6.94,74.01):
        a=TAPE_A+np.linspace(-.128,.123,5)[:,None]+np.linspace(-.024,.024,4)
        u=t+.082*np.sin(13*a)+rng.normal(0,.091,a.shape)
        plans.append((u,a,.692))
    for off in (-.143,.145):
        u=np.arange(7,74,2.88)[:,None]+np.linspace(-1.12,1.12,4)
        a=TAPE_A+.017*np.sin(7*(u-6)/69)+off+.0041*np.cos(u*.68+off*5)+rng.normal(0,.0025,u.shape)
        u+=rng.uniform(-.215,.215,(len(u),1))
        plans.append((u,a,.715))
    # Seven tails anchored in the bias tape binding and two hem runs.
    for x,b,du,da,h in [(7.6,2.64,3.8,-.042,.92),(7.95,2.647,1.65,-.06,.83),
                         (21,2.953,4.2,.045,.80),(48,2.632,3.6,-.028,.84),
                         (73,2.946,-3.56,.044,.83),(14.1,2.24,1.5,.08,0),
                         (77.5,3.34,-1.12,-.069,0)]:
        f=np.linspace(0,1,4)[None,:]
        plans.append((x+f*du+.35*np.sin(f*4.),b+f*da+.006*np.sin(f*5.8),h))
    U=np.concatenate([v[0] for v in plans])
    A=np.concatenate([v[1] for v in plans])
    H=np.concatenate([np.full_like(v[1],v[2]) for v in plans])
    H[-7:]+=np.array([0.,.34,.52,1.49])[None,:]
    def linework(i,j):
        centers=following(fields[i,j],U,A,H+np.array([-.22,.208,.177,-.21]))
        N=unit(centers*(1,0,1))
        T=unit(np.gradient(centers,axis=1))
        B=unit(np.cross(T,N))
        ang=tau*np.arange(4)/4
        return (centers[:,:,None,:]+.225*B[:,:,None,:]*np.sin(ang)[:,None]
                +.173*N[:,:,None,:]*np.cos(ang)[:,None])
    faces=np.asarray(quads(4,4))[None,:,:]+np.arange(len(U))[:,None,None]*16
    ma=bpy.data.materials['PILOT_G.Topstitch']
    ma.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=shared._rgba('A79F8E')
    obj=k.mesh('Topstitch',(.001*linework(0,0)).reshape(-1,3).tolist(),
               faces.reshape(-1,4).tolist(),ma,wrist,smooth=True)
    cloth_keys(obj,linework)

# The cartridge and black dust boot are secured to the fixed stand. The
# upper lip follows the moving shaft. Keep the shared ACA pivot unchanged.


def bellows(k,stand):
    keeper=bpy.data.objects['PILOT_C.Pleat']
    discard(*(o for o in stand.children if o!=keeper and '.Pleat.' in o.name))
    elast=k.mat('Accordion','393B39',.02,.493,noise=549,bump=.000063)
    section=[(-10.42,59.2),(-9.04,59.6),(-8.8,59.86)]
    # Five distinct S sections above the mounting ring. The first
    # concertina is pinched into its groove and has less travel.
    pitch=(18.24+8.8)/N_PLEATS
    for i in range(N_PLEATS):
        h=-8.8+pitch*i
        r=61.-4.77*i
        for v,dx in ((.06,-.95),(.53,-.25),(1.51,0),(2.51,-.53),(3.72,-2.37),
                     (4.47,-6.85),(4.96,-8.34),(5.48,-8.51),(5.83,-7.69)):
            section.append((h+pitch*v/6.07,r+dx))
    section.extend([(18.7,34.),(18.5,32.5),(17.5,29.5),(16,24.),(15.55,20.)])
    z,r=[x[:,None] for x in np.array(section).T]
    a=tau*np.arange(PLEAT_N)[None,:]/PLEAT_N
    w=ease((z+8.6)/26.7)
    d=.33*np.sin(2*a+.038*z)+.19*np.sin(5*a+.04*z)
    d+=.12*bell(np.sin(a-.92),0,.062)
    v=.26*np.sin(4*a+.041*z)+.43*np.sin(2*a-.021*z)
    v+=.18*np.cos(6*a+.417*z)+.27*np.sin(1.25+.38*z-a)
    # A set taken where the top pleats have been folded on themselves.
    v+=.87*bell(a,2.53,.53)*np.sin(.52*z+.78)*w
    d+=.69*bell(a,2.58,.39)*np.cos(.597*z+1.52)*w
    p=np.stack(((r+d)*np.cos(a),(r+d)*np.sin(a),z+v),axis=2)
    keeper.location=(0,0,0)
    refit(keeper,p,quads(*p.shape[:2]),elast)
    keeper.name='PILOT_C.Pleats'
    for i,key in enumerate(('Pitch','Roll','Yaw')):
        q=p.copy()
        q+=np.cross(np.eye(3)[i]*radians(5),p)*w[...,None]
        shape(keeper,key,q,[(row[0],row[1+i]/5) for row in FLY])


def stand_mount(k,s,case,oxide,alloy):
    """Face bolts on the lid and two compressed resilient pads at the
    side casting. The pads stop just clear of the Panel Five geometry."""
    for i,x in enumerate(CASE_FASTENERS):
        p=m((x,76.33,-34))
        k.cyl('Case counterbore',p,.0043,.00104,oxide,s,(pi/2,0,0),n=20,bevel=.00027)
        k.cyl('Case fastener',m((x,76.81,-34)),.00338,.0015,alloy,s,
              (pi/2,0,0),n=20,bevel=.00045)
        k.cyl('Key socket',m((x,77.58,-34)),.00164,.00012,oxide,s,
              (pi/2,.31+.53*i,0),n=6)
    shore=1000*(base.SWITCH_BOX[0]-.5*base.SWITCH_SIZE[0]-base.ACA_POS[0])
    k.box('Side rail',m((62,-32.5,-98)),m((12,47,52)),case,s,bevel=.00394)
    for y in ISOLATORS:
        k.box('Rubber foot',m((shore-1.67,y,-71)),m((3.28,17,62)),oxide,s,bevel=.0011)
        k.cyl('Shoulder',m((-69.5,y,-87)),.007,.002,case,s,(0,pi/2,0),n=24,bevel=.00063)
        k.cyl('Shoulder bolt',m((-71.35,y,-87)),.00436,.00223,alloy,s,(0,pi/2,0),n=6,bevel=.00039)


def stand(k,pivot):
    body=bpy.data.objects['PILOT_C.Controller']
    case=bpy.data.materials['PILOT_C.Frame']
    alloy=k.mat('Nickel silver','B0B2A9',.68,.31,noise=362,bump=.000026)
    oxide=k.mat('Blackened','252827',.37,.47,noise=132)
    plate=k.mat('Fairing','919896',.42,.45,noise=149,bump=.000074)
    s=pivot.parent
    # Narrow the flange on the Panel Five side. The casting is seated
    # with a lip against the inside edge of the angled switch console.
    body.scale.x=.935
    body.modifiers[0].segments=4
    body.modifiers[0].width=.007
    k.box('Cradle',m((0,-13,-132)),m((114,119,73)),case,s,bevel=.0064)
    k.box('Mount',m((0,-74,-148)),m((132,58,88)),case,s,bevel=.0042)
    k.box('Cast neck',m((0,-.5,-22.95)),m((140.1,153.,2.1)),oxide,s,bevel=.00078)
    k.box('Top plate',m((0,-.5,-16.65)),m((140.6,153.3,10.65)),plate,s,bevel=.0027)
    k.cyl('Lower flange',m((0,0,-11.61)),.066,.0036,oxide,s,n=72,bevel=.00056)
    k.cyl('Retaining ring',m((0,0,-10.24)),.0652,.0037,alloy,s,n=72,bevel=.00087)
    for i in range(SCREWS):
        x,y=(56 if i&1 else -56),(61 if i&2 else -62)
        k.cyl('Counterbore',m((x,y,-11.35)),.00437,.00069,oxide,s,n=24)
        k.cyl('Captive',m((x,y,-10.6)),.0037,.00175,alloy,s,n=24,bevel=.00048)
        k.box('Driver',m((x,y,-9.72)),m((5.4,.9,.14)),oxide,s,(0,0,(1.53,2.2,.36,-.24)[i]),.000052)
    # A low-contrast access cover cast into the exposed inboard wall.
    # Recessed, with a thin dark gasket and the pair of captive screws.
    from region_pilot_finish import lid_wear
    lid_wear(plate)
    paint=k.mat('Touch up','676E6B',.36,.46,noise=267,bump=.00007)
    cast=k.mat('Cover','757D7B',.36,.411,noise=422,bump=.000053)
    k.box('Packing',m((-69.85,20.,-60)),m((1.76,58,43)),oxide,s,bevel=.00074)
    k.box('Access cover',m((-70.93,20.,-60)),m((2.28,56.5,41.6)),cast,s,bevel=.00085)
    for i,(y,z) in enumerate(((42.7,-45.1),(-2.68,-75.36))):
        k.cyl('Dimple',m((-72.1,y,z)),.00348,.00065,oxide,s,(0,pi/2,0),n=18,bevel=.00018)
        k.cyl('Dzus',m((-72.53,y,z)),.00287,.00105,alloy,s,(0,pi/2,0),n=18,bevel=.000345)
        k.box('Slot',m((-73.065,y,z)),m((.065,4.4,.8)),oxide,s,(.85+i*1.66,0,0),.00003)
    # Paired safety wire joins the two hex heads on the side of the case.
    for sign in [-1,1]:
        path=[]
        for t in np.linspace(0.,1.,105):
            p=(-72.61+sign*.296*cos(tau*t*7.24),
               -45+25*t,-87+2.69*cos(t*pi)+sign*.296*sin(tau*t*7.24))
            path.append(m(p))
        k.tube('Lockwire',path,.00033,alloy,s,res=0)
    # Local bruising along the lid nearest the sleeve.
    for i,(x,y,z,angle,w) in enumerate(((-70.33,42.,-17,0,8.9),(-70.33,49.,-17.8,0,3.1),
                                    (-70.33,32.,-18,0,2.5),(-49.,76.18,-17.7,pi/2,11.3),
                                    (-41.,76.18,-18.,pi/2,3.7))):
        A=np.linspace(.001,.999,17)
        spread=(.52+.27*np.sin(A*18+2*i)+.12*np.cos(43*A))*np.sin(pi*A)**.45
        D=np.stack((spread,-spread),axis=1)
        p=np.stack(np.broadcast_arrays(x-w*(A[:,None]-.5)*sin(angle),
                                 y+w*(A[:,None]-.5)*cos(angle),z+D+.15*np.sin(A[:,None]*8)),axis=2)
        surface(k,'Bumped edge',p,alloy if i%2==0 else paint,s,closed=False,flip=True)
    stand_mount(k,s,case,oxide,alloy)
    bellows(k,s)


def bearing_ring(k,wrist):
    # Red glove half, satin bearing and a dark suit half. Clock the three
    # original safety tabs to the joint. No extra hinge rotation.
    from region_pilot_finish import anodized
    red=bpy.data.materials['PILOT_G.Anodized wrist']
    anodized(red)
    black=k.mat('Gasket','14181B',.06,.63,noise=275)
    deep=k.mat('Undercut','540D18',.48,.36,noise=510)
    steel=k.mat('Spun alloy','A8ACAA',.79,.27,noise=436,bump=.000017)
    pale=k.mat('Cut edge','D5D2BE',.53,.288,noise=400)
    seal=bpy.data.objects['PILOT_G.Wrist bearing.004']
    seal.scale=(.979,.979,1)
    seal.location.y=-.01594
    seal.active_material=deep
    for i,(y,r,width,ma) in enumerate(((-10.75,56.54,.95,deep),(-11.57,56.31,.58,red),
                                       (-.05,56.92,.83,black),(2.08,56.68,.61,steel),
                                       (7.43,56.4,1.19,black),(10.,55.92,2.33,black))):
        k.cyl('Detent',m((0,y,0)),r*.001,width*.001,ma,wrist,(pi/2,0,0),n=88,bevel=.00016 if i in (1,5) else 0)
    for i in range(N_LOCKS):
        tag='' if not i else '.%03d'%i
        tab=bpy.data.objects['PILOT_G.Spring lock'+tag]
        tab.modifiers[0].segments=4
        screw=bpy.data.objects['PILOT_G.Spring screw'+tag]
        screw.parent=tab
        screw.location=m((4.88,-.75,.02))
        screw.rotation_mode='XYZ'
        screw.rotation_euler=(0,pi/2,0)
        screw.scale=(.94,.94,.63)
        k._bevel(screw,.00028)
        k.cyl('Seat',m((4.44,-.75,0)),.00296,.00066,deep,tab,(0,pi/2,0),n=20,bevel=.00016)
        k.box('Lock slit',m((5.514,-.75,0)),m((.07,3.06,.59)),black,tab,((.79,1.65,.38)[i],0,0),.000032)
        for u in (-2.3,0,2.3):
            k.box('Safety serration',m((4.67,6.09+u*.86,0)),m((1.05,.92,12.7)),red,tab,bevel=.00037)
        k.box('Keeper tab',m((-.78,8.4,0)),m((5.22,6.2,13.33)),steel,tab,bevel=.0007)
    # One crescent scrape on the working land. A tapered chip in the
    # anodising exposes narrow interrupted flecks of the pale substrate.
    path=[]
    for j in range(52):
        u=j/51
        a=2.178+.235*u
        y=-4.25-2.08*u-.81*sin(3.9*u)+.067*sin(13*u)+.043*sin(38*u)
        w=(.023+.067*sin(pi*u)+.048*cos(17*u)+.031*cos(45*u))*sin(pi*(.001+.998*u))
        w=max(.001,w)*(.56+.44*cos(12*u)**2)
        path.append([(57.543*cos(a),y+h,57.543*sin(a)) for h in (-w,w)])
    surface(k,'Scored finish',np.array(path),pale,wrist,closed=False,flip=True)
    # A broken witness mark straddles the mating rings. The short half
    # stays on the fixed band, the long half tracks the glove bearing.
    white=k.mat('Witness enamel','BFB9A5',.12,.488,noise=291,bump=.00006)
    def land(name,angle,y0,y1,radius,width,ma):
        row=[]
        for t in np.linspace(0,1,12):
            a=angle+.0005*sin(18*t)+.0009*cos(6*t)
            w=width*(1-.08*sin(19.36*t)-.115*cos(8.11*t))
            row.append([(radius*cos(a+da),y0+(y1-y0)*t,radius*sin(a+da)) for da in (-w,w)])
        return surface(k,name,np.array(row),ma,wrist,closed=False,flip=True)
    land('Scored finish',2.801,-8.75,-.71,57.543,.0174,white)
    land('Fixed index',2.809,.82,5.74,56.536,.0157,deep)
    # Small witness cuts at the edge of the rotating race. Only the
    # deep central cut retains any paint.
    for j in (-3,-2,-1,1,2,3):
        land('Scored finish',2.8+j*.079,-(4.1 if abs(j)==3 else 2.8),
             -.69,57.534,.0044,pale if abs(j)!=2 else deep)
    # Rubs of different lengths and depths at the raised edges of the race.
    rng=np.random.default_rng(SEED+19)
    for j in range(16):
        angle=rng.choice((1.84,2.31,2.54,3.23,3.46))+rng.uniform(-.116,.128)
        y0=rng.choice((-9.52,-8.93,-1.44,-4.95))
        dy=rng.uniform(-.8,.91)
        limit=rng.uniform(.038,.17)
        step=rng.uniform(.055,.221)
        row=[]
        for u in np.linspace(.01,.99,19):
            a=angle+limit*u
            y=y0+dy*u+.078*sin(8*u)+.043*sin(13*u+j)
            w=step*sin(pi*u)**.8*rng.uniform(.27,1.32)
            row.append([(57.53*cos(a),y+d,57.53*sin(a)) for d in (-w,w)])
        surface(k,'Scored finish',np.array(row),steel if j%3 else pale,wrist,closed=False)
    counterturn(k,wrist)


def counterturn(k,wrist):
    """A few degrees within the bearing. The glove half winds up and
    releases under the forearm while the pressed pads stay at the ACA."""
    turning=k.empty('Glove race',parent=wrist)
    for part in list(wrist.children):
        if part.name.startswith(('PILOT_G.Spring lock','PILOT_G.Scored finish')):
            part.parent=turning
        if part.name.startswith(('PILOT_G.Wrist bearing','PILOT_G.Detent')) and part.location.y<-.0001:
            part.parent=turning
    for frame,deg in WRIST_TWIST:
        turning.rotation_euler.y=radians(deg)
        turning.keyframe_insert('rotation_euler',frame=frame,index=1)
    base.clock(turning)


def build():
    with base.collection('PILOT') as col:
        base.section('PILOT')
        stick=shared._Kit('PILOT_C')
        garment=shared._Kit('PILOT_G')
        pivot=bpy.data.objects['PILOT_C.ACA']
        wrist=shared.iva_glove('PILOT_G',right=True,grip=True)
        wrist.parent=pivot
        wrist.location=Vector(base.GRIP_RED)-Vector(base.ACA_POS)+Vector((0,0,base.GRIP_DROP))
        assert (wrist.location+Vector(base.IVA_GRIP)-Vector((0,0,base.GRIP_DROP))).length<1e-5
        contact=grip(stick,pivot)
        patterns=palm_patterns()
        fingers(garment,contact,patterns)
        palm(garment,wrist,contact,patterns)
        strap(garment,wrist)
        cuff(garment,wrist)
        bearing_ring(garment,wrist)
        stand(stick,pivot)
        sleeve(garment,wrist)
        attitude(pivot)
        from region_pilot_finish import anchor_grain
        anchor_grain(col)
        # Remove unused source geometry left by the close-up refits.
        unused=[d for group in (bpy.data.meshes,bpy.data.curves,bpy.data.materials)
                for d in group if d.users==0 and d.name.startswith(('PILOT_G.', 'PILOT_C.'))]
        if unused:
            discard(*unused)
