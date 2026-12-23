"""Panel 4, quick-reference shelf and controllers, LM-5.

Panel drawing coordinates throughout are millimetres, (x, z, d) seen from
the operator, d increasing OUT of the panel.  d=0 at the DSKY datum, not
at the back of the casting. Stand and lathe coordinates are XYZ, also mm.
The three handholds, rate switch, stop and panel datums are the shared ones.
"""
from math import sin, cos, sqrt, pi, tau, radians, exp, atan2
from random import Random
import bpy
from mathutils import Vector, Matrix, Euler
from mathutils.geometry import tessellate_polygon
import base, shared

SEED = 7041969
SIDES = (-1, 1)
SWITCHES = ((44.5, 'ACA/4JET'), (-42., 'TTCA/TRANSL'))
SMALL_TOGGLES = 2
N_PAGES = 11
N_RINGS = 3
RING_X = tuple(57.*(i-1) for i in range(N_RINGS))
N_BOOTS = 3
N_FOLDS = 5
N_SHELL_SEGMENTS = 44
SLEEVE_SEGMENTS = 28
N_TEETH = 17
TOGGLE_AXIS = 142.45
GATE_WIDTH = 207.6
GATE_HEIGHT = 204.6
HINGE = (0, -116., 0.8)
HINGE_PITCH = radians(-10.5)
# On each side of the keyboard, excluding small retaining pins.
STEP=[(124,-73),(129,-78),(164,-78),(164,-8),(151,-8),(151,6),(164,6),
            (164,94),(133,94),(124,85),(124,17),(129,11),(129,2),(124,-4)]
PINS=(88.75,-68.2)
FRAME_BOLTS = ((119.4,84.3), (119.,7.), (158.,-1.), (154.,-99.6))
SMALL_BOLTS = ((117.8,-77.6), (118.4,-104.4), (135.,-104.1), (158.,-85.4))
TURN = (21, -56, 40, -22, 73, 8, -67, 32)
NORMAL = (pi/2, 0, 0)
ZERO = (0, 0, 0)

def mm(v):
    return tuple(k/1000 for k in v)

def pt(x,z,d):
    return mm((x,-d,z))

def plate(k,parent,name,x,z,d,w,h,t,mat,r=.25,rot=ZERO):
    """Rectangular piece centred in z and x, with front face at d."""
    return k.box(name,pt(x,z,d-.5*t),mm((w,t,h)),mat,parent,rot,r*.001)

def disk(k,parent,name,x,z,d,r,t,mat,n=36,bevel=.1):
    return k.cyl(name,pt(x,z,d-.5*t),r*.001,t*.001,mat,parent,NORMAL,n,bevel*.001)

def ink(k,parent,text,x,z,d,h,m,w=None,angle=0):
    o=k.text('Stencil',text,pt(x,z,d),h*.001,m,parent,(pi/2,angle,0),
             width=w*.001 if w else None)
    o.data.resolution_u=4
    if m.name.endswith('EL white'):
        if '4' not in text:o.data.offset=.000023
        o.scale.x*=.94
    if m.name.endswith('Printed lacquer'):
        o.scale.x*=.93
    o.data.space_character=1.03
    return o

def outline(x,z,w,h,r=1,n=5):
    return [(x+sx*(w/2-r)+r*cos(a),z+sz*(h/2-r)+r*sin(a))
            for i,(sx,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for a in [(i+j/n)*pi/2 for j in range(n+1)]]

def circle(x,z,r,n=36):
    return [(x+r*cos(tau*i/n),z+r*sin(tau*i/n)) for i in range(n)]

def inset(ring,dist):
    """Offset to the left of the path, incl. the return of a pierced edge."""
    out=[]
    for i,v in enumerate(ring):
        a=Vector(v)-Vector(ring[i-1])
        b=Vector(ring[(i+1)%len(ring)])-Vector(v)
        a.normalize(); b.normalize()
        bisector=(a+b)*dist/max(.25,1+a.dot(b))
        out.append((v[0]-bisector.y,v[1]+bisector.x))
    return out

def sheet(k,parent,name,border,d,t,mat,bevel=.2,holes=()):
    """Routed sheet with real cuts. Roll the lips before tessellation so
    the narrow triangles between fasteners cannot distort the bevel."""
    rings = [border]+[loop[::-1] for loop in holes]
    radii=[min(bevel,.45*t)]+[min(.105,bevel,.4*t)]*len(holes)
    skin=[inset(a,r) for a,r in zip(rings,radii)]
    tri=tessellate_polygon([[Vector(p) for p in ring] for ring in skin])
    vv=[pt(x,z,depth) for depth in (d,d-t) for ring in skin for x,z in ring]
    half=len(vv)//2
    ff=[]
    for i,j,l in tri:
        if (Vector(vv[j])-Vector(vv[i])).cross(Vector(vv[l])-Vector(vv[i])).y>0:
            j,l=l,j
        ff.extend(((i,j,l),(l+half,j+half,i+half)))
    first=0
    for ring,r in zip(rings,radii):
        count=len(ring)
        prev=first
        for inset_r,dep in ((.293*r,d-.293*r),(0,d-r),(0,d-t+r),(.293*r,d-t+.293*r),(r,d-t)):
            cur=first+half if dep==d-t else len(vv)
            if dep!=d-t:vv.extend([pt(x,z,dep) for x,z in inset(ring,inset_r)])
            for i in range(count):
                j=(i+1)%count
                ff.append((prev+i,cur+i,cur+j,prev+j))
            prev=cur
        first+=count
    return k.mesh(name,vv,ff,mat,parent)

def turn(k,parent,name,at,profile,mat,n=40,rot=ZERO):
    """Turn a list of (axial position, radius) sections about local Z."""
    key=('turned',tuple(profile),n,mat)
    if key not in k.cache:
        vv=[mm((r*cos(tau*i/n),r*sin(tau*i/n),z)) for z,r in profile for i in range(n)]
        ff=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
            for j in range(len(profile)-1) for i in range(n)]
        end=(len(profile)-1)*n
        ff+=[tuple(reversed(range(n))),tuple(range(end,end+n))]
        data=k._geo(name,vv,ff,mat,True)
        data.polygons[-1].use_smooth=data.polygons[-2].use_smooth=False
        k.cache[key]=data
    return k._obj(name,k.cache[key],at,rot,parent)

def paint(k):
    return dict(
        well=k.mat('Deep recess','202321',.18,.6),
        case=k.mat('Rear casting','525756',.29,.54),
        face=k.mat('Baked enamel','77808A',.24,.48),
        insert=k.mat('Phenolic insert','666F78',.135,.51),
        rail=k.mat('Returned channel','949690',.61,.395),
        guard=k.mat('Anodised guard','757E81',.485,.414),
        punch=k.mat('Spot face','62676A',.56,.391,noise=1419,bump=.000038),
        polish=k.mat('Bright lip','999D98',.68,.367),
        edge=k.mat('Exposed alloy',shared.DURAL,.84,.33,noise=520,bump=.000026),
        lathe=k.mat('Tool cut','596061',.73,.45,noise=1050,bump=.000042),
        dulled=k.mat('Passivated steel','8D9394',.72,.427),
        pin=k.mat('Plated screw','B6AA8D',.747,.361),
        metal=k.mat('Nickel steel','ADB2AE',.88,.33),
        brass=k.mat('Cadmium plate','AF9C75',.78,.41),
        boot=k.mat('Silicone boot','80432F',.06,.47,noise=420,bump=.000075),
        boot2=k.mat('Fresh seal','97543B',.025,.52,noise=664,bump=.000062),
        crease=k.mat('Silicone crease','502F25',.03,.58),
        crimp=k.mat('Swaged aluminium','B7BDB9',.69,.365,noise=1145,bump=.000016),
        rubber=k.mat('Neoprene','393B38',.02,.49),
        ivory=k.mat('Insulator','B3BAA5',.05,.37),
        buff=k.mat('Rubbed insulator','B2BBAA',.03,.367),
        amber=k.mat('Ambered resin','ABAE9F',.035,.388),
        cool=k.mat('Pale resin','A0AEA3',.025,.399),
        seam=k.mat('Flash at mould','969883',.03,.347,noise=830,bump=.000029),
        black=k.mat('Lacquer',shared.CARBON,.08,.51),
        letters=shared._emit(k,'EL white',shared.PORCELAIN,.056,'939C99',.54),
        legend=k.mat('Printed lacquer','A6AA9F',.03,.5),
        white=k.mat('Marking ink','B1B3A4',0,.6),
        chart=k.mat('Chart lettering','888D81',0,.63),
        book=k.mat('Ivory stock','C2BDAC',0,.74,noise=350,bump=.00007),
        yellow=k.mat('Yellow resin','B4841A',.16,.38),
        grip=k.mat('Worn phenolic','D2C5A8',.045,.42),
        old=k.mat('Yellowed cheek','C3B392',.055,.445),
        cover=k.mat('Pale bellows','B5B7AA',.04,.46),
        patch=k.mat('Brushed touch up','717A80',.22,.37,noise=855,bump=.000067),
        stain=k.mat('Graphite stain','5C5B52',.22,.51,noise=340,bump=.000032),
        braid=k.mat('Taped cable','242931',.07,.54,noise=1020,bump=.000064),
        varnish=k.mat('Sealing varnish','794736',.08,.367,noise=980,bump=.000047),
        seal=k.mat('Torque stripe','94462A',0,.47,noise=450,bump=.000033),
    )

def finish_surface(mat,seed,texture,amount,depth,brushed=1.,contact=None):
    """Metric texture. Enamel stipple, use over centimetres, tool marks over
    fractions of a millimetre. All coordinates live on the moving parts.
    """
    nt=mat.node_tree
    nodes=nt.nodes
    link=nt.links.new
    p=nodes['Principled BSDF']
    p.location=(350,65)
    nodes['Material Output'].location=(660,65)
    def place(kind,x,y):
        n=nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def value(node,slot,v):
        if isinstance(v,(float,int)): node.inputs[slot].default_value=v
        else:link(v,node.inputs[slot])
    def op(code,a,b,x,y):
        n=place('Math',x,y)
        n.operation=code
        value(n,0,a);value(n,1,b)
        return n.outputs[0]
    pos=place('TexCoord',-2110,580).outputs['Object']
    obj=place('ObjectInfo',-2110,230).outputs['Random']
    shift=place('VectorMath',-1870,480)
    shift.operation='ADD'
    link(pos,shift.inputs[0]);link(obj,shift.inputs[1])
    vec=shift.outputs[0]
    if brushed>1:
        stretch=place('VectorMath',-1640,320)
        stretch.operation='MULTIPLY'
        link(vec,stretch.inputs[0])
        stretch.inputs[1].default_value=(1.,1.,1./brushed) if contact in ('rail','polish') else (1./brushed,1.,1.)
        strands=stretch.outputs[0]
    else:strands=vec
    def noise(uv,scale,detail,y,label):
        n=place('TexNoise',-1420,y)
        n.label=label
        n.inputs['Scale'].default_value=scale
        n.inputs['Roughness'].default_value=.63
        n.inputs['Detail'].default_value=detail
        link(uv,n.inputs['Vector'])
        return n.outputs[0]
    def remap(f,lo,hi,x,y,start=.26,end=.74):
        n=place('MapRange',x,y)
        for i,v in enumerate((f,start,end,lo,hi)):value(n,i,v)
        return n.outputs[0]
    coarse=noise(vec,36+seed,3.8,840,'Hand polish')
    grain=noise(strands,texture,2.8,390,'Mill finish' if brushed>1 else 'Pigment')
    fine=noise(strands,texture*2.37,2,-50,'Tooth')
    gloss=op('ADD',remap(coarse,-.076,.084,-1120,870),
             remap(grain,-.102,.086,-1120,570),-864,730)
    tint=op('ADD',remap(coarse,-amount*.65,amount*.65,-1120,275),
            remap(grain,1-amount,1+amount,-1120,-38),-843,183)
    if contact in ('tip','grip','amber'):
        # Rubbing follows the crown of the bat or the palm of the commander.
        z=place('SeparateXYZ',-1800,-345)
        link(pos,z.inputs[0])
        dist=z.outputs['Z']
        if contact=='grip':
            dist=op('ABSOLUTE',op('SUBTRACT',dist,.108,-1540,-480),0,-1340,-480)
        smear=remap(coarse,-.004,.004,-1100,-370)
        d=op('ADD',dist,smear,-896,-450)
        mask=remap(d,0,1,-690,-465,.014,.024) if contact!='grip' else remap(d,1,0,-690,-465,.024,.056)
        gloss=op('SUBTRACT',gloss,op('MULTIPLY',mask,.093 if contact=='grip' else .125,-443,-350),-223,642)
        tint=op('ADD',tint,op('MULTIPLY',mask,.109,-440,-580),-210,188)
        if contact!='grip':
            # The cap is cloudier toward the spigot. Thumb polish reaches a
            # little further over one shoulder of the oldest one.
            below=remap(dist,-.175,.04,-1340,-771,.013,.0245)
            tint=op('ADD',below,tint,-10,53)
            if contact=='amber':
                mark=place('VectorMath',-1641,-1079)
                mark.operation='DISTANCE'
                link(pos,mark.inputs[0])
                mark.inputs[1].default_value=(-.0019,-.0035,.0262)
                field=op('ADD',mark.outputs[1],remap(grain,-.00095,.0014,-1350,-1019),-1120,-988)
                glaze=remap(field,1,0,-865,-970,.00072,.00534)
                tint=op('SUBTRACT',tint,op('MULTIPLY',glaze,.31,-620,-934),-92,-89)
                gloss=op('SUBTRACT',gloss,op('MULTIPLY',glaze,.041,-605,-1156),-70,418)
    elif contact=='insert':
        # A narrow shadow of accumulated handling around the compressed seal.
        q=place('SeparateXYZ',-1880,-315)
        link(pos,q.inputs[0])
        u=op('ABSOLUTE',q.outputs['X'],0,-1620,-450)
        v=op('ABSOLUTE',op('SUBTRACT',q.outputs['Z'],.00125,-1610,-666),0,-1390,-644)
        uv=place('CombineXYZ',-1140,-447)
        link(u,uv.inputs[0]);link(v,uv.inputs[1])
        delta=place('VectorMath',-926,-445)
        delta.operation='DISTANCE'
        delta.inputs[1].default_value=(TOGGLE_AXIS*.001,.04325,0)
        link(uv.outputs[0],delta.inputs[0])
        dirt=op('ADD',delta.outputs[1],remap(grain,-.00045,.00065,-930,-670),-705,-442)
        mask=remap(dirt,1,0,-507,-405,.00956,.0114)
        tint=op('SUBTRACT',tint,op('MULTIPLY',mask,.38,-280,-341),-80,153)
    if contact=='polish':
        # This is the returned edge of the sheet nearest the switches.
        # Polishing leaves only a little local variation in specularity.
        gloss=op('MULTIPLY',gloss,.63,-430,653)
    hue=place('VectorMath',125,254)
    hue.operation='SCALE'
    hue.inputs[0].default_value=mat.diffuse_color[:3]
    link(tint,hue.inputs['Scale']);link(hue.outputs[0],p.inputs['Base Color'])
    r=op('ADD',gloss,mat.roughness,125,541)
    link(r,p.inputs['Roughness'])
    bump=place('Bump',132,-287)
    bump.inputs['Distance'].default_value=depth*1.e-6
    bump.inputs['Strength'].default_value=.66
    link(fine,bump.inputs['Height']);link(bump.outputs[0],p.inputs['Normal'])

def silkscreen(mat,on=False):
    # Small voids in the ink follow variations in the screen deposit.
    # Object space follows the type, including the rotated adhesive tags.
    nt=mat.node_tree
    link=nt.links.new
    p=nt.nodes['Principled BSDF']
    def make(kind,x,y):
        node=nt.nodes.new('ShaderNode'+kind)
        node.location=(x,y)
        return node
    xyz=make('TexCoord',-1220,240)
    obj=make('ObjectInfo',-1220,-55)
    v=make('VectorMath',-1000,245)
    v.operation='ADD'
    link(xyz.outputs['Object'],v.inputs[0])
    link(obj.outputs['Random'],v.inputs[1])
    fleck=make('TexNoise',-785,266)
    fleck.inputs['Scale'].default_value=1440 if on else 1130
    fleck.inputs['Roughness'].default_value=.54
    fleck.inputs['Detail'].default_value=2.4
    link(v.outputs[0],fleck.inputs[0])
    density=make('ValToRGB',-571,297)
    ramp=density.color_ramp
    ramp.elements[0].position=.235 if on else .245
    ramp.elements[1].position=.695
    ramp.elements[0].color=(.18,.18,.18,1)
    ramp.elements.new(.333).color=(.84,.84,.84,1)
    link(fleck.outputs[0],density.inputs[0])
    ink=make('VectorMath',-268,320)
    ink.operation='SCALE'
    ink.inputs[0].default_value=mat.diffuse_color[:3]
    link(density.outputs[0],ink.inputs['Scale'])
    link(ink.outputs[0],p.inputs['Base Color'])
    if on:
        power=make('Math',-468,-124)
        power.operation='MULTIPLY'
        power.inputs[1].default_value=p.inputs['Emission Strength'].default_value
        link(density.outputs[0],power.inputs[0])
        link(power.outputs[0],p.inputs['Emission Strength'])

def stock(k):
    m=paint(k)
    silkscreen(m['letters'],True)
    silkscreen(m['legend'])
    for i,(key,grain,amt,depth,brush,mask) in enumerate((
        ('face',675,.125,47,1,None),('insert',862,.122,45,1,'insert'),
        ('case',509,.15,47,1,None),('rail',2300,.081,8,4.7,'rail'),
        ('metal',1900,.092,14,2.45,None),('brass',1080,.123,23,2,None),
        ('buff',920,.07,15,1,'tip'),('ivory',705,.087,24,1,None),
        ('rubber',485,.142,44,1,None),('black',1090,.161,21,1,None),
        ('yellow',559,.09,43,1,None),('grip',543,.077,12,1,'grip'),
        ('old',510,.082,13,1,'grip'),('cover',678,.09,28,1,None),
    )):
        finish_surface(m[key],i,grain,amt,depth,brush,mask)
    finish_surface(m['dulled'],5,2210,.19,23,2.6)
    finish_surface(m['pin'],7,1420,.097,11,2.)
    finish_surface(m['guard'],18,2040,.126,15,3.15,'rail')
    finish_surface(m['amber'],14,813,.069,14,1,'amber')
    finish_surface(m['cool'],15,750,.088,16,1,'tip')
    finish_surface(m['polish'],11,3690,.063,5.5,3.45,'polish')
    return m

# Panel 4. The DSKY manufacturer owns all screws inboard of the socket.
def slotted_head(k,p,m,x,z,d,angle,r,finish='metal',burr=0):
    """Lens head. Two spherical segments with a real milled slot between.
    Axial dimensions relative to countersink rim. Material changes in the cut.
    """
    # Cutting plane of each cheek intersects a circle at +/- asin(b/R).
    b=dict(metal=.134,pin=.116,dulled=.148)[finish]
    key=('head',r,finish,burr)
    if key not in k.cache:
        vv,ff,flat,cut=[],[],[],[]
        n=20 if r>3.4 else 16 if r==3.03 else 13
        def arc(rad,height,sign,offset=0.):
            y=b+offset
            alpha=atan2(y,sqrt(rad*rad-y*y))
            seg=[]
            for i in range(n+1):
                a=alpha+(pi-2*alpha)*i/n
                seg.append(len(vv))
                y0,h=sign*r*rad*sin(a),r*height
                if burr and i==(0 if burr>0 else n) and height>0.:
                    # Opposite banks of the kerf took the blade torque.
                    # A notch in the cut and the rolled-up edge next to it.
                    wear={.89:.4,.78:1.,.62:.23,.42:.07}.get(rad,0)
                    force=1. if sign==1 else .62
                    y0+=sign*wear*abs(burr)*force*.254
                    h+=force*abs(burr)*(.074 if rad==.62 else -.11*wear)
                vv.append(mm((sign*r*rad*cos(a),y0,h)))
            return seg
        floor=[arc(1,-.098,s) for s in SIDES]
        for a in floor:
            a.insert(n+1,len(vv))
            vv.append(mm((r if a is floor[0] else -r,0,-.098*r)))
        hoop=floor[0]+floor[1]
        bot=len(vv)
        vv.extend([(vx,vy,-r*.00037) for vx,vy,_ in vv[:bot]])
        for j,idx in enumerate(hoop):
            u=hoop[(j+1)%len(hoop)]
            ff.append((idx+bot,u+bot,u,idx))
        flat.append(len(ff))
        ff.append(tuple(i+bot for i in hoop[::-1]))
        flat.append(len(ff));cut.append(len(ff))
        ff.append((floor[0][n],floor[0][-1],floor[1][0],
                   floor[1][n],floor[1][-1],floor[0][0]))
        # A shallow crown, pronounced roll at the shoulder.
        for sign,base_arc in zip(SIDES,floor):
            loops=[base_arc[:-1]]
            for rad,h in ((1,-.038),(.988,.016),(.952,.063),(.89,.105),
                          (.78,.145),(.62,.184),(.42,.216),(.284,.227)):
                prev=loops[-1]
                cur=arc(rad,h,sign)
                ff.extend((prev[j],prev[j+1],cur[j+1],cur[j]) for j in range(n))
                loops.append(cur)
            ff.append(tuple(loops[-1]))
            flat.append(len(ff));cut.append(len(ff))
            ff.append(tuple([v[-1] for v in loops]+[v[0] for v in loops[::-1]])[::-1])
        data=k._geo('Milled slot',vv,ff,m[finish],True)
        data.materials.append(m['lathe'])
        for idx in flat:data.polygons[idx].use_smooth=False
        for idx in cut:data.polygons[idx].material_index=1
        k.cache[key]=data
    head=k._obj('Recessed slotted screw',k.cache[key],pt(x,z,d), (pi/2,radians(angle),0),p)
    # Only the slot and outer shoulder catch light. Don't round the whole dome.
    cham=head.modifiers.new('Cut lip','BEVEL')
    cham.width=.000057 if burr else .000038
    cham.segments=1
    cham.limit_method='ANGLE'
    cham.angle_limit=.79
    cham.harden_normals=True
    cham.use_clamp_overlap=False
    if burr:
        # Bright feather and the dark drag mark leading out of the slot.
        for j,sign in enumerate(SIDES):
            side=sign*(1 if burr>0 else -1)
            patch(k,head,'Upset lip',(side*r*.592,sign*(r*b+.076),r*.19+.043),
                  (side*.48,sign*.061,-.124),(-side*.02,sign*.127,-.006),m['edge'],390+j,.32,15)
            patch(k,head,'Slip on head',(side*r*.521,sign*(r*b+.431),r*.183+.033),
                  (-side*.205,sign*.496,-.026),(-side*.083,-sign*.014,.021),
                  m['lathe'],276+j,.29,15)
    return head

def screw(k,p,m,x,z,d,angle,r=3.65):
    """Captive screw in a bored seat of radius r+.82 mm."""
    # The two switch plates are held by finer screws. Of those, a pair
    # have the yellower plating of the sheet clips. A darker replacement
    # sits in the lower carrier. Keep the common slotted tooling of LOOK 28.
    plated=(r==2.45 and (z<0)==(x<0))
    dull=(x,z) in ((119.,7.),(-117.8,-77.6),(158.,-1.),(-119.4,84.3),(-135.,-104.1))
    finish='pin' if plated else 'dulled' if dull else 'metal'
    burr={(-158.,-1.):1.15,(-119.,7.):-1.,(119.,7.):.81,(154.,-99.6):-.78}.get((x,z),0)
    turn(k,p,'Countersink',pt(x,z,d),[(-2.66,r+.97),(-.2,r+.93),
             (-.01,r+.85),(.075,r+.73),(.11,r+.64),(.085,r+.51),
             (-.14,r+.27),(-.24,r+.19),(-1.11,r+.14),(-1.3,r-.09)],
             m['punch' if dull else 'rail'],40 if r>3 else 32,NORMAL)
    # The cavity masks the circumference of this dark slot floor.
    disk(k,p,'Oxide in bed',x,z,d-.86,r+.16,1.54,m['well'],36,0)
    sink=k.rng.uniform(-.188,.087)
    if (x,z) in ((158.,-1.),(-117.8,-77.6)):sink=-.471
    head=slotted_head(k,p,m,x,z,d+sink,angle,r,finish,burr)
    head.scale.z=1.+.11*sin(radians(angle)*7.3)
    if (x,z) in ((-158.,-1.),(-119.,7.),(-117.8,-77.6),
                 (119.,7.),(158.,-85.4),(119.4,84.3)):
        # A few short crazes in the primer just outside the pressed cup.
        rng=Random(int(x*50+z))
        a=rng.uniform(0,tau)
        for n in range(3):
            a+=rng.uniform(.12,.43)
            half=rng.uniform(.05,.18)
            rim=r+.99+.068*n
            path=[pt(x+rim*cos(a+j*half/4),z+rim*sin(a+j*half/4),d+.017)
                   for j in range(-4,5)]
            k.tube('Primer at cup',path,.000046,m['stain' if n else 'rail'],p,res=0)
    return head

def channel(k,p,m,s,d):
    # Roll of the inner edge. The rubber fillet runs down into the shadow gap.
    plate(k,p,'Seating strip',104.73*s,-1,-3.65,2.72,200,7,m['well'],.5)
    section=[(103.91,d-.4),(111.44,d-.4),(111.44,d+.64),
             (111.16,d+1.37),(110.71,d+1.95),(110.41,d+3.15),
             (110.21,-3.05),(109.85,-2.28),(109.23,-1.8),
             (108.63,-1.56),(107.65,-1.48),(106.14,-1.54),
             (105.25,-1.78),(104.44,-2.38),(104.03,-3.11)]
    if s<0:section=section[::-1]
    # A rolled return pressed against a narrow rubber seat. The small
    # changes in compression are concentrated near the inboard shoulder.
    centres=(72.9,15.2,-49.75) if s>0 else (43.3,-19.6,-73.9)
    def deformation(z):
        wav=.071*sin(.113*z+s)+.042*cos(.257*z+2*s)
        nick=sum(exp(-((z-v)/w)**2)*h for v,w,h in zip(centres,(.78,4.,1.67),(.157,.12,.218)))
        return wav+nick
    stock=[98.,-100.5]+[92.-j*6. for j in range(32)]
    for v in centres:
        for off in (-2.84,-1.55,-.63,0,.72,2.12):
            if min(abs(t-v-off) for t in stock)>.42:stock.append(v+off)
    levels=sorted(stock,reverse=True)
    def rim(x,z,h):
        shift=deformation(z)*max(0,min(1,(107.-x)/2.25))
        return x+shift,h-.52*shift
    vv=[pt(s*u,z,v) for z in levels for x,h in section for u,v in [rim(x,z,h)]]
    n=len(section)
    ff=[(i+j*n,(i+1)%n+j*n,(i+1)%n+(j+1)*n,i+(j+1)*n)
        for j in range(len(levels)-1) for i in range(n)]
    ff.extend((tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))))
    ch=k.mesh('Polished side channel',vv,ff,m['polish'],p,True)
    ch.data.materials.append(m['face'])
    for f in ch.data.polygons:
        i=f.index%n
        if f.index>=len(ff)-2:f.use_smooth=False
        elif min(section[i][1],section[(i+1)%n][1]) < -3.75:f.material_index=1
    # Short radial compression scars and two tuft ends trapped by the inset.
    # Use the same piecewise linear surface as the rolled metal itself.
    def contact(x,z,lift):
        for j in range(len(levels)-1):
            top,low=levels[j:j+2]
            if low<=z<=top:break
        h=-2.38+(x-104.44)*.6/.81
        u1,h1=rim(x,low,h)
        u2,h2=rim(x,top,h)
        t=(z-low)/(top-low)
        return pt(s*(u1+(u2-u1)*t),z,h1+(h2-h1)*t+lift)
    rng=Random(SEED+72*s)
    for j,mid in enumerate(centres):
        for i in range((2,3,1)[j]):
            x=104.66+i*.14
            height=rng.uniform(.69,2.21)
            z0=mid+.23*j+rng.uniform(-.41,.66)
            verts=[]
            for step in range(11):
                t=step/10
                w=(.035+.066*(1-i/3))*sin(pi*(.018+.96*t))**.46*rng.uniform(.64,1.29)
                u=x+.082*sin(t*3.5)-.11*t
                verts.extend(contact(u+s*sign*w,z0+height*t,lift) for sign,lift in
                             ((-1,.002),(0,.049),(1,.002)))
            faces=[(v,v+1,v+4,v+3) for a in range(10) for v in (3*a,3*a+1)]
            k.mesh('Channel score',verts,faces,m[('lathe','rail','edge')[i]],p,True)
        if j==0:continue
        u,h=rim(104.03,mid,-3.11)
        k.tube('Bedding fibre',[pt(s*(u+du),mid+dz,h+dh) for du,dz,dh in
               ((.11,-.47,-.17),(-.06,-.29,.05),(-.24,.11,.072),(-.26,.52,.01),
                (-.29,.96,-.13),(-.23,1.43,-.5))],.000062,m['stain'],p,res=0)
    mod=ch.modifiers.new('End radius','BEVEL')
    mod.width=.000235
    mod.segments=3
    mod.angle_limit=.83
    mod.harden_normals=True

def lifted_corner(ob,sx,sz,limit,gain):
    # Crease only the last millimetre or two of adhesive outside the ink.
    # Cut through the rolled edge and underside so the lamination has gauge.
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    for offset in (0,.49,1.06,1.6):
        bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                     dist=1.e-7,plane_co=(0,0,(limit+offset)*.001/sz),plane_no=(sx,0,sz))
    for v in bm.verts:
        lifted=max(0,(v.co.x*sx+v.co.z*sz)*1000-limit)
        v.co.y-=lifted*lifted*gain*.001
    bm.to_mesh(ob.data)
    ob.data.update()
    bm.free()

def carrier(k,p,m,d):
    """One continuous load-bearing ring and two face wings around the insert."""
    _,_,W,H=base.PANEL[4]
    border=outline(0,0,W*1000,H*1000,4.7,9)
    hole=outline(0,0,GATE_WIDTH,GATE_HEIGHT,1.35,5)
    sheet(k,p,'Socket casting',border,d-4.3,44,m['case'],1.2,[hole])
    sheet(k,p,'Compression seam',outline(0,0,W*1000-2,H*1000-2,4.4),d-3.6,1,m['well'],.16,[hole])
    bolts=[]
    for i,s in enumerate(SIDES):
        channel(k,p,m,s,d)
        for j,(x,z) in enumerate(FRAME_BOLTS):
            bolts.append((s*x,z,TURN[i*4+j],3.65))
        for x,z in SMALL_BOLTS:
            bolts.append((s*x,z,k.rng.randrange(-89,89),3.03))
    holes=[hole]+[circle(x,z,r+.82,28) for x,z,a,r in bolts]
    import region_mount_wear
    region_mount_wear.apply(m,SEED,bolts,STEP,[z for z,t in SWITCHES],PINS)
    sheet(k,p,'Panel four wings',border,d,3.75,m['wing'],.44,holes)
    for x,z,a,r in bolts:screw(k,p,m,x,z,d,a,r)
    # Individual panel no., applied slightly skew on the commander's side.
    badge=k.empty('Number plate',pt(-117.8,-60.7,d+.34),(0,-.022,0),p)
    tag=sheet(k,badge,'Badge',outline(0,0,11.25,16,1.66),0,.46,m['black'],.12)
    lifted_corner(tag,1,-1,10.48,.093)
    # Small wiped area and a nick across the foot of the white numeral.
    patch(k,badge,'Badge wear',(1.44,-.052,-3.96),(.66,0,-.19),
          (-.036,0,-.087),m['black'],886,.41)
    for i in range(3):
        patch(k,badge,'Laminate scuff',(3.75+i*.21,-.037,-5.34-i*.34),(.27+i*.11,0,-.135),
              (-.025,0,-.064),m['stain'],270+i,.33)
    ink(k,badge,'4',0,.2,.035,10.2,m['legend'],7.45)

def patch(k,p,name,at,u,v,mat,seed,rough=.23,n=24):
    """Irregular, shallow mark fitted to a surface, in mm. u,v are radii."""
    rng=Random(seed)
    cc=Vector(at)
    a=Vector(u)
    b=Vector(v)
    vv=[mm(cc)]
    for j in range(n):
        t=j*tau/n
        r=1+rng.uniform(-rough,rough)
        vv.append(mm(cc+a*cos(t)*r+b*sin(t)*r))
    return k.mesh(name,vv,[(0,j+1,(j+1)%n+1) for j in range(n)],mat,p)

def nut_wear(k,p,m,side,witness):
    """Spanner tracks left on the two outer flats of one locknut per side."""
    rng=Random(SEED+side)
    for a in (pi/3,4*pi/3):
        u=Vector((cos(a),sin(a),0))
        v=Vector((-sin(a),cos(a),0))
        for i in range(4):
            width=rng.uniform(.036,.09)
            patch(k,p,'Jaw print',u*rng.uniform(6.65,7.05)+v*rng.uniform(-1.,1.)+Vector((0,0,4.585+i*.004)),
                v*rng.uniform(.4,1.78)+u*rng.uniform(-.15,.17),-u*width,
                m['lathe' if i%2==0 else 'edge'],rng.randrange(10000),.33,16)
    # Scuffed flats themselves. Cylinder r=9.1 mm, so the face is
    # 9.1*cos(pi/6) mm from the centre.
    for theta in (pi/2,7*pi/6):
        u=Vector((cos(theta),sin(theta),0))
        v=Vector((-sin(theta),cos(theta),0))
        for i in range(3):
            patch(k,p,'Spanner scuff',u*(7.902+i*.003)+v*rng.uniform(-2.,2.)+Vector((0,0,2.56+i*.43)),
                 v*rng.uniform(.61,1.6),(0,0,.119),m['edge' if i==1 else 'lathe'],rng.randrange(10000),.4,13)
    if witness:
        # The dash of brittled inspection lacquer bridges washer and nut.
        patch(k,p,'Witness on nut',(-.42,-6.87,4.60),(.74,.12,0),(-.22,.85,0),m['seal'],193)
        patch(k,p,'Witness on flat',(-.27,-7.934,2.86),(.73,0,.07),(-.16,0,1.55),m['seal'],190)
        patch(k,p,'Witness on shim',(-.35,-8.63,1.466),(.65,.22,0),(-.1,.83,0),m['seal'],196)
        for j in (-1,1):
            k.tube('Split edge', [mm((.48*j,-7.5,4.6)),mm((.36*j,-7.9,4.44)),
                 mm((.34*j,-7.94,3.79))],.000113,m['seal'],p)

def surface_nicks(k,p,m,d):
    # A chip in the insert where it was prised up around the corner of a
    # screw clearance. Most of the bare metal has been touched in again.
    patch(k,p,'Nicked edge',(-145.5,-(d+2.431),-5.88),(3.14,0,-.76),(-.19,0,-.88),m['stain'],37,.32)
    patch(k,p,'Touch up',(-145.87,-(d+2.47),-5.74),(3.15,0,-.67),(-.28,0,-.85),m['patch'],25,.38)
    patch(k,p,'Exposed edge',(-142.76,-(d+2.51),-6.67),(.45,0,-.18),(-.028,0,-.085),m['edge'],52,.45)
    # Compressed coating at the bottom screw line. Each short trail breaks
    # into two or three small flakes of primer as it runs along the hem.
    rng=Random(SEED+2)
    for s,x0,z0,length in ((1,119.7,-110.64,5.18),(1,151.3,-109.78,1.86),
                           (-1,121.,-110.76,3.51),(-1,141.3,-108.89,2.17)):
        for j in range(6):
            x=x0+j*length/6
            z=z0+rng.uniform(-.18,.2)+.07*j
            patch(k,p,'Worn lower hem',(s*x,-d-.021-.003*j,z),
                  (rng.uniform(.29,.75),0,.09),(.17,0,-rng.uniform(.081,.23)),
                  m[('patch','stain','rail','patch','stain','patch')[j]],
                  rng.randrange(14000),.49,11)
    # One short arc rubbed in the paint by the tool as the cover was fitted.
    for j,(a,span,r) in enumerate(((-2.82,.13,4.96),(-2.63,.23,4.94),(-2.68,.08,5.14))):
        x,z=119.,7.
        curve=[pt(x+r*cos(a+i*span/8),z+r*sin(a+i*span/8),d+.031) for i in range(9)]
        k.tube('Tool rub',curve,.000061,m['patch' if j!=1 else 'rail'],p,res=0)
    # A little silver on the crown where the side rails take the edge of a glove.
    for s,z in ((-1,-56.14),(1,-34.6)):
        for j in range(3):
            x=s*(107.335+.32*j)
            patch(k,p,'Shoe burnish',(x,1.432,z+j*2.9),(.116,0,.19),
                  (.057,0,-(2.37-j*.43)),m['edge' if j==0 else 'rail'],30+j+s,.42)
    # Thin edge of grey substrate peeking through, not chipped black labels.
    patch(k,p,'Rivet scratch',(-114.75,-(d+.04),-72.97),(.16,0,-.073),
          (-.56,0,-1.18),m['rail'],788,.19)

def seal_boot(k,axis,m,angle,wing=False,variant=0):
    """Sleeve shape follows the moving toggle. The first ring stays flat
    against the nut, subsequent folds compress towards the raised side."""
    section=[(0.,5.16,0.),(.56,5.11,.24),(1.45,4.81,.36),(2.26,4.11,.46),
             (2.83,3.91,.58),(3.21,4.28,.67),(3.82,4.36,.73),(4.3,4.16,.82),
             (5.35,3.65,.94),(6.35,3.43,1.)]
    if wing:
        section=[(0.,5.19,0.),(.61,5.18,.15),(1.,5.01,.3),
          (1.22,4.77,.32),(1.36,4.65,.38),(1.49,4.72,.41),
          (1.84,4.9,.46),(2.36,4.68,.52),(2.92,3.89,.58),
          (3.21,4.17,.67),(3.76,4.21,.73),(4.28,4.03,.82),
          (5.35,3.71,.94),(6.35,3.43,1.)]
    n=40
    vv=[]
    for z,r,t in section:
        a=radians(angle)*t
        for j in range(n):
            phase=tau*j/n
            rad=r+.063*sin(4*phase+t*3.)*sin(pi*t)
            if wing:
                rad+=.098*sin(3*phase-variant+.74*t)*sin(pi*t)
            vv.append(mm((rad*cos(phase),z*sin(a)+rad*sin(phase)*cos(a),
                          4.87+z*cos(a)-rad*sin(phase)*sin(a))))
    ff=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(section)-1) for i in range(n)]
    ff.extend([tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))])
    fold=k.mesh('Compressed switch boot',vv,ff,m['boot2' if variant in (1,2) else 'boot'],axis,True)
    if wing:
        fold.data.materials.append(m['crease'])
        for f in fold.data.polygons:
            if f.index//n in (3,8):f.material_index=1

def hex_nut(k,axis,m,phi,wing):
    """Turn the front chamfer on six-sided stock. A circular tool leaves a
    crescent of bright metal at each corner and a faint annular tool mark."""
    name='Captive nut' if wing else 'Hex retainer'
    key='nut'
    if key not in k.cache:
        n=60
        # First values are axial distances from the switch plate. The second
        # controls the maximum radius machined on the flat-sided blank.
        prof=((1.25,7.70),(1.57,8.54),(1.83,9.02),(3.97,9.02),
              (4.37,8.38),(4.51,7.96),(4.55,7.75),(4.55,6.48),
              (4.52,6.41),(4.39,6.23),(4.08,6.12))
        vv=[];ff=[]
        for z,r in prof:
            for i in range(n):
                a=tau*i/n
                delta=(a%(pi/3))-pi/6
                rr=min(r,7.881/cos(delta))
                vv.append(mm((rr*cos(a),rr*sin(a),z)))
        for j in range(len(prof)-1):
            for i in range(n):
                q=j*n+i;u=j*n+(i+1)%n
                ff.append((q,u,u+n,q+n))
        ff.extend((tuple(range(n-1,-1,-1)),tuple(range(len(vv)-n,len(vv)))))
        me=k._geo(name,vv,ff,m['metal'],False)
        me.materials.append(m['edge'])
        for j in (3,4,5,7,8):
            for i in range(n):
                f=me.polygons[j*n+i]
                if j in (3,4) and abs((i+.5)%10-5)>2:
                    f.material_index=1
                f.use_smooth=True
        k.cache[key]=me
    return k._obj(name,k.cache[key],ZERO,(0,0,phi),axis)

def switch_cap(k,lever,m,variant):
    # Two mould halves meet down the length of the insulator. Flash has
    # been trimmed off the top of the bat, leaving a faint sheared ridge.
    ring=[(10.7,3.76),(10.98,4.45),(11.34,4.82),(11.95,4.9),
          (12.56,4.71),(15.,4.83),(22.95,5.18),(24.,5.075),(25,4.81),
          (26.,4.27),(26.84,3.5),(27.47,2.38),(27.84,1.27),(27.96,.41)]
    height=(.987,1.013,.998,.973)[variant]
    w=(.978,1.,1.017,.996)[variant]
    ring=[(11+(z-11)*height,r*w) for z,r in ring]
    resin=('buff','amber','cool','ivory')[variant]
    turn(k,lever,'Insulated tip',ZERO,ring,m[resin],48)
    turn(k,lever,'Mould bead',ZERO,[(12.27,4.78*w),(12.39,4.91*w),
                                   (12.58,4.9*w),(12.72,4.73*w)],m['seam'],36)
    a=(-1.19,-1.76,-.59,-2.65)[variant]
    def oncap(z,r,angle):
        return mm(((r+.005)*cos(angle),(r+.005)*sin(angle),z))
    for phase in (a,a+pi):
        fin=k.tube('Trimmed flash',[oncap(z,r,phase+.012*sin(z)) for z,r in ring[4:11]],
                   .000053,m['seam'],lever,res=0)
        for v,size in zip(fin.data.splines[0].points,(.31,1.,.82,.94,.66,.31,.08)):
            v.radius=size
    # The crimp has a visible rolled bead and a dark return on its inside.
    turn(k,lever,'Crimp ring',ZERO,[(9.35,3.59),(9.75,4.12),(10.19,4.49),
           (10.53,4.48),(10.7,4.31),(11.,4.33)],m['crimp'],40)
    turn(k,lever,'Crimp relief',ZERO,[(10.61,4.385),(10.73,4.401),(10.84,4.369)],m['lathe'],32)
    if variant!=3:
        rng=Random(2736+variant)
        for j in range(3):
            angle=a+.51+rng.uniform(-.33,.39)
            points=[oncap(z,r,angle+.021*(z-24.)) for z,r in ring[6+j%2:9+j%2]]
            k.tube('Crown swipe',points,.000062-j*.000009,m['seam'],lever,res=0)

def ringdown(t,rate,decay):
    return exp(-t*decay)*sin(t*rate) if 0<t<19 else 0.

def compliance(lever,variant):
    # Sub-degree elastic movement, short of the detent. The raised side of
    # each boot restrains the bat. A stroke near that switch transmits more.
    rest=lever.rotation_euler.x
    sign=-1 if variant<2 else 1
    gain=(.54,1.,.48,.93)[variant]
    rate=(1.64,1.81,1.96,1.73)[variant]
    impulses=[(base.FULL-.3,.66)]
    impulses.extend((g,.21) for g in base.CORRECTIONS if g>base.FULL)
    for label,g in base.PRESSES:
        bias=1+sign*base.KEY_XZ[label][0]*8.
        impulses.append((g-.43,.227*bias))
        impulses.append((g+2.44,-.085*bias))
    for start,end in ((base.FULL-2,201),(244,346)):
        for g in range(start,end):
            t=g-.088*variant
            vibration=sum(a*ringdown(t-f,rate,.35) for f,a in impulses)
            amplitude=max(0.,min(1.,(g-start)/6,(end-g-1)/11))
            vibration+=amplitude*(.029*sin(1.11*t)+.025*sin(rate*t+.32))
            lever.rotation_euler.x=rest+radians(vibration*gain)
            lever.rotation_euler.y=radians(vibration*gain*(.49 if variant%2 else -.53))
            for axis in (0,1):
                lever.keyframe_insert('rotation_euler',index=axis,frame=g)

def toggle(k,p,m,x,z,d,angle=24,wing=False):
    """Flexible splash boot, lock nut and insulated bat with broad rounded end."""
    variant=(2 if x>0 else 0)+(1 if z<0 else 0) if wing else 0
    axis=k.empty('Toggle',pt(x,z,d),NORMAL,p)
    if wing:
        # A switch can turn a fraction as the retaining nut bites the washer.
        axis.rotation_euler.y=radians((1.9,-2.35,-2.83,.63)[variant])
        angle+=(-1.8,.34,1.21,-1.35)[variant]
    turn(k,axis,'Seal',ZERO,[(-.5,9.69),(.07,10.08),(.43,10.03),(.63,9.7)],m['well'],44)
    turn(k,axis,'Washer',ZERO,[(.37,9.42),(.6,9.72),(1.12,9.74),
         (1.31,9.62),(1.399,9.48),(1.40,8.99)],m['rail'],44)
    phi=k.rng.uniform(-.46,.46)
    hex_nut(k,axis,m,phi,wing)
    if wing and ((x<0 and z<0) or (x>0 and z>0)):
        scars=k.empty('Locknut wear',ZERO,(0,0,phi),axis)
        nut_wear(k,scars,m,-1 if x<0 else 1,x<0)
    turn(k,axis,'Ring seat',ZERO,[(4.31,6.29),(4.61,6.17),(4.76,6.01),(4.82,5.84),
        (4.76,5.6),(4.45,5.37)],m['brass'])
    turn(k,axis,'Seal lip',ZERO,[(4,5.7),(4.55,5.9),(4.86,5.75),(5.12,5.3)],m['well'])
    seal_boot(k,axis,m,angle,wing,variant)
    lever=k.empty('Bat',mm((0,0,4.78)),(-radians(angle),0,0),axis)
    turn(k,lever,'Stem',ZERO,[(5.5,3),(5.8,5.6),(6.3,5.85),(7,5.47),(9.2,3.7),
          (10,3.52),(13,3.4)],m['metal'])
    if wing:
        switch_cap(k,lever,m,variant)
        compliance(lever,variant)
        return
    turn(k,lever,'Crimp ring',ZERO,[(9.35,3.59),(9.75,4.08),(10.35,4.46),(11.,4.42)],m['rail'])
    turn(k,lever,'Insulated tip',ZERO,[(10.7,3.76),(10.98,4.45),(11.34,4.82),(11.95,4.9),
         (12.56,4.71),(15.,4.83),(23,5.18),(24,5.1),(25,4.81),(26,4.22),
         (26.84,3.41),(27.5,2.24),(27.91,.91),(27.96,.3)],
         m['ivory'],48)
    # Mould joint at the base of the cap, usually seen as a short half arc.
    turn(k,lever,'Mould bead',ZERO,[(12.27,4.78),(12.37,4.91),(12.58,4.91),
                                  (12.7,4.74)],m['ivory'],36)

def cheek(k,p,m,s,x,z,d):
    """Stamped guard. The flange is radiused across the thickness and up
    over each shoulder, with a slightly broader foot at the plate."""
    # The ears are bent up from the sheet. Eight independent pressings
    # have slightly different springback, particularly the outboard lip.
    part=(4 if s>0 else 0)+(2 if z<0 else 0)+(1 if x>140 else 0)
    lean=radians((-.66,.92,1.5,-3.16,-.41,.87,-1.3,1.31)[part])
    h=10.35+(.29 if x<140 else 0)+(.13,-.17,.04,-.21,.24,.02,-.15,.11)[part]
    worn={0:(10.1,2.08),3:(-4.6,2.64),6:(6.1,2.18)}.get(part)
    # (axial coordinate, projection); the shoulders are tangent arcs joined
    # to a short diagonal rather than a faceted hexagonal return.
    rail=[(-20.52,.2),(-20.52,2.3)]
    for i in range(1,6):
        a=pi*.25*i/5
        rail.append((-17.12-3.4*cos(a),2.3+3.4*sin(a)))
    for i in range(10):
        a=pi*.25*(1+i/9)
        rail.append((-10.75-5.33*cos(a),h-5.33+5.33*sin(a)))
    rail.extend([(-7.,h+.06),(1,h+.11)])
    rail=rail[:-1]+[(0,h+.085)]+[(-a,b) for a,b in rail[-2::-1]]
    if worn:
        # Put several short sections at the loss of anodising. Interpolate
        # the shoulder slope so that the scratch conforms to it.
        mid,length=worn
        for j in range(11):
            a=mid+(j/5-1)*length
            i=next(i for i,r in enumerate(rail) if r[0]>=a)
            u,v=rail[i-1]
            w,y=rail[i]
            if a-u>.08 and w-a>.08:
                rail.insert(i,(a,v+(a-u)/(w-u)*(y-v)))
    tube=[]
    for j,(a,b) in enumerate(rail):
        lo=Vector(rail[max(0,j-1)])
        hi=Vector(rail[min(len(rail)-1,j+1)])
        tangent=(hi-lo).normalized()
        tube.append((a,b,-tangent.y,tangent.x))
    # 1.85 mm at the nose. The shoulders are rolled to a 0.59 mm radius.
    sections=[(-.955,-.63),(-.918,-.397),(-.79,-.19),(-.578,-.042),
              (-.33,0),(.33,0),(.578,-.042),(.79,-.19),(.918,-.397),(.955,-.63)]
    def surface(dx,v,a,b,u,w):
        out=b+v*w
        offset=max(0.,out-3.)*lean
        offset+=.06*sin(.177*a+part)*out/h
        if worn:
            k=max(0.,1-((a-mid)/length)**2)
            out-=k*k*max(0,1.01-abs(dx)**2)*(.128+.037*cos(7*a+dx*4))
        return pt(s*x+dx+offset,z+a+v*u,d+out)
    vv=[surface(dx,v,*sample) for dx,v in sections for sample in tube]
    n=len(rail);q=len(sections)
    ff=[]
    for j in range(q-1):
        for i in range(n-1):
            a=j*n+i
            ff.append((a,a+n,a+n+1,a+1))
    top=len(ff)
    # Join the two foot ends and cap both cheeks. The flat faces stay flat.
    ff.append(tuple([j*n for j in range(q)]+[j*n+n-1 for j in reversed(range(q))])[::-1])
    ff.extend((tuple(range(n)),tuple(reversed(range((q-1)*n,q*n)))))
    o=k.mesh('Guard return',vv,ff,m['guard'],p,True)
    o.data.materials.append(m['rail'])
    o.data.materials.append(m['edge'])
    for i,f in enumerate(o.data.polygons):
        if i>=top:
            f.use_smooth=False
            continue
        across,j=divmod(i,n-1)
        if across==4:f.material_index=1
        if worn:
            a=(rail[j][0]+rail[j+1][0])*.5
            under=1.-((a-mid)/length)**2
            if under>.06 and abs(across-4.46+.26*cos(5*a))<under*(2.6+.56*sin(4*a)):
                f.material_index=2
    # Short shoe with swaged, centre-punched ends. The darker punched
    # centre is part of the head and remains occluded at a grazing angle.
    shoe=outline(s*x,z,3.42,45.78,1.45,4)
    sheet(k,p,'Bent foot',shoe,d+3.16,3.18,m['guard'],.29)
    for end in SIDES:
        u=x*s+.073*sin(part*2+end)
        v=z+end*21.45
        stake=turn(k,p,'Staked end',pt(u,v,d+3.137),
                 [(-.14,.997),(.09,.959),(.249,.787),(.315,.55),
                  (.296,.411),(.095,.22)],m['punch'],16,NORMAL)
        if len(stake.data.materials)==1:
            stake.data.materials.append(m['lathe'])
            stake.data.materials.append(m['rail'])
            for f in stake.data.polygons:
                if f.index in range(32,48): f.material_index=2
                if 64<=f.index<80 or f.index==81:f.material_index=1

def hardover(k,p,m,s,d):
    x=TOGGLE_AXIS*s
    front=d+2.4
    border=STEP
    if s<0:border=[(-u,v) for u,v in reversed(border)]
    pins=PINS
    cuts=[circle(x,z,3.27,28) for z in pins]
    sheet(k,p,'Switch mounting plate',border,front,2.54,m['insert'],.39,cuts)
    screen=k.empty('Switch legends',pt(.084*s, .18 if s<0 else -.1,0),
                   (0,.0013*s,0),p)
    for z,legend in SWITCHES:
        toggle(k,p,m,x,z,front,angle=(24.55 if z>0 else 28.)+k.rng.uniform(-1,1),wing=True)
        if z<0:
            ink(k,screen,'TTCA/',x,z+27.35,front+.045,3.1,m['letters'],13.2)
            ink(k,screen,'TRANSL',x,z+22.9,front+.045,3.1,m['letters'],16.1)
        else:ink(k,screen,legend,x,z+22.9,front+.045,3.2,m['letters'],21.5)
        ink(k,screen,'ENABLE',x,z+16.84,front+.045,2.65,m['letters'],14.1)
        ink(k,screen,'DISABLE',x,z-14.65,front+.045,2.65,m['letters'],15.9)
        for u in (126.05,162.7):cheek(k,p,m,s,u,z,d+.04)
    b=k.empty('Hard over label',pt(x-.52+.36*s,78.-.22*s,front+.21),(0,.008+.021*s,0),p)
    decal=sheet(k,b,'Laminate',[(-9,-6), (6.8,-6),(9,-3.75),(9,5.3),(8.3,6),(-8.25,6),
          (-9,5.3)],0,.29,m['black'],.08)
    if s<0:
        lifted_corner(decal,-1,-1,13.23,.089)
        for i in range(2):
            patch(k,b,'Scuffed lettering',(-5.37+i*.27,-.051,2.01+i*.21),
                  (.48,0,.21),(-.03,0,-.137),m['black'],35+i,.42,14)
        patch(k,b,'Lifted lacquer',(-7.23,-.067,-5.74),(.74,0,-.019),
              (-.021,0,-.105),m['stain'],50,.48,17)
    else:lifted_corner(decal,1,1,13.02,.095)
    for z,t in [(2.38,'HARD'),(-2.38,'OVER')]:ink(k,b,t,0,z,.032,3.19,m['legend'],12.81)
    for z in pins:screw(k,p,m,x,z,front,k.rng.uniform(-110,110),2.45)

def pipe_path(points,n):
    """Small radius changes between the wrappings on a flexible line."""
    vv=[Vector(v) for v in points]
    spline=[vv[0]]+vv+[vv[-1]]
    result=[]
    for i in range(len(vv)-1):
        a,b,c,d=spline[i:i+4]
        for j in range(n):
            t=j/n
            q=.5*(2*b+t*(-a+c)+t*t*(2*a-5*b+4*c-d)+t**3*(-a+3*b-3*c+d))
            result.append(tuple(q))
    return result+[points[-1]]

def cable_cover(k,p,m,cable):
    """Round loom, with a braided sleeve running through the two insulated
    clips. The UV runs in metres along the cable, including each bend."""
    path=[Vector(q) for q in pipe_path(cable,8)]
    n=SLEEVE_SEGMENTS
    v=[];f=[];dist=[0.]
    across=Vector((0,1,0))
    for j,centre in enumerate(path):
        if j:dist.append(dist[-1]+(centre-path[j-1]).length)
        tangent=(path[min(len(path)-1,j+1)]-path[max(j-1,0)]).normalized()
        across=(across-tangent*across.dot(tangent)).normalized()
        up=tangent.cross(across)
        for i in range(n):
            a=tau*i/n
            r=.00951+.000086*sin(4*a+dist[j]*155.)+.000135*sin(3*a-dist[j]*83.)
            v.append(centre+r*(cos(a)*across+sin(a)*up))
            if j:
                u=(j-1)*n+i
                w=(j-1)*n+(i+1)%n
                f.append((u,w,w+n,u+n))
    f.extend((tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))))
    ob=k.mesh('Return loom',v,f,m['braid'],p,True)
    uv=ob.data.uv_layers.new(name='MOUNT_LM.Loom weave')
    for poly in ob.data.polygons:
        if poly.index>=len(f)-2:
            poly.use_smooth=False
            continue
        j,i=divmod(poly.index,n)
        for idx,(a,b) in zip(poly.loop_indices,((i,j),(i+1,j),(i+1,j+1),(i,j+1))):
            uv.data[idx].uv=(a/n,dist[b])
    # Two sets of crossed strands, a 1.9 mm pitch and slight irregularity
    # in the lay. The finer existing tooth remains on the cotton itself.
    nt=m['braid'].node_tree
    nodes=nt.nodes;link=nt.links.new
    old=next(n for n in nodes if n.type=='BUMP')
    noise=next(n for n in nodes if n.type=='TEX_NOISE')
    coord=next(n for n in nodes if n.type=='TEX_COORD')
    sep=nodes.new('ShaderNodeSeparateXYZ')
    sep.location=(-1090,-306)
    link(coord.outputs['UV'],sep.inputs[0])
    def mathop(kind,x,y,a,b=0.):
        o=nodes.new('ShaderNodeMath')
        o.operation=kind
        o.location=(x,y)
        link(a,o.inputs[0])
        if isinstance(b,float):o.inputs[1].default_value=b
        else:link(b,o.inputs[1])
        return o.outputs[0]
    u=mathop('MULTIPLY',-925,-365,sep.outputs[0],tau*16.)
    w=mathop('MULTIPLY',-925,-568,sep.outputs[1],tau/.0038)
    u=mathop('ADD',-745,-365,u,noise.outputs[0])
    u=mathop('COSINE',-568,-365,u)
    w=mathop('COSINE',-568,-568,w)
    profile=mathop('MULTIPLY',-362,-458,u,w)
    bump=nodes.new('ShaderNodeBump')
    bump.location=(-177,-349)
    bump.inputs['Distance'].default_value=.000105
    bump.inputs['Strength'].default_value=.61
    link(profile,bump.inputs['Height']);link(old.outputs[0],bump.inputs['Normal'])
    link(bump.outputs[0],nodes['Principled BSDF'].inputs['Normal'])
    # Worn buff-coloured wrapping at the return, coaxial to the actual bend.
    middle=.5*(path[39]+path[44])
    sleeve=(path[39]-path[44]).to_track_quat('Z','Y')
    turn(k,p,'Fabric binding',middle,[(-11.,10.45),(-10.36,10.61),
         (-5.,10.53),(-4.22,11.08),(.4,10.73),(3.,10.31),(3.8,10.86),
         (9.8,10.73),(10.2,10.49)],m['stain'],32,sleeve)

def wire_clip(k,p,m,s):
    """A paired loop returns into the left cheek in the reference. Narrow
    retaining straps keep the jacket off the aluminium edge."""
    x=-194.
    z=11.75+s*24.3
    wrap=k.empty('Wire clip',pt(x,z,-33.),(0,.06*s,0),p)
    turn(k,wrap,'Cushion',ZERO,[(-5.9,9.7),(-5.,10.45),(5.1,10.45),(6.,9.73)],
         m['rubber'],28)
    turn(k,wrap,'Retaining band',ZERO,[(-3.1,10.76),(3.1,10.76)],m['rail'],28)
    plate(k,wrap,'Ear',14,0,10.8,22,6.28,.94,m['rail'],.35)
    plate(k,wrap,'Wire stay',18.,0,9.87,24,11,16.8,m['case'],1.29)
    turn(k,wrap,'Stay washer',pt(19.,.08,10.8),[(-.2,2.69),(.08,2.78),
         (.39,2.722),(.46,2.47),(.37,2.22),(.08,2.04)],m['punch'],24,NORMAL)
    slotted_head(k,wrap,m,19.,.08,11.42,-53 if s==1 else 18,2.10,
                 'pin' if s==1 else 'dulled')

def supports(k,p,m):
    """Darker brace returns in the gaps towards the controllers.
    Keep the open volume forward of the right cheek for the approaching hand.
    """
    for s in SIDES:
        # Web inboard of each controller pedestal.
        poly=[(155,-102),(202,-104),(281,-94),(294,-75),(291,53),(278,103),(154,103)]
        hole=[(205,61),(204,-29),(210,-51),(260,-59),(267,-51),(267,54),
              (255,78),(224,78)]
        if s==-1:
            poly=[(-x,z) for x,z in poly[::-1]]
            hole=[(-x,z) for x,z in hole[::-1]]
        sheet(k,p,'Instrument support',poly,-68.,6.2,m['case'],1.65,[hole])
        plate(k,p,'Return flange',s*174.,1.,-47.7,18,194,23,m['case'],1.44)
        plate(k,p,'Pod link',s*237.,-80.,-44.1,149,21,37,m['case'],2.6)
        for j in range(5):
            disk(k,p,'Crimp head',s*(181.5+16*j+.48*sin(j*5)),-81.1+.18*cos(j*4+s),
                 -43.5+.09*sin(j+1),2.05+.064*cos(j),1.27,m['dulled' if j==2 else 'metal'],16,.39)
        for j in range(3):
            u=s*(186.5+37*j)
            disk(k,p,'Fastener seat',u,90.5,-67.63,4.83,1.29,m['well'],20,.14)
            disk(k,p,'Angle bolt',u,90.5,-65.3,3.68,2.84,m['rail'],6,.36)
    # Right side, satin anodised pivot column, two-piece strap.
    column=k.empty('Starboard stay',pt(192.,-4.5,-40.3),(-.064,.043,.07),p)
    turn(k,column,'Anodised tube',ZERO,[(-69,10.2),(-64,10.9),(88.,10.9),
         (90.,10.3),(92,9.75)],m['case'],40)
    for z in (-49.,72.):
        plate(k,column,'Channel bridge',-10.,z,-4.6,24,36,17.5,m['case'],2.1)
        turn(k,column,'Band at stay',mm((0,0,z)),[(-13,10.38),(-12,11.7),
            (-10.45,11.9),(10.4,11.92),(11.11,11.68),(12.7,10.96)],m['rail'],32)
        for end in SIDES:
            turn(k,column,'Stay liner',mm((0,0,z+end*11.41)),
                 [(-1.26,10.85),(-.68,11.39),(.69,11.44),(1.28,10.86)],
                 m['rubber'],32)
        # Short rolled lip on the split collar, fibre packing extruded from
        # underneath. There is only a subdued return from the seam.
        inner=1 if z<0 else -1
        turn(k,column,'Collar roll',mm((0,0,z+inner*10.08)),
             [(-.52,11.69),(-.35,12.06),(.18,12.11),(.46,11.83)],
             m['punch'],32)
        turn(k,column,'Fibre packing',mm((0,0,z+inner*12.43)),
             [(-1.03,10.78),(-.41,11.11),(.54,11.21),(1.01,10.79)],
             m['rubber'],32)
        plate(k,column,'Riveted strap',-12.1,z,11.,25.,21.,4.55,m['case'],1.7)
        plate(k,column,'Lug',-19.35,z,.27,13,21.,16.3,m['case'],1.7)
        for h in (z-5.14,z+5.14):
            disk(k,column,'Strap rivet',-15.1,h,12.42,2.31,1.68,m['metal'],20,.52)
        plate(k,column,'Saddle',0.,z,-5.5,19,21,28.,m['case'],1.9)
    # Where the upper saddle was slid into place, two strokes escape
    # the band. The graphite trace follows the cylindrical wall.
    for j,(start,length) in enumerate(((59.,17.2),(55.,8.3),(54.,4.8),(-36.,10.45))):
        verts=[]
        for i in range(15):
            t=i/14
            z=start+(-1 if j<3 else 1)*t*length
            mid=-1.463-.044*j+.043*cos(.21*z)
            w=(.023 if j==0 else .012)*sin(.03+3.08*t)**.54
            for a in (mid-w,mid+w):
                verts.append(mm((10.927*cos(a),10.927*sin(a),z)))
        k.mesh('Collar mark',verts,[(i,i+1,i+3,i+2) for i in range(0,28,2)],
               m['lathe' if j%2 else 'rail'],column)
    # Left side, a covered loom with worn heat-shrink at the bend.
    cable=[pt(-161.,68.,-40),pt(-182.,64.,-33),pt(-193.,49.,-32),
           pt(-194.,33.,-33),pt(-194.,-11,-33),pt(-200.,-31.,-33.4),
           pt(-220.,-59.,-47.),pt(-240.,-84.,-68.)]
    cable_cover(k,p,m,cable)
    for s in SIDES:wire_clip(k,p,m,s)

def knuckle(k,p,flap,m,s):
    """Face bracket fixed to the lower frame, double clevis on the leaf."""
    x=92.*s
    sleeve=(0,pi*s/2,0)
    # Stem stock is machined on two sides before pressing in the axle.
    plate(k,p,'Hinge foot',x,-107.2,-4.2,16.,8.15,5.1,m['face'],.87)
    plate(k,p,'Hinge ear',x,-112.,2.6,4.15,18.7,10.7,m['rail'],1.24)
    turn(k,p,'Knuckle',pt(x,*HINGE[1:]),[(-11.,2.68),(-10.4,3.01),
         (-2.5,3.07),(-2.2,3.72),(2.3,3.72),(2.5,3.18),(10.,3.2),
         (10.7,2.76)],m['brass'],32,sleeve)
    turn(k,p,'Pin end',pt(x,*HINGE[1:]),[(-12,2.14),(-11.45,2.87),
         (-10.1,2.92),(10.26,2.73),(10.81,3.48),(11.92,3.4),
         (12.5,2.35)],m['metal'],30,sleeve)
    # Washer behind the upset end and the narrow oil-darkened separations
    # between bushings. The pin is captured at both ends of the joint.
    turn(k,p,'Pin washer',pt(x,*HINGE[1:]),[(-10.63,2.97),(-10.47,3.48),
         (-10.05,3.48),(-9.91,3.12)],m['dulled'],24,sleeve)
    turn(k,p,'Lip of pin',pt(x,*HINGE[1:]),[(-11.82,2.4),(-11.65,2.77),
         (-11.39,2.93),(-11.25,2.87)],m['rail'],24,sleeve)
    for i in SIDES:
        turn(k,p,'Greased seat',pt(x+i*2.373,*HINGE[1:]),
             [(-.17,3.51),(-.12,3.892),(.105,3.914),(.175,3.597)],m['lathe'],24,sleeve)
        u=x+5.*i
        # One side carries the spring and a wider knuckle.
        turn(k,flap,'Leaf bush',pt(u,0,0),[(-2.65,3.74),(-2.27,4.1),(2.21,4.1),
             (2.52,3.64)],m['rail'],28,(0,pi/2,0))
        turn(k,flap,'Bushing lip',pt(u+1.64*i,0,0),[(-.16,4.05),(-.08,4.199),
             (.15,4.181),(.217,4.06)],m['crimp'],24,(0,pi/2,0))
        plate(k,flap,'Fork arm',u,-8.,1.57,3.7,17.3,5.27,m['face'],.67)
        disk(k,flap,'Peened end',u,-12.,2.07,1.35,.82,m['brass'],18,.27)
    turn(k,p,'Spring retainer',pt(x+8.28*s,*HINGE[1:]),[(-.72,3.49),(-.48,3.76),
        (.5,3.76),(.82,3.48)],m['rubber'],28,sleeve)
    disk(k,p,'Hinge stake',x,-107.2,2.89,1.24,1.26,m['metal'],20,.21)
    disk(k,p,'Hinge punch',x+.11*s,-107.13,2.909,.48,.07,m['lathe'],14,.021)

def quadrant(k,p,m):
    """The toothed sector is fixed. The hinged leaf has a spring nose."""
    radial=[(15.15,.4)]
    for i in range(N_TEETH):
        for f,r in ((0,15.15),(.25,16.65),(.66,16.65),(.91,15.15)):
            radial.append((r,.43+1.75*(i+f)/N_TEETH))
    radial.extend(((15.15,2.2),(3.7,2.24),(3.7,.43)))
    border=[(r*cos(a),r*sin(a)) for r,a in radial]
    # Local X of the sector maps to -Z and Z maps to +Y. Tooth tips stay
    # behind the card and below the keyboard.
    a=k.empty('Sector pivot',pt(101.2,*HINGE[1:]),parent=p)
    a.rotation_mode='QUATERNION'
    a.rotation_quaternion=Matrix(((0.,1.,0.),(0.,0.,1.),(1.,0.,0.))).to_quaternion()
    # Place the arc aft and down from the axle.
    sheet(k,a,'Toothed quadrant',[(-u,v) for u,v in border[::-1]],1.15,2.3,m['brass'],.11)
    disk(k,a,'Pivot flange',0,0,1.27,5.74,2.94,m['metal'],30,.24)
    plate(k,p,'Sector block',102.,-107.,-6.,6.,7.1,9,m['rail'],.78)

def card_plate(k,flap,m):
    # Tabs continuing the aluminium substrate around the edges of the black
    # lacquered chart. Orange is the sealing varnish on each recessed stud.
    border=[(-94,-145),(94,-145),(100,-139)]
    for v in (-115,-78,-41):
        border.extend((100+4.2*cos(a),v+5.7*sin(a)) for a in [-pi/2+j*pi/10 for j in range(11)])
    border.extend([(100,-12),(96,-8)])
    for u in (65,22,-21,-65):
        border.extend((u+5.6*cos(a),-8+3.7*sin(a)) for a in [j*pi/10 for j in range(11)])
    border.extend([(-96,-8),(-100,-12)])
    for v in (-41,-78,-115):
        border.extend((-100-4.2*cos(a),v-5.7*sin(a)) for a in [-pi/2+j*pi/10 for j in range(11)])
    border.append((-100,-139))
    sheet(k,flap,'Card carrier',border,-.6,2.91,m['rail'],.44)
    rng=Random(SEED+65)
    for x,z in ([(x,-8) for x in (65,22,-21,-65)]+[(s*100,z) for s in SIDES for z in (-41,-78,-115)]):
        disk(k,flap,'Stud',x,z,-.22,2.46,.81,m['brass'],16,.19)
        cx=x+rng.uniform(-.31,.33)
        cz=z+rng.uniform(-.22,.21)
        radius=rng.uniform(1.59,1.97)
        if z==-8:
            # A drop of sealant wets the old plating, a thin dark meniscus
            # at the rim and a small uneven dome in the centre.
            profile=[(-.24,1.),(-.137,1.01),(-.054,.873),(.031,.59),(.057,.223)]
            n=21
            widths=[radius*rng.uniform(.89,1.058) for _ in range(n)]
            vv=[pt(cx+w*r*cos(j*tau/n),cz+.92*w*r*sin(j*tau/n),dep)
                  for dep,r in profile for j,w in enumerate(widths)]
            ff=[(i+n*t,(i+1)%n+n*t,(i+1)%n+n*(t+1),i+n*(t+1))
                  for t in range(len(profile)-1) for i in range(n)]
            ff.append(tuple(range(len(vv)-n,len(vv))))
            k.mesh('Sealing wax',vv,ff,m['varnish'],flap,True)
        else:disk(k,flap,'Sealing wax',cx,cz,-.03,radius,.38,m['seal'],16,.13)
    plate(k,flap,'Rolled hem',0,-144.8,-.1,181,2.7,4.2,m['rail'],1.16)
    plate(k,flap,'Release latch',92,-143,1.8,10,12,5.68,m['case'],1.15)
    plate(k,flap,'Release tip',93.4,-148.,2.1,12,9,4.91,m['cover'],1.6,(0,-.071,0))
    border=[(-95,-134),(-85,-142),(85,-142),(86,-134),(96,-132),
            (96,-18),(82,-17),(81,-10),(-81,-10),(-82,-17),(-96,-18)]
    top=sheet(k,flap,'Folding black reference',border,.11,.79,m['black'],.21)
    # Small pressure fold beside the right fork. The backing is visible
    # only in two short breaks, under the peeled perimeter of the black film.
    lifted_corner(top,.26,1,8.58,.149)
    path=[pt(x,8.62-.26*x,.111) for x in (72.2,74.1,77.3,79.2,81.26)]
    k.tube('Thumb crease',path,.000078,m['stain'],flap,res=1)
    for c,w in ((74.6,1.12),(77.4,.42),(79.1,.31)):
        path=[]
        for j in range(9):
            u=c+w*(j/4-1)
            depth=.029+.149*max(0,.26*u-18.707)**2
            path.append(pt(u,-10.069-.016*sin(j*3.),depth))
        k.tube('Ply exposed at edge',path,.000095,m['stain'],flap,res=0)
    # Lifted corner on the far left of the laminated card.
    tab=k.mesh('Creased laminate',[pt(*v) for v in ((-95,-133.8,.14),(-94.9,-140.3,1.25),
             (-93.7,-141.6,1.48),(-85.,-142.,.14),(-90,-138,.56))],
             [(0,1,4),(1,2,4),(2,3,4),(3,0,4)],m['black'],flap,True)
    gauge=tab.modifiers.new('Stock thickness','SOLIDIFY')
    gauge.thickness=.00052
    k.tube('Crease',[pt(-95,-133.8,.18),pt(-90.3,-137.7,.34),pt(-85,-142,.17)],.00012,m['stain'],flap)

# A compact device reference. Only use field names and known units here.
# No fault history or alarm entries. This is not a transcription of LM-6.
CARD_COLUMNS = (
    ('VERBS', (
        ('DISPLAY', 'FIRST COMPONENT\nSECOND COMPONENT\nTHIRD COMPONENT\nDECIMAL DATA\nOCTAL DATA\nDOUBLE PRECISION'),
        ('MONITOR','ONE REGISTER\nTWO REGISTERS\nTHREE REGISTERS\nVALUE AND SIGN\nTIME TO GO'),
        ('LOAD','COMPONENT  ONE\nCOMPONENT  TWO\nCOMPONENT  THREE\nREGISTER GROUP\nADDRESS\nSIGNED VALUE'),
        ('KEYBOARD','CLEAR ENTRY\nKEY RELEASE\nENTER\nPROCEED\nRESET'))),
    ('OPTIONS', (
        ('REFERENCE','INERTIAL\nLOCAL VERTICAL\nATTITUDE\nALIGNMENT\nGIMBAL ANGLES\nBODY AXES'),
        ('CONTROL','ROLL\nPITCH\nYAW\nATT HOLD\nRATE COMMAND\nDEADBAND'),
        ('UNITS','HOURS     MINUTES     SECONDS\nDEGREES\nFEET\nFEET PER SECOND\nNAUTICAL MILES'),
        ('DATA','OCTAL\nDECIMAL\nSIGN\nSCALE FACTOR\nRANGE CHECK'))),
    ('NOUNS', (
        ('RADAR', 'SLANT RANGE\nTIME TO GO\nHEIGHT DIFFERENCE\nALTITUDE\nRANGE RATE'),
        ('BRAKING','VELOCITY\nVERTICAL RATE\nHEIGHT\nTIME TO GO\nSIGHT ANGLE'),
        ('APPROACH','TIME TO REDESIGNATE\nLANDING POINT ANGLE\nVERTICAL RATE\nHEIGHT'),
        ('LANDING','HORIZONTAL VELOCITY\nVERTICAL VELOCITY\nALTITUDE\nFORWARD\nLATERAL'))),
    ('MODES', (
        ('DESCENT','BRAKING PHASE\nAPPROACH PHASE\nRATE OF DESCENT\nATTITUDE HOLD\nAUTOMATIC\nMANUAL'),
        ('GUIDANCE','TRACK\nACQUIRE\nNAVIGATION\nCONTROL\nREFERENCE AXES'),
        ('PROPULSION','ENGINE ARM\nTHRUST CONTROL\nFUEL QUANTITY\nOXIDIZER QUANTITY\nPRESSURE'),
        ('ATTITUDE','PITCH RATE\nROLL RATE\nYAW RATE\nERROR\nTRANSLATION'))),
)

def rules(k,p,name,bars,mat,d=.17):
    """Batch ink lines on a single moving sheet. Keep real ink thickness."""
    vv=[];ff=[]
    for x,z,w,h in bars:
        j=len(vv)
        vv.extend(pt(x+sx*w*.5,z+sz*h*.5,q) for q in (d,d-.068)
                  for sx,sz in ((-1,-1),(1,-1),(1,1),(-1,1)))
        ff.extend(((j,j+1,j+2,j+3),(j+7,j+6,j+5,j+4)))
        ff.extend((j+i,j+i+4,j+(i+1)%4+4,j+(i+1)%4) for i in range(4))
    k.mesh(name,vv,ff,mat,p)

def chart(k,flap,m):
    """Thin ruling and finely printed blocks on the satin black card."""
    leaders=[]
    for u in (-46.,0.,46.):
        plate(k,flap,'Column rule',u,-75.6,.168,.34,126,.088,m['white'],.017)
    for i,(heading,blocks) in enumerate(CARD_COLUMNS):
        x=-69.+46*i
        ink(k,flap,heading,x,-15.6,.163,1.89,m['white'])
        z=-21.6
        for j,(title,body) in enumerate(blocks):
            # Chart stops short of the latch at the last row.
            plate(k,flap,'Header rule',x,z+2.1,.184,43,.21,.08,m['white'],.024)
            o=ink(k,flap,title,x-19.2,z-1.,.163,1.52,m['white'])
            o.data.align_x='LEFT'
            o.data.resolution_u=2
            o=ink(k,flap,body,x-14.8,z-3.7,.156,1.39,m['chart'])
            o.data.align_x='LEFT'
            o.data.align_y='TOP'
            o.data.space_line=1.42
            o.data.resolution_u=2
            # Short leaders at left, one for each row.
            for line in range(len(body.splitlines())):
                leaders.append((x-17.9,z-4.88-line*2.78,2.6,.19))
            z-=9.5+3.44*len(body.splitlines())
    rules(k,flap,'Chart leaders',leaders,m['white'])
    for x in (-67,-21,25,71):
        plate(k,flap,'Data rule',x-2.,-137.8,.16,39,.17,.062,m['stain'],0)

def fold(k,p,m):
    flap=k.empty('Reference hinge',pt(*HINGE),parent=p)
    for s in SIDES:knuckle(k,p,flap,m,s)
    quadrant(k,p,m)
    card_plate(k,flap,m)
    chart(k,flap,m)
    for g in range(base.FULL-2,base.FULL+26):
        t=max(0,g-base.FULL+.35)
        vibration=1.18*exp(-.215*t)*sin(1.64*t)
        vibration+=sum(.20*exp(-.37*(g-h))*sin(2.*(g-h)) for h in base.CORRECTIONS if base.FULL<h<=g)
        flap.rotation_euler.x=HINGE_PITCH+radians(vibration if t<25. else 0.)
        flap.keyframe_insert('rotation_euler',index=0,frame=g)
    # The near edge is in view as the last finger clears the keys. The two
    # leaves pivot with the card. They share the fixed clevis pin axis.
    for g in range(246,345):
        vibration=sum(.23*ringdown(g-h+.25,1.64,.27) for _,h in base.PRESSES)
        flap.rotation_euler.x=HINGE_PITCH+radians(vibration)
        flap.keyframe_insert('rotation_euler',index=0,frame=g)

def dogears(k,p,m):
    # The changed z is local to the dent so the print stays on its plane.
    for s in SIDES:
        vv=[pt(s*x,s*z,h) for x,z,h in
            ((76,55.,0),(75.7,58.2,.34),(75.3,59.2,.46),
             (72.7,60.3,.76),(69.15,61,0),(73,58,.21))]
        ear=k.mesh('Page corner dent',vv,[(i,i+1,5) for i in range(4)]+[(4,0,5)],m['book'],p,True)
        g=ear.modifiers.new('Ply','SOLIDIFY')
        g.thickness=.00029

def checklist(k,root,m):
    """Ring-bound notes on the small foldout off the ACA stand."""
    pad=k.empty('Ring binder',(.303,-1.557,4.442),(.057,-.034,.043),root)
    pages=k.empty('Spine',ZERO,(-pi/2,0,0),pad)
    # Long slot through the desk at each loop. The return passes behind
    # the lip and into the crossmember below without snagging the paper.
    sockets=[outline(x,-52.94-.0009*x,3.93,5.04,1.71,4) for x in RING_X]
    sheet(k,pages,'Writing shelf',outline(0,0,165.,128.,3.7),2.5,5.,m['case'],.84,sockets)
    k.box('Support channel',mm((0,-64,-9.5)),(.166,.020,.0146),m['rail'],pad,bevel=.0024)
    for s in SIDES:
        k.box('Shelf hinge',mm((70.5*s,-72,-10)),(.020,.019,.020),m['case'],pad,bevel=.0027)
        k.cyl('Hinge end',mm((81*s,-71,-10)),.006,.008,m['metal'],pad,(0,pi/2,0),n=24,bevel=.00066)
        k.cyl('Hinge drive',mm((85*s,-71,-10)),.0024,.00038,m['well'],pad,(0,pi/2,.0),n=6,bevel=.00011)
    holes=[circle(x,-52.02,2.16,16) for x in RING_X]
    for i in range(N_PAGES):
        leaf=k.empty('Page',pt(k.rng.uniform(-.53,.5),k.rng.uniform(-.45,.46),2.80+.30*i),
                     (0,k.rng.uniform(-.008,.008),0),pages)
        shape=[(-76,-58),(-72,-61),(74,-61),(76,-59),(76,58),(73,61),(-75,61),(-76,59)]
        if i==N_PAGES-1:
            shape=[(-76,-55.38),(-69.59,-61),(73,-61),(76,-59),(76,55.38),(69.59,61),(-73,61),(-76,59)]
            dogears(k,leaf,m)
        sheet(k,leaf,'Leaf',shape,0,.302,m['book'],.059,holes)
        if i in (1,5,8):
            plate(k,leaf,'Index tab',76,23-i*8.1,.15,10,17,.43,m['cover'],.17)
    top=k.empty('Notes',ZERO,(0,pi,0),leaf)
    ink(k,top,'POWERED DESCENT',0,45.,.062,3.18,m['stain'])
    rows=('GUIDANCE','ATTITUDE','THRUST','RADAR','RANGE','ALTITUDE','RATE','FUEL')
    for j,label in enumerate(rows):
        v=31-j*11.2
        ink(k,top,label,-47,v,.055,2.54,m['stain'])
        plate(k,top,'Checklist rule',0,v+5.6,.06,132,.18,.09,m['stain'],0)
    for x in (-27,15,37):plate(k,top,'Grid line',x,-7,.06,.22,87,.1,m['stain'],0)
    scores=[]
    for x in (-23,17,40):
        for z in (30,18.8,7.6,-3.6,-14.8,-26,-37.2,-48.4):
            for j in range(4 if x==-23 else 2):
                scores.append((x+j*8+3.,z,6.6,.13))
    rules(k,top,'Checklist grid',scores,m['stain'],.056)
    for x in RING_X:
        k.tube('Wire ring', [mm((x,-60+8.3*cos(tau*j/36),2.9+8.3*sin(tau*j/36))) for j in range(36)],
               .00076,m['metal'],pad,True,2)
        # Butt joint where the two spring halves meet.
        turn(k,pad,'Loop closure',mm((x,-60.,11.2)),[(-1.43,.76),(-1.16,.98),
             (-.12,.96),(0.,.79),(.13,.99),(.76,.97),(.94,.78)],m['rail'],12,(pi/2,0,0))

def saddle(k,p,m,s):
    """Brace the attitude controller to the rail under the middle console.
    The studded vertical web is behind the working space of the hand."""
    p=k.empty('Rear saddle',ZERO,(0,0,pi),p)
    border=[(-58,-47),(59,-47),(59,24),(51,41),(-47,41),(-58,22)]
    sheet(k,p,'Controller web',border,-106,13,m['case'],1.8)
    plate(k,p,'Controller base shoe',0,-61,-75,126,86,32,m['case'],6.3)
    plate(k,p,'Gasket at shoe',0,-61,-74.8,128,93,6,m['rubber'],2.38)
    plate(k,p,'Rear flange',0,-8,-116,117,78,16,m['case'],4.3)
    # Two barrel nuts on the aft rail. No light can get through the web.
    for x in (-41.,41.):
        disk(k,p,'Seat at controller',x,19.,-104.2,7.01,2.45,m['well'],24,.63)
        disk(k,p,'Pedestal fastener',x,19.,-101.46,5.79,3.44,m['lathe'],6,.48)
        disk(k,p,'Bolt end',x,19.,-100.92,3.01,1.27,m['rail'],20,.18)
    plate(k,p,'Shear cap',0,39.,-102.,100,3.14,29,m['face'],1.36)
    # The connector returns inboard and under the switch-panel extension.
    plate(k,p,'Cross tie',s*53.,-56,-27.,24.,29.,83.,m['case'],2.7)
    plate(k,p,'Pedestal tab',s*50.,-47.,-73.,19.,77.,11.,m['rail'],1.63)
    disk(k,p,'Tab stud',s*50.,-17.,-72.28,3.48,2.27,m['metal'],18,.27)

def rate_stay(k,root,m):
    """Connect the narrow ROD housing to the left side of the pedestal."""
    mount=k.empty('Rate bracket',base.LM_ROD_POS,parent=root)
    plate(k,mount,'Bracket heel',4.,-167.,40.,27.,178.,60.,m['case'],4.7)
    plate(k,mount,'Pedestal tie',36.,-210.,41.,67.,56.,58.,m['case'],5.2)
    plate(k,mount,'Travel damper',4.,-95.,42.,30.,5.,67.,m['rubber'],1.41)
    for z in (-110,-164):
        disk(k,mount,'Mount boss',4,z,41.4,6.28,2.21,m['rail'],24,.41)
        disk(k,mount,'Drive',4,z,41.6,2.1,.63,m['well'],6,.14)

def bellows(k,p,m,sign):
    """Ivory rubber disk, pleated outward, held between two roll formed rims."""
    turn(k,p,'Boot ferrule',ZERO,[(-18,62),(-14.8,64.4),(-13.2,64.4),
          (-12,63.8),(-11.7,62.3),(-12,61.6)],m['rail'],48)
    prof=[(-13,61),(-11,62)]
    for j in range(N_FOLDS):
        z=-11+5.5*j
        r=62.-j*5.3
        prof.extend([(z+.8,r+.32),(z+1.9,r-.2),(z+2.4,r-1.65),
                     (z+2.9,r-5.92),(z+3.6,r-6.6),(z+4.22,r-6.4),(z+5.5,r-5.3)])
    prof.extend([(18.4,33),(18.8,29)])
    turn(k,p,'Corrugated controller boot',ZERO,prof,m['cover'],52)
    turn(k,p,'Shaft gland',ZERO,[(16,34),(18.7,34),(19.4,32.9),(20.3,29),
                              (28.6,28),(29.3,27)],m['rubber'],48)
    for s in SIDES:
        for t in SIDES:
            at=mm((s*59.5,t*58.,-14.86))
            turn(k,p,'Stand rivet',at,[(-2,3.55),(1,3.55),(1.52,2.84),
                                     (1.92,1.57),(2.,.74)],m['metal'],18)
    p=k.empty('Base plate',ZERO,(0,0,pi),p)
    plate(k,p,'Cover seam',0,-30.7,76.35,142,1.7,1.7,m['well'],.42)
    for x in (-51,51):
        disk(k,p,'Crimp',x,-44.,76.9,4.3,1.8,m['metal'],18,.37)
        disk(k,p,'Drive',x,-44.,77.1,2.02,.51,m['well'],6,.09)

# Cross sections of the cast shell, from the sealing ring to the cap.
# Height, half-width, reach into fingers (-Y), heel of hand (+Y), thumb relief.
# The four saddles correspond to the little, ring, middle and forefinger
# of the IVA glove in its neutral wrap around the shared grip point.
HAND_SECTIONS = (
    (18.8,31,30,30,0), (21,33.4,33,33,0), (25,34,34,34,0),
    (34,30.9,29,28,0), (43,25.4,23,23,0), (53,22,21,21,0),
    (63,20,19,22,0), (72,19.35,21.3,23.2,0),
    (82,18.15,14.67,24.7,0), (91,17.7,13.5,25.1,0),
    (98,18.1,16.15,24.7,0),
    (103,18.8,18.83,24.4,0), (114,19.4,17.14,23.8,0),
    (127,20.,22.29,22.56,0), (140,20.5,21.33,22.4,.46),
    (152,20.74,24.07,27.8,1.1), (162,21.3,19.75,29.2,1.76),
    (166,21.4,19.6,28.5,2.79), (173,22.2,21.35,26.2,5.89),
    (179,22.17,25.6,22.32,5.25), (182,19.9,24.8,18.9,3.47),
    (184,15.4,19,14.8,2.4), (185.5,9.86,12,8.8,1.8),
    (186,3.3,4,3.4,.3),
)

def shell_section(z):
    # Shape-preserving cubic loft, with horizontal tangent at a ridge.
    ss=HAND_SECTIONS
    j=next(i for i in range(1,len(ss)) if ss[i][0]>=z)
    a,b,c,d=ss[max(0,j-2)],ss[j-1],ss[j],ss[min(len(ss)-1,j+1)]
    delta=c[0]-b[0]
    u=(z-b[0])/delta
    v=1-u
    def tangent(p,q,r,k):
        if (r[k]-q[k])*(q[k]-p[k])<=0:return 0.
        return 2*delta/((q[0]-p[0])/(q[k]-p[k])+(r[0]-q[0])/(r[k]-q[k]))
    return tuple(b[i]*(1+2*u)*v*v+c[i]*(1+2*v)*u*u+
                 tangent(a,b,c,i)*u*v*v-tangent(b,c,d,i)*v*u*u for i in range(1,5))

def grip(k,p,m,sign,which):
    """Continuous negative for the four fingers. The thumb side mirrors
    for the controller in the other hand. The trigger sits in a shallow cup.
    """
    n=N_SHELL_SEGMENTS
    zz=[18.8,19.6,21,23,25,28,31,36,41]+list(range(44,184,2))+[183,184,185,185.5,186]
    sections={z:shell_section(z) for z in zz+[32]}
    def shape(a,z):
        width,reach,palm,notch=sections[z]
        x=cos(a);y=sin(a)
        thumb=max(0.,sign*.835*x+.55*y)**6
        # Broad finger lands merge smoothly with the two cheeks.
        t=min(1,max(0,-y*1.225))
        lower=t*t*(3.-2.*t)
        r=width+(reach-width)*lower+(palm-width)*max(0,y)**2
        r-=notch*thumb
        r-=2.65*max(0.,-y)**13*exp(-((z-164)/7.85)**4)
        # The small draft of the shell carries through into the heel.
        bias=sign*.54*sin((z-26.)*.042)*min(1,(186-z)/5.)
        return (r*x+bias,r*y,z)
    vv=[mm(shape(tau*i/n,z)) for z in zz for i in range(n)]
    ff=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(zz)-1) for i in range(n)]
    ff.extend((tuple(range(n-1,-1,-1)),tuple(range(len(vv)-n,len(vv)))))
    gripmat=m['old'] if which=='ACA' else m['grip']
    o=k.mesh('Moulded '+which,vv,ff,gripmat,p,True)
    if which!='TTCA':
        # The two phenolic shells came from different pours. The inboard
        # side takes the polish of the thumb, the farther side is yellower.
        o.data.materials.append(m['grip' if which=='ACA' else 'old'])
        for face in o.data.polygons:
            if face.index%n>=n//2:face.material_index=1
    # Narrow seam follows the two mould halves, turning over the heel.
    # Both shells are fitted around the same 40 mm handhold datum.
    for a in (pi,0):
        k.tube('Parting line',[mm(shape(a,z)) for z in zz[2:-1]],.000138,m['old'],p,res=1)
    for a in (.5*pi,1.5*pi):
        x,y,z=shape(a,32)
        turn(k,p,'Shell pin',mm((x,y,z)),[(-1.2,1.65),(.08,1.65),(.39,1.26)],
             m['brass'],14,(pi/2 if y<0 else -pi/2,0,0))
    trig=k.empty('Finger switch',mm((-.84*sign,-16.79,164.)),(pi/2,0,radians(4.6*sign)),p)
    turn(k,trig,'Button surround',ZERO,[(-3,8.43),(.68,8.51),(1.09,8.1),
        (1.26,7.73),(1.1,6.99)],m['lathe'],28)
    turn(k,trig,'Trigger',ZERO,[(.68,6.8),(2.26,6.64),(2.66,5.86),
        (2.9,5.1),(2.63,4.9),(2.91,4.57),(3.11,3.32),(2.82,3.02),
        (3.14,2.78),(3.32,1.1)],m['rubber'],28)
    if which=='TTCA':
        k.box('Detent',mm((-20.*sign,6,149)),(.007,.012,.007),m['rail'],p,
              (0,.14,-.093),.0024)

def controllers(k,root,m):
    stations={'ACA':(1,base.ACA_POS),'TTCA':(-1,base.TTCA_POS),
              'LMP grip':(-1,base.LMP_GRIP)}
    stands=sorted([a for a in root.children if a.name.startswith('MOUNT_LM.Stand')],
                  key=lambda ob:ob.name)
    assert len(stands)==N_BOOTS
    for p in stands:
        shaft=next(o for o in p.children if o.type=='EMPTY')
        name=shaft.name.split('.')[-1]
        sign,pos=stations[name]
        assert (p.location+Vector((0,0,.129))-Vector(pos)).length<.0001
        remove([o for o in p.children if 'Pleat' in o.name]+list(shaft.children_recursive))
        next(o for o in p.children if 'Controller' in o.name).active_material=m['case']
        if name!='TTCA':saddle(k,p,m,sign)
        else:rate_stay(k,root,m)
        bellows(k,p,m,sign)
        grip(k,shaft,m,sign,name)

def panel_hardware(k,p,m):
    """Replace the seed's screw marks, keeping the drilled positions. These
    are surface mounted, unlike the recessed screws in the Panel 4 carrier."""
    old=[o for o in p.children if o.name.split('.')[1] in ('Driver','Screw')]
    rng=Random(SEED+5)
    for o in sorted(old,key=lambda ob:ob.name):
        if 'Driver' in o.name:continue
        x,y,z=[c*1000 for c in o.location]
        on_stop=y<-2
        h,r=(4.12,2.55) if on_stop else (0.,3.22)
        disk(k,p,'P5 mounting rim',x,z,h+.46,r+.44,.72,m['rail'],20,.14)
        slotted_head(k,p,m,x,z,h+.84,rng.randrange(-83,94),r)
    remove(old)
    # Shared ROD support is a separate top face, normal along cabin +Z.
    root=p.parent
    old=[o for o in root.children if o.name.split('.')[1] in ('Driver','Screw')]
    face=k.empty('ROD bracket face',base.LM_ROD_POS,(-pi/2,0,0),root)
    for o in old:
        if 'Screw' in o.name:
            x,z,y=1000.*(o.location-Vector(base.LM_ROD_POS))
            disk(k,face,'Rate switch shim',x,z,y-.13,4,.65,m['case'],20,.16)
            slotted_head(k,face,m,x,z,y+.39,-47 if x>0 else 8,3.22)
    remove(old)

def panel_five(k,root,m):
    # The shared throttle support extends into the TTCA bellows. Its base
    # survives under the grip pedestal. The raised lug stops behind the boot.
    mount=next(o for o in root.children if o.name.endswith('Throttle support'))
    mount.scale.y=.73
    mount.scale.z=.69
    mount.location.z=4.372
    mount.location.y=-1.690
    console=next(o for o in root.children if o.name.endswith('Switch console'))
    console.scale.x=.92
    console.scale.y=.78
    console.location.y=-1.77
    fork=next(o for o in root.children if o.name.endswith('Rate support'))
    fork.scale.x=.7
    fork.location.x=.706
    p=next(o for o in root.children if o.name.endswith('.Panel5'))
    panel_hardware(k,p,m)
    parts=[o for o in p.children if o.name.split('.')[1] in ('Nut','Boot','Stem','Tip')
           or o.type=='FONT' and o.data.body in ('DES','ARM','AUTO')]
    remove(parts)
    for o in p.children:
        if 'Backplate' in o.name:o.scale.x=.954
        # The guarded stop is mechanically up and the light is off.
        if 'Engine stop' in o.name:o.active_material=k.mat('Stop button','391F20',.14,.35,noise=365,bump=.000047)
        if o.name.split('.')[1] in ('Guard','Guard lip','Stop bezel'):o.active_material=m['rail']
        if 'Enclosure' in o.name:o.active_material=m['face']
        if 'Backplate' in o.name:o.active_material=m['case']
    for i in range(SMALL_TOGGLES):
        x=70+39*i
        toggle(k,p,m,x,-33,.07,angle=23-i*45)
        ink(k,p,('DES','AUTO')[i],x,-8.,.13,3.3,m['letters'])
        plate(k,p,'Separator',x,-58,.12,25,.42,.18,m['white'],.045)
    sheet(k,p,'Plate five',outline(115,91,12,15,1.23),.25,.35,m['black'],.08)
    ink(k,p,'5',115,91,.29,9,m['white'])
    for dx in (-.042,.042):
        # Small retaining straps on the long flanges.
        plate(k,p,'Console seam',1000*dx-28.,9,.56,2.4,78,1.35,m['case'],.34)
    rod=next(o for o in root.children if o.name.endswith('.ROD'))
    assert (rod.location-Vector(base.LM_ROD_POS)).length<.0001
    remove(list(rod.children))
    turn(k,rod,'Rate lever',ZERO,[(-18,4.3),(0,4.5),(1.83,6.1),(3,6.1)],m['metal'],26)
    turn(k,rod,'Rate boot',ZERO,[(-11,6.8),(-9,7.2),(-7,6.8),(-5,5.44),
         (-4.4,6.1),(-2.6,5.8),(-1,4.97)],m['rubber'],24)
    turn(k,rod,'Rate tip',ZERO,[(2.47,6.74),(3.35,7.7),(5.1,8),(20,8),
         (22,7.36),(23.7,5.15),(24.5,2.1)],m['ivory'],32)

def handle(k,root,m):
    pivot=k.empty('Lock lever',(.391,-1.779,4.471),(.099,.019,0),root)
    plate(k,pivot,'Fork',0,-31,36,33,46,39,m['case'],3.5)
    turn(k,pivot,'Spindle',ZERO,[(-33,9.4),(-5,10.4),(0,10),(6,9)],m['metal'],30)
    turn(k,pivot,'Resin handle',ZERO,[(0,10),(1,12.7),(3,13),(5,12.4),(6,11.5),
          (8,11.1),(126,11.1),(130,10.85),(134,9.6),(137,7.8),(139,5.1),(140,1)],m['yellow'])
    # Islands of exposed primer along the edge where a grasp has taken paint off.
    for cx,cz,rx,rz in ((1.33,44,2.4,1.52),(1.28,48.2,1.3,2.1),
                       (1.61,46.,.57,1.8),(1.97,97,.85,1.15),(1.26,53,.55,.8)):
        vv=[mm((11.13*cos(cx),11.13*sin(cx),cz))]
        for i in range(22):
            t=tau*i/22
            q=k.rng.uniform(.6,1.25)
            a=cx+rx*q*cos(t)/11.
            vv.append(mm((11.14*cos(a),11.14*sin(a),cz+rz*sin(t)*q)))
        k.mesh('Flaked yellow paint',vv,[(0,i+1,1+(i+1)%22) for i in range(22)],m['edge'],pivot)

def remove(obs):
    if not obs:return
    data={o.data for o in obs if o.data is not None}
    bpy.data.batch_remove(ids=tuple(obs))
    bpy.data.batch_remove(ids=tuple(d for d in data if not d.users))

def build():
    with base.package('MOUNT') as col:
        prior=set(bpy.data.materials)
        root=base.seed('MOUNT')
        k=shared._Kit('MOUNT_LM')
        k.collection=col
        k.rng=Random(SEED)
        m=stock(k)
        p4=next(o for o in root.children if o.name.endswith('.Panel4'))
        remove(list(p4.children_recursive))
        rel=p4.matrix_basis.inverted() @ (Matrix.Translation(base.DSKY_POS) @ Euler(base.DSKY_ROT).to_matrix().to_4x4())
        p=k.empty('Socket',rel.translation,rel.to_quaternion(),p4)
        d=rel.translation.y*1000
        carrier(k,p,m,d)
        for s in SIDES:
            hardover(k,p,m,s,d)
        surface_nicks(k,p,m,d)
        supports(k,p,m)
        fold(k,p,m)
        panel_five(k,root,m)
        controllers(k,root,m)
        handle(k,root,m)
        checklist(k,root,m)
        # The seed made lamp materials for the whole cabin. The two white
        # legend materials alone survive in this package.
        legend=bpy.data.materials.get('MOUNT_LM.Legend')
        if legend:legend.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=.108
        unused=[mat for mat in set(bpy.data.materials)-prior if not mat.users]
        if unused:bpy.data.batch_remove(ids=tuple(unused))
