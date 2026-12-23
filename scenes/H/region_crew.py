"""White Team. S2 only. The gallery is at local +Y of each rest rig, left arm at +X.
All figures use the licensed CMU clips chosen in contracts.json, via people.add.

Gallery performance
    LISTEN sets the beats. STANCES sets the resting posture and prop contacts.
    RESPONSES adds the torso and head turns. All angles are degrees.
    Performance fits each take and bakes the bone actions. The upright
    armature object is stationary and carries its own chair if seated.
    adjust_kit refits the licensed short-sleeve belted figure. The vertex
    ranges apply specifically to this kit. Clothing uses the same rest frame.
    The continuous sleeves, forearms and leads use keyed shapes. Nothing
    needs Python after build. All dimensions are metres in rig space unless
    a measurement comes from base, which is in world metres.
"""
import sys
import json
import bpy
import base, shared
from mathutils import Matrix, Vector, Quaternion, Euler
import math
from math import sin, cos, pi, radians
import random

SEED = 19690720
N_SEATED = 21
N_OBSERVERS = 1
N_HEADSETS = N_SEATED + N_OBSERVERS
LISTEN = {'GUIDO': (6,19), 'FLIGHT': (22,37), 'CAPCOM': (35,50), 'RUST': (30,51)}

# Variations are attached to people rather than to geometry order. A single
# receiver on the right is common, with some left-hand sets among the ranks.
WATCH = {'RUST','CAPCOM','CAP_M','FAO','RETRO','MGR','FLIGHT'}
CREASE = {'CAP_L','CAPCOM','SURGEON','PROCED','GUIDO','AFLIGHT','DIR','OPS'}
DROOP = {'FIDO','CAP_M','NETWORK','MGR','CONTROL'}
PARTING = {'CAPCOM','RETRO','INCO','FLIGHT','RUST','DIR','FAO'}
CROWN = {'SURGEON','MGR','CAP_M','FIDO','PROCED','OPS'}
RECEDING = {'SURGEON','INCO','PAO'}
TROUSERS = {'CAP_L','RUST','NETWORK'}
CROSSOVER = {'CAP_L','RUST','OPS','TELMU','FAO','MGR'}
ASKEW = {'CAP_M','GUIDO','PAO','GNC'}
REPAIR = {'RUST','AFLIGHT'}
SOFT = {'CAP_L','NETWORK','MGR'}
LEFT_EAR = {'FIDO','GUIDO','AFLIGHT','CAP_L','PROCED','DIR','TELMU','NETWORK'}
PENCIL_AXIS = Vector((.876,.205,.436)).normalized()
X_AXIS = Vector((1,0,0))
Y_AXIS = Vector((0,1,0))

HC=Vector((0.,-.020,1.652))
HAIR_COLOURS=('291B13','241A17','433329','766A61','251C17','40332B','2A1C15',
              '211916','433832','735D44','423633','261D1A','58514F','181412',
              '50483E','4D352D','3E3530','453D35','4C3126','504543','211C1B','30201A')

# Full-body overlay on the supplied clips. In these rigs +pitch tips one forward,
# +bank tips left, +azimuth looks left. Keep the ear movement and the shrug from
# the captured action, without the turn to a neighbour or the slide in the chair.
# Resting pitches & banking of chest and head, look, and hand supports L/R.
# T = laminate, K = control reach, S = lap, C = near chin, H = ear, P = pencil.
STANCES = {
    'RETRO':   (35, 6, 18, 6, 14, 'ST'),
    'FIDO':    (7, -11, -6, -3, -12, 'TS'),
    'GUIDO':   (19, -7, 4, 1, -12, 'HT'),
    'SURGEON': (33,  8, 27,  4, 11, 'TC'),
    'CAP_L':   (29, -13, 18, -6, 13, 'HK'),
    'CAP_M':   (46, -8, 34, 9, 7, 'CT'),
    'CAPCOM':  (21, 6, 7, 3, 9, 'TP'),
    'EECOM':   (18, 10, 4, -2, -14, 'TS'),
    'GNC':     (35, 7, 27, 10, 10, 'TK'),
    'TELMU':   (28, -3,  4, -4, -4, 'TT'),
    'CONTROL': (3, 9, -12, 6, 12, 'SS'),
    'INCO':    (24, -11, -3, 2, 11, 'TS'),
    'PROCED':  (38, -5, 30, 8, 12, 'KS'),
    'AFLIGHT': (23, -9, -4, -4, -7, 'TK'),
    'FLIGHT':  (16, 6, -5, 7, 7, 'TT'),
    'FAO':     (32, 8, 16, -7, -7, 'KH'),
    'NETWORK': (24, -8, 9, -10, 12, 'ST'),
    'PAO':     (41, 7, 35, 9, 13, 'CT'),
    'OPS':     (37, 9, 25, 7, 13, 'TK'),
    'MGR':     (29, 10, 16, -4, -13, 'TH'),
    'DIR':     (28, -5,  2, -8,  9, 'ST'),
    'RUST':    (46, -8, 37, 4, 9, 'BD')
}
# amount of attention, in degrees. These are single impulses, never a nod cycle.
RESPONSES = {
    'GUIDO': (19, 16, 8, 16, 9, 12),
    'FLIGHT':(21,-16,-6, 19,-9,-15),
    'CAPCOM':(19,-13,-6, 20,-10,-12),
    'RUST':  (13,  9, 5, 12, 7,  8)
}
# The thenar pad clears the raised voice paddle even at full extension.
PENCIL_WRIST=Vector((.109,-.096,.071))
CHAIR_GRIP=Vector((.207,-.263,base.CHAIR_BACK+.0443))
Z_AXIS = Vector((0,0,1))
ANIM_END = base.FRAMES['S2']
N_SAMPLES = ANIM_END+2

# These listeners change their bearing just once. The smaller movement
# finishes before the next operator replies, leaving the last cue alone.
GLANCES={'GNC':(2,18,-8.,-5.),'INCO':(10,29,7.,-4.),'CAP_M':(20,35,-10.,-6.)}

def place_people():
    import people
    for block, first in base.people_batches():
        people.add(block, shot='S2', frame_start=first, frame_end=216)
    bpy.context.scene.frame_set(1)
    arms = {a['people_role']:a for a in people.people_of() if a['people_role'] in base.CREW}
    for role in base.CREW:
        arm = arms[role]
        body = arm.children[0]
        prefix = 'CREW_' + role
        arm.name = prefix + '_Rig'
        arm.data.name = arm.name
        arm.animation_data.action.name = prefix + '_' + arm['people_action']
        body.name = prefix + '_Body'
        body.data.name = body.name
        for m in body.data.materials:
            m.name = prefix + '_' + m.name.rsplit('_',1)[-1]
        if role == 'RUST':
            continue
        root = bpy.data.objects.get('SEATS_Root_' + role)
        chairs = [root] if root else [o for o in bpy.data.objects if o.name.startswith('PROXY_SEATS_'+role+'_')]
        for seat in chairs:
            seat.parent = arm
            seat.matrix_parent_inverse = arm.matrix_world.inverted()
    if len(arms)!=N_HEADSETS:
        print("CREW expected %d roles and found %d" % (N_HEADSETS,len(arms)))
    return arms


def xyz(x=0, y=0, z=0):
    return Euler(tuple(radians(i) for i in (x,y,z))).to_matrix()

def ease(x):
    x = max(0., min(1., x))
    return (3.-2.*x)*x*x

def set_curve(fc, vals):
    k = fc.keyframe_points
    k.clear()
    k.add(len(vals))
    k.foreach_set('co', [f for i,v in enumerate(vals) for f in (i,v)])
    k.foreach_set('interpolation',[1]*len(vals))
    fc.update()

def axis_frame(axis, across):
    u=axis.normalized()
    w=u.cross(across).normalized()
    return Matrix((u,w.cross(u),w)).transposed()

def rotate_axis(axis, across, to, guide):
    return axis_frame(to,guide) @ axis_frame(axis,across).transposed()

def hinge(start, end, pole, a, b):
    """Elbow/knee circle, choose the point nearest the desired bend direction."""
    reach=end-start
    length=max(abs(a-b)+.00001,min(reach.length,a+b-.00001))
    x=reach.normalized()
    u=(length*length+a*a-b*b)/(2*length)
    h=math.sqrt(max(0.,a*a-u*u))
    bend=pole-start
    return start+x*u+(bend-x*bend.dot(x)).normalized()*h

def supported(start,end,pole,a,b,height,sign):
    # Intersection of the two link spheres with the writing shelf. If a
    # reach cannot quite sit flat choose the elbow closest to that plane.
    joint=hinge(start,end,pole,a,b)
    if joint.z>=height:
        return joint
    axis=(end-start).normalized()
    centre=start+axis*axis.dot(joint-start)
    radius=(joint-centre).length
    up=(Z_AXIS-axis*axis.z).normalized()
    tangent=axis.cross(up)
    x=max(-radius,min(radius,(height-centre.z)/max(.001,up.z)))
    y=math.sqrt(max(0.,radius*radius-x*x))
    candidates=[centre+up*x+tangent*d for d in (y,-y)]
    def score(j):
        return (j-pole).length+2*max(0,.232-sign*j.x)
    return min(candidates,key=score)

def chair_grip():
    """Adapt the observer's planted palm to the height and rake of the padded
    back, near its right end. Only evaluated at build time. Use the specified
    back height with placeholder furniture."""
    root=bpy.data.objects.get('SEATS_Root_CAPCOM')
    if not root: return CHAIR_GRIP
    import numpy as np
    deps=bpy.context.evaluated_depsgraph_get()
    chair=Matrix.Translation(base.chair('CAPCOM'))@Matrix.Rotation(base.heading('CAPCOM'),4,'Z')
    data=[]
    for child in root.children_recursive:
        if child.type!='MESH': continue
        mesh=child.evaluated_get(deps)
        if not mesh.data.polygons: continue
        pose=chair.inverted()@mesh.matrix_world
        # Skip wheels and the support, and any parts clear of the grip.
        bounds=np.array([list(pose@Vector(v)) for v in mesh.bound_box])
        if bounds[:,2].max()<base.CHAIR_BACK-.069 or bounds[:,0].max()<.14: continue
        inv=pose.inverted_safe()
        axis=inv.to_3x3()@(-Z_AXIS)
        for x in (.158,.174,.187):
            for j in range(32):
                y=-.29+.005*j
                start=inv@Vector((x,y,base.CHAIR_BACK+.080))
                hit,point,*_=mesh.ray_cast(start,axis)
                if hit:
                    h=(pose@point).z
                    if base.CHAIR_BACK-.069<h<base.CHAIR_BACK+.04:
                        data.append((y,h))
    if not data: return CHAIR_GRIP
    pts=np.asarray(data)
    z=float(np.percentile(pts[:,1],95))
    crown=float(np.median(pts[pts[:,1]>z-.006,0]))
    front=float(np.max(pts[pts[:,1]>z-.035,0]))
    # Allow for fingers hooking over the front of a thick pad.
    y=max(crown-.058,front-.087)
    # Lower the palm onto the welt. The locked hands and stance persist
    # even as the shoulder bearing his weight tips over the chair.
    return CHAIR_GRIP+Vector((0.,max(-.044,min(.034,y-CHAIR_GRIP.y)),z-base.CHAIR_BACK-.001))


class Performance:
    def __init__(self,arm,i,grip):
        self.grip=grip
        import numpy as np
        from closeup import perform
        self.role=role=arm['people_role']
        self.rust=role=='RUST'
        self.arm=arm
        self.to_local=arm.matrix_world.inverted()
        self.scale=arm.scale.x
        self.index=i
        self.seed=SEED + i*149
        r=random.Random(self.seed)
        self.variation=r.uniform(-1.,1.)
        self.bank=r.uniform(-3,3)
        self.bones=arm.data.bones
        self.rest={b.name:b.matrix_local.to_3x3() for b in self.bones}
        self.inv={n:R.transposed() for n,R in self.rest.items()}
        self.parents={b.name:b.parent.name if b.parent else None for b in self.bones}
        self.fc={}
        for c in arm.animation_data.action.fcurves:
            self.fc.setdefault((c.group.name,c.data_path.split('.')[-1]),[]).append(c)
        # Captured rotation in armature coordinates, re-centred on the shot.
        self.record=[self.capture(f) for f in range(N_SAMPLES)]
        # Fit a chair swivel and re-place the actual feet on the tier.
        self.feet=self.place_feet()
        self.reference=self.record[20]
        self.motion=[]
        self.breath=perform.breathing(N_SAMPLES,amp=.58,fps=base.FPS,
                    per_minute=r.uniform(11.,19.),seed=self.seed,hold=[(46+r.randrange(8),N_SAMPLES)])
        self.hand_jitter=perform.corrections(N_SAMPLES,amp=.67,seed=self.seed,regrips=.26)[0]
        if role in LISTEN:
            a,b=LISTEN[role]
            envelope=np.array([ease((f-a)/(b-a-2))*1.053-.053*ease((f-b+3)/6.) for f in range(N_SAMPLES)])
            self.lean=envelope+perform.anticipation(envelope,amp=.6)
            self.dip=perform.shift(envelope,1.6)+perform.follow_through(envelope,amp=.55,link=1)
        else:
            self.lean=self.dip=np.zeros(N_SAMPLES)
        self.targets={s:self.wrist_support(s,r) for s in ('L','R')}
        self.seat_bias=r.uniform(-.015,.014)
        self.seat_bias+=dict(CAPCOM=.030,GUIDO=.011,CAP_M=.039,PROCED=.032,SURGEON=.016,DIR=.006).get(role,0.)
        self.worst=0.
        for f in range(N_SAMPLES):
            self.pose(f)
        if self.worst>.0001:
            print('CREW %s reach short by %.1f mm'%(role,1000*self.worst))
        self.set_wrist_angles()
        self.bake()

    def set_wrist_angles(self):
        # Resting palms turn in along the forearm. Set it once, partway
        # between the lean and the upright position. No sliding on the desk.
        for s in ('L','R'):
            if self.targets[s][0] not in ('T','K'): continue
            b='forearm.'+s
            c='hand.'+s
            mean=sum(((H[c]-H[b]) for R,H in self.motion),Vector())
            mean.z=0.
            axis=(self.bones[c].tail_local-self.bones[c].head_local).normalized()
            hand=self.motion[0][0][c]@axis
            direction=mean.normalized()*.71+.29*hand
            direction.z=hand.z
            pose=rotate_axis(axis,Y_AXIS,direction,Z_AXIS.cross(direction))
            for R,H in self.motion:
                R[c]=pose

    def capture(self,f):
        # The clips in one desk take contain a very large sideways body swing.
        # Work on rotations in the rest axes so the extremities can be pinned.
        out={None:Matrix.Identity(3)}
        for n in self.rest:
            q=Quaternion([c.evaluate(f) for c in self.fc[n,'rotation_quaternion']])
            out[n]=out[self.parents[n]] @ self.rest[n] @ q.normalized().to_matrix() @ self.inv[n]
        return out

    def place_feet(self):
        result={}
        k=self.index
        for s,i in (('L',1),('R',-1)):
            side='.'+s
            yaw=10+7*sin(3.1*k+.6*i)
            captured=self.record[3]['foot'+side]
            if self.rust:
                # Stance straddles the return aisle, left foot just ahead of right.
                foot=Vector((.154*i-.031,-.063 if i>0 else .081,.085))
                yaw=14 if i>0 else 22
            else:
                knee_plane=.012*i if self.role!='CAP_L' else .029*i
                theta=radians(9+yaw*.43)
                forward=.40+.095*cos(1.36*k+1.8*i)
                foot=Vector((i*(.09+forward*sin(theta))-.02*sin(k)-knee_plane,-forward,.085))
            orient=xyz(0,0,i*yaw+.15*math.degrees(captured.to_euler().z))
            result[s]=(foot,orient)
        return result

    def wrist_support(self,side,r):
        role=self.role
        style=STANCES[role][-1][int(side=='R')]
        sign=1 if side=='L' else -1
        x=sign*r.uniform(.059,.132)
        y=r.uniform(-.497,-.397)
        if style=='S':
            return style, Vector((sign*.15,-.234,.596))
        if style=='H' or style=='C':
            # Preserve the original draw for the opposite writing wrist.
            if role=='CAP_L' and side=='L': r.random()
            return style, None
        if style=='K':
            y=r.uniform(-.562,-.505)
            x*=1.29
        # Reach ahead of the put-down elbow at the end of the lean.
        if style=='T':
            if role=='FLIGHT':
                x,y=(.082,-.482) if side=='L' else (-.114,-.546)
            if role in ('TELMU','GNC','OPS','NETWORK','DIR','PAO','MGR'):
                y-=.094 if role in ('TELMU','GNC','DIR') else .048
            if role in ('CAPCOM','GUIDO','CAP_M'): y-=.042
        if style=='P':
            return style,None
        if style=='B':
            a=base.heading('CAPCOM')
            support=Vector(base.chair('CAPCOM'))+xyz(0,0,math.degrees(a))@self.grip
            return style,self.to_local@support
        if style=='D':
            return style,self.to_local@Vector(base.local('CAPCOM',.715,base.DESK_FRONT-.022,base.DESK+.04955))
        z=base.DESK+.041+r.uniform(-.003,.012)
        return style,Vector((x,y,z))/self.scale

    def solve_legs(self,R,H,s,i):
        # Correct the overly broad sideways turn in desk_c and the aisle knee
        # in desk_b. Heels and balls of both soles remain fixed in tier space.
        a,b,c,d=(n+'.'+s for n in ('thigh','shin','foot','toe'))
        start=H[a]
        foot,angle=self.feet[s]
        axis=Vector((0,0,-1))
        pole=Vector((.193*i,-.47,.435)) if not self.rust else Vector((.19*i,-.42,.41))
        joint=hinge(start,foot,pole,self.bones[a].length,self.bones[b].length)
        across=Vector((1,0,0))
        R[a]=rotate_axis(axis,across,joint-start,angle@across)
        R[b]=rotate_axis(axis,across,foot-joint,angle@across)
        R[c]=R[d]=angle
        H[b],H[c],H[d]=joint,foot,foot+angle@(self.bones[d].head_local-self.bones[c].head_local)

    def solve_arms(self,R,H,f,s,i):
        a,b,c=(n+'.'+s for n in ('upper_arm','forearm','hand'))
        style,target=self.targets[s]
        start=H[a]
        # Pole is just outside the armrest. Hands working on the ledge are
        # planted as the upper body travels past them. Bend toward the elbow.
        pole=Vector((i*(.280+.037*sin(self.index*3+i)),-.268,.774))
        hand=Vector((-i*.36,-1,-.035))
        if style=='K':
            hand=Vector((-i*.16,-1,.12))
            pole.y=-.249
            pole.x*=1.15
        if style in ('H','C'):
            ear=style=='H'
            if ear:
                # The heel stays below the receiver. Vary how far the
                # elbow flares and how much weight bears on the forearm.
                flare,reach,angle={
                    'GUIDO':(.625,.415,1.07), 'FAO':(.345,.357,1.16),
                    'MGR':(.665,.315,1.1), 'CAP_L':(.504,.35,1.15)
                }[self.role]
                local=Vector((-.42*i,angle,.88)).normalized()
                touch=.118+{'MGR':.0012,'FAO':.0026}.get(self.role,0.)
                target=H['head']+R['head']@(Vector((i*touch,.004,.104))-.147*local)
                hand=R['head']@local
                pole=Vector((i*flare,-reach,.385))
            else:
                target=H['head']+R['head']@Vector((i*.088,-.111,-.059))
                pole=Vector((i*.23,-.363,.72))
                hand=R['head']@Vector((-.70*i,-.05,.94))
        if style=='S':
            pole=Vector((i*.208,.007,.662))
            hand=Vector((-i*.43,-1.,-.14))
        if style=='P':
            # A steep shaft when jotting, flattening as the stroke stops.
            # Hand, fingers, pencil and grip roll together about the tip.
            roll=pencil_roll(f)
            target=self.to_local@(pencil_tip(f)+roll@PENCIL_WRIST)
            hand=self.to_local.to_3x3()@Vector((-.295,.916,-.265))
            pole=Vector((-.363,-.233,.774))
        if style=='B':
            hand=self.to_local.to_3x3()@Vector((-.463,.799,-.38))
            pole=Vector((.24,.078,1.14))
        if style=='D':
            hand=self.to_local.to_3x3()@Vector((-.35,.92,-.13))
            pole=Vector((-.35,-.22,1.13))
        if style not in ('B','D','P','C','H'):
            jitter=Vector(self.hand_jitter[f])*i
            target=target+jitter
        l1,l2=self.bones[a].length,self.bones[b].length
        if (target-start).length>l1+l2-.001:
            self.worst=max(self.worst,(target-start).length-l1-l2+.001)
            target=start+(target-start).normalized()*(l1+l2-.001)
        joint=hinge(start,target,pole,l1,l2)
        if style=='P':
            joint=supported(start,target,pole,l1,l2,(base.DESK+.075)/self.scale,i)
        if style in ('T','K','H','C'):
            joint=supported(start,target,pole,l1,l2,(base.DESK+.042)/self.scale,i)
        H[b],H[c]=joint,target
        # The rest wrist is tilted down and out. Rotate its broad axis into
        # the palm plane, which turns inward toward the jaw at a headset.
        axis=(self.bones[c].tail_local-self.bones[c].head_local).normalized()
        across=Vector((0,1,0))
        upper=joint-start
        lower=target-joint
        R[a]=rotate_axis(axis,across,upper,-lower)
        guide=Z_AXIS.cross(lower) if style not in ('H','C') else Y_AXIS
        R[b]=rotate_axis(axis,across,lower,guide)
        guide=Z_AXIS.cross(hand) if style not in ('H','C') else Y_AXIS
        if style=='C':
            # Supinate the supporting palm under the chin.
            inward=lower.cross(hand).normalized()
            if inward.dot(guide)<0: inward.negate()
            guide=guide.lerp(inward,.76)
        R[c]=rotate_axis(axis,across,hand,guide)
        if style=='P':
            rot=self.to_local.to_3x3().normalized()
            R[c]=rot@roll@rot.transposed()@R[c]

    def pose(self,frame):
        # Ease each captured action into the held bar without stretching the
        # clock. The final six frames share exactly the same joint solutions.
        f=min(frame,56)
        t=f if f<46 else 46+(f-46)*(1.-.05*(f-46))
        take=self.record[int(t)] if int(t)==t else self.capture(t)

        def residue(n):
            q=(take[n]@self.reference[n].transposed()).to_quaternion()
            q.make_compatible(Quaternion())
            # Limit travel while retaining direction and phase of the take.
            bound=.042 if n!='head' else .113
            coeff=(.08 if self.arm['people_action']=='desk_c' else .27)
            if self.rust: coeff=.13
            if self.role in LISTEN: coeff*=.72
            return Quaternion(q.axis, bound*math.tanh(q.angle*coeff/bound)).to_matrix()

        lean,dip=self.lean[f],self.dip[f]
        pitch,bank,nod,tilt,look,_=STANCES[self.role]
        bow,side,twist,nod2,tilt2,look2=RESPONSES.get(self.role,(0,)*6)
        breath=self.breath[f]
        p=pitch+bow*lean
        b=bank+side*lean
        y=.33*look+self.bank+twist*lean
        y+=dict(RUST=10,SURGEON=7,CAP_L=-11,CAP_M=-2,PROCED=-10,INCO=11,
                FAO=-7,MGR=7,PAO=5,DIR=11,CONTROL=4,NETWORK=-8,
                TELMU=6,FIDO=-6,AFLIGHT=-4).get(self.role,0.)
        R={None:Matrix.Identity(3)}
        H={}
        # Retain some of the captured seated pitch and ease the sideways roll.
        if self.rust:
            H['hips']=Vector((-.057+.010*lean,-.081-.023*lean,.920))
            R['hips']=xyz(28.+8*lean,-5.+3*lean,10.)
        else:
            H['hips']=Vector((.009*sin(self.index)+dict(CAP_L=-.023,CAPCOM=.011).get(self.role,0.),-.019+self.seat_bias-.007*lean,
                              (base.SEAT_Z+.125)/self.scale))
            sit=self.reference['hips'].to_euler()
            R['hips']=xyz(-5+.28*math.degrees(sit.x)+6*lean, .18*b,.24*y)
        R['hips']=residue('hips')@R['hips']
        R['spine']=residue('spine')@xyz(p*.67+breath,b*.78,y*.53)
        R['spine2']=residue('spine2')@xyz(p*.96+breath,b*.96,y*.75)
        R['chest']=residue('chest')@xyz(p+breath*1.3,b,y)
        R['neck']=residue('neck')@xyz(.48*p+.42*nod+.5*nod2*dip, .68*b+.25*tilt,.46*y+.41*look)
        if self.role in GLANCES:
            start,end,turn,roll=GLANCES[self.role]
            adjust=ease((f-start)/(end-start))
            look+=adjust*turn
            tilt+=adjust*roll
        R['head']=residue('head')@xyz(nod+nod2*dip+.22*breath,tilt+tilt2*dip,look+look2*dip)
        def child(n):
            p=self.parents[n]
            H[n]=H[p]+R[p]@(self.bones[n].head_local-self.bones[p].head_local)
        for n in ('spine','spine2','chest','neck','head'):
            child(n)
        for s,i in (('L',1),('R',-1)):
            child('thigh.'+s)
            self.solve_legs(R,H,s,i)
            sh='shoulder.'+s
            child(sh)
            # Slight differences at the clavicles for the working side.
            rise=3.5+self.variation*2+i*self.bank+breath*1.3
            if self.targets[s][0]=='H': rise+=4 if self.role in ('CAP_L','MGR') else 2.
            if self.role in ('CONTROL','FIDO'): rise-=4.
            if self.role=='RUST': rise-=3*i
            if self.role=='CAP_M': rise-=3.5
            if self.role in ('MGR','DIR','EECOM'): rise-=3.
            reach=9+3*lean
            if self.targets[s][0]=='H':
                reach=-12. if self.role in ('MGR','CAP_L') else 2.
            R[sh]=residue(sh)@R['chest']@xyz(0,-i*rise,-i*reach)
            child('upper_arm.'+s)
            self.solve_arms(R,H,f,s,i)
        self.motion.append((R,H))

    def bake(self):
        # Keeping the kit actions and their metadata. Replace key samples with
        # the overlaid, pinned take in each bone's local rotation axes.
        for n in self.rest:
            seq=[]
            for R,H in self.motion:
                q=(self.inv[n]@R[self.parents[n]].transposed()@R[n]@self.rest[n]).to_quaternion()
                if seq and seq[-1].dot(q)<0: q.negate()
                seq.append(q)
            for i,fc in enumerate(self.fc[n,'rotation_quaternion']):
                set_curve(fc,[q[i] for q in seq])
        seq=[self.inv['hips']@(H['hips']-self.bones['hips'].head_local) for R,H in self.motion]
        for i,fc in enumerate(self.fc['hips','location']):
            set_curve(fc,[p[i] for p in seq])
        self.arm.update_tag()

    def point(self,f,bone,pt):
        R,H=self.motion[f]
        return H[bone]+R[bone]@(Vector(pt)-self.bones[bone].head_local)

def pencil_roll(f):
    # Rotate about the writing point and keep the final pickup stable.
    u=1.-ease((f-6)/31.)
    v=1.-ease((f-15)/22.)
    return xyz(0,-(16.*u+9.*v),5.*u-1.6*sin(pi*v))

def pencil_tip(f):
    # The turned corner at left rises slightly before the writing surface.
    # These offsets keep the tip over the curl and settle it on the mark.
    home=Vector(base.cue(*base.PENCIL_TIP))+Vector((-.012,.00341,.00015))
    u=ease((f+4)/41.)
    clearance=.00365*(1.-ease((f-1.)/8.))+.00122*(1.-ease((f-9.)/11.))
    clearance+=.000245*ease((f-17.)/8.)+.00032*gaussian(f-19,4.25)
    return home+Vector((-.029*(1-u),.005*(1-u)+.002*sin(u*9*pi)*(1-ease((f-27)/9)),clearance))


# ---- Construction in the kit's rest space ----------------------------------
def finish(name,basecolor,rough=.55,metal=0.,sheen=0.):
    name='CREW_'+name
    cached=bpy.data.materials.get(name)
    if cached: return cached
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes['Principled BSDF']
    c=shared._rgba(basecolor) if isinstance(basecolor,str) else (*basecolor,1.)
    m.diffuse_color=c
    p.inputs['Base Color'].default_value=c
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['Sheen Weight'].default_value=sheen
    return m

def gaussian(t,s):
    x=t/s
    return math.exp(-x*x)

def clamp(x):
    return max(0.,min(1.,x))

def interp(data,z):
    if z<=data[0][0]: return data[0][1:]
    for a,b in zip(data,data[1:]):
        if z<b[0]:
            k=(z-a[0])/(b[0]-a[0])
            return tuple(u+k*(v-u) for u,v in zip(a[1:],b[1:]))
    return data[-1][1:]

def path(points,pieces):
    """Catmull-Rom, natural ends, interpolates each knot."""
    pts=[Vector(p) for p in points]
    pts=[pts[0]*2-pts[1]]+pts+[2*pts[-1]-pts[-2]]
    out=[]
    for a,b,c,d in zip(pts,pts[1:],pts[2:],pts[3:]):
        for i in range(pieces):
            t=i/pieces
            out.append(b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(-a+3*b-3*c+d))))
    out.append(pts[-2])
    return out

def around(points,radii,n=7,flat=1.,guide=None):
    rows=[]
    for k,p in enumerate(points):
        axis=(points[min(len(points)-1,k+1)]-points[max(0,k-1)]).normalized()
        if guide is None: guide=axis.orthogonal()
        v=axis.cross(guide).normalized()
        guide=v.cross(axis)
        r=radii if isinstance(radii,(int,float)) else radii[k]
        rows.append([p+r*(guide*cos(2*pi*j/n)+v*sin(2*pi*j/n)*flat) for j in range(n)])
    return rows

class Cut:
    """Join the parts of a garment or accessory before linking to Blender.
    Optional weights are in rest axes. Unweighted pieces ride one bone."""
    def __init__(self,take):
        self.take=take
        self.verts=[]
        self.faces=[]
        self.mats=[]
        self.indices=[]
        self.weights=[]
        self.uv=[]

    def panel(self,rows,material,weights=None,uv=None,wrap=True,ends=False,flip=False):
        a0=len(self.verts)
        nc=len(rows[0])
        nr=len(rows)
        if material not in self.mats: self.mats.append(material)
        idx=self.mats.index(material)
        def face(f):
            self.faces.append(f[::-1] if flip else f)
            self.indices.append(idx)
        for j,row in enumerate(rows):
            self.verts.extend(row)
            if weights:
                w=weights[j] if isinstance(weights,list) else weights
                self.weights.extend(w if isinstance(w,list) else [w]*nc)
            if uv: self.uv.extend(uv[j])
            else: self.uv.extend([(0.,0.)]*nc)
            if j:
                for k in range(nc if wrap else nc-1):
                    start=a0+(j-1)*nc
                    a=start+k
                    b=start+(k+1)%nc
                    face((a,b,b+nc,a+nc))
        if ends:
            face(tuple(a0+j for j in reversed(range(nc))))
            face(tuple(a0+nc*(nr-1)+j for j in range(nc)))

    def tube(self,points,r,material,n=7,flat=1.,guide=None,weight=None):
        self.panel(around([Vector(p) for p in points],r,n,flat,guide),material,weight,ends=True)

    def oval(self,c,r,material,n=10,h=6,rotation=None,weight=None):
        orient=rotation or Matrix.Identity(3)
        rows=[]
        for j in range(h+1):
            a=(j/h-.5)*(pi-.15)
            rows.append([Vector(c)+orient@Vector((r[0]*cos(a)*cos(2*pi*k/n),
                                                   r[1]*cos(a)*sin(2*pi*k/n),r[2]*sin(a))) for k in range(n)])
        self.panel(rows,material,weight,ends=True)

    def make(self,label,bone=None,uv=False,paint=None):
        arm=self.take.arm
        name='CREW_'+self.take.role+'_'+label
        m=bpy.data.meshes.new(name)
        m.from_pydata(self.verts,[],self.faces)
        for material in self.mats: m.materials.append(material)
        m.polygons.foreach_set('material_index',self.indices)
        m.polygons.foreach_set('use_smooth',[True]*len(self.faces))
        if uv:
            attr=m.attributes.new('CREW_Cut','FLOAT_VECTOR','POINT')
            attr.data.foreach_set('vector',[v for (u,w) in self.uv for v in (u,w,0)])
        if paint is not None:
            attr=m.attributes.new('CREW_Cover','FLOAT','POINT')
            attr.data.foreach_set('value',paint)
        m.update()
        ob=bpy.data.objects.new(name,m)
        bpy.data.collections['CREW'].objects.link(ob)
        if bone:
            import figures
            figures.hold(ob,arm,bone,position=-arm.data.bones[bone].tail_local)
        else:
            ob.parent=arm
            if self.weights:
                assert len(self.verts)==len(self.weights)
                batches={}
                for j,w in enumerate(self.weights):
                    for b,amount in w.items():
                        if amount>.0001:
                            batches.setdefault((b,round(amount,4)),[]).append(j)
                for (b,amount),ids in batches.items():
                    group=ob.vertex_groups.get(b) or ob.vertex_groups.new(name=b)
                    group.add(ids,amount,'REPLACE')
                ob.modifiers.new('Cut to the shoulders','ARMATURE').object=arm
        return ob

def compress_seat(take,body):
    """Fit the folded trouser seat to the compressed cushion plane. Invert
    the skinning transform for each vertex below the seat in the posed rig."""
    if take.rust: return
    R,H=take.motion[17]
    z=(base.SEAT_Z-.003)/take.scale
    verts=list(body.data.vertices)
    for offset,count in ((0,42),(446,40),(722,40)):
        for v in verts[offset:offset+count]:
            rot=Matrix.Identity(3)*0.
            point=Vector()
            for g in v.groups:
                name=body.vertex_groups[g.group].name
                rot+=g.weight*R[name]
                point+=g.weight*(H[name]+R[name]@(v.co-take.bones[name].head_local))
            amt=ease((point.y+.307)/.10)*(z-point.z)
            if amt>0:
                v.co+=rot.inverted_safe()@(Z_AXIS*amt)

def adjust_kit(take):
    """The kit supplies the body, with its exact build, scale and skinning.
    Refit the areas covered by fabric and take out the two original trim
    pieces (the generic band collar and the hair dome)."""
    import bmesh
    body=bpy.data.objects['CREW_'+take.role+'_Body']
    me=body.data
    take.shape=json.loads(take.arm['people_shape'])
    take.skin,take.shirt,take.slacks,take.boot,take.cap,take.hair=me.materials
    for m in me.materials:
        for node in m.node_tree.nodes:
            if node.type=='TEX_COORD':
                for link in list(node.outputs['Object'].links):
                    m.node_tree.links.new(node.outputs['Generated'],link.to_socket)
            if node.type=='BUMP':
                node.inputs['Distance'].default_value=.0032
                node.inputs['Strength'].default_value=.33
            if node.type=='MIX_RGB' and m==take.slacks and take.role in TROUSERS:
                node.inputs['Color1'].default_value=(.024,.025,.033,1)
    compress_seat(take,body)
    bm=bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    # Short-sleeve belted kit mesh with uncapped hair, figures.body_mesh.
    for j in range(14*4,14*13):
        v=bm.verts[j]
        v.co.x*=.86
        v.co.y*=.79 if v.co.y>0 else .57
    # Keep the kit palm and fit it to its support. Recut the stock upper arm
    # and elbow below each short sleeve to avoid a pinch when the elbow bends.
    for j in range(234,254):
        v=bm.verts[j]
        v.co.x*=.87
        v.co.y*=.89
    drop=list(range(210,234))+list(range(374,446))
    for side in ('L','R'):
        wrist=take.bones['hand.'+side]
        axis=(wrist.tail_local-wrist.head_local).normalized()
        cross=axis.cross(Y_AXIS)
        offset=446+(0 if side=='L' else 276)
        for j in range(5):
            for k in range(8):
                v=bm.verts[offset+236+j*8+k]
                t,rx,ry=((- .009,.025,.022),(.018,.037,.026),(.052,.046,.024),
                         (.078,.044,.018),(.094,.038,.013))[j]
                a=2*pi*k/8
                v.co=wrist.head_local+axis*t+Y_AXIS*(rx*cos(a))+cross*(ry*sin(a))
        drop.extend(range(offset+172,offset+236))
        # Put the smoothly subdivided heel on the carpet.
        for j in range(100,156):
            v=bm.verts[offset+j]
            v.co.z-=.003
    bmesh.ops.delete(bm,geom=[bm.verts[j] for j in drop],context='VERTS')
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(me)
    bm.free()
    me.update()

def watch(take):
    if take.role not in WATCH: return
    f=Cut(take)
    leather=finish('Watch_Leather','2B211E',.43)
    chrome=finish('Worn_chromium',shared.DURAL,.25,.82)
    dial=finish('Watch_dial','252624',.22,.25)
    b=take.bones['forearm.L']
    axis=(b.tail_local-b.head_local).normalized()
    centre=b.tail_local-.032*axis
    f.tube([centre-axis*.011,centre+axis*.011],.035,leather,n=14)
    mat=axis_frame(axis,Y_AXIS)
    top=centre+mat@Vector((0,0,.034))
    f.oval(top,(.020,.020,.007),chrome,12,5,mat)
    f.oval(top+mat@Vector((0,0,.005)),(.017,.017,.004),dial,12,4,mat)
    f.make('Wristwatch','forearm.L')

def pencil(take):
    if take.role!='CAPCOM': return
    wood=finish('New_cut','B79470')
    yellow=finish('Pencil_lacquer','B9781C',.38)
    graphite=finish('Graphite',shared.CARBON,.42,.22)
    f=Cut(take)
    # Rest hand axes are inverted once, so the prop and wrist keep contact
    # to the subframe and can be read straight through the cut.
    b=take.bones['hand.R']
    rot=take.motion[56][0]['hand.R'].transposed()@take.to_local.to_3x3()
    tip=b.head_local-rot@PENCIL_WRIST
    axis=rot@xyz(0,0,-1.8)@PENCIL_AXIS
    f.tube([tip,tip+axis*.004],[.00042,.0011],graphite)
    f.tube([tip+axis*.004,tip+axis*.018],[.0011,.0038],wood)
    f.tube([tip+axis*.018,tip+axis*.174],.0038,yellow,n=6)
    ob=f.make('Pencil','hand.R')
    ob['tip_in_rest_axes']=list(tip)


# ---- Cotton, knit, and a tailored waistcoat ---------------------------------
def neck_weights(z):
    stations=((1.0,'hips'),(1.14,'spine'),(1.258,'spine2'),(1.387,'chest'),(1.566,'neck'))
    if z<=1: return {'hips':1}
    for (lo,a),(hi,b) in zip(stations,stations[1:]):
        if z<=hi:
            u=clamp((z-lo)/(hi-lo))
            return {a:1-u,b:u}
    return {'neck':1}

# Cotton at gallery distance. At this angle a crease is two to five pixels
# wide. Work in flat cut coordinates, so neither the grain nor compression
# at a fold slides over the cloth when a shoulder moves.
ROLL={'CAP_L','MGR','GNC'}
HEAT={'RUST','CAP_M','OPS','FAO'}
POPLIN={
    'CAP_L':(.448,.415,.342), 'CAP_M':(.330,.385,.430),
    'GUIDO':(.465,.461,.435), 'FLIGHT':(.262,.313,.345),
    'OPS':(.360,.410,.455), 'MGR':(.435,.404,.345),
    'FIDO':(.415,.365,.295), 'NETWORK':(.332,.375,.408),
    'PROCED':(.430,.391,.337), 'FAO':(.400,.416,.428),
    'SURGEON':(.344,.383,.413), 'RUST':(.312,.075,.043)
}

def fold_light(m):
    # Account for the deep occlusion at the base of a folded tuck. Neutral
    # elsewhere, including the old kit fabric under the made-up garment.
    t=m.node_tree
    p=t.nodes['Principled BSDF']
    slot=p.inputs['Base Color']
    src=slot.links[0].from_socket
    shade=t.nodes.new('ShaderNodeAttribute')
    shade.attribute_name='CREW_Tucks'
    a=t.nodes.new('ShaderNodeMath')
    a.operation='ADD'
    a.inputs[0].default_value=1.
    t.links.new(shade.outputs['Fac'],a.inputs[1])
    mod=t.nodes.new('ShaderNodeVectorMath')
    mod.operation='SCALE'
    t.links.new(src,mod.inputs[0])
    t.links.new(a.outputs[0],mod.inputs['Scale'])
    t.links.new(mod.outputs['Vector'],slot)
    # A little variation in the broad reflected light of a brushed sleeve.
    p.inputs['Sheen Weight'].default_value=.15 if m.name.endswith('shirt') else .19

def creases(take,torso,vest=False):
    import numpy as np
    x,y,h=torso.transpose(2,0,1).copy()
    r=random.Random(take.seed+370)
    def g(a,w): return np.exp(-(a/w)**2)
    def soft(x): return np.clip(x,0.,1.)
    # Cloth tension from the working arm and the armhole opposite.
    edge=soft((y-.024)/.077)
    back=edge*soft((h-1.039)/.083)*soft((1.46-h)/.07)
    side=-1. if take.role in ('RUST','MGR','CAPCOM','RETRO','FAO','GNC') else (1. if take.index%3 else -1.)
    q=side*x
    dx=x+.008*np.cos(16*h+take.index)
    shape=np.zeros_like(x)
    shadow=np.zeros_like(x)
    # Rolled edge beside a valley, fading toward the spine.
    def pinch(t,width,mult):
        dark=g(t,width)
        rim=g(t-1.67*width,1.32*width)
        shape[:]+=mult*(.009*rim-.006*dark)
        shadow[:]+=mult*(.074*rim-.41*dark)
    phase=take.variation*3.8
    if not vest:
        # Seams below the yoke and a second, broken stitch shadow.
        seam=1.39+.018*(x/.19)**2+.006*np.sin(9*x+phase)
        if not take.rust:
            pinch(seam-h,.0065,.58*edge)
        # Radiating from the shoulder, the longest one crossing the back.
        pitch=r.uniform(.24,.69)
        root=r.uniform(1.213,1.292)
        pull=h-root+.008*np.cos(23*q+phase)
        pinch(pull-pitch*q+.43*q*q,.013,back*g(q-.064,.132))
        pinch(pull-pitch*.66*q+.046,.012,back*g(q-.124,.066)*r.uniform(.53,1.))
        pinch(pull-pitch*1.04*q+.084,.0095,back*g(q-.118,.074)*.86)
        t=h-r.uniform(1.235,1.315)+.006*np.sin(x*31.+phase)
        pinch(t+.32*q,.016,back*g(q+.116,.078)*.9)
        pinch(t+.45*q+.062,.012,back*g(q+.088,.071)*.8)
        pinch(t-.11*q+.128,.014,back*g(q+.066,.179)*.75)
        # Pressed pleats below each seam. The collar casts a soft shadow.
        for i in (-1,1):
            track=i*dx-r.uniform(.075,.124)+(h-1.28)*r.uniform(-.26,.28)
            weight=g(h-1.321,.089)*soft((seam-h)/.043)
            pinch(track,.011,edge*weight*(.50 if take.rust else .88))
            pinch(track-.035,.010,back*weight*.49)
        shadow-=.24*edge*g(x,.094)*g(h-1.486,.017)
        if take.role in HEAT:
            # Subtle dampening on the spine just below the collar.
            dark=g(dx,r.uniform(.056,.077))*g(h-1.426,r.uniform(.066,.117))
            shadow-=edge*dark*(.205+.027*np.sin(59*h+39*x))
        if take.role=='FLIGHT':
            # Make room for the brocade and the soft bound armholes.
            shape*=.15
            shadow*=.47
        if take.rust:
            shape*=.82
            shadow*=.9
    else:
        # The waist adjuster draws the silk obliquely from the right.
        pinch(h-1.251+.39*x+.006*np.cos(x*24.),.015,back*.89)
        pinch(h-1.199-.22*x,.013,back*g(x-.043,.125)*.92)
        pinch(dx-.085,.011,back*.46)
        pinch(dx+.087,.011,back*.48)
        shadow-=.26*edge*g(x,.117)*g(h-1.48,.014)
    torso[:,:,1]+=shape
    torso[:,:,0]+=shape*2.1*x
    return np.clip(shadow,-.57,.135)

def stitch_shade(ob,shade):
    import numpy as np
    channel=ob.data.attributes.new('CREW_Tucks','FLOAT','POINT')
    channel.data.foreach_set('value',np.asarray(shade,dtype=np.float32))
    return ob

def textile(take):
    # Flat pattern coordinates, fixed to the cloth. In the pinstripe the
    # faint blue repeat is barely three pixels apart. No fine stripes on
    # shirts beyond this bay. Tone-on-tone silver thread in the brocade.
    if take.role in POPLIN:
        tree=take.shirt.node_tree
        for n in tree.nodes:
            if n.type=='MIX_RGB':
                n.inputs[1].default_value=(*POPLIN[take.role],1.)
    if take.role!='CAPCOM':
        fold_light(take.shirt)
    if take.role not in ('CAPCOM','FLIGHT'): return
    vest=take.role=='FLIGHT'
    m=finish('Silver_brocade' if vest else 'Pale_pinstripe',(.45,.45,.435),.64 if vest else .79,.12 if vest else 0.,.25)
    tree=m.node_tree
    def node(kind):
        return tree.nodes.new('ShaderNode'+kind)
    def link(o,i):
        tree.links.new(o,i)
    def fun(op,a,b=None):
        n=node('Math')
        n.operation=op
        link(a,n.inputs[0])
        if isinstance(b,(int,float)): n.inputs[1].default_value=b
        elif b is not None: link(b,n.inputs[1])
        return n.outputs[0]
    p=tree.nodes['Principled BSDF']
    attr=node('Attribute')
    attr.attribute_name='CREW_Cut'
    sep=node('SeparateXYZ')
    link(attr.outputs['Vector'],sep.inputs[0])
    u,v=sep.outputs[0],sep.outputs[1]
    if vest:
        # Lazy ogival repeat with two reflectances and no bright whites.
        x=fun('MULTIPLY',u,2*pi/.047)
        z=fun('MULTIPLY',v,2*pi/.069)
        coil=fun('ADD',fun('COSINE',x),fun('COSINE',z))
        fleur=fun('COSINE',fun('MULTIPLY',coil,3.7))
        pattern=fun('SMOOTH_MAX',fleur,.04)
        mult=fun('SUBTRACT',fun('MULTIPLY',pattern,.477),.009)
        p.inputs['Roughness'].default_value=.54
        take.vest=m
        # Cooler cotton beneath warm pearl brocade, preserving White Team.
        light=(.499,.483,.45)
        dark=(.31,.337,.354)
        metal=fun('MULTIPLY',pattern,.237)
        link(metal,p.inputs['Metallic'])
    else:
        wave=fun('COSINE',fun('MULTIPLY',u,2*pi/.021))
        mult=fun('POWER',fun('MAXIMUM',wave,0.),2.9)
        dark=(.156,.212,.239)
        light=(.457,.48,.477)
        take.shirt=m
    mix=node('MixRGB')
    mix.inputs[1].default_value=(*light,1.)
    mix.inputs[2].default_value=(*dark,1.)
    link(mult,mix.inputs[0])
    link(mix.outputs[0],p.inputs['Base Color'])
    bump=node('Bump')
    bump.inputs['Distance'].default_value=.00075
    bump.inputs['Strength'].default_value=.36 if vest else .12
    link(mult,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    fold_light(m)

def collar(take):
    f=Cut(take)
    low=take.role in DROOP
    knit=take.rust
    r=random.Random(take.seed+78)
    lift=r.uniform(-.001,.007)-(.013 if low else 0)+(.002 if take.rust else .001)
    fall=r.uniform(.039,.054) if not knit else .060
    swash=r.uniform(-.006,.005)
    cloth=finish('Poplin_stand',(.447,.446,.429),.69,0,.29) if not knit else finish('Polo_rib',(.230,.037,.018),.77,0,.29)
    binding=finish('Collar_facing',(.32,.30,.285),.75) if not knit else finish('Polo_facing',(.20,.032,.015),.66)
    for part in (0,1):
        profile=((-1,.068),(.82,.070),(1.,.073),(1.02,.077),(.9,.080),(.42,.086),(.08,.094),(.015,.095),(0.,.094),(0.,.090)) if part else ((-.30,.075),(.6,.070),(1,.074))
        rows=[]
        weights=[]
        for k,(u,rad) in enumerate(profile):
            row=[]
            z=1.543+lift-(1-u)*fall
            for j in range(33):
                a=pi*(1.035-2.07*j/32)
                placket=clamp((-cos(a)-.68)*3.)
                tip=gaussian(abs(a)-2.65,.33)*clamp(.9-u)
                down=.014*placket+.044*tip
                x=(rad+.009*tip)*sin(a)
                y=.005+(rad+.012*tip)*cos(a)
                shift=swash*sin(a+.52)+.0031*cos(2*a+take.index*.79)
                row.append((x,y,z-down+shift))
            rows.append(row)
            weights.append(neck_weights(z))
        f.panel(rows,cloth if part else binding,weights,wrap=False)
    f.make('Polo_turnover' if knit else 'Collar')

def cloth_point(take,a,z,vest=False):
    # a=0 at the centre of the back. The shirt pulls across the shoulder
    # blades, blouses above the waistband and rucks where it meets the chair.
    g=take.shape['build']
    broad=take.shape['shoulders']
    phase=take.index*1.839
    soft=take.role in SOFT
    knit=take.rust
    easeback=.009 if soft else .003
    profile=((.995,.157,.114,.005),(1.026,.172,.121,.004),
             (1.047,.185,.134,.008),(1.096,.182,.136,.008),
             (1.193,.184,.126,.008),(1.299,.193,.136,.007),
             (1.369,.205,.134,.009),(1.419,.213,.129,.014),
             (1.451,.207,.119,.013),(1.473,.186,.108,.012),
             (1.488,.147,.097,.011),(1.503,.096,.082,.006),
             (1.511,.061,.062,.004))
    width,depth,centre=interp(profile,z)
    amp=1.-ease((z-1.409)/.105)
    width*=(1.-.04*gaussian(z-1.432,.041))*(1.+(g-1.)*.80*amp)*(1.+(broad-1)*ease((z-1.22)/.18)*.62)
    depth*=(1.+(g-1)*amp*.76)
    if knit:
        width*=.959+.023*gaussian(z-1.322,.105)
        depth*=.985
    si,co=sin(a),cos(a)
    sign=1. if si>0 else -1.
    u=abs(si)
    back=ease((co+.12)/.39)
    x=width*si
    y=centre+depth*co
    # Compressed at the edge of the writing shelf, with uncompressed
    # fullness on the back and over the shoulder blades.
    y+=.033*max(0.,-co)**2*gaussian(z-1.216,.127)
    shoulder=gaussian(z-1.385,.123)
    y+=back*(.012*gaussian(u-.58,.25)-.005*gaussian(x,.031))*shoulder
    y+=easeback*back
    # A pressed knife pleat on either shoulder, and a worn ridge either
    # side of a tension fold. No displace noise stretching over the whole.
    pleat=abs(x)-(.117+.024*(1.36-z)*3+.013*sin(phase+sign))
    t=z-.20*abs(x)+.009*sin(x*24.+phase)
    t2=z+.34*abs(x)+.008*cos(phase-11*x)
    tension=gaussian(u-.76,.28)
    folds=(.009*gaussian(pleat,.014)-.008*gaussian(pleat+.018,.012))*gaussian(z-1.31,.13)
    folds+=tension*(.014*gaussian(t-1.256,.021)-.010*gaussian(t-1.279,.016))
    folds+=tension*(.012*gaussian(t2-1.306,.018)-.009*gaussian(t2-1.329,.016))
    folds+=.0035*sin(32*a+phase+z*5.1)*gaussian(z-1.205,.18)
    folds+=(.010*sin(89*t+phase)+.004*cos(119*t2-phase))*gaussian(z-1.112,.1)
    folds*=.61 if knit else (.71+.22*sin(phase-.25))
    # Some of the diagonal strain crosses the back between the shoulder blades.
    angle=(x+.026)*(.34+.21*sin(phase))
    track=z+angle+.014*cos(21*x+phase)-1.267
    folds+=(.008*gaussian(track,.023)-.007*gaussian(track-.024,.021))*back
    folds+=.0035*gaussian(z-1.31,.129)*sin(39*x+z*4.6+phase)
    pressed=take.role in ('CAPCOM','AFLIGHT','FAO','NETWORK','MGR','INCO')
    if not knit and not vest:
        # Some shirts with a single pressed box pleat, others eased in at the
        # blades. Break up the drape at the join with the yoke.
        at_yoke=ease((1.39-z)/.023)*gaussian(z-1.339,.137)
        if pressed:
            track=abs(x+.011*sin(phase+10*z))-.023
            folds+=at_yoke*(.006*gaussian(track,.009)-.004*gaussian(track-.013,.009))
        else:
            folds+=.0047*at_yoke*gaussian(u-.611,.27)*cos(108*x+23*z+phase)
        pinch=z-1.282-.042*sin(phase)-.18*x-.37*x*x-.009*sin(25*x+phase)
        folds+=.004*gaussian(pinch,.012)-.0037*gaussian(pinch+.012,.012)
    if knit:
        # Smooth heavier pique with the strongest wrinkles at the waist.
        folds=.39*folds+.0032*gaussian(z-1.277,.132)*cos(62*x+z*7.4)
    start=ease((z-1.005)/.044)
    stop=1.-ease((z-1.348)/.095)
    if vest:
        folds*=.76
        # Silk puckers diagonally where the waist strap is drawn tight.
        ridge=z+.36*x+.018*cos(x*15+.57)
        folds+=(.014*gaussian(ridge-1.171,.026)-.003*gaussian(ridge-1.204,.015))*start
        folds+=.007*gaussian(x,.007)
    displace=folds*start*stop
    y+=co*displace
    x+=si*displace
    seam=1.387+.015*u*u
    if not knit:
        ridge=.00070 if pressed else .00152
        y+=back*ridge*(gaussian(z-seam,.005)-gaussian(z-seam+.006,.005))
    if vest:
        y+=.012+.003*co
    # The bottom of the knit is gathered more tightly at the belt on
    # the side reaching over the desk.
    height=z+.005*sin(3*a+phase)*stop*start
    if knit:
        height+=.018*gaussian(z-1.,.125)*si+.009*sin(5*a+phase)*gaussian(z-1.114,.111)
        y+=back*.006*sin(10*a+z*11)*gaussian(z-1.233,.187)
    height+=(.010+.005*sin(phase) if not soft else .002)*u*u*gaussian(z-1.437,.079)
    return Vector((x,y,height))

def shirt(take,vest=False):
    geometry=Cut(take)
    hero=take.role in LISTEN or take.role in ('MGR','OPS','DIR')
    n=(38 if vest else (64 if hero else 56))
    # Put extra rows at the yoke and collar. Weight at the middle of a
    # vertebra goes only to that bone, at an articulation the fabric bends.
    heights=[1.+i*.372/(29 if hero else 23) for i in range(30 if hero else 24)]
    heights.extend((1.380,1.385,1.389,1.395,1.405,1.412,1.426,1.445,
                    1.458,1.468,1.477,1.485,1.493,1.500,1.506,1.511))
    rows,uv,weights=[],[],[]
    for z in heights:
        max_a=pi if not vest else 1.51-.54*gaussian(z-1.387,.092)-.083*gaussian(z-1.467,.046)
        row=[]
        uvrow=[]
        for j in range(n):
            a=max_a*(1.-2*j/(n-1 if vest else n))
            q=z
            if not take.rust:
                arc_seam=(.014+.006*sin(take.index*1.5))*sin(a)**2+.007*sin(take.index+a)
                q+=arc_seam*gaussian(z-1.387,.052)
            p=cloth_point(take,a,q,vest)
            row.append(p)
            arc=.195*a*(1.-.056*gaussian(q-1.03,.22))
            if z>1.389 and not vest: uvrow.append((z+.0015*cos(3*a),arc))
            else: uvrow.append((arc+.004*sin(q*15+a*7),z))
        rows.append(row)
        uv.append(uvrow)
        weights.append(neck_weights(z))
    if not vest:
        return joined_shirt(take,rows,weights,uv,heights)
    import numpy as np
    back=np.asarray(rows)
    shade=creases(take,back,True)
    shade[:,0]-=.36
    shade[:,-1]-=.36
    rows=[[Vector(v) for v in row] for row in back]
    geometry.panel(rows,take.vest,weights,uv,wrap=False)
    if vest:
        # The tailor drew the back in with two long darts.
        for side in (-1.,1.):
            dart=[cloth_point(take,.51*side,z,True)+Vector((0,.0025,0)) for z in heights[:-7]]
            geometry.panel(around(dart,.0025,5),finish('Silk_piping',(.34,.337,.317),.59,.19),weights[:-7])
        # Side binding and the adjuster sewn into two small darts.
        for j in (0,n-1):
            pts=[row[j] for row in rows]
            geometry.panel(around(pts,.0035,6),finish('Braid','CFCFC4',.56,.15),weights)
        belt=[]
        for h in (-.014,-.011,.012,.015):
            belt.append([cloth_point(take,a,1.14+h+.012*a,True)+Vector((0,.016,0)) for a in [1.1-j*.055 for j in range(41)]])
        geometry.panel(belt,finish('Waistcoat_strap','CFCDC1',.53,.07),neck_weights(1.14),wrap=False)
        buckle=finish('Cincher',shared.DURAL,.38,.85)
        geometry.tube([(-.042,.196,1.123),(-.042,.196,1.155),(-.006,.196,1.155),
                       (-.006,.196,1.123),(-.042,.196,1.123)],.003,buckle,weight=neck_weights(1.14))
    tones=np.pad(shade.ravel(),(0,len(geometry.verts)-shade.size))
    return stitch_shade(geometry.make('Brocade',uv=True),tones)

def cloth_keys(ob,draw,frames):
    # Absolute geometry samples stored as successive shape deltas. Bake only
    # flexible elements here, hard fittings follow the existing bones.
    ob.shape_key_add(name='Basis')
    for i,k in enumerate(frames[1:]):
        key=ob.shape_key_add(name='Settle_%02d'%k,from_mix=False)
        sample=draw(k)
        values=sample.ravel() if hasattr(sample,'ravel') else [v for row in sample for p in row for v in p]
        key.data.foreach_set('co',values)
        for frame,value in [(frames[i],0.),(k,1.)]+([(frames[i+2],0.)] if i+2<len(frames) else []):
            key.value=value
            key.keyframe_insert(data_path='value',frame=frame)
    keys=ob.data.shape_keys
    keys.name=ob.name+'_Drape'
    keys.animation_data.action.name=ob.name+'_Action'
    for fc in keys.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'

def joined_shirt(take,rows,weights,uv,heights):
    """Sew the two sleeve caps directly into shaped armholes. Blend over the
    bend in the posed frame to avoid seams opening at the shoulder. Store the
    few poses spanning a beat in the mesh. All samples share one topology."""
    import numpy as np
    from closeup import perform
    hero=take.role in LISTEN
    frames=list(range(0,57,4 if hero else 8))
    cloth=Cut(take)
    count=len(rows[0])
    torso=np.asarray(rows,dtype=float)
    shades=creases(take,torso)
    eye=5 if hero else 4
    lo=min(range(len(heights)),key=lambda k: abs(heights[k]-1.286))
    hi=min(range(len(heights)),key=lambda k: abs(heights[k]-1.471))
    # Stretch the outer edge of the yoke very slightly to cut the armholes.
    # Each sleeve uses the same vertex indices as its yoke at the seam.
    columns=[count//4,3*count//4]
    live=np.ones(torso.shape[:2],dtype=bool)
    for mid in columns:
        live[lo+1:hi,mid-eye+1:mid+eye]=False
    tones=[shades[live]]
    remap=np.cumsum(live).reshape(live.shape)-1
    cloth.mats=[take.shirt,finish('Knitted_hem',(.229,.032,.016),.78) if take.rust else finish('Washed_hem',(.389,.39,.367),.78)]
    cloth.uv=list(np.asarray(uv)[live])
    for k in range(len(heights)-1):
        for j in range(count):
            if lo<=k<hi and any(mid-eye<=j<mid+eye for mid in columns):
                continue
            b=(j+1)%count
            cloth.faces.append((remap[k,j],remap[k,b],remap[k+1,b],remap[k+1,j]))
            cloth.indices.append(0)
    # Skin the body of the shirt in armature-local metres. There is a little
    # delayed weight in the lower cotton, below the tension of the yoke.
    bone_mix={bone:np.array([w.get(bone,0.) for w in weights])[:,None,None]
              for bone in ('hips','spine','spine2','chest','neck')}
    pieces=[]
    size=live.sum()
    for i,mid in zip((1,-1),columns):
        side='L' if i>0 else 'R'
        r=random.Random(take.seed+85*i)
        phase=r.uniform(0.,pi*2)
        rough=r.uniform(.6,1.05)
        edge=r.uniform(.171,.232) if not take.rust else .178
        if take.role in ('CAP_M','FAO','INCO'): edge-=.019
        seam=([(hi,mid+i*j) for j in range(eye,-eye,-1)]
              +[(k,mid-i*eye) for k in range(hi,lo,-1)]
              +[(lo,mid+i*j) for j in range(-eye,eye)]
              +[(k,mid+i*eye) for k in range(lo,hi)])
        n=len(seam)
        idx=tuple(np.array(seam).T)
        z0=.5*(heights[hi]+heights[lo])
        a=np.array([math.atan2((heights[k]-z0)/.093,(j-mid)*i/eye) for k,j in seam])[None,:,None]
        ca,sa=np.cos(a),np.sin(a)
        # Relax the square corners of the pattern, bias towards the back.
        for j,(k,l) in enumerate(seam):
            u=ca[0,j,0]
            v=sa[0,j,0]
            t=.5*pi
            q=z0+v*(heights[hi]-z0)
            p=cloth_point(take,i*(t-u*eye*pi*2/count),q)
            torso[k,l]=np.array(p)*.6+torso[k,l]*.4
        # A pressed seam, two oblique tension folds, slack and a turned hem.
        rolled=take.role in ROLL
        if rolled: edge=.169+.009*sin(phase)
        if take.role=='RUST': edge=.155+.007*sin(phase)
        ts=[.038,.091,.18,.29,.4,.53,.66,.78,.89,1.]
        if rolled:
            ds=[edge+k for k in (-.038,-.032,-.028,-.032,-.033,-.031,-.025,-.015,-.007,-.003,0.,-.003,-.014)]
        else:
            ds=[.117+(edge-.146)*k/6 for k in range(1,7)]
            ds.extend([edge-.019,edge-.011,edge-.006,edge-.003,edge,edge-.003,edge-.014])
        d=np.array([.117*t for t in ts]+ds)[:,None,None]
        t=np.minimum(1.,d/.117)
        u=1.-t
        wave=.006*np.cos(5*a+phase+d*10.)+.0039*np.sin(10*a+d*64-phase)
        skew=d+.035*np.sin(a+phase)
        wave+=(.014 if take.role in CREASE else .007)*np.exp(-((skew-.112)/.023)**2)
        wave-=.008*np.exp(-((skew-.134)/.022)**2)
        wave+=.005*np.exp(-((sa+.72)/.51)**2)*np.sin(12*t+a)
        wave*=rough*np.exp(-((d-.125)/.103)**2)
        # Triangular slack between the armhole and the cuff. Shade only
        # in the crevices on the underside of the compressed material.
        valley=np.exp(-((skew-.132)/.012)**2)
        pinch=(.5+.5*np.sin(a*6.2+phase-d*39))**5*np.exp(-((d-.112)/.069)**2)
        wave+=.004*np.cos(8*a+d*22+phase)-.007*pinch
        tone=-.29*valley-.34*pinch
        tone-=.35*np.exp(-((t-.041)/.034)**2)
        tone[-3]-=.14
        tone[-1]-=.4
        if rolled:
            wave[-13:]*=.7
            wave[-13:]+=np.array([0,0,.001,.004,.008,.011,.012,.011,.011,.008,.005,-.001,0])[:,None,None]
            tone[-13:-10]-=.42
            tone[-8:-5]+=.105
        tones.append(tone.ravel())
        rad=(.087-.048*d)*(.90 if take.rust else 1.)*take.shape['build']**.59+wave
        rad[-2]-=.005
        rad[-1]-=.009
        rad[-4]+=.0028
        q=.015*(np.sin(a-phase)+.4*np.sin(2*a))*np.clip((d-.115)/.062,0,1)
        if rolled:
            q[-13:]=q[-3]+.006*np.cos(3*a+phase)
        # Blend toward the axis of the working arm. A narrow ridge only
        # where the seam would catch the edge of the overhead strip.
        w0=u*u*u
        w1=3.*t*u*u
        w2=3.*u*t*t
        w3=t*t*t
        pressure=-(.0014+.001*rough)*np.exp(-((t-.042)/.021)**2)
        elbow=np.array([tuple(H['forearm.'+side]) for R,H in take.motion])
        lag=perform.cloth_lag(elbow,amp=.67,hz=2.8,damping=.55,cap=.007)
        pieces.append((side,i,idx,ca,sa,rad,d,q,w0,w1,w2,w3,pressure,lag))
        e=list(remap[idx])
        # Keep the warp straight down the sleeve, with a small twist at a cuff.
        for k in range(len(d)):
            ring=list(range(size,size+n))
            for j in range(n):
                h=(j+1)%n
                face=(e[j],e[h],ring[h],ring[j])
                cloth.faces.append(face if i>0 else face[::-1])
                cloth.indices.append(int(k==len(d)-4))
                angle=a[0,j,0]
                cloth.uv.append((angle*.079+.0015*math.cos(4*angle),d[k,0,0]))
            e=ring
            size+=n
    rest={b:torso-np.array(take.bones[b].head_local) for b in bone_mix}
    # The polo gathers low at the tricot waistband. As he leans, the pull
    # between planted hands takes slack out of the back. The left diagonal
    # stretches first. Avoid shifting the belt, collar or sleeve joins.
    if take.rust:
        x,y,z=torso.transpose(2,0,1)
        def bell(u,s):
            return np.exp(-(u/s)**2)
        stress=(bell(z-1.228,.128)*np.clip((y-.031)/.082,0.,1.)*
                np.clip((1.398-z)/.09,0.,1.))
        pull=z-.23*x-.36*x*x-.012*np.sin(14.*x)-1.229
        lower=z+.12*x-.008*np.cos(16*x)-1.137
        grip=np.clip(.67-3.2*x,.28,1.)
        load=stress*(grip*(.006*bell(pull,.020)-.004*bell(pull-.022,.020))
                     +.008*bell(lower,.019)-.004*bell(lower+.026,.019))
        displacement=np.stack((x*load*4.,load,stress*.008),axis=2)
        delay=np.array([H['chest'] for R,H in take.motion])
        trailing=perform.cloth_lag(delay,amp=.69,hz=2.7,damping=.52,cap=.006)
    if take.role in ('GUIDO','CAPCOM'):
        # The gathered cloth at the armpit pulls taut across the blades
        # when the hand stays put and the opposite shoulder rolls in.
        x,y,z=torso.transpose(2,0,1)
        side=1 if take.role=='GUIDO' else -1
        u=side*x
        strain=np.clip((y-.035)/.075,0.,1.)*np.exp(-((u+.038)/.121)**2)
        line=z+(.41 if side>0 else .27)*u+.007*np.sin(21*x)-1.297
        tension_delta=strain*(.008*np.exp(-(line/.026)**2)-.006*np.exp(-((line-.03)/.019)**2))
        hold=np.stack((x*tension_delta*3.,tension_delta,.09*tension_delta),axis=2)
    def draw(frame):
        R,H=take.motion[frame]
        posed=sum((rest[b]@np.array(R[b]).T+np.array(H[b]))*mix for b,mix in bone_mix.items())
        if take.rust:
            posed+=(.32+.68*take.lean[frame])*(displacement@np.array(R['spine2']).T)
            posed+=stress[:,:,None]*trailing[frame]*ease((56-frame)/7.)
        if take.role in ('GUIDO','CAPCOM'):
            posed+=take.lean[max(0,frame-1)]*(hold@np.array(R['chest']).T)
        if take.role in ('CAPCOM','CAP_M','GUIDO'):
            # At the deepest point of the lean the cotton touches the ledge.
            # Ease the front around the laminate lip, leaving the back free.
            station=base.STATIONS[take.role]
            mat=np.array(take.arm.matrix_world)
            y=posed@mat[1,:3]+mat[1,3]-station.y-base.DESK_FRONT+.002
            z=posed@mat[2,:3]+mat[2,3]-station.z-base.DESK
            load=np.clip((.03+np.minimum(-z,z+base.LEDGE_THICK))/.025,0.,1.)
            shift=.5*(y+np.sqrt(y*y+.000064))*load*load*(3.-2.*load)
            posed-=shift[:,:,None]*np.array(take.to_local)[:3,1]
        parts=[posed[live]]
        chest=R['chest']
        for side,i,idx,ca,sa,rad,d,q,w0,w1,w2,w3,press,lag in pieces:
            start=H['upper_arm.'+side]
            arm=(H['forearm.'+side]-start).normalized()
            along=chest@(i*X_AXIS)
            rotation=along.rotation_difference(arm)
            back,up=chest@Y_AXIS,chest@Z_AXIS
            axial=ca*np.array(rotation@back)+sa*np.array(rotation@up)
            anchor=posed[idx][None,:,:]
            tension=ca*np.array(back)+sa*np.array(up)
            # Outer seam rises off the deltoid before it turns over the arm.
            reach=.059 if take.role in SOFT else .071
            guide=anchor+np.array(along)*(reach+.014*sa)+tension*(.012+.006*ca)
            upper=np.array(start)+.026*np.array(arm)+axial*(rad+.002)
            end=np.array(start)+(d+q)*np.array(arm)+axial*rad
            p=anchor*w0+guide*w1+upper*w2+end*w3
            p+=(w3+.37*w2)*lag[frame]*ease((56-frame)/6.)+press*tension
            # Roll the deltoid into the clavicle. The seam presses in
            # under the arm and takes a narrow highlight over the top.
            height=(p-np.array(H['chest']))@np.array(up)
            drop=.012 if take.role in SOFT else .005
            excess=height-(.151-drop-.017*w3[:,:,0])
            peak=.5*(excess+np.sqrt(excess*excess+.00016))
            p-=peak[:,:,None]*np.array(up)*np.clip(1.15-d*6.,0.,1.)
            for _ in range(2):
                p[:10,:]=.62*p[:10,:]+.19*(np.roll(p[:10,:],1,axis=1)+np.roll(p[:10,:],-1,axis=1))
            if not take.rust:
                station=base.STATIONS[take.role]
                mat=np.array(take.arm.matrix_world)
                world_y=p@mat[1,:3]+mat[1,3]
                weight=np.clip((world_y-station.y-base.DESK_FRONT+.04)/.04,0.,1.)
                h=station.z+base.DESK+.0015-(p[:,:,2]*take.scale+mat[2,3])
                p[:,:,2]+=.5*(h+np.sqrt(h*h+.000082))*weight*weight*(3.-2.*weight)/take.scale
            parts.append(p.reshape(-1,3))
        return np.asarray(np.concatenate(parts),dtype=np.float32)
    cloth.verts=draw(0).tolist()
    label='Knit' if take.rust else ('Pinstripe' if take.role=='CAPCOM' else 'Shirt')
    ob=cloth.make(label,uv=True)
    stitch_shade(ob,np.concatenate(tones))
    cloth_keys(ob,draw,frames)
    return ob

def wardrobe(take):
    textile(take)
    shirt(take)
    if take.role=='FLIGHT': shirt(take,True)
    collar(take)
    for side in ('L','R'):
        forearm(take,side)
        hand_detail(take,side)
    if take.rust: waistband(take)
    aisle_leg(take)
    watch(take)
    pencil(take)


# ---- The one exposed waistband, on the standing observer --------------------
def waistband(take):
    f=Cut(take)
    cloth=take.slacks
    welt=finish('Trouser_welt',(.030,.029,.038),.76,0,.12)
    thread=finish('Trouser_thread',(.056,.048,.045),.66)
    leather=finish('Belt_hide','302420',.43)
    bead=finish('Belt_bead','59463B',.35)
    horn=finish('Trouser_button','36291E',.4)
    # Back rise, centred on the hips, top edge tucked under the knit.
    profile=((.773,.145,.066),(.820,.174,.116),(.861,.182,.13),
             (.898,.179,.136),(.929,.171,.134),(.963,.165,.127),
             (.981,.169,.124),(.997,.163,.12),(1.026,.149,.111))
    def rise(a,h,off=0.):
        x,y=interp(profile,h)
        bump=.005*sin(a*5+h*47)*gaussian(h-.85,.044)
        bump+=.005*gaussian(h-.981,.006)
        bump-=.010*gaussian(a,.085)*gaussian(h-.882,.082)
        bump+=.0025*gaussian(a-.036,.032)
        co,si=cos(a),sin(a)
        z=h+.007*sin(a+.24)-.003*cos(a*4.0)
        return Vector(((x+off+bump)*si,.010+(y+off+bump)*co,z))
    # The lower edge turns into the two trouser legs. A double welt rides
    # under the belt with one small button on the left.
    stand=[.790,.812,.826,.838,.849,.860,.869,.880,.893,.905,.916,.93,.943,.960,.972,.979,.982,.988,.996,1.019]
    f.panel([[rise(2.05-4.1*k/58,h) for k in range(59)] for h in stand],cloth,wrap=False)
    f.tube([rise(0,h,.002) for h in stand],.0018,welt,6)
    for i in (-1,1):
        aa=[i*(.157+j*.038) for j in range(23)]
        offset=.008 if i<0 else 0.
        f.panel([[rise(a,.912+offset+t+.012*abs(a),.0036) for a in aa] for t in (0,.002,.008,.011)],
                welt,wrap=False,flip=i>0)
        f.tube([rise(a,.922+offset+.012*abs(a),.0049) for a in aa],.0015,thread,6)
    f.oval(rise(.562,.922,.0075),(.007,.003,.007),horn,8,4,xyz(0,0,-28))
    stages=((.978,.005),(.979,.009),(.981,.011),(.989,.011),
            (1.006,.011),(1.009,.009),(1.010,.004))
    f.panel([[rise(pi-2*pi*k/56,h,d) for k in range(56)] for h,d in stages],leather)
    f.tube([rise(pi-2*pi*k/56,.981,.011) for k in range(57)],.0017,bead,5)
    for a in (-1.326,-.48,.05,.92,1.609):
        f.panel([[rise(a+t,h,d) for t in (.048,.031,-.035,-.048)]
                  for h,d in ((.965,.003),(.969,.008),(.983,.016),(1.003,.016),(1.018,.007))],
                welt,wrap=False)
    f.make('Belt_and_welts','hips')

# ---- The aisle leg. Only this foot is seen against light floor. -------------
def aisle_leg(take):
    if take.role!='CAP_L': return
    # Shortened sitting break, deeper behind the knee. The heel and vamp stay
    # with the planted foot, the turned hem travels with the trouser cloth.
    shin='shin.R'
    foot='foot.R'
    f=Cut(take)
    seam=finish('Charcoal_seam',(.029,.028,.033),.66,.03,.15)
    x=-.092
    def fall(a,t):
        u,v=sin(a),cos(a)
        # The shadow under the cuff and the fallen ridge against the ankle.
        break1=t+.043*v+.009*sin(2*a+.45)
        break2=t-.043*u-.022*cos(2*a-.48)
        pull=t+.023*u+.034*v
        fold=.011*gaussian(break1-.163,.023)-.009*gaussian(break1-.187,.015)
        fold+=.009*gaussian(break2-.143,.016)-.004*gaussian(break2-.167,.017)
        fold+=.007*cos(128*pull)*gaussian(t-.402,.053)*ease((v+.5)/1.35)
        fold+=.0038*sin(5*a+t*4.25)+.002*sin(11*a+t*14)
        pressed=.008*(gaussian(u,.15)-.44*gaussian(abs(u)-.21,.16))
        dx,dy=interp(((.086,.080,.092),(.16,.076,.083),(.27,.073,.078),
                      (.35,.079,.081),(.425,.084,.087),(.475,.077,.081)),t)
        z=t-.024*v*gaussian(t-.09,.072)-.005*u
        return Vector((x+(dx+fold)*u,.004+(dy+fold+pressed)*v,z))
    heights=[.089,.086,.09,.095,.10,.108]+[.12+j*.010 for j in range(34)]+[.462,.476]
    rows=[]
    for k,t in enumerate(heights):
        row=[]
        for j in range(26):
            a=pi-2*pi*j/26
            p=fall(a,t)
            if k in (0,1,2): p-=Vector((sin(a),cos(a),0))*[.007,.002,.0][k]
            row.append(p)
        rows.append(row)
    f.panel(rows,take.slacks)
    f.tube([fall(-pi/2,t)+Vector((-.001,0,0)) for t in heights[1:]],.0017,seam,5)
    f.make('Charcoal_cuff',shin)

    # Hand-shaped calfskin toe, low stacked heel and the exposed welt. The
    # hidden part of the original kit shoe supplies ankle and tongue.
    f=Cut(take)
    hide=finish('Brushed_oxford',(.022,.016,.012),.344)
    leather=finish('Edge_dye',(.033,.021,.014),.52)
    welt=finish('Sole_stitch',(.071,.053,.039),.58)
    rubber=finish('Heel_rubber',(.008,.007,.008),.79)
    stations=((- .231,.013,-.009,.028),(-.225,.039,-.007,.039),(-.194,.05,-.005,.048),
              (-.146,.056,-.001,.058),(-.081,.05,.003,.078),(-.032,.048,.004,.116),
              (.014,.047,.002,.116),(.042,.044,0.,.104),(.064,.032,-.002,.088),
              (.073,.017,-.003,.077))
    def point(y,half,centre,z,a,d=0.):
        return Vector((x+centre+(half*cos(a)+d*cos(a)),y,z))
    sole=[]
    for y,w,dx,z in stations:
        sole.append([point(y,w,dx,h,a,d) for h,d,a in (
            (.005,0.,0.),(.005,0.,pi),(.011,.003,pi),(.014,.002,pi),(.017,.001,pi),
            (.018,-.002,pi),(.018,-.002,0.),(.017,.001,0.),(.014,.002,0.),(.011,.003,0.))])
    f.panel(sole,leather,ends=True)
    rows=[]
    for y,w,dx,z in stations:
        rows.append([point(y,w-.001,dx,.014+(z-.014)*max(0.,sin(pi*k/14.))**.72,pi*k/14.) for k in range(15)])
    f.panel(rows,hide,ends=True)
    for side in (-1,1):
        f.tube([(x+dx+side*(w+.0014),y,.015) for y,w,dx,z in stations],.0016,welt,6)
    for y0,y1 in ((-.219,-.078),(-.017,.069)):
        ledges=[]
        for y in (y0,y0+.005,y1-.005,y1):
            w,c,_=interp(stations,y)
            ledges.append([(x+c+pol*(w-.001),y,h) for h,pol in ((0.,1),(0.,-1),(.011,-1),(.011,1))])
        f.panel(ledges,rubber,ends=True)
    f.tube(rows[3],.0019,leather,6)
    f.make('Oxford',foot)


# ---- Working arms at gallery distance --------------------------------------
def skin_tone(take):
    tree=take.skin.node_tree
    p=tree.nodes['Principled BSDF']
    slot=p.inputs['Base Color']
    pigment=slot.links[0].from_socket
    a=tree.nodes.new('ShaderNodeAttribute')
    a.attribute_name='CREW_Flush'
    adjust=tree.nodes.new('ShaderNodeVectorMath')
    adjust.operation='ADD'
    adjust.inputs[0].default_value=(1.,1.,1.)
    tree.links.new(a.outputs['Vector'],adjust.inputs[1])
    mult=tree.nodes.new('ShaderNodeVectorMath')
    mult.operation='MULTIPLY'
    tree.links.new(adjust.outputs[0],mult.inputs[0])
    tree.links.new(pigment,mult.inputs[1])
    tree.links.new(mult.outputs[0],slot)
    p.inputs['Specular IOR Level'].default_value=.32
    p.inputs['Roughness'].default_value=.61

def flush(ob,values):
    col=ob.data.attributes.new('CREW_Flush','FLOAT_VECTOR','POINT')
    col.data.foreach_set('vector',values)

def forearm(take,side):
    # Build the soft bend just once per sampled pose. Slight asymmetry between
    # the broad flexors under the cuff and the thin outer edge of the wrist.
    a,b,c=(label+'.'+side for label in ('upper_arm','forearm','hand'))
    n=16
    f=Cut(take)
    g=take.shape['build']
    t,r=zip(*((-.147,.049),(-.111,.05),(-.078,.048),(-.054,.045),
             (-.035,.042),(-.018,.041),(-.006,.040),(0.,.041),
             (.009,.041),(.023,.043),(.046,.046),(.079,.046),(.112,.043),
             (.146,.038),(.186,.033),(.218,.030),(.236,.029),(.254,.028),(.266,.026)))
    def draw(frame):
        R,H=take.motion[frame]
        upper=(H[b]-H[a]).normalized()
        fore=(H[c]-H[b]).normalized()
        width=R[b]@Y_AXIS
        q=fore.rotation_difference(upper)
        radius_scale=.65+.35*g
        if take.rust: radius_scale*=1.12
        rows=[]
        for d,rad in zip(t,r):
            t0=ease((.046-d)/.092)
            orient=Quaternion().slerp(q,t0)
            u=orient@width
            v=orient@fore.cross(width)
            row=[]
            centre=H[b]+d*(upper if d<0. else fore)
            for j in range(n):
                ca,sa=cos(2*pi*j/n),sin(2*pi*j/n)
                muscle=1+.081*gaussian(d-.064,.061)*sa+.062*gaussian(d-.085,.06)*ca
                muscle+=.13*gaussian(d+.008,.027)*max(0.,-sa)**2
                muscle+=.08*gaussian(d-.228,.014)*ca*ca
                p=centre+radius_scale*rad*muscle*(u*ca+v*sa*.933)
                # Load at the elbow flattens the tissue where it bears.
                if take.targets[side][0] in 'TKHC' and d>-.075:
                    rest=.0007
                    if take.role=='GNC' and side=='L':
                        # The elbow on the left is supported by the stack
                        # of folded printouts, a centimetre above the desk.
                        rest+=.0095*ease((.088-abs(d))/.048)
                    p.z=max(p.z,(base.DESK+rest)/take.scale)
                row.append(p)
            rows.append(row)
        return rows
    frames=list(range(0,57,4 if take.role in LISTEN else 8))
    f.panel(draw(0),take.skin,ends=True)
    ob=f.make('Forearm_'+side)
    pigments=[]
    for d in t:
        joint=gaussian(d-.005,.034)
        cuff=ease((-d-.031)/.098)
        for j in range(n):
            edge=.11*cos(2*pi*j/n+.61)*gaussian(d-.12,.17)
            v=edge-.24*cuff
            pigments.extend((v+.042*joint,v-.185*joint,v-.17*joint))
    flush(ob,pigments)
    cloth_keys(ob,draw,frames)

def on_chair_front(take,knuckle,j,width):
    # The palm bears on the rounded welt. The fingertips turn around the
    # front of the soft pad, where its depth and rake depend on the seam.
    # Adapt to the real upholstery if present, keeping the proxy grip for
    # an isolated build. All points stay in the stationary hand's frame.
    pad=bpy.data.objects.get('SEATS_Back_CAPCOM')
    if pad is None or pad.type!='MESH': return None
    surface=pad.evaluated_get(bpy.context.evaluated_depsgraph_get())
    inverse=surface.matrix_world.inverted_safe()
    R,H=take.motion[1]
    wrist='hand.L'
    mat=(take.arm.matrix_world@Matrix.Translation(H[wrist])@
         R[wrist].to_4x4()@Matrix.Translation(-take.bones[wrist].head_local))
    local=mat.inverted_safe()
    start=mat@knuckle
    points=[knuckle]
    # Slightly splayed fingers, the little one shorter than the rest.
    span=(.97,1.06,.99,.84)[j]
    spread=.014+.003*j
    for t,u,d in ((.029,.85,1.38),(.051,1.1,.94),(.068,1.,.55)):
        z=start.z-t*span
        x=start.x-spread*u
        p=Vector((x,start.y+.105,z))
        hit,point,n,_=surface.ray_cast(inverse@p,inverse.to_3x3()@(-Y_AXIS))
        if not hit: return None
        contact=surface.matrix_world@point
        if abs(contact.y-start.y)>.052: return None
        joint=contact+Y_AXIS*(d*width)
        if len(points)==1:
            step=Vector((start.x-.010,joint.y+.005,start.z-.011))
            points.append(local@step)
        points.append(local@joint)
    return points

def hand_detail(take,side):
    # The working hand occupies only a few pixels. Short knuckles break up its
    # silhouette and curl around the chair, headset and the shaft of the pencil.
    i=1 if side=='L' else -1
    b='hand.'+side
    bone=take.bones[b]
    origin=bone.head_local
    forward=(bone.tail_local-origin).normalized()
    wide=Y_AXIS*(-i)
    back=forward.cross(Y_AXIS)
    style=take.targets[side][0]
    offset=.0017*sin(take.index*3.03)
    p=lambda x,y,z: origin+x*forward+y*wide+z*back
    f=Cut(take)
    for j,(end,y) in enumerate(((.164,.027),(.175,.009),(.164,-.009),(.143,-.026))):
        h=.080-j*.002
        width=.0102-j*.00055
        if style=='P':
            # Grip points in the same world frame as NOTES. First finger above
            # the lacquer, middle supports it, ring and little land on the pad.
            R=take.motion[56][0][b].transposed()@take.to_local.to_3x3()
            def point(x,y,z): return origin+R@(Vector((x,y,z))*.001-PENCIL_WRIST)
            grip=((p(h,y,.003),point(61,-12,54),point(58,10,46),point(54,22,34),point(48,20,24)),
                  (p(h,y,.000),point(74,-10,34),point(69,10,19),point(65,19,10),point(57,6,7)),
                  (p(h,y,.001),point(93,-7,37),point(89,5,18),point(87,6,9),point(80,-9,7)),
                  (p(h,y,.001),point(109,-12,40),point(108,1,23),point(105,2,10),point(101,-9,7)))
            fingers=grip[j]
        elif style=='C':
            if j==0:
                fingers=[p(.072,.026,.003),p(.092,.017,.004),p(.110,.010,.003),p(.120,.009,-.010),p(.12,.008,-.020)]
            else:
                x=.125-.008*(j-1)
                fingers=[p(h,y,.002),p(.095,y,-.002),p(x-.007,y,-.018),p(x-.006,y,-.031),p(x-.02,y+.004,-.033)]
        elif style=='H':
            # Thumb braced under the cup. Fingers follow the cup into the
            # hair at the temple. Relative wrist-to-head pose stays fixed.
            at=end-.006
            fingers=[p(h,y,0.),p(.097,y,.001),p((h+at)/2,y*1.03,-.006),
                     p(at-.015,y*1.14,-.010),p(at,y*1.16,.001)]
        elif style=='B':
            fingers=on_chair_front(take,p(h,y,.004),j,width)
            if fingers is None:
                fingers=[p(h,y,.004),p(.099,y,.009),p(.127,y,.015),p(.141,y,.006),p(.146,y,-.016)]
        else:
            bend=.017+.003*sin(j*1.45+take.index)
            if style=='D': bend=.022
            if style=='K': bend=.031
            fingers=[p(h,y,0.),p(.097,y,.001),p((h+end)/2,y*1.04,-bend*.45),
                     p(end-.015,y*1.06,-bend*.89),p(end+offset,y*1.08,-bend)]
        f.tube(fingers,[width*t for t in (1.,1.06,.96,.87,.53)],take.skin,7)
    if style=='H':
        thumb=[p(.018,.020,.001),p(.029,.038,.006),p(.044,.046,.014),p(.060,.044,.023),p(.076,.037,.030)]
    elif style=='B':
        thumb=[p(.019,.021,.004),p(.043,.037,.004),p(.064,.044,.003),p(.088,.046,.002),p(.109,.046,.000)]
    elif style=='P':
        thumb=[p(.023,.015,.0),point(60,-62,56),point(49,-37,36.5),point(43,-16,25.5),point(38,-3,22.)]
    elif style=='C':
        thumb=[p(.023,.015,.0),p(.047,.032,-.004),p(.076,.032,-.009),p(.097,.023,-.014),p(.107,.021,-.018)]
    else:
        thumb=[p(.018,.021,.002),p(.045,.038,-.005),p(.067,.048,-.009),p(.088,.053,-.016),p(.112,.054,-.018)]
    f.tube(thumb,[.019,.018,.014,.012,.008],take.skin,n=8)
    f.make('Knuckles_'+side,b)


# ---- Heads seen only from the gallery -------------------------------------
def hair_material(take):
    m=take.hair
    nt=m.node_tree
    p=nt.nodes['Principled BSDF']
    p.inputs['Specular IOR Level'].default_value=.20
    p.inputs['Sheen Weight'].default_value=.026
    def attr(key):
        a=nt.nodes.new('ShaderNodeAttribute')
        a.attribute_name=key
        return a
    add=nt.links.new
    scalp=attr('CREW_Cover').outputs['Fac']
    mix=nt.nodes.new('ShaderNodeMixRGB')
    add(scalp,mix.inputs['Fac'])
    mix.inputs[1].default_value=shared._rgba(HAIR_COLOURS[base.CREW.index(take.role)])
    skin=next(n for n in take.skin.node_tree.nodes if n.type=='MIX_RGB')
    hue=skin.inputs['Color1'].default_value
    fade=.64 if take.role in ('FIDO','PROCED','SURGEON') else .52
    mix.inputs[2].default_value=tuple(fade*v for v in hue[:3])+(1.,)
    noise=nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=13.
    noise.inputs['Detail'].default_value=1.25
    noise.inputs['Roughness'].default_value=.56
    add(attr('CREW_Comb').outputs['Vector'],noise.inputs['Vector'])
    grain=noise.outputs['Fac']
    tint=nt.nodes.new('ShaderNodeMapRange')
    tint.inputs['From Min'].default_value=.22
    tint.inputs['From Max'].default_value=.78
    tint.inputs['To Min'].default_value=.34
    tint.inputs['To Max'].default_value=1.50
    add(grain,tint.inputs['Value'])
    mod=nt.nodes.new('ShaderNodeVectorMath')
    mod.operation='SCALE'
    add(mix.outputs['Color'],mod.inputs[0])
    add(tint.outputs['Result'],mod.inputs['Scale'])
    add(mod.outputs['Vector'],p.inputs['Base Color'])
    rough=nt.nodes.new('ShaderNodeMapRange')
    rough.inputs['From Min'].default_value=.20
    rough.inputs['From Max'].default_value=.74
    rough.inputs['To Min'].default_value=.67
    rough.inputs['To Max'].default_value=.295 if take.role in PARTING else .39
    add(grain,rough.inputs['Value'])
    dull=nt.nodes.new('ShaderNodeMath')
    dull.operation='MULTIPLY_ADD'
    dull.inputs[1].default_value=.29
    add(scalp,dull.inputs[0])
    add(rough.outputs['Result'],dull.inputs[2])
    add(dull.outputs['Value'],p.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.004
    bump.inputs['Strength'].default_value=.46
    add(grain,bump.inputs['Height'])
    add(bump.outputs['Normal'],p.inputs['Normal'])


def barber(take):
    """Different tapers behind the ears. The left- or right-hand part, cowlick
    and sparse areas follow the comb while the headset moves with the skull."""
    r=random.Random(take.seed+313)
    f=Cut(take)
    hair_material(take)
    n=84 if take.role in LISTEN or take.role in CROWN else 72
    length=36 if n==84 else 33
    hrs=take.shape['head']
    grey=take.role in CROWN
    low=take.role in RECEDING
    part=take.role in PARTING
    amount=r.uniform(.008,.023) if not grey else r.uniform(.005,.011)
    if take.role=='FLIGHT': amount=.0060
    take.hair_height=amount
    if take.role in ('CAP_L','CAPCOM','PAO','AFLIGHT'):
        amount+=.005
        take.hair_height=amount
    side=-1 if take.index in (3,4,6,11,13,15) else 1
    back=r.uniform(-.72,-.35)
    if take.role in ('GUIDO','RUST','MGR','CAP_M'):
        back=-.386
    if take.role=='CAPCOM': back=-.59
    if take.role=='CAP_M': back=-.345
    if take.role=='CAP_L': back=-.696
    if take.role in ('DIR','OPS','FAO'): back=-.748
    if take.role in ('FLIGHT','INCO'): back=-.411
    if take.role=='MGR': back=-.57
    comb_angle=r.uniform(1.4,3.65)
    phi=r.uniform(.0,2*pi)
    spot_width=r.uniform(.021,.044)
    spot_x=r.uniform(-.017,.015)
    spot_y=r.uniform(.018,.061)
    long=take.role in ('CAPCOM','OPS','DIR','GNC','AFLIGHT','TELMU')
    flattop=take.role in ('FLIGHT','FIDO','PAO','RUST','MGR')
    # Variation in side taper, crown height and shape at the occiput.
    wedge=r.uniform(-.004,.005)+(.005 if long else 0.)
    square=r.uniform(.5,1.5) if long else r.uniform(0.,.55)
    if flattop: square=1.68
    if grey and take.role!='MGR':
        spot_width*=1.24
        spot_y+=.014
    # Avoid an egg silhouette by doing the taper and crown separately.
    # Uneven squared block at the nape, slight height at the temple.
    # At the two rear desks the crown turns directly into the strips.
    # Give one an exposed thinning spot and the other a softer peppering.
    if take.role=='CAP_M':
        spot_width,spot_y,spot_x=.033,.064,.005
    if take.role=='MGR':
        spot_width,spot_y,spot_x=.041,.065,-.011
    if take.role=='OPS':
        spot_width,spot_y,spot_x=.020,.071,.011
    if take.role=='SURGEON':
        spot_width,spot_y,spot_x=.056,.047,.001
    rows=[]; coverage=[]; grain=[]
    for k in range(length):
        v=k/(length-1.)
        row=[]
        for j in range(n):
            a=2*pi*j/n
            si,co=sin(a),cos(a)
            hairline=back+(.32+.18*float(low)-back)*ease((.68-co)/1.54)
            hairline+=.146*gaussian(co-.08,.25)-.144*gaussian(co+.256,.13)
            hairline+=.049*sin(8*a+phi)+.019*cos(16*a+side)+.022*sin(27*a+phi)
            if co>.54: hairline+=.045*(1.-square)*co
            lat=hairline+v*(pi*.498-hairline)
            t,c=sin(lat),cos(lat)
            x,y,z=si*c,co*c,t
            sweep=x*side-.43+.205*y
            comb=cos(28*(x+y*.46)+phi-3*sin(3*a))
            partline=gaussian(sweep,.068)*ease((.73-y)/.29)*ease((z-.04)/.4) if part else 0.
            wave=sin(13*a+9.*v+phi+comb_angle*sin(2*a))
            combed=wave*.67+.3*comb+.34*cos(9*a-5.1*v+phi)
            combed+=.68*sin(30*a+7*v-2*side*sin(3*a))
            grain.extend((x+.26*side*y+.14*sin(2.7*z+phi)+.035*wave,
                          .48*y+.067*combed+.108*side*x,.29*z))
            whorl=gaussian(.082*x-spot_x,spot_width)*gaussian(.102*y-spot_y,spot_width*1.25)*ease((t-.26)/.5)
            mottled=1.+.26*combed-.14*wave
            silver=(.075 if grey else .01)*gaussian(co-.24,.34)
            if take.role in ('FLIGHT','MGR','INCO','PAO','SURGEON','PROCED'):
                silver+=.25*gaussian(z-.12,.331)*gaussian(co-.38,.43)
            # Keep the visible stripe down a part very narrow. The broken
            # diffusion near a clipped nape should let some skin through.
            stubble=.28*gaussian(v,.115 if not long else .054)
            crown=(.15*whorl+.85*ease((whorl-.16)/.78)) if grey else .032*whorl
            if take.role=='CAP_M': crown*=.66
            blend=clamp(.016*(1.+combed)+.071*gaussian(v-.16,.085)*float(low)+.57*partline+
                        (silver+stubble+crown)*mottled)
            coverage.append(blend)
            vol=amount*ease((t+.25)/1.04)
            lift=vol*(.70-.35*side*x-.10*y)+.0038*combed+.003*sin(5*a+phi)
            lift+=.0024*cos(19*a-4*v+phi)*gaussian(z-.5,.5)
            lift-=.009*partline+(.004 if grey else .001)*whorl
            lift*=ease(v/.08)*ease((1.-v)/.264)
            taper=.92+.115*ease(v/.075)
            broad=(.006+.006*square)*gaussian(t-.55,.32)
            broad+=.004*square*gaussian(t-.767,.20)+wedge*gaussian(t-.04,.24)
            R=.081*hrs*taper+broad+lift*.51
            Y=.101*hrs*taper+lift*.82+(.005+.002*square)*gaussian(t-.141,.44)
            Z=.120*hrs*taper+lift
            top=amount*(.43 if flattop else .74)*ease((v-.61)/.39)
            p=HC+Vector((x*R-side*.010*ease(z),y*Y-.010*max(-z,0.),z*Z+top))
            if flattop and z>.56:
                p.z-=.006*ease((z-.87)/.13)
            if co>.28:
                # Squared off back, short step above the neck. A few loose
                # combed ridges show in silhouette on the longer cuts.
                p.y+=(.004 if long else .002)*gaussian(v-.065,.021)
                p.y+=.006*gaussian(z+.025,.232)*gaussian(co-.70,.28)
                p.z-=.014*ease((co-.28)/.5)*gaussian(v,.144)
            if part:
                p.z+=.003*side*si*ease(t/.7)*ease((1.-v)/.12)
            row.append(p)
        rows.append(row)
    # The crown follows the sweep of the part. Use its exact surface to fit the bow.
    from mathutils.bvhtree import BVHTree
    f.panel(rows,take.hair,flip=True)
    f.faces.append(tuple(range(len(f.verts)-1,len(f.verts)-1-n,-1)))
    f.indices.append(0)
    take.hair_form=BVHTree.FromPolygons(f.verts,f.faces)
    ob=f.make('Crop','head',paint=coverage)
    flow=ob.data.attributes.new('CREW_Comb','FLOAT_VECTOR','POINT')
    flow.data.foreach_set('vector',grain)

def nape(take):
    # Width under the hairline. Round into the open neck of the collar,
    # keeping the two soft ridges either side of the vertebrae.
    f=Cut(take)
    profile=((1.493,.071,.061,.003,.0),(1.513,.065,.064,.006,.0),
             (1.541,.062,.062,.005,.14),(1.561,.061,.062,.002,.38),
             (1.578,.061,.061,-.003,.61),(1.595,.060,.058,-.009,.89),
             (1.617,.059,.057,-.015,1.))
    rows=[]; weights=[]
    size=.87+take.shape['build']*.13
    if take.role in ('MGR','RUST','INCO','GNC'): size*=1.058
    for h,x,y,offset,w in profile:
        ring=[]
        for j in range(20):
            a=pi-2*pi*j/20
            ridge=.0038*gaussian(abs(a)-.710,.31)-.0031*gaussian(a,.27)
            ridge+=.0012*cos(5*a+take.index)*gaussian(h-1.547,.007)
            ring.append(((x*size+ridge)*sin(a),offset+(y+ridge)*cos(a),h))
        rows.append(ring)
        weights.append({'neck':1-w,'head':w})
    f.panel(rows,take.skin,weights)
    ob=f.make('Nape')
    pigments=[]
    for h,x,y,offset,w in profile:
        near=.39*ease((h-1.558)/.044)+.22*gaussian(h-1.530,.018)
        for j in range(20):
            v=near+.14*gaussian((j-10)/10.,.16)
            pigments.extend((.031-v,-.03-v,-.072-v))
    flush(ob,pigments)

def ears(take):
    f=Cut(take)
    hrs=take.shape['head']
    for i in (1,-1):
        centre=HC+Vector((.082*i*hrs,.012,-.014))
        rot=xyz(10,11*i,-i*8)
        f.oval(centre,(.015,.018,.031),take.skin,11,7,rot)
        rim=[centre+rot@Vector((.010*i,-.0005+.013*sin(a),.024*cos(a)+.003))
             for a in (-1.56,-1.2,-.7,-.35,0,.52,1,1.6,2.1,2.5)]
        f.tube(rim,.0043,take.skin,6)
        f.oval(centre+Vector((.005*i,0,-.019)),(.009,.010,.012),take.skin,7,4,rot)
    ob=f.make('Ears','head')
    pigments=[]
    for pt in f.verts:
        outside=ease((abs(pt.x)-.082*hrs)/.016)
        v=-.28*(1.-outside)
        pigments.extend((v+.095,v-.108,v-.132))
    flush(ob,pigments)

def headset(take):
    # One light monaural set per head. The polished spring bow rides a thin
    # distance above the crown, with a slide block low on the temple.
    f=Cut(take)
    spring=finish('Spring_steel',shared.PORCELAIN,.248,.64)
    black=finish('Receiver',shared.CARBON,.28,.12)
    rubber=finish('Lead_jacket','1E1C1B',.54)
    nickel=finish('Hinge','868680',.34,.67)
    side=1 if take.role in LEFT_EAR else -1
    take.ear_side=side
    s=take.shape['head']
    tilt=(.050 if take.index%2 else -.029) if take.role in ASKEW else .023+.012*sin(3*take.index+1)
    tilt+=dict(FLIGHT=.023,CAPCOM=.026,OPS=.035,RUST=.009,FAO=.014,CAP_L=.015,MGR=.023).get(take.role,0.)
    def bow(t):
        raw=Vector((s*.097*sin(t),
                    .008+tilt*cos(t)+side*.006*sin(t),
                    s*(.014+.111*cos(t))+.78*take.hair_height*cos(t)))
        hit=take.hair_form.ray_cast(HC,raw.normalized())[0]
        # Spring bears against the hairstyle over the crown, and splays
        # around the temples. Ease the little rises and falls in the comb.
        if hit is None: return HC+raw
        want=hit+raw.normalized()*(.0041+.006*ease((abs(t)-.44)/.69))
        return want.lerp(HC+raw,ease((abs(t)-.78)/.62))
    coords=[bow(side*(1.56-i*3.020/32.)) for i in range(33)]
    # The bow bends over combed hair and bridges the part. Fair the
    # centreline as a strip of tempered spring steel, with its ends fixed.
    pts=coords
    for _ in range(5):
        pts=[pts[0]]+[.46*b+.27*(a+c) for a,b,c in zip(pts,pts[1:],pts[2:])]+[pts[-1]]
    pts=[p+(p-HC).normalized()*(.0029*sin(i*pi/32.)) for i,p in enumerate(pts)]
    # Leather beneath the glint of the head bow.
    f.tube(pts,.0070,black,8,.46,Y_AXIS)
    strip=[p+(p-HC).normalized()*.00355 for p in pts]
    f.tube(strip,.0059,spring,8,.42,Y_AXIS)
    # Short transverse reflection on the adjuster near one temple.
    for j in (4,len(strip)-8):
        f.tube(strip[j:j+4],.0084,nickel,8,.55,Y_AXIS)
        f.tube(strip[j+1:j+3],.0091,spring,8,.56,Y_AXIS)
    saddle=pts[-1]
    f.oval(saddle,(.007,.013,.020),black,8,5)
    for i in (-1,1):
        spans=pts[1:6] if i==side else pts[-6:-1]
        f.tube(spans,.0074,nickel,6,.55,Y_AXIS)
        f.oval(spans[1],(.005,.007,.007),black,8,4)
    cup=pts[0]+Vector((side*.005,-.002,-.008))
    f.oval(cup-Vector((side*.007,0,0)),(.011,.022,.025),rubber,12,7)
    f.oval(cup,(.014,.021,.027),black,14,8)
    f.oval(cup+Vector((side*.012,.0,.002)),(.004,.016,.019),spring,12,6)
    rim=[cup+Vector((side*.007,.019*cos(j*pi/8),.024*sin(j*pi/8))) for j in range(17)]
    f.tube(rim,.0022,nickel,5)
    f.oval(cup+Vector((side*.014,0,.002)),(.003,.010,.011),black,8,5)
    boss=cup+Vector((side*.010,-.011,-.005))
    f.oval(boss,(.009,.010,.010),black,8,4)
    boom=path([boss,boss+Vector((0,-.022,-.018)),HC+Vector((side*.082,-.084,-.048)),
               HC+Vector((side*.033,-.106,-.058))],5)
    f.tube(boom,.0024,nickel,6)
    f.tube([boom[-3],boom[-1]],.0048,black,7)
    take.jack=cup+Vector((side*.004,.007,-.029))
    f.tube([cup,take.jack],.0057,rubber,8)
    f.make('Headset','head')

def salon(take):
    nape(take)
    barber(take)
    ears(take)
    headset(take)

# ---- The listening leads ----------------------------------------------------
def cord_points(take,f,lag):
    # The first span rides the cup, the second the outside of the shoulder,
    # and the rest hangs. Vary the slack and the side it falls on. The lead
    # bridges the cut at CAPCOM and follows the route specified by LIFE.
    i=take.ear_side
    k=take.index
    r=take.role
    B=lambda name,p:take.point(f,name,p)
    start=B('head',take.jack)
    chest=lambda p:B('chest',p)
    leave=B('head',take.jack+Vector((i*.010,.008,-.025)))
    if r=='CAPCOM':
        # Insert's last point faces the controller. Approach it from above.
        p=[take.to_local@Vector(base.cue(*v)) for v in reversed(base.LEAD)]
        # Fixed-length top section. Excess wire hangs down between the
        # receiver and the upward bend of the relief, ready for the insert.
        import sim
        d=p[0]-leave
        lateral=Vector((d.x,d.y,0.))
        heading=lateral.normalized()
        total=.352/take.scale
        span=total
        for _ in range(3):
            coords=sim._catenary(lateral.length,d.z,span,26)
            drop=[leave+heading*x+Z_AXIS*h+lag*.46*sin(pi*k/26) for k,(x,h) in enumerate(coords)]
            span+=total-sum((b-a).length for a,b in zip(drop,drop[1:]))
        return [start]+drop[:-1]+path(p,5)
    shoulder=chest((i*.13,.115,1.493))
    back=chest((i*.173,.163,1.377))
    elbow=B('forearm.'+('L' if i>0 else 'R'),(.319*i,.0,1.189))
    shoulder.x+=i*.025*sin(k*1.75)
    # A few leads arrive from the front of the collar as in S69-39601.
    if k in (0,1,7,8,11,13,15,20):
        shoulder=chest((i*.133,-.129,1.478))
        back=chest((i*.183,-.155,1.311))
    if take.rust:
        shoulder=chest((-.105,.104,1.509))
        back=chest((-.13,.139,1.382))
    # Clear the high sleeve cap on a lifted arm or a well padded shoulder.
    if r in ('SURGEON','FAO'):
        shoulder=chest((i*.093,-.145,1.471))
        back=chest((i*.093,-.183,1.299))
    if r in ('MGR','GUIDO'):
        # Lead passes just behind the hand supporting the receiver.
        shoulder=chest((i*.097,.116,1.504))
        if r=='GUIDO':
            back=chest((i*.15,.168,1.377))
        else:
            back=chest((i*.113,.169,1.363))
    shoulder+=.08*lag
    back+=lag*.67
    b=base.STATIONS['CAPCOM' if take.rust else r]
    x=(.41+.048*cos(3*k))*-i
    if take.rust: x=.919
    exit=take.to_local@Vector(base.local(b,x,base.DESK_FRONT+.05,base.DESK-.082))
    take.socket=exit
    shelf=exit+Vector((.005*i,.098,-.084))
    out=elbow.copy()
    out.x+=.084*i
    out.y+=.144
    out.z-=.090
    out+=lag
    if take.rust:
        out=back+Vector((i*.16,.098,-.435))+lag
    if i>0: out.x=max(out.x,.368)
    else: out.x=min(out.x,-.368)
    arc=out.lerp(shelf,.53)
    arc.z=min(out.z,shelf.z)-.123-.104*(.5+.5*sin(1.92*k))
    arc.x+=i*.031
    arc.y+=.020
    arc+=lag
    if r in CROSSOVER:
        loop=[arc+Vector((i*.041,.040,.019)),arc+Vector((i*.028,-.031,-.031)),
              arc+Vector((-i*.021,.005,.004)),arc+Vector((0,.034,.073))]
    else:
        loop=[arc]
    # Bring the lead across the shoulder before letting it drop. Curvature
    # at each transition matters even though the wire is only one pixel.
    # Wind enough of the lead into the service loop that the other end
    # does not travel with the shoulder. Vary the height of its lowest point.
    bend=Vector((i*.01,.006,0))
    if take.rust: bend=Vector((.018,.024,0.))
    mid=back.lerp(out,.54)+bend
    if r=='GUIDO':
        mid.z-=.032
        mid.x-=.016*i
    fixed=[start,leave,shoulder,back,mid,out]
    shift=0.
    for step in range(6):
        knots=fixed+[v+Z_AXIS*shift for v in loop]+[shelf,exit]
        pts=path(knots,5)
        desk=b.y+base.DESK_FRONT
        mat=take.arm.matrix_world
        for j,p in enumerate(pts):
            q=mat@p
            z=q.z-b.z-base.DESK
            if -.11<z<.058:
                h=q.y-desk+.012
                q.y-=.5*(h+math.sqrt(h*h+.00016))*ease((z+.11)/.061)*ease((.058-z)/.058)
                pts[j]=take.to_local@q
        length=sum((b-a).length for a,b in zip(pts,pts[1:]))
        if not hasattr(take,'service_length'):
            take.service_length=length
        if abs(length-take.service_length)<.0004: break
        shift=min(.09,max(-.10,shift+.54*(length-take.service_length)))
    return pts

def cord(take):
    import numpy as np
    from closeup import perform
    f=Cut(take)
    rubber=finish('Lead_jacket','1E1C1B',.54)
    tape=finish('Cloth_tape','A19987',.73)
    track=np.array([tuple(take.point(k,'head',take.jack)) for k in range(N_SAMPLES)])
    lag=perform.cloth_lag(track,amp=1.18,hz=2.65,damping=.48,cap=.011)
    frames=list(range(0,57,4))
    if take.role in LISTEN:
        first,last=LISTEN[take.role]
        frames=sorted(set(frames+list(range(first-3,min(last+6,57)))))
    def draw(k):
        pts=cord_points(take,k,Vector(lag[k])*ease((56-k)/5.))
        radius=[(.0025 if take.role=='CAPCOM' else .0030) if j>=2 else .00396 for j in range(len(pts))]
        if take.role in REPAIR:
            for j in range(7,10): radius[j]=.0054
        return around(pts,radius,6,guide=X_AXIS)
    f.panel(draw(0),rubber,ends=True)
    if take.role in REPAIR:
        f.mats.append(tape)
        f.indices[7*6:9*6]=[1]*12
    ob=f.make('Loop_cord')
    cloth_keys(ob,draw,frames)
    if take.role!='CAPCOM':
        # Strain relief and ring on the underside of the laminate. LIFE owns
        # the once-visible plug and jack at CAPCOM.
        g=Cut(take)
        metal=finish('Ferrule','8C8177',.34,.78)
        hub=take.socket
        z=Z_AXIS/take.scale
        g.tube([hub+t*z for t in (-.003,.005,.021,.028,.04)],[.004,.007,.009,.012,.012],rubber,9)
        g.tube([hub+t*z for t in (.035,.037,.082-base.LEDGE_THICK)],[.011,.015,.015],metal,10)
        g.make('Socket')

def build():
    if base.shot_id() != 'S2':
        return
    grip = chair_grip()
    arms = place_people()
    import figures
    for i,arm in enumerate(arms.values()):
        take=Performance(arm,i,grip)
        adjust_kit(take)
        skin_tone(take)
        wardrobe(take)
        salon(take)
        cord(take)
    bpy.context.scene.frame_set(1)
    for arm in arms.values():
        figures.link_lights(figures.parts(arm))
