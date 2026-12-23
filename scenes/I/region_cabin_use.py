"""Handling and fittings of the lower Eagle console. Dimensions in metres."""
import bpy, random
from math import pi, tau, sin, cos, sqrt, exp
import numpy as np
from mathutils import Vector as V
from region_cabin import (controls, part, ribbon, YFACE, slotted, surface,
                          base, sh, path, plate, chamfer, response)

def wear(mat):
    """Pack an XZ map of paint around the fastenings, independent of the
    fine stipple of the baked finish. R waxed contact, G exposed metal,
    B residue caught on the inside of the rim."""
    w,h=384,1910
    z,x=np.mgrid[0:h,0:w].astype(np.float32)
    x=x*.1-19.2
    z=z*.1-94.5
    a=np.ones((h,w,4),np.float32)
    a[:,:,:3]=0
    def field(pitch):
        rng=np.random.default_rng(816+pitch)
        table=rng.random((h//pitch+3,w//pitch+3),dtype=np.float32)
        y0,x0=np.mgrid[:h,:w]
        i,j=y0//pitch,x0//pitch
        u,v=(x0%pitch)/pitch,(y0%pitch)/pitch
        return (((table[i,j]*(1-u)+table[i,j+1]*u)*(1-v)+
                 (table[i+1,j]*(1-u)+table[i+1,j+1]*u)*v)-.5).astype('f')
    noise=.48*field(51)+.41*field(14)+.26*field(4)+.23*field(1)
    for j,cz in enumerate([51,-6,-63]):
        dz=z-cz
        r=np.sqrt(x*x+dz*dz)
        g=np.exp(-((x+3-j*2)**2/147+(dz+8)**2/102))*(.86 if j==0 else .73)
        a[:,:,0]+=np.clip(g*(1.26+noise*1.73),0,1)
        a[:,:,2]+=np.exp(-((r-9.91+.35*noise)/.92)**2)*(.68+noise)
        a[:,:,1]+=np.clip((.245-np.abs(r-10.41)+.78*noise)*4,0,1)*np.clip((noise-.17)*9,0,1)
    edge=np.maximum(0,np.abs(x)-14.5)/4.7
    a[:,:,2]+=edge**1.7*(.56+noise*.86)
    a[:,:,1]+=np.clip((np.abs(x)-18.7+noise*1.7)*8,0,1)*np.clip((noise-.228)*11,0,1)
    rng=random.Random(7313)
    # Scattered hairline tool slips, in clusters at the washers and perimeter.
    for j in range(122):
        if j<64:
            u=rng.uniform(-18.96,-17.19)*(-1 if j%3==0 else 1)
            v=rng.uniform(-84,87)
            d=rng.uniform(1.35,1.9)
        else:
            th=rng.uniform(0,tau)
            u=10.42*cos(th)
            v=[51,-6,-63][j%3]+10.42*sin(th)
            d=th+(pi/2 if j%4 else .24)
        L=rng.uniform(.19,3.58)
        D=rng.uniform(.044,.19)
        sl=np.s_[max(0,int((v+90)*10)):int((v+99)*10),max(0,int((u+15)*10)):int((u+24)*10)]
        dx=x[sl]-u
        dz=z[sl]-v
        q=(dx*cos(d)+dz*sin(d))/L
        p=(-dx*sin(d)+dz*cos(d)+.12*noise[sl]+q*q*.096)/D
        pressure=rng.uniform(.16,.76)
        if u<-15 and v>68:pressure*=.31
        a[sl][...,1]+=np.clip(1.3-p*p-q*q,0,1)*pressure
    im=bpy.data.images.new('CABIN_Plate finish',width=w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(a,0,1).ravel())
    im.update()
    im.pack()
    tree=mat.node_tree
    def node(n,x,y):
        obj=tree.nodes.new('ShaderNode'+n)
        obj.location=(x,y)
        return obj
    link=tree.links.new
    xyz=node('TexCoord',-2080,-1098)
    uv=node('SeparateXYZ',-1860,-1098)
    link(xyz.outputs['Generated'],uv.inputs[0])
    v=node('CombineXYZ',-1650,-1098)
    link(uv.outputs[0],v.inputs[0])
    link(uv.outputs[2],v.inputs[1])
    imnode=node('TexImage',-1420,-1098)
    imnode.image=im
    imnode.extension='EXTEND'
    link(v.outputs[0],imnode.inputs[0])
    mask=node('SeparateColor',-1080,-1098)
    link(imnode.outputs[0],mask.inputs[0])
    bs=tree.nodes['Principled BSDF']
    col=bs.inputs['Base Color']
    rough=bs.inputs['Roughness']
    for j,(idx,tint,scale,adjust) in enumerate(((0,'ADA998',.36,-.126),(2,'393B36',.81,.23),(1,'D2CDC3',.65,-.12))):
        mix=node('MixRGB',-820+j*250,-995)
        factor=node('Math',-834+j*250,-1240)
        factor.operation='MULTIPLY'
        link(mask.outputs[idx],factor.inputs[0])
        factor.inputs[1].default_value=scale
        link(factor.outputs[0],mix.inputs[0])
        link(col.links[0].from_socket,mix.inputs[1])
        mix.inputs[2].default_value=sh._rgba(tint)
        link(mix.outputs[0],col)
        change=node('Math',-820+j*250,-1480)
        change.operation='MULTIPLY_ADD'
        link(mask.outputs[idx],change.inputs[0])
        change.inputs[1].default_value=adjust
        link(rough.links[0].from_socket,change.inputs[2])
        link(change.outputs[0],rough)

def fastener(k,p,x,y,z,metal,m,r,a):
    k.cyl('Counterbore',(x,y-.00003,z),r*1.23,.00017,m.seal,p,YFACE,n=20)
    k._obj('Flush slot',slotted(k,metal,m.seal,10,r),(x,y-.000105,z),(pi/2,a,0),p)

def wings(k,m):
    p=part('Panel4')
    # The outboard strip catches the direct beam, with a softer matte finish.
    strips=controls(p,'Switch plate')
    wear(strips[0].active_material)
    outer=next(o for o in strips if sum(v.co.x for v in o.data.vertices)<0)
    flat=outer.active_material.copy()
    flat.name='CABIN_Matte outboard enamel'
    outer.data.materials[0]=flat
    t=flat.node_tree
    bs=t.nodes['Principled BSDF']
    bs.inputs['Metallic'].default_value=.17
    bs.inputs['Specular IOR Level'].default_value=.315
    for name,amount in [('Roughness',1.25),('Base Color',.90)]:
        sock=bs.inputs[name]
        a=t.nodes.new('ShaderNodeVectorMath')
        a.operation='SCALE'
        a.location=(-150,210 if name=='Roughness' else -50)
        a.inputs['Scale'].default_value=amount
        t.links.new(sock.links[0].from_socket,a.inputs[0])
        t.links.new(a.outputs[0],sock)
    rng=random.Random(1906)
    baked=k.mat('Lacquer witness','824D37',.058,.52,noise=700,bump=.000094)
    # Chamfered transition between switch strips, separate from the grouping rule.
    for s in (1,-1):
        x=.133*s
        z=.0267
        k.box('Splice shadow',(x,-.001484,z),(.03829,.00012,.00049),m.dark,p)
        k.box('Splice wear',(x,-.001493,z+.00029),(.0377,.00012,.00013),m.alloy,p)
        for j,u in enumerate((x-.0124,x+.0124)):
            fastener(k,p,u,-.0015,z+.00427,m.alloy if j else m.dull,m,.00176,rng.uniform(-1.45,1.45))
        for j,h in enumerate((.082,.038,-.0025,-.041,-.079)):
            fastener(k,p,s*.11093,-.00466,h,m.dull if j!=2 else m.frame,m,.00134,rng.uniform(-1.49,1.49))
        # An uneven cured seal at the rail. Short brushed splice and nicks.
        u=.10902*s
        k.tube('Sealant',[(u+.000065*sin(i*1.47),-.00467+.00009*sin(i*.852),-.096+i*.003) for i in range(65)],.000495,m.seal,p)
        # Keep the full rail section down to the joint. Round just the
        # splice ends by 0.09 mm before fitting the inset dark backing.
        rail=next(o for o in controls(p,'Edge bead') if s*o.location.x>0)
        a,b=-.10075,.10115
        for j,(lo,hi) in enumerate(((a,-.07014),(-.06986,.03204),(.03236,b))):
            profile=[]
            for x0,y0,angle in [(.00015,.00150,0),(-.00015,.00150,pi/2),(-.00015,-.0015,pi),(.00015,-.0015,3*pi/2)]:
                profile.extend([(x0+.0014*cos(angle+i*pi/10),y0+.0014*sin(angle+i*pi/10)) for i in range(6)])
            n=len(profile)
            vv=[(x*f,y*f,t-(lo+hi)*.5) for f,t in ((.962,lo),(1,lo+.000095),(1,hi-.000095),(.962,hi)) for x,y in profile]
            ff=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(3) for i in range(n)]
            ff.extend((tuple(reversed(range(n))),tuple(range(n*3,n*4))))
            geo=k._geo('Bead section',vv,ff,m.alloy,True)
            for face in geo.polygons[-2:]:face.use_smooth=False
            if j==0:
                rail.modifiers.clear()
                rail.data=geo
                rail.location.z=(lo+hi)*.5
            else:
                k._obj('Bead splice',geo,(s*.10734,-.0045,(lo+hi)*.5),(0,0,0),p)
        for h in (.0322,-.070):
            k.box('Rail joint',(s*.10734,-.00614,h),(.00269,.00159,.00041),m.matt,p,bevel=.000124)
        for j in range(14):
            h=rng.uniform(-.078,.081)
            u=.10732*s+rng.uniform(-.00072,.00072)
            d=rng.uniform(.00069,.0041)
            y=-.00742+(max(0,abs(u-.10734*s)-.00015)**2/.0028)
            ribbon(k,p,'Bright flake',[(u,y0) for y0 in (h,h+d)],m.fresh if j%2 else m.dull,rng.uniform(.00006,.00021),y-.00004)
    # One irregular torque witness across a corner into the washer, like the
    # burnt ochre seal paint on the reference card ears. Do not mark all six.
    for i,nut in enumerate(controls(p,'Nut')):
        if i in (2,5):continue
        x,_,z=nut.location
        ang=(2.26,2.67,0,-.83,1.42,0)[i]
        # Follow the sloping faces down to the rolled washer.
        verts=[]
        # Across the locknut bevel, down onto the washer and off into the
        # edge shadow. Use the apothem at both sides of the brush stroke.
        for t in range(13):
            a=ang+.018*sin(t*.91+i*2)
            for sign in (-1,1):
                b=a+sign*rng.uniform(.031,.062)*(.56 if t in (0,12) else 1.)
                edge=.00756/max(cos(b+nut.rotation_euler.y-(j+.5)*pi/3) for j in range(6))
                rr,dep=((edge-.00104,.00599),(edge-.00047,.00606),(edge-.00012,.00599),
                        (edge+.000085,.00568),(edge+.00011,.00334),(edge+.00015,.00283),
                        (edge+.00031,.00268),(.00932,.00259),(.00969,.00245),(.00978,.00216),
                        (.01014,.00219),(.01025,.0016),(.01051,.001493))[t]
                rr+=rng.uniform(-.000061,.000061)
                verts.append((x+rr*cos(b),-dep,z+rr*sin(b)))
        ob=k.mesh('Nut lacquer',verts,[(j,j+1,j+3,j+2) for j in range(0,len(verts)-2,2)],baked,p,True)
        shell=ob.modifiers.new('CABIN_Dab thickness','SOLIDIFY')
        shell.thickness=.000043
        shell.offset=0
    # Glints from the wrench flats. Small, broken, mainly along one lip.
    for i,nut in enumerate(controls(p,'Nut')):
        x,_,z=nut.location
        v=[];f=[]
        for j in range(7):
            a=(j+.5)*pi/3-nut.rotation_euler.y
            centre=rng.uniform(-.0031,.0031)
            span=rng.uniform(.00024,.00128)
            height=rng.uniform(.000056,.00024)
            for q in range(4):
                shift=centre+span*(q-1.5)/3
                for sign in (-1,1):
                    r=.00715+height*(sign*rng.uniform(.3,1.)*(1.-.34*(q-1.5)**2))
                    v.append((x+r*cos(a)-shift*sin(a),-.005945,z+r*sin(a)+shift*cos(a)))
                if q:
                    n=len(v)
                    f.append((n-4,n-3,n-1,n-2))
        k.mesh('Wrench burnish',v,f,m.fresh if i%2==0 else m.dull,p)
    for o in controls(p,'Label'):
        o.scale.x*=.963
        o.rotation_euler.y+=rng.uniform(-.006,.006)
    # Keep the inactive stop well below the luminance of the descent-rate cap.
    for o in controls(part('Panel5'),'Label'):
        if o.data.body=='ENGINE STOP':
            o.data.materials[0]=k.mat('Stop ink','B6B4A5',.03,.53,noise=450,bump=.000038)
            o.scale.x=.92
            o.scale.y=.92

def refine(k,root,m):
    wings(k,m)
    caps(k,part('Panel5'),m)
    insulation(k,root,m)
    coaming(k,root,m)
    winding(k,root,m)
    tray_motion(k,root)
    reveal_detail(k,root,m)

def caps(k,p,m):
    """The folded upper seam has seen tools during fitout. Short strokes
    beside the guard and at the bolt seats, along the edge of the cover."""
    rng=random.Random(358)
    k.box('Lid gasket',(0,.0126,.11552),(.271,.00146,.00041),m.dark,p,bevel=.0002)
    k.box('Lid roll',(0,.01415,.11552),(.272,.00135,.00066),m.dull,p,bevel=.0003)
    for i,x in enumerate((-.114,-.028,.049,.126)):
        k.cyl('Flush cap',(x,.0213,.11561),.00383,.00048,m.dull,p,n=14)
        k.cyl('Hex drive',(x,.0213,.11588),.00174,.00018,m.mask,p,(0,0,rng.random()),n=6)
    # One cadmium captive screw and a new keeper, both in the camera's arc.
    for o in controls(p,'Screw'):
        x,y,z=o.location
        if z<.095: continue
        k.cyl('Isolator',(x,-.00028,z),.00514,.00064,m.mask,p,YFACE,n=20)
        if .059<x<.068:
            o.data=slotted(k,m.fresh,m.dark,11,.00342)
        if -.068<x<-.06:
            o.location.y+=.00256
            k.cyl('Captive nut',(x,-.00119,z),.00412,.0018,m.dull,p,
                  (pi/2,-.17,0),n=6,bevel=.00028)
            k.cyl('Wrench recess',(x,-.0021,z),.00185,.00025,m.seal,p,
                  (pi/2,-.32,0),n=6)
    strokes=[[],[]]
    faces=[[],[]]
    for i in range(78):
        if i<32:
            x=rng.choice((-.118,-.065,.018,.031,.086))+rng.uniform(-.009,.012)
            z=rng.uniform(.11243,.11355)
            a=rng.uniform(-.067,.05)
            length=rng.uniform(.0012,.0081)
            width=rng.uniform(.00012,.00049)
        elif i<53:
            x=rng.choice((-.069,.011))+rng.uniform(-.002,.002)
            z=rng.uniform(.028,.047)
            a=rng.uniform(-1.7,1.52)
            length=rng.uniform(.003,.014)
            width=rng.uniform(.000045,.000196)
        else:
            x=rng.choice((-.06275,0,.06275))+.004*cos(i*3.2)
            z=.1075+.004*sin(i*3.2)
            a=i*3.2+pi/2
            length=rng.uniform(.0006,.0042)
            width=rng.uniform(.000105,.00042)
        c=int(rng.random()<.37)
        y=-.000089 if x<.034 else -.000055
        verts=strokes[c]
        for j in range(5):
            t=(j-2)*.25
            for sign in (-1,1):
                l=length*t
                v=width*(sign*rng.uniform(.35,1.)*(1-3.41*t*t)+.19*sin(3*j))
                verts.append((x+l*cos(a)-v*sin(a),y,z+l*sin(a)+v*cos(a)))
            q=len(verts)-2
            if j:faces[c].append((q-2,q-1,q+1,q))
    for v,f,mt in zip(strokes,faces,[m.alloy,m.frame]):
        k.mesh('Cover edge abrasion',v,f,mt,p)
    # Two halves from slightly different batches, rubbed grey under the gloves.
    for o,tint in ((controls(p,'Enclosure')[0],'727B7B'),(controls(p,'Switch strip')[0],'81847B')):
        enamel=k.mat('Cover '+tint,tint,.24,.45)
        surface(enamel,swatch=bpy.data.images['CABIN_Wiped enamel'],scale=.209,
                turn=-.54,grain=602,depth=.000125,edge=.48,strength=.35,coarse=.37,finish=.425)
        o.material_slots[0].link='OBJECT'
        o.material_slots[0].material=enamel

def insulation(k,root,m):
    """Dark lower lining under the left seal. Roll the facing around the
    diagonal press fold. Retain the original pressure mask and its joins."""
    shell=part('Mask.001')
    a,b,c,d=(v.co.copy() for v in shell.data.vertices)
    normals=((b-a).cross(c-a),(c-a).cross(d-a))
    cloth=k.mat('Coated fabric','383C3C',.012,.71)
    surface(cloth,scale=.468,tint='383C3C',coarse=.47,grain=615,strength=.52,finish=.67,depth=.00034)
    bs=cloth.node_tree.nodes['Principled BSDF']
    bs.inputs['Sheen Weight'].default_value=.125
    def skin(x,z):
        q,r=[a.y-((x-a.x)*n.x+(z-a.z)*n.z)/n.y for n in normals]
        y=.5*(q+r-sqrt((q-r)**2+.000276))+.013
        y+=.0028*sin(x*31+4*z)*cos(z*47-8*x)+.0014*cos(z*86+24*x)
        for cx,cz in ((.498,4.654),(.729,4.692),(.873,4.633)):
            dx=x-cx
            dz=z-cz
            y+=exp(-((dx/.069)**2+(dz/.064)**2))*(.0021*sin(122*dz-53*dx)+.00154*cos(176*dz+61*dx))
            y-=.00322*exp(-((dx/.021)**2+(dz/.017)**2))
        return V((x,y,z))
    def point(u,v):
        x=.456+u*.544
        z=4.542+v*(.159+.352*(x-.48))
        return skin(x,z)
    verts=[];faces=[]
    nx=42;nz=20
    for j in range(nz+1):
        for i in range(nx+1):
            p=point(i/nx,j/nz)
            q=len(verts)
            verts.append(p)
            if i*j:faces.append((q-nx-2,q-1,q,q-nx-1))
    ob=k.mesh('Lower pressure lining',verts,faces,cloth,root,True)
    edge=list(range(nx+1))+list(range(2*nx+1,len(verts),nx+1))+list(range(len(verts)-2,len(verts)-nx-2,-1))+list(range((nz-1)*(nx+1),0,-nx-1))
    ring=[verts[q] for q in edge]
    k.tube('Binding welt',ring,.00243,m.matt,root,True,res=0)
    back=[p-V((0,.019,0)) for p in ring]
    n=len(ring)
    k.mesh('Folded hem',ring+back,[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],cloth,root,True)
    # Woven edge, shallow seam run, a single hand-cut repair on the coaming.
    k.tube('Lining seam',[point(i/nx,.957)+V((0,.00023,0)) for i in range(nx+1)],.00167,m.mask,root,res=0)
    k.tube('Felled return',[skin(.458+.026*(i/25),4.543+.154*(i/25)) for i in range(26)],.00185,m.mask,root,res=0)
    # Service pair: both ends dip behind the sloped plate. The shadows and sag
    # stay small at full pitch. There is no paper in the driver's opening.
    ins=k.mat('Tarnished braid','50453A',.11,.61,noise=662,bump=.000266)
    rubber=k.mat('Outer jacket','292C2B',.04,.51,noise=555,bump=.000105)
    nodes=[(.475,4.575),(.497,4.626),(.536,4.645),(.615,4.656),(.686,4.687),
           (.735,4.692),(.818,4.654),(.868,4.637),(.939,4.623),(.977,4.553)]
    pts=path([(x,0,z) for x,z in nodes],4)
    def loom(i):
        p=pts[i]
        return skin(p.x,p.z)+V((0,.008+.007*sin(i*pi/10)**2,0))
    for s in [-1,1]:
        run=[loom(i)+V((0,s*.0029*sin(.467*i),s*.0035*cos(.467*i))) for i in range(len(pts))]
        k.tube('Bound pair',run,.00332,rubber if s>0 else ins,root,res=1)
    for ix in (4,19,28):
        ctr=loom(ix)
        direction=(loom(ix+1)-loom(ix-1)).normalized()
        up=V((0,1,0))
        side=direction.cross(up).normalized()
        for j,sgn in enumerate((-1,1)):
            foot=ctr+side*(.0123*sgn)
            face=skin(foot.x,foot.z)
            k.cyl('Clamp washer',face+up*.0021,.00487,.0053,m.frame,root,(-pi/2,0,0),n=16)
            k.cyl('Clamp cap',face+up*.005,.0037,.00152,m.dull,root,(-pi/2,j,0),n=12,bevel=.00048)
            k.box('Clamp slot',face+up*.00584,(.0053,.00026,.00083),m.matt,root,(0,ix*.55+j,0))
        v=[];f=[]
        for j,(u,t) in enumerate([(-.016,0),(-.011,0),(-.008,.004),(-.006,.011),(-.004,.012),(.004,.012),(.006,.011),(.008,.004),(.011,0),(.016,0)]):
            for s in (-1,1):
                h=ctr+side*u+direction*.00473*s
                face=skin(h.x,h.z)
                h.y=face.y+.00376+t*(ctr.y+.0076-face.y-.00376)/.012
                v.append(h)
            if j:f.append((2*j-2,2*j-1,2*j+1,2*j))
        band=k.mesh('Cable saddle',v,f,m.dull if ix==19 else m.frame,root,True)
        band.modifiers.new('CABIN_Folded stock','SOLIDIFY').thickness=.00068
    for i in (8,13,25,33):
        ctr=loom(i)
        direction=(loom(i+1)-loom(i-1)).normalized()
        major=V((0,sin(.467*i),cos(.467*i)))
        minor=direction.cross(major).normalized()
        major=minor.cross(direction)
        k.tube('Loom tie',[ctr+.00664*cos(tau*j/14)*major+.00395*sin(tau*j/14)*minor+direction*(j-14)*.000112 for j in range(29)],.00086,m.tape,root,res=1)
    # Roll the light through the corner without disturbing the trim points.
    for o in [part('Mask'),part('Mask.001')]:
        o.data.materials[0]=cloth
        for poly in o.data.polygons:poly.use_smooth=True


def coaming(k,root,m):
    """Small removable service cover behind the laced harness."""
    p=k.empty('Service flange',(.277,-1.813,4.52),(0,0,pi),root)
    plate(k,p,'Pad gasket',chamfer(0,0,.216,.182,.015),.0034,-.00269,m.seal,.001)
    plate(k,p,'Cover',chamfer(0,.0007,.21,.176,.013),.0046,-.00432,m.mask,.0016)
    for j,(x,z) in enumerate([(-.095,.073),(-.097,-.013),(-.094,-.074),(.094,.071),(.092,-.07),(.024,.078)]):
        fastener(k,p,x,-.00432,z,m.frame if j%2 else m.dull,m,.00339,j*1.9+.31)
    k.box('Panel hem',(0,-.0048,.061),(.21,.00217,.00248),m.frame,p,bevel=.0009)
    # Folded dark grey tape across the return. No decorative lettering.
    for j,x in enumerate((-.062,-.04)):
        k.box('Hook tape',(x,-.00459,.022+.004*j),(.015,.00165,.039),m.matt,p,(0,-.09+j*.13,0),.00063)
    # Outer wall behind left hand. Catch one edge where the plate meets the lip.
    for wall in controls(root,'Well joint'):
        if wall.location.x<0:continue
        k.box('Padding tab',(-.051,-.00815,.111),(.061,.0018,.026),m.matt,wall,(0,.046,0),bevel=.0008)
        k.box('Keeper plate',(.064,-.00831,.102),(.028,.0022,.053),m.frame,wall,(0,-.064,0),bevel=.0009)
        fastener(k,wall,.064,-.0095,.118,m.dull,m,.00292,-.44)


def winding(k,root,m):
    """Cloth tape on the flexible service loop. Interpolate each tape edge on
    the deformed tube rings so the sleeve and braid always travel together."""
    from region_cabin import LOOM_SIDES as n
    loop=next(o for o in controls(root,'Laced cable') if o.data.shape_keys)
    src=loop.data.shape_keys.key_blocks
    def strip(pts):
        row=[]
        for i in range(16,25):
            ring=[pts[i*n+j].co.copy() for j in range(n)]
            c=sum(ring,V())/n
            for j,q in enumerate(ring):
                t=tau*j/n
                shear=.59*sin(t+.66)+.17*cos(t*2)
                offset=pts[(i+1)*n+j].co-q
                r=(q-c).normalized()
                row.append(q+offset*shear+r*(.00049+.00008*cos(3*t+.8*i)+.00019*(i==18)))
        return row
    v=strip(src[0].data)
    f=[]
    for i in range(8):
        for j in range(n):
            a=i*n+j
            b=i*n+(j+1)%n
            f.append((a,b,b+n,a+n))
    mat=k.mat('Harness tape','797465',.1,.51,noise=632,bump=.00019)
    ob=k.mesh('Loom binding',v,f,mat,root,True)
    stock=ob.modifiers.new('CABIN_Lap joint','SOLIDIFY')
    stock.thickness=.00047
    stock.offset=-1.
    ob.shape_key_add(name='Basis')
    keys=[]
    for key in src[1:]:
        shape=ob.shape_key_add(name=key.name)
        shape.id_data.name='CABIN_Binding response'
        for pt,q in zip(shape.data,strip(key.data)):pt.co=q
        keys.append(shape)
    response(keys[0],.84,arc=keys[1])

def tray_motion(k,root):
    """Take up a fraction of a degree in the stop. Leave hinge flanges,
    fixed knuckles and axle on the mounting side of the joint."""
    p=controls(root,'Reference card')[0]
    moving=k.empty('Moving leaf',parent=p)
    for o in list(p.children):
        if o.name.split('.')[1] in ('Tray','Black card','Index','Rolled lip','Divider','Rivet seat',
                'Retaining screw','Witness lacquer','Tray bracket','Peened rivet','Hinge wear') or (
                o.name.split('.')[1]=='Hinge leaf' and o.location.y>0):
            o.parent=moving
    for f in range(-3,849):
        w=.00047*sin(f*.99+.2)+.00033*cos(1.83*f)
        for cue,amount in [(base.THROTTLE,1),(base.P64,.38),(base.P66,.64),(542,.3)]:
            t=f-cue
            if 0<t<48:w+=.0142*amount*exp(-t/8.1)*sin(t*.93)
        moving.rotation_euler.x=w
        moving.keyframe_insert(data_path='rotation_euler',index=0,frame=f)
    base.clock(moving)

def reveal_detail(k,root,m):
    """Allow a few mm service slack between the fixed metal saddles.
    At the lower one, a cut tape end bends at its adhered edge."""
    from region_cabin import CLIPS
    run=next(o for o in controls(root,'Glare return') if o.location.x>0)
    h=(.018,)+CLIPS+(.611,)
    def pt(t,sgn):
        j=max(i for i,z in enumerate(h[:-1]) if z<=t+1e-6)
        u=(t-h[j])/(h[j+1]-h[j])
        slack=sin(pi*u)**2
        twist=1.44*pi*slack if j==3 else .32*slack
        dx=.00167*sgn*cos(twist)
        dy=.00167*sgn*sin(twist)
        return V((.00153+dx+(.0022*sin(j*3.32+u*1.5)+.0009*sgn)*slack,
                  -.00653-dy-(.00313+.0008*cos(j))*slack,t))
    for i,o in enumerate(controls(run,'Return wire')):
        s=2*i-1
        points=[pt(h[j]+(h[j+1]-h[j])*l/10,s) for j in range(len(h)-1) for l in range(10)]+[pt(h[-1],s)]
        sp=o.data.splines[0]
        sp.points.add(len(points)-len(sp.points))
        sp.points.foreach_set('co',[q for p in points for q in (*p,1.)])
        if i:o.data.materials[0]=k.mat('Cloth jacket','55483B',.08,.5,noise=557,bump=.00017)
    for j,staple in enumerate(controls(run,'Wire staple')):
        if j in (1,2,3):
            a=(.066,-.123,.043)[j-1]
            for v in staple.data.vertices:
                v.co.z+=a*(v.co.x+.0089)
            if j==2:staple.data.materials[0]=m.dull
    # Two fine bindings over the three-wire run. Third wire is captured
    # underneath the pair and close to the flange throughout.
    third=[(pt(h[j]+(h[j+1]-h[j])*l/8,-1)+pt(h[j]+(h[j+1]-h[j])*l/8,1))*.5+V((.0003,.00227,0)) for j in range(len(h)-1) for l in range(8)]
    k.tube('Drain wire',third,.00106,m.frame,run,res=0)
    for z in [.213,.398]:
        c=(pt(z,1)+pt(z,-1))*.5
        k.tube('Waxed tie',[c+V((.00371*cos(j*tau/14),.00316*sin(j*tau/14),.000065*(j-14))) for j in range(29)],.000532,m.cord,run,res=0)
    z=.319
    verts=[];faces=[]
    for i in range(20):
        a=1.46*pi*min(1,i/13)+pi*.12
        free=max(0,(i-13)/6)
        for s in (-1,1):
            offset=.0052*s+.00046*cos(2*a+s)+.00134*free+.00043*free*sin(i*1.72+s)
            c=(pt(z+offset,1)+pt(z+offset,-1))*.5
            verts.append(c+V((.00387*cos(a)+.0092*free,-.00044+.00299*sin(a)-.00348*sin(free*2.12)+.00049*s*free,0)))
        if i:faces.append((i*2-2,i*2-1,i*2+1,i*2))
    tape=k.mesh('Tape tail',verts,faces,m.tape,run,True)
    tape.modifiers.new('CABIN_Tape thickness','SOLIDIFY').thickness=.000312
    tape.shape_key_add(name='Basis')
    curl=tape.shape_key_add(name='CABIN_Lift at cut')
    curl.id_data.name='CABIN_Cut tape response'
    curl.slider_min=-1.
    for i,v in enumerate(curl.data):
        w=max(0.,(i//2-13)/6.)**2
        v.co.x-=w*.00125
        v.co.y-=w*.00231
        v.co.z+=w*.00143
    for f in range(-3,848,2):
        amp=.078+.82*exp(-((f-551)/18)**2)+.46*exp(-((f-616)/12)**2)
        curl.value=amp*(.83*sin(.47*f)+.28*cos(.936*f))
        curl.keyframe_insert(data_path='value',frame=f)
    base.clock(curl.id_data)
