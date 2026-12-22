"""WINDOW • Rue des Orfèvres, after the shutters came down.
S1 rear elevation. See TRACK_X for placement of the main rain runs, curtain_coords
for the passing draught, bloom_map for the fogged rebate, and RECTS for pane edges.
Geometry is in metres, facing -Y. No handlers or lights.
All patterns generated here. Static pieces batched by assembly, pivot and bevel.
"""
import math
import random
from math import sin,cos,pi,tau,sqrt,exp
import numpy as np
import bpy
from mathutils import Vector, Matrix
import base
import craft

P='WINDOW_'
SEED=31664
RAIN_SEED=8385
GARDEN_SEED=19031
BEADS, TRACKS, RUNNERS=556, 38, 26
MERGING={2,3,4,7,11,12,13,18,20,21,23,25}
# Keep the fastest tracks outside the brightest patch of lamp glass.
TRACK_X={1:1.494,2:1.581,4:1.74,5:1.83,6:1.217,10:1.667,11:1.425,13:1.869,18:1.145,19:1.628,21:1.043,22:1.556,23:1.783,24:1.157,25:1.712}
FINS, RINGS=13,17
MISSING={3,8,14}
N_CHIPS,N_SCARS,N_LEAKS=21,19,7
WALL_L,WALL_R,FRONT,REAR=base.WINDOW_XY
L,R=base.WINDOW_X
B,T=base.WINDOW_Z
Y=base.GLASS_Y
J=base.BACK
X,Z=base.MULLION_X,base.TRANSOM_Z
C,H=(L+R)/2,(B+T)/2
SILL=B+.031
RECTS=[(a,b,c,d) for c,d in [(B+.084,Z-.042),(Z+.042,T-.066)]
       for a,b in [(L+.063,X-.045),(X+.045,R-.063)]]
ZERO=(0.,0.,0.)
mats={}

# Cloth, planting, and the sill. Positions in each prop list are (x,y,radius,height,finish).
POLE_Y,POLE_Z=.869,T+.118
HEAD=POLE_Z-.051
CLOTH_U,CLOTH_V=116,155
CLOTH_LEFT,CLOTH_RIGHT=1.876,2.171
SPOOLS=[
    (.804,.787,.025,.064,'sage'),(.864,.777,.021,.048,'wine'),(1.135,.759,.026,.067,'ochre'),
    (1.181,.807,.024,.055,'cobalt'),(1.202,.758,.02,.042,'ivory'),
    (2.096,.868,.02,.05,'clay'),(2.148,.873,.022,.059,'twine'),(2.174,.812,.026,.063,'leaf')]
CANS=[(.843,.885,.046,.051,'wine'),(1.134,.88,.045,.109,'sage'),(1.877,.861,.049,.058,'cobalt'),
      (1.96,.787,.038,.049,'wine'),(2.047,.792,.034,.031,'iron'),(2.008,.879,.043,.064,'ochre')]
BOTTLES=[(1.254,.875,.041,.227,'bottle'),(1.711,.804,.031,.161,'amber'),
         (1.832,.763,.019,.078,'bottle'),(1.672,.897,.022,.093,'amber'),(1.289,.779,.022,.091,'cobalt')]
POTS=[(1.008,.833,.082,.153,'clay'),(1.583,.824,.079,.147,'sage')]
RIBBON_COUNT=39
PELARGONIUM_LEAVES=24
DRY_RIBBONS=10
FINE_CLUSTERS=194
FINE_BEADS=1217
TASSEL_THREADS=46
TASSEL_CORE=27
WET_PATCHES=12
STOP_BEADS=54
BORDER_LOOPS=18
FALLEN_PETALS,SOIL=16,84
FLORETS=21
REPAIRS=[(.16,.236),(.592,.681)]


# Mesh batches and keyed deformation -----------------------------------


def obj(name,data):
    o=bpy.data.objects.new(P+name,data)
    collection.objects.link(o)
    return o


class Batch:
    """One direct mesh per assembly. Origin stays at world zero except for moving
    pivots. Bevel width is in metres. 'panel' expects a grid of rows."""
    def __init__(self,name,bev=0):
        self.name,self.bevel=name,bev
        self.v,self.f,self.ids,self.m,self.s=[],[],[],[],[]
    def add(self,verts,faces,mat,smooth=False):
        n=len(self.v)
        self.v.extend(verts)
        if mat not in self.m:self.m.append(mat)
        mi=self.m.index(mat)
        for face in faces:
            self.f.append(tuple(i+n for i in face))
            self.ids.append(mi)
            self.s.append(smooth)
    def finish(self,origin=ZERO):
        if not self.f:return
        me=bpy.data.meshes.new(P+self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.m: me.materials.append(mats[m])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.s)
        if origin!=ZERO:me.transform(Matrix.Translation(-Vector(origin)))
        me.update()
        ob=obj(self.name,me)
        ob.location=origin
        if self.bevel:
            b=ob.modifiers.new('Arris','BEVEL')
            b.width=self.bevel
            b.segments=2
            b.harden_normals=True
            b.use_clamp_overlap=False
        return ob
    def box(self,p,d,m,rot=None):
        dx,dy,dz=(e*.5 for e in d)
        if dx>dz and m+' rails' in mats:m+=' rails'
        v=[(i*dx,j*dy,k*dz) for k in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        if rot is not None:
            M=rot if isinstance(rot,Matrix) else Matrix.Rotation(rot,3,'Z')
            v=[M@Vector(u) for u in v]
        self.add([(i+p[0],j+p[1],k+p[2]) for i,j,k in v],
                 [(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)],m)
    def rings(self,rows,m,caps=False,smooth=True):
        n=len(rows[0])
        faces=[]
        for j in range(0,n*(len(rows)-1),n):
            for a in range(n):
                b=(a+1)%n
                faces.append((j+a,j+b,j+n+b,j+n+a))
        self.add([p for row in rows for p in row],faces,m,smooth)
        if caps:
            self.add(rows[0],[range(n-1,-1,-1)],m)
            self.add(rows[-1],[range(n)],m)
    def turn(self,p,profile,m,n=16,axis='Z',caps=True,fac=(1,1)):
        # Accumulate rings around the chosen axis, profile ordered (axial station, radius)
        x,y,z=p
        def pt(u,v,w):
            if axis=='Z':return (x+u,y+v,z+w)
            if axis=='X':return (x+w,y+u,z+v)
            if axis=='Y':return (x+v,y+w,z+u)
            return Vector(p)+axis@Vector((u,v,w))
        rows=[[pt(fac[0]*r*cos(tau*i/n),fac[1]*r*sin(tau*i/n),w) for i in range(n)] for w,r in profile]
        self.rings(rows,m,caps)
    def ball(self,p,r,m,n=12,k=7,fac=(1,1),axis='Z'):
        self.turn(p,[(r*sin(a),r*cos(a)) for a in np.linspace(-1.51,1.51,k)],m,n,axis,True,fac)
    def cyl(self,p,r,h,m,n=16,axis='Z'):
        self.turn(p,[(-h/2,r),(h/2,r)],m,n,axis)
    def line(self,pts,r,m,n=7,caps=True):
        pts=[Vector(p) for p in pts]
        rows=[]
        u=None
        for i,p in enumerate(pts):
            d=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
            if u is None:u=d.orthogonal().normalized()
            v=d.cross(u).normalized()
            u=v.cross(d)
            rad=r[i] if isinstance(r,(list,tuple)) else r
            rows.append([p+rad*(cos(tau*a/n)*u+sin(tau*a/n)*v) for a in range(n)])
        self.rings(rows,m,caps)
    def loop(self,p,r,wire,m,n=20,k=6,axis='Z',aspect=1):
        x,y,z=p
        def pt(a):
            u,v=r*cos(a),aspect*r*sin(a)
            return (x+u,y+v,z) if axis=='Z' else ((x,y+u,z+v) if axis=='X' else (x+u,y,z+v))
        self.line([pt(tau*i/n) for i in range(n+1)],wire,m,k,False)
    def panel(self,rows,m,smooth=True):
        n=len(rows[0])
        self.add([p for row in rows for p in row],[(a,a+1,a+n+1,a+n) for j in range(len(rows)-1)
                 for a in range(n*j,n*(j+1)-1)],m,smooth)


def key(o,path,frame,value):
    setattr(o,path,value)
    o.keyframe_insert(path,frame=frame)


def shape_animation(o,poses,name):
    o.shape_key_add(name='Pattern')
    sk=o.data.shape_keys
    sk.name=P+name
    for i,(f,coords) in enumerate(poses):
        k=o.shape_key_add(name='Exposure %03d'%f,from_mix=False)
        k.data.foreach_set('co',np.asarray(coords,dtype=np.float32).ravel())
        if i:key(k,'value',poses[i-1][0],0.)
        key(k,'value',f,1.)
        if i<len(poses)-1:key(k,'value',poses[i+1][0],0.)
    act=sk.animation_data.action
    act.name=P+name+' action'
    for fc in act.fcurves:
        for kp in fc.keyframe_points:kp.interpolation='LINEAR'


# Surface library ------------------------------------------------------


def material(key,rgb,rough=.5,metal=0,vary=True):
    m=bpy.data.materials.new(P+key)
    mats[key]=m
    m.diffuse_color=(*rgb,1)
    m.use_nodes=True
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=(*rgb,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if vary: craft.vary(m,hue=.017,value=.17,rough=.12,scale=18.,seed=len(mats))
    return m


def materials():
    for k,c,r,m in [
        ('plaster',(.425,.374,.281),.77,0),('smoke',(.098,.053,.034),.46,0),
        ('shellac',(.201,.084,.032),.37,0),('worn',(.345,.181,.073),.45,0),
        ('old paint',(.331,.33,.226),.49,0),('old putty',(.43,.39,.27),.61,0),
        ('tar',(.024,.018,.014),.57,0),('flint',(.085,.083,.064),.55,.15),
        ('olive',(.173,.152,.074),.44,.63),('or',(.592,.327,.116),.37,.72),
        ('high',(.761,.467,.174),.23,.84),('nickel',(.417,.407,.344),.27,.85),
        ('rust',(.241,.070,.021),.65,.17),('iron',(.081,.070,.066),.41,.62),
        ('ivory',(.70,.60,.45),.62,0),('wine',(.259,.027,.030),.57,0),
        ('wire',(.257,.107,.042),.36,.73),('sage',(.139,.198,.15),.39,.36),
        ('ceramic',(.353,.302,.204),.357,.33),('umber',(.091,.030,.019),.44,0),
        ('twine',(.344,.233,.141),.79,0),('cobalt',(.041,.091,.194),.35,.12),
        ('chalk',(.65,.647,.509),.59,0),('water',(.101,.049,.025),.12,0),
        ('leaf',(.076,.167,.048),.46,0),('fern',(.198,.256,.06),.56,0),
        ('clay',(.4,.121,.053),.79,0),('ochre',(.55,.29,.061),.53,0)]:
        material(k,c,r,m)
    craft.grime(mats['plaster'],amount=.75,height=.67)
    glass()


def stock(name,axis,heart,grain,wear,painted=False):
    # Quarter sawn stock, raised summerwood, ragged varnish and old overlap marks.
    key=name if axis=='Z' else name+' rails'
    m=mats[name] if axis=='Z' else material(key,heart,.4,0,False)
    p=craft.principled(m)
    t=m.node_tree
    n=t.nodes.new
    link=t.links.new
    coords=n('ShaderNodeTexCoord').outputs['Object']
    def fiber(scale,detail=4.,offset=0.,dist=0.):
        st=n('ShaderNodeMapping')
        link(coords,st.inputs['Vector'])
        st.inputs['Scale'].default_value=scale if axis=='Z' else (scale[2],scale[1],scale[0])
        st.inputs['Location'].default_value=(offset,offset*.53,offset*3.81)
        f=craft._noise(t,1.,detail,coords=st.outputs[0])
        f.inputs['Distortion'].default_value=dist
        return f.outputs['Fac']
    mathnode=lambda op,x,y:craft._math(t,op,x,y)
    def contrast(x,a,k):
        return craft._math(t,'MULTIPLY',mathnode('SUBTRACT',x,a),k,True)
    broad=fiber((31,19,3.12),3.,2.7,.16)
    pores=fiber((261,161,14),3.6,.12,.81)
    flake=fiber((53,42,33),5.8,8.53,.54)
    line=fiber((109,71,8),3.6,2.14,.46)
    summer=mathnode('ADD',mathnode('MULTIPLY',.61,broad),mathnode('MULTIPLY',line,.39))
    timber=craft._mix_color(t,contrast(summer,.319,2.9),heart,grain)
    bits=contrast(mathnode('ADD',mathnode('MULTIPLY',.24,pores),mathnode('MULTIPLY',.76,flake)),.568,14.)
    if painted:
        timber=craft._mix_color(t,bits,timber,wear)
    else:
        timber=craft._mix_color(t,mathnode('MULTIPLY',.85,bits),timber,wear)
    grainmarks=contrast(pores,.59,6.2)
    timber=craft._mix_color(t,mathnode('MULTIPLY',.53,grainmarks),timber,heart)
    link(timber,p.inputs['Base Color'])
    rough=mathnode('ADD',.23 if not painted else .39,mathnode('MULTIPLY',.38,mathnode('ADD',bits,summer)))
    link(rough,p.inputs['Roughness'])
    height=mathnode('SUBTRACT',mathnode('ADD',summer,mathnode('MULTIPLY',pores,.26)),mathnode('MULTIPLY',bits,.49))
    bump=n('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.00215
    bump.inputs['Strength'].default_value=.46
    link(height,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    p.inputs['Coat Weight'].default_value=.175 if not painted else .091
    p.inputs['Coat Roughness'].default_value=.29


def finishes():
    for axis in ('X','Z'):
        stock('smoke',axis,(.048,.025,.016),(.271,.147,.066),(.456,.283,.148))
        stock('shellac',axis,(.079,.039,.021),(.476,.254,.106),(.652,.429,.214))
        stock('worn',axis,(.182,.083,.036),(.592,.421,.223),(.716,.547,.336))
        stock('old paint',axis,(.217,.227,.162),(.504,.478,.334),(.153,.065,.026),True)
    for k,patina,scale,depth in [('plaster',(.178,.097,.043),9.,.0031),('old putty',(.14,.12,.064),194,.002),
                                ('twine',(.116,.06,.02),363,.0015),('ceramic',(.201,.06,.021),122,.0009),
                                ('clay',(.693,.432,.221),37,.0012),('sage',(.401,.359,.173),99,.0015),
                                ('or',(.058,.083,.048),122,.00063),('high',(.148,.074,.027),155,.00032),
                                ('olive',(.042,.062,.031),188,.0008),('iron',(.304,.105,.021),86,.001)]:
        m=mats[k]
        p=craft.principled(m)
        t=m.node_tree
        link=t.links.new
        noise=craft._noise(t,scale,5.,seed=2.91,rough=.68).outputs[0]
        grit=craft._noise(t,287.,2.,seed=.01).outputs[0]
        bump=t.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.52
        bump.inputs['Distance'].default_value=depth
        link(craft._math(t,'ADD',noise,craft._math(t,'MULTIPLY',.37,grit)),bump.inputs['Height'])
        link(bump.outputs[0],p.inputs['Normal'])
        strength=craft._math(t,'MULTIPLY',craft._math(t,'SUBTRACT',noise,.585),6.2,True)
        c=craft._source(t,p.inputs['Base Color'])
        link(craft._mix_color(t,strength,c,patina),p.inputs['Base Color'])


# The four panes, old condensation and moving water --------------------


def broken_cloud(rs,h,w,sy,sx):
    # Smooth bicubic-free value noise from our own lattice.
    y,x=np.arange(h,dtype='f')/sy,np.arange(w,dtype='f')/sx
    row,col=y.astype(int),x.astype(int)
    g=rs.uniform(-1,1,(2+row[-1],2+col[-1])).astype('f')
    a,b=(y%1)[:,None],x%1
    a,b=a*a*(3-2*a),b*b*(3-2*b)
    u=g[:,col]*(1-b)+g[:,col+1]*b
    return u[row]*(1-a)+u[row+1]*a


def bloom_map():
    # R is the veil of condensation, G relief, B fatty fingerprints and haze.
    # UV in elevation through all four panes. Imperfect hand wiped ovals, no repeats.
    rs=np.random.default_rng(RAIN_SEED+16)
    ppm=940
    w,h=round((R-L)*ppm),round((T-B)*ppm)
    xx=(L+(np.arange(w,dtype='f')+.5)/ppm)[None,:]
    zz=(B+(np.arange(h,dtype='f')+.5)/ppm)[:,None]
    x,z=np.broadcast_arrays(xx,zz)
    def noise(s,aspect=1):
        return broken_cloud(rs,h,w,s*ppm*aspect,s*ppm)
    dust=noise(.075)+.58*noise(.026)+.34*noise(.013)+.21*noise(.005)+.141*noise(.0019)
    lines=noise(.0031,9)+.49*noise(.0014,19)
    grit=noise(.00112)
    bloom=np.zeros_like(x)
    for i,(l,r,s,t) in enumerate(RECTS):
        dx=np.maximum(0,np.minimum(xx-l,r-xx))
        dz=np.maximum(0,np.minimum(zz-s,t-zz))
        btm=np.maximum(0,zz-s)
        corner=np.exp(-dx/.072-dz/.108)
        low=np.clip((.4-btm/(t-s))/.412+.091*dust,0,1)
        edge=.28*np.exp(-dx/.022)+.21*np.exp(-dz/.021)+.29*np.exp(-btm/.039)
        edge+=.112*low**1.56
        g=(.765*corner+edge)*np.clip(1+dust*.58+.31*lines,.13,2.2)
        select=((xx>l-.006)&(xx<r+.006)&(zz>s-.006)&(zz<t+.006))
        bloom+=np.where(select,g,0.)
    # Just one broad, ragged wipe where somebody looked out. A little steam
    # remains outside it, especially where a damp cloth came off the glass.
    u=(xx-1.642+.026*dust+.013*lines+.165*(zz-1.887))/.177
    v=(zz-1.887+.034*dust+.006*lines)/.224
    rag=np.hypot(u,v)
    field=(xx>X+.023)*(zz<Z-.019)
    outside=np.clip((rag-.83)*2.6,0,1)
    edge=np.maximum(0,1.-abs(rag-1.16)*3.)
    bloom+=field*(.011*outside+.034*edge)*np.clip(1+.72*dust+.32*lines,0.,2.)
    bloom=np.clip(bloom+.029*np.maximum(dust-.087,0)+.011*np.maximum(lines,0)+.025*grit,0,1)
    bloom*=1-field*(1-outside)*.68
    # Runnels have eaten through the bloom. Widen some, others are nearly dry.
    for l,r,s,t in RECTS:
        for j in range(round((r-l)*26)):
            x0=rs.uniform(l+.004,r-.004)
            z0=rs.uniform(s+.02,t-.038)
            wide=rs.uniform(.001,.0051)
            length=rs.uniform(.036,.36)
            k0=max(0,int((x0-L-.017)*ppm))
            k1=min(w,int((x0-L+.017)*ppm))
            trace=x0+.003*np.sin(zz*29+j)+.0016*np.cos(zz*106)+.002*dust[:,k0:k1]
            gain=np.clip((1-(zz-z0)/length)*2.,0.,1.)*(zz>z0)*(zz<t)
            bloom[:,k0:k1]*=1-gain*.74*np.clip(1.32-np.abs(xx[:,k0:k1]-trace)/wide,0.,1.)
    pits=np.clip((noise(.0021)+.62*grit-.88)*3.1,0,1)
    relief=.36+.038*lines+.025*dust+.023*grit+.41*pits
    gloss=np.clip(.075+.48*bloom+.22*pits+.022*lines+.03*grit,.04,1)
    for x0,z0,dx,dz in [(1.074,1.896,.098,-.082),(1.786,1.477,.098,.134),(1.751,2.54,.128,-.032)]:
        u=(xx-x0)/dx
        path=z0+u*dz+.004*np.sin(3.6*u)
        scratch=np.maximum(0,1-abs(zz-path)/.00144)*np.clip(4*u*(1-u),0,1)*np.clip(.88+.49*grit+.33*lines,0,1)
        relief-=.21*scratch
        bloom+=.115*scratch
        gloss+=.36*scratch
    data=np.stack([bloom,relief,gloss,np.ones_like(x)],axis=2)
    im=bpy.data.images.new(P+'Condensation • four lights',width=w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.astype('f').ravel())
    im.update()
    im.pack()
    return im


def glass():
    # Low-angle reflection, warm-side bloom and a broad clear wipe through the middle.
    m=material('drawn',(.92,.979,.992),.089,1,False)
    t=m.node_tree
    n=t.nodes.new
    link=t.links.new
    p=craft.principled(m)
    tx=n('ShaderNodeTexImage')
    tx.image=bloom_map()
    sep=n('ShaderNodeSeparateColor')
    link(tx.outputs[0],sep.inputs[0])
    x,b,r=sep.outputs
    def calc(op,a,b):
        return craft._math(t,op,a,b)
    clear=n('ShaderNodeBsdfTransparent')
    clear.inputs[0].default_value=(.953,.986,.98,1)
    mix=n('ShaderNodeMixShader')
    link(calc('ADD',.086,calc('MULTIPLY',.235,x)),mix.inputs[0])
    link(clear.outputs[0],mix.inputs[1])
    link(p.outputs[0],mix.inputs[2])
    link(r,p.inputs['Roughness'])
    bump=n('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.43
    bump.inputs['Distance'].default_value=.0027
    link(b,bump.inputs['Height'])
    broad=n('ShaderNodeBump')
    broad.inputs['Strength'].default_value=.46
    broad.inputs['Distance'].default_value=.014
    link(craft._noise(t,5.,3.).outputs[0],broad.inputs['Height'])
    link(broad.outputs[0],bump.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Normal'])
    frost=n('ShaderNodeBsdfTranslucent')
    frost.inputs[0].default_value=(.764,.831,.883,1)
    soft=n('ShaderNodeMixShader')
    link(calc('MULTIPLY',.74,x),soft.inputs[0])
    link(mix.outputs[0],soft.inputs[1])
    link(frost.outputs[0],soft.inputs[2])
    link(soft.outputs[0],t.nodes.get('Material Output').inputs[0])
    m=material('bead',(.951,.995,1),.064,0,False)
    p=craft.principled(m)
    p.inputs['Transmission Weight'].default_value=1
    p.inputs['IOR'].default_value=1.333
    p.inputs['Coat Weight'].default_value=.21
    trail=m.copy()
    trail.name=P+'film of water'
    mats['film']=trail
    t=trail.node_tree
    mix=t.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.63
    t.links.new(t.nodes.new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
    t.links.new(craft.principled(trail).outputs[0],mix.inputs[2])
    t.links.new(mix.outputs[0],t.nodes.get('Material Output').inputs[0])


def droplet(batch,x,z,r,stretch,tilt,n=10):
    # Only the outer face of each spherical cap. Water is bonded to the glass.
    rows=[]
    for d,w in [(0.,1.),(.38,.83),(.61,.49),(.708,.12)]:
        row=[]
        for i in range(n):
            u,v=cos(i*tau/n)*w,sin(i*tau/n)*w
            row.append((x+r*(u*(1.-.185*v)+tilt*v),Y+.00017+r*d,
                       z+r*stretch*(v+.27*v*v)))
        rows.append(row)
    # The x,z winding faces the camera; reverse so rays leave water through the dome.
    for row in rows:row.reverse()
    batch.rings(rows,'bead')
    batch.add(rows[-1],[range(n)],'bead',True)


def water_path(x,length,phase,t):
    q=t*(.25+length)*(.91+.22*sin(1.4*phase))
    return (x+.0062*sin(12*q+phase)+.0031*cos(34*q+phase)+.0017*sin(67*q+phase*.7)
                +.0014*sin(119*q+.68*phase)+.015*q*cos(phase))


def rivulet(batch,x,top,length,w,phase,amount=1,steps=31):
    rows=[]
    for i in range(steps+1):
        # Avoid zero-area faces beyond the moving tip.
        t=min(i/steps,amount-.00001*(steps-i))
        z=top-length*t
        r=w*(.78+.28*sin(t*41+phase)+.186*cos(t*103+phase)+.19*sin(23*t))*min(1,.13+i*.29)
        if steps!=19:
            r*=max(.036,1-(1.75+.65*sin(phase))*(amount-t))*(1.+.31*cos(19*t+phase))
            r*=.86+.23*sin(69*t+2*phase)
        else:
            r*=.73+.27*sin(17*t+.47*phase)
        rows.append([(water_path(x,length,phase,t)+r*u,Y+.000115+r*h,z) for u,h in
                     [(-1.,.01),(-.71,.38),(-.12,.57),(.79,.38),(1.,.01)]])
    batch.panel(rows,'film')
    return water_path(x,length,phase,amount),top-length*amount


def rain():
    r=random.Random(RAIN_SEED)
    U=r.uniform
    a=Batch('Perles • adhering rain')
    for i in range(BEADS):
        l,h,s,t=r.choices(RECTS,[29,58,4,9])[0]
        x,z=U(l+.008,h-.009),U(s+.014,t-.014)
        rad=.00145+.00538*r.random()**2.04
        droplet(a,x,z,rad,U(1.,1.52),U(-.34,.29),10 if rad>.003 else 7)
    a.finish().visible_shadow=False
    a=Batch('Traces of old runs')
    for i in range(TRACKS):
        l,h,s,t=r.choices(RECTS,[27,49,8,16])[0]
        x=U(l+.025,h-.025)
        z=U(s+.152,t-.025)
        length=min(z-s-.019,.061+.58*r.random()**1.77)
        w=U(.00136,.00319)
        ex,ez=rivulet(a,x,z,length,w,U(0,tau),steps=19)
        droplet(a,ex,ez,w*U(1,1.96),U(1.25,2.16),.14)
    a.finish().visible_shadow=False
    # Each stream accelerates twice, stalls and gathers, then makes a long run.
    for i in range(RUNNERS):
        l,h,s,t=RECTS[i%3!=0]
        x=U(l+.022,h-.021)
        x=TRACK_X.get(i,x)
        z=U(s+.316,t-.027)
        if i in (1,2,4,5):z=U(1.992,2.233)
        if i in (3,7,11,18,20):z=t-U(.016,.122)
        length=min(z-s-.025,U(.472,1.02))
        w=U(.00188,.00375)
        phase=U(0,tau)
        start=r.randint(-41,47)
        dur=r.randint(74,128)
        # Stagger releases across the lantern and the transom.
        # Each tuple gives the top, fall, release, duration and cap radius.
        chosen={1:(2.197,.81,9,87,.00264),2:(2.11,.858,-21,102,.00309),
                4:(2.232,.917,-27,119,.00344),5:(2.115,.541,25,94,.0026),
                10:(2.194,.627,2,116,.00294),11:(2.223,.83,-25,97,.00323),
                13:(2.037,.69,33,89,.00267),19:(1.991,.833,48,89,.00256),
                21:(2.205,.897,8,109,.00372),22:(1.826,.657,-17,98,.00283),
                23:(2.112,.807,-14,96,.00349),24:(2.583,.188,16,71,.00284),
                25:(2.582,.2,46,75,.00319)}
        if i in chosen:z,length,start,dur,w=chosen[i]
        merge=i in MERGING
        if merge:w=max(w*1.145,.00301)
        anim=[]
        def ease(q,a,b):
            u=max(0.,min(1.,(q-a)/(b-a)))
            return u*u*(3-2*u)
        for f in range(-3,126,3):
            q=(f-start)/dur
            rapid=.295+.114*sin(phase*2.7)
            u=.011+.077*ease(q,-.24,.12)+rapid*ease(q,.13,.405)+.075*ease(q,.40,.658)+(.831-rapid)*ease(q,.66,1.02)
            speed=.75*exp(-((q-.275)/.1)**2)+exp(-((q-.845)/.13)**2)
            a=Batch('Rain slipping %02d'%i)
            ex,ez=rivulet(a,x,z,length,w,phase,u,steps=48)
            # Waiting drops part way down the track vanish into the runner. A few
            # pinpoints hang on as the water filaments thin behind it.
            swell=0
            if merge:
                for j in range(8):
                    k=(j+.47+.29*sin(17*j+phase))/8
                    bx=water_path(x,length,phase,k)
                    bz=z-length*k
                    gap=(k-u)*length
                    gather=1-ease(gap,-.004,.0048)
                    size=w*(.73+.31*cos(16.1*j+phase))*(1-.96*gather)
                    if j%3==2:size*=1.28
                    droplet(a,bx+.0021*cos(j*2.7),bz,size,1.21+.18*cos(j),.1,7)
                    swell+=.28*exp(-((gap+.014)/.031)**2)
                    k+=.023
                    wet=ease(u-k,.002,.028)
                    droplet(a,water_path(x,length,phase,k)+.0018*sin(j),z-length*k,
                            w*(.055+.581*wet),1.18,.02,6)
            width=w*(1.73+.43*sin(9*q+.36)**2+swell)
            droplet(a,ex,ez,width,1.27+(1.88 if merge else 1.36)*speed,.11*sin(14*u),14)
            anim.append((f,a.v))
        o=a.finish()
        o.visible_shadow=False
        shape_animation(o,anim,'Raindrop %02d'%i)


def stipple():
    """Little groups of pearls left by glancing rain, and tiny edge bubbles."""
    r=random.Random(RAIN_SEED+401)
    U=r.uniform
    a=Batch('Mist • fine droplets')
    groups=[]
    for i in range(FINE_CLUSTERS):
        l,h,s,t=r.choices(RECTS,[32,55,5,8])[0]
        x,z=U(l+.017,h-.017),U(s+.015,t-.016)
        if i%4==0:
            x=r.choice([l+.016,h-.016])
        if i%5==0:
            z=r.choice([s+.025,t-.019])
        groups.append((l,h,s,t,x,z,U(.005,.057)))
    for i in range(FINE_BEADS):
        l,h,s,t,X0,Z0,w=r.choice(groups)
        x=X0+r.gauss(0,w*.57)
        z=Z0+r.gauss(0,w)
        rad=.00078+.0031*r.random()**1.91
        if not (l+.004<x<h-.004 and s+.006<z<t-.006):
            x=U(l+.005,h-.005)
            z=U(s+.006,t-.006)
        k=U(1.,1.47)
        rows=[]
        for d,rr in [(.0,1),(.54,.68),(.682,.106)]:
            rows.append([(x+rad*rr*cos(j*tau/6),Y+.00017+rad*d,
                          z-k*rad*rr*sin(j*tau/6)) for j in range(6)])
        a.rings(rows,'bead')
        a.add(rows[-1],[range(6)],'bead',True)
    a.finish().visible_shadow=False


def glazed_edges():
    a=Batch('Loose sprigs and thumbed putty')
    r=random.Random(SEED+87)
    b=Batch('Beads of water along the stop')
    for i,(l,h,s,t) in enumerate(RECTS):
        # Sloping fillets with compressed ridges. Breaks expose brads in the old rebate.
        for sign in [-1,1]:
            x=l if sign==-1 else h
            n=int((t-s)/.017)+1
            for j in range(4 if i<2 else 1):
                zz=r.uniform(s+.025,t-.026)
                a.line([(x+sign*.007,Y-.037,zz),(x+sign*.003,Y-.023,zz+.002),(x-sign*.004,Y-.005,zz-.001)],
                       [.0014,.0018,.0014],'iron',5)
            rows=[]
            for j in range(n+1):
                dz=s+j*(t-s)/n
                width=r.uniform(.0025,.0042)
                rows.append([(x+sign*.005,Y-.0398,dz),(x-sign*width,Y-.030,dz),
                             (x-sign*(width+r.uniform(0,.0041)),Y-.004,dz)])
            a.panel(rows,'old putty')
        for j in range(STOP_BEADS):
            x=r.uniform(l+.009,h-.008)
            rad=.0014+.0028*r.random()**2
            z=s+rad+r.uniform(.0005,.006)
            if j%4==0:
                z=t-r.uniform(.003,.007)
            droplet(b,x,z,rad,r.uniform(.74,1.25),.12,7)
        for j in range(5):
            l1=r.uniform(l+.01,h-.065)
            span=r.uniform(.012,.051)
            z=s+.0015
            b.line([(l1+span*k/8,Y+.002,z+.00085*sin(k)) for k in range(9)],
                   [.0028*(.11+sin(k*pi/8)) for k in range(9)],'bead',6)
    a.finish()
    b.finish().visible_shadow=False


# Wall and carpentry ---------------------------------------------------


def masonry():
    a=Batch('Masonry')
    for l,r,s,t in [(WALL_L,L,base.FLOOR,base.CEILING),(R,WALL_R,base.FLOOR,base.CEILING),
                    (L,R,base.FLOOR,B),(L,R,T,base.CEILING)]:
        a.box(((l+r)/2,(J+REAR)/2,(s+t)/2),(r-l,REAR-J,t-s),'plaster')
    a.finish()
    b=Batch('Stool and apron',.003)
    b.box((C,.914,SILL-.031),(1.464,.369,.062),'shellac')
    b.box((C,.742,SILL-.026),(1.468,.029,.032),'worn')
    b.box((C,.766,SILL-.057),(1.426,.038,.021),'smoke')
    b.box((C,.996,B-.079),(1.36,.086,.113),'shellac')
    b.box((C,.948,B-.124),(1.352,.021,.022),'smoke')
    b.box((C,1.158,B+.013),(R-L,.124,.026),'flint')
    b.box(((WALL_L+WALL_R)/2,J-.018,.071),(WALL_R-WALL_L,.036,.142),'smoke')
    b.box(((WALL_L+WALL_R)/2,J-.021,.144),(WALL_R-WALL_L,.042,.019),'shellac')
    b.finish()


def casements():
    a=Batch('Ogee architraves',.002)
    b=Batch('Rain rebates',.00135)
    for side,x in [(-1,L),(1,R)]:
        for off,w,y,d,m in [(.037,.091,J-.017,.037,'smoke'),(.076,.016,J-.038,.026,'shellac'),
                            (.055,.015,J-.036,.013,'shellac'),(.027,.035,J-.044,.021,'shellac'),
                            (.010,.009,J-.051,.016,'worn')]:
            a.box((x+side*off,y,(SILL+T)/2+.024),(w,d,T-SILL+.048),m)
        a.box((x-side*.024,Y-.016,H),(.048,.13,T-B),'smoke')
    for dz,w,d,m in [(.028,.082,.041,'smoke'),(.062,.021,.065,'shellac'),(.082,.016,.077,'worn'),(.009,.023,.068,'shellac')]:
        a.box((C,J-d*.5,T+dz),(R-L+.178,d,w),m)
    a.box((C,Y-.014,T-.021),(R-L,.131,.042),'shellac')
    a.box((C,Y-.012,B+.049),(R-L,.134,.041),'shellac')
    a.box((X,Y-.02,H),(.068,.132,T-B-.083),'smoke')
    a.box((C,Y-.014,Z),(R-L,.118,.064),'smoke')
    a.box((X,Y-.093,H),(.048,.025,T-B-.079),'shellac')
    a.box((C,Y-.079,Z),(R-L,.022,.032),'shellac')
    for x in (X-.020,X+.020):
        a.box((x,Y-.108,H),(.008,.008,T-B-.096),'worn')
    a.finish()
    for i,(l,r,s,t) in enumerate(RECTS):
        w,h=r-l,t-s
        for shift,thick,y,depth,m in [(.022,.034,Y-.012,.079,'old paint'),(.017,.012,Y-.053,.013,'old paint'),
                                        (.006,.015,Y-.018,.041,'old putty'),(.002,.01,Y+.017,.018,'old putty')]:
            for sign in [-1,1]:
                b.box(((l if sign<0 else r)+sign*shift,y,(t+s)*.5),(thick,depth,h+2*shift+thick),m)
                b.box(((l+r)*.5,y,(s if sign<0 else t)+sign*shift),(w+2*shift-thick,depth,thick),m)
        pane=Batch('Verre soufflé %02d'%i)
        pane.add([(l-.004,Y,s-.004),(r+.004,Y,s-.004),(r+.004,Y,t+.004),(l-.004,Y,t+.004)],[(0,1,2,3)],'drawn')
        ob=pane.finish()
        layer=ob.data.uv_layers.new(name='Elevation')
        for uv,(x,y,z) in zip(layer.data,pane.v):uv.uv=((x-L)/(R-L),(z-B)/(T-B))
    b.finish()


def warp_jambs():
    a=Batch('Strips bending away from the jamb')
    for i,x in enumerate([L+.011,R-.013,X-.03]):
        depth=Y-(.092 if i==2 else .073)
        pts=[(x+.0031*sin(4*t+i)*sin(pi*t),depth+.0028*sin(9*t+1.47*i),SILL+.006+(T-SILL-.048)*t) for t in np.linspace(0,1,32)]
        a.line(pts,.0072,'shellac' if i==2 else 'old paint',9)
    a.finish()


def scar(batch,p,dx,dz,m,angle=0.,flat=False):
    x,y,z=p
    b=rng.randrange(10,29)
    v=[]
    for i in range(b):
        t=tau*i/b
        u=dx*cos(t)*rng.uniform(.66,1.03)
        w=dz*sin(t)*rng.uniform(.34,1.15)
        q=u*cos(angle)-w*sin(angle)
        r=u*sin(angle)+w*cos(angle)
        v.append((x+q,y+r,z) if flat else (x+q,y,z+r))
    batch.add(v+[(x,y,z)],[(b,i,(i+1)%b) for i in range(b)],m)


def knocks():
    a=Batch('Lifted paint and lost glazing putty')
    for i in range(N_CHIPS):
        l,r,s,t=RECTS[i%4 if i<9 else i%2]
        z=rng.uniform(s+.043,t-.043)
        x=rng.choice([l-.004,r+.004])
        scar(a,(x,Y-.0387,z),.004,rng.uniform(.006,.031),'flint')
    for i in range(N_SCARS):
        l,r,s,t=RECTS[i%4 if i<9 else i%2]
        x=rng.choice([l-.018,r+.018])
        z=rng.uniform(s+.031,t-.031)
        scar(a,(x,Y-.0597,z),.0059,rng.uniform(.011,.043),'smoke')
        scar(a,(x+.001,Y-.05987,z),.003,rng.uniform(.004,.015),'worn')
    for i in range(31):
        x=rng.uniform(.804,2.195)
        z=SILL-.026+rng.uniform(-.013,.014)
        scar(a,(x,.72718,z),rng.uniform(.005,.041),rng.uniform(.0009,.0031),rng.choice(['smoke','shellac','old putty']),rng.uniform(-.09,.09))
    for j in range(WET_PATCHES):
        x=rng.uniform(.894,2.077)
        z=SILL+.00028
        scar(a,(x,.778+rng.random()*.156,z),rng.uniform(.023,.065),rng.uniform(.014,.044),'water',rng.uniform(-.67,.44),True)
        if j%2==0:
            xx=x+.015
            a.line([(xx,.742,z),(xx+.001,.728,z-.002),(xx+.003,.728,z-.017),(xx+.002,.7268,z-.033)],
                   [.003,.002,.002,.00087],'water',6)
    a.finish()


def corner_blocks():
    # The old square corner blocks have lathe-cut eyes.
    a=Batch('Ogee collar blocks',.0024)
    b=Batch('Lathe turned rosettes')
    for j,x in enumerate([L-.04,R+.038]):
        z=T+.031
        a.box((x,J-.052,z),(.106,.052,.119),'shellac')
        a.box((x,J-.079,z),(.094,.012,.107),'worn')
        b.turn((x,J-.084,z),[(-.024,.0075),(-.023,.009),(-.019,.011),(-.011,.017),(-.008,.019),
                   (-.014,.025),(-.016,.03),(-.014,.034),(-.009,.036),(-.008,.041),(-.005,.044),(.002,.044)],'smoke',26,'Y')
        for d,w in [(.0135,.031),(.009,.036),(.012,.016)]:
            b.loop((x,J-.084-d,z),w,.00191,'worn',25,5,'Y')
        b.ball((x,J-.109,z),.0074,'or',12,6)
        for i in range(4):
            angle=tau*(i+.5)/4
            screw(b,x+.059*cos(angle),J-.085,z+.059*sin(angle),.00307,'iron')
    a.finish()
    b.finish()


def screw(a,x,y,z,rad=.0045,metal='or'):
    a.turn((x,y,z),[(-.0025,rad*.72),(-.001,rad),(0,rad)],metal,10,'Y')
    theta=rng.uniform(0,pi)
    a.box((x,y-.00258,z),(rad*1.46,.0006,rad*.291),'tar',Matrix.Rotation(theta,3,'Y'))


def old_fixes():
    # Cockbead on the rails. Interrupted where the rods travel. Scarf repair cut
    # out nearly to the putty and held with three generations of fasteners.
    a=Batch('Battered sash • nails, chips and splices')
    for l,r in [(L+.009,X-.034),(X+.032,R-.007)]:
        for k in [-1,1]:
            pts=[(l+t*(r-l),Y-.089+.0018*cos(13*t),Z+k*(.013+.0023*sin(5*t))) for t in np.linspace(0,1,29)]
            a.line(pts,.00315,'worn rails',7)
    for i,(x,z) in enumerate([(L+.021,Z-.122),(X-.014,1.284),(X+.017,2.019),
                              (X+.011,Z+.131),(L-.03,2.273),(R-.015,1.879)]):
        yy=Y-.113 if abs(x-X)<.03 else (J-.056 if x<L or x>R else Y-.084)
        for j in [-1,1]:
            scar(a,(x,yy,z+j*.015),.0064,.0097,'tar',.04*sin(i))
            scar(a,(x-.0012,yy-.00019,z+j*.0155),.0049,.0071,'worn')
            if j<0:
                a.cyl((x,yy-.0003,z+j*.015),.0036,.003,'iron',8,'Y')
            else:
                a.cyl((x,yy-.00076,z+j*.015),.0029,.0018,'tar',9,'Y')
        for j in range(3):
            u=rng.uniform(-.004,.004)
            a.line([(x+u,yy-.0004,z+.018),(x+u+.001,yy-.0005,z-.004),
                    (x+u-.002,yy-.0004,z-.041-rng.uniform(0,.032))],[.00071,.0014,.00024],'smoke',4)
    for i in range(40):
        x=rng.uniform(L+.011,R-.011)
        z=rng.choice([Z-.013,Z+.011])+rng.uniform(-.003,.003)
        scar(a,(x,Y-.09019,z),rng.uniform(.004,.026),rng.uniform(.0009,.0038),
             rng.choice(['worn','twine','smoke']),rng.uniform(-.093,.07))
    for i in range(29):
        z=rng.uniform(SILL+.082,T-.043)
        x=X+rng.choice([-.021,.019])
        scar(a,(x,Y-.11216,z),rng.uniform(.001,.0038),rng.uniform(.003,.024),rng.choice(['twine','smoke','shellac']),rng.uniform(-.096,.096))
    # Reinforcing band below a clumsy scarf joint in the old opening light.
    x=L-.035
    z=1.207
    y=J-.057
    for j in range(4):
        a.box((x+.005*j,y-.0012*j,z+.009*j),(.079-.011*j,.0028,.0091),
              'olive' if j!=3 else 'or')
    for k in [-1,1]:
        screw(a,x+k*.019,y-.0045,z+.012,.0041,'nickel' if k==1 else 'or')
    for i in range(13):
        x=rng.uniform(.818,2.189)
        screw(a,x,.7271,SILL-.021+rng.uniform(-.003,.003),rng.uniform(.002,.0043),rng.choice(['iron','worn','or']))
    a.finish()


def cracks():
    a=Batch('Aged plaster • hairline settlement and clipped cable')
    for x,z,sign in [(.776,2.726,1),(.762,.744,-1),(2.224,2.674,1),(2.216,.67,-1)]:
        for k in range(3):
            dx=x+rng.uniform(-.009,.009)
            path=[]
            for j in range(17):
                dx=max(WALL_L+.009,min(WALL_R-.006,dx+rng.uniform(-.011,.011)))
                path.append((dx,J-.0005,z+sign*(.012*j+rng.uniform(-.004,.004))))
            a.line(path,[.00152-.00007*j for j in range(17)],'flint',4)
    x=.779
    a.line([(x+.003*sin(t*11),J-.01,.034+t*2.936) for t in np.linspace(0,1,42)],.0061,'twine',8)
    for i in range(9):
        z=.135+.328*i+rng.uniform(-.037,.048)
        x1=x+.003*sin(11*z/2.94)
        a.line([(x1-.011,J,z),(x1-.007,J-.015,z),(x1,J-.019,z),(x1+.007,J-.014,z),
               (x1+.009,J,z)],.0023,'iron',6)
        screw(a,x1-.013,J-.003,z,.0034,'olive')
    a.finish()


def trapped_silk():
    # Broken traces of silk. Attached to the room
    # side of the joinery; only the thickened, dusty spots should catch the light.
    m=material('floss',(.733,.641,.482),.62,0,False)
    craft.principled(m).inputs['Alpha'].default_value=.49
    r=random.Random(SEED+7)
    a=Batch('Remnants of cobwebs')
    for x,z,sx,sz in [(X-.042,Z-.038,-1,-1),(X+.043,T-.064,1,-1),(L+.062,Z+.04,1,1)]:
        rays=[]
        hub=Vector((x+sx*.012,Y-.036,z+sz*.012))
        a.line([(x-sx*.004,Y-.026,z-sz*.004),hub],.00048,'floss',5,False)
        for i in range(6):
            ratio=i/5
            point=Vector((x+sx*.101*(1-ratio),Y-.044-r.uniform(0,.017),z+sz*.108*ratio))
            # The span is tethered to a rail on each end.
            if 0<i<5:point.z-=.008*sin(pi*ratio)
            pts=[hub.lerp(point,t)+Vector((0,-.004*sin(pi*t),-.003*sin(pi*t))) for t in np.linspace(0,1,8)]
            rays.append(pts)
            if i not in (1,4):
                a.line(pts,r.uniform(.00029,.00056),'floss',4,False)
        a.line([ray[-1] for ray in rays],.00051,'floss',4,False)
        for j in (2,4,5):
            a.line([ray[j] for ray in rays],.00037,'floss',4,False)
        for j in range(11):
            i=r.choice([0,2,3,5])
            p=r.choice(rays[i])
            a.ball(p,r.uniform(.00061,.00162),'floss',5,4)
    a.finish().visible_shadow=False


# Crémone and heating --------------------------------------------------


def fittings():
    # Finialled espagnolette whose upright shafts run to the sill and the top rail.
    a=Batch('Crémone • sliding rods')
    b=Batch('Crémone • stamped plates',.00125)
    y=Y-.122
    for z,h in [(1.221,.59),(1.988,.71),(2.472,.33)]:
        a.cyl((X,y,z),.0062,h,'olive',14)
    for i,z in enumerate([.977,1.334,1.789,2.257,2.563]):
        m='nickel' if i==1 else 'or'
        b.box((X,y+.009,z),(.044,.009,.029),m)
        a.turn((X,y-.001,z),[(-.022,.009),(-.019,.013),(-.016,.011),(.014,.011),(.017,.013),(.021,.010)],m,14)
        for k in [-1,1]:screw(a,X+.016*k,y+.004,z,.0037,'nickel' if i==1 else 'or')
    z=1.538
    b.box((X,y+.006,z),(.048,.018,.197),'olive')
    b.box((X,y-.004,z),(.038,.008,.163),'or')
    for i in [-1,1]:
        for dz in [.097,.071]:
            a.cyl((X,y+.004,z+i*dz),.023,.015,'or',18,'Y')
            screw(a,X,y-.005,z+i*dz,.005)
        a.turn((X,y-.003,z+i*.05),[(-.017,.013),(-.012,.017),(-.009,.014),(.009,.014),(.012,.017),(.017,.013)],'high')
    a.turn((X,y,z),[(-.069,.009),(-.065,.013),(-.057,.014),(-.053,.009),(-.042,.007),
                  (-.033,.012),(-.031,.017),(-.025,.021),(-.022,.026),(-.017,.032),(-.01,.031),(-.006,.021)],'or',24,'Y')
    for i in [-1,1]:
        if i==1:a.loop((X,y-.022,z),.023,.002,'high',22,5,'Y')
        # Pair of veined porcelain handles with brass beading.
        axis=Matrix.Rotation(i*pi/2+.31,3,'Y')
        a.turn((X,y-.061,z),[(.009,.008),(.017,.008),(.020,.011),(.024,.01),(.035,.008),(.059,.009),(.063,.012),(.068,.008)],'high',16,axis)
        a.turn((X,y-.061,z),[(.021,.011),(.028,.014),(.034,.016),(.048,.015),(.061,.012),(.064,.010)],'ivory',19,axis)
    a.ball((X,y-.061,z),.017,'or')
    screw(a,X,y-.078,z,.006)
    # Two handles, one to the left opening light, the other to the tall sash.
    for j,(x,zz,sgn) in enumerate([(X-.081,Z,-1),(X+.083,1.095,1)]):
        yy=Y-.091 if j==0 else Y-.066
        # The low handle mounts on the stile, up against the central post.
        if j:x=X+.039
        b.box((x,yy,zz),(.035,.014,.056),'nickel' if not j else 'or')
        for k in [-1,1]:screw(a,x,yy-.008,zz+k*.021,.0043)
        a.turn((x,yy,zz),[(-.044,.008),(-.039,.012),(-.024,.009),(-.019,.016),(-.009,.018),(-.006,.017)],'high',16,'Y')
        aa=.14 if j==0 else 1.1
        a.line([(x+sgn*r*cos(aa),yy-.04-r*.119,zz-r*sin(aa)) for r in [0,.025,.05,.068,.075]],
               [.008,.006,.007,.011,.009],'nickel' if not j else 'or',12)
        a.ball((x+sgn*.076*cos(aa),yy-.049,zz-.076*sin(aa)),.011,'high')
    # Bronze paumelles at each outer stile. One salvaged zinc fitting.
    for side,x in [(-1,L+.028),(1,R-.028)]:
        for i,z in enumerate([1.127,2.086,2.477]):
            m='nickel' if i==0 and side==-1 else 'or'
            y=Y-.079
            b.box((x+side*.009,y,z),(.044,.015,.082),m)
            for d in [-.019,.019]:
                a.turn((x,y-.013,z+d),[(-.019,.009),(-.017,.011),(.016,.011),(.018,.009)],m,12)
                screw(a,x+side*.021,y-.01,z+d,.0045,m)
                a.cyl((x,y-.013,z+d*2),.006,.017,m,12)
                a.ball((x,y-.013,z+d*2.55),.008,m,10,5)
    a.finish()
    b.finish()


def casting():
    # Chased rays and roped edges on the main cremone. Wear through to bright brass
    # where fingers catch, verdigris along the lower face.
    a=Batch('Stamped brass • chase and flutes')
    y,z=Y-.122,1.538
    for sign in [-1,1]:
        for i in range(7):
            th=pi/8*(i+1)
            p=(X+.014*cos(th),y-.0094,z+sign*(.075+.012*sin(th)))
            q=(X+.018*cos(th),y-.0055,z+sign*(.094+.018*sin(th)))
            a.line([p,q],[.00084,.00179],'high',6)
        a.loop((X,y-.006,z+sign*.097),.0195,.00154,'high',18,6,'Y')
        a.loop((X,y-.009,z+sign*.071),.008,.00146,'olive',12,6,'Y')
        a.line([(X+sign*.016,y-.0086,z-.061),(X+sign*.016,y-.0089,z+.061)],.00171,'high',6)
    for i in range(19):
        t=tau*i/19
        a.ball((X+.027*cos(t),y-.019,z+.027*sin(t)),.00237,'high' if i%3 else 'olive',8,4)
    for sign in [-1,1]:
        rot=Matrix.Rotation(sign*pi/2+.31,3,'Y')
        for h,d in [(.028,.0143),(.056,.0136)]:
            a.turn((X,y-.061,z),[(h-.00076,d),(h+.00076,d)],'cobalt',17,rot)
    a.finish()


def heat():
    a=Batch('Fonte de fer • thirteen double columns')
    b=Batch('Cast iron flanges, caps and spindles')
    y=.878
    dx=.084
    for i in range(FINS):
        x=C+(i-(FINS-1)/2)*dx
        m='ceramic' if i!=3 else 'old paint'
        for sig in (-1,1):
            yy=y+sig*.041
            a.turn((x,yy,0.),[(.118,.014),(.127,.024),(.15,.0325),(.184,.034),(.22,.026),
                       (.241,.022),(.602,.023),(.637,.03),(.666,.035),(.692,.031),(.711,.019),(.715,.006)],
                  m,12,fac=(1,1.28))
            # Ribbed lip and a narrow trapped groove on the front of the casting.
            if sig==-1:
                a.line([(x,yy-.036,.208),(x,yy-.030,.245),(x,yy-.031,.588),(x,yy-.039,.642)],.0048,m,7)
        for z in (.161,.666):
            a.turn((x,y,z),[(-.047,.025),(-.039,.026),(-.036,.039),(-.024,.043),
                       (.022,.043),(.036,.039),(.039,.028),(.046,.026)],m,12,'X',True,(1.55,1))
            b.cyl((x+.042,y,z),.028,.0039,'iron',12,'X')
        if i==1 or i==FINS-2:
            for k in [-1,1]:
                a.turn((x,y+k*.052,base.FLOOR),[(0,.032),(.005,.034),(.017,.031),(.026,.022),(.085,.016),(.153,.023)],m,12)
    a.finish()
    hot=Batch('Heating • supply and return')
    # Two manifolds. Bent copper runs descend into the wall behind each foot.
    for z in (.161,.666):
        hot.cyl((C,y,z),.022,dx*FINS+.058,'iron',16,'X')
    for side in [-1,1]:
        x=C+side*.655
        z=.666 if side==1 else .161
        for zz in [.161,.666]:
            b.cyl((C+side*.564,y,zz),.037,.027,'olive',6,'X')
            b.cyl((C+side*.561,y,zz),.039,.004,'or',16,'X')
        hot.line([(C+side*.566,y,z),(x-side*.022,y,z),(x-side*.007,y,z-.006),(x,y,z-.025),(x,y,.095),
                  (x,y+.006,.068),(x,y+.026,.053),(x,J+.015,.053)],.017,'wire',14)
        for h in [.099,z-.023]:
            hot.turn((x,y,h),[(-.016,.02),(-.014,.024),(.013,.024),(.016,.022)],'olive',12)
        hot.cyl((x,J-.01,.053),.04,.017,'iron',16,'Y')
        b.cyl((x,y,z),.025,.087,'or',16)
        b.turn((x,y,z),[(.03,.029),(.038,.029),(.043,.016),(.053,.011),(.062,.01)],'or',8)
        b.loop((x,y,z+.061),.038,.008,'wine' if side==1 else 'iron',23,7)
        for i in range(5):
            ang=tau*i/5
            b.line([(x,y,z+.055),(x+.037*cos(ang),y+.037*sin(ang),z+.061)],.004,'iron')
        b.cyl((x,y,z+.062),.011,.014,'nickel',6)
    b.cyl((C-.574,y,.691),.012,.063,'or',9)
    b.cyl((C-.574,y,.722),.018,.025,'olive',6)
    hot.cyl((C+.655,y,.34),.018,.22,'rust',14)
    hot.cyl((C+.655,(y+J)/2,.401),.011,J-y,'wire',12,'Y')
    hot.cyl((C+.655,.958,.401),.019,.023,'olive',9,'Y')
    for i in range(N_LEAKS):
        x=C+rng.choice([-6,-4,-2,2,4,5,6])*dx+rng.uniform(-.012,.012)
        z=rng.choice([.201,.632,.671])
        hot.line([(x,y-.081,z),(x+.002,y-.077,z-.027),(x-.001,y-.072,z-.068)],
                 [.007,.004,.0005],'rust',6)
    hot.finish()
    b.finish()


def radiator_detail():
    # Service risers, bolted stays and union nuts on the wall side of the heating.
    a=Batch('Pipework • packed glands, clips and condensate returns')
    for side,z in [(-1,.161),(1,.666)]:
        x=C+side*.655
        wall_x=C+side*.703
        a.line([(wall_x,.976,base.FLOOR),(wall_x,.976,z-.046),(wall_x,.975,z-.024),
                (wall_x-side*.006,.966,z-.009),(x+side*.014,.933,z),(x,.914,z),(x,.874,z)],
               .0121,'wire',14)
        a.turn((wall_x,.976,base.FLOOR),[(0,.036),(.005,.036),(.009,.025),(.014,.022),(.021,.017)],'iron',18)
        for level in [.075,z-.055]:
            a.cyl((wall_x,.976,level),.017,.019,'olive',8)
            a.cyl((wall_x,.976,level+.009),.018,.004,'or',14)
            a.cyl((wall_x,1.004,level),.0038,.056,'iron',8,'Y')
        for d in [.42,.56]:
            xx=C+side*d
            a.line([(xx,1.042,.542),(xx,.956,.542),(xx,.928,.526),(xx,.926,.482)],
                   .0079,'iron',9)
            a.cyl((xx,1.033,.539),.029,.016,'iron',16,'Y')
        for j in range(4):
            a.cyl((x,.878,z+.011+j*.004),.0268,.0018,'olive',17)
    for i in range(FINS):
        x=C+(i-(FINS-1)/2)*.084
        for side,z in [(1,.557),(-1,.294)]:
            # A raised leaf scroll on the front of each mould.
            for j in [-1,1]:
                a.line([(x,.802,z),(x+j*.009,.807,z+side*.013),
                        (x+j*.016,.812,z+side*.033),(x+j*.011,.805,z+side*.052),
                        (x,.801,z+side*.061)],[.003,.004,.003,.003,.0018],'ceramic',6)
    a.finish()



# Net curtain and pull -------------------------------------------------


def curtain_rod():
    a=Batch('Brass traverse rod • missing three rings')
    y,z=POLE_Y,POLE_Z
    a.cyl((C,y,z),.0105,1.373,'olive',20,'X')
    for sign in [-1,1]:
        x=C+sign*.651
        a.turn((x,y,z),[(-.020,.013),(-.016,.018),(-.008,.016),(.011,.016),(.013,.019),(.017,.018),(.019,.014)],'or',18,'X')
        a.ball((C+sign*.699,y,z),.026,'or',16,8,(.87,.87),'X')
        a.cyl((x,(J+y)/2,z),.008,J-y,'olive',15,'Y')
        a.turn((x,J,z),[(-.038,.010),(-.022,.014),(-.013,.026),(-.011,.034),(-.005,.037),(0,.036)],'or',18,'Y')
        a.line([(x,J,z-.049),(x,J-.064,z-.015),(x,J-.109,z)],.004,'olive')
    for i in range(RINGS):
        if i in MISSING:continue
        u=i/(RINGS-1)
        x=CLOTH_LEFT+(CLOTH_RIGHT-CLOTH_LEFT)*u
        a.loop((x,y,z-.010),.022,.0027,'or',18,6,'X',1.17)
        a.loop((x,y,z-.040),.0058,.0015,'high',10,5,'Y',1.47)
        a.cyl((x,y,HEAD-.004),.0039,.018,'or',9,'Y')
    a.finish()


def lace_material():
    # A drawn filet lace repeat. The flowers, pairs of opposing leaves, picots, mended
    # squares and gauze are generated in rest UVs. Do not use world projection.
    w,h=640,1408
    u,v=np.meshgrid((np.arange(w,dtype=np.float32)+.5)/w,(np.arange(h,dtype=np.float32)+.5)/h)
    rs=np.random.default_rng(SEED+89)
    # Stretch the openwork on the bias away from the missing rings.
    warp=broken_cloud(rs,h,w,102,81)
    neve=broken_cloud(rs,h,w,21,19)
    slub=broken_cloud(rs,h,w,5,3)
    s=u*4.7+.075*warp+.017*neve+.055*np.sin(v*11-7*u)
    t=v*8.64+.071*np.sin(13*u+7*v)+.09*warp+.015*neve
    def wrap(x):
        return (x+.5)%1.-.5
    def outline(x,width,blur=.008):
        return np.clip((width+blur-np.abs(x))/blur,0.,1.)
    def disk(x,y,rx,ry):
        return np.clip((1.04-(x/rx)**2-(y/ry)**2)*7.,0,1)
    # Distorted mesh on the bias.
    net=outline(wrap((s+t+.009*np.sin(t*46))*16),.062,.12)
    net+=outline(wrap((s-t+.006*np.sin(s*35))*15),.068,.12)
    lace=.081+.26*np.minimum(net,1.)
    vine=wrap(s-.4-.156*np.sin(t*tau))
    mask=outline(vine,.012)
    for j in [-1,1]:
        stem=wrap(s-.4-j*.16)
        q=wrap(t-.25*j)
        tier=np.floor(t-.25*j+.5)+np.floor(s-.4-j*.16+.5)
        odd=(tier%3==0)
        scalloped=(tier%3==1)
        a0=np.arctan2(q,stem)+.35*tier
        rho=np.hypot(stem,q)
        radius=.182+np.where(scalloped,.014*np.cos(6*a0),.004*np.cos(11*a0))
        mask=np.maximum(mask,outline(rho-radius,.008))
        mask=np.maximum(mask,disk(rho-radius,wrap(a0*14/tau),.018,.117))
        petals=np.where(odd,5.,np.where(scalloped,6.,8.))
        theta=wrap(a0*petals/tau)*tau/petals
        x=rho*np.cos(theta)
        y=rho*np.sin(theta)
        mask=np.maximum(mask,disk(x-.098,y,.071,.028+.016*odd)-.61*disk(x-.102,y,.032,.011))
        mask=np.maximum(mask,disk(stem,q,.045,.045)-.63*disk(stem,q,.021,.021))
        dx=wrap(s-.4-j*.126)
        dy=wrap(t-.001-.029*j)
        mask=np.maximum(mask,disk(dx+dy*.9,dy-dx*.46,.141,.036))
    mask=np.maximum(mask,disk(wrap(s*2-.66),wrap(t*2),.051,.051))
    # The denser border has open eyelets along the selvedge and a repeated ogee.
    x=np.minimum(u,1-u)
    border=np.maximum(outline(x-.016,.008),outline(x-.121,.004))
    border=np.maximum(border,outline(x-.074-.032*np.cos(tau*v*18+.37*warp),.006))
    border=np.maximum(border,disk(x-.061,wrap(v*18-.5),.021,.15)-.91*disk(x-.061,wrap(v*18-.5),.011,.082))
    border=np.maximum(border,outline(v-.037,.002))
    border=np.maximum(border,outline(v-.011,.003))
    border=np.maximum(border,outline(v-.052-.012*np.cos(tau*u*11),.003))
    border=np.maximum(border,outline(v-.991,.011))
    a=np.maximum(.91*border,np.maximum(lace,(.737+.13*warp)*mask))
    for px,py in REPAIRS:
        dx=u-px
        dy=v-py+.061*dx
        m=np.maximum(abs(dx)/.069,abs(dy)/.029)
        a=np.where(m<1,np.maximum(a,.455+.167*net),a)
        a=np.maximum(a,outline(m-.9,.05,.055))
        a=np.maximum(a,outline(m-1.02,.06,.05)*outline(wrap(dx*69+dy*128),.22,.04))
    # Thread ties, bars and open diamonds in the foot.
    hem=np.minimum(1.,np.maximum(0.,(v-.012)*112))*np.clip((.054-v)*140,0,1)
    diamonds=np.abs(wrap(u*24))+.5*np.abs((v-.033)/.024)
    hem_pattern=outline(diamonds-.412,.043,.023)
    a=np.maximum(a,.931*hem*hem_pattern)
    a=np.maximum(a,.894*hem*disk(wrap(u*24),v-.033,.058,.00355))
    # Runs in the cotton net, still bridged by a few intact threads.
    for px,py,rx,ry in [(.032,.344,.039,.019),(.392,.043,.051,.034),(.268,.713,.023,.009)]:
        edge=np.hypot((u-px+.29*(v-py))/rx,(v-py)/ry)+.173*neve+.106*slub
        a=np.where(edge<1,a*(.031+.76*outline(wrap(v*187+u*3),.047)),a)
        a=np.maximum(a,.76*outline(edge-1.15,.059,.1))
    grain=np.random.default_rng(SEED+9).uniform(-.063,.058,a.shape)
    # Stained cotton where the hem has brushed the damp sill.
    damp=np.clip(1.-v*5.35+.19*warp,0,1)
    stain=np.clip(.08+.075*warp+.031*slub+damp*(.47+.24*neve+.15*warp)+
                  .28*np.clip(neve+slub-.89,0.,1.)+.061*grain,0,1)
    a*=.94+.046*np.sin(330*u+54*v)*np.cos(670*v)+grain
    # Faint darned run a few fingers up from the old tobacco stain.
    a=np.maximum(a,outline(u-.254+.004*np.sin(v*84),.002,.001)*np.maximum(0,1-abs(v-.13)*10)*.817)
    image=bpy.data.images.new(P+'Dentelle • jonquilles',width=w,height=h,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(np.stack((a,stain,a,u*0+1),axis=-1).astype(np.float32).ravel())
    image.update()
    image.pack()
    m=material('net',(.84,.726,.527),.83,0,False)
    t=m.node_tree
    n=t.nodes.new
    link=t.links.new
    im=n('ShaderNodeTexImage')
    im.image=image
    im.extension='EXTEND'
    channels=n('ShaderNodeSeparateColor')
    link(im.outputs[0],channels.inputs[0])
    alpha,soil,_=channels.outputs
    p=craft.principled(m)
    p.inputs['Sheen Weight'].default_value=.43
    dye=craft._mix_color(t,soil,(.863,.783,.626),(.103,.094,.068))
    link(dye,p.inputs['Base Color'])
    bump=n('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.17
    bump.inputs['Distance'].default_value=.00127
    link(alpha,bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    tr=n('ShaderNodeBsdfTranslucent')
    thread_color=craft._mix_color(t,soil,(.949,.904,.768),(.067,.059,.051))
    link(thread_color,tr.inputs['Color'])
    link(bump.outputs[0],tr.inputs['Normal'])
    two=n('ShaderNodeMixShader')
    two.inputs[0].default_value=.592
    link(p.outputs[0],two.inputs[1])
    link(tr.outputs[0],two.inputs[2])
    mix=n('ShaderNodeMixShader')
    link(alpha,mix.inputs[0])
    link(n('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
    link(two.outputs[0],mix.inputs[2])
    link(mix.outputs[0],t.nodes.get('Material Output').inputs[0])


def curtain_coords(uv,f):
    # Pin the gathered head, let lower folds lag and fan towards the room.
    u,v,d=uv.T
    sn,cs=np.sin,np.cos
    k=1-v
    gust=sn(tau*f/116-1.53*k+.8)
    breeze=sn(tau*f/62-3.1*k+.7+1.5*u)
    p=tau*(6.07*u+.18*sn(11*u+2.6*k)+.092*sn(18*u-3.4*k)+.084*sn(9*k+6*u))
    p+=k*(.76*gust+.41*breeze)
    width=(CLOTH_RIGHT-CLOTH_LEFT)+k*.048
    am=(.044+.021*sn(u*8-4*k)+.012*k+.006*k*breeze+.011*sn(19*u+4*k))*np.minimum(1,k*17)
    scallop=(.5+.5*cs(11*tau*u))**.49
    x=CLOTH_LEFT+width*u-.055*k
    x+=k*(1-.81*u)*(.054*gust+.029*breeze-.036)
    x+=.0039*sn(p+.43)*k*(1-.79*np.exp(-u*13))+.007*sn(v*21-10*u)*k
    x+=(.002+.004*sn(13*k)**2)*cs(v*tau*18)*np.exp(-u*9)*np.minimum(1,k*15)
    # The far selvedge snags on a ring, raising one side of the foot.
    gather=np.exp(-((u-.83)/.19)**2)
    x+=.035*k*sn(k*5.4)*gather
    z_bias=k**1.63*(.078*gather-.021*sn(u*9)+.016*sn(17*u+1.84)+.012*sn(tau*f/73+8*u))
    y=POLE_Y+am*(sn(p)+.168*sn(2*p+.74))
    y+=k*(-.052+.033*breeze+.039*gust-.032*sn(k*4.3))
    y+=d
    z=HEAD-k*1.716+z_bias+.009*cs(10*pi*u)*k+.009*sn(5*u+7*k)*k
    z+=k*k*(.027*scallop**2*(1-.86*np.exp(-u*16))+.018*(1-u)*(-gust-.22*breeze)+.021*cs(2*p+.65)*k*.195)
    # A stronger draught passes diagonally down the hanging length. The weighted
    # hem gets there last and lifts a little, just above the apothecary bottle.
    front=np.exp(-((f-32-29*k+7*u)/19.8)**2)
    displacement=(.088*np.maximum(sn(pi*k),0)**1.28+.026*k)*front
    x-=displacement*(1-.49*u)
    y-=.12*displacement*cs(7*u-4*k)
    z+=front*(.014*k+.038*k**4)*(1-.67*u)
    # Three torn-out rings. Shallow catenaries across their gaps.
    for i in MISSING:
        z-=.018*np.exp(-((u-i/16.)/.036)**2-k*17)
    return np.column_stack((x,y,z))


def net_curtain():
    lace_material()
    a=Batch('Dentelle • voile repris')
    a.panel([[(i/CLOTH_U,j/CLOTH_V,0.) for i in range(CLOTH_U+1)] for j in range(CLOTH_V+1)],'net')
    for u in (0.,1.):
        a.panel([[(u+(1-2*u)*h,j/CLOTH_V,-.0006) for h in (0.,.008)] for j in range(CLOTH_V+1)],'ivory')
    a.panel([[(i/CLOTH_U,v,-.0007) for i in range(CLOTH_U+1)] for v in (0.,.0023)],'twine')
    for i in range(71):
        u=(i+rng.random())/71
        length=rng.uniform(.001,.011)
        a.panel([[(u+du-.0018*j,-j*length,-.001) for du in (0.,.0028)] for j in [0.,.48,1.]],rng.choice(['ivory','twine']))
    # Open picots and a few unravelled ones. The entire border uses the same
    # cloth coordinates as the ground so nothing separates in the draught.
    local=random.Random(SEED+21)
    for i in range(52):
        if i in (7,26,27,43):continue
        u=(i+.5)/52
        width=local.uniform(.0065,.0098)
        depth=local.uniform(.004,.0082)
        a.panel([[(u+(width+rad)*cos(t),.0013+(depth+rad*.47)*sin(t),-.0012)
                  for rad in (-.00125,.00125)] for t in np.linspace(pi,2*pi,9)],'ivory')
    for i in range(BORDER_LOOPS):
        v=(i+.5)/BORDER_LOOPS
        d=local.uniform(.008,.016)
        a.panel([[(-.001+(d+q)*cos(t),v+.008*sin(t),-.001)
                  for q in (-.0014,.0015)] for t in np.linspace(pi*.5,1.5*pi,10)],'ivory')
    # Off-colour hand overcasting around two patches.
    for u0,v0 in REPAIRS:
        for i in range(36):
            a0=i/36*tau
            x=cos(a0)/max(abs(cos(a0)),abs(sin(a0)))
            y=sin(a0)/max(abs(cos(a0)),abs(sin(a0)))
            u,v=u0+.066*x,v0+.027*y-.0041*x
            a.panel([[(u+x*r*.012+.0022*j,v+y*r*.0046+.00076*j,-.0012)
                    for j in (-1,1)] for r in (-1,0,1)],local.choice(['twine','chalk','ivory']))
    uv=np.array(a.v)
    a.v=curtain_coords(uv,1).tolist()
    o=a.finish()
    layer=o.data.uv_layers.new(name='Warp & weft')
    layer.data.foreach_set('uv',uv[np.array(a.f).ravel(),:2].astype(np.float32).ravel())
    shape_animation(o,[(f,curtain_coords(uv,f)) for f in range(-3,126,3)],'Courant d’air')


def pulley():
    a=Batch('Traverse • brass runner cord and wheel')
    x,y,z=L+.137,POLE_Y-.004,POLE_Z
    a.turn((x,y,z-.021),[(-.010,.014),(-.008,.017),(-.005,.018),(-.003,.012),
            (.003,.012),(.006,.018),(.009,.017),(.011,.015)],'or',14,'Y')
    screw(a,x,y-.0105,z-.021,.006,'nickel')
    for i in [-1,1]:
        a.line([(x+i*.003,y-.026,z-.021),(x+i*.003,y-.025,z+.006),(x+i*.003,y,z+.013),(x+i*.003,y+.017,z+.008),
                (x+i*.041,y+.016,z-.011)],.0031,'olive',8)
        a.line([(x+(1.891-x)*t,y+.031,z-.018+i*.007-.026*sin(pi*t)+.003*sin(2*pi*t)) for t in np.linspace(0,1,27)],.0018,'twine',7)
    for j in range(13):
        ang=tau*j/13
        a.cyl((x+.013*cos(ang),y-.011,z-.021+.013*sin(ang)),.0019,.0032,'flint',7,'Y')
    a.finish()


def pull_cord():
    a=Batch('Gland • silk and wire')
    y,z=POLE_Y-.004,POLE_Z
    x=L+.137
    a.loop((x,y,z-.006),.017,.0029,'or',16,6,'X')
    a.finish()
    a=Batch('Cordon • pendulum')
    z-=.021
    for sign in [-1,1]:
        pts=[(x+sign*(.005+.006*sin(t*pi)),y+.006*sin(t*pi)*sign,z-.772*t) for t in np.linspace(0,1,14)]
        a.line(pts,.002,'twine',7)
    c=z-.772
    a.turn((x,y,c),[(-.112,.026),(-.088,.017),(-.055,.011),(-.036,.014),(-.031,.008),(-.021,.008),
                   (-.014,.016),(-.006,.017),(.006,.013),(.010,.007),(.021,.005)],'wine',16)
    for h,r in [(-.04,.015),(-.032,.013),(-.016,.014),(.005,.014)]:
        a.loop((x,y,c+h),r,.0025,'or',16,6)
    for i in range(TASSEL_CORE):
        ang=tau*i/TASSEL_CORE
        a.line([(x+rad*cos(ang+dz),y+rad*sin(ang+dz),c+dz) for dz,rad in
                [(-.04,.014),(-.056,.013),(-.083,.018),(rng.uniform(-.137,-.108),rng.uniform(.022,.032))]],
               .0018,rng.choice(['twine','wine','wine','ochre']),5)
    backlit('milk silk',(.77,.53,.217),.44,.39)
    cord_braids(a,x,y,c)
    tassel_threads(a,x,y,c)
    o=a.finish((x,y,z))
    flex_threads(a,o,x,y,z)
    for f in range(-4,129,4):
        key(o,'rotation_euler',f,(.029*sin(f*tau/51+.92),.022+.061*sin(f*tau/47)+.017*cos(f*tau/84),.126*sin(f*tau/80)))


def tassel_threads(a,x,y,c):
    r=random.Random(SEED+900)
    for i in range(TASSEL_THREADS):
        theta=tau*i/TASSEL_THREADS
        length=r.uniform(.066,.103)
        spread=r.uniform(.009,.023)
        lean=r.uniform(-.24,.29)
        points=[]
        for t in np.linspace(0,1,8):
            phi=theta+lean*t+.022*sin(21*t+i)
            rad=.013+spread*t*t+.0016*sin(7*t+theta)
            points.append((x+rad*cos(phi),y+rad*sin(phi),c-.039-t*length))
        a.line(points,r.uniform(.00058,.00166),r.choice(['wine','wine','wire','milk silk','twine']),5)
        if i%5==0:
            a.ball(points[-1],.00224,'or',7,4)
    for i in range(15):
        phi=tau*i/15
        a.line([(x+rad*cos(phi+h*36),y+rad*sin(phi+h*36),c+h) for h,rad in
                [(-.015,.016),(-.011,.017),(-.006,.0174),(.002,.0158),(.006,.0138)]],.00134,'twine' if i%3 else 'high',5)
    for i in range(3):
        a.loop((x,y,c-.048-.003*i),.0131,.0015,'twine',19,6)


def flex_threads(a,ob,x,y,z):
    v=np.asarray(a.v)-np.array((x,y,z))
    u,w,h=v.T
    f=-(h+.815)/.086
    k=np.clip(f,0,1.21)**1.74
    poses=[]
    for frame in range(-4,128,4):
        dx=k*(.008*sin(frame*tau/47-1.09)+.003*np.sin(frame*tau/25+56*u))
        dy=k*.004*np.cos(frame*tau/33+31*w)
        dz=k*.0019*np.cos(frame*tau/21+45*w)
        poses.append((frame,v+np.column_stack((dx,dy,dz))))
    shape_animation(ob,poses,'Silk fringe')


# The windowsill -------------------------------------------------------


def draught():
    a=Batch('Draught sausages • ticking')
    for i,(l,r) in enumerate([(.911,1.318),(1.336,2.096)]):
        w=r-l
        m='twine' if i==0 else 'wine'
        pts=[]
        radii=[]
        for j in range(29):
            t=j/28
            x=l+t*w
            pts.append((x,.963+.004*sin(t*8+i),SILL+.026+.004*cos(t*15+i)))
            radii.append(.031*(1+.09*sin(t*23+i))*min(1,.32+12*t,.32+14*(1-t)))
        a.line(pts,radii,m,16)
        a.line([(x,y-.024,z+.016) for x,y,z in pts],.0019,'twine',6)
        for j in [1,2,4,21,24,26,27]:
            a.loop(pts[j],radii[j],.0019,'ivory' if i==0 else 'twine',16,5,'X')
        for j in [0,-1]:
            x,y,z=pts[j]
            a.loop((x,y,z),.012,.003,'twine',12,5,'X')
    a.finish()


def windings():
    a=Batch('Mercerie • skeins and bobbins')
    for i,(x,y,r,h,m) in enumerate(SPOOLS):
        p=(x,y,SILL-.0005)
        a.turn(p,[(0,r*.91),(.002,r),(.007,r),(.009,r*.65),(h-.01,r*.65),(h-.007,r),(h-.002,r),(h,r*.88)],
               'worn' if i%3!=1 else 'shellac',16)
        a.cyl((x,y,SILL+h),r*.61,.0013,'old putty',16)
        a.cyl((x,y,SILL+h+.0007),r*.21,.001,'tar',12)
        n=rng.randint(6,14)
        a.turn(p,[(.0085+j*(h-.0175)/n,r*rng.uniform(.766,.911)) for j in range(n+1)],m,16)
        for j in range(3):
            a.loop((x,y,SILL+rng.uniform(.012,h-.012)),r*.87,.00115,m,18,5)
    x,y,r,h,m=SPOOLS[2]
    a.line([(x-r,y,SILL+.039),(x-.021,y-.017,SILL+.022),(x-.04,.735,SILL+.001),
            (x-.046,.724,SILL-.012),(x-.071,.721,SILL-.118),(x-.046,.74,SILL-.155)],.00089,m,5)
    a.finish()


def band(a,x,y,z,r,h,m,angle,arc):
    a.panel([[(x+sin(t)*r,y-cos(t)*r,z+v) for t in np.linspace(angle-arc,angle+arc,14)] for v in [-h/2,h/2]],m)


def tins():
    a=Batch('Tins of pastelettes and mainsprings')
    for i,(x,y,r,h,m) in enumerate(CANS):
        a.turn((x,y,SILL),[(0,r-.003),(.002,r),(.005,r),(.007,r-.002),(h-.011,r-.002),
                   (h-.009,r),(h-.003,r),(h,r-.002)],m,22)
        for dz in (.003,h-.012,h-.002):
            a.loop((x,y,SILL+dz),r-.0007,.0017,'or' if i%2 else 'nickel',22,5)
        a.cyl((x,y,SILL+h),r*.817,.0017,'old putty',21)
        a.loop((x,y,SILL+h+.0008),r*.74,.001,m,19,5)
        angle=rng.uniform(-1.006,.412)
        band(a,x,y,SILL+h*.44,r-.0017,h*.423,'ivory',angle,1.175)
        for j in [-.12,0,.12]:
            band(a,x,y,SILL+h*(.44+j),r-.0011,h*.041,'smoke',angle,rng.uniform(.287,1.011))
    a.finish()


def apothecary():
    for m,c in [('bottle',(.084,.29,.182)),('amber',(.34,.093,.029))]:
        a=material(m,c,.17,.15)
        p=craft.principled(a)
        p.inputs['Transmission Weight'].default_value=.47
        p.inputs['Coat Weight'].default_value=.38
    a=Batch('Aqua vitae, shellac, and cut glass vase')
    for i,(x,y,r,h,m) in enumerate(BOTTLES):
        p=(x,y,SILL)
        stations=[(0,.82),(.016,.94),(.036,1),(.077,.98),(.633,.967),(.69,.942),(.746,.79),(.801,.438),
                   (.846,.405),(.929,.404),(.939,.502),(.981,.502),(1,.428)]
        a.turn(p,[(u*h,v*r) for u,v in stations],m,24,caps=i!=0)
        if i==0:
            a.loop((x,y,SILL+h-.001),r*.431,.0019,'bottle',22,6)
            for u in [.407,.528]:
                a.loop((x,y,SILL+h*u),r*.968,.0013,'old putty',26,6)
            for j in range(12):
                ang=tau*j/12
                a.line([(x+.98*r*cos(ang),y+.98*r*sin(ang),SILL+h*u) for u in [.079,.412,.618]],.002,m,6)
        else:
            a.turn((x,y,SILL+h),[(-.001,r*.342),(.01,r*.389),(.011,r*.417)],'twine' if i!=2 else 'iron',12)
            angle=rng.uniform(-1.146,.023)
            band(a,x,y,SILL+h*.364,r*.982,h*.353,'old putty',angle,1.475)
            for j in range(4):
                band(a,x,y,SILL+h*(.26+.061*j),r*.99,h*(.039 if j==1 else .014),'wine' if j==1 else 'smoke',angle,rng.uniform(.42,1.02))
    # A few discarded fine camel-hair brushes being soaked.
    for i in range(4):
        x,y,r,h,m=BOTTLES[0]
        ang=tau*(i/4+.046)
        ht=rng.uniform(.091,.204)
        p=Vector((x,y,SILL+h))+Vector((.007*cos(ang),.007*sin(ang),-.027))
        d=Vector((cos(ang)*.18,sin(ang)*.18,1.))
        a.line([p,p+d*ht],[.0039,.0047],rng.choice(['shellac','ochre','tar']),8)
        a.line([p+d*(ht-.005),p+d*(ht+.03)],.00487,'nickel',9)
        a.line([p+d*(ht+.029),p+d*(ht+.041),p+d*(ht+.058)],[.0039,.0047,.00038],'umber',9)
    a.finish()


def post():
    a=Batch('Letters waiting for the morning')
    # Half standing against the inside of the rail. Their lower edges sit on the sill.
    for i,(x,y,w,h,angle,slope) in enumerate([(1.438,.882,.143,.119,.074,.864),
           (1.422,.859,.139,.108,-.085,.895),(1.418,.822,.153,.097,.055,1.01)]):
        def pt(u,v,d=0):
            X=(u-.5)*w
            curl=(.009*sin(u*9+.3)*(.38+v)+.013*(1-v)*u**3) if i==2 else .001*sin(u*8)
            Y=v*h*slope+curl+d
            return x+X*cos(angle)-Y*sin(angle),y+Y*cos(angle)+X*sin(angle),SILL+v*(h+.006*sin(6*u+i))
        for d in [0.,.002]:
            a.panel([[pt(j/20,k/8,d) for j in range(21)] for k in range(9)],['old putty','chalk','ivory'][i])
        a.panel([[pt(j/20,1,d) for j in range(21)] for d in [0,.002]],'old putty')
        a.panel([[pt(u,v,-.0006) for u in np.linspace(.795,.947,4)] for v in [.69,.92]],'wine')
        for k in range(3):
            a.line([pt(u,.7-.119*k+.018*sin(131*u+k),-.0015) for u in np.linspace(.255,rng.uniform(.47,.707),18)],.00089,'iron',4)
        a.line([pt(.79+.084*cos(u),.776+.125*sin(u),-.0018) for u in np.linspace(0,tau,18)],.0007,'iron',4)
    a.finish()


def letter_rack():
    # Slightly bent hoops soldered to a shallow plate. They carry the resting envelopes.
    a=Batch('Porte-lettres • wire arches')
    for i,(y,h) in enumerate([(.797,.038),(.900,.061),(.913,.108)]):
        x=1.419
        pts=[]
        for j in range(23):
            t=j*pi/22
            pts.append((x-.071*cos(t)+.004*i,y+h*.959*sin(t)+.005*sin(2*t+i),
                        SILL+.001+h*sin(t)))
        a.line(pts,.00259,'or' if i!=1 else 'olive',7)
        for p in (pts[0],pts[-1]):
            a.cyl(p,.006,.009,'olive',9)
    for x in (1.348,1.495):
        a.line([(x,.781,SILL+.002),(x,.916,SILL+.002)],.0024,'olive',6)
    a.finish()


def dropped_spool():
    a=Batch('Unspooling • scarlet silk and cardboard')
    x,y,z=1.779,.848,SILL+.024
    rot=Matrix.Rotation(-.34,3,'Z')@Matrix.Rotation(pi/2,3,'Y')
    a.turn((x,y,z),[(-.033,.021),(-.031,.024),(-.025,.024),(-.024,.012),
                     (.024,.012),(.025,.023),(.029,.024),(.032,.021)],'worn',19,rot)
    a.turn((x,y,z),[(-.024+.048*i/21,rng.uniform(.0187,.0216)) for i in range(22)],'wine',19,rot)
    a.turn((x,y,z),[(-.034,.017),(-.032,.018)],'ivory',17,rot)
    a.turn((x,y,z),[(-.035,.006),(-.034,.006)],'tar',12,rot)
    a.turn((x,y,z),[(-.0348,.011),(-.034,.011)],'wine',15,rot)
    for i in range(6):
        angle=tau*i/6
        a.line([Vector((x,y,z))+rot@Vector((.011*cos(angle),.011*sin(angle),-.0348)),
                Vector((x,y,z))+rot@Vector((.016*cos(angle),.016*sin(angle),-.0348))],.0012,'or',5)
    a.line([(1.774,.831,z+.013),(1.769,.827,z),(1.761,.813,SILL+.002),(1.751,.789,SILL+.001),
            (1.758,.762,SILL+.001),(1.788,.756,SILL+.001),(1.803,.77,SILL+.001),(1.778,.793,SILL+.0028),
            (1.756,.776,SILL+.0028),(1.756,.741,SILL+.001),(1.76,.731,SILL-.002),
            (1.762,.725,SILL-.017),(1.762,.721,SILL-.045),(1.777,.728,SILL-.069),(1.766,.733,SILL-.088)],
            .0013,'wine',6)
    for x,y,rad in [(1.862,.777,.009), (1.919,.757,.0086), (1.896,.749,.011), (2.097,.807,.009)]:
        a.cyl((x,y,SILL+.0016),rad,.0032,'or',13)
        a.loop((x,y,SILL+.0032),rad*.82,.0006,'high',12,5)
        a.cyl((x,y,SILL+.0031),rad*.28,.0011,'tar',8)
    # A champagne cork with two scoring needles left in it.
    p=Vector((1.899,.779,SILL+.013))
    rot=Matrix.Rotation(.3,3,'Z')@Matrix.Rotation(pi/2,3,'X')
    a.turn(p,[(-.014,.011),(-.013,.013),(.016,.012),(.017,.011)],'twine',12,rot)
    for j in [-1,1]:
        q=p+Vector((j*.019,.006,.059+j*.006))
        a.line([p,q],.00119,'nickel',5)
        a.ball(q,.0038,'wine' if j==1 else 'ivory',8,5)
    a.finish()


def tin_stack():
    a=Batch('Spare silk labels and loose lid')
    # Two spare labels under a tilted lid on the navy tin.
    x,y,r,h,m=CANS[2]
    for i in range(3):
        a.box((x+.006-.003*i,y-.013+i*.005,SILL+h+.00225+.00127*i),(.087,.058,.0013),
              ['ivory','clay','chalk'][i],[-.186,.276,-.318][i])
    z=SILL+h+.0054
    a.turn((x+.009,y,z),[(0,.035),(.001,.036),(.003,.036),(.014,.035),(.015,.034),(.014,.032),(.003,.032)],
           'sage',22)
    a.loop((x+.009,y,z+.0145),.034,.0013,'nickel',19,6)
    for i in range(6):
        phi=tau*i/6
        p=(x+.009+.02*cos(phi),y+.02*sin(phi),z+.0062)
        a.cyl(p,.0065,.008,'or',11)
        a.cyl((p[0],p[1],p[2]+.005),.0029,.003,'iron',8)
    a.finish()


def flotsam():
    a=Batch('Debris • fallen petals, soil, seeds')
    r=random.Random(GARDEN_SEED+647)
    for j in range(FALLEN_PETALS):
        x,y,z=r.uniform(1.492,1.702),r.uniform(.734,.767),SILL+.002
        if math.hypot(x-1.583,y-.824)<.084: x=1.49+r.uniform(-.028,0)
        phi=r.uniform(0,tau)
        d=r.uniform(.007,.014)
        a.panel([[(x+d*(cos(phi)*j-sin(phi)*k),y+d*(sin(phi)*j+cos(phi)*k),
                   z+d*(.19*k*k+.125*j*j)) for k in (-w,0,w)]
                  for j,w in [(-.51,.084),(-.032,.41),(.46,.29),(.65,.043)]],r.choice(['wine','dry','rose','vermilion']))
    for i in range(SOIL):
        x,y=r.uniform(.848,2.128),r.uniform(.733,.768)
        a.ball((x,y,SILL+.001),r.uniform(.00077,.00328),r.choice(['tar','dry','twine','ochre']),6,4)
    a.finish()


def wear_marks():
    a=Batch('Heel marks and water rings')
    r=random.Random(1952+SEED)
    for i,(x,y,rad) in enumerate([(1.734,.82,.05),(1.219,.86,.043),(1.919,.801,.049),(.969,.829,.084)]):
        for j in range(4):
            th=r.uniform(0,tau)
            d=r.uniform(.5,2.35)
            p=[(x+rad*cos(th+k*d/13),y+rad*sin(th+k*d/13),SILL+.00038) for k in range(14)]
            a.line(p,r.uniform(.00095,.00191),'water' if j%3 else 'smoke',5,False)
    for i in range(63):
        x=r.uniform(.828,2.146)
        y=r.uniform(.738,.767)
        z=SILL+.00018
        scar(a,(x,y,z),r.uniform(.001,.028),r.uniform(.0006,.0022),
             r.choice(['smoke','worn rails','old putty','tar']),r.uniform(-.23,.23),True)
    a.finish()


# Plants and their movement --------------------------------------------


def plant_palette():
    for name,c in [('apple',(.147,.264,.049)),('jade',(.046,.122,.032)),('vermilion',(.583,.038,.029)),
           ('rose',(.732,.091,.071)),('pith',(.531,.553,.188)),('moss',(.076,.105,.021)),
           ('straw',(.353,.166,.036)),('dry',(.177,.066,.02))]:
        m=material(name,c,.59)
        t=m.node_tree
        p=craft.principled(m)
        q=t.nodes.new('ShaderNodeBsdfTranslucent')
        # Patches of mottled chlorosis and bruising are visible from both sides.
        flower=name in ('rose','vermilion')
        source=craft._source(t,p.inputs['Base Color'])
        stain=craft._noise(t,118. if flower else 77.,3.1,seed=6.,rough=.63).outputs[0]
        mark=craft._math(t,'MULTIPLY',craft._math(t,'SUBTRACT',stain,.542),7.1,True)
        mottled=craft._mix_color(t,mark,source,(.351,.014,.028) if flower else (.311,.151,.024))
        t.links.new(mottled,p.inputs['Base Color'])
        light=craft._mix_color(t,mark,tuple(min(1.,v*1.61) for v in c),(.54,.038,.062) if flower else (.368,.171,.039))
        t.links.new(light,q.inputs[0])
        bump=t.nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.34
        bump.inputs['Distance'].default_value=.0017
        t.links.new(stain,bump.inputs['Height'])
        t.links.new(bump.outputs[0],p.inputs['Normal'])
        mix=t.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.45 if name in ['rose','vermilion'] else .27
        t.links.new(p.outputs[0],mix.inputs[1])
        t.links.new(q.outputs[0],mix.inputs[2])
        t.links.new(mix.outputs[0],t.nodes.get('Material Output').inputs[0])


def pots():
    a=Batch('Terre cuite • saucers and two potted cuttings')
    r=random.Random(GARDEN_SEED)
    for x,y,w,h,m in POTS:
        a.turn((x,y,SILL),[(0,w*.739),(.005,w),(.014,w*1.024),(.021,w*1.044),(.022,w*.968),(.009,w*.882),(.007,w*.72)],m,27)
        a.turn((x,y,SILL),[(.008,w*.648),(.014,w*.667),(h*.79,w*.916),(h*.792,w),
                            (h-.006,w*1.016),(h-.001,w),(h,w*.916),(h-.026,w*.892)],m,32)
        for h1 in (.808,.768,.723):
            a.loop((x,y,SILL+h*h1),w*(1.002 if h1>.79 else .898),.002,'twine' if m=='clay' else 'old paint',24,5)
        a.cyl((x,y,SILL+h-.025),w*.899,.011,'tar',24)
        for i in range(44):
            rad=w*sqrt(r.random())*.83
            ang=r.uniform(0,tau)
            a.ball((x+rad*cos(ang),y+rad*sin(ang),SILL+h-.019),r.uniform(.0028,.0089),
                   r.choice(['umber','tar','dry','smoke','flint']),6,4)
    a.finish()


def spider_plant():
    # Narrow folded leaf blades. Each has a stripe, a longitudinal crease and a dry tip.
    r=random.Random(GARDEN_SEED+1)
    U=r.uniform
    x,y,w,h,m=POTS[0]
    z=SILL+h-.024
    a=Batch('Chlorophytum • ribbons')
    for i in range(RIBBON_COUNT):
        ang=i*2.39996+U(-.17,.14)
        dead=i<DRY_RIBBONS
        k=i/RIBBON_COUNT
        length=U(.115,.228)*(1.-.33*k)
        span=U(.007,.015)
        height=U(.125,.242)+k*.201
        down=U(.123,.274)*(1.-k)+.034*abs(sin(i*1.64))
        if dead:
            height*=.63
            down*=1.03
        rows=[]
        axis=U(-.61,.61)
        lean=U(-.16,.16)
        for j in range(16):
            t=j/15
            ph=ang+axis*t*t+.07*sin(t*7+i)
            b=span*(.077+sin(pi*t)**.56)*(.74+.23*t)
            dist=.013+length*(.27*t+.82*t**1.55)
            xx=x+cos(ph)*dist
            yy=y+sin(ph)*dist*.697
            zz=z+height*(1-(1-t)**1.58)-down*t*t+.008*sin(t*8+ang*17)
            if yy>.929: yy=.929+(yy-.929)*.36
            # Trail over the lip and the tins, with the stored sway allowed for.
            if yy>.706:
                floor=SILL+.023
                if yy>.898:floor+=.056*min(1,(yy-.898)/.037)
                for cx,cy,radius,ht,_ in CANS[:2]+SPOOLS[:5]:
                    dist=math.hypot(xx-cx,yy-cy)
                    floor=max(floor,SILL+.023+ht*min(1,max(0,(radius+.064-dist)/.044)))
                q=zz-floor
                zz=floor+.5*(q+sqrt(q*q+.001))
            rows.append([(xx-sin(ph)*b*u,yy+cos(ph)*b*u,
                          zz+b*(.26*abs(u)+u*(lean+.54*sin(t*4+ang)))) for u in [-1,-.34,.19,1]])
        m=r.choice(['dry','straw']) if dead else r.choice(['jade','apple','leaf','leaf','moss'])
        a.panel([row[:2] for row in rows[:-1]],m)
        a.panel([row[1:3] for row in rows[:-1]],('straw' if dead else r.choice(['pith','fern','apple'])))
        a.panel([row[2:] for row in rows[:-1]],m)
        a.panel(rows[-2:],'dry' if dead else 'straw')
        # Distinct scorched tips and the folded centre vein on tall blades.
        if i%3:
            a.line([Vector(row[2])+Vector((0,0,.00042)) for row in rows[:14]],.00061,
                   'straw' if dead else 'pith',4,False)
    for i in range(4):
        k=r.choice([-1,1])
        pts=[]
        for t in np.linspace(0,1,16):
            pts.append((x+k*(.116*t+.038*sin(t*6+i)),y-.024*t+.04*t*sin(t*4+i),z+.424*t-.035*t*t*(i+1)))
        a.line(pts,.00199,'moss',6)
        for j in [10,12,14,15]:
            p=Vector(pts[j])
            q=p+Vector((U(-.015,.015),-.012,.018))
            a.line([p,q],.00098,'fern',4)
            a.ball(q,U(.0022,.0054),'ivory',6,4)
    plantlet(a,x,y,z,r)
    frail_blades(a,x,y,z)
    o=a.finish((x,y,z))
    rustle(a,o,(x,y,z),2)
    for f in range(-6,133,6):
        key(o,'rotation_euler',f,(.023*sin(f*tau/79),.025*cos(f*tau/97+.2)+.018*sin(f*tau/51.),.02*sin(f*tau/125)))


def plantlet(a,x,y,z,r):
    # The oldest runner has arched back down to make a tiny plant of its own.
    points=[(x-.028+.174*t+.026*sin(5*t),y-.08*t+.029*sin(4*t),
             z+.677*t-.361*t**3) for t in np.linspace(0.,1.,24)]
    a.line(points,[.00325-.0015*j/23 for j in range(24)],'leaf',6)
    tip=Vector(points[-1])
    for j in range(13):
        angle=2.4*j
        u=Vector((cos(angle),sin(angle),0))
        v=Vector((-sin(angle),cos(angle),.21))
        length=r.uniform(.035,.082)
        drop=r.uniform(.049,.087)
        a.panel([[tip+u*length*t+v*(.0006+.005*sin(t*pi))*q+Vector((0,0,.053*t-drop*t**1.82))
                  for q in (-1.,0.,1.)] for t in np.linspace(0,1,8)],r.choice(['leaf','pith','apple','fern']))
    for i in (8,10,12,15,18):
        p=Vector(points[i])
        q=p+Vector((-.033+r.uniform(-.019,.026),-.006,r.uniform(.018,.048)))
        a.line([p,q],.00126,'fern',5)
        for j in range(6):
            ang=tau*j/6+i
            u=Vector((cos(ang),r.uniform(-.32,.24),sin(ang)))
            v=Vector((-sin(ang),0,cos(ang)))
            a.panel([[q+u*.012*d+v*.0035*wt*k+Vector((0,-.004*d,0)) for k in [-1,0,1]]
                       for d,wt in [(0,.1),(.602,1),(1,.1)]],'chalk')
        a.ball(q+Vector((0,-.003,0)),.0026,'ochre',6,4)
    for i in range(6):
        a.line([tip,tip+Vector((r.uniform(-.013,.012),-.004,r.uniform(-.023,-.008)))],[.0014,.00025],'straw',5)


def leaf_blade(batch,p,ang,w,tilt,m,r):
    # A fan of rounded lobes with a recessed junction and radial veins.
    front=Vector((cos(ang),sin(ang),tilt)).normalized()
    side=Vector((-sin(ang),cos(ang),.06*sin(ang)*r.random())).normalized()
    normal=front.cross(side).normalized()
    wave=r.uniform(.07,.18)
    def plot(t,u):
        l=w*(.98+.091*cos(7*t)+.026*sin(t*31)+.039*cos(5*t+2.2))*(.93+.14*cos(t))
        return p+l*u*(front*cos(t)+side*sin(t)+normal*(.171+wave*cos(7*t+.5)-u*.38))
    rows=[[plot(t,d) for t in np.linspace(-2.764,2.764,42)] for d in [.008,.279,.619,.804,1.]]
    batch.panel(rows[:3],m)
    batch.panel(rows[2:4],'moss' if m!='straw' else 'dry')
    batch.panel(rows[3:],m)
    for i in range(-3,4):
        t=tau*i/7
        batch.line([plot(t,d)+normal*.00052 for d in [.02,.34,.879]],
                   [.00093,.00075,.00027],'fern' if m!='straw' else 'straw',4,False)


def flower_cluster(a,base_pt,head,size,r):
    a.line([base_pt,base_pt.lerp(head,.28)+Vector((-.011,.01,0)),base_pt.lerp(head,.51)+Vector((-.013,.013,0)),base_pt.lerp(head,.76)+Vector((-.004,.006,0)),head],[.0032,.0029,.0028,.0025,.0019],'moss',7)
    for i in range(FLORETS):
        az=i*2.39996+r.uniform(-.24,.26)
        elevation=math.asin(i/(FLORETS+1))-.181
        aim=Vector((cos(az)*cos(elevation),sin(az)*cos(elevation),sin(elevation)))
        crown=head+aim*size*r.uniform(.67,1.085)
        a.line([head,crown],.00089,'dry',5)
        a.ball(crown,.0038,'moss',6,4)
        if i in [0,3,6]:
            a.ball(crown+aim*.005,.0053,'vermilion',6,4)
            continue
        s=aim.orthogonal().normalized()
        t=aim.cross(s).normalized()
        for j in range(5):
            angle=az+tau*j/5
            D=s*cos(angle)+t*sin(angle)
            E=aim.cross(D)
            length=r.uniform(.010,.0195)
            a.panel([[crown+length*(D*dd+E*u*ww+aim*(.143*u*u+.24+.38*dd)) for u in [-1,0,1]]
                       for dd,ww in [(0,.02),(.672,.46),(.939,.295),(1,.078)]],r.choice(['rose','vermilion','vermilion']))
        a.ball(crown+aim*.007,.0024,'ochre',6,4)


def geranium():
    r=random.Random(GARDEN_SEED+2)
    a=Batch('Géranium rouge • windowsill cutting')
    x,y,w,h,m=POTS[1]
    z=SILL+h-.022
    base_pt=Vector((x,y,z))
    tips=[(-.081,.004,.254),(.044,-.031,.208),(-.105,-.055,.131),(.046,.037,.16),(-.018,-.039,.317)]
    branches=[]
    for i,tip in enumerate(tips):
        pts=[]
        for t in np.linspace(0,1,7):
            pts.append(base_pt+Vector(tip)*t+Vector((.017*sin(6*t+i),.009*cos(11*t+i),.015*sin(5*t))))
        a.line(pts,[.009,.008,.006,.005,.0042,.004,.0037],'moss' if i%2 else 'dry',8)
        for j in [1,3,5]:
            a.ball(pts[j],.008,'moss',8,5)
            a.line([pts[j],pts[j]+Vector((.011,.012,.018))],[.0031,.0012],'dry',6)
        branches.append(pts)
    for i in range(PELARGONIUM_LEAVES):
        tip=branches[i%5][r.randint(2,6)]
        ang=2.4*i+r.uniform(-.38,.38)
        dead=i in [7,11,19]
        h=r.uniform(-.018,.09) if not dead else -.036
        reach=r.uniform(.04,.112)
        center=tip+Vector((reach*cos(ang),reach*sin(ang),h))
        center.x=max(1.404,min(center.x,1.654))
        center.y=max(.653,min(.899,center.y))
        a.line([tip,(tip+center)/2+Vector((0,-.013,.021)),center],[.003,.0029,.0018],'jade',6)
        leaf_blade(a,center,ang,r.uniform(.03,.055),r.uniform(-.88,.22),
                   r.choice(['apple','leaf','jade','fern']) if not dead else 'straw',r)
    for i,(dx,dy,dz,radius) in enumerate([(-.128,.031,.387,.042),(.034,-.01,.276,.039),(-.086,-.079,.192,.026)]):
        flower_cluster(a,branches[i][4],base_pt+Vector((dx,dy,dz)),radius,r)
    for i in range(4):
        start=branches[i][5]
        end=start+Vector((r.uniform(-.052,.01),.014,r.uniform(.091,.16)))
        a.line([start,end],.0016,'dry',6)
        for j in range(6):
            q=end+Vector((.016*cos(j),.016*sin(j),.017))
            a.line([end,q],[.001,.0005],'dry',4)
            a.ball(q,.0031,'straw',6,4)
    seed_heads(a,base_pt)
    o=a.finish(tuple(base_pt))
    rustle(a,o,tuple(base_pt),1)
    for f in range(-6,133,6):
        key(o,'rotation_euler',f,(.019*sin(f*tau/73),.029*sin(f*tau/114+.9)+.015*cos(f*tau/68),.012*cos(f*tau/93)))


def flower_stake():
    a=Batch('Cut hazel and raffia')
    x,y,w,h,m=POTS[1]
    z=SILL+h-.023
    basepoint=Vector((x-.056,y+.039,z))
    top=Vector((x-.101,y+.049,z+.339))
    a.line([basepoint,(basepoint+top)*.5,top],[.0051,.0048,.0037],'worn',9)
    a.cyl(tuple(top),.00377,.003,'pith',9)
    for dz in [-.028,-.104,-.162]:
        p=top+Vector((-.133*dz,0,dz))
        a.loop(tuple(p),.0042,.0016,'dry',10,5)
    for i in range(3):
        p=basepoint.lerp(top,.621)+Vector((.004+i*.001,-.021,.003*i))
        a.loop(p,.014,.0013,'twine',16,5,'Z',1.85)
    a.line([p+Vector((.015,0,0)),p+Vector((.038,.005,-.006)),p+Vector((.053,0,-.026))],
           [.0018,.0017,.0007],'twine',5)
    a.finish()


def pot_decoration():
    # Mineral scale at the moist rim and a faded stippled line of slip.
    a=Batch('Scale and slip • flower pot rims')
    for i,(x,y,w,h,m) in enumerate(POTS):
        for j in range(39):
            theta=tau*j/39
            rad=w*1.012
            z=SILL+h-.021+rng.uniform(-.0014,.0014)
            a.ball((x+rad*cos(theta),y+rad*sin(theta),z),rng.uniform(.0021,.0046),'ivory' if i else 'twine',7,4)
        for j in range(31):
            theta=rng.uniform(-3.98,.43)
            lo=rng.uniform(.28,.68)
            v=rng.uniform(.037,.132)
            width=rng.uniform(.005,.088)
            pts=[]
            for q in range(4):
                zz=lo+q*v/4
                rad=w*(.668+.249*(zz*h-.014)/(.79*h-.014))+.0006
                pts.append([(x+rad*cos(theta+k*width),y+rad*sin(theta+k*width),SILL+h*zz+rng.uniform(-.002,.002)) for k in [-1,0,1]])
            a.panel(pts,rng.choice(['olive','leaf','flint']) if i else rng.choice(['old putty','straw','dry']))
    a.finish()


def rustle(a,ob,origin,phase):
    # Bending increases smoothly towards the tips. Neighbouring veins and stems
    # sample a common field, with a second oscillation while the curtain lifts.
    v=np.asarray(a.v)-np.array(origin)
    x,y,z=v.T
    k=np.clip((z-.028)/.39,0.,1.)**1.43
    poses=[]
    for f in range(-5,131,5):
        theta=tau*f/68+phase
        air=np.exp(-((f-57+phase)/17)**2)
        bend_x=k*(-.012*air+.007*np.sin(theta-5*z+15*x))
        bend_y=k*(.005*np.sin(1.2*theta-8*z-7*y))
        bend_z=np.minimum(1,k*2.16)*.004*np.sin(theta*1.31+13*y-14*x)*(1+air)
        poses.append((f,v+np.column_stack((bend_x,bend_y,bend_z))))
    shape_animation(ob,poses,'Leaf motion %d'%phase)


# Hanging fittings -----------------------------------------------------


NUMBER_STROKES={
'0':[(.2,1),(.8,1),(1,.75),(1,.26),(.8,0),(.2,0),(0,.23),(0,.74),(.2,1)],
'1':[(0,.83),(.55,1),(.55,0)],'2':[(0,.82),(.13,.98),(.6,1),(1,.84),(.95,.64),(0,0),(1,0)],
'3':[(0,.93),(.58,1),(1,.81),(.44,.54),(.94,.41),(1,.16),(.64,0),(0,.09)],
'4':[(.78,0),(.78,1),(0,.3),(1,.3)],'5':[(1,1),(.11,1),(.07,.59),(.68,.61),(1,.4),(.91,.1),(.5,0),(0,.08)],
'6':[(.96,.92),(.7,1),(.21,.9),(0,.55),(.05,.17),(.49,0),(.94,.12),(1,.39),(.74,.56),(.15,.49)],
'7':[(0,1),(1,1),(.11,0)],'8':[(.57,.59),(.12,.68),(.07,.89),(.57,1),(.98,.92),(.9,.72),(.57,.59),
                               (.04,.4),(.12,.12),(.6,0),(.96,.1),(.91,.39),(.57,.59)],
'9':[(0,.04),(.58,.02),(.93,.29),(1,.73),(.71,1),(.22,.99),(0,.81),(.12,.56),(.51,.48),(.98,.6)],
'C':[(.91,.89),(.52,1),(.18,.92),(0,.49),(.13,.11),(.49,0),(.95,.09)],
'F':[(0,0),(0,1),(1,1)],'-':[(0,.48),(1,.48)]}


def digits(a,x,y,z,text,size,m='iron',stroke=.00078):
    for i,c in enumerate(str(text)):
        off=(i-(len(str(text))-1)/2)*size*.746
        a.line([(x+off+(u-.5)*size*.546,y,z+(v-.5)*size) for u,v in NUMBER_STROKES[c]],stroke,m,4,False)
        if c=='F':a.line([(x+off-size*.255,y,z),(x+off+size*.152,y,z)],stroke,m,4)


def thermometer():
    """An old wine-spirit thermometer bought for checking the workshop temperature."""
    x=L-.049
    z=1.696
    y=J-.072
    a=Batch('Thermomètre • ebonised board',.0019)
    a.box((x,y+.009,z),(.093,.019,.439),'smoke')
    a.box((x,y-.001,z),(.080,.006,.428),'worn')
    a.box((x,y-.005,z),(.071,.005,.406),'ivory')
    a.finish()
    a=Batch('Spirit thermometer • C and F')
    for sign in [-1,1]:
        a.cyl((x,y+.008,z+sign*.217),.0464,.018,'smoke',22,'Y')
        a.cyl((x,y+.001,z+sign*.216),.039,.009,'worn',22,'Y')
        a.cyl((x,y-.00555,z+sign*.201),.0355,.005,'ivory',22,'Y')
        screw(a,x,y-.0081,z+sign*.219,.0051,'nickel')
        a.line([(x+sign*.033,y-.008,z-.202),(x+sign*.033,y-.008,z+.201)],.00097,'cobalt',5)
        a.line([(x+sign*.041,y-.003,z-.219),(x+sign*.041,y-.003,z+.22)],.00187,'or',5)
    a.loop((x,y+.009,z+.268),.013,.0021,'or',14,6,'Y',1.22)
    a.cyl((x,y+.013,z+.28),.0038,.043,'iron',9,'Y')
    a.ball((x,y-.011,z+.28),.006,'iron',10,5)
    g=y-.0084
    for j in range(-20,51):
        zz=z+(j-15)*.00453
        c='wine' if j<=0 else 'tar'
        w=.0127 if j%10==0 else (.009 if j%5==0 else .005)
        a.box((x-.004-w*.5,g,zz),(w,.0009,.0013 if j%5 else .0022),c)
        if j%10==0:digits(a,x-.024,g,zz,j,.0097,c,.00063)
    for f in range(0,122,2):
        zz=z+((f-32)*5/9-15)*.00453
        w=.012 if f%20==0 else (.008 if f%10==0 else .005)
        a.box((x+.004+w*.5,g,zz),(w,.0009,.00167),'tar')
        if f%20==0:digits(a,x+.024,g,zz,f,.0087,'tar',.00064)
    for i,c in enumerate('CF'):
        dx=x+(-1 if i==0 else 1)*.019
        digits(a,dx,g,z+.177,c,.014,'cobalt')
        a.loop((dx-.009,g,z+.183),.0025,.00063,'cobalt',9,4,'Y')
    a.cyl((x,g-.002,z),.0045,.368,'nickel',10)
    a.cyl((x,g-.005,z-.083),.00233,.185,'wine',8)
    a.line([(x-.002,g-.006,z-.169),(x-.002,g-.006,z+.172)],.00077,'ivory',6)
    a.ball((x,g-.005,z-.178),.0088,'wine',12,7)
    for off in [-.132,.146]:
        a.box((x,g-.005,z+off),(.018,.006,.004),'or')
    for i in range(14):
        scar(a,(x+rng.choice([-.033,.033]),g-.001,z+rng.uniform(-.20,.20)),rng.uniform(.001,.004),rng.uniform(.001,.007),rng.choice(['flint','rust']))
    a.finish()


def winding_keys():
    """Winding keys, with a captive label on the one with the worn square socket."""
    a=Batch('Clavettes • J hooks',.001)
    a.box((L-.038,.972,2.57),(.101,.021,.048),'shellac')
    a.box((L-.039,.959,2.57),(.096,.007,.028),'olive')
    a.finish()
    a=Batch('Crochets et œillets')
    for sig in [-1,1]:
        screw(a,L-.038+sig*.041,.955,2.57,.004,'nickel')
    for j in range(3):
        x=L-.069+.031*j
        a.line([(x,.957,2.572),(x,.94,2.568),(x,.924,2.550),(x,.909,2.549),(x,.904,2.555),(x,.905,2.569)],.0037,'or',9)
        a.loop((x,.952,2.571),.007,.0018,'high',11,6,'Y')
    a.finish()
    for j,(count,len_chain) in enumerate([(7,.0134),(0,0),(13,.0138)]):
        if not count:continue
        x=L-.069+.031*j
        y=.915
        z=2.551
        pivot=(x,y,z)
        a=Batch('Keys of the régulateurs %d'%j)
        for i in range(count):
            a.loop((x,y,z-i*len_chain),.0048,.0016,'or' if j else 'iron',9,5,'X' if i%2 else 'Y',1.94)
        z-=count*len_chain
        a.loop((x,y,z-.005),.0139,.0023,'high',17,6,'Y')
        z-=.02
        # Two pierced wings and a hollow barrel, in warm and cool metal.
        m='or' if j else 'nickel'
        for sg in [-1,1]:
            a.loop((x+sg*.018,y,z-.009),.017,.0042,m,18,6,'Y',.826)
            a.cyl((x+sg*.017,y,z-.021),.0042,.035,m,9,'X')
        a.turn((x,y,z),[(-.074,.0081),(-.071,.0094),(-.065,.0087),(-.062,.007),(-.031,.0075),
                         (-.027,.011),(-.024,.012),(-.018,.01),(-.016,.007),(-.007,.007),(-.003,.004)],m,13)
        for dz in [-.059,-.031]:
            a.loop((x,y,z+dz),.0079,.001,'high',12,5)
        a.box((x,y,z-.074),(.009,.009,.0009),'tar')
        if j:
            # Fibre repair tag on cotton. Leave the key itself in silhouette.
            a.line([(x,y,z+.003),(x+.024,y-.017,z+.036),(x+.056,y-.014,z+.049),
                    (x+.051,y-.015,z+.022)],.0011,'twine',6)
            xt,yt,zt=x+.056,y-.017,z+.002
            points=[(-.02,.016),(-.011,.028),(.011,.028),(.02,.016),(.022,-.033),(-.019,-.034)]
            for d,col in [(.001,'worn'),(-.001,'old putty')]:
                a.add([(xt+u,yt+d,zt+v) for u,v in points],[range(5,-1,-1)],col)
            a.loop((xt,yt-.0015,zt+.017),.0041,.00144,'or',10,5,'Y')
            a.cyl((xt,yt-.0015,zt+.017),.0036,.001,'tar',8,'Y')
            digits(a,xt,yt-.002,zt-.006,'54',.018,'cobalt',.00105)
            a.box((xt,yt-.0019,zt-.022),(.032,.001,.0017),'wine')
        o=a.finish(pivot)
        o.rotation_euler.y=-.093 if j else .099
        for f in range(-5,131,5):
            key(o,'rotation_euler',f,(.016*sin(tau*f/37+j),(-.062 if j else .085)+.021*cos(tau*f/33+j),
                                      (-.371 if j else .17)+.193*cos(tau*f/71+j)))


# Salvaged pieces in the light -----------------------------------------

def backlit(name,c,fraction,rough=.45,metal=0.):
    """Dull paper, silk and petals transmit some of the street light."""
    mat=material(name,c,rough,metal)
    nt=mat.node_tree
    p=craft.principled(mat)
    tr=nt.nodes.new("ShaderNodeBsdfTranslucent")
    tr.inputs[0].default_value=(*c,1)
    mx=nt.nodes.new('ShaderNodeMixShader')
    mx.inputs[0].default_value=fraction
    nt.links.new(p.outputs[0],mx.inputs[1])
    nt.links.new(tr.outputs[0],mx.inputs[2])
    nt.links.new(mx.outputs[0],nt.nodes.get('Material Output').inputs[0])
    return mat


def lunette():
    # An old pierced brass moon in a discarded wheel, hanging from the pole.
    # The long eye at the top lets it rock under the traverse cord.
    x,y,z=1.596,POLE_Y-.016,POLE_Z-.025
    a=Batch('Bélière • hook over the curtain rod')
    a.loop((x,POLE_Y,POLE_Z-.006),.017,.0032,'high',17,6,'X',1.29)
    a.loop((x,y+.009,z),.009,.0021,'or',13,5,'X')
    a.finish()
    pin=(x,y,z)
    a=Batch('Lune ajourée • wheel, brass moon and cut pendant')
    for i in range(12):
        a.loop((x,y,z-.007-.01547*i),.0054,.0015,'high' if i%3 else 'olive',10,5,'X' if i%2 else 'Y',1.78)
    z-=.196
    a.turn((x,y,z),[(-.021,.003),(-.017,.008),(-.012,.007),(-.008,.011),(-.002,.006),(.013,.0036)],'high',10)
    z-=.093
    a.loop((x,y,z+.072),.008,.0023,'or',11,5,'Y')
    for rad,rr,c in [(.064,.0035,'or'),(.057,.00158,'high')]:
        a.loop((x,y,z),rad,rr,c,48,6,'Y')
    for j in range(48):
        ang=tau*j/48+.011
        if j not in (5,6,29):
            a.box((x+.068*cos(ang),y,z+.068*sin(ang)),(.007,.0058,.0045),'or',Matrix.Rotation(-ang,3,'Y'))
        if j%4==0:
            a.line([(x+d*cos(ang),y,z+d*sin(ang)) for d in (.056,.064)],.00165,'high',5)
    # Narrow horns, chased dots along the belly, bluish glass in the star.
    ts=np.linspace(-2.11,2.11,30)
    def crescent(t,f,dy):
        w=.0276*(1-(t/2.11)**2)**1.55
        return (x-.003-.053*cos(t)+w*f,y+dy,z+.053*sin(t))
    for dy in [-.0027,.0027]:
        a.panel([[crescent(t,f,dy) for f in (0,.5,1)] for t in ts],'or')
    for f in [0.,1.]:
        a.panel([[crescent(t,f,d) for d in (-.0027,.0027)] for t in ts],'olive')
        a.line([crescent(t,f,-.0028) for t in ts],.00173,'high',5)
    for t in np.linspace(-1.38,1.38,11):
        a.ball(crescent(t,.42,-.003),.0018+.00116*cos(t*1.82),'high',6,4)
    x1=x+.014
    for j in range(8):
        th=tau*j/8
        rad=.029 if j%2 else (.055 if j==2 else .044 if j==0 else .042)
        a.line([(x1+u*cos(th),y,z+u*sin(th)) for u in [.008,.016,rad]],[.004,.0061,.00071],'high',5)
    a.loop((x1,y,z),.013,.0029,'high',16,6,'Y')
    glass=material('lapis glass',(.09,.39,.48),.13,.12,False)
    craft.principled(glass).inputs['Transmission Weight'].default_value=.81
    a.ball((x1,y,z),.0122,'lapis glass',10,5)
    a.loop((x,y,z-.072),.009,.0018,'high',11,5,'Y')
    a.turn((x,y,z-.081),[(-.008,.008),(-.006,.009),(.002,.004)],'or',9)
    rows=[]
    for h,r,t in [(.083,.004,.1),(.096,.012,.4),(.116,.016,.1),(.122,.011,.4),(.129,.0007,.1)]:
        rows.append([(x+r*cos(tau*i/9+t),y+r*sin(tau*i/9+t),z-h) for i in range(9)])
    a.rings(rows[::-1],'bead',True,False)
    o=a.finish(pin)
    for f in range(-4,131,4):
        wave=sin(tau*f/58-1.12)
        wind=exp(-((f-53)/23)**2)
        key(o,'rotation_euler',f,(.032*wave,.064*sin(tau*f/36+.25)+.052*wind,
                                  .098+.454*sin(tau*f/94+1.26)+.12*wind))


def ticket():
    # A thin water-buckled, postmarked note trapped above the catch.
    # Curl, a torn edge and a tideline are all in the paper's own coordinates.
    backlit('blotter',(.79,.651,.412),.44,.71)
    backlit('water stain',(.431,.246,.135),.115,.79)
    a=Batch('Pli • saved corner of a letter')
    x,y,z=1.182,1.007,Z+.006
    r=random.Random(SEED+675)
    def pt(u,v,d=0.):
        s=(u-.5)*.134
        h=v*.105
        lift=.003*sin(10*u+.57)*(.22+v)+.01*v**3+.005*sin(6.2*v)*u*u+.016*u**5*v**4
        return (x+s-.016*v,y+d-lift+.019*v,z+h+s*.154+.0028*sin(8*u)*v)
    def stain(u):
        return .736+.052*sin(11*u)+.036*cos(39*u)+.011*sin(122*u)
    a.panel([[pt(u,v) for u in np.linspace(0,1,23)] for v in np.linspace(0,1,13)],'blotter')
    for u in [0.,1.]:
        a.panel([[pt(u,v,d) for d in [0.,.0016]] for v in np.linspace(0,1,9)],'water stain')
    a.panel([[pt(u,1.,d) for d in [0.,.0016]] for u in np.linspace(0,1,23)],'water stain')
    a.panel([[pt(u,stain(u)+j,-.00058) for j in (0.,.019)] for u in np.linspace(.04,.998,52)],'water stain')
    a.panel([[pt(u,v,-.001) for u in np.linspace(.685,.938,7)] for v in [.629,.745,.862,.939]],'wine')
    for j in range(4):
        a.line([pt(u,.658+j*.015,-.00159) for u in np.linspace(.703,.911,6)],.00058,'blotter',4,False)
    a.panel([[pt(u,v,-.0015) for u in (.721,.769,.847,.896)] for v in [.76,.847,.917]],'blotter')
    a.line([pt(.814+.061*cos(t),.837+.072*sin(t),-.0023) for t in np.linspace(0,tau,14)],.0025,'wine',5,False)
    for rad in [.091,.131]:
        a.line([pt(.609+rad*cos(t),.771+rad*1.27*sin(t),-.0031) for t in np.linspace(0,tau,19)],.00098,'flint',4,False)
    for j in range(3):
        a.line([pt(u,.702+j*.052+.014*sin(u*39),-.0029) for u in np.linspace(.621,1.,21)],.00067,'iron',4,False)
    for j in range(4):
        u=.117+.115*(j>0)
        for k in range(r.randint(2,3)):
            w=r.uniform(.118,.218)
            pts=[]
            for d in np.linspace(0,1,20):
                ph=d*tau*(3+j%2)
                rise=.017+.032*(sin(ph*.28+9*k)> .63)
                pts.append(pt(u+d*w+.013*sin(ph),.49-j*.087+rise*(.32+.66*sin(ph+1.4))+.012*d,-.0013))
            a.line(pts,.00073,'iron',4,False)
            u+=w+.047
    # The drawing pin stands proud of the wet paper and bites into the rail.
    paper_end=len(a.v)
    tx,ty,tz=pt(.283,.148)
    a.cyl((tx,ty+.009,tz),.0022,.023,'iron',8,'Y')
    a.turn((tx,ty-.002,tz),[(-.005,.005),(-.003,.009),(0,.01)],'or',12,'Y')
    a.ball((tx,ty-.006,tz),.005,'wine',9,4)
    coords=np.asarray(a.v)
    o=a.finish()
    # Wind catches the curled right corner while the bottom stays trapped.
    u=np.clip((coords[:paper_end,0]-tx)/.079,0,1.2)
    v=np.clip((coords[:paper_end,2]-tz)/.096,0,1.1)
    poses=[]
    for f in range(-4,126,4):
        k=np.exp(-((f-48-3*u)/16)**2)
        alpha=.043+.037*np.sin(f*tau/51+u)+k*(.35+.084*np.sin(f*tau/23))
        roll=alpha*v*(.32+u**1.1)
        pl=coords.copy()
        pl[:paper_end,1]-=.052*v*np.sin(roll)
        pl[:paper_end,2]-=.037*v*(1-np.cos(roll))
        pl[:paper_end,0]-=.016*u*(1-np.cos(roll))
        poses.append((f,pl))
    shape_animation(o,poses,'Pli • corner lifts')


def leaks_and_peels():
    """Mastic squeezed out of old rebates. Pockmarks, lifted shellac, filaments
    of exposed primer, iron stains and the cracked lower edge of each light."""
    a=Batch('Céruse • exposed primer, mildew, peeling timber and rust')
    r=random.Random(SEED+1954)
    U=r.uniform
    def spot(x,y,z,w,h,m,skew=0):
        pts=[]
        for j in range(11):
            th=j*tau/11
            u=w*cos(th)*U(.73,1.08)
            v=h*sin(th)*U(.39,1.15)
            pts.append((x+u+v*skew,y,z+v))
        a.add(pts,[range(11)],m)
    def strip(x,y,z,w,h,m,vertical=False):
        rows=[]
        for j in range(10):
            t=j/9
            q=w*(t-.5)
            ww=h*(.1+.9*sin(t*pi)**.61)*U(.56,1.19)
            shift=U(-.32,.32)*h
            pts=[]
            for k in [-1,1]:
                s=shift+k*ww*U(.44,1.)
                pts.append((x+s,y,z+q) if vertical else (x+q,y,z+s))
            rows.append(pts)
        a.panel(rows,m,False)
    material('ground coat',(.594,.494,.293),.61)
    material('verdigris',(.151,.313,.228),.74,.27)
    material('rust bleed',(.434,.108,.024),.58,.14)
    material('new putty',(.597,.573,.411),.56)
    material('black mould',(.031,.037,.021),.78)
    for i,(l,h,s,t) in enumerate(RECTS):
        # Rough knife marks and missing chunks. A thin lip kept the rain in.
        n=round((h-l)*99)
        rows=[]
        for j in range(n+1):
            x=l+(h-l)*j/n
            height=.007+.0035*sin(x*131+i)+U(-.003,.004)
            if r.random()<.16:height-=.008
            rows.append([(x,Y-.067,s-.0036),(x,Y-.065,s+height*.55),(x,Y-.014,s+height)])
        a.panel(rows,'old putty')
        for j in range(round((h-l)*25)):
            x=U(l+.018,h-.016)
            z=s+U(-.004,.006)
            strip(x,Y-.0674,z,U(.009,.037),U(.0015,.005),r.choice(['smoke','ground coat','flint','new putty']))
        for j in range(11):
            x=U(l+.01,h-.012)
            for n1 in range(r.randint(5,13)):
                spot(x+r.gauss(0,.009),Y-.0676-n1*.000014,s+U(-.0035,.007),U(.0006,.0031),U(.0006,.0037),
                     r.choice(['black mould','flint','black mould','olive']))
        # Narrow pieces splitting on the other three edges.
        for j in range(10):
            x=U(l+.012,h-.012)
            strip(x,Y-.053,t+.0032,U(.013,.063),U(.001,.004),r.choice(['old putty','flint','ground coat']))
        for side,xx in [(-1,l),(1,h)]:
            for j in range(round((t-s)*13)):
                z=U(s+.028,t-.032)
                strip(xx+side*.0061,Y-.065,z,U(.009,.055),U(.0016,.0056),r.choice(['new putty','flint','old putty','smoke']),True)
                if j%3==1:
                    for k in range(7):
                        spot(xx+side*U(.001,.008),Y-.0656-k*.000025,z+U(-.015,.023),U(.0005,.0019),U(.0007,.0037),'black mould')
    # Thumb-polished rails and catches. Long scratches follow the grain.
    for i in range(36):
        x=U(.928,1.846)
        z=Z+r.choice([.012,-.012])+U(-.003,.003)
        strip(x,Y-.0926-i*.00001,z,U(.012,.077),U(.0013,.0048),r.choice(['ground coat','worn rails','smoke','twine']))
    for i in range(26):
        side=r.choice([-1,1])
        x=X+side*U(.014,.023)
        z=U(1.252,2.59)
        strip(x,Y-.1128-i*.00001,z,U(.019,.091),U(.001,.0062),r.choice(['ground coat','worn','tar','dry']),True)
        for j in range(7):
            spot(x+U(-.004,.005),Y-.1134-U(0,.00021),z+U(-.049,.024),U(.0007,.003),U(.002,.009),r.choice(['ground coat','smoke','worn','twine']))
    for i in range(17):
        x=L-.016+U(-.006,.008)
        z=U(1.37,2.541)
        strip(x,J-.0595-U(0,.0005),z,U(.014,.069),U(.001,.0045),r.choice(['worn','ground coat','twine']),True)
    # Lumps of bronze corrosion, two screws with run marks under different plates.
    for i,(x,y,z) in enumerate([(X-.015,.980,2.25),(X+.016,.980,1.782),
           (X+.014,.980,2.556),(X-.016,.980,1.322),(X-.015,.980,1.777),(L+.004,1.012,2.045)]):
        for j in range(9):
            spot(x+U(-.005,.005),y-U(0,.0006),z+U(-.009,.008),U(.001,.004),U(.002,.006),
                r.choice(['verdigris','rust bleed','olive']))
        for j in range(3):
            width=U(.0015,.0042)
            h=U(.027,.084)
            rows=[]
            for k in range(7):
                dz=h*k/6
                xx=x+U(-.0016,.0016)+.002*(j-1)+.002*sin(k*.7+i)
                rows.append([(xx+q*width*(1-k*.153),max(y,Y-.1138)-j*.0002,z-dz) for q in [-1,1]])
            a.panel(rows,r.choice(['rust bleed','rust','smoke']),False)
    # Catch the pale rim of a pieced nickel sleeve against the old bronze.
    for i,z in enumerate((1.337,1.789,2.257)):
        if i==1:
            a.turn((X,Y-.123,z),[(-.015,.0125),(-.008,.0122),(.008,.0122),(.015,.0115)],'nickel',15)
        for dz in (-.012,.013):
            a.loop((X,Y-.123,z+dz),.0116,.00185,'high' if i!=1 else 'nickel',13,4)
    # Water staining has found its way over the lip to the board underneath.
    for j in range(9):
        x=1.622+.11*sin(j*2.38)
        strip(x,.72666-j*.00001,SILL-.032,.031,.004,'water')
        strip(x,.95284-j*.00001,B-.084,U(.032,.06),U(.002,.013),'umber',True)
        a.line([(x,.728,SILL-.046),(x,.73,SILL-.061),(x,.746,SILL-.062),
                (x,.747,SILL-.068),(x,.784,SILL-.068),(x,.785,SILL-.062),
                (x,.953,SILL-.062),(x,.952,B-.113),(x,.937,B-.114),(x,.937,B-.13)],
               [.0028,.0022,.002,.002,.002,.002,.0021,.0016,.0012,.00072],'water',4,False)
    a.finish()


def cord_braids(a,x,y,c):
    # Plaited bullion, three white porcelain beads and a fraying overshot skirt.
    for j,off in enumerate([.037,.066,.082]):
        a.turn((x,y,c+off),[(-.008,.005),(-.004,.009),(.002,.01),(.006,.008),(.009,.004)],
               'milk silk' if j!=1 else 'or',10)
    for j in range(13):
        theta=tau*j/13
        a.line([(x+d*cos(theta+h*7),y+d*sin(theta+h*7),c+h) for h,d in
          [(-.029,.011),(-.039,.016),(-.049,.015),(-.071,.019),(-.09-.019*abs(sin(theta*7)),.025)]],
          [.0013,.0016,.0014,.0016,.0006],'milk silk' if j%2 else 'high',5,False)
    for j in [0,1]:
        a.line([(x+.017*cos(t),y+.017*sin(t),c-.006+.0037*sin(5*t+j*pi)) for t in np.linspace(0,tau,37)],
               .00119,'milk silk',5,False)


def visits():
    """Two little fly husks in the putty. A buff moth makes one short flight
    on the warm side of the glass and fans its wings after settling."""
    backlit('fawn scales',(.742,.583,.33),.56,.92)
    a=Batch('Caught in the putty')
    for x,y,z in [(1.734,1.058,Z+.052),(.977,1.053,Z+.052)]:
        a.ball((x,y,z),.0039,'tar',7,4,(.72,.91),'X')
        a.ball((x-.004,y,z+.0008),.0025,'iron',6,4)
        for side in [-1,1]:
            a.panel([[(x+dx,y+side*dy,z+dz) for dx,dz in ((.001,.001),(.011,.005))]
                     for dy in [.0001,.0036]],'floss')
            for i in range(3):
                dx=x+.0014*(i-1)
                a.line([(dx,y,z),(dx-.003,y+side*.004,z+.003),
                        (dx+.003,y+side*.002,z+.005)],.00049,'tar',4,False)
    a.finish()
    a=Batch('Écaille • visitor to the warm pane')
    a.turn((0,0,0),[(-.013,.0007),(-.008,.0026),(-.003,.0029),(.005,.0037),(.009,.0018)],
           'umber',9)
    a.ball((0,0,.009),.0033,'umber scales',8,5)
    for sig in [-1,1]:
        a.ball((.0023*sig,-.0015,.009),.0012,'iron',6,4)
        a.line([(.001*sig,0,.009),(.006*sig,-.001,.016),(.01*sig,0,.018)],
               [.00047,.00034,.00014],'twine',4,False)
        for j in range(3):
            offset=.006-.005*j
            a.line([(.0019*sig,0,offset),(.005*sig,.002,offset+.002),
                    (.008*sig,.005,offset+(1-j)*.004)],[.00056,.00049,.00028],'dry',4,False)
    root=len(a.v)
    for sig in [-1,1]:
        # Irregular fringe, chevrons, one tiny ocellus and a lighter hindwing.
        def patch(q,v,d=0.):
            shape=sin(pi*min(.999,max(.001,q)))**.54
            span=.00036+shape*(.0103-.00154*cos(5*q))
            return (sig*(.001+.025*q-.004*v*q),-.0034-.003*q+.003*v*v*shape+d,
                    .003+.0028*q-.0007*sin(5*q)+span*v+.00051*sin(21*q)*v)
        a.panel([[(sig*(.002+u*.018),.0006-.005*u,
                    .003-u*.014+v*.008*sin(pi*u)) for v in [-1,0,1]]
                 for u in np.linspace(0,1,7)],'fawn scales')
        mat=['fawn scales','umber scales','fawn scales','fawn scales','umber scales','dry',
             'fawn scales','umber scales','umber scales','twine','dry','fawn scales']
        for i,m in enumerate(mat):
            a.panel([[patch((n+.34*sin(v*6+i*.1)*sin(n*pi/12))/12,v) for v in np.linspace(-1,1,7)]
                     for n in (i,i+1)],m)
        for r,d,m in [(.0025,-.00055,'smoke'),(.00139,-.00068,'ivory')]:
            cx,cy,cz=patch(.632,.27,d)
            a.add([(cx+r*cos(tau*i/9),cy,cz+r*sin(tau*i/9)) for i in range(9)],[range(9)],m)
        for side in [-1,1]:
            a.line([patch(q,side,-.0002) for q in np.linspace(0,1,11)],.00043,'dry',4,False)
    moth=a.finish()
    pattern=np.array(a.v)
    x,y,h=pattern[root:].T
    poses=[]
    for f in range(-2,125):
        # The wings sweep about the body's long axis, and fold over the abdomen at rest.
        launch=min(1,max(0,(f-26)/6),max(0,(87-f)/9))
        fan=.17*exp(-((f-12)/5)**2)+.42*exp(-((f-89)/9.)**2)
        beat=sin(tau*(.35*f+.178*sin(f*.342)))
        angle=.93-.73*launch+(.94*launch+fan)*beat
        pts=pattern.copy()
        pts[root:,0]=np.sign(x)*(abs(x)*cos(angle)+y*sin(angle))
        pts[root:,1]=-abs(x)*sin(angle)+y*cos(angle)
        poses.append((f,pts))
    shape_animation(moth,poses,'Window moth • wings')
    for f,x,y,z,yaw,pitch,bank in [
        (-1,1.473,1.1,2.215,.39,0,0),(16,1.475,1.1,2.218,.47,0,0),
        (28,1.476,1.1,2.218,.51,0,0),(32,1.491,1.077,2.234,1.04,.34,.1),
        (37,1.531,1.055,2.238,1.91,.17,.32),(43,1.567,1.005,2.153,2.63,.54,.21),
        (49,1.583,.969,2.033,2.15,.37,-.33),(56,1.657,.974,1.977,1.39,-.21,-.49),
        (62,1.734,1.003,2.023,.44,-.06,-.31),(67,1.745,1.031,2.127,-.54,.16,-.13),
        (73,1.717,1.063,2.157,-.89,-.02,.14),(78,1.685,1.09,2.197,-.18,-.14,.11),
        (82,1.687,1.1,2.21,.29,0,0),(93,1.688,1.1,2.212,.19,0,0),
        (124,1.688,1.1,2.212,.17,0,0)]:
        key(moth,'location',f,(x,y,z))
        key(moth,'rotation_euler',f,(pitch,yaw,bank))


def frail_blades(a,x,y,z):
    # Brittle, curled lower foliage. The bend follows the split midrib.
    r=random.Random(2847)
    for i in range(9):
        ang=(i%2)*pi+r.uniform(-1.25,-.21)*(1 if i%2==0 else -1)
        reach=r.uniform(.106,.196)
        height=r.uniform(.25,.394)
        curl=r.uniform(.047,.221)
        verts=[]
        for j in range(23):
            t=j/22.
            az=ang+.21*sin(5*t+2*i)
            d=.012+reach*t**1.49+.024*sin(t*9+i)*t
            xx=x+d*cos(az)
            yy=y+d*sin(az)*.74
            zz=z+t*height+.078*t*sin(pi*t)-curl*t**4+.009*t*sin(t*17+i)
            twist=t*4.5+i+.4*sin(t*12+i)
            w=.00015+(.0076+.0021*cos(i))*(1-t**3.1)*r.uniform(.77,1.12)
            row=[]
            for q in [-1,0,1]:
                rt=w*q*(.42 if q and r.random()<.083 else 1.)
                row.append((xx-rt*sin(az)*cos(twist),yy+rt*cos(az)*cos(twist),
                            zz+rt*sin(twist)+abs(rt)*.42))
            verts.append(row)
        a.panel([v[:2] for v in verts],r.choice(['straw','dry','umber scales']))
        a.panel([v[1:] for v in verts],r.choice(['dry','straw','umber scales']))
        a.line([v[1] for v in verts[1:20]],.0008,'straw',4,False)


def seed_heads(a,base):
    # Two flower stems at different stages, one all stalks and dried husks.
    r=random.Random(49)
    for i,offset in enumerate([(-.204,.026,.293),(-.042,-.052,.36)]):
        tip=base+Vector(offset)
        pts=[base.lerp(tip,t)+Vector((.038*sin(pi*t),-.008*sin(9*t+i),.013*sin(t*8))) for t in np.linspace(0,1,10)]
        a.line(pts,[.004-.0021*j/9 for j in range(10)],'dry' if not i else 'jade',6)
        tip=pts[-1]
        for j in range(9):
            az=j*2.39996
            r0=r.uniform(.015,.033)
            bud=tip+Vector((r0*cos(az),r0*sin(az),r.uniform(.004,.039)))
            axis=Vector((cos(az),sin(az),.9)).normalized()
            a.line([tip,tip.lerp(bud,.71)+Vector((.0,0,.004)),bud],[.0012,.00094,.00071],'straw' if not i else 'leaf',4,False)
            if i and j!=4:
                rot=Vector((0,0,1)).rotation_difference(axis).to_matrix()
                a.turn(bud,[(-.006,.0015),(-.001,.005),(.004,.0033)],'fern',6,rot)
                a.turn(bud,[(0,.003),(.007,.0057),(.011,.0028),(.013,.001)],'rose' if j%3 else 'vermilion',7,rot)
            else:
                for k in range(4):
                    ang=az+k*tau/4
                    p=Vector((cos(ang),sin(ang),-.48))
                    q=Vector((-sin(ang),cos(ang),.14))
                    a.panel([[bud+p*d+q*w*u+Vector((0,0,v)) for u in [-1,0,1]]
                            for d,w,v in [(.0,.0007,.0),(.004,.0036,.009),(.009,.002,.006),(.013,.0004,.0007)]],
                            r.choice(['straw','twine','dry','umber scales']))


def tonics():
    # The nearest amber bottle has shellac on its glass, a torn collar, a little
    # crust along the last two fill lines and a stoppered pipette for mixing it.
    x,y,r,h,m=BOTTLES[1]
    a=Batch('Pipette and sediment • ridged glass')
    z=SILL+h
    a.turn((x,y,z),[(-.002,.014),(.002,.017),(.014,.017),(.016,.014)],'iron',16)
    a.turn((x,y,z),[(.011,.007),(.019,.009),(.027,.008),(.041,.011),(.049,.009),(.052,.004)],'wine',14)
    for i in range(16):
        th=tau*i/16
        a.cyl((x+.0166*cos(th),y+.0166*sin(th),z+.007),.00128,.01,'nickel' if i==5 else 'olive',5)
    for i in [0,1]:
        for j in [-1,1]:
            a.line([(x+.03034*sin(u),y-.03034*cos(u),SILL+.094+i*.009+.0012*sin(4*u)+.0006*j*cos(10*u))
                    for u in np.linspace(-.49+1.31*j,.802+1.21*j,14)],.00132,'twine' if i else 'dry',5,False)
    band(a,x,y,SILL+.121,.0228,.009,'ground coat',.278,2.36)
    a.finish()


def shade():
    """The very end of the rolled sunblind, under the traverse. A torn braid
    and knotted fringe just skim the shadow above the upper glass."""
    a=Batch('Enrouleur • rolled linen')
    y=.944
    top=2.719
    left,right=.91,1.966
    width=right-left
    r=random.Random(1441)
    linen=backlit('reed linen',(.35,.311,.179),.14,.88)
    craft.principled(linen).inputs['Sheen Weight'].default_value=.28
    backlit('straw fringe',(.58,.364,.136),.25,.73)
    a.turn(((right+left)/2,y+.022,top),[(-width/2,.021),(-width*.37,.023),
              (.184,.022),(.41,.022),(.5*width,.021)],'reed linen',14,'X')
    for x,d in [(left,-1),(right,1)]:
        a.cyl((x+.011*d,y+.022,top),.009,.031,'or',10,'X')
        a.cyl((x,y+.022,top),.024,.009,'olive',14,'X')
        a.box((x+.022*d,.988,top),(.009,.064,.034),'olive')
    a.finish()
    a=Batch('Galon • scallops and fringe in the draught')
    def pt(u,v,d=0):
        scallop=abs(sin(u*9*pi+.45+.19*sin(u*14)))**.77
        sag=.008*sin(pi*u)+.006*sin(u*12+.2)+.0034*cos(u*36.)
        return (left+width*u,y+.0033*v*sin(41*u)+.0038*v*cos(17*u)+d,
                top-v*(.061+.022*scallop+sag+.006*sin(15*u)))
    for j in range(9):
        us=np.linspace(j/9,(j+1)/9,15)
        a.panel([[pt(u,v) for u in us] for v in (0,.55,1)],'reed linen')
        for level,wt,m in [(.48,.052,'wine'),(.618,.02,'ochre'),(.917,.041,'straw fringe')]:
            a.panel([[pt(u,v,-.00084) for u in us] for v in (level-wt,level+wt)],m)
        for k in range(5):
            if (j,k) in [(2,4),(6,3),(6,4)]:continue
            u=(j+(k+.5+.081*sin(7*j+k))/5)/9
            # Small embroidered lozenges along the upper band.
            a.add([pt(u+du,v,-.0016) for du,v in [(-.0091,.249),(0,.055),(.0091,.249),(0,.433)]],
                  [(0,1,2,3)],'straw fringe' if (j+k)%2 else 'wine')
    for i in range(67):
        if i in [15,19,20,41,53]:continue
        u=(i+.52+r.uniform(-.13,.13))/67
        x1,y1,z1=pt(u,.977)
        h=r.uniform(.022,.036) if i!=52 else .048
        lean=.0018*sin(29*u)+r.uniform(-.0028,.0023)
        a.line([(x1+lean*q,y1-.0017*sin(pi*q),z1-h*q) for q in (0,.19,.34,1)],
               [.0022,.0049,.0031,.0064],r.choice(['straw fringe','twine','straw fringe','worn']),6)
        a.cyl((x1+lean*.27,y1-.0013,z1-h*.27),.0047,.0031,'olive' if i%4 else 'or',6)
    basecoords=np.asarray(a.v)
    ob=a.finish()
    animations=[]
    x,y,z=basecoords.T
    for f in range(-5,128,6):
        flex=np.clip((top-z)/.105,0,1.45)**2.2
        draft=np.exp(-((f-38-14*(1.63-x))/13)**2)
        wind=np.sin(x*7.2-f*tau/59)+1.32*draft
        animations.append((f,basecoords+np.column_stack((-.0038*flex*wind,-.006*wind*flex,
                                             .002*flex*wind*wind))))
    shape_animation(ob,animations,'Braid under the roller')


# Package entry point --------------------------------------------------


def build():
    """Add the rear window and all its fittings without changing scene settings."""
    global collection,rng
    mats.clear()
    rng=random.Random(SEED)
    collection=bpy.data.collections.new('WINDOW')
    bpy.context.scene.collection.children.link(collection)
    materials()
    finishes()
    masonry()
    casements()
    rain()
    curtain_rod()
    net_curtain()
    pull_cord()
    fittings()
    warp_jambs()
    knocks()
    heat()
    radiator_detail()
    draught()
    windings()
    tins()
    apothecary()
    post()
    backlit('umber scales',(.416,.219,.086),.33,.83)
    plant_palette()
    pots()
    spider_plant()
    geranium()
    stipple()
    thermometer()
    winding_keys()
    pulley()
    flower_stake()
    pot_decoration()
    letter_rack()
    dropped_spool()
    flotsam()
    tin_stack()
    old_fixes()
    corner_blocks()
    casting()
    cracks()
    trapped_silk()
    glazed_edges()
    wear_marks()
    lunette()
    ticket()
    leaks_and_peels()
    visits()
    tonics()
    shade()
