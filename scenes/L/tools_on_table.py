"""A brushed metric rule, and a knife-cut cedar pencil with lacquer on the flats."""
from shop import *
from plotter import Pen
import random
from math import sin,cos,pi,radians

def rule_map(path):
    p=Pen(300,27,24)
    rng=random.Random(300)
    p.set_line_cap(0)
    for i in range(281):
        x=i+15
        h=7.08 if not i%10 else (4.9 if not i%5 else 3.35)
        w=.23 if not i%5 else .143
        p.line([(x,-.14),(x,h)],w,.96)
        if i%20==0 and i>0:
            p.word(str(i//10),x,15.85,5.82,.96)
        if i%5==0 and i%20:
            p.line([(x,7.16),(x,7.86)],.24,.85)
    for i in range(561):
        x=15+i*.5
        h=6 if not i%20 else (4.19 if not i%10 else (2.74 if not i%2 else 1.58))
        p.line([(x,27.1),(x,27-h)],.179 if not i%10 else .113,.94)
    p.write(path)

def scratches(path):
    p=Pen(300,27,20)
    rng=random.Random(42)
    for j in range(2250):
        x=rng.uniform(-8,301)
        y=rng.uniform(-2,29)
        a=rng.gauss(0,.034) if j<1500 else rng.gauss(-.23,.54)
        h=rng.expovariate(.153)
        w=rng.uniform(.017,.108) if j<1900 else rng.uniform(.036,.16)
        c=rng.uniform(.11,.52)
        p.line([(x,y),(x+cos(a)*h,y+sin(a)*h)],w,c)
    for j in range(41):
        x=rng.uniform(-4,302)
        y=rng.uniform(-5,30)
        r=rng.uniform(2,24)
        c=rng.uniform(0,360)
        p.circle(x,y,r,rng.uniform(.035,.14),rng.uniform(.1,.41),part=(c,c+rng.uniform(13,73)))
    for j in range(480):
        x=rng.uniform(0,300)
        y=rng.choice([0,27])+rng.gauss(0,.38)
        p.circle(x,y,rng.uniform(.04,.28),0,fill=rng.uniform(.1,.86))
    p.write(path)

def steel():
    m=material('L_Rule • scribed stainless','#AAA9A1',.36,.92)
    s=Surface(m)
    a=s.tex(generated(rule_map,'engraved'),ext='EXTEND')
    wear=s.tex(generated(scratches,'scuffs'),ext='EXTEND')
    horiz=s.vec('MULTIPLY',s.xyz,(.018,1,1))
    brushed=s.noise(horiz,4400,2)
    mottled=s.noise(s.xyz,55,5)
    rust=s.remap(mottled,.605,.76,0,.78)
    base=s.mix(brushed,shared._linear('#43403D'),shared._linear('#CCC9C5'))
    base=s.mix(rust,base,shared._linear('#5F4532'))
    col=s.mix(a,shared._linear('#211F1C'),base)
    col=s.mix(wear,shared._linear('#DDD5BA'),col)
    rough=s.mix(a,(.7,)*4,s.remap(mottled,.25,.75,.18,.47))
    rough=s.mix(wear,(.49,)*4,rough)
    normal=s.bump(brushed,.015,.41)
    normal=s.bump(wear,.10,.71,normal)
    normal=s.bump(a,.165,.96,normal)
    s.finish(Base_Color=col,Metallic=s.remap(a,0,1,.35,.94),Roughness=rough,Normal=normal)
    assets.imperfect(m,amount=.22,scale_m=.142,seed=90,darken=.03)
    # The hole at the blunt end is cut clear through.
    r=3.02
    v=[]; f=[]
    angles=np.linspace(0,2*pi,64,endpoint=False).tolist()
    angles.extend([math.atan2(j,i)%(2*pi) for i in [-7.4,7.6] for j in [-13.5,13.5]])
    angles.sort()
    n=len(angles)
    for z in [-.52,.52]:
        for outer in (False,True):
            for t in angles:
                d=min((7.6 if cos(t)>0 else 7.4)/max(1e-8,abs(cos(t))),13.5/max(1e-8,abs(sin(t)))) if outer else r
                v.append((-142.6+d*cos(t),d*sin(t),z))
        v.extend([(150,-13.5,z),(150,13.5,z)])
    b=2*n+2
    for i in range(n):
        j=(i+1)%n
        f.extend([(i,j,j+n,i+n),(i+b,i+n+b,j+n+b,j+b),(i,i+b,j+b,j)])
        if v[i+n][0]<-135.00001 or v[j+n][0]<-135.00001:
            f.append((i+n,j+n,j+n+b,i+n+b))
    seq=[i for i in range(n,2*n) if v[i][0]>-135.00001]
    seq.sort(key=lambda i:v[i][1],reverse=True)
    seq+=[2*n,2*n+1]
    f.extend([tuple(k+b for k in seq),tuple(reversed(seq))])
    for i,j in zip(seq[-3:],seq[-2:]+seq[:1]):f.append((i,j,j+b,i+b))
    ob=mesh('L_Rule • 300 mm',v,f,m,False,[(a/300+.5,c/27+.5) for a,c,z in v])
    bevel(ob,.16,3)
    ob.location=(-.21147,.008,.000735)
    ob.rotation_euler.z=pi/2+math.atan(.096)

def lacquer(path):
    p=Pen(178,24,26)
    rng=random.Random(53)
    # Chips cluster at the corners and the back of the knife cuts.
    for i in range(6):
        for k in range(55):
            a=rng.uniform(14,178)
            y=4*i+rng.gauss(0,.103)
            length=rng.expovariate(1.05)
            thick=rng.uniform(.04,.23)
            p.line([(a,y),(a+length*.5,y+rng.uniform(-.13,.11)),(a+length,y)],thick,rng.uniform(.41,.99))
        for k in range(7):
            a=rng.uniform(15,177)
            y=4*i+rng.gauss(0,.18)
            with p.at(a,y,rng.uniform(-13,13),rng.uniform(.4,2.66),rng.uniform(.15,.47)):
                p.line([(-1,0),(-.5,-.62),(.75,-.72),(1,.4),(.15,.5),(-.3,1)],0,fill=.98,close=True)
        for k in range(40):
            a=rng.uniform(13,178)
            y=4*i+rng.random()*4
            p.line([(a,y),(a+rng.expovariate(1.6),y+rng.uniform(-.16,.16))],rng.uniform(.04,.13),rng.uniform(.16,.8))
    p.write(path)

def pencil():
    paint=generated(lacquer,'lacquer chips')
    materials=[]
    for mode in ['core','cedar','paint','band','tail']:
        s=Surface(material('L_Pencil • '+mode,'#B58D65'))
        coords=s.vec('MULTIPLY',s.xyz,(.12,1,1))
        straight=s.noise(coords,3570,3)
        broad=s.noise(coords,945,3)
        grain=s.mix(.62,straight,broad)
        wood=s.mix(s.remap(grain,.33,.64),shared._linear('#954F2E'),shared._linear('#FFD7A1'))
        norm=s.bump(straight,.104,.69)
        if mode=='cedar':s.finish(Base_Color=wood,Roughness=.69,Normal=norm)
        elif mode=='core':
            s.finish(Base_Color=shared._linear('#272728'),Roughness=s.remap(straight,.31,.69,.19,.48),Normal=norm,Metallic=.64)
        else:
            mask=s.tex(paint)
            coat={'paint':'#365052','band':'#D7BA7A','tail':'#65262A'}[mode]
            color=s.mix(mask,wood,shared._linear(coat))
            seal=s.mix(.18,color,broad,'MULTIPLY')
            s.finish(Base_Color=seal,Normal=s.bump(mask,.12,.85,s.bump(straight,.018,.41)),Roughness=s.remap(grain,.28,.7,.18,.39),Coat_Weight=.33,Coat_Roughness=.27)
        materials.append(s.m)
    # Each knife facet has a different run, down to an off-centre graphite core.
    rng=random.Random(109)
    v=[];f=[];uv=[];indices=[]
    n=36
    shoulder=[21.2,18.43,22.6,18.9,17.56,20.7]
    for i in range(n+1):
        face=(i//6)%6
        u=i%6/6
        t=pi/3*face
        y=(1-u)*cos(t)+u*cos(t+pi/3)
        z=(1-u)*sin(t)+u*sin(t+pi/3)
        theta=math.atan2(z,y)
        cy,cz=cos(theta),sin(theta)
        s=math.hypot(y,z)
        ft=(1-u)*shoulder[face]+u*shoulder[(face+1)%6]
        cut=ft-1.25*4*u*(1-u)+rng.uniform(-.53,.41)
        edge=5.17+.86*math.sin(3*theta+.2)+rng.uniform(-.18,.18)
        tip=.121+.048*math.sin(3*theta+.47)
        def point(x,a,b):
            v.append((x,a,b))
            uv.append((x/178,i/n))
        point(rng.uniform(-.041,.04),-.27+tip*cy,.21+tip*cz)
        point(1.64+sin(3*theta)*.46,-.18+.561*cy,.13+.51*cz)
        point(edge,-.08+1.06*cy,.09+1.023*cz)
        ridge=[0,.063,.084,.012,-.012,.07][i%6]+.046*cos(5*theta)
        point(edge+3.46+sin(theta*4),-.06+(1.73+ridge)*y,.05+(1.71+ridge)*z)
        point(cut-4.1+cos(theta*3),.06+(3.02+ridge)*y,.02+(3.1+ridge)*z)
        point(cut,3.953*y,3.96*z)
        point(cut+.18,4.06*y,4.06*z)
        point(164.75,4.06*y,4.06*z)
        point(165.01,4*y,4*z)
        point(167.75,4*y,4*z)
        point(168.02,4.03*y,4.03*z)
        point(176.8,4.03*y,4.03*z)
        point(177.42,3.76*y,3.76*z)
        point(177.68,3.36*y,3.36*z)
    count=len(v)//(n+1)
    for j in range(count):
        v[n*count+j]=v[j]
    for i in range(n):
        for j,material_index in enumerate([0,0,1,1,1,2,2,2,3,4,4,4,4]):
            k=i*count+j
            f.append((k,k+count,k+count+1,k+1))
            indices.append(material_index)
    f.extend([tuple(i*count for i in reversed(range(n))),tuple(i*count+count-1 for i in range(n))])
    indices.extend((0,4))
    pencil=mesh('L_Pencil • cedar and graphite',v,f,uv=uv)
    for m in materials:pencil.data.materials.append(m)
    pencil.data.polygons.foreach_set('material_index',np.array(indices,np.int32))
    pencil.location=(.014,-.134,.00373106)
    pencil.rotation_euler.z=-math.atan(.081)
    bevel(pencil,.057,2)
    # A little spent graphite and two tiny, curled knife-parings by the cut.
    from paper import stock_level
    for k in range(17):
        x=rng.gauss(7.9,4.32)
        y=rng.gauss(-132.4,1.86)
        r=rng.uniform(.061,.285)
        top=stock_level(x,y)+r*.38
        shape=[(x+cos(j*1.257)*r,y+sin(j*1.257)*r*.67,top+rng.random()*.067) for j in range(5)]
        shape+=[(x-.32*r,y+.03,top+.68*r),(x,y,top-.51*r)]
        surf=[(j,(j+1)%5,5) for j in range(5)]+[((j+1)%5,j,6) for j in range(5)]
        mesh('L_Dust • graphite',shape,surf,materials[0])
    for j,x in enumerate([-1.4,6.7]):
        vs=[];fs=[]
        y=-133.8+5.8*j
        for i in range(17):
            u=i/16
            for side in [-1,1]:
                vs.append((u*(4.4-j*1.34),-.41*u+.29*sin(u*6)+side*.31*(sin(u*pi)+.14),.49*(1+cos(u*4.5))+side*.081))
            if i:fs.append((i*2-2,i*2,i*2+1,i*2-1))
        o=mesh('L_Sliver • cedar',vs,fs,materials[1])
        o.modifiers.new('Shaving','SOLIDIFY').thickness=.000062
        # A shaving turns and skates a few millimetres when the same gust reaches it.
        # Pick up the surface at the pivot for each key so its folded tip keeps contact.
        keys=[(1,0,0,0),(42,0,0,0),(48,.28,-9,.05),(53,.66,-36,.26),
              (57,.85,-43,.02),(64,1,-46,.0),(112,1,-46,.0)] if j==0 else [(1,0,14,0)]
        for frame,q,angle,lift in keys:
            a=radians(angle)
            u,v=x-q*4.2,y-6.5*q
            base=max(stock_level(u+dx*cos(a)-dy*sin(a),v+dx*sin(a)+dy*cos(a))-h for dx,dy,h in vs)
            o.location=(u*.001,v*.001,(base+lift+.043)*.001)
            o.rotation_euler.z=a
            if j==0:
                for key in ('location','rotation_euler'):o.keyframe_insert(data_path=key,frame=frame)
