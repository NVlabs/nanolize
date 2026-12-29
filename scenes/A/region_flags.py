"""Gando • the little ground covers under 001's nose.

All dimensions in apron metres. Build-time wind model -> absolute shape keys.
The four fixed points belong to base. Do not transform the shared probe.

Edit wind() to retime individual tugs, web_angles() to adjust the small
reaction of the sewn tabs. cut_tape() sets the permanent folds, curved
cross section and cut. wear() places the thin spots on the flat pattern.
For a new sky, check cotton()'s transmitted red against the outer dawn in
S1 frames 1 and 29. Use the same fabric in both shots.
"""
from math import cos, sin, tau
import bpy
import numpy as np
from mathutils import Vector, Matrix
import base
import shared

NS = 'FLAGS_'
SEED = 730630
FIRST_POSE, LAST_POSE = -2, 219
STITCH_PITCH = .0064
WEAR_CHANNEL = NS+'Weathered'
STITCH_CHANNEL = NS+'Linen'
# In order: probe, port radome, fork (near, far), under the visor.
STATION = (0, 1, 2, 2, 3)
COVER_NAMES = ('Boot','Radome','Double','Aft')
RING_R = .0163
WEB_DROP = (.041, .129, .078, .041)
PICKUP_LENGTH = (.151,.117,.084)
SCREWS_PER_PLATE = 3
LABELS = ('Needle', 'Twist', 'ForkPort', 'ForkInner', 'Lee')
WIDTH = (.064, .062, .048, .049, .055)
ROWS = (118, 68, 80, 77, 67)
FRAYS = (3, 1, 0, 2, 1)
EYES = (0, 2)
BINDINGS = (0, 1, 2)
WEB_CINCH_TURNS = 3
SET_FOLDS = {0:(.336,.038), 1:(.665,-.046), 4:(.395,.043)}
SKIN_AT = (None, (3.41,-2.19), (4.63,-2.52), (6.25,-2.93))
# Direction, toe-out and bank of each sewn loop.
THROAT = ((.99,-.15,-.18), (1.09,-.24,.23), (1.08,-.17,-.10), (1.18,.10,.29))
X, Y, Z = Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))


def cotton(tree,bs,colour,faded,hem):
    """Double-turn edges are denser. The open centre scatters the sky behind
    it, including a small direct transmission through the warp. All patterns
    use laid-out metres on the fabric, so nothing swims as the tape twists."""
    def node(what,x,y):
        n=tree.nodes.new('ShaderNode'+what)
        n.location=(x,y)
        return n

    link=tree.links.new
    bs.location=(0,400)
    bs.inputs['Sheen Weight'].default_value=.22
    bs.inputs['Sheen Roughness'].default_value=.57
    bs.inputs['Sheen Tint'].default_value=shared._linear('#EAAB99')
    bs.inputs['Specular IOR Level'].default_value=.33
    uv=node('TexCoord',-1750,160).outputs['UV']
    brush=node('VectorMath',-1520,-250)
    brush.operation='MULTIPLY'
    brush.inputs[1].default_value=(78.,305.,1.)
    link(uv,brush.inputs[0])
    warp=node('TexNoise',-1280,-240)
    warp.inputs['Scale'].default_value=1.
    warp.inputs['Detail'].default_value=2.5
    link(brush.outputs[0],warp.inputs[0])
    cloud=node('TexNoise',-1270,400)
    cloud.inputs['Scale'].default_value=15.8
    cloud.inputs['Roughness'].default_value=.64
    cloud.inputs['Detail'].default_value=4.
    link(uv,cloud.inputs[0])
    mix=node('MixRGB',-1040,320)
    mix.inputs[0].default_value=.28
    link(cloud.outputs[0],mix.inputs[1])
    link(warp.outputs[0],mix.inputs[2])
    grain=mix.outputs[0]
    variation=node('ValToRGB',-822,420)
    link(grain,variation.inputs[0])
    a,b=variation.color_ramp.elements
    a.position=.302
    b.position=.676
    a.color=tuple(x*.57 for x in colour[:3])+(1.,)
    b.color=(min(colour[0]*1.92,.87),colour[1]+.026,colour[2]+.024,1.)
    surface=variation.outputs[0]
    if faded:
        geo=node('NewGeometry',-770,100)
        dye=node('MixRGB',-510,285)
        dye.inputs[2].default_value=shared._linear(faded)
        link(geo.outputs['Backfacing'],dye.inputs[0])
        link(surface,dye.inputs[1])
        surface=dye.outputs[0]
    # The folded repairs interrupt the dye. Colour and absorption are fixed
    # to the laid-out web even on the fluttering selvage.
    wear=node('Attribute',-1280,750)
    wear.attribute_name=WEAR_CHANNEL
    worn=node('MixRGB',-270,480)
    worn.inputs[2].default_value=shared._linear('#E68271')
    link(surface,worn.inputs[1])
    link(wear.outputs['Fac'],worn.inputs[0])
    dye=worn.outputs[0]
    thread=None
    if hem:
        # Lock stitch, seen as an interrupted pale line and tiny glints.
        seam=node('Attribute',-1240,1130)
        seam.attribute_name=STITCH_CHANNEL
        x=node('SeparateXYZ',-1460,865)
        link(uv,x.inputs[0])
        freq=node('Math',-1040,1045)
        freq.operation='MULTIPLY'
        freq.inputs[1].default_value=tau/STITCH_PITCH
        link(x.outputs['X'],freq.inputs[0])
        stitch=node('Math',-840,1045)
        stitch.operation='SINE'
        link(freq.outputs[0],stitch.inputs[0])
        bias=node('MapRange',-610,1065)
        bias.inputs['From Min'].default_value=-.73
        bias.inputs['From Max'].default_value=-.34
        bias.inputs['To Min'].default_value=.08
        bias.inputs['To Max'].default_value=.87
        link(stitch.outputs[0],bias.inputs[0])
        thread=node('Math',-390,1030)
        thread.operation='MULTIPLY'
        link(seam.outputs['Fac'],thread.inputs[0])
        link(bias.outputs[0],thread.inputs[1])
        stitch_colour=node('MixRGB',-143,935)
        stitch_colour.inputs[2].default_value=shared._linear('#E5AD8A')
        link(thread.outputs[0],stitch_colour.inputs[0])
        link(dye,stitch_colour.inputs[1])
        dye=stitch_colour.outputs[0]
    link(dye,bs.inputs['Base Color'])
    rough=node('MapRange',-820,-200)
    rough.inputs['To Min'].default_value=.37
    rough.inputs['To Max'].default_value=.80
    link(warp.outputs[0],rough.inputs[0])
    link(rough.outputs[0],bs.inputs['Roughness'])
    bump=node('Bump',-496,-167)
    bump.inputs['Strength'].default_value=.36
    bump.inputs['Distance'].default_value=.00037
    link(warp.outputs[0],bump.inputs['Height'])
    normal=bump.outputs[0]
    if thread:
        raised=node('Bump',-180,-200)
        raised.inputs['Strength'].default_value=.41
        raised.inputs['Distance'].default_value=.00044
        link(thread.outputs[0],raised.inputs['Height'])
        link(normal,raised.inputs['Normal'])
        normal=raised.outputs[0]
    link(normal,bs.inputs['Normal'])

    scatter=node('BsdfTranslucent',30,610)
    scatter.inputs['Color'].default_value=(.262,.026,.041,1) if hem else (
        min(.975,colour[0]*2.2),colour[1]*1.58+.010,colour[2]*1.32+.012,1)
    if faded:
        reverse=node('MixRGB',-240,1280)
        reverse.inputs[1].default_value=scatter.inputs['Color'].default_value
        reverse.inputs[2].default_value=(.98,.135,.128,1.)
        link(geo.outputs['Backfacing'],reverse.inputs[0])
        link(reverse.outputs[0],scatter.inputs['Color'])
    link(normal,scatter.inputs['Normal'])
    mix=node('MixShader',365,450)
    mix.inputs[0].default_value=.24 if hem else .34
    link(bs.outputs[0],mix.inputs[1])
    link(scatter.outputs[0],mix.inputs[2])
    # The old transverse folds have lost dye as well as sizing. Keep that
    # colour in the transmitted sky, where most of the exposure comes from.
    trans=node('BsdfTransparent',388,248)
    through=node('MixRGB',86,98)
    # Two thicknesses at the turn. Keep the different dye lots in
    # transmitted light too. Under the radome this is almost all we see.
    through.inputs[1].default_value=(
        (.47,.041,.058,1.) if hem else
        (.986,.041,.061,1.) if faded else
        (min(.92,.14+colour[0]*1.64),.058+colour[1]*2.12,.064+colour[2]*1.68,1.))
    if faded:
        back=node('MixRGB',-245,55)
        back.inputs[1].default_value=through.inputs[1].default_value
        back.inputs[2].default_value=(.97,.265,.246,1.)
        link(geo.outputs['Backfacing'],back.inputs[0])
        link(back.outputs[0],through.inputs[1])
    through.inputs[2].default_value=(.985,.58,.41,1.)
    link(wear.outputs['Fac'],through.inputs[0])
    link(through.outputs[0],trans.inputs[0])
    porosity=node('MapRange',-416,-454)
    porosity.inputs['From Min'].default_value=.426 if faded else .343
    porosity.inputs['From Max'].default_value=.695 if faded else .757
    # The exposed probe tag has lost more of its finish to salt and sun
    # than the stouter tape underneath the nose.
    dense,open_yarn=(.025,.289) if hem else ((.066,.94) if faded else (.045,.518))
    porosity.inputs['To Min'].default_value=dense
    porosity.inputs['To Max'].default_value=open_yarn
    # Light falls off quickly through yarn at a raking angle.
    open_weave=node('Math',-651,-534)
    open_weave.operation='MULTIPLY_ADD'
    open_weave.inputs[1].default_value=.64
    link(wear.outputs['Fac'],open_weave.inputs[0])
    link(grain,open_weave.inputs[2])
    link(open_weave.outputs[0],porosity.inputs[0])
    geo=node('NewGeometry',-445,-797)
    angle=node('VectorMath',-208,-699)
    angle.operation='DOT_PRODUCT'
    link(geo.outputs['Normal'],angle.inputs[0])
    link(geo.outputs['Incoming'],angle.inputs[1])
    incidence=node('MapRange',37,-627)
    incidence.inputs['From Min'].default_value=.29
    incidence.inputs['From Max'].default_value=.88
    incidence.inputs['To Min'].default_value=.062
    incidence.inputs['To Max'].default_value=1.
    link(angle.outputs['Value'],incidence.inputs[0])
    tint=node('Math',307,-377)
    tint.operation='MULTIPLY'
    link(porosity.outputs[0],tint.inputs[0])
    link(incidence.outputs[0],tint.inputs[1])
    mix2=node('MixShader',649,416)
    link(tint.outputs[0],mix2.inputs[0])
    link(mix.outputs[0],mix2.inputs[1])
    link(trans.outputs[0],mix2.inputs[2])
    out=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    out.location=(900,416)
    link(mix2.outputs[0],out.inputs[0])


def dyed(name, colour, rough=.56, metal=0., cloth=False, faded=None):
    m = bpy.data.materials.new(NS+name)
    m.diffuse_color = shared._linear(colour)
    m.use_nodes = True
    tree = m.node_tree
    bs = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value = m.diffuse_color
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    if cloth:
        cotton(tree,bs,m.diffuse_color,faded,name=='BoundEdge')
    elif name in ('RedRubber','Binding','ScoredBrass','CottonWeb','CrimpRub','Oxide','Wire','NewWeb','Bakelite','Roll'):
        # Rubber rubbed glossy on the peaks, fuzz on the cotton web.
        info=tree.nodes.new('ShaderNodeTexCoord')
        info.location=(-1080,145)
        grit=tree.nodes.new('ShaderNodeTexNoise')
        grit.location=(-850,145)
        grit.inputs['Scale'].default_value=90. if not metal else 352.
        grit.inputs['Detail'].default_value=4.
        ramp=tree.nodes.new('ShaderNodeValToRGB')
        ramp.location=(-575,305)
        c0,c1=ramp.color_ramp.elements
        c0.position,c1.position=.26,.74
        c0.color=tuple(z*.55 for z in m.diffuse_color[:3])+(1.,)
        c1.color=tuple(min(.86,z*1.63) for z in m.diffuse_color[:3])+(1.,)
        gloss=tree.nodes.new('ShaderNodeMapRange')
        gloss.location=(-529,-22)
        gloss.inputs['To Min'].default_value=rough-.19
        gloss.inputs['To Max'].default_value=rough+.14
        tree.links.new(info.outputs['Generated'],grit.inputs['Vector'])
        tree.links.new(grit.outputs['Fac'],ramp.inputs[0])
        tree.links.new(grit.outputs['Fac'],gloss.inputs[0])
        tree.links.new(ramp.outputs[0],bs.inputs['Base Color'])
        tree.links.new(gloss.outputs[0],bs.inputs['Roughness'])
    return m


def finishes():
    mats = {key:shared.finish(key, NS+'Fittings') for key in
            ('steel','alloy','gasket','dark','red')}
    mats.update(
        oxidised=dyed('Oxide','#878787',.46,.71),
        hook=dyed('Wire','#484037',.36,.89),
        choke=dyed('Bakelite','#60202A',.42),
        stripe=dyed('Roll','#C6886D',.71),
        new_web=dyed('NewWeb','#A7382A',.61),
        hide=dyed('RedRubber','#98242F',.39), cord=dyed('Binding','#64202A'),
        lip=dyed('SunnedSeam','#BF5749',.48), brass=dyed('ScoredBrass','#CA995B',.4,.81),
        scuff=dyed('WornBrass','#E6C286',.32,.74),
        stain=dyed('CrimpRub','#432D28',.62), buff=dyed('BuffLinen','#C1A279',.71),
        fray=dyed('FrayedWarp','#923239',.81),
        web=dyed('CottonWeb','#AD905F',.79), stitch=dyed('SewingSilk','#E58C78',.56),
        hems=dyed('BoundEdge','#701627',.61,cloth=True))
    # Same dye lot as the test markings, differing time in the sun.
    for j,colour in enumerate((shared.TEST_RED,'#CA4940','#8A1E2E','#732039','#912535')):
        mats[j] = dyed(LABELS[j]+' Cotton',colour,.69,cloth=True,
                       faded='#DE8580' if j==0 else None)
    return mats


def mesh(coll,root,name,origin,verts,faces,slots,ids,uv=None):
    me=bpy.data.meshes.new(NS+name)
    me.from_pydata(verts,[],faces)
    for m in slots:
        me.materials.append(m)
    me.polygons.foreach_set('material_index', np.asarray(ids,dtype=np.int32))
    me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    if uv is not None:
        layer=me.uv_layers.new(name=NS+'Grain')
        idx=np.empty(len(me.loops),dtype=np.int32)
        me.loops.foreach_get('vertex_index',idx)
        layer.data.foreach_set('uv',np.asarray(uv,dtype=np.float32)[idx].reshape(-1))
    me.update()
    ob=bpy.data.objects.new(NS+name,me)
    coll.objects.link(ob)
    ob.parent=root
    ob.location=origin
    return ob


class Fitting:
    """Small turned parts and bent wire joined by station, close local origins."""
    def __init__(self, origin):
        self.origin=origin
        self.verts, self.faces, self.ids, self.slots = [], [], [], []

    def strip(self, rows, mat, close=False, caps=False):
        if mat not in self.slots:
            self.slots.append(mat)
        mid=self.slots.index(mat)
        n=len(rows[0])
        first=len(self.verts)
        self.verts.extend(v-self.origin for row in rows for v in row)
        for j in range(len(rows) if close else len(rows)-1):
            a=first+j*n
            b=first+((j+1)%len(rows))*n
            for i in range(n):
                k=(i+1)%n
                self.faces.append((a+i,a+k,b+k,b+i))
                self.ids.append(mid)
        if caps:
            self.faces.append(tuple(range(first+n-1,first-1,-1)))
            self.faces.append(tuple(range(len(self.verts)-n,len(self.verts))))
            self.ids.extend((mid,mid))

    def turned(self, p, axis, profile, mat, n=24, reference=None, ratio=1., hollow=False):
        a=axis.normalized()
        u=a.orthogonal().normalized() if reference is None else (reference-a*reference.dot(a)).normalized()
        v=a.cross(u)
        ring=[cos(tau*i/n)*u+ratio*sin(tau*i/n)*v for i in range(n)]
        self.strip([[p+a*s+r*d for d in ring] for s,r in profile], mat, hollow, not hollow)

    def wire(self, pts, radius, mat, n=7, loop=False):
        rows=[]
        for j,p in enumerate(pts):
            prev=pts[j-1] if j or loop else p
            after=pts[(j+1)%len(pts)] if loop or j+1<len(pts) else p
            d=(after-prev).normalized()
            u=(u-u.dot(d)*d).normalized() if j else d.orthogonal().normalized()
            v=d.cross(u)
            rows.append([p+radius*(cos(i*tau/n)*u+sin(i*tau/n)*v) for i in range(n)])
        self.strip(rows,mat,loop,not loop)

    def loop(self, p, u, v, r, mat, count=28, sides=8):
        self.wire([p+cos(tau*i/count)*u+sin(tau*i/count)*v for i in range(count)],r,mat,sides,True)

    def finish(self,coll,root,mats,name):
        return mesh(coll,root,name,self.origin,self.verts,self.faces,
                    [mats[m] for m in self.slots],self.ids)


def pitot_boot(parts):
    # 6-11 mm radius terminal section. Leave both metal vanes visible.
    centre=parts.origin
    axis=(base.probe(-.65)-base.probe(-1.)).normalized()
    up=axis.cross(Y)
    parts.turned(centre,axis,[(-.172,.0037),(-.170,.008),(-.166,.0103),
        (-.153,.0115),(-.09,.012),(-.026,.014),(.018,.0148),(.041,.0142),
        (.045,.016),(.055,.0158),(.058,.014),(.058,.0095),(.054,.0087),(-.162,.0057),(-.163,.003)],'hide',32,Y,hollow=True)
    parts.turned(centre,axis,[(-.173,.002),(-.171,.006),(-.169,.006)],'hide',24)
    parts.loop(centre+.049*axis,Y*.0157,up*.0157,.00218,'lip')
    # Pinched lip at the open end, powdered on the crown. The darker
    # compression line under the roll remains even after the cap is removed.
    parts.loop(centre+.042*axis,Y*.0147,up*.0144,.00193,'cord')
    cuff=[centre+(.053+.0025*sin(2.4*q))*axis+
          (.01545+.00076*cos(2*q))*(-Y*cos(q)+up*sin(q)) for q in np.linspace(-.48,1.2,19)]
    parts.wire(cuff,.00134,'stripe',6)
    # The vulcanised joint buckles locally beneath the tightening cord.
    seam=[]
    for s in np.linspace(-.163,.045,48):
        angle=-.45+.72*np.exp(-((s+.046)/.023)**2)+.092*sin(51*s)
        seam.append(centre+float(s)*axis-(cos(angle)*Y+sin(angle)*up)*float(.014+.018*s))
    parts.wire(seam,.00206,'lip')
    parts.wire([q+.0013*up-.00074*Y for q in seam[19:31]],.00115,'stripe')
    # A thumb-sized patch of abrasion turns around the radius.
    for j in range(3):
        points=[]
        for th in np.linspace(.14,.78+.09*j,13):
            s=-.128+.008*j+.011*th+.0013*cos(9.*th+j)
            points.append(centre+float(s)*axis+(.01173+.00014*j)*(-cos(th)*Y+sin(th)*up))
        parts.wire(points,.0012 if j==0 else .00095,'lip',6)
    # A rubbed lip and two irregular marks where the thumb pulls it off.
    for k in range(2):
        pts=[]
        for q in range(10):
            ang=.84-.065*q+.087*k
            pts.append(centre+axis*(-.108+.007*k+.00072*q)-
                       (cos(ang)*Y+sin(ang)*up)*.01188)
        parts.wire(pts,.00047 if not k else .0003,'cord',5)
    binding(parts,centre-.020*axis,axis,.0147,0)
    return centre-.012*up-.004*Y


def binding(parts, p, axis, radius, i):
    u=axis.orthogonal().normalized()
    v=axis.cross(u)
    pts=[]
    for a in np.linspace(0.,tau*(2.8+.23*i),81):
        pts.append(p+axis*(.00057*a+.00054*cos(a+i))+
                   radius*(u*cos(a)+v*sin(a)))
    parts.wire(pts,.00191,'cord')
    if i==0:
        # A small swage nips the loose end against the first turn.
        out=-Y
        end=p+.008*axis+(radius+.00165)*out
        parts.wire([end+.003*axis,end,end-.008*axis-.002*v,
                    end-.015*axis-.003*v],.00176,'lip')
        parts.turned(end-.003*axis,axis,[(-.006,.0026),(-.005,.0037),
             (-.002,.0038),(-.001,.0034),(.002,.00365),(.0028,.0026)],
             'alloy',16,out,.92)
    else:
        parts.wire([pts[-1],pts[-1]-.006*axis+.003*v,pts[-1]-.012*axis+.002*u],.00156,'lip')


def fasteners(parts, p, n, i):
    # Countersunk slotted heads. The sockets are small against the white paint.
    v=n.cross(X).normalized()
    u=v.cross(n)
    for j in range(SCREWS_PER_PLATE):
        a=j*tau/SCREWS_PER_PLATE+.18
        centre=p+n*.0071+.033*(u*cos(a)+v*(.78*sin(a)))
        parts.turned(centre,n,[(-.0015,.0053),(.00045,.00498)],'gasket',14)
        parts.turned(centre,n,[(0.,.00476),(.00084,.00444),(.00106,.0038)],
                     'steel' if (i,j)==(3,1) else 'alloy',16)
        rot=1.953*j-1.31*i
        w=.0033*(u*cos(rot)+v*sin(rot))
        parts.wire([centre-w+n*.00098,centre+w+n*.00098],.00055,'dark',6)


def pickup_cap(parts,i,at,axis):
    """Three press-on rubber dust caps. The forward replacement still has
    its long solid tip. A low cuff has rolled up on the oldest one."""
    tip=(-.112,-.094,-.106)[i-1]
    neck=(.016,.018,.0163)[i-1]
    pinch=(.16,.34,.11)[i-1]
    u=(Y-axis.dot(Y)*axis).normalized()
    v=axis.cross(u)
    profile=[(tip,.005),(tip+.003,.010),(tip+.009,neck*.94),
             (tip+.016,neck),(tip+.021,neck-.0007),(-.065,neck),
             (-.049,.0169),(-.042,.0164),(-.035,.016),(-.030,.0168),
             (-.026,.0175),(-.024,.0195),(-.021,.0205),(-.017,.0197),
             (-.015,.017),(-.015,.012)]
    # Flat spots at the blind end and a compressed waist under the cord.
    # The last few mm of the rolled cuff sit a little off square.
    def ring(s,r):
        free=max(0.,(-.060-s)/(-.060-tip))
        lip=max(0.,(s+.029)/.014)
        row=[]
        for a in np.linspace(0.,tau,32,endpoint=False):
            theta=a+.42*i
            squash=pinch*free*cos(2*theta)
            radius=r*(1.+squash+.036*sin(3*theta+38*s)+.014*sin(6*a+80*s))
            off=(.002,.004,.006)[i-1]*lip*cos(a+.62*i)
            row.append(at+(s+off)*axis+radius*(u*cos(a)+v*sin(a))-
                       (.007 if i==3 else .002)*free*free*v)
        return row
    rows=[ring(s,r) for s,r in profile]
    parts.strip(rows,('red','choke','hide')[i-1],caps=True)
    if i==3:
        parts.wire(rows[-4],.0024,'lip',7,True)
        # Sun and handling have lifted the colour off one rolled lip.
        parts.wire([rows[-4][i]-.0009*Y for i in range(12,23)],.00189,'stripe')
        parts.wire([rows[2+k][13+k//2] for k in range(6)],.00233,'cord')
    elif i==1:
        # Small moulded grip ribs, projecting very slightly above the body.
        for s in (-.078,-.070):
            parts.wire(ring(s,neck),.00177,'lip' if s<-.074 else 'red',7,True)
    else:
        # A tuck caught in the binding leaves a lighter fold and two
        # short sun-faded ridges where the fitter pulls with a thumb.
        for idx in (12,15):
            parts.wire([row[idx] for row in rows[2:8]],.00180,'lip')


def pickup(parts,i):
    # Normal of the local elliptical section. Accommodate the nose hinge.
    x,t=SKIN_AT[i]
    ds=base.skin(x+.002,t)-base.skin(x-.002,t)
    dt=base.skin(x,t+.003)-base.skin(x,t-.003)
    n=ds.cross(dt).normalized()
    a=parts.origin
    # A gasket just below the rotating socket, then a short alloy pedestal.
    parts.turned(a,n,[(-.009,.043),(-.003,.045),(.0005,.044)],'gasket',28,X,.78)
    # Kept to one bolt circle, with the middle boss well dulled by use.
    boss=('alloy','oxidised','steel')[i-1]
    parts.turned(a,n,[(-.001,.041),(.0025,.042),(.006,.039),(.008,.029),
                      (.012,.021),(.019,.018)],boss,32,X,.78)
    parts.turned(a,n,[(.011,.020),(.013,.022),(.015,.021),(.015,.017)],
                 'steel' if i!=3 else 'oxidised',28,X,.85)
    if i!=1:
        # Uneven black bead of gasket and a thin clean sector where
        # the washer shifted. Keep the rubber against the actual skin.
        u=(X-n*X.dot(n)).normalized()
        v=n.cross(u)
        points=[a+.0005*n+.0430*(cos(t)*u+.78*sin(t)*v)
                for t in np.linspace(1.2*i,1.2*i+3.,24)]
        parts.wire(points,.00216,'gasket')
        parts.wire([p-.0021*u+.0014*n for p in points[6:11]],.0015,'alloy')
    fasteners(parts,a,n,i)
    shaft=(n-X*(.11,.18,.05)[i-1]-(.79,.51,.37)[i-1]*Z).normalized()
    ext=PICKUP_LENGTH[i-1]
    parts.turned(a,shaft,[(.007,.016),(.017,.018),(.026,.016),(.031,.012),
                         (ext-.017,.009),(ext-.010,.012),(ext,.014)],'steel',20,X,.89)
    parts.turned(a,shaft,[(.026,.0155),(.029,.0158),(.032,.014),
                          (.0325,.012)],'alloy',20,X,.94)
    at=a+shaft*ext
    axis=(X+n*.08).normalized()
    parts.turned(at,axis,[(-.052,.011),(-.017,.012),(-.009,.015),(.009,.014),
                         (.020,.010),(.022,.006)],'alloy',22)
    pickup_cap(parts,i,at,axis)
    if i==3:
        # Dry cracking on the old cover, with a sun-bleached rim.
        v=axis.cross(Y).normalized()
        for x in (-.053,-.05,-.049):
            parts.wire([at+axis*(x+.001*sin(q*2.+.3))-
                        (.0159+.00057*sin(q*1.87))*(cos(.17*q)*Y+sin(.17*q)*v)
                        for q in range(7)],.00048,'cord',5)
    if i in BINDINGS:
        binding(parts,at-.042*axis,axis,.017,i)
    return at-.068*axis-.014*Z


def eyelet(parts,p,v,b,d):
    # Scuffed rolled lip; the hole and both lips are real, including on the far face.
    parts.turned(p,b,[(-.0044,.0063),(-.0045,.0101),(-.003,.0112),(.003,.0115),
                 (.0045,.0107),(.0047,.0068),(.0038,.0053),(-.0036,.0053)],'brass',28,
                 d,hollow=True)
    for j in range(3):
        parts.wire([p+b*.00451+(.0071+.00116*j)*(d*cos(a)+v*sin(a))
                   for a in np.linspace(j*.53-.87,j*.53-.23+.11*j,6)],.00052,'scuff',6)


def swivel(parts,attach,i,d,v,b):
    # Rubber lug with a short steel snap through it and a split ring.
    hole=attach+d*.014
    parts.turned(hole,b,[(-.003,.009),(-.003,.013),(.003,.013),(.003,.006),
                         (-.003,.006)],'hide',24,d,1.,True)
    parts.turned(attach,d,[(-.009,.011),(.004,.012),(.009,.010)],'hide',16,v,.26)
    if i in EYES:
        eyelet(parts,hole,v,b,d)
    ring=hole+.038*d
    # Two linked loops in perpendicular planes.
    parts.wire([hole+.012*d+.01352*cos(t)*d+.0085*sin(t)*b
               for t in np.linspace(1.36,7.67,34)],.00234,'hook',8)
    wire=(.003,.00272,.00284,.00265)[i]
    parts.loop(ring,d*RING_R,v*RING_R,wire,'hook',36)
    # Offset return on a split ring. The lighter ground flats stop
    # before the tab, leaving just one wire through the cloth.
    sweep=(1.54,.63,1.,1.32)[i]
    arc=np.linspace(2.95-sweep,4.32+.16*i,26)
    pts=[ring+RING_R*(cos(t)*d+sin(t)*v)+wire*(1.65+.32*cos(t))*b for t in arc]
    parts.wire([pts[0]-.0032*b]+pts,.00224,'steel' if i!=1 else 'oxidised')
    parts.wire([p+.00128*b for p in pts[-9:-2]],.00104,'alloy')
    if i==0:
        # Dark anti-chafe sleeve around the exposed split and return.
        # Leave the eye clear, and bare wire either side of the loop.
        # The short section at the split still has its old reddish varnish.
        for left,right,offset,radius,mtl in ((.71,2.07,.0002,.00483,'stain'),
                                  (1.72,2.08,.0006,.00511,'cord'),
                                  (3.94,5.46,.0017,.00492,'choke')):
            arc=np.linspace(left,right,19)
            pts=[ring+RING_R*(cos(t)*d+sin(t)*v)+offset*b for t in arc]
            parts.wire(pts,radius,mtl,9)
    # The swage and the upper loop are a single link in silhouette.
    far=hole+.012*d-.0085*b
    parts.turned(far,d,[(-.006,.0023),(-.0045,.0034),(.006,.0035),(.007,.0022)],
                 'hook',12,b)
    if i in (0,1):
        centre=hole+.012*d+.0085*b
        parts.turned(centre,d,[(-.008,.0026),(-.007,.0049),(.007,.0045),(.008,.0031)],
                     'brass' if i==0 else 'alloy',16)
        # Dirt stops at the two squeezed ridges on the crimp.
        parts.turned(centre,d,[(-.005,.00468),(-.004,.0053),(.002,.0054),(.004,.00435)],
                     'stain',16)
        parts.wire([centre+.0046*b+(.005-.0004*idx)*d+idx*v*.002 for idx in (-1,0,1)],
                   .00138,'stain')
    else:
        parts.turned(hole+.012*d+.0085*b,d,[(-.007,.00395),(.0055,.0041)],'brass' if i==2 else 'hook',14)
    return ring


def sewn_loop(parts,p,i,d,v,b):
    # Folded flat web through the aft side of the ring. A tuck under the seam.
    # The more exposed pickup is carried on a longer, narrow double fold.
    extra=WEB_DROP[i]-.041
    rows=[]
    edging=[]
    for r,h,w in ((.059,-.002,.012),(.041,-.0022,.010),(.026,-.0025,.008),
           (.017,-.0032,.007),(.014,-.00265,.006),(.01332,0.,.006),
           (.014,.00265,.006),(.017,.0032,.007),(.031,.0027,.008),
           (.044,.0021,.011),(.059,.002,.012)):
        r+=extra*max(0.,min(1.,(r-.018)/.025))
        if i==1:
            h*=1.+.36*max(0.,min(1.,(r-.018)/.045))
            w*=1.21
        if i==2:
            h*=1.+.30*max(0.,min(1.,(r-.018)/.045))
        if i==0:
            w*=1.35
            h*=1.12
            edging.append((p+r*d+h*b,w))
        rows.append([p+r*d+(h+a)*b+w*k*v for a,k in
                    ((-.00086,-.88),(-.00044,-1.),(.0004,-1.),(.00086,-.92),
                     (.00086,.94),(.00049,1.),(-.00051,1.),(-.00086,.90))])
    if i==1:
        # Subdivide only the long runs between the two bar tacks so
        # the arm of the folded tab can flex under the free end.
        sections=[rows[0]]
        for start,end in zip(rows,rows[1:]):
            steps=1+int((start[0]-end[0]).length/.012)
            for k in range(1,steps+1):
                sections.append([a.lerp(b,k/steps) for a,b in zip(start,end)])
        rows=sections
    parts.strip(rows,('web','new_web','cord','choke')[i],caps=True)
    if i==1:
        # The newer lanyard was bar-tacked twice, leaving the lower
        # stitching proud where it has pulled away on the port face.
        for hgt in (.040,.117):
            for j in range(3):
                p0=p+(hgt+.00275*j)*d
                parts.loop(p0,v*(.009+.002*(hgt>.09)),b*.00475,.0016,
                           'cord' if hgt<.09 else ('lip','stripe','lip')[j],18)
        parts.wire([p+.126*d+.010*v+.0039*b,p+.129*d+.016*v+.008*b,
                    p+.137*d+.017*v+.009*b,p+.139*d+.012*v+.0035*b],
                    .00106,'stitch',6)
    if i==2:
        for j in range(3):
            parts.loop(p+(.061+.0027*j)*d,v*.0103,b*.0045,.0015,'choke',18)
    if i==0:
        # The folded web lies between two dark bound edges of the tape.
        for side in (-1,1):
            parts.wire([at+side*(w-.0016)*v for at,w in edging],.00243,'cord')
        # Compression at the hook has blackened the lip of the folded
        # canvas. Exposed linen between that lip and the old whipping.
        for j in range(2):
            parts.loop(p+(.022+.003*j)*d,v*(.0095+.00031*j),b*.00421,.00184,
                       'stain' if j==0 else 'cord',20)
        for j in range(WEB_CINCH_TURNS):
            cinch=p+(.050+.0031*j)*d
            parts.loop(cinch,v*(.014+.0003*j),b*.00374,.00161,'cord',20)
    for side in (-1,1):
        for j in range(5):
            at=p+(.033+extra+j*.005)*d+v*(.0065+j*.0007)*side+b*(.0035 if i==2 else .00286)
            lift=.0028 if i==1 and side==1 and j in (1,2) else .00058
            parts.wire([at-.00067*b,at+.0015*d+lift*b,at+.0029*d+lift*b,
                        at+.00375*d-.00069*b],.00042,'buff' if i==0 else 'stitch',6)
    return p+(.041+extra)*d


def frame_axes(a,y,r):
    d=Vector((cos(a)*cos(y),cos(a)*sin(y),-sin(a)))
    v=Vector((sin(a)*cos(y),sin(a)*sin(y),cos(a)))
    v=cos(r)*v+sin(r)*d.cross(v)
    return d,v,d.cross(v)


def web_angles(i,f):
    """The sewn tab follows tension about the last wire. No movement of metal."""
    a,y,r=THROAT[i]
    t=f-base.FPS*(base.RIBBONS[i].x-base.RIBBONS[0].x)/base.WIND_SPEED
    p=(.36,2.42,3.84,6.1)[i]
    tug=.102*pulse(t,26.,3.05)+.065*pulse(t,58.7,4.1)+.060*pulse(t,104.,3.58)
    tug+=.059*pulse(t,157.,3.18)
    if i==1:
        # The long replacement web can swing farther on its eye. The
        # heavier reinforcement reacts first, then the free edges follow.
        a+=.115*np.sin(.263*t+.9)+.061*np.sin(.47*t+1.77)-.078
        a-=.15*pulse(t,3.1,3.77)+.18*pulse(t,30.,3.62)+.13*pulse(t,60.,3.73)
        r+=.29*np.sin(.218*t+.85)
    return (a+.050*np.sin(.336*t+p)+.019*np.sin(.722*t+p*.53)-tug,
            y+.068*np.cos(.219*t+p)+.023*np.cos(.54*t-p),
            r+.082*np.sin(.342*t+p)+.052*np.sin(.613*t+.75*p))


def web_arc(f,s):
    """Circular bend in the doubled web, measured from the hinge.
    Return the centre line and exit angles for the sewn-on strip too."""
    a,y,r=web_angles(1,f)
    # Preserve the flat section in contact with the swivel.
    b=np.maximum(0.,s-.013)
    q=b/(WEB_DROP[1]-RING_R-.013)
    turn=q*(-.175+.139*np.sin(.33*f+1.42)+.126*np.sin(.49*f-1.1)
            -.206*pulse(f,29.,4.75)-.158*pulse(f,70.8,3.4))
    roll=r+q*.46*np.sin(.37*f-1.16)
    d,v,_=orthonormal(a,y,np.zeros_like(a))
    # The integral of the tangent over the arc keeps its length fixed.
    length=s-b+b*np.sinc(turn/np.pi)
    lift=-b*np.sin(turn*.5)*np.sinc(turn/tau)
    return length[...,None]*d+lift[...,None]*v,(a+turn,np.broadcast_to(y,turn.shape),roll)


def flex_web(web):
    f=np.arange(FIRST_POSE,LAST_POSE+1,dtype=float)[:,None]
    verts=np.asarray([v.co[:] for v in web.data.vertices])
    dist,w,h=(np.asarray(frame_axes(*THROAT[1]))@verts.T)[:,None,:]
    pos,angles=web_arc(f,dist)
    _,v,b=orthonormal(*angles)
    store_motion(web,pos+w[...,None]*v+h[...,None]*b)


def hinge(web,i):
    fixed=Matrix(frame_axes(*THROAT[i]))
    web.rotation_mode='QUATERNION'
    for f in range(FIRST_POSE,LAST_POSE+1):
        moving=Matrix(frame_axes(*web_angles(i,f)))
        web.rotation_quaternion=(moving.transposed()@fixed).to_quaternion()
        web.keyframe_insert(data_path='rotation_quaternion',frame=f)
    web.animation_data.action.name=web.name+' Pull'


def fixture(coll,root,mats,i):
    parts=Fitting(base.RIBBONS[i])
    attach=pitot_boot(parts) if i==0 else pickup(parts,i)
    d,v,b=frame_axes(*THROAT[i])
    ring=swivel(parts,attach,i,d,v,b)
    parts.finish(coll,root,mats,COVER_NAMES[i]+' Fittings')
    tab=Fitting(ring+RING_R*d)
    tail=sewn_loop(tab,ring,i,d,v,b)
    web=tab.finish(coll,root,mats,COVER_NAMES[i]+' Web')
    if i==1:
        flex_web(web)
    else:
        hinge(web,i)
    return tail


def pulse(x,c,w):
    return np.exp(-((x-c)/w)**2)


def ease(x):
    a=np.clip(x,0.,1.)
    return a*a*(3.-2.*a)


def take_up(value,lo,hi,w):
    """As slack runs out, approach the limits smoothly. Hard stops in
    vertical displacement caused a visible jerk in the free end."""
    return lo+w*(np.logaddexp(0.,(value-lo)/w)-np.logaddexp(0.,(value-hi)/w))


def wind(j,f,u):
    """Tangent angles, sampled in material coordinates.

    Pitch integrates to a set drop against gravity. Changes in tension travel
    down the spine faster than rolling folds. Short tugs arrive later inboard.
    """
    i=STATION[j]
    length=base.TAG_L[i]
    if i==1:
        _,(a0,y0,r0)=web_arc(f,WEB_DROP[1]-RING_R)
    else:
        a0,y0,r0=web_angles(i,f)
    if j==0:
        # A spent gust is still in the tip when we join. It rolls off the
        # edge slowly, then the fresh ripple catches up with the swivel.
        f=f-.58*(f-1.)*pulse(f,1.,5.8)
    stream=np.arctan2(base.WIND[1],base.WIND[0])
    dt=base.FPS/base.WIND_SPEED
    delay=(base.RIBBONS[i].x-base.RIBBONS[0].x)*dt
    dist=u*length
    free=ease((dist-.016)/.164)
    tip=ease((u-.59)/.44)
    # The blade of the gust lifts the loose end as the root checks it.
    time=f-delay
    adv=time-dist*(1.85*dt)
    t=adv+.50*np.sin(.104*time+1.97*j)+.27*np.sin(.293*time-1.28*j)
    phase=(.57,2.97,.2,2.45,4.)[j]
    low=np.sin(.292*t+phase)
    flutter=np.sin(.833*t-2.57*u+phase+.5*low)
    flutter2=np.sin(1.387*t-5.97*u+2.*phase-.48*low)
    check=pulse(time,25.,3.35)
    snap=pulse(time,29.65,2.47)
    second=pulse(time,60.35,3.28)
    pull=.50*snap+.29*second+.19*pulse(time,105.,3.)+.24*pulse(time,159.,3.41)
    bend=.24*(.23+.77*u)*low + (.08+.23*u)*flutter+(.041+.10*u)*flutter2
    bend+=.15*(.55+tip)*np.sin(.38*t+2.*phase-3.54*u)
    bend+=.12*tip*np.cos(1.56*t-9.27*u+.4*j)
    lift=.22*np.sin(.166*time+phase)+.13*np.cos(.354*time+1.3*j)
    yaw=stream-.032+.13*np.sin(.18*t+phase)+.155*u*np.sin(.506*t-1.31*u+2.21*j)
    yaw+=.078*flutter2
    twist=.44*low+.64*np.sin(.475*t-1.9*u+.8*phase)+.32*flutter2*u
    if j==0:
        # Bar 1 beat 3. The drop is measured from the boot to the free end,
        # including the hardware, so the taut line still shows clear blue.
        drop=.469+.062*np.sin(.244*f-.70)+.038*np.sin(.465*f+.21)
        drop+=.16*pulse(time,24.57,3.92)-.224*snap-.136*second-.134*pulse(time,71.,3.17)
        drop+=.092*pulse(time,98.,3.75)-.18*pulse(time,105.,3.14)
        drop-=.163*pulse(time,159.,3.34)
        target=(take_up(drop,.286,.615,.021)-.090)/length
        # An S crease passes from root to tip as the line goes tight.
        # Already under load on the opening handle. A small crest lifts
        # the cut corner before the longer pull leading into beat three.
        bend+=.75*pulse(adv,-1.43,.88)-1.05*pulse(adv,-2.72,.85)-.29*pulse(adv,-.3,.73)
        bend+=.53*pulse(adv,25.43,1.41)-.40*pulse(adv,27.35,1.65)
        bend+=.46*pulse(adv,66.8,1.44)-.32*pulse(adv,68.6,1.35)
        # In front of the growing forebody this tape is in clear air.
        yaw+=.047-.15*check+.18*snap
        roll=-.26+.68*twist+.46*u*np.sin(.29*t+2.3)+.42*u
        drift=ease((f-50.)/24.)*(.49*np.sin(.094*f-.74)+.41*np.sin(.055*f+.7))
        roll+=1.93*ease((u-.2)/.8)*(.36+.64*np.sin(.152*f-1.2+drift))
        roll-=1.0*pulse(adv,24.,3.01)*u
        roll-=.69*pulse(adv,-1.39,.89)*np.sin(2.85*u)
        roll+=.64*pulse(adv,27.7,.97)*np.sin(2.5*u)
        roll-=.87*ease((u-.57)/.48)*pulse(adv,25.56,2.55)
        roll+=.89*ease((u-.64)/.34)*pulse(adv,15.85,2.14)
        # Wind up, turn the worn face toward port and release the twist a
        # little ahead of the downward check. The heel turns before the tip.
        roll+=tip*(.44*pulse(adv,12.14,1.89)-.58*pulse(adv,6.5,3.36))
        roll-=2.10*ease((u-.3)/.59)*pulse(adv,19.46,2.32)
        bend+=.26*pulse(adv,19.4,1.05)-.34*pulse(adv,20.85,1.1)
        # The tip completes the turn in the second gust. Let it drop back
        # with its faded face out.
        roll+=.84*ease((u-.54)/.39)*pulse(adv,57.15,4.6)
        # Let a stalled twist unwind out to the tip between pulls.
        roll-=.79*ease((u-.38)/.41)*pulse(adv,46.1,4.27)
        roll*=1.-.50*ease((u-.34)/.45)*pulse(adv,66.7,3.18)
        roll*=1.-.26*pulse(adv,77.,4.4)
        roll-=.57*ease((u-.32)/.59)*pulse(adv,97.6,4.6)
        roll+=.34*ease((u-.15)/.68)*pulse(adv,118.,6.)
        bend+=.28*tip*np.cos(.808*t-5.73*u+.61)
        # The loaded selvage checks the wave just before the corner turns
        # over. Let the tip follow the fold after it has lost some speed.
        resist=pulse(adv,14.36,2.22)
        bend*=1.-.69*resist
        roll-=.59*ease((u-.51)/.31)*resist
        roll-=.45*pulse(u,.569,.17)*pulse(adv,15.97,1.8)
        roll+=.47*tip*pulse(adv,16.11,1.28)
        # In the opening curl one edge goes taut before the outer corner
        # arrives. A smaller bias wave follows it off the turned end. Let
        # the front face stay in the opening and peel over before the tug.
        heel=pulse(adv,-1.13,2.23)
        yaw+=.16*heel-.09*tip*pulse(adv,-2.05,1.39)
        bend+=.24*pulse(adv,-1.13,.51)-.19*pulse(adv,-1.61,.48)
        bend+=.22*tip*pulse(adv,-2.79,.71)*np.cos(19*u+.65*t)
        roll-=.78*pulse(u,.63,.164)*heel
        roll+=.32*pulse(u,.80,.13)*heel
        # The last third of the flag flies faster than the broad face.
        # A rolling fold crosses the worn spot just as the edge opens.
        gust=pulse(adv,26.76,1.81)
        bend+=gust*(.33*np.sin(11.62*u-.78*t)-.18*np.cos(16.74*u-.87*t))
        roll+=.61*gust*pulse(u,.51,.215)
        # Off beats the crease can work its way back down in a slacker wave.
        backwash=pulse(adv,46.03,3.27)
        roll+=.69*pulse(u,.72,.195)*backwash
        bend+=.51*backwash*np.sin(9.44*u-.48*t)
        bend+=.17*u*np.sin(1.27*t-9.46*u+.38*low)*(.42+.58*low**2)
        # Dissipate the short waves as they run out of loose material.
        bend*=1.-.36*tip*pulse(f,4.6,1.86)
        # The wave running into the downward check meets some resistance
        # early, then the final centimetres whip straight in the release.
        yaw+=.067*pulse(time,23.1,2.34)*u
        bend*=1.-.19*pulse(time,23.1,1.9)
        # This tape was stored folded. When tension falls away it
        # wants to buckle along the old crease and the short bias seam.
        slack=.91-.46*pull+.27*np.sin(.51*adv+.8)
        bend+=slack*(.28*pulse(u,.367,.037)-.18*pulse(u,.439,.056))
        roll+=slack*(.41*pulse(u,.374,.079)-.27*pulse(u,.51,.094))
        # One heavy hem catches the gust. The little roll travels off
        # the far edge, trailing the long bend in the cotton.
        edge_flick=.92-.92*pulse(adv,21.2,1.88)-.42*pulse(adv,67.,2.5)
        roll*=1.-.68*pulse(adv,45.3,2.6)*ease((u-.76)/.21)
        roll+=.52*edge_flick*ease((u-.36)/.47)*np.sin(12.4*u-.68*t+.48*low)
        bend+=.18*edge_flick*ease((u-.4)/.44)*np.cos(15.5*u-.86*t+.57*low)

    elif j==1:
        target=.631+.69*lift-.41*pull-.094*pulse(f,1.,5.35)
        # The swivel on this tie is partly bound. A turn works its way out.
        roll=-.33+u*(3.29+1.18*np.sin(.135*t+1.99))+.90*twist
        roll+=.43*u*pulse(time,66.,4.2)
        # Under a sustained pull the turn runs out of the cut end. A
        # shorter gust only loosens it. Keep the flutter inside each pull.
        unload=.92*ease((adv-13.)/6.1)*(1.-ease((adv-32.2)/7.25))
        unload+=.79*pulse(adv,3.15,3.3)+.84*pulse(adv,49.6,5.7)
        unload+=.96*pulse(adv,63.3,5.8)
        roll+=unload*(-.27+.43*twist+.19*flutter-roll)
        # Concentrate the twist in the throat of the fold. The two flat
        # lobes pull open as air gets between the lifted selvages.
        roll-=.19*np.sin(2.*roll)*ease((u-.2)/.34)
        yaw-=.09
        # A partly wound turn stalls in the tougher replacement tape.
        # The short web flattens while the last finger-width still rolls.
        catch=pulse(adv,37.34,3.05)
        roll+=.50*catch*np.sin(6.64*u+.22)*ease((u-.13)/.5)
        bend+=.35*catch*np.cos(9.57*u-.33)
        target+=.135*pulse(time,39.6,3.83)
        bend+=.43*u*pulse(adv,50.6,3.8)*np.cos(10.64*u-.32*t)
        yaw+=.071*pulse(adv,50.1,3.04)-.075*pulse(adv,36.8,5.75)
        # A short pull at the opening turns the cut edge behind the
        # middle of the strip. It unwinds as the upper web takes load.
        roll+=.83*pulse(f,1.2,4.7)*ease((u-.6)/.38)
        target-=.072*pulse(f,62.1,3.88)
        # The web has lifted by the time the loose end catches up.
        target+=.098*pulse(f,13.95,4.23)+.069*pulse(f,71.,4.58)
        target+=.151*pulse(f,26.6,2.94)-.058*pulse(f,31.25,2.83)
        target+=.102*pulse(f,39.4,2.78)-.097*pulse(f,43.14,3.07)
        roll*=1.-.73*pulse(f,28.52,4.12)*ease((u-.54)/.34)
        roll-=.68*pulse(f,42.52,4.9)*u
        # Resist the roll at the two seams of the thicker replacement.
        # It opens again as tension comes off the hem.
        bend+=.19*np.sin(8.03*u-.51*t)*pulse(u,.38,.28)
        roll*=1.-.22*pulse(u,.43,.23)*pulse(f,28.6,2.8)
    elif j in (2,3):
        # The pair diverge laterally as they leave the same flat web.
        cut=pulse(time,28.6 if j==3 else 30.2,3.24)+.94*pulse(f,70.4,3.01)+.86*pulse(f,112.,3.85)
        cut+=.83*pulse(f,162.3,4.26)+.66*pulse(f,198.,4.11)
        lean=(-1 if j==2 else 1)
        gap=.068+.068*np.sin(.31*time+1.6)+.228*cut+.067*pulse(f,98.5,3.85)
        # A change in which ply catches the wake. On the return the
        # near one drops through, passing in front of the inner edge.
        gap-=.135*pulse(f,22.85,3.5)+.129*pulse(f,60.55,3.61)
        gap-=.061*pulse(f,71.25,3.1)+.147*pulse(f,79.,3.55)
        # A residual pocket between the two plies widens on the first
        # gust and drains slowly after the blades cross. Gravity takes
        # the heavier, far ply a moment to pull through.
        gap+=.063*pulse(f,1.7,4.82)+.042*pulse(f,48.34,4.62)+.041*pulse(f,62.2,3.82)
        target=.524+.074*np.sin(.224*time+.2)+.048*np.sin(.36*time+2.5)-.127*pull+lean*gap
        roll=.095+.65*twist+lean*(.18+.51*u+.28*np.sin(.236*adv+2.1))
        if j==3:
            # Just before separation the lee ply goes broadside. A fold at
            # the cut corner finishes a fraction later.
            fan=.82*pulse(time,30.7,5.0)+.76*pulse(f,70.6,4.57)
            roll-=.23
            roll+=(.04+.33*flutter*u-roll)*fan
            roll*=1.-.73*pulse(adv,80.95,4.41)
            bend+=.23*fan*np.cos(7.8*u+low)
            roll+=1.28*ease((u-.13)/.51)*pulse(f,2.3,7.8)
            bend+=.36*pulse(f,1.27,5.84)*np.sin(9.76*u-.39*adv)
            bend-=.26*pulse(f,49.54,3.69)*np.sin(8.2*u-.25*adv)
            roll+=.89*pulse(u,.65,.20)*pulse(f,49.37,4.75)
        else:
            roll+=.38*u*pulse(time,2.,4.4)
            roll*=1.-.59*pulse(adv,55.3,4.19)
            # The forward ply gathers a little tension as the loose one
            # sinks. Leave its cut end free to bend round after the pull.
            taut=pulse(time,85.4,2.9)
            bend+=(.56*(u-.57)-.77*bend)*taut
            # The forward leaf catches the flow on its outer edge.
            roll-=.92*pulse(f,.85,7.26)*ease((u-.19)/.44)
            bend+=.26*pulse(f,48.6,5.9)*np.cos(7.04*u+.23*adv)
            roll+=.60*pulse(u,.52,.26)*pulse(f,49.37,4.75)
        # The two folds do not run out at the same time. Each hem
        # resists the twist over the last handspan and whips flat again.
        edge_lift=ease((u-(.64 if j==3 else .72))/.245)
        roll+=(.35*np.cos(1.11*t-.85*lean-6.09*u)-roll)*edge_lift*(.65 if j==3 else .55)
        bend+=.30*u*np.sin(11.49*u-.76*t+1.66*lean)*(.65+.35*np.cos(.32*t))
        bend+=.20*edge_lift*np.cos(4.3*u+.69*adv+lean)
        # Pulling the plies apart tightens the outer edges and
        # straightens their last few centimetres at different rates.
        stretch=.46*pulse(f,53.6,4.5)+(.55 if j==3 else .32)*pulse(f,71.,4.3)
        bend*=1.-stretch*ease((u-.48)/.43)
        bend-=.29*pulse(f,48.5,3.9)*edge_lift
        target+=.053*pulse(f,1.2,4.42)
        yaw=stream-.07+.075*np.sin(.21*adv+1.)+lean*(.18+.049*np.cos(.4*t))+.024*flutter2
    else:
        # The lee under the fixed shell lets the last tag sink before it kicks.
        stall=pulse(f,35.,10.34)+.89*pulse(f,71.,6.25)+.73*pulse(f,98.,6.55)
        kick=pulse(f,49.,2.9)+.72*pulse(f,79.,3.58)+.83*pulse(f,122.,4.)
        target=.726+.42*lift+.185*stall-.36*kick+.094*pulse(f,1.7,5.95)
        bend*=1.-.52*stall
        roll=.30+.84*twist+.56*u*np.sin(.172*t+1.14)
        roll-=.61*stall+.56*ease((u-.15)/.48)*pulse(f,56.,4.2)
        roll*=1.-.69*pulse(f,98.,4.83)
        bend-=.29*stall*tip
        bend+=.37*pulse(f,98.,6.)*np.sin(7.51*u+1.39)
        bend+=.25*stall*np.sin(7.54*u-.37*adv+1.9)
        # On the lee side the tape is still turning over when the
        # faster tails pull. The rising pocket runs out of the short
        # edge first, a little after the two longer tails scissor.
        idle=pulse(f,1.05,6.76)
        roll+=2.15*idle*ease((u-.13)/.32)
        bend*=1.-.36*idle
        bend+=.27*idle*np.sin(6.84*u+.7)
        roll+=1.58*pulse(f,49.44,3.08)*ease((u-.19)/.47)
        bend+=kick*(.53*np.cos(7.6*u+2.65)-.29*np.sin(10.84*u+1.76))
        target-=.051*kick
        target+=.224*pulse(f,63.15,4.76)
        bend+=.27*u*np.sin(1.094*adv-4.7*u)*(.41+.59*low**2)
    if j>=2:
        # These shorter pieces don't have room to make a complete turn.
        roll=1.25*np.tanh(roll/1.25)
    target=take_up(target,.145,.913,.034)
    pitch=np.arcsin(target)+(1.-pull)*bend-.12*(u-.5)
    pitch=a0+(pitch-a0)*free
    # Solve one broad change in slope, preserving each ripple and arclength.
    for _ in range(3):
        err=target-np.mean(np.sin(pitch),axis=1,keepdims=True)
        derivative=np.mean(np.cos(pitch)*free,axis=1,keepdims=True)
        pitch+=np.clip(err/np.maximum(.12,derivative),-.35,.35)*free
    yaw=y0+(yaw-y0)*free
    if i==2:
        # Peel away at the mouth before the two plies begin to turn. Pinned
        # webbing keeps their first centimetres together.
        yaw+=lean*.34*ease((dist-.012)/.037)*(1.-ease((dist-.100)/.06))
        normal=orthonormal(a0,y0,r0)[2]
        _,face,cross=orthonormal(pitch,yaw,np.zeros_like(yaw))
        lock=np.arctan2(-np.sum(face*normal,axis=2),np.sum(cross*normal,axis=2))
        roll=lock+(roll-lock)*ease((dist-.082)/.174)
    else:
        roll=r0+(roll-r0)*free
    return pitch,yaw,roll


def orthonormal(pitch,yaw,roll):
    a=np.cos(pitch)
    s=np.sin(pitch)
    c=np.cos(yaw)
    b=np.sin(yaw)
    d=np.stack((c*a,b*a,-s),axis=-1)
    v=np.stack((c*s,b*s,a),axis=-1)
    v=v*np.cos(roll)[...,None]+np.cross(d,v)*np.sin(roll)[...,None]
    return d,v,np.cross(d,v)


def spine(j,f,u):
    # Integrate unit tangents over equal lengths of the tape. The tie cannot
    # grow to reach a key pose and the hook is fixed through every change.
    k=STATION[j]
    dl=base.TAG_L[k]/(u.shape[1]-1)
    pitch,yaw,roll=wind(j,f,(u[:,1:]+u[:,:-1])*.5)
    d=orthonormal(pitch,yaw,roll)[0]
    centre=np.zeros((len(f),u.shape[1],3))
    centre[:,1:]=np.cumsum(d*dl,axis=1)
    def between(a):
        return np.concatenate((a[:,:1],(a[:,1:]+a[:,:-1])*.5,a[:,-1:]),axis=1)
    bank=between(roll)
    d,v,b=orthonormal(between(pitch),between(yaw),bank)
    # Sewn end follows the exit of the double fold around its wire hinge.
    rest=np.array(frame_axes(*THROAT[k])[0])
    if k==1:
        advance,_=web_arc(f,WEB_DROP[k]-RING_R)
        centre+=advance-(WEB_DROP[k]-RING_R)*rest
    else:
        centre+=(WEB_DROP[k]-RING_R)*(d[:,:1]-rest)
    if k==2:
        centre+=(.00153 if j==2 else -.00153)*b[:,:1]
    return centre,d,v,b,bank


# Fractional span and turned thickness of folded edges, beginning on the reverse.
SELVEDGE = ((-.80,-.0012),(-.96,-.0013),(-1.,-.00065),(-.994,.00036),
             (-.95,.00078),(-.815,.00055),(-.78,-.00025),(-.61,0.),(-.41,0.),
             (-.20,0.),(.0,0.),(.24,0.),(.48,0.),(.67,0.),(.772,-.00024),
             (.805,.00054),(.946,.00074),(.994,.00029),(1.,-.00064),
             (.955,-.00125),(.81,-.00114))


def cut_tape(j,f,u):
    """The crease across each shoulder follows material, not world space."""
    k=STATION[j]
    length=base.TAG_L[k]
    centre,d,v,b,bank=spine(j,f,u)
    g=u[...,None]
    span,turned=np.array(SELVEDGE).T
    half=WIDTH[j]*.5
    gather=.35+.65*ease((g*length-.012)/(.121 if j==0 else .085))
    taper=1.-(.092,.17,.107,.133,.13)[j]*g**1.58
    bias=(.009,-.007,.014,-.021,.005)[j]
    edge=ease((g-.690)/.310)
    # Unequal turn-under. The folded edge is broad near the crimp. By
    # the cut end the needle occasionally runs quite close to the edge.
    side=np.sign(span)
    inset=.039+.032*np.sin(13.4*g+2.8*j+1.7*side)+.017*np.sin(32.*g-1.33*side+j)
    span=span+side*inset*ease((g-.04)/.14)*pulse(abs(span),.795,.089)
    cut=edge*(span*bias-.0016*np.sin(16.4*span+j)-.0045*span**4)
    if j==3:
        cut-=edge*(.032+.0036*np.sin(9.6*span+.3))
    if j==2:
        cut-=edge*(.008*pulse(span,-.68,.16)+.005*pulse(span,.4,.23))
    if j==0:
        # One nick and a dog ear where the upper edge has been tugged.
        cut-=edge*(.016*pulse(span,.477,.22)+.004*ease((span-.72)/.24))
        cut+=edge*(.009*ease((span-.72)/.29)+.004*ease((-span-.42)/.56))
        cut-=edge*.006*pulse(span,-.41,.16)
    if j==4:
        cut-=edge*(.012*pulse(span,-.76,.13)+.0055*span)
    ripple=.0009*np.sin(17.4*g+2.71*j+span)+.00043*np.sin(92.*g+3.13*span+j)
    # Local contraction where the seam puckers. Short ripples in the
    # pulled edge, concentrated toward the tail that flogs in clear air.
    ripple+=.00126*ease((g-.17)/.67)*np.sin(48.*g-3.5*span+.71*j)
    w=gather*(span*half*taper+ripple*span)
    # A curled selvage, shallow flute in the web and creases running off at
    # an angle. Compressed cloth through the loop is almost flat.
    a=f[...,None]*.434-5.3*g+j*2.59
    relief=.00295*np.sin(6.7*span+6.44*g+1.53*j+.49*np.sin(a))*np.exp(-g*3.4)
    relief+=(.0028*np.cos(6.48*g+1.69*j)+.0016*np.sin(a))*span**2
    relief+=.0022*np.sin(8.1*span+9.*g+1.02*j+.64*np.sin(.8*a))*pulse(g,.34,.32)
    relief+=.0016*np.sin(25.*g-1.42*span-j+.74*np.cos(a))*span
    # A short ridge travels faster on the taut selvage than on the
    # slacker one. The three singles take it to their cut ends.
    relief+=.00264*ease((g-.32)/.51)*np.sin((24.+j)*g-1.13*f[...,None]+
                                           3.32*span+j)*span**2
    relief+=.0012*np.cos(42.*g+2.29*span+.887*f[...,None])*ease((g-.32)/.59)
    if j in SET_FOLDS:
        loc,skew=SET_FOLDS[j]
        t=g+span*skew-loc
        relief+=.0070*pulse(t,0.,.021)-.0038*pulse(t,.031,.021)
    relief+=.0032*edge*(span**2)*np.sin(3.7*span+.9*a)
    relief+=.0033*edge*span*np.cos(8.47*g-4.1*span+.34*a)
    if j==0:
        # The edge sewn under tension is short. At each bias fold
        # it draws the other way, carrying the hem and its stitching.
        relief+=.0055*pulse(g-.054*span,.415,.033)*np.sin(4.54*span+.31)
        relief-=.006*pulse(g+.029*span,.869,.038)*np.sin(3.97*span+.5*a)
        # A local draw-in around the repair at the end of the binding.
        relief+=.0028*pulse(g+.008*span,.113,.018)*np.cos(5.64*span+1.6)
        # Bias fold and a soft, uneven cup just behind the reinforcement.
        relief+=.0066*pulse(g-.037*span,.17,.055)*np.cos(4.93*span)
        relief+=.0055*pulse(g-.077*span,.53,.08)*np.sin(3.65*span+.26*a)
        # Diagonal pucker when the tip folds over.
        relief+=.0068*pulse(g+.11*span,.74,.041)*np.sin(.27*f[...,None]+.47*span)
        relief-=.0031*pulse(g+.10*span,.68,.036)*np.sin(.27*f[...,None]+.47*span)
    uv=np.stack((np.broadcast_to(g*length,w.shape),w),axis=-1)
    h=turned+ease((g*length-(.071 if k==2 else .011))/.061)*relief
    # The stout hems take the pull. As the web rolls over them the centre
    # sags into a channel. Bend the cross section at constant developed
    # width, keeping UVs in the flat pattern above.
    load=np.sin(bank[...,None])
    if j==0:
        arc=-1.44*load*ease((abs(load)-.30)/.59)*ease((g-.115)/.156)
    elif j==1:
        arc=-1.87*load*ease((abs(load)-.10)/.88)*ease((g-.115)/.156)
    else:
        arc=-.94*load*ease((abs(load)-.18)/.73)*ease((g-.24)/.23)
    turn=arc*span
    # sinc keeps the limit flat without dividing by zero at the turn.
    across=w*np.sinc(turn/np.pi)-h*np.sin(turn)
    h=w*np.sin(turn*.5)*np.sinc(turn/tau)+h*np.cos(turn)
    w=across
    grid=centre[:,:,None,:]+v[:,:,None,:]*w[...,None]+b[:,:,None,:]*h[...,None]
    # Cut on the developed sheet. Sliding samples along the moving weave
    # keeps the diagonal edge intact, even when the corner folds back.
    rows=u.shape[1]-1
    sample=(g+cut/length)*rows
    lo=np.clip(np.floor(sample[0]).astype(int),0,rows-1)
    frac=(sample-lo)[...,None]
    col=np.arange(grid.shape[2])
    def slide(field):
        return (1.-frac)*field[:,lo,col]+frac*field[:,lo+1,col]
    return slide(grid),slide(uv).reshape(-1,2),d,v,b


def wear(j,u):
    # Sun bleaching runs up the windward edge and at the peaks of old folds.
    span=np.array(SELVEDGE)[:,0]
    x=u.T
    end=ease((x-.78)/.21)
    bleach=.079+.043*np.cos(35*x+span*5.2)+.047*span**2
    bleach+=end*(.15+.07*np.cos(7.21*span+j*.88))
    bleach+=.21*pulse(x+.073*span,.786,.049)*pulse(span,.63,.5)
    # Abrasion on the high cords of the hems, in short runs with intact
    # dyed thread between them. Follow the cloth, including on the fold.
    scrub=pulse(abs(span),.872,.13)
    bleach+=scrub*(.32*pulse(x,.29+.15*span+.087*j,.108)+.21*pulse(x,.72-.09*span,.061))
    bleach+=.12*scrub*end*(.5+.50*np.cos(116.*x+span*5.))
    bleach-=.15*pulse(x,.075,.079)
    if j in SET_FOLDS:
        loc,skew=SET_FOLDS[j]
        ridge=x+span*skew+.0024*np.cos(span*7.3)
        bleach+=.72*pulse(ridge,loc,.019)*pulse(span,-.28,.82)
        bleach-=.11*pulse(ridge,loc+.031,.015)
    if j==0:
        # Abrasion on the windward ridge. Below it the sizing and
        # red dye survive in the valley, while the exposed yarn thins.
        bleach-=.13*pulse(x+.047*span,.424,.068)
        bleach-=.12*pulse(x-.025*span,.756,.054)*pulse(span,-.46,.7)
        bleach+=.35*pulse(x-.029*span,.562,.060)*pulse(span,-.36,.61)
        bleach+=.27*pulse(x-.025*span,.884,.047)*pulse(span,.38,.59)
        # Parallel scuff traces, offset from the diagonal fold and worn
        # along one long side where the cloth was doubled to stow it.
        bleach+=.39*pulse(x+.095*span,.696,.027)*pulse(span,.26,.68)
        # Salt has fretted the raised warp threads over a larger area on
        # one shoulder. The low strip beneath it is still deep Turkey red.
        bleach+=.34*pulse(x-.054*span,.19,.068)*pulse(span,.23,.47)
        bleach+=.41*pulse(x+.011*span,.117,.020)*pulse(span,-.26,.43)
        bleach-=.14*pulse(x+.024*span,.47,.14)*pulse(span,-.55,.49)
        bleach+=.19*pulse(x+.04*span,.63,.19)*pulse(span,.51,.29)
        bleach+=.28*pulse(x,.235,.145)*pulse(span,.65,.11)
        bleach+=.29*pulse(x,.546,.102)*pulse(span,-.80,.18)
        bleach+=.16*pulse(x,.948,.084)*pulse(span,-.57,.37)
        bleach-=.14*pulse(x,.90,.021)
    if j==1:
        # Newer orange-red web, missing the old dark edge in two places.
        bleach+=.14*pulse(x-.054*span,.49,.34)
    if j==2:
        # A crease on the outer ply has worn across one side. The
        # inside ply has kept its dye except at the cut corner.
        bleach+=.34*pulse(x+.053*span,.583,.034)*pulse(span,.1,.78)
        bleach+=.21*pulse(x-.073*span,.84,.083)*pulse(span,-.39,.56)
    if j==3:
        bleach+=.25*pulse(x-.05*span,.64,.26)*pulse(span,-.42,.56)
        bleach+=.37*pulse(x-.07*span,.89,.042)*pulse(span,.26,.74)
    thread=pulse(abs(span),.81,.018)*ease((x-.018)/.08)*(1.-ease((x-.959)/.027))
    # Slight changes of stitch tension along the twin hems.
    thread*=.78+.17*np.sin(42.5*x+span+j)+.04*np.sin(88.*x+span*3.4)
    return bleach.clip(0.,.90).reshape(-1),thread.reshape(-1)


def darn(grid):
    """A short run of buff linen over a split at the foot of the loop.
    Sample in the cloth grid, so both ends of each stitch stay buried."""
    a=np.linspace(0.,1.,10)
    theta=np.arange(5)[None,None,:,None]*(tau/5)
    for k in range(11):
        q=.4*k
        s=ROWS[0]*(.101+.0026*k-.007*a+.0016*np.sin(2.6*k))
        w=6.5+.25*np.cos(k*.83)+a*(2.6+1.39*sin(q)+.34*cos(4.3*q))
        i,j=s.astype(int),w.astype(int)
        u,v=(s-i)[None,:,None],(w-j)[None,:,None]
        A,B,C,D=grid[:,i,j],grid[:,i+1,j],grid[:,i,j+1],grid[:,i+1,j+1]
        p=(1.-u)*((1.-v)*A+v*C)+u*((1.-v)*B+v*D)
        def unit(x):
            return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-12)
        along=unit((1.-v)*(B-A)+v*(D-C))
        normal=unit(np.cross(along,(1.-u)*(C-A)+u*(D-B)))
        crown=(.00158+.00041*sin(q*3.))*np.sin(np.pi*a)**.46-.00065
        p+=normal*crown[None,:,None]
        turn=along[:,:,None,:]*np.cos(theta)+normal[:,:,None,:]*np.sin(theta)
        yield 3,p[:,:,None,:]+(.00087+.00012*cos(2.91*k))*turn


def loose_threads(j,grid,d,v,b,f):
    """Seven untwisting bundles. Free fibres lag the heavier edge of
    the web by different amounts, starting exactly on the cut."""
    rng=np.random.default_rng(SEED+7*j)
    if j==0:
        yield from darn(grid)
    for k in range(FRAYS[j]):
        col=((3,16,10),(6,),(),(16,10),(3,))[j][k]
        pt=grid[:,-1,col]
        lng=rng.uniform(.016,.033) if j==0 else rng.uniform(.016,.036)
        amp=rng.uniform(.004,.011)
        a=np.linspace(0.,1.,10)[None,:,None]
        travel=.9*f[...,None]-a*3.+k+j
        l,s,n=(x[:, -1:, :] for x in (d,v,b))
        t=np.arange(5)[None,None,:,None]*(tau/5)
        radial=n[:,:,None,:]*np.cos(t)+s[:,:,None,:]*np.sin(t)
        side=1 if col>10 else -1
        for i in range(4 if j==0 else 3):
            phase=travel+.39*i-.12*i*i+(.28*i if j==0 else 0.)
            shear=(.0046*side+.0037*i*np.cos(phase+.91*i))*a
            axis=lng*(1.-.137*i)*l
            wobble=(amp+.0011*i)*(n*np.sin(phase)+s*np.cos(phase*1.25))
            points=pt[:,None,:]+a*(axis+wobble+shear*s)
            radius=(.00112 if i==0 else .00064)*(1.-.72*a[:,:,None,:])
            yield (2 if i==2 else 4),points[:,:,None,:]+radius*radial


def store_motion(ob,xyz):
    """Absolute keys at every frame. One linear clock, cubic shutter samples."""
    samples=np.ascontiguousarray(xyz,dtype=np.float32)
    for j,pose in enumerate(samples):
        key=ob.shape_key_add(name=NS+'Frame%04d'%(FIRST_POSE+j),from_mix=False)
        if not j:
            keys=ob.data.shape_keys
            keys.name=ob.name+' Wind'
            keys.use_relative=False
        key.interpolation='KEY_CATMULL_ROM'
        key.data.foreach_set('co',pose.reshape(-1))
    for f,t in ((FIRST_POSE,0.),(LAST_POSE,key.frame)):
        keys.eval_time=t
        keys.keyframe_insert(data_path='eval_time',frame=f)
    action=keys.animation_data.action
    action.name=ob.name+' Gust'
    for fc in action.fcurves:
        for pt in fc.keyframe_points:
            pt.interpolation='LINEAR'


def streamer(coll,root,mats,origin,j):
    f=np.arange(FIRST_POSE,LAST_POSE+1,dtype=float)[:,None]
    u=np.linspace(0.,1.,ROWS[j]+1)[None,:]
    grid,uv,d,v,b=cut_tape(j,f,u)
    faces,ids=[],[]
    nx,nw=grid.shape[1:3]
    for s in range(nx-1):
        for q in range(nw-1):
            a=s*nw+q
            faces.append((a,a+nw,a+nw+1,a+1))
            ids.append(int(q<6 or q>=nw-7))
    verts=grid.reshape(len(f),-1,3)
    for slot,thread in loose_threads(j,grid,d,v,b,f):
        start=verts.shape[1]
        m,n=thread.shape[1:3]
        for t in range(m-1):
            lo=start+t*n
            for x in range(n):
                a,c=lo+x,lo+(x+1)%n
                faces.append((a,c,c+n,a+n))
                ids.append(slot)
        verts=np.concatenate((verts,thread.reshape(len(f),-1,3)),axis=1)
        uv=np.concatenate((uv,np.zeros((m*n,2))),axis=0)
    ob=mesh(coll,root,LABELS[j],origin,verts[0].tolist(),faces,
            (mats[j],mats['hems'],mats['stitch'],mats['buff'],mats['fray']),ids,uv)
    for name,values in zip((WEAR_CHANNEL,STITCH_CHANNEL),wear(j,u)):
        data=ob.data.attributes.new(name,'FLOAT','POINT').data
        data.foreach_set('value',np.pad(values.astype(np.float32),(0,len(ob.data.vertices)-len(values))))
    store_motion(ob,verts)


def build():
    coll,root=base.package('FLAGS')
    mats=finishes()
    anchors=[fixture(coll,root,mats,i) for i in range(len(base.RIBBONS))]
    for j,k in enumerate(STATION):
        streamer(coll,root,mats,anchors[k],j)
