"""Scene C • flight article AS-506. Refine the shared hardware in its own frame.
All Zs measured from F-1 exit. No live dependencies after save.
"""
import math
from math import pi,tau,sin,cos,sqrt,atan2,radians
import random
import bpy
import bmesh
import numpy as np
import base as b
import shared as s

R=b.DIAM/2
Z0,SKIRT,FUEL,INTERTANK,LOX,FORWARD=b.STATIONS[:6]
N_BARREL=192                      # from shared.saturn.skin()
PITCH=tau/N_BARREL
PAINT_T=.00115    # Preserve the facing order through 2.7 km of air.
SEED=690716
SKIRT_FLUTES,INTER_FLUTES,N_TAPER_FLUTES=224,216,160
SECONDARY='ACD'                   # B is a separate package.
VENT_AZIMUTHS=(-25,155)
RELEASE_START=(1.65,3.41,4.47,6.58,7.77,9.22)
N_PLATES,N_DRAINS,N_STRAPS,N_FIX=24,18,6,80
N_SOCKET,N_GASKET,N_VENT=7,5,2
N_PEEL,N_BARE=6,12
N_DARK,N_MEND,N_WIPE,N_WET,N_FINGERS,N_ALT=9,3,4,3,2,7
Q=pi/2

def _xyz(a,r,z):
    return r*cos(a),r*sin(a),z

def _chord(x,z,lift=0.):
    """Same 192 flats as the pressure vessel, x is unrolled length from station."""
    q=x/(R*PITCH)
    j=math.floor(q)
    t=(j+.5)*PITCH
    r=(R+lift)*cos(.5*PITCH)/cos(x/R-t)
    return r*cos(x/R),r*sin(x/R),z

def _welds(parent):
    """The standing welds under the stencils have a slight convex crown."""
    result=[]
    for o in parent.children:
        if not o.name.startswith('SV.Strake'):continue
        me=o.data
        lo,hi=me.vertices[0].co.z,me.vertices[-1].co.z
        if hi-lo>.03 or (parent==b.datum() and lo>INTERTANK): continue
        z=(hi+lo)/2
        span=(hi-lo)/2
        for v in me.vertices:
            x,y,h=v.co
            rad=R+(.0022 if abs(z-h)<.7*span else -.0003)
            sc=rad/math.hypot(x,y)
            v.co.x*=sc
            v.co.y*=sc
        me.update()
        result.append((z,span))
    return result

def _patch():
    # The four placards share one mesh. Keep the datum of the shared marking.
    o=b.obj('SV.Station pad')
    me=o.data
    orig=o.location.xy.length
    a=[-.48]+[i*PITCH*R for i in range(-2,3)]+[.48]
    verts=[]
    for z in (-.47,.47):
        for u in a:
            x,y,_=_chord(u,z,PAINT_T)
            verts.append((x-orig,y,z))
    n=len(a)
    me.clear_geometry()
    me.from_pydata(verts,[],[(i,i+1,i+1+n,i+n) for i in range(n-1)])
    me.update()
    for f in me.polygons: f.use_smooth=True
    me.normals_split_custom_set_from_vertices([(cos(u/R),sin(u/R),0) for u in a]*2)
    for item in b.datum().children:
        if item.data==me:item.visible_shadow=False

def _paint_edge(bm,sx,seed):
    """Under a stencil the outermost millimetres get less ink. Extend the
    original contour by a single tapered row, including counters. The value
    on the outer edge mixes substrate colour into the coat without alpha."""
    layer=bm.verts.layers.float.new('STACK_feather')
    rng=random.Random(SEED+seed)
    border=[];adj={}
    bm.normal_update()
    for e in bm.edges:
        if not e.is_boundary:continue
        loop=e.link_loops[0]
        a,b0=loop.vert,loop.link_loop_next.vert
        x=(b0.co.x-a.co.x)*sx
        y=b0.co.y-a.co.y
        span=math.hypot(x,y)
        if span<1.e-8:continue
        direction=1 if loop.face.normal.z>=0. else -1
        out=(direction*y/span,-direction*x/span)
        for v in (a,b0):adj.setdefault(v,[]).append(out)
        border.append((a,b0))
    rim={}
    for v,pair in adj.items():
        u,w=map(sum,zip(*pair))
        proj=max(.72,pair[0][0]*u+pair[0][1]*w)
        width=rng.uniform(.00135,.0041)/proj
        p=v.co
        outer=bm.verts.new((p.x+u*width/sx,p.y+w*width,p.z))
        outer[layer]=rng.uniform(.73,.97)
        rim[v]=outer
    for a,b0 in border:
        bm.faces.new((a,rim[a],rim[b0],b0))

def _bend(o,welds,roman):
    """Shear all faces at the stations of the original pressure shell and the
    two shoulders of each weld. The paint goes over both, even at grazing angles."""
    me=o.data
    sx=o.scale.x
    z=o.location.z
    rad=o.location.xy.length
    bm=bmesh.new()
    bm.from_mesh(me)
    if not roman:
        for v in bm.verts:
            v.co.y*=.964 if o.parent==b.datum() else .913
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000005)
    bmesh.ops.dissolve_limit(bm,angle_limit=.0001,verts=list(bm.verts),edges=list(bm.edges))
    coords=[v.co for v in bm.verts]
    l,r=min(v.x for v in coords),max(v.x for v in coords)
    lo,hi=min(v.y for v in coords),max(v.y for v in coords)
    step=R*PITCH/sx
    def cut(x,y,ax):
        bmesh.ops.bisect_plane(bm,geom=list(bm.edges)+list(bm.faces),
                              plane_co=(x,y,0),plane_no=ax,dist=.000001)
    for j in range(math.floor(l/step)+1,math.ceil(r/step)):
        cut(j*step,0.,(1,0,0))
    joint=[(h-z,width) for h,width in welds if lo-.02<h-z<hi+.02]
    for h,w in joint:
        for k in (-1,-.87,-.46,.46,.87,1):
            if lo < h+w*k < hi: cut(0,h+w*k,(0,1,0))
    # At a horizontal serif a bisect can leave two coincident points.
    # Weld them in stencil space before bending across the tank chords.
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
    if not roman and o.parent==b.datum():
        _paint_edge(bm,sx,round(203*o.rotation_euler.z+50*z))
    normals=[]
    bm.verts.index_update()
    for v in bm.verts:
        u=v.co.x*sx
        v0=v.co.y
        slope=0.
        lift=(2 if roman else 1)*PAINT_T
        for h,w in joint:
            fac=min(1.,max(0.,(w-abs(h-v0))/(w*.54)))
            lift+=fac*.0022
            # Roll the specular highlight over the weld crown.
            t=(v0-h)/w
            if abs(t)<1.:
                slope=min(.31*abs(t),max(0.,(1.-abs(t))*2.2))
                slope=math.copysign(slope,t)
        x,y,_=_chord(u,z,lift)
        v.co=(y/sx,v0,x-rad)
        normals.append((sx*sin(u/R),slope,cos(u/R)))
    for f in bm.faces:f.smooth=True
    bm.to_mesh(me)
    bm.free()
    me.update()
    me.normals_split_custom_set_from_vertices(normals)
    o.visible_shadow=False

def markings():
    """Use only the shared type outlines, columns, stations and ink."""
    parents=(b.datum(),b.datum('SII'))
    seams={p:_welds(p) for p in parents}
    _patch()
    letters=[o for p in parents for o in p.children if o.type=='FONT'
             and o.name.startswith(('SV.Ink','SV.Station'))]
    letters.extend(o for f in SECONDARY for o in b.fin(f).children
                   if o.type=='FONT' and o.name.startswith('SV.Letter'))
    # Single scoped conversion. Preserve each object,
    # action, parent and transform so all the original lookups continue to work.
    ctx=bpy.context
    old=ctx.view_layer.objects.active
    sel=list(ctx.selected_objects)
    for o in sel:o.select_set(False)
    for o in letters:
        o.data.resolution_u=25 if o.parent==parents[0] else 7
        if o.name.startswith('SV.Ink'):
            # Brush width of the masked legend, matched to L10 and L23. The
            # artwork, position, spacing and outer letter heights stay the same.
            o.data.offset=.026 if o.parent==parents[0] else .032
        o.select_set(True)
    try:
        ctx.view_layer.objects.active=letters[0]
        with ctx.temp_override(selected_objects=letters,selected_editable_objects=letters):
            bpy.ops.object.convert(target='MESH')
    finally:
        for o in letters:o.select_set(False)
        for o in sel:o.select_set(True)
        ctx.view_layer.objects.active=old
    for o in letters:
        o.data.name="STACK_"+o.data.name
        if o.parent in seams:_bend(o,seams[o.parent],o.name.startswith('SV.Station'))
        else:_blade_glyph(o)
    for o in parents[0].children:
        if o.name.startswith('SV.Flag'):
            o.visible_shadow=False

def palette(k):
    """Finishes in the launch palette. Fasteners mix aged plating with paint overspray."""
    return {
        'cap': k.mat('Cadmium','BAB8A9',.7,.36,noise=30,bump=.00026),
        'dull':k.mat('Dull finishes','807D71',.58,.54,noise=27,bump=.00065),
        'high':k.mat('Shaved metal','D6D5C9',.86,.26,noise=17,bump=.00021),
        'seal':k.mat('Seam and rubber','272629',.08,.62,noise=62,bump=.00039),
        'felt':k.mat('Seal with compression set','615345',.21,.54,noise=38,bump=.00063),
        'bore':k.mat('Socket interior','111216',.15,.66,noise=12),
        'plastic':k.mat('Bakelite','302620',.05,.43,noise=39,bump=.0001),
        'wire':k.mat('Nickel pins','C39F62',.8,.31,noise=11),
        'burnt':k.mat('Heat tint','645B50',.75,.39,noise=19,bump=.0004),
        'white':k.mat('Painted fastener','D8D6CC',.2,.43,noise=19,bump=.00018),
        'black':k.mat('Phosphated screws','353637',.43,.4,noise=26,bump=.00015),
        'light':k.mat('Replacement porcelain','E7E2D3',.1,.37,noise=6,bump=.00038),
        'dark':k.mat('Carbon repair','1D1F22',.13,.47,noise=9,bump=.00047),
        'bright':k.mat('Thick overspray','F0EEE2',.09,.45,noise=15,bump=.0003),
    }

def _place(a,x,y,z):
    return (x*cos(a)-y*sin(a),y*cos(a)+x*sin(a),z)

class Fittings:
    """Batch small fixed parts. +X points out of the vehicle at bearing a.
    U measured along the tangent, positive anticlockwise. All measurements in m."""
    def __init__(self,k,mt,parent,label):
        self.k=k
        self.mt=mt
        self.parent=parent
        self.label=label
        self.v=[]; self.f=[]; self.mi=[]
        self.indices={}
        self.smooth=[]

    def face(self,indices,mat,smooth=False):
        self.f.append(indices)
        self.mi.append(self.indices.setdefault(mat,len(self.indices)))
        self.smooth.append(smooth)

    def end(self):
        if not self.v: return
        o=self.k.mesh(self.label,self.v,self.f,None,self.parent)
        for key in self.indices:o.data.materials.append(self.mt[key])
        o.data.polygons.foreach_set('material_index',self.mi)
        o.data.polygons.foreach_set('use_smooth',self.smooth)
        o.data.update()
        return o

    def join(self,first,n,mat,smooth=False):
        for i in range(n):
            j=first+i
            q=first+(i+1)%n
            self.face((j,q,q+n,j+n),mat,smooth)

    def spun(self,a,u,z,steps,n=16,phase=0,cap=None):
        """Outer wall to polished lip to dark recess. Each step gives axial
        station, radius and the finish up to that ring. Front cap if specified."""
        for i,(x,r,m) in enumerate(steps):
            b0=len(self.v)
            self.v.extend(_place(a,x,u+r*cos(j*tau/n+phase),z+r*sin(j*tau/n+phase)) for j in range(n))
            if i:self.join(b0-n,n,m,n>8 and x!=steps[i-1][0] and r==steps[i-1][1])
        if cap:self.face(tuple(range(b0,b0+n)),cap)

    def panel(self,a,u,z,x0,x1,w,h,m,corner=.012,bevel=.002,curve=False,side=None):
        """Stamped plate, clipped corners and a die radius at the front."""
        edge=min(corner,.44*w,.44*h)
        bvl=min(bevel,(x1-x0)*.8,.7*edge)
        for i,(x,d) in enumerate(((x0,0),(x1-bvl,0),(x1,bvl))):
            if i==2 and bvl==0:break
            j=len(self.v)
            hw,hh=w*.5-d,h*.5-d
            q=edge-d
            profile=((-hw+q,-hh),(hw-q,-hh),(hw,-hh+q),(hw,hh-q),
                     (hw-q,hh),(-hw+q,hh),(-hw,hh-q),(-hw,-hh+q))
            if curve:self.v.extend(_xyz(a+(u+y)/x,x,z+t) for y,t in profile)
            else:self.v.extend(_place(a,x,u+y,z+t) for y,t in profile)
            if i:self.join(j-8,8,side if side and i==1 else m)
            else:self.face(tuple(reversed(range(j,j+8))),side or m)
        self.face(tuple(range(j,j+8)),m)

    def stud(self,a,u,z,x,r,m='cap',n=8,phase=0,depth=.003,slot=False):
        """Shallow press head. The buried stem is omitted."""
        self.spun(a,u,z,((x-.002,r,None),(x+depth*.53,r,'dull'),
                         (x+depth,r*.8,m)),n,phase,m)
        if slot:
            j=len(self.v)
            for du,dv in ((-.52,-.105),(.52,-.105),(.52,.105),(-.52,.105)):
                self.v.append(_place(a,x+depth+.00024,u+r*(du*cos(phase)-dv*sin(phase)),
                                   z+r*(dv*cos(phase)+du*sin(phase))))
            self.face((j,j+1,j+2,j+3),'seal')

    def lug(self,a,u,z,x,w,h,d,m):
        """Pressed square housing for a small radial drain."""
        self.panel(a,u,z,x,x+d,w,h,m,.21*min(w,h),.003)
        self.panel(a,u,z-.15*h,x+d-.002,x+d+.001,w*.74,h*.28,'bore',.003,.0005)

def _ink(a):
    return 'dark' if int(a%(2*pi)*4/pi)%2==0 else 'light'

def connectors(batch,a,u,z,x,ang):
    """Keyed electrical plug, oxidised socket liner and seven plated contacts."""
    batch.panel(a,u,z,x-.002,x+.009,.146,.146,'dull',.026,.002)
    batch.spun(a,u,z,((x+.007,.061,None),(x+.021,.061,'cap'),(x+.025,.057,'high'),
                     (x+.025,.046,'cap'),(x+.011,.046,'black')),20,cap='plastic')
    for j in range(7):
        p=ang+j*pi/3
        radius=.026 if j<6 else 0.
        batch.spun(a,u+radius*cos(p),z+radius*sin(p),
                   ((x+.010,.0048,None),(x+.021,.0048,'wire')),6,ang,'high')
    batch.panel(a,u,z+.048,x+.012,x+.026,.013,.015,'cap',.002,.001)
    for d in (-1,1):
        batch.stud(a,u+d*.056,z-.055*d,x+.009,.006,'high',6,ang)

def tail_plates(k,mt):
    """Three service masts have gone. Spring faces and contact sockets remain."""
    batch=Fittings(k,mt,b.datum(),'Mast disconnects')
    rng=random.Random(SEED+2)
    plugs=0
    for index,deg in enumerate(b.TAIL_AZ):
        a=radians(deg)
        for j,d in enumerate((-.04,.04)):
            # The stub on the shared plate points off-radial to match the umbilical.
            t=a+d
            seal='felt' if 2*index+j<N_GASKET else 'seal'
            batch.spun(t,0,6.3,((5.153,.158,None),(5.172,.165,'burnt'),
                             (5.179,.158,'cap'),(5.179,.139,'high'),(5.177,.137,seal),
                             (5.177,.128,seal),(5.169,.124,'black'),
                             (5.164,.124,'seal')),32,cap='bore')
            if j==0:
                batch.spun(t,0,6.3,((5.163,.113,None),(5.166,.108,'dull'),
                               (5.171,.05,'burnt'),(5.176,.036,'cap')),24,cap='dull')
                batch.panel(t,0.,6.3,5.168,5.183,.203,.033,'cap',.008,.002)
            else:
                for l in range(7):
                    du=(l-3)*.03
                    batch.panel(t,du,6.3,5.162,5.168,.005,2*sqrt(.115**2-du*du),'dull',.002,.001)
            for l in range(8):
                turn=(l+.5)*pi/4
                batch.stud(t,.149*cos(turn),6.30+.149*sin(turn),5.179,.009,
                          rng.choice(('high','dull','cap')),6,rng.random(),.007)
        for u in (-.413,.413):
            for i in range(6):
                batch.stud(a,u,6.30+(i-2.5)*.17,5.1315,.0125,'cap',6,rng.random(),.007,True)
        for u in (-.286,.275):
            batch.panel(a,u,6.65,5.126,5.161,.178,.059,'black',.01,.004)
            for d in (-1,1):
                batch.stud(a,u+d*.062,6.65,5.161,.009,'cap',6,rng.uniform(0,3),.006)
        for u in ((-.15,.15) if index!=1 else (-.21,0.,.21)):
            connectors(batch,a,u,6.007,5.1315,rng.random())
            plugs+=1
        batch.lug(a,0.,6.576,5.13,.095,.063,.02,'dull')
    assert plugs==N_SOCKET
    batch.end()

def forward_ports(k,mt):
    # The oblique silhouette is seen just before the roof pass.
    for stage,ids in (('SII',(4,5)),('SIVB',(6,7)),(None,(8,))):
        p=b.datum(stage) if stage else b.STACK
        batch=Fittings(k,mt,p,'Umbilical receiver')
        for i in ids:
            _,y,z=s.SV_PORTS[i]
            for j,x in enumerate((-.31,0,.31)):
                batch.spun(Q,x,z,((y,.094,None),(y+.008,.092,'dull'),
                           (y+.008,.076,'cap'),(y+.002,.073,'black')),
                           16,cap='dull' if i%2==j else 'seal')
            for w in (-.367,.367):
                batch.panel(Q,w,z+.29,y-.14,y-.012,.19,.055,'dull')
        batch.end()
    batch=Fittings(k,mt,b.datum(),'Vent grilles and purge ports')
    for a in map(radians,VENT_AZIMUTHS[:N_VENT]):
        batch.spun(a,0.,39.62,((5.24,.175,None),(5.31,.177,'light'),
                               (5.324,.168,'white'),(5.324,.147,'dull'),
                               (5.319,.144,'black')),20)
        for j in range(-3,4):
            batch.panel(a,0,39.62+j*.036,5.32,5.33,2*sqrt(.144**2-(j*.036)**2),.008,'dull',.003,.001)
    for z in (24.,41.1):
        for u in (-.31,0,.31):
            batch.spun(Q,u,z,((5.164,.111,None),(5.178,.11,'cap'),(5.178,.087,'dull'),
                             (5.17,.082,'seal')),16,cap='black')
    batch.end()

class Surface:
    """Small node writer using metres in a named frame. Values move with the paint."""
    def __init__(self,material,frame):
        self.mat=material
        net=material.node_tree
        self.nodes=net.nodes
        self.link=net.links.new
        self.p=self.nodes.get('Principled BSDF')
        self.xy={}
        self.p.location=(540,300)
        self.nodes.get('Material Output').location=(880,300)
        node=self.nodes.new('ShaderNodeTexCoord')
        node.object=frame
        node.location=(-2400,340)
        self.xyz=node.outputs['Object']

    def put(self,inp,x):
        if isinstance(x,bpy.types.NodeSocket):
            self.link(x,inp)
        else:inp.default_value=x

    def make(self,kind,level,title='',h=215):
        m=self.nodes.new('ShaderNode'+kind)
        m.location=(-2150+level*230,self.xy.get(level,600))
        self.xy[level]=m.location.y-h
        if title:m.label=title
        return m

    def math(self,what,x,y=0.,l=3,z=None,title=''):
        m=self.make('Math',l,title)
        m.operation=what
        self.put(m.inputs[0],x)
        self.put(m.inputs[1],y)
        if z is not None:self.put(m.inputs[2],z)
        return m.outputs[0]

    def scale(self,vec,amount,l=0):
        m=self.make('VectorMath',l)
        m.operation='MULTIPLY'
        self.put(m.inputs[0],vec)
        self.put(m.inputs[1],amount)
        return m.outputs[0]

    def noise(self,vec,scale,detail,rough,l=1,name=''):
        m=self.make('TexNoise',l,name,h=505)
        for key,val in [('Vector',vec),('Scale',scale),('Detail',detail),('Roughness',rough)]:
            self.put(m.inputs[key],val)
        return m.outputs[0]

    def remap(self,v,x,y,u,t,l=5,name='',clamped=True):
        m=self.make('MapRange',l,name,h=325)
        m.clamp=clamped
        for i,val in enumerate((v,x,y,u,t)):self.put(m.inputs[i],val)
        return m.outputs[0]

    def bump(self,v,d,amt,l=8,normal=None,name=''):
        m=self.make('Bump',l,name,h=245)
        self.put(m.inputs['Height'],v)
        self.put(m.inputs['Strength'],amt)
        self.put(m.inputs['Distance'],d)
        if normal is not None:self.put(m.inputs['Normal'],normal)
        return m.outputs[0]

    def pigment(self,v,col1,col2,l=9):
        m=self.make('MixRGB',l)
        m.blend_type='MIX'
        for i,x in enumerate((v,col1,col2)):self.put(m.inputs[i],x)
        self.put(self.p.inputs['Base Color'],m.outputs[0])

    def z(self):
        m=self.make('SeparateXYZ',0)
        self.put(m.inputs[0],self.xyz)
        return m.outputs['Z']

def spray_enamel(k,kind,hex6,rough,metal):
    """Fine stipple, broad changes in spray passes and water marks drawn by gravity.
    Texture coordinates are shared by the flags' substrate, stencil, straps and skin."""
    m=k.mat(kind,hex6,metal,rough)
    sh=Surface(m,b.datum())
    p=sh.p
    dark=hex6==s.CARBON
    ink=hex6==s.LEGEND
    broad=sh.noise(sh.scale(sh.xyz,(1.45,1.45,.92)),1.14,4,.53,name='Uneven primer')
    spray=sh.noise(sh.scale(sh.xyz,(1.,1.,.34)),7.3,4,.57,name='Spray passes')
    drips=sh.noise(sh.scale(sh.xyz,(1.,1.,.062)),31,3,.59,name='Runs')
    peel=sh.noise(sh.xyz,114,2.8,.57,name='Stipple')
    # The barrel is cleaned before rollout. Rain and wash water collect just under
    # the two flanges and trail a short distance down the roll pattern.
    z=sh.z()
    d1=sh.math('SUBTRACT',FUEL,z,1)
    d2=sh.math('SUBTRACT',INTERTANK,z,1)
    d=sh.math('MINIMUM',sh.math('ABSOLUTE',d1,l=2),sh.math('ABSOLUTE',d2,l=2),3)
    run=sh.remap(drips,.34,.77,.041,.91,2,'Run lengths')
    edge=sh.remap(d,.018,run,1.,0.,4,'Contact band')
    grey=sh.math('MULTIPLY',edge,sh.remap(spray,.26,.68,.51,.012,3),5)
    if hex6 in (s.PORCELAIN,s.CARBON):
        # Portion exposed to grease or a swipe of a glove. Keep the middle of
        # the RP-1 tank free of scuffing and of the cold marks.
        touches=traces(sh,WIPE[:N_WIPE]+SMUDGE[:N_FINGERS],spray,peel,'Handling')
        dew=traces(sh,WET[:N_WET],drips,spray,'Chill')
        grey=sh.math('MULTIPLY_ADD',touches,.49,7,grey)
        grey=sh.math('MULTIPLY_ADD',dew,.73,8,grey)
    # Long, shallow passes at about a hand span, edge lapping edge. A little
    # gloss remains in the valleys between them even on apparently flat paint.
    lap=sh.noise(sh.scale(sh.xyz,(1.,1.,.116)),3.9,3.2,.51,name='Lapped finish')
    blend=sh.math('MULTIPLY_ADD',broad,.61,3,sh.math('MULTIPLY',spray,.39,2))
    passes=sh.math('MULTIPLY_ADD',blend,.60,3,sh.math('MULTIPLY',lap,.40,2))
    body=sh.math('ADD',sh.math('MULTIPLY',passes,.84,4),sh.math('MULTIPLY',peel,.16,3),5)
    pigment=sh.math('SUBTRACT',body,grey,6)
    c=s._rgba(hex6)
    lo=.47 if dark else .65 if ink else .80
    hi=1.66 if dark else 1.22 if ink else 1.125
    mix=sh.remap(pigment,.17,.787,0.,1.,7,'Feathered enamel')
    sh.pigment(mix,tuple(v*lo for v in c[:3])+(1.,),tuple(v*hi for v in c[:3])+(1.,))
    if ink:
        edge=sh.make('Attribute',5,'Mask edge',h=265)
        edge.attribute_name='STACK_feather'
        factor=sh.math('MULTIPLY',edge.outputs['Fac'],sh.remap(peel,.26,.68,.65,1.,6),8)
        paint=p.inputs['Base Color'].links[0].from_socket
        sh.pigment(factor,paint,s._rgba(s.PORCELAIN),10)
    r0=sh.remap(body,.27,.72,rough-.175,rough+.195,6,'Cured satin')
    wet=sh.math('MULTIPLY',grey,.37,7)
    sh.put(p.inputs['Roughness'],sh.math('MAXIMUM',.184,sh.math('SUBTRACT',r0,wet,8),9))
    sh.put(p.inputs['Coat Weight'],.156 if dark else .101)
    sh.put(p.inputs['Coat Roughness'],sh.remap(passes,.30,.70,.24,.48,8))
    # A few tenths of a millimetre of waviness on the large formed surfaces.
    n=sh.bump(broad,.009,.64,7,name='Hull')
    n=sh.bump(spray,.0022,.58,8,n,'Primer')
    sh.put(p.inputs['Coat Normal'],n)
    sh.put(p.inputs['Normal'],sh.bump(peel,.00028,.60,9,n,'Top coat'))
    return m

def tank_paint(k,mt):
    white=spray_enamel(k,'Barrel porcelain',s.PORCELAIN,.391,.08)
    black=spray_enamel(k,'Black roll lacquer',s.CARBON,.463,.05)
    red=spray_enamel(k,'Masked vermilion',s.LEGEND,.41,.07)
    ivory=spray_enamel(k,'Station white','EEEDE2',.42,.075)
    mapping={'SV.Enamel':white,'SV.Roll':black,'SV.Legend':red}
    targets=('SV.Ink','SV.Station','SV.RP-1','SV.Thrust skirt','SV.Strake',
             'SV.Intertank','SV.Oxygen','SV.Forward skirt','SV.Tank','SV.Hydrogen',
             'SV.Flange','SV.Aft skirt','SV.Split skirt','SV.Instrument unit',
             'SV.Crossbelt','SV.Roll band','SV.Taper','SV.Collar')
    # Replace only these slots on the manufactured section. A bell can use
    # exactly the same stock finish and needs to be left to its own department.
    for stage in ('SIC','Ring','SII','SIVB'):
        for o in b.datum(stage).children:
            if o.type!='MESH' or not o.name.startswith(targets):continue
            for slot in o.material_slots:
                if slot.material and slot.material.name in mapping:
                    slot.material=ivory if o.name.startswith('SV.Station pad') else mapping[slot.material.name]
    mt.update(porcelain=white,carbon=black,stamp=ivory)

def station_edges(k,mt):
    """A hairline of overspray trapped at the edge of each white mask."""
    batch=Fittings(k,mt,b.datum(),'Station masking')
    grey=k.mat('Thin primer','494A48',.17,.53,noise=11,bump=.0002)
    mt['tape']=grey
    rng=random.Random(SEED+3)
    for i in range(4):
        z0=12.61
        w0=.48
        for sign in (-1,1):
            j=len(batch.v)
            for t in range(65):
                y=-w0+t*w0/32.
                w=rng.uniform(.0094,.0127)
                batch.v.extend(_chord(i*Q*R+y,z0+sign*(.47-u),.0018) for u in (0,w))
                if t:batch.face((j,j+2,j+3,j+1) if sign<0 else (j+1,j+3,j+2,j),'tape',True)
                if t:j+=2
            j=len(batch.v)
            for t in range(33):
                w=rng.uniform(.0098,.0111)
                z=z0-.465+t*.93/32.
                batch.v.extend(_chord(i*Q*R+sign*(w0-u),z,.0018) for u in (0,w))
                if t:batch.face((j,j+2,j+3,j+1) if sign>0 else (j+1,j+3,j+2,j),'tape',True)
                if t:j+=2
    batch.end().visible_shadow=False

# Indices are actual flute numbers round the cylindrical skirt. A long comb of
# tees attached at the flange has tabs at the splices and doubler plates at hard
# points. Keep the fields between those groups clear.
DOUBLERS=(
    # left foot / right foot / upper edge of the forward-facing split
    (41,6.94),(51,6.94),(60,6.94),(61,6.94),(103,6.94),(99,6.94),
    (45,10.16),(54,10.16),(55,10.16),(62,10.16),(113,10.16),(143,10.16),
    (13,11.73),(44,11.73),(47,11.73),(57,11.73),(63,11.73),(97,11.73),
    (50,5.70),(60,5.70),(95,5.70),(124,5.70),(173,5.70),(208,5.70))
STRAPS=((14,18.76),(45,18.76),(54,18.76),(65,18.76),(19,25.32),(199,25.32))
DRAIN_HOLES=((14.,18.70),(64.8,18.70),(66.4,18.70),(85.1,18.70),(106.,18.70),
        (155.,18.70),(173.,18.70),(194.,18.70),(226.,18.70),(247.,18.70),
        (312.,18.70),(335.,18.70),(2.,25.32),(88.,25.32),(159.,25.32),
        (205.,25.32),(261.,25.32),(330.,25.32))
FLUTE_PUNCH=((42,11.50),(46,10.54),(58,11.53),(59,11.53),(52,7.22),
             (99,7.19),(100,7.19),(59,6.5),(115,7.22))

def skirt_shoes(k,mt):
    """Short, heavier cleats at each pin pocket, under the roll marks."""
    batch=Fittings(k,mt,b.datum(),'Heel cover and running pins')
    rng=random.Random(SEED+77)
    for j in range(4):
        t=j*Q
        for side in (-1,1):
            a=t+.091*side
            m=_ink(a)
            batch.panel(a,0,5.96,5.027,5.065,.128,.803,m,.037,.004)
            batch.panel(a,0,6.11,5.063,5.080,.099,.43,m,.017,.004)
            for i in range(4):
                z=5.635+.211*i
                x=5.08 if z>5.9 else 5.065
                batch.stud(a,0,z,x,.015,'cap' if i==1 else 'dull',6,rng.uniform(0,1),.007)
            # Bronze crush collar under the short projecting stud.
            batch.spun(t,.154*side,5.846,((5.345,.054,None),(5.366,.053,'dull'),
                         (5.366,.04,'burnt'),(5.371,.036,'cap')),12,cap='black')
            batch.stud(t,.154*side,5.846,5.371,.027,'high',6,rng.uniform(0,1),.016)
        batch.panel(t,0,5.996,5.354,5.366,.43,.188,'cap',.043,.003)
        batch.panel(t,0,5.996,5.366,5.369,.31,.092,'dull',.025,.002)
        for u in (-.176,.176):
            batch.stud(t,u,5.996,5.366,.013,'dull',6,rng.uniform(0,1),.006,True)
        batch.lug(t,0,6.363,5.038,.182,.138,.064,'dull')
    batch.end()

def joint_plates(k,mt):
    batch=Fittings(k,mt,b.datum(),'Skirt doublers')
    rng=random.Random(SEED+61)
    changed=set(rng.sample(range(16,70),N_ALT))
    count=0
    for j,(n,z) in enumerate(DOUBLERS[:N_PLATES]):
        a=(n+.225)*tau/SKIRT_FLUTES
        m=_ink(a)
        h=(.17,.203,.226,.235)[j//6]
        w=.104 if n not in (45,63,99,124) else .132
        x=5.066+rng.uniform(-.0013,.0013)
        batch.panel(a,0,z,5.027,x,w,h,m,.021,.003)
        if n in (45,63,99,124):
            batch.panel(a,0,z, x-.002,x+.006,.086,.083,'black' if m=='dark' else 'white',.012,.002)
        # Single lower pair on shorter anchor plates. Heads on one flange
        # have been replaced and never received the final pass of paint.
        for i in range(4 if j<8 else 3):
            u=(-.29 if i%2==0 else .29)*w if i!=2 or j<8 else 0.
            hz=z+(.33 if i<2 else -.33)*h
            mat='high' if count in changed else ('black' if m=='dark' else 'white')
            batch.stud(a,u,hz,x,.011,mat,10,rng.uniform(0,pi),.0035,True)
            count+=1
    assert count==N_FIX
    batch.end()

def drains(k,mt):
    batch=Fittings(k,mt,b.datum(),'Drain scuppers')
    for j,(deg,z) in enumerate(DRAIN_HOLES[:N_DRAINS]):
        a=round(deg*224/360)*tau/224
        r=5.075 if z<LOX-.1 else 5.078
        # Flush slotted opening under the weather lip of the rolled edge.
        w=.062 if j%3 else .050
        batch.panel(a,0,z,r-.006,r+.003,w+.028,.051,'white',.013,.002)
        batch.panel(a,0,z-.004,r+.002,r+.004,w,.019,'felt',.006,.001)
        batch.panel(a,0,z+.009,r+.002,r+.014,w+.011,.011,'light',.004,.002)
    for j,(n,z) in enumerate(FLUTE_PUNCH[:N_DARK]):
        a=(n+.225)*tau/SKIRT_FLUTES
        batch.panel(a,0,z,5.052,5.057,.022,.073 if j<4 else .094,'bore',.009,.0007)
        batch.panel(a,0,z+.024,5.055,5.062,.025,.013,_ink(a),.004,.0015)
    batch.end()

def straps(k,mt):
    batch=Fittings(k,mt,b.datum(),'Intertank end straps')
    rng=random.Random(SEED+33)
    for n,z in STRAPS[:N_STRAPS]:
        a=(n+.225)*tau/INTER_FLUTES
        front=5.087+rng.uniform(-.001,.002)
        sgn=1 if z<20 else -1
        shade='light' if n not in (45,199) else 'white'
        # Step from flange back to the flute, two small offsets with an open channel.
        seat=z+.171*sgn
        batch.panel(a,0,seat,5.018,5.056,.118,.215,shade,.016,.003)
        batch.panel(a,0,z+.058*sgn,5.053,front,.115,.245,shade,.021,.004)
        for j in range(2):
            for u in (-.033,.033):
                batch.stud(a,u,z+sgn*(.138 if j else -.014),front,.012,
                       'dull' if j else 'white',8,rng.uniform(-.4,.4),.004,True)
        batch.stud(a,0,z+.244*sgn,5.056,.014,'cap',6,rng.random(),.0075,True)
    batch.end()

def flange_studs(k,mt):
    """Original heads are a single bank, seven polygons to each stud.
    Splay, countersinks and tool marks follow the actual holes."""
    rng=random.Random(SEED+8)
    batch=Fittings(k,mt,b.datum(),'Skirt ferrules')
    for o in b.datum().children:
        if not o.name.startswith('SV.Studs'):continue
        me=o.data
        h=me.vertices[0].co.z
        for m in ('white','black','cap','dull','high'):me.materials.append(mt[m])
        yaw=pi/224
        for index in range(224):
            a=(2*index+1)*yaw
            # Allow full spanner clearance where the 216-fold intertank
            # pattern crosses a 224-hole flange. Preserve the number of heads.
            for n,seat in STRAPS:
                if abs(seat-h)>.10:continue
                centre=(n+.225)*tau/INTER_FLUTES
                if abs(a-centre)<.084/5.075:
                    a=centre+math.copysign(.084/5.075,a-centre)
            mat=1 if h>15 or _ink(a)=='light' else 2
            if rng.random()<.35:mat=rng.choice((3,4,5,4))
            j=index*12
            angle=rng.uniform(-.55,.55)
            du,dz=rng.uniform(-.0014,.0014),rng.uniform(-.0014,.0014)
            size=rng.uniform(.94,1.08)*.013
            for y in (0,1):
                for t in range(6):
                    v=me.vertices[j+6*y+t]
                    u=t*pi/3+angle
                    v.co=_place(a,5.079+(.00585 if y else -.006),
                                du+size*cos(u),h+dz+size*sin(u))
            for g in range(7):
                me.polygons[index*7+g].material_index=mat if g==6 else (0 if mat==5 else mat)
            if (h<20 and radians(53)<a<radians(188)) or 5<h<6:
                # Thin seating ring and occasional screw slot, only on the near face.
                base=5.075 if h>18 else 5.079 if h>11 else 5.075
                batch.spun(a,du,h+dz,((base-.003,size*1.46,None),
                        (base+.0013,size*1.46,'dull' if mat>2 else 'white' if mat==1 else 'black'),
                        (base+.002,size*1.21,'cap' if mat>2 else 'white' if mat==1 else 'black')),
                        8,angle,'dull')
            if mat in (4,5) and radians(48)<a<radians(200):
                j=len(batch.v)
                for dx,dy in ((-.008,-.0015),(.008,-.0015),(.008,.0015),(-.008,.0015)):
                    batch.v.append(_place(a,5.08515,du+dx*cos(angle)-dy*sin(angle),h+dz+dx*sin(angle)+dy*cos(angle)))
                batch.face((j,j+1,j+2,j+3),'seal')
        me.update()
    batch.end()

# On the LOX barrel the heavy porous plates shed first. A fine deposit persists
# against the chilled substrate. One coordinate system and the SAME field, using
# the supplied pigments, all the way around and over every national marking.
def hoarfrost(k):
    for o in b.datum().children:
        if not o.name.startswith(('SV.Oxygen','SV.Flag')):continue
        for slot in o.material_slots:
            old=slot.material
            label=old.name.split('.')[-1]
            m=k.mat('Frozen substrate '+label,s.PORCELAIN,old.metallic,.477)
            slot.material=m
            if m.get('rimed'):continue
            m['rimed']=True
            sh=Surface(m,b.datum())
            crystals=sh.noise(sh.xyz,5.22,5,.63,name='Refrozen layer')
            grit=sh.noise(sh.xyz,41,2.7,.54,name='Crust')
            mask=sh.math('MULTIPLY_ADD',crystals,.72,3,sh.math('MULTIPLY',grit,.28,2))
            deposit=sh.remap(mask,.35,.504,.008,.958,4,'Incomplete separation')
            bare=tuple(.734*v for v in old.diffuse_color[:3])+(1.,)
            veil=tuple(.81*v for v in s._rgba(s.RIME)[:3])+(1.,)
            sh.pigment(deposit,bare,veil,6)
            sh.put(sh.p.inputs['Roughness'],sh.remap(deposit,0,1,.218,.655))
            n=sh.bump(deposit,.0022,.68,6)
            sh.put(sh.p.inputs['Normal'],sh.bump(grit,.0014,.64,7,n))

def _adhesion(ice,shape):
    k=ice.vertex_groups['SV.Adhesion']
    return np.fromiter((k.weight(i) for i in range(len(ice.data.vertices))),
                       dtype=np.float32).reshape(shape)

def _waver(rng,shape,nx,ny):
    """Non-repeating correlated height field. Longitude wraps through seam."""
    rows,cols=shape
    x=np.arange(cols)*nx/cols
    y=(np.arange(rows)*ny/rows).reshape(-1,1)
    grid=rng.normal(size=(ny+1,nx))
    j=y.astype(int)
    i=x.astype(int)
    a,b=x-i,y-j
    l=(i+1)%nx
    return (1-b)*((1-a)*grid[j,i]+a*grid[j,l])+b*((1-a)*grid[j+1,i]+a*grid[j+1,l])

def _bed(ice,depth):
    # Seat each chunk at the tank skin instead of leaving an air gap visible
    # through tilted edges. A 1.5 mm overlap hides the 192-facet approximation.
    m=ice.modifiers['SV.Broken edges']
    d=np.max(depth)+.002
    g=ice.vertex_groups.new(name='STACK_contact')
    for i in range(32):
        indices=np.flatnonzero(np.floor((depth+.0015)/d*32)==i)
        if indices.size:g.add(indices.tolist(),(i+.5)/32,'REPLACE')
    m.vertex_group=g.name
    m.thickness=d
    m.thickness_vertex_group=0.

def ice_margins(k,mt):
    """Use the shared adhesion map verbatim. Pick already open islands by their
    borders only. At six of them, let a foil of loosely bound frost lift in the
    slipstream as the keyed erosion reaches it. The mask still breaks it up."""
    rng=np.random.default_rng(SEED+10)
    for stage in ('SIC','SII','SIVB'):
        primary=stage=='SIC'
        ice=b.obj('SV.'+stage+'.Ice')
        me=ice.data
        n=len(me.vertices)
        ncol=624 if primary else 320
        shape=(n//ncol,ncol)
        pts=np.empty(n*3,dtype=np.float32)
        me.vertices.foreach_get('co',pts)
        xyz=pts.reshape(-1,3)
        radial=np.hypot(xyz[:,0],xyz[:,1])
        base=R if stage!='SIVB' else s.SV_III_DIAMETER/2
        weights=_adhesion(ice,shape)
        # Break up the even specular response of the smooth parts, leaving
        # torn, angled relief mainly at weak contacts; no visible colour noise.
        weak=np.clip(1.35-2*weights,0,1)
        field=.55*_waver(rng,shape,79,47)+.26*_waver(rng,shape,170,84)
        jitter=rng.normal(0,.0019,shape)
        depth=(radial.reshape(shape)-base)
        if primary:
            thick=np.clip(.84*depth+(.008+.006*weak)*field+jitter,.015,.052)
            height=b.FROST[1]-b.FROST[0]
        else:
            thick=np.clip(.83*depth+.005*field+jitter,.009,.025)
        import region_stack_relief as relief
        relief.break_line(xyz,weights,primary,stage)
        relief.crust(k,stage,ice,thick,weak)
        _bed(ice,thick)
        xyz[:,:2]*=((base+thick.ravel())/radial)[:,None]
        me.vertices.foreach_set('co',pts)
        me.update()
        if not primary:continue
        # Exposed perimeter that is shared across every camera. Require a
        # distinct patch of genuinely missing plate within 3 vertices.
        open_at_first=weights<s.frost_loss(b.CLOCK['S1'][2])
        near=sum(np.roll(open_at_first.astype(int),shift,axis=(0,1))
                  for shift in ((-2,0),(0,2),(2,0),(0,-2),(-1,-1),(1,1),(1,-1),(-1,1)))
        rows,cols=np.indices(shape)
        candidates=(weights>.245)&(weights<.43)&(near>=3)&(rows>4)&(rows<shape[0]-5)
        cx=np.cos(cols*tau/ncol);cy=np.sin(cols*tau/ncol)
        sectors=(-73,-46,-10,16,44,68,101,121,156,-169,-145,-114)
        basis=ice.shape_key_add(name='STACK_crust')
        me.shape_keys.name='STACK_Frozen films'
        for i,deg in enumerate(sectors[:N_BARE]):
            a=radians(deg)
            target=rng.uniform(.09,.92)
            metric=(cx-cos(a))**2+(cy-sin(a))**2+(.51*(target-rows/shape[0]))**2
            y,x=np.unravel_index(np.argmin(np.where(candidates,metric,np.inf)),shape)
            dx=((cols-x+ncol//2)%ncol-ncol//2)*tau*R/ncol
            dz=(rows-y)*height/(shape[0]-1)
            d2=(dx/rng.uniform(.20,.46))**2+((dz+dx*rng.uniform(-.35,.42))/rng.uniform(.16,.34))**2
            lip=np.maximum(0.,1.-d2)**1.3*np.clip((.58-weights)/.28,.16,1.)
            amount=lip*(.014 if i>=N_PEEL else rng.uniform(.073,.13))
            if i>=N_PEEL:
                # Only six moving edges. The others are shallow ridges.
                bumps=xyz.copy()
                bumps[:,:2]+=(xyz[:,:2]/base)*amount.ravel()[:,None]
                xyz[:]=bumps
                continue
            lifted=ice.shape_key_add(name='STACK_Edge %02d'%(i+1),from_mix=False)
            coords=xyz.copy()
            coords[:,:2]+=(xyz[:,:2]/base)*amount.ravel()[:,None]
            coords[:,2]-=.19*amount.ravel()
            lifted.data.foreach_set('co',coords.ravel())
            start=RELEASE_START[i]
            for f,t in b.samples(1,2):
                lifted.value=.17+.83*s._ease((t-start)/1.72)
                lifted.keyframe_insert('value',frame=f)
        # Carry the six static ridges into every key shape.
        old=np.empty_like(pts)
        basis.data.foreach_get('co',old)
        delta=pts-old
        for block in me.shape_keys.key_blocks:
            block.data.foreach_get('co',old)
            block.data.foreach_set('co',old+delta)
        me.vertices.foreach_set('co',pts)
        me.update()
        # Blender 4.5 may put the new shape curves in a second slot of
        # the existing adhesion action. Leave shared action names untouched.
        if me.shape_keys.animation_data:
            action=me.shape_keys.animation_data.action
            if not ice.animation_data or action!=ice.animation_data.action:
                action.name='STACK_Adhesion release'

# Positions reconstructed from visible joints on a factory-clean launch article.
# Each (angle degrees, height, tangential half-width, vertical half-height).
WET=((8.4,25.234,.32,.86),(-43.7,25.201,.18,.52),(62.,39.25,.28,.36))
WIPE=((87.3,18.934,.22,.081),(103.3,10.106,.128,.19),
      (165.5,5.70,.14,.109),(81.9,6.06,.19,.117))
SMUDGE=((75.35,19.03,.24,.12),(96.75,19.59,.17,.28))
MEND=((90,16.31,.21,.019),(90,13.22,.10,.023),(90,17.85,.182,.033))

def traces(sh,spots,grain,wash,title):
    masks=[]
    for a,z,w,h in spots:
        m=sh.make('VectorMath',0,title)
        m.operation='SUBTRACT'
        sh.put(m.inputs[0],sh.xyz)
        sh.put(m.inputs[1],_xyz(radians(a),R,z))
        scaled=sh.scale(m.outputs[0],(1/w,1/w,1/h),1)
        length=sh.make('VectorMath',2)
        length.operation='LENGTH'
        sh.put(length.inputs[0],scaled)
        masks.append(length.outputs['Value'])
    dist=masks[0]
    for other in masks[1:]:
        dist=sh.math('MINIMUM',dist,other,3)
    # Residue is interrupted by the same paint texture as the underlying layer.
    a=sh.remap(grain,.27,.66,.55,1.39,4)
    rough=sh.remap(wash,.21,.76,.035,.89,4)
    return sh.math('MULTIPLY',sh.remap(dist,.10,a,1.,0.,5),rough,6)

def repairs(k,mt):
    """Narrow brush returns at breaks in the masking tape. Body coordinates."""
    batch=Fittings(k,mt,b.datum(),'Touched-in edges')
    rng=random.Random(SEED+44)
    for i,(deg,z,h,w) in enumerate(MEND[:N_MEND]):
        j=len(batch.v)
        side=(-1 if i==2 else 1)
        for x in range(35):
            t=x/34
            stamp=min(1,t*14,(1-t)*9)
            dz=z+h*(2*t-1)
            for u in (-.0012+rng.uniform(-.0005,.0007),stamp*(w+rng.uniform(-.003,.003))):
                batch.v.append(_chord(radians(deg)*R+side*u,dz,.001))
            if x:
                batch.face((j,j+1,j+3,j+2) if side>0 else (j+1,j,j+2,j+3),
                           'dark' if side>0 else 'light',True)
                j+=2
    batch.end().visible_shadow=False

# Nonhero wedge detail. Keep all geometry under the original three fin frames.
# A's +Y face reads immediately in the opening deck shot.

def _wedge_uv(u,v):
    """A ruled surface through all four factory edge datums."""
    lo,ro,rt,lt=b.FIN_PROFILE
    return tuple((L*(1-u)+R0*u)*(1-v)+(T*(1-u)+P*u)*v
                 for L,R0,P,T in zip(lo,ro,rt,lt))

def _half(x,z):
    u=(x-6.26)/3.34
    for i in range(4):
        v=(z-4.89)/(3.73-2.27*u)
        u=(x-6.26+.22*v)/(3.34+.22*v)
    return _wedge_uv(u,v)[1]

def _wedge(o,mt):
    me=o.data
    m,n=18,10
    v=[];f=[]
    for d in (-1,1):
        for j in range(n+1):
            for i in range(m+1):
                x,y,z=_wedge_uv(i/m,j/n)
                q=len(v)
                v.append((x,y*d,z))
                if i and j:
                    face=(q-m-2,q-m-1,q,q-1)
                    f.append(face if d<0 else face[::-1])
    count=len(f)
    ring=list(range(m))+list(range(m,(n+1)*(m+1)-1,m+1))
    ring+=[(m+1)*(n+1)-1-x for x in ring]
    off=(m+1)*(n+1)
    for a,c in zip(ring,ring[1:]+ring[:1]):f.append((a,a+off,c+off,c))
    me.clear_geometry()
    me.from_pydata(v,[],f)
    me.materials[0]=mt['ti']
    me.update()
    me.polygons.foreach_set('use_smooth',[True]*count+[False]*(len(f)-count))
    # Angle limit on the shared leading edge bevel keeps internal facets intact.
    for mod in o.modifiers:
        if mod.type=='BEVEL':
            mod.width=.008

def _blade_patch(o,side,mt):
    """Set shared paint on the actual ruled titanium panel, no floating placard."""
    me=bpy.data.meshes.new('STACK_Wing marking')
    n,m=10,12
    v=[]; f=[]
    for j in range(m+1):
        for i in range(n+1):
            x=(i/n-.5)*b.FIN_PANEL[0]
            z=(j/m-.5)*b.FIN_PANEL[2]
            q=len(v)
            hh=_half(o.location.x+x,o.location.z+z)
            v.append((x,side*(hh+.0014)-o.location.y,z))
            if i and j:
                face=(q-n-2,q-n-1,q,q-1)
                f.append(face if side<0 else face[::-1])
    me.from_pydata(v,[],f)
    me.materials.append(mt['light'])
    me.update()
    me.polygons.foreach_set('use_smooth',[True]*len(f))
    o.data=me
    o.visible_shadow=False

def _blade_glyph(o):
    side=1 if o.location.y>0 else -1
    me=o.data
    bm=bmesh.new()
    bm.from_mesh(me)
    for n in range(-3,4):
        bmesh.ops.bisect_plane(bm,geom=list(bm.edges)+list(bm.faces),
             plane_co=(n*.060/o.scale.x,0.,0.),plane_no=(1.,0.,0.),dist=.000003)
    for v in bm.verts:
        x=o.location.x-side*v.co.x*o.scale.x
        z=o.location.z+v.co.y
        v.co.z=_half(x,z)-abs(o.location.y)+.00265
    for f in bm.faces:f.smooth=True
    bm.to_mesh(me)
    bm.free()
    me.update()
    o.visible_shadow=False

def _seam(batch,path,side,width=.007,col='dull',lift=.0017):
    """Flattened lap pressed onto a fin, using points in XZ."""
    a0,z0=path[0]; a1,z1=path[-1]
    span=math.hypot(z1-z0,a1-a0)
    for i,(x,z) in enumerate(path):
        j=len(batch.v)
        for d in (-.5,.5):
            u=x+d*width*(z0-z1)/span
            h=z+d*width*(a1-a0)/span
            batch.v.append((u,side*(_half(u,h)+lift),h))
        if i:
            pts=(j-2,j,j+1,j-1)
            batch.face(pts if side<0 else pts[::-1],col,True)

def _joint(batch,side,x,z,lift,mat='dull',radius=.010):
    y=_half(x,z)
    batch.spun(side*Q,-side*x,z,((y+lift-.001,radius,None),(y+lift+.001,radius,mat),
               (y+lift+.0028,radius*.7,'high')),7,phase=x*4.,cap=mat)

def _blade_laps(k,mt,f,letter):
    # Fore running cap, two short field laps and interrupted runs of countersunk
    # heads along the trailing stiffener. Fewer towards the tip.
    rng=random.Random(SEED+ord(letter))
    batch=Fittings(k,mt,f,'Lap joints '+letter)
    for side in (-1,1):
        for x in (7.184,7.69,9.146):
            top=8.62-(x-6.04)*2.27/3.56-.098
            path=[(x,5.4+(top-5.4)*i/10) for i in range(11)]
            _seam(batch,path,side,.009,'dull')
            _seam(batch,[(u+.007,h) for u,h in path],side,.004,'high')
            if letter=='A' or x>9:
                for j in range(int((top-5.455)/.179)+1):
                    _joint(batch,side,x-.023,5.45+j*.179,.0,rng.choice(('dull','cap','cap')),.008)
        path=[(7.04+i*.14,8.62-(7.04+i*.14-6.04)*2.27/3.56-.082) for i in range(19)]
        _seam(batch,path,side,.014,'dull')
        _seam(batch,[(x,z+.019) for x,z in path],side,.026,'high')
        _seam(batch,[(6.929+j*.0041,5.391+j*.12) for j in range(22)],side,.014,'cap')
        for i in range(21):
            x=6.91+.129*i
            _joint(batch,side,x,5.264+rng.uniform(-.002,.002),.0015,
                    rng.choice(('cap','cap','dull','burnt')),.0115)
        for i in range(11):
            x=6.92+.245*i
            batch.stud(side*Q,-side*x,5.024,.1045,.016,'dull',6,rng.random(),.0028,True)
        for z in (5.19,5.216):
            _seam(batch,[(6.86+.135*i,z) for i in range(21)],side,.01,'burnt')
    batch.end()

def metal(k,name,colour,rough=.356,mix=.72,*,rolled=False):
    """Changed mill direction at the sheet splices, satin rather than chrome."""
    m=k.mat(name,colour,mix,rough)
    sh=Surface(m,None)
    p=sh.p
    streak=sh.noise(sh.scale(sh.xyz,(.34,1.,4.1)),18.,3,.62,name='Draw marks')
    scatter=sh.noise(sh.xyz,3.7,5,.61,name='Embossed sheet')
    strength=sh.math('MULTIPLY_ADD',streak,.42,3,sh.math('MULTIPLY',scatter,.58,2))
    sh.put(p.inputs['Roughness'],sh.remap(strength,.29,.71,rough-(.07 if rolled else .14),rough+.17,5))
    n=sh.bump(streak,.00010 if rolled else .00029,.42,6)
    sh.put(p.inputs['Normal'],sh.bump(scatter,.0014 if rolled else .0027,.38,7,n))
    colour=s._rgba(colour)[:3]
    sh.pigment(sh.remap(strength,.26,.74,0.,1.),tuple(x*.71 for x in colour)+(1.,),
                  tuple(x*1.18 for x in colour)+(1.,))
    return m

def fins(k,mt):
    mt['ti']=metal(k,'Fin titanium',s.DURAL,.372,.78,rolled=True)
    mt['aft']=metal(k,'Heat strip','685E50',.427,.69)
    for letter in SECONDARY:
        p=b.fin(letter)
        for o in p.children:
            if o.name.startswith('SV.ID patch'):
                _blade_patch(o,1 if o.location.y>0 else -1,mt)
            if o.name.startswith('SV.Fin.'):_wedge(o,mt)
            if o.name.startswith('SV.Trailing strip'):
                o.material_slots[0].link='OBJECT'
                o.material_slots[0].material=mt['aft']
        _blade_laps(k,mt,p,letter)

# Shared cowl profiles (z, radius). Lap strips are rolled onto these same ruled surfaces.
COWL_PROFILE=((4.10,2.44),(4.18,2.44),(5.52,2.124),(9.32,1.25),
              (11.77,.655),(12.,.53),(12.09,.417))

def _cowl_radius(z):
    if z>5.52 and z<=9.32:return 2.117-(z-5.5)*(.867/3.82)
    for (h,r),(hh,rr) in zip(COWL_PROFILE,COWL_PROFILE[1:]):
        if z<=hh:return r+(z-h)*(rr-r)/(hh-h)
    return .417

def _skinned(batch,a,lo,hi,w,m,offset=.0026,steps=4):
    for j in range(steps+1):
        z=lo+(hi-lo)*j/steps
        r=_cowl_radius(z)+offset
        q=len(batch.v)
        batch.v.extend(_xyz(a+d*w/r,r,z) for d in (-.5,.5))
        if j:batch.face((q-2,q-1,q+1,q),m,True)

def _cowl_pin(batch,t,z,r,m):
    """Painted-over flush button with a narrow ring of the old finish."""
    radius=_cowl_radius(z)
    for i,(dr,k) in enumerate(((-.0009,1.0),(.0031,.88))):
        j=len(batch.v)
        for q in range(7):
            da=k*r*cos(tau*q/7+t)/radius
            zz=z+k*r*sin(tau*q/7+t)
            batch.v.append(_xyz(t+da,_cowl_radius(zz)+dr,zz))
        if i:batch.join(j-7,7,'dull')
    batch.face(tuple(range(j,j+7)),m)

def _thermal_belt(batch,z,h,mat,offset=.003):
    for i in range(81):
        a=pi*(i/80-.5)
        j=len(batch.v)
        for dz in (-h*.5,h*.5):
            batch.v.append(_xyz(a,_cowl_radius(z+dz)+offset,z+dz))
        if i:batch.face((j-2,j,j+1,j-1),mat,True)

def cowl_seams(k,mt):
    """Split lower cladding with oxide tint by the nozzles. Each complete outer
    cowl carries both paint colours right up to the rolled metal termination."""
    mt['varnish']=metal(k,'Bronzed thermal ring','796D5F',.43,.64)
    mt['rim']=metal(k,'Spun edge','BDBDB6',.36,.72)
    mt['sealcoat']=k.mat('Thinned sealant','A4A191',.19,.55,noise=25,bump=.00021)
    for letter in SECONDARY:
        p=b.fin(letter)
        for o in p.children:
            if not o.name.startswith(('SV.Engine cowl','SV.Side plate')):continue
            for slot in o.material_slots:
                replacement={'SV.HeatShield':'aft','SV.Roll':'carbon',
                             'SV.Enamel':'porcelain','SV.Titanium':'rim'}.get(slot.material.name)
                if replacement:slot.material=mt[replacement]
        batch=Fittings(k,mt,p,'Shield seams '+letter)
        rng=random.Random(SEED+12*ord(letter))
        for z,h,m in ((4.206,.056,'varnish'),(4.254,.016,'burnt'),
                      (4.822,.018,'burnt'),(5.345,.026,'burnt'),(5.392,.06,'varnish')):
            _thermal_belt(batch,z,h,m)
        for sign in (-1,1):
            for j in range(6):
                a=(j+.5)*pi/12*sign
                _skinned(batch,a,4.18,5.42,.016,'burnt',.003)
                _skinned(batch,a+.0085,4.18,5.42,.019,'varnish',.004)
                for z in (4.298,4.779,5.301):
                    _cowl_pin(batch,a+.019,z,.014,rng.choice(('cap','burnt','dull')))
            # The strip nearest the skirt disappears into the curved wall.
            for i,a in enumerate((.154,.555,.995,1.36)):
                stop=9.153
                _skinned(batch,sign*a,5.525,stop,.010,'sealcoat' if sign>0 else 'black')
                _skinned(batch,sign*(a+.01),5.525,stop,.019,'white' if sign>0 else 'dark')
                for j in range(13 if letter=='A' else 7):
                    z=5.575+(stop-5.647)*j/(12 if letter=='A' else 6)
                    pigment='white' if sign>0 else 'black'
                    _cowl_pin(batch,sign*(a-.016),z,.011,rng.choice((pigment,pigment,pigment,'cap')))
            for j in range(13):
                t=(j+.5)*.12*sign
                _cowl_pin(batch,t,4.331,.014,rng.choice(('dull','burnt')))
                _cowl_pin(batch,t,5.59,.013,'white' if sign>0 else 'black')
        batch.end().location.x=s.SV_F1_RING

def retro_fairings(k,mt):
    """Blend the lower ends of the paired retro tubes into the fairing.
    The metal mouth and dark bore of each shared motor are retained."""
    for letter in SECONDARY:
        p=b.fin(letter)
        for d in (-1,1):
            shroud=mt['carbon' if d<0 else 'porcelain']
            # Nose of the cover dives into the fairing behind the leading spar.
            k.rod('Retro boot',(6.245,.32*d,7.931),(6.17,.32*d,7.394),.176,shroud,p,24,r2=.071)
            k.rod('Retro retaining ring',(6.27,.32*d,7.858),(6.256,.32*d,7.916),.182,
                  mt['black' if d<0 else 'white'],p,24)
            for z in (8.27,9.79,10.085):
                x=6.26-(z-7.86)*(.62/2.31)
                k.rod('Socket clamp',(x,.32*d,z),(x-.009,.32*d,z+.034),.18,
                      mt['dull'] if z>10 else mt['dark' if d<0 else 'white'],p,20)
            k.rod('Erosion ring',(5.609,.32*d,10.19),(5.59,.32*d,10.229),.137,mt['burnt'],p,20)


def corrugated_taper():
    """L23, exposed stiffening on the light and dark gores. Replace the section
    profile of each shared skin in place, retaining all the original paint limits."""
    n=N_TAPER_FLUTES
    section=((0.,0.),(.27,0.),(.328,.015),(.364,.018),(.54,.018),(.608,.0))
    for name in ('SV.Taper','SV.Taper crown'):
        o=b.obj(name)
        me=o.data
        old=[p.material_index for p in me.polygons]
        lo,hi=me.vertices[0].co.z,me.vertices[-1].co.z
        r0,r1=me.vertices[0].co.x,me.vertices[len(old)].co.x
        angles=[((i+da)*tau/n,h) for i in range(n) for da,h in section]
        labels=[old[min(len(old)-1,int((a+1e-7)*len(old)/tau))] for a,d in angles]
        v=[_xyz(a,r+d,z) for r,z in ((r0,lo),(r1,hi)) for a,d in angles]
        count=len(angles)
        f=[(i,(i+1)%count,(i+1)%count+count,i+count) for i in range(count)]
        me.clear_geometry()
        me.from_pydata(v,[],f)
        me.polygons.foreach_set('material_index',labels)
        me.update()

def upper_stations(k,mt):
    # Uphill through the S-IVB separation plane. The stepped tubular jackets of
    # the four motors and the dark drains break the flange line in L23.
    p=b.datum('SII')
    batch=Fittings(k,mt,p,'Taper outlets')
    for i in range(4):
        a=i*Q-pi/4
        for d in (-1,1):
            t=a+.082*d
            z=72.40
            x=3.3+(72.691-z)*.2995
            j=len(batch.v)
            batch.spun(t,0,z,((x-.003,.083,None),(x+.032,.086,'light'),
                        (x+.039,.073,'cap'),(x+.039,.056,'dull'),
                        (x+.026,.055,'seal')),12,cap='bore')
            for n in range(j,len(batch.v)):
                _,_,h=batch.v[n]
                X,Y,Z=batch.v[n]
                batch.v[n]=(X-.2995*(h-z)*cos(t),Y-.2995*(h-z)*sin(t),Z)
        t=a+.454
        z=69.60
        x=5.03-(z-66.913)*.2995
        j=len(batch.v)
        batch.panel(t,0,z,x-.004,x+.051,.193,.368,'light',.056,.008)
        batch.lug(t,0,z+.076,x+.040,.086,.099,.027,'white')
        for n in range(j,len(batch.v)):
            X,Y,h=batch.v[n]
            batch.v[n]=(X-.2995*(h-z)*cos(t),Y-.2995*(h-z)*sin(t),h)
        for height in (.17,.83):
            z=70.02+height*2.177
            r=4.256-height*.659
            k.rod('Retro fastener',_xyz(a,r,z),_xyz(a,r-.019,z+.063),.192,
                  mt['white'] if height>.5 else mt['cap'],p,16)
    batch.end()
    # Reduced gloss of the painted honeycomb. Keep the closed adapter and
    # the light satin tone of the radiator panels visible as separate materials.
    m=k.mat('Adapter coating',s.PORCELAIN,.074,.498,noise=5,bump=.00045)
    for o in b.obj('SV.SLA').children_recursive:
        if o.name.startswith('SV.SLA panel'):
            o.material_slots[0].material=m
    # LES motor forward strip, section cleats and lower leg anchors.
    p=b.datum('LES')
    for i in range(4):
        a=i*Q+pi/4
        for z in (100.716,101.385,102.264,103.826):
            r=1.03-(z-100.532)*.093
            k.rod('Welded truss ends',_xyz(a,r+.006,z-.056),_xyz(a,r-.006,z+.056),
                 .067,mt['white'],p,10)
        if i%2==0:
            k.rod('Motor race',_xyz(a,.335,104.61),_xyz(a,.335,109.418),.022,
                  mt['white'],p,8)

# Horizontal samples of a rolled stringer (fraction of pitch, relief in m,
# derivative of relief w.r.t. tangent distance). Two radii at the flange and
# two at the toe catch the raking sun, without a bevel modifier on every edge.
STRINGER_DIE=(
   (0.,.0007,.64),(.020,.0038,1.60),(.101,.0236,1.69),
   (.122,.0270,.75),(.152,.028,0.),(.293,.028,0.),
   (.328,.0270,-.75),(.349,.0236,-1.69),(.430,.0038,-1.6),
   (.450,.0007,-.64),(.479,.0,0.),(.971,.0,0.))

def pressed_stringers():
    """Economical rolled-edge replacement for the four original sharp corners
    of each hat section. Same counts, angular phase and paint index as shared."""
    for name,n,r,zs in (('SV.Thrust skirt',SKIRT_FLUTES,5.028,(SKIRT,6.79,10.32,FUEL)),
                        ('SV.Intertank',INTER_FLUTES,5.02,(INTERTANK,LOX))):
        obj=b.obj(name)
        me=obj.data
        cols=[p.material_index for p in me.polygons]
        rng=random.Random(SEED+n)
        die=STRINGER_DIE
        count=n*len(die)
        verts=[]; normals=[]; faces=[]; slots=[]
        for j,z in enumerate(zs):
            for i in range(n):
                # A single rib can be out by tenths of a millimetre, never cm.
                amp=rng.uniform(-.00067,.00067)
                set_over=rng.uniform(-.0048,.0048)
                for u,h,tan in die:
                    a=(i+u+set_over)*tau/n
                    rr=r+h+amp
                    verts.append(_xyz(a,rr,z))
                    normals.append(((cos(a)+tan*sin(a))/sqrt(1+tan**2),
                                     (sin(a)-tan*cos(a))/sqrt(1+tan**2),0.))
                    if j:
                        q=len(verts)-1
                        m=q+1 if (q+1)%count else q+1-count
                        faces.append((q-count,m-count,m,q))
                        slots.append(cols[4*i])
        me.clear_geometry()
        me.from_pydata(verts,[],faces)
        me.polygons.foreach_set('material_index',slots)
        me.polygons.foreach_set('use_smooth',[True]*len(faces))
        me.update()
        me.normals_split_custom_set_from_vertices(normals)

def flange_returns(k,mt):
    """Bring each of the two raised shoulders back against the skin.
    Profile coordinates run from below to above the joint."""
    batch=Fittings(k,mt,b.datum(),'Rolled flange returns')
    mt['caulk']=k.mat('Natural seam compound','B2ADA1',.10,.64,noise=38,bump=.0005)
    rng=random.Random(SEED+80)
    profiles=(
      ((FUEL-.063,5.027),(FUEL-.050,5.045,'seal'),(FUEL-.044,5.055,'plate')),
      ((FUEL+.103,5.052),(FUEL+.110,5.049,'plate'),(FUEL+.115,5.039,'edge'),(FUEL+.115,5.029,'plate')),
      ((18.648,5.029),(18.652,5.039,'caulk'),(18.663,5.055,'light')),
      ((18.757,5.055),(18.768,5.054,'light'),(18.775,5.048,'caulk'),(18.778,5.019,'seal')),
      ((5.545,5.063),(5.558,5.059,'burnt'),(5.562,5.026,'dull')))
    n=N_BARREL
    for profile in profiles:
        for j,step in enumerate(profile):
            z,r=step[:2]
            q=len(batch.v)
            for i in range(n):
                t=i*tau/n
                batch.v.append(_xyz(t,r,z+rng.uniform(-.00049,.00049)))
            if not j:continue
            for i in range(n):
                f=q-n+i
                c=q-n+(i+1)%n
                mat=step[2]
                if mat=='plate':mat=_ink((i+.5)*tau/n)
                if mat=='edge':mat='black' if _ink((i+.5)*tau/n)=='dark' else 'caulk'
                batch.face((f,c,c+n,f+n),mat)
    batch.end()

# Longitudinal lap positions, in sections rather than camera coordinates. The
# exposed dividers and head pitch are inferred, not recovered engineering data.
THRUST_LAPS=(4,18,31,40,49,56,64,75,87,94,101,119,137,152,169,188,204)
INTER_LAPS=(10,23,40,48,59,73,84,102,127,154,177,199)

def panel_laps(k,mt):
    """Pressed seams with two staggered pairs of flush heads at each end.
    The marker plates and the darker flutes still have long uninterrupted faces."""
    rng=random.Random(SEED+390)
    batch=Fittings(k,mt,b.datum(),'Longitudinal lap joints')
    mt['off']=k.mat('Feathered edge','C7C3B7',.11,.53,noise=8,bump=.00032)
    mt['shadow']=k.mat('Bedded seal','27272D',.15,.5,noise=8,bump=.00037)
    for is_upper,indices in enumerate((THRUST_LAPS,INTER_LAPS)):
        r=5.020 if is_upper else 5.028
        n=INTER_FLUTES if is_upper else SKIRT_FLUTES
        for l in indices:
            t=(l+.727)*tau/n
            near=55<math.degrees(t)<183
            tone='light' if is_upper else _ink(t)
            shadow='off' if tone=='light' else 'shadow'
            head='white' if tone=='light' else 'black'
            if is_upper:
                intervals=[(18.776,25.27)]
            else:
                intervals=[(5.555,6.754),(6.826,10.294),(10.345,11.902)]
            for lo,hi in intervals:
                if lo<6 and l in (4,56,101,119):continue
                j=len(batch.v)
                # A 1.5 mm sheet step down in the trough of a stringer.
                section=((-.026,-.001),(-.022,.002),(-.013,.003),(.010,.003),
                         (.011,.0013),(.014,.0013),(.015,.002),(.023,.002),(.027,-.001))
                for z in (lo,hi):
                    batch.v.extend(_place(t,r+dx,y,z) for y,dx in section)
                for d in range(8):
                    batch.face((j+d,j+d+1,j+d+10,j+d+9),shadow if d in (3,4) else tone)
                if not near:continue
                steps=[.08,.18,.345,.674]
                if not is_upper:steps.extend((hi-lo-.09,hi-lo-.207))
                if hi-lo>2.6:steps.extend((1.103,1.457,1.932,2.301,2.766))
                for i,dz in enumerate(steps):
                    h=lo+dz
                    if h>hi-.05:continue
                    for sign in (-1,1) if i in (0,1,4,5) else ((-1,) if i%2==0 else (1,)):
                        x=r+(.003 if sign<0 else .002)
                        u=sign*.0105
                        z=h+.022*sign+rng.uniform(-.0011,.0011)
                        m='dull' if rng.random()<.074 else head
                        batch.stud(t,u,z,x,.0062,m,6,rng.random(),.0018)
    batch.end()

def heels(k,mt):
    """Keep the die contact faces exposed, carry load into the rib ends."""
    batch=Fittings(k,mt,b.datum(),'Heel doubler webs')
    rng=random.Random(SEED+641)
    for a in (0.,Q,pi,3*Q):
        for sign in (-1,1):
            for z in (5.891,6.069):
                u=sign*.287
                batch.spun(a,u,z,((5.358,.041,None),(5.364,.04,'burnt'),
                                   (5.364,.032,'cap'),(5.362,.027,'seal')),12)
                # Torque witness, a small dark strike on each plated outer stud.
                phi=rng.uniform(0,tau)
                batch.spun(a,u,z,((5.372,.014,None),(5.374,.013,'cap')),
                           6,phi,'dull')
            # Web runs inboard of the retaining head. Weld seam at the foot.
            sec=((5.092,6.102),(5.292,6.102),(5.292,6.129),(5.148,6.239),
                 (5.115,6.253),(5.092,6.253))
            i=len(batch.v)
            for y in (-.011,.011):
                batch.v.extend(_place(a,x,sign*.273+y,z) for x,z in sec)
            n=len(sec)
            for j in range(n):
                m=i+j
                l=i+(j+1)%n
                batch.face((m,m+n,l+n,l),'cap')
            batch.face(tuple(range(i,i+n)),'cap')
            batch.face(tuple(reversed(range(i+n,i+2*n))),'cap')
            batch.panel(a,sign*.272,6.172,5.100,5.122,.071,.153,
                        'burnt',.015,.003)
            batch.panel(a,sign*.193,6.191,5.095,5.121,.06,.093,
                        'dull',.011,.002)
            batch.stud(a,sign*.193,6.2,5.121,.017,'high',6,rng.random(),.009)
            batch.stud(a,sign*.193,6.155,5.121,.009,'dull',6,rng.random(),.005,True)
            # Paired chamfered collars left on the draw pins.
            for z in (5.647,5.681):
                k.cyl('Clevis collar',_place(a,5.218,sign*.154,z),.037,.014,
                      mt['burnt' if z<5.67 else 'dull'],b.datum(),n=16,bevel=.002)
    batch.end()

def service_film(k,mt):
    """The disconnects show changes of colour and gloss along the path of the
    carrier, strongest on the seat around the freshly withdrawn male fittings."""
    plate=metal(k,'Scuffed service faces','868581',.412,.60)
    sh=Surface(plate,None)
    # Surface() also accepts a populated material; the first network's brushed
    # colour feeds the new witness shade. Place the wear on the plate itself.
    old=sh.p.inputs['Base Color'].links[0].from_socket
    grain=sh.noise(sh.scale(sh.xyz,(1.,1.,.18)),52.,4,.61,name='Wash')
    masks=[]
    for u in (-.201,.201):
        dist=sh.make('VectorMath',1,'Ring of contact')
        dist.operation='DISTANCE'
        sh.put(dist.inputs[0],sh.xyz)
        sh.put(dist.inputs[1],(.0185,u,0.))
        wid=sh.math('ABSOLUTE',sh.math('SUBTRACT',dist.outputs[1],.174,3),l=4)
        masks.append(sh.remap(wid,.004,.052,1.,0.,5))
    ring=sh.math('MAXIMUM',*masks,6)
    broken=sh.math('MULTIPLY',sh.remap(grain,.26,.73,.09,.8,4),ring,7)
    sh.pigment(broken,old,s._rgba('554636'),9)
    sh.put(sh.p.inputs['Roughness'],sh.math('SUBTRACT',
        sh.remap(grain,.21,.81,.37,.64,6),sh.math('MULTIPLY',broken,.28,7),8))
    for o in b.datum().children:
        if o.name.startswith('SV.Socket plate'):
            o.material_slots[0].material=plate
            k._bevel(o,.006)
    batch=Fittings(k,mt,b.datum(),'Bolted tail plate seats')
    for n,deg in enumerate(b.TAIL_AZ):
        t=radians(deg)
        for sign in (-1,1):
            batch.panel(t,sign*.465,6.3,5.106,5.115,.024,.951,
                        'felt' if sign>0 else 'dull',.004,.0015)
            batch.panel(t,0.,6.30+sign*.485,5.106,5.117,.948,.020,'dull',.006,.002)
            # Compressed sealing wire and two small latch rails above the connector.
            for u in (-.29,.29):
                batch.panel(t,u+sign*.08,6.65,5.131,5.168,.015,.074,'cap',.004,.002)
            batch.panel(t,sign*.384,6.117,5.128,5.153,.034,.154,'dull',.006,.003)
            batch.stud(t,sign*.384,6.166,5.153,.011,'high',6,.44*n,.008,True)
            batch.stud(t,sign*.384,6.068,5.153,.011,'burnt',6,-.38*n,.008,True)
    batch.end()

# The three barrel courses are welded and dressed flat before paint. Keep the
# original 192 facets under the type. The slight variation on the tank side is
# fractionally smaller than the relief of the two circular welds.
def fuel_tank(k):
    me=b.obj('SV.RP-1').data
    idx=[p.material_index for p in me.polygons]
    materials=me.materials
    materials.append(k.mat('Mask edge','575251',.12,.54,noise=28,bump=.00029))
    fringe=len(materials)-1
    rng=random.Random(SEED+140)
    h=(FUEL,13.56,16.89,INTERTANK)
    heights=[h[0]]
    for a,c,n in zip(h,h[1:],(8,14,8)):
        heights.extend(a+(c-a)*(i+1)/n for i in range(n))
    # Column order is monotonically increasing. At +/- the square axes the
    # primer peeps out where the protective tape pulled a whisker of black.
    pitch=R*PITCH
    table=[]
    for j in range(N_BARREL):
        if j%24==0:
            table.append((j,-1,fringe))
            table.append((j,1,idx[j]))
        elif j%48 in (4,42):
            for t in range(5):table.append((j,4+t,idx[j]))
        else:table.append((j,0,idx[j]))
    v=[];f=[];labels=[];normals=[];n=len(table)
    for index,z in enumerate(heights):
        # A separate masking strip for each of the eight paint boundaries.
        edges=[(rng.uniform(-.0016,.0016),rng.uniform(.0004,.0026)) for _ in range(8)]
        for j,t,m in table:
            raised=0.
            slope=0.
            if t in (-1,1):
                shift,edge_width=edges[j//24]
                offset=shift+t*edge_width*.5
                if z in h:offset=t*.00075
            elif t>=4:
                w=t-6
                offset=w*.012
                active=1. if ((13.56<z<16.89)==(j%48==4)) else 0.
                if z in h:active=0.
                raised=active*(.00079,.0004,0.)[abs(w)]*rng.uniform(.92,1.08)
                slope=active*.031*w if abs(w)==1 else 0.
            else:offset=0.
            x=j*pitch+offset
            v.append(_chord(x,z,raised))
            a=x/R
            normals.append((cos(a)-slope*sin(a),sin(a)+slope*cos(a),0.))
            if index:
                c=len(v)-1
                b1=c+1 if (c+1)%n else c+1-n
                f.append((c-n,b1-n,b1,c))
                labels.append(m)
    me.clear_geometry()
    me.from_pydata(v,[],f)
    me.polygons.foreach_set('material_index',labels)
    me.polygons.foreach_set('use_smooth',[True]*len(f))
    me.update()
    me.normals_split_custom_set_from_vertices(normals)

def cable_covers(k,mt):
    """The two channels have their own splices on the shared pitch. Low pairs
    of clamp feet, a screw on the return and overlap seams on the raked ends.
    Preserve the wide and narrow chases and every one of the existing caps."""
    rng=random.Random(SEED+403)
    for f in b.datum().children:
        if not f.name.startswith('SV.Conduit'):continue
        body=next(o for o in f.children if o.name.startswith('SV.Fairing'))
        half=max(abs(v.co.y) for v in body.data.vertices)
        body.material_slots[0].material=mt['porcelain']
        batch=Fittings(k,mt,f,'Conduit clips')
        clips=sorted((o for o in f.children if o.name.startswith('SV.Splice')),key=lambda o:o.location.z)
        for i,splice in enumerate(clips):
            z=splice.location.z
            # Clip on a narrow foot above the tank. Taller stand-offs where
            # the folded stringers and ice rise beyond the barrel surface.
            rail=.018 if z<FUEL or INTERTANK<z<LOX or z>39.13 else -.016
            tone=rng.choice(('off','off','white','off','dull','light'))
            splice.material_slots[0].link='OBJECT'
            splice.material_slots[0].material=mt[tone]
            k._bevel(splice,.0025)
            for side in (-1,1):
                u=(half+.018)*side
                # Return lip wraps the foot. At the cold belt the foot is
                # buried, leaving just its crown clear at the exposed edges.
                h=.035 if z<LOX or z>39.13 else .056
                batch.panel(0.,u,z,rail-.006,h,.058,.045,tone,.009,.002)
                if z<LOX or z>39.13:
                    batch.stud(0.,u+.008*side,z,h,.0095,'cap',6,rng.random(),.005,i<2)
                if i>=3:continue
                # Close S1. Short side lock through the original strap.
                batch.stud(side*Q,-side*.100,z,half+.010,.010,'dull',6,rng.random(),.004,True)
            if i<3 or i in (6,8,17):
                batch.panel(0.,0.,z,.144,.1592,.092,.051,'white',.007,.002)
                for side in (-1,1):
                    batch.stud(0.,.027*side,z,.1592,.007,'cap',6,rng.random(),.003)
        # Mouth of the raked cap at the harness runout below the first splice.
        for sign in (-1,1):
            batch.panel(0.,sign*(half+.006),7.483,.002,.033,
                        .056,.440,'off',.016,.004)
            for z in (7.336,7.626):
                batch.stud(0.,sign*(half+.011),z,.033,.0095,'dull',6,rng.random(),.006,True)
        batch.panel(0.,0.,7.624,.136,.147,2*half+.004,.025,'off',.006,.002)
        batch.end()

def shoe_finish(k, *, band):
    """The four hold-downs lie on the cardinal axes. In-plane distance to
    a drawn pin is |min(|x|, |y|) - .154|. A little lubricant left behind on
    the radially outward sides of the shoe and combed down the collar."""
    m=k.mat('Skirt alloy' if band else 'Fitted heel',
            s.DURAL if band else 'D9D7CD',.74 if band else .31,.35 if band else .437)
    sh=Surface(m,b.datum())
    xyz=sh.make('SeparateXYZ',0)
    sh.put(xyz.inputs[0],sh.xyz)
    x,y,z=xyz.outputs[:3]
    u=sh.math('MINIMUM',sh.math('ABSOLUTE',x,l=1),sh.math('ABSOLUTE',y,l=1),2)
    du=sh.math('ABSOLUTE',sh.math('SUBTRACT',u,.154,3),l=4)
    # Roughened by the grain of the roller, then drawn along the vertical.
    mill=sh.noise(sh.scale(sh.xyz,(.14,.14,2.6)),27.,2.7,.53,name='Rolling')
    orange=sh.noise(sh.xyz,12.,3.8,.62,name='Satin')
    wash=sh.noise(sh.scale(sh.xyz,(1.,1.,.092)),68.,4.,.61,name='Lubricant')
    dirt=sh.noise(sh.xyz,100.,2.2,.68,name='Dust')
    ripple=sh.math('MULTIPLY_ADD',mill,.34,3,sh.math('MULTIPLY',orange,.66,2))
    # Two impressions. A tapering run down the band, dusty contact on the shoe.
    width=sh.remap(wash,.265,.77,.015,.22,3)
    taper=sh.remap(z,5.114,5.545,.072,.86,4) if band else sh.remap(z,5.796,6.084,.903,.055,4)
    near=sh.remap(du,.003,width,1.,0.,5)
    mark=sh.math('MULTIPLY',sh.math('MULTIPLY',near,taper,5),
                 sh.remap(dirt,.24,.69,.122,.958,3),6)
    oily=sh.math('SUBTRACT',ripple,sh.math('MULTIPLY',mark,.42 if band else .62,7),8)
    sh.pigment(sh.remap(oily,.037,.756,0.,1.,8),
               s._rgba('625D55' if band else '7F7361'),
               s._rgba('E5E6E1' if band else 'F4F2E6'))
    sh.put(sh.p.inputs['Roughness'],sh.remap(oily,.075,.767,.283,.490,8))
    n=sh.bump(orange,.00132,.48,6,name='Milled high points')
    n=sh.bump(mill,.000074,.50,7,n,name='Drawing lines')
    sh.put(sh.p.inputs['Normal'],sh.bump(wash,.000105,.38,8,n,name='Residue'))
    return m

def skirt_trim(k,mt):
    """A pale wear track on the turned edge and a narrow splice between
    cladding strips. Skip the arcs inside the four nozzle housings."""
    m=shoe_finish(k,band=True)
    heel=shoe_finish(k,band=False)
    mt['worn']=metal(k,'Burnished land',s.DURAL,.346,.71,rolled=True)
    mt['pin']=metal(k,'Tapered pin','9C9285',.344,.81,rolled=True)
    for o in b.datum().children:
        if o.name.startswith('SV.Strake') and 5.09<o.data.vertices[0].co.z<5.15:
            o.material_slots[0].material=m
        elif o.name.startswith('SV.Shoe'):
            for piece in o.children:
                mat=None
                if piece.name=='SV.Shoe' or piece.name.startswith('SV.Shoe.'):mat=heel
                if piece.name.startswith('SV.Contact face'):mat=mt['worn']
                if piece.name.startswith('SV.Hold pin'):mat=mt['pin']
                if mat:
                    piece.material_slots[0].link='OBJECT'
                    piece.material_slots[0].material=mat
    batch=Fittings(k,mt,b.datum(),'Skirt butt straps')
    rng=random.Random(SEED+406)
    for j in range(4):
        for side in (-1,1):
            a=j*Q+side*(8 if side>0 else 7)*tau/SKIRT_FLUTES
            # A half-lap at each end of the strip, in the bolt gap.
            batch.panel(a,0.,5.33,5.073,5.0778,.037,.421,
                        'cap',.005,.0014,curve=True)
            batch.panel(a,.013,5.33,5.076,5.0788,.004,.414,
                        'dull',.0009,.0005,curve=True)
            for z in (5.145,5.238,5.439,5.515):
                batch.stud(a,-.003,z,5.0778,.0067,'dull',7,rng.uniform(0,3),.002)
            # A narrow machined edge, faded out on either side of the pin.
            for n in range(7):
                p=j*Q+side*n*PITCH
                c=j*Q+side*(n+1)*PITCH
                start=len(batch.v)
                for angle in (p,c):
                    for r,z in ((5.049,5.109),(5.065,5.1152),(5.071,5.1212)):
                        batch.v.append(_xyz(angle,r,z))
                for u in range(2):
                    v=start+u
                    f=(v,v+3,v+4,v+1)
                    batch.face(f if side>0 else f[::-1],'worn' if u else 'dull',True)
    batch.end()

def command_assembly(k,mt):
    """Satin aluminium against the white glass-cloth boot. See look 04 and
    the motor picture in FACTS. Keep all supplied fittings and the glazing.
    The binding follows the BPC and its own eight raised seams."""
    sm=b.obj('SV.CSM.SM')
    m1=metal(k,'Service panels',s.DURAL,.334,.85,rolled=True)
    m2=metal(k,'Anodized sectors','9EA7AA',.36,.84,rolled=True)
    for o in sm.children:
        if not o.name.startswith(('SV.CSM.Sector ','SV.CSM.Fairing sheet')):continue
        o.material_slots[0].material=m2 if 'Anodized' in o.material_slots[0].material.name else m1
    p=b.obj('SV.CSM.BPC')
    cloth=k.mat('Protective cloth','E9E7DD',.02,.511,noise=3.2,bump=.0009)
    for o in p.children:
        if o.name.startswith('SV.CSM.Boost protection'):o.material_slots[0].material=cloth
    mt['binding']=k.mat('Resin binding','D9D6C9',.09,.47,noise=23,bump=.00034)
    batch=Fittings(k,mt,p,'Stitched cover')
    rng=random.Random(SEED+360)
    def radius(z):
        return 1.994-(z-4.68)*.54
    # The major seams are given by the cover's eight original rods.
    # Widen mounting pads at horizontal joints. The tape underlaps the rods.
    for i in range(8):
        a=(i+.5)*tau/8-Q
        section=((-1.,-.002),(-.88,.004),(-.67,.0052),(-.44,.006),
                 (0,.009),(.51,.006),(.85,.005),(.9,.004),(1.,-.002))
        n=len(section)
        for row,z in enumerate((4.697,4.77,4.894,5.22,5.886,6.197,6.30,6.385,7.032,7.412,7.457)):
            radius0=radius(z)
            w=.059 if row in (0,1,6,9,10) else rng.uniform(.038,.048)
            j=len(batch.v)
            for t,dr in section:batch.v.append(_xyz(a+w*t/radius0,radius0+dr,z))
            if row:
                for idx in range(n-1):
                    t=j+idx
                    batch.face((t-n,t+1-n,t+1,t),'binding' if idx in (1,6) else 'light',True)
        # Oval reinforcement at the lower end of each alternate gore.
        if i%2:
            t=i*tau/8-Q
            base=len(batch.v)
            z=5.02
            for r,dr in ((1.,-.004),(.95,.006),(.685,.009),(.56,.009),(.52,.005)):
                j=len(batch.v)
                for q in range(18):
                    h=z+.154*r*sin(q*tau/18)
                    batch.v.append(_xyz(t+.202*r*cos(q*tau/18)/radius(h),radius(h)+dr,h))
                if j>base:batch.join(j-18,18,'binding' if r>.75 else 'light')
            batch.face(tuple(range(j,j+18)),'white')
    # Resin-filled joint at the truss end.
    for row,(z,offset) in enumerate(((6.272,-.001),(6.276,.009),(6.291,.011),
                                     (6.312,.011),(6.322,.005),(6.325,-.001))):
        j=len(batch.v)
        n=96
        batch.v.extend(_xyz(tau*i/n,radius(z)+offset,z) for i in range(n))
        if row:batch.join(j-n,n,'binding' if row==3 else 'white',True)
    batch.end()

def build():
    with b.active('STACK'):
        markings()
        k=s._Kit('STACK_Flight')
        mt=palette(k)
        tail_plates(k,mt)
        forward_ports(k,mt)
        tank_paint(k,mt)
        station_edges(k,mt)
        joint_plates(k,mt)
        straps(k,mt)
        drains(k,mt)
        skirt_shoes(k,mt)
        flange_studs(k,mt)
        hoarfrost(k)
        ice_margins(k,mt)
        repairs(k,mt)
        fins(k,mt)
        cowl_seams(k,mt)
        retro_fairings(k,mt)
        corrugated_taper()
        upper_stations(k,mt)
        pressed_stringers()
        flange_returns(k,mt)
        panel_laps(k,mt)
        heels(k,mt)
        service_film(k,mt)
        fuel_tank(k)
        cable_covers(k,mt)
        skirt_trim(k,mt)
        command_assembly(k,mt)
        import region_stack_relief as relief
        relief.stamped(k,mt)
        relief.bay_hardware(k,mt)
        relief.fairing_detail(k,mt)
        relief.upper_paint(k,mt)
        relief.enamel(k,mt)
        relief.heel_detail(k,mt)
        relief.beads(k)
        relief.splices(k,mt)
        relief.seal_runs()
