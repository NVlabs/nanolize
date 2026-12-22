"""The south branch. HAB owns everything between the lookout and the lock.
Blender 4.5. All dimensions are metres. Angle zero on a drum is the zenith,
90 west, 180 Earthward. x on local flats is across the face, y north, z out.
Batches are separate by function and pressure shell for later material passes.
"""
from math import sin, cos, radians, pi, tau
import random
import bpy
from mathutils import Vector as V
import base, shared, craft

SEED = 19524
R = base.BARREL_D / 2
H = base.BARREL_L / 2
SHOULDER = H - .465
SKIN = SHOULDER - .122
# sectors, phase, axial panel breaks as shares of SKIN
LAYOUTS = ((20, 0, (-1, -.75, -.20, .25, .78, 1)),
           (14, 0, (-1, -.72, -.48, -.16, .17, .485, .735, 1)),
           (16, 0, (-1, -.70, -.31, .01, .39, .74, 1)))
NEW_PANELS = {(0,1,3),(0,7,0),(1,6,4),(2,7,1),(2,5,2)}
PATCHES = {(0,2,3),(1,5,1)}
N_SHELLS = 3
N_SHIELDS = 98  # per barrel
N_GRIPS = 28
N_EYES = 12
N_SOCKETS = 4   # per barrel
N_TRUNKS = 3    # per neck
N_LEADS = 6     # per neck
N_WHIPS = 4
N_FEEDS = 3
N_CASES = 2
FOCAL_LENGTH = .789
COVERED = {(0,1),(0,2),(1,1),(2,2)}
FADED_GRIP = 21
RUMPLED = {(0,0),(0,2),(1,1)}
NEW_PICKUPS = (1,2)
DARK_HEADS={(0,0,3),(0,8,1),(2,5,4)}
LOCK_D = 2.39
LOCK_ANGLE = 172   # radial on southern shell, west of nadir
LOCK_LENGTH = 1.07
LOCK_Y = -1.43
EYE_IDS=(0,2,6,8,9,13,16,18,20,23,25,27)
GRIP_FACES=(7,5,6)
PEDESTAL_EXT = .143

X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
WORLD = (X,Y,Z)
P = "HAB_"

def radial(a):
    return V((cos(a),0,sin(a))), Y, V((-sin(a),0,cos(a)))

def perp(axis):
    n = V(axis).normalized()
    t = (Y if abs(n.y)<.96 else Z).cross(n).normalized()
    return t, n.cross(t), n

class Batch:
    """Static subassembly, retaining material slots and separate smooth faces."""
    def __init__(self, name):
        self.name=P+name
        self.v=[]; self.f=[]; self.m=[]; self.s=[]
        self.slots={}

    def face(self, k, indices, smooth=False):
        self.f.append(indices)
        self.m.append(self.slots.setdefault(k,len(self.slots)))
        self.s.append(smooth)

    def join(self, k, n, a, b, smooth=False):
        for i in range(n):
            j=(i+1)%n
            self.face(k,(a+i,a+j,b+j,b+i),smooth)

    def part(self, k, bottom, top):
        i=len(self.v); n=len(bottom)
        self.v.extend(bottom); self.v.extend(top)
        self.join(k,n,i,i+n)
        self.face(k,tuple(range(i+n-1,i-1,-1)))
        self.face(k,tuple(range(i+n,i+2*n)))

    def box(self, k, p, size, axes=WORLD, cut=0., lip=0.):
        u,v,w=axes
        x,y,z=(a*.5 for a in size)
        p=V(p)
        def band(a,b,c):
            if cut:
                d=min(a*.9,b*.9,cut)
                points=[(-a+d,-b),(a-d,-b),(a,-b+d),(a,b-d),
                        (a-d,b),(-a+d,b),(-a,b-d),(-a,-b+d)]
            else:
                points=[(-a,-b),(a,-b),(a,b),(-a,b)]
            return [p+u*i+v*j+w*c for i,j in points]
        if not lip: return self.part(k,band(x,y,-z),band(x,y,z))
        # Folded or milled outside edge on the visible face.
        h=min(lip,x*.6,y*.6,z*1.6)
        i=len(self.v); n=8 if cut else 4
        self.v.extend(band(x,y,-z)); self.v.extend(band(x,y,z-h))
        self.v.extend(band(x-h,y-h,z))
        self.face(k,tuple(range(i+n-1,i-1,-1)))
        self.join(k,n,i,i+n); self.join(k,n,i+n,i+2*n)
        self.face(k,tuple(range(i+2*n,i+3*n)))

    def turn(self, k, p, axis, profile, n=32, ring=False, smooth=True, phase=0.):
        """Lathe an ascending (height,radius) section. A ring returns down the bore."""
        p=V(p)
        u,v,w=perp(axis)
        spokes=[u*cos(phase+i*tau/n)+v*sin(phase+i*tau/n) for i in range(n)]
        start=len(self.v)
        for j,(z,r) in enumerate(profile):
            c=p+w*z
            i=len(self.v)
            self.v.extend(c+t*r for t in spokes)
            if j: self.join(k,n,i-n,i,smooth and abs(z-profile[j-1][0])>.0002)
        if ring: self.join(k,n,i,start,False)
        else:
            self.face(k,tuple(range(start+n-1,start-1,-1)))
            self.face(k,tuple(range(i,i+n)))

    def rod(self,k,a,b,r,n=12):
        d=V(b)-V(a)
        self.turn(k,a,d,((0,r),(d.length,r)),n,smooth=n>=10)

    def disc(self,k,c,w,r,h,n=24):
        self.turn(k,c,w,((-h*.5,r),(h*.5,r)),n,smooth=n>=10)

    def washer(self,k,c,w,r,bore,h,n=32):
        z=h*.5
        self.turn(k,c,w,((-z,r),(z,r),(z,bore),(-z,bore)),n,True)

    def pipe(self,k,pts,r,n=8):
        pts=[V(p) for p in pts]
        last=None
        for j,p in enumerate(pts):
            d=(pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)]).normalized()
            if not j: a,b,d=perp(d)
            else:
                b=d.cross(last).normalized()
                a=b.cross(d)
            last=a
            i=len(self.v)
            self.v.extend(p+r*(cos(tau*l/n)*a+sin(tau*l/n)*b) for l in range(n))
            if j: self.join(k,n,i-n,i,True)
            else: self.face(k,tuple(range(i+n-1,i-1,-1)))
        self.face(k,tuple(range(i,i+n)))

    def save(self):
        if not self.v: return
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for k in self.slots: me.materials.append(MAT[k])
        me.polygons.foreach_set('material_index',self.m)
        me.polygons.foreach_set('use_smooth',self.s)
        me.update()
        obj=bpy.data.objects.new(self.name,me)
        COL.objects.link(obj)
        return obj

def finishes():
    mats={k:shared.material(k,P) for k in ('ink','ivory','alloy','yellow','graphite','rubber','copper')}
    for key,color,metal,rough in [
        ('shield','#98A3AB',.61,.531), ('tin','#87949D',.63,.544),
        ('warm','#A09E97',.55,.521), ('cloud','#B1B7B4',.5,.496),
        ('fresh','#BEC7C5',.48,.425), ('patch','#828B8A',.55,.55),
        ('titanium','#647076',.74,.36),('dark','#51595C',.58,.49),
        ('foil','#B5B2A8',.77,.376),('film','#9F7F49',.79,.39),
        ('boot','#282D31',.13,.62),('umber','#AC7743',.33,.49),
        ('ceramic','#B9B9AE',.18,.54), ('sleeve','#989684',.31,.56)]:
        mat=bpy.data.materials.new(P+key)
        mat.use_nodes=True
        mat.diffuse_color=shared.linear(color)
        mat.metallic=metal; mat.roughness=rough
        p=mat.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value=mat.diffuse_color
        p.inputs['Metallic'].default_value=metal
        p.inputs['Roughness'].default_value=rough
        mats[key]=mat
    for i,k in enumerate(('shield','tin','warm','cloud','fresh','yellow','foil','ceramic','titanium','boot')):
        craft.vary(mats[k],hue=.009,value=.11,rough=.12,scale=4.,seed=i+3)
    for k in ('shield','warm','tin','cloud','fresh'):
        metal_skin(mats[k])
    foil_tooth(mats['foil'])
    for key in ('alloy','graphite','patch','sleeve','dark','umber'):
        craft.vary(mats[key],hue=.007,value=.18,rough=.135,scale=5.1,seed=83)
    return mats

def metal_skin(m):
    # Slight bow in rolled plate and variation in the diffuse protective film,
    # scaled in metres. Avoid a uniform white stripe where a facet returns sun.
    nt=m.node_tree
    n=nt.nodes.new
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    tc=n('ShaderNodeTexCoord')
    vec=n('ShaderNodeVectorMath')
    vec.operation='MULTIPLY'
    link(tc.outputs['Object'],vec.inputs[0])
    vec.inputs[1].default_value=(1.8,.55,1.8)
    noise=n('ShaderNodeTexNoise')
    link(vec.outputs[0],noise.inputs['Vector'])
    noise.inputs['Scale'].default_value=2.32
    noise.inputs['Detail'].default_value=3.
    noise.inputs['Roughness'].default_value=.53
    bump=n('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.52
    bump.inputs['Distance'].default_value=.007
    link(noise.outputs['Fac'],bump.inputs['Height'])
    link(bump.outputs['Normal'],p.inputs['Normal'])
    gloss=n('ShaderNodeMapRange')
    gloss.inputs['From Min'].default_value=.225
    gloss.inputs['From Max'].default_value=.779
    gloss.inputs['To Min'].default_value=-.143
    gloss.inputs['To Max'].default_value=.117
    link(noise.outputs['Fac'],gloss.inputs[0])
    add=n('ShaderNodeMath')
    add.operation='ADD'
    link(p.inputs['Roughness'].links[0].from_socket,add.inputs[0])
    link(gloss.outputs[0],add.inputs[1])
    link(add.outputs[0],p.inputs['Roughness'])

    # Rolled finish running fore-aft. Localized haze where the passivation
    # layer has gone dull. Restrict the contrast on the recently fitted stock.
    grain=n('ShaderNodeTexNoise')
    link(vec.outputs[0],grain.inputs['Vector'])
    grain.inputs['Scale'].default_value=12.6
    grain.inputs['Detail'].default_value=2.65
    grain.inputs['Roughness'].default_value=.54
    factor=n('ShaderNodeMixRGB')
    factor.inputs[0].default_value=.37
    link(noise.outputs[0],factor.inputs[1])
    link(grain.outputs[0],factor.inputs[2])
    ramp=n('ShaderNodeValToRGB')
    link(factor.outputs[0],ramp.inputs[0])
    lo,hi=ramp.color_ramp.elements
    lo.position=.29
    lo.color=(.58,.594,.62,1.)
    hi.position=.72
    hi.color=(1.24,1.19,1.183,1.)
    mid=ramp.color_ramp.elements.new(.435)
    mid.color=(.93,.94,.94,1.)
    mix=n('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=.23 if m.name.endswith('fresh') else .82
    link(p.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    link(ramp.outputs[0],mix.inputs[2])
    link(mix.outputs[0],p.inputs['Base Color'])

def foil_tooth(m):
    nt=m.node_tree
    n=nt.nodes.new
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    # Short sharp folds within the larger tension wrinkles in the blanket mesh.
    tex=n('ShaderNodeTexVoronoi')
    tex.feature='DISTANCE_TO_EDGE'
    tex.inputs['Scale'].default_value=22.
    link(n('ShaderNodeTexCoord').outputs['Object'],tex.inputs['Vector'])
    bump=n('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.006
    bump.inputs['Strength'].default_value=.38
    link(tex.outputs['Distance'],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])


def pressure(i,c):
    b=Batch('Shell %d   vessel and end cones'%(i+1))
    b.disc('graphite',c,Y,R-.125,2*SHOULDER,80)
    for s in (-1,1):
        w=Y*s
        # Taper, insulating layer and the short turned port landing.
        b.turn('dark',c,w,[(SHOULDER-.07,2.10),(SHOULDER+.007,2.155),
                         (H-.123,1.425),(H-.08,1.37)],64,smooth=False)
        b.disc('ink',c+w*(H-.066),w,1.356,.132,64)
        b.washer('alloy',c+w*(H-.039),w,1.388,1.302,.077,64)
        b.washer('titanium',c+w*(H-.132),w,1.463,1.305,.068,64)
        # Wide straps with a pair of folded edges
        b.disc('titanium',c+w*(SHOULDER-.065),w,R-.011,.129,80)
        for d in (.012,.116):
            b.disc('alloy',c+w*(SHOULDER-d),w,R,.019,80)
    b.save()

def panel_intervals(i,j,breaks):
    # 20*5-2, 14*7, 16*6+2
    cuts=list(breaks)
    if i==0 and j in (8,16): cuts.pop(3)
    if i==2 and j in (3,7): cuts.insert(3,-.15)
    return [(u*SKIN,v*SKIN) for u,v in zip(cuts,cuts[1:])]

# Compressed hat sections are pressed out of the same stock as each panel.
# Allow the sun to pick out a narrow side without painting a stripe.

def rib(b,k,p,q,w,width=.029,high=.010):
    tang=(q-p).normalized()
    across=w.cross(tang)
    p-=w*.002
    q-=w*.002
    r=width*.5
    b.part(k,[p+across*r,p-across*r,q-across*r,q+across*r],
             [p+across*r*.41+tang*r+w*high,p-across*r*.41+tang*r+w*high,
              q-across*r*.41-tang*r+w*high,q+across*r*.41-tang*r+w*high])

def emboss(b,key,p,ax,width,length,skin):
    i,j,l=key
    u,v,w=ax
    x=width*.5; y=length*.5
    def beam(x1,y1,x2,y2,g=.031,h=.013):
        rib(b,skin,p+u*x1+v*y1,p+u*x2+v*y2,w,g,h)
    if i==0:
        # Broad working faces and a grid of shallow ribs near the ends.
        if j in (1,7,14) or (l in (0,4) and j in (5,6,9,11,16)): return
        if l in (0,4) or j in (3,9,12,18):
            for s in (-1,1):
                beam(s*(x-.091),-y+.065,s*(x-.091),y-.065)
                beam(-x+.029,s*(y-.143),x-.029,s*(y-.143))
            if length>1.05: beam(-x+.029,.093,x-.029,.093)
        elif j in (0,5,10,13,17):
            for s in (-1,1):
                beam(s*(x-.05),-y+.115,s*(x-.05),y-.115,.022,.008)
            if l==3:
                beam(-x+.032,y-.166,x-.032,y-.166,.023,.009)
    elif i==1:
        # Swaged braces. Several plates awaiting refit still have the old flat pattern.
        if key==(1,4,1) or j in (0,1,5,11) or l in (0,6) or key in NEW_PANELS: return
        a=.753*x; d=.78*y
        for sx in (-1,1):
            for sy in (-1,1):
                beam(sx*a,sy*d,sx*.029,sy*.025,.032,.0175)
        if j in (4,6,7,8):
            for s in (-1,1):
                beam(-a,s*d,a,s*d,.033,.012)
    else:
        # Axial flutes with short transverse end returns.
        if j in (3,6,7,12) and 0<l<(6 if j in (3,7) else 5): return
        for s in (-1,1):
            beam(s*x*.671,-y+.019,s*x*.671,y-.019,.042,.017)
            if j%3==0 or l in (0,5):
                beam(-x+.105,s*y*.632,x-.105,s*y*.632,.028,.013)

def swipes(b,p,ax,seed,direction=1):
    """A short fan of broken rubs left by the shield wrench near a fastener."""
    rng=random.Random(seed)
    u,v,w=ax
    for k in range(6):
        rad=.063+rng.random()*.049
        tilt=rng.uniform(-.53,.42)
        points=[]
        span=rng.uniform(.247,1.087)
        m=rng.choice(('patch','alloy','warm','titanium'))
        for t in range(6):
            eta=t/5
            theta=tilt+(eta-.5)*span
            half=(.002+rng.random()*.005)*sin(pi*eta)+.00051
            r=rad+rng.uniform(-.001,.001)
            d=(u*cos(theta)+v*sin(theta))*direction
            q=p+w*(.00057+k*.00009)
            points.extend((q+d*(r-half),q+d*(r+half)))
        idx=len(b.v)
        b.v.extend(points)
        for l in range(idx,idx+10,2):
            if rng.random()<.91: b.face(m,(l,l+1,l+3,l+2))

def seam_plates(b,key,p,ax,x,y):
    """The keyways in end plates are accessible from the waist. On two
    disturbed covers old wrench strokes sweep past a replacement doubler."""
    i,j,l=key
    u,v,w=ax
    # Concentrate release cams around utility connections and the cargo pad
    if key in ((0,8,0),(0,8,3),(0,10,4),(0,2,4),(0,4,2),
               (1,6,0),(1,5,6),(1,3,0),(2,7,5),(2,5,1)):
        sign=1 if l in (0,1,3) else -1
        t=p-u*(x-.148)+v*(sign*(y-.128))
        b.box('titanium',t,(.198,.141,.009),ax,.023,.003)
        b.disc('ink',t+w*.009,w,.048,.017,16)
        b.disc('warm',t+w*.018,w,.031,.019,8)
        b.box('graphite',t+w*.028,(.014,.041,.004),ax)
        b.box('umber',t+u*.045+w*.019,(.073,.008,.008),ax)
        for e in (-1,1):
            b.disc('alloy',t+u*e*.076+w*.005,w,.011,.007,6)
        swipes(b,t+v*.004,ax,SEED+100*i+10*j+l)
    if key in PATCHES:
        q=p+u*(x-.106)+v*(y-.071)
        swipes(b,q+w*.0077,ax,SEED+103*j,-1)
        # Exposed end of the doubler and trimmed remnants of the old seal
        for t,h in ((.026,.048),(.103,.037),(.154,.021)):
            b.box('dark',p+u*(x-t-.032)+v*(y-.162)+w*.004,(h,.017,.006),ax,.004)
    if key in DARK_HEADS:
        for s in (-1,1):
            swipes(b,p-u*s*(x-.046)-v*(y-.128),ax,SEED+19*i+17*j+s,s)
    if key in NEW_PANELS:
        # Inspection paint survives on the new fasteners only.
        for side in (-1,1):
            q=p-u*(x-.047)+v*side*(y-.061)
            b.box('umber',q+u*.02+w*.007,(.052,.011,.005),ax)

def retainers(b,key,p,ax,width,length):
    i,j,l=key
    u,v,w=ax
    x=width*.5; y=length*.5
    # Cup washers on the close barrel, larger rosettes on shell two.
    size=(.025,.036,.027)[i]
    detail=(i==0 or 3<=j<=9)
    dark=key in DARK_HEADS
    for s in (-1,1):
        for t in (-1,1):
            q=p+u*(x-.047)*s+v*(y-.061)*t
            if key in PATCHES and s>0 and t>0: q+=w*.007
            if detail:
                if dark: b.disc('patch',q,w,.041,.007,10)
                if i==1 or dark:
                    b.disc('dark' if dark else 'warm',q+w*.005,w,size,.012,10)
                    b.disc('ink',q+w*.012,w,size*.55,.007,6)
                    b.disc('titanium',q+w*.018,w,size*.32,.009,6)
                else:
                    b.disc('patch' if key in NEW_PANELS else 'titanium',q+w*.001,w,size,.006,8)
                    b.disc('dark' if i==0 else 'warm',q+w*.005,w,size*.53,.009,6)
            else:
                b.disc('patch',q+w*.002,w,.022,.008,6)
    # Black inspection key near the release end of selected shields.
    if (j*11+l+i)%5 in (0,1) and key not in PATCHES:
        q=p-u*(x-.095)+v*(y-.187)
        b.box('patch',q,(.062,.175,.006),ax,.011)
        b.box('graphite' if key not in NEW_PANELS else 'umber',q+w*.003,(.036,.136,.003),ax)
    if key in PATCHES:
        for x1,y1 in ((.177,.053),(.055,.116),(.171,.121)):
            q=p+u*(x-x1)+v*(y-y1)+w*.009
            b.disc('alloy',q,w,.014,.008,6)
    if key in DARK_HEADS:
        # The sealant has baked dark beyond three batches of disturbed screws.
        for t in (-1,1):
            for idx in range(3):
                q=p+u*(x-.05)*t+v*(.126+idx*.062-y)
                b.disc('dark',q+w*.004,w,.018,.01,8)
                b.disc('ink',q+w*.011,w,.008,.005,6)

def shields(i,c):
    n,phase,breaks=LAYOUTS[i]
    b=Batch('Shell %d   Whipple shields'%(i+1))
    fast=Batch('Shell %d   shield retainers'%(i+1))
    ribs=Batch('Shell %d   pressed reinforcement'%(i+1))
    rng=random.Random(SEED+i)
    assert sum(len(panel_intervals(i,j,breaks)) for j in range(n))==N_SHIELDS
    width=2*R*sin(pi/n)-.015
    ap=R*cos(pi/n)
    for j in range(n):
        a=tau*j/n+phase
        axes=radial(a); u,v,w=axes
        for l,(y0,y1) in enumerate(panel_intervals(i,j,breaks)):
            length=y1-y0-rng.uniform(.012,.021)
            p=c+Y*((y0+y1)*.5)+w*(ap-rng.uniform(.0005,.004))
            key=(i,j,l)
            skin=rng.choice((('cloud','shield','shield','warm'),('tin','shield','tin','warm'),
                             ('shield','warm','warm','cloud'))[i])
            if key in NEW_PANELS: skin='fresh'
            b.box(skin,p-w*.028,(width,length,.056),axes,.025,.009)
            emboss(ribs,key,p,axes,width,length,skin)
            retainers(fast,key,p,axes,width,length)
            seam_plates(fast,key,p,axes,width/2,length/2)
            if key in PATCHES:
                b.box('patch',p+u*(width*.5-.121)+v*(length*.5-.09)+w*.003,(.225,.158,.009),axes,.032,.004)
    b.save()["shield_count"]=N_SHIELDS
    fast.save()
    ribs.save()

def necks():
    b=Batch('Intermodule collars')
    for a,c in zip(base.BARRELS,base.BARRELS[1:]):
        m=(V(a)+V(c))*.5
        gap=abs(c[1]-a[1])-2*H
        b.disc('boot',m,Y,1.20,gap+.008,72)
        for s in (-1,1):
            b.disc('graphite',m+s*Y*(gap*.5-.049),Y,1.324,.098,72)
            b.disc('copper',m+s*Y*(gap*.5-.105),Y,1.286,.018,72)
    b.save()

def rack():
    """Recess all equipment behind LIFE's west mounting plane. Integral Z bars
    close the growing stand-off at the top and bottom of the flat plate."""
    p=V(base.FREIGHT_BASE)
    a,h=base.PAD_SIZE
    b=Batch('West   cargo hardback')
    front=(-Y,Z,-X)
    b.box('graphite',p+X*.066,(a,h,.128),front,.109,.007)
    for e in (-1,1):
        q=p+Z*(h*.416*e)
        b.box('titanium',q+X*.177,(a-.15,.197,.236),front,.031,.006)
        b.box('dark',q+X*.126,(a-.088,.109,.187),front,.019,.008)
        b.box('alloy',q+X*.026,(a-.128,.102,.052),front,.018,.005)
        for s in (-1,1):
            q=p+Y*(a*.44*s)+Z*(h*.41*e)
            b.box('patch',q+X*.245,(.241,.281,.37),front,.036,.009)
            b.disc('titanium',q+X*.071,X,.121,.14,16)
            b.disc('ink',q+X*.006,X,.075,.01,16)
            # Small gussets restore the circular section at the four corners
            v=[q+X*.102-Z*e*.33,q+X*.102,q+X*.425]
            if e<0: v.reverse()
            b.part('warm',*[[pt+Y*k for pt in v] for k in (-.053,.053)])
    for z in (-.331,.331):
        b.box('titanium',p+X*.038+Z*z,(a-.056,.067,.076),front,.014,.007)
    for y in (-.971,-.62,.7,1.09):
        q=p+Y*y+Z*(h*.47)
        b.box('tin',q+X*.173,(.291,.174,.148),WORLD,.032,.013)
        b.box('dark',q+X*.164+Z*.077,(.243,.142,.028),WORLD,.013,.007)
        for sign in (-1,1):
            b.disc('warm',q+X*(.164+sign*.082)+Z*.095,Z,.018,.021,6)
    b.save()

def rack_power():
    """Releasable service feed buried behind the cargo plate, resurfacing
    over the upper edge. Keep the restraint loop on LIFE's side clear."""
    p=V(base.FREIGHT_BASE)
    c=V(base.BARRELS[0])
    b=Batch('West   rack feed and retainer')
    u,v,w=ax=radial(radians(54))
    block=c+Y*1.59+w*2.254
    b.box('dark',block,(.271,.536,.151),ax,.035,.009)
    b.box('warm',block+w*.077,(.225,.489,.047),ax,.016,.006)
    b.box('titanium',block+w*.091,(.151,.349,.041),ax,.018,.006)
    for j in range(3):
        off=(j-1)*.107
        q=p+X*.198+Z*.98+Y*(.857+off)
        t=block-u*.14+v*off+w*.012
        pts=[q-Z*.139,q+Z*.137-X*.062,q+Z*.233-X*.057,
             t-u*.235+w*(.153+.022*j)-Y*.035,t-u*.148+w*.021,t]
        b.pipe(('sleeve','graphite','boot')[j],softened(pts,.366),(.026,.034,.027)[j],9)
        b.disc('graphite',q-Z*.055,Z,.058,.142,12)
        b.disc('tin',q+Z*.016,Z,.042,.074,6)
        b.disc('dark',t,u,.053,.066,10)
        b.disc('alloy',t-u*.052,u,.045,.045,6)
    b.box('titanium',p+X*.174+Z*.877+Y*.858,(.198,.386,.138),WORLD,.03,.008)
    b.save()

def stringers(i,c):
    # Black standoffs behind the shields, seen through the open joints.
    b=Batch('Shell %d   shield standoffs'%(i+1))
    n,phase,breaks=LAYOUTS[i]
    for j in range(n):
        u,v,w=ax=radial(j*tau/n+phase)
        for s in (-1,1):
            t=R*sin(pi/n)-.064
            # Stop at the inner face of the panel
            b.box('graphite',c+u*t*s+w*(R*cos(pi/n)-.107),(.085,2*SKIN,.121),ax,.01)
    b.save()

def service_spar(b,i,c,side,a,d):
    """Supply and return piggyback an upper strut. The insulated takeoff
    curls down around the drum to reach the connector enclosure on a flat."""
    # Frames along the sloping brace
    v=(d-a).normalized()
    w=(Z-v*Z.dot(v)).normalized()
    u=v.cross(w)
    ax=(u,v,w)
    n=LAYOUTS[i][0]
    angle=-round(.177*n)*tau/n
    sx=radial(angle)
    t,_,r=sx
    q=c+r*(R*cos(pi/n)+.057)+Y*side*1.196
    b.box('dark',q,(.427,.62,.263),sx,.042,.012)
    b.box('warm',q+r*.139,(.373,.571,.047),sx,.028,.011)
    b.box('titanium',q+r*.165,(.206,.467,.018),sx,.021,.006)
    for x in (-.148,.148):
        for y in (-.22,.22):
            b.disc('graphite',q+t*x+Y*y+r*.165,r,.024,.02,8)
    for j in range(2):
        x=.102*(j-.5)
        root=q+Y*(x+.079*side)-t*.219+r*.042
        start=a.lerp(d,.21)+u*x+w*.204
        end=a.lerp(d,.823)+u*x+w*.204
        target=V(base.HAB_MOUNTS[i])+Y*(side*.167-x)+Z*.292-X*.178
        pts=[root,root-t*.178+r*.032,root-t*.34+r*.099,
             root-t*.368+r*.252,start+Z*.124-X*.187,start,start.lerp(end,.31)+Z*(.014*j),
             start.lerp(end,.69)+Z*(.011+.005*j),end,
             end+v*.117-u*.056*side,end+v*.245+u*.038*side-w*.017,
             target-v*.18+w*.014,target]
        # Place the intermediate elbows between root and the first support.
        pts[4]=pts[3].lerp(start,.49)+X*.046
        b.pipe('ceramic' if j else 'patch',softened(pts,.404),.036 if j else .042,10)
        b.disc('warm',root,t,.082,.101,12)
        b.disc('titanium',root-t*.079,t,.058,.077,8)
        b.disc('film',root-t*.108+r*.01,t,.052,.022,8)
        b.disc('titanium',target,X,.078,.128,10)
    for x in (.24,.423,.656,.806):
        q0=a.lerp(d,x)
        b.disc('titanium',q0,v,.137,.09,16)
        b.box('dark',q0+w*.143,(.267,.085,.059),ax,.01,.005)
        b.box('alloy',q0+w*.239,(.265,.054,.032),ax,.007)
        for s in (-1,1):
            b.box('titanium',q0+w*.18+u*s*.115,(.033,.062,.154),ax)
            b.disc('graphite',q0+w*.258+u*s*.115,w,.014,.025,6)

def tie(i,c):
    p=V(base.HAB_MOUNTS[i])
    b=Batch('Saddle %d   space frame'%(i+1))
    # Flat spine hard point. Bolt access remains on the west face.
    b.box('graphite',p-X*.075,(1.163,1.144,.15),(-Y,Z,-X),.103,.013)
    b.box('titanium',p-X*.143,(1.114,1.078,.031),(-Y,Z,-X),.092,.008)
    b.box('dark',p-X*.163,(.516,.438,.108),(-Y,Z,-X),.056,.01)
    for side in (-1,1):
        b.box('patch',c+X*2.069+Y*side*1.324-Z*.361,(.441,1.588,.441),(Y,Z,X),.071,.021)
        b.box('graphite',c+X*2.289+Y*side*1.324-Z*.368,(.363,.705,.027),(Y,Z,X),.043,.009)
        for h in (-1,1):
            a=c+X*1.98+Y*(1.324*side)+Z*(h*.552-.384)
            d=p-X*.178+Y*(.407*side)+Z*(.39*h)
            direction=(d-a).normalized()
            b.rod('tin' if i==1 else 'alloy',a,d,.101,16)
            b.rod('titanium',a,a.lerp(d,.151),.141,12)
            b.rod('dark',a.lerp(d,.879),d,.123,12)
            for t,k,r,th in ((.14,'patch',.149,.047),(.158,'ink',.12,.025),(.17,'warm',.112,.045),
                             (.856,'warm',.119,.029),(.894,'alloy',.139,.036)):
                b.disc(k,a.lerp(d,t),direction,r,th,14)
            lug=a.lerp(d,.106)
            b.disc('graphite',lug,Y,.16,.381,16)
            b.disc('alloy',lug,Y,.088,.409,10)
            b.disc('dark',lug,Y,.057,.43,6)
            b.box('graphite',d-X*.027,(.26,.253,.195),(Y,Z,X),.042,.009)
            b.disc('titanium',d-X*.061,Z,.093,.302,16)
            b.disc('warm',d-X*.061,Z,.063,.335,6)
            if h==1:
                b.rod('dark',a.lerp(d,.109),d-Z*.78,.067,12)
                if side==(1,-1,1)[i]: service_spar(b,i,c,side,a,d)
            # Flat triangular webs reinforce the short throat of the saddle
            else:
                tri=[a.lerp(d,.813),d+Z*.02,d+Z*.455]
                b.part('titanium',*[[pt+Y*z for pt in tri] for z in (.026,-.026)])
    b.save()


def lock():
    """Transfer airlock under shell three. Keep its working face clear
    of all antennae and its inboard edge reachable from the first hold."""
    b=Batch('Lock   pressure coaming')
    u,v,w=ax=radial(radians(LOCK_ANGLE))
    p=V(base.BARRELS[-1])+Y*LOCK_Y+w*(R-.041)
    c=p+w*LOCK_LENGTH
    b.turn('graphite',p,w,[(-.442,1.079),(.027,1.129),(.096,1.138),
                                 (.209,1.006),(.742,1.013)],48)
    b.disc('dark',p+w*.046,w,1.154,.09,56)
    b.washer('boot',c-w*.203,w,1.005,.795,.304,64)
    b.washer('titanium',c-w*.073,w,.826,.769,.139,64)
    b.washer('rubber',c-w*.041,w,1.012,.832,.032,64)
    # Reground contact band and one replaced section of the slotted shoe.
    b.washer('alloy',c-w*.027,w,.895,.836,.054,72)
    b.washer('titanium',c-w*.019,w,1.043,.978,.037,72)
    b.washer('copper',c-w*.071,w,1.047,1.,.014,72)
    b.disc('ink',c-w*.289,w,.804,.103,64)
    b.disc('titanium',c-w*.226,w,.684,.033,48)
    b.disc('dark',c-w*.2,w,.583,.038,48)
    b.disc('graphite',c-w*.168,w,.27,.08,24)
    for j in range(12):
        a=(j+.5)*tau/12
        d=u*cos(a)+v*sin(a)
        e=w.cross(d)
        q=c+d*.937
        # A cut gap on either side of every dog shows the deeper ring.
        b.box('fresh' if j==5 else 'tin',q-w*.024,(.114,.196,.052),(d,e,w),.019,.006)
        b.box('dark',q+d*.062-w*.058,(.072,.092,.066),(d,e,w),.022)
        for s in (-1,1):
            b.disc('graphite',q+e*.059*s+w*.003,w,.023,.01,10)
            b.disc('alloy',q+e*.059*s+w*.009,w,.015,.01,6)
        for s in (.16,.26): b.disc('warm',q+e*s-w*.03-d*.019,w,.013,.032,8)
        if j%4==1:
            # Three open capture webs, recessed inside the lip.
            a0=c+d*.705+e*.252-w*.074
            a1=c+d*.705-e*.252-w*.074
            peak=c+d*.54-w*.123
            for t in (a0,a1): b.rod('warm',t,peak,.026,8)
            b.rod('titanium',c+d*.792-w*.063,peak,.033)
            b.rod('titanium',c+d*.866-w*.049,a0,.037,8)
            b.rod('titanium',c+d*.866-w*.049,a1,.037,8)
            b.rod('titanium',c+d*.15-w*.158,c+d*.46-w*.158,.036)
    b.disc('tin',c-w*.102,w,.114,.089,16)
    b.save()
    # Insulating boot over the dark shoulder. Irregular folds under the hoops.
    b=Batch('Lock   outer boot and pickups')
    rad=LOCK_D*.5
    for j in range(20):
        a=j*tau/20
        d=u*cos(a)+v*sin(a)
        e=w.cross(d)
        side=(e,w,d)
        loc=p+d*1.067+w*.497
        b.box('boot',loc,(.319,.715,.145),side,.031,.018)
        b.box('dark' if j==4 else 'graphite',loc+d*.063,(.304,.654,.031),side,.03,.014)
        if j in (1,6,11,15):
            b.box('titanium',loc+d*.048,(.212,.561,.094),side,.024,.016)
            for h in (-.196,-.064,.065,.201):
                f=loc+d*.1+w*h
                b.disc('alloy',f,d,.046,.032,12)
                b.disc('ink',f+d*.019,d,.029,.012,8)
        elif j%3==2:
            foil_skin(b,loc+d*.066,side,-.348,.349,.273,.041,j*11,False,'dark')
        else:
            for t in (-.226,.246):
                b.box('patch',loc+d*.08+w*t,(.127,.054,.013),side,.006)
        if j in (0,4,8,13,17):
            f=c+d*1.079-w*.158
            b.box('warm',f,(.172,.183,.214),(d,e,w),.026,.018)
            b.disc('ink',f+w*.104,w,.097,.031,20)
            b.disc('tin',f+w*.124,w,.039,.013,12)
    for idx,z in enumerate((.147,.279,.73,.84)):
        b.washer('dark' if idx in (1,2) else 'patch',p+w*z,w,rad if idx==0 else rad-.026,.988,.027,64)
    b.save()

# EVA route from south hatch to lookout. The two crossovers span the necks
# on their own slim rails. Number plates carry four 9 mm stamped digits.
SEGMENTS=('abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg')
STROKES=((0,1,1.1,.21),(.56,.5,.21,1),(.56,-.5,.21,1),(0,-1,1.1,.21),
         (-.56,-.5,.21,1),(-.56,.5,.21,1),(0,0,1.1,.21))

def stamp(b,p,ax,value,high,k='ink'):
    u,v,w=ax
    scale=high/2.2
    digits=str(value)
    for idx,digit in enumerate(digits):
        x0=(idx-(len(digits)-1)*.5)*1.86
        for s in SEGMENTS[int(digit)]:
            x,y,width,height=STROKES[ord(s)-97]
            a=p+u*((x0+x)*scale)+v*(y*scale)
            i=len(b.v)
            b.v.extend(a+(u*dx*width+v*dy*height)*scale*.5
                       for dx,dy in [(-1,-1),(1,-1),(1,1),(-1,1)])
            b.face(k,(i,i+1,i+2,i+3))

def grip(b,p,ax,j,span):
    u,v,w=ax
    paint='umber' if j==FADED_GRIP else 'yellow'
    # Pinched profile with two rounded wear lands, through the flared supports.
    q=p+w*.149
    section=[(-.018,-.005),(-.014,-.009),(0,-.005),(.014,-.009),(.018,-.005),
             (.018,.005),(.014,.009),(0,.005),(-.014,.009),(-.018,.005)]
    # (u,-w) wind around +v
    b.part(paint,*[[q+u*x-w*z+v*y for x,z in section] for y in (-span-.024,span+.024)])
    for e in (-1,1):
        a=p+v*span*e
        b.box('titanium',a-w*.004,(.145,.096,.042),ax,.02,.006)
        b.box(paint,a+w*.025,(.112,.078,.024),ax,.013,.006)
        b.part(paint,*[[a+w*z+v*y+u*x for x,y in [(-h,-.019),(h,-.019),(h,.019),(-h,.019)]]
                       for z,h in ((.033,.046),(.161,.023))])
        b.disc('titanium',a+w*.149+v*(e*.023),v,.014,.018,8)
        for s in (-1,1):
            b.disc('alloy',a+u*s*.042+w*.039,w,.009,.014,6)
    # Plate attached to the north foot
    t=p+v*span-u*.078+w*.004
    b.box('fresh',t,(.014,.038,.021),ax,.003)
    stamp(b,t+w*.0108,(v,-u,w),3741+j,.009)
    if j in EYE_IDS:
        a=p-v*span
        ring=(v+w*(.55 if j in (0,6,16,23,25) else -.19)).normalized()
        b.washer(paint,a+w*.087+u*.058,ring,.05,.031,.026,16)
        b.box(paint,a+u*.05+w*.04,(.048,.039,.057),ax,.008)
    # Burnish a short stretch of edge on the most-used holds.
    if j in (0,1,9,19,25,26,27):
        b.box('warm',q+u*.013+w*.008+v*.027,(.006,.152,.0023),ax)

# (north, across panel, cant in degrees, half-span)
# Grip routes deviate for cargo handling, the coupling cover and the airlock.
ROUTE = (
    ((-2.45,0,0,.224),(-1.79,-.068,0,.231),(-1.067,-.064,0,.231),
     (-.355,-.027,-19,.197),(.328,.112,0,.251),(1.077,.112,0,.251),
     (1.782,.113,0,.224),(2.453,.136,-8,.217)),
    ((-2.395,-.012,13,.238),(-1.743,-.179,0,.209),(-.98,-.18,0,.254),
     (-.281,-.121,-22,.233),(.374,.046,0,.209),(1.084,.045,0,.277),
     (1.872,.03,0,.22),(2.481,.019,0,.176)),
    ((-2.376,.164,0,.246),(-1.63,.164,0,.246),(-.926,.154,0,.206),
     (-.281,.077,23,.229),(.385,-.09,0,.25),(1.111,-.09,0,.24),
     (1.786,-.09,0,.239),(2.45,-.039,-12,.217))
    )

def scuff_plates(b,j,ax,p,span):
    """Glove guards and plated doublers fitted at the busiest clips."""
    u,v,w=ax
    if j in (0,1,10,14,15,23,24,25,26):
        b.box('patch',p+w*.002,(.177,span*2+.133,.017),ax,.032,.004)
        b.box('tin' if j!=15 else 'warm',p+w*.011,(.158,span*2-.118,.008),ax,.027,.002)
        for sign in (-1,1):
            b.disc('graphite',p+v*sign*(span-.082)+w*.017,w,.012,.005,6)
        rng=random.Random(SEED+j)
        for _ in range(4):
            m=p+v*rng.uniform(-span+.134,span-.126)+w*.0154+u*rng.uniform(-.047,.047)
            n=len(b.v)
            width=rng.uniform(.008,.017)
            depth=rng.uniform(.025,.081)
            b.v.extend([m-v*depth-u*width*.3,m+u*width*.49,m+v*depth-u*width*.3,
                        m+v*depth*.24-u*width,m+v*depth*.17-u*width*.6])
            b.face('alloy',(n,n+1,n+2,n+3,n+4))
    if j in (0,3,13,17,20,24,26,27):
        # Split washers and anti-rotation bosses
        for s in (-1,1):
            t=p+v*s*span+w*.149
            b.disc('titanium',t,v,.031,.024,10)
            b.disc('warm',t+v*s*.017,v,.028,.008,10)
            b.box('titanium',p+v*s*span+w*.066,(.054,.049,.077),ax,.006,.003)

def handholds():
    j=0
    for i in reversed(range(len(base.BARRELS))):
        b=Batch('Route %d   grips and clip points'%(i+1))
        c=V(base.BARRELS[i])
        n=LAYOUTS[i][0]
        a=tau*GRIP_FACES[i]/n
        ax=radial(a)
        for y,dx,angle,span in ROUTE[i]:
            d=radians(angle)
            u,v,w=ax
            rot=(u*cos(d)+v*sin(d),v*cos(d)-u*sin(d),w)
            at=c+w*(R*cos(pi/n)-.003)+v*y+u*dx
            scuff_plates(b,j,rot,at,span)
            grip(b,at,rot,j,span)
            j+=1
        if i:
            other=V(base.BARRELS[i-1])
            a2=tau*GRIP_FACES[i-1]/LAYOUTS[i-1][0]
            w=radial((a+a2)*.5)[2]
            u=Y.cross(w)
            p=c+Y*(SHOULDER-.055)+radial(a)[2]*(R+.038)
            q=other-Y*(SHOULDER-.055)+radial(a2)[2]*(R+.038)
            v=(q-p).normalized(); u=v.cross(w).normalized()
            w=u.cross(v)
            ax=(u,v,w)
            b.box('graphite',(p+q)*.5,(.112,(q-p).length,.066),ax,.028,.008)
            for point in (p,q):
                b.box('titanium',point-w*.084,(.182,.125,.21),ax,.033,.007)
            for t in (.254,.746):
                grip(b,p.lerp(q,t)+w*.032,ax,j,.233)
                j+=1
        b.save()
    assert j==N_GRIPS and len(EYE_IDS)==N_EYES

def sockets(i,c):
    """One band of four different radial inspection and umbilical wells."""
    b=Batch('Shell %d   radial ports'%(i+1))
    # The forward west socket sits beyond the freight rack's north end.
    angles=((18,112,198,288),(0,77.14,180,257.14),(22.5,90,225,270))[i]
    assert len(angles)==N_SOCKETS
    for j,angle in enumerate(angles):
        ax=radial(radians(angle)); u,v,w=ax
        y=(2.35,2.06,-1.95)[i]+{(0,1):.086,(1,2):-.145}.get((i,j),0)
        rack_side=(i,j)==(0,1)
        r=.20 if rack_side else (.289,.227,.303,.259)[(j+2*i)%4]
        p=c+w*(R*cos(pi/LAYOUTS[i][0])-.012)+v*y
        b.disc('titanium',p,w,r+.06,.044,32)
        b.disc('graphite',p+w*.025,w,r+.039,.033,32)
        b.disc('ink',p+w*.045,w,r-.012,.02,32)
        b.turn('alloy',p,w,[(.033,r),(.102,r),(.114,r-.009),(.114,r-.044),
                            (.098,r-.052),(.042,r-.052)],36,True)
        captive=(i,j) in COVERED
        if captive:
            b.disc('boot',p+w*.071,w,r-.061,.032,32)
            b.disc('dark',p+w*.088,w,r-.087,.011,24)
            b.box('alloy',p+w*.111,(.056,r*1.06,.033),ax,.016,.006)
            hinge=-u if rack_side else u
            b.box('titanium',p+w*.11+hinge*r,(.096,.16,.072),ax,.018,.008)
            b.disc('warm',p+w*.147+hinge*r,v,.025,.185,12)
            hinge_wire(b,p,hinge,w,r)
        else:
            b.disc('dark',p+w*.06,w,r*.543,.028,14)
            b.disc('titanium',p+w*.082,w,r*.449,.032,16)
            for t in range(3):
                a=t*tau/3+.307*i
                q=p+(u*cos(a)+v*sin(a))*r*.245
                b.disc('ink',q+w*.1,w,.038,.009,10)
                b.disc('film',q+w*.108,w,.017,.019,8)
        for l in range(8):
            a=l*tau/8
            q=p+(u*cos(a)+v*sin(a))*(r-.024)
            b.disc('ink',q+w*.114,w,.011,.004,6)
        # Plug index and stamped jack number
        q=p+v*(r+.092)*(-1 if i==0 else 1)
        b.box('titanium',q,(.158,.048,.047),ax,.008)
        stamp(b,q+w*.024,ax,1630+i*4+j,.022,'ivory')
    b.save()

def service_id(i,c):
    """Black-on-metal module numbers. The EVA route turns at the lookout."""
    b=Batch('Shell %d   registry'%(i+1))
    n=LAYOUTS[i][0]
    u,v,w=radial(tau*(2,4,7)[i]/n)
    p=c+w*(R*cos(pi/n)+.001)+Y*(1.55,-1.44,.56)[i]
    if i==0: u,v=-v,u
    if i==2:
        p=p+u*.106+v*.956
        u,v=-v,u
    ax=u,v,w
    b.box('titanium',p,(.61,.292,.014),ax,.028,.004)
    b.box('cloud' if i==0 else 'warm',p+w*.009,(.581,.263,.007),ax,.022,.002)
    for y in (-.119,.119):
        for x in (-.247,.247):
            b.disc('dark',p+u*x+v*y+w*.013,w,.013,.004,10)
            b.disc('tin',p+u*x+v*y+w*.016,w,.008,.006,6)
    # H prefix and punched registration, two narrow service bars
    s=p-u*.192+v*.019+w*.013
    for x in (-.032,.032):
        b.box('ink',s+u*x,(.016,.113,.001),ax)
    b.box('ink',s,(.053,.017,.001),ax)
    stamp(b,p-u*.028+v*.019+w*.013,ax,(41,38,29)[i],.112)
    for j,d in enumerate((.021,.011,.009,.026,.014)):
        b.box('graphite',p+u*(.099+j*.032)+v*.019+w*.013,(d,.119,.001),ax)
    b.box('titanium',p-u*.043-v*.077+w*.013,(.373,.017,.001),ax)
    b.box('umber',p+u*.192-v*.077+w*.013,(.076,.018,.001),ax)
    b.save()

def hinge_wire(b,p,hinge,w,r):
    # Secondary restraint for a loose dust cap, returned to the fixed tang.
    out=p+hinge*r+w*.147
    b.disc('graphite',out+Y*.086,Y,.038,.023,10)
    b.disc('patch',out-Y*.09,Y,.031,.017,8)
    b.disc('film',out+Y*.104,Y,.023,.022,8)
    q=p+hinge*(r-.08)+Y*.017+w*.095
    b.disc('titanium',q,w,.02,.036,8)
    b.pipe('sleeve',softened([out+Y*.101,out+Y*.129+w*.009,
           p+hinge*(r-.038)+Y*.179+w*.138,
           p+hinge*(r-.13)+Y*.134+w*.131,q+Y*.009+w*.044,q]),.007,7)

def foil_skin(b,p,ax,start,end,width,height,seed,rumpled=False,k='foil'):
    """Stitched angular insulation sleeve over a box trunk, cinched at the ties.
    The blanket is caught under a strap at each end. Section winds around Y.
    """
    u,v,w=ax
    rng=random.Random(seed)
    sect=[(-.82,1),(-.5,1),(-.1,1),(.24,1),(.55,1),(.82,1),
          (1,.73),(1,.2),(1,-.52),(.75,-1),(.14,-1),(-.65,-1),
          (-1,-.72),(-1,-.18),(-1,.29),(-1,.78)]
    n=len(sect)
    steps=max(6,round((end-start)/.053))
    phase=rng.random()*pi
    first=len(b.v)
    for j in range(steps+1):
        t=j/steps
        y=start+t*(end-start)
        # A gathered overlap, slightly diagonal on the trunk
        overlap=.65+.08*cos(phase)
        for l,(a,h) in enumerate(sect):
            fold=(t-overlap+.023*a)
            dent=.008*sin(j*.65+phase+l*.39)+rng.uniform(-.006,.006)
            if rumpled: dent+=max(0,1-abs(fold*5))*(.018*cos(fold*62)+rng.uniform(-.007,.007))
            if j in (0,steps): dent=-.005
            yy=rng.uniform(-.013,.013) if 0<j<steps else 0
            b.v.append(p+u*(a*(width/2+dent))+v*(y+yy)+w*(h*(height/2+dent)))
        i=len(b.v)-n
        if j: b.join(k,n,i-n,i)
    for base_idx,sign,y in ((first,-1,start),(i,1,end)):
        cap=len(b.v)
        b.v.append(p+v*y)
        for j in range(n):
            b.face(k,(cap,base_idx+j,base_idx+(j+sign)%n))

def trunks(b,i,m):
    angles=((34,91,157),(56,82,209))[i]
    for j in range(N_TRUNKS):
        ax=radial(radians(angles[j])); u,v,w=ax
        wid,ht=((.238,.196),(.277,.142),(.32,.204))[j]
        p=m+w*(2.321 if j==1 else 2.367)
        ends=((-.946,1.19),(-1.013,.953),(-1.226,1.04))[j]
        foil_skin(b,p,ax,*ends,wid,ht,SEED+16*i+j,(i,j) in RUMPLED)
        # Narrow longitudinal crimp and bands compress the uneven exterior
        b.box('titanium',p+v*(sum(ends)*.5)+u*(wid*.31)+w*(ht*.504),
              (.018,ends[1]-ends[0],.018),ax)
        for n,d in enumerate(ends):
            sign=1 if n else -1
            foot=p+v*d
            b.box('dark',foot-w*.09,(wid+.119,.312,.26),ax,.035,.009)
            b.box('warm',foot+v*.03*sign,(wid+.047,.157,ht+.042),ax,.022,.01)
            b.box('graphite',foot-v*.068*sign,(wid+.016,.031,ht+.02),ax,.009)
            b.box('sleeve',p+v*(sign*.642),(wid+.024,.048,ht+.029),ax,.016,.005)
            for e in (-1,1):
                b.disc('alloy',foot+u*(wid*.5+.044)*e-w*.037,w,.016,.177,6)
        if (i,j)==(0,2):
            b.box('film',p+Y*.295,(wid+.032,.095,ht+.038),ax,.027,.009)

def jumpers(b,i,m):
    """Fanned cable drops bridging the narrow pressure flanges. The first bundle
    follows a late riser, with lacing on the outward turn and a capped spare."""
    for group in range(2):
        a=((58,173),(115,17))[i][group]
        ax=radial(radians(a)); u,v,w=ax
        p=m+w*2.277
        detour=(i==0 and group==0)
        for side in (-1,1):
            land=p+v*(side*.972)+u*(side*.091)
            b.box('titanium',land-w*.04,(.508,.298,.231),ax,.049,.012)
            b.box('ink',land+w*.076,(.468,.238,.025),ax,.025,.006)
        for j in range(N_LEADS//2):
            def point(x,y,z):
                return p+u*x+v*y+w*z
            d=(j-1)*.117
            x1=d-.091; x2=d+.091
            pts=[point(x1,-.974,.121),point(x1,-.97,.185),point(x1,-.932,.235),point(x1,-.831,.268)]
            for l in range(13):
                t=l/12
                swell=sin(pi*t)
                x=x1+(x2-x1)*(.5-.5*cos(t*pi))
                if detour:
                    x+=.376*sin(pi*t)**2-.129*swell*t
                    z=.268+swell*.177
                else:
                    x+=swell*(j-1)*.111+.074*sin(t*tau)
                    z=.268+swell*(.095-.175*j)
                pts.append(point(x,-.727+t*1.455,z))
            pts.extend([point(x2,.83,.25),point(x2,.918,.219),
                        point(x2,.969,.176),point(x2,.974,.119)])
            radius=(.021,.027,.017)[j]
            b.pipe(('sleeve','boot','warm')[j],pts,radius,9)
            for q in (pts[0],pts[-1]):
                b.disc('graphite',q-w*.019,w,.051,.061,10)
                b.disc('alloy',q+w*.008,w,.043,.036,6)
                b.disc('film' if j else 'dark',q+w*.035,w,radius+.008,.025,10)
            for lid in (3,17):
                b.disc('titanium',pts[lid],v,radius+.007,.052,8)
            if j==1:
                for lid in ((6,7,8,11,12) if detour else ()):
                    q=pts[lid]
                    b.box('sleeve',q,(.319,.026,.064),ax,.009,.006)
                for side in (-1,1):
                    q=pts[3 if side<0 else 17]
                    b.box('titanium',q-w*.086,(.355,.039,.109),ax,.008)
                    b.box('ceramic',q+w*.021,(.325,.033,.027),ax,.008)
                    for e in (-1,1):
                        b.box('titanium',q+u*e*.157-w*.007,(.026,.033,.08),ax)
        if detour:
            # Spare coaxial tail, lashed back to the housing with its dust cap.
            a=point(-.297,-.895,.075)
            q=point(-.31,-1.30,.094)
            b.pipe('boot',[a,a+w*.105,a+w*.156-u*.053,a+w*.159-u*.148,
                          a+w*.118-u*.227,q+w*.115-u*.253,q+w*.091-u*.133,q+w*.091],.021)
            b.disc('alloy',q+w*.091,u,.041,.126,12)
            b.disc('ink',q+w*.091+u*.087,u,.055,.084,12)
            b.box('dark',q-w*.009,(.119,.127,.185),ax,.029,.008)

def bridges():
    for i,(a,c) in enumerate(zip(base.BARRELS,base.BARRELS[1:])):
        m=(V(a)+V(c))*.5
        b=Batch('Waist %d   foil ducts'%(i+1))
        trunks(b,i,m)
        bonding(i,m)
        b.save()
        b=Batch('Waist %d   wiring'%(i+1))
        jumpers(b,i,m)
        b.save()

# The pedestal drops below the transceivers before the turntable.
def antenna_dress(p,q):
    b=Batch('Earth link   harness deck and yaw encoder')
    base_plate=p-Z*(1.165+PEDESTAL_EXT)
    b.disc('dark',p-Z*(.786+PEDESTAL_EXT*.5),Z,.128,PEDESTAL_EXT+.12,24)
    # Thin split MLI sleeve and a heater lead on the pedestal waist.
    foil_skin(b,p,(Y,-Z,-X),.407,.836+PEDESTAL_EXT,.293,.298,SEED+44,True,'sleeve')
    for z in (.452,.671,.924+PEDESTAL_EXT*.54,.806+PEDESTAL_EXT):
        b.disc('graphite',p-Z*z,Z,.181,.033,24)
    b.pipe('sleeve',softened([p-X*.187-Z*.348,p-X*.228-Y*.117-Z*.529,
            p-X*.231-Y*.166-Z*1.072,base_plate-Y*.031-X*.307+Z*.207,
            base_plate-X*.285+Z*.109],.44),.022,9)
    b.box('warm',base_plate+Z*.044-X*.255,(.139,.28,.224),WORLD,.027,.008)
    # Two stop dogs and the turntable fasteners
    for side in (-1,1):
        b.box('graphite',base_plate+Y*side*.24,(.164,.132,.204),WORLD,.033,.009)
        b.disc('titanium',base_plate+Y*side*.274,X,.056,.179,12)
    for j in range(12):
        a=j*tau/12+.182
        d=V((cos(a),sin(a),0))
        b.disc('alloy',base_plate+d*.257+Z*.084,d,.017,.051,6)
    # The two ears carry different end covers. One has the instrument pickup.
    pivot=q+Z*.39
    for side in (-1,1):
        a=pivot+Y*side*.353+Z*.303
        b.box('warm',a-X*.128,(.182,.436,.073),(-Y,Z,-X),.034,.006)
        b.box('ivory' if side==1 else 'ceramic',a-X*.162,(.154,.379,.032),(-Y,Z,-X),.033,.007)
        b.box('titanium',a-X*.183,(.089,.16,.012),(-Y,Z,-X),.013,.004)
        for e in (-1,1):
            b.disc('dark',a-X*.182+Z*e*.141,X,.019,.019,6)
        for j in range(6):
            d=X*cos(tau*j/6)+Z*sin(tau*j/6)
            b.disc('tin',pivot+Y*side*.483+d*.103,Y,.015,.032,6)
    b.save()

def dish_rim(q):
    b=Batch('Earth link   rim clips')
    r=base.DISH_D*.5
    # Clamp shoes sit inside the rolled edge. Keep the reflector exactly 1.8 m.
    end=q-Z*(r*r/(4*FOCAL_LENGTH)+.034)
    for j in range(12):
        a=(j+.41)*tau/12
        n=X*cos(a)+Y*sin(a)
        ax=(n,Z.cross(n),Z)
        t=end+n*(r-.036)
        b.box('warm',t,(.065,.116,.056),ax,.017,.006)
        if j%3==1:
            b.disc('dark',t-Z*.03,Z,.022,.015,8)
            b.disc('alloy',t-Z*.039,Z,.015,.009,6)
    b.save()

def reflector(q):
    """Solid sandwich paraboloid, concentric edge stiffeners and rear ribs.
    The vertex is at q. The focus and feed point radially down from the dock.
    """
    b=Batch('Earth link   reflector')
    r=base.DISH_D/2
    focus=FOCAL_LENGTH
    def parabola(x): return x*x/(4*focus)
    profile=[(parabola(r*j/14),max(.042,r*j/14)) for j in range(15)]
    b.turn('ceramic',q,-Z,profile+[(z+.029,rad) for z,rad in reversed(profile)],72,True)
    rim=q-Z*(parabola(r)+.014)
    b.washer('titanium',rim,Z,r,r-.023,.054,80)
    b.washer('warm',rim-Z*.027,Z,r-.002,r-.034,.012,80)
    b.disc('graphite',q+Z*.042,Z,.236,.162,40)
    b.disc('dark',q-Z*.046,Z,.173,.042,40)
    b.disc('alloy',q-Z*.069,Z,.122,.024,40)
    for j in range(12):
        d=Y*cos(j*tau/12)+X*sin(j*tau/12)
        b.pipe('titanium',[q+d*x-Z*parabola(x) for x in (.18,.364,.54,.73,.883)],.022,6)
    for j in range(3):
        a=(j+.46)*tau/3
        d=X*cos(a)+Y*sin(a)
        seat=q+d*(r-.062)-Z*(parabola(r-.062)+.034)
        end=q+d*.053-Z*(focus+.082)
        b.rod('alloy',seat,end,.0175)
        for pt in (seat,end):
            b.disc('titanium',pt,end-seat,.026,.092,10)
        b.disc('graphite',seat,Z,.047,.088,12)
        if j==1:
            b.pipe('boot',[seat+Z*.038,seat+Z*.03-d*.026,end+Z*.028,end],.011)
    b.save()
    b=Batch('Earth link   horn')
    f=q-Z*focus
    b.turn('titanium',f,Z,[(-.193,.048),(-.173,.077),(-.061,.077),(-.012,.056),
                            (.047,.104),(.069,.104),(.069,.083),(.012,.022)],32,True)
    b.disc('boot',f,Z,.042,.049,18)
    b.disc('dark',f-Z*.165,Z,.081,.027,18)
    b.disc('warm',f-Z*.197,Z,.053,.051,16)
    for h in (.024,.036,.048):
        b.washer('film',f+Z*h,Z,.071+h*.9,.068,.006,20)
    b.save()

def gimbal(p,q):
    b=Batch('Earth link   elevation and azimuth')
    # A bracket engages the strongback under the forward belly strap.
    b.box('titanium',p+Z*.044-Y*.14,(.838,.806,.236),WORLD,.119,.011)
    b.box('graphite',p-Z*.104,(.649,.594,.11),WORLD,.066,.012)
    for s in (-1,1):
        for e in (-1,1):
            foot=p+X*s*.266+Y*e*.23-Z*.125
            b.rod('alloy',foot,p+X*s*.093+Y*e*.076-Z*.928,.042)
            b.disc('titanium',foot,Z,.081,.137,12)
    b.turn('dark',p,-Z,[(.141,.239),(.331,.208),(.378,.131),(.94+PEDESTAL_EXT,.131),(1+PEDESTAL_EXT,.201),(1.095+PEDESTAL_EXT,.201)],28)
    b.disc('alloy',p-Z*.63,Z,.137,.425,24)
    for k,z in enumerate((.35,.802,1.09,1.157,1.242)):
        b.disc(('alloy','graphite','titanium','boot','warm')[k],p-Z*(z+(PEDESTAL_EXT if k>1 else 0)),Z,(.205,.163,.267,.258,.271)[k],.078,28)
    pivot=q+Z*.39
    b.box('alloy',p-Z*(1.343+PEDESTAL_EXT),(.354,.847,.186),WORLD,.072,.014)
    for s in (-1,1):
        b.box('dark',pivot+Y*s*.353+Z*.264,(.265,.114,.626),WORLD,.031,.007)
        b.disc('graphite',pivot+Y*s*.361,Y,.171,.189,24)
        b.disc('titanium',pivot+Y*s*.457,Y,.132,.041,24)
        b.disc('alloy',pivot+Y*s*.485,Y,.082,.023,16)
    b.disc('alloy',pivot,Y,.091,.88,20)
    b.disc('graphite',pivot,Y,.217,.43,24)
    b.turn('warm',q,Z,[(.063,.202),(.12,.226),(.224,.123),(.305,.141)],28)
    b.save()

def avionics(b,p):
    for s in (-1,1):
        a=p+Y*s*.798-Z*(.387 if s<0 else .226)
        wid=.74 if s==1 else .551
        b.rod('titanium',p-Z*.236,a,.109,12)
        b.box('graphite',a,(wid,.458,.488),WORLD,.037,.015)
        # Box lid faces west
        ax=(-Y,Z,-X)
        b.box('ceramic',a-X*(wid*.5),(.402,.424,.058),ax,.024,.007)
        for z in range(5):
            b.box('warm',a-X*(wid*.5+.046)+Z*(.052*z-.112),(.266,.026,.043),ax,.007,.002)
        for x in (-.149,0,.149):
            b.disc('dark',a-Z*.245+X*x,Z,.055,.094,10)
            b.disc('alloy',a-Z*.292+X*x,Z,.045,.045,6)
        for e in (-1,1):
            for t in (-1,1):
                b.disc('ink',a-X*(wid*.5+.03)+Z*(.176*e)+Y*.158*t,X,.019,.018,8)

def braid(b,points,radius,seed):
    b.pipe('boot',points,radius*.97,10)
    # Two pale bias cords woven into the dark protective sock.
    d0=V(points[1])-V(points[0])
    u=perp(d0)[0]
    spirals=[[],[]]
    t=seed
    for a,d in zip(points,points[1:]):
        dr=d-a
        w=dr.normalized()
        v=w.cross(u).normalized()
        u=v.cross(w)
        steps=max(2,round(dr.length/.021))
        for j in range(steps):
            for s in (-1,1):
                phase=t*s+(0 if s==1 else .58)
                spirals[int(s>0)].append(a.lerp(d,j/steps)+radius*(u*cos(phase)+v*sin(phase)))
            t+=dr.length/steps*49
    for cable in spirals:
        b.pipe('patch',cable,.0048,5)
    b.disc('alloy',points[0],d0,radius*1.35,.102,8)
    b.disc('dark',points[-1],points[-1]-points[-2],radius*1.48,.105,8)

def feeds(p,q):
    b=Batch('Earth link   sheathed coaxials')
    for j in range(N_FEEDS):
        s=1 if j==1 else -1
        x=-.149 if j==0 else .149 if j==2 else 0.
        h=.387 if s<0 else .226
        side=-1 if j!=2 else 1
        points=[p+X*x+Y*.798*s-Z*(h+.294),p+X*x+Y*.798*s-Z*(h+.438),
            p+X*(.101*side+x)+Y*.706*s-Z*(h+.557),p+X*.353*side+Y*.448*s-Z*1.041,
            p+X*.425*side+Y*.312*s-Z*1.292,p+X*.419*side+Y*.288*s-Z*1.534,
            p+X*.297*side+Y*.182*s-Z*1.793,q+X*.236*side+Y*.127*s+Z*.196,
            q+X*.143*side+Y*.062*s+Z*.092]
        braid(b,softened(points,.358,3),.022+j*.002,.46*j)
    b.save()

def whips(b,p):
    # Two cranked brackets. Keep all sticks outside the reflector's aperture.
    lengths=(1.88,1.183,1.402,2.193)
    assert len(lengths)==N_WHIPS==2*N_CASES
    for s in (-1,1):
        a=p+Y*s*.873-Z*(.387 if s<0 else .226)
        tip=p+Y*s*(1.73 if s<0 else 1.58)-Z*(.83 if s<0 else .655)
        b.rod('warm',a,tip,.061)
        b.rod('titanium',p-Z*1.048,tip,.041)
        b.disc('dark',tip,X,.109,.493,16)
        for side in (-1,1):
            j=2*int(s>0)+int(side>0)
            foot=tip+X*side*.223
            w=V((.14*side,s*(.314 if side<0 else .117),-1)).normalized()
            head=foot+w*lengths[j]
            b.rod('warm',foot,head,.023 if side<0 else .017)
            b.disc('titanium',foot+w*.075,w,.073,.19,12)
            b.disc('graphite',foot+w*.19,w,.055,.046,12)
            b.disc('ceramic' if j in NEW_PICKUPS else 'dark',head,w,.067 if j in NEW_PICKUPS else .045,.172,12)
            if j in NEW_PICKUPS:
                b.turn('ivory',head,w,[(.078,.06),(.115,.06),(.134,.047),(.161,.014)],12)
            else:
                b.disc('alloy',head+w*.046,w,.049,.031,12)
            b.disc('sleeve',foot+w*.263,w,.037,.092,12)
            b.disc('dark',foot+w*.317,w,.034,.018,12)
            b.disc('titanium',head-w*.086,w,.047,.031,12)
            if j in NEW_PICKUPS: b.disc('alloy',head+w*.088,w,.077,.019,12)

def antenna():
    p=V(base.DISH_BASE)
    q=p-Z*(2.34+PEDESTAL_EXT)
    reflector(q)
    dish_rim(q)
    antenna_dress(p,q)
    gimbal(p,q)
    b=Batch('Earth link   transceivers and secondary aerials')
    avionics(b,p)
    whips(b,p)
    b.save()
    feeds(p,q)

def shoulders(i,c):
    """Fitted end blankets over the tapers. Stiff plates meet slightly padded
    edge seals. On the watch end the individual crimped sectors resolve in S2.
    """
    for s in (-1,1):
        watch=(i==0 and s==1)
        rng=random.Random(SEED+761*i+s)
        b=Batch('Shell %d   %s end dress'%(i+1,'north' if s==1 else 'south'))
        count=(20,16,16)[i]
        nstep=7 if watch else 4
        # Radius, axial distance, padding variation at the fold
        section=[(2.211,SHOULDER-.008,.001),(2.219,SHOULDER+.008,.003),
                 (2.204,SHOULDER+.039,.005),(2.161,SHOULDER+.067,.011),
                 (1.845,H-.247,.009),(1.593,H-.126,.012),
                 (1.512,H-.098,.004),(1.456,H-.099,.002),
                 (1.437,H-.143,.002)]
        for j in range(count):
            a=(j+.5)*tau/count
            layer=rng.choice(('tin','patch','warm','shield') if watch else
                             ('patch','titanium','dark','titanium'))
            for k,(r,z,crease) in enumerate(section):
                start=len(b.v)
                for step in range(nstep+1):
                    f=step/nstep
                    theta=a+s*(f-.5)*(tau/count-.0061)
                    fold=rng.uniform(-1.,1.)*crease
                    if step==0 or step==nstep: fold=-.9*crease
                    b.v.append(c+radial(theta)[2]*(r+fold*.4)+Y*(s*(z+fold)))
                if k:
                    for l in range(nstep):
                        v=start+l
                        # Tangent runs opposite the local X on the forward end.
                        b.face('foil' if watch and k in (2,7) else layer,
                               (v-nstep-1,v,v+1,v-nstep))
            # Tiny stand-offs and stitched cover strip along the boundary
            a-=pi/count
            u,_,w=radial(a)
            if watch or j%2==0:
                q=c+w*2.174+Y*s*(SHOULDER+.067)
                t=c+w*1.516+Y*s*(H-.087)
                b.rod('sleeve' if watch else 'patch',q,t,.013,7)
                b.disc('titanium',t,Y,.034,.022,10)
            # Tension fittings lock down the rings. Leave room for the ducts.
            if j%3!=1 and not (watch and j==5):
                t=c+w*(R-.002)+Y*s*(SHOULDER-.057)
                ax=(u,Y,w)
                b.box('tin' if j%2 else 'warm',t,(.136,.152,.042),ax,.016,.006)
                b.box('dark',t+w*.024,(.076,.087,.009),ax,.011)
                b.disc('alloy',t+w*.033,w,.023,.017,6)
            if j%5==2:
                t=c+w*(R+.009)+Y*s*(SHOULDER-.067)
                b.box('graphite',t,(.327,.116,.038),(u,Y,w),.014)
                b.disc('titanium',t+w*.046,u,.046,.273,12)
                for e in (-1,1):
                    b.disc('ceramic',t+w*.046+e*u*.093,u,.057,.032,10)
        b.save()

def cup_landing():
    """Everything stays south of the flat 2.60 m working face."""
    b=Batch('Watch   port clamp and coolant takeoffs')
    p=V(base.CUP_BASE)
    b.washer('dark',p-Y*.070,Y,1.489,1.383,.052,72)
    b.washer('warm',p-Y*.038,Y,1.457,1.369,.026,72)
    for j in range(16):
        a=(j+.29)*tau/16
        u,v,w=radial(a)
        q=p+w*1.505-Y*.069
        b.box('patch',q,(.155,.084,.164),(u,v,w),.015,.009)
        b.disc('titanium',q+w*.023,Y,.054,.108,10)
        b.disc('alloy',q+w*.023+Y*.057,Y,.032,.015,6)
    # Refrigerant pair and flat control loom. Separate runs take the turn in
    # different radii and are bridged by the last clip on the forward strap.
    for a in (radians(-38),radians(54),radians(181)):
        u,v,w=ax=radial(a)
        root=p-Y*.685+w*2.256
        b.box('dark',root,(.358,.323,.179),ax,.048,.009)
        b.box('tin',root+w*.093,(.316,.281,.041),ax,.025,.007)
        end=p-Y*.083+w*1.652
        b.box('warm',end,(.324,.139,.223),ax,.04,.009)
        for k in range(3):
            x=(k-1)*.086
            q=root+u*x+Y*.064+w*.127
            t=end+u*(x+.006)+w*.097
            height=.081+.048*cos(5*a+1.5*k)
            pts=[q,q+w*(height+.057),q+w*(height+.09)+Y*.041,
                 q+w*(height+.094)+Y*.121,q+w*(height+.049)+Y*.224,
                 p-Y*(.278+.013*k)+w*2.343+u*(x+.065),
                 p-Y*.157+w*2.121+u*(x+.029),
                 t+w*.147-Y*.045,t+w*.08,t]
            b.pipe(('sleeve','graphite','warm')[k],pts,(.018,.024,.021)[k],8)
            b.disc('titanium',q,w,.039,.076,10)
            b.disc('alloy',t,w,.034,.054,8)
            b.disc('film' if k else 'ceramic',q+w*.041,w,.028,.027,8)
        b.box('titanium',end+w*.18,(.305,.079,.032),ax,.01,.008)
    b.save()

def coupling_clamps():
    b=Batch('Waists   shear keys')
    for i,(a,c) in enumerate(zip(base.BARRELS,base.BARRELS[1:])):
        m=(V(a)+V(c))*.5
        for j in range(15):
            ax=radial(tau*(j+.27*i)/15); u,v,w=ax
            p=m+w*1.327
            b.box('dark',p-w*.036,(.176,.419,.103),ax,.026,.009)
            b.box('titanium',p+w*.031,(.129,.302,.065),ax,.018,.012)
            b.disc('patch',p+w*.052,u,.063,.218,10)
            if j in (3,4,5,6,7):
                b.disc('warm',p+w*.052+u*.118,u,.039,.023,6)
                b.box('graphite',p-w*.008+Y*.24,(.247,.115,.114),ax,.016)
                b.disc('film',p+Y*.233+w*.055,w,.029,.03,6)
    b.save()

def softened(knots,tension=.29,steps=4):
    """Round corners of a stiff hose, retaining the position of both glands."""
    out=[knots[0]]
    for a,b,d in zip(knots,knots[1:],knots[2:]):
        length=min((b-a).length,(d-b).length)*tension
        q=b+(a-b).normalized()*length
        r=b+(d-b).normalized()*length
        for k in range(steps+1):
            t=k/steps
            out.append(q*(1-t)**2+b*(2*t*(1-t))+r*t*t)
    return out+[knots[-1]]

def cover_channel(b,p,ax,start,end,width,height,skin,hood=True):
    """Chamfered cover over the pressure-line tray. Slight return at each end."""
    u,v,w=ax
    r=width/2
    shape=[(-r,-.036),(-r,height*(.76 if hood else .38)),(-.74*r,height),(.74*r,height),
           (r,height*(.76 if hood else .38)),(r,-.036)]
    rise=height*.7 if hood else .023
    b.part(skin,*[[p+u*x+v*(y+rise*max(0,z/height)*sign)+w*z for x,z in shape]
                  for y,sign in ((start,1),(end,-1))])
    for x in (-r,r):
        b.box('titanium',p+u*x+v*((start+end)/2)+w*.011,
              (.044,end-start,.039),ax,.01,.004)

def watch_panel():
    """Dry-break pair and interlock lead from a service well to a thermal tray.
    This upper bundle is distinct from the inspection-grip route underneath."""
    c=V(base.BARRELS[0])
    b=Batch('Watch   exchanger leads')
    a=radians(18)
    ax=radial(a); u,v,w=ax
    ap=R*cos(pi/LAYOUTS[0][0])
    p=c+w*(ap-.012)+v*2.35
    rx=radial(-a)
    x,y,z=rx
    end=c+z*(ap+.082)+Y*1.782
    b.box('dark',end,(.516,.573,.24),rx,.063,.015)
    b.box('patch',end+z*.116,(.459,.51,.066),rx,.047,.009)
    b.box('shield',end+z*.146,(.435,.474,.029),rx,.026,.007)
    for side in (-1,1):
        for k in (-1,1):
            b.disc('graphite',end+z*.163+x*side*.171+Y*k*.206,z,.021,.014,8)
    for j in range(2):
        angle=-j*tau/3
        seat=p+(u*cos(angle)+v*sin(angle))*.0707
        dst=end-x*.127+v*(.142-j*.132)
        # Ends enter the wells normal to the face. Slightly unequal loops give
        # enough free lead to lift and disconnect without stressing the braid.
        b.disc('titanium',seat+w*.128,w,.048,.061,12)
        b.disc('warm',seat+w*.155,w,.042,.036,6)
        b.disc('graphite',seat+w*.181,w,.032,.024,12)
        b.disc('graphite',dst+z*.17,z,.062,.035,12)
        b.disc('alloy',dst+z*.202,z,.054,.061,6)
        b.disc('sleeve',dst+z*.232,z,.039,.047,10)
        mid=c+Z*(2.414+j*.041)+Y*(2.173-j*.136)
        points=[seat+w*.184,seat+w*(.296+j*.032),
               seat+w*(.316+j*.035)+u*.143+Y*(.024-j*.074),mid-X*.182+Y*(.081-j*.072),
               mid,mid+X*.179-Y*.066,dst+z*.257-x*.113+Y*.028,
               dst+z*.281,dst+z*.247]
        b.pipe(('ceramic','patch')[j],softened(points,.439),.024+.004*j,10)
        b.disc('film',seat+w*.217,w,.031,.026,12)
        b.disc('tin',seat+w*.25,w,.028,.018,12)
        b.disc('warm',mid,X,.035,.072,12)
    # Floating lead clearance is set by a standoff on the crown.
    t=c+Y*2.112+Z*(ap+.011)
    b.box('titanium',t,(.148,.353,.066),WORLD,.026,.009)
    b.box('dark',t+Z*.096,(.069,.314,.157),WORLD,.012,.005)
    b.box('warm',t+Z*.153,(.085,.29,.038),WORLD,.009,.006)
    b.box('sleeve',t+Z*.275,(.058,.302,.026),WORLD,.006,.004)
    for e in (-1,1):
        b.disc('titanium',t+Z*.224+Y*e*.136,Z,.019,.152,8)
        b.disc('alloy',t+Z*.301+Y*e*.136,Z,.024,.013,6)
    # One obsolete identification stripe on the replacement manifold.
    for dy in (-.063,-.024):
        b.box('sleeve',end+x*.078+Y*dy+z*.163,(.111,.02,.006),rx)
    b.save()
    b=Batch('Watch   insulated supply')
    # The bulky removable cover starts at the coolant block. It becomes a flat
    # channel beside the forward bulkhead and disappears into the supply plug.
    r=c+z*ap
    cover_channel(b,r,rx,-1.847,1.62,.264,.13,'warm')
    for length in (-1.557,-.845,.426,1.245):
        b.box('titanium',r+Y*length+z*.047,(.286,.039,.185),rx,.009,.004)
        for e in (-1,1):
            b.box('patch',r+x*.163*e+Y*length+z*.012,(.087,.075,.051),rx,.015,.006)
            b.disc('dark',r+x*.177*e+Y*length+z*.041,z,.015,.014,6)
    # Warm heater return strapped beside the channel, with slack at the ends.
    points=[r-x*.181+Y*1.568+z*.094,r-x*.235+Y*1.4+z*.083,
            r-x*.219+Y*.486+z*.051,r-x*.223-Y*.857+z*.037,
            r-x*.232-Y*1.45+z*.063,r-x*.184-Y*1.735+z*.106,
            r-x*.141-Y*1.793+z*.092]
    b.pipe('sleeve',softened(points,.29),.018,8)
    for y0 in (-1.384,-.854,.417,1.24):
        b.box('dark',r+Y*y0-x*.226+z*.031,(.082,.038,.112),rx,.01)
    b.box('graphite',r-Y*1.875+z*.049,(.444,.25,.262),rx,.041,.012)
    foil_skin(b,r+z*.103,rx,-2.404,-1.923,.305,.175,SEED+2,False,'sleeve')
    b.box('titanium',r-Y*2.453+z*.06,(.367,.135,.279),rx,.026,.012)
    b.save()

def return_duct():
    """S1 sunward box channel. Paired end glands turn into a foil crossover."""
    b=Batch('Watch   underside pipe chase')
    c=V(base.BARRELS[0])
    ax=radial(radians(157)); u,v,w=ax
    p=c+w*2.226
    a=-2.422
    for j,d in enumerate((-.89,.44,1.639)):
        cover_channel(b,p,ax,a,d,.265,(.121,.106,.115)[j],('patch','warm','tin')[j],False)
        if j:
            b.box('dark',p+v*(a-.004)+w*.044,(.27,.036,.161),ax,.008,.005)
            b.box('warm',p+v*a+w*.124,(.215,.05,.017),ax,.004)
        for t in (a+.108,d-.123):
            for e in (-1,1):
                b.disc('titanium',p+u*e*.134+v*t+w*.034,w,.014,.023,8)
        a=d+.01
    # Folds and heel of a conduit terminating in a paired disconnect
    c0=p+Y*1.653
    b.box('graphite',c0+w*.042,(.338,.196,.27),ax,.03,.01)
    b.box('warm',c0+w*.109,(.312,.188,.163),ax,.021,.006)
    for side in (-1,1):
        t=c0+w*.106+u*side*.073
        b.disc('alloy',t+v*.112,Y,.064,.107,12)
        b.disc('titanium',t+v*.17,Y,.052,.068,8)
        q0=t+u*side*.104+v*.593-w*.046
        pts=[t+v*.176,t+v*.282,t+v*.405+w*.062+u*.034*side,
             q0+w*.11-Y*.033,q0+w*.063,q0-w*.044]
        b.pipe('sleeve' if side>0 else 'boot',softened(pts,.39),.032,9)
        b.disc('graphite',q0-w*.029,w,.089,.116,12)
        b.disc('titanium',q0+w*.034,w,.077,.033,6)
        b.disc('film',q0+w*.067,w,.047,.031,10)
    b.save()

def gland(b,p,d,r,tag=False):
    """Stepped strain relief on the end of a run."""
    d=d.normalized()
    b.disc('graphite',p,d,r*1.77,r*1.9,10)
    b.disc('alloy',p+d*r*.97,d,r*1.43,r*.86,6)
    b.disc('film' if tag else 'dark',p+d*r*1.73,d,r*1.203,r*.731,10)

def land(b,m,a,d,depth,width):
    ax=radial(radians(a))
    u,v,w=ax
    p=m+v*d+w*2.263
    b.box('titanium',p-w*.017,(width,depth,.188),ax,.026,.011)
    b.box('graphite',p+w*.079,(width-.032,depth*.88,.031),ax,.024,.007)
    for s in (-1,1):
        b.disc('warm',p+u*s*(width*.5-.041)+w*.098,w,.014,.021,8)
    return p+w*.093,u,w

def bonding(i,m):
    """Low-current cable fan behind the handrail bridge. Leads turn into the neck
    at different depths before fanning out at the second plug."""
    b=Batch('Waist %d   bonding and instrumentation'%(i+1))
    a0,a1=(139,143) if i==0 else (157,141)
    s,u0,w0=land(b,m,a0,-.942,.224,.407)
    t,u1,w1=land(b,m,a1,.98,.179,.466)
    for j in range(4):
        a=s+u0*((j-1.5)*.073)
        c=t+u1*((j-1.5)*.087)
        gland(b,a,w0,.019,j==2)
        gland(b,c,w1,.019)
        params=[(.69,2.445,a0-(j-1.5)*1.68),
                (.463,2.324+.036*j,a0-1.7*j),
                (.217,2.111+.031*j,a0-.67*j),
                (.00,(1.632,1.77,2.016,2.122)[j],(a0+a1)*.5+4.7-j*3.117),
                (-.292,2.016+.079*j,a1+2.-j*.33),
                (-.556,2.376+.039*j,a1+2.-j*1.61),
                (-.76,2.436+.02*j,a1+3.12-j*2.092)]
        pts=[a,a+w0*(.129+j*.009)+Y*.04]
        pts.extend(m-Y*d+radial(radians(aa))[2]*r for d,r,aa in params)
        pts.extend([c+w1*.133-Y*.017,c])
        b.pipe(('sleeve','warm','boot','titanium')[j],softened(pts,.477,5),(.009,.012,.017,.011)[j],7)
        for l in (2,6):
            b.disc('sleeve',pts[l],pts[l+1]-pts[l-1],.019,.052,8)
    b.save()

def lock_service():
    """Two tight loops at the lock, one captured by a retaining clip."""
    b=Batch('Lock   heater and return feed')
    c=V(base.BARRELS[-1])+Y*LOCK_Y
    ax=radial(radians(LOCK_ANGLE))
    u,v,w=ax
    p=c+w*(R-.041)
    a=radial(radians(157.5))
    x,y,z=a
    q=c+z*2.226+Y*1.261
    b.box('dark',q,(.412,.27,.217),a,.03,.018)
    b.box('patch',q+z*.106,(.36,.227,.039),a,.02,.008)
    for j in (0,1):
        start=q+x*(.083-j*.134)+z*.125
        d=u*.342+v*.9396926
        end=p+w*(.405+.147*j)+d*1.166
        gland(b,start,z,.029,True)
        gland(b,end,d,.032)
        pts=[start,start+z*.196,start+z*.28+Y*.039-x*.052,
             start+z*.311+Y*(.113+.014*j)-x*.235,
             end+d*.237+u*(.088+.056*j)-w*.053,end+d*.137,end]
        b.pipe('sleeve' if j else 'boot',softened(pts,.473,5),.019 if j else .025,9)
        b.disc('titanium',pts[3],pts[4]-pts[2],.032,.047,10)
        b.box('dark',end-d*.046,(.143,.174,.139),ax,.018,.006)
    b.save()

def build():
    global COL,MAT
    assert len(base.BARRELS)==len(base.HAB_MOUNTS)==N_SHELLS
    assert (V(base.CUP_BASE)-V(base.BARRELS[0])-Y*H).length<.0001
    COL=bpy.data.collections.new('HAB')
    COL['grip_ids']='3741-3768'
    COL['service_route']='South lock to north watch'
    COL['dish_axis']=(0.,0.,-1.)
    bpy.context.scene.collection.children.link(COL)
    MAT=finishes()
    for i,centre in enumerate(base.BARRELS):
        c=V(centre)
        pressure(i,c)
        shoulders(i,c)
        shields(i,c)
        stringers(i,c)
        tie(i,c)
        sockets(i,c)
        service_id(i,c)
    necks()
    cup_landing()
    watch_panel()
    return_duct()
    coupling_clamps()
    bridges()
    handholds()
    rack()
    rack_power()
    lock()
    lock_service()
    antenna()
