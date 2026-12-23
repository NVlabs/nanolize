"""Aldrin, left IVA glove. Lengths in metres, animation in scene frames I.
Panel 4 is the reference frame for the trajectory. Touch is the centre
of the patch on its moving key. Wrist and Index counter-rotate around it.
PRE, TURN and SWING edit the performance. Recheck pad compression after
a pitch or swing change during contact. Rolling about the cap normal is free.
Mesh construction uses millimetres within the section and seam functions.
Nothing in this module executes at render time.
"""
import numpy as np
import bpy, sys
from math import sin,cos,radians,pi,tau
from mathutils import Vector,Matrix,Euler,Quaternion
import base, shared
from closeup import contact

PREFIX='QUERY_G'
SEED=4409
ACTIVE=((1,58),(133,210),(214,264))
SLEEVE_AROUND=72
SLEEVE_STEPS=14
SLEEVE_PHASE=1.8
N_TABS=3
N_KNURL=50
WEB_STITCHES=76
CUFF_AROUND=112
CUFF_ROWS=111
CUFF_STITCHES=112
SEAM_STITCHES=24
LABEL_STITCHES=19
X_STITCHES=17
LACING_STITCHES=10
CUFF_SEAMS=(.692,1.91,3.65,5.55)
TAPE_ANGLE=.355
BEARING_ANGLE=.973
FOLDS=((33.,4.5,1.6,4.55),(51.,6.32,3.88,6.0),(73.,5.18,4.36,-4.3))
PALM_AROUND=92
PALM_ROWS=95
WEB_AROUND=136
PRESS=.00118
CROWN_RADIUS=.01036
FIRST_ANGLE=(-4,0,6.5)
# Lateral movement resumes just before the DSKY spring finishes its travel.
CONTACT_HALF=1.575
CAP_HALF=1.75
PRESS_HALF=1.65
TAP_LOADS=(1.,.84,.70,.87,.92,.81,.74)
SUBSTEPS=4
# Roll about the axis normal to the key caps, plus a little pitch and swing.
TURN=((1,0,0,0),(23,-3,-1,2),(34,-11,FIRST_ANGLE[0],FIRST_ANGLE[2]),
      (40,-14,FIRST_ANGLE[0],FIRST_ANGLE[2]),(51,-3,1,1),(61,0,0,0),
      (144,1,0,0),(156,7,1,4),(160,4,0,0),(163.5,2,0,0),(165,-1,-1.5,-2),
      (166.5,-2,0,0),(169.5,-1,0,0),(171,2,-1,1.7),(172.5,3,0,0),
      (175.5,3,0,0),(177.5,-2,1,-3),(179.5,-6.56,0,0),(182.5,-7.51,0,0),
      (184.5,-6.5,-.6,-1.8),(186.5,-5,0,0),(190,-4,0,0),
      (204,0,1,3),(212,1,-1,-3),(226,-17,0,-1),(236,-28,0,0),
      (241,-40,0,0),(246,-31,0,0),(254,-12,0,0),(263,0,0,0))
INDEX_AROUND=76
INDEX_ROWS=282
CROWN_ROWS=43
ROLLS=((43.9,4.9,3.15),(73.1,4.04,2.53))
FOLD_ROWS=138
FOLD_AROUND=32
CURL=(('Middle',98.,12.45,11.68,10.1,19,113,163,-1.35),
      ('Ring',94.,12.10,11.65,-14.4,24,116,169,-1.3),
      ('Little',80.,10.93,10.3,-37.7,30,119,165,-1.35))
P=base.P4_ROT
Q=P.transposed()@base.QUERY_ROT
N=Q.transposed()@Vector((0,1,0))
PAD=Vector(base.IVA_PRESS)+Q.transposed()@Vector(base.QUERY_PAD)
KEYS=base.KEY_PRESSES
REST=(.32,-.184,-.32)
# Positions relative to Panel 4. End the return low, inside the pilot's station.
PRE=((1,REST),(21,(.317,-.19,-.302)),(28,(.21,-.151,-.221)),(34,(.115,-.058,-.078)),
     (46,(.217,-.135,-.173)),(57,REST),(135,REST),(144,(.282,-.197,-.244)),
     (152,(.116,-.122,-.121)),(157,(-.039,-.054,-.063)),
     (195,(.168,-.115,-.127)),(208,REST),(219,REST),(230,(.221,-.143,-.164)),
     # Approach the last ENTR slightly from below. At this rake the cuff
     # would otherwise cross the lower register and reverse on the way in.
     (237,(.082,-.053,-.045)),(250,(.197,-.145,-.158)),(263,REST),(846,REST))
SWING=((1,-8,-6,-15),(27,2,-4,-10),(38,3,-9,-2),(46,6,-6,-7),
       (56,-10,-8,-15),(139,-10,-8,-15),(155,5,-1,-8),
       (162,7,-1,0),(168,-2,-2,1),(174,7,1,-3),(181,-3,-3,3),(188,-6,-1,1),
       (204,-8,-7,-14),(226,-7,-8,-14),(237,-6,-2,0),(241,-6,-1.35,1),(257,-8,-7,-14))

# The tip leads the wrist, travelling lower on the return to NOUN.
# Leave a flat interval either side of contact through the exposure.
LIFTS=((162,168,4.6,.8),(168,174,3.4,-1.2),
       (174,181,5.4,1.45),(181,188,6.3,-.68))

def lifted_index(f,R):
    for first,last,angle,splay in LIFTS:
        if first+CAP_HALF<f<last-CAP_HALF:
            t=(f-first-CAP_HALF)/(last-first-2*CAP_HALF)
            a=sin(pi*t)**1.65
            return R@Euler((radians(-angle*a),0,radians(splay*a))).to_matrix()
    return R

def part(tag):
    return bpy.data.objects[PREFIX+'.'+tag]

def mat(name):
    return bpy.data.materials[PREFIX+'.'+name]

def ease(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)

def interpolate(f,table):
    """Monotone Hermite with stops at extrema."""
    if f<=table[0][0]:return Vector(table[0][1:])
    if f>=table[-1][0]:return Vector(table[-1][1:])
    j=next(i for i,b in enumerate(table[1:]) if f<=b[0])
    def slope(i,k):
        if i==0 or i==len(table)-1:return 0.
        a,b,c=table[i-1:i+2]
        x=(b[k]-a[k])/(b[0]-a[0])
        y=(c[k]-b[k])/(c[0]-b[0])
        return 2*x*y/(x+y) if x*y>0 else 0.
    a,b=table[j:j+2]
    d=b[0]-a[0]
    t=(f-a[0])/d
    return Vector([a[k]+(b[k]-a[k])*ease(t)+d*t*(1-t)*((1-t)*slope(j,k)-t*slope(j+1,k)) for k in range(1,len(a))])

def pose_table():
    rows=[(f,*p) for f,p in PRE]
    for j,(f,key) in enumerate(KEYS):
        x,y,z=base.KEYS[key]
        rows.append((f,x,y+base.KEY_TRAVEL,z))
        for sign in (-1,1):
            # Eased cap motion. Roll off before traversing the next key.
            single=j+sign<0 or j+sign>=len(KEYS) or abs(KEYS[j+sign][0]-f)>8
            dx=0 if single else (base.KEYS[KEYS[j+sign][1]][0]-x)*.021
            dz=0 if single else (base.KEYS[KEYS[j+sign][1]][2]-z)*.021
            dy=base.KEY_TRAVEL*ease(1.-.5*CONTACT_HALF)
            rows.append((f+sign*CONTACT_HALF,x+dx,y+dy,z+dz))
            if single:
                zoff=.0015 if f==KEYS[-1][0] and sign==-1 else -.010
                if f==base.QUERY[-1][0] and sign==1:
                    rows.append((f+2.5,x+.017,y-.015,z-.019))
                else:
                    rows.append((f+2.625*sign,x+.010,y-.014,z+zoff))
        if j in (1,2,3,4):
            g,nxt=KEYS[j+1]
            u,v,w=base.KEYS[nxt]
            rows.append(((f+g)*.5,(x+u)*.5,y-(.013,.011,.015,.010)[j-1],(z+w)*.5+(.001,-.003,.005,-.002)[j-1]))
    return sorted(rows)

def shape(ob,label):
    if not ob.data.shape_keys:
        ob.shape_key_add(name='Basis',from_mix=False)
        ob.data.shape_keys.name=ob.name+' shapes'
    return ob.shape_key_add(name=label,from_mix=False)


def reset_mesh(ob,points,close=True,solid=True):
    """Retain the factory object, material, origin and deformation hierarchy.
    points is an array of successive elliptical sections, in mm."""
    m,n,_=points.shape
    jj=range(n) if close else range(n-1)
    faces=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(m-1) for j in jj]
    if solid:faces.extend((tuple(reversed(range(n))),tuple(range((m-1)*n,m*n))))
    mesh=ob.data
    mesh.clear_geometry()
    mesh.from_pydata((points.reshape(-1,3)*.001).tolist(),[],faces)
    mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype='?'))
    mesh.update()

def attribute(ob,name,values):
    a=ob.data.attributes.new(name=name,type='FLOAT',domain='POINT')
    a.data.foreach_set('value',np.array(values,dtype='f').ravel())

def blend(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)
def bell(x):
    return np.exp(-x*x)

def fingertip():
    """Moulded pressure finger. Axial sections across the two asymmetric
    rolls become closer over the hinge and flatten against the cap."""
    ob=part('Moulded finger')
    pivot=np.array(ob.parent.location)*1000
    tip=np.array(PAD)*1000-pivot
    direction=np.array(N)
    radius=CROWN_RADIUS*1000
    center=tip-radius*direction
    s=np.r_[np.linspace(-3,-center[1],INDEX_ROWS,endpoint=False),
            -center[1]+radius*np.sin(np.linspace(0,pi/2-.006,CROWN_ROWS))][:,None]
    a=(np.arange(INDEX_AROUND)*tau/INDEX_AROUND)[None,:]
    c,u=np.cos(a),np.sin(a)
    outer=(1+c)/2
    neck=1-blend((s-80)/12)
    # As-cast oval and the shallow outward curve of the relaxed finger.
    x0=((3.18*bell((s-42)/21)-.87*bell((s-6)/17))*neck+center[0]*blend((s-39)/51))
    z0=(2.86*bell((s-41)/22)+.73*bell((s-76)/14))*neck+center[2]*blend((s-53)/37)
    taper=12.27+1.46*bell((s-7)/17)-1.22*blend((s-26)/31)-.69*blend((s-55)/30)
    width=taper-.72*neck-.46*bell((s-58.8)/6.55)
    depth=taper+neck*(.76*bell((s-16)/14)-.6*bell((s-35.)/8)+.48*bell((s-84)/6))
    # Palm-side troughs, rubber stretched toward the back of each joint.
    scale=np.sqrt(np.maximum(1e-7,1-(np.maximum(s+center[1],0)/radius)**2))
    zones=[]
    strain=0
    throat=-.52*bell((s-61)/4.5)*outer**2
    for j,(joint,w,h) in enumerate(ROLLS):
        shift=joint+(-1)**j*(1.75*u+.64*c)+.26*np.sin(3*a+.085*s)
        d=s-shift
        zones.append(d)
        bulge=h*(.19+.82*outer**1.1)*np.exp(-abs((d+.42)/(w+.52*u))**2.3)
        # Fine parting lines at the roots of the rolled bellows.
        trench=(.35+.33*outer)*(bell((d-w*1.24)/1.19)+.68*bell((d+w*1.18)/1.13))
        throat=throat+bulge-trench-.62*(1-outer)**2*bell(d/1.25)
        throat+=.28*outer*bell((d-w*1.68)/.94)
        strain+=bell((d-1)/6.65)
    throat+=neck*(.22*np.sin(3*a+s*.058)+.13*np.cos(5*a-s*.17)+.071*np.sin(6*a+s*.53))
    # Mould seam on the sides, just off the axis. Softened by wear on the crown.
    throatline=c-.17-.065*np.sin(.1*s)+.019*np.sin(s*.64)
    rail=bell(throatline/.096)
    mould=rail*(1-blend((s-83)/10))
    throat+=mould*(.47+.08*np.sin(s*.34)-.18*strain)
    throat-=.14*bell((throatline+.127)/.103)*neck
    # Shallow tension folds to either side of the hinge, locally compressed.
    for pos,angle,tilt,length,amp in ((29.,1.05,4.,.58,.42),(33.3,.96,3.7,.52,.32),
             (54.,-.31,-3.9,.8,.5),(62.,1.4,1.9,.91,.36),(65.,1.05,1.24,.7,.25),
             (80.8,.52,-2.5,.82,.23),(84.,.8,-2.71,.62,.23),
             (31.5,1.95,-3.42,.55,.27),(36.3,1.64,-4.36,.72,.38),
             (51.3,1.29,3.65,.64,.42),(66.6,1.67,2.63,.53,.32)):
        d=s-pos+tilt*np.sin(a-angle)+.24*np.sin(a*4+.22*s)
        arc=bell(np.sin(.5*(a-angle))*2/length)
        throat+=amp*arc*(bell((d+.94)/1.05)-bell((d-.31)/.825))
    # The glove fills out on the dorsal side of the proximal phalanx,
    # pulling a small diagonal crease out of the web as the finger extends.
    heel=bell(np.sin(.5*(a+.95))/.455)
    throat+=1.52*heel*bell((s-23.9+1.41*u)/10.62)
    throat-=.22*heel*bell((s-32.+2.61*np.cos(a+.68))/1.3)
    mouth=bell((s-82.3-u*1.2+np.sin(2*a))/.86)
    throat-=.195*mouth
    # The pressure side is round in the narrow contact zone. The
    # opposite side flattens and tightens across the finger pad.
    dome=blend((s-77)/13)*(1-blend((s-96.5)/5))
    throat+=dome*(.61*np.cos(3*a+.3)-.94)*blend((c+.08)*2.35)
    # The long knuckle sits proud of the chord from the finger socket
    # to the cap. The second phalanx descends more steeply than the first.
    bow=blend((s-3.)/46.)*(1-blend((s-39.)/46.))
    xx=x0+4.35*bow+(depth+throat)*scale*c
    crown=bell((s-72.8+2.8*c)/6.34)*bell((u-.94)/.38)
    zz=z0+2.76*bow+1.68*crown+(width+.81*throat)*scale*u
    yy=-s+0*c
    points=np.stack((xx,yy,zz),axis=-1)
    reset_mesh(ob,points)
    # Permanent fine ribs stop where the tip has been burnished flat by keys.
    ribs=neck*(.65+.14*np.cos(a-.4)+.143*np.sin(3*a+.315*s))*(1-.74*strain)*(1-.85*mould)
    polish=blend((s-85+1.2*u-.48*np.cos(6*a))/12)*(.5+.18*c+.22*u)
    scuff=bell((s-93.8+2.3*u+.59*np.cos(7*a))/3.75)*bell(np.sin(.5*(a-.53))/.49)
    # The side of the pad is wiped by the surrounding keys. A thin
    # polished spur continues round the upper shoulder of the pad.
    spur=bell((s-90+1.2*np.cos(5*a)+1.6*np.sin(a))/3.2)*bell((a-1.66)/.59)
    polish=np.minimum(1.,polish+.51*scuff+.49*spur)
    # Short bright wear lines where the cast ribs give way to smooth rubber.
    rub=0.
    for i in range(4):
        w=bell((s-89.62-.93*i+2.57*u-.31*np.sin(4*a+i*.2))/(.33+.08*cos(i)))
        rub+=w*bell(np.sin((a-.46-.12*i)*.5)/.19)
    # The stretched ridges are a little greyer than the sheltered grooves.
    hill=.29+.39*outer+.24*np.cos(3*a+.13*s)+.07*np.cos(6*a-.26*s)
    draw=np.maximum(hill,0.)*(strain+.43*bell((s-81.7+u)/2.5))
    burn=bell((s-94.2+u*2.97-1.33*np.sin(a*3.))/1.75)
    draw+=.87*burn*bell(np.sin(.5*(a-.59))/.43)
    # The raised parting line is grey with wear, and the hollows on
    # both sides of the hinge have retained their dull, black finish.
    pocket=sum(bell((np.abs(d+.3)-w*1.20)/1.63) for d,(_,w,_) in zip(zones,ROLLS))
    attribute(ob,'Rubber recess',np.clip(pocket,0.,1.))
    attribute(ob,'Stretch',np.clip(draw+.62*mould+.47*crown,0.,1.))
    attribute(ob,'Scuff',rub)
    attribute(ob,'RibPhase',s*1.13+.64*np.sin(a+.04*s)+.22*np.cos(4*a-.09*s)+.42*np.sin(s*.31+np.cos(2*a)))
    attribute(ob,'RibMask',ribs)
    attribute(ob,'Polish',polish)
    # Plane contact at every depressed cap. A fraction of the displaced
    # rubber is forced sideways. The load shortens both rolled sections.
    p=points.copy()
    # A little more arch under axial compression. The distal 18 mm
    # retains the measured crown and is deformed only by the key face.
    p[:,:,0]+=1.38*bow
    p[:,:,2]+=.94*bow
    for i,d in enumerate(zones):
        region=bell((d-.6)/5.7)
        skin=bell(d/3.83)
        p[:,:,1]+=d*region*.265
        p[:,:,0]+=c*(.95*skin-.35*region)*outer
        p[:,:,2]+=u*.57*skin
        p[:,:,0]+=(-1)**i*.8*bell(d/13)*neck
        p[:,:,2]+=(.72-.44*i)*bell((d+2.)/8.)*neck
    give=1000*PRESS
    keys=[]
    for label,axis in [('Elastic pad',Q),('Oblique pressure',Q@Euler(tuple(map(radians,FIRST_ANGLE))).to_matrix())]:
        direction=np.array(axis.transposed()@Vector((0,1,0)))
        offsets=points-(center+radius*direction)
        h=np.sum(offsets*direction,axis=-1)
        loaded=p+(offsets-h[:,:,None]*direction)*(.041*bell((h+2.4)/2.3))[:,:,None]
        # Smooth bend around the edge of the contact patch.
        # Two micrometres of clearance keep the faces from being coplanar.
        t=h+give+.002
        displacement=np.where(t<.22,np.maximum(t+.22,0)**2/.88,t)
        loaded-=displacement[:,:,None]*direction
        key=shape(ob,label)
        key.data.foreach_set('co',np.asarray(loaded*.001,dtype='f').ravel())
        keys.append(key)
    # The distal roll recovers just after the pressure leaves the pad.
    # Pin the last 22 mm and the socket during this little sideways roll.
    lag=shape(ob,'Release at hinge')
    pull=points.copy()
    tension=blend((s-10)/17)*(1-blend((s-69)/10))
    recovery=bell((s-58)/21)*tension
    pull[:,:,0]+=(.91+.62*bell((zones[0]-3)/4.1))*recovery
    pull[:,:,1]+=(.74*bell(zones[1]/5.25)-.52*bell(zones[0]/6.2))*tension
    pull[:,:,2]+=(.75+.31*np.cos(a-1))*recovery
    lag.data.foreach_set('co',np.asarray(pull*.001,dtype='f').ravel())
    for j,(fr,key) in enumerate(KEYS):
        for offset,strength in ((-.45,0),(.91,1.),(1.74,.45),(2.74,0)):
            lag.value=strength*TAP_LOADS[j]
            lag.keyframe_insert('value',frame=fr+offset)
    return keys

def curled():
    """The three shorter fingers tuck in by differing amounts. Their
    axes are integrated from the MCP through two bending zones."""
    for j,(label,length,r,width,z,pitch,elbow,distal,drift) in enumerate(CURL,1):
        ob=part('Moulded finger.%03d'%j)
        pivot=ob.parent
        pivot.location.z=z*.001
        t=np.linspace(0,1,FOLD_ROWS)[:,None]
        a=np.linspace(0,tau,FOLD_AROUND,endpoint=False)[None,:]
        c,u=np.cos(a),np.sin(a)
        s=t*length
        ang=np.deg2rad(pitch+12*blend(t/.34)+(elbow-pitch-12)*blend((t-.21)/.44)+(distal-elbow)*blend((t-.64)/.33))
        dx=-np.sin(ang)
        dy=-np.cos(ang)
        def integrate(v):return np.vstack([[[0]],np.cumsum(.5*(v[:-1]+v[1:])*length/(len(v)-1),axis=0)])
        x,y=integrate(dx),integrate(dy)
        z0=drift*t+.52*np.sin(t*pi*j)
        norm=1-.095*t-.105*blend((t-.50)/.44)
        ext=(1+c)/2
        deform=0
        for joint in (.432,.735):
            d=(t-joint+.005*u+.003*np.cos(2*a))*length
            deform=deform+ext**1.8*2.2*bell(d/4.1)-.43*bell((d+5)/1.25)-.28*bell((d-5)/1.12)-.73*(1-ext)**2*bell(d/1.49)
        deform+=.124*np.sin(3*a+23*t+j)+.105*np.cos(5*a-7*t)
        dome=np.sqrt(1-.997*blend((t-.883)/.117))
        R=(r*norm+deform)*dome
        Z=(width*norm+.44*deform)*dome
        pts=np.stack((x-dy*R*c,y+dx*R*c,z0+Z*u),axis=-1)
        reset_mesh(ob,pts)
        attribute(ob,'RibPhase',s*1.42+.4*np.sin(2*a+t*6))
        attribute(ob,'RibMask',(1-blend((t-.76)/.17))*(.73+.21*c))
        attribute(ob,'Polish',blend((t-.75)/.18)*(.6+.16*c))
        web=next(o for o in pivot.children if o.type=='CURVE')
        sp=web.data.splines[0]
        # Compressed gusset at each crotch.
        for i,point in enumerate(sp.points):
            p=pts[i,5]
            point.co=(*(.001*p),1)
            point.radius=.7+.4*sin(pi*i/len(sp.points))

def thumb():
    """Oppose from the ball, the tip resting near the remote side of
    the curled fingers. Bring the pad down, away from MODE and RATE."""
    ob=part('Thumb bladder')
    # Existing sectioned thumb, reshaped along a continuous opposition arc.
    p=np.array([tuple(v.co) for v in ob.data.vertices]).reshape((-1,28,3))*1000
    # Transport more sections across the exposed thumb joint to give
    # the rubber a high shoulder and a short gathering on the inside.
    old=np.linspace(0,1,len(p))
    t=np.linspace(0,1,121)[:,None]
    p=np.array([np.interp(t[:,0],old,col) for col in p.reshape(len(p),-1).T]).T.reshape((-1,28,3))
    guide=[(0,-6,-105,17),(.2,-24,-116,26),(.42,-45,-132,31),
           (.57,-59,-142,28),(.72,-73.65,-152,19),(.84,-77,-160,7),(1,-75.6,-168,-8)]
    centers=np.array([interpolate(float(x),guide)[:] for x in t[:,0]])
    ax=Vector((0,0,1))
    rings=[]
    a=np.arange(p.shape[1])[None,:]*tau/p.shape[1]
    joint=(t-.674)*104+1.23*np.sin(a+.72)
    outer=.5+.5*np.cos(a-.24)
    rim=bell(joint/5.24)
    lip=bell((joint+6.73)/1.96)+.84*bell((joint-6.43)/2.16)
    pleat=bell((joint-11.4+1.75*np.sin(a))/1.63)
    bead=(1.97*rim-.67*lip)*(.4+.6*outer)-.45*pleat
    bead-=.72*bell(joint/2.34)*(1-outer)**2
    bead+=.28*bell((np.sin(a-.56)+.11*np.cos(17*t))/.16)*blend((t-.32)/.2)*(1-blend((t-.82)/.11))
    for i,center in enumerate(centers):
        vec=Vector(centers[min(i+1,len(p)-1)]-centers[max(i-1,0)]).normalized()
        ay=vec.cross(ax).normalized()
        ax=ay.cross(vec).normalized()
        delta=p[i]-p[i].mean(axis=0)
        radii=np.linalg.norm(delta,axis=1)+bead[i]
        rings.append(center+radii[:,None]*(np.cos(a.T)*np.array(ax)+np.sin(a.T)*np.array(ay)))
    ob.parent.location=(-.024,-.116,.026)
    reset_mesh(ob,np.array(rings)-np.array(ob.parent.location)*1000)
    ob.data.materials[0]=mat('Ribbed rubber')
    attribute(ob,'RibPhase',t*112+.29*np.cos(2*a+t*20))
    attribute(ob,'RibMask',(.55-.31*rim)*blend((t-.3)/.18)*(1.-blend((t-.76)/.1)))
    attribute(ob,'Rubber recess',lip)
    attribute(ob,'Stretch',.74*outer*rim)
    attribute(ob,'Polish',(.21+.32*outer)*blend((t-.77)/.16))

class Finish:
    """Convenience functions for the small-scale material finishes."""
    def __init__(self,m):
        self.tree=m.node_tree
        self.bs=self.tree.nodes['Principled BSDF']
        self.link=self.tree.links.new
        self.tex=next(n for n in self.tree.nodes if n.type=='TEX_COORD')
        self.xyz=self.tex.outputs['Object']
    def node(self,kind,x,y):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def connect(self,dst,value):
        if isinstance(value,(int,float,tuple)):dst.default_value=value
        elif isinstance(value,str):dst.default_value=shared._rgba(value)
        else:self.link(value,dst)
    def set(self,label,value):
        dst=self.bs.inputs[label]
        if dst.is_linked:self.tree.links.remove(dst.links[0])
        self.connect(dst,value)
    def data(self,label,x,y):
        n=self.node('Attribute',x,y)
        n.attribute_name=label
        return n.outputs['Fac']
    def calc(self,op,a,b,x,y):
        n=self.node('Math',x,y)
        n.operation=op
        self.connect(n.inputs[0],a)
        if b is not None:self.connect(n.inputs[1],b)
        return n.outputs[0]
    def color(self,fac,a,b,x,y):
        n=self.node('MixRGB',x,y)
        for i,val in enumerate((fac,a,b)):self.connect(n.inputs[i],val)
        return n.outputs[0]
    def noise(self,scale,detail,x,y,xyz=None):
        n=self.node('TexNoise',x,y)
        self.connect(n.inputs['Vector'],self.xyz if xyz is None else xyz)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        return n.outputs[0]
    def bump(self,height,distance,strength,base,x,y):
        n=self.node('Bump',x,y)
        n.inputs['Strength'].default_value=strength
        n.inputs['Distance'].default_value=distance
        self.link(height,n.inputs['Height'])
        if base is not None:self.link(base,n.inputs['Normal'])
        return n.outputs[0]

def rubber():
    """Fine lines following the mould taper out on the polished finger pad."""
    for name in ('Ribbed rubber','Hand bladder'):
        m=mat(name)
        a=Finish(m)
        a.tex.location=(-1760,280)
        a.bs.location=(460,210)
        a.tree.nodes.get('Material Output').location=(820,230)
        # Factory micrograin, recut at two frequencies.
        for node in list(a.tree.nodes):
            if node.type in ('TEX_NOISE','BUMP','MAP_RANGE'):a.tree.nodes.remove(node)
        fine=a.noise(3100,2.1,-1440,-230)
        mottle=a.noise(122,3.6,-1430,680)
        skin=a.noise(496,3.,-1460,210)
        base=a.color(mottle,'1B1D20','313539',-1060,640)
        rough=a.calc('MULTIPLY',mottle,.23,-1100,330)
        rough=a.calc('ADD',rough,.151,-860,340)
        tiny=a.bump(fine,.000018,.47,None,-1040,-40)
        micro=a.bump(skin,.000076,.55,tiny,-790,-110)
        if name=='Ribbed rubber':
            burnish=a.data('Polish',-1100,920)
            mask=a.data('RibMask',-1060,-685)
            phase=a.calc('MULTIPLY',a.data('RibPhase',-1490,-710),tau,-1230,-720)
            rib=a.calc('SINE',phase,None,-848,-620)
            height=a.calc('MULTIPLY',rib,mask,-600,-610)
            micro=a.bump(height,.000050,.66,micro,-285,-171)
            stress=a.data('Stretch',-1310,1480)
            patina=a.calc('MULTIPLY',stress,skin,-1090,1490)
            base=a.color(patina,base,'43474B',-860,1330)
            rubbed=a.color(skin,'3D4349','65696B',-902,1000)
            scuff=a.data('Scuff',-1060,1230)
            rubbed=a.color(scuff,rubbed,'989996',-620,1040)
            base=a.color(burnish,base,rubbed,-516,657)
            wipe=a.calc('MULTIPLY',burnish,-.071,-589,412)
            rough=a.calc('ADD',rough,wipe,-305,375)
            stretch=a.calc('MULTIPLY',patina,-.093,-255,1075)
            rough=a.calc('ADD',rough,stretch,53,654)
            recess=a.data('Rubber recess',-518,1722)
            base=a.color(recess,base,'141517',57,855)
            rough=a.calc('ADD',rough,a.calc('MULTIPLY',recess,.212,-204,1610),97,1510)
            sheen=a.calc('MULTIPLY',stress,.054,-378,1332)
            sheen=a.calc('ADD',sheen,.021,-155,1273)
        a.set('Base Color',base)
        a.set('Metallic',.014)
        a.set('IOR',1.55)
        a.set('Specular IOR Level',.43)
        a.set('Roughness',rough)
        a.set('Coat Weight',.19)
        a.set('Coat Roughness',.224)
        a.set('Normal',micro)
        a.set('Coat Normal',micro)
        a.set('Sheen Weight',sheen if name=='Ribbed rubber' else .037)
        a.set('Sheen Roughness',.49)

def retire_trim(prefixes):
    """Remove factory trim superseded by trim fitted to the flexed wrist."""
    old=[ob for ob in bpy.data.collections['QUERY'].objects if ob.name.startswith(tuple(PREFIX+'.'+tag for tag in prefixes))]
    data=list({ob.data for ob in old if ob.data})
    if old:bpy.data.batch_remove(ids=old)
    orphan=[d for d in data if not d.users]
    if orphan:bpy.data.batch_remove(ids=orphan)

def threads(k,label,splines,radius,m,h):
    """A batch of short, slightly uneven stitches. Input in mm."""
    cu=bpy.data.curves.new(PREFIX+'.'+label,'CURVE')
    cu.dimensions='3D'
    cu.bevel_depth=radius*.001
    cu.bevel_resolution=0
    cu.use_fill_caps=True
    cu.materials.append(m)
    for xyz in splines:
        sp=cu.splines.new('POLY')
        sp.points.add(len(xyz)-1)
        sp.points.foreach_set('co',[v for pt in xyz for v in (*(.001*np.asarray(pt)),1.)])
    return k._obj(label,cu,(0,0,0),(0,0,0),h)

def palm_surface(s,a,relief=0.):
    """Sections of the black bladder under the tension strap, in mm.
    +X on the back of the hand, thumb above the knuckles."""
    c,u=np.cos(a),np.sin(a)
    dorsal=(1+c)*.5
    t=blend((s-94)/61)
    shift=1.8+1.95*t
    r=41.5-13.3*t-3.45*bell((s-142)/9.85)
    width=52.+1.7*bell((s-116)/17)-1.8*t
    # Squared shoulders approaching the metacarpals.
    q=((np.abs(c)**2.52+np.abs(u)**2.52)**(-1/2.52)-1)*(.25+.75*t)+1
    x=shift+q*c*r
    z=width*q*u
    tips=blend((s-149)/25)
    v=(s-149)/25
    # Roll the rubber into the four sockets.
    scallop=np.cos(tau*(z-10.5)/24.7)
    tendon=1.45*scallop*dorsal**4*bell((s-155)/18)
    mask=blend((s-92)/11)*(1-tips)
    # Wrinkles at the wrist crease run into the tension web.
    fold=mask*(1.05*np.sin(5*a-.21*s)+.64*np.sin(10*a+.36*s)+.34*np.cos(1.5*a+s*.47))
    fold*=.75-.54*bell((s-139)/15)
    tension=0.
    for zc,yc,slant,depth in ((34,129,.53,1.94),(29,122,.49,1.42),
                               (9,96,-.45,1.61),(-21,104,.52,1.85),(-34,126,.16,1.28)):
        d=s-yc-slant*(z-zc)
        tension+=depth*bell((z-zc)/13)*(bell((d+2.)/2.8)-.92*bell((d-1.)/1.46))
    relief=relief+tendon+fold+tension*dorsal*mask
    x+=c*relief
    z+=u*relief
    dome=np.sqrt(np.maximum(.012,1-np.maximum(0,v)**1.57))
    x=x*dome-1.5*tips
    z=z*(1-.24*tips)+1.1*tips
    y=-s+1.8*np.sin(a+.41)*blend((s-91)/42)+tips*(2.35-3.2*scallop+8.5*np.maximum(0,-u)**3)
    return np.stack(np.broadcast_arrays(x,y,z),axis=-1)

def palm():
    s=np.linspace(81,174,PALM_ROWS)[:,None]
    a=tau*np.arange(PALM_AROUND)[None,:]/PALM_AROUND
    p=palm_surface(s,a)
    reset_mesh(part('Palm'),p)

def strap_point(t,a,h=1.42):
    s=142.4+15.3*t+1.45*np.sin(a+.6)+.42*np.sin(4*a-.8)
    loft=.24*np.sin(10*a+.1)*t+.22*np.cos(6*a+.71)*t
    return palm_surface(s,a,h+loft)

def gussets(k,h):
    """Short, stitched rubber gussets disappearing into the knuckle web."""
    edge=k.mat('Rubberised thread','303333',.022,.32,noise=1200,bump=.000052)
    # Dorsal lip from the binding into each crotch.
    for j,(z,x,l) in enumerate(((23.2,23.,30.5),(-2.7,24.5,27.6),(-26.,21.9,23.7))):
        def surface(t,u):
            w=5.52-2.54*t+1.15*np.cos(t*pi*2)
            return np.stack(np.broadcast_arrays(
                x-2.96*t-15.1*t**2-3.12*u*u+4.15*t*u+.63*np.cos(t*34+j+u),
                -148-l*t+3*u**2,z+u*w-1.8*j*t+.53*np.cos(4*t+j)),axis=-1)
        t=np.linspace(0,1,27)[:,None]
        u=np.linspace(-1,1,9)[None,:]
        strip=surface(t,u)
        back=strip[:,::-1,:].copy()
        back[:,:,0]-=9
        ob=k.mesh('Web gusset',[],[],mat('Hand bladder'),h)
        reset_mesh(ob,np.concatenate((strip,back),axis=1))
        seam=[]
        for side in (-1,1):
            for i in range(LACING_STITCHES):
                t=(i+np.array([.0,.38,.71]))*.092
                path=surface(t,.33*side)
                path[:,0]+=np.array([-.16,.28,-.17])
                seam.append(path)
        threads(k,'Web lacing',seam,.304,edge,h)
    # The broad saddle between the first digit and the ball of the thumb.
    rows=shared._iva_loft(k,'Thumb web',h,mat('Hand bladder'),[
        (-.013,-.108,.019,.021,.022),(-.026,-.126,.03,.017,.019),
        (-.035,-.141,.033,.013,.013),(-.043,-.15,.03,.009,.011),
        (-.052,-.157,.026,.005,.005)],reference=(0,0,1),steps=8,n=26,fold=.00135,cycles=2.32)
    k.tube('Web crease',[row[2] for row in rows[3:-2]],.00043,edge,h,res=0)

def black_web(k,h):
    """Soft selvedge, web and thread pass once over the four sockets."""
    retire_trim(('Box tack','Strap edge'))
    strap=part('Webbing')
    flex=k.empty('Web tension',(0,-.143,0),parent=h)
    keeper=k.empty('Strap seat',(0,.143,0),parent=flex)
    strap.parent=keeper
    a=tau*(np.arange(WEB_AROUND)/WEB_AROUND-.5)[None,:]
    # Turn both eased shoulders and bury the underside slightly into the skin.
    profile=[(-.52,-.14),(-.52,.51),(-.50,1.13),(-.47,1.40),(-.45,1.52),(-.426,1.34)]
    profile.extend((t,1.31+.083*cos(27*t)) for t in np.linspace(-.40,.40,13))
    profile.extend([(.428,1.42),(.454,1.52),(.48,1.34),(.50,1.14),(.526,.84),(.53,.37),(.53,-.23)])
    v=np.array(profile)
    t=v[:,0:1]
    p=strap_point(t,a,v[:,1:])
    reset_mesh(strap,p,solid=False)
    attribute(strap,'Warp',t*40+.1*np.sin(13*a))
    attribute(strap,'Weft',a*(564/tau)+.04*np.sin(15*a+4*t))
    stitches=[]
    # A dark reinforcing half-lap, the narrow blue cloth underneath it
    # visible for only a few cm over the base of the index.
    color=k.mat('Blue underlap','344F58',.035,.67,noise=2100,bump=.00014)
    for label,m,edge,height in (('Felt',color,.71,.63),('Turnback',mat('Woven strap'),.61,1.06)):
        aa=np.linspace(.32,1.19,38)[None,:]
        tt=np.linspace(.38,edge,6)[:,None]
        points=strap_point(tt,aa,height+.24*np.sin(aa*25)*tt)
        ob=k.mesh(label,[],[],m,keeper)
        reset_mesh(ob,points,close=False,solid=False)
        if label=='Turnback':
            attribute(ob,'Warp',tt*40+.07*np.sin(13*aa))
            attribute(ob,'Weft',aa*(564/tau)+.04*np.sin(15*aa+4*tt))
        k.tube('Cording',points[-1]*.001,.00039,m,keeper,res=0)
    for j in range(2):
        path=strap_point((-.46,.45)[j],a[0],1.48)
        k.tube('Selvedge',path*.001,.00029,mat('Seal'),keeper,cyclic=True,res=0)
        for i in range(WEB_STITCHES):
            u=(i-34)*.036
            r=np.linspace(u,u+.026,3)
            stitches.append(strap_point(.349*(1-2*j)+.007*cos(i*12.97),r,1.47))
    # Crossed tacks at the folded end and the short tail.
    for d in (-1,1):
        for i in range(X_STITCHES):
            u=np.linspace(i,i+.72,3)/X_STITCHES
            stitches.append(strap_point(d*(u-.5)*.67,.29+.48*u,1.48))
    threads(k,'Catch stitches',stitches,.132,mat('Seal'),keeper)
    woven=Finish(mat('Woven strap'))
    warp=woven.calc('MULTIPLY',woven.data('Warp',-1700,-480),tau,-1460,-480)
    weft=woven.calc('MULTIPLY',woven.data('Weft',-1700,-800),tau,-1460,-800)
    ridge=woven.calc('SINE',warp,None,-1250,-485)
    tooth=woven.calc('SINE',weft,None,-1250,-800)
    grain=woven.calc('MULTIPLY',ridge,tooth,-1040,-718)
    surface=woven.calc('ADD',grain,ridge,-830,-456)
    normal=woven.bump(surface,.000053,.65,None,-628,-470)
    woven.set('Normal',normal)
    woven.set('Sheen Weight',.16)
    woven.set('Sheen Roughness',.63)
    woven.set('Sheen Tint','878984')
    woven.set('Base Color',woven.color(woven.calc('ADD',grain,.56,-871,-898),'121517','26292A',-468,-692))
    return flex,keeper

def roller(k,keeper):
    """The steel buckle pinches a doubled-back end of the tape."""
    buckle=part('Buckle')
    buckle.parent=keeper
    buckle.location=strap_point(0.,-.084,2.1)*.001
    buckle.rotation_euler=(.037,.062,pi*.5-.11)
    # The original rollers pivot across the width of the strap.
    metal=mat('Chrome')
    shade=k.mat('Blued steel','5A615D',.88,.347,noise=860,bump=.000018)
    for o in buckle.children:
        if 'Keeper rail' in o.name:
            o.scale=(.84,1.07,1.16)
        if 'Roller' in o.name:
            o.scale.x=o.scale.y=1.03 if o.location.z>.004 else .84
            o.location.y=-.0024
    for side in (-1,1):
        # Cold-formed cheek and two flush rivets.
        k.box('Buckle flange',(side*.009,-.00194,0),(.00105,.00464,.0197),metal,buckle,bevel=.00041)
        for z in (-.007,.007):
            k.cyl('Spun head',(side*.00967,-.00231,z),.00135,.00054,shade,buckle,(0,pi/2,0),n=16,bevel=.00018)
    k.cyl('Knurled sleeve',(0,-.00242,.00698),.00203,.0151,metal,buckle,(0,pi/2,0),n=40,bevel=.00018)
    for i in range(N_KNURL):
        k.cyl('Knurl crest',(-.00738+.00030*i,-.00242,.00698),.002089,.00014,metal,buckle,(0,pi/2,0),n=18)
    k.tube('Scrape',[(-.0022,-.00429,.0078),(-.0013,-.00450,.00718),(.0002,-.00450,.00665)],
           .000104,shade,buckle)
    # The loose end behind the crossbar.
    k.box('End of web',(0,-.00042,-.008),(.0152,.00182,.0133),mat('Woven strap'),buckle,(.104,0,-.015),.00065)

def wrist(k,h):
    flex=k.empty('Cuff flex',(0,-.08,0),parent=h)
    socket=k.empty('Gauntlet',(0,.08,0),parent=flex)
    for o in list(h.children):
        if o.name.split('.')[1] in ('Wrist bearing','Spring lock','Spring screw','Cuff','French seam','Seam tape','Stitch','Folded hem','Name tape') or 'Stamped ' in o.name:
            o.parent=socket
    flex.rotation_euler.x=-.29
    return flex,socket

def cuff_xyz(s,a,h=0.):
    """Radius and shear of the gauntlet, in mm in the disconnect frame.
    Let the end nearest the hand stay seated as the cuff flexes down."""
    t=blend((s-17)/77)
    c,u=np.cos(a),np.sin(a)
    # Inward turn onto rubber at the front, into the blue connector aft.
    edge=blend((s-94.7)/2.65)
    lip=bell((s-94)/.92)+.68*bell((s-21)/1.48)
    drum=blend((s-15.2)/4.5)
    x=1.78*t
    rx=54.1+4.35*drum-14.43*t-3.10*edge
    rz=54.1+4.98*drum-5.*t-3.05*edge
    # Along the bias of the cloth. Each wrinkle is strongest on a small arc.
    # The sewn-on label keeps the panel beneath it under tension.
    panel=bell(np.sin((a-TAPE_ANGLE)*.5)/.143)*blend((s-21)/9)*(1-blend((s-82)/11))
    depth=1.-.96*panel
    r=0.
    axial=0.
    for j,(z,amplitude,phase,tilt) in enumerate(FOLDS):
        peak=z+5.75*np.cos(a+phase*.83)+tilt*np.sin(2*a-phase)+1.62*np.sin(5*a-phase)
        depth_scale=.26+.74*(.5+.5*np.sin(3*a+phase))**.87
        width=1.04+.19*np.sin(4*a+phase)
        d=(s-peak)/width
        side=(-1)**j
        r=r+amplitude*depth_scale*(.81*bell((d+side*4)/3.7)-.95*bell(d/1.88)+.5*bell((d-side*3.7)/3.2))
        axial+=side*depth_scale*1.85*bell((d+side*2.)/2.83)
    flutes=1.08*np.sin(7*a+.08*s)+.51*np.cos(12*a-.18*s)+.47*np.cos(14*a+.08*s)+.27*np.sin(26*a-.4*s)
    puckers=.31*np.cos(11*a+s*.56)*np.sin(a*14.-s*.28)+.19*np.sin(18*a+.77*s)
    cloth=blend((s-18)/11)*(1-blend((s-85)/11))
    # Short stress lines stop at the larger folds, leaving broad quiet panels.
    for side,start,length,offset,slant,height in (
            (.85,39, .31, 3.,-11.,1.42), (1.31,54,.46,-3.,8.,1.18),
            (.95,72,.31,2.,7.5,1.42), (.43,37,.30,4.,-16.,1.24),
            (1.99,68,.64,2.,-9.,1.38), (2.87,63,.35,1.,-19.,1.25),
            (-.77,44,.45,1.,12.,1.55)):
        line=s-start+slant*np.sin(a-side)+offset*np.cos(5*a)
        m=bell(2.*np.sin(.5*(a-side))/length)
        r+=m*height*(bell((line-2.)/2.)-.93*bell((line+.2)/1.22))
    # Pull the top bias panel into its shorter seam under the thumb.
    # An oblique fold forks into two darts towards the blue coupling.
    for angle,pos,extent,tilt,amp in ((1.46,58.,.39,-32.,2.42),
                                       (1.63,43.,.28,-21.,2.08),
                                       (1.16,32.,.33,25.,1.96)):
        center=s-pos+tilt*np.sin(a-angle)+2.4*np.sin(7*a+.41)
        segment=bell(2*np.sin((a-angle)/2)/extent)
        r+=amp*segment*(.89*bell((center+3.5)/3.5)-bell(center/2.25))
        axial+=.68*segment*bell((center-1.)/2.87)
    r=(r+flutes+puckers)*depth*cloth
    # Two turned bands and four uneven felled longitudinal seams.
    r+=.87*lip+.53*bell((s-24.)/1.35)+.43*bell((s-88.)/1.35)
    seams=0.
    for a0 in CUFF_SEAMS:
        w=54*np.sin((a-a0-.024*np.sin(s*.066+a0*3)-.00069*(s-53))*.5)*2.
        seams+=.96*bell(w/2.9)-.59*bell((w-2.1)/1.1)-.45*bell((w+2.15)/1.28)
    r+=seams*blend((s-17)/9)*(1-edge)+h
    x=x+c*(rx+r)
    z=u*(rz+r)
    y=-s+depth*cloth*axial+t*(1.81*np.sin(a+.45)+1.08*np.cos(3*a-2.7))
    # Unbend the front of the cuff at its permanent join to the bladder.
    arc=.29*blend((s-25)/65)
    return np.stack(np.broadcast_arrays(x,-80+(y+80)*np.cos(arc)-z*np.sin(arc),
                    (y+80)*np.sin(arc)+z*np.cos(arc)),axis=-1)

def cuff(k,socket):
    retire_trim(('French seam','Seam tape','Stitch','Folded hem','Name tape','Stamped '))
    ob=part('Cuff')
    s=np.linspace(15,97.35,CUFF_ROWS)[:,None]
    a=tau*(np.arange(CUFF_AROUND)/CUFF_AROUND-.5)[None,:]
    points=cuff_xyz(s,a)
    reset_mesh(ob,points)
    attribute(ob,'Warp',(s+.2*np.cos(8*a+.56*s))*2.22)
    attribute(ob,'Weft',a*128+.18*np.sin(12*a+s*.04))
    wear=.19*bell((s-92.)/5.3)+.14*bell((s-20)/3.7)
    wear=wear*(1+.48*np.cos(7*a-.27*s)+.18*np.sin(17*a+.48*s))
    wear+=.136*bell((s-86+7*np.cos(4*a))/9)*bell((a-.89)/.45)
    attribute(ob,'Edge wear',wear)
    # Fibres and traces of handling collect in the returning folds.
    radius=np.hypot(points[:,:,0],points[:,:,2])
    low=(np.roll(radius,8,axis=0)+np.roll(radius,-8,axis=0))*.5
    recess=np.clip((low-radius-.55)/4.5,0,1)*blend((s-21)/9)*(1-blend((s-82)/10))
    attribute(ob,'Fold interior',recess)
    # Pressure seam, cord inside and a narrow line of lock stitch outside.
    for b in (22.05,91.3):
        p=cuff_xyz(b,a[0],.15)
        k.tube('Bound cuff edge',p*.001,.00067,mat('Cotton tape'),socket,cyclic=True,res=0)
    thread=[]
    rng=np.random.default_rng(SEED)
    for b in (24,88.5):
        for j in range(CUFF_STITCHES):
            t=(j+np.array([.04,.78+rng.normal(0,.057)]))/CUFF_STITCHES*tau
            thread.append(cuff_xyz(b+rng.normal(0,.123),t,.28))
    for a0 in CUFF_SEAMS:
        s=np.linspace(20,93,CUFF_ROWS)
        a=a0+.024*np.sin(s*.066+a0*3)+.00069*(s-53)
        k.tube('French seam',.001*cuff_xyz(s,a,.24),.00046,mat('Cotton tape'),socket,res=0)
        for j in range(SEAM_STITCHES):
            s=22.3+(j+np.array([.06,.43,.83]))*2.92
            a=a0+.024*np.sin(s*.066+a0*3)+.00069*(s-53)+.052
            thread.append(cuff_xyz(s,a,np.array([.14,.34,.18])))
    threads(k,'Cuff lockstitch',thread,.215,mat('Topstitch'),socket)
    label(k,socket)

def tape_xyz(x,y,h):
    s=54.5-x+.025*y+.21*np.sin(y*.25)
    a=TAPE_ANGLE+(y+x*.132+.29*np.cos(x*.26+.5))/54.
    return cuff_xyz(s,a,h)

def label(k,socket):
    """Lightly skewed cloth tape. Warp the ink with the stitched garment."""
    import bmesh
    x=np.linspace(26,-26,62)[:,None]
    y=np.linspace(-8.45,8.45,16)[None,:]
    # Roll the edges back into the sleeve, away from grazing rays.
    h=.69-.6*blend((np.abs(x)-24.95)/1.1)-.57*blend((np.abs(y)-7.91)/.55)
    ob=k.mesh('Name tape',[],[],mat('Cotton tape'),socket)
    reset_mesh(ob,tape_xyz(x,y,h),close=False,solid=False)
    stitches=[]
    for side in (-1,1):
        for j in range(LABEL_STITCHES):
            t=(np.array([.03,.4,.81])+j)/LABEL_STITCHES
            stitches.append(tape_xyz(-25.+50*t,side*6.76,.89))
    threads(k,'Label thread',stitches,.183,mat('Topstitch'),socket)
    # Projected capital forms on non-planar cotton. The final mesh has
    # ordinary points and faces and needs neither a font nor a driver.
    ink=k.mat('Name ink','313330',0,.82,noise=1398,bump=.000051)
    # Uneven inking, the faintest pattern of buff fibre through the stamp.
    inked=Finish(ink)
    fibre=inked.noise(3675,2.9,-1122,-351)
    pits=inked.calc('SUBTRACT',fibre,.55,-907,-358)
    spots=inked.calc('MULTIPLY',pits,1.52,-690,-351)
    inked.set('Specular IOR Level',.18)
    inked.set('Base Color',inked.color(spots,'242521','857D70',-419,-395))
    font=k.text('Stencil former','ALDRIN',(0,0,0),.009,ink,socket,rot=(0,0,0))
    font.data.resolution_u=4
    old=font.data
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    mesh=bpy.data.meshes.new_from_object(font.evaluated_get(dg))
    mesh.name=PREFIX+'.Stamped ALDRIN'
    bpy.data.objects.remove(font,do_unlink=True)
    bpy.data.curves.remove(old)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=.000001)
    bmesh.ops.triangulate(bm,faces=bm.faces[:])
    bmesh.ops.subdivide_edges(bm,edges=bm.edges[:],cuts=3,use_grid_fill=True)
    bm.to_mesh(mesh)
    bm.free()
    uv=np.array([tuple(v.co)[:2] for v in mesh.vertices])*1000
    uv-=(uv.max(axis=0)+uv.min(axis=0))*.5
    x,y=(uv/np.ptp(uv,axis=0)*[42.1,9.06]).T
    X=x+.13*np.sin(y*.47+x*.52)
    Y=y+.19*np.cos(.51*x+.25)+.034*np.cos(2.5*x)
    letters=tape_xyz(X,Y,.83)
    mesh.vertices.foreach_set('co',np.asarray(letters*.001,dtype='f').ravel())
    mesh.update()
    k._obj('Stamped ALDRIN',mesh,(0,0,0),(0,0,0),socket)

def sleeve(k,gauntlet):
    elbow=k.empty('Fabric bend',(0,.014,0),parent=gauntlet)
    socket=k.empty('Sleeve socket',(0,-.014,0),parent=elbow)
    # Ease the forearm bend into the straight bore of the coupling.
    # Keep the tangent continuous where the first folds bunch up.
    profile=((.012,.051,.052),(.023,.057,.059),(.036,.061,.061),
             (.060,.066,.065),(.087,.066,.067),(.129,.072,.070),
             (.168,.076,.074),(.205,.079,.077),(.249,.082,.081),(.282,.080,.079))
    path=[]
    for y,r,w in profile:
        u=(y-.012)/.270
        x=u*u*(2.-u)
        path.append((-.080*x,y,-.093*x,r,w))
    rows=shared._iva_loft(k,'Suit forearm',socket,mat('Beta cloth'),path,
                          fold=.014,cycles=6.4,n=SLEEVE_AROUND,steps=SLEEVE_STEPS,seed=SLEEVE_PHASE)
    panel=part('Suit forearm')
    s=np.linspace(0,1,len(rows))[:,None]
    a=np.linspace(-pi,pi,SLEEVE_AROUND,endpoint=False)[None,:]
    attribute(panel,'Warp',s*626+.49*np.cos(8*a+21*s))
    attribute(panel,'Weft',a*153+.88*np.sin(14*a+s*19))
    attribute(panel,'Edge wear',.15*bell((s-.05)/.035)*(1+.51*np.sin(4*a+7*s)))
    for j in (3,4,18,37,38,57):
        k.tube('Flat fell',[row[j] for row in rows[::2]],.00078,mat('Cotton tape'),socket,res=0)
    for j in (16,18,55,59,111):
        k.tube('Stitched band',rows[j],.00086,mat('Cotton tape'),socket,cyclic=True,res=0)

    return elbow

def fabric():
    """Twill relief in garment coordinates. Slight wear where cloth turns
    over the bearing and where the edge of the gauntlet rides the glove."""
    cloth=mat('Beta cloth')
    n=Finish(cloth)
    n.bs.location.x=525
    n.tree.nodes['Material Output'].location.x=870
    warp=n.calc('MULTIPLY',n.data('Warp',-1580,-889),tau,-1330,-889)
    weft=n.calc('MULTIPLY',n.data('Weft',-1580,-1158),tau,-1330,-1158)
    x=n.calc('SINE',warp,None,-1100,-871)
    y=n.calc('SINE',weft,None,-1100,-1150)
    twill=n.calc('MULTIPLY',x,y,-860,-1082)
    threads=n.calc('ADD',twill,x,-619,-922)
    normal=n.bs.inputs['Normal'].links[0].from_socket
    texture=n.bump(threads,.000042,.53,normal,170,-596)
    n.set('Normal',texture)
    base_col=n.bs.inputs['Base Color'].links[0].from_socket
    rub=n.data('Edge wear',-1044,993)
    broad=n.noise(270,3.2,-815,936)
    tint=n.calc('MULTIPLY',rub,broad,-520,789)
    # Keep the cuff a warm, worn porcelain under the cooler window bounce.
    # Preserve the cotton tape and stamped name as separate finishes.
    dye=n.color(.46,base_col,'A08D72',-368,405)
    inner=n.data('Fold interior',-855,1265)
    deposit=n.calc('MULTIPLY',inner,.36,-551,1187)
    tint=n.calc('ADD',tint,deposit,-354,1015)
    n.set('Base Color',n.color(tint,dye,'847B68',-140,640))
    n.set('Sheen Weight',.092)
    n.set('Sheen Roughness',.585)

def bearing(k,socket):
    """Recess the lock button on one side, seat screws in dark shoulders.
    Two fine steps in the lathe turning split the reflection on the blue."""
    blue=mat('Anodized wrist')
    chrome=mat('Chrome')
    dark=mat('Seal')
    k.cyl('Inner seal',(0,-.01068,0),.05638,.00058,dark,socket,(pi/2,0,0),n=96,bevel=.00009)
    k.cyl('Retaining shoulder',(0,-.002,0),.05772,.00085,blue,socket,(pi/2,0,0),n=96,bevel=.00018)
    k.cyl('Bearing rebate',(0,.00526,0),.05655,.00045,dark,socket,(pi/2,0,0),n=96,bevel=.000094)
    # Index the disconnect so the front catch sits between the two main seams.
    catches=k.empty('Catch register',(0,0,0),(0,-BEARING_ANGLE,0),socket)
    for j in range(N_TABS):
        suffix='.%03d'%j if j else ''
        tab=part('Spring lock'+suffix)
        pin=part('Spring screw'+suffix)
        tab.parent=pin.parent=catches
        a=j*tau/N_TABS
        axis=Vector((cos(a),0,sin(a)))
        inset=.00068 if j==1 else 0
        if inset:
            tab.data=tab.data.copy()
            tab.data.materials[0]=k.mat('Dull blue','1B3960',.58,.41,noise=261,bump=.000014)
            tab.location-=axis*inset
            pin.location-=axis*inset
        # Registered steel spring head, with a lightly rubbed edge.
        k._bevel(pin,.00017)
        seat=Vector((0,-.005,0))+axis*(.05950-inset)
        k.cyl('Spring seat',seat,.00372,.00044,dark,catches,pin.rotation_quaternion,n=32,bevel=.00016)
        k.cyl('Recess lip',seat+axis*.00023,.00292,.00054,chrome,catches,pin.rotation_quaternion,n=28,bevel=.00019)
        k.cyl('Spring cap',pin.location+axis*.00093,.00228,.00044,chrome,catches,pin.rotation_quaternion,n=24,bevel=.00014)
        k.cyl('Tool dimple',pin.location+axis*.00114,.00073,.00009,dark,catches,pin.rotation_quaternion,n=6)
        k.box('Keeper slot',axis*(.05949-inset)+Vector((0,-.00075,0)),(.00052,.002,.010),dark,catches,(0,-a,0),.00021)
    # Irregular satin anodising on top of the circumferential tool marks.
    uv=blue.node_tree.nodes.new('ShaderNodeTexCoord')
    uv.location=(-1550,246)
    n=Finish(blue)
    ripple=n.noise(272,3.1,-1260,300)
    rough=n.calc('MULTIPLY',ripple,.16,-989,302)
    n.set('Roughness',n.calc('ADD',rough,.174,-699,302))
    n.set('Base Color',n.color(ripple,'103364',shared.IVA_COUPLING_BLUE,-437,508))
    grain=n.noise(2180,2.9,-1130,-12)
    n.set('Normal',n.bump(grain,.000012,.53,None,-695,-123))

def squeeze(x,y,z):
    """Return local displacements in mm. One continuous compression field
    for the cuff cotton, piping, stitches, tape and ink. Fade at rigid ends."""
    a=np.arctan2(z,x)
    s=-y
    for i in range(3):
        u=.29*blend((s-25.)/65.)
        s=80-(y+80)*np.cos(u)-z*np.sin(u)
    load=blend((s-23)/17.)*(1-blend((s-69)/16.))
    load*=.24+.72*(.5+.5*np.cos(a-.89))**2
    arch=s-52.+6.67*np.cos(2*a+1.)+1.83*np.sin(4*a-6.)
    load*=1.-.91*bell(2.*np.sin(.5*(a-TAPE_ANGLE))/.185)
    dr=(1.24*bell((arch+7.5)/6.3)-1.57*bell(arch/3.5)+.85*bell((arch-5.7)/3.5))
    dr+=.51*np.sin(.42*s-1.63*np.sin(4*a))
    dr*=load
    # Folds bunch, then roll back with the relaxation of the grasp.
    slide=1.38*load*np.sin(a-.47)
    dy=load*(1.18+.73*np.sin(.3*arch+1.71))
    return np.stack((dr*np.cos(a)-slide*np.sin(a),dy,dr*np.sin(a)+slide*np.cos(a)),axis=1)

def tendon(x,y,z):
    # Stretch at the base of the first metacarpal, between cloth and strap.
    u=blend((-y-98.)/8.)*(1-blend((-y-124.)/8.))*blend((x-11.)/16.)
    u*=bell((z-19.)/32.)
    d=y+119.+.53*(z-34.)
    return np.stack((u*(1.29*bell((d-4.7)/5.3)-.8*bell(d/2.5)),.65*u,-.82*u),axis=1)

def yield_under_load(socket):
    """A little travel within the fabric, independent of the bone motion.
    The palm feels the press first. The stiff cloth follows it fractionally."""
    trim=('Cuff','Bound cuff edge','Cuff lockstitch','French seam',
          'Name tape','Label thread','Stamped ALDRIN')
    soft=[child for child in socket.children if child.name.split('.')[1] in trim]
    for ob in [part('Palm')]+soft:
        palm=ob==part('Palm')
        key=shape(ob,'Metacarpal' if palm else 'Bunch')
        co=np.empty(len(key.data)*3,dtype='f')
        key.data.foreach_get('co',co)
        move=tendon if palm else squeeze
        co+=.001*move(*(co.reshape((-1,3)).T*1000)).ravel()
        key.data.foreach_set('co',co)
        for j,(fr,cap) in enumerate(KEYS):
            strength=TAP_LOADS[j]
            for t,force in ((-2.64,0),(-.89,.51),(0,1.),(.65,.82),(2.36,0)):
                key.value=force*strength
                key.keyframe_insert('value',frame=fr+t+(.14 if palm else .57))
        base.clock(ob.data.shape_keys)

def form_pose(f,table):
    """Solve for the base of the index in Panel 4 space. The moving cap
    and both of the glove's contact profiles are independent of the wrist."""
    at,key=min(KEYS,key=lambda kv:abs(f-kv[0]))
    df=abs(f-at)
    pos=interpolate(f,table)
    if df<=CAP_HALF:
        pos.y=base.KEYS[key][1]+base.KEY_TRAVEL*ease(1-df*.5)
    yaw,tilt,roll=interpolate(f,SWING)
    turn,pitch,sweep=interpolate(f,TURN)
    R=Matrix.Rotation(radians(turn),3,'Y')@Q@Euler((radians(pitch),0,radians(sweep))).to_matrix()
    W=R@Euler(tuple(map(radians,(tilt,roll,yaw)))).to_matrix()
    load=ease(1-df/PRESS_HALF)
    # Compensate for the rolling contact on the spherical end and elastic
    # deflection across the two bellows.
    pad=PAD+CROWN_RADIUS*(R.transposed()@Vector((0,1,0))-N)
    pivot=part('Index').location
    wrist=-(W@pivot)-R@(pad-pivot)+Vector((0,PRESS*load,0))
    return pos,W,lifted_index(f,R),wrist,at,load

def arm_motion(frames,states,flex,elbow):
    """The end of the sleeve follows a low-pass version of the elbow
    trajectory. Distribute the residual turn across the soft cuff and arm."""
    turns=[]
    pivots=[]
    distal=[]
    shaft=Vector((-.08,.268,-.093))
    local=Vector((0,.094,0))+shaft
    times=np.array(frames)
    for f,(pos,W,R,wrist,at,load) in zip(frames,states):
        yaw,tilt,roll=interpolate(f-.82,SWING)
        turn=Euler((-.29+radians(.35*tilt),.02,radians(.29*yaw))).to_matrix()
        before=pos+wrist+W@flex.location
        distal.append(before+W@turn@local)
        turns.append(turn)
        pivots.append(before)
    distal=np.array(distal)
    flex.rotation_mode='QUATERNION'
    elbow.rotation_mode='QUATERNION'
    for j,f in enumerate(frames):
        W=states[j][1]
        # Half a frame of drag, with the distal folds arriving later.
        d=times-f+.62
        q=np.exp(-.5*(d/2.85)**2)
        aim=Vector(q@distal/q.sum())
        v=W.transposed()@(aim-pivots[j])
        turn=turns[j]
        bias=(turn@local).rotation_difference(v)
        cuff=Quaternion().slerp(bias,min(.385,.038/max(1e-6,bias.angle)))
        solution=cuff@turn.to_quaternion()
        flex.rotation_quaternion=solution
        flex.keyframe_insert('rotation_quaternion',frame=f)
        direction=solution.inverted()@v-Vector((0,.094,0))
        dq=shaft.rotation_difference(direction)
        elbow.rotation_quaternion=Quaternion().slerp(dq,min(.93,.118/max(1e-6,dq.angle)))
        elbow.keyframe_insert('rotation_quaternion',frame=f)

def follow(f,table,rest,load):
    """Lacing tightens a fraction late. Different relaxation at each joint."""
    buckle=part('Buckle')
    tug=part('Web tension')
    drag=interpolate(f-.62,table)-interpolate(f,table)
    tug.rotation_euler=(drag.z*.49,drag.x*.37+.0078*load,drag.y*.32)
    tug.keyframe_insert('rotation_euler',frame=f)
    buckle.location=rest+Vector((drag.y*.01,drag.y*.026,drag.x*.012-.00021*load))
    buckle.keyframe_insert('location',frame=f)
    for j,(name,*_) in enumerate(CURL):
        lag=(.12,.34,.48)[j]
        df=min(abs(f-lag-t) for t,key in KEYS)
        relax=1.-ease(1.-df/2.57)
        finger=part(name)
        swing=.005*(j+1)*sin(f*.36-.56*j)
        finger.rotation_euler=(.004*relax+.04*drag.y,.0035*cos(f*.41-j*.27),
                               .008*relax+swing*.35)
        finger.keyframe_insert('rotation_euler',frame=f)
    thumb=part('Thumb')
    thumb.rotation_euler=(-.017*(1.-load),drag.z*.56,-.021*(1.-load)+.013*sin(f*.22))
    thumb.keyframe_insert('rotation_euler',frame=f)

def spring_tangents(target):
    """Match the cubic DSKY spring through the shutter interval. Automatic
    handles would borrow speed from the much faster free-space reach and
    briefly push the fingertip through the key between samples."""
    fc=target.animation_data.action.fcurves.find('location',index=1)
    step=1./(3.*SUBSTEPS)
    for pt in fc.keyframe_points:
        f,y=pt.co
        at=min(KEYS,key=lambda item:abs(f-item[0]))[0]
        if abs(f-at)>CAP_HALF:continue
        u=(f-at)*.5
        velocity=-3.*base.KEY_TRAVEL*u*(1.-abs(u))
        pt.handle_left_type=pt.handle_right_type='FREE'
        pt.handle_left=(f-step,y-step*velocity)
        pt.handle_right=(f+step,y+step*velocity)
    fc.update()

def animate(k,h,flex,elbow,padkeys):
    anchor=k.empty('Face',base.guide_pt((0,0,0)),P.to_euler())
    target=k.empty('Touch',parent=anchor)
    h.parent=target
    h.rotation_mode='QUATERNION'
    index=part('Index')
    index.rotation_mode='QUATERNION'
    table=pose_table()
    rest=part('Buckle').location.copy()
    frames=[x/SUBSTEPS for a,b in ACTIVE for x in range(SUBSTEPS*a,SUBSTEPS*b+1)]
    states=[form_pose(f,table) for f in frames]
    for f,(pos,W,R,wrist,at,load) in zip(frames,states):
        target.location=pos
        target.keyframe_insert('location',frame=f)
        for j,padkey in enumerate(padkeys):
            padkey.value=load if j==int(at==KEYS[0][0]) else 0
            padkey.keyframe_insert('value',frame=f)
        h.rotation_quaternion=W.to_quaternion()
        index.rotation_quaternion=(W.transposed()@R).to_quaternion()
        h.location=wrist
        h.keyframe_insert('location',frame=f)
        h.keyframe_insert('rotation_quaternion',frame=f)
        index.keyframe_insert('rotation_quaternion',frame=f)
        follow(f,table,rest,load)
    arm_motion(frames,states,flex,elbow)
    # These are point constraints on the moving pad datum. The geometry in
    # fingertip() supplies the actual contact area in the deformed mesh.
    for f,key in KEYS:
        pt=base.guide_pt(base.KEYS[key])+P@Vector((0,base.KEY_TRAVEL,0))
        contact.pin(target,target=pt,frames=(f,f))
    spring_tangents(target)
    # Between two samples of a loaded joint, advance flexion and its wrist
    # correction together. Isolated auto tangents can pull the pad off the cap.
    for block in (h,index,part('Moulded finger').data.shape_keys):
        for fc in block.animation_data.action.fcurves:
            for pt in fc.keyframe_points:
                if any(-CAP_HALF<=pt.co.x-f<CAP_HALF for f,_ in KEYS):
                    pt.interpolation='LINEAR'
            fc.update()
    base.clock(target,h,*h.children_recursive,part('Moulded finger').data.shape_keys)

def build():
    with base.collection('QUERY'):
        k=shared._Kit(PREFIX)
        h=shared.iva_glove('QUERY_G',right=False,grip=False,surname='ALDRIN')
        curled()
        thumb()
        pad=fingertip()
        rubber()
        palm()
        gussets(k,h)
        _,keeper=black_web(k,h)
        roller(k,keeper)
        flex,socket=wrist(k,h)
        cuff(k,socket)
        elbow=sleeve(k,socket)
        bearing(k,socket)
        fabric()
        yield_under_load(socket)
        animate(k,h,flex,elbow,pad)
