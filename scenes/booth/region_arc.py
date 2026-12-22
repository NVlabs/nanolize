"""Twin high intensity carbon arcs. Coordinates in metres in the tilted gate frame
except the exhaust above the sockets, which is vertical in the booth.
"""
import math, random
from math import sin, cos, pi, sqrt, exp, radians
import bpy
from mathutils import Matrix, Vector as V
import base as b
import sim

SEED=46187
UNITS=('I','II')
SIDE_WATTS=2.68
BACK_WATTS=1.84
SEAM_LEVEL=22.
ARC_PHASE=30  # a quiet stretch of the arc's drift over the last white frame change
VENTS=18
DOOR_FIXINGS=(-.702,-.393,-.129,.094,.313,.555,.738)
STUD_TURNS=12
FEED_MM=(2.20,.85)
CRATER_Y=b.MIRROR_Y+.133
GAP=.006
POSIT_R=.004
NEG_R=.0035
LOUVRES=28
ADJUSTERS=((.121,.159),(.038,.195),(-.096,.154))
BARREL_SEGMENTS=96
Y0,Y1=b.ARC_Y
Z0,Z1=b.ARC_Z
R=b.ARC_W/2-.010
C=Z0+R
A=Y0+.061
B=Y1-.078
HINGE_CENTRES=(A+.008,A+.194,B-.008)
EY=-.801
EZ=.037
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
TAU=2*pi

def current(g):
    # Ballast and the slow changing draught from the extractor. The quiet
    # part of the envelope coincides with the tail passing through the gate.
    t=g+ARC_PHASE
    ballast=.071*sin(.104*t+.51*sin(t*.04))+.059*cos(.057*t+2)
    slow=ballast+.028*sin(t*.457+cos(.3*t))+.023*sin(t*.213)
    flutter=.068*sin(1.731*t+.63*sin(.718*t)+.58*cos(t*.317))+.023*cos(2.65*t)
    return slow, flutter*(.5+.5*cos(.07173*g))**.46

def arc_flame(g):
    y=.00082*sin(.57*g)+.00079*cos(.119*g)+.0003*sin(g*1.544)
    z=.00134*sin(.34*g)+.00067*cos(.83*g)+.00039*cos(g*1.218)
    return y,z

def breathe(owner, path, strength, amount=1.):
    # Key everything on one independent supply. The reflected light is
    # steadier than the direct view of the plasma through the filter.
    reflected=path=='energy'
    for g in range(-10,b.TOTAL+15):
        q,ripple=current(g)
        swing=(1.19*q+.36*ripple) if reflected else (1.27*q+ripple)
        setattr(owner,path,strength*(1+amount*swing))
        owner.keyframe_insert(data_path=path,frame=g)
    b.story(owner)

def material(name, color, metal=0, rough=.45, emit=None):
    mat=bpy.data.materials.new('ARC_'+('EMIT_' if emit else '')+name)
    mat.use_nodes=True
    mat.diffuse_color=(*color,1)
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if emit:
        p.inputs['Emission Color'].default_value=(*emit[0],1)
        breathe(p.inputs['Emission Strength'],'default_value',emit[1])
        mat.cycles.emission_sampling='NONE'
        mat.node_tree.animation_data.action.name='ARC_'+name+'_drift'
    M[name]=mat
    return mat

def palette():
    material('case',(.061,.072,.064),.38,.388)
    material('door',(.075,.088,.073),.29,.406)
    material('iron',(.038,.042,.037),.52,.39)
    material('black',(.012,.013,.011),.16,.54)
    material('gunmetal',(.156,.166,.176),.61,.39)
    material('oxide',(.126,.075,.041),.45,.61)
    material('steel',(.24,.234,.207),.79,.32)
    material('nickel',(.53,.497,.405),.81,.245)
    material('brass',(.46,.241,.074),.72,.32)
    material('copper',(.58,.211,.085),.71,.31)
    material('sleeve',(.087,.052,.027),.03,.78)
    material('bakelite',(.047,.021,.013),.04,.24)
    material('honey',(.496,.296,.046),.06,.298)
    material('alloy',(.215,.203,.166),.76,.34)
    material('felting',(.023,.017,.015),.1,.77)
    material('litharge',(.34,.257,.144),.23,.53)
    material('horn',(.013,.015,.012),.07,.252)
    material('horn_fade',(.051,.043,.030),.04,.35)
    material('rubbed',(.108,.055,.027),.07,.304)
    material('ivorine',(.626,.429,.154),.07,.33)
    material('grease',(.038,.026,.014),.37,.234)
    material('twine',(.218,.123,.051),.018,.78)
    material('desilver',(.40,.338,.241),.63,.43)
    material('stove',(.139,.147,.141),.65,.46)
    material('pane',(.014,.012,.012),.15,.175)
    material('ivory',(.357,.307,.212),0,.59)
    material('gauge',(.365,.318,.221),.02,.62)
    material('scale',(.006,.005,.004),.05,.74)
    material('stamp',(.28,.255,.189),.39,.54)
    material('slit',(.23,.17,.12),0,.42,((.94,.91,1.),SEAM_LEVEL))
    material('warm',(.18,.12,.08),0,.42,((1.,.58,.26),4.5))
    material('smoke',(.026,.018,.012),.13,.21,((1.,.168,.014),.93))
    material('crystal',(.068,.076,.073),.29,.118)
    M['crystal'].node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.057
    material('instrument',(.57,.51,.373),.09,.44,((1.,.614,.288),.055))
    material('vermillion',(.288,.037,.009),.08,.51)
    material('badge',(.039,.042,.036),.26,.436)
    material('vellum',(.263,.233,.172),.17,.42)
    material('carbon',(.023,.011,.006),.15,.53)
    material('flue_glow',(.004,.004,.003),.1,.65,((1,.612,.209),1.13))
    material('wipe',(.235,.197,.145),.16,.46)
    M['wipe'].node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.236
    material('lip',(.296,.237,.17),.74,.32,((1,.41,.106),.48))
    material('glint',(.086,.072,.043),.64,.31,((1.,.812,.58),.38))
    material('ion',(.036,.017,.012),.22,.37,((1,.236,.035),.29))
    material('feed',(.071,.04,.017),.08,.25,((1.,.41,.049),1.25))
    material('faded',(.216,.215,.171),.14,.58)
    material('chalk',(.444,.394,.267),.11,.55)
    material('paper',(.324,.244,.133),.02,.79)
    material('tape',(.26,.153,.042),.1,.53)
    material('burnt',(.032,.016,.009),.09,.72)
    material('toast',(.132,.069,.018),.05,.80)
    material('pencil',(.026,.023,.019),.19,.62)
    material('fillet',(.066,.038,.02),.27,.33,((1.,.217,.033),.56))
    material('shadow_cap',(.019,.01,.006),.09,.65)
    material('filter_dust',(.176,.149,.113),.05,.56)
    material('tip',(.32,.15,.02),.15,.27,((1.,.66,.24),26.))

# Material utility. All scales here use metres. Each picture is packed once,
# shared by the variations of the same finish, independent of other regions.
def wear_map(key,asset,channel):
    import assets
    im=bpy.data.images.load(assets.path(asset,channel),check_existing=False)
    im.name='ARC_'+key
    im.colorspace_settings.name='Non-Color'
    im.pack()
    return im

class Surface:
    def __init__(self,key):
        self.mat=M[key]
        self.nt=self.mat.node_tree
        self.p=self.nt.nodes.get('Principled BSDF')
        self.xyz=self.node('TexCoord',-1600,320).outputs['Object']
    def node(self,t,x,y):
        n=self.nt.nodes.new('ShaderNode'+t)
        n.location=(x,y)
        return n
    def feed(self,a,s):
        if hasattr(a,'node'): self.nt.links.new(a,s)
        else: s.default_value=a
    def math(self,op,a,b,x,y,clamp=False):
        n=self.node('Math',x,y); n.operation=op
        self.feed(a,n.inputs[0]); self.feed(b,n.inputs[1]); n.use_clamp=clamp
        return n.outputs[0]
    def mix(self,f,a,b,x,y,mode='MIX'):
        n=self.node('MixRGB',x,y); n.blend_type=mode
        for j,k in enumerate([f,a,b]): self.feed(k,n.inputs[j])
        return n.outputs[0]
    def noise(self,size,d,x,y):
        n=self.node('TexNoise',x,y)
        self.feed(self.xyz,n.inputs[0])
        n.inputs['Scale'].default_value=size
        n.inputs['Detail'].default_value=d
        return n.outputs['Fac']
    def tex(self,img,scale,offset,y,rotate=0):
        mp=self.node('Mapping',-1320,y)
        self.feed(self.xyz,mp.inputs[0])
        mp.inputs[1].default_value=offset
        mp.inputs[2].default_value=(rotate,0,0)
        mp.inputs[3].default_value=(1/scale,)*3
        n=self.node('TexImage',-1110,y); n.image=img
        n.projection='BOX'; n.projection_blend=.27
        self.feed(mp.outputs[0],n.inputs[0])
        return n.outputs[0]
    def bump(self,src,dist,strength):
        n=self.node('Bump',-225,-465)
        n.inputs['Distance'].default_value=dist
        n.inputs['Strength'].default_value=strength
        self.feed(src,n.inputs['Height'])
        self.feed(n.outputs[0],self.p.inputs['Normal'])
    def gradient(self,centre,stretch,colors):
        mp=self.node('VectorMath',-1350,600)
        mp.operation='SUBTRACT'
        self.feed(self.xyz,mp.inputs[0]); self.feed(centre,mp.inputs[1])
        # Small motion of the source is magnified on the baffle, and
        # is seen through the fixed slits. The metal itself stays still.
        key=self.mat.name
        if key in ('ARC_EMIT_smoke','ARC_EMIT_feed','ARC_EMIT_flue_glow'):
            centre_socket=mp.inputs[1]
            for g in range(-5,b.TOTAL+8,2):
                dy,dz=arc_flame(g)
                if key.endswith('flue_glow'):
                    dy=dy*5+.0069*sin(g*.136)+.0044*cos(g*.061)
                    dz=dz*1.77+.0019*cos(g*.219)
                elif key.endswith('feed'):
                    dy*=.78; dz*=.66
                else:
                    dy*=1.65; dz*=1.26
                centre_socket.default_value=(centre[0],centre[1]+dy,centre[2]+dz)
                centre_socket.keyframe_insert('default_value',frame=g,index=1)
                centre_socket.keyframe_insert('default_value',frame=g,index=2)
            b.story(centre_socket)
        vec=self.node('VectorMath',-1130,600)
        vec.operation='MULTIPLY'
        self.feed(mp.outputs[0],vec.inputs[0]); self.feed(stretch,vec.inputs[1])
        dist=self.node('VectorMath',-900,600)
        dist.operation='LENGTH'
        self.feed(vec.outputs[0],dist.inputs[0])
        n=self.node('ValToRGB',-660,600)
        n.color_ramp.interpolation='EASE'
        for j,(pos,c) in enumerate(colors):
            e=n.color_ramp.elements[j] if j<2 else n.color_ramp.elements.new(pos)
            e.position=pos; e.color=(*c,1)
        self.feed(dist.outputs[1],n.inputs[0])
        self.feed(n.outputs[0],self.p.inputs['Emission Color'])
        return n.outputs[0]

    def yz_plane(self,im,y,z,w,h):
        split=self.node('SeparateXYZ',-2180,1060)
        self.feed(self.xyz,split.inputs[0])
        uv=self.node('CombineXYZ',-1490,1060)
        for j,(centre,span) in enumerate(((y,w),(z,h))):
            offs=self.math('SUBTRACT',split.outputs[1+j],centre,-1980,960-195*j)
            v=self.math('DIVIDE',offs,span,-1810,960-195*j)
            self.feed(self.math('ADD',v,.5,-1650,960-195*j),uv.inputs[j])
        tex=self.node('TexImage',-1290,1060)
        tex.image=im
        tex.extension='CLIP'
        self.feed(uv.outputs[0],tex.inputs[0])
        channels=self.node('SeparateXYZ',-978,1050)
        self.feed(tex.outputs[0],channels.inputs[0])
        return channels.outputs

def firing_map():
    """Three temperatures of aged lacquer. A plume growing wider uphill,
    a halo around the filter and the heat track of the hot inner baffle."""
    import numpy as np
    w,h=1024,768
    data=np.zeros((h,w,4),dtype=np.float32)
    data[:,:,3]=1
    rr=np.random.default_rng(3141)
    r=rr.uniform
    y=-1.06+np.arange(w)[None,:]*.72/w
    z=-.166+np.arange(h)[:,None]*.54/h
    # Slight feathering and drift from the fans in the top box.
    wisp=.0026*np.sin(y*143.+np.sin(z*217))+.0048*np.sin(y*63-z*44)+.0037*np.cos(z*37+y*21)
    def tint(dist,amount):
        dist=dist+wisp*4
        data[:,:,0]+=amount*np.exp(-((dist-.13)/.4)**2)
        data[:,:,1]+=amount*np.exp(-((dist-.55)/.37)**2)
        data[:,:,2]+=amount*np.exp(-((dist-.98)/.36)**2)
    gap=np.maximum(abs(y+.663)-.108,0)
    tint(np.hypot(gap/.105,(z-.246)/.103),.85)
    dx=np.maximum(abs(y-EY)-.082,0)
    dz=np.maximum(abs(z-EZ)-.049,0)
    tint(np.hypot(dx/.052,dz/.065),.79)
    tint(np.hypot((y+.836)/.112,(z-.356)/.058),.96)
    # Hotter ash ahead of the two carbon holders. A few thinner tracks
    # starting at different heights intermingle in the rising airstream.
    for j in (1,3,4,5,6,7,9,10,11,13,16):
        y0=A+.0034+(j+.5)*(B-A-.0066)/VENTS
        u=(z+.111)/r(.067,.178)
        v=y-y0-.005*u-.26*wisp*u
        power=r(.23,.67)
        a=power*np.exp(-np.square(u)-np.square(v/(r(.007,.012)+np.maximum(0,u)*.009)))
        data[:,:,0]+=a
        data[:,:,1]+=a*.3
    for k in range(3):
        data[:,:,k]*=r(.86,1.14,(h,w))
    im=bpy.data.images.new('ARC_Tempered_iron',width=w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(data,0,1).ravel())
    im.update()
    im.pack()
    return im

def patina(s,heat,hue,width,j,dustgrain):
    char,straw,blue=s.yz_plane(heat,-.7,.104,.72,.54)
    gain=s.node('Value',-985,1622)
    gain.name='ARC_heat_ratio'
    gain.outputs[0].default_value=1.
    # Superimpose the cooler blue at the outside, then the cooked
    # amber and carbon, broken up by the enamel's own surface grain.
    for k,(mask,col,mix) in enumerate([
        (blue,(.027,.058,.097,1),.59),
        (straw,(.158,.089,.039,1),.50),
        (char,(.048,.028,.019,1),.66)]):
        if j==2:
            col=[(.058,.084,.106,1),(.201,.118,.049,1),(.062,.038,.021,1)][k]
        a=s.math('MULTIPLY',mask,gain.outputs[0],-917,1220+137*k)
        a=s.math('MULTIPLY',a,mix,-694,1220+137*k)
        hue=s.mix(a,hue,col,-510+k*148,1190+170*k)
    width=s.math('ADD',width,s.math('MULTIPLY',a,.118,-601,1477),-287,1159,True)
    g=s.node('NewGeometry',-1228,1600)
    norm=s.node('SeparateXYZ',-1021,1870)
    s.feed(g.outputs['Normal'],norm.inputs[0])
    dust=s.node('Value',-949,2070)
    dust.name='ARC_settled'
    dust.outputs[0].default_value=.023
    up=s.math('MAXIMUM',norm.outputs[2],0,-748,1803)
    top=s.math('MULTIPLY',up,dust.outputs[0],-567,1809)
    coat=s.math('MULTIPLY',top,dustgrain,-402,1889)
    hue=s.mix(coat,hue,(.239,.201,.154,1),-201,1820)
    width=s.math('ADD',width,s.math('MULTIPLY',coat,.44,-398,2140),-208,2084,True)
    return hue,width

def retina():
    """Filming of the filter and oxidation of its surround, in mm.
    R = tarnish, G = impacts, B = prints and dust on the glass."""
    import numpy as np
    w,h=880,568
    rng0=np.random.default_rng(24787)
    r=rng0.uniform
    yy=((np.arange(w)+.5)/4-110)[None,:]
    zz=((np.arange(h)+.5)/4-71)[:,None]
    data=np.zeros((h,w,4),dtype=np.float32)
    data[:,:,3]=1
    def spot(channel,y,z,r1,r2,power,skew=0):
        low=int(max(0,(z+71-r2*2)*4))
        high=int(min(h,(z+71+r2*2)*4+2))
        margin=2*r1+abs(skew)*r2*2
        left=int(max(0,(y+110-margin)*4))
        right=int(min(w,(y+110+margin)*4+2))
        if left>=right or low>=high:return
        v=zz[low:high]-z
        u=yy[:,left:right]-y-v*skew
        strength=power*np.exp(-(u/r1)**2-(v/r2)**2)
        data[low:high,left:right,channel]+=strength*r(.45,1.55,strength.shape)
    # Dust and oxide collect inside the casting and under the washers.
    d=np.maximum(np.abs(yy)-55,np.abs(zz)-23)
    data[:,:,0]+=.76*np.exp(-((d+.3)/2.73)**2)
    for sy in (-1,1):
        for sz in (-1,1):
            spot(0,sy*75,sz*43,r(4,7),r(5,10),1.19,.12)
            for j in range(24):
                spot(0,sy*r(45,57),sz*r(19,27),r(.32,2.6),r(.18,1.8),r(.16,.8))
        spot(0,sy*67,-36,10,10,.46)
    spot(0,-2,-47,23,12,.62,.48)
    for j in range(86):
        spot(0,r(-54,54),r(-28,-22),r(.65,4.2),r(.15,2),r(.16,.86))
    # Coppery flecks of old nickel plate, caught at the corners.
    for y,z,dx,dz in [(-76,-47,8,4),(-83,39,2,8),(48,-51,14,2),
                  (74,46,9,6),(-65,34,3,9),(49,-26,8,3),(14,-46,6,3),(-11,-42,6,3)]:
        for k in range(37):
            u,v=y+r(-dx,dx),z+r(-dz,dz)
            a,b0=r(.14,1.86),r(.14,1.14)
            spot(0,u,v,1.5*a,1.7*b0,.65,.41)
            spot(1,u,v,a,b0,r(.12,1.61),.41)
    for k in range(180):
        spot(0,r(-87,87),r(-54,55),r(.23,1.96),r(.23,2.7),r(.15,.62))
    # Three different thumb contacts in the deposited film. The centre
    # is wiped clear much more often than the two recessed ends.
    for y,z,phi,w0,h0 in [(-39,14,-.39,10,15),(32,-16,.67,15,11),(50,8,-.11,9,17)]:
        u=(yy-y)*cos(phi)-(zz-z)*sin(phi)
        v=(zz-z)*cos(phi)+(yy-y)*sin(phi)
        t=np.hypot(u+.061*v+.46*np.sin(.41*v),v*.67+.28*np.sin(u*.38))
        fade=np.exp(-((u/w0)**2+(v/h0)**2)*1.32)
        pr=.48+.34*np.sin(7.32*t+.36*np.sin(u*2.93))+.13*np.sin(1.2*t)
        data[:,:,2]+=fade*pr*r(.36,1.36,pr.shape)
    data[:,:,2]+=.67*np.exp(-((d+.44)/2.24)**2)
    for k in range(166):
        z=r(-22,22)
        y=r(-54,54)
        if abs(y)<20 and abs(z)<12:continue
        spot(2,y,z,r(.12,.56),r(.12,.66),r(.22,1.38))
    im=bpy.data.images.new('ARC_Nickel_and_smoke',width=w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(data,0,1).ravel())
    im.update()
    im.pack()
    return im

def usage_mask():
    """Draw millimetre scale deposits and chips where they form on these two
    pressings. R carbon, G polishing, B exposed undercoat. One packed atlas."""
    import numpy as np
    w,h=1536,1184
    data=np.zeros((h*2,w,4),dtype=np.float32)
    data[:,:,3]=1
    dy,dz=.68/w,.524/h
    for i in range(2):
        rect=data[i*h:(i+1)*h]
        rr=np.random.default_rng(SEED+i+731)
        rand=rr.uniform
        def dab(c,y,z,ry,rz,a,lean=0,jitter=.0):
            l=max(0,int((y+1.03-ry*2-abs(lean)*rz*2)/dy))
            r=min(w,int((y+1.03+ry*2+abs(lean)*rz*2)/dy)+2)
            b0=max(0,int((z+.176-rz*2)/dz))
            t=min(h,int((z+.176+rz*2)/dz)+2)
            if r<=l or t<=b0:return
            v=(np.arange(b0,t)[:,None]+.5)*dz-.176-z
            u=(np.arange(l,r)[None,:]+.5)*dy-1.03-y-lean*v
            alpha=a*np.exp(-((u/ry)**2+(v/rz)**2))
            if jitter: alpha*=rr.uniform(1-jitter,1+jitter,(t-b0,r-l))
            rect[b0:t,l:r,c]+=alpha
        def patch(y,z,wid,ht,n,d):
            for k in range(n):
                Y0=y+rand(-wid,wid)*rand(.1,1)
                Z0=z+rand(-ht,ht)*rand(.16,1)
                s=rand(.0004,.0019)
                dab(2,Y0,Z0,s*d,s*(1.45-d*.5),rand(.14,1.5),rand(-.35,.35),.78)
        # Fingers hook the catch from below. Carbon builds up in the corners.
        for y,z in [(-.534,.014),(-.441,.014),(-.385,.005),(-.802,-.013)]:
            dab(0,y,z,.033,.025,.59,.18,.24)
            patch(y-.004,z-.010,.020,.015,42,1.16)
        for k in range(5):
            dab(1,-.525+.019*k,-.004+rand(-.008,.004),.018,.023,rand(.38,.61),.32,.16)
        for s in [-1,1]:
            dab(0,EY+s*.091,EZ-.007,.008,.066,.38,.0,.38)
            dab(0,EY,EZ+s*.055,.095,.007,.41,.0,.34)
            dab(1,EY+s*.094,EZ-.027,.027,.029,.41,.24,.18)
            patch(EY+s*.094,EZ-.047,.012,.009,17,1.24)
        # Fine drifts from four holes and soot streaks at the upper grille.
        for j in (3,6,10,11):
            y=A+.0034+(j+.5)*(B-A-.0066)/VENTS
            dab(0,y,-.095,.011,.027,rand(.39,.85),.083,.41)
        for y,rad,direction0 in ((-.724,.005,-.23),(-.687,.014,-.066),(-.637,.008,-.142)):
            dab(0,y,.29,rad,.049,rand(.51,.84),direction0,.51)
            dab(0,y+.011,.298,.023,.031,.24,-.22,.39)
        for y in (A+.011,B-.011):
            dab(0,y,.018,.012,.173,.36,0,.26)
            for k in range(12):
                patch(y+rand(-.009,.006),rand(-.12,.16),.005,.012,19,.58)
        for y in (A+.008,A+.19,B-.01):
            dab(0,y,.171,.032,.024,.79,-.05,.4)
            patch(y,.173,.046,.003,22,2.04)
        # Paint blisters on I. Sparsely distributed impact chips elsewhere.
        if not i:
            dab(0,-.69,-.056,.019,.012,.47,.31,.42)
            patch(-.69,-.056,.014,.009,52,.82)
        for k in range(10):
            patch(rand(A,B),rand(-.105,.164),.003,.002,2,.7)
        # A cloth is drawn round the corner of the sight. Each tuft follows
        # the same changing curvature, leaving carbon at the end of the stroke.
        def sweep(c,y,z,l,slope,bow,rad,a):
            L=int(max(4,l/dy))
            for j in range(L):
                t=j/L
                z1=z+t*l*(slope+bow*(1.-t))
                dab(c,y+t*l,z1,.00068,rad,a*(sin(pi*t)**.43)*rand(.5,1.27),0,.48)
        ycloth=-.716+rand(-.021,.014)
        for j in range(19):
            t=rand(-.015,.014)
            sweep(1,ycloth+rand(-.012,.012),.093+t,rand(.098,.141),.085,.44,
                  rand(.00038,.00142),rand(.024,.069))
        for j in range(11):
            sweep(0,-.765+rand(-.008,.021),.117+rand(-.007,.005),
                  rand(.066,.123),-.052,.31,rand(.00045,.0025),rand(.021,.053))
        # Dust and old oil have wept out under two hinge bushes. Soot from
        # the slotted baffle fans out over the curved bonnet.
        for y in (A+.017,A+.188,B-.019):
            dab(0,y,.166,.024,.021,.47,-.03,.6)
            for k in range(6):
                h0=rand(.008,.038)
                dab(0,y+rand(-.012,.012),.158-.28*h0,rand(.0006,.0037),
                    h0,rand(.17,.44),.071+rand(-.026,.029),.54)
        for y0,side,width0,tall in ((-.762,-1,.71,.82),(-.676,1,1.25,.94),(-.573,1,.67,.57)):
            for k in range(7):
                dab(0,y0+rand(-.013,.013),.286+rand(-.013,.003),rand(.002,.012)*width0,
                    rand(.035,.071)*tall,rand(.10,.45),-.18+.103*side+rand(-.1,.1),.63)
        # Bodywork is scuffed only along the path of the latch and the
        # bottom edge of the inspection frame. Narrow tracks catch light.
        for y0,z0,l0,slope,curve in [(-.586,-.014,.054,.4,-.115),
                         (-.658,.072,.046,.38,.09),(-.868,-.027,.061,-.12,-.17),
                         (-.497,.049,.022,.18,.26),(-.782,.142,.028,-.21,.12),
                         (-.971,.054,.025,.42,.12)]:
            for j in range(5):
                sweep(2,y0+rand(-.011,.012),z0+rand(-.004,.004),l0*rand(.32,1.14),
                      slope+rand(-.08,.08),curve,rand(.00018,.00049),rand(.06,.23))
        for y in (A+.0144,B-.0142):
            for angle in DOOR_FIXINGS:
                z=C+sin(angle)*R
                dab(0,y,z,.009,.008,.82,.07,.36)
                patch(y+.005,z-.002,.008,.006,11,.84)
        # A few ragged raised patches from the cracked finish, and
        # swept carbon crescents on the punched inlets.
        for j in (3,6,10,11):
            y=A+.0034+(j+.5)*(B-A-.0066)/VENTS
            z=C-R*sin(.612)
            dab(0,y,z+.009,.013,.033,.85,.10,.52)
            dab(1,y+.004,z-.008,.011,.003,.65,.36,.25)
            patch(y-.005,z-.006,.008,.002,16,1.12)
        if not i:
            patch(-.693,-.059,.013,.007,24,1.35)
            dab(0,-.685,-.058,.026,.024,.32,.12,.6)
        if not i:
            for j in (1,4,5,7,9,13,16):
                y=A+.0034+(j+.5)*(B-A-.0066)/VENTS
                h0=rand(.027,.084)
                dab(0,y,-.096,.008,h0,rand(.21,.43),rand(-.1,.19),.64)
                dab(0,y+.005,-.086,.002,h0*.91,.26,.106,.41)
            for k in range(18):
                y1=rand(-.799,-.612)
                dab(0,y1,.276,rand(.001,.006),rand(.004,.023),rand(.39,.97),-.114,.42)
                patch(y1,.277,.004,.003,6,1.27)
        else:
            rect[:,:,0]*=.41
            rect[:,:,2]*=.8
    np.clip(data,0,1,out=data)
    im=bpy.data.images.new('ARC_Soot_and_contact',width=w,height=h*2,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(data.ravel())
    im.update()
    im.pack()
    return im

def etched(s,im,hue,width,grain):
    # y,z -> atlas coordinates. The second machine occupies the upper half.
    split=s.node('SeparateXYZ',-2070,1100)
    s.feed(s.xyz,split.inputs[0])
    co=s.node('CombineXYZ',-1470,1160)
    for index,start,scale in [(0,1.03,1/.68),(1,.176,1/1.048)]:
        v=s.math('ADD',split.outputs[index+1],start,-1890,1030+index*188)
        s.feed(s.math('MULTIPLY',v,scale,-1690,1030+index*188),co.inputs[index])
    tex=s.node('TexImage',-1140,1040)
    tex.extension='CLIP'; tex.image=im
    offset=s.node('VectorMath',-1320,1050)
    offset.name='ARC_atlas_offset'
    offset.operation='ADD'
    s.feed(co.outputs[0],offset.inputs[0]); offset.inputs[1].default_value=(0,0,0)
    s.feed(offset.outputs[0],tex.inputs[0])
    rgb=s.node('SeparateXYZ',-846,1020)
    s.feed(tex.outputs[0],rgb.inputs[0])
    soot,oil,peel=rgb.outputs
    hue=s.mix(soot,hue,(.012,.011,.009,1),-629,985)
    hue=s.mix(oil,hue,(.041,.034,.021,1),-444,888)
    hue=s.mix(peel,hue,(.245,.217,.171,1),-214,843)
    width=s.math('ADD',width,s.math('MULTIPLY',soot,.218,-646,636),-421,645)
    width=s.math('SUBTRACT',width,s.math('MULTIPLY',oil,.178,-635,456),-218,565,True)
    grain=s.math('SUBTRACT',grain,peel,-403,-612)
    grain=s.math('ADD',grain,s.math('MULTIPLY',soot,.33,-498,-766),-364,-650)
    return hue,width,grain

def temper_pipes():
    # Colour is in world height, keyed to each collar. The splice on II
    # has a relatively new upper length of galvanized pipe.
    for i,unit in enumerate(UNITS):
        key='galvanized_'+unit
        M[key]=M['stove'].copy()
        M[key].name='ARC_'+key
        s=Surface(key)
        split=s.node('SeparateXYZ',-1832,1528)
        s.feed(s.xyz,split.inputs[0])
        h=s.math('SUBTRACT',split.outputs[2],b.STACKS[i][2],-1605,1528)
        mott=s.noise(42,2,-1397,1847)
        tarnish=s.math('SUBTRACT',mott,.5,-1126,1744)
        f=s.math('ADD',h,s.math('MULTIPLY',tarnish,.083,-927,1789),-770,1486)
        ramp=s.node('ValToRGB',-521,1567)
        ramp.color_ramp.interpolation='EASE'
        stops=[(0.,(.044,.032,.026)),(.067,(.078,.049,.029)),(.108,(.202,.121,.053)),
             (.145,(.113,.076,.07)),(.199,(.039,.059,.101)),(.26,(.102,.103,.114)),
             (.328,(.167,.131,.094)),(.431,(.139,.136,.123)),(.466,(.071,.059,.04)),
             (.488,(.046,.044,.04)),(.514,(.082,.075,.066)),(.558,(.151,.148,.132)),
             (.67,(.145,.139,.124)),(.825,(.097,.094,.085)),(1.,(.139,.129,.124))]
        if i:
            stops=[(0.,(.049,.042,.036)),(.07,(.043,.038,.033)),(.099,(.072,.049,.037)),
                   (.142,(.118,.116,.132)),(.228,(.141,.127,.107)),(.443,(.136,.124,.112)),
                   (.473,(.043,.036,.031)),(.503,(.068,.059,.049)),(.53,(.196,.206,.208)),
                   (.79,(.153,.157,.162)),(1.,(.168,.174,.182))]
        for j,(pos,c) in enumerate(stops):
            e=ramp.color_ramp.elements[j] if j<2 else ramp.color_ramp.elements.new(pos)
            e.position=pos; e.color=(*c,1)
        s.feed(f,ramp.inputs[0])
        base=s.p.inputs['Base Color'].links[0].from_socket
        gloss=s.p.inputs['Roughness'].links[0].from_socket
        mixed=s.mix(.66,base,ramp.outputs[0],-251,1439)
        scale=s.math('MULTIPLY',tarnish,.48,-662,1222)
        s.feed(s.math('ADD',gloss,scale,-217,1262),s.p.inputs['Roughness'])
        tone=s.math('ADD',s.math('MULTIPLY',tarnish,1.04,-674,988),1.,-505,988)
        s.feed(s.mix(.77,mixed,tone,-160,1013,'MULTIPLY'),s.p.inputs['Base Color'])

def finishes():
    localized=usage_mask()
    heat=firing_map()
    marks=wear_map('Rubs','acg_paintedmetal004','rough')
    wipe=wear_map('Streaks','acg_surfaceimperfections003','opacity')
    touch=wear_map('Press','acg_fingerprints009','opacity')
    for j,key in enumerate(['door','case','iron','stove','steel','nickel','brass','bakelite','honey','sleeve']):
        s=Surface(key)
        body=j in (0,1,2)
        rough=s.p.inputs['Roughness'].default_value
        col=tuple(s.p.inputs['Base Color'].default_value)
        clean=s.noise(16.3+2*j,2,-1300,120)
        grain=s.noise(535 if body else 321,1,-1260,-300)
        smear=s.tex(touch if j>=4 else wipe,.157 if j>=4 else .541,(.27,.64+j*.42,.66),-815,-.14)
        # Weak variegation in the paint. The specular width changes far more.
        stain=s.math('ADD',clean,smear,-760,-306)
        hue=s.mix(stain,tuple(x*.68 for x in col[:3])+(1,),tuple(x*1.21 for x in col[:3])+(1,),-574,258)
        width=s.math('MULTIPLY',stain,.313 if body else .38,-628,-64)
        width=s.math('ADD',width,rough-.128,-420,-108)
        if j<=4:
            scar=s.tex(marks,.54 if not j else .398+j*.041,(.41,.07+j*.35,.04),-1270,.24+j*.41)
            sc=s.math('SUBTRACT',scar,.16,-764,-985,True)
            cut=s.math('MULTIPLY',sc,.55 if body else .35,-570,-1000,True)
            hue=s.mix(cut,hue,(.225,.206,.164,1) if body else (.305,.286,.253,1),-273,239)
            width=s.math('ADD',width,s.math('MULTIPLY',cut,.172,-427,-745),-213,-66)
            grain=s.math('SUBTRACT',grain,cut,-478,-475)
        if j==0:
            # Broken gloss of old baked enamel between the wiped areas.
            fing=s.tex(touch,.322,(.73,.17,.292),-1680,-.117)
            scuff=s.math('SUBTRACT',s.noise(68,1,-1002,-1588),.5,-764,-1450)
            width=s.math('ADD',width,s.math('MULTIPLY',scuff,.32,-483,-1420),-287,-1180)
            width=s.math('ADD',width,s.math('MULTIPLY',fing,.36,-683,-1590),-386,-1322)
        if j in (0,1):
            hue,width=patina(s,heat,hue,width,j,clean)
            hue,width,grain=etched(s,localized,hue,width,grain)
        s.feed(hue,s.p.inputs['Base Color'])
        s.feed(width,s.p.inputs['Roughness'])
        s.bump(grain,.00064 if body else .00018,.59 if body else .30)
    temper_pipes()
    material('slats',(.19,.189,.156),.73,.36)
    s=Surface('slats')
    stock=s.mix(s.noise(74,4,-923,434),(.10,.095,.086,1),(.39,.383,.32,1),-617,547)
    hue,width=patina(s,heat,stock,.36,2,.57)
    hue,width,grain=etched(s,localized,hue,width,s.noise(523,2,-1280,-545))
    s.feed(hue,s.p.inputs['Base Color'])
    s.feed(width,s.p.inputs['Roughness'])
    s.bump(grain,.00037,.45)
    for key in ('case','door','slats'):
        other=M[key].copy()
        other.node_tree.nodes['ARC_heat_ratio'].outputs[0].default_value=.265
        other.node_tree.nodes['ARC_settled'].outputs[0].default_value=.21
        other.name='ARC_II_'+key
        other.node_tree.nodes['ARC_atlas_offset'].inputs[1].default_value=(0,.5,0)
        M[key+'_II']=other
    s=Surface('gauge')
    pat=s.noise(67,2,-1104,1)
    s.feed(s.mix(pat,(.224,.176,.11,1),(.54,.464,.324,1),-689,204),s.p.inputs['Base Color'])
    s=Surface('badge')
    ink=s.tex(marks,.27,(.34,.16,.17),38,.4)
    s.feed(s.mix(ink,(.027,.031,.026,1),(.104,.093,.074,1),-698,212),s.p.inputs['Base Color'])
    s.feed(s.math('ADD',.369,s.math('MULTIPLY',ink,.4,-620,0),-286,0),s.p.inputs['Roughness'])
    s.bump(ink,.00032,.62)
    s=Surface('ivory')
    ink=s.noise(177,2,-1068,0)
    s.feed(s.mix(ink,(.137,.124,.08,1),(.488,.425,.286,1),-754,126),s.p.inputs['Base Color'])
    cast=retina()
    s=Surface('alloy')
    scale,nicks,_=s.yz_plane(cast,EY,EZ,.220,.142)
    metal=s.mix(s.noise(67,4,-1280,42),(.138,.121,.096,1),(.302,.285,.243,1),-990,40)
    hue=s.mix(scale,metal,(.039,.026,.015,1),-698,490)
    s.feed(s.mix(nicks,hue,(.391,.322,.227,1),-407,573),s.p.inputs['Base Color'])
    dull=s.mix(scale,(.28,.28,.28,1),(.67,.67,.67,1),-633,278)
    s.feed(s.mix(s.tex(touch,.166,(.5,.24,.52),-620),dull,(.57,.57,.57,1),-357,251),s.p.inputs['Roughness'])
    s.bump(s.math('SUBTRACT',s.noise(636,2,-897,-275),nicks,-442,-372),.00041,.57)
    for key in ('smoke','pane'):
        s=Surface(key)
        printmap=s.tex(touch,.143,(.358,.906,.172),-135,-.361)
        _,_,films=s.yz_plane(cast,EY,EZ,.220,.142)
        fg=s.math('ADD',films,s.math('MULTIPLY',printmap,.47,-885,171),-637,130,True)
        s.feed(s.mix(fg,(.008,.006,.005,1),(.175,.114,.059,1),-328,552),s.p.inputs['Base Color'])
        s.feed(s.math('ADD',.092,s.math('MULTIPLY',fg,.61,-678,-130),-420,-197),s.p.inputs['Roughness'])
        if key=='smoke':
            glow=s.gradient((.228,EY+.002,EZ),(.5,17,28),[
                (0,(4.5,1.45,.253)),(.114,(1.8,.37,.02)),(.367,(.252,.044,.003)),(.767,(.036,.004,.0005)),(1,(.004,.001,0))])
            s.feed(s.mix(fg,glow,(.009,.003,.002,1),-318,309),s.p.inputs['Emission Color'])
    s=Surface('feed')
    s.gradient((.147,-.89,.259),(1,21,41),[(0,(1,.50,.11)),(.2,(.82,.324,.054)),(.63,(.34,.116,.019)),(1,(.085,.032,.007))])
    s=Surface('lip')
    s.gradient((.227,EY,EZ),(32,22,28),[(0,(1,.482,.089)),(.53,(1.,.42,.055)),(.77,(.368,.077,.014)),(1,(.004,.002,.001))])
    s=Surface('fillet')
    s.gradient((.226,EY,EZ),(.01,28,89),[(0,(1,.354,.031)),(.26,(.82,.131,.01)),
                 (.49,(.44,.071,.006)),(.91,(.102,.017,.0008)),(1.,(.068,.011,.0005))])
    s=Surface('flue_glow')
    s.gradient((0,-.693,.248),(.01,11.06,65),[(0,(1.,.69,.37)),(.2,(.89,.485,.183)),(.57,(.197,.071,.018)),(1,(.002,.001,0))])
    for key in ('slit','warm'):
        s=Surface(key)
        n=s.node('TexNoise',-1143,126)
        n.noise_dimensions='4D'
        n.inputs['Scale'].default_value=49
        n.inputs['Detail'].default_value=1.4
        s.feed(s.xyz,n.inputs[0])
        phase=n.inputs['W']
        for g in range(-6,b.TOTAL+10,2):
            y,z=arc_flame(g)
            phase.default_value=1.66+.054*cos(.188*g)+47*y+26*z
            phase.keyframe_insert('default_value',frame=g)
        b.story(phase)
        f=n.outputs['Fac']
        micro=s.math('MULTIPLY',s.noise(349,2,-1198,-197),.179,-952,-118)
        v=s.math('SUBTRACT',s.math('ADD',f,micro,-937,150),.45,-810,79,True)
        s.feed(s.mix(s.math('MULTIPLY',v,3.2,-598,117,True),(.056,.018,.005,1),tuple(s.p.inputs['Emission Color'].default_value),-354,136),s.p.inputs['Emission Color'])

def frame(axis):
    w=V(axis).normalized()
    u=(Z if abs(w.z)<.98 else Y).cross(w).normalized()
    return u,w.cross(u),w

class Parts:
    """One grouped mesh per assembly. Profiles wind CCW viewed from the end."""
    def __init__(self):
        self.v=[]; self.f=[]; self.m=[]
    def face(self,verts,m):
        n=len(self.v)
        self.v.extend(verts)
        self.f.append(tuple(range(n,len(self.v))))
        self.m.append(m)
    def loft(self,rings,m,cap=True,closed=True):
        n=len(rings[0]); p=len(self.v)
        if cap:
            self.f.append(tuple(reversed(range(p,p+n)))); self.m.append(m)
        for i,r in enumerate(rings):
            self.v.extend(r)
            if i:
                for j in range(n-int(not closed)):
                    a=p+j; d=p+(j+1)%n
                    self.f.append((a,d,d+n,a+n))
                    self.m.append(m if isinstance(m,str) else m[i-1])
                p+=n
        if cap:
            self.f.append(tuple(range(p,p+n))); self.m.append(m)
    def spin(self,org,axis,profile,m,n=32,cap=True,phase=0):
        u,v,w=frame(axis)
        circ=[u*cos(TAU*j/n+phase)+v*sin(TAU*j/n+phase) for j in range(n)]
        rings=[]
        for h,r in profile:
            o=V(org)+w*h
            rings.append([o+d*r for d in circ])
        self.loft(rings,m,cap)
    def rod(self,a,b,r,m,n=20,bev=0):
        d=V(b)-V(a); L=d.length
        e=min(bev,.45*L,.8*r)
        prof=[(0,r-e),(e,r),(L-e,r),(L,r-e)] if e else [(0,r),(L,r)]
        self.spin(a,d,prof,m,n)
    def rect(self,c,axis,profile,m,n=4,cap=True):
        u,v,w=frame(axis)
        rings=[]
        for h,width,height,r in profile:
            ring=[]
            for i in range(4):
                for j in range(n+1):
                    a=pi/2*(i+j/n)
                    x=(width*.5-r)*(1 if i in (0,3) else -1)+r*cos(a)
                    y=(height*.5-r)*(1 if i<2 else -1)+r*sin(a)
                    ring.append(V(c)+w*h+u*x+v*y)
            rings.append(ring)
        self.loft(rings,m,cap)
    def box(self,c,d,m,e=.001,axis=Z,n=2):
        # dims along transverse, up and normal axes. +X faces use (Y,Z,X).
        a,b,t=d; r=max(.00001,min(e,a*.45,b*.45,t*.45))
        self.rect(c,axis,[(-t/2,a-r,b-r,r*.5),(-t/2+r,a,b,r),(t/2-r,a,b,r),(t/2,a-r,b-r,r*.5)],m,n)
    def skin(self,a,b,lo,hi,r,m,n=48):
        self.loft([[(r*cos(t),y,C+r*sin(t)) for t in (lo+(hi-lo)*j/n for j in range(n+1))] for y in (b,a)],m,False,False)
    def finish(self,name,weld=False):
        name=prefix+name
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.f,shade_flat=False)
        mats=list(dict.fromkeys(self.m))
        for key in mats:
            variant=key+'_II' if prefix=='ARC_II_' and key in ('case','door','slats') else key
            mesh.materials.append(M[variant])
        ids={k:i for i,k in enumerate(mats)}
        mesh.polygons.foreach_set('material_index',[ids[m] for m in self.m])
        if weld:
            import bmesh
            bm=bmesh.new()
            bm.from_mesh(mesh)
            bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000004)
            bm.to_mesh(mesh)
            bm.free()
        mesh.update()
        mesh.set_sharp_from_angle(angle=radians(38))
        ob=bpy.data.objects.new(name,mesh)
        col.objects.link(ob)
        ob.parent=root
        return ob

def follow(ob,prop,k,v0,v1):
    for g,value in ((1,v0),(b.TOTAL,v1)):
        getattr(ob,prop)[k]=value
        ob.keyframe_insert(data_path=prop,index=k,frame=g)
    for fc in ob.animation_data.action.fcurves:
        for key in fc.keyframe_points: key.interpolation='LINEAR'
    b.story(ob)

def internals(i):
    # Broad, perforated bowl silvered toward +Y. Positive crater faces back at the bowl.
    p=Parts()
    dish=[(.055,.178),(.037,.147),(.021,.112),(.011,.083),(.003,.046),(0,.017)]
    p.spin((0,b.MIRROR_Y,0),Y,[(h-.005,r+.001) for h,r in reversed(dish)]+dish,'nickel',64,False)
    p.spin((0,b.MIRROR_Y,0),Y,[(.038,.171),(.05,.181),(.056,.181),(.057,.177)],'iron',48,False)
    p.box((0,-.668,-.132),(.264,.614,.011),'iron',.004)
    for x in (-.058,.058):
        p.rod((x,-.959,-.108),(x,-.359,-.108),.009,'steel')
    p.box((0,-.742,-.12),(.098,.122,.007),'steel',.0015)
    for s in (1,-1):
        p.box((s*.049,-.742,-.114),(.003,.125,.017),'steel')
        p.box((0,-.742+s*.061,-.114),(.097,.003,.017),'steel')
        for x in (-.029,.021):
            y=-.763+.019*s
            p.rod((x,y,-.117),(x,y,-.116),.017,'black',13)
    if not i:
        p.rod((0,CRATER_Y-GAP,-.001),(0,CRATER_Y,0),.0028,'tip',18,.0009)
    p.finish('Mirror_14in_and_ash_pan')
    for sign,r,motion in ((1,POSIT_R,-FEED_MM[0]/1000),(-1,NEG_R,FEED_MM[1]/1000)):
        tip=CRATER_Y-(GAP if sign<0 else 0)
        z=-.001 if sign<0 else 0
        length=(.187 if not i else .295) if sign>0 else (.203 if not i else .224)
        clamp=tip+sign*(length-.044)
        p=Parts()
        p.spin((0,tip,z),Y*sign,[(0,r*.71),(.003,r),(.013,r)],'black',20)
        p.rod((0,tip+sign*.013,z),(0,tip+sign*.026,z),r,'steel')
        p.rod((0,tip+sign*.026,z),(0,tip+sign*length,z),r,'copper')
        rod=p.finish('Positive_8mm' if sign>0 else 'Negative_7mm')
        p=Parts()
        p.box((0,clamp,-.104),(.147,.044,.032),'iron',.003)
        p.rod((0,clamp,-.103),(0,clamp,-.017),.013,'steel',12,.001)
        p.box((0,clamp,-.012),(.033,.042,.018),'brass',.002)
        p.box((0,clamp,.008),(.031,.029,.009),'brass',.002)
        for x in [-.011,.011]:
            p.rod((x,clamp,-.017),(x,clamp,.016),.003,'steel',10)
        jaws=p.finish('Holder_pos' if sign>0 else 'Holder_neg')
        if not i:
            # shortening a rod about its crater keeps the light at the focus
            rod.data.transform(Matrix.Translation((0,-tip,0)))
            rod.location.y=tip
            follow(rod,'scale',1,1.,1.-abs(motion)/length)
            follow(jaws,'location',1,0.,motion)

def stroke(p,surface,line,width,m,skip=0):
    # Freehand on a curved surface. Width is controlled by nib pressure.
    for a,b1 in zip(line,line[1:]):
        a=V(a); b1=V(b1)
        d=b1-a
        n=V((-d.y,d.x)).normalized()
        steps=max(2,int(d.length/.0012))
        strips=[]
        for j in range(steps+1):
            t=j/steps
            o=a+t*d+n*(.15*width*sin(t*3.2)+rng.uniform(-.13,.13)*width)
            w=width*(.73+.38*sin(pi*t))*rng.uniform(.71,1.14)*.5
            strips.append([surface(*(o+n*w)),surface(*(o-n*w))])
        for j in range(steps):
            if rng.random()>=skip:
                p.face(strips[j]+strips[j+1][::-1],m)

def hand_mark(i):
    p=Parts()
    y=-.939+.006*i
    theta=.102+i*.037
    def sheet(u,v):
        return surf(y+u+.107*v,theta+(v+u*.072)/R,R+.00019)
    pigment='faded' if i else 'chalk'
    # A booth number added in chinagraph, worn off at its lower end
    for j in range(i+1):
        c=(j-i*.5)*.018
        h=.022+rng.uniform(-.0012,.001)
        stroke(p,sheet,[(c-.001,-h),(c+.0004,-.003),(c+.0006,h+.001)],.0051,pigment,.084 if i else .012)
        for sign in [-1,1]:
            q=sign*h
            stroke(p,sheet,[(c-.010,q-.0015),(c-.002,q),(c+.011,q+.0009)],.0035,pigment,.132 if i else .027)
    p.finish('Chalk_number')

def field_note():
    p=Parts()
    # Scorched slip from the carbon carton, retained by the cold machine.
    # Width, free bottom, yaw and curled lower corner measured on the door.
    y0=-.601
    a=-.054
    w=.08
    h=.053
    def page(u,v,extra=0.):
        t=(.5-v/h)
        y=y0+u+v*.087
        theta=a+(v-u*.087)/R
        curl=t**3*(.009+.0046*sin(u*88))
        crease=.00038*abs(sin(u*56+v*26))
        return surf(y,theta,R+.00046+curl+crease+extra)
    nz,ny=24,40
    verts=[]
    for ix in range(ny+1):
        u=w*(ix/ny-.5)
        row=[]
        for iz in range(nz+1):
            v=h*(iz/nz-.5)
            singe=.0041*exp(-((u-.023)/.0094)**2)
            v+=singe*(1-iz/nz)**4
            if iz==0: v+=rng.uniform(-.00056,.00067)
            row.append(page(u,v))
        verts.append(row)
    for j in range(ny):
        for k in range(nz):
            d=((j-32)**2*.87+k*k)**.5+rng.uniform(-.7,.7)
            m='burnt' if d<3.8 else ('toast' if d<7 else 'paper')
            p.face([verts[j][k],verts[j+1][k],verts[j+1][k+1],verts[j][k+1]],m)
    for j in range(ny):
        u0=w*(j/ny-.5)
        for k in (0,nz):
            a1,b1=verts[j][k],verts[j+1][k]
            p.face([a1,b1,b1-.0004*X,a1-.0004*X],'toast')
    # A hand has jotted the two diameters and polarity, then underlined them.
    def ink(u,v): return page(u,v,.00014)
    def glassine(u,v): return page(u,v,.00058)
    for ln in [
        [(-.031,.005),(-.020,.005)],[(-.025,-.0005),(-.025,.011)],
        [(-.015,.009),(-.012,.012),(-.007,.011),(-.007,.007),(-.015,.001),(-.013,-.003),(-.007,-.003),(-.006,.001),(-.015,.009)],
        [(.004,.005),(.013,.005)],[(.018,.011),(.029,.011),(.021,-.004)],
        [(-.024,-.009),(-.003,-.010),(.024,-.009)],
        [(-.027,-.012),(.002,-.011)]]:
        stroke(p,ink,ln,.00115,'pencil')
    # two old tape ends
    for u in (-.027,.024):
        p.loft([[glassine(u+f*.008+t*.003,.019+t*.013) for f in [-1,1]] for t in [0,.25,.5,.75,1]],'tape',False,False)
    p.finish('Trim_note',True)

def blisters():
    p=Parts()
    for k in range(25):
        y=-.69+rng.uniform(-.010,.010)
        a=-.351+rng.uniform(-.026,.026)
        n=direction(a)
        r=rng.uniform(.0004,.00184)
        p.spin(surf(y,a,R-.0002),n,[(0,r),(.00014,r*.84),(.00033,r*.51)],'case' if k%5 else 'steel',9)
    p.finish('Blister')

def hinges(i):
    p=Parts()
    for sign in (1,-1):
        x=sign*.157
        c=V((x,0,.187))
        p.rod(c+Y*(A-.021),c+Y*(B+.021),.0064,'steel',24,.0018)
        for y,side in [(A-.021,-1),(B+.021,1)]:
            p.spin(c+y*Y,Y*side,[(-.006,.0108),(.002,.0108),(.005,.009),(.007,.005)],'brass',24)
        for k,y in enumerate(HINGE_CENTRES):
            lug=c+y*Y
            p.rod(lug-.019*Y,lug+.019*Y,.0114,'iron',28,.001)
            for d in (1,-1):
                p.rod(lug+Y*d*.018,lug+Y*d*.020,.0093,'steel',24,.0005)
            p.box((x*.938,y,.177),(.027,.034,.024),'case',.003)
            p.rod(lug-.003*Z,lug+.014*Z,.005,'iron',16,.0006)
            screw(p,lug+Z*.014,Z,.0038,'brass' if k==1 else 'steel',False)
            if sign<0: continue
            # elongated break in the oxide where a thumb rubs the barrel
            for n in range(10):
                a=rng.uniform(-.04,.63)
                y0=y+rng.uniform(-.016,.011)
                s=min(rng.uniform(.001,.015),y+.0176-y0)
                width=rng.uniform(.023,.09)
                strips=[]
                for j in range(5):
                    strips.append([c+Y*(y0+s*j/4)+direction(a+f*width*(.06+sin(pi*j/4)))*.01148 for f in (1,-1)])
                p.loft(strips,'steel' if n%4 else 'nickel',False,False)
    p.finish('Hinge_pins')

def barrel(i):
    p=Parts()
    p.skin(A,B,-pi,pi,R-.005,'iron',BARREL_SEGMENTS)
    p.skin(A+.002,B-.002,.835,TAU-.811,R,'case',128)
    for y in (A-.008,B+.008):
        p.spin((0,y,C),Y,[(-.009,R-.002),(-.008,R+.002),(-.005,R+.005),(.005,R+.005),(.008,R+.002),(.009,R-.002)],'iron',96)
    p.spin((0,0,C),Y,[(Y0-.039,.127),(Y0-.038,.14),(Y0-.033,.153),(Y0-.024,.164),(Y0+.009,.194),(Y0+.027,.208),(Y0+.039,.215),(A-.012,.216)],'case',96)
    p.spin((0,0,C),Y,[(B+.01,.216),(B+.02,.214),(B+.038,.203),(B+.065,.172),(Y1,.12)],'case',96)
    p.rect((0,0,.238),Y,[(A-.007,.203,.173,.038),(A+.001,.236,.196,.05),(A+.02,.257,.204,.055),(B-.027,.257,.204,.055),(B+.001,.221,.17,.046)],'case',7)
    p.rod((0,b.STACK_Y,Z1-.027),(0,b.STACK_Y,Z1+.011),.098,'iron',56,.004)
    p.finish('Casting')
    saddle(i)
    hinges(i)
    hand_mark(i)
    if i: field_note()
    else: blisters()

def saddle(i):
    p=Parts()
    t=b.TABLE_Z
    for y in (A-.01,B+.007):
        for s in (1,-1):
            x=.116*s
            c=V((x,y,t))
            # Sole plate and screw jack. Thin shadow over the threaded pillar.
            p.rect(c,Z,[(-.001,.101,.057,.012),(.004,.101,.057,.012),(.009,.095,.052,.011),(.011,.091,.049,.009)],'iron',4)
            p.spin(c,Z,[(.009,.024),(.013,.024),(.017,.0185),(.028,.0145),(.033,.0155)],'case',24)
            p.rod(c+.03*Z,c+.064*Z,.009,'steel',20)
            for k in range(5):
                h=.034+k*.0022
                p.rod(c+Z*h,c+Z*(h+.0013),.0102,'iron',12)
            p.rod(c+.042*Z,c+.053*Z,.0155,'steel',6,.001)
            for q in (-1,1):
                o=c+s*q*.035*X
                p.rod(o+.0105*Z,o+.0125*Z,.0107,'steel',18,.00041)
                p.rod(o+.012*Z,o+.021*Z,.0089,'iron',6,.0011)
                p.rod(o+.02*Z,o+.022*Z,.0052,'steel',12,.0004)
            p.rect(c,Z,[(.052,.047,.053,.012),(.056,.052,.058,.011),(.063,.052,.058,.011),(.071,.046,.049,.01),(.106,.041,.042,.006),(.116,.034,.037,.005)],'case',5)
            p.rod(c+X*s*.016+Z*.083,c+X*s*.028+Z*.083,.011,'iron',20,.001)
            screw(p,c+X*s*.028+Z*.083,s*X,.008,'steel',False)
        p.box((0,y,-.180),(.269,.044,.035),'iron',.006)
    p.finish('Levelling_feet')
    p=Parts()
    for x,y,z in b.ARC_TERMINALS:
        c=V((x,y,z))
        s=1 if x>0 else -1
        slot=c+Z*.077+Y*.048
        p.rod(c,c+Z*.009,.0185,'iron',24,.001)
        p.rod(c+Z*.007,c+Z*.016,.013,'bakelite',20,.001)
        p.spin(slot,Z,[(-.015,.014),(-.013,.018),(-.008,.018),(-.005,.015),(.005,.014),(.008,.019),(.013,.019),(.016,.015),(.027,.014),(.031,.02),(.036,.02),(.055,.015)],'bakelite',24)
        p.rod(slot-Z*.022,slot-Z*.013,.014,'brass',6,.001)
        p.rod(slot+Z*.034,slot+Z*.042,.022,'iron',6,.001)
        p.rod(slot-Z*.027,slot-Z*.022,.011,'copper',20,.00063)
        # Short cloth tails turn outboard to leave room for the terminal stud.
        rings=[]
        for j in range(22):
            f=j/21
            o=c+Z*(.006+.046*f)+Y*(.048*f*f*(3-2*f))+X*(.016*s*sin(pi*f)**2)
            d=(Z*.046+Y*.288*f*(1-f)+X*.016*pi*s*sin(2*pi*f)).normalized()
            u,v,_=frame(d)
            r=.0084+.00057*sin(TAU*f*6)
            rings.append([o+r*(u*sin(k*TAU/16)+v*cos(k*TAU/16)) for k in reversed(range(16))])
        p.loft(rings,'black' if i else 'sleeve')
        # Tail-end binding, browned on the older trim
        for k in (12,14,16,18):
            a=V((0,0,0))
            for v0 in rings[k]: a+=v0/16
            b1=V((0,0,0))
            for v0 in rings[k+1]: b1+=v0/16
            p.rod(a,b1,.00905,'carbon' if i else 'oxide',16,.00021)
        if not i:
            # Some asbestos braid has escaped the old brown cord binding.
            for f in range(7):
                pts=[]
                for j in range(12,20):
                    a=rings[j][(5+f)%16]
                    pts.append(a+X*s*(.0004+.0012*sin(j*2.1+f)))
                for a0,a1 in zip(pts,pts[1:]):
                    p.rod(a0,a1,.00035,'twine' if f%2 else 'burnt',5)
    p.finish('DC_terminals')

def direction(a):
    return V((cos(a),0,sin(a)))

def surf(y,a,r=R):
    return V((0,y,C))+direction(a)*r

def screw(p,base,n,size=.005,m=None,seat=True):
    n=V(n).normalized()
    u,w,n=frame(n)
    o=V(base)
    r=size
    material=m or rng.choices(['steel','nickel','iron','brass'],[5,2,5,1])[0]
    if seat:
        p.spin(o,n,[(-.001,1.43*r),(.00045,1.42*r),(.00084,1.33*r)],'iron',16)
        o+=n*.00069
    p.spin(o,n,[(-.001,r),(.28*r,r),(.40*r,.88*r),(.51*r,.61*r)],material,16)
    a=rng.uniform(-pi,pi)
    x=(u*cos(a)+w*sin(a))*r; y=(w*cos(a)-u*sin(a))*(r*.11)
    q=o+n*(r*.516)
    for side in [-1,1]:
        pts=[q,q+side*x*.57,o+n*(r*.41)+side*x*.88]
        p.loft([[v-y,v+y] for v in pts],'black',False,False)

def press_marks(door,i):
    """Small dish around the pull, oil-canning between the folded edges."""
    for v in door.data.vertices:
        x,y,z=v.co
        u=(y-A)/(B-A)
        t=math.atan2(z-C,x)
        if t<-.46:continue
        margin=min(1,max(0,(t+.46)*9),max(0,(.78-t)*8),max(0,(u-.034)*18),max(0,(.97-u)*18))
        clear=min(1,max(0,(abs(y-EY)-.095)*49),1.)
        if abs(z-EZ)>.065: clear=max(clear,min((abs(z-EZ)-.065)*55,1.))
        clear*=min(1,max(0.,(y+.904)*70))
        waves=.00037*sin(33*u+2*t+1.9*i)+.00028*cos(24*u+6.8*t+.9*i)
        # A single gentle dent has a sharper reflection at its shoulder.
        pos=y+.504+.024*i-.23*z
        dent=.00118*exp(-((pos/.033)**2+((z-.101)/.022)**2))
        depression=.00032*exp(-((y+.49)/.082)**2-((z-.013)/.045)**2)
        v.co+=direction(t)*margin*clear*(waves-dent-depression)
    door.data.update()

def edge_fasteners(i):
    """Piano hinge pins and two small keeper clips at the lower lip."""
    p=Parts()
    rr=random.Random(SEED+83+i)
    for y in (A+.008,A+.194,B-.008):
        c=V((.157,y,.187))
        for d in (-1,1):
            ring(p,c+d*.019*Y,d*Y,.01076,.00246,.00134,
                 'brass' if (d<0 and y==A+.194) else 'steel',22)
            ring(p,c+d*.021*Y,d*Y,.00784,.00174,.00142,'grease',20)
        # Staked transverse oil hole and the darker ring around it.
        q=c+X*.0112
        p.rod(q-.0004*X,q+.0006*X,.00324,'gunmetal',18,.00028)
        p.rod(q+.0006*X,q+.00077*X,.00176,'black',16)
        for k in range(8):
            a=rr.uniform(-.32,.64)
            q=c+direction(a)*.01146+Y*rr.uniform(-.017,.015)
            t=direction(a+pi/2)
            p.face([q-.0005*t,q+Y*.0022,q+.0006*t,q-.00171*Y],rr.choice(['oxide','nickel','steel']))
    for j,y in enumerate((-.931,-.615)):
        a=-.798
        n=direction(a)
        t=direction(a+pi/2)
        c=surf(y,a)
        # Metal tongue with rounded fold, set over a bed of old gasket.
        p.box(c+.00077*n-.0007*t,(.019,.041,.0044),'iron',.0021,n)
        p.box(c+.0035*n-.007*t,(.016,.026,.0031),'steel',.00148,n)
        q=c+n*.0081+t*.0082
        p.rod(q-Y*.011,q+Y*.011,.0042,'iron',16,.00072)
        p.rod(q-Y*.012,q+Y*.012,.0028,'nickel',14,.00054)
        screw(p,c+n*.0031+t*.0145,n,.00312,'brass' if j else 'steel',False)
        p.rod(q-n*.002,q-n*.0002-t*.026,.00365,'steel',16,.00045)
        q2=q-t*.023-n*.0023
        p.rod(q2-.003*n,q2+.008*n,.00293,'steel',14,.0004)
        p.rod(q2+.001*n,q2+.005*n,.0052,'brass' if j else 'iron',6,.00047)
        # Folding ears of the front wingnut. The mate has been replaced
        # with a plain nut and a locking washer.
        if j:
            for sign in [-1,1]:
                q0=q2+.004*n
                q1=q0+sign*(Y*.0104+t*.0037)+n*.0022
                p.rod(q0,q1,.00216,'steel',12,.00042)
                p.rod(q1-t*.0013,q1+t*.0013,.0035,'steel',14,.0008)
    for y0,span in ((-.668,.035),(-.937,.022),(-.469,.059)):
        for j in range(3):
            pts=[]
            for k in range(15):
                f=k/14
                a=-.801+.0048*sin(18*f+TAU*j/3)
                pts.append(surf(y0+span*f,a,R-.0019+.0049*sin(pi*f)**.81))
            for q0,q1 in zip(pts,pts[1:]):
                p.rod(q0,q1,.00104,('oxide','felting','twine')[j],6)
    p.finish('Hinge_eyelets_and_retaining_clips')

def arc_crumbs():
    # The short broken ends left behind after the tray was tipped out.
    # Resting on the machined deck, kept beside the hot rear terminal.
    p=Parts()
    rr=random.Random(1172)
    for x,y,d,l,rad in ((.143,-.829,.13,.062,.004),(.154,-.752,.608,.043,.0035)):
        u=V((sin(d),cos(d),0))
        q=V((x,y,b.TABLE_Z+rad-.00016))
        p.spin(q,u,[(0,rad*.58),(.001,rad*.83),(.007,rad*.91),
                     (.012,rad*.98),(l,rad*.96)],'black',17)
        p.spin(q,u,[(.008,rad*.9),(.011,rad),(.018,rad),(l-.002,rad),(l-.001,rad*.91)],
                     ['gunmetal','oxide','copper','oxide'],20,False)
        p.rod(q-.00018*u,q+.00015*u,rad*.52,'vellum',12)
        for j in range(6):
            a=rr.uniform(-.4,2.7)
            c=q+.0018*u+rad*.74*direction(a)
            p.rod(c,c+u*rr.uniform(.00091,.0043),.00037,rr.choice(['iron','faded','oxide']),7)
    for centre,width,count in [((.153,-.82),.021,93),((.173,-.704),.035,55),
                               ((.121,-.622),.023,38),((.152,-.433),.013,24)]:
        for k in range(count):
            x=centre[0]+rr.gauss(0,width*.44)
            y=centre[1]+rr.gauss(0,width)
            if x>.207 or not -.888<y<-.41:continue
            c=V((x,y,b.TABLE_Z-.000088))
            r=rr.uniform(.00038,.00193)
            p.spin(c,Z,[(0,r),(.21*r,.9*r),(.6*r,.29*r)],
                 rr.choice(['black','iron','carbon','black','oxide','faded','litharge']),rr.randint(4,7),True,rr.random()*6)
    p.finish('Spent_carbon_and_scales')

def amp_scribble():
    # A half erased chinagraph record of the working current by the catch.
    p=Parts()
    def write(u,v): return surf(-.592+u+.26*v,-.178+(v+.145*u)/R,R+.00084)
    for ln in [[(-3,11),(-8,10),(-15,4),(-16,-2),(-14,-5),(-10,-6),(-6,-3),
                (-6,0),(-9,2),(-14,1)],[(3,11),(-1,2),(-1,0),(9,0)],
                [(6,8),(5,-7)],[(-22,-13),(-7,-11),(14,-12)]]:
        stroke(p,write,[(u*.001,v*.001) for u,v in ln],.00134,'faded',.11)
    p.finish('Current_in_grease_pencil')

def door(i):
    p=Parts()
    l=A+.0034
    h=B-.0032
    lo=-.792
    hi=.812
    v=-.612
    seg=(h-l)/VENTS
    dr=.016/R
    for j in range(VENTS):
        y=l+seg*(j+.5)
        a=y-.5*seg
        for q in range(6):
            y1=a+q*seg/6
            y2=y1+seg/6
            p.skin(y1,y2,v+dr,hi,R,'door',52)
            p.skin(y1,y2,lo,v-dr,R,'door',6)
        # Wrap a rectangular cell into the curved door. The drawn lip turns inward.
        square=[]
        for k in range(24):
            u=1-2*(k%6)/6
            dx,dy=[(1,-u),(u,1),(-1,u),(-u,-1)][k//6]
            square.append(surf(y+seg*.5*dx,v+dy*dr))
        rings=[square]
        for radius,off in [(.0116,0),(.0091,.00065),(.0083,.00055),(.0076,-.0003),(.0074,-.0032)]:
            rings.append([surf(y+cos(t)*radius,v+sin(t)*radius/R,R+off) for t in (-pi/4+TAU*k/24 for k in range(24))])
        p.loft(rings,['door','door','door','iron','black'],False)
        # The backing baffle cuts off all but a fingernail of the light from within.
        if not i and 1<=j<=13:
            r=.00732
            a=.25+cos(.56*j)*.55
            s=Y*cos(a)+direction(v+pi/2)*sin(a)
            t=-Y*sin(a)+direction(v+pi/2)*cos(a)
            c=surf(y,v,R-.00358)
            start=.13+.28*abs(j-7)/6
            end=2.6-.85*abs(j-7)/6
            arc=[]
            for k in range(13):
                f0=start+(end-start)*k/12
                f1=k/12
                d=s*cos(f0)+t*sin(f0)
                width=.00016+(.0013+.0028*exp(-((j-6.3)/2.24)**2))*sin(pi*f1)
                arc.append([c+d*(r-width),c+d*r])
            p.loft(arc,'slit' if j in (4,5,7) else 'warm',False,False)
    # Return on the ends and rolled lower lip
    for a,sgn in [(l,1),(h,-1)]:
        rings=[]
        for off,r in [(-.00054,R-.003),(-.00055,R-.00062),(0,R)]:
            ts=[lo+(v-dr-lo)*k/6 for k in range(6)]+[v-dr+dr*k/3 for k in range(6)]+[v+dr+(hi-v-dr)*k/52 for k in range(53)]
            rings.append([surf(a+off*sgn,t,r) for t in (ts if sgn==-1 else reversed(ts))])
        p.loft(rings,'door',False,False)
    for a,sgn in [(lo,-1),(hi,1)]:
        rings=[]
        for off,r in [(0,R-.0037),(.006,R-.0027),(.006,R-.0012),(0,R)]:
            rings.append([surf(l+seg*(j/6),a+sgn*off,r) for j in (range(6*VENTS+1) if sgn<0 else reversed(range(6*VENTS+1)))])
        p.loft(rings,'door',False,False)
    press_marks(p.finish('Lift_up_door',True),i)
    p=Parts()
    for y in (l+.011,h-.011):
        for a in DOOR_FIXINGS:
            screw(p,surf(y,a),direction(a),.0036)
    if not i:
        for y,d,az in ((l+.011,-1,(-.702,-.393,.094,.313,.738)),(h-.011,1,(-.702,-.393,-.129,.313,.555))):
            for a in az:
                n=direction(a)
                tang=direction(a+pi/2)
                c=surf(y,a)
                arc=[]
                for j in range(13):
                    t=-.87+1.8*j/12
                    v=d*Y*cos(t)+tang*sin(t)
                    arc.append([c+n*.00176+v*.00368,c+n*.00214+v*.00324])
                p.loft(arc,'glint',False,False)
    p.finish('Door_rivets')
    p=Parts()
    # Deep black labyrinth steps behind the flanges. Sharp light only escapes in stretches.
    for y in (l-.0035,h-.0002):
        p.skin(y,y+.0037,lo-.06,hi+.04,R-.00225,'black',54)
    if not i:
        for a,h0 in [(-.697,.17),(-.381,.061),(-.313,.014),(-.17,.075),(.119,.331),(.539,.078),(.666,.071)]:
            rings=[]
            for j in range(21):
                f=j/20
                t=a+f*h0
                w=(.00017+.00185*sin(pi*f)**.64)*(.74+.26*cos(t*19)+.17*sin(127*t)+.083*sin(218*t))
                rings.append([surf(h+.00016,t,R-.00073),surf(h+.00016+w,t,R-.00073)])
            p.loft(rings,'slit',False,False)
            inner=[]
            for k in range(18):
                f=k/17
                t=a+.035+h0*f*.77
                edge=.00183*(.71+.23*sin(83*t)+.14*cos(191*t))*sin(pi*f)**.41
                inner.append([surf(A+.00076,t,R-.0005),surf(A+.00088+edge,t,R-.0005)])
            p.loft(inner,'warm',False,False)
        # Light thins out where the flange comes back into contact.
        def hairline(y,w,angle,span,m,depth):
            sections=[]
            for k in range(53):
                f=k/52
                t=y+f*w
                a=angle+.0011*sin(71*t)+.00042*cos(640*t)
                # Rolled sheet, which warps at the hottest edge. A narrow
                # crescent of white inside a much fainter hot lip.
                spread=span*(.042+sin(pi*f)**.71)*(.74+.29*sin(146*t)+.172*cos(509*t)+.114*sin(1899*t))
                sections.append([surf(y+w*f,a+sgn*.5*spread,R-depth) for sgn in [1,-1]])
            p.loft(sections,m,False,False)
        for y,w in [(-.976,.047),(-.874,.008),(-.857,.046),(-.758,.019),(-.733,.005),(-.718,.044),(-.665,.003),(-.656,.012),(-.614,.009),(-.544,.049),(-.489,.005)]:
            hairline(y,w,.8265,.0101,'slit',.00068)
        for y,w in [(-.978,.032),(-.905,.084),(-.813,.004),(-.742,.028),(-.707,.052),(-.592,.024),(-.545,.064)]:
            hairline(y,w,-.8046,.0063,'warm',.00085)
        for y,w in [(-.989,.056),(-.909,.117),(-.766,.198),(-.558,.102)]:
            hairline(y,w,.8268,.015,'ion',.00151)
        for y,w in [(-.886,.059),(-.808,.012),(-.786,.004),(-.731,.012),(-.716,.023),(-.58,.013)]:
            hairline(y,w,-.8046,.0067,'slit',.00055)
    p.finish('Lap_joints')
    edge_fasteners(i)
    if not i:
        arc_crumbs()
        amp_scribble()

def leaks(i):
    p=Parts()
    for sign in (1,-1):
        a=-.806 if sign>0 else -.939
        b1=-.421
        length=b1-a
        w=length/LOUVRES
        centre=(0,(a+b1)/2,.252)
        p.rect(centre,X*sign,[(.126,length+.027,.073,.01),(.134,length+.026,.071,.009),(.136,length+.021,.067,.008),(.136,length+.012,.059,.007),(.133,length+.011,.058,.006)],
               ['iron','slats','slats','iron'],5,False)
        p.box((sign*.129,centre[1],centre[2]),(length+.012,.065,.003),'black',.001,X)
        for j in range(LOUVRES):
            y=a+(j+.5)*w
            # Drawn obround slots. Short return lips catch the tungsten streak.
            p.rect((0,y,.252),X*sign,[(.1345,w,.0575,.00012),(.1345,w*.676,.0497,.0032),
                        (.13427,w*.59,.0486,.0031),(.1336,w*.552,.0476,.00294),(.1303,w*.552,.0476,.00294)],
                        ['slats','nickel','slats','iron'],4,False)
            if not i and 1<=j<18:
                # A partly screened, oblique hot baffle. The illuminated edge
                # dies into black near the ends and breaks at the third mount.
                h=.245+.00077*(j-7)
                w0=.001+(.002+.0028*exp(-((j-8)/2.7)**2))*rng.uniform(.54,1.1)
                coords=[]
                for k in range(13):
                    f=k/12
                    z=h-.026+.052*f
                    s=y-.0043+f*.00046
                    coords.append([(sign*.13187,s,z),(sign*.13187,s+.0051+w0*(.62+.38*f),z+.00009)])
                p.loft(coords,'flue_glow',False,False)
                # A riveted, canted heat shield obscures a fraction of
                # the hot throat behind the slits. Keep shadows uneven.
                if sign==1:
                    z0=.239+.00072*(j-7)+.0018*sin(2.48*j)
                    p.face([(.13213,y-.005,z0-.012),(.13213,y+.005,z0-.012),
                            (.13213,y+.005,z0+.00051),(.13213,y-.005,z0-.00051)],'iron')
                    if j in (3,11,15):
                        p.rod((.1322,y-.001,.228),(.1323,y+.0008,.274),.00138,'black',7)
                if j in (6,9):
                    p.face([(sign*.13208,y+yy,h+zz) for yy,zz in [(-.0031,-.002),(-.0022,-.0016),(-.0019,.0062),(-.0026,.0073)]],'warm')
        if sign==1:
            for j in (5,15,21):
                y=a+w*j
                q=V((.1361,y,.2815))
                screw(p,q,X,.00234,'brass' if j==15 else 'iron',False)
            # Short horizontal break in the soot just where the grille rim
            # has been wiped with the back of a hand.
            for j in (2,3,4,6,10,11,12,20,25):
                y=a+w*j
                q=V((.1361,y,.221))
                for k in range(3):
                    u=q+Y*(sin(21*j+17*k)*.0031)+Z*(.0012*cos(17*j-.96*k))
                    p.face([u-.00054*Z,u+Y*.00251,u+.00039*Z,u-Y*.00357],
                           ('nickel','gunmetal','oxide')[k])
        for s in [-1,1]:
            screw(p,(sign*.136,centre[1]+s*(length/2+.009),.252),X*sign,.0028,'iron',False)
            p.box((sign*.132,centre[1]+s*(length*.5+.0024),.252),(.007,.057,.005),'steel',.0011,X)
    p.finish('Slotted_grille',True)
    door(i)

def lettering(name,loc,axis,body,size,mat='ivory',space=1.,slant=0.,angle=0.):
    cu=bpy.data.curves.new(prefix+name,'FONT')
    cu.body=body
    cu.size=size
    cu.align_x=cu.align_y='CENTER'
    cu.resolution_u=3
    cu.space_character=space
    cu.shear=slant
    cu.materials.append(M[mat])
    ob=bpy.data.objects.new(cu.name,cu)
    col.objects.link(ob)
    ob.parent=root
    ob.location=loc
    ob.rotation_euler=(Matrix(frame(axis)).transposed()@Matrix.Rotation(angle,3,'Z')).to_euler()
    return ob

def smoked_surface(i):
    p=Parts()
    # Very shallow wiped arcs left in the soot. Preserve a clear optical centre.
    rc=random.Random(SEED+613*i+77)
    for dy,dz,phi in ((-.043,.014,-.77),(.029,-.018,.66),(.045,.011,1.71)):
        for k in range(12):
            r=.008+k*.00064
            v=phi+rc.uniform(-.5,.5)
            span=rc.uniform(.34,1.75)
            rings=[]
            for j in range(15):
                t=v+span*j/14
                qy=dy+sin(t)*r
                qz=dz-cos(t)*r*.64
                if abs(qy)>.051 or abs(qz)>.0208:continue
                rings.append([(.2272+(.000012*k),EY+qy+sgn*sin(t)*.00015,EZ+qz-sgn*cos(t)*.00015) for sgn in [-1,1]])
            if len(rings)>1: p.loft(rings,'wipe',False,False)
    for k in range(78):
        y=rc.uniform(-.052,.052)
        z=rc.uniform(-.021,.021)
        if min(abs(y),abs(z))<.006: continue
        o=V((.2275,EY+y,EZ+z))
        r=rc.uniform(.00011,.00061)
        p.face([o-Y*r*.57,o-Z*r,o+Y*r+Z*r*.41,o+Z*r*.81],rc.choice(['oxide','black','wipe','steel']))
    for z in (-1,1):
        # A few glints in the dust at the foot of the bevel.
        for j in range(18):
            o=V((.22845,EY+rc.uniform(-.047,.047),EZ+z*rc.uniform(.0221,.0237)))
            r=rc.uniform(.00018,.00061)
            p.face([o-Y*r,o-Z*r,o+Y*r+Z*r*.49,o+Z*r*.75],rc.choice(['black','gunmetal','oxide','vellum']))
    p.finish('Wipe_tracks')

def glass_image(i):
    # Opaque surrogate for a dark smoked screen. All small details are confined
    # to the plane of the image to keep reflected light legible off-axis.
    p=Parts()
    p.box((.2235,EY,EZ),(.124,.062,.004),'pane' if i else 'smoke',.001,X)
    if not i:
        for side in (-1,1):
            def patch(coords,mat):
                x0={'carbon':.22577,'ion':.22586,'warm':.22594,'fillet':.22589,'shadow_cap':.22587}[mat]
                p.face([(x0,EY+side*y,EZ+z-.00091*(side<0)) for y,z in coords],mat)
            patch([(.058,-.0043),(.058,.0039),(.011,.0039),(.006,.0033),(.0037,.0021),(.0045,-.0013),(.0037,-.0029),(.009,-.004)],'carbon')
            # A weak red-orange gradient behind the black edge and the much
            # finer cap of copper left over the cool end.
            patch([(.052,.00396),(.028,.0044),(.011,.0041),(.006,.0033),
                  (.005,.0016),(.011,.0022),(.026,.0031),(.038,.0028)],'fillet')
            patch([(.028,-.0028),(.009,-.003),(.006,-.0022),(.0052,-.0016),
                  (.0059,-.0032),(.011,-.0042),(.033,-.0039)],'fillet')
            patch([(.025,.00064),(.044,.00116),(.058,.00084),(.058,-.00298),
                  (.028,-.00272),(.008,-.0019),(.009,-.0007)],'shadow_cap')
            patch([(.0077,.0027),(.009,.0019),(.0075,.00043),(.0064,.00069),(.0068,.0023)],'ion')
            patch([(.009,.00342),(.006,.00381),(.0037,.003),(.0036,-.002),(.0053,-.0038),(.007,-.0036),(.0054,-.0014),(.005,.0011)],'warm')
        # Reflect a faint high light across one of the smoked corners.
        for y0,z0,w0,h0 in [(-.049,.016,.018,.0028),(-.039,.013,.014,.0008),
                             (.035,-.018,.013,.0018)]:
            p.face([(.22678,EY+y0+u,EZ+z0+v) for u,v in
                  [(0,0),(w0,-.003),(w0*.84,-.003+h0),(.001,h0)]],'wipe')
        # Secondary, much weaker reflection off the inner face.
        p.rod((.2258,EY-.009,EZ+.008),(.2262,EY-.009,EZ+.008),.0018,'ion',12)
    p.finish('Smoke_filter')
    if not i:
        p=Parts()
        # Small irregular crater and upturned arc tongue
        ring=[(-.0044,-.0017),(-.0027,-.0029),(.0019,-.0031),(.0045,-.0027),(.0049,.0019),(.0024,.003),(.0003,.0041),(-.0018,.0056),(-.0014,.0034),(-.0034,.0027),(-.0046,.0005)]
        p.face([(.2265,EY+y,EZ+z) for y,z in ring],'tip')
        # The tongue above the white channel folds in the draught.
        p.face([(.22643,EY+y,EZ+z) for y,z in
                [(-.004,.0007),(-.0033,.004),(-.0055,.0073),(-.001,.0055),
                 (.0009,.0061),(.002,.0068),(.0022,.0033),(.0042,.0025)]],'warm')
        point=p.finish('Arc_image')
        point.data.transform(Matrix.Translation((0,-EY,-EZ)))
        for g in range(-5,b.TOTAL+8):
            dy,dz=arc_flame(g)
            q,ripple=current(g)
            point.location=(0,EY+dy,EZ+dz)
            point.scale=(1.,.96+.62*q+.61*ripple,1.02+dz*71+.083*sin(.544*g)+ripple)
            point.rotation_euler.x=.186*sin(.443*g)+.089*cos(.025*g)
            for path in ('location','rotation_euler','scale'):
                point.keyframe_insert(path,frame=g)
        b.story(point)

def bezel(i):
    p=Parts()
    pos=(0,EY,EZ)
    p.rect(pos,X,[(.203,.195,.122,.016),(.2198,.19,.119,.015),(.221,.187,.117,.013)],'iron',6,False)
    p.rect(pos,X,[(.204,.187,.116,.019),(.223,.181,.117,.016),(.243,.174,.11,.014),(.245,.17,.106,.013),
                  (.2457,.167,.103,.012),(.2457,.143,.08,.008),(.245,.141,.078,.008),(.244,.139,.076,.008),(.228,.113,.048,.005)],
           ['alloy','alloy','alloy','nickel','alloy','nickel','alloy','alloy'],7,False)
    # Thin, dark washer between the nickel moulding and the stove enamel.
    p.rect(pos,X,[(.215,.194,.121,.016),(.219,.193,.12,.015),(.2199,.19,.118,.014)],
           ['felting','bakelite'],6,False)
    p.rect(pos,X,[(.2281,.115,.05,.005),(.2286,.114,.049,.0048),(.2286,.1125,.048,.0046)],
           ['felting','oxide'],5,False)
    p.rect(pos,X,[(.2285,.1145,.0495,.005),(.228,.110,.046,.0045),(.226,.108,.045,.004),(.224,.107,.044,.004)],
           ['iron','nickel' if i else 'lip','black'],5,False)
    for s in (-1,1):
        for f in (-1,1):
            # Three flush slotted heads and one proud replacement washer.
            fix=V((.2458,EY+s*.075,EZ+f*.043))
            changed=s==1 and f==-1 and not i
            ring(p,fix,X,.00635 if changed else .00486,.00183,.00089 if changed else .00049,
                 'steel' if changed else 'iron',20)
            screw(p,fix+X*(.00064 if changed else .0002),X,.00432 if changed else .00372,
                  'brass' if changed else 'steel',False)
    p.box((.226,EY,EZ-.062),(.026,.048,.020),'alloy',.002,X)
    # The retaining leaf straddles the filter. Nut and tensioning spring
    # grip the vertical adjustment spindle below the inspection window.
    p.box((.230,EY,EZ-.080),(.027,.006,.019),'iron',.0014,X)
    p.rod((.226,EY,EZ-.087),(.226,EY,EZ-.083),.0082,'steel',6,.00063)
    p.rod((.226,EY,EZ-.096),(.226,EY,EZ-.094),.0096,'brass',22,.00041)
    for j in range(4):
        zz=EZ-.088-j*.00168
        p.spin((.226,EY,zz),Z,[(-.00065,.0044),(0,.0054),(.00058,.00435)],'nickel',16,False)
    screw(p,(.236,EY,EZ-.070),X,.0041,'iron',False)
    for s in (-1,1):
        p.rod((.2385,EY+s*.012,EZ-.048),(.249,EY+s*.012,EZ-.048),.0038,'iron',14,.0004)
    ring(p,(.2457,EY,EZ-.048),X,.0147,.0037,.0018,'iron',32)
    p.rod((.223,EY,EZ-.048),(.248,EY,EZ-.048),.013,'brass',6,.001)
    p.rod((.246,EY,EZ-.048),(.252,EY,EZ-.048),.009,'iron',20,.001)
    screw(p,(.252,EY,EZ-.048),X,.006,'nickel',False)
    p.rod((.226,EY,EZ-.084),(.226,EY,EZ-.103),.004,'brass',14,.0004)
    p.rod((.226,EY,EZ-.095),(.226,EY,EZ-.112),.009,'steel',24,.0015)
    for j in range(19):
        a=TAU*j/19
        c=V((.226+.0088*cos(a),EY+.0088*sin(a),EZ-.104))
        p.rod(c-.0068*Z,c+.0068*Z,.00058,'steel',6)
    p.rod((.226,EY,EZ-.113),(.226,EY,EZ-.110),.00846,'brass',24,.00071)
    p.finish('Recessed_sight_bezel')
    p=Parts()
    # Sifted carbon and metallic ash in the lower turn of the casting.
    rr=random.Random(981+17*i)
    for k in range(162):
        y=rr.uniform(-.054,.054)
        depth=.017*(rr.random()**3.6)
        x=.228+depth
        z=EZ-.024-depth*.875
        rad=rr.uniform(.00021,.00127)*(1-depth*28)
        if abs(y)<.033: rad*=.64
        n=V((.87,rr.uniform(-.12,.12),1)).normalized()
        p.spin((x,EY+y,z),n,[(-rad*.6,.75*rad),(rad*.03,rad),(.53*rad,.53*rad)],
               rr.choice(['iron','gunmetal','oxide','felting','desilver']),5,True,rr.random()*5)
    p.finish('Filter_sill')

def feed_indicator(i):
    p=Parts()
    c=(0,-.89,.259)
    p.rect(c,X,[(.12,.141,.086,.017),(.146,.133,.081,.013),(.15,.126,.075,.014),(.151,.117,.068,.012),(.148,.109,.059,.009),(.142,.105,.056,.008)],
           ['iron','case','steel','iron','iron'],6,False)
    p.box((.141,-.89,.259),(.113,.063,.003),'vellum' if i else 'feed',.001,X)
    for sign in (-1,1):
        y=-.89+sign*.005
        p.box((.1432,y,.259),(.00094,.039,.0005),'black',.0001,X,1)
        p.box((.143,y+sign*.02,.25),(.034,.00073,.0004),'iron',.00012,X,1)
        screw(p,(.150,-.89+sign*.055,.231),X,.0032,'steel',False)
        if not i:
            r=.0041 if sign>0 else .0034
            h=.259-.001*(sign<0)
            p.face([(.1436,y+sign*dy,h+dz) for dy,dz in [(.046,r),(.005,r),(.001,r*.78),(-.0001,.0004),(.0003,-.0026),(.009,-r),(.046,-r)]],'carbon')
    p.box((.1432,-.89,.276),(.101,.0008,.00044),'iron',.00014,X)
    lettering('Indicator_heading',(.1438,-.89,.2812),X,'CARBON FEED',.007,'black',1.24)
    lettering('Indicator_neg',(.1438,-.918,.2452),X,'NEG.',.0062,'black',1.16)
    lettering('Indicator_pos',(.1438,-.864,.2452),X,'POS.',.0062,'black',1.16)
    # Thin scale edges and dirt trapped inside the lower gasket.
    rr=random.Random(531+i)
    for j in range(46):
        y=rr.uniform(-.937,-.842)
        z=.2324+rr.uniform(.0001,.0021)
        h=rr.uniform(.0003,.00104)
        p.face([(.14391,y+u*h,z+v*h) for u,v in [(-.8,0),(0,.79),(1.49,0),(.39,-.82)]],
               rr.choice(['filter_dust','oxide','black','iron']))
    for sign in (-1,1):
        ring(p,(.1497,-.89+sign*.055,.231),X,.00463,.00133,.00057,'iron',16)
        for j in range(4):
            y=-.89+sign*(.010+.006*j)
            p.box((.14336,y,.249),(.0005,.0021,.0002),'iron',.00007,X,1)
    p.finish('Feed_witness')

def latch(i):
    p=Parts()
    for y in (-.534,-.441):
        p.spin((0,y,.014),X,[(.218,.015),(.222,.016),(.224,.014),(.225,.01),(.227,.007),(.241,.006),(.247,.008)],'steel',24)
        screw(p,(.251,y,.014),X,.006,'nickel',False)
    p.spin((.245,0,.014),Y,[(-.544,.004),(-.541,.009),(-.531,.01),(-.524,.008),(-.448,.008),(-.437,.01),(-.434,.008),(-.431,.004)],'bakelite',28)
    for y in (-.528,-.449):
        p.rod((.245,y-.002,.014),(.245,y+.002,.014),.0103,'nickel',22,.0006)
    # The catch sits on the front rolled flange
    p.box((.217,B-.012,.004),(.049,.025,.015),'iron',.002,X)
    p.rod((.219,B+.008,.004),(.242,B+.008,.004),.011,'steel',24,.001)
    p.rod((.235,B+.008,.004),(.235,B-.036,.011),.0057,'nickel',16,.0007)
    p.rod((.233,B-.031,.011),(.235,B-.041,.013),.009,'bakelite',24,.001)
    screw(p,(.242,B+.008,.004),X,.0057,'steel',False)
    # Bakelite chipped between the end rings where a key has caught.
    for y in (-.528,-.449):
        for d in (-1,1):
            q=V((.245,y+d*.003,.014))
            ring(p,q,d*Y,.0092,.00152,.00146,'grease',26)
        ring(p,(.22,y-.006 if y<-.5 else y+.008,.014),X,.017,.0037,.0026,'gunmetal',28)
    rr=random.Random(SEED+47+i)
    for j in range(36):
        a=rr.uniform(-1.23,1.12)
        y=rr.uniform(-.521,-.495) if j<25 else rr.uniform(-.47,-.455)
        q=V((.245,y,.014))+direction(a)*.00806
        u=direction(a+pi/2)
        d=rr.uniform(.00041,.00114)
        p.face([q-u*d,q+Y*d*1.6-.41*u*d,q+u*d*.7,q-Y*d*2.1],
                rr.choice(['rubbed','rubbed','oxide','horn','grease']))
    p.finish('Handles')

def optics(i):
    glass_image(i)
    smoked_surface(i)
    bezel(i)
    feed_indicator(i)
    latch(i)

def ring(p,c,n,r,t,h,m,steps=48):
    p.spin(c,n,[(0,r-t),(-.0005,r-.0006),(0,r),(h*.66,r),(h,r-.00061),(h,r-t+.00032),(h*.76,r-t),(0,r-t)],m,steps,False)

def meter(i):
    p=Parts()
    o=V((0,-1.023,.269))
    p.spin(o,-Y,[(-.053,.070),(-.023,.072),(-.019,.072),(-.015,.069),(.006,.067),(.014,.064),(.017,.061),(.021,.059),(.023,.059)],'case',56)
    p.spin(o,-Y,[(.022,.0605),(.026,.06),(.028,.059),(.048,.059),(.054,.058),(.057,.055),(.057,.049),(.054,.048),(.042,.048)],'bakelite',64,False)
    ring(p,o-Y*.052,-Y,.059,.002,.0021,'steel',64)
    p.rod(o-.04*Y,o-.048*Y,.0484,'gauge' if i else 'instrument',64)
    centre=o-Y*.0483-Z*.022
    for j in range(51):
        a=(j-25)*radians(1.73)
        r=X*sin(a)+Z*cos(a)
        t=X*cos(a)-Z*sin(a)
        d=.055
        m='scale' if j<40 else 'vermillion'
        l=.008 if j%5==0 else .00385
        x=.00094 if j%5==0 else .00039
        p.face([centre+r*d+t*x,centre+r*d-t*x,centre+r*(d-l)-t*x,centre+r*(d-l)+t*x],m)
        if j%10==0:
            lettering('Scale_'+str(j),centre+r*.0596-Y*.00016,-Y,str(j*2),.0081,m,angle=-a)
    lettering('A',centre+Z*.030-Y*.00017,-Y,'A',.016,'scale')
    for aa,bb,r0,wid,mt in ((-.764,.768,.0555,.0004,'scale'),(.457,.76,.047,.00156,'vermillion')):
        strip=[]
        for k in range(61):
            an=aa+(bb-aa)*k/60
            strip.append([centre-Y*.0001+(r0+f*wid)*(X*sin(an)+Z*cos(an)) for f in (-1,1)])
        p.loft(strip,mt,False,False)
    ring(p,o-.0508*Y,-Y,.0488,.00245,.00174,'iron',60)
    # Light captured in the very edge of the old convex glass.
    ring(p,o-.053*Y,-Y,.0485,.00138,.00132,'steel',64)
    for x0 in (-.033,.033):
        q=o-Y*.0483+X*x0-Z*.017
        p.rod(q,q-.0023*Y,.00362,'iron',16,.00054)
        screw(p,q-Y*.002,-Y,.00254,'steel',False)
    for k in range(4):
        a0=k*pi/2+.64
        q=o-Y*.057+.052*(X*sin(a0)+Z*cos(a0))
        screw(p,q,-Y,.0026,'steel',False)

    lettering('DC',centre+Z*.022-Y*.00017,-Y,'D. C.',.005,'black',1.18)
    lettering('Range',centre-Z*.015-Y*.00017,-Y,'0    -    100',.0045,'black')
    p.rod(centre+Y*.0001,centre-Y*.0035,.0101,'iron',40,.00086)
    p.rod(centre-Y*.0033,centre-Y*.0044,.0045,'brass',18,.0005)
    screw(p,centre-Y*.0041,-Y,.0035,'nickel',False)
    for s in (-1,1):
        screw(p,o+.038*s*X-.0245*Z-.0484*Y,-Y,.0029,'steel',False)
    p.spin(o,-Y,[(.054,.0486),(.0552,.040),(.056,.022),(.0563,.006)],'crystal',48)
    p.finish('Ammeter')
    p=Parts()
    a=(b.AMPERES[i]-50)*radians(.865)
    u=X*sin(a)+Z*cos(a)
    v=X*cos(a)-Z*sin(a)
    c=centre-Y*.0026
    p.face([c+v*.00178,c-v*.00178,c+.056*u-.00087*v,c+.056*u+.00087*v],'scale')
    needle=p.finish('Needle')
    if not i:
        needle.data.transform(Matrix.Translation(-c))
        needle.location=c
        for g in range(-3,b.TOTAL+10,6):
            needle.rotation_euler.y=.0098*sin(.105*g)+.0056*cos(.054*g)+.0033*sin(.381*g)
            needle.keyframe_insert('rotation_euler',index=1,frame=g)
        b.story(needle)

def rating_plate(i):
    p=Parts()
    c=V((0,-1.104,C))
    p.rod((0,-1.094,C),c,.126,'iron',88,.003)
    ring(p,c,-Y,.117,.007,.005,'steel',80)
    p.rod(c,c-Y*.004,.111,'black',88)
    p.rod(c-Y*.0035,c-Y*.0044,.108,'badge',88)
    ring(p,c-Y*.0041,-Y,.105,.0023,.00095,'nickel',80)
    for j in range(6):
        a=j*pi/3+pi/6
        screw(p,c-Y*.005+.1127*(cos(a)*X+sin(a)*Z),-Y,.0032,'steel',False)
    eye=c+Z*.078
    ring(p,eye-Y*.004,-Y,.018,.003,.005,'brass',40)
    p.rod(eye-Y*.004,eye-Y*.007,.0151,'pane' if i else 'ion',40)
    if not i:
        p.rod(eye-Y*.0065,eye-Y*.0074,.0031,'warm',18)
    def word(z,s,h,m='ivory',gap=1.):
        lettering('Plate',c+Z*z-Y*.00472,-Y,s,h,m,gap)
    lettering('Plate',c+Z*.043-Y*.00472,-Y,'D. C.   ARC',.028,'ivory',1.13,slant=.168)
    ring(p,eye-Y*.008,-Y,.0161,.00185,.0009,'iron',40)
    for a0 in (.35,pi+.35):
        u=X*cos(a0)+Z*sin(a0)
        q=eye-Y*.009+u*.0164
        p.rod(q,q-Y*.0005,.0011,'black',10)
    word(.018,'HIGH INTENSITY',.016,'ivory',1.16)
    lettering('Serial',c+Z*.0007-X*.023-Y*.00472,-Y,'SERIAL   No.',.0101,'ivory',1.15)
    p.box(c+.0245*X-Y*.00472+Z*.001,(.043,.013,.00072),'stamp',.00034,-Y)
    lettering('Stamped_number',c+Z*.001+X*.0245-Y*.00514,-Y,'27109' if i else '27106',.0104,'black',1.14,angle=.037 if i else -.023)
    # A dark line along the rim where the brass is going through.
    rr=random.Random(6816+i)
    for k in range(34):
        a=rr.uniform(-pi,pi)
        u=direction(a)
        v=direction(a+pi/2)
        for j in range(rr.randint(1,5)):
            q=c-Y*.00511+u*rr.uniform(.1014,.10495)+v*rr.uniform(-.0042,.0042)
            d=rr.uniform(.00042,.00182)
            p.face([q-u*d,q-.42*d*u+1.4*d*v,q+.61*d*u,q-v*d],rr.choice(['iron','black','oxide','grease']))
    word(-.027,'VOLTS   34 – 46',.013)
    word(-.043,'AMP.   45 – 80',.013)
    word(-.066,'TYPE    J',.012,'ivory',1.13)
    word(-.081,'U. S. A.',.0085,'ivory',1.2)
    for z,w in ((.031,.161),(-.013,.142),(-.055,.073)):
        p.box(c-Y*.00456+Z*z,(w,.00025,.00164),'steel',.00006)
    # Pair of fine set screws through the stamped band.
    for f in (-1,1):
        screw(p,c+X*f*.065-Z*.001-Y*.0047,-Y,.00203,'steel',False)
    p.finish('Rating_disc')

def adjustment(i):
    p=Parts()
    for j,(z,x) in enumerate(ADJUSTERS):
        o=V((x,A,z))
        # The screw travel is visible behind each packing nut. As the trim
        # changes the rear control shafts fan out very slightly in their seats.
        d=((.143,.174,.121),(.167,.135,.153))[i][j]
        rr=random.Random(1441+i*41+j)
        p.spin(o,-Y,[(0,.017),(.018,.019),(.04,.017),(.048,.015),(.051,.012)],'case',24)
        start=len(p.v)
        if not i and j==1:
            # Scoring where the long stem has run through the socket.
            p.spin(o,-Y,[(.054,.0054),(.091,.00545),(.094,.00545),(.0948,.00529),
                    (.0955,.00545),(.0989,.00545),(.0997,.0053),(.1005,.00545),(.132,.00545),
                    (.133,.00537),(.135,.00545),(.141,.00545),(.143,.00527),(d,.00545)],
                    ['steel','gunmetal','grease','steel','steel','iron','steel','steel',
                     'steel','gunmetal','steel','oxide','iron'],24,False)
        else:
            p.rod(o-.054*Y,o-d*Y,.00545,'steel',24,.00063)
        for v0 in (.086,.0888,d-.033):
            t=v0+rr.uniform(-.001,.001)
            p.rod(o-Y*t,o-Y*(t+rr.uniform(.00053,.00135)),.0056,'grease',18)
        p.spin(o,-Y,[(.061,.0086),(.0625,.0082),(.0634,.0068),(.064,.0055)],'grease',20,False)
        for k in range(7):
            t=rr.uniform(.064,min(.08,d-.032))
            a=rr.uniform(-.6,1.42)
            u=direction(a)
            p.rod(o-Y*t+u*.006,o-Y*(t+rr.uniform(.00043,.002))+u*.006,rr.uniform(.0003,.00068),'grease',6)
        # Raised thread on the fine adjuster. Oil darkens its roots.
        p.rod(o-.057*Y,o-.085*Y,.00552,'iron',28)
        strips=[]
        for k in range(STUD_TURNS*16+1):
            h=.058+.00221*k/16
            n=direction(TAU*k/16)
            strips.append([o-Y*(h+dh)+n*r for dh,r in [(-.00086,.00539),(-.00014,.00618),(.00039,.00618),(.00091,.00539)]])
        p.loft(strips,'steel',False,False)
        hub=o-Y*d
        mat=('bakelite','honey','horn')[j] if not i else 'bakelite'
        pale={'honey':'ivorine','bakelite':'rubbed','horn':'horn_fade'}[mat]
        # Clamp ferrule on the outboard end. Lock pin, stepped bearing,
        # and a trace of grease expelled by the hand feed.
        p.spin(hub,Y,[(.019,.0084),(.023,.0091),(.024,.0081),(.028,.0072),(.029,.0066)],'steel',24)
        p.rod(hub+Y*.028,hub+Y*.030,.0074,'grease',20,.00033)
        if mat=='horn':
            prof=[(-.021,.007),(-.019,.011),(-.016,.011),(-.014,.016),(-.012,.0216),(-.010,.023),(.008,.023),(.011,.022),(.013,.018),(.013,.006)]
        elif mat=='honey':
            # The replacement has straight moulded sides and a fibre washer.
            prof=[(-.024,.0063),(-.022,.009),(-.016,.012),(-.014,.014),(-.012,.02),(-.011,.0263),(-.01,.028),(.008,.028),(.011,.027),(.012,.0254),(.013,.023),(.013,.019),(.012,.016),(.012,.006)]
            p.rod(hub+Y*.028,hub+Y*.0248,.0102,'carbon',24,.0006)
            p.rod(hub-Y*.012,hub-Y*.014,.013,'brass',24,.00057)
            p.rod(hub-Y*.014,hub-Y*.0145,.0094,'iron',24)
            p.rod(hub-Y*.012+X*.019,hub-Y*.0133+X*.019,.0025,'black',16)
        else:
            prof=[(-.024,.0065),(-.021,.009),(-.018,.009),(-.014,.012),(-.012,.018),(-.011,.022),(-.009,.025),(-.006,.027),(-.003,.0278),(.003,.0278),(.007,.0265),(.011,.023),(.013,.019),(.014,.014),(.0144,.006)]
        if i and j==0:
            # A loose cap was lost from II. The flat-cut stub, extra thin
            # lock nut, and exposed retainer show through its shallow well.
            prof=[(-.022,.008),(-.019,.009),(-.013,.011),(-.011,.021),(-.008,.026),
                  (-.005,.0277),(.004,.0277),(.006,.026),(.008,.022),(.008,.017),
                  (.005,.016),(.005,.009)]
            p.rod(hub-.004*Y,hub-.009*Y,.0128,'nickel',6,.0011)
            p.rod(hub-.008*Y,hub-.016*Y,.006,'steel',18,.0006)
        p.spin(hub,-Y,prof,mat,48)
        if not (i and j==0):
            for k in range(2):
                rad=.017+.003*k
                f=(.013,.012)[k] if j!=2 else (.012,.01)[k]
                ring(p,hub-f*Y,-Y,rad,.00098,.00091,pale if k==0 else mat,40)
        p.rod(hub+Y*.025,hub+Y*.021,.0088,'brass',24,.00043)
        p.rod(hub+Y*.023+X*.006,hub+Y*.023+X*.010,.00142,'steel',10,.0004)
        if not (i and j==0):
            ring(p,hub-Y*.013,-Y,.014,.0016,.0014,mat,32)
        screw(p,hub-Y*(.016 if i and j==0 else .0145),-Y,.0049,'brass' if j==1 else 'steel',False)
        ribs={'honey':33,'horn':14,'bakelite':24}[mat]
        rad={'honey':.028,'horn':.023,'bakelite':.02775}[mat]
        l={'honey':.0094,'horn':.0081,'bakelite':.0054}[mat]
        rrib=.00164 if mat=='horn' else .00098
        for k in range(ribs):
            a=TAU*k/ribs+.23*j+.094*i
            n=X*sin(a)+Z*cos(a)
            g=hub+rad*n
            length=l*rr.uniform(.85,1.025)
            bright=rr.random()<.31 or (mat=='honey' and k in (5,6))
            if mat=='honey' and k==8:
                length*=.43
            p.rod(g-Y*length,g+Y*length,rrib,pale if bright else mat,8,.0004)
            if bright:
                for f in (1,-1):
                    q=g+f*Y*length
                    p.rod(q,q-Y*f*rr.uniform(.00078,.0036),rrib*1.04,rr.choice([pale,pale,'oxide']),8,.00046)
            if k%4==2:
                # Dried grime lodged in the flute, biased towards the stem.
                t=a+pi/ribs
                g=hub+(rad-.00005)*(X*sin(t)+Z*cos(t))
                p.rod(g+Y*.0003,g+Y*length,rr.uniform(.00027,.00067),'grease',6,.00013)
        if mat=='honey':
            # Flat on the replacement boss and a transverse steel pin.
            p.rod(hub+.017*Y+.007*X,hub+.017*Y+.014*X,.00224,'iron',16,.00043)
            for k in range(39):
                a=rr.uniform(.14,2.34)
                q=hub+(X*sin(a)+Z*cos(a))*.02785+Y*rr.uniform(.005,.009)
                p.rod(q,q+Y*.0016,rr.uniform(.00024,.00106),'ivorine' if k%4 else 'oxide',6,.00018)
        pivot=o-Y*.059
        tilt=(((-4.4,1.3),(1.6,3.4),(6.5,-2.2)),((-2.2,2.4),(2.1,-1.1),(3.6,1.9)))[i][j]
        swing=Matrix.Rotation(radians(tilt[0]),3,'X') @ Matrix.Rotation(radians(tilt[1]),3,'Z')
        for k in range(start,len(p.v)):
            p.v[k]=pivot+swing@(V(p.v[k])-pivot)
    p.finish('Hand_feed')

def dome_edge(i):
    p=Parts()
    # Separate cast boss around the rear inspection door. The crown of this
    # rim loses its coating first, just above the nameplate.
    o=V((0,Y0,C))
    p.spin(o,-Y,[(.022,.159),(.028,.154),(.036,.149),(.041,.144),(.0424,.139),(.0424,.131),(.041,.128),(.038,.125)],'case',96,False)
    p.spin(o,-Y,[(.04,.129),(.043,.1275),(.044,.126),(.044,.124),(.042,.123)],'iron',96,False)
    for j in range(55):
        t=rng.uniform(-.5,2.57)
        count=12 if 1.22<t<2.01 else rng.randint(1,5)
        r=rng.uniform(.132,.143)
        for k in range(count):
            a=t+rng.uniform(-.014,.014)
            r1=r+rng.uniform(-.0022,.0022)
            u=direction(a)
            v=direction(a+pi/2)
            c=o-.04263*Y+u*r1
            dy=rng.uniform(.00024,.00107)
            dx=rng.uniform(.00035,.0028)
            p.face([c+dy*u*.65-v*dx,c-v*dx*1.35,c-dy*u,c-dy*.67*u+v*dx*.69,c+v*dx,c+dy*u*.43+v*dx*.44,c+dy*u*.97-v*.13*dx],rng.choice(['steel','gunmetal','gunmetal','oxide']))
    # Short joint leaks at the peep door. Kept clear of the serial.
    if not i:
        for a,extent in [(1.87,.11),(.754,.16),(.66,.035),(-.589,.071),(-.398,.024)]:
            rings=[]
            for j in range(12):
                u=direction(a+extent*j/11)
                rings.append([o-.04417*Y+u*(.1255+f*.0006*(.038+sin(pi*j/11))) for f in (1,-1)])
            p.loft(rings,'warm',False,False)
    p.finish('Mirror_door_rim')

def rod_sockets(i):
    p=Parts()
    for j,(z,x) in enumerate(ADJUSTERS):
        o=V((x,A,z))
        p.spin(o,-Y,[(.023,.0207),(.039,.0207),(.044,.0186),(.049,.017),(.052,.015),(.053,.014)],'iron',32)
        p.rod(o-.051*Y,o-.058*Y,.0134,'steel',6,.0011)
        p.rod(o-.058*Y,o-.061*Y,.0104,'brass' if j==1 else 'steel',24,.00061)
        p.rod(o-.061*Y,o-.062*Y,.0083,'black',24)
        p.rod(o+X*.008-Y*.037,o+X*.023-Y*.037,.0078,'case',16,.0009)
        screw(p,o+.023*X-Y*.037,X,.0043,'steel',False)
    p.finish('Stuffing_boxes')

def rear_hardware(i):
    dome_edge(i)
    rod_sockets(i)
    p=Parts()
    # Rear door swings about a vertical pin on the non-operator side.
    p.rod((-.204,A-.02,-.089),(-.204,A-.02,.132),.0065,'steel',20,.0018)
    for z in (-.074,.111):
        p.rod((-.204,A-.02,z-.018),(-.204,A-.02,z+.018),.012,'case',24,.0016)
        p.box((-.187,A-.012,z),(.051,.056,.024),'iron',.002)
    # Escutcheon and curved bail beside the round plate
    o=V((.156,-1.084,.002))
    p.rect(o,-Y,[(-.029,.036,.064,.016),(-.005,.033,.058,.014),(-.002,.028,.054,.014)],'steel',5)
    for z in [-.019,.019]:
        screw(p,o+Z*z+Y*.002,-Y,.0041,'iron',False)
    p.rod(o+Y*.006,o-Y*.018,.0094,'steel',24,.0006)
    rings=[]
    for j in range(11):
        t=pi/2*j/10
        q=o-Y*(.017+.019*sin(t))-Z*(.019*(1-cos(t)))
        n=Z*cos(t)-Y*sin(t)
        rings.append([q+.0075*(X*cos(a*TAU/20)+n*sin(a*TAU/20)) for a in range(20)])
    p.loft(rings,'nickel',False)
    p.spin(o-Y*.036-Z*.019,-Z,[(-.001,.0075),(.012,.009),(.023,.0103),(.038,.008),(.042,.006),(.044,.003)],'steel',24)
    for z in (-.108,.142):
        o=V((-.097,-1.066,z))
        screw(p,o,-Y,.0058,'steel')
    p.finish('Back_hinge_and_pull')

def controls(i):
    meter(i)
    rating_plate(i)
    adjustment(i)
    rear_hardware(i)
    douser(i)

def douser(i):
    p=Parts()
    # Throat and lapped cone inside the flange
    p.spin((0,0,0),Y,[(Y1-.03,.133),(Y1-.006,.132),(Y1+.006,.124),(Y1+.017,.123),(Y1+.019,.119),(Y1+.025,.114),
                       (Y1+.065,.081),(Y1+.075,.074),(b.NOSE_Y-.012,.071),(b.NOSE_Y-.002,.071),(b.NOSE_Y,.069),
                       (b.NOSE_Y,.058),(b.NOSE_Y-.02,.058)],'iron',72,False)
    for y,r in [(Y1+.007,.126),(Y1+.016,.125),(Y1+.071,.083),(b.NOSE_Y-.017,.074)]:
        p.spin((0,y,0),Y,[(-.003,r-.004),(-.002,r),(.001,r),(.003,r-.004)],'case',64,False)
    for k in range(8):
        a=TAU*k/8
        screw(p,(.126*cos(a),Y1-.002,.126*sin(a)),Y,.0047,'steel')
    p.rod((.052,-.253,0),(.178,-.253,0),.009,'steel',32,.0013)
    p.rod((.072,-.253,0),(.122,-.253,0),.021,'case',36,.002)
    p.rod((.12,-.253,0),(.127,-.253,0),.017,'brass',6,.0015)
    p.rod((.155,-.253,0),(.185,-.253,0),.018,'iron',32,.002)
    screw(p,(.185,-.253,0),X,.008,'nickel')
    s=1 if not i else -1
    c=V((.171,-.253,0))
    a=V((.063,-.218,.976*s)).normalized()
    p.rod(c,c+a*.099,.0068,'nickel',24,.0014)
    p.rod(c+a*.078,c+a*.091,.0101,'brass',20,.001)
    p.spin(c,a,[(.088,.009),(.09,.013),(.095,.014),(.117,.019),(.136,.020),(.143,.019),(.149,.014),(.151,.009)],'bakelite',32)
    p.rod(c+a*.126,c+a*.128,.0206,'steel',28,.0005)
    if i:
        p.rod((0,-.259,0),(0,-.256,0),.083,'black',48)
    else:
        p.box((0,-.268,.058),(.104,.088,.0018),'black',.0005)
    p.finish('Douser_open' if not i else 'Douser_down')

def clamp(p,q,r,theta):
    n=V((cos(theta),sin(theta),0)); t=Z.cross(n)
    p.spin(q,Z,[(-.01,r-.001),(-.01,r+.001),(-.008,r+.0027),(.008,r+.0027),(.01,r+.001),(.01,r-.001)],'steel',48,False)
    g=V(q)+n*(r+.006)
    p.rod(g-.015*t,g+.015*t,.0075,'iron',14,.001)
    p.rod(g-.019*t,g+.019*t,.0049,'steel',12)
    p.rod(g-.02*t,g-.014*t,.0069,'brass',6,.0006)
    for j in range(5):
        a=theta+.31+.036*j
        d=V((cos(a),sin(a),0))
        p.rod(V(q)+d*(r+.00273)-Z*.004,V(q)+d*(r+.00273)+Z*.004,.00079,'iron',6)

def damper(p,q,theta):
    n=V((cos(theta),sin(theta),0)); t=Z.cross(n)
    p.spin(q,n,[(.041,.046),(.082,.045),(.089,.048),(.092,.047),(.094,.044)],'stove',36)
    p.rod(q+.093*n,q+.096*n,.041,'black',32)
    ring(p,q+.092*n,n,.048,.005,.006,'steel',36)
    # Small bypass flap, cracked a little more over the working machine.
    f=.35 if q.x<0 else .092
    pivot=q+n*.098+Z*.041
    d=n*cos(f)+Z*sin(f)
    c=pivot-(Z*cos(f)-n*sin(f))*.041
    p.rod(c,c+d*.0038,.044,'iron',40,.00083)
    p.rod(c+.0036*d,c+d*.005,.033,'stove',32,.00042)
    p.rod(pivot-.031*t,pivot+.031*t,.0046,'steel',16,.0008)
    p.rod(c+d*.005,c+d*.015,.007,'steel',6,.00087)
    p.rod(c+d*.012-.008*t,c+d*.012+t*.029,.0038,'steel',12,.00084)
    screw(p,c+d*.015,d,.0039,'brass',False)

def riser(i):
    x,y,z=b.STACKS[i]
    dr=b.FLUE_D*.5
    end=b.HEADER_Z-.160
    p=Parts()
    finish='galvanized_'+UNITS[i]
    p.spin((x,y,z),Z,[(-.023,.093),(.004,.093),(.009,.091),(.014,.083),(.022,.081),(.039,.081),(.042,.078)],'iron',56)
    for a in (.029,.049+.001*i,.065-.001*i):
        p.spin((x,y,z+a),Z,[(-.0075,.0795),(-.004,.0824),(.004,.0824),(.008,.078)],finish,48,False)
    # A shallow compound dent in the cold riser.
    rings=[]
    for h in sorted([z+.038,z+.09,z+.488,end]+[z+.106+j*.014 for j in range(27)]+[z+.535+j*.016 for j in range(11)]):
        row=[]
        for j in range(56):
            t=j*TAU/56
            dent=0
            if i:
                v=(h-z-.308)-.032*cos(t)
                u=(cos(t)-.608)
                dent=.0107*exp(-((v/.053)**2+(u/.378)**2))*max(-sin(t),0)
                dent+=.0041*exp(-((v/.017)**2+(u/.419)**2))*max(-sin(t),0)
            # Two pressure marks under a clamp and a shallow crease on the
            # newer length. These are formed in the sheet, including a lip.
            for da,ht,rad,dp in ([(-.22,.136,.031,.0036),(-1.12,.58,.047,.0034)] if i
                        else [(-.28,.234,.038,.0045),(-1.24,.369,.023,.0031)]):
                dt=sin(t-da)
                ds=(h-z-ht+.033*dt)/rad
                fall=(dt*.071/rad)**2+ds*ds
                dent+=max(0,cos(t-da))*(dp*exp(-fall*1.6)-.00108*exp(-fall*.58))
            r=dr-dent+.00041*sin(3*t+h*3)+.00043*cos(5*t-h*2.3)
            row.append((x+r*cos(t),y+r*sin(t),h))
        rings.append(row)
    p.loft(rings,finish)
    # seamed pipe sections and worm clamps
    angle=(-.55,-1.76)[i]
    n=V((cos(angle),sin(angle),0))
    for h1,h2,ang in ((z+.08,z+.481,angle),(z+.481,end,angle-.39)):
        n=V((cos(ang),sin(ang),0))
        p.rod(V((x,y,h1))+n*dr,V((x,y,h2))+n*dr,.00145,'stove',8)
    for k,h in enumerate([z+.084,z+.48-i*.008]):
        start=len(p.v)
        clamp(p,(x,y,h),dr,angle-rng.uniform(-.33,.31))
        if i==k:
            origin=V((x,y,h))
            tilt=Matrix.Rotation(radians(2.46 if i else -2.03),3,'X')
            for j in range(start,len(p.v)):
                p.v[j]=origin+tilt@(V(p.v[j])-origin)
    # Clinker and varnish residues escape from three of the lap joints.
    # The drifts flank the joint and thin to a few isolated flecks.
    rr=random.Random(SEED+271*i)
    for h0,a0 in ([(.476,-.83)] if i else [(.087,-.98),(.484,-.46)]):
        for k in range(150):
            a=a0+rr.gauss(0,.264)
            dh=rr.expovariate(1/.014)
            if dh>.069: continue
            l=rr.uniform(.001,.007)*(.9-dh*10)
            wid=rr.uniform(.00047,.00187)
            n=V((cos(a),sin(a),0))
            t=Z.cross(n)
            o=V((x,y,z+h0+dh))+n*(dr+.00024+.00041*sin(3*a+(z+h0)*3)+.00043*cos(5*a-(z+h0)*2.3))
            p.face([o-t*wid,o+Z*l-t*wid*.47,o+t*wid*.84,o-Z*l*.64],
                     rr.choice(['oxide','felting','iron','iron','grease']))
    # Crease in the standing lock seam, with rivets offset on one side.
    for j,h0 in enumerate((.139,.289,.424,.564,.729)):
        ang=angle+(.082 if j<=2 else -.31)
        n=V((cos(ang),sin(ang),0))
        q=V((x,y,z+h0))
        p.spin(q,n,[(dr-.001,.0043),(dr+.0013,.004),(dr+.002,.0033),(dr+.0026,.0017)],'steel' if j!=2 else 'iron',12)

    for h in [z+.503-i*.008,end-.042]:
        p.spin((x,y,h),Z,[(-.005,dr-.001),(-.004,dr+.001),(0,dr+.003),(.003,dr+.002),(.005,dr-.001)],'stove',48,False)
    damper(p,V((x,y,end-.125)),(-1.23,-.96)[i])
    # Four pressed gores with rolled beads at their seams.
    s=1-2*i
    rings=[]
    for j in range(5):
        a=pi*j/8
        o=V((x+s*.16*(1-cos(a)),y,end+.16*sin(a)))
        u=V((cos(a),0,-s*sin(a)))
        n=V((s*sin(a),0,cos(a)))
        rings.append([o+dr*(u*cos(k*TAU/48)+Y*sin(k*TAU/48)) for k in range(48)])
        p.spin(o,n,[(-.0037,dr-.0006),(-.002,dr+.0024),(.001,dr+.0028),(.0036,dr-.0006)],'steel',48,False)
    p.loft(rings,'stove')
    c=V((x+s*.158,y,b.HEADER_Z))
    p.spin(c,s*X,[(0,dr),(.037,dr),(.047,dr+.002),(.114,.1015),(.13,.103),(.138,.103),(.14,.1015)],'stove',48)
    p.finish(UNITS[i]+'_Extractor_riser')

def exhaust():
    for i in range(2):
        riser(i)
    p=Parts()
    _,y,h=b.FLUE_OUTLET
    H=b.HEADER_Z
    length=abs(b.STACKS[0][0])-.289
    p.rod((-length,y,H),(length,y,H),.1015,'stove',56)
    for s in (1,-1):
        for a in (.18,length-.031):
            p.spin((s*a,y,H),X,[(-.012,.101),(-.009,.104),(.009,.104),(.013,.101)],'steel',56,False)
    p.rod((0,y,H),(0,y,h+.001),.127,'iron',56)
    p.rod((0,y,h-.024),(0,y,h+.001),.161,'stove',56,.005)
    p.rod((0,y,h-.06),(0,y,h-.039),.131,'steel',56,.002)
    c=V((0,y,H+.021))
    p.spin(c,-Y,[(-.143,.132),(-.137,.152),(-.131,.164),(.131,.164),(.143,.16),(.155,.141),(.163,.109),(.17,.083)],'iron',64)
    ring(p,c-Y*.123,-Y,.171,.009,.013,'steel',64)
    for j in range(8):
        a=j*TAU/8
        screw(p,c-.136*Y+.166*(cos(a)*X+sin(a)*Z),-Y,.0041,'iron',False)
    p.spin(c,-Y,[(.165,.097),(.172,.086),(.182,.069),(.252,.068),(.26,.065),(.266,.055),(.268,.038)],'case',44)
    for j in range(5):
        a=.185+j*.011
        p.rod(c-a*Y,c-(a+.0036)*Y,.073,'iron',36,.00088)
    ring(p,c-Y*.265,-Y,.04,.005,.005,'steel',32)
    p.rod(c-Y*.266,c-Y*.272,.035,'black',40)
    for j in range(-3,4):
        w=sqrt(.035**2-(j*.009)**2)
        p.rod(c-Y*.273+j*.009*X-w*Z,c-Y*.273+j*.009*X+w*Z,.0014,'stove',8)
    p.box((-.058,y-.19,H+.078),(.075,.072,.064),'iron',.006)
    p.rod((-.086,y-.199,H+.086),(-.106,y-.199,H+.086),.0106,'steel',6,.0009)
    p.box((-.667,y-.189,h-.014),(.098,.091,.033),'stove',.004)
    p.rod((-.668,y-.187,h-.028),(-.668,y-.187,h-.045),.012,'iron',12,.001)
    p.finish('Common_header_and_blower')
    sim.hang('ARC_flex',(-.104,y-.199,H+.086),(-.668,y-.187,h-.04),sag=.244,radius=.004,material=M['black'],seed=SEED,collection=col)

def convection():
    """Weak change of ray direction through the sheet of hot air moving
    up the outside of the bonnet. Clear, with zero density and no shadow."""
    mat=material('Warm_air',(1.,1.,1.))
    s=Surface('Warm_air')
    nt=s.nt
    nt.nodes.remove(s.p)
    ref=s.node('BsdfRefraction',-126,142)
    ref.inputs['Roughness'].default_value=0.
    ref.inputs['Color'].default_value=(1.,1.,1.,1.)
    nt.links.new(ref.outputs[0],nt.nodes['Material Output'].inputs['Surface'])
    delta=s.node('VectorMath',-1485,-235)
    delta.operation='SUBTRACT'
    s.feed(s.xyz,delta.inputs[0])
    delta.inputs[1].default_value=(.142,-.646,.466)
    radius=s.node('VectorMath',-1240,-221)
    radius.operation='LENGTH'
    s.feed(delta.outputs[0],radius.inputs[0])
    attenuation=s.math('SUBTRACT',1.,s.math('MULTIPLY',radius.outputs[1],7.62,-994,-268),-750,-263,True)
    strength=s.math('MULTIPLY',attenuation,.0036,-522,-272)
    s.feed(s.math('ADD',strength,1.000001,-308,-283),ref.inputs['IOR'])
    mp=s.node('Mapping',-1413,342)
    s.feed(s.xyz,mp.inputs[0])
    mp.inputs[3].default_value=(1.,1.76,.76)
    drift=mp.inputs[1]
    for g in range(-8,b.TOTAL+16,4):
        drift.default_value=(g*.00083,.021*sin(g*.056)+.031*sin(g*.144),g*-.00447)
        drift.keyframe_insert('default_value',frame=g)
    b.story(drift)
    mat.node_tree.animation_data.action.name='ARC_Updraft'
    cloud=s.node('TexNoise',-1118,431)
    s.feed(mp.outputs[0],cloud.inputs[0])
    cloud.inputs['Scale'].default_value=21.
    cloud.inputs['Detail'].default_value=1.56
    norm=s.node('Bump',-497,502)
    norm.inputs['Distance'].default_value=.019
    norm.inputs['Strength'].default_value=.68
    s.feed(cloud.outputs['Fac'],norm.inputs['Height'])
    s.feed(norm.outputs[0],ref.inputs['Normal'])
    p=Parts()
    p.face([(.142,y,z) for y,z in [(-.788,.332),(-.505,.332),(-.505,.603),(-.788,.603)]],'Warm_air')
    air=p.finish('Convection')
    air.visible_shadow=False
    air.visible_diffuse=False
    air.visible_glossy=False
    air.visible_transmission=False
    air.visible_volume_scatter=False

def spill():
    # The side hinge skims the shell. Back spill picks out the stem collars.
    for name,pos,aim,size,width,energy,color in [
        ('Side',(.248,-.746,.186),(.31,-.704,-.085),.34,.072,SIDE_WATTS,(.86,.91,1)),
        ('Back',(.141,-1.129,.198),(.201,-1.152,-.168),.149,.04,BACK_WATTS,(1,.75,.49))]:
        name='ARC_LAMP_I_'+name
        data=bpy.data.lights.new(name,'AREA')
        data.color=color
        data.shape='RECTANGLE'
        data.size=size; data.size_y=width
        data.cycles.max_bounces=1
        ob=bpy.data.objects.new(name,data)
        col.objects.link(ob); ob.parent=root
        ob.location=pos
        z=(V(pos)-V(aim)).normalized()
        lateral=Y if name.endswith('Side') else X
        x=z.cross(lateral).cross(z).normalized()
        x=Matrix.Rotation(.195 if name.endswith('Side') else -.318,3,z)@x
        ob.rotation_euler=Matrix((x,z.cross(x),z)).transposed().to_euler()
        breathe(data,'energy',energy)

def build():
    global col,root,prefix,M,rng
    col=bpy.data.collections.new('ARC')
    bpy.context.scene.collection.children.link(col)
    M={}
    palette()
    finishes()
    for i,label in enumerate(UNITS):
        prefix='ARC_'+label+'_'
        rng=random.Random(SEED+i)
        root=bpy.data.objects.new(prefix+'mount',None)
        col.objects.link(root)
        root.matrix_world=b.MATS[i]
        barrel(i)
        internals(i)
        leaks(i)
        controls(i)
        optics(i)
        if not i:
            spill()
            convection()
    root=None; prefix='ARC_'
    exhaust()
