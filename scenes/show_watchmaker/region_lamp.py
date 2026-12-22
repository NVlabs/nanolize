"""A pre-war opaline rise-and-fall, rewired at least twice.
Most dimensions are relative to the resting rim centre.
All geometry is constructed in millimetres and committed to the scene in
metres. The moving pivots and the flex's baked bend keys live in the
saved file. No animation depends on a script running after build().

Useful controls for a second pass
    transmission() computes the glow across the moulded glass.
    glass_shader() handles surface texture and grazing angles.
    lining_shader() controls the colours reflected into the movement.
    lamps() owns both emitters. The rest of the scene has its own look pass.
"""
import math
import random
import bpy
import base
from math import pi, tau, sin, cos, exp
from mathutils import Vector, Euler
from types import SimpleNamespace

SEED = 1964317
PERIOD, CROSS = 57, 60
RETURN_PERIOD, PULL_PERIOD = 40.55, 13.66
DAMPING = .00133
KEYS = range(-4,base.FRAMES+6,2)
R = 1000 * base.SHADE_RADIUS
H = 1000 * base.SHADE_HEIGHT
DROP = 1000 * (base.CEILING - base.SHADE[2])
BULB = (Vector(base.BULB)-Vector(base.SHADE))*1000
KEY_W, SPILL_W = 22,9
SAMPLED = {'Malachite overmilk', 'Ivory lining', 'Half silver frost'}
N_BALLS, N_RIBS, N_VENTS, N_THUMB = 26,13,9,3
N_FREE_BALLS, N_SUPPORTS, N_REEDS = 6,3,32
N_TAPE_TURNS, N_SPOKES, N_ROSE_RIDGES = 5,5,4
N_PEENS_PER_ROW, N_DUST_FLECKS = 6,11
N_GLASS_STEPS = 320
N_CHIPS, N_BUBBLES, N_INCLUSIONS, N_LINT, N_STREAKS = 7,8,36,8,6
Z = Vector((0,0,1))
Y = Vector((0,1,0))
X = Vector((1,0,0))


def xy(r,t,z=0):
    return Vector((r*cos(t),r*sin(t),z))


def obj(name,data=None,parent=None,pt=(0,0,0)):
    ob = bpy.data.objects.new('LAMP_'+name,data)
    collection.objects.link(ob)
    ob.parent=parent
    ob.location=Vector(pt)*.001
    if data is None:
        ob.empty_display_size=.023
    return ob


def surface(name,c,rough=.33,metal=0,glow=None,coat=0,alpha=1):
    m=bpy.data.materials.new('LAMP_'+('EMIT_' if glow else '')+name)
    m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF').inputs
    for k,v in [('Base Color',(*c,1)),('Metallic',metal),('Roughness',rough),
                ('Coat Weight',coat),('Coat Roughness',.15),('Alpha',alpha)]:
        p[k].default_value=v
    if glow:
        p['Emission Color'].default_value=(*glow[:3],1)
        p['Emission Strength'].default_value=glow[3]
        # Only large luminous surfaces need direct sampling in addition to
        # the two actual lights. Reflections still see the small details.
        m.cycles.emission_sampling='FRONT' if name in SAMPLED else 'NONE'
    return m


def palette():
    return SimpleNamespace(
        tape=surface("Frayed adhesive tape",(.52,.302,.109),.62),
        stem=surface("Pinch lens",(.52,.55,.49),.15,alpha=.17),
        verdigris=surface("Verdigris",(.147,.408,.273),.58,.22),
        heat=surface("Annealed purple brass",(.205,.106,.095),.49,.62),
        old=surface('Honey brass',(.39,.202,.066),.34,.73),
        gold=surface('Rubbed brass',(.70,.437,.144),.22,.76),
        dark=surface('Blackened bronze',(.113,.055,.027),.38,.71),
        iron=surface('Oxide',(.05,.045,.041),.47,.68),
        tin=surface('Galvanized',(.37,.38,.33),.31,.58),
        silk=surface('Bitumen linen',(.035,.021,.017),.68),
        tracer=surface('Tarnished thread',(.61,.351,.123),.78),
        flax=surface('Flax',(.255,.153,.074),.58),
        china=surface('Bone china',(.73,.62,.426),.22,coat=.28),
        switch=surface('Oxblood resin',(.045,.004,.0017),.27,coat=.08),
        green=surface('Malachite overmilk',(.011,.105,.029),.16,0,(.03,.46,.089,.88),.32),
        lip=surface('Thick green',(.009,.052,.033),.095,0,(.011,.11,.062,.72),.4),
        milk=surface('Opal',(.54,.422,.235),.27,0,(1,.631,.278,.72),.19),
        globe=surface('Half silver frost',(.46,.32,.184),.21,0,(1,.504,.16,5.8),.17,.46),
        wire=surface('Tungsten',(.5,.32,.08),.27,.4,(1,.66,.28,65)),
    )


def finish_surface(m,dark,light,rough,scale=66,gauge=.000048,smooth=False,turning=False):
    """Vary alloy, abrasion and roughness in part space. The second, fine
    texture follows the turning marks on machined and spun parts.
    """
    tree=m.node_tree
    shader=tree.nodes.get('Principled BSDF').inputs
    def node(kind,x,y):
        v=tree.nodes.new('ShaderNode'+kind); v.location=(x,y); return v
    coord=node('TexCoord',-1500,50).outputs['Object']
    link=tree.links.new
    patina=node('TexNoise',-1210,270)
    patina.inputs['Scale'].default_value=scale
    patina.inputs['Roughness'].default_value=.65
    patina.inputs['Detail'].default_value=4
    link(coord,patina.inputs['Vector'])
    grain=node('TexNoise',-948,-230)
    grain.inputs['Scale'].default_value=698
    grain.inputs['Detail'].default_value=2.4
    if turning:
        stretch=node('VectorMath',-1220,-340); stretch.operation='MULTIPLY'
        stretch.inputs[1].default_value=(.18,.18,2.3)
        link(coord,stretch.inputs[0])
        coord=stretch.outputs['Vector']
    link(coord,grain.inputs['Vector'])
    mix=node('MixRGB',-638,255)
    mix.inputs[0].default_value=.26
    link(patina.outputs[0],mix.inputs[1]); link(grain.outputs[0],mix.inputs[2])
    rgb=node('ValToRGB',-365,258)
    ramp=rgb.color_ramp
    ramp.elements[0].position=.34; ramp.elements[1].position=.66
    ramp.elements[0].color=(*dark,1); ramp.elements[1].color=(*light,1)
    link(mix.outputs[0],rgb.inputs[0])
    link(rgb.outputs[0],shader['Base Color'])
    r=node('MapRange',-359,-25)
    r.inputs[1].default_value=.29
    r.inputs[2].default_value=.69
    r.inputs[3].default_value=rough[1]; r.inputs[4].default_value=rough[0]
    link(mix.outputs[0],r.inputs[0]); link(r.outputs[0],shader['Roughness'])
    bump=node('Bump',-323,-374)
    bump.inputs['Distance'].default_value=gauge
    bump.inputs['Strength'].default_value=.115 if smooth else .36
    link(grain.outputs[0],bump.inputs['Height']); link(bump.outputs[0],shader['Normal'])


def finishes(m):
    finish_surface(m.old,(.117,.047,.024),(.81,.494,.171),(.13,.53),54,turning=True)
    finish_surface(m.gold,(.487,.238,.062),(.91,.669,.301),(.115,.321),101,smooth=True,turning=True)
    finish_surface(m.dark,(.066,.038,.029),(.329,.157,.043),(.25,.57),79,turning=True)
    finish_surface(m.iron,(.037,.038,.043),(.17,.124,.087),(.26,.64),92)
    finish_surface(m.heat,(.061,.043,.073),(.539,.153,.035),(.25,.52),54)
    finish_surface(m.tin,(.34,.349,.351),(.75,.71,.648),(.14,.41),92)
    finish_surface(m.china,(.454,.338,.212),(.834,.81,.682),(.098,.34),43,.000031,True)
    finish_surface(m.flax,(.223,.096,.025),(.628,.479,.218),(.47,.75),79,.000097)
    finish_surface(m.silk,(.03,.018,.015),(.232,.134,.075),(.48,.77),93,.00015)
    finish_surface(m.tape,(.314,.204,.105),(.845,.664,.387),(.42,.70),119,.000109)
    finish_surface(m.tracer,(.223,.096,.041),(.776,.591,.297),(.54,.78),133,.00012)
    for fibre in (m.tracer,m.silk,m.flax,m.tape):
        p=fibre.node_tree.nodes.get('Principled BSDF').inputs
        p["Sheen Weight"].default_value=.38
        p["Sheen Tint"].default_value=(.72,.57,.391,1.)
    # On the patinated gallery only the raised ridges still reflect
    # as metal. The dim side of the brass reads as red-brown oxide.
    nt=m.old.node_tree
    rough=nt.nodes.get("Principled BSDF").inputs["Roughness"].links[0].from_socket
    foil=nt.nodes.new('ShaderNodeMapRange'); foil.location=(-147,-709)
    foil.inputs[1].default_value=.225
    foil.inputs[2].default_value=.385
    foil.inputs[3].default_value=.81
    foil.inputs[4].default_value=.18
    nt.links.new(rough,foil.inputs[0])
    nt.links.new(foil.outputs[0],nt.nodes.get('Principled BSDF').inputs['Metallic'])
    # Slightly matt worn surface on the Bakelite pull nearest to the filament.
    resin=m.switch.node_tree.nodes.get('Principled BSDF').inputs
    resin['IOR'].default_value=1.34
    resin['Specular IOR Level'].default_value=.18
    resin['Coat Weight'].default_value=.02
    resin['Roughness'].default_value=.48


class Batch:
    """Profile sweeps and wire runs batched by assembly. Outer profiles run bottom to top."""
    def __init__(self):
        self.v=[]; self.f=[]; self.slots=[]; self.ids=[]
    def rings(self,rings,m,caps=False,wrap=False,open_strip=False):
        n=len(rings[0]); first=len(self.v)
        if m not in self.slots: self.slots.append(m)
        mat=self.slots.index(m)
        for row in rings: self.v.extend(row)
        for k in range(len(rings)-1+int(wrap)):
            a=first+k*n; b=first+((k+1)%len(rings))*n
            self.f.extend((a+i,a+(i+1)%n,b+(i+1)%n,b+i) for i in range(n-int(open_strip)))
        if caps:
            top=len(self.v)
            self.f.extend((tuple(range(first+n-1,first-1,-1)),tuple(range(top-n,top))))
        self.ids.extend([mat]*(len(self.f)-len(self.ids)))
    def turn(self,m,profile,n=48,p=(0,0,0),axis=None,caps=False,wrap=False,deform=None):
        q=Z.rotation_difference(Vector(axis).normalized()) if axis is not None else None
        p=Vector(p)
        def vert(t,r,z):
            v=deform(t,r,z) if deform else xy(r,t,z)
            return p+(q@v if q else v)
        rows=[[vert(tau*i/n,r,z) for i in range(n)] for r,z in profile]
        self.rings(rows,m,caps,wrap)
    def drum(self,m,r,a,b,bevel=.65,n=36,**kw):
        d=min(bevel,(b-a)*.45,r*.48)
        self.turn(m,[(r-d,a),(r-.25*d,a+.22*d),(r,a+d),(r,b-d),(r-.27*d,b-.24*d),(r-d,b)],n,caps=True,**kw)
    def ring(self,m,r,z,d,n=48,s=8,**kw):
        self.turn(m,[(r+d*cos(tau*j/s),z+d*sin(tau*j/s)) for j in range(s)],n,wrap=True,**kw)
    def egg(self,m,p,r,h=None,n=12,s=8,axis=None):
        self.turn(m,[(r*cos(a),(h or r)*sin(a)) for a in [(i/(s-1)-.5)*3.04 for i in range(s)]],n,p=p,axis=axis,caps=True)
    def wire(self,m,pts,r,n=8):
        pts=list(map(Vector,pts))
        rows=[]; u=None
        for j,pt in enumerate(pts):
            d=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
            if u is None: u=d.orthogonal().normalized()
            v=d.cross(u).normalized(); u=v.cross(d)
            rad=r[j] if isinstance(r,list) else r
            rows.append([pt+rad*(cos(i*tau/n)*u+sin(i*tau/n)*v) for i in range(n)])
        self.rings(rows,m,True)
    def make(self,name,parent,pt=(0,0,0)):
        data=bpy.data.meshes.new('LAMP_'+name)
        data.from_pydata([tuple(.001*x for x in v) for v in self.v],[],self.f)
        for m in self.slots: data.materials.append(m)
        data.polygons.foreach_set('material_index',self.ids)
        data.polygons.foreach_set('use_smooth',[len(f)==4 for f in self.f])
        data.update()
        return obj(name,data,parent,pt)


def swing_angles(frame):
    phase=(frame-CROSS)*tau/PERIOD
    amp=1000*base.SWING/DROP*.984*exp(-DAMPING*frame)
    return (.18*amp*sin(.93*phase),amp*sin(phase),.016*sin(.7*phase))


def swing():
    pivot=obj('Hook pivot',pt=Vector(base.HOOK)*1000)
    root=obj('Rim datum',parent=pivot,pt=1000*(Vector(base.SHADE)-Vector(base.HOOK)))
    for f in KEYS:
        pivot.rotation_euler=swing_angles(f)
        pivot.keyframe_insert('rotation_euler',frame=f)
    return root


def lamps(root):
    for tag,kind,pt,w,c in [('Key','AREA',(0,0,-15),KEY_W,(1,.706,.426)),
                            ('Spill','POINT',(0,-48,-55),SPILL_W,(1,.762,.49))]:
        l=bpy.data.lights.new('LAMP_LAMP_'+tag,kind)
        l.energy=w; l.color=c
        if kind=='AREA':
            l.shape='DISK'; l.size=.30
        else:
            l.shadow_soft_size=.148
        obj('LAMP_'+tag,l,root,pt)

# Closed skin, opal in white on the back, bottle glass flashed on the outside.
# The final turn of glass rolls the dark cut edge over a fine warm inner bead.
BELL=[(R-5,7),(R-5.6,10),(R-7,14),(R-10,18),(R-15,22),(R-27,29),
      (R-46,39),(153,50),(141,59),(131,69),(123,80),(115,94),
      (107,110),(103,117),(102,118.9),(102.5,120),(103.33,121.2),
      (103.2,122.1),(102,123.4),(100.4,123.8),(99,124),(97.8,125),
      (95,130),(88,137),(80,142),(71,145.5),
      (64,147),(58,148),(55,149),(54,151),(54,H)]
ROLL=[(R-10,6),(R-10.5,4),(R-10,2.3),(R-9,1),(R-7,0),(R-4,0),
      (R-2,.65),(R-.5,2.2),(R,4.2),(R-.3,5.1),(R-1.2,6.5),(R-3,7.3),BELL[0]]
# Locations, radial width and depth of knocks to the green lip.
CHIPS=[(-2.982,6.2,2.25),(-2.397,10.7,5.55),(-2.314,4,1.87),
       (-2.035,3.31,1.63),(-1.331,7.6,3.2),(-1.047,3.4,1.68),(-.56,5.6,2.65)]


def panel(t,z):
    # Sixteen hollow, thumb-pressed lobes. Edges carry more of the
    # coloured casing than the middle. They blend out at the two seams.
    a=16*(t+1.693)+.08*sin(5*t)+.0016*(z-72)
    u=.5+.5*cos(a)
    top=98+14*(1-u)**.48
    foot=49-12*(1-u)**.57
    fade=1/(1+exp((z-top)/2.23))/(1+exp((foot-z)/3.2))
    return u,fade


def reed(t,z):
    # Shallow hollows from the old mould, mostly fire-polished out in the centre.
    a=N_REEDS*t+.22*sin(4*t+z*.043)+.0018*z
    return (cos(a)-.28*cos(2*a))*(.18+.82*exp(-((z-98)/23)**2)+.54*exp(-((z-43)/17)**2))


def wave(t,r,z):
    """Eccentric tooling, a sag at the skirt and a few scalloped conchoidal chips."""
    a=.58*sin(3*t+.36)+.34*sin(5*t-.25)+.13*sin(13*t+z*.014)
    b=.53*sin(2*t+1.8)+.37*cos(3*t-.5)+.15*sin(9*t+.03)
    u,fade=panel(t,z)
    a+=.85*reed(t,z)+fade*(.93-2.25*u**4)
    # Two heavier waves of glass flow between the shoulder and skirt.
    b+=.82*sin(z*.058+3*t+.64)*exp(-((z-84)/61)**2)
    a+=1.10*cos(z*.096-4*t)*exp(-((z-57)/43)**2)
    a+=.35*cos(17*t-.31*z+.6*sin(13*t))*exp(-((z-78)/45)**2)
    a+=.16*cos(31*t+.25*z)*exp(-((z-52)/55)**2)
    dent=0
    if z<14:
        for phi,w,d in CHIPS[:N_CHIPS]:
            delta=abs((t-phi+pi)%tau-pi)*R
            if delta<w:
                dent+=d*(1-delta/w)**.57*(.95+.112*sin(1.7*delta+phi*7))
        dent*=max(0,min(1,(14-z)/11.))
    return xy(r+(r/R)*a-1.15*dent, t,z+b*(r/R)**1.6+dent)


def blown_profile(profile):
    # Subdivide with a Catmull-Rom spline only between widely separated profile rings.
    out=[]
    for i,(r,z) in enumerate(profile[:-1]):
        out.append((r,z))
        if profile[i+1][1]-z<4.5: continue
        a,b,c,d=[Vector(profile[max(0,min(len(profile)-1,i+j))]) for j in (-1,0,1,2)]
        out.append(tuple((9*(b+c)-a-d)/16))
    return out+[profile[-1]]


def transmission(t,r,z):
    """Linear RGB exitance on the opal layer. Mould thickness, socket shadow,
    trapped hotter zone slightly to the near right of centre, attenuated hem.
    Recorded per vertex in local space so both the pool and glow travel together.
    """
    w=z+.6*sin(3*t)+.57*sin(11*t+z*.021)+1.4*sin(2*t-z*.018)
    u=t+1.346+.0028*(z-80)+.016*sin(9*t+z*.04)
    swell=.88+sin(3*t+z*.018)*.067+.054*cos(7*t-z*.01)+.03*sin(14*t+z*.05)
    neck=1/(1+exp((w-130)/6.8))
    hem=1/(1+exp((28-w)/7.3))
    sky=exp(-((w-76)/49)**2)
    light=exp(-((w-68)/34)**2+5.73*(cos(u)-1))
    hot=exp(-((w-75+2.2*sin(t*5))/21)**2+16.8*(cos(u+.038)-1))
    # Slightly uneven bands where the glass was worked on the punty.
    crease=sin(.32*z-1.25*sin(3*t)+.3*cos(12*t)+.02*r)
    streak=.021*crease+.036*sin(47*t+.12*z+.89*sin(11*t))+.028*sin(30*t+1.66*crease)
    flank,bell=panel(t,z)
    thickness=(1+streak-.246*reed(t,z)-.58*exp(-((z-121.2)/1.53)**2))
    thickness*=1+bell*(.06+.31*exp(-((flank-.80)/.14)**2)-.58*flank**6)
    thickness*=1+.14*cos(3*t+.089*z)+.069*sin(7*t-.166*z)*cos(t*12)
    # Light pools in the thin glass immediately beneath the retaining bead.
    thickness*=1+.41*exp(-((z-116.9)/1.95)**2)
    a=neck*hem*swell*thickness
    # Grey settle on top. The wipe is thinner in a ragged sweep
    # under the shoulder and heavier in front of each moulded step.
    settle=1/(1+exp((94-w)/5)) * (.154+.38/(1+exp((127-w)/3)))
    sweep=exp(-((w-125+10*cos(4*t))/6.5)**2)
    settle*=1-.86*sweep-.32*sin(6*t)+.18*sin(14*t+z*.09)
    settle+=.17*exp(-((w-123.3)/1.8)**2)
    settle+=.33*exp(-((w-16+1.8*sin(6*t))/5.1)**2)
    return (.0017+a*(.002+.009*sky+.163*light+1.111*hot),
            .012+a*(.061+.226*sky+1.00*light+1.45*hot),
            .008+a*(.015+.088*sky+.036*light+.041*hot),max(0.,min(settle,1.)))


def glass_shader(m):
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF').inputs
    def node(kind,x,y):
        v=nt.nodes.new('ShaderNode'+kind); v.location=(x,y); return v
    tc=node('TexCoord',-1530,-120)
    satin=node('TexNoise',-1260,-100)
    satin.inputs['Scale'].default_value=37
    satin.inputs['Roughness'].default_value=.46
    satin.inputs['Detail'].default_value=6.
    nt.links.new(tc.outputs['Object'],satin.inputs['Vector'])
    def map_value(signal,lo,hi,x,y,a=.23,b=.78):
        s=node('MapRange',x,y)
        s.inputs['From Min'].default_value=a; s.inputs['From Max'].default_value=b
        s.inputs['To Min'].default_value=lo; s.inputs['To Max'].default_value=hi
        nt.links.new(signal,s.inputs[0])
        return s.outputs[0]
    rough=map_value(satin.outputs[0],.024,.167,-840,-90)
    dust=node('TexNoise',-1240,-450)
    dust.inputs['Scale'].default_value=742
    dust.inputs['Detail'].default_value=2
    nt.links.new(tc.outputs['Object'],dust.inputs[0])
    bump=node('Bump',-430,-370)
    bump.inputs['Strength'].default_value=.24
    bump.inputs['Distance'].default_value=.000047
    nt.links.new(dust.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p['Normal'])
    # Small fire-polish waves also interrupt the sharp surface reflections.
    repolish=node('Bump',-704,-475)
    repolish.inputs['Strength'].default_value=.53
    repolish.inputs['Distance'].default_value=.00043
    nt.links.new(satin.outputs[0],repolish.inputs['Height'])
    nt.links.new(repolish.outputs[0],bump.inputs['Normal'])
    nt.links.new(repolish.outputs[0],p['Coat Normal'])

    tint=node('VertexColor',-1260,650)
    tint.layer_name='LAMP_Glass'
    # Longer optical path through the green skin at grazing angles.
    view=node('LayerWeight',-1480,336)
    # Layer Weight Facing is zero at normal incidence.
    fade=map_value(view.outputs['Facing'],1.07,.12,-1100,330,0,.9)
    ripple=map_value(satin.outputs[0],.56,1.40,-838,175)
    mul=node('Math',-594,410)
    mul.operation='MULTIPLY'
    nt.links.new(fade,mul.inputs[0]); nt.links.new(ripple,mul.inputs[1])
    scale=node('VectorMath',-405,517); scale.operation='SCALE'
    nt.links.new(tint.outputs['Color'],scale.inputs[0])
    nt.links.new(mul.outputs[0],scale.inputs['Scale'])
    # The last channel is the fall of dust, modulated once for
    # disturbed patches and again by gritty particles. It dulls the
    # reflected window first, then obscures some of the lighter glass.
    def mix(f,v1,v2,x,y):
        s=node('MixRGB',x,y)
        for slot,v in zip(s.inputs,(f,v1,v2)):
            if isinstance(v,tuple): slot.default_value=(*v,1)
            else: nt.links.new(v,slot)
        return s.outputs[0]
    motes=map_value(dust.outputs[0],.0,1.45,-919,-732,.36,.64)
    patch=map_value(satin.outputs[0],.26,1.56,-634,-741,.30,.67)
    dirt=node('Math',-423,-794)
    dirt.operation='MULTIPLY'
    nt.links.new(patch,dirt.inputs[0]); nt.links.new(motes,dirt.inputs[1])
    coat=node('Math',-179,-760)
    coat.operation='MULTIPLY';coat.use_clamp=True
    nt.links.new(tint.outputs['Alpha'],coat.inputs[0]);nt.links.new(dirt.outputs[0],coat.inputs[1])
    pat=coat.outputs[0]
    nt.links.new(mix(pat,(.011,.105,.029),(.331,.298,.226),66,-550),p['Base Color'])
    nt.links.new(mix(pat,rough,(.72,.72,.72),68,-784),p['Roughness'])
    nt.links.new(map_value(pat,.91,.025,99,-1013,0.,.93),p['Coat Weight'])
    density=map_value(pat,1.,.28,-184,395,0.,1.)
    out=node('VectorMath',59,497);out.operation='SCALE'
    # Diffusion in a layer of deposited grey particles.
    haze=mix(pat,scale.outputs[0],(.068,.105,.057),-162,634)
    nt.links.new(haze,out.inputs[0]);nt.links.new(density,out.inputs['Scale'])
    nt.links.new(out.outputs[0],p['Emission Color'])
    nt.nodes.get('Principled BSDF').location=(380,140)
    nt.nodes.get('Material Output').location=(718,140)
    p['Emission Strength'].default_value=1.1
    p['Coat Weight'].default_value=.9
    p['Coat IOR'].default_value=1.65
    p['Specular IOR Level'].default_value=.91
    p['Specular Tint'].default_value=(.88,.98,.86,1.)
    p['Coat Tint'].default_value=(.957,.995,.987,1.)
    p['Coat Roughness'].default_value=.039
    p['IOR'].default_value=1.74


def lining_shader(m):
    """The hot white glass is blown into a green casing. Where the milk
    glass thins under the flared edge, a ring of jade shows from below.
    Drive both absorption and glow with the same hand-shaped falloff.
    """
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF').inputs
    uv=nt.nodes.new('ShaderNodeTexCoord'); uv.location=(-1050,120)
    z=nt.nodes.new('ShaderNodeSeparateXYZ'); z.location=(-847,172)
    nt.links.new(uv.outputs['Object'],z.inputs['Vector'])
    scale=nt.nodes.new('ShaderNodeMath'); scale.operation='MULTIPLY'
    scale.inputs[1].default_value=6.25
    nt.links.new(z.outputs[2],scale.inputs[0]); scale.location=(-683,177)
    def ramp(target,rows,y):
        n=nt.nodes.new('ShaderNodeValToRGB')
        n.location=(-400,y); n.color_ramp.interpolation='EASE'
        elems=n.color_ramp.elements
        elems.remove(elems[1])
        for i,(t,c) in enumerate(rows):
            el=elems.new(t) if i else elems[0]
            el.position=t;el.color=(*c,1)
        nt.links.new(scale.outputs[0],n.inputs[0])
        nt.links.new(n.outputs[0],p[target])
    ramp('Base Color',[(.0,(.18,.17,.093)),(.042,(.041,.177,.083)),
          (.148,(.020,.139,.056)),(.235,(.302,.326,.147)),
          (.37,(.51,.403,.226)),(.95,(.355,.258,.12))],360)
    ramp('Emission Color',[(0,(.93,.65,.31)),(.048,(.054,.252,.089)),
          (.138,(.024,.487,.128)),(.263,(.763,.58,.23)),
          (.43,(1,.601,.204)),(.94,(.61,.26,.079))],80)
    p['Emission Strength'].default_value=1.2


def shade(root,m):
    glass_shader(m.green)
    rim=m.lip.node_tree.nodes.get('Principled BSDF').inputs
    rim['Coat Weight'].default_value=.89
    rim['Coat Roughness'].default_value=.048
    rim['Coat IOR'].default_value=1.78
    rim['Specular IOR Level'].default_value=.71
    lining=surface("Ivory lining",(.38,.31,.16),.25,0,(1,.65,.287,.88),.19)
    lining_shader(lining)
    b=Batch()
    arc=blown_profile(BELL)
    back=[(r-4.35,z-1.65) for r,z in arc]
    # Keep the narrowest nicks from disappearing between two evenly spaced
    # meridians. Use the same extra samples on the rolled inner bead.
    angles=[i*tau/N_GLASS_STEPS for i in range(N_GLASS_STEPS)]
    for t,w,d in CHIPS[:N_CHIPS]:
        for rel in (0,-1,1,-.46,.58):
            a=(t+rel*w/R)%tau
            if min(abs(v-a)*R for v in angles)>.54:
                angles.append(a)
    angles.sort()
    n=len(angles)
    # Continuous skin with material changes, no light cracks between surfaces.
    path=arc+[(49,H)]+list(reversed(back))+ROLL[:-1]
    b.rings([[wave(a,r,z) for a in angles] for r,z in path],m.green,wrap=True)
    b.slots.extend([lining,m.lip])
    for j in range(len(path)):
        slot=0 if j<len(arc) else (1 if j<2*len(arc)+5 else 2)
        b.ids[j*n:(j+1)*n]=[slot]*n
    ob=b.make('Flashed opaline bell',root)
    attr=ob.data.color_attributes.new(name='LAMP_Glass',type='FLOAT_COLOR',domain='POINT')
    rgba=[]
    for r,z in path:
        for a in angles: rgba.extend(transmission(a,r,z))
    attr.data.foreach_set('color',rgba)
    b=Batch()
    bead=[(R-9.4+1.57*cos(j*tau/9),1.32+1.57*sin(j*tau/9)) for j in range(9)]
    b.rings([[wave(a,r,z) for a in angles] for r,z in bead],m.milk,wrap=True)
    b.ring(m.lip,R-5.95,11.89,1.13,224,6,deform=wave)
    b.ring(m.lip,R-8.17,15.9,.64,224,5,deform=wave)
    b.make('Pulled glass threads',root)


def at_skin(t,z,offset=0):
    """A point on the outside. Use the same arc interpolation as the mesh."""
    for (r0,z0),(r1,z1) in zip(SURFACE,SURFACE[1:]):
        if z0<=z<=z1:
            f=(z-z0)/(z1-z0)
            return wave(t,r0+f*(r1-r0)+offset,z)
    return wave(t,R-5+offset,z)

SURFACE=blown_profile(BELL)


def glass_marks(root,m):
    rng=random.Random(SEED)
    b=Batch()
    fleck=surface('Fused ash',(.09,.124,.051),.41,alpha=.68)
    crackle=surface('Fresh fracture',(.468,.512,.251),.25,0,(.69,.77,.36,.285),.37)
    honey=surface('Amber seed',(.234,.115,.017),.16,0,(.68,.41,.062,.093),.19,.58)
    seed=surface('Bubble edge',(.006,.037,.02),.094,0,(.007,.088,.042,.55),.69,.73)
    glint=surface('Bubble lower rim',(.52,.70,.40),.10,0,(.52,.87,.375,1.42),.9,.79)
    # Little dark seeds in the pot glass, concentrated in eddies.
    for i in range(N_INCLUSIONS):
        t=rng.uniform(-3.49,.06) if i<26 else rng.uniform(.38,pi)
        z=rng.uniform(19,124)
        r=rng.uniform(.41,1.17) if i%6 else rng.uniform(.95,1.51)
        p=at_skin(t,z,.085)
        b.egg(rng.choice([fleck,honey,seed]),p,r,r*rng.uniform(.7,1.68),8,5,xy(1,t+pi/2,rng.uniform(-.32,.21)))
    # Elongated trapped air, broken into a shadowed meniscus and a pale crescent.
    for theta,z,s in [(-2.787,65,3.62),(-2.41,94,3.28),(-2.36,89,1.99),
                (-1.986,57,2.91),(-1.34,52,2.15),(-1.09,119,2.35),(-.701,94,3.14),(-1.917,55,1.42)][:N_BUBBLES]:
        r=at_skin(theta,z).xy.length
        tilt=rng.uniform(-.35,.24)
        def oval(v):
            return at_skin(theta+s*cos(v)/r,z+s*.68*(sin(v)+cos(v)*tilt),.14)
        b.wire(seed,[oval(j*tau/18) for j in range(19)],.52*s**.5,6)
        b.wire(glint,[oval(pi*1.22+j*.155) for j in range(8)],.55*s**.5,6)
    # Small sharp-sided fracture facets, only where the lip is actually chipped.
    for t,w,d in CHIPS[:N_CHIPS]:
        for j in range(3):
            left=t+(j/3-.47)*w*1.97/R
            right=left+rng.uniform(.42,.65)*w/R
            apex=left+(right-left)*rng.uniform(.1,.9)
            h=4.4+d*.48+rng.uniform(-.66,1.6)
            rim=[wave(left,R+.12,3.4),wave(right,R+.24,4.3),
                 wave(apex,R+.11,h),wave(left,R-.11,4.75)]
            b.rings([rim,[p-xy(1.6,t,.58) for p in rim]],crackle if j!=1 or d<3.1 else m.milk,True)
    b.make('Ash seeds, air bubbles and lip spalls',root)


def fall_out(root,m):
    """Spots on the casing. Three small trapped gnats show as
    soft brown shadows in the backed glass near the hot lower fold."""
    rng=random.Random(SEED+24)
    b=Batch()
    resin=surface('Specks under shoulder',(.059,.031,.014),.62,alpha=.80)
    wing=surface('Fly wing cast',(.114,.076,.024),.52,alpha=.56)
    for t,z,n in [(-2.383,77,5),(-1.797,101,4),(-1.615,81,2),(-1.092,61,5),
                  (-2.116,47,2),(-.740,117,4),(-1.846,124,3)]:
        for j in range(n):
            a=t+rng.gauss(0,.065)
            h=z+rng.gauss(0,5.7)
            size=rng.uniform(.67,1.61)
            b.egg(resin,at_skin(a,h,.11),size,size*rng.uniform(.79,1.45),
                  7,4,xy(1,a+pi/2,rng.gauss(0,.5)))
    for t,z,tilt in [(-2.63,43,.75),(-1.178,42,.28),(-1.599,37,-.73)]:
        # Small contrast echo in the milk of an insect on the lining.
        r=at_skin(t,z).xy.length
        def pt(x,h):
            return at_skin(t+(x*cos(tilt)-h*sin(tilt))/r,z+x*sin(tilt)+h*cos(tilt),.1)
        b.wire(resin,[pt(0,h) for h in (-2,-1.35,.3,1.47)],[.55,1.21,1.42,.76],6)
        for sign in (-1.,1.):
            b.wire(wing,[pt(sign*x,h) for x,h in ((.28,.36),(1.63,1.12),(3.55,1.54),(4.4,1.6))],
                   [.47,1.04,.81,.28],5)
            b.wire(resin,[pt(0,-.28),pt(sign*1.83,-.43),pt(sign*2.64,-1.66)],.32,4)
    b.make("Fly marks and three trapped midges",root)


def gilding(root,m):
    """Gilded line folded over the rolled lip. There are long sweeps where
    it's intact and a few little runs of scratching from the clip."""
    b=Batch()
    rng=random.Random(SEED+11)
    # Profile the edges with a soft radius, avoiding tangents broken at each facet.
    for z,w in [(18.9,.83),(23.82,1.26)]:
        t=-2.828
        for d in (.081,.43,.053,.133,.536,.792,.053,.635,.983,1.471,1.116):
            # Arc lengths sum to slightly over one revolution, trim at clip.
            gap=rng.uniform(.007,.047) if d<.22 else rng.uniform(.002,.03)
            u=min(t+d,-2.838+tau)
            if t+gap>=u: break
            n=max(4,math.ceil((u-t)*(55 if t<.14 else 31)))
            points=[]; radii=[]
            for j in range(n+1):
                a=t+gap+(u-t-gap)*j/n
                drift=.206*sin(a*5)+.074*sin(a*16)+.037*rng.random()
                points.append(at_skin(a,z+drift,.40))
                rub=1-.86*max(0,cos(7*a+z*.056))**16*rng.random()
                radii.append(w*rub*(.36+.64*min(1,min(j,n-j)*.73)))
            b.wire(m.gold if d>.07 else m.old,points,radii,6)
            t=u
    b.make('Worn gilt hairlines',root)


def skirt(root,m):
    """The pressed design terminates in a fan of old enamel darts.
    Worn ends of the two gilt filets disappear beneath the patina."""
    b=Batch()
    rng=random.Random(SEED+42)
    enamel=surface('Olive enamel',(.058,.117,.038),.32,.21,coat=.31,alpha=.56)
    straw=surface('Washed ochre enamel',(.715,.492,.165),.29,.26,coat=.37,alpha=.72)
    goldwash=surface('Sienna size below gold leaf',(.45,.18,.035),.33,.39,coat=.36)
    pearl=surface('Milk glass dots',(.356,.339,.124),.21,0,(.496,.621,.177,.35),.58)
    for i in range(16):
        t=-1.693+i*tau/16
        t-=.005*sin(5*t)
        # A pressed spear ending in a pair of fine scrolled strokes.
        drift=.77*sin(3*t)+.58*sin(5*t)
        z=27.5+drift
        for side in (-1,1):
            pts=[(.006,19.3),(.012,14.5),(.023,10.8),(.041,7.8),(.068,5.4),
                 (.104,3.1),(.139,1.6),(.174,.85)]
            path=[at_skin(t+side*dt,z+h,.32) for dt,h in pts]
            widths=[.39,1.37,1.83,1.68,1.62,1.25,1.03,.23]
            if i in (2,10,13) and side==-1:
                path=path[2:-1]; widths=widths[2:-1]
            b.wire(enamel,path,[w*rng.uniform(.77,1.13) for w in widths],5)
            # A second row of small pressed beads in the amber
            # enamel, thinned where the clip or rag has rubbed them.
            if i not in (1,7,12) or side<0:
                for k in range(3):
                    dt=(.053,.077,.111)[k]
                    height=(1.78,1.17,.42)[k]
                    rad=(1.95,1.48,.96)[k]*rng.uniform(.7,1.15)
                    a=t+side*dt
                    b.egg(pearl if k!=1 else goldwash,at_skin(a,z+height,.18),
                          rad,.78*rad,7,4,xy(1,a,1.62))
            if (i+side)%3!=1:
                gilt=[at_skin(t+side*(dt-.005),z+h-.65,1.61) for dt,h in pts[1:6]]
                b.wire(m.gold if i%2 else goldwash,gilt,[.19,.77,.85,.63,.21],5)
        h=rng.uniform(8,11)
        p=[at_skin(t+.0011*sin(j+t),z+1+j*h/4,.26) for j in range(5)]
        b.wire(straw if i%7 else m.old,p,[.84,2.65,2.44,1.41,.28],6)
    b.make("Worn enamel at the foot of the flutes",root)


def lint(root,m):
    b=Batch()
    rng=random.Random(SEED+2)
    dust=surface('Lampblack and lint',(.527,.477,.367),.87,alpha=.65)
    thread=surface('Pale cobweb',(.57,.46,.316),.74)
    # Slight arcs where a rag did not quite reach the shoulder and skirt.
    for j,(t,z,l) in enumerate([(-2.83,14,36),(-2.25,10,54),(-1.43,10,39),
                   (-1.08,14,27),(-1.125,125,31),(-2.45,125,53)][:N_STREAKS]):
        r=at_skin(t,z).xy.length
        for k in range(3):
            path=[]
            a=t+.25*rng.random()*l/r
            stretch=.48+.48*rng.random()
            for n in range(14):
                q=n/13
                h=z+k*.91+(.62+.53*k)*sin(3*q+.41*k+j)+.44*rng.random()
                path.append(at_skin(a+q*l*stretch/r,h,.32))
            b.wire(dust,path,[.18+(.29+1.15*rng.random())*sin(pi*n/13) for n in range(14)],5)
        # A few more specks caught in the groove.
        for k in range(N_DUST_FLECKS):
            a=t+rng.random()*l/r
            p=at_skin(a,z+rng.uniform(-.1,3.6),.17)
            b.egg(rng.choice((dust,thread,dust)),p,rng.uniform(.42,1.22),rng.uniform(.83,1.84),6,4,xy(1,a+pi/2))
    for j in range(N_LINT):
        t=rng.uniform(-3.11,-.32)
        z=rng.choice([9,25,38,130])
        pts=[at_skin(t+.0073*k,z+1.07*sin(k*1.1+j)+.38*k,.29+1.15*sin(k*pi/8)) for k in range(9)]
        b.wire(thread if j%3 else m.flax,pts,[.18,.32,.47,.53,.62,.46,.39,.28,.19],5)
    b.make('Clinging fibres and wiping tracks',root)


def pressure_crack(root,m):
    """Old fissure at the side with the replaced screw. A few faces of
    the break catch light from the inner glass, most stay quite dark."""
    b=Batch()
    crease=surface('Dirt in stress crack',(.031,.027,.014),.47,alpha=.89)
    frost=surface('Exposed milk glass',(.534,.621,.341),.27,0,(.47,.668,.178,.47),.29,.61)
    def stroke(pts,width):
        path=[]
        for (t,z),(u,h) in zip(pts,pts[1:]):
            n=1+int(abs(z-h)*1.3)
            for i in range(n):
                a=i/n
                path.append(at_skin(t+a*(u-t),z+a*(h-z),.16))
        path.append(at_skin(*pts[-1],.16))
        n=len(path)
        b.wire(crease,path,[width*(1-.87*k/n) for k in range(n)],6)
        for k in range(3,n-4,13):
            b.wire(frost,[p+xy(.53,-2.30) for p in path[k:k+5]],width*.55,5)
    stroke([(-.806,148.4),(-.83,144),(-.81,140),(-.862,137.6),(-.906,132.1),
           (-.932,130),(-.953,125),(-.952,123.2),(-.964,121.8),(-.968,118.4),
           (-1.01,115.5),(-1.062,108.1),(-1.063,106),(-1.086,103),
           (-1.115,97),(-1.11,94.9),(-1.134,87)],1.11)
    stroke([(-.968,118.6),(-.939,116),(-.936,113.8),(-.86,110),(-.822,104.7)],.62)
    b.make('Hairline beneath replacement fastener',root)


def strain_clip(root,m):
    """A thin clamping band and the loose copper tail of an old binding."""
    b=Batch()
    b.drum(m.dark,9.22,246,251,.67,26)
    b.ring(m.gold,8.91,249,.56,26,6)
    t=-2.13
    b.drum(m.tin,3.36,-1,3.2,.6,16,p=xy(8.34,t,248.86),axis=xy(1,t))
    slot(b,m,xy(11.52,t,248.86),xy(1,t),3.52,.51)
    # Several laps wound round by hand with the tail twisted back into the tape.
    copper=surface('Dark copper lashing',(.572,.162,.052),.26,.69)
    arc=[xy(8.84+.26*cos(j*.57),j*tau/24-1.03,366+.098*j+.52*sin(j*.24)) for j in range(84)]
    b.wire(copper,arc,1.13,7)
    b.wire(copper,[arc[0],xy(8.9,-1.03,366),xy(8.8,-1.32,364),xy(7.76,-1.63,363),xy(7.1,-1.59,365)],.64,6)
    # A worn lead ferrule and cotter securing the insulated sleeve.
    b.drum(m.tin,8.22,357.1,362.43,.81,18)
    b.ring(m.dark,8.1,359.22,.63,20,5)
    b.egg(copper,xy(8.18,-1.437,360.1),2.1,1.37,9,5,xy(1,-1.437))
    b.make('Binding and screw clamp',root)


def frosted_globe(m):
    """Warm falloff at the edge of the acid-etched glass. The filament is
    a real coil behind this layer and the two coverage passes are thin."""
    tree=m.node_tree
    p=tree.nodes.get('Principled BSDF').inputs
    view=tree.nodes.new('ShaderNodeLayerWeight')
    view.location=(-788,156)
    gel=tree.nodes.new('ShaderNodeValToRGB')
    gel.location=(-535,242)
    ramp=gel.color_ramp
    ramp.interpolation='B_SPLINE'
    ramp.elements[0].color=(1,.578,.236,1)
    ramp.elements.new(.38).color=(1,.507,.152,1)
    ramp.elements.new(.75).color=(.66,.276,.089,1)
    ramp.elements[3].color=(.331,.113,.036,1)
    tree.links.new(view.outputs['Facing'],gel.inputs[0])
    tree.links.new(gel.outputs[0],p['Emission Color'])
    p['Emission Strength'].default_value=6.24
    # Fine acid etching breaks up the sharpest reflected edges.
    coords=tree.nodes.new('ShaderNodeTexCoord');coords.location=(-1160,-142)
    noise=tree.nodes.new('ShaderNodeTexNoise');noise.location=(-890,-131)
    noise.inputs['Scale'].default_value=384
    noise.inputs['Detail'].default_value=2
    tree.links.new(coords.outputs['Object'],noise.inputs[0])
    rough=tree.nodes.new('ShaderNodeMapRange');rough.location=(-402,-116)
    rough.inputs[3].default_value=.082
    rough.inputs[4].default_value=.426
    tree.links.new(noise.outputs[0],rough.inputs[0])
    tree.links.new(rough.outputs[0],p['Roughness'])


def bulb(root,m):
    frosted_globe(m.globe)
    # Mushroom envelope and moulded neck. The metal starts up inside the cap.
    b=Batch()
    rad=45.5
    b.turn(m.globe,[(rad*cos(a),rad*sin(a)) for a in [-1.564+i*.116 for i in range(21)]]+
         [(29.4,34),(25.5,37.7),(22,41.6),(19,46),(17.6,50),(17,56),(16,59)],64,caps=True)
    b.ring(m.globe,17,53,.89,42,6)
    # Clear pinch stem and exhaust pip inside the bulb.
    b.turn(m.stem,[(2,1),(4,2.5),(5.1,5),(4.65,7.7),(3,11),(3.2,30),(4.7,33),
             (6.7,34),(7.7,37),(9,43),(14.5,51),(15,56)],20,caps=True)
    b.make('Warm blown bulb',root,BULB)
    b=Batch()
    # Three fine refractory wire stays. Two lead-ins meet the filament ends.
    angles=[-2.83+4.92*j/(N_SUPPORTS+1) for j in range(N_SUPPORTS+2)]
    for j,a in enumerate(angles):
        p=xy(20,a,-17)
        if j in (0,N_SUPPORTS+1):
            b.wire(m.iron,[xy(6,a,52),xy(6,a,30),xy(9.5,a,19),xy(14,a,12),p],.52,6)
        else:
            b.wire(m.tin,[xy(1,a,6),xy(9,a,3),xy(19,a,-11),p,xy(20.8,a,-18),xy(21.5,a,-17)],.36,6)
    spans=72*(N_SUPPORTS+1)
    b.wire(m.wire,[xy(20+.78*cos(tau*i/6),angles[0]+(angles[-1]-angles[0])*i/spans,
                  -17+sin(i*tau/6)*.78-1.43*sin(i*pi/72)**2) for i in range(spans+1)],.214,5)
    b.make('Pinch leads and helical tungsten',root,BULB)


def socket(root,m):
    b=Batch()
    b.drum(m.dark,15.2,87,110,n=28)
    b.wire(m.tin,[xy(15.8,u*tau/16,87+u*.246) for u in range(53)],1.34,7)
    b.turn(m.old,[(15.7,98),(23.4,98),(25.1,99.3),(25.6,101),(24,105),
                  (24,134),(27,138),(27.5,144),(25,146)],40,caps=True)
    b.ring(m.gold,24.6,103,1.36,36)
    b.ring(m.dark,24,111,.65,36)
    b.ring(m.gold,24,128,.67,36)
    b.drum(m.iron,34.2,139,146.5,n=20)
    b.turn(m.china,[(32,143),(37,144),(39,147),(39,152),(36,158),(32,161),
                    (31,165)],42,caps=True)
    b.ring(m.china,38,147,2.2,42)
    b.ring(m.china,38,152,2.2,42)
    b.ring(m.dark,37,157,1.28,40)
    # The drawn shell is green around the original switch retainer.
    for i in range(9):
        a=-1.22+.2*sin(i*9)
        b.egg(m.verdigris,xy(23.94,a,109+1.45*i),2.7+sin(i),.48,9,6,xy(1,a))
    b.make('Brass and glazed porcelain socket',root)
    b=Batch()
    a=-2.84
    p=Vector((0,0,122))
    axis=xy(1,a)
    kw=dict(p=p,axis=axis)
    b.drum(m.dark,13.2,20,28,1.6,24,**kw)
    b.drum(m.old,10.1,26,72,.9,24,**kw)
    b.drum(m.iron,10.3,58,62,.5,24,**kw)
    b.drum(m.switch,12.1,62,67,1.3,24,**kw)
    def cut(t,r,z): return xy(r+.50*cos(28*t),t,z)
    b.turn(m.gold,[(11.4,30),(12.5,32),(12.5,41),(11.4,42)],56,caps=True,deform=cut,**kw)
    b.drum(m.old,12.2,70,90,2.6,24,**kw)
    b.ring(m.gold,9.2,89.5,1.12,24,7,**kw)
    b.egg(m.dark,p+90*axis,7.7,1.32,20,7,axis)
    pivot=p+80.4*axis-9*Z
    b.drum(m.gold,5.4,-1.25,5,.9,20,p=pivot)
    b.make('Milled pull switch',root)
    return pivot


def pull_chain(root,m,p):
    # Little brass return eye on a hand-bent rim clip. Pulling straight
    # down still operates the side switch. Only the free lower run swings.
    b=Batch()
    a=-2.822
    eye=xy(177,a,11.2)
    around=xy(1,a+pi*.5)
    rod=[(177.1,14.3),(189,13),(199,9),(205,5),(206,1),(208,-2),(214,-2),
         (218,-.6),(220,2.9),(219.8,7),(216,11.1),(212.2,13.3),(210.3,17.6)]
    for side in (-1,1):
        b.wire(m.old,[xy(r,a,z)+around*(side*3.13) for r,z in rod],1.89,7)
    b.wire(m.old,[xy(210,a,17.5)+around*j for j in [-3.13,0,3.13]],1.83,8)
    b.ring(m.gold,4.16,0,1.58,26,8,p=eye)
    b.drum(m.dark,5.63,1,5,.94,22,p=eye)
    b.egg(m.gold,xy(219.9,a,5),4.01,1.83,15,7,xy(1,a))
    # Beads are captured on a continuous fine brass wire.
    free_count=N_FREE_BALLS
    top_count=N_BALLS-free_count
    b.wire(m.dark,[p,eye],.72)
    for i in range(top_count):
        pos=p+(eye-p)*((i+.5)/top_count)
        b.egg(m.gold if i%5 else m.old,pos,2.28,2.17,9,6)
    b.make('Chain guide and fixed run',root)
    hinge=obj('Pull pivot',parent=root,pt=eye)
    b=Batch()
    pitch=6.03
    for i in range(free_count):
        pos=-Z*(4.14+pitch*i)
        b.egg(m.gold if i%4 else m.old,pos,2.76,2.57,12,8)
    b.wire(m.dark,[(0,0,0),(0,0,-39)],.94,8)
    b.make('Free run of beaded chain',hinge)
    b=Batch()
    def facets(t,r,z):
        return xy(r+.72*cos(10*t)*(1-abs(z+154)/18),t,z)
    b.turn(m.switch,[(1.6,-170),(5.4,-169.6),(7.9,-168),(9,-165),(9.3,-160),(8.4,-156),
                (6.3,-151),(5.1,-147),(5,-141),(4,-138)],40,caps=True,deform=facets)
    b.drum(m.old,5.92,-143,-136,1.02,24)
    # The bone-coloured insulating collar separates the pull from
    # its brass chain. The silver band is a repair to the resin.
    b.turn(m.china,[(6.28,-151),(7.19,-150.1),(7.68,-148.3),(6.93,-146.8),
                    (6.16,-145),(6.47,-143.3),(7.28,-142.1),(6.86,-141.1),(5.38,-140.8)],
                    26,caps=True)
    b.ring(m.gold,7.04,-150.44,.87,24,6)
    b.ring(m.tin,9.08,-158.74,1.16,32,6)
    b.ring(m.dark,5.1,-140,.63,24,6)
    b.ring(m.gold,8.98,-164,.82,32,6)
    b.ring(m.old,9.18,-160.78,.47,32,6)
    b.ring(m.dark,6.48,-151.47,.52,32,6)
    b.egg(m.tin,(0,0,-169.24),3.2,1.52,16,6)
    b.make('Bakelite acorn',hinge,(0,0,101))
    # Lag in the hanging pull plus a shorter damped oscillation on its own pivot.
    for f in KEYS:
        t=(f-CROSS)*tau/PERIOD
        h=(f-CROSS)*tau/PULL_PERIOD
        hinge.rotation_euler=(.046*sin(h+.8)*exp(-.006*f),.068*(sin(t-.83)-sin(t))
                                +.102*sin(h-1.8)*exp(-.005*f),.33*sin(t*.63-.2))
        hinge.keyframe_insert('rotation_euler',frame=f)

# Mechanical fittings. The profile direction is toward the head of each fastener.
def slot(b,m,p,axis,r,angle):
    # The two lobes of a slotted screw wrap over a darkened cut.
    axis=Vector(axis).normalized()
    p=Vector(p)
    turn=Z.rotation_difference(axis)
    def at(x,y,z):
        return p+turn@Vector((x*cos(angle)-y*sin(angle),x*sin(angle)+y*cos(angle),z))
    b.drum(m.iron,r*.86,-2,0,.35,n=18,p=p,axis=axis)
    for side in (-1,1):
        rows=[]
        for scale,z in ((.98,-.61),(1,.46),(.93,1.34),(.86,1.57)):
            points=[]
            for i in range(10):
                t=.151+i*(pi-.302)/9
                points.append(at(side*r*scale*cos(t),side*r*scale*sin(t),z))
            rows.append(points)
        b.rings(rows,m.tin if r>6 else m.gold,True)


def thumbscrews(root,m):
    b=Batch()
    for j in range(N_THUMB):
        t=-2.90+j*tau/N_THUMB
        replacement=j==1
        p=xy(56.5,t,157.2)
        axis=xy(1,t,.015 if not replacement else -.052)
        kw=dict(p=p,axis=axis)
        # Soldered boss, garnet fibre washer and a proud thread at the newer head.
        b.drum(m.dark,7.4,-3,5,1.1,22,**kw)
        b.drum(m.old,5.4,4.6,9,.55,6,**kw)
        b.drum(m.switch if replacement else m.gold,6.5,8.6,10.5,.33,24,**kw)
        b.drum(m.tin if replacement else m.old,3.64,6,15.3,.35,18,**kw)
        if replacement:
            b.wire(m.iron,[p+axis*(10+4.7*k/42)+xy(1,t+pi/2)*3.65*cos(k*tau/14)+Z*3.65*sin(k*tau/14) for k in range(43)],.30,5)
            b.drum(m.tin,8.63,14.3,16,1,24,**kw)
            slot(b,m,p+axis*16,axis,8.47,.56)
        else:
            def grip(a,r,z): return xy(r+.46*cos(24*a),a,z)
            b.turn(m.old,[(6,12),(8,13),(8.2,14),(8.2,18),(7,19)],48,caps=True,deform=grip,**kw)
            b.ring(m.gold,6.95,18.8,.57,32,6,**kw)
            b.egg(m.gold,p+axis*19,5.55,1.7,18,6,axis)
    b.make('Two knurled thumbs and an odd screw',root)


def pierced_band(root,m):
    """Nine radiused holes in the heat discoloured metal, with folded returns.
    A little warm opal is visible behind them, brighter towards the bottom.
    """
    b=Batch()
    vent=surface('Warm leak at vents',(.64,.44,.19),.39,0,(1,.51,.153,.86))
    tree=vent.node_tree
    z=tree.nodes.new('ShaderNodeSeparateXYZ')
    co=tree.nodes.new('ShaderNodeTexCoord')
    tree.links.new(co.outputs['Object'],z.inputs[0])
    co.location=(-960,170); z.location=(-720,140)
    fade=tree.nodes.new('ShaderNodeMapRange')
    fade.location=(-451,142)
    fade.inputs[1].default_value=.188
    fade.inputs[2].default_value=.203
    fade.inputs[3].default_value=1.84
    fade.inputs[4].default_value=.21
    tree.links.new(z.outputs[2],fade.inputs[0])
    tint=tree.nodes.new('ShaderNodeVectorMath')
    tint.operation='SCALE'; tint.location=(-231,-110)
    tint.inputs[0].default_value=(1,.482,.116)
    tree.links.new(fade.outputs[0],tint.inputs['Scale'])
    tree.links.new(tint.outputs[0],tree.nodes.get('Principled BSDF').inputs['Emission Color'])
    # A slight difference in the standoff between the inner cap
    # and the stamping leaves one vent lit more strongly than the next.
    b.drum(vent,25,184,211,2,48)
    b.wire(m.heat,[xy(26.66,-2.39,187),xy(26.73,-2.39,196),xy(26.43,-2.45,203)],1.28,7)
    radius=31.65; z=196.1
    # Work in a flat development, roll onto cylinder afterwards.
    def place(u,v,r=radius):
        return xy(r,angle+u/radius,z+v)
    for j in range(N_VENTS):
        angle=-1.86+j*tau/N_VENTS
        w=pi*radius/N_VENTS
        outer=[]; slot=[]; dark=[]; inside=[]
        for k in range(24):
            t=k*tau/24
            u,v=cos(t),sin(t)
            d=max(abs(u),abs(v))
            outer.append(place(w*u/d,10.45*v/d))
            x=5.05*u; y=6.86*v
            stain=(.21+.07*sin(3*t+j)+.15*sin(2*t-j)) if j in (0,1,7,8) else 0
            slot.append(place(x*(1.23+stain),y*(1.21+.46*stain)))
            dark.append(place(x,y,radius-.4))
            inside.append(place(x*.95,y*.96,radius-1.92))
        mat=m.heat if j in (0,1,7,8) else m.old
        # Surface normal points outward, toward a viewer at the front.
        b.rings([outer,slot],m.old)
        b.rings([slot,dark],mat)
        b.rings([dark,inside],m.dark)
        # The rolled edges of the openings have lost some of their lacquer.
        if j in (0,1,7,8):
            b.wire(m.gold,[place(5.41*cos(.2618*k),7.18*sin(.2618*k),radius+.14)
                            for k in range(12+j%4,24-j%3)],.62,5)
    b.ring(m.gold,radius,185.86,2.1,72,8)
    b.ring(m.dark,radius,206.2,1.62,72,8)
    data=b.make('Pierced cooling chimney',root).data
    # Unify sheet normals across the joints in the cylindrical development.
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
    bm.to_mesh(data)
    bm.free()
    data.update()


def flute(t,r,z):
    # Pressed flutes and scalloped hem of the brass fitter.
    u=cos(N_RIBS*t+.28)
    amount=exp(-((z-172)/8.8)**2)
    low=min(1,max(0,(162-z)/11))
    return xy(r+(.92*u+.76)*low+amount*(2.82*u+.70*cos(2*N_RIBS*t+.56)),t,
              z-2.7*u*low+amount*u*.72)


def fitter_wear(root,m):
    b=Batch()
    shellac=surface('Aged amber varnish',(.706,.221,.044),.23,.26,coat=.74,alpha=.96)
    # The shellac thickened and dripped when the shade was revarnished.
    for i,t in enumerate((-2.24,-1.373)):
        path=[flute(t+.008*sin(j*.97),r+.60,z) for j,(r,z) in enumerate([
              (50,172),(54,169),(56.8,166),(58,164),(58.3,161),(58.9,157),(59.2,154.1)])]
        if i: path=path[1:-1]
        b.wire(shellac,path,[.86+1.15*(k/(len(path)-1))**3 for k in range(len(path))],7)
        b.egg(shellac,path[-1],2.37,3.06,11,6)
        b.wire(m.gold,[p+xy(1.63,t-.61) for p in path[1:]],.73,5)
    # Three rubbed-through shoulders with shorter circular wiping scratches.
    polished=surface('Bare yellow alloy',(.893,.63,.276),.213,.45)
    for r,z,t,length in [(62,149.7,-2.49,.72),(58.7,162.18,-1.61,.75),(35.4,181.24,-2.6,1.67)]:
        for j in range(3):
            path=[]
            for k in range(21):
                u=t+.043*j+k/20*length*(1-.14*j)
                p=flute(u,r+.29*cos(4*u)+1.51,z-.64+j*.58+.13*cos(9*u))
                path.append(p)
            b.wire(polished,path,[.076+sin(k*pi/20)**.65*(.83+.31*cos(k+j)) for k in range(21)],5)
    # Die stroke catches reflected colour from below. One was lost to a dent.
    for i in range(N_RIBS):
        if i==9: continue
        t=(i*tau-.28)/N_RIBS
        b.wire(m.gold,[flute(t,r+.34,z) for r,z in [(57.1,165.4),(56.8,166),(54,169),
                  (50,172),(45.5,175),(40,177),(36,179)]],[.41,.76,1.23,1.56,1.48,.83,.39],8)
    b.make('Rubbed die crests and runs of lacquer',root)


def keeper(root,m):
    """A single improvised phosphor-bronze spring under the zinc head
    holds the cracked side of the shade. Its turned toe catches the bead."""
    b=Batch()
    a=-2.90+tau/3
    body=surface("Brushed spring bronze",(.61,.279,.071),.36,.57)
    finish_surface(body,(.265,.092,.039),(.76,.47,.202),(.205,.45),83,turning=True)
    # Crown screw and a ragged, creased strap, rounded over at both sides.
    hinge=xy(68.7,a,156.7)
    b.ring(body,8.03,0,2.36,n=25,s=6,p=hinge,axis=xy(1,a))
    cross=[(-.92,-1),(.92,-1),(1,-.5),(1,.61),(.89,1),(.17,1),(.00,1.42),
           (-.17,1),(-.89,1),(-1,.61),(-1,-.5)]
    rows=[]
    path=[(68.6,155,7.92),(68.9,151,7.83),(70.5,149,7.63),(74,147.4,7.24),
          (82.8,143.3,6.6),(92.6,136.7,6.52),(99.8,128.6,6.49),
          (103.8,124,6.35),(105,121.8,6.16),(104.85,120.2,5.86),
          (103.68,119.2,5.73),(103.42,117.6,5.64),(105.2,116.7,5.2)]
    for i,(r,z,w) in enumerate(path):
        dr=path[min(i+1,len(path)-1)][0]-path[max(0,i-1)][0]
        dz=path[min(i+1,len(path)-1)][1]-path[max(0,i-1)][1]
        angle=a+i*.008
        tangent=xy(1,angle+pi/2)
        normal=xy(-dz,angle,dr).normalized()
        rows.append([xy(r,angle,z)+w*u*tangent+(.92*v+.21*sin(i+u*4))*normal
                     for u,v in cross])
    b.rings(rows,body,True)
    b.wire(m.gold,[r[6] for r in rows],[.6+.33*sin(i*.69) for i in range(len(rows))],5)
    b.wire(m.dark,[r[3] for r in rows[2:]],.54,5)
    # Red fibre pad between the glass and the retaining strap.
    b.wire(m.switch,[xy(103.33,a+.062+u*.081,122.35) for u in (-1,0,1)],1.96,7)
    # Two tiny hammer heads seize the split tongue.
    for i in (4,7):
        normal=xy(1,a+.05,1.12 if i==4 else .52)
        b.egg(m.tin,rows[i][6],2.48,1.84,11,5,normal)
    b.make("Single spring keeper and pad",root)


def louvres(root,m):
    """Lanced upsets on the spun cover. Each little hood is turned
    out over a darker slot, the light inside catching the chamfer."""
    b=Batch()
    leak=surface("Heat slot leak",(.27,.137,.047),.36,0,(1,.476,.113,.62))
    patina=surface("Roasted copper",(.314,.094,.037),.54,.31)
    rng=random.Random(SEED+109)
    for i in range(N_RIBS):
        t=((i+.5)*tau-.28)/N_RIBS
        k=rng.uniform(.63,1.18)
        edge=[];top=[];bottom=[];inset=[]
        for j in range(11):
            u=j/10
            c=t+.119*(2*u-1)
            crown=max(.052,sin(u*pi))**.74
            bottom.append(flute(c,56.84+.76*crown,166.25))
            edge.append(flute(c,56.84+1.25*crown,166.25+3.32*k*crown))
            inset.append(flute(c,56.84+1.2*crown,166.25+.7*k*crown))
            top.append(flute(c,56.87-5.9*crown,166.3+5.94*crown))
        b.rings([bottom,inset],m.dark,open_strip=True)
        b.rings([inset,edge],leak if i not in (1,6,10) else patina,open_strip=True)
        b.rings([edge,top],m.old if i%4 else patina,open_strip=True)
        b.wire(m.gold if i%3 else m.old,edge,[.35+.83*sin(pi*j/10) for j in range(11)],5)
    # Corrosion around the seam, where rain ran down the flex into the socket.
    for j in range(21):
        a=-2.42+rng.gauss(0,.084)
        h=rng.uniform(184,201)
        r=31.6 if h>187 else 33.35
        if abs(a+2.56)<.146 and abs(h-196)<6.4: continue
        b.egg(m.verdigris,xy(r,a,h),rng.uniform(1.12,3.43),.74,8,4,xy(1,a))
    b.make('Stamped louvers and socket corrosion',root)


def fitter(root,m):
    b=Batch()
    # The green glass can be seen through the scallops under the metal hem.
    collar=surface('Glowing shoulder bead',(.122,.272,.105),.15,0,(.626,.692,.215,.84),.52)
    b.ring(collar,57.1,148.15,2.23,96,9)
    b.turn(m.old,[(54,150),(58,149),(61,149),(62,150),(61.5,151.7),(59.2,153.4),
            (58.9,157),(58.3,161),(58,164),(56.8,166),(54,169),(50,172),
            (45.5,175),(40,177),(36,179),(33,181.4),(32.5,184),(32,186)],
            N_RIBS*10,wrap=False,deform=flute)
    b.ring(m.gold,61.57,149.88,1.71,130,8,deform=flute)
    b.ring(m.dark,58.87,162,1.47,104,7,deform=flute)
    b.ring(m.gold,57.48,165,1.06,104,6,deform=flute)
    b.ring(m.gold,34.62,181.2,1.99,96,8)
    b.drum(m.dark,32.5,181.5,186,1.45,64)
    # Upper screw-in cap and the porcelain bushing of the new flex.
    b.turn(m.old,[(30.6,205),(33.4,206.4),(34.8,208),(34.6,210),(33.4,211.5),
            (31.5,212.7),(30,214),(27.2,218.3),(25,220),(19,221),(18,222)],62,caps=True)
    b.ring(m.gold,33.55,210.2,1.65,60)
    b.drum(m.dark,21,221,225,.87,12)
    # Fibre insulating washer at the foot of the porcelain gland.
    b.drum(m.switch,23.45,220,223.4,.73,28)
    b.ring(m.gold,21.62,224.07,1.18,30,6)
    b.turn(m.china,[(14,224),(15,226),(15,235),(13,238),(9,238.7)],40,caps=True)
    b.ring(m.china,14.56,228.4,2.37,40)
    b.ring(m.china,14.38,233.7,2.4,40)
    b.drum(m.iron,10,238,247,.88,8)
    b.ring(m.old,9.9,245,.73,28)
    # Broad unmatching knurled cable grip, pierced for tightening.
    b.drum(m.gold,10.66,239.8,243,.54,14)
    b.wire(m.old,[(7,-2,241),(13,-3,241),(16,-4,244),(18,-4,246),
            (21,-4,245),(22,-4,242),(20,-4,239),(17,-4,238),
            (14,-4,239.5),(9,-3,241)],1.39,6)
    # Peened fixings around the upper and lower flanges.
    for i in range(N_PEENS_PER_ROW):
        t=tau*i/N_PEENS_PER_ROW-.348
        p=xy(29,t,216.30)
        b.egg(m.tin if i==5 else m.gold,p,3.36,2.35,14,7,xy(1,t,.62))
    for i in range(N_PEENS_PER_ROW):
        t=tau*i/N_PEENS_PER_ROW-.03
        b.egg(m.gold,flute(t,59.3,157.1),2.65,1.91,12,6,xy(1,t))
    # The lip of the old white insulator is bruised and darkened
    # above a narrow surviving line of fired cobalt glaze.
    cobalt=surface('Bleeding cobalt',(.016,.049,.102),.23,coat=.32)
    b.ring(cobalt,15.35,231.18,.92,38,5)
    b.wire(m.dark,[xy(14.97,-2.18,237),xy(16.42,-2.18,234.6),
            xy(16.45,-2.33,233),xy(16.07,-2.29,230),xy(16.94,-2.37,228),
            xy(16.48,-2.52,226.71)],.76,5)
    b.make('Stamped brass crown',root)
    pierced_band(root,m)
    fitter_wear(root,m)
    thumbscrews(root,m)
    keeper(root,m)
    louvres(root,m)

# The flex rises over the fixed sheave, runs under the return on the weight,
# and is anchored back at the rose. All heights below are above the lamp lip.
TOP_AXLE=Vector((73,0,DROP-232))
WEIGHT_AXLE=Vector((110,0,675))
TOP_WHEEL,RETURN_WHEEL=73,36
SHADE_ORIGIN=Vector(base.SHADE)*1000


def ceiling_rose(m):
    b=Batch()
    b.turn(m.china,[(77,-48),(80,-47),(82,-44),(83,-39),(84,-30),
           (85,-26),(88,-23),(92,-21),(94,-19),(96,-16),(96,-6),
           (95,-4),(93,-3),(92,-2),(92,-.005)],40,caps=True)
    b.ring(m.dark,95,-8,1.43,40,6)
    for i in range(N_ROSE_RIDGES):
        b.ring(m.china,83.6+i*1.2,-43+i*5.3,3.06,36,6)
    b.drum(m.old,27,-55,-47,1.3,48,p=(53,0,0))
    b.drum(m.dark,21,-62,-54,1,8,p=(53,0,0))
    b.drum(m.old,14,-70,-60,1.3,36,p=(53,0,0))
    for a in (-1.64,1.64,pi):
        p=xy(62,a,-50)
        b.drum(m.iron,8.2,-1,2,n=24,p=p)
        slot(b,m,p-Z, -Z,6.57,a+.68)
    # Two interlocking eyes, the lower one bent open below.
    b.ring(m.dark,18.5,0,4.3,40,9,p=(53,0,-84),axis=X)
    crown=[(53+12.2*cos(a),0,-106.2+12.2*sin(a)) for a in [pi+.54-i*.211 for i in range(21)]]
    crook=[(73+12.3*cos(a),0,-120.1+12.3*sin(a)) for a in [pi-.29+i*.218 for i in range(17)]]
    b.wire(m.old,crown+crook,4.2,10)
    b.egg(m.old,crook[-1],4.21,4.6,12,7)
    # Strain relief on the returning leg.
    b.wire(m.silk,[(74,0,-225),(70,18,-174),(51,24,-144),(28,15,-114),(15,3,-92),(10,0,-73)],5.36,10)
    b.drum(m.old,15,-58,-48,n=24,p=(10,0,0))
    b.turn(m.silk,[(6,-86),(7.8,-85),(10,-71),(11,-66),(11.6,-57)],24,caps=True,p=(10,0,0))
    for i in range(3):
        b.ring(m.iron,7.9+1.13*i,-81+7*i,1.15,24,6,p=(10,0,0))
    b.make('Ceiling rosette, hook and return gland',None,Vector(base.HOOK)*1000)


def sheave(m,parent,centre,r,upper):
    # A grooved wheel with a substantial axle and a strap bearing on both sides.
    b=Batch()
    direction=1 if upper else -1
    at=dict(axis=Y)
    n=36 if upper else 56
    b.turn(m.old,[(r-13,-8),(r-11,-10),(r+1,-10),(r+3,-9),(r+3,-7),(r,-6),
          (r-4,-4.5),(r-5.25,-2),(r-5.4,1),(r-4,4.5),(r,6),(r+3,7),
          (r+3,9),(r+1,10),(r-11,10),(r-13,8)],n,wrap=True,**at)
    for s in (-1,1):
        b.ring(m.gold,r+.6,10*s,1.54,n,7,**at)
        b.ring(m.dark,r-10.2,9.45*s,1.56,n,7,**at)
    b.drum(m.dark,14.8,-13.5,13.5,1.4,28,**at)
    for j in range(N_SPOKES):
        a=.26+tau*j/N_SPOKES
        v=Vector((cos(a),0,sin(a)))
        b.wire(m.old,[v*11,v*(.47*r),v*(r-12)], [5.55,4.22,5.6],10)
    # Forged strap, clear of the moving groove.
    for s in (-1,1):
        p=Y*18.5*s
        b.drum(m.old,13.22,-4.5,3,1.1,30,p=p,axis=Y*s)
        b.drum(m.iron,9.8,3,5,.67,28,p=p,axis=Y*s)
        b.drum(m.gold,8.65,4.8,7,.55,8,p=p,axis=Y*s)
        slot(b,m,p+s*Y*7,Y*s,5.51,.8)
        up=Z*direction
        # Flattened steel strap with a taper and a bend around the rim.
        rows=[]
        for dz,y,w,d in [(5,18,9,3.5),(14,18,6,3.85),(r-2,18,5,3.65),
                         (r+9,17,5,3.65),(r+14,13,5,3.64),(r+16,7,5.6,3.25),(r+16,-.05,5.6,3.25)]:
            pt=up*dz+Y*y*s
            a=max(0,min(1,(dz-r-4)/12))*pi/2
            v=cos(a)*Y+sin(a)*up*s
            rows.append([pt+w*X*cos(tau*i/12)+d*direction*v*sin(tau*i/12) for i in range(12)])
        b.rings(rows,m.dark,True)
        b.egg(m.gold,p+up*(r-2)+Y*s*3.4,2.88,1.68,12,6,Y*s)
    b.drum(m.old,6.26,-2,2,1,14,p=Z*(direction*(r+16)))
    if not upper:
        # A broad yellow bearing washer and a bent retaining pin,
        # installed from the street side of the pulley.
        b.ring(m.gold,11.18,-21.5,1.42,28,6,**at)
        pin=[(13,-21,-1),(15,-22,2),(19,-22,3),(21,-22,2),
             (22,-22,-1),(21,-22,-4),(18,-22,-5),(15,-22,-3),
             (11,-21,-2),(7,-21,-2)]
        b.wire(m.tin,pin,1.13,6)
        b.egg(m.gold,(0,-22,-25),4.66,2.33,16,6,-Y)
        b.wire(m.old,[(-2.2,-20.77,-11),(-3.1,-21.6,-24),(-3,-21.34,-38)],1.,6)
        b.wire(m.gold,[(2.2,-20.77,-11),(3.1,-21.6,-24),(3,-21.34,-38)],.82,6)
    # Rotate this eye to interlock with the flat hook.
    eye=Batch()
    eye.ring(m.dark,9.4,0,3.33,32,8,p=Z*(direction*(r+24.8)),axis=X)
    eye.make('Upper clevis eye' if upper else 'Lower clevis eye',parent,centre)
    b.make('Brass crown pulley' if upper else 'Spoked return pulley',parent,centre)


def weight_transfer(m,parent):
    # An imperfectly centred pottery size mark. Follow the actual flute heights.
    b=Batch()
    blue=surface('Petrol blue transfer',(.024,.068,.095),.19,coat=.34)
    oldblue=surface('Fired blue worn thin',(.15,.24,.25),.31,coat=.25)
    def point(x,y):
        a=-1.85+x/37
        z=-166+y+.042*x
        diam=[(38.52,-184),(37.66,-172),(35.2,-160),(31.2,-149),(25.7,-139)]
        for (r0,z0),(r1,z1) in zip(diam,diam[1:]):
            if z0<=z<=z1:
                r=r0+(r1-r0)*(z-z0)/(z1-z0)
                return xy(r+1.27*exp(-((z+171)/40)**2)*cos(12*a-.3)+.04,a,z)
        return xy(32,a,z)
    def line(points,r=.85,mat=blue):
        path=[]
        for (x,y),(u,v) in zip(points,points[1:]):
            n=1+int(math.hypot(u-x,v-y)/2.5)
            path.extend(point(x+(u-x)*j/n,y+(v-y)*j/n) for j in range(n))
        path.append(point(*points[-1]))
        b.wire(mat,path,r,6)
    # N° 4, drawn as strokes instead of a font.
    line([(-18,-7),(-18,7.5),(-9,-7),(-9,7.5)],1.13)
    line([(-20,-7.2),(-15,-7.2)])
    line([(-11,7.5),(-7,7.5)])
    line([(-3.4+2.14*cos(i*tau/12),5.1+2.54*sin(i*tau/12)) for i in range(13)],.79)
    line([(-5.62,.14),(-.72,.06)],.64)
    line([(12.7,-8.63),(12.7,9.58),(2.63,-3.14),(17.1,-3.14)],1.41)
    line([(9,-8.5),(16.45,-8.49)],.87)
    line([(26.3*cos(i*tau/56),14.5*sin(i*tau/56)) for i in range(57)],.76,oldblue)
    line([(28.5*cos(i*tau/48),15.77*sin(i*tau/48)) for i in range(16)],.41)
    line([(28.5*cos(i*tau/48),15.77*sin(i*tau/48)) for i in range(20,47)],.46)
    for x in (-31,31):
        b.egg(blue,point(x,.81),1.7,2.13,12,6)
    # Hairline fracture spreading from a knock just over the gilded band.
    fracture=surface('Crazed porcelain',(.181,.112,.062),.52)
    line([(32,-15),(28,-11),(27,-5),(25,-3),(23,6),(21,7),(20,13),(21,17)],.61,fracture)
    line([(25,-3),(28,.2),(27,6),(28.7,8)],.39,fracture)
    b.make('Size four underglaze and crazing',parent)


def tracer(b,mat,fn,height,pitch,phase):
    # One contrast thread snaking in and out of the woven jacket.
    n=int(height/pitch*16)
    def offset(t):
        a=phase+height*t*tau/pitch
        return xy(5.18+.48*sin(5*a)+.26*sin(7*a),a+.063*sin(a*1.6))
    b.wire(mat,[fn(i/n)+offset(i/n) for i in range(n+1)],[1.22+.23*cos(.3*k+phase) for k in range(n+1)],6)


def balancing_weight(m,parent):
    b=Batch()
    # The top hook passes through the return sheave's eye.
    hook=[(0,0,-103),(0,0,-92),(-2,0,-88),(-8.8,0,-81.2)]
    hook += [(11.2*cos(a),0,-74.25+11.2*sin(a)) for a in [pi+.51-i*.202 for i in range(21)]]
    b.wire(m.gold,hook,4.23,10)
    b.egg(m.old,hook[-1],3.75,3.95,10,6)
    b.drum(m.dark,11,-105,-93,1.13,8)
    b.drum(m.old,16,-110,-102,1.74,32)
    b.ring(m.gold,15,-107,1.74,36)
    # Split washer and thin lock nut just below the hook.
    b.drum(m.tin,12.18,-101,-96.1,.91,6)
    b.wire(m.dark,[xy(12.85,-1.17+k*.245,-102.47+.086*k)
                    for k in range(26)],1.35,6)
    b.wire(m.gold,[(10,-4,-102.6),(14,-7,-103.3),(18,-9,-100.2),
                   (19,-9,-97.2),(17,-8,-96.5)],1.45,6)
    def fluting(a,r,z):
        return xy(r+1.27*exp(-((z+171)/40)**2)*cos(12*a-.3),a,z)
    b.turn(m.china,[(8,-239),(14,-237),(21,-234),(28,-229),(33,-222),(36,-214),
                 (37.7,-206),(38.43,-195),(38.52,-184),(37.66,-172),(35.2,-160),
                 (31.2,-149),(25.7,-139),(20.8,-132),(18.4,-127),(18,-119),(19,-109)],
                 96,caps=True,deform=fluting)
    b.ring(m.china,18.66,-114,4.82,44,9)
    b.ring(m.gold,18.33,-122.3,1.94,40,8)
    b.ring(m.dark,38.55,-190,1.67,96,7,deform=fluting)
    b.ring(m.gold,38.36,-195,1.39,96,7,deform=fluting)
    b.ring(m.china,36.82,-211,2.61,64,8,deform=fluting)
    b.drum(m.dark,12,-244,-237,1.7,24)
    b.egg(m.gold,(0,0,-244),8.96,5.4,24,8)
    b.make('Fluted porcelain counterpoise',parent)

def pottery_damage(m,parent):
    """Buff clay exposed by knocks, glaze cracks, oil seeping from
    the hook ferrule. Damage goes over the two-colour transfer bands."""
    b=Batch()
    glaze=surface('Cornflower band',(.037,.129,.209),.22,coat=.31)
    rust=surface('Iron leached into biscuit',(.249,.062,.014),.61,alpha=.73)
    clay=surface('Unglazed clay',(.532,.297,.132),.57)
    fracture=surface('Tarnished fissure',(.078,.048,.025),.68,alpha=.85)
    def point(x,z,offset=.19):
        a=-1.85+x/37
        diam=[(21,-234),(28,-229),(33,-222),(36,-214),(37.7,-206),(38.43,-195),
              (38.52,-184),(37.66,-172),(35.2,-160),(31.2,-149),(25.7,-139),
              (20.8,-132),(18.4,-127),(18,-119)]
        for (r0,z0),(r1,z1) in zip(diam,diam[1:]):
            if z0<=z<=z1:
                r=r0+(r1-r0)*(z-z0)/(z1-z0)
                if -213.5<z<-208.5:r=max(r,36.82+max(0,2.61**2-(z+211)**2)**.5)
                r+=1.27*exp(-((z+171)/40)**2)*cos(12*a-.3)
                return xy(r+offset,a,z)
        return xy(18,a,z)
    # A kiln-blue hairline, gone missing in one knocked arc.
    for a,c in [(-54,-25),(-16,56)]:
        b.wire(glaze,[point(x,-202.7+.58*cos(x*.135)) for x in range(a,c,2)],1.21,6)
    # Chip in the glaze below the last numeral.
    rng=random.Random(SEED+41)
    for x,z,r in [(-24,-202,4.91),(33,-182,2.96),(31,-185,1.36),(-18,-200,1.11)]:
        edge=[]
        for j in range(15):
            t=j*tau/15
            d=r*rng.uniform(.63,1.18)
            edge.append(point(x+d*cos(t),z+d*(.81*sin(t)+.31*cos(t)),.33))
        centre=point(x,z,1.24)
        b.rings([edge,[a.lerp(centre,.8) for a in edge]],clay,True)
        b.wire(fracture,edge[:8],.65,5)
    for path in [[(-25,-204),(-23,-207),(-26,-209),(-24,-211),(-20,-215),(-19,-221),(-12,-226)],
                 [(-21,-205),(-18,-207),(-15,-208),(-13,-211),(-12,-214),(-6,-216)]]:
        b.wire(fracture,[point(*p,.45) for p in path],[.87-.114*i for i in range(len(path))],5)
    for x,d in [(-27,17),(-23,11),(-32,22),(-18,8)]:
        b.wire(rust,[point(x+.54*sin(j+x),-122-j) for j in range(0,d+1,2)],
                        [1.63*(1-j/(d+2)) for j in range(0,d+1,2)],5)
    for j in range(10):
        a=-2.27+rng.uniform(-.36,.21)
        b.egg(m.verdigris,xy(15.31,a,-105+rng.uniform(-2,2)),rng.uniform(.81,2.35),.93,8,4,xy(1,a))
    b.make('Counterweight glaze losses and ferrule runs',parent)


def stop_collar(m,shoe):
    """A split compression stop on the anchored leg, to arrest the weight
    above the lowest safe position of the glass. Old cork below the clamp.
    """
    b=Batch()
    cork=surface('Oiled cork',(.255,.143,.063),.73)
    finish_surface(cork,(.084,.037,.018),(.44,.272,.113),(.66,.85),238,.00021)
    b.turn(cork,[(6.1,-12),(10.1,-12),(12.3,-10.7),(13.4,-8),(12.6,-3.3),
                (10.1,-1.24),(9.2,-1.1)],32,caps=True)
    b.drum(m.dark,10.74,-2,11,1.2,28)
    b.ring(m.gold,10.14,-.5,1.32,32,7)
    b.ring(m.old,10.24,9.8,.84,32,7)
    b.ring(m.dark,8.31,11.27,1.16,28,7)
    lug=xy(1,-1.14)
    b.drum(m.old,5.14,8,13,.64,20,p=(0,0,4.9),axis=lug)
    b.drum(m.tin,4.65,12,15,.56,6,p=(0,0,4.9),axis=lug)
    slot(b,m,lug*14.85+Z*4.9,lug,4.08,.61)
    # Worn china buffer, a dark ring and a cotter in the split collar.
    b.drum(m.china,10.32,-17,-11.3,1.97,24)
    b.ring(m.old,9.04,-16.47,.83,22,5)
    b.wire(m.tin,[(-9,0,5),(-13,0,6),(-17,-.3,4),(-19,-1,1),(-17.8,-1,-1),
                  (-14,-.3,-2),(-11,0,1),(-9,0,2)],1.42,6)
    b.make('Lowering stop on the return',shoe,(-RETURN_WHEEL,0,132))


def swivel(m,shoe):
    # A lightly twisted porcelain weight settles more slowly than its yoke.
    hinge=obj('Counterpoise hook swivel',parent=shoe,pt=(0,0,-63))
    hanger=obj('Counterpoise datum',parent=hinge,pt=(0,0,63))
    balancing_weight(m,hanger)
    weight_transfer(m,hanger)
    pottery_damage(m,hanger)
    for f in KEYS:
        a=(f-CROSS)*tau/RETURN_PERIOD
        hinge.rotation_euler=(.0185*cos(a-.6),.025*sin(a-.82),
                .21*sin((f-19)*tau/106)*exp(-.0033*f))
        hinge.keyframe_insert('rotation_euler',frame=f)


def return_loop(m):
    # Both legs rotate around the crown, so the untensioned return swings
    # through a smaller arc than the lamp, with a shorter period.
    ceiling_rose(m)
    fixed=obj('Fixed crown',pt=SHADE_ORIGIN)
    sheave(m,fixed,TOP_AXLE,TOP_WHEEL,True)
    b=Batch()
    b.wire(m.silk,[TOP_AXLE+TOP_WHEEL*(cos(i*pi/54)*X+sin(i*pi/54)*Z) for i in range(55)],5.46,12)
    b.make('Overhead run',fixed)
    ctr=Vector((WEIGHT_AXLE.x,0,TOP_AXLE.z))
    pivot=obj('Return fulcrum',parent=fixed,pt=ctr)
    shoe=obj('Weight hook',parent=pivot,pt=WEIGHT_AXLE-ctr)
    b=Batch()
    points=[(RETURN_WHEEL,0,TOP_AXLE.z-WEIGHT_AXLE.z+1)]
    points += [RETURN_WHEEL*(cos(i*pi/52)*X-sin(i*pi/52)*Z) for i in range(53)]
    points += [(-RETURN_WHEEL,0,TOP_AXLE.z-WEIGHT_AXLE.z+9)]
    b.wire(m.silk,points,5.43,12)
    for i in (-1,1):
        h=TOP_AXLE.z-WEIGHT_AXLE.z
        tracer(b,m.tracer,lambda t:Vector((RETURN_WHEEL*i,0,h*t)),h,26.2,1.1*i)
    b.make('Double return cord',shoe)
    sheave(m,shoe,(0,0,0),RETURN_WHEEL,False)
    stop_collar(m,shoe)
    swivel(m,shoe)
    for f in KEYS:
        t=(f-CROSS)*tau/RETURN_PERIOD-.7
        pivot.rotation_euler=(.019*cos(t*.87),.0318*sin(t)*exp(-.0018*f),0)
        pivot.keyframe_insert('rotation_euler',frame=f)


def drop_flex(m,root):
    # A short exposed pair where the old linen cover has split, secured by tape.
    b=Batch()
    b.turn(m.silk,[(8.4,245),(9.03,247),(8.3,251),(7.2,257),(6.46,263),(5.75,264)],20,caps=True)
    for z in (250,254,258):
        b.ring(m.iron,8-.138*(z-250),z,.86,24,6)
    for j,mat in enumerate((m.flax,m.silk)):
        path=[]
        for k in range(121):
            z=260+k*.925
            t=(z-260)*tau/25.6+pi*j
            path.append(xy(3.05+.17*sin(t*.65),t,z)+X*1.8*sin(k*pi/120))
        b.wire(mat,path,3.15,8)
    b.make('Cotton conductors and lower gland',root)
    b=Batch()
    # Helical binding in several thicknesses and a loose torn tab.
    b.drum(m.iron,6.26,359,399,1.5,20)
    for i in range(N_TAPE_TURNS):
        tilt=Vector((.16*cos(i*2.5),.31*cos(2*i+1),1))
        b.drum(m.tape,8.86+.92*sin(i*4.7),-5.12,5.12,.45,22,p=(0,0,362+i*8),axis=tilt)
    # A buckled corner curling away from the old adhesive. Form the
    # thin ribbon with a ragged end, discoloured on its exposed back.
    rows=[]
    stripe=surface('Cotton tape edge',(.72,.566,.32),.69)
    hem=[]
    for j,(x,y,z,tilt) in enumerate([(1,-6,394,.12),(6,-6,392,.25),(10,-4,391,.51),
          (14,-3.48,390,.79),(18,-4,387,.98),(21,-6,382,.93),(23,-8,380,.78)]):
        row=[]
        for edge,face in [(-1,-1),(0,-1),(1,-1),(1,1),(0,1),(-1,1)]:
            width=edge*(5.7+.33*cos(j)+.79*sin(j+edge))
            tear=(1.87*edge+2.2*cos(edge*2.66)) if j==6 else 0
            row.append(Vector((x+width*sin(tilt)+tear,y+face*.57+.69*edge*edge,
                               z+width*cos(tilt)-tear)))
        rows.append(row); hem.append(row[0])
    b.rings(rows,m.tape,True)
    b.wire(stripe,hem,.66,5)
    b.wire(m.flax,[hem[-1],hem[-1]+Vector((3,2,-1)),hem[-1]+Vector((4,1,-4))],.47,5)
    b.make('Insulating tape and loose tab',root)
    loose=obj('Frayed yarn bend',parent=root,pt=(-4.6,-4.16,363))
    b=Batch()
    b.wire(stripe,[(0,0,0),(-2,-2,-4),(-7,-3,-7),(-13,-2,-9),(-16,-1,-16),
          (-14,-2,-21),(-14,-4,-26),(-19,-5,-33),(-18,-4,-37)],
          [1.52,1.65,1.38,1.38,1.12,1.23,1.26,.98,.23],6)
    b.wire(m.tracer,[(-8,-3,-7),(-12,-4,-7),(-17,-3,-13),(-18,-2,-17),
          (-16,0,-26),(-17,-1,-28)], [.76,.88,.78,.63,.42,.12],5)
    b.make('Split whipping tail',loose)
    for f in KEYS:
        drift=(f-CROSS)*tau/PERIOD
        loose.rotation_euler=(.12*sin(1.6*drift+.5),.164*cos(drift-.92)+.066*sin(3.6*drift),.15*sin(.82*drift))
        loose.keyframe_insert('rotation_euler',frame=f)
    # Anchor the far end exactly under the fixed wheel while the lower end sways.
    b=Batch()
    high=TOP_AXLE.z+1
    def strand(t):
        # Two sharp set-in bends from years of being looped up short.
        sag=sin(t*pi)**.64
        kink=10.62*exp(-abs(t-.213)/.073)-7.25*exp(-abs(t-.492)/.095)
        return Vector((sag*(2.66+kink),sag*(3.2*cos(t*pi*4)-.66*kink),386+t*(high-386)))
    path=[strand(i/80) for i in range(81)]
    b.wire(m.silk,path,5.43,12)
    tracer(b,m.tracer,strand,high-386,26.2,.42)
    tracer(b,m.iron,strand,high-386,26.2,1.155)
    cord=b.make('Braided mains flex',root)
    cord.shape_key_add(name='LAMP_Untensioned')
    offsets=Z*((high-DROP)*.001)
    # Each independent bend must start from the unposed cord. Give Z its
    # own much smaller correction to prevent any slip inside the upper groove.
    for axis,excursion in enumerate((.016,.004,.001)):
        q=cord.shape_key_add(name='LAMP_Upper bend '+str(axis),from_mix=False)
        q.slider_min=-1
        for v in q.data:
            weight=max(0,min(1,(1000*v.co.z-386)/(high-386)))
            v.co[axis]+=excursion*weight
        for f in KEYS:
            guide=Euler(swing_angles(f)).to_matrix().transposed()@offsets
            q.value=(guide-offsets)[axis]/excursion
            q.keyframe_insert('value',frame=f)
    cord.data.shape_keys.name='LAMP_Mains bend'
    cord.data.shape_keys.animation_data.action.name='LAMP_Wheel constraint'


def suspension(root,m):
    return_loop(m)
    drop_flex(m,root)
    strain_clip(root,m)


def build():
    """The only scene entry point. Nothing external needs to be selected."""
    global collection
    collection=bpy.data.collections.new('LAMP')
    bpy.context.scene.collection.children.link(collection)
    root=swing()
    lamps(root)
    m=palette()
    finishes(m)
    shade(root,m)
    glass_marks(root,m)
    fall_out(root,m)
    pressure_crack(root,m)
    gilding(root,m)
    skirt(root,m)
    lint(root,m)
    bulb(root,m)
    pull_chain(root,m,socket(root,m))
    fitter(root,m)
    suspension(root,m)
