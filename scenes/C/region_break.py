"""Flight 376 · C · loose ice in the first three crossings.

Flight stations are C frames. Dimensions and offsets are metres. These are
spatial profiles of the ice, sampled with encounter() during construction.
Parent motion carries them across the camera and the illuminated skin.
Smaller folded lips below also lift in the shear, using relative shape keys.

Edit the knots in _wide_strands, _wing_strands and _nose_strands for the visible
passages. _broad_shade controls direct sun and cloud returns in the glass.
The timing of a change in shade can be edited independently of the near ice.
"""
from math import exp, sin, cos, pi
import bpy
from mathutils import Vector, noise
import base

PREFIX = 'BREAK_'
SEED = 37673
# One main shape per item except for the two branches of each fork.
STRANDS, TRAILS, WING_WISPS, WING_VEILS = 3, 2, 2, 1
FORKS, TAPERS, SHADES, FOLDS = 2, 1, 3, 4
TURNBACKS, LOWER_FOLDS, HOOKS = 2, 2, 1
SUNBREAK_SEED, HINGE_SEED, SHOULDER_SEED = 43, 76, 92
RAG_SEEDS = dict(S1_Scud=1, S1_Roll=2, S1_Interruption=3, S1_Outgoing=4,
                 S1_Loose_tail=5, S2_Portside=6, S2_Outer=7, S2_Graze=8,
                 S3_Head=9, S3_Split=10, S3_Crown=11, S3_Riven=12,
                 S3_Sublimation=13, S1_Backwash=14, S1_Undercut=15,
                 S3_Hook=18)
FOLD_OFFSET = 27
ALONG, ACROSS = 130, 22
FOLD_ALONG, FOLD_ACROSS = 106, 16
SHADE_ALONG, SHADE_ACROSS = 228, 46
BOX = base.AIR_BOX['BREAK']
C = base.CUES
# Edge turbulence in metres, optical depth per shot and radiance of the ice.
BILLOW_M = dict(S1=13., S2=21., S3=7.75)
COLUMN = dict(S1=.81, S2=.9, S3=.595)
ICE_GAIN = .94
SHADE_GAIN = 1.


def _smooth(a,b,x):
    t=min(1.,max(0.,(x-a)/(b-a)))
    return t*t*(3-2*t)


def _sample(keys,t):
    """Cubic interpolation of irregular stations, sloping tangents across joins."""
    i=1
    while i<len(keys)-1 and keys[i][0]<t:
        i+=1
    a,b=keys[i-1:i+1]
    p,q=keys[max(0,i-2)],keys[min(i+1,len(keys)-1)]
    d=b[0]-a[0]
    s=(t-a[0])/d
    e=s*s*(3-2*s)
    return tuple(x+(y-x)*e + d*s*(1-s)*.85*((1-s)*(y-l)/(b[0]-p[0])-s*(r-x)/(q[0]-a[0]))
                 for l,x,y,r in zip(p[1:],a[1:],b[1:],q[1:]))


class _Nodes:
    """Optical depth, with deterministic transparent rays and no sampled lights."""
    def __init__(self,tag):
        m=self.mat=bpy.data.materials.new(PREFIX+'EMIT_'+tag)
        m.use_nodes=True
        m.cycles.emission_sampling='NONE'
        self.t=m.node_tree
        self.t.nodes.clear()
        self.row={}
    def node(self,kind,*values,**kw):
        n=self.t.nodes.new('ShaderNode'+kind)
        for key,v in kw.items():
            setattr(n,key,v)
        layer=0
        for i,v in enumerate(values):
            if v is None: continue
            if hasattr(v,'node'):
                self.t.links.new(v,n.inputs[i])
                layer=max(layer,round(v.node.location.x/215)+1)
            else: n.inputs[i].default_value=v
        n.location=(215*layer,self.row.get(layer,0))
        self.row[layer]=n.location.y-(440 if kind=='TexNoise' else 245)
        return n
    def math(self,op,*args):
        return self.node('Math',*args,operation=op).outputs[0]
    def mul(self,x,*args):
        for y in args: x=self.math('MULTIPLY',x,y)
        return x
    def add(self,x,*args):
        for y in args: x=self.math('ADD',x,y)
        return x
    def ramp(self,x,a,b,v,w):
        return self.node('MapRange',x,a,b,v,w,interpolation_type='SMOOTHSTEP').outputs[0]
    def attr(self,tag):
        return self.node('Attribute',attribute_name=PREFIX+tag).outputs['Vector']
    def mist(self,tau,col,gain):
        transmitted=self.math('EXPONENT',self.mul(-1.,tau))
        ice=self.node('Emission',col,gain).outputs[0]
        clear=self.node('BsdfTransparent').outputs[0]
        self.node('OutputMaterial',self.node('MixShader',transmitted,ice,clear).outputs[0])
        return self.mat


def _filament_material(close=False):
    n=_Nodes('Crown' if close else 'Rimed_ice')
    v,density,gain=n.node('SeparateXYZ',n.attr('profile')).outputs
    p=n.attr('gust')
    # Two different frames of reference. A coiling median surface for the
    # filaments, eroded by nearly isotropic turbulence in metres through them.
    air=n.attr('weather')
    # Shear stretches a turbulent cell more along the direction of travel
    # at the crown than out past the wing. Use the big eddies to open the
    # column first. Shorter ones only cut into their edges.
    if close:
        air=n.node('VectorMath',air,(.53,1.18,.96),operation='MULTIPLY').outputs[0]
    wave=n.node('TexNoise',p,None,.78,3.8,.56)
    billow=n.node('TexNoise',air,None,.73,3.2,.56)
    a=n.node('VectorMath',billow.outputs[1],(1.15,1.08,.93),operation='MULTIPLY').outputs[0]
    curl=n.node('VectorMath',air,a,operation='ADD').outputs[0]
    tuft=n.node('TexNoise',curl,None,1.86,4.6,.562)
    mid=tuft.outputs[0]
    fine=n.node('TexNoise',curl,None,7.2,4.,.55).outputs[0]
    v1=n.add(v,n.add(wave.outputs[0],-.5),n.mul(.51,n.add(mid,-.5)))
    rim=n.ramp(n.math('ABSOLUTE',v),.64,.998,1.,0.)
    peak=n.add(n.mul(.39,wave.outputs[0]),n.mul(.65,billow.outputs[0]),
               n.mul(.92,mid),n.mul(.45,fine),-1.21)
    body=n.ramp(n.add(peak,n.mul(-.62,v1,v1)),-.172,.15,0.,1.)
    # Fine ridges ride a thinner, softer column of ice. At 350 m/s a
    # sunlit edge much shorter than one fuselage can flash between frames.
    soft=n.add(n.mul(.65,v),n.mul(.35,v1))
    bed=n.math('EXPONENT',n.mul(-4.35,soft,soft))
    if close:
        # Keep a little backscatter even through the holes, but leave
        # enough clear air to separate the branches through a long shutter.
        bite=n.add(n.mul(.49,bed),n.mul(.96,body))
    else:
        bite=n.add(n.mul(.27,bed),n.mul(1.23,body))
    # Shear the little folds along the ice layer. Keep their cross sections
    # irregular even after the shutter integrates seven metres of travel.
    pulled=n.node('VectorMath',air,(1.31,1.63,1.51),operation='MULTIPLY').outputs[0]
    bend=n.node('VectorMath',billow.outputs[1],(.78,1.72,1.19),operation='MULTIPLY').outputs[0]
    twist=n.node('VectorMath',tuft.outputs[1],(.40,.91,.63),operation='MULTIPLY').outputs[0]
    pulled=n.node('VectorMath',pulled,bend,operation='ADD').outputs[0]
    pulled=n.node('VectorMath',pulled,twist,operation='ADD').outputs[0]
    tufted=n.node('TexNoise',pulled,None,1.42,4.3,.56).outputs[0]
    strand=n.ramp(n.add(tufted,n.mul(.35,n.add(fine,-.5))),.349,.66,0.,1.)
    detail=1.13 if close else 1.23
    bite=n.mul(bite,n.add(1.-.5*detail,n.mul(detail,strand)))
    g=n.node('NewGeometry')
    incidence=n.node('VectorMath',g.outputs['Normal'],g.outputs['Incoming'],operation='DOT_PRODUCT').outputs[1]
    side=n.ramp(n.math('ABSOLUTE',incidence),.06,.4,0.,1.)
    tau=n.mul(density,rim,bite,side)
    # The light enters the high, east side. Compare the local column to
    # the one sunward of it to light the edges and cool the hollows.
    d=base.SUN_VECTOR
    ahead=(d.y,(d.z+.04*d.y)*1.35,d.x)
    hi=n.node('VectorMath',curl,tuple(.169*k for k in ahead),operation='ADD').outputs[0]
    cover=n.node('TexNoise',hi,None,1.86,4.6,.562).outputs[0]
    light=n.ramp(n.add(n.mul(1.12,v1),n.mul(3.75,n.add(mid,n.mul(-1.,cover))),
                       n.mul(-.78,peak),n.mul(1.42,n.add(fine,-.50))),-.56,.51,0.,1.)
    light=n.add(n.mul(.78,light),n.mul(.25,strand))
    col=n.node('MixRGB',light,(.188,.296,.497,1.),(1.37,1.38,1.365,1.)).outputs[0]
    sun=n.node('VectorMath',g.outputs['Incoming'],-base.SUN_VECTOR,operation='DOT_PRODUCT').outputs[1]
    phase=n.ramp(sun,-.45,.73,.71,1.18)
    return n.mist(tau,col,n.mul(gain,phase,ICE_GAIN))


def _screen_material():
    n=_Nodes('Passing_shade')
    # The glossy return sees the underside, including its small torn edges.
    # Direct light sees the soft profile integrated over the solar disc.
    depth,margin,_=n.node('SeparateXYZ',n.attr('profile')).outputs
    p=n.node('TexCoord').outputs['Object']
    p=n.node('VectorMath',p,(.165,.071,.104),operation='MULTIPLY').outputs[0]
    swell=n.node('TexNoise',p,None,.33,3.8,.555)
    q=n.node('VectorMath',p,swell.outputs[1],operation='ADD').outputs[0]
    crystals=n.node('TexNoise',q,None,1.04,4.6,.551).outputs[0]
    cut=n.add(swell.outputs[0],n.mul(.71,n.add(crystals,-.5)))
    flecks=n.ramp(cut,.235,.761,.157,1.295)
    veil=n.mul(margin,flecks)
    path=n.node('LightPath')
    # Carry a little of the same optical structure into the penumbra.
    key=n.ramp(cut,.27,.73,.61*SHADE_GAIN,1.5*SHADE_GAIN)
    optical=n.node('MixRGB',path.outputs['Is Shadow Ray'],veil,key).outputs[0]
    tint=n.ramp(n.add(crystals,n.mul(-.22,cut)),.182,.69,0.,1.)
    sky=n.node('MixRGB',tint,(.23,.36,.53,1.),(.75,.82,.96,1.)).outputs[0]
    return n.mist(n.mul(depth,optical),sky,.85)


class _Air:
    def __init__(self):
        self.col=bpy.data.collections.new('BREAK')
        bpy.context.scene.collection.children.link(self.col)
        self.ice=_filament_material()
        self.near=_filament_material(close=True)
        self.screen=_screen_material()

    def grid(self,name,centre,n,m,verts,profile,coords=None,weather=None,projected=False):
        tag=PREFIX+name
        # Check the entire optically feathered mesh, including clear edges.
        for axis,(lo,hi) in enumerate(zip(*BOX)):
            if min(p[axis] for p in verts)+centre[axis] < lo or max(p[axis] for p in verts)+centre[axis] > hi:
                raise ValueError(f'{tag} leaves the assigned air on axis {axis}')
        mesh=bpy.data.meshes.new(tag)
        faces=[(k,k+1,k+m+2,k+m+1) for i in range(n) for k in range(i*(m+1),i*(m+1)+m)]
        mesh.from_pydata(verts,[],faces)
        mesh.update()
        mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
        for key,data in (('profile',profile),('gust',coords),('weather',weather)):
            if data is not None:
                a=mesh.attributes.new(PREFIX+key,'FLOAT_VECTOR','POINT')
                a.data.foreach_set('vector',[v for p in data for v in p])
        ob=bpy.data.objects.new(tag,mesh)
        self.col.objects.link(ob)
        ob.parent=base.air()
        ob.location=centre
        ob.visible_diffuse=False
        ob.visible_volume_scatter=False
        ob.visible_transmission=False
        # The high banks are the sunward continuation of the visible ice.
        # Keep them in specular and shadow paths only, even if a wider lens
        # at the bottom of the S1 zone catches the underside of the S2 bank.
        ob.visible_camera=(coords is not None or projected)
        ob.visible_shadow=not ob.visible_camera
        scatter=self.near if name.startswith('S3_') else self.ice
        if not projected:
            mesh.materials.append(self.screen if coords is None else scatter)
        return ob


def _rag(air,name,y,keys,lean,bow=.24,gain=1.,holes=(),wavelength=24.,
         eddies=(),scale=1.,size=None,fold=None,gaps=(),grid=None,roll=0.):
    """Bent cross-sections run from v=-1 to 1. Each key gives
    (frame of passage through y, east x, height z, half width, optical depth).
    Eddies, holes and gaps use (C, centre v, C radius, v radius, strength).
    Strength is rotation in radians for eddies or fractional thinning for holes
    and gaps. Holes turn with the curl. Gaps open across it.
    Fold is (east, north, height, relative depth, optional gaps) of the return.
    """
    returning=name.endswith('_Fold')
    seed=RAG_SEEDS[name.removesuffix('_Fold')]+(FOLD_OFFSET if returning else 0)
    n,m=grid or ((FOLD_ALONG,FOLD_ACROSS) if returning else (ALONG,ACROSS))
    start,end=keys[0][0],keys[-1][0]
    x0,z0,*_=_sample(keys,(start+end)/2)
    centre=base.encounter((start+end)/2,(x0,y,z0))
    verts,profiles,coords=[],[],[]
    weather=[]
    sid=name.split('_',1)[0]
    near=sid=='S3'
    size=size or BILLOW_M[sid]
    scale*=COLUMN[sid]
    phase=(SEED+seed)*2.3999632297
    for i in range(n+1):
        u=i/n
        c=start+(end-start)*u
        x,z,h,depth=_sample(keys,c)
        gust=sin(phase+c*.69)+.43*sin(2*phase+c*1.24)
        t=sin(phase+c*.44)
        if near:
            flutter=.033*sin(c*1.09+phase*3.15)+.054*sin(c*.72-.92*phase)
            if name in ('S3_Head','S3_Split'):
                # Let the upper arm fall behind. Keep the lower lip
                # moving through the cheek over more than one exposure.
                flutter*=.42
                gust*=.45
                t*=.45
                z+=h*(flutter+.067*sin(c*.61-.1*phase))
            else:
                z+=h*(flutter+.152*sin(c*.61-.1*phase))
            x+=h*(flutter*.25+.095*sin(c*.74+phase*1.56))
            h*=1.+.182*sin(2.763*phase+c*.914)+.37*flutter
        h*=1+.093*gust
        for j in range(m+1):
            v=2*j/m-1
            dx=h*(v*(lean+.10*t)+bow*(v*v-.15)+.06*gust)
            dz=h*(v+.065*gust+.13*t)
            p=base.encounter(c,(x+dx,y,z+dz))
            local=p-centre
            verts.append(local)
            weather.append((local.y/size, (local.z+.04*local.y)*(1.08 if sid=='S1' else 1.35)/size,
                            local.x/size+seed*8.33))
            # Draw one end back through the other in material coordinates.
            # This keeps the scatter soft where the torn lip doubles.
            t0,w=c,v
            for q,a,l,r,turn in eddies:
                xx=(t0-q)/l
                zz=(w-a)/r
                angle=turn*exp(-xx*xx-zz*zz)
                t0=q+l*(xx*cos(angle)-zz*sin(angle))
                w=a+r*(xx*sin(angle)+zz*cos(angle))
            tau=max(0.,depth)*scale*_smooth(1.,.71,abs(v))
            for f,a,l,r,power in holes:
                tau*=1-power*exp(-((t0-f)/l)**2-((w-a)/r)**2)
            for f,a,l,r,power in gaps:
                tau*=1-power*exp(-((c-f)/l)**2-((v-a)/r)**2)
            if near:
                # Retain a clear volume around the body even at a glancing angle.
                tau*=_smooth(1.72,2.25,((p.z+p.y*base.CLIMB_RATE/base.GROUND_SPEED)**2+p.x*p.x)**.5)
            if name=='S2_Graze' or near:
                # Invariant height along the route. Fade before reaching the wing.
                tau*=_smooth(-1.64,-.86,p.z+p.y*base.CLIMB_RATE/base.GROUND_SPEED)
            if name in ('S1_Undercut','S1_Interruption','S1_Interruption_Fold'):
                # A scallop in the higher part of the second crossing.
                # Protect the white point against the bright shelf.
                dy=(p.y-3513.+.92*(p.x+21.))/23.
                dz=(p.z+166.7+.54*(p.x+21.)+.051*(p.y-3513.))/3.9
                tau*=1.-.79*exp(-dy*dy-dz*dz)
            # Both sides share a slanting gap over the loaded tip at C127.
            if name.startswith('S2_Portside'):
                dy=(p.y-2855.)/88.
                dz=(p.z+.048*p.y+.326*p.x+10.8)/8.25
                tau*=1-.88*exp(-dy*dy-dz*dz)
            profiles.append((w,tau,gain*(1+.085*gust)))
            coords.append(((t0-start)*base.DRIFT.y/wavelength,1.055*w+.22*t,seed*3.794+.16*gust))
    obj=air.grid(name,centre,n,m,verts,profiles,coords,weather)
    if roll:
        _wind(obj,n,m,start,end,roll,phase)
    if fold:
        _fold(air,name,seed,y,keys,lean,fold)
    return obj


def _wind(ob,n,m,start,end,amount,phase):
    """The thin ends fray faster than the core of each eddy. The profile
    attributes ride on the deformation, with no moving texture projection."""
    ob.shape_key_add(name=PREFIX+'Still')
    key=ob.shape_key_add(name=PREFIX+'Shear')
    for i in range(n+1):
        u=i/n
        for j in range(m+1):
            v=2*j/m-1.
            h=amount*(.24+.76*(1.-(v-.25)**2)) * sin(pi*u)
            t=phase+9.13*u+1.46*v
            p=key.data[i*(m+1)+j].co
            p.x+=h*(.72+.43*sin(t))
            p.y+=h*.96*v
            p.z+=h*(.67*cos(t)+.48*sin(1.24*t)+.38)
    keys=ob.data.shape_keys
    keys.name=ob.name+'_Shear'
    for c,v in ((start-6,0.),(start+.27*(end-start),.32),(end+3,1.)):
        key.value=v
        key.keyframe_insert('value',frame=c)
    base.flight_keys(keys).name=ob.name+'_Lift'


def _fold(air,name,seed,y,keys,lean,fold):
    # The cooler return below a lip is several metres away, curving back
    # towards it at one end. Keep some sheer air between them. The leading
    # and returning faces travel through the shot at different angular speeds.
    dx,dy,dz,depth,*openings=fold
    stations=[]
    for c,x,z,h,tau in keys:
        r=sin(c*.367+seed)
        stations.append((c,x+dx*(1+.24*r),z+dz+.16*h*r,
                         h*(1.05+.27*cos(c*.56)),tau*depth*(1-.34*r)))
    _rag(air,name+'_Fold',y+dy,stations,-.8*lean,bow=-.18,
         gain=.76,wavelength=29.,size=15. if name.startswith('S1_') else None,
         gaps=openings[0] if openings else ())


def _extinction(seed,c,x,lo,hi,tau,feather,holes):
    # Uneven widths of the penumbra. A different scale of structure
    # is resolved in the broad shadow and at the last feathered edge.
    r=noise.fractal((x*.47/feather,.162*c,.19*seed),.81,2.13,3)
    h=noise.fractal((x*1.24/feather,c*.33,.23*seed),.97,1.96,3)
    if seed==HINGE_SEED:
        # The port edge rolls in on itself. A wide catch of light moves
        # in under it a little before the hinge comes clear.
        feather*=1.12+.45*sin(.89*c+.21*x)+.31*h
    edge=_smooth(0.,min(feather*(1+.39*r),(hi-lo)*.46),min(x-lo,hi-x))
    d=tau*edge*(1+.38*r+.19*h)
    if seed==HINGE_SEED:
        # The tip is so close that a ruler-straight break in the shade
        # would coincide with the hinge line. Tear it obliquely twice.
        wave=.74*sin(1.06*x+.7*c)+.36*sin(1.66*c-2.01*x)
        d*=exp(.47*wave+.31*h)
    for f,a,l,b,power,lean in holes:
        q=(c-f)/l
        off=(x-a-lean*(c-f))/b
        d*=1-power*exp(-(q+.17*r)**2-(off+.24*h)**2)
    return max(d,0.)


def _shade(air,name,seed,point,range_m,keys,feather,holes):
    """Projection along the real key. Keys are C frame, left & right edges
    in metres relative to point, peak optical depth, optional feather width.
    The holes have the same form as _rag gaps, in metres along the bank
    instead of v. The final number skews their axis in metres per frame."""
    n,m=SHADE_ALONG,SHADE_ACROSS
    start,end=keys[0][0],keys[-1][0]
    target=Vector(point)
    centre=base.encounter((start+end)/2,target+base.SUN_VECTOR*range_m)
    verts,profiles=[],[]
    for i in range(n+1):
        c=start+(end-start)*i/n
        lo,hi,tau,*width=_sample(keys,c)
        falloff=width[0] if width else feather
        for j in range(m+1):
            u=.5-.5*cos(pi*j/m)
            x=lo+(hi-lo)*u
            d=_extinction(seed,c,x,lo,hi,tau,falloff,holes)
            path=range_m+2.6*sin(5*u+c*.32)+1.7*cos(c*.75+x*.06)
            p=base.encounter(c,target+Vector((x,0,0))+path*base.SUN_VECTOR)
            verts.append(p-centre)
            # A little more ice in view toward the west edge. A near ray can
            # leave this part of the bank before the crown is fully lit.
            margin=.67+.42*_smooth(.63,.18,u)
            profiles.append((max(0.,d),margin,0.))
    return air.grid(name,centre,n,m,verts,profiles)


def _broad_shade(air):
    # One dense head, ragged gaps in the penumbra and a long, light end.
    a=C['broken_light']
    _shade(air,'Sunbreak',SUNBREAK_SEED,(0,28,-2),60,[
        (a-20,-22,8,0),(a-13,-26,13,.23),(a-9,-35,26,.57),
        (a-5,-24,36,.76),(a,-25,30,2.30),(a+3,-26,21,1.53),
        (a+6,-20,11,.67),(a+9,1,25,.55),(a+15,8,24,0)],13,
        [(a-5,-1,2.4,9,.95,1.6),(a-.46,6.73,1.8,3.44,.92,-2.1),(a+1.52,1.17,1.18,6.5,.96,-1.3),
         (a+1,-9.8,1.25,2.3,.8,.85)])
    # Sweep across the outboard end of the port wing as the control unloads.
    b=C['ease']
    _shade(air,'Over_the_hinge',HINGE_SEED,base.SUBJECT['S2'],36,[
        (b-32,-9,25,0),(b-24,-12,23,.33),(b-18,-14,11,.98),
        (b-14,-9,21,1.93),(b-9,-20,16,.98),(b-4,-16,5.4,2.25),
        (b,-21,2.57,2.6),(b+6,-25,-2.52,.83),(b+11,-11,6.2,1.04),
        (b+14.68,-14,6.4,1.46),(b+19,-21,-2,.41),(b+24,-25,-9,0)],2.93,
        [(b-14.12,2.83,2.78,1.56,.82,-.51),
         (b-10,1.48,4.2,1.77,.93,-.37),(b-4,-4.2,3.2,2.53,.68,.42),
         (b+.14,-.66,1.82,1.17,.99,-2.21),(b+.6,-3.1,2.36,1.28,.69,1.11),(b+12,-1.64,3.47,1.74,.82,.56)])
    # Nose runs out of the broad bank first. The little tongue left at the
    # east margin can still brush the crown, well clear of the probe's ray.
    k,e=C['point'],C['last_shade']
    _shade(air,'Shoulder',SHOULDER_SEED,(0,7,0),24,[
        (k-36,-8,14,0,1.24),(k-27,-9,13,.64,1.24),(k-18,-13,9,1.52,1.24),
        (k-11,-17,8,.8,1.24),(k-6,-13.8,5.4,2.16,1.74),(k-2.6,-18,2.85,1.95,2.28),
        (k,-21,-.35,1.18,2.38),(k+6,-20,-3,.51,2.08),(k+13,-11,-1,.92,1.51),
        (e-9,-13,-1.5,1.17,1.24),(e-6,-17,.04,1.2,1.24),(e,-21,.66,2.49,1.44),
        (e+4,-16,-1.,1.27,1.24),(e+9,-9,-3,0,1.24)],1.24,
        [(k-12,-.5,2.6,2.3,.92,.26),(k-6,2,1.9,1.9,.78,-.2),
         (k+1,-16,5.2,2.23,.91,.58),(e+.33,-12.9,4.32,3.93,.73,-1.89)])


def _wide_strands(air):
    # A first overlapping roll, a thinner tail at C57, then the broken lip.
    a,b=C['first_shred'],C['second_shred']
    _rag(air,'S1_Scud',47,[
        (a-16,-37,-17,11,0),(a-10,-34,-11,10,.47),(a-6,-32,-6,9,.38),
        (a-2,-30,-6,10,.63),(a,-29,-1.45,9,.97),(a+2,-27,9,9,.59),
        (a+6,-23,12,8,.36),(a+13,-21,8,9,0)],-.19,
        holes=[(a-1.1,.36,1.55,.28,.98),(a+1.8,-.34,1.4,.56,.96)],
        eddies=[(a+.26,.23,1.35,.68,2.26)],wavelength=31,scale=.87,
        fold=(6,-10,-3.4,.28),
        gaps=[(a-.18,.43,.53,.51,.88),(a+.25,-.09,.31,.23,.96),
              (a-1.11,-.08,.71,.42,.94)])
    _rag(air,'S1_Roll',49,[
        (a-1,-56,15,6,0),(a+5,-51,11,12,.15),(a+8,-45,8,8,.41),
        (a+12,-43,-1.5,9,.22),(a+19,-35,-9,12,.18),(a+25,-38,-8,8,0)],.22,
        eddies=[(a+9,-.17,1.7,.63,-2.4)],scale=.85)
    _rag(air,'S1_Interruption',36,[
        (b-15,-16,12,13,0),(b-9,-18,9,10,.23),(b-4,-21,7,7,.46),
        (b-2,-22,7,10,.6),(b,-20,.6,10,.8),(b+3,-17,-9,11,.57),
        (b+8,-18,-8,7,.21),(b+12,-17,-11,12,.36),(b+21,-22,-16,7,0)],.12,
        holes=[(b-1.2,-.29,1.69,.44,.96),(b+1.5,.55,.94,.33,.91)],
        eddies=[(b-1,.12,1.97,.64,-1.5),(b+3,-.25,1.1,.6,2.45)],wavelength=29,
        scale=.76,fold=(-7,-13,3.9,.32),gaps=[(b+.75,.44,.43,.35,.58),
              (b+.49,.04,.57,.58,.85)])
    _rag(air,'S1_Outgoing',49,[
        (-11,-33,6,11,0),(-4,-45,2,12,.25),(1,-48,-2,8,.3),
        (4,-52,-5,10,.22),(13,-44,-8,6,0)],-.24)
    _rag(air,'S1_Loose_tail',43,[
        (43,-21,-5,7,0),(51,-28,-6,8,.21),(56,-30,-3,8,.18),
        (62,-35,-8,6,.12),(72,-33,-18,12,0)],.3)


def _wing_strands(air):
    # A wider billow beyond the tip. Cut through the return as well so
    # the opening into the sea lasts after the bright patch on the wing.
    a,b=C['load'],C['ease']
    _rag(air,'S2_Portside',-12,[
        (a-24,92,-46,28,0),(a-14,88,-25,24,.42),(a-9,95,-18,16,.94),
        (a-6,99,-19,12,.82),(a-3,101,-26,22,.67),(a+.3,106,-28,25,.97),
        (a+2.75,109,-38,20,.61),(a+5,104,-43,28,.91),(a+8,111,-59,30,.62),
        (a+12,107,-64,28,.17),(a+20,105,-69,30,0)],-.13,
        holes=[(a-1,.08,4.5,.46,.97)],eddies=[(a-5,.16,2.6,.73,1.56)],
        wavelength=38,scale=.80,size=35.,gain=.94,fold=(-13,10,-5,.37),
        gaps=[(a+4.6,-.04,2.9,.42,.71),(a-5,.39,1.32,.55,.78)])
    _rag(air,'S2_Outer',25,[
        (b-11,46,-8,11,0),(b,41,-10,9,.33),(b+6,48,-12,9,.67),
        (b+9,51,-11,12,.53),(b+11,53,-13,9,.72),(b+13,58,-17,14,.98),
        (b+19,48,-23,21,.49),(b+33,63,-35,16,0)],.14,
        holes=[(b+9,-.08,2.67,.55,.98)],
        eddies=[(b+11,-.15,1.92,.6,2.8),(b+16,.1,2.42,.65,-2.1)],
        wavelength=25,scale=.74,size=27.,
        fold=(14,-10,-6,.28,[(b+15.4,-.03,3.35,.62,.86)]),
        gaps=[(b+14.85,-.02,3.32,.58,.955),(b+19,.23,3.6,.49,.73),
              (b+1.33,-.42,3.9,.51,.90)])
    _rag(air,'S2_Graze',46,[
        (b-7,5.2,-4,1.8,0),(b,5.5,-3.8,1.7,.08),(b+4,5.4,-3.32,1.75,.185),
        (b+9,6,-2.6,1.9,.10),(b+15,6.3,-1.7,2.1,0)],.18,wavelength=13,size=10.2)


def _nose_strands(air):
    # Two pairs at different depths, each with a missing section. Riven
    # dies above the main lip. The last thin tail ends at C274, north of LIFE.
    a,b=C['point'],C['last_shade']
    _rag(air,'S3_Head',9,[
        (a-32,-4,11,6,0),(a-22,-4.5,7.8,6,.161),
        (a-18,-4.3,6.7,5.4,.31),(a-14,-4.2,4.1,4.1,.48),(a-12,-4.2,3.85,3.67,.49),
        (a-9,-4.5,3.8,3.9,.35),(a-6,-4,1.55,4.1,.215),(a,-5,1.6,2.5,.106),
        (a+5,-6,.7,2.6,0)],.42,bow=.08,holes=[(a-12,.14,3.8,.42,.97)],wavelength=27,
        eddies=[(a-13,-.03,2.45,.7,2.55),(a-9,-.32,3.1,.58,-.37)],
        gaps=[(a-8.2,.28,1.57,.21,.58)])
    _rag(air,'S3_Split',10,[
        (a-21,-6.1,10,2,0),(a-14,-5.8,7.55,2.86,.23),(a-10,-5.7,8.6,3.4,.27),
        (a-4,-5.5,10,4,.14),(a+6,-6,12,4,0)],.33,bow=-.11,
        gaps=[(a-7.93,-.44,1.96,.43,.68)])
    _rag(air,'S3_Crown',9,[
        (b-26,-3.5,11,3.5,0),(b-19,-3.9,6.4,4.5,.122),
        (b-17,-3.8,6.54,4.4,.177),(b-15,-4.,5.7,4.7,.306),(b-11,-4.1,5.5,4.,.4),
        (b-9,-4,3.9,3.8,.39),(b-4,-4.2,2.97,3.17,.23),
        (b+3,-4.2,.7,2.6,0)],.43,bow=.11,holes=[(b-10,-.08,2.91,.41,.94)],
        eddies=[(b-10,-.21,2.2,.7,2.31)],wavelength=33,
        gaps=[(b-14.9,.02,3.04,.61,.36),(b-3.51,.09,1.61,.265,.845),(b-5.7,.19,2.28,.37,.68)])
    _rag(air,'S3_Riven',9,[
        (b-18,-5.4,9,2,0),(b-12,-5.4,7.6,2.7,.19),
        (b-7,-5.8,9.4,2.4,.21),(b-4,-6,8.6,2.8,.012),(b+3,-6,9,3,0)],.21)
    _rag(air,'S3_Sublimation',11,[
        (b-3,-5,2.4,3,0),(b+3,-5,3,3.5,.13),(b+9,-4.7,4.6,3.,.105),
        (b+14,-4.6,4.8,3.8,.08),(b+21,-4,1,2.7,0)],.36,bow=-.16)


def _turnbacks(air):
    # Each has a short, steep side torn away from its main roll. The
    # standing arm and the returning arm pass the same window at different
    # angles. Short, heavily eroded roots. Keep the foremost end open.
    a,b=C['first_shred'],C['second_shred']
    _rag(air,'S1_Backwash',50,[
        (a-7,-18,-8,6,0),(a-4,-16,-4,8,.17),(a-1.76,-16,2.3,7,.47),
        (a-.63,-15.7,6.2,9,.94),(a+.58,-16,5.7,8,.82),
        (a+2,-15.4,0,5,.45),(a+4.8,-17,-8,6,.36),(a+10,-20,-10,7,0)],
        .24,bow=.2,gain=1.03,size=16.,wavelength=23.,
        holes=[(a-.66,.13,.88,.33,.98),(a+1.8,-.05,1.5,.51,.79)],
        eddies=[(a-.17,-.12,1.16,.77,-2.71)],
        gaps=[(a+1.88,.58,1.0,.8,.85)],grid=(94,20),roll=1.04)
    _rag(air,'S1_Undercut',55,[
        (b-10,-30,8,7,0),(b-6,-28,11,7,.16),(b-3,-29,19,8,.22),
        (b-1,-29,14,6,.51),(b+.41,-29,13,8,.79),(b+1.6,-28,9,9,.45),
        (b+3.1,-28,5,9,.18),(b+7,-27,12,6,.16),(b+12,-27,4,8,0)],
        -.16,bow=-.17,gain=.94,size=14.,wavelength=25,
        holes=[(b-1.1,-.07,1.57,.37,.91),(b+3,.11,.95,.42,.88)],
        gaps=[(b+1.34,.27,.8,.64,.93),(b+.44,.37,.46,.38,.71)],eddies=[(b-.56,-.25,1.06,.71,2.43)],
        grid=(96,20),roll=-.86)


def _wind_noise(rng,shape,knots):
    """Smooth, irregular cells. Knots are counts along view, Sun and north."""
    import numpy as np
    a=rng.standard_normal(knots,dtype=np.float32)
    for axis in (0,1,2):
        t=np.linspace(0,knots[axis]-1.0001,shape[axis],dtype=np.float32)
        i=t.astype(np.int32)
        f=(t-i).astype(np.float32)
        f=(f*f*(3.-2.*f)).reshape([shape[axis] if j==axis else 1 for j in range(3)])
        a=np.take(a,i,axis=axis)*(1.-f)+np.take(a,i+1,axis=axis)*f
    return a


def _downwind_columns():
    """A torn lobe just below the S3 fork. Integrate the irregular thickness
    and the shielding above each parcel at build time. V points up toward
    the light, U north. Separate near and far halves preserve parallax."""
    import numpy as np
    rng=np.random.default_rng(SEED+61)
    shape=(28,192,576)
    w,v,u=np.ogrid[-12:12:28j,-35:35:192j,-106:106:576j]
    w,v,u=[q.astype(np.float32) for q in (w,v,u)]
    def wind(a,b,c):
        return _wind_noise(rng,shape,(a,b,c))
    gust=wind(4,6,11)
    shear=wind(5,9,18)
    fleck=wind(7,16,36)
    turbulence=wind(10,29,73)+.71*wind(16,52,128)+.48*wind(24,83,213)
    # Two currents, one unravelling on the falling side of the other.
    y=u+6.3*gust+3.4*fleck+1.35*turbulence
    z=v+.062*u+4.1*shear+1.31*fleck+.81*turbulence
    d=w+1.94*shear+1.08*gust
    a=1.68*np.exp(-((y-9.)/20.)**2-((z+1.8)/9.8)**2)
    sn=y-9.
    y=9.+sn*np.cos(a)-(z+1.8)*np.sin(a)*1.76
    z=-1.8+(z+1.8)*np.cos(a)+sn*np.sin(a)*.57
    # Erode an oblique group of thick and thin parcels down to a tenuous
    # fringe. All distances here are metres. The two halves share a hollow.
    q=np.zeros(shape,np.float32)
    for cy,cz,cw,sy,sz,sw,strength in (
        (-55.,10.,3.,17.,3.,3.5,.61),(-31.,7.,2.,23.,5.7,6.,.96),
        (-12.,5.,-2.,16.,6.9,6.1,1.02),(5.,4.,1.,17.,6.7,5.,1.04),
        (20.,-4.,-1.,14.,6.,6.,.96),(31.,-7.,-3.,17.,3.9,4.,.76),
        (46.,-3.,-2.,13.,4.,4.,.67),(63.,-6.,2.,10.,3.,3.7,.46),
        (-19.,-7.,3.,15.,2.3,5.,.71),(-4.,-8.,4.,10.,2.6,4.,.82)):
        r=((y-cy)/sy)**2+((z-cz)/sz)**2+((d-cw)/sw)**2
        q+=strength*np.exp(-r)
    q*=1.-.97*np.exp(-((y-8.)/9.)**2-((z+2.)/5.)**2)
    q=np.clip(q*(1.+.61*fleck+.52*turbulence+.22*shear)-.438,0.,1.8)
    q*=np.clip((35.-np.abs(v))/8.,0.,1.)*np.clip((106.-np.abs(u))/17.,0.,1.)
    # A sample is .86 m deep. Integrate the light along the solar ray first.
    # A few cohesive threads last through the depth of the lobe. Shorter
    # scales in the cloud above are independent along the line of sight.
    plane=(1,shape[1],shape[2])
    fibres=_wind_noise(rng,plane,(2,23,51))+.58*_wind_noise(rng,plane,(2,54,124))
    # Fibres in a falling sheet change direction as the
    # denser core rolls over. The path of each is carried with the ice.
    cross=_wind_noise(rng,plane,(2,9,19))+.31*_wind_noise(rng,plane,(2,24,35))
    drop=_wind_noise(rng,plane,(2,17,25))+.61*_wind_noise(rng,plane,(2,42,56))
    webs=_wind_noise(rng,plane,(2,47,33))+.7*_wind_noise(rng,plane,(2,83,44))
    xi=np.arange(shape[-1])[None,None,:]
    r=(np.arange(shape[1])[None,:,None]+cross*3.25+drop*1.19).clip(0,shape[1]-1.01)
    j=r.astype(np.int32)
    f=(r-j).astype(np.float32)
    web=webs[0,j,xi]*(1.-f)+webs[0,j+1,xi]*f
    q*=np.clip(1.02+.85*fibres+.33*drop+.62*web,.054,2.6)
    dt=q*.152*(24/shape[0])
    sun=np.exp(-.243*(70/shape[1])*(np.cumsum(q[:,::-1],axis=1)[:,::-1]-.5*q))
    for i in (0,1):
        section=slice(i*14,(i+1)*14)
        t=dt[section]
        weight=t*np.exp(-np.cumsum(t,axis=0)+.5*t)
        total=weight.sum(axis=0)
        illum=(weight*sun[section]).sum(axis=0)/(.00001+total)
        centre=(weight*w[section]).sum(axis=0)
        centre=(centre+(-.48 if i==0 else .48))/(total+.08)
        rgba=np.empty((*total.shape,4),np.float32)
        rgba[:,:,0]=t.sum(axis=0)
        rgba[:,:,1]=illum
        rgba[:,:,2]=total
        rgba[:,:,3]=1.
        yield rgba,centre


def _underlip(air,t):
    import numpy as np
    n,m=74,22
    centre=base.encounter(t,(100,-49,-95))
    for i,(rgba,depth) in enumerate(_downwind_columns()):
        name='S3_Fall_inner' if i==0 else 'S3_Fall'
        h,w=depth.shape
        image=bpy.data.images.new(PREFIX+name,width=w,height=h,alpha=False,float_buffer=True)
        image.colorspace_settings.name='Non-Color'
        image.pixels.foreach_set(rgba.ravel())
        image.update()
        image.pack()
        # Fit a softly warped surface to the mean depth of each half.
        verts,uv=[],[]
        for a in range(n+1):
            for b in range(m+1):
                s,r=a/n,b/m
                y,z=(s-.5)*212,(r-.5)*70
                cy,cz=round(s*(w-1)),round(r*(h-1))
                d=float(np.mean(depth[max(cz-5,0):cz+6,max(cy-6,0):cy+7]))
                # Rise over the near shoulder as the low, southern end
                # unravels. Keep slate behind the probe.
                rise=.85+(6.4+1.57*sin(.089*y))*_smooth(-21.,16.,y)
                verts.append((.789*d+.615*z,y-.38*d,.789*z-.615*d+rise))
                uv.append((s,r,0.))
        ob=air.grid(name,centre,n,m,verts,uv,projected=True)
        # A fine flutter on the optically thin fringe, anchored to its depth.
        f=_Nodes(name)
        raw=f.attr('profile')
        p=f.node('TexCoord').outputs['Object']
        little=f.node('TexNoise',p,None,.34,4.5,.562)
        ds=f.node('VectorMath',little.outputs[1],(.5,.5,.5),operation='SUBTRACT').outputs[0]
        ripple=f.node('VectorMath',ds,(.012,.033,0.),operation='MULTIPLY').outputs[0]
        coord=f.node('VectorMath',raw,ripple,operation='ADD').outputs[0]
        mask=f.node('TexImage',coord,image=image,extension='CLIP',interpolation='Cubic')
        tau,light,_=f.node('SeparateXYZ',mask.outputs[0]).outputs
        rim=f.add(little.outputs[0],-.5)
        # Fine tufts on the turned-over edge of the column follow the
        # wind, changing height erratically by a few tens of centimetres.
        along=f.node('VectorMath',p,(1.13,.74,1.46),operation='MULTIPLY').outputs[0]
        over=f.node('VectorMath',ds,(.91,.75,1.28),operation='MULTIPLY').outputs[0]
        lift=f.node('VectorMath',along,over,operation='ADD').outputs[0]
        tips=f.node('TexNoise',lift,None,1.83,3.5,.6).outputs[0]
        edge=f.add(tips,-.5)
        light=f.add(light,f.mul(.54,rim),f.mul(.44,edge))
        tau=f.mul(tau,f.ramp(f.add(rim,f.mul(.67,edge)),-.20,.24,.34,1.68))
        col=f.node('MixRGB',light,(.094,.184,.348,1.),(1.125,1.163,1.18,1.)).outputs[0]
        ob.data.materials.append(f.mist(tau,col,.86))


def _nose_returns(air):
    # The underside, seen in the gap behind the shoulder, sweeps left
    # more slowly than the near fork. Let it drop out of view in pieces.
    t=C['last_shade']-15
    _underlip(air,t)
    # A bent outer wisp on the near fork, just clear of the metal.
    _rag(air,'S3_Hook',10,[
        (t-9,-3.2,8,2,0),(t-4,-3.1,6.4,2.5,.09),(t-2,-2.9,5.6,2.1,.126),
        (t+.82,-2.8,4.2,1.58,.208),(t+2.7,-2.9,4.9,2.0,.134),
        (t+6.4,-3,5.1,1.8,.14),(t+9,-3.3,5.9,2.7,.08),(t+13,-3.1,6.9,3.,0)],
        .29,bow=.14,size=7.,gain=1.05,wavelength=37.,
        holes=[(t+.65,-.24,1.9,.6,.93)],eddies=[(t+.3,.23,1.91,.74,2.46)],
        grid=(96,20),roll=.52)


def build():
    air=_Air()
    _broad_shade(air)
    _wide_strands(air)
    _wing_strands(air)
    _nose_strands(air)
    _turnbacks(air)
    _nose_returns(air)
    expected=TURNBACKS+LOWER_FOLDS+HOOKS+STRANDS+TRAILS+WING_WISPS+WING_VEILS+2*FORKS+TAPERS+SHADES+FOLDS
    if len(air.col.objects)!=expected:
        print("BREAK inventory changed, check station list counts")
