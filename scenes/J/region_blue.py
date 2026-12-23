"""J • Blue. The main propulsion instruments under the event timer.

Panel drawings use millimetres in this module. +x crew right, +z high,
d measured *out* of Panel 1 or 3 towards the crew. All geometry follows
CAB_Core. The shared incandescent circuit and servo actions stay in charge.
"""
import math
from math import pi, tau, cos, sin
import random

import bpy
import base as B
import shared as S

SEED = 11247
CAP_FACETS = (272, 72)
GRIP_FLUTES = (132, 66)
OPTIC_SIZE = 1024
CAP_RADIUS = B.CONTACT_SIZE*500
DIE_RADIUS = 11.78
PDI_SECONDS = 741.53  # :45:26.73 minus :33:05.20
# Clearances of the cut letters, with tighter spacing at open corners.
LETTER_GAP={'LU':.385,'UN':.69,'NA':.568,'AR':.526,'R ':.68,
            'CO':.56,'ON':.635,'NT':.55,'TA':-.27,'AC':.31,'CT':.32}
CAUTIONS=((1,0,'CES AC'),(1,1,'CES DC'),(1,2,'AGS'),(1,3,'LGC'),(1,4,'ISS'),
          (2,0,'RCS TCA'),(2,1,'RCS A REG'),(2,2,'RCS B REG'),(2,3,'DC BUS'),
          (3,0,'CABIN'),(3,1,'SUIT/FAN'))
WIPE_SIZE = 1024
WIPES = ((.614,.245,-.624,.225,.42,.071),(-.54,-.385,-.916,.56,.51,.049))
SCREWS = ((-49,101.2,2.35), (8.0,113.1,2.45), (-52.1,196,2.55),
          (11.1,195,2.4), (28.4,102.35,2.3), (47.25,102.35,2.3),
          (119.3,102.35,2.34), (138.75,102.35,2.35),
          (9.4,51.4,2.38), (-25.0,22.0,2.45), (158.7,114.1,2.7), (160.8,22.4,2.5))
SCREW_DEPTHS=(2.52,2.52,2.52,2.52,6.79,6.79,6.79,6.79,2.455,2.455,0,0)
INSPECTION={1:(-.26,-.178),4:(1.815,0.),7:(.53,0.),8:(1.019,.216)}
SCUFFS=(0,1,4,5,8)
PAINT_CHECKS=((-28.43,101.39,2.52,2.36,.48),(-29.3,101.54,2.52,1.26,.18),
              (-18.8,60.33,0.,-4.39,2.45),(-37.12,93.43,2.52,-2.47,-.32))
TOOL_MARKS=((-49,101.2,2.52,3.71,3.28),(28.4,102.35,6.79,2.02,3.02),
            (9.4,51.4,2.455,4.21,3.35))
EDGE_POLISH=((-25,54.66,2.456,9.8,.089),(-29,92.36,2.517,11.05,-.048),
             (21,101.1,6.79,3.93,.133))
RUBBING=((0,1,26,.129),(.26,10,20,.071),(-.095,4,14,.053))
INSTRUMENTS = (
    # x, title, left scale, unit, right scale, low, high, scale divisions
    (38, 'THRUST', 'ENG', '', 'CMD', 0, 100, 50),
    (84, 'TEMP', 'FUEL', 'F', 'OXID', 40, 100, 60),
    (130, 'PRESS', 'FUEL', 'PSIA', 'OXID', 0, 300, 60),
)
M = .001
FRONT = (pi/2, 0, 0)

def xyz(x,z,d):
    return (x*M, -d*M, z*M)

def retired(obj):
    """Leave every replaced element in its original hierarchy."""
    obj.hide_render=True
    obj.hide_set(True)

def part(o):
    # Match only our inherited hardware. Other packages can attach children.
    if o.name.startswith('CAB_Core.'):
        return o.name.split('.')[1]
    return None

def panel_children(panel, prefix):
    return [o for o in panel.children if part(o)==prefix]

def panel_label(o,word):
    return part(o) and o.type=='FONT' and o.data.body==word

def princ(mat):
    return mat.node_tree.nodes['Principled BSDF']

def input_node(mat,kind,x,y):
    node=mat.node_tree.nodes.new('ShaderNode'+kind)
    node.location=(x,y)
    return node

def grain(mat,scale,power,fine,contrast=.12):
    """Milled / sprayed finish. Coordinates stay in part space on the flight."""
    link=mat.node_tree.links.new
    p=princ(mat)
    uv=input_node(mat,'TexCoord',-1080,140)
    def noise(n,y):
        t=input_node(mat,'TexNoise',-880,y)
        t.inputs['Scale'].default_value=n
        t.inputs['Detail'].default_value=3.2
        link(uv.outputs['Object'],t.inputs[0])
        return t.outputs[0]
    broad=noise(scale,280)
    pore=noise(fine,-80)
    color=input_node(mat,'MixRGB',-520,360)
    base=p.inputs['Base Color'].default_value[:3]
    for i,k in enumerate((1-contrast*2.5,1+contrast*2.5)):
        color.inputs[i+1].default_value=tuple(v*k for v in base)+(1,)
    link(broad,color.inputs[0])
    if power>=15:
        # Fine granulation in the enamel, below the variation in gloss.
        mix=input_node(mat,'MixRGB',-232,635)
        mix.blend_type='MULTIPLY'
        mix.inputs[0].default_value=.38
        amp=input_node(mat,'Math',-501,-416)
        amp.operation='MULTIPLY'
        amp.inputs[1].default_value=2.
        link(pore,amp.inputs[0])
        link(color.outputs[0],mix.inputs[1])
        link(amp.outputs[0],mix.inputs[2])
        color=mix
    link(color.outputs[0],p.inputs['Base Color'])
    rough=input_node(mat,'MapRange',-520,95)
    rough.inputs[3].default_value=max(.04,mat.roughness-.13)
    rough.inputs[4].default_value=min(1.,mat.roughness+.14)
    link(broad,rough.inputs[0])
    link(rough.outputs[0],p.inputs['Roughness'])
    bump=input_node(mat,'Bump',-300,-180)
    bump.inputs['Strength'].default_value=.62
    bump.inputs['Distance'].default_value=power*1.e-6
    link(pore,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    return mat

def thin_glass(k,name,rough,tint):
    """One transmitting interface with a real reflected cabin at grazing angles."""
    m=k.mat(name,'FFFFFF',rough=rough)
    wire=m.node_tree.links.new
    p=princ(m)
    p.inputs['Metallic'].default_value=1
    t=input_node(m,'BsdfTransparent',-80,345)
    t.inputs[0].default_value=tint+(1,)
    fres=input_node(m,'Fresnel',-120,535)
    fres.inputs[0].default_value=1.48
    mix=input_node(m,'MixShader',390,255)
    wire(fres.outputs[0],mix.inputs[0])
    wire(t.outputs[0],mix.inputs[1])
    wire(p.outputs[0],mix.inputs[2])
    out=m.node_tree.nodes['Material Output']
    out.location=(630,240)
    wire(mix.outputs[0],out.inputs[0])
    return m

def nickel_finish(mat):
    """On the cylindrical lands the feed of the tool runs along local Z.
    The rolled face and its glint stay smoother than the barrel."""
    wire=mat.node_tree.links.new
    p=princ(mat)
    uv=next(n for n in mat.node_tree.nodes if n.type=='TEX_COORD')
    stretch=input_node(mat,'VectorMath',-875,-740)
    stretch.operation='MULTIPLY'
    stretch.inputs[1].default_value=(.11,.11,1.)
    wire(uv.outputs['Object'],stretch.inputs[0])
    turning=input_node(mat,'TexNoise',-627,-739)
    turning.inputs['Scale'].default_value=6370
    turning.inputs['Detail'].default_value=1.4
    wire(stretch.outputs[0],turning.inputs[0])
    tool=input_node(mat,'Bump',-105,-721)
    tool.inputs['Distance'].default_value=.000007
    tool.inputs['Strength'].default_value=.64
    wire(turning.outputs[0],tool.inputs['Height'])
    wire(p.inputs['Normal'].links[0].from_socket,tool.inputs['Normal'])
    wire(tool.outputs[0],p.inputs['Normal'])


def packed(name,pixels):
    """Pack procedurally computed masks, no dependency on temporary files."""
    h,w,_=pixels.shape
    im=bpy.data.images.new('BLUE_'+name,w,h,alpha=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(pixels.clip(0,1).ravel())
    im.update()
    im.pack()
    return im

def frost_cover(m):
    # The dim reflection of a shared acrylic pane viewed at a low angle.
    # A very small diffuse term lets the dial retain some density in shadow.
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    out=nodes['Material Output']
    glossy=next(n for n in nodes if n.type=='MIX_SHADER')
    uv=input_node(m,'TexCoord',-1170,90)
    blur=input_node(m,'TexNoise',-946,90)
    blur.inputs['Scale'].default_value=88
    blur.inputs['Detail'].default_value=4.7
    link(uv.outputs['Object'],blur.inputs['Vector'])
    remap=input_node(m,'MapRange',-665,131)
    remap.inputs[3].default_value=.0
    remap.inputs[4].default_value=.048
    link(blur.outputs[0],remap.inputs[0])
    dull=input_node(m,'BsdfDiffuse',320,-40)
    dull.inputs[0].default_value=(.38,.53,.73,1.)
    mix=input_node(m,'MixShader',664,215)
    link(remap.outputs[0],mix.inputs[0])
    link(glossy.outputs[0],mix.inputs[1])
    link(dull.outputs[0],mix.inputs[2])
    out.location=(913,224)
    link(mix.outputs[0],out.inputs[0])

def field(rng,shape,rows,cols):
    """Low frequency variations in tooling and cast surfaces.
    Interpolate smooth random control points once at build time."""
    import numpy as np
    h,w=shape
    def weights(n,steps):
        a=np.arange(n,dtype=np.float32)*(steps/n)
        t=a-np.floor(a)
        return a.astype(np.int32),t*t*(3.-2.*t)
    i,u=weights(w,cols)
    j,v=weights(h,rows)
    points=rng.uniform(-1.,1.,(rows+1,cols+1)).astype(np.float32)
    strip=points[:,i]*(1.-u)+points[:,i+1]*u
    return strip[j,:]*(1.-v[:,None])+strip[j+1,:]*v[:,None]


def pane_marks():
    """Handling of the window before fitting to the gauge. Narrow streaks
    end short of the rubber, which traps a little lint against the edge."""
    import numpy as np
    rng=np.random.default_rng(6673)
    nx,nz=640,1250
    x,z=np.meshgrid(np.linspace(-16.37,16.37,nx,dtype=np.float32),
                    np.linspace(-31.96,31.96,nz,dtype=np.float32))
    def bell(q):return np.exp(-q*q)
    windows=[]
    for j in range(2):
        dirt=np.zeros_like(x)
        rub=np.zeros_like(x)
        bloom=field(rng,x.shape,23,11)
        fine=field(rng,x.shape,187,84)
        dust=field(rng,x.shape,73,42)
        relief=field(rng,x.shape,10,6)
        # The long arcs of a cloth wiping along the retainer.
        for xc,zc,tilt,radius,L,w in (
                (11.1,-16.2,-.31,59.,12.7,1.34),
                (-12.5,17.4,.41,-64.,13.1,1.9),
                (1.4,-23.3,1.12,75.,8.2,.85)):
            u=(x-xc)*sin(tilt)+(z-zc)*cos(tilt)
            v=(x-xc)*cos(tilt)-(z-zc)*sin(tilt)+.5*u*u/radius
            if j: v+=5.1
            streak=bell(u/L)*bell(v/w)
            # Outside the nap - a few marks in the same direction.
            for k in range(8):
                g=v+rng.uniform(-1.42,1.42)*w+rng.uniform(-.027,.027)*u
                h=u/L+rng.uniform(-1.,1.)
                streak+=bell(g/rng.uniform(.035,.115))*bell(h/.6)*rng.uniform(.18,.97)
            rub+=streak*(1.+.65*dust+.58*fine)
        edge=np.minimum(15.94-np.abs(x),31.62-np.abs(z))
        rim=bell((edge-.55)/.88)
        for k in range(58):
            xp=rng.uniform(-15.6,15.6)
            zp=rng.uniform(-30.8,30.8)
            if k<22: xp=rng.choice((-1.,1.))*rng.uniform(13.9,15.7)
            a=int((xp/32.74+.5)*nx)
            b=int((zp/63.92+.5)*nz)
            box=np.s_[b-10:b+11,a-10:a+11]
            dx=x[box]-xp
            dz=z[box]-zp
            size=rng.uniform(.036,.098)
            # Specks and short fibres land at different angles. Preserve the
            # separate distributions at the rim and over each scale.
            angle=2.40*k+1.43*j
            u=dx*cos(angle)+dz*sin(angle)
            v=dz*cos(angle)-dx*sin(angle)
            elongation=1.09+.29*cos(k*1.33)+(.97 if k%7==5 else .0)
            dirt[box]+=rng.uniform(.18,.66)*bell(u/size)*bell(v/(size*elongation))
        film=.022+.005*bloom+.006*dust+.001*fine-.005*relief
        scatter=film+.022*rub+.037*rim*(1.+1.21*fine)+.68*dirt
        gloss=.102+.031*bloom+.04*relief+.091*rub+.086*rim+.24*dirt
        surface=.5+.21*relief+.121*bloom+.028*dust-.059*rub+.39*dirt
        windows.append(np.stack((gloss,scatter,surface,np.ones_like(x)),axis=2))
    return packed('Instrument covers',np.concatenate(windows,axis=1))


def panel_uv(ob,fn):
    layer=ob.data.uv_layers.new(name='BLUE_Plate')
    uv=[fn(v.co.x/M,v.co.z/M) for v in ob.data.vertices]
    for l in ob.data.loops:
        layer.data[l.index].uv=uv[l.vertex_index]


def lookup(m,img):
    wire=m.node_tree.links.new
    coord=input_node(m,'TexCoord',-1720,-470)
    texture=input_node(m,'TexImage',-1470,-470)
    texture.image=img
    texture.extension='EXTEND'
    split=input_node(m,'SeparateXYZ',-1180,-418)
    wire(coord.outputs['UV'],texture.inputs[0])
    wire(texture.outputs[0],split.inputs[0])
    return split.outputs


def instrument_crystal(m):
    # Same number of interfaces as the glass on the other instruments.
    wire=m.node_tree.links.new
    slope,scatter,height=lookup(m,pane_marks())
    p=princ(m)
    wire(slope,p.inputs['Roughness'])
    coating=next(n for n in m.node_tree.nodes if n.type=='MIX_SHADER' and n.inputs[0].links[0].from_node.type=='MAP_RANGE')
    wire(scatter,coating.inputs[0])
    abrasion=input_node(m,'Bump',-665,-362)
    abrasion.inputs['Strength'].default_value=.65
    abrasion.inputs['Distance'].default_value=.000052
    wire(height,abrasion.inputs['Height'])
    wire(abrasion.outputs[0],p.inputs['Normal'])
    # Fine dust and the edges of handling marks scatter short wavelengths.
    dull=next(n for n in m.node_tree.nodes if n.type=='BSDF_DIFFUSE')
    dull.inputs[0].default_value=(.349,.61,.885,1.)


def tape_skin():
    """The four visible strips were cut off different rolls. A fine
    longitudinal drag polish, edge pressure and recess under the guides."""
    import numpy as np
    rng=np.random.default_rng(9853)
    x,y=np.meshgrid(np.linspace(-3.22,3.22,168,dtype=np.float32),
                    np.linspace(34.,90.27,1344,dtype=np.float32))
    def bell(q):return np.exp(-q*q)
    ribbons=[]
    for j in range(4):
        facing=(1 if j%2 else -1)*x
        # Pressure where each edge folds round, a warm exposed edge,
        # small roller creases and scuffing along the direction of travel.
        pinch=bell((facing-3.06)/.86)
        free=bell((facing+3.16)/.48)
        turns=bell((y-34.17)/2.6)+bell((y-90.1)/2.2)
        press=field(rng,x.shape,14,4)
        streak=field(rng,x.shape,9,72)
        lint=field(rng,x.shape,490,76)
        lines=.54*np.sin(48.*(x+.035*press))+.46*np.sin(43.*y+.39*lint)
        drag=bell((facing-2.11+.081*press)/.117)
        fold=bell((facing-1.8+.044*press)/.025)
        shade=.854-.62*pinch-.305*free-.393*turns+.042*press+.051*streak
        shade+=.113*lint+.041*lines+.08*fold-.09*drag
        relief=.42+.082*press+.16*lint+.106*lines+.105*streak
        tint=np.clip(pinch*.55+free*.72+.27*turns+.11*press+.139*lint,0.,1.)
        tint+=(.03,.21,.377,.08)[j]
        ribbons.append(np.stack((shade,tint,relief,np.ones_like(x)),axis=2))
    return packed('Woven tape',np.concatenate(ribbons,axis=1))


def tape_finish(k):
    m=k.mat('Indicator tapes','BDCFE0',.06,.419)
    p=princ(m)
    wire=m.node_tree.links.new
    shade,amber,fibre=lookup(m,tape_skin())
    warmth=input_node(m,'MixRGB',-822,290)
    warmth.inputs[1].default_value=S._rgba('BFD3E6')
    warmth.inputs[2].default_value=S._rgba('C9BC9A')
    wire(amber,warmth.inputs[0])
    color=input_node(m,'MixRGB',-469,377)
    color.blend_type='MULTIPLY'
    color.inputs[0].default_value=1.
    wire(warmth.outputs[0],color.inputs[1])
    wire(shade,color.inputs[2])
    wire(color.outputs[0],p.inputs['Base Color'])
    bump=input_node(m,'Bump',-492,-214)
    bump.inputs['Strength'].default_value=.53
    bump.inputs['Distance'].default_value=.000031
    wire(fibre,bump.inputs['Height'])
    wire(bump.outputs[0],p.inputs['Normal'])
    rough=input_node(m,'MapRange',-728,43)
    rough.inputs[3].default_value=.274
    rough.inputs[4].default_value=.645
    wire(fibre,rough.inputs[0])
    wire(rough.outputs[0],p.inputs['Roughness'])
    return m


def turned_surface(k):
    """Two turned lands. Map the feed of the cutting tool along the actual
    profile (including the rolled edges), preserving the circumferential lay."""
    import numpy as np
    rng=np.random.default_rng(584)
    w,h=2384,256
    x,y=np.meshgrid(np.arange(w,dtype=np.float32)*(.001*90/w),
                    np.arange(h,dtype=np.float32)*(.001*8/h))
    def bell(q):return np.exp(-q*q)
    # A seam is concealed at the back of the lamp, in the upper quadrant.
    cloth=field(rng,x.shape,6,37)
    streak=field(rng,x.shape,124,82)
    cut=field(rng,x.shape,192,6)
    rough=field(rng,x.shape,45,127)
    pits=field(rng,x.shape,132,1128)
    feeding=np.sin(tau*(y/.000111+2.*x/.09+.088*cut+.047*cloth))
    # A jaw grips the lip across the lay, breaking the rim light locally.
    marks=np.zeros_like(x)
    for pos,cross in ((.008,.9),(.018,.67),(.026,.47),(.044,.33),
                      (.06,.35),(.0652,.51),(.079,.2),(.087,.37)):
        slope=rng.uniform(-1.58,1.58)
        for k0 in range(rng.integers(3,7)):
            u=.008*cross+rng.normal(0,.00027)
            v=pos+rng.normal(0,.00018)+slope*(y-u)
            # Restrict scratch work to the immediate neighbourhood.
            start=max(0,int(w*(pos-.003)/.09))
            stop=min(w,int(w*(pos+.003)/.09))
            idx=np.s_[:,start:stop]
            d=x[idx]-v[idx]
            marks[idx]+=bell(d/rng.uniform(.000023,.000066))*bell((y[idx]-u)/rng.uniform(.00021,.00074))
    polish=np.clip(marks*.86,0,1)
    gloss=.225+.049*cloth+.026*rough+.047*streak+.021*feeding-.129*polish
    reflect=.68+.138*streak+.074*cloth+.092*pits+.089*feeding+.187*polish
    relief=.51+.063*feeding+.082*streak+.085*pits+.066*cut-.29*polish
    image=packed('Nickel lay',np.stack((gloss,reflect,relief,np.ones_like(x)),axis=2))
    m=k.mat('Rolled nickel','BEC9CE',.766,.228)
    wire=m.node_tree.links.new
    p=princ(m)
    gloss,reflect,relief=lookup(m,image)
    tint=input_node(m,'MixRGB',-553,320)
    tint.inputs[1].default_value=S._rgba('535050')
    tint.inputs[2].default_value=S._rgba('DCE3E4')
    wire(reflect,tint.inputs[0])
    wire(tint.outputs[0],p.inputs['Base Color'])
    wire(gloss,p.inputs['Roughness'])
    bump=input_node(m,'Bump',-361,-442)
    bump.inputs['Strength'].default_value=.63
    bump.inputs['Distance'].default_value=.000014
    wire(relief,bump.inputs['Height'])
    wire(bump.outputs[0],p.inputs['Normal'])
    return m


def barrel_uv(mesh,n,profile,phase):
    # Split the first facet at the seam. Progress across convex sections
    # as well as round the head, without any radial smearing.
    import numpy as np
    ls=[0]
    for a,b in zip(profile,profile[1:]):
        ls.append(ls[-1]+math.dist(a,b))
    uv=mesh.uv_layers.new(name='BLUE_Drawn')
    x=np.arange(n+1,dtype=np.float32)/n
    y=np.asarray(ls,dtype=np.float32)*.975/ls[-1]+.012
    low=np.stack(np.meshgrid(x,y),axis=-1)
    corners=np.stack((low[:-1,:-1],low[:-1,1:],low[1:,1:],low[1:,:-1]),axis=2)
    corners=np.roll(corners,int(n*phase),axis=1)
    uv.data.foreach_set('uv',corners.ravel())


def handling():
    """Dried sprayed enamel on five adjoining faces. R = tonal change,
    G = change in roughness, B = height of the last coat. All five use
    the same coordinates, dimensioned in mm relative to the panel."""
    import numpy as np
    rng=np.random.default_rng(SEED+317)
    w,h=1704,1376
    x,z=np.meshgrid(np.linspace(-61.,45.5,w,dtype=np.float32),
                    np.linspace(28.,114.,h,dtype=np.float32))
    def bell(q):return np.exp(-q*q)
    cloud=field(rng,x.shape,9,11)
    patches=field(rng,x.shape,29,38)
    spots=field(rng,x.shape,128,160)
    grit=field(rng,x.shape,453,526)
    tooth=rng.standard_normal(x.shape,dtype=np.float32)
    flow=patches+.45*spots+.29*tooth
    # Grey dust pressed into the edge of the rubber and plate joints.
    def rect(cx,cz,a,b,r):
        u,v=np.abs(x-cx)-a+r,np.abs(z-cz)-b+r
        return np.maximum(u,v).clip(max=0)+np.hypot(u.clip(min=0),v.clip(min=0))-r
    ring=np.hypot(x+5,z-74)-15.66
    boss=np.hypot(x+5.5,z-30)-7.83
    dist=np.minimum(np.abs(ring),np.abs(boss))
    for j in SCUFFS:
        u,v,r=SCREWS[j]
        dist=np.minimum(dist,np.abs(np.hypot(x-u,z-v)-r-.44))
    plates=np.minimum(rect(-19.1,147.3,37.28,55.78,1.68),
                      rect(-5.5,35.10,23.735,20.545,.86))
    plates=np.minimum(plates,rect(84.,65.32,69.73,41.42,1.55))
    rim=rect(38,64.15,20.35,35.725,4.)
    seam=np.minimum(np.abs(plates-.26),np.abs(rim-.13))
    clearance=np.minimum(seam,dist)
    contamination=bell(clearance/(.62+.093*patches))*.566+bell(clearance/1.62)*.227
    contamination*=1.+.28*flow+.29*grit
    scuffed=bell((plates+.93)/.663)
    lift=(.52+.44*grit+.49*spots+.28*patches+.241*tooth).clip(0,1.4)
    rubbed=scuffed*lift
    # Handling of the lamp, the thumb edge of the selector, the grip on
    # the timer and meter flanges. A few partial, interrupted pressure ridges.
    thumb=np.zeros_like(x)
    whorl=np.zeros_like(x)
    for cx,cz,a,b,t in ((-26.7,69.2,5.55,9.43,-.41),(-18.,54.4,8.2,4.3,.14),
                        (-30.,93.,7.2,3.9,-.18),(14.92,78.4,3.7,8.6,.28)):
        u=(x-cx)*cos(t)+(z-cz)*sin(t)
        v=(z-cz)*cos(t)-(x-cx)*sin(t)
        track=bell(u/a)*bell(v/b)
        line=np.hypot(u-.66+.027*v*v+.066*patches,v*.73-.16*patches)
        thumb+=track
        whorl+=track*np.sin(13.31*line+.6*flow)*(.66+.51*spots+.22*tooth)
    thumb*=.84+.31*flow
    # Chatter from the spanner near the collar, under the polished arc.
    angle=np.arctan2(74-z,-5-x)
    drag=bell((ring-.64+.051*patches)/.56)*bell((angle-.134)/.86)
    drag+=.51*bell((ring-.93+.18*spots)/.215)*bell((angle-.66)/.67)
    drag*=.67+.42*spots+.31*grit+.21*tooth
    # Occasional shallow chips along raised edges, concentrated on the lip.
    chip=((lift-.97)*3.2).clip(0,1)*bell((plates+.707+grit*.19)/.287)
    chip+=((.66*grit+.23*spots+.19*tooth-.45)*3).clip(0,1)*bell((dist-.26)/.17)
    pits=np.clip((grit+.47*tooth-1.62)*1.17,0,1.)
    # Splayed fine scores left by panel handling. Clustered at points
    # where the retaining tool approached an edge, with short run-outs.
    score=np.zeros_like(x)
    for u,v,t,L,count in ((-36.,91.,-.865,5.1,3),(-46.,99.,-.74,2.17,4),
                    (-21.,61.,-.42,5.98,5),(-25.9,55.39,-.392,3.7,5),
                    (-9.8,37.75,.21,3.13,3),(11.4,51.11,-1.26,2.68,4)):
        col,row=int((u+61)*16),int((v-28)*16)
        box=np.s_[max(0,row-157):row+157,max(0,col-157):col+157]
        dx,dz=x[box]-u,z[box]-v
        for j in range(count):
            a=t+rng.uniform(-.071,.071)
            p=dx*cos(a)+dz*sin(a)+rng.uniform(-2.,2.)
            q=dz*cos(a)-dx*sin(a)+rng.uniform(-.696,.696)
            q+=.037*grit[box]+p*p*rng.uniform(-.008,.008)
            w=rng.uniform(.024,.093)
            score[box]+=bell(q/w)*bell(p/(L*rng.uniform(.31,.92)))*rng.uniform(.24,.86)
    value=.5+.022*cloud+.017*patches+.016*spots-.227*contamination
    value+=.101*rubbed+.137*drag+.183*score+.287*chip-.097*pits
    value-=.069*thumb+.045*whorl
    gloss=.5+.089*cloud+.085*patches+.044*grit+.241*contamination
    gloss-=.236*thumb+.106*whorl+.256*drag+.116*rubbed+.14*chip
    surface=.5+.037*spots+.074*grit+.033*patches+.018*cloud
    surface-=.193*score+.264*chip+.073*pits+.042*drag
    # Taper to undisturbed paint at the margins, beyond the insert.
    fade=np.minimum(1.,np.minimum(53.25-np.abs(x+7.75),43.-np.abs(z-71))*.39)
    values=[.5+fade*(a-.5) for a in (value,gloss,surface)]
    return packed('Enamel wear',np.stack(values+[np.ones_like(x)],axis=2))

def worn_enamel(m,img):
    p=princ(m)
    wire=m.node_tree.links.new
    color,gloss,relief=lookup(m,img)
    factor=input_node(m,'MapRange',-863,-580)
    factor.inputs[3].default_value=.045
    factor.inputs[4].default_value=1.955
    wire(color,factor.inputs[0])
    tint=input_node(m,'MixRGB',-44,691)
    tint.blend_type='MULTIPLY'
    tint.inputs[0].default_value=1.
    wire(p.inputs['Base Color'].links[0].from_socket,tint.inputs[1])
    wire(factor.outputs[0],tint.inputs[2])
    wire(tint.outputs[0],p.inputs['Base Color'])
    amt=input_node(m,'MapRange',-575,-733)
    amt.inputs[3].default_value=-.304
    amt.inputs[4].default_value=.304
    wire(gloss,amt.inputs[0])
    add=input_node(m,'Math',-269,-662)
    add.operation='ADD'
    wire(p.inputs['Roughness'].links[0].from_socket,add.inputs[0])
    wire(amt.outputs[0],add.inputs[1])
    wire(add.outputs[0],p.inputs['Roughness'])
    top=input_node(m,'Bump',-155,-952)
    top.inputs['Strength'].default_value=.617
    top.inputs['Distance'].default_value=.000066
    wire(relief,top.inputs['Height'])
    wire(p.inputs['Normal'].links[0].from_socket,top.inputs['Normal'])
    wire(top.outputs[0],p.inputs['Normal'])


def lens_polish():
    """Two imperfect wipes on the outside of the glass and a few flecks
    left tight against the rim. Work in a lens-fixed tangent plane."""
    import numpy as np
    n=WIPE_SIZE
    q=(np.arange(n,dtype=np.float32)+.5)/n*2-1
    x,y=np.meshgrid(q,q)
    rng=np.random.default_rng(SEED+82)
    def bell(a): return np.exp(-a*a)
    rub=np.zeros_like(x)
    scratch=np.zeros_like(x)
    for xc,yc,tilt,curve,length,w in WIPES:
        a=(x-xc)*cos(tilt)+(y-yc)*sin(tilt)
        b=(y-yc)*cos(tilt)-(x-xc)*sin(tilt)+a*a*curve
        rub+=bell(b/w)*bell(a/length)
        for i in range(22):
            pos=rng.uniform(-w,w)
            shift=rng.uniform(-.8,.8)*length
            distance=b-pos+rng.uniform(-.021,.021)*a
            start=rng.uniform(.1,.59)*length
            mark=bell(distance/rng.uniform(.0014,.005))*bell((a-shift)/start)
            scratch+=mark*rng.uniform(.34,1.)
    # A few lint-sized motes against the lip, mostly well below a pixel
    # at preview size. Keep the lamp centre free of these.
    flecks=np.zeros_like(x)
    for _ in range(212):
        theta=rng.uniform(0,tau)
        radius=rng.uniform(.78,.995) if rng.uniform()<.84 else rng.uniform(.22,.88)
        u=int((1+radius*cos(theta))*n/2)
        v=int((1+radius*sin(theta))*n/2)
        box=np.s_[v-5:v+6,u-5:u+6]
        if min(u,v)<6 or max(u,v)>n-7:continue
        dx,dy=x[box]-q[u],y[box]-q[v]
        r=rng.uniform(.0018,.0064)
        flecks[box]+=rng.uniform(.09,.69)*bell(dx/r)*bell(dy/(r*.83))
    mask=(rub*(.66+.17*np.sin(x*13.)+.255*rng.standard_normal(x.shape,dtype=np.float32))).clip(0.,1.)
    # Small crescent nicks from cleaning the stop at the edge of the glass.
    # The middle of the view is still clear. Traces crossing the reflection
    # scatter the warm practical more strongly than the rest of the dome.
    for xc,yc,t,cur,L in ((-.57,-.29,-.88,.52,.245),(.762,.29,-1.17,-.3,.18),
                           (.43,-.734,.51,1.12,.129),(-.276,.834,.68,-.82,.12)):
        u=(x-xc)*cos(t)+(y-yc)*sin(t)
        v=(y-yc)*cos(t)-(x-xc)*sin(t)+cur*u*u
        for k in range(4):
            width=rng.uniform(.0011,.0027)
            track=(v+rng.normal(0,.008)+rng.normal(0,.036)*u)
            scratch+=rng.uniform(.06,.494)*bell(track/width)*bell((u+rng.normal(0,.06))/L)
    pool=field(rng,x.shape,8,7)
    glass=field(rng,x.shape,22,29)
    # Optical flatness is highest at centre, slight orange peel where the
    # compound curves more quickly to meet the metal.
    edge=bell((np.hypot(x,y)-.89)/.086)
    sheen=.063+.072*mask+.145*scratch+.42*flecks+.011*pool+.009*glass
    mist=.018*mask+.079*scratch+.374*flecks+.005*edge*(1.2+pool)
    height=.5-.195*scratch+.03*mask+.22*flecks+.23*pool+.093*glass
    height+=.087*edge*field(rng,x.shape,57,68)
    return packed('Glass polish',np.stack((sheen,mist,height,np.ones_like(x)),axis=2))

def finish_glass(m):
    """Local optical roughness and trace scattering from wiping."""
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    out=nodes['Material Output']
    p=princ(m)
    fresnel=next(n for n in nodes if n.type=='FRESNEL')
    shiny=next(n for n in nodes if n.type=='MIX_SHADER')
    uv=input_node(m,'TexCoord',-1260,155)
    mask=input_node(m,'TexImage',-1050,155)
    mask.image=lens_polish()
    mask.extension='EXTEND'
    link(uv.outputs['Generated'],mask.inputs[0])
    val=input_node(m,'SeparateXYZ',-740,185)
    link(mask.outputs[0],val.inputs[0])
    link(val.outputs[0],p.inputs['Roughness'])
    bump=input_node(m,'Bump',-463,-130)
    bump.inputs['Distance'].default_value=.000020
    bump.inputs['Strength'].default_value=.6
    link(val.outputs[2],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    link(bump.outputs[0],fresnel.inputs['Normal'])
    chalk=input_node(m,'BsdfDiffuse',302,-57)
    chalk.inputs[0].default_value=(.52,.65,.89,1)
    finish=input_node(m,'MixShader',666,225)
    link(val.outputs[1],finish.inputs[0])
    link(shiny.outputs[0],finish.inputs[1])
    link(chalk.outputs[0],finish.inputs[2])
    out.location=(940,220)
    link(finish.outputs[0],out.inputs[0])


def diffuser_map():
    """Build three masks for the inside of a pressed blue lens.

    A fine fluted die under the polished dome refracts the two sides
    of the slightly off-axis source differently. Local slope drives the
    optical ripple. A second, fainter image returns from the retaining lip.
    R = ambient return, G = optical transmission, B = mould relief.
    """
    import numpy as np
    n=OPTIC_SIZE
    q=((np.arange(n,dtype=np.float32)+.5)/n*2-1)*(CAP_RADIUS/DIE_RADIUS)
    x,y=np.meshgrid(q,q)
    r=np.hypot(x,y)
    rng=np.random.default_rng(SEED)
    def gauss(a): return np.exp(-a*a)
    def rim(s,w): return gauss((r-s)/w)
    def fil(u,v,a,b): return gauss((x-u)/a)*gauss((y-v)/b)
    def wave(theta,freq,offset):
        # The die is pressed into a curved back. Rays at the edges
        # enter at an increasingly oblique angle to the mould lines.
        u=(x*cos(theta)+y*sin(theta))*freq*(1.+.115*r*r)+offset
        u+=.29*flow+.18*x*y+.017*flake
        return np.sin(tau*u),np.cos(tau*u)
    # Small relief pressed at the back, progressively softened toward centre.
    flow=field(rng,x.shape,6,6)
    flake=field(rng,x.shape,141,175)
    scum=field(rng,x.shape,24,21)
    u,du=wave(.26,31.7,.12)
    v,dv=wave(.26,63.4,.23)
    rake,dr=wave(1.61,21.4,.31)
    h=(u+.16*v+.17*rake)*.343+.5
    facets=(u*.29+.09*v+du*.38*(y-.63)+.21*dv*(x+.41))
    facets+=.143*(rake*du+dr*u)*(.53-.52*x)+.07*dr*(y+.8)
    radial=np.sin(r*368+np.sin(r*25)*1.5)
    grain=rng.standard_normal(x.shape,dtype=np.float32)
    # A recessed short coil behind a fluted blue filter. The turning of
    # the lamp cup returns part of its light as a broad broken crescent.
    # Slightly different image on the two sides of each flute. No array of
    # individual lights or points on the outer surface.
    angle=np.arctan2(y,x)
    near=fil(-.178,.147,.357,.411)
    sx=x+.178+.021*du+.016*scum
    sy=y-.117+.164*x-.193*x*x+.009*u+.007*scum
    hot=gauss(sx/.235)*gauss(sy/.072)
    hot*=.96+.074*np.cos(64.*sx+1.4)
    foot=fil(.21,-.32,.46,.252)
    radius=r+.003*flow+.0013*scum
    border=1/(1+np.exp((radius-.873)*132))
    # The reflector is slightly eccentric in its rolled seat.
    bowl=np.hypot(x+.148,y-.082)
    streak=gauss((bowl-.735+.024*facets+.014*flow)/.082)
    streak*=gauss((x-.31)/.34)*gauss((y+.43)/.37)
    glimmer=gauss((bowl-.794+.034*facets+.018*flow)/.018)
    glimmer*=fil(.39,-.468,.195,.28)
    ripple=np.sin(angle*7+.89)+.42*np.cos(angle*11+.3)+.28*np.sin(angle*22)
    lustre=rim(.875,.042)*(.68-.4*y+.14*x)
    land=(.74-.56*y+.24*x+.17*ripple+.11*scum)
    rebate=(rim(.919,.014)*.142+gauss((radius-.948)/.012)*.36)*land
    rebate*=1.+.12*facets+.16*np.sin(8*x+11*y)
    turning=radial*(.012+.135*rim(.875,.054))
    diffuse=(.324+.053*x-.254*y+.266*foot+.083*near+.08*turning)
    diffuse+=.065*flow+.026*scum+.033*flake
    diffuse*=border*(1.+.31*facets+.13*grain)
    diffuse+=.25*lustre+rebate*.97+.021+.24*streak+.062*glimmer
    transmit=(.012+.101*gauss(r/.68)+.37*near+.517*hot+.081*foot+.061*streak+.069*glimmer)
    transmit+=.007*turning
    transmit*=border*(1.+.354*facets+.107*grain+.092*flake+.065*scum+.081*flow)
    # Less transmitted light reaches the seat behind the spun metal rim.
    transmit+=.043*lustre+.25*rebate+.004
    relief=(.36+.42*h+.12*grain+.045*flake)*border+.22*turning+.1
    pixels=np.stack((diffuse,transmit,relief,np.ones_like(x)),axis=2)
    return packed('Prismatic die',pixels)

def optical_circuit():
    # This material belongs to just the two contact caps. Keep its name,
    # BSDF and existing Emission Strength keys verbatim. The mask stays
    # attached even when read back in a different frame on the farm.
    mat=bpy.data.materials[B.CONTACT_MAT]
    p=princ(mat)
    tree=mat.node_tree
    link=tree.links.new
    tex=next(n for n in tree.nodes if n.type=='TEX_COORD')
    for n in list(tree.nodes):
        if n.type in ('VECT_MATH','VALTORGB'):
            tree.nodes.remove(n)
    tex.location=(-1280,430)
    mask=input_node(mat,'TexImage',-1050,430)
    mask.image=diffuser_map()
    mask.extension='EXTEND'
    link(tex.outputs['Generated'],mask.inputs[0])
    components=input_node(mat,'SeparateXYZ',-730,410)
    link(mask.outputs[0],components.inputs[0])
    coat=input_node(mat,'MixRGB',-400,548)
    # Muted blue-grey return under the reading lamp, independent of the
    # incandescent cue. Even the unlit glass catches the cooler panel edge.
    coat.inputs[1].default_value=(.005,.011,.019,1)
    coat.inputs[2].default_value=(.267,.357,.772,1)
    link(components.outputs[0],coat.inputs[0])
    link(coat.outputs[0],p.inputs['Base Color'])
    p.inputs['Roughness'].default_value=.31
    p.inputs['Specular IOR Level'].default_value=.237
    tint=input_node(mat,'ValToRGB',-437,230)
    rr=tint.color_ramp
    rr.interpolation='B_SPLINE'
    rr.elements[0].color=(.00041,.0015,.006,1)
    rr.elements[1].color=S._rgba(S.CONTACT)
    for t in (.08,.26,.53,.77):
        c=rr.elements.new(t)
        c.color=tuple(v*t**a for v,a in zip(S._rgba(S.CONTACT),(2.28,1.425,1.08)))+(1,)
    link(components.outputs[1],tint.inputs[0])
    link(tint.outputs[0],p.inputs['Emission Color'])
    bump=input_node(mat,'Bump',-390,-90)
    bump.inputs['Strength'].default_value=.63
    bump.inputs['Distance'].default_value=.000074
    link(components.outputs[2],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])



def arc(x,y,w,h,start,end,n):
    return [(x+w*cos(start+(end-start)*i/n),y+h*sin(start+(end-start)*i/n)) for i in range(n+1)]

def outlines():
    # One line of routing, laid out in mm, with a 0.54 mm cutter. Two
    # loops on the three closed letters. No dependence on installed fonts.
    a=arc
    return {
        'L': [[(0,3.86),(.54,3.86),(.54,.49),(2.51,.49),(2.51,0),(0,0)]],
        'U': [[(0,3.86)]+a(1.46,1.29,1.46,1.34,pi,2*pi,20)+[(2.92,3.86),
               (2.38,3.86)]+a(1.46,1.33,.92,.87,0,-pi,18)+[(.54,3.86)]],
        'N': [[(0,0),(0,3.86),(.56,3.86),(2.46,.98),(2.46,3.86),
               (2.99,3.86),(2.99,0),(2.435,0),(.53,2.88),(.53,0)]],
        'A': [[(0,0),(1.34,3.86),(1.98,3.86),(3.33,0),(2.74,0),(2.4,.987),(.917,.987),(.58,0)],
              [(1.08,1.476),(2.242,1.476),(1.661,3.206)]],
        'R': [[(0,0),(0,3.86)]+a(1.653,2.772,1.19,1.088,.5*pi,-.4*pi,20)
             +[(3.04,0),(2.385,0),(1.4,1.666),(.54,1.666),(.54,0)],
             [(.54,2.16),(.54,3.36)]+a(1.602,2.76,.675,.6,.5*pi,-.5*pi,16)],
        'C': [a(1.617,1.93,1.62,1.99,.127*pi,1.88*pi,34)+
              a(1.64,1.93,1.095,1.48,1.887*pi,.122*pi,31)],
        'O': [a(1.647,1.93,1.654,1.993,0,tau,44)[:-1],a(1.647,1.93,1.096,1.465,tau,0,40)[:-1]],
        'T': [[(0,3.86),(2.927,3.86),(2.927,3.365),(1.74,3.365),
               (1.74,0),(1.19,0),(1.19,3.365),(0,3.365)]]
    }

def letter_loops(cx,cz):
    from mathutils import Vector
    glyphs=outlines()
    x=0.
    loops=[]
    rng=random.Random(SEED+7)
    text='LUNAR CONTACT'
    for i,c in enumerate(text):
        if c==' ':
            x+=1.39
            continue
        z=cz-1.93+rng.uniform(-.009,.009)
        # A narrow dark edge, even in very oblique views.
        for index,loop in enumerate(glyphs[c]):
            pts=[Vector((u+x+rng.uniform(-.005,.005),v+z+rng.uniform(-.005,.005))) for u,v in loop]
            area=sum(a.x*b.y-b.x*a.y for a,b in zip(pts,pts[1:]+pts[:1]))
            if (area<0)!=(index==0):
                pts.reverse()
            # Lacquer rounds the outside corners of the routed strokes.
            rounded=[]
            for j,pt in enumerate(pts):
                a=pts[j-1]-pt
                b=pts[(j+1)%len(pts)]-pt
                if min(a.length,b.length)>.28 and a.x*b.y>a.y*b.x:
                    u=.072*a.normalized()
                    v=.072*b.normalized()
                    rounded.extend((pt+u,pt+.25*(u+v),pt+v))
                else:
                    rounded.append(pt)
            loops.append(rounded)
        x+=max(u for u,v in glyphs[c][0])+LETTER_GAP.get(text[i:i+2],0.)
    for path in loops:
        for pt in path:
            pt.x=cx+(pt.x-x*.5)*.973
    return loops

def relief(loops,depth):
    """Offset each path in its own plane, with a bounded miter."""
    from mathutils import Vector
    result=[]
    for path in loops:
        outline=[]
        for i,pt in enumerate(path):
            right=(path[(i+1)%len(path)]-pt).normalized()
            left=(pt-path[i-1]).normalized()
            avg=(left+right)*.5
            shift=Vector((-avg.y,avg.x))*depth/max(.33,avg.length_squared)
            outline.append(pt+shift)
        result.append(outline)
    return result

def engraving(bench,p,cx,cz,index):
    """Recessed legend in an EL lightplate. A real open aperture above
    the two luminous words replaces floating lettering and its cast shadow."""
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import Vector
    loops=letter_loops(cx,cz)
    face=2.52 if not index else .195
    depth=.145
    def fill(name,paths,d,m):
        flat=[]
        constraints=[]
        for path in paths:
            start=len(flat)
            flat.extend(path)
            constraints.append(list(range(start,len(flat))))
        verts,_,tris,_,_,owners=delaunay_2d_cdt(flat,[],constraints,1,.00001,True)
        v=[xyz(q.x,q.y,d) for q in verts]
        # Odd overlap fills the strokes, preserving counters on A, R and O.
        f=[face for face,inside in zip(tris,owners) if len(inside)%2]
        return bench.k.mesh(name,v,f,m,p)
    openings=relief(loops,.112)
    if index==0:
        # Top panel, clear of timer, bezel and both screws.
        contour=[]
        for j,(x,z) in enumerate(((16.5,201.4),(-54.7,201.4),(-54.7,93.2),(16.5,93.2))):
            contour.extend(Vector(pt) for pt in arc(x,z,.92,.92,j*pi/2,(j+1)*pi/2,7))
        fill('Etched plate',[contour]+openings,face,bench.enamel)
    fill('LUNAR CONTACT',loops,face-depth,bench.legend)
    fill('Overprint',loops,face-depth+.025,bench.clearcoat)
    # Lip tapers from panel paint down to a slightly smaller luminous inlay.
    v=[]; f=[]
    for outer,inner in zip(openings,loops):
        off=len(v)
        n=len(outer)
        for path,d in ((outer,face),(inner,face-depth)):
            v.extend(xyz(q.x,q.y,d) for q in path)
        for i in range(n):
            j=(i+1)%n
            f.append((off+i,off+n+i,off+n+j,off+j))
    bench.k.mesh('Engraved lip',v,f,bench.edge,p)


class Strokes:
    """Collect planar printing into a single mesh for each static display."""
    def __init__(self):
        self.verts=[]
        self.faces=[]

    def mesh(self,name,verts,faces,mat,parent):
        # Implements the small interface used by shared._number().
        a=len(self.verts)
        self.verts.extend(verts)
        self.faces.extend(tuple(i+a for i in face) for face in faces)

    def dash(self,x,z,w,h):
        a=len(self.verts)
        self.verts.extend(xyz(x+u*w,z+v*h,10.234)
                          for u,v in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)))
        self.faces.append((a,a+1,a+2,a+3))

def engine_tremor(j):
    """Small forced motion in the powered approach. This settles at
    cutoff. Values in mm on the selector grip, ≈3–4 pixels at maximum."""
    def pulse(t,w):return math.exp(-((j-t)/w)**2)
    force=.044+.082*pulse(228,9)+.051*pulse(262,8)+.071*pulse(319,6)
    gate=max(0.,min(1.,(j-192)/12.,(356-j)/6.))
    phase=(j-223)*tau/B.FPS
    return force*gate*(.86*sin(3.43*phase+.36*sin(.92*phase))+.38*sin(5.67*phase+.53))


class Bench:
    def __init__(self,group):
        k=self.k=S._Kit('BLUE_P1')
        k.collection=group
        self.rand=random.Random(SEED)
        self.panel=B.ob('CAB_Core.Panel1')
        self.enamel=grain(k.mat('Haze grey','74899D',.269,.487),165,26,3320,.064)
        self.switchplate=grain(k.mat('Control grey','697C8C',.317,.476),141,26,2890,.056)
        self.meterblock=grain(k.mat('Meter grey','707F95',.298,.469),163,22,3390,.05)
        self.deck=grain(k.mat('Fascia','5C707E',.222,.505),114,18,3920,.065)
        self.coatings=(self.deck,self.enamel,self.switchplate,self.meterblock)
        wear=handling()
        for coat in self.coatings:
            worn_enamel(coat,wear)
        self.frame=grain(k.mat('Cast alloy','65737C',.4,.4),175,17,4900,.08)
        self.bright=grain(k.mat('Turned nickel','B8C7D0',.836,.222),520,.34,7900,.053)
        nickel_finish(self.bright)
        self.rolled=turned_surface(k)
        self.knurl=grain(k.mat('Knurled nickel','748A96',.611,.287),434,6.6,5200,.157)
        self.sleeve_mat=grain(k.mat('Ebonite','34393B',.14,.416),548,23,4120,.17)
        self.black_chrome=grain(k.mat('Oxide','495966',.47,.342),531,.41,7000,.078)
        self.steel=grain(k.mat('Steel','8B9193',.91,.32),640,.9,7300,.062)
        self.boot=grain(k.mat('Isolator','24282D',.025,.57),680,20,5200,.22)
        self.shade=k.mat('Crevice','111315',0,.74)
        self.black=grain(k.mat('Dial','15191B',.05,.54),700,12,4200)
        self.graphite=grain(k.mat('Arrow','22272B',.23,.377),565,13,3600,.19)
        self.white=grain(k.mat('Scale paint','B5BAB8',.04,.59),1670,9,4820,.153)
        self.belt=grain(k.mat('Ivory polyester','C5CED2',.035,.58),246,11,3650,.037)
        self.ribbon=tape_finish(k)
        self.rail=grain(k.mat('Meter frame','435B67',.58,.287),366,5.6,3800,.136)
        self.rail2=grain(k.mat('Meter frame II','53565C',.489,.341),253,4.6,3900,.142)
        self.guide=grain(k.mat('Tape guides','76858A',.69,.314),231,1.7,3300,.08)
        self.chart=grain(k.mat('Silk screen','949EAC',.07,.59),180,7,3400,.045)
        # Blue-grey smoked acrylic attenuates just the existing EL etch
        # behind the moving indices. The exposed rails are lit by the cabin.
        self.grey=k.mat('ND','444644')
        tr=input_node(self.grey,'BsdfTransparent',0,180)
        # A sprayed non-reflective layer. Fine variation in optical density
        # over the screen-printed rule applies equally to numbers and ticks.
        wire=self.grey.node_tree.links.new
        source=input_node(self.grey,'TexCoord',-942,362)
        tooth=input_node(self.grey,'TexNoise',-732,370)
        tooth.inputs['Scale'].default_value=438.
        tooth.inputs['Detail'].default_value=3.7
        wire(source.outputs['Object'],tooth.inputs[0])
        tint=input_node(self.grey,'MixRGB',-394,283)
        tint.inputs[1].default_value=(.094,.099,.111,1)
        tint.inputs[2].default_value=(.232,.236,.24,1)
        wire(tooth.outputs[0],tint.inputs[0])
        wire(tint.outputs[0],tr.inputs[0])
        self.grey.node_tree.links.new(tr.outputs[0],
                              self.grey.node_tree.nodes['Material Output'].inputs[0])
        self.satin=grain(k.mat('Fastener','939FA8',.66,.338),1113,6.61,6100,.157)
        self.plated=grain(k.mat('Blued fastener','758289',.61,.327),1245,5.53,5830,.156)
        self.tool=grain(k.mat('Exposed zinc','9FABAA',.648,.284),623,8.2,5680,.143)
        self.bruise=k.mat('Bruised paint','434849',.31,.57)
        self.mould=grain(k.mat('Mould joint','414644',.094,.487),433,19,4720,.193)
        self.tip=grain(k.mat('Grip polymer','84928B',.035,.337),673,11,5250,.127)
        self.alclad=grain(k.mat('Exposed alloy','9AA4AC',.574,.439),627,6,4130,.157)
        self.bare=k.mat('Bare alloy','C2C7C8',.59,.35)
        self.faded=k.mat('Matted paint','989C9D',.23,.6)
        self.polish=k.mat('Rubbed paint','89929A',.39,.27)
        self.patch=k.mat('Match paint','576274',.32,.58)
        self.seal=grain(k.mat('Telltale','9B462B',.038,.354),630,23,4790,.162)
        self.glass=thin_glass(k,'Instrument crystal',.107,(.887,.948,.988))
        # Residual cool reflection from the coating on the flat covers.
        princ(self.glass).inputs['Base Color'].default_value=(.605,.786,.963,1.)
        frost_cover(self.glass)
        self.crystal=self.glass.copy()
        self.crystal.name='BLUE_Cover crystal'
        instrument_crystal(self.crystal)
        self.resin=thin_glass(k,'Blue filter',.069,(.61,.902,.995))
        finish_glass(self.resin)
        self.legend=bpy.data.materials['CAB_Core.Legend']
        self.clearcoat=k.mat('Overprinted lacquer','E1DCCA')
        self.edge=grain(k.mat('Lightplate cut','636D7C',.08,.445),450,4,3500)
        self.print_lacquer()
        self.timer=bpy.data.materials['CAB_Core.Timer']

    def print_lacquer(self):
        # The diffusion coating over the engraving varies in thickness
        # without breaking the stroke or adding an emission channel.
        m=self.clearcoat
        link=m.node_tree.links.new
        uv=input_node(m,'TexCoord',-1080,430)
        scatter=input_node(m,'TexNoise',-860,360)
        scatter.inputs['Scale'].default_value=1930.
        scatter.inputs['Detail'].default_value=4.
        link(uv.outputs['Object'],scatter.inputs[0])
        ramp=input_node(m,'ValToRGB',-600,320)
        ramp.color_ramp.elements[0].position=.25
        ramp.color_ramp.elements[0].color=(.48,.47,.42,1)
        ramp.color_ramp.elements[1].position=.64
        ramp.color_ramp.elements[1].color=(.9,.908,.852,1)
        link(scatter.outputs[0],ramp.inputs[0])
        resin=input_node(m,'BsdfTransparent',-290,322)
        link(ramp.outputs[0],resin.inputs[0])
        link(resin.outputs[0],m.node_tree.nodes['Material Output'].inputs[0])

    def box(self,name,x,z,d,w,h,th,mat,r=0,p=None,angle=0):
        return self.k.box(name,xyz(x,z,d),(M*w,M*th,M*h),mat,p or self.panel,
                          (0,angle,0),bevel=M*r)

    def label(self,name,s,x,z,d,h,mat=None,p=None,width=None):
        return self.k.text(name,s,xyz(x,z,d),h*M,mat or self.white,p or self.panel,
                           width=width*M if width else None)

    def disk(self,name,x,z,d,r,th,mat,p=None,bevel=.08,n=36):
        return self.k.cyl(name,xyz(x,z,d),r*M,th*M,mat,p or self.panel,FRONT,n=n,bevel=M*bevel)

    def lathe(self,name,p,x,z,profile,mat,n=84,cap=None,distort=None):
        """Revolve a (radius, depth) section. From backside, up outer edge,
        in across crown, down inside. Supplied cap pivots are in local XY."""
        v=[]; f=[]
        for j,(r,d) in enumerate(profile):
            for i in range(n):
                a=i*tau/n
                rad,h=distort(a,r,d) if distort else (r,d)
                v.append((M*rad*cos(a),M*rad*sin(a),M*h+(cap.location.y if cap else 0.)))
                if j:
                    a=n*(j-1)+i
                    b=n*(j-1)+(i+1)%n
                    f.append((a,b,b+n,a+n))
        if profile[-1][0]<.5:
            f.append(tuple(range(len(v)-n,len(v))))
        data=self.k._geo(name,v,f,mat,True)
        if mat==self.rolled:
            barrel_uv(data,n,profile,.271 if name=='Socket' else .17)
        if cap:
            cap.modifiers.clear()
            cap.data=data
            return cap
        return self.k._obj(name,data,xyz(x,z,0),FRONT,p)

    def isolator(self,p,x,z,n,index):
        phase=(3.63,2.47)[index]
        def seam(a,r,d):
            # Flash line and compression at the join of a moulded washer.
            pin=abs(math.remainder(a-phase,tau))
            ripple=.029*sin(a*14+.4)+.015*cos(73*a+1.8)
            gap=math.exp(-(pin/.033)**2)
            flash=math.exp(-((pin-.048)/.024)**2)
            return (r+.06*sin(a*3)+ripple-gap*.172+flash*.088,
                    d-.112*gap+.59*ripple+.04*flash)
        self.lathe('Rubber seat',p,x,z,[(15.43,-.3),(15.62,.06),(15.63,.43),
            (15.6,.85),(15.48,1.11),(15.17,1.27),(14.6,1.29),(13.7,1.17),(13.7,0)],
            self.boot,n,distort=seam)
        self.lathe('Insulator',p,x,z,[(13.4,2),(13.46,4.95),(13.62,5.16),
            (13.67,5.77),(13.66,6.27),(13.59,6.54),(13.4,6.84),(13.08,6.97),
            (12.81,7),(12.65,6.95),(12.61,6.89),(12.53,6.68),(12.35,2.9)],
            self.sleeve_mat,n,distort=seam)
        if index: return
        # Two exposed mould parting lines, one flattened under the threaded
        # shoulder and one higher on the insulating sleeve. Small local splits.
        for label,angle,r,d in (('Skirt flash',3.63,15.61,.521),
                                ('Insulator seam',4.72,13.65,6.042)):
            v=[];f=[]
            for i in range(152):
                a=2.58+i*.0242
                gap=math.exp(-((a-angle)/.076)**2)
                excess=.079+.026*sin(39*a)+.021*cos(87*a+.425)
                for off,lip in ((-.10,-.101),(-.038,excess),(.02,excess*.9),(.069,-.053)):
                    R,H=seam(a,r+lip,d+off+.027*cos(a*7)-(.15+lip)*gap)
                    v.append(xyz(x+R*cos(a),z+R*sin(a),H))
                if i:
                    for t in (0,1,2):
                        a0=4*(i-1)+t
                        f.append((a0,a0+4,a0+5,a0+1))
            self.k.mesh(label,v,f,self.mould,p,True)

    def sleeve(self,p,x,z,n,index):
        """Turned snap-in socket, insulating collar and fluted cap."""
        def nick(a,r,d):
            # The pair of tiny nicks are at the shoulders of the seat.
            for angle,depth in ((3.257,5.195),(4.23,1.82)):
                loss=math.exp(-((a-angle+.039*(d-depth))/.031)**2-((d-depth)/.33)**2)
                r-=.113*loss
                d-=.083*loss
            return r+.012*sin(8*a)+.004*cos(49*a),d+.006*sin(17*a+.6*d)
        self.lathe('Socket',p,x,z,[(14.45,1.02),(14.97,1.19),(15.12,1.37),(15.14,1.61),
            (15.12,1.76),(14.95,1.94),(14.9,2.02),(14.76,2.08),(14.72,2.19),
            (14.72,2.43),(14.7,2.47),(14.68,2.49),(14.7,2.54),(14.72,2.57),
            (14.72,3.63),(14.68,3.68),(14.60,3.70),(14.6,3.77),(14.68,3.79),
            (14.72,3.83),(14.72,4.17),(14.68,4.24),(14.54,4.41),(14.49,4.59),
            (14.44,4.98),(14.35,5.15),(14.13,5.29),(13.83,5.34),
            (13.55,5.29),(13.44,5.14),(13.32,1.)],self.rolled if not index else self.bright,n,distort=nick)
        # Dark oxide under the replaceable cap. The rolling tool does not
        # reach the final few tenths at either end of this bushing.
        flutes=GRIP_FLUTES[index]
        def flute(a,r,d):
            depth=max(0,min(1,(d-7.32)*3,(9.54-d)*3))
            radius=r+depth*(.118+.019*cos(a*16))*(cos(a*flutes+.2+.121*d)-.32)
            return radius,d
        self.lathe('Fluted grip',p,x,z,[(12.47,6.52),(12.66,6.76),(12.72,7.16),
            (12.74,7.32),(12.825,7.61),(12.826,9.224),(12.72,9.48),(12.5,9.68),
            (12.13,9.73),(11.59,9.63),(11.59,8.55),
            (11.85,8.47),(12.57,8.33),(12.57,6.94),(12.47,6.52)],self.knurl,4*flutes,distort=flute)
        # A broad internal chamfer reflects the blue at grazing angles,
        # leaving a much narrower warm cabin glint on the convex outer lip.
        def rolling(a,r,d):
            lip=max(0,min(1.,(d-10.41)*1.8))
            flat=.008*cos(9*a+.91)+.005*sin(31*a+.1)-.0065*sin(5*a)
            return r+flat*lip,d+.61*flat*lip
        self.lathe('Ferrule',p,x,z,[(12.52,9.54),(12.67,9.61),(12.84,9.77),(12.88,9.96),
            (12.88,10.84),(12.86,11.17),(12.84,11.399),(12.78,11.52),
            (12.68,11.575),(12.588,11.575),(12.492,11.546),(12.364,11.486),
            (12.142,11.365),(11.971,11.259),(11.895,11.197),(11.79,11.06),
            (11.72,10.866),(11.64,10.701),(11.609,10.47),(11.59,9.53)],self.rolled if not index else self.bright,n,distort=rolling)

    def diffuser(self,p,x,z,n):
        cap=panel_children(p,'LUNAR CONTACT')[0]
        self.lathe('Diffuser',p,x,z,[(CAP_RADIUS,7.3),(CAP_RADIUS,7.89),(12.36,8.17),
            (11.76,8.41),(11.73,9.16),(11.69,9.56),(11.66,10.15),
            (11.54,10.39),(11.37,10.65),(11.18,10.82),(10.85,10.93),(10.67,10.74),(10.42,10.73),
            (10.25,10.81),(9,11.07),(7,11.42),(5,11.65),(3,11.77),(1.6,11.84),(.18,11.87)],
            bpy.data.materials[B.CONTACT_MAT],n,cap)
        self.lathe('Domed glass',p,x,z,[(11.72,10.37),(11.65,10.58),(11.58,10.79),(11.45,10.98),
            (11.26,11.23),(10.98,11.30),(10.89,11.31),(10.79,11.35),(10.41,11.44),
            (10.09,11.60),(9.65,11.75),(9,11.92),(7,12.33),(5,12.59),(3,12.78),
            (1.6,12.85),(.18,12.87)],self.resin,n)

    def contact(self,p,index):
        x,_,z=(v*1000 for v in B.CONTACT_POS[index])
        n=CAP_FACETS[index]
        for o in p.children:
            if part(o) in ('Lens cut','Shadow','Socket') or panel_label(o,'LUNAR CONTACT'):
                retired(o)
        self.isolator(p,x,z,n,index)
        self.sleeve(p,x,z,n,index)
        self.diffuser(p,x,z,n)
        engraving(self,p,x-(5.33 if not index else 0),z+(23.77 if not index else 20.8),index)

    def plate(self):
        p=self.panel
        enclosure=panel_children(p,'Enclosure')[0]
        enclosure.data=enclosure.data.copy()
        enclosure.data.name='BLUE_Enamel'
        enclosure.data.materials[0]=self.deck
        self.enclosure=enclosure
        self.box('Seam',-19.1,147.3,.31,75.2,112.2,1.13,self.shade,.37)
        self.surround('Light plate',-19.1,147.3,74.56,111.56,1.68,
                      [(0,.35),(0,1.29),(.035,1.58),(.51,2.39),(.64,2.49),(.76,2.52)],self.enamel)
        self.box('Instrument cutout',84,65.3,1.8,140.1,83.6,4.1,self.shade,1.65)
        self.box('Meter block',84,65.32,3.74,139.46,82.84,6.1,self.meterblock,1.55)
        self.box('Scale switch joint',-5.5,35.1,.31,48,41.8,1.13,self.shade,.33)
        self.box('Scale switch plate',-5.5,35.1,1.32,47.47,41.09,2.27,self.switchplate,.86)
        self.selector()

    def selector(self):
        p=self.panel
        # Printed on this plate rather than cut through to the EL backing.
        for text,z,h in (('X-POINTER',50,2.79),('SCALE',45.91,2.77),
                         ('HI MULT',41.91,2.07),('LO MULT',19.24,2.07)):
            glyphs=self.label('Multiplier',text,-5.5,z,2.47,h).data
            glyphs.resolution_u=14
            glyphs.space_character=1.09
        self.lathe('Lock washer',p,-5.5,30,
                   [(7.2,2.432),(7.62,2.467),(7.74,2.51),(7.79,2.61),
                    (7.79,2.839),(7.72,2.91),(7.61,2.969),(5.6,2.97),
                    (5.6,2.416)],self.black_chrome,88)
        nut=self.disk('Switch boss',-5.5,30,4.01,7.23,2.13,self.steel,bevel=.228,n=6)
        nut.rotation_euler.rotate_axis('Z',.126)
        self.lathe('Bushing',p,-5.5,30,
                   [(4.4,4.94),(4.91,5.08),(4.98,5.27),(4.95,5.46),(4.72,5.58),
                    (4.74,5.71),(4.82,5.82),(4.51,6.64),(4.02,7.06),(3.26,7.41),
                    (2.48,7.46),(.12,7.24)],self.boot,68)
        pivot=self.k.empty('Lever pivot',xyz(-5.5,30,6),parent=p)
        self.k.rod('Toggle',xyz(0,0,0),xyz(0,-6,15),.0023,self.bright,pivot,n=28)
        # Dipped insulating sleeve with a very slight raised ring near the
        # seating edge. Its dull end catches one soft highlight below focus.
        grip=self.lathe('Tip',pivot,0,0,
             [(2.12,10.71),(2.82,10.72),(3.16,10.79),(3.29,10.93),
              (3.37,11.34),(3.33,11.73),(3.31,13.14),(3.31,18.97),
              (3.37,20.),(3.29,20.55),(3.1,20.92),(2.73,21.177),
              (2.5,21.33),(1.8,21.46),(.3,21.503)],self.tip,48)
        grip.rotation_euler.x=pi*.5+math.atan(.4)
        # Backlash within its detent only. The index does not change scale.
        for t in range(192,357):
            pivot.rotation_euler.x=engine_tremor(t)/20.
            pivot.rotation_euler.z=.58*engine_tremor(t-1)/20.
            pivot.keyframe_insert('rotation_euler',index=0,frame=t)
            pivot.keyframe_insert('rotation_euler',index=2,frame=t)
        B.on_J(pivot)

    def surround(self,name,x,z,w,h,rad,section,material,p=None):
        """Small radiused window with an undercut and a rolled lip."""
        # Gentle fluctuations in compression and edge width along the long
        # edges of the two captured crystals. Keep the scale itself straight.
        v=[]; f=[]
        shaped=name in ('Window lip','Crystal retainer','Gasket') and x in (38,84)
        sides=((1,1),(-1,1),(-1,-1),(1,-1))
        def profile(offset):
            pts=[]
            for q,(sx,sz) in enumerate(sides):
                for i in range(8):
                    angle=(i/7+q)*pi/2
                    pts.append((sx*(w/2-rad)+(rad-offset)*cos(angle),
                                sz*(h/2-rad)+(rad-offset)*sin(angle)))
                if shaped:
                    # More support along the extruded edges lets the glint
                    # change width by fractions of a millimetre.
                    n=23 if q%2 else 10
                    a,b=pts[-1]
                    for k in range(1,n):
                        edge=1.-2*k/n
                        pts.append((a,b*edge) if q%2 else (a*edge,b))
            return pts
        for j,(offset,d) in enumerate(section):
            rim=profile(offset)
            n=len(rim)
            for a,b in rim:
                depth=d
                if shaped:
                    phase=.419*a+.284*b+.253*x
                    pressure=.793*sin(phase)+.539*cos(phase*1.63-.53)+.34*sin(.94*b+.57*a)
                    a+=.024*pressure
                    b+=.018*sin(2.76*phase+.57*d)
                    if name=='Gasket':
                        depth+=.036*pressure
                        a+=.044*cos(.78*b+offset)
                    else:
                        depth+=.023*pressure+.018*sin(b*.57-.213*a+1.19*offset)
                        # One small flattened section between the spring clips.
                        if a<0 and x==38:
                            depth-=.052*math.exp(-((b+10.3)*.47)**2)*math.exp(-((offset-1.23)/.47)**2)
                v.append(xyz(x+a,z+b,depth))
            if j:
                for i in range(n):
                    a=(j-1)*n+i
                    b=(j-1)*n+(i+1)%n
                    f.append((a,b,b+n,a+n))
        return self.k.mesh(name,v,f,material,p or self.panel,True)

    def cursor(self,servo,x,j):
        # Retain the original action. Give the right-hand index the
        # differential only, all baked into the same J time as the servo.
        depth=-servo.location.y/M
        dx=servo.location.x/M
        for sign in (-1,1):
            v=[]; f=[]
            rise=(0,0,4.25)[j] if sign==-1 else (0,1.28,5.23)[j]
            # The opposing tips skim the inner margins of the tapes.
            shape=[(15.69,.467),(11.67,.467),(11.67,1.868),(8.47,0),
                   (11.67,-1.868),(11.67,-.467),(15.69,-.467)]
            for d in (8.79,9.047):
                v.extend(xyz(x+sign*u-dx,z+rise,d-depth) for u,z in shape[::sign])
            f.append(tuple(range(6,-1,-1)))
            f.append(tuple(range(7,14)))
            for a in range(7):
                b=(a+1)%7
                f.append((a,b,b+7,a+7))
            if sign<0:
                servo.data=self.k._geo('Reference arrow',v,f,self.graphite,False)
                self.k._bevel(servo,.000092)
                continue
            needle=self.k.mesh('Follower '+INSTRUMENTS[j][1],v,f,self.graphite,servo,bevel=.000092)
            if not servo.animation_data: continue
            travel=next(fc for fc in servo.animation_data.action.fcurves
                        if fc.data_path=='location' and fc.array_index==2)
            for t in range(165,305,2):
                # The command moves slightly before the actual thrust.
                # Paired oxidizer gauges change less than the fuel gauges.
                if j==0:
                    diff=travel.evaluate(t+2.4)-travel.evaluate(t)
                else:
                    diff=(travel.evaluate(228)-travel.evaluate(t))*(.38 if j==1 else .56)
                needle.location.z=diff
                needle.keyframe_insert('location',index=2,frame=t)
            if j<2:
                # Leave base's P66 trims intact. Layer the small response
                # of the moving armature and its bearing clearance over them.
                # The lighter CMD pointer leads ENG, the thermostatic pair
                # are more heavily damped. No change to the contact circuit.
                for t in range(192,357):
                    env=max(0,min(1,(t-192)/10,(356-t)/7))
                    flutter=engine_tremor(t)
                    if j==0:
                        actual=.78*flutter+.054*sin(.933*t+.58*cos(.22*t))*env
                        request=.65*engine_tremor(t+.8)+.041*sin(1.065*t-.42)*env
                    else:
                        actual=.234*flutter+.062*math.tanh((t-241.)/3.8)*env
                        request=.176*engine_tremor(t-.6)+.038*math.tanh((t-249.)/5.7)*env
                    servo.delta_location.z=M*actual
                    needle.delta_location.z=M*(request-actual)
                    servo.keyframe_insert('delta_location',index=2,frame=t)
                    needle.keyframe_insert('delta_location',index=2,frame=t)
            B.on_J(servo,needle)

    def scale_cover(self,x,j):
        """Lightly crowned glass, edge-ground and captured under the rubber."""
        def edges(half,crown):
            left=[(-half+t,-d) for t,d in ((0,.67),(.48,.37),(.89,.161),(1.26,.087),
                                              (1.73,.077),(2.02,.044))]
            left+=[(-half*u/7,crown*(1-(u/7)**2)) for u in range(6,0,-1)]
            return left+[(0,crown)]+[(-a,d) for a,d in reversed(left)]
        xx=edges(16.37,.214)
        zz=edges(31.96,.390)
        v=[];f=[]
        for iz,(z,hz) in enumerate(zz):
            for ix,(u,hx) in enumerate(xx):
                # A small rake of each pane in the compressible packing.
                d=10.354+hx+hz+(.007,-.008,.013)[j]*u+(-.005,.004,.002)[j]*z
                d+=.013*sin(.27*u+.154*z+.89*j)*cos(.112*z+.084*u)
                v.append(xyz(x+u,z+64.15,d))
                if ix*iz:
                    n=len(xx)
                    k=len(v)-1
                    f.append((k-n-1,k-n,k,k-1))
        cover=self.k.mesh('Scale glass',v,f,self.crystal if j<2 else self.glass,self.panel,True)
        if j<2:
            panel_uv(cover,lambda a,b: ((j+.5+(a-x)/32.74)*.5,.5+(b-64.15)/63.92))

    def belt_return(self,x,side,j):
        """Matte tapes run over a pair of small drums behind the slot."""
        # Roll ends progressively into shade, ink travels with the index.
        profile=[(34.0,8.06),(34.22,8.25),(34.53,8.414),(35.11,8.545),
                 (36.16,8.60),(37.42,8.615),(62.28,8.624),
                 (87.46,8.605),(88.21,8.58),(89.12,8.529),
                 (89.74,8.424),(90.09,8.235),(90.27,8.064)]
        section=[(-3.22,-.41),(-3.19,-.198),(-3.13,-.113),(-3.,-.069),
                 (-2.73,-.034),(-2.36,-.012),(-.95,.005),(1.6,-.005),(2.54,-.021),
                 (2.95,-.07),(3.14,-.16),(3.21,-.34)]
        v=[]; f=[]
        centre=x+11.99*side
        for iz,(z,d) in enumerate(profile):
            for ix,(u,h) in enumerate(section):
                v.append(xyz(centre+u+.00062*(z-62)*(side+j),z,d+h+.024*side*u))
                if iz*ix:
                    k,n=len(v)-1,len(section)
                    f.append((k-n-1,k-n,k,k-1))
        track=self.k.mesh('Side track',v,f,self.ribbon if j<2 else self.belt,self.panel,True)
        if j<2:
            index=2*j+int(side>0)
            panel_uv(track,lambda a,b: ((index+.5+(a-centre)/6.44)*.25,(b-34.)/56.27))
        # The outside edge of each belt is captured. The arm of the index
        # emerges from the slot under the guide, clear of the cover.
        self.box('Guide channel',x+15.43*side,62.19,9.31,1.15,56.65,.39,self.guide,.146)
        self.box('Guide felt',x+15.99*side,62.19,8.58,.5,56.76,1.18,self.boot,.15)
        for z in (33.94,90.29):
            self.box('Roller shield',centre,z-.124,8.731,6.68,.715,.523,self.black_chrome,.162)

    def tape(self,j,servo,spec):
        x,title,lowtitle,unit,hightitle,lo,hi,divs=spec
        self.label('Propulsion',title,x,113.94,.047,3.16,self.belt)
        self.box('Pocket',x,64.15,6.96,36.5,67.5,.94,self.shade,.38)
        self.box('Card',x,64.15,7.63,34.9,65.89,.9,self.black,.29)
        self.surround('Case joint',x,64.15,40.7,71.45,4.0,
                      [(0,6.31),(.12,7.27),(.35,7.53),(.58,7.56),(.85,7.11)],self.boot)
        self.surround('Window lip',x,64.15,40,70.75,3.76,
                      [(0,6),(.04,8.34),(.16,8.89),(.88,10.56),
                       (1.09,10.78),(1.23,10.82),(1.79,10.82),(1.91,10.73),
                       (1.98,10.58),(2.04,10.43),(2.21,10.33),(2.4,10.31),
                       (2.8,10.31),(3.02,10.19),(3.07,7.15)],(self.rail,self.rail2,self.black_chrome)[j])
        self.surround('Crystal retainer',x,64.15,35.96,66.71,2.03,
                      [(0,10.35),(.06,10.47),(.16,10.54),(.38,10.53),
                       (.49,10.41),(.54,10.23)],self.guide)
        self.surround('Gasket',x,64.15,34.1,65,2.5,
                      [(0,8),(.03,10.5),(.22,10.68),(.67,10.64),
                       (1.17,10.29),(1.37,9.96),(1.4,7.7)],self.boot)
        self.scale_cover(x,j)
        for side,caption in ((-1,lowtitle),(1,hightitle)):
            self.label('Column label',caption,x+10.32*side,92.797,8.18,2.31,self.legend).data.space_character=1.09
            self.belt_return(x,side,j)
        if unit:
            self.label('Units','°F' if unit=='F' else unit,x,92.797,8.18,2.15,self.legend)
        if j in (0,2):
            # The small covered trim ports between the captive screws.
            self.box('Trim socket',x,102.48,6.91,5.38,4.7,.6,self.frame,.22)
            self.box('Port cap',x,102.48,7.31,4.68,4.36,.75,self.boot,.34)
        if j==2:
            for delta,word in ((-21.4,'DES'),(21.4,'ASC')):
                self.box('Index header',x+delta,88.6,6.84,2.72,10.6,.21,self.graphite,.08)
                for row,c in enumerate(word):
                    self.label('Index',c,x+delta,91.4-row*2.68,7.02,1.91)
        self.cursor(servo,x,j)
        # Fractional ticks in three distinct calibration ranges.
        v=[]; f=[]
        plate=random.Random(9096+j)
        for k in range(divs+1):
            z=37.55+k*50.8/divs
            major=k%10==0
            if major:
                self.label('Value',str(round(lo+(hi-lo)*k/divs)),x,z,8.19,2.73,self.legend).data.space_character=1.10
            width=4.52 if major else 3.07 if k%5==0 else 1.79
            th=.47 if major else .315 if k%5==0 else .196
            for side in (-1,1):
                a=x+side*8.8
                b=a-side*(width+plate.uniform(-.067,.052))
                thick=th*plate.uniform(.945,1.045)
                dz=plate.uniform(-.023,.023)
                if plate.random()<.112:
                    thick*=.885
                    dz+=plate.uniform(-.053,.057)
                z0=z+dz-thick*.5
                count=len(v)
                v.extend(xyz(u,w,8.14) for u,w in
                          ((min(a,b),z0),(max(a,b),z0),(max(a,b),z0+thick),(min(a,b),z0+thick)))
                f.append(tuple(range(count,count+4)))
        self.k.mesh('Etch '+title,v,f,self.legend,self.panel)
        self.k.mesh('Smoked strip',[xyz(x+u,z,8.264) for u,z in
                     ((-16.46,32.4),(16.46,32.4),(16.46,96),(-16.46,96))],
                     [(0,1,2,3)],self.grey,self.panel)

    def meters(self):
        p=self.panel
        for o in p.children:
            if o.location.z>0 and (panel_label(o,'RANGE') or panel_label(o,'RATE')):
                # Keep the cropped lower nameplates from flaring at the edge.
                o.data=o.data.copy()
                o.data.name='BLUE_Lower legend'
                o.location.z=.0203
                o.data.materials[0]=self.white
            if o.location.z<.022: continue
            if not part(o): continue
            if part(o) in ('Tape rim','Tape','Graduation') or (
                o.type=='FONT' and o.data.body in ('THRUST','TEMP','PRESS')):
                retired(o)
        servos=sorted((o for o in panel_children(p,'Cursor') if o.location.z>0),key=lambda o:o.location.x)
        for j,(spec,servo) in enumerate(zip(INSTRUMENTS,servos)):
            self.tape(j,servo,spec)

    def cross_pointer(self):
        p=self.panel
        face=next(o for o in panel_children(p,'Scale') if o.location.z>.03 and o.location.x<-.09)
        face.data=face.data.copy()
        face.data.name='BLUE_Silk card'
        face.data.materials[0]=self.chart
        self.surround('Cross pointer flange',-110,63,92.5,80,7.5,
                  [(0,.75),(0,6),(.59,7.36),(3,10.94),(3.6,11.61),(5,11.61),
                   (5.6,11.1),(5.9,10.36),(6.,6.32)],self.frame)
        self.box('X rail',-110,32,10.12,80,8,.17,self.graphite)
        self.box('Y rail',-145,63,10.12,9,70,.17,self.graphite)
        divs=Strokes()
        for i in range(-20,21):
            w=2.72 if i%5==0 else 1.35
            divs.dash(-105.5+i*1.58,35.96-w/2,.23,w)
            divs.dash(-140.7-w/2,66+i*1.445,w,.23)
            if i%5==0:
                self.label('X units',str(abs(i)),-105.5+i*1.58,32.18,10.27,1.71)
                self.label('Y units',str(abs(i)),-145.33,66+i*1.445,10.27,1.71)
        self.k.mesh('Pointer rule',divs.verts,divs.faces,self.white,p)
        self.label('X title','AZ RT     LAT VEL',-105,29.93,10.26,1.68)
        self.label('Y title','FWD VEL     ELEV',-148.35,66,10.26,1.7).rotation_euler.y=-pi/2
        self.k.mesh('Reticle glass',[xyz(x,z,11.34) for x,z in
                    ((-151,27),(-69,27),(-69,99),(-151,99))],
                    [(0,1,2,3)],self.glass,self.panel)
        # The X pointer reads body-frame horizontal velocity. Reconstruct
        # from the chassis motion at low multiplier, ~1.5 mm per ft/s.
        xt=panel_children(p,'X pointer')[0]
        zt=panel_children(p,'Y pointer')[0]
        xt.data=xt.data.copy()
        xt.data.name='BLUE_Vertical needle'
        xt.scale=(.77,.34,.916)
        xt.location.z=.066
        zt.data=zt.data.copy()
        zt.data.name='BLUE_Horizontal needle'
        zt.scale=(.908,.4,.72)
        zt.location.x=-.10699
        zt.location.y=-.01098
        for j in (6,52,104,166,204,222,240,249,295,312,318,324,332,341):
            a=B.pose(j-4)[0]
            b=B.pose(j+4)[0]
            yaw=B.pose(j)[1][2]
            vx=(b[0]-a[0])*B.FPS/(8*.3048)
            vy=(b[1]-a[1])*B.FPS/(8*.3048)
            xt.location.x=M*(-105.5-1.58*(vx*cos(yaw)+vy*sin(yaw)))
            zt.location.z=M*(66+1.445*(vx*sin(yaw)-vy*cos(yaw)))
            xt.keyframe_insert('location',index=0,frame=j)
            zt.keyframe_insert('location',index=2,frame=j)
        B.on_J(xt,zt)

    def cautions(self):
        """Panel drawing, row order. Keep the red tile and its lettering."""
        p=self.panel
        for o in p.children:
            if panel_label(o,'CES AC'):
                retired(o)
        for x in (-68,36):
            self.surround('Annunciator bezel',x,245,105.8,73.2,4.35,
                [(0,.7),(.14,5),(.5,6.35),(1.01,6.65),(1.83,6.61),(2.04,5.41)],self.frame)
        for col,row,name in CAUTIONS:
            self.label('Caution',name,-94+col*52,273-row*14,6.71,3.89,self.graphite)
        self.box('Number tag',146,256,.04,14.8,21,.22,self.graphite,.07)
        self.label('Panel number','1',146,256,.2,13,self.belt)

    def register(self,name,x,z,d,h,value):
        strip=Strokes()
        S._number(strip,self.panel,name,M*x,-M*d,M*z,M*h,value,self.timer)
        self.k.mesh(name,strip.verts,strip.faces,self.timer,self.panel)

    def event_timer(self,x,z,d):
        # Separate elapsed-time instrument, never a countdown to fuel exhaustion.
        # Reconstructed from the PDI instant only. No running mission time.
        p=self.panel
        for centre,tag in ((x-12.8,'MIN'),(x+12.8,'SEC')):
            self.label('Elapsed',tag,centre,175.3,2.56,2.93,self.belt)
        self.register('Elapsed min',x-12.8,z,d+.092,12.8,'12')
        for idx in range(2):
            for letter in 'abcdefg':
                loc=xyz(x+12.8+(idx-.5)*11.5,z,d+.092)
                segment=S._segment(self.k,p,'Elapsed sec',loc,.0128,self.timer,letter)
                prev=None
                for j in range(1,B.START['S6']):
                    elapsed=PDI_SECONDS+(j-1+(B.ELISION if j>=530 else 0))/B.FPS
                    digit=f'{int(elapsed)%60:02}'[idx]
                    on=letter in S._SEGS[digit]
                    if on==prev:continue
                    segment.hide_render=segment.hide_viewport=not on
                    segment.keyframe_insert('hide_render',frame=j)
                    segment.keyframe_insert('hide_viewport',frame=j)
                    prev=on
                B.on_J(segment)

    def counters(self):
        # Beyond the insert. Quantities and helium are estimates. The mission
        # timer has failed at an unreported instant during the descent.
        p=self.panel
        panel_children(p,'EVENT TIMER')[0].location.x=-.0155
        for obj in p.children:
            if panel_label(obj,'EVENT TIMER'):
                obj.location=xyz(-15.5,185.8,2.57)
            if panel_label(obj,'OXIDIZER'):
                obj.location.z=.189
        for x,z,w,s,h,d in [(-108,155,111,'9023447',12,7),(-15.5,155,64,None,13,7),
                            (56,172,46,'04',13.4,8),(56,140,46,'03',13.4,8),(125,155,64,'2700',13,7)]:
            self.surround('Register edge',x,z,w+4,30 if w!=46 else 26,5,
                          [(0,1),(.15,d-.6),(.83,d+.36),(1.32,d+.51),
                           (2.8,d+.52),(3.22,d+.13),(3.35,d-.3)],self.frame)
            if s:
                self.register('Readout',x,z,d+.105,h,s)
            else:
                self.event_timer(x,z,d)
            self.k.mesh('Register cover',[xyz(x+u*(w/2-1.05),z+v*(11.87 if w!=46 else 9.8),d+.38)
                        for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))],
                        [(0,1,2,3)],self.glass,p)
        self.label('Grouping','QUANTITY',56,199,.071,3.65)
        self.cautions()

    def trace(self,name,path,width,mat,lift=.011,seed=None):
        """Very thin irregular marks which follow the machined surface.
        A low crown lets just one edge pick up the panel practical."""
        v=[];f=[]
        rng=self.rand if seed is None else random.Random(seed)
        for j,(x,z,d) in enumerate(path):
            start=path[max(0,j-1)]
            end=path[min(j+1,len(path)-1)]
            dx,dz=end[0]-start[0],end[1]-start[1]
            r=(.016+max(0.,sin(pi*j/(len(path)-1)))**.53)*.5*width*rng.uniform(.72,1.18)
            inv=r/max(.0001,math.hypot(dx,dz))
            for sign in (-1,.08,1):
                v.append(xyz(x-sign*dz*inv,z+sign*dx*inv,d+.004+(1.-abs(sign))*lift))
            if j:
                a=3*(j-1)
                f.extend(((a,a+3,a+4,a+1),(a+1,a+4,a+5,a+2)))
        self.k.mesh(name,v,f,mat,self.panel,True)

    def screw(self,j,x,z,r):
        d=SCREW_DEPTHS[j]
        rng=random.Random(718+SEED+j)
        a=rng.uniform(-pi,pi)
        if j==5: a=-1.125
        if j==1: a=-2.87
        def orient(u,v,t):
            return x+u*cos(a)-v*sin(a),z+u*sin(a)+v*cos(a),d+t
        self.lathe('Counterbore',self.panel,x,z,
                   [(r+.48,d-.2),(r+.48,d+.067),(r+.36,d+.12),
                    (r+.23,d+.129),(r+.15,d+.084),(r+.08,d+.009)],self.frame,40)
        self.disk('Socket shadow',x,z,d-.03,r+.235,.19,self.shade,bevel=.03,n=40)
        # Two halves of a captive, slightly proud slotted screw. Radius the
        # head, then break the slot edge for the narrower glint along it.
        slot=rng.uniform(.249,.308)
        height=rng.uniform(.56,.705)
        arc_steps=18 if j not in SCUFFS else 30
        n=arc_steps+(12 if j in SCUFFS else 0)
        mark=rng.uniform(-.93,.93)
        v=[]; f=[]
        for side in (1,-1):
            for row,(radius,half,dep) in enumerate(((r-.14,slot,.024),(r-.02,slot,.17),
                    (r,slot,height-.24),(r-.03,slot,height-.156),
                    (r-.112,slot+.011,height-.073),(r-.201,slot+.049,height-.01),
                    (r-.293,slot+.107,height),(r-.392,slot+.151,height))):
                angle=math.asin(half/radius)
                start=len(v)
                for i in range(arc_steps):
                    theta=angle+(pi-2*angle)*i/(arc_steps-1)
                    v.append(xyz(*orient(side*radius*cos(theta),side*radius*sin(theta),dep)))
                # Driver pressure raises a slight burr on opposite sides
                # of the slot. The turned face remains flush and planar.
                for i in range(1,n-arc_steps+1):
                    u=radius*cos(angle)*(i*2./(n-arc_steps+1)-1.)
                    burr=math.exp(-((u-.9)/.35)**2)
                    notch=math.exp(-((side*u-mark)/.14)**2)
                    strain=(.0,.24,.44,.85,1.,.67,.39,.06)[row]
                    w=half+strain*(.065*burr+.093*notch)
                    h=dep+(.0,.0,.0,-.013,-.009,.014,.011,.0)[row]*(burr-notch)
                    v.append(xyz(*orient(side*u,side*w,h)))
                if row:
                    for i in range(n):
                        u,w=start+i,start+(i+1)%n
                        f.append((u-n,w-n,w,u))
            f.append(tuple(range(start,start+n)))
        head=self.k.mesh('Captive screw',v,f,self.plated if j in (1,4,8) else self.satin,self.panel,True)
        for offset in (7*n,14*n+1):
            head.data.polygons[offset].use_smooth=False
            for row in range(1,8):
                head.data.polygons[offset-row*n+1*(n-1)].use_smooth=False
        if j in SCUFFS:
            # The blade broke through the oxide at one driving corner, then
            # slipped over the slot. The streak ends at each edge of the split.
            for side in (-1,1):
                path=[]
                for i in range(13):
                    u=mark+side*.035*i+rng.uniform(-.021,.021)
                    t=slot+(.062 if i==0 else .136+i*.086)
                    path.append(orient(u,side*t,height+(.002 if i else -.026)))
                self.trace('Driver scar',path,.147,self.tool,.017)
                self.trace('Blade bruise',[orient(side*(.48+i*.072),
                              side*(slot+.08+.0033*i+rng.uniform(.01,.069)),height-.009)
                              for i in range(14)],.084,self.bare,.021)
                # Broken edge on the outer recess at the end of the slot.
                b=a+(pi if side<0 else 0)+rng.uniform(-.06,.17)
                route=[(x+(r+.38)*cos(b+i*.027),z+(r+.38)*sin(b+i*.027),d+.116)
                       for i in range(7)]
                self.trace('Seat nick',route,.213,self.tool,.027)
        if j in INSPECTION:
            direction,slip=INSPECTION[j]
            ax,az=cos(direction),sin(direction)
            # A dab drawn from the screw across its countersink, broken at
            # the joint. Keep the brush ridges on the convex meniscus.
            def dab(label,profile,shift):
                v=[];f=[]
                for i,(q,w,h) in enumerate(profile):
                    drift=shift+rng.uniform(-.045,.045)
                    for c in range(7):
                        u=c/3-1
                        hair=rng.uniform(-.026,.026)
                        offset=drift+u*w*(1.+rng.uniform(-.13,.14))
                        t=r+q+hair
                        depth=d+h+(.316*w+.014)*(1.-u*u)+hair*.5
                        if c in (0,6):depth-=.043
                        v.append(xyz(x+t*ax-offset*az,z+t*az+offset*ax,depth))
                        if i*c:
                            k=len(v)-1
                            f.append((k-8,k-7,k,k-1))
                self.k.mesh(label,v,f,self.seal,self.panel,True)
            dab('Lacquer',((-1.22,.074,height),(-1.1,.232,height),
                    (-.92,.3,height),(-.65,.336,height),(-.43,.273,height),
                    (-.202,.319,height-.01),(-.111,.287,height-.064),
                    (-.026,.27,height-.134),(.009,.294,height-.269),
                    (.015,.217,.225),(.002,.131,.071)),0.)
            dab('Lacquer tail',((.063,.143,.045),(.11,.189,.079),
                    (.18,.25,.113),(.27,.317,.127),(.385,.252,.115),
                    (.484,.231,.085),(.557,.194,.007),(.744,.156,.005),
                    (.884,.144,.002),(1.036,.064,.001)),slip)

    def chipping(self,cx,cz):
        # Breaks in the finish are local to the tool and to edges where one
        # panel bears on the next. Irregular remnants of primer show around
        # the alloy. Work on the flats just inside the turned-over edges.
        rng=random.Random(2258)
        def flake(x,z,d,w,h,t):
            steps=rng.randint(7,12)
            # Two nested ragged outlines with a bevel down to bare metal.
            v=[xyz(x,z,d+.011)]
            f=[]
            for i in range(steps):
                a=tau*i/steps
                u=w*cos(a)*rng.uniform(.64,1.11)
                s=h*sin(a)*rng.uniform(.48,1.29)
                dx=u*cos(t)-s*sin(t)
                dz=u*sin(t)+s*cos(t)
                for k,thick in ((rng.uniform(.46,.79),.012),(.83,.016),(1.,-.004)):
                    v.append(xyz(x+k*dx,z+k*dz,d+thick+rng.uniform(-.001,.001)))
            for i in range(steps):
                a,b=1+i*3,1+((i+1)%steps)*3
                f.extend(((0,a,b),(a,a+1,b+1,b),(a+1,a+2,b+2,b+1)))
            piece=self.k.mesh('Paint break',v,f,self.bruise,self.panel)
            piece.data.materials.append(self.alclad)
            piece.data.materials.append(self.faded)
            for face in piece.data.polygons:
                face.material_index=(1,0,2)[face.index%3]
        # Small groups of damaged edges, not a continuous exposed border.
        for x,z,d,turn,n in ((-42.03,92.6,2.52,.07,4),(-30.,92.55,2.52,-.05,3),
                             (-23.,54.51,2.455,.032,4),(6.98,53.88,2.455,-.44,3),
                             (16.02,82.1,6.79,pi*.5,3),(-50.85,98.4,2.52,-.39,3)):
            for i in range(n):
                size=.49 if i==0 else rng.uniform(.071,.269)
                l=0. if i==0 else rng.uniform(-2.3,1.8)
                flake(x+l*cos(turn),z+l*sin(turn)+rng.uniform(-.085,.114),d,
                      size,rng.uniform(.057,.194),turn+rng.uniform(-.212,.183))
        for i in range(5):
            t=rng.uniform(2.89,3.843)
            radius=rng.uniform(15.72,16.2)
            flake(cx+radius*cos(t),cz+radius*sin(t),0.,
                  rng.uniform(.12,.29),rng.uniform(.059,.132),t+pi*.5)

    def wear(self):
        # The calibration of the wear mask is shared by the pressed panel,
        # stepped shoulders and inset labels. These plates have no rotation.
        for ob in [self.enclosure]+list(self.k.collection.objects):
            if ob.type!='MESH' or ob.active_material not in self.coatings:
                continue
            panel_uv(ob,lambda u,v: ((u+ob.location.x/M+61.)/106.5,
                                     (v+ob.location.z/M-28.)/86.))
        # Three tool strikes at the keeper, at the meter clamp and on
        # the lower screws. Nearly all fit in the turn of a screwdriver.
        for x,z,d,a,r in TOOL_MARKS:
            pts=[(x+(r+.048*cos(j*.4))*cos(a+j*.055),
                  z+(r+.029*cos(j*.53))*sin(a+j*.055),d+.005) for j in range(12)]
            self.trace('Tool slip',pts,.11,self.bare,.026)
        # A rubbing arc follows the extents of the retaining nut.
        cx,_,cz=(v*1000 for v in B.CONTACT_POS[0])
        self.chipping(cx,cz)
        for delta,begin,end,width in RUBBING:
            pts=[]
            for i in range(begin,end):
                a=2.33+.034*i-delta*.44
                r=16.16+delta+.054*sin(i*.72)+.2*sin(.08*i)
                r+=self.rand.uniform(-.031,.041)
                pts.append((cx+r*cos(a),cz+r*sin(a),-.008 if i in (8,9,18) else .001))
            self.trace('Rub arc',pts,width,self.faded,.008)
        for x,z,d,length,rise in PAINT_CHECKS:
            # Pressure drops briefly as a tool skates over sprayed paint.
            path=[]
            for j in range(22):
                a=j/21.
                crown=.001-.024*math.exp(-((a-.58-.07*cos(x))/.072)**2)
                wander=.116*cos(j*.23)+.041*sin(j*.62+x)+self.rand.uniform(-.022,.022)
                path.append((x+length*a,z+rise*a+wander,d+crown))
            self.trace('Fine scuff',path,.069,self.faded,.007)
        # Thumb-polished edges at the scale selector, meter and lip of
        # the event plate. Leave the open expanse to the left alone.
        for x,z,d,length,slope in EDGE_POLISH:
            for offset in (0,.078,.184):
                pts=[(x+length*i/25,z+slope*i/25+.035*sin(i*.67)+offset,d+.007) for i in range(26)]
                self.trace('Rubbed edge',pts,.103,self.polish,.009)
        # Brush touch-up along one chip in the lightplate.
        pts=[(-43.9+5.75*i/25,92.49+.096*sin(i*.32),2.524) for i in range(26)]
        self.trace('Touch-up',pts,.44,self.patch,.02)

def build():
    group=bpy.data.collections.new('BLUE')
    bpy.context.scene.collection.children.link(group)
    shop=Bench(group)
    optical_circuit()
    shop.plate()
    shop.contact(shop.panel,0)
    shop.contact(B.ob('CAB_Core.Panel3'),1)
    shop.meters()
    shop.cross_pointer()
    shop.counters()
    for j,point in enumerate(SCREWS):
        shop.screw(j,*point)
    shop.wear()
