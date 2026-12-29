"""Paris / Kitt Peak on 001. The hand cleans four small windows.

The lathe drawings here are in millimetres from each PANES tangent.
u aft, v starboard. The glass face is 3.6 and the retainer 1.8. Only
the private data of JET_A.IR is replaced.
The depth of the interior steps, the clocking of the exterior collars
and the small tool marks are reconstructed. No changes to the crown.
All contact and flow textures are generated here at build time.
"""
import math
from math import sin, cos, pi, tau, asin, radians, sqrt, hypot, exp
import random
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
import numpy as np
import base
import shared

SEED = 63573
R = base.PORT_D[1]*500
CENTRE = shared.CLOVER_CENTRE*500
PANE_NAMES = ('Aft','Starboard','Forward','Port','Centre')
FASTENERS = 8
SCREW_PCD = 2*(R+6.1)
WINK = (3,0)
TORN = ((0,5),(2,7))
CRUSH = {0:(-2.04,.17), 3:(.44,.26), 1:(-1.84,.11)}
TURN = 320
ZNS_IOR = 2.33
BACK_RETURN = .42   # fraction of the second Fresnel reflection
LAP_DRY = .457
LAP_CLEAN = .157
SPECKS = 31
LINT = ((0,-1.25,1), (2,-.67,-1))
RUBS = ((0,-1.165),(3,-.471))
SMUDGES = ((0,-1.17),(2,-1.85))


CLOCKING = (-8.8, 21.9, 9.6, 0.)
HOLES = tuple(
    tuple((SCREW_PCD*.5*cos(tau*(j+.5)/FASTENERS+radians(phase)),
           SCREW_PCD*.5*sin(tau*(j+.5)/FASTENERS+radians(phase)))
          for j in range(FASTENERS))
    for phase in CLOCKING)
PACK_PROFILE = ((-.14,2.03),(.05,2.11),(.38,2.11),(.78,2.08),
                (1.12,2.02),(1.27,2.11),(1.48,2.13),(1.65,2.07),(1.8,1.94),
                (1.99,1.91),(2.91,1.92),(3.13,1.95),(3.37,2.02),(3.6,2.02),
                (3.74,1.95),(3.84,1.76),(3.92,1.24))

# Very fine polished facet along one lip of one slot. Its plane faces the
# half vector between the port camera and the high side of the work lamp.
# With this orientation the reflection walks off the hood as S4 tracks aft.
# Values in degrees. To retune after a camera move, put the normal
# in pane-local axes. For unit rays V toward eye and L toward MAST,
# N=normalize(V+L). SLOT_YAW=atan2(N.x,-N.y), FLUTE_ANGLE=asin(N.z).
# Graze the edge of the reflector for a brief return on the S4 f57 beat.
SLOT_YAW = .027
FLUTE_ANGLE = 35.57

# Dust fields use the same millimetre coordinates as the machining drawings.
# Three old passes. (pane, centre, sweep radius, width, azimuth, length,
# concentration). A lifted thread has drawn a thin parting through the first.
ARCS = {
    0:(-12, 15, 46, 4.9, -1.31, .76, .166),
    1:(-38,-27, 57, 5.9,   .89, .66, .090),
    3:(-19,  1, 53, 3.6,   .07, .47, .156),
}
MAP_W = 1120
SPAN = 104.
WIPE_END = 128
MASK_GAIN = .5

# Contact wear. A dusty tide remains on the low, compressed part of the
# packing. Work in mm, including fibres and grains. No loose particles above
# the contact face, no cast shadow from an oil stain.
CRESCENT = (-.07,.883)
GAPS = ((.164,.228),(.548,.633))
TOOL_GROUPS = ((0,-1.57,.58),(1,-.848,.83),(2,-.724,.48),(3,.09,.56))
DAB = 'GLASS_trace'

# Fillet of grey bedding at the edge, feathered away almost completely
# between flats. Keep this on the skin, below the working surface.
PACK_SEED = 2159
RIDGE_N = 672

# Clusters left by seating a driver in the slot. Most faces are unaffected.
SCUFFS=((0,5,-.87),(2,7,-.54),(3,0,.11),(1,6,-2.2))


def polar(r,a,z):
    return (r*cos(a),r*sin(a),z)


def ir(label,i):
    return bpy.data.objects[base.PREFIX+'.IR.'+label+('.%03d'%i if i else '')]


class Part:
    """One lathe component, plus small batches of satellites."""
    def __init__(self):
        self.verts, self.faces, self.slots, self.materials, self.smooth = [],[],[],[],[]

    def loop(self,pts):
        start=len(self.verts)
        self.verts.extend(pts)
        return list(range(start,len(self.verts)))

    def face(self,indices,mat,smooth=False):
        self.faces.append(indices)
        if mat not in self.materials:
            self.materials.append(mat)
        self.slots.append(self.materials.index(mat))
        self.smooth.append(smooth)

    def bridge(self,inner,outer,mat,smooth=True,closed=True):
        n=len(inner)
        for j in range(n-int(not closed)):
            k=(j+1)%n
            self.face((inner[j],outer[j],outer[k],inner[k]),mat,smooth)

    def lathe(self,profile,mat,n=TURN,center=(0,0),warp=None,cap=False,smooth=True):
        """Trace the exposed profile, inside to outside. +z is up."""
        u,v=center
        prev=None
        for k,(r,h) in enumerate(profile):
            pts=[]
            for j in range(n):
                a=j*tau/n
                rr,z=warp(r,h,a) if warp else (r,h)
                pts.append((u+rr*cos(a),v+rr*sin(a),z))
            ring=self.loop(pts)
            m=mat[k-1] if isinstance(mat,list) else mat
            if prev is not None: self.bridge(prev,ring,m,smooth)
            elif cap: self.face(ring,mat[0] if isinstance(mat,list) else mat)
            prev=ring

    def mesh(self,name,sign=1.,offset=0.):
        me=bpy.data.meshes.new('GLASS_'+name)
        me.from_pydata([(x*.001*sign,y*.001*sign,(z-offset)*.001) for x,y,z in self.verts],[],self.faces)
        for m in self.materials: me.materials.append(m)
        me.polygons.foreach_set('material_index',self.slots)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        return me


class Assembly:
    def __init__(self):
        self.col,self.root=base.package('GLASS')
        self.rng=random.Random(SEED)
        self.n=0
        self.replacements=[]

    def replace(self,label,i,part):
        # The template rods have their origins at their lower face and
        # their uv axes turned half a revolution on all but the port disc.
        ob=ir(label,i)
        offset={'Packing':1.5,'Backing':1.9,'Pane':2.3}.get(label,0.)
        me=part.mesh(PANE_NAMES[i]+'.'+label,1 if i==3 else -1,offset)
        self.replacements.append((ob,me,i))
        self.n+=len(me.polygons)
        return me

    def add(self,label,i,part):
        me=part.mesh(PANE_NAMES[i]+'.'+label)
        o=bpy.data.objects.new(me.name,me)
        self.col.objects.link(o)
        o.parent=self.root
        u,v=base.PANES[i]
        o.location=(base.CLOVER_X+u,v,base.roof(v))
        o.rotation_euler.x=-asin(v/base.RADIUS)
        self.n+=len(me.polygons)
        return o

    def install(self):
        # Keep original JET objects, collection, names, parenting and
        # crossfall correction. Give the two old screw meshes close origins.
        previous=0
        for ob,me,i in self.replacements:
            previous+=len(ob.data.polygons)
            if '.Retainer.' in ob.name and ('Heads' in ob.name or 'Slots' in ob.name):
                ob.matrix_basis=ir('Retainer',i).matrix_basis
            ob.data=me
        print('GLASS %d faces on station, %d added'%(self.n,self.n-previous))


class Graph:
    def __init__(self,name,col,rough,metal=0.):
        m=bpy.data.materials.new('GLASS_'+name)
        m.use_nodes=True
        self.mat=m
        m.diffuse_color=shared._linear('#'+col)
        self.nt=m.node_tree
        self.p=next(n for n in self.nt.nodes if n.type=='BSDF_PRINCIPLED')
        self.out=next(n for n in self.nt.nodes if n.type=='OUTPUT_MATERIAL')
        self.p.location=(0,100)
        self.out.location=(550,100)
        self.put(self.p,'Base Color',m.diffuse_color)
        self.put(self.p,'Roughness',rough)
        self.put(self.p,'Metallic',metal)

    def put(self,n,i,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.nt.links.new(value,n.inputs[i])
        else:
            n.inputs[i].default_value=value

    def node(self,kind,x,y,*args,**options):
        n=self.nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        for k,v in options.items(): setattr(n,k,v)
        for i,val in enumerate(args):
            if val is not None: self.put(n,i,val)
        return n

    def op(self,op,a,b,x,y,clamp=False):
        return self.node('Math',x,y,a,b,operation=op,use_clamp=clamp).outputs[0]

    def noise(self,coord,scale,x,y,detail=3):
        n=self.node('TexNoise',x,y,coord)
        self.put(n,'Scale',scale)
        self.put(n,'Detail',detail)
        return n.outputs['Fac']

    def ramp(self,v,a,b,low,high,x,y):
        return self.node('MapRange',x,y,v,a,b,low,high).outputs[0]


def metal(name,col,rough,amount=.86,turned=False,relief=1.,seal=False,wear=False):
    """Noise scales are cycles/m. The lathe feed is radial, independent of
    the uneven oxidation on the metal between passes."""
    g=Graph(name,col,rough,amount)
    co=g.node('TexCoord',-1520,450).outputs['Object']
    low=g.noise(co,146,-1270,560)
    grain=g.noise(co,2550,-1260,-360,2)
    if turned:
        tan=g.node('Tangent',-430,-600,direction_type='RADIAL',axis='Z')
        g.put(g.p,'Tangent',tan.outputs[0])
        g.put(g.p,'Anisotropic',.69)
        r=g.node('VectorMath',-1270,60,co,operation='LENGTH').outputs['Value']
        turn=g.node('TexNoise',-1040,60,None,r,3950.,2.,noise_dimensions='1D').outputs[0]
        grain=g.node('MixRGB',-790,-100,.63,grain,turn).outputs[0]
    variation=g.node('MixRGB',-570,190,.59,low,grain).outputs[0]
    roughness=g.ramp(variation,.28,.72,rough-.118,rough+.134,-290,100)
    shade=g.ramp(variation,.28,.72,.49,1.27,-550,540)
    if wear:
        bare=g.node('Attribute',-1200,980,attribute_name='GLASS_wear').outputs['Fac']
        # A brush wipes the high point first. Mottling breaks up the
        # change of finish before the polished patch runs into the oxide.
        undulation=g.ramp(g.noise(co,1720,-1420,1440),.29,.71,.41,1.38,-1110,1430)
        buff=g.op('MULTIPLY',bare,undulation,-905,1080,True)
        bright=g.ramp(buff,0.,1.,1.,1.82,-653,950)
        shade=g.op('MULTIPLY',shade,bright,-439,921)
        drop=g.op('MULTIPLY',buff,.284,-633,1243)
        roughness=g.op('SUBTRACT',roughness,drop,-315,1254)
    g.put(g.p,'Roughness',roughness)
    if seal:
        pressure=g.node('Attribute',-1190,990,attribute_name='GLASS_crush').outputs['Fac']
        density=g.ramp(pressure,0.,1.,1.,.37,-890,930)
        shade=g.op('MULTIPLY',shade,density,-550,875)
        g.put(g.p,'Specular IOR Level',g.ramp(pressure,0.,1.,.56,.185,-355,840))
    g.put(g.p,'Base Color',g.node('MixRGB',-260,510,1.,g.mat.diffuse_color,shade,blend_type='MULTIPLY').outputs[0])
    bump=g.node('Bump',-275,-275)
    g.put(bump,'Strength',.39)
    g.put(bump,'Distance',.000023*relief)
    g.put(bump,'Height',grain)
    g.put(g.p,'Normal',bump.outputs[0])
    return g.mat


def finishes():
    return dict(
        putty=metal('Bedding compound','958E80',.559,.045,False,4.3),
        squeeze=metal('Skinned sealant','6D6258',.556,.06,False,4.7),
        old=metal('Cadmium plate','B7AE98',.349,.84,False,1.66),
        dull=metal('Oxide in seat','8F8070',.51,.64),
        nickel=metal('Old nickel','D6C7B3',.287,.943,False,1.53),
        groove=metal('Cut mark','71716B',.42,.7,True),
        lathe=metal('Faced return','CBC6BC',.249,.89,True),
        seat=metal('Parkerised steel','64605D',.38,.8),
        screw=metal('Turned screw','EAE5D9',.224,.976,False,1.29),
        tin=metal('Replacement screw','F7F5F1',.149,.92,False,.27),
        burr=metal('Bright cut','E6DBC2',.219,.92),
        throat=Graph('Slot depth','211F21',.6,.24).mat,
        black=metal('Neoprene','373538',.6,.025,False,1.75,seal=True),
        rubber=metal('Pressure lip','514C48',.43,.04,False,1.45,seal=True),
        felt=Graph('Optical black','111015',.7,.02).mat,
        well=metal('Stepped bore','817865',.385,.54,True),
        spacer=metal('Stop ring','B1A98C',.243,.69,True),
        circlip=metal('Spring steel','C3C8C3',.312,.77,True),
        stop=metal('Anodised bevel','CABBA2',.223,.75,True),
    )


def field(rng,n,spacing):
    """Aperiodic soft noise with a specified width in mm."""
    w=max(2,round(SPAN/spacing))
    raw=rng.standard_normal((w+2,w+2),dtype=np.float32)
    a=np.linspace(0,w,n,dtype=np.float32)
    i=a.astype(np.int32)
    f=a-i.astype(np.float32)
    f=f*f*(3-2*f)
    u=raw[:,i]*(1.-f)+raw[:,i+1]*f
    return u[i]*(1.-f[:,None])+u[i+1]*f[:,None]


def marks(rng,dist,spacing):
    x=dist/spacing+1441.
    i=x.astype(np.int32)
    f=x-i.astype(np.float32)
    f=f*f*(3-2*f)
    values=rng.standard_normal(6000,dtype=np.float32)
    return values[i]*(1-f)+values[i+1]*f


def contact(i,late):
    """Frame of the pass at each point of a coarse grid. A small footprint
    well inside the cloth, stopping as the heel rolls off. Use pressure and
    heading of the real pad to carry the boundary through the texture.
    Aft keeps some paste through the first pass for the last short stroke.
    """
    n=141
    x0,y0=base.PANES[i]
    z=np.linspace(-SPAN/2,SPAN/2,n,dtype=np.float32)
    x,y=np.meshgrid(z+1000*x0,z+1000*y0)
    time=np.zeros((n,n),np.float32)
    force=time.copy()
    last_dist=None
    first,last=(86,106) if late else (1,66)
    for f in range(first,last+1):
        p=base.polish(f)
        if p['lift']>.0015: continue
        u=x-1000*(p['pad'].x-base.CLOVER_X)
        v=y-1000*p['pad'].y
        a=p['yaw']-.12
        long=u*cos(a)+v*sin(a)-3.
        across=v*cos(a)-u*sin(a)
        pressure=p['pressure']
        d2=(long/(42.+12.*pressure))**2+(across/(31.+10.*pressure))**2
        if last_dist is None:
            enter=float(f)
        else:
            frac=np.clip((1.-d2)/np.maximum(last_dist-d2,1.e-5),0.,1.)
            enter=f-frac
        time=np.where((d2<1.)&(time==0),enter,time)
        force=np.maximum(force,np.clip(1.-d2,0.,1.)**.52*(.67+.33*pressure))
        last_dist=d2
    return time,force


def towelling(i,line,rng,coarse,medium,fine,talc):
    """Grain dragged parallel to the hand. Sample in the surface tangent
    in mm. Offset curves from the actual path give the cotton ridges an
    asymmetric, changing curvature as the wrist rolls round the clover."""
    # Only use the bit of each pass over this pane. Beyond these short
    # sections the normal field folds over at the inside of the bends.
    begin,end,phase,spread,amount=(
        (92,105,98,4.6,.096), (36,62,49,8.,.056), (1,12,5,5.4,.057),
        (5,32,21,7.5,.076), (86,103,92,5.2,.06))[i]
    p,q=base.PANES[i]
    n=186
    g=np.linspace(-SPAN*.5,SPAN*.5,n,dtype=np.float32)
    u,v=np.meshgrid(g+1000.*p,g+1000.*q)
    best=np.full_like(u,np.inf)
    dist=np.zeros_like(u)
    age=np.zeros_like(u)
    def track(frame):
        pad=base.polish(frame)['pad']
        return (pad.x-base.CLOVER_X)*1000,pad.y*1000
    x,y=track(begin)
    for j in range(3*begin,3*end):
        a,b=track((j+1)/3.)
        dx,dy=a-x,b-y
        xx,yy=u-x,v-y
        ds2=dx*dx+dy*dy
        t=np.clip((xx*dx+yy*dy)/ds2,0.,1.)
        dd=(xx-dx*t)**2+(yy-dy*t)**2
        mask=dd<best
        # Use a signed distance. The dot product would leave a facet
        # between successive samples on the long outside of the arc.
        dist=np.where(mask,np.copysign(np.sqrt(dd),dx*yy-dy*xx),dist)
        age=np.where(mask,(j+t)/3.,age)
        best=np.minimum(dd,best)
        x,y=a,b
    z=(line/SPAN+.5)*(n-1)
    k=z.astype(np.int32)
    w=z-k.astype(np.float32)
    def high(field):
        row=field[:,k]*(1-w)+field[:,k+1]*w
        return row[k]*(1-w[:,None])+row[k+1]*w[:,None]
    d=high(dist)
    f=high(age)
    wane=np.clip(np.minimum(f-begin,end-f)*.79,0,1)
    wane*=np.exp(-((f-phase)/spread)**2)
    centre=(3.,-5.,-5.8,4.8,14.)[i]
    d+=.051*coarse+.024*medium-.15*(f-phase)-centre
    # The central fold has a cleaner ridge between two dusty edges.
    stroke=np.exp(-(d/4.7)**2)+.25*np.exp(-((d-13.3)/3.2)**2)
    stroke*=np.maximum(.0,.43+.23*marks(rng,d,1.88)+.34*marks(rng,d,.51)+.35*marks(rng,d,.16))
    stroke+=.78*np.exp(-((d-2.82)/.206)**2)+.54*np.exp(-((d+1.74)/.184)**2)
    stroke+=.36*np.exp(-((d+9.8)/.53)**2)
    nap=np.clip(.64+.27*coarse+.163*medium+.12*fine+.11*talc,0,1.32)
    return amount*stroke*wane*nap


def fleck_field(i,rng,n):
    """Physical diameters of salt and loose polishing dust, with clumps
    that persist where the last millimetres of glass meet the packing."""
    layer=np.zeros((n,n),np.float32)
    s=n/SPAN
    r=R if i!=4 else CENTRE
    v=np.arange(-7,8,dtype=np.float32)
    for j in range((313,217,233,346,56)[i]):
        if j%8==0:
            a=rng.uniform(-pi,pi)
            edge=rng.random()<.62
            rad=r-rng.uniform(1.,4.) if edge else r*sqrt(rng.random())
        th=a+rng.normal(0,.055 if edge else .16)
        d=rad+rng.normal(0,1.32 if edge else 4.26)
        size=(.078+.231*rng.random()**2.4)*s
        x=(SPAN*.5+d*cos(th))*s-.5
        y=(SPAN*.5+d*sin(th))*s-.5
        X,Y=round(x),round(y)
        if not (7<=X<n-7 and 7<=Y<n-7): continue
        dx,dy=v+X-x,(v+Y-y)*rng.uniform(.63,1.33)
        patch=np.maximum(0.,1.32-(dx**2+dy[:,None]**2)/(size*size+.23))
        layer[Y-7:Y+8,X-7:X+8]+=patch*(.053+.34*rng.random()**2)
    return layer


def buff_map(i):
    """Non-colour process data packed in the file. R remains, G can lift,
    B records when fabric passes. R/G include dry compound and fine grit.
    No baked colour, light or reflection. Never sample a frame handler.
    """
    rng=np.random.default_rng(SEED+823*i)
    n=MAP_W if i!=4 else MAP_W//2
    line=((np.arange(n,dtype=np.float32)+.5)/n-.5)*SPAN
    if i!=3: line=-line
    u,v=np.meshgrid(line,line)
    r=R if i!=4 else CENTRE
    radius=np.hypot(u,v)
    remaining=np.zeros_like(u)
    dust=np.zeros_like(u)
    coarse=field(rng,n,6.4)
    medium=field(rng,n,1.38)
    fine=field(rng,n,.33)
    talc=rng.standard_normal((n,n),dtype=np.float32)
    # Edge deposits cling to the rim outside the reach of the folded cotton.
    lodgement=np.exp(-np.maximum(r-radius,0.)/1.37)
    blot=np.maximum(0, .58+.36*coarse+.29*medium+.29*fine+.25*talc)
    remaining+=lodgement*(.046+.10*blot)*blot
    rim=np.exp(-((radius-r+1.25-.14*coarse)/1.4)**2)
    scour=np.maximum(.0,.31+.37*marks(rng,radius+.077*coarse,.27)+.24*fine)
    remaining+=rim*scour*.109*np.maximum(.0,.42+.44*coarse+.29*talc)
    if i==3:
        # The rag is pinched against the seal beside the new screw.
        th=np.arctan2(v,u)
        at_slot=np.exp(-((th-.38)/.34)**2-((radius-r+1.2)/2.35)**2)
        pct=np.maximum(0,.71+.48*marks(rng,radius+.086*coarse,.33)+.23*talc+.11*medium)
        remaining+=at_slot*blot*pct*.16
    dust+=.012*blot
    # Individual motes and residue scratched by drawn fibres.
    pits=np.maximum(0,talc-2.45)
    remaining+=pits*(.006+lodgement*.17)
    dust+=pits*.16
    if i in ARCS:
        x,y,rad,w,angle,length,gain=ARCS[i]
        dx,dy=u-x,v-y
        rr=np.hypot(dx,dy)-rad+.147*coarse+.027*medium
        th=np.arctan2(dy*cos(angle)-dx*sin(angle),dx*cos(angle)+dy*sin(angle))
        env=np.exp(-((rr/w)**2+(th/length)**2)*.84)
        grain=np.maximum(0,.71+.37*marks(rng,rr,.206)+.31*marks(rng,rr,.78)
                              +.21*marks(rng,rr,2.)+.215*talc+.16*fine)
        trace=gain*env*grain*np.clip(.75+.229*coarse+.141*medium,0,1.4)
        trace+=gain*.51*env*grain*np.exp(-((rr+1.85)/.23)**2)
        if i==0:
            scratch=np.hypot(dx-2.6,dy+.9)-rad+1.05
            trace*=1.-.95*np.exp(-(scratch/.115)**2)
            remaining+=env*.113*np.exp(-((scratch-.205)/.118)**2)
            trail=np.exp(-((rr+2.24)/2.16)**2-((th+.46)/.48)**2)
            remaining+=.039*trail*np.maximum(0.,.44+.6*marks(rng,rr,.31)+.21*fine)

        # Cotton carries away most of the last bright ridge of compound.
        dust+=trace*(1.20 if i==0 else 1.)
        remaining+=(.138 if i==0 else .245)*trace
    if i==2:
        # Oval thumb drag broken into groups of interrupted friction ridges.
        x=(u-25.6)*.73+(v-7)*.68
        y=(v-7)*.73-(u-25.6)*.68
        # Ridges turn back on themselves at the tip. A little shear from
        # the drag, two forks and a transverse crease survive in the oil.
        p=x+.12*y+1.43*np.sin(.184*y+.18)+.102*medium+.16*coarse
        q=y+.35-.22*x+.17*coarse+.13*medium
        arch=np.hypot(p,.71*(.5*q+.5*np.sqrt(q*q+3.8)))
        phase=11.68*arch+.28*np.sin(.67*x+.87*y)+.123*fine
        phase+=np.arctan2(q-3.25,p+3.83)-np.arctan2(q-.88,p-1.53)
        ridges=(.5+.5*np.sin(phase))**1.67
        crease=np.exp(-((x+.4*y+.73*np.sin(.21*y)-.076*fine+3.3)/.252)**2)
        lift=np.clip((y+6.+.89*coarse+.49*medium)/7.,0.,1.)
        drag=np.exp(-((x/7.6)**2+(y/10.9)**2))*(.13+ridges)*blot*(1.-.91*crease)
        # The same fold has rubbed across a few ridges on the high
        # side of the print. Some oil is drawn into the gaps as it goes.
        cotton=y-.31*x+.046*x*x-2.45+.176*medium+.047*fine
        shear=np.exp(-(cotton/1.73)**2)*np.clip(.72+.32*coarse+.23*medium,.07,1.)
        remaining+=.223*drag*lift*(1.-.84*shear)
        remaining+=.023*shear*np.exp(-(x/7.8)**2)*np.maximum(0.,.77+.31*np.cos(10.*cotton)+.17*fine)
        # A fingertip dragged as it lifted, partly erasing the whorl.
        furrow=y+2.66+.022*x*x+.183*medium
        skiff=np.exp(-(x/11.2)**2-(furrow/3.5)**2)
        remaining+=skiff*.023*np.maximum(0.,.63+.46*marks(rng,furrow,.37)+.23*talc)
        remaining+=.054*blot*np.exp(-((arch-6.1)/1.3)**2-((x-4.)/5.1)**2-((y-3.5)/7.74)**2)
        dust+=.094*drag
    # This material, including the stroke left as the cloth lifts,
    # is driven only by the contact times in the blue channel.
    swab=towelling(i,line,rng,coarse,medium,fine,talc)
    grit=fleck_field(i,rng,n)
    hull=np.clip((radius-r+6.1)*.193,0.,1.)
    dust+=grit*(1.0-.55*hull)+swab
    remaining+=grit*(.118+.75*hull)+swab*(.245,.42,.35,.4,.36)[i]
    # Traces of a previous pass at the very edge of the glass. No
    # continuous dirty ring, and only a narrow remainder aft.
    edge=np.exp(-((r-radius-2.36+.19*coarse)/1.77)**2)
    raw=marks(rng,radius+.093*coarse+.065*medium,.242)
    remaining+=edge*np.maximum(0.,raw+.33+.22*talc)*np.maximum(0.,blot-.18)*.062
    primary=pack_fields(i,line,dust,remaining,i==0 or i==4)
    first=None
    if i==0:
        # Ungathered haze along the outer side of the streak. Lift the
        # broad deposit on the first oval. The short return sees only the
        # finer traces in 'primary'. Leave untouched corners alone.
        haze=np.exp(-((rr-2.48)/7.72)**2-((th+.24)/.86)**2)
        haze*=np.maximum(.13,.61+.25*marks(rng,rr,.24)+.13*marks(rng,rr,.94)+.11*medium)
        haze*=.145*blot+.042
        haze+=.04*np.maximum(0,.37+medium*.3+fine*.06)*np.exp(-((radius-33.)/13.)**2)
        haze+=.42*pits*haze
        first=pack_fields(i,line,haze,0.,False,'First oval')
    return primary,first


def pack_fields(i,line,dust,remaining,late,name='Lapping'):
    n=len(line)
    t,f=contact(i,late)
    g=np.clip(line/SPAN+.5,0,1)
    # Bilinear sub-frame interpolation weighted by contact. Dividing by
    # pressure at the end avoids mixing a zero time into the periphery.
    step=g*(t.shape[0]-1)
    k=step.astype(np.int32)
    w=step-k.astype(np.float32)
    def upsample(field):
        tmp=field[:,k]*(1.-w)+field[:,k+1]*w
        return tmp[k]*(1.-w[:,None])+tmp[k+1]*w[:,None]
    force=upsample(f)
    stamp=upsample(t*f)/np.maximum(force,1.e-8)
    # The final firm pass clears a little more in the contact patch.
    # No cleaning outside the path, nor on the packing beyond the lip.
    if i==0 and late:
        force=1.-np.maximum(0.,1.-force)**1.29
    data=np.ones((n,n,4),np.float32)
    data[:,:,0]=(remaining+dust*(1.-force))/MASK_GAIN
    data[:,:,1]=dust*force/MASK_GAIN
    data[:,:,2]=stamp/WIPE_END
    img=bpy.data.images.new('GLASS_'+name+' · '+PANE_NAMES[i],width=n,height=n,alpha=False,float_buffer=False,is_data=True)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(np.clip(data,0.,1.).ravel())
    img.update()
    img.pack()
    return img


def residue(g,mask):
    co=g.node('TexCoord',-2790,-120).outputs['Object']
    xy=g.node('VectorMath',-2580,-120,co,(1000/SPAN,1000/SPAN,0),(.5,.5,0),operation='MULTIPLY_ADD')
    tex=g.node('TexImage',-2360,-120,xy.outputs[0],image=mask[0],extension='EXTEND')
    tex.label='Fixed film  /  loose film  /  contact frame'
    fixed_pass,liftable,t=g.node('SeparateColor',-2060,-120,tex.outputs[0]).outputs[:3]
    clock=g.node('Value',-2060,-380)
    clock.label='Local wipe'
    for f in (0,WIPE_END):
        pin=clock.outputs[0]
        pin.default_value=f/WIPE_END
        pin.keyframe_insert(data_path='default_value',frame=f)
    action=g.nt.animation_data.action
    action.name=g.mat.name+' · Wipe'
    for curve in action.fcurves:
        for k in curve.keyframe_points: k.interpolation='LINEAR'
    dist=g.op('SUBTRACT',t,pin,-1850,-395)
    passing=g.ramp(dist,-.010,.010,0.,1.,-1640,-420)
    # The damp nap carries off the loose powder in two frames. The very
    # thin drag behind it clears more slowly, over approximately a second.
    flash=g.ramp(dist,-.18,-.009,0.,.24,-1640,-560)
    film=g.op('MAXIMUM',passing,flash,-1430,-498)
    lifting=g.op('MULTIPLY',liftable,film,-1420,-300)
    combined=g.op('ADD',fixed_pass,lifting,-1210,-285)
    if mask[1]:
        old=g.node('TexImage',-2360,-650,xy.outputs[0],image=mask[1],extension='EXTEND')
        old.label='First oval · broad deposit'
        fixed,film,at=g.node('SeparateColor',-2060,-655,old.outputs[0]).outputs[:3]
        dt=g.op('SUBTRACT',at,pin,-1850,-770)
        sweep=g.ramp(dt,-.011,.011,0.,1.,-1640,-825)
        moist=g.ramp(dt,-.21,-.009,0.,.32,-1640,-1050)
        first=g.op('MAXIMUM',sweep,moist,-1420,-1050)
        fade=g.op('MULTIPLY',film,first,-1420,-715)
        loose=g.op('ADD',fixed,fade,-1210,-740)
        combined=g.op('ADD',combined,loose,-1000,-485)
    qty=g.op('MULTIPLY',combined,MASK_GAIN,-790,-361,True)
    return qty,t,passing


def optic_finish(i,mask):
    """Thin pane approximation over real shallow steps. The front surface
    reflects cloth and sky with the ZnS Fresnel term. Straight-through rays
    let the instrument see the same light without a caustic."""
    g=Graph('Irtran II · '+PANE_NAMES[i],'F3EBD6',.058)
    g.nt.nodes.remove(g.p)
    f=g.node('Fresnel',-300,300,ZNS_IOR)
    glossy=g.node('BsdfAnisotropic',-280,70,(1.,.98,.942,1.),.057)
    tint=g.node('BsdfTransparent',-280,-243,shared._linear('#F3EBD6'))
    mix=g.node('MixShader',25,200,f.outputs[0],tint.outputs[0],glossy.outputs[0])
    # The ray transmitted through our thin skin has not actually bent.
    # On exit from below, don't apply total internal reflection to that
    # unbent ray. A second attenuated pass admits skylight to the stop.
    back=g.node('NewGeometry',-285,825).outputs['Backfacing']
    inner=g.node('BsdfTransparent',-220,-449,(.845,.811,.69,1.))
    both=g.node('MixShader',300,180,back,mix.outputs[0],inner.outputs[0])
    traces,_,_=residue(g,mask)
    rough=g.ramp(traces,0.,.15,.049,.315,-570,30)
    g.put(glossy,'Roughness',rough)
    # Dry salt rises just enough to catch light travelling nearly tangent
    # to the crystal. The glass itself remains completely flat.
    chalk=g.node('Bump',50,-560)
    g.put(chalk,'Height',traces)
    g.put(chalk,'Strength',.72)
    g.put(chalk,'Distance',.00023)
    dust=g.node('BsdfDiffuse',280,-295,shared._linear('#E4C69A'),.56)
    g.put(dust,'Normal',chalk.outputs[0])
    surface=g.node('MixShader',550,120,traces,both.outputs[0],dust.outputs[0])
    g.out.location=(800,120)
    g.put(g.out,0,surface.outputs[0])
    return g.mat


def back_face():
    # Ghost of the cloth at the far interface. The clear plate in the
    # template spans 1.3 mm. Under the straight-through approximation
    # the virtual displacement is about 0.45 mm at our viewing angle.
    g=Graph('Lower face','E8D5AA',.09)
    g.nt.nodes.remove(g.p)
    f=g.node('Fresnel',-610,510,ZNS_IOR)
    echo=g.op('MULTIPLY',f.outputs[0],BACK_RETURN,-351,520)
    polished=g.node('BsdfAnisotropic',-325,201,(.99,.944,.777,1.),.107)
    clear=g.node('BsdfTransparent',-306,-57,(.99,.985,.98,1.))
    m=g.node('MixShader',82,199,echo,clear.outputs[0],polished.outputs[0])
    side=g.node('NewGeometry',-328,1000).outputs['Backfacing']
    mix=g.node('MixShader',288,238,side,m.outputs[0],clear.outputs[0])
    g.put(g.out,0,mix.outputs[0])
    return g.mat


def window(a,i,bottom):
    little=i==4
    r=CENTRE if little else R
    n=176 if little else (512 if i==0 else TURN)
    mask=buff_map(i)
    face=optic_finish(i,mask)
    edge=Graph('Lap · '+PANE_NAMES[i],'302A22',(.193,.41,.447,.41,.384)[i])
    if i==0:
        # The rolled lip holds some dry haze until the short return of
        # the rag. Drive its micro-roughness with the same contact field
        # as the flat, never with a key on brightness or lamp strength.
        qty,stamp,before=residue(edge,mask)
        outside=edge.op('LESS_THAN',stamp,.035,-770,310)
        dull=edge.op('MAXIMUM',outside,before,-550,275)
        lap=edge.ramp(dull,0.,1.,LAP_CLEAN,LAP_DRY,-305,180)
        grain=edge.op('MULTIPLY',qty,.205,12,-310)
        rough=edge.op('ADD',lap,grain,244,-100)
        edge.put(edge.p,'Roughness',rough)
        # The polishing cut follows the circumference of the chamfer.
        azimuth=edge.node('Tangent',150,-720,direction_type='RADIAL',axis='Z')
        edge.put(edge.p,'Tangent',azimuth.outputs[0])
        edge.put(edge.p,'Anisotropic',.65)
        edge.put(edge.p,'Specular Tint',(1.,.94,.79,1.))
        edge.p.location=(490,180)
        edge.out.location=(1070,180)
        clear=edge.node('BsdfTransparent',490,-666,(.85,.74,.53,1.))
        translucent=edge.node('MixShader',810,120,.21,edge.p.outputs[0],clear.outputs[0])
        edge.put(edge.out,0,translucent.outputs[0])
    else:
        # Rough ground edge with shiny islands left by lapping.
        co=edge.node('TexCoord',-980,150).outputs['Object']
        grind=edge.noise(co,84,-760,230,3)
        etched=edge.ramp(grind,.29,.71,.386 if i==1 else .331,.584,-420,100)
        if i==1: edge.put(edge.p,'Specular IOR Level',.347)
        edge.put(edge.p,'Roughness',etched)
    edge.put(edge.p,'IOR',ZNS_IOR if i==0 else 1.91)
    p=Part()
    p.lathe([(r-.1,3.6),(r,3.6)],face,n,cap=True,smooth=False)
    # A narrow cylindrical lap between two rounds. At the last camera
    # position the half-vector to MAST is 60 degrees from the pane normal.
    profile=[(r,3.6)]
    if i==0:
        for k in range(1,11):
            th=radians(58*k/10)
            profile.append((r+.69*sin(th),3.6-.69*(1-cos(th))))
        for k in range(9):
            th=radians(58.2+k*.45)
            x,z=profile[-1]
            profile.append((x+.089*cos(th),z-.089*sin(th)))
        for k in range(7):
            x,z=profile[-1]
            th=radians(64+4*k)
            profile.append((x+.046*cos(th),z-.046*sin(th)))
    else:
        w=(0,.54,.48,.61,.34)[i]
        for k in range(1,13):
            th=pi*k/24
            profile.append((r+w*sin(th),3.6-w*(1-cos(th))))
    profile.append((profile[-1][0],1.704))
    p.lathe(profile,edge.mat,n)
    p.face(p.loop([polar(r+.118,tau*k/n,3.146) for k in range(n)]),bottom)
    a.replace('Pane',i,p)


def bore_point(i,r,h,th):
    # A reduced model of the perspective into the bore, inside the
    # uncut crown. At the far side the three terraces are seen face-on.
    s=CENTRE/R if i==4 else 1.
    recess=min(1.,max(0.,(49.-r)/10))
    u,v=((3.45,4.05),(4.06,3.42),(4.41,2.96),(3.41,4.46),(4.84,5.13))[i]
    return (s*(r*cos(th)-u*recess),s*(r*sin(th)-v*recess),h)


def spring_ring(i,p,m):
    """An interrupted spring in the groove on the inner barrel. A short
    relief behind each ear takes a prong. No further surfaces of glass."""
    gap=(.94,2.97,-.27,1.54,2.23)[i]
    n=288 if i!=4 else 144
    ang=[gap+.064+(tau-.128)*j/n for j in range(n+1)]
    prev=None
    for j,angle in enumerate(ang):
        d=min(j,n-j)
        tab=.93*exp(-((d-1.75)/1.86)**2)
        rad=42.61 if i==4 else 44.98
        z0=1.73 if i==4 else 1.58
        def point(u,v):
            return bore_point(i,rad+u,z0+v,angle)
        ring=p.loop([point(x,z) for x,z in
                     ((-.26-tab,-.62),(-.28-tab,-.21),(-.23-tab,-.047),
                      (-.13-tab,.02),(.06-tab,.057),(.55,.04),(.69,-.04),
                      (.73,-.269),(.73,-.65))])
        if prev is None:
            p.face(ring[::-1],m['seat'])
        else:
            for k,mat in enumerate(('seat','well','spacer','circlip','well','stop','felt','seat')):
                if k==4 and d in (1,2) and j>0:
                    mat='throat'
                p.face((prev[k],prev[k+1],ring[k+1],ring[k]),m[mat],True)
        prev=ring
    p.face(prev,m['seat'])


def optics(a,i,m):
    r=R if i!=4 else CENTRE
    scale=r/R
    p=Part()
    # The true wells are inside the plane. We have only 3.6 mm above the
    # uncut skin. Compress the bore in depth, foreshorten the near wall and
    # preserve the slopes of the inner optic with normals in its own space.
    # At S4 angle the near wall largely disappears behind the rim.
    g=Graph('Collector · '+PANE_NAMES[i],('766839','596958','495855','655D39','75684A')[i],
            (.185,.209,.222,.215,.175)[i],.74)
    co=g.node('TexCoord',-1210,200).outputs['Object']
    curvature=(6.8,6.31,7.87,6.72,8.71)[i]/scale
    slope=g.node('VectorMath',-950,200,co,(-curvature,-curvature,0),operation='MULTIPLY')
    dx,dy=((.117,.159),(.029,.122),(.126,-.047),(-.085,.074),(.027,.043))[i]
    sg=1 if i==3 else -1
    axis=g.node('VectorMath',-730,200,slope.outputs[0],(dx*sg,dy*sg,1.),operation='ADD')
    world=g.node('VectorTransform',-510,200,axis.outputs[0],
                 vector_type='NORMAL',convert_from='OBJECT',convert_to='WORLD')
    g.put(g.p,'Normal',world.outputs[0])
    g.put(g.p,'Specular IOR Level',.76)
    g.put(g.p,'Specular Tint',(.78,.94,.87,1.))
    profile=((37.6,.148),(39.8,.185),(40.58,.20),(40.84,.274),
        (40.97,.49),(41.18,.54),(41.58,.54),(41.83,.445),(42.09,.485),
        (42.26,.52),(43.25,.57),(44.06,.615),(44.33,.77),(44.48,.975),
        (44.61,1.07),(45.09,1.09),(46.21,1.18),(48.25,1.96),(48.41,2.05),
        (48.64,2.055),(49.24,2.15),(50.26,2.18))
    mats=[g.mat]+[m[k] for k in ('felt','well','well','well','felt','felt',
            'well','stop','well','felt','well','felt','stop','well','felt',
            'well','well','stop','well','felt')]
    if i==4:
        profile=((29.9,.23),(32.6,.28),(34.4,.31),(35.6,.76),(36.95,.83),
                 (40.,.87),(44.37,1.55),(46.26,1.86),(49.,2.16),(50.25,2.18))
        mats=[g.mat]+[m[k] for k in ('felt','well','spacer','well','felt','stop','well','felt')]
    elif i==0:
        # Just beneath the glass the retaining ledge is polished on its
        # inner turn. A little light leaks through the turned crystal.
        profile=profile[:17]+((46.65,1.38),(46.9,1.65),(47.06,2.13),
                      (47.23,2.52),(47.48,2.93),(47.65,2.9),(47.76,2.76),
                      (47.95,2.43),(48.07,2.22),(48.15,2.1),(48.47,2.1),(49.5,2.15),(50.26,2.18))
        inner=Graph('Inboard lap','AD8960',.298,.64).mat
        mats=mats[:16]+[m['well'],m['well'],m['well'],m['felt'],m['well'],m['stop'],
                        inner,inner,inner,inner,m['felt'],m['well'],m['felt']]
    n=320 if i!=4 else 128
    prev=None
    for k,(x,h) in enumerate(profile):
        ring=p.loop([bore_point(i,x,h,tau*j/n) for j in range(n)])
        if not k: p.face(ring,g.mat)
        else: p.bridge(prev,ring,mats[k-1])
        prev=ring
    spring_ring(i,p,m)
    a.replace('Backing',i,p)


def crush(i,angle):
    if i not in CRUSH: return 0.
    centre,width=CRUSH[i]
    delta=(angle-centre+pi)%tau-pi
    return exp(-(delta/width)**2)


def seal_warp(i,angle):
    return (.051*sin(9*angle+i)+.048*sin(31*angle-.8*i)+.026*cos(73*angle),
            .029*cos(19*angle+.7*i)-.235*crush(i,angle)+.014*sin(43*angle-i))


def seal_z(i,d,theta):
    """Rest loose matter on the same compressed profile as the packing."""
    offset,dz=seal_warp(i,theta)
    d-=offset
    for (x0,z0),(x1,z1) in zip(PACK_PROFILE,PACK_PROFILE[1:]):
        if x0<=d<=x1:
            return z0+(z1-z0)*(d-x0)/(x1-x0)+dz
    return 1.82+dz


def gasket(a,i,m):
    p=Part()
    r=R if i!=4 else CENTRE
    dr=1 if i!=4 else 1/3
    def squash(radius,h,theta):
        dx,dz=seal_warp(i,theta)
        return radius+dx*dr,h+dz
    profile=[(r+x*dr,h) for x,h in PACK_PROFILE]
    n=TURN if i!=4 else 144
    p.lathe(profile,[m['rubber' if k in (0,1,4,5,6,7,11,12,13) else 'black'] for k in range(len(profile)-1)],
            n=n,warp=squash)
    me=a.replace('Packing',i,p)
    load=me.attributes.new('GLASS_crush','FLOAT','POINT')
    load.data.foreach_set('value',[crush(i,tau*k/n) for k in range(n)]*len(profile))


def perforate(p,ri,ro,h,mat,i):
    loops=[]
    for r,sg in ((ro,1),(ri,-1)):
        loops.append([Vector(polar(r,sg*tau*j/TURN,h)) for j in range(TURN)])
    for k in range(FASTENERS):
        u,v=HOLES[i][k]
        loops.append([Vector((u+1.76*cos(tau*j/48),v-1.76*sin(tau*j/48),h)) for j in range(48)])
    start=len(p.verts)
    p.verts.extend(tuple(x) for loop in loops for x in loop)
    for tri in tessellate_polygon(loops):
        t=tuple(i+start for i in tri)
        v,w,z=[Vector(p.verts[k]) for k in t]
        p.face(t if (w-v).cross(z-v).z>=0 else t[::-1],mat)


def collar_metals(i,m):
    # A whiter, recently faced ring aft, honey oxide on the forward one.
    # Leave the gross dimensions and centres as on the shared drawing.
    c,r,t,col,e,patina=(
        ('E1DCD2',.318,.801,'827F78',.618,.84),
        ('BAC4C6',.429,.886,'727877',.71,.92),
        ('D6BD97',.458,.761,'7D725E',.687,1.17),
        ('C9C5BB',.351,.823,'7D7364',.711,.87),
        ('CAC3B6',.34,.751,'85827A',.506,.79))[i]
    return dict(m,alloy=metal(PANE_NAMES[i]+' · spun face',c,r,t,True,2.55*patina),
                rim=metal(PANE_NAMES[i]+' · edge oxide',col,e+.031,.59,True,3.6*patina,wear=True))


def pin_spanner(p,m):
    """A tiny threaded keeper. Three recessed holes to take the pin key.
    Chamfer each mouth to pick up the sky even in the shadow of the cloth."""
    loops=[]
    for r,sg in ((18.64,1),(17.49,-1)):
        loops.append([Vector(polar(r,sg*tau*j/160,1.76)) for j in range(160)])
    for k in range(3):
        u,v,_=polar(18.06,.286+k*tau/3,0.)
        loops.append([Vector((u+.514*cos(tau*j/24),v-.514*sin(tau*j/24),1.76)) for j in range(24)])
        p.lathe([(.32,.76),(.375,1.563),(.392,1.661),(.465,1.749),(.514,1.76)],
                [m['throat'],m['seat'],m['burr'],m['lathe']],24,(u,v),cap=True)
    start=len(p.verts)
    p.verts.extend(tuple(x) for loop in loops for x in loop)
    for tri in tessellate_polygon(loops):
        p.face(tuple(i+start for i in tri),m['alloy'])


# Small depressions at the outer arris, in radians and mm. The polished
# land between cutter runs is only exposed where the oxide was rubbed off.
DENTS=(
    ((-2.267,1.26,.17),(-2.22,.76,.074),(-1.41,.71,.116),(.514,.99,.067)),
    ((-.48,1.11,.14),(1.38,.81,.124),(-1.85,.74,.08)),
    ((-.96,1.53,.19),(-.889,1.22,.12),(.087,.79,.103),(2.08,.87,.085)),
    ((-2.638,.97,.13),(.63,.85,.19),(.719,.81,.093),(-.817,1.26,.111)))
SHEEN=(((-1.81,.117),(.21,.26),(2.22,.18)),
       ((-.39,.29),(-2.74,.215)),
       ((.15,.208),(-1.14,.145),(1.49,.232)),
       ((.79,.234),(-.863,.189),(-2.37,.215)))


def outside_turn(p,i,m):
    n=TURN*3
    profile=((57.96,1.8),(58.025,1.77),(58.09,1.78),(58.16,1.785),(58.21,1.77),
             (58.43,1.675),(58.72,1.36),(58.95,.972),(59.,.78),(59.,.26),
             (58.96,.145),(58.94,-1.96))
    prev=None
    data=[]
    for j in range(n):
        a=tau*j/n
        t=(a+pi)%tau-pi
        d=sum(depth*exp(-((t-centre)*59/w)**2)
              for centre,w,depth in DENTS[i])
        wear=max(exp(-((t-c)/w)**2) for c,w in SHEEN[i])
        wear*=.85+.16*sin(91*a)+.15*cos(a*246+i)+.063*cos(a*349)
        chatter=.011*sin(a*7+2*i)+.009*cos(a*38-i)+.004*sin(a*77)
        data.append((t,d,wear,chatter))
    load=[0.]*len(p.verts)
    for k,(r,z) in enumerate(profile):
        pts=[]
        for j,(th,d,w,h) in enumerate(data):
            f=max(0.,min(1.,(r-58.08)/.37,(z-.35)/.74))
            # Match the chords on the tessellated flat exactly.
            radius=r if k else r*cos(pi/TURN)/cos((j%3-1.5)*tau/n)
            rr=radius-f*d*(.96+.19*cos(283*th))+h*f
            hh=z+f*(h-d*(.73+.23*sin(125*th)))
            pts.append(polar(rr,th,hh))
            # The smoothly polished shoulders of a ding are less deep
            # than its dark centre. Only the high land is newly exposed.
            burden=max(0.,1.-.23*abs(k-5))
            load.append(min(1.,burden*(1.12*w+6.2*d)))
        row=p.loop(pts)
        if prev is not None:
            for j,(th,d,w,h) in enumerate(data):
                mat=('groove','groove','lathe','alloy')[k-1] if k<=4 else 'rim'
                if i==0 and -.116<th+1.824<.031 and k==5:
                    mat='lathe'
                q=(j+1)%n
                p.face((prev[j],row[j],row[q],prev[q]),m[mat],d<.055)
        prev=row
    return load


def retainer(a,i,m):
    p=Part()
    if i!=4:
        p.lathe([(R+3.68,.32),(R+3.75,1.36),(R+3.88,1.59),(R+4.08,1.77),(R+4.25,1.8)],
                [m['seat'],m['rim'],m['alloy'],m['alloy']])
        perforate(p,R+4.25,R+7.96,1.8,m['alloy'],i)
        wear=outside_turn(p,i,m)
    else:
        p.lathe([(17.18,.75),(17.21,1.42),(17.3,1.66),(17.44,1.75),(17.49,1.76)],
                 [m['seat'],m['groove'],m['lathe'],m['burr']],n=160)
        pin_spanner(p,m)
        p.lathe([(18.64,1.76),(18.7,1.73),(18.81,1.62),(18.97,1.36),(19.,1.235),(19.,-.8)],
                 [m['lathe'],m['groove'],m['rim'],m['rim'],m['rim']],n=160)
    me=a.replace('Retainer',i,p)
    if i!=4:
        load=me.attributes.new('GLASS_wear','FLOAT','POINT')
        load.data.foreach_set('value',wear)


def screws(a,i,m):
    seats,heads=Part(),Part()
    if i==WINK[0]:
        bright_cut=Graph('Polished flute','615655',.020,1.).mat
    for j in range(FASTENERS):
        centre=HOLES[i][j]
        tarnish=(j+2*i)%7 in (2,4)
        bed=m['dull'] if tarnish else m['seat']
        # Female rolled edge of the seat. The 3.52 mm mouth really is open.
        seats.lathe([(.98,.53),(1.06,.62),(1.43,1.14),(1.52,1.42),(1.537,1.56),
                     (1.65,1.742),(1.70,1.79),(1.76,1.8)],
                    [m['throat']]*3+[bed,m['alloy'],m['lathe' if not tarnish else 'groove'],m['alloy']],48,centre,cap=True)
        ang=a.rng.uniform(-pi,pi)
        bright=(i,j)==WINK
        if bright: ang=radians(SLOT_YAW)
        if (i,j) in TORN: ang=-.87 if i==0 else -.54
        dx,dy=cos(ang),sin(ang)
        finish=m['tin' if bright else ('old' if tarnish else
                      'nickel' if (i+2*j)%5 in (0,2) else 'screw')]
        h=1.731 if bright else a.rng.uniform(1.563,1.749)
        tilt=a.rng.uniform(-.027,.027)
        slot=a.rng.uniform(.159,.227)
        seats.lathe([(1.392,h-.46),(1.48,h-.36),(1.45,h-.62)],m['throat'],36,centre,cap=True)
        for side in (1,-1):
            prev=None
            lip=bright and side==1
            # Slot has depth along its full length. After cutting the slot
            # the two lobes are slightly crowned and the leading edge rolled.
            if bright:
                tilt=0.
                slot=.18
                h=1.789 if lip else 1.683
            head=((.79,slot+.137,0),(1.164,slot+.122,.014),(1.308,slot+.097,.041),
                  (1.40,slot+.045,.083),(1.458,slot,.144),(1.487,slot,.206),
                  (1.479,slot,.36),(1.37,slot,.52))
            if lip:
                head=((1.29,slot+.151,0),(1.336,slot+.077,.023),(1.377,slot+.037,.049),
                      (1.449,slot,.181),(1.475,slot,.227),(1.47,slot,.355),(1.37,slot,.52))
            for level,(radius,w,d) in enumerate(head):
                theta=asin(w/radius)
                pts=[]
                def coord(u,v,z):
                    u,v=u*side,v*side
                    return (centre[0]+dx*u-dy*v,centre[1]+dy*u+dx*v,h-z+tilt*u)
                for k in range(25):
                    b=theta+(pi-2*theta)*k/24
                    pts.append(coord(radius*cos(b),radius*sin(b),d))
                for k in range(1,13):
                    x=radius*cos(theta)*(2*k/13-1)
                    scar=((.338*exp(-((x-.55)/.342)**2)+.194*exp(-((x-.12)/.158)**2))
                          * (1. if side==1 else .50) if (i,j) in TORN and level<5 else 0)
                    depth=d
                    if lip and level in (1,2) and 2<=k<=10:
                        # Two fine facets on the rolled edge. The steeper
                        # lower facet admits only a thread of the source.
                        depth=.074/math.tan(radians(FLUTE_ANGLE))
                        if level==2:
                            depth+=.04/math.tan(radians(FLUTE_ANGLE-.57))
                    pts.append(coord(x,w+scar,depth+scar*.49))
                loop=heads.loop(pts)
                if prev is None: heads.face(loop,finish)
                else:
                    for q in range(len(loop)):
                        r=(q+1)%len(loop)
                        mat=finish
                        if q>=24:
                            cut=3 if lip else 4
                            if level>=cut: mat=m['seat' if level==cut else 'throat']
                            if (i,j) in TORN and 30<=q<=35 and level<5:
                                mat=m['burr' if level<3 else 'dull']
                            if lip and level in (1,2): mat=bright_cut if 26<=q<=33 else m['throat']
                        heads.face((prev[q],loop[q],loop[r],prev[r]),mat,q<24)
                prev=loop
    a.replace('Retainer.Heads',i,heads)
    a.replace('Retainer.Slots',i,seats)


def tamp(a):
    """A fleck of dry compound on the screw lip is pushed into the groove.
    Only the clot moves, never the screw or its material. Use the peak of
    actual pad contact and finish while the part is still under the rag.
    """
    i,j=WINK
    u,v=HOLES[i][j]
    z=1.64
    p=Part()
    mat=Graph('Clot of buff','A48C74',.82).mat
    prev=None
    for k in range(37):
        t=k/36
        x=2.06*(t-.5)
        h=min(1.,sin(pi*t)*3+.076)
        pts=[]
        for d in range(14):
            th=tau*d/14
            r=h*(.964+.048*sin(36*t+th)+.053*cos(58*t+3*th))
            pts.append((x,.203*cos(th)*r+.019*cos(15*t),.172*sin(th)*r+.012*cos(49*t)))
        row=p.loop(pts)
        if prev is not None: p.bridge(row,prev,mat)
        prev=row
    ob=a.add('Compressed chalk',i,p)
    q=ob.rotation_euler.to_matrix()
    pos=ob.location.copy()
    tip=pos+q@Vector((.001*u,.001*v,.001*z))
    k=min(range(1,46),key=lambda f:(base.polish(f)['pad']-tip).length)
    for f,dx,dy,h,sy,sz in ((k-4,0,.19,1.64,1.,1.),(k-1,.06,.14,1.55,.76,.7),
                              (k+2,.19,.038,1.426,.56,.45),(k+4,.24,.022,1.39,.54,.38)):
        ob.location=pos+q@Vector((.001*(u+dx),.001*(v+dy),.001*h))
        ob.scale=(1.,sy,sz)
        ob.keyframe_insert(data_path='location',frame=f)
        ob.keyframe_insert(data_path='scale',frame=f)


def film(name,col,rough=.61,metallic=.03):
    """Particle coverage varies across and along a stain."""
    g=Graph(name,col,rough,metallic)
    value=g.node('Attribute',-1210,460,attribute_name=DAB).outputs['Fac']
    co=g.node('TexCoord',-1250,-70).outputs['Object']
    n=g.noise(co,2320.,-990,0,2)
    density=g.ramp(n,.22,.76,.02,1.66,-720,100)
    breakup=g.op('MULTIPLY',density,value,-430,460,True)
    clear=g.node('BsdfTransparent',-40,420)
    choose=g.node('MixShader',280,320,breakup,clear.outputs[0],g.p.outputs[0])
    g.put(g.out,'Surface',choose.outputs[0])
    return g.mat


def lay(a,label,i,p,coverage):
    ob=a.add(label,i,p)
    v=ob.data.attributes.new(DAB,'FLOAT','POINT')
    v.data.foreach_set('value',coverage)
    ob.visible_shadow=False
    return ob


def grain(p,c,r,mat,rng,aspect=.78):
    # Half-buried irregular flake, convex top, different tip angles.
    x,y,z=c
    count=rng.randrange(5,9)
    angles=[(j+rng.uniform(-.22,.22))*tau/count for j in range(count)]
    scale=[rng.uniform(.69,1.12) for j in angles]
    a=rng.random()*pi
    ht=rng.uniform(.45,1.1)
    ud=rng.uniform(-.35,.35)
    vd=rng.uniform(-.35,.35)
    prev=None
    for size,h in ((.39,.82),(.84,.46),(1.,.18),(.76,-.36)):
        pts=[]
        for t,s in zip(angles,scale):
            u=size*s*cos(t)+h*ud
            v=size*s*sin(t)*aspect+h*vd
            pts.append((x+r*(cos(a)*u-sin(a)*v),y+r*(sin(a)*u+cos(a)*v),
                        z+r*(ht*h+rng.uniform(-.105,.105))))
        row=p.loop(pts)
        if prev is None: p.face(row,mat)
        else: p.bridge(prev,row,mat,False)
        prev=row


def grit(a):
    i,j=WINK
    rng=random.Random(SEED+602)
    p=Part()
    mats=[Graph('Salt','DDD4BA',.43).mat,Graph('Silt','A47B54',.64).mat,
          Graph('Mica','DBCCAD',.248,.44).mat,Graph('Grey grit','C2C4BE',.603).mat]
    k=0
    while k<SPECKS:
        th=rng.gauss(.365,.234)
        if not CRESCENT[0]<th<CRESCENT[1] or any(b<th<c for b,c in GAPS): continue
        d=rng.uniform(1.87,3.53)
        radius=.094+.246*rng.random()**2
        z=seal_z(i,d,th)
        grain(p,polar(R+d,th,z-.03*radius),radius,rng.choice(mats[:3]),rng,rng.uniform(.57,1.03))
        k+=1
    x,y=HOLES[i][j]
    grain(p,(x+1.13,y-.028,1.625),.338,mats[-1],rng,.78)
    # A few sharp particles stick in the countersink. A shallow mark
    # runs out on the alloy where a fold has forced the paste outwards.
    for _ in range(21):
        th=rng.gauss(.411,.053)
        rad=rng.uniform(54.34,55.76)
        if hypot(rad*cos(th)-x,rad*sin(th)-y)<1.88: continue
        grain(p,polar(rad,th,1.789),rng.uniform(.095,.216),rng.choice(mats[:3]),rng,.79)
    a.add('Flakes',i,p)
    aggregate(a,mats)
    loosened(a,mats)


def aggregate(a,mats):
    # A few tiny angular salt crystals surrounding the larger specks.
    # Most of the dust remains very fine, embedded in the packing film.
    i=WINK[0]
    rng=random.Random(SEED+297)
    p=Part()
    for th,d,ds,count in ((.329,2.79,.029,17),(.472,2.12,.034,21),
                           (.369,3.43,.012,7),(.043,2.11,.032,14),
                           (.728,2.78,.024,11),(.263,2.19,.007,8)):
        for k in range(count):
            a0=rng.gauss(th,ds)
            v=d+rng.gauss(0.,.32)
            if not 1.73<v<3.65 or any(x<a0<y for x,y in GAPS): continue
            if not CRESCENT[0]<a0<CRESCENT[1]: continue
            r=rng.uniform(.104,.227)
            z=seal_z(i,v,a0)+.033
            mat=rng.choices(mats,weights=(.47,.34,.14,.05))[0]
            grain(p,polar(R+v,a0,z),r,mat,rng,rng.uniform(.63,1.16))
    a.add('Crystalline residue',i,p)


def loosened(a,mats):
    """Five little clumps come loose behind the hem. Short slides in
    the curved channel only, then a check against the rubber and rest.
    All locations and heights are fixed at build time for random access."""
    i=WINK[0]
    rng=random.Random(SEED+885)
    for n,(th,d,run,begin,size) in enumerate((
            (.529,2.52,.134,34,.327),(.503,2.84,.095,35,.251),
            (.521,2.55,.146,36,.15),(.465,3.03,.109,35,.206),
            (.142,2.3,.127,33,.274))):
        p=Part()
        grain(p,(0.,0.,0.),size,mats[(2,0,0,1,0)[n]],rng,.67)
        ob=a.add('Loose grit',i,p)
        pos=ob.location.copy()
        rot=ob.rotation_euler.to_matrix()
        for f,progress,h,slide in ((-2,0.,0.,0.),(0,.061,.02,.03),
                     (2,.57,.17,-.23),(4,.915,.031,.106),(5,.978,.09,.14),
                     (7,1.,.019,.05),(9,1.002,0.,.0)):
            angle=th-run*progress
            b=d+(.23+.07*n)*progress+slide
            z=seal_z(i,b,angle)-.024+h
            ob.location=pos+rot@Vector(polar((R+b)*.001,angle,z*.001))
            ob.rotation_euler.z=progress*(2.1+n)
            ob.keyframe_insert(data_path='location',frame=begin+f)
            ob.keyframe_insert(data_path='rotation_euler',index=2,frame=begin+f)
        ob.animation_data.action.name=ob.name+' · cotton releases'


def crescent(a):
    i=WINK[0]
    p=Part()
    weight=[]
    chalk=film('Compound in packing','E9D5A9')
    for start,end in ((CRESCENT[0],GAPS[0][0]),(GAPS[0][1],GAPS[1][0]),(GAPS[1][1],CRESCENT[1])):
        prev=None
        n=round((end-start)*500)
        for k in range(n+1):
            t=k/n
            th=start+(end-start)*t
            envelope=exp(-((th-.36)/.427)**2)*min(1.,(sin(pi*t)*3.6)**1.07)
            middle=2.24+.18*sin(23*th)-.22*sin(8*th)+.088*cos(57*th)
            width=.69+.533*envelope+.154*cos(28*th)+.094*sin(64*th)
            pts=[]
            for d in range(24):
                pos=1.28+d*.1
                z=seal_z(i,pos,th)
                pts.append(polar(R+pos,th,z+.033))
                profile=exp(-((pos-middle)/width)**2*2.3)
                profile+=.356*exp(-((pos-3.1-.07*cos(15*th))/.12)**2)
                # A dragged fleck can reach the end of a gap along one lip
                # while the next lip carries almost no residue.
                fray=.68+.22*cos(318*th+5.73*pos)+.18*sin(169*th-6.5*pos)
                fray*=.57+.52*min(1.,sin(pi*t)*3.15)
                weight.append((1.07+.54*cos(139*th)+.33*sin(44*th))*profile*envelope*fray)
            row=p.loop(pts)
            if prev is not None: p.bridge(row,prev,chalk,closed=False)
            prev=row
    lay(a,'Broken crescent',i,p,weight)
    p=Part()
    weight=[]
    prev=None
    x,y=HOLES[i][WINK[1]]
    for k in range(119):
        th=.276+k*.002
        pts=[]
        for j in range(14):
            r=54.32+.25*j
            u,v,_=polar(r,th,0.)
            gap=hypot(u-x,v-y)-1.76
            fade=max(0.,min(1.,gap/.29))
            glint=exp(-((th-.401)/.058)**2)
            bed=exp(-((r-54.51-.12*cos(th*83))/.52)**2)
            scratch=exp(-((gap-.25+.23*sin(45*th))/.33)**2)
            wipe=sin(k*pi/118)**1.5
            weight.append(fade*glint*wipe*(.57*bed+.34*scratch)*(.91+.32*sin(232*th)))
            pts.append((u,v,1.823))
        row=p.loop(pts)
        if prev is not None: p.bridge(row,prev,chalk,closed=False)
        prev=row
    lay(a,'Lip of the seat',i,p,weight)


def lint(a):
    cotton=Graph('Cotton twist','D3C6AB',.657)
    cotton.put(cotton.p,'Sheen Weight',.46)
    for i,theta,sign in LINT:
        p=Part()
        prev=None
        for j in range(54):
            t=j/53
            d=1.93+1.08*t+.31*sin(6.1*t)+.15*cos(14.65*t+i)
            az=theta+sign*(.112*t+.004*cos(t*8)+.002*sin(t*22))
            h=seal_z(i,d,az)-.084+.213*sin(t*pi*.92)+.361*t**4+.047*cos(t*20.)
            r=(.065+.008*cos(t*24))*(1-t**4)+.009
            row=p.loop([polar(R+d+r*cos(k*tau/6),az,h+sign*r*sin(k*tau/6)) for k in range(6)])
            if prev is not None: p.bridge(prev,row,cotton.mat)
            prev=row
        ob=a.add('Thread',i,p)
        # The captured end stays embedded. A little free length catches
        # the wind when the hand unloads and rolls off the lip.
        basis=ob.shape_key_add(name='GLASS_Trap')
        keys=ob.data.shape_keys
        keys.name=ob.name+' · free end'
        pull=ob.shape_key_add(name='GLASS_Draught')
        press=ob.shape_key_add(name='GLASS_Squash')
        for k,(x,y,z) in enumerate(p.verts):
            t=(k//6)/53.
            free=t*t*(3.-2.*t)
            pull.data[k].co=basis.data[k].co+Vector((
                .00081*free,-.00057*sin(t*5.6+i)*free,.00037*free))
            press.data[k].co=basis.data[k].co+Vector((
                .00016*free,-.00021*free,-.00032*free))
        tip=ob.location+ob.rotation_euler.to_matrix()@Vector(p.verts[-1])*.001
        for f in range(0,218,2):
            pad=base.polish(f)
            dist=(tip-pad['pad']).length
            cover=min(1.,max(0.,(.082-dist)/.029))*min(1.,max(0.,1.-pad['lift']/.015))
            wind=.5+.227*sin(.92*f+i)+.145*cos(.61*f+1.8*i)+.113*cos(.21*f+.5)
            pull.value=wind*(1.-cover)
            press.value=cover
            for key in (pull,press):
                key.keyframe_insert(data_path='value',frame=f)
        keys.animation_data.action.name=keys.name+' · wind'


def smudges(a):
    dirt=film('Handling · enamel','896849',.47,.12)
    for i,angle in SMUDGES:
        p=Part()
        weight=[]
        rng=random.Random(SEED+95*i)
        for cluster in range(4):
            length=rng.uniform(.18,.575)
            centre=angle+rng.uniform(-.176,.23)
            start=rng.uniform(60.2,66.9)
            width=rng.uniform(.33,2.26) if i else rng.uniform(.49,2.69)
            prev=None
            for k in range(97):
                t=k/96
                th=centre+length*(t-.5)
                rr=start+4.8*t*t+.21*sin(6.2*t+i)+.061*sin(23*t)
                if not i: rr=start+2.45*cos(2.2*t+.64*cluster)+4.2*t+.17*sin(9*t)
                pts=[]
                for d in range(-6,7):
                    r=rr+width*d/6
                    x,y=r*cos(th),r*sin(th)
                    h=1000*(base.bare_roof(.001*y)-base.CROWN_H)
                    pts.append((x,y,h+.019))
                    weight.append((.22 if i else .145)*(1-(d/6)**2)**2*sin(t*pi)**1.7*(.78+.22*sin(16*t+d*.4)))
                row=p.loop(pts)
                if prev is not None: p.bridge(row,prev,dirt,closed=False)
                prev=row
        lay(a,'Heel smudge',i,p,weight)


def rubs(a):
    brass=film('Brassy contact','EBAD5E',.461,.54)
    for i,angle in RUBS:
        p=Part()
        weights=[]
        prev=None
        for k in range(65):
            th=angle+(.238 if i else .157)*(k/64-.5)
            mid=57.06-.39*sin(th*19+i)+.05*sin(th*169)
            row=p.loop([polar(mid+d*.182,th,1.813) for d in range(-5,6)])
            if prev is not None: p.bridge(row,prev,brass,closed=False)
            prev=row
            for d in range(-5,6):
                r=mid+d*.182
                x,y=polar(r,th,0)[:2]
                gap=min(hypot(x-u,y-v) for u,v in HOLES[i])-1.76
                fade=max(0.,min(1.,(gap-.17)/.31,(57.96-r)/.18))
                weights.append(fade*1.44*exp(-((d/(1.99 if i else 2.68))**2))*sin(k*pi/64)**.83)
        lay(a,'Alloy transfer',i,p,weights)


def skid(a,m):
    # The driver slipped on the aft retainer, following one scarred slot.
    i,j=TORN[0]
    u,v=HOLES[i][j]
    p=Part()
    prev=None
    for k in range(57):
        t=k/56
        x=u+1.82*cos(-.87)+t*6.08
        y=v+1.82*sin(-.87)-t*4.12+1.42*t*t
        w=.212*(1.-t**1.33)*(.91+.12*cos(31*t))
        row=p.loop([(x+d*w*.42,y+d*w,z) for d,z in ((-1.,1.812),(-.46,1.872),(.47,1.807),(1.,1.843))])
        if prev is not None:
            for q,mat in enumerate((m['burr'],m['throat'],m['lathe'])):
                p.face((prev[q],row[q],row[q+1],prev[q+1]),mat)
        prev=row
    a.add('Driver skid',i,p).visible_shadow=False


def feed(a,m):
    # Interrupted witness strokes from the final facing cut, about 0.08 mm
    # wide. Leave lands between them, clear of bored seats.
    rng=random.Random(SEED+188)
    for i,angle,span in TOOL_GROUPS:
        p=Part()
        for k in range(6):
            th=angle+span*rng.uniform(-.3,.3)
            sweep=span*rng.uniform(.31,.92)
            centre=54.42+.24*k+rng.uniform(-.053,.04)
            width=rng.uniform(.042,.101)
            prev=None
            for j in range(81):
                az=th+sweep*(j/80-.5)
                r=centre+.016*sin(17*az)
                if min(hypot(r*cos(az)-x,r*sin(az)-y) for x,y in HOLES[i])<2.05:
                    prev=None
                    continue
                w=width*(sin(pi*j/80)**.52+.021)
                row=p.loop([polar(r-w,az,1.809),polar(r,az,1.817),polar(r+w,az,1.809)])
                if prev is not None:
                    p.face((prev[0],prev[1],row[1],row[0]),m['groove'])
                    p.face((prev[1],prev[2],row[2],row[1]),m['lathe'])
                prev=row
        a.add('Turning strokes',i,p).visible_shadow=False


def skin_z(i,y):
    t=base.PANES[i][1]
    s=t/base.RADIUS
    c=sqrt(1.-s*s)
    z=0.
    for _ in range(3):
        z=(1000*(base.bare_roof(t+.001*(y*c+z*s))-base.roof(t))+y*s)/c
    return z


def bedding(a,i,m):
    p=Part()
    rng=random.Random(PACK_SEED+i)
    phase=rng.uniform(1,6)
    prev=None
    count=RIDGE_N if i!=4 else RIDGE_N//3
    size=1 if i!=4 else .49
    ro=(R+9.) if i!=4 else (CENTRE+3.)
    swells=((-1.62,.057),(.226,.19),(-.38,.12),(.331,.099),(-1.82,.24))
    b,w=swells[i]
    bias=(.94,.81,.91,.95,.98)[i]
    for j in range(count+1):
        k=j%count
        th=tau*k/count
        fullness=.53+.22*cos(5*th+phase)+.34*sin(8*th-phase)+.16*sin(31*th+i)+.11*sin(76*th-phase)+.072*cos(113*th)
        t=(th+pi)%tau-pi
        squeeze=exp(-((t-b)/w)**2)
        thin=(1.-.99*exp(-((t-b-.69)/.094)**4))*(1.-.97*exp(-((t-b+.53)/.14)**2))
        width=size*bias*thin*max(.01,.146+.994*fullness+.846*squeeze)
        height=size*thin*max(.069,.149+.342*fullness+.266*squeeze)
        pts=[]
        for d,z in ((-.113,1.),(-.01,.87),(.15,.59),(.45,.29),(.76,.18),(.954,.13),(1.,-.186)):
            r=ro-.055+d*width
            u,v=r*cos(th),r*sin(th)
            pts.append((u,v,skin_z(i,v)+z*height-.014))
        row=p.loop(pts)
        if prev is not None:
            mat='squeeze' if (fullness<.47 or squeeze>.4) else 'putty'
            p.bridge(row,prev,m[mat],closed=False)
        prev=row
    a.add('Bed',i,p)


def seating_marks(a):
    """The dark last edge of rubbed-down primer, feathered on the
    ENAMEL side of the junction. Follow the chordal fuselage exactly."""
    dark=film('Packing print','534238',.61,.13)
    dust=film('Trapped paste','C0A684',.51)
    for i in range(5):
        p=Part()
        coverage=[]
        mid=(R+9. if i!=4 else CENTRE+3.)
        n=461 if i!=4 else 167
        strength=(.84,.77,.96,.82,.92)[i]
        scale=1. if i!=4 else .59
        prev=None
        for j in range(n+1):
            a0=tau*(j%n)/n
            r=.89+.29*sin(a0*6.0+i*1.372)+.16*cos(17*a0+2*i)+.18*sin(39*a0-i)
            width=scale*(2.97*r+.54*cos(10*a0)+.27*sin(85*a0+i))
            width=min(5.,max(.46,width))
            # Taper the deposits in the gap between close neighbours.
            coords=[]
            for f in (0.,.11,.24,.39,.58,.74,1.):
                rad=mid-.21+width*f
                u,v,_=polar(rad,a0,0.)
                coords.append((u,v,skin_z(i,v)+.023))
                ring=exp(-((f-.59+.029*cos(a0*31))/.093)**2)
                coverage.append(strength*max(0.,r)*(.72*(1-f)**3+.08*ring))
            row=p.loop(coords)
            if prev is not None: p.bridge(row,prev,dark,closed=False)
            prev=row
        lay(a,'Seat shadow',i,p,coverage)
        # Short rubbed arcs point away from the bead, a few clear of it.
        p=Part()
        coverage=[]
        rng=random.Random(SEED+i*113)
        places=((-2.03,-1.21,.061),(-.37,-1.91),(-1.4,.42,2.86),
                (.351,1.91,-.82),(-1.49,.272))[i]
        for l,th in enumerate(places):
            for j in range(1+(2 if l==0 else 1)):
                sweep=scale*rng.uniform(.094,.321)
                r0=rng.uniform(.3,2.89)
                slope=rng.uniform(1.4,4.9)
                if i==4: r0*=.6
                width=scale*rng.uniform(.092,.293)
                prev=None
                for k in range(33):
                    q=k/32
                    u=th+sweep*(q-.5)
                    r=mid+scale*(r0+slope*q*q+.047*sin(16*q))
                    coords=[]
                    for t in (-1.,-.46,0.,.46,1.):
                        x,y,_=polar(r+t*width,u,0.)
                        coords.append((x,y,skin_z(i,y)+.046))
                        intensity=.336 if j==0 else .206
                        coverage.append(intensity*(1-t*t)*sin(pi*q)**.55*(.9+.19*sin(27*q+l)))
                    row=p.loop(coords)
                    if prev is not None: p.bridge(row,prev,dark if j!=1 else dust,closed=False)
                    prev=row
        lay(a,'Seat scores',i,p,coverage)


def witness(a,m):
    """Two traces of fitting. A light stroke from a scriber and the
    grease-pencil continuation on the lacquer, worn by the leather heel."""
    pencil=film('Pencil','4D423C',.505,.2)
    for i,angle,lean in ((0,-1.903,.04),(3,-.028,-.096)):
        p=Part()
        cuts=((0.,.84),(.48,.23)) if i==0 else ((0.,.73),)
        for delta,depth in cuts:
            prev=None
            for k in range(25):
                t=k/24.
                r=54.58+3.23*t if not delta else 55.81+1.9*t
                th=angle+(t*lean+.028*sin(9*t)+delta)/r
                width=.162*depth*(.26+.74*sin(t*pi)**.62)*(.76+.24*cos(17*t))
                pts=[polar(r,th+u*width/r,1.811+z*depth)
                     for u,z in ((-1.,0.),(-.58,.036),(-.33,.001),(.49,.005),(1.,.031))]
                row=p.loop(pts)
                if prev is not None:
                    for j,mat in enumerate(('nickel','groove','seat','dull')):
                        if i==3 and j in (0,3): mat='dull'
                        elif j==0 and 5<=k<=17: mat='old'
                        p.face((prev[j],row[j],row[j+1],prev[j+1]),m[mat])
                prev=row
        a.add('Witness cut',i,p).visible_shadow=False
        p=Part()
        weight=[]
        prev=None
        for k in range(39):
            t=k/38.
            r=59.04+(2.85 if not i else 4.35)*t
            th=angle+(lean*(1.+t)+.048*cos(6.6*t)+.27*t*t)/r
            width=.286+.053*cos(17*t)-.085*t
            pts=[]
            for u in (-1.,-.53,-.19,.26,.43,.67,1.):
                x,y,_=polar(r,th+u*width/r,0.)
                pts.append((x,y,skin_z(i,y)+.035))
                weight.append(.369*(1.-u*u)*sin(t*pi)**.71*(.81+.19*cos(t*32+u*.4)))
            row=p.loop(pts)
            if prev is not None: p.bridge(prev,row,pencil,closed=False)
            prev=row
        lay(a,'Pencil',i,p,weight)


def scuffs(a,m):
    rng=random.Random(SEED+793)
    for i,j,direction in SCUFFS:
        u,v=HOLES[i][j]
        p=Part()
        for hand,count in ((1,12),(-1,7)):
            for k in range(count):
                th=rng.gauss(direction,.21)
                start=rng.uniform(1.78,1.945)
                length=rng.uniform(.128,.96)*(1 if k<4 else .48)
                skew=rng.gauss(.0,.38)
                w=rng.uniform(.028,.092)
                prev=None
                start_index=len(p.verts)
                for step in range(7):
                    s=step/6
                    x=u+hand*(cos(th)*start+cos(th+skew)*s*length)
                    y=v+hand*(sin(th)*start+sin(th+skew)*s*length)
                    if not 54.298<hypot(x,y)<57.897: break
                    width=w*(.22+.8*sin(pi*s)**.69)*rng.uniform(.6,1.24)
                    b=th+skew
                    row=p.loop([(x+hand*d*width*sin(b),y-hand*d*width*cos(b),h)
                               for d,h in ((-1.,1.81),(-.25,1.824),(.32,1.81),(1.,1.806))])
                    if prev is not None:
                        for l,mtype in enumerate(('groove','seat','burr' if k%4==0 else 'lathe')):
                            p.face((prev[l],prev[l+1],row[l+1],row[l]),m[mtype])
                    prev=row
                if len(p.verts)-start_index==4:
                    del p.verts[start_index:]
        if p.faces: a.add('Driver nicks',i,p).visible_shadow=False


def build():
    a=Assembly()
    m=finishes()
    bottom=back_face()
    for i in range(len(base.PANES)):
        optics(a,i,m)
        window(a,i,bottom)
        gasket(a,i,m)
        stock=collar_metals(i,m)
        retainer(a,i,stock)
        bedding(a,i,m)
        if i!=4: screws(a,i,stock)
    seating_marks(a)
    witness(a,m)
    scuffs(a,m)
    tamp(a)
    feed(a,m)
    skid(a,m)
    rubs(a)
    smudges(a)
    crescent(a)
    grit(a)
    lint(a)
    a.install()
