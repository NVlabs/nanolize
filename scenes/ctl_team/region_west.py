"""Western street elevation, rightmost shop is the bicycle workshop.
All dimensions in metres. The batches are world-space except for the lamp.
Index 3 sits against HOUSE. Architecture follows base.WEST_ROW. Workshop
fixtures are individually laid out in the surveyed coordinates.

Extension points
* build at the end of the file assembles the family of buildings and the
  special details. Append new props before its final flush to preserve layout.
* begin(name) groups low-poly static parts into one mesh per bevel radius.
  box takes centre, dimensions, material, bevel and optional XYZ rotation.
* fabric and cloth_keys carry absolute poses on relative keys. The patterned
  textiles are drawn once in memory and packed with the scene.
* Seed new scatter in its own random.Random so earlier work stays reproducible.
"""
import math, random
from math import pi, tau, sin, cos, sqrt, tanh
from mathutils import Vector as V, Euler
import bpy, base, craft

SEED=762581
TEXTILE_SEED=SEED+154
WORKTOP=1.241
WORK_LAMP_WATTS=22
PENNANT_TOP=(-3.729,-.572,2.313)
RAIL_PANELS=(4,3,4,4)
SHOPS_TRANSOM_PANES=12
VENT_GRILLES=7
GUTTER_BEADS=34
WORKBENCH_FLECKS=260
ROOF_COPING=27
GATE_BARS=((9,11),(9,11),(9,6),(15,4))
BAYS=((4,4),(3,),(4,4),(4,))
POTS=(6,7,7,8,8,11)
TOOLS=(12,12,10)
DRAWERS=(10,7)
NOTICES_PER_HOUSE=6
TILES_PER_LEDGE=84
ROOFTOP_VENTS=2
LAUNDRY=(1,1,1,1,1,4)
WALLS=('celadon','oat','smoke','peach')
TRIMS=('wine','jade','wood','petrol')
F=base.FRONT_Y
S=base.FLOORS[0]
G=base.WALK_Z
LIMIT=base.BAY_Y
ROW=base.WEST_ROW
R=random.Random(SEED)
u=R.uniform
pick=R.choice
materials={}
batches={}
smooth_faces={}


# ---- Surface construction and the static mesh batcher

def material(name,rgb,rough=.52,metal=0,kind='paint',power=0):
    """Multi-scale worn paint with exposed primer, granular stucco, irregular tarnish."""
    m=bpy.data.materials.new('WEST_'+('EMIT_' if power else '')+name)
    materials[name]=m
    m.use_nodes=True
    nt=m.node_tree
    p=craft.principled(m)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    coord=geo.outputs['Position']
    def noise(scale,detail=3,stretch=None):
        c=coord
        if stretch:
            a=nt.nodes.new('ShaderNodeVectorMath')
            a.operation='MULTIPLY'
            a.inputs[1].default_value=stretch
            nt.links.new(coord,a.inputs[0])
            c=a.outputs[0]
        return craft._noise(nt,scale,detail,len(materials)*1.1,c,rough=.68).outputs[0]
    op=lambda *args:craft._math(nt,*args)
    mix=lambda *args:craft._mix_color(nt,*args)
    plaster=kind=='wall'
    timber=kind=='wood'
    coarse=noise(1.9 if plaster else 6,5,(1,1,.13) if timber else None)
    fine=noise(93 if plaster else 155,3,(1,1,.105) if timber else None)
    shade=op('ADD',op('MULTIPLY',geo.outputs['Random Per Island'],.28),
            op('ADD',op('MULTIPLY',coarse,.46),op('MULTIPLY',fine,.26)))
    fac=op('MULTIPLY',op('SUBTRACT',shade,.20),1.67,True)
    col=mix(fac,tuple(i*.44 for i in rgb),tuple(i*1.56 for i in rgb))
    if kind in ('paint','wall','wood','steel'):
        wear=op('ADD',op('MULTIPLY',coarse,.68),op('MULTIPLY',fine,.32))
        flake=op('MULTIPLY',op('SUBTRACT',wear,.577 if plaster else .601),55,True)
        under={'wall':(.175,.14,.11),'wood':(.32,.17,.078),'paint':(.23,.156,.089),'steel':(.18,.06,.023)}[kind]
        col=mix(flake,col,mix(fine,tuple(.32*t for t in under),under))
        height=op('SUBTRACT',fine,op('MULTIPLY',flake,.72))
    else:
        height=fine
    nt.links.new(col,p.inputs['Base Color'])
    nt.links.new(op('ADD',rough-.21,op('MULTIPLY',fine,.42),True),p.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.006 if plaster else .0017
    bump.inputs['Strength'].default_value=.48 if plaster else .32
    nt.links.new(height,bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    if plaster or kind=='steel':
        craft.grime(m,amount=.91,height=1.1,seed=len(materials))
    if power:
        nt.links.new(col,p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value=power
        m.cycles.emission_sampling='NONE'
    return m

def palette():
    for k,c in dict(peach=(.64,.318,.21),smoke=(.295,.337,.343),oat=(.57,.458,.313),
                    celadon=(.24,.438,.35),lime=(.60,.557,.427),patch=(.305,.27,.238),
                    cement=(.23,.202,.175),soot=(.093,.088,.076),moss=(.115,.124,.064)).items():
        material(k,c,.76,0,'wall')
    for k,c in dict(wood=(.107,.048,.026),oak=(.30,.138,.055),wine=(.24,.043,.027),
                    petrol=(.044,.128,.142),jade=(.048,.203,.136),flax=(.52,.39,.21),
                    red=(.62,.049,.028),indigo=(.038,.074,.18),ivory=(.75,.66,.48),
                    bench=(.031,.125,.077),blue=(.043,.224,.403),mustard=(.66,.30,.039)).items():
        material(k,c,.49,0,'wood' if k in ('wood','oak','flax') else 'paint')
    for k,c,r,v in [('iron',(.055,.052,.048),.325,.58),('zinc',(.376,.383,.37),.33,.62),
                    ('rust',(.20,.076,.041),.59,.35),('brass',(.58,.31,.088),.325,.68),
                    ('tin',(.18,.235,.238),.36,.52),('chrome',(.55,.54,.49),.19,.83)]:
        material(k,c,r,v,'steel' if k not in ('chrome','brass') else 'clean')
    for k,c,r in [('rubber',(.024,.024,.023),.55),('clay',(.39,.127,.058),.67),('coal',(.039,.042,.047),.75),
            ('glass',(.038,.069,.071),.128),('bottle',(.036,.218,.123),.16),('new',(.105,.21,.25),.073),
            ('sea',(.128,.285,.24),.245),('rice',(.625,.6,.46),.27),('cobalt',(.026,.095,.26),.255),
            ('leaf',(.094,.222,.033),.39),('bamboo',(.277,.394,.062),.44),('darkleaf',(.032,.13,.054),.38),
            ('straw',(.38,.25,.071),.67),('paper',(.69,.586,.396),.73),('rose',(.61,.198,.163),.72),
            ('cotton',(.768,.727,.61),.77),('denim',(.09,.169,.221),.77)]:
        material(k,c,r,0,'clean')
    for k,c,w in [('amber',(.85,.374,.117),1.24),('cream',(.85,.64,.359),.81),
                  ('mint',(.48,.745,.602),.67),('ember',(.70,.213,.071),.45),('bulb',(1,.65,.35),9)]:
        material(k,c,.25,0,'clean',w)

def begin(name):
    global group
    group=name

def mesh(name,verts,faces,indices,bevel=0):
    me=bpy.data.meshes.new('WEST_'+name)
    me.from_pydata(verts,[],faces)
    lookup={}
    for k in dict.fromkeys(indices):
        lookup[k]=len(lookup)
        me.materials.append(materials[k])
    me.polygons.foreach_set('material_index',[lookup[k] for k in indices])
    for i in smooth_faces.pop((name,bevel),()):
        me.polygons[i].use_smooth=True
    me.update()
    ob=bpy.data.objects.new(me.name,me)
    collection.objects.link(ob)
    if bevel:
        curved=name.startswith(('Workshop','Swivel','Trays','Front_3','Apothecary','Receiver','Brackets','Service_3'))
        craft.bevel(ob,bevel,segments=2 if curved else 1)
    return ob

def flush():
    for (name,b),(v,f,m) in batches.items():
        mesh(name,v,f,m,b)
    batches.clear()

def add(v,f,m,b=0,smooth=0):
    vs,fs,ms=batches.setdefault((group,b),([],[],[]))
    if smooth:
        smooth_faces.setdefault((group,b),[]).extend(range(len(fs),len(fs)+smooth))
    start=len(vs)
    vs.extend(v)
    fs.extend(tuple(i+start for i in face) for face in f)
    ms.extend([m]*len(f))

CUBE=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def box(x,y,z,w,d,h,m,b=0,rot=None):
    a,c,e=w*.5,d*.5,h*.5
    v=[(i,j,k) for k in (-e,e) for i,j in ((-a,-c),(a,-c),(a,c),(-a,c))]
    if rot:
        mat=Euler(rot).to_matrix()
        v=[mat@V(p) for p in v]
    add([(x+i,y+j,z+k) for i,j,k in v],CUBE,m,b)

def block(a,y,z,b,t,h,m,r=0):
    box((a+b)/2,(y+t)/2,(z+h)/2,b-a,t-y,h-z,m,r)

def rod(a,b,r,m,n=8,r2=None,cap=True):
    a,b=V(a),V(b)
    axis=(b-a).normalized()
    l=axis.orthogonal().normalized()
    q=axis.cross(l)
    ring=[l*cos(tau*i/n)+q*sin(tau*i/n) for i in range(n)]
    v=[p+d*rad for p,rad in ((a,r),(b,r if r2 is None else r2)) for d in ring]
    faces=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    if cap: faces.extend([tuple(reversed(range(n))),tuple(range(n,2*n))])
    add(v,faces,m,smooth=n if n>=10 else 0)

def cyl(x,y,z,r,h,m,n=12,r2=None):
    rod((x,y,z),(x,y,z+h),r,m,n,r2)

def path(pts,r,m,n=6):
    for a,b in zip(pts,pts[1:]): rod(a,b,r,m,n,cap=False)

def line(a,b,sag,r,m,n=14):
    path([V(a).lerp(V(b),i/n)-V((0,0,sag*4*i*(n-i)/n**2)) for i in range(n+1)],r,m)


# ---- Building shells, upstairs windows, verandas, roofs and shop entrances

def shell(j,a,b,h,d):
    begin('Masonry_%d'%j)
    w=b-a
    c=(a+b)/2
    wall=WALLS[j]
    # Solid core, with street side cut away for shop floor and loggia.
    block(a,3.48,-.05,b,d,h-.17,wall)
    block(a,F,-.05,b,3.48,S,'cement')
    block(a,F,S,a+.35,3.48,2.74,wall,.007)
    block(b-.35,F,S,b,3.48,2.74,wall,.007)
    block(a,F,2.74,b,3.48,3.55,wall,.007)
    block(a+.35,-.35,G,b-.35,.02,S,'cement',.007)
    for k,count in enumerate(BAYS[j]):
        z=base.FLOORS[k+1]
        top=h if k==len(BAYS[j])-1 else base.FLOORS[k+2]
        depth=(.09,.28,.15,.71)[j]
        block(a,depth,z,b,3.48,top-.38,wall)
        block(a,F,z,a+.32,depth,top-.38,wall,.006)
        block(b-.32,F,z,b,depth,top-.38,wall,.006)
        block(a,F,top-.38,b,3.48,top-(.17 if top==h else 0),wall,.006)
        block(a,-.635,z-.145,b,depth+.04,z+.03,'cement',.007)
        box(c,-.638,z-.125,w,.053,.056,'lime',.004)
        for i in range(count):
            step=(w-.66)/count
            x=a+.33+(i+.5)*step
            window(j,k,i,x,depth,z,step-.14,top-z)
    block(a,-.31,h-.17,b,d,h,'cement',.006)
    box(c,-.315,h-.11,w,.075,.085,'lime',.006)

def stripe(pts,width,m):
    # One narrow ribbon through the series of points.
    v=[]
    for p,w in zip(pts,width):
        v.extend([V(p)-V(w),V(p)+V(w)])
    add(v,[(i,i+1,i+3,i+2) for i in range(0,len(v)-2,2)],m)

def loop(x,y,z,rx,rz,r,m,n=24,sides=6,tilt=0):
    # Closed round section in XZ (tilt about Z)
    vs=[]
    fs=[]
    for i in range(n):
        t=i*tau/n
        for j in range(sides):
            a=j*tau/sides
            dx=(rx+r*cos(a))*cos(t)
            dy=r*sin(a)
            vs.append((x+dx*cos(tilt)-dy*sin(tilt),y+dx*sin(tilt)+dy*cos(tilt),z+(rz+r*cos(a))*sin(t)))
            l=i*sides+j
            k=i*sides+(j+1)%sides
            fs.append((l,k,(k+sides)%(n*sides),(l+sides)%(n*sides)))
    add(vs,fs,m,smooth=len(fs))

def shutter(x,y,z,w,h,side,angle,m,broke,style):
    # Hinge is the outer jamb, leaf turned into the breeze.
    ca,sa=cos(angle),sin(angle)
    def part(t,dy,dz,dx,d,H,mat,pitch=0):
        box(x-side*t*ca-dy*sa*side,y-t*sa+dy*ca,z+dz,dx,d,H,mat,0,(pitch,0,side*angle))
    for i in (.023,w-.023):
        part(i,0,0,.046,.046,h,m)
    for i in (-h*.5+.056,h*.5-.056,0):
        part(w/2,0,i,w-.076,.048,.109,m)
    n=8+style%3
    for half in (-1,1):
        step=(h*.5-.145)/n
        for i in range(n):
            if broke and half==-1 and i==4: continue
            p=half*(.055+(i+.5)*step)
            part(w*.5,.002,p,w-.075,.018,step*1.27,m if not broke or i!=2 else 'oak',-.52+u(-.047,.05))
    if x>-10.9 and z<6.4 and (broke or angle<1.5):
        # Brace on the exposed side of the leaf, battens pressed into service
        # when two louvres rotted out, square pegs hammered flush.
        dy=-.041 if side<0 else .041
        height=.154*h if side<0 else -.183*h
        part(w*.5,dy,height,w*.973,.019,.081,'oak' if int(x*21)%2 else 'iron_gate')
        for t in (.042,w-.041):
            part(t,dy*1.27,height,.019,.01,.021,'rust')
        part(w*.86,dy,.013,.066,.025,.119,'rust')
        part(w*.86,dy*1.33,.014,.027,.04,.031,'brass')
    if broke:
        part(w*.50,-.038,-.27*h,w*.99,.027,.105,'flax' if style%2 else 'tin')
    for zz in (-.35*h,.35*h):
        part(.012,-.03,zz,.057,.035,.086,'iron')

def drape(x,y,b,h,w,m,s):
    # Gathered sheer, one side tied back.
    v=[]
    f=[]
    steps=18
    for j in range(9):
        t=j/8
        for i in range(steps+1):
            q=i/steps
            a=24*q+sin(q*16+.36*t)*.34+t*t*.73
            k=(1-.47*math.exp(-((t-.72)*5)**2))
            v.append((x+s*w*q*k, y-.024*cos(a)*k, b+h*(1-t)+.045*t*t*sin(q*pi)+.012*sin(a+.4)))
            if i and j:
                p=j*(steps+1)+i
                f.append((p-steps-2,p-1,p,p-steps-1))
    add(v,f,m)

def window(j,k,i,x,y,z,w,H):
    m=TRIMS[j] if (j+i+k)%5 else 'oak'
    low=z+(.117 if i==1 else (.68,.56,.53,.548)[j])
    high=z+H-(.53,.62,.5,.68)[j]
    h=high-low
    center=low+h/2
    # Plaster surround / deep sash, slim brass latch plate.
    box(x,y-.036,center,w+.067,.09,h+.092,'cement',.006)
    box(x,y-.071,center,w,.08,h,m,.004)
    lit=(j,k,i) in [(0,0,2),(0,1,0),(1,0,1),(2,0,2),(2,1,3),(3,0,0),(3,0,1)]
    glow={(3,0,0):'ember',(3,0,1):'cream',(2,1,3):'amber',(2,0,2):'mint'}.get((j,k,i),'cream')
    for side in (-1,1):
        for v in range(2):
            col=(glow if lit else ('new' if (i+v+k)%4==0 else pick(['glass','glass','coal','bottle'])))
            if v and lit and side==1: col='ember' if glow=='amber' else 'mint' if glow=='mint' else 'amber'
            box(x+side*w*.235,y-.115,low+h*(.345+.47*v),w*.427,.025,h*(.627 if not v else .245),col)
    box(x,y-.143,low-.034,w+.124,.238,.074,'lime',.005)
    box(x,y-.116,low+.68*h,w,.068,.052,m,.002)
    for t in (-.465,.465,0):
        box(x+t*w,y-.126,center,.042,.055,h,m,.002)
    for t in (-.235,.235):
        box(x+t*w,y-.142,low+.83*h,.022,.033,.297*h,m)
    if lit or (j==3 and i==3):
        side=(-1 if i%2 else 1)
        drape(x+side*.445*w,y-.161,low+.04,h*.921,w*u(.24,.54),pick(['denim','paper','rose','cotton']),-side)
        box(x,y-.146,low+h*.34,w-.04,.03,.03,m)
    # Some leaves stolen or removed, most are paired.
    if (j+k+i)%3!=0 or j==3:
        for s in (-1,1):
            angle=(u(.03,.58) if not lit and R.random()<.52 else u(1.15,1.64))
            shutter(x+s*w*.49,y-.204,low+.34*h,w*.482,h*.673,s,angle,
                    m if i%3 else 'jade',(i+k+s)%3==1 or i==3,j+k)
    if (j+i+k)%2 or j==2:
        for t in range(7):
            if t==4 and i==1: continue
            box(x+(t-3)*w*.128,y-.197,low+h*.34,.014,.016,h*.67,'iron')
        for t in (.19,.49):
            box(x,y-.196,low+h*t,w,.019,.023,'iron')

def railing(a,b,z,j,k):
    # Front steel frames, some with later welded pipe rails.
    mm=('wine','tin','iron','petrol')[j]
    y=-.55
    n=RAIL_PANELS[j]
    w=(b-a-.38)/n
    for i in range(n+1):
        x=a+.19+w*i
        box(x,y,z+.535,.053,.05,1.024,mm,.002)
        for t in (.07,.905,1.039):
            box(x,y,z+t,.081,.069,.043,'rust' if t==.07 else mm)
    for i in range(n):
        x=a+.19+w*(i+.5)
        hand='zinc' if i==(j+k)%n or (j==3 and i==1) else ('oak' if j==2 else mm)
        box(x,y,z+1.008,w+.003,.071,.07,hand,.004)
        for t in (.155,.819,.946):
            box(x,y,z+t,w,.025,.032,mm)
        pieces=(6,9,7,6)[j]
        for h in range(1,pieces):
            if i==k+1 and h==3: continue
            X=x+w*(h/pieces-.5)
            box(X,y,z+.483,.018,.018,.666,mm)
            if j==3 and h%2:
                loop(X,y-.006,z+.50,.082,.217,.009,'rust' if i==2 else mm,16,5)
                box(X,y-.023,z+.49,.077,.022,.077,'rice',0,(0,pi*.25,0))
            if j==2:
                box(X,y,z+.5,.053,.047,.244,'sea')
        if j in (2,3):
            for h in range(5):
                X=x+w*(h/5-.4)
                loop(X,y,z+.887,.064,.056,.008,mm,10,5)
    for x in (a+.19,b-.19):
        for t in (.15,1.008):
            box(x,-.28,z+t,.048,.58,.055,mm)

def plant(x,y,z,r,dead,j):
    # Rolled pot rims, stems, asymmetric creased laminae and wiry dead growth.
    m=pick(['clay','clay','sea','rice','rust','indigo'])
    h=r*u(1.28,2.1)
    cyl(x,y,z,r*.7,h,m,12,r)
    cyl(x,y,z+h*.858,r*1.06,h*.153,m)
    cyl(x,y,z+h*1.012,r*.903,.007,'coal')
    if m in ('rice','sea'):
        cyl(x,y,z+h*.68,r*.94,h*.043,'cobalt')
    size=u(.87,1.67)
    n=9 if j<2 else R.randint(13,22)
    for l in range(n):
        a=l*2.399+u(-.34,.34)
        side=V((-sin(a),cos(a),0))
        out=V((cos(a),sin(a),0))
        basepoint=V((x,y,z+h))+out*r*u(0,.65)
        length=r*size*u(1.5,3.17)
        reach=length*u(.22,.83)
        fall=u(.11,.84)
        if dead: fall+=.50
        width=length*u(.04,.123)*(.45 if dead else 1)
        leafcolor=pick(['straw','rust','oak'] if dead else ['leaf','bamboo','leaf','darkleaf'])
        v=[]
        f=[]
        for i in range(5):
            t=i*.25
            d=basepoint+out*(reach*t**1.33)+V((0,0,length*(t-fall*t*t)))
            W=width*(sin(pi*t)**.78+.025)
            v.extend([d-side*W,d+V((0,0,W*.42)),d+side*W])
            if i:
                k=i*3
                f.extend([(k-3,k,k+1,k-2),(k-2,k+1,k+2,k-1)])
        add(v,f,leafcolor)

def roof(j,a,b,h):
    begin('Roof_%d'%j)
    c=(a+b)/2
    x=c+(.94,-1.1,-.50,1.04)[j]
    y=1.55+j*.39
    for s in (-1,1):
        box(x+s*.37,y,h+.14,.17,1.03,.30,'cement')
    height=u(.79,1.05)
    cyl(x,y,h+.28,.54,height,'tin' if j%2 else 'cement',24)
    cyl(x,y,h+.28+height,.57,.074,'iron',24,.44)
    cyl(x,y,h+.34+height,.18,.058,'tin',18)
    for k in range(5):
        cyl(x,y,h+.29+height*k*.24,.555,.026,'zinc',24)
    path([(x,y,h+.33+height),(x-.68,y,h+.35+height),(x-.744,y,h+.21+height),(x-.744,y,h-.02)],.027,'rust')
    for k in range(ROOFTOP_VENTS):
        xx=a+1.04+k*1.35
        Y=u(3.89,6.5)
        H=u(.48,1.21)
        cyl(xx,Y,h-.02,.098,H,'rust')
        cyl(xx,Y,h+H-.056,.127,.048,'zinc')
        cyl(xx,Y,h+H+.028,.171,.123,'tin',12,.042)
        for s in (-1,1): cyl(xx+s*.075,Y,h+H-.07,.009,.15,'iron',6)
    # Yagi aerial on a guyed pole, uneven vanes, coax tail.
    x=(a+.63 if j!=2 else b-.64)
    y=.79
    Z=h+(1.54,2.06,1.70,1.94)[j]
    cyl(x,y,h-.01,.023,Z-h+.04,'tin')
    for p in ((x+.47,y,h),(x-.46,y,h),(x,y+1.42,h)):
        rod(p,(x,y,Z-.57),.004,'iron',5)
    angle=j*1.1+.2
    v=V((cos(angle),sin(angle),0))
    t=V((-sin(angle),cos(angle),0))
    center=V((x,y,Z))
    rod(center-.52*v,center+.52*v,.012,'tin')
    for i in range(7):
        p=center+(.15*i-.45)*v
        length=.402-.026*i
        rod(p-length*t,p+length*t,.007,'zinc',6)
    line((x,y,Z),(x+.3,y,h),.24,.009,'rubber')
    for i in range(ROOF_COPING):
        w=(b-a)/ROOF_COPING
        box(a+(i+.5)*w,-.16,h+.022,w-.006,.395,.055,pick(['clay','cement','soot']),0,(0,u(-.02,.02),0))

def canopy(a,b,y,z,depth,m):
    w=b-a
    dz=depth*.29
    n=round(w/.083)
    # Corrugated sheet with a folded under lip.
    v=[]
    f=[]
    for i in range(4*n+1):
        X=a+w*i/(4*n)
        ripple=.012*sin(i*pi/2)+.005*sin(i*.08)
        v.extend([(X,y,z+ripple),(X,y-depth,z-dz+ripple),(X,y-depth-.008,z-dz+ripple-.052)])
        if i:
            p=i*3
            f.extend([(p-3,p-2,p+1,p),(p-2,p-1,p+2,p+1)])
    add(v,f,m)
    for X in [a+.078,b-.078]:
        rod((X,y,z-.41),(X,y-depth+.035,z-dz-.018),.014,'rust')
        rod((X,y,z-.009),(X,y-depth,z-dz-.009),.019,'iron')
    box((a+b)/2,y-depth+.024,z-dz-.031,w,.034,.035,'rust')

def upstairs(j,a,b,h):
    idx=sum(map(len,BAYS[:j]))
    for k,count in enumerate(BAYS[j]):
        begin('Veranda_%d_%d'%(j,k))
        z=base.FLOORS[k+1]
        high=h if k==len(BAYS[j])-1 else base.FLOORS[k+2]
        railing(a,b,z,j,k)
        n=POTS[idx+k]
        slots=sorted(R.sample(range(17),n))
        for i,pos in enumerate(slots):
            r=u(.073,.113)
            plant(a+.475+(b-a-.95)*pos/16,u(-.359,-.20),z+.029,r,i==2 or (j>=2 and i==4),j)
        canopy(a+.15,b-.16,-.01,high-.203,(.51,.76,.587,.79)[j],('tin','rust','sea','tin')[j])
        w=(b-a)/TILES_PER_LEDGE
        for i in range(TILES_PER_LEDGE):
            if i==7+j or i==64-k: continue
            x=a+(i+.5)*w
            col=pick(['rice','rice','sea']) if j==2 else pick(['sea','sea','sea','bottle','tin']) if j==3 else 'clay'
            angle=u(-.02,.02)
            if j in (2,3) and k==0 and x>-10.15:
                old_tile(j,k,i,x,z-.033,w,col,angle)
            else:
                box(x,-.643,z-.033,w-.003,.021,.111,col,0,(0,angle,0))
    roof(j,a,b,h)

def shop(j,a,b):
    c=(a+b)/2
    w=b-a
    begin('Front_%d'%j)
    m=TRIMS[j]
    box(c,-.092,3.077,w-.23,.19,.587,('wine','oat','wood','distemper')[j],.006)
    for z in (2.796,3.355):
        box(c,-.201,z,w-.21,.046,.045,m,.003)
    for i in range(SHOPS_TRANSOM_PANES):
        s=(w-.72)/SHOPS_TRANSOM_PANES
        x=a+.36+s*(i+.5)
        box(x,.025,2.525,s-.022,.08,.393,'bottle' if j==2 else 'glass')
        box(x-s/2,.004,2.53,.027,.133,.434,m)
    box(c,0,2.313,w-.64,.17,.089,m,.003)
    gate(j,a,b)
    if j==3:
        box(c+.40,.252,.68,2.69,.694,1,'bench',.004)
        box(c+.40,.25,1.207,2.75,.742,.068,'shelf',.005)
        box(c+.40,.56,1.75,2.66,.14,1.15,'wood',.005)


# ---- The workshop practical

def lamp():
    """Enamel work light on a short flex. Pivot at the screwed-in ceiling rose."""
    x,y,z=-4.979,-.214,2.356
    begin('Task_fitting')
    box(x,-.147,z+.037,.133,.244,.038,'walnut',.003)
    cyl(x,y,z,.048,.039,'rice',20,.066)
    cyl(x,y,z-.021,.031,.027,'iron',20)
    for dx in (-.039,.039):
        head(x+dx,-.269,z+.039,.006,'zinc',True)
    line((x-.125,-.064,2.632),(x,-.185,z+.042),.084,.008,'rubber')
    for dx in (-.021,.021):
        path([(x+dx,-.056,z+.112),(x+dx,-.183,z+.071),(x+dx,-.224,z+.061)],.005,'rubber')
    begin('Pendant')
    # All parts below the rose use local coordinates.
    for side in (-1,1):
        path([(.004*cos(i*.63+side*pi/2),.004*sin(i*.63+side*pi/2),-.005-i*.012) for i in range(11)],.0048,'rubber')
    profile(0,0,0,[(.041,-.198),(.043,-.184),(.039,-.15),(.037,-.141),
                   (.029,-.137),(.029,-.114),(.019,-.104),(.013,-.087)],'rice',24)
    for i in range(4):
        cyl(0,0,-.182+i*.009,.0415,.004,'flax',24)
    for i in range(12):
        a=tau*i/12
        cyl(.027*cos(a),.027*sin(a),-.139,.0037,.022,'tin',6)
    profile(0,0,0,[(.187,-.255),(.177,-.247),(.157,-.243),(.114,-.231),(.083,-.216),
                   (.072,-.196),(.069,-.184),(.045,-.179)],'shade',44,False)
    profile(0,0,0,[(.041,-.184),(.062,-.19),(.078,-.215),(.113,-.239),
                   (.161,-.249),(.184,-.256)],'rice',44,False)
    cyl(0,0,-.259,.187,.005,'rice',44)
    for h,r,m in ((-.258,.188,'iron'),(-.198,.074,'rust'),(-.183,.048,'brass')):
        cyl(0,0,h,r,.005,m,44)
    cyl(0,0,-.277,.033,.03,'brass',24)
    for i in range(4):
        cyl(0,0,-.273+i*.004,.035,.002,'tin',24)
    profile(0,0,0,[(.005,-.351),(.021,-.347),(.033,-.341),(.043,-.331),
                   (.047,-.319),(.047,-.309),(.043,-.301),(.036,-.292),
                   (.029,-.284),(.027,-.267)],'bulb',32)
    # Bare patches of steel on the rolled edge.
    for i in range(19):
        a=u(pi,2*pi)
        p=(.188*cos(a),.188*sin(a),-.255)
        box(*p,.006,u(.004,.023),u(.002,.006),pick(['zinc','rust']),0,(0,0,a))
    vs,fs,mats=batches.pop(('Pendant',0))
    smooth_faces['Swinging_shade',0]=smooth_faces.pop(('Pendant',0),[])
    shade=mesh('Swinging_shade',vs,fs,mats)
    shade.location=(x,y,z)
    la=bpy.data.lights.new('WEST_LAMP_mender','POINT')
    la.energy=WORK_LAMP_WATTS
    la.color=(1,.718,.443)
    la.shadow_soft_size=.085
    ob=bpy.data.objects.new(la.name,la)
    collection.objects.link(ob)
    ob.parent=shade
    ob.location=(0,0,-.376)
    for frame in range(-2,127,3):
        amp=.031+.069*gust_value(frame,9)
        theta=frame*.227
        shade.rotation_euler=(-.026+.46*amp*sin(theta+.9),-amp*cos(theta-.68)-.071*gust_value(frame,7),.064*sin(theta*.317))
        shade.keyframe_insert(data_path='rotation_euler',frame=frame)
    shade.animation_data.action.name='WEST_Task_breeze'


# ---- Inscription strokes, fascia details and plates

# Centre-line brush skeletons drawn in a grid 0..10 down the page.
CHARS={
    '\u81ea':['51 42','22 29','22 82 89','24 84','27 87','29 89'],
    '\u884c':['31 12','34 15','25 29','51 91','44 94','74 79 69'],
    '\u8f66':['12 92','50 25 85','53 59','17 97'],
    '\u4fee':['31 12 04','22 29','33 38','61 43','52 82 65 45','53 94','75 56','86 57','97 78 49'],
    '\u7406':['11 41','21 28','14 34','08 47','51 56','51 91 96','53 93','55 95','71 79','57 97','49 99'],
    '\u8865':['11 22','03 33 15 06','25 29','44 35','25 36','61 69','64 95'],
    '\u80ce':['11 17 09','11 41 49 39','14 44','16 46','70 54 94','83 95','56 59','56 96 99','59 99'],
    '\u4e2d':['13 17','13 93 97','16 96','50 59'],
    '\u836f':['11 91','30 32','70 72','33 15 35','44 17 47','09 48','63 54','64 94 99 89 79','66 77'],
    '\u767e':['11 91','51 43','23 29','23 83 89','26 86','29 89'],
    '\u8d27':['31 03','22 24','50 53 54 84 93','91 62','25 28','25 85 88','56 57 48 19','68 99'],
    '\u4e94':['11 91','41 38','24 74 78','09 99'],
    '\u91d1':['50 32 04','51 73 94','34 74','16 86','54 59','27 38','87 78','19 99'],
    '\u5e97':['40 51','12 92','12 16 09','53 56','54 94','36 39','36 86 89','39 89'],
    '\u6c11':['11 18 47','11 81 84','13 83','16 96','53 65 77 89 98'],
    '\u751f':['31 23 14','23 83','50 59','26 86','19 99'],
    '\u4ec1':['31 04','22 29','52 92','48 98'],
    '\u548c':['41 12','31 39','04 54','34 07','35 46','62 69','62 92 99','68 98'],
    '\u5357':['11 91','50 53','13 19','13 93 99 89','34 45','74 65','35 75','37 77','55 59'],
    '\u65b9':['40 51','12 92','42 36 19','44 84 79 69'],
    '1':['13 51 59','29 89'],
    '2':['13 21 71 92 94 17 19 99'],
    '3':['12 31 71 92 94 65 45','65 96 98 79 29 18'],
    '4':['71 16 96','71 79'],
    '5':['91 21 14 64 85 96 88 69 29 18'],
    '6':['81 41 22 15 18 39 79 98 96 85 55 16'],
    '7':['11 91 49'],
    '8':['41 71 92 83 65 25 13 21 41','45 86 97 89 29 17 26 45'],
    '9':['29 69 88 95 92 81 31 12 15 36 66 95'],
    '0':['31 71 92 98 79 39 18 12 31'],
}
def brush(character,emit,bold=1):
    """emit receives a polygon in unit letter space. Slight downstroke swell."""
    for t in CHARS[character]:
        pts=[V((int(k[0])*.104-.52,int(k[1])*.104-.52)) for k in t.split()]
        for index,(a,b) in enumerate(zip(pts,pts[1:])):
            v=(b-a).normalized()
            normal=V((-v.y,v.x))
            w=bold*(.032+.018*abs(v.y))
            s=a-v*(w*.65)
            e=b+v*(w*.58)
            mid=a.lerp(b,.52)+normal*w*.06
            emit([s-normal*w,mid-normal*w*.92,e-normal*w*1.12,e+normal*w*1.03,mid+normal*w,s+normal*w*.83])

def character(c,x,y,z,w,h,m,bold=1,blade=False,depth=.006):
    """Raised timber characters on a fascia or perpendicular sign."""
    stroke=0
    def emit(pts):
        nonlocal stroke
        stroke+=1
        v=[]
        for d in (-.0007,depth+stroke*.000123):
            for p in pts:
                if blade:
                    v.append((x+d,y+w*p.x,z-h*p.y))
                else:
                    v.append((x+w*p.x,y-d,z-h*p.y))
        # Local X x page-down points toward the board.
        f=[tuple(range(6)),tuple(range(11,5,-1))]
        f.extend((i,i+6,(i+1)%6+6,(i+1)%6) for i in range(6))
        add(v,f,m)
    brush(c,emit,bold)

def sign(j,a,b):
    begin('Carved_board_%d'%j)
    c=(a+b)/2
    w=b-a
    # Minsheng General Store, Southern Hardware, Renhe Pharmacy and bicycle repair
    name=('\u6c11\u751f\u767e\u8d27','\u5357\u65b9\u4e94\u91d1','\u4ec1\u548c\u4e2d\u836f\u5e97','\u81ea\u884c\u8f66\u4fee\u7406')[j]
    col=('ivory','wine','flax','wine')[j]
    outline=('flax','jade','brass','petrol')[j]
    for i,ch in enumerate(name):
        x=c+(.69 if j<2 else .657)*(i-(len(name)-1)/2)
        Z,W,H=3.076+u(-.007,.007),u(.413,.478),u(.425,.455)
        if j==3:
            # Traces of the wider coat of cream primer around each red letter.
            character(ch,x-.003,-.189,Z+.006,W,H,'ivory',1.69,depth=.008)
            character(ch,x,-.195,Z,W,H,'wine',1.28,depth=.024)
        else:
            character(ch,x,-.192,Z,W,H,col,1.16,depth=.023)
    for s in (-1,1):
        x=c+s*(w*.5-.21)
        box(x,-.201,3.075,.038,.041,.529,TRIMS[j],.002)
        for z in (2.85,3.30):
            box(c,-.197,z,w-.46,.019,.013,outline)
            rod((x,-.214,z),(x,-.236,z),.016,'brass',8)
        x=c+s*(w*.5-.417)
        if j==3:
            # Tiny cycle mark, free of any lettering.
            for off in (-.112,.112): loop(x+off,-.209,3.017,.084,.084,.011,'petrol',20)
            for p,q in [((-.11,0),(-.046,.121)),((-.046,.121),(.061,.124)),
                        ((.061,.124),(.111,0)),((-.046,.121),(.013,0)),
                        ((.013,0),(-.111,0)),((.013,0),(.061,.124)),((.059,.12),(.066,.179)),
                        ((.066,.179),(.023,.19)),((-.098,.137),(-.031,.137))]:
                rod((x+p[0],-.21,3.017+p[1]),(x+q[0],-.21,3.017+q[1]),.009,'petrol',6)
        else:
            box(x,-.202,3.08,.185,.024,.185,outline,0,(0,.786,0))
            box(x,-.22,3.08,.139,.019,.139,TRIMS[j],0,(0,.786,0))
    if j>0:
        blade(j,(b-.54 if j==2 else a+.40))

def blade(j,x):
    name=('','\u4e94\u91d1','\u4e2d\u836f','\u4fee\u8f66')[j]  # Short shop signs
    col=('','rice','bottle_blue','oxide_red')[j]
    fg=('','wine','ivory','ivory')[j]
    z=(0,2.42,2.58,2.197)[j]
    for h in (z-.39,z+.38):
        box(x,-.079,h,.121,.183,.132,'rust',.002)
        rod((x,-.099,h),(x,-.84,h),.021,'iron',10)
    rod((x,-.089,z+.667),(x,-.752,z+.385),.017,'iron')
    blade_hardware(j,x,z)
    box(x,-.564,z,.103,.519,1.035,col,.007)
    for t in (-1,1):
        box(x,-.564,z+t*.51,.118,.547,.034,'zinc',.002)
        box(x,-.564+t*.252,z,.119,.029,1.027,'tin',.002)
        for h in (-.427,.427):
            rod((x+.061,-.564+t*.207,z+h),(x+.073,-.564+t*.207,z+h),.014,'brass')
    for i,ch in enumerate(name):
        if j==3:
            brushboard(ch,x+.052,-.562,z+.203-.406*i,.361,.357)
        else:
            character(ch,x+.052,-.561,z+.206-.417*i,.347,.368,fg,1.04,True)

def address(j,a,b):
    begin('Enamel_numbers_%d'%j)
    for i,x in enumerate((a+.213,b-.218)):
        z=2.14 if not i else 2.26
        box(x,-.061,z,.234,.028,.148,'cobalt',.003)
        for s in (-1,1):
            box(x,-.076,z+.063*s,.217,.007,.007,'rice')
            box(x+.107*s,-.076,z,.006,.007,.126,'rice')
            rod((x+s*.098,-.076,z),(x+s*.098,-.086,z),.007,'zinc',6)
        for t,ch in enumerate(str(21-j*2-i)):
            character(ch,x+(t-.5)*.078,-.077,z,.067,.099,'rice',1.5,depth=.003)


# ---- Pinned sheets and pennant

def fabric(name,x,y,z,w,h,mat,accent,phase,flag=False,hero=False):
    """Pin the top edge to a line. The gust reaches the free corners later.
    Garment, woven borders and printed symbols use the same displacement field.
    """
    slip=name=='Wash_2_0_0'
    striped=name=='Wash_3_0_0'
    air=name=='Pump_flag'
    n,m=(26,34) if air else (30,42) if flag else (67,45) if hero else (23,20)
    uv=[]
    f=[]
    mats=[]
    for j in range(m+1):
        for i in range(n+1):
            s=i/n
            t=j/m
            uv.append((s,t,0))
            if i*j:
                a=j*(n+1)+i
                f.append((a-n-2,a-1,a,a-n-1))
                if flag: border=False; mat="Air_print" if air else "Patch_print"
                elif hero: border=j in (m-1,m-3) or i in (2,n-1); mat="Flowered_cotton"
                else: border=j==m-1 or (mat=='denim' and i%4==0)
                if slip and j in (m-3,m-2): border=True; accent='denim'
                mats.append(accent if border else mat)
    # Folded hems with contrasting top stitch. The last few loose threads
    # continue through the same wind field as their attachment points.
    if flag or hero:
        def patch(a,b,c,d,m0):
            start=len(uv)
            uv.extend((a,b,c,d))
            f.append((start,start+1,start+2,start+3))
            mats.append(m0)
        for side in (0,1):
            offset=.0045/w
            s=(.016/w if not side else 1-.016/w)
            for i in range(58):
                t=i/58
                d0=.007/h
                patch((s,t,.0014),(s+offset,t,.0014),(s+offset,t+d0,.0014),(s,t+d0,.0014),
                      'flax' if flag else 'paper')
            for i in range(m):
                t=i/m
                t2=(i+1)/m
                s0=side+(.009/w if not side else -.009/w)
                patch((side,t,0),(side,t2,0),(s0,t2,-.005),(s0,t,-.005),'wine' if flag else 'paper')
        for i in range(n):
            s=i/n
            s2=(i+1)/n
            patch((s,1,0),(s2,1,0),(s2,.991,-.004),(s,.991,-.004),'wine' if flag else 'paper')
        for i in range(19 if flag else 9):
            s=(.03+.921*(i*1.6180339%1)) if flag else .984-i*.0019
            span=.008+.019*(.5+.5*sin(i*13.14))
            d=.0019/w
            for t in range(3):
                v0=1+t*(span/3)
                v1=v0+span/3
                q0=s+.005*sin(i+15*t)*t
                q1=s+.005*sin(i+15*(t+1))*(t+1)
                patch((q0,v0,.001),(q0+d,v0,.001),(q1+d*.671,v1,.001),(q1,v1,.001),
                      'flax' if flag and i%4==1 else 'wine' if flag else 'paper')
    def pose(frame):
        time=frame-phase
        v=[]
        for s,t,off in uv:
            delay=time-9*t-3*s
            gust=sum(math.exp(-((delay-peak)/10.6)**2) for peak in (28,87))
            drift=sin(time*.142-t*2.55+.75*s)
            pulse=sin(delay*.225+s*4-t*.96)
            a=sin((4 if flag else 10)*pi*s+t*(1.97+pulse*1.01)+.41*sin(9*s))
            b=sin(39*s+6*t+t*drift*1.4)
            pinfold=sin(27*s+2.6*t+1.15*sin(16*s+t*6)+.76*drift)
            fold=(.026 if flag else .064 if hero else .023)*a+.0113*b
            fold+=.024*pinfold+.012*sin(55*s+3*pulse+4*t+sin(25*s))
            if flag: fold*=.63
            # Transverse bulge & corner rotation with moderate stretch.
            dx=t**1.6*(.033+.045*drift+(.138 if flag else .242)*gust+.023*pulse)
            dy=-t*(.053+.039*drift+.068*gust)+t*(s-.5)*(.122*pulse+.081*gust)
            dz=t*t*(.024+.018*pulse+.093*gust+.018*drift)
            corner=max(0,t-.64)**2
            dz+=corner*(.33*sin(s*9+time*.24)+.27*gust*s)
            if flag: dz+=.08*max(0,2*t-1)**4*(1-abs(2*s-1))
            if air:
                dy+=.127*(s-.5)*(1-.44*t)+.061*t*sin(1.6*s+time*.183-4*t)
                dx+=.054*t*sin(.158*time-2*t+.7*s)
                dz+=.033*max(0,2*t-1)**3*(1-abs(2*s-1))
            if not hero and not flag:
                dx=dx*.66+.053*t*sin(time*.112-1.3*t+phase)
                dy*=.77
                dz=dz*.61+.049*t*(2*s-1)+.028*sin(21*s+drift)*t
                fold=.041*a+.005*b+.017*pinfold
                if slip:
                    # One corner folded down and inward past the remaining peg.
                    loose=max(0,(s-.758)/.242)**1.31
                    dx-=.142*loose*(1-.57*t)
                    dy-=.064*loose*cos(2*t+drift*.23)
                    dz-=.157*loose*(1-.59*t)+.062*s*t
                if striped:
                    fold+=.013*sin(s*27+t*3)
                    dz-=.096*(1-s)*t
                if name=='Wash_3_0_2': dz-=.117*s*t
            if hero:
                dx+=.031*sin(8*t+.36*pulse)*t
                dy-=.058*sin(pi*s)*sin(pi*t)+.023*sin(3*pi*t-.89*pulse)*t
                dz+=.071*(2*s-1)*t+.045*sin(5*s+1.4*t)*t+.022*sin(s*21+2*drift)*t
            sag=0 if flag else .035*(4*s*(1-s))
            v.append((x+w*(s-.5)+dx,y+dy+fold*t**.41-off,z-h*t+dz-sag))
        return v
    ob=mesh(name,pose(1),f,mats)
    if not flag:
        attr=ob.data.attributes.new('WEST_water','FLOAT','POINT')
        attr.data.foreach_set('value',[max(0,min(1,(t-.755+.029*sin(17*s+phase)+.026*sin(31*s))*8.2)) for s,t,d in uv])
    if flag or hero: map_uv(ob,uv,(1,1) if flag else (4.6,4.11))
    for face in ob.data.polygons: face.use_smooth=True
    cloth_keys(ob,pose)

def washing(j,a,b,h):
    floor=sum(map(len,BAYS[:j]))
    for k in range(len(BAYS[j])):
        z=base.FLOORS[k+1]
        high=h if k==len(BAYS[j])-1 else base.FLOORS[k+2]
        begin('Clothesline_%d_%d'%(j,k))
        Y=-.468
        Z=high-.686-k*.073
        for x in (a+.186,b-.186):
            rod((x,.023,Z+.084),(x,Y-.075,Z+.063),.022,'rust')
            rod((x,-.055,Z-.337),(x,Y-.034,Z+.045),.012,'tin')
        x1,x2=a+.186,b-.186
        def height(X): return Z+.065-.125*4*(X-x1)*(x2-X)/(x2-x1)**2
        pieces=[(a+.678,.481,.881,'denim','cotton'),(a+1.88,1.63,1.439,'cotton','rose'),
                (b-1.89,.312,.534,'rose','wine'),(b-1.219,.831,.89,'denim','cotton')] if j==3 else [
                    ((b-1.57 if j==2 else a+1.37),u(.45,1.045),u(.64,1.13),pick(['rose','denim','paper']),'cotton')]
        last=x1
        for i,(x,w,H,m,m2) in enumerate(pieces[:LAUNDRY[floor+k]]):
            left,right=x-w/2,x+w/2
            Zc=height(x)
            line((last,Y,height(last) if last==x1 else lastZ),(left,Y,Zc),.033,.007,'flax',8)
            line((left,Y,Zc),(right,Y,Zc),.035,.008,'flax')
            lastZ=Zc
            if j==3 and i==3:
                workshirt(x,Y,Zc-.035)
                last=right
                continue
            for s in (-1,1):
                xx=x+s*(w/2-.023)
                if j==2 and k==0 and s>0:
                    xx=x+.258*w
                    box(xx-.029,Y,Zc-.016,.016,.031,.085,'oak',0,(.12,-.31,0))
                box(xx,Y,Zc,.021,.03,.098,pick(['oak','flax','jade','wine']),0,(0,u(-.19,.19),0))
                rod((xx,Y-.022,Zc+.004),(xx,Y+.023,Zc+.004),.012,'tin',6)
            fabric('Wash_%d_%d_%d'%(j,k,i),x,Y,Zc,w,H,m,m2,u(-6,7),hero=j==3 and i==1)
            last=right
        line((last,Y,lastZ),(x2,Y,height(x2)),.037,.007,'flax',9)
        if j==3: clippings(a,b,Y,height(b-.584)-.031)

def pennant():
    begin('Rag_fixing')
    x,y,z=PENNANT_TOP
    rod((x+.517,-.04,z+.11),(x+.034,y,z+.047),.019,'rust')
    rod((x+.517,-.011,z+.393),(x+.026,y,z+.047),.011,'iron')
    rod((x-.273,y,z+.042),(x+.245,y,z+.042),.014,'oak')
    for t in (-.171,0,.171):
        box(x+t,y,z+.014,.043,.027,.083,'red',.002)
    fabric('Puncture_flag',x,y,z,.397,1.106,'red','mustard',-1.36,True)


# ---- Turned parts, tool kit and folding gates

def profile(x,y,z,stops,mat,n=20,cap=True):
    """Turned hardware, glass and die-pressed tins. Profile = (radius, elevation)."""
    v=[]
    f=[]
    for k,(r,h) in enumerate(stops):
        for i in range(n):
            theta=tau*i/n
            v.append((x+r*cos(theta),y+r*sin(theta),z+h))
            if k:
                a=k*n+i
                b=k*n+(i+1)%n
                f.append((a-n,b-n,b,a))
    if cap:
        f.extend([tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))])
    add(v,f,mat,smooth=len(f)-(2 if cap else 0))

def head(x,y,z,r,m='zinc',slot=False):
    rod((x,y+.002,z),(x,y-.006,z),r,m,10 if slot else 6,.82*r)
    if slot:
        box(x,y-.0062,z,r*1.37,.001,r*.194,'coal',0,(0,u(-2,2),0))

def tongs(x,y,z,L,angle,kind):
    # Local coordinates start at the bolt and point downwards.
    def P(a,b,d=0): return (x+a*cos(angle)+b*sin(angle),y+d,z-b*cos(angle)+a*sin(angle))
    M=pick(['tin','chrome','zinc'])
    grip=pick(['jade','wine','red','oak','rubber','mustard'])
    for s in (-1,1):
        dy=s*.004
        rod(P(s*.056*L,-.30*L,dy),P(-s*.071*L,.197*L,dy),.009,M,7,.0125)
        rod(P(-s*.071*L,.19*L,dy),P(-s*.123*L,.42*L,dy),.0125,grip,10,.014)
        rod(P(-s*.123*L,.42*L,dy),P(-s*.162*L,.652*L,dy),.014,grip,10,.012)
        rod(P(s*.056*L,-.30*L,dy),P(s*.019*L,-(.366 if kind else .48)*L,dy),.01,M,7,.005)
    rod(P(0,0,.019),P(0,0,-.019),.016,'iron',12)
    head(*P(0,0,-.021),.009,'chrome')

def spanner(x,y,z,L,angle,color):
    def P(a,b,d=0): return (x+a*cos(angle)+b*sin(angle),y+d,z-b*cos(angle)+a*sin(angle))
    # Forged open jaw below, ring end above.
    r=L*.066
    loop(x,y,z,r,r,r*.343,color,16,6)
    box(*P(0,.46*L),L*.088,.009,.812*L,color,.0012,(0,-angle,0))
    box(*P(0,.435*L,-.00475),L*.036,.001,.584*L,'tin',0,(0,-angle,0))
    for s in (-1,1):
        rod(P(0,.831*L),P(s*r*1.24,.887*L),.036*L,color,6,.046*L)
        rod(P(s*r*1.24,.887*L),P(s*r*1.32,.997*L),.046*L,color,6,.018*L)
    for t in range(5):
        box(*P(0,L*(.54+.032*t),-.0058),.006,.001,.002,'chrome',0,(0,-angle,0))

def tool(x,y,z,kind,L,angle):
    """Individual hook, shadow and a slightly unsorted tool."""
    def P(b,d=0): return (x+b*sin(angle),y+d,z-b*cos(angle))
    M=pick(['zinc','chrome','tin'])
    grip=pick(['wood','red','mustard','oak','jade','rubber'])
    rod((x,y+.073,z),(x,y-.023,z),.005,'iron')
    rod((x,y-.023,z),(x+.002,y-.026,z+.015),.005,'zinc')
    if kind==0:
        spanner(x,y,z,L,angle,M)
    elif kind in (1,2):
        tongs(*P(L*.342),L,angle,kind==1)
    elif kind==3:
        # pein hammer
        box(x,y,z+.014,L*.362,.031,.039,M,.003,(0,-angle,0))
        rod((x-L*.21,y,z+.014),(x-L*.132,y,z+.014),.021,'iron',8,.016)
        rod(P(-.007),P(L-.02),.013,'oak',10,.018)
        rod(P(L*.70),P(L*.988),.017,grip,10,.02)
        rod(P(L*.988),P(L),.021,'rubber',10)
    elif kind in (4,5):
        # Handle, ferrule, shaft, and blade
        rod(P(-.006),P(L*.09),.013,grip,9,.019)
        rod(P(L*.086),P(L*.412),.019,grip,9,.013)
        for t in (.142,.174,.342,.366):
            rod(P(L*t),P(L*t+.003),.0187,'rubber' if t>.22 else 'brass',9)
        rod(P(L*.397),P(L*.472),.014,M,9)
        rod(P(L*.466),P(L),.0038,'chrome',8)
        if kind==4:
            box(*P(L*.746),.018,.009,L*.392,'iron',0,(0,-angle,0))
        else:
            box(*P(L*.981),.009,.002,L*.063,'iron',0,(0,-angle,0))
    elif kind==6:
        # Hex keys on a key ring.
        loop(x,y,z-.021,.026,.026,.003,M,18,5)
        for i in range(6):
            l=L*(.76-.073*i)
            dx=(i-2.5)*.009
            y1=y-.004*i
            path([(x+dx,y1,z-.043),(x+dx*1.5,y1,z-.042-l),(x+dx*1.5+.031,y1,z-.042-l)],.0055-.00045*i,'chrome')
    elif kind==7:
        # thin side cutters
        loop(x,y,z-.023,.021,.027,.006,grip,14,5)
        loop(x+.041,y,z-.019,.016,.028,.006,grip,14,5)
        for t in (-1,1):
            rod((x+.02+t*.019,y+.004*t,z-.044),(x+.018-t*.012,y+.004*t,z-L),.006,'chrome',6,.002)
        head(x+.02,y-.006,z-.127,.009)
    else:
        # Tire irons on tacks.
        box(*P(.46*L),.021,.008,.924*L,M,.001,(0,-angle,0))
        rod(P(.92*L),P(L,-.016),.008,M,6,.011)

def chainring(x,y,z,r,m):
    """Unused cottered chainwheel on a nail."""
    loop(x,y,z,r,r,r*.066,m,46,6)
    loop(x,y,z,r*.258,r*.258,r*.061,m,24,5)
    for t in range(5):
        a=t*tau/5
        p=lambda b:(x+b*cos(a),y,z+b*sin(a))
        rod(p(.237*r),p(.991*r),r*.081,m,6,r*.057)
        head(*p(.771*r),r*.052,'brass')
    for t in range(36):
        a=t*tau/36
        box(x+r*cos(a)*1.083,y,z+r*sin(a)*1.083,.014,.007,.009,m,0,(0,-a,0))

def pegboard():
    begin('Workshop_tools')
    x=-5.15
    for t in range(19):
        X=x+(t-9)*.139
        box(X,.481,1.781,.136,.029,1.068,pick(['walnut','woodgrain','woodgrain','cabinet','walnut']),.0014)
        for z in (1.40,2.248):
            head(X,.465,z,.009,'tin',True)
    for zz in (1.839,2.185):
        box(x,.445,zz,2.598,.042,.076,'bench',.002)
        for dx in (-1.236,-.625,.065,.603,1.24):
            head(x+dx,.422,zz,.013,'zinc',True)
    for k,n in enumerate(TOOLS):
        # Two crowded rows on the backboard, overflow on the lattice.
        if k==2:
            box(-6.962,-.169,1.719,1.451,.076,.109,'oak',.003)
            for dx in (-.61,0,.61):
                head(-6.962+dx,-.213,1.719,.015,'iron',True)
        for i in range(n):
            X=(-6.347+i*.149 if k!=2 else -7.58+i*.141)+u(-.018,.019)
            z=(2.186,1.84,1.726)[k]+u(-.021,.012)
            y=(.368,.344,-.265)[k]+u(-.014,.013)
            a=u(-.102,.136) if i%7 else u(-.261,.284)
            kind=([3,8,1,0,0,0,0,0,2,6,3,1],[5,5,5,4,5,3,6,7,0,0,4,8],[0,7,5,5,5,8,8,4,1,3])[k][i]
            L=u(.19,.309) if k!=2 else u(.204,.393)
            if k==0 and kind==0: L=.336-.024*(i-2)
            tool(X,y,z,kind,L,a)
    for X,z,r in ((-4.34,2.032,.129),(-4.065,1.947,.094),(-4.256,1.670,.086)):
        rod((X,.479,z+r),(X,.29,z+r),.012,'iron')
        chainring(X,.341,z,r,'zinc')
    for k in range(3):
        y=.36-.032*k
        loop(-5.97+k*.059,y,1.715,.074,.189,.006,'rubber',24)
        rod((-5.97+k*.059,.49,1.911),(-5.97+k*.059,.231,1.911),.008,'tin')

def gate(j,a,b):
    begin('Sliding_gate_%d'%j)
    c=(a+b)/2
    w=b-a
    for z in (S+.014,2.267):
        box(c,-.053,z,w-.684,.131,.042,'iron',.003)
        box(c,-.095,z+.022,w-.684,.044,.019,'zinc',.002)
    for side,num in zip((-1,1),GATE_BARS[j]):
        xx=[]
        for i in range(num):
            x=c+side*(w*.5-.39-.089*i)+u(-.005,.005)
            xx.append(x)
            y=-.063+u(-.008,.008)
            m=pick(['iron_gate','iron_gate','tin','iron_gate','rust','iron']) if j==3 else TRIMS[j]
            # Bent sections and replaced shoes.
            if i==4+j and side<0:
                y-=.022
            box(x,y,1.219,.033,.072,2.034,m,.0015,(0,u(-.004,.004),0))
            box(x,y-.032,1.219,.011,.019,2.024,'iron')
            box(x,y,.286,.038,.079,.146,'rust')
            if j<2: continue
            for z in (.519,1.187,1.985):
                head(x,y-.061,z,.012,'zinc')
        for z in (.519,1.187,1.985):
            for i in range(0,num-2,2):
                x=(xx[i]+xx[i+2])/2
                dx=abs(xx[i]-xx[i+2])
                for t in (-1,1):
                    if j==3 and ((side<0 and (i,z,t) in ((2,1.985,1),(6,1.187,1),(8,1.985,1)))
                                 or (side>0 and (i,z,t)==(0,1.985,1))):
                        continue
                    ang=t*math.atan2(dx,.355)
                    box(x,-.111+t*.007,z,.021,.011,.432,'rust' if i==4 else 'tin',0,(0,ang,0))
                if j>=2:
                    for p in (-1,1):
                        for t in (-1,1):
                            head(x+p*dx/2,-.128,z+t*.178,.011,'iron')
        x=xx[-1]
        box(x,-.082,1.221,.061,.117,2.072,'tin',.002)
        box(x,-.147,1.182,.059,.022,.212,'rust',.002)
        path([(x,-.149,1.1),(x,-.206,1.12),(x,-.206,1.244),(x,-.149,1.263)],.009,'zinc')
        box(x-side*.041,-.146,1.035,.102,.021,.048,'iron',.002)
        head(x,-.162,1.033,.017,'brass',True)

def bench():
    begin('Workshop_bench')
    x=-5.15
    # Frame, rubbed front lip and old drawer fronts.
    for q in (-1.281,-.42,.423,1.274):
        box(x+q,-.076,.672,.083,.091,.977,'bench',.003)
        box(x+q,-.077,.226,.094,.099,.091,'rust',.002)
        head(x+q,-.123,1.141,.014,'zinc',True)
    for z in (.33,.78,1.149):
        box(x,-.101,z,2.685,.049,.045,'oak',.002)
    box(x,-.133,1.211,2.736,.024,.039,'iron',.002)
    for i in range(13):
        head(x-1.312+i*.219,-.146,1.207,.009,'zinc',True)
    for q in (-.85,0,.852):
        for t in range(2):
            h=.94+t*.18
            offset=.102 if q==0 and t else u(.001,.018)
            Y=-.113-offset
            box(x+q,Y+offset*.5,h-.049,.745,.039+offset,.166,'cabinet' if q!=0 else 'verdigris',.002)
            box(x+q,Y-.021,h-.055,.138,.024,.052,'tin',.002)
            box(x+q,Y-.033,h-.062,.093,.013,.023,'coal')
            for i in range(17):
                a=sin(.357*i*i+.43*q)*.049
                box(x+q+a,Y-.033,h-.038,.008,.002,.003,'zinc',0,(0,sin(i)*.45,0))
            for dx in (-.056,.056):
                head(x+q+dx,Y-.036,h-.055,.006,'zinc')
            box(x+q-.25,Y-.021,h-.03,.111,.004,.041,'paper',0,(0,u(-.059,.083),0))
            tag={-.85:('6','4'),0:('13','21'),.852:('28','36')}[q][t]
            ink(tag,x+q-.25,Y-.024,h-.029,.03,'wood')
        for t in range(6):
            X=x+q+(t-2.5)*.117
            box(X,-.106,.555,.112,.041,.396,'cabinet' if t!=2 else 'verdigris',.001)
    # Metal edge scuffs, nail damage and scratches.
    for i in range(96):
        X=x+u(-1.32,1.32)
        box(X,-.145,1.212+u(-.016,.016),u(.005,.063),.001,u(.0008,.004),
            pick(['oak','zinc','rust']),0,(0,u(-.058,.055),0))


# ---- Street services, wall papers and rising damp

def paper_scrap(x,y,z,w,h,m,torn=True,marks=True,sideways=False):
    """Uneven wheat-pasted sheets with top and bottom remnants, loose tabs and ink."""
    angle=u(-.153,.139)
    def pos(a,b,depth=0):
        X=a*cos(angle)-b*sin(angle)
        Z=b*cos(angle)+a*sin(angle)
        return (x+depth,y+X,z+Z) if sideways else (x+X,y-depth,z+Z)
    tear=u(.11,.48)
    n=19
    vs=[]
    fs=[]
    for i in range(n+1):
        a=i/n
        top=h*(.5+u(-.012,.01))
        drop=(tear*(1-a)**1.66+u(-.03,.108)) if torn else 0
        vs.extend([pos(w*(a-.5),top,.0007),pos(w*(a-.5),h*(-.5+drop),.0008+(.009*sin(pi*a*4)**2 if torn else 0))])
        if i:
            k=i*2
            fs.append((k-2,k-1,k+1,k))
    add(vs,fs,m)
    if not marks: return
    def rect(a,b,w0,h0,c):
        v=[pos(a+w0*i,b+h0*j,.0075-.01*b/h) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        add(v,[(0,1,2,3)],c)
    rect(0,.346*h,w*.356,h*.039,'wine' if m!='red' else 'ivory')
    for i in range(5):
        for j in range(R.randint(3,7)):
            if j>=3 and i==0 and torn: continue
            rect((i-2)*w*.157,(.221-j*.084)*h,w*u(.025,.051),h*u(.009,.031),'coal' if m!='red' else 'rubber')
    if R.random()<.7:
        rect(.26*w,-.285*h,.081*w,.056*h,'red' if m!='red' else 'flax')

def damp(x,y,z,w,h,m,sideways=False):
    # Wicking patch with fingers of run-off; dense at the seam.
    for i in range(7):
        dx=u(-.38,.38)*w
        r=u(.027,.137)*w
        length=h*u(.27,1)
        v=[]
        f=[]
        for j in range(11):
            t=j/10
            rj=r*(1-t**1.27)*u(.54,1.28)
            dx+=u(-.27,.27)*r
            for side in (-1,1):
                offset=dx+rj*side
                Z=z-t*length
                v.append((x+.0002*i,y+offset,Z) if sideways else (x+offset,y-.0002*i,Z))
            q=j*2
            if j: f.append((q-2,q,q+1,q-1))
        add(v,f,m)

def piers(j,a,b,h):
    begin('Piers_%d'%j)
    for s,x in ((1,a+.179),(-1,b-.179)):
        # Replacement facing on the lower metre
        tile=('sea','clay','rice','sea')[j]
        box(x,-.019,.651,.344,.043,1.07,'cement',.003)
        for k in range(9):
            for i in range(3):
                if (i,k) in [(1,j+1),(0 if s<0 else 2,j+3)]: continue
                X=x+(i-1)*.111
                z=.192+k*.116
                m=tile if R.random()>.13 else pick(['soot','clay','rice','bottle'])
                box(X,-.043+u(-.001,.001),z,.107,.021,.111,m,0,(0,u(-.02,.024),0))
                if k==7:
                    box(X,-.057,z,.066,.01,.066,'sea' if j==2 else 'rice',0,(0,pi/4,0))
                    box(X,-.063,z,.024,.008,.024,'cobalt')
        for z,m in ((1.162,'rice'),(1.199,TRIMS[j]),(.147,'soot')):
            box(x,-.034,z,.35,.091,.04,m,.003)
        # Post shadows, mortar repair, overpainted rectangles, scraps and water.
        box(x,-.003,1.41,.278,.012,.328,'patch',0,(0,u(-.032,.04),0))
        box(x,-.005,1.801,.267,.017,.341,'oat' if j%2 else 'smoke',0,(0,u(-.05,.05),0))
        for t in range(NOTICES_PER_HOUSE//2):
            z=(1.444,1.74,1.958)[t]+u(-.054,.059)
            paper_scrap(x+u(-.041,.032),-.017-.006*t,z,u(.126,.19),u(.208,.297),
                        pick(['paper','paper','red','rose','cotton']),t!=0)
        for z in (2.748,3.398,h-.39):
            damp(x,-.002,z,.183,u(.28,.81),'cement' if z>3.5 else 'patch')
        if j>=2:
            for i in range(33):
                X=x+u(-.145,.145)
                z=u(1.23,2.703)
                box(X,-.004,z,u(.002,.034),.01,u(.003,.008),pick(['lime','soot','patch']),0,(0,u(-.45,.44),0))

def drainage(j,a,b,h):
    begin('Drainage_%d'%j)
    for s,X in ((1,a+.067),(-1,b-.069)):
        r=.045 if s==1 else .036
        y=-.102
        m=pick(['iron','tin','tin','rust','jade'])
        cyl(X,y,.327,r,h-.634,m,16)
        cyl(X,y,h-.355,r+.009,.127,'rust',14,.063)
        cyl(X,y,h-.229,.064,.03,'iron',14)
        # Interrupted coupling bands & lagged clips
        for i in range(6):
            z=.467+(h-.963)*i/5
            joint=m if i!=2 else 'rust'
            cyl(X,y,z,r+.011,.072,joint)
            cyl(X,y,z+.066,r+.014,.009,'tin')
            box(X,-.063,z+.036,.094,.139,.037,joint)
            box(X,y-r-.009,z+.021,.116,.014,.023,'iron',.001)
            for q in (-1,1):
                head(X+q*.047,y-r-.017,z+.021,.008,'zinc')
        rod((X,y,.349),(X,-.221,.226),r,'iron',14)
        rod((X,-.209,.237),(X,-.26,.181),r+.007,'rust',14)
        rod((X,-.26,.181),(X,-.267,.174),r*.841,'coal',14)

def service(j,a,b,h):
    begin('Service_%d'%j)
    # Glazed porcelain isolators set into a steel channel.
    xs=[a+.22,(a+b)*.5+u(-.413,.24),b-.221]
    lineZ=3.378
    for x in xs:
        box(x,-.197,lineZ,.053,.43,.038,'iron')
        for i in range(3):
            y=-.256-.068*i
            cyl(x,y,lineZ,.014,.087,'iron',6)
            for z in (.029,.062):
                cyl(x,y,lineZ+z,.03,.019,'rice',9,.021)
    for i in range(3):
        y=-.256-.068*i
        for X,Y in zip(xs,xs[1:]):
            # Run over the fascia then drop into the fuse box.
            line((X,y,lineZ+.055),(Y,y,lineZ+.055),u(.055,.154),.006+.002*i,'rubber')
    x=a+.229
    for i in range(3):
        X=x+.043*i-.044
        path([(X,-.138,1.979),(X,-.138,2.59+i*.036),
              (X,-.221,2.733),(X,-.23,3.331),(X,-.26-.061*i,3.419)],.012,'tin')
    for z in (2.206,2.609):
        box(x,-.149,z,.166,.024,.023,'iron')
    box(x,-.098,1.87,.221,.16,.389,'tin',.004)
    box(x,-.189,1.886,.203,.037,.301,'petrol',.003)
    box(x,-.211,1.927,.121,.013,.103,'rubber')
    box(x,-.223,1.931,.092,.009,.068,'rice')
    for t in range(5):
        box(x+(t-2)*.015,-.231,1.941,.009,.009,.028,'iron')
    for t in range(4):
        box(x,-.216,1.769+t*.019,.145,.021,.008,'iron')
    path([(x+.014,-.131,1.713),(x+.024,-.162,1.471),(x+.108,-.18,1.37),
          (x+.127,-.172,1.383),(x+.135,-.131,1.55),(x+.079,-.126,1.8)],.008,'rubber')
    # Worn junction under the eaves and slack service drop.
    for k in range(len(BAYS[j])):
        roof_z=h if k==len(BAYS[j])-1 else base.FLOORS[k+2]
        Z=roof_z-.396
        box(b-.207,-.044,Z,.185,.112,.19,'tin',.004)
        for h0 in (-.059,0,.055):
            box(b-.203,-.113,Z+h0,.163,.033,.022,'iron')
        line((a+.19,-.112,Z+.1),(b-.137,-.112,Z),.158,.009,'rubber',23)
        line((b-.193,-.113,Z),(b-.119,-.129,Z-.52),.218,.007,'rubber')
        for i in range(2):
            loop(b-.171,-.156-i*.018,Z-.213,.102,.202,.007,'rubber',18,5,.37)

def utility(j,a,b,h):
    piers(j,a,b,h)
    drainage(j,a,b,h)
    service(j,a,b,h)
    if j in (0,1): canopy(a+.47,b-.49,-.17,2.79,.664,'rust' if j==1 else 'tin')


# ---- Shelves and pharmacy

def container(x,y,z,w,h,style,c,label,distant=False):
    r=w*.5
    n=8 if distant else 14
    lid=pick(['brass','tin','rust','wine','rubber'])
    if style==0:
        # Cylindrical cream and biscuit tins.
        cyl(x,y,z,r,h,c,n)
        cyl(x,y,z+h*.903,r*1.034,h*.113,lid,n)
        cyl(x,y,z+.002,r*1.023,.007,'zinc',n)
        cyl(x,y,z+h*.19,r*1.005,h*.443,label,n)
        if not distant:
            cyl(x,y,z+h*.263,r*1.014,.007,'wine',n)
            cyl(x,y,z+h*.52,r*1.017,.006,'wine',n)
    elif style==1:
        # Refilled amber medicine and lubricant bottles.
        profile(x,y,z,[(r*.81,0),(r,.01),(r,h*.636),(r*.875,h*.70),(r*.39,h*.765),
                       (r*.37,h*.922)],c,n)
        cyl(x,y,z+h*.918,r*.498,h*.091,lid,n)
        cyl(x,y,z+h*.144,r*1.003,h*.398,label,n)
    elif style==2:
        # Vinegar jar silhouette, dark or crackle white porcelain.
        profile(x,y,z,[(r*.77,0),(r*.76,h*.08),(r*.934,h*.236),(r,h*.69),
                       (r*.89,h*.82),(r*.681,h*.882),(r*.702,h*.925)],c,n)
        cyl(x,y,z+h*.907,r*.757,h*.075,lid,n)
        cyl(x,y,z+h*.981,r*.227,h*.083,lid,n)
        box(x,y-r*.976,z+h*.55,r*1.043,.007,h*.32,label,0,(0,u(-.094,.117),0))
    else:
        # Paper-wrapped packet tied with twine.
        tilt=u(-.177,.177)
        box(x,y,z+h*.5,w,w*.859,h,c,0,(0,0,tilt))
        box(x,y,z+h*.445,w+.007,w*.859+.006,.019,label,0,(0,0,tilt))
        box(x,y,z+h*.5,.008,w*.859+.008,h+.004,'flax',0,(0,0,tilt))
        return
    if not distant:
        for i in (-1,0,1):
            box(x+r*.19*i,y-r*1.021,z+h*(.54 if style==2 else .368),r*.108,.005,h*u(.073,.163),
                'wine' if i==0 else 'iron',0,(0,u(-.21,.12),0))

def shoprack(x,y,z,w,steps,j,distant=False):
    """Narrow timber and angle iron fixtures stocked in slightly uneven runs."""
    begin('Stock_%d'%j)
    m=TRIMS[j]
    h=steps*.349
    for s in (-1,1):
        for t in (-1,1):
            box(x+s*(w/2-.023),y+t*.153,z+h*.5,.046,.043,h,m)
    for i in range(steps):
        Z=z+i*.349+.024
        box(x,y,Z,w,.348,.033,'oak',.002 if not distant else 0)
        box(x,y-.178,Z+.018,w,.022,.025,m)
        style=pick([0,1,2,3]) if j!=3 else (0,3,1,0,3,1)[i]
        n=round((w-.093)/.153)
        for t in range(n):
            W=(w-.09)/n
            X=x+(t-(n-1)/2)*W+u(-.011,.011)
            if t==n-2 and i%3==0: continue
            k=style if R.random()>.286 else pick([1,0,2])
            color=pick([('wine','red','jade','tin','mustard'),('bottle','wood','bottle','wine','glass'),
                        ('rice','cobalt','sea','wood'),('paper','flax','oak')][k])
            H=u(.139,.291) if k!=1 else u(.23,.29)
            container(X,y+u(-.061,.028),Z+.015,W*u(.56,.89),H,k,color,pick(['rice','paper','rose','oat']),distant)
    box(x,y,z+h,w+.018,.38,.033,'wood')

def pharmacy():
    a,b,h,d=ROW[2]
    begin('Herbal_drawers')
    # High dark chest, red medicine labels, small brass drop pulls.
    x,y=-10.38,.691
    nx,nz=DRAWERS
    W,H=nx*.29,nz*.208
    Z=.645
    box(x,y+.262,S+(Z+H-S)/2,W+.108,.518,Z+H-S,'wood',.006)
    for s in (-1,1):
        box(x+s*(W*.5+.024),y,Z+H/2,.049,.172,H+.023,'wine',.004)
        box(x,y,Z+H*(s+1)/2,W+.16,.157,.056,'oak',.003)
    for i in range(nx):
        for t in range(nz):
            a=x+(i-(nx-1)/2)*.29
            z=Z+(t+.5)*.208
            ext=.127 if (i,t) in ((5,3),(8,4),(6,1)) else u(.004,.029)
            ext={(3,5):.089,(7,4):.102,(5,6):.067}.get((i,t),ext)
            Y=y-ext
            material_key='toffee' if R.random()<.17 else 'woodgrain'
            slip=pick(['paper','flax','paper','rose'])
            if (i,t)==(6,5):
                box(a,y-.018,z,.281,.036,.192,'rubber')
                box(a,y-.05,z-.087,.283,.069,.016,'oak')
                for side in (-1,1): box(a+side*.134,y-.052,z,.013,.061,.18,'walnut')
                continue
            if (i,t) in ((4,6),(7,3),(8,4)): material_key='oak'
            box(a,Y+ext*.5,z,.282,.083+ext,.195,material_key,.003)
            box(a,Y-.052,z+.037,.146,.012,.072,slip,0,(0,.116*sin(i*10+t*13),0))
            if ext>.05:
                box(a,Y-.044,z+.086,.28,.013,.013,'oak')
                for side in (-1,1):
                    box(a+side*.119,Y-.044,z,.012,.009,.177,'flax')
                    head(a+side*.119,Y-.053,z+.054,.008,'rust')
            ink(LABELS[(i*7+t)%len(LABELS)],a,Y-.059,z+.037,.05,'wood')
            rod((a,Y-.044,z-.023),(a,Y-.081,z-.023),.019,'brass')
            loop(a,Y-.083,z-.049,.029,.028,.005,'brass',12,5)
    for t in range(11):
        container(x+(t-5)*.247,y+.183+u(-.062,.065),Z+H+.024,.171,u(.219,.351),2,pick(['rice','wood','clay']),'paper')
    box(x-.31,.104,.585,2.413,.56,.82,'wood',.008)
    box(x-.31,.109,1.024,2.52,.66,.084,'oak',.005)
    new_pharmacy()
    shoprack(-12.24,.478,S,.726,6,2,True)
    shoprack(-8.77,.634,S,.61,6,2)
    # Reeded green clerestory with a few transmitted lights & fretwork.
    begin('Apothecary_glass')
    c=(ROW[2][0]+b)*.5
    for t in range(SHOPS_TRANSOM_PANES):
        W=(b-ROW[2][0]-.72)/SHOPS_TRANSOM_PANES
        X=c+(t-5.5)*W
        box(X,-.019,2.523,W-.031,.018,.354,'mint' if t in (5,6,8) else 'bottle')
        for q in (-1,1):
            box(X,-.039,2.524,.018,.023,.432,'wood',0,(0,.629*q,0))
        for i in range(5):
            box(X+(i-2)*.052,-.03,2.523,.006,.009,.346,'sea')
        box(X,-.055,2.524,.072,.022,.072,'brass',0,(0,.785,0))

def shops():
    for j in range(2):
        a,b,h,d=ROW[j]
        for x in (a+1.39,b-1.47):
            shoprack(x,u(.61,.99),S,1.778,5,j,True)
    pharmacy()
    shoprack(-7.163,.56,S,1.063,6,3)
    shoprack(-6.17,1.813,S,1.78,5,3,True)


# ---- Tools on the worktop

def vice(x,y,z):
    """Cast-iron swivel vice. Front jaw on a sliding beam, tommy bar and lock lug."""
    begin('Swivel_vice')
    m='wine'
    profile(x,y,z,[(.102,0),(.112,.004),(.107,.014),(.09,.018),(.086,.032),(.079,.036),
                   (.071,.038),(.064,.063),(.048,.071)],m,28)
    for i in range(4):
        a=i*pi/2+.33
        X=x+.094*cos(a)
        Y=y+.094*sin(a)
        cyl(X,Y,z,.021,.012,m)
        cyl(X,Y,z+.011,.015,.004,'iron')
        cyl(X,Y,z+.015,.011,.013,'zinc',6)
        cyl(X,Y,z+.028,.006,.004,'iron')
    cyl(x,y,z+.036,.082,.011,'iron',24)
    box(x,y-.025,z+.091,.113,.221,.079,m,.005)
    box(x,y-.021,z+.100,.119,.226,.028,'rust',.003)
    rod((x,y+.128,z+.085),(x,y-.109,z+.085),.039,m,18)
    box(x,y+.089,z+.127,.103,.071,.031,'tin',.003)
    box(x,y-.125,z+.089,.068,.204,.05,'zinc',.002)
    # Fixed and moving jaws with replaceable toothed inserts
    for side,Y in ((1,y-.072),(-1,y-.166)):
        box(x,Y,z+.144,.123,.059,.106,m,.005)
        box(x,Y,z+.18,.155,.063,.049,m,.003)
        box(x,Y-side*.029,z+.193,.153,.017,.032,'zinc',.001)
        for i in range(14):
            box(x+(i-6.5)*.0104,Y-side*.038,z+.193,.003,.004,.031,'iron')
        for t in (-1,1):
            head(x+t*.047,Y-.034,z+.18,.008,'iron',True)
        rod((x,Y-.029,z+.139),(x,Y+.036,z+.139),.037,m,16)
    rod((x,y-.169,z+.091),(x,y-.251,z+.091),.023,'iron',14)
    rod((x,y-.24,z+.091),(x,y-.271,z+.091),.029,'chrome',16,.026)
    rod((x,y-.27,z+.091),(x,y-.283,z+.091),.021,'tin',8)
    origin=V((x,y-.255,z+.091))
    vec=V((.534,0,.846))
    rod(origin-vec*.164,origin+vec*.088,.007,'chrome',10)
    for t in (-.167,.089):
        rod(origin+vec*(t-.008),origin+vec*(t+.008),.015,'tin',12)
    # Piece of bent tubing held between the jaws
    path([(x-.146,y-.117,z+.172),(x+.034,y-.117,z+.17),(x+.112,y-.117,z+.213),
          (x+.154,y-.114,z+.274)],.009,'brass',10)
    for i in range(9):
        box(x+u(-.06,.06),y-.198,z+u(.168,.202),u(.006,.022),.001,.003,'tin',0,(0,u(-.4,.41),0))

def oilcan(x,y,z):
    begin('Oil_can')
    # Squat pressed oiler with a knurled plunger and curved brass spout
    profile(x,y,z,[(.059,0),(.069,.005),(.07,.02),(.067,.075),(.059,.092),
                   (.036,.11),(.022,.113)],'red',24)
    for h,r in ((.005,.072),(.085,.064),(.114,.028)):
        cyl(x,y,z+h,r,.006,'tin',24)
    cyl(x,y,z+.119,.026,.026,'brass',12)
    cyl(x,y,z+.145,.014,.029,'zinc',14)
    cyl(x,y,z+.173,.022,.007,'iron',16)
    path([(x-.018,y,z+.136),(x-.058,y,z+.149),(x-.122,y+.01,z+.234),
          (x-.154,y+.007,z+.273),(x-.177,y,z+.29)],.006,'brass',9)
    rod((x-.174,y,z+.287),(x-.189,y,z+.297),.008,'zinc',10,.005)
    path([(x+.019,y,z+.127),(x+.089,y,z+.132),(x+.102,y,z+.115),(x+.09,y,z+.059),
          (x+.067,y,z+.031)],.008,'rust',8)
    cyl(x,y,z+.032,.07,.022,'flax',24)
    for t in range(8):
        a=t*tau/8
        cyl(x+.026*cos(a),y+.026*sin(a),z+.121,.00264,.019,'tin',6)

def screwdrivers(x,y,z,n):
    begin('Salvaged_tin')
    r=.081
    profile(x,y,z,[(r-.003,0),(r,.006),(r,.147),(r+.003,.154),(r,.157),(r-.005,.154),
                   (r-.005,.116)],'tin')
    cyl(x,y,z+.009,r+.001,.112,'ivory',20)
    cyl(x,y,z+.021,r+.002,.077,'red',20)
    for t in range(3):
        cyl(x,y,z+.026+t*.004,r+.003,.0015,'flax',20)
    for i in range(n):
        a=tau*i/n+u(-.16,.17)
        bottom=V((x,y,z+.078))
        axis=V((cos(a),sin(a),0))
        top=bottom+axis*r*u(.58,1.27)+V((0,0,u(.132,.307)))
        direction=(top-bottom).normalized()
        rod(bottom,top,.005,'zinc',7)
        if i%3:
            m=pick(['mustard','jade','wine','rubber','wood','red'])
            rod(top-direction*.08,top-direction*.013,.015,m,10,.019)
            rod(top-direction*.016,top,.019,m,10,.014)
            rod(top-direction*.091,top-direction*.08,.013,'brass',10)
            rod(top-direction*.056,top-direction*.051,.017,'iron',10)
        else:
            rod(top-direction*.087,top,.008,'wood',8,.011)
    loop(x,y-.083,z+.068,.023,.019,.004,'ivory',14,5)

def binbox(x,y,z,w,d,h,col,count,number):
    # Open angle-steel trays made from cut off tins. Mount paper labels off-square.
    box(x,y,z+.004,w,d,.01,col)
    for s in (-1,1):
        box(x+s*w*.5,y,z+h*.5,.009,d,h,col,.001)
        box(x,y+s*d*.5,z+h*.5,w,.009,h,col,.001)
        box(x,y+s*d*.5,z+h,w+.02,.015,.01,'tin')
    X=x+u(-.038,.029)
    box(X,y-d*.5-.006,z+.51*h,w*.51,.005,h*.478,'paper',0,(0,u(-.084,.102),0))
    ink(number,X,y-d*.5-.009,z+.52*h,min(h*.33,w*.175),'wine')
    for i in range(count):
        X=x+u(-.37,.37)*w
        Y=y+u(-.31,.31)*d
        L=u(.02,.105)
        m=pick(['tin','zinc','iron','brass','rust'])
        p=(X,Y,z+.017)
        t=V((X+u(-.02,.02),Y+u(-.023,.028),z+h+L*.61))
        rod(p,t,.007,m,6)
        rod(t,t+V((.001,.002,.011)),u(.011,.019),'chrome',6)

def benchrag(x,y,z):
    # Wiping cloth lies over the front and drops down the drawer face.
    begin('Oily_linen')
    vs=[];fs=[];mats=[]
    n=30
    for j in range(24):
        t=j/23
        for i in range(n+1):
            a=i/n
            u0=(a-.5)*.31
            b=sin(23*a+sin(7*t)+t*2)*.022+.009*cos(42*a-4*t)
            X=x+u0+.019*sin(t*8)+.036*t
            Y=y+.207-t*.51
            Z=z+.031+b*.82
            if j>=10:
                Y=y-.018+b+.02*sin(t*14)*sin(5*a)
                Z=z+.022-(t-.423)*(.535-.084*sin(7*a+2))+.007*sin(17*a)
            vs.append((X,Y,Z))
            if i*j:
                q=j*(n+1)+i
                fs.append((q-n-2,q-1,q,q-n-1))
                mats.append('wine' if i in (2,5,29) or j in (20,22) else 'denim')
    ob=mesh('Wiping_rag',vs,fs,mats)
    for p in ob.data.polygons:p.use_smooth=True

def benchstock():
    Z=WORKTOP-.001
    vice(-5.237,.039,Z)
    oilcan(-4.863,.081,Z)
    screwdrivers(-5.693,.085,Z,9)
    screwdrivers(-4.429,.287,Z,6)
    benchrag(-5.894,-.158,Z)
    begin('Trays')
    for i,(x,y,w,d,h) in enumerate([(-6.25,.03,.29,.212,.205),(-5.948,.329,.277,.203,.167),
                      (-5.56,.298,.283,.191,.145),(-4.95,.34,.252,.17,.106),(-4.27,.028,.307,.218,.15)]):
        binbox(x,y,Z,w,d,h,('tin','rust','indigo','tin','mustard')[i],R.randint(8,18),('32','8','26','14','17')[i])
    begin('Workbench_stores')
    for i,(x,y,h,k) in enumerate([(-6.323,.292,.323,1),(-6.184,.242,.259,1),
            (-5.484,.045,.145,0),(-4.668,.312,.256,1),(-4.53,.053,.129,0),
            (-4.218,.322,.22,1),(-4.021,.269,.254,1),(-3.948,.018,.143,0)]):
        container(x,y,Z,.104,h,k,pick(['bottle','wood']) if k else 'blue',pick(['paper','rose','rice']))
    for i in range(54):
        x=pick([-4.726,-5.477,-6.113])+u(-.086,.07)
        y=u(-.116,-.051)
        cyl(x,y,Z,u(.006,.015),u(.006,.017),pick(['brass','tin','zinc','iron']),6)
    # Card packet of patches and the aluminium hub set aside for a new axle
    box(-4.693,.105,Z+.014,.137,.082,.026,'wine',.001,(0,0,.32))
    box(-4.693,.105,Z+.028,.115,.074,.008,'mustard',0,(0,0,.319))
    x=-5.411
    y=.22
    for d in (-.05,.05):
        rod((x+d,y,Z+.044),(x+d+.006,y,Z+.044),.044,'zinc',18)
    rod((x-.073,y,Z+.044),(x+.073,y,Z+.044),.023,'chrome',18)
    rod((x-.114,y,Z+.044),(x+.101,y,Z+.044),.007,'iron',12)
    # Darning of the old bench fronts, little uneven remnants of pale paint.
    for i in range(182):
        x=u(-6.465,-3.858)
        z=pick([.364,.664,.743,1.12,.78])+u(-.029,.023)
        size=u(.004,.045)
        depth=u(.001,.010)
        mat=pick(['oak','rust','flax','iron'])
        angle=u(-.312,.312)
        if .363<z<.742:
            box(x,-.126,z,size,.0018,depth*.56,mat,0,(0,angle,0))



# ---- Side elevation and material detail

def gable():
    """Paint gives way to old running bond above the bicycle shop."""
    begin('Weather_gable')
    a,X,H,d=ROW[2]
    low=ROW[3][2]
    x=X+.011
    block(X-.003,.001,low-.007,x,d-.002,H-.172,'gable')
    for i in range(43):
        y=.141+i*.276
        box(x-.053,y,H-.053,.169,.268,.12,pick(['soot','cement','cement','patch']),.003,(u(-.012,.012),0,0))
    for y in (.14,4.752,9.12):
        box(x+.013,y,(low+H)/2,.074,.143,H-low-.07,'cement',.006)
        box(x+.044,y,H-.31,.089,.228,.092,'patch',.004)
    # Failed lime render exposes a band of local grey and red brick.
    for k in range(31):
        z=low+.04+.084*k
        for i in range(41):
            y=.158+.238*(i+.50*(k%2))
            band=.29+.174*sin(3.98*y)+.083*sin(8*y)
            island=math.hypot((y-2.96)/1.12,(z-low-.667)/.83)
            if z>low+band+u(-.108,.066) and island>u(.62,1.05) and z<H-.29-.26*sin(y*2.19)**6: continue
            col=pick(['patch','cement','smoke','cement','soot','clay','rust'])
            box(x+.002+u(0,.004),y,z,.018,.231+u(-.004,.004),.079,col,.002,(u(-.021,.021),0,0))
    for y in (.69,2.24,3.47,5.144,6.269,6.67,9.784):
        damp(x+.003,y,H-.175,.62,u(.774,2.463),'stain',True)
    # High louvred attic vents in a cast surround. Gutters and electric feed.
    for i,y in enumerate((1.311,5.343)):
        z=low+1.395
        box(x+.027,y,z,.066,.892,.647,'patch',.009)
        box(x+.063,y,z,.047,.788,.551,'coal',.003)
        for t in range(VENT_GRILLES):
            box(x+.092,y,z+(t-3)*.072,.038,.769,.086,'wood' if i else 'petrol',.001,(0,-.549+u(-.10,.078),0))
        for t in (-1,1):
            box(x+.094,y+t*.417,z,.111,.082,.67,'cement',.003)
            box(x+.103,y,z+t*.312,.133,.918,.068,'cement',.003)
            if i==0: box(x+.197,y+t*.407,z+.233,.046,.069,.183,'rust')
        box(x+.194,y,z+.397,.44,1.08,.041,'tin',.003,(0,.21,0))
        for t in range(12):
            box(x+.19,y+(t-5.5)*.089,z+.427,.455,.019,.034,'rust' if t%5==0 else 'tin',0,(0,.21,0))
        for t in (-1,0,1):
            box(x+.127,y+t*.237,z,.024,.021,.571,'iron')
            damp(x+.012,y+t*.364,z-.333,.124,.722,'moss',True)
    for y in (.245,4.556,8.772):
        cyl(x+.105,y,low,.037,H-low-.247,'rust',12)
        for k in range(4):
            z=low+.203+k*.763
            cyl(x+.105,y,z,.047,.052,'tin')
            box(x+.052,y,z+.022,.113,.074,.031,'iron')
    for i in range(2):
        line((x+.158,.245,low+1.04-i*.051),(x+.15,4.556,low+.874-i*.021),.319+i*.171,.009,'rubber',18)
        line((x+.15,4.556,low+.874-i*.021),(x+.142,8.772,low+1.593-i*.059),.29+i*.261,.008,'rubber',19)
    # Tarred flashing goes around the base of the shared wall
    box(x+.029,5.,low+.109,.089,9.961,.221,'soot',.005)
    box(x+.099,5.,low+.06,.139,9.959,.038,'tin',.002,(0,.698,0))
    for i in range(13):
        y=u(.321,9.41)
        z=low+u(.439,1.813)
        # Forked hairline cracks on the render.
        for arm in range(2):
            dz=.047
            v=[]
            for t in range(9):
                y+=u(-.057,.071)
                z+=dz
                r=.003*(1-t/9)
                v.extend([(x+.002,y-r,z),(x+.002,y+r,z)])
            add(v,[(i,i+1,i+3,i+2) for i in range(0,16,2)],'soot')

def weather_palette():
    material('stain',(.112,.116,.111),.718,0,'wall')
    material('gable',(.358,.341,.307),.776,0,'wall')
    for k in ('gable','peach','cement','smoke','lime','patch','oat'):
        m=materials[k]
        nt=m.node_tree
        p=craft.principled(m)
        geo=nt.nodes.new('ShaderNodeNewGeometry')
        v=geo.outputs['Position']
        op=lambda *args:craft._math(nt,*args)
        col=p.inputs['Base Color'].links[0].from_socket
        streak=nt.nodes.new('ShaderNodeVectorMath')
        streak.operation='MULTIPLY'
        streak.inputs[1].default_value=(4.7,4.7,.52)
        nt.links.new(v,streak.inputs[0])
        humid=craft._noise(nt,1.66,6.4,76,streak.outputs[0],rough=.68).outputs[0]
        chalk=craft._noise(nt,3.74,6.5,98,v,rough=.76).outputs[0]
        shade=op('ADD',op('MULTIPLY',humid,.66),op('MULTIPLY',chalk,.34))
        washed=op('MULTIPLY',op('SUBTRACT',shade,.432),3.68,True)
        peel=op('MULTIPLY',op('SUBTRACT',chalk,.558),33,True)
        col=craft._mix_color(nt,washed,col,(.048,.042,.032))
        col=craft._mix_color(nt,op('MULTIPLY',peel,.589),col,(.633,.546,.437))
        nt.links.new(col,p.inputs['Base Color'])


def textile_prints():
    """Paint the two repeat patterns entirely from primitives. Packed, embedded
    sRGB swatches mean no font, image or script dependency on the farm.
    """
    import numpy as np
    rng=np.random.default_rng(TEXTILE_SEED)

    rgb=None
    def canvas(w,h,color):
        nonlocal rgb
        rgb=np.zeros((h,w,4),np.float32)
        rgb[:,:,:3]=color
        rgb[:,:,3]=1
        return (np.arange(w,dtype=np.float32)[None,:]+.5)/w, (np.arange(h,dtype=np.float32)[:,None]+.5)/h

    def paint(mask,ink):
        rgb[mask,:3]=ink

    def finish(key):
        nonlocal rgb
        h,w=rgb.shape[:2]
        im=bpy.data.images.new('WEST_'+key,width=w,height=h,alpha=False)
        rgb[:,:,:3]+=rng.normal(0,.032,(h,w,1)).astype(np.float32)
        rgb[::3,:,:3]*=.936
        rgb[:,::3,:3]*=.955
        im.pixels.foreach_set(np.ascontiguousarray(np.clip(rgb[::-1],0,1)).ravel())
        im.update()
        im.pack()
        rgb=None
        mat=material(key,(.64,.617,.56),.708,0,'cloth')
        nt=mat.node_tree
        p=craft.principled(mat)
        img=nt.nodes.new('ShaderNodeTexImage')
        img.image=im
        tex=nt.nodes.new('ShaderNodeMixRGB')
        tex.blend_type='MULTIPLY'
        tex.inputs[0].default_value=.883
        nt.links.new(p.inputs['Base Color'].links[0].from_socket,tex.inputs[2])
        nt.links.new(img.outputs[0],tex.inputs[1])
        nt.links.new(tex.outputs[0],p.inputs['Base Color'])
        p.inputs['Sheen Weight'].default_value=.152
        # Damp cotton transmits some of the glow under the lintel.
        tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
        nt.links.new(tex.outputs[0],tr.inputs['Color'])
        output=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.216
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(tr.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],output.inputs['Surface'])

    x,y=canvas(410,1030,(.783,.186,.104))
    # Faded hand-pulled two-colour print, hemmed cotton.
    wavy=x+.0015*np.sin(y*50)+.001*np.sin(y*115)
    edge=np.minimum(wavy,1-wavy)
    paint((edge<.021)+0*y>0,(.52,.107,.072))
    paint(((edge>.044)&(edge<.068))|((edge>.083)&(edge<.092)),(.953,.714,.322))
    paint((edge<.034)&((y*107)%1<.53)&(edge>.028),(.893,.571,.263))
    paint(((y>.067)&(y<.081)|(y>.831)&(y<.856)|(y>.862)&(y<.866))&(edge>.044),(.951,.759,.362))
    for i,ch in enumerate('\u8865\u80ce'):  # Tire repair
        def poly(pts):
            coords=[(.511+p.x*.737,.274+i*.364+p.y*.296) for p in pts]
            mask=np.zeros(rgb.shape[:2],bool)
            for (xa,ya),(xb,yb) in zip(coords,coords[1:]+coords[:1]):
                mask^=((ya>y)!=(yb>y)) & (wavy < (xb-xa)*(y-ya)/(yb-ya+1e-10)+xa)
            paint(mask,(.997,.882,.619))
        brush(ch,poly,1.24)
    paint((rng.random(rgb.shape[:2])<.054)&(y>.743),(.628,.172,.081))
    finish('Patch_print')

    # Patched yellow cotton counterflag. Brush registration has slipped
    # a little along the seam and its lower edge is bleached.
    x,y=canvas(322,731,(.947,.775,.467))
    wavy=x+.0052*np.sin(y*32)+.0019*np.sin(y*145)
    edge=np.minimum(wavy,1-wavy)
    carmine=(.635,.176,.093)
    paint((edge<.035)|((edge>.066)&(edge<.078))|((y>.763)&(y<.795))|((y>.088)&(y<.10)),carmine)
    paint(((y<.082)&(y>.065))|((y<.824)&(y>.807))|(edge<.014),(.316,.256,.205))
    paint((y>.851)&((wavy*21)%1<.53)&(edge>.063),(.853,.443,.173))
    for i,ch in enumerate('\u5145\u6c14'):  # Tire inflation
        def poly(pts):
            coords=[(.51+p.x*.813,.282+i*.307+p.y*.307) for p in pts]
            mask=np.zeros(rgb.shape[:2],bool)
            for (xa,ya),(xb,yb) in zip(coords,coords[1:]+coords[:1]):
                mask^=((ya>y)!=(yb>y)) & (wavy < (xb-xa)*(y-ya)/(yb-ya+1e-10)+xa)
            paint(mask,(.469,.092,.052))
        brush(ch,poly,1.39)
    paint((rng.random(rgb.shape[:2])<.115)&(y>.534),(.803,.498,.331))
    finish('Air_print')

    x,y=canvas(512,512,(.918,.875,.761))
    def oval(cx,cy,rx,ry,angle,ink):
        a=cos(angle)*(x-cx)+sin(angle)*(y-cy)
        b=cos(angle)*(y-cy)-sin(angle)*(x-cx)
        paint((a/rx)**2+(b/ry)**2<1,ink)
    def spray(cx,cy,size,flip):
        for i in range(5):
            t=1.28*i+.525*flip
            a,b=cos(t)*size,sin(t)*size
            oval(cx+a*.16,cy+b*.16,.139*size,.012*size,t,(.419,.476,.333))
            for side in (-1,1):
                d=t+side*.605
                ex=cx+.19*a+cos(d)*.051*size
                ey=cy+.19*b+sin(d)*.051*size
                oval(ex,ey,.078*size,.035*size,d,(.384,.566,.532) if i%2 else (.451,.531,.337))
                oval(ex,ey,.063*size,.004*size,d,(.768,.739,.591))
        for i in range(7):
            t=tau*i/7+.268*flip
            a,b=cos(t)*size,sin(t)*size
            oval(cx+a*.126,cy+b*.126,.068*size,.069*size,t,(.73,.204,.212))
            oval(cx+a*.113,cy+b*.113,.058*size,.059*size,t,(.94,.533,.444))
            oval(cx+a*.086,cy+b*.086,.059*size,.045*size,t,(.69,.225,.226))
        oval(cx,cy,.071*size,.073*size,0,(.961,.722,.296))
        for i in range(8):
            t=i*2.37
            r=.061*size*sqrt(i/8)
            oval(cx+cos(t)*r,cy+sin(t)*r,.009*size,.009*size,0,(.626,.213,.147))
    spray(.29,.321,.977,1)
    spray(.762,.793,.645,-1)
    spray(.774,.224,.38,2)
    spray(.198,.787,.292,0)
    # Faded, displaced registration on part of this bolt of calico.
    rgb[:,:,:3]*=(.96+.047*np.sin(8.3*x+4.2*y)+.041*np.sin(19*y+7*x))[:,:,None]
    finish('Flowered_cotton')

    # Crossed yarn stripes in an old checked hand towel, a darker tone on
    # each overlap and occasional lengths of indigo floating warp.
    x,y=canvas(168,168,(.954,.822,.654))
    for t in (x,y):
        rgb[:,:,:3]*=np.where((t<.32)[:,:,None],np.array([.795,.396,.404]),1.)
        rgb[:,:,:3]*=np.where(((t>.428)&(t<.51))[:,:,None],np.array([.539,.438,.523]),1.)
        rgb[:,:,:3]*=np.where(((t>.61)&(t<.655)|(t>.692)&(t<.742))[:,:,None],np.array([.83,.48,.371]),1.)
        rgb[:,:,:3]*=np.where(((t>.09)&(t<.124))[:,:,None],np.array([.693,.585,.582]),1.)
    finish('Checks')

def map_uv(ob,uv,scales):
    layer=ob.data.uv_layers.new(name='WEST_warp')
    for loop0 in ob.data.loops:
        s,t,d=uv[loop0.vertex_index]
        layer.data[loop0.index].uv=(s*scales[0],1-t*scales[1])

def age_enamel():
    """Pooled rain & loose paint on the sign faces and cabinet."""
    for key,basecol,metal in (
            ('oxide_red',(.533,.066,.031),.13),('bottle_blue',(.082,.22,.197),.17),
            ('distemper',(.72,.614,.398),.03),('iron_gate',(.187,.237,.228),.32),
            ('cabinet',(.047,.147,.089),.11),('walnut',(.196,.097,.042),.04),
            ('toffee',(.367,.208,.097),.03),('woodgrain',(.158,.065,.028),.04),
            ('verdigris',(.062,.119,.095),.238),('shelf',(.224,.113,.032),.112)):
        timber=key in ('walnut','woodgrain','toffee','shelf')
        sign=key in ('oxide_red','bottle_blue','distemper')
        m=material(key,basecol,.528,metal,'wood' if timber else 'paint')
        p=craft.principled(m)
        nt=m.node_tree
        op=lambda *args:craft._math(nt,*args)
        mix=lambda *args:craft._mix_color(nt,*args)
        geo=nt.nodes.new('ShaderNodeNewGeometry')
        v=geo.outputs['Position']
        def streak(vec,sc,seed):
            a=nt.nodes.new('ShaderNodeVectorMath')
            a.operation='MULTIPLY'
            a.inputs[1].default_value=vec
            nt.links.new(v,a.inputs[0])
            return craft._noise(nt,sc,4.66,seed,a.outputs[0],rough=.727).outputs[0]
        lines=streak((4,4,.19) if key!='shelf' else (.19,4,4),26 if timber else 6.9,83)
        pock=streak((1,1,1),68.82,31)
        broad=streak((1,1,1),6.6,19)
        shade=op('ADD',op('MULTIPLY',lines,.568),op('MULTIPLY',broad,.432))
        wet=op('MULTIPLY',op('SUBTRACT',shade,.397 if timber else .439),5.84,True)
        col=p.inputs['Base Color'].links[0].from_socket
        porosity=op('ADD',op('MULTIPLY',broad,.427),op('MULTIPLY',pock,.573))
        scuff=op('MULTIPLY',op('SUBTRACT',porosity,.583 if sign else .569),49,True)
        col=mix(wet,col,tuple(.173*i for i in basecol))
        grain=mix(scuff,col,mix(lines,(.137,.049,.022),(.507,.291,.132)) if not timber else (.34,.168,.073))
        if sign:
            # Vertical wash on the exposed end, partly faded old undercoat.
            stroke=op('MULTIPLY',op('SUBTRACT',lines,.541),3.91,True)
            grain=mix(op('MULTIPLY',stroke,.63),grain,(.622,.417,.213))
        nt.links.new(grain,p.inputs['Base Color'])
        old=p.inputs['Roughness'].links[0].from_socket
        nt.links.new(op('ADD',op('MULTIPLY',old,.711),op('MULTIPLY',wet,.386)),p.inputs['Roughness'])
        bump=nt.nodes.new('ShaderNodeBump')
        bump.inputs['Distance'].default_value=.00181
        bump.inputs['Strength'].default_value=.437
        nt.links.new(op('SUBTRACT',lines,op('MULTIPLY',scuff,.585)),bump.inputs['Height'])
        nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        nt.links.new(bump.outputs[0],p.inputs['Normal'])


# ---- Projecting sign hardware and replacement rims

def blade_hardware(j,x,z):
    """Riveted frame, lead, drip cap, rust bleeding from screw holes."""
    begin('Brackets_%d'%j)
    for s in (-1,1):
        Y=-.564+s*.226
        box(x+.055,Y,z,.011,.009,.902,'distemper')
        box(x+.055,-.564,z+s*.455,.011,.46,.009,'distemper')
        box(x+.064,-.564+s*.252,z,.012,.021,1.034,'iron_gate',.001)
        for Z in (z-.442,z+.442,z-.035):
            rod((x+.046,-.565+s*.252,Z),(x+.079,-.565+s*.252,Z),.015,'rust',10)
            rod((x+.077,-.565+s*.252,Z),(x+.084,-.565+s*.252,Z),.009,'zinc',6)
        for Z in (z-.427,z+.427):
            damp(x+.053,-.564+s*.205,Z,.032,.089 if Z>z else .037,'rust',True)
            rod((x+.054,-.564+s*.205,Z),(x+.075,-.564+s*.205,Z),.009,'tin',6)
        for i in range(18):
            y=Y+u(-.029,.018)
            t=u(-.421,.376)
            box(x+.061,y,z+t,.002,u(.001,.007),u(.002,.016),pick(['rust','zinc','flax']),0,(u(-.39,.49),0,0))
    box(x,-.568,z+.545,.184,.591,.019,'iron_gate',.002)
    for s in (-1,1):
        box(x+s*.087,-.57,z+.533,.016,.585,.032,'iron',.002)
    # Small elbow clips and oxidised steel strut with triangular bolt flange
    box(x,-.138,z+.131,.066,.061,1.15,'rust',.002)
    for dz in (-.318,.418):
        box(x,-.177,z+dz,.138,.047,.179,'iron_gate',.002)
        for dx in (-.044,.044):
            for t in (-.059,.059):
                head(x+dx,-.204,z+dz+t,.011,'tin',True)
    for Y in (-.416,-.725):
        loop(x,Y,z+.588,.021,.039,.005,'rust',10,5,pi*.5)
    path([(x-.065,-.822,z+.53),(x-.064,-.858,z+.472),(x-.062,-.854,z+.356),
          (x-.061,-.842,z+.319),(x-.068,-.824,z+.309)],.007,'rubber')
    line((x,-.14,z+.67),(x,-.815,z+.553),.074,.006,'rubber',12)

def packed_lattice():
    # Roll of repair tubes and hanging bright alloy replacement rims for sale.
    begin('Wire_rims')
    x=-6.94
    y=-.44
    z=1.104
    rod((x,-.136,1.499),(x,y-.16,1.499),.016,'rust')
    rod((x,y-.16,1.484),(x,y-.16,1.559),.016,'iron')
    for t in range(3):
        X=x+.015*t
        Y=y+.071-.033*t
        Z=z+.023*sin(t)+.084
        theta=-.037*t
        loop(X,Y,Z,.31,.31,.011,'zinc' if t==2 else 'tin',64,6,theta)
        loop(X,Y-.009,Z,.315,.315,.005,'chrome',64,5,theta)
        if t==2:
            for i in range(32):
                a=i*tau/32
                P=V((X,Y,Z))
                vec=V((cos(a)*cos(theta),cos(a)*sin(theta),sin(a)))
                rod(P+vec*.296,P+vec*.306,.0047,'iron',6)
    for t in (0,1):
        X=x-.319+t*.034
        Y=y-.05-t*.04
        H=1.305+.054*t
        rod((X,-.16,H),(X,Y-.038,H),.009,'iron')
        loop(X,Y,H-.29,.122,.281,.021,'rubber',42,8,.111*t)
        loop(X+.023,Y-.017,H-.275,.089,.272,.016,'rubber',38,7,-.071*t)
        box(X+.016,Y-.015,H-.162,.253,.092,.056,'paper' if t else 'mustard',.002,(0,.11,.053))
    for t in (-1,1):
        a=-t*.614
        X=x+.019+t*.252
        box(X,-.412,1.012,.079,.146,.074,'flax',.001,(0,a,0))
        for j in (-1,1):
            box(X+j*.014*sin(a),-.412,1.012+j*.014*cos(a),.084,.15,.008,
                'wine' if j==1 else 'iron',0,(0,a,0))
    for i in range(2):
        x=-6.971+i*.133
        line((x,-.161,1.652),(x+.067,-.394,1.513),.087,.006,'flax',9)

def workshop_transom():
    begin('Repair_clerestory')
    a,b,_,_=ROW[3]
    w=b-a-.72
    s=w/SHOPS_TRANSOM_PANES
    for i in range(SHOPS_TRANSOM_PANES):
        x=a+.36+s*(i+.5)
        # Old ribbed wire glass, some panels papered from inside.
        m=pick(['bottle','glass','glass','new','sea']) if i not in (2,3,4,9) else 'oat'
        box(x,-.018,2.525,s-.043,.016,.312,m)
        for k in range(9):
            X=x+(k-4)*s*.088
            box(X,-.027,2.525,.009,.01,.311,'glass' if i%4 else 'tin')
        if i%2:
            box(x,-.04,2.525,.248,.023,.197,'coal')
            for q in range(6):
                box(x,-.061,2.452+q*.032,.259,.022,.03,'iron_gate',0,(-.392,0,0))
        else:
            for q in (-1,1):
                box(x,-.062,2.526,.014,.018,.416,'iron',0,(0,.709*q,0))
        for t in (2.361,2.696):
            box(x,-.06,t,s,.046,.033,'walnut',.001)
        # Water erosion at the timber joints.
        for q in range(8):
            box(x+u(-.168,.168),-.091,2.321+u(-.023,.021),u(.004,.034),.006,u(.002,.009),
                pick(['tin','walnut','toffee']),0,(0,u(-.21,.21),0))
    for k in range(3):
        line((a+.238,-.223,2.779-k*.019),(b-.208,-.23,2.779-k*.014),.061+k*.042,.007,'rubber',22)
    for x in (a+.238,b-.21,-5.116,-6.549):
        box(x,-.077,2.762,.077,.3,.039,'iron',.002)
        for y in (-.147,-.213):
            cyl(x,y,2.731,.027,.065,'rice')
    # Along the lintel, metal keeper plates and a short encased feed.
    for i in range(9):
        x=-7.52+i*.481
        box(x,-.106,2.301,.126,.026,.047,'iron_gate',.002)
        for dx in (-.044,.044): head(x+dx,-.122,2.301,.009,'zinc',True)
    path([(-5.128,-.061,2.799),(-5.128,-.128,2.612),(-5.045,-.116,2.417),(-4.98,-.188,2.399)],.009,'rubber')


# ---- Wind, drying shirt and hanging gardens

def gust_value(frame,phase=0):
    return sum(math.exp(-((frame-phase-peak)/10.6)**2) for peak in (28,87))

def cloth_keys(ob,pose,spacing=5):
    ob.shape_key_add(name='Pinned')
    keys=ob.data.shape_keys
    keys.name=ob.name+'_draft'
    for frame in range(1,121+spacing,spacing):
        k=ob.shape_key_add(name='Breeze_%03d'%frame,from_mix=False)
        for p,pt in zip(k.data,pose(frame)):
            p.co=pt
        for t,val in ((frame-spacing,0),(frame,1),(frame+spacing,0)):
            k.value=val
            k.keyframe_insert(data_path='value',frame=t)
    keys.animation_data.action.name=ob.name+'_wind'

def workshirt(x,y,z):
    # Faded summer shirt on a bent wire hanger.
    begin('Hanger')
    path([(x-.044,y-.013,z+.001),(x-.032,y-.014,z+.041),
          (x-.006,y,z+.047),(x+.011,y+.015,z+.014),
          (x-.005,y+.006,z-.029),(x,y,z-.114)],.0044,'zinc')
    path([(x,y,z-.095),(x+.234,y,z-.168),(x+.249,y,z-.203),(x-.228,y,z-.203),
          (x-.237,y,z-.166),(x,y,z-.095)],.005,'iron_gate')
    uv=[];f=[];mats=[]
    def panel(coords,m):
        start=len(uv)
        uv.extend(coords)
        f.append(tuple(range(start,len(uv))))
        mats.append(m)
    # Torso, back and two sleeves.
    for side in (-1,1):
        rows=21
        n=18
        start=len(uv)
        for j in range(rows+1):
            t=j/rows
            for i in range(n+1):
                s=i/n-.5
                dx=s*(.483+.061*t-.029*sin(pi*t))
                dy=.031*side
                top=.096+abs(s)*.149
                if side<0 and abs(s)<.18: top+=.127*(1-abs(s)/.18)
                dz=top*(1-t)+(.841+.042*(1-abs(s)*2))*t
                uv.append((dx,dy,dz))
                if i*j:
                    q=start+j*(n+1)+i
                    f.append((q-2-n,q-1,q,q-1-n))
                    mats.append('denim' if j==rows-1 else 'shirt')
        for sign in (-1,1):
            start=len(uv)
            for j in range(7):
                t=j/6
                for i in range(8):
                    s=i/7
                    dx=sign*(.231+.176*s-.063*t)
                    dy=(.028+.028*s)*side
                    dz=.168+.107*s+.197*t-.027*s*t
                    uv.append((dx,dy,dz))
                    if i*j:
                        q=start+j*8+i
                        f.append((q-9,q-1,q,q-8))
                        mats.append('denim' if i==6 else 'shirt')
    for s in (-1,1):
        panel([(s*.003,-.046,.238),(s*.071,-.036,.088),(s*.105,-.037,.134),
               (s*.124,-.054,.274)],'denim')
        panel([(s*.004,-.047,.232),(s*.058,-.041,.091),(s*.074,-.038,.088),(s*.031,-.057,.226)],'shirt')
    for i in range(14):
        t=.215+i*.046
        panel([(-.012,-.036,t),(.012,-.036,t),(.012,-.036,t+.046),(-.012,-.036,t+.046)],'denim')
    for i in range(6):
        t=.273+i*.103
        panel([(.008*cos(tau*j/7),-.04,t+.008*sin(tau*j/7)) for j in range(7)],'rice')
    for i in range(4):
        for j in range(4):
            a=.071+.03*i
            t=.317+.029*j
            panel([(a,-.038,t),(a+.03,-.038,t),(a+.03,-.038,t+.029),(a,-.038,t+.029)],'denim' if j==0 else 'shirt')
    def pose(frame):
        v=[]
        for a,b,t in uv:
            g=gust_value(frame,11*t)
            swing=sin(.119*frame-3*t)
            fall=sin(39*a+9*t+sin(18*a+t)+t*sin(frame*.144+7*t))
            crinkle=sin(94*a+sin(t*24)+.54*t*swing)
            z0=z-t-.011*sin(t*7+a*14)+t*t*(g*.086+.033*swing)
            x0=x+a+(.176*g+.058*swing+.04)*t**1.62+.012*t*sin(11*t+13*a)
            y0=y+b+.019*fall+.009*crinkle+.022*sin(11*t+a*4)-.143*t*g+.04*swing*a
            v.append((x0,y0,z0))
        return v
    ob=mesh('Drying_shirt',pose(1),f,mats)
    for face in ob.data.polygons: face.use_smooth=True
    cloth_keys(ob,pose)

def clippings(a,b,Y,Z):
    # An empty hanger. Rusted old pegs that no longer come off the wire.
    x=b-.584
    path([(x-.032,Y-.017,Z),(x-.026,Y-.014,Z+.035),(x,Y,Z+.044),
          (x+.018,Y+.014,Z+.022),(x+.003,Y+.012,Z-.026),(x,Y,Z-.122),
          (x-.22,Y,Z-.193),(x-.21,Y,Z-.228),(x+.214,Y,Z-.228),(x+.221,Y,Z-.193),(x,Y,Z-.122)],.004,'rust')
    for dx in (-.161,-.101,.072):
        box(x+dx,Y,Z-.004,.024,.042,.094,pick(['oak','flax','wine']),.001,(.316,u(-.31,.27),0))
        rod((x+dx,Y-.024,Z),(x+dx,Y+.023,Z),.011,'tin')


def tendril_leaf(anchor,vector,width,twist,m,vein):
    """Handed leaf with a keeled lamina and occasional cream mid-rib."""
    axis=V(vector)
    v=[]
    d=axis.normalized().orthogonal().normalized()
    q=axis.normalized().cross(d)
    center=[]
    for j in range(6):
        t=j/5
        a=twist+.34*sin(t*pi)
        side=d*cos(a)+q*sin(a)
        span=width*(sin(pi*t)**.79*(1.51-t)+.007)
        stem=V(anchor)+axis*t+V((0,0,.034*sin(t*pi)))
        ridge=stem+side.cross(axis.normalized())*.21*span
        center.append(ridge)
        v.extend([stem-side*span,ridge,stem+side*span*.95])
    f=[(i,i+1,i+4,i+3) for i in range(0,15,3)]
    f.extend((i+1,i+2,i+5,i+4) for i in range(0,15,3))
    add(v,f,m)
    if vein:
        stripe(center,[(.0017,.001,.0003)]*6,'bamboo')

def old_growth(x,w,z,variant):
    # Drought-damaged tips trail from older growth among the fresh leaves.
    # Reuse the parent's two wind modes, including the seed heads.
    rand=random.Random(SEED+312+variant)
    uniform=rand.uniform
    for j in range(4):
        s=(-1,1,1,-1)[j]
        X=x+w*uniform(.144,.423)*s
        root=V((X,-.68,z-.008))
        end=V((X+s*uniform(.069,.21),-.769,z-uniform(.221,.581)))
        P=root
        a=uniform(.02,6)
        for k in range(10):
            t=(k+1)/10
            q=root.lerp(end,t)
            q.x+=.043*sin(t*7+a)
            q.y=-.755-.02*sin(8*t+a)
            q.z+=.136*(1-t)*sin(t*pi+.53)
            rod(P,q,.0036-.0013*t,'straw' if j in (1,2) else 'darkleaf',5,cap=False)
            P=q
            if k%2==1:
                side=s*(-1 if k%4==1 else 1)
                d=V((side*uniform(.032,.079),-.019,uniform(-.112,-.081)))
                axis=V((.019,-.011*side,0))
                v=[]
                for h in range(5):
                    T=h*.25
                    mid=P+d*T+V((.023*sin(6*T)*side,.008*sin(T*5),.017*sin(T*4)))
                    W=axis*max(.018,sin(pi*T)**.73)
                    v.extend((mid-W,mid+V((0,-.006,0)),mid+W))
                f=[(b,b+1,b+4,b+3) for b in range(12) if b%3!=2]
                add(v,f,rand.choice(['straw','moss','oak','flax']) if j in (1,2) else rand.choice(['bamboo','leaf','leaf_light']))
    if variant!=0: return
    # Two bunches of yellow-orange flowers, only one still in full bloom.
    for j in range(6):
        X=x+(-.247 if j<4 else .247)+uniform(-.077,.085)
        P=V((X,-.693,z))
        Q=V((X+uniform(-.09,.08),-.752,z+uniform(.147,.362)))
        rod(P,Q,.004,'leaf',5)
        size=uniform(.027,.052)
        for k in range(12):
            a=k*2.4
            d=V((cos(a),-.241,sin(a)))*size*(.614+.41*k/12)
            side=V((-sin(a),0,cos(a)))*.32*size
            mid=Q+.57*d
            add([Q,mid+side,Q+d+side*.43,Q+d-side*.56,mid-side,mid+V((0,-.007,0))],
                [(0,1,5),(1,2,3,5),(3,4,5),(4,0,5)],rand.choice(['mustard','mustard','red','rose']))
        head(Q.x,Q.y-.009,Q.z,.011,'flax')


def planter(x,w,z,variant):
    """Upcycled oil tins attached to the rail. Two offset gust modes on the leaves."""
    begin('Flowerbox_%d'%variant)
    y=-.623
    h=.185
    m=('verdigris','clay','iron_gate')[variant]
    for s in (-1,1):
        X=x+s*w*.391
        path([(X,-.52,z+.212),(X,-.52,z-.023),(X,-.747,z-.023),(X,-.747,z+.08)],.012,'rust')
        rod((X,-.552,z-.144),(X,-.736,z-.019),.009,'iron')
        box(X,-.561,z+.094,.023,.029,.559,'tin')
        for dz in (.008,.128):
            head(X,-.761,z+dz,.012,'iron')
    box(x,y,z+h*.5,w,.194,h,m,.003)
    for s in (-1,1):
        box(x,y+s*.091,z+h,w+.021,.026,.024,'rust',.002)
        box(x+s*w*.5,y,z+h,.02,.192,.024,'tin',.002)
    box(x,y,z+h-.002,w-.014,.16,.014,'soot')
    box(x,y-.098,z+.086,w-.031,.008,.036,'flax' if variant else 'wine')
    for i in range(21):
        xx=x+u(-.48,.48)*w
        box(xx,y-.103,z+u(.037,.159),u(.002,.033),.004,u(.002,.008),pick(['rust','iron','oak']))
    name='Spray_%d'%variant
    begin(name)
    for i in range(8):
        X=x+u(-w*.46,w*.46)
        p=V((X,y+u(-.067,.044),z+h-.011))
        q=p+V((u(-.141,.148),u(-.08,.028),u(.11,.267)))
        rod(p,q,.0032,'darkleaf',5)
        for j in range(7):
            theta=2.399*j+1.37*i
            origin=p.lerp(q,(j+1)/7)
            vec=(.146*cos(theta),.082*sin(theta),u(-.064,.195))
            tendril_leaf(origin,vec,u(.018,.052),theta,pick(['leaf','darkleaf','bamboo','leaf','straw']),j%3==1)
        if i%2==1 and variant==1:
            for j in range(5):
                a=tau*j/5
                tendril_leaf(q,(.056*cos(a),.034*sin(a),.047),.022,a,'rose' if i==3 else 'red',False)
    for i in range(6):
        X=x+w*(i/6-.42)+u(-.034,.029)
        length=R.randint(4,13)
        p=V((X,y-.042,z+h-.009))
        phase=u(0,tau)
        for j in range(length):
            t=j/length
            d=V((X+.048*sin(phase+7*t)+t*.08*cos(phase),-.749-.011*sin(t*24),z+h+.041-.047*j))
            rod(p,d,.0029,'darkleaf',5)
            a=phase+2.399*j
            vec=(.096*cos(a),-.023-.038*sin(a),-.046+u(-.047,.029))
            tendril_leaf(d,vec,u(.017,.041),a,pick(['leaf','darkleaf','bamboo','darkleaf']),j%3==1)
            p=d
    old_growth(x,w,z+h,variant)
    vs,fs,ms=batches.pop((name,0))
    ob=mesh(name,vs,fs,ms)
    for face in ob.data.polygons: face.use_smooth=True
    ob.shape_key_add(name='Root')
    keys=ob.data.shape_keys
    keys.name=ob.name+'_leaf'
    for j in range(2):
        key=ob.shape_key_add(name='Wind%d'%j,from_mix=False)
        key.slider_min=-1
        for i,(a,b,c) in enumerate(vs):
            length=abs(c-z-h)
            blend=min(1,length*2.5)
            if j:
                delta=(blend*.049*sin(a*10+b+c),-.011*blend,.022*blend*cos(c*9+b*16))
            else:
                delta=(blend*.129,-.016*blend,.041*blend)
            key.data[i].co=V((a,b,c))+V(delta)
        for frame in range(1,127,5):
            t=frame+variant*3-j*8
            key.value=.24*sin(t*.127)+.734*gust_value(t,6) if j==0 else .62*sin(t*.355+variant)+.25*cos(t*.241)
            key.keyframe_insert(data_path='value',frame=frame)
    keys.animation_data.action.name=ob.name+'_gust'

def domestic():
    material('leaf_light',(.178,.354,.068),.388,0,'clean')
    for k in ('leaf','darkleaf','bamboo','leaf_light'):
        nt=materials[k].node_tree
        p=craft.principled(materials[k])
        tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
        nt.links.new(p.inputs['Base Color'].links[0].from_socket,tr.inputs['Color'])
        output=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=.272
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(tr.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],output.inputs['Surface'])
    z=base.FLOORS[1]
    planter(-4.107,.793,z+.543,0)
    planter(-7.341,.552,z+.329,1)
    planter(-9.547,1.041,z+.798,2)


CHARS.update({
    '\u4eba':['50 43 36 19','44 66 99'],
    '\u53c2':['40 22 82','61 83','14 94','52 36 16','64 75 96','55 36','66 47','87 59 29'],
    '\u7518':['12 92','31 39','71 79','35 75','38 78'],
    '\u8349':['11 91','30 32','70 72','23 26','23 83 86','24 84','26 86','17 97','56 59'],
    '\u5c71':['50 58','13 19','14 18 98','93 99'],
    '\u5ddd':['11 16 09','51 58','91 99'],
    '\u8d1d':['21 27','21 81 87','53 56 48 19','67 99'],
    '\u5f53':['12 33','50 54','92 73','14 84 89','16 86','19 89'],
    '\u5f52':['13 17','31 36 19','52 92 99','55 95','49 99'],
    '\u767d':['51 32','22 29','22 82 89','25 85','29 89'],
    '\u672f':['13 93','50 59','54 37 18','54 76 98','71 82'],
    '\u5927':['14 94','51 55 37 19','55 77 99'],
    '\u9ec4':['12 92','30 34','70 74','04 94','25 28','25 85 88','26 86','28 88','54 58','38 19','78 99'],
    '\u53f6':['11 18','11 41 48','17 47','54 94','71 79'],
})
# Licorice, yam, fritillaria, angelica, atractylodes, rhubarb and ginseng
LABELS=('\u7518\u8349','\u5c71\u836f','\u5ddd\u8d1d','\u5f53\u5f52','\u767d\u672f','\u5927\u9ec4','\u4eba\u53c2','\u7518\u8349','\u5c71\u836f','\u4eba\u53c2')


# ---- Drawer labels, herbs and pharmacy counter

def ink(s,x,y,z,size,m='wood',thick=1.26):
    """Flat painted calligraphy on paper. Ink has no extrusion."""
    for i,c in enumerate(s):
        X=x+(i-(len(s)-1)/2)*size*1.14
        def emit(pts):
            add([(X+size*p.x,y,z-size*p.y) for p in pts],[(0,1,2,3,4,5)],m)
        brush(c,emit,thick)

def balance(x,y,z):
    begin('Apothecary_balance')
    # Central post & swinging beam with counterweighted pans.
    profile(x,y,z,[(.086,0),(.108,.007),(.105,.019),(.074,.023),(.044,.049),(.028,.055)],'brass',18)
    cyl(x,y,z+.053,.017,.463,'brass',12)
    for t in (.093,.319,.473,.522):
        cyl(x,y,z+t,.026,.014,'brass',14)
    cyl(x,y,z+.527,.014,.065,'brass',10,.004)
    box(x,y-.025,z+.469,.534,.023,.031,'brass',.002,(0,.085,0))
    rod((x,y-.045,z+.469),(x-.018,y-.045,z+.239),.005,'iron')
    head(x,y-.054,z+.469,.016,'chrome')
    for s in (-1,1):
        X=x+s*.244
        Y=y-.025
        Z=z+.461-.021*s
        loop(X,Y,Z-.031,.025,.032,.004,'brass',12)
        for t in range(3):
            a=t*tau/3+.34
            rod((X,Y,Z-.052),(X+.123*cos(a),Y+.123*sin(a),Z-.274),.003,'brass',5)
        profile(X,Y,Z-.343,[(.012,.004),(.067,.018),(.103,.037),(.129,.064),(.131,.073),(.119,.068),
                               (.091,.042),(.053,.024),(.011,.018)],'brass',24)
        if s==1:
            for dx,dy,h in ((0,0,.071),(.051,.032,.038),(-.046,-.019,.047)):
                cyl(X+dx,Y+dy,Z-.315,.023,h,'iron',8,.02)
                cyl(X+dx,Y+dy,Z-.319+h,.014,.014,'tin',8)
        else:
            for t in range(39):
                dx=u(-.07,.07)
                dy=u(-.045,.045)
                top=Z-.291+u(-.009,.035)
                rod((X+dx,Y+dy,top),(X+dx+u(.002,.023),Y+dy-.013,top+.012),
                    u(.008,.018),pick(['straw','oak','flax','wine']),5)

def hanging_herbs(x,y,z,n):
    # Dried roots and bulbs on a plaited rush cord.
    length=u(.431,.677)
    rod((x,y,z),(x,y,z-length),.006,'straw',6)
    for i in range(n):
        t=(i+.5)/n
        a=i*2.399
        p=V((x,y,z-length*t))
        b=V((cos(a),sin(a),0))
        d=p+.063*b
        m=pick(['paper','flax','straw','oat'])
        rod(p,d,.006,'straw',5)
        for j in range(5):
            v=V((cos(tau*j/5),sin(tau*j/5),0))
            rod(d,d+.021*v+V((0,0,-.052)),.007,m,6,.023)
            rod(d+.021*v+V((0,0,-.052)),d+V((0,0,-.078)),.023,m,6,.008)
        for j in range(4):
            rod(d+V((0,0,-.068)),d+V((u(-.016,.016),u(-.016,.016),u(-.118,-.09))),.002,'straw',4)

def new_pharmacy():
    begin('Apothecary_joinery')
    x=-10.69
    for q in range(4):
        X=x+(q-1.5)*.587
        box(X,-.196,.579,.562,.061,.722,'walnut',.006)
        box(X,-.234,.579,.495,.029,.635,'woodgrain',.004)
        for s in (-1,1):
            box(X+s*.229,-.254,.578,.012,.016,.609,'brass')
            box(X,-.254,.58+s*.297,.471,.016,.012,'brass')
            for t in (-1,1):
                box(X+s*.203,-.257,.578+t*.266,.053,.025,.056,'toffee',0,(0,.785,0))
        box(X,-.257,.577,.288,.027,.288,'walnut',.002,(0,pi*.25,0))
        box(X,-.275,.577,.259,.017,.259,'wine',.001,(0,pi*.25,0))
        character('\u4ec1\u548c\u4e2d\u836f'[q],X,-.284,.572,.222,.223,'flax',1.03)  # Renhe Pharmacy
    for z in (.226,.953,.993):
        box(x,-.242,z,2.462,.084,.053,'woodgrain',.004)
    box(x,-.19,.178,2.419,.142,.113,'soot',.004)
    # Two sample trays, a ready packet and a worn steel scale.
    X=-10.824
    balance(X,-.021,1.065)
    begin('Apothecary_counter')
    for X,Y,H,D,M,k in [(-11.308,.187,.284,.184,'rice',2),(-11.576,.054,.373,.229,'wood',2),
                    (-11.71,-.079,.207,.172,'rice',2),(-11.401,-.105,.188,.153,'cobalt',2),
                    (-10.238,.145,.357,.242,'wood',2),(-10.213,-.053,.207,.175,'rice',2),
                    (-10.01,.197,.401,.163,'bottle',1),(-9.68,.126,.27,.186,'rice',2)]:
        container(X,Y,1.064,D,H,k,M,'paper')
    for i in range(4):
        container(-9.928+u(-.033,.051),-.045+u(-.018,.035),1.064+i*.067,.229,.067,3,pick(['flax','paper']),'wine')
    for i in range(3):
        X=x+u(-.094,.33)
        box(X,-.164,1.069+i*.006,.351,.119,.007,pick(['paper','rose','flax']),0,(0,0,u(-.12,.152)))
    hanging_herbs(-11.705,-.112,2.316,11)
    hanging_herbs(-11.512,-.118,2.318,8)
    hanging_herbs(-9.528,-.097,2.316,13)


CHARS.update({
    '\u5145':['40 51','12 92','42 24 84','73 85','45 37 19','65 68 79 99 98'],
    '\u6c14':['21 13','22 92','33 83','15 75 77 89 99 98'],
    '\u5206':['41 23 04','61 73 94','25 85 89 79','45 47 29'],
    '\u89d2':['31 13','32 72 54','24 27 19','24 84 89 79','25 85','27 87','54 59'],
    '\u4e8c':['22 82','18 98'],
})


# ---- Repair tariffs, compressed air and small stock

def chalkboard():
    begin('Workshop_tariff')
    # Hooked low on the gate stile, rain-scarred chalk writing.
    x,y,z=-6.859,-.264,.531
    w,h=.659,.431
    box(x,y,z,w,.037,h,'rubber',.003)
    for s in (-1,1):
        box(x+s*w/2,y,z,.031,.054,h+.047,'toffee',.003)
        box(x,y,z+s*h/2,w,.054,.021,'woodgrain',.002)
        line((x+s*.222,y,z+.222),(x+s*.074,-.117,.882),.029,.005,'straw',7)
        for t in (-1,1):
            head(x+s*w*.5,y-.027,z+t*h*.482,.008,'iron',True)
    # Tire repair for 2 jiao and inflation for 5 fen
    for j,t in enumerate(['\u8865\u80ce\u4e8c\u89d2','\u5145\u6c14\u4e94\u5206']):
        ink(t,x,y-.022,z+.092-j*.176,.132,'paper',.88)
    box(x,y-.021,z,.558,.004,.005,'lime')
    for i in range(67):
        X=x+u(-.303,.303)
        Z=z+u(-.188,.188)
        box(X,y-.021,Z,u(.003,.038),.002,u(.0007,.0028),pick(['cement','patch','soot']),0,(0,u(-.27,.17),0))
    box(x-.103,y-.052,z-.21,.188,.068,.022,'oak',.002)
    rod((x-.104,y-.072,z-.195),(x-.022,y-.068,z-.194),.006,'lime')
    rod((x-.184,y-.073,z-.196),(x-.142,y-.07,z-.196),.006,'rose')

def gauge(x,y,z,r):
    # Spring manometer, brazen needle, fine dial divisions.
    rod((x,y+.082,z),(x,y,z),r,'iron',32)
    rod((x,y+.01,z),(x,y-.009,z),r*1.018,'zinc',32)
    rod((x,y-.005,z),(x,y-.011,z),r*.923,'soot',32)
    rod((x,y-.008,z),(x,y-.014,z),r*.861,'rice',32)
    for i in range(41):
        a=-.695+4.538*i/40
        length=.152 if i%5==0 else .082
        box(x+r*.71*cos(a),y-.016,z+r*.71*sin(a),r*length,.002,r*.034,
            'iron' if i>9 else 'wine',0,(0,-a,0))
    for j in range(5):
        a=-.65+4.481*j/4
        ink(str(4-j),x+.049*cos(a),y-.018,z+.049*sin(a),.019,'iron')
    rod((x+.016,y-.019,z-.012),(x-.064,y-.019,z+.041),.0034,'red',5,.0012)
    head(x,y-.019,z,.009,'brass')
    loop(x,y-.01,z,r*.908,r*.908,.006,'brass',36,6)

def compressor(x,y,z):
    # Blue portable air receiver balanced on two foot brackets.
    begin('Receiver')
    for t in (-1,1):
        X=x+t*.24
        box(X,y,z+.026,.06,.286,.046,'iron',.004)
        for s in (-1,1):
            box(X,y+.062*s,z+.074,.043,.037,.113,'tin',.002,(s*.34,0,0))
        rod((x+t*.315,y,z+.222),(x+t*.37,y,z+.222),.163,'blue',26,.144)
        rod((x+t*.37,y,z+.222),(x+t*.417,y,z+.222),.144,'blue',26,.095)
        rod((x+t*.417,y,z+.222),(x+t*.434,y,z+.222),.095,'blue',26,.03)
        rod((X,y,z+.222),(X+.013,y,z+.222),.169,'iron',26)
    rod((x-.319,y,z+.222),(x+.319,y,z+.222),.164,'blue',26)
    for i in range(50):
        X=x+u(-.324,.31)
        a=u(-.833,.833)
        Y=y-.164*cos(a)
        Z=z+.222+.164*sin(a)
        box(X,Y,Z,u(.004,.037),.004,u(.001,.009),pick(['rust','tin','denim']),0,(-a,u(-.39,.21),0))
    box(x,y-.163,z+.222,.281,.012,.096,'paper',.002)
    ink('\u5145\u6c14',x,y-.172,z+.225,.074,'wine')  # Tire inflation
    # Ribbed air pump, motor cage, unloader valve and gauge.
    box(x,y,z+.395,.503,.198,.038,'iron',.003)
    rod((x-.196,y,z+.498),(x+.016,y,z+.498),.089,'rust',16)
    for i in range(11):
        rod((x-.201+i*.019,y,z+.498),(x-.194+i*.019,y,z+.498),.098,'tin',18)
    cyl(x+.106,y,z+.4,.059,.181,'iron')
    for k in range(7):
        cyl(x+.106,y,z+.446+k*.022,.075,.012,'tin')
    cyl(x+.102,y,z+.588,.042,.034,'brass')
    for t in (-1,1):
        box(x+.105+.059*t,y,z+.515,.011,.114,.164,'iron')
    path([(x+.112,y,z+.617),(x+.216,y,z+.646),(x+.281,y,z+.586),
          (x+.282,y,z+.379)],.011,'brass')
    cyl(x+.281,y,z+.544,.023,.113,'brass',8)
    gauge(x+.281,y-.061,z+.699,.104)
    path([(x+.279,y,z+.559),(x+.39,y-.005,z+.579),(x+.438,y-.015,z+.474),
          (x+.432,y-.054,z+.278),(x+.439,y-.156,z+.206),(x+.391,y-.18,z+.12)],.012,'rubber')
    for j in range(3):
        loop(x+.341+j*.019,y-.199-j*.017,z+.257,.174,.229,.011,'rubber',28,6,.15-.072*j)

def extras():
    chalkboard()
    compressor(-5.956,-.499,G)
    begin('Small_parts')
    # A string of loose headset cups, and bagged spares clipped over the board.
    for i in range(2):
        x=-4.108+i*.108
        z=1.798-i*.062
        rod((x,.458,z),(x,.261,z),.005,'tin')
        for j in range(7):
            loop(x,.302-.012*j,z-.052-.007*j,.045,.045,.005,'chrome' if j%2 else 'iron',18,6,.08*j)
        line((x,.38,z+.01),(x,.19,z-.14),.034,.005,'straw')
    # Repair tags tied to the spare parts.
    for X,Y,Z in [(-5.64,.278,1.518),(-4.138,.189,1.65),(-6.98,-.474,1.376)]:
        line((X+.019,Y+.041,Z+.129),(X,Y,Z+.039),.021,.003,'straw',6)
        box(X,Y,Z,.081,.003,.107,'paper',0,(0,.071,0))
        ink('5' if X<-6 else '4' if X<-5 else '2',X,Y-.003,Z,.045,'wine')
        box(X,Y-.004,Z-.033,.057,.002,.005,'iron')
    # Unclaimed broken chain in the front corner.
    for j in range(21):
        t=j/20
        x=-4.611+t*.348
        y=-.071+.021*sin(t*7)
        cyl(x,y,WORKTOP-.001,.0088,.01,'iron',8)
        cyl(x,y,WORKTOP+.009,.0042,.001,'tin',6)
        if j:
            rod((x,y,WORKTOP+.008),old,.0035,'rust',5)
        old=(x,y,WORKTOP+.008)



# ---- Window finishes and tile details

def window_lighting():
    """Behind reeded glass, a lamp falls off towards the sill and brush curtains.
    Keep small window sources out of light sampling.
    """
    for k in ('cream','amber','mint','ember'):
        m=materials[k]
        p=craft.principled(m)
        nt=m.node_tree
        op=lambda *args:craft._math(nt,*args)
        geo=nt.nodes.new('ShaderNodeNewGeometry')
        a=nt.nodes.new('ShaderNodeVectorMath')
        a.operation='MULTIPLY'
        a.inputs[1].default_value=(9.,.3,.55)
        nt.links.new(geo.outputs['Position'],a.inputs[0])
        broad=craft._noise(nt,1.013,1.75,54,geo.outputs['Position']).outputs[0]
        drapes=craft._noise(nt,1.71,1.15,8,a.outputs[0]).outputs[0]
        dark=op('MULTIPLY',op('SUBTRACT',broad,.269),2.153,True)
        fac=op('ADD',op('MULTIPLY',dark,.646),op('MULTIPLY',drapes,.354))
        src=p.inputs['Emission Color'].links[0].from_socket
        warm=craft._mix_color(nt,fac,(.077,.045,.031),src)
        nt.links.new(warm,p.inputs['Emission Color'])
        # Slight change behind the cream panes, like a thin moving curtain.
        if k=='cream':
            for t,b in ((1,.89),(17,.87),(29,.814),(41,.681),(56,.812),(64,.975),
                        (77,.922),(92,.741),(101,.704),(114,.961),(120,.978)):
                p.inputs['Emission Strength'].default_value=b
                p.inputs['Emission Strength'].keyframe_insert(data_path='default_value',frame=t)
            nt.animation_data.action.name='WEST_Room_fade'

def window_carpentry():
    """Small contact details and repairs unique to each of the inhabited facades."""
    for j in (2,3):
        begin('Latches_%d'%j)
        a,b,H,d=ROW[j]
        for k,n in enumerate(BAYS[j]):
            z=base.FLOORS[k+1]
            top=base.FLOORS[k+2] if k<len(BAYS[j])-1 else H
            y=.15 if j==2 else .71
            for i in range(n):
                w=(b-a-.66)/n-.14
                X=a+.33+(i+.5)*(w+.14)
                low=z+(.117 if i==1 else .53 if j==2 else .548)
                h=top-(.5 if j==2 else .68)-low
                Z=low+h*.38
                # Brass lever and old hinge screws.
                box(X,y-.159,Z,.056,.015,.128,'rust',.002)
                rod((X,y-.163,Z),(X,y-.208,Z),.015,'brass')
                rod((X,y-.203,Z),(X+.092,y-.21,Z-.016),.012,'brass',9,.008)
                for s in (-1,1):
                    head(X,y-.169,Z+.049*s,.006,'zinc')
                    x=X+s*w*.481
                    for t in (.103,.48):
                        cyl(x,y-.199,low+h*t,.017,.117,'iron',8)
                        cyl(x,y-.199,low+h*t+.096,.019,.023,'brass',9)
                    if i!=1:
                        damp(x,y-.002,low-.054,.084,.347,'patch')
                # Decorative blue enamel transom corners with half-height mullions.
                for t in (-1,1):
                    xx=X+t*w*.338
                    box(xx,y-.157,low+h*.839,.117,.014,.117,'sea' if j==2 else 'bottle',0,(0,.785,0))
                    box(xx,y-.166,low+h*.839,.079,.014,.079,'flax',0,(0,.785,0))
                if i==1:
                    box(X,y-.155,low+.191,w-.061,.038,.364,'woodgrain',.002)
                    for s in (-1,1):
                        box(X+s*w*.231,y-.186,low+.191,w*.383,.03,.262,'walnut',.003)

def cornice(j):
    a,b,h,d=ROW[j]
    begin('Cornice_%d'%j)
    z=base.FLOORS[1]
    for k in range(len(BAYS[j])):
        z=base.FLOORS[1+k]
        # Stepped pilaster feet and corbels under the slab.
        for s in (-1,1):
            X=a+.197 if s<0 else b-.197
            for t in range(4):
                box(X,-.19-t*.028,z-.353+.051*t,.128+t*.04,.394+t*.063,.058,'cement',.003)
            box(X,-.212,z-.18,.303,.536,.048,'lime',.003)
            for i in range(4):
                box(X+(i-1.5)*.055,-.104,z+.184,.038,.189,.277,'patch',.002)
            for q in (.077,.311,.391):
                box(X,-.101,z+q,.271,.208,.052,'cement',.003)
        # Frieze of glazed vent-rosettes in the slab lip.
        n=round((b-a)/.261)
        pitch=(b-a-.18)/n
        for i in range(n):
            x=a+.09+pitch*(i+.5)
            if i in (4,9+j): continue
            if not k and j in LOST and int((x-a)*84/(b-a)) in LOST[j]: continue
            box(x,-.659,z-.04,.076,.02,.076,'bottle' if j==3 else 'cobalt',0,(0,.785,0))
            for q in (-1,1):
                if j==3 and q==1 and i in (3,9,16): continue
                box(x+.029*q,-.673,z-.044,.024,.009,.024,'rice',0,(0,.785,0))
                box(x,-.673,z-.043+.027*q,.021,.009,.021,'rice',0,(0,.785,0))
            head(x,-.677,z-.043,.011,'flax')
        for i in range(8):
            x=a+.234+u(0,b-a-.521)
            damp(x,-.666,z-.098,.133,.043,'stain')
        # A later section of rainwater lip and a broken edge.
        box(a+.849,-.659,z+.027,1.429,.067,.041,'tin',.002)
        for i in range(7):
            head(a+.211+.208*i,-.695,z+.023,.009,'rust')
        high=h if k==len(BAYS[j])-1 else base.FLOORS[k+2]
        for X in (a+.29,b-.32):
            for i in range(5):
                box(X,-.019,high-.71+.063*i,.096+.042*i,.059+.071*i,.076,'patch',.003)
    # Finishing caps run the full width above the tiled frieze.
    box((a+b)/2,-.107,h-.082,b-a-.08,.403,.102,'walnut',.004)

def fenestration():
    window_lighting()
    window_carpentry()
    cornice(2)
    cornice(3)


# ---- Bench and facade finishing details

def spare_chain(x,y,z,n):
    """Linked derailleur chain with pins and roller shoulders."""
    points=[]
    for t in range(n):
        a=t/n*tau
        points.append(V((x+.044*cos(a)+.008*sin(2*a),y+.016*sin(a+.4),z-.165+.164*sin(a))))
    for i,p in enumerate(points):
        q=points[(i+1)%n]
        normal=V((0,1,0))
        rod(p-.007*normal,p+.007*normal,.0067,'iron',7)
        r=.0052 if i%2 else .0071
        for s in (1,-1):
            rod(p+s*r*normal,q+s*r*normal,.0038,'tin' if s<0 else 'iron',6)
        head(*(p-.009*normal),.0039,'chrome')
    rod((x,.458,z),(x,y-.027,z),.008,'tin')
    head(x,y-.028,z,.012,'rust')

def parts_papers():
    begin('Workshop_paper')
    # Pinned repair slip with a diagram of a road wheel, tire size and arrow.
    x,y,z=-5.207,.447,1.438
    box(x,y,z,.269,.003,.206,'flax',0,(0,-.104,0))
    box(x+.005,y-.005,z+.005,.245,.002,.19,'paper',0,(0,-.154,0))
    for dx in (-.087,.079):
        box(x+dx,y-.009,z+.105+dx*.108,.034,.006,.064,'oat',0,(0,u(-.54,.54),0))
    X=x-.033
    loop(X,y-.009,z,.063,.063,.004,'wood',24,5)
    loop(X,y-.01,z,.052,.052,.002,'wood',24,4)
    for i in range(9):
        a=tau*i/9
        rod((X,y-.009,z),(X+.054*cos(a),y-.009,z+.054*sin(a)),.0015,'iron',4)
    ink('26',x+.069,y-.011,z+.047,.033,'wine')
    for i in range(4):
        box(x+.074,y-.011,z+.009-.013*i,.059+u(-.012,.025),.002,.004,'tin')
    # Inspection tag cords run to a pin on the pegboard.
    for X,Y,Z in ((-5.64,.278,1.518),(-4.138,.189,1.65),(-6.98,-.474,1.376)):
        end=(X+.019,Y+.041,Z+.129)
        rod((X+.019,.465 if X>-6 else -.1,Z+.129),end,.005,'iron')
        head(*end,.009,'zinc')
        head(X,Y-.002,Z+.038,.006,'brass')
    # Postcard under the spring clip, tucked between uprights.
    x,z=-5.781,1.481
    box(x,.459,z,.16,.007,.226,'rose',0,(0,.143,0))
    box(x,.452,z+.052,.141,.003,.101,'paper',0,(0,.14,0))
    ink('\u81ea\u884c\u8f66',x,.448,z+.061,.042,'wine')  # Bicycle
    box(x-.017,.442,z+.102,.05,.034,.057,'tin',.001)
    for t in range(4):
        box(x,.45,z-.017-.014*t,.099,.004,.006,'wood',0,(0,.14,0))
    spare_chain(-4.564,.223,1.832,44)
    spare_chain(-6.203,.121,2.097,44)
    # Two square patch envelopes attached to the lower green rail.
    for i in range(2):
        X=-6.301-.094*i
        box(X,.297,1.616-.038*i,.124,.034,.191,'mustard' if i==0 else 'red',.002,(0,.198-.431*i,0))
        line((X,.301,1.673-.041*i),(X,.454,1.803),.037,.004,'straw')

def flag_ties():
    x,y,z=PENNANT_TOP
    begin('Pennant_hardware')
    for X in (x-.271,x+.248):
        rod((X-.014,y,z+.042),(X+.013,y,z+.042),.019,'brass',12)
    for t in (-.171,0,.171):
        # Tab rivets and split washers.
        loop(x+t,y-.018,z+.011,.008,.008,.003,'brass',12,5)
        head(x+t,y-.02,z+.011,.005,'rust')
    for dz in (.119,.386):
        box(x+.512,-.066,z+dz,.078,.137,.082,'iron_gate',.002)
        head(x+.509,-.137,z+dz,.012,'tin',True)
    line((x+.491,-.124,z+.124),(x+.167,y,z+.053),.027,.004,'straw')
    for i in range(6):
        rod((x+.019+i*.008,y-.02,z+.068),(x+.014+i*.008,y+.02,z+.018),.003,'flax',6)
    # Old tin electrical junction, tucked behind the red cotton.
    box(x+.327,-.154,z+.207,.155,.218,.144,'iron_gate',.003)
    box(x+.327,-.263,z+.207,.154,.029,.122,'zinc',.002)
    for s in (-.061,.061):
        for t in (-.046,.046):
            head(x+.327+s,-.281,z+.207+t,.008,'rust')
    loop(x+.327,-.289,z+.205,.037,.037,.003,'iron',18,5)
    path([(x+.308,-.19,z+.216),(x+.226,-.231,z+.201),(x+.20,-.239,z+.073),
          (x+.226,-.232,z-.041),(x+.286,-.18,z-.077),(x+.438,-.128,z-.023)],.007,'rubber')

def chippy_edges():
    """Physical nicks and thumb polish concentrated along handles and sliding tracks."""
    begin('Service_wear')
    for i in range(WORKBENCH_FLECKS):
        x=pick([-4.36,-5.956,-5.43,-3.99,-4.96])+u(-.11,.116)
        y=u(-.11,.262)
        r=u(.001,.006)
        m=pick(['brass','oak','walnut','iron','rubber','tin'])
        rod((x,y,WORKTOP-.0005),(x+u(.001,.014),y,WORKTOP+u(.0006,.004)),r,m,5,r*.43)
    # Drag of a ring against the doorway, gapped threshold grate and shim.
    for i in range(65):
        X=u(-7.683,-3.411)
        box(X,-.247,.18,u(.009,.046),u(.013,.078),.002,pick(['patch','lime','soot','cement']),0,(0,0,u(-.53,.21)))
    box(-6.001,-.224,.172,.747,.156,.024,'iron_gate',.002)
    for i in range(27):
        box(-6.334+i*.026,-.223,.185,.014,.096,.004,'coal')
    for X in (-6.341,-5.634):
        cyl(X,-.268,.186,.011,.005,'zinc',6)


def wet_hardware():
    """A broken line of beads under projecting ledges. Keep them small and sparse."""
    rain=material('rain',(.266,.329,.32),.134,.093,'clear')
    p=craft.principled(rain)
    p.inputs['Transmission Weight'].default_value=.739
    p.inputs['IOR'].default_value=1.334
    p.inputs['Coat Weight'].default_value=.353
    p.inputs['Coat Roughness'].default_value=.068
    bump=p.inputs['Normal'].links[0].from_node
    bump.inputs['Strength'].default_value=.03
    begin('Rain_beads')
    def bead(x,y,z,r,length):
        profile(x,y,z,[(r*.16,-length),(r*.851,-length*.854),(r,-length*.599),
                       (r*.733,-length*.25),(r*1.24,.001)],'rain',7)
    for j in (2,3):
        a,b,h,d=ROW[j]
        x=b-.54 if j==2 else a+.40
        z=2.58 if j==2 else 2.197
        for i in range(15):
            Y=u(-.811,-.328)
            r=u(.0019,.0057)
            bead(x+.061,Y,z-.523,r,r*u(1.57,3.19))
            # Water left on the painted vertical lips after the rain.
            X=x+.054
            Y=u(-.776,-.354)
            Z=z+u(-.421,.417)
            profile(X,Y,Z,[(r*.17,-.005),(r,-.001),(r*.88,.002),(r*.22,.006)],'rain',7)
        for i in range(GUTTER_BEADS):
            X=u(a+.073,b-.137)
            r=u(.0019,.0059)
            bead(X,-.66,base.FLOORS[1]-.149,r,r*u(1.53,3.01))
        for i in range(13):
            X=u(a+.267,b-.274)
            r=u(.002,.0059)
            bead(X,-.219,2.776,r,r*u(1.64,3.83))
    for i in range(7):
        X=-3.715+u(-.216,.198)
        bead(X,-.582,2.343,.003,.007)
    for i in range(8):
        x=ROW[3][0]+.067
        y=-.147
        r=u(.002,.004)
        Z=u(.211,2.2)
        profile(x,y,Z,[(r*.17,-.005),(r,-.001),(r*.88,.002),(r*.22,.006)],'rain',7)

def rail_repairs():
    """Repair sleeve at the third panel and wrapped joints on the balcony."""
    begin('Balcony_repairs')
    z=base.FLOORS[1]
    for j in (2,3):
        a,b,h,d=ROW[j]
        n=4
        w=(b-a-.38)/n
        for i in range(n):
            x=a+.19+(i+.5)*w
            for s in (-1,1):
                X=x+s*(w/2-.081)
                for Z in (.157,.819,.949):
                    box(X,-.563,z+Z,.063,.017,.042,'iron_gate',.001)
                    head(X,-.574,z+Z,.009,'rust')
                for t in range(3):
                    dx=X+u(-.043,.044)
                    box(dx,-.585,z+1.01+u(-.024,.017),u(.012,.049),.003,.004,
                        pick(['rust','tin','oak']),0,(0,u(-.21,.21),0))
            if i!=j: continue
            X=x-.153
            box(X,-.549,z+1.007,.194,.085,.078,'rust',.003)
            for t in (-1,1):
                box(X+t*.081,-.549,z+1.007,.019,.091,.081,'iron',.002)
                head(X+t*.081,-.599,z+1.009,.012,'zinc')
            for t in range(11):
                dx=X+u(-.061,.061)
                box(dx,-.595,z+.997+u(-.017,.017),u(.011,.023),.007,.004,'iron_gate')
            # Salvaged blue twine used instead of a bracket.
            X=x-.386
            for t in range(7):
                a0=X+t*.008
                loop(a0,-.55,z+1.006,.057,.055,.004,'denim' if t%3 else 'flax',12,5,pi/2+.113)
            path([(X+.023,-.583,z+1.011),(X+.028,-.611,z+.96),
                  (X-.016,-.608,z+.922),(X-.052,-.603,z+.783)],.005,'denim')

def hall_details():
    # An improvised thin timber sill shelf and reused household containers on the
    # far side of the terrace. Kept low for the silhouettes of the washing.
    begin('Loggia_stores')
    for x,w,y,z in ((-4.931,.656,.145,3.652),(-7.017,.879,.203,3.738),(-9.108,.831,-.033,3.735)):
        for s in (-1,1):
            box(x+s*(w/2-.046),y,(z+3.569)/2,.061,.209,z-3.569,'walnut',.002)
        box(x,y,z,w,.221,.032,'woodgrain',.003)
        for t in range(4):
            X=x+(t-1.5)*w*.226
            Y=y+u(-.028,.031)
            H=u(.131,.323)
            m=pick(['rice','wood','sea','blue','bottle'])
            container(X,Y,z+.015,w*u(.129,.195),H,pick([0,1,2]),m,'paper')
    # Enamel wash basin hanging from a nail.
    x,y,z=-3.876,-.118,4.981
    rod((-3.16,.029,z+.247),(-3.16,y+.094,z+.247),.019,'iron')
    rod((-3.16,y+.09,z+.247),(x,y+.09,z+.221),.013,'rust')
    rod((-3.18,.029,z+.591),(x+.086,y+.086,z+.229),.008,'iron')
    rod((x,y+.099,z+.22),(x,y-.029,z+.21),.009,'rust')
    rod((x,.341,z),(x,y,z),.116,'rice',32,.22)
    loop(x,y,z,.211,.211,.014,'cobalt',40,6)
    rod((x,y-.003,z),(x,y-.009,z),.174,'sea',32,.168)
    rod((x,y-.009,z),(x,y-.011,z),.129,'rice',32)
    for side in (-1,1):
        loop(x+side*.218,y+.023,z,.034,.046,.006,'tin',16,6)




def shop_hardware():
    """The gate is patched with a mismatched slide and padlock.
    Twisted ties hold the old tire bundle and spokes together.
    """
    begin('Grille_repairs')
    for x,z in ((-6.466,1.035),(-3.65,1.035),(-8.935,1.035)):
        # Flat keeper through the outer guide and an open lock body.
        box(x,-.168,z,.094,.018,.047,'iron_gate',.001)
        head(x-.027,-.184,z,.011,'zinc',True)
        loop(x+.019,-.181,z-.021,.026,.041,.006,'chrome',17,7,.357)
        box(x+.018,-.179,z-.076,.078,.046,.063,'brass',.003,(0,.143,.147))
        head(x+.019,-.205,z-.087,.01,'iron')
        box(x+.019,-.215,z-.087,.003,.003,.01,'brass')
    for x in (-7.713,-7.181,-6.827,-3.399):
        for z in (.274,1.853):
            box(x,-.127,z,.066,.042,.147,'iron_gate',.002)
            for t in (-.049,.049):
                head(x,-.15,z+t,.011,'rust',True)
    # Two loose wire wraps and oxidised metal around a replaced section.
    for x in (-7.464,-7.118):
        for i in range(4):
            z=.731+.012*i
            path([(x-.038,-.035,z),(x-.04,-.136,z+.007),
                  (x+.031,-.143,z+.015),(x+.035,-.042,z+.016)],.004,'rust',5)
        path([(x,-.139,.769),(x+.041,-.191,.764),(x+.047,-.201,.724),
              (x+.036,-.188,.671)],.003,'tin',5)
    # Discarded tubes still have cinched paper sleeves and a manufacturer's size stamp.
    for i in (0,1):
        X=-7.259+i*.034
        Y=-.49-.04*i
        Z=1.143+.054*i
        ink(('26','28')[i],X+.04,Y-.062,Z-.005,.033,'wine')
        for dx in (-.081,.07):
            for t in range(2):
                x=X+dx+t*.006
                path([(x,Y-.06,Z-.036),(x,Y-.059,Z+.032),(x,Y+.038,Z+.036),
                      (x,Y+.039,Z-.032),(x,Y-.06,Z-.036)],.0024,'straw',5)
    # Brass ferrules and split rings under the hanging-tool rail.
    for x in (-6.323,-6.642,-6.901,-7.172,-7.523):
        loop(x,-.228,1.719,.021,.032,.004,'brass',12,6,.418)
        head(x,-.228,1.741,.007,'tin')
    # Broken grout and a hairline crack around the drain anchors.
    for X in (-8.226,-7.944,-3.113):
        p=V((X,-.056,1.171))
        for i in range(9):
            q=p+V((u(-.046,.038),0,-u(.018,.071)))
            rod(p,q,.0023,'soot',4)
            p=q



# Only the front two courses of tile are large enough for individual edges.
LOST={3:{10,24,25,45,46,64,71,72},2:{9,57,58,64,76,77}}
def splinter(pts,y,d,m,side=False):
    # Polygons in local face coordinates; positive d is the skin depth.
    pts=list(pts)
    if sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(pts,pts[1:]+pts[:1]))<0:
        pts.reverse()
    n=len(pts)
    v=[(y-t,x,z) if side else (x,y+t,z) for t in (0,d) for x,z in pts]
    f=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    f.extend((i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n))
    add(v,f,m)

def flake(x,y,z,rx,rz,m,side=False,depth=.002,n=9):
    pts=[]
    for i in range(n):
        a=tau*(i+u(-.19,.19))/n
        size=u(.51,1.31)
        pts.append((x+rx*size*cos(a),z+rz*size*sin(a)))
    splinter(pts,y,depth,m,side)

def old_tile(j,k,i,x,z,w,col,angle):
    # Use an independent generator so local regrouting doesn't move the laundry.
    r=random.Random(9023+j*192+i)
    if i in LOST[j]:
        if i in (24,45,71,57,76):
            # One sheared corner remains in the grey bedding.
            splinter([(x-.5*w,z+.053),(x+.49*w,z+.053),(x+.41*w,z+.028),
                (x+.123*w,z+.024),(x+.216*w,z+.016),(x-.31*w,z-.011),
                (x-.48*w,z-.037)],-.653,.021,col)
        return
    if i in (18,19,39,40,67,78): col=r.choice(['rice','cobalt','bottle_blue','sea'])
    w-=r.uniform(.002,.004)+(.005 if i in (0,83) else 0)
    box(x+r.uniform(-.001,.001),-.643+r.uniform(-.0011,.0011),z,w,.021,.11,
        col,.0013,(r.uniform(-.021,.021),angle*1.4,r.uniform(-.013,.013)))

def spalled_frieze():
    R.seed(SEED+48)
    begin('Spalls')
    for j in (2,3):
        a,b,_,_=ROW[j]
        w=(b-a)/84
        # Patched stucco shows the notches left by the tiler's comb.
        for i in sorted(LOST[j]):
            x=a+(i+.5)*w
            box(x,-.636,3.516,w-.003,.005,.108,pick(['cement','moss','soot','patch']))
            for k in range(4):
                box(x+w*(k/4-.38),-.641,3.51,.005,.006,u(.068,.097),pick(['stain','patch','soot']),0,(0,u(-.081,.069),0))
            for k in range(4):
                flake(x+u(-.022,.021),-.645-.00034*k,u(3.474,3.549),u(.007,.018),u(.003,.014),pick(['cement','patch','moss']),depth=.007,n=7)
        # Hairline faults across glaze and the splayed lower edge, with loose
        # aggregate retained where flakes of topcoat lifted away.
        for i in ((5,16,25,31,42,46,61,69,72,80) if j==3 else (54,58,67,77,79)):
            X=a+(i+.5)*w
            last=(X,-.656,3.57)
            for t in range(8):
                P=(last[0]+u(-.011,.019),-.656,3.57-(t+1)*.0134)
                rod(last,P,u(.0012,.0024),'soot',4,cap=False)
                last=P
            q=pick(['moss','soot','stain','cement','stain'])
            flake(X,-.666,3.423,u(.043,.097),.019,q,depth=.006,n=21)
            for t in range(9):
                xx=X+u(-.09,.09)
                z=u(3.406,3.444)
                flake(xx,-.6673-t*.00025,z,u(.004,.03),u(.003,.013),pick([q,'patch','cement','lime']),depth=.004,n=7)
            if i in LOST[j]:
                # An old bolted plate under the break. Pitted zinc washers.
                box(X,-.674,3.423,.169,.019,.036,'iron_gate',.002,(0,u(-.039,.039),0))
                for s in (-1,1):
                    head(X+.061*s,-.685,3.423,.009,'rust',True)
        for i in ((4,11,26,34,41,55,63,74) if j==3 else (52,57,66,74)):
            X=a+(i+.5)*w
            damp(X,-.6556,3.563,u(.064,.134),u(.064,.105),'stain' if i%3 else 'moss')
            for t in range(6):
                flake(X+u(-.07,.074),-.658-t*.00022,3.56-u(.001,.023),
                      u(.005,.019),u(.004,.014),pick(['moss','rust','lime','soot']),n=6,depth=.007)
        # Nail blooms, split retaining strap and drips from the planter shelf.
        if j==3:
            for q in range(7):
                x=a+.211+.208*q
                flake(x,-.693,3.574,.024,.016,'rust',n=11)
                if q in (0,2,5):
                    damp(x,-.694,3.58,.024,.035,'rust')
                    damp(x,-.656,3.55,.034,.075,'rust')
                head(x,-.697,3.573,.0062,'zinc')
            for x in (-6.584,-4.389,-3.227):
                box(x,-.681,3.493,.032,.013,.167,'rust',.002,(0,.041,0))
                for s in (-1,1):
                    head(x+.002*s,-.688,3.493+s*.058,.009,'zinc',True)
                path([(x,-.681,3.417),(x,-.666,3.394),(x,-.518,3.405)],.007,'iron',6)
    # A short scupper, lightly furred with moss.
    x,z=-4.935,3.527
    begin('Outlet')
    box(x,-.666,z,.148,.032,.116,'patch',.004)
    for s in (-1,1):
        head(x+s*.059,-.684,z,.008,'iron')
    rod((x,-.655,z),(x,-.79,z-.021),.045,'verdigris',17,.051)
    rod((x,-.771,z-.018),(x,-.798,z-.022),.055,'rust',18)
    rod((x,-.789,z-.02),(x,-.8,z-.022),.042,'coal',18)
    loop(x,-.801,z-.022,.042,.042,.0042,'tin',20,5)
    for t in (-1,0,1):
        rod((x+.018*t,-.803,z-.062),(x+.018*t,-.803,z+.017),.003,'iron',6)
    damp(x,-.666,3.448,.172,.047,'moss')
    for t in range(7):
        A=x+u(-.032,.032)
        profile(A,-.793,z-.06+abs(A-x)*.32,[(.001,-u(.012,.024)),(.005,-.008),(.003,.001)],'rain',7)


# Sign painter's brush boundaries in a 100-square. The red enamel shows
# along one edge of these strokes where an earlier inscription was wider.
STROKES={
 '\u4fee':[
 [(21,3),(33,8),(31,12),(21,28),(10,41),(1,46),(8,36),(16,21)],
 [(14,32),(21,24),(24,32),(22,66),(22,91),(16,98),(13,95),(13,76)],
 [(29,24),(39,28),(37,55),(38,73),(32,83),(29,79)],
 [(56,3),(68,7),(65,11),(53,23),(43,31),(39,31),(48,19)],
 [(56,15),(77,13),(82,10),(92,18),(86,20),(73,32),(59,41),(42,46),(53,39),(65,31),(75,20),(55,22)],
 [(53,21),(70,31),(88,36),(99,37),(89,46),(78,43),(66,37),(51,25)],
 [(65,41),(74,46),(63,53),(48,59),(41,59),(55,51)],
 [(74,54),(83,60),(72,66),(55,73),(41,75),(55,68),(68,60)],
 [(86,67),(96,74),(87,79),(74,87),(55,93),(34,96),(48,90),(65,83),(77,75)]],
 '\u8f66':[
 [(5,23),(39,21),(78,18),(86,12),(95,21),(94,24),(78,24),(32,28),(8,31)],
 [(44,2),(58,8),(52,13),(29,47),(71,44),(79,39),(88,46),(86,50),(61,50),(28,54),(20,58),(14,48),(20,44),(35,24)],
 [(48,32),(60,34),(57,43),(56,68),(56,91),(51,98),(47,96),(46,77)],
 [(2,69),(41,66),(78,64),(88,57),(98,66),(97,70),(65,70),(24,73),(6,76)]]}

def brushboard(ch,x,y,z,w,h):
    for i,outline in enumerate(STROKES[ch]):
        for du,dz,depth,col in ((.008,-.011,.001,'walnut'),(0,0,.004,'ivory')):
            pts=[(y+(a-50)*w*.01+du,z+(50-b)*h*.01+dz) for a,b in outline]
            splinter(pts,x+depth+.000087*i,depth+.002,col,True)

def sign_age():
    begin('Lifted_enamel')
    R.seed(SEED+107)
    for x,z in ((-7.7,2.197),(-8.64,2.58)):
        y=-.564
        for sy in (-1,1):
            for sz in (-1,1):
                # Key fret around the screw rosette on the four corners.
                path([(x+.064,y+.223*sy,z+.355*sz),(x+.064,y+.179*sy,z+.355*sz),
                      (x+.064,y+.179*sy,z+.4*sz),(x+.064,y+.124*sy,z+.4*sz),
                      (x+.064,y+.124*sy,z+.454*sz)],.0038,'flax',5)
                rod((x+.054,y+.207*sy,z+.427*sz),(x+.063,y+.207*sy,z+.427*sz),.023,'rust',12,.019)
                for k in range(4):
                    X=y+sy*u(.153,.235)
                    Z=z+sz*u(.327,.452)
                    flake(X,x+.058+k*.00024,Z,u(.003,.012),u(.005,.021),pick(['iron','rust','wine','tin']),True,.008,7)
            # Chips extending under the cap, clustered along the rolled edge.
            for k in range(14):
                Y=y+u(-.218,.218)
                Z=z+sy*u(.467,.504)
                flake(Y,x+.053+k*.00013,Z,u(.002,.021),u(.003,.017),pick(['rust','iron','zinc','toffee']),True,.004,7)
            damp(x+.057,y+sy*.168,z+.495,.073,u(.109,.197),'rust',True)
            for i in range(5):
                Y=y+sy*u(.207,.24)
                Z=z+u(-.41,.41)
                rod((x+.061,Y,Z),(x+.061,Y-sy*u(.009,.034),Z+u(-.042,.057)),.0015,'toffee',4,.0004)
        for i in range(5):
            Y=y+u(-.19,.19)
            Z=z+u(-.37,.37)
            for h in range(6):
                flake(Y+u(-.018,.023),x+.057+h*.0001,Z+u(-.026,.023),u(.001,.009),u(.001,.008),pick(['rust','wine','toffee','iron']),True,.006,6)
        for i in range(2):
            Y=y+u(-.156,.107)
            Z=z+u(-.341,.153)
            for j in range(3):
                A=Y+u(-.013,.011)
                rod((x+.057,A,Z),(x+.057,A+u(.02,.06),Z+u(.043,.071)),.0019,'rust',5,.0004)
    begin('Fascia_edges')
    # Small wheel spokes, brass hub caps and glints of lost gilding on the name.
    for x in (-7.683,-3.417):
        for s in (-1,1):
            X=x+s*.112
            head(X,-.222,3.017,.018,'brass')
            for i in range(10):
                t=i*tau/10
                rod((X,-.21,3.017),(X+.079*cos(t),-.21,3.017+.079*sin(t)),.0038,'rust',4)
            for j in range(3):
                box(x,-.201,3.075+s*(.207+.013*j),.269-j*.061,.01,.006,'flax')
    for x in (-7.625,-6.63,-6.523,-6.073,-5.398,-4.868,-4.349,-3.72):
        # End-grain cracks and old nail holes, mostly near the joints.
        for j in range(3):
            a=x+u(-.071,.077)
            z=3.329-u(.003,.065)
            h=u(.042,.165)
            path([(a,-.19,z),(a+.006,-.19,z-h*.32),(a-.006,-.19,z-h*.66),(a-.004,-.19,z-h)],.0026,'walnut',4)
            head(a,-.19,z,.008,'rust')
        for j in range(8):
            flake(x+u(-.071,.077),-.19-.00013*j,2.832+u(-.009,.061),u(.003,.026),u(.003,.017),
                  pick(['walnut','soot','flax','cement']),depth=.006,n=6)
    for x in (-7.35,-5.202,-4.028):
        box(x,-.211,3.354,.083,.047,.076,'rust',.001)
        for a in (-.021,.021):
            head(x+a,-.237,3.354,.009,'zinc')
        damp(x,-.189,3.327,.132,.213,'stain')


def wet_hems():
    # A wicking front bound to the yarn coordinates, also in the moving folds.
    for key in ('Flowered_cotton','cotton','paper','denim','rose','wine'):
        m=materials[key]
        nt=m.node_tree
        p=craft.principled(m)
        att=nt.nodes.new('ShaderNodeAttribute')
        att.attribute_name='WEST_water'
        col=p.inputs['Base Color'].links[0].from_socket
        w=craft._math(nt,'MULTIPLY',att.outputs['Fac'],.56)
        nt.links.new(craft._mix_color(nt,w,col,(.031,.019,.012)),p.inputs['Base Color'])
        rough=p.inputs['Roughness'].links[0].from_socket
        nt.links.new(craft._math(nt,'SUBTRACT',rough,craft._math(nt,'MULTIPLY',w,.38)),p.inputs['Roughness'])

def gable_overlay():
    R.seed(SEED+11)
    begin('Leaks')
    x=-8.089
    # Render made good around the elbow of the added waste stack.
    flake(3.749,x+.017,7.409,.732,.447,'patch',True,.021,31)
    flake(3.759,x+.022,7.415,.679,.368,'cement',True,.009,27)
    for i in range(14):
        y=3.74+u(-.447,.477)
        z=7.469+u(-.264,.253)
        flake(y,x+.024+i*.00021,z,u(.07,.21),u(.01,.04),pick(['soot','patch','patch']),True,.008,9)
    for j,y in enumerate((.369,.417,.692,.766,1.042,1.49,1.844,1.978,2.21,2.685,2.746,
                          3.039,3.43,3.85,4.067,4.354,4.438,4.536)):
        z=(8.945-.369*y)+u(-.28,.31)
        if j in (4,5,6): z=7.953
        if j>11: z=7.5+u(-.126,.224)
        damp(x+.031 if j>9 else x+.004,y,z,u(.046,.214),u(.431,1.486),pick(['stain','moss','patch','soot','cement']),True)
    # Enamel clips on the stack, old improvised angles, taped wire loop.
    path([(x+.112,2.637,9.717),(x+.112,2.637,7.898),(x+.112,2.745,7.742),
          (x+.112,3.395,7.592),(x+.112,3.551,7.394),(x+.112,3.551,6.904)],.043,'iron_gate',11)
    for y,z in ((2.637,9.06),(2.637,8.177),(2.637,7.941),(3.551,7.372),(3.551,7.112)):
        box(x+.061,y,z,.118,.219,.037,'iron')
        cyl(x+.112,y,z-.036,.054,.071,'rust')
        cyl(x+.112,y,z-.014,.056,.018,'zinc')
        for s in (-1,1):
            rod((x+.11,y+s*.083,z),(x+.134,y+s*.083,z),.013,'brass',6)
    for i in range(2):
        a=(x+.156,.245,8.534+i*.087)
        for y,z in ((1.934,7.929),(3.124,7.524),(4.556,7.296)):
            b=(x+.169,y,z+i*.073)
            if not i:
                box(x+.099,y,z,.188,.038,.043,'iron')
                cyl(x+.159,y,z-.013,.028,.109,'rice',9)
            line(a,b,u(.06,.169),.009,'rubber' if i else 'iron',11)
            a=b
    for j in range(3):
        loop(x+.179+j*.014,1.95+j*.015,7.773,.124+j*.014,.224+j*.008,.009,'rubber',21,5,1.598)
    # Chipped roof flashing and old fasteners along the metal valance.
    for i in range(14):
        X=-7.841+i*.345
        flake(X,-.354,6.772,u(.016,.095),.02,pick(['stain','soot','rust','cement']),depth=.008,n=11)
        head(X,-.357,6.788,.011,'rust')
        if i%3:
            box(X,-.809,6.442,.039,.021,.058,'rust',0,(0,u(-.23,.13),0))
            head(X,-.821,6.441,.009,'zinc')
    for x in (-7.731,-5.143,-3.356):
        rod((x,-.157,6.291),(x,-.8,6.415),.016,'rust')
        box(x,-.155,6.308,.085,.068,.199,'iron_gate',.002)
        for t in (-.073,.073): head(x,-.192,6.308+t,.011,'rust')
    for a,b in ((-7.731,-5.143),(-5.143,-3.356)):
        line((a,-.785,6.419),(b,-.785,6.419),u(.054,.138),.007,'rubber')

def transom_repairs():
    R.seed(SEED+403)
    begin('Newsprint')
    for j in (2,3):
        a,b=ROW[j][:2]
        pitch=(b-a-.72)/12
        for i in ((5,9) if j==2 else (2,10)):
            X=a+.36+(i+.5)*pitch
            y=-.045 if j==2 else -.051
            col='toffee' if i in (2,9) else 'oat'
            box(X,y,2.526,pitch-.038,.013,.302,col,0,(0,.009,0))
            if col=='oat':
                paper_scrap(X,y-.007,2.524,pitch*.74,.288,'paper',True)
                for s in (-1,1):
                    box(X+s*.095,y-.016,2.66,.051,.006,.028,'flax',0,(0,.266*s,0))
            else:
                for n in range(3):
                    box(X,y-.008,2.43+n*.091,pitch-.035,.015,.009,'woodgrain')
                for s in (-1,1):
                    head(X+.114*s,y-.022,2.616,.008,'tin')
                    head(X+.114*s,y-.022,2.434,.009,'rust')
    # Old plywood has begun to curl at the edge of the brace.
    for dx in (-.03,.047):
        path([(-7.02+dx,-.105,2.682),(-6.987+dx,-.139,2.551),(-7.001+dx,-.082,2.405)],.006,'oak',5)


def drug_disc():
    # A single opal glass repeater, perched above the perpendicular sign.
    # It angles across the street. A failing contact dips the glow twice.
    begin('Opal_disc')
    lamp=material('Herbal',(.494,.703,.522),.294,0,'clean',.74)
    p=craft.principled(lamp)
    for f,b in ((1,.83),(26,.86),(27,.41),(29,.56),(30,.87),(88,.83),
                (89,.46),(91,.53),(92,.89),(96,.8),(120,.86)):
        p.inputs['Emission Strength'].default_value=b
        p.inputs['Emission Strength'].keyframe_insert(data_path='default_value',frame=f)
    lamp.node_tree.animation_data.action.name='WEST_Opal_contact'
    x,y,z=-8.265,-.269,2.994
    box(x,-.217,z,.128,.074,.273,'iron_gate',.003)
    line((-8.586,-.239,3.185),(x,-.235,z+.032),.156,.008,'rubber',12)
    # Local normal canted towards the stall.
    begin('Herb_globe')
    rod((0,.027,0),(0,-.031,0),.168,'petrol',40)
    rod((0,-.029,0),(0,-.044,0),.161,'tin',40,.153)
    rod((0,-.042,0),(0,-.052,0),.147,'Herbal',40,.139)
    loop(0,-.054,0,.123,.123,.0046,'jade',33,5)
    loop(0,-.054,0,.133,.133,.002,'jade',33,4)
    ink('\u836f',0,-.055,0,.194,'jade',1.26)  # Medicine
    for i in range(8):
        a=i*tau/8
        head(.154*cos(a),-.042,.154*sin(a),.006,'rust')
    vs,fs,ms=batches.pop(('Herb_globe',0))
    ob=mesh('Herb_globe',vs,fs,ms)
    ob.location=(x,y,z)
    ob.rotation_euler[2]=.481
    ob.scale=(.848,.848,.848)

def apothecary_stores():
    R.seed(SEED+872)
    begin('Dispensary')
    # Mortar & pestle, hand scales' weights, measuring spoons & old receipts.
    x,y,z=-10.55,.246,1.064
    profile(x,y,z,[(.073,0),(.078,.027),(.103,.064),(.114,.138),(.111,.148),(.097,.149),
                  (.089,.093),(.053,.052),(.016,.044)],'rice',20)
    cyl(x,y,z+.113,.112,.014,'cobalt',20)
    rod((x+.013,y,z+.091),(x-.107,y-.068,z+.296),.029,'oak',9,.02)
    for k in range(5):
        X=-10.487+k*.067
        Y=-.172+u(-.021,.021)
        H=.073-.009*k
        cyl(X,Y,z,.025,H,'brass',8,.022)
        cyl(X,Y,z+H,.012,.011,'zinc',8,.015)
    for i in range(3):
        X=-10.52+u(-.029,.031)
        box(X,-.054,z+.017+i*.034,.144,.091,.033,pick(['flax','rose','paper']),0,(0,0,u(-.29,.31)))
        box(X,-.054,z+.018+i*.034,.009,.15,.034,'wine',0,(0,0,u(-.34,.15)))
    # Stray loose labels with a stamp, a slim dispensing tray and jars.
    for k in range(5):
        box(-10.06+u(-.061,.072),-.174,z+.004*k,.21,.09,.005,pick(['rose','paper','cotton']),0,(0,0,u(-.19,.43)))
    cyl(-10.074,-.159,z+.021,.021,.012,'wine',9)
    cyl(-10.074,-.159,z+.033,.015,.052,'wood',10,.029)
    for k in range(3):
        container(-9.749+.096*k,-.151+u(-.024,.021),z,.079,u(.089,.181),1,pick(['bottle','woodgrain','cobalt']),'rose')
    # Herb packets sticking out of the open drawers.
    for i,t,ext in [(5,3,.127),(8,4,.127),(3,5,.089),(7,4,.102),(5,6,.067)]:
        a=-10.38+(i-4.5)*.29
        Y=.691-ext
        z=.645+(t+.5)*.208
        for j in range(3):
            box(a+u(-.084,.081),Y-.064-j*.004,z+.066,u(.024,.071),.005,u(.067,.147),
                pick(['paper','rose','flax','oat']),0,(u(-.48,-.27),u(-.34,.35),0))
        box(a,Y-.082,z+.089,.249,.039,.013,'oak')
        for j in range(9):
            X=a+u(-.109,.109)
            rod((X,Y-.074,z+.09),(X+u(-.018,.027),Y-.125,z+u(.038,.096)),.008,
                pick(['straw','moss','oak']),5,.003)
    # A suanpan with a running total, propped up on the counter end.
    x,y,z=-11.259,-.185,1.171
    for s in (-1,1):
        box(x+s*.199,y,z,.021,.041,.216,'wine',.002)
        box(x,y+s*.012,z+s*.097,.398,.039,.018,'wood',.002)
    box(x,y+.006,z+.031,.389,.031,.009,'oak')
    for j in range(10):
        a=x+(j-4.5)*.037
        rod((a,y-.012,z-.092),(a,y+.012,z+.091),.003,'brass',5)
        n=R.randint(0,5)
        for k in range(7):
            dz=.047+(k-5)*.02 if k>=5 else -.079+k*.017+(.019 if k>=n else 0)
            cyl(a,y+dz*.115,z+dz,.016,.013,'toffee' if j!=4 else 'wine',6)
    # Water bucket beside a fallen dipper, brush and broom.
    x,y,z=-9.295,-.311,G
    profile(x,y,z,[(.123,0),(.138,.026),(.17,.258),(.173,.27),(.16,.269),(.15,.073)],'tin',15)
    for h,r in ((.036,.145),(.248,.172)):
        cyl(x,y,z+h,r,.013,'rust',14)
    cyl(x,y,z+.255,.16,.003,'stain',15)
    loop(x,y-.133,z+.201,.167,.135,.005,'iron',19,5)
    for j in range(24):
        X=x+.237+u(-.119,.119)
        Y=y-.117+u(-.048,.049)
        rod((X,Y,z),(x+.173+u(-.029,.031),y-.064,z+.334),.014,pick(['oak','straw','flax']),5,.008)
    rod((x+.175,y-.069,z+.301),(x-.136,y+.105,z+1.359),.018,'oak',10)
    for k in range(5):
        cyl(x+.177,y-.069,z+.276+.011*k,.061-.005*k,.009,'wine',9)
    rod((x-.22,y-.233,z+.057),(x-.279,y-.297,z+.061),.055,'rice',10,.059)
    rod((x-.275,y-.294,z+.061),(x-.278,y-.298,z+.061),.051,'soot',10)
    rod((x-.234,y-.249,z+.064),(x-.103,y-.377,z+.024),.013,'oak',7)
    box(x-.051,y-.287,z+.009,.108,.059,.018,'woodgrain',0,(0,0,.61))
    for i in range(6):
        box(x-.074+.01*i,y-.298+.006*i,z+.034,.009,.052,.036,'straw',0,(0,0,.61))
    for j in range(3):
        box(x+.021+j*.064,y-.348,z+.002,.071,u(.049,.126),.004,pick(['paper','flax','rose']),0,(0,0,u(-.65,.89)))

def grille_interventions():
    R.seed(SEED+903)
    begin('Lattice_salvage')
    # Remnant tie tabs in the four gaps and a cranked bar to repair one gap.
    for x,z in ((-7.354,1.985),(-6.998,1.187),(-6.82,1.985),(-3.48,1.985)):
        for s in (-1,1):
            X=x+s*.081
            box(X,-.133,z+s*.168,.028,.009,.062,'rust',0,(0,.381,0))
            head(X,-.142,z+s*.173,.011,'zinc')
    path([(-6.909,-.144,1.802),(-6.823,-.178,1.952),(-6.776,-.191,1.989),
          (-6.754,-.179,2.104),(-6.731,-.149,2.163)],.013,'rust')
    for x in (-6.465,-3.656,-8.935):
        # Oily polish along the thumb rest and black crud around the handle.
        for j in range(14):
            flake(x+u(-.018,.019),-.16-.00039*j,1.182+u(-.107,.09),u(.003,.016),u(.009,.047),
                  pick(['rubber','iron','soot','rust']),depth=.008,n=6)
        for j in range(7):
            cyl(x,-.206,1.143+j*.012,.01,.011,'walnut' if j in (0,6) else 'rubber',7)
        head(x,-.169,1.262,.011,'zinc')
    # Torn posted notices left under the brass rail and over the join.
    for x,y,z,w,h,m in ((-6.602,-.147,2.051,.149,.274,'oat'),(-6.734,-.15,1.931,.127,.177,'rose'),
                        (-3.488,-.156,1.976,.122,.223,'paper'),(-8.978,-.162,1.753,.16,.184,'oat')):
        paper_scrap(x,y,z,w,h,m,True)
        box(x,y+.023,z+.054,w*.78,.046,h*.493,'wood')
        head(x,y-.004,z+.39*h,.007,'rust')
    for t in (-1,1):
        damp(-7.647,-.564+t*.207,2.625,.046,.431,'rust',True)
        damp(-7.886+t*.052,-.168,2.562,.045,.434,'stain')


def dated_pad(x,y,z):
    # Numbered tear-off block on tin backing, curled-up lower corner.
    box(x,y,z,.181,.011,.241,'wine',.002,(0,.033,0))
    box(x,y-.012,z-.021,.163,.018,.179,'paper')
    box(x,y-.024,z+.061,.17,.015,.022,'oxide_red')
    for i in (-1,1):
        head(x+i*.061,y-.034,z+.062,.006,'zinc')
    ink('28',x,y-.022,z-.012,.077,'wine',1.36)
    ink('1986',x,y-.009,z+.089,.033,'paper')
    for j in range(6):
        box(x+(j-2.5)*.023,y-.023,z-.068,.015,.003,.011,'oxide_red' if j==0 else 'iron')
    for j in range(3):
        box(x,y-.022,z-.082-j*.007,.139,.002,.002,'flax')
    splinter([(x+.081,z-.071),(x+.081,z-.109),(x+.04,z-.109)],y-.024,.004,'rose')
    add([(x+.081,y-.024,z-.071),(x+.04,y-.024,z-.109),(x+.042,y-.046,z-.075)],[(0,1,2)],'cotton')

def service_tag(x,y,z,num,idx):
    begin('Claim_chit')
    rod((0,0,0),(0,0,-.096),.0028,'straw',5)
    box(0,0,-.148,.078,.004,.115,'paper' if idx!=1 else 'mustard')
    for s in (-1,1):
        box(.036*s,-.003,-.148,.004,.001,.106,'wine')
    ink(num,0,-.003,-.144,.031,'iron')
    for k in range(2):
        box(0,-.003,-.179-k*.009,.051,.001,.003,'wine')
    head(0,-.003,-.098,.006,'brass')
    vs,fs,ms=batches.pop(('Claim_chit',0))
    ob=mesh('Claim_chit',vs,fs,ms)
    ob.location=(x,y,z)
    for f in range(-2,125,3):
        g=gust_value(f,6+idx)
        ob.rotation_euler=(-.12+.079*cos(f*.197+idx)-.27*g,
                           -.051-.25*g+.143*sin(f*.258+idx),.35*sin(f*.174+idx)+.24)
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    ob.animation_data.action.name=ob.name+'_breeze'

def flexible_tube(x,y,z):
    # One long uninflated tube laid over a nail, below a pale binding.
    # Sections flatten and twist near the nail and round out below.
    begin('Old_tube_hook')
    path([(x,-.055,z+.005),(x,y-.041,z),(x,y-.047,z+.05)],.008,'rust',8)
    box(x,-.092,z+.005,.087,.052,.096,'iron_gate',.003)
    head(x,-.123,z+.032,.008,'brass')
    begin('Hanging_tube')
    for j in (0,1):
        def loc(t):
            a=t*tau
            return V(((.131-.038*cos(a))*sin(a)-.011*j,.026*sin(a*2+j)+j*.023,(-.279+j*.024)*(1-cos(a))+.019))
        v=[]; f=[]
        for i in range(52):
            t=i/52
            P=loc(t)
            tangent=(loc(t+.002)-loc(t-.002)).normalized()
            xdir=V((0,1,0)).cross(tangent).normalized()
            ydir=tangent.cross(xdir)
            a=.82*sin(9*t+j)
            for k in range(8):
                A=tau*k/8
                p=P+.026*cos(A)*(xdir*cos(a)+ydir*sin(a))+.012*sin(A)*(ydir*cos(a)-xdir*sin(a))
                v.append(p)
                m=(i+1)%52*8
                f.append((i*8+k,i*8+(k+1)%8,m+(k+1)%8,m+k))
        add(v,f,'rubber' if not j else 'coal',smooth=len(f))
        t=.784-j*.02
        rod(loc(t),loc(t)+V((.037,-.032,.006)),.005,'brass',7)
    # Edges of the band curl out from the folds of the rubber.
    box(-.001,.009,-.181,.293,.094,.066,'flax',0,(0,.061,0))
    for d in (-1,1): box(-.001,.01,-.181+d*.026,.296,.096,.006,'wine',0,(0,.061,0))
    ink('28',.015,-.041,-.179,.041,'iron')
    vs,fs,ms=batches.pop(('Hanging_tube',0))
    ob=mesh('Hanging_tube',vs,fs,ms)
    ob.location=(x,y,z)
    for frame in range(-2,126,3):
        g=gust_value(frame,5)
        ob.rotation_euler=(-.036+.031*cos(frame*.183)-.055*g,.04*sin(frame*.194)-.069*g,.143+.079*cos(frame*.124)+.14*g)
        ob.keyframe_insert(data_path='rotation_euler',frame=frame)
    ob.animation_data.action.name='WEST_Loose_tube'

def repair_spares():
    R.seed(SEED+1007)
    # A salvaged drawer used as a shelf under the window fanlight.
    begin('Patch_drawer')
    x,y,z=-6.566,-.246,1.804
    box(x,y,z,.514,.187,.033,'woodgrain',.003)
    for s in (-1,1):
        box(x+s*.241,y,z+.046,.018,.183,.093,'toffee',.001,(0,.035*s,0))
        box(x+s*.181,y+.084,z+.047,.024,.031,.147,'rust')
        head(x+s*.181,y+.062,z+.108,.008,'chrome')
    box(x,y-.086,z+.025,.489,.021,.051,'jade',.002)
    for t in range(27):
        flake(x+u(-.23,.23),y-.097-t*.00001,z+.025+u(-.016,.016),u(.002,.021),u(.002,.007),
              pick(['walnut','flax','tin','iron']),n=5)
    # Flasks of rubber solution, valve caps in a tea tin, four card packets.
    for i in range(3):
        X=x-.193+.077*i
        container(X,y+u(-.011,.015),z+.016,.07,u(.112,.215),1,['wood','bottle','indigo'][i],'paper')
    X=x+.046
    cyl(X,y,z+.017,.047,.078,'tin')
    cyl(X,y,z+.035,.049,.046,'rose')
    cyl(X,y,z+.093,.046,.005,'iron')
    for i in range(13):
        px=X+u(-.027,.027)
        py=y+u(-.028,.028)
        rod((px,py,z+.091),(px+u(-.007,.011),py+.004,z+u(.107,.131)),.008,pick(['brass','rubber','chrome']),6)
    for i in range(4):
        box(x+.152+u(-.014,.012),y+u(-.019,.018),z+.029+i*.024,.109,.085,.025,
            pick(['wine','mustard','flax','paper']),0,(0,0,u(-.25,.29)))
    for i in range(2):
        X=x+.185-i*.073
        rod((X-.022,y-.042,z+.127),(X+.018,y-.039,z+.126),.011,'chrome',9)
        rod((X-.018,y-.042,z+.127),(X+.012,y-.039,z+.126),.012,'wine',9)
    # An old hand pump on its side held by clips. Plunger left partway out.
    X=-5.48
    Y=-.165
    Z=2.509
    for t in (-.159,.131):
        box(X+t,Y+.052,Z,.031,.11,.108,'rust',.001)
        loop(X+t,Y,Z,.034,.033,.006,'tin',12,5,pi/2)
    rod((X-.224,Y,Z),(X+.204,Y,Z),.027,'oxide_red',12)
    for t in (-.216,-.192,.162,.192):
        rod((X+t,Y,Z),(X+t+.018,Y,Z),.029,'brass',10)
    rod((X+.201,Y,Z),(X+.331,Y,Z),.009,'zinc',10)
    rod((X+.332,Y,Z-.067),(X+.332,Y,Z+.067),.013,'woodgrain',10,.019)
    line((X-.22,Y,Z),(X-.391,Y-.015,Z-.088),.168,.007,'rubber',12)
    rod((X-.391,Y-.015,Z-.089),(X-.403,Y-.015,Z-.048),.012,'brass')
    flexible_tube(-6.164,-.283,2.545)
    # Sheathed braided brake cables over a pair of nails and two brake pads.
    begin('Bowden_cables')
    for i in range(3):
        x=-4.641+i*.121
        y=-.198-.031*i
        z=2.542-.039*(i%2)
        rod((x,-.05,z),(x,y-.047,z),.007,'rust')
        head(x,y-.046,z,.011,'zinc')
        for j in range(2):
            loop(x-.007*j,y-.012*j,z-.113-.009*j,.101+j*.009,.119+.009*j,.006,
                 ('rubber','wine','tin')[i],23,5,.298)
        end=(x+.084,y-.011,z-.266)
        path([(x+.098,y,z-.083),(x+.116,y,z-.143),end],.006,'rubber')
        rod(end,(end[0]-.009,y-.014,end[2]-.018),.008,'chrome')
        box(x-.085,y-.013,z-.172,.035,.041,.049,'flax',0,(0,-.38,0))
    for i in range(2):
        x=-4.979+i*.087
        rod((x,-.053,2.499),(x,-.21,2.496),.005,'zinc')
        line((x,-.205,2.496),(x+.015,-.209,2.419),.008,.003,'straw',5)
        box(x+.012,-.209,2.403,.072,.029,.028,'iron',.003,(0,.281-.51*i,0))
        cyl(x+.012,-.209,2.412,.005,.024,'chrome')
    begin('Job_calendar')
    dated_pad(-3.489,-.199,1.747)
    # Fuse block, terminal boots, strain relief and an old waxed wire repair.
    x,y,z=-3.408,-.289,2.521
    for i in range(3):
        X=x+.031*(i-1)
        cyl(X,-.202,z+.052,.015,.052,'rice',9)
        cyl(X,-.202,z+.094,.01,.016,'brass',7)
        line((X,-.202,z+.104),(X-.088,-.21-i*.023,z+.237),.046,.004,'rubber',11)
    for i in range(12):
        flake(x+u(-.057,.061),y-.004-i*.00013,z+u(-.053,.051),u(.002,.015),u(.003,.009),
              pick(['rust','iron','tin']),depth=.017,n=6)
    for i in range(4):
        cyl(-3.511,-.231,2.549+.007*i,.012,.006,'flax',8)
    for x,y,z,num,i in ((-4.639,-.264,2.532,'14',0),(-6.335,-.341,1.821,'3',1),(-3.53,-.232,2.415,'6',2)):
        begin('Card_pins')
        rod((x,-.078,z),(x,y-.007,z),.005,'iron')
        head(x,y-.009,z,.008,'zinc')
        service_tag(x,y,z,num,i)


def rail_towel():
    # A cotton hand towel tucked over the patched handrail. The front and
    # return of the cloth are a single sheet, anchored along the top.
    x,y,z=-6.464,-.55,4.558
    uv=[]; fs=[]; ms=[]
    w=.443
    rows=[-.4,-.33,-.26,-.21,-.16,-.1,-.05,-.006,0,.006]
    rows+=[j/37 for j in range(1,38)]
    n=29
    for j,t in enumerate(rows):
        for i in range(n+1):
            s=i/n
            uv.append((s,t,0))
            if i*j:
                q=j*(n+1)+i
                fs.append((q-n-2,q-1,q,q-n-1))
                ms.append('flax' if j in (1,45) else 'cotton' if i in (1,n) else 'Checks')
    def quad(a,b,c,d,col):
        q=len(uv)
        uv.extend([a,b,c,d])
        fs.append((q,q+1,q+2,q+3))
        ms.append(col)
    for j in range(43):
        s=.019+.963*j/43
        length=u(.029,.068)
        drift=u(-.026,.028)
        for k in range(4):
            u0=s+drift*k/4+.008*sin(2.1*k+.76*j)
            u1=s+drift*(k+1)/4+.008*sin(2.1*(k+1)+.76*j)
            t=1+length*k/4
            quad((u0,t,0),(u0+.011,t,0),(u1+.007,t+length*.25,0),(u1,t+length*.25,0),
                 'flax' if j%4 else 'cotton')
    for i in range(2):
        s=.043 if i else .938
        for j in range(49):
            t=j/49
            quad((s,t,.002),(s+.006,t,.002),(s+.006,t+.011,.002),(s,t+.011,.002),'paper')
    def pose(frame):
        pts=[]
        for a,t,offset in uv:
            g=gust_value(frame,11*t)
            wind=sin(frame*.174-3*t+.73*a)
            wave=sin(a*19+t*4+.72*wind)+.42*sin(32*a-4*t+wind)+.21*sin(53*a+t*16)
            if t<=0:
                pts.append((x+(a-.5)*w+t*.05,y+.058*tanh(-t*219)+t*.025*wave,
                            z+.05+t*.861+.006*sin(a*24)+t*.1*(2*a-1)))
                continue
            dx=t**1.64*(.182*g+.056*wind+.014*sin(7*t))
            dy=-.062*tanh(229*t)-.143*t-t**1.8*(.045*g+.024*wind)+.023*wave*t**.57
            dy=max(-.336,dy)
            dz=(-.935+.156*(a-.52)-.031*wave)*t+.071*g*t*t+.028*sin(9*t+wind*3)*t
            pts.append((x+(a-.5)*w+dx,y+dy-offset,z+.05+dz+.006*sin(a*24)))
        return pts
    ob=mesh('Checked_towel',pose(1),fs,ms)
    map_uv(ob,uv,(3.72,8.14))
    for p in ob.data.polygons: p.use_smooth=True
    cloth_keys(ob,pose)
    begin('Linen_clip')
    for X in (x-.144,x+.092):
        box(X,y,z+.079,.025,.122,.021,'oak',.002,(.04,0,.12))
        box(X,y-.042,z+.067,.024,.023,.066,'flax',0,(.24,0,.12))
        rod((X-.019,y,z+.072),(X+.019,y,z+.072),.013,'tin',7)

def basin_print():
    # Worn enamel flowers on the pan hung above the loggia.
    begin('Pansies')
    R.seed(SEED+212)
    x,y,z=-3.876,-.131,4.981
    for d,e,r,m in ((-.029,-.056,.036,'wine'),(.056,-.003,.026,'oxide_red'),(-.01,.029,.019,'rose')):
        X,Z=x+d,z+e
        for j in range(6):
            a=j*tau/6
            flake(X+r*cos(a),y-j*.00015,Z+r*sin(a),r*.88,r*.836,m,depth=.004,n=8)
        flake(X,y-.002,Z,r*.66,r*.66,'mustard',depth=.004,n=9)
        rod((X,y,Z),(x-.039,y,z+.09),.0036,'jade',4)
        for j in range(3):
            q=V((X,y,Z)).lerp(V((x-.039,y,z+.09)),.324+j*.28)
            flake(q.x+(.012 if j%2 else -.012),y-.00027*j,q.z,.015,.008,'leaf',depth=.004,n=5)
    for i in range(11):
        a=u(0,tau)
        flake(x+.207*cos(a),-.134,z+.207*sin(a),u(.006,.018),u(.003,.008),'rust',depth=.011,n=7)


def air_flag():
    # The tyre rack is in front of the red flag from the stall's side.
    # The air service has its own little cotton marker by the other jamb.
    x,y,z=-7.081,-.435,2.552
    begin('Pump_marker')
    box(x-.125,-.101,z+.064,.081,.076,.137,'rust',.002)
    for dz in (.016,.112):
        head(x-.125,-.148,z+dz,.011,'zinc',True)
    rod((x-.125,-.119,z+.067),(x-.129,y-.052,z+.034),.013,'iron')
    rod((x-.129,y-.052,z+.034),(x-.125,-.132,z+.116),.005,'rust')
    rod((x-.204,y-.082,z+.035),(x+.199,y+.0796,z+.035),.011,'oak',10)
    for i in (-1,1):
        X=x+i*.14
        Y=y+i*.056
        for dx in (-.011,0,.011):
            loop(X+dx,Y,z+.017,.015,.031,.0036,'flax',12,5,1.943)
        box(X,Y,z+.006,.021,.019,.049,'wine',.001)
        head(X,Y-.009,z+.002,.006,'brass')
    fabric('Pump_flag',x,y,z,.318,.754,'mustard','wine',2.7,True)

def key_hook():
    # Spare bicycle keys on a swivelling split ring under the junction.
    x,y,z=-3.36,-.383,2.211
    begin('Keeper')
    box(x,-.114,z+.028,.056,.195,.086,'rust',.002)
    head(x,-.214,z+.054,.009,'zinc',True)
    path([(x,-.161,z+.022),(x,y+.01,z),(x,y-.018,z+.005),(x,y-.017,z+.029)],.007,'tin',8)
    begin('Found_keys')
    for k in range(2):
        loop(0,k*.005,-.045,.043,.043,.0033,'chrome',25,6,.211)
    for i,(a,d,m,l) in enumerate([(-.40,-.011,'brass',.091),(-.126,.009,'tin',.057),(.17,.008,'chrome',.089),(.45,-.007,'zinc',.07)]):
        X=.042*sin(a*1.54)
        Z=-.053-.044*cos(a*1.54)
        loop(X,d,Z,.014,.017,.0048,m,15,5,.34)
        def point(t):
            return (X+sin(a)*t,d,Z-cos(a)*t)
        box(*point(.5*l+.013),.011,.005,l,m,0,(0,-a,0))
        for k in range(4):
            box(*point(l+.011-.006*k),u(.012,.021),.004,.004,m,0,(0,-a,0))
    # A cut corner on an old enamelled claim check.
    X,Y,Z=-.038,-.022,-.097
    loop(X,Y+.007,Z+.018,.014,.023,.0028,'brass',14,5,.653)
    box(X-.009,Y,Z-.038,.051,.008,.085,'oxide_red',0,(0,.129,0))
    head(X-.004,Y-.005,Z-.003,.005,'brass')
    ink('8',X-.01,Y-.006,Z-.045,.047,'ivory')
    vs,fs,ms=batches.pop(('Found_keys',0))
    ob=mesh('Found_keys',vs,fs,ms)
    ob.location=(x,y,z)
    for f in range(-2,126,3):
        g=gust_value(f,6)
        ob.rotation_euler=(-.05+.071*sin(f*.319)-.174*g,
                           -.12*g+.071*sin(f*.31-1),.39+.31*sin(f*.104)+g*.59)
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    ob.animation_data.action.name='WEST_Ring_swing'

def fern(x,z,phase):
    # Earth-filled enamel bowl caught in a doubled loop of old fencing wire.
    # Broken and sporing fronds arc out over the deep tile lip.
    begin('Fern_cradle')
    y=-.694
    for s in (-1,1):
        X=x+s*.105
        path([(X,-.534,z+.181),(X,-.546,z+.11),(X,-.647,z-.009),
              (X,-.775,z-.009),(X,-.824,z+.134)],.008,'iron',7)
        rod((X,-.556,z-.091),(X,-.779,z-.007),.008,'rust')
        for k in range(3):
            Z=z+.151+.009*k
            path([(X-.025,-.527,Z),(X-.026,-.578,Z+.004),
                  (X+.022,-.584,Z-.005),(X+.028,-.53,Z)],.0036,'rust',5)
    profile(x,y,z,[(.095,0),(.098,.024),(.123,.073),(.14,.172),(.137,.18)],'rice')
    for r,h,m in ((.104,.024,'indigo'),(.124,.072,'cobalt'),(.139,.148,'cobalt'),(.146,.17,'jade')):
        cyl(x,y,z+h,r,.017 if h==.17 else .009,m,22)
    cyl(x,y,z+.178,.131,.011,'soot',19)
    for i in range(9):
        a=pi+(i+.5)*pi/9
        box(x+.132*cos(a),y+.132*sin(a),z+.113,.041,.008,.039,
            'cobalt' if i%2 else 'sea',0,(0,.786,a+pi/2))
    begin('Sword_fern')
    for i in range(16):
        a=tau*i*.38197+phase
        outward=V((cos(a),.31*sin(a),0))
        high=u(.18,.34)
        reach=u(.19,.39)
        browned=i in (2,9,13)
        fall=u(.02,.24) if i%3 else u(.297,.544)
        if browned: fall+=.13
        O=V((x,y,z+.18))+outward*.063
        def node(t):
            return O+outward*(reach*t)+V((.013*sin(9*t+a),0,high*sin(pi*t*.87)-fall*t*t))
        n=12 if i%2 else 16
        last=O
        for j in range(1,n+1):
            t=j/n
            P=node(t)
            rod(last,P,.0031-.0016*t,'straw' if browned or i%4==1 else 'bamboo',5,cap=False)
            last=P
            if j<3: continue
            for s in (-1,1):
                A=P if s<0 else node(t-.031)
                length=(.025+.069*sin(pi*t)**.82)*u(.69,1.1)
                if browned and R.random()<.45: continue
                normal=V((-sin(a)*.67,.3*cos(a),.22*cos(7*t+a)))
                v=(s*normal+outward*.48+V((0,0,.22-t*.94)))*length
                width=V((.006*sin(3*a),.003,.013))*(1.23-.61*t)
                mid=A+v*.57+V((0,0,.008))
                pts=[A,mid-width,mid+V((0,-.006,0)),mid+width,A+v]
                add(pts,[(0,1,2),(0,2,3),(1,4,2),(2,4,3)],
                    pick(['oak','straw','moss']) if browned else pick(['leaf','darkleaf','leaf_light','bamboo','leaf_light']))
    vs,fs,ms=batches.pop(('Sword_fern',0))
    ob=mesh('Sword_fern',vs,fs,ms)
    ob.shape_key_add(name='Anchored')
    keys=ob.data.shape_keys
    keys.name=ob.name+'_motion'
    for k in (0,1):
        key=ob.shape_key_add(name='Gust'+str(k),from_mix=False)
        key.slider_min=-1
        for j,p in enumerate(vs):
            a,b,c=p
            d=math.hypot(a-x,c-z-.18)
            f=min(1,max(0,d-.079)*3.5)
            offset=(.085,-.018,.028*sin(a*12)) if not k else (.031*cos(9*c),.006,.035*sin(7*a+11*b))
            key.data[j].co=V(p)+V(offset)*f
        for frame in range(-1,127,4):
            t=frame+phase*5
            key.value=.16*sin(t*.15)+.807*gust_value(t,5) if not k else .66*cos(.245*t)+.26*sin(t*.477)
            key.keyframe_insert(data_path='value',frame=frame)
    keys.animation_data.action.name='WEST_Fern_wind'

def high_gable():
    # The lower portion of the patch is hidden by the mender's parapet.
    # Follow the older render to its crumbling edge higher up the gable.
    R.seed(SEED+129)
    x=-8.089
    begin('Rising_patch')
    flake(3.689,x+.013,8.52,.671,.581,'patch',True,.016,37)
    flake(3.749,x+.017,8.533,.613,.47,'cement',True,.007,31)
    for j in range(16):
        Y=u(3.22,4.286)
        Z=u(8.143,8.84)
        flake(Y,x+.021+.00023*j,Z,u(.041,.216),u(.014,.079),
              pick(['gable','cement','cement','patch','smoke']),True,.009,n=9)
    for j in range(6):
        y=3.147+.214*j
        damp(x+.028,y,8.922+u(-.204,.129),u(.061,.21),u(.318,.821),pick(['stain','cement','moss']),True)
    for j in range(6):
        # Soft fired brick and the ends of exposed metal ties.
        for i in range(3):
            if i==2 and j%3==0: continue
            y=4.752+.217*i+.109*(j%2)
            z=8.21+j*.086
            box(x+.019,y,z,.026,.211,.08,pick(['soot','cement','rust','patch','stain']),0,(u(-.03,.025),0,0))
    for y in (2.643,3.394,4.552,5.672):
        rod((x+.003,y,8.348),(x+.164,y,8.348),.014,'rust',6)
        cyl(x+.15,y,8.311,.028,.09,'iron_gate',8)
        cyl(x+.15,y,8.342,.036,.021,'rice',8)
    for j in range(2):
        for y,t in ((2.643,3.394),(3.394,4.552),(4.552,5.672)):
            line((x+.156,y,8.336+j*.031),(x+.156,t,8.336+j*.031),u(.041,.11)+j*.038,.007,
                 'rubber' if j==0 else 'rust',10)
    # Old paint rectangles, chipped to pieces under the eaves.
    for j,y in enumerate((.422,2.172,3.064,4.372,5.75,6.104)):
        z=8.37+u(-.41,.53)
        box(x+.002,y,z,.008,u(.186,.373),u(.26,.49),'gable' if j%2 else 'patch',0,(u(-.15,.12),0,0))
        for i in range(8):
            flake(y+u(-.108,.118),x+.008+i*.00023,z+u(-.178,.163),u(.013,.084),u(.004,.051),
                  pick(['patch','cement','gable','smoke']),True,.009,n=6)

def living_repairs():
    R.seed(SEED+54)
    # Binding and scrap paint on the other patched rails. A few faded
    # cloth ties remain where flower baskets hung in better weather.
    begin('Weathered_rail')
    for x in (-9.524,-9.094,-7.915,-6.734,-5.548,-4.362,-3.192):
        box(x,-.55,4.568,.104,.079,.087,pick(['iron_gate','wood','rust','tin']),.003,(0,u(-.07,.06),0))
        for s in (-1,1):
            head(x+s*.029,-.591,4.564,.01,'rust')
        for k in range(13):
            X=x+u(-.171,.147)
            Z=4.556+u(-.027,.023)
            flake(X,-.587-.00013*k,Z,u(.004,.032),u(.002,.008),pick(['rust','oak','tin','iron']),depth=.004,n=6)
    for x in (-7.777,-5.12,-4.642,-9.813):
        for t in range(4):
            loop(x+.012*t,-.546,4.56,.055,.054,.006,'flax' if t!=2 else 'wine',11,5,1.45+.048*t)
        path([(x+.031,-.595,4.576),(x+.048,-.624,4.533),(x+.011,-.637,4.462),
              (x+.027,-.622,4.398)],.007,'straw',5)
    # A rolled bamboo blind in the empty bay. Slats are not all the same
    # width or shade. The loose end of the pull cord moves in the draft.
    x,y,z=-4.938,-.02,6.26
    begin('Reed_blind')
    rod((x-.571,y,z),(x+.551,y,z),.031,'oak',10)
    for s in (-1,1):
        X=x+s*.514
        rod((X,y,z),(X,.069,6.549),.011,'rust',6)
        rod((X,.069,6.54),(X,y,6.368),.008,'tin',6)
        box(X,.069,6.519,.073,.078,.042,'iron')
    for j in range(34):
        Z=z-.022*j
        if j in (5,24): continue
        box(x,y,Z,1.013+u(-.009,.017),.014,u(.016,.023),
            pick(['toffee','walnut','woodgrain','oak']),0,(0,.003+.00089*j,0))
    for s in (-.422,-.37,-.105,.23,.262,.441):
        rod((x+s,y-.013,z+.016),(x+s,y-.013,z-.776-s*.029),.005,
            'straw' if s<-.4 or s>.4 else 'wood',5)
    for i in range(5):
        rod((x-.51,y-.019,z-.729-.014*i),(x+.51,y-.022,z-.755-.014*i),.016,'walnut' if i%2 else 'oak',7)
    for s in (-.431,.228,.26):
        loop(x+s,y-.02,z-.76-s*.029,.043,.052,.006,'straw',14,6,1.58)
    # Double pull cord and turned drop.
    begin('Blind_cord')
    for d in (-1,1):
        rod((d*.012,0,0),(d*.002,0,-.379),.004,'flax',6)
    profile(0,0,-.411,[(.006,-.047),(.022,-.013),(.022,.003),(.009,.019),(.01,.034)],'oxide_red',10)
    for i in range(9):
        rod((0,0,-.452),(u(-.014,.015),u(-.012,.015),u(-.53,-.496)),.003,'straw',4)
    vs,fs,ms=batches.pop(('Blind_cord',0))
    ob=mesh('Blind_cord',vs,fs,ms)
    ob.location=(x+.264,y-.047,z-.781)
    for f in range(-3,127,4):
        ob.rotation_euler=(.041*sin(.19*f),-.19*gust_value(f,8)-.079*sin(.187*f),.37*sin(f*.078))
        ob.keyframe_insert(data_path='rotation_euler',frame=f)
    ob.animation_data.action.name='WEST_Cord_draft'


def second_pass():
    R.seed(SEED+94)
    spalled_frieze()
    sign_age()
    wet_hems()
    gable_overlay()
    transom_repairs()
    drug_disc()
    apothecary_stores()
    grille_interventions()
    repair_spares()
    air_flag()
    key_hook()
    fern(-5.552,3.548,.681)
    rail_towel()
    basin_print()
    high_gable()
    living_repairs()


# ---- Assembly

def build():
    global collection
    collection=bpy.data.collections.new('WEST')
    bpy.context.scene.collection.children.link(collection)
    R.seed(SEED)
    materials.clear()
    batches.clear()
    smooth_faces.clear()
    palette()
    material("shirt",(.216,.337,.478),.711,0,"cloth")
    weather_palette()
    age_enamel()
    textile_prints()
    for j,(a,b,h,d) in enumerate(ROW):
        shell(j,a,b,h,d)
        upstairs(j,a,b,h)
        shop(j,a,b)
        sign(j,a,b)
        address(j,a,b)
        washing(j,a,b,h)
        utility(j,a,b,h)
        flush()
    gable()
    shops()
    bench()
    pegboard()
    benchstock()
    workshop_transom()
    packed_lattice()
    domestic()
    extras()
    fenestration()
    material("shade",(.028,.181,.113),.289,.42,"steel")
    lamp()
    pennant()
    parts_papers()
    flag_ties()
    chippy_edges()
    rail_repairs()
    hall_details()
    wet_hardware()
    shop_hardware()
    second_pass()
    flush()
