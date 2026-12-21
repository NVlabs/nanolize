"""North Spur 17 | crew-cab line truck. All modelling in metres from the axle survey.
Static parts are batched by assembly. Torn fabric, webbing, bungee cords,
mirror tape and flexible whip have shape keys. Everything is built in truck coordinates with
+X forward and -Y toward the gate. Assembly.flush() applies the survey pose.
See build() at the bottom for the assembly list and order of seeded passes.
"""
from math import sin, cos, pi, sqrt, exp, copysign
from random import Random
import bpy, bmesh
from mathutils import Vector as V, Euler, Matrix
from mathutils.noise import noise as coherent
import base, craft

# --- Survey, controls and repeat counts ----------------------------------
PFX='TRUCK_'
SEED=170615
WEATHER_SEED=SEED+1
R=base.WHEEL_R
AXLES=base.AXLES
WY=base.WHEEL_Y
L,W,H=base.TRUCK_SIZE
SIDES=(-1,1)
TAU=2*pi
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
GUSTS=base.GUSTS
WIND_XY=V((cos(base.TRUCK_YAW)*base.WIND[0]+sin(base.TRUCK_YAW)*base.WIND[1],
           -sin(base.TRUCK_YAW)*base.WIND[0]+cos(base.TRUCK_YAW)*base.WIND[1],0)).normalized()
TREAD_ROWS=48
TREAD_COLUMNS=4
LUG_COUNT=6
SPOKE_COUNT=10
GRILLE_RIBS=27
FOG_FLUTES=18
BROKEN_RIBS=(6,7)
RUNG_COUNT=10
BAR_X=(-2.445,-1.248,-.63,.588)
LADDER_ENDS=(-2.623,1.015)
STRAPS=(-2.328,-1.346,.811)
BED_STRAPS=(-2.397,-1.995,-1.424)
WIPERS=((-0.482,.265,.757),(.341,.231,.804))
SWEEP=((-0.088,.822,.691,.067),(.728,.864,.813,.922))
WHIP_FOOT=(2.061,.821,1.354)
WHIP_SECTIONS=26
FENDER_FIXINGS=8
WELL_CAKES=16
FROZEN_BUMPER_TIPS=9
FROZEN_LIGHT_TIPS=4
FROZEN_MIRROR_TIPS=3
FROZEN_RUNNING_TIPS=7
FROZEN_GRILLE_TIPS=4
FROZEN_RACK_TIPS=7
ROOF_TEETH=((-.898,.055),(-.872,.087),(-.703,.039),(-.163,.063),(.436,.074),(.477,.121),(.504,.054))
# Cache stride in frames. Smaller steps preserve the sharp reversal of the tip.
WHIP_STEP=2
CANVAS_STEP=1
TAIL_STEP=1

mats={}
templates={}
wheel_phases={}


# --- Shared geometry and palette ------------------------------------------

def interp(x,table):
    for (a,b),(c,d) in zip(table,table[1:]):
        if x<c: return b+(d-b)*max(0,(x-a)/(c-a))
    return table[-1][1]

def power(x,p): return copysign(abs(x)**p,x)

def material(name,rgb,rough=.45,metal=0,texture=0,grime=0,coat=0,alpha=1):
    mat=bpy.data.materials.new(PFX+name)
    mats[name]=mat
    mat.use_nodes=True
    mat.diffuse_color=(*rgb,1)
    p=craft.principled(mat)
    for key,val in [('Base Color',(*rgb,1)),('Metallic',metal),('Roughness',rough),
                    ('Coat Weight',coat),('Coat Roughness',.18),('Alpha',alpha)]:
        p.inputs[key].default_value=val
    if texture:
        craft.vary(mat,hue=.008,value=.26,rough=.22,scale=6)
        nt=mat.node_tree
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Distance'].default_value=texture*.001
        b.inputs['Strength'].default_value=.48
        nt.links.new(craft._noise(nt,105 if texture<2 else 59,3).outputs[0],b.inputs['Height'])
        nt.links.new(b.outputs[0],p.inputs['Normal'])
    if grime: craft.grime(mat,(.076,.055,.038),grime,1.34)
    return mat

def palette():
    material('oxide',(.307,.092,.059),.416,.179,.44,.88,.217)
    material('retouch',(.226,.061,.037),.493,.146,.51,.94,.09)
    material('faded',(.356,.127,.079),.459,.164,.67,.78,.157)
    material('sill',(.126,.046,.028),.22,.29,1,.94,.42)
    material('primer',(.404,.359,.265),.55,.24,1)
    material('rust',(.25,.081,.027),.68,.21,1.4)
    material('brine',(.324,.293,.224),.56,.07,1.7)
    material('pitch',(.013,.016,.019),.53)
    material('abs',(.032,.037,.04),.43,.08,.48,.4)
    material('iron',(.072,.08,.079),.37,.68,.73,.56)
    material('steel',(.27,.28,.256),.34,.68,.47,.5)
    material('aluminium',(.52,.54,.56),.31,.74,.27)
    material('chrome',(.65,.685,.69),.17,.92)
    material('tire',(.027,.026,.026),.55,.03,1.2,.44)
    material('tread',(.043,.044,.045),.49,.05,.9,.46)
    material('cloth',(.104,.113,.099),.83,.05,1.1)
    material('fly',(.188,.428,.372),.565,0,1.6,.11,.198)
    material('patch_tape',(.792,.572,.211),.588,.04,.748,.075)
    material('webbing',(.72,.237,.048),.56,.04,.56)
    material('binding',(.371,.245,.084),.58,.021,.911,.07)
    material('stitch',(.48,.41,.262),.68)
    material('case',(.241,.254,.128),.48,.15,.48)
    material('rubber',(.042,.044,.043),.47,.08)
    material('ivory',(.73,.646,.419),.32,.25,.56,.47)
    material('amber',(.82,.216,.018),.2,.34,.11,.1,.62)
    material('red',(.50,.012,.008),.18,.28,.12,.16,.51)
    material('glass',(.079,.122,.139),.117,.38,.09,0,.74,.388)
    material('windscreen',(.093,.14,.169),.13,.32,.097,0,.688,.391)
    material('lens',(.437,.527,.56),.175,.152,.14,.14,.76,.158)
    material('smoke',(.058,.084,.09),.17,.69,.11,.13,.79)
    material('snow',base.SNOW_RGB,.76,.0,3.55)
    material('rime',base.CRUST_RGB,.51,.0,2.8,0,.09)
    material('slop',(.249,.219,.176),.41,.07,4.2,.3,.19)
    material('slush',(.405,.392,.35),.49,.04,3.9,.19,.14)
    ice=material('ice',(.39,.474,.513),.16,.18,.61,0,.62,.81)
    craft.principled(ice).inputs['IOR'].default_value=base.ICE_IOR

class Assembly:
    def __init__(self,name):
        self.name=PFX+name
        self.v=[]; self.f=[]; self.m=[]; self.s=[]; self.norm=[]
        self.slots={}
    def add(self,mat,verts,faces,smooth=False,normals=None):
        offset=len(self.v)
        self.v.extend(verts)
        self.norm.extend(normals if normals is not None else [(0.,0.,0.)]*(len(self.v)-offset))
        j=len(self.f)
        self.f.extend(tuple(i+offset for i in f) for f in faces)
        count=len(self.f)-j
        self.s.extend([smooth]*count)
        self.m.extend([self.slots.setdefault(mat,len(self.slots))]*count)
    def flush(self):
        if not self.f: return
        mesh=bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.v,[],self.f)
        for k in self.slots: mesh.materials.append(mats[k])
        mesh.polygons.foreach_set('material_index',self.m)
        mesh.polygons.foreach_set('use_smooth',self.s)
        mesh.update()
        if any(n!=(0.,0.,0.) for n in self.norm):
            mesh.normals_split_custom_set_from_vertices(self.norm)
        ob=bpy.data.objects.new(self.name,mesh)
        col.objects.link(ob)
        ob.location=base.truck_world(0,0)
        ob.rotation_euler.z=base.TRUCK_YAW
        return ob

def rounded_template(seg):
    if seg not in templates:
        bm=bmesh.new()
        bmesh.ops.create_cube(bm,size=4)
        bmesh.ops.bevel(bm,geom=list(bm.edges),offset=1,segments=seg,profile=.5,affect='EDGES')
        bm.verts.index_update()
        pts=[]
        for vert in bm.verts:
            v=vert.co.copy()
            sign=V(tuple(copysign(1,j) for j in v))
            pts.append((sign,(v-sign).normalized()))
        templates[seg]=(pts,[tuple(v.index for v in f.verts) for f in bm.faces])
        bm.free()
    return templates[seg]

def box(mat,p,d,r=0,rot=None,seg=2):
    M=Matrix.Identity(3) if rot is None else (Euler(rot).to_matrix() if isinstance(rot,(tuple,list)) else rot)
    p=V(p); h=V(d)*.5
    if r>0:
        r=min(min(h)*.98,r)
        # A single chamfer with custom normals is enough for subpixel radii.
        if seg==2 and (r<=.005 or (p.y>.05 and p.x<2.15 and r<=.017)):
            seg=1
        pts,faces=rounded_template(seg)
        vs=[p+M@(V((q.x*(h.x-r),q.y*(h.y-r),q.z*(h.z-r)))+n*r) for q,n in pts]
        a.add(mat,vs,faces,True,[tuple(M@n) for q,n in pts])
    else:
        vs=[p+M@V((x*h.x,y*h.y,z*h.z)) for z in SIDES for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
        a.add(mat,vs,[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])


def rail(mat,p,q,w,d=None,r=0):
    delta=V(q)-V(p)
    box(mat,(V(q)+V(p))/2,(w,d or w,delta.length),r,delta.to_track_quat('Z','Y').to_matrix())

def loft(mat,rings,wrap=False,caps=False,smooth=True,flip=False,loop=False):
    n=len(rings[0]); m=len(rings)
    faces=[]
    for j in range(m if loop else m-1):
        b=j*n; c=((j+1)%m)*n
        for i in range(n if wrap else n-1):
            k=(i+1)%n
            faces.append((b+i,b+k,c+k,c+i))
    if caps: faces.extend([tuple(reversed(range(n))),tuple(range(n*(m-1),n*m))])
    if flip: faces=[f[::-1] for f in faces]
    a.add(mat,[v for ring in rings for v in ring],faces,smooth)

def tube(mat,pts,r,n=8,loop=False,smooth=True):
    pts=[V(p) for p in pts]
    rows=[]; u=None
    for i,p in enumerate(pts):
        t=(pts[(i+1)%len(pts) if loop else min(i+1,len(pts)-1)]-pts[i-1 if loop else max(0,i-1)]).normalized()
        if u is None: u=t.orthogonal().normalized()
        v=t.cross(u).normalized(); u=v.cross(t).normalized()
        rad=r[i] if isinstance(r,(tuple,list)) else r
        rows.append([p+rad*(cos(j*TAU/n)*u+sin(j*TAU/n)*v) for j in range(n)])
    loft(mat,rows,True,not loop,smooth,False,loop)


def cyl(mat,p,q,r,n=12,smooth=True):
    tube(mat,[p,q],r,n,False,smooth)


def ring(mat,p,ax1,ax2,rad,r,n=32,k=7):
    tube(mat,[V(p)+rad*(ax1*cos(j*TAU/n)+ax2*sin(j*TAU/n)) for j in range(n)],r,k,True)


def ell(mat,p,h,n=12,m=6,ex=1.,jitter=0,rot=None):
    rows=[]
    for i in range(m+1):
        t=pi*(i/m-.5)*.997
        row=[]
        for j in range(n):
            u=TAU*j/n
            delta=V((h[0]*power(cos(u)*cos(t),ex),h[1]*power(sin(u)*cos(t),ex),h[2]*power(sin(t),ex)))
            if jitter: delta*=1+jitter*rng.uniform(-1,1)
            if rot: delta=rot@delta
            row.append(V(p)+delta)
        rows.append(row)
    # Keep contact and shape, thin the sampling of small rear deposits
    # after generating the vertices to retain identical seeded weather.
    if p[1]>.04 and p[0]<2.08 and max(h)<.25 and jitter:
        if n>=8: rows=[q[::2] for q in rows]
        if m>=4: rows=rows[:-1:2]+[rows[-1]]
    loft(mat,rows,True,True)


def assembly(name,fn,*args):
    global a
    a=Assembly(name)
    fn(*args)
    return a.flush()

# Formed side skins. Sample the true openings at the wheel centres, including a dent
# directly behind the forward flare. No hidden side wall cutting through a tyre.


def side_y(x,z,s):
    y=interp(z,[(.4,.878),(.53,.942),(.66,.962),(.73,.950),(.79,.957),(1.10,.981),(1.138,.978),(1.174,.969),(1.24,.950),(1.345,.885)])
    y-=.09*max(0,(abs(x)-2.35)/.30)**2
    if s<0:
        y-=.052*exp(-((x-1.073)/.104)**2-((z-.875)/.113)**2)
        crease=(z-.927-.108*(x-.74))/.067
        y-=.044*exp(-((x-.739)/.117)**2-crease**2)
        y+=.0068*exp(-((x-.728)/.153)**2-((crease-.93)/.389)**2)
    return s*y


def opening(x):
    dist=min(abs(x-c) for c in AXLES)
    return max(R+sqrt(max(0,.492**2-dist**2)), .407+.172*max(0,(x-2.085)/.304)**2)


def belt(x):
    return interp(x,[(-2.66,1.276),(-1.127,1.302),(1.43,1.292),(2.24,1.28),(2.56,1.23)])


def body():
    box('iron',(-.04,0,.466),(4.975,1.23,.314),.08)
    for s in SIDES:
        box('pitch',(-.01,.494*s,.33),(4.9,.12,.174),.027)
        for x in AXLES:
            cyl('iron',(x,0,.403),(x,s*WY,.403),.078)
            box('abs',(x,s*.665,.866),(1.04,.17,.15),.07)
        for lo,hi,mat in [(-2.614,-1.135,'oxide'),(-1.104,-.201,'retouch' if s<0 else 'oxide'),(-.189,.949,'oxide'),(.961,2.381,'faded')]:
            spans=42 if s<0 and lo>-.2 else 16 if s<0 else 9
            xs=[lo+(hi-lo)*i/spans for i in range(spans+1)]
            xs+= [c+.492*cos(pi*i/42) for c in AXLES for i in range(43) if lo<c+.492*cos(pi*i/42)<hi]
            xs=sorted(set(xs))
            rows=[]
            for x in xs:
                low=opening(x)
                end=belt(x)
                vals=[low]+[max(low+.001,t) for t in (.493,.53,.65,.684,.73,.79,.831,.874,.918,.953,1.045,1.10,1.138,1.174,1.22)]+[end]
                rows.append([(x,side_y(x,z,s),z) for z in [low]+[low+(val-low)*.94+.06*(end-low)*i/(len(vals)-1) for i,val in enumerate(vals) if i>0]])
            loft(mat,rows,flip=s<0)
            for i,d in ((0,1),(-1,-1)):
                edge=rows[i]
                loft(mat,[edge,[(x+.006*d,y-s*.008,z) for x,y,z in edge],[(x+.007*d,y-s*.069,z) for x,y,z in edge]],flip=(s*d<0))
            for i in (0,-1):
                edge=[row[i] for row in rows]
                loft('sill' if not i else mat,[edge,[(x,y-s*.135,z-.016) for x,y,z in edge]])
        box('pitch',(-.062,s*.853,.87),(2.01,.136,.785),.047)
        box('pitch',(.07,s*.908,.421),(1.987,.102,.139),.037)
        box('iron',(-.01,s*.93,.345),(2.09,.192,.073),.032)
        box('steel',(-.01,s*1.023,.338),(2.01,.014,.031),.006)
        for i in range(4): box('abs',(0,s*(.95+.02*i),.384),(1.98,.009,.009))
        for x in (-.768,.691): box('iron',(x,s*.773,.348),(.085,.384,.064),.008)
    box('abs',(-.04,0,.882),(2.12,1.78,.788),.076)
    box('oxide',(1.697,0,1.096),(1.344,1.772,.367),.075)

def hood():
    # Raised creases and curved leading edge
    rows=[]
    for i in range(30):
        t=i/29; row=[]
        for j in range(49):
            v=j/24-1
            x=1.351+1.223*t-.092*t*v**4
            row.append((x,.936*v,hood_z(x,v)))
        rows.append(row)
    loft('faded',rows,flip=True)
    edge=rows[-1]
    loft('faded',[edge,[(x+.023,y,z-.019) for x,y,z in edge],[(x+.025,y,1.194) for x,y,z in edge]])
    for s in SIDES:
        edge=[row[0 if s<0 else -1] for row in rows]
        loft('faded',[edge,[(x,y+s*.012,z-.019) for x,y,z in edge],[(x,y+s*.01,1.216) for x,y,z in edge]])
        tube('pitch',[(x,y+s*.009,z-.014) for x,y,z in edge],.006)


def hood_z(x,v):
    return 1.362-.057*(x-1.35)**2-.044*v*v+.025*exp(-((abs(v)-.68)/.093)**2)

def bed():
    box('iron',(-1.86,0,.808),(1.577,1.813,.102),.029)
    for j in range(15):
        box('abs',(-1.88,(j-7)*.103,.855),(1.468,.051,.038),.01)
    for s in SIDES:
        box('pitch',(-1.89,s*.84,1.079),(1.506,.119,.431),.031)
        box('abs',(-1.885,s*.888,1.297),(1.503,.174,.046),.02)
        box('red',(-2.577,s*.898,1.011),(.135,.163,.427),.062)
        for h in (.88,.929,1.083,1.157):
            box('amber' if h==1.157 else 'lens',(-2.639,s*.897,h),(.017,.129,.041),.008)
    box('oxide',(-2.573,0,1.002),(.119,1.616,.566),.034)
    box('abs',(-2.638,0,1.151),(.028,.254,.093),.016)
    box('iron',(-L/2+.078,0,.572),(.156,1.932,.229),.043)
    box('steel',(-2.685,0,.525),(.01,1.77,.071),.004)

# --- Wheels, running gear and splash liners

def arch(x,s):
    # EPDM lip wrapping a steel bulge and the dark inner liner
    for mat,section in [('pitch',[(.493,.63),(.493,.942),(.492,.995)]),
        ('abs',[(.49,.964),(.484,1.005),(.493,1.019),(.506,1.018),(.512,1.009)]),
        ('retouch' if x<0 else 'oxide',[(.502,1.005),(.513,1.023),(.536,W/2),(.556,1.024),(.585,.982),(.61,.942),(.64,.927)])]:
        rows=[]
        for i in range(49):
            t=pi*i/48; row=[]
            for rad,y in section:
                xx=x+cos(t)*rad
                zz=R+sin(t)*rad
                if s<0 and x>0:
                    y-=.039*exp(-((t-2.57)/.2)**2)*max(0,(rad-.49)/.15)
                row.append((xx,s*(y-.044*(abs(cos(t))**12)),zz))
            rows.append(row)
        loft(mat,rows,flip=(s>0))
    # Rubber splash guard and fixings
    box('tire',(x-.47,s*.856,.335),(.038,.273,.39),.017,(0,.119,0))
    box('iron',(x-.498,s*.858,.406),(.019,.247,.041),.006)
    for d in (-.086,.086):
        box('abs',(x-.506,s*(.862+d),.461),(.079,.037,.14),.009,(0,-.118,0))
        cyl('steel',(x-.553,s*(.862+d),.491),(x-.508,s*(.862+d),.491),.012,6,False)
    for i in range(FENDER_FIXINGS):
        t=.21+i*(pi-.42)/(FENDER_FIXINGS-1)
        b=V((x+cos(t)*.534,s*(1.022-.044*abs(cos(t))**12),R+sin(t)*.534))
        cyl('iron',b-.009*s*Y,b+.007*s*Y,.012,8,False)
    for i in range(WELL_CAKES):
        t=rng.uniform(.03,3.11)
        z=R+sin(t)*.49
        ell(rng.choice(['slush','slop','slop','rime']),(x+cos(t)*.491,s*rng.uniform(.947,.996),z),
            (rng.uniform(.036,.096),rng.uniform(.021,.038),rng.uniform(.013,.033)),8,4,.79,.31,Euler((0,pi/2-t,0)).to_matrix())

def wheel(x,s):
    pos=V((x,s*WY,R))
    def spindle(mat,profile,n=56,closed=False):
        rows=[]
        if s>0: n=n//2
        for rad,y in profile:
            rows.append([pos+V((rad*cos(TAU*i/n),s*y,rad*sin(TAU*i/n))) for i in range(n)])
        loft(mat,rows,True,False,True,s<0,closed)
    spindle('tire',[(.221,-.111),(.231,-.132),(.293,-.141),(.344,-.139),(.38,-.124),(.39,-.11),
        (.394,.11),(.381,.13),(.357,.139),(.308,.149),(.26,.144),(.232,.137),(.222,.119)],64,True)
    # Interleaving shoulders and crossing chevrons.
    phase=rng.random()*.41
    wheel_phases[x,s]=phase
    for j in range(TREAD_ROWS):
        for k in range(TREAD_COLUMNS):
            sign=1 if k>1 else -1
            outer=k in (0,3)
            t=phase+TAU*(j+(k%2)*.4+(k>1)*.23)/TREAD_ROWS
            h=.065 if outer else .056
            d=sign*(.091 if outer else .031)
            pat=[]
            for rad,shrink in [(.383,1),(.403,1),(.407,.87)]:
                row=[]
                for u,v in [(-1,-1),(.77,-1),(1,-.43),(1,1),(-.78,1),(-1,.42)]:
                    an=t+.051*u*shrink+v*.022*sign*(1 if outer else -1)
                    rr=rad-(.009 if outer and v*sign>0 else 0)
                    row.append(pos+V((rr*cos(an),d+v*h*.5*shrink,rr*sin(an))))
                pat.append(row)
            # Tread on the inboard shoulder, in shadow, keeps the chevrons
            # but does not need a 4 mm separate chamfer.
            if s>0 or k>0: pat.pop(1)
            loft('tread' if rng.random()>.09 else rng.choice(['slop','slush','brine']),pat,True,True,False,True)
    for rad,d in [(.247,.144),(.265,.146),(.349,.142),(.365,.138)]:
        ring('tread',pos+d*s*Y,X,Z,rad,.0037,48,5)
    for j in range(28):
        if (j//6)%2: continue
        t=phase+TAU*j/28
        box('tread',pos+V((.304*cos(t),s*.148,.304*sin(t))),(.028,.005,.033),rot=(0,-t,0))
    spindle('steel',[(.167,.093),(.193,.092),(.211,.106),(.216,.134),(.222,.147),(.233,.146),(.237,.134),(.23,.11),(.228,-.118),(.206,-.12),(.201,.063),(.168,.068)],48,True)
    spindle('iron',[(.013,.049),(.195,.049),(.207,.062),(.176,.062),(.106,.087),(.05,.083)],48,True)
    spindle('steel',[(.025,.125),(.087,.125),(.104,.124),(.12,.115),(.133,.11),(.14,.106),(.14,.094),(.096,.081),(.024,.082)],48,True)
    spindle('aluminium',[(.211,.122),(.215,.142),(.222,.151),(.231,.153),(.233,.145)],48)
    # Ten vent windows in the dish, curved spokes raised off the drum
    for j in range(SPOKE_COUNT):
        rows=[]
        for rad,dep,half in [(.116,.135,.293),(.129,.117,.265),(.139,.11,.154),(.157,.102,.122),(.181,.092,.135),(.194,.095,.235),(.204,.102,.307)]:
            row=[]
            for u in (-1,-.81,-.57,0,.57,.81,1):
                t=phase+TAU*j/SPOKE_COUNT+u*half
                row.append(pos+V((rad*cos(t),s*(dep-.014*abs(u)**5),rad*sin(t))))
            rows.append(row)
        loft('steel',rows,flip=(s<0))
    for y0,y1,rad,mat in [(.12,.142,.069,'iron'),(.142,.156,.055,'steel'),(.156,.162,.04,'iron')]:
        cyl(mat,pos+Y*s*y0,pos+Y*s*y1,rad,24,False)
    for j in range(LUG_COUNT):
        t=phase+TAU*j/LUG_COUNT
        d=pos+.083*(cos(t)*X+sin(t)*Z)
        cyl('pitch',d+.122*s*Y,d+.13*s*Y,.019,12,False)
        cyl('aluminium' if j!=2 else 'rust',d+.127*s*Y,d+.154*s*Y,.0145,6,False)
        cyl('iron',d+.153*s*Y,d+.161*s*Y,.0086,8,False)

# --- Cab and glazed enclosure

def cabin():
    # Taper across roof. The backlight and windscreen fit between real corner posts.
    box('oxide',(-.112,0,H-.062),(1.923,1.715,.124),.061,seg=5)
    box('pitch',(-.118,0,1.941),(1.855,1.64,.057),.026)
    box('cloth',(-.114,0,1.915),(1.76,1.572,.033),.013)
    for s in SIDES:
        rail('oxide',(-1.018,s*.88,1.225),(-.941,s*.762,1.963),.186,.194,.041)
        rail('pitch',(-.196,s*.903,1.262),(-.207,s*.813,1.942),.105,.086,.016)
        tube('iron',[(-.998,s*.854,1.938),(-.53,s*.858,1.944),(.616,s*.865,1.936),(.77,s*.848,1.908)],.023,10)
        box('iron',(.198,s*.927,1.297),(2.414,.071,.043),.018)
        # Separate side rear quarter, rear and driver's glass, rubber channels
        for left,right,lt,rt in [(-.961,-.683,-.884,-.686),(-.681,-.222,-.684,-.244),(-.156,1.362,-.157,.699)]:
            outline=[(left,1.307),(right-.033,1.307),(right,1.326),(rt+.054,1.864),(rt,1.919),(lt+.023,1.919),(lt,1.899)]
            pts=[(x,s*(.932-(z-1.304)*.156),z) for x,z in outline]
            a.add('glass',pts,[tuple(range(len(pts)))[::(-s)]])
            tube('abs',pts,.022,8,True)
        # A pillar has a painted outside and a deep gasket
        pts=[(1.448,s*.914,1.296),(1.385,s*.906,1.396),(.858,s*.833,1.89),(.777,s*.815,1.956),(.693,s*.814,1.97)]
        tube('pitch',[(x-.042,y,z-.017) for x,y,z in pts],.069,12)
        tube('oxide',pts,.062,14)
        tube('aluminium',[(x+.037,y+s*.038,z+.013) for x,y,z in pts],.008,7)
        for x in (-.881,.029):
            y=side_y(x,1.138,s)
            ell('sill',(x,y,1.141),(.127,.016,.046),14,6,.72)
            for d in (-.075,.077): box('abs',(x+d,y+s*.017,1.149),(.04,.04,.037),.013)
            box('abs',(x,y+s*.034,1.148),(.211,.044,.047),.018)
            box('steel',(x,y+s*.046,1.158),(.18,.013,.016),.005)
            cyl('aluminium',(x+.078,y+s*.043,1.146),(x+.078,y+s*.051,1.146),.009,10)
        # Foldable mirror, amber repeater, chrome rear face
        tube('abs',[(1.172,s*.9,1.355),(1.141,s*1.013,1.374),(1.105,s*1.149,1.44)],.045,12)
        box('pitch',(1.103,s*1.143,1.483),(.169,.262,.193),.057,(0,0,s*.14),4)
        box('retouch' if s>0 else 'primer',(1.141,s*1.145,1.504),(.136,.266,.163),.059,(0,0,s*.14),4)
        box('chrome',(1.019,s*1.136,1.491),(.015,.22,.141),.007,(0,0,s*.14))
        box('amber',(1.199,s*1.198,1.481),(.02,.122,.02),.008,(0,0,s*.19))
    box('pitch',(-1.035,0,1.292),(.098,1.747,.16),.031)
    back=[(-1.045,-.822,1.34),(-1.045,.822,1.34),(-.969,.766,1.933),(-.969,-.766,1.933)]
    a.add('glass',back,[(3,2,1,0)])
    tube('abs',back,.031,8,True)
    loft('windscreen',[[screen(j/18-1,i/16) for j in range(37)] for i in range(17)])
    for u in (0,1):
        tube('abs',[screen(j/18-1,u) for j in range(37)],.036,10)
    for s in SIDES:
        tube('abs',[screen(s,i/12) for i in range(13)],.024)


def screen(v,t,h=0):
    return V((1.452-.68*t+.062*(1-v*v)+.032*sin(t*pi)+h*.71,v*(.90-.105*t),1.322+.624*t+h*.7))

def cockpit():
    for y in (-.456,.456):
        box('cloth',(.348,y,1.204),(.533,.52,.138),.052)
        box('cloth',(.095,y,1.388),(.152,.507,.538),.064,(0,-.145,0))
        for side in SIDES:
            box('rubber',(.145,y+side*.209,1.409),(.157,.077,.428),.037,(0,-.145,0))
            cyl('steel',(.073,y+side*.074,1.62),(.041,y+side*.074,1.754),.012)
        box('cloth',(.033,y,1.774),(.185,.304,.178),.066,(0,-.11,0),3)
    box('cloth',(-.825,0,1.352),(.195,1.565,.458),.071)
    for y in (-.577,0,.577): box('rubber',(-.828,y,1.634),(.159,.257,.169),.046)
    box('abs',(1.176,0,1.287),(.417,1.728,.168),.079)
    box('abs',(1.031,.46,1.368),(.278,.393,.134),.062)
    box('abs',(.998,0,1.301),(.114,.244,.179),.016)
    box('iron',(.944,0,1.36),(.065,.25,.166),.022,(0,.132,0))
    box('pitch',(.905,0,1.36),(.019,.23,.138),.008,(0,.132,0))
    tube('abs',[(1.13,.456,1.224),(.812,.456,1.393)],.051)
    ring('rubber',(.805,.456,1.399),Y,.39*X+.92*Z,.183,.019,36,9)
    box('pitch',(.792,.456,1.39),(.069,.162,.103),.031)
    for s in SIDES: tube('iron',[(.807,.456,1.386),(.804,.456+s*.177,1.41)],.022)
    tube('abs',[(.911,0,1.873),(.781,0,1.809)],.02)
    box('pitch',(.918,0,1.867),(.038,.077,.082),.014,(0,-.773,0))
    box('iron',(.778,0,1.809),(.038,.269,.077),.018,(0,.077,.08))

# --- Radiator, lighting optics and pressed bumper

def front_x(y):
    return 2.593-.033*y*y-.106*y**6


def grille():
    box('pitch',(2.405,0,.975),(.15,1.172,.511),.054,seg=4)
    # Bent perimeter mouldings. Several successive depths catch the snow sky.
    def edge(k,off):
        return [(front_x(y*k)+off,y*k,1.008+(z-1.008)*k) for y,z in
            [(-.566,1.191),(-.498,1.212),(0,1.224),(.498,1.212),(.566,1.191),(.581,1.159),(.545,.846),(.512,.79),(.468,.778),(-.468,.778),(-.512,.79),(-.545,.846),(-.581,1.159)]]
    loft('iron',[edge(k,d) for k,d in [(1.047,-.07),(1.047,.004),(1.023,.021),(.955,.021),(.929,.013),(.927,-.059)]],True,False,True,False,True)
    tube('aluminium',edge(.988,.023),.012,10,True)
    for i in range(GRILLE_RIBS):
        y=(i-(GRILLE_RIBS-1)/2)*.0376
        low=.786+.022*abs(y)
        if i in BROKEN_RIBS:
            box('abs',(2.549,y,.828),(.053,.018,.087),.004,(.141,0,.1))
            low=1.057-.041*(i-6)
        box('abs',(2.549,y,(1.2+low)/2),(.058,.015,1.2-low),.004)
    for j in range(15):
        box('iron',(2.539,0,.807+.027*j),(.014,1.001,.007))
    for z in (.858,1.008,1.142):
        tube('iron',[(front_x(y)-.003,y,z-.027*y*y) for y in (-.533,-.35,0,.35,.533)],.023,8)
        tube('steel',[(front_x(y)+.014,y,z+.008-.027*y*y) for y in (-.533,-.35,0,.35,.533)],.007,6)
    for s in SIDES:
        # Continuous painted reveal beneath the headlight. Ends in a curved return
        # to the pressed wing, ducking behind the bumper on either side.
        rows=[]
        for j in range(30):
            u=j/29
            y=.516+.474*u
            x=front_x(y)-.01
            z=.932-.023*sin(u*3.3)+.033*u**5
            rows.append([(x-.06,s*y,.742),(x-.027,s*y,.773),(x-.003,s*y,.819),
                         (x,s*y,z-.013),(x-.007,s*y,z),(x-.029,s*y,z+.01),(x-.058,s*y,z+.01)])
        loft('oxide',rows,True,True,True,s>0)
        # curved convex side infill at the headlight corner
        rows=[]
        for j in range(13):
            z=.833+.447*j/12
            x=front_x(.997)-.028
            y=abs(side_y(2.361,min(z,1.218),1))
            rows.append([(2.356,s*(y-.001),z),(2.38,s*y,z),(x,s*.993,z),
                         (x+.014,s*.985,z),(x+.018,s*.943,z),(x-.021,s*.799,z)])
        loft('faded',rows,flip=s>0)
        box('pitch',(2.363,s*.777,1.061),(.064,.373,.331),.024)
        tube('pitch',[(2.381,side_y(2.381,z,s),z) for z in (.865,.954,1.122,1.18,1.221)],.004,7)

def projector(y,z,r):
    x=front_x(y)
    # Reflector cup and floating projector. The whole cluster is under a bowed cover.
    M=Euler((0,0,.39*y)).to_matrix()
    def f(depth,rad,t=0): return V((x,y,z))+M@V((depth,rad*r*cos(t),rad*r*sin(t)))
    # Spacer and retaining barrel under the projector lenses.
    for rad,x1,x2,m in [(.49,-.092,-.061,'iron'),(.56,-.065,-.026,'abs')]:
        cyl(m,f(x1,0),f(x2,0),r*rad,21)
    loft('iron',[[f(depth,rr,j*TAU/24) for j in range(24)]
         for depth,rr in [(-.084,.719),(-.046,.721),(-.03,.596),(-.022,.632),(-.019,.584)]],True)
    for m,profile in [('chrome',[(-.069,.35),(-.06,.53),(-.049,.74),(-.025,.93),(-.021,1)]),
        ('abs',[(-.022,1.03),(-.026,1.09),(-.056,1.089)]),('steel',[(-.03,.613),(-.018,.605),(-.017,.535)]),
        ('smoke',[(-.017,.54),(-.008,.417),(-.003,.27),(-.002,.08),(-.002,.001)])]:
        loft(m,[[f(d,l,j*TAU/36) for j in range(36)] for d,l in profile],True,False,m!='chrome',True)
    for j in range(28):
        t=TAU*j/28
        # fluted jewel facets and the dark groove between neighbouring reflectors
        a.add('aluminium' if j%4 else 'steel',
              [f(-.041,.676,t),f(-.021,.967,t-.061),f(-.021,.967,t+.052)],[(0,1,2)])
        tube('iron',[f(-.044,.76,t),f(-.022,.97,t)],.0013,5)
    ring('aluminium',f(-.016,0),M@Y,Z,r*.577,.004,29,6)
    ring('chrome',f(-.014,0),M@Y,Z,r*.504,.002,29,5)
    ring('pitch',f(-.0025,0),M@Y,Z,r*.267,.0017,22,5)
    cyl('chrome',f(-.006,0),f(-.0005,0),.009,13,False)
    tube('aluminium',[f(-.006,.396,.65+q*.112) for q in range(10)],.0025,5)


def headlamp(s):
    shape=[(.567,1.191),(.629,1.206),(.867,1.197),(.944,1.169),(.98,1.126),(.98,.999),(.942,.956),(.716,.929),(.586,.941),(.557,.971)]
    def row(k,d):
        return [(front_x(.765+(y-.765)*k)+d,s*(.765+(y-.765)*k),1.067+(z-1.067)*k) for y,z in shape]
    loft('abs',[row(1.063,-.119),row(1.063,-.029),row(1.047,.001),row(.988,.004),row(.982,-.09)],True,False,True,False,True)
    a.add('iron',row(1,-.081),[tuple(range(len(shape)))])
    tube('aluminium',row(.987,.005),.009,9,True)
    for y,z,r in [(.672,1.075,.094),(.841,1.076,.071)]: projector(y*s,z,r)
    for j in range(8):
        y=.923+j*.0068
        box('amber',(front_x(y)-.01,y*s,1.06),(.031,.008,.159-.005*j),.003,(.08*s,0,.41*s))
    rows=[]
    for i in range(17):
        y=.603+i*.01975
        z=.961+.015*abs(y-.7)
        rows.append([(front_x(y)+dx,s*y,z+dz) for dx,dz in [(-.094,-.013),(-.014,-.013),(-.009,-.007),(-.013,.008),(-.091,.008)]])
    loft('abs',rows,True,True)
    for j in range(21):
        y=.623+.014*j
        box('ivory' if j<12 else 'amber',(front_x(y)-.009,y*s,.961+.015*abs(y-.7)),(.016,.012,.017),.002)
    # Roof gutter and fine turn signal diffuser
    tube('chrome',[(front_x(y)+.003,s*y,1.172+.013*sin((y-.546)*7.5)) for y in (.579,.64,.714,.795,.853,.923)],.007,8)
    for i in range(16):
        y=.596+i*.0194
        tube('steel',[(front_x(y)-.005,s*y,.939+(y-.715)**2*.57),(front_x(y),s*y,.956+(y-.715)**2*.57)],.0014,4)
    loft('lens',[row(k,d) for k,d in [(1,.008),(.92,.014),(.72,.022),(.4,.026),(.001,.03)]],True,False,True,s<0)

def bump_x(y):
    return 2.659-.054*y*y-.102*y**8


def bumper():
    # Folded wrap-around steel. Rubber air dam, reinforced lower edge and skid.
    for mat,profile in [
        ('iron',[(-.21,.807),(-.045,.807),(-.003,.78),(.0,.752),(-.013,.609),(-.046,.552),(-.175,.541),(-.213,.575)]),
        ('abs',[(-.2,.793),(-.04,.825),(-.012,.818),(.008,.79),(.007,.751),(-.206,.745)]),
        ('steel',[(-.015,.621),(-.008,.62),(-.01,.601),(-.034,.561),(-.057,.54),(-.075,.543)]),
        ('abs',[(-.086,.57),(-.04,.549),(-.078,.456),(-.136,.437),(-.21,.453),(-.195,.545)])]:
        rows=[]
        for i in range(41):
            v=i/20-1
            y=v*1.012
            x=bump_x(y)
            rows.append([(x+dx,y,z+.063*(abs(v)**5)) for dx,z in profile])
        loft(mat,rows,True,True)
    for s in SIDES:
        # A replaceable dark corner shoe bolts through the pressed steel
        rows=[]
        for i in range(12):
            t=i/11
            x=2.234+.262*t
            y=s*(.979+.048*sin(t*pi*.68))
            top=.794+.082*t
            rows.append([(x,y-s*.116,top-.033),(x,y-s*.029,top),(x,y-s*.01,top-.006),
                         (x,y,top-.028),(x,y-s*.005,.611),(x,y-s*.024,.566),(x,y-s*.105,.51)])
        loft('abs',rows,True,True,True,s<0)
        tube('steel',[(2.241+.246*t/9,s*(.967+.048*sin(t*pi*.68/9)),.623+.04*t/9) for t in range(10)],.009)
        for x in (2.271,2.402):
            y=(.983+.037*sin((x-2.234)/.262*pi*.68))*s
            cyl('steel',(x,y-s*.017,.731),(x,y+s*.008,.731),.012,6,False)
    box('iron',(2.411,0,.437),(.394,1.073,.084),.036,(0,-.228,0))
    for i in range(-4,5):
        box('pitch',(2.571,.086*i,.45),(.028,.041,.073),.012,(0,-.22,0))
    for s in SIDES:
        y=.783*s
        x=bump_x(y)
        d=V((x,y,.686))
        M=Euler((0,0,.217*s)).to_matrix()
        box('pitch',d,(.043,.266,.146),.021,M)
        box('abs',d+.013*X,(.034,.232,.127),.016,M)
        for r,dx,mat in [(.057,.022,'steel'),(.05,.033,'chrome'),(.038,.041,'smoke')]:
            cyl(mat,d+M@V((dx,0,0)),d+M@V((dx+.013,0,0)),r,24,False)
        ring('aluminium',d+M@V((.045,0,0)),M@Y,Z,.043,.004,20,6)
        fog_optics(d,M)
        for u in (-.094,.094):
            for v in (-.038,.039):
                fog_fasteners(d+M@V((0,u,v)),M)
        box('pitch',(2.222,s*.98,.911),(.157,.017,.072),.008,(0,-.075,-s*.057))
        box('amber',(2.222,s*.989,.911),(.139,.016,.057),.007,(0,-.075,-s*.058))
        for i in range(10):
            box('webbing',(2.168+i*.012,s*(.996-.000689*(i-5)),.911+i*.00076),(.002,.006,.042))
        box('pitch',(2.642,s*.421,.647),(.035,.267,.128),.017)
        tube('iron',[(2.643,s*.421,.627),(2.517,s*.421,.55)],.04)
        tube('retouch' if s>0 else 'rust',[(2.599,s*.421,.61),(2.649,s*.421,.601),(2.669,s*.421,.553),(2.662,s*.421,.482),(2.622,s*.421,.452),(2.571,s*.421,.462),(2.561,s*.421,.505)],.021,10)
        cyl('steel',(2.631,s*.35,.615),(2.631,s*.492,.615),.023,8,False)
        for dy in (.289,.549,.929):
            x=bump_x(dy)-.012
            cyl('iron',(x-.01,s*dy,.721),(x+.022,s*dy,.721),.014,6,False)
    # Bent fleet plate folded over an old holder
    box('pitch',(2.655,0,.679),(.039,.432,.182),.018,(.029,0,0))
    def plate(u,v):
        return (2.68-.052*max(0,(abs(u)-.154)/.051)**2-.009*v,u,.679+v+.028*u)
    loft('plate',[[plate(u,-.077),plate(u,.077)] for u in (-.203,-.193,-.176,-.152,0,.151,.177,.199,.203)],smooth=False)
    for sign in SIDES:
        tube('steel',[plate(u,sign*.073) for u in (-.203,-.193,-.176,-.152,0,.151,.177,.199,.203)],.0035,6)
        cyl('rust',(2.677,.142*sign,.73),(2.688,.142*sign,.73),.008,6,False)

# Galvanised bed rack. Four crossbars, demountable roof feet, ladder and tube.


def carrier():
    for x in BAR_X:
        box('steel',(x,0,2.218),(.062,1.852,.055),.009)
        for s in SIDES:
            box('abs',(x,.923*s,2.218),(.058,.017,.051),.006)
            box('iron',(x,s*.812,2.255),(.087,.102,.028),.008)
            if x<-1:
                box('iron',(x,s*.873,1.326),(.198,.163,.041),.009)
                rail('steel',(x,s*.885,1.34),(x,s*.808,2.244),.055,.065,.007)
                rail('iron',(x,s*.814,2.025),(x,s*.618,2.204),.037,.036,.004)
                for dx in (-.073,.073):
                    cyl('aluminium',(x+dx,s*.931,1.346),(x+dx,s*.931,1.359),.014,6,False)
                for z in (1.388,2.129):
                    yy=(.889-.085*(z-1.34))*s
                    cyl('iron',(x,yy,z),(x,yy+s*.042,z),.012,6,False)
            else:
                box('abs',(x,s*.697,2.05),(.164,.135,.074),.028)
                rail('iron',(x,s*.723,2.067),(x,s*.776,2.219),.093,.104,.009)
            box('iron',(x,s*.858,2.304),(.052,.044,.192),.008)
            box('rubber',(x,s*.857,2.393),(.057,.052,.037),.008)
    for s in SIDES:
        box('iron',(-.918,s*.813,2.171),(3.223,.054,.067),.01)
        rail('iron',(-2.447,s*.854,1.799),(-2.047,s*.812,2.184),.04,.035,.005)
        rail('steel',(-1.253,s*.834,1.846),(-1.513,s*.801,2.183),.04,.034,.004)
        for x in BAR_X:
            box('steel',(x,s*.846,2.185),(.105,.017,.079),.005)
            for dx in (-.033,.033):
                cyl('iron',(x+dx,s*.853,2.18),(x+dx,s*.866,2.18),.011,6,False)
    # guards at the cab end of the bed
    for i in range(-5,6):
        cyl('iron',(-1.247,i*.141,1.313),(-1.247,i*.141,1.965),.011,7)
    box('iron',(-1.247,0,1.974),(.043,1.673,.047),.007)
    box('iron',(-1.247,0,1.323),(.055,1.739,.037),.006)

def tie_web(x, path, width, stitched=True):
    # Woven tie-down section with a creased face, thickened long edges and a
    # tracer thread. Chart the ratchet route in the local cross-section.
    points=[V((x,y,z)) for y,z in path]
    rows=[]
    for i,p in enumerate(points):
        t=(points[min(len(points)-1,i+1)]-points[max(0,i-1)]).normalized()
        normal=X.cross(t)
        rows.append([p+X*(u*width)+normal*v for u,v in
                     [(-.5,-.002),(-.5,.002),(-.44,.003),(.11,.004),(.45,.003),(.5,.002),(.5,-.002)]])
    loft('webbing',rows,True,True)
    if stitched:
        tube('binding',[row[2] for row in rows],.0018,5)


def ladder():
    mid=sum(LADDER_ENDS)/2
    length=LADDER_ENDS[1]-LADDER_ENDS[0]
    for s in SIDES:
        y=-.567+s*.212
        box('aluminium',(mid,y,2.324),(length,.034,.131),.006)
        for z in (2.265,2.381):
            box('steel',(mid,y-s*.004,z),(length,.049,.018),.004)
        box('iron',(mid,y+s*.016,2.355),(length-.072,.006,.008))
        for x in LADDER_ENDS:
            box('rubber',(x,y,2.325),(.068,.063,.146),.014)
            box('webbing',(x,y-.032,2.329),(.036,.006,.098))
        for x in (-2.057,-.992,.76):
            box('ivory',(x,y-.018,2.325),(.108,.003,.053))
            box('rust',(x-.03,y-.020,2.326),(.016,.003,.048))
            for i in range(3): box('iron',(x+.011,y-.02,2.31+.011*i),(.046,.003,.004))
    for i in range(RUNG_COUNT):
        x=LADDER_ENDS[0]+(.286+i*.338)
        box('steel',(x,-.567,2.319),(.065,.422,.039),.015)
        for j in SIDES:
            y=-.567+.212*j
            cyl('iron',(x,y,2.32),(x,y+.022*j,2.32),.026,12,False)
            cyl('aluminium',(x,y+.021*j,2.32),(x,y+.026*j,2.32),.019,10,False)
    # Sealed pipe for spare whips / rods in the opposite cradle
    cyl('primer',(-2.477,.448,2.35),(.866,.448,2.35),.102,28)
    for x in (-2.494,.879):
        cyl('abs',(x-.044,.448,2.35),(x+.044,.448,2.35),.113,24,False)
        ring('steel',(x,.448,2.35),Y,Z,.113,.007,24,6)
        box('iron',(x,.349,2.35),(.05,.056,.041),.006)
    for x in BAR_X:
        box('abs',(x,.449,2.265),(.08,.274,.043),.012)
        tube('iron',[(x,.448+.121*cos(t*pi/18),2.344+.117*sin(t*pi/18)) for t in range(-4,23)],.013,7)
    for x in STRAPS:
        tie_web(x,[(-.816,2.168),(-.816,2.369),(-.799,2.394),(-.789,2.401),
                   (-.344,2.401),(.256,2.457),(.458,2.462),(.521,2.439),(.599,2.296),
                   (.661,2.222),(.491,2.195)],.047)
        box('webbing',(x,-.814,2.287),(.054,.019,.211),.005)
        box('iron',(x,-.835,2.306),(.067,.03,.071),.006)
        box('aluminium',(x,-.852,2.322),(.051,.018,.031),.005)
        cyl('steel',(x-.039,-.851,2.299),(x+.039,-.851,2.299),.011,8)
    for x in (-2.328,-1.346):
        tube('webbing',[(x+.045*cos(j*.39),-.833-.029*sin(j*.39),2.252+j*.003) for j in range(29)],.012,7)
        tube('webbing',[(x,-.827,2.263),(x+.028,-.831,2.187),(x+.106,-.83,2.163)],.015,6)

def workcase(pos,d,angle,mat):
    M=Euler((0,0,angle)).to_matrix()
    def local(m,x,y,z,d,r=0):
        box(m,V(pos)+M@V((x,y,z)),d,r,M)
    w,l,h=d
    local(mat,0,0,h*.444,(w,l,h*.875),.028)
    local('pitch',0,0,h*.875,(w+.006,l+.006,.018),.008)
    local(mat,0,0,h*.932,(w+.01,l+.008,h*.127),.018)
    for s in SIDES:
        local('abs',s*(w*.5-.031),0,h*.5,(.051,l+.024,h+.012),.012)
        local('steel',w*.287*s,-l*.5-.01,h*.843,(.052,.03,.092),.009)
        local('pitch',w*.287*s,-l*.5-.022,h*.833,(.03,.016,.041),.006)
        for j in (-1,0,1):
            local(mat,w*.5*s,j*l*.293,h*.364,(.019,.037,h*.664),.008)
    local('ivory',-.096,-l*.5-.004,.41*h,(.122,.011,.068))
    local('iron',0,-l*.5-.023,h*.626,(.162,.035,.039),.009)
    for s in SIDES:
        local('rubber',.069*s,-l*.5-.009,h*.626,(.026,.034,.047),.006)
    for i in range(3):
        local('rubber',-.109,-l*.5-.01,.41*h+(i-1)*.014,(.06+i*.014,.003,.006))

def cargo():
    workcase((-2.143,.353,.88),(.663,.748,.525),-.108,'case')
    workcase((-2.143,.329,1.419),(.577,.497,.365),.109,'retouch')
    workcase((-1.54,.04,.878),(.404,1.267,.572),.067,'steel')
    workcase((-2.089,-.448,.88),(.729,.744,.536),.027,'iron')
    # Spare reels, insulator rope and a draped loose lead
    for idx,(x,y,z,rad,mat) in enumerate([(-2.093,-.345,1.615,.183,'pitch'),(-2.118,-.691,1.602,.174,'rubber')]):
        for k in range(5):
            p=V((x+.008*cos(k),y+.028*k,z+.006*sin(k)))
            ring(mat,p,X,Z,rad+.002*k,.016,29,6)
        for j in (0,2.1,4.19):
            point=V((x+rad*cos(j),y+.053,z+rad*sin(j)))
            box('webbing' if idx else 'brine',point,(.049,.176,.045),.009,(0,-j,0))
    tube('tire',[(-2.097,-.651,1.444),(-2.293,-.65,1.427),(-2.404,-.573,1.374),(-2.457,-.513,1.108)],.015,8)
    # Webbing down to the bed, buckle loops
    for x in BED_STRAPS:
        if x<-1.72:
            route=[(-.979,1.175),(-.971,1.331),(-.849,1.431),(-.798,1.443),(-.151,1.443),
                   (-.043,1.493),(.032,1.761),(.074,1.804),(.539,1.804),(.611,1.772),
                   (.782,1.518),(.968,1.279),(.963,1.17)]
        else:
            route=[(-.979,1.175),(-.971,1.331),(-.651,1.465),(-.582,1.477),(.655,1.477),
                   (.708,1.466),(.968,1.279),(.963,1.17)]
        tie_web(x,route,.039)
        for s in SIDES:
            box('iron',(x,.968*s,1.194),(.071,.028,.063),.009)
            tube('steel',[(x-.029,s*.983,1.188),(x,s*1.007,1.221),(x+.029,s*.983,1.188)],.008,6)

# --- Wind shapes and animation

def gust(f):
    return sum(amplitude*exp(-((f-t)/w)**2) for t,amplitude,w in zip(GUSTS,(.87,1,.76),(7,8.6,5.4)))

def moving_mesh(name,maker,step):
    # Relative shape weights partition unity. Keyed at construction, works with
    # disabled auto-execution and on randomly distributed farm frames.
    global a
    a=Assembly(name)
    maker(0)
    ob=a.flush()
    ob.shape_key_add(name='TRUCK_rest',from_mix=False)
    ob.data.shape_keys.name=PFX+name+'_cache'
    for f in range(0,base.FRAMES[1]+step,step):
        a=Assembly(name)
        maker(f)
        key=ob.shape_key_add(name='TRUCK_f%03d'%f,from_mix=False)
        key.data.foreach_set('co',[c for p in a.v for c in p])
        for df,val in [(-step,0),(0,1),(step,0)]:
            key.value=val
            key.keyframe_insert('value',frame=f+df)
    action=ob.data.shape_keys.animation_data.action
    action.name=PFX+name+'_gust'
    for fc in action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'
    return ob

def fly(f):
    # Tarpaulin pinned at its rear and far edges. The cut free corner peels
    # upward towards the cab. Reinforced hem follows the same surface.
    g=gust(f)
    def tarpaulin(u,v):
        w=u**.839*v**1.57
        h=sin(9*u-4*v-.427*f-1.7*sin(.14*f))+ .42*cos(6*v-14*u+.619*f)
        billow=w*(.089+.241*g+(.065+.059*g)*h)
        slit=.102*max(0,1-abs(u-.884)*31)**.69*v**7
        x=-2.481+.124*(1-u)*min(1,v*1.59)**2+1.008*u+billow*.146+.019*v*sin(9*u+5*v)
        y=-.078-.912*v+.022*sin(9*u+1.4)*v**3+.116*billow+slit
        z=1.524+.175*(1-v)+.355*exp(-((u-.342)/.359)**4)*(1-.077*v)
        z+=.024*sin(u*33+v*7)+.017*sin(u*16-v*9)+.013*sin(47*v+9*u)
        z-=(.084+.193*exp(-((u-.328)/.344)**4))*v**6
        # clearance under the diagonal bed brace
        z-=.069*exp(-((u-.34)/.192)**2-((v-.81)/.139)**2)
        z+=.125*g*sin(pi*u)**2*v**2.6
        z+=billow+(.051+.031*g)*sin(13*u-4*v-f*.32)*v**2*u
        # Fixed support at the bed rail limits downward travel in a lull.
        depth=z-1.446
        z=1.446+(depth+sqrt(depth*depth+.0027))*.5
        return V((x,y,z))
    rows=[[tarpaulin(i/43,j/24) for i in range(44)] for j in range(25)]
    loft('fly',rows,flip=True)
    # Stitched reinforcement along the loose edge. The notch stays open.
    loft('binding',[[tarpaulin(i/43,v)+V((0,-.004,.004)) for i in range(44)]
                    for v in (.939,.956,.983,.998)],flip=True)
    for pts in [rows[-1],[row[-1] for row in rows],[row[0] for row in rows]]:
        tube('fly',pts,.011,6)
    tube('stitch',[tarpaulin(i/43,.992)+V((0,-.008,.004)) for i in range(44)],.0045,5)
    # Rolled rope bead, rain seams and a patched corner. Every thread
    # uses the same time sample as its cloth, including the ripped selvage.
    for j in (.173,.62):
        tube('fly',[tarpaulin(j,k/24)+.004*Z for k in range(25)],.006,5)
    patch=[[tarpaulin(.529+i*.044,.799+j*.04)+V((.004,-.009,.008)) for i in range(5)] for j in range(5)]
    loft('cloth',patch,flip=True)
    for u in (.103,.353,.583,.84,.967):
        p=tarpaulin(u,.966)
        along=(tarpaulin(u+.002,.966)-p).normalized()
        normal=(tarpaulin(u,.964)-p).cross(along).normalized()
        right=along.cross(normal).normalized()
        ring('steel',p-normal*.006,along,right,.017,.0065,12,5)
        cyl('pitch',p-normal*.008,p-normal*.01,.012,10,False)
    for u,anchor in [(.103,(-2.397,-1.007,1.221)),(.353,(-1.995,-1.007,1.221))]:
        p=tarpaulin(u,.966)
        q=V(anchor)
        tube('webbing',[q,q.lerp(p,.37)-Y*.011,q.lerp(p,.817)-Y*.014,p,p+Y*.032],.009,7)
    for i in range(4):
        p=tarpaulin(.858+i*.012,.999)
        tube('stitch',[p,p+V((.012,-.006,-.013)),p+V((.018+.008*i,-.014,-.035+.012*sin(f*.51+i)))],.0024,4)


    # The ripped outer return of the fly has blown outboard of the rack.
    # Integrate tangent directions instead of stretching the loose end.
    # The leading 15 cm rolls over the edge into a vertical fold. A wave
    # propagates into the torn corner, lagging the broad pressure change.
    rag=[]
    p=tarpaulin(1,.916)
    for j in range(31):
        t=j/30
        phase=14.4*t-.797*f+.68*sin(.175*f)
        wave=sin(phase)+.41*sin(8.11*t-.503*f+.85)
        root=max(0,1-4.8*t)**2
        free=min(1.,t*3.74)
        theta=-.246+.349*gust(f-2)+.106*sin(.294*f-2.16*t)+(.339+.219*g)*wave
        theta*=.38+.62*free
        turn=.372+.844*free+.528*sin(8.71*t-.474*f+.91)*free
        along=X*cos(theta)+Z*sin(theta)
        up=Z*cos(theta)-X*sin(theta)
        across=-Y*cos(turn)-up*sin(turn)
        normal=along.cross(across)
        scale=.136*(1+.132*sin(7*t))*(1-.193*t**3)
        row=[]
        for k in range(11):
            u=k/5-1
            fray=(.02*cos(k*2.66)-.132*exp(-((u-.39)/.184)**2)-.026*u)*t**7
            fold=.019*sin(6*u+2.4*t+wave)+.011*sin(11*u+5*t-.56*f)
            q=p+across*scale*u+along*fray+normal*fold
            if j<7: q=q.lerp(tarpaulin(1,.916+.084*u),root)
            row.append(q)
        rag.append(row)
        p+=along*(.0391 if j>5 else .0164)
        p.y+=(-1.092-p.y)*(.321 if j<6 else .11)+.007*sin(9*t-.347*f)
    # A waxed seam is turned out toward the gate.
    loft('fly',rag,flip=True)
    loft('stitch',[[q[k]-.004*Y for k in (0,1)] for q in rag[4:]])
    for k in (0,10):
        tube('binding',[row[k] for row in rag],.008,5)
    loft('patch_tape',[[row[k]-.005*Y+.001*Z for k in (7,8,9)] for row in rag[2:]])
    for k in (1,4,7,8,10):
        p=rag[-1][k]
        tube('stitch',[p,p+.023*X-.004*Z,p+(.049+.014*sin(k))*X+.026*sin(f*.81+2*k)*Z],.0034,4)
    # A dull brass eyelet on the folded-over intact edge, with broken elastic
    # still through the eye. The other end remains knotted to the bed cleat.
    c=rag[-5][2]
    d=(rag[-4][2]-rag[-6][2]).normalized()
    e=(rag[-5][4]-rag[-5][0]).normalized()
    n=d.cross(e).normalized()
    e=n.cross(d)
    ring('reflector',c,d,e,.02,.007,12,5)
    cyl('pitch',c-.009*n,c+.009*n,.013,10)
    for i,p in enumerate([c,V((-1.424,-1.015,1.221))]):
        line=[p]
        for j in range(17):
            t=j/16
            theta=-1.104+.847*gust(f-3+i)+.589*t+.417*sin(9*t-.716*f+i*1.68)
            theta+=.317*sin(16*t-.959*f+i)*t
            yaw=-.578*exp(-t*7)+.173*sin(6*t-.41*f+i)
            q=V((cos(theta)*cos(yaw),cos(theta)*sin(yaw),sin(theta)))
            if q.y>0: q.y*=.32
            line.append(line[-1]+q.normalized()*(.021 if i==0 else .045))
        tube('rescue' if not i else 'safety',line,.0096,6)
        tube('rubber',line[1:4],.0148,6)
        tube('stitch',line[-3:],.0099,5)
        for k in (-1,1):
            tip=line[-1]
            tube('stitch',[tip,tip+.019*q,tip+.044*q+.013*Z*k],.0031,4)

def lash_repair():
    # The second broken end is anchored at the webbing cleat on the bed.
    p=V((-1.424,-1.015,1.221))
    box('iron',p+.031*Y,(.071,.067,.101),.006)
    cyl('steel',p+.012*Y,p-.015*Y,.014,7,False)
    tube('safety',[p+V((.032*cos(t*.553),-.019*sin(t*.553),.024*sin(t*.548)+.001*t)) for t in range(21)],.009,5)


def flying_tail(f):
    # Free end from front ratchet. Integrate the direction for constant length.
    rows=[]
    p=V((STRAPS[-1],-.855,2.304))
    g=gust(f)
    for i in range(33):
        t=i/32
        twist=(sin(8*t-.31*f)*.81+.41)*min(1,t*6)
        cross=V((0,.036*sin(twist),.036*cos(twist)))
        rows.append([p-cross,p+cross])
        a1=.46*sin(12*t-.54*f+.96*cos(.24*f))+.32*sin(9*t-.311*f)+.12*sin(.257*f)
        a1+=(-.603+.735*g)*(1-t*.52)
        a2=-.268+.434*min(t*1.6,1.)+.173*sin(11*t-.43*f)-.047*sin(.132*f)
        p+=.0251*V((cos(a1)*cos(a2),cos(a1)*sin(a2),sin(a1)))
    loft('webbing',rows)
    loft('patch_tape',[[row[0].lerp(row[1],u)-.003*Y for u in (.04,.259)] for row in rows])
    loft('rubber',[[p-.003*Y for p in row] for row in rows[-8:-5]])
    for i in range(5):
        p=rows[-1][0].lerp(rows[-1][1],i/4)
        delta=(rows[-1][0]-rows[-2][0]).normalized()
        tube('webbing',[p,p+.018*delta,p+(.03+.012*cos(2*i))*delta+.008*sin(f*.91+i)*Z],.0027,4)
    tube('ivory',[row[0] for row in rows],.0027,5)
    tube('webbing',[row[1] for row in rows],.0035,5)

# Accumulation, scour and melt. Displacement in world scale on explicit geometry,
# with finer crystalline bump in the material. Five to fifteen cm of accumulation
# on the lee side of the windscreen and against the ladder feet.


def fb(x,y,z,scale):
    return coherent(V((x*scale,y*scale,z*scale)),noise_basis='PERLIN_ORIGINAL')


def snowfield(mat,host,depth,seed,ny=43,nx=33):
    rows=[]
    for i in range(nx+1):
        u=i*2/nx-1
        row=[]
        for j in range(ny+1):
            v=j*2/ny-1
            # round corners. Compression gathers vertices along curled edges.
            uu=sin(u*1.51); vv=sin(v*1.51)
            du=uu*(1-.082*vv**10)
            dv=vv*(1-.072*uu**10)
            x,y,z=host(du,dv)
            xi,yi=x+seed,y-2*seed
            n=fb(xi,yi,0,3.3); k=fb(xi,yi,0,13); d=fb(xi,yi,0,37)
            edge=(1-(abs(uu)**8+abs(vv)**8-abs(uu*vv)**8))**.42
            over=.062*n+.032*k+.011*d
            h=(.887+.22*n+.19*k+.057*d+.127*vv+.16*sin(2*x+y*3.3))*depth
            row.append((x+over*uu**7,y+over*vv**7,z+h*edge+(.027*n+.011*k+.006*d)*(1-edge)-.031*(1-edge)))
        rows.append(row)
    loft(mat,rows,flip=True)
    for edge in [rows[0],list(reversed(rows[-1])),[r[0] for r in rows[::-1]],[r[-1] for r in rows]]:
        mid=V(rows[nx//2][ny//2])
        loft(mat,[edge,[(x+.081*(mid.x-x),y+.081*(mid.y-y),z-.017) for x,y,z in edge]])


def roof(u,v):
    return -.115+.994*u,.933*v,2.033-.011*v*v-.022*u*u+.028*sin(5*v-2*u)

def snow_caps():
    hood_drift()
    snowfield('snow',roof,.129,5,46,37)
    for s in SIDES:
        for i in range(16):
            x,y,z=roof(rng.uniform(-.95,.955),s*rng.uniform(.878,.985))
            ell('snow',(x,y,z+.022),(.134,.052,rng.uniform(.021,.066)),10,5,.715,.185)
        ell('rime',(1.129,s*1.148,1.565),(.103,.143,.048),16,7,.62,.119)
        ell('snow',(1.119,s*1.147,1.597),(.116,.152,.063),18,8,.654,.129)
        for j in range(6):
            ell('rime',(1.203,s*rng.uniform(1.08,1.246),rng.uniform(1.513,1.579)),(.022,.031,.042),8,4,.87,.22)
        for x in (-.881,.029):
            ell('snow',(x+.01,s*1.007,1.181),(.095,.044,.024),11,5,.75,.18)


def blade(v,t,width,offset):
    return [screen(v+width*(i/16-.5),t-.177*width*(i/16-.5)+.009*sin(i*pi/16),offset) for i in range(17)]

def wipers():
    for v,t,width in WIPERS:
        b=screen(v+.394,.051,.04)
        p=screen(v,t,.037)
        cyl('abs',b-.036*Z,b+.015*Z,.031,12)
        cyl('steel',b+.014*Z,b+.019*Z,.016,6,False)
        start=len(a.v)
        tube('iron',[b,b-.057*Y+.017*Z,b-.165*Y+.041*Z,p+V((.027,.02,.026)),p],.012,8)
        tube('abs',blade(v,t,width,.014),.0115,7)
        tube('rubber',blade(v,t,width*.981,.005),.007,6)
        tube('iron',[screen(v+u,t-u*.18,.019+.023*(1-abs(u/.284))) for u in (-.284,-.172,-.046,.069,.198,.284)],.0095,7)
        box('abs',p,(.042,.083,.037),.009,(0,.742,0))
        for j in range(4):
            u=v-.324+.18*j
            pts=blade(u,t-.016-(u-v)*.18,rng.uniform(.092,.161),.011)
            tube('ice',pts,.005,5)
            tube('snow',blade(u,t+.021-(u-v)*.18,rng.uniform(.051,.157),.019),rng.uniform(.006,.014),6)

        if v<0:
            # The passenger blade has been pulled away from the frozen seal.
            # Hinge the entire frame and its ice, leaving the spindle fixed.
            axis=(p-b).cross(X+Z).normalized()
            rot=Matrix.Rotation(.742,3,axis)
            for i in range(start,len(a.v)):
                a.v[i]=b+rot@(V(a.v[i])-b)
                if a.norm[i]!=(0.,0.,0.): a.norm[i]=tuple(rot@V(a.norm[i]))

def sweep(v):
    # The tip arcs cross, leaving a wet triangular cusp under the rear-view mirror.
    out=.094
    for pivot,radius,top,stop in SWEEP:
        amp=sqrt(max(0,1-((v-pivot)/radius)**2))
        # Nearly vertical stop at the driver's A-post and centre of the screen
        limit=max(0,min(1,1-(v-stop)/.061))
        out=max(out,.087+top*amp*limit)
    return out


def windshield_snow():
    rows=[]
    for i in range(171):
        v=i/85-1
        bound=min(.929,sweep(v)+.014*fb(v,2,3,29)+.009*sin(61*v))
        row=[]
        for j in range(17):
            u=j/16
            t=bound+(1.017-bound)*u
            z=(.004+.034*max(0,u-.34)+.043*u**6+.009*fb(v,t,1,10)+.007*fb(v,t,2,28))
            row.append(screen(v,t,z))
        rows.append(row)
    loft('rime',rows,flip=True)
    rows=[]
    for i in range(108):
        v=2*i/107-1
        bound=min(.981,sweep(v)+.067+.078*fb(v,2,4,7)+.036*fb(v,2,0,19))
        row=[]
        for j in range(11):
            t=bound+(1.03-bound)*j/10
            depth=.012+.07*(j/10)**.7+.024*fb(v,t,5,9)+.021*fb(v,t,3,18)
            row.append(screen(v,t,depth))
        rows.append(row)
    loft('snow',rows,flip=True)
    for j in range(2):
        pts=[]
        for i in range(231):
            v=i/115-1
            edge=sweep(v)-.007-j*.025
            pts.append(screen(v,max(.03,edge),.004))
        tube('melt' if j==0 else 'wipe_film',pts,.005 if j==0 else .003,5)
    for j in range(37):
        v=rng.uniform(-.985,.985)
        t=sweep(v)+rng.uniform(-.026,.037)
        ell('rime',screen(v,t,.009),(.008,rng.uniform(.005,.021),.009),7,4,.711,.351)
    for j in range(35):
        v=rng.uniform(-1,1)
        t=rng.uniform(.032,.109)
        p=screen(v,t,.024)
        ell('rime' if j%3==0 else 'snow',p,(.063,rng.uniform(.044,.123),rng.uniform(.019,.041)),10,5,.783,.21,Euler((0,.748,0)).to_matrix())
    # Windward crust on the rear quarter, thin melt tracks along B-posts.
    for s in SIDES:
        def win(x,z,d): return V((x,s*(.932-(z-1.304)*.156+d),z))
        for l,r in [(-.932,-.699),(-.667,-.249),(-.117,.708)]:
            top=[]; bottom=[]
            for i in range(26):
                x=l+(r-l)*i/25
                h=1.897-(.334 if l<-.91 else .068)*(.55+.47*cos(x*11))
                h+=.048*fb(x,3,7,13)+.032*fb(x,5,7,37)
                t=1.364+.021*sin(17*x+1.44*s)+.035*fb(x,3,7,17)
                top.append([win(x,h,.002),win(x,h+.019,.012),win(x,1.91,.024),win(x,1.941,.022)])
                bottom.append([win(x,t,.003),win(x,t-.013,.01),win(x,1.327,.024),win(x,1.31,.021)])
            loft('rime',top,flip=s<0)
            loft('rime',bottom,flip=s>0)
        for j in range(15):
            x=rng.uniform(-.909,1.164)
            ell('snow',win(x,1.326,.032),(rng.uniform(.047,.154),.025,rng.uniform(.014,.034)),9,5,.713,.188)

def frozen_tip(p,r,h):
    bias=V((.063*h,.018*h,0))
    tube('ice',[V(p)+Z*.007,V(p)-Z*.013,V(p)-Z*h*.401+bias*.4,V(p)-Z*h*.806+bias*.83,V(p)-Z*h+bias],
         [r*.79,r,r*.58,r*.31,.0016],7)
    ell('ice',V(p)-Z*h+bias,(.0035,.0035,.005),6,3)


def bumper_snow():
    for s in SIDES:
        for k in range(2):
            rows=[]
            for i in range(79):
                v=i/78
                y=s*(.392+.609*v if k==0 else .142+.836*v)
                n=fb(y,4,k,9); m=fb(y,4,k,31)
                z=.82+.061*abs(y)**5 if k==0 else .549+.051*abs(y)**5
                x=bump_x(y)-.028
                h=.047+.018*sin(y*19)+.067*n+.026*m if k==0 else .018+.015*sin(y*24)+.025*n+.017*m
                h=max(.003,h)*sin(v*pi)**.37+.002
                row=[]
                for j in range(17):
                    t=TAU*j/17
                    d=fb(y,k,cos(t)*.132,27)
                    u=power(cos(t),.67)
                    r=(.051+.42*h) if k==0 else .035
                    row.append((x+(.96*u-.22)*r+.013*d,y+.005*d,z+h*(power(sin(t),.818)+.217+.31*d)-.017*max(u,0)**2))
                rows.append(row)
            loft('snow' if k==0 else 'slush',rows,True,True,True,s>0)
        for i in range(20):
            y=s*rng.uniform(.53,.984)
            z=.821+.064*abs(y)**5
            h=.016+.026*abs(y)**2+.023*exp(-((y+.561)/.09)**2)
            ell('snow' if i%4 else 'rime',(bump_x(y)-rng.uniform(.018,.043),y,z+rng.uniform(-.018,.009)),
                (rng.uniform(.023,.057),rng.uniform(.029,.07),h*rng.uniform(.47,1.16)),11,6,.823,.137)
        for i in range(13):
            y=s*rng.uniform(.18,.993)
            z=.554+.044*abs(y)**5
            ell(rng.choice(['slop','slush','slush','rime']),(bump_x(y)-.043,y,z),(.027,rng.uniform(.021,.062),rng.uniform(.011,.028)),9,4,.788,.211)
        for j in range(FROZEN_BUMPER_TIPS):
            y=s*rng.uniform(.187,.967)
            z=.549+.044*abs(y)**5
            frozen_tip((bump_x(y)-.046,y,z),rng.uniform(.006,.017),rng.uniform(.038,.14))
        for j in range(FROZEN_LIGHT_TIPS):
            y=s*rng.uniform(.63,.932)
            frozen_tip((front_x(y)+.004,y,1.233),rng.uniform(.005,.012),rng.uniform(.034,.101))
        for j in range(FROZEN_MIRROR_TIPS):
            frozen_tip((1.143+rng.uniform(-.047,.04),s*1.236,1.426),rng.uniform(.005,.013),rng.uniform(.046,.116))
    for i in range(23):
        y=rng.uniform(-.517,.539)
        z=rng.choice([.858,1.008,1.142])-.027*y*y+.023
        ell('rime' if i%2 else 'snow',(front_x(y),y,z),(.018,rng.uniform(.023,.082),rng.uniform(.008,.023)),8,4,.73,.233)
    for i in range(7):
        y=rng.uniform(-.189,.184)
        ell('slush',(2.661,y,.774+.021*y),(.021,rng.uniform(.023,.071),rng.uniform(.008,.017)),8,4,.71,.236)

def rack_snow():
    for s in SIDES:
        ell('snow',(-1.901,s*.888,1.328),(.772,.122,.046),29,8,.58,.068)
        for j in range(15):
            x=rng.uniform(-2.534,-1.18)
            ell('rime' if j%3==0 else 'snow',(x,s*rng.uniform(.897,.958),1.341),
                (rng.uniform(.051,.189),.068,rng.uniform(.02,.052)),9,5,.723,.181)
    for y in (-.782,-.354,.451):
        for j in range(25):
            x=rng.uniform(-2.533,.969 if y<0 else .82)
            z=2.398 if y<0 else 2.444
            h=.012+.036*rng.random()
            ell('snow',(x,y+rng.uniform(-.015,.015),z+.011*sin(x*8)),(rng.uniform(.075,.209),h*(1.16 if y<0 else 2.31),h),10,5,.691,.168)
    for j in range(RUNG_COUNT):
        x=LADDER_ENDS[0]+(.286+j*.338)
        ell('snow',(x,-.572,2.347),(.043,.197,rng.uniform(.023,.047)),10,5,.711,.156)
    for j in range(FROZEN_RACK_TIPS):
        x=rng.choice(BAR_X)+rng.uniform(-.031,.031)
        frozen_tip((x,-.919,2.208),rng.uniform(.006,.018),rng.uniform(.037,.113))
    ell('snow',(-2.104,.383,1.792),(.301,.217,.063),17,7,.634,.112)
    ell('snow',(-1.549,.305,1.464),(.213,.443,.076),17,7,.689,.128)
    ell('snow',(-2.583,.021,1.287),(.081,.842,.071),19,7,.551,.096)

# Height of the salt tide follows both tyre plumes. A dry pale lip above a wet,
# dark rocker, hard chips on top. Coordinates remain in local metres in all batches.


def road_film(mat,amount=1,paint=False):
    nt=mat.node_tree
    p=craft.principled(mat)
    def op(name,x,y=None,clip=False): return craft._math(nt,name,x,y,clamp=clip)
    def plus(x,y): return op('ADD',x,y)
    def times(x,y): return op('MULTIPLY',x,y)
    def minus(x,y): return op('SUBTRACT',x,y)
    def gate(x,mid,sharp):
        return op('ADD',times(minus(x,mid),sharp),.5,True)
    pos=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos,sep.inputs[0])
    x,y,z=sep.outputs
    def noise(scales,detail=3):
        mapping=nt.nodes.new('ShaderNodeVectorMath')
        mapping.operation='MULTIPLY'
        nt.links.new(pos,mapping.inputs[0])
        mapping.inputs[1].default_value=scales
        return craft._noise(nt,1,detail,coords=mapping.outputs[0],rough=.655).outputs[0]
    big=noise((3.4,3.4,8.74),5)
    grain=noise((78,78,93))
    stream=noise((45,45,5.1))
    small=noise((17,17,27),5)
    tide=plus(.714 if paint else .603,times(.15 if paint else .195,gate(x,.541,1.13)))
    tide=plus(tide,times(.28,gate(x,-1.76,-1.96)))
    height=minus(z,tide)
    height=plus(height,times(.43,minus(big,.5)))
    height=plus(height,times(.35,minus(small,.5)))
    height=plus(height,times(.27,minus(grain,.5)))
    low=gate(height,.015,-11.8)
    water=gate(height,-.118,-13)
    dry=gate(op('ABSOLUTE',minus(height,.054)),.038,-18)
    # Hard spatter and a vertical film below handles and rolled lips
    stain=times(gate(stream,.554,11.5),gate(z,1.254,-9.2))
    salt=plus(times(dry,.83),times(stain,.224 if paint else .16))
    salt=times(salt,plus(.39,times(.61,gate(grain,.544,16))))
    mask=times(amount,low)
    col=craft._source(nt,p.inputs['Base Color'])
    muddy=craft._mix_color(nt,gate(grain,.56,9),(.067,.055,.042),(.217,.195,.154))
    col=craft._mix_color(nt,mask,col,muddy)
    col=craft._mix_color(nt,times(salt,amount),col,(.511,.481,.395))
    if paint:
        leach=times(gate(plus(times(small,.43),grain),.862,16),gate(z,.992,-4))
        col=craft._mix_color(nt,times(leach,.54),col,(.235,.136,.058))
        col=craft._mix_color(nt,times(stain,.337),col,(.104,.056,.028))
        # Wind splash dries to an irregular pale rim beneath the horizontal
        # crease. Snowmelt runs vertically through it from the sills.
        plume=gate(plus(small,times(big,.54)),.819,12)
        runoff=times(gate(z,1.385,-9),gate(z,.819,9))
        crust=times(times(runoff,plume),gate(plus(grain,times(stream,.514)),.814,18))
        col=craft._mix_color(nt,times(.496,crust),col,(.613,.586,.503))
        col=craft._mix_color(nt,times(gate(big,.611,8),.32),col,(.201,.131,.081))
    nt.links.new(col,p.inputs['Base Color'])
    rough=craft._source(nt,p.inputs['Roughness'],'VALUE')
    rough=plus(rough,times(.321,salt))
    rough=minus(rough,times(.23,water))
    if paint:
        rough=minus(rough,times(.31,times(stain,runoff)))
    nt.links.new(op('MAXIMUM',rough,.135),p.inputs['Roughness'])
    # Grit sits proud of the water film.
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.0019
    bump.inputs['Strength'].default_value=.49
    nt.links.new(times(plus(salt,mask),grain),bump.inputs['Height'])
    if p.inputs['Normal'].is_linked:
        nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    nt.links.new(bump.outputs['Normal'],p.inputs['Normal'])

def water_spots(mat,muddy=False):
    nt=mat.node_tree
    p=craft.principled(mat)
    large=craft._noise(nt,9,5,seed=7).outputs[0]
    small=craft._noise(nt,104,4,seed=13).outputs[0]
    def op(name,x,y=None,clip=False): return craft._math(nt,name,x,y,clamp=clip)
    grain=op('ADD',op('MULTIPLY',large,.41),op('MULTIPLY',small,.59))
    mask=op('MULTIPLY',op('SUBTRACT',grain,.567),9.51,True)
    heavy=op('MULTIPLY',op('SUBTRACT',grain,.614),13,True)
    mt=craft._source(nt,p.inputs['Base Color'])
    tint=(.505,.402,.262) if muddy else (.613,.646,.68)
    nt.links.new(craft._mix_color(nt,op('MULTIPLY',heavy,.56),mt,tint),p.inputs['Base Color'])
    rough=craft._source(nt,p.inputs['Roughness'],'VALUE')
    nt.links.new(op('ADD',rough,op('MULTIPLY',mask,.45),True),p.inputs['Roughness'])
    if p.inputs['Alpha'].default_value<1:
        alpha=p.inputs['Alpha'].default_value
        nt.links.new(op('ADD',alpha,op('MULTIPLY',mask,.49),True),p.inputs['Alpha'])
    b=nt.nodes.new('ShaderNodeBump')
    b.inputs['Distance'].default_value=.001
    b.inputs['Strength'].default_value=.38
    nt.links.new(mask,b.inputs['Height'])
    nt.links.new(b.outputs[0],p.inputs['Normal'])

# --- Transfers, salt and repaired panels

def finish_paint():
    for mat in ('oxide','retouch','faded','sill'):
        road_film(mats[mat],.926,True)
    for mat in ('abs','iron','tire','tread','steel'):
        road_film(mats[mat],.337 if mat in ('tire','tread','steel') else .563)
    for mat in ('lens','smoke','amber','glass','ivory','windscreen'):
        water_spots(mats[mat],mat not in ('glass','windscreen'))
    material('stencil',(.671,.604,.449),.52,.11,1.3,.53)
    material('undercoat',(.144,.105,.075),.54,.17,1.11)
    material('rubbed',(.459,.158,.072),.38,.14,.73,.6)
    material('reflector',(.77,.36,.029),.27,.34,.18,.17,.41)

def flank(x,z,s,depth=.003):
    return V((x,side_y(x,z,s)+depth*s,z))

def chip(x,z,s,w,h,material='primer',depth=.005,tilt=.0):
    # A long nick in the lacquer, with the brown undercoat showing around it
    depth=.001+.203*depth
    ps=[]
    n=9
    for j in range(n):
        t=j*TAU/n
        scale=rng.uniform(.48,1.31)
        dx=w*scale*cos(t)
        ps.append((dx,h*scale*sin(t)+tilt*dx))
    for m,f,d in [('undercoat',1.31,depth),(material,1.,depth+.00069)]:
        poly=[flank(x+u*f,z+v*f,s,d) for u,v in ps]
        poly.append(flank(x,z,s,d))
        a.add(m,poly,[(i,(i+1)%n,n)[::(-s)] for i in range(n)])

def salt_streaks(s):
    for x0,x1,z0,theta in [(-1.073,-.237,.695,.045),(-.144,.878,.717,.069),
                          (1.069,1.803,1.077,-.031),(-2.518,-1.943,.961,.088)]:
        for layer in range(3):
            start=rng.uniform(.003,.46)
            end=rng.uniform(.61,.989)
            rows=[]
            for i in range(34):
                t=start+(end-start)*i/33
                x=x0+(x1-x0)*t
                z=z0+theta*t+.023*layer+.005*sin(t*11)+rng.uniform(-.006,.006)
                h=.0035*rng.uniform(.15,2.3)*sin(pi*i/33)**.499+.0007
                rows.append([flank(x,z-h,s,.002),flank(x,z+h,s,.002)])
            loft('brine' if layer==1 else 'undercoat',rows)
    for j in range(52):
        x=rng.uniform(-1.037,.79)
        z=.69+.079*x+rng.uniform(-.08,.205)
        chip(x,z,s,rng.uniform(.002,.019),rng.uniform(.0018,.011),rng.choice(['brine','slop','undercoat']),.008,rng.uniform(-.08,.15))
    # Rubbed door edges and the tips of horizontal creases
    for x,z in [(-.162,.87),(-.146,1.184),(.87,.877),(.923,1.183),(-.758,1.096),(.061,1.089),
                (1.067,1.026),(1.352,1.092),(2.199,.876),(1.797,1.143),(-.51,.836),(-.466,.847),(-.316,.864)]:
        chip(x,z,s,rng.uniform(.008,.038),rng.uniform(.004,.013),'primer',.009,rng.uniform(-.17,.18))
    for i in range(4): chip(1.067+i*.025,.887-.015*i,s,.034,.009,'steel',.009,-.36)

def fleet_number(s):
    # Hand-cut, split stencils with chips and a thin faded safety stripe
    digits=[
        [(.018,.17),(.064,.206),(.104,.206),(.104,.013),(.057,.013),(.057,.153),(.018,.125)],
        [(.143,.206),(.273,.206),(.273,.172),(.143,.172)],
        [(.224,.164),(.272,.164),(.203,.013),(.155,.013)]]
    for shape in digits:
        pts=[flank(.427-s*(x-.14),z+.807,s,.0021) for x,z in shape]
        a.add('stencil',pts,[tuple(reversed(range(len(pts))))])
    for j in range(19):
        x=rng.uniform(.31,.561); z=rng.uniform(.848,1.004)
        chip(x,z,s,rng.uniform(.001,.01),rng.uniform(.001,.004),'oxide',.009,.064)
    for lo,hi in [(-1.092,-.245),(-.16,.88),(1.127,2.221),(-2.45,-1.194)]:
        for z,w,c in [(1.077,.024,'stencil'),(1.056,.008,'reflector')]:
            rows=[]
            for i in range(24):
                x=lo+(hi-lo)*i/23
                z0=z+.011*x
                rows.append([flank(x,z0-w*.5,s,.002),flank(x,z0+w*.5,s,.002)])
            loft(c,rows,flip=s<0)
            for j in range(5):
                chip(rng.uniform(lo,hi),z+.011*(lo+hi)*.5,s,rng.uniform(.004,.03),rng.uniform(.002,.008),'oxide',.007,.027)

def paint_transfers():
    for s in SIDES:
        salt_streaks(s)
        fleet_number(s)

def side_hardware():
    for s in SIDES:
        # Lower cladding, faded old red/white reflective segments and rocker screws
        for lo,hi in [(-1.027,-.221),(-.169,.912)]:
            x=(lo+hi)*.5
            box('sill',(x,s*.945,.576),(hi-lo,.052,.13),.024)
            box('abs',(x,s*.971,.594),(hi-lo-.018,.023,.046),.009)
            box('iron',(x,s*.981,.606),(hi-lo-.053,.008,.013),.003)
            for j in range(4):
                xx=lo+.046+(hi-lo-.088)*j/3
                cyl('steel',(xx,s*.965,.555),(xx,s*.979,.555),.008,6,False)
            for j in range(5):
                xx=lo+.064+.104*j
                box('stencil' if j%2 else 'red',(xx,s*.972,.547),(.099,.005,.021),.001)
        for i in range(16):
            x=rng.uniform(-.925,.941)
            ell('slush' if i%3 else 'snow',(x,s*.984,.4),(rng.uniform(.037,.167),.055,rng.uniform(.017,.05)),10,5,.72,.231)
        for i in range(FROZEN_RUNNING_TIPS):
            x=rng.uniform(-1.008,.949)
            frozen_tip((x,s*1.01,.345),rng.uniform(.006,.016),rng.uniform(.034,.13))
        # Marker surround and black recessed fender vent
        x=1.283
        box('sill',(x,s*.966,1.153),(.213,.04,.067),.019)
        box('pitch',(x,s*.983,1.153),(.196,.024,.052),.011)
        for j in range(7):
            xx=x-.074+.024*j
            box('iron',(xx,s*.996,1.154),(.01,.011,.042),.003,(0,.297,0))
        box('reflector',(x+.067,s*.997,1.155),(.032,.015,.041),.006)
        # locking fuel door on left, blanked connection on opposite side
        cx=-2.305 if s>0 else -2.279
        radius=.091 if s>0 else .059
        y=s*.961
        cyl('pitch',(cx,y,.949),(cx,y+s*.019,.949),radius,24,False)
        cyl('retouch' if s>0 else 'iron',(cx,y+s*.018,.949),(cx,y+s*.027,.949),radius-.011,24,False)
        cyl('steel',(cx-.018,y+s*.025,.949),(cx-.018,y+s*.032,.949),.012,8,False)

# Spring mount is fixed through the offside bonnet seam and coax runs back
# under it. Translating local wind, integrated segments keep the whip inextensible.


def antenna_base():
    b=V(WHIP_FOOT)
    box('iron',b-.073*Z,(.12,.132,.058),.013,(0,.067,0))
    for i,z,r,m in [(0,.09,.042,'abs'),(1,.118,.029,'steel'),(2,.127,.024,'iron'),(3,.203,.014,'pitch'),(4,.222,.019,'steel')]:
        bottom=(-.065,.088,.114,.123,.202)[i]
        cyl(m,b+Z*bottom,b+Z*z,r,10,i==0)
    tube('steel',[b+V((.015*cos(i*.618),.015*sin(i*.618),.128+i*.00106)) for i in range(71)],.0037,5)
    tube('abs',[b+.047*Z,b+V((-.062,0,.071)),b+V((-.11,-.014,.044)),b+V((-.19,-.056,-.072))],.008,7)
    ell('snow',b+.057*Z,(.057,.067,.044),10,6,.74,.136)

def whip(f):
    p=V(WHIP_FOOT)+.214*Z
    g=gust(f)
    cross=V((-WIND_XY.y,WIND_XY.x,0))
    pts=[]; r=[]
    for j in range(WHIP_SECTIONS+1):
        t=j/WHIP_SECTIONS
        wave=sin(f*.337-t*1.02+.55*sin(f*.119))
        alpha=(.11+.296*g+.08*wave+.069*sin(f*.646-t*1.56)*(.37+g))*(.36+.64*t)
        beta=.029*cos(f*.367-t*1.79)*t
        pts.append(p.copy()); r.append(.0075-.0038*t)
        p+=.977/WHIP_SECTIONS*(Z*cos(alpha)+WIND_XY*sin(alpha)+cross*beta).normalized()
    tube('iron',pts,r,8)
    tube('steel',pts[9:13],.0094,8)
    tube('abs',pts[10:12],.01,8)
    tube('rust',pts[-3:],.0071,8)
    tube('orange',pts[-5:-2],.0086,7)
    tube('stitch',pts[-6:-4],.0088,7)
    ell('rubber',pts[-1],(.012,.012,.017),8,4)
    # scant rim of ice on the upwind face
    tube('rime',[q-WIND_XY*.006 for q in pts[2:8]],[.002,.004,.005,.004,.002,.0016],5)

def rig_tarp():
    # rear corner lashes on the static seam and a pinch cord behind the coil
    for x,z,tx in [(-2.481,1.856,-2.443),(-1.473,1.708,-1.251)]:
        tube('tire',[(x,-.078,z),(x-.01,-.024,z-.042),(tx,-.008,1.43),(tx,-.014,1.277)],.011,7)
    tube('webbing',[(-2.137,-.077,2.05),(-2.08,.046,1.982),(-2.033,.198,1.813),
                 (-2.061,.509,1.807),(-2.06,.799,1.424),(-1.995,.949,1.229)],.016,7)

def tow_fittings():
    # D shackle, bolt, retaining ring, dangling safety lanyard, weathered pulley block
    for s in SIDES:
        y=s*.42
        for off in (-.071,.071):
            cyl('steel',(2.63,y+off,.615),(2.63,y+off*1.19,.615),.028,10,False)
        ring('aluminium',(2.635,y+s*.09,.598),X,Z,.021,.003,13,5)
    tube('steel',[(2.615,-.376,.441),(2.615,-.368,.401),(2.627,-.371,.382),
        (2.63,-.39,.365),(2.63,-.45,.365),(2.627,-.471,.381),(2.615,-.475,.414),(2.615,-.466,.441)],.015,11)
    cyl('retouch',(2.615,-.504,.439),(2.615,-.347,.439),.017,12,False)
    for y in (-.377,-.466):
        cyl('iron',(2.615,y-.014,.439),(2.615,y+.014,.439),.025,12)
    cyl('retouch',(2.615,-.515,.439),(2.615,-.497,.439),.025,6,False)
    ring('steel',(2.616,-.348,.42),Y,Z,.022,.0037,16,6)
    tube('rubber',[(2.609,-.376,.483),(2.64,-.324,.487),(2.644,-.296,.51),(2.645,-.269,.557),(2.629,-.254,.612)],.0075,8)
    for i in range(4):
        y=-.387-i*.022
        cyl('rust' if i==2 else 'iron',(2.63,y-.008,.365),(2.63,y+.008,.365),.017,9,False)

def running_gear():
    # boxed frame rails, sump, differential housings and steering linkage
    for x in AXLES:
        ell('iron',(x,0,.398),(.212,.216,.176),16,8,.718)
        cyl('abs',(x,0,.398),(x+.159,0,.398),.142,18)
        for s in SIDES:
            tube('iron',[(x+.151,s*.38,.423),(x+.092,s*.564,.337),(x+.063,s*.721,.309),(x+.011,s*.79,.333)],.041,8)
            cyl('steel',(x+.089,s*.62,.352),(x+.042,s*.623,.629),.032,9)
            tube('rubber',[(x+.127,s*.561,.621),(x+.146,s*.703,.591),(x+.149,s*.73,.476),(x+.067,s*.779,.423)],.009,7)
    box('iron',(.461,.354,.301),(.606,.497,.166),.047)
    box('iron',(-.522,-.38,.31),(.94,.417,.22),.052)
    for x in (-.886,-.235):
        box('steel',(x,-.38,.313),(.048,.431,.242),.023)
    box('iron',(2.171,0,.36),(.373,1.185,.174),.044)
    for y in (-.42,-.275,-.125,.125,.275,.42):
        box('pitch',(2.364,y,.349),(.041,.113,.086),.02)
        box('steel',(2.385,y,.32),(.007,.107,.008),.002)
    tube('iron',[(1.963,-.731,.316),(2.089,-.536,.313),(2.082,.556,.313),(1.951,.733,.31)],.028,9)
    for s in SIDES:
        # sloped underside rather than the square dangling edge of the sheet
        rows=[]
        for i in range(16):
            u=i/15
            x=2.094+.298*u
            z=.41+.129*u*u
            y=abs(side_y(x,z,s))
            rows.append([(x,s*(y-.11),z+.072),(x,s*y,z+.061),(x,s*(y+.01),z+.03),
                         (x,s*(y-.003),z-.013),(x,s*(y-.129),z-.021)])
        loft('abs',rows,True,True)

# Interrupted ribbons packed into the tread valleys and the lower lip of the
# steel wheel. Dirty thawed snow is dark inside the wells, fresher at the edge.


def tire_snow(x,s,phase):
    outer=(s<0)
    loc=V((x,s*WY,R))
    def point(t,rad,depth):
        return loc+V((rad*cos(t),s*depth,rad*sin(t)))
    # Contacts at the road. Avoid the pristine, all-black shoulder typical of
    # new tyres and leave the lower rubber clean where it compresses the grade.
    for i in range(TREAD_ROWS):
        t=phase+TAU*i/TREAD_ROWS
        density=.55+.22*sin(t*4+phase)+.19*cos(t*8)
        if sin(t)<-.964 or rng.random()>density: continue
        rows=[]
        for j in range(11):
            y=.137-.0265*j
            k=max(0,min(3,int((y*s+.122)/.061)))
            u=(k%2)*.4+(k>1)*.23
            a1=t+(u+.485)*TAU/TREAD_ROWS+(.011 if j%2 else -.011)
            rad=.401+rng.uniform(-.005,.007)
            rows.append([point(a1-.019,.385,y),point(a1-.012,rad,y),
                         point(a1+.014,rad+.002,y),point(a1+.021,.388,y)])
        loft(rng.choice(['slop','slush','slush','rime']),rows,True,True)
    for k in range(8 if outer else 4):
        t0=rng.choice([-1.339,-1.74,.51,2.858])+rng.uniform(-.553,.49)
        rows=[]
        for i in range(11):
            t=t0+.031*i
            w=rng.uniform(.003,.017)*sin(pi*i/10)+.0014
            rad=.218+.003*rng.random()
            rows.append([point(t,rad-w,.122),point(t,rad-w*1.21,.151),
                         point(t,rad-.37*w,.15+.92*w),point(t,rad+.007,.15),point(t,rad+.006,.132)])
        loft(rng.choice(['slush','slop','rime']),rows,True,True)
    for k in range(7 if outer else 4):
        t0=rng.choice([.813,1.867,3.781,-.647])+.241*rng.uniform(-1,1)
        rows=[]
        for i in range(13):
            u=i/12
            t=t0+u*.557
            h=.025*sin(u*pi)**.63*(.84+.55*sin(2*i)+.24*rng.random())
            rad=.394-.03*abs(sin(t))**6
            rows.append([point(t,rad-h,.113),point(t,rad-h,.141),
                         point(t,rad-.51*h,.149+h*.371),point(t,rad+.008,.131),point(t,rad+.006,.102)])
        loft(rng.choice(['slop','slush','slop']),rows,True,True)
    # Compact frozen fan behind the splash flap
    for i in range(4):
        p=(x-.491+rng.uniform(-.018,.018),s*(.771+.047*i),.164+rng.uniform(.006,.05))
        ell('slop' if i<3 else 'slush',p,(.041,.043,.066),8,4,.665,.191)
    if not outer: return
    for k in range(4):
        center=rng.choice([2.74,.334,1.56])+rng.uniform(-.17,.16)
        rows=[]
        for i in range(17):
            u=i/16
            t=center+(u-.5)*.55
            flare=1.025-.044*abs(cos(t))**12
            delta=.019*(.75+.34*sin(i*12.8)+.33*rng.random())*sin(pi*u)**.69+.003
            rows.append([point(t,.531,flare-WY-.021),point(t,.531,flare-WY+.003),
                         point(t,.537+delta/2,flare-WY+.012),
                         point(t,.543+delta,flare-WY+.002),point(t,.554+delta,flare-WY-.027)])
        loft('slush' if k==1 else 'rime',rows,True,True)
    for j in range(9):
        t=rng.uniform(-2.13,-.67)
        rad=rng.uniform(.149,.199)
        ell(rng.choice(['slop','slush','slush']),point(t,rad,.099),(.024,.017,.017),7,4,.68,.23)
    p=point(phase+1.119,.179,.111)
    tube('rubber',[point(phase+1.119,.19,.064),point(phase+1.119,.192,.089),p],.01,7)
    cyl('rubber',p,p+Y*s*.05,.008,7)
    cyl('steel',p+Y*s*.041,p+Y*s*.048,.0091,7,False)

def tire_packing():
    for (x,s),phase in wheel_phases.items():
        tire_snow(x,s,phase)

# Clear sections retain the faint fan pattern of rubber, broken by streaming
# water and by the narrow granular band frozen directly behind the blade.


# --- Melt and powder surface layers

def wet_windshield():
    for pivot,radius,top,stop in SWEEP:
        for j in range(14):
            r=rng.uniform(.38,.985)
            t0=rng.uniform(.22,.69)
            t1=min(1.82,t0+rng.uniform(.24,1.21))
            rows=[]
            for i in range(25):
                u=i/24
                theta=t0+(t1-t0)*u
                v=pivot-radius*r*cos(theta)
                t=.087+top*r*sin(theta)
                if v<-.981 or v>stop or t>=sweep(v)-.012: continue
                d=.0017+.004*sin(pi*u)**3
                rows.append([screen(v,t,.0025),screen(v,t+d,.0025)])
            if len(rows)>1: loft('wipe_film',rows)
    for j in range(41):
        v=rng.uniform(-.897,.864)
        t=sweep(v)-rng.uniform(.013,.04)
        if t<.33: continue
        h=min(t-.237,rng.choice([.043,.073,.132,.241])*rng.uniform(.41,1.51))
        rows=[]
        for k in range(11):
            u=k/10
            x=v+.013*u+.003*sin(u*7+j)
            w=.0027+.0025*cos(u*8+j)
            rows.append([screen(x-w,t-u*h,.003),screen(x+w,t-u*h,.003)])
        loft('wipe_film',rows)
        ell('melt',screen(x,t-h,.003),(.007,.004,.007),6,3,.97,.06)
    for j in range(174):
        v=rng.uniform(-.946,.94)
        t=sweep(v)-rng.expovariate(32)
        if t<.203: continue
        r=rng.uniform(.0014,.008)
        ell('rime' if j%4 else 'ice',screen(v,t,.004),(r*.672,r*1.089,r*.832),6,3,.92,.183)
    # The side quarter panes were never wiped. Ice crystals fan in from the
    # edges, with the heaviest accumulation on upwind and rear glass.
    for s in SIDES:
        def win(x,z,d): return V((x,s*(.932-(z-1.304)*.156+d),z))
        for i in range(15):
            x=rng.uniform(-.779,.679)
            z=rng.uniform(1.741,1.89)
            h=rng.uniform(.038,.279)
            tube('wipe_film',[win(x+.0031*sin(k*1.247+i)+.013*k/10,z-h*k/10,.003) for k in range(11)],rng.uniform(.0012,.004),4)
        for i in range(3):
            x0=(-.92,-.647,-.114)[i]
            z0=1.32
            rows=[]
            for j in range(27):
                z=z0+j*.022
                h=(.066 if i==0 else .019)+.031*sin(j*.33)**6+.039*fb(x0,s,z,17)
                x=x0+(.071 if i==0 else -.019)*j/26
                rows.append([win(x,z,.003),win(x+.37*h,z,.004),win(x+h,z,.0017)])
            loft('frozen_film',rows)
        # Trapped flecks and melt beads on the near side glass
        count=65 if s<0 else 22
        for i in range(count):
            x=rng.uniform(-.877,.68)
            z=1.37+rng.expovariate(16) if i%2 else 1.842-rng.expovariate(12)
            z=max(1.345,min(1.866,z))
            r=rng.uniform(.0021,.01)
            ell('melt' if i%3 else 'frozen_film',win(x,z,.002),(r*.873,.0034,r*1.11),6,3,.887,.177)

def powder_shaders():
    # Blue refrozen shadows in crevices. Use a dry mineral microfacet lobe on
    # flat caps, with two scales of granular mottling in dirty compressed snow.
    material('melt',(.347,.451,.489),.092,.33,.05,0,.834,.42)
    material('wipe_film',(.254,.307,.334),.224,.09,.033,0,.37,.163)
    material('frozen_film',(.488,.562,.581),.516,.05,1,0,.107,.378)
    for name in ('snow','rime','slush','slop'):
        m=mats[name]; nt=m.node_tree
        p=craft.principled(m)
        def op(k,x,y=None,clip=False): return craft._math(nt,k,x,y,clamp=clip)
        geo=nt.nodes.new('ShaderNodeNewGeometry')
        sep=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(geo.outputs['Normal'],sep.inputs[0])
        tc=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        mp=nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value=(12.,22.,37.)
        nt.links.new(tc,mp.inputs['Vector'])
        crust=craft._noise(nt,1,5,coords=mp.outputs[0],rough=.667).outputs[0]
        grain=craft._noise(nt,135,3,coords=tc,rough=.58).outputs[0]
        mask=op('ADD',op('MULTIPLY',grain,.521),op('MULTIPLY',crust,.479))
        deposit=op('MULTIPLY',op('SUBTRACT',mask,.546),6.9,True)
        down=op('SUBTRACT',1,op('ABSOLUTE',sep.outputs['Z']),True)
        patch=op('MULTIPLY',deposit,op('ADD',.225,op('MULTIPLY',.67,down)))
        base_color=craft._source(nt,p.inputs['Base Color'])
        shade={'snow':(.284,.355,.427),'rime':(.189,.216,.23),'slush':(.124,.107,.079),'slop':(.069,.06,.044)}[name]
        nt.links.new(craft._mix_color(nt,patch,base_color,shade),p.inputs['Base Color'])
        b=nt.nodes.new('ShaderNodeBump')
        b.inputs['Strength'].default_value=.447
        b.inputs['Distance'].default_value=.0024
        nt.links.new(op('ADD',grain,patch),b.inputs['Height'])
        nt.links.new(p.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
        nt.links.new(b.outputs[0],p.inputs['Normal'])
        p.inputs['Sheen Weight'].default_value=.116 if name=='snow' else .037
        p.inputs['Sheen Roughness'].default_value=.589

def nose_finishing():
    # Return the hood into the light buckets, complete the side-to-front radius.
    for s in SIDES:
        sections=[]
        for i in range(23):
            u=i/22
            y=.823+.168*u
            x=min(front_x(y)-.003,2.494-.068*u**4)
            z=1.197-.061*u**3
            upper=1.246+.028*u-.048*u**4
            sections.append([(2.345,y*s,1.213),(2.35,y*s,upper),(x-.022,y*s,upper-.002),
                             (x-.003,y*s,upper-.013),(x,y*s,z+.009),(x-.011,y*s,z-.004),
                             (2.359,y*s,z-.012)])
        loft('faded',sections,True,True,True,s>0)
        # Sealed outline around the inboard edge
        tube('abs',[(2.349,s*.951,1.254),(2.393,s*.96,1.253),(2.451,s*.959,1.248),
                    (2.482,s*.938,1.241),(2.516,s*.883,1.232),(2.54,s*.801,1.232)],.007,7)
        # Double-skinned tow pockets: countersunk fixings and moulded ribs
        y=.422*s
        for j in range(4):
            z=.612+.026*j
            for d in SIDES:
                box('iron',(2.663,y+d*.081,z),(.011,.086,.01),.004,(0,-.249,s*.016))
        for d in SIDES:
            cyl('steel',(2.656,y+.111*d,.692),(2.67,y+.111*d,.692),.008,6,False)
            cyl('pitch',(2.669,y+.111*d,.692),(2.671,y+.111*d,.692),.004,6,False)
        ring('iron',(2.664,y,.638),Y,Z,.046,.011,20,6)
        ring('steel',(2.671,y,.633),Y,Z,.031,.004,16,6)
        box('abs',(2.591,y,.494),(.054,.143,.07),.012,(0,-.157,0))
        for i in range(3):
            x=2.622-i*.006
            z=.472+.022*i
            box('iron',(x,y+.003,z),(.017,.116,.009),.004,(0,-.22,0))
    # Cable ties and a diagonal wire field repair at the broken eggcrate
    for y,z in [(-.208,.874),(-.275,1.016),(-.275,.879)]:
        ring('rubber',(front_x(y),y,z-.011),X,Z,.031,.006,15,6)
        box('pitch',(front_x(y)+.029,y,z-.033),(.015,.021,.014),.003)
    tube('steel',[(2.601,-.208,.875),(2.586,-.241,.916),(2.568,-.29,.963),(2.596,-.275,1.013)],.004,6)
    # Dirt around the mounting reliefs of the pressed-plate carrier
    for y,z in ((-.144,.618),(.143,.627)):
        cyl('undercoat',(2.676,y,z),(2.683,y,z),.01,9,False)
        cyl('steel',(2.683,y,z),(2.688,y,z),.006,6,False)
    for s in SIDES:
        tube('stencil',[(2.682,s*.153,.622),(2.682,s*.161,.683),(2.682,s*.156,.735)],.002,5)
        # Little enamel losses in the corner shoes and washers
        for i in range(21):
            y=rng.uniform(.087,.983)*s
            z=rng.uniform(.723,.756)+.069*abs(y)**5
            x=bump_x(y)+.001
            m=rng.choice(['slop','undercoat','brine'])
            w=rng.uniform(.003,.023)
            a.add(m,[(x,y,z-.004),(bump_x(y-w)+.002,y-w,z),
                     (x,y,z+.008),(bump_x(y+w)+.003,y+w,z+.002)],[(0,1,2,3)])
        for j in range(FROZEN_GRILLE_TIPS):
            y=s*(.193+j*.084)
            x=front_x(y)
            z=rng.choice([.86,1.,1.147])
            frozen_tip((x+.013,y,z),rng.uniform(.003,.01),rng.uniform(.019,.048))
        # Dried brine has crept up from the leading edge. Larger grains catch
        # at seams in the lamp gasket, well clear of the reflector highlights.
        for j in range(16):
            y=rng.uniform(.611,.925)*s
            z=.935+.02*abs(y)**8+rng.uniform(-.006,.017)
            x=front_x(y)+.008
            ell(rng.choice(['slush','brine','ice','melt']),(x,y,z),(.007,rng.uniform(.004,.022),rng.uniform(.003,.009)),7,3,.8,.19)
        for j in range(18):
            y=rng.uniform(.64,.91)*s
            z=1.179+rng.uniform(-.018,.031)
            ell(rng.choice(['ice','rime','melt']),(front_x(y)+.011,y,z),(.007,.012,.009),7,3,.83,.191)
        # Frozen seepage into the grille recess
        for j in range(11):
            y=rng.uniform(.093,.528)*s
            z=rng.uniform(1.144,1.19)
            ell('rime',(front_x(y)-.008,y,z),(.021,.013,.014),7,3,.776,.123)

def mirror_repairs():
    # One replacement cap held on with two tight wraps of cloth-backed tape
    for i in range(2):
        rows=[]
        for u in (-.012,.013):
            v=-1.114-.036*i+u
            x=1.209+.129*(v+1.145)
            rows.append([(x-.025,v,1.558),(x-.006,v,1.543),(x+.001,v,1.523),(x+.002,v,1.484),
                         (x-.004,v,1.461),(x-.022,v,1.434),(x-.051,v,1.407),(x-.118,v,1.39)])
        loft('iron' if i==0 else 'abs',rows)
    for s in SIDES:
        tube('abs',[(1.263,s*.924,1.328),(1.218,s*.956,1.383),(1.17,s*.96,1.484)],.032,9)
        for z in (1.379,1.452):
            cyl('steel',(1.241-(z-1.37)*.87,s*.966,z),(1.241-(z-1.37)*.87,s*.989,z),.009,6,False)
        for i in range(7):
            y=1.158+.015*i
            box('stencil',(1.212-.181*(y-1.169),s*y,1.484),(.003,.003,.012))

def hood_drift():
    """Soft rollover at the leading edge. Rectangular polar coordinates put the
    denser samples where the top surface begins to overhang the bonnet and lights.
    Each end curls back and buries its seam beneath the pressed hood."""
    # x normalized centre to leading edge. Cross sections trace the broken perimeter
    # by rolling over the same wind-rippled heightfield at successively lower angles.
    def profile(v,t):
        d=fb(v,.05,2,6); b=fb(v,.07,3,13); c=fb(v,.31,1,41)
        # Variation in drift follows wind breaks at hood edges and antenna.
        dx=.051*d+.024*b+.013*c+.036*exp(-((v+.758)/.112)**2)
        tilt=.023+.034*exp(-((v-.61)/.23)**2)+.019*sin(v*9.)
        depth=.031+.037*exp(-((v+.64)/.143)**2)+.031*exp(-((v-.918)/.072)**2)
        u=2*t-1
        x=1.965+.612*u-.073*t*v**4+dx*t**6-.028*u*v**10
        y=.937*v
        y+=v**9*(.044*fb(x,v,2,4.9)+.018*fb(x,v,3,17)+.012*fb(x,v,0,43))
        z=hood_z(x,v)
        e=fb(x,y,.3,4)*.029+fb(x,y,2,13)*.014+fb(x,y,-4,32)*.006
        h=.096+.019*v+.016*cos(3*x+v*2.3)+.022*sin(3.6*x-v*3.97)+e
        h+=.02*exp(-((v-.85)/.1)**2)+.019*exp(-((v+.718)/.143)**2)
        h+=.043*exp(-((x-1.6)/.19)**2)
        # Windward combs run obliquely toward the tube and whip. The
        # accumulated lee ridge turns down over the bonnet shut line.
        h+=.035*exp(-((v-.19-.33*(x-1.86))/.17)**2)
        h+=.017*sin(19*v-9*x+e*8)*(.62-.4*v)
        h+=.021*exp(-((v+.44-.26*(x-1.83))/.071)**2)
        h=h*(1-.382*abs(v)**8)
        h=h*(1-.42*t**7)+tilt*t**5
        return x,y,z,h,depth,dx
    rows=[]
    # side crop rolls past tangent into hood skin
    for i in range(45):
        t=.5+.5*sin((i/44-.5)*pi*.92)
        row=[]
        for j in range(99):
            v=sin((j/98-.5)*pi*.94)
            x,y,z,h,d,dx=profile(v,t)
            r=abs(v)**26
            row.append((x,y-.009*r*v,z+h-(h+.015)*r))
        rows.append(row)
    for i in range(1,10):
        row=[]
        for j in range(99):
            v=sin((j/98-.5)*pi*.94)
            x,y,z,h,d,dx=profile(v,.996)
            phi=pi*i/10
            k=fb(v,.011*i,1,23)
            r=abs(v)**26
            x+=(.077+d*.42+.019*k)*power(sin(phi),.78)-.068*(i/9)**5
            y+=.011*k-.009*r*v
            z+=.5*(h-d)+.5*(h+d)*power(cos(phi),.798)+.012*k
            z-=(h+.015)*r*(1-i/10)
            row.append((x,y,z))
        rows.append(row)
    loft('snow',rows,flip=True)
    for edge in ([row[0] for row in rows],[row[-1] for row in rows]):
        loft('rime',[edge,[(x,y*.94,z-.019) for x,y,z in edge]])
    for edge,d in ((rows[0],.079),(rows[-1],-.087)):
        loft('rime',[edge,[(x+d,y*.954,z-.032) for x,y,z in edge]])
    # Narrow cold seam of partly refrozen crystals tucked under the rollover.
    for v0,v1 in ((-.944,-.683),(-.555,-.435),(-.153,.036),(.164,.503),(.656,.967)):
        pts=[]
        for j in range(24):
            v=v0+(v1-v0)*j/23
            x,y,z,h,d,dx=profile(v,.996)
            pts.append((x+.027,y,z-d*.85+fb(x,y,2,42)*.013))
        tube('rime',pts,[.012+.012*sin(j*pi/23)*(.79+.41*sin(11*j)) for j in range(24)],8)
    for j in range(32):
        v=rng.choice([-.82,.77,.41,-.047])+rng.uniform(-.169,.131)
        x,y,z,h,d,dx=profile(v,.996)
        ell('rime' if j%4 else 'snow',(x+.036,y,z-d*.721),(.016,.024,rng.uniform(.011,.033)),9,5,.793,.189)

def fog_optics(d,M):
    # Shallow convex safety cover, Fresnel steps in the reflector and bulb shield.
    # The cap sits flush inside the existing metal lip.
    def point(dx,r,theta):
        return d+M@V((dx,r*cos(theta),r*sin(theta)))
    for j in range(FOG_FLUTES):
        t=TAU*j/FOG_FLUTES
        dt=TAU*.384/FOG_FLUTES
        a.add('aluminium' if j%3 else 'steel',
              [point(.0544,.024,t),point(.055,.037,t-dt),point(.0551,.037,t+dt)],[(0,1,2)])
    ring('chrome',point(.0549,0,0),M@Y,Z,.023,.0016,24,6)
    ring('pitch',point(.055,0,0),M@Y,Z,.018,.001,20,5)
    cyl('steel',point(.053,0,0),point(.0562,0,0),.006,12,False)
    tube('chrome',[point(.055,.014,.37+j*.156) for j in range(11)],.001,4)
    loft('lens',[[point(x,rad,TAU*i/28) for i in range(28)]
                 for x,rad in [(.045,.046),(.053,.042),(.057,.037),(.059,.024),(.061,.011),(.0613,.0003)]],
         True)
    for z in (-.031,-.026,-.021):
        tube('lens',[d+M@V((.058-.003*(j/5)**2,.0036*j,z)) for j in range(-5,6)],.00121,5)


def fog_fasteners(p,M):
    # The bolts that skim the lower-left edge of S2. Thin rubber gasket,
    # stamped washer, bevel, oxidised flats and a star recess.
    def pt(x,y,z): return p+M@V((x,y,z))
    for rg,x0,x1,m,n in [(.0127,.027,.031,'rubber',16),(.0116,.03,.034,'aluminium',16),
                         (.0099,.034,.035,'rust',12),(.009,.035,.041,'steel',6)]:
        cyl(m,pt(x0,0,0),pt(x1,0,0),rg,n,False)
    pts=[]
    for dep,rad in [(.0408,.009),(.0422,.0078),(.0422,.0041),(.0411,.0036)]:
        pts.append([pt(dep,rad*cos(j*pi/3),rad*sin(j*pi/3)) for j in range(6)])
    loft('aluminium',pts,True,False,False)
    cyl('pitch',pt(.0408,0,0),pt(.0412,0,0),.0037,6,False)
    for i in range(6):
        t=TAU*i/6
        tube('iron',[pt(.04221,.0053*cos(t),.0053*sin(t)),pt(.04222,.0065*cos(t),.0065*sin(t))],.00044,4)
    ring('rust',pt(.031,0,0),M@Y,M@Z,.0117,.00066,14,4)

# Lived-in cab: reflective vest folded over the passenger seat, logbook tucked
# against the windscreen, two-way radio, inspection sticker and visor hardware.


def cab_gear():
    material('vest',(.679,.315,.046),.683,.027,.76)
    material('retro',(.633,.694,.635),.307,.283,.22,.029,.28)
    material('paper',(.59,.549,.407),.726,.019,.46)
    material('permit',(.224,.391,.419),.394,.156,.27)
    def bib(t,u):
        v=u-.5
        x=interp(t,[(0,-.027),(.18,-.026),(.32,.069),(.45,.186),(.63,.201),(.81,.227),(1,.246)])
        z=interp(t,[(0,1.399),(.18,1.603),(.32,1.68),(.45,1.621),(.63,1.515),(.81,1.348),(1,1.218)])
        w=.358+.055*sin(4*t)
        x+=.019*sin(25*u+sin(7*t))+.009*sin(u*13-t*7)+.014*sin(31*u-t*4.22)
        y=-.532+w*v-.039*t+.049*cos(t*4.1)
        z+=.019*sin(19*u-4*t)+.013*cos(u*23+3*t)-.103*v*v
        return V((x,y,z))
    rows=[[bib(i/25,j/21) for j in range(22)] for i in range(26)]
    loft('vest',rows)
    for j in (0,-1): tube('rubber',[row[j] for row in rows],.009,6)
    for u in (.238,.79):
        loft('retro',[[bib(t/25,u+d)+.005*X+.004*Z for d in (-.061,-.021,.021,.061)] for t in range(10,26)])
    for t in (.661,.798):
        loft('retro',[[bib(t+d,j/21)+.009*X for j in range(22)] for d in (-.021,.021)])
    # Three folded route cards, partly overlapping
    for i in range(3):
        M=Euler((0,.027*i,-.116+i*.105)).to_matrix()
        p=V((1.213,-.526+.015*i,1.375+.009*i))
        box('paper' if i else 'case',p,(.205,.337,.013),.005,M)
        for k in range(4):
            box('iron',p+M@V((.039+k*.009,-.017,.007)),(.003,.19-.018*k,.001),rot=M)
    # Rubber microphone and coiled lead
    box('iron',(1.11,-.111,1.398),(.147,.204,.086),.014,(0,.09,.119))
    box('pitch',(1.039,-.124,1.402),(.016,.187,.074),.006,(0,.09,.119))
    for j in range(6):
        box('pitch',(1.063+.016*j,-.114,1.442-.0015*j),(.008,.155,.008),.001)
    for y in (-.198,-.052): cyl('rubber',(1.006,y,1.41),(1.04,y,1.41),.016,10)
    box('abs',(1.112,-.264,1.414),(.082,.111,.139),.029,(.127,.171,-.12))
    for i in range(4):
        box('pitch',(1.151+i*.0017,-.262,1.426+i*.011),(.016,.077,.006),.002,(.127,.171,-.12))
    tube('tire',[(1.071+.072*k/69+.014*sin(.86*k),-.224-.033*k/69+.014*cos(.86*k),1.462+.069*sin(pi*k/69)) for k in range(70)],.0045,5)
    # Paired sun visors in the dim, chrome pivot. No occupant.
    for s in SIDES:
        box('cloth',(.706,s*.482,1.871),(.144,.425,.053),.023,(0,.082,.026*s))
        cyl('aluminium',(.748,s*.654,1.867),(.748,s*.719,1.867),.011)
    # Service inspection tab just behind the passenger wiper arc
    def rect(m,x,z,w,h,depth):
        a.add(m,[screen(x+i*w+.072*j*h,z+j*h-.051*i*w,depth) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],[(0,1,2,3)])
    rect('paper',-.715,.418,.065,.049,-.0039)
    rect('permit',-.715,.418,.06,.043,-.0033)
    rect('paper',-.715,.434,.046,.017,-.0029)
    for k in range(5):
        rect('abs',-.753+.016*k,.398,.003,.01,-.0029)


def windward_ice():
    # Ice teeth under the lee roof gutter. Irregular groups rather than a row.
    for x,length in ROOF_TEETH:
        frozen_tip((x,-.859,1.954),min(.013,.098*length+.004),length)
        ell('rime',(x,-.859,1.946),(.023,.016,.017),9,4,.83,.147)
    for s in SIDES:
        # Rime on the crossbar ends and along the recovery pocket.
        for x in BAR_X:
            ell('rime',(x,s*.865,2.405),(.042,.037,.025),10,4,.778,.219)
            ell('snow',(x+.011,s*.848,2.396),(.046,.039,.022),9,4,.823,.217)
        for j in range(4):
            y=s*(.374+.031*j)
            ell('slush',(2.651,y,.676),(.017,.03,.015),9,4,.74,.187)
        for i in range(14):
            y=s*(.565+.029*i)
            x=front_x(y)
            ell('rime' if i%4 else 'ice',(x+.004,y,1.18+.013*sin(i*.36)),
                (.009,.017,rng.uniform(.003,.013)),8,4,.78,.241)

# Components at the forward end of the carrier and stamped fleet markings
def service_materials():
    material('bleed',(.169,.055,.022),.666,.17,.85,.27,0,.633)
    material('rescue',(.717,.083,.027),.64,0,1.29,.37,.083)
    material('signal',(.639,.114,.01),.256,.247,.18,0,.53)
    material('ink',(.018,.022,.029),.46,.12,.41)
    material('plate',(.815,.731,.514),.39,.14,.42,0,.27)
    material('tin',(.584,.614,.591),.268,.31,.18,0,.44)
    material('orange',(.837,.21,.029),.31,.19,.16,0,.56)
    material('safety',(.814,.517,.045),.384,.087,.24,0,.23)
    material('decal',(.756,.682,.49),.485,.043,.64,.215)
    material('navy',(.037,.114,.203),.34,.15,.33)
    material('cord',(.342,.057,.029),.617,.062,.74)

# Draw die strokes on a surface that need not be planar. Clockwise letters
# share a 6 x 10 matrix. Ink on the doors is worn right through in places.
DIES={
'N':(((0,0),(0,10),(6,0),(6,10)),),
'S':(((6,9),(5,10),(1,10),(0,9),(0,6),(1,5),(5,5),(6,4),(6,1),(5,0),(1,0),(0,1)),),
'4':(((5,0),(5,10),(0,3),(6,3)),),
'1':(((.8,8),(3.4,10),(3.4,0)),((1,0),(5.8,0))),
'7':(((0,10),(6,10),(1.7,0)),),
'R':(((0,0),(0,10),(4.9,10),(6,9),(6,6),(4.9,5),(0,5)),((3,5),(6,0))),
'E':(((6,10),(0,10),(0,0),(6,0)),((0,5),(5,5))),
'L':(((0,10),(0,0),(6,0)),),
'A':(((0,0),(2.7,10),(3.3,10),(6,0)),((1.2,3.4),(4.8,3.4))),
'Y':(((0,10),(3,5),(6,10)),((3,5),(3,0))),
'V':(((0,10),(2.7,0),(3.3,0),(6,10)),),
'I':(((3,10),(3,0)),),
'C':(((6,8),(5,10),(1,10),(0,9),(0,1),(1,0),(5,0),(6,2)),)
}
def die(word,fn,x,z,size,mat,weight,pressed=False):
    for i,c in enumerate(word):
        if c==' ': continue
        for path in DIES[c]:
            pts=[fn(x+(9.75*i+u)*size,z+v*size) for u,v in path]
            if pressed:
                tube(mat,pts,weight,7)
            else:
                for p,q in zip(pts,pts[1:]):
                    d=(q-p).normalized()
                    b=d.cross(Y)*weight
                    a.add(mat,[p-b-d*weight*.67,q-b+d*weight*.67,q+b+d*weight*.67,p+b-d*weight*.67],[(0,1,2,3)])

def tags():
    def flat(u,v,d=.004): return V((2.68-.009*v+d,u,.679+v+.028*u))
    def rect(m,y,z,w,h,d):
        a.add(m,[flat(y+w*i,z+h*j,d) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]],[(0,1,2,3)])
    die('NS 417',lambda u,v: flat(u,v*1.48),-.127,-.026,.00492,'ink',.0073,True)
    rect('navy',-.139,-.004,.012,.041,.002)
    rect('plate',-.14,.023,.007,.006,.003)
    rect('orange',.098,.054,.024,.008,.002)
    rect('ink',.091,.054,.012,.003,.003)
    for z in (.062,-.061):
        tube('ink',[flat(-.128,z,.001),flat(.131,z,.001)],.0027,5)
    cyl('ink',flat(-.015,0),flat(-.015,0,.006),.009,10)
    # Rust staining along the fold, and a little grit kicked up on the return.
    for j in range(17):
        y=rng.uniform(-.132,.125)
        rect('brine' if j%4 else 'undercoat',y,-.063+rng.uniform(-.005,.019),
             rng.uniform(.001,.007),rng.uniform(.002,.008),.0028)
    def side(x,z): return flank(x,z,-1,.0045)
    die('RELAY',side,-.715,.925,.00925,'decal',.0097)
    die('SERVICE',side,-.707,.835,.00631,'stencil',.0051)
    for j in range(25):
        chip(rng.uniform(-.715,-.313),rng.uniform(.846,1.018),-1,
             rng.uniform(.003,.019),rng.uniform(.001,.005),'retouch',.023,-.098)

def rack_accessories():
    # Bent angle bracket bolted to the front bar, two independently aimed,
    # unpowered work pods with recessed six-cell reflectors and finned backs.
    box('steel',(.713,-.023,2.251),(.303,.568,.023),.005)
    box('iron',(.854,-.023,2.24),(.028,.577,.062),.005)
    for s in SIDES:
        y=-.025+s*.128
        p=V((.832,y,2.364+.008*s))
        M=Euler((.033*s,.158+s*.068,.157*s-.045)).to_matrix()
        def pt(x,y,z): return p+M@V((x,y,z))
        box('iron',(p.x,y,2.272),(.123,.141,.034),.006)
        box('abs',p,(.119,.202,.139),.023,M,3)
        for k in range(5):
            box('iron',pt(-.067,.026*k-.052,0),(.032,.014,.108),.004,M)
        for k in SIDES:
            box('steel',pt(-.02,k*.105,-.035),(.058,.012,.117),.005,M)
            cyl('aluminium',pt(-.019,k*.101,-.007),pt(-.019,k*.121,-.007),.016,6,False)
        box('steel',pt(.059,0,0),(.013,.191,.128),.006,M)
        box('pitch',pt(.065,0,0),(.008,.176,.111),.003,M)
        for j in (-1,0,1):
            for k in SIDES:
                b=pt(.071,j*.055,.026*k)
                # Deep metallic dishes with a warm phosphor chip in the well
                loft('tin',[[b+M@V((x,r*cos(t*TAU/10),r*sin(t*TAU/10))) for t in range(10)]
                     for r,x in ((.006,-.001),(.021,.008),(.024,.006))],True,False,False,True)
                cyl('safety',b-.003*X,b+.005*X,.007,8)
        box('lens',pt(.083,0,0),(.007,.18,.118),.003,M)
        for j in range(5):
            ell('snow' if j!=1 else 'rime',pt(.027,-.08+.039*j,.067),
                (.069,.041,rng.uniform(.013,.034)),10,4,.682,.165)
        tube('abs',[pt(-.06,0,0),pt(-.134,.008,-.003),(.532,y,2.287),
                    (.51,y-.036,2.211),(.547,y-.098,2.193)],.009,7)
    # Twist-lock cap on the tube, zinc keeper, faded abrasion band and pin.
    b=V((.925,.448,2.35))
    ring('steel',b,Y,Z,.091,.007,24,6)
    cyl('iron',b-X*.01,b+X*.006,.087,24)
    rail('steel',b+V((.009,-.062,.031)),b+V((.009,.059,-.033)),.026,.019,.004)
    cyl('rust',b+X*.015,b+X*.032,.016,6,False)
    cyl('safety',(.733,.448,2.35),(.795,.448,2.35),.104,22)
    cyl('iron',(.748,.448,2.35),(.762,.448,2.35),.106,22)
    tube('cord',[(.876,.347,2.349),(.933,.339,2.318),(.952,.361,2.246),
                 (.967,.409,2.205),(.96,.477,2.179),(.939,.54,2.193),(.873,.557,2.347)],.007,7)
    for x in (.811,-.63):
        tube('webbing',[(x+.052*cos(j*.341),-.852+.018*sin(j*.341),
             2.283+.03*sin(j*.337)+.0027*j) for j in range(23)],.01,6)
    box('steel',(.87,.559,2.347),(.051,.029,.045),.004)
    # Edge markings on the ladder, bent hook and tied shock cord
    for x,l,m in [(-.587,.185,'safety'),(-.441,.072,'retro'),(.167,.244,'orange'),(.351,.088,'retro')]:
        box(m,(x,-.799,2.321),(l,.004,.058),.0015,(0,.017,0))
    for j in range(4):
        box('ink',(.086+.055*j,-.802,2.321),(.021,.003,.058),rot=(0,-.362,0))
    tube('cord',[(-.641,-.866,2.185),(-.749,-.884,2.234),(-.989,-.87,2.247),
                 (-1.153,-.873,2.284),(-1.351,-.864,2.314)],.012,7)
    tube('steel',[(-.64,-.866,2.184),(-.601,-.88,2.163),(-.567,-.857,2.167),
                  (-.562,-.813,2.146),(-.588,-.791,2.162)],.009,6)
    cyl('rubber',(-.677,-.878,2.205),(-.628,-.868,2.177),.017,9)


# Narrow cornices left by crosswind on the near ladder, roof edge and
# beltline. Each is a continuous asymmetric roll with a deeply undercut lip.
def cornices():
    for idx,(x0,x1,y,z,depth,width,n) in enumerate([
            (-2.639,1.05,-.78,2.389,.055,.058,101),
            (-1.076,.84,-.847,2.003,.101,.109,94),
            (-.964,1.307,-.938,1.329,.052,.058,89)]):
        rows=[]
        for j in range(n+1):
            u=j/n
            x=x0+u*(x1-x0)
            w=fb(x,y,3,4.4)
            k=fb(x-.31,y,1,18)
            h=fb(x,.07,z,51)
            envelope=.741+.51*w+.214*k+.17*h+.327*sin(7*x+1.25*idx)
            if idx==0: envelope+=.209*cos(4*x)
            if idx==1: envelope+=.249
            if idx==2: envelope+=.35*exp(-((x+.829)/.226)**2)
            amt=(sin(pi*u)**.22+.014)*max(.116,envelope)
            dy=.019*w+.016*k+.006*h
            row=[]
            for l,(v,t) in enumerate([(-.4,-.286),(-.914,-.392),(-1.,-.04),(-.93,.38),(-.59,.63),
                                      (.01,.838),(.49,.992),(1.33,.809),(1.91,.289),(1.32,-.54)]):
                ripple=fb(x,y+t*.11,idx,31)
                dx=.014*ripple
                d=-.021 if idx==2 else 0.
                py=y+dy+width*v*(.79+.29*amt)+.008*ripple
                pz=z+d+depth*t*amt+.011*ripple
                if idx==2 and l in (0,1,2): pz-=.024*max(0.,k+.412)
                if idx==1 and t<0: pz-=.056*(.51-.6*w+.38*h)
                row.append((x+dx,py,pz))
            rows.append(row)
        loft('snow',rows,True,True,True,True)
        if idx:
            tube('rime',[q[1] for q in rows],[.013+.007*sin(j*.314+idx)+.004*cos(j*2.83) for j in range(n+1)],5)
    # The two powder shelves just under the wiper pivots are scoured into
    # different shapes by the wake of the raised arm.
    rows=[]
    for j in range(72):
        v=j/35.5-1
        h=.052+.011*sin(v*10)+.037*fb(v,.7,2.,7)
        t=.038+.055*fb(v,.7,2.,3)
        rows.append([screen(v,t+k,h*d) for k,d in
             [(-.057,-.04),(-.038,1.23),(.027,1.9),(.086,1.3),(.12,.52),(.136,-.08)]])
    loft('snow',rows,True,True)
    # Broken rime teeth, crusted over the mirror housing and along the ladder.
    for x,y,z,length,r in [(.412,-.814,2.319,.081,.011),(.45,-.812,2.323,.059,.009),
                        (.99,-.812,2.273,.082,.013),(-.578,-.81,2.269,.093,.014),
                        (1.171,-1.26,1.455,.143,.015),(1.124,-1.281,1.471,.075,.019),
                        (1.199,-1.227,1.459,.062,.011)]:
        frozen_tip((x,y,z),r,length)
    for j in range(16):
        t=rng.uniform(-.9,.52)
        p=V((1.113+.095*cos(t*2.55),-1.165+.118*sin(t*2.55),1.562))
        ell('rime' if j%4 else 'ice',p,(.025,.023,rng.uniform(.014,.066)),8,4,.754,.248)
    for k in range(12):
        x=rng.choice([-.77,-.32,.201,.568,1.051])+rng.uniform(-.048,.079)
        frozen_tip((x,-.983,1.319),rng.uniform(.007,.014),rng.uniform(.031,.109))

def packed_shoes():
    # Hard tyre cakes pressed against sidewalls, curving into the tread.
    # The wider bank, road surface and tyre hollows stay with YARD.
    for cx in AXLES:
        rows=[]
        for j in range(57):
            t=2*j/56-1
            x=cx+t*.551
            n=fb(x,4.,.41,5.15)
            k=fb(x,1.67,.98,22.)
            v=fb(x,2.46,.44,47.)
            bank=.22+.223*exp(-((t+.56)/.551)**2)+.108*exp(-((t-.617)/.254)**2)
            bank+=.111*n+.05*k+.023*v+.106*(cx<0)
            bank*=max(.006,1-t**8)**.69
            row=[]
            for i,(y,fac) in enumerate([(.795,0),(.859,.364),(.941,.84),(.999,.957),(1.015,1.),
                                          (1.041,.936),(1.063,.837),(1.084,.762),(1.123,.479),(1.16,.294),(1.181,.009)]):
                m=fb(x,y,fac,9.)
                p=fb(x,y,.77,29.)
                z=bank*fac-.032-.046*t**10+fac*(.081*m+.037*p)+.023*fb(x,y,fac,34)
                d=.031*n+.016*p+.011*v
                row.append((x+.026*m,-y-d-.043*(1-fac),max(-.082,z)))
            rows.append(row)
        # The thin blue-grey flange is continuous with the dirty heel.
        loft('slush',[row[:3] for row in rows])
        loft('snow',[row[2:9] for row in rows])
        loft('rime',[row[8:] for row in rows])
        for k in range(22):
            j=rng.choice([10,15,17,21,27,36,45])+rng.randint(-4,4)
            p=rows[j][rng.randint(5,8)]
            ell('snow' if k%4 else 'slush',p,(rng.uniform(.032,.112),.049,rng.uniform(.014,.046)),8,4,.931,.374)
        for j in range(5):
            frozen_tip((cx-.475,-.952-.013*j,.352+rng.uniform(-.082,.044)),rng.uniform(.009,.017),rng.uniform(.061,.14))


def frost_glass(mat,front):
    # Apply directly on the existing glazing. A rim of refrozen slush
    # follows the two actual wiper arcs and crystallises vertically in the
    # seal channels. A soft patch remains clear on the driver's side.
    nt=mat.node_tree
    p=craft.principled(mat)
    def add(a,b): return craft._math(nt,'ADD',a,b)
    def mul(a,b): return craft._math(nt,'MULTIPLY',a,b)
    def sub(a,b): return craft._math(nt,'SUBTRACT',a,b)
    def ab(a): return craft._math(nt,'ABSOLUTE',a)
    def mx(a,b): return craft._math(nt,'MAXIMUM',a,b)
    def gate(a,v,k): return craft._math(nt,'ADD',mul(sub(a,v),k),.5,clamp=True)
    pos=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
    axis=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos,axis.inputs[0])
    x,y,z=axis.outputs
    def grain(scale,detail):
        mp=nt.nodes.new('ShaderNodeVectorMath')
        mp.operation='MULTIPLY'
        mp.inputs[1].default_value=scale
        nt.links.new(pos,mp.inputs[0])
        return craft._noise(nt,1,detail,coords=mp.outputs[0],rough=.662).outputs[0]
    fine=grain((114.,105.,97.),2)
    vein=grain((42.,54.,3.6),3)
    plume=grain((9.,8.,12.),4)
    rag=add(add(mul(sub(vein,.5),.371),mul(sub(fine,.5),.563)),mul(sub(plume,.5),.826))
    if front:
        edge=nt.nodes.new('ShaderNodeAttribute')
        edge.attribute_name=PFX+'frost_margin'
        arc=edge.outputs['Fac']
        outer=gate(add(arc,mul(.332,rag)),.124,-9.6)
        wipe=mul(.17,gate(ab(sub(arc,.109)),.006,-113.))
        lower=gate(add(z,mul(.117,rag)),1.528,-12.)
        haze=add(mx(outer,lower),wipe)
        haze=mx(haze,mul(.42,gate(y,-.343,-4.)))
    else:
        v=add(z,mul(.221,rag))
        visor=gate(v,1.757,13.73)
        rear=gate(add(x,mul(.437,rag)),-.574,-6.01)
        channel=gate(add(ab(add(x,.192)),mul(.21,rag)),.12,-12.)
        haze=mx(mx(visor,rear),mx(channel,gate(v,1.44,-12.1)))
    film=gate(add(add(mul(.64,haze),rag),mul(.44,vein)),.475,2.4)
    film=mul(film,add(.438,mul(.723,fine)))
    col=craft._source(nt,p.inputs['Base Color'])
    tone=craft._mix_color(nt,plume,(.217,.251,.279),(.569,.639,.668))
    nt.links.new(craft._mix_color(nt,film,col,tone),p.inputs['Base Color'])
    for inp,k in [('Roughness',.486),('Alpha',.654)]:
        val=craft._source(nt,p.inputs[inp],'VALUE')
        nt.links.new(add(val,mul(k,film)),p.inputs[inp])
    nt.links.new(sub(.68,mul(.54,film)),p.inputs['Coat Weight'])
    nt.links.new(sub(.355,mul(.305,film)),p.inputs['Metallic'])

def glaze(cab):
    mesh=cab.data
    margin=mesh.attributes.new(PFX+'frost_margin','FLOAT','POINT')
    for i,v in enumerate(mesh.vertices):
        t=(v.co.z-1.322)/.624
        u=v.co.y/(.90-.105*t)
        margin.data[i].value=sweep(u)-t
    frost_glass(mats['glass'],False)
    frost_glass(mats['windscreen'],True)

def cornice_return():
    # Tuck the roof drift into the windshield, with more snow on the
    # lee end of the header. The upper edge is buried under the rack.
    rows=[]
    for j in range(69):
        v=j/34-1
        k=fb(v,.074,3,9)
        p=fb(v,1,0,27)
        n=fb(v,-3.07,0,4)
        h=.988+.037*k+.019*p-.021*n
        rows.append([screen(v,h+t+.008*p,d+.024*k+.022*n+.009*p)
                     for t,d in [(-.075,.035),(-.043,.081),(-.023,.112),(.005,.127),(.061,.117),(.107,.085),(.118,-.024)]])
    loft('snow',rows,True,True,True,True)


def old_scars():
    # Worn paint, diagonal drag scratches and brine creeping below the
    # exposed metal. All layers sample the dented skin rather than hovering.
    for i,(x,z,w,h,t) in enumerate([
        (-.085,1.153,.04,.012,-.17),(.16,1.131,.065,.006,.11),(.199,1.145,.028,.01,-.09),
        (.731,.922,.07,.015,.13),(.83,.918,.048,.007,.21),(.90,.972,.023,.009,.17),
        (.622,1.051,.027,.013,.153),(1.075,.932,.039,.026,-.43),(1.176,.873,.047,.012,-.37),
        (1.483,1.121,.043,.013,-.11),(1.79,1.036,.028,.016,.12),(2.18,1.138,.046,.01,.49),
        (2.311,.966,.031,.006,.27),(2.293,1.187,.041,.019,-.318),(-.284,.82,.039,.011,.11)]):
        chip(x,z,-1,w,h,'primer' if i%4 else 'rust',.019,t)
        if i in (1,4,7,9,12,13):
            for k in range(2):
                length=rng.uniform(.035,.149)
                rows=[]
                for j in range(12):
                    u=j/11
                    xx=x+k*.022+.005*sin(3*u+i)+.006*u
                    zz=z-u*length
                    width=.011*(1-u*.913)*rng.uniform(.477,1.39)
                    rows.append([flank(xx+width*d,zz,-1,.0034) for d in SIDES])
                loft('bleed',rows)
    for x,z,length,slant in [(.579,.896,.355,.182),(.652,.881,.257,.169),(1.046,.961,.233,-.466),
                (1.261,1.044,.683,-.036),(-.162,1.114,.225,.068),(-.646,.817,.359,.024)]:
        for k in range(3):
            rows=[]
            for j in range(22):
                t=j/21
                xx=x+length*t
                zz=z+length*t*slant+.006*sin(t*6)+.007*k+.003*rng.uniform(-1,1)
                h=.004*max(.023,sin(t*pi))**.56*rng.uniform(.25,1.35)
                rows.append([flank(xx,zz+h*d,-1,.0041+.0006*k) for d in SIDES])
            loft(('undercoat','brine','rubbed')[k],rows)
    for x in (-.081,.203,.853,1.451,1.942,2.237):
        # Spindrift and dried brine gather in streaks running back from the wheel.
        for k in range(8):
            xx=x+rng.uniform(-.081,.062)
            zz=rng.uniform(.79,1.123) if x<1 else rng.uniform(1.004,1.139)
            chip(xx,zz,-1,rng.uniform(.004,.022),rng.uniform(.002,.008),
                rng.choice(['slush','undercoat','brine']),.019,-.184)
    # Small corners of primer show through the chipped wheel lip.
    for phi in (.706,2.273):
        for i in range(3):
            rows=[]
            for j in range(18):
                u=j/17
                t=phi+(u-.5)*(.199-.041*i)
                w=rng.uniform(.010,.03)*(1-i*.27)*(sin(u*pi)**.56+.11)
                row=[]
                for d in (-1,0,1):
                    radius=.538+.003*i+w*d
                    y=interp(radius,[(.512,1.023),(.536,1.03),(.556,1.024),(.585,.982)])
                    row.append((AXLES[1]+radius*cos(t),-y-.003-.001*i,R+radius*sin(t)))
                rows.append(row)
            loft(('undercoat','rust','primer')[i],rows)
    # Red/orange reflector fractured at the rear fastener
    for trace in [[(2.18,.89),(2.19,.912),(2.226,.92),(2.215,.937)],
                  [(2.19,.912),(2.217,.906),(2.237,.911),(2.273,.889)]]:
        tube('pitch',[(x,-1.004+.069*(x-2.222),z) for x,z in trace],.0047,5)
    for x in (2.164,2.283):
        cyl('steel',(x,-.989,.91),(x,-1.005,.91),.0065,7,False)


def winter_fittings():
    # Block-heater inlet led through broken grille, capped for the road.
    # The line passes behind the top rib and out through the missing louvers.
    tube('cord',[(2.536,-.299,.93),(2.589,-.269,.956),(2.624,-.251,.953),
                 (2.638,-.196,.916),(2.641,-.143,.898),(2.642,-.107,.9),
                 (2.645,-.06,.946),(2.642,-.054,.994)],.011,8)
    b=V((2.63,-.052,1.012))
    box('iron',b-X*.014,(.024,.117,.082),.009,(.025,0,0))
    cyl('rubber',b-X*.022,b+X*.027,.041,14)
    cyl('orange',b+X*.019,b+X*.033,.043,14)
    cyl('abs',b+X*.029,b+X*.052,.035,14)
    box('steel',b+X*.052,(.011,.029,.014),.003)
    box('iron',b+Z*.039,(.051,.039,.012),.003)
    for y in (-.229,-.268):
        ring('brine',(2.594,y,1.007),X,Z,.029,.0056,14,5)
    tube('binding',[(2.61,-.225,1.028),(2.623,-.23,.982),(2.653,-.207,.953),
                    (2.65,-.216,.919),(2.636,-.211,.912),(2.605,-.255,.984),
                    (2.61,-.27,1.017)],.0056,6)
    # A faded soft shackle frozen to the eye. Double webbing, bartacks and
    # a rubber anti-chafe sleeve sewn over the loaded turn of the strap.
    path=[(2.65,-.423,.61),(2.679,-.461,.573),(2.688,-.448,.526),
          (2.691,-.425,.477),(2.684,-.437,.408),(2.652,-.465,.328),(2.628,-.486,.296),
          (2.612,-.507,.299),(2.612,-.523,.316),(2.608,-.523,.418),
          (2.623,-.497,.477),(2.645,-.438,.503),(2.65,-.423,.56)]
    rows=[]
    for j,p in enumerate(path):
        t=(V(path[(j+1)%len(path)])-V(path[j-1])).normalized()
        u=t.cross(V((.89,.44*sin(j*.923),.06))).normalized()
        v=u.cross(t)
        rows.append([V(p)+u*r+v*s for r,s in [(-.029,-.005),(-.03,.004),(-.023,.006),(.024,.007),(.03,.004),(.029,-.005)]])
    loft('rescue',rows,True,False,True,False,True)
    for j in (1,4): tube('binding',[q[j] for q in rows],.0033,5,True)
    p=V(path[3])
    box('rubber',p,(.029,.078,.058),.009,(.21,.023,-.044))
    for i in range(3): box('brine',p+V((.015,0,(i-1)*.013)),(.004,.057,.004))
    for y in (-.512,-.495,-.47):
        ell('slush',(2.626,y,.32),(.017,.031,.029),7,4,.816,.22)
    # Return ridges in the unlit optics, salt scum on the surrounds.
    for sign in SIDES:
        for y,z,r in [(.672,1.075,.094),(.841,1.076,.071)]:
            M=Euler((0,0,.39*y*sign)).to_matrix()
            c=V((front_x(y),y*sign,z))
            def arc(begin,end,rad,off):
                return [c+M@V((off,r*rad*cos(t),r*rad*sin(t))) for t in [begin+(end-begin)*i/16 for i in range(17)]]
            tube('tin',arc(.522,2.54,.922,-.013),.0059,5)
            tube('steel',arc(3.134,5.89,.94,-.013),.0043,5)
            tube('chrome',arc(.514,2.3,.366,.0004),.0041,5)
        for y in (.641,.902):
            cyl('steel',(front_x(y),sign*y,1.173),(front_x(y)+.012,sign*y,1.173),.008,7,False)
        # Exposed amber corners, prismatic strip and a sealing lip
        pts=[(front_x(y)+.003,sign*y,z) for y,z in [(.939,.977),(.951,.995),(.951,1.067),(.94,1.138),(.911,1.159)]]
        tube('orange',pts,.0107,6)
        tube('aluminium',[(x-.001,y-.017*sign,z) for x,y,z in pts],.0048,5)
        for j in range(10):
            y=.606+j*.0326
            x=front_x(y)+.002
            z=.966+.009*abs(y-.708)
            box('tin' if j<6 else 'orange',(x,y*sign,z),(.01,.024,.012),.003,(0,0,sign*.294))
    # Half-detached gasket, silver repair staple and dark radial fracture
    tube('pitch',[(front_x(y)+.022,-y,z) for y,z in
        [(.913,1.168),(.901,1.11),(.92,1.084),(.897,1.026),(.876,1.007),(.871,.972)]],.0038,5)
    tube('melt',[(front_x(y)+.023,-y,z) for y,z in [(.921,1.085),(.948,1.038),(.959,1.032)]],.004,5)
    tube('steel',[(2.452,-.991,1.074),(2.483,-.996,1.079),(2.498,-.966,1.067)],.006,6)

def beacon():
    # Caged amber road-service beacon. A solid, ribbed, unpowered lens.
    b=V((-.316,-.932,2.381))
    box('iron',(-.316,-.867,2.193),(.154,.127,.072),.009)
    box('steel',(-.316,-.927,2.273),(.107,.043,.196),.006)
    rail('iron',(-.316,-.91,2.18),(-.316,-1.008,2.349),.024,.052,.003)
    box('iron',b-.023*Z,(.203,.208,.028),.008)
    for s in SIDES:
        p=b+V((s*.036,-.019,-.181))
        cyl('iron',p,p-Y*.013,.012,6,False)
    cyl('rubber',b-.019*Z,b+.022*Z,.089,19)
    ring('steel',b+.013*Z,X,Y,.089,.007,20,5)
    loft('signal',[[b+V((r*cos(t*TAU/22),r*sin(t*TAU/22),z)) for t in range(22)]
             for z,r in ((.016,.077),(.03,.082),(.042,.076),(.107,.071),(.116,.071),(.132,.057))],True,True)
    for z in (.038,.062,.084,.107):
        ring('reflector' if z!=.084 else 'amber',b+Z*z,X,Y,.08-z*.063,.004,18,4)
    for i in range(4):
        u=V((cos(i*pi/2+.31),sin(i*pi/2+.31),0))
        tube('iron',[b-.006*Z+.097*u,b+.122*Z+.089*u,b+.149*Z+.079*u,b+.155*Z+.051*u],.008,6)
    ring('iron',b+.154*Z,X,Y,.061,.009,17,5)
    ell('snow',b+V((.007,.005,.158)),(.089,.095,.035),14,5,.789,.198)
    for j in range(5):
        ell('rime',b+V((.046-.026*j,-.055,.143)),(.022,.033,rng.uniform(.012,.043)),8,4,.841,.174)
    tube('pitch',[b-.036*Z,b+V((-.092,-.028,-.054)),b+V((-.118,-.031,-.183)),
                  (-.504,-.961,2.143),(-.64,-.863,2.142),(-.633,-.798,2.175)],.011,6)


def scouring_powder():
    # The moving layer is just a dusting in contact with the parked truck.
    # Preserve the frozen crust and the fixed roughness underneath. Stretch
    # the grain into narrow streaks along wind in truck space.
    m=mats['snow']
    nt=m.node_tree
    p=craft.principled(m)
    def op(k,x,y=None,clip=False): return craft._math(nt,k,x,y,clamp=clip)
    tc=nt.nodes.new('ShaderNodeTexCoord')
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'],sep.inputs[0])
    normal=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(nt.nodes.new('ShaderNodeNewGeometry').outputs['Normal'],normal.inputs[0])
    mapping=nt.nodes.new('ShaderNodeMapping')
    nt.links.new(tc.outputs['Object'],mapping.inputs['Vector'])
    mapping.inputs['Rotation'].default_value.z=-.504
    mapping.inputs['Scale'].default_value=(1.,1.,.847)
    shape=nt.nodes.new('ShaderNodeVectorMath')
    shape.operation='MULTIPLY'
    nt.links.new(mapping.outputs[0],shape.inputs[0])
    shape.inputs[1].default_value=(3.47,33.7,13.6)
    grain=craft._noise(nt,1,3,coords=shape.outputs[0],rough=.634).outputs[0]
    grains=op('MULTIPLY',op('SUBTRACT',grain,.503),7.71,True)
    roof=op('MULTIPLY',op('SUBTRACT',sep.outputs['Z'],1.286),13.,True)
    exposed=op('MULTIPLY',op('SUBTRACT',normal.outputs['Z'],.193),1.53,True)
    move=mapping.inputs['Location']
    pressure=nt.nodes.new('ShaderNodeValue').outputs[0]
    run=0.
    for f in range(0,123,2):
        g=gust(f-1)
        run+=.065+.152*g+.017*sin(f*.52)
        move.default_value.x=-run
        move.keyframe_insert('default_value',index=0,frame=f)
        pressure.default_value=.084+.566*g
        pressure.keyframe_insert('default_value',frame=f)
    action=nt.animation_data.action
    action.name=PFX+'Powder_sweep'
    for fc in action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'
    fac=op('MULTIPLY',op('MULTIPLY',roof,exposed),op('MULTIPLY',pressure,grains))
    color=craft._mix_color(nt,grain,(.134,.217,.316),(.497,.601,.683))
    nt.links.new(craft._mix_color(nt,fac,craft._source(nt,p.inputs['Base Color']),color),p.inputs['Base Color'])

def patch_tail(f):
    # A short piece of foil tape has curled off the secondhand mirror.
    p=V((1.056,-1.276,1.461))
    rows=[]
    for i in range(17):
        t=i/16
        g=gust(f-3.1*t)
        twist=t*(.55+.77*sin(.53*f-6*t))
        v=.021*(X*cos(twist)+Y*sin(twist))
        rows.append([p+j*v+Z*.004*(1-j*j) for j in (-1.,-.15,.65,1.)])
        angle=.084+.823*g+(.18+.321*g)*sin(.837*f-8.2*t+.7*sin(f*.246))
        p+=.0114*V((sin(angle),-.257*cos(4*t),-cos(angle))).normalized()
    loft('steel',rows)
    tube('stitch',[row[-1] for row in rows],.0031,5)
    loft('rubber',[[p-.002*Y for p in row] for row in rows[-4:-2]])

def final_trim():
    # The tear follows an existing strip of the foil. Leave a narrow
    # gap between this scuffed patch and the replacement indicator.
    for j in range(2):
        x=1.056+.046*j
        poly=[(x+.013,-1.267,1.547),(x,-1.276,1.512),(x,-1.28,1.478),
              (x,-1.274,1.445),(x,-1.252,1.421),(x,-1.215,1.399)]
        loft('steel' if j==0 else 'iron',[[V(p)+k*X for k in (-.018,.018)] for p in poly])
    # A visibly old permit on the rear side window with a chipped top corner.
    def pane(x,z):
        return V((x,-.937+.156*(z-1.304),z))
    c=pane(-.402,1.513)
    u=X+.103*Z
    v=Z-.103*X+.156*Y
    for mat,w,h,d in [('paper',.081,.055,.0),('navy',.074,.048,.001)]:
        a.add(mat,[c+w*t*u+h*r*v-Y*d for t,r in [(-1,-1),(1,-1),(1,.591),(.51,1),(-1,1)]],[(0,1,2,3,4)])
    for j in range(3):
        x=-.046+.034*j
        a.add('decal' if j!=2 else 'safety',[c+(x+.012*i+.017*k)*u+.029*k*v-.002*Y
              for i,k in [(-1,-1),(1,-1),(1,1),(-1,1)]],[(0,1,2,3)])
    # Runnels under the tape repairs, gritty slush along the windshield
    # lower perimeter, desiccated salt around the door release and key.
    for j in range(6):
        x=.153+.032*j
        tube('wipe_film',[pane(x+.005*cos(k*1.51+j),1.812-.048*k+.021*j) for k in range(8)],.0035,5)
    for j in range(42):
        u=rng.choice([-.84,-.636,.22,.704,.87])+rng.uniform(-.068,.067)
        t=sweep(u)+rng.uniform(-.031,.019)
        ell('ice' if j%3 else 'rime',screen(u,t,.006),(.01,.015,rng.uniform(.008,.024)),7,3,.88,.24)
    p=flank(.138,1.137,-1,.003)
    cyl('pitch',p,p-Y*.016,.023,14,False)
    cyl('tin',p-Y*.016,p-Y*.022,.017,12,False)
    box('ink',p-Y*.022,(.007,.003,.021),rot=(0,.023,0))
    for i in range(11):
        x=rng.uniform(-.071,.112)
        z=1.107+.021*sin(x*15)
        ell('slush' if i%2 else 'undercoat',flank(x,z,-1,.006),(.016,.006,rng.uniform(.004,.014)),7,3,.721,.317)
    for x in (-.077,.097):
        frozen_tip((x,-1.021,1.154),.008,rng.uniform(.046,.069))
    # A crust runs out past the chrome strip above the lamp, with two
    # distinct families of narrow ice pendants beneath that overhang.
    for y,length in [(-.932,.118),(-.907,.073),(-.857,.032),(-.652,.066),
                (-.619,.089),(-.597,.113),(-.564,.047),(-.473,.091),(.313,.081),
                (.389,.054),(.417,.095),(.449,.041),(.751,.115),(.773,.049),(.796,.075)]:
        x=front_x(y)+.034
        z=1.259-.051*abs(y)**3
        ell('rime',(x,y,z+.008),(.032,.031,.025),8,4,.791,.224)
        frozen_tip((x,y,z),rng.uniform(.008,.016),length)
    for y in (-.805,-.61,.537,.675,.741):
        frozen_tip((bump_x(y)+.006,y,.816+.046*y**4),rng.uniform(.011,.018),rng.uniform(.036,.09))
    # Scuffed corners on the bumper shoes.
    for s in SIDES:
        x=2.411
        y=s*1.022
        for j in range(4):
            dx=.014*j
            tube('brine',[(x-dx,y,.658+.021*j),(x+.058-dx,y,.684+.016*j),
                          (x+.08-dx,y,.708+.016*j)],[.002,.005,.001],4)


# --- Package entry point -------------------------------------------------


def build():
    """Build TRUCK independently of the status of all adjacent packages.
    The assembly buffers use truck-space metre coordinates even on the small
    weathering passes, so road film can cross a panel seam continuously.
    """
    global col,rng
    col=bpy.data.collections.new('TRUCK')
    bpy.context.scene.collection.children.link(col)
    rng=Random(SEED)
    palette()
    service_materials()
    finish_paint()
    powder_shaders()
    scouring_powder()
    wheel_phases.clear()
    assembly('Body',body)
    assembly('Hood',hood)
    assembly('Bed',bed)
    for i,x in enumerate(AXLES):
        for s in SIDES:
            suffix=str(i)+('_R' if s<0 else '_L')
            assembly('Arch_'+suffix,arch,x,s)
            assembly('Wheel_'+suffix,wheel,x,s)
    glaze(assembly('Greenhouse',cabin))
    assembly('Cab_interior',cockpit)
    assembly('Field_kit',cab_gear)
    assembly('Radiator',grille)
    for s in SIDES: assembly('Headlights_'+str(s),headlamp,s)
    assembly('Bumper',bumper)
    assembly('Arms',wipers)
    assembly('Drift',snow_caps)
    rng=Random(WEATHER_SEED)
    assembly('Wiper_arc',windshield_snow)
    assembly('Bumper_ice',bumper_snow)
    assembly('Carrier_snow',rack_snow)
    # Paint transfers follow the skin and cannot throw a shadow onto it.
    marks=assembly('Paint_transfers',paint_transfers)
    marks.visible_shadow=False
    assembly('Running_trim',side_hardware)
    assembly('Carrier',carrier)
    assembly('Ladder',ladder)
    assembly('Load',cargo)
    assembly('Packed_wheels',tire_packing)
    assembly('Glass_melt',wet_windshield)
    assembly('Chassis',running_gear)
    assembly('Shackle',tow_fittings)
    assembly('Front_details',nose_finishing)
    assembly('Replacement_cap',mirror_repairs)
    assembly('Whip_mount',antenna_base)
    assembly('Tarp_anchors',rig_tarp)
    assembly('Gutter_ice',windward_ice)
    moving_mesh('Whip',whip,WHIP_STEP)
    moving_mesh('Canvas',fly,CANVAS_STEP)
    moving_mesh('Webbing',flying_tail,TAIL_STEP)
    rng=Random(SEED+17)
    assembly('Pod_bracket',rack_accessories)
    assembly('Markings',tags)
    assembly('Cornices',cornices)
    assembly('Roof_return',cornice_return)
    assembly('Wheel_crust',packed_shoes)
    assembly('Impact_scars',old_scars).visible_shadow=False
    assembly('Cold_start',winter_fittings)
    assembly('Beacon_guard',beacon)
    assembly('Broken_elastic',lash_repair)
    assembly('Ice_and_trim',final_trim)
    moving_mesh('Peeling_tape',patch_tail,1)
