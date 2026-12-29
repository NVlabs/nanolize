"""Two people leaving the Fort-Lamy stand. Only S2 sees them.

Local +Y forward, +X person's right. A 1.78 m figure is the unit for the
tailoring. The last transform takes it to STATURE and the apron survey.
No dependencies on the ground, shadow rig or the camera. Deforming pieces
have absolute shape keys, rigid pieces their ordinary transform channels.

Motion lives in Walk, geometry in the functions below bake(). Change
MARKS to adjust the step lengths, base.HEEL_FRAMES owns the timing.
"""
from math import atan2, sqrt, sin, cos, pi, exp
from functools import partial
from types import SimpleNamespace as State
import numpy as np
import bpy
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
import base
import shared

# One fitted walk per entry in base.WALKS, in the same order.
PEOPLE = ('Cotton', 'Lilac')
SIDES = (-1, 1)
TAIL = 1
SEED = 7316
LOCKS = (64,88)
FLYAWAYS = (121,183)
HAIR_SIDES = 80
N_OUTER = 36
N_LEG = N_OUTER+12
LOOP_ANGLES = (-2.3,-1.34,-.49,.14,.69,1.4,2.3)
FINGER_LENGTHS = (.058,.075,.078,.071)
HEIGHT = 1.78
THIGH, TIBIA = .438, .422
# Heel strike marks, distance from the start along the survey in metres.
# Third step has to reach quite far towards the last survey mark so that
# the trailing foot can come through, land, and actually stay there.
MARKS = ((.874, 1.665, 2.419, 2.681), (1.041, 1.767, 2.484, 2.633))
# A key per exposure during the walk, sparser once the shoes are down.
STILL = base.LAST_BAR - 1
FRAMES = tuple(range(STILL+1)) + tuple(range(STILL+4,217,4))
Z = np.array((0.,0.,1.))
Y = np.array((0.,1.,0.))
WIND = np.array(base.WIND_UV)/base.WIND_SPEED


def rx(a):
    c,s=cos(a),sin(a)
    return np.array(((1.,0.,0.),(0.,c,-s),(0.,s,c)))


def ry(a):
    c,s=cos(a),sin(a)
    return np.array(((c,0.,s),(0.,1.,0.),(-s,0.,c)))


def rz(a):
    c,s=cos(a),sin(a)
    return np.array(((c,-s,0.),(s,c,0.),(0.,0.,1.)))


def unit(a):
    return a / sqrt(a@a)


def ease(a,b,x):
    x=max(0.,min(1.,(x-a)/(b-a)))
    return x*x*(3-2*x)


def smooth(x):
    q=np.clip(x,0,1)
    return q*q*(3-2*q)


def ramp(x, keys):
    """Hermite, clamped outside a run. Give slopes in units per frame."""
    if x <= keys[0][0]:
        return keys[0][1]
    for (a,u,du),(b,v,dv) in zip(keys,keys[1:]):
        if x <= b:
            t=(x-a)/(b-a)
            return u+(v-u)*t*t*(3-2*t)+(b-a)*t*(1-t)*((1-t)*du-t*dv)
    return keys[-1][1]


class Walk:
    def __init__(self, i):
        self.i=i
        self.scale=base.STATURE[i]/HEIGHT
        path=np.array(base.WALKS[i],float)[:,1:]
        self.start=path[0].copy()
        end=path[-1]-self.start
        self.length=np.linalg.norm(end)
        self.forward=end/self.length
        self.right=self.forward[[1,0]]*(1,-1)
        self.bend=(path[1]-self.start)@self.right
        self.yaw=atan2(-end[0],end[1])
        self.first=(1,-1)[i]
        self.name='BACKS_'+PEOPLE[i]+'_'
        self.arrive=base.HEEL_FRAMES[i]
        before=(13.1,18)[i]
        marks=MARKS[i]
        one=(.696,.707)[i]
        self.contact={j:(self.arrive[j],marks[j]) if j>=0 else
                           (self.arrive[0]+j*before,marks[0]+j*one)
                      for j in range(-3,4)}
        self.motion=[]
        for j,(t,d) in self.contact.items():
            along=d-(.381,.355)[i]
            speed=(.046,.0396)[i]
            if j==2:
                speed*=(.853,.904)[i]
                along+=(.007,.009)[i]
            if j==3:
                along=d-(.174,.099)[i]
                speed=(.0083,.0089)[i]
            self.motion.append((t,along,speed))
        t=self.arrive[-1]
        self.motion.extend(((t+5,marks[-1]-(.144,.044)[i],0.),
                            (t+8,marks[-1]-(.152,.053)[i],0.)))

    def point(self,d):
        x=d/self.length
        pos=self.forward*d+self.right*(4*x*(1-x)*self.bend)
        yaw=self.yaw-atan2(4*(1-2*x)*self.bend,self.length)
        return np.array((*pos,0.))/self.scale,yaw

    def placement(self,j):
        _,d=self.contact[j]
        side=self.first*((-1)**j)
        c,a=self.point(d)
        off=(.083,.074)[self.i] + ((.021,.006)[self.i] if j>=2 else 0.)
        c+=rz(a)[:,0]*side*off
        # Open the last two toe angles differently as the walk brakes.
        # This heading is held right through the corresponding plant.
        toe_out=(.112,.08)[self.i]
        if j==2:
            toe_out+=(.018,.249)[self.i]
        if j==3:
            toe_out+=(.151,.141)[self.i]
        return c, a-side*toe_out

    def foot(self,side,f):
        """Roll the last over heel then ball. During single support the
        entire footprint and its heading are constant in apron space."""
        j=0 if self.first==side else 1
        if f>=self.arrive[j+2]:
            j+=2
        elif f<self.arrive[j]:
            j-=2
        at=self.contact[j][0]
        c,a=self.placement(j)
        rise=0.
        toe=0.
        finish=j==1
        strike=.088 if j==3 else .197
        pitch=strike*(1-ease(at,at+3.25,f))
        if j<2:
            mid,end=self.contact[j+1][0],self.contact[j+2][0]
            # Roll over a planted ball. On the last transfer the toe
            # stays behind a little longer, as the other leg takes weight.
            peel=(3.55,3.23)[self.i] if finish else 2.25
            off=mid+peel
            exit_angle,exit_rate=(.611,.086) if finish else (.658,.142)
            if f>mid-6:
                q=(.245,.091) if finish else (.273,.135)
                pitch=-ramp(f-mid,((-6,0,0),(-2,.09,.052),(0,*q),
                                   (peel,exit_angle,exit_rate)))
            if f>off:
                t=(f-off)/(end-off)
                nxt,b=self.placement(j+2)
                if finish:
                    # On the braking step the sole finishes peeling
                    # off before the toe starts to travel forward.
                    swing_t=t-.024*(1-ease(.024,.36,t))
                    u=ramp(swing_t,((0,0,0),(.28,.217,1.32),(.68,.801,1.22),
                              (.91,.981,.41),(1,1,0)))
                    # The last right heel swings briskly past the planted
                    # ankle and decelerates into a short closing step.
                    # Let the shin sweep through, then spend the extra
                    # time lowering the foot. Hold the same heel marks.
                    cross=.42-.057*self.i
                    u+=(.22+.31*self.i)*(swing_t-cross)*exp(-((swing_t-cross)/.193)**2)*ease(.03,.19,swing_t)
                    u+=.094*self.i*(swing_t-.414)*sin(pi*max(0.,swing_t))**2
                else:
                    u=ramp(t,((0,0,0),(.34,.264,1.39),(.702,.789,1.16),(1,1,0)))
                arc=.021+.036*self.i*finish*ease(.11,.495,t)
                c=c+(nxt-c)*u+rz(a)[:,0]*(arc*side*sin(pi*t)**2)
                a+=(b-a)*u-.042*side*sin(pi*t)**2
                # Let the instep unfold while the shoe is passing under
                # the knee. At the low point the tip just clears the pad.
                # Keep one descending ankle arc all the way into contact.
                h0=.083*cos(exit_angle)+.153*sin(exit_angle)
                speed=exit_rate*(end-off)
                dh=(.153*cos(exit_angle)-.083*sin(exit_angle))*speed
                if finish:
                    pitch=ramp(t,((0,-exit_angle,-speed),(.121,-.698,0),
                           (.44,-.194,1.54),(.713,.061,.31),(.929,.091,0),(1,.088,0)))
                    height=ramp(t,((0,h0,dh),(.154,.187,0),(.478,.124,-.215),
                               (.687,.104,-.028),(.896,.099,-.046),(1,.0883,-.151)))
                else:
                    pitch=ramp(t,((0,-exit_angle,-speed),(.126,-.814,0),
                           (.431,-.323,2.24),(.702,.127,.932),(.923,.212,0),(1,.197,-.26)))
                    height=ramp(t,((0,h0,dh),(.167,.198,0),(.445,.141,-.302),
                               (.633,.112,-.035),(.877,.109,-.042),(1,.0939,-.20)))
                # A little more lift on the tall walker's longer swing.
                height+=(.002-.0038*self.i+.0014*side)*sin(pi*t)**2
                height+=.007*self.i*finish*sin(pi*t)**2
                if finish:
                    # A last, short curl of the heel. The extra
                    # flexion dies out before the knee straightens.
                    curl=ease(.045,.257,t)*(1-ease(.257,.586,t))
                    pitch-=(.074+.078*self.i)*curl
                    height+=(.015+.015*self.i)*curl
                pivot=.153-.217*ease(-.018,.04,pitch)
                rise=height-.083*cos(pitch)+pivot*sin(pitch)
                toe=ease(.035,.41,t)
            toe=(1-toe)*max(0.,-pitch)
        # Lowest point on the rolled welt, in local space.
        pivot=.153-.217*ease(-.018,.04,pitch)
        rot=rz(a)
        shoe=rot@rx(pitch)
        p=c+(rot[:,1]-shoe[:,1])*pivot+Z*rise
        return State(origin=p,rot=shoe,ankle=p+shoe[:,2]*.083,
                     pitch=pitch,yaw=a,rise=rise,flex=toe)

    def phase(self,f):
        for j in range(-2,3):
            t,t1=self.contact[j][0],self.contact[j+1][0]
            if f<t1:
                return pi*(j+(f-t)/(t1-t))
        return 3*pi+(f-self.arrive[-1])*.157

    def pose(self,f):
        """Solve the leg from the planted sole up, then the opposing
        shoulder and arm swing. The two bodies brake on different beats."""
        i=self.i
        t=self.arrive[-1]
        env=1-ease(t-19,t+5,f)
        phase=self.phase(f)
        carry=self.first*cos(phase)
        weight=self.first*sin(phase-.22)
        breath=sin(f*(.069+.009*i)+2.1*i+.23*sin(.04*f))
        d=ramp(f,self.motion)
        c,a=self.point(d)
        p=rz(a)
        feet={s:self.foot(s,f) for s in SIDES}
        settled=ease(t-10,t+8,f)
        sway=.036*weight*env+(.069,-.052)[i]*settled
        c+=p[:,0]*sway
        tilt=-.056*weight*env+(-.081,.071)[i]*settled
        pelvis=p@rz(.124*carry*env+(.031,-.046)[i]*settled)@ry(tilt)
        # Hip heights near midstance and in double support.
        c[2]=.933-(.053-.005*i)*(.5+.5*cos(2*phase-.265))*env
        c[2]+=.006*settled-.012*exp(-((f-t-1)/3.24)**2)
        for s,sh in feet.items():
            h=c+pelvis[:,0]*s*.091
            v=sh.ankle-h
            limit=sh.ankle[2]-h[2]+c[2]+sqrt(max(.01,(THIGH+TIBIA-.003)**2-v[:2]@v[:2]))
            c[2]=.5*(limit+c[2]-sqrt((limit-c[2])**2+.000061))
        legs={}
        for s,sh in feet.items():
            hip=c+pelvis[:,0]*s*.091
            axis=sh.ankle-hip
            length=sqrt(axis@axis)
            axis=axis/length
            front=rz(.44*a+.56*sh.yaw-s*.023)[:,1]
            pole=unit(front-axis*(front@axis))
            along=(THIGH**2-TIBIA**2+length**2)/(2*length)
            knee=hip+axis*along+pole*sqrt(max(0.,THIGH**2-along**2))
            legs[s]=State(hip=hip,knee=knee,ankle=sh.ankle,shoe=sh,front=front)
        # Allow the top of the body to carry on for part of a step.
        lag=self.phase(f-1.25)
        swing=(1-ease(t-15+i*4,t+7,f))
        turn=-self.first*(.092-.014*i)*cos(lag)*swing
        # Both tracks angle away from the viewer. Let the upper body
        # already carry a little of the turn where each walk will end.
        bank=ease(t-25,t+7,f)
        restturn=(-.106,.069)[i]*(1-bank)+(-.29,.235)[i]*bank
        lean=(-.099-.061*i)*(.64+.36*env+.19*i*settled)+.006*breath
        lean-=.022*exp(-((f-t)/4.)**2)
        # He lets the upper back round, then the neck, as he exhales.
        sag=i*ease(t-10,t+7,f)
        lean-=.091*sag
        rock=.026*weight*env+(.037,-.063)[i]*settled
        shoulders=p@rz(turn+restturn)@ry(rock)@rx(lean)
        release=ease(t-7,t+2,f)*(1-ease(t+2,t+8,f))
        lift=.0037*breath-.008*ease(t-2,t+5,f)+.003*env*cos(phase*2-.26)
        lift-=(.013-.004*i)*release+.013*sag
        shoulder=c+shoulders[:,2]*(.505+lift)
        # Two different inclinations as the weight comes off the toes.
        # The nearer man carries his chin a little higher once at rest.
        follow=ease(t-9,t+8,f)
        look=(-.128,.087)[i]-.037*cos(phase-.38)*env+(-.187,-.153)[i]*follow
        roll=rock*.45+.034-.094*i+(-.113,-.056)[i]*follow
        nod=-.135-.089*i+.023*env*sin(phase*2-.65)+(.119,-.146)[i]*follow-.061*release
        # A delayed dip of the shorter walker's chin over the third
        # footfall. He drops his gaze a little ahead of slowing down.
        nod-=.086*i*exp(-((f-49.)/8.6)**2)
        roll+=.043*sin(phase-.77)*env
        nod-=.143*i*ease(t-6,t+8,f)
        head=p@rz(look+restturn)@ry(roll)@rx(nod)
        nape=shoulder+shoulders@np.array((0.,.035+.017*i+.013*sag,.098-.007*i-.008*sag))
        arms={}
        for s in SIDES:
            # Ease the far walker's tired right shoulder forward and
            # down. Let the sleeve and the wrist follow the shoulder.
            slack=.5*(s+1)*i*ease(t-6,t+6,f)
            arm=shoulder+shoulders@np.array((s*(.174+.012*i)-.004*slack,
                                             .009+.027*slack,-.008*s-.023*slack))
            drive=-s*self.first
            # The tall walk leads with a bent left elbow. The shorter
            # walk is looser, the left elbow out from the side seam.
            delay=(.81+.65*s,1.55-.36*s)[i]
            sweep=drive*cos(self.phase(f-delay))*swing
            drag=drive*cos(self.phase(f-delay-1.28+.17*s))*swing
            coast=drive*cos(self.phase(f-delay-2.79))*swing
            after=exp(-((f-t-2.5)/3.2)**2)*(1-ease(t+5,t+8,f))
            if i==0:
                upper=-.184+(.227-.067*s)*sweep-.014*s
                bend=.427-.121*s+(.165-.062*s)*drag
                bend+=.068*(drag-sweep)
                upper+=settled*(-.101*s-.031)+.052*drive*after
                bend+=settled*(.074-.019*s)+.07*after
                spread=.159+.009*s-.027*sweep+.036*settled
                # The elbow takes a shorter arc than the palm. On the
                # far side it clears the hip before it swings forward.
                if s>0:
                    through=smooth((sweep+.35)/1.35)
                    upper-=.209*through
                    bend+=.302*through
                    # Leave daylight under the far elbow as the
                    # forearm comes around the outside of the belt.
                    reach=smooth(sweep)
                    spread+=.128*through+.087*reach
                    upper-=.058*reach
                    bend+=.141*smooth(drag)
                else:
                    upper-=.174*smooth(-sweep)+.091*settled
                    bend+=.071*smooth(sweep)+.079*smooth(-drag)+.187*settled
                    spread+=.043*settled
                    # A slight bend remains after the swing. The hand
                    # comes forward of the seam as the other finds the hip.
                    upper-=.067*settled
                    bend+=.232*settled
                tuck=.107+.31*smooth(sweep)+.182*settled
                inward=.06+.017*sweep+.026*s+.032*settled
            else:
                upper=-.236+(.172+.007*s)*sweep-.012*s
                bend=.38+.076*s+.13*drag+.084*(drag-sweep)
                upper+=settled*(.066*s-.086)+.085*drive*after
                bend+=settled*(.177-.257*s)+.037*after
                spread=.226-.068*s+.021*sin(phase-.39)*env+.082*smooth(-s*sweep)
                if s<0:
                    through=smooth((sweep+.25)/1.25)
                    upper-=.138*through-.126*settled
                    bend+=.235*through+.074*settled
                    spread+=.049*through-.085*settled
                else:
                    # This hand trails the loose shirt. A small outward
                    # arc leaves room for the hem to fly past the wrist.
                    back=smooth((-sweep+.29)/1.29)
                    upper+=.079*sweep+.05*back-.126*settled
                    bend+=.133*back+.186*settled+.082*drag
                    spread+=.069*back+.025*settled-.046*sweep
                tuck=.077+.13*smooth(drag)+.085*settled
                inward=.046-.009*s+.044*settled
            upper+=.004*breath
            ru=p@rz(turn*.65+restturn)@ry(-s*spread)@rx(upper)
            elbow=arm-ru[:,2]*.314
            # Forearm crosses towards the front of the hip. Flexion
            # outlasts the upswing, with a smaller delay in the wrist.
            rf=p@rz(s*tuck+restturn)@ry(s*inward)@rx(upper+bend)
            wrist=elbow-rf[:,2]*.262
            uncurl=.074+.04*s+.017*i+.073*(coast-sweep)
            roll=.19+.07*i+.09*s+.204*drag-.13*settled
            roll+=slack*.27
            # Radius turns over the ulna at the end of the backswing.
            # Leave the hanging palm turned a little out from the leg.
            roll-=.19*coast+.12*drive*env
            if not i and s<0:
                roll+=.58*settled
            hang=-.104-.11*drag+.073*(coast-drag)
            hang-=.165*slack+.16*(not i and s<0)*smooth(-coast)
            rh=rf@rx(hang)@rz(s*roll)@ry(uncurl*s)
            arms[s]=State(arm=arm,upper=ru,elbow=elbow,fore=rf,wrist=wrist,hand=rh)
        return State(i=i,f=f,loc=c,legs=legs,hips=pelvis,torso=shoulders,shoulder=shoulder,
                     arms=arms,head=head,nape=nape,breath=breath,lift=lift,env=env,
                     carry=carry*env,phase=phase)


def swatch(name,color,rough=.67,sheen=.0,tint=None,perspiration=False):
    mat=bpy.data.materials.new('BACKS_'+name)
    mat.diffuse_color=shared._linear(color)
    mat.use_nodes=True
    tree=mat.node_tree
    skin=tree.nodes.get('Principled BSDF')
    skin.inputs['Base Color'].default_value=mat.diffuse_color
    skin.inputs['Roughness'].default_value=rough
    skin.inputs['Specular IOR Level'].default_value=.36
    skin.inputs['Sheen Weight'].default_value=sheen
    skin.inputs['Sheen Roughness'].default_value=.735
    if tint:
        attr=tree.nodes.new('ShaderNodeAttribute')
        attr.attribute_name='BACKS_wear'
        attr.location=(-640,120)
        mix=tree.nodes.new('ShaderNodeMixRGB')
        mix.location=(-350,185)
        mix.inputs[1].default_value=mat.diffuse_color
        mix.inputs[2].default_value=shared._linear(tint)
        tree.links.new(attr.outputs['Fac'],mix.inputs[0])
        tree.links.new(mix.outputs[0],skin.inputs['Base Color'])
        m=tree.nodes.new('ShaderNodeMapRange')
        m.location=(-350,-56)
        m.inputs['To Min'].default_value=rough
        m.inputs['To Max'].default_value=rough+(-.19 if perspiration else .105)
        tree.links.new(attr.outputs['Fac'],m.inputs[0])
        tree.links.new(m.outputs[0],skin.inputs['Roughness'])
        if perspiration:
            # Sweat lies between the fibres and flattens the nap.
            dry=tree.nodes.new('ShaderNodeMapRange')
            dry.location=(-342,-368)
            dry.inputs['To Min'].default_value=sheen
            dry.inputs['To Max'].default_value=sheen*.27
            tree.links.new(attr.outputs['Fac'],dry.inputs[0])
            tree.links.new(dry.outputs[0],skin.inputs['Sheen Weight'])
    return mat


def materials():
    return dict(
        shirt=[swatch('Warm_poplin','#ECE4CA',.685,.49,'#968975',perspiration=True),
               swatch('Washed_lilac','#E7DFEB',.674,.46,'#8F817F')],
        rolled=swatch('Faded_return','#F0E7CB',.77,.31,'#A08A70'),
        stitch=[swatch('Folded_poplin','#C7BEA5',.761,.14,'#90785E'),
                swatch('Folded_lilac','#C9BFD2',.741,.125,'#8F7B74')],
        suit=[swatch('Blue_black_worsted','#464A57',.725,.31,'#9B8B78'),
              swatch('Tobacco_serge','#70604F',.743,.38,'#AC9073')],
        belt=swatch('Polished_harness','#39261E',.39,.0,'#866245'),
        heel=swatch('Stacked_leather','#2A2320',.638,0,'#97816B'),
        shoe=[swatch('Oxhide','#312727',.493,0,'#B39778'),
              swatch('Chestnut_leather','#422D24',.515,0,'#B29570')],
        skin=[swatch('Sienna','#A06748',.51,.056,'#673B2B'),
              swatch('Ochre','#B97E57',.548,.028,'#6E4936')],
        ends=hair_ends(),
        hair=[swatch('Cropped','#261F1C',.612,.19,'#6A5241'),
              swatch('Chestnut','#3A2823',.611,.246,'#755848')])


def hair_ends():
    # A small fraction of the backlight passes through fine groups of
    # hair. Only use on the thin outer strands, never on the scalp.
    m=swatch('Loose_ends','#483428',.557,.32)
    tree=m.node_tree
    scatter=tree.nodes.new('ShaderNodeBsdfTranslucent')
    scatter.inputs[0].default_value=shared._linear('#B48055')
    scatter.location=(0,-350)
    mix=tree.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.36
    mix.location=(302,192)
    tree.links.new(tree.nodes['Principled BSDF'].outputs[0],mix.inputs[1])
    tree.links.new(scatter.outputs[0],mix.inputs[2])
    out=tree.nodes.get('Material Output')
    out.location=(561,200)
    tree.links.new(mix.outputs[0],out.inputs[0])
    return m


# Mesh construction. Profiles run from the bottom up. A ring starts at
# centre back and follows the right-hand side towards the front.
def angles(n):
    a=np.arange(n)[None,:]*(2*pi/n)
    return a,np.sin(a),-np.cos(a)


def xyz(x,y,z):
    return np.stack(np.broadcast_arrays(x,y,z),axis=-1)


def power(a,power):
    return np.sign(a)*np.abs(a)**power


def loft(rows,n=24,exponent=1.):
    """Cross sections given as z, x and y radii, centre y, optional centre x."""
    v=np.array(rows,float).T[:,:,None]
    z,wx,wy,y=v[:4]
    a,xs,ys=angles(n)
    return xyz(wx*power(xs,exponent)+(v[4] if len(v)>4 else 0),
               wy*power(ys,exponent)+y,z)


def place(q,origin,rot):
    return (q.reshape((-1,3))@rot.T).reshape(q.shape)+origin


class Cloth:
    def __init__(self, first):
        self.first=first
        self.vertices=[]
        self.faces=[]
        self.indices=[]
        self.mats=[]
        self.masks=[]
        self.count=0

    def add(self,points,material,wear=0,cap=True,reverse=False,loop=True):
        m,n=points.shape[:2]
        self.vertices.append(points.reshape((-1,3)))
        if not self.first:
            return
        if material not in self.mats:
            self.mats.append(material)
        idx=self.mats.index(material)
        self.masks.append(np.broadcast_to(wear,(m,n)).ravel())
        ix=np.arange(self.count,self.count+n*m).reshape(m,n)
        self.count+=n*m
        current=ix[:-1]
        other=np.roll(current,-1,axis=1)
        f=np.stack((current,other,other+n,current+n),axis=-1)
        if not loop:
            f=f[:,:-1]
        f=f.reshape((-1,4))
        if reverse:
            f=f[:,::-1]
        self.faces.extend(f.tolist())
        self.indices.extend([idx]*len(f))
        if cap:
            self.faces.extend([ix[0,::-1].tolist(),ix[-1].tolist()])
            self.indices.extend([idx,idx])

    def data(self):
        return np.ascontiguousarray(np.concatenate(self.vertices),np.float32)

    def mesh(self,name):
        m=bpy.data.meshes.new(name)
        m.from_pydata(self.data().tolist(),[],self.faces)
        for material in self.mats:
            m.materials.append(material)
        m.polygons.foreach_set('material_index',np.array(self.indices,dtype=np.int32))
        m.polygons.foreach_set('use_smooth',np.ones(len(self.faces),dtype=bool))
        attr=m.attributes.new('BACKS_wear','FLOAT','POINT')
        attr.data.foreach_set('value',np.clip(np.concatenate(self.masks),0,1).astype(np.float32))
        m.update()
        return m


def bake(w,col,mat,poses,name,model,rigid=None):
    """Store all animation in the file. Shape key frames are in tenths,
    with a single time channel for each deformable piece."""
    name=w.name+name
    part=Cloth(True)
    model(part,poses[0],mat)
    ob=bpy.data.objects.new(name,part.mesh(name))
    col.objects.link(ob)
    ob.scale=(w.scale,)*3
    ob.rotation_mode='QUATERNION'
    ori=rz(base.YAW)
    anchor=np.array(base.at(*w.start))
    if rigid:
        last=None
        for p in poses:
            loc,rot=rigid(p)
            ob.location=anchor+ori@loc*w.scale
            q=Matrix(ori@rot).to_quaternion()
            if last is not None:
                q.make_compatible(last)
            ob.rotation_quaternion=q
            last=q
            ob.keyframe_insert('location',frame=p.f)
            ob.keyframe_insert('rotation_quaternion',frame=p.f)
        action=ob.animation_data.action
    else:
        ob.location=anchor
        ob.rotation_quaternion=Matrix(ori).to_quaternion()
        key=ob.shape_key_add(name='Basis',from_mix=False)
        keys=ob.data.shape_keys
        keys.name=name
        keys.use_relative=False
        key.interpolation='KEY_LINEAR'
        for k,p in enumerate(poses):
            if k:
                part=Cloth(False)
                model(part,p,mat)
                key=ob.shape_key_add(name='Pose_%03d'%p.f,from_mix=False)
                key.interpolation='KEY_LINEAR'
                key.data.foreach_set('co',part.data().ravel())
            # One linear time segment per run of regularly sampled poses.
            if (k==0 or k==len(poses)-1 or
                    p.f-poses[k-1].f != poses[k+1].f-p.f):
                keys.eval_time=key.frame
                keys.keyframe_insert('eval_time',frame=p.f)
        action=keys.animation_data.action
    action.name=name+'_Motion'
    for curve in action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation='LINEAR'
    return ob


# Model broad groups of hair to break up the rim and a soft edge over
# ears. Individual strands are well below the resolution of the shot.


def hair_surface(i,a,t):
    x,y=np.sin(a),-np.cos(a)
    ear=np.exp(-((y+.07)/.38)**2)
    if i==0:
        # Short, tight cut clearing the ears. A lower, uneven line at nape.
        edge=.046+.052*(1+y)+.022*ear+.006*np.sin(4*a+.7)
        height=.255
        width=.093
        depth=.111
    else:
        # A part swept off centre, hair grown out over the shirt stand.
        edge=.017+.064*(1+y)+.008*np.sin(5*a+.4)
        height=.264
        width=.1
        depth=.116
    edge+=.0025*np.sin(13*a+.9)+.0018*np.cos(23*a-.3)
    h=(edge-.14)/(height-.14)
    r1=np.arcsin(np.clip(h,-1.,1.))
    v=r1+(pi*.5-r1)*t
    radius=np.cos(v)
    z=.14+(height-.14)*np.sin(v)
    radius+=(.255+.086*i)*smooth((.145-z)/.119)
    radius*=(.831+.137*i)+(.169-.137*i)*smooth((t+.015)/.104)
    noise=.017*np.sin(12*a+14*t)*np.cos(25*t-4*a)+.014*np.cos(26*a-1.89)*np.sin(16*t)
    if i:
        noise+=.054*np.sin(6*a-4*t+.68)*np.cos(12*t+2.9*a)+.036*np.cos(15*a-10*t)
        # Roll the back under the ears. Sweep a higher wave off the
        # part so the light breaks near the temple, off centre.
        z-=.011*smooth((.108-z)/.093)*smooth(-y+.46)
        z+=.018*np.exp(-((t-.75)/.145)**2)*(.5+.5*np.cos(a+1.12))**3
    else:
        # Flatter crop, tapered nape and a higher left temple.
        top=np.exp(-((t-.673)/.235)**2)
        z+=top*(.003+.003*np.sin(5*a+.36)-.002*x)
        radius+=.066*top
        radius+=.036*np.exp(-((t-.34)/.23)**2)
        radius-=.066*smooth((.098-z)/.044)
        noise+=.025*np.cos(a*8-7*t)*np.sin(13*t+5*a)
    r=radius*(1+noise+.083*i*ear*np.exp(-((z-.127)/.058)**2))
    z+=radius*(noise*.034+.007*i*x*smooth((t-.27)/.45))
    x=x*r*width-.012*i*t**2+.005*np.sin(5*t)
    y=r*depth*y-.001-.015*i+.012*t-.012*i*np.cos(6*a+3*t)*(1-t)
    return xyz(x,y,z)


def hair(b,p,m):
    i=p.i
    a,x,y=angles(HAIR_SIDES)
    t=np.linspace(0,.998,27)[:,None]
    cap=hair_surface(i,a,t)
    b.add(cap,m.hair,.1+.085*np.sin(15*a+7*t)+.078*t)
    rng=np.random.default_rng(SEED+308*i)
    # Short, close to the skull on the tall person. On the other, larger
    # wavy clumps weighted at the ends with a little lift at the part.
    for k in range(LOCKS[i]):
        a0=k*2*pi/LOCKS[i]+rng.uniform(-.23,.23)
        tip=rng.uniform(-.015,.43)
        if k%3==0:
            tip=rng.uniform(-.031,.052)
        length=rng.uniform(.15,.36)+i*.175
        curl=rng.uniform(.15,.57)*(-1 if sin(a0)<0 else 1)
        width=rng.uniform(.005,.012) if not i else rng.uniform(.009,.018)
        depth=rng.uniform(.003,.006) if not i else rng.uniform(.005,.01)
        t=np.linspace(0.,1.,9)
        path_a=a0+curl*t+i*.16*np.sin(5*t+a0)
        path_t=tip+t*length
        pts=hair_surface(i,path_a,path_t)
        along=np.gradient(pts,axis=0)
        along/=np.maximum(.0001,np.linalg.norm(along,axis=1))[:,None]
        normal=pts-np.array((0.,-.006,.142))
        radial=np.cross(along,normal)
        radial/=np.maximum(.0001,np.linalg.norm(radial,axis=1))[:,None]
        normal=np.cross(radial,along)
        # Soft ends turning away from the skull. Some overhang the
        # ear and nape, the shorter ones are lost in the crop.
        free=(.002+.005*i)*rng.uniform(.45,1.43)
        fly=free*(1-t)**1.8*(1+.42*np.cos(7*t+a0))
        pts+=normal*((.002+.005*i)*np.sin(6*t+a0)-.002+fly)[:,None]
        pts[:,2]-=fly*.66
        radius=.112+.95*np.sin(t*pi)**.62
        ta,xx,yy=angles(7)
        q=pts[:,None,:]+radius[:,None,None]*(normal[:,None,:]*xx[:,:,None]*depth+
                                           radial[:,None,:]*yy[:,:,None]*width)
        b.add(q,m.hair,rng.uniform(.06,.21)+.07*np.sin(ta))
    loose_hair(b,p,m)


def loose_hair(b,p,m):
    """Tapered groups describing the flyaways at the part and ears."""
    i=p.i
    rng=np.random.default_rng(SEED+212+i)
    count=FLYAWAYS[i]
    a=rng.uniform(-pi,pi,(count,1))
    t=rng.uniform(.17,.985,(count,1))
    # Weight the longer ends towards the crest of the part.
    raised=smooth((t-.43)/.37)
    q=np.linspace(0,1,9)[None,:]
    spread=rng.uniform(-.185,.21,(count,1))
    turn=(.1+.22*i)*np.sin(a)+spread
    r=rng.uniform(.084,.199,(count,1))*(1+.42*i)
    v=hair_surface(i,a+q*turn,t-r*q)
    N=v-(0,-.007,.139)
    N/=np.linalg.norm(N,axis=2,keepdims=True)
    curl=rng.uniform(0,2*pi,(count,1))
    lift=rng.uniform(.006,.021,(count,1))*(.71+i*.37+raised*.32)
    away=lift*(.181+np.sin(pi*.93*q)+.29*np.sin(curl+5*q))-.006*(1-q)
    v+=N*away[:,:,None]
    v[:,:,0]+=(q*q)*(.007+.009*i+.006*np.sin(curl))
    v[:,:,2]-=.008*q*q*np.cos(curl)*i
    tangent=np.gradient(v,axis=1)
    tangent/=np.maximum(np.linalg.norm(tangent,axis=2,keepdims=True),.00001)
    right=np.cross(tangent,N)
    right/=np.maximum(np.linalg.norm(right,axis=2,keepdims=True),.00001)
    outward=np.cross(right,tangent)
    _,x,y=angles(5)
    thickness=rng.uniform(.00061,.00175,(count,1))*(1-.94*q**2)
    circle=outward[:,:,None,:]*x[:,:,None]+right[:,:,None,:]*y[:,:,None]
    for tuft in v[:,:,None,:]+thickness[:,:,None,None]*circle:
        b.add(tuft,m.ends)


def head(b,p,m):
    # Rounded skull and upper jaw only. No eyes or facial features.
    q=loft([(.008,.028,.042,.042),(.021,.05,.062,.032),(.032,.057,.078,.022),
            (.059,.071,.089,.021),(.08,.077,.095,.014),(.104,.077,.098,.011),
            (.137,.078,.101,.009),(.159,.077,.097,.007),
            (.185,.071,.086,.004),(.207,.053,.067,.004),(.226,.022,.031,.008)],36)
    b.add(q,m.skin,.034)
    for s in SIDES:
        # Turned helix outside a softer lobe. Leave a little warm ear
        # showing below the darker hair.
        q=loft([(.054,.004,.006,.0),(.064,.009,.012,.0),(.085,.011,.017,-.004),
                (.109,.012,.018,-.009),(.118,.008,.012,-.01),(.121,.003,.007,-.012)],14)
        q[:,:,0]+=s*(.076+.124*(q[:,:,2]-.075))
        b.add(q,m.skin,.19)
        a,c,d=angles(20)
        t=np.array([-.003,.002,.005,.004,.001])[:,None]
        r=np.array([.84,1.,.94,.76,.54])[:,None]
        rim=xyz(s*(.085+t+r*.005*d),-.004+r*(.016*c-.005*d),.09+.026*r*d)
        b.add(rim,m.skin,.13,False,s>0)
    hair(b,p,m)


def neck(b,p,m):
    q=loft([(-.156,.083,.074,-.016),(-.085,.074,.075,-.012),
            (-.036,.068,.071,-.012),(.018,.064,.068,-.012),(.082,.069,.07,.01)])
    b.add(q,m.skin,.17)


def hand(b,p,m,s):
    q=loft([(-.103,.019,.035,.005),(-.095,.024,.044,.002),
            (-.066,.029,.049,0),(-.043,.029,.045,.001),
            (-.016,.026,.036,.0),(.018,.026,.034,.0)],18)
    q[:,:,0]+=s*.086*q[:,:,2]
    b.add(q,m.skin)
    for j,length in enumerate(FINGER_LENGTHS):
        t=np.array((0,.15,.38,.51,.65,.82,.9,.96,1))[:,None]
        a,x,y=angles(10)
        r=.0102*(1-.21*t)*(1-.61*smooth((t-.842)*6.3))
        curl=.58+.169*(3-j)+.136*p.i+.106*s
        tilt=(.145+curl*.94)*t**1.21
        q=xyz(-s*(.008+length*(1-np.cos(tilt))/(curl+.124))+x*r*np.cos(tilt),
              (j-1.5)*.019*(1+.057*t)+y*r*1.04+.006*t,
              -.086-length*np.sin(tilt)/(curl+.105)+.008*(1-t)*abs(j-1.9)-s*x*r*np.sin(tilt))
        b.add(q,m.skin,.08)
    thumb=loft([(-.118,.005,.006,.041,-s*.037),(-.112,.01,.011,.042,-s*.036),
                (-.088,.012,.013,.044,-s*.032),(-.054,.015,.017,.036,-s*.021),
                (-.027,.014,.016,.024,-s*.012)],12)
    b.add(thumb,m.skin)


def arm(b,p,m,s):
    arm=p.arms[s]
    # Stretch a single sleeve of skin over the softened point of the elbow.
    q=loft([(-.276,.021,.028,.003),(-.264,.027,.034,.002),(-.239,.029,.035,-.003),
            (-.19,.033,.037,-.004),(-.126,.041,.047,-.005),(-.093,.045,.049,-.003),
            (-.056,.046,.047,.001),(-.025,.042,.043,0.),(-.009,.041,.044,-.005),
            (.01,.041,.047,-.005),(.032,.043,.045,0.),(.073,.048,.051,.004),
            (.131,.054,.059,.006),(.204,.049,.057,0.)],20)
    z=q[:,:,2]
    q[:,:,0]+=.004*s*np.exp(-((z+.216)/.067)**2)-.004*s*np.exp(-((z-.029)/.034)**2)
    q[:,:,0]*=1+.084*p.i
    # Fullness on the thumb side, falling off before the wrist.
    q[:,:,0]+=s*.005*np.exp(-((z+.097)/.074)**2)*smooth((s*q[:,:,0]+q[:,:,1])/.031)
    q[:,:,1]-=.006*np.exp(-((z-.004)/.026)**2)*smooth(-q[:,:,1]/.024)
    q[:,:,2]+=.004*s*np.exp(-((z+.174)/.054)**2)
    t=smooth((q[:,:,2:3]+.037)/.077)
    pts=place(q,arm.elbow,arm.fore)*(1-t)+place(q,arm.elbow,arm.upper)*t
    # Join the wrist into the hand in its own moving frame.
    align=place(q+Z*.262,arm.wrist,arm.hand)
    fall=smooth((-q[:,:,2:3]-.222)/.056)
    pts+=fall*(align-pts)
    wear=.42*np.exp(-((q[:,:,2]/.046)**2+(q[:,:,1]+.053)**2/.0014))
    wear+=.105*smooth((s*q[:,:,0]+.021)/.041)*smooth((q[:,:,2]+.234)/.071)
    b.add(pts,m.skin,wear)


def shoe(b,p,m,s):
    sh=p.legs[s].shoe
    def attach(q,mat,wear):
        # Rotate only the toe box forward of the metatarsals. Smooth the
        # leather over the knuckle, while the sole lies flat on the slab.
        pivot=Y*.153
        u=smooth((q[:,:,1]-.107)/.063)[:,:,None]
        q=q*(1-u)+(place(q-pivot,pivot,rx(sh.flex)))*u
        q=place(q,sh.origin,sh.rot)
        q[:,:,2]=np.maximum(q[:,:,2],-.00135)
        b.add(q,mat,wear)

    # Stacked heel. A small sloping loss of material on the outside corner.
    q=loft([(-.0013,.037,.041,-.023),(.001,.04,.043,-.023),
            (.009,.041,.044,-.023),(.013,.04,.0435,-.023),(.015,.042,.044,-.023),
            (.019,.041,.045,-.023),(.024,.04,.044,-.023)],28,.71)
    outside=s*q[:,:,0]
    worn=s==(1,-1)[p.i]
    q[:,:,2]+=(.008 if worn else .003)*smooth((outside-.011)/.028)*smooth((-q[:,:,1]-.02)/.036)
    # The heel is dull at the worn rear corner, rubbed clean at
    # the instep. Let the darker lift show below the dust.
    dust=.15+.36*smooth((-q[:,:,1]+.013)/.069)*(.63+.37*np.sin(48*outside+1.2*s))
    dust+=.14*smooth((q[:,:,2]-.009)/.006)
    attach(q,m.heel,dust)
    # Arch and welt, cross sections from heel to toe.
    a,x,y=angles(24)
    rows=np.array([[-.071,.015,.023,.034],[-.064,.039,.021,.036],
        [-.032,.046,.021,.035],[.015,.044,.021,.034],
        [.045,.039,.018,.033],[.072,.041,.008,.025],
        [.094,.046,.001,.018],[.112,.052,-.001,.016],
        [.147,.055,-.001,.016],[.159,.054,-.001,.017],
        [.177,.051,.004,.02],[.199,.041,.013,.029],
        [.214,.025,.026,.038],[.219,.008,.031,.037]])
    v,w,low,high=rows.T[:,:,None]
    z=(low+high)*.5+(high-low)*.5*power(y,.42)
    q=xyz(w*power(x,.64)-s*.009*smooth((v-.055)/.175),v,z)
    attach(q[:,::-1,:],m.heel,.44+.12*np.cos(4*a+s)+.105*smooth((v-.09)/.12))
    rows=np.array([[-.067,.015,.031,.092],[-.06,.034,.031,.108],[-.041,.042,.03,.112],
        [-.014,.043,.03,.111],[.022,.042,.029,.105],[.059,.04,.023,.104],
        [.077,.041,.019,.089],[.094,.045,.013,.075],
        [.116,.048,.012,.062],[.132,.049,.012,.064],[.157,.049,.012,.062],
        [.178,.047,.018,.057],[.197,.038,.025,.053],[.211,.021,.032,.048],
        [.215,.009,.034,.042]])
    v,w,low,high=rows.T[:,:,None]
    q=xyz(w*power(x,.87)-s*.008*smooth((v-.055)/.175),v,
          (low+high)*.5+(high-low)*.5*power(y,.72))
    wear=.32*smooth((.062-q[:,:,2])/.033)+.29*smooth((v-.143)/.063)
    counter=smooth((-.008-v)/.045)*smooth((.116-q[:,:,2])/.034)
    wear+=counter*(.22+.16*smooth(.48+s*x)+.07*np.cos(5*a-3*s))
    wear+=.126*smooth(s*x)*smooth((v+.013)/.085)*np.exp(-((v-.107)/.048)**2)
    attach(q[:,::-1,:],m.shoe,wear[:,::-1])


# A continuous trouser cut. Thirty-six edges of each upper leg go on
# round half the waistband. The remaining twelve meet along the gusset.


def seat_surface(p,s,z,u):
    width=np.interp(z,(-.104,-.049,.0,.048,.093,.126),(.176,.181,.18,.171,.166,.158))
    back=np.interp(z,(-.104,-.061,-.038,.012,.062,.104,.126),(.105,.115,.119,.116,.113,.11,.107))
    radius=back+.004*p.i
    x=s*power(np.sin(u),.932)
    y=-power(np.cos(u),.91)
    ripple=.0028*np.sin(9*u+11*z+s)+.0018*np.cos(15*u+3*s)
    ripple*=np.sin(u)
    x=x*(width+.007*p.i+ripple)
    # Fuller on the seat, gently gathered below the belt and pressed in
    # just a little down the centre seam.
    dy=np.interp(z,(-.105,-.055,.015,.08,.126),(-.012,-.02,-.012,.0,.004))
    y=y*(radius+ripple)+dy
    y+=.0115*np.exp(-((x/.036)**2+((z+.053)/.097)**2))*smooth((-y)/.081)
    z=z+.004*np.sin(2*u)*s
    forward=p.legs[s].knee-p.legs[s].hip
    pull=forward-p.hips[:,2]*(p.hips[:,2]@forward)
    give=smooth((.086-z)/.252)*np.sin(u)
    return place(xyz(x,y,z),p.loc,p.hips)+.218*give[:,:,None]*pull


def trousers(b,p,m,s):
    l=p.legs[s]
    thigh=unit(l.hip-l.knee)
    shin=unit(l.knee-l.ankle)
    right=unit(np.cross(l.front,thigh+shin))
    knee_bend=sqrt(max(0,2-2*(thigh@shin)))
    # Sock extends into the fastened quarter and up inside both breaks.
    sock=loft([(-.036,.041,.048,.004),(.023,.043,.048,.0),
               (.054,.039,.043,-.003),(.11,.037,.043,-.004),(.164,.043,.047,0.)],18)
    sock_pts=l.ankle+sock[:,:,[2]]*shin+sock[:,:,[0]]*right+sock[:,:,[1]]*np.cross(shin,right)
    b.add(sock_pts,m.suit)
    # Turned hems, pressed ridge over the shin, sag at the knee.
    z=np.concatenate(([-.451,-.447,-.444,-.434,-.43,-.424,-.417,-.41,-.402,
                       -.393,-.385,-.378,-.368,-.358,-.347,-.333,-.316,-.299,-.281,
                       -.264,-.235,-.204,-.167,
                       -.134,-.116],np.linspace(-.105,.106,23),
                       [.12,.134,.153,.175,.189,.202,.227,.252,.279,.304,.329,.354]))[:,None]
    taper=smooth((z+.422)/.416)
    width=.079-.017*taper+.028*smooth(z/.34)+.004*p.i+.002*np.exp(-((z+.24)/.059)**2)
    depth=.093-.019*taper+.038*smooth(z/.31)+.006*np.exp(-((z+.245)/.085)**2)
    # Extra ease above the knee. The heavier serge hangs more nearly
    # straight from the thigh, with the flare only below the calf.
    ease_cut=smooth((z+.32)/.41)
    width+=(.007+.006*p.i)*ease_cut-.003*(1-p.i)*(1-ease_cut)
    depth+=(.011+.007*p.i)*ease_cut
    bend=smooth((z+.116)/.231)
    axis=thigh*bend+shin*(1-bend)
    center=l.knee+z*axis
    forward=np.cross(axis,right)
    a=(np.arange(N_LEG)[None,:]-6)*2*pi/N_LEG
    x,y=s*np.sin(a),-np.cos(a)
    back=smooth((-y-.03)*1.24)
    front=smooth((y-.03)*1.25)
    # The two diagonals meet behind the knee. They open and recede
    # as the material is pulled across it, with a smaller fold at the calf.
    rake=.035+.011*s-.008*p.i
    hollow=z+.011-rake*x*s+.008*np.sin(3*a+s)+.026*knee_bend
    hollow+=.012*s+.011*p.i+.009*(1-x*x)
    pleat=.011*np.exp(-((hollow+.028)/.023)**2)-.0093*np.exp(-(hollow/.015)**2)
    pleat+=.008*np.exp(-((hollow-.021+.062*x)/.019)**2)-.006*np.exp(-((z-.059-.041*x)/.021)**2)
    pleat*=(.38+.62*back)*(.71+.64*knee_bend)*smooth((.89-y)/.56)
    pleat+=.0047*np.cos(84*z-3.1*x*s+2*p.i+s)*np.exp(-((z-.022)/.081)**2)
    # One slack diagonal above the knee and another at the pocket.
    gather=z-.118+.054*s*x+.018*p.carry*s
    pleat+=back*(.011*np.exp(-(gather/.032)**2)-.007*np.exp(-((gather-.036)/.023)**2))
    pleat+=.008*np.sin(64*z-3.84*y+.86*s)*np.exp(-((z-.188)/.096)**2)*smooth(s*x)
    pleat+=.0033*np.sin(5*a+7*z+s)+.002*np.sin(9*a+.5-5*z)
    # The back of a pressed crease is still visible from the calf
    # down. It goes slack at the shoe. Extra cloth gathers over one
    # instep, a shallower diagonal trails down the other leg.
    slack=.51-.33*s+.11*p.i
    fold=z+.378+.029*s*x+.013*s+.019*y+.015*l.shoe.pitch
    ridge=np.exp(-((fold-.015)/.026)**2)
    pleat+=(.007+.008*slack)*ridge-.007*np.exp(-((fold+.013)/.019)**2)
    pleat+=.009*np.exp(-((z+.357-.038*x+.023*y-.016*s)/.021)**2)*smooth(x*s)
    pleat-=.005*np.exp(-((z+.405+.015*y)/.013)**2)
    pleat*=.36+.64*smooth((z+.46)/.032)
    press=x-.088*np.sin(12*z+.61*s)-.075*knee_bend*s
    rear_press=np.exp(-(press/.239)**2)*(1-smooth((z+.125)/.19))
    pleat+=.012*rear_press
    # A second diagonal of cloth stacks on the outside of the cuff.
    # It pulls smooth as the back of the heel swings up.
    ridge2=z+.332+.042*x*s+.019*y-.012*s+.028*l.shoe.pitch
    bunch=smooth(.82+l.shoe.pitch)*smooth(.59+x*s)
    pleat+=bunch*(.015*np.exp(-(ridge2/.028)**2)-.009*np.exp(-((ridge2-.036)/.023)**2))
    pleat+=back*(.013*np.exp(-((hollow-.086+.036*x*s)/.038)**2)
                -.009*np.exp(-((hollow-.052+.036*x*s)/.025)**2))
    # Keep the extra fullness out of the inseam on the passing leg.
    dx=(width+pleat)*x+.007*s*ease_cut*smooth(-x*s)
    dy=(depth+pleat)*y+.002
    # A raised toe takes up a little length at the break.
    dz=smooth((-z-.261)/.173)*(.015*(y+.7)+.003*x+.006*s+.013)
    dz+=smooth((-z-.171)/.242)*(.038*max(0.,-l.shoe.pitch)+.017*knee_bend)
    dz+=front*smooth((-z-.30)/.121)*(.011+.038*l.shoe.pitch)
    dz+=smooth((-z-.296)/.146)*(.007*np.sin(3*a+1.04*s-.73*p.i)-.012*slack*back)
    dz-=back*(.009+.009*knee_bend)*np.exp(-((z-.012-.027*x)/.095)**2)
    # The hem lags the tibia during the free part of the swing.
    dy+=smooth((-z-.297)/.152)*(.016*min(0.,l.shoe.pitch)-.006*knee_bend)
    q=center[:,None,:]+dx[:,:,None]*right+dy[:,:,None]*forward[:,None,:]+dz[:,:,None]*Z
    q[:,:,2]=np.maximum(.031,q[:,:,2])
    # Lower the very inside seam, rounding it back into the half-waist.
    u=np.linspace(0,pi,N_OUTER+1)[None,:]
    top=seat_surface(p,s,np.array([[-.084]]),u)
    mid=np.arange(1,N_LEG-N_OUTER)[None,:]/(N_LEG-N_OUTER)
    chord=top[:,[-1]]*(1-mid[:,:,None])+top[:,[0]]*mid[:,:,None]
    chord-=np.sin(pi*mid)[:,:,None]*(.046*p.hips[:,2])
    crotch=np.concatenate((top,chord),axis=1)
    blend=smooth((z-.096)/.258)[:,:,None]
    # Grow the side seam into the seat without a ridge across the thigh.
    adjust=(z-.354)[:,:,None]*(p.hips[:,2]*.42+thigh*.58)
    target=crotch+adjust
    q+=blend*(target-q)
    hem=smooth((-z-.362)/.079)
    wear=(.48+.34*np.cos(3*a+4*s)**2)*hem*.41+.091*np.exp(-((z+.012)/.089)**2)
    # Dust picks out the high side of the pressed back crease and
    # the outer calf. The inseam retains the colour of the cloth.
    wear+=.233*back*np.exp(-((z+.20)/.172)**2)*np.exp(-(x/.39)**2)
    wear+=.121*smooth(s*x+.09)*np.exp(-((z+.09)/.254)**2)
    wear+=.118*bunch*np.exp(-(ridge2/.034)**2)
    wear+=.105*hem*smooth(x*s-.025)*(.62+.38*np.sin(5*a))
    b.add(q,m.suit,wear,False,s<0)
    # Rolled edge, including a little dust where it rubs against the welt.
    turn=q[[0,0,1,3,4,5,5]].copy()
    turn+=np.array([-.003,.001,.003,.003,.004,.003,-.002])[:,None,None]*(xyz(x,y,0)@rz(l.shoe.yaw).T)
    turn[3:,:,2]+=.005*np.sin(3*a+.57*s)+.003*x*s
    dust=.215+.085*np.cos(4*a+s)+.15*back+.074*smooth(x*s)
    b.add(turn,m.suit,dust,False,s<0)
    z=np.array([-.084,-.067,-.054,-.039,-.018,.006,.036,.055,.073,.086,.1,.115,.123])[:,None]
    seat=seat_surface(p,s,z,u)
    b.add(seat,m.suit,.044,False,s<0,False)
    # Rear pocket welt cut on the bias.
    u=np.linspace(.162,.982,17)[None,:]
    z=np.array([.018,.019,.027,.029])[:,None]-.004*u
    welt=seat_surface(p,s,z,u)
    welt+=np.array([.001,-.004,-.005,.001])[:,None,None]*p.hips[:,1]
    b.add(welt,m.suit,.135,False,s<0,False)


def waistband(b,p,m):
    factor=1+.045*p.i
    a,x,y=angles(48)
    belt=loft([(.076,.168,.114,0.),(.078,.174,.118,.0),
               (.082,.175,.119,.0),(.107,.171,.117,.0),
               (.111,.17,.116,.0),(.113,.166,.109,.0)],48,.883)
    belt[:,:,:2]*=factor
    belt[:,:,2]+=.005*np.sin(2*a+.3)
    b.add(belt,m.belt,.15+.42*np.sin(3*a+.9)**8)
    for angle in LOOP_ANGLES:
        q=loft([(.061,.009,.004,.0),(.075,.009,.006,-.004),
                (.113,.009,.005,-.002),(.126,.009,.003,.005)],8,.42)
        o=factor*np.array((.17*power(sin(angle),.883),-.117*power(cos(angle),.883),0.))
        q=place(q,o,rz(angle))
        b.add(q,m.suit,.095)


def sleeve(b,p,m,s):
    arm=p.arms[s]
    turned=s==-1 and p.i==0
    end=-.231+.065*turned-.02*p.i+.009*s
    a,x,y=angles(48)
    z=np.concatenate(([end,end+.004,end+.014,end+.018,end+.035],
                      np.linspace(end+.043,.014,18),[.023,.031,.037,.044]))[:,None]
    wx=np.interp(z,[end,-.162,-.082,-.052,-.019,.003,.021,.04,.045],
                  [.067,.066,.069,.07,.067,.058,.05,.035,.014])
    wy=np.interp(z,[end,-.168,-.086,-.045,-.014,.016,.031,.045],
                  [.078,.079,.093,.093,.09,.08,.074,.047])
    # Sleeves lose their starch at different rates, and one has a deep
    # rolled return above the elbow. Ease excess cloth back into armhole.
    t=(z-end)/(.044-end)
    gather=(.0038*np.sin(4*a+t*3.1+s)+.0027*np.cos(9*a-6*t)+.0024*np.cos(15*a+.3))
    gather+=.006*np.sin(t*18+x*4+.48*p.carry*s)*np.exp(-((t-.36)/.32)**2)
    gather-=.006*np.exp(-((t-.37-.2*s*x)/.088)**2)*smooth(-y)
    # The doubled cuff has more weight. A shallower pulse of air
    # reaches the fabric there, just ahead of the loose shirttail.
    windward=(1.-.56*turned)*(1.-.22*s)
    time=p.f-2.4*s-3.6*p.i
    puff=exp(-((time-36.)/5.98)**2)
    ripple=.0037*np.cos(3*a-.222*time+.58*np.sin(.16*time))
    gather+=(ripple+.008*puff*(.4+.6*x*s))*windward*(1-t)**2
    diagonal=t-.27-.235*x*s-.084*p.carry
    gather+=smooth(-y)*(.007*np.exp(-(diagonal/.097)**2)-
                        .006*np.exp(-((diagonal+.104)/.088)**2))
    gather*=smooth((1.07-t)/.36)
    q=xyz(x*(wx+gather)-s*(.003+.023*t**6),
          y*(wy+.004*p.i+gather)-.005*smooth((t-.56)/.35),
          z+.008*x*s*(1-t)-.008*t**4*x*s+.007*y**2*(1-t)+.004*np.sin(4*a+.6)*(1-t))
    q[:,:,2]-=t**5*(.021*y*y+.017)
    q[:,:,2]+=(1-t)**3*(.006*np.sin(3*a+2.3*s)+.01*puff*windward*smooth(s*x+.5))
    # Follow the rounded line of the armhole under the neck. Do not let
    # the rolled edge of the sleeve form a second peak on the shoulder.
    side=s*q[:,:,0]+.18+.002*p.i
    peak=.536-.36*(side-.137)-3.82*(q[:,:,1]+.006)**2+.008*s
    top=peak-.505-p.lift
    q[:,:,2]=(q[:,:,2]+top-np.sqrt((q[:,:,2]-top)**2+.00013))*.5
    k=smooth((t-.4)/.5)[:,:,None]
    pts=place(q,arm.arm,arm.upper)*(1-k)+place(q,arm.arm,p.torso)*k
    # Ease the poplin over the raised elbow. Tension runs from the
    # sleeve head to the outside of the cuff along this line.
    pulled=smooth((.89-arm.upper[2,2])/.21)
    if pulled:
        line=smooth((.12+s*x-.54*y)/.97)
        pts[:,:,2]-=.025*pulled*line*np.exp(-((t-.54)/.22)**2)
    # The shoulder cap stays under the yoke during the swing.
    b.add(pts,m.shirt,.011+.112*(1-t))
    if turned:
        # The lifted return exposes the paler inside of the poplin.
        # It droops at the back and bunches under the arm.
        cuff=pts[[0,0,1,2,3,4,5,5,5]].copy()
        radius=np.array([-.005,.004,.008,.009,.009,.011,.012,.008,-.003])[:,None]
        rise=np.array([.004,-.002,-.002,.0,.001,.002,0,.004,.003])[:,None]
        rise=rise+smooth(np.linspace(-.08,1.14,9)[:,None])*(.009*np.cos(2*a)+.012*y)
        cuff+=xyz(x*radius,y*radius,rise)@arm.upper.T
        dust=.067+.32*smooth(.68-.91*y)*(.55+.45*np.cos(3*a-.65))
        b.add(cuff,m.rolled,dust,False)
    else:
        cuff=pts[[0,0,1,2,2]].copy()
        cuff+=np.array([-.002,.002,.003,.004,-.002])[:,None,None]*(xyz(x,y,0)@arm.upper.T)
        b.add(cuff,m.stitch,.17+.126*np.sin(2*a+.22),False)


def collar(b,p,m):
    a,x,y=angles(56)
    # Three points have curled up and the fourth lies flat. Keep the
    # stand just proud of the nape so there is a roll under the hair.
    q=loft([(.026,.099,.111,.016),(.027,.102,.113,.016),
            (.048,.094,.096,.016),(.067,.089,.083,.019),
            (.085,.083,.078,.021),(.087,.079,.074,.021),
            (.063,.074,.073,.021)],56)
    q[:,:,2]+=.006*np.cos(2*a-.1)-.006*y
    q[:,:,2]+=(.008-.016*p.i)*x-.007*np.sin(a*3+.56)*smooth(-y)
    front=np.exp(-((np.abs(x)-.61)/.258)**2)*smooth(y*2)
    fall=np.array([1,1,.66,.13,0,0,0])[:,None]
    tips=fall*front
    softened=tips**3*(1-p.i*smooth(2*x))
    q[:,:,2]-=tips*(.046+.013*x)-.016*softened
    q[:,:,1]+=tips*.044+.012*softened
    q[:,:,0]+=tips*.04*x
    q[:,:,2]+=.006*np.sin(4*a+.47)*fall
    # The outside of the band opens into the shoulder on its worn side.
    flare=fall*smooth(.58-y)*(.5-.32*x+.18*p.i)
    q[:,:,0]+=.021*x*flare
    q[:,:,1]+=.013*y*flare
    q[:,:,2]-=.017*flare
    # Fold back into the neckband under the roll, so there can be
    # no slit of bare neck between the collar and the yoke.
    turn=q[[0,0,0]].copy()
    turn-=xyz(x,y,.0)*np.array([.035,.017,.0015])[:,None,None]
    turn[:,:,2]-=np.array([.032,.007,.002])[:,None]
    b.add(np.concatenate((turn,q[:1])),m.stitch,.16,False)
    b.add(q,m.shirt,.095+.06*np.sin(4*a),False)


def shirt(b,p,m):
    loose=p.i==TAIL
    a,x,y=angles(96)
    bottom=-.048 if loose else .092
    z=np.concatenate(([bottom,bottom+.004,bottom+.011,bottom+.015],
                      np.linspace(bottom+.019,.219,20),
                      np.linspace(.228,.425,22),[.434,.438,.441,.445,.45,.458,.47,
                      .481,.491,.501,.513,.525,.537,.55,.559,.569,.577]))[:,None]
    h=[-.05,.077,.096,.108,.119,.138,.157,.174,.242,.309,.408,.459,.492,.52,.55,.58]
    width=np.interp(z,h,[.209,.196,.193,.191,.188,.186,.181,.178,.176,.186,.202,.209,.207,.182,.124,.064])
    depth=np.interp(z,h,[.155,.15,.146,.144,.144,.141,.139,.133,.126,.132,.138,.133,.123,.113,.094,.074])
    back=smooth((-y+.18)/1.08)
    if not loose:
        # On the left side a little poplin has worked free of the
        # waistband. It blouses over the leather as the spine turns.
        blouse=back*np.exp(-((x+.52-.065*p.carry)/.493)**2)
        bunch=smooth((.148+.009*x-.014*blouse-z)/.047)
        width=width-.043*bunch+.012*np.exp(-((z-.24)/.149)**2)*(1-bunch)
        depth=depth-.041*bunch
    else:
        width+=.012
        depth+=.016
    t=smooth((z-.072)/.409)
    # Box pleats under yoke and drape off the shoulder blades.
    r=.0032*np.sin(7*a+2*z+1.3*p.i)+.0017*np.cos(13*a-12*z)+.0009*np.cos(19*a+6*z)
    draw=(.46-z)*(.61+.34*p.i+.22*p.carry)
    pinch=abs(x-draw)-.526+.04*p.carry+.061*np.sin(2*a+9*z+.8*p.i)
    fold=(.009*np.exp(-((pinch-.095)/.112)**2)-.007*np.exp(-(pinch/.078)**2))
    r+=fold*back*smooth((.44-z)/.04)*smooth((z-.148)/.164)
    r-=.005*np.exp(-((x+.38*draw)/.152)**2)*back*smooth((z-.18)/.24)
    # Slant tension across the small of the back towards the tucked side.
    low=z-.176-.029*x
    r+=.0082*np.sin(z*72+4.3*x+1.2*p.carry)*np.exp(-(low/.092)**2)
    r+=.0045*np.cos(43*z-5*x-.94*p.carry+.84*np.sin(4*a))*back*np.exp(-((z-.243)/.115)**2)
    # A broad drag fold above one hip, dying towards centre back.
    pull=z-.232+.104*x-.026*p.carry
    r+=back*smooth(.63-x)*(.012*np.exp(-(pull/.021)**2)-.006*np.exp(-((pull-.029)/.019)**2))
    r+=.005*np.sin(108*z-4.6*x+1.9*p.i+.91*p.carry)*np.exp(-((z-.156+.02*x)/.048)**2)
    # Creases fan out from the waist, with one strong hollow where
    # the raised elbow pulls. Avoid a matching pair of scapular dimples.
    crease=z-.263-(.134-.038*p.i)*x+.025*p.carry+.013*np.sin(6*a)
    r+=back*(.007*np.exp(-(crease/.028)**2)-.004*np.exp(-((crease+.036)/.019)**2))
    # Broad drape off the shoulder blades. Leave a quieter plane above
    # the tension folds and more room for the two yoke pleats to open.
    drape=smooth((z-.20)/.14)*smooth((.477-z)/.052)
    r+=back*drape*(.016*np.exp(-((x-.54+.16*p.carry)/.34)**2)
                 +.013*np.exp(-((x+.47)/.28)**2)-.004*np.exp(-(x/.226)**2))
    if not loose:
        lip=np.exp(-((z-.128-.015*x)/.029)**2)
        r+=blouse*lip*.021
    r*=smooth((.574-z)/.073)*smooth((z-bottom+.036)/.073)
    # A small pressed seam, following the shoulder movement continuously.
    r+=.005*np.exp(-((z-.445)/.005)**2)*back
    r-=.0021*np.exp(-((z-.438)/.0033)**2)*back
    dx=power(x,.913)*(width+r)
    dy=power(y,.91)*(depth+r+.004*p.breath*t)+.016*t+.004
    dz=z+p.lift*t-.012*smooth((z-.384)/.088)*back
    dz=dz-.005*x*t-.009*x**2*smooth((z-.441)/.115)
    dz-=.017*p.i*smooth(x/.87)*smooth((z-.376)/.13)*ease(66,78,p.f)
    if loose:
        hem=smooth((.171-z)/.219)
        dz+=hem*(.063*x**2+.007*np.sin(3*a-.7)-.026*back+.068*smooth((y+.06)/.69))
        # Across the free tail from left to right. Keep the side seam
        # close to the belt, letting a pocket of air form under the back.
        clock=p.f-3.38*x+.36*np.cos(4*a)
        gust=smooth((clock-28.6)/8.5)*smooth((47.2-clock)/8.8)
        # The wind catches the tail against the swinging left hand.
        # A soft crest runs across it, finishing on the free half.
        # Keeping one corner down makes the rise visible against dark
        # serge even in the long view. No lifting at the front placket.
        centre=-.174+.484*ease(31.,43.,p.f)
        edge=np.exp(-((x-centre)/.565)**4)*smooth((.21-y)/.735)
        billow=gust*edge*hem**1.09
        wave=np.sin(a*6.-.417*p.f+5*hem+.86*sin(.071*p.f))
        dz+=billow*(.091+.003*wave)
        # Stow the freed length of cloth in a diagonal roll that
        # travels from the hip to the middle of the lifted tail.
        free=gust*back*np.exp(-((x-centre)/.81)**4)
        run=z-.084-.087*x+.014*np.sin(4*a-.38*p.f)
        roll=np.exp(-(run/.038)**2)-.23*np.exp(-((run-.054)/.031)**2)
        dy-=.044*free*roll
        dz-=.005*free*roll
        fly=back*np.exp(-((x+.07)/.87)**4)
        dy-=.013*hem*fly*np.sin(8*a+4*hem-.177*p.f)
        dz+=hem*fly*(.012*np.sin(5*a+.65)-.015*back)
        dy-=hem*(.014*back*(1+.5*p.carry)+.009*wave*fly)
        # Roll the return out towards the viewer, then let gravity
        # straighten it. The leading edge of the fold runs ahead of
        # the mass of fabric at the small of his back.
        dy-=billow*(.026+.004*wave+.078*(1-hem))
        dy-=billow*.017*smooth((bottom+.028-z)/.029)
        dx+=.024*gust*hem*smooth((-x-.38)/.47)
        dx+=.013*gust*hem*smooth((x-.43)/.27)*back
    else:
        dz+=smooth((.2-z)/.086)*(.011*x+.007*np.sin(4*a))
        dz-=.016*blouse*lip
    q=xyz(dx,dy,dz)
    pts=place(q,p.loc,p.hips)*(1-t[:,:,None])+place(q,p.loc,p.torso)*t[:,:,None]
    if loose:
        catch=gust*hem*smooth((.48-y)/1.07)*np.exp(-((x-.075)/.906)**6)
        wind=.007*hem*(1+.8*np.cos(p.f*.214+a*4+.82*sin(.148*p.f)))+.092*catch
        pts+=wind[:,:,None]*WIND
    # Water wicks sideways through the doubled yoke. A narrow tongue
    # follows the line of the spine, breaking up just above the folds.
    track=x+.086+.053*np.cos(21*z+4*a)+.023*np.sin(49*z-3*a)
    wet=np.exp(-((z-.417-.043*x)**2/.0088+track**2/.139))
    wet+=.45*np.exp(-((z-.318)**2/.0094+(track-.126)**2/.037))
    wet+=.16*np.exp(-((z-.353)**2/.006+(track+.38)**2/.084))
    wet*=.87+.108*np.cos(13*a-4*z)+.066*np.sin(81*z+8*a)
    damp=.026+.48*(not loose)*wet*back
    damp+=.16*np.exp(-((z-.44)/.005)**2)*back
    brush_sides(pts,p)
    if loose:
        over_hip(pts,p)
    # A double layer on the yoke meets a gathering seam below.
    # Soft fold shadow down its centre box pleat.
    damp+=back*(.12*np.exp(-(x/.146)**2)*smooth((.445-z)/.132))
    b.add(pts,m.shirt,damp,False)
    if loose:
        rim=pts[[0,0,1,2,3,4,4]].copy()
        rim+=np.array([-.002,.001,.002,.002,.0025,.003,-.001])[:,None,None]*(xyz(x,y,0)@p.hips.T)
        b.add(rim,m.stitch,.068+.115*smooth(x+.2),False)
        # Lining facing the shaded underside of the folded return.
        inside=pts[:5].copy()
        inside-=np.array([.0015,.002,.003,.004,.006])[:,None,None]*(xyz(x,y,0)@p.hips.T)
        b.add(inside,m.stitch,.29,False,True)



def over_hip(pts,p):
    """Limit the inside radius of the loose tail over the belt and seat."""
    q=(pts-p.loc)@p.hips
    z=q[:,:,2]
    hip=smooth((.085-z)/.128)
    u=q[:,:,0]
    v=q[:,:,1]+.018*hip
    x=u/(.195+.009*hip)
    y=v/(.135+.018*hip)
    length=(abs(x)**2.28+abs(y)**2.28)**(1/2.28)
    change=.029*np.logaddexp(0,(1-length)/.029)
    delta=change*smooth((.199-z)/.072)/length
    pts+=xyz(u*delta,v*delta,0.)@p.hips.T


def brush_sides(pts,p):
    """Local compression of poplin, from elbow to watch line.

    Give the loose shirt a shallow drag fold in the direction of travel.
    Taper off into the sleeve cap. End this contact above the hand.
    """
    for s,limb in p.arms.items():
        # Restrict the solve to the underside of the armhole.
        pos=pts-limb.elbow
        ids=np.where((pos[:,:,2]<.108)&(pos[:,:,2]>-.318)&
                     (np.abs(pos@p.torso[:,0])<.135))
        v=pos[ids]
        against=smooth((v[:,2:3]+.028)/.061)
        axis=limb.fore[:,2]*(1-against)+limb.upper[:,2]*against
        axis/=np.linalg.norm(axis,axis=1)[:,None]
        z=(v*axis).sum(1)
        r=np.interp(z,[-.303,-.265,-.21,-.145,-.092,-.049,-.02,.009,.044,.11],
                      [.035,.034,.038,.048,.053,.05,.046,.054,.05,.057])
        r+=.004+.003*p.i
        # Slide the cloth towards the rib cage only. A radial projection
        # can flip a vertex across the arm at a close pass.
        inward=-s*p.torso[:,0]
        inside=inward-axis*(axis@inward)[:,None]
        inside/=np.linalg.norm(inside,axis=1)[:,None]
        flanks=np.cross(axis,inside)
        x=(v*inside).sum(1)
        y=(v*flanks).sum(1)
        edge=np.sqrt(.00037*np.logaddexp(0,(r*r-y*y)/.00037))
        pinch=.009*np.logaddexp(0,(edge-x)/.009)
        pinch*=smooth((r+.032-np.abs(y))/.047)
        pinch*=smooth((.084-z)/.076)*smooth((.317+z)/.05)
        pts[ids]+=inside*pinch[:,None]


def arm_clearance(p,m):
    """Measure the clearance of each hand by projecting its actual
    knuckles and fingers back against the posed trouser legs. The shirt
    can yield, but a swing must clear the hip."""
    pair=Cloth(True)
    for side in SIDES:
        trousers(pair,p,m,side)
    tree=BVHTree.FromPolygons(pair.data().tolist(),pair.faces)
    side_axis=unit(p.torso[:,0]*[1.,1.,0.])
    out=[]
    for s in SIDES:
        limb=p.arms[s]
        wrist=Cloth(False)
        arm(wrist,p,m,s)
        fingers=Cloth(False)
        hand(fingers,p,m,s)
        points=np.concatenate((wrist.data()[:160],place(fingers.data(),limb.wrist,limb.hand)))
        angle=0.
        direction=Vector(-s*side_axis)
        for v in (points+s*side_axis*.173).tolist():
            _,_,_,dist=tree.ray_cast(Vector(v),direction,.184)
            if dist is not None:
                angle=max(angle,(.184-dist)/(limb.arm[2]-v[2]))
        out.append(angle)
    return out


def free_arms(poses,m):
    """Anticipate a passing thigh instead of jumping away on collision.

    Spread the measured correction a few exposures either way before
    baking the arm, its cuff and the connected hand. Stay at that spacing
    after the weight transfer. This runs only while constructing the file.
    """
    n=max(base.HEEL_FRAMES[poses[0].i])+9
    # No leg motion beyond the last transfer. Solve one in two poses.
    ix=np.arange(0,n,2)
    raw=np.array([arm_clearance(poses[j],m) for j in ix])
    distances=np.arange(n)[:,None]-ix
    peak=(raw[None,:,:]-.00235*distances[:,:,None]**2).max(axis=1)
    kernel=np.exp(-.5*(np.arange(-5,6)/1.58)**2)
    padded=np.pad(np.maximum(0.,peak),((5,5),(0,0)),mode='edge')
    angles=np.stack([np.convolve(c,kernel/kernel.sum(),'valid') for c in padded.T],axis=1)
    for j,p in enumerate(poses):
        yaw=atan2(p.torso[1,0],p.torso[0,0])
        heading=rz(yaw)
        for s,theta in zip(SIDES,angles[min(j,n-1)]):
            limb=p.arms[s]
            rotate=heading@ry(-s*(.009+theta*1.076))@heading.T
            limb.upper=rotate@limb.upper
            limb.fore=rotate@limb.fore
            limb.hand=rotate@limb.hand
            limb.elbow=limb.arm+rotate@(limb.elbow-limb.arm)
            limb.wrist=limb.arm+rotate@(limb.wrist-limb.arm)


def rest_at_waist(p):
    """Let the near walker's right hand find the hip on the last
    half-step. The elbow moves first. The hand then rests against the
    pelvis while the shoulder still follows the last drop and the breath.
    """
    t=p.f-base.HEEL_FRAMES[0][-1]
    if t<=-12:
        return
    arm=p.arms[1]
    # Solve the triangle in the tilted frame of the belt.
    root=(arm.arm-p.loc)@p.hips
    wrist=np.array((.19845+.031*(1-ease(1,7,t)),-.074,.043+.028*(1-ease(0,7,t))))
    axis=wrist-root
    length=np.linalg.norm(axis)
    axis/=length
    back=np.array((.32,-.96,0.))
    pole=unit(back-axis*(back@axis))
    d=(.314**2-.262**2+length**2)/(2*length)
    elbow=root+d*axis+sqrt(.314**2-d**2)*pole

    def aim(direction,source,amount):
        # Swing each bone by the short arc, preserving its axial twist.
        target=Vector(p.hips@direction)
        q=Vector(-source[:,2]).rotation_difference(target)
        q.angle*=amount
        return np.array(q.to_matrix())@source

    arm.upper=aim(elbow-root,arm.upper,ease(-12,2,t))
    arm.fore=aim(wrist-elbow,arm.fore,ease(-10,4,t))
    arm.elbow=arm.arm-.314*arm.upper[:,2]
    arm.wrist=arm.elbow-.262*arm.fore[:,2]
    rolled=p.hips@rz(-.29)@ry(-.015)@rx(.605)
    q=Matrix(arm.hand).to_quaternion()
    arm.hand=np.array(q.slerp(Matrix(rolled).to_quaternion(),ease(-9,7,t)).to_matrix())


def shoe_samples(poses,side):
    """Keep both ends of a foot plant. There's no need to store fourteen
    identical copies of a shoe between heel down and the next toe off."""
    shoes=[p.legs[side].shoe for p in poses]
    def moves(a,b):
        return (a.flex!=b.flex or not np.array_equal(a.origin,b.origin)
                or not np.array_equal(a.rot,b.rot))
    changes=[moves(a,b) for a,b in zip(shoes,shoes[1:])]
    return [p for k,p in enumerate(poses) if k==0 or changes[k-1] or
            (k<len(changes) and changes[k])]


def build():
    col=bpy.data.collections.new('BACKS')
    bpy.context.scene.collection.children.link(col)
    palette=materials()
    for i in range(len(base.WALKS)):
        w=Walk(i)
        poses=[w.pose(f) for f in FRAMES]
        moving=poses[:STILL+1]
        m=State(**{k:(v[i] if isinstance(v,list) else v) for k,v in palette.items()})
        free_arms(poses,m)
        if i==0:
            for pose in poses:
                rest_at_waist(pose)
        part=partial(bake,w,col,m,poses)
        lower=partial(bake,w,col,m,moving)
        part('Head',head,lambda p:(p.nape,p.head))
        part('Neck',neck,lambda p:(p.nape,p.head))
        lower('Waistband',waistband,lambda p:(p.loc,p.hips))
        part('Shirt',shirt)
        part('Collar',collar,lambda p:(p.shoulder,p.torso))
        for s in SIDES:
            tail='_L' if s<0 else '_R'
            part('Sleeve'+tail,partial(sleeve,s=s))
            part('Arm'+tail,partial(arm,s=s))
            part('Hand'+tail,partial(hand,s=s),lambda p,s=s:(p.arms[s].wrist,p.arms[s].hand))
            lower('Trouser'+tail,partial(trousers,s=s))
            bake(w,col,m,shoe_samples(moving,s),'Shoe'+tail,partial(shoe,s=s))
