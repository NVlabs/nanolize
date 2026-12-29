"""G – KEEL. The horizon slips along the polished flanks of the prototype.

Work in the developed belly coordinates of shared._belly. x is metres from
the white nose, q is transverse distance from bottom dead centre (+ port).
The supplied Monocoque, including its probe seat, is the sole receiver of
the two strips. Tune COOL and WARM by station. The energy controls stay on
G_LAMP_Cool and G_LAMP_Warm. The dry enamel itself is base.skin_material('KEEL').
The three-channel field compiled in lacquer() is packed into the blend.
"""
import math
from math import sin, cos, tau, pi
import bpy
import bmesh
from mathutils import Vector
import numpy as np
import base
import shared

SEED = 376113
RADIUS = base.TUBE / 2
HATCHES = ( # x, q, length, width, breadth of dark surround
    (12.04, -.27, 1.29, 1.34, .102),
    (26.56, -.16, 1.12, 1.39, .091),
    (46.33,  .00, 1.03,  .92, .053))
BAYS = ((35.45, -.514, 2.49, .894), (35.45, .514, 2.49, .894))
# Reconstructed shut fairing for the single prototype skid. The supplied
# pivot is at 51.55. Fit the seal between the 51.0 and 53.27 m frames.
# q spans about 0.51 m on the taper at this station.
SKID = (52.18,0.,1.99,1.10,.167)
PLATES = (20.59, 24.31, 30.04, 39.42, 42.49)
VENTS = 6
SIDES = (-1, 1)
JOINTS = (8.02,10.97,12.375,15.58,18.78,22.,25.19,28.39,31.58,
          34.79,37.98,41.18,44.38,46.51,48.62,51.,53.27)
# (frame, X offset) from base.STRIPS at trim. The cool light is to starboard.
# Both strips stay parallel to the horizon through the shot.
COOL = ((-24,26.7),(1,23.7),(29,14.7),(51,3.9),(72,-5.6),
        (85,-10.4),(113,-18.05),(156,-25.25),(194,-31.45),(216,-34.2))
WARM = ((-24,13.),(1,11.),(60,7.),(97,-1.),(141,-15.5),
        (173,-30.),(216,-39.))
# Area UV, luminance transmission. Feather both ends of each band.
# Bright part of the southern band flanked by weaker, longer returns.
# The projected centre crosses x=53, 49, 33 and 26.6 near f1, 29, 85, 113.
BLUE_PROFILE = ((0,.015),(.22,.060),(.387,.207),(.476,.688),(.515,1.78),
                (.536,2.59),(.559,1.36),(.605,.426),(.75,.138),(1.,.015))
DUST_PROFILE = ((0,.012),(.28,.064),(.46,.259),(.55,.263),(.72,.057),(1.,.005))
# Keep the 36 x 2 m bright band on its original axis. Continue the same
# reflector down into the much dimmer light from the sunlit dust below
# the rim. Only this oblique return gets under the inboard engine pair.
# Heights here are metres in the plane of the light, relative to its centre.
SCATTER_DEPTH = 14.
SOUTH_ELEVATION = (
    (-15.,(0.,0.,0.)),(-13.5,(.224,.256,.238)),(-11.9,(.149,.183,.188)),
    (-9.,(.020,.024,.030)),(-5.4,(.006,.008,.013)),(-2.6,(.010,.014,.019)),
    (-1.35,(.051,.046,.042)),(-.94,(.32,.28,.19)),(-.27,(1.,.93,.81)),
    (.14,(.91,1.,1.)),(.62,(.31,.57,.85)),(1.,(.014,.071,.16)))
# Resolution of the numeric service map, ~13 mm per sample. The selected
# S1 lens sees about two of these samples per pixel on the centreline.
MAP_W, MAP_H, WRAP = 4096, 384, 4.8
UV_NAME = 'KEEL_Developed'
PRESSED_SLOPE = .183
HEIGHT_UNIT = .046
COLLAR_STEPS = 48
COLLAR_CLOCK_DEG = 230.15
FERRULE_FLAT_DEG = 22.5
STEM_FLAT_DEG = 230.51
JOINT_HEADS_PER_SIDE = 8
SHOULDER_BREAKS = ((22.,.41,.146),(25.19,.85,.158),(28.39,.63,.086),(31.58,.68,.19))
FRAME_PITCH = .533

# All dimensions below the width of the photo's ink lines are reconstructions.
# Limit detail to what can interrupt a bright edge or a pale patch in S1.
DISCS = (21.87,22.92,28.84,29.42,32.76,38.51,40.64,43.78)
NOSE_BAYS = ((13.844,17.55),(17.55,18.87))
LATCH_CENTRES = (-.117,.117)
FASTENER_COUNT = (18,18,14)
HINGES = (-.83,-.285,.37,.98)
PICKUPS = ((2.042,1.55,.115,.209),(4.38,.128,.131,.083))
BRIGHT_CAPS = ((2,-1),(5,1),(7,-1))


def part(name):
    return bpy.data.objects[base.JET+'.'+name]


def underside(x,q,d=.0):
    w,k,t=shared._hermite(shared._BODY,x)
    a=q/RADIUS
    return (x, -(w+d)*sin(a), (t+k)*.5-((t-k)*.5+d)*cos(a))


def finish(name,key,col=None,rough=None,coat=None):
    m=shared.finish(key, 'KEEL_'+name)
    p=m.node_tree.nodes['Principled BSDF']
    if col:
        m.diffuse_color=shared._linear(col)
        p.inputs['Base Color'].default_value=m.diffuse_color
    if rough is not None:
        r=p.inputs['Roughness']
        if r.is_linked:
            remap=r.links[0].from_node
            remap.inputs['To Min'].default_value=rough-.054
            remap.inputs['To Max'].default_value=rough+.054
        else:
            r.default_value=rough
    if coat is not None:
        p.inputs['Coat Roughness'].default_value=coat
    return m


def strip(name,src,motion,profile,tint):
    """Shape the two existing physical sources. Keep energy editable for look."""
    ob=bpy.data.objects['G_LAMP_'+name]
    light=ob.data
    if name=='Cool':
        # Move the AREA origin by half the added depth along its own
        # short axis. The horizon still tracks STRIPS in world space.
        down=ob.rotation_euler.to_matrix() @ Vector((0.,-SCATTER_DEPTH*.5,0.))
        src=base.offset(src,base.R.transposed() @ down)
        light.size_y=base.STRIPS[0][3]+SCATTER_DEPTH
    # Replace just the location keys on the supplied world-space AREA.
    if ob.animation_data and ob.animation_data.action:
        curves=ob.animation_data.action.fcurves
        for fc in list(curves):
            if fc.data_path=='location':
                curves.remove(fc)
    for f,dx in motion:
        ob.location=base.world(base.offset(src,(dx,0,0)))
        ob.keyframe_insert('location',frame=f)
    if name=='Warm':
        ob.animation_data.action.name='KEEL_Northern horizon'
    light.use_nodes=True
    t=light.node_tree
    tex=t.nodes.new('ShaderNodeTexCoord')
    tex.location=(-1100,100)
    sep=t.nodes.new('ShaderNodeSeparateXYZ')
    sep.location=(-875,100)
    t.links.new(tex.outputs['UV'],sep.inputs[0])
    ramp=t.nodes.new('ShaderNodeValToRGB')
    ramp.label='Falloff along the horizon'
    ramp.location=(-640,100)
    ramp.color_ramp.interpolation='B_SPLINE'
    stops=[]
    for u,v in profile:
        # Pearl-white through the middle of the southern horizon. Blue
        # scatter towards the ends, where the falloff is longest.
        rgb=tint
        if name=='Cool':
            core=math.exp(-((u-.54)/.085)**2)
            rgb=(tint[0]+.62*core,tint[1]+.19*core,tint[2])
        stops.append((u,tuple(v*c for c in rgb)))
    # B-spline ramps clip each channel at 1. Interpolate normalised RGB
    # and restore the range after the ramp. Lamp power stays on the light.
    peak=max(1,math.ceil(max(max(rgb) for _,rgb in stops)))
    es=ramp.color_ramp.elements
    for i,(u,rgb) in enumerate(stops):
        e=es[i] if i<2 else es.new(u)
        e.position=u
        e.color=(*(c/peak for c in rgb),1.)
    t.links.new(sep.outputs[0],ramp.inputs[0])
    emission=t.nodes['Emission']
    colour=ramp.outputs[0]
    if name=='Cool':
        levels=t.nodes.new('ShaderNodeValToRGB')
        levels.label='Scattered light under the rim'
        levels.location=(-640,-230)
        levels.color_ramp.interpolation='EASE'
        t.links.new(sep.outputs[1],levels.inputs[0])
        ys=levels.color_ramp.elements
        height=base.STRIPS[0][3]
        for i,(y,rgb) in enumerate(SOUTH_ELEVATION):
            pos=1.-(.5*height-y)/light.size_y
            e=ys[i] if i<2 else ys.new(pos)
            e.position=pos
            e.color=(*rgb,1.)
        mix=t.nodes.new('ShaderNodeMixRGB')
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=1.
        mix.location=(-310,10)
        t.links.new(colour,mix.inputs[1])
        t.links.new(levels.outputs[0],mix.inputs[2])
        colour=mix.outputs[0]
        # Normalisation is over the entire AREA including the falloff.
        peak*=light.size_y/height
    t.links.new(colour,emission.inputs['Color'])
    emission.inputs['Strength'].default_value=peak


def reflections():
    strip('Cool',base.STRIPS[0][0],COOL,BLUE_PROFILE,(1.14,1.04,1.))
    strip('Warm',base.STRIPS[1][0],WARM,DUST_PROFILE,(1.,1.,1.09))


def stem_polish():
    """One narrow plane on the stem reflects the actual northern horizon.
    Set its clocking in the yz section of the aircraft. The stem remains
    outside the light-link collection and retains both original end radii."""
    stem=part('Probe.001').data
    count=len(stem.vertices)//2
    # Clock the existing 24-sided rod, retaining the vanes and shoulders.
    # Shared.rod uses local -X for starboard and local Y up on this piece.
    k=round((180.-STEM_FLAT_DEG)*count/360.-.5)%count
    normal=math.radians(180.-STEM_FLAT_DEG)
    phase=normal-tau*(k+.5)/count
    # The small machining flat takes about one millimetre off the radius.
    for j,v in enumerate(stem.vertices):
        r=math.hypot(v.co.x,v.co.y)
        theta=phase+tau*(j%count)/count
        if j%count in (k,k+1):
            r*=cos(3*pi/count)/cos(theta-normal)
        v.co.x,v.co.y=r*cos(theta),r*sin(theta)
    stem.materials.append(finish('Burnished stem','alloy','#A9ACAB',.109))
    for j in (k-1,k,k+1):
        stem.polygons[j].material_index=len(stem.materials)-1
        stem.polygons[j].use_smooth=False
    stem.update()


def probe_seat(mesh):
    """Turned ferrule with wrench flats, integral with the linked nose.
    The four shared probe segments, vanes and one-metre point stay in place.
    The visible flat is clocked for the northern return near bar 52 beat 3.
    """
    for i,suffix in enumerate(('', '.001', '.002', '.003')):
        m=finish('Pitot'+str(i),'alloy' if i%2 else 'steel',
                 '#AFB7BD' if i%2 else '#807C78',(.243,.18,.26,.182)[i])
        part('Probe'+suffix).data.materials[0]=m
    stem_polish()
    # Tapered nose of the ferrule follows the stem. The witness flat
    # leading into the hexagon keeps a trace of warmth on the shaft itself.
    # Run the ferrule out to the root of the vanes. At 250 mm the shank
    # covers about a pixel. Keep a continuous highlight through the join
    # to the wrench flats, then a hair of darker metal before the point.
    profile=((-.555,.01176),(-.549,.01294),(-.544,.01397),(-.531,.01414),
             (-.391,.01557),(-.281,.01660),(-.215,.01733),(-.207,.01760),(-.201,.0183),(-.192,.0192),
             (-.076,.0192),(-.071,.0186),(-.067,.0208),(-.064,.0233),
             (-.049,.0234),(-.035,.028),(.011,.032),(.021,.030),(.068,.023))
    idx=len(mesh.materials)
    mesh.materials.append(finish('Ferrule','alloy','#A8AAA7',.155))
    mesh.materials.append(finish('Wrench','steel','#776E66',.27))
    mesh.materials.append(finish('Flat','alloy','#B3AEA9',.163))
    mesh.materials.append(finish('Turned shank','alloy','#B7B9B9',.146))
    mesh.materials.append(finish('Polished land','alloy','#C3C2BD',.157))
    bm=bmesh.new()
    bm.from_mesh(mesh)
    ring=[]
    n=COLLAR_STEPS
    for j,(x,r) in enumerate(profile):
        pts=[]
        for i in range(n):
            angle=tau*i/n
            dr=1.
            if -.544<=x<=-.215:
                dr=min(1.,cos(math.radians(FERRULE_FLAT_DEG))/max(.1,cos(angle)))
            if x in (-.192,-.076):
                # The flats run out in small chamfers.
                dr=1/cos((angle+pi/6)%(pi/3)-pi/6)
                dr=min(dr,1.127)
            a=math.radians(COLLAR_CLOCK_DEG)+angle
            pts.append(bm.verts.new((x,r*dr*cos(a),-.911+r*dr*sin(a))))
        if ring:
            for i in range(n):
                k=(i+1)%n
                poly=bm.faces.new((ring[i],ring[k],pts[k],pts[i]))
                if -.531<=x<=-.215:
                    poly.material_index=idx+(4 if x<=-.391 else 3)
                    poly.smooth=cos(tau*(i+.5)/n)<cos(math.radians(FERRULE_FLAT_DEG))
                else:
                    poly.material_index=idx+(2 if x==-.076 else int(x in (-.071,-.067,-.049)))
                    poly.smooth=x not in (-.192,-.076,-.071)
        ring=pts
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def fittings():
    """Local finishes on the shared shut doors, seams and vent slot curves."""
    seals=part('Keel.gasket').data
    seals.materials[0]=finish('Rebated','gasket','#9D8D85',.515)
    seals.materials.append(finish('New seal','gasket','#B5AEAB',.368))
    seals.materials.append(finish('Stair seal','gasket','#A7A09A',.477))
    for face in seals.polygons:
        face.material_index=0 if face.center.x<20 else 1 if face.center.x<36 else 2
    part('Keel.steel').data.materials[0]=finish('Keeper','steel','#939088',.294)
    part('Keel.steel').data.materials[0].node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.42
    part('Keel.seam').data.materials[0]=finish('Filler','seam','#A7A59D',.38)
    part('Nose.joint').data.materials[0]=finish('Break','steel','#767272',.231)
    m=finish('Slots','steel','#454749',.43)
    for i in range(VENTS*len(SIDES)):
        part('Keel.slot'+('.%03d'%i if i else '')).data.materials[0]=m
    # Original transverse spans are chords. Follow the curvature so the
    # white enamel does not bury the forward and aft ends of each door.
    door=finish('Wheel seals','seam','#686764',.4)
    for i in range(len(NOSE_BAYS)*len(SIDES)):
        ob=part('NoseDoor'+('.%03d'%i if i else ''))
        ob.data.materials[0]=door
        sp=ob.data.splines[0]
        v=[p.co[:3] for p in sp.points]
        pts=[]
        for j,(x,y,z) in enumerate(v):
            u,b,c=v[(j+1)%len(v)]
            a=-math.asin(y/(shared._hermite(shared._BODY,x)[0]+.003))
            d=-math.asin(b/(shared._hermite(shared._BODY,u)[0]+.003))
            count=max(1,math.ceil(math.hypot(x-u,(a-d)*RADIUS)/.045))
            for k in range(count):
                pts.append(underside(x+(u-x)*k/count,(a+(d-a)*k/count)*RADIUS,.0024))
        sp.points.add(len(pts)-len(v))
        for p,co in zip(sp.points,pts):
            p.co=(*co,1.)
            p.radius=1.


def ease(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3.-2.*t)


def mottling(rng,shape,h,w):
    """Smooth irregularities in developed coordinates, at a physical pitch."""
    cols=rng.normal(0.,1.,size=(h,w)).astype('f')
    ax,ay=shape[1],shape[0]
    def ids(n,p):
        c=np.linspace(0,p-1.0001,n,dtype='f')
        lo=np.floor(c).astype('i')
        t=ease(0,1,c-lo).astype('f')
        return lo,t
    u,s=ids(ax,w)
    v,t=ids(ay,h)
    rows=cols[:,u]*(1-s)+cols[:,u+1]*s
    return rows[v]*(1-t[:,None])+rows[v+1]*t[:,None]


class PaintMap:
    """Density, gloss loss and height in metres on the existing enamel.
    All operations below are local and use dimensions from the supplied parts.
    """
    def __init__(self):
        self.x=base.LENGTH*(np.arange(MAP_W,dtype='f')[None,:]+.5)/MAP_W
        self.q=WRAP*((np.arange(MAP_H,dtype='f')[:,None]+.5)/MAP_H-.5)
        rng=np.random.default_rng(SEED)
        size=(MAP_H,MAP_W)
        self.cloud=mottling(rng,size,14,28)
        self.grain=mottling(rng,size,59,620)
        fine=mottling(rng,size,175,331)
        self.paint=.847+.021*self.cloud+.007*self.grain+.012*fine
        self.rough=.39+.049*self.cloud+.022*self.grain+.028*fine
        self.height=.00013*self.cloud+.000032*self.grain
        self.areas=np.ones(size,dtype='f')

    def bounds(self,x,q,w,h):
        return (slice(max(0,int((.5+(q-.5*h)/WRAP)*MAP_H)),
                      min(MAP_H,math.ceil((.5+(q+.5*h)/WRAP)*MAP_H))),
                slice(max(0,int((x-.5*w)*MAP_W/base.LENGTH)),
                      min(MAP_W,math.ceil((x+.5*w)*MAP_W/base.LENGTH))))

    def panel(self,x,q,w,h,r,dull,paint,margin=0.,wipe=0.):
        # Radius measured at the outside edge. Pressure settles over a
        # short distance, while the polish trail ends well beyond the seal.
        s=self.bounds(x,q,w+.55,h+.55)
        u,v=self.x[:,s[1]]-x,self.q[s[0]]-q
        a,c=np.abs(u)-.5*w+r,np.abs(v)-.5*h+r
        d=np.hypot(np.maximum(a,0),np.maximum(c,0))+np.minimum(np.maximum(a,c),0)-r
        lid=ease(.005,-.007,d+margin)
        self.paint[s]+=paint*lid
        self.rough[s]+=dull*lid
        self.height[s]+=.0007*ease(.028,-.034,d+margin)
        self.areas[s]*=1.-lid
        self.paint[s]-=.116*np.exp(-((d-.003)/.022)**2)
        if wipe:
            # A cloth clears the dust ahead of the return lip, then skips.
            bias=.54+.24*np.sin(4.15*u-1.7*v+wipe)+.22*self.grain[s]
            path=np.exp(-((d-.053+.015*self.cloud[s])/.079)**2)*bias
            self.rough[s]-=.38*path
            self.paint[s]+=.123*path
            path2=np.exp(-((d-.139+.013*self.grain[s]+.019*self.cloud[s])/.042)**2)*bias
            self.rough[s]+=.233*path2
            self.paint[s]-=.167*path2
            # Finger shadows around the release, blended into the worked enamel.
            swipe=np.hypot((u+.073)/.321,(v-.022)/.243)
            pressure=ease(1.65,.3,swipe)*(.91+.2*self.grain[s])
            self.paint[s]-=.209*pressure
            self.rough[s]+=.296*pressure

    def flow(self,x,q,length,width,dirt,dull,drift=0.):
        # A feathered streak carried aft. Dirt gathers in the throat and
        # splits as the local flow fans out behind the fitting.
        s=self.bounds(x+.49*length,q,length*1.1,width*6+abs(drift)*2)
        u=(self.x[:,s[1]]-x)/length
        v=(self.q[s[0]]-q-u*drift)/width
        v+=.13*self.cloud[s]+.081*self.grain[s]
        tail=ease(-.015,.032,u)*ease(1.,.0,u)
        t=v/(.34+.72*u)
        wake=tail*(np.exp(-t*t)+.48*np.exp(-((t-.75)/.29)**2))
        wake*=np.clip(.91+.14*self.grain[s],.4,1.3)
        self.paint[s]-=dirt*wake
        self.rough[s]+=dull*wake

    def write(self):
        values=np.ones((MAP_H,MAP_W,4),dtype='f')
        fall=ease(WRAP*.495,WRAP*.425,np.abs(self.q))*ease(.2,2.1,self.x)*ease(base.LENGTH,55.,self.x)
        values[:,:,0]=.85+(self.paint-.85)*fall
        values[:,:,1]=.39+(self.rough-.39)*fall
        values[:,:,2]=.425+(self.height/HEIGHT_UNIT)*fall
        im=bpy.data.images.new('KEEL_Closure service',width=MAP_W,height=MAP_H,alpha=False,float_buffer=True)
        im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set(np.clip(values,0,1).ravel())
        im.update()
        im.pack()
        return im


def service(a):
    for i,(x,q,w,h,t) in enumerate(HATCHES):
        a.panel(x,q,w,h,.193,(.23,-.245,.122)[i],(-.090,.118,-.062)[i],t,(.2,2.9,0.)[i])
        for s in SIDES:
            a.panel(x,q+s*.117,.245,.109,.04,.18,-.18)
    for i,(x,q,w,h) in enumerate(BAYS):
        a.panel(x,q,w,h,.101,(.238,-.135)[i],(-.157,.013)[i])
    for s in SIDES:
        for i,x in enumerate(PLATES):
            a.panel(x,s*.362,.432,.301,.064,.04+.214*sin(i*7.12+s),(-.044 if s<0 else .008)+.106*cos(i*4.3-s))
        for x,X in NOSE_BAYS:
            a.panel((x+X)/2,s*.164*RADIUS,X-x,.325*RADIUS,.045,
                    -.16 if s<0 and x>16 else .094,
                    (.032 if s<0 else -.153) if x>16 else (-.119 if s<0 else -.046))
        for i,x in enumerate(DISCS):
            clean=(i,s) in BRIGHT_CAPS
            a.panel(x,s*(.704 if x>23 else .329),.136,.119,.055,
                    -.128 if clean else .124,-.04 if clean else -.21)
    # A scuffed arc just inside each of the two larger seals, where the
    # heel of a hand rests to lift the handles. Short strokes differ on
    # the repainted door and the older lacquer under the forward fuselage.
    for i,(x,q,w,h,t) in enumerate(HATCHES[:2]):
        s=a.bounds(x,q,w+.62,h+.72)
        u=a.x[:,s[1]]-x
        v=a.q[s[0]]-q
        arc=v-(.29 if i else -.24)+(.89 if i else -.56)*(u-.052)**2
        wipe=np.exp(-(arc/.081)**2-((u+.084)/.364)**4)
        a.rough[s]-=.35*wipe
        a.paint[s]+=.158*wipe
        # Light catches the shallow swage near the top of the door.
        fold=v+.5*h-t-.102+.046*u
        edge=np.exp(-(fold/.063)**2-(u/(.41*w))**6)
        a.rough[s]-=.34*edge
        a.paint[s]+=.154*edge
        a.height[s]+=.0038*edge
        # Less build-up near the working corners of the frame.
        dx=u+(.41 if i else -.55)
        scuff=np.exp(-((v-.36+.43*dx)/.203)**2-(dx/.143)**2)
        a.rough[s]-=.18*scuff
        a.paint[s]+=.22*scuff
    # Three faint trails behind the worn recesses.
    a.flow(24.23,-.394,.71,.083,.121,.15,-.065)
    a.flow(30.24,.411,.89,.095,.204,.23,-.017)
    a.flow(39.62,.32,.81,.078,.157,.26,.062)
    # Patch of dull burnishing in the middle of the forward port lid.
    s=a.bounds(20.59,.362,.432,.301)
    d=((a.x[:,s[1]]-20.612)/.118)**2+((a.q[s[0]]-.361)/.098)**2
    a.rough[s]+=.42*np.exp(-d)
    a.paint[s]-=.295*np.exp(-d)
    # Under the tail the door tapers along with the body of the aircraft.
    a.panel(*SKID,.13,-.082)
    a.flow(52.96,.344,.86,.093,.146,.118,-.03)
    # An old pair of small leaks and two unequal shadows of the tail pipes.
    a.flow(12.68,-.63,1.91,.14,.251,.32,-.086)
    a.flow(12.68,-.75,.76,.073,.131,.138,.014)
    a.flow(27.11,.416,2.46,.125,.245,.26,.116)
    a.flow(27.12,.296,1.19,.064,.168,.228,.039)
    a.flow(46.82,-.96,4.93,.372,.175,.246,-.187)
    a.flow(46.64,.89,5.31,.355,.226,.25,.159)
    # Aerial foot and short streaks aft of the lower louvres.
    a.panel(23.117,0,.633,.111,.053,.121,-.14)
    for q in (-.738,.738):
        a.flow(33.64,q,.55,.176,.198,.216,-.01)


def pressed_edges(a):
    # The primer showing through at the edge of the lengthwise joints is
    # slightly warmer than the lacquer. A fine change in section here will
    # be visible even where only the edge reflects the sky.
    for sign in SIDES:
        d=sign*a.q
        run=ease(7.8,9.04,a.x)*ease(46.8,45.76,a.x)
        shift=ease(.925,.98,d)*ease(1.61,1.38,d)*run
        a.rough+=shift*(.057 if sign<0 else .148)
        a.paint-=shift*(.035 if sign<0 else .078)
        land=run*np.exp(-((d-.977)/.043)**2)*(.83+.28*a.cloud)
        a.height+=.00132*land
        a.paint-=.082*land
        a.rough+=.202*land
    # Less glaze beside the forward strakes than at the main shoulder.
    a.rough+=ease(19.,12.,a.x)*ease(-.8,-1.1,a.q)*.075
    # The formed shoulder shows between the intake shadows and nose doors.
    d=-a.q
    run=ease(18.68,21.1,a.x)*ease(34.10,32.79,a.x)
    # The outer seam is straight. Inside it the radius of the turned edge
    # changes with each length of fairing. Keep the slope of the polished
    # face fairly constant as it broadens, then pinch it by the hatch.
    reset=np.exp(-((a.x-HATCHES[1][0])/.595)**6)
    # The scarf widens on the two replaced sheets. Let the inner
    # boundary follow the roll into the next panel, reset at a join.
    scarf=ease(22.,22.66,a.x)*ease(25.28,25.08,a.x)
    aft=ease(28.28,28.66,a.x)*ease(31.64,31.52,a.x)
    breadth=(.105+.034*np.sin(1.21*a.x-.52)+.045*np.sin(.54*a.x+.42)
             -.067*reset+.008*np.sin(4.2*a.x)+.089*scarf+.061*aft)
    breadth=np.maximum(.042,breadth)
    offset=(.974+.034*np.sin(1.09*a.x+1.1)+.008*a.cloud-.028*reset
            -.035*scarf+.023*aft)
    u=np.clip((offset-d)/breadth,0.,1.)
    roll=.232
    h=np.where(u<roll,u*u/(2*roll),np.where(u>1.-roll,
        1.-roll-(1.-u)**2/(2*roll),u-.5*roll))/(1.-roll)
    wear=1.+.091*a.cloud+.016*a.grain+.065*np.sin(3.5*a.x+.893)
    # The polished edge loses height over the joins of the alloy panels.
    for station,dip,length in SHOULDER_BREAKS:
        wear-=dip*np.exp(-((a.x-station)/length)**2)
    wear-=.28*reset
    wear+=.057*np.sin(.82*a.x-1.2)
    # The turned radius beds into the fairing between the internal frames.
    # Different amounts of skin tension break up the reflection locally.
    wear+=.108*np.sin((a.x-12.375)*tau/FRAME_PITCH+.65*a.cloud)*(.51+.32*a.cloud)
    pressed=ease(.81,.883,d)*ease(1.02,.969,d)*run
    for x,length,dull in ((21.79,.84,.21),(24.66,.54,.14),(27.53,.44,-.128),
                          (29.84,.725,.35),(31.44,.33,.19),(32.78,.49,-.11)):
        mask=np.exp(-((a.x-x+.027*a.cloud)/length)**2)
        a.rough+=pressed*mask*dull
        wear-=mask*dull*.47
    bed=ease(.517,.705,d)
    # Thin, well-buffed ridge on the long starboard lengths.
    a.rough+=.66*(1.-wear)*run*h*bed
    a.rough-=.080*pressed*(1.+.21*a.grain)
    a.rough+=.206*ease(32.9,34.,a.x)*ease(36.2,34.9,a.x)*ease(.89,1.092,d)
    a.height+=PRESSED_SLOPE*breadth*(1.-roll)*bed*run*(h-.28)*wear
    # Small changes of panel curvature show up only in grazing light.
    a.height+=.000236*a.cloud+.000085*a.grain
    a.height+=.00018*np.sin(a.x*6.84+.3*a.q)*np.sin(14.2*a.q+.62*a.cloud)
    a.rough+=.041*a.grain
    # Shallow longitudinal rubs run back from the stowed airbrakes.
    _,low,top=shared._hermite(shared._BODY,48.5)
    at=RADIUS*math.acos((top+low-2*.052)/(top-low))
    a.panel(48.5,-at,1.226,.687,.055,.18,-.092)
    a.panel(48.5,at,1.226,.687,.055,.13,-.055)
    a.flow(48.603,-1.12,2.89,.089,.116,.21,-.084)
    a.flow(51.023,-1.31,1.70,.063,.081,.111,.086)
    # Paint near the movable nose has a few strokes running off the break.
    a.flow(5.527,-1.12,1.32,.084,.1,.219,-.11)
    a.flow(8.047,.956,.86,.157,.094,.132,.022)


def frame_lands(a):
    # Oil-canning by a few tenths of a millimetre near the frame lands.
    for j,x in enumerate(JOINTS):
        s=a.bounds(x,0.,.37,WRAP)
        u=a.x[:,s[1]]-x
        active=a.areas[s]
        mask=np.exp(-(u/.049)**2)*active
        local=.81+.31*a.cloud[s]+.11*a.grain[s]
        a.paint[s]-=mask*(.066+.016*a.grain[s])*local
        a.rough[s]+=mask*(.151+.054*a.grain[s])
        if x in (51.,48.62,53.27):
            # Old lacquer around airbrake and removable tail shroud.
            band=np.exp(-((u-.018)/.073)**2)
            # One polished scarf between two older joints.
            amount={48.62:1.0,51.:.37,53.27:.78}[x]
            band*=amount
            a.rough[s]+=band*(.26+.05*a.cloud[s])
            a.height[s]+=.00079*band
            a.paint[s]-=band*(.069+.037*a.grain[s])
        a.height[s]-=mask*(.00076+.00036*cos(j*2.11))
        if x in (15.58,25.19,31.58,41.18,44.38):
            # A short length of each land has been lifted and resealed.
            # Fit the scuff to the rolled flank. Leave the sheet beneath
            # the doors intact and let the lower half fade out irregularly.
            q=a.q[s[0]]
            shoulder=ease(-.36,-.88,q)*ease(-1.5,-1.27,q)
            latch=np.exp(-((u-.028)/(.086+.016*sin(j)))**2)*active
            a.rough[s]+=latch*(.25+.33*shoulder+.065*a.grain[s])
            a.paint[s]-=latch*(.031+.119*shoulder)*local
            a.height[s]-=.00205*latch*shoulder
            bright=np.exp(-((u+.06)/.042)**2)*active*shoulder
            a.rough[s]-=.181*bright
            a.height[s]+=.00068*bright


def fairing_finish(a):
    """A little pillowing of the sheet between the internal frames. Lose
    the effect on the closed doors, on the radome and towards both tips."""
    # The lower skin deflections are estimated.
    shape=(MAP_H,MAP_W)
    rng=np.random.default_rng(SEED+1)
    pressure=mottling(rng,shape,28,104)
    strokes=mottling(rng,shape,136,60)
    x=(a.x-12.375)/FRAME_PITCH
    bed=np.sin(pi*x)**2
    # Where the sheets have seen different loads, the return follows
    # the skin between the rivet lines in short, very shallow swells.
    side=np.abs(a.q)
    body=ease(5.57,8.,a.x)*ease(54.,49.5,a.x)*ease(.3,1.04,side)*a.areas
    span=np.sin(11.23*side+.19*a.cloud)
    relief=bed*span*(.00089+.00081*pressure)
    a.height+=body*(relief+.00037*strokes)
    a.rough+=body*(.112*strokes+.062*pressure)
    a.paint+=body*(.028*strokes+.016*pressure)
    # Wiped, exposed sections alongside the two most frequently opened
    # doors, then a softer matte run directly aft of the wheel bays.
    for x,q,w,h,_ in HATCHES[:2]:
        s=a.bounds(x,q,w+1.9,h+.85)
        u=a.x[:,s[1]]-x
        v=a.q[s[0]]-q
        edge=(v+h*.5+.103-.052*u-.028*pressure[s])
        rub=np.exp(-(edge/.128)**2-(u/(.73*w))**4)*(.79+.27*strokes[s])
        a.rough[s]-=.26*rub
        a.paint[s]+=.085*rub
    a.flow(18.865,-.447,1.29,.080,.095,.11,.016)
    a.flow(36.696,.322,1.72,.175,.101,.159,.066)

    # Local abrasion where the moving skin returns under the hinge
    # pockets. One door has a new end section and the others have seen
    # different amounts of work. Keep the big fields between them clean.
    for x,q,w,h in BAYS:
        side=math.copysign(1,q)
        for i,dx in enumerate(HINGES):
            u=x+dx
            v=q+side*.41
            length=(.37,.63,.22,.42)[i]
            a.flow(u-.071,v,length,.067,.196,.218,-side*.026)
    for x,q,length in ((14.07,-.434,.83),(17.41,.447,.625),(34.41,-.38,.94),
                       (36.45,-.193,.69),(36.67,.85,1.73),(39.62,-.31,.85)):
        a.flow(x,q,length,.101,.176,.257,.061*sin(x))
    # A grey trace of bypass flow caught inside the two patina patches
    # beside the airbrakes. The longitudinal grain narrows on the cone.
    a.flow(47.22,-.864,3.27,.115,.126,.17,-.174)
    a.flow(47.27,1.09,3.94,.143,.186,.118,.109)


def root_fillet(a):
    """The last few centimetres of lacquer round into the socket of the
    wing. Find the lower tangent of the shared ogive at each body station.
    Change the finish on the fuselage only, keeping the silhouette intact.
    """
    stations=np.linspace(17.5,47.,592)
    arc=[]
    for x in stations:
        lo,hi=.72,1.98
        for _ in range(12):
            q=.5*(lo+hi)
            _,y,z=underside(float(x),q)
            if z<base.Z(float(x),y,False):
                lo=q
            else:
                hi=q
        arc.append(lo)
    limit=np.interp(a.x,stations,arc).astype('f')
    run=ease(17.73,18.51,a.x)*ease(46.94,45.75,a.x)
    gap=limit-np.abs(a.q)
    # A short curved return and a finger of old filler along the contact.
    # The edge can turn quite fast while the surrounding sheet stays fair.
    roll=np.clip(1.-gap/.092,0.,1.15)
    a.height+=.021*roll**2*run
    seal=np.exp(-((gap-.013)/.054)**2)*run
    a.rough+=seal*(.19+.033*a.cloud)
    a.paint-=seal*(.188+.034*a.cloud+.019*a.grain)


def cone_finish(a):
    """The body fillet runs out aft of the trailing edge. A little
    filler catches light here while a thin line of old sealant remains
    in the angle. Confine the wear to the tapered shell."""
    s=a.bounds(48.2,0.,7.4,WRAP)
    x=a.x[:,s[1]]
    q=a.q[s[0]]
    d=np.abs(q)
    # The closed joint trails off under the airbrake. The two sides
    # have slightly different lacquer and heat history.
    u=x-47.02
    extent=ease(-2.48,-.14,u)*ease(2.38,.21,u)
    line=1.408-.071*u-.132*ease(-.3,1.47,u)
    gap=d-line+.022*a.cloud[s]
    tip=extent*np.exp(-(gap/.154)**2)
    a.height[s]+=.0067*tip
    a.rough[s]-=.22*tip
    polish=extent*np.exp(-((gap+.039)/.078)**2)
    a.paint[s]+=.081*polish
    old=np.exp(-((gap-.078)/.072)**2)*extent
    a.paint[s]-=.162*old
    a.rough[s]+=.34*old
    # The engine-side haze breaks around the shut access cover. Keep
    # the burnished strip on the lower lip clear of the two soot tails.
    surround=np.exp(-((x-46.44)/.85)**4-((d-.506+.022*a.grain[s])/.103)**2)
    a.paint[s]+=.136*surround
    a.rough[s]-=.22*surround
    # Long, shallow strokes follow the skin on the diminishing section.
    streak=ease(46.88,47.41,x)*ease(51.63,48.5,x)*np.exp(-((d-.88)/.387)**2)
    # Uneven wisps are stretched aft, without a repeating stripe.
    fibres=mottling(np.random.default_rng(SEED+2),streak.shape,85,7)
    a.rough[s]+=.063*streak*fibres
    a.paint[s]+=.024*streak*(fibres+.41*a.grain[s])
    a.height[s]+=.00039*streak*fibres
    # Dust sitting against the bottom edge of the airbrake.
    a.flow(48.88,-1.756,1.76,.124,.106,.14,-.127)
    a.flow(48.91,1.72,1.52,.089,.094,.21,-.102)
    a.flow(46.79,-.33,.79,.058,.152,.113,-.066)


def span_reflections(a):
    """The strip skims different parts of the rolled edge as the fairing
    changes section. A shallow crown over the frame heads bends the line.
    """
    for x1,x2,centre,rise,width,polish in (
            (18.78,22.,.922,-.0020,.204,.08),
            (22.,25.19,.773,.0027,.173,-.11),
            (25.19,28.39,.969,-.0014,.164,-.09),
            (28.39,31.58,.857,.0031,.148,-.10),
            (31.58,34.79,.990,-.0037,.195,.14),
            (34.79,37.98,.913,.0029,.151,.04),
            (37.98,41.18,1.028,-.0073,.184,.10),
            (41.18,44.38,1.04,-.0044,.162,-.10),
            (44.38,46.51,.836,.0041,.171,-.12)):
        s=a.bounds(.5*(x1+x2),-.932,x2-x1+.24,1.18)
        x=a.x[:,s[1]]
        q=-a.q[s[0]]
        u=(x-x1)/(x2-x1)
        span=ease(-.03,.11,u)*ease(1.03,.81,u)
        bow=np.sin(pi*u+.28*a.cloud[s])
        d=(q-centre-.051*bow-.012*a.grain[s])/width
        profile=np.exp(-d*d)*span*a.areas[s]
        a.height[s]+=rise*profile*(1.69+.53*bow+.36*a.cloud[s]+.212*a.grain[s])
        waviness=np.sin((x-12.375)*tau/FRAME_PITCH+.65*a.cloud[s])
        a.height[s]+=.00091*waviness*profile
        a.rough[s]+=profile*(polish+.106*waviness+.095*a.cloud[s]+.09*a.grain[s])
    # A few lengths of the topcoat have gone dull under the sealant.
    for station,width,dulling in ((25.19,.165,.38),(28.39,.129,.28),(31.58,.244,.44),
                                   (37.98,.171,.47),(41.18,.09,.30),(44.38,.185,.26)):
        s=a.bounds(station,-.95,1.55,1.5)
        dx=a.x[:,s[1]]-station-.063+.031*a.cloud[s]
        seam=np.exp(-(dx/width)**2-((a.q[s[0]]+.95)/.26)**2)
        a.paint[s]-=.052*seam
        a.rough[s]+=dulling*seam
        a.height[s]-=.0037*seam


def paint_uv(mesh):
    # Vertices of the cruise loft are complete rings. Put the seam at the
    # crown. The texture's neutral margins extend up both flanks.
    layer=mesh.uv_layers.new(name=UV_NAME)
    n=len(mesh.vertices)
    co=np.empty(n*3,'f')
    mesh.vertices.foreach_get('co',co)
    xyz=co.reshape((-1,3))
    steps=np.count_nonzero(xyz[:,0]==0.)
    angles=(np.arange(n)%steps)/steps-.5
    data=np.stack((xyz[:,0]/base.LENGTH,.5+tau*RADIUS/WRAP*angles),axis=-1)
    idx=np.empty(len(mesh.loops),'i')
    mesh.loops.foreach_get('vertex_index',idx)
    uv=data[idx].astype('f')
    # Avoid re-projecting the whole keel over the topmost strip.
    quad=uv[:-2*steps].reshape((-1,4,2))[:,:,1]
    quad[(quad.max(axis=1)-quad.min(axis=1))>1.]=1.5
    uv[-2*steps:,1]=1.5
    layer.data.foreach_set('uv',uv.ravel())
    mesh.update()


def lacquer(mesh):
    field=PaintMap()
    service(field)
    pressed_edges(field)
    frame_lands(field)
    fairing_finish(field)
    root_fillet(field)
    cone_finish(field)
    span_reflections(field)
    image=field.write()
    paint_uv(mesh)
    m=base.skin_material('KEEL')
    t=m.node_tree
    p=t.nodes['Principled BSDF']
    def node(typ,label,x,y):
        n=t.nodes.new('ShaderNode'+typ)
        n.name=n.label='KEEL_'+label
        n.location=(x,y)
        return n
    uv=node('UVMap','Stations',-1770,-340)
    uv.uv_map=UV_NAME
    tex=node('TexImage','Enamel service',-1500,-340)
    tex.image=image
    tex.extension='EXTEND'
    tex.interpolation='Cubic'
    t.links.new(uv.outputs[0],tex.inputs[0])
    ch=node('SeparateXYZ','Paint, wear and relief',-1130,-340)
    t.links.new(tex.outputs['Color'],ch.inputs[0])
    tint=node('ValToRGB','Ivory',-784,-308)
    els=tint.color_ramp.elements
    for i,(a,col) in enumerate(((.21,'#706051'),(.65,'#BFBAB3'),(.85,shared.ENAMEL),(.957,'#D7EAF2'))):
        e=els[i] if i<2 else els.new(a)
        e.position=a
        e.color=shared._linear(col)
    t.links.new(ch.outputs[0],tint.inputs[0])
    t.links.new(tint.outputs[0],p.inputs['Base Color'])
    # Preserve the short-scale roughness variation in the shared enamel.
    rough=p.inputs['Roughness'].links[0].from_node
    rough.inputs['To Min'].default_value=.147
    rough.inputs['To Max'].default_value=.235
    shift=node('Math','Dry lacquer',-400,-357)
    shift.operation='MULTIPLY_ADD'
    t.links.new(ch.outputs[1],shift.inputs[0])
    shift.inputs[1].default_value=.212
    t.links.new(rough.outputs[0],shift.inputs[2])
    t.links.new(shift.outputs[0],p.inputs['Roughness'])
    gl=node('MapRange','Polish',-389,-602)
    gl.inputs['To Min'].default_value=.029
    gl.inputs['To Max'].default_value=.132
    t.links.new(ch.outputs[1],gl.inputs[0])
    t.links.new(gl.outputs[0],p.inputs['Coat Roughness'])
    # Locally reduce the specular sheen beside old joints and soot trails.
    weight=node('MapRange','Lacquer depth',-748,-728)
    weight.inputs['From Min'].default_value=.25
    weight.inputs['From Max'].default_value=.91
    weight.inputs['To Min'].default_value=.66
    weight.inputs['To Max'].default_value=.07
    t.links.new(ch.outputs[1],weight.inputs[0])
    t.links.new(weight.outputs[0],p.inputs['Coat Weight'])
    bump=node('Bump','Rolled shoulders',-370,-975)
    bump.inputs['Distance'].default_value=HEIGHT_UNIT
    bump.inputs['Strength'].default_value=1.
    t.links.new(ch.outputs[2],bump.inputs['Height'])
    for key in ('Coat Normal','Normal'):
        t.links.new(bump.outputs[0],p.inputs[key])


class Hardware:
    """One batch per type. Sweep rolled profiles in developed coordinates.
    Each profile row gives inset, projection and finish of the incoming face.
    Both borders of a ribbon return into its bed.
    """
    def __init__(self,name,materials):
        self.name='KEEL_'+name
        self.materials=materials
        self.vertices=[]
        self.faces=[]
        self.slots=[]

    def connect(self,first,second,count,mat):
        for i in range(count):
            k=(i+1)%count
            self.faces.append((first+i,first+k,second+k,second+i))
        self.slots.extend([mat]*count)

    def surround(self,x,q,l,w,r,rows,steps=5):
        # Equal straight lengths on each contour avoid fans on compound bends.
        stride=[1]*steps+[max(1,math.ceil((l-2*r)/.043))]
        stride+=([1]*steps+[max(1,math.ceil((w-2*r)/.036))])
        stride*=2
        for j,(a,d,m) in enumerate(rows):
            start=len(self.vertices)
            shape=shared._perimeter(x,q,l-2*a,w-2*a,r-a,steps)
            for k,(u,v) in enumerate(shape):
                U,V=shape[(k+1)%len(shape)]
                n=stride[k]
                self.vertices.extend(underside(u+(U-u)*i/n,v+(V-v)*i/n,d) for i in range(n))
            if j:
                self.connect(prev,start,len(self.vertices)-start,m)
            prev=start

    def disc(self,x,q,r,d,alloy,head,n=12):
        for j,(radius,z,m) in enumerate(((r,min(d-.002,-.0008),0),(.84*r,d+.00036,alloy),
                                      (.66*r,d+.00057,alloy),(.55*r,d+.00018,head))):
            a=len(self.vertices)
            self.vertices.extend(underside(x+radius*cos(tau*i/n),q+radius*sin(tau*i/n),z) for i in range(n))
            if j:
                self.connect(a-n,a,n,m)
        self.faces.append(tuple(range(a,a+n)))
        self.slots.append(head)

    def lozenge(self,x,q,l,w,z,mat,flank):
        # Small folded tab with bevelled edges and a convex face.
        for j,(scale,d,m) in enumerate(((1,min(z-.004,-.0008),flank),(.91,z-.0001,flank),(.81,z+.00035,mat))):
            shape=shared._perimeter(x,q,l*scale,w*scale,min(w,l)*scale*.34,3)
            k=len(self.vertices)
            n=len(shape)
            self.vertices.extend(underside(a,c,d) for a,c in shape)
            if j:
                self.connect(k-n,k,n,m)
        self.vertices.append(underside(x,q,z+.00049))
        self.faces.extend((k+i,k+(i+1)%n,k+n) for i in range(n))
        self.slots.extend([mat]*n)

    def hinge(self,x,q,length,rise,metal,tip):
        """Rolled knuckle between two short keepers, let into the door.
        Only the crown lies proud. Face the rolled edges into the sky.
        """
        self.lozenge(x,q,length+.022,.073,.0032,0,5)
        # The hidden pin is parallel to x. Leave a hair of the underlying
        # recess at each joint where the central knuckle meets its ears.
        for u,v,m in ((-.5,-.247,tip),(-.208,.17,metal),(.21,.50,tip)):
            k=len(self.vertices)
            angles=(-1.2,-.91,-.65,-.46,-.27,-.1,.12,.37,.73,.95,1.2)
            n=len(angles)
            for x1,y in ((u,.72),(u+.024,1.),(v-.024,1.),(v,.72)):
                self.vertices.extend(underside(x+x1*length,q+.026*sin(t)*y,
                    .001+(rise-.024*(1.-cos(t)))*y) for t in angles)
            for j in range(3):
                for i in range(n-1):
                    r=k+j*n+i
                    self.faces.append((r,r+n,r+n+1,r+1))
                    self.slots.append(m if j==1 else 0)

    def seat(self,mesh):
        # The machined opening and return, inseparable from the Monocoque,
        # also see the light of the horizon on the rest of that object.
        start=len(mesh.materials)
        for material in self.materials:
            mesh.materials.append(material)
        bm=bmesh.new()
        bm.from_mesh(mesh)
        v=[bm.verts.new(p) for p in self.vertices]
        for face,index in zip(self.faces,self.slots):
            poly=bm.faces.new([v[k] for k in face])
            poly.material_index=start+index
            poly.smooth=True
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()

    def done(self,collection):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.vertices,[],self.faces)
        for m in self.materials:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',self.slots)
        me.polygons.foreach_set('use_smooth',[True]*len(self.slots))
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        ob.parent=base.jet()
        collection.objects.link(ob)
        return ob


def skip_closures():
    """Frame wires stop on the pressure shell at a removable door.
    Leave the shared curves and their complete upper runs in place."""
    for ob in bpy.data.objects:
        if not ob.name.startswith(base.JET+'.Frame') or ob.type!='CURVE':
            continue
        cv=ob.data
        sp=cv.splines[0]
        x=round(sp.points[0].co.x,3)
        gap=None
        for cx,q,w,h,t in HATCHES:
            if abs(x-cx)<.5*w-.193:
                gap=(q-h*.5+.004,q+h*.5-.004)
        if any(a<x<b for a,b in NOSE_BAYS):
            gap=(-.326*RADIUS,.326*RADIUS)
        if abs(x-BAYS[0][0])<BAYS[0][2]*.5:
            gap=(-.96,.96)
        if gap:
            lo,hi=gap
            n=len(sp.points)
            a,b=pi+hi/RADIUS,pi+tau+lo/RADIUS
            ring=[a]+[i*tau/n for i in range(n*2) if a+.005<i*tau/n<b-.005]+[b]
            cv.splines.remove(sp)
            sp=cv.splines.new('POLY')
            sp.points.add(len(ring)-1)
            for pt,t in zip(sp.points,ring):
                pt.co=(*underside(x,(t-pi)*RADIUS,.0005),1.)
                pt.radius=1.


def pull(b,lip,x,q,number):
    """Pressed lever sitting inside the shared dark closure marks. Roll one
    edge towards the ground so that the true distant rim skims the release."""
    b.lozenge(x,q,.218,.077,.0023,6,5)
    lip.lozenge(x+.071,q,.055,.058,.0053,2,0)
    lip.disc(x+.072,q,.019,.0065,1,2)
    # Cross section in the direction of increasing q, i.e. towards port.
    high=(.0112,.0102,.0129,.0107,.0094,.0086)[number]
    curve=((-.034,-.001),(-.032,.0025),(-.030,.0041),(-.019,high-.0003),
           (-.017,high),(.014,high),(.019,high-.0004),(.029,.0041),
           (.031,.0023),(.033,-.001))
    # Polish from fingers concentrates at the lever tip.
    tip=(7,4,1,7,2,4)[number]
    n=len(curve)
    for j,(dx,w,z) in enumerate(((-.093,.68,-.015),(-.088,.82,-.003),(-.076,.95,-.0006),
                                  (-.057,1.,0.),(-.021,1.,0.),(.026,.88,-.0002),
                                  (.044,.67,-.0016),(.049,.67,-.015))):
        k=len(lip.vertices)
        lip.vertices.extend(underside(x+dx,q+v*w,d+z) for v,d in curve)
        if j:
            for i in range(n-1):
                lip.faces.append((k+i-n,k+i,k+i+1,k+i+1-n))
                if i==4:
                    lip.slots.append(tip if j<5 else 2)
                elif i in (2,6):
                    lip.slots.append(8 if number in (1,2,5) else 7)
                else:
                    lip.slots.append(0 if i in (0,8) else 1)


def doors(c,metals,lip):
    for i,(x,q,w,h,t) in enumerate(HATCHES):
        b=Hardware(('Forward hatch','Cold replacement','Stair cover')[i],metals)
        # The rolled edge of the jamb runs onto the original rubber ring.
        lift=(.0063,.0079,.0052)[i]
        lip.surround(x,q,w,h,.193,(
            (-.041,-.001,4),(-.029,.0007,4),(-.021,.0011,4),
            (-.007,lift-.0011,8 if i==1 else 7),(.003,lift,1),
            (.010,lift+.0003,7),(.015,.0033,2),(.017,.0014,5)))
        lip.surround(x,q,w,h,.193,(
            (t-.019,.0017,5),(t-.013,.004,5),(t-.009,.005,0),(t-.004,.00475,7),
            (t+.002,.0046,7),(t+.017,lift+.002,1),(t+.028,.0062,1),
            (t+.042,.0038,4),(t+.051,-.001,4)))
        # Unevenly burnished compression screws, all set to one pitch.
        path=shared._perimeter(x,q,w-t,h-t,.193-.5*t,9)
        lines=[(u,v,*path[(k+1)%len(path)]) for k,(u,v) in enumerate(path)]
        lengths=[math.hypot(U-u,V-v) for u,v,U,V in lines]
        pitch=sum(lengths)/FASTENER_COUNT[i]
        for j in range(FASTENER_COUNT[i]):
            delta=(j+.3)*pitch
            for (u,v,U,V),dist in zip(lines,lengths):
                if delta<=dist:
                    lip.disc(u+(U-u)*delta/dist,v+(V-v)*delta/dist,
                             (.021 if i<2 else .012),.0051,(1 if i==1 else 2),
                             (7 if (i,j) in ((0,4),(1,1),(2,8)) else 4),12)
                    break
                delta-=dist
        # Two rolled hinge leaves in shallow cutouts in the seal.
        for side in SIDES:
            u=x+.27*side
            v=q+h/2-t
            b.lozenge(u,v,.142,.068,.007,0,2)
            leaf=(7,4,1)[i] if side==1 else (4,1,7)[i]
            lip.lozenge(u,v+t*.51,.178,t*.88,.0046,leaf,5)
            lip.hinge(u,v+.003,.153,.0102,7 if side==1 else 8,2)
        # Paired recessed pulls fit the original two steel surrounds.
        for j,a in enumerate(LATCH_CENTRES):
            pull(b,lip,x,q+a,2*i+j)
            for u in (-.301,.301):
                v=q+math.copysign(h*.5-t-.045,a)
                b.lozenge(x+u,v,.055,.021,.0023,0,2)
        b.done(c)


def main_and_nose_bays(c,metals,lip):
    b=Hardware('Wheel door lands',metals)
    for x,q,l,w in BAYS:
        lip.surround(x,q,l,w,.101,((.015,.0017,0),(.019,.0043,7),(.025,.0058,1),
                                   (.036,.0052,4),(.048,-.001,4)))
        s=math.copysign(1.,q)
        for k,du in enumerate(HINGES):
            lip.hinge(x+du,q+.41*s,.187,.0089,8 if k==2 else 7,4 if k==0 else 2)
        for du in (-.74,.87):
            b.disc(x+du,q-.37*s,.027,.0021,2,0)
    for k,(x,X) in enumerate(NOSE_BAYS):
        for s in SIDES:
            # Frame the shared door seals. q dimensions come from their
            # angular positions in shared._loft (0.164 +/- 0.1625).
            lip.surround((x+X)*.5,s*.164*RADIUS,X-x,.325*RADIUS,.047,(
                (.008,-.001,0),(.012,.0026,5),(.021,.0061,7),(.027,.0053,1),
                (.033,.0036,4),(.041,-.001,4)))
            for j,u in enumerate(((x+.24,X-.24) if k else (x+.27,x+1.09,X-1.24,X-.235))):
                lip.hinge(u,s*.437,.144 if k else .162,
                          .0097,8 if (j+s+k)%3==0 else 2,7)
            b.disc(X-.134,s*.068,.022,.0027,2,0)
    b.done(c)


def skid_fairing(lip):
    """A narrow closure for the stowed skid. Its face is the same sheet
    of painted metal. Run a thin seal into the two more worn hinge lands.
    """
    lip.surround(*SKID, ((-.012,-.0006,4),(-.006,.0012,4),(.001,.0018,7),
                         (.015,.0024,0),(.029,.0017,2),(.038,.0025,4),
                         (.053,-.0007,4)))
    for u in (51.53,52.82):
        lip.hinge(u,-.538,.129,.0076,2,4)
    lip.lozenge(51.59,.433,.143,.089,.0031,2,0)


def vents(c,metals):
    # Formed forward return on each of the six existing slots either side.
    b=Hardware('Vent lips',metals)
    for s in SIDES:
        q=s*.738
        b.surround(33.28+.5*(VENTS-1)*.073,q,.501,.26,.039,
                   ((0,.0001,4),(.006,.002,2),(.014,.0026,1),(.019,.0002,4)),4)
        for j in range(VENTS):
            x=33.28+j*.073
            for seg in range(10):
                v=q+.019*(seg-5)
                a=len(b.vertices)
                for dx,d in ((-.028,-.001),(-.022,.0042),(-.014,.0102),(-.009,.010),(-.006,.003)):
                    b.vertices.append(underside(x+dx,v,d))
                if seg:
                    b.faces.extend((a-5+k,a-4+k,a+1+k,a+k) for k in range(4))
                    b.slots.extend((4,4,1,6))
    b.done(c)


def plate_locks(lip,i,side,x,q):
    """New locks and folded tabs alongside the original pressed keepers.
    Turned keys sit a little below the rolled perimeter of the pressing.
    """
    key=(i,side)
    if key in ((0,-1),(2,1),(3,-1),(4,1)):
        u=x+(.057 if i!=2 else -.052)
        metal=1 if i in (0,3) else 7
        lip.disc(u,q,.063,.0034,0,5,16)
        lip.disc(u,q,.046,.0054,metal,4,16)
        lip.lozenge(u,q,.075,.021,.0066,0,2)
    elif key in ((1,-1),(2,-1),(3,1)):
        # Folded thumb piece with a finger space behind it.
        u=x-.042 if i==1 else x+.026
        v=q+.027*side
        lip.lozenge(u,v,.175,.102,.0024,5,2)
        lip.lozenge(u+.017,v,.133,.052,.0073,1 if i==2 else 7,8)
        lip.disc(u+.066,v,.019,.0081,2,0)
    else:
        lip.lozenge(x-.022,q-.091*side,.113,.03,.0041,2,0)


def service_plates(c,metals,lip):
    b=Hardware('Inset plate keys',metals)
    # Root of the swept ventral aerial in shared._loft.
    b.surround(23.117,0.,.633,.111,.053,
               ((0.,-.0008,4),(.009,.0021,2),(.017,.0024,0),(.023,-.001,5)))
    for u in (22.847,23.392):
        b.disc(u,0.,.018,.0031,2,1)
    for i,x in enumerate(PLATES):
        for s in SIDES:
            q=s*.362
            # Outer 12 mm are the existing seam. The small radius of the
            # pressing just inside it returns a little sky along one edge.
            h=(.0058,.0050,.0069,.0045,.0049)[i]
            lip.surround(x,q,.432,.301,.064,(
                (.009,.0012,2),(.013,.0022,2),(.020,h,1),(.027,h+.0001,4),
                (.035,.0025,4),(.044,-.0008,4)),4)
            for dx in (-.15,.15):
                b.disc(x+dx,q+.103*s,.015,.0027,2,0,10)
            plate_locks(lip,i,s,x,q)
    for i,x in enumerate(DISCS):
        for s in SIDES:
            q=s*(.704 if x>23 else .329)
            fresh=(i,s) in BRIGHT_CAPS
            if (i,s) in ((0,1),(1,-1),(3,1),(4,-1),(6,1)):
                # A thin coat of enamel has covered the head but stops
                # at the groove. One was removed again for inspection.
                lip.disc(x,q,.062,.0059,4,1,20)
                if i==1:
                    lip.lozenge(x,q,.063,.017,.0072,0,2)
            else:
                lip.disc(x,q,.059 if fresh else .046,.0068 if fresh else .0051,
                         8 if fresh else 2, 1 if fresh else 7 if i in (0,4) else 0,20)
    b.done(c)


def radome(c,metals):
    # Two side tappings forward of the first circumferential seam and two
    # much closer to bottom dead centre, aft under the radome.
    b=Hardware('Radome catches',metals)
    for s in SIDES:
        for x,q,l,w in PICKUPS:
            q*=s
            b.surround(x,q,l,w,min(l,w)*.419,(
                (.0,-.0002,4),(.005,.002,1),(.016,.0023,0),(.022,-.0001,5)),5)
            b.lozenge(x,q,l-.029,w-.029,.0027,0,5)
        # Skin securing screws by the moving break, and a pair of keepers.
        for j in range(JOINT_HEADS_PER_SIDE):
            v=s*(.14+.27*j)
            b.disc(shared.NOSE_JOINT+.042,v,.014,.00232,2,0,10)
        b.lozenge(shared.NOSE_JOINT-.061,1.84*s,.084,.131,.00255,2,0)
        b.disc(shared.NOSE_JOINT-.061,1.84*s,.022,.0036,1,0)
    b.done(c)


def detail(c):
    # Hardware slots in order of index, with the dark wells last.
    metals=(finish('Aged head','seam','#AE9881',.396),
            finish('Wiped edge','white','#D6D7CD',.221,.108),
            finish('Tarnish','seam','#B3B3AE',.288),
            finish('New head','chrome','#C8CCD2',.204),
            finish('Door return','white','#CDCBC0',.32,.158),
            finish('Rubber lips','gasket','#6C635A',.58),
            finish('Aperture','dark','#352F2D',.48))
    shoulder=finish('Worked flange','alloy','#C9C2B7',.216)
    shoulder.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.54
    edge=finish('Exposed knuckle','alloy','#CCCBC3',.189)
    lip=Hardware('Jamb',metals+(shoulder,edge))
    skip_closures()
    doors(c,metals,lip)
    main_and_nose_bays(c,metals,lip)
    skid_fairing(lip)
    vents(c,metals)
    service_plates(c,metals,lip)
    lip.seat(part('Monocoque').data)
    radome(c,metals)


def build():
    c=base.collection('KEEL')
    mesh=part('Monocoque').data
    fittings()
    lacquer(mesh)
    probe_seat(mesh)
    detail(c)
    reflections()
