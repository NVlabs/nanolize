"""S1. Fit the driver to the bucket and solve both arms from the wheel and finger movements.
All transforms below use the car or the pilot's seat coordinates, never world
coordinates. Only the returned Motion is keyed, on the figure's own armature.
"""
import os
import numpy as np
import operate
from operate import body as B
from operate.body import X, Y, Z, DEG, unit, rot, frame, at, inv
import channels
import world as W

# The fifth coordinate rolls the index about its own long axis.
# The first four are abduction, MCP, PIP and DIP, all in degrees.
# For each hook, the rows are the crest pose and quadratic offsets
# to the wrap / to the blade. The right finger turns out beside the
# tube before seating its pad. The smaller left hook goes straight in.
UP_PATH = (
    (
        (11.96, 1.35, 69.32, 65.54, -10.93),
        (4.76, -12.11, 14.0, -9.67, 4.07),
        (4.19, -0.28, -8.22, 11.55, -13.25),
    ),
    (
        (12.83, 5.37, 43.3, 28.57, -0.51),
        (3.8, -15.09, -2.47, 6.95, 16.45),
        (1.24, 1.43, -6.11, -0.55, -10.96),
    ),
)
DOWN_PATH = (
    (
        (-6.53, -3.86, 78.97, 41.25, 12.85),
        (1.88, -11.63, 9.23, -5.93, 3.51),
        (-2.6, -6.88, 4.82, -0.64, -0.91),
    ),
    (
        (-3.66, 3.05, 84.87, 45.14, 13.46),
        (2.67, -3.27, 4.99, -10.32, 1.53),
        (-2.45, -15.8, 10.52, 1.85, 0.29),
    ),
)
BESIDE = (-11.70, 15.00, 47.20, 31.60, 10.)
AT_REST = (-14.92, 30.90, 10.50, 61.87, 18.)
FULL_TRAVEL = (-13.70, 29.63, 18.37, 62.31, 18.)


STATURE, BUILD, SEED, RECLINE = 1.73, -.65, 387, 5.
STRIDE = 5                 # 96 Hz, includes every frame centre
TO_CAR = np.array([[0.,1.,0.],[-1.,0.,0.],[0.,0.,1.]])


# Index of the clamped point in a right hand. The left hand is
# mirrored. Its image in the wheel never changes, even when the
# pressure centroid moves as a finger reaches or the wrist rolls.
GRIP_ELEVATION = 23.39
PALM_ANCHOR = np.array([.06468,.01389,-(.01444+W.WHEEL_TUBE)])


def short_reach():


    reach = W.WHEEL_C[0] - W.SEAT_H[0]
    return smooth((.482 - reach)/.130)


def fit(body):
    # The H reference is in the compressed cushion.
    return frame(TO_CAR, np.array(W.SEAT_H) + Z*.010 - TO_CAR @ body.J["pelvis"])


def person():
    body = B.Body(STATURE, BUILD, SEED, RECLINE, floor=W.SEAT_H[2] - W.FLOOR_Z - .090)
    A = fit(body)
    # Fit the neutral torso between the two seat datums. Keep head
    # proportions, skull-to-C7 length and the hip point unchanged.
    s = STATURE/1.756
    J = body.J
    up = body.up
    skull = up([0.,.112*s,body.m["sitting height"]-.5*body.m["head height"]])
    reach = at(inv(A),np.array(W.HELMET_C))-skull
    forward = short_reach()
    height = J["neck"][2]-J["pelvis"][2]
    def fit_back(P):
        v = (P[2]-J["pelvis"][2])/height
        # The lumbar and thoracic spine bear back against the seat
        # while the head comes forward.
        return P+reach*smooth(v)-Y*(.005+.046*forward)*np.sin(np.pi*np.clip(v,0.,1.))**2
    body.up = lambda P: fit_back(up(P))
    for bone in ("lumbar","chest","collar.R","collar.L","skull","crown","neck"):
        J[bone] = fit_back(J[bone])


    body.L1 = body.m['upper arm'] = .307
    body.L2 = body.m['forearm'] = .241
    for side, sg in (('L', -1), ('R', 1)):
        # A long index (91.4 mm, vs 94.7 for the middle), straight
        # neutral axis. Set this before constructing bind and skin.
        hand = body.hand(side)
        hand.len['index'] *= 1.065
        hand.len['thumb'] *= .94
        hand.dir['index'] = X.copy()
        # Spacing of the knuckles, in the frame of the palm. Give the
        # index room to pull without brushing the next finger.
        hand.joint['middle'] += np.array([-0.00265, -0.00285, 0.0])
        hand.joint['ring'] += np.array([-0.00155, -0.00265, 0.0])
        hand.joint['little'] += np.array([-0.001, -0.0021, 0.0])
        # Protracted shoulders. The knees lie either side of the column.
        body.J["shoulder."+side][1] = W.SEAT_H[0] + .010 - .082*forward - A[0,3]
        body.J["shoulder."+side][2] = W.SHOULDER_Z + .003 - A[2,3]
        body.J["shoulder."+side][0] = sg*.153
        body.J["hip."+side][0] = sg*.089
        body.J["knee."+side][0] = sg*.115
        body.J["ankle."+side][0] = sg*.076
    # Model the sleeves with the arms at the wheel, elbows low.
    # The generic relaxed arm can have an elbow higher than the
    # shoulder on the left. Sew the sleeves on a mirrored wheel hold.
    bind = body.bind()
    for side in ('L','R'):
        F = inv(A) @ rim_hand(np.zeros(1),side)[0]
        bind['arms'][side] = body.arm(side,F[:,:3,3],F[:,:3,:3],swivel=30.)
    return body


def smooth(u):
    x = np.clip(u, 0., 1.)
    return x*x*(3.-2.*x)


def curve(a, keys, values):
    # C1 between measured grips. Settle into a reversal without overshoot.
    v = np.array(values, dtype=float)
    dx = np.diff(keys)
    slopes = np.diff(v) / dx
    m = np.zeros_like(v)
    u, w = slopes[:-1], slopes[1:]
    good = (u * w) > 0.
    m[1:-1][good] = (2*u[good]*w[good]) / (u[good]+w[good])
    i = np.clip(np.searchsorted(keys, a)-1,0,len(dx)-1)
    x = np.clip((a-np.asarray(keys)[i])/dx[i],0.,1.)
    return (v[i] + x*x*(3.-2.*x)*(v[i+1]-v[i])
            + dx[i]*x*(1.-x)*((1.-x)*m[i]-x*m[i+1]))


def rim_hand(steer, side):
    # Express both hands in a mirror pair of right-handed frames. a is
    # positive on the rising side of the wheel. Same piece of suede all
    # the way round. The wrist can hinge round the contact and the low
    # hand can cup as it comes in towards the body.
    sign = 1 if side=='R' else -1
    a = steer * (sign/DEG)
    knots = [-80,-68,-54,-25,0,36,57,80]
    # Interpolate elbow swivel for seat height, independently of
    # the hand's station, roll and local knuckle angles.
    raised = np.clip((W.SHOULDER_Z-.82)/.070,0.,1.)
    if side == 'R':
        seated = [18,13,11.5,28,35,36,42,51]
        high = [21,19,17,33,31,29,36,45]
    else:
        seated = [15,12,10,7,7,29,39,51]
        high = [16,14,11,9,8,28,40,48]
    swivel = curve(a, knots, seated)*(1.-raised) + curve(a, knots, high)*raised
    tilt = curve(a, knots, [25.0, 34.0, 41.81, 41.81, 41.81, 41.81, 41.81, 36.0])
    roll = curve(a, knots, [0.0, -8.0, -17.94, -17.94, -17.94, -17.94, -17.94, -17.94])
    turn = rot(Z, GRIP_ELEVATION*DEG)
    back = turn @ rot(Y, (90.+roll)*DEG) @ rot(Z,tilt*DEG)
    palm = PALM_ANCHOR
    grip = frame(back, W.WHEEL_R*turn[:,0]-back@palm)
    if sign<0:
        grip = np.diag([-1.,1.,1.,1.]) @ grip @ np.diag([1.,-1.,1.,1.])
    # Four angles at each digit. Thumb lies down the inner face of the tube.
    # On the low side the MCP joints take over the curl from the wrist.
    # Index, middle, ring and little follow the thumb in each row.
    shapes = np.array([
        [[16.2, 20.5, 38.2, 44.7], [13.9, 68.7, 62.9, 57.4], [-8.1, 89.4, 65.0, 38.9], [-3.1, 89.8, 55.7, 37.4], [6.3, 90.0, 40.9, 7.7]],
        [[13.9, 11.3, 48.2, 49.8], [15.0, 57.7, 74.7, 54.5], [-9.0, 80.4, 67.6, 50.1], [-6.1, 90.0, 58.2, 32.5], [3.8, 90.0, 50.3, 13.7]],
        [[10.4, 15.6, 52.9, 52.6], [9.2, 47.2, 78.8, 54.2], [-12.3, 88.7, 62.0, 46.1], [-3.9, 90.0, 61.0, 29.4], [4.3, 90.0, 61.9, 25.6]],
        [[14.5, 10.6, 58.8, 56.1], [15.0, 54.4, 76.4, 53.8], [-13.8, 89.5, 63.8, 41.5], [1.4, 90.0, 60.2, 26.4], [5.0, 90.0, 57.8, 6.5]],
    ],float)[[0,1,2,2,2,2,2,3]]
    Q = {dg: DEG*np.stack([curve(a,knots,row) for row in shapes[:,k].T],1)
         for k,dg in enumerate(B.DIGITS)}
    return B.turned(B.mount(W.WHEEL_C,W.WHEEL_AXIS),steer)@grip,Q,swivel


def gear_action(side,t,shifts,lever,fingers):
    """The working index rides the measured stroke of its own plate."""
    up = side=='R'
    key = fingers['index']
    pull = np.clip(lever*(-1. if up else 1.)/W.LEVER_THROW,0.,1.)
    first,second = np.array(UP_PATH if up else DOWN_PATH)
    rest = np.array(AT_REST)
    throw = np.array(FULL_TRAVEL)-rest
    axial = np.zeros(len(t))
    runs=[]
    for ev in shifts:
        if (ev['gear']>ev['was']) != up:
            continue
        if not runs or ev['t']-runs[-1][-1]['t'] > .5:
            runs.append([])
        runs[-1].append(ev)
    for i,run in enumerate(runs):
        begin,end = run[0],run[-1]
        fire,let = begin['t'],end['t']


        if up and fire<20.:
            if begin['was']==3:
                lead,crest,down,again,finish=.472,.332,.231,.217,.357
            elif fire>19.:
                lead,crest,down,again,finish=.590,.438,.305,.230,.452
            else:
                lead,crest,down,again,finish=.500,.346,.233,.224,.370
        elif up:
            lead=-begin.get('digit_unhook',-.51)
            crest=fire-begin.get('t_first',fire-.397)
            down=fire-begin.get('t_low',fire-.229)
            again=max(.225,begin.get('digit_up',.20)+.012)
            finish=begin.get('digit_hooked',.385)
        else:
            lead=.622 if len(run)>1 else .594 if fire<20. else .568
            finish=.332 if len(run)>1 else .362 if fire<20. else .386
            # Three successive pulls separated by more than half a
            # second. Share the available time after the lever returns
            # and come back into the grip between each pair.
            if i:
                dt=fire-runs[i-1][-1]['t']
                lead=min(lead,.08+.53*(dt-.20)-.016)
            if i+1<len(runs):
                dt=runs[i+1][0]['t']-let
                finish=min(finish,.12+.47*(dt-.20)-.016)
            down=np.clip(lead-.210,.094,.380)
            crest=down+.535*(lead-down)
            again=.12+0.605*(finish-.12)
        start,close=fire-lead,let+finish
        trel=end.get('t_release',let+.12)
        stroke=np.flatnonzero((t>=let-.02)&(t<=let+.28)&(pull>1.e-5))
        if stroke.size:
            trel=t[min(stroke[-1]+1,len(t)-1)]
        z=np.flatnonzero((t>start)&(t<close))
        if not len(z):
            continue
        h=t[z,None]
        wrap=np.column_stack((key[z]/DEG,np.zeros(len(z))))
        def arc(q,target,lo,hi,offset=0.,bias=0.):
            # A short acceleration and deceleration separated by a
            # near-uniform traverse. Bias spends more time in the
            # steeper part of a segment without moving its endpoints.
            t01=np.clip((h-lo)/(hi-lo),0.,1.)
            ramp=0.190
            v=np.minimum(t01,1.-t01)
            v=np.where(v<ramp,.5*v*v/ramp,v-.5*ramp)/(1.-ramp)
            w=np.where(t01<.5,v,1.-v)
            w+=bias*w*(1.-w)
            return q+w*(target-q)+(4.*w*(1.-w))*offset
        q=arc(wrap,first[0],start,fire-crest,first[1],.28 if up else -.49)
        q=arc(q,np.array(BESIDE) if up else rest,fire-crest,fire-down,first[2],0. if up else .25)
        if up:
            q=arc(q,rest,fire-min(down,.196),fire-.086)
        q+=pull[z,None]*throw
        if up:
            turn=trel+0.560*(let+again-trel)
            q=arc(q,np.array(BESIDE),trel,turn)
        else:
            turn=trel
        q=arc(q,second[0],turn,let+again,second[2],-.13 if up else -.43)
        q=arc(q,wrap,let+again,close,second[1],.48 if up else .23)
        q=np.clip(q,[-15.,-20.,0.,0.,-18.],[15.,90.,105.,78.,20.])
        key[z]=q[:,:4]*DEG
        axial[z]=q[:,4]*DEG
    return axial


def pose_arm(m, side, chest, F, Q, swivel, pressure, axial):
    # Carry the transforms of this specific articulated grip into the
    # kit's bind pose. Same bone convention as operate.plan.
    body=m.body
    # When the wrist drops, advance the outer end of the collar.
    # The higher seat needs more protraction to clear the side wing.
    # Ease off as the wrist rises so the cuff stays clear of the rim.
    raised = np.clip((W.SHOULDER_Z-.82)/.070,0.,1.)
    drop = body.J['shoulder.'+side][2] - F[:,2,3]
    low = smooth((drop - (.006 + .060*raised))/.130)
    free = 1.-smooth((-drop + .005 + .070*raised)/.180)
    if side == 'R':
        turn = (3.5 + 12.*raised*free + (6. + 8.*raised)*low)*DEG
    else:
        turn = -(9.*raised*free + (6. + 10.*raised)*low)*DEG
    shrug = B.about(body.J['collar.'+side],rot(Z,turn))
    a = body.arm(side,F[:,:3,3],F[:,:3,:3],chest=chest@shrug,swivel=swivel,rate=m.rate)
    bind = body.bind()
    hand, rest = body.hand(side), bind["arms"][side]
    m.arms[side],m.frames[side],m.fingers[side] = a,F,Q
    SC,S = a.collar
    v0 = unit(at(chest,body.J["shoulder."+side])-SC)
    v1 = unit(S-SC)
    ax = np.cross(v0,v1)
    sn = np.linalg.norm(ax,axis=-1)
    R = rot(np.where(sn[:,None]>1e-12,unit(ax),X),np.arctan2(sn,(v0*v1).sum(axis=-1)))
    m.D["clavicle."+side] = B.about(SC,R)@chest
    for bone in ('upper_arm','forearm','wrist','hand'):
        m.D[bone+'.'+side] = a.frames[bone] @ inv(rest.frames[bone][0])
    Hr = rest.frames["hand"][0] @ hand.mirror
    for dg in B.DIGITS:
        G = hand.chain(dg,Q[dg])
        if dg == 'index':
            # The index also rolls about its long axis to turn its pad
            # toward the blade. Bind, limits and knuckles stay the same.
            along = B.about(hand.joint[dg],rot(X,axial))
            G = tuple(along@joint for joint in G)
        G0 = hand.chain(dg,bind["hands"][side][dg])
        for j in range(3):
            m.D["%s.%d.%s"%(dg,j+1,side)] = F @ hand.mirror @ G[j] @ inv(G0[j]) @ inv(Hr)
        lim = np.array(B.LIMITS['thumb' if dg=='thumb' else 'finger'])[1:,1]*DEG
        m.drive[dg+'.'+side] = np.clip(np.mean(Q[dg][:,1:]/lim,axis=1),0.,1.)
    m.drive['hold.'+side] = pressure
    m.drive['elbow.'+side] = a.elbow
    stats = ' '.join('%s %.1f..%.1f'%(k,x.min(),x.max()) for k,x in
                       [('inside',180.-a.elbow),('flex',a.flex),('side',a.dev),('twist',a.turn)])
    print('DRIVER arm',side,stats,'miss %.3f mm, excess %.2f degrees at %.3f s'%
          (a.miss.max()*1000.,a.excess.max(),m.t[a.excess.argmax()]))
    m.worst_excess=max(m.worst_excess,float(a.excess.max()))


def hand_load(t, acc, steer, events, rate):
    """Seat shock and effort reversing the wheel, with a quick take-up
    and a slower release. Suppress the squeeze on BOTH sides for a shift,
    including the two arches, so that only the working index moves.
    """
    vertical = np.abs(acc[:,2])
    speed = np.abs(np.gradient(steer)*rate)
    hit = smooth((vertical-1.35)/8.)
    effort = smooth((speed-.20)/3.)
    target = 1. - (1. - .97*hit)*(1. - .66*effort)
    load = np.zeros_like(t)
    for i in range(1,len(t)):
        tau = .039 if target[i]>load[i-1] else .136
        load[i] = target[i] + (load[i-1]-target[i])*np.exp(-1./(rate*tau))
    for ev in events:
        dt = t - ev['t']
        load *= smooth((-dt-.63)/.115) + smooth((dt-.61)/.17)
    return load


def squeeze(Q, load):
    # Close into the padding, against the same point of purchase.
    # The ring and little MCP joints are already at the stop.
    for digit, curl in (
            ('thumb',  (0., .00, .26, .42)),
            ('index',  (0., .51, .52, .28)),
            ('middle', (0., .40, .76, .40)),
            ('ring',   (0., .00, .94, .54)),
            ('little', (0., .00, .76, .52))):
        Q[digit] += (load*DEG)[:,None]*np.array(curl)


def solve(body, data_dir=None):
    D = channels.load(data_dir or os.path.join(os.path.dirname(__file__),'data'))
    rate = float(D.rate)/STRIDE
    t = np.asarray(D.t)[::STRIDE]
    steer,acc,head = (np.asarray(D[k],float)[::STRIDE] for k in ('steer','seat_acc','head'))
    lever = np.asarray(D['lever'],float).reshape(-1)[::STRIDE]
    m = operate.Motion(body,rate,len(t),t0=t[0])
    A = fit(body)
    Ai = inv(A)
    lean = body.respond(acc,rate,harness=True,helmet=True)
    lean['head_pitch'] = head[:,4] - lean['pitch'] + RECLINE*DEG
    lean['head_roll'] = head[:,3] - lean['roll']
    lean['head_yaw'] = head[:,5]
    # Helmet centred exactly on the keyed head, even after fitting the hips.
    s = body.stature/1.756
    c = body.up([0.,.112*s,body.m["sitting height"]-.5*body.m["head height"]])
    head_R = rot(Z,head[:,5]) @ rot(Y,head[:,4]) @ rot(X,head[:,3])
    m.D["head"] = Ai @ frame(head_R,head[:,:3]) @ frame(TO_CAR@body.lean_matrix.T,np.zeros(3)) @ frame(np.eye(3),-c)
    # Close the neck chain under the measured helmet motion. The harness
    # resists pitch and roll with the seat spring response. Vertical give
    # of the spine is constrained by the distance from C7 to the skull.
    # No second independent bounce between the helmet and the collar.
    J = body.J
    cranial = at(m.D['head'], J['skull'])
    lower = at(body.trunk(lean)['chest'], J['neck'])
    segment = J['skull'] - J['neck']
    v = cranial-lower
    length2 = segment @ segment
    available = length2-v[:,0]**2-v[:,1]**2
    if np.min(available) < 0.:
        # Never move the keyed head to mask a disagreeing seat datum.
        # A different or provisional set can overextend the neck.
        print('DRIVER check HELMET_C against data, horizontal neck reach exceeded by %.2f mm' %
              (1000.*(np.sqrt(length2-np.min(available))-np.sqrt(length2))))
    dz = np.sqrt(np.maximum(0.,available))
    lean['heave'] += v[:,2] - dz
    for bone,Dm in body.trunk(lean).items():
        if bone != 'head':
            m.D[bone] = np.broadcast_to(Dm, (len(t),4,4))
    pivot = at(m.D['chest'], J['neck'])
    axis0 = unit(at(m.D['neck'], J['skull'])-pivot)
    axis1 = unit(cranial-pivot)
    swing = np.cross(axis0,axis1)
    angle = np.arctan2(np.linalg.norm(swing,axis=1), np.sum(axis0*axis1,axis=1))
    m.D['neck'] = B.about(pivot,rot(unit(swing),angle)) @ m.D['neck']
    shifts = list(D.events('shift'))
    load = hand_load(t,acc,steer,shifts,rate)
    for side in ('R','L'):
        F,Q,swivel = rim_hand(steer,side)
        squeeze(Q,load)
        swivel -= .55*load
        pressure = np.ones(len(t))
        axial = gear_action(side,t,shifts,lever,Q)
        pose_arm(m,side,m.D["chest"],Ai@F,Q,swivel,pressure,axial)
    return m
