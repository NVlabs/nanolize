"""North Spur 17 | perimeter, old spur line and wind indicator.
Run index starts on the left gatepost, goes round the back, ends at the right.
All dimensions in metres. Geometry is batched by assembly, in world coordinates
except pivoting hardware. run_counts records individual features inside batches.

For the S1 foreground edit gates(), gate_weave() and hardware(). For the upper
left silhouette edit service_pole(), drops() and windsock(). The S2 sliver is
in mountain_return(). Mesh animation is baked into absolute keys by morph().
All noise, text and materials are native data. No handlers or runtime scripts.
"""
import bpy, math, random
import numpy as np
from mathutils import Vector as V, Matrix
from math import sin, cos, pi, exp, atan2, tau
from collections import Counter
import base

# Survey controls. Run clockwise from the west gate jamb.
SEED=170725
ICE_SEED=SEED+31
ROUND_SLEEVES=True
CHAMFER_BOXES=True
BAYS=(5,10,12,10,3)
LEAN=(1,9,22,35,39)
OLD_CAP=(0,4,17,29,37)
SLACK=(0,10,24,36,39)
WIRE_PITCH=.137
GATE_PITCH=.124
LAST_BAY=sum(BAYS)-1
NORTHEAST=sum(BAYS[:3])
CLOSE_BAYS=(0,1,LAST_BAY-1,LAST_BAY)
TORN_BAYS=(0,LAST_BAY-3,LAST_BAY-1)
SPLICE_BAYS=(0,1,LAST_BAY-3,LAST_BAY)
HINGE_Z=(.32,.87,1.46,1.775)
STILE_TIES=8
SIGN_CHIPS=(112,49)
MARKER_RIBBONS=((.474,.047,29),(.189,.032,16))

CHAIN_COUNT=(21,21)
HANGING_LINKS=11
# The pattern uses 32 divisions around the mouth (one eyelet every four).
SOCK_ROWS, SOCK_COLS = 48,32
SOCK_LENGTH=1.73
BANDS=(.1875,.35417,.5625,.70833)
GORE_EDGES=(1,7,12,19,25,29)
TAIL_SLITS=(2,7,12,17,21,26,30)
FRAY_EDGES=(7,12,17,18,21,26,30)
THREADS_PER_EDGE=3
SOCK_PRESSURE=(.90,1.,.86)
SOCK_PULSE_WIDTHS=(12.5,13.7,10.6)
FABRIC_KEY_STEP=2
LINE_KEY_STEP=4

# Crossarms are (height, low end, high end, standoff, ceramic positions).
FEEDS=3
WOOD_CHECKS=65
PEGS_Z=(2.5,2.92,3.49,3.922,4.37,4.76,5.166)
ARM_TABLE=(
    (6.486,-1.097,1.12,-.169,(-.931,-.237,.439,.953)),
    (5.97,-1.212,.546,-.168,(-1.04,-.645,-.299,.361)),
    (5.464,-1.714,.097,.161,(-1.54,-1.181,-.834)))
BAND_HEIGHTS=(.94,1.53,2.04,2.35,2.73,3.18,3.68,4.07,4.47,4.61,4.971,5.32,5.51,5.97,6.47)

H=base.FENCE_H
PX,PY=base.POLE[:2]
Z=V((0,0,1))
X=V((1,0,0))
Y=V((0,1,0))
M={}
run_counts=Counter()

def count(label,n=1):
    run_counts[label]+=n

def stock(key, rgb, metal=0., rough=.51, finish=None, scale=9., bump=.0014, stretch=(1,1,1)):
    mat=bpy.data.materials.new('FENCE_'+key)
    M[key]=mat
    mat.diffuse_color=(*rgb,1)
    mat.use_nodes=True
    nt=mat.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=(*rgb,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    def node(kind,x,y):
        a=nt.nodes.new('ShaderNode'+kind)
        a.location=x,y
        return a
    if finish:
        tex=node('TexCoord',-1060,60)
        mult=node('VectorMath',-865,60)
        mult.operation='MULTIPLY'
        mult.inputs[1].default_value=stretch
        nt.links.new(tex.outputs['Generated' if key in ('nylon','salt','seam','thread') else 'Object'],mult.inputs[0])
        n=node('TexNoise',-640,80)
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=4.
        n.inputs['Roughness'].default_value=.68
        nt.links.new(mult.outputs[0],n.inputs[0])
        ramp=node('ValToRGB',-395,100)
        for k,col,t in zip(ramp.color_ramp.elements,(rgb,finish),(.33,.665)):
            k.color=(*col,1)
            k.position=t
        nt.links.new(n.outputs[0],ramp.inputs[0])
        nt.links.new(ramp.outputs[0],p.inputs['Base Color'])
        ra=node('MapRange',-365,-165)
        ra.inputs[3].default_value=min(1,rough+.28)
        ra.inputs[4].default_value=max(.08,rough-.28)
        nt.links.new(n.outputs[0],ra.inputs[0])
        nt.links.new(ra.outputs[0],p.inputs['Roughness'])
        if bump:
            b=node('Bump',-100,-270)
            b.inputs['Strength'].default_value=.51
            b.inputs['Distance'].default_value=bump
            nt.links.new(n.outputs[0],b.inputs['Height'])
            nt.links.new(b.outputs[0],p.inputs['Normal'])
    return p

def weather(key,threshold):
    """Crust blooms first on windward and upper faces. The exposed base
    material still has its own grain below the granular white outer layer."""
    nt=M[key].node_tree
    p=nt.nodes.get('Principled BSDF')
    def put(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def val(v,s):
        if isinstance(v,float) or isinstance(v,tuple):s.default_value=v
        else:nt.links.new(v,s)
    def op(kind,a,b,x,y,limit=False):
        n=put('Math',x,y)
        n.operation=kind; n.use_clamp=limit
        val(a,n.inputs[0]);val(b,n.inputs[1])
        return n.outputs[0]
    def source(what):
        s=p.inputs[what]
        return s.links[0].from_socket if s.is_linked else s.default_value
    geom=put('NewGeometry',-2160,840)
    aim=put('VectorMath',-1950,660)
    aim.operation='DOT_PRODUCT'
    val(geom.outputs['Normal'],aim.inputs[0])
    val((-.835,-.236,.81),aim.inputs[1])
    fac=op('MULTIPLY',aim.outputs['Value'],.269,-1670,657)
    pattern=put('TexNoise',-1930,970)
    val(geom.outputs['Position'],pattern.inputs[0])
    pattern.inputs['Scale'].default_value=7.1
    pattern.inputs['Detail'].default_value=4.
    pattern.inputs['Roughness'].default_value=.779
    dust=put('TexNoise',-1940,1330)
    val(geom.outputs['Position'],dust.inputs[0])
    dust.inputs['Scale'].default_value=119.
    dust.inputs['Detail'].default_value=2.
    grain=op('MULTIPLY',dust.outputs[0],.566,-1670,1250)
    m=op('ADD',pattern.outputs[0],grain,-1450,1030)
    m=op('ADD',m,fac,-1250,840)
    m=op('SUBTRACT',m,threshold,-1060,830)
    m=op('MULTIPLY',m,16.,-864,830,True)
    mix=put('MixRGB',-254,682)
    val(m,mix.inputs[0]);val(source('Base Color'),mix.inputs[1])
    val((*base.SNOW_RGB,1.),mix.inputs[2])
    val(mix.outputs[0],p.inputs['Base Color'])
    if source('Metallic'):
        clean=op('SUBTRACT',1.,m,-649,901)
        metallic=op('MULTIPLY',clean,source('Metallic'),-411,920)
        val(metallic,p.inputs['Metallic'])
    rough=op('ADD',source('Roughness'),op('MULTIPLY',m,.223,-660,579),-449,470,True)
    val(rough,p.inputs['Roughness'])
    relief=put('Bump',-27,927)
    relief.inputs['Distance'].default_value=.0024
    relief.inputs['Strength'].default_value=.53
    val(m,relief.inputs['Height'])
    if p.inputs['Normal'].is_linked:val(source('Normal'),relief.inputs['Normal'])
    val(relief.outputs[0],p.inputs['Normal'])

def woven_nylon(name):
    """Stable pattern coordinates live on the cut pieces, even at full collapse.
    Dust streaks down the warp and an extra lobe catches backlight through nylon."""
    nt=M[name].node_tree
    p=nt.nodes.get('Principled BSDF')
    nt.nodes.remove(next(n for n in nt.nodes if n.type=='TEX_COORD'))
    fabric=nt.nodes.new('ShaderNodeAttribute')
    fabric.attribute_name='FENCE_pattern'
    fabric.location=(-1380,10)
    coords=fabric.outputs['Vector']
    mapping=next(n for n in nt.nodes if n.type=='VECT_MATH')
    nt.links.new(coords,mapping.inputs[0])
    # Faint longitudinal scuffing from repeated inflation
    mult=nt.nodes.new('ShaderNodeVectorMath')
    mult.operation='MULTIPLY'
    mult.inputs[1].default_value=(.14,1.,1.)
    mult.location=(-1100,598)
    nt.links.new(coords,mult.inputs[0])
    n=nt.nodes.new('ShaderNodeTexNoise')
    n.inputs['Scale'].default_value=74.
    n.inputs['Detail'].default_value=3.
    n.inputs['Roughness'].default_value=.65
    nt.links.new(mult.outputs[0],n.inputs[0])
    n.location=(-850,589)
    dust=nt.nodes.new('ShaderNodeValToRGB')
    dust.location=(-597,606)
    nt.links.new(n.outputs[0],dust.inputs[0])
    ramp=dust.color_ramp.elements
    ramp[0].position=.564
    ramp[1].position=.719
    ramp[1].color=(.64,.64,.64,1.)
    blend=nt.nodes.new('ShaderNodeMixRGB')
    blend.location=(-313,560)
    blend.inputs[2].default_value=(.129,.054,.017,1.)
    nt.links.new(dust.outputs[0],blend.inputs[0])
    nt.links.new(p.inputs['Base Color'].links[0].from_socket,blend.inputs[1])
    nt.links.new(blend.outputs[0],p.inputs['Base Color'])
    if name!='seam':
        output=nt.nodes.get('Material Output')
        sheet=nt.nodes.new('ShaderNodeBsdfTranslucent')
        sheet.location=(12,567)
        nt.links.new(blend.outputs[0],sheet.inputs[0])
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.location=(377,274)
        output.location=(644,148)
        mix.inputs[0].default_value=.127
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(sheet.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],output.inputs['Surface'])

def needlework(b):
    # Doubled twill at the bridle. The ring is rigid and shares the rotating yoke.
    for j in range(8):
        th=j*tau/8.
        for i in range(4):
            u=i*.012
            a=.112-.009*i
            face_patch(b,[(u,th-a,.0044),(u,th+a,.0044),(u+.012,th+a-.009,.0046),(u+.012,th-a+.009,.0046)],'seam')
        count('windsock reinforcing tabs')
    # Overlaid bias patch on the upstream colour break. Corner partly lifted.
    for j in range(7):
        t=j*.012+.377
        for k in range(6):
            a=2.916+k*.082+j*.023
            extra=.0028+.00135*max(0,j-4)*max(0,k-3)
            face_patch(b,[(t,a,.0039),(t,a+.082,.0039),(t+.012,a+.105,extra),(t+.012,a+.023,.0039)],'patch')
    count('windsock field repairs')
    for j in range(17):
        t=.379+j*.0047
        for a in (2.944,3.38):
            v=a+.16*j/17
            face_patch(b,[(t,v,.0062),(t+.00224,v,.0062),(t+.0023,v+.017,.0062),(t,v+.015,.0062)],'salt')
    # A heavy-edged seam and contrasting lock stitches either side of the mouth.
    t=.037
    for j in range(88):
        a=tau*j/88.
        face_patch(b,[(t,a,.0039),(t,a+.042,.0042),(t+.0016,a+.042,.0042),(t+.0017,a,.004)],'thread')
    for band in BANDS:
        for j in range(59):
            a=tau*j/59
            t=band+(.0073 if band in (BANDS[0],BANDS[2]) else -.0086)
            face_patch(b,[(t,a,.002),(t,a+.048,.0037),(t+.0015,a+.051,.0031),(t+.0015,a,.0029)],'thread')
    # A second, newer repair. Differently angled, ochre sail tape with
    # two rows of lock stitching. Coordinates stay with the original gores.
    def patch(u,v,h):
        return (.768+.092*u+.012*v, 2.684+.839*v-.255*u, h)
    for i in range(8):
        for j in range(7):
            u=i/8;v=j/7
            face_patch(b,[patch(u,v,.0054),patch(u,v+1/7,.0053),patch(u+.125,v+1/7,.006),
                          patch(u+.125,v,.0048+.0002*i)],'twill')
    for i in range(12):
        for j in (.06,.916):
            u=i/12
            face_patch(b,[patch(u,j,.0081),patch(u,j+.027,.0084),
                          patch(u+.043,j+.027,.0085),patch(u+.046,j,.0081)],'salt')
    count('windsock field repairs')
    # The old turned-under edge now survives only on the separate tabs.
    rows=[]
    for k in range(SOCK_COLS):
        th=tau*k/SOCK_COLS
        rows.append([(1.,th,0),(.997,th,-.0047),(.972,th,-.004),(.975,th,0)])
    for k in range(SOCK_COLS):
        if k not in TAIL_SLITS:
            b.strip([rows[k],rows[(k+1)%SOCK_COLS]],'seam',False,True)

def surfaces():
    stock('zinc',(.154,.17,.186),.68,.40,(.375,.39,.378),34,.0014,(1,1,.36))
    stock('scale',(.102,.033,.008),.23,.66,(.392,.098,.014),44,.0023)
    stock('wire',(.136,.142,.155),.49,.42,(.417,.471,.445),8,0)
    stock('brite',(.435,.449,.49),.67,.306,(.814,.791,.722),28,.0006)
    stock('ox',(.082,.089,.087),.42,.49,(.303,.282,.259),21)
    stock('lacquer',(.051,.059,.036),.34,.47,(.154,.19,.122),30)
    stock('rust',(.189,.056,.015),.10,.63,(.781,.261,.046),32,.002)
    stock('tar',(.013,.015,.021),.035,.48,(.078,.071,.065),18)
    stock('lead',(.029,.032,.042),.19,.43,(.057,.063,.074),11,.0009)
    stock('grout',(.144,.128,.104),.01,.76,(.341,.323,.28),31,.006)
    stock('bared',(.097,.049,.027),0,.67,(.574,.388,.212),28,.003,(1,1,.164))
    stock('serge',(.024,.071,.093),.06,.46,(.073,.35,.382),43,.001)
    stock('ivory',(.282,.248,.177),.06,.233,(.616,.604,.481),13,.001)
    stock('grain',(.042,.026,.02),0,.69,(.283,.18,.118),43,.007,(1,1,.083))
    stock('crossgrain',(.061,.035,.026),0,.66,(.32,.22,.142),15,.003,(1,.08,1))
    stock('sawn',(.061,.035,.026),0,.66,(.32,.22,.142),15,.003,(.08,1,1))
    stock('snow',base.CRUST_RGB,0,.79,base.SNOW_RGB,38,.005)
    stock('ice',(.276,.344,.407),.05,.22,(.687,.737,.763),25,.002)
    stock('porcelain',(.073,.128,.118),.07,.19,(.235,.393,.31),7)
    stock('glaze',(.08,.036,.022),.06,.225,(.306,.154,.077))
    stock('worn_web',(.189,.063,.019),0,.68,(.599,.178,.044),21,.001)
    stock('test_card',(.351,.237,.04),.02,.59,(.942,.751,.183),27,.0013)
    stock('undercoat',(.137,.193,.166),.18,.58,(.453,.555,.448),37,.0019)
    stock('copper',(.094,.041,.02),.56,.39,(.324,.153,.055),44,.0012)
    stock('web',(.498,.243,.025),0,.58,(.895,.592,.128),27,.001)
    stock('tape',(.64,.124,.018),.05,.39,(.965,.472,.102),23)
    stock('red',(.342,.012,.011),.1,.34,(.681,.041,.018),29,.00035)
    stock('gold',(.294,.172,.052),.512,.349,(.815,.601,.224),24)
    stock('enamel',(.558,.507,.393),.12,.44,(.823,.785,.668),37,.0008)
    stock('yellow',(.43,.217,.017),.08,.46,(.92,.691,.106),12)
    stock('ink',(.014,.019,.023),.04,.55)
    stock('thread',(.454,.347,.225),0,.64)
    # Original red-oxide cloth has bleached in the sun. Both later
    # patches have kept more of their dye than the exposed ripstop.

    for name,c,d in [('nylon',(.484,.073,.038),(.817,.177,.082)),
                     ('patch',(.259,.025,.012),(.616,.090,.031)),
                     ('twill',(.612,.147,.041),(.975,.309,.091)),
                     ('salt',(.329,.302,.268),(.665,.651,.602)),
                     ('seam',(.223,.034,.014),(.569,.092,.046))]:
        p=stock(name,c,0,.64,d,19,.0012,(.59,1,1))
        p.inputs['Sheen Weight'].default_value=.18
        woven_nylon(name)

    for key,level in (('undercoat',1.011),('zinc',.981),('ox',.991),('lacquer',.965),('grain',1.018),
                      ('sawn',.958),('crossgrain',.97),('glaze',1.016),('porcelain',1.020),('ivory',1.02)):
        weather(key,level)
    M['ice'].node_tree.nodes.get('Principled BSDF').inputs['IOR'].default_value=base.ICE_IOR

def rim_width(key):
    return .003 if key in ('crossgrain','sawn','grain') else .0022

class Batch:
    """One mesh per rigid or deforming assembly, using material indices per face.
    strip() connects equal-size cross sections in order. Supply right-handed
    rings around the direction of travel. A closed path joins last to first.
    """
    def __init__(self,name):
        self.name='FENCE_'+name
        self.v=[]; self.f=[]; self.slots={}; self.ids=[]; self.smooth=[]
    def face(self,ids,mat,smooth=False):
        self.f.append(ids)
        self.ids.append(self.slots.setdefault(mat,len(self.slots)))
        self.smooth.append(smooth)
    def make(self,pivot=None):
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v if pivot is None else [V(v)-pivot for v in self.v], [],self.f)
        for mat in self.slots:
            me.materials.append(M[mat])
        me.polygons.foreach_set('material_index',self.ids)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        group.objects.link(ob)
        if pivot is not None:
            ob.location=pivot
        return ob
    def strip(self,rings,mat,caps=False,smooth=True,closed=False):
        n=len(rings[0])
        j=len(self.v)
        for row in rings:
            self.v.extend(row)
        if caps:
            self.face(tuple(reversed(range(j,j+n))),mat)
            self.face(tuple(range(len(self.v)-n,len(self.v))),mat)
        for i in range(len(rings)-1+int(closed)):
            a=j+i*n
            b=j+((i+1)%len(rings))*n
            for k in range(n):
                l=(k+1)%n
                self.face((a+k,a+l,b+l,b+k),mat,smooth)
    def rod(self,p,q,r,mat='zinc',n=8,r2=None,caps=True,smooth=True):
        p,q=V(p),V(q)
        d=(q-p).normalized()
        u=d.orthogonal().normalized()
        v=d.cross(u)
        unit=[cos(t*tau/n)*u+sin(t*tau/n)*v for t in range(n)]
        # Two narrow lathed chamfers keep the sleeve edges legible in silhouette.
        if (ROUND_SLEEVES and r2 is None and r>=.045 and n>=9 and caps and close_ice(p) and p.z>.41
                and (q-p).length>.013 and mat in ('brite','ox','lacquer','zinc','gold','tar')):
            width=min(.0035,r*.084)
            self.strip([[c+s*w for w in unit] for c,s in (
                (p,r-width),(p+d*width,r),(q-d*width,r),(q,r-width))],mat,True,smooth)
            # Leave the chamfer junctions crisp, smooth only around the barrel.
            self.smooth[-3*n:-2*n]=[False]*n
            self.smooth[-n:]=[False]*n
        else:
            self.strip([[p+r*w for w in unit],[q+(r if r2 is None else r2)*w for w in unit]],mat,caps,smooth)
    def pipe(self,path,r,mat='zinc',n=6,loop=False):
        self.strip(tuberings(path,r,n,loop),mat,False,True,loop)
    def box(self,p,size,mat='zinc',rot=None,cut=0):
        a,b,c=[s*.5 for s in size]
        xy=[(-a,-b),(a,-b),(a,b),(-a,b)]
        if cut:
            t=min(a*.93,b*.93,cut)
            xy=[(-a+t,-b),(a-t,-b),(a,-b+t),(a,b-t),(a-t,b),(-a+t,b),(-a,b-t),(-a,-b+t)]
        levels=[(-c,0.),(c,0.)]
        if CHAMFER_BOXES and cut and min(a,b,c)>.009 and close_ice(V(p)):
            rim=min(c*.29,a*.2,b*.2,.003,rim_width(mat))
            levels=[(-c,rim),(-c+rim,0.),(c-rim,0.),(c,rim)]
        def place(x,y,z,w):
            point=V((x*(1-w/a),y*(1-w/b),z))
            return V(p)+(rot@point if rot else point)
        self.strip([[place(x,y,z,w) for x,y in xy] for z,w in levels],mat,True,False)
    def beam(self,p,q,w,h,mat='zinc',cut=.002):
        d=V(q)-V(p)
        self.box((V(p)+V(q))*.5,(w,h,d.length),mat,d.to_track_quat('Z','Y').to_matrix(),cut)
    def plate(self,pts,depth,mat):
        self.strip([pts,[p+depth for p in pts]],mat,True,False)

def tuberings(path,r,n=6,loop=False):
    path=list(map(V,path))
    out=[]
    for i,p in enumerate(path):
        d=(path[(i+1)%len(path) if loop else min(i+1,len(path)-1)]-path[i-1 if loop else max(0,i-1)]).normalized()
        u=d.orthogonal().normalized() if not i else (u-u.dot(d)*d).normalized()
        v=d.cross(u)
        out.append([p+r*(cos(t*tau/n)*u+sin(t*tau/n)*v) for t in range(n)])
    return out

def gust(f):
    return sum(a*exp(-((f-t)/w)**2) for t,w,a in zip(base.GUSTS,(10.,8.7,6.4),(.84,1.,.79)))

def nodules(b,p,r,wide=1.,mat='snow'):
    rows=[]
    for height,spread in ((-.49,.43),(.04,1.),(.61,.73),(.89,.36)):
        c=p+Z*height*r-X*r*.22*height
        rows.append([c+(X*cos(a)*wide+Y*sin(a))*r*spread*ice_rng.uniform(.62,1.27)
                     +Z*r*ice_rng.uniform(-.145,.148) for a in (0,1.12,2.47,3.86,5.09)])
    b.strip(rows if close_ice(p) and r>.014 else rows[:3],mat,True)

def close_ice(p):
    return p.y<-7.55 and (-5.14<p.x<-2 or 5.68<p.x<8.23)

def icicle(b,p,r,length):
    # A slight bend, bulb on the root and a frozen drip at the end.
    rows=[]
    off=X*ice_rng.uniform(-.09,.136)+Y*ice_rng.uniform(-.082,.043)
    for t,scale in ((1.,.187),(.925,.224),(.497,.41),(.153,.882),(0.,1.15)):
        c=p+t*length*(off-Z)
        rows.append([c+(X*cos(a)+Y*sin(a))*r*scale*ice_rng.uniform(.755,1.172)
                     for a in (0,1.24,2.46,3.89,4.91)])
    if not close_ice(p) or r<.012:
        rows=[[row[i] for i in (0,1,3,4)] for row in (rows[0],rows[2],rows[3],rows[4])]
    b.strip(rows,'ice',True)
    count('glaze icicles')

def ledge(b,p,q,r,steps=9):
    """Blown-up windrow with lopsided soft shoulders, tapered at either end."""
    p,q=V(p),V(q)
    d=Z.cross(q-p).normalized()
    rows=[]
    for i in range(steps+1):
        t=i/steps
        k=(.33+.72*sin(pi*t)**.56)*rng.uniform(.826,1.09)
        c=p.lerp(q,t)+d*r*rng.uniform(-.102,.133)
        rows.append([c+r*k*(d*x+Z*z*rng.uniform(.86,1.13)) for x,z in
                     ((-.86,-.31),(.79,-.31),(1.04,.14),(.66,.72),(-.09,1.01),(-.75,.61),(-1,.07))])
    if not close_ice(p) and not close_ice(q):
        # Simplify the reverse side of the distant snow cap.
        far=[row for i,row in enumerate(rows) if i%2==0 or i==steps]
        b.strip([[row[j] for j in (0,1,2,4,6)] for row in far],'snow',True)
    else:b.strip(rows,'snow',True)
    if steps>=9:
        for i,row in enumerate(rows):
            if close_ice(row[0]) and ice_rng.random()<.37 and r>.024:
                c=row[2 if d.y<0 else -1]
                k=ice_rng.uniform(.24,.55)
                nodules(b,c,r*k,ice_rng.uniform(.81,1.87))
                if ice_rng.random()<.37:
                    icicle(b,c,r*k*.61,ice_rng.uniform(.74,2.697)*r)
    count('ledges of caked snow')

def tuft(b,p,r):
    p=V(p)
    length=r*rng.uniform(1.6,3.8)
    if close_ice(p) and r>.013:
        nodules(b,p,r,ice_rng.uniform(.86,1.385))
        icicle(b,p-Y*.23*r,r*.48,length)
    else:
        b.rod(p-Z*.22*r,p+Z*r-X*r*.29,r,'snow',5,r*.42)
        b.rod(p+X*.27*r,p-Z*length,.52*r,'ice',5,.08*r,False)
    count('ice tufts')

def wind_rime(b,start,top,r,width,level):
    """A contact skirt wraps a strip of a pipe. The ragged tips face the wind."""
    n=max(5,int((top-start).length/.027))
    rot=pi+ice_rng.uniform(.13,.8)
    rows=[]
    for i in range(n+1):
        t=i/n
        f=sin(t*pi)**.39
        strength=level*ice_rng.uniform(.33,1.19)*f
        a=rot+.157*sin(5.3*t)+ice_rng.uniform(-.094,.09)
        row=[]
        for da,dr in ((-1,-.008),(-1,0),(-.67,.6),(-.23,.957),(.03,1.),(.51,.65),(.94,.05),(.954,-.008)):
            angle=a+width*da*(.24+f)*ice_rng.uniform(.75,1.18)
            extent=r+(dr if dr<0 else dr*strength*ice_rng.uniform(.64,1.24))
            row.append(start.lerp(top,t)+V((cos(angle),sin(angle),0))*extent+Z*ice_rng.uniform(-.008,.008))
        rows.append(row)
        if i%3==2:nodules(b,row[4],max(.003,strength*.41),ice_rng.uniform(.8,1.59))
    b.strip(rows,'snow',True)
    count('windward rime patches')

def hung(a,b,depth,side=0,steps=6):
    return [a.lerp(b,i/steps)+4*i*(steps-i)/steps**2*(X*side-Z*depth) for i in range(steps+1)]

def post_centres():
    xl,xr=base.FENCE_X
    yf,yb=base.FENCE_Y
    corners=[(base.GATE[0],yf),(xl,yf),(xl,yb),(xr,yb),(xr,yf),(base.GATE[1],yf)]
    count('perimeter runs',4)
    points=[]
    for (x,y),(u,v),n in zip(corners,corners[1:],BAYS):
        for j in range(n):
            t=(j+rng.uniform(-.082,.082))/n if j else 0.
            points.append((x+(u-x)*t,y+(v-y)*t))
    return points+[corners[-1]]

def fence_post(b,i,x,y,last):
    gate=i in (0,last)
    near=gate or i in (1,last-1)
    root=V((x,y,base.grade(x,y)))
    lean=V((rng.uniform(-.028,.028),rng.uniform(-.027,.027),0))
    if gate: lean*=.21
    if i in LEAN:
        count('leaning posts')
        lean+=V((.091*(-1)**i,.066*(-1)**(i//2),0))
    top=root+Z*(H+rng.uniform(-.024,.024))+lean
    r=.077 if gate else (.055 if i in (5,15,27,37) else .041)
    n=16 if near else 6
    b.rod(root-Z*.29,top+.055*Z,r,'zinc',n)
    count('galvanized posts')
    if near:
        for lo,hi,w,d in [(.91,1.,.54,.023),(.52,.72,.48,.03),(.24,.452,.71,.043)]:
            wind_rime(b,root.lerp(top,lo),root.lerp(top,hi),r,w,d)

    for h in (.205,H-.015):
        c=root.lerp(top,h/H)
        b.rod(c-Z*.03,c+Z*.03,r+.008,'ox' if i%4==1 else 'brite',n,caps=near)
    if i in OLD_CAP:
        b.rod(top+.036*Z,top+.094*Z,r+.014,'rust' if i%2 else 'ox',n)
        count('mismatched post caps')
    else:
        b.rod(top+.045*Z,top+.108*Z,r+.007,'zinc',n,r*.49)
    ledge(b,top-X*r+Z*.091,top+X*r+Z*.09,r*1.16,5)
    if i%3 or gate: tuft(b,top-X*r+Z*.071,r*.61)
    normal=-Y if y==base.FENCE_Y[0] else (Y if y==base.FENCE_Y[1] else X if x>0 else -X)
    arm=normal*rng.uniform(.177,.24)+Z*rng.uniform(.326,.402)
    b.beam(top,top+arm,.043,.038,'ox' if i%4 else 'zinc',0)
    count('angled security arms')
    for t in (.49,.95):
        b.rod(top+t*arm-Z*.014,top+t*arm+Z*.014,.033,'brite',6 if near else 5,caps=near)
    return root,top,arm

def caught_snow(b,p,q,s,k):
    """A small wedge of snow bridged between two adjacent wire bends."""
    d1=q-p; d2=s-p
    reach=k.uniform(.51,1.)
    v=k.uniform(.29,.91)
    body=p+(d1*reach+d2*v)*.30
    bow=Y*k.uniform(.009,.031)
    ring=[p-.075*d1-.079*d2,p+d1*reach*.47-Y*.004,p+d1*reach,
          p+d1*reach*.62+d2*v*.32,body+(d1+d2)*k.uniform(.048,.247),
          p+d2*v*.74+d1*reach*.21,p+d2*v,p+d2*v*.51]
    a=len(b.v)
    b.v.extend([t+Y*k.uniform(-.004,.004) for t in ring]+[body-bow,body+bow*.69])
    for i in range(8):
        b.face((a+(i+1)%8,a+i,a+8),'snow',True)
        b.face((a+i,a+(i+1)%8,a+9),'ice' if i==5 else 'snow',True)
    if k.random()<.48:
        h=k.uniform(.018,.072)
        b.rod(p+Z*.009,p-Z*h+X*h*k.uniform(-.1,.17),k.uniform(.007,.014),'ice',5,.0013)
    # Break the silhouette with small, wind-combed granular growths.
    g=random.Random(int(838*abs(p.x)+498*p.z))
    for i in range(g.randint(1,4)):
        r=g.uniform(.005,.014)
        a=body.lerp(g.choice(ring),g.uniform(.04,.93))-bow*.23
        b.rod(a,a-X*r*g.uniform(.65,1.6)-Y*.53*r+Z*r*g.uniform(-.71,1.23),
              r,'snow',5,.47*r)
    count('bridged wire pockets')

def turnback(b,root,direction,sign):
    """Bent, bare ends on either side of the broken seam."""
    d=direction.normalized()
    side=d.cross(Y).normalized()*sign
    q=root-Y*.006
    b.pipe([root,q+d*.015,q+d*.022+side*.011,q+d*.018+side*.028,
            q+d*.004+side*.031,q-d*.006+side*.023],.0035,'brite',4)
    b.rod(q-d*.005+side*.023,q-d*.015+side*.021,.004,'scale',4,.0021)
    count('curled mesh ends')

def battered_edge(b,loc,U,N,W):
    """Bared aluminium with scallops of surviving red and chalky primer."""
    k=random.Random(742)
    for j in range(41):
        x=-.296+k.uniform(.001,.014)
        depth=k.uniform(.0066,.0076)
        z=k.uniform(-.17,.175)
        w=k.uniform(.003,.027)
        h=k.uniform(.004,.025)
        a=loc(x,z,depth)
        face_patch(b,[a,a+U*w*.21-W*h,a+U*w*.43-W*h*.33,a+U*w,
                      a+U*w*.69+W*h*.13,a+U*w*.53+W*h*.74,a+W*h*.22],
                  k.choice(('zinc','scale','brite','enamel','rust')))
    # One pronounced stain each side, with hairline branches.
    for j,(x,run,drift) in enumerate(((-.268,.244,.006),(-.252,.117,.012),(.279,.206,-.003))):
        for n in range(3):
            w=(.007 if n==0 else .0026)*k.uniform(.73,1.23)
            u=x+.004*n
            h=run*(1.-n*.121)
            z=.158
            for i in range(9):
                t=(i+1)/9
                v=x+drift*t+k.uniform(-.003,.003)+n*.004
                r=(1.-.26*t)*w
                face_patch(b,[loc(u-w,z,.0075+n*.00013),loc(v-r,.158-h*t,.0075+n*.00013),
                              loc(v+r,.158-h*t,.0075+n*.00013),loc(u+w,z,.0075+n*.00013)],
                           ('rust','scale','copper')[n])
                w=r; u=v; z=.158-h*t
        count('enamel rust streaks')

def safety_reflector(b,c,side):
    """Cracked roadside marker riveted onto the inclined gate arm."""
    o=c-Y*.057
    b.rod(c,o,.023,'ox',8)
    b.box(o,(.078,.029,.113),'zinc',cut=.007)
    b.box(o-Y*.017,(.061,.008,.095),'tar',cut=.003)
    b.box(o-Y*.022,(.052,.005,.082),'red' if side==1 else 'scale')
    k=random.Random(333+side)
    for j in range(8):
        d=k.uniform(-.021,-.012)
        a=o-Y*.025+Z*(.036-j*.01)
        t=k.uniform(.004,.025)
        b.rod(a+X*d,a+X*t,.0033,'tape' if j<3 and side==1 else 'red' if j<6 else 'ox',4)
    for h in (-.049,.049):
        a=o-Y*.02+Z*h
        b.rod(a,a-Y*.008,.006,'brite',6)
    count('cracked marker plates')


def frost_spur(b,a,q,k,r):
    """Granular wind lip on a short section of a wire. Sink the root in steel."""
    d=(q-a).normalized()
    w=d.cross(-Y).normalized()
    if w.z<0:w=-w
    h=d.cross(w)
    rows=[]
    for t,width in ((-.084,.22),(.096,.98),(.42,.84),(.81,.44),(1.,.095)):
        o=a.lerp(q,t)
        rows.append([o+k.uniform(.74,1.34)*width*r*(w*v+h*u)
                    for u,v in ((-.67,-.19),(.41,-.28),(.72,.32),(-.12,1.19),(-.72,.51))])
    b.strip(rows,'snow' if r>.009 else 'ice')
    # Irregular tiny lee lobes break the tapered profile.
    if r>.012:
        p=rows[2][3]
        b.rod(a.lerp(q,.24),p+w*.86*r+X*r*.47,.79*r,'snow',4,.31*r)
    if k.random()<.47:
        p=a.lerp(q,.156)
        b.rod(p,p-X*.65*r-Z*k.uniform(1.2,3.7)*r,r*.83,'ice',5,r*.115,False)
    count('rimy wire ridges')

def mend(b,a,q,k):
    """Soft tie-wire repairs with squeezed ferrules and splayed cut-offs."""
    d=(q-a).normalized()
    p=a.lerp(q,.49)-Y*.017
    b.pipe([a,p,q],.0046,'copper',4)
    b.rod(a.lerp(p,.44),a.lerp(p,.93),.0094,k.choice(('gold','brite','tape')),7,.0085)
    b.rod(a.lerp(p,.48),a.lerp(p,.61),.0101,'scale',6)
    axis=d.cross(Y)
    path=[a+(.012*(cos(t)*Y+sin(t)*axis)+d*.0011*t) for t in np.linspace(0,8.94,10)]
    b.pipe(path+[path[-1]+Z*.034+X*k.uniform(-.055,.018)-Y*.019],.0038,'brite',4)
    count('replacement wire splices')

def gate_weave(b,bl,br,tl,tr):
    """Front leaves expose the wire turns. Interlock successive helices by
    crossing on opposite sides of the bend. Rime accumulates in the knuckles."""
    count('mesh panels')
    w=(br-bl).length
    h=(tl-bl).length
    nx=round(w*2/GATE_PITCH)
    nz=round(h*2/GATE_PITCH)
    dx=w/nx; dz=h/nz
    west=br.x<bl.x
    k0=random.Random(516+int(west))
    tear_j=round(nx*(.332 if west else .184))
    tear_k=round(nz*(.604 if west else .541))
    tx=dx*(tear_j+.5); tz=dz*tear_k
    count('mesh bulges',3)
    def point(x,z,depth=0):
        u=x/w; v=z/h
        bend=sin(v*pi)*sin(u*pi)
        gouge=exp(-((x-tx)**2/.024+(z-tz)**2/.022))
        bow=.043*bend*sin(v*4.7)+.008*sin(9*u+8*v)*sin(v*pi)
        # Pull a few diamonds downward and flare out the cut ends by the hinge.
        bow+=.074*gouge+.013*bend*cos(20*u+14*v)
        bow-=bend*(.088*exp(-((x-.73)**2/.099+(z-1.22)**2/.137))
                   +.123*exp(-((x-1.28)**2/.134+(z-.74)**2/.083))
                   +.086*exp(-((x-.47)**2/.118+(z-.51)**2/.079)))
        x+=.006*bend*sin(34*v+17*u)+gouge*.61*(x-tx)
        z+=.022*bend*cos(22*u+4*v)+gouge*((z-tz)*.42-.039)
        return bl.lerp(br,x/w).lerp(tl.lerp(tr,x/w),z/h)-Y*(depth+bow)
    def join(j,k):
        return point((j+.5+.5*(-1)**(j+k))*dx,k*dz)
    ice=[]
    for j in range(nx):
        path=[]
        metal=rng.choice(('wire','wire','wire','zinc'))
        r=rng.uniform(.00221,.00287)
        for k in range(nz+1):
            sign=1 if (j+k)%2==0 else -1
            x=dx*(j+.5+.5*sign)
            z=k*dz
            if abs(j-tear_j)<=1 and k==tear_k:
                path.extend([point(x-dx*sign*.55,z-.028,.034),point(x-dx*sign*.91,z-.045,.062)])
                b.pipe(path,r,metal,4)
                turnback(b,path[-1],path[-1]-path[-2],sign)
                path=[point(x-dx*sign*.74,z+.056,.064),point(x-dx*sign*.47,z+.039,.034)]
                turnback(b,path[0],path[0]-path[1],-sign)
                count('burst mesh diamonds')
                continue
            if k==0 or k==nz:
                path.append(point(x,z,.002*sign))
            elif z<.49 or x>1.59:
                path.append(point(x+.002*sign,z,sign*.004))
            else:
                path.extend((point(x+.001*sign,z-.006,sign*.004),
                             point(x+.0046*sign,z+.004,sign*-.004)))
            if sign==1 and j<nx-1 and 0<k<nz:
                # Keep the open centre clear over the tank. Bias the growth
                # towards the displaced stile, top wire and the snow line.
                rime=exp(-((x-.29)**2/.025+(z-1.48)**2/.028))+exp(-((x-1.64)**2/.074+(z-.58)**2/.055))
                if rng.random()<.05+.72*rime:
                    s=rng.choice((-1,1))
                    thick=rng.uniform(.0045,.0095)*(.9+rime)
                    m=point(x,z,.0002)
                    q=point(x+s*dx*rng.uniform(.52,1),z+dz*.71)
                    b.rod(m,q,thick,'ice' if rime<.17 else 'snow',5,thick*.28,False)
                    tuft(b,m,thick*1.28)
                if x<1.48 and .55<z and abs(x-tx)+abs(z-tz)>.15:
                    patch=(exp(-((x-.375)**2/.076+(z-1.534)**2/.013))+
                           exp(-((x-1.187)**2/.037+(z-.788)**2/.036))+
                           exp(-((x-.542)**2/.052+(z-.623)**2/.028)))
                    if k0.random()<.042+patch*.949:
                        ice.append((j,k,patch))
        b.pipe(path,r,metal,3 if j>.78*nx else 4)
    patches=random.Random(1123+int(west))
    for j,k,g in ice:
        if g>.34 and patches.random()<.81:
            caught_snow(b,join(j,k),join(j,k+1),join(j+1,k+1),patches)
        v=join(j,k)
        for n,l in [(j,k+1),(j+1,k+1),(j+1,k-1)]:
            if k0.random()<.41+g*.49:
                q=v.lerp(join(n,l),k0.uniform(.32,1.06))
                frost_spur(b,v,q,k0,k0.uniform(.005,.013)*(1+g*.43))
    # A few larger banks stay in the lee of the vertical tension bar.
    for j in range(1,5):
        for k in range(8,nz-1):
            if (j+k)%2 or patches.random()>.43 or abs(k-tear_k)<2: continue
            caught_snow(b,join(j,k),join(j,k+1),join(j+1,k+1),patches)
    if west:
        survey_tape(join(9,tear_k-2),2)
    else:
        # Lash each pivot eye to the closest real knuckle, spanning the
        # inward buckle in the gate even when the notice is flat.
        R=Matrix.Rotation(atan2((br-bl).y,(br-bl).x),3,'Z')@Matrix.Rotation(-.082,3,'Y')
        origin=bl.lerp(br,.833/(br-bl).x)+Z*1.218-Y*.029
        for side in (-1,1):
            eye=origin+R@V((side*.272,.038,.164))
            v=min((join(j,k) for j in range(6,22) for k in range(19,25)),
                  key=lambda v:(v-eye).length)
            b.pipe([eye-X*.007+Y*.046,eye+Z*.048,v+Z*.014-X*.009,
                    v+Y*.016,v-Z*.012+X*.009,eye-Z*.033+Y*.036],.0038,'brite',5,True)
            count('hinge lashing wires')
    # One side pulled tight with fence clips, the other cut loose again.
    for s,l in [(-2,-1),(-1,1),(1,1),(2,-2)]:
        j=tear_j+s;k=tear_k+l
        mend(b,join(j,k),join(j,k+(1 if l>0 else -1)),k0)
    for i in range(1,nx,4):
        p=tl.lerp(tr,i/nx)
        b.pipe([p+Z*(.034*cos(a))+Y*(.034*sin(a))+X*(.0014*a) for a in np.linspace(2,10.8,11)],.004,'ox',4 if close_ice(p) else 3)
        count('mesh tension ties')
    for edge,top in ((bl,tl),(br,tr)):
        for i in range(2,nz-2,5):
            p=edge.lerp(top,i/nz)
            b.pipe([p+X*(.043*cos(t))+Y*(.043*sin(t))+Z*(.0019*t) for t in np.linspace(-2,8,12)],.004,'brite',4)
            count('mesh tension ties')

def barb(b,o,axis):
    """Four clipped prongs, set round the runner in pairs."""
    angle=rng.uniform(-pi,pi)
    mat=rng.choice(('ox','zinc','scale','wire'))
    length=rng.uniform(.023,.044)
    wrap=[]
    U=axis.cross(Z).normalized()
    W=axis.cross(U)
    def radial(t): return U*cos(t)+W*sin(t)
    for s in (-1,1):
        a=angle+s*.88
        wrap.append(o+axis*.023*s+radial(a)*length)
        for j in range(5):
            wrap.append(o+axis*(s*.006+.002*(j-2))+radial(a+.5*pi*j)*.008)
        wrap.append(o+axis*.011*s-radial(a)*length)
        b.pipe(wrap,.0029,mat,4 if close_ice(o) else 3)
        wrap=[]
    count('barbs')
    if rng.random()<.46:tuft(b,o,rng.uniform(.009,.021))

def chainmesh(b,bl,br,tl,tr,pitch,near=False,burst=False,outer=False):
    """Clip wire runs in panel space. Keep the diamonds open to light."""
    count('mesh panels')
    w=(br-bl).length
    h=(tl-bl).length
    normal=(br-bl).cross(Z).normalized()
    def locate(x,z):
        u=x/w; t=z/h
        return bl.lerp(br,u).lerp(tl.lerp(tr,u),t)
    for slope in (-1,1):
        for j in range(-math.ceil(h/pitch),math.ceil(w/pitch)+1):
            a=j*pitch
            lo=max(0,-a)
            hi=min(h,w-a)
            if hi-lo<.012:continue
            def point(t):
                s=lo+(hi-lo)*t
                z=s if slope==1 else h-s
                return locate(a+s,z)+normal*(.002*slope+.022*sin(pi*(a+s)/w)*sin(z*4.7)*sin(z*pi/h))
            radius=(.00228 if outer else .00185)*rng.uniform(.89,1.17)
            if burst and j==round((w*.5-h*.5)/pitch):
                for t,k in ((0,-1),(1,1)):
                    b.pipe([point(t),point(.5+.09*k),point(.5+.045*k)+normal*.091+Z*.046*k],radius,'ox',5)
                count('burst mesh diamonds')
            elif near:
                n=4 if close_ice(bl) and close_ice(br) else 2
                path=[point(t/n) for t in range(n+1)]
                b.pipe(path,radius,'wire',4 if n==4 else 3)
                if rng.random()<.27:
                    p=rng.random()*.69+.06
                    b.rod(point(p),point(p+.17),radius*2.1,'ice',4,radius*1.3,False)
                    tuft(b,point(p+.082),rng.uniform(.009,.022))
            else:
                b.rod(point(0),point(1),radius,'wire',3,caps=False)
    for u in (.12,.52,.875):
        p=tl.lerp(tr,u)
        if not near and not outer:
            b.pipe([p-normal*.037-Z*.038,p+Z*.042,p+normal*.037-Z*.04],.004,'ox',3)
        else:b.pipe([p-normal*.035-Z*.049,p-normal*.039+Z*.018,p+Z*.039,
                p+normal*.036+Z*.017,p+normal*.037-Z*.042],.004,'ox',4 if near else 3)
        count('mesh tension ties')

def arm_end(b,c,arm,sign):
    """Gate terminal. Bolted ear, thimble and folded wire at both courses."""
    b.beam(c+.11*arm-X*.042,c+.11*arm+X*.042,.085,.056,'ox')
    b.beam(c+.25*arm,c+.86*arm,.049,.046,'zinc',.005)
    for level in (.49,.95):
        anchor=c+arm*level
        b.box(anchor,(.072,.059,.069),'ox',cut=.006)
        bolt(b,anchor-Y*.034,-Y,.016,'brite',level<.7)
        b.rod(anchor,anchor+sign*X*.067,.012,'zinc',8)
        eye=anchor+X*sign*.079
        b.pipe([eye+X*.024*cos(a)+Z*.027*sin(a) for a in np.linspace(0.,tau,15)[:-1]],.006,'brite',6,True)
        b.pipe([eye+X*sign*.014+X*.016*cos(a)+Y*.021*sin(a) for a in np.linspace(0.,tau,13)[:-1]],.004,'ox',5,True)
        count('wire eyes')
        if level>.6:
            tuft(b,anchor+Z*.033,.026)
            tuft(b,eye+Z*.027,.016)
        else:tuft(b,anchor+Z*.034,.021)

def security_line(top,i,start,end,level,close):
    """Displace the runner, splices, barbs and adhering ice as one assembly."""
    sag=rng.uniform(.127,.223) if i in SLACK and level==.49 else rng.uniform(.012,.059)
    if sag>.10:count('badly sagging spans')
    movable=close or i==NORTHEAST
    b=Batch('barbed_%02d_%s'%(i,'upper' if level>.7 else 'lower')) if movable else top
    if i==0:start-=X*.094
    if i==LAST_BAY:end+=X*.094
    path=hung(start,end,sag,0,12 if close else 5 if movable else 4)
    if i in (0,LAST_BAY):
        ends=path if i==0 else list(reversed(path))
        for k in (0,1):
            v=ends[0].lerp(ends[1],.31+.29*k)
            d=(ends[1]-ends[0]).normalized()*.006
            b.rod(v-d,v+d,.012,'rust',6)
        b.rod(ends[0],ends[1]+Z*.005,.003,'ox',5)
    b.pipe(path,.00445,'wire',5 if close else 3)
    count('taut or slack upper wire sections')
    if i in SPLICE_BAYS:
        u=len(path)//2
        p=path[u]
        q=path[u].lerp(path[u+1],.49)
        b.rod(p,q,.011,'gold',8)
        for t in (.177,.847):
            d=(q-p).normalized()*.006
            mid=p.lerp(q,t)
            b.rod(mid-d,mid+d,.014,'ox',6)
        count('replacement wire splices')
    if close or abs(i-NORTHEAST)<=1:
        for u in range(1,len(path)-1):
            if u==len(path)//2:continue
            if (i==0 and u==1) or (i==LAST_BAY and u==len(path)-2):continue
            o=path[u].lerp(path[u+1],rng.uniform(-.131,.274))
            barb(b,o,(path[u+1]-path[u-1]).normalized())
    if close and i in (0,LAST_BAY):
        local=random.Random(121+i+int(level*100))
        for j in (2,4,5,9,10):
            if local.random()<.19:continue
            a=path[j]
            q=a.lerp(path[j+1],local.uniform(.26,.73))
            frost_spur(b,a,q,local,local.uniform(.009,.018))
    if movable:
        coords=np.array(b.v)
        d=np.asarray(end-start)
        t=np.clip((coords-np.asarray(start))@d/d.dot(d),0.,1.)
        w=4*t*(1-t)
        def keys(f):
            t0=f+4.1*i+2.8*level
            spread=min(.051,sag*.264)
            phase=.466*t0+2.630*t
            bump=gust(f-2.1)
            a=coords.copy()
            a[:,1]+=w*spread*(.9*bump+.53*np.sin(phase))
            a[:,2]+=w*spread*(.6*bump+.45*np.cos(phase*.81)+.184*np.sin(phase*1.53))
            return a
        morph(b,keys,3)
        count('moving security wire sections')

def survey_tape(center,style=0):
    """Old torn marker at the exposed end of the gate. Wind tug with yaw lag."""
    b=Batch('tape_knot')
    size=(1.,.71,.43)[style]
    cloth=('web','worn_web','serge')[style]
    ribbons=(MARKER_RIBBONS,((.335,.051,20),(.166,.023,15)),((.194,.027,14),))[style]
    for j in range(3):
        u=Matrix.Rotation(-.92+j*.38,3,'X')@Z
        b.rod(center-.023*u*size,center+.023*u*size,(.047-j*.004)*size,cloth if j else 'ox',8)
    b.pipe([center+p*size for p in (-X*.024,-X*.057-Z*.018,-X*.034-Z*.042,-Z*.011)],.012*size,cloth,5)
    b.make()
    count('knotted wind markers')
    for k,(length,width,n) in enumerate(ribbons):
        b=Batch('torn_flagging')
        for j in range(n):
            i=j*6
            for v in range(6):
                a=i+v;d=i+(v+1)%6
                if style==1:mat='enamel' if (j+v//2)%10<4 else ('red' if v in (0,1,3,4) else 'worn_web')
                elif style==2:mat='serge' if j not in (2,3) else 'zinc'
                elif j in (5,6,15,16,25,26) and k==0:mat='ink'
                else:mat='web' if v in (0,1,3,4) else 'thread'
                b.face((a,d,d+6,a+6),mat,True)
        def flap(f):
            side=1-2*k
            u=np.linspace(0.,1.,n+1)
            t=f-.993*u-k*3+style*.71
            phi=(.57+.035*style)*t-5.114*u+style*2.6
            press=np.array([gust(g) for g in t])
            pitch=-.906+.831*press+.424*np.sin(phi)+.169*np.sin(.846*t-9.31*u)-.47*k
            az=.146+.217*np.cos(phi*.684)+side*.129*np.sin(.49*t)
            if style:az-=.623
            if style==1:pitch+=.33+.085*np.sin(.61*f-11*u)
            dx=np.cos(pitch)*np.cos(az)
            dy=np.cos(pitch)*np.sin(az)
            dz=np.sin(pitch)
            tangent=np.stack((dx,dy,dz),axis=1)
            path=(np.cumsum(tangent,axis=0)-tangent)*length/n
            points=[]
            for j,p in enumerate(path):
                v=V((dx[j],dy[j],dz[j]))
                wide=v.cross(Y).normalized()
                angle=side*(1.9*u[j]+.535*sin(phi[j]))
                norm=wide.cross(v)
                s=wide*cos(angle)+norm*sin(angle)
                q=v.cross(s)
                for off,height in [(-.5,0),(0,.065),(.5,0),(.5,.04),(0,.102),(-.5,.04)]:
                    tip=0 if j<n else -.015*off+.009*cos(off*4)
                    points.append(V(p)+s*(width*off)+q*(width*height)+v*tip)
            return points
        ob=morph(b,flap,2)
        ob.location=center+X*.018-Y*.008
        count('animated tape ends')

def mountain_return(data):
    """S2 sees a sliver of the north-east return through the tower legs."""
    b=Batch('icefall_corner')
    corner=NORTHEAST
    for idx in (corner-1,corner,corner+1):
        a,c,arm=data[idx]
        d,e,_=data[idx+1]
        r=.055 if idx==corner else .041
        u=(e-c).normalized()
        # Replacement fittings on the windward side, two coded reflector bands.
        for j,z in enumerate((1.059,1.141,1.228,1.32)):
            p=a.lerp(c,z/H)
            b.rod(p-Z*.034,p+Z*.034,r+.003,('red','enamel','red','ox')[j],10)
            if j!=3:count('reflective strips')
        b.rod(c+u*.039,c+u*.178,.048,'ox',10)
        for j in (0,1):
            v=c+u*(.084+j*.071)
            bolt(b,v-X*.036,-X,.015,'zinc',bool(j))
        # Rime feathers and broken spines encrust the upper mesh.
        for t in (.13,.39,.868):
            q=c.lerp(e,t)
            length=rng.uniform(.224,.541)
            ledge(b,q-u*length*.5+Z*.029,q+u*length*.5+Z*.033,rng.uniform(.046,.083),11)
            for k in range(rng.randint(4,9)):
                o=q+u*rng.uniform(-.5,.5)*length-X*.039
                tuft(b,o,rng.uniform(.009,.029))
                if k in (0,3):icicle(b,o,rng.uniform(.012,.022),rng.uniform(.077,.194))
        # Turnbuckle and splayed diagonal stay at the snowbound corner.
        t=c-.177*Z
        bottom=d+Z*.284
        axis=(t-bottom).normalized()
        b.rod(bottom,t,.009,'zinc',6)
        p=bottom.lerp(t,.61)
        b.rod(p-.148*axis,p+.148*axis,.028,'ox',9)
        for sign in (-1,1):
            q=p+.108*axis*sign
            b.rod(q-axis*.018,q+axis*.018,.035,'rust',8)
        b.rod(t-Z*.036,t+Z*.036,r+.012,'ox',9)
        count('corner stays')
        wind_rime(b,a.lerp(c,.705),c,r,.739,.033)
        tuft(b,c+arm*.93,.035)
    b.make()

def fencing():
    posts=Batch('posts_caps_and_arms')
    coords=post_centres()
    last=len(coords)-1
    data=[fence_post(posts,i,x,y,last) for i,(x,y) in enumerate(coords)]
    posts.make()
    b=Batch('tension_rails')
    top=Batch('security_wire')
    for i,((a,c,m),(d,e,n)) in enumerate(zip(data,data[1:])):
        close=i in CLOSE_BAYS
        bl=a.lerp(c,.10); br=d.lerp(e,.10)
        for p,q,r in ((c,e,.033),(bl,br,.021)):
            b.rod(p,q,r,'zinc',10 if close else 5,caps=False)
            count('rail spans')
        ledge(b,c.lerp(e,rng.uniform(.01,.32))+Z*.023,c.lerp(e,rng.uniform(.68,.98))+Z*.025,rng.uniform(.035,.066),18 if close else 7)
        if i in (0,4,5,14,15,26,27,36,37,39):
            b.rod(bl,e,.019,'ox',7)
            count('rail spans')
        mesh=Batch('weave_bay_%02d'%i)
        chainmesh(mesh,bl,br,c,e,WIRE_PITCH,close, i in TORN_BAYS)
        mesh.make()
        for level in (.49,.95):
            security_line(top,i,c+level*m,e+level*n,level,close)
    for k,side in ((0,-1),(last,1)):
        _,c,m=data[k]
        arm_end(b,c,m,side)
        if k==0:survey_tape(c+.79*m)
        else:survey_tape(c+.95*m+X*.081-Y*.009,1)
        safety_reflector(b,c+.72*m,side)
    top.make();b.make()
    saved=rng.getstate()
    mountain_return(data)
    rng.setstate(saved)
    return data

def bolt(b,o,axis,r=.016,metal='brite',old=False):
    axis=axis.normalized()
    b.rod(o-axis*.002,o+axis*r*.23,r*1.38,'scale' if old else 'ox',10,caps=False)
    b.rod(o+axis*r*.204,o+axis*r*.37,r*1.22,'rust' if old else 'zinc',10)
    b.rod(o+axis*r*.341,o+axis*r*.88,r,metal,6,smooth=False)
    b.rod(o+axis*r*.832,o+axis*r*1.23,r*.54,'rust' if old else 'zinc',7)
    count('washer and hex fastener assemblies')

def fixed_chain(p,side,n):
    """Return the first links to the collar. Keep the moving tail above BANK_H."""
    b=Batch('chain_return')
    eye=p-X*side*.16+Y*.306+Z*.069
    arm=eye+X*side*.057+Y*.094
    b.rod(arm,eye,.013,'ox',8)
    b.rod(arm-Z*.023,arm+Z*.023,.083,'ox',16)
    b.pipe([eye+.021*(X*cos(a)+Z*sin(a)) for a in np.linspace(0,tau,15)[:-1]],.006,'rust',6,True)
    def point(t):
        return eye.lerp(p+Z*.02,t)-Z*(.041*4*t*(1-t))-X*side*(.043*sin(pi*t))
    for j in range(n):
        t=(j+.5)/n
        center=point(t)
        v=(point(t+.01)-point(t-.01)).normalized()
        w=v.cross(Z).normalized() if j%2 else v.cross(X).normalized()
        path=[center+w*(.014*cos(a))+v*(.010*sign+.014*sin(a)) for sign in (1,-1)
              for a in [k*pi/5+(pi if sign<0 else 0) for k in range(6)]]
        b.pipe(path,.0055,'ox' if j%5==3 else 'brite',5,True)
        count('open chain links')
    b.make()

def lock_chain(p,side):
    num=HANGING_LINKS
    fixed_chain(p,side,CHAIN_COUNT[side>0]-num)
    parent=None
    for part in range(3):
        b=Batch(('west' if side<0 else 'east')+'_keeper_chain')
        pivot=p-Z*.037*(num*part//3)+Z*.022
        for k in range(num*part//3,num*(part+1)//3):
            cen=p-Z*.037*k
            turn=.33*side+(k%2)*pi*.5+rng.uniform(-.12,.12)
            axis=X*cos(turn)+Y*sin(turn)
            path=[cen+axis*(.014*cos(a))+Z*(.010*sign+.014*sin(a)) for sign in (1,-1)
                  for a in [j*pi/5+(pi if sign<0 else 0) for j in range(6)]]
            b.pipe(path,.0054,'rust' if k%7==3 else 'brite',6,True)
            count('open chain links')
        if part==2 and side>0:
            b.rod(cen+Z*.066,cen-Z*.011,.023,'tape',12)
            for i in range(4):
                c=cen+Z*(.053-.017*i)
                b.rod(c-Z*.008-X*.002,c+Z*.01+X*.002,.024,'tape',10)
            b.rod(cen+Z*.033,cen+Z*.043,.0247,'tar',10)
            b.strip([[cen+X*x+Y*y+Z*(z+dz) for dz in (-.018,.018,.013)] for x,y,z in
                     [(0,-.016,.016),(.024,-.029,.01),(.049,-.025,.031),(.082,-.009,.029),(.094,-.01,.033)]],'tape')
            count('chain with taped tail')
        ob=b.make(pivot)
        if parent:
            ob.parent=parent
            ob.location=pivot-prev
        for f in range(-1,126,2):
            t=f+side*5-1.26*part
            flex=sin(.292*t)+.23*cos(.48*t)
            pulse=gust(f-3-1.24*part)
            swing= -.086-.198*pulse+.151*flex if part==0 else -.046*pulse+.061*sin(.341*t)+.019*cos(.611*t)
            ob.rotation_euler=((.028 if part==0 else 0)+.052*cos(t*.37),swing,.176*sin(t*.224))
            ob.keyframe_insert('rotation_euler',frame=f)
        parent=ob;prev=pivot
    count('chains')
    b=Batch('padlock')
    q=p+X*side*.096+Y*.014-Z*.024
    b.pipe([q+X*(.035*cos(t*pi/12))+Z*(.072*sin(t*pi/12)) for t in range(13)],.009,'brite',10)
    for offset in (-.035,.035):
        b.rod(q+X*offset+Z*.009,q+X*offset-Z*.009,.012,'tar',9)
    b.box(q-Z*.043,(.109,.057,.092),'gold' if side>0 else 'zinc',cut=.009)
    b.box(q-Z*.085,(.111,.059,.023),'tar',cut=.008)
    b.box(q-Z*.08,(.112,.06,.009),'red' if side>0 else 'tape',cut=.009)
    b.box(q-Z*.032-Y*.029,(.058,.002,.03),'ox',cut=.001)
    for h in (-.053,-.064):
        b.rod(q+Z*h-Y*.029-X*.046,q+Z*h-Y*.029+X*.046,.0025,'brite',4)
    b.box(q-Z*.092-Y*.022,(.042,.018,.011),'tar',cut=.002)
    b.rod(q-Z*.092-Y*.031-X*.021,q-Z*.092-Y*.031+X*.022,.004,'copper',6)
    text_face('17',q-Z*.032-Y*.0303,.035,.022,'enamel',Matrix.Identity(3))
    for i in (-1,1):
        a=q+X*.038*i
        b.rod(a-Z*.017-Y*.031,a-Z*.017,.0046,'brite',8)
    b.rod(q-Z*.096,q-Z*.104,.017,'gold',8)
    b.box(q-Z*.105,(.021,.006,.002),'ink')
    ledge(b,q-X*.049+Z*.001,q+X*.048+Z*.002,.024,9)
    b.make()
    count('padlocks')

def service_seal(b,eye):
    """An out-of-date punched test tag tied to the replacement hinge."""
    # Wire through the drilled head, crimped above a bronze eyelet.
    pin=eye-Y*.031
    b.rod(eye,pin,.007,'copper',6)
    b.pipe([pin+X*.012*cos(a)+Z*.012*sin(a) for a in np.linspace(0,tau,13)[:-1]],.0037,'brite',4,True)
    p=pin-Z*.011
    tag=Batch('seal')
    tag.pipe([p+Y*.009,p-Y*.009+Z*.005,p-Y*.017-Z*.031,p-Y*.006-Z*.066,
              p+Y*.008-Z*.063,p+Y*.013-Z*.035,p+Y*.009],.0032,'brite',5)
    tag.rod(p-Z*.018-Y*.013,p-Z*.041-Y*.014,.0074,'copper',7)
    c=p-Z*.115
    def at(x,z,d=.0):return c+X*x+Z*z-Y*d
    outline=[(-.044,-.073),(.039,-.073),(.046,-.064),(.046,.042),(.021,.071),
             (-.022,.071),(-.044,.043),(-.044,-.043),(-.036,-.048),(-.044,-.051)]
    tag.plate([at(x,z) for x,z in outline],-Y*.0038,'test_card')
    tag.rod(at(0,.05,-.003),at(0,.05,.007),.013,'gold',10)
    tag.rod(at(0,.05,.007),at(0,.05,.0077),.007,'tar',8)
    tag.box(at(0,-.011,.0041),(.088,.0005,.011),'ink')
    for j in range(9):
        tag.box(at((j-4)*.0085,-.051,.0043),(.004 if j%3 else .007,.0006,.017),'ink')
    for j in range(3):
        tag.rod(at(-.028+.027*j,-.029,.004),at(-.028+.027*j,-.029,.0048),.0046,'ink',6)
    label=text_face('24',at(.0004,.015,.005),.045,.03,'ink',Matrix.Identity(3))
    ob=tag.make(p)
    label.parent=ob; label.location-=p
    for f in range(0,125,2):
        pressure=gust(f-2.9)
        # Hinge strap limits the backswing. Travel is mostly downwind.
        ob.rotation_euler=(.12+.101*sin(f*.293)+.041*cos(f*.451),
                          -.21-.59*pressure+.243*sin(f*.432)+.097*sin(f*.248),
                          -.25+.324*cos(f*.279)+.36*sin(f*.412+.4))
        ob.keyframe_insert('rotation_euler',frame=f)
    count('swinging inspection seals')

def strap_scars(b,c,j,side):
    """Scoured lower rim and partially flaked paint by each rusting washer."""
    k=random.Random(1537+j+side*7)
    def loc(u,z,d=0):
        return c+X*(u*side)+Z*z-Y*(.085+d)
    b.rod(loc(.025,-.038),loc(k.uniform(.24,.34),-.038),.0027,'brite',5,.0016,False)
    # Shallow pressed ribs and remnants of a cut-to-length stock marking.
    for u in (.087,.214):
        for n in (-1,1):
            b.rod(loc(u,.023*n),loc(u+.071,.023*n),.0036,'zinc' if j==3 else 'scale',4,.0018,False)
    for h in range(39):
        u=k.uniform(.026,.354)
        z=k.choice((-.035,.034)) if h%3 else k.uniform(-.031,.031)
        z+=k.uniform(-.005,.004)
        S=X*k.uniform(.003,.018)
        Vt=Z*k.uniform(.0018,.006)
        a=loc(u,z,k.uniform(.00019,.00042))
        face_patch(b,[a-S,a-Vt,a+S*.65-Vt*.59,a+S+Vt*.75,a+Vt*.38],k.choice(('scale','rust','zinc','brite')))
    for u in (.065,.186,.324):
        v=loc(u,-.017,.0016)
        # Oxidation drools over the lower edge.
        for k1 in range(3):
            a=v+X*k.uniform(-.012,.012)
            b.rod(a,a-Z*k.uniform(.009,.025),k.uniform(.002,.005),'rust' if k1!=2 else 'scale',4,.00071,False)
        if u==.324 and j==2:
            b.pipe([v+X*.009,v-Z*.031,v-Z*.038+Y*.007,v+Y*.019-Z*.019],.0045,'copper',5)
    count('worn hinge straps')

def plate_wear(b,loc,U,N,W,kind):
    """Rolled lip, rust weeps, bare aluminium where the cracked film peeled."""
    k=random.Random(388 if kind=='RF' else 525)
    for x in (-.298,.298):
        b.rod(loc(x,-.141,.002),loc(x,.175,.002),.0036,'brite',6)
    b.rod(loc(-.278,-.198,.003),loc(.23,-.198,.003),.0042,'zinc',6)
    b.rod(loc(-.271,-.202,.001),loc(.126,-.202,.001),.0026,'scale',5)
    # Fractured compression corner, folded lip and rusty steel backing.
    b.pipe([loc(x,z,d) for x,z,d in ((.22,-.198,.003),(.248,-.169,.004),
             (.253,-.18,.006),(.281,-.196,.024),(.282,-.186,.027),(.294,-.187,.019),(.30,-.141,.004))],.0039,'brite',5)
    for x in (-.272,.275):
        for j in range(6):
            xx=x+k.uniform(-.016,.016)
            h=k.uniform(.034,.163); width=k.uniform(.001,.0056)
            path=[(xx-width,.16),(xx-width*.82,.13),(xx+.003,.156-h),
                  (xx+width,.123),(xx+width,.156)]
            face_patch(b,[loc(u,z,.00611+j*.00003) for u,z in path],
                       k.choice(('rust','scale','rust','ox')))
        # Heavy white accretion wedges against one edge and thins below the bolt.
        if x<0:
            for j in range(4):
                a=loc(x-.021,.178-j*.032,.003)
                b.rod(a+W*.018,a-W*k.uniform(.028,.089),k.uniform(.005,.015),'snow',6,.002)
            icicle(b,loc(-.291,.161,.015),.013,.098)
    # Long lateral scuffs made by tools, interrupted by the surviving film.
    for i in range(9):
        z=k.choice((.074,-.164,.148,.045))+k.uniform(-.016,.019)
        x=k.uniform(-.27,.123)
        w=k.uniform(.063,.158)
        def line(t):return loc(x+w*t,z+.015*t+.003*cos(5*t),.0067+k.uniform(.00003,.00024))
        for t in (.0,.31,.613,.879):
            a=line(t)
            q=line(t+k.uniform(.081,.244))
            face_patch(b,[a-W*.00084,q,q+W*k.uniform(.0007,.0022),a+W*.0012],k.choice(('enamel','brite','zinc')))
    # Chips in the rolled-over lower edge. Keep the warning itself legible.
    for j in range(23):
        x=k.uniform(-.262,.216)
        q=loc(x,-.197,.0068)
        r=k.uniform(.002,.017)
        face_patch(b,[q-X*r,q+X*r,q+W*r*.3,q+W*r*.87-X*r*.53],k.choice(('rust','scale','zinc')))
    count('rolled enamel rims')

def post_weeps(b,p,side,top):
    """Rust follows the cylinders beneath the band edges."""
    k=random.Random(217+side)
    for z,a in ((1.728,-1.33),(1.409,-1.701),(1.267,-1.068),(.822,-1.85)):
        a+=k.uniform(-.204,.22)
        for j in range(6):
            angle=a+k.uniform(-.185,.186)
            width=k.uniform(.017,.059)
            length=k.uniform(.043,.195) if j else .174
            material=('rust','scale','scale','rust','zinc','scale')[j]
            radius=.0773+.00005*j
            def pt(t,x):
                r=angle+.042*sin(5*t+j)+x*width*(1.-.91*t)
                level=z-t*length
                c=p.lerp(top,level/(top.z-p.z))
                return c+V((cos(r)*radius,sin(r)*radius,0))
            for l in range(4):
                lo=l/4;hi=lo+.25
                face_patch(b,[pt(lo,-1),pt(hi,-1),pt(hi,1),pt(lo,1)],material)
        count('post rust runs')

def rail_ice(b,c,e,side):
    """Laminated shelves of old grey ice, refrozen under the new cap."""
    k=random.Random(499+side)
    prev=ice_rng.getstate()
    for t,w in ((.046,.107),(.219,.173),(.297,.148),(.39,.23)):
        pos=c.lerp(e,t)-Y*.039+Z*.036
        rows=[]
        for i in range(9):
            u=i/8
            a=pos+side*X*w*(u-.5)
            r=k.uniform(.012,.039)*(.71+.32*sin(u*pi))
            rows.append([a+r*(Y*y+Z*z) for y,z in ((-.89,.0),(-.28,-.533),(.75,-.62),(.66,.81),(-.43,.59))])
        if side<0:rows.reverse()
        b.strip(rows,'snow',True)
        for j in range(3):
            q=k.choice(rows[1:7])[0]
            if j==0:icicle(b,q,k.uniform(.008,.017),k.uniform(.042,.135))
            else:nodules(b,q,k.uniform(.009,.017),k.uniform(.93,1.53))
        count('crusted rail shelves')
    ice_rng.setstate(prev)


def hardware(b,p,side,top):
    post_weeps(b,p,side,top)
    for j,h in enumerate(HINGE_Z):
        if side<0 and j==1:continue
        a=p+Z*h
        c=a-Y*.182+side*X*.058
        b.rod(a-Z*.042,a+Z*.042,.092,'ox',16)
        for z in (-.044,.044):
            b.rod(a+Z*(z-.003),a+Z*(z+.003),.094,'rust' if j==2 else 'zinc',16)
        b.box(a-X*(.085*side),(.069,.038,.086),'ox',cut=.007)
        bolt(b,a-X*(.099*side)-Y*.02,-Y,.014,'brite',j==2)
        b.beam(a,c,.066,.052,'zinc')
        b.rod(c-Z*.104,c+Z*.105,.029,'ox',10)
        b.rod(c-Z*.069,c+Z*.066,.046,'zinc',12)
        for l in (-1,1):
            b.rod(c+Z*l*.061,c+Z*l*.081,.049,'rust' if j==2 else 'ox',10)
            b.rod(c+Z*l*.055,c+Z*l*.061,.051,'brite',12)
        b.rod(c-Z*.108,c-Z*.094,.04,'scale',6,smooth=False)
        b.rod(c-Z*.092-X*.051,c-Z*.092+X*.059+Y*.017,.006,'brite',7)
        # Strap wraps through mesh to a backing plate. Keeper through each end.
        for dy in (-.077,.018):
            material='undercoat' if (j==2 and side>0) or (j==3 and side<0) else 'zinc' if j==1 else 'ox'
            b.box(c+X*(side*.185)+Y*dy,(.357,.016,.078),material,cut=.005)
        if j>=1:
            strap_scars(b,c,j,side)
        if j==2 and side>0:
            service_seal(b,c+X*.323-Y*.099)
        b.beam(c-Y*.019,c-Y*.077+X*side*.032,.043,.068,'ox')
        for u in (.068,.186,.323):
            o=c+X*(side*u)
            b.rod(o-Y*.089,o+Y*.035,.011,'ox',6)
            bolt(b,o-Y*.085,-Y,.017 if j==2 else .015,'brite' if j!=1 or u!=.186 else 'gold',j==2 or u==.323)
            if u==.323 or j==2:
                corrosion(b,lambda dx,dz,t:o+X*dx+Z*dz-Y*(.085+t),.056,.043)
        count('strap hinges')
        if j!=1:
            ledge(b,c-Y*.075+Z*.038,c+X*(side*rng.uniform(.165,.356))-Y*.075+Z*.039,.034,12)
        tuft(b,c+Z*.082,.036)
        for t in range(3):
            tuft(b,c+X*side*rng.uniform(.08,.32)-Y*.087+Z*.032,rng.uniform(.005,.016))
    lock=p+Z*1.315-Y*.297+X*side*.101
    b.beam(p+Z*1.36,lock+Z*.035,.061,.058,'ox')
    b.rod(p+Z*1.312,p+Z*1.39,.093,'zinc',16)
    # Deadbolt & captive chain eye
    b.box(lock+X*side*.059+Z*.035,(.234,.039,.078),'lacquer',cut=.006)
    for k in (-.038,.145):
        bolt(b,lock+X*side*k+Z*.028-Y*.020,-Y,.014,'brite',True)
    b.rod(lock+Z*.046-X*side*.07-Y*.043,lock+Z*.046+X*side*.169-Y*.043,.017,'brite',10)
    for k in (.0,.064):
        o=lock+X*side*k+Z*.046-Y*.043
        b.rod(o-X*.019,o+X*.019,.028,'ox',10)
        b.box(o+Y*.018,(.041,.027,.041),'zinc')
    b.rod(lock+Z*.046+X*side*.128-Y*.043,lock+X*side*.128-Y*.119+Z*.006,.011,'ox',10)
    b.rod(lock+Z*.003+X*side*.128-Y*.108,lock+X*side*.128-Y*.123-Z*.059,.017,'red',10)
    for x in (0,.093):
        eye=lock+X*side*x+Z*.006
        b.pipe([eye-Y*.013,eye-Y*.084,eye-Y*.112-Z*.014,eye-Y*.109-Z*.032,
                eye-Y*.083-Z*.041,eye-Y*.038-Z*.022,eye-Y*.019+Z*.014],.008,'rust',8)
    lock_chain(lock-Y*.099-Z*.054,side)

def text_face(body,p,width,height,material,rot):
    cu=bpy.data.curves.new('FENCE_lettering','FONT')
    cu.body=body
    cu.align_x='CENTER';cu.align_y='CENTER'
    cu.resolution_u=3;cu.offset=.011
    cu.materials.append(M[material])
    ob=bpy.data.objects.new('FENCE_'+body,cu)
    group.objects.link(ob)
    bpy.context.view_layer.update()
    ob.scale=(width/max(.01,ob.dimensions.x),height/max(.01,ob.dimensions.y),1)
    ob.location=p
    ob.rotation_euler=(rot@Matrix.Rotation(pi/2,3,'X')).to_euler()
    return ob

def face_patch(b,pts,mat):
    i=len(b.v)
    b.v.extend(pts)
    b.face(tuple(range(i,i+len(pts))),mat)

def corrosion(b,project,width,length):
    """Irregular bloom under a bolt. Three runs merge at the head."""
    width*=.5
    for mat,z,t in [('rust',.0006,1.),('scale',.00089,.71)]:
        pts=[(-1,.06),(-.93,-.23),(-.54,-.18),(-.37,-.47),(-.25,-.28),(-.15,-1.),
             (.08,-.76),(.12,-.27),(.32,-.39),(.56,-.21),(.89,-.24),(1,.04),(.25,.15)]
        face_patch(b,[project(x*width*t*rng.uniform(.81,1.22),y*length*t*rng.uniform(.76,1.13),z) for x,y in pts],mat)
    count('orange rust fans')

def fleck(b,center,wide,tall,mat):
    n=rng.randint(4,7)
    face_patch(b,[center+(cos(i*tau/n)*wide+sin(i*tau/n)*tall)*rng.uniform(.54,1.29) for i in range(n)],mat)

def loose_notice(b,letters,R,o,U,N,W):
    """Two wire loops survived at the top. The lower ties tore free.
    Wind presses the notice against the wire, then the bent sheet springs out."""
    pivot=o+W*.164-N*.038
    ob=b.make(pivot)
    for label in letters:
        label.parent=ob
        label.location-=pivot
    ob.rotation_mode='QUATERNION'
    for f in range(0,125,2):
        pulse=gust(f-1.3)
        tilt=-.154+.129*pulse+.068*sin(.483*f+.3)+.048*cos(f*.852)+.019*cos(f*1.147)
        snap=.022*sin(.305*f+1.)+.013*sin(.59*f+1.1)-.020*pulse
        tilt=min(-.014,tilt)
        angles=Matrix.Rotation(tilt,3,'X')@Matrix.Rotation(snap,3,'Y')
        ob.rotation_quaternion=(R@angles@R.transposed()).to_quaternion()
        ob.keyframe_insert('rotation_quaternion',frame=f)
    count('rattling notices')
    ties=Batch('notice_hangers')
    for side in (-1,1):
        q=pivot+U*side*.272
        ties.pipe([q+W*.053*cos(t)+N*.048*sin(t)+U*.008*cos(2*t) for t in np.linspace(0,tau,19)[:-1]],.004,'zinc',5,True)
        ties.rod(q-W*.012-N*.047,q+W*.025-N*.047,.008,'scale',7)
        ties.pipe([q-N*.047,q-N*.061+W*.032,q-N*.075+W*.043,q-N*.032+W*.056],.0029,'ox',4)
        tuft(ties,q+W*.052,.014)
    ties.make()

def hazard_plate(o,angle,yaw,kind):
    b=Batch('notice_'+kind)
    R=Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(angle,3,'Y')
    U,N,W=R@X,R@(-Y),R@Z
    def loc(x,z,depth=0):return o+U*x+N*depth+W*z
    def block(x,z,w,h,mat,depth):
        b.box(loc(x,z,depth),(w,.0006,h),mat,R)
    letters=[]
    def mark(text,x,z,w,h,mat):
        letters.append(text_face(text,loc(x,z,.005),w,h,mat,R))
    # The corner has bent forward and broken under a mounting screw.
    outline=[(-.30,-.184),(-.285,-.202),(.229,-.202),(.248,-.169),(.253,-.18),(.301,-.142),(.301,.181),(.28,.201),(-.28,.201),(-.30,.177)]
    b.plate([loc(x,z) for x,z in outline],N*.0028,'enamel')
    b.plate([loc(x,y,z) for x,y,z in ((.253,-.18,0),(.281,-.196,.022),(.282,-.186,.025),(.294,-.187,.017),(.301,-.142,0))],N*.003,'zinc')
    b.rod(loc(.249,-.179,.003),loc(.3,-.143,.003),.004,'rust',5)
    count('hazard plates');count('torn warning sign corners')
    for x in (-.277,.274):
        b.box(loc(x,-.006,-.035),(.029,.016,.352),'ox',R,.003)
        for k in (-1,1):
            a=loc(x,k*.14,-.042)
            b.pipe([a+W*.03,a+W*.03-N*.023,a-N*.023-W*.03,a-W*.03],.004,'brite',5)
    # Fine inset rule stops at the break.
    for x in (-.284,.284):block(x,.013,.005,.312,'ink',.00335)
    block(-.025,-.184,.495,.005,'ink',.00335)
    block(0,.185,.546,.005,'ink',.00335)
    if kind=='RF':
        block(0,.112,.564,.123,'red',.00345)
        mark('DANGER',0,.111,.395,.089,'enamel')
        mark('RF ENERGY',.093,-.015,.306,.048,'ink')
        mark('KEEP OUT',.094,-.10,.301,.061,'ink')
    elif kind=='ICE':
        block(0,.116,.56,.124,'ink',.00345)
        mark('CAUTION',0,.113,.447,.079,'yellow')
        mark('FALLING',.094,-.012,.318,.059,'ink')
        mark('ICE',.094,-.101,.156,.076,'ink')
    else:
        block(0,.116,.566,.122,'yellow',.00345)
        mark('CAUTION',0,.112,.422,.078,'ink')
        mark('HIGH',.084,-.016,.175,.06,'ink')
        mark('VOLTAGE',.086,-.099,.304,.065,'ink')
    for w,d,m in [(.115,.0035,'ink'),(.091,.0046,'yellow')]:
        b.plate([loc(-.157+x*w,-.08+z*w,d) for x,z in ((-1,-.65),(1,-.65),(0,1.0))],N*.0006,m)
    if kind=='RF':
        b.rod(loc(-.157,-.085,.0056),loc(-.157,-.085,.006),.010,'ink',12)
        for side in (-1,1):
            for radius in (.026,.045):
                coords=[loc(-.157+side*rad*cos(a),-.085+rad*sin(a),.0059)
                        for rad,d in ((radius-.004,1),(radius+.004,-1))
                        for a in np.linspace(-.782*d,.782*d,9)]
                face_patch(b,coords,'ink')
            face_patch(b,[loc(-.157+side*x,z,.0058) for x,z in ((.002,-.085),(.023,-.127),(.009,-.127))],'ink')
    elif kind=='ICE':
        for k,h in ((-.024,-.114),(.002,-.081),(.029,-.125)):
            a=-.157+k
            face_patch(b,[loc(a-.011,-.068,.006),loc(a+.009,-.067,.006),loc(a-.007,h,.006)],'ink')
        b.rod(loc(-.163,-.104,.006),loc(-.163,-.104,.007),.013,'ink',10)
    else:
        b.plate([loc(-.157+x,-.074+z,.0056) for x,z in ((-.002,.050),(-.034,-.011),(-.004,-.007),(-.014,-.051),(.032,.01),(.006,.006),(.028,.050))],N*.0007,'ink')
    for x,z in ((-.272,.163),(.275,.163),(-.274,-.177),(.249,-.139)):
        if z>0:
            corrosion(b,lambda dx,dz,t:loc(x+dx,z+dz,t+.00385),.041,rng.uniform(.051,.156))
        b.rod(loc(x,z,-.041),loc(x,z,.007),.014,'scale',12)
        b.rod(loc(x,z,.007),loc(x,z,.011),.012,'brite',12)
        b.rod(loc(x,z,.01),loc(x,z,.019),.009,'ox',6,smooth=False)
        b.rod(loc(x,z,.019),loc(x,z,.022),.005,'rust',8)
        tuft(b,loc(x,z+.01,.015),.009)
    # Scraped enamel and the thin scratches that carry past the printed edge.
    for i in range(SIGN_CHIPS[0 if kind=='RF' else 1]):
        x=rng.uniform(-.295,.283); z=rng.uniform(-.16,.183)
        if i%2:z=rng.choice((.176,-.18))+rng.uniform(-.015,.015)
        if i%3==0:x=rng.choice((-.283,.278))+rng.uniform(-.009,.009)
        if x>.2 and z<-.13:continue
        r=rng.uniform(.001,.007)
        fleck(b,loc(x,z,.0064),U*r*rng.uniform(.67,2.71),W*r*.55,rng.choice(('rust','scale','enamel','brite')))
    for i in range(7):
        x=-.29+.53*rng.random()
        z=rng.uniform(-.14,.137)
        span=U*rng.uniform(.011,.038)+W*rng.uniform(-.017,.017)
        b.rod(loc(x,z,.0066),loc(x,z,.0066)+span,.00126,'zinc',4,.0001,False)
    ledge(b,loc(-.304,.201),loc(.223,.201),.032,17)
    for x in (-.274,-.255,-.245,-.18,.083):
        tuft(b,loc(x,.193,.014),rng.uniform(.009,.021))
    if kind!='ICE':
        plate_wear(b,loc,U,N,W,kind)
        battered_edge(b,loc,U,N,W)
    if kind=='RF':
        loose_notice(b,letters,R,o,U,N,W)
    else:
        b.make()

def tieback(b,c,e,side,t):
    """Webbing wraps folded leaf and back rail. Short buckle at front."""
    p=c.lerp(e,t)
    q=V((p.x,base.FENCE_Y[0],base.grade(p.x,base.FENCE_Y[0])+H))
    d=(q-p).normalized()
    v=X.cross(d)
    mat='worn_web' if side<0 else 'web'
    corners=[]
    for k in range(9):
        angle=k*pi/8
        corners.append(p+(v*cos(angle)-d*sin(angle))*.049)
    for k in range(9):
        angle=k*pi/8
        corners.append(q-(v*cos(angle)-d*sin(angle))*.048)
    b.strip([[a+X*.025,a-X*.025,a-X*.025-v*.004,a+X*.025-v*.004] for a in corners],mat,False,True,True)
    for sign in (-1,1):
        b.pipe([a+X*sign*.023 for a in corners],.003,'thread',4,True)
    o=p-d*.053
    b.box(o,(.082,.026,.087),'ox',cut=.005)
    b.box(o-Y*.016,(.047,.014,.062),mat,cut=.003)
    for h in (-.026,.022):
        b.rod(o-Y*.026+Z*h-X*.046,o-Y*.026+Z*h+X*.046,.009,'brite',8)
    b.box(o-Z*.061-Y*.031,(.036,.022,.058),'zinc',cut=.003)
    bolt(b,o-Z*.05-Y*.045,-Y,.009,'gold',True)
    tuft(b,o+Z*.037,.019)
    count('webbing holdbacks')

def cane_bolt(b,d,e,side):
    q=d.lerp(e,.36)-Y*.067
    b.rod(q-Z*.787,q+.148*Z,.017,'brite',8)
    b.rod(q+.139*Z,q+.139*Z-X*.128*side,.021,'ox',9)
    b.rod(q+.139*Z-X*.075*side,q+.139*Z-X*.156*side,.025,'tar',9)
    for z in (-.31,.05):
        o=q+Z*z
        b.box(o+Y*.041,(.048,.078,.056),'ox',cut=.007)
        b.rod(o-Z*.033,o+Z*.033,.029,'ox',9)
    count('gate drop bolts')

def earth_braid(b,p,side):
    """Short tinned copper bond from the post to the gate bypasses its hinge."""
    o=p+Z*(1.048 if side>0 else .94)
    a=o-Y*.083-X*side*.016
    c=o-Y*.256+X*side*.132+Z*.068
    b.rod(o-Z*.024,o+Z*.024,.083,'ox',16)
    b.rod(c+Y*.051-Z*.032,c+Y*.051+Z*.032,.053,'zinc',12)
    for q in (a,c):
        b.box(q-Z*.013,(.037,.017,.071),'gold',cut=.005)
        bolt(b,q-Y*.01,-Y,.014,'brite')
        b.rod(q-Z*.033,q-Z*.068,.019,'tar',10)
        b.rod(q-Z*.054,q-Z*.072,.018,'tape',8)
    path=cubic(a-Z*.057,a-Z*.31-Y*.163-X*.177*side,c-Z*.473-Y*.107,c-Z*.066,36)
    b.pipe(path,.012,'copper',8)
    rings=tuberings(path,.011,6)
    for k in (0,2,4):
        b.pipe([row[(k+i)%6] for i,row in enumerate(rings)],.003,'gold' if k==2 else 'ox',4)
    count('flexible earth bonds')

def gate_repair(b,a,c,side):
    """Flat tension bar laced to the stile. Scored plates and a grease fitting."""
    x=X*side*.061
    b.beam(a+x,c+x,.018,.028,'ox',.003)
    for j in range(STILE_TIES):
        o=a.lerp(c,(j+.6)/STILE_TIES)
        u=o+x
        b.pipe([u+Y*.021-Z*.012,u+side*X*.018+Y*.009-Z*.003,u+side*X*.019-Y*.013,u-Y*.021,
                o-Y*.045-Z*.003,o-x*.709-Y*.018,o-x*.69+Y*.021,o+Y*.046,u+Y*.021-Z*.012],.004,'zinc',4)
        count('mesh tension ties')
    for i in range(18):
        o=a.lerp(c,rng.uniform(.21,.91))
        angle=rng.uniform(-2.1,-.97)
        v=V((cos(angle),sin(angle),0))
        fleck(b,o+v*.0448,v.cross(Z)*rng.uniform(.002,.008),Z*rng.uniform(.005,.024),rng.choice(('rust','scale','zinc')))
    for h in HINGE_Z[1:]:
        if h==.87 and side<0:continue
        o=a+Z*(h-.16)-X*side*.076+Y*.022
        v=V((-.48*side,-.877,0))
        b.rod(o+v*.039,o+v*.057,.009,'ox',6)
        b.rod(o+v*.054,o+v*.068,.006,'gold',8,.009)
        count('grease fittings')

def gate_footings():
    """Low retrofit baseplates visible only where YARD has scoured the bank."""
    b=Batch('grouted_sockets')
    for i,x in enumerate(base.GATE):
        y=base.FENCE_Y[0]
        p=V((x,y,base.grade(x,y)))
        R=Matrix.Rotation(.029 if i else -.036,3,'Z')
        b.box(p-Z*.035,(.369,.385,.302),'grout',R,.027)
        b.box(p+Z*.125,(.289,.301,.024),'ox',R,.01)
        b.rod(p+Z*.116,p+Z*.182,.103,'scale',16,.095)
        for sign in (-1,1):
            for edge in (-1,1):
                q=p+R@V((.106*edge,.112*sign,.137))
                bolt(b,q,Z,.019,'ox',edge<0)
                nodules(b,q+Z*.025,.025)
        for side in (-1,1):
            q=p+X*side*.128+Z*.133
            ledge(b,q-Y*.171,q+Y*.166,.053,8)
        ledge(b,p-X*.166-Y*.126+Z*.139,p+X*.161-Y*.126+Z*.142,.062,8)
        for j in range(4):
            nodules(b,p+V((-.121+.082*j,-.155,.125)),rng.uniform(.031,.046))
        count('grouted gate sockets')
    b.make()

def gates(posts):
    """Side -1 is west. Each leaf folds toward its adjacent run, outside the
    fence. a,c are hinge-side bottom and top. d,e are the sagging free side.
    The hinge-side bays hold the foreground through the S1 camera move.
    """
    for side,gx in zip((-1,1),base.GATE):
        b=Batch('folded_gate_'+('east' if side==1 else 'west'))
        p=V((gx,base.FENCE_Y[0],base.grade(gx,base.FENCE_Y[0])))
        span=(base.GATE[1]-base.GATE[0])*.5-.16
        a=p+X*side*.134-Y*.204+Z*.16
        d=a+X*side*span-Y*(.17 if side>0 else .259)-Z*(.093 if side>0 else .066)
        c=a+Z*1.691
        e=d+Z*1.686-X*side*.062
        count('folded gate leaves')
        count('gate corners dragged out of square')
        for start,end in ((a,c),(d,e)):
            b.rod(start-Z*.035,end+Z*.017,.042,'lacquer',12)
            b.rod(end,end+Z*.042,.047,'ox',12)
            count('gate end stiles')
            tuft(b,end+Z*.04,.043)
        for start,end in ((a,d),(c,e)):
            b.rod(start,end,.033,'lacquer',10)
            count('rail spans')
        ledge(b,c+Z*.024,e+Z*.026,.061,55)
        rail_ice(b,c,e,side)
        wind_rime(b,a.lerp(c,.3),a.lerp(c,.57),.044,.77,.024)
        wind_rime(b,a.lerp(c,.82),a.lerp(c,.965),.044,.454,.032)
        mid=a.lerp(d,.50);upper=c.lerp(e,.50)
        b.rod(mid,upper,.03,'lacquer',9)
        b.rod(a,upper,.018,'zinc',8)
        b.rod(upper,d,.018,'zinc',8)
        for start,end in ((a,upper),(upper,d)):
            k=start.lerp(end,.26)
            u=(end-start).normalized()
            b.rod(k-u*.076,k+u*.076,.039,'ox',10)
            for sign in (-1,1):
                o=k+u*sign*.061
                b.rod(o-u*.01,o+u*.01,.048,'brite',10)
            count('tensioner drums')
        for j,(p1,p2,q1,q2) in enumerate([(a,mid,c,upper),(mid,d,upper,e)]):
            if j==0:gate_weave(b,p1,p2,q1,q2)
            else:chainmesh(b,p1,p2,q1,q2,GATE_PITCH,False,False,True)
        for j in range(5):
            o=a.lerp(c,.20+.155*j)
            b.rod(o-Z*.058,o+Z*.058,.0435,'red' if j%2 else 'enamel',12)
            count('reflective strips')
            if (side>0 and j in (0,4)) or (side<0 and j==2):
                b.rod(o-Z*.056,o+Z*.056,.0447,'ox',12)
                count('missing or dead reflectors')
        hardware(b,p,side,posts[0 if side<0 else -1][1])
        earth_braid(b,p,side)
        gate_repair(b,a,c,side)
        cane_bolt(b,d,e,side)
        tieback(b,c,e,side,.953)
        tieback(b,c,e,side,.128 if side>0 else .337)
        b.make()
        s=.833 if side>0 else 1.45
        plate=a.lerp(d,s/span)+Z*(1.218 if side>0 else 1.208)-Y*.029
        hazard_plate(plate,-.082 if side>0 else .107,atan2((d-a).y*side,span),'RF' if side>0 else 'HV')
    hazard_plate(V((base.FENCE_X[1]-.03,8.321,1.452)),.068,-pi/2,'ICE')

# ---- Distribution hardware
def insulator(b,p,material,index):
    count('ribbed insulators')
    b.rod(p-Z*.159,p+Z*.29,.026,'ox',8)
    b.rod(p-Z*.015,p+Z*.04,.049,'scale',8)
    b.rod(p+.037*Z,p+.265*Z,.047,material,12)
    for i in range(4):
        a=p+Z*(.074+i*.047)
        r=.087-i*.005
        # Undercut porcelain skirts
        b.rod(a-Z*.006,a+Z*.005,r-.004,material,12,r)
        b.rod(a+Z*.005,a+.029*Z,r,material,12,.051,caps=False)
    b.rod(p+.255*Z,p+.277*Z,.069,'brite',10)
    b.rod(p+.281*Z,p+.315*Z,.06,material,10,.05)
    tuft(b,p+.306*Z,.049)
    if index%2==0:tuft(b,p-X*.062-Y*.031+Z*.131,.016)
    return p+.27*Z

def cubic(a,b,c,d,steps=16):
    return [a*(1-t)**3+b*(3*t*(1-t)**2)+c*(3*(1-t)*t*t)+d*t**3 for t in np.linspace(0.,1.,steps+1)]

def jumpers(b,sets):
    for j,(a,c,d) in enumerate(zip(*sets)):
        elbow=a+X*(.29+j*.028)-Z*.31
        # Slack conductors from the incomer to the brown isolates
        path=cubic(a,a+X*.331,elbow+Z*.14,elbow,10)
        path+=cubic(elbow,elbow-Z*.471,c-X*.13-Y*.46+Z*.09,c)[1:]
        b.pipe(path,.014,'tar',7)
        b.pipe(cubic(c,c-X*.14-Y*.449,d-Y*.57-Z*.338,d),.013,'tar',7)
        count('insulated jumpers',2)
        for point,axis in ((a,X),(d,Y)):
            b.rod(point-axis*.117,point+axis*.122,.028,'tar',9)
            b.rod(point+axis*.065,point+axis*.093,.032,'gold',8)
            b.rod(point-axis*.075,point-axis*.104,.036,('tape','red','enamel')[j],8)
            b.box(point+Z*.028,(.035,.039,.027),'ox',cut=.004)
            tuft(b,point-axis*.058+Z*.029,.019)
            count('phase markers')
        u=path[5]; v=path[8]
        b.rod(u,v,.027,'ox',9)
        b.rod(path[6],path[8],.028,('tape','red','enamel')[j],9)
        for p in (a,c,d):
            b.rod(p-Z*.029,p+Z*.017,.068,'ox',10)
            b.rod(p-Z*.022,p+Z*.006,.071,'gold',10)
    # Insulated drip bight to the small isolator. Terminate on fourth head.
    a=sets[1][-1]
    c=V((PX+.105,PY-.168,4.89))
    b.pipe(cubic(a,a+X*.534-Z*.21,c+X*.083-Z*.728,c,27),.013,'tar',7)
    b.rod(c-Z*.057,c+Z*.046,.026,'zinc',10)
    count('insulated jumpers')

def crossarms(b):
    terminal=[]
    for i,(z,xmin,xmax,offs,heads) in enumerate(ARM_TABLE):
        o=V((PX,PY,z))+(X if i==0 else Y)*offs
        D=(Y-X*.114).normalized() if i==0 else X
        face=(D.cross(Z)).normalized()
        material='crossgrain' if not i else 'sawn'
        b.beam(o+D*xmin,o+D*xmax,.137,.151,material,.007)
        count('crossarm timbers')
        ledge(b,o+D*xmin+Z*.069,o+D*xmax+Z*.069,.083,25)
        b.beam(o-D*.094-Z*.072,o+D*.094-Z*.072,.165,.023,'ox')
        for t in (xmin+.071,xmax-.068):
            p=o+D*t
            b.beam(p-D*.019,p+D*.019,.149,.163,'ox' if i!=1 else 'zinc')
            bolt(b,p+face*.074,face,.018,'ox',True)
            tuft(b,p+.078*Z-face*.049,.046)
        for t in (xmin+.251,xmax-.183):
            q=o+D*t+face*.082
            r=o+face*.077-Z*(.53 if i else .42)
            b.beam(q,r,.045,.024,'zinc',.004)
            if t==xmin+.251:
                b.beam(r,r-(X if i==0 else Y)*offs,.073,.055,'ox')
                bolt(b,r+face*.013,face,.016,'ox',i==1)
            bolt(b,q+face*.013,face,.02,'brite',i==2)
        b.rod(o-face*.35,o+face*.089,.028,'ox',9)
        bolt(b,o+face*.083,face,.023,'brite',True)
        if i>0:
            k=random.Random(5256+i)
            for j in range(41):
                x=k.uniform(xmin+.015,xmax-.116)
                q=o+D*x+face*k.uniform(.0687,.0698)+Z*k.uniform(-.057,.049)
                l=k.uniform(.017,.095)
                h=k.uniform(.002,.009)
                face_patch(b,[q,q+D*l*.34+Z*h,q+D*l+Z*h*.27,q+D*l*.59-Z*h*.51],
                           k.choice(('tar','bared','sawn')))
            for t in (xmin+.071,xmax-.068):
                q=o+D*t+face*.078
                for j in range(3):
                    v=q+D*(.013*(j-1))
                    h=.044+.022*k.random()
                    face_patch(b,[v-.007*D,v-Z*h+.004*D,v+.008*D],'scale' if j==1 else 'rust')
                count('timber bolt runs')
        tips=[]
        for j,offset in enumerate(heads):
            p=o+D*offset
            shade='porcelain' if i!=1 else 'glaze'
            if (i,j) in ((1,1),(2,2)):shade='ivory'
            tip=insulator(b,p+Z*.071,shade,j)
            # Rim glaze surviving on one side of the ceramic skirts.
            if j in (0,2):
                for level in (0,2,3):
                    z=.155+.047*level
                    r=.084-.005*level
                    phase=2.77+.41*((i+j+level)%3)
                    lip=[p+Z*z+(X*cos(a)+Y*sin(a))*r for a in np.linspace(phase,phase+1.374,7)]
                    b.pipe(lip,.0085,'snow' if (j+level)%3 else 'ice',4)
                    if not level:icicle(b,lip[2],.009,.052)
                    count('glazed ceramic rims')
            bolt(b,p-Z*.077,-Z,.026,'ox',j==1)
            tips.append(tip)
        terminal.append(tips)
    jumpers(b,terminal)
    brace=V((PX-.116,PY-.023,4.401))
    b.beam(brace,(PX-1.24,PY+.16,5.431),.085,.059,'zinc')
    b.box(brace,(.124,.182,.11),'ox',cut=.012)
    bolt(b,brace-Y*.093,-Y,.024)
    count('extra pole brace')
    return terminal[0][:3],terminal[2]

def isolator():
    """Field disconnect, weatherhead, earth bond and the downlead staples."""
    b=Batch('isolator')
    axis=V((.70,-.714,0)).normalized()
    U=Z.cross(axis)
    R=Matrix((U,-axis,Z)).transposed()
    origin=V((PX,PY,2.958))
    def p(x=0,z=0,y=0):return origin+axis*y+Z*z+U*x
    for h in (-.229,.222):
        b.box(p(0,h,.155),(.479,.073,.058),'ox',R,.007)
        for d in (-1,1): bolt(b,p(.207*d,h,.193),axis,.017,'brite',True)
    b.box(p(0,0,.249),(.35,.154,.549),'lacquer',R,.007)
    b.box(p(0,0,.329),(.342,.016,.546),'tar',R,.004)
    b.box(p(0,-.003,.346),(.342,.028,.531),'zinc',R,.005)
    b.box(p(0,.272,.277),(.396,.225,.036),'ox',R,.005)
    ledge(b,p(-.196,.284,.305),p(.198,.284,.305),.102,17)
    for x in (-.147,-.116,.052,.129):
        tuft(b,p(x,.286,.382),rng.uniform(.018,.035))
    for z in (-.176,.17):
        b.rod(p(-.172,z+.046,.346),p(-.172,z-.046,.346),.021,'ox',10)
        bolt(b,p(.143,z,.361),axis,.012,'ox',True)
        corrosion(b,lambda dx,dz,t:p(.143+dx,z+dz,.36+t),.026,.07)
    # Sun-faded stamped number, warning lightning and inspection strip
    b.box(p(0,.147,.361),(.205,.004,.087),'ox',R)
    text_face('NS '+base.SITE_NO,p(0,.148,.365),.152,.05,'enamel',R)
    for r,y,m in ((.097,.363,'ink'),(.082,.364,'yellow')):
        b.plate([p(x*r,z*r-.041,y) for x,z in [(-1,-.793),(1,-.793),(0,.91)]],axis*.0007,m)
    face_patch(b,[p(x,z-.04,.366) for x,z in ((.022,.046),(-.002,.045),(-.027,-.009),(-.003,-.006),(-.015,-.052),(.029,.009),(.001,.004))],'ink')
    for j in range(3):
        b.box(p(-.031,-.16-j*.024,.364),(.179,.011,.01),'ox',R,.003)
    b.box(p(.136,-.05,.393),(.038,.068,.143),'ox',R,.006)
    b.rod(p(.136,-.064,.395),p(.144,-.007,.473),.013,'brite',9)
    b.rod(p(.144,-.007,.463),p(.144,.047,.498),.023,'red',9)
    count('pole disconnect cabinets')
    for x in (-.073,.077):
        b.rod(p(x,-.267,.247),p(x,-.353,.247),.042,'ox',10)
        b.rod(p(x,-.321,.247),p(x,-.347,.247),.045,'brite',8)
        q=p(x,-.344,.247)
        if x<0:
            end=V((PX-.105,PY-.145,2.192))
            b.pipe(cubic(q,q-.225*Z,end+.086*Z,end)+[end-2.61*Z],.022,'tar',8)
            for z in (.931,1.522,2.046):
                t=V((end.x,end.y,z))
                b.rod(t-.025*Z,t+.025*Z,.028,'brite',9)
                b.beam(t,V((PX,PY,z)),.022,.027,'ox')
        else:
            end=V((PX+.181,PY-.083,2.57))
            b.pipe(cubic(q,q-.734*Z,end-.733*Z,end)+[end+1.25*Z],.016,'lead',8)
            q=end+1.25*Z
            c=V((PX+.105,PY-.168,4.89))
            b.pipe(cubic(q,q+.47*Z,c-.28*Z,c),.018,'lead',8)
            for h in (.168,.62,1.106):
                t=end+Z*h
                b.beam(t,t-X*.142,.021,.03,'ox')
                b.rod(t-.021*Z,t+.021*Z,.021,'brite',9)
        count('downlead conduits')
    b.make()

def service_loop(o,D):
    """Coil of spare insulated lead tied to an iron. One tail has come loose."""
    k=random.Random(418)
    A=Z.cross(D)
    b=Batch('spare_drop')
    def wire(a,j):
        width=.127+.007*j
        height=.225+.012*j
        return (o+D*(width*sin(a)*(1-.18*cos(a))+.009*sin(a*3.+j)*sin(a))
                +Z*(height*(cos(a)-1)+.031+.006*j)
                +A*((j-1)*.021+.009*cos(a*2.+.3*j)))
    for j in range(3):
        b.pipe([wire(a,j) for a in np.linspace(0,tau,34)[:-1]],.011,'lead' if j!=2 else 'tar',6,True)
        count('stowed cable turns')
    for a,w,mat in [(.149,.026,'tar'),(1.47,.018,'tape'),(3.92,.032,'tar'),(4.045,.011,'serge')]:
        c=wire(a,1)
        u=(wire(a+.1,1)-wire(a-.1,1)).normalized()
        b.rod(c-u*w,c+u*w,.039,mat,9,.036)
        b.box(c-A*.034,(.022,.019,.026),'ox' if mat=='tar' else 'brite',cut=.003)
    # Free ends turned up and capped, one secured to the outer turn.
    for j in (0,2):
        c=wire(2.19+j*.86,j)
        q=c-Z*(.208-.037*j)+D*(.069-.081*j)
        path=cubic(c,c-Z*.068-A*.031,q+Z*.092-D*.024,q,9)
        b.pipe(path,.011,'lead',6)
        u=(path[-1]-path[-2]).normalized()
        b.rod(q-u*.038,q+u*.004,.014,'serge' if not j else 'test_card',7)
        b.rod(q-u*.013,q+u*.014,.015,'tar',7)
    # Snow on the shoulder of the coil.
    for a in (-.45,.39,.58):
        c=wire(a,1)+Z*.013
        nodules(b,c,.024,k.uniform(1.35,1.98))
    ob=b.make(o)
    for f in range(-1,126,3):
        t=f-1.6
        ob.rotation_euler=(.028+.041*sin(.338*t),-.055-.155*gust(t)+.074*sin(.303*t-.87),
                           .04*cos(.295*t)+.113*sin(.171*t))
        ob.keyframe_insert('rotation_euler',frame=f)
    count('swinging service coils')

def pole_fittings(b,radius):
    """Line crew hardware and nails left after moving an old downlead."""
    k=random.Random(1564)
    D=V((.662,-.749,0)).normalized()
    U=Z.cross(D)
    R=Matrix((U,-D,Z)).transposed()
    def loc(z,s=0,h=0):
        return V((PX,PY,z))+D*(radius(z)+h)+U*s
    for z,s in ((3.39,.048),(3.752,-.04),(4.245,-.056),(4.327,-.054),(4.641,.036),(5.625,-.067)):
        p=loc(z,s,-.025)
        c=loc(z-k.uniform(.001,.017),s+.004,k.uniform(.013,.039))
        b.rod(p,c,.0056,'scale',6)
        v=(c-p).normalized()
        b.rod(c-.005*v,c+.004*v,.013,'rust',7)
        count('pulled nails')
    # Brass survey disc stamped with the line identifier.
    q=loc(4.199,-.023)
    b.rod(q-D*.018,q+D*.008,.067,'scale',16)
    b.rod(q+D*.007,q+D*.012,.063,'gold',16)
    b.rod(q+D*.011,q+D*.013,.055,'test_card',16)
    text_face('B7',q+D*.014,.078,.045,'ink',R)
    for s in (-1,1):
        o=q+Z*.043*s
        b.rod(o+D*.012,o+D*.02,.0077,'ox',6)
    count('survey discs')
    # Abraded sapwood either side of the band, pry marks and old paint.
    for j in range(92):
        angle=k.uniform(-1.83,.183)
        z=k.uniform(3.231,5.54)
        d=X*cos(angle)+Y*sin(angle)
        t=Z.cross(d)
        def at(z):return V((PX,PY,z))+(radius(z)+.00086)*d
        h=k.uniform(.034,.363)
        r=k.uniform(.0012,.0056)
        p=at(z)
        m=at(z-h*.41)+t*k.uniform(-.007,.007)
        q=at(z-h)
        face_patch(b,[p,m+t*r,q+t*r*.26,m-t*r*.61],k.choice(('tar','scale','bared','grain')))
    # Galvanised split weather sleeve on the disconnect riser.
    for s in (0,1):
        a=V((PX+.181,PY-.083,3.346+.261*s))
        b.rod(a,a+Z*.255,.023,'zinc' if s else 'undercoat',9)
        for z in (.009,.222):
            c=a+Z*z
            b.rod(c,c+Z*.025,.027,'ox' if s else 'copper',9)
            b.rod(c+Z*.002,c+Z*.01,.028,'brite',8)
        b.box(a+D*.021+Z*.134,(.011,.008,.18),'scale',R)
        count('conduit sleeves')
    a=V((PX+.181,PY-.083,3.87))
    for z in (.013,.039):
        b.rod(a+Z*z,a+Z*(z+.014),.021,'tape',8)
    # Folded offcut from a metal strap flares outward.
    o=loc(3.68,-.04,.003)
    b.strip([[p-Z*.018,p+Z*.018,p+Z*.018+D*.003,p-Z*.018+D*.003]
             for p in (o,o-U*.075-D*.014,o-U*.126-Z*.018,o-U*.146-Z*.014+D*.051)],'ox',True)
    count('bent strap ends')

def service_pole():
    b=Batch('creosote_pole')
    top=V(base.POLE)
    foot=V((PX,PY,base.grade(PX,PY)-.41))
    def radius(z): return .163-.054*(z-foot.z)/(top.z-foot.z)
    b.rod(foot,top,.163,'grain',32,.109)
    count('timber service pole')
    ledge(b,top-X*.115,top+X*.11,.142)
    pole_fittings(b,radius)
    for z,L in ((1.66,.54),(3.31,1.53),(5.15,.797)):
        p=V((PX,PY,z))
        wind_rime(b,p,p+Z*L,radius(z+.5*L),.472,.035)
    # Grain checking down the sun side of a reclaimed cedar pole
    for j in range(WOOD_CHECKS):
        z=rng.uniform(.6,6.62)
        h=rng.uniform(.08,.57)
        a=rng.uniform(-2.,.41)
        d=X*cos(a)+Y*sin(a)
        q=Z.cross(d)
        def point(k):return V((PX,PY,k))+radius(k)*d
        m=point(z)
        v=point(z-h)
        body=m.lerp(v,.31)+d*.001
        w=q*rng.uniform(.002,.0061)
        face_patch(b,[m+d*.0013,body+w,v+d*.0016,body-w],'tar' if j%3 else 'sawn')
    for i,z in enumerate(BAND_HEIGHTS):
        p=V((PX,PY,z))
        r=radius(z)+.007
        b.rod(p-Z*.022,p+Z*.022,r,'ox' if i%3 else 'zinc',18)
        if i<3 or i>=6:
            n=V((sin(.084*i+.14),-cos(.084*i+.14),0))
            b.box(p+n*r,(.078,.03,.055),'scale' if i%4==1 else 'ox',Matrix.Rotation(.084*i+.14,3,'Z'),.003)
            bolt(b,p+n*(r+.016),n,.016,'brite',i%4==1)
        count('pole staples and clamps')
    for j,z in enumerate(PEGS_Z):
        start=V((PX,PY,z))
        d=(X+Y*.71).normalized()*(-1 if j%2==0 else 1)
        tip=start+d*rng.uniform(.27,.352)+Z*.021
        b.rod(start,tip,.017,'ox',8)
        b.rod(tip-Z*.012,tip+Z*.034,.023,'rust' if j==2 else 'zinc',8)
        if j%3:ledge(b,start+d*.133+Z*.013,tip+Z*.012,.028,7)
        tuft(b,tip+Z*.02,.022)
        count('climbing pegs')
        if j==5:service_loop(tip-d*.056,d)
    b.make()
    isolator()
    b=Batch('dead_end_arms')
    ins=crossarms(b)
    b.make()
    return ins

# ---- Baked motion. Absolute keys, in frame order, so any farm frame is seekable.
def morph(b,coords,step=3,pivot=None):
    """Bake a fixed topology callback. coords(frame) returns xyz in vertex order.
    Include a sample beyond either end of the shot for interpolation. Absolute
    key blocks have ten evaluation units per block regardless of frame stride.
    """
    def points(f):
        return np.ascontiguousarray(coords(f),dtype=np.float32).reshape(-1,3)
    b.v=points(0).tolist()
    ob=b.make(pivot)
    basis=ob.shape_key_add(name='FENCE_rest',from_mix=False)
    keys=ob.data.shape_keys
    keys.name=b.name+'_deformation'
    keys.use_relative=False
    basis.interpolation='KEY_CATMULL_ROM'
    for f in range(step,base.FRAMES[1]+step+1,step):
        k=ob.shape_key_add(name='FENCE_f%03d'%f,from_mix=False)
        k.interpolation='KEY_CATMULL_ROM'
        a=points(f)
        if pivot is not None:a-=np.array(tuple(pivot),dtype=np.float32)
        k.data.foreach_set('co',a.ravel())
    last_sample=f
    for f in (0,last_sample):
        keys.eval_time=10*f/step
        keys.keyframe_insert('eval_time',frame=f)
    action=keys.animation_data.action
    for point in action.fcurves[0].keyframe_points:point.interpolation='LINEAR'
    return ob

def line_point(f,u,start,end,i,outbound):
    t=f-2*u-.36*i
    pulse=gust(t)
    wave=sin(.201*t-4.6*u+.82*i)+.38*sin(.49*t-6.1*u)
    if outbound:
        shift=.105+(.238,.327,.257)[i]*pulse+.044*wave+.035*sin(t*.344+1.47*i-4.26*u)
        sag=(1.056,.719,.641)[i]-(.119,.097,.173)[i]*pulse+.053*sin(.214*t+1.82*i)
        delta=V((shift,0,-sag))
    else:
        shift=.141+.39*pulse+.083*wave
        sag=(1.434,1.17,1.021)[i]-.13*pulse+.115*cos(.171*t+1.42*i)
        delta=V((0,shift,-sag))
    return start.lerp(end,u)+4*u*(1-u)*delta

def frozen_drop(b,length,i):
    """Ice and cloth friction tape travel with the service conductor. The
    formation axis compensates for the local cable slope on the unloaded run."""
    k=random.Random(18947+13*i)
    clusters=(((.208,3),(.277,2),(.519,2)),((.245,3),(.382,3),(.572,1)),
              ((.159,2),(.289,2),(.446,3)))
    for start,n in clusters[i]:
        a=start*length
        # Ice clings to the left, upper surface of the jacket.
        length0=k.uniform(.072,.116)*n
        rows=[]
        for j in range(n*3+2):
            t=j/(3*n+1)
            r=k.uniform(.016,.031)*(.39+.66*sin(t*pi)**.47)
            c=X*(a+length0*t)+Y*.004+Z*.012
            rows.append([c+r*(Y*u+Z*v) for u,v in ((-.71,-.41),(.82,-.64),(.59,.55),(.07,.96),(-.78,.43))])
        b.strip(rows,'snow')
        for j in range(n):
            x=a+length0*(j+k.uniform(.18,.82))/n
            c=X*x-Y*.003
            r=k.uniform(.011,.021)
            h=k.uniform(.027,.128)
            slope=(-1.82-4*(1.056,.719,.641)[i]*(1.-2*x/length))/length
            shift=-slope+k.uniform(-.026,.047)
            rows=[]
            for t,w in ((1.,.148),(.77,.263),(.17,.83),(.0,1.174)):
                p=c+(shift*X+Y*.018-Z)*(h*t)
                rows.append([p+r*w*k.uniform(.77,1.13)*(X*cos(aa)+Y*sin(aa)) for aa in (0,1.21,2.43,3.62,5.024)])
            b.strip(rows,'ice',True)
            count('service icicles')
    if i==0:
        # Cross wrap and lifting tail on the low, spliced phase.
        a=length*.342
        path=[X*(a+.056+.113*t)+(Y*cos(t*24)+Z*sin(t*24))*(.032-.012*t) for t in np.linspace(0.,1.,34)]
        b.pipe(path,.007,'tar',5)
        b.strip([[X*(a+x)+Y*y+Z*(z+d)+Y*h for d,h in ((-.014,0),(.014,0),(.014,.004),(-.014,.004))]
                 for x,y,z in ((.14,.015,0),(.133,.047,-.026),(.129,.072,-.052),(.112,.069,-.084))],'tape',True)
        count('insulated splice wraps')
    # A short ID band at the strain clamp, with bunched tape behind it.
    for j in (0,1):
        x=.498+.075*j+.108*i
        b.rod(X*x,X*(x+.041),.021,('tape','enamel','red')[i] if not j else 'ox',8)
        b.rod(X*x,X*(x+.009),.022,'tar',7)
        count('line identity bands')


def cable_details(b,length,r,outbound,i):
    """Work on a straight cable, then transport clamps and ice with its tangent."""
    # Dead-end grips are wrapped in aluminium at the strain point.
    tip=length if outbound else 0.
    direc=-1 if outbound else 1
    o=X*tip
    def axial(u):return o+X*(u*direc)
    b.rod(axial(.009),axial(.117),r*2.32,'tar',9,r*1.54)
    b.rod(axial(.081),axial(.104),r*2.17,'ox',9)
    b.rod(axial(.097),axial(.153),r*1.95,('tape','enamel','red')[i],9,r*1.46)
    b.rod(axial(.146),axial(.227),r*1.48,'tar',8,r*1.21)
    b.pipe([axial(.171+.252*t)+r*1.16*V((0,cos(41*t),sin(41*t))) for t in np.linspace(0.,1.,39)],.0051,'zinc',3)
    count('helical strain grips')
    if outbound:
        frozen_drop(b,length,i)
        b.rod(X*.096,X*.207,.023,'ox',8,.019)
        for x in (.132,.157,.182):b.rod(X*x,X*(x+.01),.025,'zinc',9)
    if outbound and i==0:
        # A single old in-line compression joint with surviving heat-shrink.
        u=length*.342
        for s in (-1,1):
            b.rod(X*u,X*(u+.148*s),.031,'tar',10,.019,caps=False)
            b.rod(X*(u+s*.085),X*(u+s*.116),.025,'tape' if s<0 else 'ox',9)
            b.rod(X*(u+s*.021),X*(u+s*.074),.031,'zinc',9)
        b.rod(X*(u-.027),X*(u+.027),.036,'ox',10)
        count('compression joints')
    # Iced windward crests. Break them up so spans never read as white ribbons.
    high=length-.53 if outbound else 2.4
    for j in range(5 if outbound else 3):
        first=rng.uniform(.217,high-.28)
        run=rng.uniform(.102,.517)
        rows=[]
        angle=rng.uniform(.41,1.19)
        for k in range(10):
            t=k/9
            c=X*(first+run*t)+V((0,cos(angle),sin(angle)))*r*.923
            w=rng.uniform(.47,1.224)*sin(pi*(.028+.934*t))**.56
            rows.append([c+r*w*(Y*y+Z*z) for y,z in ((-.83,-.36),(.287,-.49),(.64,-.18),(.39,.56),(-.439,.744),(-.76,.291))])
        b.strip(rows,'ice' if j%3 else 'snow',True)
        if j%3==0:
            p=X*(first+run*.6)+Y*r*.94
            icicle(b,p,.0083,rng.uniform(.032,.08))
        count('iced conductor patches')

def drops(incoming,outgoing):
    for i in range(FEEDS):
        for outbound in (False,True):
            a=outgoing[i] if outbound else incoming[i]
            dest=V(base.SERVICE) if outbound else V((-22.82,-12.61+i*1.71,6.14+i*.29))
            if outbound:dest+=V((.038*(i-1),-.015,.021*(i-1)-.012))
            span=Batch(('service_' if outbound else 'feeder_')+str(i))
            steps=42 if outbound else 29
            length=(dest-a).length
            radius=.015 if outbound else .019
            span.pipe([X*(length*t/steps) for t in range(steps+1)],radius,'lead',7)
            cable_details(span,length,radius,outbound,i)
            params=np.array(span.v)
            pos=np.clip(params[:,0]*(steps/length),0,steps-.000001)
            ix=np.floor(pos).astype(int)
            blend=(pos-ix)[:,None]
            def interp(a):return a[ix]*(1-blend)+a[ix+1]*blend
            def coords(f):
                path=[line_point(f,t/steps,a,dest,i,outbound) for t in range(steps+1)]
                a0=np.array(path)
                tangent=np.gradient(a0,axis=0)
                tangent/=np.linalg.norm(tangent,axis=1,keepdims=True)
                U=np.cross([0,0,1],tangent)
                U/=np.linalg.norm(U,axis=1,keepdims=True)
                W=np.cross(tangent,U)
                return interp(a0)+interp(U)*params[:,1:2]+interp(W)*params[:,2:3]
            morph(span,coords,LINE_KEY_STEP)
            count('outgoing service spans' if outbound else 'incoming feeder spans')

def swivel():
    b=Batch('collar_and_clevis')
    pin=V(base.SOCK)
    b.rod(pin-X*.151,pin,.036,'ox',10)
    b.rod(pin-Z*.147,pin+Z*.139,.044,'zinc',12)
    for s in (-1,1):
        b.rod(pin+Z*s*.089,pin+Z*s*.12,.055,'gold',12)
        b.beam(pin+Z*s*.067,pin-X*.132+Z*s*.165,.036,.057,'ox')
    b.rod(pin-Z*.157,pin+Z*.162,.028,'ox',10)
    b.make()
    p=pin+X*.374
    b=Batch('bridle')
    b.rod(pin,p-X*.162,.017,'zinc',10)
    b.rod(pin+X*.102,p-X*.229,.022,'gold',10)
    ring=[p+Y*.243*cos(t*tau/SOCK_COLS)+Z*.243*sin(t*tau/SOCK_COLS) for t in range(SOCK_COLS)]
    b.pipe(ring,.009,'brite',7,True)
    for q in ring[::4]:
        b.rod(pin+X*.194,q,.005,'tar',6)
        b.rod(q-X*.012,q+X*.027,.016,'gold',8)
        b.rod(q-X*.016,q-X*.011,.011,'ox',6)
        norm=(q-p).normalized()
        b.rod(q+X*.019+norm*.002,q+X*.019+norm*.018,.02,'gold',12)
        b.rod(q+X*.019+norm*.016,q+X*.019+norm*.022,.011,'tar',12)
        b.pipe([q-X*.038,q-X*.017+norm*.023,q+.018*X+norm*.026,q+.026*X],.004,'brite',6)
        count('bridle eyelets')
    ob=b.make(pin)
    for f in range(0,125,3):
        ob.rotation_euler.z=.132+.071*sin(f*.129)+.041*sin(.217*f+1.11)+.071*gust(f)
        ob.keyframe_insert('rotation_euler',frame=f)
    count('swivel mast with bridle')
    return ob,p-pin

def tape_colour(u):
    return 'salt' if BANDS[0]<=u<BANDS[1] or BANDS[2]<=u<BANDS[3] else 'nylon'

def cloth_pattern(b):
    # Draft the open cone in axial, angular and normal coordinates.
    n=SOCK_COLS
    m=SOCK_ROWS
    for j in range(m+1):
        for k in range(n):
            b.v.append((j/m,k*tau/n,0))
    for j in range(m):
        for k in range(n):
            a=j*n+k;d=j*n+(k+1)%n
            if k in TAIL_SLITS and j>=m-4+int(k in (2,12,26)):continue
            b.face((a,d,d+n,a+n),tape_colour((j+.5)/m),True)
    count('torn windsock seams',len(TAIL_SLITS))
    # Rolled and gathered hoops at the mouth, colour changes and tail.
    for j,u in enumerate((.006,*BANDS)):
        width=.011 if not j else .0045
        for side in (-1,1):
            t=u+side*width*.57
            seam=[[(t-width*.47,k*tau/n,.001),(t,k*tau/n,.0038),(t+width*.47,k*tau/n,.001)] for k in range(n)]
            b.strip(seam,'seam' if tape_colour(t)=='nylon' else 'thread',False,True,True)
            count('sewn cloth seams')
    # Flat-felled gores. Each band overlaps the adjacent band by one hem.
    for k in GORE_EDGES:
        theta=k*tau/n
        for s,e in zip((0,*BANDS),(*BANDS,1.)):
            rows=[[(u,theta-.033,.0007),(u,theta,.0037),(u,theta+.033,.0008)] for u in np.linspace(s,e,1+round((e-s)*m))]
            b.strip(rows,'seam' if tape_colour((s+e)*.5)=='nylon' else 'thread')
            count('sewn cloth seams')
    # Delaminated selvedges along the rips, alternating pale and dark.
    for k in TAIL_SLITS:
        for delta in (0,1):
            a=(k+delta)*tau/n
            side=1 if delta else -1
            rows=[[(u,a,.0016),(u,a+side*.047,.003),(u,a+side*.013,-.002)]
                  for u in np.linspace(.94,1,5)]
            b.strip(rows,'thread' if (k+delta)%4==1 else 'seam')
    for k in FRAY_EDGES:
        for v in range(THREADS_PER_EDGE):
            theta=k*tau/n+rng.uniform(-.031,.031)
            length=rng.uniform(.017,.062)
            rows=[]
            for t in np.linspace(0,1,6):
                value=theta+.09*t*sin(theta*3+t*5+v)
                rows.append([(1+length*t,value+offset,.002+t*t*.018) for offset in (-.017,.017,0)])
            b.strip(rows,'nylon' if v else 'thread')
            count('frayed threads')

def ripstop(param,f):
    # Advect wind pressure along the sock. Integrate unit tangents so folding
    # shortens projection without telescoping the bands or stretching the hem.
    u,th,h=param.T
    t=np.linspace(0,1.10,111)
    delayed=f-3.14*t
    # Nylon retains air a few frames beyond the narrow peaks. Avoid a
    # discontinuity when it fills in back-to-back gusts late in the shot.
    pulse=sum(amp*np.exp(-((delayed-t0)/w)**2)
              for amp,t0,w in zip(SOCK_PRESSURE,base.GUSTS,SOCK_PULSE_WIDTHS))
    wind=np.clip(.17+.71*pulse+.034*np.sin(.177*delayed-.62)+.025*np.cos(.094*delayed+.93),.014,1.)
    pitch=-(.104+(.33+.939*t**1.1)*(1.-wind)**1.54)*np.minimum(1.,t*5.)
    pitch+=.125*wind+.114*t*np.sin(.284*f-7.*t+.71)+.121*t**2*np.sin(.407*f-11.*t)
    pitch+=.204*t**5*np.sin(.623*f-16.1*t+1.14)+.082*t**3*np.cos(.509*f-20.4*t)
    yaw=t*(.119*np.sin(.24*f-4.7*t)+.14*np.sin(.411*f-10*t+.72))
    delta=np.stack([np.cos(pitch)*np.cos(yaw),np.cos(pitch)*np.sin(yaw),np.sin(pitch)],axis=1)
    center=(np.cumsum(delta,axis=0)-.5*(delta+delta[0]))*(SOCK_LENGTH*.01)
    spine=np.stack([np.interp(u,t,axis) for axis in center.T],axis=1)
    ang=np.interp(u,t,pitch)*np.minimum(1.,u*10.);az=np.interp(u,t,yaw)
    press=np.interp(u,t,wind)
    k=np.minimum(1.,4*u)
    loose=(1-press)*k
    phase=u*20.84-f*.546
    fringe=np.clip((u-.899)/.101,0.,1.)**2
    # Creases migrate diagonally. The unsupported seven tabs run at
    # different phases, with progressively more travel towards the cut.
    spine[:,0]+=.006*k*np.cos(5*th+u*19+phase*.34)
    spine[:,0]+=fringe*(.026*np.sin(5*th+.48)+.013*np.cos(9*th+phase*.61))
    spine[:,1]+=fringe*(.031*np.cos(3*th+phase)+.012*np.sin(6*th-phase*.673))
    spine[:,2]+=fringe*(.041*np.sin(3*th+phase*.91)+.016*np.cos(7*th+phase))
    # Four long creases, many little bias wrinkles and a pitching trailing lip.
    rad=.243-.138*u
    a=th+u*(.22*np.sin(phase*.5)+.32*np.sin(f*.167-u*5.4))
    folds=(.046+.115*loose)*k*(np.cos(4*a+1.6*u)+.65*np.cos(9*a+phase+u*3.))
    folds+=k*(.018+.033*loose)*np.sin(14*th+4.8*u+np.cos(phase))
    folds+=k*(.049+.081*loose)*np.sin(phase-2.47*np.sin(a*2.)+1.73*np.cos(3.7*u))
    folds+=k*(.023+.022*loose)*np.sin(phase*2.17+.94*np.cos(a*5.)-a*4)
    rad=rad*(1+folds)+h
    # Collapse across tilted minor axis. Widen along the fold to keep girth.
    roll=.31*np.sin(phase*.37-.65)+u*.42
    crush=(.375+.367*u)*loose*(.88+.16*np.sin(phase))
    ty=rad*np.cos(a-roll)*(1+.48*crush)
    tz=rad*np.sin(a-roll)*(1-crush)
    y=ty*np.cos(roll)-tz*np.sin(roll)
    z=ty*np.sin(roll)+tz*np.cos(roll)
    axial=np.cos(ang)
    return spine+np.stack([-y*np.sin(az)-z*np.sin(ang)*np.cos(az),
                            y*np.cos(az)-z*np.sin(ang)*np.sin(az),z*axial],axis=1)

def windsock():
    swivel_ob,mouth=swivel()
    b=Batch('vermillion_ripstop')
    cloth_pattern(b)
    needlework(b)
    params=np.array(b.v)
    cloth=morph(b,lambda f:ripstop(params,f),FABRIC_KEY_STEP)
    attr=cloth.data.attributes.new(name='FENCE_pattern',type='FLOAT_VECTOR',domain='POINT')
    u,angle,_=params.T
    uvw=np.stack((u*SOCK_LENGTH,.231*np.cos(angle),.231*np.sin(angle)),axis=1)
    attr.data.foreach_set('vector',np.asarray(uvw,dtype=np.float32).ravel())
    cloth.parent=swivel_ob
    cloth.location=mouth
    count('animated tapered windsock')

def build():
    """Add only FENCE. Keep geometry in the saved file for arbitrary frame order."""
    global group,rng,ice_rng
    group=bpy.data.collections.new('FENCE')
    bpy.context.scene.collection.children.link(group)
    rng=random.Random(SEED)
    ice_rng=random.Random(ICE_SEED)
    run_counts.clear()
    surfaces()
    posts=fencing()
    gates(posts)
    drops(*service_pole())
    windsock()
    gate_footings()
    print('FENCE features',dict(run_counts))
