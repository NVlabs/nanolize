"""Air in the light of projector I. All lengths are metres.
Two watertight frusta share the field coordinates and the picture clock.
The hot updraught at the muzzle ends at the pane. The house has its own air.
Volume emission integrates a model of single scattering along the camera ray.
There is no lamp double-lighting PRINT and no volume enclosing the audience.

Tuning after integration
    HOUSE_GAIN, BOOTH_GAIN     beam in each half of the room
    HALO_GAIN                  forward scatter near PORT's illuminated glass
    SMOKE_CONTRAST             contrast of advected density changes in the house
    DUST_GAIN                  grains and fibres only
    AIR_EXP                    1.0 follows PRINT exactly, lower lifts the picture
The first five gains are also named Value nodes. LOOK sets minimum values
for Booth air gain and Fleck gain. Edit those nodes after LOOK to trim them.
Positive Y is the throw. The field coordinates u, v run from -1 to 1.

"""
from math import sin, cos, pi, tanh, tan, radians
import random
import bpy
from mathutils import Vector
import base as b

SEED = 718194
BOOTH_COUNT, HOUSE_COUNT = 42, 360

# Selected world Y positions along the throw, with independent motion around them.
LINT_DEPTHS=(1.45,2.48,3.31,.59,.89,1.21,2.84,3.95,4.55)
GLINT_DEPTHS=(.76,1.39,2.05,2.82,3.28,3.91,4.63)
LINT_COUNT, TUMBLERS, HIGH_GLINTS = len(LINT_DEPTHS), 3, len(GLINT_DEPTHS)
GRAIN_VARIANTS=16
WAKE_COUNT, BOOTH_FINELINT = 184, 14
# Break the paired reflections across the short shaft. Keys relative to the
# first booth mote. Values are height correction in metres and albedo factor.
BOOTH_VARIATION={5:(-.006,.96),20:(.002,.8),23:(.002,.44),35:(.006,.72)}

HOUSE_GAIN = 4.95
HALO_GAIN = 1.00
SMOKE_CONTRAST = .62
BOOTH_GAIN = .69
DUST_GAIN = 7.65
AIR_EXP = .658
DUST_EXP = .684
AIR_RGB = (.638,.792,1.)
LENS_X, START, LENS_Z = b.LENS[0]
END = b.SCREEN[1]
SPAN = END - START
# PORT tilts the projection glass 3.85 degrees around X. A world-Y
# cutoff at the two contacts leaves the top of the plate inside one
# medium and the bottom inside the other. Keep the active air clear of
# both surfaces, including the scatter deposit on the incident face.
GLASS_SLOPE = tan(radians(3.85))
GLASS_GAP = .00329
# Centre in beam space, half width and strength, top to bottom.
IMAGE_BANDS = ((.49,.315,.64),(.104,.22,-.53),(-.341,.31,1.61))

# World Y, offsets in X and Z from the projection axis, radius.
POCKETS = ((.82,-.052,-.027,.287),(1.71,.172,-.092,.428),(2.99,-.247,.105,.537))

class Field:
    """Small shader-building helpers. The same boundary lights the large grains."""
    def __init__(self,name):
        self.mat = bpy.data.materials.new('LIFE_EMIT_'+name)
        self.mat.use_nodes = True
        self.mat.cycles.emission_sampling = 'NONE'
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()
        self.out = self.node('OutputMaterial')
        self.geo = self.node('NewGeometry')
        self.rows = {}

    def node(self,name,label=None):
        n = self.tree.nodes.new('ShaderNode'+name)
        if label:
            n.name=n.label=label
        return n

    def plug(self,src,dst):
        if isinstance(src,bpy.types.NodeSocket):
            self.tree.links.new(src,dst)
        else:
            dst.default_value=src

    def val(self,name,v):
        s=self.node('Value',name).outputs[0]
        s.default_value=v
        return s

    def time(self,name,points):
        s=self.val(name,0.)
        for g,v in points:
            s.default_value=v
            s.keyframe_insert('default_value',frame=g)
        if len(points)==2:
            for k in self.tree.animation_data.action.fcurves[-1].keyframe_points:
                k.interpolation='LINEAR'
        return s

    def m(self,op,*args):
        n=self.node('Math')
        n.operation=op
        for i,v in enumerate(args): self.plug(v,n.inputs[i])
        return n.outputs[0]

    def vm(self,op,a,c):
        n=self.node('VectorMath')
        n.operation=op
        self.plug(a,n.inputs[0])
        self.plug(c,n.inputs[3 if op=='SCALE' else 1])
        return n.outputs[1 if op in ('DOT_PRODUCT','DISTANCE') else 0]

    def fade(self,s,a,c):
        n=self.node('MapRange')
        n.interpolation_type='SMOOTHSTEP'
        self.plug(s,n.inputs[0])
        n.inputs[1].default_value=a
        n.inputs[2].default_value=c
        return n.outputs[0]

    def add(self,a,c): return self.m('ADD',a,c)
    def mul(self,a,c): return self.m('MULTIPLY',a,c)
    def sub(self,a,c): return self.m('SUBTRACT',a,c)
    def sq(self,a): return self.mul(a,a)
    def mad(self,a,k,d): return self.m('MULTIPLY_ADD',a,k,d)
    def bell(self,a,centre,width):
        return self.fade(self.m('ABSOLUTE',self.sub(a,centre)),width,0.)

    def mix(self,weight,a,c):
        n=self.node('MixRGB')
        for i,v in enumerate((weight,a,c)): self.plug(v,n.inputs[i])
        return n.outputs[0]

    def finish(self,colour,power,volume):
        n=self.node('Emission')
        self.plug(colour,n.inputs['Color'])
        self.plug(power,n.inputs['Strength'])
        if volume:
            self.plug(n.outputs[0],self.out.inputs['Volume'])
        else:
            ad=self.node('AddShader')
            self.plug(self.node('BsdfTransparent').outputs[0],ad.inputs[0])
            self.plug(n.outputs[0],ad.inputs[1])
            self.plug(ad.outputs[0],self.out.inputs['Surface'])
        b.story(self.tree)
        self.tree.animation_data.action.name=self.mat.name+'_changeover'
        # Arrange nodes by graph depth for lighting edits.
        depths={}
        def place(nd,level):
            if depths.get(nd,-1)>=level: return
            depths[nd]=level
            for i in nd.inputs:
                if i.is_linked: place(i.links[0].from_node,level+1)
        place(self.out,0)
        for nd,d in depths.items():
            j=self.rows.get(d,0)
            nd.location=(-d*218,380*j)
            self.rows[d]=j+1
        return self.mat


def coordinates(q):
    """Analytic form of b.ray and b.beam_size at each shading position."""
    p=q.geo.outputs['Position']
    n=q.node('SeparateXYZ','World metres')
    q.plug(p,n.inputs[0])
    x,y,z=n.outputs
    d=q.sub(y,START)
    u=q.sub(x,q.mad(d,b.AXIS[0].x/b.AXIS[0].y,LENS_X))
    v=q.sub(z,q.mad(d,b.AXIS[0].z/b.AXIS[0].y,LENS_Z))
    w=q.mad(d,(b.SCREEN_W-b.PUPIL)*.5/SPAN,b.PUPIL*.5)
    h=q.mad(d,(b.SCREEN_H-b.PUPIL)*.5/SPAN,b.PUPIL*.5)
    u,v=q.m('DIVIDE',u,w),q.m('DIVIDE',v,h)
    # Interpolate the round pupil into the projected image field.
    disk=q.fade(q.add(q.sq(u),q.sq(v)),1.15,.37)
    field=q.mul(q.fade(q.m('ABSOLUTE',u),1.0,.74),q.mul(q.fade(v,-1.,-.819),q.fade(v,1.,.566)))
    shape=q.mad(q.fade(d,0.,.38),q.sub(field,disk),disk)
    mu=q.vm('DOT_PRODUCT',q.geo.outputs['Incoming'],tuple(b.AXIS[0]))
    # Narrow forward lobe on a weak symmetric phase function.
    # Dust near the source looks brighter when seen against the light.
    diffuse=q.mad(q.sq(mu),.09,.065)
    phase=q.mad(q.sq(q.sq(q.m('MAXIMUM',mu,0))),1.24,diffuse)
    return p,u,v,d,shape,phase


def smoke(q,p,t,d):
    # Two separate shear layers. In the thinner one the folds collect smoke
    # in narrow filaments. Changes in the broad field bend those filaments.
    def layer(name,flow,stretch,offset,slant,detail,dist,bend=None):
        co=q.vm('ADD',p,q.vm('SCALE',flow,t))
        tilt=q.vm('DOT_PRODUCT',co,slant)
        if bend is not None: tilt=q.mad(bend,.133,tilt)
        co=q.vm('ADD',co,q.vm('SCALE',(0.,0.,1.),tilt))
        co=q.vm('ADD',q.vm('MULTIPLY',co,stretch),offset)
        n=q.node('TexNoise',name)
        q.plug(co,n.inputs['Vector'])
        for k,val in [('Detail',detail),('Roughness',.54),('Distortion',dist),('Scale',1.)]:
            n.inputs[k].default_value=val
        return n.outputs[0]
    # The two speeds are relative to still air. Across a four-second
    # hold the upper current can overtake a fold by a hand's width.
    a=layer('First smoke curls',(-.033,.021,-.019),(1.43,1.28,5.8),(7,4,1),(.385,.114,0),3.,.37)
    c=layer('Stratified smoke',(.027,-.012,-.009),(1.86,1.19,12.4),(4,2,8),(.313,.178,0),2.,0.,a)
    curl=q.bell(q.mad(a,.28,c),.685,.068)
    mist=q.mad(q.sub(a,.5),3.87,.776)
    body=q.mad(curl,.91,mist)
    for i,(y,x,z,r) in enumerate(POCKETS):
        off=q.mul(q.m('SINE',q.mad(t,.62,i*1.87)),r*.46)
        centre=b.ray(0,y)+Vector((x,0,z))
        centre=q.vm('ADD',tuple(centre),q.vm('SCALE',(.45,.57,.66),off))
        pocket=q.fade(q.vm('DISTANCE',p,centre),r,.0)
        body=q.mul(body,q.mad(pocket,-.81,1.))
    # Smoke rolls in the port throat, and thins out above the seats.
    throat=q.mul(q.bell(d,b.WALL-START+.09,.36),q.mad(curl,.55,.17))
    qcontrast=q.val('Smoke contrast',SMOKE_CONTRAST)
    qcontrast=q.mul(qcontrast,q.mad(q.fade(d,1.67,4.45),.284,1.))
    thin=q.mad(qcontrast,q.sub(q.m('MAXIMUM',body,.11),1.),1.)
    return q.add(thin,throat),a,curl


# A packed angular map of the light transmitted by the print. Each tile
# is deliberately small and already defocused. Within the throw we see
# the overlapping rays from a 40 mm pupil.
TILES=12
PW,PH=96,56
FIRST=b.OFFSETS['S4']+1

def plate_index(g):
    if g<FIRST:
        if b.is_cue(g): g=b.CUE2+g-b.CUE1
        else: g=FIRST+(g-FIRST)%(b.CUE2-FIRST)
    return min(g,b.WHITE)-FIRST


def transmitted_light():
    """Preintegrate broad bands in angular space at build time. No
    dependency on PRINT assets or materials. The tracking light, posts,
    splice and leader use the timing of the invented positive.
    """
    import numpy as np
    u=np.linspace(-1,1,PW,dtype='f')[None,:]
    v=np.linspace(-1,1,PH,dtype='f')[:,None]
    atlas=np.zeros((PH*TILES,PW*TILES,4),dtype='f')
    atlas[:,:,3]=1.
    def bell(arg,width):
        k=np.clip(1-np.abs(arg)/width,0.,1.)
        return (3.-2.*k)*k*k
    for i in range(b.WHITE-FIRST+1):
        g=FIRST+i
        row,col=divmod(i,TILES)
        cell=atlas[PH*row:PH*(row+1),PW*col:PW*(col+1)]
        if g>=b.PICTURE_END:
            # Old amber base from g467 to g480, then clear gate.
            cell[:,:,0]=.25
            if b.END_FLASH+3<=g<b.WHITE:
                cell[:,:,1]=.79+.055*np.cos(13*u+.32*g)
                cell[:,:,0]+=.018*np.sin(19*u+.66*g)
                if g==b.WHITE-1:
                    cell[:,:,1]*=1-bell(v+.22*u+1.,.24)
            continue
        t=i/b.FPS
        source=2*(.18+.122*t+.021*sin(1.9*t))-1
        # Brief lift as the cement repair passes through.
        jump={-3:-.138,-2:.045,-1:-.019}.get(g-b.PICTURE_END,0.)
        sweep=.117*sin(g*.048)+.033*sin(g*.189)
        energy=.738
        warm=0.
        for j,(height,width,value) in enumerate(IMAGE_BANDS):
            centre=height+sweep*(.74,.22,-.89)[j]+jump
            ridge=bell(v-(.393,.621,.711)[j]*u-centre,width)
            energy=energy+value*ridge
            if j!=1:
                warm=warm+ridge*bell(u-source+(.02 if j==0 else .103),.805)
        # Bank light and the weaker folded reflection below it.
        band=bell(u-source,.49)*bell(v-.619-jump,.384)
        water=bell(u-source-.105*v+.124,.81)*bell(v+.27-jump,.99)
        ripples=1+.205*np.sin(22*v+3.1*u+g*.322+1.345*np.sin(9*v-g*.139))
        energy+=.92*band+.71*water*ripples
        warm+=.29*band+.18*water
        # The two sliding shadows arrive at different angles and speeds.
        for x,speed,tilt,width in ((.82,.0158,-.019,.225),(1.66,.01555,.012,.283)):
            energy*=1.-.595*bell(u-2*(x-i*speed)+1-tilt*v,width)
        cell[:,:,0]=np.clip(energy*.25,0.,1.)
        cell[:,:,1]=np.clip(warm*.84,0.,1.)
    im=bpy.data.images.new('LIFE_I_angular_transmission',width=PW*TILES,height=PH*TILES,alpha=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(atlas.ravel())
    im.update()
    im.pack()
    return im


def bands(q,u,v,plate):
    """One stepped exposure, shared between both volumes and the motes."""
    coords=q.node('CombineXYZ')
    # The halo extends beyond the rectangular throw. Hold the boundary
    # values there, so no other tile can leak colour into the reveal.
    u=q.m('MINIMUM',q.m('MAXIMUM',u,-1.),1.)
    v=q.m('MINIMUM',q.m('MAXIMUM',v,-1.),1.)
    q.plug(q.mad(u,(PW-1)/(2*PW*TILES),.5/TILES),coords.inputs[0])
    q.plug(q.mad(v,(PH-1)/(2*PH*TILES),.5/TILES),coords.inputs[1])
    offset=q.node('VectorMath','Positive in gate')
    offset.operation='ADD'
    q.plug(coords.outputs[0],offset.inputs[0])
    step=offset.inputs[1]
    for g in range(1,b.WHITE+1):
        row,col=divmod(plate_index(g),TILES)
        step.default_value=(col/TILES,row/TILES,0)
        step.keyframe_insert('default_value',frame=g)
    for fc in q.tree.animation_data.action.fcurves:
        if fc.data_path==step.path_from_id('default_value'):
            for k in fc.keyframe_points: k.interpolation='CONSTANT'
    tex=q.node('TexImage','Blurred light from positive')
    tex.image=plate
    tex.extension='EXTEND'
    q.plug(offset.outputs[0],tex.inputs['Vector'])
    channels=q.node('SeparateXYZ')
    q.plug(tex.outputs[0],channels.inputs[0])
    # Remove even the tiny quantisation step in clear white.
    picture=q.time('Film in aperture',[(1,1.),(b.WHITE-1,1.),(b.WHITE,0.)])
    level=q.mad(picture,q.mad(channels.outputs[0],4.,-1.),1.)
    return level,q.mul(picture,channels.outputs[1])


def glass_halo(q,p):
    # PORT owns dust on the glazing. A fraction of light scatters through
    # the reveal. Integrate a small hotspot and two much broader skirts.
    centre=b.ray(0,b.GLASS_Y+.026)+Vector((.009,0,-.014))
    dist=q.vm('DISTANCE',p,tuple(centre))
    # A smooth tail avoids a painted circle at the foot of the shaft.
    skirt=q.sq(q.fade(dist,.311,0.))
    pin=q.m('DIVIDE',16.5,q.sq(q.mad(q.sq(dist),735.,1.)))
    pin=q.mul(pin,q.fade(dist,.294,.151))
    lip=b.ray(0,b.WALL+.048)+Vector((.074,0.,-.032))
    spill=q.vm('DISTANCE',p,tuple(lip))
    value=q.add(pin,q.mad(skirt,.113,q.mul(.166,q.sq(q.fade(spill,.286,0.)))))
    return q.mul(q.val('Port halo gain',HALO_GAIN),value)


def muzzle_air(plate):
    """Only 34 cm of air in the booth. Use a small volume with a coarser
    relative step than the long wedge, and an updraught over the barrel.
    """
    q=Field('I_muzzle_air')
    p,u,v,d,shape,phase=coordinates(q)
    flux=q.val('Projection',1.)
    b.projected_level(flux,'default_value',1.,exponent=AIR_EXP)
    t=q.time('Seconds',[(i,i/b.FPS) for i in (-1,b.TOTAL+2)])
    n=q.node('TexNoise','Air lifting at the muzzle')
    co=q.vm('ADD',p,q.vm('SCALE',(.004,.007,-.018),t))
    q.plug(q.vm('MULTIPLY',co,(7.,13.,25.)),n.inputs['Vector'])
    for k,val in [('Detail',2.4),('Roughness',.54),('Scale',1.)]:
        n.inputs[k].default_value=val
    roll=n.outputs[0]
    # Rising rolls slide past one another. The wider curl lifts just
    # at the hot lens. The smaller returning fold is farther downstream.
    fold=q.mad(q.sub(roll,.5),2.88,v)
    lift=q.time('Barrel updraught',[(g,.189*sin(g*.047)+.072*sin(g*.136+1.73))
                                   for g in range(-6,b.TOTAL+9,6)])
    arch=q.mad(d,-.875,q.mad(lift,1.,.322))
    curl=q.bell(fold,arch,.39)
    swirl=q.mul(q.bell(d,.096,.147),curl)
    eddy=q.bell(q.mad(v,.76,q.mad(u,.391,roll)),q.mad(lift,-1.4,.255),.173)
    mix=q.mad(eddy,q.bell(d,.203,.119),q.mul(swirl,1.23))
    density=q.mad(roll,1.81,q.add(mix,-.102))
    image,amber=bands(q,u,v,plate)
    colour=q.mix(q.mul(.68,amber),(*AIR_RGB,1.),(1.,.732,.41,1.))
    gain=q.val('Booth air gain',BOOTH_GAIN)
    decay=q.m('DIVIDE',gain,q.sq(q.add(d,.13)))
    # The small bright pupil lights a little smoke at its own lip.
    # Air between that updraught and the pane is comparatively clean.
    clean=q.mad(q.fade(d,.064,.232),-.176,1.)
    density=q.mul(clean,q.m('MAXIMUM',density,.25))
    light=q.mul(q.mul(phase,decay),q.mul(flux,q.mul(image,q.mul(shape,density))))
    mat=q.finish(colour,light,True)
    mat.cycles.volume_step_rate=4.0
    return mat


def beam_shader(plate):
    q=Field('I_projected_air')
    p,u,v,d,shape,phase=coordinates(q)
    flux=q.val('Projection',1)
    b.projected_level(flux,'default_value',1.,exponent=AIR_EXP)
    t=q.time('Seconds',[(i,i/b.FPS) for i in (-1,b.TOTAL+2)])
    density,fold,filament=smoke(q,p,t,d)
    image,amber=bands(q,u,v,plate)
    # Aperture falloff and subtle radial variations from the optics persist
    # after clear-gate. These stay fixed, independent of image modulation.
    radial=q.mad(u,.63,v)
    lip=q.bell(radial,-.896,.183)
    rail=q.bell(q.mad(u,.58,v),-.379,.134)
    roll=q.bell(q.mad(u,.75,v),.52,.29)
    figure=q.mad(roll,-.23,q.mad(rail,.156,q.mad(lip,.39,q.mad(v,-.117,.96))))
    # Ray variation near the edge of the gate. All of the rays diverge
    # from the same pupil.
    edge=q.bell(q.mad(u,.69,v),-1.108,.082)
    figure=q.mad(edge,.27,figure)
    # Feather the lower margin as it passes through the folds. The
    # angular cut-off belongs to the projector and doesn't sway.
    low=q.fade(radial,-.63,-1.44)
    fall=q.mad(fold,1.38,q.mad(filament,.43,-.863))
    figure=q.mul(figure,q.mad(low,fall,1.))
    shade=q.bell(q.mad(u,.77,v),-.59,.132)
    figure=q.mul(figure,q.mad(shade,-.261,1.))
    # Slight unevenness in clear light. Fixed in angular space so the
    # optical pattern stays put while the smoke travels through it.
    streak=q.node('TexNoise','Uneven aperture')
    streak.noise_dimensions='1D'
    q.plug(radial,streak.inputs['W'])
    streak.inputs['Scale'].default_value=10.7
    streak.inputs['Detail'].default_value=1.
    field=q.mul(shape,q.mul(figure,q.mad(streak.outputs[0],.168,.916)))
    # Sliver of warmer light at the roof, backed by a wider violet
    # penumbra. The upper side of the field disappears into the wall.
    high=q.mul(q.fade(radial,.617,1.47),.47)
    colour=q.mix(high,(*AIR_RGB,1.),(.94,.604,.729,1))
    colour=q.mix(q.mul(q.bell(radial,1.352,.309),.23),colour,(1.,.531,.372,1.))
    colour=q.mix(q.mul(.48,amber),colour,(1.,.715,.34,1.))
    halo=q.mul(glass_halo(q,p),q.mad(q.fade(phase,.155,.39),.934,.066))
    gain=q.val('House air gain',HOUSE_GAIN)
    decay=q.m('DIVIDE',gain,q.sq(q.add(d,.13)))
    # Thin the light seen through the booth glass from behind, keeping
    # the denser forward lobe over the seats.
    mu=q.vm('DOT_PRODUCT',q.geo.outputs['Incoming'],tuple(b.AXIS[0]))
    back=q.mad(q.fade(mu,-.32,.31),.137,.863)
    forward=q.mul(q.fade(mu,.04,.29),q.fade(d,1.89,4.73))
    decay=q.mul(decay,q.mad(forward,.242,back))
    power=q.mul(q.mul(phase,decay),q.mul(flux,q.mad(q.mul(field,image),density,halo)))
    mat=q.finish(colour,power,True)
    mat.cycles.volume_step_rate=1.25
    return mat


def obj(col,name,me):
    ob=bpy.data.objects.new('LIFE_'+name,me)
    col.objects.link(ob)
    for attr in ('visible_diffuse','visible_glossy','visible_shadow','visible_volume_scatter'):
        setattr(ob,attr,False)
    return ob


def mesh(name,vs,fs,mat):
    me=bpy.data.meshes.new('LIFE_'+name)
    me.from_pydata(vs,[],fs)
    me.materials.append(mat)
    me.update()
    return me


def shaft(col,mat,label,y0,y1):
    # Ray visibility leaves the surfaces of the room to the set lights.
    # The two wedges are separated by the thickness of PORT's pane.
    vs=[]
    fs=[(0,1,2,3)]
    # Only the short section surrounding the port has room for its halo.
    sections=((y0,.003),(y1,.005)) if y1<b.GLASS_Y else (
        (y0,.279),(b.WALL+.08,.286),(b.WALL+.37,.01),(y1,.002))
    for j,(y,pad) in enumerate(sections):
        w,h=b.beam_size(y)
        x,_,z=b.ray(0,y)
        for a,c in ((-1,-1),(1,-1),(1,1),(-1,1)):
            dx,dz=a*(.50*w+pad),c*(.50*h+pad)
            # Match the tilted face of HEAD's lens at the start of the shaft.
            dy=-(b.AXIS[0].x*dx+b.AXIS[0].z*dz)/b.AXIS[0].y if y==START else 0.
            if abs(y-b.GLASS_Y)<.004:
                dy=GLASS_SLOPE*(z+dz-b.PORTS[0][2])
            vs.append((x+dx,y+dy,z+dz))
        if j:
            n=4*(j-1)
            for i in range(4):
                k=(i+1)%4
                fs.append((n+i,n+i+4,n+k+4,n+k))
    n=len(vs)-4
    fs.append((n,n+3,n+2,n+1))
    obj(col,label,mesh(label,vs,fs,mat))


def fleck_shader(plate):
    q=Field('I_glints')
    _,u,v,d,shape,phase=coordinates(q)
    flux=q.val('Projection',1)
    b.projected_level(flux,'default_value',1.,exponent=DUST_EXP)
    image,amber=bands(q,u,v,plate)
    ob=q.node('ObjectInfo')
    power=q.mul(q.mul(flux,shape),q.mul(q.val('Fleck gain',DUST_GAIN),ob.outputs['Alpha']))
    power=q.mul(power,q.mad(phase,.99,.26))
    # Thin grains reflect very differently as they tumble edge on.
    incidence=q.vm('DOT_PRODUCT',q.geo.outputs['Normal'],q.geo.outputs['Incoming'])
    # The diffuse part persists through a turn. The narrow highlight on
    # a flat flake comes and goes as it faces the source.
    sight=q.vm('DOT_PRODUCT',q.geo.outputs['Normal'],tuple(b.AXIS[0]))
    sheen=q.mad(q.sq(q.sq(sight)),.627,q.mad(q.sq(incidence),1.15,.204))
    power=q.mul(power,sheen)
    power=q.m('DIVIDE',power,q.mad(d,.46,.35))
    # Under backscatter most house dust is just grey. Forward scattering
    # picks out finer suspended grains, especially the translucent lint.
    mu=q.vm('DOT_PRODUCT',q.geo.outputs['Incoming'],tuple(b.AXIS[0]))
    forward=q.fade(mu,-.07,.54)
    silver=q.mad(q.fade(d,1.26,3.97),-.64,1.51)
    albedo=q.mad(ob.outputs['Alpha'],.413,.076)
    # Thin fibres are strongly directional. Use the same light field,
    # irrespective of which end of the throw is being photographed.
    scattering=q.mad(forward,silver,albedo)
    scattering=q.mad(q.fade(d,.465,.776),q.sub(scattering,1.),1.)
    power=q.mul(power,scattering)
    # Catch the moving reflection and lose it again in the post's shadow.
    power=q.mul(power,q.mad(image,.70,.30))
    colour=q.mix(q.mul(amber,.4),ob.outputs['Color'],(1.,.73,.42,1.))
    return q.finish(colour,power,False)


def granule(rng,i,mat):
    """Shared ragged chips, squashed carbon grains and longer fine flocks."""
    vs,fs=[],[]
    squash=(.30,.65,.94,.87,.42,.89)[i%6]
    radius=rng.uniform(.76,1.1)
    stretch=rng.uniform(.87,1.54)
    n=5+i%4
    for j in range(4):
        zz=(-.88,-.44,.33,.94)[j]
        ww=(.33,.95,1.,.27)[j]
        if i%3==0 and j==2: ww*=.69
        for k in range(n):
            a=2*pi*(k+rng.uniform(-.18,.18)+.34*j)/n
            r=ww*radius*rng.uniform(.76,1.22)
            vs.append((stretch*r*cos(a)+.14*zz,r*sin(a),squash*(zz+rng.uniform(-.16,.16))))
            if j:
                p=n*j+k
                t=n*j+(k+1)%n
                fs.extend(((p-n,t-n,t),(p-n,t,p)))
    fs.extend((tuple(reversed(range(n))),tuple(range(n*3,n*4))))
    data=mesh('Cinder_%02d'%i,vs,fs,mat)
    for face in data.polygons: face.use_smooth=True
    return data


def fibre(rng,i,mat,floss=False):
    """A tapered curl of cotton splitting into two strands at the tip."""
    vs,fs=[],[]
    curl=rng.uniform(2.05,4.63)
    bend=rng.uniform(.42,1.0)
    angle=rng.uniform(0,2*pi)
    split=i<=TUMBLERS or floss
    if floss:
        curl*=.76
        bend*=.81
    for strand in range(2 if split else 1):
        for j in range(23):
            t=j/22-.5
            a=t*curl
            thickness=.039 if floss else .062 if i<=TUMBLERS else .089
            r=thickness*(1-.91*abs(t*2)**1.66)
            if strand: r*=.262
            fray=strand*max(0,t+.24)**2
            # Worn yarn, pinched and thick in different places.
            r*=1+.24*sin(5*a+angle)+.108*sin(13*a-.73*angle)
            knot=.043*sin(4.24*a+.7*angle)+.014*sin(a*9+angle)
            for k in range(6):
                theta=k*pi/3
                side=r*cos(theta)+.09*sin(2*a+angle)+fray*.45+knot
                vs.append((sin(a)*(1+side),cos(a)*(bend+side)-.64*bend,
                           1.28*t+.186*sin(a*2.78+angle)+r*sin(theta)-fray+.57*knot))
                if j:
                    p=len(vs)-1
                    n=p-5 if k==5 else p+1
                    fs.append((p-6,n-6,n,p))
    data=mesh('Lint_%02d'%i,vs,fs,mat)
    for face in data.polygons: face.use_smooth=True
    return data


def drift(ob,rng,pos,lint,turn,booth,bright):
    """A continuous 30-second draught. Bake the paths, with extra handles.
    Near the aperture air wells up, then rolls across into the settling layer.
    The Y component is bounded even at the extrema of both sinusoids.
    """
    x,y,z=pos
    a,c,h=(rng.uniform(-pi,pi) for _ in range(3))
    rate=rng.uniform(.44,1.22)
    roll=rng.uniform(.32,.65)
    speed=rng.uniform(.65,1.69) * (-1 if rng.random()>.5 else 1)
    amp=rng.uniform(.016,.035) if booth else rng.uniform(.041,.088) if y<.95 else rng.uniform(.069,.173)
    if lint: amp*=1.26
    if bright: amp*=.72
    rising=y<.93 or (y<2.12 and rng.random()<.22)
    tide=b.OFFSETS['S6']+rng.uniform(24,89)
    stride=9 if lint else 15
    for g in range(-stride,b.TOTAL+stride*2,stride):
        t=(g-tide)/b.FPS
        w=rate*t
        # Common low frequency component, independent small eddies.
        dx=amp*(.51*sin(w+a)+.124*sin(1.86*w+c)+.19*sin(.042*g-y))
        dy=amp*(.44*cos(.75*w+c)+.13*cos(1.62*w+h))
        zz=(.84 if rising else -.74)*sin(t*roll)
        dz=amp*(zz+.24*cos(.82*w+h)+.073*sin(1.6*w+a))
        ob.location=(x+dx,y+dy,z+dz)
        ob.keyframe_insert('location',frame=g)
        if turn:
            ob.rotation_euler=(speed*t+h,.77*speed*t+a+cos(w+c),.63*sin(1.5*w)+speed*t+c)
            ob.keyframe_insert('rotation_euler',frame=g)
    ob.animation_data.action.name=ob.name+'_drift'
    b.story(ob)


def placement(rng,i,booth,lint,bright):
    if booth: y=rng.uniform(START+.037,b.GLASS_Y-.039)
    elif bright: y=GLINT_DEPTHS[i]
    elif lint: y=LINT_DEPTHS[-i-1]
    else:
        k=rng.random()
        if k<.22: y=rng.uniform(b.WALL+.03,1.35)
        elif k<.735: y=rng.uniform(1.,3.48)
        elif k<.926: y=rng.uniform(3.12,5.86)
        else: y=rng.uniform(5.75,16.3)
    width,height=b.beam_size(y)
    x,_,z=b.ray(0,y)
    spread=.245 if bright or lint else .506
    u=rng.uniform(-spread,spread)
    v=rng.uniform(-spread,spread)
    return x+width*u,y,z+height*v


def dust(col,plate):
    rng=random.Random(SEED)
    mat=fleck_shader(plate)
    grains=[granule(rng,i,mat) for i in range(GRAIN_VARIANTS)]
    for i in range(-LINT_COUNT,HOUSE_COUNT+BOOTH_COUNT):
        lint=i<0
        booth=i>=HOUSE_COUNT
        bright=0<=i<HIGH_GLINTS
        # A per-grain seed keeps nearby paths fixed when editing one fleck.
        rng=random.Random(SEED+101*(i+100))
        position=placement(rng,i,booth,lint,bright)
        if lint:
            data=fibre(rng,-i,mat)
            size=rng.uniform(.0045,.0069) if i>=-TUMBLERS else rng.uniform(.0021,.0038)
            name='Fibre'
        else:
            data=rng.choice(grains)
            size=rng.uniform(.00112,.00152) if bright else .00032+.00078*rng.random()**1.32
            if booth: size*=.725
            name='Muzzle' if booth else 'House'
        if lint and -i in (7,8,9): size*=1.41
        if bright and i in (1,3,5): size*=1.17
        # The nearest large flake has more than twice the apparent area
        # of its neighbours. Preserve a glint without a white disc.
        if bright and i==6: size*=.856
        ob=obj(col,'I_%s_%03d'%(name,abs(i)),data)
        ob.scale=(size,size*rng.uniform(.65,1),size*rng.uniform(.59,1.43))
        ob.rotation_euler=(rng.uniform(-pi,pi),rng.uniform(-pi,pi),rng.uniform(-pi,pi))
        glint=(.79 if i==6 else 1.) if bright else rng.uniform(.33,.62) if lint else .09+.68*rng.random()**1.43
        if booth:
            shift,gain=BOOTH_VARIATION.get(i-HOUSE_COUNT,(0.,1.))
            position=position[0],position[1],position[2]+shift
            glint*=.64*gain
        # A small clump by the lower margin. The duller fragments carry
        # less light than the broad central flake.
        if i in (94,112,338):
            glint*={94:.43,112:.72,338:.27}[i]
        if lint and -i<=TUMBLERS:
            glint*=.563
        ob.color=(rng.uniform(.69,1.),rng.uniform(.78,.94),rng.uniform(.76,1.),glint)
        drift(ob,rng,position,lint,lint or bright or i%4==2,booth,bright)
    suspended(col,grains,mat)


# Three long frayed strands in separate draughts, one very short one
# carried up by the objective. Depth, fractions of half-field, scale,
# reflectance, frame through brightest air, fall distance, turn rate.
STRANDS=(
    (2.178,.49,.29,.0071,.49,627,.23,-.762),
    (3.728,-.285,-.037,.0085,.278,670,.365,1.197),
    (4.786,.247,.047,.0082,.337,706,.394,-1.291),
    (-.154,.037,-.143,.0018,.39,191,-.067,.855),
)

def suspended(col,grains,mat):
    # Secondary flocks tend to arrive together. A small cross current
    # acts on a whole flock. Larger individual pieces settle faster and
    # roll as they fall. Positions never wrap or respawn.
    for i in range(-len(STRANDS),WAKE_COUNT+BOOTH_FINELINT):
        rng=random.Random(56129+477*i)
        rr=rng.uniform
        thread=i<0
        if thread:
            y,u,v,size,glint,through,fall,spin=STRANDS[-i-1]
            data=fibre(rng,10-i,mat,True)
            name='I_Floss_%02d'%(-i)
            amp=.092 if y>0 else .011
        else:
            data=rng.choice(grains)
            if i<WAKE_COUNT:
                # Rising at the reveal, then almost suspended above the
                # stalls, with a second current meeting them from above.
                if i<37:
                    y=rr(.59,1.94)
                    u,v=rr(-.84,.65),rr(-.87,.43)
                    fall=rr(-.153,-.066)
                    amp=rr(.022,.074)
                elif i<101:
                    y=rr(1.8,4.51)
                    u,v=rr(-.41,.80),rr(-.20,.73)
                    fall=rr(.089,.221)
                    amp=rr(.053,.11)
                else:
                    y=rr(3.30,5.38)
                    u,v=rr(-.93,.78),rr(-.77,.82)
                    fall=rr(.076,.255)
                    amp=rr(.049,.156)
                size=rr(.00046,.00115)
                glint=.048+.356*rng.random()**1.48
                # Slightly bend the falling front, as the felted pieces
                # spiral across the thinner flakes. Keep gaps between them.
                u+=.079*sin(y*5+size*9500)
                v+=.125*cos(3.8*y+1.356*i)
                through=rr(590,728)
                if i>100: glint*=.72
                name='I_Draught_%03d'%i
            else:
                y=rr(START+.053,b.GLASS_Y-.06)
                u,v=rr(-.86,.88),rr(-.86,.56)
                fall=rr(-.054,-.014)
                amp=rr(.004,.013)
                through=rr(152,279)
                size=rr(.00023,.000398)
                glint=rr(.127,.38)
                name='I_Warm_air_%02d'%(i-WAKE_COUNT)
            spin=rr(-1.37,1.49)
        w,h=b.beam_size(y)
        centre=b.ray(0,y)+Vector((.5*u*w,0,.5*v*h))
        ob=obj(col,name,data)
        ob.color=(rr(.792,1.),rr(.745,.941),rr(.621,.907),glint)
        ob.scale=(size,size*rr(.61,1.1),size*rr(.55,1.16))
        a,c,r=rr(-pi,pi),rr(-pi,pi),rr(.56,1.29)
        # No per-frame computation. These are native drift and roll
        # curves with smooth handles through all six shot boundaries.
        stride=7 if thread else 18
        for g in range(-stride,b.TOTAL+2*stride,stride):
            t=(g-through)/b.FPS
            eddy=(g/b.FPS)*.91-1.41*y
            dx=amp*(.38*sin(eddy)+.49*cos(t*r+a)+.17*cos(t*.44+c))
            dy=amp*(.49*sin(.77*t+c)+.28*cos(.267*t+a))
            dz=amp*(.18*sin(eddy+.7)+.23*sin(t*r+c))-.82*fall*tanh(t*.323)
            ob.location=centre+Vector((dx,dy,dz))
            ob.keyframe_insert('location',frame=g)
            turn=spin*t+.35*sin(1.455*t+c)
            ob.rotation_euler=(turn+a,.63*turn+.54*cos(t*r+c),c+.41*turn+.32*sin(eddy))
            ob.keyframe_insert('rotation_euler',frame=g)
        ob.animation_data.action.name=ob.name+'_eddy'
        b.story(ob)


def build():
    col=bpy.data.collections.new('LIFE')
    bpy.context.scene.collection.children.link(col)
    plate=transmitted_light()
    shaft(col,muzzle_air(plate),'I_Lens_to_glass',START,b.GLASS_Y-GLASS_GAP)
    shaft(col,beam_shader(plate),'I_Glass_to_screen',b.GLASS_Y+GLASS_GAP,END-.001)
    dust(col,plate)
