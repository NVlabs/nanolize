"""Interior sidewall, shoulder fittings and broken ceiling spine of 001.
No scene work on import. All dimensions in aircraft axes and metres.
The lead owns the four optical baffles, the exterior and the illumination.
The shader slots use world metres. Keep in aircraft coordinates.

For the next pass:
  S1  window(), wiped() and bloom_at_gasket() control the light path.
      See padded_field(), tie_plate() and socket_cover() for the surrounds.
  S2  roof() overlaps the shared wells. Punches have rolled edges at
      Paris and two cutout layers elsewhere. Both use SLOT_DENSITY.
      The short spring_catch() tongue stays above the 1.221 m clearance.
  S5  strips() and strip_fasteners() share the centre angle of each trough.
      handling_marks() places the thumb traces at both overhead fittings.
  Set collects static mesh batches by purpose, preserving material slots.
  The three torn ends of masking tape use local shape keys.
"""
import math as m
import random
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
import base as B
import shared
import craft

SEED = 19730630
SIDES = (-1,1)
PFX = 'LINER_'
ENDS = B.XEND
HALF = m.sqrt(B.RAD**2-B.CEILING**2)
SKIRT = abs(B.AISLE[0])
DIFFUSERS = 14             # per shoulder
ROOF_COUNT = 34
SILL_CATCHES = (24,28,30,32,34,36,38,40)
BLANK_COVER = 33          # zero-based port window with the inspection recess
TIE_PLATES = (30,32,38)
SPRING_TAB = 3             # index in LATCH_X, port side only
SERVICE_STRIP = 10         # starboard keeper at the IAP station
FASTENERS = 184+len(SIDES)*len(SILL_CATCHES)+4+2
# Numbers here are frame joins specified by the next window, not X offsets.
CLIP_STATIONS = (2,6,9,13,17,21,24,27,29,31,32,34,36,37,38,41)
PANEL_FIXINGS = (16,28,30,32,36,38)
KEEPER_AT = ((5,.27),(7,.54),(8,.34),(9,.73),(10,.713),(11,.48))
LATCH_X = (28.74,B.QMC-.354,B.IR-.444,B.IR+.439,B.IAP-.339,B.LANL+.359)
LATCH_SKEW = (.001,.019,.015,-.020,.012,.002)
SLOT_DENSITY = 156.0       # potential punch rows / metre before blank bridges
PUNCH_ROWS = 18            # full die cuts at each end of the Paris interruption
WELL_STEPS = 112           # match the shared crown
ARC_NEAR, ARC_FAR = 12, 4
# Each removable side field spans a pair of adjacent window positions.
DYE_LOTS = {(-1,30),(1,38)}
POLISHED = {(-1,30),(-1,31),(-1,32)}
SLIPPED = {(-1,32),(1,35)}
# Travel of a rag across the inside safety layer, measured from pane centre.
# The nearest print crosses the darker part of the wing and rises into blue.
WIPES = {(-1,29):(.109,-.131,.207), (-1,30):(-.066,-.153,.156),
         (-1,31):(.124,-.131,.215), (-1,32):(-.121,-.131,.223),
         (-1,34):(-.110,-.096,.204), (1,34):(-.141,-.131,.231),
         (1,38):(.128,-.131,.239)}
REPLACEMENT = (1,9)
MISREGISTER = {(-1,32),(-1,28),(-1,38),(1,30),(1,36)}
SMUDGES = ((-1,32.887),(-1,33.165),(-1,32.11),(1,37.702))
ADHESIVE = ((-1,33.286,.228),(1,37.513,.485))
DINGS = ((-1,32.67),(-1,32.691),(-1,32.94),(-1,35.64),(1,38.012),(1,39.32))
PRESSURE_DENTS = ((33.355,.401,.061,.028,.0039,-.69),
                  (33.269,.352,.033,.022,.0032,.41),
                  (32.868,.431,.024,.030,.0042,.38),
                  (32.701,.395,.056,.029,.0046,-.72),
                  (32.322,.360,.039,.027,.0038,.31))
SPLIT_PAIR = {(-1,32),(1,37)}
# Height of fluted metal scavenging duct. Leave the cable attachment
# quadrant free above it (65 mm to each side of LOOM_Y,LOOM_Z).
FLUTES = (.571,.841)
SILL = -.235
REVEAL = .035
STRIP_Y=.672
SPINE_W = .096
SPINE_Z = B.CEILING-.0074
GLASS = -.006
US = Vector((1,0,0))

def seq(a,b,n):
    return [a+(b-a)*i/n for i in range(n+1)]

def skin(s,x,z,d=0):
    """Wall at height z, distance d inboard of the lining."""
    return (x,s*(m.sqrt(B.RAD**2-z*z)-d),z)

def roundrect(x,y,w,h,r,n=6):
    return shared._perimeter(x,y,w,h,r,n)

class Batch:
    """One mesh per assembly. Allow links between unequal material sections."""
    def __init__(self):
        self.v=[]; self.f=[]; self.m=[]; self.sh=[]; self.keys={}
        self.pressure=[]
        self.aperture=[]
        self.laps=[]
    def points(self,pts):
        start=len(self.v)
        self.v.extend(pts)
        return list(range(start,len(self.v)))
    def face(self,idx,mat,smooth=False,flip=False):
        self.f.append(idx[::-1] if flip else idx)
        self.m.append(self.keys.setdefault(mat,len(self.keys)))
        self.sh.append(smooth)
    def join(self,a,b,mat,wrap=False,smooth=False,flip=False):
        # Tangent along a, cross with vector to b.
        for i in range(len(a) if wrap else len(a)-1):
            j=(i+1)%len(a)
            self.face((a[i],a[j],b[j],b[i]),mat,smooth,flip)
    def grid(self,rows,mat,wrap=False,smooth=False,flip=False,cap=False):
        a=None
        for i,row in enumerate(rows):
            b=self.points(row)
            if a is not None:
                key=mat[i-1] if isinstance(mat,(list,tuple)) else mat
                self.join(a,b,key,wrap,smooth,flip)
            elif cap:
                self.face(b,mat if isinstance(mat,str) else mat[0],False,not flip)
            a=b
        if cap: self.face(a,mat if isinstance(mat,str) else mat[-1],False,flip)
    def box(self,c,d,mat,axes=None):
        a,b,g=axes or ((1,0,0),(0,1,0),(0,0,1))
        a=Vector(a)*(.5*d[0]); b=Vector(b)*(.5*d[1]); g=Vector(g)*(.5*d[2])
        c=Vector(c)
        self.grid([[cp-a-b,cp+a-b,cp+a+b,cp-a+b] for cp in (c-g,c+g)],
                  mat,True,False,False,True)
    def finish(self,group,key,materials):
        if not self.f:return
        name=PFX+key
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.f)
        for k in self.keys:
            mesh.materials.append(materials[k])
        mesh.polygons.foreach_set('material_index',self.m)
        mesh.polygons.foreach_set('use_smooth',self.sh)
        if self.pressure:
            w=mesh.attributes.new(PFX+'Pressure','FLOAT','POINT')
            w.data.foreach_set('value',self.pressure)
        if self.laps:
            uv=mesh.attributes.new(PFX+'Laps','FLOAT_VECTOR','POINT')
            uv.data.foreach_set('vector',self.laps)
        if self.aperture:
            uv=mesh.attributes.new(PFX+'Aperture','FLOAT_VECTOR','POINT')
            uv.data.foreach_set('vector',self.aperture)
        mesh.update()
        ob=bpy.data.objects.new(name,mesh)
        group.objects.link(ob)
        return ob

class Set:
    def __init__(self):
        self.col=bpy.data.collections.new('LINER')
        bpy.context.scene.collection.children.link(self.col)
        self.r=random.Random(SEED)
        self.mats=materials()
        self.groups={}
    def __call__(self,tag):
        if tag not in self.groups:self.groups[tag]=Batch()
        return self.groups[tag]
    def finish(self):
        for key,batch in self.groups.items():
            obj=batch.finish(self.col,key,self.mats)
            if key=='Wear':obj.visible_shadow=False

def compound(key,col,rough,metal=0.,coat=0.):
    a=shared.finish('lining',PFX+key)
    a.name=PFX+key
    a.diffuse_color=shared._linear(col)
    p=craft.principled(a)
    for k,v in [('Base Color',a.diffuse_color),('Metallic',metal),
                ('Roughness',rough),('Coat Weight',coat)]:
        p.inputs[k].default_value=v
    return a

def glass(name,f,rough):
    """Thin safety plexi, shadow transparent. Separate weaker ghost surface."""
    a=bpy.data.materials.new(PFX+name); a.use_nodes=True
    t=a.node_tree; t.nodes.clear()
    def node(kind,x,y):
        b=t.nodes.new('ShaderNode'+kind); b.location=(x,y); return b
    def wire(left,right,i=0):
        t.links.new(left.outputs[0],right.inputs[i])
    clear=node('BsdfTransparent',-280,40)
    clear.inputs[0].default_value=(.943,.965,.982,1)
    refl=node('BsdfAnisotropic',-280,-105)
    refl.inputs['Color'].default_value=(.81,.901,.959,1)
    refl.inputs['Roughness'].default_value=rough
    fr=node('Fresnel',-510,270)
    fr.inputs[0].default_value=1.49
    atten=node('Math',-280,270); atten.operation='MULTIPLY_ADD'
    atten.inputs[1].default_value=f; atten.inputs[2].default_value=f*.026
    wire(fr,atten)
    mix=node('MixShader',0,130)
    wire(atten,mix); wire(clear,mix,1); wire(refl,mix,2)
    wire(mix,node('OutputMaterial',210,130))
    return a

def perforated(inside,real=False):
    """Double-sided punched grille with a half-millimetre land in the cut.
    Central bridge shifts on alternate rows, as on the panel by the clover.
    """
    if inside:a=compound('Shear','#817F74',.54,.4)
    else:a=compound('Perforation','#D4D0C2',.461,.16)
    if real:
        craft.vary(a,hue=.003,value=.12,rough=.12,scale=12,seed=11)
        stipple(a,337.,.0001,.26)
        return a
    p=craft.principled(a); t=a.node_tree
    xyz=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
    op=lambda verb,a,b=None:craft._math(t,verb,a,b)
    x,y=xyz.outputs[:2]
    q=op('MULTIPLY',x,SLOT_DENSITY)
    offset=op('ADD',q,op('LESS_THAN',y,0))
    # Wall to wall spacing in metres along and across the part.
    y=op('ABSOLUTE',y)
    i=op('FLOOR',offset)
    mid=op('ADD',.0193,op('MULTIPLY',.0034,op('MODULO',i,2.)))
    dx=op('ABSOLUTE',op('SUBTRACT',op('FRACT',q),.5))
    dx=op('SUBTRACT',.00121,op('MULTIPLY',dx,1/SLOT_DENSITY))
    dy=op('MINIMUM',op('SUBTRACT',y,.00324),op('SUBTRACT',.03895,y))
    dy=op('MINIMUM',dy,op('SUBTRACT',op('ABSOLUTE',op('SUBTRACT',mid,y)),.00172))
    dist=op('MINIMUM',dx,dy)
    # The die leaves a narrow pressed edge and eased corners to each slit.
    dist=op('MINIMUM',dist,op('SUBTRACT',op('ADD',dx,dy),.00027))
    solid=op('LESS_THAN',dist,.00003 if inside else 0.)
    bridge=op('LESS_THAN',op('MODULO',q,9),1.0)
    solid=op('MAXIMUM',solid,bridge)
    t.links.new(solid,p.inputs['Alpha'])
    if not inside:
        roll=op('MAXIMUM',0,op('ADD',1.,op('MULTIPLY',dist,1910.)))
        roll=op('MULTIPLY',op('SUBTRACT',1,bridge),roll)
        t.links.new(craft._mix_color(t,roll,tuple(a.diffuse_color),(.22,.211,.178,1)),
                    p.inputs['Base Color'])
        craft.vary(a,hue=.003,value=.12,rough=.12,scale=12,seed=11)
    return a

def prismatic(a,freq):
    """Fine flutes running the length of the unlit opaline lens."""
    t=a.node_tree
    p=craft.principled(a)
    xyz=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
    op=lambda verb,a,b=None:craft._math(t,verb,a,b)
    # Distance along the chord on either shoulder.
    y=op('ABSOLUTE',xyz.outputs[1])
    u=op('SUBTRACT',op('MULTIPLY',xyz.outputs[2],.510),op('MULTIPLY',y,.860))
    f=op('MULTIPLY',u,m.tau*freq)
    v=op('ADD',.5,op('MULTIPLY',.5,op('SINE',f)))
    b=t.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=.00055
    b.inputs['Strength'].default_value=.72
    t.links.new(v,b.inputs['Height'])
    if p.inputs['Normal'].is_linked:
        t.links.new(p.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
    t.links.new(b.outputs[0],p.inputs['Normal'])
    color=craft._source(t,p.inputs['Base Color'])
    # Unpolished extrusion. Haze in the deep part of the flutes, faint
    # irregular yellowing travelling along their length.
    uv=t.nodes.new('ShaderNodeCombineXYZ')
    t.links.new(op('MULTIPLY',xyz.outputs[0],.12),uv.inputs[0])
    t.links.new(u,uv.inputs[1])
    cloud=craft._noise(t,49.,3.3,seed=1.9,coords=uv.outputs[0]).outputs[0]
    smoke=craft._math(t,'MULTIPLY',op('SUBTRACT',cloud,.30),1.33,clamp=True)
    color=craft._mix_color(t,smoke,color,(.131,.094,.054))
    t.links.new(craft._mix_color(t,op('MULTIPLY',v,.39),color,(.051,.049,.043)),
                p.inputs['Base Color'])

def stipple(a,scale,distance,strength,layers=2):
    """Embossing in metres rather than Noise scaled to the length of a part."""
    t=a.node_tree
    p=craft.principled(a)
    h=craft._noise(t,scale,layers,seed=.371)
    b=t.nodes.new('ShaderNodeBump')
    b.inputs['Strength'].default_value=strength
    b.inputs['Distance'].default_value=distance
    t.links.new(h.outputs[0],b.inputs['Height'])
    if p.inputs['Normal'].is_linked:
        t.links.new(p.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
    t.links.new(b.outputs[0],p.inputs['Normal'])

def cut_edge():
    # Two bevels and a fine rolled land. The bright sliver is a return
    # from the real horizon in the inboard face of the retaining strip.
    a=compound('GroundEdge','#CDD9DE',.144,.903,.10)
    craft.vary(a,hue=.004,value=.12,rough=.078,scale=19.,seed=21)
    stipple(a,100,.000043,.26)
    return a

def bloom_at_gasket(a,streak=None,near=False):
    """Weak scatter through dusty plexi. Leave the centre clean, keep the
    trace of wipe marks in the layer the cleaner missed against the seal."""
    t=a.node_tree
    o=next(b for b in t.nodes if b.type=='OUTPUT_MATERIAL')
    x=t.nodes.new('ShaderNodeAttribute')
    x.attribute_name=PFX+'Aperture'
    xyz=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(x.outputs['Vector'],xyz.inputs[0])
    op=lambda verb,a,b=None:craft._math(t,verb,a,b)
    def squared(i,d):
        u=op('SUBTRACT',op('ABSOLUTE',xyz.outputs[i]),d/2-B.WINDOW_R)
        u=op('MAXIMUM',0,u)
        return op('MULTIPLY',u,u)
    r=op('SQRT',op('ADD',squared(0,B.WINDOW_W),squared(2,B.WINDOW_H)))
    dust=craft._noise(t,42.,3,seed=8.29).outputs[0]
    mottled=craft._noise(t,504.,2.4,seed=24).outputs[0]
    # Dust and hand cleaning overlap in an irregular fringe along the seal.
    gap=op('SUBTRACT',B.WINDOW_R,r)
    edge=op('MULTIPLY',gap,op('ADD',1.,op('MULTIPLY',dust,1.65)))
    encrusted=op('MAXIMUM',0,op('SUBTRACT',.76,op('MULTIPLY',edge,18.9)))
    amount=op('MULTIPLY',op('ADD',encrusted,.018),op('ADD',dust,mottled))
    if streak is not None:amount=op('ADD',amount,op('MULTIPLY',streak,.29))
    # A narrow, partly polished track runs along the inside edge of the sash.
    haze=op('ADD',op('MULTIPLY',dust,1.38),op('MULTIPLY',mottled,1.16))
    trace=op('SUBTRACT',gap,op('MULTIPLY',dust,.0104))
    band=op('MAXIMUM',0,op('SUBTRACT',1,op('MULTIPLY',op('ABSOLUTE',trace),208.)))
    haze=craft._math(t,'SUBTRACT',haze,1.10,clamp=True)
    amount=op('ADD',amount,op('MULTIPLY',band,haze))
    pane=next(b for b in t.nodes if b.bl_idname=='ShaderNodeBsdfTransparent')
    tint=craft._source(t,pane.inputs['Color'])
    # By the aft window the spill light lies virtually tangent to the glass.
    # Keep the old, ground-in dust as absorption on this clean inner sheet.
    if near:
        lower=craft._math(t,'MULTIPLY',op('SUBTRACT',-.055,xyz.outputs[2]),22.,clamp=True)
        dry=op('MULTIPLY',op('ADD',dust,op('MULTIPLY',mottled,.55)),encrusted)
        amount=op('ADD',amount,op('MULTIPLY',lower,dry))
    warm=craft._math(t,'MULTIPLY',amount,.96 if near else .67,clamp=True)
    t.links.new(craft._mix_color(t,warm,tint,(.419,.458,.468) if near else
                                 (.63,.572,.451)),pane.inputs[0])
    if near:
        # The polish leaves a few unbuffed tracks along the curve. Dust
        # retained below the weatherstrip falls away in the wiped centre.
        spots=craft._math(t,'MULTIPLY',op('SUBTRACT',dust,.53),4.6,clamp=True)
        dirt=craft._math(t,'MULTIPLY',op('SUBTRACT',mottled,.55),5.,clamp=True)
        old=op('ADD',op('MULTIPLY',dirt,.86),op('MULTIPLY',spots,.36))
        old=op('MULTIPLY',old,op('ADD',op('MULTIPLY',encrusted,.97),.18))
        t.links.new(craft._mix_color(t,old,craft._source(t,pane.inputs['Color']),
                                     (.118,.115,.103)),pane.inputs[0])
        return
    diffuse=t.nodes.new('ShaderNodeBsdfTranslucent')
    diffuse.inputs[0].default_value=(.62,.737,.851,1.)
    film=t.nodes.new('ShaderNodeMixShader')
    t.links.new(amount,film.inputs[0])
    t.links.new(o.inputs[0].links[0].from_socket,film.inputs[1])
    t.links.new(diffuse.outputs[0],film.inputs[2])
    t.links.new(film.outputs[0],o.inputs[0])

def wipe_name(s,i):
    return ('Wipe.Port.' if s<0 else 'Wipe.Stbd.')+str(i)

def wiped(glazing,x,z,radius,near):
    """Buffing trace. Change the way the surface holds a reflection, leaving
    the trajectory of the transmitted horizon entirely to the shared sky."""
    t=glazing.node_tree
    op=lambda verb,a,b=None:craft._math(t,verb,a,b)
    p=next(b for b in t.nodes if b.bl_idname=='ShaderNodeBsdfAnisotropic')
    trans=next(b for b in t.nodes if b.bl_idname=='ShaderNodeBsdfTransparent')
    tc=t.nodes.new('ShaderNodeNewGeometry')
    xyz=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(tc.outputs['Position'],xyz.inputs[0])
    dx=op('SUBTRACT',xyz.outputs[0],x)
    dz=op('SUBTRACT',xyz.outputs[2],z)
    r=op('SQRT',op('ADD',op('MULTIPLY',dx,dx),op('MULTIPLY',dz,dz)))
    waves=craft._noise(t,39,2,seed=7).outputs[0]
    dist=op('ADD',op('SUBTRACT',r,radius),op('MULTIPLY',waves,.002))
    def track(d,w):
        return op('MAXIMUM',0.,op('SUBTRACT',1.,op('MULTIPLY',op('ABSOLUTE',op('SUBTRACT',dist,d)),1/w)))
    zone=op('ADD',op('MULTIPLY',track(0,.024),.70),op('MULTIPLY',track(-.016,.00185),.36))
    zone=op('ADD',zone,op('MULTIPLY',track(.014,.0058),.44))
    zone=op('ADD',zone,op('MULTIPLY',track(-.025,.0039),.37))
    zone=op('ADD',zone,op('MULTIPLY',track(.021,.00094),.67))
    fine=t.nodes.new('ShaderNodeTexNoise')
    fine.noise_dimensions='1D'
    t.links.new(dist,fine.inputs['W'])
    fine.inputs['Scale'].default_value=355.
    fine.inputs['Detail'].default_value=1.7
    tint=op('MULTIPLY',zone,op('ADD',.10,fine.outputs[0]))
    noise=craft._noise(t,89,3,seed=2).outputs[0]
    rough=op('ADD',op('ADD',.18,op('MULTIPLY',.17,noise)),
                   op('MULTIPLY',.24,tint))
    t.links.new(rough,p.inputs['Roughness'])
    tint=op('MULTIPLY',tint,op('ADD',.45,noise))
    if near:
        # Three finer combs left by the cloth. Let skips in the stroke
        # break the arcs so they never read as a graphic on the glass.
        comb=op('ADD',track(.007,.00165),op('MULTIPLY',track(.0112,.0024),.74))
        comb=op('ADD',comb,op('MULTIPLY',track(-.013,.0046),.62))
        pull=craft._math(t,'MULTIPLY',op('SUBTRACT',waves,.26),3.74,clamp=True)
        tint=op('ADD',op('MULTIPLY',tint,1.29),op('MULTIPLY',comb,pull))
        tint=op('MULTIPLY',tint,op('ADD',.32,op('MULTIPLY',.74,pull)))
    t.links.new(craft._mix_color(t,tint,(.959,.982,.986),
                      (.698,.715,.693) if near else (.542,.579,.555)),trans.inputs['Color'])
    bloom_at_gasket(glazing,tint,near)

def imprint(key,col,rough,opacity):
    """Physical trace, opacity driven by pressure and islands of residue."""
    a=compound(key,col,rough)
    t=a.node_tree
    p=craft.principled(a)
    shape=t.nodes.new('ShaderNodeAttribute')
    shape.attribute_name=PFX+'Pressure'
    n=craft._noise(t,187,4,seed=41).outputs['Fac']
    fine=craft._noise(t,510,1.7,seed=27).outputs['Fac']
    value=craft._math(t,'MULTIPLY',craft._math(t,'ADD',n,fine),1.97)
    value=craft._math(t,'SUBTRACT',value,1.04)
    value=craft._math(t,'MULTIPLY',value,opacity)
    v=craft._math(t,'MULTIPLY',value,shape.outputs['Fac'],clamp=True)
    t.links.new(v,p.inputs['Alpha'])
    return a

def stamp(q,s,x,z,u,v,slant,mat,rect=False):
    b=q('Wear')
    rows=[]
    for j in seq(-1,1,12):
        row=[]
        for i in seq(-1,1,26 if rect else 16):
            a=i*u; h=j*v
            if rect:
                # Abraded all along the cut, most adhesive stuck to the corners.
                a+=q.r.uniform(-.00038,.00038)
                h+=q.r.uniform(-.00031,.00031)
                edge=max(abs(i),abs(j))
                w=.42+.53*edge**7
                if i+j>1.7:w*=.13
            else:
                # A thumb dragged sideways releases across one edge. Keep
                # the heel of the print, and break up the rest of the stroke.
                release=.45+.22*m.sin(17.8*x)
                lobe=i+.16*j*j+.081*m.cos(4.8*j+x)
                w=max(0.,1.-lobe*lobe-.92*j*j)**1.05
                w*=1.-release*max(0.,j+.29*i)*(.73+.23*m.cos(11.*j+x))
                if x>33.1 and s<0:
                    w*=.55+.41*max(0.,m.sin(8*i+2*j+1.2))
            row.append(skin(s,x+a-h*slant,z+h+a*slant,.00029))
            b.pressure.append(w*q.r.uniform(.64,1.19))
        rows.append(row)
    b.grid(rows,mat,smooth=True,flip=s<0)

def marks(q):
    for j,(s,x) in enumerate(SMUDGES):
        stamp(q,s,x,[.137,.131,.132,.142][j],
              [.017,.024,.016,.024][j],[.012,.017,.025,.009][j],
              [-.614,-.51,.33,-.161][j],'Print')
    for j,(s,x,z) in enumerate(ADHESIVE):
        stamp(q,s,x,z,.044-.007*j,.014,.041-j*.065,'Residue',True)

def seal_joint(q,s,x):
    """A short section of weather strip has drawn back at the butt joint."""
    a=q('Joint')
    z=B.WINDOW_Z+.034
    x-=B.WINDOW_W*.5
    slope=.14
    def groove(u,v,d):return skin(s,x-u,z+v+slope*u,d)
    a.grid([[groove(u,v,d) for u,d in [(.0018,-.0039),(.005,-.0024),
            (.009,-.00087),(.012,-.0014)]] for v in (0,.00145)],'dark',flip=s>0)
    a.grid([[groove(u+slip,v,d+height) for u,d in [(.001,-.005),(.0035,-.0029),
            (.005,-.002),(.007,-.0012),(.010,-.00087),(.013,-.0018)]]
            for v,slip,height in [(-.0017,0,-.001),(-.001,.001,.001),
              (.00015,.0008,.0014),(.0032,.0007,.001),(.021,0,-.0005)]],
            ['Separator','rubber','gasket','rubber'],smooth=True,flip=s>0)

def lower_panel(q,s,i,a,b,mat):
    """Shallow pressing below each pair of panes. Both ends scoop
    back to the plane of the removable cover, leaving a flat border.
    Keep each half identical at the centreline of its pressing.
    """
    batch=q(('Port' if s<0 else 'Starboard')+'.Fields')
    low=B.WINDOW_Z-B.WINDOW_H*.5-REVEAL
    end,hand=(a,1) if i%2==0 else (b,-1)
    shift=.003 if (s,i+i%2) in MISREGISTER else 0.
    # Millimetre deviations in the rolled return and the pressed corners.
    pad=.025+shift*hand+.002*m.cos(end*35+s)
    deep=1+.044*m.sin(3.7*(i-i%2)+s*.43)
    near=a<40 and b>29
    ramp=[(.0,0),(.003,.14),(.009,.83),(.013,.996),(.019,1)] if near else [
           (0,0),(.008,.81),(.018,1)]
    dents=[x for sign,x in DINGS if sign==s and a<x<b]
    xx=sorted(x+j for x in dents for j in (-.017,-.009,-.005,0,.005,.009,.017))
    def hit(x,z):
        return sum(m.exp(-((x-at)/.006)**2-((z+.179)/.013)**2)
                   for at in dents)
    def section(z,d):
        # Leave a small radius in plan as well as across the fold.
        curve=.017*max(0.,(abs(z+.135)-.031)/.020)**2
        curve=min(.017,curve)
        border=pad+curve
        pts=[(end,0)]
        pts.extend((end+hand*(border+r),h*d*deep) for r,h in ramp)
        pts.extend((x,d*deep-.0033*hit(x,z)) for x in xx[::hand])
        pts.append((b if hand==1 else a,d*deep))
        return [skin(s,x,z,offset) for x,offset in pts[::hand]]
    press=[(SILL,0),(-.197,0),(-.189,0),(-.186,.00086),
           (-.184,.00065),(-.181,-.001),(-.175,-.011),(-.172,-.014),
           (-.168,-.0146),(-.114,-.0146),(-.11,-.014),(-.092,-.0021),
           (-.089,-.0004),(-.086,0),(-.077,0)]
    batch.grid([section(z,d) for z,d in press],mat,smooth=True,flip=s<0)
    batch.grid([[skin(s,x,z) for x in (a,b)] for z in seq(-.077,low,10)],
               mat,smooth=True,flip=s<0)

def plinth(q,s):
    """Rolled foot under the removable fields, over the darker skirt."""
    b=q('Skirt')
    path=[(z,0) for z in seq(B.FLOOR,SILL-.022,12)]
    path += [(SILL-.011,0),(SILL-.007,-.0009),(SILL-.006,-.0025),
             (SILL-.003,-.0022),(SILL-.002,-.0009),(SILL,0)]
    b.grid([[skin(s,x,z,d) for x in ENDS] for z,d in path],
           ['Flashboard']*13+['Rail','rubber','rubber','Rail','Trim'],smooth=True,flip=s<0)
    b.grid([[skin(s,x,z+SILL,d) for x in ENDS] for z,d in [
             (-.0025,-.0018),(-.002,.001),(-.0008,.0029),(.001,.0033),
             (.0035,.0027),(.0055,.0007),(.007,-.0004)]],
           ['Rail','Rail','Trim','Trim','Lip','Lip'],smooth=True,flip=s<0)

def lower_outlets():
    """Short vertical stamped louvres below the demountable band.
    Kept in relief in the shader at the mostly hidden foot of the wall."""
    a=compound('Flashboard','#BDB8A8',.54,.10)
    craft.vary(a,hue=.005,value=.14,rough=.13,scale=9.8,seed=87)
    p=craft.principled(a)
    t=a.node_tree
    xyz=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
    op=lambda verb,a,b=None:craft._math(t,verb,a,b)
    start=B.WINDOW_X[0]+B.FRAME_PITCH*(.5-1.5/40)
    x=op('MULTIPLY',op('SUBTRACT',xyz.outputs[0],start),40/B.FRAME_PITCH)
    y=op('ABSOLUTE',op('SUBTRACT',xyz.outputs[2],SILL-.094))
    h=op('SUBTRACT',.055,y)
    peak=op('SUBTRACT',.5,op('ABSOLUTE',op('SUBTRACT',op('FRACT',x),.5)))
    h=op('MINIMUM',peak,op('MULTIPLY',h,80))
    h=op('MINIMUM',h,op('SUBTRACT',op('MODULO',x,40),3.))
    fac=craft._math(t,'MULTIPLY',op('SUBTRACT',h,.19),5.,clamp=True)
    t.links.new(craft._mix_color(t,fac,craft._source(t,p.inputs['Base Color']),
                                  (.120,.116,.103)),p.inputs['Base Color'])
    b=t.nodes.new('ShaderNodeBump')
    b.invert=True
    b.inputs['Distance'].default_value=.00077
    b.inputs['Strength'].default_value=.87
    t.links.new(fac,b.inputs['Height'])
    t.links.new(b.outputs[0],p.inputs['Normal'])
    return a


def rubbed(m):
    """Natural polish around the sill where the operator braces a hand."""
    p=craft.principled(m)
    t=m.node_tree
    pos=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Position'],pos.inputs[0])
    op=lambda verb,a,b=None:craft._math(t,verb,a,b)
    oil=craft._noise(t,31.,3.5,seed=16.7).outputs[0]
    scuff=craft._noise(t,249.,2.5,seed=.7).outputs[0]
    bottom=op('SUBTRACT',.303,pos.outputs[2])
    wipe=op('MULTIPLY',bottom,7.5)
    streaks=op('ADD',op('MULTIPLY',oil,1.75),scuff)
    wear=craft._math(t,'SUBTRACT',op('ADD',streaks,wipe),1.56,clamp=True)
    t.links.new(craft._mix_color(t,wear,craft._source(t,p.inputs['Base Color']),
                                  (.665,.592,.465)),p.inputs['Base Color'])
    rough=craft._source(t,p.inputs['Roughness'],'VALUE')
    t.links.new(op('SUBTRACT',rough,op('MULTIPLY',wear,.148)),p.inputs['Roughness'])

def arrange_nodes(mat):
    """Make the material easy to follow in a saved shot."""
    t=mat.node_tree
    sources={n:[] for n in t.nodes}
    for link in t.links:
        sources[link.to_node].append(link.from_node)
    depths={}
    def visit(node,d):
        if depths.get(node,-1)>=d:return
        depths[node]=d
        for other in sources[node]:
            visit(other,d+1)
    for n in t.nodes:
        if n.type=='OUTPUT_MATERIAL':
            visit(n,0)
    columns={}
    for node,hops in depths.items():
        columns.setdefault(hops,[]).append(node)
    for hops,nodes in columns.items():
        def height(n):
            if n.type=='BSDF_PRINCIPLED':return 660
            if n.type=='TEX_NOISE':return 430
            return 280
        y=.5*sum(height(n) for n in nodes)
        for n in nodes:
            n.location=(620-306*hops,y)
            n.select=False
            y-=height(n)


def grain_vinyl(a):
    """Foam-backed washable cloth. Softer than the extruded trim.
    Moulded grain, irregular broad tension and a very shallow cloth nap.
    The fine grain is almost lost in the moving pull to the clock."""
    p=craft.principled(a)
    t=a.node_tree
    op=lambda verb,a,b=None:craft._math(t,verb,a,b)
    geo=t.nodes.new('ShaderNodeNewGeometry')
    position=geo.outputs['Position']
    def stretch(x,z,frequency,detail,seed):
        axes=t.nodes.new('ShaderNodeVectorMath')
        axes.operation='MULTIPLY'
        axes.inputs[1].default_value=(x,1.,z)
        t.links.new(position,axes.inputs[0])
        return craft._noise(t,frequency,detail,seed,coords=axes.outputs[0]).outputs[0]
    big=stretch(.65,1.42,13,3.25,15.)
    small=stretch(1.5,.84,98,3.0,10.)
    fleck=stretch(1.,1.,310,2.3,4.)
    folds=op('ADD',big,op('MULTIPLY',small,.105))
    tooth=op('ADD',folds,op('MULTIPLY',fleck,.07))
    bump=t.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.53
    bump.inputs['Distance'].default_value=.00346
    t.links.new(tooth,bump.inputs['Height'])
    t.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    t.links.new(bump.outputs[0],p.inputs['Normal'])
    color=craft._source(t,p.inputs['Base Color'])
    stain=craft._math(t,'MULTIPLY',op('SUBTRACT',tooth,.141),.412,clamp=True)
    t.links.new(craft._mix_color(t,stain,color,(.118,.097,.068)),p.inputs['Base Color'])
    # The microscopically creased vinyl is burnished between fittings.
    # A cleaner rectangle at each side of the plinth meets rubbed edges.
    p.inputs['Specular IOR Level'].default_value=.317
    rr=craft._source(t,p.inputs['Roughness'],'VALUE')
    t.links.new(op('SUBTRACT',rr,op('MULTIPLY',big,.16)),p.inputs['Roughness'])
    var=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(position,var.inputs[0])
    z=var.outputs[2]
    bottom=craft._math(t,'MULTIPLY',op('SUBTRACT',.113,z),3.21,clamp=True)
    shoe=stretch(.193,1.7,28,3.,.63)
    streaks=craft._math(t,'MULTIPLY',op('SUBTRACT',shoe,.22),1.62,clamp=True)
    contact=op('MULTIPLY',bottom,streaks)
    join=op('ABSOLUTE',op('SUBTRACT',z,.506))
    hem=craft._math(t,'MULTIPLY',op('SUBTRACT',.023,join),20.,clamp=True)
    marks=op('ADD',op('MULTIPLY',contact,.741),op('MULTIPLY',hem,big))
    t.links.new(craft._mix_color(t,marks,craft._source(t,p.inputs['Base Color']),
                                (.086,.064,.038)),p.inputs['Base Color'])
    p.inputs['Diffuse Roughness'].default_value=.38


def servicing(a,centres,polish,deep=.78):
    """The same stain settles across several adjoining materials. Hardly
    any in the field, oily or burnished right under the bent catches."""
    t=a.node_tree; p=craft.principled(a)
    op=lambda verb,a,b=None:craft._math(t,verb,a,b)
    def vec(verb,coord,val):
        n=t.nodes.new('ShaderNodeVectorMath')
        n.operation=verb
        t.links.new(coord,n.inputs[0])
        if val is not None:n.inputs[1].default_value=val
        return n.outputs['Value' if verb=='LENGTH' else 'Vector']
    pos=t.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    contact=0.
    for centre,r in centres:
        delta=vec('SUBTRACT',pos,centre)
        scaled=vec('MULTIPLY',delta,tuple(1/k for k in r))
        contact=op('MAXIMUM',contact,op('SUBTRACT',1.,vec('LENGTH',scaled,None)))
    # A rubbed layer of grime breaks into islands at the edges.
    swipes=craft._noise(t,55.,3.,seed=1.7).outputs[0]
    grains=craft._noise(t,285.,2.6,seed=.24).outputs[0]
    hand=op('ADD',swipes,op('MULTIPLY',grains,.62))
    weight=craft._math(t,'MULTIPLY',op('SUBTRACT',hand,.41),1.78,clamp=True)
    msk=op('MULTIPLY',weight,contact)
    col=craft._source(t,p.inputs['Base Color'])
    rr=craft._source(t,p.inputs['Roughness'],'VALUE')
    strength=craft._math(t,'MULTIPLY',msk,deep,clamp=True)
    t.links.new(craft._mix_color(t,strength,col,(.062,.048,.034)),p.inputs['Base Color'])
    t.links.new(craft._math(t,'SUBTRACT',rr,op('MULTIPLY',msk,polish),clamp=True),
                p.inputs['Roughness'])

def handling_marks(d):
    """Marks on the lining around the clover catch and on the lip of
    the off strip over the camera. Only where a hand fits."""
    x=LATCH_X[SPRING_TAB]-LATCH_SKEW[SPRING_TAB]
    z=B.CEILING
    pinches=[((x-.002,-.094,z),(.052,.040,.032)),
             ((x-.031,-.071,z),(.025,.041,.027)),
             ((x-.008,-.071,z),(.059,.028,.023))]
    i=SERVICE_STRIP
    f=dict(KEEPER_AT)[i]
    u,v=seq(*ENDS,DIFFUSERS)[i:i+2]
    x=u+f*(v-u)
    def pos(off,along,d):
        a=m.acos(STRIP_Y/B.RAD)+along/B.RAD
        return (x+off,(B.RAD-d)*m.cos(a),(B.RAD-d)*m.sin(a))
    keeps=[(pos(.014,.076,.017),(.044,.035,.039)),
           (pos(-.006,-.077,.016),(.071,.045,.034)),
           (pos(-.020,-.043,.015),(.025,.030,.034))]
    # Dust pushed aside by the spring shoe and old oil stuck under the
    # lower edge of the clip over the IAP rack.
    socket=[(skin(1,37.966,.837,.009),(.063,.028,.029)),
            (skin(1,37.934,.827,.003),(.040,.054,.038)),
            (skin(1,37.896,.84,.009),(.055,.020,.019))]
    servicing(d['Ribs'],socket,.087,.77)
    # One noise field per finish, shared between the contact patches.
    contacts=pinches+keeps+socket
    servicing(d['lining'],contacts,.127,.59)
    servicing(d['Extrusion'],keeps,.194,1.04)
    servicing(d['Cloud'],keeps,.086,.66)
    servicing(d['Trim'],contacts,.146,.92)
    servicing(d['Web'],pinches,.13,.8)
    servicing(d['Lip'],pinches,.146,.6)


def materials():
    d={k:shared.finish(k,PFX+'Cabin') for k in
       ['lining','gasket','alloy','rubber','steel','dark','rack']}
    for k,c,r,me,co in [
        ('PaperTape','#D8C79E',.592,0,.023),('Extrusion','#9F9D97',.451,.384,0.),
        ('Lip','#D4CBB6',.381,.08,.11),('Lot2','#C8BFA6',.50,0,0),
        ('Bead','#BAC8CF',.229,.67,.13),('Well','#8D866F',.46,.04,0),
        ('Rub','#CEC3AB',.283,.12,.25),('Separator','#554E45',.68,.08,0),
        ('Shoe','#615D56',.57,.28,0),('Ribs','#ACA99E',.57,.075,0),('Trim','#AEAB9E',.55,.20,.017),
        ('Cloud','#AFA695',.356,.018,.207),('New','#A6AAA4',.41,.01,.21),
        ('Blank','#BBB29F',.53,.06,.02),('Rail','#777169',.37,.49,.05),
        ('Clamp','#38363B',.417,.415,.08),('EdgeWear','#9A958C',.345,.71,0),
        ('Handle','#A69D89',.415,.49,.03),('Gum','#DFD9BC',.33,0,.18)]:
        d[k]=compound(k,c,r,me,co)
    d['glass']=glass('InnerGlass',.13,.235)
    bloom_at_gasket(d['glass'])
    d['ghost']=glass('OuterGlass',.045,.227)
    d['slots']=perforated(False)
    d['land']=perforated(True)
    d['Web']=perforated(False,True)
    d['Cut']=perforated(True,True)
    craft.vary(d['Clamp'],hue=.003,value=.16,rough=.19,scale=36.,seed=18)
    stipple(d['Clamp'],243.,.000135,.29)
    craft.vary(d['Handle'],hue=.006,value=.28,rough=.22,scale=76.,seed=3.)
    stipple(d['Handle'],271.,.00025,.46)
    for k in ('Web','slots'):grille_steel(d[k])
    d['Lint']=compound('Lint','#928C7D',.69)
    craft.vary(d['Lint'],hue=.008,value=.37,rough=.14,scale=64.,seed=.9)
    stipple(d['Lint'],267.,.00063,.62)
    d['Edge']=cut_edge()
    d['Satin']=compound('Satin','#A7B1B3',.334,.53,.04)
    craft.vary(d['Satin'],hue=.012,value=.196,rough=.22,scale=18.,seed=5.1)
    stipple(d['Satin'],203.,.00012,.41)
    d['Polish']=compound('Lustre','#C7C4B5',.218,.27,.15)
    craft.vary(d['Polish'],hue=.008,value=.14,rough=.17,scale=19.,seed=1.61)
    stipple(d['Polish'],221.,.00020,.41)
    d['EdgeDull']=compound('PressedEdge','#223038',.383,.51,.003)
    craft.principled(d['EdgeDull']).inputs['Specular IOR Level'].default_value=.27
    craft.vary(d['EdgeDull'],hue=.005,value=.145,rough=.107,scale=28.,seed=8.2)
    stipple(d['EdgeDull'],146.,.0001,.37)
    d['Flashboard']=lower_outlets()
    d['ClothEdge']=compound('Bound','#7E715F',.735)
    d['ClothFace']=compound('Pile','#9D927E',.824)
    craft.vary(d['ClothFace'],hue=.01,value=.28,rough=.13,scale=62.,seed=7.1)
    stipple(d['ClothFace'],639,.00075,.79)
    craft.principled(d['ClothFace']).inputs['Sheen Weight'].default_value=.32
    d['Graphite']=imprint('Transfer','#382F28',.477,.51)
    d['RubLight']=imprint('Chalk','#E8DDC1',.227,.81)
    d['Print']=imprint('Thumb','#594638',.343,.47)
    d['Residue']=imprint('GumLine','#FAEDD0',.35,.95)
    for (s,i),(u,v,radius) in WIPES.items():
        name=wipe_name(s,i)
        a=glass(name,.13,.235)
        wiped(a,B.WINDOW_X[i]+u,B.WINDOW_Z+v,radius,(s,i)==(-1,34))
        d[name]=a
    for i,k in enumerate(('lining','Lot2','Lip','Rail','Cloud','Blank','Rub','Trim','Shoe','Extrusion','PaperTape')):
        craft.vary(d[k],hue=.005,value=.083,rough=.046 if i<2 else .132,scale=7.8+i*.47,seed=i)
    stipple(d['Extrusion'],168.,.00015,.214)
    stipple(d['PaperTape'],380.,.0003,.29)
    # The curled tab under the window has a glazed cloth backing. Light
    # only comes from the cabin, reflected by the crease as it opens.
    d['LinenTape']=compound('DryLinen','#EADDB7',.31,.018,.24)
    craft.vary(d['LinenTape'],hue=.011,value=.218,rough=.16,scale=49.,seed=45.)
    stipple(d['LinenTape'],493.,.00019,.45)
    thread=craft.principled(d['LinenTape'])
    thread.inputs['Sheen Weight'].default_value=.57
    thread.inputs['Sheen Roughness'].default_value=.36
    thread.inputs['Coat Roughness'].default_value=.19
    for k in ('lining','Lot2'):
        # Broad matte fields, with a finer grain than the metal edging.
        craft.principled(d[k]).inputs['Specular IOR Level'].default_value=.265
        stipple(d[k],13.4,.00077,.31)
        stipple(d[k],457.,.000144,.29)
    d['Pad']=d['lining'].copy()
    d['Pad'].name=PFX+'Quilt'
    for k in ('Pad','Lot2'):
        p=craft.principled(d[k])
        t=d[k].node_tree
        dull=craft._noise(t,4.83,3.7,seed=17).outputs[0]
        grain=craft._noise(t,197.,3.,seed=79).outputs[0]
        r=craft._source(t,p.inputs['Roughness'],'VALUE')
        t.links.new(craft._math(t,'ADD',r,craft._math(t,'MULTIPLY',
                    craft._math(t,'SUBTRACT',dull,.30),.24)),p.inputs['Roughness'])
        patina=craft._math(t,'ADD',craft._math(t,'MULTIPLY',grain,.56),dull)
        patina=craft._math(t,'MULTIPLY',craft._math(t,'SUBTRACT',patina,.63),.32,True)
        t.links.new(craft._mix_color(t,patina,craft._source(t,p.inputs['Base Color']),
                                      (.189,.152,.101)),p.inputs['Base Color'])
    for k in ('Rub','Lip','Bead','Blank','Cloud','Trim'):
        stipple(d[k],357.,.000072,.32)
    for k in ('Pad','Lot2'):grain_vinyl(d[k])
    rubbed(d['Rub'])
    prismatic(d['Cloud'],171.)
    prismatic(d['New'],224.)
    handling_marks(d)
    roofcloth(d)
    shoulder_cloth(d)
    fluted_paint(d["Ribs"])
    for a in d.values():
        arrange_nodes(a)
    return d

def perimeter(extra,n,straight):
    # Right half from bottom to top in (X,Z), short chord across the top.
    r=B.WINDOW_R+extra
    a=B.WINDOW_W/2-B.WINDOW_R
    b=B.WINDOW_H/2-B.WINDOW_R
    l=[]
    for i in range(n):
        t=m.pi*.5*(i/n-1)
        l.append((a+r*m.cos(t),-b+r*m.sin(t)))
    l+= [(a+r,z) for z in seq(-b,b,straight)]
    return l+[(x,-z) for x,z in l[:n][::-1]]

def bays():
    centers=B.WINDOW_X
    edges=[ENDS[0]]+[(a+b)*.5 for a,b in zip(centers,centers[1:])]+[ENDS[-1]]
    return zip(range(len(centers)),centers,edges,edges[1:])

def padded_field(batch,mat,half,s,hand,end,x,neighbor):
    """The trial liner is tensioned over frames, with a soft yield between
    the pressed seam and window flange. Die away exactly at the joints."""
    station=B.WINDOW_Z
    n=14 if s<0 and B.ABER<=x<34.9 else (4 if 30<x<37.51 else 1)
    # Varying bay widths where an aircraft frame had no window.
    fractions=seq(0,1,n)
    # At a change of resolution all points on this join must remain
    # on the same chord, even for the shallowest view down the tube.
    coarse=perimeter(REVEAL,ARC_FAR,4)
    def edge(v):
        for (_,h0),(_,h1) in zip(coarse,coarse[1:]):
            if h0<=v<=h1:
                t=(v-h0)/(h1-h0)
                return (end,skin(s,end,station+h0)[1]*(1-t)+skin(s,end,station+h1)[1]*t,station+v)
        return skin(s,end,station+v)
    def pad(u,v,t):
        col=end+(x+hand*u-end)*t
        if not t and len(half)>len(coarse) and not 29.8<neighbor<40.6:
            return edge(v)
        if n==1:return skin(s,col,station+v)
        fall=max(0.,1.-(v/(REVEAL+B.WINDOW_H/2))**2)
        fall=fall*min(1.,max(0.,(v+.068)/.074))
        skew=t-.10*v+.09*m.sin(x*11.4+hand)
        belly=1.+.26*m.cos(6.*x+.71*s+8*v)
        sag=.0041*belly*m.sin(m.pi*t)**2
        gather=.00063*m.sin(12.2*skew+8.7*v+1.8)*m.sin(m.pi*t)**2
        # Faint diagonal pull towards the upper corner.
        gather+=.00050*(m.sin(17*t+1.3*x+46*v)+.35*m.sin(24*t+55*v))*m.sin(m.pi*t)
        # A few distinct dents where the equipment has pressed into the
        # cover. At most 6 mm deep. Keep the windows and joins registered.
        depth=.82*sag+.63*gather
        if s<0 and 31.2<x<34.:
            for X,Z,w,h,d,a in PRESSURE_DENTS:
                u=col-X; v0=station+v-Z
                r=((u-a*v0)/w)**2+((v0+a*u)/h)**2
                depth-=d*(1.-.53*r)*m.exp(-r)*min(1.,6*t,6*(1.-t))
            # The vinyl gathers towards the long edge of the pressed lip.
            # Keep the clamp surface free and let the folds die at the weld.
            fold=m.sin(m.pi*t)**1.3
            depth+=fold*.00127*m.exp(-((v-.087-.023*t)/.032)**2)*m.sin(9.*t+44*v+9*x)
            depth+=fold*.00087*m.sin(38.*v-9*t+x)*m.exp(-((v-.042)/.072)**2)
        return skin(s,col,station+v,fall*depth)
    batch.grid([[pad(u,v,t) for t in fractions] for u,v in half],
               mat,smooth=True,flip=s==hand)

def window(q,s,i,x,a,b):
    hero=29.8<x<40.6
    n,k=(ARC_NEAR,6) if hero else (ARC_FAR,4)
    lining='Lot2' if (s,i-i%2) in DYE_LOTS else 'Pad'
    plugged=i in B.PLUGS
    tag='Port' if s<0 else 'Starboard'
    zc=B.WINDOW_Z
    def rim(size,d):
        half=perimeter(size,n,k)
        return [skin(s,x+h*u,zc+v,d) for h in (1,-1) for u,v in half[::h]]
    # Use matched horizontal tessellation at the radiused corners, so
    # nothing inclines inboard of the neighbouring bay in oblique shots.
    side=q(tag+'.Fields')
    half=perimeter(REVEAL,n,k)
    for hand,end in [(-1,a),(1,b)]:
        neighbor=B.WINDOW_X[i+hand] if 0<=i+hand<len(B.WINDOW_X) else x
        padded_field(side,lining,half,s,hand,end,x,neighbor)
    lip='Rub' if (s,i) in POLISHED else 'Lip'
    profile=[(REVEAL,0),(.029,.0004),(.025,.0018),(.022,.0020),
             (.019,.0015),(.015,-.0008),(.013,-.0015)]
    fitting=q(tag+'.Returns')
    far=x<28.5 or x>41.
    if far: profile=profile[::2]
    if s<0 and 29<=i<=34:
        # The retaining bead stands clear of the welt. A narrow shadow cut
        # separates its polished shoulder from the duller gasket seat.
        track=[(REVEAL,0),(.030,.00035),(.027,.00167),(.023,.00296),
               (.0208,.00315),(.0194,.00254),(.0183,.00059),
               (.0175,.00054),(.0169,.00128),(.0158,.00146),
               (.0141,.00042),profile[-1]]
        run=[]
        for j,(e,h) in enumerate(track):
            row=[]
            for u,v,w in rim(e,h):
                bend=m.sin(26*u-17*w+.2)+.46*m.cos(84*w+52*u)
                row.append((u,v+.00038*bend*m.sin(m.pi*j/(len(track)-1)),w))
            run.append(row)
        fitting.grid(run,[lining,lip,lip,lip,'Polish',lip,'Separator','Rail',
                          'Satin','Rail','Well'],True,True,s<0)
    else:
        fitting.grid([rim(*p) for p in profile], [lip,lip,'Well'] if far else
                     [lining,lip,lip,lip,lip,'Well'], True,True,s<0)
    trim=[profile[-1],(.011,-.002),(.009,-.0012),(.007,-.0017),
          (.004,-.004),(.002,-.0042),(0,GLASS),(-.0003,GLASS-.004)]
    if far:
        # Keep far reflections and the hole. Omit hidden undercut bevels.
        trim=[trim[j] for j in (0,2,4,6,7)]
        fitting.grid([rim(*p) for p in trim],['gasket','rubber','Bead','dark'],True,True,s<0)
    else:
        fitting.grid([rim(*p) for p in trim],['rubber','gasket','gasket','rubber',
                     'Bead','gasket','dark'],True,True,s<0)
    if not plugged:
        # The upper part sits slightly proud. The bottom beds into the
        # weatherstrip. Keep a narrow flat to carry the reflected skyline.
        def bead(size,d,lift=0):
            def beadpoint(u,v):
                t=max(0.,min(1.,.5+v/.18)) if hero else 0.
                t=t*t*(3.-2.*t)
                return skin(s,x+u,zc+v,d+lift*t)
            return [beadpoint(h*u,v) for h in (1,-1)
                    for u,v in perimeter(size,n,k)[::h]]
        edge='EdgeDull' if (s,i)==(-1,34) else 'Edge'
        shoulder=bead(-.0027,-.0018,.00198)
        fitting.grid([rim(.0038,-.0054),bead(.0032,-.0014,.00016),
                      bead(.0001,-.00044,.00108),bead(-.002,-.0008,.00131),
                      shoulder],['dark','Bead','Edge',edge],True,True,s<0)
        face=[shoulder]
        if (s,i)==(-1,34):
            # One clean edge where the anodising has been scraped through.
            groove=[]
            for a,b,c in bead(-.00281,-.00236,.00191):
                wear=.00026*m.sin(74*c+.64+.3*m.sin(21*a))+.000105*m.sin(133*c+1.52)
                groove.append((a,b+wear,c))
            face.append(groove)
        if hero and s<0 and 31.30<x<33.3:
            face.append(bead(-.00285,-.00393,.00187))
        finish=['Satin',edge] if (s,i)==(-1,34) else edge
        fitting.grid(face+[rim(-.0025,GLASS-.0003)],finish,True,True,s<0)
    if (s,i) in SLIPPED:
        seal_joint(q,s,x)
    def pane(label,size,d,mat):
        half=perimeter(size,n,k)
        h=q(tag+'.'+label)
        h.grid([[skin(s,x+sign*u,zc+v,d) for sign in SIDES] for u,v in half],
               mat,smooth=True,flip=s<0)
        if label=='Clear':
            h.aperture.extend(j for u,v in half for sign in SIDES for j in (u*sign,0.,v))
    if plugged:
        pane('Blanks',.001,GLASS-.0002,'Blank')
    else:
        pane('Clear',.0009,GLASS-.00012,wipe_name(s,i) if (s,i) in WIPES else 'glass')
        pane('Ghost',.0009,GLASS-.00335,'ghost')

def shoulder_cloth(mats):
    """Tensioned strip of lining between the light trough and roof panel.
    Dark edges where dust collects in the long pinches. The cuff of a
    glove has buffed the upholstery just above the spring clip."""
    a=mats['lining'].copy()
    a.name=PFX+'ShoulderCloth'
    t=a.node_tree
    p=craft.principled(a)
    op=lambda verb,a,b=None:craft._math(t,verb,a,b)
    geo=t.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    axes=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(geo,axes.inputs[0])
    y=op('ABSOLUTE',axes.outputs[1])
    wash=craft._noise(t,12.,3.7,seed=7.4).outputs[0]
    curls=craft._noise(t,52.,3.1,seed=18).outputs[0]
    flakes=craft._noise(t,262.,2.7,seed=9.3).outputs[0]
    edge=op('MINIMUM',op('SUBTRACT',y,HALF+.013),op('SUBTRACT',.597,y))
    pressure=craft._math(t,'MULTIPLY',op('SUBTRACT',.026,edge),32.,clamp=True)
    soil=op('ADD',curls,op('MULTIPLY',flakes,.54))
    film=op('ADD',op('MULTIPLY',op('SUBTRACT',wash,.32),.42),
                     op('MULTIPLY',pressure,op('SUBTRACT',soil,.294)))
    msk=craft._math(t,'MULTIPLY',film,.812,clamp=True)
    c=craft._source(t,p.inputs['Base Color'])
    t.links.new(craft._mix_color(t,msk,c,(.101,.078,.050)),p.inputs['Base Color'])
    n=t.nodes.new('ShaderNodeBump')
    n.inputs['Strength'].default_value=.59
    n.inputs['Distance'].default_value=.0062
    height=op('ADD',op('MULTIPLY',curls,op('ADD',pressure,.125)),wash)
    t.links.new(height,n.inputs['Height'])
    t.links.new(craft._source(t,p.inputs['Normal']),n.inputs['Normal'])
    t.links.new(n.outputs['Normal'],p.inputs['Normal'])
    x0=ENDS[0]+(ENDS[1]-ENDS[0])*(9+dict(KEEPER_AT)[9])/DIFFUSERS
    worn=[(skin(1,x0+.004,1.181),(.063,.042,.029)),
          (skin(1,x0+.041,1.186),(.054,.016,.018)),
          (skin(1,x0-.033,1.191),(.036,.015,.017))]
    servicing(a,worn,.172,.60)
    mats['ShoulderCloth']=a

def shoulder_seams(q,s,heights):
    """Small cover strips run across the two upper shoulders. Index the
    actual bore chords so each lap touches even between the supports."""
    b=q('UpperSeams')
    rng=random.Random(SEED+312+s)
    # The trim alongside the clover has been made up of two short pieces.
    cuts=(35.500,36.01,36.81,37.50,38.50,39.42,40.11) if s>0 else (36.01,36.81,37.50,38.50)
    for j,x in enumerate(cuts):
        tilt=rng.uniform(-.042,.032)
        width=rng.uniform(.76,1.18)
        rows=[]
        for u,d in [(-.009,-.0005),(-.005,.00094),(-.003,.00162),
                    (-.00092,.00103),(.0004,.00041),(.0026,.00126),
                    (.0051,.00135),(.0085,-.00068)]:
            row=[]
            for z in heights[-7:]:
                dx=tilt*(z-1.24)+.00066*m.sin(94*z+9*x)
                curl=.00027*m.cos(53*z+17*x+70*u)
                row.append(skin(s,x+dx+width*u,z,d+curl))
            rows.append(row)
        b.grid(rows,['lining','Lip','Trim','Separator','Rail','Lip','lining'],
               smooth=True,flip=s>0)
        if (s>0 and j in (0,2,4,6)) or (s<0 and j==1):
            z=heights[-4]
            flush_turn(q,rng,skin(s,x-.018,z,.00034),normal(s,z),.0047,
                       'Satin' if j==0 else 'Trim')


def side_run(q,s):
    tag='Port' if s<0 else 'Starboard'
    low=B.WINDOW_Z-B.WINDOW_H*.5-REVEAL
    high=B.WINDOW_Z+B.WINDOW_H*.5+REVEAL
    plinth(q,s)
    for i,x,a,b in bays():
        wall=q(tag+'.Fields')
        window(q,s,i,x,a,b)
        mat='Lot2' if (s,i-i%2) in DYE_LOTS else 'Pad'
        # Moulded return below the window belt.
        path=[(z,0) for z in seq(SILL,low,17)]
        path2=[(high,0),(.502,0),(.506,-.00058),(.508,-.0013),(.5095,-.00049),
               (.512,.0006),(.517,.00015),(.525,0),(.53,.001),(.535,.0005),(.538,-.001)]
        lower_panel(q,s,i,a,b,mat)
        wall.grid([[skin(s,col,z,d) for col in (a,b)] for z,d in path2],
                      mat,smooth=True,flip=s<0)
        if i%2==0 and i>0:
            seam=q(tag+'.Seams')
            delta=.003 if (s,i) in MISREGISTER else 0
            folded=((-0.006,-.0006),(-.003,.0018),(0,.0027),(.003,.002),(.005,-.0008))
            if 28<=i<=38:
                folded=((-0.010,-.00078),(-.007,.00047),(-.005,.0014),(-.002,.0019),
                        (.0004,.00184),(.002,.00082),(.0031,.00096),(.005,.0026),
                        (.008,.00228),(.012,-.00076))
            for shift,p in ((delta,path),(0,[(z,0) for z in seq(low,high,12)]+path2[1:])):
                def binding(u,r,z,d):
                    if s<0 and 28<=i<=34:
                        # The joint can wander a little along a frame. Form
                        # a slightly opened, dirtier vee by the lift edge.
                        belly=.00065*m.sin(z*25+u+7*i)+.00043*m.sin(z*34-i)
                        if .0003<u<.0032:r-=.00072
                        elif -.003<=u<=.005:
                            r+=.00048+.00047*m.cos(18*z+i)
                        return skin(s,a+shift+u*1.24+belly,z,d+r)
                    return skin(s,a+shift+u,z,d+r)
                seam.grid([[binding(u,r,z,d) for z,d in p] for u,r in folded],
                          (['Well','Lip','Lip','Polish','Separator','rubber','Satin','Lip','Well']
                           if 28<=i<=38 else ['Separator','Lip','Lip','Well']),smooth=True,flip=s>0)
    # Variable axial pitch of panels independent of the inner bore.
    ceiling=q(tag+'.Shoulder')
    heights=seq(.538,B.CEILING,60)
    ceiling.grid([[skin(s,x,z,-.001*(j==0)) for x in ENDS]
                  for j,z in enumerate(heights)],
                 ['lining']*54+['ShoulderCloth']*6,smooth=True,flip=s<0)
    shoulder_seams(q,s,heights)
    kickpanels(q,s)
    ribbed_trim(q,s)
    strips(q,s)

def kickpanels(q,s):
    top=B.SKIRT_TOP
    a=SKIRT
    p=[(a,B.FLOOR),(a,top-.011),(a+.001,top-.005),
       (a+.006,top-.001),(a+.013,top),(m.sqrt(B.RAD**2-top**2)+.002,top)]
    q('Kick').grid([[(x,s*y,z) for x in ENDS] for y,z in p],
                   ['Shoe','Rail','Rail','Rail','gasket'],flip=s<0)

def fluted_paint(a):
    """Older pressed alloy strip, dirt in the shallow grooves and a wiped
    high edge. Long wave of discolouration under the cable runs."""
    t=a.node_tree
    p=craft.principled(a)
    op=lambda mode,x,y=None:craft._math(t,mode,x,y)
    sat=lambda x,k:craft._math(t,'MULTIPLY',x,k,clamp=True)
    xyz=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
    x,y,z=xyz.outputs[:3]
    n=round((ENDS[1]-ENDS[0])/.024)
    unit=op('MULTIPLY',op('SUBTRACT',x,ENDS[0]),n/(ENDS[1]-ENDS[0]))
    hollow=op('ABSOLUTE',op('SUBTRACT',op('FRACT',unit),.405))
    side=sat(op('SUBTRACT',hollow,.198),3.01)
    upper=op('SUBTRACT',FLUTES[1]-.006,z)
    lower=op('SUBTRACT',z,FLUTES[0]+.007)
    edge=op('MINIMUM',upper,lower)
    rail=sat(op('SUBTRACT',.047,edge),22.)
    grain=craft._noise(t,63.,2.4,6.2).outputs[0]
    coarse=craft._noise(t,10.,3.3,1.3).outputs[0]
    dirt=sat(op('SUBTRACT',op('ADD',coarse,grain),.46),1.31)
    specks=op('ADD',op('MULTIPLY',rail,.63),op('MULTIPLY',side,.64))
    mask=sat(op('MULTIPLY',dirt,specks),.88)
    old=craft._source(t,p.inputs['Base Color'])
    t.links.new(craft._mix_color(t,mask,old,(.069,.052,.038)),p.inputs['Base Color'])
    rough=op('ADD',.232,op('MULTIPLY',.376,coarse))
    t.links.new(op('ADD',rough,op('MULTIPLY',mask,.27)),p.inputs['Roughness'])
    stipple(a,219.,.000174,.41)

def shoulder_fittings(q):
    """Duct closures above the racks. The upper seam runs down to the edge
    of the wiring trough. Nothing is draped across the loom itself."""
    b=q('CoverEnds')
    rng=random.Random(SEED+741)
    for s,x in ((-1,32.29),(-1,33.343),(-1,36.924),(-1,38.01),
                (1,37.956),(1,39.04),(1,40.085)):
        # Overlap cap on the scavenge outlet, tied into the return. Use
        # a very short run of the old, yellowed material near the IAP bay.
        w=.0095+rng.uniform(-.0004,.001)
        seam=[(-w,-.0009),(-w+.001,.0018),(-w+.003,.0024),
              (-.002,.0028),(.001,.0014),(.002,.00059),(.004,.00193),
              (w-.001,.00161),(w,-.0008)]
        skew=rng.uniform(-.024,.024)
        b.grid([[skin(s,x+k+skew*(h-1.),h,d) for h in seq(1.003,1.096,8)]
                for k,d in seam],['Rail','Trim','Lip','Lip','Shoe','Satin','Trim','Well'],
               smooth=True,flip=s>0)
        # Folded stop over the lower edge of the splice, clear of the
        # wiring trough. Return into the upholstery under the pressed lip.
        b.grid([[skin(s,x+u+.00026,h,d+e) for u,e in
                ((-.012,-.0034),(-.011,.0),(.010,0.),(.011,-.0034))]
                for h,d in [(1.,-.00027),(1.001,.0034),(1.002,.00433),
                            (1.006,.00455),(1.007,.00346),(1.0078,-.00041)]],
               ['Rail','Satin','Trim','Satin','Well'],smooth=True,flip=s<0)
        for dx in (-.0165,.0155):
            z=1.026+rng.uniform(-.002,.003)
            flush_turn(q,rng,skin(s,x+dx,z,.00017),normal(s,z),
                       .00441,'Trim' if dx<0 else 'Rail')
        # A folded fishplate at the end of the corrugated strip, one
        # dished screw inboard of the lap.
        def saddle(k,h,u):
            return skin(s,x+k+skew*h,.841+h,u)
        b.grid([[saddle(k,h,d+r) for h,d in ((-.029,.0021),(-.025,.0047),
                (-.019,.0054),(-.013,.00585),(-.01,.0081),(-.007,.01077),
                (-.004,.01121),(.004,.01094),(.006,.01056),(.009,.00745),
                (.012,.0019),(.017,.0011),(.019,-.00051))] for k,r in
                ((-.017,-.003),(-.0165,-.00067),(-.014,.00032),(.013,.00019),
                 (.015,-.00028),(.016,-.0031))],
               ['Rail','Trim','Extrusion','Trim','Rail'],smooth=True,flip=s>0)
        flush_turn(q,rng,saddle(-.001,.0001,.0113),normal(s,.841),
                   .00643,'Satin' if x==37.956 else 'Trim')
        if x==37.956:
            # Where a loose catch has been slid along the bead. Keep the
            # deposits on the forward side, the little cut on the aft side.
            def rail(u,z):return skin(s,u,z,.00913)
            cuts=random.Random(SEED+853)
            for delta,height,w,l,amt,mat in [
                    (-.048,-.002,.0034,.071,.97,'Graphite'),
                    (-.055,.0018,.0037,.058,.88,'Print'),
                    (-.088,-.0017,.0025,.014,1.06,'RubLight'),
                    (.03,.002,.002,.026,.96,'RubLight')]:
                scrape(q,cuts,rail,x+delta,.841+height,l,w,-.015,amt,mat)
        # Earlier clip marks immediately above the harness, under the lip.
        def rubbed(x,z):return skin(s,x,z,.00042)
        for j in range(2):
            scrape(q,rng,rubbed,x+rng.choice([-.072,.091]),1.051+.009*j,
                   rng.uniform(.040,.089),rng.uniform(.004,.017),
                   rng.uniform(-.154,.183),rng.uniform(.44,1.08),'Graphite')

def ribbed_trim(q,s):
    z0,z1=FLUTES
    trim=q('Fluting')
    # Corrugated return, vertical ribs turned in at both edges.
    for z in (z0,z1):
        trim.grid([[skin(s,x,z+h,d) for x in ENDS] for h,d in
                  [(-.012,-.001),(-.009,.007),(-.006,.009),(.006,.009),(.01,-.001)]],
                  ['rubber','Rail','Trim','Rail'],flip=s<0)
    pitch=.024
    n=round((ENDS[1]-ENDS[0])/pitch)
    xr=seq(*ENDS,n)
    rib=[(0,.0011),(.22,.0034),(.59,.0034),(.81,.0011)]
    remote=[(0,.0011),(.39,.0034),(.81,.0011)]
    xs=[(x+(xr[1]-xr[0])*u,d) for x in xr[:-1]
        for u,d in (rib if 28<x<43 else remote)]+[(xr[-1],.0011)]
    # A few of the ribs immediately above the working racks are crushed.
    # Hold the nominal section at the ends which slide into the retainers.
    dents={1:((37.778,.793,.049),(38.409,.77,.076),(38.483,.728,.031)),
          -1:((32.873,.651,.071),(33.68,.614,.042),(37.212,.743,.046))}
    def springback(x,z,d):
        if x<30. or x>40.:return skin(s,x,z,d)
        delta=.00046*m.sin(9*x+13*z)+.00034*m.sin(33*x+4*z)
        bend=0.
        for xc,zc,width in dents[s]:
            if abs(x-xc)<width*2.5:
                impact=m.exp(-((x-xc)/width)**2-((z-zc)/.081)**2)
                delta+=.0021*impact
                bend+=.0046*impact
                d-=.68*impact*(d-.0011)
        return skin(s,x+bend,z,d+delta)
    trim.grid([[springback(x,z,d) for x,d in xs] for z in seq(z0,z1,3)],
               'Ribs',smooth=True,flip=s<0)

def strips(q,s):
    """The opal plastic snaps inside two folded aluminium stiles.
    A dark continuous well sits behind their independent butt joints.
    """
    a=m.acos(STRIP_Y/B.RAD)
    R=B.RAD
    def tr(x,u,d):
        v=a+u/R
        return (x,s*(R-d)*m.cos(v),(R-d)*m.sin(v))
    well=q('Trough')
    well.grid([[tr(x,u,d) for x in ENDS] for u,d in
              [(-.080,-.0005),(-.080,.018),(-.065,.018),(-.065,.003),
               (.065,.003),(.065,.018),(.080,.018),(.080,-.0005)]],'rubber',flip=s<0)
    edges=seq(*ENDS,DIFFUSERS)
    h=q('Retainers')
    lens=q('Opal')
    for i,(a0,b0) in enumerate(zip(edges,edges[1:])):
        opal='New' if (s,i)==REPLACEMENT else 'Cloud'
        shift=q.r.uniform(-.00055,.00055)
        bow=q.r.uniform(-.00038,.00083)
        sh=[(-.059,.002),(-.059,.011),(-.058,.014),(-.056,.0155),(-.049,.016),
            (0,.0175),(.049,.016),(.056,.0155),(.058,.014),(.059,.011),(.059,.002)]
        lens.grid([[tr(x,u+shift,d+bow*m.sin(m.pi*f/6)) for f,x in
                    enumerate(seq(a0+.008,b0-.008,6))] for u,d in sh],opal,
                    smooth=True,flip=s<0)
        # Seat each length on a pair of slightly offset metal angles.
        for hand in SIDES:
            u0=q.r.uniform(-.00046,.00046)
            d0=q.r.uniform(-.00067,.00057)
            profile=[(.062,.0034),(.062,.0215),(.06235,.0233),(.06316,.0242),
                     (.0645,.02475),(.066,.025),(.0776,.025),(.079,.02473),
                     (.0801,.024),(.0808,.0229),(.081,.0216),(.081,-.002)]
            parts=['Rail','Rail','Trim','Trim','Trim','Extrusion','Extrusion',
                   'Extrusion','Extrusion','Rail','Shoe']
            for l,r in [(a0+.001,(a0+b0)*.5-.00086),((a0+b0)*.5+.00086,b0-.001)]:
                up=q.r.uniform(-.00032,.00036)
                xx=[l,l+.00066,l+.0035,(l+r)*.5,r-.0023,r-.00051,r]
                yy=[-.00078,-.0001,0,up,0,-.0001,-.00078]
                if r<29. or l>41.:
                    # Simplify the long, straight returns at the ends. Keep
                    # the same extrusion, station pitch and eased butt gap.
                    xx=[l,l+.002,r-.002,r]
                    yy=[-.00078,0.,0.,-.00078]
                h.grid([[tr(x,hand*(u+u0),d+d0+up+v) for x,v in zip(xx,yy)]
                        for u,d in profile],parts,smooth=True,flip=s*hand<0)
        # A final sleeve captures the ends of two lenses.
        if i:
            x=a0+q.r.uniform(-.0016,.0016)
            for hand in SIDES:
                h.grid([[tr(x+hand*u,v,d) for v in (-.064,.064)] for u,d in
                       [(0,.020),(.011,.0204),(.013,.0197),(.014,.0177),(.014,.001)]],
                       ['Rail','Trim','Rail','Shoe'],flip=s*hand>0)
    for x in ENDS:
        h.grid([[tr(x,u,d) for u in (-.064,.064)] for d in (.003,.019)],'Shoe',
               flip=(x==ENDS[0])==(s<0))


def roof_edges():
    return seq(ENDS[0],B.QMC-.5,ROOF_COUNT-14)+[
        B.QMC+.5,34.33,B.IR-.51,B.IR+.51,36.81,B.IAP-.5,B.IAP+.5,
        39.42,40.11,B.LANL-.5,B.LANL+.5,43.16,44.33,ENDS[1]]

def canopy_curl(q,xc,d):
    """Padded rim pressed in firmly under the existing black flange.
    The dish overlaps this annulus by 10 mm, hiding the raw inner edge.
    """
    pan=q('Welts')
    z=B.CEILING
    rr=d/2
    angles=seq(0,m.tau,WELL_STEPS)[:-1]
    def press(a,u,lift):
        # Gathered vinyl where the broad cover is cut around the experiment.
        bend=.84+.13*m.sin(6*a+xc)+.10*m.cos(29*a-xc)+.035*m.cos(44*a)
        return (xc+(rr+u)*m.cos(a),(rr+u)*m.sin(a),z-bend*lift)
    # Use the same fabric and continuous distance to the seam, so the
    # narrow rolled lip blends back into the surrounding headliner.
    start=len(pan.v)
    pan.grid([[press(a,u,h) for a in angles] for u,h in
             [(.040,-.00055),(.033,.00019),(.021,.00136),(.015,.00159),
              (.010,.00108),(.008,-.001),(.0003,-.0028)]],
             ['Headcloth' if xc>34 else 'lining']*4+['Well','Separator'],True,True,True)
    edges=roof_edges()
    lo,hi=next((x,y) for x,y in zip(edges,edges[1:]) if x<xc<y)
    pan.laps.extend(w for x,y,z in pan.v[start:] for w in (x-lo,hi-x,y))

def shoulder_join(q,s):
    # The pressed cover over the join carries across each ceiling panel.
    b=q('CornerBindings')
    z=B.CEILING
    for k,(a,h) in enumerate(zip(roof_edges(),roof_edges()[1:])):
        d=q.r.uniform(-.00056,.0004)
        lip=[(-.016,-.001),(-.014,.001),(-.011,.00165),(-.004,.0015),(.003,.003),
             (.011,.006),(.014,.006),(.016,.004),(.016,.001)]
        b.grid([[(x,s*(HALF+y),z-u-d) for x in (a+.00065,h-.00065)] for y,u in lip],
              ['Rail','Trim','Lip','Lip','Lip','Trim','Rail','Separator'],smooth=True,flip=s>0)
        # Fine edge over the hinge of the panel.
        if k and k%3==1:
            b.grid([[(x,s*(HALF+y),z-u-d-.00072) for x in (a-.009,a+.009)] for y,u in lip],
                  'Trim',smooth=True,flip=s>0)

def roofcloth(mats):
    """Lightly pressed washable skin. Coordinates measure the two laps and
    the lateral position in metres, including on panels with a well."""
    a=mats['lining'].copy()
    a.name=PFX+'Headcloth'
    t=a.node_tree; p=craft.principled(a)
    op=lambda mode,x,y=None:craft._math(t,mode,x,y)
    sat=lambda x,k:craft._math(t,'MULTIPLY',x,k,clamp=True)
    uv=t.nodes.new('ShaderNodeAttribute')
    uv.attribute_name=PFX+'Laps'
    sp=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(uv.outputs['Vector'],sp.inputs[0])
    left,right,y=sp.outputs[:3]
    y=op('ABSOLUTE',y)
    d=op('MINIMUM',left,right)
    d=op('MINIMUM',d,op('SUBTRACT',HALF-.010,y))
    d=op('MINIMUM',d,op('SUBTRACT',y,SPINE_W*.5))
    # Pressing leaves a broad wiped skirt and a thin dirt line where the
    # brush could not reach. Keep the centre area open.
    tufts=craft._noise(t,23.,3.5,.952).outputs[0]
    chafe=craft._noise(t,114.,2.,2.37).outputs[0]
    folds=craft._noise(t,8.3,3.,6.3).outputs[0]
    dark=op('ADD',tufts,op('MULTIPLY',chafe,.76))
    band=sat(op('SUBTRACT',.020,d),58.)
    binding=sat(op('SUBTRACT',.104,d),10.)
    soil=sat(op('SUBTRACT',dark,.414),1.13)
    crease=op('ADD',op('MULTIPLY',band,.826),op('MULTIPLY',binding,.257))
    dirt=op('MULTIPLY',soil,crease)
    dye=op('MULTIPLY',op('SUBTRACT',folds,.24),.494)
    mask=sat(op('ADD',dirt,dye),.95)
    col=craft._source(t,p.inputs['Base Color'])
    t.links.new(craft._mix_color(t,mask,col,(.147,.117,.089)),p.inputs['Base Color'])
    rough=op('ADD',.254,op('MULTIPLY',.374,tufts))
    rough=op('ADD',rough,op('MULTIPLY',.144,dirt))
    t.links.new(rough,p.inputs['Roughness'])
    # The tension runs across the short span, with the slack gathering at
    # the ends. Fine grain from the shared lining remains underneath.
    bumps=op('ADD',folds,op('MULTIPLY',chafe,.036))
    pinched=op('MULTIPLY',op('SUBTRACT',tufts,.50),binding)
    bumps=op('ADD',bumps,op('MULTIPLY',pinched,.91))
    bumps=op('SUBTRACT',bumps,op('MULTIPLY',band,.26))
    b=t.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=.0064
    b.inputs['Strength'].default_value=.73
    t.links.new(bumps,b.inputs['Height'])
    t.links.new(craft._source(t,p.inputs['Normal']),b.inputs['Normal'])
    t.links.new(b.outputs[0],p.inputs['Normal'])
    mats['Headcloth']=a
    # The panels beside Paris and behind the IAP bay were recovered
    # separately. One more yellow, the other flatter and cooler.
    for label,col in [('OchreCloth',(.931,.805,.646)),('IvoryCloth',(1.105,1.121,1.148))]:
        mat=a.copy()
        mat.name=PFX+label
        tree=mat.node_tree
        c=craft.principled(mat).inputs['Base Color']
        mult=tree.nodes.new('ShaderNodeVectorMath')
        mult.operation='MULTIPLY'
        mult.inputs[1].default_value=col
        tree.links.new(c.links[0].from_socket,mult.inputs[0])
        tree.links.new(mult.outputs[0],c)
        mats[label]=mat

def roof_joint(p,x):
    """The two sides of a pinched seam catch different widths of light.
    One corner above the Paris rack has come away from its pressing."""
    rows=[]
    for xoff,h in ((-.011,-.001),(-.008,.00059),(-.005,.00184),
                   (-.0032,.00199),(-.002,.00155),(-.0013,.00037),
                   (.0013,.00032),(.0022,.00106),(.0034,.00162),
                   (.005,.00150),(.008,.00062),(.010,-.0006)):
        row=[]
        for y in [-HALF,-.348,-.208,-.091,.057,.134,.226,.304,.363,.391,HALF]:
            # A clamped joint is narrower close to the batten.
            width=.97+.258*m.sin(y*13+8*x)+.215*m.cos(7*y+x)
            bend=.00083*m.sin(y*9+x*3)+.00064*m.cos(y*23+4*x)
            edge=m.exp(-((y-.372)/.044)**2) if abs(x-36.01)<.001 else 0.
            lifted=.0032*edge*m.exp(-((xoff-.004)/.004)**2)
            row.append((x+xoff*width+bend,y,
                        B.CEILING-h*(.98+.18*m.sin(4*x+16*y))-lifted))
        rows.append(row)
    p.grid(rows,['lining','Lip','Lip','Trim','Well','Separator',
                 'Rail','Trim','Lip','Lip','lining'],smooth=True)

def roof(q):
    pan=q('Canopy')
    edges=roof_edges()
    assert len(edges)==ROOF_COUNT+1
    z=B.CEILING
    for j,(l,h) in enumerate(zip(edges,edges[1:])):
        pts=[[(l,-HALF),(l,HALF),(h,HALF),(h,-HALF)]]
        for x,d in zip(B.CROWN_X,B.WELLS):
            if l<x<h:
                pts.append([(x+m.cos(a)*d/2,m.sin(a)*d/2) for a in seq(0,m.tau,WELL_STEPS)[:-1]])
        rings=[[Vector((x,y,0)) for x,y in loop] for loop in pts]
        ii=pan.points([(x,y,z) for loop in pts for x,y in loop])
        pan.laps.extend(coord for loop in pts for x,y in loop for coord in (x-l,h-x,y))
        cloth='Headcloth' if 34.78<=l<41.6 else 'lining'
        if abs(l-36.81)<.001:cloth='OchreCloth'
        if abs(l-39.42)<.001:cloth='IvoryCloth'
        for f in tessellate_polygon(rings):
            a,b,c=[Vector(pan.v[ii[k]]) for k in f]
            pan.face([ii[k] for k in f],cloth,flip=(b-a).cross(c-a).z>0.)
        if 34.79<l<41.8:
            roof_joint(q('SeamCaps'),l)
        elif j>0:
            q('SeamCaps').grid([[(l+dd,y,z-hh) for y in (-HALF,HALF)] for dd,hh in
                      [(-.009,-.00066),(-.006,.00042),(-.003,.00137),(-.002,.00153),
                       (-.0011,.00076),(.00072,.00037),(.0016,.0012),(.004,.00075),(.009,-.00071)]],
                     ['lining','Lip','Lip','Well','Separator','Well','Lip','lining'],smooth=True)
    for x,d in zip(B.CROWN_X,B.WELLS):canopy_curl(q,x,d)
    for s in SIDES:shoulder_join(q,s)
    spine(q)

def die_cut(p,k):
    """One pitch at the clover. Hold the radius of the die on all four
    corners, a 0.17 mm bright turn into the darker half-millimetre wall.
    """
    x0,x1=k/SLOT_DENSITY,(k+1)/SLOT_DENSITY
    x=.5*(x0+x1)
    a=.5*SPINE_W
    z=SPINE_Z
    border=[(x0,-a),(x0,a),(x1,a),(x1,-a)]
    if not k%9:
        p.face(p.points([(u,v,z) for u,v in border]),'Web')
        return
    holes=[]
    for s in SIDES:
        mid=.0193+.0034*((k+(s<0))%2)
        for l,r in ((.00324,mid-.00172),(mid+.00172,.03895)):
            def slot(g):
                return roundrect(x,s*(l+r)/2,.00242+2*g,r-l+2*g,.00036+g,1)
            holes.append(slot(.00017))
            p.grid([[(u,v,z+dz) for u,v in slot(g)] for g,dz in
                   ((.00017,0.),(0.,.00014),(0.,.00054))],
                   ['Trim','Cut'],True,flip=True)
    loops=[[Vector((u,v,z)) for u,v in ring] for ring in [border]+holes]
    verts=[pt for ring in loops for pt in ring]
    idx=p.points(verts)
    for a,b,c in tessellate_polygon(loops):
        p.face([idx[a],idx[b],idx[c]],'Web',
               flip=(verts[b]-verts[a]).cross(verts[c]-verts[a]).z>0.)

def grille_steel(mat):
    """A little discolouration from the return air, strongest along the
    folded margins. Drive both die-cut and alpha-perforated sections."""
    t=mat.node_tree
    p=craft.principled(mat)
    xyz=t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(t.nodes.new('ShaderNodeNewGeometry').outputs['Position'],xyz.inputs[0])
    op=lambda verb,a,b=None:craft._math(t,verb,a,b)
    y=op('ABSOLUTE',xyz.outputs[1])
    edge=craft._math(t,'MULTIPLY',op('SUBTRACT',y,.026),50.,clamp=True)
    air=craft._noise(t,37.,2.9,.6).outputs[0]
    dull=craft._math(t,'MULTIPLY',op('SUBTRACT',air,.22),1.69,clamp=True)
    coat=op('MULTIPLY',op('ADD',edge,.27),dull)
    old=craft._source(t,p.inputs['Base Color'])
    t.links.new(craft._mix_color(t,coat,old,(.097,.083,.067)),p.inputs['Base Color'])

def pressed_vent(p,l,r,dz,material,x0):
    """Uneven deflection in one steel panel amid the long straight runs.
    A 2.6 mm crease over 85 mm. The second face follows the first."""
    a=SPINE_W*.5
    z=SPINE_Z+dz
    xs=[l/SLOT_DENSITY]+seq(x0-.063,x0+.061,13)+[r/SLOT_DENSITY]
    def dent(x,y):
        holding=max(0.,1.-(y/.043)**2)
        centre=x0+.25*y
        u=(x-centre)/.019
        pressure=m.exp(-u*u)*(1.-.60*u*u)
        return (x,y,z+.00265*pressure*holding*(.80+9.4*y))
    p.grid([[dent(x,y) for x in xs] for y in (-a,-.038,-.021,0.,.012,.024,.038,a)],
           material,smooth=True,flip=True)

def grille_service(q):
    """A butt strap between vent lengths, a worn patch and dusty mesh
    behind scattered groups of slots. The middle field stays unbroken."""
    b=q('Splices')
    rng=random.Random(SEED+127)
    z=SPINE_Z
    for j,x in enumerate((36.514,37.486,39.415,40.657)):
        lean=rng.uniform(-.015,.019)
        a=SPINE_W*.5
        profile=[(-.015,.0006),(-.014,-.0013),(-.013,-.00197),(-.011,-.0022),
                 (-.002,-.0021),(-.0004,-.0014),(.0018,-.0014),
                 (.0031,-.00079),(.008,-.00083),(.0089,.00038)]
        # Raised lip across a short length of the slot plate. Tucked into
        # the rolled channels, clear of their exposed faces.
        b.grid([[(x+u+y*lean,y,z+d) for y in (-a+.0048,a-.0048)] for u,d in profile],
               ['Rail','Trim','Trim','Trim','Satin','Separator','Rail','Trim','Rail'],
               smooth=True)
        for side in SIDES:
            y=side*.026
            flush_turn(q,rng,(x-.0077+y*lean,y,z-.00221),(0,0,-1),
                       .00347,'Satin' if j==1 else 'Rail')
    felt=q('Filter')
    # Eight uneven clumps caught behind the openings, not on the faceplate.
    # Keep below the lowest point of the support foam.
    for x,y,w,h in [(35.923,.009,.086,.031),(36.11,-.024,.103,.021),
                    (36.289,.015,.11,.03),(36.584,-.003,.072,.037),
                    (36.911,-.016,.167,.052),(37.28,.022,.097,.017),
                    (38.831,-.004,.115,.041),(39.615,.014,.091,.022)]:
        for k in range(4):
            points=[]
            cx=x+rng.uniform(-w*.36,w*.33)
            cy=y+rng.uniform(-h*.28,h*.34)
            for t in seq(0,m.tau,13)[:-1]:
                scale=rng.uniform(.36,1.31)
                points.append((cx+w*scale*.32*m.cos(t),
                    max(-.043,min(.043,cy+h*scale*.32*m.sin(t))),z+.00094+.00037*k))
            felt.face(felt.points(points),'Lint' if k%3 else 'Shoe',flip=True)

def spine(q):
    z=SPINE_Z
    p=q('Grilles')
    a=SPINE_W/2
    for lo,hi in zip([ENDS[0]]+[x+d/2 for x,d in zip(B.CROWN_X,B.WELLS)],
                     [x-d/2 for x,d in zip(B.CROWN_X,B.WELLS)]+[ENDS[1]]):
        p.box(((lo+hi)*.5,0,B.CEILING-.0015),(hi-lo,2*a,.004),'rubber')
        # Keep intact margins under the tab. End only between whole cuts.
        l=m.ceil((lo+.021)*SLOT_DENSITY)
        r=m.floor((hi-.021)*SLOT_DENSITY)
        left,right=l/SLOT_DENSITY,r/SLOT_DENSITY
        if abs(lo-B.IR)<.4:
            for k in range(l,l+PUNCH_ROWS):die_cut(p,k)
            l+=PUNCH_ROWS
        if abs(hi-B.IR)<.4:
            for k in range(r-PUNCH_ROWS,r):die_cut(p,k)
            r-=PUNCH_ROWS
        for dz,material in [(0,'slots'),(.00046,'land')]:
            if abs(lo-B.IR)<.4 or abs(lo-B.IAP)<.4:
                pressed_vent(p,l,r,dz,material,36.204 if lo<37. else 39.89)
            else:
                p.grid([[(x/SLOT_DENSITY,y,z+dz) for x in (l,r)] for y in (-a,a)],material,flip=True)
        for span in ((lo,left),(right,hi)):
            p.grid([[(x,y,z) for x in span] for y in (-a,a)],'Trim',flip=True)
        for x in (lo,hi):
            # Fold across the short end where it meets the crown clamp.
            turn=1 if x==lo else -1
            p.grid([[(x+turn*u,y,z+v) for y in (-a,a)] for u,v in
                   [(0,.004),(.001,-.0002),(.002,-.0006),(.012,-.0007),(.0125,.0006)]],
                   ['Rail','alloy','Trim','Rail'],flip=turn<0)
        for s in SIDES:
            p.grid([[(x,s*(a+u),z+v) for x in (lo,hi)] for u,v in
                  [(-.005,.006),(-.005,0),(-.004,-.0012),(.002,-.0012),(.004,.0005),(.004,.008)]],
                  ['steel','Lip','Lip','Trim','Rail'],flip=s>0)

def bulkheads(q):
    z=B.CEILING
    a=q('EndFrames')
    wall=seq(B.FLOOR,z,56)
    for x,s in zip(ENDS,(1,-1)):
        # A recessed service door in the soft bulkhead.
        loops=[[(skin(t,x,h,-.005)[1],h) for t in (1,-1) for h in wall[::t]],
               roundrect(0,.206,.707,1.754,.14,9)[::-1]]
        faces=tessellate_polygon([[Vector((u,v,0)) for u,v in loop] for loop in loops])
        idx=a.points([(x+s*.028,y,h) for loop in loops for y,h in loop])
        for f in faces:a.face([idx[k] for k in f],'rack',flip=s<0)
        a.grid([[(x+s*d,y,h) for y,h in roundrect(0,.206,.707+r*2,1.754+r*2,.14+r,9)]
                for r,d in [(0,.028),(-.008,.038),(-.023,.038),(-.026,.013),(-.032,.013),(-.041,.019)]],
               ['Shoe','Rail','rubber','gasket','Trim'],True,flip=s<0)
        a.face(a.points([(x+s*.019,y,h) for y,h in roundrect(0,.206,.625,1.672,.099,9)]),
               'Trim',flip=s<0)
        hatch_furniture(q,x,s)

def normal(s,z):
    return Vector((0,-s*m.sqrt(B.RAD**2-z*z)/B.RAD,-z/B.RAD))

def stud(q,c,n,r=.0046,finish='alloy',repair=False):
    """Spring fastener with a socket, dished washer and a slotted head.
    The shoulder of the head is slightly above the framing surface.
    """
    q.fasteners+=1
    b=q('QuarterTurns')
    n=Vector(n).normalized()
    p=Vector(c)
    t=q.r.uniform(0,m.pi)
    u=US.copy()
    v=n.cross(u)
    a=(m.cos(t)*u+m.sin(t)*v)*r
    h=n.cross(a)
    res=16 if 29.8<p.x<40.5 else 10
    phase=seq(0,m.tau,res)[:-1]
    directions=[a*m.cos(t)+h*m.sin(t) for t in phase]
    # Sockets have recessed rubber seals. Keep the edge of the slot sharp.
    rings=[(1.30,-.50),(1.32,.05),(1.12,.105),(.98,.071),(.94,.165),(.80,.32)]
    if repair:
        rings=[(1.48,-.16),(1.53,.08),(1.45,.17),(1.16,.17),
               (1.1,.31),(1.,.45)]
    b.grid([[p+n*(height*r)+d*width for d in directions] for width,height in rings],
           ['Separator','Rail','dark',finish,finish],True,smooth=True)
    ctop=p+n*(rings[-1][1]*r)
    b.face(b.points([ctop+d*rings[-1][0] for d in directions]),finish)
    # One head from each of two screw pairs was replaced with a cross slot.
    if repair:
        shape=[(.13,.72),(-.13,.72),(-.13,.13)]
        path=[]
        for _ in range(4):
            path+=shape
            shape=[(-j,i) for i,j in shape]
    else:path=[(-.74,-.123),(.74,-.123),(.74,.123),(-.74,.123)]
    b.face(b.points([ctop+n*.00006+a*x+h*y for x,y in path]),'dark')

def tie_plate(q,s,x,z):
    """Thin stamped ear at the split over the window belt. The long leg
    bridges the binding and the bent-up toe catches under the stiff edge."""
    b=q('Keepers')
    tilt=.024*m.sin(x*17+s)
    def ear(u,v,d):
        return skin(s,x+u+tilt*v,z+v-tilt*u,d)
    leg=[(-.021,.00048),(-.020,.0033),(-.019,.0049),(-.016,.0056),
         (-.011,.0056),(-.006,.0043),(.009,.0042),(.013,.0026),(.033,.0024),
         (.034,.0018),(.0345,-.0019)]
    width=[(-.014,-.0011),(-.0136,-.00022),(-.0126,.0001),(-.011,.00013),
           (.009,.00013),(.011,-.00032),(.0115,-.00155)]
    b.grid([[ear(u,v,d+low) for u,d in leg] for v,low in width],
           ['Rail','Extrusion','Trim','Trim','Rail','Shoe'],smooth=True,flip=s<0)
    for u,d in [leg[0],leg[-1]]:
        b.grid([[ear(u,v,h) for h in (d+low,-.0037)] for v,low in width],
               'Rail',flip=u*s<0)
    for v,low in (width[0],width[-1]):
        b.grid([[ear(u,v,z) for z in (d+low,-.0037)] for u,d in leg],
               'Rail',flip=v*s>0)
    stud(q,ear(.023,-.0005,.00249),normal(s,z),.00467,'alloy')


def window_fasteners(q,s):
    # Around the trials bay, an extra pair ties each split cover to the
    # surrounding moulding. Two diagonal screws secure each blank.
    for i in B.PLUGS:
        for k in SIDES:
            x=B.WINDOW_X[i]+k*.0528
            z=B.WINDOW_Z+k*.076
            stud(q,skin(s,x,z,GLASS-.0002),normal(s,z),.0043,'Rail')
    for i in PANEL_FIXINGS:
        x=(B.WINDOW_X[i-1]+B.WINDOW_X[i])*.5
        for k in SIDES:
            z=B.WINDOW_Z+k*.185
            if k>0 and i in TIE_PLATES:
                tie_plate(q,s,x,z)
            else:
                stud(q,skin(s,x+.014,z),normal(s,z),.0037,'Trim' if k<0 else 'Rail')

def sill_keep(q,s):
    """Stamped spring keeps under the lift-off panels in the work bays."""
    b=q('Keeps')
    r=random.Random(SEED+47*s)
    for i in SILL_CATCHES:
        x=(B.WINDOW_X[i-1]+B.WINDOW_X[i])*.5
        x+=.003 if (s,i) in MISREGISTER else 0.
        zc=SILL+.016+r.uniform(-.001,.001)
        tilt=r.uniform(-.06,.06)
        def outline(w,h,d):
            return [skin(s,x+u+v*tilt,zc+v-u*tilt,d+.0029*max(0.,-v/.021)**2)
                    for u,v in roundrect(0,0,w,h,.004,3)]
        b.grid([outline(w,h,d) for w,h,d in [
                  (.042,.046,-.0015),(.042,.046,.0018),(.040,.044,.0033),
                  (.037,.041,.0036),(.032,.036,.0036),(.030,.034,.0032)]],
               ['Separator','Trim','Rail','Trim','Rail'],True,True,s<0)
        b.face(b.points(outline(.030,.034,.0032)),'Trim',flip=s<0)
        stud(q,skin(s,x,zc,.0033),normal(s,zc),.0056,'Rail' if i%6 else 'alloy')

def trim_clips(q,s):
    """Stamped saddles join the banks of ribbing. Folded, oxidised lips."""
    b=q('TrimClips')
    z0,z1=FLUTES
    for i in CLIP_STATIONS:
        x=(B.WINDOW_X[i-1]+B.WINDOW_X[i])*.5
        x+=q.r.uniform(-.0018,.0018)
        zv=seq(z0+.008,z1-.008,7)
        zz=[z0-.009,z0-.007,z0+.003]+zv+[z1-.003,z1+.007,z1+.009]
        # The offset at the turned ends clears the rolled edges of the ribbing.
        pads=[.007,.011,.0113]+[.0104,.0078,.0075,.0075,.0075,.0075,.0078,.0104]+[.0113,.011,.007]
        a=q.r.uniform(-.007,.007)
        b.grid([[skin(s,x+dx+(z-z0)*a,z,d+r) for z,d in zip(zz,pads)] for dx,r in [
            (-.012,-.0053),(-.012,-.0015),(-.0105,0),(-.008,.0004),(.008,.0004),
            (.0105,0),(.012,-.0015),(.012,-.0053)]],
            ['Rail','Trim','Trim','Lip','Trim','Trim','Rail'],smooth=True,flip=s>0)
        for z in FLUTES:
            repair=(s,i) in SPLIT_PAIR and z==z0
            stud(q,skin(s,x+(z-z0)*a,z,.01137),normal(s,z),.00364,
                 'Bead' if repair else 'steel',repair)

def parallel_fold(path,gauge):
    """Back of a bent strap. Offset towards the inside along the local
    normal so the thickness is retained even on the vertical returns."""
    inner=[]
    for j,(u,d) in enumerate(path):
        a,b=path[max(0,j-1)]
        c,e=path[min(len(path)-1,j+1)]
        t=m.atan2(e-b,c-a)
        inner.append((u+gauge*m.sin(t),d-gauge*m.cos(t)))
    return inner

def worn_keeper(q,x,axis,point):
    """Witness point and tool tracks at the keeper near the IAP rack.
    Slightly flattened paint bridges the screw slot at the rim."""
    b=q('KeeperBands')
    rng=random.Random(SEED+213)
    # Wiped over the screw head then the rail. Keep the flake narrower
    # than the rolled bead at the end of the spring.
    def trace(centre,h,w,d,g,finish):
        t=[]
        for a in seq(0,m.tau,20)[:-1]:
            fac=rng.uniform(.79,1.16)
            k=fac*w*m.cos(a)
            v=h+fac*d*m.sin(a)+.22*k
            t.append(point(x+axis*v+centre+k,v,g))
        b.face(b.points(t),finish)
    trace(-.0018,.07055,.00112,.0011,.02787,'Gum')
    trace(-.00537,.0696,.00163,.00102,.02691,'Gum')
    trace(-.00675,.0683,.00048,.00059,.02691,'Gum')
    # The tool grazed the outer return of the lower fold.
    for j in range(16):
        off=rng.uniform(-.0068,.0061)
        u=rng.uniform(-.07905,-.07765)
        trace(off,u,.00033+rng.random()*.00131,.00029+rng.random()*.00056,
              .02686+rng.uniform(-.000035,.000035),'alloy' if j%3 else 'EdgeWear')


def strip_fasteners(q,s):
    ang=m.acos(STRIP_Y/B.RAD)
    b=q('KeeperBands')
    def point(x,u,d):
        v=ang+u/B.RAD
        return (x,s*(B.RAD-d)*m.cos(v),(B.RAD-d)*m.sin(v))
    def fix(x,u,d,head):
        a=ang+u/B.RAD
        n=Vector((0,-s*m.cos(a),-m.sin(a)))
        stud(q,point(x,u,d),n,.00318,head)
    edges=seq(*ENDS,DIFFUSERS)
    for i,x in enumerate(edges[:-1]):
        fix(x+.013,.071*(-1)**i,.025,'steel')
    # A spring clip keeps the longer lenses from rattling, folded under the
    # lower rail and secured at the top. Six of these each side of the lab.
    for i,f in KEEPER_AT:
        x=edges[i]+(edges[i+1]-edges[i])*f
        path=[(-.082,.015),(-.082,.023),(-.081,.025),(-.079,.02635),
              (-.065,.02635),(-.063,.0257),(-.061,.024),(-.059,.021),
              (-.057,.020),(-.052,.0193),(0,.0198),(.052,.0193),(.057,.020),
              (.059,.021),(.061,.024),(.063,.0257),(.065,.02635),(.079,.02635),
              (.081,.026),(.082,.0243),(.082,.021)]
        axis=q.r.uniform(-.021,.022)
        inner=parallel_fold(path,.00144)
        # The formed strip has one stiffening rib that dies at its folds.
        # Roll the long edges over. The underside rests against the opal.
        ridge=[(-.008,0),(-.0076,.00042),(-.0047,.00044),(-.0024,.00148),
               (0,.00157),(.0024,.00148),(.0047,.00044),(.0076,.00042),(.008,0)]
        def crest(u,h):
            return min(h,.00042)+(h-min(h,.00042))*max(0,min(1.,(.059-abs(u))/.013))
        serviced=i==SERVICE_STRIP and s>0
        b.grid([[point(x+dx+axis*u,u,d+crest(u,h)) for dx,h in ridge]
                for u,d in path],'Handle' if serviced else 'Extrusion',
               smooth=True,flip=s<0)
        b.grid([[point(x+dx+axis*u,u,d) for dx in (-.008,.008)]
                for u,d in inner],'Rail',smooth=True,flip=s>0)
        for k in SIDES:
            b.grid([[point(x+k*.008+axis*u,u,d) for u,d in pair]
                    for pair in zip(inner,path)],'Rail',flip=s*k>0)
        for j in (0,-1):
            b.grid([[point(x+dx+axis*u,u,d) for dx in (-.008,.008)]
                    for u,d in (inner[j],path[j])],'Rail',flip=(j==0)==(s<0))
        fix(x+.071*axis,.071,.02677,'Bead' if i==9 else 'Rail')
        if serviced:worn_keeper(q,x,axis,point)

def hatch_furniture(q,x,s):
    a=q('DoorHardware')
    # Small recessed plate and a folded pull with a gap behind the handle.
    def plate(y,z,w,h,r,d):
        return [(x+s*d,u,v) for u,v in roundrect(y,z,w,h,r,6)]
    a.grid([plate(.226,.205,w,h,r,d) for w,h,r,d in
            [(.111,.242,.031,.017),(.106,.237,.03,.024),(.086,.218,.023,.026),
             (.081,.213,.021,.023),(.078,.211,.019,.022)]],
           ['Shoe','Rail','steel','dark'],True,True,flip=s<0)
    a.face(a.points(plate(.226,.205,.078,.211,.019,.022)),'Shoe',flip=s<0)
    path=[(.019,-.081),(.050,-.081),(.061,-.077),(.065,-.066),
          (.065,.066),(.061,.077),(.050,.081),(.019,.081)]
    rings=[]
    for j,(d,h) in enumerate(path):
        before=path[max(0,j-1)]
        after=path[min(len(path)-1,j+1)]
        angle=m.atan2(after[1]-before[1],after[0]-before[0])
        rings.append([(x+s*(d-.009*m.sin(angle)*m.cos(t)),.226+.011*m.sin(t),
                        .205+h+.009*m.cos(angle)*m.cos(t)) for t in seq(0,m.tau,12)[:-1]])
    a.grid(rings,'alloy',True,True,flip=s>0)
    for h in (-.348,.206,.761):
        a.grid([[(x+s*(.033+.009*m.cos(v)),-.323+.009*m.sin(v),z)
                  for v in seq(0,m.tau,12)[:-1]] for z in (h-.059,h+.059)],
                'Rail',True,True,flip=s<0,cap=True)

def spring_catch(q,point,s):
    """The projecting spring on the inspection cover next to the clover.
    One lever has a dab of old ivory paint at the thumb end. Its neighbours
    have a smaller return kept flat against the grille."""
    b=q('Springs')
    # Short bent saddle. A pin traps the steel tongue between two ears.
    def pin(u0,u1,r,finish):
        arc=seq(0,m.tau,16)[:-1]
        b.grid([[point(u,.0105+r*m.cos(a),.00619+r*m.sin(a)) for a in arc]
                for u in (u0,u1)],finish,True,True,s>0,True)
    pin(-.0156,.0156,.00215,'Rail')
    for side in SIDES:
        u=side*.0127
        pin(u-.0015,u+.0015,.00337,'Extrusion')
        pin(*sorted([u+side*.00273,u+side*.00322]),.00163,'alloy')
        # A folded foot bears on the flat portion between the screws.
        path=[(-.004,.00118),(-.003,.0023),(.002,.00266),
              (.008,.0077),(.010,.009),(.012,.0081),(.014,.00632)]
        inner=parallel_fold(path,.00105)
        b.grid([[point(u+t,v,h) for t in (-.00164,.00164)] for v,h in path],
               'Extrusion',smooth=True,flip=s>0)
        b.grid([[point(u+t,v,h) for t in (-.00164,.00164)] for v,h in inner],
               'Rail',smooth=True,flip=s<0)
        for k in SIDES:
            b.grid([[point(u+.00164*k,v,h) for v,h in pair] for pair in zip(inner,path)],
                    'Trim',flip=s*k<0)
    # Gentle twist and tapered corners at the free edge. Level kept above
    # z=1.221, the interface with the steering head below.
    nose=.046
    shape=[(.008,.0059,.009),(.008,.0074,.00965),(.009,.00864,.0099),
           (.011,.00887,.0101),(.016,.00909,.0111),
           (nose-.008,.01083,.0125),(nose-.0035,.011,.0122),
           (nose-.001,.01024,.0113),(nose,.00878,.0101)]
    inside=parallel_fold([(y,d) for y,d,w in shape],.00116)
    width=[(-1,-.0003),(-.94,0),(.08,.00011),(.91,0),(1,-.00025)]
    def bend(u,y,d):
        return point(u+.089*(y-.011),y-u*.046,d+.023*u)
    b.grid([[bend(w*u,y,d+t) for u,t in width] for y,d,w in shape],
           'Handle',smooth=True,flip=s>0)
    b.grid([[bend(w*u,y,d) for u,t in width] for (y,d),(_,_,w) in zip(inside,shape)],
           'Rail',smooth=True,flip=s<0)
    for k in SIDES:
        b.grid([[bend(w*k,y,d),bend(w*k,v,h+width[0 if k<0 else -1][1])]
                for (y,d),(v,h,w) in zip(inside,shape)],'EdgeWear',flip=k*s<0)
    for i in (0,-1):
        y,d=inside[i];v,h,w=shape[i]
        b.grid([[bend(w*u,y,d),bend(w*u,v,h+t)] for u,t in width],
               'Rail',flip=(s<0)==(i<0))
    # Broken edge and a smaller transfer, following the curve at the lip.
    rng=random.Random(SEED+8)
    for u0,y0,rx,ry in [(.0022,.040,.0068,.0031),(-.0063,.039,.001,.00165),
                        (.0002,.0354,.0039,.00043)]:
        samples=[]
        for a in seq(0,m.tau,29)[:-1]:
            k=rng.uniform(.78,1.2)
            u=u0+rx*k*m.cos(a)
            y=y0+ry*k*m.sin(a)
            for (v0,d0,_),(v1,d1,_) in zip(shape[3:],shape[4:]):
                if v0<=y<=v1:
                    d=d0+(y-v0)*(d1-d0)/(v1-v0)
                    samples.append(bend(u,y,d+.00019))
                    break
        b.face(b.points(samples),'Gum',flip=s>0)


def inspection_tabs(q,s):
    """Turned pull tab near the end of each removable spine cover."""
    b=q('Latches')
    for j,x in enumerate(LATCH_X):
        z=SPINE_Z
        x+=s*LATCH_SKEW[j]
        # Broad end on the punched grille, narrow return over the moulding.
        v=s*(SPINE_W/2-.0008)
        angle=q.r.uniform(-.014,.014)
        def point(u,y,d):
            return (x+u+y*angle,v+s*(y-u*angle),z-d)
        section=[(-.018,.0001),(-.016,.0015),(.005,.00157),(.008,.0017),
                 (.011,.0038),(.013,.0061),(.015,.0068),(.028,.0068),
                 (.030,.006),(.031,.0038),(.031,.0015)]
        inner=parallel_fold(section,.00158)
        for sign,path in ((1,section),(-1,inner)):
            b.grid([[point(u,y,d) for u in (-.025,.025)]
                    for y,d in path],'Trim' if sign>0 else 'Rail',
                   smooth=True,flip=s*sign>0)
        for side in SIDES:
            b.grid([[point(.025*side,y,d) for y,d in pair] for pair in zip(inner,section)],
                   'Rail',flip=side*s<0)
            stud(q,point(.015*side,-.010,.00153),(0,0,-1),.00375,'Rail')
        for k in (0,-1):
            b.grid([[point(u,y,d) for u in (-.025,.025)] for y,d in (inner[k],section[k])],
                   'Rail',flip=(k==0)==(s>0))
        # Release tongue is rolled under to keep its edge off the harness.
        b.box(point(0,.028,.0023),(.048,.004,.00165),'Shoe')
        if j==SPRING_TAB and s<0:spring_catch(q,point,s)
        if j in (1,2,4):
            b.box(point(0,.0205,.00692),(.021,.0015,.00031),'Gum')

def end_shoes(q,s):
    """Folded end of the spine against the outside of the shared tab.
    Begin at the trim line, outside the clearance of the optical well.
    """
    b=q('Shoes')
    x=B.IR+s*B.WELLS[B.CROWN_X.index(B.IR)]/2
    z=SPINE_Z
    def point(u,v,d):
        return (x+s*u,v,z+d)
    # Shallow bow across the width, turned up over the first blank rib.
    profile=[(.00025,-.0073),(.00025,-.0088),(.0013,-.00965),(.0035,-.0098),
             (.0145,-.0098),(.0162,-.0094),(.0172,-.0086),(.0185,-.0033),
             (.0196,-.0023),(.021,-.00197),(.0253,-.00197),(.0261,-.00145),
             (.0262,.00031)]
    vlist=[(-.046,.002),(-.0446,.00062),(-.042,0),(-.031,.00006),
           (0,.00015),(.031,.00008),(.042,0),(.0446,.00062),(.046,.002)]
    def bent(u,d,v,bow):
        return point(u,v,d+bow*min(1.,u/.004,max(0.,(.025-u)/.008)))
    b.grid([[bent(u,d,v,bow) for v,bow in vlist] for u,d in profile],
           ['steel']+['Clamp']*10+['steel'],smooth=True,flip=s<0)
    for vs in SIDES:
        b.grid([[bent(u,d,vs*.046,.002),point(u,vs*.0465,.0007)]
                for u,d in profile[1:]],'Clamp',flip=vs*s<0)
        stud(q,point(.008,vs*.029,-.00977),(0,0,-1),.00295,'steel')
    # Flecks along the lower turn nearest the hand, confined to one side.
    rng=random.Random(SEED+s*11)
    for i in range(17):
        y=rng.uniform(.019,.039) if s==1 else rng.uniform(-.034,-.029)
        w=rng.uniform(.00032,.0026)
        t=rng.uniform(.08,.9)
        def chip(y,t):
            return point(.0162+.001*t,y,-.0094+.0008*t-.00017)
        b.face(b.points([chip(y-w,t),chip(y-w*.34,max(0,t-.32)),
                         chip(y+w,t),chip(y+.0002,min(1.,t+.27))]),'EdgeWear',flip=s<0)

def socket_cover(q):
    """Shallow metal recess over a blank, like the one above the windows
    in the empty airframe. The plate is folded over the lower edge."""
    b=q('Socket')
    x=B.WINDOW_X[BLANK_COVER]
    z=B.WINDOW_Z+B.WINDOW_H*.5+.059
    def map_p(u,v,d):
        return skin(-1,x+.79*u+.007*v,z+.910*v-.006*u,d)
    def flange(w,h,r,d):
        return [map_p(u,v,d) for u,v in roundrect(0,0,w,h,r,4)]
    profile=[(.219,.079,.010,-.0015),(.219,.079,.010,.00141),
             (.217,.077,.009,.00255),(.213,.073,.008,.0029),
             (.208,.068,.008,.00308),(.200,.064,.007,.0048),
             (.197,.061,.006,.0052),(.194,.058,.005,.00512),
             (.192,.056,.004,.00445),(.190,.054,.004,.00287)]
    b.grid([flange(*row) for row in profile],
           ['Separator','Rail','Trim','Trim','Extrusion','Extrusion',
            'Extrusion','Rail','rubber'],True,True,True)
    # Hold the recess against the curved skin, behind the radius.
    b.face(b.points(flange(*profile[-1])),'Rail',flip=True)
    # Shaded slit behind a rolled pull.
    b.grid([[map_p(u,v,d) for u in (-.092,.092)] for v,d in
            [(-.027,.0026),(-.023,.005),(-.017,.0061),(-.016,.0057),
             (-.015,.0046),(-.015,.0036),(-.008,.0036)]],
           ['Rail','Trim','Trim','Rail','rubber','rubber'],flip=True)
    for u in (-.102,.102):
        stud(q,map_p(u,.008,.00365),normal(-1,z+.008),.00272,'Rail')

def hardware(q):
    q.fasteners=0
    for s in SIDES:
        window_fasteners(q,s)
        sill_keep(q,s)
        trim_clips(q,s)
        strip_fasteners(q,s)
        inspection_tabs(q,s)
    for s in SIDES:end_shoes(q,s)
    socket_cover(q)
    assert q.fasteners==FASTENERS,q.fasteners

def remnant(q):
    """Curl of torn masking tape left on the first adhesive footprint.
    The first 8 mm stay stuck. Only the very tip feels the duct outlet.
    """
    s,x,z=ADHESIVE[0]
    r=random.Random(SEED+826)
    b=Batch()
    strips=[]
    deltas=[]
    for row,t in enumerate(seq(0.,1.,20)):
        free=max(0.,(t-.30)/.70)
        tear=.00035*r.uniform(-1,1)+.00085*m.sin(t*21.)+.00131*m.cos(t*11.)
        path=[]
        for i,u in enumerate(seq(-1.,1.,7)):
            # The lower end lifts into a partial arc, with a small twist.
            along=t*.029-.004*free**2.76+r.uniform(-.00023,.00023)
            across=u*.0067+tear*(.5-.5*u)+.00321*t
            away=.00039+(.000075+.00015*t)*m.sin(t*8.+5*u)+(.009+.002*u)*free**2.04
            point=skin(s,x+.0365+across,z+.014-along+.041*across,away)
            path.append(point)
            deltas.append((.00048*free**2.4,.00262*free**2.2,.0019*free**2.8))
        strips.append(path)
    # Follow the changing normal of the fold through the outer layer.
    b.grid(strips,'PaperTape',smooth=True)
    ob=b.finish(q.col,'Burr',q.mats)
    solid=ob.modifiers.new(PFX+'Backing','SOLIDIFY')
    solid.thickness=.00019
    solid.offset=-1
    ob.shape_key_add(name=PFX+'Set')
    key=ob.shape_key_add(name=PFX+'Lift')
    keys=ob.data.shape_keys
    keys.name=PFX+'Curl'
    for pt,off in zip(key.data,deltas):
        pt.co+=Vector(off)
    for frame in range(-8,229,3):
        t=frame/24.
        key.value=(.392+.10*m.sin(t*3.91)+.094*m.sin(12.01*t+.1)+
                   (.128+.102*m.cos(3.17*t))*m.sin(t*15.84-.9)+.052*m.cos(t*21.1))
        key.keyframe_insert(data_path='value',frame=frame)
    keys.animation_data.action.name=PFX+'Vent'

def flush_turn(q,rng,center,n,rad,head='Trim',occupied=True):
    """A captive head in an oxidised cup, or the same cup left empty."""
    pan=q('CupWashers')
    c=Vector(center)
    n=Vector(n).normalized()
    a=rng.uniform(-m.pi,m.pi)
    across=n.cross(US)
    u=(m.cos(a)*US+m.sin(a)*across)*rad
    v=n.cross(u)
    at=[u*m.cos(t)+v*m.sin(t) for t in seq(0,m.tau,10 if rad>=.005 else 8)[:-1]]
    rings=[(1,-.22),(.99,.114),(.878,.17),(.702,.047)]
    rings.append((.584,.243) if occupied else (.542,.012))
    pan.grid([[c+n*(rad*h)+t*d for t in at] for d,h in rings],
             ['Separator','Rail','EdgeWear',head if occupied else 'dark'],True,True)
    d,h=rings[-1]
    cp=c+n*(rad*h)
    pan.face(pan.points([cp+t*d for t in at]),head if occupied else 'dark')
    if occupied:
        pan.face(pan.points([cp+n*.000084+x*u+y*v for x,y in
            ((-.5,-.096),(.5,-.096),(.5,.096),(-.5,.096))]),'dark')

def scrape(q,rng,surface,x,z,length,width,angle,density,mat='Graphite'):
    """A dry rub. Raised broken ends, enough taper for a grazing shot."""
    b=q('Wear')
    # Successive transfers can overlap, especially on the ceiling.
    # Separate the films by a few microns where the strokes cross.
    lift=.000011*(1+len(b.f)//10%7)
    center=surface(x,z)
    ceiling=center[2]>B.CEILING-.002
    bow=rng.uniform(-.62,.75)
    jolt=rng.uniform(-.27,.27)
    rows=[]
    for u in [-1.,-.58,-.07,.49,.87,1.]:
        taper=max(0.,1.-u*u)**.62
        track=(u*u*bow+u*jolt+rng.uniform(-.23,.23))*width
        row=[]
        for v in (-1,0,1):
            k=u*length*.5
            h=v*width*.5*rng.uniform(.57,1.36)+track
            a,belt,c=surface(x+k-angle*h,z+h+angle*k)
            if ceiling: c-=lift
            else: belt-=m.copysign(lift,belt)
            row.append((a,belt,c))
            b.pressure.append(taper*(1.-abs(v))*density*rng.uniform(.52,1.17))
        rows.append(row)
    b.grid(rows,mat,smooth=True,flip=not ceiling and center[1]>0)

def cabin_wear(q):
    """Paired side covers lift along the belt. Fasteners and bruises
    accumulate at the working bays. Keep the throat at Aberdeen free."""
    rng=random.Random(SEED+118)
    for i in (28,30,32,34):
        x=.5*(B.WINDOW_X[i-1]+B.WINDOW_X[i])
        for j,h in enumerate((-.058,.064,.252,.415)):
            h+=rng.uniform(-.002,.002)
            u=x-.00368+rng.uniform(-.0011,.0009)
            if h<.162 and (-1,i) in MISREGISTER:u+=.003
            flush_turn(q,rng,skin(-1,u,h,.00281),normal(-1,h),
                       rng.uniform(.0062,.0074),'Satin' if j==i%3 else 'Trim',
                       (i,j) not in ((32,1),(30,3)))
    # Scuffed vinyl just above the kick rail. A few marks made by the
    # same corner of a box, hence the short groups with a shared slant.
    def face(x,z):return skin(-1,x,z,.00034)
    for x,z,a,n in [(33.736,.115,.17,3),(33.422,-.030,-.143,5),
                    (33.927,.078,-.41,2),(34.154,.091,.055,3),
                    (33.176,.039,.036,3),(32.532,-.020,-.21,5),
                    (32.272,.094,.108,3),(31.604,-.034,.19,2)]:
        for j in range(n):
            scrape(q,rng,face,x+rng.uniform(-.045,.038),z+rng.uniform(-.019,.024),
                   rng.uniform(.032,.146),rng.uniform(.004,.014) if j else .031,
                   a+rng.uniform(-.086,.062),rng.uniform(.43,.89),
                   'RubLight' if j==2 else 'Graphite')
    # A replacement blank secured over the old glazed seat. The heads
    # still have a half-moon of buff enamel under the lip of the washer.
    x=B.WINDOW_X[33]
    for k in SIDES:
        h=B.WINDOW_Z+.081*k
        flush_turn(q,rng,skin(-1,x-.053*k,h,GLASS+.0002),normal(-1,h),.0062,
                   'Rail' if k>0 else 'Trim')
    # Marks left by a quarter turn, concentrated by the lower screws.
    for j in range(5):
        x=B.WINDOW_X[33]+.028+rng.uniform(-.041,.023)
        z=.253+rng.uniform(-.016,.011)
        scrape(q,rng,lambda x,z:skin(-1,x,z,GLASS+.0005),x,z,
               .026,.0025,-.457,.67,'Graphite')

def spare_pad(q,rng,x,y,angle,w,h,frayed=False):
    """Pile left by a temporary screen. Only the grubby hook pads remain,
    bonded to the vinyl. Wear softens the edges unevenly."""
    t=q('ClothTabs')
    def point(u,v,d):
        return (x+u-v*angle,y+v+u*angle,B.CEILING-d)
    r=roundrect(0,0,w,h,.0025,2)
    rows=[]
    for scale,d in [(1.,-.00024),(1.,.00167),(.986,.0025),(.91,.00286)]:
        row=[]
        for u,v in r:
            curl=.0027*max(0.,u/w+v/h-.33)**1.3 if frayed else .0
            row.append(point(u*scale,v*scale,d+curl+rng.uniform(-.00021,.00021)))
        rows.append(row)
    t.grid(rows,['Separator','ClothEdge','ClothFace'],True,True,True)
    t.face(t.points(rows[-1]),'ClothFace',flip=True)
    if frayed:
        for i in range(7):
            u=rng.uniform(-.35,.22)*w
            d=.00295+rng.uniform(0,.0002)
            t.face(t.points([point(u,h*.44,d),point(u-.0009,h*.54,d),
                            point(u+.001,h*rng.uniform(.57,.63),d+.0014),
                            point(u+.001,h*.46,d)]),'Gum')

def ceiling_fixings(q):
    """Keep the work around the panel margins and the old blackout mounts.
    The uninterrupted span behind the mirror is intentional."""
    rng=random.Random(SEED+211)
    z=B.CEILING
    def top(x,y):return (x,y,z-.000128)
    under=(0,0,-1)
    for j,at in enumerate((36.01,36.81,37.5,38.5,39.42,40.11,41.0)):
        for k,cy in enumerate((-.356,-.107,.111,.353)):
            x=at+.019+rng.uniform(-.0018,.0024)
            y=cy+rng.uniform(-.0021,.0021)
            vacant=(j,k) in ((1,3),(3,0),(5,2))
            head='Trim' if (j,k) not in ((0,2),(3,1),(4,3)) else 'Satin'
            flush_turn(q,rng,(x,y,z-.00017),under,
                       rng.uniform(.0058,.0067),head,not vacant)
            if vacant or (j+k)%4==0:
                # Crescent of lubricant under the socket, discoloured vinyl.
                scrape(q,rng,top,x+.003,y-.002,.024,.029,-.064,.91,'Print')
    for k,at in enumerate([35.163,35.56,35.957,36.334,36.741,37.091,
                           37.459,38.08,38.451,38.931,39.356,39.783,40.16,40.63]):
        for side in (SIDES if k%4==1 else [1 if k<7 else -1]):
            x=at+rng.uniform(-.003,.003)
            y=side*(HALF-.004)
            flush_turn(q,rng,(x,y,z-.00164),under,.00506,'Rail' if k%3 else 'Trim')
    # Faint knocks from manoeuvring two long instrument tubes through the
    # narrow aisle. Their starts and stops are independent of the panel seams.
    for x,y,l,w,a in [(35.82,.293,.097,.010,-.25),(35.81,.302,.053,.004,-.21),
                      (36.113,.305,.042,.007,.324),(36.126,.300,.074,.004,.252),
                      (36.527,.115,.12,.011,-.22),(36.554,.118,.05,.005,-.29),
                      (36.733,-.305,.057,.007,-.33),(37.381,.266,.119,.018,.113),
                      (38.78,.349,.106,.008,.05),(39.541,-.252,.146,.016,.182),
                      (39.563,-.259,.083,.005,.206),(40.059,.106,.057,.012,.074)]:
        scrape(q,rng,top,x,y,l,w,a,rng.uniform(.44,.984))
    for x,y,a in [(36.169,.368,.26),(36.212,.372,.241),(36.207,.346,-.091),
                  (35.901,.124,-.16),(35.889,.14,-.14),(36.757,.237,.21),
                  (38.618,-.173,.276),(39.774,.281,.741),(39.744,.281,.631)]:
        scrape(q,rng,top,x,y,rng.uniform(.026,.062),rng.uniform(.027,.055),a,.76,'Print')
    # Attachment points either side of two apertures. One pad has lifted
    # at the corner. Another has been taken off and only the gum survives.
    for x,y,a,w,h in [(35.88,.202,.05,.032,.024),(35.87,-.222,-.038,.028,.023),
                      (36.139,.204,.026,.03,.027),(37.691,-.219,.021,.037,.029),
                      (38.359,.22,-.051,.037,.027),(38.342,-.216,.068,.033,.026)]:
        spare_pad(q,rng,x,y,a,w,h,x==36.139)
    b=q('Wear')
    rows=[]
    for v in seq(-1,1,5):
        row=[]
        for u in seq(-1,1,8):
            row.append(top(37.712+.017*u+.00082*v,.222+.014*v-.00082*u))
            b.pressure.append(.36+.49*max(abs(u),abs(v))**4)
        rows.append(row)
    b.grid(rows,'Residue',flip=True)

def template_trace(q):
    """Graphite and tape gum left when the pattern for the clover aperture
    came off. Leave short stretches near the batten. The marks terminate
    before the rolled cloth and well, clear of the optical path."""
    b=q('Wear')
    rng=random.Random(SEED+915)
    rad=B.WELLS[1]/2+.046
    for begin,end,dr,width,n,mat,strength in (
            (.945,1.082,-.0006,.00186,10,'Graphite',.92),
            (1.100,1.250,0,.0022,13,'Graphite',.79),
            (1.390,1.732,.0004,.0022,24,'Graphite',.93),
            (1.711,1.826,.0041,.006,9,'Print',.39),
            (1.878,2.037,.0002,.0017,11,'Graphite',.89),
            (1.167,1.246,.0058,.0073,7,'Residue',.58)):
        rows=[]
        for t in seq(0,1,n):
            a=begin+(end-begin)*t
            r=rad+dr+.00053*m.sin(a*12.5)+rng.uniform(-.00024,.00024)
            row=[]
            for sign in (-1,0,1):
                v=r+sign*width*rng.uniform(.6,1.13)
                row.append((B.IR+v*m.cos(a),v*m.sin(a),B.CEILING-.00019))
                # Most of the stroke has wiped off towards the centreline.
                faded=.77-.49*m.exp(-((a-1.54)/.078)**2)
                b.pressure.append(faded*strength*(1-abs(sign))*rng.uniform(.34,1.12)
                                  *m.sin(t*m.pi)**.43)
            rows.append(row)
        b.grid(rows,mat,flip=True)
    # Two centre marks where the template crossed a pencil line.
    def radial(u,v):return (B.IR+v,rad+u,B.CEILING-.00027)
    scrape(q,rng,radial,.009,-.00027,.025,.0028,-.12,.86)
    scrape(q,rng,radial,.0114,-.0044,.014,.002,.019,.44)


def telltale(q,roof):
    """Short frayed ends of cloth tape. Pressure holds the roots down.
    Bend from the loose end, with less motion on the stiffer folded side.
    The one on the grille never enters the volume of the instruments."""
    rng=random.Random(SEED+(709 if roof else 727))
    label='VentTab' if roof else 'SillTab'
    x0=36.122 if roof else B.WINDOW_X[34]-.054
    b=Batch()
    rows=[]
    lift=[]
    twist=[]
    if not roof:
        stamp(q,-1,x0+.022,.144,.037,.009,-.105,'Residue',True)
    for j,t in enumerate(seq(0,1,16)):
        free=max(0.,(t-.31)/.69)
        row=[]
        for i,u in enumerate(seq(-1.,1.,6)):
            rip=.00031*rng.uniform(-1.,1.)+.00036*m.sin(43*t+u)
            end=.00162*m.sin(i*4.1)+.0007*m.cos(i*9)+.0027*u
            dx=u*(.0084 if roof else .0093)+rip
            wrinkle=.000121*m.sin(7*u+8*t)+.00020*u*u*free
            reach=(end*t**14-.00182*free**3)
            if roof:
                v=.033+t*.054+.128*dx+reach
                roll=max(0.,min(1.,(v-.041)/.003))
                d=.00022+.00125*roll+(.0024+.00079*u)*free**1.92+wrinkle
                at=(x0+dx-.0058*t,v,SPINE_Z-d)
                lift.append((.00072*free**2,-.00132*free**2,-.00547*free**2.19))
                twist.append((.00027*free,0.,u*.00089*free**1.41))
            else:
                # Both poses follow arcs of the same length. The tear at
                # the end moves on the tangent rather than stretching.
                def curl(turn):
                    theta=turn*free
                    radius=.036/turn
                    torn=end*t**14
                    dz=radius*m.sin(theta)+torn*m.cos(theta)
                    d=radius*(1-m.cos(theta))+torn*m.sin(theta)+.00032+wrinkle
                    z=.155-.114*dx-.014*min(1.,t/.31)-dz
                    return Vector(skin(-1,x0+dx-.0062*t+.0031*free**2,z,d))
                angle=1.09+.136*u
                at=curl(angle)
                lift.append(curl(angle+.721)-at)
                twist.append(curl(angle+.184*u)-at)
            row.append(at)
        rows.append(row)
    b.grid(rows,'PaperTape' if roof else 'LinenTape',smooth=True,flip=roof)
    ob=b.finish(q.col,label,q.mats)
    solid=ob.modifiers.new(PFX+label+'Backing','SOLIDIFY')
    solid.thickness=.000207
    solid.offset=-1
    ob.shape_key_add(name=PFX+'Glued')
    for k,(name,delta) in enumerate((('Breathe',lift),('Twist',twist))):
        key=ob.shape_key_add(name=PFX+name)
        for pt,d in zip(key.data,delta):pt.co+=Vector(d)
        phase=(.07 if roof else 1.67)+1.32*k
        for f in range(-8,228,2):
            t=f/24.
            burst=(.68+.32*m.cos(3.67*t+phase))
            low=m.sin(4.72*t+phase)
            flutter=m.sin((16.7+2*k-3*roof)*t+phase)+.32*m.cos(29*t+phase*1.7)
            key.value=.463+.091*low+.263*burst*flutter
            key.keyframe_insert(data_path='value',frame=f)
    keys=ob.data.shape_keys
    keys.name=PFX+label+'Bend'
    keys.animation_data.action.name=PFX+label+'Gust'


def build():
    q=Set()
    for s in SIDES:side_run(q,s)
    roof(q)
    bulkheads(q)
    hardware(q)
    marks(q)
    cabin_wear(q)
    ceiling_fixings(q)
    grille_service(q)
    shoulder_fittings(q)
    remnant(q)
    template_trace(q)
    for roof_tab in (False,True):telltale(q,roof_tab)
    q.finish()
