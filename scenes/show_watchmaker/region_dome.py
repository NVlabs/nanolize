"""Two running tests, the watchmaker's oil and work in hand.
All workshop dimensions below are in mm. Coordinate systems:
the bell and work surface use Z up. In the escapements XY is the
face of the movement, with +Y at 12 o'clock and +Z out of the face.
"""
import random
from math import ceil,sin,cos,pi,tau,atan2,hypot,sqrt,radians
import bpy, base
from mathutils import Vector

SEED = 631728
PERIOD = (9.6, 8.64)  # frames / complete balance swing
IMPULSE = (1.17, 5.97)
AMPLITUDE = (radians(132), radians(126))
YAW = (17, 29)
LEAN = (12,11)
N_FEET, N_PILLARS, N_SPILL = 4, 4, 36
N_DUST, N_WIPES, N_BUBBLES = 168,(4,3),(3,2)
N_RIM_BOLTS = (12,8)
N_BRISTLES, N_SOCKETS, EMPTY_SOCKET = 97, 8, 2
# Placement lists double as counts. Positions in mm, angles in radians.
# Cups and oils use x, y, radius, height and (for oils) label angle.
# Each ticket has xyz, angle, width, height and corner lift.
# Spare rings use x, y, radius, stack height, angle. Keys use x, y, angle, height.
PARTS_CUPS = [(-409,85,22.7,10),(-410,84,26,13.85),(-373,32,19,11)]
OIL_VIALS = [(40,174,20,63,.099),(83,155,14,47,.604),(85,205,18,51,-.235)]
TICKETS = [((-66,46,.03),.27,75,47,0),((-74,47,.949),-.13,72,43,0),
                    ((-66,42,1.872),.18,72,46,2.98),((-165,115,.04),1.54,51,32,0),
                    ((-166,118,.965),1.31,49,30,2.47),((-209,213,.03),-.08,69,35,0),
                    ((-219,214,.952),.1,68,36,0),((-206,211,1.881),-.16,66,37,3.3),
                    ((-9,208,.02),.34,54,29,0)]
SPARE_RINGS = [(-124,23,13,.023,.5),(-90,49,16,2.798,-.33),(-65,44,17,4.85,.18),
                    (-40,44,12,2.821,.17),(-9,28,12.5,.03,-.51)]
WIND_KEYS = [(-174,48,-.7,.05),(34,25,1.51,.05),(95,35,-1.87,.08),(-396,19,-1.66,.05)]
CHAINS = [
        [(-263,12),(-214,16),(-202,39),(-214,31),(-226,24)],
        [(-206,13),(-174,18),(-150,32),(-148,58),(-135,53),(-143,21),(-155,13)],
        [(8,46),(24,40),(46,42),(74,31),(84,14),(103,15),(111,29),(108,43)],
        [(-426,40),(-405,44),(-418,58),(-432,52),(-430,34)],
        [(2,167),(18,155),(22,142),(12,137),(2,152)],
        [(-174,182),(-157,204),(-118,224),(-94,221),(-80,214)]]

# x, y, outside radius, teeth, spoke count, axial height, metal, tooth advance/beat.
# The going train steps up from the two drums in the lower well.
# The upper striking train lies largely in one plane.
TRAINS=(
 ((-27,-28,21.56,52,6,-8,'brass',-.5*10/30*10/42*10/43),
  (19,-34,22.9,56,5,-8,'rose',.014),
  (-9,-11,17.96,43,5,-3.5,'gilt',.5*10/30*10/42),
  (11,-4,17,42,6,.65,'rose',-.5*10/30),
  (31,-1,13.15,30,5,5,'silver',.5),
  (-34,-3,15.2,36,4,.6,'gilt',.119),
  (-31,26,15.2,36,5,.6,'rose',-.119),
  (-11,47,15.6,37,6,.6,'silver',.119),
  (23,41,20.4,49,5,.6,'brass',-.119),
  (39,17,10,23,5,.6,'gilt',.119),
  (-3,-38,14.3,14,4,14,'gilt',-.42)),
 ((-19,23,22.2,54,5,-9,'brass',.014),(7,23,17.8,43,6,-4,'silver',-.055),
  (27,13,14.5,35,5,.3,'rose',.15),(-28,-6,16,39,6,-3,'gilt',-.064),
  (-17,-32,13.6,33,4,2,'silver',.185),(9,-15,17.4,46,5,-7,'rose',.089),
  (28,-18,13,32,6,2,'brass',-.145),(-9,.8,12,26,4,5,'silver',.5),
  (1,35,11.7,13,4,14,'rose',-.34)))
BALANCE=((-7,25,38,26),(9,-15,30,27))
DIALS=(((31,-35,18.6),(-35,-42,11.6)),((-25,21,14.3),(25,23,13.4)))

N = 'DOME_'
M = {}

def link(tag, data, parent, pos, rot=(0,0,0), scale=1):
    ob=bpy.data.objects.new(N+tag,data)
    C.objects.link(ob)
    if parent: ob.parent=parent
    ob.location=pos
    ob.rotation_euler=rot
    ob.scale=(scale,)*3
    if data is None: ob.empty_display_size=1
    return ob

def origin(tag,pt,scale=.001,rot=0):
    return link(tag,None,None,pt,(0,0,rot),scale)

def polar(x,y,r,a,z):
    return (x+r*cos(a),y+r*sin(a),z)

class Batch:
    """Build whole assemblies, one data block per independently movable part."""
    def __init__(self):
        self.v=[]; self.f=[]; self.mat=[]; self.smooth=[]; self.slots={}
    def verts(self,points):
        i=len(self.v); self.v.extend(points)
        return list(range(i,len(self.v)))
    def face(self,m,f,smooth=False):
        self.f.append(f); self.mat.append(self.slots.setdefault(m,len(self.slots)))
        self.smooth.append(smooth)
    def seam(self,m,a,b,smooth=True,closed=True):
        for j in range(0 if closed else 1,len(a)):
            self.face(m,(a[j-1],a[j],b[j],b[j-1]),smooth)
    def finish(self,tag,parent,pos=(0,0,0),rot=(0,0,0)):
        me=bpy.data.meshes.new(N+tag)
        me.from_pydata(self.v,[],self.f)
        for k in self.slots: me.materials.append(M[k])
        me.polygons.foreach_set('material_index',self.mat)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        return link(tag,me,parent,pos,rot)
    def turn(self,m,x,y,z,profile,n=32,*,loop=False,cap=True,start=0,span=tau,
             warp=None,flat=False,trim=None):
        # Profiles wind up the outside and down the inside.
        whole=span>=tau-.00001
        angles=[start+span*i/n for i in range(n+int(not whole))]
        ca=[(cos(a),sin(a)) for a in angles]
        rings=[]
        for i,(r,h) in enumerate(profile):
            if warp:
                rh=[warp(a,r,h,i) for a in angles]
                row=[(x+rr*c,y+rr*s,z+hh) for (rr,hh),(c,s) in zip(rh,ca)]
            else: row=[(x+r*c,y+r*s,z+h) for c,s in ca]
            ids=self.verts(row)
            rings.append(ids)
        for i in range(0 if loop else 1,len(profile)):
            smooth=not flat and abs(profile[i][1]-profile[i-1][1])>.0001
            self.seam(trim.get(i,m) if trim else m,rings[i-1],rings[i],smooth,whole)
        if not loop and cap:
            self.face(m,rings[0][::-1]); self.face(m,rings[-1])
        if not whole and loop:
            self.face(m,[a[0] for a in rings])
            self.face(m,[a[-1] for a in rings[::-1]])
    def disk(self,m,x,y,z,r,h,b=.16,n=24,**kw):
        b=min(b,h*.43,r*.4)
        p=[(r-b,0),(r,b),(r,h-b),(r-b,h)] if b else [(r,0),(r,h)]
        self.turn(m,x,y,z,p,n,**kw)
    def ring(self,m,x,y,z,r,w,h,b=.12,n=48,**kw):
        if h<=.111 and not b and not kw.get('warp'):
            start=kw.get('start',0); span=kw.get('span',tau)
            rows=[self.verts([polar(x,y,rr,start+span*j/n,z+h) for j in range(n+1)]) for rr in (r,r-w)]
            self.seam(m,*rows,False,False)
            return
        b=min(b,h*.43,w*.43)
        if b: p=[(r-b,0),(r,b),(r,h-b),(r-b,h),(r-w+b,h),(r-w,h-b),(r-w,b),(r-w+b,0)]
        else: p=[(r,0),(r,h),(r-w,h),(r-w,0)]
        self.turn(m,x,y,z,p,n,loop=True,**kw)
    def slab(self,m,xy,z,h,b=0,edge=None):
        # Mitred planar outlines with bevels above and below.
        area=sum(xy[i-1][0]*p[1]-xy[i-1][1]*p[0] for i,p in enumerate(xy))
        if area<0: xy=xy[::-1]
        if h<=.102 and not b:
            self.face(m,self.verts([(x,y,z+h) for x,y in xy]))
            return
        b=min(b,h*.44)
        rows=[]
        if b:
            normals=[]
            for i,(x,y) in enumerate(xy):
                dx=x-xy[i-1][0]; dy=y-xy[i-1][1]; d=max(1e-6,hypot(dx,dy))
                normals.append((-dy/d,dx/d))
            inset=[]
            for i,(x,y) in enumerate(xy):
                (a,c),(e,f)=normals[i-1],normals[i]
                fac=b/max(.45,1+a*e+c*f)
                inset.append((xy[i-1][0]+(a+e)*fac,xy[i-1][1]+(c+f)*fac))
            inset=inset[1:]+inset[:1]
            spec=[(inset,z),(xy,z+b),(xy,z+h-b),(inset,z+h)]
        else: spec=[(xy,z),(xy,z+h)]
        for coords,height in spec:
            ids=self.verts([(x,y,height) for x,y in coords])
            if rows: self.seam((edge or m) if len(rows) in (1,3) else m,rows[-1],ids,False)
            rows.append(ids)
        self.face(m,rows[0][::-1]); self.face(m,rows[-1])
    def bar(self,m,x,y,z,w,d,h,a=0,b=0,edge=None):
        self.slab(m,[(x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a)) for u,v in
                 [(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]],z,h,b,edge)
    def rod(self,m,a,b,r,n=12):
        self.wire(m,[a,b],r,n,cap=True)
    def wire(self,m,pts,r,n=6,cap=False):
        pts=[Vector(p) for p in pts]
        last=None; prev=None
        for i,p in enumerate(pts):
            t=(pts[min(len(pts)-1,i+1)]-pts[max(i-1,0)]).normalized()
            if prev is None:
                prev=Vector((0,0,1)) if abs(t.z)<.9 else Vector((1,0,0))
            u=(prev-t*prev.dot(t)).normalized()
            v=t.cross(u)
            row=self.verts([tuple(p+u*(r*cos(j*tau/n))+v*(r*sin(j*tau/n))) for j in range(n)])
            if last: self.seam(m,last,row)
            elif cap: self.face(m,row[::-1])
            last=row; prev=u
        if cap: self.face(m,row)

def surface(name,col,metal=0,rough=.4,wear=.2,grain=False):
    m=M[name]=bpy.data.materials.new(N+name); m.use_nodes=True
    t=m.node_tree; new=t.nodes.new; connect=t.links.new
    p=t.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=(*col,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    if wear:
        tc=new('ShaderNodeTexCoord'); tc.location=(-1100,0)
        vec=tc.outputs['Object']
        if grain:
            scale=new('ShaderNodeVectorMath'); scale.operation='MULTIPLY'; scale.location=(-915,0)
            scale.inputs[1].default_value=(.29,3,8)
            connect(vec,scale.inputs[0]); vec=scale.outputs[0]
        noise=new('ShaderNodeTexNoise'); noise.location=(-710,0)
        noise.inputs['Scale'].default_value=.115 if grain else .34
        noise.inputs['Detail'].default_value=4
        noise.inputs['Distortion'].default_value=.55 if grain else .24
        connect(vec,noise.inputs[0])
        ramp=new('ShaderNodeValToRGB'); ramp.location=(-460,120)
        a,c=ramp.color_ramp.elements
        a.position=.28; c.position=.72
        a.color=(*(k*(1-wear) for k in col),1)
        c.color=(*(min(.94,k*(1+wear*.65)) for k in col),1)
        connect(noise.outputs[0],ramp.inputs[0]); connect(ramp.outputs[0],p.inputs[0])
        s=new('ShaderNodeMapRange'); s.location=(-330,-180)
        for i,num in enumerate((.29,.7,rough+wear*.38,max(.08,rough-wear*.25))):
            s.inputs[i+1].default_value=num
        connect(noise.outputs[0],s.inputs[0]); connect(s.outputs[0],p.inputs['Roughness'])
        bump=new('ShaderNodeBump'); bump.location=(-125,-440)
        bump.inputs['Strength'].default_value=.18 if grain else .115
        bump.inputs['Distance'].default_value=.00014 if grain else .000046
        connect(noise.outputs[0],bump.inputs['Height']); connect(bump.outputs[0],p.inputs['Normal'])
    return m

def glass(name,ior,power,rough):
    # Neutral thin-wall transmission, angular reflection. No dark caustic shadows.
    m=M[name]=bpy.data.materials.new(N+name); m.use_nodes=True
    t=m.node_tree; t.nodes.clear(); new=t.nodes.new; connect=t.links.new
    clear=new('ShaderNodeBsdfTransparent'); clear.inputs[0].default_value=(.982,.996,.991,1)
    fresnel=new('ShaderNodeFresnel'); fresnel.inputs[0].default_value=ior
    reflection=new('ShaderNodeBsdfAnisotropic')
    reflection.inputs['Color'].default_value=(.91,.985,.97,1)
    reflection.inputs['Roughness'].default_value=rough
    gain=new('ShaderNodeMath'); gain.operation='MULTIPLY'; gain.inputs[1].default_value=power
    mix=new('ShaderNodeMixShader')
    out=new('ShaderNodeOutputMaterial')
    connect(fresnel.outputs[0],gain.inputs[0]); connect(gain.outputs[0],mix.inputs[0])
    connect(clear.outputs[0],mix.inputs[1]); connect(reflection.outputs[0],mix.inputs[2])
    connect(mix.outputs[0],out.inputs[0])
    if name=='flint':
        curved=new('ShaderNodeMath'); curved.operation='POWER'
        curved.inputs[1].default_value=1.45; curved.location=(-460,452)
        connect(fresnel.outputs[0],curved.inputs[0])
        connect(curved.outputs[0],gain.inputs[0])
        # Very slow changes in sheet thickness. Keep the direct sightline through the face clear.
        tex=new('ShaderNodeTexCoord'); tex.location=(-1330,-370)
        noise=new('ShaderNodeTexNoise'); noise.location=(-1080,-370)
        noise.inputs['Scale'].default_value=.078
        noise.inputs['Detail'].default_value=2
        noise.inputs['Distortion'].default_value=.43
        connect(tex.outputs['Object'],noise.inputs[0])
        bump=new('ShaderNodeBump'); bump.location=(-810,-380)
        bump.inputs['Strength'].default_value=.214
        bump.inputs['Distance'].default_value=.00035
        connect(noise.outputs[0],bump.inputs['Height'])
        connect(bump.outputs[0],reflection.inputs['Normal'])
        connect(bump.outputs[0],fresnel.inputs['Normal'])
        # A faint green line at grazing angles models the long path through the wall.
        color=new('ShaderNodeMixRGB'); color.location=(-580,-410)
        color.inputs[1].default_value=(.996,1,.999,1)
        color.inputs[2].default_value=(.42,.68,.624,1)
        connect(fresnel.outputs[0],color.inputs[0])
        connect(color.outputs[0],clear.inputs[0])
        shoulder_dust(t,tex,reflection,mix,out)
    for node,xy in zip([fresnel,gain,clear,reflection,mix,out],
                        [(-600,300),(-370,300),(-370,120),(-370,-20),(-80,100),(140,100)]):
        node.location=xy

def palette():
    surface('orchard',(.147,.038,.014),.03,.29,.81,True)
    surface('ebony',(.043,.018,.015),.05,.33,.62,True)
    surface('chip',(.3,.137,.054),0,.64,.61,True)
    surface('gilt',(.861,.562,.177),.82,.203,.17)
    surface('brass',(.54,.288,.081),.84,.316,.387)
    surface('bronze',(.27,.109,.049),.79,.355,.49)
    surface('rose',(.68,.26,.115),.87,.24,.35)
    surface('silver',(.67,.67,.61),.82,.245,.25)
    surface('nickel',(.743,.74,.658),.46,.354,.17)
    surface('steel',(.23,.27,.30),.85,.28,.33)
    surface('blue',(.043,.068,.134),.78,.246,.38)
    surface('blued',(.026,.046,.105),.56,.19,.25)
    surface('antique',(.205,.098,.032),.72,.437,.58)
    surface('patina',(.208,.169,.126),.52,.47,.54).node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.44
    surface('palegold',(.87,.622,.249),.66,.24,.235)
    surface('satin',(.619,.623,.494),.48,.362,.32)
    surface('black',(.021,.017,.018),.08,.42,.14)
    surface('ivory',(.805,.714,.51),.08,.25,.16)
    surface('ruby',(.331,.024,.044),.53,.127,.24)
    surface('ox',(.046,.131,.106),.42,.56,.55)
    surface('red',(.54,.068,.039),.23,.26,.31)
    glass('flint',1.425,.88,.066)
    glass('lip',1.85,.92,.08)
    m=M['crystal']=bpy.data.materials.new(N+'cut crystal')
    m.use_nodes=True
    n=m.node_tree.nodes['Principled BSDF']
    n.inputs['Roughness'].default_value=.045
    n.inputs['Base Color'].default_value=(.82,.94,.9,1)
    n.inputs['Transmission Weight'].default_value=1
    n.inputs['IOR'].default_value=1.475
    for tag,amount,col in [('wipe',.072,(.61,.598,.49)),('smear',.172,(.51,.49,.37)),('drag',.033,(.45,.42,.336)),('nap',.225,(.022,.032,.018)),('felt',.14,(.122,.089,.054)),('haze',.098,(.36,.345,.253)),('oilstain',.27,(.2,.065,.007))]:
        q=surface(tag,col,0,.368,.29)
        q.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=amount

# Bell profile, glass failures and stains are all drawn in the bell's own space.
def lip_radius(a,r,z,i):
    e=.26*sin(5*a+.46)+.17*sin(8*a-2)+.055*cos(19*a)
    return r+e,z+(.20*sin(a*7)+.16*cos(a*3-1)+.08*sin(a*13))*(.53 if z<24 else 1)

def chip_depth(a,k):
    cuts=((-1.13,-.31),(-1.92,-.76))[k]
    return sum(d*max(0,1-abs(a-t)/w)**.78 for t,d,w in
               [(cuts[0],2.47,.067),(cuts[0]-.072,1.19,.039),(cuts[1],1.84,.082)])

def plinth(root,k):
    b=Batch()
    wood=('orchard','ebony')[k]
    for i in range(N_FEET):
        x,y,z=polar(0,0,72,pi*.25+i*pi*.5+.12,0)
        if i!=3:
            b.turn('bronze',x,y,z,[(6.7,0),(7.3,.45),(7.3,1.4),(5.5,2.1),(6,4),(8,5.7),(8,8)],24)
        else:
            b.turn('silver',x,y,z,[(6,0),(7,.8),(7,3.5),(5.5,4),(5.8,6.2),(8,7.3),(8,8)],18)
            b.ring('black',x,y,1.46,7.28,.41,1.11,.18,18)
    def warped(a,r,z,i):
        d=chip_depth(a-tau if a>pi else a,k)
        return r-d*max(0,min(1,(r-84)*.25)),z+(.12*d if z<8.5 else -.1*d)
    b.turn(wood,0,0,0,[(81,7),(85,7.12),(88,7.8),(89,8.9),(88.9,10.6),(87,12.3),
                 (84.5,12.7),(83,13.5),(82,14.5),(82.6,16),(86,18.2),(86.3,19.5),(85.7,21),(83,22)],176,warp=warped)
    for t in [(-1.13,-.31),(-1.92,-.76)][k]:
        # The freshly exposed wood is a thin wedge with irregular ends.
        strip=[]
        for i in range(17):
            a=t-.068+.137*i/16
            low=9.3+.32*sin(i*4)
            high=10.54+1.27*sin(i*pi/16)**2+.28*sin(i*3)
            d=chip_depth(a,k)
            strip.append(b.verts([polar(0,0,89.11-d,a,low),
                          polar(0,0,89.24-d-1.01*max(0,high-10.6),a,high)]))
            if i: b.seam('chip',strip[-2],strip[-1],False,False)
    b.ring('gilt',0,0,8.38,88.91,1,.75,.2,176,warp=warped)
    b.ring('black',0,0,12.53,85,2,.61,.18,120)
    b.ring('brass',0,0,13.65,83,2,1.3,.3,128)
    b.ring('black',0,0,21.8,82.5,6,1.7,.4,112)
    b.ring('dust',0,0,23.416,81.62,3.85,.133,0,122,warp=lip_radius)
    b.ring('cork',0,0,22.23,82.71,.93,.926,.14,129,warp=lip_radius)
    b.ring('gilt',0,0,21.9,74,1.05,.3,.08,112)
    b.ring('bronze',0,0,21.93,72,.61,.27,.09,112)
    for i in range(8):
        a=tau*i/8+.15
        x,y,z=polar(0,0,70,a,22)
        b.disk('bronze',x,y,z,1.63,.19,.084,16)
        screw(b,x,y,z+.14,1.08,'steel')
    for j in range(23):
        t=R.uniform(-2.7,.31)
        r=R.uniform(84.21,85.83) if j%2 else R.uniform(61,76)
        b.ring(R.choice(['chip','ebony','bronze']),0,0,21.94 if r<78 else 19.42,
               r,.117+R.random()*.15,.109,0,11,start=t,span=R.uniform(.053,.44))
    b.finish('turned plinth',root)
    gasket_dust(root,k)
    if k: service_card(root)
    else: base_plate(root)

def gasket_dust(root,k):
    b=Batch()
    for i in range(N_DUST if not k else N_DUST//3):
        t=R.choice((R.gauss(-1.12,.42),R.gauss(-2.1,.17),R.uniform(-pi,.29)))
        r=R.gauss(75.56,.73) if i%4 else R.uniform(67.2,75)
        x,y,z=polar(0,0,r,t,22.18)
        w=R.uniform(.12,.58)
        b.turn(R.choice(['dust','dust','wick','chip']),x,y,z,[(w,-.16),(.46*w,w*.38)],5,flat=True)
        if i%18==0:
            b.wire('dust',[polar(0,0,r+.42*sin(j*.93),t+.009*j,22.17) for j in range(7)],.136,4)
    b.finish('dust by gasket',root)

def service_card(root):
    # Taped to the well while the escapement is out on approval.
    a=link('bench card',None,root,(17,-41,22.02),(0,0,.28))
    b=Batch()
    b.bar('buff',.3,.33,0,50,20,.64,0,.24)
    b.bar('vellum',0,0,.57,49,19,.3,0,.093)
    for y in (-7.62,7.62): b.bar('carmine',0,y,.87,45,.31,.04)
    label(a,'21  OCT. 64',0,2,.93,7.34,'ink',.022,.14)
    label(a,'en  essai',0,-4.26,.93,4.72,'graphite',-.046,.27)
    for sign in (-1,1):
        b.slab('tape',[(sign*x,y) for x,y in [(17,-11.4),(19,-11.8),(20,-11.4),
                  (23,-12.5),(27.6,11.1),(25,10.44),(23.7,10.88),(21,10.45)]],.947,.19,.055)
        b.bar('wick',sign*23,.49,1.145,.18,13,.053,-.23*sign)
    b.ring('oilstain',15.2,-5,.916,2.86,.48,.042,0,13,start=.18,span=4.3)
    b.finish('date of test',a)

def base_plate(root):
    a=link('serial plate',None,root,(14,-39,22),(0,0,.3))
    b=Batch()
    b.bar('bronze',0,0,0,51,19,1.29,0,.6)
    b.bar('brass',0,0,1,49.8,17.8,.62,0,.29)
    b.bar('lacquer',0,0,1.53,48.25,15.93,.24,0,.09)
    for x in [-21,21]: screw(b,x,0,1.71,1.92,'silver')
    label(a,'N°  084',0,.7,1.81,9.12,'ivory',slant=.03)
    b.bar('gilt',0,-4.44,1.78,29,.37,.12)
    b.finish('shop number',a)
    # A half turn of loose fusee chain in the well.
    b=Batch()
    chain(b,[(-46,-52),(-34,-59),(-23,-58),(-19,-45),(-26,-35),(-27,-48),(-32,-52)],'bronze',22)
    b.finish('short chain',root)

def wipe_marks(root,k,profile):
    b=Batch()
    def wall(a,z,bias):
        for (r0,z0),(r1,z1) in zip(profile,profile[1:]):
            if z0<=z<=z1:
                return polar(0,0,r0+(r1-r0)*(z-z0)/(z1-z0)+bias,a,z)
        return polar(0,0,profile[0][0]+bias,a,z)
    streaks=[(-2.16,96,.13,.58),(-.114,61,.21,.46),(-.49,39,.31,1),(-2.03,132,.155,.7)]
    for j,(az,h,w,r) in enumerate(streaks[:N_WIPES[k]]):
        # Each crescent is a group of fading streaks on the cylindrical wall.
        for s in range(3):
            row=None
            for i in range(27):
                u=i/26
                t=az+w*(2*u-1)
                z=h+9*(u-.5)**2+3*u+(s-1)*1.32+.26*cos(8*u+j)
                width=.035+r*sin(u*pi)*(1.07 if s==1 else .34)
                verts=b.verts([wall(t,z+width,.38),wall(t,z-width,.38)])
                if row: b.seam('wipe',row,verts,False,False)
                row=verts
    for j in range(N_BUBBLES[k]):
        az,z=[(-2,142),(-.24,164),(-2.08,146)][j]
        x,y,z=wall(az,z,.1)
        r=[1.14,1.56,.69][j]
        b.turn('lip',x,y,z,[(.3*r,-1.71*r),(.78*r,-r),(r,0),(.7*r,r),(.2*r,1.47*r)],12)
    ob=b.finish('wipe arcs and seeds',root)
    ob.visible_shadow=False

def bell(root,k,h):
    b=Batch()
    if k==0:
        profile=[(80,24),(79.6,28),(79.5,34),(79.33,52),(79,74),(78.87,96),(78.7,116)]
        profile += [(78.7*cos(i*pi/44),116+(h-141)*sin(i*pi/44)) for i in range(1,22)]
    else:
        profile=[(80,24),(80,28),(77,38),(75.62,53),(75,65),(74.5,93),(74,115),(73.6,148)]
        profile += [(12+61.6*cos(i*pi/32),148+(h-171)*sin(i*pi/32)) for i in range(1,17)]
        profile.append((5,h-23))
    def wave(a,r,z,i):
        return r+.137*sin(9*a+z*.048)+.063*cos(17*a+z*.11),z+.082*sin(13*a)
    b.turn('flint',0,0,0,profile,144,cap=False,warp=wave)
    # A shallow stone chip through the front of the rolled lip.
    def rim(t,r,z,i):
        rr,zz=lip_radius(t,r,z,i)
        if k: return rr,zz
        depth=max(0,1-abs(t-tau+.71)/.031)*max(0,1-abs(25.38-z)/3)
        return rr-min(1,max(0,(rr-79)*.39))*depth*2.32,zz-depth*.54
    b.turn('lip',0,0,0,[(77,23.14),(80,23.09),(81.4,23.91),(81.8,25.38),(81.4,27),(79.5,29),(77.66,28.4)],144 if k else 318,loop=True,warp=rim)
    if not k:
        for i in range(4):
            b.wire('haze' if i%2 else 'lip', [polar(0,0,r,t,z) for r,t,z in
                [(81.65,-.749,25.4),(81.14,-.73,26.65-.62*i),(80.17,-.707,25.9-.43*i),
                 (81.02,-.69,26.23-.68*i),(81.66,-.678,25.18)]],.21,5)
    b.turn('lip',0,0,0,[(80,28),(80.4,28.71),(79.84,30),(79.7,31.21)],128,cap=False,warp=lip_radius)
    b.turn('lip',0,0,0,[(77.9,25),(77.53,28.44),(77.32,32.16)],128,cap=False,warp=lip_radius)
    ob=b.finish('bell glass',root); ob.visible_shadow=False
    wipe_marks(root,k,profile)
    handling(root,k,profile)
    contact(root,k)
    b=Batch()
    b.turn('brass',0,0,h,[(9,-27),(12,-25),(12.4,-24.5),(12,-23.64),(9,-22),(6,-21),(5,-18),(8,-15)],48,
            trim={2:'gilt',4:'bronze',5:'gilt'})
    b.ring('rose',0,0,h-22.84,10.93,.96,.67,.21,40)
    b.ring('bronze',0,0,h-19.93,6.76,1.94,1.34,.28,40)
    b.ring('gilt',0,0,h-18.33,7.51,2.76,1.25,.32,40)
    if not k:
        b.turn('crystal',0,0,h,[(7,-17.4),(11,-15.92),(13.96,-11.3),(14,-8.82),(10.33,-2.96),(5,-.48),(3,0)],16,flat=True)
        b.ring('gilt',0,0,h-17.38,8.64,2.54,1.56,.26,36)
    else:
        b.turn('ebony',0,0,h,[(8,-17),(12,-14),(14,-10),(14.5,-7),(13,-4),(11,-3),(6,-.5),(3,0)],44)
        b.ring('gilt',0,0,h-10.43,14.26,1,.76,.24,44)
        b.disk('bronze',0,0,h-1.38,5.5,1.28,.41,36)
        b.ring('gilt',0,0,h-.67,5.53,.98,.63,.19,36)
    b.finish('lifting button',root)

def beat(ob,k,mode,step=0,offset=0):
    period=PERIOD[k]
    def key(f,v):
        ob.rotation_euler.z=v
        ob.keyframe_insert('rotation_euler',index=2,frame=f)
    if mode=='balance':
        for i in range(49):
            key(IMPULSE[k]+i*period/48, AMPLITUDE[k]*sin(i*tau/48))
    else:
        for i in range(-2,ceil(260/period)+2):
            f=IMPULSE[k]+i*period/2
            v=offset+i*step
            if mode=='fork': v=(-1)**i*.175
            key(f-.85,v)
            delta=step if mode!='fork' else -2*v
            key(f+.34,v+delta*1.075)
            key(f+1,v+delta)
    for fc in ob.animation_data.action.fcurves:
        for p in fc.keyframe_points: p.interpolation='LINEAR'
        if mode=='balance': fc.modifiers.new('CYCLES')

def assembly(root,k):
    return link('test stand',None,root,(0,0,95),(radians(90-LEAN[k]),0,radians(YAW[k])))

def build():
    global C,R
    R=random.Random(SEED)
    M.clear()
    C=bpy.data.collections.new('DOME')
    bpy.context.scene.collection.children.link(C)
    palette()
    auxiliaries()
    for k,(p,r,h) in enumerate([(base.DOME,base.DOME_RADIUS,base.DOME_HEIGHT),
                                (base.SMALL_DOME,base.SMALL_RADIUS,base.SMALL_HEIGHT)]):
        root=origin(('Carriage','Compteur')[k],p,r/89)
        plinth(root,k)
        bell(root,k,89*h/r)
        stand=assembly(root,k)
        movement(stand,k)
        old_repairs(root,k)
        movement_wear(stand,k)
        shop_fittings(root,k)
        base_sticker(root,k)
    bench()

def tooth_ring(b,m,r,num,h,z=0,star=False,phi=0):
    # Relieved front edges catch a moving line of light on each tooth.
    inner=r*(.73 if num>14 else .65)
    coords=[]
    root=1-min(.355,4.56/num)
    pattern=((- .5,.79),(-.18,.79),(-.045,1),(.07,1)) if star else (
        (-.5,root),(-.222,root),(-.098,1),(.088,1),(.222,root))
    for i in range(num):
        for q,a in pattern:
            t=(i+q)*tau/num+phi
            coords.append((cos(t),sin(t),r*a))
    rings=[]
    for radius,zz in [(0,z),(0,z+h-.21),(-.21,z+h),(inner,z+h),(inner,z)]:
        rings.append(b.verts([(x*(radius if radius>0 else v+radius),
                               y*(radius if radius>0 else v+radius),zz) for x,y,v in coords]))
    for i in range(len(rings)): b.seam('gilt' if i==2 and m=='brass' else m,rings[i-1],rings[i],i==4)
    if num>13:
        b.ring(m,0,0,z+.095,inner+.34,r*.066,h,.14,max(20,num*2//3))
    else:
        b.disk(m,0,0,z+.04,inner+.22,h,.14,15)

def screw(b,x,y,z,r=1.65,m='blue',scar=False):
    t=R.uniform(0,pi)
    # Two raised half heads leave a real slot with a shadowed floor.
    b.disk('black',x,y,z,r*.95,r*.28,.09,14)
    for s in [0,pi]:
        pts=[polar(x,y,r,t+s+.128+j*(pi-.256)/8,0)[:2] for j in range(9)]
        b.slab(m,pts,z+r*.21,r*.4,r*.116,'silver' if scar else None)
    if scar:
        # Driver slipped over the lip of the slot and scored the brass.
        b.bar('silver',x+.64*r*cos(t+.24),y+.64*r*sin(t+.24),z+.604*r,
              r*.78,.217,.066,t+.6)
        for j in range(2):
            start=t+R.uniform(.03,.25)+pi*j
            b.ring('bronze',x+.32,y-.07,z-.03,r*1.6,.372,.104,0,12,start=start,span=1.12)
            b.ring('gilt',x+.32,y-.07,z-.025,r*1.48,.182,.094,0,12,start=start,span=.9)

def bearing(b,x,y,z,r=3):
    b.disk('bronze',x,y,z,r,1.02,.18,20)
    b.ring('gilt',x,y,z+.94,.92*r,.31*r,.64,.11,20)
    b.turn('ruby',x,y,z+1,[(.64*r,0),(.63*r,.52),(.39*r,.96)],15,flat=True)
    b.disk('silver',x,y,z+1.89,.212*r,.27,.07,12)
    b.ring('palegold',x,y,z+1.614,.794*r,.14,.081,0,19)
    b.disk('blued',x,y,z+2.156,.14*r,.112,0,8)

def linkbar(b,m,x,y,u,v,z,w,h,bv=.23,edge=None):
    b.bar(m,(x+u)/2,(y+v)/2,z,hypot(x-u,y-v),w,h,atan2(v-y,u-x),bv,edge)

def train(a,k):
    back=Batch()
    phi=0
    for i,(x,y,r,n,s,d,m,rate) in enumerate(TRAINS[k]):
        b=Batch()
        star=i==len(TRAINS[k])-1
        if i==(5 if not k else 2): m='antique'
        impulse=(i==7 if k else i==4)
        # Phase the row of meshing strike wheels.
        if not k and (2<=i<=4 or 6<=i<=9):
            u,v,_,nn,*_=TRAINS[0][0 if i==2 else i-1]
            t=atan2(y-v,x-u)
            phi=t+pi-(.5-((t-(drum_phi if i==2 else phi))*nn/tau)%1)*tau/(10 if i<=4 else n)
        else: phi=R.uniform(0,tau)
        if i==0: drum_phi=phi
        pinion_phase=phi
        if impulse:
            # Centre the pin pallets in alternating tooth spaces as the anchor reaches lock.
            phi=(.15 if not k else .637)*tau/n
        tooth_ring(b,m,r,n,1.65,star=star or impulse)
        for j in range(s):
            t=j*tau/s
            b.bar(m,.39*r*cos(t),.39*r*sin(t),.1,r*.69,1.64 if not star else 2.28,1.45,t,.23)
            if r>14:
                u,v,_=polar(0,0,.659*r,t,0)
                b.disk(m,u,v,.15,1.23,1.47,.22,9)
        b.disk(m,0,0,0,r*.225,2.2,.25)
        if i<6:
            tooth_ring(b,'steel',4.54,10,4.25,-4.24 if i>=2 else 1.93,phi=pinion_phase-phi)
        tip=18.3 if star else 10
        shaft_base=9 if star else -18
        b.disk('steel',0,0,shaft_base-d,1.27,tip-shaft_base,.14,16)
        if i<2-k:
            b.turn('bronze',0,0,-6,[(r*.84,0),(r*.895,.46),(r*.895,5.7),(r*.84,6.15)],44)
            b.ring('gilt',0,0,-.22,r*.84,1.11,.65,.14,40)
            for rr in [.35,.42,.56,.595,.65]:
                b.ring('brass',0,0,.03,r*rr,.23,.1,0,36)
            for j in range(3):
                u,v,_=polar(0,0,.5*r,(j+.5)*tau/3,0)
                screw(b,u,v,.12,1.35,'ox',j==0)
        if star:
            b.disk('red',0,r*.64,1.68,1.62,.43,.16,12)
            b.ring('palegold',0,r*.64,2.13,1.73,.38,.081,0,16)
            for j in (1,2,3):
                t=j*pi/2
                b.bar('gilt',r*.482*cos(t),r*.482*sin(t),1.67,r*.33,.74,.081,t)
            b.disk('blue',0,0,1.97,3.9,1.57,.36,24)
            screw(b,0,0,3.5,2.02,'silver')
        else:
            b.disk('rose' if i%2 else 'silver',0,0,2.04,r*.14,.55,.11,16)
            back.disk('bronze',x,y,8.27,3.57,2.75,.36,24)
            bearing(back,x,y,10.97,3.2)
            if i not in (0,1,7):
                back.ring('steel',x,y,10.91,3.45,.39,.32,.09,24)
        wheel=b.finish('count wheel' if star else ('escape' if impulse else 'train %02d'%i),a,(x,y,d))
        if star: click_action(wheel,k,False)
        else: beat(wheel,k,'index',tau*rate/n,phi)
        back.disk('bronze',x,y,-19,3.3,2.9,.31,18)
        # An unbroken bridge behind each pivot, parallel with the train.
        if i:
            u,v=TRAINS[k][i-1][:2]
            linkbar(back,'bronze',x,y,u,v,-18.3,4.95,2.74,.4,'brass')
    back.finish('pivot bridge and oil sinks',a)

def spring(a,k):
    x,y,r,d=BALANCE[k]
    def coil(q):
        b=Batch(); pts=[]
        for i in range(385):
            u=i/384
            # Wind the collet, with the outer stud and terminal fixed.
            ang=tau*(6.5+k)*u+AMPLITUDE[k]*q*(1-u)+k*1.86
            rr=r*(.117+.572*u-.059*q*sin(u*pi))
            pts.append((cos(ang)*rr,sin(ang)*rr,0))
        b.wire('blued' if not k else 'silver',pts,.436,6)
        return b
    body=coil(0)
    ob=body.finish('spiral',a,(x,y,d-2.8))
    ob.shape_key_add(name='Basis')
    ob.data.shape_keys.name=N+'springs'
    # In-between shapes preserve circularity through a whole swing.
    for q in (-1,-.75,-.5,-.25,.25,.5,.75,1):
        sk=ob.shape_key_add(name='tension %+.2f'%q)
        for v,p in zip(sk.data,coil(q).v): v.co=p
        for i in range(49):
            sk.value=max(0,1-abs(sin(i*tau/48)-q)*4)
            sk.keyframe_insert('value',frame=IMPULSE[k]+PERIOD[k]*i/48)
    for fc in ob.data.shape_keys.animation_data.action.fcurves:
        for v in fc.keyframe_points: v.interpolation='LINEAR'
        fc.modifiers.new('CYCLES')

def balance(a,k):
    x,y,r,d=BALANCE[k]
    b=Batch()
    b.ring('palegold',0,0,0,r,4.44,4,.53,100)
    b.ring('rose' if not k else 'silver',0,0,3.89,r-.8,2,.25,.11,100)
    for i in range(2+k):
        t=tau*i/(2+k)
        # The profile flares at the center boss and again where it meets the rim.
        pts=[(0,-4.36),(8,-3.75),(.7*r,-2.53),(r-6,-3.4),(r-3,-6),(r-3,6),
             (r-6,3.4),(.7*r,2.53),(8,3.75),(0,4.36)]
        b.slab('palegold',[(u*cos(t)-v*sin(t),u*sin(t)+v*cos(t)) for u,v in pts],.46,3.87,.59,'silver')
        b.bar('blue' if not i else 'bronze',.51*r*cos(t),.51*r*sin(t),4.34,r*.55,1.12,.141,t,.061)
        for v in (-1,1):
            b.bar('brass',.45*r*cos(t)-1.6*v*sin(t),.45*r*sin(t)+1.6*v*cos(t),4.34,r*.44,.27,.116,t,.04)
        b.ring('rose' if not i else 'gilt',0,0,4.02,r+.3,4.76,1.12,.28,16,start=t-.183,span=.366)
        u,v,_=polar(0,0,r-2,t,0)
        screw(b,u,v,5.06,2.29,'blue' if i else 'ruby')
    b.disk('bronze',0,0,-3.96,4.7,8.5,.46)
    b.disk('gilt',0,0,3.99,6.1,1.43,.39)
    b.ring('blue',0,0,5.33,5.3,1.3,.49,.23,36)
    # A short lacquered counterweight attached to the compensated sector.
    # Its scarlet and ivory insert serves as a witness to the direction of swing.
    t=.408 if not k else .843
    b.ring('claret',0,0,4.44,r+.27,5.22,.62,.16,11,start=t-.162,span=.298)
    b.bar('ivory',(r-2.54)*cos(t),(r-2.54)*sin(t),5.062,4.38,1.31,.14,t)
    for dt in (-.114,.099):
        u,v,_=polar(0,0,r-2.47,t+dt,0)
        b.disk('gilt',u,v,5.02,.88,.34,.11,10)
    for i in range(N_RIM_BOLTS[k]):
        t=(i+.5)*tau/N_RIM_BOLTS[k]
        u,v,_=polar(0,0,r-1.35,t,0)
        b.bar('bronze' if i else 'red',u,v,.5,6.5,4.6,3.73,t,.46,'gilt')
        screw(b,u,v,4.2,1.69,'blue' if i%3 else 'silver')
        # Pair of opposed temperature compensation weights.
        if i%3==0:
            u,v,_=polar(0,0,r-1.4,t,0)
            b.bar('gilt',u,v,-.4,7,6.8,1.7,t,.34)
    wheel_inlay(b,k,r)
    beat(b.finish('balance',a,(x,y,d)),k,'balance')
    spring(a,k)
    b=Batch()
    b.disk('steel',x,y,9,1.68,d-.8,.18)
    sx,sy,_=polar(x,y,r*.689,pi+k*1.86,0)
    b.disk('brass',sx,sy,10,1.34,d-11,.21)
    linkbar(b,'blue',x,y,sx,sy,15,3.4,2.56,.3,'silver')
    b.disk('brass',x,y,13,4.83,4.66,.59,24)
    b.finish('staff and stud',a)
    balance_cock(a,k)
    anchor(a,k)

def balance_cock(a,k):
    x,y,r,d=BALANCE[k]
    b=Batch()
    # A split steel cock sits just above the rim screws. The hinge post is outside the sweep.
    px,py=((-51,14),(48,-21))[k]
    ang=atan2(py-y,px-x); length=hypot(px-x,py-y)
    z=d+7.8
    b.turn('bronze',px,py,10,[(4.6,0),(4.6,2),(2.8,3),(2.8,z-13),(4.15,z-11),(4.15,z-9)],24)
    b.disk('gilt',px,py,z,5.1,2.86,.54,28)
    b.disk('gilt',x,y,z,5,2.78,.42,32)
    bearing(b,x,y,z+2.75,4.4)
    for sign in (-1,1):
        pts=[]
        for i in range(21):
            u=i/20
            t=u*length; v=sign*(2.13+2.75*sin(u*pi)**2)
            pts.append((x+t*cos(ang)-v*sin(ang),y+t*sin(ang)+v*cos(ang),z+1.4))
        b.wire('steel',pts,1.24,8)
        b.wire('gilt',[(x0,y0,z0+1.09) for x0,y0,z0 in pts],.33,5)
    screw(b,px,py,z+2.85,2.84,'blue',True)
    b.finish('balance cock',a)

def anchor(a,k):
    b=Batch()
    # Raised pallet tips on the plane of the escape, fork behind the spiral.
    for sign in [-1,1]:
        linkbar(b,'blue',0,0,sign*9,-4,0,3.2,2.3,.29,'silver')
        b.bar('blue',sign*9,-6.2,0,2.77,6.5,2.31,0,.31)
        b.bar('ruby',sign*9,-8.6,-1,2.98,4.52,3.5,sign*.16,.23)
        b.disk('steel',sign*9,-8.6,-8-k,.63,7.28+k,.16,12)
        b.disk('ruby',sign*9,-8.6,-10.83-k,.374,3.19,.13,12)
        b.disk('silver',sign*9,-8.6,2.31,.84,.54,.11,12)
        linkbar(b,'blue',0,6,sign*3,11,0,1.55,2.3,.31,'silver')
    b.bar('blue',0,3,0,3.46,8.51,2.3,0,.27)
    bearing(b,0,0,2)
    b.disk('steel',0,0,-5.9,1.49,6.1,.24,14)
    ob=b.finish('anchor',a,(31,18.55,16) if not k else (-9,-18.18,17))
    beat(ob,k,'fork')
    if k:
        for fc in ob.animation_data.action.fcurves:
            for p in fc.keyframe_points: p.co.y+=pi

def marks(b,x,y,d,r,n,st=0,span=tau,m='black',major=5):
    for j in range(n):
        t=st+j*span/n
        w=r*(.116 if j%major==0 else .052)
        u,v,_=polar(x,y,r-w/2,t,0)
        b.bar(m,u,v,d,w,max(.21,w*.24),.09,t)

def scale_arc(a,b):
    x,y,r,d=BALANCE[0]
    b.ring('brass',x,y,11,51.7,11.1,4,.42,72,start=.136,span=pi-.272)
    b.ring('ivory',x,y,14.8,50.64,9.05,.88,.24,72,start=.16,span=pi-.32)
    for rr in (42.07,50):
        b.ring('bronze',x,y,15.69,rr,.28,.08,0,70,start=.175,span=pi-.35)
    for j in range(-30,31):
        t=pi/2+j*.036
        w=3.82 if j%5==0 else (2.22 if not j%2 else 1.82)
        u,v,_=polar(x,y,49.31-w/2,t,0)
        b.bar('black',u,v,15.7,w,.59 if j%5==0 else .34,.082,t)
        if j%10==0:
            u,v,_=polar(x,y,44,t,0)
            label(a,str(abs(j)//5),u,v,15.79,4.86,'ink',t-pi/2,condensed=.99)
    for sign,txt in [(-1,'A'),(1,'R')]:
        t=pi/2+1.23*sign
        u,v,_=polar(x,y,45.8,t,0)
        label(a,txt,u,v,15.8,7.2,'carmine',t-pi/2)
        u,v,_=polar(x,y,45.9,t+sign*.114,0)
        screw(b,u,v,15.72,1.42,'blue')
    # Adjustable regulator pointer.
    t=pi/2-.58
    u,v,_=polar(x,y,39.85,t,0)
    b.bar('blue',u,v,16,17,1.52,.87,t,.26,'silver')
    b.disk('bronze',u,v,15.12,2.87,2,.28,20)
    screw(b,u,v,17.1,1.87,'silver')

def roman_hour(b,letters,t):
    # Deliberately heavy vitreous black incisions, with a red noon.
    m='carmine' if letters=='XII' else 'ink'
    advance={'I':2.03,'X':3.86,'V':3.52}
    width=sum(advance[ch] for ch in letters)
    u=-width/2
    def point(offset,r):
        return polar(0,3,48.95+1.13*r,t-1.178*offset/48.95,0)[:2]
    def stroke(v,lo,w,hi,breadth):
        p=point(v,lo); q=point(w,hi)
        linkbar(b,m,*p,*q,15.579,breadth*1.129,.091,0)
    for ch in letters:
        a=advance[ch]/2
        x=u+a
        if ch=='I':
            stroke(x,-1.71,x,1.68,.75)
        elif ch=='X':
            stroke(x-1.21,1.7,x+1.21,-1.71,.73)
            stroke(x+1.17,1.67,x-1.16,-1.71,.39)
        else:
            stroke(x-1.27,1.73,x+.15,-1.72,.82)
            stroke(x+1.23,1.73,x-.1,-1.72,.34)
        stroke(x-a*.82,1.75,x+a*.82,1.75,.34)
        stroke(x-a*.82,-1.74,x+a*.82,-1.74,.29)
        u+=2*a

def silver_dial(a,b):
    # Real apertures in the silver reveal the oxidised chapter ring below.
    x=0; y=3
    b.ring('brass',x,y,11,59.7,14.35,2.66,.42,96)
    b.ring('black',x,y,13.59,58,11.8,.5,.18,96)
    b.ring('nickel',x,y,14.03,58.74,3.32,1.42,.18,96)
    b.ring('nickel',x,y,14.03,51.48,5.31,1.42,.18,96)
    for j,roman in enumerate(('XII','I','II','III','IV','V','VI','VII','VIII','IX','X','XI')):
        t=pi/2-tau*j/12
        u,v,_=polar(x,y,53.45,t,0)
        # Punch through each 30 degree sector, sharing the radial seams.
        outer=[]; bore=[]
        for i in range(24):
            angle=i*tau/24
            c=cos(angle); sn=sin(angle); f=1/max(abs(c),abs(sn))
            radius=53.45+1.97*c*f
            outer.append(polar(x,y,radius,t+sn*f*pi/12,0)[:2])
            bore.append(polar(u,v,1.54,t+angle,0)[:2])
        for q in range(24):
            b.slab('nickel',[outer[q-1],outer[q],bore[q],bore[q-1]],14.07,1.38)
        b.ring('gilt',u,v,15.36,1.93,.45,.32,.13,16)
        roman_hour(b,roman,t)
    for j in range(60):
        t=tau*j/60
        u,v,_=polar(x,y,57.04,t,0)
        b.bar('ink',u,v,15.52,2.02,.58 if j%5==0 else .35,.06,t)
    b.ring('gilt',0,3,15.15,59.1,.54,.58,.16,96)
    b.ring('gilt',0,3,15.12,46.86,.67,.58,.16,96)

def dials(a,k):
    b=Batch()
    if not k:
        scale_arc(a,b)
        regulator_detail(b)
    else:
        silver_dial(a,b)
        silver_detail(b)
    for j,(x,y,r) in enumerate(DIALS[k]):
        b.turn('brass',x,y,10.9,[(r-.8,0),(r-.8,2.4),(r,3),(r,5.6),(r-.53,6.2)],56)
        dark=k==1 and j==1
        b.disk('blued' if dark else 'parchment' if k else 'ivory',x,y,16.66,r-1.26,1,.38,48)
        b.ring('gilt',x,y,16.86,r-.44,1,.99,.24,56)
        b.ring('bronze',x,y,17.67,r*.853,.19,.1,0,44)
        marks(b,x,y,17.78,r*.84,60 if r>15 else 30,m='ivory' if dark else 'black')
        register_detail(b,k,j,x,y,r)
        for n in range(6):
            t=pi/2-n*tau/6
            u,v,_=polar(x,y,r*.608,t,0)
            label(a,str((n or 6)*(2 if j else 10)),u,v,17.8,r*.267,('gilt' if n==0 else 'ivory') if dark else ('carmine' if n==0 else 'ink'),condensed=.93)
        b.ring('brass',x,y,17.71,r*.433,.16,.087,0,32)
        for idx in range(2-j):
            h=Batch()
            length=r*(.765 if idx==0 else .49)
            m='palegold' if dark else ('red' if idx==0 and not j else 'blued')
            h.slab(m,[(0,length*1.065),(.96,length*.65),(.48,2),(.52,-3),
                      (-.52,-3),(-.48,2),(-.96,.65*length)],0,.56,.09,'brass' if j else None)
            h.bar('gilt' if not dark else 'ivory',0,length*.451,.56,.243,length*.57,.058)
            h.disk(m,0,length*.666,.55,.851,.087,0,11)
            h.ring(m,0,-3.1,.01,1.25,.6,.51,.11,14)
            h.disk('gilt',0,0,0,1.72,.93,.16,16)
            screw(h,0,0,.89,1)
            beat(h.finish('hand',a,(x,y,18+idx*1.6)),k,'index',
                 -tau*PERIOD[k]*.5/(24*(60 if idx==0 and j==0 else (3600 if idx else 12))),
                 [[-1.11,1.43],[2.4,0]][j][idx]+k)
    b.finish('regulator faces',a)

def pillars(a,k):
    b=Batch()
    for i in range(N_PILLARS):
        x,y=([(-51,-54),(51,-54),(-51,25),(51,25)],
             [(-37,-36),(37,-36),(-37,42),(37,42)])[k][i]
        d=16.43 if k else 16
        b.turn('antique' if i in (1,2) else 'brass',x,y,-21,[(4.6,0),(6,1.2),(6,2.5),(5,3.3),(5,5),(4,6),
                    (3.4,8),(2.89,11),(3.2,19),(4.1,24),(4.5,25),(4.5,26),
                    (3.87,27),(4.17,30),(4.17,33),(5.4,34),(5.4,d+20),(4.48,d+21)],20,
                    trim={1:'gilt',5:'rose',7:'bronze',8:'bronze',10:'gilt',16:'gilt'})
        b.disk('bronze',x,y,d-.2,3.61,.69,.16,20)
        screw(b,x,y,d+.39,2.56,'ox' if i==2 else 'blue',i==1)
    b.finish('turned pillars',a)

def feet(a,k):
    for x in ((-50,50) if not k else (-37,37)):
        for z in (-16,10):
            b=Batch()
            bottom=(22-95-sin(radians(LEAN[k]))*z)/cos(radians(LEAN[k]))
            mid=(-58 if not k else -39)
            b.turn('bronze',0,0,0,[(8,bottom-2.3),(8.61,bottom+2.4),(8,bottom+3),
                     (6.7,bottom+3.5),(5.38,bottom+5),(4.18,bottom+8),
                     (4.5,mid-2.6),(6,mid-1),(6,mid+1),(5,mid+2),(5,mid+4)],27,
                     trim={2:'gilt',3:'brass',6:'steel' if k else 'brass',7:'gilt',9:'gilt'})
            if z>0 and ((x>0) != bool(k)):
                b.turn('nickel' if k else 'steel',0,0,bottom,[(8.38,-1.34),(8.91,.32),(8.96,1.62),
                    (8.79,2.42),(8.07,3.15),(6.17,4.19),(5.4,5.32)],28,trim={2:'silver',3:'ox',5:'gilt'})
                b.ring('blue',0,0,bottom+.43,9,.32,.78,.12,26)
            b.ring('gilt',0,0,bottom+6,5.8,1.43,.87,.17,24)
            if k:
                b.turn('antique' if x<0 else 'brass',0,0,mid-15,[(5.2,0),(5.74,.7),(5.5,1.77),
                       (5,2.41),(5.4,3.21),(5.7,4.23),(5,5.59),(4,6)],24)
                b.ring('blue',0,0,bottom+9,4.67,.62,2.38,.16,20)
            b.finish('test feet',a,(x,0,z),(-pi/2,0,0))

def frames(a,k):
    for side,z in enumerate((-19,8)):
        b=Batch()
        m='brass' if side else 'bronze'
        if not k:
            for sign in [-1,1]:
                b.bar(m,sign*51,-15,z,6.2,83,3,0,.43,'gilt')
                b.bar('bronze',sign*51,-15,z+2.97,2.7,70,.26,0,.09,'gilt')
                b.bar(m,sign*35,31,z,37,5,3,sign*.48,.36,'gilt')
                b.bar(m,sign*33,-42,z,43,5,3,-sign*.55,.32,'gilt')
                b.ring(m,sign*35,-40,z,14,4.2,3,.37,32)
                b.ring(m,sign*35,24,z,17,4.64,3,.41,28)
            b.bar(m,0,-56,z,108,7,3,0,.52,'gilt')
            b.bar('bronze',0,-56,z+2.96,89,2,.37,0,.13,'gilt')
            b.ring(m,0,25,z,54,5,3,.33,54,start=0,span=pi)
            b.ring('gilt',0,25,z+2.98,53.27,1.16,.49,.18,54,start=0,span=pi)
            b.bar(m,0,9,z,103,4.3,3,.12,.41,'gilt')
        else:
            b.ring(m,0,3,z,57.8,7.46,3,.47,88)
            b.ring(m,0,3,z,25,4.3,3,.36,56)
            for j in range(6):
                t=j*pi/3+.19
                u,v,_=polar(0,3,37,t,z)
                b.bar(m,u,v,z,34,4.26,3,t,.34,'gilt')
            for sign in [-1,1]:
                b.ring(m,sign*25,23,z,14,4.2,3,.37,32)
        # Every front jewel is seated on a continuous web.
        for i,(x,y,*_) in enumerate(TRAINS[k]):
            if not side: continue
            u,v=TRAINS[k][i-1][:2]
            if i==0 and not k: u,v=-51,-54
            if i==1 and not k: u,v=51,-54
            linkbar(b,m,x,y,u,v,z+.04,3.86,2.92,.31,'gilt')
        if side:
            b.bar('brass',-7 if not k else 9,25 if not k else -15,z+.11,76,5.47,2.78,.08,.29,'gilt')
        b.finish('pierced plate',a)
    pillars(a,k)
    feet(a,k)
    # Two additional columns flank the open carriage, grooved and waisted.
    if not k:
        for sign in (-1,1):
            b=Batch()
            b.turn('antique' if sign<0 else 'brass',0,0,0,[(4.8,0),(5.4,1),(5.4,3),(4.9,4),(4.7,6),
                      (5,7),(5,8),(4,9),(3.7,14),(3.01,40),(3.4,51),(4.08,55),
                      (5.24,56),(5.24,57),(4.75,59),(5.23,60),(5.23,61),(4.57,63),(4.81,65),(5.5,66),(5,67)],
                  24,trim={3:'gilt',6:'gilt',7:'bronze',9:'steel',10:'steel',11:'steel',13:'gilt',19:'gilt'})
            for h in (11.4,16,49,53):
                b.ring('gilt',0,0,h,4.21,.94,.87,.17,22)
            b.finish('colonnette',a,(sign*55,-48,7),(-pi/2,0,0))
            # Sleeved brackets joining the pilaster ends to the front plate.
            c=Batch()
            for y in (-50.65,21.57):
                c.bar('bronze',sign*54.1,y,3.6,10.17,5.98,8.3,0,.66,'gilt')
                c.bar('brass',sign*54.1,y,11.8,9.84,3.88,.65,0,.26)
                c.disk('steel',sign*56.32,y,12.38,1.23,.61,.15,14)
                c.bar('black',sign*56.32,y,12.99,1.84,.37,.081,sign*.43)
            c.finish('pilaster sockets',a)

def adjusters(a,k):
    b=Batch()
    positions=([(-51,-17,3.56),(51,-13,4.44),(22,-56,3.4),(-18,-56,3.6)],
               [(-52.2,17,3.59),(52.2,17,3.54),(-14,-49.2,3.56)])[k]
    for j,(x,y,r) in enumerate(positions):
        b.disk('bronze',x,y,9,r*.83,7.8,.43,19)
        mill(b,x,y,16,r,3.93,'gilt' if j%2 else 'silver',20)
        b.disk('brass',x,y,19.83,r*.73,.87,.23,18)
        screw(b,x,y,20.59,r*.48,'ox' if j==2 else 'blue')
    b.finish('milled adjusters',a)


def click_action(ob,k,lever):
    # Return of the spring click follows the short, slightly recoiling step of the count wheel.
    tooth=tau/TRAINS[k][-1][3]
    def key(f,rotation):
        ob.rotation_euler.z=rotation
        ob.keyframe_insert('rotation_euler',index=2,frame=f)
    for j in range(-1,ceil(126/PERIOD[k])+1):
        t=j*PERIOD[k]+IMPULSE[k]+PERIOD[k]*.5
        if lever:
            for delta,v in [(-1.95,0),(-.87,-.274),(.66,-.271),(1.88,.008),(2.55,0)]:
                key(t+delta,v)
        else:
            theta=(pi/2 if not k else -pi/2)+tooth*(.41+.575*k-j)
            for delta,v in [(-.86,0),(.55,1.047),(1.56,1)]:
                key(t+delta,theta-v*tooth)
    for fc in ob.animation_data.action.fcurves:
        for p in fc.keyframe_points: p.interpolation='LINEAR'

def count_click(a,k):
    x,y=(9,-19.8) if not k else (-6.19,19.13)
    sign=1 if k else -1
    u,v=(-12,-5.35) if not k else (10.21,5.37)
    b=Batch()
    outline=[(-2,0),(-1,-2),(4.5,-.6),(9,2.4),(11,2.2),(13.1,4.2),
             (11.3,6.49),(9.4,5.42),(9,4.3),(4,1.92),(.7,1.56)]
    b.slab('blue',[(sign*xx,sign*yy) for xx,yy in outline],0,1.85,.32,'silver')
    b.disk('gilt',u,v,-2.26,1.33,4.26,.29,16)
    b.disk('ruby',u,v,1.94,1.22,.8,.2,16)
    b.disk('steel',0,0,-.3,3.75,2.42,.35,18)
    lever=b.finish('jumping click',a,(x,y,16.26))
    click_action(lever,k,True)
    b=Batch()
    b.disk('brass',x,y,8.23,3.6,7.74,.45,20)
    b.disk('gilt',x,y,18.45,2.73,.87,.23,20)
    screw(b,x,y,19.24,1.91,'blue')
    # Blued steel leaf with a brass keeper at its root.
    xx=x-sign*2.15; yy=y+sign*9
    if k: xx,yy=-13.72,33.48
    b.disk('brass',xx,yy,8.18,2.71,10.35,.4,18)
    b.wire('steel',[(xx,yy,18.4),(x+sign*2,y+sign*6.5,18.12),
                     (x+sign*5,y+sign*3.3,18),(x+sign*7.55,y+sign*3.4,17.91)],.46,7)
    screw(b,xx,yy,18.49,1.92,'silver')
    b.finish('click return',a)

def rosette(a,k):
    # A recessed cutaway spring seat. The matte, radially fluted recess makes the swing readable.
    x,y,r,d=BALANCE[k]
    b=Batch()
    b.ring('bronze',x,y,13.66,.701*r,.119*r,1.27,.23,68)
    b.ring('gilt',x,y,14.77,.665*r,.59,.36,.1,68)
    b.ring('satin' if not k else 'blue',x,y,14.28,.37*r,.26*r,.84,.14,48)
    for i in range(6):
        t=tau*i/6+.17
        u,v,_=polar(x,y,r*.46,t,0)
        b.bar('brass' if not k else 'blue',u,v,14.33,.34*r,3.46,.87,t,.24,'brass')
        u,v,_=polar(x,y,r*.583,t,0)
        b.disk('brass',u,v,14.59,1.81,.69,.14,16)
        b.disk('blue',u,v,15.19,1.03,.32,.12,12)
    for i in range(78):
        t=tau*i/78
        u,v,_=polar(x,y,r*.27,t,0)
        b.bar('blue' if i%3 else 'brass',u,v,15.139,r*.143,.178,.071,t+.54)
    b.finish('fluted spring seat',a)

def engraved_plate(a,k):
    # Fine scroll cuts in the foot rail and sanded silver face.
    b=Batch()
    if not k:
        for sign in [-1,1]:
            for center in [8,32]:
                for s in (-1,1):
                    pts=[]
                    for j in range(24):
                        t=(j/23)*pi*2.24
                        r=1.12-.85*j/23
                        pts.append((sign*(center+1.66*s+3.56*r*cos(t)), -56+s*r*sin(t),11.38))
                    b.wire('gilt',pts,.144,4)
        for x in (-51,51):
            for y in (-32,3):
                b.ring('gilt',x,y,11.31,1.66,.33,.14,0,12)
                b.disk('blue',x,y,11.32,.69,.32,.11,10)
    else:
        for r in (47.4,50.78,55.9,58.13):
            b.ring('steel',0,3,15.461,r,.174,.05,0,96)
        for j in range(12):
            t=(j+.5)*tau/12
            # Guilloche crosses between the sinks.
            for q in (-1,1):
                pts=[]
                for i in range(19):
                    u=i/18
                    pts.append(polar(0,3,53.42+q*.98*sin(u*pi*2),t+.37*(u-.5),15.49))
                b.wire('blued',pts,.159,4)
    b.finish('burin work',a)

def movement(a,k):
    """One independent test rig. k=0 carriage regulator, k=1 round counter."""
    frames(a,k)
    train(a,k)
    balance(a,k)
    dials(a,k)
    adjusters(a,k)
    rosette(a,k)
    count_click(a,k)
    engraved_plate(a,k)
    if k: centre_seconds(a,k)
    else:
        reference_thermometer(a)
        winding_square(a)
# The repair slips and bench sundries use mm relative to the inlaid mat.
def label(parent,words,x,y,z,size,m='black',angle=0,slant=0,condensed=.93,tag='print'):
    data=bpy.data.curves.new(N+tag,'FONT')
    data.body=words
    data.size=size; data.align_x='CENTER'; data.align_y='CENTER'
    data.resolution_u=3; data.shear=slant
    data.materials.append(M[m])
    ob=link(tag,data,parent,(x,y,z),(0,0,angle))
    ob.scale.x=condensed
    return ob

def auxiliaries():
    surface('level',(.21,.362,.046),.2,.114,.31)
    surface('pith',(.793,.775,.458),.09,.14,.21)
    surface('vellum',(.77,.624,.41),0,.77,.34)
    surface('celadon',(.282,.41,.361),0,.72,.48)
    surface('oldblue',(.267,.362,.411),0,.673,.46)
    surface('stamp',(.14,.063,.128),.12,.58,.44).node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.66
    surface('ochre',(.524,.213,.031),.056,.387,.44)
    surface('cedar',(.619,.341,.151),0,.62,.46,True)
    surface('carmine',(.48,.069,.046),.04,.48,.28)
    surface('ink',(.038,.050,.087),.11,.48,.26)
    surface('graphite',(.099,.079,.075),.16,.58,.33)
    surface('buff',(.53,.28,.115),0,.64,.36)
    surface('claret',(.19,.018,.03),.21,.3,.24)
    surface('lacquer',(.046,.118,.134),.38,.26,.33)
    surface('cork',(.31,.145,.052),0,.62,.8)
    surface('cord',(.323,.196,.101),0,.76,.48)
    surface('wick',(.62,.533,.388),0,.79,.58)
    surface('oil',(.285,.079,.009),.21,.13,.42)
    surface('cobalt',(.027,.074,.217),.26,.126,.32)
    surface('brush',(.179,.068,.019),0,.51,.56)
    surface('bottle',(.074,.154,.112),.17,.135,.26)
    surface('honey',(.091,.028,.005),.14,.147,.37)
    surface('parchment',(.76,.703,.54),.024,.63,.32)
    surface('tape',(.71,.491,.19),.14,.36,.49).node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.59
    surface('dust',(.245,.176,.112),0,.85,.5)
    glass('blown',1.65,1.0,.051)

def mill(b,x,y,z,r,h,m='gilt',n=30):
    b.disk(m,x,y,z,r-.16,h,.18,n)
    for i in range(n):
        a=i*tau/n
        u,v,_=polar(x,y,r-.13,a,0)
        b.bar(m,u,v,z+.2,.44,.62*r*tau/n,h-.4,a,.09)

def bottle_details(a,b,i,r,h,z,half):
    # Oil creep from a leaky stopper follows one side of the wall.
    if i!=1:
        t0=-2.27 if not i else -.48
        for j in range(3):
            t=t0+.073*j
            w=(.25,.72,.47)[j]
            b.wire('oilstain',[polar(0,0,r*rr+.45,t+sin(5*rr)*.06,h*hh) for rr,hh in [
                (.491,.919),(.488,.873),(.542,.831),(.634,.796),(.869,.697),
                (.94,.681),(.985,.658),(.998,.63),(.998,.59)]],w,5)
            b.ring('oilstain',0,0,z+half-5.9+j,r+1.01,.16,6-j,.05,8,start=t-.035,span=.066)
    if not i:
        # Embossed shoulder. A bit of red sealing wax has come off with the old cord.
        for s in [-1,1]:
            t=-pi/2+s*.98
            b.wire('bronze',[polar(0,0,r*rr+.36,t+.24*sin(j*.54),h*hh) for j,(rr,hh) in enumerate([
                (.996,.618),(.993,.641),(.962,.671),(.859,.699),(.735,.745),(.625,.802)])],.33,6)
        b.turn('claret',0,0,h,[(7.61,7.32),(8.69,8.34),(8.96,10.22),(8.1,10.98),(5.51,11.42)],44,
            warp=lambda t,rr,H,j:(rr+.45*cos(5*t+j*.29)+.29*cos(11*t),H+.34*sin(t*7)))
        b.ring('carmine',0,0,h+11.28,5.34,.61,.49,.21,26)
        b.disk('claret',0,0,h+11.1,5.2,.51,.23,26)
        b.bar('carmine',0,0,h+11.52,5.28,.59,.32,.34,.12)
        b.bar('carmine',0,0,h+11.52,5.28,.59,.32,.34+pi/2,.12)
        b.wire('claret',[(3,-7.7,h+8.9),(3.85,-8.1,h+5.6),(4.3,-8.6,h+4.3),(4.26,-8.68,h+1.76)],1.38,8)
        # Frayed twine bunched up under the retaining lip.
        for j in range(3):
            pts=[polar(0,0,r*.482+.83+.22*sin(j+t*.51),tau*t/48,h*.86+j*1.1+.58*cos(t*tau/48+.47*j)) for t in range(49)]
            b.wire('cord' if j!=1 else 'wick',pts,.646,6)
        for j in [-1,1]:
            b.wire('cord',[(-7,-6,h*.88),(-8,-8.17,h*.891),(-11,-8*h/63,h*.86),(-13,-6.51+j*2,h*.801),
                         (-14.8,-6+j*3,h*.754),(-18,-9+j*4,h*.71)],.65,6)
        for j in range(6):
            b.wire('buff',[(-18,-5,h*.71),(-18.72+j*.17,-4+hypot(j*.55,.71),h*.67+j*.27)],.16,4)
    if i==1:
        # Flaked shellac on the cap, pinhead oil stickers.
        b.ring('gilt',0,0,h+5.71,r*.64,.92,.62,.2,26)
        for j in range(6):
            t=R.uniform(-pi,0)
            b.ring('bronze',0,0,h+5.645,r*.648,.19,.74,.07,3,start=t,span=.13)
        for j in range(2):
            b.ring('blue',0,0,2.9+j*1.06,r+.48,.6,.53,.22,24)
    # Spotting, uneven border and old glue tide on the label.
    for j in range(31):
        t=R.uniform(-2.67,-.55)
        height=z+R.choice([-1,1])*R.uniform(half*.51,half*.925)
        width=R.uniform(.28,1.96)
        # Bleed spots have a broken rather than printed edge.
        rr=R.uniform(.016,.055)
        pts=[]
        for p in range(10):
            az=tau*p/10
            off=rr*cos(az)*(1+.19*sin(4*az+j))
            pts.append(polar(0,0,r+.953,t+off,height+width*sin(az)*(.44+.13*cos(5*az))))
        b.face('oilstain',b.verts(pts))
    if i==0:
        # Hairline double cartouche and decorative typesetter's rule.
        for side in (-1,1):
            t=-pi*.5+side*.904
            for j in range(3):
                b.ring('carmine',0,0,z-9+j,r+.954,.091,18-j*2,0,3,start=t+side*j*.062,span=.019)
            b.ring('carmine',0,0,z-3.31,r+.98,.062,.26,0,5,start=-pi/2+side*.42-.157,span=.314)
    # The back bottle has a small hanging stock tag.
    if i==2:
        b.wire('wick',[polar(0,0,.5*r,t*.14,h*.89+.54*sin(t*.14)) for t in range(46)],.51,6)
        b.wire('wick',[(8.66,-2.12,h*.89),(11,-6.64,h*.85),(16,-9,h*.74),(21.61,-13.23,29.04)],.48,6)
        q=link('neck label',None,a,(22,-14,20.4),(1.48,-.19,.35))
        f=Batch()
        f.slab('vellum',[(-7,-12),(7,-12),(7,8),(2,12),(-2,12),(-7,8)],0,.51,.11)
        f.ring('brass',0,8.56,.5,1.71,.84,.32,.12,16)
        f.disk('black',0,8.56,.53,.87,.14,.06,12)
        label(q,'PUR',0,2,.64,4.4,'ink')
        pencil(f,-3,-6,.63,'5',5.31)
        f.finish('hanging tag',q)
        loose_tag_motion(q)

def oil_traces(table):
    b=Batch()
    for i,(x,y,r,_,_) in enumerate(OIL_VIALS):
        b.ring('oilstain',x-1.3,y-.45,.025,r+1.62,3.44,.085,.03,36)
        b.ring('oilstain',x+2.51,y-1.3,.041,r+1.84,1.56,.059,.016,27,start=-2.82,span=2.65)
        for j in range(7):
            u,v,_=polar(x,y,r+R.uniform(2,11),R.uniform(-2.33,.12),0)
            b.disk('oilstain',u,v,.076,R.uniform(.45,1.57),.046,.01,9)
    for j in range(16):
        u,v=R.uniform(48,65),R.uniform(132,151)
        r=R.uniform(.24,1.21)
        b.turn('oil',u,v,0,[(r,.058),(.86*r,.21*r),(.4*r,.34*r)],10)
    b.finish('oil marks',table)

def vial(table,i,x,y,r,h,angle):
    body=('honey','cobalt','bottle')[i]
    a=link('huile '+str(i),None,table,(x,y,.02),(0,0,angle))
    b=Batch()
    shoulder=h*.68
    p=[(.86*r,0),(.944*r,.38),(.99*r,1.3),(r,2),(r,shoulder-3),(.982*r,shoulder-1.4),
       (.937*r,shoulder),(.866*r,shoulder+1.1),(.62*r,.8*h),(.51*r,.84*h),(.48*r,.86*h),
       (.48*r,.92*h),(.59*r,.933*h),(.61*r,.97*h),(.57*r,h),(.34*r,h),(.33*r,h-4)]
    # Slightly fluted cobalt glass, a rounded lip and an uneven hand-blown shoulder.
    n=(48,48,40)[i]
    def ripple(t,rr,z,j):
        if i==1:
            return rr*(1-.012*(.55-.55*cos(12*t))*(1 if z<h*.86 else .11)),z
        return rr+.065*cos(t*9+.015*z)+.043*sin(5*t),z+.046*sin(t*7) if z>1 else z
    b.turn(body,0,0,0,p,n,warp=ripple)
    b.turn('blown',0,0,0,[(rr+.39,z+.3) for rr,z in p],n,warp=ripple)
    b.ring('oil',0,0,2,r+.16,1,2.3,.3,n)
    b.turn('cork',0,0,h-.48,[(r*.38,0),(r*.45,1),(r*.47,6.3),(r*.41,7)],24)
    if i==0:
        b.turn('ebony',0,0,h,[(9,.8),(9.6,1.7),(9,3.1),(6,4),(6,6),(8,7),(8,9),(7,10)],36)
        b.ring('brass',0,0,h+7.6,8.2,1,1,.22,32)
    if i==1:
        mill(b,0,0,h+.12,r*.63,7.48,'bronze',26)
        b.disk('carmine',0,0,h+7.5,r*.47,.57,.18,24)
        b.disk('silver',0,0,h+7.97,r*.19,.72,.18,16)
    if i==2:
        b.turn('bottle',0,0,h,[(r*.4,.43),(r*.48,2),(r*.39,4),(r*.29,7),(r*.34,8),(r*.52,10),(r*.56,14),(r*.35,16)],32)
        b.turn('blown',0,0,h,[(r*.28,6),(r*.37,8),(r*.55,10),(r*.59,14),(r*.37,16)],32)
    # Hand pasted stocks, their separate border inks, and front legend.
    z=shoulder*.51
    half=min(r*.79,shoulder*.37)
    mat=('vellum','parchment','buff')[i]
    stripe=('carmine','ink','ox')[i]
    start=-pi/2-1.47+i*.13
    span=2.99-i*.16
    b.ring(mat,0,0,z-half,r+.87,.42,half*2,.076,30,start=start,span=span)
    for side in (-1,1):
        for ht,th in [(half-1.38,.57),(half-2.45,.23)]:
            b.ring(stripe,0,0,z+side*ht,r+.94,.12,th,0,32,start=start+.08,span=span-.15)
    legend=link('legend',None,a,(0,0,z),(pi/2,0,0))
    # Wrap the larger lettering around the curvature.
    word=('HUILE','EXTRA','LAV.')[i]
    for j,ch in enumerate(word):
        t=(j-(len(word)-1)*.5)*.227
        ob=label(legend,ch,(r+1)*sin(t),1.4,(r+1)*cos(t),r*.346,stripe)
        ob.rotation_euler.y=t
    ob=label(legend,('N°  3','17','B')[i],0,-3.5,r+1.08,4.73,'ink',slant=.11)
    if i==0:
        for j,ch in enumerate('HORLOGERIE'):
            t=(j-4.5)*.094
            lab=label(legend,ch,(r+1)*sin(t),7.21,(r+1)*cos(t),2.96,'ink')
            lab.rotation_euler.y=t
        label(legend,'FINE',0,-8.4,r+1.1,3.32,'carmine',condensed=.97)
    bottle_details(a,b,i,r,h,z,half)
    phial_finish(a,b,i,r,h)
    b.finish('oil phial',a)

def shavings(b,x,y,z,amount,reach):
    for i in range(amount):
        t=R.random()*tau
        a=R.uniform(-.7,.7); u,v,_=polar(x,y,reach*R.random(),t,0)
        b.wire(R.choice(('gilt','rose','silver','bronze')),[(u+.74*sin(t+j*.4),v+1.2*cos(t+j*.4),z+.08*j+.2*a) for j in range(6)],.146,4)

def cup(table,i,x,y,r,h):
    b=Batch()
    m=['bronze','orchard','lacquer'][i]
    p=[(r*.69,0),(r*.81,.4),(r*.84,1.1),(r*.84,1.8),(r*.76,2.4),
       (r*.89,h*.42),(r*.96,h*.56),(r,h-2.1),(r,h-.6),(r-.64,h),(r-2.12,h),
       (r-2.57,h-.9),(r-3,h*.56),(r-5,h*.42),(r*.52,2.76),(r*.12,2.75)]
    b.turn(m,x,y,0,p,52,trim={9:'brass',10:'gilt',11:'bronze'})
    b.ring('brass' if i!=2 else 'silver',x,y,h-3,r+.04,.4,.85,.09,52)
    shavings(b,x,y,3,18,r*.51)
    for j in range(13):
        a=R.uniform(0,tau); u,v,_=polar(x,y,R.uniform(1,r*.52),a,0)
        z=3+j*.32
        if i==0:
            b.ring(R.choice(['brass','silver','steel']),u,v,z,R.uniform(2,4.2),1.15,1,.1,15)
        elif i==1:
            screw(b,u,v,z+.3,R.uniform(1.33,2.12),R.choice(['steel','silver','blue']))
            b.disk('steel',u,v,z,1,.36,.1,12)
        else:
            b.rod('steel',(u,v,z),(u+6*cos(a),v+6*sin(a),z+1.47),.56,7)
            b.disk('rose',u,v,z,1.56,1.3,.11,12)
    b.finish('turned parts bowl',table,(0,0,10.1 if i==0 else 0))
    if i in (0,2): found_parts(table,i)

def centre_seconds(a,k):
    # A chronograph seconds hand crosses the narrow channel between the subsidiary registers.
    b=Batch()
    b.turn('bronze',0,3,13,[(2.69,0),(2.37,2),(1.44,3),(1.44,8.71),(2.72,9.25)],18)
    b.finish('centre pipe',a)
    h=Batch()
    h.slab('blue',[(0,-11),(-1.47,-8),(-1,0),(-.58,33),(0,38),(.58,33),(1,0),(1.47,-8)],0,.67,.15,'silver')
    h.ring('blue',0,37,0,3.29,1.29,.67,.14,26)
    h.ring('gilt',0,37,.58,2.64,.49,.21,.08,24)
    h.slab('red',[(0,56.8),(-1.34,39.85),(1.25,39.85)],0,.67,.14)
    h.bar('gilt',0,23,.68,.366,18.1,.092)
    h.bar('ivory',0,43,.68,.41,6.16,.092)
    h.disk('blue',0,0,.27,2.56,.89,.29,22)
    h.disk('gilt',0,0,.98,1.79,.72,.23,14)
    beat(h.finish('centre seconds',a,(0,3,21.74)),k,'index',-tau*PERIOD[k]*.5/(24*60),.284)

def found_parts(a,k):
    # The loose gears sit at different angles in the shallow bowls.
    b=Batch()
    if k==0:
        tooth_ring(b,'brass',11,30,1.14,star=False)
        for j in range(5):
            t=tau*j/5
            b.bar('brass',4.75*cos(t),4.75*sin(t),.15,8.2,1.2,.78,t,.15,'gilt')
        b.ring('brass',0,0,.09,2.35,1.46,1.47,.19,20)
        b.finish('loose five spoke',a,(-403,85,19.04),(.097,-.097,.42))
    else:
        tooth_ring(b,'silver',8,22,1.21,star=False)
        for j in range(7):
            t=tau*j/7
            b.bar('silver',3.28*cos(t),3.28*sin(t),.09,6.27,1.07,1.06,t,.15,'gilt')
        b.disk('gilt',0,0,0,1.9,2.65,.18,14)
        b.disk('steel',0,0,1.2,.64,4.22,.23,12)
        b.finish('loose seven spoke',a,(-380,31,8.02),(-.1,-.17,.49))

def pegblock(table):
    # Cherry punch block with a vacant socket and a collet propped on the short stake.
    a=link('stake block',None,table,(-411,158,0),(0,0,-1.668))
    b=Batch()
    b.bar('orchard',0,0,0,89,36,12,0,1.34,'chip')
    b.bar('ebony',0,0,1,89.3,36.3,1.5,0,.3)
    for x in [-39,39]:
        for y in [-14,14]:
            screw(b,x,y,11.99,1.55,'steel',True)
    for i in range(N_SOCKETS):
        x=-33+22*(i%4); y=-8 if i<4 else 8
        b.disk('black',x,y,11.8,6.43,.5,.12,20)
        b.ring('bronze',x,y,12,6.2,1.2,.8,.2,20)
        if i==EMPTY_SOCKET: continue
        h=[26,43,0,24,49,52,38,37][i]
        mat=['brass','steel','bronze','silver','steel','blue','steel','bronze'][i]
        b.turn(mat,x,y,12,[(4.2,0),(4.2,6),(3.7,7),(3.7,h-9),(3.84,h-8),(5,h-6.61),
                  (5,h-5),(4.6,h-4),(4.6,h-1),(4,h),(1.4,h),(1.28,h-2)],20,
                  trim={4:'silver',7:'silver',9:'brass' if i%2 else 'silver'})
        b.disk('black',x,y,12+h-1.5,1.27,1.4,.18,10)
        b.ring('silver',x,y,12+h-10,3.8,.6,.83,.08,20)
        if i==0:
            for j in range(5): b.ring('gilt',x,y,13+j*1.82,8.8-j*.5,3,1.64,.15,20)
        if i in (1,4,5,7):
            b.turn('steel',x,y,12+h-.04,[(2.87,0),(2.87,2.6),(2.38,3),
                   (2.18,4.8),(1.38,6.42),(1.07,9.7+.65*i),(.56,10.43+.65*i)],16,
                   trim={2:'silver',4:mat,6:'silver'})
            for j in range(i%4+1):
                b.ring('bronze',x,y,12+h-13-j*1.72,3.78,.62,.77,.19,18)
        if i in (3,5,6):
            mill(b,x,y,12+h-7,5.14,5.1,'steel' if i!=5 else 'brass',23)
        if i==6:
            b.ring('rose',x,y,26,4.47,1.2,3.53,.63,18)
        label(a,str(i+1),x-8.73,y,12.14,3.7,'buff',pi*.52)
    b.finish('boring stakes',a)

def key(table,i,x,y,rot,z):
    a=link('wind key',None,table,(x,y,z),(0,0,rot))
    b=Batch()
    m=['brass','rose','gilt','steel'][i]
    r=(8,9,7,7.8)[i]
    h=[28,32,23,22][i]
    if i in (0,2):
        for sign in (-1,1):
            b.ring(m,sign*r,-1,1.1,r+.7,2.54,3,.38,32)
            b.disk('bronze',sign*r*1.98,-1,1.2,2.1,2.8,.29,16)
        b.bar(m,0,-4,1.1,5,13,3,0,.43)
    else:
        b.ring(m,0,0,.74,r+1,2.58,3.72,.52,36)
        b.bar(m,0,-r-1,1.1,4.1,6,3,0,.3)
    b.disk('bronze',0,-8,.62,3.85,3.95,.57,20)
    screw(b,0,-8,4.43,2.29,'silver')
    if i in (0,2):
        for sign in (-1,1):
            b.ring('bronze',sign*r,-1,4.1,r-.28,.25,.084,.025,28)
            b.disk('gilt',sign*r*1.98,-1,4.02,1.45,.38,.16,16)
            b.bar('bronze',sign*r*1.98,-1,4.41,1.39,.31,.06,.33)
    else:
        b.ring('rose' if i==1 else 'silver',0,0,4.43,r-.29,.73,.16,.05,28)
    b.finish('pierced bow',a)
    b=Batch()
    b.turn(m,0,0,0,[(2.3,0),(3.1,.4),(3.1,1.3),(2.6,2.1),(2,3.12),
           (2,h-5),(2.84,h-4.13),(2.84,h-3),(2.6,h-2.6),(2.6,h-.46),(2.31,h),(1.8,h)],18)
    b.turn('black',0,0,h,[(1.72,-1),(1.73,.01)],4,flat=True)
    b.ring('silver',0,0,3.36,2.2,.44,.7,.1,16)
    for dz in [4.47,6.31,h-6.21]:
        b.ring('bronze',0,0,dz,2.135,.38,.67,.16,18)
    for j in range(16):
        x,y,_=polar(0,0,1.94,j*tau/16,0)
        b.disk('brass' if i%2 else 'gilt',x,y,7.53,.178,h-14.6,.083,6)
    b.ring('gilt',0,0,h-1.06,2.73,.59,.67,.18,18)
    b.finish('square sleeve',a,(0,-8,3.05),(pi/2,0,0))
    if i==0:
        b=Batch()
        pts=[(-12+9*sin(t*.76)+t*.13,4+3*cos(t)+t*1.11,.76+3.9*max(0,1-t/5)+.14*sin(t*3)) for t in [j*.15 for j in range(96)]]
        pts.extend([(-22+12*cos(t),19+6.3*sin(t),.75+.11*cos(4*t)) for t in [.47+j*.193 for j in range(24)]])
        b.wire('cord',pts,.5,7)
        b.wire('buff',[(x+.35*sin(j*1.67),y+.38*cos(j*1.67),z+.18) for j,(x,y,z) in enumerate(pts)],.148,4)
        for j in range(3):
            b.wire('buff',[(-14+j*.9,2,1),(-14+j*.9,3,4.86),(-14+j*.9,7,4.4),(-14+j*.9,8,1)],.52,6)
        b.finish('knot and tie',a)

def clasp(b,p,angle,m):
    # A little swivelling bolt ring with the sliding trigger visible.
    x=p.x+3.96*cos(angle); y=p.y+3.96*sin(angle)
    b.ring(m,x,y,.18,4.62,1.29,1.6,.34,28,start=angle+.47,span=tau-.78)
    b.ring('steel',x,y,.64,4.51,.89,.71,.18,10,start=angle-.49,span=1.15)
    u,v,z=polar(x,y,4.83,angle+.51,.62)
    b.bar(m,u,v,z,2.68,1.27,1.03,angle+.51,.21)
    b.disk('bronze',u,v,1.57,.55,.27,.08,11)
    b.disk('silver',u,v,1.78,.26,.19,.069,10)

def tbar(b,p):
    t=.12
    u,v,_=polar(p.x,p.y,4.38,-pi/2,0)
    b.rod('silver',(p.x,p.y,.9),(u,v,1.3),.85,10)
    b.rod('silver',polar(u,v,-9,t,1.4),polar(u,v,9,t,1.4),1.17,10)
    for s in (-1,1):
        for d in [6.72,8.34]:
            b.rod('gilt',polar(u,v,s*d,t,1.4),polar(u,v,s*(d+.61),t,1.4),1.39,10)
        x,y,z=polar(u,v,s*9.12,t,1.41)
        b.turn('silver',x,y,z,[(.46,-1.36),(1.22,-.65),(1.41,0),(1.2,.61),(.64,1.26)],12)


def chain(b,ctrl,m='brass',z=0):
    # Curved paths through the centres of alternating standing and lying links.
    pts=[]
    for j in range(len(ctrl)-1):
        a,c,d,e=[Vector((*ctrl[max(0,min(len(ctrl)-1,i))],0)) for i in (j-1,j,j+1,j+2)]
        for s in range(48):
            t=s/48
            p=.5*(2*c+(d-a)*t+(2*a-5*c+4*d-e)*t*t+(3*c-a-3*d+e)*t*t*t)
            if not pts or (p-pts[-1]).length>3.92: pts.append(p)
    for i,p in enumerate(pts):
        u=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        t=(1.25 if i%2 else -.18)+R.uniform(-.17,.17)
        v=Vector((-u.y*cos(t),u.x*cos(t),sin(t)))
        pos=p+Vector((0,0,z+.498+1.58*abs(sin(t))))
        # Repaired links and tarnish on the inside of the curves.
        tone = (('steel' if m=='silver' else 'bronze') if i%9==4 else
                ('rose' if m!='silver' else 'brass') if i%19==7 else m)
        b.wire(tone,[pos+u*(cos(j*tau/12)*2.67)+v*(sin(j*tau/12)*1.58) for j in range(13)],.49,5)
    p=pts[0]
    if m=='silver':
        if p.y>100: clasp(b,p,1.68,'silver')
        else: tbar(b,pts[-1])
    if m=='brass': clasp(b,p,-.98,'brass')
    b.ring('gilt',p.x,p.y,z+.12,3.67,1,1.56,.28,16)

def enamel_spare(table,i,x,y,r,z,angle):
    a=link('enamel rim',None,table,(x,y,z),(0,0,angle))
    b=Batch()
    if i==2:
        # Bridge two rings with their top edges in contact.
        a.rotation_euler.y=.0013
        a.location.z=5.213
    b.ring('bronze',0,0,0,r,5,1.4,.26,52)
    b.ring(['satin','ivory','lacquer','parchment','ivory'][i],0,0,1,r-.54,4.1,1.17,.27,52)
    b.ring('gilt',0,0,1.33,r,.54,.46,.12,52)
    marks(b,0,0,2.18,r-.93,60,m='black' if i!=2 else 'ivory')
    for j in range(12):
        t=pi/2-j*pi/6
        xj,yj,_=polar(0,0,r-3.61,t,0)
        if i in (1,2,4):
            label(a,str(j or 12),xj,yj,2.228,2.31,'ivory' if i==2 else ('carmine' if j==0 else 'black'),t-pi/2,.015,.84)
        else:
            b.bar('carmine' if j==0 else 'ink',xj,yj,2.19,1.38,.58,.16,t,.069)
    for t in [R.random()*tau for _ in range(3+i)]:
        b.ring('bronze',0,0,1.765,r,.47,.05,0,7,start=t,span=R.uniform(.2,.53))
    if i in (1,4):
        b.wire('bronze',[(4,r-1,2.2),(2.4,r-2,2.2),(2.62,r-3.53,2.2),(1.9,r-4.62,2.2)],.13,4)
    ring_age(b,i,r)
    b.finish('chipped enamel ring',a)

def clip(b,x,y,z,rot):
    path=[]
    for j in range(25):
        t=j*pi*.125
        r=2.48-j*.054
        xx=r*sin(t)
        yy=r*cos(t)+(5 if cos(t)>0 else -5)
        path.append((x+xx*cos(rot)-yy*sin(rot),y+xx*sin(rot)+yy*cos(rot),z+.36+.023*j))
    b.wire('silver',path,.36,5)

def ticket(table,i,xyz,angle,w,h,curl=0):
    a=link('folded ticket',None,table,xyz,(0,0,angle))
    b=Batch()
    m=['buff','celadon','vellum','parchment','buff','vellum','celadon','parchment','vellum'][i]
    b.bar(m,0,0,0,w,h,.36,0,.13)
    b.slab(m,[(-w*.49,h*.49),(w*.49,h*.49),(w*.49,-.13*h),(0,-.28*h),(-w*.49,-.11*h)],.35,.25,.08)
    b.bar(m,.4,h*.11,.59,w*.98,h*.74,.25,0,.09)
    b.bar('carmine',-w*.35,h*.128,.845,.39,h*.63,.034)
    for j in range(3):
        b.bar('graphite',.064*w,(.36-j*.181)*h,.845,.76*w,.17,.049)
    label(a,('R. MATHIEU','B. N° 8','VERRE','19 AVRIL','MONTRE','C. BOURG','A. FORT','RÉGLAGE','31   MAI')[i],0,h*.271,.914,h*.176,'ink',slant=.12)
    label(a,str(282+i*3),-w*.423,0,.91,4.54,'carmine',pi/2)
    if i in (2,4,7,8):
        pencil(b,-w*.27,-h*.003,.92,str(211+i*4)+' /  X',3.84)
        signature(b,-w*.086,-h*.145,.92,w*.31)
    if curl:
        last=None
        for j in range(13):
            t=j/12
            y=-.253*h-t*.239*h
            dz=curl*t*t*(1+.08*sin(4*t))
            row=b.verts([(-w*.49,y,.65+dz),(.49*w,y,.65+dz*.15),(.49*w,y,.87+dz*.15),(-w*.49,y,.87+dz)])
            if last: b.seam(m,last,row)
            last=row
        b.face(m,last)
    if i in (2,4,7): clip(b,w*.35,h*.4,.9,.07*i-.1)
    b.finish('letter fold',a)


# Pencil writing on small receipts. Single-line figures on a 6 x 10 grid.
DIGITS={
'0':[[(4,10),(2,9),(1,6),(1,2),(2,0),(4,0),(6,3),(6,8),(5,10),(3,10)]],
'1':[[(.5,7),(4,10),(3,0)]],
'2':[[(.2,7),(2,9),(4,10),(6,9),(6,7),(3,3),(0,0),(4,.5),(7,0)]],
'3':[[(1,9),(4,10),(6,9.5),(2,5),(4,6),(6,5),(6,3),(4,1),(1,0),(0,1)]],
'4':[[(4,10),(0,3.4),(7,4)],[(5,8),(4,0)]],
'5':[[(6,10),(2,10),(1,6),(4,6),(6,5),(6,3),(5,1),(3,0),(0,.6)]],
'6':[[(6,10),(4,9),(1,6),(0,3),(1,1),(3,0),(5,1),(6,4),(4,5.5),(1,5),(0,4)]],
'7':[[(0,10),(6,10),(2,0)],[(1,5),(6,5.4)]],
'8':[[(5,10),(2,9.6),(1,8),(2,6),(6,3),(5,1),(3,0),(1,.6),(0,2),(1,4),(5,7),(6,8),(5,10)]],
'9':[[(5,9),(4,10),(1,9),(0,7),(1,5),(4,5),(6,9),(5,5),(4,2),(2,0)]],
'+':[[(0,4),(6,4.3)],[(3.1,7.3),(2.8,1.2)]],
'-':[[(0,4.5),(6,5)]],
'/':[[(6,10),(.5,-1)]],
'h':[[(2,1),(3,9),(2,10),(1,8),(1,-1),(2,3),(4,5),(5,5),(5,1),(6,0),(8,1)]],
'X':[[(1,10),(6,0)],[(0,0),(6,10)]],
'C':[[(6,8),(5,10),(2,9),(0,5),(1,1),(3,0),(7,2)]],
'R':[[(1,9),(1,0)],[(0,8),(3,10),(6,9),(6,7),(2,5),(7,-1)]],
'P':[[(2,10),(1,-1)],[(0,8),(3,10),(5,10),(6,8),(6,7),(3,5),(1,5)]],
'.':[[(2,0),(3,.7)]]
}
def inkline(b,pts,z,m='graphite',width=.29):
    prev=None
    for j,(x,y) in enumerate(pts):
        u,v=pts[min(j+1,len(pts)-1)]
        a,c=pts[max(j-1,0)]
        t=atan2(v-c,u-a)
        w=width*R.uniform(.36,.62)
        v=b.verts([polar(x,y,w,t+pi/2,z),polar(x,y,w,t-pi/2,z)])
        if prev: b.seam(m,prev,v,False,False)
        prev=v

def pencil(b,x,y,z,txt,h,m='graphite',tilt=.02):
    for i,ch in enumerate(txt):
        if ch==' ':
            x+=.48*h;continue
        slant=R.uniform(.13,.34)
        h1=h*R.uniform(.88,1.12)*.1
        w1=h*R.uniform(.084,.118)
        y0=y+tilt*i*h+R.uniform(-.21,.21)
        for line in DIGITS[ch]:
            inkline(b,[(x+w1*(u+slant*v),y0+h1*v) for u,v in line],z,m,h*.087)
        x+=8.7*w1

def signature(b,x,y,z,w):
    pts=[(-2,3),(1,4),(4,5),(6,4),(7,3),(3,0),(1,-4),(0,-6),(-1,-5),(2,0),(6,3),(8,2),
         (7,0),(3,0),(6,1),(9,4),(10,5),(11,4),(9,0),(11,2),(10,0),(12,0),(14,2),(16,2),
         (14,0),(13,1),(16,2),(15,0),(18,2),(19,1),(16,-3),(15,-4),(16,-2),(21,3),(19,0),
         (21,1),(23,2),(27,5),(24,1),(23,-1),(24,0),(25,2),(28,1),(26,0),(27,0),(30,2)]
    inkline(b,[(x+t*w/30,y+.056*t+u*w/30) for t,u in pts],z,'ink',.31)
    inkline(b,[(x-1,y-1),(x+w*.46,y-.71),(x+w+5,y+.26)],z+.016,'ink',.32)

def pinned(table):
    # Two stocks pinned together on a freestanding brass spike.
    a=link('service spike',None,table,(-165,161,0),(0,0,.24))
    b=Batch()
    b.turn('ebony',0,0,0,[(12,0),(13,1),(13,3.22),(12,4.2),(9,5),(7,5.46),(6,7),(4,8),(3,9.6)],28)
    b.ring('rose',0,0,2.13,13.1,.81,.89,.19,28)
    b.turn('brass',0,0,9,[(2.82,0),(2.62,2),(1.53,3),(1.53,37),(3.78,38),(3.78,40),(2.66,42)],18)
    b.finish('service ticket holder',a)
    # Docket rotates through the pin, which stays fixed to the brass post.
    from mathutils import Euler
    orientation=Euler((1.32,.084,-.078))
    center=Vector((0,-6,35))+orientation.to_matrix() @ Vector((0,12,0))
    pin=link('service pin',None,a,center,orientation)
    pivot=link('paper pivot',None,pin,(0,0,0))
    q=link('held docket',None,pivot,(0,-12,0))
    for f,twist,tilt in [(-3,-.031,-.005),(17,-.019,.012),(29,-.033,.003),(38,.024,-.049),
                         (46,-.015,.019),(55,.006,-.023),(63,-.009,.007),(74,-.006,.011),
                         (85,.041,-.04),(96,-.013,.022),(108,.01,-.016),(120,.006,.005)]:
        pivot.rotation_euler.x=tilt
        pivot.rotation_euler.z=twist
        for idx in (0,2): pivot.keyframe_insert('rotation_euler',index=idx,frame=f)
    b=Batch()
    b.bar('buff',1,-.7,0,39,32,.53,-.04,.18)
    b.slab('celadon',[(-19,-16),(-19,14),(-16.5,16),(19,16),(19,-11.5),(18.29,-12),
            (18.7,-12.63),(15,-16)],.49,.31,.092)
    b.slab('oldblue',[(-17.1,-14.5),(-22.8,12),(14.5,18.8),(17.8,-12)],-.29,.4,.12)
    b.bar('carmine',-20,8,.15,3.01,.49,.15,.15)
    b.bar('ink',-20,6.59,.155,1.91,.23,.057,.15)
    state=R.getstate()
    docket_traces(b)
    R.setstate(state)
    b.bar('carmine',-13,-2,.82,.25,26,.06)
    for j in range(3): b.bar('ink',0,5-j*8,.82,34,.19,.046)
    label(q,'ESSAI',.65,8.1,.92,5.31,'ink',.014,condensed=1.14)
    pencil(b,-10,-1.74,.917,'21/X',4.8)
    pencil(b,-10.5,-9.82,.94,'+3',5.52,'carmine',.063)
    inkline(b,[(-10,-10.5),(-2,-10.94),(5,-10),(10,-9.3)],.96,'graphite')
    b.finish('pinned service note',q)
    b=Batch()
    b.disk('brass',0,12,-4.7,1.02,7,.17,14)
    b.turn('claret',0,12,1.65,[(1.8,0),(2.2,1.43),(1.76,2.93),(.8,3.5)],14)
    b.finish('pin head',pin,(0,-12,0))

def timing(table):
    a=link('timing log',None,table,(55,90,.02),(0,0,.14))
    b=Batch()
    b.bar('ebony',0,0,0,94,65,3.4,0,1.08,'chip')
    b.bar('buff',0,0,3.35,88,62,.5,-.028,.09)
    b.bar('parchment',0,0,3.78,87,61,.45,0,.11)
    for j in range(7): b.bar('lacquer',0,15-j*6,4.26,78,.18,.046)
    for x in [-33,-12,9,27,39]: b.bar('carmine',x,-3,4.26,.21,36,.046)
    label(a,'BULLETIN   DE   MARCHE',0,22.6,4.36,6.34,'ink',condensed=.96)
    label(a,'N°  084',-26,17.24,4.36,3.18,'carmine')
    label(a,'POSITIONS',30,17.29,4.38,2.81,'carmine')
    for i,(x,y) in enumerate([(-37,25),(37,23)]):
        b.disk('steel',x,y,4.28,.8,1.82,.2,12)
        b.turn('red' if not i else 'brass',x,y,5,[(1.2,0),(2.3,.6),(2.4,1.56),(1.6,2.6),(.65,2.92)],16)
    for j,row in enumerate([('18/X','6 h','+12','P'),('19/X','11 h','+7','R'),
                            ('20/X','9 h','+3','R'),('21/X','8 h','-2','C')]):
        for x,txt in zip([-30,-8,12,31],row):
            pencil(b,x+R.uniform(-.9,.63),9.9-j*6,4.33,txt,4.39,'graphite',R.uniform(-.025,.058))
    inkline(b,[(11,-6.5),(19,-5.53),(20,-6),(10,-8)],4.39,'carmine',.44)
    pencil(b,12,-13.64,4.358,'+1',4.3,'carmine')
    signature(b,-5,-24,4.342,26)
    for i in range(6):
        b.disk('oilstain',-27+R.uniform(-5,5),-17+R.uniform(-4,5),4.30,R.uniform(.43,2.17),.034,.0,14)
    b.ring('oilstain',-30,-18,4.315,10.42,.74,.066,.025,29,start=.14,span=pi*1.32)
    b.finish('rate sheet',a)
    pen(a)
    state=R.getstate()
    folded_log(a)
    R.setstate(state)

def pen(a):
    # An uncapped, marbled ebonite propelling pencil, the last few mm of lead exposed.
    q=link('propelling pencil',None,a,(35,1,8.22),(pi/2,0,.19))
    b=Batch()
    p=[(2.1,-31),(2.48,-30.45),(2.48,-28.54),(2.69,-28.42),(3.5,-27.9),(3.89,-27),
       (3.89,-23),(3.38,-22.3),(3.45,-21.2),(3.66,-20.4),(3.66,19.43),(3.16,22.37),(2.99,23.43)]
    b.turn('claret',0,0,0,p,24,trim={1:'silver',2:'silver',4:'gilt',5:'gilt',6:'bronze',7:'gilt',8:'gilt'})
    b.turn('silver',0,0,23.23,[(3,0),(3.16,.5),(2.87,1.7),(1.1,7.39),(.86,8.65)],24)
    b.disk('graphite',0,0,31.86,.49,2.36,.14,12)
    for i in [-19,-17.87,6,18.73,20.37]:
        b.ring('gilt',0,0,i,3.78,.51,.57,.15,24)
    for j in range(12):
        t=j*tau/12
        x,y,_=polar(0,0,3.61,t,0)
        b.disk('ebony',x,y,7,.16,10.48,0,6)
    b.wire('gilt',[(0,2.9,-22.71),(0,4.35,-21.84),(0,4.47,-17),(0,4.19,-8),(0,3.95,-6),(0,4.32,-5)],.65,8)
    b.finish('pencil and pocket clip',q)


def scratches(b,x,y,z,r,amount,metal='silver'):
    for j in range(amount):
        t=R.uniform(-pi,pi)
        rr=r*R.uniform(.42,.91)
        p=R.uniform(.19,.69)
        width=R.uniform(.039,.14)
        b.ring(metal if j%3 else 'bronze',x,y,z,rr,width,.021,0,5,start=t,span=p)

def old_repairs(root,k):
    # Isolated scars on the turned edges, dark grit under the rolled foot,
    # bright marks in the well made by a sliding winding key.
    b=Batch()
    for az in [-2.375,-1.06,-.43,-.14]:
        for j in range(10):
            t=az+R.uniform(-.16,.16)
            z=R.uniform(18.54,19.48)
            width=R.uniform(.06,.29); sweep=R.uniform(.013,.118)
            b.ring('chip' if j%4 else 'ebony',0,0,z,86.42,.27,width,0,7,start=t,span=sweep)
            if j%3==0:
                b.ring('ebony',0,0,z+.12,86.45,.19,.086,0,7,start=t,span=sweep*.75)
        for j in range(6):
            t=az+R.uniform(-.15,.15)
            b.ring('bronze' if j%2 else 'chip',0,0,13.99+R.uniform(-.06,.52),83.05,.16,
                   R.uniform(.096,.3),0,5,start=t,span=R.uniform(.023,.097))
    for x,y in ((21,-22),(-9,-43),(38,-28),(1,-21),(-25,-29)):
        for j in range(8):
            u=x+R.uniform(-9,9); v=y+R.uniform(-6,6)
            w=R.uniform(1.36,12)
            t=R.uniform(-.27,.16)
            b.bar('ebony' if j%2 else 'chip',u,v,22.034,w,R.uniform(.07,.22),.021,t)
            b.bar('chip',u,v+.12,22.032,w*.78,.09,.02,t)
    # A few brass swarf curls caught under the mechanism.
    for x,y in ((-11,-24),(40,-15),(-53,-8)):
        shavings(b,x,y,22.22,4,5)
    for j in range(82):
        t=R.gauss(-1.32,.63)
        u,v,_=polar(0,0,R.uniform(72.96,76.4),t,0)
        b.turn(R.choice(['dust','chip','ebony']),u,v,22,[(.42,0),(.16,R.uniform(.27,.55))],5,flat=True)
    for j in range(16):
        t=R.gauss(-1.71,.64)
        b.wire('wick' if j%4==0 else 'dust',[polar(0,0,75.1+.77*sin(n*.65+j),t+.008*n,22.28+.15*cos(n*1.4)) for n in range(8)],.175,4)
    b.finish('patina in the well',root)

def movement_wear(a,k):
    b=Batch()
    # Jeweller's file strokes in the champleve, a stained craze in the porcelain.
    for j,(x,y,r) in enumerate(DIALS[k]):
        t=R.uniform(-pi,pi)
        for rr in [r-1.02,r-.88,r-.76]:
            b.ring('bronze',x,y,17.855,rr,.146,.051,0,9,start=t,span=R.uniform(.12,.49))
        for ii in range(16):
            t=R.uniform(-pi,pi)
            u,v,_=polar(x,y,R.uniform(.3,.85)*r,t,0)
            b.disk('dust',u,v,17.68,R.uniform(.038,.177),.04,0,5)
        if not k and not j:
            b.wire('bronze',[(x+dx,y+dy,17.73) for dx,dy in
                            [(-13,-11),(-11.9,-9),(-12,-8.43),(-10.44,-7.72),(-9.87,-5.7)]],.085,4)
            b.wire('bronze',[(x-12.1,y-8.43,17.73),(x-12.4,y-7.4,17.73),(x-13.2,y-7,17.73)],.065,4)
    for i in range(N_PILLARS):
        x,y=([(-51,-54),(51,-54),(-51,25),(51,25)],
             [(-37,-36),(37,-36),(-37,42),(37,42)])[k][i]
        z=16.43 if k else 16
        scratches(b,x,y,z+.016,4.75,12)
        for j in range(4):
            t=R.uniform(-pi,pi)
            b.ring('ox' if j==0 else 'bronze',x,y,z+.018,4.42,.28,.065,0,9,start=t,span=.54)
    if not k:
        for i in range(13):
            x=R.uniform(-42,42)
            b.bar('bronze' if i%3 else 'gilt',x,-54.71+R.uniform(-.15,.87),11.029,R.uniform(.81,4.01),.117,.047,R.uniform(-.28,.16))
        for t in [.205,2.839,1.082]:
            for j in range(9):
                u,v,_=polar(-7,25,R.uniform(42,49),t+R.uniform(-.06,.06),0)
                b.disk('dust',u,v,15.69,R.uniform(.064,.265),.07,0,6)
        for q in range(4):
            # Copper cap screws at the extremities of the cast frame.
            x,y=[(-53,-46),(53,-46),(-55,13),(55,10)][q]
            b.disk('bronze',x,y,10,1.91,1.3,.24,15)
            screw(b,x,y,11.2,1.28,'silver')
    else:
        for j in range(48):
            t=R.uniform(0,tau)
            b.ring('steel' if j%2 else 'brass',0,3,15.48,R.uniform(47.4,57.7),R.uniform(.045,.12),.031,
                   0,7,start=t,span=R.uniform(.026,.186))
    b.finish('service scars',a)

def frayed_brush(table):
    # Fine squirrel-hair brush with a ringed nickel ferrule used to clean the train.
    a=link('dusting brush',None,table,(-8.24,142,3.428),(pi/2,0,.164))
    b=Batch()
    b.turn('lacquer',0,0,0,[(1.7,-46),(2.59,-45.7),(3.18,-44.68),(3.32,-42),(3.32,-17),(3.11,-4),
        (2.71,5),(2.29,14.1),(2.27,21.7)],23,trim={1:'ebony',3:'blue'})
    for z in [-40,-38.7,-29,-1.1,.43]:
        b.ring('gilt',0,0,z,3.42 if z<-2 else 3.08,.5,.68,.19,24)
    b.turn('silver',0,0,14,[(2.58,0),(2.79,.47),(2.79,1.84),(2.64,2.38),(2.67,8.6),
        (2.88,9.35),(2.88,10.3),(2.62,11.1),(2.67,14.94),(2.69,15.39)],22,
        trim={3:'steel',5:'brass',7:'steel'})
    b.turn('brush',0,0,29,[(2.49,0),(3.27,3.46),(3.19,6.1),(2.71,10.36),(.72,14.7)],20)
    for i in range(N_BRISTLES):
        angle=R.uniform(-pi,pi)
        h=R.uniform(11,17); w=R.uniform(1.03,2.53)
        free=R.uniform(.43,1.72)
        pts=[]
        for j in range(9):
            t=j/8
            rr=w*(1+.53*sin(pi*t))*(1-.43*t*t)
            pts.append((rr*cos(angle)+free*t*t,min(3.08,rr*sin(angle)+t*t),29+h*t))
        b.wire(R.choice(['brush','brush','bronze','buff','cord','ebony']),pts,R.uniform(.071,.163),4)
    b.finish('bristles and ferrule',a)

def bench_debris(a):
    b=Batch()
    for x,y,d in [(-195,17,9),(-130,61,8),(20,47,2),(-11,48,8),(-391,55,6),
                  (-158,68,5),(-389,109,3),(56,16,5),(-42,13,5)]:
        shavings(b,x,y,.28,7,d)
        for j in range(12):
            u=x+R.uniform(-d,d); v=y+R.uniform(-d,d)
            b.bar(R.choice(['dust','wick','bronze','gilt']),u,v,.015,R.uniform(.17,1.03),R.uniform(.18,.34),.18,R.uniform(-pi,pi),.056)
        for j in range(3):
            t=R.uniform(-pi,pi)
            xx=x+R.uniform(-d,d); yy=y+R.uniform(-d,d)
            b.wire('wick' if j==0 else 'cord',[(xx+.63*n*cos(t)+.62*sin(.68*n+j),yy+.46*n*sin(t),.27+.14*cos(n*1.3)) for n in range(7)],.105,4)
    b.finish('filings and lint',a)

def loose_tag_motion(obj):
    # Pivot at the top eyelet to preserve contact with the loop of cord.
    tag_pin=link('cord eyelet',None,obj.parent,(21.61,-13.23,29.04),(1.48,-.19,.35))
    obj.parent=tag_pin; obj.location=(0,-8.56,0); obj.rotation_euler=(0,0,0)
    for f,angle,twist in [(-10,.008,-.009),(15,.017,-.013),(29,-.024,.032),(37,.049,-.068),
                            (46,-.031,.042),(55,.016,-.022),(64,-.003,.009),(77,.027,-.03),
                            (85,-.063,.094),(98,.036,-.043),(109,-.012,.022),(126,.004,0)]:
        tag_pin.rotation_euler.y=-.19+angle
        tag_pin.rotation_euler.z=.35+twist
        tag_pin.keyframe_insert('rotation_euler',index=1,frame=f)
        tag_pin.keyframe_insert('rotation_euler',index=2,frame=f)

def bench():
    """Low dressing in the free strips of base.DOME_XY."""
    a=origin('in progress',(0,0,base.TOP))
    pegblock(a)
    for i,p in enumerate(PARTS_CUPS):
        cup(a,i,*p)
    for i,p in enumerate(OIL_VIALS):
        vial(a,i,*p)
    oil_traces(a)
    timing(a)
    pinned(a)
    for i,p in enumerate(TICKETS):
        ticket(a,i,*p)
    for i,p in enumerate(SPARE_RINGS):
        enamel_spare(a,i,*p)
    for i,p in enumerate(WIND_KEYS):
        key(a,i,*p)
    b=Batch()
    for i,path in enumerate(CHAINS): chain(b,path,['gilt','silver','brass','rose','silver','bronze'][i])
    for x,y,t in [(9,25,.22),(-9,72,-1.3),(-163,80,.6)]:
        clip(b,x,y,0,t)
    # Scatter into a few narrow spills without placing parts through a key.
    used=[]
    for j in range(N_SPILL):
        for trial in range(300):
            x,y=R.choice([(12,14),(-19,63),(-144,71),(57,13),(-392,53),(8,183)])
            x+=R.uniform(-10,10); y+=R.uniform(-4.85,4.85)
            if all(hypot(x-u,y-v)>4.95 for u,v in used): break
        used.append((x,y))
        if j%3==0:
            b.ring(R.choice(['gilt','silver','bronze']),x,y,.05,2.69,1.05,.76,.17,16)
        elif j%3==1:
            b.rod('steel',(x,y,.6),(x+R.uniform(-2.3,2.3),y+3.06,.6),.59,7)
            b.disk('brass',x,y,0,1.35,1.56,.25,12)
        else:
            screw(b,x,y,0,R.uniform(1.25,2.26),R.choice(['blue','ox','steel']))
    b.finish('links and spilled parts',a)
    frayed_brush(a)
    bench_debris(a)
    pencil_stub(a)
    salvage(a)

# Fittings left inside the glass during the rate test. Each well has its own
# random stream so adjusting a fitting doesn't change the phase of a gear.
def shop_fittings(root,k):
    global R
    old=R
    R=random.Random(SEED+211+k)
    a=link('well fittings',None,root,(0,0,22),(0,0,radians(YAW[k])))
    b=Batch()
    if not k:
        # A small spirit level, with a pale air bubble between the two
        # engraved lines. The brass case is cut away on the viewing side.
        b.slab('bronze',[(-35,-23),(-31,-27),(30,-27),(35,-22),(35,-18),
                         (30,-15),(-30,-15),(-35,-18)],-.03,2.3,.49,'gilt')
        b.bar('ox',0,-20.5,2.2,47,9,.63,0,.2)
        for side in (-1,1):
            x=30.7*side
            b.disk('brass',x,-21,2.1,4.32,2,.41,18)
            b.ring('gilt',x,-21,4,3.41,.62,.48,.12,16)
            screw(b,x,-21,4.09,2.53,'ox' if side==1 else 'blue',True)
            x=side*23
            b.bar('brass',x,-21,2,6.5,8.6,6.1,0,.7,'gilt')
        b.finish('level shoe',a)
        b=Batch()
        b.turn('level',0,0,-22,[(3.7,0),(4.21,3),(4.43,16),(4.43,28),(4.21,41),(3.7,44)],36)
        # A small clear meniscus below a convex highlight.
        b.turn('pith',-3.37,-2.33,.44,[(.33,-3.87),(.97,-3.18),(1.21,-1.83),
                (1.21,2.31),(.83,3.48),(.36,3.98)],13)
        for side in (-1,1):
            for t in [5,10,15]:
                b.ring('ink' if t==5 else 'brass',0,0,t*side-.27,4.57,.4,.54,0,24)
            b.turn('gilt',0,0,side*22.7,[(4.7,-3.16),(5.4,-2.48),(5.4,-1.34),(5.05,-.86),(5.05,1.12),
                    (5.6,1.68),(5.6,2.76),(5,3.19)],24,trim={2:'rose',4:'bronze'})
            b.ring('blue',0,0,22.76*side,5.23,.63,.55,0,24)
        b.finish('glass level',a,(0,-21,7),(0,pi/2,0))
        # Loose timing weights waiting to be put back onto the balance.
        b=Batch()
        for j,(x,y) in enumerate(((34,-36),(41,-33),(34,-43),(44,-41))):
            b.ring(('gilt','steel','rose','brass')[j],x,y,.02,3.81-j*.27,2-j*.24,2.12,.28,16)
        b.finish('trim weights',a)
        for x,y,t in [(34,-50,-.47),(55,-35,-1.94)]:
            loose_screw(a,x,y,t,1.71,7.3)
    else:
        # The removed mainspring, bound with cotton in its sprung state.
        b.turn('bronze',0,-15,0,[(19,.02),(21,.55),(21,1.07),(20.5,1.59),(17,1.59),(16,.72)],40,
               trim={3:'brass',4:'gilt'})
        for j in range(7):
            r=17.7-j*1.74
            b.ring('steel' if j!=4 else 'blue',0,-15,.81,r,.76,3.95+.26*cos(2*j),0,36,
                   trim={2:'nickel' if j%3 else 'brass'})
        for t in [1.07,4.36]:
            for dt in [-.036,.051]:
                b.wire('wick',[polar(0,-15,r,t+dt,z) for r,z in
                    [(3,1),(3,4.4),(4,5.51),(14,5.6),(17.75,5),(18.2,3),(18.45,1.3)]],.56,5)
        b.wire('blue',[polar(0,-15,18+i*.37,.85-.074*i,2.97) for i in range(25)],1.09,7)
        b.finish('spare spring wound down',a)
        # A double ended winding key lies askew in front of the spring.
        q=link('winder',None,a,(-43.5,-46.4,.14),(0,-.076,.49))
        b=Batch()
        for side in (-1,1):
            b.ring('brass',0,6*side,.89,7.25,2.94,3.58,.43,22,trim={3:'gilt'})
            b.ring('rose',0,6*side,4.39,6.51,.47,.19,0,20)
        b.bar('gilt',0,0,.88,12,4.42,3.61,0,.31,'brass')
        b.disk('bronze',0,0,4.29,2.69,.93,.23,18)
        screw(b,0,0,5.11,1.86,'blue')
        b.finish('bow of winder',q)
        b=Batch()
        b.turn('brass',0,0,0,[(2.12,0),(3.11,1),(3.11,3),(2.42,4),(2.42,9),
            (2.84,10),(2.84,11),(2.19,12),(2.19,18),(2.8,19),(2.8,22),(2.45,22.39)],16,
            trim={2:'gilt',5:'gilt',7:'gilt',10:'rose'})
        b.finish('barrel of winder',q,(3,0,3),(0,pi/2,0))
        for x,y,t in [(30,-35,-.74),(47,-22,1.2),(42,-32,-.32)]:
            loose_screw(a,x,y,t,2.2,8.1)
    # Tiny piles of dark, shed felt caught along the *visible* upper
    # ledge of the gasket, with a few longer lint fibres.
    b=Batch()
    for cluster in ((-1.2,-1.86,-.69,-2.35) if not k else (-1.66,-2.6,-.91)):
        for i in range(24):
            t=R.gauss(cluster,.074)
            r=R.uniform(73.9,77.45)
            x,y,_=polar(0,0,r,t,0)
            z=1.51 if r>=76.5 else .2
            w=R.uniform(.21,.87)
            b.turn(R.choice(['dust','dust','chip','wick']),x,y,z,[(w,-.16),(.42*w,w*.73)],4,flat=True)
        for i in range(3):
            b.wire('wick' if not i else 'dust',[polar(0,0,76.91+1.37*sin(i+n*.79),
                      cluster+.017*n+.027*i,1.6+.33*cos(.5*n)) for n in range(10)],.142,4)
    b.finish('lint in felt',a)
    R=old

def loose_screw(parent,x,y,t,r,length):
    # The head and the last thread both have weight on the work surface.
    b=Batch()
    b.disk('steel',0,0,0,r*.418,length,.15,10)
    b.disk('brass',0,0,length-.24,r,.72,.19,14)
    screw(b,0,0,length+.42,r,R.choice(['blue','ox','silver']))
    b.wire('silver',[polar(0,0,.44*r,i*tau/8,.37+i*length/89) for i in range(64)],.22,4)
    b.finish('threaded screw',parent,(x,y,r*.44+.19),(0,pi/2-.55*r/length,t))


def shoulder_dust(tree,texcoord,reflection,shader,out):
    """A thin, intermittent veil where dust can settle on the convex shoulder.
    Incoming rays still see the clean cylinder below it at full transmission."""
    n=tree.nodes.new
    wire=tree.links.new
    xyz=n('ShaderNodeSeparateXYZ'); xyz.location=(-1070,-785)
    wire(texcoord.outputs['Object'],xyz.inputs[0])
    depth=n('ShaderNodeMapRange'); depth.location=(-830,-725)
    depth.interpolation_type='SMOOTHERSTEP'
    for i,v in enumerate((132,185,0,1)):
        depth.inputs[i+1].default_value=v
    wire(xyz.outputs['Z'],depth.inputs[0])
    grain=n('ShaderNodeTexNoise'); grain.location=(-1050,-1000)
    grain.inputs['Scale'].default_value=1.47
    grain.inputs['Detail'].default_value=3.1
    wire(texcoord.outputs['Object'],grain.inputs[0])
    dust=n('ShaderNodeMapRange'); dust.location=(-815,-994)
    for i,v in enumerate((.369,.75,.002,.087)):
        dust.inputs[i+1].default_value=v
    wire(grain.outputs[0],dust.inputs[0])
    mask=n('ShaderNodeMath'); mask.operation='MULTIPLY'; mask.location=(-565,-749)
    wire(dust.outputs[0],mask.inputs[0]); wire(depth.outputs[0],mask.inputs[1])
    rough=n('ShaderNodeMath'); rough.operation='ADD'; rough.location=(-360,-610)
    rough.inputs[1].default_value=.064; wire(mask.outputs[0],rough.inputs[0])
    wire(rough.outputs[0],reflection.inputs['Roughness'])
    chalk=n('ShaderNodeBsdfDiffuse'); chalk.location=(-110,-382)
    chalk.inputs[0].default_value=(.338,.302,.22,1)
    mix=n('ShaderNodeMixShader'); mix.location=(142,-70)
    wire(mask.outputs[0],mix.inputs[0])
    wire(shader.outputs[0],mix.inputs[1]); wire(chalk.outputs[0],mix.inputs[2])
    wire(mix.outputs[0],out.inputs[0])
    out.location=(360,60)

def handling(root,k,profile):
    """Map thin broken ridges onto the glass by arclength along the meridian."""
    rng=random.Random(SEED+125+k)
    path=[0]
    for j in range(1,len(profile)):
        r,z=profile[j]; u,v=profile[j-1]
        path.append(path[-1]+hypot(r-u,z-v))
    def wall(t,h,off=.48):
        h=max(0,min(h,path[-1]))
        j=next(i for i in range(1,len(path)) if path[i]>=h)
        x,y=profile[j-1]; r,z=profile[j]
        dl=path[j]-path[j-1]
        u=(h-path[j-1])/dl
        rad=x+u*(r-x)+off*(z-y)/dl
        level=y+u*(z-y)+off*(x-r)/dl
        return polar(0,0,rad+.137*sin(9*t+level*.048)+.063*cos(17*t+level*.11),t,level)
    b=Batch()
    # Pressure is strongest on one side, fading into interrupted grease trails.
    marks=([(-2.18,30,-.42,7.45),(-.23,41,.61,8.13),(-.62,167,.17,8.56),(-1.88,183,-.69,7.34)],
           [(-2.18,26,.58,10.1),(-.42,46,-.31,11.79),(-1.02,175,-.52,11.07)])[k]
    for t,h,theta,r in marks:
        rad=hypot(*wall(t,h)[:2])
        def uv(u,v):
            return wall(t+(u*cos(theta)-v*sin(theta))/rad,h+u*sin(theta)+v*cos(theta))
        for m in range(11):
            w=r*(.156+.081*m)
            p=rng.uniform(.3,3.8)
            last=None
            strength=.097+.128*sin(m*.33)
            for j in range(29):
                angle=p+(4.65+sin(m*.78))*j/28
                x=w*cos(angle)*(.91+.092*sin(angle*3))+.08*w
                y=1.26*w*sin(angle)+.72*sin(2*angle)+.24*m
                q=sin(pi*j/28)*strength*rng.uniform(.59,1.12)
                row=b.verts([uv(x+f*cos(angle),y+f*sin(angle)) for f in (-q,q)])
                if last and rng.random()>.077:
                    b.seam('smear' if m%4 else 'wipe',last,row,False,False)
                last=row
        # One broad dragged pad behind the lines.
        last=None
        for j in range(26):
            u=(j-12.5)/12.5
            w=sqrt(max(0,1-u*u))*r*.79
            curr=b.verts([uv(s*w+.38*sin(u*3),r*1.17*u) for s in (-1,0,1)])
            if last and j%5: b.seam('drag',last,curr,True,False)
            last=curr
    ob=b.finish('thumb whorls',root)
    ob.visible_shadow=False
    b=Batch()
    # A few fibres cast tiny shadows along the edge of the reflected light.
    for j in range(226 if not k else 120):
        t=rng.uniform(-pi,.49)
        h=rng.uniform(124 if not k else 138,path[-1]-10)
        x,y,z=wall(t,h,.28)
        w=rng.uniform(.08,.36) if j%14 else rng.uniform(.31,.58)
        b.turn(rng.choice(('wick','dust','wick','dust','cord')),x,y,z,[(w,-.13),(.34*w,w*.63)],3,flat=True)
        if j%22==1:
            b.wire('dust' if j%3 else 'wick',[wall(t+.014*i,h+.38*i+.48*sin(i*.88)) for i in range(6)],.118,4)
    b.finish('dust on shoulders',root)

def contact(root,k):
    rng=random.Random(SEED+k+479)
    b=Batch()
    # Dust shadow on the mat follows the disks. A little displaced sediment
    # marks the previous position, a few millimetres to one side.
    def soft(t,r,z,j):
        return r+.65*cos(4*t)+.39*sin(25*t)+.77*sin(12*t+.8*j),z
    b.turn('nap',0,0,0,[(91.82,.049),(78,.05)],128,cap=False,warp=soft)
    b.turn('felt',0,0,0,[(93.07,.066),(89.5,.07)],148,cap=False,warp=soft)
    for j in range(186):
        t=rng.uniform(-pi,.47)
        r=rng.gauss(91.2,1.63)
        x,y,z=polar(0,0,r,t,.09)
        w=rng.uniform(.16,.74)
        if j%12==0:
            b.wire('dust' if j%4 else 'cord',[polar(0,0,r+.61*sin(q*1.12),t+.009*q,.18) for q in range(6)],.143,4)
        else:
            b.turn(rng.choice(['dust','dust','cord','ebony','wick']),x,y,z,[(w,-.06),(.33*w,w*.61)],3,flat=True)
    # Short separated hairlines in the shellac, showing lighter heartwood.
    for t,sweep,z in ((-1.91,.58,19.34),(-1.25,.39,10.21),(-.78,.52,19.18)):
        for q in range(3):
            old=None
            for j in range(30):
                u=j/29
                w=sin(u*pi)**.74*rng.uniform(.098,.289)
                h=z-.71*u+.18*q+.09*sin(u*8+q*.3)
                r=(86.36 if z>12 else 89.07)-chip_depth(t+u*sweep,k)*(.59 if z>12 else 1)
                pair=b.verts([polar(0,0,r,t+u*sweep,h+sign*w) for sign in [-1,1]])
                if old and rng.random()>.12: b.seam('cedar' if q!=1 else 'ebony',old,pair,False,False)
                old=pair
    b.finish('edges in contact',root)

def register_detail(b,k,j,x,y,r):
    # A thin spun centre and hand-fired divisions. Each register has a
    # different maker's finish. The replacement is midnight enamel.
    dark=(k,j)==(1,1)
    centre=['satin','ivory','vellum','lacquer'][2*k+j]
    b.disk(centre,x,y,17.675,.421*r,.085,0,38)
    for i in range(3):
        b.ring(('brass' if dark else 'steel') if i==2 else ('gilt' if dark else 'nickel'),
               x,y,17.762,r*(.255+i*.079),.142,.026,0,32)
    if j:
        for i in range(0,12):
            t=pi/2-i*tau/12
            u,v,_=polar(x,y,.725*r,t,0)
            if i%2:
                b.disk('gilt' if dark else 'bronze',u,v,17.84,r*.041,.063,0,8)
    else:
        for i in range(40):
            t=tau*i/40
            u,v,_=polar(x,y,.323*r,t,0)
            b.bar('nickel' if i%2 else 'brass',u,v,17.79,.139*r,.119,.03,t+.39)
        for sign in [-1,1]:
            t=pi/2+sign*.103
            u,v,_=polar(x,y,r*.753,t,0)
            b.bar('carmine',u,v,17.82,1.52,.48,.04,t)
    # Flakes of lost silvering in the bezel.
    for t in [1.9+j*.41, -1.31+k*.77]:
        for q in range(4):
            b.ring('antique' if q!=1 else 'ox',x,y,17.856,r-.57-.17*q,.25,.064,0,6,
                    start=t+.034*cos(3*q),span=.114+.059*sin(q*4.14))

def wheel_inlay(b,k,r):
    """Two metal laminations and poising screws that move with the rim.
    The polished bevel on the trailing edge catches the key mid-swing."""
    for j in range(2+k):
        t=tau*j/(2+k)
        arc=tau/(2+k)-.48
        b.ring('palegold' if j==0 else ('antique' if j==1 else 'brass'),0,0,4.12,r-1.29,2.41,.29,.102,
               26,start=t+.24,span=arc)
        b.ring('gilt',0,0,4.41,r-2.94,.36,.067,0,30,start=t+.24,span=arc*.93)
        mat='blued' if j else 'claret'
        def at(u,v):
            return (u*cos(t)-v*sin(t),u*sin(t)+v*cos(t))
        b.slab(mat,[at(u*r,v) for u,v in [(.195,0),(.288,1.32),(.593,.81),(.77,0),
                            (.593,-.81),(.288,-1.32)]],4.49,.22,.084,'palegold')
        b.bar('gilt',*at(r*.474,0),4.72,r*.37,.29,.066,t)
        for sign in [-1,1]:
            u,v=at(r*.79,sign*1.66)
            b.disk('bronze',u,v,4.32,1.12,.24,.09,11)
            b.disk('nickel' if j else 'gilt',u,v,4.54,.68,.29,.092,10)
        # Punched dot on the heavy end breaks rotational symmetry.
        if not j:
            u,v=at(r*.29,0)
            b.disk('gilt',u,v,4.69,1.21,.25,.082,13)
            b.disk('ivory',u,v,4.88,.78,.16,.044,11)

def regulator_detail(b):
    # Sighting mark and worn vermilion indications on the enamel arc.
    for j in range(-5,6):
        t=pi/2+j*.18
        colour='carmine' if abs(j)>=4 or j==0 else 'blue'
        if j%2:
            u,v,_=polar(-7,25,43.79,t,0)
            b.disk(colour,u,v,15.79,.57,.06,0,9)
        u,v,_=polar(-7,25,48.63,t,0)
        b.bar(colour,u,v,15.79,1.44,.76,.046,t)
    for t in [-.41,.65]:
        angle=t+pi*.5
        for j in range(2):
            p=polar(-7,25,49.9,angle-.014*j,15.812)
            q=polar(-7,25,47.09,angle+.017-.014*j,15.812)
            w=polar(-7,25,46.1,angle-.009-.014*j,15.812)
            e=polar(-7,25,42.04,angle+.03-.014*j,15.812)
            if j: b.wire('bronze',[p,q,w],.085,4)
            else: b.wire('antique',[p,q,w,e],.122,4)

def silver_detail(b):
    # Wide nickel chapter, narrow burnished double minute rail and
    # lozenges of black enamel. Alternating blue and gold locating pins.
    for i in range(60):
        t=tau*i/60
        if i%5:
            u,v,_=polar(0,3,57.09,t,0)
            b.bar('ink',u,v,15.61,1.9,.37,.053,t)
        else:
            pts=[polar(0,3,r,t+dt,15.613) for r,dt in [(55.75,0),(57.28,-.025),(58.42,0),(57.28,.025)]]
            b.face('carmine' if i==15 else 'blue',b.verts(pts))
            u,v,_=polar(0,3,53.45,t,0)
            b.ring('antique' if i%10 else 'gilt',u,v,15.62,2.24,.39,.084,0,14)
    for r in [55.61,58.28,51.049]:
        b.ring('antique' if r<52 else 'blue',0,3,15.541,r,.29,.052,0,94)
    # A faded band of sulphide remains in the unpolished recesses.
    gen=random.Random(2955)
    for centre in [-1.7,-.646,.66,2.41,3.16,4.5]:
        for j in range(9):
            r=gen.choice([47.47,51.04,55.66])+gen.uniform(-.61,.65)
            b.ring(gen.choice(['patina','antique','patina']),0,3,15.53,r,gen.uniform(.11,.61),.061,0,6,
                   start=gen.gauss(centre,.064),span=gen.uniform(.014,.108))

def base_sticker(root,k):
    # A torn inventory slip bridges the concave part of each moulding.
    # A narrow bevel following the paper edge catches a line of light.
    rng=random.Random(631975+k)
    state=R.getstate()
    t=(-1.61,-.99)[k]
    b=Batch()
    stock=('vellum','oldblue')[k]
    def bend(x,y,h):
        s=max(0,x-8)/4
        z=y+14.46+(-.086 if k else .056)*x
        r=87.92-.247*(z-14.46)+.19*sin(.47*x)+s*s*1.27
        return polar(0,0,r+h,t+x/87,z)
    last=None
    for j in range(33):
        x=(j-16)*.72
        lo=-5.3+rng.uniform(-.32,.17)
        hi=5.81+rng.uniform(-.29,.25)
        if x<-9.4: lo+=(-9.4-x)*1.77
        if x>8.3: hi-=(x-8.3)*.94
        row=b.verts([bend(x,y,h) for y,h in [(lo,0),(lo,.41),(hi,.41),(hi,0)]])
        if last: b.seam(stock,last,row,True)
        else: b.face(stock,row)
        last=row
    b.face(stock,last[::-1])
    b.finish('inventory seal',root)
    b=Batch()
    for y in (4.61,-3.92):
        inkline(b,[(x,y+.023*sin(x)) for x in range(-9,10)],.467,'carmine' if not k else 'ink',.32)
    pencil(b,-7.83,-2.37,.525,('084','112')[k],5.53,'ink',-.023)
    for i in range(9):
        x=rng.choice([-1,1])*rng.uniform(7.5,10)
        y=rng.uniform(-3.15,2.96)
        b.disk('oilstain',x,y,.466,rng.uniform(.26,.75),.021,0,6)
    b.v=[bend(*p) for p in b.v]
    b.finish('old batch numbers',root)
    R.setstate(state)

def pencil_stub(table):
    # Lower end rests on a flat, upper tip on the left shoulder of the small base.
    from mathutils import Matrix
    low=Vector((-149.72,80.4,3.553))
    high=Vector((-111,94.13,14.32))
    u=(high-low).normalized()
    v=Vector((-u.y,u.x,0)).normalized()
    w=u.cross(v)
    q=link('soft pencil',None,table,low,Matrix((u,v,w)).transposed().to_euler())
    L=(high-low).length
    b=Batch()
    # Hexagonal cedar barrel, a split in the paint and an unevenly cut point.
    rows=[]
    for i,(z,r) in enumerate([(.12,3.56),(.52,3.82),(5.1,3.82),(6.8,3.82),
                     (L-13.4,3.82),(L-11.48,3.71),(L-5.45,1.5),(L-3.11,.93)]):
        pts=[]
        for j in range(6):
            t=tau*j/6
            dz=sin(4*j)*1.37 if i==5 else .21*cos(j*4.23) if i==7 else 0
            pts.append((r*cos(t),r*sin(t),z+dz))
        row=b.verts(pts)
        if rows: b.seam(['buff','chip','claret','palegold','ochre','ochre','cedar','cedar'][i],rows[-1],row,False)
        else: b.face('cedar',row[::-1])
        rows.append(row)
    b.turn('graphite',0,0,-.04,[(1.36,0),(1.36,.28)],12)
    b.turn('graphite',0,0,L-3.49,[(.96,0),(.8,1.65),(.54,3.15),(.22,3.55)],10,flat=True)
    for t in (-pi/6,-pi/2,-5*pi/6):
        for dz,h,mat in [(7.12,.46,'claret'),(8.29,.26,'gilt'),(23,.26,'claret')]:
            b.bar(mat,3.31*cos(t),3.31*sin(t),dz,.17,3.7,h,t)
    b.finish('sharpened 2B',q,(0,0,0),(0,pi/2,0))
    # Stamp on the slanted face nearest the operator.
    label(q,'2B',14.1,-1.671,2.911,3.28,'claret',.01,slant=.09).rotation_euler.x=pi/6
    b=Batch()
    for x,z,d in [(15,3.48,9),(21,3.59,5),(10,3.37,2.1),(24,3.64,4.2)]:
        y=(3.82-z)*1.73
        b.wire('cedar',[(x-d*.5,-y,z),(x,-y-.06,z+.07),(x+d*.5,-y,z)],.093,4)
    b.finish('chafed paint',q)
    b=Batch()
    for j in range(7):
        x=-151+j*1.91
        y=74+.71*cos(3*j)
        b0=.13+j*.047
        b.turn('graphite',x,y,0,[(b0,0),(b0*.61,.37)],5)
    b.finish('graphite flakes',table)

def docket_traces(b):
    # Fold lines and a faded double violet rubber stamp.
    for p,q in [((-15,14),(-9,11.5)),((-16,14),(-9.7,11.5)),((-18,-7),(-12,-14))]:
        inkline(b,[p,((p[0]+q[0])*.5,(p[1]+q[1])*.5+.27),q],.864,'wick',.34)
    for r in (5.26,4.58):
        b.ring('stamp',11,-8,.898,r,.32,.052,0,29,start=.51,span=4.96)
    pencil(b,7,-8.83,.981,'84',3.16,'stamp',.027)
    inkline(b,[(7.2,-10.4),(10.64,-10.72),(14.7,-10.51)],.979,'stamp',.41)
    for x,y,r in [(-17,8,.73),(-15,8.5,.49),(-16,6,.43),(11,12,.81),(12,12.9,.51),
                  (14,13.1,.32),(-11,-13,1.11),(-9.81,-12.8,.35),(-10.5,-12.1,.36)]:
        b.disk('oilstain',x,y,.834,r,.043,0,8)

def folded_log(a):
    # A separate loose carbon copy, slipped under the sheet at one side.
    # The lifted dog-ear responds slightly to the occasional draught.
    b=Batch()
    b.slab('oldblue',[(-45,-32),(-47,21),(-41,29),(27,25),(36,-23)],3.77,.18,.07)
    b.bar('ink',-44.91,.12,3.952,.22,36,.03,.052)
    b.finish('carbon copy',a)
    b=Batch()
    for i in range(6):
        label(a,str(i+1),-42.1,12-i*6,4.34,2.62,'carmine',slant=.21)
    b.bar('stamp',-.61,26.98,4.266,68,.36,.056,.005)
    b.bar('stamp',-14,-28,4.288,55,.22,.044,.002)
    pencil(b,-28,-13.6,4.358,'21/X',4.17)
    pencil(b,-7,-13.6,4.36,'9 h',4.16)
    pencil(b,-32,-19.34,4.36,'22/X',4.31,'ink',-.04)
    pencil(b,-12,-19.2,4.36,'1 h',4.05,'ink')
    pencil(b,14,-19.24,4.36,'+3',4.03,'carmine')
    inkline(b,[(-2,-25.71),(12,-26.2),(25,-25.42)],4.37,'graphite')
    b.finish('marginalia',a)
    # A bent corner leaves a dark triangular shadow on the under-sheet.
    b=Batch()
    old=None
    for j in range(12):
        u=j/11
        v=.96*(1.07-u)
        z=.048+2.68*u*u
        row=b.verts([(x,7.35*u,z+dz) for x,dz in
                      [(-9*v,0),(9*v,0),(9*v,.27),(-9*v,.27)]])
        if old: b.seam('parchment',old,row,True)
        old=row
    b.face('parchment',old)
    ob=b.finish('creased ear',a,(-37.09,-24.64,4.16),(0,0,2.36))
    for f,s in [(-8,.94),(24,1.02),(36,1.36),(45,.91),(57,1),(70,1.04),(85,1.65),(93,1.01),(111,.94),(128,.99)]:
        ob.scale.z=s
        ob.keyframe_insert('scale',index=2,frame=f)

def phial_finish(a,b,i,r,h):
    # Turned rims and a convex meniscus on the unlabelled part of the glass.
    rho=r+.41
    b.turn(('honey','cobalt','bottle')[i],0,0,1.26,[(rho-.31,0),(rho+.18,.62),
           (rho+.19,1.33),(rho-.15,1.69)],36,cap=False,trim={2:'oil' if not i else 'blown'})
    if i==0:
        # Dale of sealing wax on the retaining cord.
        for j in range(3):
            u=2.88+.6*j
            b.turn('claret',u,-8.17-j*.17,h,[(.5,2.36-j*.94),(1.04,2.94-j*.94),(1.22,4),
               (.98,5.99),(.57,7.18)],11)
        for x,y,rad in [(4.24,-8.87,1.34),(3.27,-8.24,.85)]:
            b.turn('claret',x,y,h,[(.64,.53),(rad,1.15),(rad,1.88),(.72,3.22)],13)
        # Embossed seal in the wax.
        for j in range(6):
            t=j*tau/6+.15
            u,v,_=polar(0,0,3.58,t,0)
            b.disk('claret',u,v,h+11.57,.58,.27,.096,10)
        # Bunch of fine frayed fibres and a stained knot.
        b.wire('cord',[(-9.1,-6,h*.88),(-11,-6.3,h*.91),(-11.8,-7.96,h*.88),(-10.79,-8.28,h*.842),
                      (-9.71,-7.41,h*.86),(-10.78,-6,h*.912)],1.19,7)
    if i==1:
        # Notched alloy cap, faded price written in black on the top label.
        b.ring('brass',0,0,h+7.93,5.9,.37,.17,0,22)
        b.ring('blue',0,0,h+8.42,2.11,.46,.62,.16,16)
        b.disk('cork',0,0,h+8.61,1.92,1.13,.24,18)
        for j in range(13):
            t=j*tau/13
            b.ring('silver' if j in (4,7,8) else 'brass',0,0,h+6.27,r*.64,.39,.53,.09,3,start=t,span=.17)
        b.ring('gilt',0,0,h*.84,r*.532,1.17,.66,.15,32)
    if i==2:
        # Crimped wire retaining the stopper. Door light catches the turned edges.
        for z in [h+.6,h+1.65,h+6.35]:
            b.ring('antique' if z<h+3 else 'gilt',0,0,z,(8.32 if z<h+3 else 5.92),.74,.86,.23,25)
        b.turn('oil',0,0,h+15.71,[(5.87,0),(6.19,.41),(5.83,.72),(4.81,.91)],32)
        b.disk('bottle',0,0,h+16.25,4.76,.61,.26,24)
        b.ring('gilt',0,0,h+16.82,3.32,.38,.15,0,18)
        for t in (-1.89,-1.62,-1.43):
            b.wire('bronze' if t<-1.7 else 'brass',[polar(0,0,rad,t+.079*cos(q),h+z)
                 for q,(rad,z) in enumerate([(10.87,-2.14),(10.65,-.82),(9,.58),
                                            (8.77,2),(7.57,3.71),(6.16,6.74)])],.39,5)

def ring_age(b,i,r):
    rng=random.Random(7359+i)
    # Fired quarter marks, hairline cracks and where a pick slipped on the rim.
    if i in (0,2,4):
        for j in range(4):
            t=tau*j/4
            b.ring('gilt' if i==2 else 'carmine',0,0,2.17,r-1.14,.342,.084,0,7,start=t-.181,span=.355)
            u,v,_=polar(0,0,r-3.18,t,0)
            b.disk('ivory' if i==2 else 'red',u,v,2.248,.43,.15,.03,9)
    for t in (-1.98+i*.21,.87-i*.86):
        xy=[polar(0,0,q,t+u,2.21) for q,u in [(r-.41,0),(r-1.4,.08),(r-2.72,.052),
                                             (r-3.19,.132),(r-4.71,.058)]]
        b.wire('brass' if i==2 else 'antique',xy,.124,4)
        for j in range(6):
            angle=rng.gauss(t,.07)
            b.ring(rng.choice(['gilt','bronze','ox','antique']),0,0,2.14,r-.65-rng.uniform(0,.74),
                   rng.uniform(.11,.65),.091,0,4,start=angle,span=rng.uniform(.015,.111))
    # Touch marks, battered tabs on the retaining ring.
    for j in range(8):
        t=rng.uniform(0,tau)
        b.ring('antique' if j%3 else 'silver',0,0,1.59,r+.06,.31,.25,.061,5,start=t,span=rng.uniform(.04,.21))

def salvage(a):
    # An enamel watch-chain fob, and a coiled spring from a discarded regulator.
    b=Batch()
    b.ring('rose',0,-8.62,.24,2.91,1.02,2.23,.26,18)
    b.turn('antique',0,0,0,[(6.28,0),(7.28,.41),(7.27,1.58),(6.86,2.2),(6.38,2.46)],
           36,trim={1:'rose',3:'brass',4:'gilt'})
    b.disk('claret',0,0,2.37,6.41,.54,.23,32)
    b.ring('palegold',0,0,2.81,5.89,.38,.15,0,32)
    for i in range(8):
        t=tau*i/8
        pts=[polar(0,0,r,t+dt,0)[:2] for r,dt in [(1,.0),(2.46,.31),(4.72 if not i%2 else 3.34,0),(2.46,-.31)]]
        b.slab('gilt' if i%2 else 'ivory',pts,2.91,.058)
    b.disk('brass',0,0,2.84,1.71,.75,.18,14)
    b.disk('ruby',0,0,3.57,1.08,.52,.19,12)
    b.finish('enamel compass fob',a,(108.3,53.9,.07),(0,0,.03))
    # Slipped open, one free end tails off the edge of the job envelope.
    b=Batch()
    p=[]
    for j in range(175):
        t=tau*j/32
        p.append(polar(0,0,1.09+.041*j,t,.41+.143*cos(.32*t)))
    p.extend([(-8.67,-.41,.51),(-11.12,-2,.19),(-13,-3.52,-.37),(-14.39,-6.12,-1.37),
              (-14.77,-9.2,-2.76),(-16.71,-11.05,-3.51)])
    b.wire('blued',p,.248,4)
    b.ring('gilt',0,0,.16,1.63,.76,1.42,.19,14)
    b.disk('blue',-16.68,-11.15,-3.93,1.13,.69,.13,10)
    b.finish('broken hairspring',a,(-96.22,25.14,3.31),(-.094,.006,.11))
    for x,y,t,r,length in [(-115,55,-1.36,1.82,7.91),(-125.5,78,-3.24,2.18,7.36),
                           (22,14,-.44,1.6,6.5),(9,70,2.83,2.01,8.39)]:
        loose_screw(a,x,y,t,r,length)
    # Several loose, waxy chips shed from the oil, and two lost jewels.
    b=Batch()
    for j in range(8):
        u=28+6.71*sin(2.4*j)
        v=146+2.61*cos(j*1.65)
        w=.396+j*.134
        b.turn('claret' if j%2 else 'carmine',u,v,.01,[(w,.02),(.81*w,.59*w),(.47*w,.76*w)],5,flat=True)
    for u,v in [(-141,63),(12,148)]:
        b.disk('brass',u,v,.04,2.29,.57,.18,15)
        b.ring('gilt',u,v,.46,2.09,.63,.66,.15,13)
        b.turn('ruby',u,v,.44,[(1.41,0),(1.49,.54),(.98,1.21)],11,flat=True)
        b.disk('ink',u,v,1.63,.43,.17,.063,9)
    b.finish('lost jewels and wax',a)

def reference_thermometer(a):
    """Spirit thermometer for temperature compensation tests.
    Two brackets hold the light enamel scale inside the right upright."""
    state=R.getstate()
    b=Batch()
    for j,y in enumerate((-44,13)):
        linkbar(b,'antique',55,y,67,y+.68,4.18,4.37,3.45,.44,'gilt')
        b.disk('bronze',67,y+.68,6.51,3.61,3.07,.41,20)
        b.ring('palegold',55,y,10.5,3.71,.83,.82,.19,17)
        screw(b,55,y,11.2,1.91,'ox' if j else 'silver',True)
    b.finish('scale brackets',a)
    # Back with a pierced top, and a fired tablet held by two turned buttons.
    q=link('temperature compensation',None,a,(67,-14.81,8.82),(0,.053,-.015))
    b=Batch()
    shape=[(-5.94,-25.95),(-5.94,25.66),(-4.27,27.13),(-3.85,29.72),
           (-2.38,31.96),(2.39,31.96),(3.91,29.74),(4.26,27.53),
           (5.94,25.61),(5.94,-25.95),(4.18,-27.19),(3.68,-30.25),
           (2.48,-31.64),(-2.31,-31.64),(-3.89,-29.64),(-4.19,-27.05)]
    b.slab('brass',shape,0,2.16,.42,'palegold')
    b.bar('antique',0,0,2.13,10.91,52.27,.49,0,.17)
    b.slab('ivory',[(-5.07,-24.15),(-5.07,24.11),(-4.15,25.42),(4.13,25.42),
          (5.06,24.24),(5.06,-24.2),(3.8,-25.44),(-4.14,-25.44)],2.56,.61,.23)
    for y in [-28.6,28.64]:
        b.ring('bronze',0,y,2.07,2.88,1.14,.62,.18,16)
        screw(b,0,y,2.17,2.13,'blue' if y<0 else 'silver')
    for j in range(41):
        y=-16.1+j*.9
        w=2.28 if not j%5 else (1.42 if j%2 else .91)
        b.bar('ink' if j!=36 else 'carmine',w*.5-.64,y,3.194,w,.38 if not j%5 else .21,.051)
        if not j%10:
            label(q,str(j),3.12,y+.14,3.25,3.435,'ink' if j!=20 else 'carmine',condensed=.88)
    label(q,'°C',2.35,23.12,3.26,3.04,'ink')
    # Slim bore with a capillary glint along one side, and a red bulb.
    b.bar('steel',-2.16,.4,3.21,2.53,44.01,.24,0,.081)
    b.rod('nickel',(-2.19,-20,4),(-2.19,22.18,4),1,10)
    b.rod('claret',(-2.2,-21.71,4.66),(-2.2,22.13,4.66),.39,8)
    b.rod('red',(-2.16,-20.43,4.93),(-2.16,.58,4.93),.508,10)
    b.rod('blown',(-2.2,-19.7,4.61),(-2.2,22.41,4.61),1.174,14)
    b.disk('bronze',-2.16,-21.13,3.32,2.15,.84,.23,15)
    b.turn('ruby',-2.16,-21.13,4.12,[(1.84,0),(1.68,1.06),(1.2,1.61),(.52,1.88)],16)
    for y in (-17.82,21.13):
        b.wire('palegold',[(-4.31,y,3.05),(-3.86,y,5.38),(-3.14,y,5.83),(-1.35,y,5.86),
                          (-.61,y,5.06),(-.23,y,3.08)],.35,6)
        b.disk('antique',-4.34,y,3.17,.58,.66,.15,10)
    b.finish('spirit thermometer',q)
    R.setstate(state)

def winding_square(a):
    # A short square arbor and a sprung ratchet in the gap above
    # the left register. The filed flats are bright from the key.
    state=R.getstate()
    q=link('winding bush',None,a,(-31.74,-21.55,0))
    b=Batch()
    linkbar(b,'antique',-16.4,1.6,4.8,-6.4,8.27,5.1,2.62,.39,'brass')
    b.disk('bronze',0,0,8.38,7.16,3.72,.58,30)
    b.ring('gilt',0,0,11.89,7.07,1.04,.94,.23,28)
    b.disk('blued',0,0,12.04,5.91,.57,.2,24)
    tooth_ring(b,'palegold',7.42,18,1.61,12.76,True)
    b.disk('brass',0,0,12.56,4.95,2.14,.29,27)
    b.ring('antique',0,0,14.61,3.87,1.3,.63,.15,20)
    b.bar('steel',0,0,14.98,4.53,4.53,4,.271,.42,'silver')
    b.disk('blued',0,0,18.91,1.26,.41,.12,17)
    b.disk('brass',0,0,19.28,.62,.38,.13,11)
    b.slab('steel',[(4.8,4.57),(5.18,2.28),(6.92,2.32),(10.83,8.69),(8.14,10.83),
                    (6.19,9.18),(6.44,6.55)],12.54,2.25,.28,'silver')
    b.disk('bronze',8.42,8.45,8.23,2.66,4.44,.47,18)
    screw(b,8.42,8.45,14.61,1.88,'blue',True)
    b.finish('ratchet and filed square',q)
    R.setstate(state)
