"""PORT — The booth fire wall and the three glazed lights.

Units are metres. Fittings face -Y. Change dimensions and cues in base.py.
The house sees the reverse of the active scatter patch. Turn WHITE_GLASS
to trim both views or HOUSE_PEAK to trim only its forward-scattering core.
No proxy or scene-time dependency. Native keys are shifted by base.story().

The wall is the structural opening, sash() installs the glazing and beads,
track() mounts the guiderails, blade and suspended parts. The optical path
through the observation plate is open by design.
"""
import math, random
from math import sin, cos, pi, radians
import bpy
from mathutils import Matrix, Vector
import base as b
import craft

SEED=31478
N_BRISTLES=115
N_BOLTS=7                 # per guide
N_CLIPS=4                 # per vertical pipe
N_LINKS=7                 # +/- one link at individual pulls
N_SPECKS=203
N_GRIT=280
FINGERTIPS=((.112,.082,.43,1.15),(.118,.061,.34,1.01),(.127,.045,.29,.83),(.073,-.161,-.55,.93))
WHITE_GLASS=1.0           # global trim at g >= WHITE
HOUSE_PEAK=49.0           # forward scatter only
ARC_POWER=.64             # exponent of projected flux
TILT_OPTICAL=radians(-3.85)
TILT_VIEW=radians(5.5)
PLATE_THICK=.006
BOLT_ROW={'I':(2,2),'VIEW':(1,4),'II':(5,2)}
RISE={'I':.182,'II':.149,'VIEW':.137}
BEARINGS=(-1.974,-1.05,-.365,.418,1.19)
SHAFT=b.H-.457
W=b.PORT_W
GY=b.GLASS_Y
OPENINGS=(('I',b.PORTS[0],b.PORT_H),('VIEW',b.VIEW,b.VIEW_H),('II',b.PORTS[1],b.PORT_H))
P='PORT_'
YROT=Matrix.Rotation(pi/2,3,'X')  # Z cylinder to -Y
XROT=Matrix.Rotation(pi/2,3,'Y')
I3=Matrix.Identity(3)
def rot(axis,a): return Matrix.Rotation(a,3,axis)
def obj(name,me=None,loc=(0,0,0)):
    ob=bpy.data.objects.new(P+name,me)
    col.objects.link(ob)
    ob.location=loc
    return ob

class Parts:
    """Small static pieces of one assembly. Reuse vertices within profiled parts."""
    def __init__(self,name,edge=0,segments=2):
        self.name=name
        self.edge=edge
        self.segments=segments
        self.v=[]; self.f=[]; self.m=[]; self.s=[]
    def add(self,v,f,mat,smooth=False,loc=None,R=I3):
        n=len(self.v)
        if loc is None: self.v.extend(v)
        else:
            p=Vector(loc)
            self.v.extend([tuple(p+R@Vector(a)) for a in v])
        self.f.extend([tuple(n+i for i in face) for face in f])
        self.m.extend([mat]*len(f) if isinstance(mat,str) else mat)
        self.s.extend([smooth]*len(f) if isinstance(smooth,bool) else smooth)
        return self
    def box(self,p,d,m,R=I3):
        v=[(i*d[0]/2,j*d[1]/2,k*d[2]/2) for k in (-1,1) for j in (-1,1) for i in (-1,1)]
        return self.add(v,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)],m,False,p,R)
    def turn(self,p,profile,m,R=YROT,n=24,loop=False,smooth=True):
        # profile list (radius, axial distance), outside bottom to top
        v=[(r*cos(i*2*pi/n),r*sin(i*2*pi/n),z) for r,z in profile for i in range(n)]
        f=[]; s=[]
        for j in range(len(profile) if loop else len(profile)-1):
            a=n*j; c=(a+n)%len(v)
            for i in range(n):
                k=(i+1)%n
                f.append((a+i,a+k,c+k,c+i));s.append(smooth)
        if not loop:
            f += [tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))]
            s += [False,False]
        return self.add(v,f,m,s,p,R)
    def disc(self,p,r,h,m,R=YROT,n=24,inner=0):
        a=h/2
        profile=[(r,-a),(r,a)]
        if inner: profile += [(inner,a),(inner,-a)]
        return self.turn(p,profile,m,R,n,inner>0,not inner and n>8)
    def torus(self,p,r,t,m,R=YROT,n=24,k=7):
        return self.turn(p,[(r+t*cos(i*2*pi/k),t*sin(i*2*pi/k)) for i in range(k)],m,R,n,True)
    def wire(self,path,r,m,n=8):
        v=[]; f=[]; u=None
        for j,p in enumerate(path):
            w=(Vector(path[min(j+1,len(path)-1)])-Vector(path[max(j-1,0)])).normalized()
            if u is None: u=w.orthogonal().normalized()
            q=w.cross(u).normalized(); u=q.cross(w)
            for i in range(n):
                a=i*2*pi/n
                v.append(tuple(Vector(p)+r*(cos(a)*u+sin(a)*q)))
                if j:
                    k=(i+1)%n
                    l=(j-1)*n
                    f.append((l+i,l+k,l+k+n,l+i+n))
        return self.add(v,f,m,True)
    def make(self,loc=(0,0,0),R=I3):
        me=bpy.data.meshes.new(P+self.name); me.from_pydata(self.v,[],self.f)
        ids={}
        for name in dict.fromkeys(self.m):
            ids[name]=len(ids); me.materials.append(M[name])
        me.polygons.foreach_set('material_index',[ids[m] for m in self.m])
        me.polygons.foreach_set('use_smooth',self.s)
        ob=obj(self.name,me,loc)
        ob.rotation_euler=R.to_euler()
        if self.edge:
            mod=ob.modifiers.new('Rolled edges','BEVEL')
            mod.width=self.edge; mod.segments=self.segments; mod.harden_normals=True
            mod.use_clamp_overlap=False
            wn=ob.modifiers.new('Pressed flats','WEIGHTED_NORMAL'); wn.keep_sharp=True
        return ob


# Surface library and the two packed, procedurally drawn glass textures.
def material(name,c,rough=.5,metal=0,var=0):
    mat=bpy.data.materials.new(P+name); M[name]=mat; mat.use_nodes=True
    mat.diffuse_color=(*c,1)
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*c,1)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if var: craft.vary(mat,hue=.014,value=var,rough=.17,scale=23,seed=len(M))
    return mat

def plaster():
    """Photo granularity carries across the dado. Use one scale and shared maps."""
    import assets
    existed=set(bpy.data.images)
    for name,tint,rough,relief in [
        ('buff',(.211,.192,.143),.08,1.47),
        ('dado',(.091,.139,.114),-.06,.937),
        ('smoke',(.116,.108,.096),.089,1.28)]:
        M[name]=assets.pbr(P+name,'acg_paintedplaster017',scale_m=1.14,
                          mapping='object',axis='y',seed=11,per_object=False,
                          relief_mm=relief,variation=.21,tint=tint,rough_add=rough)
    for im in set(bpy.data.images)-existed:
        im.name=P+'Lime_'+im.name

def contact_print():
    """One metre-registered mask for contact wear on the two faces. The
    plaster map still supplies colour, relief and pores. No tile repeats.
    Red is booth dirt, green is cut-in paint, blue is auditorium soiling.
    """
    import numpy as np
    nx,nz=1920,1068
    shape=(nz,nx)
    rd=np.random.default_rng(SEED+1877)
    x=np.linspace(b.LEFT,b.RIGHT,nx,dtype='f')[None,:]
    z=np.linspace(0,b.H,nz,dtype='f')[:,None]
    def clouds(nx0,nz0):
        def split(n,k):
            u=np.linspace(0,k-1.0001,n,dtype='f')
            i=u.astype('i')
            return i,u-i.astype('f')
        a=rd.standard_normal((nz0,nx0),dtype='f')
        i,s=split(nx,nx0)
        j,t=split(nz,nz0)
        strip=a[:,i]*(1-s)+a[:,i+1]*s
        return strip[j]*(1-t[:,None])+strip[j+1]*t[:,None]
    fine=clouds(303,192)
    hair=clouds(688,31)
    patina=clouds(64,34)*.53+fine*.22+clouds(127,94)*.41+.19*rd.standard_normal(shape,dtype='f')
    wave=.004*patina+.0012*hair
    booth=np.zeros(shape,'f')
    house=np.zeros(shape,'f')
    recoat=np.zeros(shape,'f')
    def sat(m):return np.clip(m,0,1)
    def halo(dst,xc,zc,w,h,fade,strength,hard=0):
        # A field with rounded corners. Work inside the footprint of each stain.
        d=3*fade+.024
        ix=slice(*np.searchsorted(x[0],[xc-w-d,xc+w+d]))
        iz=slice(*np.searchsorted(z[:,0],[zc-h-d,zc+h+d]))
        u=np.maximum(0,abs(x[:,ix]-xc)-w)
        v=np.maximum(0,abs(z[iz,:]-zc)-h)
        dist=np.maximum(0,np.sqrt(u*u+v*v)+wave[iz,ix])
        dst[iz,ix]+=strength*(sat(1-dist/fade)**1.42 if hard else np.exp(-(dist/fade)**1.35))
    for tag,(xc,y,zc),h in OPENINGS:
        top=zc+h/2
        bottom=zc-h/2
        end=top+h+RISE[tag]+.078
        # Old distemper at the plate edge, and a thumb-shaped patch below the chain.
        for d in (-1,1):
            halo(booth,xc+d*.194,(bottom+end)/2,.026,(end-bottom)*.5,.021,.59)
            halo(booth,xc+d*.156,bottom-.083,.014,.012,.052,.44)
            halo(booth,xc+d*.151,bottom-.163,.006,.081,.016,.24)
        halo(booth,xc,bottom-.036,.208,.018,.037,.51)
        halo(booth,xc+.014,top+RISE[tag]-.092,.011,.032,.064,.45)
        halo(booth,xc+.033,SHAFT+.078,.021,.07,.046,.56)
        halo(recoat,xc+.01,zc+.185,.24,.446,.024,.56,True)
        # The inner edge stays dark. Dust drawn up by warm air feathers above
        # the bent flange, progressively less on the cooler two openings.
        halo(house,xc,zc,.231,h*.5+.079,.042,.78)
        halo(house,xc+.016,top+.105,.133,.022,.176,.52 if tag=='I' else .24)
        for d in (-1,1):
            q=rd.uniform(.48,1.19)
            halo(house,xc+d*.196,bottom-.091-.06*q,.017,.073*q,.048,.29*q)
            halo(house,xc+d*rd.uniform(.175,.209),bottom-.078-.105*q,.002,.103*q,.018,.237*q)
        halo(house,xc,bottom-.084,.191,.01,.067,.26)
    # Oily thumb arcs around the operating stations and hot spots on old conduit.
    for xc,zc,w,h in ((-.331,1.082,.051,.073),(.337,1.074,.053,.074),
                     (.0,1.071,.111,.07),(-1.121,.747,.04,.062),(1.121,.736,.04,.062)):
        halo(booth,xc,zc,w,h,.039,.68)
        halo(booth,xc-.025,zc-.007,w,.031,.085,.24)
        halo(booth,xc,zc*.5,.010,zc*.5,.013,.41)
        halo(recoat,xc-.004,zc+.002,w+.034,h+.025,.026,.79,True)
    halo(booth,1.417,1.32,.018,.042,.028,.47)
    halo(booth,1.417,1.036,.062,.017,.081,.19)
    halo(booth,.372,1.93,.054,.054,.065,.43)
    halo(booth,-.41,SHAFT,1.67,.002,.022,.12)
    halo(booth,-1.22,1.35,.0,.058,.046,.5)
    halo(recoat,1.233,.87,.216,.216,.028,.53,True)
    halo(house,-.745,1.17,.321,.406,.038,-.195,True)
    booth+=.39*sat(1-z/.34)**2
    booth+=.07*sat(1-abs(z-b.DADO)/.03)
    fibres=1+.25*patina+.103*hair
    booth=sat((booth+.03*patina)*fibres)
    house=sat(.23+(house+.052*patina+clouds(16,8)*.061)*fibres)
    mask=np.stack([booth,sat(recoat*fibres),house,np.ones(shape,'f')],axis=2).astype('f')
    im=bpy.data.images.new(P+'Contact_print',width=nx,height=nz,alpha=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(mask.ravel());im.update();im.pack()
    for name in ('buff','dado','smoke'):
        t=M[name].node_tree
        p=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
        new=t.nodes.new;link=t.links.new
        geo=new('ShaderNodeNewGeometry')
        sep=new('ShaderNodeSeparateXYZ');link(geo.outputs['Position'],sep.inputs[0])
        uv=new('ShaderNodeCombineXYZ')
        for j,i in enumerate((0,2)):
            u=new('ShaderNodeMath');u.operation='MULTIPLY_ADD'
            link(sep.outputs[i],u.inputs[0]);u.inputs[1].default_value=1/(b.W,b.H)[j]
            u.inputs[2].default_value=(.5,0)[j];link(u.outputs[0],uv.inputs[j])
        image=new('ShaderNodeTexImage');image.image=im;image.extension='EXTEND'
        link(uv.outputs[0],image.inputs[0])
        split=new('ShaderNodeSeparateXYZ');link(image.outputs[0],split.inputs[0])
        old=p.inputs['Base Color'].links[0].from_socket
        if name!='smoke':
            paint=new('ShaderNodeMixRGB');paint.blend_type='MULTIPLY'
            paint.inputs[2].default_value=(1.11,1.157,1.21,1)
            link(split.outputs[1],paint.inputs[0]);link(old,paint.inputs[1]);old=paint.outputs[0]
        dark=new('ShaderNodeMixRGB');dark.blend_type='MULTIPLY'
        dark.inputs[2].default_value=(.29,.25,.194,1) if name!='smoke' else (.31,.256,.234,1)
        dirt=split.outputs[2 if name=='smoke' else 0]
        link(dirt,dark.inputs[0]);link(old,dark.inputs[1]);link(dark.outputs[0],p.inputs['Base Color'])
        sheen=new('ShaderNodeMath');sheen.operation='MULTIPLY_ADD'
        link(dirt,sheen.inputs[0]);sheen.inputs[1].default_value=.11 if name=='smoke' else -.136
        link(p.inputs['Roughness'].links[0].from_socket,sheen.inputs[2]);link(sheen.outputs[0],p.inputs['Roughness'])


def stipple(mat,depth,scale=400,grain=(1,1,1)):
    """Broken reflected edges of old brush paint. Keep the pits sub-millimetre."""
    t=M[mat].node_tree; p=t.nodes.get('Principled BSDF')
    vec=t.nodes.new('ShaderNodeTexCoord')
    mul=t.nodes.new('ShaderNodeVectorMath');mul.operation='MULTIPLY'
    mul.inputs[1].default_value=grain
    t.links.new(vec.outputs['Object'],mul.inputs[0])
    n=t.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=scale
    n.inputs['Detail'].default_value=3.; n.inputs['Roughness'].default_value=.63
    t.links.new(mul.outputs[0],n.inputs[0])
    bump=t.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.38
    bump.inputs['Distance'].default_value=depth
    t.links.new(n.outputs[0],bump.inputs['Height'])
    t.links.new(bump.outputs[0],p.inputs['Normal'])


def finishes():
    plaster()
    contact_print()
    material('blacked_iron',(.026,.028,.029),.677,.295,.24)
    material('scuffed_iron',(.030,.026,.020),.711,.172,.32)
    stipple('blacked_iron',.00049,179,(1,1,.35))
    material('flange',(.037,.041,.040),.505,.36,.28)
    material('oxide',(.066,.037,.026),.51,.27,.27)
    stipple('flange',.00056,224,(1.,1.,.21))
    material('lampblack',(.015,.017,.017),.68,.04,.24)
    material('retouch',(.027,.029,.027),.64,.03,.28)
    material('black',(.019,.022,.021),.66,.04,.24)
    material('enamel',(.025,.031,.032),.36,.27,.23)
    material('repair',(.065,.083,.075),.44,.19,.17)
    material('gunmetal',(.121,.13,.123),.38,.73,.22)
    material('nickel',(.43,.41,.368),.30,.81,.17)
    material('brass',(.341,.197,.079),.365,.73,.24)
    material('aged',(.228,.145,.067),.42,.71,.21)
    material('zinc',(.238,.242,.202),.43,.63,.19)
    material('rubber',(.017,.014,.011),.73)
    material('lead',(.141,.144,.126),.45,.46,.22)
    material('bone',(.602,.49,.31),.47,.09)
    material('dial',(.492,.432,.334),.42,.28,.13)
    material('red',(.432,.056,.015),.34,.12)
    material('cable',(.021,.018,.015),.393,.04,.21)
    material('hemp',(.195,.157,.102),.79,.015,.25)
    material('pencil',(.155,.045,.022),.43,.05,.25)
    material('resin',(.143,.104,.060),.46,.07,.26)
    material('tobacco',(.044,.025,.016),.31,.08,.2)
    material('dust',(.32,.26,.184),.73)
    material('primer',(.246,.151,.082),.65,.06,.25)
    material('chip',(.40,.331,.212),.8,.0,.3)
    material('recoat',(.16,.149,.112),.68,.02,.19)
    material('oil',(.046,.032,.015),.25,.21,.29)
    material('bloom',(.232,.217,.181),.59,.11,.21)
    material('heat',(.148,.079,.048),.51,.43,.26)
    material('sill',(.153,.132,.095),.46,.15,.22)
    material('case',(.119,.124,.111),.38,.32,.15)
    material('bakelite',(.021,.016,.013),.227,.11,.19)
    material('paper',(.407,.318,.185),.75,0,.28)
    stipple('black',.0009,245,(1,.23,1))
    stipple('enamel',.00034,285,(1,1,.55))
    stipple('repair',.00038,310,(1,1,.45))
    stipple('case',.00041,425)
    stipple('paper',.00018,668)
    stipple('sill',.00073,364,(.23,1,1))
    stipple('gunmetal',.00021,324,(1,1,.5))
    stipple('lead',.00031,330,(1,1,1))
    glaze()

def edge_residue():
    """Baked dirt amount and return roughness. Only sampled on the outer 3-7 cm.
    The four interrupted fingertip pads sit near the latch and the lower edge.
    """
    import numpy as np
    nx,nz=768,960
    rd=np.random.default_rng(SEED+957)
    x,z=np.meshgrid(np.linspace(-.5,.5,nx)*(W+.004),np.linspace(-.5,.5,nz)*(b.VIEW_H+.005))
    grain=rd.normal(size=x.shape)
    def sat(v):return np.clip(v,0,1)
    edge=np.maximum(abs(x)/(W/2),abs(z)/(b.VIEW_H/2))
    # Perimeter deposit at the putty, one broad hand-wiped arc below
    d=((x-.021)**2+(z-.013)**2)**.5
    tide=np.interp(d,np.linspace(.1,.252,181),rd.uniform(.31,1,181))
    edge_tone=sat((edge-.78)*4.54)
    dirt=.028+.41*edge_tone**3+.02*grain
    dirt+=np.exp(-((d-.164)/.014)**2)*tide*.26*sat((-x-.005)*12)*sat((.035-z)*18)
    dirt+=np.exp(-((d-.14)/.002)**2)*tide*.12*sat((-x-.004)*12)*sat((.056-z)*15)
    # Small, downward cleaning streaks remaining near the top rail
    for u in [-.138,-.131,.142,.127]:
        v=u+(.1-z)*.025
        dirt+=np.exp(-((x-v)/.00155)**2)*np.exp(-((z-.12)/.099)**2)*.17
    # At the turn, soapy water has dried on the glass outside the wiped field.
    # A concentration of streaks rides on a much weaker film left by the cloth.
    arc=np.hypot(x-.059,z-.152+.0014*np.sin(x*36))
    tide=np.interp(arc,np.linspace(.09,.174,220),rd.uniform(.19,1,220))
    swept=sat((-x-.014)*21)*sat((.170-z)*20)
    dirt+=swept*tide*(.32*np.exp(-((arc-.144)/.014)**2)+.17*np.exp(-((arc-.130)/.003)**2))
    dirt+=swept*.13*np.exp(-((arc-.110)/.0021)**2)
    dirt+=.28*sat((-z-.113)*15)**2*(.72+.23*np.sin(82*x+2*np.sin(41*z)))
    dirt+=.15*sat((x-.092)*14)**2*(.6+.39*np.sin(z*25))
    oil=np.zeros_like(dirt)
    for x0,z0,angle,scale in FINGERTIPS:
        u=((x-x0)*cos(angle)+(z-z0)*sin(angle))/(.008*scale)
        v=((z-z0)*cos(angle)-(x-x0)*sin(angle))/(.011*scale)
        t=np.hypot(u+.11*np.sin(v*3),v+.18*u*u)
        press=sat((1.11-t)*2.2)
        ridge=sat(.5+.42*np.sin(61*t+.34*grain)+.24*grain)
        # The pad skidded towards the latch, leaving only part of the whorl.
        trail=np.exp(-((u+.21*v)*1.84)**2-((v+.76)*.70)**2)
        oil+=press*(.13+.59*ridge)*sat(.68+.40*u-.25*v)+.22*trail*sat(.58+.36*grain)
    dust=sat((dirt+.85*oil)*(.85+.26*grain))
    rough=sat(.062+dust*.46+.105*edge_tone+.11*sat((z-.122)*24))
    # Colour channel 0 is forward diffuse surface return, 1 is roughness
    data=np.stack([dust,rough,oil,np.ones_like(dust)],axis=2).astype('float32')
    im=bpy.data.images.new(P+'Sash_oils',width=nx,height=nz,alpha=False,float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel());im.update();im.pack()
    return im

def residue_nodes(t,val,glossy,addition,im,observation):
    # One reflection closure and a very weak diffuse component. The camera
    # sees the room and the screen directly through the uncoated central area.
    new=t.nodes.new;link=t.links.new
    tex=new('ShaderNodeTexImage');tex.image=im
    parts=new('ShaderNodeSeparateXYZ');link(tex.outputs[0],parts.inputs[0])
    link(parts.outputs[1],glossy.inputs['Roughness'])
    amount=new('ShaderNodeMath');amount.operation='MULTIPLY'
    link(parts.outputs[0],amount.inputs[0])
    if observation: link(val,amount.inputs[1])
    else: amount.inputs[1].default_value=.73
    tint=new('ShaderNodeVectorMath');tint.operation='SCALE'
    tint.inputs[0].default_value=(.23,.200,.171) if observation else (.09,.084,.065)
    link(amount.outputs[0],tint.inputs['Scale'])
    matte=new('ShaderNodeBsdfDiffuse');link(tint.outputs[0],matte.inputs[0])
    combined=new('ShaderNodeAddShader')
    link(matte.outputs[0],combined.inputs[0]);link(addition.outputs[0],combined.inputs[1])
    # Return from the distant screen blooms in the dirty margins. No extra
    # source of light. This side of the plate is lit through the compound.
    if observation:
        forward=new('ShaderNodeVectorMath');forward.operation='SCALE'
        forward.inputs[0].default_value=(.72,.74,.76)
        link(amount.outputs[0],forward.inputs['Scale'])
        frosted=new('ShaderNodeBsdfTranslucent');link(forward.outputs[0],frosted.inputs[0])
        pair=new('ShaderNodeAddShader')
        link(frosted.outputs[0],pair.inputs[0]);link(combined.outputs[0],pair.inputs[1])
        return pair
    return combined

def glass_motes(tag,cen,h,R):
    """Adhering grains. Clusters sit at the foot and beside the corners."""
    a=Parts(tag+'_Settled')
    r=random.Random(SEED+277*len(tag))
    for j in range(N_GRIT):
        side=r.choice((-1,1))
        if j%3:
            x=side*(W*.5-min(.036,r.expovariate(92)))
            z=r.uniform(-h*.49,h*.48)
        else:
            x=r.uniform(-W*.49,W*.49)
            z=-h*.5+min(.053,r.expovariate(93))
        if tag=='VIEW' and abs(x)<.115 and abs(z)<.115:continue
        size=.00016+.00072*r.random()**3
        y=-PLATE_THICK*.5-.00016
        a.add([(x-size,y,z),(x+.79*size,y,z-size*.44),(x+size,y,z+size*.63),
               (x-size*.46,y,z+size),(x,y-size*.4,z+.36*size)],
              [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],r.choice(['dust','lead','sill','chip','gunmetal']))
    ob=a.make(cen,R)
    ob.visible_shadow=False

def glaze():
    """Additional surface return only. No specular transmission paths to hide PRINT or LIFE."""
    im=edge_residue()
    for name,observation in [('optical',False),('plate',True),('crystal',False)]:
        mat=material(name,(.05,.08,.06))
        t=mat.node_tree; t.nodes.clear(); new=t.nodes.new; link=t.links.new
        tr=new('ShaderNodeBsdfTransparent')
        tr.inputs[0].default_value=(.998,.999,.998,1) if observation else (.971,.976,.974,1)
        gl=new('ShaderNodeBsdfAnisotropic')
        gl.inputs['Roughness'].default_value=.095 if observation else .059
        fres=new('ShaderNodeFresnel'); fres.inputs['IOR'].default_value=1.45
        # The transparent closure does not bend the ray. Evaluate air-to-
        # glass Fresnel on *both* faces, or the exit face goes into spurious
        # total reflection when the camera looks across the projection port.
        g=new('ShaderNodeNewGeometry')
        ratio=new('ShaderNodeMath');ratio.operation='MULTIPLY_ADD'
        ratio.inputs[1].default_value=1/1.48-1.48
        ratio.inputs[2].default_value=1.48
        link(g.outputs['Backfacing'],ratio.inputs[0])
        link(ratio.outputs[0],fres.inputs[0])
        val=fres.outputs[0]
        if name=='optical':
            # Let most of the reflection come from the incident glass-air
            # boundary. Both surfaces are still present at the frame edge.
            side=new('ShaderNodeMath');side.operation='MULTIPLY_ADD'
            side.inputs[1].default_value=-1.38;side.inputs[2].default_value=1.56
            link(g.outputs['Backfacing'],side.inputs[0])
            spec=new('ShaderNodeMath');spec.operation='MULTIPLY'
            link(val,spec.inputs[0]);link(side.outputs[0],spec.inputs[1]);val=spec.outputs[0]
        if observation:
            attr=new('ShaderNodeAttribute'); attr.attribute_name='edge'
            mul=new('ShaderNodeMath'); mul.operation='MULTIPLY'
            link(val,mul.inputs[0]); link(attr.outputs['Fac'],mul.inputs[1])
            val=mul.outputs[0]
        mix=new('ShaderNodeVectorMath');mix.operation='SCALE'
        mix.inputs[0].default_value=(.61,.7,.67) if observation else (.56,.65,.67)
        link(val,mix.inputs['Scale']);link(mix.outputs[0],gl.inputs[0])
        add=new('ShaderNodeAddShader'); link(tr.outputs[0],add.inputs[0]);link(gl.outputs[0],add.inputs[1])
        if name!='crystal':
            add=residue_nodes(t,attr.outputs['Fac'] if observation else None,gl,add,im,observation)
        link(add.outputs[0],new('ShaderNodeOutputMaterial').inputs[0])

def viewing_plate(tag,cen,h,R):
    # A paired surface with a gradual feather into the open centre. No vertical
    # face at that transition, which would show up as an internal reflection.
    a=Parts(tag+'_Plate')
    strength=[]
    for side in (-1,1):
        for j in range(4):
            # Each side is formed from paired arcs transitioning into a rectangle.
            v=[]; f=[]
            n=40
            for i in range(n+1):
                t=i/n
                ang=(t*.5-.75+j*.5)*pi
                u=[-1+2*t,1,1-2*t,-1][j]
                w=[-1,-1+2*t,1,1-2*t][j]
                # round the corners of the reflection, far outside all S4 sightlines
                cx=.01+.089*math.copysign(abs(cos(ang))**.29,cos(ang))
                cz=.132*math.copysign(abs(sin(ang))**.29,sin(ang))
                for k,fade in enumerate([0,.29,.61,.87,.96]):
                    p=k/4
                    v.append((cx*(1-p)+p*u*(W+.004)/2,side*PLATE_THICK*.5,cz*(1-p)+p*w*(h+.005)/2))
                    strength.append(fade*(.46 if j==2 else .91)*(.86+.105*sin(ang*9+.47)+.03*sin(ang*30)))
                    if i and k:
                        l=len(v)-1
                        f.append((l-6,l-5,l,l-1) if side==1 else (l-1,l,l-5,l-6))
            a.add(v,f,'plate')
    # physical ground edge, buried in the bedding
    def pt(i,side):return ((-1,1,1,-1)[i]*(W+.004)/2,side*PLATE_THICK*.5,(-1,-1,1,1)[i]*(h+.005)/2)
    for i in range(4):
        j=(i+1)%4
        a.add([pt(i,-1),pt(i,1),pt(j,1),pt(j,-1)],[(0,1,2,3)],'plate');strength.extend([1.]*4)
    ob=a.make(cen,R)
    uv=ob.data.uv_layers.new(name=P+'Oils_UV')
    for i,loop in enumerate(ob.data.loops):
        x,y,z=ob.data.vertices[loop.vertex_index].co
        uv.data[i].uv=(x/(W+.004)+.5,z/(h+.005)+.5)
    ob.data.attributes.new('edge','FLOAT','POINT').data.foreach_set('value',strength)
    return ob


# Partition, returns and glazing.
def wall():
    """Hermetic double-faced partition with blackened splay and recessed outer bead."""
    a=Parts('Firewall')
    limits=[b.LEFT,(b.PORTS[0][0]+b.VIEW[0])/2,(b.PORTS[1][0]+b.VIEW[0])/2,b.RIGHT]
    for i,(tag,(x,_,z),h) in enumerate(OPENINGS):
        def ring(y,margin):
            w=W/2+margin; d=h/2+margin
            return [(x-w,y,z-d),(x+w,y,z-d),(x+w,y,z+d),(x-w,y,z+d)]
        def outer(y):
            return [(limits[i],y,b.FLOOR),(limits[i+1],y,b.FLOOR),
                    (limits[i+1],y,b.H),(limits[i],y,b.H)]
        loops=[outer(b.FRONT),ring(b.FRONT,.017),ring(.061,.017),
               ring(b.WALL-.012,b.WALL_SPLAY-.003),ring(b.WALL-.009,b.WALL_SPLAY),
               ring(b.WALL-.009,b.WALL_SPLAY+.026),ring(b.WALL,b.WALL_SPLAY+.026),outer(b.WALL)]
        for j,m in enumerate(['buff','black','black','black','black','black','smoke']):
            for k in range(4):
                l=(k+1)%4
                a.add([loops[j][k],loops[j][l],loops[j+1][l],loops[j+1][k]],[(0,1,2,3)],m)
        # close the cut edges where the adjoining packages meet
        for k in ([0,2]+([3] if i==0 else [])+([1] if i==2 else [])):
            l=(k+1)%4
            a.add([loops[-1][k],loops[-1][l],loops[0][l],loops[0][k]],[(0,1,2,3)],'smoke')
    a.make()
    pl=Parts('Paint_return')
    prev=b.LEFT
    for x,y,z in b.PORTS:
        for l,r,height in ((prev,x-.218,b.DADO),(x-.218,x+.218,z-b.PORT_H/2-.045)):
            pl.box(((l+r)/2,.00074,height/2),(r-l,.0019,height),'dado')
        prev=x+.218
    pl.box(((prev+b.RIGHT)/2,.00074,b.DADO/2),(b.RIGHT-prev,.0019,b.DADO),'dado')
    pl.make()
    base=Parts('Cove',.0015)
    base.box((0,-.006,.043),(b.W,.014,.086),'black')
    base.box((0,-.014,.009),(b.W,.01,.018),'enamel')
    base.box((0,-.009,.086),(b.W,.008,.006),'repair')
    base.make()

def outer_fittings(tag,cen,h,R):
    """The frame is bottom-pivoted, with little top spring bolts for adjustment.
    All of this is on the reverse, where the house sees the inside of the lining.
    """
    a=Parts(tag+'_House_hardware')
    clips=Parts(tag+'_Cleats',.00042)
    for s in (-1,1):
        x=s*(W/2+.008)
        # lower pivot pin and folded angle
        pin=-h/2-.008
        clips.box((x,.0083,pin+.007),(.010,.003,.024),'gunmetal')
        a.disc((x,.011,pin),.0058,.013,'gunmetal',XROT,18)
        a.disc((x,.011,pin),.0034,.023,'lead',XROT,16)
        # spring-loaded clip alongside the top corner, plunger pointing up
        pl=h/2-.021
        clips.box((x,.0093,pl),(.011,.004,.062),'enamel')
        for z1 in (pl-.019,pl+.017):
            a.disc((x,.014,z1),.0057,.008,'gunmetal',I3,16)
        a.disc((x,.014,pl+.009),.0031,.056,'lead',I3,14)
        a.torus((x,.014,pl-.024),.004,.001,'gunmetal',I3,16,5)
        a.wire([(x,.014,pl-.017),(x,.014,pl-.028),(x,.016,pl-.031),(x,.022,pl-.033)],.0024,'gunmetal',7)
        # putty clamp on the top edge
        clips.box((x*.64,.0084,h/2+.008),(.03,.004,.012),'enamel')
        screw(a,(x*.64,.0105,h/2+.008),.004,'gunmetal',rot('X',-pi/2))
        screw(a,(x*.79,.0085,-h/2-.008),.0036,'gunmetal',rot('X',-pi/2))
    clips.make(cen,R);a.make(cen,R)

def outer_paint(tag,pos,h):
    # The folds in the reveal are visible in the fan's return light. Run the
    # brush and seams along the splay, not across it. Only muted carbon greys.
    x,y,z=pos
    rd=random.Random(SEED+931*len(tag))
    a=Parts(tag+'_House_returns')
    rise=b.WALL_SPLAY-.003-.017; run=b.WALL-.012-.061
    for d in (-1,1):
        for cap in (False,True):
            def surface(l,t,lift=.00015):
                depth=.061+t*run
                off=.017+rise*t-lift
                if cap:return (x+l,depth,z+d*(h/2+off))
                return (x+d*(W/2+off),depth,z+l)
            for j in range(19):
                centre=rd.uniform(-.155,.155)
                if not cap:centre*=h/.305
                width=rd.uniform(.00065,.0036)
                front=rd.uniform(.0,.63);end=rd.uniform(front+.118,min(front+.66,1.0))
                skew=rd.uniform(-.005,.005)
                v=[];f=[]
                for k in range(12):
                    p=k/11
                    t=front+(end-front)*p
                    w=width*(.18+.82*sin(p*pi)**.56)
                    u=centre+skew*p+rd.uniform(-.00046,.00046)
                    for side in (-1,1):
                        v.append(surface(u+w*side*rd.uniform(.37,.66),t,.00014+.000031*(j%8)))
                    if k:f.append((2*k-2,2*k,2*k+1,2*k-1))
                a.add(v,f,rd.choice(['lampblack','lampblack','retouch','retouch','retouch']))
            if cap:
                # Pressed join between horizontal return and upright
                for side in (-1,1):
                    v=[]
                    for t in (0,1):
                        for margin in (.0005,.006):
                            v.append(surface(side*(W/2+.017+rise*t-margin),t,.0005))
                    a.add(v,[(0,1,3,2)],'enamel')
                    a.wire([v[1],v[3]],.00068,'lampblack',6)
            # Rivet pair close to back edge of the pressed liner
            for l in (-1,1):
                R=rot('X',0 if d<0 else pi) if cap else rot('Y',-d*pi/2)
                R=rot('X',d*math.atan2(rise,run))@R if cap else rot('Z',-d*math.atan2(rise,run))@R
                where=surface((.13 if cap else h*.425)*l,.81,.00035)
                a.turn(where,[(.0057,-.001),(.0053,.0004),(.0033,.0014),(.001,.00164)],
                    'enamel',R,16)
        # Flecked charcoal paint around a couple of pins in the facing
        r=pos[0]+d*(W/2+b.WALL_SPLAY+.010)
        for k in range(17):
            v=z+rd.choice([-1,1])*(h/2+b.WALL_SPLAY-.014)+rd.uniform(-.013,.013)
            flake(a,(r+rd.uniform(-.004,.006),b.WALL-.00078,v),rd.uniform(.0016,.008),
                  rd.uniform(.00026,.0024),rd.choice(['retouch','case','gunmetal','enamel']),rd.uniform(-2,2),count=6)
    a.make()

def paint_boundary():
    # Uneven cut-in where the dull green has been brushed up to the old line
    a=Parts('Dado_cut_in')
    rd=random.Random(SEED+8)
    for l,r in ((b.LEFT,b.PORTS[0][0]-.218),(b.PORTS[0][0]+.218,b.PORTS[1][0]-.218),
                (b.PORTS[1][0]+.218,b.RIGHT)):
        count=math.ceil((r-l)/.0052)
        f=[];v=[];m=[]
        for i in range(count+1):
            x=l+(r-l)*i/count
            level=b.DADO+.0016+.00112*sin(12*x+.4)+.00065*sin(29*x)+.00036*sin(139*x)+rd.uniform(-.00049,.00052)
            v.extend([(x,-.000283,b.DADO-.002),(x,-.000283,level),(x,-.000228,level+rd.uniform(.00018,.00123))])
            if i:
                n=3*i
                f.extend([(n-3,n,n+1,n-2),(n-2,n+1,n+2,n-1)])
                m.extend(['dado','repair' if rd.random()>.16 else 'sill'])
        a.add(v,f,m)
    a.make()

def liner_seams(tag,pos,h):
    """Lapped lining at the house end. Local -Y is into the hole, X runs
    along its depth. The two flanges have a dark backing and a turned edge.
    No parts project past the clear width of the opening.
    """
    x,_,z=pos
    run=b.WALL-.012-.061
    rise=b.WALL_SPLAY-.020
    slope=math.atan2(rise,run)
    half=math.hypot(run,rise)*.5
    rd=random.Random(SEED+int(x*615))
    for side in (-1,1):
        name=tag+('_West' if side<0 else '_East')
        c=(x+side*(W*.5+.017+rise*.5),.061+run*.5,z)
        R=rot('Z',-side*(pi/2+slope))
        strap=Parts(name+'_Return_fold',.00072,3)
        metal=Parts(name+'_Return_fittings')
        marks=Parts(name+'_Burnish')
        fold='blacked_iron' if tag=='VIEW' else 'flange'
        lip=-side*(half-.0095)
        length=h+.094
        strap.box((lip,-.00066,0),(.020,.0018,length),'rubber')
        strap.box((lip,-.00215,0),(.015,.0022,length),fold)
        strap.box((lip-side*.0067,-.00325,0),(.0029,.0026,length),fold if tag=='VIEW' else 'enamel')
        # Where the split trim meets the bed of the sight glass, an offset
        # leaf can be unscrewed to ease out the inner frame for cleaning.
        toe=side*(half-.0165)
        strap.box((toe,-.00072,0),(.029,.0018,h+.037),'lampblack')
        if tag=='VIEW':
            gap=.047 if side==1 else -.023
            for sign in (-1,1):
                span=h*.5+.017
                strap.box((toe,-.00179,(sign*span+gap)*.5),(.025,.00214,span-sign*gap-.003),
                          'blacked_iron' if sign*side==1 else 'scuffed_iron')
            for j,v in enumerate((-.151,-.053,.079,.166)):
                u=toe+rd.uniform(-.001,.001)
                v+=rd.uniform(-.01,.01)
                metal.disc((u,-.0032,v),.0083,.0014,'oil',n=18)
                screw(metal,(u,-.0039,v),.0062,'flange' if j!=2 else 'gunmetal',detail=7)
        else:
            strap.box((toe,-.0018,0),(.025,.0022,h+.038),'flange')
        # Carriage heads and darkened witness marks. The lowest half of the
        # back lining is dull where decades of cleaners have rubbed it.
        for j,v in enumerate((-.365,.013,.335)):
            v=h*v+rd.uniform(-.012,.012)
            u=lip+rd.uniform(-.001,.001)
            metal.disc((u,-.0033,v),.0064,.0012,'oil',n=14)
            metal.turn((u,-.0039,v),[(.00555,0),(.0055,.00093),(.0043,.00272),(.002,.00318)],
                       'gunmetal' if j==1 else 'enamel',n=16)
            if tag=='VIEW' and j>0:
                flake(marks,(u,-.00332,v-.028),.058,.0057,'oxide',-pi/2+.023,count=19)
                flake(marks,(u+.001,-.00337,v-.038),.081,.0019,'oil',-pi/2+.016,count=18)
        for j in range(26 if tag=='VIEW' else 10):
            at_lip=rd.random()<.72
            u=(lip+side*.005 if at_lip else toe-side*.009)+rd.uniform(-.0026,.0021)
            v=rd.gauss(rd.choice([.11,-.072,.025]),.028)
            l=rd.uniform(.004,.032);w=rd.uniform(.001,.005)
            angle=pi*.5+rd.uniform(-.16,.16)
            y=-.00335 if at_lip else -.00297
            flake(marks,(u,y,v),l,w,rd.choice(['oxide','rubber','oxide','lampblack']),angle,count=8)
            flake(marks,(u,y-.00011,v-.00032),l*.68,w*.46,
                  rd.choice(['heat','case','gunmetal']),angle,count=7)
        if tag=='VIEW':
            # Sparse, grouped brush scuffs across the lining between the folds.
            for i in range(54):
                u=rd.uniform(-.015,.011)
                v=rd.gauss(rd.choice([.108,.061,-.012]),.016)
                flake(marks,(u,-.00046-.000021*(i%5),v),rd.uniform(.009,.048),
                      rd.uniform(.00048,.00245),rd.choice(['lampblack','blacked_iron','lampblack','scuffed_iron']),
                      rd.uniform(-.19,.13)*side,count=8)
        strap.make(c,R);metal.make(c,R);marks.make(c,R)

def house_lip(tag,pos,h):
    """The house sees the return of the steel liner, folded down over the
    painting stop. Nothing intrudes on the beam or the projectionist's view.
    """
    x,_,z=pos
    w=W/2+b.WALL_SPLAY; a=h/2+b.WALL_SPLAY
    heel=Parts(tag+'_Folded_sill',.0012,3)
    heel.box((x,b.WALL-.0098,z-a+.0015),(2*w+.024,.0192,.0048),'flange')
    heel.box((x,b.WALL-.0029,z-a-.005),(2*w+.021,.0058,.013),'gunmetal' if tag=='I' else 'flange')
    heel.box((x,b.WALL-.0039,z+a+.017),(2*w+.038,.0068,.006),'flange')
    heel.make()
    a1=Parts(tag+'_Frame_rivets')
    rd=random.Random(325+int(x*231))
    for s in (-1,1):
        for d in (-1,1):
            u=x+d*(w+.0105)
            v=z+s*(a*.432+rd.uniform(-.015,.011))
            a1.disc((u,b.WALL-.001,v),.009,.00078,'lampblack',n=18)
            a1.turn((u,b.WALL-.0008,v),[(.006,.0),(.0054,.00046),(.0022,.0008)],
                  rd.choice(['case','gunmetal','lead']),rot('X',-pi/2),16)
    # The sill collects dust just clear of the glass. A clean rubbed streak
    # interrupts this deposit near the adjuster on the projection lights.
    for i in range(35):
        u=rd.uniform(-w+.008,w-.008)
        if -.11<u<-.04 and tag!='VIEW':continue
        flake(a1,(x+u,b.WALL-.0095,z-a+.004),rd.uniform(.007,.031),
              rd.uniform(.002,.0076),rd.choice(['bloom','sill','lead','heat']),rd.uniform(-.24,.24),True,6)
    a1.make()


def exterior(tag,pos,h):
    x,y,z=pos
    outer=W+2*b.WALL_SPLAY; tall=h+2*b.WALL_SPLAY
    coat={'I':'flange','VIEW':'enamel','II':'black'}[tag]
    frame(Parts(tag+'_House_trim',.0021,3),outer,tall,.025,.008,b.WALL-.005,coat).make(pos)
    frame(Parts(tag+'_House_bead',.0008),outer-.003,tall-.003,.005,.005,b.WALL-.0026,'enamel').make(pos)
    frame(Parts(tag+'_Shadow',.00055),outer+.034,tall+.034,.004,.004,b.WALL-.0024,'enamel').make(pos)
    a=Parts(tag+'_Escutcheon')
    for s in (-1,1):
        for d in (-1,1):
            a.turn((x+(outer/2+.01)*s,b.WALL-.001,z+d*(tall/2-.015)),
                    [(.004,-.00065),(.0038,-.00035),(.0028,0),(.001,.0008)],'gunmetal',rot('X',-pi/2),12)
        # narrow horizontal seam from the bent return into the flange
        a.box((x,b.WALL-.0024,z+(tall/2+.006)*s),(outer,.0023,.0011),'gunmetal')
    a.make()

def frame(a,w,h,t,deep,y,m):
    for sign in (-1,1):
        a.box((sign*(w+t)/2,y,0),(t,deep,h),m)
        a.box((0,y,sign*(h+t)/2),(w+2*t,deep,t),m)
    return a

def sash(tag,pos,h):
    x,y,z=pos
    tilt=TILT_VIEW if tag=='VIEW' else TILT_OPTICAL
    R=rot('X',tilt)
    cen=(x,GY,z)
    # Recessed steel surround and the tilting, separately glazed sash
    frame(Parts(tag+'_Angle',.001),W,h,.0175,.014,.001,'enamel').make(pos)
    frame(Parts(tag+'_Bedding',.0007),W+.023,h+.023,.006,.063,.034,'black').make(pos)
    frame(Parts(tag+'_Sash',.0009),W+.004,h+.005,.012,.016,0,'gunmetal').make(cen,R)
    frame(Parts(tag+'_Putty',.00045),W,h+.003,.006,.009,0,'rubber').make(cen,R)
    # The 6 mm observation glass loses its reflections completely in the central sightline.
    if tag=='VIEW':
        pane=viewing_plate(tag,cen,h,R)
    else:
        pane=Parts(tag+'_Plate').box((0,0,0),(W+.004,PLATE_THICK,h+.005),'optical').make(cen,R)
        uv=pane.data.uv_layers.new(name=P+'Glazing_UV')
        for i,loop in enumerate(pane.data.loops):
            u,v,w=pane.data.vertices[loop.vertex_index].co
            uv.data[i].uv=(u/(W+.004)+.5,w/(h+.005)+.5)
    pane.visible_shadow=False
    glass_motes(tag,cen,h,R)
    if tag=='I': patch(R)
    exterior(tag,pos,h)
    outer_fittings(tag,cen,h,R)
    outer_paint(tag,pos,h)

def scatter_density():
    """Plate I. Procedural fixed silvering, fine wipe trails and lint.

    The packed channels are values of scatter into the booth and the extra
    forward component in the house. The high values really are very local.
    """
    import numpy as np
    nx,nz=640,432
    rd=np.random.default_rng(SEED+12)
    x,z=np.meshgrid(np.linspace(-1,1,nx),np.linspace(-1,1,nz))
    def field(fx,fz):
        # cubic interpolation of random control grids
        u=(x+1)*fx*.5; v=(z+1)*fz*.5
        r=rd.normal(size=(fz+2,fx+2))
        i=u.astype(int); j=v.astype(int)
        u-=i;v-=j;u=u*u*(3-2*u);v=v*v*(3-2*v)
        return (r[j,i]*(1-u)+r[j,i+1]*u)*(1-v)+(r[j+1,i]*(1-u)+r[j+1,i+1]*u)*v
    def sat(a):return np.clip(a,0,1)
    # Soft penumbra of the aperture itself; keep all spill inside the cone.
    # The lint and silvering peter out sooner on the upper, better
    # cleaned corner, while the clear aperture stays the same size.
    fall=sat((1-abs(x))/(.27+.143*sat(.66*x+.62*z)))*sat((1-abs(z))/(.34+.08*sat(z)))
    fall=fall**1.8
    cloud=.48*field(5,4)+.31*field(16,12)+.21*field(49,29)+.18*field(100,6)
    fibres=rd.normal(size=(nz,nx))
    haze=np.exp(.84*cloud+.39*fibres)
    # A pass of the cloth pushed dirt along a crescent
    d=np.sqrt((x+.72)**2+(.67*z-1.73)**2)+.014*cloud
    # Scored cloth filaments and a small accumulation left at the turn
    trail=field(10,9)
    haze+=.47*np.exp(-((z+.29+.17*x+.061*trail)/.45)**2)*sat(.9+trail)*sat(.8-x*x)
    stroke=sat((d-1.65+.036*trail)*13)*sat((2.29-d+.020*trail)*15)
    haze*=1-.49*stroke*sat(.79+.31*trail)
    haze+=.49*np.exp(-((d-2.295)/.046)**2)*(.83+.2*np.sin(d*224)+.26*np.sin(d*434))
    haze+=.22*stroke*sat(np.cos(d*144)+.4*np.cos(d*467))**3
    # A crescent of silvered grit crosses the light, never the whole glass.
    # Let the wear go on at both sides of the lit patch.
    bent=np.hypot(x+.81,.684*z-1.06)+.011*trail
    rim=np.exp(-((bent-1.39)/.061)**2)*sat(.73+.38*field(25,19))
    haze*=.72+.65*sat((bent-1.31)*8)
    haze+=(1.21+.78*np.sin(254*bent)+1.12*sat(fibres))*rim
    density=.29*haze
    for i in range(N_SPECKS):
        if i%3:
            px=rd.integers(9,nx-9); py=rd.integers(9,nz-9)
        else:
            px=int(np.clip(rd.normal(.48*nx,.175*nx),9,nx-9))
            py=int(np.clip(rd.normal((.53-(px/nx-.5)*.24)*nz,.16*nz),9,nz-9))
        a,c=np.meshgrid(np.arange(-8,9),np.arange(-8,9))
        size=.32+rd.random()**2*2.35; skew=rd.normal()*.48
        dist=((a+c*skew)**2+c**2)/size**2
        density[py-8:py+9,px-8:px+9]+=rd.uniform(.18,1)**3*18*(np.exp(-dist)+.022*np.exp(-dist*.13))
    # Tiny cloth fibre on the lower right, caught across the wipe.
    for t in np.linspace(0,1,84):
        px=int(nx*(.586+.081*t))
        py=int(nz*(.275+.019*sin(t*6.14)+.047*t))
        density[py-1:py+2,px:px+2]+=3.24*max(0,sin(t*pi))**.54
    density*=fall
    r2=x*x+(.685*z)**2
    forward=fall*((.028+.26*haze)*np.exp(-3*r2)+
                  (2.35+.42*cloud)*np.exp(-12*r2)+HOUSE_PEAK*np.exp(-r2/.018))
    # A spatially varying response to light and shade passing the gate.
    falloff=sat(.46+.45*np.cos(5.8*x-1.2*z+cloud*.51))
    data=np.stack([density,forward,falloff,np.ones_like(x)],axis=2).astype('float32')
    im=bpy.data.images.new(P+'Fixed_scatter',width=nx,height=nz,alpha=False,float_buffer=True,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel()); im.update(); im.pack()
    return im

def patch(R):
    mat=material('EMIT_I_glazing',(.7,.8,.8))
    mat.cycles.emission_sampling='NONE'
    t=mat.node_tree;t.nodes.clear();new=t.nodes.new;link=t.links.new
    tex=new('ShaderNodeTexImage'); tex.image=scatter_density()
    tex.extension='CLIP';tex.location=(-850,0)
    channels=new('ShaderNodeSeparateXYZ'); channels.location=(-590,0)
    link(tex.outputs[0],channels.inputs[0])
    geom=new('ShaderNodeNewGeometry');geom.location=(-580,360)
    screen=new('ShaderNodeMath'); screen.operation='MULTIPLY_ADD';screen.label='Forward peak + fixed scatter'
    link(geom.outputs['Backfacing'],screen.inputs[0])
    link(channels.outputs[1],screen.inputs[1]); link(channels.outputs[0],screen.inputs[2])
    tint=new('ShaderNodeVectorMath');tint.operation='SCALE';tint.location=(-170,0)
    tone=new('ShaderNodeMixRGB');tone.location=(-315,-258)
    tone.inputs[1].default_value=(.774,.866,.792,1)
    tone.inputs[2].default_value=(.736,.832,.893,1)
    link(geom.outputs['Backfacing'],tone.inputs[0]);link(tone.outputs[0],tint.inputs[0])
    change=new('ShaderNodeMath');change.operation='MULTIPLY_ADD'
    change.label='Shifting shadow in the projected light'
    change.inputs[2].default_value=1.
    link(channels.outputs[2],change.inputs[0])
    for frame in range(0,b.WHITE+4,2):
        k=.46*sin(frame*.113+.3)+.19*sin(frame*.059)
        change.inputs[1].default_value=k if frame<b.PICTURE_END else 0.
        change.inputs[1].keyframe_insert('default_value',frame=frame)
    mod=new('ShaderNodeMath');mod.operation='MULTIPLY'
    link(screen.outputs[0],mod.inputs[0]);link(change.outputs[0],mod.inputs[1])
    link(mod.outputs[0],tint.inputs['Scale'])
    tr=new('ShaderNodeBsdfTransparent');tr.location=(30,210)
    em=new('ShaderNodeEmission');em.label='Mean flux through gate'
    link(tint.outputs[0],em.inputs[0])
    b.projected_level(em.inputs[1],'default_value',WHITE_GLASS,ARC_POWER)
    add=new('ShaderNodeAddShader'); add.location=(225,180)
    link(tr.outputs[0],add.inputs[0]);link(em.outputs[0],add.inputs[1])
    out=new('ShaderNodeOutputMaterial'); out.location=(415,180);link(add.outputs[0],out.inputs[0])
    w,h=b.beam_size(GY)
    cen=b.ray(0,GY)
    # On the incident face. The lens beam sees the outward normal (-Y),
    # the audience the reverse and a much hotter forward scattering peak.
    offset=(cen.z-b.PORTS[0][2])*math.tan(-TILT_OPTICAL)
    cen.y+=offset-PLATE_THICK*.5-.00013
    a=Parts('I_Arc_footprint')
    a.add([(w*u/2,0,h*v/2) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]],[(0,1,2,3)],'EMIT_I_glazing')
    ob=a.make(cen,R);ob.visible_shadow=False;ob.visible_diffuse=False;ob.visible_glossy=False
    ob.visible_transmission=False;ob.visible_volume_scatter=False
    uv=ob.data.uv_layers.new(name=P+'Plate_UV')
    for l,co in enumerate([(0,0),(1,0),(1,1),(0,1)]): uv.data[l].uv=co

# Worn steel, bedding compound and painted sill.
def flake(a,p,length,width,m,angle=0,top=False,count=9,slope=0):
    """A narrow, torn patch of undercolour. Thickness and direction follow the surface."""
    x,y,z=p
    path=[]; f=[]
    for i in range(count+1):
        t=i/count
        u=length*(t-.5)
        amp=width*(sin(pi*t)**.35 if 0<i<count else .085)
        wander=width*.165*sin(i*1.94)
        for side in (-1,1):
            v=amp*side*rng.uniform(.19,.73)+wander
            j=u*cos(angle)-v*sin(angle)
            k=u*sin(angle)+v*cos(angle)
            depth=slope*u+.000022*rng.random()
            path.append((x+j,y+k,z+depth) if top else (x+j,y-depth,z+k))
        if i: f.append((2*i-2,2*i,2*i+1,2*i-1))
    return a.add(path,f,m)

def eroded_arris(a,v,m,k,seed):
    # Keep the measured outline. Split only painted breaks and vary each
    # fragment's cut on the way around the edge, so chips are not tile-shaped.
    rd=random.Random(seed)
    fine=list(v[:k]);faces=[];finish=[]
    for i in range(len(v)//k-1):
        l=i*k
        worn=any(m[l+j]!='sill' for j in (2,3,4))
        steps=4 if worn else 1
        for step in range(steps):
            w=(step+1)/steps
            n=len(fine)-k
            for j in range(k):
                p=Vector(v[l+j]).lerp(Vector(v[l+j+k]),w)
                if worn and j in (2,3,4,5):
                    p.x+=rd.uniform(-.000239,.000239)
                    if j in (2,3):p.y+=rd.uniform(-.00023,.00027)
                    if j in (4,5):p.z+=rd.uniform(-.00029,.00023)
                fine.append(tuple(p))
                t=(j+1)%k
                faces.append((n+j,n+t,n+t+k,n+j+k))
                coat=m[l+j]
                if coat=='chip':
                    coat=rd.choices(['chip','primer','bloom','dust'],[.26,.20,.27,.27])[0]
                elif worn and 2<j<5 and rd.random()<.29:coat='sill'
                finish.append(coat)
    faces.extend([tuple(reversed(range(k))),tuple(range(len(fine)-k,len(fine)))])
    a.add(fine,faces,finish+['sill','sill'])

def ledge(tag,x,foot):
    """Front arris has been repainted twice. A few true gouges break the silhouette."""
    top=foot-.033
    a=Parts(tag+'_Ledge')
    n=159
    v=[];m=[]
    corner={'I':.189,'VIEW':-.197,'II':-.164}[tag]
    marks=[(corner,.024,.0042),(.053,.029,.0015)]
    for j in range(7):
        marks.append((rng.uniform(-.21,.21),rng.uniform(.004,.017),rng.uniform(.0005,.0034)))
    for i in range(n+1):
        u=((i-1)/(n-2)-.5)*.4468
        if i in (0,n):u=math.copysign(.225,u)
        loss=sum(max(0,1-abs((u-c)/w))**.7*d for c,w,d in marks)*rng.uniform(.64,1.3)
        depth=.00154+loss
        profile=[(.0015,-.024),(.0015,0),(-.0735+depth*.93,0),(-.0735+depth*.50,-depth*.14),
                 (-.0735+depth*.18,-depth*.42),(-.0735,-depth),(-.0735,-.0227),
                 (-.07315,-.02352),(-.0722,-.024)]
        if i in (0,n):
            profile=[(-.035+.969*(q+.035),-.012+.90*(r+.012)) for q,r in profile]
        v.extend((x+u,q,top+r) for q,r in profile)
        if i:
            k=len(profile)
            for j in range(k):
                material='sill'
                if 2<=j<=4 and loss>.00054 and rng.random()<.93:
                    material='primer' if j==2 else ('chip' if loss>.00183 and rng.random()<.72 else 'heat')
                m.append(material)
    eroded_arris(a,v,m,k,SEED+len(tag)*19)
    # Historical scuffs, gritty crumbs of putty at the ends of the channel
    for j in range(33):
        x0=x+rng.uniform(-.208,.209); ratio=abs(x0-x)
        if ratio<.11 and rng.random()<.65:continue
        flake(a,(x0,-.07359,top-rng.uniform(.006,.020)),rng.uniform(.002,.019),
              rng.uniform(.00038,.0027),rng.choice(['lead','primer','chip','oil']),rng.uniform(-.3,.3),count=6)
    for j in range(41):
        c=rng.choice([-.179,.145,.01])
        u=max(-.216,min(.216,rng.gauss(c,.021)))
        flake(a,(x+u,rng.uniform(-.065,-.039),top+.000095),rng.uniform(.001,.012),
             rng.uniform(.00034,.0022),rng.choice(['lead','heat','chip','gunmetal']),rng.uniform(-.37,.37),True,5)
    for i in range(38):
        u=max(-.221,min(.221,rng.gauss(rng.choice([-.166,.155]),.031)))
        y=rng.uniform(-.051,-.032); d=.0015*rng.random()**1.6+.0003
        a.add([(x+u,y,top-.0002),(x+u+d,y+d*.26,top),(x+u-d,y+d*.61,top),
               (x+u+.4*d,y+.15*d,top+.66*d)],[(0,1,3),(1,2,3),(2,0,3)],rng.choice(['chip','black','dust']))
    a.make()
    brace=Parts(tag+'_Lip',.00064)
    brace.box((x,-.028,foot-.059),(.424,.058,.004),'enamel')
    for d in (-1,1):
        u=x+d*.141
        brace.box((u,-.0195,foot-.067),(.033,.041,.012),'lead')
        brace.box((u,-.004,foot-.080),(.033,.008,.024),'gunmetal')
    brace.make()

def sash_hardware(tag,pos,h):
    x,y,z=pos
    a=Parts(tag+'_Hinge_pins')
    leaf=Parts(tag+'_Sash_clips',.00044)
    u=x-W/2-.008
    hand='aged' if tag=='VIEW' else 'gunmetal'
    for side in (-1,1):
        v=z+side*(h/2-.061)
        for j in range(3):
            a.turn((u,-.009,v+(j-1)*.0155),
               [(.0043,-.0073),(.0058,-.0066),(.0058,.0067),(.0048,.0073)],hand if j==1 else 'enamel',I3,20)
        a.disc((u,-.009,v),.0037,.048,'gunmetal',I3,16)
        a.turn((u,-.009,v+.023),[(.0055,0),(.0055,.0012),(.004,.0024),(.001,.003)],'zinc',I3,16)
        for j in (-1,1):
            leaf.box((u,-.0072,v+.0305*j),(.014,.0025,.015),'gunmetal')
            screw(a,(u,-.0085,v+.031*j),.0037,hand)
        # Spring clip inside the falling plate's path, to lift the glass for cleaning
        p=x+W/2+.008
        v+=.009 if side==1 else .014
        a.disc((p,-.0077,v),.0077,.00269,'rubber')
        a.disc((p,-.0108,v),.007,.0062,'lead')
        leaf.box((p,-.0105,v-.012),(.011,.004,.029),'gunmetal',rot('Y',.041))
        a.torus((p,-.0143,v),.0055,.0007,'aged',n=20,k=6)
        screw(a,(p,-.0145,v),.0046,'nickel')
        leaf.box((p,-.0129,v-.022),(.010,.004,.006),hand)
        for d in (-1,1):
            screw(a,(x+d*.134,-.00625,z+side*(h/2+.0083)),.0044,'gunmetal')
    a.make();leaf.make()

def track_repairs(tag,x,z,h):
    """Paint loss on the bends of the channels, the pale witness of a wrench,
    and clusters of dents below a handspan left free at the centre of the sill.
    Parts are thin irregular islands that don't alter the port's clear width.
    """
    foot=z-h/2
    top=foot-.033
    a=Parts(tag+'_Service_wear')
    rd=random.Random(SEED+int(x*1332))
    for side in (-1,1):
        rail=x+side*(W*.5+.0415)
        # The iron has been brushed over in situ. Paint bridging the rolled
        # edge of the rail breaks up in raised flakes around the fixing.
        for i in range(17 if tag=='I' else 9):
            u=rail-side*rd.uniform(.0183,.0235)
            v=rd.gauss(rd.choice([z-.102,z+.016,z+.153]),.027)
            q=rd.uniform(.0034,.027); w=rd.uniform(.0011,.0046)
            ang=pi/2+rd.uniform(-.11,.11)
            flake(a,(u,-.02914,v),q,w,'oxide',ang,count=6)
            flake(a,(u,-.02924,v),q*rd.uniform(.41,.91),w*.58,
                  rd.choice(['gunmetal','lead','case','heat']),ang,count=6)
        # Lower arris was scrubbed down to a dark undercoat, then nicked
        # through to the birch. Dust settles into the little trenches.
        for i in range(24 if tag=='I' else 11):
            # One end sees repeated use as a rest for the tools. On the
            # other, old damage survives as a few dark shallow nicks.
            clean=side<0 and tag=='I'
            u=x+side*min(.212,max(.06,rd.gauss(.180 if clean else .166,.031)))
            v=top-rd.uniform(.0041,.0093)
            if i%4==0: v=top-rd.uniform(.013,.021)
            l=rd.uniform(.0048,.023)
            w=rd.uniform(.0007,.0038)
            t=rd.uniform(-.13,.14)
            if clean:
                l*=.66
                w*=.49
            flake(a,(u,-.07372,v),l,w,'oxide',t,count=8)
            if i%3:
                flake(a,(u+.0004,-.07384,v+.0003),l*.67,w*.63,
                      rd.choice(['primer','chip','bloom','dust']),t+.014,count=6)
        # Patch of small staple holes near an old note, dimples on the wood.
        if tag=='I' and side==1:
            for u in (.109,.1198):
                a.disc((x+u,-.07359,top-.014-.067*(u-.109)),.00139,.00048,'oil',n=11)
                a.disc((x+u,-.07387,top-.014-.067*(u-.109)),.00081,.00024,'rubber',n=9)
        # Worn edge on the channel lip, with bruising from a wrench near
        # the screws. Avoid breaking up the face everywhere.
        for d in (-1,1):
            sx=x+side*(.143 if d<0 else .204)
            for j in range(6):
                flake(a,(sx+rd.uniform(-.009,.009),-.03371,foot-rd.uniform(.025,.029)),
                     rd.uniform(.003,.014),rd.uniform(.0003,.0024),
                     rd.choice(['gunmetal','lead','oxide','case']),rd.uniform(-.31,.41),count=5)
    a.make()

def stations():
    """Paint knocked off conduit saddles and lids, and the old marks of a
    removed wall box that survive at the new switch. Three heights of touch.
    """
    rd=random.Random(SEED+1151)
    a=Parts('Contact_scuffs')
    for x,z,w,h,d in [(-.331,1.082,.105,.147,.058),(-1.121,.747,.079,.123,.043),
                     (1.121,.736,.079,.123,.043)]:
        for side in (-1,1):
            for j in range(17):
                u=x+side*(w/2-rd.uniform(.0009,.0045))
                v=z+rd.uniform(-h/2+.008,h/2-.009)
                l=rd.uniform(.002,.014)
                wid=rd.uniform(.001,.0038)
                ang=pi/2+rd.uniform(-.21,.21)
                flake(a,(u,-d-.00862,v),l,wid,rd.choice(['heat','oxide','gunmetal']),ang,count=6)
                flake(a,(u,-d-.00872,v+.00032),l*.65,wid*.49,rd.choice(['lead','zinc','sill']),ang,count=5)
            # Scrub marks follow the key of the locknut.
            for j in range(6):
                u=x+side*rd.uniform(.010,w/2)
                v=z-h/2-.002+rd.uniform(.0017,.0043)
                flake(a,(u,-d-.00866,v),rd.uniform(.003,.013),rd.uniform(.00065,.0017),
                      rd.choice(['gunmetal','heat','lead']),rd.uniform(-.09,.115),count=5)
    # A newer swatch of paint goes around the conduit instead of behind it.
    for c in (-.331,.337,1.121):
        for i in range(17):
            u=c+rd.choice([-1,1])*rd.uniform(.009,.018)
            v=rd.uniform(.38,.67 if c>1 else .96)
            flake(a,(u,-.00056,v),rd.uniform(.0012,.029),rd.uniform(.0007,.0034),
                  rd.choice(['repair','recoat','case','sill']),pi/2+rd.uniform(-.16,.16),count=6)
    # Hairline breaks run out from an expanding anchor at one end of a sill.
    for u,v,d in [(-.53,1.081,1),(.978,.969,1),(-.26,1.431,-1)]:
        x=u; height=v
        for j in range(13):
            y=-.00057-j*.000003
            ux=x+d*rd.uniform(-.002,.0084)
            hz=height-rd.uniform(.002,.011)
            width=.00059*(1-j/15)
            a.add([(x,y,height),(x+width,y,height),(ux+width*.82,y,hz),(ux,y,hz)],
                  [(0,1,2,3)],'oxide' if j%4 else 'case')
            x=ux;height=hz
    a.make()

def bolt_seat(a,stain,tag,side,j,q,face,v,angle):
    """Some hexes are replacements. Give each head a staked centre and
    the local radial scarring left by a ring spanner slipping off the washer.
    """
    rd=random.Random(SEED+int(q*4096)+j)
    if tag=='II' and side<0:return
    r=.0038
    if tag=='I' and j in (1,2,3):
        a.disc((q,face-.00634,v),.00241,.00026,'flange' if j!=2 else 'case',n=12)
        for i in range(3):
            t=angle+2*pi*i/3
            a.box((q+r*cos(t),face-.00637,v+r*sin(t)),(.0015,.00026,.00061),
                  'case' if i==0 else 'flange',rot('Y',-t))
    for k in range(rd.randint(3,8)):
        t=rd.gauss(angle-1.25,.77)
        r=rd.uniform(.0087,.0126)
        flake(stain,(q+r*cos(t),face-rd.uniform(.00023,.00034),v+r*sin(t)),
              rd.uniform(.002,.0096),rd.uniform(.00065,.0025),rd.choice(['heat','oxide','case','gunmetal']),
              t+1.53,count=5)


def guide_wear(tag,x,z,lo,hi,h):
    a=Parts(tag+'_Track_wear')
    for d in (-1,1):
        cx=x+d*(W/2+.0415)
        # Small scars in the direction of travel, occasional exposed cold steel
        for i in range(21):
            v=lo+.097+rng.random()*(hi-lo-.157)
            u=cx-d*rng.uniform(.015,.0232)
            flake(a,(u,-.028946-rng.uniform(0,.00004),v),rng.uniform(.004,.064),
                  rng.uniform(.00021,.0016),rng.choice(['case','zinc','gunmetal','heat','primer']),
                  pi/2+rng.uniform(-.021,.022),count=9)
        for i in range(11):
            v=lo+.076+rng.random()*(hi-lo-.14)
            q=rng.choice([.018,-.019,-.015,.003])
            flake(a,(cx+q,-.02896,v),rng.uniform(.0017,.010),
                  rng.uniform(.0012,.0042),rng.choice(['case','zinc','gunmetal','heat']),rng.uniform(-1.5,1.5),count=8)
        # Old patching compound squeezed out beside the rail, especially
        # at the two lower corners. The colour changes at the edge of the hole.
        edge=cx+d*.025
        for i in range(15):
            v=z+rng.uniform(-h/2,h/2)
            flake(a,(edge+d*.0012,-.0005,v),rng.uniform(.004,.045),
                rng.uniform(.001,.0063),rng.choice(['recoat','recoat','sill','case']),pi/2+rng.uniform(-.09,.09),count=7)
    d={'I':1,'VIEW':-1,'II':-1}[tag]
    # Chipped patch at a lower fixing, old coat below a lip of paler filler
    edge=x+d*(W/2+.0665)
    height=z-h*.33
    for j in range(12):
        u=edge+d*rng.uniform(.0002,.006)
        v=height+rng.gauss(0,.011)
        flake(a,(u,-.00069-j*.000052,v),rng.uniform(.005,.021),
              rng.uniform(.001,.0079),rng.choice(['recoat','case','sill','chip']),pi*.5+rng.uniform(-.5,.5),count=7)
    a.make()

def mounting_holes():
    # Two orphaned screw anchors down the left of the replaced viewing guides.
    a=Parts('Old_anchors')
    for x,z in [(-.249,1.439),(-.2498,1.634)]:
        a.disc((x,-.00052,z),.0047,.0009,'primer',n=12)
        a.disc((x,-.0011,z),.00335,.0004,'rubber',n=16)
        a.torus((x,-.0009,z),.0041,.00064,'sill',n=13,k=6)
        for j in range(9):
            u=rng.uniform(-.005,.005);v=rng.uniform(-.005,.005)
            flake(a,(x+u,-.00045,z+v),.005,.002,rng.choice(['sill','chip','recoat']),rng.uniform(-1,1),count=4)
    a.make()


# Shutters and common trip gear.
def track(tag,pos,h):
    x,y,z=pos
    foot=z-h/2
    head=z+h/2
    rise=RISE[tag]
    lo=foot-.067; hi=head+rise+h+.078
    rail=Parts(tag+'_Channels',.00129,3)
    washer=Parts(tag+'_Fastener_marks')
    punch=Parts(tag+'_Stamping')
    bolts=Parts(tag+'_Bolts',.00028)
    for side in (-1,1):
        cx=x+side*(W/2+.0415)
        m='repair' if side==1 and tag=='II' else 'enamel'
        rail.box((cx,-.008,(hi+lo)/2),(.05,.017,hi-lo),m)
        rail.box((cx+side*.012,-.021,(hi+lo)/2),(.026,.009,hi-lo),m)
        rail.box((cx,-.027,(hi+lo)/2),(.05,.0037,hi-lo),m)
        rail.box((cx-side*.016,-.023,foot-.014),(.021,.012,.024),'rubber')
        rail.box((cx-side*.011,-.021,foot-.031),(.032,.018,.005),'gunmetal')
        rail.box((cx-side*.018,-.018,(foot+hi)/2),(.013,.003,hi-foot),'gunmetal')
        for j in range(N_BOLTS):
            v=lo+.016+(hi-lo-.032)*j/(N_BOLTS-1)+rng.uniform(-.002,.002)
            if j==0: v=foot-.015
            elif j<N_BOLTS-1: v+=.0044*sin(x*21+side+j*2.81)
            q=cx+side*.011+rng.uniform(-.001,.001)
            face=-.03355 if j in (0,N_BOLTS-1) else -.02887
            rust=(tag=='I' and side>0 and j==1) or (tag=='II' and side<0 and j==3)
            bolts.disc((q,face-.00075,v),.00965 if rust else .0088+.00039*sin(v*68),
                       .00172,'heat' if rust else 'gunmetal',n=18)
            bright=BOLT_ROW[tag][int(side>0)]
            metal='nickel' if j==bright else rng.choice([m,m,m,'gunmetal'])
            if tag=='VIEW' and side<0 and j==bright:
                # The lower replacement has lost its polish under the operator's thumb.
                metal='zinc'
            angle=rng.random()
            bolts.disc((q,face-.0039,v),.00672+.00033*sin(q*72+v*117),.0048,
                       'oxide' if rust else metal,YROT@rot('Z',angle),6)
            # Keep the build's original random sequence for the nearby fixtures.
            save=rng.getstate()
            bolt_seat(punch,washer,tag,side,j,q,face,v,angle)
            rng.setstate(save)
    for v in (foot-.017,hi-.018):
        rail.box((x,-.031,v),(W+.133,.005,.027),'enamel')
        for d in (-1,1):
            bolts.disc((x+d*.148,-.03426,v),.0065,.0015,'gunmetal',n=18)
            bolts.disc((x+d*.148,-.0364,v),.0054,.0034,'enamel',YROT@rot('Z',rng.random()),6)
    rail.make();bolts.make();washer.make()
    if punch.f:punch.make()
    plate=Parts(tag+'_Drop',.001)
    bot=head+rise
    plate.box((x,-.021,bot+h/2+.017),(W+.066,.0034,h+.034),'enamel')
    plate.box((x,-.025,bot+.008),(W+.036,.006,.015),'gunmetal')
    plate.box((x,-.027,bot+h+.015),(.045,.01,.037),'gunmetal')
    plate.make()
    ledge(tag,x,foot)
    guide_wear(tag,x,z,lo,hi,h)
    sash_hardware(tag,pos,h)
    suspension(tag,x,bot,h)

def suspension(tag,x,bot,h):
    """The top eye carries the shutter. The bottom eye carries only the finger pull."""
    a=Parts(tag+'_Hoist')
    u=x+.033
    wheel=SHAFT+.111
    cable_y=-.053
    high=bot+h+.018
    link=high+(wheel-high)*.46
    lug=Parts(tag+'_Eyes',.00085)
    # Two straps and their rivets on the shutter
    lug.box((x,-.039,high),(.017,.018,.023),'gunmetal')
    for d in (-1,1):
        a.turn((x+d*.015,-.031,high),[(.005,-.001),(.0049,.002),(.003,.0033)],'zinc',n=14)
        a.turn((x+d*.137,-.0276,bot+.009),[(.004,-.0004),(.004,.0017),(.003,.003)],'gunmetal',n=14)
    a.torus((x,-.051,high+.003),.009,.0024,'gunmetal',XROT,20,6)
    a.torus((x,cable_y,high+.015),.0065,.0016,'brass',YROT,20,6)
    # The fusible link has overlapping tinned leaves with eyes at both ends.
    for sign in (-1,1):
        v=link+sign*.026
        lug.box((x,cable_y+sign*.0017,link+sign*.009),(.017,.0029,.033),'brass')
        a.torus((x,cable_y+sign*.0017,v),.0066,.00245,'brass',YROT,18,6)
        a.torus((x,cable_y,v+sign*.009),.0061,.0013,'gunmetal',XROT,18,6)
        a.disc((x,cable_y,v+sign*.019),.0034,.014,'zinc',I3,12)
    a.disc((x,cable_y-.003,link),.005,.003,'lead',n=16)
    a.wire([(x,cable_y,high+.018),(x+.00055,cable_y+.001,high+.080),(x,cable_y,link-.039)],.00215,'gunmetal')
    # Tensioned braided wire over the pulley to a peg on the rotary trip
    arc=[(u-.033*cos(j*pi/18),cable_y,wheel+.033*sin(j*pi/18)) for j in range(19)]
    a.wire([(x,cable_y,link+.039),(x-.00048,cable_y,(link+wheel)/2)]+arc+
           [(x+.066,cable_y,SHAFT+.051)],.00205,'lead')
    # Slip loop on peg
    a.disc((x+.066,cable_y,SHAFT+.05),.004,.015,'brass',I3,14)
    loop=[(x+.066,cable_y,SHAFT+.044)]+[(x+.066+.010*cos(i*pi/12),cable_y,SHAFT-.010*sin(i*pi/12)) for i in range(13)]
    a.wire(loop+[loop[0]],.00205,'lead')
    a.disc((x+.066,-.048,SHAFT),.006,.035,'zinc',n=18)
    a.disc((x+.066,-.029,SHAFT),.017,.025,'gunmetal',XROT,20)
    # Bearing, cheeks and machined groove
    lug.box((u,-.006,wheel),(.053,.014,.102),'enamel')
    for d in (-1,1):screw(a,(u,-.0132,wheel+d*.042),.0052,'lead')
    a.disc((u,-.03,wheel),.011,.043,'gunmetal',n=24)
    a.turn((u,cable_y,wheel),[(.021,-.010),(.033,-.009),(.036,-.007),(.036,-.004),
            (.032,-.003),(.0308,0),(.032,.003),(.036,.004),(.036,.007),(.033,.009),
            (.027,.009),(.024,.005),(.012,.005),(.011,.01)],'gunmetal',n=36)
    a.torus((u,cable_y-.008,wheel),.0305,.0016,'lead',YROT,32,6)
    a.disc((u,cable_y-.012,wheel),.011,.005,'brass',n=22)
    a.disc((u,cable_y-.017,wheel),.007,.006,'gunmetal',n=6)
    if tag!='II':
        # old oil at the base of the bearing screw, falling over the back paint
        d=.155 if tag=='VIEW' else .233
        for i in range(6):
            length=d*(1-.09*i)
            flake(a,(u+.0014*i,-.00032-.00003*i,wheel-.049-length/2),
                  length,.012/(i+1),['sill','oil','heat','black','oil','sill'][i],
                  -pi/2+.009*rng.random(),count=23)
    lug.make();a.make()
    pull(tag,x,bot)

def pull(tag,x,bot):
    a=Parts(tag+'_Bail')
    a.turn((x,-.024,bot+.013),[(.010,0),(.010,.008),(.008,.01),(.005,.012),(.005,.024),
                               (.007,.025),(.007,.027),(.004,.029)],'brass',n=20)
    a.make()
    a=Parts(tag+'_Pull')
    # Successive links turn through one another. A little torsion in the chain.
    num=N_LINKS+{'I':1,'II':0,'VIEW':-1}[tag]
    pitch=.0118
    twist={'I':.32,'VIEW':-.19,'II':.54}[tag]
    for i in range(num):
        # principal axes 11 by 16 mm
        phi=twist*i/(num-1)+pi/2*(i%2)
        path=[(.0048*cos(k*pi/8)*cos(phi),.0048*cos(k*pi/8)*sin(phi),
               -.0014-i*pitch+.0076*sin(k*pi/8)) for k in range(17)]
        a.wire(path,.00116,'gunmetal' if i!=1 else 'heat',7)
    cy=-.0014-pitch*(num-1)-.0233
    R=rot('Z',twist+(.12 if num%2==1 else -.19))@YROT
    if num%2: R=rot('Z',twist+1.22)@YROT
    a.torus((0,0,cy),.0187,.00205,'brass' if tag!='II' else 'gunmetal',R,44,9)
    # Brazed joint on the low side of the brass finger ring.
    seam=4.23 if tag=='I' else 5.41
    p=Vector((0,0,cy))+R@Vector((.0187*cos(seam),.0187*sin(seam),0))
    a.disc(p,.00223,.0036,'lead' if tag=='I' else 'heat',R@rot('Z',seam)@YROT,n=14)
    ob=a.make((x,-.0445,bot+.013))
    phase={'VIEW':.87,'I':2.7,'II':4.928}[tag]
    omega=math.sqrt(9.81/(-cy*.937))
    amp={'VIEW':.052,'I':.087,'II':.046}[tag]
    for g in range(-6,b.TOTAL+7,2):
        t=(g-1)/b.FPS
        gust=.64+.27*cos(1.7*t+phase)+.11*cos(2.53*t-.64)
        ob.rotation_euler.y=amp*(sin(omega*t+phase)*gust+.19*sin(7.1*t+phase*.3))
        ob.rotation_euler.z=.135+.34*sin(2.93*t+phase+.38*sin(1.1*t))+.067*cos(4.53*t)
        ob.rotation_euler.x=-.019+.027*gust*sin(omega*.97*t+phase)
        ob.keyframe_insert('rotation_euler',frame=g)
    b.story(ob)

def shaft():
    a=Parts('Trip_shaft')
    a.disc((-.41,-.029,SHAFT),.0104,3.34,'gunmetal',XROT,32)
    block=Parts('Brackets',.0013)
    for x in BEARINGS:
        block.box((x,-.005,SHAFT),(.037,.012,.088),'enamel')
        block.box((x,-.017,SHAFT),(.024,.024,.035),'gunmetal')
        a.disc((x,-.029,SHAFT),.019,.032,'gunmetal',XROT,22)
        for d in (-1,1):
            a.disc((x+d*.016,-.029,SHAFT),.015,.004,'brass',XROT,22)
            screw(a,(x,-.0112,SHAFT+d*.033),.0045,'zinc',detail=7)
    x=-2.034
    block.box((x,-.062,SHAFT),(.019,.087,.016),'enamel')
    a.disc((x,-.029,SHAFT),.017,.033,'gunmetal',XROT)
    a.torus((x,-.097,SHAFT-.01),.009,.0027,'zinc',YROT,20)
    a.torus((x,-.097,SHAFT-.024),.009,.0024,'gunmetal',XROT,20)
    a.turn((x,-.097,SHAFT-.031),[(.021,-.177),(.026,-.174),(.026,-.166),(.024,-.162),(.024,-.026),
                                  (.027,-.024),(.027,-.016),(.018,-.01),(.006,-.007),(.005,.003)],
           'enamel',I3,32)
    a.torus((x,-.097,SHAFT-.115),.024,.0009,'primer',I3,26)
    for x in (-2.072,1.25):
        a.disc((x,-.029,SHAFT),.013,.011,'lead',XROT)
    block.make();a.make()

def screw(a,p,r=.0045,m='zinc',R=YROT,detail=9):
    """Two crown cheeks cut by a real recessed slot, in the local XY plane."""
    R=R@rot('Z',rng.uniform(-1.6,1.6))
    a.disc(p,r,.13*r,'oil',R,detail*2)
    for flip in [0,pi]:
        arc=R@rot('Z',flip)
        v=[]; f=[]
        for j,(rad,height) in enumerate([(1,.045),(.995,.178),(.87,.34),(.58,.424)]):
            alpha=math.asin(.127/rad)
            for i in range(detail+1):
                angle=alpha+(pi-2*alpha)*i/detail
                v.append((r*rad*cos(angle),r*rad*sin(angle),r*height))
        n=detail+1
        for j in range(3):
            for i in range(detail):
                k=j*n+i;f.append((k,k+1,k+n+1,k+n))
        f.extend([tuple(range(3*n,4*n)),(0,n,2*n,3*n,4*n-1,3*n-1,2*n-1,n-1)])
        a.add(v,f,m,False,p,arc)

# Controls at the operator's hand.
def conduit(key,x,z):
    """Threaded compression bushing and stamped saddle clips over 3/4 inch pipe."""
    a=Parts(key+'_EMT')
    a.disc((x,-.014,z/2),.0106,z,'lead',I3,28)
    for v in (z-.032,.007):
        a.turn((x,-.014,v),[(.011,-.003),(.013,-.002),(.013,.009),(.012,.010)],
               'zinc',I3,24)
    a.disc((x,-.014,z-.017),.0145,.009,'gunmetal',I3,6)
    a.disc((x,-.014,z-.007),.012,.016,'gunmetal',I3,20)
    for i in range(4):a.torus((x,-.014,z-.011+i*.0023),.012,.00068,'zinc',I3,18,5)
    for j in range(N_CLIPS):
        z0=.083+j*(z-.178)/(N_CLIPS-1)+rng.uniform(-.011,.011)
        nodes=[(-.029,-.0012),(-.015,-.0012),(-.012,-.003),(-.0118,-.014)]
        nodes+=[(-.0118*cos(t*pi/22),-.014-.0118*sin(t*pi/22)) for t in range(1,23)]
        nodes += [(.012,-.003),(.015,-.0012),(.029,-.0012)]
        f=[]; v=[]
        for i,(u,y) in enumerate(nodes):
            p0=Vector(nodes[max(0,i-1)])
            p1=Vector(nodes[min(len(nodes)-1,i+1)])
            normal=(p1-p0).normalized()
            for d,e in [(-1,-1),(1,-1),(1,1),(-1,1)]:
                v.append((x+u+normal.y*.001*d,y-normal.x*.001*d,z0+.0065*e+.017*u))
            if i:
                for k in range(4):
                    l=4*(i-1)+k;r=4*(i-1)+(k+1)%4
                    f.append((l,r,r+4,l+4))
        f.extend([(0,3,2,1),tuple(range(len(v)-4,len(v)))])
        a.add(v,f,'zinc' if j!=2 else 'lead')
        for side in (-1,1): screw(a,(x+side*.021,-.00217,z0+.00035*side),.004,'gunmetal',detail=6)
    a.make()

def junction(key,x,z,w,h,d,face):
    # cast base, recessed separator, cover and fasteners with drained top lip
    Parts(key+'_Cast',.007,4).box((x,-d/2+.001,z),(w,d+.002,h),'case').make()
    Parts(key+'_Flange',.0013).box((x,-d+.003,z),(w+.002,.005,h+.001),'lead').box(
        (x,-d-.0005,z),(w,.003,h),'rubber').make()
    Parts(key+'_Lid',.0025,3).box((x,-d-.005,z),(w+.003,.007,h+.003),face).make()
    a=Parts(key+'_Fastenings')
    front=-d-.0085
    for u in (-1,1):
        for v in (-1,1):
            here=(x+u*(w/2-.009),front,z+v*(h/2-.010))
            a.disc(here,.0054,.00076,'gunmetal',n=18)
            screw(a,(here[0],here[1]-.0004,here[2]),.0042,'zinc' if u+v!=0 else 'gunmetal')
        R=rot('Y',u*pi/2)
        # Blank knockouts in the casting
        for v in (-.031,.031):
            centre=(x+u*w/2,-d*.53,z+v)
            a.disc(centre,.014,.002,'gunmetal',R,24)
            a.torus(centre,.014,.0011,'lead',R,24,6)
            a.disc((centre[0]+u*.0013,centre[1],centre[2]),.0124,.0011,'case',R,24)
            a.box((centre[0]+u*.0015,centre[1]+.013,centre[2]),(.001,.006,.0028),'lead')
    a.make()
    return front

def torn_label(x,y,z):
    """The outer inch of an old strip of masking tape has curled up and split."""
    a=Parts('I_Torn_note')
    rd=random.Random(SEED+6)
    rows,cols=26,29
    v=[];f=[];m=[]
    for i in range(rows+1):
        t=i/rows
        left=-.024+rd.uniform(-.0007,.0007)
        right=.020+.0054*t+rd.uniform(-.0015,.0016)-.0022*math.exp(-((t-.26)/.053)**2)
        for j in range(cols+1):
            u=left+(right-left)*j/cols
            w=.0194*(t-.5)+rd.uniform(-.00023,.00023)
            curl=max(0,u-.015+.17*w)
            ridge=math.exp(-((u+.015+.32*w)/.00115)**2)
            depth=.00032+29*curl**2+16*max(0,w-.006)**2+.00006*sin(356*u+740*w)
            depth+=.00047*ridge+.00031*max(0,1-(u+.019)**2/.000012)*t**2
            v.append((u,-depth,w))
            if i and j:
                n=len(v)-1
                f.append((n-cols-2,n-cols-1,n,n-1));m.append('paper')
    edge=list(range(cols+1))+[(i+1)*(cols+1)-1 for i in range(1,rows+1)]
    edge+=list(range(len(v)-2,len(v)-cols-2,-1))+[i*(cols+1) for i in range(rows-1,0,-1)]
    for i,n in enumerate(edge):
        l=edge[(i+1)%len(edge)]
        u,d,w=v[n];u1,d1,w1=v[l];idx=len(v)
        v.extend([(u,d+.00037,w),(u1,d1+.00037,w1)])
        f.append((n,idx,idx+1,l));m.append('primer')
    a.add(v,f,m,True)
    # The old pressure-sensitive adhesive has darkened at the torn edge.
    for idx in range(1,rows):
        j=idx*(cols+1)+cols
        if idx%4!=1:
            u,w,d=v[j]
            a.wire([v[j-cols-1],(u-.00017,w-.00008,d),v[j+cols+1]],
                   rd.uniform(.00014,.00035),'primer',5)
    # graphite "1", overwritten twice and underlined
    for points,radius in [
        ([(-.006,.002),(-.004,.0034),(-.002,.0056),(-.0016,.0054),(-.0023,.001),(-.0023,-.0043)],.00051),
        ([(-.007,-.0044),(-.0025,-.0038),(.002,-.0044)],.00042),
        ([(-.012,-.007),(-.004,-.0067),(.006,-.0068),(.010,-.0072)],.00031),
        ([(-.002,.0055),(-.0026,-.001),(-.0021,-.0039)],.00018)]:
        a.wire([(u,-.00050,w) for u,w in points],radius,'gunmetal',6)
    a.make((x,y,z),rot('Y',-.048))

def rubbed_control(key,index,x,y,z):
    # Abrasion concentrated near the switch and by the radius of the cover
    a=Parts(key+'_Wear')
    local=random.Random(SEED+317+index)
    for k in range(11 if index else 24):
        side=local.choice((-1,1))
        u=x+side*local.uniform(.043,.0505)
        v=z+local.uniform(-.065,.065)
        angle=pi*.5+local.uniform(-.29,.29)
        length=local.uniform(.001,.011); width=local.uniform(.00032,.00135)
        flake(a,(u,y-.00008,v),length,width*1.65,'heat',angle,count=8)
        flake(a,(u+.00016,y-.00013,v+.00023),length*.74,width,'zinc',angle,count=7)
    for i in range(23):
        theta=local.gauss(-.65,.89)
        r=local.uniform(.0307,.040)
        m=local.choice(['heat','enamel','zinc','lead'])
        flake(a,(x+r*cos(theta),y-.00009,z-.006+r*sin(theta)),local.uniform(.002,.012),
              local.uniform(.00028,.00099),m,theta+1.54,count=5)
    for i in range(18):
        theta=local.gauss(3.82,.82)
        r=local.uniform(.031,.033)
        flake(a,(x+r*cos(theta),y-.00012,z-.006+r*sin(theta)),
              local.uniform(.002,.005),local.uniform(.00061,.0013),'oil',theta+1.56,count=7)
    # A fine bright track and two dull ones left by a slipped screwdriver
    for i in range(3):
        flake(a,(x+.036+.0009*i,y-.00008,z+.053),.018+.0024*i,
              .00029,'zinc' if not i else 'gunmetal',1.04+.06*i,count=7)
    # A remnant of the former tape below one corner
    if not index:
        for i in range(7):
            flake(a,(x+rng.uniform(-.029,-.019),y-.000056,z+.045+rng.uniform(-.011,.012)),
                  rng.uniform(.003,.0073),rng.uniform(.00039,.0029),
                  rng.choice(['sill','dust','primer']),rng.uniform(-.8,.8),count=7)
    a.make()


def picture_box(index,x,z):
    key=('I','II')[index]+'_Picture'
    y=junction(key,x,z,.105,.147,.058,'case' if not index else 'repair')
    a=Parts(key+'_Contact')
    centre=(x,y,z-.006)
    a.turn(centre,[(.031,-.0005),(.031,.0015),(.030,.0023),(.027,.0025),
                   (.026,.0037),(.024,.0037)],'bakelite',n=44)
    a.disc((x,y-.005,z-.006),.023,.004,'lead',YROT@rot('Z',.24),8)
    a.turn(centre,[(.020,.006),(.021,.0075),(.021,.011),(.020,.012),(.018,.0125),
                   (.017,.0125),(.016,.011),(.016,.006)],'zinc',n=48,loop=True)
    a.disc((x,y-.008,z-.006),.0165,.003,'rubber',n=44)
    # The active button is latched in, the other stands proud
    btn=(x,y-.008+(.003 if index==0 else -.004),z-.006)
    a.turn(btn,[(.014,.002),(.015,.004),(.015,.012),(.014,.014),(.011,.0153),
                (.007,.015),(.003,.0146)],'tobacco' if index==0 else 'bakelite',n=48)
    a.torus((x,btn[1]-.015,z-.006),.0124,.00048,'heat',YROT,36,6)
    for d in (-1,1):screw(a,(x+.027*d,y-.0026,z-.006),.0027,'brass')
    a.make()
    if not index: torn_label(x+.003,y,z+.045)
    else:
        badge=Parts('II_Inlay',.0004)
        badge.box((x,y-.0005,z+.044),(.051,.0013,.021),'gunmetal')
        for d in (-1,1):
            badge.box((x+.003*d,y-.0013,z+.044),(.0017,.0009,.011),'dust')
        badge.make()
    rubbed_control(key,index,x,y,z)
    conduit(key,x,z-.147/2)

def sound_box():
    x=b.VIEW[0];z=1.071
    y=junction('Sound',x,z,.223,.14,.067,'enamel')
    a=Parts('Sound_Key')
    a.disc((x,y-.001,z),.055,.003,'gunmetal',n=56)
    a.disc((x,y-.0027,z),.049,.0013,'bakelite',n=56)
    a.torus((x,y-.0035,z),.049,.00083,'brass',YROT,56)
    a.turn((x,y,z),[(.027,.003),(.031,.008),(.031,.019),(.029,.022),(.021,.024)],'tobacco',n=52)
    for d in (-1,1):
        a.disc((x+d*.071,y-.002,z),.010,.005,'lead',n=18)
        a.disc((x+d*.071,y-.0045,z),.007,.004,'tobacco',n=18)
        a.box((x+d*.035,y-.0035,z+.027),(.002,.001,.009),'bone',rot('Y',d*.84))
        screw(a,(x+d*.04,y-.0036,z-.023),.004,'brass')
    a.make()
    k=Parts('Sound_Selector',.003,3)
    k.box((0,0,.0075),(.016,.019,.067),'bakelite')
    k.make((x,y-.027,z),rot('Y',-.92))
    a=Parts('Sound_Index')
    a.box((0,0,.028),(.0024,.001,.019),'bone')
    a.make((x,y-.0368,z),rot('Y',-.92))

def outlet(index,x,z):
    key=('I','II')[index]+'_Outlet'
    y=junction(key,x,z,.079,.123,.043,'lead')
    a=Parts(key+'_Duplex')
    for v in (-.025,.025):
        c=z+v
        a.disc((x,y-.0012,c),.021,.003,'rubber',n=24)
        a.turn((x,y,c),[(.019,.002),(.0195,.0038),(.019,.0055),(.017,.0063)],
               'resin' if not index else 'bone',n=24)
        for d in (-1,1):
            a.box((x+d*.00635,y-.0064,c+.0024),(.0024,.0006,.009 if d<0 else .007),'rubber')
        a.disc((x,y-.0064,c-.009),.0028,.0005,'rubber',n=12)
    screw(a,(x,y,z),.0037)
    a.make()
    conduit(key,x,z-.123/2)

def controls():
    for i in range(2):
        side=2*i-1
        picture_box(i,side*(.331+.006*i),1.082-.008*i)
        outlet(i,b.PORTS[i][0]+side*.369,.747-.011*i)
    sound_box()


# Electric clock, brush and traces of work.
def roman(a,label,cx,y,cz):
    # Narrow, applied quarter numerals with small slab serifs
    x=cx-.006*(len(label)-1)
    for glyph in label:
        strokes={'I':[(0,0)],'X':[(-1,1),(1,-1)],'V':[(0,1),(0,-1)]}[glyph]
        for l,h in strokes:
            angle=math.atan2((h-l)*.0024,.017)
            a.box((x+(l+h)*.0012,y,cz),(.00134,.00076,.0175),'tobacco',rot('Y',angle))
        for sign in (-1,1):
            a.box((x,y,cz+sign*.00866),(.0048,.00069,.0009),'tobacco')
        x+=.012

def clock():
    # A 203 mm brushed dial with a brown moulded rim. Keep the anchoring
    # at CLOCK. Half-turn of the sweep over the entire story, even across cuts.
    x,y,z=b.CLOCK
    a=Parts('Sweep')
    a.turn((x,y,z),[(.080,-.051),(.087,-.048),(.090,-.044),(.092,-.029),
                    (.096,-.027),(.101,-.022),(.1015,.020),(.099,.025),
                    (.094,.029),(.090,.0295),(.087,.025),(.087,.014)],'tobacco',n=80)
    a.torus((x,y-.021,z),.101,.00082,'brass',n=80,k=6)
    a.torus((x,y-.029,z),.093,.00165,'brass',n=80,k=7)
    a.torus((x,y-.026,z),.087,.00176,'gunmetal',n=80,k=6)
    a.disc((x,y-.015,z),.088,.003,'dial',n=96)
    a.torus((x,y-.01652,z),.079,.00035,'heat',n=84,k=5)
    a.torus((x,y-.0165,z),.051,.00023,'bloom',n=80,k=5)
    for j in range(60):
        d=j*pi/30
        major=j%5==0
        R=rot('Y',d)
        a.box((x+.082*sin(d),y-.01678,z+.082*cos(d)),(.0027 if major else .00089,.00053,
               .0066 if major else .0037),'rubber',R)
        if major and j%15!=0:
            a.box((x+.065*sin(d),y-.01728,z+.065*cos(d)),(.0033,.00147,.0162),'tobacco',R)
            a.box((x+.065*sin(d)+.0015*cos(d),y-.01779,z+.065*cos(d)-.0015*sin(d)),
                  (.00091,.0006,.016),'brass',R)
    for label,u,v in [('XII',0,.065),('III',.065,0),('VI',0,-.065),('IX',-.065,0)]:
        roman(a,label,x+u,y-.0172,z+v)
    a.turn((x,y-.016,z),[(.006,0),(.003,.003),(.003,.0085),(.004,.009),(.004,.0099),(.002,.0105)],
            'brass',n=24)
    a.make()
    cover=Parts('Crystal')
    # shallow dish with a single weak optical return
    cover.turn((x,y-.027,z),[(.088,-.001),(.086,.001),(.080,.0022),(.073,.0031),
                           (.065,.00398),(.048,.0053),(.027,.00596),(.001,.0063)],'crystal',n=72)
    pane=cover.make();pane.visible_shadow=False
    hr,mn,ss=b.START_TIME
    seconds=(hr%12)*3600+mn*60+ss
    for i,(name,period,length,width) in enumerate([('H',43200,.046,.0062),('M',3600,.073,.00435),('S',60,.080,.00224)]):
        a=Parts('Hand_'+name)
        if name=='S':
            a.box((0,0,(length-.023)*.5),(width,.00064,length+.023),'red')
            a.torus((0,0,-.023),.004,.00112,'red',n=20,k=6)
        else:
            a.box((0,0,(length-.013)/2),(width,.00076,length+.013),'rubber')
            a.box((0,-.00048,length*.70),(width*.39,.00032,length*.49),'heat' if i else 'lead')
            a.disc((0,0,0),width,.001,'rubber',n=24)
        hand=a.make((x,y-.0193-i*.0023,z))
        for g in (1,b.TOTAL+1):
            hand.rotation_euler.y=((seconds%period)+(g-1)/b.FPS)*2*pi/period
            hand.keyframe_insert('rotation_euler',index=1,frame=g)
        for pt in hand.animation_data.action.fcurves[0].keyframe_points:pt.interpolation='LINEAR'
        b.story(hand)

def brush():
    # Bent wire screw hook, turned ebonised handle, ferrule and a soft camel tuft
    x=-1.221; z=1.45
    a=Parts('Brush_hook')
    a.disc((x,-.002,z),.011,.005,'gunmetal')
    a.wire([(x,0,z),(x,-.020,z),(x,-.030,z-.005),(x,-.042,z-.012),
            (x,-.051,z-.012),(x,-.056,z-.007),(x,-.056,z+.002)],.0032,'brass',10)
    a.make()
    a=Parts('Brush')
    a.torus((0,0,-.009),.0105,.0014,'brass',n=24)
    a.disc((0,0,-.021),.0037,.008,'zinc',I3,16)
    a.turn((0,0,0),[(.0125,-.126),(.0125,-.118),(.012,-.113),(.009,-.084),
             (.009,-.074),(.0105,-.059),(.011,-.035),(.0105,-.030),(.008,-.026),
             (.005,-.023),(.003,-.022)],'tobacco',I3,28)
    a.turn((0,0,0),[(.015,-.145),(.015,-.141),(.014,-.14),(.014,-.119),(.012,-.117)],'brass',I3,32)
    for v in (-.142,-.131,-.122,-.120):a.torus((0,0,v),.014,.00082,'heat',I3,24,5)
    a.turn((0,0,0),[(.002,-.188),(.009,-.184),(.0145,-.177),(.016,-.168),
                 (.015,-.156),(.013,-.143)],'dust',I3,28)
    for j in range(N_BRISTLES):
        q=2*pi*rng.random();r=rng.uniform(.0118,.0135)
        mid=r+.0031
        tip=rng.uniform(.004,.018)
        a.wire([(u*cos(q)+v,u*sin(q),h) for u,v,h in [(r,0,-.145),(mid,0,-.162),
                (mid+.0003,.00085,-.17),(tip,.0025,-rng.uniform(.178,.191))]],
            rng.uniform(.00019,.00065),rng.choice(['sill','bloom','dust','dust','chip']),5)
    ob=a.make((x,-.046,z-.012),rot('Y',-.041)@rot('Z',.143))
    for g in range(-3,b.TOTAL+7,3):
        t=g/b.FPS
        ob.rotation_euler.y=-.023+.024*sin(8.92*t+.39)*(.65+.24*sin(1.18*t))
        ob.rotation_euler.z=.143+.073*cos(2.9*t+1.51)
        ob.keyframe_insert('rotation_euler',frame=g)
    b.story(ob)

def spare_lead():
    """A spare patch lead by the idle machine. One continuous length of
    rubber round a steel coat hook, with the terminals dangling unequally.
    """
    x=1.417
    z=1.332
    mount=Parts('Utility_hook',.0015,3)
    mount.box((x,-.003,z-.005),(.035,.009,.083),'flange',rot('Y',-.037))
    mount.make()
    hook=Parts('Coat_peg')
    for d in (-1,1):
        screw(hook,(x-.001*d,-.0077,z-.005+d*.031),.0052,'gunmetal')
    hook.wire([(x,-.006,z-.009),(x,-.019,z-.006),(x,-.069,z-.014),
               (x,-.079,z-.015),(x,-.083,z-.011),(x,-.086,z-.004),(x,-.087,z+.007)],
              .0064,'gunmetal',12)
    hook.turn((x,-.087,z+.006),[(.006,-.003),(.009,0),(.0096,.004),(.007,.009),(.003,.011)],'aged',I3,18)
    for j in range(8):
        flake(hook,(x+.02,-.00034,z-.02+j*.008),.012,.003,'sill',j*.436,count=6)
    hook.make()
    loops=Parts('Service_lead')
    def point(k):
        t=k*2*pi
        sag=1-cos(t)
        rx=.106+.0094*cos(k*2.5+.05)-.002*k
        rz=.164+.015*sin(k*1.84)-.0013*k
        dx=rx*sin(t)*(.69-.35*cos(t))+.017*sin(3*k)*sag
        y=-.022-.0104*k+.0053*sin(t-.5)*sag
        return (x+dx,y,z+.002-.00155*k-rz*sag)
    path=[point(i/72) for i in range(4*72+1)]
    for i in range(2):
        s=2*i-1
        cx,y0,z0=path[0 if not i else -1]
        end=[]
        for j in range(1,42):
            t=j/41
            u=sin(t*pi*.68)
            end.append((cx+s*(.077+.023*i)*u+.017*t,y0+.006*sin(8*t)*t,
                     z0-(.422-.154*i)*t**1.67))
        if i: path.extend(end)
        else:path=list(reversed(end))+path
        R=Vector((0,0,1)).rotation_difference((Vector(end[-1])-Vector(end[-2])).normalized()).to_matrix()
        p=end[-1]
        loops.turn(p,[(.0035,-.001),(.0044,.002),(.005,.013),(.0076,.018),(.0076,.046),(.0067,.049)],
                   'tobacco' if not i else 'bakelite',R,20)
        for j in range(5):
            loops.torus(Vector(p)+R@Vector((0,0,j*.0021+.005)),.00485,.00067,'rubber',R,16,5)
        loops.turn(p,[(.007,.048),(.008,.049),(.008,.052),(.005,.052),(.00318,.053),(.00318,.075),
                      (.0023,.076),(.0032,.079),(.003,.081),(.0008,.083)],'lead',R,16)
        loops.disc(Vector(p)+R@Vector((0,0,.072)),.0033,.00174,'rubber',R,16)
    loops.wire(path,.00365,'cable',10)
    loops.make()


def pencil():
    """Door money and changeover tallies share a short indelible pencil.
    Boot thread looped behind the left cover screw, tied through a groove
    in the end of the stub. The period comes from the suspended length.
    """
    anchor=(-.3745,-.0693,1.0185)
    a=Parts('I_Lanyard')
    a.torus((0,0,0),.00492,.00085,'hemp',YROT,24,6)
    a.torus((.00034,-.0004,-.0056),.00136,.00089,'sill',XROT,14,6)
    a.wire([(.001,0,-.0055),(.0031,-.0015,-.011),(.0046,-.0006,-.018),
            (.0081,-.0027,-.020)],.00074,'hemp')
    a.make(anchor)
    cord=Parts('I_Tally_pencil')
    z=-.129
    path=[]
    for i in range(56):
        t=i/55
        x=.0011*sin(t*7.1)*sin(t*pi)+.00023*cos(t*77)
        y=-.0018*sin(t*pi)-.0003*sin(t*44)+.00014
        path.append((x,y,z*t))
    cord.wire(path,.00084,'hemp',7)
    # A single paler strand twist and the short loose end of the knot.
    cord.wire([(x+.0008*cos(i*1.35),y+.0008*sin(i*1.35),v) for i,(x,y,v) in enumerate(path)],
              .00023,'dust',4)
    cord.wire([(0,0,z),(-.003,-.002,z-.0037),(-.0044,-.0032,z-.006),
               (-.009,-.0026,z-.0087),(-.011,-.004,z-.013)],.00084,'hemp',7)
    # The flats and exposed wood around the knife cuts are unequal.
    R=rot('Y',-.048)@rot('Z',.19)
    p=(.00215,-.00058,z-.006)
    for i in range(3):
        cord.torus((p[0],p[1],p[2]+.0016*i),.00464,.00088,'hemp',R,17,6)
    cord.torus((p[0],p[1],p[2]+.0024),.0047,.00091,'hemp',R@rot('Y',-.42),17,5)
    vs=[];fs=[];mat=[]
    for j,(v,r) in enumerate([(-.091,.00019),(-.088,.00132),(-.075,.00451),(-.072,.00453),
                            (.0046,.0045),(.007,.00432)]):
        for i in range(6):
            t=i*pi/3
            vs.append((r*cos(t),r*sin(t),v+(.0018*sin(i*4.31) if j in (2,3) else 0)))
            if j:
                a=(j-1)*6+i;c=(j-1)*6+(i+1)%6
                fs.append((a,c,c+6,a+6))
                mat.append(['rubber','chip' if i%2 else 'dust','primer','pencil','oxide'][j-1])
    fs.append(tuple(range(30,36)));mat.append('dust')
    cord.add(vs,fs,mat,False,p,R)
    cord.disc(Vector(p)+R@Vector((0,0,.0071)),.00137,.00041,'rubber',R,n=10)
    for j in range(2):
        cord.disc(Vector(p)+R@Vector((0,0,-.011-j*.003)),.00467,.0012,'aged',R,n=6)
    # Paint gives way to cedar on the held faces.
    for i in [3,4,5]:
        t=i*pi/3
        v=-.041+.005*sin(18*i)
        cord.wire([Vector(p)+R@Vector((.00446*cos(t),.00446*sin(t),w)) for w in (v-.012,v,v+.016)],
                  .00031,'dust',5)
    ob=cord.make((anchor[0],anchor[1]-.00065,anchor[2]-.0058))
    for g in range(-4,b.TOTAL+6,2):
        t=(g-1)/b.FPS
        gust=.61+.28*sin(1.73*t+1)+.10*sin(.53*t)
        ob.rotation_euler.y=.044*gust*sin(7.49*t+.22*sin(1.41*t))+.009*sin(4.19*t)
        ob.rotation_euler.x=-.011+.018*gust*sin(7.7*t+.98)
        ob.rotation_euler.z=.13+.37*sin(2.23*t+.18*cos(t*1.17))
        ob.keyframe_insert('rotation_euler',frame=g)
    b.story(ob)


def smalls():
    a=Parts('Loose_washer')
    # A loose washer was set beside the two renewed fasteners on I.
    x=b.PORTS[0][0]+.095
    z=b.PORTS[0][2]-b.PORT_H/2-.0331
    a.turn((x,-.0597,z),[(.0105,0),(.0114,.00032),
          (.0114,.0018),(.0109,.0021),(.005,.0021),(.00425,.0018),(.00425,0)],'zinc',I3,32,True)
    a.torus((x,-.0597,z+.00202),.0085,.00019,'heat',I3,24,5)
    a.make()
    a=Parts('Tally_marks')
    for i,x in enumerate((-.249,.239)):
        z=1.107+.006*i
        for j in range(4-i):
            u=x+j*.0046+rng.uniform(-.00048,.00048)
            bottom=z+rng.uniform(-.0014,.0017)
            top=z+rng.uniform(.0104,.0138)
            drift=rng.uniform(.0015,.0039)
            a.wire([(u,-.00018,bottom),(u+drift*.71,-.00022,bottom+.007),
                    (u+drift,-.0002,top)],rng.uniform(.00029,.00047),'gunmetal',5)
        if i==0:a.wire([(x-.002,-.00028,z+.003),(x+.007,-.00029,z+.006),(x+.020,-.00027,z+.0101)],
                       .00046,'gunmetal',6)
    a.make()
    brush()


def blade_edges(tag,x,bot,h):
    """Only the exposed space next to the guides is burnished by shutter tests."""
    a=Parts(tag+'_Slide_scars')
    rd=random.Random(SEED+36*len(tag))
    for side in (-1,1):
        for i in range(21):
            u=side*(W/2+rd.uniform(.0003,.0155))
            v=rd.uniform(.042,h-.011)
            flake(a,(x+u,-.02277-rd.uniform(.0,.000043),bot+v),
                  rd.uniform(.006,.059),rd.uniform(.00024,.002),
                  rd.choice(['lampblack','gunmetal','case','retouch']),pi/2+rd.uniform(-.009,.009),count=9)
    for i in range(7):
        # Small arcuate scuffs from lifting the shutter back into service
        angle=rd.uniform(.37,2.68)
        radius=rd.uniform(.013,.030)
        flake(a,(x+radius*cos(angle),-.02281,bot+.013+radius*sin(angle)),rd.uniform(.005,.012),
            rd.uniform(.00025,.0011),rd.choice(['heat','gunmetal','lampblack']),angle+pi/2,count=7)
    a.make()

def arrange_shader(mat):
    """Make the graph readable to finishing artists without modifying socket values."""
    tree=mat.node_tree
    nodes=tree.nodes
    depth={}
    def walk(node,level):
        if node in depth and depth[node]>=level:return
        depth[node]=level
        for sock in node.inputs:
            for link in sock.links:walk(link.from_node,level+1)
    for node in nodes:
        if node.type=='OUTPUT_MATERIAL':walk(node,0)
    levels={}
    for node,d in depth.items():levels.setdefault(d,[]).append(node)
    for d,stack in levels.items():
        sizes=[max(285,105+len(n.inputs)*23) for n in stack]
        if d==0: sizes=[0]*len(stack)
        y=sum(sizes)*.43
        for node,height in zip(stack,sizes):
            node.location=(-340*d,y)
            y-=height+55


def build():
    global col,rng,M
    col=bpy.data.collections.new('PORT'); bpy.context.scene.collection.children.link(col)
    rng=random.Random(SEED);M={}
    finishes()
    wall()
    paint_boundary()
    for tag,pos,h in OPENINGS:
        sash(tag,pos,h)
        track(tag,pos,h)
    shaft()
    controls()
    clock()
    smalls()
    mounting_holes()
    # Finishing work is isolated so changes to it do not perturb the layout.
    for tag,(x,_,z),h in OPENINGS:
        blade_edges(tag,x,z+h/2+RISE[tag],h)
    for tag,pos,h in OPENINGS:
        liner_seams(tag,pos,h)
        house_lip(tag,pos,h)
        track_repairs(tag,pos[0],pos[2],h)
    stations()
    pencil()
    spare_lead()
    for mat in M.values():arrange_shader(mat)

    for ob in col.objects:
        if ob.animation_data:
            ob.animation_data.action.name=ob.name+'_Motion'
    M['EMIT_I_glazing'].node_tree.animation_data.action.name=P+'Arc_flicker'
