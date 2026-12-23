"""LM-5 descent stage.  Details live on the existing Eagle pivots in metres.
S3 looks in from -X past the right leg. S6 looks in at bays 2, 3 and 4.
All geometry and material coordinates move with the craft, including the
rolled finish of the engine. A short inertial flex of a folded seam is
keyed to pad load. There is no air movement or motion in the final hold.
"""
from math import sin, cos, pi, tau, sqrt, exp, tan, radians
from random import Random
import bpy
from mathutils import Vector
import shared
import base as B

SEED = 11405921
N_BAYS, N_JOINTS = 8, 4
BELL_STEPS = 240
AP = 2.060                           # LM-5 beam face in shared.eagle
HALF = AP * tan(pi/8)
FLOOR = B.DECK_Z - 1.65
DISCOLOUR = ((.69,.22), (2.75,.19), (3.50,.17))
HEAT_BREAK = ((.29,.27), (1.03,.143), (2.81,.18))
V = Vector
FRAME_SEED = 900
RADAR_SIDES = 4
CLOSURE_SNAPS = 12
RADAR_RIVETS = 7
BELLOWS_SEAMS = 8
WELD_COUNT = 4
RADAR_BAYS = (1,3)
STRAPS = ((-.556,-.431,.589),(-.608,-.446,.603),(-.565,-.457,.535),(-.548,-.417,.568))

# Locations measured in each 45 degree bay. No decal or equipment is moved.
SIDE_RANGE=(1.72,3.075)
# x, z, angle in degrees, length in mm. Staggered tape along closure lines.
TABS=(
    [(-.638,1.766,18,75),(.634,1.78,-24,72)],
    [(-.756,1.775,64,86),(-.61,2.22,9,67),(.731,1.785,-15,86)],
    [(-.73,2.5,79,101),(.365,1.805,-7,66),(.693,2.15,-31,101)],
    [(-.517,1.797,-63,98),(-.642,2.524,-6,111),(-.377,2.235,-24,61),(.58,2.227,40,76),
     (.734,2.581,91,98),(.43,1.794,22,62),(-.729,1.94,48,71),(.599,2.26,10,55)],
    [(-.475,1.82,12,88),(.683,2.571,102,84)],
    [(-.769,2.3,9,85),(-.604,1.768,-15,72),(.625,1.76,56,66),(.733,2.198,65,64)],
    [(-.53,1.795,43,99),(.577,1.811,-8,109)],
    [(-.704,1.789,13,80),(-.708,1.828,71,104),(.672,1.76,-34,85),(.614,2.035,78,74)])
OVERLAPS=(2,7,9,12,16,20,24)
# Positions of bottom corners. A flap is secured at its head, free along
# the uneven lower edge. The flap on the right laps its neighbour at the seam.
LAPS={3:[(-.851,-.416,2.71,2.742),(-.437,.549,2.626,2.675),(.527,.85,2.748,2.72)],
      5:[(-.85,.249,2.68,2.647),(.235,.853,2.727,2.631)]}
# Small washers at sewn attachment points, pressed into the actual folded
# surface. Avoid a regular dot pattern on the uninterrupted areas.
ATTACH_POINTS=((-.709,2.042),(-.485,2.136),(-.391,1.869),(-.419,2.519),
               (-.235,2.482),(.307,2.456),(.622,2.404),(.667,2.043),
               (.483,1.944),(.438,2.005),(.199,1.834),(-.052,2.593))
# Additional samples per sheet unit on tension lines in the aft-facing shot.
REAR_EDGE_DENSITY = 61
HEAD_SNAPS = (.036,.208,.444,.689,.956)
HEAD_TABS = ((.03,.22),(.934,.13),(.32,.925))
GUARD_ARC = radians(47)
GUARD_L = 1.185
GUARD_RIVETS = (34,22)
FLOOR_BREAKS = {2:.22,4:.59,6:.33,7:.617}
HEAT_GATHERS = {4:(.91,),6:(.104,.90)}
BELLOWS_ANGULAR = 176

def clamp(t):
    return max(0.,min(1.,t))

def paint(m, value):
    rgba = shared._rgba(value)
    m.diffuse_color = rgba
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = rgba

def pointmix(a,b,t):
    return V(a).lerp(V(b),t)

def smoothstep(x):
    x=clamp(x)
    return x*x*(3-2*x)

def ring(r,a,z):
    return V((r*cos(a),r*sin(a),z))

class Parts(shared._Kit):
    """Use the shared kit for hard surfaces, add indexed sheets & turned parts."""
    def __init__(self):
        super().__init__('DESCENT')
        self.collection = bpy.data.collections.new(self.prefix)
        bpy.context.scene.collection.children.link(self.collection)
        self.stage = B.ob(B.DESCENT)
        self.bays = [B.ob('LM_Core.Bay %d' % i) for i in range(N_BAYS)]
        self.rng = Random(SEED)
        self.replaced = []
        self.assignments = []
        metals(self)

    def _name(self, name):
        return self.prefix + '_' + name

    def replace(self, *names):
        self.replaced.extend(B.ob('LM_Core.'+n) for n in names)

    def hide_parts(self, parent, *kinds):
        for o in parent.children:
            if o.name.startswith('LM_Core.') and o.name.split('.')[1] in kinds:
                self.replaced.append(o)

    def finish(self):
        # Do not touch a foundation until all replacement geometry has built.
        for o,mat in self.assignments:
            slot=o.material_slots[0]
            slot.link='OBJECT'
            slot.material=mat
        for o in self.replaced:
            assert not o.children and o.type in ('MESH','CURVE'),o.name
            o.hide_render=True
            o.hide_set(True)

    def rows(self,name,parent,mat,rows,closed=False,blend=0.,reverse=False,tri=False):
        """Rows progress bottom to top. blend controls how crisp the folds read."""
        n=len(rows[0])
        faces=[]
        verts=[v for r in rows for v in r]
        for j in range(len(rows)-1):
            for i in range(n if closed else n-1):
                a=j*n+i
                b=j*n+(i+1)%n
                f=(a,b,b+n,a+n)
                if reverse:f=f[::-1]
                if tri:
                    # Wrinkles break on the short diagonal. Avoid splinter
                    # facets from tessellating every warped quad the same way.
                    ac=(V(verts[f[2]])-V(verts[f[0]])).length_squared
                    bd=(V(verts[f[3]])-V(verts[f[1]])).length_squared
                    if bd<ac:f=f[1:]+f[:1]
                    faces.extend([f[:3],(f[2],f[3],f[0])])
                else:
                    faces.append(f)
        return self.folded_mesh(name,parent,mat,verts,faces,blend)

    def folded_mesh(self,name,parent,mat,verts,faces,blend):
        ob=self.mesh(name,verts,faces,mat,parent,smooth=blend<1)
        if 0 < blend < 1:
            me=ob.data
            vn=[v.normal.copy() for v in me.vertices]
            ns=[]
            for p in me.polygons:
                norm=p.normal
                ns.extend(vn[i].lerp(norm,blend).normalized() for i in p.vertices)
            me.normals_split_custom_set(ns)
        return ob

    def sheet(self,name,parent,mat,func,nu,nv,blend=.32,jitter=.23,reverse=False,tri=False):
        rows=[]
        for j in range(nv+1):
            row=[]
            for i in range(nu+1):
                d = jitter if j not in (0,nv) and i not in (0,nu) else 0.
                u=(i+self.rng.uniform(-d,d))/nu
                v=(j+self.rng.uniform(-d,d))/nv
                row.append(func(u,v))
            rows.append(row)
        return self.rows(name,parent,mat,rows,blend=blend,reverse=reverse,tri=tri)

    def turned(self,name,parent,mat,profile,n=BELL_STEPS):
        return self.rows(name,parent,mat,
            [[ring(r,i*tau/n,h) for i in range(n)] for r,h in profile],closed=True)

def film(k,grade,label,relief=1.,rough=None,colour=None,spec=None):
    """Private finish from Eagle's real foil map. Taut film has fewer microfolds."""
    mat=bpy.data.materials['LM_Core.'+shared.LM_FILMS[grade][0]].copy()
    mat.name=k._name(label)
    if colour:paint(mat,colour)
    for n in mat.node_tree.nodes:
        if n.type=='BUMP':
            n.inputs['Distance'].default_value *= relief
        if n.type=='MAP_RANGE' and rough is not None:
            n.inputs[3].default_value=rough-.10
            n.inputs[4].default_value=rough+.10
            mat.roughness=rough
        if n.type=='BSDF_PRINCIPLED' and spec is not None:
            n.inputs['Specular IOR Level'].default_value=spec
    return mat

def metals(k):
    k.ni=film(k,'nickel','Nickel quilt',.46,.285)
    k.crush=film(k,'nickel','Gathered nickel',.71,.245)
    k.inconel=film(k,'nickel','Inconel backing',.12,.614,'414147')
    k.shield=film(k,'nickel','Crinkled shield',.181,.641,'484847')
    k.shield.metallic=.843
    k.shield.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.843
    k.gold=film(k,'thin','Folded gold',.38,.228)
    k.film=film(k,'2mil','Tensioned 2 mil',.068,.157)
    # Panels behind the near diagonal and around the aft corner differ
    # in weight. The thinner folded returns run over dark doubled film.
    k.copper=film(k,'2mil','Aft corner film',.166,.168,'AF754D')
    k.honey=film(k,'2mil','Near bay film',.127,.171,'D89956')
    k.straw=film(k,'thin','Unbacked fold',.225,.218,'D9AC6B')
    k.edge_foil=film(k,'nickel','Folded seam foil',.44,.297,'948879')
    k.welt=film(k,'nickel','Fold backing',.44,.281,'AFABA1')
    k.ochre=film(k,'5mil','Girder edge',.265,.256,'985739')
    k.deep=film(k,'5mil','Copper amber',.21,.209,'AD552E')
    k.smoke=film(k,'black','Carbon cloth',.23,.64,'22232A',.18)
    k.black=film(k,'black','Black apron',.18,.685,'191C24',.12)
    # The rear apron is taut on the flat, more burnished where the
    # cover bears on its contents. Keep broad black areas between the tabs.
    k.quilt=film(k,'black','Reinforced apron',.389,.642,'1B1C20',.13)
    k.carbon=film(k,'black','Gusset fabric',.38,.62,'17181C',.105)
    k.hood=film(k,'black','Hood facing',.30,.605,'24252A',.146)
    k.fold=film(k,'black','Black binding',.26,.605,'141416',.094)
    k.fold_tape=film(k,'5mil','Folded adhesive',.34,.294,'835A33')
    k.ink=k.mat('Pyromark',shared.CARBON,.08,.67,noise=29,bump=.00011)
    k.graphite=k.mat('Graphite','242327',.57,.48,noise=38,bump=.0002)
    k.shadow=k.mat('Chamber','0B0B0C',.07,.77)
    k.dural=k.mat('Bolt alloy',shared.DURAL,.82,.34,noise=36,bump=.00011)
    k.light=k.mat('Alumina','CEC7B3',.37,.41,noise=74,bump=.00013)
    k.lock=k.mat('Clips','797676',.87,.255,noise=38,bump=.00014)
    k.tape=k.mat('Splice','8C5732',.90,.28,noise=33,bump=.00069)
    k.gum=k.mat('Adhesive','704022',.83,.39,noise=63,bump=.00042)
    k.lead=k.mat('Sleeved line','514F48',.69,.32,noise=81,bump=.00024)

# --- Engine ------------------------------------------------------------------

def rolled_finish(k,name,base,tint,metal,rough):
    """Faint circumferential rolling marks interrupted by three heat blooms.
    Alloy colour rolls off at the lip. The principal light break is a cast shadow.
    """
    m=k.mat(name,base,metal,rough)
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    p=nodes['Principled BSDF']
    def node(t,x,y):
        n=nodes.new('ShaderNode'+t)
        n.location=x,y
        return n
    tc=node('TexCoord',-1300,120)
    scale=node('VectorMath',-1090,160)
    scale.operation='MULTIPLY'
    scale.inputs[1].default_value=(8.6,8.6,137.)
    link(tc.outputs['Object'],scale.inputs[0])
    lines=node('TexNoise',-870,160)
    lines.inputs['Scale'].default_value=1.
    lines.inputs['Detail'].default_value=2.
    link(scale.outputs[0],lines.inputs['Vector'])
    b=node('Bump',-261,-280)
    b.inputs['Strength'].default_value=.45
    b.inputs['Distance'].default_value=.000126
    link(lines.outputs['Fac'],b.inputs['Height'])
    link(b.outputs[0],p.inputs['Normal'])
    metalgrain=node('TexNoise',-855,490)
    metalgrain.inputs['Scale'].default_value=6.8
    metalgrain.inputs['Detail'].default_value=4.
    link(tc.outputs['Object'],metalgrain.inputs[0])
    mix=node('MixRGB',-634,296)
    mix.inputs[0].default_value=.62
    link(lines.outputs['Fac'],mix.inputs[1])
    link(metalgrain.outputs['Fac'],mix.inputs[2])
    rng=node('MapRange',-405,238)
    rng.inputs[1].default_value=.28
    rng.inputs[2].default_value=.72
    rng.inputs[3].default_value=rough-.115
    rng.inputs[4].default_value=rough+.137
    link(mix.outputs[0],rng.inputs[0])
    link(rng.outputs[0],p.inputs['Roughness'])
    heat=node('Attribute',-836,-170)
    heat.attribute_name='DESCENT_Temper'
    stain=node('Math',-588,-99)
    stain.operation='MULTIPLY'
    link(metalgrain.outputs['Fac'],stain.inputs[0])
    link(heat.outputs['Fac'],stain.inputs[1])
    dye=node('MixRGB',-281,499)
    link(stain.outputs[0],dye.inputs[0])
    dye.inputs[1].default_value=shared._rgba(base)
    dye.inputs[2].default_value=shared._rgba(tint)
    # The coating is drawn circumferentially, then burnished. Leave the
    # blue-grey plane continuous across the join with a quiet turnover
    # in the grazing light. The band of tarnish is confined to the return.
    lay=node('MapRange',-408,730)
    lay.inputs[1].default_value=.258
    lay.inputs[2].default_value=.722
    lay.inputs[3].default_value=.78
    lay.inputs[4].default_value=1.11
    link(metalgrain.outputs[0],lay.inputs[0])
    finish=node('VectorMath',-80,572)
    finish.operation='SCALE'
    link(dye.outputs[0],finish.inputs[0])
    link(lay.outputs[0],finish.inputs['Scale'])
    link(finish.outputs[0],p.inputs['Base Color'])
    return m

def temper(ob,profile,patches,band,weight):
    data=ob.data.attributes.new('DESCENT_Temper','FLOAT','POINT')
    spots=[]
    for value in band:
        for j in range(BELL_STEPS):
            a=j*tau/BELL_STEPS
            peak=sum(exp(-((a-c)/w)**2) for c,w in patches)
            spots.append(value*(.69+.16*cos(19*a+.3)+.105*sin(45*a+value)+weight*peak))
    assert len(spots)==len(profile)*BELL_STEPS
    data.data.foreach_set('value',spots)

def engine(k):
    eng=B.ob('LM_Core.DPS gimbal')
    h=B.BELL_Z-eng.location.z
    R=B.BELL_R
    k.replace('DPS outside','DPS inside','DPS roll','DPS rim detail','Bell flange')
    k.assignments.append((B.ob('LM_Core.Throat'),k.shadow))
    # Sample the shared contour more closely near the returned lip.
    profile=[(R,.008),(R-.0019,.018),(R-.004,.027),(R-.0058,.035),
        (R-.0093,.052),(R-.012,.066),(R-.023,.122),(R-.044,.23),
        (R-.071,.375),(R-.1,.52),(R-.133,.674),(R-.169,.815),
        (R-.19,.88),(.511,1.00),(.420,1.19)]
    pale=rolled_finish(k,'Aluminide on niobium','A7AFB1','705747',.653,.386)
    outer=k.turned('Skirt',eng,pale,[(r,h+z) for r,z in profile])
    temper(outer,profile,HEAT_BREAK,[1.,.93,.48,.82,.41,.24,.08,.06,.03,.026,.025,.04,.14,.28,.28],1.19)
    throat=k.mat('Interior of extension','191715',.11,.68,noise=28,bump=.00034)
    # Only the exterior needs closely spaced rings through the tint
    # at the lip. The straight interior tapers to the very same return.
    inside=profile[:1]+profile[6:]
    k.turned('Inner cone',eng,throat,[(r-.0018,h+z) for r,z in inside[::-1]])
    k.turned('Inner taper',eng,k.shadow,[(.238,.1),(.369,.047),(.4182,.090)],120)
    # A spun return with a tight outer radius, tiny step, and hollow below.
    lip=[(-.0018,.008),(-.0018,.004),(-.0014,.0015),(0.,0),(.010,0),
         (.0122,.001),(.013,.0028),(.013,.0095),(.0124,.0114),
         (.011,.0123),(.009,.0123),(.0087,.008),(.003,.009),
         (.0011,.0107),(-.001235,.0145)]
    rim=rolled_finish(k,'Spun return','BCC1BE','725442',.77,.306)
    roll=k.turned('Rolled exit',eng,rim,[(R+r,h+z) for r,z in lip])
    temper(roll,lip,DISCOLOUR,[.56,.81,1,.92,.85,.69,.72,.61,.48,.4,.38,.41,.45,.36,.36],1.)
    # A polished turn where the radiused tool has closed the return.
    edge=k.mat('Burnished rim','CFCEC3',.68,.308,noise=72,bump=.000095)
    roll.data.materials.append(edge)
    for face in roll.data.polygons:
        if face.index//BELL_STEPS in (4,5,8):
            face.material_index=1
    # Circumferential coupling under the nickel bellows.
    k.turned('Skirt flange',eng,k.lock,[(.58,-.291),(.594,-.288),(.603,-.283),
             (.603,-.276),(.598,-.273),(.598,-.257),(.58,-.249),(.56,-.247)],144)
    # Shallow longitudinal butt joins with a soft edge to the weld.
    weld=k.mat('Passivated weld','B9BFBD',.53,.414,noise=69,bump=.00022)
    for i in range(WELD_COUNT):
        angle=1.165+i*tau/WELD_COUNT
        rows=[]
        for r,z in profile:
            a=angle+.0013*sin(9*z+angle)
            rows.append([ring(r+t,a+x/r,h+z) for x,t in
                       ((-.0037,-.00012),(-.0017,.00029),(.0016,.00032),(.0039,-.00017))])
        k.rows('Butt joint',eng,weld,rows)

# --- Thermal protection -------------------------------------------------------

class Creases:
    """Short, signed ridges that taper at the ends, in sheet coordinates.
    A gathered corner can throw both a long valley and several short crests.
    """
    def __init__(self,seed,n=12):
        rand=Random(seed)
        U=rand.uniform
        self.phase=U(-pi,pi)
        self.lines=[]
        for i in range(n):
            x,y=rand.choice([(0,U(0,1)),(U(0,1),0),(U(0,1),1),(1,U(0,1))])
            self.add(x,y,U(.02,.98),U(.02,.98),U(.025,.12),U(.38,1)*rand.choice([-1,1]))

    def add(self,x,y,X,Y,width,amplitude):
        a,b=X-x,Y-y
        l=max(.01,sqrt(a*a+b*b))
        self.lines.append((x,y,a/l,b/l,1/l,1/width,amplitude))

    def __call__(self,x,y):
        f=self.phase
        w=.29*sin(8*x-6*y+f)+.17*sin(19*y+9*x-f)+.22*cos(12*x+3*y-f)
        for X,Y,ax,ay,inv,wid,amp in self.lines:
            dx,dy=x-X,y-Y
            end=(dx*ax+dy*ay)*inv
            if 0<end<1:
                d=abs(dx*ay-dy*ax)*wid
                if d<1.:w+=amp*(1.-d)**2*(4*end*(1-end))**.62
        return w

def contact_surface(*objects):
    """Return a probe for pressing tape onto the creased, tessellated cloth.
    All meshes must share a bay frame. Cast from the exterior toward +Y.
    The result, including a little raised end, is plain geometry on the farm.
    """
    from mathutils.bvhtree import BVHTree
    vertices=[]
    faces=[]
    for ob in objects:
        baseid=len(vertices)
        vertices.extend(v.co[:] for v in ob.data.vertices)
        faces.extend(tuple(baseid+j for j in f.vertices) for f in ob.data.polygons)
    surface=BVHTree.FromPolygons(vertices,faces)
    def project(p):
        hit=surface.ray_cast((p[0],-8.,p[2]),(0.,1.,0.),9.)[0]
        return hit if hit is not None else V(p)
    return project

def strip(k,name,par,mat,surface,a,b,width,lift=.003,steps=8,offset=(0,-1,0),peel=0.,edgebend=0.,seat=None):
    """Lay tape across a parameterized skin. Dimensions are in surface units."""
    dx,dy=b[0]-a[0],b[1]-a[1]
    scale=width/max(.0001,sqrt(dx*dx+dy*dy))
    norm=V(offset)
    def point(t,v):
        wave=edgebend*sin(5*t+.7*v)
        side=(v-.5)*scale+wave
        x,y=a[0]+dx*t-dy*side,a[1]+dy*t+dx*side
        w=lift+peel*(smoothstep((t-.7)/.3)*(.57+v)+.1*sin(9*t))
        p=V(surface(x,y))
        return (seat(p) if seat else p)+w*norm
    return k.sheet(name,par,mat,point,steps,2,.24,.08)

def rim_fasteners(k,name,parent,points,r,mat,n=8):
    """Batch the shallow, cold-formed heads into one mesh per assembly."""
    vs,fs=[],[]
    for pos,axis in points:
        z=V(axis).normalized()
        x=z.orthogonal().normalized()
        y=z.cross(x)
        p=V(pos)
        start=len(vs)
        for j in range(n):
            a=tau*j/n
            vs.append(p+r*(cos(a)*x+sin(a)*y))
        vs.append(p+r*.54*z)
        for j in range(n):fs.append((start+j,start+(j+1)%n,start+n))
    return k.mesh(name,vs,fs,mat,parent)

# --- Landing radar ------------------------------------------------------------

def radar(k):
    r=B.ob('LM_Core.Landing radar')
    # Back shell and white ceramic antenna already share the tilt but the
    # antenna is proud of the insulation. Capture it in a thin compression frame.
    k.assignments.append((r,k.ni))
    plate=B.ob('LM_Core.Landing radar plate')
    datum=r.matrix_basis.inverted() @ plate.matrix_basis.translation
    frame=k.empty('Radar carrier',datum,parent=r)
    k.box('Antenna lip',(0,0,.017),(.642,.597,.018),k.lock,frame,bevel=.004)
    k.box('Insulator',(0,0,.011),(.626,.581,.009),k.graphite,frame,bevel=.003)
    bolts=[]
    # Rails wrap under the stepped edges. The face of the antenna stays clear.
    for s in [-1,1]:
        k.box('Ceramic catch',(s*.311,0,-.001),(.015,.588,.03),k.light,frame,bevel=.002)
        k.box('Shield ledge',(0,s*.286,-.001),(.611,.015,.03),k.light,frame,bevel=.002)
        for j in range(RADAR_RIVETS):
            bolts.append(((s*.311,-.257+j*.085,-.016),(0,0,-1)))
            bolts.append(((-.27+j*.09,s*.286,-.016),(0,0,-1)))
    rim_fasteners(k,'Radar face rivets',frame,bolts,.0041,k.lock)
    antenna_keepers(k,frame)
    # Thin, taped nickel shield. The skirt-side hem is gathered around
    # a cable gland on the -X side, as seen over the leg in S3.
    for i in range(RADAR_SIDES):
        w,h=(.32,.29) if i%2==0 else (.29,.32)
        par=k.empty('Radar shield edge',rot=(0,0,i*pi/2),parent=r)
        folds=Creases(SEED+100+i,14)
        folds.add(.69,.025,.25,.61,.13,1.54)
        folds.add(.7,0,.88,.48,.09,-1.27)
        def side(u,v):
            taper=min(1.,u*13,(1-u)*13,v*17,(1-v)*17)
            x=(2*u-1)*(w+.006)
            z=-.161+.346*v
            strength=.014+.003*sin(tau*(2*u-.37*v))
            offset=.006+max(0,taper)*(.014+strength*folds(u,v))
            return (x,-h-offset,z)
        cloth=k.sheet('Radar nickel shield',par,k.ni,side,31,15,.37,.26,tri=i in RADAR_BAYS)
        seat=contact_surface(cloth)
        for j,(a,b) in enumerate([((0,.03),(1,.03)),((.018,.04),(.018,.965)),((.02,.96),(.976,.96))]):
            strip(k,'Radar lap',par,k.dural if j==0 else k.crush,side,a,b,.044,
                  .00093,46 if j!=1 else 24,peel=.003,seat=seat)
        # Deliberate local repair strips only at gathered edges.
        if i in RADAR_BAYS:
            for u,v,dx,dy in [(.04,.094,.109,.12),(.62,.91,.136,.033),(.854,.037,.04,.148)]:
                strip(k,'Radar tie',par,k.tape,side,(u,v),(u+dx,v+dy),.045,.00095,10,seat=seat)
        if i==3:
            # Reinforced connection on the view-facing side.
            k.box('Radar penetration',(.117,-h-.024,.011),(.111,.053,.121),k.graphite,par,bevel=.012)
            k.box('Feedthrough frame',(.117,-h-.051,.011),(.097,.011,.111),k.lock,par,bevel=.004)
            for rad,y,l,m,n in [(.038,.062,.022,k.dural,8),(.028,.078,.014,k.lock,20),(.021,.095,.029,k.deep,16)]:
                k.cyl('Compression gland',(.117,-h-y,.011),rad,l,m,par,(pi/2,0,0),n=n,bevel=.0018)
            pts=[(.117,-h-.105,.011),(.117,-h-.129,.019),(.12,-h-.148,.033),(.124,-h-.156,.059),
                 (.129,-h-.154,.092),(.14,-h-.135,.16),(.141,-h-.132,.234),(.142,-h-.096,.288),
                 (.14,-h-.062,.333),(.14,-h-.06,.376)]
            k.tube('Radar harness',fair_curve(pts),.0145,k.lead,par)
            joiner_hardware(k,par,h,pts)
            k.rod('Boot',pts[4],pts[5],.019,k.crush,par)
    # The tilted case sits between two bearing cheeks on the underside.
    for s in (-1,1):
        x=s*.337
        a=(x,.048,.087)
        k.rod('Radar hinge',(s*.288,.048,.087),(s*.379,.048,.087),.046,k.lock,r,n=20)
        radar_bearings(k,r,s)
        for side in (-1,1):
            b=(s*.348,.05+side*.187,.287-s*.08)
            k.rod('Radar stays',a,b,.018,k.dural,r,n=12)
            k.rod('End stop',pointmix(a,b,.18),pointmix(a,b,.237),.0205,k.lock,r,n=12)
            k.rod('Bushing',pointmix(a,b,.24),pointmix(a,b,.272),.0205,k.tape,r,n=12)
            k.rod('Radar shoe',pointmix(a,b,.78),b,.031,k.graphite,r,n=10)
    k.box('Radar yoke',(.706,.953,FLOOR-.026),(.903,.71,.086),k.crush,k.stage,(0,0,.14),.024)

def fair_curve(points):
    """Round bends inside a cable's routing polygon, retaining its glands."""
    pts=list(map(V,points))
    for _ in range(2):
        pts=[pts[0]]+[a.lerp(b,w) for a,b in zip(pts,pts[1:]) for w in (.25,.75)]+[pts[-1]]
    return pts

def radar_bearings(k,r,s):
    """Small nested rings in the pivot face, seen in silhouette against nickel."""
    axis=(0,pi/2,0)
    for x,rad,h,m,n in [( .362,.047,.012,k.graphite,24),(.374,.041,.008,k.dural,24),
        (.381,.033,.007,k.graphite,20),(.388,.026,.013,k.lock,6),(.394,.015,.005,k.light,20),
        (.397,.009,.003,k.ink,6)]:
        k.cyl('Radar lock',(s*x,.048,.087),rad,h,m,r,axis,n=n,bevel=.0011)
    positions=[((s*.378,.048+.0365*cos(a),.087+.0365*sin(a)),(s,0,0))
               for a in [(j+.6)*tau/6 for j in range(6)]]
    rim_fasteners(k,'Pivot rivets',r,positions,.0036,k.lock,6)
    # Wrapped safety tie from the pivot lands on the pitch stay.
    wire=[(.389,.025,.089),(.394,.021,.066),(.391,.035,.048),(.386,.071,.05),
          (.38,.09,.073),(.362,.088,.119),(.342,.084,.141)]
    k.tube('Pivot lockwire',fair_curve([(s*x,y,z) for x,y,z in wire]),.0021,k.dural,r,res=0)

def antenna_keepers(k,frame):
    positions=[]
    for s in (-1,1):
        for y in (-.251,.257):
            k.box('Antenna clip',(s*.319,y,.005),(.009,.029,.046),k.lock,frame,bevel=.002)
            k.box('Antenna foot',(s*.311,y,-.016),(.021,.028,.006),k.lock,frame,bevel=.001)
            positions.append(((s*.324,y,.003),(s,0,0)))
        for y in (-.185,-.129,-.045,.069,.149,.187):
            positions.append(((s*.3184,y,-.003),(s,0,0)))
        k.box('Antenna seam',(s*.319,.008,.009),(.0015,.451,.0028),k.graphite,frame)
    rim_fasteners(k,'Side rail pins',frame,positions,.004,k.graphite)

def joiner_hardware(k,par,h,pts):
    points=[((.117+u,-h-.057,.011+v),(0,-1,0)) for u in (-.038,.038) for v in (-.043,.043)]
    rim_fasteners(k,'Feedthrough pins',par,points,.006,k.light)
    k.cyl('Gland stop',(.117,-h-.084,.011),.023,.007,k.graphite,par,(pi/2,0,0),n=14,bevel=.001)
    k.cyl('Gland catch',(.117,-h-.107,.011),.023,.006,k.dural,par,(pi/2,0,0),n=14,bevel=.001)
    k.rod('Harness clamp',pointmix(pts[4],pts[5],.14),pointmix(pts[4],pts[5],.29),.021,k.dural,par,n=14)
    # The thinner protective braid returns under a nickel collar on the gland.
    lacing=[(.077,-h-.061,.039),(.067,-h-.091,.047),(.076,-h-.141,.061),
            (.087,-h-.161,.082),(.103,-h-.151,.099),(.121,-h-.151,.108)]
    k.tube('Bonding jumper',fair_curve(lacing),.0044,k.lock,par)

def lower_lines(k):
    # Four captured, insulated runs. Two are held taut near the lower seam,
    # two turn inboard with a little extra length below the deck clamps.
    for index in range(N_JOINTS):
        par=k.bays[index*2]
        slack=(.019,.166,.016,.123)[index]
        dz=(0,.01,-.003,.009)[index]
        def path(t):
            bow=4*t*(1-t)
            offset=(.09 if index==1 else -.047)
            loop=(.027 if index==1 else .019)*exp(-((t-.50-offset)/.18)**2) if index%2 else 0.
            return V((-.69+1.38*t,-1.931+bow*(.073+dz)+.013*sin(6*t),
                     FLOOR-.034-.026*t-(slack+loop)*bow+.005*cos(7*t)))
        steps=38 if index==3 else 26
        pts=[path(j/steps) for j in range(steps+1)]
        loom=[k.tube('Lower cable',pts,.011,k.lead,par)]
        for t in [0,1]:
            p=path(t)
            k.cyl('Cable post',p+V((0.,0.,.044)),.033,.118,k.lock,par,n=12,bevel=.002)
            k.cyl('Cable base',p+V((0,0,.076)),.051,.033,k.deep,par,n=12)
            k.rod('Line ferrule',p,path(.059 if t==0 else .941),.017,k.dural,par)
        for t in ((.42,.86) if index%2 else (.54,)):
            loom.append(k.rod('Insulator sleeve',path(t-.031),path(t+.031),.013,k.tape,par))
        if index%2:
            # A crimp and a narrow ferrule on each visible sleeve.
            for t,w,m in ((.383,.005,k.lock),(.455,.004,k.edge_foil)):
                loom.append(k.rod('Crimp ring',path(t-w),path(t+w),.014,m,par,12))
        if index==3:
            # A short, damped response of the spare length to the change
            # in vertical speed. Pivot at the clamp height. End ferrules
            # remain on the stays, the insulated lead slips inside them.
            pivot=k.empty('Harness settle',(0.,0.,FLOOR-.047),parent=par)
            for ob in loom:
                ob.parent=pivot
                ob.location.z-=pivot.location.z
            for frame,val in ((317,1.),(322,1.068),(328,.978),(335,1.005),(341,1.)):
                pivot.scale.z=val
                pivot.keyframe_insert('scale',index=2,frame=frame)
            pivot.animation_data.action.name=k._name('Harness settle')
            B.on_J(pivot)
        if index%2==0:
            p=path(.508)
            k.box('Wire retainer',p+V((0,0,.032)),(.022,.045,.10),k.ni,par,bevel=.004)

def stage_joint(k):
    # Shared four separation fasteners with deep amber wrapping already
    # bridge the joint. Back the caps with captured collars and spacer feet.
    for par in (o for o in k.stage.children if o.name.startswith('LM_Core.Stage join')):
        for z,rad,height,m,n in ((3.241,.137,.044,k.graphite,8),(3.264,.121,.012,k.lock,24),
                              (3.342,.117,.009,k.tape,24),(3.367,.099,.03,k.dural,12)):
            k.cyl('Tiedown',(.83,-.83,z),rad,height,m,par,n=n,bevel=.002)
        pts=[(.781,-.86,3.306),(.732,-.947,3.302),(.636,-1.005,3.292),
             (.532,-1.013,3.279),(.431,-.957,3.265),(.421,-.90,3.186)]
        k.tube('Interstage jumper',pts,.017,k.graphite,par)
        k.rod('Jumper cuff',pts[0],pts[1],.022,k.gold,par)
    k.turned('Interstage braid',k.stage,k.lock,[(.623,3.245),(.64,3.249),(.64,3.26),(.623,3.263)],96)

# --- Blankets and doors -------------------------------------------------------
# One field of creases per blanket plus folded corners and a narrow hem.
def pleats(x,v,j):
    """Long pleats where loose 2 mil film is dressed round a pickup.
    Bias the lip of a crease to one side, returning more sharply along
    the other. The crests converge under the tie at the lower corner.
    """
    t=x if j==2 else -x
    shift=.014*sin(v*21+4*t+j)+.021*sin(14*t-8*v+.3)
    apex=.69 if j==2 else .48
    high=((.73,.055,.066,.061),(.482,.102,-.070,.34),
          (.284,.091,.069,.09),(.126,.056,-.067,.51),(-.05,.112,.067,.20),
          (-.465,.083,-.077,.38),(-.622,.077,.076,.315))
    if j==4:
        # The aft side has a different draw into the upper clamp. Keep
        # the lower edge against the pickup and the two bays independent.
        shift+=.092*sin(3.71*v-.64)*sin(pi*v)
    d=0.
    for i,(x1,width,amp,spread) in enumerate(high):
        mid=x1+spread*(apex-x1)*(1-v)**1.8
        mid+=.024*sin((j+i)*1.173+v*6.1)
        u=t-mid+shift
        w=width*(.88+.27*sin(9*v-i))
        if u<0.:w*=1.7
        f=clamp(1.-abs(u)/w)
        d+=amp*f*(.84+.26*sin(11*v-1.94*i))
    # A less taut area lower left, behind the bright diagonal brace.
    d+=.053*(abs(sin(9*v+3*t+j+.72*cos(6*t-8*v)))-.55)*clamp(-t*4.4)
    return d if j==2 else .71*d

def wall(j):
    field=Creases(SEED+530+j,26 if j%2==0 else 18)
    field.add(.98,.013,.45,.55,.081,-1.)
    field.add(.975,.01,.32,.31,.06,.66)
    field.add(.031,.985,.53,.34,.115,1.)
    field.add(.012,.997,.34,.78,.07,-.96)
    if j in (3,5):
        # A diagonal pull to either side of a bolted cover, fine ripples
        # near each corner. Let the rest hang with very little relief.
        for u,v,dx,dy,amp in ((.476,.557,-.29,-.13,1.09),(.481,.558,.257,-.26,-1.11),
                              (.744,.33,.29,-.216,.87),(.748,.347,.25,.203,-.87),
                              (.024,.169,.11,.52,1.41),(.026,.169,.115,.16,-.89),
                              (.955,.18,-.03,.36,1.03),(.83,.049,.119,.317,-1.13),
                              (.757,.693,-.467,-.211,-.64),(.149,.153,.166,.327,.94)):
            field.add(u,v,u+dx,v+dy,.062,amp)
            field.add(u,v,u+.7*dx+.077,v+.91*dy-.045,.043,-amp*.57)
    if j==3:
        # Creases in the grey flight blanket originate at snaps and do
        # not cross its free edge. Bias them toward the lower folded hem.
        rng=Random(SEED+940)
        for x,z in ATTACH_POINTS:
            u,v=(x+HALF)/(2*HALF),(z-SIDE_RANGE[0])/(SIDE_RANGE[1]-SIDE_RANGE[0])
            theta=rng.uniform(0,pi)
            for k in range(3):
                a=theta+.76*k-2.11
                du,dv=rng.uniform(.054,.151)*cos(a),rng.uniform(.095,.29)*sin(a)
                field.add(u,v,u+du,v+dv,rng.uniform(.029,.071),rng.choice([-1,1])*rng.uniform(.57,1.27))
        for i in range(9):
            x=rng.uniform(.11,.945)
            field.add(x,.006,x+rng.uniform(-.152,.083),rng.uniform(.14,.53),.048,
                      (-.68 if i%2 else 1.)*rng.uniform(.57,1.21))
    phase=field.phase
    def sample(x,z):
        u=(x+HALF)/(2*HALF)
        v=(z-SIDE_RANGE[0])/(SIDE_RANGE[1]-SIDE_RANGE[0])
        pinch=clamp(min(u,1-u)*23)*clamp(min(v,1-v)*22)
        dr=.010*cos(52*u+11*v+1.4*sin(7*v+phase))*sin(pi*u)**2
        # Tape pulled down on a broad panel, deep, angular reflection
        # across the spanning film between the outriggers.
        if j%2:
            amt=.028 if j in (3,5) else .010
            warps=field(u,v)*amt+.004*sin(35*v-24*u+phase)+.58*dr
            if j in (3,5):
                pinch*=.67+.54*(abs(2*u-1)**2)+.07*cos(21*v-3*u)
                warps+=.0033*sin(40*u-53*v)*cos(19*v+15*u)
                if j==3:
                    # The washers press the film down locally, pulling it
                    # into shallow cones with ridge lines tangent to the rims.
                    weight=smoothstep((2.69-z)/.095)
                    warps*=1+.46*weight
                    for wx,wz in ATTACH_POINTS:
                        d2=(x-wx)**2+(z-wz)**2
                        if d2<.009:
                            warps-=.015*exp(-d2/.00082)
                    # Hold only the backing at the double lap and behind
                    # the small taped patch. The leading sheet is free.
                    under=max(abs(x+.68)-.173,abs(z-2.309)-.18)
                    free=smoothstep(under/.061)
                    warps=max(-.043,min(warps,.041))*(.11+.89*weight)*(.13+.87*free)
        else:
            pleat=.031*(abs(sin(11*u+4*v+1.1*cos(3*u+4*v)+phase))-.64)
            # Broad oblique ridges are the largely unbroken areas of
            # specular film between the outriggers. Narrow gathers are
            # concentrated at the four corners where the sheet is trapped.
            free=sin(pi*u)*sin(pi*v)
            valley=.071*(abs(sin(5*u-3.1*v+1.2*sin(3.2*u+phase)+phase))-.61)
            warps=.038*field(u,v)+dr*(1.-.77*free)+.82*pleat+valley
            if j in (2,4):
                warps=min(.083,.57*warps+pleats(x,v,j))
            warps=max(-.067,warps)
            # Restrain each end against the two structural pickups. Keep
            # the film on the beam side of the outrigger and the bright
            # anchor ring visible all the way around its heat strip.
            top=smoothstep((abs(x)-.481)/.16)*smoothstep((z-2.675)/.182)
            foot=smoothstep((abs(x)-.516)/.146)*smoothstep((1.972-z)/.197)
            pinch*=1.-.91*top-.79*foot
        # Compress the backing below the two existing door covers. Neither
        # cover can catch a projecting crease when seen in raking sunlight.
        if j in (5,7):
            extent=.67 if j==5 else .533
            dx=abs(x-.013)-extent
            dz=abs(z-2.166)-.444
            free=smoothstep((max(dx,dz)-.027)/.078)
            pinch*=.10+.90*free
        return V((x,-AP-pinch*warps,z))
    sample.creases=field
    return sample

def rear_blanket(k,par,mat,skin,nu,nv):
    """Resolve the sharper pulls on the well-lit panel beside the aft box.
    Follow the crests with real edges and sample a circle around each snap
    so a local depression is centred on its washer from any direction.
    """
    from mathutils.geometry import delaunay_2d_cdt
    points=[]
    def put(u,v):
        if 0.001<u<.999 and .001<v<.999:
            points.append((u,v))
    for j in range(nv+1):
        for i in range(nu+1):
            d=.41 if 0<i<nu and 0<j<nv else 0.
            points.append(((i+k.rng.uniform(-d,d))/nu,(j+k.rng.uniform(-d,d))/nv))
    for x,z in ATTACH_POINTS:
        u=(x+HALF)/(2*HALF)
        v=(z-SIDE_RANGE[0])/(SIDE_RANGE[1]-SIDE_RANGE[0])
        put(u,v)
        for i in range(8):
            a=tau*i/8
            put(u+.007*cos(a),v+.009*sin(a))
    for u,v,dx,dy,inv,wid,amp in skin.creases.lines:
        n=max(3,int(REAR_EDGE_DENSITY/inv))
        for i in range(1,n):
            t=i/(n*inv)
            x,y=u+t*dx,v+t*dy
            put(x,y)
            if i%2:
                w=min(.018,.40/wid)
                put(x-w*dy,y+w*dx)
                put(x+w*dy,y-w*dx)
    uv,_,fs=delaunay_2d_cdt(points,[],[],0,.0019)[:3]
    vs=[skin((2*u-1)*HALF,SIDE_RANGE[0]+v*(SIDE_RANGE[1]-SIDE_RANGE[0])) for u,v in uv]
    return k.folded_mesh('Bay 3 wrap',par,mat,vs,fs,.81)

def apron_extension(k,par,wall):
    """A narrow outer ply wraps the aft corner. It slips under the
    shield support above and returns behind the lower tie. Fit the
    washers and tape last, to the outside of both layers.
    """
    seat=contact_surface(wall)
    creases=Creases(SEED+781,23)
    def fold(u,v):
        z=1.698+1.079*v+.023*u*sin(pi*v)
        x0=.607+.046*v-.049*sin(6*v+.85)-.019*cos(13*v)
        x=x0+u*(.834-x0)
        draw=exp(-((v-.801)/.147)**2-((u-.343)/.238)**2)
        buckle=.013*creases(u,v)+.011*sin(31*v-4*u+.5*sin(9*u))
        buckle+=.008*sin(61*v+13*u-.7*sin(9*v+u))
        lift=.012*sin(pi*v)+.026*(1.-u)*sin(9*v+.7)**2
        h=.001+max(.0,buckle+lift)*clamp(min(13*v,14*(1-v)))*(1.-.86*draw)
        return seat((x,-AP,z))+V((0,-h,0))
    facing=k.sheet('Aft overfold',par,k.carbon,fold,8,34,.72,.25,tri=True)
    def hem(u,v):
        p=fold(0,v)
        q=seat(p+V((.021,0,-.004)))
        return pointmix(p,q,u)+V((-.006*sin(pi*u),.003*u,0))
    k.sheet('Overfold return',par,k.fold,hem,3,34,.41,.074,True)
    def flash(u,v):
        p=hem(.08+.85*u,.354+.139*v)
        p.x-=.0027
        return p
    k.sheet('Exposed nickel',par,k.welt,flash,3,9,.55,.16,True)
    bind=contact_surface(wall,facing)
    for a,b in [((.57,1.839),(.671,1.813)),((.564,2.081),(.656,2.091)),((.736,2.577),(.802,2.613))]:
        strip(k,'Overfold tape',par,k.fold_tape,k.skins[3],a,b,.021,.0014,13,peel=.003,seat=bind)
    return facing


def junction_details(k):
    """Puckered backings for the two diverging guard braces.
    Indent the collar where the strut enters the reinforcement."""
    par=k.bays[3]
    flaps=[o for o in par.children if o.name.startswith('DESCENT_Overlapping apron')]
    seat=contact_surface(k.walls[3],*flaps)
    for sign in (-1,1):
        x=sign*.685
        bends=[]
        for t in (0.,.22,.45,.61,.79,1.):
            row=[]
            for j in range(24):
                a=j*tau/24
                w=sin(9*a+sign*t)+.6*cos(4*a-t)
                r=.038+.056*t+.006*w*t
                q=x+r*cos(a)
                z=2.83+.86*r*sin(a)
                y=seat((q,0,z)).y
                y=-2.152+(y+2.148)*smoothstep(t)
                y-=.008*sin(pi*t)*(.82+w)
                row.append((q,y,z))
            bends.append(row)
        k.rows('Crushed lug collar',par,k.fold_tape,bends,True,.64)
    # Reverse sides show through on the bottoms of two lifted edges.
    for ix,ob in enumerate([flaps[0],flaps[2]]):
        edge=[v.co.copy() for v in ob.data.vertices[:24]]
        a,b=((4,19),(2,10))[ix]
        def binding(u,v):
            j=a+(b-a)*u
            i=int(j)
            p=pointmix(edge[i],edge[i+1],j-i)
            dz=.013+.003*sin(14*u+ix)
            return p+V((0,.003+.014*v,-dz*sin(v*pi)*(.9+.18*cos(u*28))))
        k.sheet('Turned silver facing',par,k.edge_foil,binding,20,3,.62,.17,True)

def face_blankets(k):
    k.skins=[]
    k.walls=[]
    for j,par in enumerate(k.bays):
        skin=wall(j)
        k.skins.append(skin)
        # Retain the shared beams, core and door hardware. The original
        # three side sheets are registered between these same corner seams.
        k.hide_parts(par,'Insulation','Tab','Tape splice')
        def face(u,v):
            return skin((2*u-1)*HALF,SIDE_RANGE[0]+v*(SIDE_RANGE[1]-SIDE_RANGE[0]))
        mat=k.black if j%2 else k.film
        if j==2:mat=k.honey
        if j==4:mat=k.copper
        nu,nv=((48,39) if j in (2,3,4,5,6,7) else (26,24))
        if j==3:
            side=rear_blanket(k,par,k.quilt,skin,nu,nv)
        else:
            side=k.sheet('Bay %d wrap'%j,par,mat,face,nu,nv,.54 if j%2 else .29 if j in (2,4) else .16,.31,tri=True)
        k.walls.append(side)
        if j==3:
            rng=k.rng
            k.rng=Random(SEED+352)
            k.gusset=apron_extension(k,par,side)
            k.rng=rng
            seat=contact_surface(side,k.gusset)
        else:
            seat=contact_surface(side)
        # Top and bottom overwraps. Variable fold sharpness at a doubled hem.
        for upper in (True,False):
            z0,z1=(SIDE_RANGE[1],B.DECK_Z) if upper else (FLOOR,SIDE_RANGE[0])
            edge=Creases(SEED+111+2*j+int(upper),10)
            def overwrap(u,v):
                p=clamp(22*min(u,1-u))*clamp(6*min(v,1-v))
                shift=.018*edge(u,v)+.007*sin(64*u+edge.phase+2*v)
                return (HALF*(2*u-1),-AP-shift*p,z0+(z1-z0)*v)
            k.sheet('Head wrap' if upper else 'Skirt wrap',par,k.smoke if upper else k.deep,
                 overwrap,nu,5,.42)
        # Fold the copper tape across the angle between adjacent wall faces.
        def join(u,v):
            s=(u-.5)
            w=.048+.009*cos(19*v+j)
            x=-HALF+w*s*(1 if s>0 else .7071)
            y=-AP-w*min(0,s)*.7071
            y-=.008+.003*cos(v*58+j)+.004*sin(28*v+j)+.006*(1-2*abs(s))
            z=FLOOR+1.647*v+.004*sin(22*v+4*u+j)
            return (x,y,z)
        k.sheet('Turned splice',par,k.tape if j%3 else k.gold,join,4,35,.32,.15)
        # One corner rolled back at the lower edge of each equipment bay.
        if j%2:
            side=-1 if j in (3,7) else 1
            def tuck(u,v):
                # Fold a triangular corner up and in. Bury the two ends
                # under the seal so that it cannot read as a loose cable.
                x=side*(HALF-.022-.18*u-.014*sin(pi*v))
                z=1.696+.083*u+(.061-.036*u)*v+.011*sin(4.1*u+v+j)
                rise=.032*sin(pi*u)
                depth=.012+rise+.009*sin(6*u+j)*sin(pi*v)
                depth+=.013*sin(pi*v)*sin(pi*u)
                if j==5:depth+=.018*u
                return V((x,-AP-depth,z))
            k.sheet('Dog ear',par,k.gum if j==5 else k.deep,tuck,14,7,.44,.159,tri=True)
            def inner_fold(u,v):
                p=tuck(u,1.)
                q=skin(p.x,p.z+.007)
                bend=.005*sin(v*pi)*cos(u*5+j)
                return pointmix(p,q,v)+V((0.,bend,.006*sin(pi*v)))
            k.sheet('Folded backing',par,k.tape,inner_fold,14,4,.37,.06)
        # Both national markings remain on their original mountings.
        if j in (1,7):
            # The narrow upper blister stays closed. Use the same fabric as on the aft bay.
            for o in par.children:
                if o.name.startswith('LM_Core.Flap'):
                    k.assignments.append((o,k.smoke))
        # Small irregular tape tabs over pressure points. Later layers stay
        # just proud of the first where the adhesive has taken a fold.
        for ix,(x,z,tilt,length) in enumerate(TABS[j]):
            n=sum(map(len,TABS[:j]))+ix
            a=radians(tilt)
            dx,dy=.0005*length*cos(a),.0005*length*sin(a)
            strip(k,'Kapton tab',par,k.fold_tape if j==3 else k.tape if n%4 else k.gum,skin,(x-dx,z-dy),
                  (x+dx,z+dy),.024+.006*sin(3*n+.4),.00058,14,peel=.006 if n%3==1 else .001,seat=seat)
            if n in OVERLAPS:
                strip(k,'Overlapped corner',par,k.gold if n%2 else k.gum,skin,
                      (x+.75*dx-.23*dy,z+.75*dy+.23*dx),
                      (x+.57*dx+1.08*dy,z+.57*dy-1.08*dx),.018,.00139,9,peel=.004,seat=seat)

def folded_joints(k):
    """Pull the lower half-sheet over its backing, tape across the
    joint only where the film changes direction. All heights sampled
    from the actual buckled film in the same local coordinates.
    """
    for j in (2,4):
        par=k.bays[j]
        seat=contact_surface(k.walls[j])
        def dress(x,z,h):
            p=seat((x,-AP,z))
            p.y-=h
            return p
        # The lower heat apron is held under a bright narrow seal. A
        # small remnant of the pale reverse shows at each lifted end.
        a,b=(-.75,.39) if j==2 else (-.787,.27)
        def lap(u,v):
            # Cut a bias corner clear of the diagonal's heel. It is
            # underneath the outer tie, so keep the top datum unchanged.
            x=a+(b-a)*u+.182*(1-u)*(1-smoothstep(v/.62))
            z1=(1.962 if j==2 else 2.15)-.126*u+.011*cos(11*u+j)
            z=1.721+v*(z1-1.721)
            h=.003+.012*sin(v*pi)+.014*sin(u*17+v*4)**2
            h+=.009*sin(41*u-1.4*v)*sin(v*pi)
            return dress(x,z,h)
        part=k.sheet('Lower overlap',par,k.copper if j==2 else k.ochre,lap,37,7,.31,.112)
        def edge(u,v):
            p=lap(u,1.)
            end=dress(p.x,p.z+.011+.008*sin(u*15),.0004)
            return pointmix(p,end,v)+V((0.,-.007*sin(pi*v),.003*cos(u*34)*sin(pi*v)))
        k.sheet('Crimped lap',par,k.welt if j==4 else k.straw,edge,37,3,.36,.054)
        press=contact_surface(k.walls[j],part)
        for ix,u in enumerate((.072,.151,.573,.833) if j==2 else (.166,.518)):
            q=lap(u,1.)
            strip(k,'Apron anchor',par,k.fold_tape if ix%2 else k.straw,k.skins[j],
                  (q.x,q.z-.067),(q.x-.022+.043*(ix%2),q.z+.041),
                  .028+.01*cos(1.1*ix),.0023,8,seat=press,peel=.003)
        # A tucked vertical return beside the black fabric. Fold from the
        # backing to the top of the ridge in the direction of the corner.
        d=1 if j==2 else -1
        def corner(u,v):
            w=.095+.049*abs(sin(7*v+.23*j))+.008*sin(46*v)
            x=d*(.806-(1-u)*w-.011*sin(25*v+j))
            # Terminate below the low edge of the wrapped pickup.
            z=1.91+.884*v+.034*(1.-u)
            lift=.002+sin(pi*v)*(.014+.033*sin(pi*u)**1.2)
            lift+=sin(u*pi)*(.021*sin(31*v+3*u+j)+.01*sin(64*v-3*u))
            return dress(x,z,max(.003,lift))
        turn=k.sheet('Tall pleat',par,k.straw if j==2 else k.copper,corner,6,39,.26,.127,j==4)
        def side(u,v):
            p=corner(0.,v)
            return pointmix(p,dress(p.x-d*.012,p.z-.009,.0004),u)
        k.sheet('Pleat lining',par,k.fold_tape,side,2,39,.42,.1,j==2)
        pleat_seat=contact_surface(k.walls[j],turn)
        for i,v in enumerate((.061,.62,.692,.905) if j==2 else (.43,.805)):
            strip(k,'Fold tie',par,k.fold_tape if i%3 else k.welt,corner,
                  (.063,v),(.995,v+.017*sin(i*4+j)),.026,.002,9,peel=.004,
                  seat=pleat_seat)

def cover_flaps(k):
    for j,layout in LAPS.items():
        par=k.bays[j]
        k.hide_parts(par,'Flap','Apron pins','Seal')
        pins=[]
        for i,(a,b,z0,z1) in enumerate(layout):
            creases=Creases(FRAME_SEED+j*9+i,11)
            phase=creases.phase
            def flap(u,v):
                x=a+u*(b-a)+.011*sin(v*5+phase)*(1-v)
                lo=z0+u*(z1-z0)-.034*sin(u*pi)+.007*cos(12*u+phase)
                hi=3.116-.02*sin(u*pi)+.007*sin(8*u)
                z=lo+(hi-lo)*v
                y=-AP-.023-.009*(1-v)-i*.005
                pull=.010*cos(12*u+phase)*max(0.,1-4*v)
                if j==3:
                    loose=smoothstep((min(x-a,b-x)-.035)/.069)
                    y-=.005*i+(.22+.78*loose)*(.018*creases(u,v)+pull)
                    # Pinch the top corners around the guard and spar mounts.
                    socket=smoothstep((abs(x)-.677)/.083)*smoothstep((z-2.866)/.11)
                    y+=(.014 if i==0 else .036)*socket
                else:
                    y-=.009*creases(u,v)+pull
                return V((x,y,z))
            cloth=k.sheet('Overlapping apron',par,k.smoke if i==1 or j==5 else k.black,
                    flap,23,14,.65,.32,tri=True)
            seat=contact_surface(cloth)
            def hem(u,v):
                p=flap(u,0)
                return p+V((0,.028*v,-.002+.007*v-.004*sin(pi*v)))
            k.sheet('Returned hem',par,k.graphite,hem,23,3,.33,.08,True)
            for edge in (0,1):
                def turn(u,v):
                    p=flap(edge,v)
                    return pointmix(p,V((p.x,-AP+.009,p.z+.007)),u)
                k.sheet('Apron return',par,k.black,turn,2,14,.27,.09,not edge)
            if i in (0,2):
                strip(k,'Flap edge',par,k.fold_tape if j==3 else k.tape,flap,(.051,.055),(.044,.986),.045,.00078,35,peel=.004,seat=seat)
            strip(k,'Flap head',par,k.lock if i==0 else k.gum,flap,(.01,.93),(.99,.955),
                  .056,.00078,63,peel=.003,edgebend=.009,seat=seat)
            n=int((b-a)/.155)+1
            for ix in range(n):
                p=flap((ix+.5)/n,.083+.029*sin(3*ix))
                pins.append((seat(p)+V((0,-.00025,0)),(0,-1,0)))
            for u in ([.153,.742] if b-a>.59 else [.58]):
                strip(k,'Apron fastener',par,k.tape,flap,(u,.573),(u+.086,.604),.039,.0008,16,seat=seat)
        rim_fasteners(k,'Apron press fasteners',par,pins,.009,k.lock)

def hood(k):
    """The draped projection on the (+X,+Y) apron. Cut the outer facing
    separately from its four gores. Two turned edges bunch where the hood
    folds round the shoulders. Only the ties at the corners are pulled flat."""
    par=k.bays[3]
    k.hide_parts(par,'Hood wall','Hood flap','Hood top','Hood splice','Corner strip')
    crest=Creases(SEED+149,19)
    crest.add(.73,.051,.55,.97,.08,-1.)
    crest.add(.969,.146,.42,.78,.105,1.)
    crest.add(.039,.21,.57,.89,.074,.88)
    # Hand-fitted facing. A short flat along one shoulder, the other
    # tucked in. Seams pull diagonally from the corners across the cap.
    def facing(u,v):
        U=2*u-1
        # An envelope folded on a stiff rectangular cover. The upper
        # corners take the pull of the tie at the apex. The lower hem
        # doubles back under the cover and sags in the free span.
        top=2.217+.086*(1-abs(.42-u)*1.96)-.005*u
        bottom=1.855+.014*u-.008*sin(4.57*u)+.004*cos(14*u)
        z=bottom+v*(top-bottom)
        x=.014+U*(.222-.032*v)-.037*v*v+.009*sin(5*v+2*u-.6)
        pin=max(abs(U),abs(2*v-1))
        y=-AP-.289-.016*u+.019*v*v
        y+=(.006+.011*pin**3)*crest(u,v)
        y+=.004*sin(16*u+3*v-.63*cos(v*13))+.007*U**6
        # A long pinch runs into the short diagonal turn, with much
        # smaller folds on the gathered edge at the operator's left.
        y-=.014*exp(-((v-.71-.218*u)/.069)**2)*sin(pi*u)
        y+=.009*exp(-((u-.087)/.064)**2)*sin(25*v+8*u)
        return V((x,y,z))
    front=k.sheet('Crushed hood',par,k.hood,facing,26,26,.82,.33,tri=True)
    # For each gore t goes anticlockwise around the cap. The seams fit
    # the perimeter of the cap exactly, even before the tape is applied.
    def edge(i,t):
        return (facing(t,0),facing(1,t),facing(1-t,1),facing(0,1-t))[i]
    def foot(i,t):
        knots=((-.301,1.796),(.355,1.784),(.318,2.18),(-.342,2.219))
        x0,z0=knots[i]
        x1,z1=knots[(i+1)%4]
        x=x0+(x1-x0)*t+.02*sin(pi*t)*sin(7*t+2*i)
        z=z0+(z1-z0)*t
        if i==2:
            z+=.319*(1-abs(2*t-1))**.82
        return V((x,-AP+.039,z))
    folds=[Creases(SEED+991+i,17) for i in range(4)]
    def gore(i,t,v):
        # A rounded overhang at the front. Cloth doubles back under the
        # left and upper edges with short buckles between the clamped areas.
        a,b=foot(i,t),edge(i,t)
        p=pointmix(a,b,v)
        hem=sin(pi*t)**.65*sin(pi*v)**.58
        w=folds[i](t,v)
        amp=(.020,.023,.019,.022)[i]
        gather=amp*w+.008*cos(25*t+v*6)+.013*abs(sin(13*t-4*v))
        n=(V((0,0,-1)),V((1,0,0)),V((0,0,1)),V((-1,0,0)))[i]
        p+=n*((.019*sin(pi*v)-.012*sin(5*v))+.97*gather)*hem
        p.y-=hem*(.009*cos(14*t+v)+.013*w+.021*exp(-((v-.89)/.14)**2))
        return p
    walls=[]
    for i in range(4):
        walls.append(k.sheet('Hood wrap',par,k.fold if i==1 else k.quilt,
                         lambda t,v:gore(i,t,v),26,17,.76,.27,tri=True))
    # Uneven return along a seam. Part of the lower hem lifts and throws
    # a thin shadow, disappearing at the top where it is compressed.
    # The narrow folded binding turns each corner independently. Its
    # darker face falls on the cap, and one side lip shows its inner ply.
    def turn(i,t,v):
        p=gore(i,t,.822+.178*min(v*2,1.))
        w=max(0.,v*2.-1.)
        overlap=(.079,.102,.105,.075)[i]
        overlap+=.012*cos(9*t-i)+.01*sin(18*t+i)
        if w:
            d=w*overlap
            p=facing(*((t,d),(1-d,t),(1-t,1-d),(d,1-t))[i])
        p.y-=.002+.015*sin(v*pi)*(.56+.44*sin(t*pi))
        p.y-=.012*v*exp(-((t-.69)/.21)**2)*(.56+.44*sin(21*t+i))
        return p
    returns=[]
    for i in range(4):
        def seam(u,v):
            return turn(i,u,v)
        returns.append(k.sheet('Gore return',par,k.fold if i in (0,1,2) else k.quilt,
                               seam,26,6,.54,.07))
        def edge_fold(u,v):
            p=turn(i,u,1.)
            d=(.079,.102,.105,.075)[i]
            end=facing(*((u,d),(1-d,u),(1-u,1-d),(d,1-u))[i])
            return pointmix(p,end,v)+V((0,.004*v,0))
        k.sheet('Gore lining',par,k.fold,edge_fold,26,1,.44,0.)
    # Tape is pressed onto the folded seams, including the relief of the
    # binding. Short folded bridges give the cap a readable front edge.
    seat=contact_surface(k.walls[3],front,*walls,*returns)
    for ix,(a,b) in enumerate([((-.088,2.451),(.028,2.494)),((-.011,2.505),(.091,2.454)),
                                ((.284,2.197),(.343,2.127)),((-.288,1.805),(-.223,1.763)),
                                ((.093,1.889),(.12,1.836)),((-.167,2.202),(-.103,2.265)),
                                ((.152,1.994),(.224,1.96))]):
        strip(k,'Hood retaining tape',par,k.fold_tape if ix!=3 else k.gum,k.skins[3],
              a,b,.032 if ix<4 else .025,.0011,14,peel=.006 if ix<2 else .002,seat=seat)
    # Taped access patch with a raked lower edge, lapped over the main blanket.
    apron_patch(k)

def apron_patch(k):
    par=k.bays[3]
    field=Creases(SEED+8,6)
    def patch(u,v):
        x,z=-.812+.254*u+.069*u*v,2.157-.023*u+.318*v
        pt=k.skins[3](x,z)
        pt.y-=.014+.014*field(u,v)+.015*exp(-((u-.86)/.12)**2-((v-.14)/.27)**2)
        return pt
    patch_ob=k.sheet('Hood access patch',par,k.smoke,patch,14,15,.46)
    for end in (0,1):
        edge=[patch(i/14,end) for i in range(15)]
        k.rows('Access turn',par,k.graphite,[edge,[p+V((0,.023,.002*(1-2*end))) for p in edge]],blend=.31,reverse=not end)
    seat=contact_surface(patch_ob,k.walls[3])
    for (a,b) in [((.007,.07),(.98,.115)),((.94,.06),(.957,.99)),((.02,.923),(.97,.959))]:
        strip(k,'Patch edge',par,k.fold_tape,patch,a,b,.049,.0008,32,peel=.003,seat=seat)
    for u in (.07,.19,.55,.803,.919):
        strip(k,'Patch tab',par,k.tape,patch,(u,.015),(u+.021,.156),.062,.0012,9,seat=seat)


def top_facing(k):
    """A shallow, turned-over flap hangs above the hood. The small row
    of snaps interrupts the shadow line under the crossed supports."""
    par=k.bays[3]
    field=Creases(SEED+418,17)
    def face(u,v):
        x=-.386+.954*u-.016*v+.019*sin(6*u+.1)*v
        z0=2.864+.049*u-.006*sin(9*u+.3)+.008*cos(17*u-.4)
        z=z0+(3.087-z0)*v
        y=-2.115-.012*(1-v)+.005*sin(17*u-3*v)+.004*sin(47*u+.8)
        y-=.011*field(u,v)+.008*exp(-((u-.114)/.043)**2)
        return V((x,y,z))
    flap=k.sheet('Apron head',par,k.smoke,face,39,10,.63,.21,tri=True)
    for end in (0,1):
        k.sheet('Upper turn',par,k.black,lambda u,v:face(u,end)+V((0,.067*v,.003*v)),39,2,.56,.12,end)
        k.sheet('Upper side turn',par,k.black,lambda u,v:face(end,v)+V((0,.067*u,.006*u)),2,10,.39,.08,not end)
    project=contact_surface(flap)
    pts=[]
    for i,u in enumerate(HEAD_SNAPS):
        p=project(face(u,.139+.02*cos(i*4)))
        pts.append((p+V((0,-.002,0)),(0,-1,0)))
    rim_fasteners(k,'Head snaps',par,pts,.008,k.lock)
    for u,v in HEAD_TABS:
        strip(k,'Head keepers',par,k.gum,face,(u,v),(u+.058,v+.035),.096,.00086,13,seat=project)

def apron_studs(k):
    par=k.bays[3]
    seat=contact_surface(k.walls[3],k.gusset)
    heads=[]
    for i,(x,z) in enumerate(ATTACH_POINTS):
        p=seat((x,0,z))
        rad=.013 if i in (2,5,8) else .009
        k.rod('Fabric washer',p+V((0,.003,0)),p+V((0,-.0025,0)),rad,
              k.lock if i in (2,4,8,10) else k.graphite,par,n=10)
        heads.append((p+V((0,-.0026,0)),(0,-1,0)))
    rim_fasteners(k,'Small cap screws',par,heads,.0058,k.dural,6)

def low_tuck(k,par,j):
    # The black skirt seen over the bright underfloor from the back is
    # tacked just above the wrapped beam with a shallow return of dark film.
    field=Creases(SEED+j+753,10)
    def cover(u,v):
        x=.821*(2*u-1)
        z0=1.628+.012*sin(14*u+.4)+.015*cos(u*6)*sin(pi*u)
        z1=1.748
        if j==3:
            # The seam is under tension at the ties, slack between them.
            z0-=.027+.026*abs(sin((u-.06)*8.1))-.008*sin(38*u+1)
            z1+=.019*sin(14*u)+.012*cos(39*u+1)
        z=z0+(z1-z0)*v
        y=-AP-.029-.009*(1-v)-.009*field(u,v)
        if j==3:
            y-=.017*field(u,v)+.016*abs(sin(27*u-2*v))*(1.-v)
        if v>.889:y=-AP-.027*(1.-v)*9+.003*v
        return (x,y,z)
    cloth=k.sheet('Lower lap',par,k.black,cover,51,6,.49,.23,tri=True)
    k.sheet('Doubled lap',par,k.fold_tape if j==3 else k.gum,lambda u,v:V(cover(u,0))+V((0,.066*v,-.003*sin(v*pi))),51,3,.41)
    seat=contact_surface(cloth)
    for u in ([.061,.445,.826,.859] if j==3 else [.177,.61,.912]):
        strip(k,'Lap tie',par,k.fold_tape if j==3 else k.gum,cover,(u,.046),(u+.007+.016*cos(25*u),.932),
              .013,.0006,12,peel=.002,seat=seat)



def aft_seal(k):
    """Seal strip and restrained cloth over the closed aft bay in the S3 corner."""
    par=k.bays[5]
    k.hide_parts(par,'Closure pins')
    # The existing corner-to-corner copper welt and rubberised seal remain.
    # Round the row of snaps on the lower fold and set them flush.
    cover=next(o for o in par.children if o.name.startswith('LM_Core.Equipment bay seal'))
    seat=contact_surface(cover)
    points=[]
    for i in range(CLOSURE_SNAPS):
        x=-.564+1.155*i/(CLOSURE_SNAPS-1)
        p=seat((x,0,1.792+.003*sin(i*18)))
        points.append((p+V((0,-.0021,0)),(0,-1,0)))
        k.rod('Closure washer',p+V((0,.004,0)),p+V((0,-.002,0)),.011,
              k.ink,par,n=12)
    rim_fasteners(k,'Closure snaps',par,points,.0073,k.dural)
    # A folded reveal follows the edge of the closed cover down to the
    # backing fabric. There is no visible cavity behind the perimeter cord.
    for sign,edge in [(-1,-.621),(1,.66)]:
        def reveal(u,v):
            x=edge+sign*(.041*u+.007*sin(16*v)*sin(pi*u))
            z=1.769+(.792-.005*sign)*v
            y=-2.102+.018*v+u*.053
            y-=.008*sin(pi*u)*cos(v*61+u*4)
            return V((x,y,z))
        k.sheet('Door return',par,k.smoke,reveal,6,41,.38,.24,sign<0,True)
        # The upper-left corner of S3 sees the +X seam of the aft cover.
        # Keep a metallic reflection on the binding at grazing incidence.
        def welt(u,v):
            p=reveal(u*.30,v)
            return p+V((sign*.003,-.006,.003*sin(pi*v)))
        k.sheet('Door welt',par,k.gum,welt,3,41,.24,.06,sign<0)
    def base_edge(u,v):
        x=-.621+1.281*u
        return (x,-2.102+v*.064,1.769-.014*v+.008*sin(32*u)*sin(pi*v))
    k.sheet('Seal return',par,k.black,base_edge,44,4,.43,.15,True)
    # Short folded keepers draw down the lower welt, with a tight return
    # over the beam. Vary the corner spacing.
    for i,x in enumerate((-.529,-.184,.404,.537)):
        def keeper(u,v):
            xx=x+(u-.5)*(.034 if i%2 else .029)+.005*sin(3*v+i)
            z=1.733+.104*v
            depth=.003+.057*smoothstep(v/.32)
            depth-=.043*smoothstep((v-.38)/.59)
            return (xx,-AP-depth,z)
        k.sheet('Welt keeper',par,k.gum if i%3 else k.tape,keeper,3,14,.28)

# --- Plume guards -------------------------------------------------------------
# Keep the shared cluster centres, mount pitch and 47 degree segment. Projecting
# the scarf cut onto the cone raises its corners, breaking the bottom line.
def guards(k):
    for w in (ob for ob in k.stage.children if ob.name.startswith('LM_Core.Deflector')):
        j=(3 if w.location.x>0 else 5) if w.location.y>0 else (1 if w.location.x>0 else 7)
        par=k.bays[j]
        k.hide_parts(w,'Plume guard','Shield binding','Guard rivets','X brace','Truss','Deflector support')
        folds=Creases(SEED+560+j,16)
        folds.add(.34,.983,.46,.13,.17,.97)
        folds.add(.246,.05,.38,.97,.119,-.94)
        folds.add(.37,.03,.79,.66,.12,.84)
        def shield(u,v):
            # The most visible rear guard has a broad diagonal crease,
            # both forward guards are buckled asymmetrically near the ears.
            phi=(u-.5)*GUARD_ARC
            a=sin(phi)
            f=(2*u-1)
            h=v*GUARD_L
            r=.916-.644*v+.029*v**3
            bow=(1-v)*.109*(f*f-1)-.024*(1-f*f)*v*v
            x=r*(cos(phi)-1)+.305-.176*h
            depth=.008*sin(9*u+2*v+j)+.003*cos(20*u+v*6)-.003*sin(30*v+9*u)
            amp=clamp(11*min(u,1-u))*clamp(13*min(v,1-v))
            if j==3:
                # A constrained Inconel dish with one soft kink running
                # out of the lower riveting. Leave room beneath the jet.
                x+=amp*(.28*depth+.009*folds(u,v))
                x+=.009*sin(pi*v)*cos(10.5*u+1.)
                x-=.017*exp(-((u-.663+.16*v)/.056)**2)*sin(v*pi)
                bottom=exp(-((u-.28)/.178)**2)
                bow+=.011*(1.-v)**4*bottom
                x+=.015*bottom*(1.-v)**4
            else:
                x+=amp*(depth+.023*folds(u,v))
            # Gentle dish to the stretched Inconel, with the deepest crease
            # just inboard of the outboard edge binding.
            x+=.028*sin(pi*u)*sin(3.9*v-.13)+.016*sin(5*u-1.93)*sin(pi*v)
            z=h+bow
            if j in (1,7):
                t=u if j==7 else 1-u
                knot=exp(-((v-(.315 if j==7 else .568))/.234)**2-((t-.135)/.233)**2)
                d=knot*(.047 if j==7 else .025)
                x+=d*(.48*sin(41*v+15*t)-.9)
                z+=d*.39*sin(17*t+18*v)
            return V((x,r*a,z))
        # Inner refractory face and softer, slightly loose exterior foil. The
        # photographed nickel catches a narrow line, not a solid white triangle.
        def back(u,v):
            p=shield(u,v)
            puff=clamp(18*min(u,1-u))*clamp(26*min(v,1-v))
            wr=.006*cos(19*u+8*v+sin(6*v))+.0029*sin(56*v+15*u+j)+.0019*sin(76*v-23*u)
            # A band of fine, short buckles near the crease. The long
            # right hand edge stays slightly stiffer under the riveted hem.
            wr*=1.-.59*clamp(4*(u-.55))
            pull=exp(-((u-.52+.048*sin(7*v))/.215)**2)
            wr+=pull*.0042*sin(125*v+24*abs(u-.527)+1.3*sin(41*v+33*u))
            if j==3:
                # Shallow, sharper puckering in the nickel behind the
                # plume face. Let the right third run taut to the hem.
                load=exp(-((u-.61+.096*v)/.29)**2)
                wr*=.34+.34*load
                wr+=.0023*load*(abs(sin(74*v+14*u+1.4*sin(38*u+15*v)))-.4)
                wr+=.004*exp(-((v-.208+.179*u)/.018)**2-((u-.53)/.39)**2)
            p.x+=.009+(.004+max(-.0105,wr))*puff
            return p
        nx,ny=(36,64) if j==3 else ((26,42) if j==5 else (20,30))
        k.sheet('Plume guard black',w,k.ink,shield,nx,ny,.13,0.,True)
        k.sheet('Plume guard outside',w,k.shield if j==3 else k.inconel,
                back,nx,ny,.76 if j==3 else .35,0.,tri=(j==3))
        rivets=[]
        for side in (0,1):
            def selvedge(u,v):
                y=u*.024/(.727-.48*v)
                p=back(1-y if side else y,v)
                p.x+=.004+.003*sin(pi*u)
                return p
            k.sheet('Guard selvedge',w,k.graphite if j!=3 or not side else k.lock,
                    selvedge,3,ny,.08,.0,side)
            def turn(u,v):
                return pointmix(shield(side,v),selvedge(0.,v),u)
            k.sheet('Shield return',w,k.graphite,turn,2,ny,.16,.0,not side)
            ns=GUARD_RIVETS[0]
            for t in range(ns):
                p=selvedge(.55,(t+.5)/ns)
                rivets.append((p,(1,0,0)))
            def binding(u,v):
                p=back(u,1-v*.014 if side else v*.027)
                p.x+=.003+.003*sin(pi*v)
                return p
            k.sheet('Guard edge',w,k.graphite,binding,nx,3,.13,0.,side)
            k.sheet('Shield edge return',w,k.graphite,lambda u,v:pointmix(shield(u,side),
               binding(u,0),v),nx,2,.14,.0,side)
            ns=GUARD_RIVETS[1] if not side else 8
            for t in range(ns):
                rivets.append((binding((t+.5)/ns,.5),(1,0,0)))
        rim_fasteners(k,'Shield rivets',w,rivets,.007,k.dural,6)
        guard_supports(k,par,w,shield,j)

def guard_supports(k,par,w,shield,j):
    """Thin triangulated braces across the closed bay, spaced in depth."""
    tf=par.matrix_basis.inverted() @ w.matrix_basis
    center=tf@shield(.5,0)
    def strut(name,a,b,r):
        k.rod(name,a,b,r,k.dural,par,n=12)
        for x,y in [(a,b),(b,a)]:
            end=pointmix(x,y,.049/(x-y).length)
            k.rod('Strut end',x,end,r+.0039,k.lock,par,n=10)
    k.ball('Plume guard toe',center,.028,k.lock,par,n=10)
    for s in [-1,1]:
        u=1. if s>0 else 0.
        top=tf@shield(u,.982)
        hem=tf@shield(u,0)
        k.ball('Guard ear',top,.019,k.lock,par,n=10)
        k.ball('Outer clevis',hem,.022,k.dural,par,n=10)
        lug=V((s*.685,-2.151,2.83 if j==3 else 2.862))
        # Crimped anchor plates stand clear of the fabric at pickup points.
        k.box('Deflector hard point',(lug.x,-2.083,lug.z),(.109,.119,.088),k.deep,par,
              (.012,s*.098,.009),.009)
        k.box('Anchor plate',(lug.x,-2.145,lug.z),(.063,.018,.055),k.lock,par,(0,.19*s,0),.004)
        k.rod('Anchor head',lug,lug-V((0,.021,0)),.018,k.light,par,8)
        strut('Deflector support',lug,top,.0125)
        strut('Foot brace',lug,center,.010)
        # Two lower rods cross at different depths. Both terminate in the
        # existing upper outrigger pickups outside the blanket corners.
        start=V((-s*.805,-2.129-.036*s,3.045-.039*s))
        strut('Crossed rod',start,hem,.009)
        k.rod('Outer lug',start,start+V((0,.118,.018)),.032,k.deep,par,n=10)


# --- Underside ---------------------------------------------------------------
# The moving margin in S3 includes the underside of the right girder. Each
# section has a turned edge. The folds on either side of a taped lap do not
# meet on the same pitch.
def floor_sectors(k):
    for j,par in enumerate(k.bays):
        # The upper deck is still the shared backing under the stage joint.
        for o in par.children:
            if o.name.startswith('LM_Core.Deck') and o.data.vertices[0].co.z<2.:
                k.replaced.append(o)
        field=Creases(SEED+890+j,19)
        for sign in (0,1):
            field.add(sign,.94,.5,.02,.103,-.89)
            field.add(sign,.91,.36+.15*sign,.29,.07,.69)
        def floor(u,t):
            # Arc at the gimbal cover to a straight edge on the octagon.
            angle=(u-.5)*pi/4
            p=V((.807*sin(angle),-.807*cos(angle),FLOOR-.053))
            q=V(((2*u-1)*HALF,-AP,FLOOR))
            co=pointmix(p,q,t)
            held=clamp(13*min(u,1-u))*clamp(12*min(t,1-t))
            sag=.025*sin(t*pi)
            w=.026*field(u,t)+.009*cos(14*u+6*t+j)+.004*sin(54*u-9*t+j)
            co.z+=held*w-sag
            return co
        nu,nv=(42,28) if j in (4,5,6,7) else (26,23)
        k.sheet('Nickel floor %d'%j,par,k.ni,floor,nu,nv,.48)
        # One lapped panel edge is free to lift slightly over the next.
        def overlap(u,v):
            p=floor(v*.04,u)
            p.z-=.003+.005*sin(v*pi)+v*(.005+.009*abs(sin(8*u+j)))
            return p
        k.sheet('Lifted floor seam',par,k.crush,overlap,nv,3,.38,.08,True)
        # Turn the outer blanket around and up to the beam. Thin splices
        # heat differently near the crease, exposing the nickel at breaks.
        def margin(u,v):
            lip=.013*(.45*sin(64*u+j)+sin(19*u+j))*(1.-abs(2*u-1)**7)
            x=HALF*(2*u-1)
            z=FLOOR+.075*v*v+lip*(1.-v)-.015*sin(pi*v)
            depth=.017*sin(pi*v)+.006*sin(37*u+2*v+j)
            return V((x,-AP-.002-depth,z))
        metal=k.ni if j in (5,7) else k.fold_tape if j==3 else k.deep
        k.sheet('Nickel return',par,metal,margin,nu,6,.41)
        if j in (3,5):
            low_tuck(k,par,j)
        k.sheet('Edge tuck',par,k.ni,lambda u,v:pointmix(floor(u,1),margin(u,0),v),
               nu,2,.34)
        if j in FLOOR_BREAKS:
            l=FLOOR_BREAKS[j]
            def splice(u,v):
                p=margin(l+.163*u+.008*v,v)
                p+=V((0,-.007-.003*cos(16*u+v*7),-.009*(1.-v)))
                return p
            k.sheet('Nickel break',par,k.ni,splice,15,4,.57)
            strip(k,'Nickel break tie',par,k.gum,splice,(.115,.045),(.178,.931),.08,.004,6)
        if j==5:
            # The original sealed box and closure hardware are retained.
            for o in par.children:
                if o.name.startswith('LM_Core.Equipment bay seal'):
                    k.assignments.append((o,k.smoke))
                if o.name.startswith('LM_Core.Closure strip'):
                    k.assignments.append((o,k.gum))

def bellows(k):
    k.replace('DPS blanket')
    # Annular heat blanket just touching the coupling at the bottom and
    # captured above the floor at its outer edge. The lower face reflects
    # partly into the top of the niobium extension.
    prof=[(.58,1.336,0),(.605,1.33,.004),(.624,1.338,.006),(.64,1.353,.009),
          (.668,1.366,.012),(.691,1.373,.016),(.709,1.406,.019),(.746,1.416,.021),
          (.764,1.446,.019),(.783,1.47,.022),(.806,1.489,.018),(.825,1.504,.012),
          (.844,1.521,.011),(.86,1.54,.008),(.881,1.55,.004),(.908,1.594,.002)]
    n=BELLOWS_ANGULAR
    rows=[]
    for i,(radius,h,w) in enumerate(prof):
        row=[]
        for q in range(n):
            a=tau*q/n
            folds=abs(sin(22*a+.046*i+.46*cos(5*a+.51*i)))-.63
            falter=sin(63*a+.08*i+sin(13*a+.5*i))
            r=radius+w*(folds+.39*falter+.34*sin(11*a-.23*i))
            z=h-w*(.62*folds+.60*falter+.47*cos(8*a+.33*i)+k.rng.uniform(-.36,.37))
            row.append(ring(r,a,z))
        rows.append(row)
    k.rows('DPS heat blanket',k.stage,k.crush,rows,True,.39)
    # A break at each thermal segment. Low profile folded seams.
    for idx in range(0,n,n//BELLOWS_SEAMS):
        m=k.ni if idx%(2*n//BELLOWS_SEAMS) else k.lock
        swatches=[]
        for i,row in enumerate(rows):
            band=[]
            for d in [0,1,2]:
                pt=row[(idx+d)%n].copy()
                pt.z-=.004+.004*(d==1)
                band.append(pt)
            swatches.append(band)
        k.rows('Bellows lap',k.stage,m,swatches,blend=.23)
    k.turned('Gimbal seal',k.stage,k.lock,[(.581,1.328),(.606,1.328),(.608,1.332),
                 (.607,1.34),(.593,1.34)],144)
    k.turned('Gimbal restraint',k.stage,k.tape,[(.608,1.341),(.617,1.342),(.617,1.347),
               (.598,1.347)],112)

def beam_wraps(k):
    # The beam is structural. Wrap its outer face with a membrane, rolling
    # it back over the underside and into the nickel floor.
    for j,par in enumerate(k.bays):
        if j%2:continue
        k.hide_parts(par,'Heat skirt')
        field=Creases(SEED+423+j,18)
        for u in HEAT_GATHERS.get(j,()):
            field.add(u,.32,.55,.949,.07,1.)
            field.add(u,.28,.3+.38*u,.865,.095,-1.1)
            field.add(u,.25,.095+.862*u,.962,.04,1.2)
        straps=STRAPS[j//2]
        def compression(x):
            return min(1.,.13+15.*min(abs(x-a) for a in straps))
        def top(u,v):
            x=(2*u-1)*HALF
            edge=clamp(13*min(u,1-u))*compression(x)
            z=1.505+.228*v-.009*sin(35*u+7*v+j)*edge*(1-v)
            y=-AP-.091*(1-v)
            y-=edge*(.024*field(u,v)+.008*sin(28*u-5*v+j))*sin(pi*v)
            y-=.008*(1-v)*edge*(abs(cos(13*u+4*v))+.23*cos(34*u))
            return V((x,y,z))
        def under(u,v):
            x=(2*u-1)*HALF
            a=(1.5*v-.5)*pi
            wave=sin(39*u-3*v+j)+.57*sin(16*u+9*v+j)+.3*sin(93*u+7*v)
            free=clamp(min(u,1-u)*17)*sin(pi*v)**.56*compression(x)
            R=.097+free*(.011*wave+.016*field(u,v)+.011*sin(21*u-9*v+j))
            # The seam pulls the film up toward the beam, making one
            # long crease inside the turn and softer facets near the bottom.
            R+=.017*compression(x)*exp(-((v-.184-.036*sin(j+16*u))/.073)**2)
            y=-AP+R*sin(a)
            z=1.50-R*cos(a)+.007*v
            if v==0.:return top(u,0.)
            return V((x,y,z))
        nu=85 if j==6 else 49
        cloth=k.sheet('Lower heat apron',par,k.ochre if j in (2,4) else k.deep,top,nu,13,.26,.24,tri=(j in (2,6)))
        seat=contact_surface(cloth)
        turn=k.sheet('Gathered underturn',par,k.copper if j in (2,4) else k.deep,
                     under,nu,16,.25,.23,True,tri=(j in (2,6)))
        if j==6:
            end_wrap=(par,turn)
        if j==2:
            near_wrap=(par,cloth,turn)
        beam_ends(k,par,under,top)
        # The leading edge rolls out slightly, its interior caught under
        # a thin hem. Leave most of the broad patch in the shade.
        def edge(u,v):
            q=top(u,.935+.065*v)
            q.y-=.006+.005*sin(pi*v)+.002*cos(68*u+j)
            return q
        k.sheet('Apron doubler',par,k.tape if j in (2,6) else k.gum,edge,nu,3,.44)
        for u in HEAT_GATHERS.get(j,()):
            def gather(t,v):
                a=u+(t-.5)*(.116+.069*v)
                p=top(a,.06+.78*v)
                d=.007+.012*abs(sin(12*t-4*v))+.019*(abs(cos(6*t-.4*v))-.32)
                p.y-=.004+sin(pi*t)*d
                return p
            cloth=k.sheet('Pick-up gather',par,k.deep,gather,15,10,.58,.14)
            strip(k,'Gather ties',par,k.gum,gather,(.07,.14),(.94,.25),.103,.00086,27,peel=.008,seat=contact_surface(cloth))
        # Removable retaining bands. Compressed film, deliberate return
        # under the load so no strap is suspended below the rolled edge.
        for i,pos in enumerate(straps):
            width=(.024,.04,.029)[i]
            def band(t,v):
                x=pos+width*(t-.5)+.008*cos(4*v+j+i)
                u=.5+x/(2*HALF)
                if v<=.39:
                    p=seat(top(u,1.-v/.39))
                    p.y-=.0024+.0016*sin(pi*t)
                else:
                    g=(v-.39)/.61
                    p=under(u,g)
                    a=(1.5*g-.5)*pi
                    p+=V((0,.0049*sin(a),-.0049*cos(a)))
                return p
            k.sheet('Beam retainer',par,(k.tape,k.graphite,k.gold)[i],band,3,56,.18,.019,True)

    # Work from the assembled, triangulated underside to keep the folded
    # edge in contact even where the crinkles change direction.
    girder_reinforcement(k,*near_wrap)
    beam_overlap(k,*end_wrap)


def girder_reinforcement(k,par,front,lower):
    """A narrow folded doubler at the lower blanket joint. The exposed
    nickel and the top tape follow the same wrinkled girder."""
    seat=contact_surface(front,lower)
    def cover(u,v):
        x=-.322+.26*u+.029*v+.008*sin(3*v+u*4)
        z=1.438+.008*sin(7*u)+.204*v+.019*u
        p=seat((x,-AP-.05,z))
        p.y-=.004+.014*sin(pi*u)*abs(cos(8*u-4*v))
        return p
    sheet=k.sheet('Beam doubler',par,k.ochre,cover,14,13,.52,.138)
    def hem(u,v):
        p=cover(u,0)
        return pointmix(p,seat(p-V((.002,0,.009))),v)-V((0,.006*sin(pi*v),.008*sin(pi*v)))
    k.sheet('Beam nickel reveal',par,k.edge_foil,hem,14,3,.39,.08,True)
    press=contact_surface(sheet,lower,front)
    for i,(a,b) in enumerate((((.03,.225),(.936,.19)),((.117,.86),(.25,.286)))):
        strip(k,'Doubler tie',par,k.fold_tape if i else k.straw,cover,
              a,b,.083,.0018,14,seat=press)


def settle_pleat(ob,x0,x1):
    """The leading hem moves a few mm under inertia. One overshoot.
    Shot setup offsets J keys. No dynamic simulation or runtime dependency.
    """
    ob.shape_key_add(name='DESCENT_Dressed')
    flex=ob.shape_key_add(name='DESCENT_Stop')
    keys=ob.data.shape_keys
    keys.name=ob.name+' flex'
    flex.slider_min=-1.
    for vert in flex.data:
        p=vert.co
        free=smoothstep((1.482-p.z)/.079)
        free*=smoothstep(min(p.x-x0,x1-p.x)/.073)
        # The load arrives at the right leg. Keep both corners in the
        # fasteners, leave only the doubled edge of this span free.
        flexion=free*(.81+.19*sin(42*p.x))
        p.z-=.0068*flexion
        p.y+=.0042*flexion
    for frame,value in ((317,0.),(319,.92),(321,1.),(325,-.32),(329,.086),(334,0.)):
        flex.value=value
        flex.keyframe_insert('value',frame=frame)
    keys.animation_data.action.name=ob.name+' take load'
    B.on_J(keys)


def beam_overlap(k,par,lower):
    """Folded shallow lap on the right girder, visible above the S3 pad.
    Take a radial section from the shell to put nickel on the underside,
    dark amber on the wrapped side. Hide both ends under the existing foil.
    """
    from mathutils.bvhtree import BVHTree
    shell=BVHTree.FromPolygons([v.co[:] for v in lower.data.vertices],
                               [p.vertices[:] for p in lower.data.polygons])
    x0,x1=-.288,.095
    def ray(x,t,height):
        a=1.86*t-1.46
        n=V((0.,sin(a),-cos(a)))
        axis=V((x,-AP,1.50))
        p=shell.ray_cast(axis+.25*n,-n,.24)[0]
        if p is None:p=axis+.096*n
        return p+height*n
    def edge(u):
        return .792+.067*sin(14*u+.6)+.061*sin(19*u-.34)+.137*sin(pi*u)
    def lap(u,v):
        x=x0+u*(x1-x0)+.011*sin(3*v+u*4)
        t=.049+(edge(u)-.049)*v
        pressure=sin(pi*u)**.51*clamp(6*v)
        buckle=.004*cos(24*u+7*v)+.002*sin(39*u-v*15)+.003*sin(13*v+7*u)
        return ray(x,t,.0027+pressure*(.009+.007*v+buckle))
    def fold(u,v):
        p=lap(u,1.)
        q=ray(p.x,edge(u)-.13,.0005)
        return pointmix(p,q,v)+V((0,.006*sin(v*pi),-.003*sin(v*pi)))
    # Double backing and a bent nickel edge return into the same material.
    loose=k.sheet('Right girder overlap',par,k.copper,lap,29,10,.32,.153,True)
    reverse=k.sheet('Rolled girder seam',par,k.edge_foil,fold,29,3,.51,0.,True)
    for ob in (loose,reverse):
        settle_pleat(ob,x0,x1)
    # A retaining band crosses one end, pressed into the curved surface.
    def cinch(u,v):
        x=x1-.03+.031*(u-.5)-.017*v+.006*cos(5*v)
        p=ray(x,.027+.949*v,.001+.017*sin(pi*v)**.56)
        return p
    keeper=k.sheet('Fold keeper',par,k.fold_tape,cinch,3,21,.22,.042,True)
    settle_pleat(keeper,x0,x1)
    seat=contact_surface(loose)
    for i,(x,z,d) in enumerate(((-.24,1.456,-.011),(-.074,1.473,.013))):
        tag=strip(k,'Keeper tag',par,k.edge_foil if i else k.fold_tape,
                  lambda a,b:(a,-AP-.1,b),(x,z),(x+.066,z+d),.017,.0012,14,
                  peel=.0028,seat=seat)
        settle_pleat(tag,x0,x1)


def beam_ends(k,par,under,top):
    """Tuck the open ends of the membrane into annular puckers at each pin."""
    for side in (0,1):
        sign=2*side-1
        tip=V((sign*(HALF+.009),-AP-.017,1.505))
        def cap(u,v):
            p=under(side,u)
            z=.008*cos(37*u+2*v)*sin(v*pi)
            p=p.lerp(tip,v*.998)
            p.x+=sign*(z+.032*sin(pi*v))
            return p
        k.sheet('Beam cover end',par,k.deep,cap,16,6,.38,.09,not side)
        k.sheet('Beam tuck',par,k.gum,lambda u,v:
                pointmix(top(side,u),V((sign*(HALF-.012),-AP+.007,1.50+.179*u)),v),13,3,.4)

def build():
    """Dress the closed assembly created by base. The existing LM flight
    action carries the entire package through descent, skid and final hold.
    """
    k=Parts()
    engine(k)
    radar(k)
    lower_lines(k)
    stage_joint(k)
    face_blankets(k)
    cover_flaps(k)
    # Isolate the hand cuts on the hood from the grain of the next
    # assembly. A trim change here must not change the jet shields.
    rng=k.rng
    k.rng=Random(SEED+271)
    hood(k)
    k.rng=rng
    guards(k)
    floor_sectors(k)
    bellows(k)
    beam_wraps(k)
    apron_studs(k)
    aft_seal(k)
    top_facing(k)
    folded_joints(k)
    junction_details(k)
    k.finish()
